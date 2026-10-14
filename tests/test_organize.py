from __future__ import annotations

import io
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from ntulearn_skill.cli import run
from ntulearn_skill.organize import (
    course_folder_name,
    main,
    organize_transcript,
    transcript_filename,
)
from tests.browser_capture_fixture import write_synthetic_browser_bundle


def _download(folder: Path, text: str = "Synthetic lecture words only.") -> Path:
    folder.mkdir(exist_ok=True)
    path = folder / "12345 - 0_synthetic - PID 1.txt"
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("26S1-XX9999-Week 7", "XX9999 - Week 7 - Transcript.txt"),
        ("Week_03 recording", "XX9999 - Week 3 - Transcript.txt"),
        ("Guest talk: tools/tips", "XX9999 - Guest talk tools tips - Transcript.txt"),
        ("Talk (part 1)", "XX9999 - Talk (part 1) - Transcript.txt"),
    ],
)
def test_transcript_filename(title: str, expected: str) -> None:
    assert transcript_filename("xx 9999", title) == expected


def test_transcript_moves_into_course_folder_and_never_overwrites(tmp_path: Path) -> None:
    dest = tmp_path / "exports"
    first = organize_transcript(_download(tmp_path / "dl"), "XX9999", "Week 7", dest)
    assert first == dest / "XX9999" / "XX9999 - Week 7 - Transcript.txt"
    assert not (tmp_path / "dl" / "12345 - 0_synthetic - PID 1.txt").exists()

    duplicate = _download(tmp_path / "dl")
    assert organize_transcript(duplicate, "XX9999", "Week 7", dest) == first
    assert not duplicate.exists()

    changed = organize_transcript(_download(tmp_path / "dl", "Other"), "XX9999", "Week 7", dest)
    assert changed.name == "XX9999 - Week 7 - Transcript (2).txt"
    assert first.read_text(encoding="utf-8") == "Synthetic lecture words only."


@pytest.mark.parametrize(
    ("name", "payload"),
    [("a.json", b"{}"), ("a.txt", b'{"x": 1}'), ("a.txt", b"<html>"), ("a.txt", b"\x00\x01")],
)
def test_transcript_rejects_non_transcripts(tmp_path: Path, name: str, payload: bytes) -> None:
    path = tmp_path / name
    path.write_bytes(payload)
    with pytest.raises(ValueError):
        organize_transcript(path, "XX9999", "Week 1", tmp_path / "out")
    assert path.exists()


def test_announcements_export_from_synced_capture(tmp_path: Path) -> None:
    runtime = tmp_path / "runtime"
    runtime.mkdir(mode=0o700)
    manifest = write_synthetic_browser_bundle(tmp_path / "bundle", datetime.now(UTC))
    run(
        ["--json", "--root", str(runtime), "--browser-capture", str(manifest), "sync"],
        stdout=io.StringIO(),
    )
    output = io.StringIO()
    run(["--json", "--root", str(runtime), "courses"], stdout=output)
    course = json.loads(output.getvalue())["items"][0]

    dest = tmp_path / "exports"
    assert (
        main(
            ["--root", str(runtime), "--dest", str(dest), "announcements", str(course["local_key"])]
        )
        == 0
    )

    code = course["code"].replace(" ", "").upper()
    text = (dest / code / f"{code} - Announcements.md").read_text(encoding="utf-8")
    assert "## Synthetic Welcome" in text
    assert "Posted: Published on a synthetic course page" in text
    assert "invented fixture text only." in text


@pytest.mark.parametrize(
    ("code", "folder"),
    [
        ("xx 9999", "XX9999"),
        ("26S1-XX9999-LEC", "XX9999"),
        ("ABCD9999A", "ABCD9999A"),
        ("Odd/Code", "ODD CODE"),
    ],
)
def test_course_folder_name_is_lenient(code: str, folder: str) -> None:
    assert course_folder_name(code) == folder


def test_bracketed_caption_text_and_parenthesized_title_collisions(tmp_path: Path) -> None:
    dest = tmp_path / "exports"
    first = organize_transcript(
        _download(tmp_path / "dl", "[MUSIC] Hello."), "XX9999", "Talk (part 1)", dest
    )
    assert first.name == "XX9999 - Talk (part 1) - Transcript.txt"
    assert (first.parent.stat().st_mode & 0o077) == 0
    assert (first.stat().st_mode & 0o077) == 0
    second = organize_transcript(
        _download(tmp_path / "dl", "Other"), "XX9999", "Talk (part 1)", dest
    )
    third = organize_transcript(
        _download(tmp_path / "dl", "Third"), "XX9999", "Talk (part 1)", dest
    )
    assert second.name == "XX9999 - Talk (part 1) - Transcript (2).txt"
    assert third.name == "XX9999 - Talk (part 1) - Transcript (3).txt"


def test_failed_local_read_is_not_an_empty_export(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from ntulearn_skill.core.api import CoreService
    from ntulearn_skill.core.results import ResultEnvelope

    failing = ResultEnvelope(operation="list_courses", errors=(object(),))  # type: ignore[arg-type]
    monkeypatch.setattr(CoreService, "list_courses", lambda *_args, **_kw: failing)
    runtime = tmp_path / "runtime"
    runtime.mkdir(mode=0o700)
    assert (
        main(["--root", str(runtime), "--dest", str(tmp_path / "out"), "announcements", "1"]) == 1
    )
    assert not (tmp_path / "out").exists()


def test_layout_targets_an_existing_notes_tree_and_is_rerunnable(tmp_path: Path) -> None:
    layout = "{prefix}-{number}/resources/transcripts-raw/{slug}-transcript.txt"
    dest = tmp_path / "Courses"
    first = organize_transcript(
        _download(tmp_path / "dl"), "26S1-XX9999-LEC", "Week 7", dest, layout
    )
    assert first == dest / "XX-9999" / "resources" / "transcripts-raw" / "week-07-transcript.txt"
    assert (
        organize_transcript(_download(tmp_path / "dl"), "XX9999", "Week 7", dest, layout) == first
    )
    other = organize_transcript(_download(tmp_path / "dl", "New"), "XX9999", "Week 7", dest, layout)
    assert other.name == "week-07-transcript-2.txt"
    titled = organize_transcript(_download(tmp_path / "dl"), "XX9999", "Guest Talk!", dest, layout)
    assert titled.name == "guest-talk-transcript.txt"


@pytest.mark.parametrize(
    "layout", ["../{code}.txt", "/abs/{code}.txt", "{code}/{nope}.txt", "{code}"]
)
def test_layout_rejects_escapes_and_unknown_fields(tmp_path: Path, layout: str) -> None:
    source = _download(tmp_path / "dl")
    with pytest.raises(ValueError):
        organize_transcript(source, "XX9999", "Week 1", tmp_path / "out", layout)
    assert source.exists()

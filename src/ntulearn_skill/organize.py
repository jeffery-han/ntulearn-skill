"""Rename and file browser downloads into one readable folder per course.

``ntulearn-organize transcript`` moves a Media Gallery transcript ``.txt`` saved by the browser to
``DEST/<CODE>/<CODE> - Week <N> - Transcript.txt``; ``--layout`` changes that relative path, e.g.
``{prefix}-{number}/resources/transcripts-raw/{slug}-transcript.txt`` for an existing notes tree.
``ntulearn-organize announcements`` writes the
locally synchronized announcements of one course to ``DEST/<CODE>/<CODE> - Announcements.md``.
``DEST`` defaults to ``<runtime root>/exports``. Neither command touches the network.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TypeVar

T = TypeVar("T")

MAX_TRANSCRIPT_BYTES = 10 * 1024 * 1024
_COURSE_CODE = re.compile(r"(?<![A-Z])[A-Z]{2,4}\d{4}[A-Z]?(?![A-Z0-9])")
_WEEK = re.compile(r"(?<![A-Za-z])week[\s_-]*0*(\d{1,2})(?!\d)", re.IGNORECASE)
_UNSAFE = re.compile(r'[\x00-\x1f/\\:*?"<>|]+')
DEFAULT_LAYOUT = "{code}/{code} - {label} - Transcript.txt"


def course_folder_name(code: str) -> str:
    """``ee 6204`` and ``26S1-EE6204-LEC`` become ``EE6204``; other codes are only sanitized."""

    upper = code.upper()
    match = _COURSE_CODE.search(re.sub(r"(?<=[A-Z])[\s_]+(?=\d)", "", upper))
    if match is not None:
        return match.group(0)
    safe = re.sub(r"\s+", " ", _UNSAFE.sub(" ", upper)).strip(" .")[:64]
    if not safe:
        raise ValueError("course code is empty")
    return safe


def transcript_filename(code: str, video_title: str) -> str:
    """``EE6204 - Week 7 - Transcript.txt``; falls back to the safe video title without a week."""

    return transcript_path(code, video_title).name


def transcript_path(code: str, video_title: str, layout: str = DEFAULT_LAYOUT) -> Path:
    """Relative target path from ``layout`` fields.

    Fields: ``code`` (EE6204), ``prefix`` (EE), ``number`` (6204), ``label`` (``Week 7`` or the
    safe title) and ``slug`` (``week-07`` or the kebab-case title).
    """

    course = course_folder_name(code)
    week = _WEEK.search(video_title)
    if week is not None:
        label = f"Week {int(week.group(1))}"
        slug = f"week-{int(week.group(1)):02d}"
    else:
        label = _UNSAFE.sub(" ", video_title).strip(" .") or "Untitled"
        label = re.sub(r"\s+", " ", label)[:120]
        slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-") or "untitled"
    split = re.fullmatch(r"([A-Z]+)(\d+[A-Z]?)", course)
    fields = {
        "code": course,
        "prefix": split.group(1) if split else course,
        "number": split.group(2) if split else "",
        "label": label,
        "slug": slug,
    }
    try:
        relative = Path(layout.format(**fields))
    except (AttributeError, KeyError, IndexError, ValueError):
        raise ValueError("layout uses an unknown field; see --help") from None
    if relative.is_absolute() or ".." in relative.parts or relative.suffix.lower() != ".txt":
        raise ValueError("layout must be a relative path ending in .txt")
    return relative


def _validated_text(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError("transcript must be a regular file")
    if path.suffix.lower() != ".txt":
        raise ValueError("only the .txt transcript is organized")
    size = path.stat().st_size
    if size == 0 or size > MAX_TRANSCRIPT_BYTES:
        raise ValueError("transcript is empty or too large")
    payload = path.read_bytes()
    if b"\x00" in payload:
        raise ValueError("transcript is not plain text")
    try:
        text = payload.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("transcript is not UTF-8 text") from None
    head = text.lstrip()[:64].lower()
    if head.startswith(("<!doctype", "<html", "<?xml")) or _is_json(text):
        raise ValueError("transcript looks like an HTML or JSON response, not a transcript")
    return payload


def _is_json(text: str) -> bool:
    if text.lstrip()[:1] not in {"{", "["}:
        return False
    try:
        json.loads(text)
    except ValueError:
        return False
    return True


def organize_transcript(
    source: Path, code: str, video_title: str, dest_root: Path, layout: str = DEFAULT_LAYOUT
) -> Path:
    """Move ``source`` to ``dest_root / layout`` and return the final path.

    An identical existing file means the download was a duplicate: the source is removed and the
    existing path returned, so re-running a sync is harmless. A different existing file is never
    overwritten; `` (2)`` (or ``-2`` for names without spaces) is appended.
    """

    payload = _validated_text(source)
    relative = transcript_path(code, video_title, layout)
    folder = dest_root / relative.parent
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    base = relative.stem
    separator = " ({})" if " " in base else "-{}"
    counter = 1
    while True:
        suffix = "" if counter == 1 else separator.format(counter)
        target = folder / f"{base}{suffix}.txt"
        try:
            # Exclusive owner-only create: never replaces a file, never wider than 0600.
            descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(payload)
        except FileExistsError:
            if target.is_file() and target.read_bytes() == payload:
                source.unlink()
                return target
            counter += 1
            continue
        source.unlink()
        return target


def _time_text(value: Mapping[str, object] | None) -> str | None:
    if not value:
        return None
    text = value.get("source_text") or value.get("instant")
    return None if text is None else str(text)


def announcements_markdown(code: str, title: str, announcements: Sequence[object]) -> str:
    """Render announcement views newest-first as they were observed (no date reinterpretation)."""

    lines = [f"# {course_folder_name(code)} - Announcements", "", f"Course: {title}", ""]
    for item in announcements:
        posted = _time_text(getattr(item, "published", None)) or _time_text(
            getattr(item, "created", None)
        )
        lines.append(f"## {getattr(item, 'title')}")
        lines.append("")
        if posted:
            lines.extend([f"Posted: {posted}", ""])
        lines.extend([str(getattr(item, "body")).strip(), ""])
    return "\n".join(lines).rstrip() + "\n"


def export_announcements(root: str | None, course_key: int, dest_root: Path | None) -> Path:
    from ntulearn_skill.core.api import AnnouncementFilter, CoreService, CourseFilter, CourseRef

    service = CoreService.from_runtime(root)
    course = None
    cursor: str | None = None
    while course is None:
        listing = _checked(service.list_courses(CourseFilter(limit=100, cursor=cursor)))
        course = next((item for item in listing.items if item.local_key == course_key), None)
        cursor = listing.next_cursor
        if course is None and cursor is None:
            raise ValueError("unknown local course key; run `ntulearn courses` first")
    items: list[object] = []
    cursor = None
    while True:
        page = _checked(
            service.get_announcements(
                CourseRef(local_key=course_key), AnnouncementFilter(limit=100, cursor=cursor)
            )
        )
        items.extend(page.items)
        cursor = page.next_cursor
        if cursor is None:
            break
    if not items:
        raise ValueError("no announcements are stored locally; capture and sync them first")
    folder = _dest(root, dest_root) / course_folder_name(course.code)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = folder / f"{course_folder_name(course.code)} - Announcements.md"
    target.write_text(announcements_markdown(course.code, course.title, items), encoding="utf-8")
    return target


def _checked(envelope: T) -> T:
    """Stop on a failed local read instead of treating it as an empty or final page."""

    if getattr(envelope, "errors", ()):
        raise ValueError("the local library could not be read; run `ntulearn library-status`")
    return envelope


def _dest(root: str | None, dest_root: Path | None) -> Path:
    if dest_root is not None:
        return dest_root.expanduser()
    from ntulearn_skill.storage.paths import RuntimePaths

    paths = RuntimePaths.discover(root)
    paths.ensure()  # creates the owner-only runtime tree, including exports/
    return paths.root / "exports"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ntulearn-organize", description=__doc__)
    parser.add_argument("--root", help="private runtime root (default: as ntulearn)")
    parser.add_argument("--dest", type=Path, help="output root (default: <runtime root>/exports)")
    commands = parser.add_subparsers(dest="command", required=True)
    transcript = commands.add_parser("transcript", help="rename and file one downloaded .txt")
    transcript.add_argument("file", type=Path)
    transcript.add_argument("--course-code", required=True, help="e.g. EE6204")
    transcript.add_argument("--title", required=True, help="visible video title, e.g. 'Week 7'")
    transcript.add_argument(
        "--layout",
        default=DEFAULT_LAYOUT,
        help="relative path template; fields {code} {prefix} {number} {label} {slug} "
        f"(default: {DEFAULT_LAYOUT!r})",
    )
    announcements = commands.add_parser("announcements", help="write local announcements")
    announcements.add_argument("course_key", type=int, help="local key from `ntulearn courses`")
    args = parser.parse_args(argv)
    try:
        if args.command == "transcript":
            path = organize_transcript(
                args.file.expanduser(),
                args.course_code,
                args.title,
                _dest(args.root, args.dest),
                args.layout,
            )
        else:
            path = export_announcements(args.root, args.course_key, args.dest)
    except (OSError, ValueError) as error:
        print(f"ntulearn-organize: {error}", file=sys.stderr)
        return 1
    except Exception:
        print("ntulearn-organize: the local library could not be used safely", file=sys.stderr)
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

---
name: ntulearn-browser
description: Synchronize a bounded NTULearn course through the connected Codex browser and retrieve its private local materials, sources, announcements, assessments and event evidence. Requires a supported browser host for fresh reads; local queries use the standalone ntulearn Core and CLI.
---

# NTULearn browser connection

Use this host workflow when the user requests NTULearn synchronization or retrieval.
For an ordinary question that should use only the existing private local library, use
the separate `ntulearn` skill first; this browser skill is the fresh-observation path.
Read [the browser guide](../../docs/usage-browser.md) and
[capture contract](../../docs/browser-capture-contract.md) for CLI installation and
accepted input. These links require the source checkout or source distribution; if
only this skill directory is installed, locate the user's installed project checkout
and read its corresponding docs. The host executes supported browser actions; the Python source adapter
validates and translates observations, and the Core owns storage, parsing, search,
reconciliation and freshness. Do not replace those operations with a temporary script.

## Local query first

Use the installed `ntulearn` CLI with the user's private runtime root. Ordinary queries
are cache-only. Show coverage, freshness, conflicts and exact source references with
answers. An empty partial result is not evidence that no course arrangement exists.
Use `source` and `resource` to resolve returned local keys; physical PDF page indices
are zero-based internally and should be presented as one-based page numbers to users.

## Fresh browser observation

Before creating a capture, run `ntulearn runtime-info --json` and confirm both
`browser_capture_helpers` are available. Obtain the matching interpreter with
`NTULEARN_PYTHON="$(ntulearn runtime-info --python)"` and execute all Python capture
helper calls with `"$NTULEARN_PYTHON"`. Keep this interpreter path as returned; do not
resolve its symlink to a base Python. An unknown diagnostic command or missing helper
means the CLI installation must be updated using the project installation guide before
collection. Do not substitute an arbitrary `python3` or another worktree's `.venv`.

1. Read the current connected browser tool's full usage rules and advertised capabilities.
   Honor the user's explicit browser choice and use a dedicated tab. Prefer the
   [in-app browser](references/host-boundaries.md#in-app-browser-downloads) for quiet
   collection; its original-menu download and copy into a private bundle have a bounded
   successful trial. Do not silently switch hosts.
   Inspect current login state; any
   login or MFA is completed by the user in the normal interface. Never request cookies,
   tokens, browser-password exports or a hand-written connection object.
2. Choose only the authorized course/resource scope. Read normal course cards and content
   pages, preserving the observed course/content identifiers and source page path. Use
   `bundle_root = prepare_browser_capture_directory(PRIVATE_BUNDLE_ROOT)` from
   `ntulearn_skill.client` before saving anything, then use ordinary visible download
   controls to obtain original bytes, then validate and place them in that new owner-only
   private capture bundle. Do not navigate directly to signed asset URLs. In the in-app
   browser, baseline the known download directory for the observed filename before
   clicking; check for a newly saved file even when the download event times out.
   Validate and copy only the attributable new file into the private bundle. On macOS +
   Chrome, follow the [quiet-download preflight](references/host-boundaries.md#quiet-downloads-default)
   before clicking: avoid native Save dialogs by default and do not silently fall back
   to foreground interaction. Register a bounded download wait before clicking once and
   verify the newly saved file. Use the [native Save workflow](references/host-boundaries.md#interactive-save-opt-in)
   only when the user accepts an interactive download. A missing DOM change or
   download-event timeout is not a permission denial or a reason to click again. An
   explicit denial stops that path.
3. Collect the original visible title/body/labels and explicitly observed identifiers in
   the source adapter's capture format. Preserve raw date wording and uncertainty; do not
   infer an unavailable identifier, timezone, due date, exhaustive coverage or event merge.
   Keep identity derivation and record translation in the source adapter. The agent, not
   the user, prepares this private bundle using the documented contract. Finish it with
   `write_browser_capture_manifest(bundle_root / "manifest.json", payload)` from
   `ntulearn_skill.client`. Do not create the manifest with `write_text` and tighten its
   mode afterward; the helper creates it as `0600` before any private JSON is written.
4. Invoke the normal CLI with `--browser-capture PRIVATE_MANIFEST` and the requested sync
   mode. Preserve the adapter's captured-time, stale and partial warnings. This is a
   browser-host-assisted observation import, not a direct HTTP connection or an assertion
   that replaying a capture performed a new network read.
5. Query the resulting private runtime through the CLI/Core. For verification, collect a
   new actual browser download; never relabel old bytes or an old capture as newly fetched.
   Cache-only queries must remain usable after the browser closes or the process restarts.

## Announcements and Media Gallery transcripts

Unless the user narrows the scope, a course refresh also reads the course announcements
page into the manifest's `announcements` scope (identity: the `<id>` in each row's
`list-item-title-<id>` element ID; posted time as raw text, no timezone), then runs
`ntulearn-organize announcements COURSE_KEY`.

For transcripts, open the course's Media Gallery, open each video entry page, select its
**Attachments** tab and use the visible download control for the `.txt` transcript only
(never the `.json`, never a signed link). After each download run
`ntulearn-organize transcript FILE --course-code CODE --title "VISIBLE VIDEO TITLE"`,
which files it as `<dest>/CODE/CODE - Week N - Transcript.txt`. When the user's workspace
already keeps per-course folders, pass `--dest` and a `--layout` template matching that
workspace's convention instead of creating a parallel tree. A video without an
Attachments transcript is reported as missing, not invented. Details:
[browser guide](../../docs/usage-browser.md#announcements-and-media-gallery-transcripts).

### Transcript sync is a reconciliation, never a spot check (mandatory)

Host: the browser the user named. In a Claude Code workspace that is Claude in Chrome
(`mcp__claude-in-chrome__*`), so the in-app-browser preference above does not apply.

A sync once reported Week 9–11 transcripts as "not posted" when they had been on
NTULearn for days. The cause: the agent trusted script/page-text reads instead of what the
page showed. Follow every step:

1. **Inventory the gallery.** Open any entry of the course at
   `https://ntulearnv1.ntu.edu.sg/media/t/<entryId>/<categoryId>` (category IDs and known
   entry IDs: memory `ntulearn-transcript-layout`); the sidebar lists the newest ~10
   entries with titles, durations and entry links. Record every entry (title, entry ID).
2. **Diff against local files.** List `EE-XXXX/resources/transcripts-raw/`. Every gallery
   entry without a local transcript is a candidate — check all of them, every course,
   every sync. Never skip a candidate because an earlier sync said it was missing.
3. **Open each candidate with real browser input.** Navigate to the entry, wait until the
   tab row reads `Details  Attachments  Share` (while loading it shows `Details …` and no
   Attachments tab exists yet), then click **Attachments** with a real mouse click
   (`computer` left_click). A scripted `element.click()` does **not** switch Kaltura's
   tabs, and `get_page_text`/DOM reads return the Details pane — both produce false
   "no transcript" results. Take a screenshot of the Attachments table.
4. **"Missing" needs evidence.** Report a transcript as missing only with a screenshot
   showing the Attachments tab active and no `.txt` row, and say when you checked.
   Otherwise download the `.txt` with its visible download icon and file it, using the
   known-directory route from [host boundaries](references/host-boundaries.md#in-app-browser-downloads):
   before clicking, record whether that filename (and its ` (1)` variants) already exists in
   the browser's download folder; click once; a missing download event is not a failure,
   so look for the new file instead of clicking again; file only that new file with
   `ntulearn-organize transcript`, which moves it into the course tree as an owner-only file
   (unlike a library capture, the download is not kept). If the browser asks
   where to save, stop and ask the user, per the quiet-download rule.
5. **Report the reconciliation:** a per-course table of gallery entries → local file
   (filed now / already present / missing with screenshot evidence). Never write
   "no transcripts yet" from memory or from an earlier sync.

Double-session courses (EE6407): two entries with the same week title are the morning
lecture and the repeat. The lower attachment file number (e.g. `80917 - …` before
`80988 - …`) is the morning session → `week-NN-transcript.txt`; the higher one →
`week-NN-second-session-transcript.txt` (copy it in place; `ntulearn-organize` keys on
the title alone and would dedupe or collide).

The full capture schema and current commands are described in the project guide; consult
[host boundaries](references/host-boundaries.md) when diagnosing a connection failure.

Real captures, manifests, downloads, labels, database state and validation reports belong
outside Git under `~/.ntulearn-skill/` (or the project's ignored `.local/`). Do not store
signed URLs, browser credentials, complete page dumps or unrelated personal information
in the bundle. Public fixtures must be invented independently of real course material.
Native Save handling depends on the current host's advertised tools. If native observation is
unavailable, report that specific gap without inferring a permission failure. Recheck the generated
bundle through the normal CLI import; report download, format validation and parsing separately.

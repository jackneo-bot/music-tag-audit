"""Read-only filename and metadata audit for music libraries."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import unicodedata

AUDIO = {".mp3", ".flac", ".m4a", ".mp4", ".aac", ".ogg", ".opus", ".wav", ".aif", ".aiff", ".wma", ".ape", ".alac", ".m4b", ".wv"}
FIELDS = ("title", "artist", "album", "albumartist")
MARKER = re.compile(r"[ÃÂâãäåæçèéïð][\u0080-\u00bf\u0152\u0153\u0160\u0161\u0178\u017d\u017e\u0192\u02c6\u02dc\u2010-\u203c\u20ac\u2122]")
BAD = re.compile(r"[\ufffd\x80-\x9f]")

def score(s):
    return 3 * len(MARKER.findall(s)) + 2 * len(BAD.findall(s))

def inspect(s):
    """Return conservative, reversible UTF-8 recovery proposals, never guesses."""
    if "\ufffd" in s:
        return {"reason": "replacement_character", "candidates": []}
    if score(s) == 0:
        return None
    results = {}
    for encoding in ("cp1252", "latin-1"):
        try:
            restored = s.encode(encoding).decode("utf-8")
        except UnicodeError:
            continue
        if restored != s and score(restored) == 0 and not any(
            unicodedata.category(ch) in {"Cc", "Cs"} for ch in restored
        ):
            results.setdefault(restored, []).append(encoding)
    if results:
        return {"reason": "possible_utf8_misdecode", "candidates": [
            {"text": value, "via": encodings} for value, encodings in results.items()
        ]}
    if BAD.search(s):
        return {"reason": "suspicious_control_character", "candidates": []}
    return None

def skip_link(p):
    if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
        return True
    # Windows junctions/reparse points also on Python 3.10–3.11.
    return bool(getattr(p.lstat(), "st_file_attributes", 0) & 0x400)

def scan(folder, read_tags=True):
    if read_tags:
        from mutagen import File
    findings, errors = [], []
    scanned = checked_tags = 0
    def err(p, reason):
        errors.append({"path": str(Path(p).relative_to(folder)), "reason": reason})
    def walk_error(exc):
        err(exc.filename or folder, type(exc).__name__)
    for base, dirs, files in os.walk(folder, followlinks=False, onerror=walk_error):
        def keep(p):
            try:
                return not skip_link(p)
            except OSError as exc:
                err(p, type(exc).__name__)
                return False
        dirs[:] = sorted(d for d in dirs if keep(Path(base, d)))
        for name in sorted(files):
            p = Path(base, name)
            if p.suffix.lower() not in AUDIO or not keep(p):
                continue
            scanned += 1
            def add(field, value):
                hit = inspect(value)
                if hit:
                    findings.append({"path": str(p.relative_to(folder)), "field": field, "original": value, **hit})
            add("filename", p.stem)
            if read_tags:
                try:
                    media = File(p, easy=True)
                    if media is None:
                        err(p, "unrecognized_audio")
                        continue
                    checked_tags += 1
                    raw = media.tags or {}
                    if type(media).__name__ == "WAVE" or type(media).__name__ == "AIFF":
                        keys = {"title": "TIT2", "artist": "TPE1", "album": "TALB", "albumartist": "TPE2"}
                        raw = {field: getattr(raw.get(k), "text", []) for field, k in keys.items()}
                    for field in FIELDS:
                        vals = raw.get(field, [])
                        for val in vals if isinstance(vals, (list, tuple)) else [vals]:
                            if isinstance(val, str):
                                add(field, val)
                except Exception as exc:
                    # Malformed audio must not terminate a whole batch.
                    err(p, type(exc).__name__)
    return {"schema_version": 1, "files_scanned": scanned, "files_with_readable_metadata": checked_tags,
            "filename_only": not read_tags, "findings": findings, "errors": errors}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Existing directory to scan recursively")
    parser.add_argument("--filename-only", action="store_true", help="Skip audio metadata; no dependencies needed")
    args = parser.parse_args(argv)
    try:
        folder = args.folder.absolute()
        if skip_link(folder) or not folder.is_dir():
            parser.error("folder must be a directory (not a symbolic link or reparse point)")
        # ASCII-escaped JSON remains lossless across Windows console encodings.
        print(json.dumps(scan(folder, not args.filename_only), indent=2, ensure_ascii=True))
    except ModuleNotFoundError as exc:
        if exc.name != "mutagen":
            raise
        parser.error("install Mutagen with: py -m pip install -r requirements.txt (or use --filename-only)")
    except OSError as exc:
        parser.error(str(exc))
    return 0

if __name__ == "__main__":
    sys.exit(main())

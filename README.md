# Music Tag Audit / 音樂亂碼檢查工具

A read-only Python CLI for flagging likely UTF-8 mojibake in audio filenames and common metadata. It never renames files, edits tags, uploads audio, or contacts external services. It skips symlinks and Windows reparse points found while scanning.

## Windows (PowerShell)
Requires Python 3.10 or later. From the project folder:

    py -m pip install -r requirements.txt
    py audit.py "D:\Music" > "$env:TEMP\music-tag-audit.json"

To scan only filenames without installing any dependencies:

    py audit.py "D:\Music" --filename-only

Use a JSON viewer to read the report; Unicode characters may appear escaped in the raw file. The report includes relative filenames and original tag values, so don't share it without checking it first. Review the errors list as well as the findings; zero findings is not proof that everything was readable.

## Limits
This initial release only proposes reversible UTF-8 repairs from Windows-1252 or Latin-1. It doesn't identify songs by sound, guess older Asian encodings such as Big5 or Shift-JIS, or restore text already replaced by U+FFFD. Suggestions need human review. File types and tags depend on what Mutagen can read. Commands run on Windows syntax; use python3 in place of py on other systems.

## Tests
    py -m unittest -v

Synthetic fixtures only; no sample recordings or personal files are included.

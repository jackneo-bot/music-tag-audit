import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave

from audit import inspect, scan

class AuditTests(unittest.TestCase):
    def test_clean_unicode(self):
        for s in ("正常歌曲", "こんにちは", "Café", "Ångström", "Björk"):
            self.assertIsNone(inspect(s))
    def test_reversible_chinese_and_japanese(self):
        for s, codec in (("中文測試", "latin-1"), ("こんにちは", "latin-1"), ("café", "cp1252")):
            hit = inspect(s.encode().decode(codec))
            self.assertIn(s, [c["text"] for c in hit["candidates"]])
    def test_unrecoverable(self):
        self.assertEqual(inspect("broken\ufffd")["candidates"], [])
    def test_cli_and_content_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            name = "café".encode().decode("cp1252") + ".mp3"
            p = root / name
            original = b"fake media; fixture, not music"
            p.write_bytes(original)
            (root / "ignore.txt").write_bytes(original)
            proc = subprocess.run([sys.executable, str(Path(__file__).with_name("audit.py")), d, "--filename-only"],
                                  capture_output=True, check=True)
            data = json.loads(proc.stdout)
            self.assertEqual(data["files_scanned"], 1)
            self.assertEqual(data["findings"][0]["candidates"][0]["text"], "café")
            self.assertEqual(p.read_bytes(), original)
            self.assertEqual(len(list(root.iterdir())), 2)
    def test_wav_metadata_and_bad_audio(self):
        from mutagen.wave import WAVE
        from mutagen.id3 import TIT2
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = root / "normal.wav"
            with wave.open(str(p), "wb") as f:
                f.setparams((1, 2, 8000, 1, "NONE", "not compressed"))
                f.writeframes(b"\0\0")
            w = WAVE(p)
            w.add_tags()
            w.tags.add(TIT2(encoding=3, text=["café".encode().decode("cp1252")]))
            w.save()
            original = p.read_bytes()
            (root / "bad.mp3").write_bytes(b"bad content")
            data = scan(root)
            self.assertEqual(data["files_scanned"], 2)
            self.assertEqual(data["files_with_readable_metadata"], 1)
            self.assertEqual(data["findings"][0]["field"], "title")
            self.assertEqual(data["findings"][0]["candidates"][0]["text"], "café")
            self.assertEqual(len(data["errors"]), 1)
            self.assertEqual(p.read_bytes(), original)
    def test_does_not_follow_links(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as other:
            root = Path(d)
            external = Path(other) / "café.mp3"
            external.touch()
            try:
                (root / "linked.mp3").symlink_to(external)
                (root / "linked-dir").symlink_to(other, target_is_directory=True)
            except OSError:
                self.skipTest("symlink unavailable")
            self.assertEqual(scan(root, False)["files_scanned"], 0)

if __name__ == "__main__":
    unittest.main()

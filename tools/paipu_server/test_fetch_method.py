import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import server


class FetchMethodTest(unittest.TestCase):
    def test_tensoul_base_exception_is_published_as_a_failed_job(self):
        class LoginFailure(BaseException):
            pass

        with tempfile.TemporaryDirectory() as tmp:
            jobs = {"failed-job": {"status": "queued", "progress": 0}}
            with (patch.object(server, "JOBS", jobs),
                  patch.object(server, "PAIPU_JOBS_DIR", Path(tmp)),
                  patch.object(server, "download_with_tensoul",
                               side_effect=LoginFailure("private-account private-password 151"))):
                server.analyze_job(
                    "failed-job", "https://game.maj-soul.com/1/?paipu=dummy", 0,
                    username="private-account", password="private-password", fetch_method="tensoul",
                )
            self.assertEqual(jobs["failed-job"]["status"], "error")
            self.assertIn("151", jobs["failed-job"]["error"])
            self.assertNotIn("private-password", str(jobs))
            self.assertNotIn("private-account", str(jobs))

    def test_reward_calculator_is_loaded_from_mortal_file_path(self):
        module = server._load_reward_calculator_module()

        self.assertTrue(hasattr(module, "tenhou_log_to_mjai_log"))
        self.assertTrue(hasattr(module, "download_majsoul_tenhou_log"))

    def test_server_avoids_bare_reward_calculator_import_for_pylance(self):
        source = Path(server.__file__).read_text(encoding="utf-8")

        self.assertNotIn("from reward_calculator import", source)

    def test_reviewer_failure_preserves_previous_mjai_output(self):
        reward_calculator = server._load_reward_calculator_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reviewer = root / "reviewer.exe"
            source = root / "source.json"
            output = root / "log.json"
            reviewer.write_bytes(b"")
            source.write_text("{}", encoding="utf-8")
            output.write_text("previous", encoding="utf-8")
            failure = reward_calculator.subprocess.CalledProcessError(1, [str(reviewer)])

            with patch.object(reward_calculator.subprocess, "run", side_effect=failure):
                with self.assertRaises(reward_calculator.subprocess.CalledProcessError):
                    reward_calculator.tenhou_log_to_mjai_log(source, output, reviewer_exe=reviewer)

            self.assertEqual(output.read_text(encoding="utf-8"), "previous")
            self.assertEqual(list(root.glob(".*.tmp")), [])

    def test_reviewer_writes_to_temporary_file_with_timeout(self):
        reward_calculator = server._load_reward_calculator_module()
        captured = {}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reviewer = root / "reviewer.exe"
            source = root / "source.json"
            output = root / "log.json"
            reviewer.write_bytes(b"")
            source.write_text("{}", encoding="utf-8")

            def fake_run(command, **kwargs):
                temporary = Path(command[command.index("--mjai-out") + 1])
                temporary.write_text("fresh", encoding="utf-8")
                captured.update(kwargs)

            with patch.object(reward_calculator.subprocess, "run", side_effect=fake_run):
                reward_calculator.tenhou_log_to_mjai_log(source, output, reviewer_exe=reviewer)

            self.assertEqual(output.read_text(encoding="utf-8"), "fresh")
            self.assertEqual(captured["timeout"], reward_calculator.REVIEWER_TIMEOUT_SECONDS)
            self.assertEqual(list(root.glob(".*.tmp")), [])

    def run_job_with_patches(self, fetch_method, tensoul_source=None):
        calls = []

        def fake_remote(url, source_path, status_callback=None):
            calls.append("remote")
            source_path.write_text(
                json.dumps({
                    "ver": "2.3",
                    "name": ["a", "b", "lastkasd", "d"],
                    "log": [],
                    "_target_actor": 2,
                }),
                encoding="utf-8",
            )
            if status_callback:
                status_callback("ready")

        def fake_tensoul(url, source_path, username=None, password=None, status_callback=None):
            calls.append("tensoul")
            if status_callback:
                status_callback("登录雀魂（本地）", 30)
            source_path.write_text(
                json.dumps(
                    tensoul_source
                    or {"ratingc": "PF4", "name": ["a", "b", "c", "d"],
                        "_account_seats": {"18920167": 2, "123": 0}, "_self_account_id": 123}
                ),
                encoding="utf-8",
            )

        def fake_convert(source_path, mjai_path, player_id):
            calls.append("convert")
            self.assertEqual(player_id, 2)
            mjai_path.write_text("[]", encoding="utf-8")

        def fake_mapping(mjai, mapped, player, model_name="mortal.pth"):
            self.assertEqual(player, 2)
            mapped.write_text("{}", encoding="utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            jobs_dir = Path(tmp) / "jobs"
            current_dir = Path(tmp) / "current"
            with (
                patch.object(server, "PAIPU_JOBS_DIR", jobs_dir),
                patch.object(server, "CURRENT_DATA_DIR", current_dir),
                patch.object(server, "download_with_remote_service", fake_remote),
                patch.object(server, "download_with_tensoul", fake_tensoul),
                patch.object(server, "convert_tenhou_to_mjai", fake_convert),
                patch.object(server, "run_mortal_mapping", fake_mapping),
                patch.object(server, "cleanup_legacy_current_outputs"),
            ):
                with server.JOBS_LOCK:
                    server.JOBS["job"] = {
                        "job_id": "job",
                        "status": "queued",
                        "step": "排队中",
                        "progress": 0,
                        "created_at": 0,
                        "updated_at": 0,
                    }

                server.analyze_job(
                    "job",
                    "https://game.maj-soul.com/1/?paipu=260213-b409422a-54ad-4699-a9fe-23f9ed4c2390_a48969976",
                    "auto",
                    username="u",
                    password="p",
                    fetch_method=fetch_method,
                    model_name="custom.pth",
                )
                if server.JOBS["job"]["status"] == "done":
                    config = json.loads((current_dir / "mortal-viewer-config.json").read_text(encoding="utf-8"))
                    history = json.loads((jobs_dir / "job" / "metadata.json").read_text(encoding="utf-8"))
                    self.assertEqual(config["player_id"], 2)
                    self.assertEqual(history["player_id"], 2)

        return calls, server.JOBS["job"]

    def test_remote_method_downloads_tenhou_then_converts_to_mjai(self):
        calls, job = self.run_job_with_patches("remote")

        self.assertEqual(calls, ["remote", "convert"])
        self.assertEqual(job["status"], "done")
        self.assertEqual(job["player_id"], 2)

    def test_tensoul_method_skips_remote_service_and_converts_tenhou_log(self):
        calls, job = self.run_job_with_patches("tensoul")

        self.assertEqual(calls, ["tensoul", "convert"])
        self.assertEqual(job["status"], "done")
        self.assertEqual(job["player_id"], 2)

    def test_unidentified_perspective_stops_before_conversion_and_analysis(self):
        calls, job = self.run_job_with_patches(
            "tensoul", {"ratingc": "PF4", "name": ["east", "south", "west", "north"]},
        )
        self.assertEqual(calls, ["tensoul"])
        self.assertEqual(job["status"], "error")
        self.assertIn("无法确认分析视角", job["error"])
        self.assertIn("0：east", job["error"])
        self.assertIn("3：north", job["error"])

    def test_tensoul_three_player_log_stops_before_reviewer_with_clear_message(self):
        calls, job = self.run_job_with_patches(
            "tensoul",
            {
                "ratingc": "PF3",
                "name": ["a", "b", "c"],
                "rule": {"disp": "三麻 铜之间"},
            },
        )

        self.assertEqual(calls, ["tensoul"])
        self.assertEqual(job["status"], "error")
        self.assertEqual(job["error"], server.THREE_PLAYER_UNSUPPORTED_MESSAGE)

    def test_three_player_detection_accepts_four_player_and_rejects_common_pf3_signals(self):
        server.reject_unsupported_three_player({
            "ratingc": "PF4",
            "name": ["a", "b", "c", "d"],
            "rule": {"disp": "四麻 东风"},
        })
        for source in (
            {"ratingc": "PF3", "name": ["a", "b", "c", "d"]},
            {"name": ["a", "b", "c"]},
            {"name": ["a", "b", "c", "d"], "rule": {"disp": "三麻 东风"}},
            {"name": ["a", "b", "c", "d"], "rule": {"disp": "3-Player East"}},
        ):
            with self.subTest(source=source):
                with self.assertRaisesRegex(server.UnsupportedThreePlayerError, "暂不支持三麻"):
                    server.reject_unsupported_three_player(source)

    def test_available_model_names_are_listed_from_model_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_dir = root / "mj_model"
            model_dir.mkdir()
            (model_dir / "b.pth").write_text("", encoding="utf-8")
            (model_dir / "a.pth").write_text("", encoding="utf-8")
            (model_dir / "note.txt").write_text("", encoding="utf-8")
            with patch.object(server, "MODEL_DIR", model_dir):
                self.assertEqual(server.available_model_names(), ["a.pth", "b.pth"])

    def test_resolve_model_path_rejects_paths_outside_model_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            model_dir = Path(tmp) / "mj_model"
            model_dir.mkdir()
            (model_dir / "mortal.pth").write_text("", encoding="utf-8")
            with patch.object(server, "MODEL_DIR", model_dir):
                with self.assertRaises(ValueError):
                    server.resolve_model_path("../mortal.pth")

                self.assertEqual(server.resolve_model_path("mortal.pth"), (model_dir / "mortal.pth").resolve())


if __name__ == "__main__":
    unittest.main()

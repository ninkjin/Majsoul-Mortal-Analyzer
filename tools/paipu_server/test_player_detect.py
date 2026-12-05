import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import server
from server import account_id_from_paipu, resolve_player_id


class PlayerDetectTest(unittest.TestCase):
    def test_rejects_boolean_player_id(self):
        with self.assertRaisesRegex(ValueError, "player_id"):
            server.resolve_player_id("unused.json", True)

    def test_paipu_input_has_safe_length_and_character_limits(self):
        with self.assertRaisesRegex(ValueError, "过长"):
            server.extract_paipu("https://game.maj-soul.com/1/?paipu=" + "a" * 513)
        with self.assertRaisesRegex(ValueError, "控制字符"):
            server.extract_paipu("https://game.maj-soul.com/1/?paipu=abc%00def")
        self.assertEqual(len(server.safe_name("a" * 1000)), server.MAX_SAFE_NAME_CHARS)

    def test_auto_detection_parses_source_json_only_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "game.source.json"
            source.write_text(json.dumps({"name": ["a", "target", "c", "d"]}), encoding="utf-8")
            real_loads = json.loads
            with patch.object(server.json, "loads", wraps=real_loads) as loads:
                player_id = server.resolve_player_id(source, "auto", player_name="target")

        self.assertEqual(player_id, 1)
        self.assertEqual(loads.call_count, 1)

    def test_decodes_account_id_from_paipu_suffix(self):
        paipu = "260213-b409422a-54ad-4699-a9fe-23f9ed4c2390_a48969976"

        self.assertEqual(account_id_from_paipu(paipu), 18920167)

    def test_auto_detects_legacy_source_seat_from_paipu_suffix(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "game.source.json"
            source.write_text(json.dumps({
                "Game": {
                    "accounts": [
                        {"seat": 1, "accountId": 14150605, "nickname": "other"},
                        {"accountId": 18920167, "nickname": "lastkasd"},
                    ]
                }
            }), encoding="utf-8")

            self.assertEqual(
                resolve_player_id(
                    source,
                    "auto",
                    "",
                    "260213-b409422a-54ad-4699-a9fe-23f9ed4c2390_a48969976",
                ),
                0,
            )

    def test_detects_legacy_source_seat_by_nickname(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "game.source.json"
            source.write_text(json.dumps({
                "Game": {
                    "accounts": [
                        {"seat": 1, "nickname": "other"},
                        {"seat": 0, "nickname": "lastkasd"},
                    ]
                }
            }), encoding="utf-8")

            self.assertEqual(resolve_player_id(source, "auto", "lastkasd"), 0)

    def test_detects_tenhou_name_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "game.tenhou.json"
            source.write_text(json.dumps({"name": ["a", "b", "lastkasd", "d"]}), encoding="utf-8")

            self.assertEqual(resolve_player_id(source, "auto", "lastkasd"), 2)

    def test_uses_remote_service_target_actor(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "game.tenhou.json"
            source.write_text(
                json.dumps({"ver": "2.3", "name": ["a", "b", "c", "d"], "log": [], "_target_actor": 2}),
                encoding="utf-8",
            )

            self.assertEqual(resolve_player_id(source, "auto", "", "paipu=with_suffix"), 2)

    def test_missing_account_mapping_does_not_silently_select_east(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "game.tenhou.json"
            source.write_text(json.dumps({"name": ["lastkasd", "b", "c", "d"]}), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "手动选择玩家 ID.*0：lastkasd.*3：d"):
                resolve_player_id(
                    source,
                    "auto",
                    "",
                    "260213-b409422a-54ad-4699-a9fe-23f9ed4c2390_a48969976",
                )

    def resolve(self, data, paipu="", name="", requested="auto"):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.json"
            source.write_text(json.dumps(data), encoding="utf-8")
            return resolve_player_id(source, requested, name, paipu)

    def test_link_suffix_no_longer_bypasses_nickname_fallback(self):
        self.assertEqual(self.resolve(
            {"name": ["a", "b", "target", "d"]},
            "record_a48969976", "target",
        ), 2)

    def test_link_owner_wins_over_fetching_account_for_every_seat(self):
        for seat in range(4):
            with self.subTest(seat=seat):
                self.assertEqual(self.resolve({
                    "_account_seats": {"18920167": seat, "123": (seat + 1) % 4},
                    "_self_account_id": 123,
                }, "record_a48969976"), seat)

    def test_self_account_is_only_used_when_link_has_no_target(self):
        data = {"_account_seats": {"123": 3}, "_self_account_id": 123,
                "name": ["a", "b", "c", "self"]}
        self.assertEqual(self.resolve(data), 3)
        with self.assertRaisesRegex(ValueError, "无法确认"):
            self.resolve(data, "record_a48969976")
        data["_self_account_id"] = 456
        with self.assertRaisesRegex(ValueError, "无法确认"):
            self.resolve(data)

    def test_manual_seat_overrides_remote_and_local_metadata(self):
        for seat in range(4):
            self.assertEqual(self.resolve({"_target_actor": (seat + 1) % 4},
                                          requested=str(seat)), seat)

    def test_remote_target_and_unique_nickname_behavior_are_preserved(self):
        for seat in range(4):
            self.assertEqual(self.resolve({"_target_actor": seat}), seat)
        self.assertEqual(self.resolve({"name": ["a", "TARGET", "target two", "d"]},
                                      name="target"), 1)
        self.assertEqual(self.resolve({"name": ["a", "b", "c", "my target"]},
                                      name="target"), 3)

    def test_ambiguous_nicknames_require_manual_selection(self):
        for names in (["a", "same", "same", "d"],
                      ["a", "same one", "same two", "d"]):
            with self.subTest(names=names), self.assertRaisesRegex(ValueError, "多个玩家"):
                self.resolve({"name": names}, name="same")

    def test_invalid_or_conflicting_account_seats_are_not_guessed(self):
        for seat in (-1, 4, True, "2", None):
            with self.subTest(seat=seat), self.assertRaisesRegex(ValueError, "无法确认"):
                self.resolve({"_account_seats": {"18920167": seat},
                              "name": ["a", "b", "c", "d"]}, "record_a48969976")
        with self.assertRaisesRegex(ValueError, "无法确认"):
            self.resolve({"_account_seats": {"18920167": 2},
                          "Game": {"accounts": [{"accountId": 18920167, "seat": 1}]}},
                         "record_a48969976")

    def test_manual_player_id_still_works(self):
        self.assertEqual(resolve_player_id(Path("missing.json"), "3", ""), 3)


if __name__ == "__main__":
    unittest.main()

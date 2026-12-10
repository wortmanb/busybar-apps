"""Regression tests for PR #1 review findings."""
import http.client
import io
import json
import os
import time
import unittest
from unittest import mock

import app

CFG = {"unit": "F", "channels": {"1": {"label": "A"}}}


def snap(t, ts):
    return {"unit": "F", "updated_at": ts, "channels": [{"id": "1", "temperature": t}]}


def run_main(argv, reads, config=CFG, loads=None):
    """Run main() for len(reads) frames; return list of rendered element lists."""
    frames, it = [], iter(reads)

    def src(*a, **k):
        v = next(it)
        if callable(v):
            v = v()
        if isinstance(v, BaseException):
            raise v
        return v

    def sleep(_):
        if len(frames) >= len(reads):
            raise KeyboardInterrupt

    with mock.patch("sys.argv", ["app.py"] + argv), \
            mock.patch.object(app, "load_source", side_effect=loads or (lambda s, **k: config if s == "c" else src())), \
            mock.patch.object(app, "send", side_effect=lambda h, e=None: frames.append(e) if e else None), \
            mock.patch("time.sleep", side_effect=sleep), \
            mock.patch("signal.signal"):
        app.main()
    return frames


def texts(elements):
    return [e["text"] for e in elements if e["type"] == "text"]


class ReviewTests(unittest.TestCase):
    def test_g1_now_read_after_poll(self):
        clock = [150.0]  # reading stamped 100 is fresh at 150, stale at 300
        slow = mock.Mock(side_effect=lambda: (clock.__setitem__(0, 300.0), snap(200, 100))[1])
        with mock.patch("time.time", side_effect=lambda: clock[0]):
            frames = run_main(["--source", "s", "--config", "c"], [slow])
        self.assertIn("1!", texts(frames[0]))

    def test_g2_http_exception_is_source_error(self):
        frames = run_main(["--source", "s", "--config", "c"],
                          [http.client.IncompleteRead(b""), snap(200, 10 ** 12)])
        self.assertIn("SOURCE ERROR", "".join(texts(frames[0])))
        self.assertEqual(len(frames), 2)

    def test_g2_cloud_and_ha(self):
        with mock.patch.dict(os.environ, {"FIREBOARD_TOKEN": "t"}):
            cfg = {"channels": {"1": {"device_uuid": "u", "channel": 1}}}
            source = app.CloudSource(cfg)
            with mock.patch.object(source.opener, "open", side_effect=http.client.IncompleteRead(b"")):
                self.assertEqual(source.read(), {"channels": []})
            self.assertEqual(source.status, "OFFLINE")
        with mock.patch.dict(os.environ, {"FIREBOARD_HA_TOKEN": "t"}):
            source = app.HomeAssistantSource({"channels": {"1": {"entity_id": "sensor.x"}}})
            with mock.patch.object(source.opener, "open", side_effect=http.client.IncompleteRead(b"")):
                source.read()
            self.assertEqual(source.status, "PARTIAL")

    def test_s1_config_fetch_has_no_bridge_token(self):
        seen = []

        class Opener:
            def open(self, request, timeout=None):
                seen.append(request.get_header("Authorization"))
                return io.BytesIO(b"{}")

        with mock.patch.dict(os.environ, {"FIREBOARD_BRIDGE_TOKEN": "secret"}), \
                mock.patch("urllib.request.build_opener", return_value=Opener()):
            app.load_source("https://example.com/config.json")
            app.load_source("https://example.com/data.json", bridge_token=True)
        self.assertEqual(seen, [None, "Bearer secret"])

    def test_s2_huge_int(self):
        with self.assertRaises(ValueError):
            app.number(10 ** 400)
        frames = run_main(["--source", "s", "--config", "c"], [snap(10 ** 400, 10 ** 12)])
        self.assertIn("SOURCE ERROR", "".join(texts(frames[0])))

    def test_s3_recursion_error(self):
        frames = run_main(["--source", "s", "--config", "c"], [RecursionError(), snap(200, 10 ** 12)])
        self.assertIn("SOURCE ERROR", "".join(texts(frames[0])))
        deep = "[" * 100000 + "]" * 100000
        with mock.patch("builtins.open", mock.mock_open(read_data=deep)):
            with self.assertRaises(RecursionError):
                app.load_source("deep.json")  # main() treats this as an ingestion error

    def test_s4_interval_max(self):
        for value in ("3601", "1e9"):
            with mock.patch("sys.argv", ["app.py", "--interval", value]), \
                    mock.patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit) as ctx:
                app.main()
            self.assertEqual(ctx.exception.code, 2)

    def test_s5_scheme_case_insensitive(self):
        seen = []

        class Opener:
            def open(self, request, timeout=None):
                seen.append(request.full_url)
                return io.BytesIO(b"{}")

        with mock.patch("urllib.request.build_opener", return_value=Opener()):
            app.load_source("HTTPS://example.com/x.json")
        self.assertEqual(seen, ["HTTPS://example.com/x.json"])

    def test_s7_older_snapshot_rejected(self):
        big = int(time.time())
        frames = run_main(["--source", "s", "--config", "c"],
                          [snap(200, big), snap(150, big - 5), snap(210, big + 5)])
        self.assertIn("200", texts(frames[0]))
        self.assertIn("SOURCE ERROR", "".join(texts(frames[1])))
        self.assertIn("210", texts(frames[2]))


class LabelCollisionTests(unittest.TestCase):
    def parse(self, labels, roles=None):
        chans = {str(i): {"label": l, **({"role": roles[i]} if roles else {})}
                 for i, l in enumerate(labels)}
        data = {"unit": "F", "updated_at": 1, "channels": []}
        return app.parse(data, {"channels": chans}, 1)

    def test_collision_rejected(self):
        for pair in (("ABCDE", "ABCDF"), ("FOOD A", "FOOD B"), ("abcd", "ABCD")):
            with self.assertRaisesRegex(ValueError, pair[0].upper()[:4]):
                self.parse(pair)

    def test_distinct_accepted(self):
        self.assertEqual([p.label for p in self.parse(["ABCDE", "BCDEF"])], ["ABCD", "BCDE"])

    def test_hidden_ignored(self):
        self.assertEqual(len(self.parse(["ABCDE", "ABCDF"], ["food", "ignore"])), 1)

    def test_demo_and_samples(self):
        empty = {"unit": "F", "updated_at": 1, "channels": []}
        app.parse(empty, app.DEMO_CONFIG, 1)
        with open(os.path.join(os.path.dirname(__file__), "config.json")) as f:
            cfg = json.load(f)
        app.parse(empty, cfg, 1)


def two(a, b):
    return {"unit": "F", "channels": [{"id": "1", "temperature": 200, "updated_at": a},
                                      {"id": "2", "temperature": 150, "updated_at": b}]}


TWO = {"unit": "F", "channels": {"1": {"label": "A"}, "2": {"label": "B"}}}


class StampTests(unittest.TestCase):
    def test_missing_newest_probe_not_rejected(self):
        n = int(time.time())
        one = {"unit": "F", "channels": [{"id": "2", "temperature": 150, "updated_at": n - 10}]}
        frames = run_main(["--source", "s", "--config", "c"],
                          [two(n, n - 10), one], config=TWO)
        self.assertNotIn("SOURCE ERROR", "".join(texts(frames[1])))

    def test_null_channel_stamp_not_inherited(self):
        data = {"updated_at": 1000, "channels": [{"id": "1", "updated_at": None}, {"id": "2"}]}
        self.assertEqual(app.snapshot_stamps(data), {"2": 1000.0})

    def test_null_then_actual_older_stamp_accepted(self):
        n = int(time.time())
        first = {"unit": "F", "updated_at": n, "channels": [{"id": "1", "temperature": 200, "updated_at": None}]}
        second = {"unit": "F", "updated_at": n + 10, "channels": [{"id": "1", "temperature": 200, "updated_at": n - 5}]}
        frames = run_main(["--source", "s", "--config", "c"], [first, second])
        self.assertNotIn("SOURCE ERROR", "".join(texts(frames[1])))

    def test_future_stamp_not_recorded(self):
        n = int(time.time())
        frames = run_main(["--source", "s", "--config", "c"],
                          [snap(200, n + 10 ** 6), snap(200, n)])
        self.assertNotIn("SOURCE ERROR", "".join(texts(frames[1])))

    def test_huge_timestamp_does_not_raise(self):
        data = {"updated_at": 10**400, "channels": [{"id": "1", "updated_at": 10**400}]}
        self.assertEqual(app.snapshot_stamps(data), {})

    def test_per_probe_stamps(self):
        data = {"updated_at": 5, "channels": [{"id": "1", "updated_at": 1000}, {"id": "2", "updated_at": 990}, {"id": "3"}]}
        self.assertEqual(app.snapshot_stamps(data), {"1": 1000.0, "2": 990.0, "3": 5.0})


if __name__ == "__main__":
    unittest.main()

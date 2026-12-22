import json
import unittest
from pathlib import Path
from itertools import combinations, product
from waves import plan


class Tests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path("cluster.json").read_text())

    def test_greedy_trap(self):
        waves = plan(self.data)["waves"]
        self.assertEqual([w["hosts"] for w in waves], [["a", "d"], ["b", "c"]])
        self.assertEqual(waves[0]["spare_votes"]["billing"], 0)

    def test_no_partial_plan(self):
        r = plan(dict(self.data, offline=["e"]))
        self.assertEqual(r["blocked"], {"a": ["orders"], "c": ["orders"]})
        self.assertEqual(r["waves"], [])

    def test_existing_loss(self):
        self.assertEqual(
            plan(dict(self.data, targets=[], offline=["a", "e"]))["lost_quorum"],
            ["orders"],
        )

    def test_even_group(self):
        self.assertEqual(len(plan({"groups": {"db": list("abcd")}})["waves"]), 4)

    def test_validation(self):
        for patch in (
            dict(parallel=True),
            dict(offline=["a"]),
            dict(targets=["q"]),
            dict(targets=["a", "a"]),
            dict(offine=[]),
        ):
            with self.assertRaises(ValueError):
                plan(dict(self.data, **patch))

    def test_every_four_host_graph(self):
        edges = list(combinations(range(4), 2))
        for mask in range(64):
            pairs = [p for i, p in enumerate(edges) if mask & (1 << i)]
            groups = {
                str(i): [str(a), str(b), "spare"] for i, (a, b) in enumerate(pairs)
            }
            groups.update({f"single{i}": [str(i), "x", "y"] for i in range(4)})
            optimal = next(
                n
                for n in range(1, 5)
                if any(
                    all(colors[a] != colors[b] for a, b in pairs)
                    for colors in product(range(n), repeat=4)
                )
            )
            result = plan(dict(groups=groups, targets=list("0123"), parallel=4))
            self.assertEqual(len(result["waves"]), optimal)
            self.assertEqual(
                sorted(h for w in result["waves"] for h in w["hosts"]), list("0123")
            )
            self.assertTrue(
                all(min(w["spare_votes"].values()) >= 0 for w in result["waves"])
            )

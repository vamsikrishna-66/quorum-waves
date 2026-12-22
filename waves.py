"""Plan rolling maintenance for overlapping replica groups."""

import argparse
import json
from functools import lru_cache
from itertools import combinations
from pathlib import Path


def names(value, field):
    if (
        not isinstance(value, list)
        or any(not isinstance(x, str) or not x.strip() for x in value)
        or len(set(value)) != len(value)
    ):
        raise ValueError(f"{field} must contain distinct nonblank names")
    return set(value)


def plan(data):
    if not isinstance(data, dict) or set(data) - {
        "groups",
        "offline",
        "targets",
        "parallel",
    }:
        raise ValueError("invalid configuration fields")
    groups = data.get("groups")
    if not isinstance(groups, dict) or not groups:
        raise ValueError("groups must be a nonempty object")
    replicas = {k: names(v, k) for k, v in groups.items()}
    if any(not k.strip() or not v for k, v in replicas.items()):
        raise ValueError("empty group or group name")
    fleet = set.union(*replicas.values())
    down = names(data.get("offline", []), "offline")
    targets = names(data.get("targets", sorted(fleet - down)), "targets")
    limit = data.get("parallel", 2)
    if type(limit) is not int or not 1 <= limit <= 6 or len(targets) > 16:
        raise ValueError("support 1-6 parallel hosts and up to 16 targets")
    if not (down | targets) <= fleet or targets & down:
        raise ValueError("unknown host or offline maintenance target")

    slack = {k: len(v - down) - (len(v) // 2 + 1) for k, v in replicas.items()}
    failed = sorted(k for k, s in slack.items() if s < 0)
    blocked = {
        x: sorted(k for k, v in replicas.items() if x in v and slack[k] <= 0)
        for x in sorted(targets)
    }
    blocked = {x: v for x, v in blocked.items() if v}
    if failed or blocked:
        return dict(safe=False, lost_quorum=failed, blocked=blocked, waves=[])

    hosts = sorted(targets)
    masks = {
        k: sum(1 << i for i, h in enumerate(hosts) if h in v)
        for k, v in replicas.items()
    }

    def margin(wave):
        return {k: slack[k] - (wave & m).bit_count() for k, m in masks.items()}

    @lru_cache(None)
    def solve(left):
        if not left:
            return ()
        first = left & -left
        others = [1 << i for i in range(len(hosts)) if (left ^ first) & (1 << i)]
        lower = (left.bit_count() + limit - 1) // limit
        for k, m in masks.items():
            if slack[k]:
                lower = max(lower, ((left & m).bit_count() + slack[k] - 1) // slack[k])
        best = None
        for n in range(min(limit - 1, len(others)), -1, -1):
            for extra in combinations(others, n):
                wave = first + sum(extra)
                if min(margin(wave).values()) < 0:
                    continue
                candidate = (wave,) + solve(left ^ wave)
                if best is None or len(candidate) < len(best):
                    best = candidate
                    if len(best) == lower:
                        return best
        return best

    return dict(
        safe=True,
        waves=[
            dict(
                hosts=[h for i, h in enumerate(hosts) if w & (1 << i)],
                spare_votes=margin(w),
            )
            for w in solve((1 << len(hosts)) - 1)
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    try:
        result = plan(json.loads(args.config.read_text()))
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["safe"] else 1)

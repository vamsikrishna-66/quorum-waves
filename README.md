# Quorum Waves

Which hosts can reboot together when multiple services share the same machines? This offline planner minimizes the number of maintenance waves while keeping a strict majority of each group's voters online.

## Run

Use Python 3.10+ from the project directory. No third-party packages are required.

```sh
python waves.py cluster.json
python -m unittest -v
```

In the example, taking a and b together leaves c and d for separate windows because both vote in billing. Taking a with d and then b with c finishes in two windows. Add "offline": ["e"] to the top-level object to see why orders now blocks maintenance on a and c.

## Configuration and output

- groups maps each service to its distinct voting hosts. Omit nonvoting replicas.
- offline defaults to an empty list and applies throughout the schedule.
- targets defaults to all online hosts. Specify up to 16 distinct online targets.
- parallel caps simultaneous maintenance at 1 to 6 hosts, default 2.

The JSON report shows spare_votes above majority per service during each wave. Zero leaves no tolerance for further failures in that group. Exit 0 indicates a feasible plan, 1 reports blockers without a partial plan, and 2 indicates invalid input.

## Method and limits

The solver represents remaining hosts as a bit mask. Any valid partition has a wave containing the first remaining host. Enumerating only those first waves avoids permutations. Memoization reuses optimal suffixes and a lower bound from concurrency and per-group voting margins cuts off further search. Worst-case search is exponential. Tests compare all 64 four-host conflict graphs with an independent exhaustive coloring search.

This tool never contacts a cluster. It assumes fixed membership, equally weighted votes, reachable healthy replicas and full recovery between waves. Verify health and replication catch-up before each wave. Replan if conditions change. Quorum alone does not guarantee uninterrupted service.

"""Compare the same Persian LLM Eval scores with POSIX and mixed stored paths."""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path, PureWindowsPath

SOURCES = {
    "__init__.py": "12932f7b72fea5ea9ea9ae48292589d7838116a180f188f2d1331e47ed849193",
    "results.py": "8227290ecaeced3b74a889dbf7179bf5bdc10753f8d13622550b5c41ebef5afa",
}
RUNNERS = {
    "dfcdc194df7aaa2433ff470f9eeda18e99c65d569592d01c25204697ce105f46": "original",
    "5fcf8c1ce162a45b55f6de8b78236462f93e853a6b326beba0f047c6ac876d5f": "patched",
}
DATA_SHA = "87e010b270bbe339096e96dfd1edac1f95c13731d27f64ff49abb88b91ca4752"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(root, files):
    for name, sha in SOURCES.items():
        if digest(root / "persian_eval" / name) != sha:
            raise ValueError(f"Unexpected source for {name}")
    version = RUNNERS.get(digest(root / "persian_eval" / "leaderboard.py"))
    if version is None:
        raise ValueError("Expected the original or patched leaderboard.py")
    manifest = hashlib.sha256()
    for path in files:
        manifest.update(path.name.encode("utf-8") + b"\0")
        manifest.update(hashlib.sha256(path.read_bytes()).digest())
    if manifest.hexdigest() != DATA_SHA:
        raise ValueError("Expected the pinned results and leaderboard")
    return version


def scores(rows):
    return [
        (sum(track["n"] for track in r["task_scores"].values()), round(r["overall_score"], 6))
        for r in rows
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    repo = parser.parse_args().checkout.resolve()
    results = sorted(
        p
        for p in (repo / "results").glob("*.json")
        if p.name.endswith((".hard.json", ".public_eval.json"))
    )
    leaderboard = repo / "leaderboard" / "leaderboard.json"
    version = verify(repo, [*results, leaderboard])
    sys.path.insert(0, str(repo))
    from persian_eval.leaderboard import comparable_results, result_split  # noqa: PLC0415

    board = json.loads(leaderboard.read_bytes())
    published = {
        r["run"]: (r["items"], r["overall_score"]) for r in board["main"] + board["reference"]
    }
    print(version)
    for split in ("public_eval", "hard"):
        files = [p for p in results if p.name.endswith(f".{split}.json")]
        rows = [json.loads(p.read_bytes()) for p in files]
        control = scores(comparable_results(rows))
        if control != [published[p.stem] for p in files]:
            raise ValueError(f"Control does not reproduce the published {split} scores")

        older = [row for row in rows if row.get("outdated_samples")]
        for row in older:
            (path,) = row["run_config"]["data"]
            row["run_config"]["data"] = [str(PureWindowsPath(path))]
        mixed = scores(comparable_results(rows))
        lost_split = sum(result_split(r) != split for r in rows)
        shifts = [abs(a[1] - b[1]) for a, b in zip(control, mixed, strict=True)]
        print(f"{split}: {len(rows)} runs, {len(older)} paths converted")
        print(f"  Items per run before (count: runs): {dict(Counter(n for n, _ in control))}")
        print(f"  Items per run after  (count: runs): {dict(Counter(n for n, _ in mixed))}")
        print(f"  Unrecognized splits: {lost_split}")
        print(f"  Changed scores: {sum(shift > 0 for shift in shifts)}")
        print(f"  Largest absolute score change: {max(shifts):.6f}")
        if version == "patched" and (mixed != control or lost_split):
            raise ValueError("Mixed paths must leave the published scores and splits unchanged")

        if version == "patched":
            for prefix in ("C:", "C:\\data\\", "\\\\server\\share\\", "//data/", "//"):
                for row in older:
                    (current,) = row["run_config"]["data"]
                    filename = current.rsplit("/", 1)[-1].rsplit("\\", 1)[-1].removeprefix("C:")
                    row["run_config"]["data"] = [prefix + filename]
                if scores(comparable_results(rows)) != control or any(
                    result_split(r) != split for r in rows
                ):
                    raise ValueError(f"Results changed for path prefix {prefix!r}")
                print(f"  Preserved all splits, counts and scores for prefix {prefix!r}")


if __name__ == "__main__":
    main()

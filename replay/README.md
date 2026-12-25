# Do stored Windows paths change a Persian LLM Eval leaderboard?

**The published scores reproduce as stored.** This is a portability test. The control uses [the 79 committed public and hard runs at 962d4e3](https://github.com/heyparsadev/persian-llm-eval/tree/962d4e3ddad3375eca2b6954914bcc3c6d8889a8/results). The second pass changes only a path separator in the in-memory copies of 14 older results. On a POSIX host, the original code then changes 34 scores. The largest shift is 1.2476 percentage points.

## Why the path matters

The [run command](https://github.com/heyparsadev/persian-llm-eval/blob/962d4e3ddad3375eca2b6954914bcc3c6d8889a8/persian_eval/cli.py#L339) stores dataset paths in the format used on the machine that ran the evaluation. The [leaderboard](https://github.com/heyparsadev/persian-llm-eval/blob/962d4e3ddad3375eca2b6954914bcc3c6d8889a8/persian_eval/leaderboard.py#L105-L128) identifies each split from the dataset filename. When a question has been reworded, the leaderboard omits it for all runs of that split so they can be compared.

On Linux or macOS, taking a local basename of `data\persian_eval_v1.hard.jsonl` leaves the directory attached. The older runs lose their split, so the other runs keep questions the older runs could no longer answer.

| Split | Published question count per run | After changing stored paths, original code | Scores changed |
| --- | --- | --- | --- |
| public_eval | 128 | 7 runs at 128, 31 at 149 | 15 of 38 |
| hard | 116 | 7 runs at 116, 34 at 145 | 19 of 41 |

The patch recognizes both separators. With the same perturbation every run retains its split, count and score.

## Verify offline

Use Python 3.10+ with the standard library on Linux or macOS. From the directory containing this script, pass the root of a local checkout of the benchmark. Run once on `962d4e3ddad3375eca2b6954914bcc3c6d8889a8` and once on the version containing the fix. Both outputs are in [results.txt](results.txt).

```sh
python3 -I -B replay.py path/to/persian-llm-eval
```

The script verifies SHA-256 digests of the scorer source, the two sets of result files and the published leaderboard before importing the local package. It checks each run's item count and six-decimal score against the published row. Then it converts the one dataset path of every run with `outdated_samples` using `PureWindowsPath` and reruns `comparable_results`. Predictions, scores, answer keys and sample IDs stay unchanged. No data files are written. The report contains only aggregate counts and score differences.

This reproduces the path formatting on a POSIX host. It does not measure how often people transfer result files between operating systems.

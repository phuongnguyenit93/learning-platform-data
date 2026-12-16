# Balancing Shards Using Actual Test Duration

Splitting a test suite into multiple shards lets runners execute concurrently and shortens CI feedback time. However, having an equal number of tests in each shard does not mean equal runtime. A shard with a few long integration tests can cause the other shards to finish early and then wait for the last runner. To reduce wait time, tests must be distributed based on **actual measured duration**, while also accounting for startup overhead and resource constraints.

In testing operations, shard balancing is part of managing execution time and runner capacity. Duration data helps predict CI time, choose an appropriate worker count, identify slow tests, and detect when a change causes an unusual increase in suite runtime. Distribution results must be reproducible so the team can explain why a test was placed in a specific shard and re-run the same partitioning when investigating a failure.

## 1. Why Equal Test Counts Are Not Enough

Suppose 8 tests are split across 4 shards. Each shard receives exactly 2 tests, but the duration of each test differs:

| Shard | Tests | Total Duration |
| --- | --- | ---: |
| A | 2s + 3s | 5s |
| B | 4s + 5s | 9s |
| C | 6s + 7s | 13s |
| D | 8s + 40s | 48s |

The completion time of the entire parallel suite is roughly the time of the slowest shard, plus coordination and result collection overhead. In this example, three shards have already finished, yet CI still has to wait for shard D. Looking only at test counts will not reveal the imbalance.

The usual objective is to minimize the **makespan**—the time from when the shards start until the last shard finishes. Given a fixed total amount of work, we want to distribute it so that expected loads across shards are close, while keeping tests running under valid conditions without resource contention.

## 2. Collecting and Normalizing Durations

The most important input is historical duration keyed by a stable test identifier. For each test, store:

- Full test identifier, including module/package, class, and test name or test case ID.
- Start time, end time, and execution duration reported by the runner.
- Commit, branch, test suite version, and pipeline run ID.
- Runner image, machine type, CPU/RAM, operating system, and runtime.
- Environment, dataset or snapshot, configuration, and cache state if they affect duration.
- Pass/fail/skip/cancelled status, retry count, and timeout information.

Do not mix durations from different environments without recording those differences. A test running on a 16-vCPU runner can have a very different duration on a 2-vCPU runner. If multiple runner types are used, maintain separate metrics per runner type or normalize using a validated model.

**Measure the same quantity:** if the goal is to balance shard wait time, use the wall-clock time the runner actually spends on the test, including I/O and external service waits. Pure CPU time can be useful for performance analysis, but it does not fully reflect completion time. Also separate shared setup time, container startup, dependency installation, and artifact collection if those costs occur once per shard.

### Choosing an Estimate from History

A test can run faster or slower depending on system load. Therefore, scheduling should not rely on a single measurement. The following statistics can be used:

| Estimation Method | When Suitable | Caveats |
| --- | --- | --- |
| Median of recent runs | Durations have occasional outliers | Less skewed by a single sudden slowdown |
| Time-weighted average | Durations change gradually with code or environment | Choose the decay factor for older weights and monitor stability |
| High percentile, e.g., P75 or P90 | Want conservative scheduling for high-variance tests | Can make total load estimates higher than typically observed |
| Most recent duration | The test just underwent a major change | Easily affected by noise from a single run |

A practical starting point is taking the median of a number of recent runs on the same runner type, excluding runs cancelled before the test actually executed and flagging timeouts. If a test was just modified or had a large data change, down-weight older history or use new measurements after verification. For new tests with no history, estimate from a similar group (such as unit, integration, or browser) and update after the first run.

Do not automatically delete anomalous observations. A very slow run could be runner noise, or it could be a sign of a regression or a degraded external service. Keep raw metrics and tag known causes so the scheduler and monitoring process can distinguish them.

## 3. Distributing with the LPT Algorithm

A simple and effective strategy for independent tests is **Longest Processing Time first (LPT)**:

1. Sort tests in descending order of expected duration.
2. Pick the next longest test.
3. Assign that test to the shard that currently has the smallest total expected load.
4. Repeat until all tests have been distributed.

The idea is to place long tests first while shards are still relatively balanced. If tests are simply distributed sequentially by test name, long tests may accidentally cluster into a single shard.

For example, with expected durations `[40, 8, 7, 6, 5, 4, 3, 2]` and 4 shards, LPT produces a nearly balanced distribution:

| Shard | Tests by Duration | Expected Total |
| --- | --- | ---: |
| A | 40 | 40s |
| B | 8 + 3 + 2 | 13s |
| C | 7 + 4 | 11s |
| D | 6 + 5 | 11s |

This example still has a long shard A because a single 40-second test cannot be subdivided by test-level distribution. That test's duration already sets a lower bound on completion time. If this test dominates suite time, consider optimizing or splitting the test itself if testing semantics allow.

The snippet below illustrates an LPT distributor. `durations` is a mapping from test ID to estimated duration in seconds:

```python
def assign_shards(durations, shard_count):
    if shard_count < 1:
        raise ValueError("shard_count must be positive")

    shards = [[] for _ in range(shard_count)]
    loads = [0.0] * shard_count

    ordered = sorted(
        durations.items(),
        key=lambda item: (-item[1], item[0]),
    )

    for test_id, seconds in ordered:
        shard_index = min(
            range(shard_count),
            key=lambda index: (loads[index], index),
        )
        shards[shard_index].append(test_id)
        loads[shard_index] += seconds

    return shards, loads
```

Secondary sorting by `test_id` and picking the lower-indexed shard on load ties keeps the output deterministic if inputs do not change. This stability is critical when re-running the same commit with the same duration data. LPT is a pragmatic heuristic; it does not guarantee finding the strictly optimal distribution for every test suite.

## 4. Accounting for Overhead Beyond Test Duration

Total test duration is not always the entire time of a shard. Each shard may need to install dependencies, start a database, launch a browser, load fixtures, pull images, or collect reports. Some costs repeat per shard, while others occur only once.

A simple model can estimate shard duration as follows:

\[
T_{shard} = T_{setup} + \sum_{i \in shard} T_i + T_{teardown} + T_{collect}
\]

Where `T_setup`, `T_teardown`, and `T_collect` are the expected shard-level overheads. If setup cost depends on test type or the number of resources to create, include it in the weight of individual tests or test groups. Avoid double-counting the same cost—for example, database setup that runs once for the whole shard must not be counted as separate setup for each test.

If multiple tests in a shard need to start the same service, grouping them can reduce setup cost. However, only group them when resource lifecycles and test state are properly isolated. Grouping tests to reuse state can introduce ordering dependencies or cause parallel tests to contend over data.

## 5. Handling Constraints During Sharding

Not every test can be placed arbitrarily into any shard. Before running the algorithm, identify constraints:

| Constraint | How to Handle |
| --- | --- |
| Test requires a specific device, OS, or browser | Distribute within the compatible runner pool |
| Test must run sequentially or lock a shared resource | Place into a dedicated queue or use bounded locking |
| Test must run with the same fixture or a multi-step workflow | Keep the group as one scheduling unit and use the group's total duration |
| Test has long wait times or external service dependencies | Record durations per environment and track variance |
| New test with no history | Use an estimate from a similar group, then update with measurements |
| Flaky test or frequently retried test | Store both first-attempt duration and retry cost; investigate flaky tests separately |

If a group of tests must stay on the same shard, the algorithm should treat the entire group as a single work unit whose duration equals the sum of expected durations plus shared setup cost. If a test requires exclusive access to a resource, load balancing alone is not enough; semaphores, locks, or a dedicated shard are needed to avoid conflicts.

Do not share the same database record, output directory, or mutable account across multiple shards if they run concurrently. Provision separate namespaces or data per shard/run, and document cleanup behavior. Shards balanced in time that collide over resources create hard-to-reproduce failures and negate the benefits of parallel execution.

## 6. Integrating into CI/CD

A sharding pipeline typically has two phases:

1. **Scheduling:** fetch the test list and historical durations, apply constraints, and produce a distribution manifest.
2. **Execution:** launch runners per shard, where each runner reads its assigned work and emits a report tagged with the shard ID.

The manifest should record the commit SHA, scheduler version, shard count, test IDs in each shard, expected durations, and data source. When the run finishes, update actual durations so future scheduling improves.

Abbreviated manifest example:

```json
{
  "commit": "a1b2c3d4e5f6",
  "scheduler": "lpt-v1",
  "shard_count": 3,
  "shards": [
    {
      "id": 0,
      "estimated_seconds": 42.5,
      "tests": ["api.test_create", "api.test_update"]
    },
    {
      "id": 1,
      "estimated_seconds": 40.2,
      "tests": ["web.test_login", "web.test_profile"]
    },
    {
      "id": 2,
      "estimated_seconds": 41.1,
      "tests": ["db.test_migration", "db.test_rollback"]
    }
  ]
}
```

Every shard's runner must receive the exact same manifest and execute only its assigned test IDs. The exact invocation depends on the test framework: some support test lists by file, others support test IDs or filter expressions. Do not assume `shard 1/3` means the same thing across frameworks; verify the sharding mechanism of the runner in use.

Conceptual matrix configuration example:

```yaml
jobs:
  test-shard:
    strategy:
      fail-fast: false
      matrix:
        shard: [0, 1, 2]
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Run assigned tests
        run: ./ci/run-shard.sh manifest.json ${{ matrix.shard }}
      - name: Upload shard report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-report-${{ matrix.shard }}-${{ github.run_id }}
          path: reports/shard-${{ matrix.shard }}/
```

`run-shard.sh` here is an illustrative project script: it reads the manifest, sets up the environment, and passes the test list to the runner. The pipeline must verify that all shards completed or were marked with an explicit status before aggregating results. If a shard fails to start, the suite must not be treated as passing simply because the remaining shards are green.

## 7. Monitoring Distribution Quality and Updating the Model

After each run, compare estimated durations against actuals. Useful metrics include:

- **Makespan:** time from when the first shard starts until the last shard finishes.
- **Shard duration:** actual runtime of each shard, including setup and report collection.
- **Load spread:** difference between the longest and shortest shard.
- **Utilization:** ratio of time runners are actively executing versus waiting/idling in the job.
- **Prediction error:** difference between estimated and actual duration per test or shard.
- **Scheduling overhead:** time to generate the manifest, provision runners, and synchronize results.

A simple measure of imbalance is:

\[
Spread = T_{max} - T_{min}
\]

You can also track the ratio `T_max / average(shard durations)` to compare across suites of different sizes. Do not optimize balance alone if doing so increases total cost excessively—for example, creating so many shards that each shard has to install dependencies and start services separately.

When actual duration diverges significantly from the estimate, classify the root cause before updating history: test logic changed, runner overloaded, cold cache, slow external service, retries, timeouts, or repeated setup. If a test's duration increases continuously across multiple commits, raise a performance regression alert or file a defect instead of simply inflating the estimate and masking the issue.

Retain manifests and reports per commit so old partitions can be reproduced. When the shard count changes, tests are added/removed, or history is updated, the new distribution may differ; record the algorithm version and data source to explain those changes.

## 8. When Should You Switch to Dynamic Distribution?

LPT schedules all tests before execution, which fits when tests are independent and duration history is relatively stable. For very large suites or unpredictable durations, a **dynamic work queue** can be used:

- Create a work list sorted in descending order of expected duration.
- An idle runner pulls the next item from the shared queue.
- Upon completion, the runner reports results and pulls the next item.
- The queue finishes when all work items have been processed or marked failed.

Dynamic distribution typically reduces idle time caused by estimation error, but requires queue locking, handling disconnected runners, preventing duplicate execution, and aggregating results by test ID. It also makes reproducing the exact execution order harder. Therefore, log claim and completion history per runner, and preserve seeds or priority rules when reproducibility is needed.

If tests require strict ordering, resource locks, or a shared long-lived fixture, dependencies must be modeled in the scheduling system. Putting everything into a dynamic queue without modeling dependencies can break suite behavior.

## 9. Completion Criteria

A shard balancing process can be considered sound when:

- Durations are collected by stable test ID along with metadata about commit, runner, environment, and status.
- Estimates use sufficiently fresh data and handle new tests, timed-out tests, and anomalous runs.
- The scheduler produces a deterministic distribution from the same input manifest, respecting test and runner constraints.
- Shards have expected total durations and actual completion times that are reasonably balanced relative to CI targets.
- Data, files, accounts, and services are isolated so shards run concurrently safely.
- Reports from every shard are stored and aggregated; missing shards or unexecuted tests are not counted as passing.
- Actual durations feed back into history, and tests with sustained runtime increases are investigated as regressions.

Start by collecting durations for one suite on the same runner type, generating an LPT distribution, and comparing makespan against the current split. Then add setup overhead, resource constraints, and a history update mechanism. When CI is slow, per-test and per-shard data will show whether to optimize tests, adjust runner counts, or improve the distribution algorithm.

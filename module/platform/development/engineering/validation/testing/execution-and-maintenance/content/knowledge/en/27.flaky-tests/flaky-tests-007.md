# Verifying Fixes Across Multiple Seeds, Orders, and Parallelism Levels

A flaky test may pass once after a fix yet still fail under another seed, when tests run in a different order, or when multiple workers run concurrently. Re-running just the exact command that failed does not prove the root cause is eliminated. A fix must be verified across representative conditions while preserving enough metadata to reproduce any subsequent failure accurately.

The verification campaign should vary three factors independently under control: the seed generating data, the seed or rule ordering tests, and the level of parallelism. Separate these factors so you know which source of instability the fix actually resolved. If data, order, worker count, browser, and environment all change together, a passing outcome does not reveal which factor changed the result.

## 1. Objectives of the Verification Campaign

After fixing a flaky test, the team needs to demonstrate:

- The condition that previously caused the test to fail has been reproduced and re-tested.
- The test passes with the previously failing data seed and intentional additional seeds.
- The test does not depend on one familiar execution order; representative orders yield stable results.
- The test works at the target CI parallelism level without resource or data contention.
- The test does not pass merely via retries; first-attempt outcomes remain recorded.
- Every run is traceable via commit, build, seed, order, worker, environment, and artifacts.

You do not need to test every possible combination. Start from known failing conditions, then expand each dimension based on risk and cost. For severe bugs or tests guarding critical business flows, test scope must be broader than for low-risk tests.

## 2. Three Dimensions to Control Independently

| Dimension | Values to Record | Question to Answer |
|---|---|---|
| Data seed (`data_seed`) | Seed, generator version, test ID, and fixture data | Does varying data expose bugs or alter outcomes? |
| Order seed (`order_seed`) | Seed, shuffle algorithm, actual test list | Does the test depend on preceding tests? |
| Parallelism (`workers`) | Worker count, shards, concurrent jobs, and actual worker | Do failures arise from races, shared state, or overload? |

These three dimensions must remain orthogonal. `data_seed` governs generated mocks or fixtures; `order_seed` governs test ordering; `workers` governs concurrent execution level. Runners may share an internal random source across features, so the verification campaign should isolate seed sources at the test layer so changing execution order does not unexpectedly alter per-test data.

Beyond these three primary dimensions, pin or record commit, browser, runtime, OS/container image, locale, timezone, feature flags, environment, timeouts, and dependencies. If another value must change to test a specific hypothesis, treat it as an explicit extra experimental dimension and vary it intentionally.

## 3. Freezing the Baseline Before Verification

Before running the campaign, preserve the failing state and conditions of the original run. Whenever feasible, run both pre-fix and post-fix revisions in the same environment to confirm the test setup genuinely detects the bug.

Baseline details to save:

- Defect ID, test ID, run ID, and test execution ID.
- Commit SHAs for pre-fix and post-fix revisions.
- Build ID or artifact digest.
- Data seed and order seed of the original failure.
- Actual test list and execution order.
- Worker count, shard, concurrent jobs, and worker running the failing test.
- Browser/runtime/OS, locale, timezone, and configuration.
- Fixtures, initial data state, and shared resource IDs.
- Logs, traces, screenshots, request/correlation IDs, and reports.

Never overwrite artifacts from the initial failure with rerun artifacts. Keep pre-fix baselines, post-fix verification runs, and retry attempts separate for comparison.

## 4. Selecting Data Seeds Intentionally

A data seed reproduces a generated fixture set. Stored seeds allow reconstructing data within the same generator and version. However, a seed is reproducible only when the algorithm, random call sequence, library version, and related inputs remain unchanged.

### Seed Set Should Include

1. **Previously failing seed:** Always re-run the seed from the defect to verify the original triggering condition.
2. **Baseline seed:** A stable seed used in routine CI for cross-build comparison.
3. **Boundary seeds:** Generating empty data, minimum/maximum counts, Unicode strings, limit-adjacent values, month-end dates, or special states.
4. **Fresh seeds:** A set of previously unused seeds to explore alternative data combinations.
5. **CI-reproduced seeds:** Preserve seeds from any new failures for later investigation.

Do not rely solely on "clean" seeds generating simple data. If a test handles lists, include seeds creating empty lists, single items, many items, and duplicates. If a test handles time, construct dates across month/year boundaries and differing timezones per requirements.

### Isolating Random Streams per Test ID

If all tests share one global `Math.random()`, adding a test or changing call order alters data generated for other tests, making seed comparisons hard.

A better approach derives a dedicated random stream from `data_seed` and `test_id`:

```ts
function hashString(value: string): number {
  let hash = 2166136261;
  for (let i = 0; i < value.length; i += 1) {
    hash ^= value.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function mulberry32(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state += 0x6D2B79F5;
    let value = state;
    value = Math.imul(value ^ (value >>> 15), value | 1);
    value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
  };
}

function randomForTest(dataSeed: string, testId: string): () => number {
  return mulberry32(hashString(`${dataSeed}:${testId}`));
}

const random = randomForTest(process.env.DATA_SEED ?? 'baseline', 'profile.create');
const displayName = `User-${Math.floor(random() * 1_000_000)}`;
```

This is an illustrative PRNG for test data, not for cryptography or security. Given the same `data_seed`, `test_id`, and algorithm, the test's stream stays constant even when test ordering shifts. If the algorithm or fixture generator changes, record a generator version so you know whether legacy seeds remain reproducible.

Never use seeds as unique IDs for shared resources. Combine run ID, test execution ID, or UUIDs to prevent collisions across concurrent jobs. Seeds govern mock content; namespaces govern resource ownership.

## 5. Verifying Multiple Execution Orders

Varying execution order uncovers tests implicitly relying on data or state left behind by earlier tests. A representative order set may include:

- Runner default order.
- Reversed order.
- Several random orders with recorded seeds.
- Orders placing the suspected test directly before and directly after an interfering test.
- An order where the test runs first on a clean worker.
- Actual shard or project orderings used in CI.

When a failure triggers under a specific order, store the actual executed test list—not only the seed. If the runner version or shuffle algorithm changes, the same seed may produce a different sequence.

### Jest: Within-File Randomization

Jest provides `--randomize` to shuffle test order within a file, `--seed` to set the randomization seed, and `--showSeed` to print the seed used. This can be paired with `--maxWorkers` to control parallelism:

```bash
npx jest --randomize --seed=18427 --showSeed --maxWorkers=2
```

Note: Jest's `--randomize` shuffles test order inside each file; it does not shuffle the execution order of all test files across the repository. To test inter-file ordering, configure an appropriate test sequencer or custom scheduler, and log the actual file list and order. Verify exact CLI flags and capabilities against your runner version.

For runners without built-in randomization, build a test sequencer or wrapper accepting `order_seed`, generating an explicit ordered list, and feeding that list to the runner. Never rely on filesystem listing order, which varies across OSes and environments.

## 6. Verifying Across Multiple Parallelism Levels

Sequential execution separates order dependencies from race conditions. Parallel execution exposes shared state, non-atomic operations, and resource contention. Step up from low to high:

| Level | Reference Configuration | Goal |
|---|---|---|
| Sequential | 1 worker or in-band mode | Confirm test stability without concurrent contention |
| Low parallelism | 2 workers | Expose basic contention between two tests |
| Medium parallelism | 4 workers or standard CI level | Verify typical pipeline configuration |
| Controlled high load | Maximum supported concurrency | Probe capacity, connection, CPU, and RAM limits |

Choose levels fitting runner and dependency capacity. Do not crank workers past limits merely to "stress" an environment not built for that load; use dedicated load-testing environments and plans for stress testing. Record configured worker counts alongside actual workers, concurrent jobs/shards, and backend load.

If failures appear only in parallel runs, inspect data namespaces, database connections, queues, ports, files, browser contexts, global state, and cleanup. Passing sequentially yet failing with 2 workers does not automatically prove the bug is in the product; pinpoint which resource is shared and which operations contend.

## 7. Designing the Test Matrix

A full Cartesian matrix multiplies runs quickly. For example, 5 data seeds × 5 order seeds × 4 worker levels = 100 runs. At 15 minutes per run, cost grows substantial even before browser matrices and retries. Use a staged strategy instead.

### Stage A: Exact Reproduction

- Use the exact data seed and order seed from the defect.
- Use the exact commit, build, environment, and worker level that failed.
- Run the pre-fix revision to confirm the failure still reproduces if feasible.
- Run the fixed revision under identical conditions and archive full results.

### Stage B: Single-Dimension Sweeps

- Hold order and workers fixed; vary `data_seed`.
- Hold data and workers fixed; vary `order_seed`.
- Hold data and order fixed; vary `workers`.
- Compare outcomes to see which dimension still induces variance.

### Stage C: Interaction Checks

Once individual dimensions are stable, pick representative combinations. For instance, pair boundary data seeds with shuffled orders and 2–4 workers to catch bugs triggered only when multiple factors align. Prioritize combinations tied to root-cause hypotheses and production-like CI conditions.

### Stage D: CI Confirmation

Run the campaign on runners, containers, browsers, and dependencies matching real pipelines. Archive results for every combination—even passes—to compare timings and resource usage. Afterward, schedule a compact subset of representative seeds/workers in nightly or periodic checks.

## 8. GitHub Actions Matrix Example with Jest

The example below illustrates parameterizing data seed, order seed, and worker count as independent matrix axes. The command assumes the test suite reads `DATA_SEED` to construct fixtures per design convention.

```yaml
name: Flaky fix verification

on:
  workflow_dispatch:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    strategy:
      fail-fast: false
      max-parallel: 4
      matrix:
        data_seed: ["baseline-1", "failure-1842", "boundary-unicode"]
        order_seed: [18427, 39201, 77103]
        workers: [1, 2, 4]

    env:
      DATA_SEED: ${{ matrix.data_seed }}

    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm
      - run: npm ci
      - name: Run seeded tests
        run: >-
          npx jest --randomize
          --seed=${{ matrix.order_seed }}
          --showSeed
          --maxWorkers=${{ matrix.workers }}
      - name: Upload evidence
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: flaky-${{ matrix.data_seed }}-${{ matrix.order_seed }}-w${{ matrix.workers }}
          path: |
            test-results/
            artifacts/
          if-no-files-found: warn
          retention-days: 14
```

This matrix creates 27 combinations. `max-parallel: 4` caps concurrent jobs to protect runners and backends from overload. `workers: 1` runs one worker; to enforce single-process execution, add a dedicated sequential job using `--runInBand` without `--maxWorkers`. Never pass mutually exclusive flags together if your runner forbids them.

This example uses Jest's per-file randomization; if cross-file ordering matters, add a custom sequencer or deliberate file partitioning. Test commands should also log `run_id`, `data_seed`, `order_seed`, worker, commit, and the actual test list to metadata. Artifact names must be unique per combination so evidence is never overwritten.

In repositories with heavy test data or shared environments, avoid running large matrices on every pull request. Run a focused subset during PR review and reserve the broader matrix for nightly or pre-release runs.

## 9. Reading Results and Identifying Remaining Variance

Summarize campaign results across data seed, order seed, parallelism, and environment. Never inspect only an aggregate green/red status.

| Result Pattern | Interpretation to Check |
|---|---|
| Fails across all seeds, orders, and worker levels | Fix did not resolve the defect, or assertion/fixture is consistently broken |
| Fails only with specific data seeds | Boundary data, generator, fixture, or input assumptions remain faulty |
| Fails only with one order seed or sequence | Order dependency, setup, or cleanup was not fully eliminated |
| Passes sequentially, fails in parallel | Shared state, race conditions, resources, or capacity |
| Fails only at high worker counts | CPU/RAM limits, connection pools, queues, or backend overload |
| Fails only on one browser/OS | Environment, engine, font, locale, or driver differences |
| First attempt fails, retry passes | Test still shows flakiness; preserve artifacts and investigate |
| Zero tests actually executed yet job passes | Pipeline or filter misconfiguration; not evidence of a valid fix |

A single failing seed does not pinpoint the root cause on its own. Reconstruct the fixture from that seed, compare concrete inputs against passing seeds, and find which field shifts execution paths. If only one order fails, inspect preceding tests and post-cleanup state.

## 10. Setting Acceptance Criteria Before Running

Define acceptance criteria before launching the campaign to avoid shifting standards after seeing results. Example criteria:

- Previously failing seed passes on the fixed build.
- Selected data seeds pass across supported orderings and worker levels.
- Zero tests pass solely via retries during critical verification; if retries are enabled, report every attempt.
- Zero unexpected skipped or blocked tests without explicit sign-off.
- Zero cleanup errors, resource leaks, or duplicate data across runs.
- Execution durations and resource usage stay within agreed CI bounds.
- Logs and artifacts suffice to reproduce every failure.

Do not enforce one fixed seed count for every defect. Simple bugs may need a small set covering the failing seed and boundary inputs; elusive concurrency bugs may demand more runs and higher load. Document the rationale for run counts, seed coverage, and conclusion limits.

### Interpreting Zero-Failure Runs

If `n` independent runs complete with zero failures, the approximate `3/n` rule provides a 95% upper bound on failure probability under similar test conditions. For example, 30 zero-failure runs correspond to roughly a 10% upper bound; 100 zero-failure runs correspond to roughly 3%.

This is only a statistical estimate assuming independent and identically distributed trials. Seeds may not be independent, runs on the same runner may share state, and rare bugs may require conditions omitted from the matrix. Therefore, never translate "100 passes" into "proven non-flaky." Combine targeted experiments, condition coverage, and long-term CI monitoring.

## 11. Preserving Evidence for Reproduction

Each matrix combination needs dedicated metadata. Store at minimum:

- `run_id`, defect ID, test ID, and test execution ID.
- Commit SHA, build ID, artifact/image digest.
- `data_seed`, `order_seed`, generator version, and shuffle algorithm.
- Actual executed test list in exact run order.
- Worker count, shard, job concurrency, and worker ID.
- Browser/runtime/OS, locale, timezone, and relevant config.
- Per-attempt status, duration, timeout, and retries.
- Logs, JUnit/JSON reports, traces, screenshots, videos, and request/correlation IDs.
- Initial data state and fixture namespace ID.

For any failure, record the exact command or configuration needed to replay it. If the test runner prints only a seed without exporting the ordered list, add a reporter or test sequencer that records the list. Never store secrets, cookies, tokens, or unnecessary personal data in artifacts.

## 12. Running CI Campaigns Without Uncontrolled Load

Seed and worker matrices multiply job counts quickly. Before scaling out, estimate total runs, runtime, runner capacity, and load on shared services.

- Cap `max-parallel` at the matrix level.
- Pick runner pools suited to test types; browser tests need different RAM/CPU profiles than unit tests.
- Create isolated data namespaces per run and seed combination so jobs never overwrite each other.
- Bound database connections, queue consumers, and API rates to service capacity.
- Avoid running concurrent campaigns on shared staging if they touch shared mutable accounts or data.
- Set per-job timeouts and watch artifact upload budgets.
- Abort campaigns early if prerequisite environments are unready; mark `blocked` rather than generating noisy failures.
- Split smoke matrices for PRs from comprehensive matrices for nightly/release.

If running a matrix on a shared environment, isolate fixtures per job. If isolation is impossible, cap concurrency or provision dedicated environments. A fix-verification campaign must never cause a load incident that invalidates results.

## 13. Monitoring After Resolution

A passing campaign is a verification milestone, not the end of monitoring. After merging and deploying, monitor:

- First-attempt pass rate of the fixed test.
- Failures broken down by seed, order, worker, and environment.
- Suite flaky rate before and after the fix.
- Retry counts, timeouts, and quarantined tests.
- Execution durations, CPU/RAM, database latency, and queue depth.
- Reopened defects or similar failures surfacing in sibling tests.

If the test keeps failing in CI despite passing local campaigns, compare runners, load, data, deployments, and dependencies. Keep tracking tickets open while instability signals persist; never close an issue solely because one short matrix passed.

## 14. Fix Verification Checklist

- [ ] Saved original failure baseline, commit, seed, order, and worker.
- [ ] Separated data seed and order seed independently.
- [ ] Included previously failing seed, baseline seed, and boundary data seeds.
- [ ] Verified default, reversed, and seeded random orders.
- [ ] Verified sequential, low parallel, and target CI worker counts.
- [ ] Tested risk-prioritized combinations of seed/order/worker.
- [ ] Held environment conditions constant or documented differences.
- [ ] Preserved per-attempt results; retries never hide failures.
- [ ] Logged actual executed test list, seeds, and worker in metadata.
- [ ] All failing artifacts accessible and scrubbed of secrets.
- [ ] Acceptance criteria and campaign limits documented before running.
- [ ] Monitored test post-merge/deploy to detect recurrence.

Verifying fixes across multiple seeds, orders, and parallelism levels ensures a test no longer depends on one lucky dataset or execution schedule. When each dimension is controlled independently, combinations are chosen by risk, and complete evidence is preserved, teams evaluate fixes with data and reproduce conditions immediately if regressions return.

# Tracking Slow Tests and Choosing Evidence-Based Optimizations

A test suite can gradually slow down as test counts rise, fixtures grow more complex, datasets expand, or CI runs more concurrent jobs. Simply feeling that "the pipeline is slow" is not enough to decide where to optimize. Time may be consumed waiting for runners, installing dependencies, initializing services, executing tests, retrying, collecting artifacts, or waiting on the slowest shard. Adding workers or trimming tests without measuring these pieces can raise costs and flakiness while failing to improve feedback speed.

Tracking slow tests is the process of collecting identified execution durations, comparing under matching conditions, diagnosing root causes, and prioritizing changes by measurable payoff. Sound optimization cuts feedback time or operating cost while preserving coverage, independence, reproducibility, and fault-detection value.

## 1. Scoping "Slowness" Accurately

Before setting targets, pinpoint where time is actually spent. A slow test case differs from a slow CI job; a suite can take long overall due to runner queues even while tests themselves run fast.

| Scope | Time to measure | Key question |
|---|---|---|
| Test case | From test start to completion | Which tests take the most time? |
| Fixture/hook | Setup, before/after hooks, teardown | Does cost lie in data prep or cleanup? |
| Test file/worker | Total time and idle/wait time inside worker | Are any files or workers abnormally prolonged? |
| Shard/job | From job start to completion | Which shard bottlenecks the pipeline? |
| Pipeline | From trigger to gate verdict | Is time spent in queue, build, tests, or upload? |
| Dependency | Database, API, queue, browser, service container | Which component are tests waiting on? |

A pipeline may show low total CPU time yet high elapsed time due to waits. Conversely, heavy parallelism can spike CPU/RAM while shortening completion time. Always distinguish **elapsed time** (wall-clock time) from **resource time** (CPU, I/O, or consumed resources).

## 2. Establishing a Baseline Before Optimizing

A baseline represents the current state. Never treat a single run as a standard because caches, runner load, networks, and external services fluctuate.

Before measuring, fix or record:

- Commit SHA, branch, build ID, and test runner version.
- Runtime, package lockfile, OS/container image, and browser version.
- Environment, service dependencies, database, and data state.
- Worker count, shard count, matrix concurrency, and runner class.
- Data seed, test order, retry count, and timeouts.
- Warm vs. cold cache state when caches materially affect timing.

Measure multiple runs under the same configuration, excluding or flagging runs hit by known environment incidents. Keep raw measurements so aggregation can be audited later. If runners or workers change between measurements, do not compare directly as if conditions were identical.

Baselines should be stored per test and per job, not just total suite duration. When new tests are added or fixtures change, you can identify which portion drove the duration increase and whether that growth is justified by added scope.

## 3. Measuring Pipeline Time Components

Pipeline duration breaks down across multiple stages:

```text
Trigger
  └── Queue wait
       └── Runner provisioning
            └── Checkout / dependency install / build
                 └── Environment and fixture setup
                      └── Test execution
                           └── Retry / teardown
                                └── Report and artifact upload
                                     └── Gate result
```

Measure each segment using CI timestamps or metrics. For example, if tests take 8 minutes while the pipeline takes 25 minutes, inspect the remaining 17 minutes across queues, dependency installs, service startup, or uploads. Optimizing test cases will not recover that time.

Record timestamps for:

- Job queued time and runner start time.
- Checkout, cache restore, dependency install, and build times.
- Container, browser, database, and fixture startup times.
- Individual test, setup/teardown, and retry durations.
- Report generation, compression, and artifact upload times.
- Time from job completion to quality-gate status update.

If CI lacks sufficient granularity, log timing checkpoints in scripts or test reporters. Use UTC timestamps to correlate events across machines; measure in-process durations with a monotonic clock such as `performance.now()` to avoid skew from system clock adjustments.

## 4. Tracking Duration by Test ID

Every timing record should link to a stable identifier. At minimum, store:

- `run_id`, `test_id`, `test_execution_id`, and attempt number.
- Test name, file, project/browser, worker, and shard.
- `started_at`, `finished_at`, `duration_ms`.
- Status (pass/fail/error/skipped/aborted) and reason code.
- Commit, build, environment, and runner.
- Setup, test body, and teardown durations if supported by the runner.
- Links to reports, traces, or artifacts for abnormally slow tests.

Do not rely solely on display names because names can collide or change. Use runner IDs combined with file paths and titles for traceability. When tests are renamed or moved, maintain mappings if your test management system needs continuous history.

Example custom reporter for Playwright Test logging duration per attempt:

```ts
import type { Reporter, TestCase, TestResult } from '@playwright/test/reporter';

class DurationReporter implements Reporter {
  onTestEnd(test: TestCase, result: TestResult): void {
    console.log(JSON.stringify({
      event: 'test.duration',
      test_id: test.id,
      title: test.titlePath().join(' > '),
      file: test.location.file,
      line: test.location.line,
      attempt: result.retry,
      status: result.status,
      duration_ms: result.duration,
      worker_index: result.workerIndex,
    }));
  }
}

export default DurationReporter;
```

Register the reporter in Playwright config and forward job stdout to your log system or artifacts. `result.duration` measures a single attempt; if a test retries, keep each attempt separate so durations and final statuses are not skewed. Job metadata can add `run_id`, commit, and environment for cross-pipeline queries.

## 5. Using Percentiles and Trends, Not Averages Alone

Test durations usually follow a skewed distribution: most runs are quick, while some slow down due to load or dependencies. Averages can hide the slow tail.

- **p50 (median):** half of runs finish at or below this value; represents typical execution.
- **p90/p95:** shows the slow tail; useful for evaluating unstable CI experience.
- **p99:** reveals extreme outliers when sample volume is sufficient.
- **Maximum:** identifies the single slowest run, though highly sensitive to outliers.
- **Mean:** useful for overall average cost, but should not be used alone for setting thresholds.

With small sample sizes, p95 and p99 fluctuate widely. Ensure sufficient runs under matching conditions when comparing. For infrequently executed tests, display sample count and slowest runs alongside percentiles so readers recognize statistical limits.

Example PostgreSQL query against a test history table:

```sql
SELECT
  test_id,
  COUNT(*) AS sample_count,
  percentile_cont(0.50) WITHIN GROUP (ORDER BY duration_ms) AS p50_ms,
  percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms) AS p95_ms,
  MAX(duration_ms) AS max_ms
FROM test_execution_metrics
WHERE started_at >= NOW() - INTERVAL '14 days'
  AND status = 'passed'
GROUP BY test_id
HAVING COUNT(*) >= 20
ORDER BY p95_ms DESC;
```

This query is illustrative; table and column names must match your metric store. Filter by browser, environment, and runner class if groups exhibit distinct timing profiles. Never mix local runs with CI runs and conclude that a fix sped up or slowed down execution.

## 6. Finding Top Contributors to Execution Time

Two complementary perspectives help:

1. **Per-test cost:** which tests combine high p50/p95 with high run frequency, consuming substantial total time.
2. **Impact on total wall-clock time:** which tests or shards dictate when the pipeline finishes.

A 3-minute test running only nightly has less daily impact than a 40-second test running on every pull request. A slow test in the last shard delays the entire pipeline even after every other shard finishes.

When building a priority list, consider:

- Test p50 and p95 durations.
- Daily or weekly run counts.
- Presence in critical gates.
- Retry, timeout, and flaky rates.
- CPU/RAM, browser, database-connection, and I/O consumption.
- Setup/teardown and dependency-wait costs.
- Criticality of the behavior protected by the test.

Do not optimize only the single longest test. Target tests driving the largest cost along the feedback path you want to accelerate, and strip out overhead that does not diminish testing value.

## 7. Classifying Causes of Slow Tests

| Cause category | Signs | Verification method |
|---|---|---|
| Setup/fixture | Short test body yet long total duration | Time hooks, data seeding, migrations, and teardown |
| Fixed waits or async | Frequent sleeps, polling, or timeouts | Log wait durations and termination conditions |
| Network/service | Slow requests or excessive service calls | Trace requests, latency, retries, and status codes |
| Database | Unindexed queries, locks, or saturated connection pools | Inspect query plans, lock waits, and connection metrics |
| Browser/UI | Slow browser launch, page loads, rendering, or screenshots | Inspect browser traces, action timings, and resource profiles |
| Algorithm/test code | High CPU, heavy loops, or huge data processing | CPU profiles, flame graphs, and benchmarks |
| Runner resources | CPU throttling, memory pressure, disk I/O | Runner metrics, container quotas, and OOM events |
| CI scheduling | Queue waits, imbalanced shards, low job concurrency | Job timelines and per-shard durations |
| Retries/flakiness | Multiple attempts or repeated timeouts on one test | Attempt history and reason codes |
| Artifacts/reports | Compression, traces, videos, or uploads dominate runtime | Measure time and size per step |

Never assign causation from correlation alone. For example, high CPU alongside slow tests might stem from the test itself or from sibling jobs sharing the runner. Profile the actual process and correlate timestamps.

## 8. Investigating Setup and Fixtures

Fixtures can take longer than assertions. Frequent culprits include generating large datasets, repeatedly starting services, running migrations per test, logging in repeatedly, or running full-table cleanups.

Inspection steps:

- Time `beforeAll`, `beforeEach`, test body, `afterEach`, and `afterAll` separately.
- Identify fixtures reinitialized repeatedly that could safely be reused.
- Count data-creation requests and queries executed during setup.
- Check whether teardown deletes by specific ID or scans broad ranges.
- Compare per-test, per-worker, and per-suite fixture costs.

Expensive services can use per-worker fixtures if shared state is isolated by namespace and tests do not mutate each other's data. Never promote a fixture from per-test to global solely for speed if doing so introduces shared state, order dependency, or race conditions.

For UI tests, prepare prerequisite data via APIs or direct fixtures instead of clicking through multiple screens before every test—provided the test's goal is not the data-creation flow itself. For instance, a test checking profile saving can seed a user via API and verify UI updates, while a registration test must still exercise the registration UI flow.

## 9. Investigating Waits and Timeouts

Fixed sleeps slow tests down even when the app responds fast, while still failing whenever responses take longer than the sleep. Replace them with conditional waits carrying suitable timeouts.

Inefficient example:

```ts
await page.getByRole('button', { name: 'Save' }).click();
await page.waitForTimeout(5000);
await expect(page.getByRole('status')).toHaveText('Saved');
```

State-based wait example:

```ts
await page.getByRole('button', { name: 'Save' }).click();
await expect(page.getByRole('status')).toHaveText('Saved', {
  timeout: 8000,
});
```

Conditional waits finish as soon as the condition is met. If the state is never reached, timeouts yield clearer errors. When a test routinely approaches its timeout, investigate latency and backend performance rather than blindly bumping thresholds. For async jobs, wait on events, responses, or business state instead of sleeping a fixed duration.

## 10. Investigating Database and API Performance

Integration tests can slow down due to unindexed queries, N+1 requests, oversized fixtures, lock contention, or repeated external service calls.

Inspect:

- Query counts and per-query durations, not just total test runtime.
- Query plans on representative data; confirm indexes are used.
- Lock waits, long transactions, and connection pool saturation.
- Request counts, retries, response sizes, and p50/p95 latencies.
- Endpoints hit repeatedly by test setup or redundant application renders.
- Whether test data size can shrink while keeping tested edge cases intact.

For example, `EXPLAIN ANALYZE` reveals query plans and actual timings in PostgreSQL, yet it executes the statement. Run it only in safe test environments/data—especially for write statements—using rolled-back transactions or test clones as appropriate. Never run heavy profiling in production just to tune tests.

If tests rely on external APIs, stub/mock at clean boundaries for logic tests while maintaining a small integration subset verifying real contracts. Avoid mocking so aggressively that tests cease verifying the integration flows they are meant to guard.

## 11. Investigating Browser and UI Tests

Browser tests carry multiple costs: process startup, context creation, app loading, login, rendering, screenshots, video recording, and traces. Measure each segment to find savings.

- Reuse browser processes when the runner supports it, while creating an isolated browser context per test.
- Avoid repeating login in every test when safely generated storage state works; still retain dedicated login tests to verify authentication.
- Reduce UI steps used merely to build preconditions; use APIs/fixtures when testing goals stay intact.
- Enable video/traces/screenshots selectively, such as capturing on failure or retry.
- Use state-waiting locators and assertions rather than sleeps.
- Watch for slow requests, large image/font assets, and third-party scripts.
- Do not shrink viewports, browser projects, or compatibility coverage if those are required scope.

Playwright traces expose actions, locators, snapshots, and network requests. Inspect traces of slow tests to tell whether time sits in navigation, locator waits, responses, or assertions. Total duration alone obscures which step needs work.

## 12. Optimizing Test Code and Algorithms

Test code itself can consume heavy CPU—for example, diffing huge snapshots, generating excessive random data, rereading the same file inside loops, or blocking the event loop with synchronous heavy work.

When CPU profiles point to test code as the hotspot:

- Shrink datasets to the smallest size still covering required conditions.
- Reuse immutable data and safely memoized computations.
- Avoid repeated parsing, serialization, or compilation inside every test if done once suffices.
- Choose algorithms with complexity suited to data size.
- Generate heavy snapshots or artifacts only when needed for diagnostics.
- Skip micro-optimizations when time is dominated by network or setup.

Profile before changing code. A loop that looks complex is not necessarily the bottleneck; most elapsed time may sit in the database or browser.

## 13. Optimizing CI, Caching, and Scheduling

When time lies outside the test body, examine CI workflows:

- Cache dependencies keyed by lockfiles and runtime versions.
- Reuse build artifacts across jobs instead of rebuilding unnecessarily.
- Use runner images with common dependencies pre-installed under controlled updates.
- Run independent jobs in parallel when no ordering dependency exists.
- Cap matrix concurrency to match capacity so runners and backends do not overload.
- Shard by historical duration rather than splitting test counts evenly.
- Reduce queue waits with right-sized runner pools or schedules.
- Route unit, integration, and UI tests to appropriately sized runners.

Caches require accurate keys and invalidation. Stale-version caches can run tests against outdated dependencies or produce non-reproducible outcomes. Log cache hit/miss rates and restore/save times to confirm caches truly save time.

### Balancing Shards by Duration

Splitting test counts equally does not guarantee shards finish together. Distribute tests using historical durations so expected runtime stays balanced across shards. Refresh allocations as tests are added or timings shift.

One long shard dictates the suite's elapsed time. Still, never split a stateful workflow test if doing so breaks checked states. Balance at the level of independent tests or test groups while keeping fixtures and dependencies appropriately scoped.

## 14. Selecting Optimizations by Payoff, Risk, and Cost

Not every slow test needs immediate tuning. A slow test protecting a critical transaction may be worth keeping as-is; a test slowed by redundant setup on every pull request is a prime candidate.

Rank opportunities using these factors:

| Factor | Question |
|---|---|
| Time impact | How much elapsed or resource time can be saved? |
| Frequency | How many times per day does the test/job run? |
| Gate impact | Is it on the mandatory feedback path for PRs or releases? |
| Reliability | Does the change risk raising flakiness or weakening isolation? |
| Coverage | Would it drop verification of a critical browser, role, or contract? |
| Change cost | How much effort, risk, and future maintenance are needed? |
| Measurability | Can before/after performance be compared under identical conditions? |

A simple prioritization formula can be:

\[
PriorityScore = \frac{ExpectedTimeSaved \times RunFrequency \times GateImpact}{ChangeCost \times RiskFactor}
\]

This is merely a discussion aid, not an objective metric. Teams must agree on scales for each term. Any option saving minutes while sacrificing security or correctness checks must be rejected regardless of score.

Tackle high-payoff, low-risk, easily verified wins first: eliminating fixed sleeps, trimming duplicate fixtures, fixing profiled slow queries, and balancing shards. Larger shifts like rewriting suites or narrowing browser matrices demand deeper evaluation.

## 15. Preserving Coverage During Optimization

The aim is making tests more efficient, not less valuable. Before dropping or shortening any step, identify which requirement it protects.

- If bypassing UI steps to seed data, verify another test still exercises that UI flow.
- If shifting a test from end-to-end to API, retain representative UI smoke flows for integrated experience.
- If reducing browsers on pull requests, schedule the full browser matrix nightly or pre-release.
- If shrinking fixture data, retain boundary cases and representative records.
- If caching a resource, confirm caching does not hide invalidation or data-update bugs.
- If raising parallelism, verify test isolation and absence of shared mutable state.

Never use quarantine, skips, or retries as time-saving shortcuts. Those tactics turn pipelines green faster at the expense of signal quality or masked bugs. If scope must change, record impacted coverage and obtain sign-off.

## 16. Setting Time Budgets and Alerts

Once baselines exist, assign budgets to tests or test groups aligned with feedback goals. Budgets can reference p50/p95, maximum limits, or percentage increases over baseline.

Policy examples:

- Alert when a test's p95 rises over 30% above baseline across multiple consecutive runs.
- Investigate tests whose p95 exceeds the group threshold or showing spikes in retries/timeouts.
- Track queue and setup times separately from test execution.
- Alert when one shard runs significantly longer than sibling shards.
- Set separate total budgets for pull requests vs. nightly regressions.

These thresholds are examples only; tune them to project data and goals. Avoid alerting on single runs, which creates noise. Use rolling windows, minimum sample counts, and thresholds large enough to catch meaningful shifts.

Budgets must not become arbitrary hard timeouts. If a test exceeds budget yet completes validly, alert or open a performance ticket; if a timeout aborts the test, status and evidence must reflect interruption or execution error per reporting rules.

## 17. Verifying Impact Before and After Optimization

Every optimization change needs a hypothesis, pre-change measurement, the change itself, and post-change measurement under identical conditions.

Suggested workflow:

1. Pick a test/job shown by data to be a bottleneck.
2. Record baseline with fixed commit, runner, workers, seed, browser, and environment.
3. State a clear hypothesis, e.g., "setup creates the same fixture three times per worker."
4. Make one small change.
5. Run enough iterations to compare p50/p95 and sample counts.
6. Compare flaky rate, retries, resource usage, coverage, and artifacts.
7. Accept the change if runtime improves meaningfully without degrading quality metrics.
8. Monitor post-merge CI runs to confirm gains hold under live load.

For example: pre-optimization, a test showed p50 42s and p95 71s; after removing fixed sleeps in favor of conditional waits, p50 dropped to 18s and p95 to 29s. If failure rate and coverage hold steady, the gain is evidence-backed. If p50 drops while retries rise, investigate because the change may have hurt stability.

Never compare a warm-cache run against a cold-cache run and declare victory. Use repeated runs, identical runner classes, and recorded cache states. Changing multiple factors simultaneously obscures which change caused gains or risks.

## 18. Maintaining a Suite Performance Profile

A dashboard or periodic report should display:

- Total pipeline elapsed time by branch and workflow type.
- Queue wait, setup/build, test execution, and artifact upload breakdown.
- Slowest tests by p50/p95 and run frequency.
- Slowest shards/jobs and skew across shards.
- Retries, timeouts, flaky rates, and quarantined tests.
- CPU, RAM, throttling, database latency, and queue depth.
- Cache hit rates and restore/save durations.
- Timing trends across commits or weeks.

Link every data point to concrete test reports, traces, or runs. A rising p95 figure should lead investigators directly to the test and conditions behind the shift.

## 19. Example of an Evidence-Based Optimization Plan

Suppose a pull-request pipeline takes 24 minutes. Metrics show:

| Component | Time |
|---|---:|
| Queue wait | 4 min |
| Checkout, install, and build | 5 min |
| Unit tests | 2 min |
| Integration tests | 4 min |
| UI tests | 7 min |
| Reports and uploads | 2 min |

UI tests take the longest, yet queue wait plus install/build total 9 minutes. An effective plan runs two tracks: inspect UI test traces to eliminate fixed waits and duplicate fixtures, while tuning dependency caching and runner queues to cut non-test time. Do not simply bump UI worker counts before confirming browsers and backends handle the load.

Re-measure the whole pipeline after every change. If UI tests drop by 3 minutes while runner queue waits climb 4 minutes from matrix concurrency, total time worsens. Evaluate changes by gate elapsed time and resource cost, not a single step's duration.

## 20. Checklist for Tracking and Optimization

- [ ] Slowness is scoped accurately: test, fixture, job, queue, or full pipeline.
- [ ] Baselines include sufficient runs under matching conditions.
- [ ] Durations link to test ID, run ID, attempt, worker, and environment.
- [ ] p50/p95, sample counts, and trends are tracked, not just mean or max.
- [ ] Tests/shards contributing most to elapsed time are identified.
- [ ] Causes are classified: setup, waits, network, DB, browser, code, runner, retries, or artifacts.
- [ ] Every change starts with a hypothesis and evidence prior to editing.
- [ ] Fixtures are reused only while preserving isolation and ownership.
- [ ] Shards are balanced by historical duration.
- [ ] Concurrency matches CPU, RAM, and dependency capacity.
- [ ] Timeout increases, retries, skips, or quarantines are never used to mask slowness.
- [ ] Coverage and fault-detection power remain intact or changes are explicitly approved.
- [ ] Before/after comparisons run on matching configurations and are monitored in CI.
- [ ] Dashboards link directly to runs, reports, and artifacts for investigation.

Tracking slow tests and choosing evidence-based optimizations helps teams speed up feedback without sacrificing quality. By measuring each segment, using percentiles and test-ID histories, diagnosing root causes before changing code, and verifying both speed and stability afterward, test suites can scale without turning CI into an unpredictable bottleneck.

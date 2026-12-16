# Tracking Duration, Queues, and Slowest Tests

A test suite can contain thousands of tests and still run fast if each test has a reasonable duration, workers are balanced, and work is queued properly. Conversely, even a small group of slow tests, an under-provisioned worker, or a backed-up queue can stretch the pipeline, slow down team feedback, and cause test results to arrive too late to support release decisions.

Tracking duration, queues, and slowest tests helps the team answer three operational questions:

1. Where is time being spent: waiting for runners, preparing environments, or executing tests?
2. Which tests contribute most to runtime and pipeline latency?
3. Which changes will shorten feedback time while preserving test reliability and coverage scope?

Within the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, these measurements are part of organizing and operating test runs: they must be collected consistently, tied to source revisions and environments, analyzed as trends, and then used to improve the test suite and CI/CD workflows. The goal is not to make every test run fast at any cost. The goal is to deliver timely, reproducible, and traceable results.

## 1. Distinguishing Test Duration, Wait Time, and Pipeline Time

Before building dashboards, agree on the boundaries of each measurement. Many reports appear contradictory because one measures from pipeline trigger while another measures only from when tests start executing.

### Test execution duration

**Test execution duration** is the interval from when a test begins executing until the test finishes. Explicitly specify whether the measurement includes setup, teardown, fixture initialization, and result collection. If the framework exposes those milestones separately, store each part individually so the true source of slowness can be identified.

For example, a test might consist of:

- Setup: creating data and logging into the application.
- Execution: performing actions and asserting outcomes.
- Teardown: deleting data, closing connections, and releasing resources.

If only a single total number is recorded, the team struggles to tell whether to optimize the assertions, fixtures, or cleanup. If setup and teardown are included in duration, apply that rule consistently across all tests and document it in the metric specification.

### Queue wait time

**Queue wait time** is the interval from when a unit of work enters the queue until a worker picks it up and begins processing. In CI/CD, the work unit can be a pipeline, job, shard, or test unit depending on execution architecture.

A job waiting a long time does not mean the tests themselves are slow. Causes can include no available runners, concurrency limits, busy workers, priority scheduling, or contention on shared resources.

### Worker service time

**Worker service time** is the interval from when a worker picks up a job until the job completes. This scope can include environment preparation, framework startup, test execution, and packaging results. Therefore, job service time is typically broader than a single test's duration.

### End-to-end pipeline elapsed time

**Pipeline elapsed time** is the interval from when a pipeline is requested or triggered until the final result is available. A common decomposition is:

\[
T_{pipeline}=T_{queue}+T_{provision}+T_{setup}+T_{execution}+T_{teardown}+T_{publish}
\]

Where:

- `T_queue`: time waiting to be assigned a worker.
- `T_provision`: time to provision or initialize runners, containers, or environments.
- `T_setup`: preparing data, configuration, dependencies, and shared fixtures.
- `T_execution`: test suite execution span along the end-to-end path.
- `T_teardown`: cleaning up resources after the run.
- `T_publish`: aggregating, uploading, and publishing reports or artifacts.

This is a sequential stage decomposition model. If a pipeline runs multiple jobs in parallel, actual elapsed time depends on the critical path, dependency relationships, and load balance across workers. You cannot sum all test durations and treat that as pipeline time. For example, four tests running concurrently for around 30 seconds each can produce nearly 120 seconds of total test duration while taking only about 30 seconds on the end-to-end wall clock, excluding wait and preparation time.

## 2. Metrics to Track

Do not put every collectable number onto one dashboard. Select metrics tied to operational questions, define how they are calculated, and specify measurement units.

| Group | Metric | Meaning and usage |
|---|---|---|
| Duration | Per-test duration | Find long-running tests; track variation across commits. |
| Duration | Median (p50) | Describes a typical run, less skewed by a few extreme values. |
| Duration | p90, p95, or p99 | Shows the tail of the distribution; useful when some runs drag out abnormally. |
| Duration | Total test time | Estimates cumulative execution cost over a period. |
| Duration | Wall-clock duration | Measures actual end-to-end time of a suite, job, or pipeline. |
| Queue | Queue wait p50/p95 | Measures how long jobs wait before getting a worker. |
| Queue | Queue depth | Number of waiting jobs at a point in time; shows backlog. |
| Queue | Age of oldest job | Age of the longest-waiting job; helps detect job starvation. |
| Queue | Throughput | Number of jobs completed per unit of time. |
| Resources | Worker utilization | Percentage of time workers are busy; must be read alongside queue depth and throughput. |
| Reliability | Retry rate, failure rate, flaky rate | Shows whether time is being consumed by reruns or unstable failures. |

### Median and percentiles

Suppose a test's durations across several runs are 4, 4, 5, 5, 6, and 40 seconds. The arithmetic mean is 10.7 seconds, whereas the median is 5 seconds. One anomalous run pulled the mean up significantly. Thus, median usually describes typical experience better; p95 or p99 reveals tail risk.

The p95 percentile is the value at or below which roughly 95% of observations fall under the chosen percentile method. Systems may use different interpolation methods, so stay consistent when comparing. Do not compare a p95 computed from a very small sample as if it were as stable as a p95 from thousands of runs.

Averages remain useful for calculating total cost or capacity planning. No single statistic fits every purpose:

- Use median to describe typical runs.
- Use p90/p95 to observe high latency and tail cases.
- Use total duration to find tests consuming heavy cumulative resources.
- Use wall-clock time to evaluate the actual feedback time developers wait for.

### Measuring queues across multiple dimensions

Queue depth is only a snapshot of waiting jobs. A queue of 20 jobs lasting a few seconds may be less severe than a queue of 5 jobs persisting for many minutes. Therefore, view queue depth alongside queue wait, age of oldest job, and throughput.

In a stable system, Little's Law describes the relationship between average items in the system, arrival rate, and time spent in the system:

\[
L=\lambda W
\]

Where `L` is the average number of work items in the system, `λ` is the average arrival rate, and `W` is the average time a work item spends in the system. When applying this, use the same system boundary and the same time unit. This is an average relationship under steady-state conditions, not an exact forecasting formula for a sudden load spike.

If job arrival rates remain at or above processing capacity, backlogs tend to grow. Adding workers can help, but only if runners, licenses, databases, test environments, and supporting services still have capacity. If all workers contend over one small database, raising concurrency can make every test slower and worsen total elapsed time.

## 3. Standardizing Measurement Data

Metrics are only valuable when they can be traced back to the exact run and reproduced. Each record should have a stable identifier and enough fields for root-cause analysis.

| Data field | Content to store |
|---|---|
| `run_id` | Unique identifier of the pipeline or suite run. |
| `job_id`, `shard_id`, `worker_id` | Identifies the job, shard, and executing worker. |
| `test_id` | Stable test identifier across file renames or suite reordering if supported by the framework. |
| `test_name`, `file_path`, `suite` | Display name, location, and test group for investigation. |
| `commit_sha`, `branch`, `build_id` | Associated source code revision and build. |
| `environment`, `runner_type` | Environment, OS, runner configuration, or machine type. |
| `attempt`, `retry_of` | Attempt number and reference to the prior attempt if retried. |
| `status` | Passed, failed, skipped, cancelled, or timed out. |
| `queued_at`, `worker_started_at`, `finished_at` | Timestamps used to calculate queue wait and service time. |
| `test_started_at`, `test_finished_at` | Start and end timestamps of test execution. |
| `duration_ms`, `queue_wait_ms` | Duration and queue wait values normalized to milliseconds. |
| `setup_ms`, `teardown_ms`, `artifact_ms` | Durations of individual stages if measurable. |
| `resource_context` | CPU, memory, container, or resource details needed for investigation. |

`test_id` should be durable. Using the full test name or line/index order in a file as the key means renaming or moving a test creates a new history series, making the dashboard think an old test vanished and a new one appeared. Store both the stable ID and the display name so readers can still locate the test in source code.

For duration measurements within a single process, use a monotonic clock to avoid skew when the system clock is synced or adjusted. For events recorded across multiple machines, store UTC timestamps for correlation while noting the time source and clock offset if needed. Do not compute durations by subtracting timestamps from two unsynchronized machines without controlling for clock skew.

Each attempt must be a separate observation. If a test fails and passes on retry, retain the duration and result of both attempts. You can also compute the end-to-end time of the test case, including attempts and retry delays, to evaluate pipeline experience. The two measurements answer different questions and should not overwrite each other.

## 4. Calculating Metrics Consistently

With normalized timestamps, basic calculations include:

\[
T_{queue}=t_{worker\_started}-t_{queued}
\]

\[
T_{test}=t_{test\_finished}-t_{test\_started}
\]

\[
T_{worker}=t_{finished}-t_{worker\_started}
\]

\[
Throughput=\frac{\text{completed jobs in window}}{\text{time window length}}
\]

For example, if 240 jobs complete in 10 minutes, average throughput is 24 jobs/minute. This figure must be segmented by job type or queue if jobs vary widely in size; 24 small jobs/minute is not equivalent to 24 integration test jobs/minute.

To find slow tests, calculate at least median, p95, run count, and total duration over the same time window. A useful ranking table can include:

- `p50_duration`: typical duration.
- `p95_duration`: tail duration.
- `run_count`: number of observations used in the calculation.
- `total_duration`: total consumed time.
- `change_vs_baseline`: change compared to the chosen baseline period.
- `failure_rate` and `retry_rate`: accompanying instability levels.

Do not rank by a single column alone. An 80-second test that runs only once a month may have less overall impact than a 12-second test running hundreds of times a day. Conversely, that 80-second test may sit on the critical path of the release pipeline and require priority despite low frequency. Consider duration, frequency, position in the flow, and criticality of the outcome together.

### Distinguishing slowest tests from highest total-time consumers

These two rankings often differ:

1. **Slowest tests per run:** sorted by median or p95 duration. Used to find tests with high individual latency.
2. **Highest cumulative-cost tests:** sorted by total duration in the window. Used to find tests consuming heavy resources due to frequent execution.

A supporting metric for prioritization is `total_duration = sum(duration of attempts)`. For tests on the critical path, total duration does not directly reflect wall-clock impact; examine the dependency graph, shards, and actual execution schedule.

## 5. Querying Slow Tests and Long Queues

The examples below assume data is stored in a `test_execution_events` table, with each row representing an attempt. Table and column names may vary by system; what matters is preserving the metric definitions.

```sql
-- Tests with high p50, p95, and total duration over the last 30 days.
SELECT
    test_id,
    test_name,
    COUNT(*) AS run_count,
    PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY duration_ms) AS p50_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY duration_ms) AS p95_ms,
    SUM(duration_ms) AS total_duration_ms
FROM test_execution_events
WHERE test_started_at >= CURRENT_TIMESTAMP - INTERVAL '30 days'
  AND status IN ('passed', 'failed', 'timed_out')
  AND duration_ms IS NOT NULL
GROUP BY test_id, test_name
HAVING COUNT(*) >= 10
ORDER BY p95_ms DESC
LIMIT 20;
```

The `HAVING COUNT(*) >= 10` clause is just an example to avoid ranking a test on too few observations. The right threshold depends on run frequency and risk level. For infrequently run tests, widen the time window or display sample size clearly rather than silently dropping them.

The query below aggregates queue wait by runner type:

```sql
SELECT
    runner_type,
    COUNT(*) AS job_count,
    PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY queue_wait_ms) AS queue_p50_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY queue_wait_ms) AS queue_p95_ms,
    MAX(queue_wait_ms) AS queue_max_ms
FROM job_execution_events
WHERE queued_at >= CURRENT_TIMESTAMP - INTERVAL '7 days'
  AND queue_wait_ms IS NOT NULL
GROUP BY runner_type
ORDER BY queue_p95_ms DESC;
```

When reading the results, verify whether runners share the same workload type and priority policy. A runner dedicated to UI tests may have different wait times than one running unit tests; combining them into one percentile can obscure issues in each group.

## 6. Designing Operational Dashboards

A dashboard should help on-call staff or CI/CD maintainers drill from high-level signals down to a specific test or job. A practical layout can consist of four areas.

### Pipeline overview

Display wall-clock p50/p95, completed pipelines, success rate, retry count, and daily or weekly trends. If there is a feedback time target, place the current value next to the target and show the measurement stage.

### Queues and processing capacity

Display queue depth over time, queue wait p50/p95, oldest job age, throughput, available workers, and utilization. A chart where queue depth climbs steadily while throughput stays flat indicates a capacity issue or shared bottleneck to investigate.

### Slowest tests

Display top tests by p50 and p95, while allowing inspection of total duration, run count, retry rate, failure rate, and commit-by-commit trends. Each row should link to the test report or source location so investigators can open the exact evidence.

### Group breakdown

Allow filtering by branch, commit, suite, test type, environment, runner, shard, and status. Compare unit, integration, API, and UI tests separately since they have distinct execution characteristics. Avoid directly comparing durations between two environments with different resource configurations without labeling them.

A dashboard can use the following charts:

- Trend lines for p50 and p95 over time to spot growth or spikes.
- Queue depth and throughput on the same time axis to see whether backlogs are draining.
- Top-N slow tests table, sortable by p95 or total duration.
- Heatmap by suite and shard to detect unbalanced shards.
- Pipeline breakdown into queue, provisioning, setup, execution, and publish.

Set clear default filters and time ranges. When opening a chart, readers need to know which branch, environment, and window the figures cover, and whether retries are included. Dashboards without context easily lead to wrong conclusions.

## 7. Investigation Workflow When Duration Increases

When a pipeline runs slower than usual, isolate the cause step by step instead of immediately optimizing the top test on the leaderboard.

### Step 1: Verify the signal

Compare against a baseline for the same branch type, suite, runner, and environment. Verify that the time window, sample size, tool versions, and metric calculations have not changed. Check whether the shift is a one-off spike or a sustained trend.

### Step 2: Locate the stage where time increased

Compare queue wait, provisioning, setup, execution, and publish. If queue wait grew while test duration stayed stable, prioritize inspecting runners and queue policies. If execution grew, move to analyzing tests, data, and resources. If publish grew, inspect artifact sizes, storage, and report aggregation steps.

### Step 3: Segment the data

Compare by commit, suite, shard, worker, environment, and test type. If all tests on a single worker are slow, the cause may be the machine or shared resources. If only one test is slow across multiple workers, examine that test's logic, fixtures, network calls, or data.

### Step 4: Inspect test or job evidence

Read logs, traces, reports, retry history, and resource telemetry. Determine whether the test is waiting on fixed sleeps, calling external services, querying large tables, recreating fixtures repeatedly, or experiencing data contention. For timeouts, distinguish actual active execution time from time spent blocked until the timeout expires.

### Step 5: Choose an impactful change

Prioritize measurable changes with controlled risk, such as safely reusing fixtures, replacing fixed waits with synchronization conditions, trimming unnecessary data, rebalancing shards, or scaling runner capacity when evidence proves saturation. Do not remove assertions, cut critical scope, or disable tests solely to make the dashboard look better.

### Step 6: Verify after the change

Run the same test set under comparable conditions and compare median, p95, wall-clock, failure rate, and retry rate against the baseline. Check functional results as well to ensure optimization did not reduce defect-detection capability. Record commit, environment, configuration, and before/after evidence.

## 8. Recognizing Common Bottleneck Patterns

| Observed symptom | Possible cause | Investigation direction |
|---|---|---|
| Queue wait rises, test duration stable | Runner shortage, concurrency cap, backlog, or queue priority | Check job arrival rate, throughput, available workers, account limits, and schedules. |
| Multiple tests on the same worker are slow | CPU/memory shortage, slow I/O, noisy neighbor, or overloaded shared service | Compare utilization, memory pressure, I/O, and dependency response times per worker. |
| One test consistently slow across workers | Expensive test logic, large data queries, heavy fixtures, or network dependencies | Use traces and logs to break down steps; repeat in a controlled environment. |
| p50 stable but p95 rises | Outliers, unstable environment, contention, or external dependencies | Analyze tail attempts; correlate worker, time of day, and dependencies. |
| Total test duration rises, wall-clock barely changes | More tests running in parallel or test count increased | Check concurrency, critical path, and resource cost; pipeline is not necessarily slower. |
| Wall-clock rises while total duration barely changes | Queue, provisioning, sequential dependencies, or unbalanced shards | Break down stages and identify jobs on the critical path. |
| Tests retry frequently | Flaky tests, overly tight timeouts, or unstable dependencies | Measure attempts, retry delays, and flaky rates separately; investigate root causes. |
| One shard always finishes last | Unbalanced test splitting or concentrated heavy tests | Compare total duration and wall-clock per shard; update distribution strategy. |

### Slow queues do not automatically mean increasing concurrency

Before adding workers, check real system bottlenecks. Databases, auth services, test licenses, shared accounts, IP addresses, or staging environments can be constraining resources. Increasing concurrency when a dependency is already saturated often increases response times, triggers timeouts, and generates more retries.

Concurrency changes should be tested incrementally. Monitor queue wait, throughput, duration, errors, and dependency resources in the same rollout. Keep the new configuration only if throughput or wall-clock improves while reliability remains acceptable.

### Slow tests due to synchronization and external dependencies

Fixed `sleep` calls often force tests to wait even after conditions are ready. They can be replaced with polling using appropriate timeouts and intervals, while capping total wait time and emitting contextual error messages. For external services, log call duration, response codes, and dependency identifiers; consider test doubles or controlled data when test objectives allow.

### Flaky tests and retry overhead

A test with normal first-attempt duration that frequently fails and retries can create major pipeline overhead. Track separately:

- Duration of each attempt.
- Number of retries per test case.
- Total retry time and intervals between attempts.
- Percentage of tests turning from fail to pass after retry.
- Failure rates by worker, environment, and dependency.

Retries can keep a pipeline moving short-term, but they do not fix the root cause of flakiness. Preserve first-attempt results so dashboards do not mask instability behind a final passing status.

## 9. Baselines, Alert Thresholds, and Time Budgets

A baseline is a reference benchmark defined under comparable conditions. You can use a recent period of stable operation or a validated set of commits. Do not pick an arbitrary baseline after durations have already risen, as that normalizes degradation.

A regression detection rule can combine absolute and percentage increases:

\[
\Delta T=T_{current}-T_{baseline}
\]

\[
\Delta T_{percent}=\frac{T_{current}-T_{baseline}}{T_{baseline}}\times100\%
\]

For example, p95 rising from 20 seconds to 26 seconds is a 6-second increase, or 30%. An alert rule can require exceeding both a percentage threshold and an absolute threshold, with a sufficient number of runs. This avoids noisy alerts caused by minor fluctuations in tests that normally take only a few milliseconds.

Thresholds should reflect feedback goals and workload characteristics. Separate time budgets can be set for:

- Queue wait p95 of critical pipelines.
- Wall-clock p95 of pre-merge test suites.
- Maximum duration or regression margin for critical tests.
- Retry rate or flaky test rate.
- Time from test completion to report readiness.

Do not apply the same duration threshold across unit tests, UI tests, and performance tests. Categorize by purpose and criticality. For infrequently executed tests, display observation counts and use trend-based alerts rather than concluding from a single sample.

To avoid noisy alerts, require the condition to persist over multiple consecutive windows or a minimum number of runs. Alerts should link to relevant dashboards and runbooks, stating the metric, baseline, magnitude of change, and owning team.

## 10. Example Reading Metrics for a Pipeline

Suppose a test pipeline reports the following illustrative figures:

| Stage | Duration |
|---|---:|
| Waiting for runner | 90 seconds |
| Environment provisioning | 40 seconds |
| Shared setup | 30 seconds |
| Suite wall-clock execution | 360 seconds |
| Teardown | 20 seconds |
| Report aggregation and upload | 15 seconds |
| **End-to-end total** | **555 seconds (9 minutes 15 seconds)** |

In the same pipeline, cumulative test duration is 1,080 seconds because many tests run in parallel. There is no contradiction: 1,080 seconds is the sum of execution times across tests, while 360 seconds is the actual wall-clock span of the execution stage.

The dashboard shows weekly queue wait p95 at 75 seconds, up from a 25-second baseline, while test p50 duration is nearly unchanged. A reasonable initial conclusion is to investigate runner capacity or queue policies before modifying tests.

Another illustrative top-tests table shows:

| Test | Run count | p50 | p95 | Total duration |
|---|---:|---:|---:|---:|
| `checkout_e2e` | 45 | 72 seconds | 81 seconds | 54 minutes |
| `catalog_search` | 12 | 48 seconds | 64 seconds | 9.6 minutes |
| `invoice_pdf` | 8 | 30 seconds | 120 seconds | 6 minutes |
| `user_import` | 100 | 22 seconds | 27 seconds | 36.7 minutes |

`checkout_e2e` has the highest typical duration in the table, whereas `user_import` carries a large cumulative cost due to high run frequency. `invoice_pdf` has a wide gap between p50 and p95, suggesting some anomalous runs worth investigating. The team should also examine the critical path before deciding which test most impacts wall-clock time.

From this data, the team can open three investigation tracks: runner backlog, the cost of `checkout_e2e`, and the variance of `invoice_pdf`. After making changes, rerun under the same conditions and compare queue wait, p50/p95, wall-clock, retry rate, and functional outcomes.

## 11. Mistakes That Skew Conclusions

1. **Bundling queue wait into test duration:** causes the team to optimize the wrong component. Store stages separately.
2. **Using only the mean:** a few outliers can mask typical duration or make variance hard to explain. Combine median, percentiles, and total duration.
3. **Ranking without showing sample size:** a test that ran once should not be treated as consistently slow. Always display `run_count`.
4. **Mixing all environments and runners:** resource or configuration differences make results incomparable. Segment or normalize explicitly.
5. **Looking only at the slowest single test:** overlooks tests that run frequently, retry heavily, or sit on the critical path. Examine duration, frequency, retries, and dependencies together.
6. **Recording only final post-retry results:** hides flakiness signals and underestimates real elapsed time. Store every attempt.
7. **Scaling workers without measuring dependencies:** can overload shared systems and generate more failures.
8. **Subtracting timestamps across machines while ignoring clock skew:** can yield negative or inaccurate durations. Use monotonic clocks in-process and control cross-machine time sync.
9. **Changing measurement definitions while still comparing against the old baseline:** creates artificial trends. Version metric definitions and mark change points.
10. **Optimizing duration by dropping necessary checks:** lowers defect-detection capability. Any optimization must preserve test requirements and be verified by results.

## 12. Periodic Operations Checklist

### Before each test cycle

- Verify runners, environments, data, and dependencies are ready.
- Check queues, concurrency limits, and schedules that could affect the test run.
- Ensure `run_id`, commit, branch, environment, and test IDs are captured.
- Confirm timestamps, duration units, and retry rules are consistent.

### During execution

- Monitor queue depth, queue wait, throughput, and worker utilization.
- Track wall-clock alongside test and shard durations.
- Watch for unusually long jobs, disconnected workers, and rising retries.
- Store logs, reports, traces, and artifacts linked to the exact run.

### After execution

- Reconcile pipeline elapsed time against its component stages.
- Review top tests by p50/p95 and total duration; check sample sizes.
- Inspect retried, flaky, timed-out tests and late-finishing shards.
- Compare against an equivalent baseline; record regressions and evidence.
- Assign improvement tasks with an owner, priority, and verification criteria.

### Trend monitoring

- Review dashboards and alerts on the team's operational cadence.
- Update baselines when validated architecture or configuration changes occur.
- Check newly slow tests and tests with rising cumulative cost.
- Evaluate the impact of changes across multiple runs, not just a single success.

## 13. Records to Retain for Traceability

A reproducible duration analysis should store at minimum: sampling window, branch/suite/environment filters, metric definitions, query or dashboard version, baseline used, list of affected tests/jobs, commits, and log/report evidence. If runners or concurrency changed, record before and after configurations along with the effective timestamp.

When filing a defect or improvement item, describe impact with concrete data: how much queue wait p95 increased, which test saw a p95 spike, which shard became the critical path, how much time retries consumed, and reproduction conditions. After resolution, link before/after measurements under the same metric definition. This enables the team to distinguish a sustained improvement from random noise.

Tracking duration, queues, and slowest tests is an ongoing practice tied to every test cycle. When data carries context, measurements stay consistent, and results link to evidence, teams can pinpoint true bottlenecks, speed up CI/CD feedback, and maintain a trustworthy test suite.

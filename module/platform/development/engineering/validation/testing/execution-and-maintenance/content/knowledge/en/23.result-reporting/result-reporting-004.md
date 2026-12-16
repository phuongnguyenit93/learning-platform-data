# Calculating Execution Duration, Queue Wait Time, and Total Run Time

A test report needs to convey more than just how many tests passed or failed. Operations teams also need to know how long pipelines waited to start, how long tests actually ran, and how much time elapsed from request creation to final result publication. These three durations reflect distinct issues: CI system capacity, test suite efficiency, and developer feedback latency.

Measuring only test execution time can cause teams to miss runner queues or environment provisioning eating up most of the feedback loop. Conversely, looking only at total pipeline time makes it hard to tell whether to optimize tests, scale runners, or speed up report aggregation. Therefore, define timing milestones consistently, capture stage-by-stage evidence, and present results so runs are comparable over time.

## 1. Distinguishing the Three Time Metrics

Three core metrics belong in every report: queue wait time, execution duration, and end-to-end run duration.

| Metric | Start Point | End Point | Question Answered |
|---|---|---|---|
| Queue / wait time | When CI receives the request or an eligible job enters the queue | When a runner/job begins picking up work | How long until resources became available to start? |
| Execution duration | When the measured execution phase starts | When that phase completes | How long did the actual testing work take? |
| End-to-end run duration | When the run request is created or accepted | When the final result is published | How long did the requester wait for results? |

Naming varies across CI platforms. A platform may expose `queued`, `pending`, `waiting`, `in_progress`, or `duration`. Before comparing metrics across projects, agree on which milestones belong to each metric.

Example: a PR triggers a pipeline at 10:00, the job sits queued until 10:04, the runner starts setting up the environment at 10:04, tests execute from 10:05:30 to 10:12:30, and report aggregation finishes at 10:13. Then:

- Runner queue wait time: 4 minutes.
- Environment setup time: 1 minute 30 seconds.
- Test execution duration: 7 minutes.
- Aggregation and finalization time: 30 seconds.
- End-to-end run time: 13 minutes from 10:00 to 10:13.

In the report, do not label the entire 13 minutes as "test execution time." Tests executed for only 7 minutes; the rest belongs to queuing, setup, and pipeline finalization.

## 2. Identifying Milestones in a Run Lifecycle

To calculate accurately, record events with clear start and end timestamps. A test pipeline may include the following stages:

1. **Request created:** PR, push, schedule, or manual trigger creates a run request.
2. **Queued:** CI determines the job is eligible and waits for a runner or execution slot.
3. **Runner assigned / started:** machine or container begins processing the job.
4. **Environment setup:** checking out code, downloading dependencies, starting services, restoring data, and running migrations.
5. **Test collection:** test runner discovers tests, loads plugins, initializes shared fixtures, and plans execution.
6. **Test execution:** test cases start and finish; may span multiple workers or shards.
7. **Evidence collection:** exporting logs, JUnit reports, coverage, traces, and artifacts.
8. **Result aggregation:** merging results across jobs/shards, evaluating required conditions, and updating pipeline status.
9. **Cleanup:** releasing resources, deleting temporary data, and terminating the job.
10. **Result publication:** CI displays final status or posts status checks back to the PR.

Not every project needs to measure every stage, but at minimum separate runner wait time, setup, test execution, and total time. For large suites, measuring collection, fixture setup, teardown, and artifact upload separately can pinpoint growing overhead.

## 3. Formulas for Timing Metrics

Given these timestamps:

- \(t_{request}\): timestamp when the run request was created.
- \(t_{start}\): timestamp when the runner started picking up the job.
- \(t_{exec-start}\): timestamp when test execution began.
- \(t_{exec-end}\): timestamp when test execution ended.
- \(t_{complete}\): timestamp when the final result was published.

Then:

\[
T_{wait} = t_{start} - t_{request}
\]

\[
T_{execution} = t_{exec-end} - t_{exec-start}
\]

\[
T_{total} = t_{complete} - t_{request}
\]

If stages execute sequentially with clear boundaries, this can decompose into:

\[
T_{total} = T_{wait} + T_{setup} + T_{execution} + T_{report} + T_{cleanup}
\]

In practice, a pipeline might upload artifacts in parallel with teardown, or run multiple jobs concurrently. In that case, never sum all job durations to infer total run time. Total run time is computed from the run's actual start and completion timestamps; parallel stages are analyzed along the critical path.

The end point definition must also be consistent. If the goal is developer experience, end when the status check displays the result. If the goal is runner cost, end when the runner releases resources. The two metrics can differ and should be named distinctly.

## 4. Measuring Wait Time in CI

Wait time can arise at multiple layers:

- Job waiting for a matching runner by label, OS, architecture, or deployment region.
- Runners available, but the organization or repository concurrency limit is reached.
- Runner provisioning a VM, container, or ephemeral environment.
- Job waiting for environment approval, a resource lock, or an upstream dependency job to finish.
- Scheduled run delayed by CI platform load.

Do not lump all pre-test time into "queue time" if they can be separated. For instance, waiting on environment approval differs from waiting on a runner and requires different ownership.

Record these timestamps:

| Milestone | Operational Meaning |
|---|---|
| `requested_at` | User or event created the request |
| `queued_at` | Job entered the queue |
| `runner_assigned_at` | A runner picked up the job |
| `job_started_at` | First step of the job began |
| `approval_requested_at` / `approved_at` | Approval wait time if applicable |

If a runner is allocated immediately but takes several minutes to boot a container, that is provisioning time, not queue time. Accurate classification clarifies whether to add runners, optimize images, trim installed dependencies, or streamline approval workflows.

## 5. Measuring Test Execution Duration

Execution duration can be measured at the suite, test case, fixture, or business-step level. Distinguish:

- **Test case duration:** from test start to test end, including setup/teardown operations within the runner's measurement scope.
- **Fixture duration:** time spent creating and tearing down fixtures; session-scoped fixtures may run once per suite.
- **Test collection time:** discovering and loading tests before test cases begin.
- **Suite duration:** from test runner start to runner completion, including collection and runner overhead if measured that way.

Metric names must state their scope. If a report calls something "test duration" yet includes dependency installation and database startup, that figure cannot be compared directly to a report measuring test cases alone.

With pytest, duration reporting highlights slow tests:

```bash
# Show the 20 slowest tests
pytest --durations=20

# Include even very short tests in the duration report
pytest --durations=0

# Export results as JUnit XML for CI aggregation
pytest --junitxml=reports/junit.xml
```

JUnit XML usually records per-test-case durations. Verify how plugins and runners account for fixtures, setup, and teardown before using those figures as total suite duration. Runner duration reports are one source; CI timestamps are another source for measuring the full job.

## 6. Calculating End-to-End Run Time

End-to-end run time reflects the duration from the initial request to final results. This is the metric closest to the CI user's experience.

Example pipeline with two jobs:

| Stage | Job A: Unit | Job B: Integration |
|---|---:|---:|
| Queue | 2 min | 3 min |
| Setup | 1 min | 2 min |
| Test | 4 min | 8 min |
| Report upload | 30 sec | 1 min |

If both jobs start in parallel once assigned runners, total time is not the sum of 21 minutes 30 seconds. Job B's critical path is 3 + 2 + 8 + 1 = 14 minutes; Job A finishes after 7 minutes 30 seconds. If the request timestamp is 0 and both jobs queue concurrently, the pipeline finishes in roughly 14 minutes, assuming aggregation adds negligible time.

If an aggregation job needs an extra 30 seconds after both jobs finish, total time becomes 14 minutes 30 seconds. If the two jobs must run sequentially because they share an environment, total time may approach the sum of their durations. Thus, record dependencies and actual timestamps rather than summing durations mechanically.

With sharding, suite completion time is typically governed by the slowest shard plus aggregation time. If 4 shards take 4, 5, 6, and 11 minutes respectively, parallel execution takes about 11 minutes; the 26-minute sum represents cumulative execution effort, not the wait time when shards run concurrently.

## 7. Computing Metrics in Parallel Environments

When multiple tests run concurrently, at least three quantities must be distinguished:

- **Elapsed time / wall-clock time:** actual time passed from start to finish.
- **Cumulative execution time:** sum of durations across all tests or workers; can be many times larger than elapsed time.
- **Critical-path duration:** duration of the dependent chain of tasks determining the earliest possible completion.

For example, 4 workers running together for 5 minutes: elapsed time is roughly 5 minutes, while total worker time may be around 20 minutes if all 4 workers stay busy throughout. One cannot say the suite took 20 minutes in the sense of a user waiting 20 minutes.

For parallel jobs, report both elapsed time and total worker/test time when assessing resource utilization. When serial steps precede or follow a parallel stage, a simple model is:

\[
T_{suite} \approx T_{serial-before} + \max(T_{shard_1},\ldots,T_{shard_n}) + T_{serial-after}
\]

This model works well when shards are independent and start around the same time. If runners are allocated with staggered start times or job dependencies exist, compute the critical path from actual timestamps.

## 8. Measuring Time with Appropriate Clocks

When measuring duration within a single process, prefer a monotonic clock such as `time.perf_counter()` in Python. Monotonic clocks measure elapsed intervals and are unaffected by system wall-clock adjustments.

```python
import time

started = time.perf_counter()
run_test_step()
elapsed_seconds = time.perf_counter() - started

print(f"Execution: {elapsed_seconds:.3f}s")
```

For timestamps linked across multiple systems, store timezone-aware UTC timestamps, such as ISO 8601. However, avoid subtracting timestamps from two different machines unless clock synchronization guarantees are known. NTP skew or clock drift can produce negative or inaccurate durations.

Practical rules:

- Use monotonic clocks to measure durations within the same process or host.
- Use UTC timestamps to record events and correlate across services.
- Synchronize system clocks via NTP or an equivalent mechanism.
- Record timestamp source and precision if millisecond-level analysis is needed.
- Never double-count nested durations. For example, if suite duration already includes test duration, do not sum both into a new total.

## 9. Computing Averages, Percentiles, and Trends

A single run is insufficient to characterize operational performance. Wait and execution times fluctuate with CI load, runner count, dependency caches, suite size, and helper service health.

Track:

- **Mean:** average duration; useful for estimating total cost, but sensitive to outliers.
- **Median (p50):** middle value; typically represents typical experience better than the mean.
- **p90/p95/p99:** upper percentiles; reveal slow runs and tail variance.
- **Min/max:** lowest/highest values; useful for bounds, not representative of trends.
- **Count:** sample size in the statistical window; percentiles over too few samples are unstable.

Example weekly tracking table:

| Metric | Last Week | This Week | Change |
|---|---:|---:|---:|
| Queue p50 | 45 sec | 60 sec | +15 sec |
| Queue p95 | 3 min | 6 min | +3 min |
| Execution p50 | 8 min | 7 min 30 sec | -30 sec |
| Total duration p50 | 12 min | 13 min | +1 min |
| Run count | 420 | 438 | +18 |

In this example, the test suite became 30 seconds faster at the median, yet total duration rose by one minute because queues lengthened. Tracking execution duration alone would miss the runner capacity issue.

When computing percentiles, group runs with comparable conditions: trigger type, runner class, suite, branch, environment, and test scope. Do not mix PR smoke tests with nightly regression suites in a single aggregate percentile. Also exclude canceled, infrastructure-errored, or incomplete runs when they do not measure the same quantity; still track the rate and wait time of those runs as separate operational metrics.

## 10. Diagnosing Increases in Wait and Execution Times

When a metric rises, isolate the stage responsible for the change.

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Queue grows, execution stable | Too few runners, concurrency cap, overly narrow runner labels | Track queued job counts, runner utilization, and provisioning time |
| Queue stable, setup grows | Slow dependency downloads, large images, slow checkout or migrations | Cache dependencies, optimize images, instrument individual setup steps |
| Setup stable, execution grows | More tests, larger datasets, slower fixtures, or regressions | Compare durations by test, group, and fixture |
| Only one shard spikes | Skewed test distribution or a group with slow tests | Inspect per-test durations and rebalance shards using history |
| Execution grows when parallelized | Contention on database, CPU, locks, or shared data | Check backend service load and actual concurrency levels |
| Report/cleanup grows | Large artifacts, slow uploads, teardown resource leaks | Measure payload sizes, network throughput, and individual finalization hooks |
| Total grows while jobs do not | Waiting on approvals, dependencies, or aggregation | Inspect gaps outside test jobs |

Do not mechanically optimize the single slowest test. One 10-minute test might be a vital regression check, whereas 100 small tests each wasting 2 seconds recreating a fixture impose a larger cumulative cost. Prioritize by total time, run frequency, and critical-path impact.

## 11. Recording Timing Data in Reports

Each run should produce a summary record with consistent fields. Example:

```json
{
  "run_id": "ci-8421",
  "trigger": "pull_request",
  "commit_sha": "4f2a9c1",
  "requested_at": "2026-12-11T10:00:00+07:00",
  "runner_started_at": "2026-12-11T10:04:00+07:00",
  "execution_started_at": "2026-12-11T10:05:30+07:00",
  "execution_finished_at": "2026-12-11T10:12:30+07:00",
  "completed_at": "2026-12-11T10:13:00+07:00",
  "queue_seconds": 240,
  "setup_seconds": 90,
  "execution_seconds": 420,
  "report_seconds": 30,
  "total_seconds": 780,
  "test_summary": {
    "passed": 812,
    "failed": 2,
    "skipped": 6
  }
}
```

This is illustrative data. In production systems, durations should be derived from reliable event timestamps and stored with their measurement source. If there are approval, provisioning, collection, cleanup, or parallel job stages, add dedicated fields instead of forcing every stage into `setup_seconds`.

When multiple jobs exist, store a job/shard array containing queue, setup, execution, report, status, and start/end timestamps. Run-level reports can display the critical path, slowest job, and total worker time. Do not sum `queue_seconds` across all jobs and call it the pipeline's wait time; total queue-seconds may be reported as aggregate wait resource consumption, but label it explicitly.

## 12. Using Durations for CI Planning and Improvement

Timing metrics can be used to:

- Forecast when a PR will receive results and set feedback targets by suite type.
- Identify peak hours causing runner queues to spike.
- Decide when to add runners, adjust concurrency, or separate runners by workload.
- Select tests for optimization based on total time and critical-path impact.
- Design balanced shards using historical durations.
- Detect time regressions in tests or fixtures.
- Evaluate the impact of dependency caches, container images, and ephemeral environments.

When setting CI SLOs, specify the run type and exact start/end points. For example: "95% of PR smoke pipelines reach final status within 12 minutes, measured from when CI receives the event until the status check is updated." This defines an end-to-end user experience target; saying only "tests finish in 8 minutes" leaves ambiguity over whether queue and setup times are included.

Never meet timing targets by dropping necessary tests or raising concurrency beyond what backing services can sustain. Optimization should accompany reliability: monitor failure rates, flaky tests, skipped tests, and coverage to ensure speedups do not degrade test quality.

## 13. Timing Report Checklist

- [ ] Queue, execution, and total duration are clearly defined.
- [ ] Timestamps exist for request, runner start, execution start/end, and completion.
- [ ] Runner queue, approval, and provisioning times are separated where needed.
- [ ] Setup, collection, test, report, and cleanup are separated when operationally meaningful.
- [ ] Parallel job durations are not summed to compute elapsed time.
- [ ] Elapsed time, cumulative worker time, and critical path are distinguished.
- [ ] Monotonic clocks are used for local durations and UTC timestamps for distributed events.
- [ ] Durations are reported per test, suite, shard, and job.
- [ ] Mean, median, p95/p99, and sample sizes are tracked across comparable run groups.
- [ ] Stage-by-stage changes are analyzed before deciding on optimizations.
- [ ] Data is stored linked to run ID, commit, trigger, and environment.
- [ ] SLO targets specify clear start points, end points, and run scope.

## Conclusion

Queue wait time reveals how long CI takes to allocate resources; execution duration reveals how long tests or suites take to run; end-to-end time reflects how long requesters wait for final results. Capture clear event timestamps, separate setup and reporting overhead, compute the critical path for parallel runs, and track statistics across comparable run groups. Reporting queue, execution, elapsed time, and critical path together equips teams to pinpoint bottlenecks, plan CI capacity, and speed up feedback without sacrificing test suite reliability.

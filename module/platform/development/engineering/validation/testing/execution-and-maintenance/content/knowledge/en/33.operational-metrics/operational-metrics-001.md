# Measuring Test Suite Feedback Time from Commit to Result

Test suite feedback time indicates how long a change must wait from the moment CI accepts a commit until the team receives actionable test results. This is a critical operational metric in CI/CD: overly slow feedback lengthens the bug-fix loop, delays reviews, and slows down merge decisions.

This time does not consist solely of when tests execute. Runner queue wait, checkout, dependency downloads, environment provisioning, test data preparation, artifact collection, and report publication all affect when a developer receives results. Measuring each stage separately helps pinpoint the true bottleneck and improve the feedback loop while preserving test reliability.

## 1. Concept of Commit-to-Result Feedback Time

Commit-to-result feedback time is the elapsed time from when CI accepts a commit to when test results are published.

A pipeline may execute tests in a few minutes yet spend many additional minutes waiting for a runner, downloading dependencies, provisioning the environment, or publishing reports. Therefore, test execution time and commit-to-result time should be tracked separately.

~~~text
Commit-to-result time =
    Result published timestamp - Commit accepted timestamp
~~~

Where:

- Commit accepted timestamp: the time when CI or the orchestration system receives the commit/push event and accepts creating a run.
- Result published timestamp: the time when results become consumable, for example when the status check is updated on the pull request or the final report is published.

Commit author date or committer date should not be used as the default start timestamp. Those timestamps can be stale, change during a rebase, or depend on the developer's local clock. For CI operational metrics, the timestamp when the webhook/event is accepted by CI is usually more consistent. If the organization wants to measure from when the user runs push, a timestamp from a reliable event source and a clear rule for handling event delivery latency are required.

The end milestone must also be agreed upon. If the goal is feedback speed for developers, measure when the first sufficiently reliable result is published. If the goal is time to merge, measure when all required gates have completed. These two metrics are different and should be tracked separately.

## 2. Distinguishing Related Timing Metrics

Do not collapse all pipeline timings into a single metric. Each metric answers a different operational question.

| Metric | Start milestone | End milestone | Meaning |
| --- | --- | --- | --- |
| Commit-to-first-feedback | CI accepts commit | First actionable result published | How long a developer waits for the first signal |
| Commit-to-final-result | CI accepts commit | All required checks have final results | How long until a final decision is available |
| Queue wait time | Job is queued | Runner starts picking up the job | Whether runner capacity meets demand |
| Environment setup time | Runner starts setup | Environment is ready | Whether provisioning dependencies/services is slow |
| Test execution time | Tests start | Tests finish | How long the test suite takes to execute |
| Report processing time | Tests finish | Report is aggregated and published | Whether artifact collection and status updates are slow |
| Pipeline duration | Pipeline starts | Pipeline finishes | Total workflow time as defined by CI |

For example, test execution time might be only 8 minutes while commit-to-final-result is 22 minutes due to 7 minutes of queue wait, 4 minutes of setup, and 3 minutes of report processing. If the team only optimizes test code, they may miss the largest bottleneck.

## 3. Choosing Start and End Milestones

Before collecting data, document the metric definition so every dashboard and report uses the same calculation.

### Start milestone

You can choose webhook received, run accepted, or job queued. It is recommended to use the time CI receives the event or run accepted for commit-to-result. Queue wait is part of the feedback experience because the developer is still waiting during that period. Starting from when the runner begins execution omits resource wait time from the metric.

### End milestone

You can choose first actionable result, required checks completed, or final report published. A lint or unit test job may publish results early while integration tests are still running. In that case, clearly label which stage produced the result. Do not label a preliminary result as the final gate.

~~~text
T0 = CI accepted the commit event
T1 = first actionable test result published
T2 = all required checks completed and final status published

Time to first feedback = T1 - T0
Commit to final result = T2 - T0
~~~

## 4. Stages Making Up Commit-to-Result Time

A test run typically goes through the following stages:

1. Accepting the commit and creating the pipeline run.
2. Analyzing changes, selecting the test suite, and creating jobs.
3. Queuing for a runner or resources.
4. Checking out source code and downloading dependencies/cache.
5. Starting containers, databases, browsers, or dependent services.
6. Preparing fixtures and test data.
7. Executing tests by suite/shard.
8. Collecting logs, reports, and artifacts.
9. Aggregating results, retrying, or handling incomplete tests.
10. Publishing status checks and reports to users.

Total time can be modeled across sequential stages:

~~~text
Commit-to-result =
    Event handling
  + Queue wait
  + Checkout and dependency setup
  + Environment provisioning
  + Test data preparation
  + Test execution
  + Artifact collection
  + Result aggregation and publication
~~~

In practice, some stages run in parallel. Do not sum the durations of all jobs as if they were sequential. End-to-end duration is calculated from the actual start milestone to the actual end milestone; stage duration is used for separate analysis. When jobs run in parallel, the pipeline is usually governed by the last-finishing branch and dependencies between stages.

## 5. Collecting Timestamps for Each Stage

To analyze bottlenecks, record timestamps at meaningful events. At minimum, include:

| Event | Timestamp field | Purpose |
| --- | --- | --- |
| Commit event received | event_received_at | Metric start milestone |
| Run created | run_created_at | Measure orchestration latency |
| Job queued | queued_at | Start measuring queue wait |
| Runner assigned | runner_assigned_at | End queue wait |
| Checkout completed | checkout_completed_at | Measure checkout |
| Dependencies ready | dependencies_ready_at | Measure dependency download/install |
| Environment ready | environment_ready_at | Measure provisioning/setup |
| Test started | tests_started_at | Start execution |
| Test completed | tests_completed_at | End execution |
| Artifacts uploaded | artifacts_uploaded_at | Measure upload/collection |
| Report aggregated | report_aggregated_at | Measure aggregation |
| Status published | result_published_at | Feedback end milestone |

Not every system provides all these events out of the box. Instrumentation can be added in the pipeline or wrapper scripts. Each event should carry run ID, job ID, commit SHA, and attempt ID so they can be correlated accurately.

Use UTC timestamps in a standard format, such as ISO 8601. For durations measured within a single process, use a monotonic clock to avoid errors when the system clock is resynchronized. When comparing timestamps across multiple machines, synchronize clocks and record the timestamp source. Do not directly subtract two timestamps from runners with drifted clocks without accounting for clock skew.

## 6. Linking Results to the Right Commit

A pipeline run may test a single commit, multiple commits batched together, or a pull request with multiple updates. Without explicitly modeling this relationship, commit-to-result metrics will be inaccurate.

Each report should record the repository, branch, actual checked-out commit SHA, pull request/change request ID, event ID, run ID, test suite, test selection, job/shard/attempt ID, and parent run or rerun reference.

If a run tests multiple commits at once, record the commit set and the time-attribution policy. Do not attribute a batch run's time to each commit as if every commit had its own dedicated run. You can report time from the latest commit included in the tested batch while recording the number of commits in the batch.

For pull requests, distinguish commit-to-result per head SHA from PR feedback time. A PR may receive multiple pushes; each head revision should be linked to its corresponding report. If an older run completes after the head SHA has changed, the stale result should not be displayed as the gate for the newer revision.

## 7. First Actionable Result

Not every log or notification is useful feedback. A first actionable result must meet at least the following criteria:

- Identifies the commit and the test stage that ran.
- Indicates pass, fail, error, or incomplete.
- Includes a test ID or job reference to locate the failure.
- Provides a failure message and minimal artifacts if tests fail.
- Is published where developers or the orchestration system can consume it.

A "pipeline started" line is not test feedback. A setup error before tests begin may be infrastructure feedback, but it is not a suite assertion outcome. Separate first infrastructure feedback from first test outcome if the two have different meanings.

If the pipeline runs unit tests first and integration tests later, unit test results can be published as soon as they complete. In that case, track both first-feedback latency and final-result latency. Early publication helps developers fix bugs faster, provided the UI/status clearly shows which checks are still running.

## 8. Calculation Formula and Example

Suppose CI accepts a commit at 09:00 and publishes the final result at 09:18.

| Stage | Start | End | Duration |
| --- | --- | --- | ---: |
| Event handling and run creation | 09:00 | 09:01 | 1 minute |
| Queue wait | 09:01 | 09:04 | 3 minutes |
| Checkout and dependencies | 09:04 | 09:07 | 3 minutes |
| Environment/data setup | 09:07 | 09:09 | 2 minutes |
| Test execution | 09:09 | 09:16 | 7 minutes |
| Artifact and report publication | 09:16 | 09:18 | 2 minutes |
| **Total** | **09:00** | **09:18** | **18 minutes** |

Calculation:

~~~text
Commit-to-final-result = 09:18 - 09:00 = 18 minutes
Queue wait = 09:04 - 09:01 = 3 minutes
Test execution = 09:16 - 09:09 = 7 minutes
~~~

If the unit test stage publishes the first result at 09:11:

~~~text
Commit-to-first-feedback = 09:11 - 09:00 = 11 minutes
Commit-to-final-result = 18 minutes
~~~

The team can see that developers receive the first signal after 11 minutes, but still need another 7 minutes for the final result. The two metrics serve two different decisions.

## 9. Choosing Units and Dataset Population

Common units are seconds or minutes. Store raw durations in milliseconds/seconds for analysis and display minutes on dashboards. Do not round before aggregating because it can skew percentiles.

When computing metrics, define the population:

- Only pull request runs or also nightly runs?
- Only required checks or all test jobs?
- Are developer-triggered reruns included?
- Are canceled, timed-out, or infrastructure-failure runs included?
- Are experimental runs or pipelines that run no tests excluded?
- When a run has multiple suites, do you measure per suite, the whole pipeline, or both?

Metrics should exist at each level:

- Pipeline-level: from commit event to final status.
- Suite-level: from suite job queued to suite report.
- Stage-level: queue, setup, execution, and publication.
- Test-level: duration of each test case or attempt.

Do not mix nightly full regressions with pull request smoke suites in the same distribution when their goals and scopes differ.

## 10. Using Percentiles Instead of Only Looking at Averages

CI durations typically have a skewed distribution: most runs are fast, while some runs are very slow due to queueing, cache misses, runner shortages, or dependency timeouts. Averages can hide both the typical developer experience and the slowest cases.

Statistics to track:

- P50: half of the runs complete within this time or less.
- P75: 75% of runs do not exceed this value.
- P90: 90% of runs do not exceed this value.
- P95: 95% of runs do not exceed this value.
- Maximum: useful for incident investigation, but sensitive to outliers.
- Count/sample size: number of runs used to compute the statistics.

For example, a dashboard might show P50 at 8 minutes while P95 is 31 minutes. That indicates day-to-day experience looks acceptable, yet a subset of runs still waits much longer. Analyze the P90/P95 tail to find bottlenecks rather than optimizing only the median case.

Always display the time window, sample count, and filters. Percentiles computed from only a few runs are not representative enough for a long-term SLO.

## 11. Measuring by Suite, Branch, and Change Type

A single aggregate metric can hide large differences across groups:

- Unit tests may run fast and frequently.
- Integration tests need databases or services provisioned.
- UI/E2E tests require a browser grid and often incur high setup time.
- Full regressions have broad scope and typically run on a schedule.
- Release qualification has more gates and artifacts than pull request checks.

Segment by suite, test layer, repository, branch, trigger type, runner pool, and change type. Be careful when comparing two branches that have different test selections or job counts.

You can add a time-to-first-failure metric: time from commit to when the first test detecting a failure is published. This metric is useful for evaluating fail-fast behavior, but it does not replace commit-to-final-result and should not encourage skipping important tests just to fail earlier.

## 12. Measuring Test Execution Time Separately

Test execution time helps identify slow tests and unbalanced suites. Record:

- Suite start/end.
- Shard start/end.
- Test case start/end.
- Attempt start/end.
- Retry count and retry reason.
- Worker/runner ID.
- Resource metrics if available: CPU, memory, I/O, or browser startup.

When tests run in parallel, total suite duration does not equal the sum of all test durations. For example, 10 tests taking 1 minute each across 5 workers may finish in nearly 2 minutes plus overhead, while total test CPU time is 10 minutes. Reports should distinguish wall-clock duration from accumulated execution time.

## 13. Queue Wait and Runner Capacity

Queue wait is the time a job is ready but no suitable runner is available. High queue wait commonly occurs when:

- Many pull requests and nightly jobs run at the same time.
- The runner pool lacks CPU/memory or worker count.
- Jobs require special labels, architectures, or browsers.
- Runners boot from a cold state or need to scale up.
- Long jobs occupy runners and reduce capacity for short jobs.
- CI platform quotas or concurrency limits are reached.

Analyze queues by runner pool, label, hour of day, job type, and concurrency. If queueing is the bottleneck, adding workers can help, but you must consider cost, quota limits, and actual utilization.

Mitigations:

- Separate pools for short and long jobs if operationally justified.
- Scale runners based on load and job demand.
- Use warm runners or pre-prepared images when appropriate.
- Cap concurrency for jobs that do not require fast feedback.
- Prioritize required PR checks under a transparent policy.
- Avoid unnecessary duplicate pipeline runs when safe cancellation of superseded runs is available.

Do not increase concurrency without limit. Too many concurrent jobs can overload shared dependencies, test databases, and services, increasing total duration or producing flaky results.

## 14. Setup, Dependencies, and Caching

Setup time includes checkout, downloading dependencies, building the test harness, pulling container images, installing browsers, and starting services. To reduce setup time:

- Use dependency caches keyed on lockfiles/toolchains.
- Use container images that already include stable runtimes and tools.
- Avoid reinstalling unchanged dependencies on every job.
- Download independent components in parallel if it does not cause resource contention.
- Use shallow checkout when full Git history is unnecessary.
- Start test services based on suite needs rather than on every job.
- Track cache hit/miss rates and restore/save durations.
- Periodically verify cache invalidation and key correctness.

Caching is strictly a performance optimization. Do not use caches to mask dependency resolution errors or skip verification steps. Cache keys must reflect lockfiles, runtimes, and configurations that affect artifacts. If an old cache is incompatible, the pipeline must fall back safely.

## 15. Analyzing Report and Artifact Time

Tests may finish while developers still have not received results because artifact uploads or report aggregation are slow. Track separately:

- Time to generate raw reports.
- Time to upload logs, screenshots, traces, and videos.
- Time to parse/merge reports from shards.
- Time spent retrying or waiting on child jobs.
- Time to update status checks.
- Time until reports appear in the UI or consuming systems.

A pipeline should not wait for large videos to finish uploading before publishing pass/fail if those artifacts are not a gate condition. Status can be published first while artifact uploads continue, provided the report marks artifacts as still finalizing and retention policies are met. For failures requiring evidence, ensure minimal artifacts are saved before concluding investigation.

## 16. Reruns, Retries, Cancellations, and Incomplete Runs

Different terminal states must be handled consistently:

| Status | Reference calculation |
| --- | --- |
| Completed | Calculate commit-to-result up to when the final result is published |
| Completed with failures | Still count; a failure is a valid, valuable result |
| Interrupted/timeout | Record separately as incomplete; measure time until closed and track time to replacement result if any |
| Cancelled by newer commit | Record cancellation reason; do not count as final successful feedback |
| Infrastructure failure | Classify separately; still reflects developer wait experience |
| Rerun | Link to parent run; report rerun duration and total time from commit to final result |
| In-run retry | Keep attempt history; do not create multiple independent commit-to-result entries for the same aggregated outcome |

If a run is cancelled because a newer commit superseded it, the new run is the one to track for the current head SHA. However, the elapsed time and cancellation reason of the old run remain useful for assessing CI load. Do not exclude all slow or failed runs from dashboards, as that artificially inflates metrics.

## 17. Setting SLIs and SLOs for Feedback Time

An SLI is a measurement of service behavior; an SLO is an internal target for that indicator. Targets should fit the suite type and user needs.

Illustrative examples:

| SLI | Example SLO | Scope |
| --- | --- | --- |
| PR unit feedback P90 | Under 8 minutes | Required unit checks |
| PR required checks P90 | Under 20 minutes | All required gates |
| Queue wait P90 | Under 3 minutes | PR runner pool |
| Report publication P90 | Under 2 minutes after test completion | Report service |

These are example numbers, not universal standards. Teams should measure a baseline over a period, choose achievable targets, and weigh test quality. An SLO should not push teams to drop high-risk protective tests or shorten timeouts to the point of creating false failures.

You can track the percentage of runs meeting the target:

~~~text
SLO attainment =
    Number of eligible runs within target
    / Number of eligible runs
    * 100
~~~

Clearly define eligible runs, handling of canceled/incomplete runs, and the time window. Report both SLO attainment and P90/P95 so outliers are not hidden.

## 18. Dashboards and Alerting

An operational dashboard should quickly answer:

- What are commit-to-first-feedback and commit-to-final-result right now?
- How are P50/P90/P95 changing week over week?
- Which stage consumes the largest share of time?
- Which runner pools have high queue wait?
- Which suites are increasing in duration rapidly?
- Is the cache hit rate dropping?
- Is report publication slowing down?
- What are the rates of incomplete, canceled, timeout, and infrastructure-failure runs?
- Is the SLO being breached persistently?

Alerts should tie to actionable changes, such as queue P90 exceeding a threshold across consecutive windows, a spike in report publication latency, or a suite's duration increasing significantly after a revision. Avoid alerting on every single slow run without clear operational impact.

Whenever a dashboard displays a metric, always state the unit, time window, percentile, sample count, filters, and included run statuses.

## 19. Bottleneck Analysis and Choosing Mitigations

Do not optimize by guesswork. Start with the stage accounting for the largest share or highest variance.

| Bottleneck | Symptoms | Possible mitigations to try |
| --- | --- | --- |
| Event/dispatch | Commit accepted but run creation is slow | Reduce synchronous orchestration steps, check webhooks/retries |
| Queue | Jobs queued long, insufficient idle runners | Scale/pool runners, tune concurrency |
| Checkout/dependency | Large downloads or cache misses | Lockfile-based cache, internal mirrors, standard images |
| Environment setup | Containers/services take long to boot | Prebuilt images, optimized health checks, safe reuse |
| Test execution | Slow suite or shard | Profile tests, parallelize, reduce repeated setup, optimize low-value tests |
| Test data | Seeding/cleanup takes long | Small deterministic datasets, suite-scoped fixtures, dedicated namespaces |
| Artifact/report | Slow upload or report merging | Appropriate compression, decouple status from large artifacts, optimize aggregator |
| Retry/flaky | Runs prolonged by retries | Fix root causes of flakiness, dependencies, and isolation |

Every optimization change should have a hypothesis, before/after metrics, and quality verification. For example, increasing parallelism can reduce wall-clock duration while causing tests to contend over a shared database or account. Track duration, flaky rate, and resource saturation together.

## 20. Do Not Sacrifice Reliability for Speed

A fast pipeline that skips important tests or publishes inaccurate results increases downstream defect-fixing costs.

Avoid:

- Dropping important tests just to reduce duration.
- Weakening assertions or deleting slow tests without risk assessment.
- Increasing retries to mask flaky tests.
- Lowering timeouts below what the system can reliably meet.
- Using uncontrolled caches that cause tests to run against stale dependencies.
- Allowing partial results to be interpreted as PASS.
- Skipping uploads of artifacts needed to investigate defects.
- Comparing two pipelines with different test selections without noting it.

You can separate a fast feedback suite from a full regression suite. The fast suite should focus on tests likely to catch regressions early within an appropriate scope; full regression continues running per defined gates or schedules. Make explicit that the fast suite does not replace all required testing.

## 21. Measurement Rollout Process

A team can roll out measurement in the following steps:

1. Define the goal: first feedback, final result, or both.
2. Finalize start and end events along with rules for canceled/incomplete runs.
3. Standardize run ID, commit SHA, job ID, suite ID, and attempt ID.
4. Instrument timestamps at key stages.
5. Collect queue, setup, execution, artifact, and publication durations.
6. Store data in a metrics store with controlled labels.
7. Build dashboards for P50/P90/P95, sample counts, and stage breakdowns.
8. Measure a baseline over enough working cycles.
9. Identify the largest bottleneck and set SLOs.
10. Test one measurable optimization.
11. Compare before/after on the same pipeline type and test scope.
12. Monitor regressions, flaky rate, and coverage after optimization.

You do not need to instrument every function from the start. Begin with stages that heavily impact end-to-end duration, then increase granularity when data shows deeper investigation is needed.

## 22. Example Metric Event Structure

An event can be stored as JSON:

~~~json
{
  "event": "test_result_published",
  "event_timestamp": "2026-12-11T09:18:00Z",
  "run_id": "run-0042",
  "commit_sha": "a1b2c3d4",
  "pull_request_id": "pr-218",
  "suite": "required-regression",
  "attempt": 1,
  "run_status": "COMPLETED_WITH_FAILURES",
  "started_at": "2026-12-11T09:00:00Z",
  "result_published_at": "2026-12-11T09:18:00Z",
  "durations_seconds": {
    "queue": 180,
    "checkout_and_dependencies": 180,
    "environment_setup": 120,
    "test_execution": 420,
    "artifact_and_publication": 120,
    "commit_to_result": 1080
  }
}
~~~

This example only illustrates the schema. Actual events should be generated from pipeline timestamps, not entered manually. High-cardinality labels like commit SHA and run ID suit log/event stores or traces; do not put all of them as time-series metric labels if the metrics backend does not support high cardinality.

## 23. Common Pitfalls

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Measuring only test execution time | Ignores queue, setup, and reporting | Measure from CI commit acceptance to status publication |
| Using commit author date | Incorrect times due to rebases or differing clocks | Use event received/accepted timestamp |
| Using averages alone | Hides very slow runs | Track P50/P90/P95 and sample count |
| Mixing nightly with PR checks | Metrics do not reflect the same experience | Segment by trigger and suite |
| Summing parallel job durations | Miscomputes end-to-end duration | Use actual pipeline milestones; track stage durations separately |
| Excluding timed-out/canceled runs | Artificially flattering metrics | Classify and report incomplete/cancelled separately |
| Attributing old reports to new commits | Wrong conclusions about the revision | Correlate via head SHA and run ID |
| Optimizing only slow tests | Misses queue or setup bottlenecks | Analyze stage breakdown |
| Increasing parallelism unchecked | Causes contention and flaky tests | Monitor resources and isolation |
| Dropping artifacts to publish faster | Hard to investigate failures | Decouple status publication from controlled artifact completion |

## 24. Checklist for Measuring Commit-to-Result Feedback Time

- [ ] Clearly define the commit accepted timestamp.
- [ ] Define first actionable result and final result.
- [ ] Every run carries run ID, commit SHA, suite ID, and attempt ID.
- [ ] Record timestamps for queue, checkout, setup, execution, and publication.
- [ ] Timestamps use UTC and handle clock skew across runners.
- [ ] Distinguish wall-clock duration from accumulated execution time.
- [ ] Do not sum parallel job durations as sequential stages.
- [ ] Report P50/P90/P95, sample count, and data window.
- [ ] Segment PR, nightly, release, and each test layer.
- [ ] Record completed, failed, incomplete, canceled, and infrastructure failures separately.
- [ ] Reruns are linked to their parent run and the right commit.
- [ ] Dashboards show queue/setup/execution/report bottlenecks.
- [ ] SLOs specify clear population, target, and exclusion rules.
- [ ] Duration optimizations are evaluated alongside flaky rate, coverage, and defect detection.
- [ ] Manifests and reports enable tracing back to the tested revision.

Measuring test suite feedback time from commit to result means measuring the full feedback wait experience, from the moment CI accepts a change until the results can be acted upon. By defining clear timing milestones, linking runs to the exact commit, separating queue/setup/execution/publication, tracking percentiles, and analyzing stage-by-stage bottlenecks, teams can shorten the development loop in a controlled way. Speed must go hand in hand with reliability: test scope, artifacts, incomplete states, and retry history must be preserved sufficiently so fast results remain meaningful and traceable.

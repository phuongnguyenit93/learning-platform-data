# Detecting Flaky Tests and Tests That Slow Down Pipelines

A pipeline that fails and then passes on rerun erodes a team's trust in testing. A test suite that always passes yet stretches feedback time also slows development. These two problems are related, but must be measured and addressed differently.

In Datadog, a flaky test is a test that exhibits both pass and fail outcomes across multiple runs on the same commit. This indicates unstable test results without automatically determining whether the fault lies in the test, application, or environment. [Working with Flaky Tests](https://docs.datadoghq.com/tests/flaky_tests/).

This lesson shows how to use test and pipeline data to find unstable tests, identify slow tests with real impact, and verify fixes. All metric tables and test names are hypothetical examples for learning purposes.

## 1. Distinguish Three Problem Types Before Investigating

| Issue | Symptom | Question to Answer |
| --- | --- | --- |
| Deterministic failure | Under same conditions, test repeatedly fails | Is there a regression or wrong expectation? |
| Flaky test | Same commit produces both pass and fail | Which condition causes results to change? |
| Slow test | High duration or increase relative to baseline | Which part takes time and does it slow the pipeline? |

A test can be both slow and flaky. For instance, a test waiting on an asynchronous task might sometimes finish in two seconds and other times time out after thirty seconds. Retries make it usually end in a pass, yet the pipeline still wastes substantial time.

Conversely, a test that consistently takes two minutes may be verifying a critical user journey. Slow is not automatically wrong; evaluate against the purpose and time budget of the CI workflow.

Start with a scoped problem statement:

> The order completion verification test has both passes and failures on the same commit in the selected Linux/JDK configuration. Failures mostly time out waiting for an event. We need to find the condition causing instability and measure the extra time added by retries.

This statement is testable. "The test suite is unreliable" is too broad to choose next steps.

## 2. Confirm Test-Level Data Exists

Pipeline Visibility tells how a workflow or job progressed. To identify specific test cases, you need test data suited to the language, framework, and environment.

For Java, Datadog documents compatibility and setup by framework/build system. Auto-instrumentation on a CI executor does not automatically apply to tests running inside a separate container. [Java Tests](https://docs.datadoghq.com/tests/setup/java/).

Before reading the flaky tests list, confirm:

- Test service and repository are right.
- Test runs exist for the commit under investigation.
- Suite and test names match the source.
- Status and duration exist at the needed level of detail.
- Branch, commit, and configuration metadata suffice for comparison.
- Know whether retries come from the framework, Datadog tools, or job reruns.

If you only see the `integration-tests` job failing without test cases, there is not enough data to state which test is flaky. You can start from test reports or job logs, while noting this limitation.

Do not enable full verbose logs or raise sampling across all sources just because one test is missing. First verify which test process is instrumented, where it runs, and whether data arrives at the right organization/site.

## 3. Keep Test Identity Consistent

Two runs sharing a short name are not guaranteed to be the same test. A parameterized test can run across multiple datasets or configurations.

An investigation identifier should include:

```text
Repository
Test service
Module
Suite
Full test name
Relevant parameters/configuration
Commit
Branch
Runtime and platform to compare
```

Example:

```text
Repository: checkout-service
Suite: OrderCompletionTest
Test: completes_order_after_inventory_event
Configuration: Linux / selected JDK / test database
Parameter: specified payment method
Commit: specific SHA
```

The names and configurations above are assumed by the lesson. In real data, use attributes that exist and carry meaning.

Do not merge a test passing on Linux with the test failing on another operating system and overlook the environment dimension. That observation may point to a platform-dependent issue. It remains important, but must be described accurately.

Likewise, if the same test name runs with input data changing each time, record an appropriate seed or dataset identifier to know whether runs are truly comparable.

## 4. Find Test Runs in Datadog

Open Software Delivery → Test Optimization → Test Runs. The explorer supports Session, Module, Suite, and Test levels, along with facets such as status, duration, test service, and test full name. [Test Optimization Explorer](https://docs.datadoghq.com/tests/explorer/).

A practical sequence:

1. Select a time window containing the runs to investigate.
2. Filter to the exact repository and test service.
3. Choose the Test level when searching for test cases.
4. Narrow down by verified commit or branch.
5. View both passes and failures of the same test.
6. Open representative runs and follow links back to the CI source.

Do not inspect only the latest failure. Flakiness lies in the relationship between outcomes. You need to know under what conditions the passing run occurred and what differed between the two runs.

Also do not use full historical data across all branches to conclude a new commit caused flakiness. Separate "already known unstable beforehand" from "first detected within the current scope".

## 5. From Flaky Signal to Investigation Profile

Datadog distinguishes Flaky, New Flaky, and Known Flaky tags. The flaky list includes information such as first/last flaked, commits flaked, failure rate, and duration to aid prioritization. [Flaky Test Tags and Prioritization Info](https://docs.datadoghq.com/tests/flaky_tests/).

A tag is a starting point for investigation, not an explanation of the root cause. Specifically:

- "New" means newly detected within available scope and history.
- "Known flaky" does not prove every subsequent failure is harmless.
- A previously flaky test can still catch a real regression.
- Not having a flaky tag does not prove a test is stable if enough runs have not occurred.

Create a brief profile:

```text
Test:
Commit and scope:
Passing runs:
Failing runs:
Retries or reruns:
Error type:
Timing:
Known environment differences:
Hypothesis:
Next verification step:
```

If data lacks an important dimension, record "unconfirmed". Do not fill in a generic configuration from memory and treat all runs as sharing that configuration.

## 6. Read Attempt Sequences Instead of Final Results Alone

Suppose there are 100 logical runs of a test on the same commit and selected configuration:

| Outcome | Count |
| --- | ---: |
| Passed on first attempt | 82 |
| Failed on first attempt | 18 |
| Out of 18 failures: retried once and passed | 15 |
| Out of 18 failures: retried once and still failed | 3 |

This is an illustrative dataset. Every initial failure is retried exactly once.

There are multiple ways to count, answering different questions:

```text
First-attempt failure rate = 18 / 100 = 18%

Final failure rate after retry = 3 / 100 = 3%

Total attempts = 100 + 18 = 118

Failed attempts = 18 + 3 = 21
Attempt failure rate = 21 / 118 ≈ 17.8%
```

If you only report 3%, the team may overlook the 15 runs that required extra execution to turn green. If you report 17.8% without stating the denominator is attempts, readers might think nearly 18% of pipelines ultimately failed.

With 15 fail→pass sequences, there is evidence outcomes vary within the chosen scope. Three fail→fail sequences are not enough to prove the test always fails; they simply did not pass in those attempts.

A dashboard should distinguish at least:

| Metric | Purpose |
| --- | --- |
| First-attempt failure rate | Stability of the initial run |
| Final failure rate | Outcome after retry policy |
| Retry count | Additional work performed |
| Retry time | Generated cost and latency |
| Tests/commits with both pass and fail | Evidence of instability |

Metric names here are analytical conventions of this lesson. Check actual data and metrics before building dashboards.

## 7. Same Commit Does Not Mean Identical Conditions

A commit fixes the code in the repository, yet test execution still depends on many factors:

| Factor | Examples to Check |
| --- | --- |
| Dependencies | Versions or external services changed |
| Data | Shared fixtures, leftover state from prior runs |
| Ordering | Earlier test mutated state |
| Parallelism | Multiple tests competing for resources |
| Timing | Time zones, midnight boundaries, timeouts |
| Randomness | Seeds or randomized inputs |
| Runner | CPU, memory, I/O, machine type |
| Network | Latency, connection errors, service rate limits |
| Cache | Warm vs. cold state |
| Configuration | Flags, environment variables, locales |

Thus, detecting flakiness means finding unstable outcomes; finding the root cause requires cross-checking those conditions.

Do not blame everything on "bad test code". A race condition in the application can be a real bug exposed by the test. An unstable shared dependency can also affect many tests at once.

A useful classification:

```text
Test or assertion is incorrect.
Application has non-deterministic behavior.
Environment or dependency is unstable.
Configuration/metadata caused two different groups to merge.
Insufficient evidence to classify.
```

Classification helps select an owner, and can be updated as evidence evolves.

## 8. Place a Pass and a Fail Side by Side

Pick a pair sharing the same important test/commit/configuration. Compare:

| Data | Passing Run | Failing Run | Question |
| --- | --- | --- | --- |
| Assertion | Expectation met | Which expectation failed? | Wrong data or result not ready yet? |
| Duration | Per source | Per source | Did the failure hit a timeout? |
| Logs | Completion milestone | Last error milestone | Are intermediate events missing? |
| Dependencies | Normal response | Slow/errors if any | Same external cause outside the test? |
| Runner | Type and load | Type and load | Resource differences? |
| Ordering/parallelism | Per run | Per run | Shared state? |
| Data/seed | Per record | Per record | Can the case be reproduced? |
| Retries | Yes/no | Yes/no | Does each attempt clean up state? |

One sample log or trace represents only that specific run. Once you form a hypothesis, check whether it repeats across multiple failures and is appropriately absent in passing runs.

If the test calls an instrumented service, traces can separate processing time from dependency wait time. Without traces, use timestamped logs or collected framework info. Do not invent an execution path solely from the test name.

## 9. Scenario: Fixed-Delay Waiting for Asynchronous Work

Suppose a test submits an order creation request and waits 500 ms before checking status:

```text
Create isolated test data.
Submit async task.
Sleep 500 ms.
Assert task completed.
```

Under light load, processing takes 200 ms. When the runner or dependency is busy, processing takes 800 ms. The test fails even though the eventual outcome may be right.

Changing the sleep to five seconds may reduce failures, yet increases duration on every run and still fails to verify completion conditions cleanly.

A generally better design:

```text
Create isolated test data.
Submit task and retain required identifier.

Until deadline expires:
    Read status relevant to that exact task.
    If expected completion state is reached:
        Exit wait loop.
    If terminal error state is reached:
        Fail with cause and status.
    Wait using an appropriate polling interval.

If deadline expires:
    Fail with last observed status and required evidence.
```

This is conceptual pseudocode, not an API of Datadog or a specific test framework.

The deadline must still reflect the requirement under test. If a product requirement is completing under one second, raising the deadline to one minute just so the test passes can erase the ability to catch performance bugs.

If you need to test correctness and performance as two distinct goals, design separate criteria for each. Do not quietly relax an assertion protecting user requirements.

## 10. Scenario: Shared State and Test Ordering

Two tests share one test account or one database record:

```text
Test A: mutates account configuration.
Test B: assumes account still has initial configuration.
```

Running B alone passes; running after A fails. Retrying B might pass if the environment was reset or order changed.

Investigation steps:

1. Confirm at what level data is created and cleaned up.
2. Run in the same environment with recorded order.
3. Compare single-test runs and full-suite runs.
4. Check parallelism levels and data namespacing.
5. Look for operations incomplete before teardown.
6. Check for resource leaks or improperly handled transactions.

The fix depends on the system and may include isolated fixtures, deterministic state resets, or per-test resource partitioning. Do not default to running the entire suite sequentially as the final fix: it may reduce symptoms while severely slowing the pipeline.

If serialization is a necessary temporary measure, document scope, owner, and time cost so there is a plan to fix the root cause.

## 11. Find Slow Tests Using Multiple Measures

The test with the highest duration is not necessarily the highest priority.

| Measure | Question |
| --- | --- |
| Median duration | How long does a typical run take? |
| Tail duration | Do slow runs far exceed normal? |
| Total test time | How much cumulative work does the test consume? |
| Run frequency | How many pipelines does the test appear in? |
| Retry time | How much extra work does instability create? |
| Setup/teardown time | Where is time spent outside the test body? |
| Critical path | Does the test/job extend pipeline completion time? |
| Resource volume | What machine time and concurrency price is paid? |

A 40-second test running 1,000 times can consume more total compute than a 5-minute test running a few times. Yet the 5-minute test might block every critical PR. Distinguish reducing machine cost from reducing feedback time.

In the Explorer, use duration and suitable aggregate views to find candidates, then open test runs and source pipelines. Do not compute total pipeline time by summing all test durations when they run in parallel.

## 12. Build a Baseline Under Comparable Conditions

A baseline should hold constant factors that alter duration:

```text
Test identity and parameters.
Runtime/OS.
Runner type.
Worker count and parallelism level.
Dependency configuration.
Cache state if significant.
Pipeline type: PR, nightly, or release.
Counting unit: initial attempt or including retries.
```

Hypothetical example:

| Group | Median | p95 | Run Count | Interpretation |
| --- | ---: | ---: | ---: | --- |
| Baseline same config | 1.8 s | 3.0 s | 500 | Reference sample |
| After change, same config | 4.5 s | 11.0 s | 480 | Sign of regression |
| Nightly different data | 9.0 s | 18.0 s | 30 | Do not compare directly with PR |

Percentiles must be computed from the distribution source of the group under review. Do not average p95 values across multiple groups and call that the overall p95.

If a period has only a few test runs, note the sample size. If both runner type and test code changed before/after, do not attribute the entire difference to the commit without separating factors.

## 13. Place Slow Tests on the Pipeline Critical Path

The critical path is the longest chain of jobs determining pipeline execution time. Datadog supports `@ci.on_critical_path` and `@ci.critical_path.exclusive_time` facets at the `ci_level:job` level for supported data. [Identify CI Jobs on the Critical Path](https://docs.datadoghq.com/continuous_integration/guides/identify_highest_impact_jobs_with_critical_path/).

Hypothetical pipeline example, omitting queue time and overhead for simplicity:

```mermaid
flowchart LR
    B[Build: 2 min] --> U[Unit tests: 6 min]
    B --> I[Integration tests: 10 min]
    B --> L[Lint: 3 min]
    U --> P[Package: 1 min]
    I --> P
    L --> P
```

Three branches after Build run in parallel. Package requires all three to finish.

```text
Pipeline duration
= 2 + max(6, 10, 3) + 1
= 13 min
```

If Unit tests drop from six to three minutes, pipeline duration in the model remains 13 minutes because Integration tests still take ten minutes.

If Integration tests drop from ten to seven minutes:

```text
2 + max(6, 7, 3) + 1 = 10 min
```

This is a three-minute improvement in the model. Total machine time may change differently.

Once one branch is shortened, another branch can become the critical path. Therefore, priorities must be updated after each change instead of endlessly optimizing the initial job.

Datadog also defines exclusive time to show the portion of a job's time on the critical path not overlapped by parallel jobs. A job's duration does not mean all of it translates directly into pipeline time reduction. [Critical Path and Exclusive Time](https://docs.datadoghq.com/continuous_integration/guides/identify_highest_impact_jobs_with_critical_path/).

## 14. Trace from a Slow Job to Tests and Setup

Suppose Integration tests on the critical path takes ten minutes. Break it down:

| Part | Example Question |
| --- | --- |
| Runner/container prep | Is image pull or startup slow? |
| Dependency setup | When are the test database or broker ready? |
| Test discovery | How long does the framework take to discover tests? |
| Fixtures | Is data recreated per test or per suite? |
| Test body | Which tests are genuinely long? |
| Async waits | What condition is being waited on? |
| Retries | How many extra times did tests run? |
| Teardown/report | Does resource cleanup or report upload lengthen the job? |

If total test durations explain only a small fraction of the job, do not keep editing assertions as if they were the whole issue.

Example:

```text
Job takes 10 minutes.
Tests run in about 4 minutes wall-clock.
Dependency setup takes 4 minutes.
Reporting and teardown take 2 minutes.
```

In this case, cutting one test from 10 to 5 seconds may not produce meaningful improvement. Priority might be setup or fixture usage, while still verifying they are necessary and safe to modify.

If using shards, inspect the slowest shard and test distribution across shards. One long test can leave one shard as a trailing tail while other runners sit idle.

Do not increase shard count based solely on total duration. Account for startup overhead, dependency contention, queue time, and concurrency cost.

## 15. Prioritize by Impact Rather Than Tags Alone

A hypothetical candidate list:

| Test or Group | Symptom | Notable Impact | Priority Direction |
| --- | --- | --- | --- |
| Order completion | Fail→pass and timeouts | Retries slow job on critical path | Investigate both stability and speed early |
| Report export | Long but stable | Resource heavy, runs infrequently | Evaluate cost goal |
| Price rounding | Infrequent failures | Protects critical correctness | Do not deprioritize just because it runs fast |
| Image snapshot | Many OS-specific errors | Noise when mixing environments | Separate configurations and check expectations |
| Fixture initialization | Long setup for many tests | Affects entire suite | Look for deduplication while keeping isolation |

Dimensions to weigh:

- Frequency of first-attempt failure.
- Number of pipelines or developers affected.
- Retry time and feedback time.
- Importance of the behavior under test.
- Recency of the issue.
- Reproducibility and ease of fixing.
- Clear ownership.
- Current data limitations.

Do not treat a scoring formula as absolute truth. You can use an explained priority order: "This test affects many PRs, sits in a release-blocking job, and has clear timeout evidence, so handle it first."

A test with low flaky frequency that guards payments or authorization still deserves evaluation based on functional impact.

## 16. Calculate Extra Work Caused by Retries

In the 100-logical-runs example, there are 18 additional attempts. If each attempt takes three seconds, excluding setup and teardown:

```text
Original work = 100 × 3 = 300 seconds
Retry work = 18 × 3 = 54 seconds
Total work = 354 seconds
```

The increase is 18% in test execution time under this simplified assumption.

In reality, failures can hit timeouts longer than passes; job-level retries can rerun many tests that already passed. Thus, actual cost can differ substantially.

Distinguish:

| Where Retry Happens | What Can Rerun |
| --- | --- |
| Test framework | Tests or structures governed by framework |
| Test optimization tool | Test cases per supported capabilities |
| CI job rerun | Steps and tests belonging to that job |
| Pipeline rerun | Multiple jobs and associated setup |
| Manual command | Depends on operator action |

If multiple retry layers are enabled simultaneously, total work can grow in hard-to-see ways. Document each layer's configuration before analyzing "test execution counts".

A higher final pass metric after adding retries does not prove test quality improved. Cross-check first-attempt failures, attempt counts, timing, and tested behavior.

## 17. Use Early Flake Detection for Early Discovery

Early Flake Detection reruns new tests to catch instability before they enter the default branch. The feature requires Test Optimization and language/library-compatible setup; it can be configured at the organization, repository, or test service level as supported. [Early Flake Detection](https://docs.datadoghq.com/tests/flaky_tests/early_flake_detection/).

When using it, verify:

- What counts as a "new test" under actual identification rules.
- Whether test names and parameters are stable.
- Framework support level.
- Which attempts are generated by the detection mechanism.
- Impact on job duration.
- How to handle tests detected as unstable.

Renaming a test can affect history linking. When refactoring names or parameterization, keep notes on identity changes so investigators understand why a new group appeared.

If a test shows no errors during early detection runs, do not infer the test is absolutely stable. Some issues only emerge under load, specific ordering, or rare dependencies.

Early detection improves chances of finding issues; fixing still requires evidence of the mechanism and post-fix verification.

## 18. Use Auto Test Retries as a Targeted Measure

Datadog Auto Test Retries reruns failing tests up to a limit or until passing, reducing build failures caused by flaky tests. Setup and configuration depend on language, version, and framework. [Auto Test Retries](https://docs.datadoghq.com/tests/flaky_tests/auto_test_retries/).

Before enabling or changing policy:

1. Select repository/test service scope.
2. Understand existing retries in the framework and CI.
3. Define attempt limits.
4. Track first-attempt failures separately.
5. Check whether tests have side effects needing isolation.
6. Identify who is responsible for fixing tests.
7. Measure added time and extra work.

Do not treat retries as a fix. If race conditions or shared data remain, tests can keep flapping and lose the ability to detect regressions.

If a test checks transactions with side effects, each attempt needs clean data context. Retrying without understanding state can yield hard-to-interpret results or make later attempts depend on earlier ones.

A team policy might state:

> Bounded retries reduce temporary disruption; every test identified as unstable still has an owner and a fix task. Dashboards keep first-attempt failures and final outcomes separate.

That is a team convention, not a default automatically enforced when turning on the feature.

## 19. Distinguish Quarantine, Disable, and Fixed

Datadog Flaky Management includes Active, Quarantined, Disabled, and Fixed states. Quarantined keeps the test running without failures breaking CI status; Disabled skips the test. State transitions have language library compatibility requirements. [Flaky Management](https://docs.datadoghq.com/tests/flaky_management/).

Three decisions carry different meanings:

| Decision | Purpose | What to Monitor |
| --- | --- | --- |
| Quarantine | Reduce unstable tests blocking pipelines | Test still runs; what value do failures and coverage still offer? |
| Disable | Temporarily or permanently skip executing the test | How is the coverage gap compensated? |
| Fixed | Record issue resolved per criteria | Is there before/after evidence and recurrence tracking? |

If the team decides to quarantine, record clearly:

```text
Test and configuration:
Evidence of instability:
Behavior protected:
Reason for reducing impact:
Owner:
Fix task:
Review date:
Criteria to restore CI-blocking role:
```

Quarantining should not make a test disappear from all reports. If nobody watches its failures anymore, this mechanism easily turns into silent test abandonment.

Disabling also produces no evidence of a fix. A test that does not run provides no fresh pass/fail observations. Do not use "no more failures after disabling" as a success criterion.

## 20. Fix Root Causes While Preserving Test Meaning

Common fix directions:

| Cause Evidence | Potentially Suitable Fix Direction |
| --- | --- |
| Fixed time wait | Wait for exact condition with meaningful deadline |
| Shared data | Isolated fixtures and deterministic resets |
| Un-guaranteed collection order | Assertions reflecting actual ordering contract or set equality |
| Time/timezone | Controlled clock and explicit expectations |
| Non-reproducible random input | Record seed and ensure test-valid data |
| Unstable external dependency | Choose right test layer and dependency strategy |
| Resource leak | Clean up resources and verify lifecycle |
| Real race condition in application | Fix synchronization or application state model |

This table is an analysis guide, not automatic fix rules. An order-sensitive assertion can be completely right if the product guarantees that order. Changing it to set comparison in that case would drop a required check.

Similarly, replacing a real dependency with a mock may fit a unit test yet defeat the value of an integration test whose goal is testing real communication.

Before editing, write down:

```text
Behavior the test must protect:
Condition causing test failure currently:
Which assumption is wrong:
Planned change:
What must still fail if the application has a regression:
```

The last line prevents "fixing" by deleting assertions, dropping the test, or raising timeouts indefinitely.

## 21. Reduce Time Without Masking Stability Issues

Optimization directions to verify:

- Reduce repeated setup while preserving isolation.
- Balance shards by actual workload rather than test count alone.
- Remove meaningless fixed sleeps.
- Create small test data that still covers boundary conditions.
- Verify targeted caching.
- Split test types so feedback fits workflow stages.
- Address confirmed dependency or runner bottlenecks.

Do not increase parallelism unboundedly. If multiple tests share a database, adding workers can increase lock contention, timeouts, and flakiness.

Do not save time by dropping important edge cases without an explicit coverage decision. The goal is faster feedback while maintaining appropriate bug-detection capability.

When switching to shared fixtures to save setup time, check for new order dependency risks. A speed optimization can introduce a new kind of flaky test that did not exist before.

Measure both axes after changes:

```text
Reliability:
first-attempt failures, failures by configuration, reproducibility.

Performance:
test duration, job wall-clock, critical path, and total work.
```

## 22. Verify Fixes with Before-and-After Evidence

A verification plan should retain:

1. Before and after commits.
2. Corresponding test identity/configuration.
3. Pass/fail pattern before the fix.
4. Reproduced mechanism or strongest evidence.
5. Run count after the fix and execution conditions.
6. Retry and quarantine status.
7. Duration and pipeline impact.
8. Confirmation that protected behavior remains meaningful.

Example:

```text
Before:
Test fails when task completion exceeds 500 ms.
Fail→pass observed on same commit.
Several attempts fail by checking before completion state.

Change:
Wait on exact condition with deadline per test requirement.
Isolate data per test.
Preserve assertion on final outcome.

After:
Record run count in selected configuration.
Record first-attempt failures, extra attempts, and duration.
Retest inside full suite at relevant parallelism level.
```

Do not run a test in isolation once and conclude an order dependency is fixed. If the cause appears when running with the suite, verify within that context.

Nor should you inspect only final pass while retries remain active. You need to know whether the first attempt still fails and gets rescued by retries.

## 23. Interpret "No More Failures" by Data Volume

No finite number of runs proves a test is absolutely never flaky. The goal is having evidence suited to the mechanism and risk level.

Mathematical illustration: assuming each run independently has a 5% failure probability, the probability of seeing zero failures across 30 runs is:

```text
(1 − 0.05)^30 ≈ 21.5%
```

This illustrates sample size limits, not an estimate of a real test's failure probability.

If 30 post-fix runs all pass, you can state:

> No failures observed across 30 runs in the stated configuration. Async wait hypothesis has been addressed and retested within the suite; continuing to monitor uncovered conditions.

This statement is stronger than an absolute promise because it tells what was checked.

The value of a fix also comes from understanding the mechanism and keeping assertions protecting the right behavior. Many lucky runs do not replace a verifiable root-cause explanation.

## 24. Track Trends to Maintain Confidence in CI

A team reporting set can include:

| Group | Suggested Metrics |
| --- | --- |
| Stability | First-attempt failures, tests with pass/fail on same commit |
| Final outcome | Final failures under retry policy |
| Extra work | Retries and retry duration |
| Performance | Median/tail duration, jobs on critical path |
| Governance | Tests with owners, states, and review timestamps |
| Remediation | Time from detection to verified fix |
| Coverage | Quarantined/disabled tests and affected behaviors |

Metrics are analytical suggestions; use actual fields and data for implementation.

Choose purposeful tags like repository, test service, configuration, or team. Do not put full error logs or customer data into tags just for search convenience.

If flaky counts drop because tests were disabled or data stopped arriving, that is not a verified reliability improvement. Inspect executed test counts, data freshness, and policy changes together.

If pipeline duration drops by removing retries while final failures rise, the team must weigh trade-offs based on real behavior, not just a duration chart.

## 25. Comprehensive Scenario: A Test That Is Both Flaky and Slows PRs

A team has a pipeline matching the diagram above. Integration tests takes ten minutes and sits on the critical path. Test `completes_order_after_inventory_event` has multiple fail→pass attempts.

Hypothetical investigation profile:

| Observation | Initial Interpretation |
| --- | --- |
| Failures often hit a short wait deadline | May be checking status too early |
| Isolated runs fail less than full suite runs | Check load and shared state |
| Retries keep final failures low | First-attempt errors remain unsolved |
| Fixtures share one account | Possible cross-test interference |
| Job blocks Package | Improvements here can reduce feedback time |

The team investigates further and confirms the test both used a fixed delay and shared data. The chosen change isolates data and waits for the exact condition with a meaningful deadline.

Post-fix measurements to collect:

- Did first-attempt failures decrease?
- Do ordering or parallelism failures still occur?
- Did extra attempts decrease?
- How did test and job durations change?
- Which job is on the new critical path?
- Does the assertion still catch incomplete tasks?

Do not mark "flakiness fixed" simply because the first pipeline after the change is green. Record actual results alongside the verified scope.

If the job drops to seven minutes, the model pipeline drops from 13 to ten minutes. If CI queue time still rises, developer feedback time may improve by less than three minutes; verify end-to-end timing outside the execution model.

## 26. Exercise on Available Data

You do not need to create a production outage or make tests random just to get a flaky tag. Use historical data or a permitted learning repository.

### Step 1: Choose Scope

Record repository, test service, commit/branch, and configuration to analyze. Confirm test-level data exists.

### Step 2: Pick Two Candidates

One suspected flaky test and one slow test or group. They may be the same target.

### Step 3: Build Attempt Sequences

List initial outcomes, retries, and final outcomes. Note counting units and retry sources.

### Step 4: Compare Pass/Fail Pairs

Pick the same commit and appropriate configuration. Cross-check assertions, durations, logs, dependencies, runners, and data.

### Step 5: Find Time Impact

Locate the job containing the test and dependency relationships. Identify the critical path if supported, or sketch a simple graph from the source pipeline.

### Step 6: Formulate Hypotheses and Distinguishing Steps

Examples: fixed delay, order dependency, resources, or real regression. For each hypothesis, note observations that strengthen or weaken it.

### Step 7: Propose Actions

Separate temporary mitigations like retries/quarantine from root-cause fixes. Document impact on coverage and timing.

### Step 8: Write a Verification Plan

Specify metrics to compare, configurations to keep constant, suite context, and criteria showing assertions stay valid. Even without editing code, the exercise deliverable can be a clear profile ready for the owner to continue.

Deliverables include the attempts table, pass/fail evidence pair, pipeline diagram, priority order, and verification plan.

## 27. Pitfalls to Avoid When Concluding

| Conclusion | Correction Needed |
| --- | --- |
| "Rerun passed so the error doesn't matter" | Instability needs a root mechanism; it could be a real app bug |
| "Known flaky means every failure can be ignored" | The test can still catch new regressions |
| "Same name means same test" | Check suite, parameters, and configuration |
| "Flaky means bad test code" | Also inspect app, dependencies, and environment |
| "Longest test must be fixed first" | Consider frequency, critical path, and optimization goal |
| "Sum of test durations equals pipeline time" | Account for parallelism, setup, queue, and dependencies |
| "Retries lowered failure rate so tests improved" | Keep first-attempt failures and extra work visible |
| "Quarantine means fixed" | It only changes CI-blocking role; owner and fix still required |
| "Disabled so no more errors" | An unexecuted test yields no fresh evidence |
| "Increasing sleep/timeout is enough" | Keep meaningful performance and completion criteria |
| "One isolated run is enough verification" | Test in the failure-inducing context like suite and parallelism |
| "No new flaky tags means CI is trustworthy" | Verify coverage and confirm data is still collected |

A sound process helps teams read test results accurately: knowing which failures are deterministic, which instabilities remain, and which time intervals actually block feedback. Datadog supplies data to locate and track issues; confirming root causes, preserving test meaning, and measuring post-fix impact turn that data into evidence-based decisions.

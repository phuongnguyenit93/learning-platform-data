# Analyzing Queue Time, Execution Time, and Pipeline Failures

A pipeline taking 30 minutes does not mean commands ran for 30 minutes. It may wait for a runner, wait on a dependency in the job graph, pause at an approval step, or rerun after a failure. Collapsing these intervals into one number makes it easy for teams to add capacity in the wrong place or optimize a job that does not affect feedback time.

This lesson belongs to the **CI/CD and Code Quality** chapter, guiding how to use Datadog CI Visibility data in the CI/CD Optimization experience to analyze timing and pipeline failures. Metrics, logs, pipeline traces, and runner context help connect aggregate figures to the root cause needing investigation. Repository names, jobs, numbers, and timestamps below are fabricated for the lab. This lesson does not edit workflows, run pipelines, send telemetry, or create real monitors.

## 1. Choose the Question Before Choosing a Duration Metric

The following questions require different measurements:

| Question | Quantity to Inspect |
|---|---|
| How long do developers wait for usable results? | Interval from chosen submit/trigger milestone to outcome |
| Why has a job not started yet? | Readiness, queue, schedule condition, or approval |
| Which command is running slowly? | Execution time and breakdown inside the job |
| How much did total runner work increase? | Time/resources across jobs and attempts |
| Why is the pipeline red? | Job causing failure, error, and dependency path |
| Did retries help or just mask an issue? | First outcome, final outcome, attempts, and extra cost |

Do not use the word "duration" while ignoring target, start/end milestones, and units. Pipeline, job, and command durations can cover different intervals.

Datadog documentation distinguishes execution time, queue time, and approval wait time; collection capabilities vary by CI provider. Cross-check the integration in use before assuming every component has data. [Duration Breakdown Documentation](https://docs.datadoghq.com/continuous_integration/#duration-breakdown)

In this lesson, **feedback time** is a measurement defined by the team from a starting milestone to a usable outcome. This is not a claim that every Datadog screen has a built-in field matching that exact definition.

## 2. Distinguish Types of Waiting

| Time Type | Lab Example | Investigation Question |
|---|---|---|
| Waiting on dependency | Test job ineligible because build has not finished | Is the dependency graph necessary? |
| Waiting for runner | Job is ready but no matching resource is available | Queue, labels, capacity, or concurrency limits? |
| Waiting for approval | Job/pipeline pauses where human approval is required | Process intent or unclear owner? |
| Job preparation | Pulling images, dependencies, environment init after source start | Which part of provider measurement does this belong to? |
| Task execution | Compiling, testing, packaging, or specific command | CPU, I/O, data, cache, or code behavior? |
| Wait between attempts | Failure ends, then retry starts later | How do retry decisions or mechanisms operate? |

Not every interval before commands run is queue time. A job whose dependencies are unmet is not necessarily sitting in a runner queue. An intentional approval window is also not proof of machine shortage.

UI labels should be read according to field documentation. For instance, Wait time in the explorer may refer to manual approval; do not assume it covers every wait type in a system diagram. [CI Explorer Time Facets Documentation](https://docs.datadoghq.com/continuous_integration/explorer/#default-ci-facets)

If you do not yet know which category an interval belongs to, record it as "unclassified" and look for evidence. Do not subtract command duration from total duration and call the remainder "runner shortage time".

## 3. Verify Data Before Explaining a Pipeline

An analysis requires the right execution, the right attempt, and the right dataset.

Lab scope template:

```text
Repository: checkout-lab
Pipeline: checkout-pr
Branch / trigger type: feature branch, PR pipeline
Execution / attempt: RUN-LAB-201, first attempt
Commit: COMMIT-LAB-X
Window: 2026-11-29 09:00–10:00 +07:00
Runner: pool linux-lab, configuration recorded in profile
Source: selected CI provider integration
```

This is a descriptive template, not an API schema or real values.

Inspect a known execution to check:

- Commit and trigger type match the question.
- Expected jobs are present.
- Start/end timestamps have sensible ordering and clear time zones.
- Queue/run/approval fields are supported by the provider and actually populated.
- Execution is an initial run, full retry, or partial retry.
- Logs and runner info are collected, accessible, and present.

Missing data is not zero. A job lacking a queue field does not prove it received a runner immediately. Seeing no logs does not prove the job produced no errors.

For custom pipelines via the public API, Datadog requires unique IDs per execution and a consistent parent/child model; reusing IDs can cause the UI to display data on the wrong execution. This guidance applies to the API path; provider integrations may differ. [Pipeline Data Model and Execution Types Documentation](https://docs.datadoghq.com/continuous_integration/guides/pipeline_data_model/)

Do not alter payloads or IDs just to make charts look clean in a reading exercise. First record signs of untrustworthy data and hand off to the collection owner to verify.

## 4. Go from Overview to a Specific Execution in Datadog

CI/CD Optimization unifies the pipeline and test experiences. For pipeline timing questions, start at pipeline executions; when needing to drill into test errors, bring in the corresponding test data. [CI/CD Optimization Documentation](https://docs.datadoghq.com/cicd/)

An investigation sequence:

1. Select repository, pipeline, branch, and time range.
2. Separate trigger types or runners if they behave differently.
3. Inspect trends and distributions before opening a sample execution.
4. Open a slow or failed execution, inspecting the flame graph/span list and attributes.
5. Switch from pipeline level to job/step/command level based on the question.
6. Open logs or provider source when data is linked.
7. Compare against an appropriate execution, recording evidence and limitations.

The Pipelines list is documented as showing statistics on the default branch within the selected range; therefore, do not assume aggregate numbers there represent all PR executions. Check the actual branch and scope of the view. [Search and Manage CI Pipelines Documentation](https://docs.datadoghq.com/continuous_integration/search/)

Lab query example in the explorer, when corresponding fields exist:

```text
ci_level:pipeline @ci.pipeline.name:"checkout-pr" @git.branch:main
```

To focus on failures:

```text
ci_level:pipeline @ci.pipeline.name:"checkout-pr" @git.branch:main @ci.status:error
```

The pipeline name is fabricated data. Illustrative queries should be tested against a known event; getting no results may be due to wrong name/field, scope, permissions, or time range.

Attribute syntax uses the `@` prefix; Boolean operators and attribute searches have case-sensitivity rules. Using the facet panel and reading the resulting query avoids guessing field names. [CI Visibility Search Syntax Documentation](https://docs.datadoghq.com/continuous_integration/explorer/search_syntax/)

Do not use a single query mixing pipeline and job levels to count "number of pipelines". Each level answers a different question.

## 5. Build an Execution Timeline Before Summing Durations

The following fabricated data assumes only the described intervals, with no retries:

| Milestone +07:00 | Timeline Event |
|---|---|
| 09:00 | Pipeline request submitted |
| 09:04 | Build starts after initial resource wait |
| 09:10 | Build ends; two test jobs have dependencies met |
| 09:10–09:18 | Test A runs for 8 minutes |
| 09:10–09:12 | Test B waits for matching runner |
| 09:12–09:17 | Test B runs for 5 minutes |
| 09:18–09:25 | Approval gate holds flow before package |
| 09:25–09:28 | Package runs for 3 minutes; final result available |

Under this model:

```text
Time from request to result = 28 min
Initial resource wait = 4 min
Build = 6 min
Two-branch test segment = max(8, 2 + 5) = 8 min
Approval = 7 min
Package = 3 min

4 + 6 + 8 + 7 + 3 = 28 min
```

Total job execution time is 6 + 8 + 5 + 3 = 22 job-minutes. This is not 22 sequential elapsed minutes because the two test jobs overlap.

B's queue is 2 minutes, yet it does not delay the package timestamp in the model: B still finishes before A. Optimizing B's queue may help other goals, but will not by itself bring the final outcome earlier.

The table is a calculation for a lab scenario with known milestones, not a rule that all Datadog duration fields always satisfy an identical sum. Cross-check semantics, overlap, and scope before writing formulas on real data.

## 6. Critical Path Shows What Determines Completion Time

The critical path is the longest dependency chain determining the execution duration in the model. Datadog can highlight this path and provides `@ci.on_critical_path` and `@ci.critical_path.exclusive_time` at the job level. [Identify CI Jobs on the Critical Path Documentation](https://docs.datadoghq.com/continuous_integration/guides/identify_highest_impact_jobs_with_critical_path/)

With the example above:

```mermaid
flowchart LR
    Q["Initial wait: 4 min"] --> B["Build: 6 min"]
    B --> A["Test A: 8 min"]
    B --> QB["Queue B: 2 min"]
    QB --> T["Test B: 5 min"]
    A --> W["Approval: 7 min"]
    T --> W
    W --> P["Package: 3 min"]
```

This diagram illustrates lab timing, not a native graph image exported from Datadog.

If A drops from 8 to 4 minutes, the test segment becomes max(4, 2 + 5) = 7 minutes. The pipeline only drops by 1 minute, from 28 to 27, because path B becomes the constraint.

If B's queue drops to zero while A stays at 8 minutes, the test segment stays 8 minutes. If approval time drops by 3 minutes under permitted conditions, the pipeline drops by 3 minutes in the model.

Read the critical path alongside operational constraints. An intentional approval must not be deleted just to shrink numbers; queues must also be viewed by runner class and coverage goals. After an improvement, the determining path may shift.

Do not read exclusive time as a guarantee that reducing a job by X always reduces the pipeline by X. Graphs, overlap, and competing branches bound the impact.

## 7. Look at Distributions and Comparable Executions

One execution reveals mechanics; an appropriately comparable set reveals whether the issue recurs and warrants priority.

Fabricated baseline:

```text
Same pipeline, branch/trigger, and runner type.
Same attempt and status counting rules.
Comparison window clearly documented.
Inspect median alongside p90/p95 when sample size suffices.
Read sample count, missing data count, and excluded executions.
```

Do not sum p95 queue with p95 runtime and call it p95 completion time. Two percentiles may come from different executions. If a total distribution is needed, compute it across the per-execution totals matching your definition.

Also do not average duration across all executions while ignoring status. Early failures can drag down the mean even though developers need more runs to obtain a usable result.

A release pipeline with approvals is not directly comparable to a PR pipeline without approvals. Cold caches, large diffs, different matrices, or different runners can all alter timing structure.

Record policy changes within the period: fail-fast, canceling superseded runs, adding jobs, changing retries, or changing test scope. A cleaner duration curve after reducing the work performed does not prove the same checks were executed faster.

## 8. Investigate Queues by Readiness, Runners, and Concurrency Limits

A high queue interval is a symptom to explain, not a conclusion to "buy more runners".

Use a job with a confirmed queue and ask:

| Hypothesis | Evidence to Look For |
|---|---|
| Insufficient capacity for this runner class | Eligible jobs waiting concurrently, available runners, applied limits |
| Mismatched runner labels or conditions | Job requirements vs. actually eligible runner pool |
| Slow autoscaling spin-up | Provisioning, runner registration, readiness, and job start timestamps |
| Intentional concurrency limit | Lock/concurrency settings, jobs holding execution slots |
| Unmet dependency or approval | Readiness timestamp and execution graph |
| Provider or integration reports unexpected timestamps | Source timestamps, field definitions, and missing data |

This is an investigative hypothesis table, not a claim that Datadog automatically collects all columns for every provider.

If infrastructure metrics are linked for your integration, inspect runner CPU, memory, or health on the exact host and window. Without correlation, inspect other permitted sources; do not use a chart of all runners to draw conclusions about a specific pool.

An idle runner is not necessarily eligible for a job: different OS, architecture, labels, or permissions may prevent it from picking up work. Conversely, busy runners do not prove insufficient capacity if policy permits only one job per team at a time.

Queue spikes during peak hours should be compared against job arrival counts and service times. Still, avoid using averages across two different windows to deduce the exact number of runners to buy.

Remediation could be fixing labels, scheduling workloads, cutting redundant work, updating stale limits, or adding capacity. Choose based on evidence and organizational constraints; do not raise parallelism before knowing whether downstream dependencies can handle the load.

## 9. Split Execution Time into Preparation, Commands, and Teardown

A job named `tests` can perform many steps before the test runner starts.

Lab example:

| Sequential Part Within Job | Duration |
|---|---:|
| Fetch dependencies and prepare environment | 5 min |
| Start services supporting tests | 2 min |
| Run tests | 4 min |
| Collect and upload reports | 1 min |
| Total | 12 min |

If tests are optimized by 25%, test execution drops by 1 minute and the job becomes 11 minutes. Do not claim the job became 25% faster.

Datadog supports custom commands to measure specific command execution inside pipeline traces, helping separate them from job setup/teardown. This capability has provider-specific support and setup requirements. [Adding Custom Commands to Pipeline Traces Documentation](https://docs.datadoghq.com/continuous_integration/pipelines/custom_commands/)

Reference syntax:

```text
datadog-ci trace --name "<TASK_SEGMENT_NAME>" -- <COMMAND_TO_MEASURE>
```

This is an example for reading. The wrapper executes the inner command and can send data when configured; running it is not required to complete this lesson.

Analysis can proceed part by part:

- Slow preparation: check cache hit/miss, dependency or image size, versions, and download sources.
- Slow tests: inspect Test Optimization data if configured, configuration, and specific suites/tests.
- Slow upload: inspect artifact size, connectivity, and storage path rather than blaming tests.
- High resource commands: cross-check CPU/I/O/memory and workload against observed conditions.

Caching requires verifying exact contents and keys, not just hit rates. A cache serving stale data or hiding missing dependencies can speed up a job while undermining test correctness.

If a phase is not measured yet, note the gap and propose targeted measurement. Do not create excessive spans or dynamic tags that serve no question just to make traces look detailed.

## 10. Find the Determining Failure

A red pipeline often has multiple non-success jobs, yet not every row represents an independent cause.

Fabricated example:

```text
build: error — compilation incomplete
unit-tests: skipped — build dependency unmet
integration-tests: canceled — fail-fast policy in lab scenario
package: skipped — required inputs unavailable
```

Start from the build failure and matching logs. Do not report four independent errors or conclude that both unit and integration tests had assertion failures.

Questions to answer:

1. Which job actually ran and failed?
2. Which jobs were skipped, canceled, or blocked due to other conditions?
3. Which failure prevented the workflow from completing under configured rules?
4. Are there multiple independent failures needing parallel investigation?
5. Is the last error line the root cause or just a wrapper reporting a non-zero exit code?

"First job to finish" is not always the first root cause. Ingestion order and clocks can also differ from true order; inspect source logs, timestamps, and mechanisms.

Classify tasks by evidence:

| Lab Symptom | Initial Investigation Direction |
|---|---|
| Compile error repeating at same location | Code, dependencies, toolchain, or build configuration |
| Test assertion not met | Corresponding test, code, and test data/configuration |
| Failed to fetch image or dependency | Access, credentials, registry, network, and environment |
| Runner lost connection | Infrastructure, provider, or runner lifecycle |
| Script file not found | Working directory, artifacts, conditions, and scripts |
| Whole job timeout | Execution phase, internal waits, and configured limits |

This table guides investigation and does not assign ownership or root cause solely from one error string.

If a failure occurred on a deploy path or an operation with side effects, inspect system state and idempotency before suggesting a rerun. Do not treat a retry as a harmless read operation.

## 11. Use Logs Analysis to Group, Then Read Evidence

Datadog Logs Analysis uses relevant logs to generate messages and classify domain/subdomain. Documented domains include `code`, `platform`, and `unknown`; facets like `@error.message`, `@error.domain`, and `@error.subdomain` are used at the job level. [CI Jobs Failure Analysis Documentation](https://docs.datadoghq.com/continuous_integration/guides/use_ci_jobs_failure_analysis/)

Lab query to inspect groups of failing jobs when those fields exist in the source:

```text
ci_level:job @ci.pipeline.name:"checkout-pr" @ci.status:error
```

You can then group by error domain/subdomain in supported views. Do not take a guessed domain and fix every failure the same way.

Classification helps prioritize triage, but does not prove the full mechanism. A timeout can relate to network, load, deadline, or dependencies; a credentials error can be a missing secret, wrong scope, expiration, or wrong environment.

If the source provides provider-specific info, keep provider labels distinct from enriched labels. For instance, GitLab docs note `error.provider_message` and `error.provider_domain` for errors supplied by GitLab; these labels do not automatically share the same taxonomy as Logs Analysis. [GitLab Errors Documentation](https://docs.datadoghq.com/continuous_integration/pipelines/gitlab/#view-error-messages-for-pipeline-failures)

Logs Analysis docs describe "relevant" based on comparison with logs from previous successful executions. Thus, relevant does not mean that line is definitely the root cause; you still need to read the sequence of events. [How CI Visibility Identifies Relevant Logs Documentation](https://docs.datadoghq.com/continuous_integration/guides/use_ci_jobs_failure_analysis/#how-does-ci-visibility-identify-the-relevant-logs-of-a-ci-job)

A failure tagged `unknown` should stay unclassified rather than being forced into an application error so every row has a code owner.

Logs can contain paths, tool output, or sensitive data. Link or excerpt only what is needed per organizational permissions and policy; do not paste tokens into investigation records.

## 12. Retries Change Both Timing and Counting

A retry can be a full pipeline, a subset of jobs, or a stage depending on provider and mechanism. Same commit does not mean same execution.

Datadog's public API model uses distinct IDs for full/partial retries and uses `previous_attempt` to link them. Partial retries have their own time span without merging the entire prior attempt; provider integrations may represent this correspondingly differently. [Retry Execution Types Documentation](https://docs.datadoghq.com/continuous_integration/guides/pipeline_data_model/#full-retries)

Fabricated timing example:

```text
Attempt 1: 10:00–10:08, failure
Wait for decision/rerun: 10:08–10:15
Attempt 2: 10:15–10:20, success

Attempt durations: 8 min and 5 min
Time from start to passing outcome: 20 min
Interval between attempts: 7 min
```

Do not use the 5-minute duration of the final attempt to report that developers only waited 5 minutes. Nor should you treat 20 minutes as total runner work if jobs ran in parallel or only a partial retry occurred.

Datadog Automatic Job Retries uses classifiers to request retries via the CI provider and requires enabling under matching conditions. Jobs belonging to this mechanism can be identified via `@ci.job.retry_reason:auto_retry`. [Automatic Job Retries Documentation](https://docs.datadoghq.com/continuous_integration/pipelines/automatic_retries/)

Reference query:

```text
ci_level:job @ci.job.retry_reason:auto_retry
```

Behavior depends on the provider. GitHub Actions documentation notes that retries wait for the workflow to finish and may rerun all failed jobs together, including jobs not classified as retriable, due to provider API constraints. Do not describe the mechanism as always rerunning only the single transient-failing job. [GitHub Actions Automatic Retries Documentation](https://docs.datadoghq.com/continuous_integration/pipelines/automatic_retries/#github-actions-automatic-job-retries)

A passing retry does not prove the earlier failure was a flaky test or defect-free. Compare conditions between attempts: did runners, dependencies, cache, external environment, and artifacts truly stay the same?

Before enabling retries, define limits, side effects, required permissions, and how initial failures remain visible. Increasing final green rate can come alongside higher queue load or delayed detection of a recurring problem.

## 13. Failure Rates Require Clear Denominators and Statuses

A pipeline error rate needs a defined counting set. There are at least three questions:

- How many initial requests failed on the first attempt?
- How many requests still failed after retry policy?
- How many collected executions/attempts had error status?

Fabricated example with 100 initial requests, all completed, with no canceled/skipped in this set:

```text
Initial attempt:
80 success, 20 error.

Afterward:
15 of 20 requests retried once and succeeded.
5 requests remained final error.
```

Counting methods:

| Metric | Calculation in Example |
|---|---|
| First-attempt failure by initial request | 20/100 = 20% |
| Final failure by initial request | 5/100 = 5% |
| Error across all stated attempts | 20/115 ≈ 17.39% |
| Execution/attempt count | 100 + 15 = 115 |

All three rates differ without contradiction. They speak to different units and policies.

When canceled, running, blocked, or skipped statuses exist, decide how to present each. A run canceled due to a newer commit may not be a defect; a run canceled after waiting too long can reflect a poor experience. Do not silently lump either into success or error.

If computing failure over completed success + error, report canceled/blocked/running counts outside the denominator so readers know what was excluded. Do not assume that formula is always the default of every Datadog view; verify counts and definitions.

A dropping failure rate alongside dropping duration can result from fail-fast or auto-canceling old runs changing the observed set. Check workload, policy, and usable outcome counts before calling it a reliability improvement.

## 14. Compare a Slow or Failed Execution with an Appropriate Sample

A useful comparison preserves enough conditions to explain differences. "Same pipeline name" does not guarantee the same workload.

Lab comparison profile:

| Condition | Execution A | Execution B |
|---|---|---|
| Trigger type | PR | PR |
| Runner class | Linux lab same class | Linux lab same class |
| Workflow configuration | Recorded version | Any changes? |
| Work scope | Build and same expected test set | Any new or skipped jobs? |
| Cache | Status to record | Different from A? |
| Retry | First attempt | First attempt or partial retry? |
| Time of day | Off-peak | Peak load? |
| Result | Success | Success/error per source |

The table does not require two executions to be identical. It tells readers which differences to check before attributing every variance to the commit.

Suppose B is 8 minutes slower than A, test commands are unchanged, yet queuing on the exact runner pool rose by 8 minutes. You can prioritize investigating the queue. Do not conclude B's code slowed tests down simply because it is a newer commit.

If runtime rises at the same time a dependency image changes, cache goes cold, and runner class changes, separate the hypotheses. A single rollback reversing all three does not prove which factor was decisive.

Evidence should include query/filters, window, execution/attempt, milestones, and key log sources. Use conditional hypotheses:

```text
Observation:
Queue for the lab runner class increased; command times in the comparison set did not shift clearly.

Hypothesis:
Capacity or concurrency limits of the runner class are factors to check.

Verification:
Cross-check eligible waiting jobs, available runners, and concurrency policies
in the same window; verify source metadata and milestones.

Inconclusive:
How many runners to add, or whether all pipelines face the same impact.
```

Do not stitch logs from the final attempt onto spans from the first attempt and treat them as one continuous sequence. Commit is vital context; execution and attempt must still remain distinct.

## 15. Prioritize Improvements by Impact on Goals

A priority table should distinguish problems from interventions:

| Supported Finding | Improvement Direction to Evaluate | Verification Evidence |
|---|---|---|
| High queue due to runner label mismatch | Fix job requirements or runner pool assignment | Jobs land in right pool, wait drops without wrong environment |
| High queue during peak hours | Appropriate scheduling, concurrency, or capacity | Queue and resource distributions under matching workload |
| Dependency download sits on completion path | Controlled caching or pre-warming | Segment duration drops, dependencies remain right, failures do not rise |
| Slow job on critical path | Optimize commands, data, or appropriate sharding | Real wall time drops, new critical path understood |
| Deterministic assertion error | Fix code/tests per contract | Known failure case verified, not just rerun until pass |
| Recurring environment error | Fix image, permissions, dependencies, or infra per cause | Same error type drops with source evidence |
| Approval waits due to unclear ownership | Clarify assignment and response hours | Wait time drops while approval conditions remain intact |

These are options to discuss when evidence supports them, not a mandatory list of automatic changes.

An item saving many job-minutes but little wall time may still be worth doing to save resources. An item reducing feedback time might raise concurrency demand. State both the goal and trade-offs instead of saying generically "faster".

To prioritize, record frequency, affected execution count, impact magnitude, effort, and constraints. Do not take one extreme slow execution as a direct estimate for every pipeline in the month.

Pick one pilot change for clean evaluation. If forced to change multiple factors simultaneously to reduce disruption, note limits in isolating effects; still keep baseline and post-change evidence.

Stopping or adjustment criteria must also be clear. For example, caching that causes irreproducible errors or higher parallelism overloading downstream services is reason to revisit the approach, even if median duration drops.

## 16. Build Actionable Views and Monitors

A view serving the CI team should link aggregate counts to the underlying executions:

| Planned Component | Purpose |
|---|---|
| Executions by status | Know dataset size and incomplete outcomes |
| Defined duration distribution | Spot trends and slow tails |
| Queue by runner class/pipeline | Separate resource and routing issues |
| Separate approval wait | Understand process-owned intervals |
| Jobs on critical path | Pick where completion time can be affected |
| Failures by verified group | Focus on recurring issues |
| Retries and first-attempt results | Prevent final success from hiding instability |
| Execution/provider/log links | Allow reading underlying evidence |

This is a fabricated reporting design; use only fields and aggregations actually available in the source. Do not plot a field lacking data as 0.

Datadog CI Pipeline monitors allow choosing event levels and evaluating counts, facets, or measures. Formulas can compute error rate from failed events and total events in the same scope. [CI/CD & Test Monitor Documentation](https://docs.datadoghq.com/monitors/types/ci/)

When creating a real monitor per organizational process, specify clearly:

```text
Scope:
Repository / pipeline / branch / trigger / event level.

Condition:
Threshold tied to actionable response; appropriate window and sample count.

Recipients:
Point of contact able to read data and act.

Evidence:
Execution link, query, and runbook to follow.

Exceptions:
Canceled runs, partial retries, approval schedules, missing data.
```

This lesson only covers design; it does not create monitors or send notifications.

An absolute failure count can rise when run volume increases even if the rate is unchanged. A rate over too few runs can swing wildly. Examine frequency, denominator, and consequences before selecting alert conditions.

Do not page production on-call for every feature-branch failure unless the organization has defined a matching urgent action. Recipients need to know whether it is a CI, code, or release-flow issue, along with the first investigation step.

When a default branch has no new runs, do not conclude the pipeline is healthy merely because there are zero error events. There might be no work, a schedule change, or an ingestion problem; choose monitoring aligned with expected activity.

## 17. Exercise: One Slow Pipeline, One Failure, and One Retry

This exercise can be done with tables and drafts. You do not need to run workflows or send data to Datadog.

### 17.1. Analyze Timing of a Successful Execution

Use this timeline:

```text
11:00 — Request submitted.
11:03 — Build starts.
11:09 — Build completes.
11:09–11:18 — Test A runs.
11:09–11:13 — Test B waits for runner.
11:13–11:19 — Test B runs.
11:19–11:24 — Waiting for approval.
11:24–11:27 — Package runs.
```

Under lab assumptions, with no other intervals or retries:

```text
Time from request to result = 27 min.
Test segment = max(9, 4 + 6) = 10 min.
Total job-time = 6 + 9 + 6 + 3 = 24 job-minutes.
```

Path B extends when approval starts. Yet reducing B's queue from 4 to 0 while A remains 9 makes the test segment 9 minutes and saves only 1 minute on the final outcome.

Learners should explain why saving 4 minutes of queue on one job does not equal saving 4 minutes on the pipeline in this model.

### 17.2. Formulate a Queue Hypothesis

Additional facts:

```text
Test B requires a dedicated runner class.
In the same window, multiple other jobs wait on that class.
Another runner pool is idle, but eligibility for Test B is unknown.
```

Propose data to inspect: labels, OS/resource requirements, concurrency, available runners, and dependency readiness timestamps.

Do not conclude the idle pool can be used immediately or specify an exact number of runners to buy. Write down the criteria that must be satisfied before making a change.

### 17.3. Analyze a Separate Failed Execution

Another execution of the same pipeline has lab data:

```text
12:00 — Run requested.
12:02–12:05 — Build runs and fails because dependencies could not be fetched.
Test A / B — Did not run because prior condition was unmet.
Package — Did not run.
```

Time to failure is 5 minutes. It is shorter than the 27-minute successful execution, yet yields no usable test results.

The investigation record should contain:

- Messages and logs related to dependencies.
- Package ID/version, download source, and permission/connectivity status.
- Unexecuted jobs and reasons, instead of attributing assertion failures to them.
- Confirmed facts and hypotheses to test.

If a classifier suggests a platform/dependencies error, use it for triage direction and verify at the source; do not ignore dependency configs or alter code purely because of that label.

### 17.4. Track the Retry

Suppose after resolving the lab condition, a full retry is submitted at 12:15 and passes at 12:40.

```text
First attempt: from 12:00 to 12:05 = 5 min to failure.
Retry wait interval: 12:05–12:15 = 10 min.
Second attempt: from 12:15 to 12:40 = 25 min to success.
From initial request to passing outcome: 40 min.
```

Learners must preserve both the initial failure and subsequent success. Do not report only "pipeline passed in 25 minutes" if the question is how long developers waited from the initial request.

If the retry is only partial, do not apply the full-retry model above without checking job scope. Re-read IDs/attempts and how the source reports timing.

### 17.5. Write a Short Proposal

An appropriate exercise deliverable:

```text
Findings:
There is queuing on the dedicated runner class; B's queue only affects part of wall time
because branch A runs in parallel. A separate failure occurred while fetching dependencies.

Proposal 1:
Verify routing/capacity/concurrency of Test B's runner class.
Evaluate via queue in the same scope and completion time, holding test config constant.

Proposal 2:
Investigate the dependency failure via logs and environment conditions.
Keep first outcome, retries, and time-to-pass in reporting.

Insufficient evidence:
Increasing capacity of every pool; dropping test jobs; calling every failure a defect of the new commit.
```

This is a proposal from fabricated data, not a verified change. Readers need to see clearly which next evidence will decide the approach.

## 18. Common Analysis Pitfalls

| Pitfall | Appropriate Handling |
|---|---|
| Every interval before commands run is queue | Distinguish dependencies, runners, approvals, and prep per source |
| Total job duration equals pipeline wall time | Construct the graph and account for overlap |
| Reducing the longest job always reduces the pipeline equally | Check critical path and competing branches |
| Total p95 equals sum of component p95s | Sum per execution first, then take the distribution |
| Lower mean duration means a better pipeline | Check status, fail-fast, retries, workload, and usable outcomes |
| Missing queue field means queue equals 0 | Verify provider support and coverage |
| Non-zero exit code is a complete root cause | Trace back to the actual error and related conditions |
| Skipped/canceled jobs are independent errors | Read dependencies and skip/cancel policies |
| Classifier label proves who is at fault | Verify logs, configs, and mechanism before assigning work |
| Retry pass proves initial failure is not worth fixing | Track conditions, extra work, and recurrence rate |
| Same commit means same execution | Preserve run ID, attempt, trigger, and scope |
| Error rate has one universal denominator for all goals | State initial requests, final outcomes, or all attempts clearly |
| Adding runners always fixes wait time | Check labels, concurrency, dependencies, and approvals |
| High cache hit proves pipeline is right and fast | Check cached data, keys, and execution correctness |

When a metric cannot be explained, revisit the target and definition before editing dashboards. A syntactically valid aggregation can still answer the wrong question.

## 19. Handover Template and Completion Criteria

Fabricated template to read and fill in:

```text
Repository / pipeline / branch / trigger:
Provider / runner class:
Window, date, and timezone:
Execution / attempt / commit:
Coverage and missing data:

Goal:
Start and end milestones:
Feedback time definition:
Queue / execution / approval / other intervals per source:
Job graph and critical path:
Total job-time / elapsed time:
Overlap or unclassified limitations:

Status and determining failure:
Skipped / canceled / blocked jobs and reasons:
Error message / provider info / classifier:
Related logs and evidence:
Retry: mechanism, scope, outcome, and wait interval:
Denominator for each rate:

Baseline comparison:
Hypotheses and evidence to verify:
Pilot change:
Owner / review milestone:
Acceptance and stopping criteria:
Wall time, reliability, and resources to re-read:
```

Learners complete the lesson when they can build a timeline from actual milestones, distinguish types of waiting, and select the right place to improve completion time. For failures, they must trace the relevant job, preserve distinctions among error, canceled, and skipped, and explain how retries affect timing and denominators.

Datadog helps connect trends to executions, jobs, logs, and related observation sources. The value of analysis lies in turning that data into clear hypotheses, targeted improvements, and sufficient evidence to know in which aspect the pipeline improved.

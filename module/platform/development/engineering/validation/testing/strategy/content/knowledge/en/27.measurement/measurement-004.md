# Tracking Flakiness Rate and Rerun Costs

A test suite can be green on this run yet red on the next run even though source code and configuration have not changed. Result fluctuations under the same conditions erode confidence in the pipeline, force engineers to rerun to confirm, delay feedback, and increase both infrastructure costs and investigation effort. If a team only looks at the final pass rate after retries, the problem can stay hidden and test signal quality becomes increasingly difficult to evaluate.

Tracking flakiness rate and rerun costs helps the team measure how trustworthy the test suite is, identify where inconsistent results originate, and quantify the impact of extra executions. Measurement must distinguish product defects, test bugs, environment errors, and external dependency failures. A successful rerun is merely a signal to investigate; it does not prove the initial failure was a false positive.

In a testing measurement strategy, these metrics should be tracked by test, suite, commit, environment, and time. Results must reflect both first runs and reruns so the team improves stability while preserving the ability to catch real defects.

## 1. Understand test flakiness

A test is considered a flaky test when the same code version, data, and environmental conditions can produce different results across executions without a valid change explaining the difference. For example, a test sometimes passes and sometimes fails due to timing dependencies, execution order, shared state, thread scheduling, or external services.

A single fail-then-pass on rerun is a suspicious sign, not sufficient proof to conclude flakiness. The first run may have encountered a transient infrastructure failure; or the application may genuinely have a race condition that occurs infrequently. Inspect logs, traces, environment status, and reproduction steps before labeling a test flaky.

### Common signs

- UI tests occasionally time out because elements render slowly or selectors are unstable.
- Tests depend on execution timing or use fixed sleeps.
- Multiple tests share the same account, record, or resource and mutate each other's state.
- Tests run in parallel while assuming execution order or global state.
- Tests rely on random data without saving the seed for reproduction.
- Tests call external services with unstable quotas, latency, or availability.
- Tests check eventual consistency too early or use inappropriate timeout thresholds.
- Runners lack CPU/memory or experience fluctuating background load.
- System clocks, time zones, or schedules affect results.

### Distinguish flaky tests from other failure types

| Result type | Characteristics | Initial handling |
|---|---|---|
| Deterministic failure | Same conditions consistently reproduce the same failure | Investigate product or test via stack trace and evidence |
| Flaky test | Results vary across equivalent runs | Reproduce under control and find source of non-determinism |
| Environment error | Runner, network, database, or dependent service unresponsive | Classify infrastructure incident and check impact on other tests |
| Data error | Missing fixture, shared state, or unexpected data | Inspect setup, isolation, and data cleanup |
| External dependency failure | Sandbox API, quota, or partner service disrupted | Record dependency and evaluate mocking or safe retries |

Categories can overlap. For instance, an unstable test may stem from a product race condition. In that case, inconsistent results are a real system issue and must be treated as a defect, not merely a test quality problem.

## 2. Distinguish stability metrics

No single rate fully describes flakiness. Choose the metric suited to the question and clearly state the denominator, time window, and sampling method.

### Flaky test ratio

The flaky test ratio for a test set is the percentage of distinct tests confirmed to have inconsistent results among tests with sufficient repeated observations in the period:

\[
Flaky\ Test\ Ratio =
\frac{\text{Number of tests with confirmed inconsistent results}}
{\text{Number of tests with sufficient comparable runs}}
\times 100\%
\]

The denominator includes only tests with enough equivalent runs to evaluate. If a test ran only once, it cannot yet be concluded stable or flaky. Publish the criterion for “sufficient runs,” such as at least two equivalent runs or a defined repetition count in the measurement program.

### Retry pass rate

This rate measures how often reruns produce a different outcome than the initial run:

\[
Retry\ Pass\ Rate =
\frac{\text{Number of reruns flipping from fail to pass}}
{\text{Number of initial failures validly retried}}
\times 100\%
\]

This is a useful operational metric, but it does not equal confirmed flaky rate. An initial failure could be a transient environment issue or an intermittent product defect. Label these “fail-then-pass” or “candidate flaky” until investigated.

### Rerun rate

\[
Rerun\ Rate =
\frac{\text{Number of extra executions after the initial run}}
{\text{Total initial executions}}
\times 100\%
\]

This rate measures how much extra work the pipeline performs. Clearly define whether a rerun is one test attempt, one job, one suite, or an entire workflow. Do not mix levels in the same denominator.

### Initial failure rate

\[
Initial\ Failure\ Rate =
\frac{\text{Number of failed initial runs}}
{\text{Total initial runs}}
\times 100\%
\]

This metric reveals the pipeline's initial failure signal. It must be reported separately from the post-retry pass rate. Looking only at final post-retry results may show a green pipeline while initial failures are climbing.

### Example distinguishing the metrics

Suppose during one week:

- 1,000 distinct tests were executed.
- 800 tests had sufficient equivalent runs for evaluation.
- 40 tests had confirmed inconsistent pass/fail results.
- 200 initial failures were validly retried.
- 60 retries flipped from fail to pass.

Then:

- Flaky test ratio = 40 / 800 = 5%.
- Retry pass rate = 60 / 200 = 30%.

The two rates answer different questions. The first shows the prevalence of unstable tests within the sufficiently observed set; the second shows how often retried failures change outcomes. Do not use 30% as the flaky rate of the entire suite.

## 3. Define measurement units and denominators

Before building a dashboard, the team must align on counting units. A test can run multiple times in a job; a job can run multiple suites; a workflow can contain multiple jobs across different environments.

Common units:

- **Test case:** logical identifier of a test, unchanged merely by renaming its display title.
- **Test attempt:** a single execution of a test case.
- **Job run:** a single execution of a CI job.
- **Suite run:** a single execution of a test suite.
- **Pipeline run:** an entire workflow for a commit or event.
- **Rerun event:** an action requesting a rerun of a test, job, suite, or pipeline.

For example, a test that fails and retries twice creates three test attempts but only one test case. Counting test cases yields one; counting attempts yields three. Reports must state which unit is used.

### Denominators must reflect observation opportunities

A test run only once cannot be considered proven stable. When calculating flaky test ratio, restrict the denominator to tests with enough comparable runs per the published criterion.

If tests are only retried after failing, the observed sample is biased toward problematic cases. To estimate stability of the whole suite, select a representative test sample to run repeatedly on schedule using the same build and controlled environment. Report tests with insufficient observations separately.

### Time windows

Metrics can be tracked by:

- Day, to catch newly introduced issues.
- Week, to evaluate trends.
- Month or release cycle, to track improvements.
- Commit or pull request, to investigate specific changes.

Do not compare two rates if time windows, test sets, environments, or sampling methods differ without explanation. When a suite doubles in size, rates can shift simply because the denominator and test composition changed.

## 4. Collect data for every execution

Reliable measurement requires granular data down to each test attempt. Storing only total pass/fail counts of a workflow is insufficient to pinpoint which tests cause reruns and why.

### Recommended data fields

| Field | Purpose |
|---|---|
| `test_id` | Stable identifier of the test case |
| `suite` | Test group or testing layer |
| `run_id` and `job_id` | Link to the CI run |
| `attempt` | Execution attempt sequence number |
| `commit_sha` | Code version under test |
| `branch` or `pull_request` | Change context |
| `environment` | Environment, services, and configuration |
| `runner_type` | Runner type, OS, and resources |
| `started_at` and `duration` | Start timestamp and execution duration |
| `result` | Pass, fail, timeout, skipped, or error |
| `retry_reason` | Reason the rerun was triggered |
| `seed` | Random seed if the test uses random data |
| `artifact_ref` | Links to logs, screenshots, traces, or reports |
| `failure_category` | Test, product, infra, data, or external dependency |
| `flaky_status` | Unclassified, suspected, confirmed, or fixed |

Store both first-run results and all reruns. Keeping only the final result makes it impossible to reconstruct fail-then-pass history.

### Keep identifiers stable

Test names can change during refactoring. Use stable IDs or mapping rules to avoid counting one test as two different tests after renaming. If a test is split or merged, record the relationship between old and new IDs so trend analysis remains unbroken.

### Protect data

Logs, screenshots, and traces may contain tokens, personal data, or customer information. Collect only what is needed, mask sensitive data, restrict access, and set appropriate retention periods. Do not put secrets or production data into labels, dashboards, or artifacts.

## 5. Design controlled repeated measurements

To conclude a test is flaky, compare runs under equivalent conditions. If commit, data, service versions, or environments changed, different outcomes may be a valid consequence of those changes.

### Keep comparison conditions equivalent

When performing repeated diagnostic runs, try to maintain:

- The same commit and build artifacts.
- The same test runner and dependency versions.
- The same environment configuration.
- The same data or reproducible seed.
- The same dependent services or defined stubs.
- The same initialization and cleanup procedures.
- The same resource limits when the goal is measuring stability.

If you need to alter one condition to find a root cause, mark it as a diagnostic experiment and do not merge its results into the standard measurement sample.

### Targeted repetitions

There is no need to rerun the whole suite dozens of times. You can:

1. Select tests with fail-then-pass history.
2. Repeat those tests on the same commit and environment.
3. Record every attempt and seed.
4. Compare logs, timing, execution order, and resources.
5. Increase repetitions only when needed for sufficient evidence.
6. Stop once the root cause is found or the diagnostic cap is reached.

For large suites, running a representative sample on schedule can uncover unstable tests even when the first run does not fail.

### Be cautious with parallel execution

Running concurrently can expose race conditions, yet it can also introduce noise from overloaded runners or shared resources. Distinguish two goals:

- Measuring stability in the actual pipeline configuration, including real concurrency levels.
- Diagnosing root causes by reducing concurrency or isolating resources.

If a test fails only when run in parallel, it may be a test isolation bug or a product concurrency bug. Do not remove concurrency from operational measurements just to make metrics look prettier.

## 6. Find root causes of flaky tests

Rates show how big the problem is; investigating root causes reduces it. Classify by category to prioritize fixes.

### Timing and synchronization

Tests using `sleep(2)` to wait for elements or events are often unstable when environments run slower than expected. Use bounded conditional waits, poll actual state, and set appropriate timeouts. For eventual consistency, define business completion conditions rather than assuming a fixed time interval.

### Shared state and data

Tests may concurrently modify the same account, order, or database table. Outcomes become dependent on order and parallelism. Create isolated data per test run, use dedicated namespaces or tenants, and clean up with idempotent mechanisms.

### Randomness and order dependencies

If tests generate random data, save seeds and inputs for reproduction. If a test only passes after another test runs first, eliminate the order dependency via isolated setup and verify standalone execution.

### UI and browser

Selectors tied to layout positions or DOM structure break easily. Prefer locators by role, label, or stable test attributes. Wait for meaningful UI states, avoid clicking before overlays disappear, and capture screenshots/traces on failure.

### Runner and infrastructure

CPU, memory, disk, network, or shared containers can fluctuate. Cross-check failed tests against runner metrics, system load, queue times, and network errors. If multiple independent tests fail together on one runner or region, suspect infrastructure before editing individual tests.

### External services

Sandboxes or partner APIs can throttle quotas, mutate data, or undergo maintenance. Log response codes, latency, and service health. Use stubs for logic that does not need real integration verification, while keeping targeted integration tests to verify real contracts and paths.

### Non-deterministic product defects

A race condition, cache inconsistency, or retry-handling bug may surface only under load or specific scheduling. If a test exposes behavior a real user could hit, do not label it flaky and ignore it. File a product defect, describe trigger conditions, and preserve reproduction evidence.

## 7. Classify and manage flaky statuses

A classification workflow ensures everyone speaks the same language and prevents arbitrary labeling.

Statuses that can be used:

- **Unclassified:** new sign of inconsistency, not yet investigated.
- **Suspected flaky:** runs flipped results under nearly equivalent conditions.
- **Confirmed flaky:** source of non-determinism confirmed in test or execution environment.
- **Product intermittent defect:** intermittent failure belonging to product behavior.
- **Infrastructure issue:** failure caused by runner, network, or platform services.
- **Fixed, awaiting observation:** fixed and currently monitored across subsequent runs.
- **Stable:** meets stability criteria within the defined observation window.

### Confirmation criteria

Before confirming flakiness, check:

1. Are the commit and artifacts identical?
2. Are environment and data equivalent?
3. Can the failure be reproduced using the same seed?
4. Does the test depend on timing, ordering, or shared state?
5. Were there infrastructure or external service errors at the same time?
6. Is the failing behavior a real defect users could encounter?
7. Are logs or traces sufficient to explain the discrepancy?

A single fixed run count does not fit every test. High-risk or high-frequency tests may require stronger evidence. Define minimum thresholds by test type and impact level.

### Controlled quarantine

If a test continually introduces pipeline noise, the team can temporarily place it in quarantine so other tests continue delivering clean signals. However:

- The test must still run or be tracked on an appropriate schedule.
- Quarantine must have an owner and a remediation ticket.
- Record the reason, start date, and expiration date.
- Do not count quarantined tests as passing.
- Do not remove high-risk checks without an authorized decision.
- Set exit criteria to return the test to the main gate.
- Report the count and age of quarantined tests.

Quarantine is a temporary operational measure, not a way to close an issue.

## 8. Design retry and rerun policies

Retries can help gather extra evidence, but an unbounded policy hides defects and drives up costs. Distinguish automatic in-job retries, single-test reruns, job reruns, and full pipeline reruns.

### Retry only with limits

A policy may allow one retry for a failed test to gather additional data. For recognized infrastructure error types, separate retry rules may apply. Do not retry infinitely or treat all failure types identically.

Every retry should record:

- Retry reason.
- Attempt number.
- Initial result and retry result.
- Execution duration and queue time.
- Environment conditions.
- Final gate decision.

### Do not silently turn fail-then-pass into pass

If the first attempt fails and the retry passes, report the outcome as `flaky-recovered`, `unstable`, or an agreed equivalent status. Reports must still preserve the initial failure. For critical tests, continue blocking the pipeline until investigated or granted an exception.

If the retry also fails with the same error, a deterministic failure is more likely, though classification is still needed. If many tests fail simultaneously because a runner lost network connectivity, it may be an infrastructure failure.

### Choose rerun granularity

- **Single-test rerun:** fits diagnosing one test when setup is reproducible.
- **Test-group rerun:** fits when failures may involve shared state or intra-suite interactions.
- **Job rerun:** fits when full runner/job conditions must be recreated.
- **Pipeline rerun:** use only when inter-job dependencies or workflow state make isolated runs insufficient.

Wider reruns cost more and make root causes harder to isolate if environments shift. Pick the smallest scope that preserves the conditions under test.

### Distinguish transient-error retries from deterministic-failure retries

You may retry connection or runner errors when evidence shows a transient failure and operations are safe. Do not automatically retry business assertion errors, data errors, or security failures without preserving initial failure state. Retrying a transaction with side effects also requires idempotency or cleanup mechanisms to avoid duplicate data.

## 9. Measure rerun time and costs

Rerun costs comprise extra execution resources, prolonged pipeline time, and human effort to verify, investigate, and fix. Measure components separately to avoid confusing runner costs with wait time or engineering hours.

### Extra execution time

\[
T_{extra} = \sum_{i=1}^{m} Duration(Rerun_i)
\]

This is the total extra execution duration of reruns within the period. If jobs run in parallel, total runner time can exceed calendar wall-clock time.

### Pipeline delay caused by reruns

\[
T_{delay} = \sum_{j=1}^{n} (QueueWait_j + Execution_j)
\]

This is the total wait and execution time of reruns. When measuring delay on a specific pipeline, count reruns on the critical path; do not mechanically sum all parallel times to infer calendar delay.

### Runner cost

\[
C_{runner} = \sum_{i=1}^{m} ExtraRunnerMinutes_i \times UnitCostPerMinute_i
\]

If runners are self-hosted, unit cost can be estimated from compute, storage, power, and operations per internal rules. If using billed per-minute runners, use unit prices by runner type and billing tier.

### Labor cost

\[
C_{labor} = \sum_{r=1}^{p} InvestigationHours_r \times LoadedHourlyRate_r
\]

Where `LoadedHourlyRate` is the hourly labor cost calculated per organizational rules, potentially including compensation and overhead. If the organization does not convert labor hours into currency, report investigation and fix hours separately.

### Total direct cost

\[
C_{total} = C_{runner} + C_{labor} + C_{service} + C_{other}
\]

`C_service` can include sandbox quotas, partner APIs, or per-request metered services. `C_other` includes other direct costs attributable to reruns. Do not fold delivery delay into monetary totals without a clear valuation method; report it as a separate impact metric.

### Opportunity cost

Reruns consume runners and engineering hours that could serve other work. Tracking consumed hours and delayed pipelines illustrates opportunity cost. If monetizing it, publish assumptions and avoid double counting labor costs already included.

## 10. Build dashboards and trend reports

Dashboards should answer which tests cause instability, how trends evolve, and where costs arise—not just show one system-wide rate.

### Core metrics

| Metric | Question answered |
|---|---|
| Flaky test ratio | How many tests with sufficient data exhibit inconsistent results? |
| Retry pass rate | How many initial failures flip to pass on retry? |
| Initial failure rate | How many first runs fail? |
| Rerun rate | How frequently are extra runs required? |
| Extra runner minutes | How many additional runner minutes are consumed? |
| Pipeline delay | How much do reruns extend feedback time? |
| Investigation hours | How many hours does the team spend investigating and fixing tests? |
| Quarantined test count | How many tests are quarantined and how old are they? |
| Reopen rate | How many tests marked stable have regressed into instability? |

### Slice by dimensions

It should be possible to filter by:

- Test ID, suite, and testing layer.
- Owning team and repository.
- Branch, commit, or pull request.
- OS, browser, runtime, database, and runner type.
- Time of day or run schedule.
- Failure category: test, product, infra, data, or external dependency.
- Quarantine status and issue age.

Aggregate rates can hide a small group of tests driving most reruns. Leaderboards by rerun count, runner minutes, and investigation hours help teams prioritize fixing high-impact tests.

### Track trends instead of a single data point

Use rolling weekly windows or run-count windows to avoid overreacting to one anomalous day. Record changes in test counts, run frequency, and retry policies. When a suite grows or runners change, annotate the chart so viewers understand shifts.

### Example dashboard structure

An operational dashboard can include:

1. Weekly flaky test ratio.
2. Retry pass rate and initial failure rate by suite.
3. Top tests by rerun count and runner minutes.
4. Runner costs and investigation hours by team.
5. Quarantined tests by owner and age.
6. Root-cause breakdown by environment.
7. List of tests degrading after a commit or runner change.

The dashboard must allow drilling down from aggregate metrics to individual runs and artifacts for investigation.

## 11. Set targets and alert thresholds

Stability targets must fit the suite's role. A suite running on every pull request needs high signal reliability and short feedback time; an exploratory nightly suite can tolerate different variance if clearly classified.

Do not pick an arbitrary threshold like “flaky rate below 1%” for every project. Instead:

1. Measure baseline over a sufficiently representative period.
2. Separate critical tests from low-risk tests.
3. Determine acceptable rerun levels and costs.
4. Set phased improvement targets.
5. Define actions triggered when thresholds are breached.
6. Re-review after suite or infrastructure changes.

### Example operational thresholds

An organization might adopt internal rules such as:

- Critical tests must not have confirmed flaky status when acting as release gates.
- Tests with multiple fail-then-pass occurrences in a short window must be prioritized for investigation.
- Quarantined tests must have an owner, ticket, and expiration date.
- Rerun rate exceeding baseline for multiple consecutive periods triggers runner and test review.
- Extra runner cost exceeding the suite budget requires a remediation plan.

These are policy examples, not universal benchmarks. Thresholds must be defined alongside measurement methods, denominators, and observation periods.

### Early warnings and actionable alerts

- **Early warning:** retry pass rate rises, a test starts oscillating, or runner minutes spike unexpectedly.
- **Actionable alert:** a critical test becomes unstable, a release pipeline is delayed past threshold, or rerun costs exceed approved limits.

Alerts need an owner, a link to the test, and investigation guidance. Without clear actions, dashboards easily become passive metrics viewers that fail to improve the system.

## 12. Optimize tests to reduce reruns

Once root causes are classified, apply matching fixes. Do not apply one generic solution to every test.

### Make tests synchronous and conditional

- Replace fixed sleeps with conditional waits that have timeouts.
- Wait for business state completion rather than only an HTTP response.
- Use bounded polling with clear timeout error messages.
- Pick timeouts from observed duration distributions and test goals.
- Avoid inflating timeouts excessively to hide hangs or performance regressions.

### Isolate data and resources

- Create dedicated fixtures per test or test run.
- Use isolated transactions, namespaces, or tenants where appropriate.
- Ensure cleanup runs even when tests fail.
- Eliminate execution-order dependencies.
- Use idempotency for retriable operations.
- Do not use shared accounts or records if tests mutate state.

### Control randomness

- Save seeds and input data.
- Use deterministic seeds for regression tests.
- Separate random-input fuzz/property-based tests from stable gates if needed, while keeping counterexamples and rerunning to reproduce.
- Do not eliminate randomness entirely when the goal is bug hunting; manage it as a dedicated testing mode.

### Improve selectors and UI observability

- Prefer stable locators by role, label, or test ID.
- Conditionally wait for overlays, animations, and critical requests to finish.
- Capture screenshots, DOM snapshots, and traces on failure.
- Avoid pixel positions or element index ordering unless necessary.
- Avoid sharing browser state across independent tests.

### Stabilize infrastructure and runners

- Allocate resources matched to the suite.
- Monitor CPU, memory, disk, network, and queue time.
- Standardize images and tool versions.
- Isolate runners when tests need dedicated state.
- Cap concurrency if shared resources become overloaded.
- Distinguish runner failures from application bugs via telemetry and exit codes.

## 13. Manage quarantine and test technical debt

Flaky tests accumulate technical debt: the team knows a test is unreliable yet delays fixing it because it can still be retried. This debt must be managed as owned, time-bound work.

A quarantine record should contain:

| Field | Content |
|---|---|
| Test ID | Test identifier |
| Reason | Evidence of inconsistent results |
| Suspected cause | Timing, data, infra, dependency, or product |
| Impact | Pipeline, obscured risk, and run frequency |
| Owner | Person responsible for fixing |
| Ticket | Tracking work item |
| Start date | When the test entered quarantine |
| Due date | When it must be re-reviewed |
| Exit criteria | Stability criteria and required observation count |

### Define quarantine exit criteria

Do not un-quarantine a test simply because it passed once. Requirements can include:

- Root cause addressed or explained acceptably.
- Repeated runs under representative conditions without recurrence.
- Runs standalone and within parallel suites if that is the real mode.
- Logs and assertions clear enough to distinguish failure types.
- Owner updates ticket and evidence.
- Test restored to gate per workflow.

### Track age and priority

Long-quarantined tests quietly erode test scope without the team noticing. Track quarantine age, run frequency, risk severity, and related rerun costs. If quarantined test counts rise, it signals a need to improve test foundations or maintenance workflows.

## 14. Evaluate impact on CI/CD feedback time

Reruns lengthen feedback time for developers. Distinguish total execution time from wall-clock time between pushing code and receiving reliable results.

### Time components

- Runner wait time.
- Environment setup time.
- First-run duration.
- Rerun duration.
- Artifact collection time.
- Manual investigation time.
- Wait time for decisions or approvals.

A pipeline with low runner time yet high queue time still leaves developers waiting. Conversely, parallel jobs may accrue high total runner minutes yet low wall-clock delay. Reports should display both.

### Impact of retries on the feedback loop

When a pipeline auto-retries before returning results, developers may receive feedback later and remain unaware the first attempt failed. When a pipeline returns failures immediately, developers may trigger manual reruns and lose extra time. Choose a policy based on goals: fast failure detection, noise reduction, or diagnostic evidence collection.

A balanced approach is reporting first-run results immediately, performing bounded retries in a separate state, and updating the final status without erasing history. Developers see both the initial failure and subsequent verification status.

### Decide which suites to optimize first

Prioritize suites exhibiting one or more characteristics:

- Run on every pull request.
- Have high queue or rerun durations.
- Block merges or releases.
- Contain many unstable tests.
- Consume significant runner minutes or investigation hours.
- Test high-risk flows that cannot simply be quarantined.

Fixing a test running on every pull request can deliver greater returns than fixing many tests running only monthly.

## 15. Practical example: measuring rerun costs in a month

Suppose a team monitors an integration suite over one month and collects:

- 20,000 initial test executions.
- 400 initial failures.
- 300 initial failures validly retried.
- 90 retries flipping from fail to pass.
- 1,000 distinct tests with sufficient repeated observations.
- 50 tests with confirmed inconsistent results.
- Reruns consumed an additional 450 runner minutes.
- Cumulative queue time for reruns was 1,200 minutes.
- The team spent 18 hours investigating and fixing related tests.

### Calculate metrics

Initial failure rate:

\[
400 / 20{,}000 \times 100\% = 2\%
\]

Retry pass rate:

\[
90 / 300 \times 100\% = 30\%
\]

Flaky test ratio within sufficiently observed tests:

\[
50 / 1{,}000 \times 100\% = 5\%
\]

Rerun rate if calculated as retry count over total initial runs:

\[
300 / 20{,}000 \times 100\% = 1.5\%
\]

These rates must carry proper names and denominators. 30% is the retry pass rate; 5% is the ratio of confirmed inconsistent tests among sufficiently observed tests.

### Calculate direct cost

Suppose runners cost 0.08 currency units per minute and loaded labor cost is 50 currency units per hour:

\[
C_{runner} = 450 \times 0.08 = 36
\]

\[
C_{labor} = 18 \times 50 = 900
\]

\[
C_{total} = 36 + 900 = 936
\]

Estimated direct cost is 936 currency units, excluding external service costs or opportunity costs from delayed pipelines. The 1,200 minutes of queue time are reported separately because they do not equate to 1,200 billed runner minutes.

### Identify priority actions

The team should inspect top tests by fail-then-pass count, runner minutes, and investigation hours. If one checkout test drives 20% of reruns while protecting a critical payment flow, prioritize fixing the test or investigating the product race condition. If multiple tests time out together on one runner type, check resource allocation and background load before editing individual tests.

After fixing, keep measuring with the same definitions over an equivalent window. Compare rates, execution counts, suite composition, and runner configuration to confirm real improvement.

## 16. Avoid optimizations that distort metrics

Certain practices make dashboards look cleaner while degrading defect detection capability.

- **Retrying infinitely until passing:** masks unstable failures and drives up costs.
- **Saving only final results:** erases initial failure evidence.
- **Counting single-run tests as stable:** insufficient data to conclude.
- **Changing environments between retries while comparing as equivalent:** invalidates measurements.
- **Indefinite quarantine:** silently shrinks protection scope.
- **Inflating timeouts on all tests:** can hide hangs and lengthen feedback loops.
- **Rerunning the whole suite for one failing test:** wastes resources unless shared setup requires it.
- **Lumping product bugs into flaky tests:** ignores intermittent defects.
- **Excluding infrastructure errors from statistics:** skews test quality assessment.
- **Comparing rates without denominators:** draws false conclusions when suites change.
- **Setting pretty-number targets without actions:** encourages hiding status rather than fixing causes.
- **Automatically skipping assertions after retry:** weakens quality gates.

Metrics must incentivize fixing root causes, not lowering numbers by changing how they are counted.

## 17. Operational workflow for tracking and improvement

An improvement loop can be structured as:

1. **Collect:** store per-attempt results alongside metadata and artifacts.
2. **Detect:** compute metrics by test, suite, environment, and time.
3. **Classify:** identify test, product, infra, data, or external dependency.
4. **Prioritize:** rank by risk, frequency, cost, and pipeline impact.
5. **Investigate:** reproduce under control, compare logs, and find root cause.
6. **Remediate:** fix test, product, data, or infrastructure.
7. **Verify:** run repetitions per defined criteria and restore test to gate.
8. **Evaluate:** compare trends, costs, and recurrence rates.
9. **Update:** adjust retry policies, alert thresholds, and maintenance plans.

### Responsibility assignment

- **Test owner:** investigate and fix tests, update flaky status.
- **Test lead:** manage metrics, priorities, and retry/quarantine policies.
- **Developer or service owner:** address product defects when evidence exists.
- **Platform/DevOps:** investigate runners, networks, resources, and CI services.
- **Engineering manager or release owner:** resolve resource conflicts and release risks.

A test can fail due to infrastructure or product behavior; collaboration across roles prevents shifting blame or leaving defects unresolved.

## 18. Checklist for Designing Flakiness and Rerun Measurement

**Definitions and data**

- Have flaky tests, retries, reruns, and attempts been clearly defined?
- Does each rate have an explicit formula, denominator, and time window?
- Are first-run outcomes and subsequent rerun results stored separately?
- Do tests have stable IDs plus commit, environment, runner, and seed metadata?
- Are tests without sufficient observations separated out?

**Triage and investigation**

- Are failures separated across test, product, infrastructure, data, and external service causes?
- Is there a procedure to reproduce failures under equivalent conditions?
- Are appropriate logs, traces, screenshots, and runner metrics collected?
- Can tests run independently and in parallel under realistic conditions?
- Is there an owner and ticket for each flaky test?

**Retries and quarantine**

- Are retries bounded and backed by an explicit rationale?
- Is fail-then-pass reported separately rather than silently turning into pass?
- Do reruns target the smallest scope necessary?
- Do quarantined tests have an owner, due date, and exit criteria?
- Are critical tests protected from arbitrary bypassing?

**Costs and improvement**

- Are runner minutes, queue time, labor hours, and external service costs separated?
- Do dashboards break down metrics by test, suite, environment, and owning team?
- Are trends and the highest-cost tests tracked?
- Are targets tied to concrete actions and accountabilities?
- After fixes, are metrics re-measured over an equivalent window and under comparable conditions?

## Conclusion

Tracking flakiness rates and rerun costs helps evaluate the reliability of test signals and the real impact of additional executions. Teams need to distinguish flaky test rate, retry pass rate, initial failure rate, and rerun rate; each metric must carry clear units, denominators, and observation windows. Storing per-attempt history, comparing under equivalent conditions, categorizing root causes, and bounding retries prevent masking product defects. Measuring runner time, queue delay, investigation hours, and service costs separately lets teams prioritize fixing high-impact tests, govern time-boxed quarantines, and improve the CI/CD feedback loop with verifiable evidence.

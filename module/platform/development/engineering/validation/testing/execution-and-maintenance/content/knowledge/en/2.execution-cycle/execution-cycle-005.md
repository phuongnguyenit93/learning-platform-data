# Tracking Progress by the Actual Status of Each Test

Test progress tracking is the process of recording and presenting the current status of each test in an execution cycle, based on what has actually occurred. A reliable progress board must show which tests have not run, which are waiting, which are executing, which have finished, and what the final outcome is. Every status transition needs a timestamp, an originating source, and evidence so the team can explain the results.

Within the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service, status tracking bridges execution, evidence collection, failure analysis, defect management, and regression testing. It enables QA, developers, and release owners to share the same operational picture, spot bottlenecks early, and decide next steps based on traceable data.

A figure such as "80% complete" is only meaningful when you know the total number of tests counted, which statuses count as complete, and when the data was last updated. If a test was skipped, blocked, or never started yet is counted as PASS, progress no longer reflects reality.

## 1. At What Level Should You Track?

A testing system typically has multiple levels of information. You must distinguish them to avoid reusing one status across different entities.

| Entity | Meaning | Example |
|---|---|---|
| Test case | Definition of preconditions, steps, and expected results | Verify a user creates a valid order |
| Test attempt | A single execution trial of a test case | First attempt failed, second succeeded |
| Test execution | Execution of a test case within a test run; may consist of multiple attempts per retry policy | Order creation test run in build 1.8.2 |
| Test suite | Collection of tests selected for an objective | Regression for the order service |
| Test run | An identified execution cycle tied to a build, environment, and configuration | Regression run on staging for commit abc123 |
| Test campaign | Group of multiple test runs or testing activities under a broad goal | Release 1.8 testing |

Statuses must be stored at the right level. An attempt may be FAILED while the final execution is PASSED after a retry. A test suite may be RUNNING while some tests have PASSED and others remain QUEUED. A test run may remain RUNNING even though one test has FAILED, because remaining tests have not finished yet.

Do not infer individual test statuses from the overall status of a suite or pipeline. Overall status is an aggregated outcome; individual test status is the source data that explains that outcome.

## 2. Status Set for a Test

Status names may vary across tools, but the team must clearly define meanings and transition criteria. A practical status set can include:

| Status | Practical meaning | Execution started? | Counted as complete? |
|---|---|---:|---:|
| NOT RUN | Test is in scope but not yet scheduled or started | No | No |
| QUEUED | Test is enqueued, waiting for a worker or resource | Not yet | No |
| RUNNING | An attempt is currently executing | Yes | No |
| PASSED | Actual result meets expected conditions per evaluation policy | Yes | Yes |
| FAILED | Actual result fails to meet expected conditions | Yes | Yes |
| BLOCKED | Unable to start or continue due to missing preconditions or dependencies | Possibly not | Yes, if concluded unrunnable in this run |
| SKIPPED | Intentionally excluded from the run per documented rule or decision | Not necessarily | Yes |
| CANCELLED | Test stopped due to cancellation request or run cancellation | May have started | Yes |
| TIMED OUT | Attempt exceeded configured execution time limit | Yes | Yes |
| ERROR | Runner or harness encountered an error preventing reliable product evaluation | May have started | Yes, if attempt ended |

NOT RUN, QUEUED, and RUNNING are non-terminal statuses without a final result. PASSED, FAILED, BLOCKED, SKIPPED, CANCELLED, TIMED OUT, and ERROR are terminal statuses of a test execution within a test run. If a terminal status is rerun, the system must create a new attempt and record history; previous run traces must never be erased.

Agree on how BLOCKED, SKIPPED, and ERROR are used:

- **BLOCKED** when a test cannot run because a precondition is unmet, such as an unready dependent service or a test requiring output from an incomplete prior step.
- **SKIPPED** when there is an intentional decision not to run the test, such as being out of scope for a configuration or excluded per an approved rule.
- **ERROR** when the execution tool or runtime environment hits a technical failure making it impossible to determine whether the test evaluated product behavior.
- **FAILED** when evidence shows actual behavior fails to meet expected conditions.
- **TIMED OUT** when the execution time limit expires. Afterward, investigate whether timeout stemmed from a slow product, slow environment, or overly tight timeout configuration.

Do not turn every technical error into FAILED. That artificially inflates product defect numbers and misleads investigation. Likewise, do not turn an unrunnable test into SKIPPED if the true cause is a broken dependency; both situations must be reported separately.

### Execution Status vs. Diagnostic Labels

Several attributes are often confused with execution status:

- **FLAKY** describes instability across multiple attempts or equivalent runs. It is usually a diagnostic label or historical metric, not a terminal status replacing PASSED or FAILED.
- **QUARANTINED** indicates the test is isolated from part of the pipeline per policy. It is a governance status of the test case or suite config, not a statement of the current attempt's outcome.
- **HIGH RISK**, **OWNER MISSING**, or **KNOWN ISSUE** are labels for prioritization and management.
- **SEVERITY** and **PRIORITY** describe defect impact and handling order, not test execution status.

For instance, a test may have a current outcome of PASSED, a historical label of FLAKY, and a governance state of QUARANTINED. Those three pieces of information answer three distinct questions: how the current run went, whether history is stable, and whether the test is permitted in mandatory pipeline gates.

## 3. State Transition Model

Statuses should reflect real events. A common flow starts at NOT RUN, moves to QUEUED, then RUNNING, and ends in a terminal status.

~~~mermaid
stateDiagram-v2
    [*] --> NOT_RUN
    NOT_RUN --> QUEUED: scheduled
    QUEUED --> RUNNING: worker picks up test
    QUEUED --> SKIPPED: excluded by rule
    QUEUED --> BLOCKED: missing run precondition
    QUEUED --> CANCELLED: cancelled before running
    RUNNING --> PASSED: assertions pass
    RUNNING --> FAILED: assertions fail
    RUNNING --> TIMED_OUT: time limit exceeded
    RUNNING --> ERROR: runner or harness error
    RUNNING --> BLOCKED: dependency becomes unresponsive
    RUNNING --> CANCELLED: stopped
    PASSED --> QUEUED: new attempt created per policy
    FAILED --> QUEUED: recorded retry
    TIMED_OUT --> QUEUED: recorded retry
    ERROR --> QUEUED: retry after resolving technical condition
~~~

This diagram illustrates common transitions, not rigid rules for every tool. The team must define which transitions are allowed in its own system. An invalid transition must be rejected or logged as a controlled data correction operation.

Important principles:

1. A test transitions to RUNNING only when a worker or executor actually picks up the task.
2. A test transitions to a terminal status only upon a completion event or a documented operational decision.
3. A finished test must not silently revert to RUNNING; a new trial must get a new attempt ID.
4. Every transition must store prior status, new status, timestamp, and actor.
5. If statuses arrive late or events duplicate, the system must handle them idempotently to avoid double-counting.
6. Manual overrides must record actor, reason, and before/after history.

For manual tests, testers can update statuses through the UI. For automated tests, runners or pipeline orchestrators emit events. Regardless of source, status definitions and transition rules must stay consistent.

## 4. Tracking Status per Attempt

A test may be rerun due to retries, retesting after fixes, or running on another configuration. Storing only a single status cell loses critical history.

Example of a test with two attempts:

| Test ID | Attempt | Result | Time | Notes |
|---|---:|---|---|---|
| ORD-014 | 1 | FAILED | 09:12 | API returned unexpected error code |
| ORD-014 | 2 | PASSED | 09:16 | Rerun after inventory service stabilized |

At the attempt level, the first remains FAILED and the second is PASSED. At the execution level, the final result may be PASSED per retry policy while carrying a FLAKY or RETRIED label to signal reliability needing review.

Do not delete or overwrite the first attempt when retrying. If a report displays only the final PASSED, readers may falsely conclude the test was stable from the start.

An attempt record should store at least:

- Attempt ID and Test ID.
- Test run ID and suite ID.
- Attempt sequence number.
- Status and start/end timestamps.
- Worker, agent, or executor.
- Build, environment, and applied configuration.
- Reason for retry or cancellation, if any.
- Assertion results, logs, traces, and evidence links.
- Error code or failure category assigned after investigation.

The execution level holds the aggregated result of attempts within the same test run. The test case level holds definitions and history across multiple runs. Separating these three levels distinguishes the current run's result from long-term test stability.

## 5. Result Aggregation Rules with Retries

Retries require clear policies so the final status is not distorted. For example:

- If the first attempt PASSED, execution can finish PASSED.
- If the first attempt FAILED and a subsequent attempt PASSED, execution can finish PASSED accompanied by retry info and a label flagging stability investigation.
- If all valid attempts FAILED, execution finishes FAILED.
- If an attempt ends due to a runner error, the team decides retries per infrastructure policy; the ERROR outcome must remain in history.
- If a test is BLOCKED by a dependency, do not endlessly auto-retry while the condition has not changed.
- If the run is cancelled, active attempts must be marked CANCELLED or the tool's equivalent cancellation status.

Another example:

| Test | Attempt 1 | Attempt 2 | Execution result | Assessment |
|---|---|---|---|---|
| AUTH-001 | PASSED | — | PASSED | Completed normally |
| AUTH-002 | FAILED | PASSED | PASSED + RETRIED | Sign of instability |
| AUTH-003 | FAILED | FAILED | FAILED | Needs defect or test investigation |
| AUTH-004 | ERROR | ERROR | ERROR | Needs runner or environment fix |
| AUTH-005 | BLOCKED | — | BLOCKED | Dependency not ready |

Do not configure arbitrary retry counts just to "turn the pipeline green." Retries are only appropriate when purposeful, bounded, recorded in history, and not hiding product bugs. For critical tests, a successful retry after failure still needs to be surfaced so owners can assess risk.

## 6. Computing Progress from Actual Statuses

Progress must be calculated over a defined test set. Before running, the team must lock planned scope or record every scope change. If the denominator keeps expanding or shrinking without history, progress charts become misleading.

Suppose a test run has 100 tests in scope:

| Status | Count |
|---|---:|
| PASSED | 58 |
| FAILED | 7 |
| RUNNING | 10 |
| QUEUED | 15 |
| BLOCKED | 4 |
| SKIPPED | 3 |
| NOT RUN | 3 |
| **Total** | **100** |

If BLOCKED and SKIPPED are concluded for this run, the number of tests in terminal statuses is 58 + 7 + 4 + 3 = 72. Status-based completion progress is 72%. Of those, only 65 tests evaluated product outcomes in this example (58 PASSED and 7 FAILED). The four BLOCKED and three SKIPPED tests were handled operationally but are not passing tests.

Metrics should be presented separately:

**Completion rate**

\[
\text{Completion} =
\frac{\text{Tests in terminal status}}
{\text{Total tests in scope}}
\times 100\%
\]

**Execution coverage**

\[
\text{Execution coverage} =
\frac{\text{Tests that actually started an attempt}}
{\text{Total tests in scope}}
\times 100\%
\]

**Pass rate over evaluated results**

\[
\text{Pass rate} =
\frac{\text{PASSED executions}}
{\text{PASSED + FAILED executions}}
\times 100\%
\]

In the example, completion is 72%. Seventy-five tests have started an attempt (58 PASSED, 7 FAILED, and 10 RUNNING), so execution coverage is 75%. Among them, 65 tests have evaluated PASS or FAIL results; pass rate is \(58 / (58 + 7) \times 100\% \approx 89.2\%\). These figures answer different questions and must not be substituted for one another.

If an organization decides to include TIMED OUT in the pass rate denominator, publish that rule and apply it consistently. BLOCKED, SKIPPED, CANCELLED, NOT RUN, and ERROR must be shown separately so viewers understand the unevaluated scope. In some systems, ERROR may be classified as infrastructure failure and excluded from the product evaluation denominator; that decision must be explicitly stated in the metric definition.

### Never Change the Denominator Silently

When tests are added, dropped, or excluded from scope, save a scope-change event with reason, decision maker, and timestamp. Two figures can be displayed:

- **Initial scope:** test set approved prior to execution.
- **Current scope:** test set after recorded changes.

When comparing across runs, state clearly whether initial scope or current scope is used. Dropping a hard or outdated test may be a valid decision, but its trace must never vanish from the report.

## 7. What Should a Progress Board Show?

A useful tracking board should let viewers quickly answer: which tests are running, which failed, which are blocked, who owns them, and where the evidence is.

Recommended fields:

| Field | Purpose |
|---|---|
| Test ID and name | Identify the test and clarify functionality |
| Suite or group | View progress by scope |
| Current status | Reflect the latest actual status |
| Current attempt | Show how many times the test has been tried |
| Owner / worker | Identify the point of contact |
| Updated timestamp | Judge whether data is fresh |
| Duration | Spot slow or timing-out tests |
| Environment / build | Identify result context |
| BLOCKED / ERROR reason | Know which condition is blocking |
| Linked defect | Track product bug handling |
| Evidence | Open logs, screenshots, traces, or reports |
| Additional labels | RETRIED, FLAKY, QUARANTINED, or risk level |

Viewers should be able to filter by status, suite, owner, risk level, time, and defect. Grouping by suite or component helps spot an area experiencing concentrated failures or blocks.

Example table:

| Test ID | Feature | Status | Attempt | Owner | Last updated |
|---|---|---|---:|---|---|
| AUTH-001 | Valid login | PASSED | 1 | QA A | 09:10 |
| AUTH-002 | Invalid password login | FAILED | 1 | QA A | 09:12 |
| ORD-014 | Create valid order | RUNNING | 2 | Worker 03 | 09:16 |
| ORD-015 | Create order exceeding stock | BLOCKED | 0 | QA B | 09:14 |
| PAY-006 | Sandbox payment | QUEUED | 0 | Worker 02 | 09:15 |
| PROF-003 | Update profile | SKIPPED | 0 | QA C | 09:11 |

The table above is a point-in-time snapshot. As data changes, the board must update from the event source or authoritative state store. Users should never have to guess whether a RUNNING test is hung or the data simply has not refreshed.

## 8. From Events to Displayed Status

A reliable operational pattern is storing status-change events and then constructing current status from the latest valid event. For example:

- test.scheduled: test enters scope and queue.
- test.started: worker begins attempt.
- test.progress: runner sends progress updates if supported by the tool.
- test.passed: attempt meets expected conditions.
- test.failed: attempt fails assertions.
- test.blocked: unable to run due to preconditions.
- test.skipped: test excluded by rule.
- test.timed_out: attempt time limit expired.
- test.error: runner or harness encountered an error.
- test.cancelled: attempt or execution cancelled.

Each event should carry test run ID, test ID, attempt ID, sequence or version, occurrence timestamp, emitting source, and necessary payload. Example:

~~~json
{
  "event_id": "evt-8f21",
  "event_type": "test.failed",
  "run_id": "run-2026-12-11-004",
  "test_id": "ORD-014",
  "attempt_id": "ORD-014-attempt-1",
  "sequence": 12,
  "occurred_at": "2026-12-11T09:12:35+07:00",
  "actor": "worker-03",
  "reason_code": "ASSERTION_MISMATCH",
  "evidence": [
    "reports/run-004/ORD-014/attempt-1/trace.json"
  ]
}
~~~

This is an illustrative payload structure. Field names and time formats must be standardized in the actual system. Timestamps should be stored in UTC or with timezone offsets and rendered in the viewer's timezone.

The event store maintains an immutable history or controlled correction mechanism. The current-status table serves as a projection for fast queries. When events arrive late or duplicated, the processor must check event ID, attempt ID, and sequence order to avoid regressing statuses or double-incrementing counters.

For example: a runner sends test.passed after an attempt was already marked CANCELLED because an operator aborted the run. The system must decide which event is valid based on ordering and cancellation policy, rather than letting the later arrival silently overwrite status. Late events should still be stored for investigation, without silently altering locked outcomes.

## 9. Distinguishing Test Status from Test Run Status

A test run wraps many tests. It has its own lifecycle, for example:

| Test run status | Meaning |
|---|---|
| CREATED | Run created, not yet prepared |
| PREPARING | Preparing environment, data, and configuration |
| RUNNING | Tests are executing or still waiting to be processed |
| COMPLETED | Scope finished per criteria with no error outcomes to report |
| COMPLETED WITH ISSUES | Finished, but has FAILED, TIMED OUT, ERROR, or unresolved risks |
| BLOCKED | Run cannot continue due to shared conditions |
| CANCELLED | Run cancelled per documented decision |
| ERROR | Run orchestrator or infrastructure hit a critical failure |

Run status names vary by tool. What matters is defining the aggregation rule. For example, a run should not transition to COMPLETED simply because all tests exited RUNNING if NOT RUN or QUEUED tests remain. A run finishes only when the scope has been processed per agreed rules, or when an explicit decision marks remaining items cancelled, blocked, or excluded.

A single FAILED test does not necessarily halt the run immediately. If policy allows continuing, independent tests can still run to collect more evidence. Conversely, a shared condition such as an unready environment can push many tests to BLOCKED and the run itself to BLOCKED.

Reports should display both run status and test status distribution simultaneously. Showing only "Run: COMPLETED WITH ISSUES" does not reveal how many tests failed, were blocked, or never ran.

## 10. Tracking Dependencies and BLOCKED Status

A test may depend on the outcome of another test or preparation step. For example, refund testing requires a paid transaction. If transaction creation has not finished, the refund test may be QUEUED or BLOCKED depending on orchestration design.

Distinguish clearly:

- **QUEUED:** test is eligible to run but waiting for resources or a queue slot.
- **BLOCKED:** test is not yet eligible to run because a dependency or precondition is unmet.
- **NOT RUN:** test is not yet scheduled or queued.

A BLOCKED reason should include a classification code and dependency information. Example:

| Test | Status | Reason | Dependency |
|---|---|---|---|
| PAY-012 | BLOCKED | No payment transaction exists yet | PAY-004 |
| INV-008 | BLOCKED | Inventory service not healthy | Inventory API |
| AUTH-020 | QUEUED | Waiting for worker | Worker pool |
| PROF-005 | NOT RUN | Execution phase not reached yet | — |

When conditions recover, the system can reschedule BLOCKED tests via a new event. History must show block duration, cause, resolution time, and transition count. Do not leave tests BLOCKED indefinitely without an owner or review time.

If one test is blocked by another, show the dependency link so the coordinator knows which tests fixing the upstream test will unblock. However, do not mark a dependent test as FAILED solely because the upstream test failed; that outcome does not prove the dependent test's own behavior is wrong.

## 11. Detecting Long-Running, Hung, or Stale Tests

A test staying RUNNING for a long time could be processing normally, hung, waiting on a service, or running on a disconnected runner. The RUNNING status alone cannot distinguish these cases.

Track the following:

- Start time and elapsed execution duration.
- Expected maximum duration or configured timeout.
- Heartbeat or latest progress update.
- Worker status and connection to the orchestrator.
- Logs, traces, or current step if provided by the runner.
- Historical runtime of similar tests.

Alert thresholds can be set using historical runtime percentiles rather than a single fixed number for all tests. For example, if a test normally finishes in a few seconds but has run several times longer than its 95th percentile, the system can attach a LONG RUNNING label and request inspection. This label does not automatically change the test status to FAILED.

If heartbeats drop, the system should enter an intermediate monitoring state such as SUSPECTED STALE or raise a warning, then verify the worker before concluding ERROR or CANCELLED. Avoid terminating an attempt simply because a network update packet was delayed.

Timeouts must fit the test's purpose. Too short a timeout creates false failures; too long a timeout slows the pipeline and ties up workers unnecessarily. Each timeout must record the applied threshold so you can explain why an attempt terminated.

## 12. Tracking Flaky Tests and Post-Retry Results

Flaky tests must be identified through history, not just the status of a single attempt. Signs include:

- Same build and configuration, yet PASS/FAIL outcomes alternate.
- Test frequently fails on the first attempt and succeeds on retry.
- Failures cluster during periods of high environment load.
- Results vary with execution order or concurrency level.
- Test relies on uncontrolled data, clocks, or external services.

Track flaky rates by time window, test ID, suite, environment, and runner type. A test labeled FLAKY still needs a concrete execution status in the current run. For instance, execution may be PASSED after retry while history still reflects low reliability.

When a dashboard displays "PASSED (2 attempts)" or "PASSED, retried," viewers understand the test passed at the end despite an earlier failure. If release policy requires zero retries for critical tests, the system can flag this result for review or disqualify automatic release.

## 13. Designing Dashboards and Alerts

Dashboards should serve different roles while reading from the same status source.

**QA and test engineers** need to inspect individual tests, attempts, evidence, failures, and owners to investigate quickly.

**Developers** need to filter by component, commit, pull request, and defect to identify which change caused a failure.

**Release owners** need to see completed scope, PASS rate, critical bugs, blocked tests, unexecuted tests, and remaining risks.

**Platform or DevOps** need visibility into workers, queues, runtimes, runner errors, environments, and resource utilization trends.

Useful dashboard panels typically include:

1. Run summary: ID, build, environment, duration, and overall status.
2. Status distribution: counts and percentages for each status.
3. Test list: current status, attempt, owner, and last updated timestamp.
4. Attention-needed tests: FAILED, BLOCKED, ERROR, TIMED OUT, and abnormally long RUNNING tests.
5. Progress by suite or component.
6. Trends: execution duration, flaky rate, retry rate, and failure history.
7. Links to evidence and defects.

Alerts must map to actions. For example:

- FAILED on a test in a critical payment flow: notify the owner and link the defect or run.
- Prolonged BLOCKED state: trigger dependency or environment inspection.
- Worker heartbeat lost: route alert to runner operators.
- Rising retry rate: open suite stability investigation.
- NOT RUN tests remaining close to release deadline: clearly highlight scope lacking evidence.

Do not fire alerts for every status transition if it causes notification fatigue. Group events, set thresholds, and prioritize by risk. Even so, the dashboard must preserve full history for later investigation.

## 14. Integrating with CI/CD

In CI/CD, test statuses are typically updated automatically by test runners, job orchestrators, and reporting systems. Pipelines must preserve links across jobs, test runs, test cases, attempts, and artifacts.

A general flow:

~~~mermaid
flowchart TD
    A["Commit or release event"] --> B["Create test run and lock scope"]
    B --> C["Prepare environment and data"]
    C --> D{"Preflight passed?"}
    D -- "No" --> E["Record BLOCKED or ERROR"]
    D -- "Yes" --> F["Schedule tests"]
    F --> G["Worker picks up test"]
    G --> H["Emit start and result events"]
    H --> I["Update status of each test"]
    I --> J["Aggregate dashboard and reports"]
    J --> K{"Release criteria met?"}
    K -- "Yes" --> L["Allow next stage"]
    K -- "No" --> M["Hold and route for handling"]
~~~

Control points to enforce:

- Every test run has a unique ID tied to commit/build.
- Runners emit events with attempt ID and sequence to distinguish retries.
- Jobs store reports even when failing or cancelled.
- Pipelines do not treat a job exit as all tests PASSED if any tests were skipped or unexecuted.
- Release-blocking rules are predefined, e.g., mandatory tests must be PASSED and no unresolved critical bugs exist.
- Runner failures and product failures are separated to route to the right team.
- Late, duplicate, or disconnected events are handled in a controlled manner.
- Dashboards show last updated timestamp and data source.

Example aggregated result payload:

~~~json
{
  "run_id": "run-2026-12-11-004",
  "scope": {
    "planned": 100,
    "scope_version": 3
  },
  "counts": {
    "passed": 58,
    "failed": 7,
    "running": 10,
    "queued": 15,
    "blocked": 4,
    "skipped": 3,
    "not_run": 3
  },
  "updated_at": "2026-12-11T09:17:00+07:00"
}
~~~

This is illustrative data. In real systems, counts must be computed from canonical test-execution statuses, not by directly summing attempts as if each attempt were a separate test.

## 15. Status Update Workflow for Manual Tests

Not every test is run by automation. For manual tests, testers must update status promptly upon key events and attach evidence.

A simple workflow:

1. Accept assigned test and check preconditions.
2. Transition to RUNNING when execution actually starts.
3. Record observed results, steps executed, and data used.
4. Transition to PASSED or FAILED upon completing evaluation.
5. If unable to continue, select BLOCKED and specify the blocking condition.
6. If intentionally omitted, select SKIPPED and record reason, decision maker, or applied rule.
7. Attach screenshots, logs, videos, or relevant defect links.
8. If retesting after a bug fix, create a new attempt and link to the defect or prior run.

Testers should not select PASSED merely because no error was seen in one step if mandatory steps remain unexecuted. If pausing mid-way, status must reflect that the test is incomplete per team convention.

For manual tests, the system should store updater identity and timestamp. If someone modifies a status after completion, store reason and history so reports retain auditability.

## 16. Example: Tracking Regression for an Order Flow

Suppose a team tests a change in the order flow using 12 tests. At the time of viewing the dashboard:

| Group | Test | Status |
|---|---|---|
| Login | AUTH-001 | PASSED |
| Login | AUTH-002 | PASSED |
| Catalog | CAT-004 | PASSED |
| Order creation | ORD-010 | PASSED |
| Order creation | ORD-011 | FAILED |
| Order creation | ORD-012 | RUNNING |
| Order creation | ORD-013 | QUEUED |
| Inventory | INV-005 | BLOCKED |
| Inventory | INV-006 | BLOCKED |
| Payment | PAY-003 | PASSED |
| Payment | PAY-004 | SKIPPED |
| Profile | PROF-002 | NOT RUN |

From this table, the team can see:

- 5 PASSED tests and 1 FAILED test have evaluated results.
- 1 test is RUNNING and 1 test is QUEUED.
- 2 tests are BLOCKED due to unready inventory conditions.
- 1 test is SKIPPED per a documented decision.
- 1 test has not run yet.

Completion progress is 9/12 if BLOCKED and SKIPPED are locked as terminal statuses for the run. The PASS rate among evaluated tests is 5/6. These two figures are not interchangeable: the team has resolved statuses for 9 tests, yet only 6 tests have undergone PASS/FAIL evaluation.

ORD-011 needs investigation and linking to a defect if evidence confirms a product bug. INV-005 and INV-006 need an owner to restore the inventory service; once recovered, the team can requeue them via a new attempt or new scheduling event per policy. ORD-012 and ORD-013 still need monitoring. PROF-002 must be checked to see whether it falls in mandatory scope before closing the run.

If the team displays only "75% complete" without status distribution, the release owner cannot tell whether the remaining 25% consists of running tests, blocked tests, or tests that have not started. Status distribution enables concrete action.

## 17. Common Mistakes in Progress Tracking

**Counting every non-NOT RUN status as complete:** QUEUED and RUNNING are still in progress. Define the terminal status set and compute completion from that set.

**Treating BLOCKED or SKIPPED as PASS:** neither status proves product behavior meets requirements. Report them separately.

**Overwriting old attempts on retry:** erases failure history. Create a new attempt and preserve results of each trial.

**Using suite status in place of per-test status:** obscures which specific test failed or was blocked. Store granular statuses and aggregate only at the reporting layer.

**Leaving tests RUNNING indefinitely:** dashboards cannot distinguish abnormally slow tests from disconnected runners. Monitor duration, heartbeats, and timeouts.

**Changing scope without saving history:** skews denominators and makes progress percentages incomparable. Version scope and record reasons for changes.

**Updating status manually without a reason:** leaves viewers unaware of who changed the outcome and why. Store actor, timestamp, and reason.

**Receiving duplicate or out-of-order events:** can double-increment counters or regress statuses. Require event ID, attempt ID, sequence, and idempotent processing.

**Showing only overall percentages:** hides which suite, environment, or worker holds the bottleneck. Provide status distribution and group filters.

**Treating PASSED after retry as completely stable:** hides flaky tests. Preserve attempt history and display RETRIED or FLAKY labels.

## 18. Status Tracking Implementation Checklist

**Before the Test Run**

- [ ] Lock test scope and save scope version.
- [ ] Agree on meanings of each status and termination rules.
- [ ] Define policies for retries, timeouts, cancellations, and dependency handling.
- [ ] Assign test ID, run ID, and attempt ID generation mechanism.
- [ ] Verify runner, workers, dashboard, and evidence storage.
- [ ] Assign owners for critical tests and shared dependencies.

**During the Test Run**

- [ ] Update status when actual events occur.
- [ ] Record timestamp, actor, and attempt for every status transition.
- [ ] Preserve history of all retries.
- [ ] Monitor long-RUNNING tests, heartbeats, and workers.
- [ ] Explicitly record reasons for BLOCKED, SKIPPED, ERROR, and CANCELLED.
- [ ] Display the dashboard's last updated timestamp.
- [ ] Verify test counts across statuses match the scope.

**At Closure**

- [ ] Confirm no tests remain in unplanned non-terminal statuses.
- [ ] Summarize completion, execution coverage, and pass rate per published definitions.
- [ ] Report FAILED, BLOCKED, SKIPPED, ERROR, and TIMED OUT separately.
- [ ] Link defects, evidence, and attempts.
- [ ] Save result snapshots and event history.
- [ ] Clearly document untested parts and remaining risks.
- [ ] Confirm test run status aligns with individual test statuses.

## 19. Principles to Maintain

Progress tracking by actual status must rest on these principles:

1. **Defined statuses:** every member shares the same understanding of PASS, FAIL, BLOCKED, SKIPPED, and other statuses.
2. **Evidenced statuses:** results are tied to attempt, timestamp, environment, and artifacts.
3. **No lost history:** retries and status adjustments always leave a trail.
4. **Clear progress denominator:** test scope is defined and every change is logged.
5. **Unambiguous metrics:** completion, execution coverage, and pass rate are presented separately.
6. **Explainable aggregation:** run status derives from test statuses via transparent rules.
7. **Reliable updates:** duplicate, late, or out-of-order events do not corrupt state.
8. **Clear accountability:** failed tests, blocked tests, disconnected runners, and anomalous states all have designated handlers.

When every test reflects its true current status and preserves transition history, the team knows what is done, what is running, and what needs intervention. Progress then becomes operational evidence for coordinating testing, managing defects, organizing regression, and evaluating release readiness.

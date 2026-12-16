# Distinguishing Complete Results from Interrupted-Run Reports

A test report is meaningful only when readers know which scope was executed, which scope was omitted, and under what conditions results were finalized. In CI/CD, a test run may finish normally after all tests run, or stop mid-way due to timeouts, disconnected runners, infrastructure failures, fail-fast rules, or operator cancellation. Both scenarios can emit reports, yet the completeness of their evidence differs dramatically.

Never equate pipeline termination status with test outcomes. A run may complete while containing failing tests. An interrupted run may contain many passing tests and several failing tests, while lacking data for the remainder. Successfully generating a report file does not prove the entire test matrix executed.

This lesson explains how to distinguish complete results from interrupted-run reports, how to model statuses, calculate coverage, preserve partial results, handle retries/resumes, and communicate conclusion limits in reports.

## 1. Concepts to Distinguish

| Concept | Meaning |
| --- | --- |
| Test run | One execution instance with a defined run ID, scope, configuration, and environment |
| Test suite | A group of tests selected for execution within a run |
| Test case | A specific verification unit |
| Attempt | One execution try of a test case or shard; multiple attempts may exist due to retries |
| Execution status | Operational execution state of a run, suite, shard, or test |
| Test outcome | Evaluation result of an executed test, such as pass or fail |
| Report | Consolidated record of statuses, outcomes, metadata, and evidence |
| Artifact | Logs, screenshots, traces, videos, XML/JSON reports, and evidence files |

One run can span multiple suites; each suite contains multiple test cases; each test case can have one or more attempts. Reports must keep these tiers distinct to prevent double counting or false inferences.

## 2. What Is a Complete Result?

A complete result provides full data covering the entire scope established prior to the run. To consider a run execution-complete, verify:

- Expected test scope was locked and traces to a suite version or manifest.
- Every in-scope test case holds a valid terminal status, or was excluded per a pre-defined policy.
- No tests, shards, or workers remain in `RUNNING` or `QUEUED` state unhandled.
- Skipped tests carry explicit reasons and applicable rules.
- Retry outcomes are aggregated per policy without double-counting attempts.
- Metadata for commit, configuration, environment, and execution window suffice for interpretation.
- Required reports and artifacts are collected, or missing parts are explicitly noted.

Completeness does not mean all tests passed. A run with 95 passing tests and 5 failing tests can still be `COMPLETED` if the full scope executed and outcomes finalized. In that case, the run finished with test failures—e.g., `COMPLETED_WITH_FAILURES`.

## 3. What Is an Interrupted-Run Report?

An interrupted-run report reflects system state at the moment execution halted or could not continue. It may contain valid outcomes for tests that finished prior to interruption alongside partial data for in-flight tests, yet it does not represent the entire planned scope.

Common causes include pipeline timeouts, disconnected runners or containers, failing databases/browser grids/dependencies, operator cancellations, fail-fast stopping remaining tests, mid-run deployment shifts, out-of-memory/resource kills, or collectors stopping ingestion.

Interrupted runs should still produce reports. Reports preserve what was already observed, highlight unexecuted scope, and supply evidence for triage or resumption decisions. Statuses must explicitly state `PARTIAL`, `INTERRUPTED`, `CANCELLED`, or policy equivalents.

## 4. Three Status Layers

Do not overload a single `status` field for every meaning. Separate at least three layers: run status for the whole run; execution status per suite, shard, or test case; and test outcome for the verdict of executed tests.

### Reference Run Statuses

| Run Status | Meaning |
| --- | --- |
| PLANNED | Run created but not yet started |
| RUNNING | Currently executing |
| COMPLETED | Entire scope holds valid terminal statuses |
| COMPLETED_WITH_FAILURES | Entire scope finished, but test failures/errors exist |
| PARTIAL | Results exist, though portions remain unfinished |
| INTERRUPTED | Execution disrupted by an incident or abnormal stop |
| CANCELLED | Run stopped by user request or policy |
| BLOCKED | Could not start or continue due to prerequisites |
| INFRA_ERROR | Infrastructure prevented execution or result collection |

### Reference Execution Statuses

| Execution Status | Meaning |
| --- | --- |
| NOT_SCHEDULED | Not yet dispatched to a worker |
| QUEUED | Waiting for a worker or resources |
| RUNNING | Started, no final result yet |
| COMPLETED | Finished with an outcome |
| TIMED_OUT | Exceeded deadline |
| CANCELLED | Cancelled |
| LOST | Heartbeat lost or worker status unknown |
| BLOCKED | Unmet conditions prevented running |
| SKIPPED | Not run per reasoned policy |

### Reference Test Outcomes

| Outcome | Meaning |
| --- | --- |
| PASSED | Assertions and test conditions met |
| FAILED | Test ran, but results deviated from expectations |
| ERROR | Test could not finish due to exception or harness/setup error |
| SKIPPED | Test excluded from execution per condition or policy |
| ABORTED | Test started, then aborted before a final outcome |
| UNKNOWN | Insufficient data to determine an outcome |

Example: run status may be `INTERRUPTED`, one test case has outcome `PASSED`, another `FAILED`, an in-flight test has execution status `ABORTED`, and unscheduled tests are `NOT_SCHEDULED`. This describes reality far more accurately than a blanket `FAIL` label.

## 5. Partial Result Matrix Example

Suppose a suite has 100 in-scope test cases:

| State at Freeze Time | Count |
| --- | ---: |
| PASSED | 68 |
| FAILED | 5 |
| ERROR | 2 |
| SKIPPED by policy | 5 |
| RUNNING/ABORTED/UNKNOWN | 3 |
| NOT_SCHEDULED | 17 |
| **Total** | **100** |

In this example, 75 tests reached terminal outcomes (68 pass, 5 fail, 2 error), 5 tests were validly skipped, and 20 tests lack final outcomes or never ran. Reports cannot label this a complete result across all 100 tests.

If policy places the 5 `SKIPPED` tests outside mandatory scope, reports must state that explicitly. Never quietly drop them from the denominator once the run has begun.

## 6. Calculating Coverage and Pass Rates Properly

Coverage and pass rate answer two distinct questions. Execution coverage indicates what fraction of in-scope tests reached a final outcome:

~~~text
Execution coverage =
    Tests with final outcome / Planned in-scope tests * 100
~~~

In the example above, if 75 tests out of 100 in-scope tests have final outcomes, coverage is 75%.

Pass rate must specify its denominator. A common formula divides passing tests by tests with `PASSED` or `FAILED` outcomes; some systems include `ERROR` in the evaluation denominator. Define the policy and document it explicitly.

~~~text
Pass rate (completed assertions) =
    Passed / (Passed + Failed) * 100
~~~

Under this formula, pass rate is `68 / (68 + 5) = 93.15%`. Including the 2 `ERROR` results in the denominator yields `68 / 75 = 90.67%`. Reports must publish the formula in use.

Never present 93.15% as the whole suite's pass rate when only 75/100 tests have final outcomes. State clearly that pass rate covers only tests with assertion outcomes and execution coverage is 75%.

`SKIPPED` can be a valid outcome under defined conditions; `NOT_SCHEDULED` denotes tests that never ran. Their meanings differ and must not be merged.

## 7. Interruption Timing and Cause

An interrupted-run report must capture `run_id`, `report_revision`, `started_at`, `interrupted_at`, `closed_at`, `close_reason`, and the event origin. Also record commit/build version, test suite version, environment, configuration, matrix snapshot, last heartbeat worker, in-flight tests/shards, and artifacts gathered before stopping.

Possible `close_reason` values include `TIMEOUT`, `USER_CANCELLED`, `RUNNER_LOST`, `INFRASTRUCTURE_FAILURE`, `FAIL_FAST`, `RESOURCE_EXHAUSTED`, or `COLLECTOR_FAILURE`.

Never infer cause solely from a missing report. If undetermined, record `UNKNOWN` and list missing evidence. A lost worker heartbeat does not prove a test assertion failed.

## 8. Preserving Partial Results

When a run is interrupted, preserve outcomes already completed beforehand. Do not delete reports, overwrite passing tests as `UNKNOWN`, or relabel unrun tests as `SKIPPED` merely to tidy up the report.

- Preserve terminal outcomes of completed tests.
- For in-flight tests, record `ABORTED`/`UNKNOWN` or appropriate execution status; never fabricate pass/fail.
- For unstarted tests, record `NOT_SCHEDULED`.
- For blocked tests, record `BLOCKED` and reason codes.
- For partially written artifacts, flag them as partial artifacts.
- Record the last update timestamp and report revision.
- Preserve raw reports so aggregation can be audited later.

If the collector stops responding, distinguish unexecuted tests from tests that may have run without collected reports. Without evidence, use `UNKNOWN`/`LOST` and avoid guessing.

## 9. Retries and Selecting the Final Result

Retries generate multiple attempts for the same test case. Reports must retain attempt history and select one primary outcome per retry policy.

| Test | Attempt 1 | Attempt 2 | Aggregated Outcome |
| --- | --- | --- | --- |
| T-014 | FAILED | PASSED | PASSED_AFTER_RETRY or FLAKY per policy |
| T-015 | TIMED_OUT | PASSED | PASSED_AFTER_RETRY; preserve timeout history |
| T-016 | PASSED | No retry | PASSED |
| T-017 | RUNNER_LOST | No retry | UNKNOWN/INTERRUPTED |

Do not sum test counts across all attempts as if they were distinct test cases. When a retry reruns the entire suite, earlier and later attempts may hold overlapping tests. Aggregators must apply test ID, attempt ID, and selection policies.

If a test fails and then passes on retry, never delete the initial failure. That history reveals flaky tests, environment instability, or timing bugs. Reports should distinguish `PASSED`, `PASSED_AFTER_RETRY`, `FLAKY`, `FAILED`, and `INCOMPLETE` per project definitions.

## 10. Distinguishing Resume from Rerun

Resume continues an interrupted run from saved checkpoints or state. Rerun creates a fresh execution, typically re-running all or part of the scope.

| Characteristic | Resume | Rerun |
| --- | --- | --- |
| Run identity | Usually keeps original run ID with segment/resume ID | Creates new run ID, may reference parent run |
| Completed tests | Keeps results if checkpoints are trustworthy and environment unchanged | May re-execute per selected scope |
| Unexecuted tests | Continues from remaining gap | Scheduled in the new run |
| Environment | Must verify compatibility remains intact | May provision a fresh environment |
| Objective | Finish missing portion | Re-verify or reproduce full/subset scope |

Never resume blindly if commits, data, schemas, feature flags, or environments changed. When input conditions differ, old and new results do not belong to the same trial. Create a new run or clearly flag segments with differing environment fingerprints.

Safe checkpoints must persist durably once a test reaches a terminal outcome, bound to run ID, suite version, commit, environment fingerprint, stable test ID, and attempt ID. Never write `COMPLETED` before minimum artifacts are persisted. If tests produce external side effects outside checkpoints, resuming may replay operations; use idempotency keys or appropriate cleanup/compensation.

## 11. Interim Reports and Final Reports

Interim reports are emitted while a run is active. They require a snapshot timestamp and status `RUNNING`/`IN_PROGRESS`; numbers will shift as tests continue completing. Contents should include planned scope, suite/matrix version, pass/fail/error/skipped counts, queued/running/not-scheduled counts, coverage, observed failures, active workers, and a notice that figures are preliminary.

Final reports are published once the run closes via completion or stop criteria. If interrupted, a final report can still be published, carrying status `PARTIAL`/`INTERRUPTED`/`CANCELLED` and explicitly listing unverified scope.

Never label a report `COMPLETE` solely because the pipeline halted. Pipeline halt is an orchestration event; completeness depends on test scope and terminal statuses across all parts.

## 12. Example Report When a Run Times Out

Suppose a regression suite has 80 test cases. The pipeline times out with data recorded for 50 tests:

| Status | Count |
| --- | ---: |
| PASSED | 43 |
| FAILED | 4 |
| ERROR | 3 |
| RUNNING at timeout | 2 |
| NOT_SCHEDULED | 28 |
| **Total** | **80** |

At close time, run status is `INTERRUPTED`, close reason is `TIMEOUT`, tests with final outcome equal `50/80 = 62.5%`, and pass rate over `PASSED + FAILED` is `43/47 = 91.49%`. There are 3 `ERROR`s, 2 tests running at timeout, and 28 unscheduled tests.

Valid conclusion: 4 tests failed within the executed subset; 3 errored; coverage reached only 62.5%. One cannot conclude the entire regression suite passed or failed at 91.49%. That rate applies solely to tests with assertion outcomes.

## 13. YAML Report Example

Machine-readable reports should capture summary, close reason, expected scope, per-test statuses, and attempt history. Example:

~~~yaml
run_id: regression-8421
report_revision: 3
run_status: INTERRUPTED
close_reason: TIMEOUT
started_at: 2026-12-11T02:00:00Z
interrupted_at: 2026-12-11T02:45:00Z
scope:
  suite: api-regression
  suite_version: commit-abc123
  planned_tests: 80
summary:
  passed: 43
  failed: 4
  errors: 3
  running_at_stop: 2
  not_scheduled: 28
  tests_with_final_outcome: 50
  execution_coverage_percent: 62.5
  pass_rate_denominator: passed-plus-failed
  pass_rate_percent: 91.49
limitations:
  - 28 tests were not scheduled before timeout
  - 2 tests were running when the run was interrupted
  - Pass rate applies only to tests with assertion outcomes
~~~

This illustrates structure, not a mandatory schema. Real reports must enumerate all tests or shards at your system's granularity rather than summaries alone. References must point to real artifacts; never invent placeholder paths.

## 14. Classifying Stop Causes and Test Failures

| Category | Example | How to Reflect |
| --- | --- | --- |
| Product/test failure | Wrong assertion, bad response, broken UI behavior | Test outcome `FAILED` |
| Test harness error | Setup/teardown exception, faulty fixture | `ERROR` |
| Environment failure | Browser node, DB, or service unavailable | `BLOCKED`/`ERROR`/`INFRA_ERROR` by level |
| Timeout | Test/job exceeded deadline | `TIMED_OUT` and close reason `TIMEOUT` |
| Runner loss | Worker lost heartbeat or reclaimed | `LOST`/`UNKNOWN` |
| User cancellation | Operator stopped the run | `CANCELLED` |
| Fail-fast | Pipeline stopped per policy after critical error | `INTERRUPTED`/`STOPPED_BY_POLICY` |
| Collector failure | Test may have run, but report uncollected | `UNKNOWN`/`REPORT_INCOMPLETE` |

Never collapse all categories into `FAILED`. Test failures reflect behavior under verification; infrastructure failures reflect execution or collection conditions falling short.

## 15. Consistency and Report Deduplication

CI may resend webhooks or collectors may receive reports multiple times. Aggregators must operate idempotently so test counts are never multiplied.

An identifying key can combine:

~~~text
run_id + suite_id + test_id + attempt_id + report_revision
~~~

If the same key arrives with an identical payload, ignore the duplicate delivery. If the same key arrives with a differing payload, log a conflict and preserve raw payloads for investigation. Never allow an older attempt's report to overwrite a newer attempt. Increment test counts only when an outcome is selected per policy. Record both report receipt timestamp and event emission timestamp.

Never rely solely on worker timestamps for ordering, as runner clocks can drift. Use attempt IDs, revisions, or coordinator-managed sequences.

## 16. Artifacts and Evidence on Interrupted Runs

Artifacts may be partially written—for example, unfinalized browser videos, unflushed XML reports, unexported traces, or logs truncated when processes were killed.

Reports should distinguish `COMPLETE` (artifact closed and verified), `PARTIAL` (has content, cut off mid-way), `MISSING` (expected artifact never created or collected), `CORRUPT` (artifact exists but unreadable/unparseable), and `UNKNOWN` (artifact state undetermined).

Collect at minimum console logs, application logs, raw test reports, screenshots/videos/traces if captured, worker logs, heartbeats, exit codes, environment manifests, commit, configuration, and timeout/cancellation/collector event timelines.

Never alter raw artifacts to make them appear complete. When building an aggregated report from partial artifacts, mark it as a derived report and keep links back to raw sources.

## 17. CI Gate Decisions When Runs Are Incomplete

| Condition | Reference Gate Result |
| --- | --- |
| Full scope completed, zero fail/error | `PASS` |
| Full scope completed, failures/errors present | `FAIL` |
| Run interrupted, insufficient coverage | `INCOMPLETE` or `INFRA_FAILURE` |
| Run canceled on request | `CANCELLED` |
| Subset of tests blocked by dependency | `BLOCKED`/`INCOMPLETE` |
| Report collector errored, outcomes unverifiable | `REPORT_INVALID` or `INCOMPLETE` |

Never convert `PARTIAL` into `PASS` solely because the executed subset had zero errors. Some pipelines may permit proceeding with independent steps; define those rules explicitly in risk policy.

If fail-fast stops a run after a critical defect, the gate may `FAIL` due to the confirmed defect while the report still records incomplete coverage. Gate result and report completeness are two independent properties.

## 18. Handling Workflow When a Run Is Interrupted

1. Lock a snapshot and record detection timestamp.
2. Capture run status, close reason, and worker states.
3. Reconcile expected test list against reported tests.
4. Preserve outcomes of completed tests.
5. Tag running, unstarted, or lost tests with accurate execution statuses.
6. Collect complete and partial artifacts; document completeness.
7. Compute coverage and pass rates with published denominators.
8. Decide whether resumption is viable or a fresh rerun is needed.
9. Publish a `PARTIAL`/`INTERRUPTED` report stating limitations.
10. After resume/rerun, publish a new revision or run linked back to the prior run.

Never delete an interrupted run's report after a passing rerun. The old report serves as incident evidence and helps spot flaky tests or infrastructure issues.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating pipeline stop as completed run | Report misses tests yet reads complete | Reconcile against planned scope |
| Treating unrun tests as passed or skipped | Inflated coverage | Use `NOT_SCHEDULED`/`UNKNOWN` |
| Merging run interruption with assertion failures | Blurs defects and infrastructure | Separate run status, execution status, outcome |
| Reporting pass rate only for executed slice | Readers mistake it for whole-suite pass rate | Publish coverage and denominator alongside pass rate |
| Deleting failed attempts after passing retry | Loses flaky indicators | Retain attempt history |
| Resuming after environment changed | Mixes outcomes from different conditions | Check environment fingerprint or start a new run |
| Counting every retry as a separate test | Inflates test counts | Select attempts per policy |
| Treating partial reports as complete raw reports | Decisions built on incomplete evidence | Mark artifact completeness |
| Omitting close reasons | Unknown why execution stopped | Record timeout/cancel/runner loss/infra reason |
| Duplicate reports inflating counts | Skewed aggregate metrics | Use idempotency keys and revisions |

## 20. Checklist for Separating Complete Results from Interrupted Reports

Before marking a run `COMPLETED`, verify:

- [ ] Test scope is locked with a version/snapshot.
- [ ] All in-scope tests hold final statuses or pre-defined policy exclusions.
- [ ] Zero tests/shards/workers remain `RUNNING`, `QUEUED`, or `LOST` unhandled.
- [ ] Test outcomes are separated from execution statuses.
- [ ] Retries are aggregated per policy without double counting.
- [ ] Coverage and pass rate display explicit formulas, numerators, and denominators.
- [ ] `SKIPPED`, `NOT_SCHEDULED`, `BLOCKED`, and `UNKNOWN` are separated.
- [ ] Artifacts are tagged `COMPLETE`/`PARTIAL`/`MISSING`/`CORRUPT`.
- [ ] Commit, suite version, environment, and config are recorded.
- [ ] If interrupted, close reason and interruption timestamp are saved.
- [ ] Reports document unexecuted parts and conclusion limits.
- [ ] CI gates never treat partial results as `PASS`.
- [ ] Resumes/reruns carry run/attempt identities and historical links.
- [ ] Raw reports and original evidence remain preserved.

Distinguishing complete results from interrupted-run reports is essential for accurately interpreting test quality and coverage. Complete results cover the entire committed scope with terminal statuses throughout; interrupted reports reflect only observations up to the stop point. By separating run status, execution status, and test outcome, publishing coverage/pass rates with proper denominators, preserving retry and artifact histories, and documenting close reasons, teams make evidence-based decisions rather than stretching partial data into sweeping conclusions.

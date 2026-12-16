# Aggregating Reports When Part of a Matrix Is Incomplete

A test run may be split into multiple parallel parts by browser, operating system, configuration, test group, data, tenant, or shard. When some parts have finished while others are still running, timed out, or awaiting a worker, the system must produce an aggregated report that accurately reflects state at the cutoff time. The report must show which parts have results, which do not, actual coverage, and which conclusions remain limited by missing data.

The difficulty in partial reporting is separating execution status from test outcomes. An unrun shard is not a passing shard; a running shard is not a failing shard; a shard with failing tests that completed is still an executed part. Collapsing these states into a single shared label can mislead readers into mistaking an incomplete matrix for a successful test run.

This article explains how to model a matrix, determine part-level statuses, calculate coverage, aggregate results in an information-preserving manner, and publish traceable interim or final reports.

## 1. Test Matrix and Units of Work

A test matrix describes the combinations that must be executed. Each matrix dimension represents a variable under test, such as:

- Browser and browser version.
- Operating system or container image.
- Viewport or device.
- Database engine/version.
- Locale, timezone, or feature flag.
- Test suite, test group, or package.
- Tenant, dataset, or integration configuration.

Cross-browser and viewport matrix example:

| Cell | Browser | Viewport | Test Group |
| --- | --- | --- | --- |
| C01 | Chrome | Desktop | Checkout |
| C02 | Chrome | Mobile | Checkout |
| C03 | Firefox | Desktop | Checkout |
| C04 | Firefox | Mobile | Checkout |
| C05 | Edge | Desktop | Checkout |
| C06 | Edge | Mobile | Checkout |

In this example there are six expected cells. A cell may run as its own shard/job or as part of a larger job. Clearly define the reporting unit: cell, shard, job, test class, or test case. Never mix these levels within the same count.

### Distinguishing Cell and Shard

- A cell is a configuration combination in the matrix that needs results.
- A shard is a work-partitioning unit for execution; one shard can process one or more cells.
- A job is a CI scheduling unit; one job can run one shard or multiple shards.
- A test case is a business or technical verification unit inside a cell.

If a job runs three cells, the job finishing does not mean all three cells finished. Reports should track status at the cell level before rolling up to shard/job/run levels.

## 2. Separating Execution Status from Test Outcomes

Execution status tells how far the work has progressed. Test outcomes tell what results the executed tests produced. These two concepts must be stored separately.

| Execution Status | Meaning | Has Final Test Results? |
| --- | --- | --- |
| PLANNED | Included in the matrix but not yet scheduled | No |
| QUEUED | Waiting for a worker or resources | No |
| RUNNING | Currently executing | No final results yet |
| COMPLETED | Finished normally with finalized results | Yes |
| FAILED_TO_START | Failed to initialize environment or worker | No, or setup error only |
| TIMED_OUT | Exceeded execution deadline | May have partial results |
| CANCELLED | Cancelled by request or pipeline | May have partial results |
| BLOCKED | Cannot run due to a dependency or prerequisite | No |
| SKIPPED | Excluded from the run per a documented policy | No |
| LOST | Lost heartbeat or worker status indeterminate | Indeterminate |

Test-case-level outcomes can be `PASSED`, `FAILED`, `ERROR`, `SKIPPED`, or `NOT_RUN`. A cell with execution status `COMPLETED` can still contain `FAILED` test cases. Conversely, a `TIMED_OUT` cell may have some passing tests before time ran out, yet must not be treated as a fully completed cell.

Do not use a single `status` field to represent both layers. Maintain at least `execution_status` and `test_outcome_summary`.

## 3. Data Model for a Cell

A cell should carry stable identifiers and enough metadata to reconcile against the expected matrix:

| Field | Purpose |
| --- | --- |
| run_id | Identifier for the entire test run |
| matrix_id | Matrix version or identifier |
| cell_id | Identifier for the configuration combination |
| shard_id | Assigned work unit |
| dimensions | Browser, OS, DB, viewport, locale values, etc. |
| execution_status | Execution status |
| started_at / ended_at | Start and end timestamps |
| attempt | Execution or retry attempt |
| expected_tests | Expected test count in the cell |
| executed_tests | Number of tests started or having results |
| passed / failed / errors / skipped | Summary of test outcomes |
| artifact_refs | Logs, reports, screenshots, traces, and evidence files |
| worker_id | Actual worker/runner handling the cell |
| updated_at | Timestamp of the most recent status update |

Dimensions should come from actual configuration or the worker's returned capabilities whenever possible. For example, requested browser version and actual browser version may differ; reports should preserve both if the difference matters.

## 4. Determining the Overall Matrix Status

Overall status must answer two questions:

1. Has matrix execution finished?
2. Did the executed tests produce good results or failures?

Reference aggregation rules:

| Condition at Cutoff | Suggested Run Status |
| --- | --- |
| All cells reached terminal status with no out-of-policy exclusions | COMPLETED |
| Cells remain in `PLANNED`, `QUEUED`, `RUNNING`, or `BLOCKED` | IN_PROGRESS |
| Deadline reached with some cells lacking complete results | PARTIAL |
| Cells in `FAILED_TO_START`, `TIMED_OUT`, `LOST`, or `CANCELLED` and run closed | PARTIAL or INTERRUPTED per policy |
| No cells were able to run | NOT_EXECUTED or BLOCKED |
| All cells completed, but test failures occurred | COMPLETED_WITH_FAILURES |

Status names can vary by system, but their semantics must be explicitly defined. `COMPLETED` describes execution completeness only; it does not imply all tests passed. `PARTIAL` describes matrix completeness; a partial run can still contain both passing and failing cells.

### Do Not Infer Status Solely from Failed Test Counts

A run with zero failed tests yet two unrun cells cannot be reported as fully passed. Likewise, a run with failing tests in completed cells and remaining unrun cells must convey two facts simultaneously: failures were observed and coverage is incomplete.

## 5. Calculating Matrix Completeness and Test Coverage

Coverage needs an explicit denominator. If the expected matrix has 20 cells, with 15 completed, 2 running, and 3 not started, cell completion is:

\[
\text{Cell completion} = \frac{15}{20} \times 100 = 75\%
\]

Do not count `RUNNING` or `QUEUED` cells as completed. Execution progress can be reported separately:

\[
\text{Execution progress} =
\frac{\text{Completed cells}+\text{Active cells}}{\text{Planned cells}}
\]

In the example above, progress is 17/20 = 85%, whereas completion remains 75%. The two metrics answer two different questions.

Test-case-level coverage must also be separated:

\[
\text{Test execution coverage} =
\frac{\text{Executed test cases}}{\text{Expected test cases}} \times 100
\]

Do not merge cell coverage and test case coverage into a single ratio if cells contain different numbers of tests. For example, one cell has 200 tests and another has only 5 tests; cell-level weighting treats them equally, whereas test-case weighting weights by test count.

### Report Both Numerator and Denominator

Instead of displaying only "75%", the report should state "15/20 cells completed." If the matrix changes between runs, record the matrix version or snapshot ID anchoring the denominator.

## 6. Distinguishing Incomplete Parts from Not-Applicable Parts

An unexecuted cell can fall into several distinct cases:

- Not yet scheduled due to lack of workers.
- Waiting on a dependency.
- Blocked because the environment is unavailable.
- Cancelled due to deadline or operator action.
- Not applicable under the support matrix.
- Excluded by an approved policy.

Do not lump all of these into `SKIPPED`. If a cell is not applicable, cite a reason, rule, or support matrix version. If a cell did not run due to resource shortages, that is an execution gap and must reduce completion coverage.

A valid `SKIPPED` cell may be excluded from the denominator only if matrix policy pre-defines that the cell lies outside the run scope. Never remove a cell after seeing it fail or prove hard to run just to improve pass rates.

## 7. Rules for Aggregating Partial Results

The aggregator should combine results using information-preserving rules:

1. Reconcile actual results against the expected cell list rather than aggregating only shards that submitted reports.
2. Retain unreported cells as `PLANNED`, `QUEUED`, `LOST`, or the appropriate status; never default them to pass.
3. Separate execution status from test outcomes.
4. Aggregate test counts from the attempt chosen by retry policy, without adding all retries as independent test cases.
5. Keep evidence from every attempt, including failures preceding a passing retry.
6. Record report cutoff time and whether statuses can still change.
7. State clearly the limitations on conclusions caused by unexecuted cells or test cases.

If a cell's report arrives late after an interim report has been published, the aggregator should create a new revision or update the report with a new timestamp/version. Never silently rewrite history so readers cannot tell numbers changed.

## 8. Selecting Attempts When Retries Occur

A cell can have multiple attempts due to worker crashes, timeouts, infrastructure failures, or policy retries. Reports must distinguish attempts from cells.

Example:

| Cell | Attempt | Result | Notes |
| --- | ---: | --- | --- |
| C03 | 1 | TIMED_OUT | Worker lost heartbeat |
| C03 | 2 | COMPLETED | 48 passed, 1 failed |

Cell C03's final outcome selected by retry policy is `COMPLETED` with 1 test failure. Attempt 1 must still be retained as evidence. Do not add attempt 2's 48 passes to tests that may have run in attempt 1, unless a resume/checkpoint model prevents duplication.

### Attempt Selection Rules

- If an earlier attempt produced no test results, the subsequent attempt can become the selected attempt.
- If an earlier attempt produced partial results and a later attempt re-ran everything, select one attempt as the primary outcome and retain the other in history.
- If the system resumes from a checkpoint, identify which test cases already finished and prevent duplicate counting.
- If a retry passes after a failure, mark `PASSED_AFTER_RETRY` or `FLAKY` per policy; do not delete the initial failure.
- If a retry is still running when the deadline arrives, the cell remains `PARTIAL`/`IN_PROGRESS` at cutoff; do not automatically promote an older attempt as a complete result unless policy allows it.

## 9. Handling Timeouts, Disconnected Workers, and Late Reports

A worker may stop sending heartbeats due to a process crash, network partition, runner reclamation, or hung agent. Do not immediately transition `RUNNING` to `FAILED` on a single missed heartbeat. Use heartbeat timeouts, grace periods, and `LOST`/`UNKNOWN` states to distinguish lost contact from test failures.

Reference workflow:

1. Record the last heartbeat and time the worker lost contact.
2. Wait through the policy-defined grace period.
3. Check runner/job status if data sources are available.
4. Close the attempt as `LOST` or `TIMED_OUT` if unrecoverable.
5. Decide whether to retry or leave the cell incomplete.
6. When a late report arrives, verify Attempt ID and run state before accepting.

Every report must carry `run_id`, `cell_id`, `attempt_id`, and sequence/version. This helps the aggregator reject duplicate reports or prevent old reports from overwriting newer state.

## 10. Preventing Duplicates and Idempotent State Updates

CI may redeliver webhooks or workers may retry report uploads. The aggregator must handle the same report multiple times without double-counting tests.

An idempotency key can consist of:

~~~text
run_id + cell_id + attempt_id + report_revision
~~~

When receiving a report:

- If the key already exists with the same payload, ignore the duplicate delivery.
- If the same key arrives with a different payload, flag a conflict and require inspection.
- If the report carries a valid newer revision, update state in version order.
- Never allow an older attempt to overwrite a newer attempt.
- Keep raw reports for auditing when the aggregator must resolve conflicts.

Do not use `cell_id` alone as the key if a cell can have multiple attempts. Nor should a single timestamp determine ordering when worker clocks can skew.

## 11. Interim Reports and Final Reports

### Interim Reports

An interim report is published while some cells already have results and the run is still active. It helps operators monitor progress, catch early failures, and decide whether intervention is needed.

Recommended contents:

- Run ID and matrix version.
- Snapshot time and report revision.
- Counts of completed, active, queued, blocked, and unstarted cells.
- Completion coverage and execution progress.
- Test counts from selected cells/attempts.
- Known failed, timed-out, or worker-lost cells.
- Unreported cells and reasons if known.
- Warning that results do not yet represent the full matrix.

### Final Reports

A final report is published only once run-closing conditions are satisfied: all cells finished, or a deadline/stop condition closed the run per policy. If incomplete cells remain, the final report must still carry `PARTIAL`/`INTERRUPTED` status and list what is missing.

Do not label a report `FINAL/COMPLETE` merely because the aggregator stopped waiting. Closing due to deadline must be distinguished from completing the full matrix.

## 12. Partial Matrix Report Example

Suppose a run has six cells across browser and viewport:

| Cell | Browser | Viewport | Execution Status | Test Summary |
| --- | --- | --- | --- | --- |
| C01 | Chrome | Desktop | COMPLETED | 42 passed, 1 failed |
| C02 | Chrome | Mobile | COMPLETED | 43 passed |
| C03 | Firefox | Desktop | COMPLETED | 40 passed, 2 failed |
| C04 | Firefox | Mobile | RUNNING | Not finalized |
| C05 | Edge | Desktop | QUEUED | Not run |
| C06 | Edge | Mobile | BLOCKED | Browser node unavailable |

At snapshot time:

- 3/6 cells completed: 50% completion.
- 1/6 cell running.
- 1/6 cell queued.
- 1/6 cell blocked.
- Across the three completed cells, 125 tests passed and 3 tests failed.
- These results represent only half of the cell matrix.

Do not report "overall run pass rate = 125/128" without explicitly stating that three remaining cells lack results. You may report the pass rate over the executed portion as 125/128 = 97.66%, labeled "executed portion only." This rate does not predict the outcomes of C04, C05, and C06.

## 13. Machine-Readable Report Structure

A JSON report can hold both the summary and the cell list:

~~~json
{
  "run_id": "ui-regression-8421",
  "matrix_id": "browser-viewport-v3",
  "report_revision": 4,
  "snapshot_at": "2026-12-11T04:30:00Z",
  "run_status": "PARTIAL",
  "matrix": {
    "planned_cells": 6,
    "completed_cells": 3,
    "active_cells": 1,
    "queued_cells": 1,
    "blocked_cells": 1,
    "completion_percent": 50.0
  },
  "executed_results": {
    "passed": 125,
    "failed": 3,
    "errors": 0,
    "skipped": 0,
    "test_execution_coverage": "3 completed cells only"
  },
  "cells": [
    {
      "cell_id": "C01",
      "execution_status": "COMPLETED",
      "selected_attempt": 1,
      "passed": 42,
      "failed": 1
    },
    {
      "cell_id": "C04",
      "execution_status": "RUNNING"
    },
    {
      "cell_id": "C05",
      "execution_status": "QUEUED"
    },
    {
      "cell_id": "C06",
      "execution_status": "BLOCKED",
      "reason_code": "BROWSER_NODE_UNAVAILABLE"
    }
  ],
  "limitations": [
    "Results do not cover all planned matrix cells.",
    "Pass rate applies only to completed cells."
  ]
}
~~~

The example shows only part of the cell list to illustrate structure. Actual reports must include every planned cell, even unrun cells. Including only cells with submitted reports prevents the aggregator from distinguishing missed cells from cells outside the matrix.

## 14. Aggregator Pseudocode

The aggregator should start from the planned matrix, then join actual reports onto each cell. This preserves the denominator and identifies cells without results.

~~~text
planned_cells = load_matrix_snapshot(run_id)
reports = load_reports(run_id)

for cell in planned_cells:
    attempts = reports
        .filter(report.cell_id == cell.id)
        .group_by(attempt_id)

    if attempts is empty:
        cell.execution_status = PLANNED_OR_QUEUED
        continue

    validate_report_identity(attempts)
    selected = select_attempt_by_retry_policy(attempts)
    cell.execution_status = derive_execution_status(selected)
    cell.test_summary = summarize_selected_attempt(selected)
    cell.attempt_history = preserve_all_attempts(attempts)

summary = aggregate_cells(planned_cells)
summary.completion = completed_cells / planned_cells
summary.status = derive_run_status(planned_cells, close_reason)

publish_report(summary, revision, snapshot_time)
~~~

Attempt selection and run status derivation functions must follow project policy. Never let individual worker reports dictate overall run status.

## 15. Run Closing Conditions and Deadlines

A test run can terminate under several conditions:

- All cells reached a terminal state.
- Configured deadline reached.
- Operator actively cancelled the run.
- Infrastructure failure prevented continuing.
- Fail-fast policy stopped remaining parts after a critical failure.

Reports must record `close_reason` and `closed_at`. If closed due to deadline, the status should reflect partial completion. If closed due to fail-fast, list cells cancelled or unexecuted due to policy. Never treat unscheduled cells as passing tests.

Fail-fast is an operational choice, not a coverage measure. A run stopped early may have surfaced a critical blocker, yet lacks data to draw conclusions on remaining cells.

## 16. Failure Classification and Impact

When aggregating, separate test failures from infrastructure failures:

| Category | Examples | Impact on Report |
| --- | --- | --- |
| Product/test failure | Assertion fail, wrong response, wrong UI behavior | Test outcome `FAILED` |
| Test harness error | Setup/teardown exception, broken fixture | Test `ERROR` or cell setup failure |
| Environment failure | Browser node unavailable, DB not ready | Cell `BLOCKED`/`FAILED_TO_START` |
| Execution timeout | Test or job exceeded deadline | `TIMED_OUT`; may have partial results |
| Worker loss | Runner lost heartbeat, process reclaimed | `LOST`/`UNKNOWN` until finalized |
| Policy cancellation | Fail-fast or operator stopped run | `CANCELLED` with close reason |

Do not fold infrastructure errors into test assertion failure counts. At the same time, do not omit them from reports: they reduce execution coverage and may block quality conclusions.

## 17. Assessing Confidence in Conclusions

A partial report must make clear which conclusions can be drawn and which lack sufficient evidence.

What can be concluded:

- A specific test failed in a completed cell.
- A browser/OS combination produced results in the selected attempt.
- A cell was blocked due to a recorded infrastructure cause.
- The completed portion of the matrix accounts for a specific percentage.

What cannot yet be concluded:

- The entire matrix passed while unexecuted cells remain.
- A configuration is defect-free without results for that cell.
- The overall suite failure rate equals the failure rate in the executed portion when cells vary in size.
- A bug belongs exclusively to one browser if other browsers have not run.
- A test is flaky solely from one failure and one passing retry without retaining attempt conditions.

If cells vary in test count, report both test counts and cell counts. If a critical test group did not run, name that group instead of giving only an overall percentage.

## 18. Evidence and Traceability

Each summary line should link back to the original report or corresponding artifacts. Useful evidence includes:

- Run ID, matrix ID/version, and report revision.
- Cell ID, shard ID, worker ID, and attempt ID.
- Build/commit, test suite version, and environment manifest.
- Browser/driver, OS/container, DB version, and actual configuration.
- Start/end time, last heartbeat, and close reason.
- Raw test reports, application logs, browser console, screenshots/videos.
- Trace ID, request ID, or correlation ID if errors span multiple services.
- Retry history and attempt selection rules.

Artifact paths must be stable, distinguish cells/attempts, and follow access controls. Never put secrets or personal data into aggregated reports.

## 19. Common Pitfalls When Aggregating Partial Reports

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Aggregating only shards that sent reports | Missing cells vanish from denominator | Start from expected matrix snapshot |
| Treating `QUEUED`/`RUNNING` as pass | Falsely optimistic report | Separate execution status and test outcomes |
| Folding timeouts into assertion failures | Cannot separate product vs. infrastructure errors | Classify failures by layer |
| Summing results across all retries | Double-counts test cases | Select a primary attempt and keep history separately |
| Deleting failed attempts when retry passes | Hides flaky behavior | Keep all attempts and mark passed-after-retry |
| Reporting percentage without denominator | Readers cannot see missing scale | Report numerator/denominator and matrix version |
| Removing non-applicable cells from denominator post-run | Artificially inflates coverage | Exclude only via pre-existing policy with recorded reason |
| Late report overwrites newer state | Run state regresses backward | Use Attempt ID, revision, and version ordering |
| Closing run yet marking `COMPLETED` | Confuses deadline with completeness | Record close reason and `PARTIAL`/`INTERRUPTED` |
| Not saving artifacts per cell | Cannot investigate specific failures | Link raw reports and evidence refs |

## 20. Partial Report Publishing Checklist

Before publishing a partial report, confirm:

- [ ] A matrix snapshot/version anchors the denominator.
- [ ] Every planned cell appears in the report.
- [ ] Cell, shard, job, and test case are clearly distinguished.
- [ ] Execution status and test outcomes are stored separately.
- [ ] Unrun, running, blocked, or cancelled cells carry explicit reasons/statuses.
- [ ] Completion and progress have transparent formulas and denominators.
- [ ] Pass/fail test counts come only from the attempt selected by retry policy.
- [ ] Failed attempts, timeouts, and retry history remain preserved.
- [ ] Duplicate or late reports are handled idempotently.
- [ ] Snapshot time, report revision, and close reason are recorded.
- [ ] Conclusions are scoped to the executed portion of the matrix.
- [ ] Artifacts and raw reports trace back by run/cell/attempt.
- [ ] Secrets and personal data are excluded from reports.
- [ ] Final reports use `COMPLETED` status only when completion criteria are genuinely met.

Aggregating reports when part of a matrix is incomplete is an exercise in preserving state, denominators, and execution history. Starting from the planned matrix, tracking each cell and attempt, separating execution status from test outcomes, computing coverage transparently, and recording cutoff times ensures readers understand exactly what has been verified. A good report remains valuable even with incomplete data: it highlights observed failures, missing portions, reasons not yet run, and limits on conclusions, while retaining evidence to continue or reproduce the test session.

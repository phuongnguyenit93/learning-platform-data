# Standardizing pass, fail, error, skipped, aborted, and blocked Statuses

A test run may execute across multiple test runners, environments, and pipelines. Each tool uses different terminology for results: some return `passed`, `failed`, `timedOut`, `interrupted`, or `pending`; JUnit reports distinguish `failure`, `error`, and `skipped`; CI orchestration systems also have statuses for canceled or unlaunchable jobs. Keeping each tool's native terminology makes aggregated reports hard to compare, and readers cannot tell accurately whether a test ran, failed, was skipped, or could not even start.

Standardizing the six statuses `pass`, `fail`, `error`, `skipped`, `aborted`, and `blocked` establishes a common language across test cases, suites, and CI/CD reports. The key rule is to record accurately what happened: a failed assertion is `fail`; an execution error that prevents producing a valid verdict is `error`; an intentionally omitted test is `skipped`; a running test that was interrupted is `aborted`; and a test that could not start because prerequisites were not ready is `blocked`. The final status must be accompanied by a reason, evidence, and the result source so it remains traceable.

## 1. Why Is a Unified Status Set Needed?

In a pipeline, unit tests may run with Jest, integration tests with a custom harness, and UI tests with Playwright. Different tools may use different status names or exit code conventions. When aggregating results, the team needs to answer the same core questions:

- Was the test actually executed?
- Did the check outcome meet expectations?
- Was there a defect in the test, in the product, or in the execution environment?
- Was the test skipped by policy, or unable to run due to prerequisites?
- Did the test start and stop mid-way, or did it run to completion?
- Did the final result come from the first attempt or from a retry?

A status is only meaningful when the entire team shares the same understanding of the conditions for entering that status. For example, if one team uses `error` for every failed assertion while another uses `error` only for exceptions or infrastructure incidents, quality metrics cannot be compared.

The status set should be defined at a shared reporting layer. Each runner's adapter maps native results to canonical statuses; the report still retains the raw status, exit code, message, and runner data so no details are lost during investigation.

## 2. Defining the Six Canonical Statuses

| Status | Meaning | Common Conditions | Did the Test Start? |
|---|---|---|---|
| `pass` | The test completed and all required checks passed | Assertions passed, required setup and teardown steps completed | Yes |
| `fail` | The test executed, but the actual outcome did not match expectations | Assertion mismatch, wrong return value, incorrect UI, or incorrect business behavior | Yes |
| `error` | Execution encountered an error preventing the test from reaching a valid conclusion per the scenario | Unexpected exception, fixture failure, runner crash, connection error, or environment failure preventing full execution | Usually yes, though it may also occur during setup |
| `skipped` | The test was intentionally not executed by choice or policy | Test filtered out of the run, intentional skip annotation, or test not applicable to this configuration | No |
| `aborted` | The test or run started but was stopped before completion | User cancellation, job stopped, suite-level timeout, or runner received an interrupt signal | Yes or partially started |
| `blocked` | The test could not start because a prerequisite or dependency was not ready | Environment not provisioned, required service unavailable, credentials or baseline fixtures not prepared | No |

These definitions describe a test's outcome status. A test may carry additional attributes such as `duration`, `attempt`, `flaky`, `quarantined`, `reason`, or `owner`; those attributes do not replace the canonical status.

### `pass` — Completed and Met Requirements

Assign `pass` only when the test executed all required steps and all mandatory assertions passed. A test must not be considered passing solely because the process returned exit code 0 if the runner did not actually run tests or the report is missing. When a test has mandatory teardown, establish a clear policy: cleanup failures may turn the test result into `error` if resources were not released and run validity is compromised.

### `fail` — Actual Behavior Deviated from Expectations

Use `fail` for failed verification checks: assertion mismatches, incorrect data, wrong API payload, broken UI rendering, or business flows not meeting requirements. The test ran far enough to observe the discrepancy. The report must record expected, actual, the failing step, and related evidence.

An HTTP 500 is not automatically always `fail` or `error`. If the test is verifying that the API returns 500 in an expected failure scenario, the result may be `pass`. If the test expects HTTP 200 but receives 500, that is usually `fail` because an incorrect result was observed. If the request cannot be sent due to DNS or lost environment connectivity and the API's behavior cannot be evaluated, it may be `error`.

### `error` — Execution Error or Invalidating Failure

`error` indicates the test could not complete reliably because execution encountered an incident. Examples: fixture initialization failed, the test runner threw an unhandled exception, the browser process crashed, the test database could not connect, or there is a programming bug in the test harness itself.

The boundary between `fail` and `error` should be based on whether a valid evaluation could be made. If the test obtained a valid result that contradicts expectations, use `fail`. If the test could not obtain data or satisfy sufficient conditions to evaluate, use `error`. When a test encounters an error during setup, record `phase=setup` explicitly; do not lose the fact that the test never reached assertions.

### `skipped` — Intentionally Not Run

Use `skipped` when a test is excluded from the run by explicit choice: a filter selects only a subset of tests, the test has a reasoned skip marker, or the test does not apply to the current browser/feature under an established policy. The reason should specify who or what condition decided the skip.

Do not use `skipped` to hide a broken mandatory dependency. If an important test cannot run because a required environment or service is unavailable, use `blocked`. If a test started and was then interrupted, use `aborted`. These three statuses help reports distinguish planning decisions from operational incidents.

### `aborted` — Started but Interrupted

Use `aborted` when a test or suite started but stopped before completion—for instance, a user clicked Cancel, the pipeline was canceled, the runner received `SIGTERM`, or the job hit its maximum timeout. Do not infer that the test failed functionally without assertions or evidence supporting that conclusion.

If a test already had a failing assertion before the job was canceled, preserve that test's `fail` result; running tests that were interrupted can be `aborted`, while tests not yet started because the job stopped can be `aborted` at the schedule level or reported separately as not executed. Record the timestamp and cause of interruption.

### `blocked` — Could Not Start Due to Prerequisites

Use `blocked` when a test was requested to run but could not start because a mandatory dependency was not ready. Examples: staging environment not yet created, dependent service under maintenance, test credentials not provisioned, or required migration not completed.

Unlike `skipped`, `blocked` signals a condition that must be resolved for the test to run. The report should record which dependency is blocking, the responsible person or team, when it was detected, and the unblocking condition. Do not use `blocked` for a test that was simply scoped out by plan.

## 3. Distinguishing Easily Confused Statuses

Statuses are often mixed up in quick reporting. The following table helps choose the right outcome based on what occurred.

| Scenario | Status | Explanation |
|---|---|---|
| API returns 500 while test expects 200 | `fail` | Result was received and contradicts expectations |
| API is unreachable due to broken DNS in environment | `error` | API could not be evaluated per the scenario |
| Test is marked not applicable to WebKit per approved matrix | `skipped` | Intentional skip decision |
| Test needs staging service, but the service is not deployed | `blocked` | Prerequisite not ready |
| Test is executing when user cancels the pipeline | `aborted` | Started but interrupted |
| Assertion confirms the error message matches specification | `pass` | Error behavior is the test's expected outcome |
| Test not selected by `--grep` filter | `skipped` or `not_selected` at scheduling layer | If using only the six statuses, record `skipped` with reason `filtered_out` |
| Test runner crashes before assertions can execute | `error` or `aborted` depending on cause | Unexpected crash is `error`; intentional stop is `aborted` |
| Job has not been assigned a runner so tests never started | `blocked` at job/suite level | No execution resources available |

Do not classify based solely on exception names or exit codes. Check whether the test started, whether a valid check result was observed, who or what stopped the process, and whether the test was intentionally excluded from scope.

## 4. Canonical Result Data Model

A result record needs enough context for reporting and reproduction. Do not store just a bare status string. Minimal example structure:

```json
{
  "run_id": "ci-4821",
  "suite_id": "profile-regression",
  "test_id": "profile-save",
  "test_execution_id": "ci-4821-profile-save-attempt-0",
  "attempt": 0,
  "status": "fail",
  "phase": "assertion",
  "reason_code": "EXPECTED_ACTUAL_MISMATCH",
  "message": "Profile name was not updated",
  "started_at": "2026-12-11T04:10:00.000Z",
  "finished_at": "2026-12-11T04:10:03.250Z",
  "duration_ms": 3250,
  "raw_status": "failed",
  "runner": "playwright",
  "artifacts": ["trace.zip", "failure.png"]
}
```

The IDs and values in this example are synthetic data. Fields to consider:

- `run_id`, `suite_id`, `test_id`, and `test_execution_id` to link execution runs.
- `status` as one of the six canonical statuses.
- `raw_status` and `runner` preserving native output for adapter auditing.
- `phase` indicating setup, execution, assertion, teardown, or scheduling.
- `reason_code` as a stable code for analytics; `message` for human-readable description.
- `started_at`, `finished_at`, `duration_ms` supporting timing analysis.
- `attempt`, `worker`, `shard`, `browser`, and `environment` explaining execution conditions.
- `artifacts` pointing to logs, traces, screenshots, reports, or other evidence.

Not every status has `started_at` or `duration_ms`. A test `blocked` before starting may have no start time; a test `skipped` by filter also has no execution duration. Rather than setting duration to `0` as if it ran, leave it null or omit the field. `finished_at` can reflect when the system determined the test could not proceed.

## 5. Mapping Statuses from Test Runners

Each runner has its own model. Write an adapter to convert native data to canonical statuses and store both. Do not alter raw reports just to force every tool into identical terminology.

| Result from Runner or Platform | Suggested Canonical Status | Notes |
|---|---|---|
| Assertion/test passed | `pass` | Only when the test actually executed and completed |
| Assertion failed | `fail` | Record expected/actual and stack trace |
| Unhandled exception, fixture failure, runner error | `error` | Record phase and failure source |
| Explicit skip, pending, filtered out | `skipped` | Record reason and skip policy |
| Interrupted, cancelled after starting | `aborted` | Record signal or cancelling actor |
| Dependency/environment prerequisite unavailable before running | `blocked` | Some runners lack this status; adapter may obtain it from the orchestration step |
| Timeout inside test | Usually `error` if unable to evaluate; may be `fail` if timeout itself is the condition under test | Depends on test objective and phase |

### JUnit XML

JUnit XML typically represents test cases with `<testcase>` elements. Assertion failures are usually recorded as `<failure>`, execution errors as `<error>`, and skipped tests as `<skipped>`. JUnit has no universal, uniform representation for `aborted` and `blocked` across all producers and consumers.

Therefore, when using JUnit, keep the XML file compliant with the schema supported by your tools and store extended statuses in a JSON report or separate metadata. Do not disguise `blocked` as `skipped` if you need to track the two cases separately. If mapping to JUnit for display is unavoidable, record the canonical reason in a message/property or sidecar file while preserving canonical statuses in the primary data source.

### Playwright Test

Playwright can emit result statuses such as `passed`, `failed`, `timedOut`, `skipped`, or `interrupted` depending on result type and version. The adapter can map `passed` to `pass`, `failed` to `fail` when assertions fail, `skipped` to `skipped`, and `interrupted` to `aborted`. `timedOut` requires inspecting phase and intent: an operation timeout preventing test completion is usually `error`; if the test checks a business deadline and asserts that elapsed time exceeded the threshold, the outcome may be `pass` or `fail` per the assertion.

### Jest and Other Runners

Jest can report tests as passed, failed, pending, or todo; adapters should distinguish assertion failures from suite initialization errors, environment errors, and skipped tests. Some runners cannot distinguish `blocked` from `skipped` on their own because dependency readiness is managed by CI. In that case, the orchestration layer should generate `blocked` records linked to unexecuted tests or suites.

## 6. Classification Rules When Multiple Events Occur in One Test

A test may encounter multiple events in the same execution. For example, an assertion fails and then teardown also fails; or a test is running when the job gets canceled. To prevent the final status from depending on log write order, define classification rules based on evidenced events and record all associated errors.

One approach:

1. If the test completed and a mandatory assertion failed, the test status is `fail`.
2. If the test could not reach a valid verdict due to an execution error before a verdict was produced, the status is `error`.
3. If the test was not scheduled per policy, the status is `skipped`.
4. If the test was requested to run but a mandatory dependency was unavailable, the status is `blocked`.
5. If the test started and was interrupted before a verdict, the status is `aborted`.
6. If all mandatory steps completed and assertions passed, the status is `pass`.

If an assertion already failed before teardown encountered an error, the primary status usually remains `fail`, while the teardown error is stored in `cleanup_errors`. If there was no assertion failure but teardown failed and left the environment unreliable, it may be classified as `error`. Standardize the rule and store `phase` so readers understand the full sequence of events.

Never overwrite an existing status with a later event's status without preserving history. A record can hold `status=fail`, `cleanup_status=error`, and multiple artifacts. That way, the report retains both the check outcome and cleanup issues.

## 7. Aggregating Suite and Full-Run Statuses

Individual test statuses do not automatically determine suite status without an aggregation policy. A suite might have 100 passing tests, 2 skipped tests, and 1 blocked test. Readers need to know the counts of each status, which tests are required, and whether the suite covered its full scope.

Report both the breakdown and the aggregated status:

```json
{
  "run_id": "ci-4821",
  "suite_status": "blocked",
  "counts": {
    "pass": 100,
    "fail": 0,
    "error": 0,
    "skipped": 2,
    "aborted": 0,
    "blocked": 1
  },
  "required_tests_complete": false
}
```

A common aggregation policy:

- At least one `fail` or `error` test: the suite did not pass; aggregated status is `fail` or `error` per organizational precedence rules, while preserving both counts.
- No fail/error, but required tests are `blocked`: the suite is `blocked` because required scope did not complete.
- No fail/error/blocked, but running tests were interrupted: the suite is `aborted`.
- Tests were only `skipped` by policy and all required tests were evaluated: the suite may be `pass`, alongside the skipped count.
- All required tests passed and no unevaluated tests remain: the suite is `pass`.

If a report only allows a single aggregated status, define a clear precedence order. For example, confirmed test failures may take precedence over abort events on other tests; `blocked` must be preserved if required tests are missing; `aborted` indicates an incomplete run. Ideally, display `suite_status` alongside counts so no information is lost where a single status cannot express the entire suite.

Do not count `skipped` as passing in coverage metrics. Nor should `blocked` be counted as if the test ran and failed. Reports should separate executed test rate, pass rate among executed tests, and unevaluated test rate.

## 8. Handling Retries and Flaky Tests

Retries produce multiple attempts for the same test. For instance, the first attempt fails, but the second passes. The test's final outcome may be `pass` if policy accepts retries, but the report must add `flaky=true` or `passed_after_retry` to show the first attempt failed.

Example structure:

```json
{
  "test_id": "profile-save",
  "final_status": "pass",
  "flaky": true,
  "attempts": [
    {"attempt": 0, "status": "fail", "reason_code": "ASSERTION_TIMEOUT"},
    {"attempt": 1, "status": "pass"}
  ]
}
```

Do not delete failed attempts when a retry succeeds. If all attempts fail, the final status should reflect the cause with the strongest evidence: `fail` if assertions fail consistently; `error` if the runner or environment prevented completion; `aborted` if canceled; `blocked` if dependencies were unready. Retries must never turn an unexecuted test into a pass.

Quarantined tests may still execute to collect data, but must not be silently omitted from reports. Record `quarantined=true`, reason, owner, and review deadline; each run's status remains one of the six canonical values.

## 9. Reason Codes and Accompanying Evidence

The status indicates the outcome category; the reason code explains the specific cause. Use stable, aggregatable codes separated from free-form messages.

| Status | Example Reason Codes | Evidence to Store |
|---|---|---|
| `pass` | `ASSERTIONS_MET`, `EXPECTED_ERROR_OBSERVED` | Assertion results, report, duration |
| `fail` | `ASSERTION_MISMATCH`, `UNEXPECTED_RESPONSE`, `UI_STATE_MISMATCH` | Expected/actual, screenshot, response, trace |
| `error` | `FIXTURE_SETUP_ERROR`, `BROWSER_CRASH`, `DB_CONNECTION_ERROR`, `HARNESS_EXCEPTION` | Stack trace, logs, request ID, environment |
| `skipped` | `FILTERED_OUT`, `EXPLICIT_SKIP`, `NOT_APPLICABLE` | Filter rule, reason, and approver if needed |
| `aborted` | `USER_CANCELLED`, `JOB_TIMEOUT`, `RUNNER_INTERRUPTED` | Stop signal, timestamp, test state at interruption |
| `blocked` | `ENVIRONMENT_NOT_READY`, `DEPENDENCY_UNAVAILABLE`, `CREDENTIAL_NOT_PROVISIONED` | Missing dependency, health check, owner |

Each defect/record should capture `run_id`, `test_id`, `test_execution_id`, attempt, timestamp, browser or environment, request/correlation ID, and related artifact paths. That way, status is not merely a label but links directly to investigation evidence.

## 10. Result Normalization Adapter Example

The following TypeScript snippet illustrates mapping several runner outcomes to canonical statuses. A real adapter must be extended according to the runner type, version, and error metadata the tool provides.

```ts
type CanonicalStatus =
  | 'pass'
  | 'fail'
  | 'error'
  | 'skipped'
  | 'aborted'
  | 'blocked';

type RunnerResult = {
  status: string;
  assertionFailed?: boolean;
  prerequisiteUnavailable?: boolean;
  cancellationRequested?: boolean;
  testStarted?: boolean;
};

function normalizeResult(result: RunnerResult): CanonicalStatus {
  if (result.prerequisiteUnavailable && !result.testStarted) {
    return 'blocked';
  }

  if (result.cancellationRequested) {
    return 'aborted';
  }

  switch (result.status) {
    case 'passed':
      return 'pass';
    case 'failed':
      return result.assertionFailed ? 'fail' : 'error';
    case 'skipped':
    case 'pending':
    case 'todo':
      return 'skipped';
    case 'interrupted':
    case 'cancelled':
      return 'aborted';
    case 'timedOut':
    case 'error':
    default:
      return 'error';
  }
}
```

This is a policy example, not a universal adapter for all runners. `failed` may represent an assertion failure or an exception depending on the tool; the adapter needs to inspect error type and phase to separate `fail` from `error`. `timedOut` also requires checking whether the test was asserting a deadline or timed out during execution. User or pipeline cancellations map to `aborted`, including tests scheduled that had not yet started; `blocked` applies only when dependencies or prerequisites are not ready. When information is insufficient, do not guess; retain the raw status and flag it for further classification in internal reports.

## 11. Common Reporting Mistakes

- Merging `fail` and `error` into a single category, making it hard to distinguish product defects from test harness incidents.
- Merging `skipped` and `blocked`, erasing the distinction between intentional omission and unready dependencies.
- Mapping `aborted` to `fail` even when the test never had a chance to produce an outcome.
- Marking a suite passing when reports are missing or no tests actually executed.
- Marking a test passing after retry while deleting the initial failed attempt.
- Storing only the job exit code without per-test results.
- Using free-form messages as reason codes, making aggregation difficult.
- Mapping every timeout to the same status without checking test objective and phase.
- Counting skipped tests as passed when computing coverage or success rates.

## 12. Result Standardization Checklist

- [ ] Six statuses and state-transition conditions are clearly defined.
- [ ] `fail` is used for failed verification checks; `error` for execution errors invalidating results.
- [ ] `skipped`, `aborted`, and `blocked` carry distinct reasons and are not merged.
- [ ] Adapters preserve raw status, runner, exit code, and original error details.
- [ ] Every result links to `run_id`, `test_id`, and `test_execution_id`.
- [ ] Retries record individual attempts and flag `flaky` when appropriate.
- [ ] Suite reports include per-status counts and an explicit aggregation policy.
- [ ] Unstarted tests are not counted as executed tests.
- [ ] Stable reason codes and appropriate artifacts exist for each status.
- [ ] Reports preserve cleanup failures or secondary errors occurring after assertions.
- [ ] Adapters are tested against pass, fail, error, skip, abort, and block scenarios.

Standardizing `pass`, `fail`, `error`, `skipped`, `aborted`, and `blocked` makes reports from diverse runners comparable while preserving semantic accuracy. When each status has clear criteria, adapters retain raw statuses, retries are recorded individually, and suite reports surface both counts and unexecuted scope, teams can evaluate test outcomes more accurately and trace root causes with evidence.

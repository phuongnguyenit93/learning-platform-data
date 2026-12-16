# Reporting Quarantined and Retried Tests Clearly

A flaky test may fail on its first run and then pass on retry. Another test may be placed in quarantine because it has a known defect and is no longer allowed to block the main pipeline. If reports show only the final status `PASSED`, readers will never know the test failed beforehand. If quarantined tests are omitted from reports, engineering loses visibility into remaining risk. If every quarantined test is marked `SKIPPED`, reports fail to distinguish tests that actually ran for observation from tests that did not run at all.

Reports must keep **execution results**, **attempt history**, and **policy decisions** separate. A test can execute, fail, and pass after retry—while simultaneously carrying quarantined status so it does not block the release gate. All three facts are simultaneously true and must be represented together.

## 1. Distinguishing Test Result, Attempt, and Quarantine

These concepts are related but not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| Test case | A logical test scenario in a suite. | `checkout.payment.declined-card` |
| Invocation | One call to a test case with a specific dataset/parameter set in a run. | Declined-card test with `case_key=visa-07`. |
| Attempt | One execution of an invocation. | First attempt timed out; second attempt passed. |
| Retry | A decision to execute another attempt after a prior result/error. | Automatic rerun after a transient infrastructure error. |
| Rerun | A request to run tests or a run again; can be a retry in the same run or a new run. | User selects "rerun failed tests" after the pipeline finishes. |
| Quarantine | A temporary disposition/policy altering how a test participates in quality gates. | Test still runs to gather data without blocking the main pipeline. |
| Disabled | A test intentionally turned off and not scheduled for execution. | Temporarily pausing a test no longer relevant to a removed feature. |
| Skipped | A discovered test that did not run due to a skip condition. | Missing capability or unmet precondition. |
| Not run | A planned invocation with no execution attempt. | Worker was lost before picking up the work item. |

Key point: **quarantine is not an execution result**. Quarantine describes how the organization manages the test in pipelines. A quarantined test can still end up `PASSED`, `FAILED`, `ERROR`, `TIMEOUT`, or `NOT_RUN` on any given run.

Similarly, a retry is not a new test case. Attempts belonging to the same invocation must be linked so reports reveal what happened on the first try and how the final verdict was reached.

## 2. Multi-Dimensional Reporting Model

Instead of overloading a single `status` field for every meaning, separate at least three dimensions:

1. **Execution status:** what happened during the execution or invocation.
2. **Disposition:** which policy group the test belongs to—such as normal, quarantined, or disabled.
3. **Gate effect:** which gates the outcome impacts and under which rules.

A model can use the following fields:

| Field | Example Values | Meaning |
|---|---|---|
| `execution_status` | `PASSED`, `FAILED`, `ERROR`, `TIMEOUT`, `SKIPPED`, `NOT_RUN` | Observed execution outcome. |
| `disposition` | `NORMAL`, `QUARANTINED`, `DISABLED` | How the test is governed in the suite. |
| `gate_effect` | `BLOCKING`, `NON_BLOCKING`, `NOT_EVALUATED` | Effect of the result on a specific gate. |
| `resolution` | `PASSED_FIRST_ATTEMPT`, `PASSED_AFTER_RETRY`, `FAILED_AFTER_RETRIES`, `INCOMPLETE` | Invocation outcome after accounting for attempt history. |
| `flaky_signal` | `true`, `false`, `unknown` | Indicates inconsistent outcomes or insufficient data. |

`gate_effect` must be computed from disposition, suite policy, and gate type. Do not hardcode `NON_BLOCKING` into the execution result, because a test might not block the release gate yet still block a quarantine-health gate or nightly gate.

### 2.1. Example of One Outcome Across Multiple Dimensions

| Test | Execution | Disposition | Gate Effect | Resolution |
|---|---|---|---|---|
| Payment happy path | `PASSED` | `NORMAL` | `BLOCKING` | `PASSED_FIRST_ATTEMPT` |
| Legacy export | `FAILED` | `QUARANTINED` | `NON_BLOCKING` for release gate | `FAILED_AFTER_RETRIES` |
| Search with no index | `NOT_RUN` | `QUARANTINED` | `NOT_EVALUATED` | `INCOMPLETE` |
| Mobile viewport | `SKIPPED` | `NORMAL` | Per skip policy | `SKIPPED` |
| Retry payment | `PASSED` | `NORMAL` | `BLOCKING` | `PASSED_AFTER_RETRY` |

By separating dimensions, reports never need to disguise quarantined tests as passed or skipped just to make a pipeline green. Readers still see the real failure and understand why it did not block a particular gate.

## 3. Defining Clear Execution Statuses

Establish a unified status catalog across test runners, reporters, and aggregators:

| Status | When to Use | Did the Test Run? |
|---|---|---|
| `PASSED` | Assertions and verification steps completed successfully. | Yes |
| `FAILED` | Assertions or expected behavior failed. | Yes |
| `ERROR` | Exception/setup/harness error prevented normal invocation completion. | Possibly |
| `TIMEOUT` | Attempt exceeded configured deadline. | Yes |
| `SKIPPED` | Framework evaluated a skip condition and did not run the test body. | No |
| `NOT_RUN` | Invocation was in the manifest but has no attempts. | No |
| `CANCELLED` | Attempt was canceled by user/orchestrator/CI. | Possibly started |
| `INFRA_ERROR` | Infrastructure rendered the result inconclusive. | Possibly |

Do not use `SKIPPED` for tests excluded from selection due to quarantine if the system can represent `NOT_RUN` and disposition separately. If the framework only emits `skipped`, attach an explicit reason such as `QUARANTINE_EXCLUDED` so reports do not confuse it with test-condition skips.

## 4. Quarantine Is a Policy with an Owner and Expiration

Quarantine is a temporary operational measure preventing unstable tests from jamming the main pipeline while the team investigates. It is not a way to close defects or delete tests from quality scope.

A quarantine entry should include at minimum:

- `test_case_id` or a narrowly scoped pattern.
- Quarantine reason and currently known cause category.
- Linked defect/issue tracking the fix.
- Assigned owner responsible for resolution.
- Approver if required by policy.
- `created_at`, `expires_at`, and latest review timestamp.
- Applicable scope: which branches, suites, environments, or pipelines.
- Execution behavior: continue running non-blocking or temporarily unscheduled.
- Exit criteria for returning the test to normal gates.

Do not quarantine an entire class or suite when only a single invocation is problematic, unless evidence shows the failure affects the whole group.

### 4.1. Distinguishing Handling Modes

| Handling Mode | Does the Test Run? | Appears in Reports? | Main Gate |
|---|---|---|---|
| Quarantined but still running | Yes | Yes, with disposition `QUARANTINED` | Usually non-blocking; dedicated tracking gate |
| Quarantined and moved to a separate lane | Yes, in separate lane | Yes, in quarantine report and release roll-up | Does not block main release gate; may block quarantine lane health gate |
| Quarantined and temporarily not run | No | Must still appear from manifest with `NOT_RUN`/reason | Non-blocking, but increases missing/quarantine counts |
| Disabled | No | Appears in inventory or report with disposition `DISABLED` | Never counted as passing |
| Conditional skip | No | Appears with `SKIPPED` and reason | Follows suite skip policy |

If quarantined tests continue running, retain their real outcomes. If they do not run, record `NOT_RUN` and the reason explicitly. Never collapse both cases into a "quarantined pass" number.

### 4.2. Entry Criteria

Quarantine a test only when backed by evidence and an owner:

- Test exhibits reproducible flaky behavior or a concrete defect affecting run stability.
- Sufficient attempt history/logs/evidence exist to describe the problem.
- An issue has been created or an existing defect linked.
- Exact test ID and impacted environments are identified.
- Risk of removing the test from blocking gates is assessed.
- Owner, expiration, and review criteria are assigned.
- Fixing fixtures/test data/environment was considered before quarantining.

A test failing once due to a confirmed regression is not automatically a quarantine candidate. Quarantine must never be used merely to lower visible failure counts.

### 4.3. Exit Criteria

Remove a test from quarantine when:

- The root cause is resolved or the test is rewritten with correct semantics.
- The test passes consistently across a defined number of runs and environments.
- Uncontrolled dependencies on ordering, timing, data, or shared resources are eliminated.
- Owner/QA verifies evidence and updates the issue.
- The quarantine registry is updated while preserving historical quarantine duration.

Never automatically unquarantine solely because a single rerun passed. One pass after a failure may be a flaky signal rather than proof of a fix.

## 5. Managing Quarantine Registries as Lifecycle Data

Quarantine entries can be managed in a version-controlled config file or a test metadata service. Either way, entries must be reviewable and carry change history.

Example YAML:

```yaml
quarantine_version: 2
entries:
  - test_case_id: checkout.export.large-file
    disposition: QUARANTINED
    mode: RUN_NON_BLOCKING
    reason_code: FLAKY_EXTERNAL_DEPENDENCY
    issue: QA-1842
    owner: team-checkout
    created_at: "2026-12-01T09:00:00Z"
    expires_at: "2026-12-18T09:00:00Z"
    review_interval_days: 7
    exit_criteria:
      - dependency-fixture-isolated
      - stable-pass-in-ci

  - test_case_id: legacy.invoice.pdf-layout
    disposition: QUARANTINED
    mode: EXCLUDE_FROM_MAIN_LANE
    reason_code: KNOWN_PRODUCT_DEFECT
    issue: QA-1910
    owner: team-billing
    created_at: "2026-12-05T10:00:00Z"
    expires_at: "2026-12-19T10:00:00Z"
    review_interval_days: 7
    exit_criteria:
      - invoice-layout-fix-merged
      - compatibility-matrix-pass
```

Team names, issues, and dates in this example are illustrative. Production registries require schema validation, timezone rules, valid owners, and expiration checks.

### 5.1. Avoid Overly Broad Wildcards

Patterns like `**/*Payment*` can accidentally isolate newly added tests. When patterns are necessary, constrain them by module/tag, print matched tests in CI, and require review whenever the matched scope changes.

### 5.2. Expiration Does Not Mean Auto-Pass

When `expires_at` is reached, the entry should transition to `REVIEW_REQUIRED` or fail the quarantine gate per policy. Do not automatically return the test to blocking without confirming the root cause is fixed; nor extend expiration indefinitely without reason and approval.

### 5.3. Tracking Quarantine Age

Dashboards should surface quarantined test counts, median/max age, soon-to-expire entries, expired entries, owners, and open issues. Age metrics detect quarantine accumulating into test debt.

## 6. Retry and Rerun: Preserving Attempt History

An invocation can have multiple attempts. Never overwrite the first attempt's outcome with a retry's outcome.

Example:

| Attempt | Result | Duration | Notes |
|---:|---|---:|---|
| 1 | `FAILED` | 1.2 s | Assertion `expected=PAID`, `actual=PENDING`. |
| 2 | `PASSED` | 1.0 s | Reran after 2 seconds. |

The invocation outcome can be aggregated as `PASSED_AFTER_RETRY` with `flaky_signal=true`. The report must still preserve attempt 1 as failed.

### 6.1. Distinguishing Same-Run Retries from New-Run Reruns

| Action | Run ID | Invocation ID | Attempt ID | Representation |
|---|---|---|---|---|
| Automatic retry within same run | Preserved | Preserved | Newly created | Increment attempt number. |
| Rerunning one test after job ended, creating a new run | Newly created | Created per new run, linked to original test | Newly created | Record `rerun_of` or `parent_run_id`. |
| Rerunning entire suite | Newly created | Manifest regenerated | Newly created | A new run; do not alter old report. |
| Resending report due to lost ACK | Preserved | Preserved | Preserved | Same event/result ID; aggregator deduplicates. |

A rerun after code changes is a new run because the source revision may differ. Never mix outcomes from two commits into one run summary.

### 6.2. Recording Explicit Retry Reasons

Each retry should carry a `retry_reason`, such as:

- `ASSERTION_FAILURE`: test assertion failed.
- `TRANSIENT_INFRA`: transient infrastructure error permitted for retry by policy.
- `TIMEOUT`: attempt exceeded deadline.
- `WORKER_LOST`: worker vanished before completion.
- `USER_REQUESTED`: user manually requested a rerun.
- `FLAKY_TRIAGE`: rerun to gather additional evidence.

Retry reasons must originate from orchestrator decisions or verifiable error classifications. Never relabel `FAILED` as `TRANSIENT_INFRA` merely to unlock a retry.

### 6.3. Retry Only Policy-Permitted Errors

Not every failure warrants a retry:

- Deterministic assertion failures may indicate regressions; retries can mask bugs.
- `401`, `403`, `400` are rarely transient errors.
- Network glitches or lost workers can be retried if the operation is safe and policy permits.
- Timeouts after commands with side effects require idempotency keys or reconciliation before rerunning.
- Deadlocked tests require diagnostics capture and may need worker recycling before retry.

Cap attempt counts and total retry budgets. Unbounded retries both hide flaky behavior and stretch suites unpredictably.

## 7. Computing the Invocation's Final Outcome

Aggregators should derive final outcomes from attempt history using a versioned policy.

An example policy:

| Attempt History | Final Resolution | Flaky Signal |
|---|---|---|
| Single passing attempt | `PASSED_FIRST_ATTEMPT` | `false` |
| Fail, then pass | `PASSED_AFTER_RETRY` | `true` |
| Timeout, then pass | `PASSED_AFTER_RETRY` | `true` |
| All attempts fail | `FAILED_AFTER_RETRIES` | Depends on cause/history |
| All attempts infra error | `INFRA_INCONCLUSIVE` | `unknown` or per policy |
| Canceled before final outcome | `CANCELLED`/`INCOMPLETE` | `unknown` |
| No attempts despite being planned | `NOT_RUN`/`MISSING_RESULT` | `unknown` |

No single formula fits every organization. Define precedence among assertion failures, infra errors, timeouts, cancellations, and retry exhaustion. For example, if attempt 1 fails an assertion and attempt 2 fails due to a lost worker, do not report only "infra error" and erase the initial assertion failure.

### 7.1. Keeping First Result, Final Result, and History

Each invocation should record:

- `first_attempt_status`.
- `final_execution_status`.
- `resolution`.
- `attempt_count`.
- `retry_count`.
- `flaky_signal`.
- List of attempt IDs and evidence.

Final status serves gates; first status and attempt history serve diagnostics. Never overload a single status field for both purposes.

### 7.2. Defining Flaky Rate Clearly

A common definition:

\[
Flaky\ rate = \frac{\text{Invocations with differing outcomes across attempts}}{\text{Invocations executed with 2 or more attempts}}
\]

Another definition counts invocations failing on the first try and passing on retry. Whichever you choose, state the denominator, time window, and handling of infra retries. Never include single-attempt invocations in the denominator of flaky rate if defined over multi-attempt runs.

### 7.3. Do Not Label Every Retry as Flaky

A lost worker from runner shutdown can trigger an infra retry without proving test logic is flaky. Reports should distinguish:

- Test flakiness: identical test/input yields inconsistent results.
- Infrastructure retry: inconclusive attempt caused by worker/environment.
- Product nondeterminism: product exhibits genuine variable behavior.
- Test harness instability: unstable fixtures, test data, or synchronization.

Classification directs teams to the true root cause instead of staring solely at retry counts.

## 8. Identifiers and Schema for Quarantine/Rerun Reports

Result envelopes must connect run, invocation, attempt, and disposition. Example:

```json
{
  "schema_version": 1,
  "run_id": "run-2026-1842",
  "parent_run_id": null,
  "test_case_id": "checkout.export.large-file",
  "invocation_id": "run-2026-1842:checkout.export.large-file:case-01",
  "disposition": {
    "value": "QUARANTINED",
    "mode": "RUN_NON_BLOCKING",
    "issue": "QA-1842",
    "owner": "team-checkout",
    "expires_at": "2026-12-18T09:00:00Z"
  },
  "attempts": [
    {
      "attempt_no": 1,
      "attempt_id": "attempt-a1",
      "execution_status": "FAILED",
      "retry_reason": null,
      "duration_ms": 1200,
      "evidence_ref": "artifacts/run-2026-1842/attempt-a1/"
    },
    {
      "attempt_no": 2,
      "attempt_id": "attempt-a2",
      "execution_status": "PASSED",
      "retry_reason": "FLAKY_TRIAGE",
      "duration_ms": 1000,
      "evidence_ref": "artifacts/run-2026-1842/attempt-a2/"
    }
  ],
  "resolution": "PASSED_AFTER_RETRY",
  "flaky_signal": true,
  "gate_effect": "NON_BLOCKING"
}
```

This example only illustrates structure. In production, `gate_effect` should be computed per policy version and gate name; avoid storing a single global value when a run evaluates multiple gates. If a report originates in a new run, populate `parent_run_id` or `rerun_of` to link back to the original run.

### 8.1. Separating Policy Snapshots from Current State

When a run begins, record a snapshot of the applied quarantine registry/policy version. If the registry changes mid-run, historical reports must still reflect the policy in effect at scheduling time. Never retroactively recompute old runs using the current registry, as tests may have entered or exited quarantine since.

### 8.2. Keeping Events Idempotent

Each attempt result/event needs a stable ID. When a reporter resends the same report after a dropped acknowledgment, the aggregator must detect the duplicate and avoid incrementing attempt counts. Only a genuinely new execution generates a new attempt ID.

## 9. Summary Reports: Do Not Hide Quarantined and Retried Tests

A useful report features a summary section followed by breakdowns by disposition and execution result.

Example summary:

```text
Run: run-2026-1842
Source: 8f1a2d7

Planned invocations: 1,000
Normal/blocking: 970
Quarantined: 25
Disabled by policy: 5

Normal/blocking final results:
  Passed first attempt: 955
  Passed after retry: 8
  Failed after retries: 4
  Error/timeout: 2
  Missing/incomplete: 1

Quarantined results:
  Passed first attempt: 10
  Passed after retry: 5
  Failed: 6
  Error/timeout: 2
  Not run: 2

Release gate: FAIL
Quarantine health gate: FAIL (8 unresolved failures/timeouts)
```

Numbers are illustrative. Summaries must state denominators and counting rules explicitly; never add `attempts` into `planned invocations`.

### 9.1. Separating Blocking Pass Rate and Quarantine Health

Blocking pass rate should use only invocations within blocking scope per policy, with a published denominator. Quarantine is reported separately via:

- Total quarantined invocations.
- Invocations executed vs. not run.
- Passed first attempt, passed after retry, failed/error/timeout.
- Entries expired or missing owner/issue.
- Entries added and entries removed during the period.

Never state "100% pass" if counting only non-quarantined tests without declaring the scope. Clearer phrasing is: "Blocking suite: 100% pass (970 invocations); quarantined: 25 invocations, of which 8 failed or lack results."

### 9.2. Highlighting Tests That Passed After Retry

In summaries, separate:

- Passed on first attempt.
- Passed after retry.
- Failed after exhausting retry budget.
- Infra inconclusive.

Collapsing all of them into `PASSED` hides flaky rates and true suite stability.

### 9.3. Do Not Count Attempts as Invocations

One test running three attempts is still one invocation and three attempts. Dashboards may show both metrics, but must never sum them into the same total.

## 10. Impact of Quarantine on Quality Gates

Quarantine policies must specify which gates a test is exempt from. A test exempt from the release gate can still trip a quarantine-health gate or nightly stability gate.

Example:

| Gate | Normal Tests | Quarantined Tests | Purpose |
|---|---|---|---|
| Pull request/release gate | Blocking | Non-blocking, still reported | Protect release flow. |
| Quarantine health gate | Per policy | Dedicated failure/age thresholds | Prevent quarantine neglect. |
| Nightly full suite | Blocking or per suite policy | Still run to gather evidence | Monitor full-suite stability. |
| Test inventory gate | Validate metadata | Owner/issue/expiry required | Prevent unowned quarantine entries. |

Do not use quarantine to disable all quality gates. Even when exempted from the release gate, the test must still appear in reports with an active remediation plan.

### 10.1. Missing Reports Must Be Handled Explicitly

If the manifest lists a quarantined test but the worker never sent a report, its status is `NOT_RUN`/`MISSING_RESULT`. Do not assume "no impact" and ignore it. Reports must record why results are missing: unscheduled, worker lost, run canceled, or artifact not received.

### 10.2. Expired Quarantine as a Dedicated Gate

Expired quarantine entries or entries missing an owner/issue should trigger a warning or fail the quarantine-health gate per policy. This creates pressure to pay down technical debt without concealing execution outcomes.

## 11. Examples of Marking Tests in Frameworks

Frameworks typically offer tag/marker mechanisms, though tags are purely metadata. Whether a tag alters gate behavior depends on the runner and integration plugins.

### 11.1. JUnit 5

Attach a tag to select quarantined tests into a dedicated lane:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class ExportTest {
    @Test
    @Tag("quarantined")
    void exportsLargeFile() {
        // Test still runs unless the launcher excludes this tag.
    }
}
```

A JUnit tag alone does not mean "non-blocking." Build configuration or test orchestration decides which tests are selected, which drive gates, and how reports preserve disposition. If excluding the tag from the main lane, run it in a quarantine lane or emit `NOT_RUN` from the manifest.

### 11.2. pytest

Register markers to avoid ad-hoc tags and simplify lane selection:

```ini
[pytest]
markers =
    quarantined: test is currently quarantined and tracked separately
```

Attach the marker:

```python
import pytest

@pytest.mark.quarantined
def test_large_export():
    # Test still executes when selected during collection.
    ...
```

Runners can target the quarantine lane with `-m quarantined` or exclude it from the blocking lane with `-m "not quarantined"`. Generate two reports/manifests linked to the same release run; merely excluding the marker without inventory tracking makes the test vanish from reports.

### 11.3. Preserving Raw Framework Results

JUnit XML, pytest JUnit reports, or other native framework formats often lack standard fields for disposition, quarantine expiry, and retry history. Preserve the raw framework output and enrich metadata via sidecar JSON, a test reporting service, or CI annotations. Never rewrite failures into skipped/passed inside XML just to turn a gate green.

## 12. Example Pipeline with Blocking and Quarantine Lanes

A pipeline can run two lanes:

```text
Commit / pull request
       |
       v
Build manifest + snapshot quarantine policy
       |
       +-----------------------------+
       |                             |
       v                             v
Blocking lane                  Quarantine lane
Run normal tests               Run quarantined tests
       |                             |
       v                             v
Save attempt results           Save attempt results
       |                             |
       +--------------+--------------+
                      |
                      v
               Result aggregator
                      |
          +-----------+-----------+
          |                       |
          v                       v
    Release gate            Quarantine health gate
          |                       |
          +-----------+-----------+
                      |
                      v
              Release summary
```

Both lanes can run in parallel or on different schedules. If the quarantine lane runs nightly after a release run, reports must record `related_run_id`/commit so readers know whether the evidence matches the same source revision or a newer one. Never merge runs from different commits into one release verdict.

## 13. Reporting Rules for Manual Reruns

Manual reruns frequently occur after a pipeline fails. Record who requested them, why, the scope, and which commit ran.

Recommended fields:

- `rerun_of_run_id`: original run requested for rerun.
- `rerun_scope`: failed tests, a specific test, or full suite.
- `requested_by` and `requested_at`.
- `rerun_reason`: flaky verification, post-fix check, infra recovery, or investigation.
- `source_revision`: actual commit of the new run.
- `policy_snapshot`: applied quarantine/retry policy.

If the source revision changed, this is a post-fix verification run, not a subsequent attempt of the same execution. Dashboards may link the two runs while keeping them separate.

### 13.1. Rerunning Failed Tests Must Not Erase Original Results

The original run remains proof that the pipeline failed. A passing rerun does not alter historical status. You may introduce an aggregated status like `RECOVERED_ON_RERUN`, yet release policy must clearly specify whether a partial rerun qualifies to supersede the old run or whether a full new pipeline is required.

### 13.2. Distinguishing Flaky Verification from Fix Verification

- Flaky verification: identical source revision, controlled repeated runs to measure stability.
- Fix verification: new source revision after modifying code/tests/fixtures.
- Infra recovery: rerun after environment restoration.

Do not merge these distinct purposes into a single retry count.

## 14. Trends and Metrics to Track

Quarantine/rerun dashboards should display trends over time, not just a current snapshot.

| Metric | Interpretation | Used For |
|---|---|---|
| Quarantine inventory | Number of test cases/invocations quarantined by policy | Measuring size of stability debt. |
| Quarantine age | Entry age from `created_at` to present | Spotting lingering entries. |
| Expired entries | Entries past `expires_at` | Tracking missed reviews. |
| First-attempt failure rate | Invocations failing attempt 1 / invocations with attempt 1 | Detecting unstable suites or regressions. |
| Pass-after-retry rate | Invocations passing after one or more retries / retried invocations | Measuring dependence on retries. |
| Retry frequency | Retries per invocation or per run as defined | Detecting abnormal retry spikes. |
| Quarantine failure rate | Quarantined invocations failed/errored/timed out / executed quarantined invocations | Monitoring quarantined risk. |
| Missing quarantine results | Quarantined invocations with no attempt result | Spotting tests vanishing from lanes. |
| Time to unquarantine | Elapsed time from quarantine entry to returning blocking | Measuring remediation speed for flaky tests. |

Every rate must show its denominator and time window. Never compare rates across periods if selected test counts or retry policies changed without annotation.

### 14.1. Auditing Registry Changes

Log who added/removed quarantine entries, affected tests, linked issues, reasons, and timestamps. When a pattern starts matching newly added tests, CI should warn for scope review.

### 14.2. Monitoring Retries So Regressions Are Not Masked

Track both first-attempt pass rate and final pass rate. If final pass rate stays high while first-attempt pass rate drops, the suite is leaning harder on retries even though pipelines remain green.

## 15. Diagnosing Common Issues

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Report shows pass though test failed | Aggregator keeps only final status. | Inspect attempt history and `first_attempt_status`. |
| Quarantine count rises with no results | Test excluded from lane without manifest record. | Reconcile quarantine registry against planned invocations. |
| Quarantined test shows skipped despite running | Reporter wrote disposition into execution status. | Separate `execution_status` and `disposition`. |
| Test vanishes after adding marker | Lane filters excluded test from every job. | Inspect selection filters for blocking and quarantine lanes. |
| Retries inflate total test count | Attempts counted as new invocations. | Use shared `invocation_id` and distinct `attempt_id`. |
| Passing rerun used to replace failed run | Two runs merged or old report overwritten. | Inspect `run_id`, `rerun_of_run_id`, and source revision. |
| Quarantines linger unhandled | Missing owner, expiry, or review gate. | Check registry and expired-entry reports. |
| Infra retries counted as flaky tests | Missing retry reason differentiation. | Classify assertion, infra, timeout, and worker loss. |
| Test quarantined unintentionally | Overly broad pattern/tag. | List all matched tests before applying pattern. |

When investigating, keep raw reports, attempt IDs, workers, source revisions, policy snapshots, and evidence. Do not inspect only dashboard summaries, which may already reflect applied retry/quarantine policies.

## 16. Protecting Report Integrity

Quarantine and rerun reporting directly impacts release decisions. Ensure:

- Original attempt results are never altered or deleted after recording.
- Every rerun has an appropriately scoped run ID or attempt ID.
- Duplicate deliveries do not create extra attempts.
- Policy snapshots are stored per run.
- Quarantine entries require owner, issue, reason, and expiry.
- Non-blocking results remain visible in roll-ups.
- Missing results are never auto-converted to pass or skip.
- Raw framework reports and artifacts carry checksums/retention.
- Reports display source revision and execution timestamps.
- Policy changes maintain an audit trail.

Never place secrets, tokens, cookies, or personal data in quarantine reasons, test IDs, or reports. Artifacts containing sensitive data must be redacted and access-controlled.

## 17. Quarantine and Rerun Report Review Checklist

### Quarantine

- [ ] Quarantine is represented via a dedicated disposition field.
- [ ] Execution status still reflects actual observed results.
- [ ] Entries include test ID, reason, issue, owner, creation date, and expiry.
- [ ] Scope, execution mode, and gate effect are explicit.
- [ ] Quarantined tests still appear in manifests/reports.
- [ ] Entry/exit criteria and overdue reviews are enforced.
- [ ] Patterns/tags are audited for match scope.

### Retry and Rerun

- [ ] Every attempt has a unique ID and sequence number.
- [ ] Retry reasons are stored.
- [ ] First attempt is never overwritten.
- [ ] Final resolution and flaky signal are calculated per versioned policy.
- [ ] Message delivery retries do not generate new attempts.
- [ ] Reruns create new runs linked back to original runs.
- [ ] Source revision and rerun scope are explicitly recorded.
- [ ] Retry budgets and idempotency are enforced.

### Reporting and Gates

- [ ] Blocking and quarantine health gates are displayed separately.
- [ ] First-attempt passes and passes-after-retry are distinguished.
- [ ] Denominators for all rates are published.
- [ ] Quarantined/disabled/skipped/not-run are separated.
- [ ] Missing results are never treated as passes.
- [ ] Raw reports, evidence, and policy snapshots are traceable.
- [ ] Release summaries specify which tests are non-blocking and why.

## 18. Maintaining in CI/CD

Version-control quarantine registries, retry policies, and report schemas. Orchestrators generate manifests and policy snapshots; workers emit attempt results; reporters preserve raw framework outputs; aggregators compute resolutions and gate effects; CI displays blocking summaries alongside quarantine health summaries.

Schedule periodic jobs to review expiring entries, quarantined tests lacking results, rising retry rates, and stably passing tests eligible to return to the main suite. Unquarantining requires updating the registry and verifying on an explicit source revision.

When upgrading frameworks or CI plugins, verify that `skipped`, `retried`, `failed`, and custom metadata still export properly. Confirm report parsers do not drop attempt history or quarantine dispositions across version upgrades.

A trustworthy report neither hides failing tests by altering statuses nor lets retries erase history. It tells you how tests ran, which policy governed them, whether reruns changed outcomes, and which rules drove gate decisions—keeping pipelines moving while maintaining full visibility into flaky test debt and residual risk.

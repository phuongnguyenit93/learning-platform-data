# Keeping Quarantined Tests Running and Monitored

When an intermittent or defect-affected test blocks a pipeline, the team may temporarily remove it from the mandatory quality gate so other changes can still be verified. However, if the quarantined test is also removed from execution schedules, the team loses signal on whether the bug persists, recurs, or has been fixed. Quarantine is only useful when the test **continues executing, results continue being recorded, and an accountable person is responsible for returning it to the main gate**.

In testing operations, quarantine is an intentional management state. It decouples the impact of an unreliable test from the build-blocking decision while maintaining observation to resolve the defect. This lesson presents how to design a separate execution schedule, preserve evidence, track metrics, set deadlines, and return tests to the quality gate in a controlled way.

## 1. What does quarantine mean?

A quarantined test remains in the test suite inventory and continues to be selected on a defined schedule. Its results are stored separately and displayed clearly, yet its failures do not directly fail the main gate while the quarantine remains active.

Distinguishing states:

| Handling | Does the test run? | Are results tracked? | Impact on main gate |
| --- | --- | --- | --- |
| Quarantine | Yes, in a designated lane or schedule | Yes, mandatory | Usually does not block the main gate; still raises alerts/defects |
| Skip | Does not run in that execution | Only has skipped status | Does not block the gate; produces no new evidence of behavior |
| Exclude from selection | Not selected into the suite | May not appear in reports | Does not block the gate and is easily forgotten |
| Expected failure (xfail) | Yes | Yes, classified per framework rules | Depends on xfail/xpass handling policy |
| Disable/remove | Does not run and may drop from inventory | No new results | Does not block the gate; high risk of losing control |

Quarantine does not mean declaring that the test passed or that the bug is permanently accepted. The status must indicate that risk remains, the test is still under observation, and remediation is required.

### When should a test be quarantined?

Quarantine may be appropriate when:

- A test is confirmed flaky and its failures do not consistently reflect the quality of the change under test.
- A known defect causes the test to fail, a ticket has been filed, and a fix plan exists.
- A dependency or environment is temporarily unstable so test results cannot serve as a reliable gate.
- The test is undergoing repair and continued data collection is needed to pinpoint failure conditions.

Do not quarantine merely because a red test is hard to investigate or slows down merges. If the test protects a critical flow such as authentication, payments, authorization, data integrity, or operational safety, removing its failure from the gate requires a risk assessment and compensating controls. An equivalent check can be kept in the main gate, change scope can be limited, or release approval can be required until the test is restored.

## 2. Limiting quarantine scope

Quarantine should apply to the smallest scope sufficient to address the issue. A test failing only on one browser can be quarantined on that browser; do not automatically quarantine every test in the entire suite. A failure occurring only on an experimental branch may require a different policy from a release branch.

When deciding scope, specify:

- Exact test ID or list of test IDs.
- Applicable branch, environment, browser, runner, or configuration.
- Quarantine reason and evidence of failing runs.
- Test level and criticality of the protected behavior.
- Alternative lane running the test and execution frequency.
- Which gates exempt the failure and which gates remain mandatory.

Avoid overly broad markers such as quarantining an entire directory or package when only one test has an issue. If a group must be quarantined, document the technical relationship among tests and inspect the inventory to ensure stable tests are not accidentally excluded.

## 3. Quarantine records need deadlines and accountable owners

Every quarantine entry requires an auditable record. At minimum, store:

| Field | Content |
| --- | --- |
| Test ID | Stable identifier of the test or test group |
| Reason | Flaky, product defect, environment issue, or verified reason |
| Evidence | Run ID, log/report, failure signature, and defect link |
| Owner | Person or team responsible for fixing and tracking |
| Created at | Timestamp when quarantine started |
| Expires at | Expiration date or mandatory review date |
| Scope | Applicable branch, environment, runner, browser, and pipeline types |
| Execution policy | Schedule, trigger, lane, and expected execution count |
| Gate policy | How failures are handled during quarantine |
| Exit criteria | Conditions to end quarantine |
| Risk/mitigation | Risk introduced by isolation and compensating controls |

Illustrative metadata example:

~~~yaml
quarantine:
  test_id: "CHECKOUT-042"
  reason: "flaky-timeout"
  issue: "QA-1842"
  owner: "checkout-test-team"
  created_at: "2026-12-11"
  expires_at: "2026-12-25"
  scope:
    branches: ["main", "release/*"]
    environments: ["staging"]
  execution:
    on_pull_request: true
    scheduled: "nightly"
    capture_evidence: true
  gate:
    blocking: false
    report_failure: true
  exit_criteria:
    - "root_cause_fixed"
    - "stable_runs_verified"
    - "owner_approval"
~~~

This is an illustrative structure, not a mandatory schema of any specific framework. Use the format and fields supported by your organization's test management system. Never store tokens, passwords, or sensitive data in the record.

Never create open-ended quarantines. If the expiration date arrives without a completed fix, the owner must re-evaluate evidence, risk, and completion schedule; an authorized person must approve an extension with justification and a new review date. Overdue or ownerless entries must be surfaced on dashboards as governance issues.

## 4. Designing a separate execution lane

A common model splits the suite into two lanes:

1. **Required lane:** runs tests that are sufficiently reliable, where failures block the quality gate.
2. **Quarantine lane:** runs quarantined tests, storing results and evidence; failures are reported, trigger alerts or tickets, but do not directly block the main gate per approved policy.

~~~mermaid
flowchart TD
    A[Commit or pull request] --> B[Select tests from inventory]
    B --> C[Required lane]
    B --> D[Quarantine lane]
    C --> E{Required tests pass?}
    E -->|No| F[Quality gate fails]
    E -->|Yes| G[Main gate passes]
    D --> H[Run quarantined tests]
    H --> I[Collect reports and evidence]
    I --> J[Dashboard, alerts, and defects]
    G --> K[CI decision based on main gate]
    J --> L[Owner investigates and fixes]
    L --> M[Evaluate criteria to return to gate]
    M --> C
~~~

The quarantine lane needs an execution schedule close enough to the changes being tested. Options include:

- Running on every pull request for tests related to changed modules or files.
- Running the full quarantine suite daily or multiple times per day depending on risk.
- Running after deployment to staging to observe interactions with new artifacts.
- Running bounded repetitions on a control runner or configuration when measuring stability.

Do not let tests run only when the owner remembers. Schedules must be automated, with alerts sent to designated recipients if jobs fail to run or reports are missing.

## 5. Keeping quarantine results separate yet traceable

Quarantine lane reports need to retain complete data just like normal runs:

- Test ID, test run ID, execution ID, attempt ID, and shard ID.
- Commit SHA or artifact digest, branch, and pipeline run.
- Runner image, runtime, browser, environment, and configuration.
- Dataset revision, seed, and concurrency if relevant.
- Per-attempt status, duration, retries, and failure signatures.
- Sanitized screenshots, logs, traces, or required reports.
- Linked quarantine record ID, issue, and owner.

Report summaries must distinguish at least these statuses:

| Status | Meaning |
| --- | --- |
| Passed in quarantine | Test ran and passed in the observed execution |
| Failed in quarantine | Test ran and failed; requires triage and investigation |
| Passed after retry | First attempt failed, subsequent attempt passed |
| Infra error | Runner or environment failed to produce an evaluable outcome |
| Not executed | Lane did not run or test was not selected |
| Expired quarantine | Quarantine entry reached review deadline without a decision |

A single pass in quarantine does not automatically prove the test is stable. A single failure is not necessarily a new bug; compare the failure signature and conditions against known defects. Still, every failure must remain visible in reports and dashboards.

## 6. Example integration with pytest and CI

Markers can distinguish tests in the required lane and quarantine lane. Example marker declaration in pytest configuration:

~~~ini
[pytest]
markers =
    quarantined: test continues to run in a non-blocking monitoring lane
~~~

Attach markers and ticket references directly in the test:

~~~python
import pytest

@pytest.mark.quarantined
@pytest.mark.issue("QA-1842")
def test_checkout_confirmation_after_payment():
    # Test still executes all steps and assertions.
    ...
~~~

The `issue` marker in this example must be registered or replaced with metadata used by the project. Do not remove assertions just to make tests pass; the goal is to observe real outcomes in a separate lane.

The required lane can select all tests without the marker:

~~~bash
pytest -m "not quarantined" --junitxml=reports/required.xml
~~~

The quarantine lane selects tests carrying the marker:

~~~bash
pytest -m quarantined --junitxml=reports/quarantine.xml
~~~

Condensed GitHub Actions workflow example:

~~~yaml
jobs:
  required-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run required tests
        run: pytest -m "not quarantined" --junitxml=reports/required.xml
      - name: Upload required report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: required-test-report
          path: reports/required.xml

  quarantine-monitor:
    needs: required-tests
    if: always()
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run quarantined tests
        id: quarantine
        continue-on-error: true
        run: pytest -m quarantined --junitxml=reports/quarantine.xml
      - name: Record quarantine result
        if: always()
        env:
          QUARANTINE_OUTCOME: ${{ steps.quarantine.outcome }}
        run: echo "Quarantine test step: $QUARANTINE_OUTCOME" >> "$GITHUB_STEP_SUMMARY"
      - name: Upload quarantine report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: quarantine-report
          path: reports/quarantine.xml
~~~

This is a structural example. Projects need to create the reports directory beforehand and verify runner behavior matches the pytest/Actions versions in use. The quarantine execution step uses **continue-on-error** so its failure does not abort the job; step outcome and the JUnit report must still be preserved so dashboards detect test failures. **if: always()** allows the lane to run after the required job fails, though pipelines must bound duration and resources to avoid unnecessary runs when the entire workflow is cancelled.

Critically, workflow success status must never be interpreted as "all tests passed." Required gate status and quarantine monitoring must be displayed separately. If the quarantine report is not generated or upload fails, record missing evidence; never treat it as a successful run.

## 7. Ensuring the quarantine lane actually continues running

A policy only holds value when consistently enforced. Check for conditions where tests get forgotten:

- Do test filters accidentally exclude quarantined tests from every job?
- Does the workflow run when the required lane fails, times out, or is retried?
- Are nightly schedules disabled when a branch has no new commits?
- Are tests skipped due to markers, tags, path filters, or environment conditions?
- Do runners have enough resources to run the quarantine suite?
- Do jobs time out before reaching the tests or before uploading reports?
- Are reports linked to the right commit and quarantine record?

Track **execution coverage** of the quarantine lane:

Execution coverage = actual executions / planned executions × 100%.

For example, if a test must run on 20 pull requests touching related changes and 5 nightly runs, total planned executions are 25. If only 20 valid execution records exist, coverage is 80%. Investigate the cause of the 5 missing runs: workflow did not trigger, faulty test selection, runner error, or report upload failure.

Never use the count of tests annotated with the marker as proof that tests actually ran. Only an execution record with valid status and metadata proves an execution occurred.

## 8. Dashboard and metrics to monitor

A quarantine dashboard should surface both test status and the health of the monitoring mechanism itself:

| Metric | Meaning | Operational question |
| --- | --- | --- |
| Active quarantine count | Number of tests currently quarantined | How many tests sit outside the main gate? |
| Quarantine age | Time elapsed since quarantine began | Which tests have been quarantined too long? |
| Execution coverage | Actual executions vs. planned executions | Are tests continuing to run on schedule? |
| First-attempt failure rate | Rate of first attempts failing | Is the test improving or deteriorating? |
| Retry rate | Rate of executions requiring retries | Do results depend on retries? |
| Final failure rate | Rate of executions still failing after retries | Is there an unresolved defect? |
| Evidence completeness | Rate of failures having required reports/logs/evidence | Is there enough data to investigate? |
| Expired/ownerless count | Entries overdue or lacking an owner | Are any quarantined items abandoned? |
| Time to resolution | Time from quarantine to restoration | How fast is the team clearing backlog? |

Show counts alongside rates, time windows, scopes, and statuses. A test run only twice should not be presented with a 0% failure rate as if it had high confidence. When retries occur, report both first-attempt and final outcomes.

Include an actionable list: test ID, owner, ticket, start date, expiration date, last run, last failure, days since last run, and re-entry criteria. A dashboard is not just charts; it must make clear who needs to do what next.

## 9. Handling results during quarantine

Each quarantine lane run should be processed according to its outcome:

**When a test fails:**

- Save reports, logs, and evidence like a normal test failure.
- Compare the failure signature against known defects.
- If it is a known bug, update the ticket and trend.
- If there are signs of a new bug or expanding blast radius, re-evaluate risk and gate policy.
- If the failure relates to the environment, assign action to the environment owner rather than merely labeling it flaky.

**When a test passes:**

- Record the passing attempt and execution conditions.
- Never automatically clear quarantine after a single pass.
- Continue running on schedule to accumulate representative evidence.
- Compare with baseline and verify the test still covers the protected behavior.

**When the lane does not run or reports are missing:**

- Record status **not executed** or **evidence missing**.
- Alert the lane owner and test owner.
- Restore the schedule or fix the upload mechanism.
- Never update metrics as though the test passed.

If a quarantined test uncovers a severe new defect, non-blocking policy must not prevent raising an alarm. Severity may be escalated, a release review required, or deployment paused per organizational incident/risk processes. Quarantine changes only how the gate scores that test—it never diminishes the severity of evidence.

## 10. Deadlines, reviews, and handling overdue quarantines

Each quarantine entry requires an expiration date or mandatory review milestone. Before the deadline, the owner should:

1. Review execution history and failure signatures.
2. Check ticket status, fix progress, and blocking dependencies.
3. Assess risk of keeping the test outside the gate.
4. Confirm schedule and evidence collection are still working.
5. Choose to restore, extend with justification, or replace the test.

Do not auto-extend merely because the test continues failing. Extensions require an owner, justification, residual risk, compensating controls, and a new review date. Overdue items must be prominently highlighted in operational reports and escalated per team policy.

A simple lifecycle state model:

| Status | Meaning |
| --- | --- |
| Proposed | Quarantine proposed, not yet effective |
| Active | Approved and running in the monitoring lane |
| Review due | Review deadline reached |
| Overdue | Past deadline without a decision |
| Ready to restore | Technical criteria met, awaiting confirmation |
| Restored | Returned to the required gate |
| Replaced/retired | Replaced or removed with documented decision and evidence |

Do not erase history when status changes. Retain start date, end date, reason, approver, and links to verification results.

## 11. Criteria for returning a test to the quality gate

Restoration decisions must be based on root cause and risk level, not solely on recent pass counts. Common criteria include:

- Root cause identified and fixed, or risk mitigated via an approved plan.
- Regression verification confirms the original defect no longer appears.
- Test runs stably across representative conditions: relevant runners, browsers, environments, concurrency, and data.
- First-attempt failure and retry rates lie within suite policy thresholds.
- Evidence and reports are completely collected.
- Owner and authorized approver confirm scope, restoration date, and gate policy.

No single fixed pass count fits every test. A critical test, one with rare failures, or one sensitive to multiple environments requires broader evidence than a low-risk test. Criteria can specify minimum executions, CI cycles, runners to cover, and upper confidence bounds; values must derive from risk and baseline.

A restoration process may use two stages:

1. **Canary restore:** run the test on a limited branch or pipeline with the gate turned on for a narrow scope while monitoring reports.
2. **Full restore:** once canary meets criteria, return the test to the required lane for full scope and remove quarantine markers via review.

Continue monitoring for a period after restoration to confirm no new regressions arise. If flakiness recurs, reopen investigation and record new quarantine history or update the existing record per audit policy; never delete prior history.

## 12. Managing risk while a test sits outside the main gate

During quarantine, the organization accepts reduced protection across part of the test scope. Document:

- Behavior or risk originally protected by the test.
- Impact if a corresponding defect escapes during quarantine.
- Alternative checks remaining active.
- Which releases or changes require manual review.
- Approver and duration of risk acceptance.

For tests protecting critical behaviors, do not let all layers of control vanish. Maintain an equivalent contract test, a smaller smoke test, documented manual verification, or another gate in the same release flow. Alternative checks must genuinely test the relevant behavior; a health check confirming a service is alive does not replace a test verifying payment correctness or authorization.

If no reasonable alternative exists, the quarantine decision may require restricting releases or obtaining explicit risk approval. Never assume every flaky test can be dropped from the gate without impact assessment.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating quarantine as skip | Loss of fresh data, unknown whether test stabilized | Run in a dedicated lane on a clear schedule |
| Missing owner or expiry | Test quarantined indefinitely | Mandate owner and review date |
| Reporting only green CI status | Quarantine failures hidden | Display required gate and quarantine health separately |
| Retrying until pass and dropping first attempt | Masks flaky behavior | Store every attempt and first-attempt failure rate |
| Treating missing reports as pass | Loss of observability | Mark evidence missing and alert |
| Quarantining an entire package for one test | Excessive drop in test coverage | Scope to test ID and failure conditions |
| Auto-restoring after one pass | Returns unstable test to the gate | Use risk-based criteria and multi-run evidence |
| Quarantining critical tests without compensation | Creates release protection gap | Assess risk and maintain alternative controls |

## 14. Completion criteria

A quarantine process is operational when:

- Tests remain in inventory and run automatically per defined schedule or trigger.
- Test failures are separated from the main gate per clear policy while remaining visible in reports and dashboards.
- Each entry includes test ID, reason, evidence, owner, issue, scope, start date, expiry, and exit criteria.
- Required lane and quarantine lane maintain separate results while linking to the same commit/artifact and test run.
- Execution coverage, failure rate, retries, evidence completeness, quarantine age, and overdue items are monitored.
- Unexecuted jobs, unselected tests, or failed report uploads are surfaced as missing observability, not pass.
- Risk of excluding a test from the gate is evaluated and compensated when needed.
- Test restoration relies on root cause, stability evidence, approval, and post-restoration monitoring.

Select a currently quarantined test and trace its full lifecycle: verify the record and owner, check whether the test runs in its separate lane, inspect per-attempt reports, check alerts and expiration dates, and determine criteria for returning the test to the gate. If you cannot locate the latest execution or an accountable owner, the quarantine mechanism is incomplete. The goal is to preserve quality signal throughout quarantine and fully restore the test's protective role once the cause is resolved.

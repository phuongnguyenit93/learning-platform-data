# Detecting Retry Passes That Mask Failure Signals

A test that fails on its initial run yet passes after a retry often leaves the pipeline green. If reporting saves only the final status, the team may assume the test is stable and the change has been successfully verified. In reality, the initial run detected a signal worth investigating: a product bug may surface intermittently, the test may depend on timing or shared state, or test infrastructure may have experienced an incident.

Retries are a useful mechanism for handling certain transient errors and gathering extra evidence. However, a retry pass does not erase the prior failure. Results must be preserved at the attempt level, aggregated at the logical test level, and published with both first-attempt pass rates and post-retry outcomes. That way, pipelines can proceed per policy without stripping quality owners of stability signals.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service, spotting retry passes helps teams catch flaky tests, environment errors, and timing-dependent defects. This lesson covers attempt tracking, failure categorization, retry policy design, metric calculation, CI/CD integration, and investigating cases where the final result passes while the first run failed.

## 1. What Is a Retry Pass?

A retry pass happens when a logical test has at least one failing attempt followed by a passing attempt. For instance, a login test times out on the first try and passes on the second.

That outcome differs from a test that consistently passes on the first try:

| Logical Test | Attempt 1 | Attempt 2 | Aggregated Outcome |
|---|---|---|---|
| TC-AUTH-001 | Passed | None | Passed on first attempt |
| TC-AUTH-004 | Failed: timeout | Passed | Passed after retry |
| TC-ORDER-009 | Failed: assertion | Failed: assertion | Failed after retry |
| TC-ASYNC-002 | Interrupted | Not re-run | Inconclusive/interrupted |

A test passing only after retry may still indicate a real issue. Failures can depend on load, request ordering, caching, race conditions, or data state. Saving only the final status erases the distinction between stable passes and passes following failures.

## 2. Distinguishing Attempts from Logical Tests

A logical test is a test case with a defined objective and input scenario. Each execution try creates a separate attempt.

Preserve these identifiers:

- Test case ID: Identifier of the test in the suite.
- Logical execution ID: A specific selection of that test within a run.
- Attempt ID or attempt number: The individual execution try.
- Run ID: The CI/test execution batch enclosing the logical test.
- Commit/build revision: Source code under verification.
- Worker/shard: Where the attempt ran.

For example, `TC-ORDER-009` in `RUN-18420` has attempt 1 on `worker-02` and attempt 2 on `worker-05`. This remains one logical test inside one run, not two independent test cases. Total test counts must never add both attempts together as two tests.

If a retry spawns a new run or re-executes the whole pipeline, that may be a pipeline rerun rather than a retry of the same logical execution. Store parent/child run links to distinguish them.

## 3. Why Retry Passes Mask Failures

When CI cares only about final exit codes, a passing attempt turns the job green even though an earlier attempt caught a bug. This introduces several risks:

- Intermittent defects can slip past release gates.
- Flaky tests persist and erode trust in the suite.
- Recurring environment errors go unnoticed because retries hide the pattern.
- Pass rates appear inflated when computed solely from final outcomes.
- Investigators lose access to artifacts from the first attempt.
- Teams grow accustomed to retries and ignore warnings instead of fixing root causes.

An initial failure does not automatically prove a product defect. Still, it is a real execution event that occurred and must be retained, categorized, and explained. A retry pass is supplemental evidence, not justification to discard the failure.

## 4. Distinguishing Flaky Tests, Transient Errors, and Intermittent Defects

Similar-looking outcomes can stem from very different causes:

| Category | Characteristics | Example |
|---|---|---|
| Flaky test | Same revision and equivalent conditions yield unstable outcomes due to test or system | Order-dependent test, fixture race |
| Transient infrastructure failure | A dependency or runner suffers a brief disruption | Sandbox broker briefly drops connections |
| Intermittent product defect | Incorrect product behavior appears only under certain timing/load/state | Two concurrent requests create duplicate records |
| Test setup failure | Test fails to reach assertions due to bad setup | Fixture seeding fails, service unready |
| External dependency instability | Systems outside test control change or respond inconsistently | Third-party provider sandbox times out |

Do not label a test flaky simply because it failed once and passed on retry. Inspect failure signatures, environments, data, and equivalent history. A product defect that fails to reproduce on the second try is still a defect.

## 5. Storing Outcomes at Two Levels

Store attempt results and logical test results separately.

**Attempt result** records exactly what happened in one try: passed, failed, timed out, cancelled, interrupted, or setup error.

**Logical test result** aggregates attempt history under policy: passed on first attempt, passed after retry, failed after retry, blocked, interrupted, or inconclusive.

Example:

~~~json
{
  "test_id": "TC-ORDER-009",
  "logical_execution_id": "LEX-18420-009",
  "run_id": "RUN-18420",
  "final_status": "PASSED_AFTER_RETRY",
  "first_attempt_status": "FAILED",
  "attempts": [
    {
      "attempt": 1,
      "status": "FAILED",
      "failure_category": "TRANSIENT_TIMEOUT",
      "worker": "worker-02",
      "artifact_ref": "RUN-18420/TC-ORDER-009/attempt-1"
    },
    {
      "attempt": 2,
      "status": "PASSED",
      "failure_category": null,
      "worker": "worker-05",
      "artifact_ref": "RUN-18420/TC-ORDER-009/attempt-2"
    }
  ]
}
~~~

This structure is illustrative. Production schemas should also retain timestamps, durations, revisions, fixtures/seeds, environments, and retry reasons. Never overwrite the first attempt's status with `final_status`.

## 6. Never Erase the First Failure

Every attempt should retain:

- Start/end timestamps and duration.
- Worker, shard, container, or runner identity.
- Commit/build and test suite revision.
- Inputs, fixture version, random seed, and namespace.
- Failure category, exception, and assertion message.
- Logs, traces, screenshots, reports, and diagnostics.
- Retry decision, policy version, and retry reason.
- Relationship to logical execution and prior attempts.

If the first attempt fails to upload artifacts because the runner died, mark evidence status as missing or partial. Never fabricate artifacts or infer failure reasons from a subsequent attempt.

Artifacts should follow paths segmented by run, test, and attempt. Example:

~~~text
RUN-18420/
  TC-ORDER-009/
    attempt-1/
      result.json
      test-report.xml
      application.log
      trace.json
    attempt-2/
      result.json
      test-report.xml
      application.log
    logical-summary.json
~~~

Retention policies should keep failed initial attempts long enough for trend and defect analysis. Never delete a failed attempt simply because a later attempt passed.

## 7. Calculating First-Attempt Pass Rate and Final Pass Rate Separately

A dashboard showing only final pass rate makes a suite look healthier than it actually is. Report at least two metrics:

- First-attempt pass rate = logical tests passing on the first attempt / logical tests reaching a terminal test outcome (pass or fail) on the first attempt.
- Final pass rate = logical tests with aggregated pass outcome / logical tests reaching a terminal test outcome under policy (passed first, passed after retry, or final failed).
- Retry rate = logical tests with two or more attempts / logical tests started.
- Retry recovery rate = logical tests failing the first attempt yet passing later / logical tests failing the first attempt that were retried.
- Retry exhaustion rate = logical tests still failing after exhausting retry allowance / retried logical tests.

Publish definitions and denominators clearly. Tests blocked before the first attempt do not enter the first-attempt pass rate denominator. Setup/runner errors before the test actually runs should be counted separately as infrastructure/setup failures, not assertion failures. Interrupted tests without terminal results should not be silently folded into passes or failures. Final pass rate excludes blocked, not run, interrupted, or inconclusive tests; those categories must appear separately in the execution summary.

## 8. Metric Calculation Example

Suppose a run selects 100 logical tests:

- 90 tests pass on the first attempt.
- 10 tests fail on the first attempt.
- Of the 10 failing tests, policy retries 7 tests.
- 5 of the 7 retried tests pass; 2 still fail.
- The remaining 3 failing tests are not retried because their failure category is non-retryable.

Results:

| Metric | Formula | Value |
|---|---:|---:|
| First-attempt pass rate | 90 / 100 | 90% |
| Retry rate | 7 / 100 | 7% |
| Retry recovery rate | 5 / 7 | 71.4% |
| Final pass rate | 95 / 100 | 95% |
| Final failed logical tests | 5 / 100 | 5% |

The final pass rate is 95%, yet only 90% passed on the first try. The five tests passing after retry must still appear in a dedicated report. The three non-retried tests remain final failures because policy rejected retrying them; do not exclude them from statistics.

If tests are blocked or interrupted, add those buckets and adjust denominators per published definitions. Do not compare two runs if metric formulas differ.

## 9. Failure Category Must Govern Retries

Not all failures should be retried. Categorize before deciding:

| Failure Category | Auto Retry? | Rationale |
|---|---|---|
| Assertion/product behavior mismatch | Usually no | Retrying can mask defects |
| Deterministic validation error | No | Same input will keep failing |
| Known transient runner/network error | Conditional | Can recover once environment stabilizes |
| Dependency unavailable | Conditional | Retry only after confirming dependency readiness |
| Test setup/fixture failure | No blind retry | Must fix setup or classify as infra |
| Timeout | Depends on phase and evidence | Could be load, deadlock, or dependency failure |
| Worker lost | Conditional | Must verify old attempt stopped and inspect side effects |
| Unknown | No unbounded retries | Gather diagnostics and triage |

Retries should apply only to well-defined categories with matching corrective tracking. When an assertion fails due to wrong output, retrying does not convert that outcome into evidence of a stable pass.

## 10. Designing a Bounded Retry Policy

A retry policy must specify:

- Which failure categories are retryable.
- Maximum attempts, counting the initial attempt.
- Total deadline for the logical test.
- Backoff and jitter if multiple workers may retry simultaneously.
- Readiness checks before the next attempt.
- How fixtures are created or restored.
- Immediate-stop conditions.
- How attempts and artifacts are recorded.
- Aggregated status when retries pass or exhaust.

Illustrative policy example:

~~~yaml
retry_policy:
  max_attempts: 2
  retryable_categories:
    - TRANSIENT_NETWORK
    - RUNNER_INTERRUPTED_BEFORE_ASSERTION
  non_retryable_categories:
    - ASSERTION_FAILURE
    - DATA_INTEGRITY_FAILURE
    - AUTHORIZATION_FAILURE
  backoff:
    initial_ms: 500
    multiplier: 2
    max_ms: 2000
    jitter: true
  total_deadline_seconds: 90
  preserve_all_attempts: true
~~~

`max_attempts` here counts total attempts including the first. Policies must fit test durations and pipeline SLAs. Never raise retry counts simply to inflate green percentages.

## 11. Pre-Retry Safety Checks

Before launching the next attempt, verify:

1. The prior attempt has terminated or is confirmed inactive.
2. The failure category is on the retryable allowlist.
3. Sufficient time remains in the total deadline.
4. Dependencies have recovered or the transient issue has cleared.
5. Fixtures and resources are safe to reuse.
6. No unresolved side effects remain from the prior attempt.
7. Artifacts from the prior attempt are flushed or marked missing.
8. Retry decision and rationale are logged.

If a runner disconnects, do not assume the old process terminated. Check run state and resource ownership so two attempts do not manipulate the same data or environment concurrently.

## 12. Avoiding Duplicate Side Effects on Retry

A test may submit orders, trigger payments, publish events, or delete data. If the first attempt times out after the server already processed the request, a retry can execute the side effect a second time.

Before retrying a test with side effects:

- Use dedicated data namespaces keyed by logical execution.
- Inspect the operation status of the previous attempt.
- Use idempotency keys when supported by the contract.
- Check whether transactions/events committed.
- Clean up or restore fixtures through verifiable steps.
- Never start a new attempt while the previous one is still running.
- Log distinct request/operation IDs across attempts.

Do not blindly reset data if resetting erases evidence or affects another run. When an outcome is ambiguous, reconcile state before deciding to retry.

## 13. Distinguishing Test Retries from Pipeline Reruns

A test retry is typically a new attempt of the same logical test inside the same run under a defined policy. A pipeline rerun creates a new run that may re-execute all or part of the suite.

| Characteristic | Test Retry | Pipeline Rerun |
|---|---|---|
| Run ID | Usually unchanged | New Run ID |
| Logical test | Unchanged | May create new logical executions |
| Attempt history | Appended to the same logical execution | Stored in new run, linked to parent run |
| Purpose | Handle policy-allowed failures | Re-verify a revision/run or environment fix |
| Metrics | Contributes to retry rate | Tracked as rerun rate separately |

Do not fold pipeline reruns into retry attempts when they are separate runs. If rerunning the same commit, record the reason and parent/trigger relationship so trends stay accurate.

## 14. Assigning Aggregated Statuses That Reflect Retry Passes

A useful status set:

| Logical Result | Condition |
|---|---|
| PASSED_FIRST_ATTEMPT | First attempt passed |
| PASSED_AFTER_RETRY | Prior attempt failed/interrupted, later attempt passed |
| FAILED_FINAL | No attempt passed within retry policy |
| BLOCKED | Unable to start due to prerequisites |
| INTERRUPTED | Started without reaching a terminal result |
| INCONCLUSIVE | Insufficient evidence to conclude |
| QUARANTINED | Test temporarily non-blocking by policy, yet still tracked |

Quarantine is a suite-management status, not a test execution result. A quarantined test still needs attempt outcomes and a linked defect/owner. Never convert quarantine into a pass.

If CI supports only binary pass/fail, keep job exit codes aligned with policy while emitting separate reports or checks for retry-passes. For instance, a pipeline can proceed while raising an `unstable` warning or requiring review when first-attempt failures exceed a threshold.

## 15. Deciding Whether the Pipeline Turns Green After Retry

This is an organizational policy decision, not something left to framework defaults.

Options include:

- **Strict first-attempt gate:** Any critical test failing its first attempt fails the gate, even if a retry passes.
- **Conditional retry gate:** Only verified infrastructure failures are retried and allowed to pass the job with a warning.
- **Final-result gate with instability signal:** Jobs may pass after retry, while a separate check reports retry-pass counts against accepted thresholds.
- **Quarantine gate:** Quarantined tests do not block gates for a time-boxed period, with explicit risk owners and follow-up.

For tests guarding data integrity, payments, authorization, or critical invariants, consider stricter gates. Never let a final green status mislead reviewers into thinking no failures occurred.

## 16. Analyzing the First Failure Before Retrying

When the first attempt fails, capture its failure signature and perform baseline checks before re-running:

- Which assertion or exception occurred?
- Did the failure occur before or after the request was sent?
- Were the service and dependencies healthy?
- Did the timeout happen on the client, server, or runner?
- Had the test modified data or produced side effects?
- Did parallel tests share any resources?
- Did seed, worker, shard, or timing differ from stable runs?
- Are logs/traces sufficient to correlate requests with operations?

If the failure shows a wrong product assertion, open or link a defect and keep the failure visible. Extra attempts may be run to gauge reproducibility, but never convert the aggregate outcome into a stable pass just because a later try succeeded.

## 17. Investigating Flaky Tests Across History

A flaky candidate should be analyzed across multiple equivalent runs. Track:

- First-attempt failure rate by test ID.
- Passed-after-retry rate.
- Failure category per attempt.
- Worker, shard, OS, browser, and environment.
- Seed, test data version, and concurrency.
- Duration and timeout phase.
- Correlation with commits, dependency upgrades, or config changes.

If a test fails on only one worker, examine runner images, resource pressure, or worker configuration. If it fails in parallel yet passes sequentially, inspect shared state and namespaces. If it starts failing after a dependency upgrade, check contract and timing shifts.

Avoid using a hard run-count cutoff to classify every test as flaky. Record confidence and observed conditions. Multi-run history under equivalent conditions is far more valuable than a single retry.

## 18. Example: Retry Pass Caused by a Race Condition

A test sends two requests updating the same resource. On the first attempt, one request returns 409 per contract, yet the database commits two versions. The retry passes because the two requests happened to serialize cleanly.

If reporting shows only the final pass, the concurrency bug gets missed. You must:

1. Preserve traces and database snapshots from the first attempt.
2. Confirm whether the two requests truly executed concurrently.
3. Inspect lock/version/transaction behavior.
4. Add a barrier synchronizing both requests at the critical section.
5. Assert the final invariant—for example, only one version transition commits.
6. Run against the buggy revision to confirm red.
7. Run post-fix for a bounded number of iterations to evaluate stability.

Here, a retry pass is not evidence that the bug vanished. It only shows the race did not trigger on the second attempt.

## 19. Example: Retry Pass Caused by Transient Infrastructure

An integration test fails because the test broker cluster refuses connections during a broker restart. The second attempt starts after a readiness gate passes and finishes cleanly.

To classify this as a transient infrastructure failure, collect evidence:

- Broker health/availability event matching the first attempt's timestamp.
- Failure occurred before business assertions ran.
- Second attempt used the exact same revision and scenario.
- Broker returned to ready before the retry began.
- No ambiguous side effects remained from the first attempt.
- Logs and test reports from both attempts are preserved.

You can record logical result `PASSED_AFTER_RETRY` with failure category `TRANSIENT_INFRASTRUCTURE`. Exclude this event from flaky product test counts, while tracking test-environment availability separately.

## 20. Managing Time-Boxed Quarantine

Quarantine keeps pipelines moving once a test is confirmed unstable, provided strict controls exist:

- Quarantine reason and supporting evidence.
- Linked defect or investigation ID.
- Responsible owner.
- Start date and review deadline.
- Continued execution in non-blocking mode where feasible.
- Alerts when the test fails or begins passing consistently again.
- Quarantine exit criteria.
- Documented risk acceptance if the test covers critical flows.

Never delete tests from suites or permanently disable them without an audit trail. Quarantine is never a final resolution; fix the root cause, restore the gate, and confirm stability.

## 21. Reporting Retry Passes to QA and Reviewers

Reports should show at minimum:

- Total logical tests and total attempts.
- Tests passing on the first attempt.
- Tests failing on the first attempt.
- Tests passing after retry.
- Final failing tests.
- Non-retried tests and reasons.
- Failure categories of first attempts.
- Retry policy/version and max attempts.
- Artifacts for every attempt.
- Quarantined tests and owners.
- First-attempt pass rate and final pass rate.

Summaries should include an interpretive note, e.g.: "The suite has a 98% final pass rate; 6% of logical tests required retries, of which 4 passed after retry. First-attempt pass rate is 92%; initial failures are being categorized." This prevents readers from assuming a green pipeline means zero instability.

## 22. Integrating Metrics into CI/CD

Emit metrics per run and over time:

| Metric | Usage |
|---|---|
| First-attempt pass rate | Pre-retry stability signal |
| Retry rate | How heavily the suite relies on retries |
| Retry recovery rate | Share of initial failures recovered by later attempts |
| Retry exhaustion rate | Share of tests still failing after exhausting retry allowance |
| Retry attempts per logical test | Repetition intensity per test |
| Failure category distribution | Distinguishing product/test/infra causes |
| Quarantined test count | Volume of non-gating tests |
| Retry-induced duration | Time overhead caused by retries |
| Artifact completeness | Ability to investigate initial failures |

Set thresholds by suite and criticality. Track trends across commits and releases rather than isolated runs. A sudden retry-rate spike after a dependency upgrade demands investigation even if final pass rate stays flat.

## 23. Prevent Retries from Distorting Test Selection and Coverage

Retries only re-execute already-selected tests. They cannot compensate for tests skipped by impact analysis, selection rules, or missing environments.

Reports should separate:

- Planned tests.
- Selected tests.
- Unselected tests and reasons.
- Blocked/interrupted tests.
- Logical tests with retries.
- Total attempts.

Never count retry attempts toward coverage as if they were additional test cases. If one test runs three times, coverage remains one logical test while attempts equal three.

## 24. Preserving Results When Jobs Are Cancelled or Runners Drop

Jobs may be superseded, time out, or lose runners after the first attempt. Record clearly:

- Did the first attempt reach a terminal outcome?
- Was a retry already scheduled?
- Does the old attempt still have running processes or side effects?
- Which artifacts uploaded, and which are partial/missing?
- Can the logical execution safely resume?
- Is the final outcome interrupted or inconclusive?

Do not start a retry until the prior attempt is confirmed stopped. If a request or transaction outcome is ambiguous, reconcile state before re-submitting. Retain cancellation events, run metadata, and any captured artifacts.

## 25. Testing Retry Policies with Deliberate Scenarios

Retry policies themselves require verification:

1. First-attempt assertion failure: must not auto-retry under non-retryable policy.
2. Transient runner/network error before assertions: retry only after verifying runner/dependency readiness.
3. First-attempt pass: no unnecessary attempts created.
4. Retry pass: aggregated outcome must be `PASSED_AFTER_RETRY`.
5. Retries exhausted: aggregated outcome is `FAILED_FINAL`.
6. Deadline reached: no new attempts started.
7. Prior attempt still running: prevent overlapping attempts.
8. Ambiguous side effect: require reconciliation before retrying.
9. Artifact upload failure: manifest marks missing/partial.
10. Cancelled job: preserve attempt history and incomplete status.

Verify both exit codes and reports. A green pipeline whose report cannot distinguish first-attempt passes from retry passes is a reporting deficiency.

## 26. Common Mistakes

**Saving only final status:** Initial failures vanish. Save attempt history and first-attempt results.

**Treating retry passes as stable passes:** Masks flakiness or defects. Use `PASSED_AFTER_RETRY`.

**Retrying every assertion failure:** Lets product bugs slip through gates. Retry only policy-approved categories.

**Unbounded retries:** Bloats pipelines and adds noise. Enforce max attempts and total deadlines.

**Dropping first-attempt artifacts:** Destroys investigation evidence. Stream logs/reports continuously keyed by attempt ID.

**Failing to verify the old attempt stopped:** Two attempts manipulate shared data simultaneously. Verify process and resource ownership.

**Retrying non-idempotent side effects:** Creates duplicate records or transactions. Reconcile operations and isolate data.

**Merging retries with reruns:** Corrupts metrics and breaks run lineage. Track Run IDs and logical executions separately.

**Quarantining without owners/deadlines:** Tests get forgotten indefinitely. Record defect, owner, and review date.

**Looking only at final pass rate:** Misses silent quality erosion. Surface first-attempt pass rate and retry rate.

**Counting attempts as test cases:** Distorts coverage. Track logical tests and attempts separately.

## 27. Checklist for Detecting Retry Passes Masking Failures

**When a test fails**

- [ ] Record attempt ID, run ID, revision, and worker.
- [ ] Save assertions, exceptions, logs, traces, and test reports.
- [ ] Determine whether failure occurred in setup, dependency, assertion, or teardown.
- [ ] Check side effects and request outcomes before retrying.
- [ ] Verify whether the failure category is eligible for retry.

**Before retrying**

- [ ] Prior attempt is stopped or confirmed terminal.
- [ ] Sufficient total deadline remains.
- [ ] Dependencies/readiness verified.
- [ ] Fixtures/resources are safe to reuse.
- [ ] Retry reason and policy version recorded.
- [ ] No unreconciled side effects exist.

**After retrying**

- [ ] Results and artifacts of all attempts preserved.
- [ ] Logical outcome recorded as `PASSED_AFTER_RETRY` where applicable.
- [ ] Initial failure never rewritten to a stable pass.
- [ ] First-attempt pass rate and final pass rate calculated separately.
- [ ] Investigation/defect opened if failure may reflect product behavior.
- [ ] Test monitored across equivalent runs.

**Periodically**

- [ ] Review retry rate and failure category trends.
- [ ] Audit quarantined tests, owners, and review deadlines.
- [ ] Confirm pipeline actually executes selected tests.
- [ ] Verify artifact retention and report schemas.
- [ ] Re-evaluate retry policies when suites or dependencies change.

## 28. Operational Principles

Preventing retry passes from masking failure signals relies on these principles:

1. **Preserve the first attempt:** Failures that occurred must remain in history.
2. **Separate result levels:** Attempt results and logical test results do not replace each other.
3. **Classify before retrying:** Retry only failure categories permitted by policy.
4. **Bound retries:** Enforce max attempts, deadlines, and stop conditions.
5. **Check safety:** Confirm prior attempts stopped and side effects are accounted for.
6. **Preserve artifacts:** Every attempt keeps its own logs, reports, and metadata.
7. **Publish both rates:** First-attempt pass and final pass rates must be viewed together.
8. **Avoid premature flaky labels:** Require multi-run history under equivalent conditions.
9. **Quarantine responsibly:** Require owners, deadlines, and risk controls.
10. **CI never hides signals:** A final green status must never erase instability alerts.

A retry pass can help a pipeline finish, but it does not un-happen the initial failure. When every attempt is stored, failures are classified, and metrics surface both initial and final outcomes, teams distinguish truly stable tests from those leaning on retries, investigate true causes, and protect the quality of subsequent test runs.

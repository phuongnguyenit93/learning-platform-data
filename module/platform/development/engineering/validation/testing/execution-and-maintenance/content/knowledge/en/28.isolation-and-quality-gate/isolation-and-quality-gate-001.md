# When to Quarantine a Test Temporarily and What Evidence Is Required

In a test suite, a test can sometimes produce unstable results, depend on a failing environment, or suffer from an issue in the test harness itself. In those cases, letting that test continue to block every pipeline can cause the team to lose the quality signal of the remaining tests. **Test quarantine** is a time-bound management measure: separating a test from the blocking condition of a quality gate while investigating and fixing the root cause, while still keeping the test under observation.

Quarantining does not mean confirming that a test is unimportant or that a bug has been accepted. A quarantined test still needs to be executed in an appropriate lane if possible, with its results retained, an accountable owner assigned, evidence documented for the decision, and a review deadline set. If a test is catching a reproducible product defect, quarantining it to make the pipeline green hides the risk instead of addressing it.

This article explains when to quarantine, when not to quarantine, the minimum evidence required, how to limit scope and duration, the impact on the quality gate, how to operate it in CI/CD, and the criteria for returning a test to the blocking gate.

## 1. What is test quarantine?

Test quarantine is a temporary state in which a test or group of tests is separated from the PASS/FAIL decision that blocks the main pipeline, while still being recorded and managed separately.

A common implementation approach:

- Normal tests run in the blocking lane, and their results directly affect the quality gate.
- Quarantined tests still run in a non-blocking lane, a scheduled job, or a diagnostic job.
- Results of quarantined tests are stored separately and displayed clearly on reports/dashboards.
- Each test has a reason, owner, start time, review deadline, and restoration criteria.
- If the deadline expires without resolution, the test must be reviewed/escalated per policy; it must not silently turn into an abandoned test.

Quarantine is a test governance state. It is not an assertion, not a retry mechanism, and not a conclusion that the test is useless.

## 2. Why is temporary quarantine needed?

An unstable test can generate false-red pipelines, causing the team to lose trust in the quality gate and drowning real product failures in noise. On the other hand, removing a test from the gate without keeping it under observation reduces effective coverage.

Quarantine can help:

- Keep the blocking suite's signal clear while fixing the test harness or environment.
- Prevent a test confirmed to have a setup/fixture bug from blocking all unrelated changes.
- Continue collecting data on failure frequency and conditions.
- Preserve the test, its history, and its defect link for restoration after the fix.
- Make visible the portion of coverage that is no longer protected by the blocking gate.

Quarantine is only justified when operational benefits are balanced with monitoring, risk compensation, and a time-bound remediation plan.

## 3. Distinguishing quarantine from skip, disable, and delete

| State | Meaning | Observability | Impact on gate |
|---|---|---|---|
| Quarantined | Temporarily separated from the blocking gate, still tracked separately | Must retain results, owner, and reason | Does not block the main gate; reported separately |
| Skipped | Not run in a specific run based on conditions/selection | May only have a skip reason | Provides no execution evidence |
| Disabled | Test is turned off in configuration or code | Easily forgotten without policy | Does not run and usually produces no new signal |
| Deleted | Test is removed from the suite | No remaining coverage | Test is lost unless replaced |
| Non-blocking | Still runs, but failures do not fail the pipeline | Results appear in the report | Does not block the gate, but must be distinguished from quarantine |

A quarantined test should still have an execution path and an easily identifiable status. If it is merely annotated as skipped and no longer executed, the team gathers no evidence to know whether the test has stabilized.

## 4. When can a test be temporarily quarantined?

Situations that can typically be considered:

- **Evidenced flakiness:** under the same build and equivalent conditions, the test alternates between pass and fail, with attempt data and an investigation hypothesis already captured.
- **Test harness defect:** an assertion, fixture, cleanup, selector, or synchronization inside the test is incorrect and does not reflect product behavior.
- **Unstable test environment:** a sandbox service, browser grid, runner, network, or test dependency is experiencing a confirmed incident.
- **Contaminated test data:** shared state, datasets, or namespaces have been altered so the test no longer runs under its intended preconditions.
- **External dependency disruption:** a sandbox/provider is unavailable and the test cannot evaluate the product at that time.
- **Outdated test:** a contract or flow has legitimately changed, and the test needs to be updated before continuing to block the gate.
- **Provable resource contention:** the test depends on an exclusive resource and is affected by parallel scheduling while it cannot yet be fixed immediately.

These cases still require triage. For example, "flaky" describes instability, not a root cause. A race condition in the product may also appear only some of the time; do not assume every non-reproducible failure is a test bug.

## 5. When should a test NOT be quarantined?

Do not quarantine merely to turn the pipeline green if:

- The failure reproduces consistently on a supported build and environment.
- The test detects a requirement violation, security boundary breach, or data integrity issue.
- The test shows a regression in a critical user journey.
- It has not yet been checked whether the issue is a product defect or a test harness issue.
- There is no owner, evidence, or review deadline.
- The test is a mandatory control for release/compliance and no approved replacement exists.
- Quarantine removes all coverage of a critical risk without approval.

If a test is detecting a product defect, handle it through the defect workflow. A faulty test harness can be separated from the gate while another test continues verifying the product behavior, provided the scope and reason are clearly documented.

## 6. Triaging the cause before deciding

| Cause category | Symptoms | Handling direction |
|---|---|---|
| Product defect | Behavior violates expected results, reproducible or backed by consistent evidence | Create/triage defect; keep gate according to severity |
| Test defect | Incorrect setup/assertion/selector/cleanup | Fix the test; quarantine temporarily if eligible |
| Infrastructure failure | Runner, browser grid, network, or sandbox has an incident | Link incident, check environment; rerun when recovered |
| Data contamination | Incorrect fixture/shared state or mutated by another test | Isolate/reset data; investigate ownership |
| External dependency | Provider/sandbox unavailable or changed outside control | Use stable sandbox/mock per contract or quarantine with monitoring |
| Unknown nondeterminism | Results vary and cause is unknown | Investigate; quarantine only temporarily and retain diagnostic runs |

If the cause is not yet known, record it as `UNKNOWN` or `UNDER_INVESTIGATION`. Do not relabel it as `TEST_FLAKY` as if the root cause had already been identified.

## 7. Distinguishing a flaky test from an intermittent product defect

A test that alternates between pass and fail can be caused by:

- Timing or race conditions in the application.
- Eventual consistency or asynchronous processing.
- Shared fixtures or test order.
- Clock, timezone, or random seed.
- Network/service dependencies.
- Resource contention on the runner.
- Assertions waiting on the wrong condition or using fixed sleeps.
- Product bugs dependent on load or execution scheduling.

Investigate by retaining every attempt along with commit/build, seed, test order, runner, parallelism, and logs/traces. Attempt reproduction in an isolated environment. If failures correlate with real concurrency or load, treat them as a potential defect signal—do not dismiss them just because a rerun passes.

## 8. Evidence threshold before quarantining

There is no single run-count threshold that fits every organization. Policy may require a minimum number of attempts, yet the decision also depends on severity, criticality, and evidence confidence.

A useful evidence set should answer:

- How many times has the failure occurred out of how many attempts?
- Are there both PASS and FAIL results on the same build/conditions?
- Are failures concentrated on a particular runner, shard, browser, or time window?
- Can it be reproduced when run in isolation?
- Does it reproduce when run in parallel?
- Is there evidence indicating the test harness or environment is the cause?
- Are there signs of a product defect?
- Which requirement/risk does the test protect?
- If removed from the blocking gate, which risk will no longer be detected?

For example, internal policy might require at least 10 recorded attempts with metadata before classifying a test as flaky. This is only an example of a policy threshold; for security or data integrity tests, a single failure may be enough to hold the gate and investigate.

## 9. Minimum evidence for a quarantine decision

A reviewable decision needs at least the following evidence groups:

| Group | Information to record |
|---|---|
| Identity | Test ID, suite, module, owner, defect/incident link |
| Build | Commit SHA, build ID, artifact version/checksum |
| History | Run ID, timestamp, attempt, pass/fail, retry history |
| Conditions | Runner, OS, runtime, browser, environment, parallelism |
| Data | Fixture/dataset version, seed, namespace, and preconditions |
| Failure | Assertion/exception, normalized message, stacktrace |
| Correlation | Request ID, trace ID, logs/metrics, and dependency status |
| Analysis | Known/unknown root cause, hypothesis, and confidence |
| Impact | Requirements/risks/coverage affected if quarantined |
| Governance | Owner, approver, start date, expiry/review date, remediation plan |

Evidence must be sanitized before sharing. Do not store tokens, cookies, passwords, or unnecessary personal data in tickets or reports.

## 10. Evidence of instability

For flaky tests, store the entire attempt history rather than only the last attempt:

- Total number of runs and pass/fail counts.
- Failure rate over a time window.
- Whether commit/build and artifacts were identical or different.
- Runner, shard, browser, and runtime.
- Test order, parallelism, and random seed.
- Duration, timeout, and resource metrics.
- Logs/traces around the time of failure.
- Isolated run results versus in-suite run results.
- Retry results and the first-attempt status.

Failure rate is only meaningful when the denominator and execution conditions are known. "Failed twice" is insufficient for comparison if one test ran 2 times while another ran 500 times.

Do not use a final passing retry to overwrite an initial failing attempt. Reports need to preserve both.

## 11. Evidence of environment or dependency failure

If the quarantine reason is infrastructure or an external dependency, record:

- Incident ID or incident notice.
- Affected service/provider and environment.
- Health checks, status pages, or timestamped metrics.
- Involved runner/node/browser grid.
- Sanitized network/DNS/connectivity errors.
- Whether other suites exhibit the same failure pattern.
- Timestamp when the dependency recovered.
- Rerun results after recovery.

If only one test fails while other tests sharing the same dependency pass, the environment hypothesis needs thorough verification. Do not blame the provider without relevant evidence.

## 12. Evidence of test harness or test data failure

If the test fails due to the test itself:

- Relevant test source and line numbers.
- Fixture setup/teardown.
- Assertions and expected/actual values.
- Selectors, wait conditions, or synchronization logic.
- Shared resources and test order.
- Data version/seed/namespace.
- Reproduction when run in isolation.
- Results after fixing the test harness.
- Regression test protecting against the fixed cause.

If a dataset is contaminated, prove the before/after state and identify the test or process that mutated it. A test should not remain quarantined long-term merely because a shared fixture is not properly reset.

## 13. Assessing criticality and coverage before quarantining

Before removing a test from the blocking gate, evaluate:

- Does the test protect security, privacy, financial, or data integrity?
- Is the test a mandatory release control?
- Is this the only test covering a critical requirement?
- Does another test cover the same behavior at an appropriate layer?
- Does the alternative test have the same oracle and detection strength?
- Can the quarantined test run in a separate blocking gate or pre-release gate?
- Has an authorized person accepted the residual risk?

A duplicated test in a smoke suite may be handled differently from the sole test verifying tenant access permissions. Criticality must be based on risk/requirement, not on execution time or how often the test fails.

## 14. Choosing the smallest quarantine scope

Quarantine only the unreliable slice:

- A single test case instead of an entire class.
- One browser/version instead of all browsers.
- One runner pool instead of the entire pipeline.
- One test data profile instead of the entire suite.
- One integration scenario instead of all integration tests.

If a common cause genuinely affects an entire group, that group may be quarantined, but scope evidence must be clearly recorded. Avoid tagging an entire package or turning off an entire suite because one case failed.

A small scope preserves maximum coverage and minimizes the behaviors removed from the gate.

## 15. Quarantine does not mean stopping execution

Prefer configuring quarantine so the test still runs in a non-blocking lane:

- Run after the blocking suite or on a diagnostic runner.
- Preserve test data isolation.
- Collect reports, logs, and traces like a normal test.
- Run on a schedule frequent enough to measure trends.
- Alert the owner when failures increase or conditions change.
- Clearly display quarantined tests on the dashboard.

If it cannot run on every pull request, it may run nightly or on another approved schedule. Reports should indicate the last run time and the interval without evidence.

## 16. Quarantine and the quality gate

The quality gate must expose quarantined tests as a limitation of evidence:

- `PASS`: all blocking checks in scope passed.
- `PASS_WITH_QUARANTINE`: blocking tests passed, but there are temporarily quarantined tests; residual risk is disclosed and approved per policy.
- `FAIL`: there is a product failure or gate violation.
- `BLOCKED`: conditions are insufficient for a reliable evaluation.
- `NOT_EVALUATED`: the gate has not run or lacks evidence.

Status names depend on the CI system. What matters is never silently converting `PASS_WITH_QUARANTINE` into a pure PASS while tests remain excluded from the gate.

Dashboards should display the count of quarantined tests, criticality, quarantine age, owner, expiry, last run, and affected risks—not just total PASS count.

## 17. Compensating coverage during quarantine

If a quarantined test protects a critical requirement, evaluate compensating controls:

- Another test checking the same requirement at a different layer.
- A contract test or component test with an equivalent oracle.
- Manual verification with a checklist and evidence.
- A smaller, deterministic test replacing the larger failing test.
- An additional gate for the release or target environment.
- Reducing release scope or delaying release if no alternative control exists.

Compensating controls must address the actual risk. A health check does not replace a security authorization test. A unit test does not always replace an integration test verifying transactions or message delivery.

Record the control, owner, deadline, and evidence. If no equivalent control exists, residual risk must be accepted by an authorized person or the gate must remain BLOCKED.

## 18. Owner, approver, and quarantine duration

Each quarantined test needs:

- An owner accountable for investigating and fixing.
- An approver authorized to accept the gate change.
- Quarantine start date.
- Review/expiry date.
- Linked defect or incident.
- Remediation plan and next steps.
- Affected risk/coverage.
- Restoration criteria.

Do not assign a generic team as owner if no specific person or role is accountable. If the owner changes, update the record. Quarantine without an expiry or review date easily becomes permanent.

Specific timeframes must follow organizational policy and criticality. For example, critical suite tests may be reviewed daily; lower-risk tests may be reviewed per sprint. Upon expiry, require an extension decision with justification, completion of the fix, or putting the gate into a warning/blocked state per policy.

## 19. Tracking age and renewal count

Recommended metrics:

- Current number of quarantined tests.
- Newly quarantined tests in the period.
- Restored tests.
- Median and maximum quarantine age.
- Number of extensions/renewals.
- Attempt pass/fail rate in the quarantine lane.
- Number of tests overdue for review.
- Affected requirements/criticality.
- Product defects detected in the non-blocking lane.

Repeated extensions signal that remediation is not progressing. Each extension requires a new justification, updated evidence, and approval. Escalation thresholds may be configured per policy so overdue tests are raised in release reviews.

## 20. Quarantine decision workflow

An applicable workflow:

1. Detect the failure and preserve first-attempt evidence.
2. Verify the exact build, environment, and test data.
3. Perform initial triage: product, test harness, infrastructure, data, dependency, or unknown.
4. Reproduce in a controlled way and compare against related tests.
5. Assess criticality and coverage.
6. Select the smallest quarantine scope if eligible.
7. Create a record with owner, approver, expiry, and remediation plan.
8. Move the test to a non-blocking lane while continuing to run/observe it.
9. Update the quality gate and residual risk.
10. Review periodically and restore the test when exit criteria are met.

If evidence shows a product defect, follow the defect workflow and hold the gate per policy. Do not use quarantine as a substitute for triage.

## 21. Example quarantine record

~~~yaml
quarantine:
  test_id: CASE-UI-042
  suite_id: SUITE-CHECKOUT-E2E
  status: QUARANTINED
  reason_category: TEST_HARNESS
  reason: "Element wait condition relies on fixed sleep"
  defect_id: TEST-1842
  owner: checkout-test-owner
  approver: qa-lead
  created_at: "2026-12-11T05:00:00Z"
  review_by: "2026-12-14"
  expiry: "2026-12-18"
  execution:
    lane: non_blocking_diagnostic
    schedule: nightly
    retain_all_attempts: true
  evidence:
    failing_runs:
      - RUN-2026-041
      - RUN-2026-042
    passing_runs:
      - RUN-2026-043
    environment: staging-chrome
    build: app-build-4.8.2
    failure_signature: ELEMENT_NOT_INTERACTABLE
  impact:
    requirement_ids:
      - REQ-CHECKOUT-12
    criticality: HIGH
    coverage_gap: "Checkout keyboard interaction lacks equivalent blocking E2E"
  mitigation:
    action: "Run component-level checkout validation in blocking lane"
  exit_criteria:
    - "Replace fixed sleep with state-based wait"
    - "Pass repeated runs on supported runner pool"
    - "Review evidence and remove quarantine tag"
~~~

This is an illustrative example. Actual fields, enums, and dates must follow your organization's schema and policy. Do not include secrets or personal data in the record.

## 22. Decision example: unstable UI test

A UI test intermittently fails with `ELEMENT_NOT_INTERACTABLE`.

Investigation shows:

- The test uses a fixed sleep.
- The element appears before the animation completes.
- Isolated runs usually pass, while parallel runs fail more easily.
- There is no evidence that the real product user flow is broken.
- An independent component test still verifies the business logic.

This specific UI test can be quarantined while replacing the fixed sleep with an element-state wait. The test continues running nightly in a non-blocking lane and retains all attempts. The blocking gate keeps the component test and other critical E2E tests. Once fixed, rerun on the supported runner pool, verify parallel execution, and return the test to the gate.

If investigation discovers that real users are also unable to interact with the element under similar conditions, it is a product defect and must not be dismissed as a test harness issue.

## 23. Decision example: API test failing due to an external dependency

A contract test calls a payment provider's sandbox. The sandbox returns 503 for a period and multiple tests fail together.

Evidence to capture:

- Incident ID or timestamped provider status/notice.
- Other tests sharing the sandbox showing a similar failure pattern.
- Sanitized request IDs and responses.
- Unchanged build and environment.
- Results once the sandbox recovers.
- Local contract or stub tests that can continue verifying internal mapping.

The sandbox availability check can be quarantined from the blocking gate during the incident while keeping internal contract tests active. Once the provider recovers, rerun the end-to-end test and close the quarantine. Do not infer that payment integration is safe solely because stub tests PASS.

## 24. Example where quarantine is NOT allowed: reproducible product defect

An authorization test consistently shows that a user in tenant A can read a record belonging to tenant B after a change.

This is a reproducible security boundary violation. Do not quarantine the test to turn the pipeline green. You must:

- Hold the gate per security/release policy.
- Create or update a defect with appropriate severity.
- Save sanitized evidence.
- Verify scope and affected tenants/resources.
- Run confirmation testing after the fix.
- Run regression tests for roles, object-level permissions, and tenant boundaries.

Even if the test only fails in one environment, verify whether that environment configuration exposes a real defect before making a decision.

## 25. Returning a test to the blocking gate

A test should only be restored when:

- The quarantine cause has been resolved or there is evidence the failing condition no longer exists.
- The test runs on the supported build/environment.
- Preconditions and fixtures are isolated.
- Assertions/oracles still match current requirements.
- Results repeat stably per policy criteria.
- Relevant runners, shards, or browsers have been verified.
- No unexplained failures remain.
- Post-fix evidence is saved.
- Owner/reviewer confirms restoration.
- The quarantine record is closed and tags/manifests are updated.

A single PASS after fixing is insufficient for a previously flaky test. Run counts and environment coverage must be based on criticality, risk, and policy; do not use a single fixed number for every suite.

## 26. Handling tests that still fail in the quarantine lane

The quarantine lane is not a place to ignore failures. When a test continues to fail:

- Record the new attempt and failure signature.
- Check whether the root cause hypothesis still holds.
- Assess whether the failure shifted from test harness to product behavior.
- Update owner/defect and remediation plan.
- Re-evaluate risk and compensating controls.
- Extend only with justification, evidence, and approval.
- Escalate if overdue or if the test protects a critical requirement.

If a failure indicates a product defect, create an appropriate defect and re-evaluate the gate immediately. Do not wait for quarantine expiry to act.

## 27. Implementing quarantine in a test framework

Tags or metadata can be used for classification, for example in JUnit 5:

~~~java
@Tag("quarantined")
@Test
void checkoutButtonBecomesAvailableAfterLoading() {
    // Test is still executed in the diagnostic lane.
}
~~~

The pipeline can run tags in separate lanes:

~~~text
Blocking lane:
  include normal tests
  exclude quarantined tests

Diagnostic lane:
  include quarantined tests
  retain reports and all attempts
~~~

This is a conceptual model. Specific filter syntax depends on JUnit Platform, Maven Surefire/Failsafe, Gradle, or the CI provider. Ensure filters do not accidentally exclude the test from all lanes. A centralized manifest may be used instead of annotations when owner, expiry, and evidence metadata are required.

## 28. Managing the quarantine manifest

A centralized manifest helps control expiry and ownership:

~~~yaml
quarantined_tests:
  - test_id: CASE-UI-042
    suite: SUITE-CHECKOUT-E2E
    owner: checkout-test-owner
    reason_category: TEST_HARNESS
    defect: TEST-1842
    created_at: "2026-12-11"
    review_by: "2026-12-14"
    expires_at: "2026-12-18"
    lane: nightly_non_blocking

  - test_id: CASE-API-109
    suite: SUITE-PAYMENT-CONTRACT
    owner: payment-test-owner
    reason_category: EXTERNAL_DEPENDENCY
    incident: INC-502
    created_at: "2026-12-11"
    review_by: "2026-12-12"
    expires_at: "2026-12-13"
    lane: scheduled_diagnostic
~~~

The pipeline should validate the manifest before running:

- Does the test ID exist?
- Are owner and reason valid?
- Has the expiry date passed?
- Is there a defect/incident reference?
- Does the test have an execution lane?
- Are there duplicates or unused entries?

Expired entries should trigger alerts or require gate review per policy. Do not silently ignore invalid entries.

## 29. Preventing quarantine from becoming a hiding place for quality issues

Anti-patterns to avoid:

- Tagging a test as quarantined immediately after its first failure without triage.
- Quarantining an entire suite because of one test.
- Not keeping the test running in another lane.
- Missing owner or expiry.
- Automatic renewals without reviewing evidence.
- Reporting only PASS counts without reporting quarantined counts.
- Failing to document affected requirements/coverage.
- Using retries to turn failures into PASS.
- Closing a defect while the test remains quarantined.
- Treating long-lived quarantine as normal.

Quarantine must be an auditable decision. Dashboards and release reports must make clear which tests are quarantined, why, since when, and who accepted the risk.

## 30. Observing quarantine effectiveness

Metrics to track:

- Current quarantined test count.
- Quarantine ratio against total tests in scope.
- Average and maximum time in quarantine.
- Overdue review count.
- Renewal count per test/owner.
- Diagnostic lane PASS/FAIL rate.
- Tests restored per period.
- Failures reclassified as product defects.
- Critical requirements currently lacking blocking coverage.
- Percentage of pipeline gates with `PASS_WITH_QUARANTINE`.

Do not set a goal to reduce quarantined tests by deleting tests. The goal is to reduce the time tests remain unreliable, restore coverage, and eliminate root causes of flakiness and infrastructure failures.

## 31. Security and integrity of quarantine evidence

Evidence can contain tokens, cookies, personal data, or customer payloads. Before attaching to tickets or dashboards:

- Redact secrets and PII.
- Use sharable request IDs/trace IDs.
- Keep raw evidence in a restricted area if needed for investigation.
- Link sanitized derivatives via Evidence ID.
- Record build/run/attempt and hashes when needed.
- Restrict access to owners/reviewers.
- Apply retention policies to both raw and sanitized evidence.

Do not attach raw HAR files, database dumps, or uninspected screenshots to tickets with broad audiences. Evidence must be sufficient for review without exposing out-of-scope data.

## 32. Periodic review process

During each review cycle, the owner and approver should check:

1. Does the test still exist and remain in scope?
2. Is the root cause clearer now?
3. What is the status of the linked defect/incident?
4. Is the test still running in the diagnostic lane?
5. How has the failure rate changed?
6. Is the coverage gap still acceptable?
7. Are there new compensating controls?
8. Can the test return to the gate yet?
9. If extending, what is the reason and new deadline?
10. Is escalation or a release block needed?

Record review outcomes in the record or defect tool. Do not merely change the expiry date without recording a decision.

## 33. Quarantine decision and management checklist

~~~markdown
# Test quarantine checklist

## Triage before quarantine
- [ ] First-attempt evidence has been preserved
- [ ] Build, environment, and test data have been verified
- [ ] Classified as product/test/infra/data/dependency/unknown
- [ ] Isolated and in-suite reproducibility checked
- [ ] Quarantine is not used to hide a product defect

## Decision and approval
- [ ] Smallest quarantine scope selected
- [ ] Criticality and coverage gap assessed
- [ ] Mitigation exists or residual risk is accepted
- [ ] Owner and approver assigned
- [ ] Defect/incident reference linked
- [ ] Created date, review date, and expiry set

## Execution and monitoring
- [ ] Test still runs in a non-blocking/diagnostic lane if possible
- [ ] All attempts are retained, including retry failures
- [ ] Dashboard distinguishes quarantined from skipped/disabled
- [ ] Quality gate discloses PASS_WITH_QUARANTINE or equivalent status
- [ ] Evidence is sanitized and access-controlled
- [ ] Expiry and escalation are checked automatically

## Return to gate
- [ ] Root cause resolved or conditions verified
- [ ] Oracle/preconditions remain valid
- [ ] Test stable per policy criteria
- [ ] Relevant runners/browsers/shards verified
- [ ] Owner/reviewer approves restoration
- [ ] Quarantine record/tag/manifest closed
~~~

The checklist should be tailored to the organization's criticality level, CI provider, and defect workflow. Items that do not apply should include a documented reason.

## 34. Concluding principles

Temporarily quarantine a test when evidence shows its results are currently not reliable enough to serve as a pipeline blocking condition, and the temporary separation has an owner, deadline, monitoring, and risk controls. Never quarantine a test solely because it is detecting a product defect or failing the gate.

A valid decision must state which test is quarantined, the reason and confidence level, run evidence, build/environment/data details, affected requirements, coverage gap, compensating controls, owner, approver, and review/expiry dates. The test should continue running in a diagnostic lane and all attempts must be preserved.

The quality gate must make reduced coverage visible. A test returns to the blocking lane only when the cause is resolved, the oracle and preconditions remain valid, results stabilize per policy, and evidence is reviewed. Maintain the governance chain from **failure evidence → triage/classification → quarantine decision → owner/expiry → diagnostic execution → risk/coverage reporting → remediation → requalification → return to gate**. That way, quarantine remains a controlled temporary measure rather than a hiding place for quality issues.

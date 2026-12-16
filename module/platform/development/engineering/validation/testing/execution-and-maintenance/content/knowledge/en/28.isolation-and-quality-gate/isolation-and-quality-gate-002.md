# Assigning an Owner, Reason, and Resolution Deadline to a Quarantined Test

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, unstable tests can cause pipelines to emit noisy signals, making it hard for the team to distinguish product defects from flaws in the test suite itself. In some cases, the team needs to temporarily quarantine a test so the rest of the test suite continues providing reliable feedback. However, quarantining a test creates a gap in defect detection capability. Without an accountable owner, a clear reason, and a resolution deadline, the test can be forgotten and that gap becomes permanent.

Quarantine must be a controlled, traceable decision with a review date. Every quarantined test needs to be linked to an **owner**, a **reason**, **evidence**, an **impact scope**, **risk mitigation measures**, and a **resolution deadline**. The quality gate must also know which tests are quarantined and which policy allows the pipeline to continue.

## 1. What is quarantine and when should it be used?

Quarantine is a temporary management state for a test identified as having reliability or execution-condition issues. Depending on the framework and CI platform, the test can be marked not to block certain pipelines, run separately in a monitoring job, or be excluded from the required test set for an approved period.

Quarantine is typically appropriate when:

- A test produces inconsistent results across equivalent runs and the team has evidence of flaky behavior.
- A test depends on an unstable sandbox service or environment that makes the main pipeline signal noisy.
- A test has a design flaw or shared-data issue that takes time to fix, while the team still needs to retain evidence and track impact.
- A platform change prevents the test from running in the short term while a remediation plan and alternative checks are in place.

Quarantine is not the default handling for every failing test. If a test consistently reproduces a product defect, manage the defect and apply the corresponding quality gate. Do not quarantine a test merely because its failure turns the pipeline red or because the fix timeline is hard to predict.

| Situation | Is quarantine appropriate? | Primary handling |
|---|---|---|
| Test fails consistently due to a product defect | Usually no | Create a defect, fix the product, and keep the test as a gate |
| Flaky test with documented evidence | Possibly, temporarily | Assign owner, ticket, deadline, monitoring, and alternative tests if needed |
| External test service outage | Possibly for the affected scope | Manage dependency/infrastructure, retain integration signal and alternative checks |
| Test broken by an API change not yet updated | Should not be automatic | Update contract/test with the API change; gate by risk |
| Test too slow but stable | Not a sufficient reason | Optimize, tier, or reschedule per policy |
| Test no longer aligns with product requirements | Should not be quarantined indefinitely | Review requirements and remove/replace the test via a documented decision |

## 2. Distinguishing quarantine from skip, disable, and expected failure

These mechanisms may look similar in reports, but they carry different meanings:

- **Quarantine:** the test is still managed as an obligation to resolve. It has an owner, reason, ticket, deadline, monitoring status, and exit criteria.
- **Skip:** the test is not executed in a run due to a defined condition or configuration. Skipping requires a reason and must be reported; skipping does not by itself create a remediation workflow.
- **Disable:** the test is turned off in configuration or source code. Without metadata and a review process, disabling easily causes the test to disappear from view.
- **Expected failure / xfail:** the test is expected to fail under a specific condition. When behavior changes and the test passes, the framework may report XPASS for the team to review and update status. Xfail does not replace owner and deadline management.

Quarantine can be implemented via tags, manifest lists, annotations, or dedicated CI configuration. Regardless of the mechanism, the summary report must still show quarantined tests, run counts, outcomes, accountable owners, and expiration dates.

## 3. Principles for managing quarantined tests

A reliable quarantine process should follow these principles:

1. **Evidence before quarantine.** Save the first failure, retries, environment, seed, logs, and failure frequency.
2. **Accountable owner.** Each quarantine entry has an individual or role/team primarily responsible; supporting owners may be added.
3. **Specific reason.** Describe the exact symptom and suspected cause, distinguishing verified facts from hypotheses.
4. **Tracked ticket or work item.** Link to a defect, task, or incident so progress is managed.
5. **Review deadline.** Record an expiration date or next review date; never leave a quarantine entry open-ended.
6. **Risk mitigation measures.** Identify which tests, monitors, or alternative checks still protect critical behavior.
7. **Clear quality gate policy.** Only approved tests and pipelines receive the exception.
8. **Exit criteria.** State the evidence required before returning the test to the mandatory gate.
9. **Change history.** Record who created, approved, extended, and closed the entry, and why.

Quarantine is a test state within a defined scope and timeframe. A test may be quarantined for one specific environment or job while remaining mandatory in another. That scope must be stated clearly so checks are not accidentally disabled more broadly than necessary.

## 4. Assigning a clear owner

The owner is accountable for bringing the test out of quarantine or presenting a well-founded alternative decision. The owner does not have to be the original test author; choose the person or team capable of fixing the test, product, or dependency causing the issue.

Owner information should include:

- **Primary owner:** individual or team primarily accountable.
- **Owning team:** team owning the module or test suite.
- **Supporting owner:** dependent team such as Platform, SRE, Data, or internal service provider if coordination is needed.
- **Escalation contact:** role notified when overdue or when impact exceeds the expected scope.

Avoid listing only a generic team name if there is no mechanism to assign an individual to follow up. Conversely, do not assign accountability to an individual who lacks authority to fix or coordinate the dependency. The team owning the test and the team owning the failing component may differ; clarify who coordinates and who executes each part.

| Role | Responsibility |
|---|---|
| Test owner | Collect evidence, determine reproduction steps, update test, and verify stability |
| Component owner | Fix defects in product logic or contracts if the root cause belongs to the component |
| Platform/Infrastructure owner | Investigate runners, network, quotas, images, or test services |
| QA/Test lead | Assess scope, risk, alternative checks, and quarantine status |
| Release owner | Decide on quality gate exceptions at release milestones per authority |

One person may hold multiple roles in a small team, but accountability and the exception approver must still be clearly recorded.

## 5. Writing a verifiable quarantine reason

Reasons such as "flaky test", "CI broken", or "often times out" are insufficient for others to understand and assess risk. The reason should describe:

- Test ID, module, and behavior under test.
- Exact symptom, such as assertion failure, timeout, or infrastructure error.
- Observed frequency and denominator, e.g., 4 failures out of 60 runs.
- Environment, shard, worker, runtime, and relevant load conditions.
- Evidence: run ID, report, logs, trace, screenshot, or ticket.
- Verified root cause or current hypothesis; explicitly note what remains unknown.
- Why the test needs quarantine and what might be missed while quarantined.

Example of a good reason:

> `payments/refund_webhook_retries` failed 4/60 runs on Linux runners with 4 workers. All failures timed out calling the payment sandbox; traces and request IDs are attached to ticket `QA-1842`. It is not yet verified whether the sandbox or connection pool limits are the cause. The test is moved to a dedicated monitoring job for 7 days; webhook contract tests and stubbed sandbox integration tests remain mandatory. The test is not counted as a pass for the end-to-end gate.

This example states scope, frequency, evidence, level of certainty, and risk mitigation. If the cause is unknown, write "under investigation" rather than picking a plausible-sounding cause.

## 6. Setting resolution deadlines and review schedules

Each quarantine entry must have at least a next review date and an expected resolution deadline. These two milestones may differ:

- **Review date:** date when the team re-examines evidence, progress, risk, and decides whether to continue or lift quarantine.
- **Due date / expiry date:** target completion date for remediation or expiration of the current exception.

Do not use a distant deadline to replace short reviews. A test might take several weeks to fix, yet the team still must review risk frequently. Timeframes depend on impact; for instance, tests for payment flows or critical data require earlier review than low-risk auxiliary tests.

Reference guideline:

| Impact level | Suggested initial review | Reference quarantine limit |
|---|---:|---:|
| Critical or security/data-related | Within the working day | Very short exception only, with appropriate-level approval |
| High, affecting core flows or release gate | Within 1–2 working days | A few days; must have a risk mitigation plan |
| Medium, narrow scope with alternative checks | Within one week | Usually no longer than one sprint cycle if policy permits |
| Low, low-risk auxiliary test | Per team review cadence | Specific limit and no auto-renewal |

These are reference points and do not replace organizational SLAs or release policies. If overdue, the quarantine must transition to an actionable state: escalated, gate blocked, or extended with approval. Never auto-extend simply because the test is still failing.

## 7. Quarantine management manifest

Quarantine entries should be managed in a versioned data source that can be validated automatically. YAML, JSON, a test management system, or a ticketing tool can be used. Illustrative manifest:

```yaml
quarantined_tests:
  - test_id: payments/refund_webhook_retries
    status: QUARANTINED
    primary_owner: qa-payments-owner
    owning_team: payments
    supporting_team: platform
    ticket: QA-1842
    reason: >-
      Intermittent timeout when calling payment sandbox on Linux runner
      with concurrency 4; specific root cause under investigation.
    evidence:
      - run_id: ci-2026-12-11-042
      - report: artifacts/payments/refund-webhook/report.xml
      - trace: trace-id-from-failed-attempt
    affected_scope:
      environments: [linux-node22]
      pipelines: [pull-request, main]
    mitigation:
      - webhook contract test remains a mandatory gate
      - integration test with sandbox stub runs on pull requests
    quarantined_at: 2026-12-11
    review_date: 2026-12-14
    due_date: 2026-12-18
    exit_criteria:
      - root cause identified and resolved
      - test passes 30 consecutive runs in target configuration
      - real integration test verified on Linux runner
    approved_by: qa-test-lead
```

This is an illustrative structure, not a mandatory schema. Field names and values must be standardized according to the organization's system. If stored in a repository, schema validation must enforce `test_id`, owner, ticket, reason, review date, due date, scope, mitigation, and exit criteria. Do not allow an entry to be merged when mandatory fields are missing.

Dates and times should use ISO 8601 format. When exact timestamps are needed, use timestamps with timezone, such as `2026-12-14T09:00:00Z`. The management system should compute overdue status against the current time and an agreed timezone.

## 8. How does quarantine affect the quality gate?

There is no single handling rule for all test types. Gate policy must differentiate criticality and quarantine scope.

| Test category | Suggested gate handling |
|---|---|
| Security, data, transaction, or mission-critical release flow tests | Do not waive the gate solely via quarantine; require appropriate-level exception approval and compensating controls |
| Mandatory regression tests for core features | Gate may proceed only if policy allows, with sufficient alternative test coverage and a short timeframe |
| Low-risk auxiliary tests | May move from PR gate to a separate monitoring job, while remaining visible in reports |
| Tests dependent on unstable external services | Maintain alternative contract/synthetic tests and run real integration on a schedule or in a dedicated environment |
| Outdated tests or tests with no matching requirement | Review requirements and decide to delete/replace via a reviewed change; do not keep quarantined indefinitely |

The quality gate should surface at minimum:

- Number of active quarantined tests and expired tests.
- Test ID, owner, ticket, reason, and environment/pipeline scope.
- Which gate is affected and which alternative tests are running.
- Results of the separate monitoring job and fail/retry history.
- Which exceptions were approved, by whom, and until when.

A pipeline must not report "all tests passed" if any test is quarantined. The status may be `PASSED_WITH_QUARANTINE` or an equivalent system status, accompanied by an exception list. If a mandatory test is quarantined without approval or alternative coverage, the gate should fail or transition to a decision-required state per release policy.

## 9. Risk mitigation measures during quarantine

Quarantine removes a layer of protection. Before applying it, evaluate what risk the test controls and choose suitable alternatives:

- Keep stable unit/component tests verifying core logic.
- Add contract tests or consumer tests less dependent on external services.
- Use stubs/mocks at appropriate layers while keeping real integration tests in a separate job.
- Run the test in a dedicated environment or at lower concurrency to gather evidence.
- Add health checks, synthetic monitoring, or documented manual checks at release milestones.
- Increase log/metric/trace observability for the noisy dependency.
- Restrict the exception strictly to the affected environment or pipeline.

Alternative measures must control the same risk or explicitly state the uncovered portion. For example, a contract test with a stub verifies structure and interaction behavior, but does not prove the external service is operating reliably. Never describe stub tests as complete proof replacing real integration tests.

## 10. Workflow to create, approve, and monitor quarantine

A clear management flow can include:

1. **Detection:** test fails; store report, logs, environment, and attempt history.
2. **Triage:** determine product bug, test bug, data, infrastructure, or dependency; assess impact.
3. **Proposal:** test owner creates a quarantine entry with reason, scope, ticket, owner, deadline, mitigation, and exit criteria.
4. **Review/approval:** QA/Test lead and relevant owners confirm quarantine; release owner approves exception if release gates are affected.
5. **Enforcement:** pipeline reads manifest, labels test, routes it to the monitoring job, or applies approved gate policy.
6. **Monitoring:** update per-run results, ticket progress, review date, and risk.
7. **Deadline handling:** lift quarantine, extend with approval, or escalate/block per policy.
8. **Closure:** verify exit criteria, rerun on target environment, update manifest, and archive evidence.

```mermaid
flowchart TD
    A[Test fails or is flaky] --> B[Save evidence and triage]
    B --> C{Sufficient reason to quarantine?}
    C -->|No| D[Hold gate and continue investigating]
    C -->|Yes| E[Create quarantine entry]
    E --> F[Assign owner, ticket, reason, scope, deadline]
    F --> G[Evaluate mitigation and exit criteria]
    G --> H{Approved?}
    H -->|No| D
    H -->|Yes| I[Apply gate policy and monitoring job]
    I --> J[Periodic review and deadline check]
    J --> K{Exit criteria met?}
    K -->|Yes| L[Lift quarantine and run mandatory gate]
    K -->|Not yet, within deadline| J
    K -->|Overdue| M[Escalate, block, or extend with approval]
    M --> J
```

Each step requires an accountable person. Adding a tag in code does not mean quarantine has been approved.

## 11. Tracking deadlines and handling overdue entries

A quarantine entry with a deadline is only useful if mechanisms detect upcoming deadlines and overdue entries. Dashboards or manifest validation jobs should group entries into:

- **Newly created:** has not passed its first review.
- **In progress:** owner has progress and new evidence.
- **Due soon:** needs review and decision before expiry.
- **Overdue:** exit criteria not met and no valid extension exists.
- **Pending verification:** fix exists, but target-environment verification is incomplete.
- **Lifted/Removed:** test returned to the mandatory gate.
- **Replaced/Deleted:** engineering decision recorded with replacement test or requirement change linked.

When overdue:

1. Notify owner and owning team.
2. Reassess risk and impact scope.
3. If a critical gate is lost, block the release step or require new exception approval.
4. Extend only with justification, progress evidence, active mitigation, approver, and a new deadline.
5. Record extension history to detect tests kept quarantined across multiple cycles.

Do not remove overdue entries from the dashboard or automatically mark them as passing. If the organization permits multiple extensions, set escalation thresholds after a defined number of extensions or duration.

## 12. Criteria for lifting quarantine

Lift quarantine when the test is fixed, replaced, or removed via a justified decision. For restored tests, verify:

- The root cause has been resolved or the failing condition is controlled.
- The test reproduces the original defect prior to the fix if it is a regression test.
- The test runs stably for the agreed number of runs and configuration.
- The test passes on the environment where the issue occurred and other required environments.
- Data, fixtures, dependencies, and cleanup cause no cross-contamination.
- Reports contain no hidden retries or out-of-policy skips.
- The quality gate re-admits the test and aggregates results accurately.
- Owner and reviewer have updated the ticket, manifest, and evidence.

If a test is no longer needed, a review must confirm that requirements changed or another test covers the same risk. Deleting a test must go through normal test suite review; never close quarantine by deleting the tag without explanation.

## 13. Quarantine management metrics

Track quarantine as a technical debt backlog impacting quality:

| Metric | Interpretation | Signal to watch |
|---|---|---|
| Quarantined test count | Number of tests currently quarantined | Continuous growth may indicate suite quality or infrastructure problems |
| Quarantine age | Time elapsed since quarantine began | High age indicates stalled tickets |
| Overdue rate | Percentage of entries past deadline | Ineffective ownership, review process, or deadlines |
| Re-quarantine rate | Tests lifted then quarantined again | Fix did not address root cause or exit criteria too weak |
| Time to restore | Time from quarantine to returning to the gate | Measures responsiveness to flaky tests and dependencies |
| Retry-pass rate | Rate of tests failing first attempt but passing on retry | Surfaces flaky behavior masked by retries |
| Coverage gap | Risks/features no longer covered by mandatory tests | Evaluates need for mitigation or release block |
| Extension count | Number of times an entry has been extended | Detects prolonged exceptions needing escalation |

Count should be evaluated alongside risk severity. Ten low-impact auxiliary tests are not equivalent to one quarantined transaction or access-control test. Dashboards should allow filtering by module, owner, severity, pipeline, environment, and quarantine age.

## 14. Example of managing a quarantined test

Suppose `orders/duplicate_webhook_is_idempotent` intermittently fails when run in parallel on Linux. The team recorded 5 failures in 100 runs, whereas sequential runs showed no failures. Logs indicate two workers processing the same order ID concurrently; root cause is under investigation.

The quarantine entry can be managed as follows:

| Field | Illustrative value |
|---|---|
| Test ID | `orders/duplicate_webhook_is_idempotent` |
| Primary owner | `qa-orders-owner` |
| Owning team | `orders` |
| Supporting team | `platform` |
| Ticket | `QA-1842` |
| Reason | 5/100 failures on Linux at concurrency 4; suspected webhook processing race |
| Scope | Pull-request job on Linux; test continues running in a separate monitoring job |
| Mitigation | Idempotency unit test and sequential integration test remain gated; dashboard tracks parallel results |
| Review date | `2026-12-14` |
| Due date | `2026-12-18` |
| Exit criteria | Fix race condition, test passes 30 runs at concurrency 4, verified on Linux and Windows |

During quarantine, the pipeline must not report that idempotency is fully verified under parallel configuration. The gate must display the exception and alternative checks. If the deadline arrives without a fix, the owner reports progress and requests an approved extension or accepts the gate being blocked per policy.

## 15. Integrating quarantine policy into CI/CD

Pipelines can read the manifest to determine which tests run in required jobs and which run in monitoring jobs. The configuration below only illustrates the concept:

```yaml
stages:
  - validate_quarantine_manifest
  - required_tests
  - quarantined_tests_monitor
  - quality_gate

validate_quarantine_manifest:
  script:
    - validate-required-fields
    - reject-missing-owner-ticket-reason-or-deadline
    - detect-expired-quarantine

required_tests:
  script:
    - run-tests-excluding-approved-quarantine-list
  artifacts:
    when: always
    paths:
      - reports/required-tests/

quarantined_tests_monitor:
  allow_failure: true
  script:
    - run-quarantined-tests-with-diagnostics
  artifacts:
    when: always
    paths:
      - reports/quarantined-tests/

quality_gate:
  script:
    - verify-required-test-results
    - verify-quarantine-approvals-and-expiry
    - publish-gate-status-with-exceptions
```

In real implementations, `allow_failure` is merely a technical CI platform behavior, not a governance decision. Verify how it affects pipeline status, merge protection, and release gates. Monitoring jobs may be permitted not to block a pull request per policy, yet their failures must still be stored and displayed. Validators must reject entries missing metadata or expired without approval.

Do not let individual developers add quarantine annotations inside tests without a manifest or review. Mechanisms to add, modify, extend, and remove quarantine entries require an owner, audit trail, and appropriate permissions.

## 16. Ensuring reports do not obscure quarantined tests

Summary reports should separate at least these groups:

- Tests passing on the first attempt.
- Tests failing.
- Tests passing after retry.
- Tests skipped or blocked.
- Tests currently quarantined.
- Quarantined test pass/fail results in the monitoring job.
- Quarantined tests that are overdue or missing owner/deadline.
- Tests with no report or not executed as planned.

Do not add quarantined tests into pass counts. If a test runs in a separate job and passes, it may be noted as "passed in monitoring job," but it only counts as a mandatory gate pass after quarantine is lifted and it reruns in the official gate configuration.

When computing rates, state the denominator clearly. For example, the pass rate of active required tests excludes quarantined tests; therefore, display quarantined test counts and coverage gaps separately so readers do not interpret a high rate as meaning the entire suite was verified.

## 17. Common mistakes

- Quarantining a test without an owner or assigning only to a team with no accountable individual.
- Writing only "flaky" as the reason without frequency, environment, or evidence.
- Not creating a ticket or linking to the related defect/incident.
- Setting a far-off deadline or leaving the review date blank.
- Auto-extending when the test has not yet been fixed.
- Quarantining a critical test without mitigation or appropriate approval.
- Moving a test to a non-blocking job and never checking that job's reports.
- Treating retry-pass as a clean pass and ignoring the initial failure.
- Deleting a test from reports or the repository just to turn the pipeline green.
- Lifting quarantine based on a single passing run.
- Failing to track re-quarantine count, entry age, and coverage gaps.

## 18. Quarantine creation and management checklist

- [ ] First-failure evidence and attempt history are captured.
- [ ] Issue has been triaged and whether quarantine is genuinely needed has been evaluated.
- [ ] Stable test ID, module, and pipeline/environment scope are clear.
- [ ] Primary owner and owning team are assigned; supporting roles identified if needed.
- [ ] Ticket or work item is linked.
- [ ] Reason describes symptom, frequency, conditions, and unverified aspects.
- [ ] Review date, due/expiry date, and timestamp format are clear.
- [ ] Appropriate risk mitigation and alternative tests exist.
- [ ] Measurable exit criteria exist for lifting quarantine.
- [ ] Quarantine is approved based on impact level and gate policy.
- [ ] Manifest is checked by a validator; missing metadata or overdue entries are detected.
- [ ] Reports still display quarantined test results and retry attempts.
- [ ] Due-soon notifications, overdue alerts, and escalation workflow are in place.
- [ ] Extensions include justification, progress, mitigation, approver, and a new deadline.
- [ ] Quarantine is lifted after verification on the target environment, and ticket/manifest are updated.

Quarantine only preserves testing signal when managed as a time-bound exception. Clear ownership creates accountability; reasons and evidence enable accurate risk assessment; deadlines and review schedules prevent exceptions from being forgotten; and mitigation plus the quality gate protect the remaining functionality. Only when a test is restored or replaced via a justified decision is the testing gap truly closed.

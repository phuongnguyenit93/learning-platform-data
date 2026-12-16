# Managing Exceptions by Specific Timeframe and Scope

In a testing pipeline, a quality gate sometimes cannot be satisfied immediately because of a confirmed flaky test, a shared dependency outage, a known defect that cannot yet be fixed in the current release, or an incomplete test data migration. The team may need to allow the pipeline to proceed for a period, yet that decision must have explicit boundaries and remain auditable.

An **exception/waiver** is an intentional decision permitting a specific condition to bypass or be handled differently from the standard quality gate. An exception does not make a test pass, does not erase the failure from history, and does not prove the risk has disappeared. It merely records that an authorized person accepted a defined risk within a defined scope and timeframe, backed by compensating controls.

Good exception management answers: what is exempted, why, who approved it, where it applies, when it starts and ends, what residual risk remains, which compensating controls are active, and what evidence demonstrates the exception has been lifted.

## 1. What is an exception in a quality gate?

A quality gate is the set of conditions determining whether a change may advance through a stage. Conditions can include:
- Mandatory tests must pass.
- No defects exceeding a severity threshold.
- Coverage or mutation score meets a defined threshold.
- No tests skipped outside the approved list.
- Security, performance, or compatibility checks meet requirements.
- Artifacts, evidence, and test reports are complete.
- Environment and data checks are completed.

An exception is a controlled decision when a specific condition is not yet met, yet the team has valid grounds to allow continuation. For instance, a UI test confirmed flaky due to a fixture race may be temporarily quarantined while the team fixes the test. The pipeline must still report that test's status as flaky/quarantined and continue running necessary alternative checks.

An exception is NOT:
- Converting a failure into a fake pass.
- Deleting tests or reports to turn a pipeline green.
- Disabling an entire quality gate due to one unstable test.
- Using unlimited retries to mask first-attempt failures.
- Ignoring a defect without someone accepting the risk.
- Creating an exemption list with no expiration date.

### 1.1. Distinguishing common mechanisms

| Mechanism | Meaning | How results are displayed |
|---|---|---|
| Quarantine | Isolates an unreliable test from main pass/fail decisions while resolving it | Test continues running or being tracked separately; status is quarantined |
| Waiver/exception | Allows a specific quality gate not to block within an approved scope | Gate records waived/exception with ID and reason |
| Skip | Does not execute the test or check | Records skipped and reason; never counted as pass |
| Allow failure | Allows a job/test to fail without failing the pipeline | Failure remains visible separately; requires scoped limits |
| Baseline suppression | Suppresses re-reporting findings already accepted in baseline | Findings remain stored and tracked |
| Retry | Re-executes the test/action per policy | Must retain first-attempt result and all subsequent attempts |

These mechanisms do not substitute for one another. Quarantine suits tests needing separation from the gate during investigation; a waiver is a decision accepting an unmet condition; skip means not running; retry means running again. Choosing the wrong mechanism distorts quality signals.

## 2. When can an exception be considered?

Exceptions should only be considered when the team holds evidence of a specific condition and has evaluated remediation options. Common situations:

- A confirmed flaky test with failure history and a remediation issue.
- A test dependency outage outside the control of the change under evaluation.
- A known defect temporarily accepted for a release with limited usage scope.
- A check unable to run in the current environment yet backed by compensating verification in another environment.
- An ongoing migration or test data conversion following a time-bound plan.
- A measurement threshold needing temporary adjustment after an explained baseline shift.
- A test no longer matching new behavior while its replacement is incomplete under a clear transition plan.

Each case must prove the exception is narrowly scoped, has an accountable owner, and is observable. If the root cause is unclear, the team should keep the gate in fail or inconclusive and continue investigating rather than granting a broad waiver based on guesswork.

### 2.1. Cases that should NOT be waived

Certain conditions should be deemed non-waivable per organizational policy, such as:
- Bugs risking exposure of data, credentials, or secrets.
- Authorization bugs that could permit unauthorized access.
- Irreversible data loss or corruption.
- Violations of legal, contractual, or mandatory compliance controls.
- Tests or scans required by release policy lacking approved alternatives.
- Absence of an accountable owner or inability to define blast radius.

The non-waivable list must be defined by the organization based on product requirements and control obligations. Pipeline operators must never unilaterally convert a mandatory condition into an exception merely to push a build through.

## 3. Defining a highly specific exception scope

Scope is the single most important safeguard preventing a small waiver from becoming a license to bypass the gate for unrelated changes. An exception should specify at least:

- **Target:** specific test ID, test class/method, rule, finding, job, or gate.
- **Source scope:** repository, module, path, or component.
- **Pipeline scope:** workflow/job/stage and applicable trigger types.
- **Branch/release scope:** specific branch, pull request, or release train.
- **Environment:** local, CI, staging, or a designated test environment.
- **Activation condition:** failure signature, rule ID, threshold, or dependency condition.
- **Exclusion condition:** cases that must still fail the gate.
- **Timeframe:** start and expiration timestamps.
- **Usage limit:** number of runs, builds, or releases permitted if applicable.

Avoid vague scopes like "ignore UI tests," "waive flaky tests," or "allow failure for module." Specify exactly which test, which failure signature, which pipeline, and which branch types.

### 3.1. Examples of narrow vs. overly broad scope

| Description | Assessment | Reason |
|---|---|---|
| Quarantine test ID UI-CHK-142 on specific browser-action timeouts, only in CI staging | Worth considering | Test and condition are explicitly identified |
| Waive all UI tests in the repository for one month | Too broad | Can mask many unrelated regressions |
| Allow finding RULE-321 in billing module on release branch R-42 until a set date | Worth considering | Finding, module, branch, and deadline are clear |
| Ignore all coverage failures under 80% | Too broad | Does not specify module, change, or justification |
| Allow one integration job not to block merge when payment sandbox returns HTTP 503 while running replacement contract tests | Worth considering | Condition, scope, and compensating control are stated |
| Ignore all infrastructure failures | Too broad | Lacks definition of infra failure and can mask product bugs |

If a quality gate tool only supports a scope broader than needed, never silently use the broad scope. Narrow it via filters, explicit rules, or manual handling with an audit trail; if bounds cannot be enforced, the exception is not ready.

## 4. Setting timeframes and expiration conditions

Every exception must have start and expiration timestamps. Timeframes are chosen based on the time needed to fix, verify, and deploy alternatives—not for the waiver requester's convenience.

A record should contain:
- Creation timestamp and creator.
- Effective start timestamp.
- Expiration timestamp in a standardized timezone, preferably stored in UTC.
- Remaining time and current status.
- Early-termination conditions.
- Rule upon expiration without a fix.
- Person or team responsible for monitoring prior to expiry.

Exceptions should carry the shortest reasonable duration. If fixing takes longer than that window, the owner must reassess evidence, risk, and compensating controls and request new approval. Never auto-extend simply because a ticket remains open.

### 4.1. Lifecycle states

A common lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Approved
    Requested --> Rejected
    Approved --> Active
    Active --> Remediated
    Active --> Expired
    Active --> Revoked
    Expired --> Requested: request new exception
    Revoked --> Requested: reassess
    Remediated --> Verified
    Verified --> Closed
    Rejected --> Closed
    Closed --> [*]
```

Meaning:
- **Requested:** request submitted, not yet effective.
- **Approved:** approved by an authorized person.
- **Active:** exception currently enforced within exact scope and timeframe.
- **Remediated:** change deployed to resolve the root cause.
- **Verified:** verification run completed and evidence met criteria.
- **Expired:** expired; gate reverts to default policy.
- **Revoked:** terminated early because risk changed or scope became invalid.
- **Rejected:** request denied.
- **Closed:** record finalized and archived for audit.

Approved status does not make a waiver effective indefinitely. The system must validate expiry and scope when evaluating every pipeline run.

### 4.2. Behavior upon expiration

Upon expiration, the gate must revert to standard policy by default. If the test still fails, the pipeline must reflect the failure or block status per original rules. Never allow stale waivers to keep applying because a job failed to refresh configuration.

If a pipeline is running at the exact moment of expiry, the organization must define the evaluation point consistently: job start, gate calculation, or release approval. Rules must be consistent and recorded in audit logs.

## 5. Rationale, evidence, and risk acceptance

A waiver request should describe:
1. Current gate condition and actual outcome.
2. Failure signature or finding ID.
3. Impact on product, users, and release.
4. Confirmed root cause or active investigation hypothesis.
5. Why a fix cannot land before the current point.
6. Alternatives considered.
7. Residual risk if allowed to proceed.
8. Compensating controls and verification method.
9. Remediation plan, owner, and deadline.
10. Authorized person accepting the risk.

Never write reasons like "CI flaky," "unstable test," or "urgent merge needed" without evidence. If the root cause is unconfirmed, state explicitly that it is a hypothesis and describe how uncertainty is reduced.

### 5.1. Distinguishing confirmed root causes from hypotheses

Examples:
- **Confirmed:** UI test shares an account across two workers; logs show two executions overwriting the same session.
- **Hypothesis:** browser driver may be unstable on the new runner; no confirming trace captured yet.
- **Unknown:** test times out with no screenshot, browser log, or network trace.

Only cases backed by suitable evidence justify a clearly scoped waiver. For unknown states, prioritize gathering evidence or running alternative verification before granting exemptions.

### 5.2. Documenting residual risk

Risk must be described in terms of real consequences, not merely labeled "medium." Examples:
- Regressions in the payment status confirmation step might go undetected.
- One set of browser interactions is not exercised in the CI merge gate.
- One integration path is verified only via contract tests, without live dependency testing.
- Failures may recur on specific runners and lower result confidence.

If risk affects data, access permissions, or financial transactions, enforce appropriate approval thresholds or deny the waiver per policy.

## 6. Compensating controls

A waiver is meaningful only when residual risk is mitigated by concrete measures. Examples:
- Quarantine a flaky test while continuing to run it in a dedicated observation job.
- Temporarily replace an integration test with well-scoped contract tests and smoke tests.
- Run witnessed manual tests in a controlled environment.
- Add assertions or monitoring at the risk point.
- Reduce release scope or turn off the related feature flag.
- Hold deployment in staging until verification results arrive.
- Add manual reviews for data, migrations, or permissions.
- Monitor metrics and alerts while the exception is active.

Compensating controls require an owner, execution schedule, and proof artifacts. "Monitor carefully" is not a concrete control unless metrics, thresholds, and responders are specified.

### 6.1. Compensating controls are not full equivalents of exempted tests

A contract test checks API structure but does not test latency, transaction behavior, or real-service integration. A manual smoke test confirms a specific path but does not replace concurrency tests.

In the waiver, explicitly state:
- Which check is exempted.
- Which check serves as replacement.
- Which behaviors the replacement covers.
- Which behaviors remain unverified.
- Why the remaining risk is acceptable for a limited period.

## 7. Exception request and approval workflow

A workflow may include these steps:

1. **Detection:** quality gate fails or test is marked flaky/quarantined.
2. **Evidence capture:** store reports, failure signatures, logs, and run metadata.
3. **Triage:** classify product failure, test defect, infrastructure failure, or unknown state.
4. **Scope proposal:** select the exact test/rule/module/pipeline/branch/environment.
5. **Risk assessment:** evaluate criticality, blast radius, release impact, and recoverability.
6. **Compensating control design:** define alternative tests, manual checks, or release restrictions.
7. **Request creation:** fill owner, ticket, timeframe, exit criteria, and artifacts.
8. **Approval:** authorized person accepts the risk.
9. **Activation:** configure the gate to apply strictly to the approved scope and window.
10. **Monitoring:** track expiry, failure counts, risk signals, and fix progress.
11. **Revocation or expiry:** remove exemption rules or let the system automatically stop enforcing them.
12. **Verification and closure:** rerun the normal gate, save outcomes, and close the record.

Requesters should not self-approve exceptions with significant release impact. For narrow scopes and low risks, workflows may be lighter while still requiring owner, reason, deadline, and audit.

## 8. Roles and responsibilities

| Role | Responsibility |
|---|---|
| Test owner | Confirm test, failure history, scope, and restoration criteria |
| Component/service owner | Assess impact on components and consumers |
| Pipeline/platform owner | Configure gate, enforce scope, expiry, and audit |
| QA/test lead | Evaluate lost coverage and compensating verification |
| Security/data owner | Review exceptions involving access permissions or data |
| Release owner | Accept or reject risk for a specific release |
| Exception requester | Supply evidence, remediation plan, and follow-up |
| Approver | Conduct independent review, record decision and conditions |

One individual may hold multiple roles in smaller teams, yet high-risk exceptions should receive independent approval. Systems must record who created, approved, modified scope, and closed records.

## 9. Organizing quarantine for flaky tests

Quarantine is a common form of test-suite exception. A quarantined test requires:
- Stable test ID and owner.
- Linked remediation issue.
- Failure history and evidence.
- Quarantine reason and expected failure signature.
- Start date and expiry.
- Dedicated job or suite to continue observation.
- Alternative test or compensating control.
- Criteria to lift quarantine.

Do not quarantine an entire class or package when only one method is flaky, unless tests share fixtures with proven cross-contamination. Quarantining by test ID and signature lets new failures in other tests keep blocking the gate normally.

### 9.1. Keep running quarantined tests if possible

When feasible, keep executing quarantined tests in a non-blocking job or separate lane. This yields data on:
- Failure rate and pass streaks.
- Affected runners/OS/browsers.
- Seeds, test order, and concurrency.
- Whether failure signatures change.
- Whether fixes improve test stability.

Stopping execution completely deprives the team of data showing when the test recovers. Quarantined status must differ from skipped and appear clearly in reports.

### 9.2. Criteria to lift quarantine

A test should be restored only when:
- Root cause has been resolved or risk explained.
- Test runs under target configuration and concurrency.
- Run counts or scenario sets satisfy risk-appropriate thresholds.
- First-attempt failures no longer exceed policy thresholds.
- Test reports and evidence are preserved.
- Owner confirms and the remediation issue is updated.
- Standard quality gate has been re-enabled.

Do not set a "pass once" criterion for a previously flaky test if failures are low-probability or concurrency-dependent. Choose verification protocols matching failure history and test impact.

## 10. Configuring exceptions in CI/CD

CI tools may support `allow-failure`, `continue-on-error`, skips, quarantine tags, or rule suppressions. Names and semantics vary by platform; verify exact behavior before configuring.

Conceptual configuration:
 
```yaml
exceptions:
  - id: EXC-2026-014
    type: quarantine
    target:
      test_id: UI-CHK-142
      suite: checkout-ui
      pipeline: pull-request
      environment: ci-staging
    condition:
      failure_signature: browser-action-timeout
    validity:
      starts_at: "2026-12-11T00:00:00Z"
      expires_at: "2026-12-18T00:00:00Z"
    owner: team-checkout
    approver: qa-lead
    ticket: QA-8421
    mitigation:
      - checkout-api-contract-test
      - checkout-smoke-test
    status: active
```

This is an illustrative schema, not direct configuration for every CI provider. Production systems must validate schemas, approval permissions, timezones, expiry, and target matching logic.

### 10.1. Gate evaluation checking scope and timeframe

A conceptual evaluator:
 
```text
for each failed_check:
    exception = find_active_exception(
        target = failed_check.identity,
        pipeline = current_pipeline,
        branch = current_branch,
        environment = current_environment,
        now = current_time
    )

    if exception exists
       and exception.scope_matches
       and exception.not_expired
       and exception.approved:
        record_status("WAIVED", exception.id)
        run_required_mitigations(exception)
    else:
        record_status("FAILED")
        block_if_gate_requires()
```

Do not check only whether an exception ID exists. Verify:
- Approver has proper authority.
- Exception is Active.
- Current time lies within the validity window.
- Test/rule/pipeline/branch/environment matches scope.
- Failure signature matches condition if scope is conditional.
- No non-waivable rules are violated.
- Required compensating controls executed and produced outcomes.
- Exception has not been revoked.

### 10.2. Fail-closed on invalid metadata

If expiry, approver, scope, or status cannot be read, the gate should not permit continuation by default. Log a configuration error and revert to blocking or action-required status per rule. Broken configuration must never turn into an implicit waiver.

## 11. Preventing unintended scope expansion

A waiver can be misapplied when:
- Filters match unstable test names.
- Patterns match more tests than intended.
- Jobs are reused across other branches or environments.
- Rule suppressions match severity without matching finding IDs.
- Repository-level configs override module-level rules.
- Pipelines cache an expired exception.
- Test renames or splits cause old targets to match wrongly.

Safeguards:
- Use stable IDs rather than ambiguous patterns.
- Inspect the resolved target list before activating.
- Version exception configurations.
- Log the match reason for every failure.
- Write tests for scope matching and expiry.
- Review diffs when scope or deadlines change.
- Track the count of exempted tests/findings per run.
- Reject broad wildcards unless explicitly approved with clear justification.

## 12. Monitoring active exceptions

Exception lists require periodic review. Dashboards can display:
- Exception ID and type.
- Target/scope.
- Owner and approver.
- Remediation ticket.
- Creation date, start date, and expiry.
- Days remaining.
- Pipeline runs where applied.
- Remaining failure counts and failure signatures.
- Compensating controls and statuses.
- Fix and verification status.
- Last review date.

Useful operational metrics:
- Active exceptions by team/module.
- Overdue unclosed exceptions.
- Median and maximum age.
- Extension count.
- Pipeline runs applying waivers.
- Waivers revoked due to new risks.
- Percentage of exceptions closed on time.
- Defects escaped within exempted areas.

A long-lived exception does not automatically become safer. Repeated extensions may signal insufficient owner capacity to fix, overly broad scope, or inadequate compensating controls.

## 13. Renewing, modifying, and revoking

Renewals must be fresh decisions grounded in a new review. Requesters must:
- Explain why the fix is not yet complete.
- Update failure history and risk.
- Confirm scope remains accurate.
- Update compensating controls and outcomes.
- Propose a short, justified new timeframe.
- Re-request approval at the same or higher authority level.

Never edit expiration dates silently. Record old/new values, actor, timestamp, and reason.

Revoke early when:
- A new defect increases risk.
- Failure signature changes and no longer matches the waiver.
- Compensating controls failed to run or failed.
- Scope was fixed while the waiver remained active.
- Accountable person left the team without a replacement owner.
- Release or environment changed, invalidating old assumptions.
- Evidence indicates the condition falls under non-waivable rules.

Once revoked, the gate must enforce standard rules on subsequent runs and record exactly when the waiver ceased to apply.

## 14. Audit trail and decision traceability

The audit trail needs to store:
- Initial request and associated evidence.
- Before/after scope on every edit.
- Rationale and accepted risk.
- Approver, role, and timestamp.
- Start, expiry, extension, and revocation dates.
- Every pipeline run that applied the exception.
- Original gate result and post-exception result.
- Executed compensating controls and corresponding artifacts.
- Remediation outcome and closure verification.

Do not keep only current state. History is needed to show which waiver let a release pass and who accepted risk at that moment.

### 14.1. Distinguishing raw gate result from decision result

A clear report can display:
 
```text
check: UI-CHK-142
raw_result: FAILED
failure_signature: browser-action-timeout
exception_id: EXC-2026-014
exception_status: ACTIVE
decision: WAIVED
mitigation_result: PASSED
pipeline_gate: PASSED_WITH_EXCEPTION
```

This representation preserves the original failure. Never rewrite `raw_result` to PASSED. Reviewers must see that the pipeline proceeded due to an exception, not because the test passed.

## 15. Practical example: quarantining a flaky UI test

A checkout UI test intermittently times out while waiting for a browser animation. Failures occur on high-load CI runners; API and service integration tests remain stable.

Workflow:
1. Save reports and screenshots from failing attempts.
2. Confirm test ID and failure signature.
3. File an issue for the test owner to replace fixed sleep with condition-based wait.
4. Quarantine strictly that test ID on the pull-request gate in CI staging.
5. Set a seven-day expiry and assign QA lead as approver.
6. Continue running the test in a separate observation lane.
7. Run checkout API contract tests and critical journey smoke tests as compensating controls.
8. Monitor failure rate, browser version, and runner load.
9. After fixing, execute repeated runs at target concurrency.
10. Lift quarantine, re-enable the gate, and store verification evidence.

If that UI test verifies a security-sensitive flow, compensating controls must verify that exact security behavior; generic API contract tests are not enough.

## 16. Practical example: waiver for a known defect in a release

A defect reports misrendering of a minor field on an internal page. The release owner considers allowing a limited release while a fix is underway.

The waiver request must identify:
- Specific defect ID and build/release.
- Affected page/component and user group.
- Unaffected flows.
- Business and data risk.
- Why the fix cannot enter the current release.
- Feature flags or access restrictions reducing impact.
- Alternative tests confirming core flows still work.
- Owner and fix deadline.
- Waiver expiration date.
- Approver accepting risk.

If the defect impacts regulatory data, payment amounts, or access permissions, never infer that a small UI surface equates to low risk. Assess actual impact against non-waivable policies.

## 17. Handling exceptions while a pipeline is running

Define explicitly when the gate reads exceptions:
- At pipeline initialization.
- At test/job start.
- At gate result aggregation.
- At release approval.

If an exception is revoked mid-pipeline, policy must specify whether the active run continues using its captured snapshot or re-evaluates. For critical gates, re-checking status right before release may be necessary.

To prevent inconsistent state:
- Record version/snapshot of exception policy used.
- Save evaluation timestamps.
- Do not change policy across stages without logging.
- Check expiry at the defined evaluation point.
- If the policy service is unavailable, fail closed for mandatory gates.
- Let operators view both raw results and exception decisions.

## 18. Exception request record template

A record template may include:
 
```yaml
exception:
  id: EXC-2026-014
  type: quarantine
  status: requested

target:
  test_id: UI-CHK-142
  module: checkout-ui
  pipeline: pull-request
  branch_scope:
    - feature/*
  environment: ci-staging
  failure_signature: browser-action-timeout

reason:
  summary: Shared browser fixture causes intermittent timeout
  evidence:
    - test-report-attempt-03.xml
    - screenshot-attempt-03.png
    - browser-trace-attempt-03.zip

risk:
  impact: Checkout UI state confirmation is not exercised by this test
  accepted_by: release-owner

mitigation:
  checks:
    - checkout-api-contract
    - checkout-smoke
  owner: team-checkout

validity:
  starts_at: "2026-12-11T00:00:00Z"
  expires_at: "2026-12-18T00:00:00Z"

ownership:
  requester: test-owner
  approver: qa-lead
  remediation_ticket: QA-8421
```

Values illustrate structure only. Do not use example data as live records. Systems must validate targets, approval authority, expiry, and ticket links before transitioning status to Active.

## 19. Common exception management mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| No expiry set | Waiver persists indefinitely | Mandate expiration dates |
| Overly broad package or suite scope | Masks unrelated failures | Target by test/rule/finding ID |
| No owner | Nobody accountable for fixing | Mandate owner and ticket |
| Requester self-approves high risk | Lacks independent review | Enforce approver separation |
| Rewriting failures to pass | Loses truth of test results | Keep raw result and record WAIVED separately |
| Quarantining while halting execution | Loses recovery signal | Use an observation lane |
| No compensating controls | Risk goes uncontrolled | Mandate mitigated checks with evidence |
| Auto-renewal | Exceptions drag on unreviewed | Treat extensions as fresh requests |
| No scope-match checks | Waivers apply to wrong branch/job | Validate targets and policy versions |
| Gate service errors default to pass | Unintended fail-open | Fail-closed for mandatory gates |
| No pipeline run audit | Releases lack traceability | Record exception ID and decision |
| Skipping post-fix verification | Forgotten waivers linger | Run standard gate before closing |

## 20. Checklist before activating an exception

**Scope and reason**
- [ ] Failure/finding ID and original evidence exist.
- [ ] Confirmed cause or hypothesis is described.
- [ ] Target specifies exact test/rule/module/pipeline/branch/environment.
- [ ] Activation and exclusion conditions are stated.
- [ ] Does not apply to non-waivable rules.

**Risk and approval**
- [ ] Impact and residual risk are documented.
- [ ] Compensating controls and expected evidence exist.
- [ ] Owner, remediation ticket, and deadline exist.
- [ ] Approver holds authority and provides independent review when required.
- [ ] Start and expiry timestamps are clear in a standardized timezone.

**CI/CD and monitoring**
- [ ] Policy matches strictly the intended scope.
- [ ] Raw failures remain visible in reports.
- [ ] Exception ID and decision are audited.
- [ ] Compensating controls run and emit outcomes.
- [ ] Pre-expiry alerts exist.
- [ ] Expiry/revocation reverts the gate to default policy.
- [ ] Extension workflow requires a fresh review.

**Closing the exception**
- [ ] Root cause resolved or a new decision recorded.
- [ ] Normal test/check re-enabled.
- [ ] Verification outcomes meet criteria.
- [ ] Artifacts and approval history archived.
- [ ] Exception transitions to Verified/Closed and no longer matches pipelines.

Managing exceptions by specific timeframe and scope helps teams handle unmet gates while preserving result transparency. A valid waiver must attach to a specific failure, narrow scope, owner, approver, reason, risk, compensating control, and expiry. Pipelines must retain raw failures, explicitly record waived decisions, validate scope and timeframe at evaluation time, and automatically revert to standard gates upon expiration or revocation.

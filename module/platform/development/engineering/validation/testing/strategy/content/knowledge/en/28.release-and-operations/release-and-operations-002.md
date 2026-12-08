# Reconciling Quality Criteria and Active Exceptions

## 1. Purpose and Scope

During the release and operations phase of VALIDATION_TESTING_STRATEGY, the team must determine whether test evidence satisfies agreed quality criteria while identifying approved exceptions that remain active. This reconciliation turns test results into an auditable basis for the release decision: release, conditional release under proper authority, or hold for remediation.

Quality criteria describe conditions that must be met. An exception describes a specific case approved to be handled differently from standard criteria or processes within a defined scope and time window. Both pieces of information must be reviewed together while preserving their distinct meanings: an exception does not automatically alter the original criterion, and having an exception in the record does not mean it is still valid at release time.

This lesson explains how to identify applicable criteria, reconcile results against evidence, evaluate exception validity, and document conclusions. Quantitative thresholds, approval roles, and mandatory rules must be drawn from the product's active standards, contracts, policies, or release plans. Never invent a single universal threshold for every system.

## 2. Identifying the Right Set of Applicable Criteria

Before reading test results, identify the exact set of criteria used to evaluate the release. A criterion is only meaningful when you know which product, version, environment, and change scope it applies to.

Minimum information to establish includes:

- **Criterion source:** quality standards, product requirements, service contracts, safety or security policies, test plans, and approved release conditions.
- **Version and effective date:** version identifier, effective date, change history, and responsible person or team maintaining it.
- **Applicable scope:** services, components, business flows, platforms, environments, user groups, and relevant change types.
- **Measurement method and pass conditions:** metrics, datasets, test loads, configurations, observation durations, tools, and acceptance thresholds.
- **Mandatory conditions:** requirements whose failure blocks release under current policy or commitments.

Do not take a number from an old report and assume it is the current threshold. For example, response time in a test run can only be compared against a performance target if load, data, environment, measurement method, and system version are sufficiently comparable. If criteria have changed, results must be evaluated against the criteria version appropriate for the release decision; any transition between versions requires rationale and traceability.

## 3. Common Criteria Categories for Reconciliation

The exact checklist depends on the product and the risk of the change. The categories below provide a reference framework for building a reconciliation table, not a set of default thresholds.

| Criteria Category | Questions to Answer | Commonly Used Evidence |
|---|---|---|
| Functionality and business logic | Do core flows, business rules, and edge cases work correctly? | Functional test results, integration tests, acceptance records |
| Reliability and stability | Does the system sustain operation under expected conditions and handle errors gracefully? | Endurance tests, error rates, logs, monitoring metrics, and recovery results |
| Performance and scalability | Are latency, throughput, and resource usage within applicable limits? | Load test reports, environment configuration, measurement data, and trend charts |
| Security and privacy | Are data protection, authentication, authorization, and vulnerability handling requirements met? | Scan results, security testing, configuration reviews, and finding remediation records |
| Compatibility and deployability | Does the release work on supported platforms, versions, and configurations? | Compatibility matrices, installation, upgrade, and deployment tests |
| Operability | Can operations observe, diagnose, back up, and recover the service? | Alert checks, dashboards, runbooks, recovery drills, and rollback plans |
| Regression and impact scope | Do changes break previously verified behavior? | Regression test suites, impact analysis, and requirement-to-test traceability |

Each criterion needs a clear way to determine its outcome. For quantitative criteria, record the measured value, unit, threshold, and measurement conditions. For qualitative criteria, describe passing indicators, failing indicators, and required evidence. Avoid unverifiable conclusions such as "tested", "looks fine", or "low risk" without supporting grounds.

## 4. Process for Reconciling Results Against Criteria

### Step 1: Lock the Evaluation Scope

Specify the build ID or release version, changed components, environment, configuration, test execution timestamps, and out-of-scope items. This scope must align with the scope of the cited criteria and exceptions. Results from a different code branch, environment, or build cannot be substituted unless equivalence has been proven.

### Step 2: Gather and Verify Evidence

For each criterion, locate relevant test results or operational records. Check evidence provenance, timestamp, version, configuration, completeness, and traceability. A report lacking build version or execution environment may be insufficient to prove the current release meets requirements.

If results are missing, failed due to tooling issues, or cannot be reproduced, record them as insufficient evidence. Never manually flip that status to passed. When reruns are necessary, keep both before and after results, the reason for rerunning, and any changes made to environment or data.

### Step 3: Compare Actual Results Against Pass Conditions

Reconcile each criterion using the approved measurement method and thresholds. For quantitative criteria, compare measurements using the same units and conditions. For qualitative criteria, compare each observed condition against the passing description. Record deviations, impact severity, affected scope, and links to raw evidence.

### Step 4: Classify Statuses

Consistent statuses such as the following can be used in the evaluation table:

- **Met:** valid evidence shows the criterion is satisfied within the exact scope.
- **Not Met:** evidence shows the pass condition was violated.
- **Insufficient Evidence:** results are missing, unreliable, or lack enough information to conclude.
- **Not Applicable:** the criterion falls outside the release scope; rationale and basis for determination must be recorded.
- **Handled by Exception:** the criterion is not met through standard means, but a specific exception is confirmed active and covers the exact case.

The "Handled by Exception" status must link to the exception record. Never change a failing test result to passing simply because someone accepted the risk. The original result must be preserved so decision-makers understand exactly what is being accepted.

### Step 5: Aggregate Impact on the Release Decision

Review criteria that are Not Met, Insufficient Evidence, and Handled by Exception alongside severity, likelihood, impact scope, and controls. A mandatory criterion can serve as a release-blocking condition under current policy even when all other criteria pass. Only a person or role authorized by the process may decide to accept risk or approve a conditional release.

## 5. Evaluating Whether an Exception Is Active

Exceptions are typically used when a known deviation exists and the organization needs a controlled, temporary workaround. Exceptions may involve deferring a bug fix, temporarily altering a test step, limiting support scope, or accepting an assessed risk. Form and approval authority must follow organizational process.

An exception record contains enough information to evaluate when it covers the following items:

1. **Identifier:** unique exception ID, status, and creation date.
2. **Proposed deviation:** which criterion or requirement is unmet, what the actual result is, and which evidence confirms the deviation.
3. **Scope:** specific services, components, versions, environments, user groups, and scenarios covered.
4. **Rationale:** why it cannot be fixed prior to release and why temporary acceptance is requested.
5. **Risk assessment:** potential impact, severity, likelihood, and related dependencies.
6. **Compensating controls:** feature limits, enhanced monitoring, alerts, manual procedures, rollback plans, or other verifiable measures.
7. **Accountability:** requester, remediation owner, approval role, and approval evidence.
8. **Timeframe:** effective start time, expiration time or end condition, and review milestones.
9. **Closure plan:** remediation tasks, assignee, target completion milestone, and evidence required to close the exception.

When checking validity, do not look only at an "Approved" status label. Simultaneously verify:

- Approval came from the proper authorized role and remains traceable.
- The exception has not expired, been revoked, superseded, or closed.
- The current release falls within the approved versions, components, environments, and scenarios.
- Accompanying conditions remain satisfied, such as traffic limits, disabling a feature, enabled alerts, or on-call coverage.
- Risk has not shifted in a way that invalidates the original basis for acceptance.
- The remediation plan and review milestones still have an assigned owner.

If approval evidence is missing, the exception is expired, scope does not match, or control conditions are no longer met, do not treat that exception as a valid basis for a release decision. Change the evaluation status to Insufficient Evidence or Uncovered, notify the owner, and handle per process. Never self-extend or expand exception scope.

For legal, safety, security, or contractual obligations, verify beforehand whether the governing rules allow exceptions and who holds authority to grant them. An internal approval cannot automatically override mandatory obligations or external regulatory/authority approval.

## 6. Criteria and Exception Reconciliation Table

Maintain a summary table that traces back to detailed evidence. The example below illustrates the structure; IDs, thresholds, and statuses are hypothetical data to demonstrate how to record information, not default product policies or metrics.

| ID | Criterion and Pass Condition | Result, Evidence | Related Exception | Validity and Controls | Conclusion |
|---|---|---|---|---|---|
| Q-01 | Primary checkout flow completes per business rules | Regression suite passed; link to release build report | None | Not applicable | Met |
| Q-02 | p95 latency stays within threshold under locked load config | Measured above threshold; load report specifies environment and timestamp | EX-014 | Approval active; rate limiting and alerts are active | Handled by exception, monitor conditions |
| Q-03 | Zero release-blocking security findings remain | Scan report has one finding not yet fully triaged | EX-019 cited but lacks approval evidence | Validity unverifiable | Insufficient evidence; not covered by exception |

When building a real table, each row must link to the criterion source document, test run, defect or finding, exception record, and related decision. If one exception covers multiple criteria, record each relationship explicitly; if one criterion has multiple exceptions across different environments, do not merge them into a single conclusion.

## 7. Practical Example: Performance Exception in a Release

Suppose a service version modifies a query flow. The release plan requires checking latency at a defined load level. Measurements show p95 latency exceeds the approved threshold, while related functional and regression tests pass.

The development team proposes an exception because optimization requires more time. The record specifies the applicable build and environment, actual measurements, affected user group, root cause, temporary rate limit, required dashboards and alerts, on-call owner, approver, expiration time, and remediation plan.

Before deciding, the release lead checks each condition. If the exception has been approved by the proper authority, has not expired, covers the exact current build and environment, and the limits and alerts have been verified, the record can be submitted for conditional release consideration per process. The conclusion must still explicitly state that the performance criterion is unmet and the risk is accepted.

If the build changes after approval, traffic exceeds the limit, alerts fail to function, or the exception expires, the prior basis for acceptance may no longer hold. The team must re-evaluate per process; do not copy old approvals onto a new scope. This example shows that an exception's validity depends on actual conditions and approved scope, not merely on the record once having an approved status.

## 8. Recording Decisions and Maintaining an Audit Trail

A pre-release evaluation record should capture at minimum:

- Evaluated version or build ID, environment, and data freeze timestamp.
- Criteria set version and approval source of the criteria set.
- Result per criterion, evidence links, and items that are Not Met or Insufficient Evidence.
- List of cited exceptions, their scope, expiration, control conditions, and validity verification evidence.
- Residual risks, mitigation measures, owners, and next review date.
- Release decision, accompanying conditions, authorized decision-maker, and decision timestamp.

After release, monitor conditions attached to exceptions. If metrics exceed limits, controls become ineffective, new impacts emerge, or remediation deadlines arrive, the operations team must trigger agreed actions: shed load, disable features, roll back, handle the incident, or escalate back to the approval board/process. Once an exception is resolved, archive verification evidence, update status, and close the link to the related release.

Both criteria and exceptions need change histories. Modifying thresholds, extending deadlines, or expanding scope requires rationale, actor, approver, and timestamp. This history enables future reviewers to understand what information informed the decision at that time.

## 9. Pitfalls to Avoid

- **Using the wrong criteria version:** comparing against outdated documents or unapproved thresholds. Verify source and version before evaluating.
- **Using out-of-scope evidence:** taking results from another build, environment, or configuration without proving equivalence. Tie evidence to the exact release target.
- **Treating missing data as passed:** absent, errored, or irreproducible results do not prove a criterion is met. Explicitly record Insufficient Evidence.
- **Assuming every approved exception is still valid:** ignoring expiration, scope, or accompanying conditions. Re-verify at decision time.
- **Folding exceptions into test pass results:** erasing the trace of actual deviations. Keep original results intact and link the exception as a separate basis for handling.
- **Extending exceptions via untraceable conversations:** lacking records and proper authority approval. Update through the formal process.
- **Failing to monitor post-release:** control conditions can lose effectiveness after deployment. Attach accountability, alerts, and review milestones to exceptions.

## 10. Pre-Release Finalization Checklist

1. Criteria set has the right version, source, scope, and effective date.
2. Each criterion has clear pass conditions and an appropriate verification method.
3. Evidence is tied to the exact build, environment, configuration, and execution run.
4. All results are clearly classified: Met, Not Met, Insufficient Evidence, Not Applicable, or Handled by Exception.
5. Each cited exception has verified approval, scope, expiration, control conditions, and remediation plan.
6. Residual risks and release conditions have assigned owners.
7. The final decision has supporting rationale, proper authority, and a preserved audit trail.
8. Conditions requiring post-release monitoring have been handed over to the operations team.

Only finalize the conclusion when a decision-maker can trace from each criterion to its evidence, from deviations to exceptions (if any), and onward to approvals and operational conditions. This clear chain of links ensures the release decision can be explained, reviewed, and re-evaluated whenever the system or risk level changes.

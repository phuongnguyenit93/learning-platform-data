# Building a Criteria-Based and Risk-Based Validation Plan

A service can pass unit tests and integration tests and still not be ready for production. Users may fail to complete a business journey spanning multiple services; alerts may not reach the right person; backups may run while restores fail to meet the RTO; or a degraded dependency may cause queues to grow past their deadlines. If you only test against a pre-existing checklist without tying it to risks and acceptance criteria, the team cannot easily tell whether operational conditions have been sufficiently validated.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, the goal is to assess the operational readiness of a service before promoting it to production—from ownership, SLIs/SLOs, and system capacity to alerting, runbooks, and incident response. An overall validation plan must turn those expectations into observable criteria, scoped tests, traceable evidence, and accountable go/no-go decisions.

This lesson explains how to build a criteria-based and risk-based validation plan: defining objectives and scope, analyzing risks, establishing acceptance criteria, linking requirements to tests and evidence, selecting validation methods, preparing environments and data, prioritizing by risk level, organizing execution, handling defects and exceptions, assessing residual risk, and feeding the results into an Operational Readiness Review (ORR).

## 1. Objectives of the Validation Plan

A validation plan describes how an organization demonstrates that a service meets the prerequisites for deployment and operational handoff. It connects requirements, risks, acceptance criteria, test methods, owners/executors, and evidence.

A good plan answers:

- Which service or change is being evaluated?
- What are the critical business journeys and operational conditions?
- What could cause major impact if it does not work properly?
- Which controls mitigate or detect each risk?
- Which criteria must be met before production?
- Which methods are strong enough to verify each criterion?
- What environments, data, permissions, and dependencies need to be prepared?
- Who executes, who reviews, and who decides to accept the results?
- Where is evidence stored and how is it retrieved?
- What conditions cause the plan to stop, re-run, or require a go/no-go review?

### Distinguishing Verification and Validation

- **Verification:** checking whether a product or component is built correctly according to specifications. For example: an API returns the right schema, policies are applied, or migrations create the right indexes.
- **Validation:** checking whether the solution meets actual user needs and real operating conditions. For example: users complete transactions within target times, the service maintains its SLO, and the on-call team can recover when a dependency fails.

The two activities complement each other. A configuration may be syntactically valid yet fail to meet capacity; a component test may pass while the end-to-end flow fails due to timeouts between services.

### Validation Is More Than Software Testing

Readiness scope also covers:

- People and ownership.
- Monitoring, alerting, and telemetry.
- Runbooks, escalation, and on-call.
- Capacity, dependencies, and quotas.
- Backup, restore, and disaster recovery.
- Security, access, and audit.
- Release, rollback, and change control.
- Support, vendors, and communication procedures.

The plan must validate operability as well, not just code behavior.

## 2. Defining Target and Validation Scope

Before selecting tests, clearly define what needs to be proven and the boundaries of the plan. Too broad a scope makes the plan impossible to complete; too narrow a scope misses critical dependencies or journeys.

### Inputs

- Service name, owner, and business capability.
- Architecture and dependency graph.
- Primary user journeys or business transactions.
- API/event contracts and data flows.
- SLIs/SLOs and error budgets.
- Risk register and security requirements.
- Capacity model, traffic forecast, and quotas.
- Deployment topology, regions, and failure domains.
- Runbooks, alerts, on-call, and escalation paths.
- Backup/restore, RTO/RPO, and recovery procedures.
- Release/change records and recent changes.
- Vendor SLAs, support plans, and maintenance notices.

### Defining Scope

Explicitly state:

- Services, components, and versions being evaluated.
- Environments, regions, clusters, tenants, or accounts.
- Business journeys in scope.
- Internal and external dependencies.
- Types of tests to be performed.
- Conditions that cannot be validated within this plan.
- Assumptions and limitations.
- Start/end dates and decision milestones.

Do not use phrases like "test the entire system" without listing specific components, flows, and conditions.

### In-Scope and Out-of-Scope

| Scope | Examples |
|---|---|
| In-scope | Order creation, payment, data persistence, event publishing, async processing, alerting, and rollback |
| In-scope | Latency/availability SLOs, peak capacity, and dependency failures |
| In-scope | Production permissions, runbooks, on-call, and support escalation |
| Out-of-scope with justification | Integration with a vendor that has no sandbox yet or is not permitted for testing |
| Out-of-scope with justification | Full-region disaster recovery if the exercise is scheduled separately |
| Out-of-scope with justification | Journeys not being released in the current release |

Every out-of-scope item must record its residual risk, compensating measures, and approver. Never use out-of-scope to hide an unperformed critical control.

## 3. Building a Risk Assessment as the Basis for Prioritization

Risk-based validation invests more effort in scenarios with high likelihood or severe impact. It also helps explain why one test is run in depth, another is sampled, or an item is deferred in a controlled manner.

### Identifying Risks

Ask:

- What could fail?
- Which components, data, or journeys are affected?
- What is the trigger condition?
- What are the consequences for users, revenue, data, security, or operational obligations?
- What is the likelihood of detection before impact occurs?
- Are there preventive or mitigating controls?
- What could the recovery time and blast radius be?

### Common Risk Categories

- Functional: incorrect transactions, corrupted data, incomplete workflows.
- Availability: service or dependency unreachable.
- Performance/capacity: latency, saturation, quota exhaustion, or queue backlog.
- Resilience: loss of node, zone, dependency, or network path.
- Data: lost, duplicated, out-of-order, or inconsistent data.
- Security: overly broad permissions, exposed secrets, missing audit trails, or policy bypass.
- Change/release: failed rollout, incompatible migration, unfeasible rollback.
- Observability: missing metrics/logs/traces, misfired or misrouted alerts.
- Operational: unclear owner, inaccurate runbook, under-prepared on-call.
- Vendor/support: SLA, quota, escalation, or maintenance not met.

### Scoring Risks

Organizations may evaluate likelihood and impact using qualitative or quantitative scales. For example:

| Level | Likelihood | Impact |
|---|---|---|
| 1 - Low | Rare, with multiple effective controls | Minor impact, easy to recover |
| 2 - Medium | Possible under defined conditions | Affects a single feature or small group |
| 3 - High | Has occurred or conditions make recurrence easy | Affects critical business, SLOs, or multiple groups |
| 4 - Very High | Likely to occur frequently or weak controls | Data loss, major security impact, or severe outage |

Risk Score = Likelihood × Impact can be used for relative ranking. Scores do not replace judgment: a severe security or data loss risk may require high priority even if likelihood is low.

### Recording Residual Risk

After controls are in place, assess the remaining risk:

- Which controls have been implemented?
- How have those controls been tested?
- What evidence shows how the risk level was reduced?
- What remains unresolved?
- Who has authority to accept residual risk?
- For how long is it accepted, and when will it be reviewed again?

Do not mark a risk as "low" just because a remediation ticket was created. Look at the actual status and control evidence.

## 4. Turning Risks into Validation Criteria

Every significant risk needs acceptance criteria clear enough for someone else to determine pass/fail without guessing.

### Criterion Structure

A criterion should include:

- Stable ID.
- Requirement or risk covered.
- Applicable conditions and scope.
- Expected result.
- Pass/fail threshold or rule.
- Validation method.
- Evidence source.
- Accountable owner and reviewer.

### Writing Measurable Criteria

| Vague Criterion | Validatable Criterion |
|---|---|
| Service must be fast | p95 of create-order is under 800 ms under the defined workload |
| Queue must not pile up | 99% of critical messages complete within 2 minutes and oldest age does not exceed deadline |
| Backups must be good | Restore exercise proves data validity and meets approved RTO/RPO |
| Alerts must work | Alert simulation pages primary, escalates to secondary, and includes a runbook link |
| Rollback must be safe | Rollback rehearsal restores a stable version and verifies business transactions |
| Permissions must be secure | Role test proves principal can only perform actions within granted scope |

Numeric thresholds in the examples are illustrative only. Official targets must come from approved SLOs, business requirements, risk appetite, and capacity models.

### Measurement Conditions and Boundaries

A performance criterion must specify:

- Workload profile and concurrency.
- Payload, dataset, and test duration.
- Region/network path.
- Application and dependency versions.
- Metric aggregation and percentiles.
- Warm-up, steady state, and cooldown.

A recovery criterion must specify:

- Failure scenario.
- Timing start point.
- Definition of recovered.
- Data and transactions checked.
- Stop conditions and execution authority.

Do not compare test results if measurement conditions differ without explaining the differences.

## 5. Linking Requirements, Risks, Tests, and Evidence

A traceability matrix shows where each requirement or risk is validated and what evidence exists. It provides the basis for identifying coverage gaps before an ORR.

### Traceability Matrix

| Requirement/Risk ID | Criterion ID | Test ID | Result | Evidence | Owner |
|---|---|---|---|---|---|
| R-AV-01 | AC-AV-01 | TC-E2E-01 | Pass/Fail | Link report | Service owner |
| R-PERF-02 | AC-PERF-02 | TC-LOAD-04 | Pass/Fail | Load result | Performance owner |
| R-REC-01 | AC-REC-01 | TC-DR-02 | Pass/Fail | Restore report | Recovery owner |
| R-OBS-03 | AC-OBS-03 | TC-ALERT-05 | Pass/Fail | Page event | SRE |
| R-SEC-04 | AC-SEC-04 | TC-IAM-03 | Pass/Fail | Access test | Security owner |

An actual matrix must link to real records in test management, issue trackers, CI/CD, or an evidence repository. Do not use illustrative statuses as executed results.

### Multi-Dimensional Coverage

- Requirement coverage: requirements have corresponding criteria and tests.
- Risk coverage: risks have controls and verification methods.
- Journey coverage: critical journeys have been executed end-to-end.
- Component/dependency coverage: critical components have been tested.
- Failure-mode coverage: controlled failure scenarios have been exercised.
- Operational coverage: alerts, runbooks, access, on-call, and recovery have been verified.

A high coverage percentage does not automatically prove readiness. A test may be marked pass yet fail to represent real risk or lack credible evidence.

### Identifying Test Gaps

Each risk without a test requires one of the following decisions:

- Add a test before go/no-go.
- Use accepted alternative evidence.
- Limit rollout scope to reduce impact.
- Accept residual risk by an authorized approver, with a review deadline.
- Delay the release if risk exceeds tolerance.

Do not leave test mappings blank without a decision.

## 6. Choosing Validation Methods Based on Risk

Not every risk is tested with the same kind of test. Choose a method suited to what needs to be proven and the potential impact.

### Functional and End-to-End Tests

Verify business journeys from start to final outcome:

- Creating and updating transactions.
- Authentication and authorization.
- Calling dependencies and handling responses.
- Publishing/consuming messages.
- Idempotency, duplicates, and ordering.
- Data outcomes and side effects.

### Integration/Contract Tests

Verify schemas, APIs, protocols, compatibility, timeouts, error mapping, and version contracts between components. Contract tests are useful for catching breaking changes before running full E2E suites.

### Performance/Capacity Tests

Verify baseline, peak, burst, soak, saturation, queue growth, and drain time. Respect vendor limits and avoid generating unapproved load against production.

### Resilience/Failure Tests

Verify dependency timeouts, node/zone loss, network interruptions, retry storms, circuit breakers, failover, and degraded modes. Choose an appropriate environment and blast radius; do not run risky fault injection without approval.

### Recovery Tests

Validate backup, restore, replication, failover, failback, reconciliation, and RTO/RPO. A successful backup job does not replace a restore exercise.

### Security/Access Tests

Verify least privilege, role boundaries, secret handling, audit events, encryption, network policies, and key security controls.

### Operational Readiness Tests

Verify alert routing, on-call acknowledgement, escalation, runbook walkthroughs, handoffs, support contacts, dashboard drill-downs, and PIR/action workflows where applicable.

### Evidence Review

Some criteria can be verified using existing records such as vendor certificates, audit reports, contracts, or prior test reports. Verify the source, expiration, scope, and applicability of the evidence; do not assume old documents remain valid.

## 7. Building a Layered Test Strategy

A test strategy describes validation layers and how they complement one another. Catch defects early at the appropriate layer, then reserve E2E and exercises for journeys and risks that must be verified in realistic context.

### Validation Layers

1. Static/configuration checks: schemas, policies, IaC, secret references, and metadata.
2. Unit/component tests: logic within component boundaries.
3. Contract/integration tests: communication between services and dependencies.
4. System/E2E tests: business journeys across components.
5. Non-functional tests: performance, capacity, resilience, and security.
6. Operational exercises: alerts, runbooks, rollbacks, restores, and on-call.
7. Production verification: canary, synthetics, and SLI monitoring post-rollout.

Not every layer needs to run all tests on every release. Small changes can use a tailored regression set; architectural changes or data migrations require deeper scope.

### Selecting E2E Journeys

Prioritize journeys that:

- Generate core business value.
- Traverse multiple dependencies.
- Have side effects or hard-to-reverse data changes.
- Have explicit deadlines/SLOs.
- Have previously caused incidents or carry a high risk score.
- Have high usage or a large blast radius.

Each journey needs input data, preconditions, steps, expected results, side effects, and a way to verify final state.

### Avoiding Over-Reliance on One Test Layer

Full E2E suites can be slow, flaky, and hard to diagnose. Unit/integration tests are fast but do not prove the full path. Operational exercises prove processes and people but do not replace code correctness checks. Combine layers according to purpose.

## 8. Defining Validation Environments and Data

Test results are meaningful only when the environment is close enough to the target operating conditions or when the limits of any differences are clearly understood.

### Environment Parity

Compare:

- Runtime and platform versions.
- Network, DNS, TLS, and routing.
- IAM, secrets, and permission models.
- Database engines, schemas, and indexes.
- Brokers, queues, partitions, and consumer configurations.
- Feature flags and runtime configs.
- Observability agents, exporters, and alert rules.
- Resource limits, quotas, and autoscaling.

Document differences between staging and production. Do not extrapolate production capacity from a smaller staging environment without a calibrated model.

### Test Data

Test data must:

- Represent realistic sizes and distributions.
- Be safely recreatable and cleanable.
- Contain no unnecessary personal data or production secrets.
- Cover valid, boundary, error, and legacy states.
- Support checking duplicates, ordering, and reconciliation.
- Carry identifiers for tracing across logs/traces.

For sensitive data, use synthetic data or masking per policy. Do not copy production databases into test environments without approval and safeguards.

### Test Permissions and Accounts

Prepare:

- Test identities for users and workloads.
- Minimum required roles.
- Vendor sandboxes/test tenants.
- Managed, time-bound credentials.
- Audit logging for validation actions.
- Procedures to revoke permissions after completion.

Do not share personal credentials or hardcode secrets in test scripts.

## 9. Prioritizing by Risk

Plans often have more tests than available execution time or capacity. Prioritize based on risk, dependencies, and evidence value.

### Reference Priority Tiers

| Level | Characteristics | Handling |
|---|---|---|
| P0 - Gate | Unacceptable risk or mandatory pre-production condition | Must pass before go decision |
| P1 - High | Major impact or significant likelihood of recurrence | Execute prior to release or broad rollout |
| P2 - Medium | Limited impact, with workarounds and monitoring | Schedule within the validation window |
| P3 - Low | Low risk, can be checked periodically | Track or place in backlog with an owner |

This is a reference grouping; use your organization's taxonomy if one exists. A P0 test must have clear criteria and an authorized person to accept the result.

### Dependency-Based Ordering

Run foundational tests before end-to-end tests:

- Connectivity and identity.
- Schema/contract compatibility.
- Data migration prerequisites.
- Dependency quotas and sandbox availability.
- Observability pipeline.

If basic dependencies do not work, E2E failures may yield little useful signal. However, keep an end-to-end test queued after prerequisites pass.

### Accounting for Time and Cost

Estimate:

- Setup and cleanup.
- Execution time and result wait times.
- Repetitions needed to check for flaky behavior.
- Required participants and vendor schedules.
- Time to fix defects and retest.
- Required windows or approvals.

Do not schedule validation right up against go-live with no buffer for defects and retesting.

## 10. Building a Validation Schedule and Assigning Roles

A validation schedule should show sequence, dependencies, owners, and decision points. A test may involve multiple participants, but it needs one person accountable for the result.

### Roles

- Validation lead: manages scope, plan, progress, and traceability.
- Test owner: designs and executes test cases.
- Service owner: confirms business criteria and readiness.
- Technical owner: supports components/dependencies.
- SRE/operations: verifies SLIs/SLOs, alerts, runbooks, capacity, and recovery.
- Security/data owner: verifies domain-specific controls.
- Reviewer: evaluates results and evidence.
- Approver/go-no-go authority: makes decisions per policy.

### Schedule

A schedule should include:

- Test ID and related criterion/risk.
- Owner, reviewer, and collaborators.
- Prerequisites and dependencies.
- Environment/data.
- Planned start/end and duration.
- Priority and risk.
- Status and blockers.
- Evidence location.
- Retest window.
- Go/no-go checkpoint.

### Dependency Graph

~~~mermaid
flowchart TD
    A[Scope and risk assessment] --> B[Criteria and traceability]
    B --> C[Environment/data readiness]
    C --> D[Component/contract tests]
    D --> E[E2E business journeys]
    E --> F[Performance/resilience/recovery]
    F --> G[Operational exercises]
    G --> H[Evidence review]
    H --> I[Go/no-go decision]
~~~

Independent branches can run in parallel, but prerequisites must pass before dependent tests begin. Specify when a branch can start and its stop conditions.

## 11. Preparing Test Cases and Execution Records

Test cases need enough detail for someone else to repeat them and understand the results.

### Test Case Structure

- Test ID and title.
- Related risk/requirement/criterion.
- Objective.
- Priority.
- Preconditions and environment.
- Test data.
- Steps or workload profile.
- Expected result.
- Pass/fail rule.
- Cleanup.
- Evidence to collect.
- Owner/reviewer.

### Execution Record

Each run must record:

- Run ID, test ID, and timestamp.
- Commit/build/artifact and config version.
- Environment, region, and dependency versions.
- Dataset and run parameters.
- Step-by-step results.
- Logs, traces, metrics, screenshots, or reports.
- Pass/fail/blocked/skipped.
- Defect reference and executor.

Do not overwrite old execution records when re-running. Each run needs a unique identifier to compare before and after fixes.

### Results Are More Than Pass/Fail

You can use:

- Pass: criterion met with complete evidence.
- Fail: criterion not met.
- Blocked: cannot run due to a prerequisite/dependency.
- Skipped: decided not to run, with rationale and approval if needed.
- Inconclusive: insufficient data or unstable results.
- Not Applicable: criterion does not apply within scope, with rationale.

Blocked, skipped, and inconclusive do not count as pass. A disposition decision is required before go/no-go if they relate to a gate.

## 12. Collecting and Managing Evidence

Evidence must be sufficient for an independent reviewer to verify under what conditions a test ran and whether the results satisfy the criterion.

### Appropriate Evidence

- Test reports and execution records.
- CI/CD runs, commits, and artifact digests.
- Dashboard snapshots or query references.
- Metric time series and SLI/SLO reports.
- Trace/log references with correlation IDs.
- Alert/page events and acknowledgement records.
- Backup/restore/failover reports.
- Security scans and access test results.
- Vendor cases, SLA/contract references.
- Runbook exercise records and reviewer sign-off.
- Change approvals and deployment events.

### Evidence Metadata

Record:

- Evidence ID.
- Related test/criterion/risk.
- Source and timestamp.
- Environment/version.
- Creator and reviewer.
- Summary of contents or outcome.
- Storage link with appropriate access controls.
- Retention and classification if required.

### Protecting Evidence

- Do not store tokens, secrets, or unnecessary personal data.
- Link to controlled repositories rather than attaching broad payloads.
- Preserve original results and edit history.
- Clearly note missing or inaccessible evidence.
- Ensure reviewers and decision-makers have viewing access.
- Retain evidence according to retention policies.

A screenshot without a timestamp, environment, or test ID may not suffice to prove a result. Prefer automated reports and records with metadata.

## 13. Managing Defects, Blockers, and Retests

When a test fails, classify it by risk and impact. Not every defect blocks production, but every defect requires an owner and a clear decision.

### Defect Record

Record:

- Defect ID and test run.
- Affected criterion/risk.
- Expected and actual results.
- Steps to reproduce.
- Severity/priority and blast radius.
- Evidence/logs/traces.
- Workaround or mitigation.
- Owner, due date, and target release.
- Retest requirements.

### Blockers

Blockers can include:

- Unavailable environment or vendor sandbox.
- Missing permissions, test data, or approvals.
- Dependency outage.
- Unreliable test harness.
- Broken evidence pipeline.
- Incomplete prerequisites.

State clearly what the blocker prevents proving. If a P0 test is blocked, the gate cannot be considered passed just because there were no failures.

### Retesting and Regression

After a fix:

1. Confirm fix/build/config version.
2. Re-run the failed test.
3. Run regression tests for related journeys and dependencies.
4. Check for side effects or unintended changes.
5. Collect new evidence and link it to the defect.
6. Have a reviewer confirm the result.

Keep execution records from before and after the fix for traceability.

### Defect Triage

Prioritize by:

- Impact on P0/P1 criteria.
- Data loss, security, or transaction correctness.
- Availability/latency/SLO impact.
- Reproducibility and scope.
- Availability of workarounds and detectability.
- Time required to fix and retest.

Do not downgrade severity merely to protect a release date.

## 14. Evaluating End-to-End Operational Criteria

Readiness criteria must be validated along real journeys and in appropriate failure scenarios.

### Ownership and Support

- Service owners and dependency owners are identified.
- Primary/secondary on-call can receive pages.
- Escalation contacts and support paths work.
- Production and break-glass permissions follow least privilege.

### SLIs/SLOs and Observability

- SLIs accurately measure business journeys.
- Dashboards reflect availability, latency, errors, and saturation.
- Alerts link to actions, owners, and runbooks.
- Logs/metrics/traces correlate via correlation context.
- Telemetry pipelines have health monitoring and retention.

### Capacity and Dependencies

- Peak/burst workloads meet capacity objectives.
- Quotas and connection limits have headroom.
- Queue backlog and oldest age meet deadlines.
- Dependency failures do not cause retry storms or cascade failures.
- Fallback/degraded modes are validated.

### Data Protection and Recovery

- Backups can be restored.
- RTO/RPO meet approved targets.
- Replication, consistency, and reconciliation are verified.
- Rollback/failover/failback have runbooks and evidence.
- Idempotency protects side effects during retries/replays.

### Security and Change

- IAM, secrets, certificates, and network policies are verified.
- Audit logs capture critical operations.
- Release artifacts and configurations are traceable.
- Migrations have compatibility and recovery strategies.
- Change approvals, maintenance windows, and communications are ready.

### Incident Readiness

- Incident declaration and incident commander roles are clear.
- On-call responders can triage and coordinate.
- Communication templates and stakeholder paths are ready.
- PIR and corrective action workflows have owners.
- Known gaps are documented and managed by risk.

## 15. Defining Go/No-Go Criteria

Go/no-go is a decision based on evidence and residual risk. Decisions should not rely on a gut feeling that "we ran a lot of tests."

### Go Conditions

Typically required:

- P0 gates pass.
- Critical business journeys pass.
- No unresolved or improperly accepted severe defects.
- SLIs/SLOs, capacity, and dependencies align with targets.
- Security/access controls meet requirements.
- Monitoring, alerts, runbooks, and on-call work.
- Backup/restore and rollback/recovery have suitable evidence.
- Owners, support, and escalation are ready.
- Evidence is complete, traceable, and reviewed.
- Residual risks are accepted by authorized approvers.

### No-Go Conditions

Examples:

- Critical journey fails or produces incorrect data.
- Security or data protection gates fail.
- No owner/on-call for a critical service.
- Unable to detect or respond to major failures.
- Backup/restore fails to meet committed targets.
- Insufficient capacity/quota for expected workload.
- Critical dependency lacks mitigation or risk acceptance.
- Insufficient evidence to verify a mandatory criterion.
- Blockers prevent critical tests from running.

### Conditional Go

Some organizations allow conditional rollout if residual risk is bounded and guardrails exist:

- Canary or phased rollout with limited traffic.
- Feature flags or kill switches.
- Enhanced monitoring and standby staffing.
- Short remediation deadlines with specific owners.
- Clear rollback triggers and decision authority.
- No rollout expansion until gates are met.

Conditional Go requires explicit approval and must not be used to bypass mandatory controls or irreversible risks.

### Decision Makers

Record:

- Go/no-go authority.
- Service owner.
- Operations/SRE reviewer.
- Security/data approver when applicable.
- Risk owner for exceptions.
- Date, time, and evidence reviewed.
- Decision, conditions, and review deadline.

## 16. Managing Residual Risk and Exceptions

Not every risk can be eliminated before production. However, unresolved risks must be visible, assessed, and accepted with proper authority.

### Risk Acceptance Record

Record:

- Risk ID and description.
- Reason it cannot be resolved yet.
- Likelihood/impact and residual risk.
- Affected scope.
- Mitigation/guardrails.
- Risk acceptor.
- Expiry or review date.
- Conditions for revoking acceptance.
- Evidence and links to action items.

### Distinguishing Exceptions from Passes

A failed criterion that is conditionally accepted remains an exception. Do not change a test result to pass to reflect a business decision. Keep separate:

- Test result.
- Risk decision.
- Approval.
- Mitigation.
- Expiry/review.

### Post-Go-Live Tracking

For accepted residual risks:

- Attach monitoring alerts or metrics.
- Assign a tracking owner and escalation path.
- Set a post-rollout review milestone.
- Define rollback or rollout-halt conditions.
- Close the action when the fix is deployed and verified.

## 17. Scheduling Validation and Managing Changes During Testing

The plan must track changes to builds, configs, test data, and environments so results are not attributed to the wrong version.

### Test Baseline

Each execution should record:

- Source commit.
- Build/artifact digest.
- Config/feature flag version.
- Database schema/migration version.
- Platform/runtime version.
- Dependency/vendor version if known.
- Test dataset.
- Environment and region.

If any factor changes, evaluate which tests must re-run. Do not assume old results still apply to a new artifact.

### Changes During Validation

When a defect is found and fixed:

- Record the change/defect reference.
- Determine the affected test scope.
- Select the regression suite.
- Update the schedule and owners.
- Keep both old and new results.
- Re-evaluate the go/no-go date.

### Freeze and Test Windows

For final pre-production validation, a build/config freeze may be needed to preserve consistency. If an emergency fix occurs, record the rationale, approval, and retest scope.

## 18. Example: Order Service Validation Plan Before Production

Suppose Order Service handles order creation, calls a payment provider, writes to a database, and publishes events for inventory/notification workers. The service must meet availability and latency SLOs while supporting rollback, on-call, and data recovery.

### Key Risks

| Risk ID | Risk | Level | Rationale |
|---|---|---|---|
| R-01 | Order created with inconsistent payment state | Critical | Impacts transactions and reconciliation |
| R-02 | Slow payment provider causes retry storm | High | Can create backlog and cascade failure |
| R-03 | Migration incompatible with previous version | Critical | Rollback may fail or lose data |
| R-04 | Alert fails to fire when oldest message age exceeds deadline | High | Delayed detection and user impact |
| R-05 | Restore fails to meet RTO/RPO | Critical | Prolonged outage or data loss |
| R-06 | Primary on-call lacks practiced backup | High | Response depends on an individual |

### Criteria and Tests

| Criterion | Method | Evidence |
|---|---|---|
| Create-order journey completes with consistent data | E2E test with payment sandbox | Test report, DB/business reconciliation |
| Latency meets SLO at expected workload | Load test | Histogram, load report |
| Retries do not amplify provider failures | Dependency fault test | Retry/timeout metrics and traces |
| Migration is rollback-compatible | Migration rehearsal | Schema diff, rollback/roll-forward report |
| Critical queue completes before deadline | Async load/recovery test | Oldest age, completion rate |
| Alert pages the right person and includes runbook | Alert simulation | Paging event and acknowledgement |
| Restore meets RTO/RPO | Restore exercise | Restore report and data validation |
| Backup on-call can take over | Handoff/response exercise | Exercise record and skill sign-off |

### Execution Sequence

1. Finalize scope, artifacts, configs, and risk register.
2. Confirm environment, test data, identities, and dependency sandboxes.
3. Run static/configuration, component, and contract tests.
4. Run business E2E journeys and reconciliation.
5. Run performance, burst, and dependency failure tests.
6. Perform migration/rollback and restore rehearsals.
7. Verify alerts, on-call, runbooks, and handoff.
8. Review defects, residual risks, and evidence.
9. Hold ORR and record the go/no-go decision.
10. If go, deploy canary, monitor SLIs, and expand under approved conditions.

### Decision Example

If E2E transactions pass but the restore exercise fails to meet the approved RTO, the recovery gate still fails. The team must fix the recovery plan or obtain an authorized risk decision before production. Do not use good functional test results to offset a failed critical gate.

## 19. Validation Plan Template

The YAML template below illustrates a structure that can be used to manage a plan:

~~~yaml
validation_plan:
  id: "VAL-ORDER-PROD-001"
  service: "order-service"
  release: "2.8.0"
  environment: "pre-production"
  validation_lead: "reliability-validation-owner"
  decision_date: "2026-12-15"
scope:
  journeys:
    - "create-order-and-authorize-payment"
    - "publish-order-event-and-update-inventory"
  dependencies:
    - "payment-provider-sandbox"
    - "order-database"
    - "message-broker"
risks:
  - id: "R-01"
    description: "Payment state can diverge from order state"
    likelihood: "medium"
    impact: "critical"
    priority: "P0"
criteria:
  - id: "AC-01"
    risk_id: "R-01"
    description: "Order and payment state reconcile for every test transaction"
    method: "end-to-end-and-reconciliation"
    required: true
tests:
  - id: "TC-E2E-01"
    criterion_id: "AC-01"
    owner: "order-service-team"
    environment: "pre-production"
    status: "planned"
    evidence_ref: null
decision:
  gates:
    - "all-critical-criteria-pass"
    - "no-unaccepted-critical-defect"
    - "operational-owner-and-oncall-confirmed"
  authority: "release-go-no-go-board"
  status: "pending"
~~~

Service names, releases, roles, and dates are illustrative. An actual plan must link to real risk/test/evidence records and specify quantitative criteria and approvers.

## 20. Evidence Required in Operational Readiness Review

The ORR must verify whether the plan is risk-based, has clear criteria, was sufficiently executed, and provides evidence for decision-making.

| Evidence | What to Confirm |
|---|---|
| Validation scope | Service, release, environment, journeys, and dependencies |
| Risk assessment | Risk ID, likelihood/impact, controls, and residual risk |
| Acceptance criteria | Pass/fail thresholds, scope, and measurement methods |
| Traceability matrix | Links across requirements/risks/criteria/tests/evidence |
| Test strategy | Functional, E2E, performance, resilience, recovery, security, and operational |
| Environment/data readiness | Parity, test data, accounts, permissions, and dependencies |
| Execution schedule | Owners, priorities, prerequisites, durations, and retests |
| Test reports | Results, build/config versions, and run metadata |
| Defect register | Severity, blockers, owners, due dates, and retest status |
| Operational exercises | Alert, on-call, runbook, rollback, and recovery evidence |
| Risk acceptance | Residual risks, approvers, mitigations, and expiry |
| Go/no-go record | Authority, decision, conditions, and review date |

### ORR Questions

- Does the scope cover critical business journeys and dependencies?
- Does the risk assessment drive validation priority and depth?
- Does every P0/P1 risk have a criterion, test, and evidence?
- Are pass/fail thresholds measurable and aligned with SLOs?
- Are test environments/data representative, or are limitations clearly documented?
- Are blocked/skipped/inconclusive tests handled transparently?
- Do artifact/config versions match the planned release?
- Are critical/high defects fixed, retested, or accepted with proper authority?
- Have alerts, on-call, runbooks, backup/restore, and rollback been validated?
- Do residual risks have owners, mitigations, and expiry dates?
- Have decision-makers reviewed the evidence and do they hold authority to accept exceptions?

If a critical gate lacks evidence, the ORR should remain failed/pending or record an authorized exception decision. Do not infer a pass from the absence of detected failures.

## 21. Pre-Go/No-Go Decision Checklist

Before submitting to ORR:

- [ ] Scope, release, environment, and business journeys are defined.
- [ ] Dependency graph and critical boundaries are up to date.
- [ ] Risk assessment includes likelihood, impact, controls, and residual risk.
- [ ] Critical risks are translated into measurable acceptance criteria.
- [ ] Traceability exists across requirements/risks/criteria/tests/evidence.
- [ ] Test strategy matches each risk category.
- [ ] Test environments, data, permissions, and dependencies are ready.
- [ ] Test schedule has owners, reviewers, prerequisites, and retest buffers.
- [ ] Test executions accurately record build, config, environment, and data versions.
- [ ] Results distinguish Pass/Fail/Blocked/Skipped/Inconclusive.
- [ ] Defects have severity, owner, due date, and retest evidence.
- [ ] SLIs/SLOs, capacity, dependencies, and resilience are validated.
- [ ] Security, audit, backup/restore, and rollback have evidence.
- [ ] Alerts, runbooks, on-call, escalation, and support have been exercised.
- [ ] Residual risks and exceptions have approvers, mitigations, and expiry dates.
- [ ] Evidence is stored, protected, and retrievable by reviewers.
- [ ] Go/no-go authority and decision conditions are defined.
- [ ] A canary/monitoring/rollback plan exists post-Go decision.

## Conclusion

A criteria-based and risk-based validation plan helps teams know precisely what must be proven before production. Risk assessment identifies where to prioritize; acceptance criteria clarify what success looks like; traceability connects requirements to tests and evidence; and execution records make results repeatable and reviewable.

Readiness is confirmed only when critical gates have suitable evidence, defects and residual risks are handled with proper authority, and accountable leaders can explain the go/no-go decision. When validation covers business journeys alongside people, processes, dependencies, and recovery capability, ORR has a solid basis for safe deployment and handoff decisions.

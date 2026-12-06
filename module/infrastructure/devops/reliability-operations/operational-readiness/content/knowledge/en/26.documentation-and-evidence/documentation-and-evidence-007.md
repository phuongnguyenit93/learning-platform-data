# Managing Unmet Items, Residual Risk, and Remediation Plans

Operational Readiness Reviews (ORRs), tests, audits, exercises, and pilot operations frequently uncover unmet conditions: missing runbooks, unverified alerts, misconfigured access permissions, dependencies lacking fallbacks, or on-call teams that have not proven recovery capability. Findings are useful only when recorded with evidence, accurately rated, assigned to accountable owners, and tracked through verified closure.

Managing unmet items and residual risk is an end-to-end process from discovery through action closure or valid risk acceptance. The workflow must preserve links among readiness requirements, actual conditions, evidence, impact, decisions, remediation actions, and retest results. A ticket marked Done does not prove the risk is resolved; a risk entered into a register does not mean the organization has accepted it.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, this record supports deployment and service handover decisions. Service owners, technical owners, and decision authorities need clear visibility into what passes, what fails, what remains unverified, production impact if launched, temporary controls, and conditions required pre- or post-go-live.

## 1. Distinguishing Findings, Gaps, Risks, Issues, and Exceptions

These terms are often used interchangeably yet denote distinct states. Using accurate terminology keeps teams from confusing an observation, an unmet requirement, a potential consequence, and an approved deviation.

| Concept | Meaning | Example |
|---|---|---|
| Observation / finding | Something observed or discovered from review/test/audit | Alert lacks a runbook link |
| Gap / nonconformity | Difference between a requirement/criterion and actual state | Secondary on-call is required, but schedule is unconfigured |
| Issue / defect | Problem that occurred or currently exists needing resolution | Expired production certificate causes API handshake failures |
| Risk | Potential for an event to cause impact in the future or under specific conditions | If primary fails to respond, incidents may go unacknowledged |
| Residual risk | Remaining risk after controls or remediation are applied | Secondary is configured, yet after-hours escalation remains unrehearsed |
| Exception | Approved deviation from a policy/standard through governance | Temporarily using manual recovery instead of mandatory automation |
| Assumption | Condition presumed true without complete evidence | Vendor provides 24x7 support under current contract tier |
| Dependency/blocker | Dependent condition blocking progress or verification | Missing staging access to run restore drill |
| Corrective action | Concrete work to eliminate root cause or reduce gap/risk | Update role and run negative access tests |

One finding can generate multiple gaps or risks. An issue that occurred can be fixed while leaving recurrence risk behind. An exception is a scoped, time-bound governance decision—not a relabeling trick to avoid fixing a gap.

### Example Distinction

- Observation: dashboard does not show queue age.
- Gap: readiness criterion requires queue age monitoring, yet dashboards and alerts lack this signal.
- Risk: backlog can grow undetected by on-call responders.
- Action: add metrics, dashboard, and alert; test with synthetic backlog.
- Residual risk: alert works, yet after-hours delivery remains unverified.
- Exception: if policy permits temporary manual checks, record owner, cadence, expiry, and approver.

## 2. Finding Sources and Management Scope

Unmet items can surface at many stages, not only in the final ORR.

Common sources:

- Architecture, design, and dependency reviews.
- Security/privacy assessments and access reviews.
- Load, performance, capacity, and resilience tests.
- Startup/shutdown/restart and end-to-end validation.
- Backup/restore, failover, and disaster recovery drills.
- Incident tabletops, game days, and post-incident reviews.
- Runbook walkthroughs and independent operator validation.
- Monitoring/alert reviews and SLI/SLO assessments.
- Vendor due diligence and contract/support reviews.
- Change/release rehearsals and rollback tests.
- Production pilots, canaries, and post-deployment monitoring.
- Audits, compliance assessments, and internal control reviews.
- Support/on-call exercises and shift handoffs.
- Incidents, problems, support tickets, and customer feedback.

Every finding must link to its origin and relevant version. For example, test findings need test run ID, service version, environment, and scenario; audit findings need control reference and evidence source.

### Defining Scope

A register may be organized by module, service, release, or program. Regardless of structure, avoid two pitfalls:

- Logging the same finding separately in multiple places without linking or syncing status.
- Locking a cross-service finding inside one team's ticket where affected owners cannot see it.

Use unique IDs and link the root record to dependent actions/incidents/changes. Do not create a brand-new record for the exact same finding merely because it surfaced in another review; log a new occurrence or attach new evidence to the existing finding.

## 3. Lifecycle Process from Discovery to Closure

A standard lifecycle can be modeled as follows:

~~~mermaid
flowchart TD
    A[Discovery from review, test, audit, or incident] --> B[Log finding and preserve evidence]
    B --> C[Verify validity and check duplicates]
    C --> D[Assess gap, impact, and risk]
    D --> E[Classify severity and readiness effect]
    E --> F[Choose treatment and assign owner]
    F --> G[Remediation / mitigation / exception request]
    G --> H[Review and approve when needed]
    H --> I[Execute action and store evidence]
    I --> J[Independent verification / retest]
    J --> K{Acceptance criteria met?}
    K -->|Yes| L[Close action and update residual risk]
    K -->|No| M[Reopen or add follow-up action]
    M --> F
    L --> N[ORR decision and post-go-live tracking]
~~~

Required steps:

1. Record the finding as soon as initial facts are available.
2. Verify the finding is real, in scope, and not duplicated.
3. Link affected readiness requirements/controls.
4. Assess impact, likelihood, severity, and uncertainty.
5. Choose treatment: remediate, mitigate, transfer/share, avoid, or accept per policy.
6. Assign accountable owner, contributors, deadline, and dependencies.
7. Define acceptance criteria and verification method before execution.
8. Execute changes via appropriate change/access/security workflows.
9. Verify results independently where risk warrants.
10. Update residual risk, evidence, status, and decisions.
11. Escalate overdue actions or risk exceeding tolerance.
12. Carry open items into ORR and post-go-live monitoring if permitted.

## 4. Recording Actionable Findings

A good finding describes actual state and the unmet criterion. Avoid vague statements like "monitoring needs improvement", "runbook needs work", or "team needs training."

### Description Structure

Use fields such as:

- **Expected:** required criterion, policy, or outcome.
- **Observed:** actual observed state.
- **Evidence:** source, timestamp, version, and scope.
- **Impact:** consequences if the condition persists.
- **Scope:** affected service, environment, region, tenant, or workflow.
- **Cause/hypothesis:** confirmed root cause or hypothesis to test.
- **Action needed:** required change or decision.

Good example:

"ORR criteria require primary and secondary on-call to receive pages on SEV-1 incidents. During exercise run EX-2026-014 in staging, primary received the alert at 09:02, but secondary was never paged after primary failed to acknowledge within the configured window. Pager event logs show zero delivery attempts to secondary. If primary becomes unreachable in production, incidents may go unacknowledged. Escalation policy must be checked and re-verified with a primary-unavailable test."

Weak example:

"Paging is unreliable, please check."

### Recording Unknowns

Do not turn hypotheses into facts. If it is unclear whether policy, config, or test harness failed, record cause as under investigation and assign a verification action. Never assume "human error" without evidence.

## 5. Preserving and Linking Evidence

Evidence must allow reviewers to reproduce findings and verify results. Evidence need not duplicate raw data; controlled links to sources are often safer and easier to keep current.

### Evidence Metadata

- Evidence ID and artifact type.
- Source: test, log, audit, dashboard, ticket, document, or approval.
- Timestamp and timezone.
- Service, environment, region, and version.
- Collector or generating system.
- Related scenario/control/requirement.
- Scope and limitations.
- Classification and access permissions.
- Link or storage reference.
- Checksum/version if integrity needs assurance.
- Retention and legal hold if applicable.

### Evidence Quality

Strong evidence typically has timestamps, automated sources, versions, and verifiable data. Observer notes are also valuable if they specify exact behaviors, observer, and timestamp. Unsourced remarks written days later carry lower reliability.

Distinguish:

- **Evidence of condition:** proves the gap existed.
- **Evidence of action:** proves a change was implemented.
- **Evidence of effectiveness:** proves the change achieved the outcome and reduced risk.
- **Evidence of approval:** proves an authorized person decided.
- **Evidence of ongoing control:** proves the control continues working after action closure.

A screenshot of updated configuration only proves action was taken; it does not prove alerts reach the right person or secondary gets paged when primary is unavailable.

### Protecting Evidence

- Redact secrets, tokens, private keys, and unnecessary personal data.
- Never alter raw logs; if sanitization is needed, preserve the original per policy and label derivatives clearly.
- Restrict access by classification.
- Do not place raw production payloads into ORR packs.
- Keep links stable and verify reviewer access permissions.
- Comply with retention and incident/legal holds.

## 6. Validating Findings and Avoiding Duplicates

Before rating severity, confirm the finding is accurate and still present.

Check:

- Is the cited criterion on the right version and applicable to the service?
- Does evidence match the right environment, version, and timestamp?
- Were results skewed by test harness or environment bugs?
- Does the finding already have an ID in the register?
- Are there related findings sharing the same root cause?
- Was the gap already fixed without updating status?
- Did an architecture change render the finding inapplicable?

### Duplicate vs. Related Findings

If multiple tests uncover the exact same root cause, maintain one parent finding with multiple occurrences/evidence links. If symptoms match yet root causes differ, keep separate findings and link them. Do not over-merge findings to the point where actions lose clear owners or acceptance criteria.

For example, three services lacking secondary paging may be one systemic gap in the shared notification platform plus three service impact records. Conversely, if each service misconfigured its own escalation policy differently, separate actions are needed per policy.

## 7. Assessing Impact and Severity

Severity reflects consequences if the gap exists under production conditions, not merely inconvenience during a test session.

Assessment dimensions:

- **Availability:** how severely can the service or capability be disrupted?
- **Integrity:** can data be lost, duplicated, misordered, or fail reconciliation?
- **Confidentiality/privacy:** is there exposure risk for data, secrets, or excessive privileges?
- **Safety/security:** could it lead to unsafe actions or compromise?
- **Recovery:** could RTO/RPO be exceeded or recovery become impossible?
- **Scope:** one instance, tenant, region, or the entire service?
- **Duration:** how long does impact last before detection/recovery?
- **Detectability:** does monitoring catch it promptly?
- **Workaround:** is there a verified alternative path?
- **Dependency/concentration:** does the gap affect many services or one component?
- **Uncertainty:** is evidence sufficient to trust the assessment?

### Reference Severity Levels

| Level | Meaning | Example |
|---|---|---|
| Critical | Can cause severe data loss, compromise, widespread outage, or unrecoverable failure | Unable to restore critical data; exposed production credentials unrevoked |
| High | Can break a key capability, prolong incidents, or breach recovery targets | No paging fallback; critical rollback unverified |
| Medium | Causes delays, bounded scope, or requires controlled workarounds | Dashboard misses one dimension, yet verified alternative query exists |
| Low | Minor impact; does not meaningfully affect critical capabilities | Inconsistent document labels while operating steps remain clear |

Specific levels must follow organizational risk taxonomy. Do not substitute this table for official policy.

### Never Downgrade Severity to Hit Go-Live

Severity rests on impact and likelihood, not remaining time or release schedule pressure. Running short on time to fix is a reason for escalation or authorized risk decisions—not a reason to relabel Critical as Medium.

## 8. Assessing Likelihood, Exposure, and Uncertainty

Likelihood does not always have statistical metrics. It can be assessed qualitatively using incident history, change frequency, complexity, trigger conditions, and control reliability.

A reference model:

| Level | Interpretation |
|---|---|
| Rare | Exceptional conditions; multiple verified control layers exist |
| Unlikely | Possible, yet uncommon under observed conditions |
| Possible | Conditions can arise during normal operations |
| Likely | Recurring signs or easily triggered |
| Frequent | Occurred multiple times or actively happening |

Document the basis for ratings: incident history, test frequency, change rate, exposure window, or subject-matter expert confirmation.

### Uncertainty Is a Separate Dimension

When evidence is lacking, never default likelihood to low. For example, never testing restore does not mean restore failure is rare; it means recovery capability is unverified. For critical capabilities, high uncertainty can itself be a readiness issue.

Record separately:

- Confidence level in evidence.
- Unverified assumptions.
- Non-representative environment aspects.
- Untested failure branches.
- Unconfirmed dependencies.
- Missing data or telemetry.

## 9. Risk Ranking and Prioritization

An impact × likelihood matrix can assist prioritization, but scores must never replace judgment or policy.

Example qualitative matrix:

| Impact \ Likelihood | Rare | Unlikely | Possible | Likely | Frequent |
|---|---|---|---|---|---|
| Critical | High | High | Critical | Critical | Critical |
| High | Medium | High | High | Critical | Critical |
| Medium | Low | Medium | High | High | Critical |
| Low | Low | Low | Medium | Medium | High |

This is an example only. Organizations must define scoring rules, risk appetite, and escalation thresholds. A confidentiality gap may demand different handling than availability despite a similar aggregate score.

### Readiness Prioritization

High priority typically goes to:

1. Safety, security/privacy, or data-loss risks.
2. Unproven critical capabilities: paging, incident ownership, rollback, backup/restore, recovery.
3. Gaps with large blast radius or multi-service impact.
4. Gaps without safe workarounds.
5. Gaps with rapidly growing exposure windows or imminent deadlines.
6. Gaps depending on vendors/approvals with long lead times.
7. Usability and documentation polish not immediately impacting safety/critical capabilities.

Do not schedule solely by severity if an action takes weeks for entitlement procurement or architectural changes. Factor lead times and dependencies early.

## 10. Choosing a Risk Treatment Strategy

Every risk requires an explicit strategy. Approaches can be combined.

- **Avoid:** alter design or eliminate the risk-producing activity.
- **Mitigate/reduce:** lower likelihood or impact via controls, automation, redundancy, training, or runbooks.
- **Transfer/share:** shift part of execution or loss via contracts/insurance/managed services; the organization retains accountability for its service.
- **Accept:** accept remaining risk under authority, scope, and duration limits.
- **Defer:** intentionally postpone action; explicitly state this does not treat the risk and requires owner/approval.

Examples:

- No payment provider fallback: design queued/degraded mode or alternate provider.
- Restore procedure risks overwriting data: avoid by changing workflow to restore into an isolated target before promotion.
- Vendor lacks 24x7 support: mitigate impact via internal runbook, alternate route, and escalation plan; or upgrade support tier.
- Dashboard lacks metric: add instrumentation and alerts.
- Insufficient on-call staffing: cross-train, expand coverage, or limit rollout.

### Treat the Root Cause

Do not use training to fix tooling bugs; do not grant admin permissions to fix poor role design; do not write extra docs when technical capability is missing. Actions must address root causes with verifiable criteria.

## 11. Designing Verifiable Corrective Actions

A strong action describes the change, scope, expected outcome, and proof method.

Structure:

- Specific verb: create, update, configure, test, revoke, reconcile, rehearse.
- Object: service, role, dashboard, runbook, dependency, or workflow.
- Scope: environment, region, tenant, consumer, or role.
- Outcome: what state must be reached.
- Acceptance criteria: measurable/observable conditions.
- Evidence: logs, test reports, audits, approvals, or records.
- Verification: who verifies and how.

Example:

- Vague: "Improve restore readiness."
- Specific: "Database owner runs a restore drill from the latest backup into an isolated environment, verifies actual RPO, checks row counts and business reconciliation, measures restore time against RTO, and obtains independent reviewer confirmation."

### One Action, One Accountable Owner

Multiple contributors may assist, yet one owner must hold ultimate accountability. The owner must be able to mobilize needed people and permissions. If the action depends on another team, record the dependency owner and milestone; never leave accountability floating in an unowned ticket.

## 12. Setting Deadlines and Milestones

Deadlines must reflect severity, exposure window, lead times, go-live dates, and verification capacity.

A plan may include:

- **Due date:** target completion date.
- **Milestones:** intermediate checkpoints such as design approval, procurement, implementation, staging validation, and retest.
- **Go-live gate:** conditions required before production.
- **Expiry/review date:** date to revisit if risk is accepted.
- **Escalation date:** milestone to escalate if progress stalls.

### Binding Deadlines to Release Milestones

If an action is required pre-go-live, mark it clearly as a gate. Never set a post-go-live due date and let ORR assume the condition is already satisfied. If post-go-live completion is allowed, an explicit risk decision and guardrails are required.

### Overdue Actions and Deadline Extensions

When an action slips:

1. Record the reason and readiness impact.
2. Assess risk over the extended duration.
3. Define temporary workarounds/guardrails.
4. Reallocate resources or adjust scope if justified.
5. Escalate per severity and governance.
6. Extend deadlines only with appropriate owner/approver sign-off.
7. Update ORR and dependent teams.

Never repeatedly extend deadlines without reviewing risk acceptance.

## 13. Managing Dependencies and Blockers

An action may stall because it requires changes from platform, security, procurement, vendors, or dependency-owning teams.

Record:

- What is blocking the action.
- Team/owner able to clear the blocker.
- Request date and response needed-by date.
- Impact if the blocker persists.
- Alternative options.
- Decisions needed from service owner or steering authority.
- Escalation milestones.

Distinguish genuine blockers from deprioritization. If another team has not responded, log wait time and escalate; do not use `Blocked` status to mask lack of an owner.

### Dependency Chains

For multi-step actions, show precedence relationships. Example:

- Procurement confirms support tier.
- Vendor issues entitlement.
- Platform configures integration.
- On-call tests opening a support case.
- ORR reviewer confirms evidence.

If the first step slips, update downstream milestones and readiness impact.

## 14. Managing Residual Risk After Remediation

After an action completes, risk may drop without necessarily reaching zero.

Examples:
- Secondary on-call exists, yet coverage still relies on a single timezone.
- Backups exist, yet restore has not been tested at maximum data size.
- Dashboards exist, yet some external dependencies emit no telemetry.
- Credentials rotated, yet one legacy consumer remains to be retired.
- Vendor support exists, yet response targets do not guarantee resolution times.

### Updating Residual Risk

Document:

- Original risk and original severity.
- Implemented controls/actions.
- Evidence proving controls work.
- Post-control likelihood/impact.
- Remaining uncertainty.
- Workarounds and limits.
- Owner and review date.
- Risk approver if acceptance is needed.
- Re-evaluation triggers.

Never delete risk register records after actions close. Retain before/after history to justify why risk was lowered or remains open.

### Inherent vs. Residual Risk

- **Inherent risk:** risk before accounting for controls.
- **Residual risk:** risk remaining after existing controls.
- **Target risk:** expected level after completing planned actions.

Never record target risk as if already achieved. Update residual risk only once controls are deployed with evidence of effectiveness.

## 15. Risk Acceptance Process

Risk acceptance is a conscious decision by an authorized person that remaining risk is acceptable within a specific scope and timeframe. Action implementers or finding reporters do not automatically hold acceptance authority.

### Required Acceptance Record

- Risk ID and clear description.
- Applicable service, environment, feature, tenant, or region.
- Inherent and residual risk.
- Consequences and plausible scenarios.
- Evidence and uncertainty.
- Reason full remediation is not completed yet.
- Existing controls and workarounds.
- Triggers/stop conditions.
- Acceptance duration and review date.
- Owner accountable for monitoring.
- Approver per risk authority.
- Attached conditions and required notifications.

### Authority

Organizations must define who may accept risk by severity and risk category. For instance, a service owner may accept a low operational risk within budget; security/privacy/legal or executive risk owners may be required for data, regulatory obligations, or broad-blast-radius risks.

Do not allow people with a direct interest in shipping to self-approve every risk. Maintain separation of duties proportional to severity.

### Time-Bound Acceptance

Risk acceptance needs an expiration date or review trigger. Before that date, the owner must:
- Complete remediation.
- Renew acceptance via fresh approval with updated evidence.
- Narrow scope/features.
- Halt rollout or disable the capability.
- Switch to an alternative approach.

Never use open-ended acceptance to normalize a gap permanently.

## 16. Distinguishing Risk Acceptance, Exceptions, and Waivers

Organizations may use varied terminology, yet decisions should be clearly defined:

- **Risk acceptance:** accepting remaining potential consequences.
- **Policy exception:** permitting deviation from a policy/standard within a defined scope.
- **Waiver:** formally waiving a specific requirement, typically conditional and time-bound.
- **Temporary workaround:** interim measure to keep operations running.
- **Compensating control:** alternative control reducing risk when standard control cannot apply.

An exception may require an accompanying risk acceptance. A workaround is not automatically a compensating control; prove it lowers impact/likelihood. A waiver cannot override legal or contractual obligations if the approver lacks authority.

### Exception Record

Record the excepted requirement, reason, scope, duration, compensating controls, owner, approver, expiry, and path back to compliance. Upon expiry, exceptions must be closed, renewed with review, or converted into mandatory remediation.

## 17. Go/No-Go Decisions and Deployment Conditions

ORR uses gap/risk lists to make governance-backed recommendations and decisions—not merely counting open findings.

### Possible Outcomes

- **Go:** critical capabilities pass; residual risk is within tolerance with owners.
- **Conditional go:** deployment permitted with bounded limits, guardrails, rollout scope, and deadlines.
- **No-go:** gaps/risks exceed tolerance or critical capabilities are unproven.
- **Defer/hold:** missing evidence or unverified decisive dependencies; supplement before deciding.

Status names and authority must align with organizational policy.

### Defining Go-Live Conditions

Examples:

- No unaddressed or unauthorized Critical risks.
- High gaps affecting critical capabilities are closed or have policy-permitted decisions.
- Backup/restore, rollback, paging, and incident ownership verified as required.
- Exceptions include scope, expiry, approver, and guardrails.
- Monitoring/alerts/runbooks have owners and routes.
- Post-go-live actions have deadlines, owners, and checkpoints.
- Rollout scope can be narrowed or halted if guardrails breach.

### Conditional Go Must Be Specific

Never write "conditional go-live, monitor closely." Specify:

- Permitted release/tenant/region scope.
- Disabled or throttled features.
- SLIs/thresholds to monitor.
- On-call responders and who holds halt authority.
- Evaluation duration or transaction/traffic volume.
- Rollback/stop triggers.
- Open actions and deadlines.
- Approvers and review date.

## 18. Escalation and Governing Overdue Actions

The action register needs a review cadence. Critical/High items should not wait for the next ORR session to gain attention.

Escalate when:

- No owner is assigned or ownership is declined.
- Critical/High actions lack a plan.
- Deadlines are at risk or overdue.
- Dependencies/vendors miss needed milestones.
- Evidence cannot be collected.
- Residual risk exceeds tolerance.
- Workarounds stop working.
- Scope/impact grows after changes.
- A new incident proves the risk materialized.
- Approvers fail to respond before a decision gate.

### Reference Review Cadence

- Critical: continuous tracking until containment and decision.
- High: frequent review tied to remediation and go-live gates.
- Medium: review on program cadence.
- Low: backlog and improvement cycle.

Actual cadence must fit policy, release timeline, and exposure. Escalations must state the decision needed—not merely resend reminder emails.

## 19. Managing Statuses and Change History

Statuses must reflect exact lifecycle position.

A reference status set:

| Status | Meaning |
|---|---|
| New | Newly logged, not yet triaged |
| Validating | Verifying finding and evidence |
| Open | Confirmed, no complete action plan yet |
| Planned | Has owner, plan, and deadline |
| In progress | Execution underway |
| Blocked | Blocked by a specific dependency |
| Ready for verification | Action finished, awaiting verification |
| Verified | Acceptance criteria met, evidence approved |
| Accepted risk | Valid risk acceptance decision recorded |
| Reopened | Verification failed or gap recurred |
| Closed | Record concluded per process; history retained |

Do not mark `Closed` merely because implementation tasks finished. If an action is verified while residual risk persists, the finding may close while linking to an open risk record. If risk is accepted, status must clearly show approval and expiry.

### Audit Trail

Log who changed:
- Severity and risk rating.
- Owner/deadline.
- Scope and acceptance criteria.
- Evidence links.
- Status.
- Risk acceptances/exceptions.
- ORR recommendations/decisions.

Retain before/after values, timestamps, and reasons. Never delete finding history just to make reports look clean.

## 20. Sample Finding and Risk Record

Use YAML or equivalent fields in a ticketing/risk tool.

~~~yaml
finding:
  id: ORR-2026-014
  title: "Secondary paging was not triggered when primary failed to acknowledge"
  source:
    type: incident-exercise
    reference: "EX-2026-014"
    environment: staging
    tested_at: "2026-11-28T09:02:00+07:00"
  requirement:
    reference: "ONCALL-ESCALATION-01"
    expected: "Secondary receives page when primary fails to acknowledge on time"
  observed: "No delivery event for secondary"
  evidence:
    - "evidence://pager-test/EX-2026-014"
  category:
    - tooling
    - process
  severity: high
  status: planned
  impact: "Incidents may go unacknowledged after hours"
  owner: platform-oncall-owner
  due_date: "2026-12-10"
  acceptance_criteria:
    - "Secondary gets paged when primary does not acknowledge"
    - "Delivery event is logged and traceable"
    - "Test repeated under primary-unavailable condition"
  verification_owner: sre-reviewer
  linked_risk: RISK-ONCALL-004

risk:
  id: RISK-ONCALL-004
  statement: "If primary is unreachable and secondary is not paged, critical incident response may be delayed"
  inherent:
    impact: critical
    likelihood: possible
  controls:
    - "Manual escalation via incident manager"
  residual:
    impact: critical
    likelihood: possible
    confidence: low
  treatment: mitigate
  owner: service-operations-owner
  review_date: "2026-12-08"
  acceptance:
    status: not-accepted
~~~

This example illustrates structure only. References must point to real systems; never place secrets, personal data, or token-bearing links into records.

## 21. Example: Restore Drill Fails RTO

A service storing order data has approved recovery targets. During a restore drill, operations restores the database backup, yet total time exceeds RTO. The team also has not proven reconciliation against events emitted after the backup point.

### Finding and Risk

- Expected: restore completes within RTO, data meets RPO, and business state is reconciled.
- Observed: restore exceeded RTO; no report identifies missing transactions or events requiring replay.
- Evidence: restore job timeline, database logs, backup metadata, and reconciliation tests.
- Gap: restore capability and data reconciliation fail criteria.
- Risk: during a disaster, the service may suffer prolonged downtime and inconsistent data.

### Root Cause Analysis

Investigation shows:
- Backups sit on a storage tier with slow retrieval times.
- Runbook omitted target database provisioning time.
- Restore operator had to wait for temporary permissions.
- Reconciliation script lacked an automated acceptance report.
- No secondary operator had executed it independently.

Do not record only "restore is slow." Separate causes across storage, capacity, access, runbooks, and skills.

### Remediation Plan

1. Storage owner evaluates backup tier and retrieval latency.
2. Database owner prepares target capacity and automation.
3. IAM owner builds a JIT workflow meeting response time needs.
4. Service owner updates runbook and checkpoints.
5. Data owner defines reconciliation invariants and reporting.
6. Operations lead cross-trains a secondary operator.
7. Re-run restore drill and measure actual RTO/RPO.
8. Independent reviewer verifies data and evidence.

### Readiness Decision

Until retest passes, restore capability is unverified. If backup/restore is a critical control, ORR must hold go-live or restrict scope per risk policy. Do not mark pass just because backup jobs succeeded.

## 22. Example: Temporary Risk Acceptance for Missing Secondary Dashboard Metric

A dashboard lacks detailed metrics for a minor feature. Primary monitoring still catches failures at service-level SLIs, and runbooks include a verified alternative query.

Risk assessment shows:
- Impact is confined to a secondary feature.
- A workaround exists to check status.
- No data integrity or security impact.
- Investigation time may exceed internal targets yet stays within approved tolerance.

The organization may consider conditional go if policy permits. The acceptance record needs:
- Applicable feature and environment.
- Alternative query and check cadence.
- On-call owner monitoring it.
- Deadline to add the metric.
- Stop-rollout trigger if service-level SLIs degrade or the alternative query fails.
- Approver and expiry date.
- Retest after dashboard updates.

If the alternative query was never tested or nobody on call runs it, it is not a verified compensating control. Risk must be reassessed.

## 23. Status Reporting for ORR and Management

Reports must show decision-makers actual risk, not just ticket counts.

### Dashboard/Report Content

- Total findings by severity and status.
- New findings in period and reopened findings.
- Unresolved Critical/High items.
- Unaccepted risks or expiring acceptances.
- Overdue actions and blockers.
- Actions ready for verification and retest pass rates.
- Findings by service, capability, owner, and source.
- Recurring root causes.
- Unverified items and evidence limitations.
- ORR decisions and go-live conditions.
- Residual risk by risk owner.
- Post-go-live actions and checkpoints.

### Metrics to Track

- Time to triage: time from discovery to validation and classification.
- Time to assign: time until an owner takes accountability.
- Time to remediate: time from open to action completion.
- Verification pass rate: percentage of actions passing retest.
- Reopen rate: percentage of findings reopened.
- Overdue rate: percentage of overdue actions by severity.
- Risk acceptance age: time risks stay in accepted state.
- Evidence completeness: percentage of records with source, owner, criteria, and verification.
- Recurrence rate: gaps with the same root cause reappearing.
- Exception expiry compliance: percentage of exceptions reviewed/closed on time.

Do not game closed-finding counts by downgrading severity or closing before verification. Metrics must drive system improvement, not incentivize hiding findings.

## 24. Post-Go-Live Effectiveness Verification

Some actions may be permitted post-go-live under authorized decisions. Track these tightly because production conditions can differ from staging.

Establish:

- Monitoring owner and backup.
- Monitoring/alert guardrails.
- Rollout scope and traffic/tenant caps.
- Review checkpoints and deadlines.
- Triggers to roll back, disable features, or halt rollout.
- How to collect evidence in production.
- Escalation and communication channels.
- Closure conditions for residual risk.

### Reassessment Triggers

Reopen risks/findings when:
- SLIs/SLOs breach thresholds or error budget burn spikes.
- Actual incidents disprove assumptions.
- Dependencies/vendors change.
- Service architecture, data flows, or traffic profiles change.
- Workarounds stop working.
- Owners/coverage change.
- Acceptances expire.
- Controls are disabled or alerts stop delivering.

Go-live is not the end of risk management. Controls must be maintained and re-evaluated as conditions shift.

## 25. Roles and Governance

Clear accountability prevents findings from getting stuck between teams.

| Role | Responsibility |
|---|---|
| Finding reporter | Records initial discovery and evidence |
| Triage owner | Verifies, classifies, deduplicates, and links requirements |
| Service owner | Accountable for readiness and remediation prioritization |
| Technical/action owner | Executes changes and provides evidence |
| Risk owner | Tracks risk and proposes treatments |
| Risk approver | Accepts residual risks/exceptions within authority |
| Verification owner | Checks acceptance criteria and retests |
| Security/privacy/legal | Reviews domain-specific risks and obligations |
| ORR chair/reviewer | Evaluates evidence and records recommendations/decisions per authority |
| Program/release manager | Tracks gates, dependencies, and release schedules |

One person may hold multiple roles depending on scale, yet for high risks separate implementers from verifiers or approvers. Decision authorities must be defined in governance before emergencies arise.

### Governance Cadence

- Review Critical findings/risks as needed until containment.
- Review High items on short cycles tied to release gates.
- Review Medium/Low items per backlog governance.
- Review all residual risks at ORR.
- Review exceptions before expiration.
- Review post-go-live actions at defined checkpoints.

## 26. Common Mistakes

- **Vague finding descriptions:** missing expected, observed, evidence, or impact.
- **Equating findings with risks:** failing to describe consequences if the gap remains.
- **Treating Done tickets as closed:** lacking verification and effectiveness evidence.
- **Downgrading severity near go-live:** distorts the risk picture.
- **Using aggregate scores alone:** masks unmet critical capabilities.
- **Omitting uncertainty:** untested gets mistaken for low risk.
- **Assigning an entire team as owner:** nobody is accountable.
- **Setting deadlines without dependencies:** unrealistic plans that slip.
- **Using training for every gap:** ignores tooling, permission, or process defects.
- **Open-ended risk acceptance:** temporary exceptions become permanent.
- **Implementers self-approving risk:** lacks separation of duties.
- **Discarding original evidence:** hard to re-verify conclusions.
- **Deleting findings after action closure:** loses history and hides recurrence.
- **Skipping regression retests:** fixing one issue can break another capability.
- **Conditional go without guardrails:** lacks clear triggers to halt rollout.
- **Not reviewing post-go-live:** risks shift while registers stay stale.

## 27. Evidence Required in Operational Readiness Review

ORR must inspect findings, actions, and remaining risks together.

| Evidence Group | Content | Review Question |
|---|---|---|
| Finding register | ID, source, expected/observed, evidence, and scope | Are unmet items clearly described and traceable? |
| Risk register | Inherent/residual risk, likelihood, impact, and uncertainty | Are consequences understood if gaps remain unaddressed? |
| Severity rationale | Risk taxonomy, impact assessment, and rating justification | Are ratings grounded in evidence and policy? |
| Action plan | Treatment, owner, contributors, deadlines, and dependencies | Are there accountable owners and feasible plans? |
| Acceptance criteria | Outcomes, test methods, and required evidence | Is it clear exactly when an action counts as complete? |
| Verification | Retest reports, reviewers, and effectiveness evidence | Were changes independently verified? |
| Residual risk | Controls, remaining uncertainty, owner, and review date | Does remaining risk sit within tolerance? |
| Exceptions/waivers | Scope, reason, approver, compensating controls, and expiry | Are deviations properly authorized and time-bound? |
| Escalation | Overdue items, blocked actions, and decision logs | Are major issues escalated promptly? |
| Go-live decision | Go/no-go/conditional go and conditions | Does the decision reflect gaps and evidence limits? |
| Post-go-live follow-up | Owners, due dates, monitoring, and checkpoints | Are post-deploy actions tracked to closure? |

Evidence can include finding/risk registers, test reports, audit evidence, action tickets, change records, approvals, retest reports, exception records, and ORR decision logs. Keep access properly controlled; exclude secrets or unnecessary sensitive data from reports.

### Pre-Go-Live Review Questions

- Do findings have clear expected, observed, evidence, impact, and scope?
- Have findings been verified and checked for duplicates?
- Are risks described in terms of specific consequences and scenarios?
- Do severity/likelihood ratings have evidence and reflect uncertainty?
- Which critical capabilities remain unverified?
- Does each action have one accountable owner, deadline, dependencies, and acceptance criteria?
- Do completed actions have evidence of effectiveness and retests?
- Do residual risks have owners, controls, review dates, and triggers?
- Do risk acceptances/exceptions have proper authority, scope, and expiry?
- Are Critical/High gaps resolved or decided per policy before the gate?
- Does conditional go define scope, guardrails, stop triggers, and decision-makers?
- Do post-go-live actions have checkpoints and escalation mechanisms?
- Are history and evidence retained to audit decisions later?

## 28. Checklist for Managing Unmet Items and Residual Risk

1. Are findings logged with clear expected/observed/evidence/impact/scope?
2. Are observations, gaps, issues, risks, residual risks, exceptions, assumptions, and blockers distinguished?
3. Are source, timestamp, service version, environment, and scenario recorded?
4. Is evidence trustworthy, protected, and accessible to reviewers?
5. Are findings verified, linked to requirements, and checked for duplicates?
6. Do risks include impact, likelihood, exposure, workarounds, and uncertainty?
7. Are severities grounded in risk taxonomy without distortion from release pressure?
8. Do treatment strategies match root causes: avoid, mitigate, transfer/share, or accept?
9. Does each action have one owner, contributors, deadline, milestones, and dependencies?
10. Are acceptance criteria and verification methods defined before implementing actions?
11. Are actions executed through appropriate change/access/security processes?
12. Do retests verify both effectiveness and regressions?
13. Is residual risk re-evaluated after controls with a review date?
14. Do risk acceptances carry scope, approver, expiry, guardrails, and triggers?
15. Do exceptions/waivers cite policies and verified compensating controls?
16. Do overdue actions or blockers have escalation and decision logs?
17. Does go/no-go/conditional go reflect Critical/High gaps and unverified items?
18. Does conditional go specify rollout scope, monitoring, stop conditions, and owners?
19. Do post-go-live actions have checkpoints, deadlines, and risk-reopening triggers?
20. Do records retain history, evidence, and decisions for future audits?

Managing unmet items, residual risk, and remediation plans turns an ORR from a list of remarks into an accountable operational decision. When every finding carries evidence and criteria, risks are evaluated alongside impact and uncertainty, actions have owners and deadlines, results are retested, and exceptions are authorized and time-bound, the organization can make deployment decisions based on actual state while keeping post-go-live residual risk under control.

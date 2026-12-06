# Distinguishing Mandatory Release Blockers from Follow-Up Improvements

In an Operational Readiness Review (ORR), a checklist with many incomplete items does not automatically mean a release must be postponed. Conversely, a nearly all-green checklist does not prove a service is safe if a critical vulnerability remains, data recovery is unavailable, or no one is accountable when production fails. Teams must clearly distinguish mandatory conditions that must be met before release from improvements that can be tracked in a post-go-live backlog.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, release decisions must be based on operational risk and evidence: ownership, SLI/SLOs, system capacity, alerting, runbooks, security, backup/restore, continuity, and incident response. This lesson explains how to define release gates, assess impact and controllability, identify blockers/no-go conditions, classify post-release improvements, handle conditional go and risk acceptance, assign decision authority, and track post-go-live commitments. The goal is to protect essential conditions for safe operations while avoiding turning every improvement item into a reason to delay release.

## 1. Why Distinguish Blockers from Improvements?

Each finding in an ORR requires a decision proportional to its risk level. If every gap is treated as a blocker, teams create an oversized release-gate backlog that delays value without a corresponding reduction in risk. If every gap is treated as post-release work, teams may push to production with uncontrolled data loss, security incidents, prolonged outages, or no responders.

The two categories serve different purposes:

- **Release blocker:** an unmet condition that pushes residual risk above acceptable thresholds or violates a mandatory requirement. The release must stop until the condition is remediated or a valid policy-compliant exception decision is made.
- **Post-release improvement:** a valuable enhancement whose short-term deferral does not push the service beyond risk tolerance, violate mandatory obligations, or compromise safe operations. The work still requires an owner, priority, and deadline.

Classification is not based on whether a task is easy or hard, how many hours it takes, or who requested it. It is based on the impact of releasing with the condition unmet, detection/mitigation capability, compliance obligations, and risk acceptance authority.

### 1.1. Three Decision Questions

For each finding, ask:

1. If released now, what could happen to users, data, security, business obligations, and recoverability?
2. Are existing controls sufficient to prevent, detect, and bound impact within approved thresholds?
3. Who has authority to accept the remaining risk, within what scope, and for what duration?

If these cannot be answered with evidence, do not classify a finding as an improvement merely to preserve a release date.

### 1.2. Distinguishing Task, Finding, Risk, and Decision

| Concept | Meaning | Example |
|---|---|---|
| Task | Work that needs to be executed. | Add a dashboard for a secondary metric. |
| Finding | Gap between the current state and a criterion. | Dashboard lacks breakdown by an important dimension. |
| Risk | Consequence and likelihood if the gap persists. | Errors affecting only one tenant group could be missed. |
| Mitigation/control | Measure reducing likelihood or impact. | Aggregate alerts, per-tenant-class synthetic tests, and manual check procedure. |
| Decision | Authorized conclusion on release or risk acceptance. | Do not block release; create an action with owner and due date. |

An incomplete task is not necessarily a major risk. A risk may exist even with no open task if existing controls are insufficient. A finding is closed only with remediation evidence or an authorized exception decision.

## 2. Defining Mandatory Release Gates

A release gate is a condition that must be verified before executing a designated release step. Gates should be established from service criticality, business impact, architecture, policy, and risk appetite before release day arrives.

### 2.1. Sources for Defining Gates

- Legal, contractual, privacy, and compliance obligations.
- Security baselines, threat models, and access policies.
- Business critical journeys and business impact analysis.
- SLI/SLOs, availability targets, latency, and error budget policies.
- RTO/RPO and data integrity requirements.
- Capacity, scaling, and dependency constraints.
- Incident response, on-call coverage, and escalation policies.
- Change/release, rollback, recovery, and deployment policies.
- Vendor support lifecycles and continuity requirements.
- Past incidents/postmortems and the risk register.

Do not apply a generic checklist without considering service type. A service handling payments, sensitive data, or identity may require different gates than a less critical internal reporting service.

### 2.2. Characteristics of a Good Gate

A gate needs:

- An ID and specific condition description.
- Scope covering service, release, environment, and component.
- The rationale/risk the gate protects against.
- A verification method and expected result.
- Explicit evidence to collect.
- An owner, reviewer, and decision authority.
- Failure outcomes: stop, remediate, restrict, or escalate.
- Re-evaluation triggers when changes occur.

### 2.3. Common Gate Examples

| Domain | Potentially Mandatory Gate | Rationale |
|---|---|---|
| Ownership | Service owner, technical owner, and on-call/escalation path exist for critical services. | During an incident, someone must be accountable and able to act. |
| Security | No vulnerabilities/findings exceeding policy thresholds; access and secrets are controlled. | Prevents introducing unacceptable exposure into production. |
| Data | Migration/restore/data integrity verified; no uncontrolled risk of lost or duplicate transactions. | Protects data and business correctness. |
| Recovery | Recovery plan meets RTO/RPO or approved continuity controls. | Bounds downtime and data loss during incidents. |
| Observability | Critical failure detection signals exist and alerts route to the right on-call responder. | Prevents incidents from dragging out due to lack of detection. |
| Incident response | Handling procedures and capable responders are available. | Enables coordination and impact reduction when production fails. |
| Capacity | Load/capacity evidence meets expected traffic profile and approved headroom. | Prevents overload immediately after go-live. |
| Change/recovery | Verified rollout strategy and recovery/forward-fix path. | Reduces blast radius if a release fails. |
| Dependency | Critical dependencies are supported and have suitable fallbacks/continuity. | Avoids uncontrolled external reliance. |

These are illustrative examples. Specific gates must follow the service's policy and risk profile; not all services share identical thresholds.

## 3. Evaluating Risk Rather Than Counting Incomplete Items

The count of findings does not directly reflect severity. A single blocker can outweigh dozens of minor improvements. The ORR must evaluate impact, likelihood, exposure, detectability, duration, and control effectiveness.

### 3.1. Evaluation Dimensions

| Dimension | Question |
|---|---|
| Impact | If it occurs, how severe is the effect on users, data, revenue, safety, or compliance? |
| Likelihood | How often could the event happen based on evidence and threat/failure models? |
| Exposure | Is the component public-facing, privileged, internet-reachable, or processing sensitive data? |
| Blast radius | How many services, tenants, regions, transactions, or user journeys are affected? |
| Detectability | Can it be detected early via telemetry/alerts, or only after user reports? |
| Recoverability | Can it recover within RTO/RPO with needed data/evidence? |
| Control effectiveness | Have mitigations been tested and proven, or are they merely planned? |
| Duration | How long does the risk persist, and is there an external deadline? |
| Reversibility | Can it be stopped, rolled back, failed over, or safely compensated? |
| Uncertainty | Is data missing to the extent that risk cannot be reliably estimated? |

### 3.2. Inherent Risk and Residual Risk

- **Inherent risk:** risk level prior to existing controls.
- **Control:** measures that prevent, detect, limit, or recover.
- **Residual risk:** remaining risk after evaluating control effectiveness.

Do not lower a risk rating simply because a control is described in documentation. Evidence is needed that the control exists, applies to the right scope, and operates under relevant conditions.

### 3.3. Qualitative Matrix

Organizations may use an approved likelihood/impact matrix. The example below illustrates discussion framing and does not replace internal risk matrices.

| Impact / Likelihood | Low | Medium | High |
|---|---|---|---|
| Low | Low | Low | Medium |
| Medium | Low | Medium | High |
| High | Medium | High | Very High |

Very high risks typically require pre-release remediation or higher-authority decisions. However, certain mandatory conditions—such as legal mandates, prohibited policies, or critical data integrity—cannot be waived merely because a matrix score is low.

### 3.4. When Evidence Is Missing

Lack of data does not mean low likelihood. If a restore test has not run, recoverability is unknown. If an alert has not been tested, it is unknown whether on-call receives pages. Document uncertainty clearly and identify the minimum testing required before concluding.

### 3.5. Do Not Use Aggregate Scores to Mask Hard Gates

Do not add strong scores in capacity, documentation, and UX to compensate for a security blocker or data integrity failure. Hard gates are standalone conditions; if even one hard gate fails, the release decision must follow the no-go/hold policy regardless of high overall readiness scores.

## 4. When Is a Finding a Release Blocker?

A finding should be classified as a blocker when releasing in the current state creates risk exceeding tolerance, violates a mandatory condition, or lacks a reliable way to control impact.

### 4.1. Common Blocker Categories

**Security and privacy**

- Vulnerabilities/exposures exceed policy thresholds or are actively exploited.
- Secrets, credentials, or keys are exposed/unrotated after a related event.
- Authorization/tenant isolation fails to protect sensitive data or actions.
- Mandatory audit/security controls are disabled or lack evidence.
- Data handling violates non-waivable legal/contractual obligations.

**Data integrity and transaction correctness**

- Migration may lose, corrupt, or duplicate critical data.
- Transaction/side-effect states cannot be determined and lack reconciliation.
- No backup/recovery point meets mandatory requirements.
- Data restore or rollback has failed with no safe alternative.

**Operability and response**

- No owner or on-call coverage for a critical service.
- Critical journey failures cannot be detected within acceptable time.
- No viable incident handling or escalation path.
- No runbook for high-risk operations and operators are untrained.
- No feasible recovery path when a release renders the service unavailable.

**Capacity and dependency**

- Testing shows the system misses capacity/latency objectives at expected traffic.
- A critical dependency is EOL/EOS or sunsets before the service can migrate, with no verified workaround.
- Failover targets lack capacity or risk split-brain/data divergence.
- Queues/storage can fill faster than processing capacity without admission control.

**Change/release control**

- Artifacts/configs are unidentified or the running version cannot be determined.
- Migrations lack checkpoints/recovery plans when changes are irreversible.
- Production changes bypass approvals or violate change freezes/policies.
- Stop/rollback/forward-fix paths are unclear for changes with large blast radius.

### 4.2. Indicators for Keeping Blocker Status

- Potential impact is severe and controls are untested.
- Blast radius or owner cannot be determined.
- Integrity or recoverability cannot be demonstrated.
- Legal, contractual, or policy conditions prohibit release.
- Mitigation relies on manual operations lacking capacity or auditability.
- Risk can cascade across multiple services/tenants without a stop mechanism.
- Evidence is conflicting, out-of-scope, or stale on critical items.

### 4.3. Blockers Are Not Always Code Bugs

Missing on-call coverage, no vendor escalation, certificates expiring during the maintenance window, uncontrolled admin permissions, or missing restore evidence can all be blockers. ORR evaluates total operational readiness, not just build quality.

## 5. When Can an Item Be Tracked as a Post-Release Improvement?

An item can transition to a post-go-live improvement when it does not violate a mandatory condition and residual risk sits within defined tolerance.

### 5.1. Common Characteristics

- Does not violate legal, contractual, or mandatory policy requirements.
- Does not affect data integrity, security boundaries, or critical user journeys.
- Existing controls are sufficient to detect/mitigate the issue.
- Potential impact is bounded and has a handling plan.
- Does not compromise committed SLO/RTO/RPO.
- Has an owner, priority, deadline, and completion verification method.
- Can be executed post-release without creating greater risk.

### 5.2. Improvement Examples

- Adding deep-dive analytical dashboards for secondary metrics while critical alerts and SLIs are fully monitored.
- Automating an operational report currently generated manually with controls and an owner.
- Enhancing architecture documentation or dependency diagrams without affecting current operations.
- Optimizing costs or queries without impacting capacity headroom and current SLOs.
- Adding tests for low-risk edge cases when core behavior has adequate coverage.
- Improving self-service workflows while current processes remain safe and audited.
- Standardizing report formatting or metadata that does not alter operational decisions.

Examples qualify as improvements only when evidence confirms related critical conditions are met. A "secondary" dashboard can become a blocker if it is the sole signal detecting a critical failure mode.

### 5.3. Improvements Still Require Management

Do not use the improvement label to forget work. Every item needs:

- Finding/action ID and description of desired outcome.
- Accountable owner/team.
- Priority and due date.
- Risk if overdue.
- Dependencies and milestones.
- Evidence or acceptance criteria for closure.
- Review/escalation triggers if conditions change.

## 6. Blocker vs. Improvement Triage Matrix

The matrix below supports triage; internal policy and authority matrices remain the final decision source.

| Question | Likely Blocker/No-Go | Likely Improvement |
|---|---|---|
| Does it violate a mandatory obligation? | Yes. | No. |
| Could it cause data loss, compromise, or transaction corruption? | Yes, without sufficiently reliable controls. | Negligible or has tested controls. |
| Could a critical journey fail? | Yes, with no acceptable fallback. | No; affects only secondary functions. |
| Can it be detected and responded to in acceptable time? | Lacks required alerts/on-call/runbooks. | Existing controls cover it; improvement adds convenience. |
| Can recovery occur within RTO/RPO? | No viable plan or evidence. | Meets targets; only efficiency needs improvement. |
| Are owner and decision clear? | No accountable owner for a critical risk. | Has an owner; action is scheduled. |
| Can blast radius be bounded? | No stop/containment mechanism. | Bounded with a handling plan. |
| Must it be completed before release? | Yes, per policy/risk. | No; controlled deferral is feasible. |

If answers remain unclear, keep the finding in an assessment-needed state. Do not classify as an improvement based merely on hope that "it probably won't happen."

## 7. Distinguishing No-Go, Conditional Go, and Go

ORR must produce a clear decision. Status names may vary across organizations, but their meanings and authorities must be predefined.

### 7.1. No-Go / Hold

Applies when:

- An unmet hard gate exists.
- Residual risk exceeds risk tolerance or is insufficiently assessed.
- Critical evidence is missing, out-of-scope, or unreliable.
- Non-waivable policy violations exist.
- Safety/recovery/response conditions are unproven.

The decision must record blockers, evidence, remediation, owner, deadline, and conditions to re-review. No-go is not simply "not ready"; it must state exactly what must change to reach a new decision.

### 7.2. Conditional Go

Applies only if policy allows and all accompanying conditions are controlled. Usually appropriate when:

- No hard blockers remain.
- Residual risk has been assessed and sits within acceptance authority.
- Remaining items do not remove critical controls.
- Guardrails, monitoring, owner, deadline, and stop conditions exist.
- Rollout/canary or user scope can be bounded.
- Criteria exist to automatically stop or rollback/forward-recover if conditions worsen.

Conditional go is not a way to rename a blocker. If a hard gate cannot be waived, conditional go is invalid.

### 7.3. Go

Applies when:

- All hard gates pass or have valid policy-compliant exceptions.
- Residual risk is within risk tolerance and accepted by proper authority.
- Evidence is sufficient and valid for the scope/release.
- Ownership, monitoring, on-call, runbooks, and recovery are ready.
- Rollout conditions and stop/rollback criteria are defined.
- Remaining improvements have assigned owners and deadlines.

### 7.4. Defer / Re-Review

Deferral may be needed if evidence is insufficient to assess, key owners/approvers are unavailable, or tests are incomplete. Defer differs from no-go in governance status but does not permit release while a decision remains unmade.

## 8. Risk Acceptance and Authority Limits

Risk acceptance is a deliberate decision to accept residual risk within a defined scope and timeframe. It is not a way to bypass remediation or legitimize every violation.

### 8.1. Minimum Contents

A risk acceptance record needs:

- Risk ID and related finding/criterion.
- Description of current state and reason not yet remediated.
- Affected service, release, environment, and user/data scope.
- Inherent risk and residual risk.
- Evidence and assumptions used in the assessment.
- Impact, likelihood, exposure, and uncertainty.
- Verified compensating controls.
- Proposer, risk owner, and approver.
- Validity term, expiry, and review date.
- Conditions for revoking acceptance or stopping the service.
- Remediation plan, owner, and milestones.

### 8.2. Who Has Acceptance Authority?

Authority depends on policy, risk type, and impact level. A service owner may accept certain operational risks within their delegated scope; security, privacy, legal, data owners, or executive risk authorities may require separate approval. The person executing remediation does not automatically hold authority to accept residual risk.

### 8.3. Non-Waivable Items via Routine Risk Acceptance

Do not use risk acceptance to bypass:

- Non-waivable legal obligations or contractual clauses.
- Explicitly prohibited policies or regulatory mandatory controls.
- Risks affecting user safety or rights beyond organizational authority.
- Missing valid approval authority.
- Fabricated, out-of-scope, or intentionally concealed status evidence.

If unsure whether policy allows a waiver, consult the appropriate governance owner before making a release decision.

### 8.4. Expiry and Automatic Review

Acceptance must have an expiration date or end condition. When expiry arrives, the risk returns to a decision-needed state; never auto-renew. Alerts may be configured prior to expiry and escalations triggered when remediation milestones slip.

## 9. Controlling Conditional Go in Production

Conditional go must translate into concrete operational controls, not just meeting minutes.

### 9.1. Limiting Scope

- Canary by traffic percentage or selected tenant cohort.
- Restrict regions, features, or user cohorts.
- Disable non-essential functions.
- Set quotas/rate limits and capacity ceilings.
- Do not expand rollout until criteria are verified.

### 9.2. Heightened Monitoring

Specify metrics, dashboards, alert thresholds, on-call responders, and heightened monitoring duration. Monitoring must tie directly to the accepted risk. For example, if the risk is queue backlog, monitor oldest age, growth rate, DLQ, and catch-up capacity; an overall availability dashboard is insufficient.

### 9.3. Stop Conditions

Document triggers to halt rollout or move to a safe state, such as:

- SLI exceeding recovery thresholds.
- Data invariant or reconciliation mismatches.
- Security alerts at defined severity levels.
- Queue age/storage approaching limits.
- Capacity headroom dropping below guardrails.
- Alerts failing to route or on-call failing to acknowledge within policy timeframes.

Stop conditions must specify who has stop authority and next actions. Do not rely on one person being present to spot every condition when automated protection is possible.

### 9.4. Exit Conditions

Conditional go concludes when actions finish and evidence is reviewed, or is revoked when risk rises. Specify who confirms completion, what tests are required, and how decision records are updated.

## 10. Classification Examples by Domain

### 10.1. Observability

**Scenario A:** Critical journeys have SLIs, alerts are tested and routed to on-call. An additional diagnostic dashboard breakdown by a low-importance dimension is incomplete.

Likely improvement: critical detection and response controls exist; the extra dashboard has an owner and deadline.

**Scenario B:** The service lacks an alert for payment authorization errors; the team only finds out when customers report it.

Likely blocker: a critical failure mode lacks timely detection, unless an equivalent proven control exists.

### 10.2. Backup and Restore

**Scenario A:** Restore exercises meet RTO/RPO and integrity; automated report generation is still being improved.

Likely improvement if the current procedure still provides complete evidence and has an owner.

**Scenario B:** Backup jobs are green, but restore has never been tested, leaving data recoverability unknown.

Likely blocker for services with mandatory recovery requirements. Backup success does not prove restore readiness.

### 10.3. Security

**Scenario A:** A low-risk scanner finding has a disposition, does not affect production exposure, and has an action plan.

Can be tracked post-release if security policy allows and an authorized owner accepts it.

**Scenario B:** Production credentials are exposed in logs and have not been rotated/revoked.

Typically a blocker until containment, rotation, and verification are completed under incident/security policy.

### 10.4. Capacity

**Scenario A:** Load testing meets traffic targets and headroom; a cost-breakdown dashboard is missing.

Likely improvement if it does not affect cost guardrails or operations.

**Scenario B:** Load testing shows database connection pools exhausting before expected traffic with no admission control.

Likely blocker because the service will likely suffer an outage once real traffic ramps up.

### 10.5. Documentation

**Scenario A:** Architecture diagrams have some labels not yet in the new format; owners and operational runbooks remain accurate.

Likely improvement.

**Scenario B:** The rollback runbook uses commands for an older version and could cause data loss if run against the current release.

Likely blocker for the release or related operation until the procedure is fixed and verified.

### 10.6. Ownership and Support

**Scenario A:** A backup owner has not yet been added to documentation, but primary rotation, escalation queue, and coverage are confirmed per policy.

Likely improvement if it does not create single-person dependency beyond tolerance.

**Scenario B:** No team owns the production service and there is no on-call rotation.

Usually a blocker because no response mechanism exists when the service fails.

## 11. Managing Post-Release Actions

An improvement accepted after go-live must become a trackable commitment. Otherwise, teams lose track of deferred risks.

### 11.1. Action Record

Record:

- Action ID and originating finding/criterion.
- Outcome description, not just a task name.
- Owner and backup/team.
- Priority, due date, and milestones.
- Dependencies and required resources.
- Risk if overdue.
- Acceptance criteria and required closure evidence.
- Status and most recent review.
- Escalation/expiry trigger.

### 11.2. Tracking Overdue Items

When an action is overdue:

1. Verify status and root cause.
2. Assess whether residual risk has changed.
3. Verify compensating controls remain effective.
4. Escalate based on criticality and policy.
5. Extend only when an authorized approver agrees and a new expiry is recorded.
6. Consider restricting features/traffic or reopening the decision if risk rises.

Do not silently shift due dates just to make dashboards look clean.

### 11.3. Reopening Decisions

Decisions must be revisited upon related incidents, SLI/SLO degradation, new threats, vendor notices, architectural changes, owner incapacitation, or ineffective mitigations. Risk acceptance can be revoked before expiry if initial assumptions no longer hold.

## 12. Release Decision Workflow

### Step 1: Lock Scope

Record service, release, environment, region, tenant, and decision timestamp. Specify which changes are out of scope.

### Step 2: Review Hard Gates

Check mandatory policy conditions: security, data, ownership, monitoring, incident response, recovery, capacity, and dependencies. Do not let aggregate scores mask failed gates.

### Step 3: Review Evidence and Uncertainty

Map criteria to in-scope, valid evidence. Document missing/stale/ambiguous evidence and required follow-up tests.

### Step 4: Assess Residual Risk

Evaluate impact, likelihood, exposure, blast radius, detectability, recoverability, and control effectiveness. Distinguish inherent from residual risk.

### Step 5: Classify Findings

Assign blocker, high-risk condition, accepted exception, or post-release improvement per policy. Each finding needs an owner, action, and deadline.

### Step 6: Verify Authority

Confirm the decision maker has authority and mandatory approvals are obtained. Do not assume risk acceptance authority.

### Step 7: Issue Go / No-Go / Conditional Go / Defer

Record the decision, conditions, scope, stop triggers, monitoring, and rollback/recovery path.

### Step 8: Track Post-Decision

Monitor actions, exception expiries, heightened monitoring, and re-review triggers. Update the decision record when changes occur.

## 13. Example Decision Record

```yaml
release_decision:
  id: ORR-DEC-2026-014
  service: checkout-service
  release: "2026.12.1"
  environment: production
  scope:
    regions: [region-a]
    rollout: canary
  decision: conditional_go
  decided_at: "2026-12-01T13:00:00Z"
  decision_owner: production-readiness-authority
  hard_gates:
    security: pass
    data_integrity: pass
    recovery: pass
    oncall_and_alerting: pass
    capacity: pass
  findings:
    - id: IMP-OBS-021
      classification: post_release_improvement
      description: add a secondary dashboard breakdown
      owner: observability-team
      due_date: "2026-12-15"
      risk_if_overdue: low
  conditions:
    - id: COND-001
      description: maintain canary scope until SLI checks pass
      owner: release-manager
      stop_if:
        - critical_sli_breach
        - data_integrity_alert
  monitoring:
    heightened_until: "2026-12-01T18:00:00Z"
    dashboard_ref: dashboards/checkout-release
  approvals:
    service_owner: approved
    security_owner: approved
  review_required_on:
    - critical_incident
    - stop_condition_triggered
```

This is a structural example, not an actual decision. Values, approvals, thresholds, and timestamps must come from the specific release record. Do not use a YAML template to automatically turn a failed hard gate into conditional go.

## 14. Example Risk Acceptance and Post-Release Action

### 14.1. Risk Acceptance Record

```yaml
risk_acceptance:
  id: RISK-ACC-008
  finding_id: FIND-OBS-017
  service: reporting-service
  release: "2026.12"
  description: secondary diagnostic dashboard is not yet available
  inherent_risk: medium
  residual_risk: low
  evidence_refs:
    - EV-OBS-101
    - EV-OBS-102
  compensating_controls:
    - critical_sli_alerts_enabled
    - oncall_runbook_verified
    - synthetic_journey_active
  owner: service-owner
  approver: operational-risk-authority
  accepted_at: "2026-12-01T13:00:00Z"
  expires_at: "2026-12-15T00:00:00Z"
  remediation:
    action_id: IMP-OBS-021
    due_date: "2026-12-12"
  status: active
```

Risk acceptance requires real authority. The `residual_risk: low` field must be populated only after evaluating evidence; it is not a default value.

### 14.2. Post-Release Improvement Record

```yaml
improvement:
  id: IMP-OBS-021
  source: ORR-DEC-2026-014
  service: checkout-service
  outcome: improve diagnostic visibility for regional latency
  owner: observability-team
  priority: medium
  due_date: "2026-12-15"
  acceptance_criteria:
    - dashboard_has_region_breakdown
    - query_is_versioned
    - service_owner_reviewed
  risk_if_overdue: low
  review_date: "2026-12-08"
  status: planned
```

Improvement records should link to the original decision and criterion so that when risk changes, the team knows what must be re-evaluated.

## 15. Required Evidence for Decisions

| Decision Content | Evidence to Review |
|---|---|
| Hard gate passed | Criterion register, test results, security/data/operational reviews. |
| Finding is blocker | Impact analysis, policy requirement, failure evidence, and control gap. |
| Finding is improvement | Evidence showing current critical controls are sufficient and residual risk is low within tolerance. |
| Risk acceptance | Risk assessment, compensating control tests, authority, and expiry. |
| Conditional go | Scope limit, canary plan, monitoring, stop conditions, and owner. |
| Go/no-go | Decision record, approver, open blockers, and condition summary. |
| Post-release closure | Action evidence, reviewer sign-off, and updated risk state. |

Evidence must record source, timestamp/timezone, release/environment scope, owner, and reviewer. An "approved" email is insufficient if the sender's authority and the specific accepted risk content cannot be verified.

## 16. Common Mistakes

**Deciding by finding count.** Many small improvements cannot offset one hard blocker. Review by criticality and risk.

**Downgrading severity to preserve release schedules.** Schedules do not reduce impact. Use policy and evidence to classify.

**Treating every gap as a blocker.** Creates unnecessary gates and slows improvement. Assess residual risk and existing controls.

**Treating everything left as an improvement.** Risks overlooking security/data/recovery gaps. Check hard gates first.

**Using aggregate scores to offset failed gates.** Good scores cannot compensate for mandatory requirements. Hard gates require separate decisions.

**Accepting risk without proper authority.** The decision is invalid. Verify the authority matrix and approver.

**Risk acceptance without expiry.** Residual risk persists indefinitely. Set expiry, review date, and revocation triggers.

**Conditional go without stop conditions.** Nobody knows when to stop rollout. Attach metrics, thresholds, owner, and actions.

**Assigning improvements without an owner.** Post-release tasks are forgotten. Create action records and track overdue items.

**Using plans instead of evidence.** Does not prove controls work. Mark pending and require testing.

**Not reopening decisions when risk changes.** Mitigations may become invalid after incidents or architectural changes. Define re-review triggers.

## 17. Acceptance Criteria for Risk-Based Release Decisions

| ID | Acceptance Criterion | Evidence |
|---|---|---|
| RDEC-GATE-01 | Hard gates are defined from policy, criticality, and risk. | Release gate register. |
| RDEC-CRIT-02 | Each gate has criterion, scope, verification, and owner. | Criteria/evidence matrix. |
| RDEC-EVD-03 | Critical evidence is in-scope, fresh, and trustworthy. | Test/config/operational records. |
| RDEC-RISK-04 | Inherent and residual risk are assessed. | Risk assessment and control evidence. |
| RDEC-BLOCK-05 | Blockers/no-go items are identified and have remediation. | Finding register and no-go decision. |
| RDEC-IMPR-06 | Improvements have owner, priority, due date, and acceptance criteria. | Post-release action register. |
| RDEC-AUTH-07 | Risk acceptance is approved by proper authority. | Approval/decision record. |
| RDEC-EXP-08 | Exceptions have expiry, review, and revocation triggers. | Risk acceptance register. |
| RDEC-COND-09 | Conditional go has scope limits, monitoring, and stop conditions. | Canary/conditional release plan. |
| RDEC-REC-10 | Recovery/rollback/forward-fix path suits the change. | Recovery rehearsal/change plan. |
| RDEC-DEC-11 | Go/no-go/defer decision is clearly recorded and traceable. | ORR decision log. |
| RDEC-FUP-12 | Post-release actions are tracked and re-reviewed when risk changes. | Action dashboard/review record. |

Do not mark as met merely because documentation exists. Reviewers must verify content, scope, and evidence validity; approvers must hold authority appropriate for the risk type.

## 18. Pre-Release Decision Sign-Off Checklist

- [ ] Release scope, service, version, environment, and timing are defined.
- [ ] Mandatory hard gates are established from policy, business impact, and risk profile.
- [ ] Each gate has specific criteria and verification methods.
- [ ] Critical evidence is in-scope, valid, and from verified sources.
- [ ] Security, privacy, data integrity, and recovery blockers have been checked.
- [ ] Ownership, on-call, alerts, runbooks, and escalation paths are ready.
- [ ] Capacity and dependencies meet traffic/service objectives.
- [ ] Inherent risk, controls, and residual risk are assessed.
- [ ] Aggregate scores or finding counts are not used to mask hard gate failures.
- [ ] Blockers have remediation, owner, deadline, and re-review conditions.
- [ ] Improvements have owner, priority, due date, and acceptance criteria.
- [ ] Risk acceptances have an authorized approver, scope, and expiry.
- [ ] Conditional go has rollout limits, monitoring, stop, and exit conditions.
- [ ] Recovery/rollback/forward-fix paths are verified for relevant changes.
- [ ] Decision is go, no-go, conditional go, or defer and is documented.
- [ ] Stakeholders and on-call receive post-decision conditions/limits.
- [ ] Post-release actions and exceptions are entered into tracking systems.
- [ ] Re-review triggers are defined for incidents, changes, or increased risk.

A sound release decision does not require every improvement to be finished, but it must prove all hard gates pass or are governed by valid exceptions. Remaining improvements must have owners, deadlines, and verification methods; all accepted risks must have authority, scope, and expiry. By clearly distinguishing blockers from improvements, ORR protects essential production operating conditions while allowing teams to continue controlled improvements after go-live.

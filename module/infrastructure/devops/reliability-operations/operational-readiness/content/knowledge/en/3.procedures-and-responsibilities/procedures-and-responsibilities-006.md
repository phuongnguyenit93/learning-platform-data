# Distinguishing Self-Assessment, Peer Review, and Independent Approval

When preparing to promote a service into production, the team must know who checked readiness, who validated the results, and who holds authority to accept residual risk. Three common activities are **self-assessment**, **peer review**, and **independent approval**. They serve distinct goals and carry different levels of independence, so they should not be collapsed into a single "reviewed" checkbox.

Self-assessment helps the service-owning team verify its own work prior to handover. Peer review brings in another team or colleague to catch blind spots and verify evidence. Independent approval is the formal decision by an authorized individual or body, sufficiently independent from execution to evaluate risk and authorize deployment per policy.

In an Operational Readiness Review (ORR), these three layers can be applied sequentially, with mandatory rigor proportional to the service's criticality, impact, and risk. A small, reversible, low-impact change may follow a lightweight workflow; a critical service or high-risk change typically demands deep evaluation and clearly authorized approval.

## 1. Why Multiple Review Layers Matter

A service can have architecture docs, dashboards, runbooks, and test results yet still be unready to operate. For example, development may know how to start the service without ever testing data restore; operations may have an on-call schedule without production access; or alerts may be configured without verifying routing to on-call responders.

Each layer reduces a different category of risk:

- **Self-assessment** checks completeness of work and evidence from the perspective of the directly responsible team.
- **Peer review** uncovers flawed assumptions, blind spots, and risks that the implementing team may overlook due to familiarity with the system.
- **Independent approval** ensures deployment and risk-acceptance decisions are made by someone with proper authority, appropriate perspective, and no self-approval of their own work.

All three activities rely on criteria and evidence. Headcount in a meeting or signatures cannot replace actual verification. A meeting attended by many teams that skips inspecting data, logging findings, and assigning accountable owners can still miss critical risks.

## 2. Self-Assessment

Self-assessment is where the team owning or building a service checks its own compliance with readiness criteria before requesting review from others. Performers may be the service owner, technical lead, embedded SRE, development team, or whoever prepares the ORR package.

### Goals and Scope

Self-assessment helps the team:

- Cross-check the service against checklists, SLI/SLO criteria, security requirements, and deployment procedures.
- Verify that docs, configs, test results, and handover info are complete and still valid.
- Spot gaps before entering peer review or requesting approval.
- Assign owners and due dates for each finding.
- Form an initial readiness assessment and identify residual risks.

Scope typically covers service ownership, dependencies, system capacity, monitoring, alerting, runbooks, on-call, incident response, backup/restore, security, support, and deployment plans. The team must check both what documentation states and evidence proving procedures and tools actually work.

### How to Conduct It

1. Identify the version, environment, business flows, and scope of change being evaluated.
2. Select a checklist tailored to service type and criticality; record which criteria apply or do not apply.
3. Collect original evidence such as CI/CD outputs, load tests, dashboards, on-call schedules, alert tests, restore results, and runbooks.
4. Verify evidence still matches the target version, configuration, and deployment environment.
5. Test critical scenarios: do alerts reach the right person, do on-call responders have sufficient permissions, and can rollback or restore be executed?
6. Mark each criterion met, unmet, unverified, or not applicable; provide rationale and evidence links.
7. Assign owners and due dates to gaps; summarize risks to bring to peer review.

Do not mark "met" just because a document exists. For instance, having a runbook does not prove on-call responders can follow it; having an alert rule does not prove alerts route to the right channel; having backups does not prove restore succeeds.

### Strengths and Limitations

Self-assessment is fast, close to implementation reality, and helps the team catch omissions proactively. The team also understands context well and can retrieve detailed evidence.

Its biggest limitation is confirmation bias. Someone who wrote a config may be accustomed to it and miss an error; a runbook author may rely on tacit steps unknown to other on-call engineers; a team may downplay risks under schedule pressure. Self-assessment is therefore an essential preparation step, but high-risk decisions require perspective outside the implementing team.

## 3. Peer Review / Cross-Team Review

Peer review is where one or more qualified individuals—typically from another team or peer group—examine the design, evidence, and self-assessment results. Reviewers did not directly produce the work being inspected, or at minimum do not hold sole responsibility for the outcome.

Peer review can be conducted by SRE, Platform, Security, Operations, Data, dependency owners, or another experienced service owner. Composition should be driven by the risks requiring scrutiny rather than inviting large crowds for formality.

### Goals and Scope

Peer reviewers examine whether:

- Assumptions about architecture, dependencies, failure domains, and data flows are sound.
- SLI/SLOs are measurable, backed by data sources, and reflect user experience.
- Alerts are actionable, routed properly, have escalation, and avoid excessive noise.
- Runbooks include sufficient steps, access permissions, halt conditions, and recovery verification.
- Load test, failover, restore, or drill results represent the production environment and risks.
- Timeouts, retries, idempotency, circuit breakers, quotas, and fallbacks could create side effects or amplify incidents.
- Residual risks, exceptions, and mitigations are presented honestly.

Peer review can focus deeply on one domain. For instance, Security inspects permissions and data flows; SRE inspects SLI/SLOs, alerts, and incident response; Platform reviews quotas, shared resources, and failure domains; Operations checks on-call staffing and runbook usability.

### How to Conduct It

1. Confirm the scope, criteria, and evidence supplied by the service team.
2. Independently verify key risk areas by opening evidence sources rather than reading only self-assessment summaries.
3. Ask scenario-based questions and re-verify critical steps where possible.
4. Classify findings by impact severity, likelihood, and detectability/recoverability.
5. Clearly log findings, evidence, impact, recommended fixes, and who needs to respond.
6. Verify findings were resolved or escalated as risks requiring an authorized decision.

Reviewers need relevant competence and adequate time to inspect. Someone unfamiliar with the system can spot blind spots, yet lacking domain depth can yield inaccurate comments. The service team must provide context and explanations while reviewers retain the right to form evidence-based judgments.

### Degree of Independence and Limitations

Peer review creates distance from the implementing team, though it is not necessarily full independent evaluation. Two teams might report to the same manager, share release KPIs, or depend on one another in ways that discourage raising objections. A reviewer may also have helped design the system earlier.

Therefore, disclose roles and potential conflicts of interest. For high-risk changes, choose reviewers without direct delivery accountability for the outcome, empower them to raise findings, and establish an escalation path for disagreements. Peer review produces expert judgment; it does not automatically confer authority to accept risk or approve deployment.

## 4. Independent Approval

Independent approval is the formal decision by an authorized individual or body after reviewing the readiness package, evaluation outcomes, and residual risks. The approver must hold appropriate authority and remain sufficiently independent from the work to deny deployment, request more evidence, or accept risk within their delegated scope.

The approver may be a change authority, production operations owner, risk owner, platform owner, or change board per organizational policy. For services under strict control regimes, the organization may require assurance, audit, or an independent control body. "Independent" does not always mean external to the organization; what matters is authority, objectivity, and not self-approving one's own work.

### What Must the Approver Decide?

The approver does not need to re-run every technical test. They must confirm that:

- Service scope and criticality are defined.
- Mandatory criteria have credible evidence and suitable review results.
- Blockers are resolved; remaining exceptions have rationale, mitigations, owners, and expiration dates.
- Residual risk sits within approved risk appetite and delegated authority.
- Operations staffing, access permissions, on-call coverage, escalation, and handover responsibilities are confirmed.
- Rollout plan, post-deployment monitoring, halt criteria, and rollback exist.
- The decision, approver, evidence, and attached conditions are traceable.

The approver may issue one of the following decisions:

- **Approved / Go:** mandatory conditions met, risks within acceptable limits, cleared to deploy within the stated scope.
- **Approved with conditions / Conditional go:** permitted only when conditions, boundaries, mitigations, owners, due dates, and halt criteria are explicitly recorded; approver holds authority to accept residual risks.
- **Rejected / No-go:** insufficient evidence, unacceptable blockers remain, or necessary response and recovery capabilities are missing.
- **Deferred / More evidence required:** more info or testing needed before deciding.

Approval does not erase the accountability of the service owner or operations team. The approver is accountable for the decision within their authority; owners remain accountable for information accuracy, remediation, and operating the service.

### Conditions for Genuine Independence

- The approver is not the sole creator or self-evaluator of the work being approved.
- Criteria, authorities, and risk-acceptance thresholds are defined in advance.
- They can request more evidence, delay, or reject deployment without being forced to sign off on schedule.
- Conflicts of interest are declared, with alternates designated when needed.
- Decisions and rationale are recorded for future auditability.
- Risk acceptance applies only to the recorded scope, timeframe, and conditions.

If the approver is simultaneously the direct implementer or sole owner, compensating controls per policy are required—such as confirmation by another change authority or review by a second authorized party. Never call a self-sign-off independent approval.

## 5. Comparing the Three Activities

| Aspect | Self-Assessment | Peer Review | Independent Approval |
|---|---|---|---|
| Who performs it | Service-owning / implementing team | Peers or another team with domain expertise | Authorized decision-making individual or body |
| Objective | Check completeness and catch initial gaps | Uncover blind spots, challenge assumptions, and verify evidence | Decide whether to authorize deployment and accept risk |
| Distance from work | Low | Medium, depending on team relationships | Higher in decision accountability and conflict-of-interest separation |
| Output | Self-assessment checklist, gaps, and remediation plan | Findings, domain commentary, and recommendations | Go / Conditional go / No-go / Deferred decision |
| Risk-acceptance authority | Usually none, unless explicitly delegated | Not automatically granted | Yes, within delegated authority |
| Primary risk | Confirmation bias, overlooking blind spots | Lacking domain depth, familiarity, or conflicts of interest | Missing evidence, ambiguous authority, or schedule pressure |
| When appropriate | Any change with a suitable checklist | Changes with cross-team impact or notable risk | Critical go-lives, risk exceptions, or policy requirements |

The key distinction is **review produces judgment; approval produces an authoritative decision**. A reviewer may conclude the technical package looks sound while lacking authority to accept business risk. Conversely, an authorized approver should not approve without the necessary evidence and specialist reviews.

## 6. Role Assignment and Separation of Duties

A clear process defines who prepares, who verifies, who decides, and who executes deployment. One person may hold multiple roles in low-risk workflows if policy permits, while conflicting responsibilities must be separated when impact is high.

| Role | Primary Responsibilities | Should Not Default To |
|---|---|---|
| Service owner | Accountable for service profile, dependency owners, SLI/SLOs, readiness, and remediation | Not implicitly an independent approver |
| Development team | Provide design, tests, artifacts, rollout/rollback, and technical explanations | Does not self-declare all operational risks accepted |
| Operations/SRE team | Inspect observability, on-call, runbooks, incident handling, and recovery | Does not accept handover with unclear duties or access |
| Peer reviewer | Provide domain assessment, log findings, and verify fixes | Does not unilaterally alter risk ratings or issue Go without authority |
| Risk owner | Assess and accept risks within their span of responsibility | Does not shift remediation accountability onto reviewers |
| Change authority / approver | Issue formal decisions per policy and authority | Does not approve solely on verbal assurances |
| Release/deployment operator | Execute deployment per approved decision and plan | Does not expand approved scope unilaterally |

Example separation for a critical service: development prepares evidence and completes self-assessment; SRE/Operations and Security peer review relevant domains; the service owner confirms accountability and remediation plans; an independent change authority decides Go/No-go; and the release operator deploys strictly within the approved scope.

## 7. Combining the Three Layers in ORR

A practical workflow can proceed through the following steps:

```mermaid
flowchart TD
    A[Service owner defines scope and criteria] --> B[Implementing team performs self-assessment]
    B --> C{Evidence and criteria sufficient?}
    C -->|No| D[Remediate gaps]
    D --> B
    C -->|Yes| E[Peer review across risk domains]
    E --> F{Findings resolved?}
    F -->|No| D
    F -->|Yes or converted to logged risks| G[Submit package to approver]
    G --> H{Authoritative decision}
    H -->|Go| I[Deploy within approved scope]
    H -->|Conditional go| J[Verify conditions and boundaries]
    J --> I
    H -->|No-go / Deferred| D
    I --> K[Monitor, verify, and hand over]
```

### Step 1: Set Criteria Based on Risk

The service owner identifies service type, criticality, data, dependencies, user impact, and change scope. From this, select mandatory criteria, required reviewer domains, and approval level. Criteria must be locked before examining results to prevent lowering bars to justify a decision.

### Step 2: Self-Assess and Close Gaps

The team prepares checklists, evidence, and a risk list. Every finding needs severity, description, impact, owner, due date, and status. Obvious defects should be fixed before entering review; unresolvable issues must be disclosed transparently.

### Step 3: Focused Peer Review

Select reviewers matching expertise and risk: SRE for SLOs/alerts/incidents, Platform for capacity and shared resources, Security for access and data, Operations for handover and runbooks. Reviewers inspect source evidence, ask scenario questions, and record findings.

### Step 4: Address Findings and Compile the Decision Package

The service team responds to each finding: fixed with new evidence; not applicable with justification; or still open with proposed mitigations. Reviewers verify fixes within their scope. Residual risks route to authorized risk owners and approvers.

### Step 5: Independent Approval

The approver inspects scope, criteria, findings, blockers, residual risks, operational permissions, rollout plan, and halt criteria. The decision must specify version, environment, validity window, deployment bounds, attached conditions, and accountable owners.

### Step 6: Deploy, Verify, and Hand Over

The release operator deploys strictly within approved bounds. The team monitors smoke tests, SLI/SLOs, alerts, and rollback triggers. Post-deployment, the service owner confirms handover, updates records, and transitions open actions into tracked follow-up with owners and due dates.

## 8. Evidence and Records to Retain

To keep outcomes auditable, retain a consistent record set:

- Review scope: service name, version, environment, date, and related change.
- Readiness criteria and checklist version used.
- Self-assessment results and links to original evidence.
- Reviewer roster, domain expertise, review scope, and any conflicts of interest.
- Findings, severity, responses, remediation evidence, and closure status.
- Residual risks, mitigations, risk owners, due dates, and expiration conditions.
- Approval decision, authorized approver, rationale, and deployment conditions.
- Rollout, rollback, post-deployment monitoring plans, and handover confirmation.

Evidence needs source and timestamp. A dashboard screenshot lacking time range, environment, or metric definition can mislead. Restore results from another environment do not automatically prove production recoverability. Documenting evidence limitations helps decision makers judge confidence accurately.

### Sample Finding Record

| Field | Example Content |
|---|---|
| ID | ORR-DEP-014 |
| Criterion | Alert for database connection errors routes to on-call rotation |
| Finding | Alert exists, yet no evidence confirms routing to the on-call group |
| Impact | Incidents may not be acknowledged promptly |
| Severity | High, per organization's illustrative risk taxonomy |
| Action | Test alert end-to-end, confirm recipient and escalation |
| Owner / Due | Operations owner / agreed date |
| Closure evidence | Alert test output, routing log, and on-call shift confirmation |

This example only illustrates record structure; actual severities and due dates must follow organizational criteria.

## 9. Risk Acceptance and Conditional Approval

Not every finding can or needs to be fixed immediately, yet every residual risk must be identified and routed to the right authority. Accepting a risk is not changing an unmet item's status to met.

A risk-acceptance record should contain:

- Description of the risk, cause, and plausible scenario.
- Affected services, functions, data, and users.
- Likelihood, impact severity, and rating basis.
- Existing mitigations and supplemental actions.
- Authorized risk owner, acceptance date, and expiration time.
- Halt criteria, rollback triggers, or re-review requirements.

Conditional go is appropriate only when policy allows and the approver holds authority to accept the specific risk. Blockers involving severe security issues, data loss, lack of an accountable owner, or inability to detect and respond to incidents may require mandatory deployment blocks under internal policy. Do not use conditional approval to bypass legal, contractual, or mandatory control obligations.

## 10. Matching Review Rigor to Risk

Not every change needs the same process. Use the reference model below and adapt it to organizational policy:

| Risk Level | Examples | Reference Review Approach |
|---|---|---|
| Low | Minor content or config tweak, easily reversible, no impact on critical flows | Self-assessment via concise checklist; peer review under standard change workflow |
| Medium | Adding a dependency, quota tweak, compatible schema change, or controlled traffic expansion | Full self-assessment of affected parts; cross-team peer review by relevant groups; approval per change authority |
| High | New service, architecture change, critical data, key dependencies, or large blast radius | Full ORR; domain reviewers; independent pre-go-live approval; drills of critical recovery scenarios |
| Mission Critical | Services subject to strict regulatory, safety, financial, or specialized controls | Dedicated policy workflow; supplemental assurance or independent sign-off as required |

Risk level does not depend solely on change size. A few config lines can affect all traffic if applied to a shared gateway; a major upgrade that is isolated, canaried, and backed by verified rollback may carry better-controlled risk. Weigh blast radius, detectability, recoverability, and reversibility.

## 11. Easily Confused Situations

- **The checklist author marks everything met:** this is self-assessment, not peer review or independent approval.
- **Another team joins the meeting:** attendance does not constitute peer review without defined scope, review time, expertise, and logged findings.
- **Reviewer agreement equals clearance to deploy:** domain judgment does not replace a change authority or risk owner's decision.
- **A manager's signature equals independent approval:** verify authority, proximity to the work, conflicts of interest, and inspected evidence.
- **Approvers must re-check every technical line:** approvers rely on quality reviews, focusing on blockers, risks, conditions, and authority; they may request deeper checks where evidence is thin.
- **Once approved, all future deployments are cleared:** approval applies only to the recorded scope, version, environment, and timeframe.
- **Accepted risk equals closed finding:** accepted risks still need tracking, expiration dates, and re-evaluation triggers.

## 12. Example: ORR for a Payment Service

A team prepares to launch a new payment service in production. It calls a payment provider, writes transactions to a shared database, and emits events to a reconciliation system.

**Self-assessment:** Development confirms contract tests, idempotency keys, timeout handling, and reconciliation were tested. The service owner checks SLI/SLOs, dashboards, dependency owners, on-call schedules, runbooks, and restore results. The team discovers that the alert for elevated provider errors has never been tested via the on-call channel and logs it as unmet.

**Peer review:** SRE inspects alert thresholds, routing, timeouts, and circuit breakers. Security inspects secrets, permissions, and data sent to the provider. Operations walks through the runbook for indeterminate payment status after timeout and verifies escalation. Reviewers require alert-test evidence and clarification on how transactions are reconciled before retrying.

**Independent approval:** After the team supplies alert-test results, updates the runbook, and provides reconciliation evidence, the change authority reviews closed findings, residual risks, the canary plan, halt criteria, and rollback. If mandatory criteria are met and risk falls within authority, the approver records Go for the defined canary scope. If unacceptable risks remain or evidence is incomplete, the decision is No-go or Deferred.

Once the canary runs, the team checks error rates, latency, reconciliation outputs, and alerts. If halt criteria trigger, the release operator executes rollback per plan and starts the incident process if needed. The approval decision, deployment scope, and post-deployment outcomes are stored with the ORR record.

## 13. Review Process Verification Checklist

Before closing ORR, confirm:

1. Were scope, criticality, and readiness criteria defined before reviewing?
2. Did the service-owning team complete self-assessment and attach original evidence?
3. Do peer reviewers have suitable expertise, clear scope, and sufficient independence from the inspected work?
4. Do findings have clear severity, evidence, owners, due dates, and tracking statuses?
5. Have residual risks been routed to the appropriate risk owners?
6. Does the approver hold authority and sufficient independence to decide Go/No-go?
7. Does the decision state scope, version, environment, conditions, expiration, and halt criteria?
8. Have deployment, on-call, and dependency teams confirmed handover responsibilities?
9. Are post-deployment monitoring, SLI/SLO verification, and rollback plans in place?
10. Can the record trace evaluators, approvers, evidence, and decision rationale?

When roles are clearly separated, teams know what evidence to prepare, reviewers know what to verify, and approvers know exactly which risks they accept. That forms the foundation for consistent ORR deployment decisions and safe service handover.

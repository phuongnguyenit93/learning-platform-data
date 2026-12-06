# Handing Off Risks and Temporary Mitigations to Operations

Once a service stabilizes after an incident, work is not finished. Temporary mitigations may still be active; data may still need reconciliation; a dependency may be running at reduced capacity; a feature may remain off; or manual steps may still protect customers. If responders leave without a structured handoff, operations teams are left guessing why limits exist, when they can come off, which signals require escalation, and who holds authority to accept remaining risk.

This lesson belongs to the **Service Recovery** chapter of **DEVOPS_INCIDENT_MANAGEMENT**. It covers preparing and executing handoffs of residual risks and temporary mitigations to operations post-incident—focusing on separating service recovery, incident resolution, and operational acceptance; building residual risk registers; managing temporary mitigations with owners, expiries, rollbacks, and guardrails; updating runbooks/monitoring/access/change records; running handoff meetings; confirming acceptance; handling partial/rejected handoffs; and maintaining Day-2 tracking until risks are eliminated or formally accepted.

> **Principle:** A handoff is not tossing a list of unfinished tasks to another team. It is a verified transfer of context, authority, risks, actions, and accountability. Every temporary mitigation needs an owner, goal, scope, failure indicators, review deadline, and rollback path. The receiving team must understand and confirm what they can actually take on.

Roles, deadlines, and examples here are for training. Organizations must follow active incident policies, risk acceptance authorities, change management, security/privacy, and operational readiness criteria. Never set deadlines or accept risks on behalf of someone lacking authority.

## 1. Distinguishing Service Recovery, Incident Closure, and Operational Handoff

These three milestones are related yet need not occur simultaneously:

| Milestone | Meaning | Evidence |
|---|---|---|
| **Service recovery** | Service/journeys meet operating criteria within verified scope | SLIs, synthetic journeys, errors/latency, functional checks |
| **Incident resolution / closure** | Incident Commander confirms response meets policy closure rules | Resolution summary, timeline, decisions, monitoring window |
| **Operational handoff / acceptance** | Operations receives context, ownership, residual risks, and temporary controls | Handoff package, named owners, acceptance record |

A service can recover while temporary mitigations remain live. An incident can resolve per policy while postmortem actions and residual risks stay open. Handoffs can happen before incident closure for shift swaps or ownership transfers, provided accepted versus retained parts are logged clearly.

Never use a "resolved" label to imply zero risk remains.

## 2. Goals of a Handoff

A complete handoff enables operations to answer:

1. What happened, who was impacted, and over what timeframe?
2. What state is the service in now, and what scope was verified?
3. Which temporary mitigations remain active, and why must they stay?
4. What residual risks remain, what are their likelihood/impact, and what signals show rising risk?
5. Who owns each mitigation, risk, follow-up, and decision?
6. Where are runbooks, dashboards, alerts, access controls, and change records?
7. When should controls be reviewed, rolled back, removed, or escalated?
8. Who holds authority to accept residual risk?
9. What triggers reopening the incident or starting a new response?

If receivers cannot answer these from documentation and the handoff session, the package is incomplete.

## 3. Roles and Responsibilities

### 3.1. Key Roles

| Role | Responsibility in Handoff |
|---|---|
| **Incident Commander (IC)** | Confirms incident state, exit/handoff decisions, and unresolved risks |
| **Technical / Operations Lead** | Explains architecture, mitigations, rollbacks, telemetry, and failure modes |
| **Service Owner** | Owns service health, backlogs, and ongoing operational accountability |
| **Receiving Operations Lead** | Confirms readiness to absorb: staffing, runbooks, monitoring, and escalation |
| **Risk Owner** | Tracks residual risks, review dates, and risk treatments |
| **Risk Acceptance Authority** | Formally accepts risks within granted governance scope |
| **Security / Data / Business Owner** | Confirms domain-specific requirements |
| **Scribe / Incident Coordinator** | Logs handoff details, actions, owners, due dates, and acceptance evidence |

One person may wear multiple hats, provided exact roles and decision authorities at handoff time are documented.

### 3.2. Illustrative RACI

| Activity | IC | Technical Lead | Service Owner | Ops Lead | Risk Authority |
|---|---|---|---|---|---|
| Summarize incident | A | R | C | C | I |
| Explain mitigations / rollback | A | R | C | C | I |
| Verify runbooks / monitoring | C | R | A | R | I |
| Accept operational ownership | C | C | A | R | I |
| Track residual risks | C | C | R | R | A |
| Accept risk above threshold | C | C | R | C | A |

R = Responsible; A = Accountable; C = Consulted; I = Informed. Production RACI must match organizational governance.

## 4. Preparing Before Handoff

Do not wait until the last minute to gather details. Whenever a mitigation is applied, log:

- Rationale and approver;
- Service/region/tenant/journey scope;
- Activation time and current state;
- Metrics/conditions proving it helps;
- Side effects and limitations;
- Rollback / disable procedure;
- Owner and review/expiry timestamp;
- Linked alerts, dashboards, and runbooks;
- Change / config / feature flag references;
- Dependencies and open actions.

Capturing these in the incident timeline when actions happen produces far cleaner handoffs than reconstructing from memory.

## 5. Handoff Readiness Criteria

### 5.1. Service Readiness

- Critical user journeys verified within defined scope;
- Error rates, latency, traffic, and saturation stable across policy monitoring windows;
- Queues, backlogs, and replication lag have owners and plans;
- Data integrity/reconciliation verified or residuals logged separately;
- Degraded modes and feature limits communicated;
- Dependency/provider health assessed.

### 5.2. Operational Readiness

- Named service owner and receiving operations owner assigned;
- On-call rotations and escalation paths active;
- Runbooks sufficient for on-call to check status and roll back safely;
- Dashboards/alerts linked with accurate scope and freshness;
- Required access/permissions provisioned under least privilege;
- Temporary mitigations have owners, expiries, and rollbacks;
- Open tasks have owners, deadlines, and acceptance criteria;
- Handoff meeting or read-back acknowledgement recorded.

### 5.3. When Readiness Is Incomplete

Never hide gaps just to push a handoff through. Execute a partial handoff where the receiving team explicitly accepts covered portions while rejecting gaps; or retain response ownership and extend monitoring/escalation. Every gap needs an owner, next checkpoint, and exit criteria.

## 6. Classifying Residual Risk

Residual risk is risk remaining after mitigation/recovery actions. Categories:

| Category | Example | Management |
|---|---|---|
| **Known and treated** | Rate limit shielding dependency | Keep control active; track effectiveness |
| **Known and untreated** | Capacity not yet restored | Assign owner, due date, escalation |
| **Accepted temporarily** | Feature disabled pending permanent fix | Risk authority sign-off, expiry/review |
| **Uncertain / unknown** | Some transactions unreconciled | Investigate, contain, checkpoint |
| **Transferred / owned elsewhere** | Provider resolving upstream defect | Named contact, evidence, escalation |
| **Deferred improvement** | Alerts/runbooks need upgrades | Remediation backlog and risk review |

Never label a risk "accepted" without authorized sign-off, rationale, scope, and expiry. Never mark a risk "transferred" just because you emailed another team.

## 7. Structured Residual Risk Assessment

Every risk record should include:

- Risk ID and incident reference;
- Description of potential failure;
- Remaining root condition or exposure;
- Affected services, domains, regions, or tenants;
- Likelihood and impact per organizational risk framework;
- Existing controls and control gaps;
- Leading indicators / alerts;
- Risk owner and treatment owner;
- Acceptance authority if formally accepted;
- Treatment plan, due date, and dependencies;
- Review / expiry date;
- Escalation / reopen triggers;
- Evidence and decision history.

Likelihood and impact must follow organizational scales. Where evidence lacks, document uncertainty and verification plans instead of inventing false precision.

## 8. Temporary Mitigation Register

### 8.1. Why Maintain a Dedicated Register?

Temporary mitigations scatter across feature flags, configs, traffic routing, queue throttles, manual workarounds, and provider settings. A register keeps track of which controls remain active, who owns them, and when they need review.

### 8.2. Required Fields

| Field | Question |
|---|---|
| Mitigation ID | Unique identifier? |
| Purpose | Which symptom/risk does it reduce? |
| Scope | Which service, region, tenant, journey? |
| State | Proposed, active, validating, rolled back, removed? |
| Activated at / by | When and by whom? |
| Approved by | Who authorized it? |
| Owner | Who monitors post-handoff? |
| Success indicators | Which metrics/journeys prove it helps? |
| Side effects | What is limited or could break? |
| Rollback | How and when to revert/disable? |
| Expiry / review | When must it be reassessed? |
| Change reference | Change/config/flag ID? |
| Escalation | When to page IC/on-call? |

### 8.3. Prevent Temporary Controls from Becoming Accidental Permanent Config

Every temporary control needs an expiry or review date. If expiry passes without a decision, escalate—never auto-disable a critical safeguard if doing so could re-trigger the outage. Extensions require an owner, rationale, risk assessment, and policy-compliant approval.

## 9. Common Temporary Mitigations

| Mitigation | Goal | Risks / Side Effects to Hand Off |
|---|---|---|
| Rate limit / throttle | Reduce dependency load | Rejected requests or higher latency |
| Feature flag off | Bypass faulty code path | Lost functionality or degraded UX |
| Traffic shift / canary hold | Avoid faulty region/version | Higher load on remaining pools |
| Read-only mode | Protect data integrity | Users blocked from writes |
| Queue pause / DLQ | Halt bad processing or spread | Backlog growth, aging, replay risk |
| Retry cap / circuit breaker | Curb retry storms | Fail-fast errors or delayed completion |
| Manual reconciliation | Resolve uncertain transactions | Operator errors and manual backlog |
| Capacity override | Compensate for resource shortfalls | Cost spikes and downstream saturation |
| Temporary access restriction | Limit exposure | Blocked users or support teams |
| Provider fallback | Route to backup dependency | Data divergence or differing behavior |

For each active control, explain the exact service-specific goals and constraints—never just generic technical names.

## 10. Guardrails, Rollback, and Expiry

### 10.1. Guardrails

Temporary mitigations require:

- Tight scope avoiding unnecessary blast radius;
- Metrics/alerts catching side effects;
- Bounded limits/rates/capacities;
- Kill switches or rollback procedures;
- Approval/change references;
- Monitoring owners;
- Review/expiry timestamps;
- Audits on every modification.

### 10.2. Rollback Is Not Always Safe

Re-enabling a feature might trigger duplicate payments; resuming a queue can re-emit side effects; lifting rate limits can re-saturate dependencies. Runbooks must document preconditions, validations, and rollback consequences.

### 10.3. Expiry Decisions

Before expiry, the owner must choose one outcome:

1. Remove control after permanent fix and validation pass;
2. Extend with bounded timeframe, rationale, and approval;
3. Replace with an alternate control;
4. Escalate unresolved risk;
5. Reopen incident if symptoms/impact resurface.

Never let an expiry date pass unreviewed.

## 11. Runbooks Must Support Operations After Responders Leave

Handoff runbooks should cover:

- Purpose, service scope, and owner;
- Linked symptoms/alerts;
- Prechecks and access prerequisites;
- Dashboard/log/trace links;
- Active mitigations and how to verify their state;
- Criteria to hold, expand, narrow, or roll back;
- Approved commands/procedures and expected output;
- Failure modes and stop conditions;
- Escalation contacts/rotations;
- Recovery/data validation checks;
- Temporary controls, expiries, and reviews;
- Known gaps and manual workarounds.

Production-mutating commands require approvals and context. For destructive or side-effecting steps, highlight preconditions and dual-control requirements per policy.

## 12. Post-Handoff Monitoring and Alert Ownership

### 12.1. Alerts Must Watch Both the Service and the Mitigation

Beyond core SLIs, consider alerting on:

- Temporary flags/rate limits active past expiry;
- Capacity overrides or traffic imbalances;
- Growing queue age/backlogs;
- Replication/CDC/reconciliation lag;
- Failed/uncertain transactions;
- Repeatedly open circuit breakers;
- Rising error rates post-rollback/feature re-enable;
- Overdue manual tasks;
- Stale or missing telemetry/evidence.

### 12.2. Owners and Routing Paths

Every alert needs a service/team owner, severity, runbook, paging route, and escalation path. Alerts spun up mid-incident must not route to archived channels or responders rotating off-shift.

### 12.3. Test Alerts Post-Handoff

Verify alert rules via safe tests/synthetics or controlled signals per policy. Confirm pages reach the right on-call and runbook links open cleanly. Merely having alert rules committed in a repo does not prove they fire properly.

## 13. Access, Credentials, and Operational Permissions

Receiving teams need enough access to observe and respond safely, without automatically inheriting broad incident-responder privileges.

Verify at handoff:

- Read access to dashboards/logs/traces;
- Access to incident and change records;
- Scoped permission to manage feature flags/configs;
- Authority to execute rollbacks or escalations;
- Break-glass procedures;
- Credential / service identity owners;
- Secret rotations/expiries where applicable;
- Audit trails and separation of duties.

Never paste tokens or secrets into handoff docs or chat. Reference vaults and access workflows, and revoke temporary elevated responder access once unneeded.

## 14. Change Management and Permanent Remediation

Temporary mitigations may require change tickets to maintain or remove. Permanent fixes follow code/config/schema/infra reviews, testing, approvals, rollouts, validation, and rollback plans.

Maintain traceability:

- Incident → mitigation/change;
- Mitigation → owner/expiry;
- Change → approver/implementation;
- Deployment → runtime evidence;
- Validation → acceptance criteria;
- Residual risk → risk treatment task;
- Postmortem → corrective action.

A ticket marked DONE or a successful deploy does not prove risk is gone. Verify outcomes in the relevant live environment and scope.

## 15. Handoff Package

A complete package typically contains:

1. Incident summary and severity history;
2. Verified impact/scope, timeframe, and unknowns;
3. Current service state and recovery evidence;
4. Mitigation register;
5. Residual risk register;
6. Runbooks and operational procedures;
7. Monitoring/alerts/dashboards;
8. Open tasks, owners, due dates, and dependencies;
9. Access/permissions and break-glass paths;
10. Change/deployment references;
11. Escalation contacts and triggers;
12. Handoff decision, acceptance, and review date.

Version and timestamp packages with as-of times. Confirm links open under the receiving team's permissions—never send URLs blindly without checking access.

## 16. Handoff Meeting: Suggested Agenda

A concise handoff session should follow:

1. **Context:** incident, impact, timeline, severity history;
2. **Current state:** service/data status and recovery verification;
3. **Mitigations:** each control, scope, owner, expiry, rollback;
4. **Residual risks:** likelihood/impact, indicators, acceptance authority;
5. **Operations:** runbooks, dashboards, alerts, on-call, access;
6. **Open work:** remediation, dependencies, deadlines;
7. **Escalation:** reopen/paging triggers and contacts;
8. **Read-back:** receiving team repeats back key risks, owners, actions, and next review;
9. **Acceptance:** record receiver, timestamp, accepted scope, and excluded items.

Read-backs test true comprehension. Simply sending a doc and asking for "ack" leaves critical gaps unnoticed.

## 17. Operational Acceptance vs. Risk Acceptance

### 17.1. Two Distinct Acceptances

- **Operational acceptance:** operations confirms taking ownership with adequate runbooks, access, monitoring, staffing, and escalation.
- **Risk acceptance:** an authorized authority accepts residual risk within granted bounds, recording rationale, scope, and expiry/review.

The receiving operations team does not automatically become the risk acceptance authority. Nor can the IC accept out-of-bounds risk just to close an incident.

### 17.2. Acceptance Record

Record:

- Incident ID and handoff version;
- Receiving team/individual and role;
- Accepted scope;
- Mitigation/risk IDs;
- Excluded or conditional items;
- Operational readiness gaps;
- Risk acceptance reference/authority if granted;
- Acceptance timestamp;
- Next review/expiry;
- Escalation contacts.

### 17.3. Never Force Acceptance When Conditions Lack

If receivers lack permissions, staffing, runbooks, or observability, they can reject or accept partially. Log reasons and gap owners, retaining response ownership or escalating to a duty manager until an approved plan exists.

## 18. Partial Handoffs, Rejected Handoffs, and Escalation

### 18.1. Partial Handoffs

Operations may accept routine service monitoring while data reconciliation stays with the response team or domain owner. Track each workstream, owner, and state separately—never record one blanket "accepted" status.

### 18.2. Rejected Handoffs

Common rejection triggers:

- Missing owner or staffing;
- Runbook lacks safe steps;
- Broken alerts/paging;
- Missing access permissions;
- Mitigations lacking expiry/rollback;
- Residual risk above appetite;
- Insufficient recovery verification evidence;
- Missing data/security validation.

Every rejection needs a reason, owner, next action, and checkpoint.

### 18.3. Escalation

If handoff cannot complete before responder shifts end, escalate to the service owner, duty manager, or incident governance per policy. Never let accountability fall into a gap between teams.

## 19. Post-Handoff Tracking

### 19.1. Day-2 Operations

Post-handoff, track:

- SLIs/SLOs and customer journeys;
- Temporary mitigation states;
- Expiry/review dates;
- Queues, backlogs, and reconciliations;
- Capacity and dependency health;
- Open remediation tasks;
- Alert noise and paging quality;
- Access/credential expiries;
- Residual risk indicators.

### 19.2. Review Cadence

Match review cadence to risk level and policy. High risks or side-effecting mitigations require tighter reviews. Reviews need named owners and reminder/escalation hooks—never apply one generic cadence to all risks.

### 19.3. Removing Mitigations

Remove controls only once permanent fixes deploy, validation passes, rollback plans stand ready, impact is monitored, and owners approve. Remove coupled controls one at a time, watching outcomes before lifting the next.

## 20. When to Reopen an Incident or Trigger a New Response

Triggers may include:

- Symptoms re-breaching thresholds;
- Critical journeys failing;
- Data mismatches or uncertain transactions climbing;
- Temporary mitigations expiring or failing;
- Rollbacks causing impact;
- Expanding blast radius;
- Residual risk exceeding accepted thresholds;
- Alerts/pages failing to reach owners;
- New security/privacy indicators;
- Broken handoff assumptions.

Log triggers, sources, thresholds, owners, and response paths. Do not reopen an operational incident solely because a follow-up ticket slipped if service impact is absent—route through risk/escalation workflows instead.

## 21. Controlled Handoff Automation

Automation can helpfully:

- Assemble handoff packages from incident records;
- Aggregate mitigation/risk registers;
- Validate mandatory fields, owners, and expiries;
- Check link permissions;
- Generate work items and reminders;
- Schedule review and expiry notifications;
- Log acceptance events and audits;
- Escalate when owners fail to respond.

Never auto-mark handoffs accepted, auto-accept risks, or auto-remove mitigations solely because a doc was generated or a receiver clicked a link.

### 21.1. Reference Architecture

```mermaid
flowchart TD
    A["Incident approaching resolution"] --> B["Build handoff package"]
    B --> C["Validate evidence, runbook, access and owners"]
    C --> D{"Readiness complete?"}
    D -->|"No"| E["Record gaps, assign owners, extend response"]
    E --> C
    D -->|"Yes"| F["Handoff review + read-back"]
    F --> G{"Ops accepts scope?"}
    G -->|"Partial"| H["Record accepted and retained workstreams"]
    G -->|"No"| I["Escalate / remediate gaps"]
    G -->|"Yes"| J["Record operational acceptance"]
    H --> K["Risk owner / review schedule"]
    J --> K
    K --> L["Monitor mitigation expiry and residual risk"]
    L --> M["Remove control / treat risk / reopen"]
```

### 21.2. Idempotency and Versioning

Key records on incident ID + handoff generation + package version. When updating a handoff, append a new version and diff risk/mitigation changes rather than overwriting old acceptances or deleting history.

## 22. Example Residual Risk and Mitigation Register

Illustrative YAML:

```yaml
incident_id: INC-2026-042
handoff_version: 3
as_of: "2026-12-01T11:30:00Z"

service_state:
  status: stable_with_guardrails
  validation_window: "30m"
  evidence_ref: "dashboard://checkout/production"

receiving_operations:
  team: service-operations
  owner_role: operations-lead
  acceptance_state: pending_readback

temporary_mitigations:
  - id: MIT-014
    name: "Limit traffic to stable pool"
    state: active
    scope:
      service: checkout-api
      region: ap-southeast
    purpose: "Avoid instances with elevated 5xx"
    owner: service-operations
    activated_at: "2026-12-01T10:38:00Z"
    change_ref: "change-1042"
    success_indicators:
      - "Checkout error ratio"
      - "Canary synthetic journey"
    side_effects:
      - "Reduced available capacity"
    rollback:
      procedure_ref: "runbook://checkout/restore-routing"
      precondition: "Full pool passes validation"
    review_at: "2026-12-01T14:00:00Z"

residual_risks:
  - id: RISK-008
    description: "Reduced capacity may cause saturation during traffic peak"
    likelihood: medium
    impact: high
    owner: service-owner
    treatment_task: "WORK-204"
    indicators:
      - "CPU and queue saturation"
      - "p95/p99 latency"
    acceptance:
      state: pending
      authority: "service-risk-owner"
    review_at: "2026-12-01T14:00:00Z"

open_actions:
  - id: ACT-021
    action: "Validate full pool and remove traffic restriction"
    owner: platform-operations
    due_at: "2026-12-01T13:30:00Z"

handoff:
  accepted_scope: []
  rejected_or_pending_scope:
    - "Residual capacity risk pending review"
  next_review_at: "2026-12-01T14:00:00Z"
```

This illustrates structure only. Likelihood/impact scales, timestamps, team/role names, and approvals must fit your real governance; never treat pending state as risk accepted.

## 23. Handoff Record Template

```markdown
# Operational Handoff — INC-2026-042

## Incident context
- Service / environment / region:
- Severity history:
- Impact confirmed:
- Recovery evidence:
- Remaining unknowns:

## Current operations
- Service state:
- Data state:
- Monitoring window:
- On-call / escalation:

## Temporary mitigations
| ID | Scope | Owner | State | Expiry/review | Rollback |
|---|---|---|---|---|---|

## Residual risks
| ID | Description | Impact | Owner | Treatment | Acceptance authority | Review |
|---|---|---|---|---|---|---|

## Open actions
| Action | Owner | Due | Acceptance criteria |
|---|---|---|---|

## Operational readiness
- Runbook:
- Dashboard/alerts:
- Access:
- Change references:
- Failure/rollback procedure:

## Acceptance
- Receiving owner:
- Accepted scope:
- Partial/rejected scope:
- Risk acceptance reference:
- Timestamp:
- Next review:
```

## 24. Eight Practice Scenarios

### Scenario A — Service Stable While Traffic Restriction Stays On

**Observation:** Error rate is normal in canary; pool capacity remains reduced.

**Handling:** Record mitigation owner, capacity risk, monitoring indicators, review timestamp, and rollback preconditions. Never remove the control just because short-term metrics look green.

### Scenario B — Operations Lacks Rollback Permissions

**Observation:** Runbook requires editing traffic routing while the receiving team holds read-only access.

**Handling:** Log the readiness gap, identify the access owner/approver, provision least-privilege access, or retain response ownership until resolved.

### Scenario C — Unreconciled Residual Payment Transactions

**Observation:** Service recovered while several payment intents remain uncertain.

**Handling:** Separate data risk from service state; assign data/payment owner, reconciliation workflow, customer/support guidance, and escalation triggers.

### Scenario D — Mitigation Without an Expiry

**Observation:** A feature flag was disabled during a prior incident with no review date.

**Handling:** Create a mitigation record documenting side effects, owner, expiry/review, permanent fix, and controlled re-enable workflow.

### Scenario E — Receiving Team Rejects Handoff

**Observation:** Alerts route to the wrong channel and the runbook lacks rollback validation.

**Handling:** Log rejection reasons, assign gap owners, keep response ownership / escalate to duty manager, and set checkpoints/criteria for retrying handoff.

### Scenario F — Temporary Mitigation Expires Off-Hours

**Observation:** A rate limit hits expiry while the dependency remains unstable.

**Handling:** Fire reminders/escalations before expiry; extend or remove only with approvals and evidence. Never let a scheduler auto-disable critical safeguards blindly.

### Scenario G — Remediation Task Marked DONE While Risk Remains

**Observation:** Code merged, yet has not rolled out or passed verification.

**Handling:** Work item status is implemented; risk stays open until deployment and validation clear and the risk owner updates acceptance.

### Scenario H — Symptoms Recur Post-Handoff

**Observation:** Error rates breach triggers and traffic restrictions no longer contain load.

**Handling:** Page per response policy, trigger reopen/new incident decisions, preserve mitigation history, and notify receiving/response owners.

## 25. Drills and Postmortems

### 25.1. Six Tabletop Exercises

**Exercise A — Handoff with active mitigations.** Team builds the register, assigning owners, expiries, side effects, and rollbacks.

**Exercise B — Out-of-authority risk acceptance.** Team separates operational acceptance from risk acceptance, locates the right authority, and logs pending status.

**Exercise C — Partial handoff.** Team hands off service monitoring while keeping data reconciliation with domain owners under distinct scopes.

**Exercise D — Missing runbooks / access.** Team spots readiness gaps, assigns action items, and retains response ownership.

**Exercise E — Expiry / rollback.** Team evaluates an expiring control, preconditions, approvals, and removal consequences.

**Exercise F — Post-handoff recurrence.** Team fires alerts/reopens, links timelines, and updates risk/mitigation owners.

### 25.2. Postmortem Questions

- Were service recovery, incident closure, and operational acceptance collapsed into one milestone?
- Did residual risks list owners, impact, indicators, treatments, and review dates?
- Did temporary mitigations capture purpose, scope, approvals, expiries, and rollbacks?
- Was the runbook tested by the receiving team?
- Did dashboards, alerts, and escalation paths actually work?
- Did the receiving team have adequate staffing, access, and authority?
- Was risk acceptance granted by the right authority within bounds?
- Were partial/rejected handoffs logged and escalated?
- Did open work items list owners, due dates, and acceptance criteria?
- Did expiry/removal enforce guardrails and notifications?
- Were reopen triggers clear with active paging recipients?
- Do metrics track temporary-control lifetimes and overdue risks?

Improvements need owners, deadlines, and acceptance criteria: mitigation registries, risk registers, runbook reviews, access readiness, operational acceptance checklists, expiry alerts, escalation paths, and periodic handoff tabletops. Focus on system and process improvements rather than blaming individuals.

## 26. Operational Handoff Checklist

- [ ] Incident summary, severity history, impact, and recovery evidence complete.
- [ ] Service state and data state recorded separately where needed.
- [ ] Known facts, unknowns, and residual risks distinguished.
- [ ] Every risk lists owner, impact/likelihood, indicators, treatment, and review date.
- [ ] Every temporary mitigation records ID, purpose, scope, state, and approval.
- [ ] Mitigations record success indicators, side effects, rollback, and expiry/review.
- [ ] Zero unowned temporary controls or uncontrolled auto-expiries.
- [ ] Runbooks document prechecks, commands, stop conditions, and escalation.
- [ ] Dashboards/alerts match scope, stay fresh, and have owners.
- [ ] On-call routes, staffing, and escalation paths verified.
- [ ] Receiving team holds least-privilege required access and break-glass paths.
- [ ] Change/config/feature flag/deployment references linked.
- [ ] Open tasks list owners, due dates, dependencies, and acceptance criteria.
- [ ] Risk acceptance signed by proper authority with scope and expiry.
- [ ] Operational acceptance records receiver, timestamp, and scope.
- [ ] Partial/rejected items have owners and checkpoints.
- [ ] Handoff meeting completed read-back and logged record.
- [ ] Reopen/escalation triggers documented and tested.
- [ ] Review reminders and expiry alerts functioning.
- [ ] Retention, audit, and access policies followed.
- [ ] Package carries version/as-of timestamp with verified accessible links.
- [ ] Post-handoff review cadence scheduled until mitigations clear and risks resolve.

**Key Takeaway:** A handoff succeeds when operations knows the exact service state, which temporary mitigations remain active, which residual risks persist, who owns every item, and when to act next. Operational acceptance and risk acceptance must stay distinct; temporary mitigations need owners, guardrails, expiries, and rollbacks. Whenever receivers, access, runbooks, or evidence lack, record unreadiness explicitly and escalate until accountability is established.

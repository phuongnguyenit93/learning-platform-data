# Absent Commander or No Team Accepting Ownership

> **Chapter:** Coordination Scenarios  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Objective:** Drill maintaining command and ownership when the Incident Commander (IC) has not yet joined, the on-call responder cannot take duty, or multiple teams each believe the incident belongs to another team. Learners establish interim command per defined authority, page duty management, assign workstreams, confirm owners, and preserve handover-ready decisions.

This exercise uses the fictional organization **Northstar Tickets** with services Booking API, Payment Adapter, Identity, and Notification. Scenarios, roles, times, and data are training examples. In real operations, apply your organization's approved incident policy, on-call schedules, service ownership map, and authority matrix.

## 1. Learning Outcomes

After this exercise, you will be able to:

1. Recognize a command vacuum when no IC is present or the assigned person cannot take over.
2. Distinguish an interim coordination role from formal IC authority.
3. Activate an interim incident lead per policy without waiting for a specific individual.
4. Escalate to the duty manager when the IC pool or service owners do not respond.
5. Determine service owners and domain owners when multiple teams decline or deflect responsibility.
6. Designate a single incident owner and distinct workstream owners.
7. Maintain triage, containment, communications, and evidence capture while command is stabilizing.
8. Resolve disagreements over severity, scope, decision authority, and ownership.
9. Conduct a clear handoff when the primary IC or accountable team arrives.
10. Record decisions, owners, deadlines, escalations, and residual risks.
11. Run a tabletop with injects on no-ACK, ownership gaps, and priority conflicts.
12. Turn findings into improvements for rotas, service catalogs, escalation policies, and training.

## 2. Why Is a Command Vacuum Dangerous?

During an incident, time lost waiting for someone with an official title can allow impact to spread. Common symptoms include:

- An alert is ACKed, yet nobody takes ownership.
- The IC is paged but does not respond or is handling another incident.
- Primary on-call says the incident belongs to Payment; Payment says Booking must coordinate.
- Two service owners wait for each other to confirm the blast radius.
- Technical experts are present, but none holds coordination authority.
- The duty manager does not know who is acting as incident lead.
- Multiple teams execute separate actions without a shared situation picture.
- Nobody takes responsibility for sending status updates or maintaining the timeline.

A command vacuum is not merely the absence of an IC. It is a gap in **decision authority, overall accountability, coordination, and ownership continuity**. Many people may be working while nobody is accountable for connecting the workstreams.

## 3. The Northstar Tickets Scenario

Northstar Tickets operates a ticket-booking journey spanning login, seat reservation, payment, and confirmation delivery. An incident begins when checkout completion drops in region-a and a portion of payment requests time out. Over the next few minutes:

- The alert reaches Booking primary, but remains un-ACKed.
- Secondary receives the page, but is assisting another incident.
- The primary IC has not yet joined the bridge.
- Payment Owner argues Booking must declare the incident since requests originate from Booking API.
- Booking Owner argues Payment Adapter is the failing dependency.
- Support logs customers unable to complete bookings.
- Some payment outcomes remain undetermined.
- The duty manager has not been notified.

No single team sees the full service impact, data risk, and customer impact. Learners must establish an interim coordination structure, assign roles, and escalate per policy.

## 4. Principles for Handling a Command Vacuum

1. Do not wait for a single individual if policy provides interim authority.
2. The first person recognizing the incident may take safe protective steps within their authority.
3. Appoint one interim incident lead by role/authority, explicitly recording start time and boundaries.
4. Page the duty manager or IC pool per escalation path if no one present holds sufficient authority.
5. Service owners are accountable for their service's health; the IC is accountable for overall incident coordination.
6. Domain owners retain technical decisions over payment, data, security, or identity within their authority.
7. Every workstream must have one clear owner; this does not mean each team gets its own incident commander.
8. Do not execute high-risk actions without appropriate authority.
9. Maintain the incident record and status cadence even before the primary IC joins.
10. When the primary IC arrives, perform a handoff with readback; never transfer command silently.

## 5. Minimum Command Structure

When formal command is not yet present, the team must sustain at least these functions:

| Function | Responsibility | Potential Interim Owner |
| --- | --- | --- |
| **Incident coordination** | Maintain situation picture, priorities, escalation, and next checkpoint | Senior on-call or duty manager per policy |
| **Technical response** | Triage, inspect telemetry, and propose mitigations | Service responder/technical lead |
| **Service ownership** | Confirm impact, capacity, dependencies, and recovery criteria | Service owner or delegate |
| **Domain decision** | Domain decisions on payment/data/security | Authorized domain owner |
| **Communications** | Send status to the right audience on cadence | Communications lead or delegate |
| **Scribe** | Timeline, decision log, action register, and handoff | Designated person |
| **Safety/approval** | Halt actions exceeding authority or carrying uncontrolled risk | IC/duty manager/domain authority per policy |

One person may temporarily cover both coordination and scribe in a small incident, but must hand one off as workload grows. Never let the technical lead both execute commands and self-approve high-risk changes.

## 6. An Interim Incident Lead Is Not a Full-Authority IC

The interim lead maintains response cadence and ensures accountability until formal authority takes over. Scope must be explicitly bounded:

**Permitted under policy:**

- Open the incident record and assign an incident ID.
- Convene the approved bridge or coordination channel.
- Record initial impact and facts/unknowns.
- Appoint an interim scribe and workstream owners.
- Request pausing a promotion or avoiding expanding changes when policy allows.
- Page the duty manager/IC pool.
- Ask domain owners for risk assessments.
- Send internal status updates using approved templates.

**Requires corresponding domain authority/approval:**

- Regional failover or major traffic shifts.
- Payment replay/void/refund/capture.
- Modifying identity/security controls.
- Schema changes or data manipulation with side effects.
- Destructive/irreversible actions.
- Customer/public statements requiring approval.
- Accepting residual risk beyond policy.

The interim lead must record these boundaries in the incident record so the incoming commander understands which decisions have been made and what awaits approval.

## 7. First 5 Minutes When No IC Is Present

| Suggested Window | Action | Output |
| --- | --- | --- |
| 0–1 min | ACK alert, verify service/environment and impact signals | Initial incident context |
| 1–2 min | Create incident ID/record; assign scribe | Shared source of truth |
| 2–3 min | Identify interim lead per policy; page IC pool/duty manager | Designated coordinator |
| 3–4 min | Page service owner and domain owners; open workstreams | Owners for specialized areas |
| 4–5 min | Publish provisional severity, facts/unknowns, next update, and decision authority | Shared situation picture |

These marks serve as drill cadence, not a substitute for response objectives. If impact is severe, appropriate escalation and containment must happen immediately; do not wait out 5 minutes.

## 8. Decision Tree When the IC Has Not Joined

```mermaid
flowchart TD
    A[Incident signal received] --> B{IC available and ACKed?}
    B -- Yes --> C[IC takes command and confirms roles]
    B -- No --> D[Check interim authority policy]
    D --> E{Eligible interim lead available?}
    E -- Yes --> F[Assign interim lead and scribe]
    E -- No --> G[Escalate to duty manager]
    G --> H{Duty manager responds?}
    H -- Yes --> I[Duty manager appoints interim lead]
    H -- No --> J[Use next approved escalation tier]
    F --> K[Create shared incident record]
    I --> K
    J --> K
    K --> L[Assign service and domain workstreams]
    L --> M[Track impact, decisions and next update]
    M --> N{Formal IC joins?}
    N -- Yes --> O[Structured handoff and readback]
    N -- No --> P[Continue bounded coordination and escalation]
```

If policy does not define interim authority, do not grant broad authority based on seniority. Keep actions safe/read-only, page the duty manager per approved escalation, and request an authority assignment.

## 9. Determining Incident Ownership Across Multiple Services

An incident may affect multiple services while still requiring a single overall incident owner. The service firing the first alert is not necessarily the owner of the entire incident.

Determine ownership based on:

- Service bearing the primary customer impact.
- Affected system of record or business journey.
- Failure domain capable of coordinating dependencies.
- Service ownership catalog and incident policy.
- Who holds authority to coordinate a cross-service response.
- Which domain owners must participate without holding overall incident command.

### 9.1. Distinguishing Owner Types

| Owner | Accountable For |
| --- | --- |
| **Incident owner / IC** | Overall incident, severity, coordination, priorities, and closure per policy |
| **Service owner** | Health and recovery of a specific service |
| **Workstream owner** | Deliverable of one investigation/mitigation track |
| **Decision authority** | Approving actions within technical/policy scope |
| **Action owner** | Executing a task with a deadline and acceptance |
| **Communications owner** | Messaging for an assigned audience |
| **Scribe** | Timeline, decisions, actions, and handoff record |

Do not use phrases like "the team is working on it" instead of a named owner role. Every action needs one accountable owner, even when multiple people assist.

## 10. When No Team Claims Ownership

This situation can arise when:

- Alerts fire from a shared dependency lacking a clear service owner.
- Service A says dependency B is failing; B says A's API contract is wrong.
- Platform team provides infrastructure but does not own business impact.
- Two teams argue over root cause before assessing impact.
- The service catalog is outdated or lacks primary/backup owners.
- A team lacks access permissions or capability to act.
- A vendor owns part of the failure but cannot coordinate the internal incident.

### 10.1. Procedure to Break an Ownership Deadlock

1. **Retain interim incident ownership:** Interim lead keeps coordinating per authority without waiting for root cause debates.
2. **Identify customer/service impact:** Record journey, cohort, severity, and business owner.
3. **Separate incident ownership from fault ownership:** You do not need to conclude which team caused the error to appoint a coordinator.
4. **Engage duty manager/service portfolio owner:** Request an incident owner assignment if the service map is unclear.
5. **Assign workstream owners:** Each team takes a specific question/deliverable without having to own the whole incident.
6. **Log refusals and reasons by role:** Permission gap, capacity, ownership ambiguity, or scope mismatch.
7. **Escalate unresolved ownership:** Set a deadline and next escalation tier.
8. **Formal handoff:** Once an owner is confirmed, read back scope, decisions, open actions, and authority.

Do not force a team to accept domain responsibility beyond its capability. Equally, do not let ownership disputes stall the response.

## 11. Ownership Matrix for Northstar Tickets

| Workstream | Owner Role | Required Deliverable | Authority Boundary |
| --- | --- | --- | --- |
| Incident coordination | Interim incident lead / IC | Shared status, priorities, escalation, next update | Cannot unilaterally decide payment/data/security actions |
| Booking API | Booking service owner | Availability, checkout path, deployment state | Service changes per change authority |
| Payment Adapter | Payment service owner | Provider timeouts, transaction outcomes, route health | Retry/capture/void per payment policy |
| Transaction reconciliation | Data/payment data owner | Unknown/committed/failed state and reconciliation | Do not alter ledger outside approved procedures |
| Customer support | Support lead | Aggregate reports, affected journeys, approved guidance | Cannot issue public statements unilaterally |
| Security | Security incident lead | Security scope, evidence preservation, containment advice | Security authority per policy |
| Platform/paging | Orchestration platform owner | Alert delivery, schedules, channel health | Cannot unilaterally alter service severity |
| Communications | Communications lead | Stakeholder updates and cadence | Per approval matrix |

## 12. Resolving Disagreements Over Incident Ownership

When two teams both decline or argue:

- Require each team to state facts, dependencies, and boundaries with evidence.
- Separate "which service is broken?" from "who coordinates the incident?"
- Pick an interim owner based on customer impact and the authority matrix, not the loudest voice.
- If policy is insufficiently clear, escalate to the duty manager/portfolio owner.
- Log decision ID, approver, rationale, interim owner, and review time.
- Do not bounce the incident record back and forth between teams without acceptance.
- Once formal ownership is confirmed, update the service/workstream map and hand off.

The goal is maintaining one single incident owner while domain owners remain accountable for their specialized areas.

## 13. Setting Up Workstreams to Prevent Bridge Overload

A multi-service incident can have multiple parallel workstreams:

| Workstream | Question | Owner | Update Cadence |
| --- | --- | --- | --- |
| Customer impact | Who is affected, which journey, what severity? | Business/Service Owner | Per incident cadence |
| Booking technical | What state are Booking API and routing in? | Booking Lead | Per checkpoint |
| Payment/data | Which transactions are unknown, is there duplicate risk? | Payment/Data Lead | Per data risk |
| Platform | Are alerting/paging/identity working? | Platform Lead | Per tooling status |
| Security | Any signs of unauthorized access/data exposure? | Security Lead | Per restricted cadence |
| Communications | Who needs to know what and when? | Communications Lead | Per audience plan |
| Recovery | Which recovery gates are met/unmet? | Service Owner + domain leads | Per stability window |

The IC does not need to join every technical detail. Workstream owners submit structured summaries: verified facts, unknowns, actions, risks, owner, and next update.

## 14. Shared Situation Picture Without a Primary IC

Create a single record containing:

1. Incident ID, service, environment, and provisional severity.
2. Interim lead and scribe.
3. Whether primary IC was paged, ACK state, and escalation status.
4. Customer impact and affected cohorts.
5. Verified facts, hypotheses, and unknowns.
6. Workstream owners and authority boundaries.
7. Approved decisions.
8. Actions, owners, ETAs, and acceptance.
9. Stop conditions and residual risks.
10. Next update and next review.
11. Handoff status if someone is taking over.

### 14.1. Sample Initial Situation Brief

```text
INC-COORD-003 | SEV-2 provisional | 09:10 UTC
Service: checkout / region-a
Impact: checkout completion below target; payment outcomes partly unknown
Command: IC paged, no ACK yet
Interim lead: booking-secondary-oncall (within interim policy)
Scribe: incident-scribe
Workstreams:
- Booking API: booking-service-owner
- Payment outcomes: payment-owner + data-owner
- Customer impact: support-lead
- Platform paging: orchestration-owner
Known: checkout synthetic failures and elevated payment timeout
Unknown: final provider outcome for affected transactions
Decision: pause further release promotion under existing authority
Next escalation: duty manager if IC pool remains unavailable
Next update: 09:15 UTC
Record: incident-record/INC-COORD-003
```

## 15. Decision Rights and Authority Boundaries

| Decision | Who Can Propose | Approver |
| --- | --- | --- |
| Open incident record/bridge | Responder | Per incident policy |
| Assign interim lead | Eligible role/duty manager | Per interim authority matrix |
| Reassess severity | IC/interim lead/service owner | IC or policy-designated role |
| Pause promotion | Release/service owner | Change authority/IC per policy |
| Route traffic/failover | SRE/service owner | Approved authority for that action |
| Payment retry/reconciliation | Payment/Data Owner | Payment/data authority |
| Security containment | Security Lead | Security incident authority |
| Customer/public update | Communications | Communications approver |
| Close incident | IC | Closure authority per policy |

This table is illustrative. Organizations must substitute their real authority matrix. If the approver is unknown, do not guess; escalate and keep actions within safe bounds.

## 16. When the Primary IC Arrives: Structured Handoff

Do not just say "you take over." A handoff includes:

1. Incident ID, severity, and current state.
2. Interim lead and duration in role.
3. Customer impact, cohorts, and trend.
4. Facts, hypotheses, and unknowns.
5. Workstream owners and latest results.
6. Decision IDs, authority, rationale, and risks.
7. Open actions, owners, ETAs, and blockers.
8. Current mitigation, stop conditions, and rollback status.
9. Data/security residuals.
10. Next update and reopen/escalation triggers.
11. Incoming IC confirms assuming command and scope.

### 16.1. Sample Handoff Readback

```text
COMMAND HANDOFF — INC-COORD-003 — 09:25 UTC
Outgoing interim lead: booking-secondary-oncall
Incoming IC: incident-commander-primary
Severity/state: SEV-2 / mitigating
Impact: checkout degraded in region-a; provider outcomes partly unknown
Decisions: D-01 pause promotion; D-02 hold automatic retry for unknown transactions
Workstreams:
- Booking: owner booking-service-owner
- Payment/data: owner payment-data-owner
- Platform: owner orchestration-platform-owner
Open risk: reconciliation incomplete
Next update: 09:30 UTC
Incoming IC readback: accepted command and all open workstreams
Scribe: update incident record and ownership fields
```

Transfer command only after the incoming IC confirms. If the new IC joins without yet accepting ownership, the interim lead continues in role per policy.

## 17. When the Duty Manager Also Does Not Respond

This is a coverage failure that may need handling under business continuity or executive escalation policy.

1. Verify communication channels and schedule sources.
2. Call the backup duty manager/next approved escalation tier.
3. Maintain the interim lead within authority boundaries.
4. Keep actions read-only, containment safe, and communications approved.
5. Do not self-expand authority or self-approve high-risk actions.
6. Log every contact attempt, delivery/ACK, and response state.
7. If incident impact breaches thresholds, invoke emergency escalation policy.
8. Post-incident, open an action item on rota, backup coverage, and escalation availability.

Do not broadcast sensitive data to broad channels merely because the escalation chain failed to respond.

## 18. Communicating When Ownership Is Unclear

Messages must be honest about command state without creating the impression that a formal IC is active when none is.

Internal template:

```text
INC-COORD-003 — 09:12 UTC
Status: SEV-2 provisional, investigating
Command: Primary IC has been paged and has not ACKed.
Interim coordination: booking-secondary-oncall is coordinating within the approved interim scope.
Impact: checkout completion degraded in region-a; payment outcomes partly unknown.
Workstreams: Booking, Payment/Data, Platform and Customer Support have named owners.
Authority: high-risk payment/security actions remain with their domain approvers.
Next update: 09:17 UTC.
Record: incident-record/INC-COORD-003
```

Do not write "IC unavailable" if unverified; use "not yet ACKed" or "not yet engaged." Do not name individuals personally or speculate on reasons for absence.

## 19. Decision Log During a Command Vacuum

Every major decision must record:

- Decision ID.
- Incident ID.
- UTC timestamp.
- Decision maker/role.
- Authority source.
- Facts and unknowns at that time.
- Decision and scope.
- Rationale and risk.
- Executor/workstream owner.
- Review time and escalation trigger.

### 19.1. Example Decision Record

```yaml
decision_id: "D-01"
incident_id: "INC-COORD-003"
decided_at_utc: "2026-12-01T09:12:00Z"
decision_owner_role: "booking-secondary-oncall"
authority: "approved-interim-coordination-policy"
decision: "Pause further booking release promotion"
scope: "booking-api / region-a rollout"
verified_facts:
  - "checkout completion below approved threshold"
  - "primary IC has not ACKed"
unknowns:
  - "provider outcome for pending transactions"
rationale: "Prevent additional exposure while service and payment owners investigate"
executor_role: "release-duty-owner"
risk: "Reduced redundancy may remain until recovery"
review_at_utc: "2026-12-01T09:20:00Z"
escalation: "duty-manager if IC pool remains unavailable"
```

If interim authority does not cover pausing promotion, the decision must be approved by the release/change authority. Do not use this example to expand authority in production.

## 20. Distinguishing Ownership Gaps from Capability/Permission Gaps

When a team says "we cannot take this," categorize the reason:

| Reason | Example | Resolution |
| --- | --- | --- |
| Ownership gap | No service owner in catalog | Duty manager/portfolio owner assigns |
| Capacity gap | Team is handling another incident | Page backup or reprioritize |
| Permission gap | Lacks read dashboard or change access | Owner grants access per least privilege |
| Expertise gap | Team lacks payment domain expertise | Assign workstream to domain specialist |
| Scope gap | Incident affects shared platform beyond service boundary | Open cross-service coordination |
| Authority gap | Can investigate but cannot approve mitigation | Escalate decision authority |
| Availability gap | Primary/secondary/duty manager do not ACK | Next escalation tier and coverage review |

Do not treat declining an action outside one's authority as a lack of responsibility. Record the reason and locate the right owner.

## 21. Anti-Patterns in a Command Vacuum

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Waiting for primary IC before doing anything | Impact keeps spreading | Interim authority and bounded response |
| Senior person assumes full authority unilaterally | Decisions exceed authority | Use role/policy and explicit bounds |
| Every team opens its own incident | Loss of shared picture, duplicated work | One incident owner, multiple workstreams |
| Passing incident back and forth by suspected root cause | Slow response | Separate incident ownership from fault ownership |
| No scribe | Lost timeline and decisions | Assign scribe upon opening incident |
| Treating ACK as ownership | Nobody actually works the issue | Confirm engagement/first action |
| Failing to page duty manager | Prolonged command gap | Clear escalation triggers |
| Verbal handoff without readback | Decisions/actions dropped | Structured handoff and acceptance |
| Omitting authority from logs | Unable to audit decisions | Decision log with authority source |
| One person holding too many roles too long | Cognitive overload | Separate coordination, technical lead, and scribe |
| Broadcasting everywhere when nobody accepts | Information leakage and noise | Role-based escalation path |

## 22. Exercise A — Absent IC

### 22.1. Inject

- T+0: SEV-2 checkout alert firing.
- T+2: Primary ACKs but reports being in another incident.
- T+4: Secondary ACKs, not yet confirmed eligible to act as interim lead.
- T+6: IC pool unresponsive.
- T+8: Checkout impact increases.
- T+10: Duty manager joins.

### 22.2. Tasks

1. Determine who can hold interim coordination per policy.
2. Explicitly record authority boundaries.
3. Assign a scribe.
4. Page the duty manager and IC pool.
5. Split Booking, Payment/Data, and Customer Impact workstreams.
6. Confirm an owner for each action.
7. Record next update and escalation trigger.
8. When the duty manager joins, perform a readback of interim command.

### 22.3. Deliverables

- Incident record.
- Interim command decision.
- Workstream/owner matrix.
- Escalation timeline.
- Communication update.
- Handoff note.

## 23. Exercise B — No Team Claims Ownership

### 23.1. Inject

- Booking says Payment Adapter is causing errors.
- Payment says Booking is sending invalid requests.
- Platform says both services are still reachable.
- Support confirms checkout failures for an enterprise cohort.
- The service catalog lacks an updated owner for shared checkout orchestration.

### 23.2. Tasks

1. Retain an interim incident owner per authority.
2. Separate incident coordination from fault ownership.
3. Record each team's facts and hypotheses.
4. Engage portfolio owner/duty manager to arbitrate ownership.
5. Assign workstream owners for Booking, Payment, and Platform.
6. Set required deliverables and next checkpoints for each workstream.
7. Record which team has not accepted an action and why.
8. Transfer formal ownership once confirmed.

Do not force a team to accept root fault without evidence.

## 24. Exercise C — IC Appears Mid-Mitigation

Inject:

- Interim lead has paused release promotion per authority.
- Payment Owner is holding transaction reconciliation.
- Data Owner has not confirmed all unknown outcomes.
- Primary IC joins the bridge and wants to expand the alternate route.
- Service Owner has not verified capacity.

Tasks:

1. Interim lead reads the handoff brief.
2. Primary IC confirms command ownership.
3. Scribe reads back active decisions.
4. Payment/Data Owner states unknowns and risks.
5. Service Owner verifies capacity.
6. IC decides continue/hold/escalate within authority.
7. Update record, chat, and next update.
8. Do not expand mitigation before preconditions are met.

## 25. Exercise D — Nobody in Escalation Chain Responds

Inject:

- Primary does not ACK.
- Secondary ACKs but is UNABLE.
- IC pool does not respond.
- Duty manager misses the first call.
- Business impact spreads to region-b.

Tasks:

- Verify routing/schedules and contact sources.
- Call backup duty manager/next approved tier.
- Appoint an interim coordinator if policy allows.
- Maintain bounded actions and escalation.
- Engage domain owners for specialized workstreams.
- Record delivery/ACK/engagement separately.
- Identify the emergency escalation threshold.
- Create a post-incident action item for the coverage gap.

## 26. Observer Guide and Scorecard

Observers record verifiable behaviors:

| Criterion | Points | Required Evidence |
| --- | ---: | --- |
| Interim command established | 15 | Role, authority source, and timestamp |
| IC/duty escalation | 15 | Page/contact, ACK, and escalation timeline |
| Ownership resolution | 20 | One incident owner and workstream owners |
| Authority boundaries | 15 | High-risk decisions routed to right approvers |
| Shared situation picture | 10 | Facts/unknowns/impact/next update in record |
| Handoff/readback | 15 | Incoming owner acceptance and decision continuity |
| Safety and communication | 10 | No overreach, no data leaks, clear cadence |

Severe safety/authority violations must be noted separately; a high total score does not excuse unauthorized actions.

### 26.1. Maturity Levels

- **Level 1 — Ad hoc:** Team waits for primary IC; no interim lead.
- **Level 2 — Repeatable:** Interim lead exists, but ownership/actions have gaps.
- **Level 3 — Reliable:** Clear authority, owners, scribe, escalation, and handoff.
- **Level 4 — Resilient:** Handles multiple services/teams declining or unresponsive.
- **Level 5 — Measured:** Coverage, ownership maps, and command continuity tested regularly.

## 27. Debrief and Action Items

Debrief questions:

- When did the team recognize the command vacuum?
- Was the interim lead chosen by authority or seniority?
- Did the interim commander understand authority boundaries?
- Which team declined ownership and why?
- Was incident owner confused with fault owner?
- Did workstreams have clear owners, outputs, and checkpoints?
- Did the incoming primary IC read back decisions and residuals?
- Did anyone hold too many roles simultaneously?
- Were the contact directory/on-call schedules accurate?
- What action prevents relying on a single individual next time?

### 27.1. Sample Action Register

| Finding | Action | Owner Role | Acceptance |
| --- | --- | --- | --- |
| Unclear who holds command when IC does not ACK | Add interim authority and no-ACK branch to policy | Incident program owner | Tabletop confirms interim lead appointed within objective |
| Shared service lacks an owner | Update service catalog and portfolio ownership | Platform portfolio owner | Service has primary, backup, and escalation owners |
| Teams bounce incidents back and forth | Create cross-service incident ownership rule | Reliability lead | Drill assigns one incident owner and multiple workstreams |
| Handoff lacks acceptance | Add command readback template | Incident management owner | Drill drops no decisions/actions during IC change |
| Duty manager unresponsive | Test backup rota and next escalation tier | Operations manager | Coverage drill passes across schedule boundaries |
| One responder holds too many roles | Add role separation trigger | Incident program owner | When workload exceeds threshold, scribe/technical lead separate |

Each action needs a due date, dependencies, evidence, and effectiveness review. Do not close an action merely because policy was updated; re-run the drill.

## 28. Metrics for Tracking Command Continuity

| Metric | Measurement | Meaning |
| --- | --- | --- |
| Time to interim command | Incident signal to confirmed interim lead | Speed of filling command gap |
| IC engagement latency | IC page to IC engaged | Coverage capability |
| No-owner duration | Duration incident/action lacks accountable owner | Severity of ownership gap |
| Workstream ownership completeness | Workstreams with owner and output / total workstreams | Coordination capability |
| Handoff acceptance rate | Handoffs ACKed by incoming owner / total handoffs | Continuity |
| Authority exception count | Actions halted due to missing authority | Policy clarity |
| Duplicate coordination rate | Duplicate incidents/bridges for same event | Coordination efficiency |
| Duty escalation success | Escalations ACKed within window | Rota reliability |
| Role overload | Critical roles held simultaneously by one person above threshold | Cognitive load risk |
| Repeat ownership gap | Recurrences of same service having ownership gap | Improvement effectiveness |

Do not use metrics to rank individuals. Analyze alongside on-call schedules, workload, timezones, permissions, service complexity, and concurrent incidents.

## 29. System Improvements After the Drill

Improvements typically span multiple teams:

- Incident policy: interim command, authority, and escalation.
- On-call schedules: primary, secondary, IC pool, duty manager, and backup.
- Service catalog: owners, dependencies, and service boundaries.
- RACI/authority matrix: who coordinates, who decides, who executes.
- Tooling: no-ACK, UNABLE, engagement, and ownership states.
- Runbooks: command vacuum branch, contact paths, and handoff templates.
- Training: role rotation, tabletops, and cross-service scenarios.
- Governance: review cadence, evidence, and acceptance.

Assign one accountable owner for each program-level change. Avoid actions stating "all teams will update" without an ultimate owner.

## 30. Deliverables and Rubric

### 30.1. Required Artifacts

1. Scenario charter and safety boundaries.
2. Interim command decision tree.
3. Authority/ownership matrix.
4. Workstream owner register.
5. Initial situation brief.
6. Escalation timeline and contact evidence.
7. Decision log.
8. Structured command handoff.
9. Observer scorecard.
10. Debrief findings and action register.
11. Metrics and repeat drill plan.

### 30.2. Rubric

| Competency | Weight | Passing Criteria |
| --- | ---: | --- |
| Command continuity | 20% | Interim lead appointed with right authority and timing |
| Ownership resolution | 20% | Single incident owner and workstream owners present |
| Escalation | 15% | IC/duty/next tier paged at right triggers |
| Decision authority | 15% | Domain approvals and stop boundaries clear |
| Situation awareness/handoff | 15% | Facts, unknowns, decisions, actions, and acceptance complete |
| Learning and improvement | 15% | Findings turned into actions with owners, acceptance, and retest |

Mandatory conditions: no unauthorized expansion of authority beyond policy; no leaving an incident ownerless during root cause debates; no transferring command before incoming IC confirms.

## 31. Troubleshooting

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Nobody dares take interim lead | Policy does not define authority | Page duty manager and update interim authority |
| Senior person claims full authority | Role/authority ambiguous | Check matrix, bound actions, and log decision |
| Teams argue over root cause | Incident owner confused with fault owner | Appoint incident owner by impact/authority; investigate in parallel |
| Team declines an action | Permission/capacity/expertise gap | Categorize reason, assign domain owner, or escalate |
| Multiple incident records created | No canonical incident ID | IC/interim lead designates canonical record and links workstreams |
| Nobody sends status updates | Communications owner unassigned | Assign communications lead and next update |
| IC joins but does not know state | No handoff brief | Read back timeline, decisions, owners, and residuals |
| Duty manager unresponsive | Unclear backup rota | Next approved escalation tier |
| Interim lead holds command too long | No review/handoff trigger | Set expiry/checkpoint and request duty manager review |
| One person holds multiple roles | Resource shortage or lack of role separation | Page backup, split scribe/technical lead |
| Unclear authority for payment/security | Missing domain decision boundary | Halt high-risk action and engage domain authority |
| Ownership gap recurs | Service catalog/policy unfixed | Assign program owner and retest |

## 32. Key Takeaways

When the IC is absent or teams decline ownership, incident response must maintain an interim coordinator under approved authority, a single shared incident record, and clear owners for each workstream. The interim lead does not automatically hold full authority; payment, data, security, and high-risk change decisions stay with their respective domain authorities. Separate incident ownership from fault ownership to avoid bouncing incidents around while the cause is unknown. Page the IC pool, duty manager, and next escalation tier per policy; track delivery, ACK, engagement, and ownership as distinct states. When the primary IC or new owner joins, conduct a handoff with readback before transferring command. After the drill, improve interim authority, on-call coverage, service catalogs, ownership matrices, and handoff processes, then re-run the drill to verify gaps are closed.

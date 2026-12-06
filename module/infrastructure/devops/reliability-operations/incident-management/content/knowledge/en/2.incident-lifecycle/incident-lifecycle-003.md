# Designing Incident States and Transition Conditions

Imagine a payment incident: transaction failure rate spikes, the on-call team rolls back the deployment, and the error chart quickly turns green again. If the incident management system automatically transitions immediately to **Resolved**, coordinators may stop watching even while thousands of transactions remain stuck in the processing queue. Conversely, if the ticket stays in **Investigating** throughout the entire response, related teams cannot tell when mitigation has taken effect, when stability monitoring is underway, or when closure is safe.

Within the **Incident Lifecycle** topic of the **DEVOPS_INCIDENT_MANAGEMENT** module, state design is not just naming columns on a workboard. It is how operational decisions—detection, impact severity triage, Incident Command organization, investigation, mitigation, recovery verification, and incident closure—are translated into **state transitions with explicit conditions, verifiable evidence, and clear accountability**. Emergency communication, blameless postmortems, runbook improvements, and response drills also rely on those decisions.

**Learning objectives**

After this lesson, you can design a minimal state machine for incidents; define entry and exit conditions for each state; assign transition permissions; handle recurrences, false alerts, and duplicates; and record an auditable history. You can also evaluate an existing workflow using four questions: **what does the state describe, who is allowed to change it, based on what evidence, and what are the side effects of changing it?**

## 1. What Should an "Incident State" Represent?

An incident state describes **the current position of response coordination**, not a single health metric of a technical component. For example:

| Dimension | Question Answered | Example Values |
|---|---|---|
| **Incident workflow state** | Which decision step is the response team currently in? | `RESPONDING`, `MONITORING`, `RESOLVED`. |
| **Severity** | How severe is the incident and what mobilization level is needed? | SEV1, SEV2, SEV3. |
| **User impact** | To what extent are users currently affected? | 20% checkout errors; impact reduced to 0.4%. |
| **Technical hypothesis** | What might be causing the fault? | Newly deployed routing path shows timeout signals. |
| **Customer communication** | What updates have users received? | Investigating, Identified, Monitoring, Resolved on the status page. |
| **Follow-up** | Where do long-term remediation tasks stand? | Postmortem being drafted; runbook being updated. |

Do not collapse multiple dimensions into one field like `SEV1_MITIGATED_WAITING_CUSTOMER_UPDATE`. Doing so multiplies states rapidly, hinders automation, and blurs meaning. A **SEV1 incident can still be in MONITORING**; a **RESOLVED incident can still have incomplete postmortem actions**. Separate dimensions should be stored independently and linked within the same record.

**Modeling principle:** states represent **process commitments/checkpoints**; activities like "reading logs," "running rollback," or "waiting for an owner" are usually **actions or tasks**, not new workflow states.

### Attributes of a Useful State

Each state should have four complete elements:

1. **Operational meaning**: reading the name tells the team what they must do and what is not yet confirmed.
2. **Entry criteria**: what has been confirmed or decided to transition into this state.
3. **Exit criteria**: what evidence allows moving to the next step or returning to active response.
4. **Accountability and side effects**: who is authorized to transition, what must be recorded, and who must be notified.

If two states share the same entry/exit conditions and accountability, consider merging them. If a state has no clear ending condition, fix its criteria instead of adding endless "in progress" labels.

## 2. Choosing a Minimal State Set

A reference model for production operations:

| State | Meaning | What Must **Not** Be Concluded Yet |
|---|---|---|
| **DECLARED** – incident declared | Impact or risk is sufficient to activate the process; the incident has an ID, provisional severity, and owner. | Root cause need not be known; cannot yet claim recovery. |
| **RESPONDING** – active response | Incident Command is coordinating investigation and mitigation actions; plan, owners, and update cadence exist. | Completing a rollback or deployment does not mean mitigation succeeded. |
| **MONITORING** – verifying recovery | Impact has dropped to a level permitting observation; the team is verifying stability, business flows, and lingering consequences. | Alerts clearing does not equal full recovery. |
| **RESOLVED** – recovery confirmed | Recovery criteria are satisfied with supporting evidence and formal confirmation. | Does not mean the postmortem is finished or all long-term fixes are deployed. |
| **CLOSED** – coordination closed | Documentation, communications, and handoff of remaining tasks are complete; emergency coordination ends. | Does not mean the underlying root cause is permanently fixed. |
| **CANCELLED** – invalid declaration cancelled | The record is confirmed as a false positive, accidental creation, or duplicate, with reason and links recorded. | Not a shortcut to "quickly close" an incident that **had real impact**. |

**Pre-declaration detection/triage** can live in the alert or operational event stream rather than as a formal incident. Some organizations add `SUSPECTED` or `TRIAGING` in the same tool; that makes sense if triage activity requires auditing. However, make clear it is a **pre-declaration state** and do not count it as `DECLARED` in incident declaration KPIs.

**DECLARED can be very brief.** The responder confirms roles and transitions immediately to `RESPONDING`. Do not put long mandatory forms in the way of declaring; mark unknown fields as "unknown" and update them later.

### Concurrent Activities

During `RESPONDING`, one engineer inspects logs, another rolls back, the Communications Lead updates customers, and the Scribe captures the timeline. Turning each activity into a state forces the team to pick a single label while parallel work runs. An effective model keeps **one state for the checkpoint** and uses an **action log/task list** for concurrent work.

During `MONITORING`, root-cause investigation can still continue; this state merely indicates **recovery criteria are being verified**, not that engineering has stopped working.

## 3. State Transition Diagram

```mermaid
flowchart TD
    S["Alert / report / observation"] --> T{"Meets declaration criteria?"}
    T -->|"No"| N["Log event, triage, and watch"]
    N --> S
    T -->|"Yes"| D["DECLARED"]
    D -->|"Assign coordination, begin response"| R["RESPONDING"]
    D -->|"Proven invalid declaration"| X["CANCELLED"]
    R -->|"Impact reduced with evidence"| M["MONITORING"]
    M -->|"Recurrence or monitoring conditions lost"| R
    M -->|"Recovery verification criteria met"| V["RESOLVED"]
    V -->|"Recurrence before closure"| R
    V -->|"Communicated and handed off"| C["CLOSED"]
    C -->|"New impact after closure"| L["New linked incident"]
```

The diagram shows the **default flow**. If an incident is declared after impact has already self-resolved, the organization may allow a shortcut `DECLARED → MONITORING` with rationale and evidence. Do not rigidly force clicks through states that contradict reality. Conversely, **shortcuts to RESOLVED/CLOSED** need strict controls because they easily skip verifying lingering impact.

Transitions should be treated as **events with timestamps and conditions**; dragging a ticket column alone is not evidence that the conditions were satisfied.

## 4. Building a Transition Policy Table

In design, each transition can be described by a rule tuple:

`(from_state, to_state, trigger, guards, actor, evidence, side_effects)`

- **Trigger**: event or request initiating a transition, e.g., "IC requests entering monitoring."
- **Guards (blocking conditions)**: predicates that must hold **before** transitioning; without evidence, the transition is rejected.
- **Actor/authority**: person or system authorized to make the decision.
- **Evidence**: metrics, artifacts, or confirmations proving the guard is satisfied.
- **Side effects**: accompanying actions such as timeline entries, team notifications, opening checklists, and updating on-call cadence.

### Reference Transition Table

| Transition | Trigger | Required Conditions | Decision Maker / Output |
|---|---|---|---|
| **Event → DECLARED** | Impact/threat crosses threshold, needs coordinated response. | Known impact description, provisional severity, assigned owner; root cause not required. | Authorized on-call or automated declaration rule; creates ID, channel, timestamp. |
| **DECLARED → RESPONDING** | Active coordination begins. | IC (or acting IC) assigned, relevant Technical Lead/SME, priorities, and update cadence. | IC confirms owners and first action plan. |
| **DECLARED → CANCELLED** | Verified invalid incident declaration or duplicate record. | Reason and evidence; if duplicate, link to canonical record; no real impact concealed. | IC/authorized person cancels; preserves history and notifies signal recipients. |
| **RESPONDING → MONITORING** | Mitigation action shows verified effect. | Impact metrics improved substantially; immediate risk controlled; observation plan and recovery criteria exist. | IC based on Technical Lead verification; logs timestamp and dashboard. |
| **MONITORING → RESPONDING** | Error recurs, impact spreads, or uncontrolled risk appears. | Evidence violating monitoring criteria or critical business conditions. | IC reactivates response; updates severity and notices if needed. |
| **MONITORING → RESOLVED** | Recovery verification complete. | SLIs/business flows within thresholds, stable across duration, backlog/data checked or appropriately handled; stakeholders confirm. | IC decides; records evidence, recovery timestamp, and scope. |
| **RESOLVED → RESPONDING** | Recurrence before closure. | New impact from the same episode within the managed incident's scope. | IC logs recurrence event and restarts coordination. |
| **RESOLVED → CLOSED** | Closure steps completed. | Recovery notice sent, timeline updated, postmortem/follow-up assigned, emergency coordination no longer needed. | IC or authorized person closes; records owners and due dates for open work. |
| **CLOSED → new linked incident** | Impact returns after closure. | Confirmed as a new impact event per internal rules. | Creates new ID, links to prior incident, opens new declaration flow. |

**Thresholds and durations in guards are service policies, not universal constants.** For example, checkout might require 15 minutes of stability and transaction reconciliation; an hourly batch system requires observation across a representative processing cycle. Place these conditions in runbooks tied to SLOs and risk levels.

### Not Every Transition Needs to Wait for the Tool

During a SEV1, the IC might decide on the bridge call: "Moving to MONITORING as of 10:05, please verify the backlog." If the incident tracking tool is down, the Scribe can record the decision in the primary fallback channel and sync later. Separate **when the decision took effect** from **when the data was synced** to avoid skewing reports.

## 5. Defining Guards to Prevent Wrong Transitions

Good guards must be **observable, verifiable, and tied to impact**. Avoid writing "everyone feels it's fine" or "no red alerts seen" because they are hard to verify.

### 5.1. Guard: From RESPONDING to MONITORING

Illustrative policy for checkout:

- Rollback, feature-flag disablement, or traffic reroute completed without introducing obvious secondary faults.
- Checkout transaction success rate **improved sustainably** compared to the incident peak; error rate and latency are no longer severely disruptive.
- Background processing metrics are not degrading further; any remaining backlog is **draining and has an assigned owner**.
- An **observation window**, metric set, end-to-end checks, and verification owner are defined.
- The Communications Lead knows the state is under observation; recovery is not announced before confirmation.

These are conditions to **enter recovery monitoring**, not to claim the issue is resolved. If the backlog continues growing uncontrollably even though API errors stopped, stay in `RESPONDING` and keep mitigating.

### 5.2. Guard: From MONITORING to RESOLVED

This is the **strictest control gate** because many systems reduce paging and publish recovery notices once this state is reached.

| Evidence Group | Mandatory Question | Example Proof |
|---|---|---|
| **SLI/SLO** | Have error rate, latency, and availability returned within acceptable thresholds? | Dashboard and query with explicit scope, resolution, and time window. |
| **Business flow** | Can users actually complete the core task? | End-to-end payment tests, verification of successful transaction totals. |
| **Previously affected scope** | Have all affected regions, tenants, versions, and payment methods been checked? | Breakdown of results across every segment with representative traffic. |
| **Background processing and data** | Are there stuck orders, queued backlogs, duplicate writes, or data discrepancies? | Backlog/lag, dead-letter queue, reconciliation, retry status. |
| **Stability** | Did signals stay compliant throughout the observation window? | E.g., 15–20 minutes, or a full business cycle for low-traffic systems. |
| **Residual impact** | Are any customers or records still affected? | Exception list resolved or covered by a clear follow-up process that no longer breaches recovery criteria. |
| **Confirmation** | Who verified and who owns the decision? | Technical Lead, business representative if needed, IC records the decision. |

**Note:** "There is a follow-up ticket for the remainder" does not automatically legitimize declaring resolved. If user impact persists and exceeds recovery criteria, keep the incident active. Handing off residual work is appropriate only when it **no longer causes operational impact requiring emergency coordination** and has a risk-assessed owner.

### 5.3. Guard: From RESOLVED to CLOSED

Before closing an incident, check:

1. The `RESOLVED` decision has supporting evidence and a recovery timestamp, with no suspected recurrence requiring active incident management.
2. Recovery notice has been sent to parties who received incident notifications per policy; never use `CLOSED` as a substitute for sending the notice.
3. The timeline and key decisions are recorded: who did what, when, and with what outcome.
4. Temporary workarounds are documented alongside residual risks and a removal plan if needed.
5. Postmortem, long-term fixes, and alert/runbook checks have **owners and due dates**—without waiting for all of them to finish.
6. On-call teams and stakeholders know which channel handles issues arising after closure.

A team might hold the postmortem several days after closure. Thus, `postmortem_status` should be **independent** of `incident_state`.

## 6. Invariants: What Must Always Hold Regardless of Transition

Guards answer "is this transition allowed?"; **invariants** are data and process rules that must never be violated:

- **One incident has one current workflow state** at any moment and **one immutable ID** for all systems to reference.
- **Every state change must record timestamp, actor/system, prior/new states, and reason**; historical transitions must never be deleted.
- **Severity is a separate attribute** that can change during `RESPONDING` or `MONITORING`; changing severity does not automatically change workflow state.
- **State and evidence must stay consistent**: a `RESOLVED` incident must have a recovery confirmation decision and matching evidence; `CLOSED` must satisfy closure conditions.
- **Business timestamps and tool-recording timestamps are separate fields when needed**; never overwrite `impact_started_at` with `declared_at`.
- **High-visibility transitions** (declare, recover, recur, close) must trigger corresponding communication cadences and timeline entries.
- **Terminal states must not vanish**: accidental cancellations or duplicate merges still require history and links to the canonical incident.
- **When state is uncertain or recovery criteria are unmet, keep coordination active** and name the owner for the next step.

The model must be **idempotent when re-evaluating the same condition**: for instance, a webhook delivering `resolve` twice must not generate two recovery announcements or two conflicting timestamps.

## 7. Permissions and Accountability on State Transitions

If anyone can flip any state at will, the workflow loses meaning. Yet if only an admin account can declare, responders lose precious minutes. Permissions should match decision type and urgency.

| Role | Appropriate Permissions / Contributions | Boundaries to Clarify |
|---|---|---|
| **On-call** | Receive signals, run initial triage, and **declare immediately** per criteria; can act as interim IC. | Must not delay declaring due to unknown root cause; update owner on handoff. |
| **Incident Commander (IC)** | Decide transitions to `RESPONDING`, `MONITORING`, `RESOLVED`, `CLOSED`; assign roles and communication cadence. | Should not unilaterally validate every metric without domain expertise; rely on technical evidence. |
| **Technical Lead/SME** | Provide metrics, test results, mitigation risk assessments, and technical sign-off for guards. | Should not unilaterally mark `RESOLVED` if policy requires IC confirmation. |
| **Communications Lead** | Coordinate notices on declaration, monitoring, recovery, recurrence; record send timestamps. | Status page updates must not automatically alter workflow state before guards pass. |
| **Scribe** | Record timeline, evidence, sources, and decision history; flag missing information. | Logging an event does not grant authority to approve transitions. |
| **Automation/bot** | Create incidents by rule, request acknowledgments, send notifications, check machine-measurable guards, log events. | Must not auto-mark `RESOLVED` solely because an alert cleared; require proper policy and confirmation. |

For security, data loss, safety, or heavily regulated systems, specialized teams may need to approve high-risk actions or external notices. Even then, emergency declaration authority must remain clear so coordination is never delayed.

**IC handoff** should not invent a new "pending handoff" state: record `commander_changed` as an event with outgoing IC, incoming IC, timestamp, and acknowledgment; the incident remains in its current workflow state.

## 8. Designing Transition Events and Audit History

A reliable state machine stores not only the current value, but also the **chain of decisions**. Smaller systems can use a history table; larger systems can use an event log. Storage mechanisms differ, while the minimum payload remains the same.

### Sample Event for a Transition

```yaml
incident_id: INC-2026-041
event_id: evt-105
event_type: state_transition
from_state: RESPONDING
to_state: MONITORING
effective_at: '2026-12-01T09:29:00+07:00'
recorded_at: '2026-12-01T09:29:08+07:00'
actor: 'On-call-IC'
reason: 'Rollback effective; checkout error rate dropped sharply'
guard_evaluation:
  mitigation_evidence: pass
  monitoring_plan: pass
  recovery_confirmation: not_yet
evidence:
  - 'Checkout SLI dashboard for 09:20-09:29'
  - 'Synthetic transaction check results'
next_review_at: '2026-12-01T09:35:00+07:00'
version_before: 7
version_after: 8
```

This is an **illustrative schema** designed for this lesson, not a built-in configuration of any specific incident tool. In production, evidence links must point to real data with proper access controls, avoiding sensitive customer data in public notices.

### Distinguishing Effective Time from Recorded Time

`effective_at` tells **when the operational decision took effect**; `recorded_at` tells **when the system persisted it**. The two can diverge during phone-bridge responses or incident tool outages. When calculating response durations, apply a consistent convention and flag manual backfills.

Events should use ISO 8601 timestamps with offset or UTC, along with source links. If logs later reveal impact began before declaration, adjust `impact_started_at` via a **reasoned correction event** instead of silently overwriting history. Synchronize system clocks so timeline ordering stays trustworthy.

## 9. Automatable Transition Policies

Policies can be expressed as data so teams can review them consistently, even when implemented across Jira, PagerDuty, ServiceNow, or custom tools. The following is **conceptual YAML**, not runnable directly in those products:

```yaml
incident_workflow:
  initial_state: DECLARED
  terminal_states: [CLOSED, CANCELLED]
  states:
    - DECLARED
    - RESPONDING
    - MONITORING
    - RESOLVED
    - CLOSED
    - CANCELLED

  transitions:
    - name: start_response
      from: DECLARED
      to: RESPONDING
      authorized_roles: [incident_commander]
      require: [commander_assigned, response_channel, next_update_time]

    - name: enter_monitoring
      from: RESPONDING
      to: MONITORING
      authorized_roles: [incident_commander]
      require: [mitigation_effect_verified, monitoring_plan, technical_owner]

    - name: regression
      from: MONITORING
      to: RESPONDING
      authorized_roles: [incident_commander]
      require: [regression_evidence]

    - name: confirm_recovery
      from: MONITORING
      to: RESOLVED
      authorized_roles: [incident_commander]
      require:
        - service_sli_healthy
        - end_to_end_checks_passed
        - affected_segments_verified
        - backlog_and_data_checked
        - observation_window_completed
        - recovery_evidence_recorded

    - name: resume_after_regression
      from: RESOLVED
      to: RESPONDING
      authorized_roles: [incident_commander]
      require: [same_incident_regression_evidence]

    - name: close
      from: RESOLVED
      to: CLOSED
      authorized_roles: [incident_commander]
      require:
        - recovery_communication_done
        - timeline_recorded
        - follow_up_owner_assigned

    - name: cancel_invalid_declaration
      from: DECLARED
      to: CANCELLED
      authorized_roles: [incident_commander]
      require: [no_qualifying_incident, reason_recorded]
```

These guard names must be **defined by concrete conditions** for each service. For instance, `service_sli_healthy` can be evaluated via SLO/SLI tables; `backlog_and_data_checked` requires a business owner if reconciliation applies; `observation_window_completed` must specify duration and reset rules upon recurrence.

### Example Verification Logic Before Resolving

```text
request_transition(incident, target = RESOLVED, actor):
    require incident.state == MONITORING
    require actor.has_role(INCIDENT_COMMANDER)
    require incident.monitoring_since is known
    require stable_window_has_completed(incident.service_policy)
    require all_affected_segments_have_recovery_evidence()
    require business_flow_and_data_checks_pass()
    require no_unmanaged_active_customer_impact()
    require technical_lead_confirmation_is_recorded()

    atomically:
        append_transition_event(
            from = MONITORING, to = RESOLVED, actor, evidence, time
        )
        update_incident_state(RESOLVED)
    emit_recovery_communication_request()
```

This is **illustrative pseudocode**, not production-ready code. "Completed stability window" must be measured over representative traffic. If traffic is very low, add synthetic tests or observe across a full business cycle instead of treating a couple of successful requests as sufficient.

### Avoiding Technical Pitfalls in Automation

- **Race conditions:** two responders trigger different transitions concurrently; use record versioning (optimistic concurrency) or atomic updates to reject transitions based on stale state.
- **Duplicate webhooks:** the system redelivers an event; use `event_id` or idempotency keys so state changes and notifications are not duplicated.
- **Lost notifications:** committing the state change succeeds while sending the notification fails; persist notification outbox jobs and retry in a controlled way instead of dropping history.
- **Insufficient observation data:** metrics look green with only 2 requests; guards should return "insufficient evidence" rather than passing automatically.
- **Auto-closing when an alert clears:** a monitoring rule leaving firing state is a signal for the IC to consider `MONITORING`, not a replacement for business and backlog verification.
- **Overly broad admin permissions:** tool admins may be able to edit state, yet policy should still enforce decision authority, recording actor and reason.

## 10. End-to-End Scenario: Rollback Helps, Then the Incident Recurs

Assume checkout in region A has a ~0.2% baseline error rate. A deployment drives errors to 18%. The on-call team uses the state machine from Section 2 and verification criteria requiring **20 minutes of stability, successful end-to-end transactions, and drained backlog**. Thresholds and durations are illustrative only, not universal defaults.

| Timestamp (UTC+07:00) | Signal or Decision | State After Event | Why Transition / Not Transition |
|---|---|---|---|
| **09:02** | Checkout starts failing. | Undeclared | `impact_started_at` estimated later from log investigation. |
| **09:07** | Monitoring detects rising error rate. | Undeclared | On-call acknowledges and triages. |
| **09:14** | On-call declares SEV2, assigns IC. | **DECLARED** | Impact evidence, ID, and owner established. |
| **09:15** | IC opens bridge, assigns Technical Lead and Communications Lead. | **RESPONDING** | Coordination and update cadence established. |
| **09:25** | Rollback completes; errors drop rapidly, queue backlog still large. | **RESPONDING** | Insufficient evidence of stability; continue watching queue. |
| **09:29** | Errors below monitoring threshold, queue draining, new transactions succeed. | **MONITORING** | Verification plan and owner in place; recovery not yet announced. |
| **09:34** | A dependency fails again, 7% of transactions fail. | **RESPONDING** | Recovery guard violated; IC reopens active response immediately. |
| **09:37** | Circuit breaker tuned and safe retry limits applied. | **RESPONDING** | Verifying effectiveness and checking for side effects. |
| **09:42** | Success rate and latency stabilize, backlog continues draining. | **MONITORING** | Restart 20-minute stability window from 09:42. |
| **10:02** | Full 20 minutes elapsed, end-to-end checks and backlog meet criteria. | **RESOLVED** | IC holds technical sign-off and recovery evidence. |
| **10:10** | Recovery notice sent, postmortem and residual risks handed off. | **CLOSED** | Closure criteria met; long-term items have owners. |

Key takeaways from this example:

- **At 09:25**, the rollout was reverted, but transitioning straight to `RESOLVED` is forbidden: action completion differs from impact resolution.
- **At 09:29**, entering `MONITORING` is justified even with background work left, because user impact dropped and the queue is draining under a plan; it is **not** enough to confirm recovery.
- **At 09:34**, recurrence **invalidates the stability window**. Continuing to count from 09:29 would be wrong.
- **At 10:02**, recovery guards pass based on service quality and business checks; **10:10** closes after communication and handoff.

Using `impact_started_at = 09:02` and `recovered_at = 10:02`, impact-to-recovery duration is **60 minutes**. This is the duration of one specific incident, **not mean MTTR**. Recovery and closure anchors in measurement systems must be defined consistently to compare across incidents.

### Sample Transition Log for the Scenario

```text
09:14  CREATE     -> DECLARED    IC=oncall; SEV2; impact checkout region A
09:15  DECLARED   -> RESPONDING  Bridge opened; TL/Comms assigned
09:29  RESPONDING -> MONITORING  Rollback effective; queue draining
09:34  MONITORING -> RESPONDING  Regression: checkout failures 7%
09:42  RESPONDING -> MONITORING  Stable after circuit breaker
10:02  MONITORING -> RESOLVED    20m stable; E2E+backlog checks passed
10:10  RESOLVED   -> CLOSED      Recovery announced; follow-ups assigned
```

For accurate analysis, these entries should also include **date, timezone, actor, evidence links, version, and recorded time**. The scenario shortens them for readability.

## 11. Edge Cases to Design For Upfront

### 11.1. False Positives, Duplicates, and Cancelled Declarations

**False positive** means a signal does not reflect a declarable incident. If already `DECLARED`, transition to `CANCELLED` with reason and evidence. Cancelling **must not delete** the timeline.

**Duplicate** means two incident records describe the same real incident. Pick one canonical record, link the duplicate, and record the cancel/merge reason. Never label a real incident as "false positive" merely because a duplicate record was created.

**An incident that truly had impact** but self-recovered before the team could act is not a false positive. It still requires recording the impact, verifying stability, and closing per policy (potentially using an approved fast-track path).

### 11.2. Incident Ended Before Declaration

For example, a batch job corrupts data at 02:00 and stops on its own at 02:10, yet the team only discovers it via reconciliation at 09:00. Upon declaring at 09:15, a long `RESPONDING` phase for active mitigation may not be needed; **you must still assess data impact, remediate corrupted records, and confirm recovery**. If allowing a shortcut `DECLARED → MONITORING`, document the reason and verification owner. Never shift `impact_started_at` to declaration time just to keep state timestamps tidy.

### 11.3. Recurrence After RESOLVED or CLOSED

- While still `RESOLVED` and awaiting closure, **recurrence of the same wave** can usually transition `RESOLVED → RESPONDING` with an event explaining why it reopened.
- Once `CLOSED`, it is usually best to create a **new linked incident** for a new impact wave, preserving duration reporting on the prior incident.
- Some organizations allow **reopening CLOSED** within a short window due to tooling or specific policies. If used, document guards, actor, reason, history event, and KPI recalculation rules.

Never silently flip `CLOSED` back to `RESPONDING` and erase the trail: users may already have received a recovery notice and need an update about the recurrence.

### 11.4. Partial or Multi-Region Recovery

One region may recover while another still fails. If one incident covers both, **do not transition globally to RESOLVED** while any branch violates impact criteria. Stay in `RESPONDING` or `MONITORING` according to overall risk, while tracking recovery status **per region/tenant/business flow**.

If two impact groups clearly have independent causes or remediation schedules, split into linked incidents per policy. Splitting must preserve timelines and avoid "closing via split" to hide remaining impact.

### 11.5. Preventive Incidents and Drills

Canaries alerting before users are affected can create preventive events or near misses. Systems should have an `incident_kind` field (e.g., `production`, `preventive`, `exercise`) independent of workflow state so drill data does not distort production metrics. During Incident Command drills, test returning to `RESPONDING`, notification failures, and IC handoffs against prepared scenarios.

### 11.6. Incident Management Tool Outage

When the incident tracking tool fails, the IC must keep coordinating over a fallback channel; log decisions and reconcilable timestamps and sync afterward. A state machine is a **decision rule**, not strictly dependent on one UI. Runbooks should specify the fallback log location, who backfills updates, and how duplicates are reconciled once the tool recovers.

## 12. Linking Coordination States to Communications

Workflow states and status page states may share similar names yet **are not identical**. A status page may display `Investigating → Identified → Monitoring → Resolved`, while internal workflows use `DECLARED → RESPONDING → MONITORING → RESOLVED → CLOSED`.

| Internal Workflow | Appropriate Message | Notes |
|---|---|---|
| `DECLARED` | "We are investigating impact to..." | State known scope and next update time early; do not conclude root cause yet. |
| `RESPONDING` | "Engineering is applying a mitigation..." | Update impact level and next step; severity changes must reach the right audience. |
| `MONITORING` | "Metrics have improved; we are monitoring and verifying..." | Do not write "fully restored" if backlog/data checks remain. |
| `RESOLVED` | "The service is confirmed recovered as of..." | State timestamp, scope, residual impact, and how to contact support if needed. |
| `CLOSED` | Usually an internal operational update. | External update unnecessary if recovery was already thoroughly communicated. |
| `CANCELLED` | Correct/update previously sent notices if applicable. | Never silently delete an incident notice that was already sent. |

Trigger reminders for the Communications Lead on state transitions, while still verifying outgoing copy against policy. In particular, **moving from MONITORING back to RESPONDING** is a critical event that may require an immediate recurrence notice rather than waiting for the regular update cadence.

## 13. Turning the Model into Runbooks and Testing with Drills

A state machine only helps if responders can execute it under pressure. Every runbook should concisely answer:

1. **When to declare?** Impact thresholds, on-call authority, how to create an incident, and escalation if the IC is unreachable.
2. **When to enter RESPONDING?** How to assign roles, coordination channel, mitigation plan, and update cadence.
3. **When to enter MONITORING?** Which metrics prove reduced impact; how to check lingering consequences; who monitors and for how long.
4. **When to mark RESOLVED?** Recovery criteria across SLIs/business flows/scope; stability window; confirmer; evidence links.
5. **When to mark CLOSED?** Notices, timeline, follow-ups with owners/deadlines, support handoff.
6. **What if recovery fails?** Signs of recurrence, how to return to RESPONDING, resetting the monitoring window, and stakeholder notices.
7. **What if tooling fails?** Fallback channels, where to log events, and post-recovery sync process.

### State Machine Test Scenarios

| Drill Scenario | Expected Workflow Behavior |
|---|---|
| Real alert, IC does not yet know root cause. | Allow `DECLARED`; do not block for missing root cause. |
| Rollback completes, yet 5xx stays high. | Reject `RESPONDING → MONITORING`. |
| Alerts clear, yet background transactions remain unprocessed. | Reject `MONITORING → RESOLVED` if business criteria still fail. |
| Telemetry drops out, recovery uncertain. | Guard returns "insufficient evidence"; require checking alternate sources. |
| Errors return mid-observation window. | `MONITORING → RESPONDING`, log recurrence, update comms, reset window. |
| Two ICs attempt concurrent transitions. | Only one valid transition commits; the other must re-read current state. |
| Bot delivers identical `resolve` event twice. | Single state change, single recovery notice; no duplicate events. |
| Duplicate records for the same incident. | Link to canonical record, cancel duplicate with reason, keep timeline intact. |
| Postmortem unfinished while service has recovered. | Allow `CLOSED` once follow-ups have owners/deadlines per policy. |
| Issue recurs after CLOSED. | Open a new linked incident or follow defined reopen mechanism, preserving history. |

During drills, assign an observer to record **which state was requested, which guard was missing, who confirmed, and transition times**. That provides concrete data to refine runbooks, monitoring, and permissions rather than relying on a vague sense that "the drill went fine."

## 14. Pre-Rollout Design Checklist

- [ ] Every state has an operational meaning, entry/exit criteria, and one clear decision owner.
- [ ] Severity, impact level, communication state, and postmortem status are stored separately from `incident_state`.
- [ ] Declaration rules enable fast mobilization even without knowing root cause.
- [ ] All critical transitions have measurable guards or human-verified evidence.
- [ ] `MONITORING → RESOLVED` evaluates SLIs, business flows, backlog/data, blast radius, and stability.
- [ ] A path back to `RESPONDING` exists on recurrence, with explicit rules for resetting observation windows.
- [ ] Policies exist for false positives, duplicates, recovery before detection, multi-region impact, and post-closure recurrence.
- [ ] Transition permissions, evidence sources, timestamps, event history, and concurrency controls are implemented.
- [ ] State transitions trigger appropriate communication cadences; internal declaration is distinct from status page updates.
- [ ] Closure requires timeline, notices, and follow-ups with owners, without requiring all long-term fixes to be complete.
- [ ] Runbooks include fallback channels when incident tooling is unavailable.
- [ ] Practiced at least one successful recovery path and one recurrence path in drills, verifying accurate system logging.

**Key takeaway:** An incident state machine is an operational contract between on-call responders, the Incident Commander, engineering teams, and communications. **States** represent current decisions; **guards** demand evidence before decisions are accepted; **event logs** enable post-hoc verification. A well-designed workflow lets teams move fast amid uncertainty, verify carefully before declaring recovery, and maintain clear accountability after incident closure.

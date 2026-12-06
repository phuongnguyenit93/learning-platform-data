# Distinguishing Investigating, Identified, Mitigating, and Monitoring

During a production incident, the following four updates carry very different meanings:

> "We are investigating checkout errors."  
> "We have identified the faulty component."  
> "We are applying a mitigation to reduce impact."  
> "Checkout success rate has improved; we are monitoring stability."

The first describes **the discovery process**; the second describes **what is known with evidence**; the third states **an impact-reduction action**; the fourth indicates **improvement has occurred while recovery is still being verified**. Mixing them up can cause operations teams to delay a rollback while hunting for an "exact root cause," or announce the incident over while the order queue is still growing.

This lesson belongs to the **Incident Lifecycle** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. Using states accurately helps teams manage incidents from detection, impact severity triage, and Incident Command organization through investigation, mitigation, and recovery confirmation. It also underpins emergency communications, blameless postmortems, runbook improvements, and response drills.

**Objectives:** After this lesson, you can clearly define the four states, determine the evidence needed to transition between them, record timelines and decision accountability, handle parallel investigation and mitigation or recurrences, and write updates without overstating certainty beyond available data.

## 1. Four Labels Answering Four Questions

| State | Core Question | What Can Be Stated | What Must Not Be Stated Yet |
|---|---|---|---|
| **Investigating** | What is happening, who is affected, what are possible causes? | Verifying the incident, impact, and hypotheses. | Not necessarily knowing the faulty component or fix. |
| **Identified** | Which problem or failure mechanism has the team localized? | Reliable evidence points to a specific component or failure path. | Does not mean it is fixed, impact is reduced, or full root cause is proven. |
| **Mitigating** | What action is the team executing to reduce impact? | A response plan and action are actively running or being verified. | Completing an operation does not guarantee user-facing improvement. |
| **Monitoring** | Following improvement, is the system stable and fully recovered? | Impact is reduced/controlled enough to enter criteria-based observation. | Cannot declare final recovery until all criteria are verified. |

These labels are **response activity states**. They are not severity levels (SEV1, SEV2), not Kubernetes container states, and not substitutes for actual business health. A SEV1 incident can be in Monitoring, while severity is reassessed solely on impact and operational policy.

Many status pages only expose **Investigating → Identified → Monitoring → Resolved**. An internal workflow can add **Mitigating** to track active interventions. No single label set fits every organization: what matters are **meaning, transition conditions, decision makers, supporting data, and corresponding messaging**.

### "Identified" Does Not Mean "Resolved"

Suppose traces show checkout errors appear only on calls to payment gateway X through a newly deployed routing version. The team has **localized the problem**; they may still not know why connections to gateway X are timing out (pool limits, retries, vendor outage, or a rare production condition).

At that point you can say: **"Isolated errors to the new payment routing path; verifying the timeout mechanism."** Do not say: **"Full root cause confirmed"** without proof. Root cause is often clarified or refined during post-incident analysis.

## 2. Separating Knowledge Progress from Intervention Progress

Investigation and mitigation can proceed **concurrently**. The two-dimensional matrix below helps avoid broken state-machine designs:

| Level of Knowledge | No Action Running Yet | Action Currently Running |
|---|---|---|
| **No reliable cause identified yet** | Gather logs, traces, SLIs, and scope impact: Investigating. | Safe rollback, disable feature flag, fail over based on strong hypothesis: Mitigating while still investigating. |
| **Problem localized** | Faulty dependency known while waiting for a safe failover mechanism: Identified. | Faulty path known, applying circuit breaker or region shift: Mitigating while retaining identified status. |

Therefore, **never force every incident to step linearly through all four states**. When tooling allows only one workflow label at a time, store certainty level and active work as separate attributes:

~~~yaml
workflow_state: MITIGATING
cause_status: SUSPECTED  # UNKNOWN, SUSPECTED, LOCALIZED, CONFIRMED
current_hypothesis: 'New routing branch causes timeouts'
active_action: 'Disable feature flag checkout-routing-v2'
action_effect: NOT_YET_VERIFIED
~~~

This is an **illustrative data model**. It lets teams accurately report that they are taking action while the cause remains a hypothesis. For public tools offering only Investigating, Identified, Monitoring, and Resolved, update text can still note "applying mitigation" without inventing a new public state.

## 3. Investigating

### 3.1. Entry Criteria

Use Investigating when an alert, customer ticket, or anomalous observation warrants investigation, yet **no reliable conclusion exists about the nature or source path of the fault**. This may also be the immediate state upon declaring an incident.

For example, payment failure rate jumps from a 0.2% baseline to 18%; it is unclear whether the bug lies in the application, payment gateway, or input data. The IC can declare SEV2 and mobilize on-call teams right away without knowing root cause.

Do not wait to pinpoint the cause before organizing Incident Command. If impact is serious, role assignment and communication must start alongside investigation.

### 3.2. Required Activities

| Activity | Evidence and Output |
|---|---|
| Verify impact | Error rate, latency, incomplete user flows, support reports; rule out false positives. |
| Scope | Affected services, regions, tenants, versions, and business flows; estimated start time. |
| Triage severity | Provisional severity based on impact, data risk, and workaround availability. |
| Form hypotheses | Correlate recent changes, logs, traces, dependencies, and transaction results; tag certainty. |
| Coordinate | Incident ID, IC, Technical Lead, Communications Lead, primary channel, and update cadence. |
| Propose mitigation | Identify safe measures, success criteria, owner, and rollback path. |

**Exit criteria:** sufficient evidence to localize the issue → Identified; or an immediate impact-reduction measure ready to run → Mitigating. If the signal is not an incident, cancel the declaration per policy, record the reason, and keep history. If impact disappears on its own, still verify business flows and stability before declaring recovery.

### 3.3. Sample Update

> **09:08 — Investigating.** We are investigating payment errors affecting a subset of users in region A since approximately 09:02. Engineering is verifying scope and checking dependencies. Root cause is not yet confirmed. Next update at 09:20.

Never write "the database is broken" when you only see elevated database CPU. Mark it as a **hypothesis**, not a verified conclusion.

## 4. Identified

### 4.1. How Much Needs to Be Identified?

An appropriate definition during rapid response is: **sufficiently reliable evidence pinpointing the component, path, or mechanism causing impact to guide the next action**. Exact standards belong in the organization's runbook.

| Knowledge Level | Example | Enough for Identified? |
|---|---|---|
| **Suspected** | A deploy happened at 08:55; errors started at 09:02. | Insufficient if based solely on timing correlation. |
| **Localized with verification** | Traces and tests show timeouts concentrated on the new path to gateway X. | Usually sufficient if defined as "localized." |
| **Confirmed root cause** | Reproduced connection-pool and retry saturation conditions, ruling out competing hypotheses. | Deeper level, often finalized only in the postmortem. |

Teams can use Identified before knowing the full root cause, **provided the notice accurately states what has been localized**. If organizational policy demands confirmed root cause before using this label, document that rule explicitly while still allowing early safe mitigation.

### 4.2. Conditions to Transition to Identified

- Evidence from **more than one angle** where available: per-route metrics, request traces, logs, controlled checks, or vendor data.
- Ability to describe **where the fault resides or what condition triggers impact**, rather than guessing from deploy timing alone.
- Technical Lead/SME evaluates confidence; IC confirms the finding for coordination and communication.
- **Unknowns** remain explicit: e.g., confirmed gateway X is returning timeouts, while the deeper reason inside the vendor's system is unknown.

This state does not require having an immediate fix ready. An external dependency may be confirmed down while the backup route carries data-mismatch risks requiring further testing. Teams must still coordinate, control impact, and update stakeholders; **never jump to Monitoring merely because you know where the fault is**.

### 4.3. Sample Update

> **09:16 — Identified.** We have isolated failed transactions to the call path to payment gateway X. Engineering is evaluating a safe rerouting option. No recovery ETA is confirmed yet; next update at 09:30.

Avoid writing "fixed" or "final root cause confirmed" if you have only localized the failing component.

## 5. Mitigating

### 5.1. Objective

Mitigating is the phase of executing **actions aimed at reducing impact immediately**. It can begin while the cause is still a hypothesis. Measures include rollback, disabling a feature flag, shifting traffic to a standby region, shedding load, circuit breakers, rate limiting, or graceful degradation.

Distinguish three moments:

| Event | Meaning | Example |
|---|---|---|
| **Planned** | Plan and owner are established. | "Checking rollback compatibility without breaking schema." |
| **In progress** | Action is executing or its result is being checked. | "Disabling the new routing branch in region A." |
| **Effective / mitigated** | **Evidence shows impact dropped**, not just that the command succeeded. | "Checkout errors dropped from 18% to 0.5%; queue is draining." |

Never equate **mitigation deployed** with **impact mitigated**: a rollback returning exit code 0 only tells you the deployment changed, not that users have recovered.

### 5.2. Pre-Intervention Production Checklist

1. **Hypothesis:** why is this measure expected to reduce impact?
2. **Scope:** which regions, tenants, and flows change; is there risk of data corruption or in-flight transactions?
3. **Owners:** who executes technically, who approves per authority, and who logs the timeline?
4. **Rollback path:** if the action introduces new errors or fails, how do we revert it?
5. **Success signals:** success rate, 5xx, p95 latency, backlog, completed transactions, and reconciliation.
6. **Checkpoints:** when to evaluate results, when to escalate, or when to try the next option?

Example entry in the coordination channel:

~~~text
09:20  Action: Disable checkout-routing-v2 in region A
       Hypothesis: v2 branch causes timeouts to gateway X
       Owner: Checkout on-call; IC approved scope
       Expectation: Lower 5xx and higher success rate within 5 minutes
       Monitor: 5xx, p95, E2E payments, queue lag, reconciliation
       Revert: Re-enable flag per runbook if impact worsens
09:25  Result: Flag disabled, 5xx dropped yet queue still growing
       Decision: Stay in Mitigating; not yet ready for Monitoring
~~~

If an action fails to improve metrics, the IC continues Mitigating or returns to Investigating to revise the hypothesis. If API rates recover while stuck transactions keep climbing, evaluate business consequences before changing state.

### 5.3. Mitigating Before Identified Is Allowed

Suppose errors spike sharply right after a deployment, the previous version ran stably, and rollback compatibility is verified. The IC can authorize rollback to cut impact **before confirming the final cause**. The timeline still records:

~~~yaml
workflow_state: MITIGATING
cause_status: SUSPECTED
mitigation: 'Rollback new routing version'
expected_signal: 'Checkout success rate returns to operational threshold'
~~~

Doing this properly **does not skip investigation**: owners must continue verifying and preserving evidence, finalizing root cause after the service stabilizes.

### 5.4. Sample Update

> **09:22 — Mitigating.** Engineering is shifting payment traffic away from the routing path suspected of causing timeouts. Error rates in region A remain elevated. We will verify effectiveness and provide an update at 09:30; final root cause is not yet confirmed.

Avoid announcing "the issue has been resolved" while the action is still running or before its effect is measured.

## 6. Monitoring

### 6.1. Entry Criteria

Monitoring is **active observation after impact has been reduced or controlled**, to confirm whether the service is stable and completing all affected flows properly. Teams enter Monitoring after a mitigation takes effect, or when a service self-recovers and still requires confirmation.

Before transitioning, ensure:

- **User-facing signals improved**: not just green health checks, but actual payment flows succeeding and errors/latency back in acceptable range.
- **Immediate risks controlled**: errors are no longer cascading or corrupting data unexpectedly.
- **Lingering impact assessed**: queue lag, retries, dead letters, stuck transactions, and data mismatches have owners and remediation plans; never hide breaches of service conditions.
- **Monitoring plan**: metrics, scope, stability window, watcher, next decision checkpoint, and action if regression occurs.

To avoid confusion, separate **remaining cleanup work** from **active impact requiring emergency coordination**. If many customers still cannot check out or reconciliation shows data corruption spreading, you usually cannot move to Monitoring. If residual effects are contained, require no emergency response, and have a clear remediation plan, the team may proceed to recovery verification per criteria.

### 6.2. What to Check?

| Signal Group | Examples | Role |
|---|---|---|
| **Users** | Checkout success rate, 5xx, timeouts, p95/p99. | Verify core service experience. |
| **Affected scope** | Region, tenant, payment method, app version. | Avoid missing low-traffic cohorts. |
| **End-to-end checks** | Synthetic transactions, order and payment result reconciliation. | Catch business errors even when APIs return HTTP 200. |
| **Background systems** | Queue lag, retry rate, dead-letter count, and backlog. | Confirm async side effects are back under control. |
| **Data** | Duplicate transactions, wrong order states, reconciliation imbalances. | Prevent declaring recovery while data is wrong. |
| **Stability** | Errors over time, recurring alerts, dependencies, circuit breakers. | Detect mitigations with only short-lived effects. |

The **stability window** must match the service. For example, 15–20 continuous minutes may suit high-traffic checkout, whereas an hourly batch job needs at least one representative cycle or other active evidence. These are teaching examples, not default thresholds.

### 6.3. Exit Criteria

- **Monitoring → Resolved:** SLIs, user experience, data, scope, and stability verified per runbook criteria; Technical Lead and relevant parties confirm, IC makes the decision.
- **Monitoring → Mitigating:** error recurs, response path is known, and further intervention is needed.
- **Monitoring → Investigating:** new faults appear or prior evidence is refuted, requiring renewed investigation.
- **Stay in Monitoring:** insufficient sample size, missing business cycle, or items still watched without exceeding impact thresholds; requires an owner and next check time.

If monitoring fails, never "carry over" earlier stable minutes into the post-recurrence count when the runbook mandates **continuous duration**. Log the recurrence and action taken, and restart the window from a valid timestamp.

### 6.4. Sample Update

> **09:36 — Monitoring.** Payment failure rates in region A have dropped back into acceptable operating range after shifting traffic. We are verifying end-to-end transactions and processing queued tasks while watching for recurrence. Full recovery is not yet declared; next update at 09:50.

Do not label "Monitoring" as "fixed" while risk evaluation and recovery evidence are still underway.

## 7. Branching and Looping State Transitions

The diagram below is a **reference model** for an internal workflow containing all four states:

~~~mermaid
flowchart TD
    A["Incident detected / declared"] --> B["INVESTIGATING"]
    B -->|"Fault localized with evidence"| C["IDENTIFIED"]
    B -->|"Early mitigation based on safe hypothesis"| D["MITIGATING"]
    C -->|"Begin intervention"| D
    C -->|"Self-healed with evidence of control"| E["MONITORING"]
    D -->|"Verified effect, observation plan ready"| E
    D -->|"Hypothesis wrong or mitigation failed"| B
    E -->|"Recurred and response path known"| D
    E -->|"New signals, must re-investigate"| B
    E -->|"Sufficient recovery evidence"| F["RESOLVED"]
    F -->|"Communicated and handed off"| G["CLOSED"]
~~~

The diagram does not require every incident to walk sequentially through Investigating → Identified → Mitigating → Monitoring. Engineering may uncover the cause while already in Monitoring; instead of rolling coordination state back to Identified, update **cause_status** and the timeline. When a status page lacks a Mitigating label, update text can describe active mitigation while the public label remains Investigating or Identified.

### Transition Guards Table

| State Transition | Minimum Conditions | Decision and Evidence |
|---|---|---|
| **Investigating → Identified** | Problem/failure mechanism localized per agreed standard, backed by data sources. | Technical Lead verifies; IC approves messaging. |
| **Investigating/Identified → Mitigating** | Intervention plan, owner, risks, rollback path, and evaluation metrics exist. | IC coordinates/approves per authority, logs action. |
| **Mitigating → Monitoring** | Action **reduced impact**; remaining issues controlled; observation plan exists. | Technical Lead supplies metrics/business data, IC logs timestamp. |
| **Identified → Monitoring** | Self-recovered or dependency restored, verified by real evidence. | IC starts stability checks rather than trusting vendor notices alone. |
| **Monitoring → Mitigating/Investigating** | Recurrence, new impact, or conflicting evidence. | IC resumes response, updates stakeholders and severity if needed. |
| **Monitoring → Resolved** | Observation window completed, SLIs and business flows compliant, backlog/data verified. | IC declares recovery on verified evidence. |
| **Resolved → Closed** | Recovery notice, timeline, remaining tasks, and postmortem handed off with owners. | IC/authorized person closes; history preserved. |

A **guard** is a condition that must hold before transitioning; a **trigger** is the event prompting a transition request; the **event log** stores the decision maker, reason, and evidence. "Rollback completed" is only a trigger to inspect, not a sufficient guard for Monitoring. "10 minutes with no errors" is likewise insufficient for Resolved if traffic is sparse or data remains unreconciled.

## 8. Coordinating Accountability Across State Changes

| Role | Responsibilities |
|---|---|
| **Incident Commander (IC)** | Maintain overall impact view, decide coordination labels, prioritize recovery, update severity, cadence, and transition conditions. |
| **Technical Lead** | Verify hypotheses with logs/traces/metrics, design mitigation plans, evaluate outcomes and technical recovery conditions. |
| **Subject-matter experts** | Analyze databases, dependencies, networks, data, or payment gateways; provide domain-specific sign-offs. |
| **Communications Lead** | Draft updates matching certainty levels, track publishing deadlines, and correct notices when hypotheses change. |
| **Scribe/timeline keeper** | Record timestamps, actors, reasons, actions, and outcomes; ensure decisions do not vanish in voice calls. |

In small teams, one person may wear multiple hats; make clear who holds each responsibility at any moment. Transitioning to Monitoring does **not** mean ending the bridge immediately and leaving nobody watching. Assign who watches dashboards, when to re-evaluate, and who has authority to re-trigger response on recurrence.

### Five Quick Update Questions in Incident Command

1. **Impact:** who is currently affected and to what degree?
2. **Knowledge:** what is verified and what is still a hypothesis?
3. **Action:** what measure is running, who owns it, and when is it evaluated?
4. **Evidence:** has impact dropped, and how do backlog and data look?
5. **Communication:** what is the primary label, who must be informed, and when is the next update?

Example: "8% of region A checkouts are failing; gateway X is suspected, unconfirmed. On-call is shifting traffic, checking 5xx and queue in 5 minutes. Stay in Mitigating and update at 09:30." This coordinates far better than saying "we're looking into it."

## 9. End-to-End Example: Payment Failure, Mitigation, Then Recurrence

Assume region A checkout has a 0.2% baseline error rate. A routing change pushes errors near 18%. Timestamps and thresholds below are **illustrative only**, not operational figures from a real system.

| Time (UTC+07:00) | Event, Evidence | Label / Meaning |
|---|---|---|
| **09:02** | Failed transaction rate begins rising sharply. | Impact start time (estimated after investigation). |
| **09:07** | Success-rate alert fires, on-call acknowledges. | Triage begins. |
| **09:09** | Impact confirmed, IC declares SEV2 and opens incident channel. | **Investigating**. |
| **09:13** | Errors cluster on the newly deployed routing path; still a hypothesis, mechanism unproven. | Still **Investigating** on cause understanding. |
| **09:16** | IC approves disabling the new route flag; compatibility and revert path checked. | **Mitigating**, skipping Identified. |
| **09:20** | Flag disabled; 5xx drops to 0.6% yet order queue keeps growing. | Stay **Mitigating**, not ready for Monitoring. |
| **09:25** | Queue starts draining, synthetic checkout passes, no severe degradation remains. | **Monitoring**, verification begins. |
| **09:31** | Additional traces prove retry config on the new branch caused timeouts at dependency X. | Update **cause_status=LOCALIZED**; remain in Monitoring. |
| **09:35** | Low-traffic region spikes back to 5% errors due to inconsistent failover config. | Return to **Mitigating**; announce worsening status. |
| **09:39** | Failover config fixed, impact and backlog checked; metrics meet Monitoring criteria. | Second **Monitoring** entry, stability window reset. |
| **09:59** | 20 continuous minutes elapsed, all regions verified; reconciliation and E2E pass. | **Resolved** after IC confirmation. |
| **10:06** | Recovery notice sent, timeline logged, postmortem and improvement plan assigned. | **Closed**. |

At **09:16**, minimizing harm outweighs waiting for an exact "Identified" label. At **09:20**, completing the action does not prove impact ended; the growing queue demands continued response. At **09:31**, root-cause clarity improves during Monitoring; the team updates **knowledge** without pushing workflow state backward to Identified. At **09:35**, the recurrence **invalidates** the 09:25–09:35 window for a rule requiring 20 continuous stable minutes.

The example also keeps milestones distinct: **detected 09:07**, **incident declared 09:09**, **mitigation started 09:16**, **final Monitoring entry 09:39**, **recovery confirmed 09:59**. Never collapse all events into a single "incident started" timestamp.

### When Identified Yet Unable to Mitigate

An external dependency fails and the vendor confirms an outage. The team has solid evidence for **Identified**, yet failover is unsafe because two regions have unsynchronized data. The IC must continue assessing risk and coordinating with the vendor. Transition to **Mitigating** only when an approved mitigation action starts; transition to **Monitoring** only once its effect is verified. **Knowing where the fault is does not mean impact has shrunk.**

## 10. Communicating to Stakeholders and Customers

Every update needs: **current impact, known facts, uncertainties, ongoing actions, and next update time**. Phrasing must match available evidence.

| Label | Recommended Phrasing | Avoid Saying |
|---|---|---|
| **Investigating** | "Checking checkout errors in region A; cause not yet confirmed; next update in 15 minutes." | "Database failure" when only suspected. |
| **Identified** | "Isolated errors to the gateway X call path; evaluating recovery options." | "Fixed" or "full root cause identified" without proof. |
| **Mitigating** | "Shifting traffic and will evaluate success rate and backlog after the change." | "Users are back to normal" while the change is still rolling out. |
| **Monitoring** | "Error rate has dropped; monitoring stability and verifying remaining transactions." | "Incident over" before passing Resolved guards. |

When an error recurs during Monitoring, **explicitly communicate the regression** per cadence policy instead of leaving stale optimistic notices up. Whenever giving an ETA, mark it as an **estimate** subject to change.

Status page states are **information for readers**, while internal states manage coordination and ownership. They can differ in names and count. For instance, if the public portal only offers Investigating, Identified, Monitoring, and Resolved, the Communications Lead can state "applying mitigation" in the message body without changing the public state taxonomy.

## 11. Recording Timelines, Data, and Transition Evidence

Storing only the current state erases history when an incident bounces back and forth. For postmortems and KPI analysis, store **state transition events**, cause status, actions, and milestone timestamps.

~~~yaml
incident_id: INC-2026-042
service: checkout
severity: SEV2
workflow_state: MONITORING
cause_status: LOCALIZED
cause_confidence: medium
cause_summary: 'New routing branch causes timeouts to gateway X'

impact_started_at: '2026-12-01T09:02:00+07:00'
detected_at: '2026-12-01T09:07:00+07:00'
declared_at: '2026-12-01T09:09:00+07:00'
mitigation_started_at: '2026-12-01T09:16:00+07:00'
first_mitigation_effect_at: '2026-12-01T09:25:00+07:00'
latest_monitoring_started_at: '2026-12-01T09:39:00+07:00'
recovered_at: '2026-12-01T09:59:00+07:00'

monitoring_owner: 'Checkout on-call'
recovery_criteria:
  - 'SLIs within acceptable threshold'
  - 'Checkout E2E passing across affected regions'
  - 'Queue, retries, and data verified'
  - 'No recurrence during stability window per runbook'
~~~

This schema is an **educational example**, not a default configuration of any incident management tool. Separate **first_mitigation_effect_at** from **recovered_at** because impact can drop and then recur. **latest_monitoring_started_at** holds only the most recent Monitoring entry; all earlier entries belong in the event log.

A state transition event:

~~~yaml
event_type: state_transition
incident_id: INC-2026-042
from_state: MITIGATING
to_state: MONITORING
effective_at: '2026-12-01T09:39:00+07:00'
recorded_at: '2026-12-01T09:39:08+07:00'
actor: 'Incident Commander'
reason: 'Checkout error rate dropped; backlog controlled'
evidence:
  - 'Regional SLI dashboard and queue lag chart'
  - 'End-to-end transaction test results'
next_review_at: '2026-12-01T09:49:00+07:00'
~~~

Use timestamps with **explicit date and timezone**. **effective_at** is when the decision took effect; **recorded_at** is when the tool persisted it, which may lag if networks or the incident platform fail. Every change should capture **decision maker, reason, evidence, and prior/new states** without overwriting old history.

### Automation with Guards

~~~text
request_transition(MONITORING):
    require current_state in [MITIGATING, IDENTIFIED, INVESTIGATING]
    require impact_controlled_with_evidence()
    require no_unmanaged_critical_customer_impact()
    require monitoring_owner_assigned()
    require checks_and_observation_window_defined()
    append_transition_event(actor, reason, evidence, timestamp)
    notify_communications_lead()

request_transition(RESOLVED):
    require current_state == MONITORING
    require stable_observation_window_completed()
    require affected_user_journeys_verified()
    require backlog_and_data_checked()
    require required_approvals_recorded()
    record_recovery_event()
~~~

This is merely **pseudocode describing policy**. Real implementations must handle duplicate webhooks via event IDs/idempotency keys and prevent two responders from overwriting state using record versions or atomic updates. Automated guards must never infer recovery solely from a cleared alert: if data is sparse, return **"insufficient evidence"** so the team verifies manually.

## 12. Common Misconceptions

| Misconception | Why It Is Wrong | Appropriate Response |
|---|---|---|
| "Identified means root cause is certain." | The team may only have localized the failing component/mechanism. | Record confidence level and remaining unknowns. |
| "Don't roll back before Identified." | Safe reversible actions based on strong hypotheses can run earlier. | Allow Mitigating in parallel with investigation. |
| "Flag disabled, so move straight to Monitoring." | Completing the action does not prove effectiveness. | Check SLIs, business flows, data, and backlog. |
| "Monitoring means nobody needs to watch." | This is the phase to verify recovery and catch recurrences. | Assign owner, metrics, window, and update checkpoint. |
| "One region is healthy, so the incident is Resolved." | Other regions or tenants may still be failing. | Verify the full previously affected scope. |
| "Error recurs in Monitoring—keep the label." | Risk signals changed; urgent action is needed again. | Return to Mitigating/Investigating and notify. |
| "Root cause found after closure—rewrite timeline to tidy the sequence." | Discovering technical details later is completely normal. | Append a post-hoc correction/addendum with its own timestamp; keep original timeline. |

### Connecting to Blameless Postmortems

When reviewing label-change decisions, do not ask "why didn't on-call know sooner?" as an accusation. Ask: **"At that moment, what data did the responder have, what did the runbook prescribe, who held decision authority, what signal proved impact fell, and why was the transition timing reasonable or flawed?"**

For example, a postmortem reveals the team entered Monitoring too early because dashboards tracked HTTP errors without order-processing backlog. Improvement actions should add business SLIs, require queue checks before Monitoring, update the runbook, and drill async failures—each with a **clear owner and due date**.

## 13. Quick Checklist for On-Call and Incident Commanders

- [ ] If **Investigating**: is impact verified, provisional severity set, hypotheses logged, and investigators assigned?
- [ ] If using **Identified**: is localization evidence strong enough? Do updates distinguish localized scope from unknown root cause?
- [ ] If **Mitigating**: what is the action, owner, risk, rollback path, and effectiveness metric?
- [ ] Before moving to **Monitoring**: has real impact dropped, are backlog/data under control, and do a monitoring plan and owner exist?
- [ ] Before moving to **Resolved**: has the stability window completed, have all affected flows/regions been checked, and are required approvals recorded?
- [ ] On recurrence: was active response reactivated, the window reset, and earlier notices corrected?
- [ ] In every state: does severity reflect current impact? Does the timeline include actor, timestamps, evidence, and next update time?

## 14. Self-Check Exercises with Answers

**Scenario A.** A checkout alert shows rising 5xx. Root cause is unknown, yet disabling a feature flag safely and checking results is viable. The IC decides to proceed. If the internal workflow has all four labels, which one should be used?

**Answer:** **Mitigating**, because an impact-reduction measure is being executed. Mark cause as **SUSPECTED**, along with the action, risk, and verification metric. Do not require passing through Identified without strong localization evidence.

**Scenario B.** Traces and a vendor notice prove gateway X is down. No safe fallback exists; the team must wait for the vendor to recover. Can Monitoring be used?

**Answer:** **Not yet.** Use **Identified** to show the fault source is localized while continuing response coordination. Monitoring requires verified impact reduction or containment.

**Scenario C.** Rollback finishes, HTTP 5xx returns to normal, yet the receipt-sending system has a growing backlog preventing users from receiving confirmations. Can you immediately move to Monitoring or Resolved?

**Answer:** **Not automatically.** If business impact remains severe or the queue is uncontrolled, stay in active response and keep mitigating. Enter Monitoring only when impact containment criteria pass; Resolved requires confirmed full recovery.

**Scenario D.** Monitoring held stable for 12 minutes of a required 20-minute window before the fault recurred; a new measure stabilizes the system at 14:40. Can you add the prior 12 minutes and 8 new minutes to mark Resolved at 14:48?

**Answer:** **No**, if the guard requires 20 **continuous recurrence-free** minutes. Log the recurrence, return to response, and restart the window from 14:40; consider Resolved from 15:00 once duration and business checks pass.

**Key takeaway:** **Investigating = finding out; Identified = localized with evidence; Mitigating = actively reducing impact; Monitoring = verifying stability after improvement.** These milestones serve coordination and communication, not certification that root cause is fixed. Only after gathering sufficient recovery evidence may the IC confirm **Resolved**; afterward, close coordination and hand off the postmortem, runbooks, and improvement actions.

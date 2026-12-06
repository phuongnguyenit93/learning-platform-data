# Criteria for Reopening an Incident After Confirmed Recovery

A payment incident was declared **recovered** at 09:38: end-to-end transactions succeeded, error rates returned to normal, and the queue held no dangerous backlog. At 09:50, the on-call team discovers checkout errors reappearing on the same transaction cohort. Should the team **reopen the old incident**, create a new incident, or merely file an engineering ticket? The answer depends on **actual impact, relationship to the prior incident, closure status, evidence, and organizational policy**, rather than simply how many minutes elapsed.

Within the **DEVOPS_INCIDENT_MANAGEMENT** module, this lesson belongs to the **Incident Lifecycle** chapter and focuses on decisions after the recovery milestone. That decision connects detection, severity grading, Incident Command coordination, investigation and mitigation, recovery verification, emergency communication, and blameless postmortems. It also determines whether runbooks and drills properly handle **failed recoveries or recurring faults**.

**Learning objectives:** After this lesson, you will know when to reactivate response, how to distinguish **reopening an incident** from a **new linked incident**, the conditions and authority to move from a recovered state back to active response, how to preserve evidence and timeline history, and how to notify customers when an earlier recovery announcement no longer holds true.

## 1. Establish Clear Concepts Before Deciding to Reopen

| Concept | Meaning | What Must Not Be Inferred |
|---|---|---|
| **Mitigated** | A response measure reduced observable impact. | Does not mean all business flows and data have recovered. |
| **Monitoring** | Verifying stability and recovery criteria after impact is controlled. | Not yet a final confirmed recovery decision. |
| **Recovered/Resolved** | Service satisfies recovery criteria per evidence, confirmed by an authorized owner. | Does not prove all root bugs are permanently fixed; recurrence risk remains. |
| **Closed** | Notices, record-keeping, and follow-up handoffs completed; emergency coordination ends. | Does not mean the postmortem or all improvement actions are complete. |
| **Reopened** | The same incident record moves back to active response with valid grounds to continue handling. | Not automatically creating a second incident ID. |
| **Recurrence/relapse** | Identical or related impact reappears after an apparent recovery period. | Insufficient by itself to conclude the exact same root cause recurred. |
| **New linked incident** | A subsequent impact wave managed under a new ID, linked to the prior incident. | Does not remove the need to record context and shared investigation links. |

**Resolved and Closed must be separated in operational rules.** Many organizations allow transitioning **RESOLVED → RESPONDING** on recurrence before closure; after **CLOSED**, policy may require a **new linked incident** to avoid mutating a finalized record. Some tools support reopening CLOSED within a defined window. No single state-naming scheme or time limit fits every system.

Further separate three easily confused cases:

1. **Real impact returns:** users experience errors again, SLOs/SLIs degrade, data systems corrupt records again, or severe verified risk appears. Triage it as a fresh response situation in time, regardless of whether the old or a new ID is ultimately used.
2. **New evidence shows prior recovery was incomplete:** a customer cohort, region, or async flow turns out to have remained impacted throughout. Adjust the impact history, resume active response, and document why prior evidence fell short.
3. **A new alert without meaningful impact:** noisy telemetry, a single baseline error, a repeated alert, or a re-sent old notification. Inspect it, and **do not auto-reopen** merely because an alert fired.

## 2. Reopen Based on Impact and Evidence, Not Just Seeing an Error

After recovery has been declared, the first question is not "is the ticket CLOSED yet?" but **"Is impact or risk requiring emergency response reappearing?"**.

### 2.1. Signals Strong Enough to Trigger Re-Evaluation

- **Degraded user flows:** checkout failures rise sustainably, logins fail for user cohorts, payments exceed latency thresholds, or APIs time out broadly.
- **Incomplete business outcomes:** orders fail to update, invoices are not issued, events hang, or requests return HTTP 200 with wrong business state.
- **Data and integrity:** reconciliation mismatches, duplicate or dropped writes detected, cross-region sync errors, or batches continuing to corrupt data.
- **Recurrence signs on previously faulty components:** the same service, region, dependency, or canary begins exhibiting correlated error patterns; still verify user impact rather than inferring from one component alone.
- **Verified high-severity risk:** a fault likely to cause data loss or immediate cascading failure even before user complaints arrive. Policy may allow emergency declaration based on risk thresholds.
- **Customer or vendor reports:** new tickets with failed transactions or vendor outage notices matching telemetry indicators.

Always capture **scope, severity, and certainty**. For instance, "one test transaction failed at 10:05" is not enough to claim all of checkout is down again; yet one critical transaction flaw risking double-charges can justify urgent investigation under data-safety criteria.

### 2.2. Minimum Evidence When Requesting a Reopen

| Question | Data to Gather | Reason |
|---|---|---|
| **What impact returned?** | SLIs, success rate, logs/traces, end-to-end transactions, tickets, or data evidence. | Distinguish a real incident from alert noise. |
| **When did it start?** | Event time of the first meaningful fault, metric buckets, customer reports; note precision. | Avoid collapsing recurrence start into detection time. |
| **Is it linked to the prior incident?** | Same service, feature, user cohort, dependency, trigger condition, or temporary workaround. | Decide between reusing the old record or creating a new linked incident. |
| **What did prior recovery rely on?** | Observation window, metrics, data check results, and IC decision. | Determine whether this is a new fault or incomplete prior recovery. |
| **How severe is it now?** | Blast radius, affected users, duration, data risk, workaround viability. | Re-grade severity and staffing rather than copying the old level by habit. |
| **Who needs to coordinate?** | On-call schedule, IC, technical owner, communications owner, primary channel. | Activate response immediately once thresholds are met. |

**You do not need to prove the root cause is identical before reacting.** During an active incident, cause may still be a hypothesis. Triage on current impact and evidence; record linkage decisions can be adjusted after investigation.

## 3. Three Separate Decisions: Is There an Incident, Is It Related, Which Record to Use

Separating three decision layers keeps technical judgment apart from tool mechanics:

| Layer | Question | Outcome |
|---|---|---|
| **1. Reassess urgency** | Is there sufficient impact/risk to warrant emergency response? | Activate IC/escalation or assign a monitor owner; do not wait for record classification before acting. |
| **2. Assess relationship** | Is this the same unstabilized wave, missed fallout, or a separate wave? | Record the relationship and confidence level, updatable later. |
| **3. Select record** | Was the prior incident RESOLVED or CLOSED, and does policy allow reopen or require a new ID? | Reopen the same ID or create a new linked ID; store reason and history. |

A fault sharing **the same root cause** triggered by a different deployment three days later is usually a **new impact episode**. Conversely, two slightly different technical symptoms minutes apart may belong to **one ongoing incident wave**. Never use "identical error message" as the sole criterion.

## 4. Proposed Criteria for Reopening the Same Incident

This is a reference criteria set; operations teams should standardize it around their SLOs, business behavior, and tooling.

**Reopening the same incident is usually appropriate** when:

1. **Significant impact reappears or is found still active**, meeting policy criteria to sustain response.
2. **Evidence points to the same impact episode or an unstabilized recovery**: same scope, same failure path, temporary mitigation just wore off, lingering fallout, or an unverified user cohort.
3. **The incident is not yet closed or policy permits reopening**: e.g., in RESOLVED awaiting notices/closure, or within an internal reopen window.
4. **IC/authorized owner confirms** after reviewing evidence, re-evaluating severity, and assigning owners.
5. **Before-and-after history is preserved**: the old recovered milestone remains as a historical decision; append a reopen event, recurrence timestamp, current impact, and the next recovery confirmation.

If one condition is missing, **do not ignore the issue**; create a **new linked incident** to handle it urgently. For example, once CLOSED is finalized by policy, a later wave still demands an accountable owner, just under a new ID.

### Quick Decision Table

| Situation After Resolved | Reasonable Decision | Notes |
|---|---|---|
| User errors return before CLOSED; same failure path and recent mitigation lost effect. | **Reopen the same incident** and return to active response. | Record recurrence timestamp, update severity, announce re-investigation. |
| System marked Resolved, yet a low-traffic region never recovered, with evidence arriving now. | **Reopen/correct recovery** of the existing incident. | Re-evaluate validity of the prior recovery milestone and explain in the postmortem. |
| Incident CLOSED three days ago; same bug causes impact again after a new deploy. | **New linked incident**, per common policy. | Same root cause does not mean the same impact episode. |
| Incident CLOSED minutes ago by mistake before final notices; tool permits correction. | May **reopen CLOSED by exception** or file new; follow policy. | Log reason, approver, and reporting impact. |
| Alert turns red again, yet synthetic checks and business flows are healthy at baseline error rates. | **Verify and keep state**, do not auto-reopen. | File an alert-tuning ticket if noisy. |
| Postmortem uncovers a deeper cause with no current impact. | **Update postmortem/action items**, do not reopen solely because RCA changed. | Preserve what was known at response time. |
| Long-term fix unfinished while service remains stable. | **Track follow-up** with owner/deadline. | Open tasks do not create a new incident. |
| A different dependency causes an independent fault on the same service right after old incident Resolved. | Usually **new incident**, optionally linked if dependency-related. | Assign scope and coordinator for the new wave. |

Avoid hardcoding a rule like "within 24 hours reopen, after 24 hours new incident." Time windows are only **a supporting heuristic**, not a replacement for impact, relationship, and record-governance policy.

## 5. Which State Transitions Back to Where?

An illustrative state machine:

~~~mermaid
flowchart TD
    M["MONITORING: verifying recovery"] -->|"Recovery criteria met"| R["RESOLVED"]
    M -->|"Fault recurs"| A["RESPONDING / INVESTIGATING"]
    R -->|"Same-wave recurrence, not closed"| A
    R -->|"Notices, timeline, and follow-ups complete"| C["CLOSED"]
    C -->|"New impact wave"| N["New linked incident"]
    C -->|"Policy exception to reopen CLOSED"| E["Record decision and reopen with audit"]
    E --> A
    A -->|"Mitigation effective"| M
    N --> A2["Coordinate new incident"]
~~~

**RESPONDING** is an internal coordination label; other tools may use **INVESTIGATING** or **MITIGATING**. On recurrence, teams can **jump straight back to Mitigating** if they know how to cut impact, or to Investigating if prior evidence was refuted. Do not force every reopen to click mechanically through every formal state.

### Guards for Transitioning RESOLVED → RESPONDING

| Guard Group | Requirement |
|---|---|
| **Impact evidence** | SLI, business flow, data, or material risk signal sufficient to warrant response per policy. |
| **Incident relation** | Explanation of why it is considered the same wave or incomplete recovery; confidence may start as "suspected." |
| **State and authority** | Incident is RESOLVED or eligible for permitted reopen; executed by IC or authorized on-call. |
| **Ownership** | Active or incoming IC, technical owner, and communications owner; shift changes require handoff confirmation. |
| **History** | Do not delete old recovered timestamp; store reopen event, evidence source, and next update time. |
| **Communication** | If recovery was previously announced, issue a correction/recurrence notice to relevant audiences per policy. |

**Guards must never block protecting users when data is incomplete.** During major impact where cause overlap is still uncertain, the IC must activate response, mark relationship "unverified," and finalize ID selection per policy. An engineering state machine should support **audited emergency decisions**, not demand a finished RCA mid-crisis.

## 6. Repeating Triage and Incident Command Upon Reopening

Reopening is not just dragging a ticket from RESOLVED back to OPEN. Once response thresholds are met, execute operationally meaningful steps again:

1. **Acknowledge new impact.** Record recurrence start time (estimated if needed), detection time, alert/ticket source, and affected services/user cohorts.
2. **Re-grade severity based on current state.** A previous SEV2 may become SEV1 if impact expanded, or lower if limited to one branch. Do not copy old severity blindly.
3. **Assign IC and check communication channels.** The prior shift's IC may have handed off. Open a bridge/primary channel or reactivate the old one per policy; ensure relevant SMEs are paged.
4. **Update facts and hypotheses.** Which prior mitigation worked? Why did its effect fade? Were any changes made after recovery? Label unknowns as unknown.
5. **Select appropriate mitigation.** Check risks, reversibility, data, and dependencies; do not blindly repeat a failed step just because it was used earlier.
6. **Set next recovery criteria.** Inspect segments, queues, reconciliations, or conditions missed last time; start a fresh stability window from the new mitigation.
7. **Restart communications.** Announce the recurrence, known scope, active actions, and next update time; announce recovery again only when verified.
8. **Document why reopened or newly linked.** Record event ID, decision maker, timestamp, evidence, linked incidents, and follow-up ownership.

Steps can run concurrently in severe incidents. The goal is **restoring user experience and reducing risk** while preserving coordination history and accountability.

## 7. Confirming Recurrence Across Multiple Signals

Any single alert can be true or false; watching one metric in isolation invites misjudgment. Rely on **convergence across user-facing signals, background data, and impact scope**.

| Signal | Indicator to Consider Reopening | What to Verify Before Deciding |
|---|---|---|
| API error rate | Checkout 5xx rises from ~0.2% baseline to 7% across multiple data points. | Representative request volume, affected region, real errors vs. synthetic test traffic. |
| Payment flow | Transactions fail to complete even though API returns 200. | Verify business outcomes, failed transaction counts, and payment types. |
| Queues and background jobs | Backlog grows steadily, message age climbs, retries fail. | Is this new impact or previously accounted fallout? |
| Data integrity | Reconciliation shows duplicates or amount mismatches after recovered timestamp. | New bad writes, ongoing impact, or historical data being processed? |
| Region/tenant | A previously faulty segment fails again despite high aggregate success rate. | Segment-specific impact severity and service thresholds. |
| Vendor/dependency | Provider reports connectivity loss again. | Does it cause real business degradation or direct risk? |
| Synthetics and customer reports | Sample transactions fail and new customer tickets match the pattern. | Avoid mistaking stale data or duplicate reports of the same request. |

### Illustrative Thresholds, Not Defaults

A hypothetical runbook might state: "If checkout success rate drops below 99% continuously for at least 5 minutes **with** representative transaction volume; or upon verified critical data-error evidence regardless of traffic, immediately require the IC to evaluate reopen/escalation."

These are **illustrative thresholds for learning**. Low-traffic services require synthetic checks and customer evidence rather than waiting for 5 minutes of statistical significance. Services carrying financial or data risks need special criteria so responses are never delayed.

**Criteria for fast reaction can differ from criteria to confirm recovery.** Triggering response can rest on major risk alerts; confirming recovered requires stability evidence across all affected flows.

## 8. When Must You Create a New Incident Instead of Reopening?

### 8.1. After CLOSED When the Record Is Finalized

Once an incident is CLOSED with timeline and notices finalized, a new impact wave should generally get its **own ID** and a reference link:

- Preserves the prior recovery and closure decisions at that point in time.
- Separates two distinct impact waves for measuring duration, recurrence count, and impact level.
- Assigns a fresh IC and severity tailored to current reality.
- Enables postmortems to analyze recurring issues or ineffective safeguards.

For example, on Dec 1 a payment bug is closed; on Dec 4 a different deployment triggers the same bug again. Even if the deep cause matches, these are **two separate impact events**. Creating a new linked incident tracks recurrence frequency and measures whether action items worked.

If policy permits a **CLOSED reopen window** (e.g., within one hour of closure due to procedural error), specify conditions, approvers, duration math, and notice-correction rules. A figure like "one hour" is solely a policy-design example, not a universal recommendation.

### 8.2. Independent Faults with Different Scope and Mechanisms

Checkout might suffer two incidents close together: region A fails from a circuit breaker, then region B fails from an expired TLS certificate on another dependency. Proximity in service name and time **is not enough** to merge them. When they require distinct teams and recovery actions, separate IDs work better.

Conversely, a shared infrastructure fault may cause varied symptoms across multiple services. That can be managed under **one primary coordinating incident** with workstreams, or linked child incidents per policy. The IC should look at **shared impact source and response structure**, not merely service names.

### 8.3. Open Post-Recovery Tasks Are Not a New Incident

Adding alerts, fixing unit tests, tuning timeouts, writing postmortems, or updating runbooks are **follow-ups**, even if spawned by the old incident. Without new impact needing response, keep them in a task tracker with owners and deadlines; never reopen an incident just to make "unfinished work" look visible.

## 9. Hands-On Scenario: Recovered, Then Fault Recurs Before Closure

Assume region A checkout fails due to a new routing branch. The team has telemetry across user journeys, backlogs, and reconciliation. Timestamps below are **for illustration only**:

| Time (UTC+07:00) | Observation / Decision | State and Meaning |
|---|---|---|
| **09:00** | Checkout failures surge, users begin suffering impact. | Impact start of episode 1. |
| **09:05** | Payment alert fires, on-call recognizes signal. | Detected. |
| **09:08** | Declared SEV2, IC assigned, incident channel opened. | DECLARED → RESPONDING. |
| **09:18** | Faulty routing branch disabled; new error rate drops gradually. | Mitigation applied. |
| **09:20** | API returns within normal threshold, yet residual queue still affects business flow. | Not declared recovered yet. |
| **09:38** | Queue drained, E2E transactions and reconciliation pass across observation window. | **RESOLVED** – recovery confirmed. |
| **09:47** | Subset of region A transactions fails again due to inconsistent secondary route config. | Impact start of episode 2, determined afterward. |
| **09:50** | Synthetic checkout and per-tenant alert detect recurrence. | Team recognizes new signal. |
| **09:53** | IC verifies impact, same unstabilized wave, incident not yet CLOSED. | **Reopen RESOLVED → RESPONDING**; re-grade severity. |
| **10:03** | Failover config synced and retries capped; errors drop. | Mitigating effective, continue observing. |
| **10:27** | User outcomes, backlog, reconciliation, and stability pass new criteria. | **RESOLVED (2nd time)**, with separate evidence. |
| **10:40** | Second recovery notice sent, full timeline logged, follow-ups assigned. | **CLOSED**. |

### Why Reuse the Same Incident?

At 09:53, the incident was not yet CLOSED; failures reappeared in **the same functionality, transaction cohort, and configuration mechanism tied to the prior intervention**. This fits policies permitting reopen after RESOLVED. The IC must **reactivate response** and announce the change, rather than leaving RESOLVED intact because "it was fine earlier."

### Calculating Intervals Accurately

Under the example's impact criteria, episode 1 lasted from **09:00 to 09:38 = 38 minutes** (including queued transactions until verified processed). Episode 2 lasted from **09:47 to 10:27 = 40 minutes**. Cumulative impact time across the two intervals is **78 minutes**.

Elapsed time from first start to final recovery is **09:00–10:27 = 87 minutes**. This includes **9 minutes between 09:38 and 09:47** when the service was verified healthy. Therefore, **87 minutes elapsed time** does not equal **78 minutes of cumulative impact**.

If the tool only stores one `recovered_at` field, it loses the fact that recovery occurred at 09:38. Store **multiple recovery/recurrence events**. If later investigation shows users suffered silent impact during those 9 minutes, **revise the impact intervals with a recorded reason** rather than clinging to initial figures.

### Sample Event Timeline

~~~text
INC-2026-055 / checkout region A
09:08  DECLARED   SEV2; IC took command
09:18  MITIGATION Disabled new checkout routing path
09:38  RECOVERED  E2E, queue, reconciliation, and observation met criteria
09:47  IMPACT     Episode 2 impact began (estimated from telemetry)
09:50  DETECTED   Synthetic checkout and tenant alert detected errors
09:53  REOPENED   RESOLVED -> RESPONDING; IC recorded same-wave recurrence reason
10:03  MITIGATION Synced failover config, capped retries
10:27  RECOVERED  Passed stability window and data checks (2nd time)
10:40  CLOSED     Recovery notice sent, postmortem and action items handed off
~~~

**Illustrative timestamps omit dates for readability.** Real records require full dates, ISO 8601 timezones, evidence links, and actors.

## 10. Special Cases Requiring Explicit Handling

### 10.1. Discovering After Resolved That a Region Never Recovered

Suppose an IC declares recovered at 12:00 based on very low aggregate 5xx, yet at 12:15 discovers a small tenant has failed continuously since 11:30. This is likely **a prior recovery confirmed with insufficient evidence**, rather than a brand-new fault wave.

Reactivate response; document the unrecovered region/tenant and reassess impact timestamps. In the postmortem, explain **why aggregate dashboards masked that segment**, add per-tenant SLIs, and enforce representative segment checks before Resolved. Never silently erase the 12:00 milestone as if no decision occurred.

### 10.2. Alerts Clear and Refire While Users Remain Healthy

A fluctuating CPU alert or a false synthetic failure may appear right after recovery. On-call must still inspect it, yet if it lacks incident-grade evidence per policy, **do not reopen**. Log a re-evaluation event and open an alert-quality improvement issue if needed.

### 10.3. Recurrence Immediately After CLOSED

If CLOSED at 16:00 and errors return at 16:07, rules must be defined **before the situation hits**. Under a create-new policy, open and link a new incident right away; if policy permits reopening CLOSED within a short window, preserve the prior closure event and reopen reason. Either way, **never delay cutting impact while finishing ticket classification**.

### 10.4. Same Root Cause, Different Impact Episode

On Monday a retry bug degrades checkout, recovers, and is CLOSED. On Friday high traffic triggers the same bug again. That can be a **new incident linked to the prior RCA**. Separate IDs reveal that prior improvements fell short and avoid merging disjoint events into one long continuous outage.

### 10.5. Late-Detected Data Incidents

A service may return HTTP 200 while continuously writing bad data after Resolved. If data impact is **ongoing, spreading, or requires urgent coordination**, reopen or declare a new incident as appropriate. If only a few historical records surfaced with a remediation plan and no new threshold-breaching impact exists, handle as a follow-up; record scope, risk, and approver.

### 10.6. Monitoring Fails or Drops Data During Recovery

When dashboards lose telemetry, **you cannot conclude there is no recurrence just because no errors appear**. Check independent sources like synthetic checks, reconciliation, customer tickets, and dependency logs. If lost observability renders risk uncontrollable, the IC should keep appropriate coordination active, assign someone to restore telemetry, and note status confidence.

## 11. Data Structures to Support Safe Reopening

A minimal schema should not hold only a single **recovered_at** timestamp and a single **status** field. If an incident reopens multiple times, at least an **event log** is needed to reconstruct milestones and decisions.

### Example Record with Multiple Impact Episodes

~~~yaml
incident_id: INC-2026-055
service: checkout
severity_current: SEV2
workflow_state: RESPONDING
incident_commander: 'On-call IC'

episodes:
  - number: 1
    impact_start_at: '2026-12-01T09:00:00+07:00'
    detected_at: '2026-12-01T09:05:00+07:00'
    recovered_at: '2026-12-01T09:38:00+07:00'
    recovery_evidence:
      - 'Checkout E2E passed'
      - 'Backlog and reconciliation met criteria'
  - number: 2
    impact_start_at: '2026-12-01T09:47:00+07:00'
    detected_at: '2026-12-01T09:50:00+07:00'
    reopened_at: '2026-12-01T09:53:00+07:00'
    recovered_at: null
    suspected_relation: 'Failover within the same handling wave'

related_incident_ids: []
next_update_at: '2026-12-01T10:05:00+07:00'
~~~

This example depicts a **snapshot of the record at 09:53**, so episode 2 still has `recovered_at: null`. Upon recovery, the system appends a new recovery event rather than overwriting episode 1's timestamp. This data is a learning sample, not a default configuration for any specific tool.

### Example Reopen Event

~~~yaml
event_id: evt-203
event_type: incident_reopened
incident_id: INC-2026-055
from_state: RESOLVED
to_state: RESPONDING
effective_at: '2026-12-01T09:53:00+07:00'
recorded_at: '2026-12-01T09:53:05+07:00'
actor: 'On-call IC'
impact_restarted_at: '2026-12-01T09:47:00+07:00'
reason: 'Checkout errors on the same payment flow reappeared'
relation_confidence: suspected
evidence:
  - 'Per-tenant success rate dashboard'
  - 'Synthetic checkout failing'
severity_at_reopen: SEV2
communication_required: true
next_review_at: '2026-12-01T10:05:00+07:00'
~~~

**effective_at** is when the reopen decision took effect; **recorded_at** is when the system saved it. **impact_restarted_at** can precede both and be refined after investigation. Store every timestamp with **date, time, and timezone**. New events require actor, reason, and evidence sources; never delete the old RESOLVED event to "fix" history.

### Preventing Concurrent Updates and Duplicate Events

In automated tooling, two ICs or bots might request a reopen simultaneously, or a webhook might redeliver:

- Use **event IDs/idempotency keys** so retried requests do not trigger two reopens or two notices.
- Check version and current state before updating, saving transitions atomically so person A never overwrites person B.
- If already transitioned from RESOLVED to RESPONDING, an identical reopen request should return the current state and original event rather than fabricating a new episode.
- When notification delivery fails, persist and retry the notification task separately; **never drop the recorded reopen decision**.
- When the incident tool is down, the IC uses fallback channels, logs timestamps, and syncs afterward per runbook.

## 12. Decision-Control Pseudocode

The snippet below illustrates policy logic only; it is not executable directly in PagerDuty, Jira, or ServiceNow:

~~~text
on_regression_signal(signal):
    evidence = validate_signal_and_customer_impact(signal)
    if evidence.is_noise:
        record_triage_result("No incident; monitor or improve alert")
        return

    if evidence.meets_emergency_threshold:
        page_on_call_and_activate_incident_command()

    previous = find_relevant_incident(evidence.scope)
    relation = assess_same_episode_or_new_event(evidence, previous)

    if previous.state == RESOLVED and relation == SAME_EPISODE:
        require authorized_incident_commander()
        atomically_append_reopen_event(
            previous, evidence, reopened_at, previous.version
        )
        transition_to_responding(previous)
        reevaluate_severity_and_recovery_criteria(previous)
        request_customer_communication_update(previous)
        return

    if previous.state == CLOSED:
        if organization_policy_allows_audited_reopen(previous, evidence):
            reopen_closed_with_full_audit_and_communication()
        else:
            create_new_incident_linked_to(previous)
        return

    create_new_incident_if_impact_requires_response(evidence)
~~~

Real workflows must accommodate **relation = UNKNOWN**. Under major impact, coordination activates first; ID selection can be provisional and revised per policy, without falsely asserting identical root cause just to satisfy a pseudocode branch. Systems should also record reasons when **not reopening** to audit alert quality and analyze near misses.

## 13. Communicating When Recovery Is Followed by Recurrence

A prior RESOLVED notice was issued based on evidence available at that moment. When new data shows the service degrading again, **issue a status update immediately**, without concealing the recurrence or blaming the team for confirming recovery earlier.

### Sample Internal Notice

> **09:53 — REOPENED — INC-2026-055 (provisional SEV2).** Region A checkout is seeing failed transactions again since ~09:47 after being confirmed recovered at 09:38. Synthetic checks and per-tenant charts confirm real impact. IC reactivated response and is checking failover config; exact cause not yet confirmed. Next update at 10:05.

### Sample Customer Notice

> **09:55 — Re-investigating.** Following our earlier recovery notice for payment services in region A, a subset of transactions began failing again. Engineering is applying impact-reduction measures and verifying scope. We will provide our next status update at 10:10.

### Sample Second Recovery Notice

> **10:30 — Recovery confirmed.** Checkout in region A was verified stable again at 10:27 after adjusting configuration and checking end-to-end transactions, background processing, and reconciliation. We are continuing to analyze the recurrence cause and add preventive controls.

**Separate decision time from communication time:** `reopened_at` may be 09:53 while customer notice goes out at 09:55. Never substitute status page update times for when new impact began.

If impact expands or severity changes, the Communications Lead must adjust update cadence and recipients per policy. When no solid ETA exists, announce the **next update time** rather than promising a fix time.

## 14. Time Reporting and KPIs Across Multiple Recoveries

Reopens skew metrics if systems hold only one pair of timestamps. Specify reporting rules at both **incident level** and **episode/impact-wave level**:

| Metric | Convention to Document | Common Mistake |
|---|---|---|
| **Detection delay** | Calculated per episode from impact start to detection per convention. | Reusing episode 1's `detected_at` for recurrences. |
| **Declaration/reopen delay** | From detecting the new wave until coordination/reopen decision takes effect. | Merging with initial incident opening time. |
| **Cumulative impact duration** | Sum of intervals with actual impact, excluding verified healthy intervals in between. | Subtracting first start from final recovery as continuous downtime. |
| **Elapsed response duration** | Interval from incident convention start to end of response, including waiting/stability windows. | Calling all elapsed time "downtime." |
| **Recurrence count** | Count evidenced episodes under consistent linking rules. | Counting every repeated alert as a recurrence. |
| **MTTR/MTTD** | Explicitly state sample set and anchor timestamps. | Taking one incident and calling it a "mean"; comparing teams with different definitions. |

For the 09:00–09:38 and 09:47–10:27 example: **cumulative impact is 78 minutes**, while **elapsed from first start to final recovery is 87 minutes**, under the assumed evidence. When telemetry is sparse, record each episode's start as an **estimate or range** rather than fabricating second-level accuracy.

After a reopen, post-incident reporting must show **which data verified the first recovery** and **why that data missed or failed to prevent the recurrence**. That fuels monitoring and runbook improvements, not individual blame.

## 15. Blameless Postmortems and Runbook Improvements

Recurrence after RESOLVED offers high learning value. Good postmortem questions:

1. **When declaring recovery**, what data did the team have, which segments were checked, and how long was the observation window?
2. Was the **recurring impact** a new fault, the same mechanism incompletely resolved, or impact that never truly stopped?
3. What assumptions did the **temporary mitigation** make about config, traffic, dependencies, retries, and data?
4. Which **guard conditions** allowed the prior RESOLVED transition? Did it miss low-traffic regions, queues, data, or batch cycles?
5. Which **alert signal** detected the recurrence, how long did it take, and were alerts suppressed once the incident hit RESOLVED?
6. Did **notices and handoffs** make clear who was on duty after recovery and who would get paged if errors returned?
7. What changes do **runbooks and drills** need so the next team verifies recovery effectively and responds faster?

Outputs should be actions with owners, deadlines, and verification methods, for example:

| Finding | Improvement Action | Verification Method |
|---|---|---|
| Checked only aggregate success rate, missing low-traffic tenants. | Add per-key-tenant dashboards/alerts and representative synthetic tests. | Drill simulating single-tenant failure; confirm alert and recovery guard catch it. |
| Monitoring stopped when API turned green while queue still posed risk. | Add queue lag, reconciliation, and dead-letter checks to recovery checklist. | Run scenario with green API yet rising backlog; must block Resolved. |
| Paging muted too early upon Resolved. | Define post-recovery watch owner, cadence, and escalation channel on recurrence. | Drill alert firing after Resolved; measure acknowledgment/response time. |
| Two ICs unclear on reopen authority. | Document permissions, backup owner, decision templates, and linked-incident rules. | Drill shift handoff and confirm history is not overwritten. |
| Recovery notice sent yet recurrence went un-updated. | Build recurrence notice templates and remind Communications Lead on state change. | Drill status page updates and check phrasing matches certainty. |

You do not need to keep an incident **open forever** until every improvement action finishes; closure and follow-up progress must be managed separately. Yet **never use CLOSED to conceal ongoing impact**.

## 16. On-Shift Decision Checklist

- [ ] Is there **impact or risk crossing response thresholds** after confirmed recovery?
- [ ] Have **impact restarted**, **detected**, **reopened/declared**, and **public update** been kept as distinct timestamps?
- [ ] Is there technical/business evidence from appropriate sources, especially across previously affected regions/tenants?
- [ ] Is this **new impact**, **unhandled fallout**, **incomplete prior recovery**, or **alert noise**?
- [ ] Was the prior incident RESOLVED or CLOSED; does internal policy allow reopen or require a new linked ID?
- [ ] Has an IC/on-call taken ownership and **re-graded severity based on current impact**?
- [ ] Was a **reopen event** saved (actor, reason, evidence, timestamp, link) without deleting the first recovery history?
- [ ] Were correction notices sent to recipients of the prior recovery notice?
- [ ] Are there a mitigation plan, verification criteria, and a new stability window suited to the recurrence mechanism?
- [ ] Are there follow-ups to improve observability, runbooks, notices, and recurrence drills?

## 17. Self-Check Exercises and Answers

**Scenario 1.** A checkout incident hit RESOLVED at 14:00, not yet CLOSED. At 14:12, 10% of transactions in the same region fail again; traces show the newly enabled failover path lost connectivity. The IC verifies impact and holds authority. What should be done?

**Answer:** Reactivate response and **reopen the same incident** under policy permitting RESOLVED → RESPONDING, recording the recurrence timestamp and evidence. Re-evaluate severity, assign a Technical Lead, execute controlled mitigation, and announce the updated status. Do not stay RESOLVED just because recovery was confirmed earlier.

**Scenario 2.** A payment incident CLOSED three days ago. Today another deployment triggers the same retry bug and users cannot pay again. Is it the same episode because the root cause matches?

**Answer:** Not necessarily. This is a **new impact episode**; standard practice is to **create a new incident linked** to the old RCA per organizational policy, then coordinate and measure milestones separately. Sharing a root cause does not mandate sharing one incident ID.

**Scenario 3.** Monitoring completed and the IC marked RESOLVED. Two minutes later CPU spikes and an alert refires, yet checkout success rate stays healthy, synthetic tests pass, and no data corruption appears. Should you automatically reopen?

**Answer:** **No.** Triage the alert, check risks and other signals; if no impact/risk meets incident criteria, log the check outcome and address alert quality. Never infer a new incident from a single infrastructure metric alone.

**Scenario 4.** An incident hit RESOLVED at 11:00; at 11:20 reconciliation reveals one tenant has had wrong balances continuously since 10:30, even though aggregate dashboards looked normal. Are these definitely two separate episodes?

**Answer:** **Not conclusive.** Evidence suggests that tenant **may never have fully recovered**. Trigger an urgent data-incident response, check scope, record a reasoned historical correction to the recovered/impact timestamps, and evaluate reopening the existing incident or creating a linked one per policy. The postmortem must examine recovery guard coverage.

**Scenario 5.** An incident had two impact episodes of 20 minutes and 15 minutes, separated by 30 minutes of verified recovery. What is the cumulative downtime reported? Can the entire 65 minutes be called continuous downtime?

**Answer:** Total impact duration under these assumptions is **35 minutes**. Elapsed time from episode 1 start to episode 2 end is **65 minutes**; it must not be called continuous downtime because **30 minutes of verified stability** sat in between.

**Final principle:** After confirmed recovery, **any new impact must be recognized and handled at its current risk level**. Choose **reopen** when it belongs to the same wave or unstabilized recovery and policy permits; choose **a new linked incident** when it is an independent episode or the prior record is finalized per policy. In both cases, preserve decision history, re-verify recovery, and update communications thoroughly so every recurrence becomes an opportunity to strengthen the system.

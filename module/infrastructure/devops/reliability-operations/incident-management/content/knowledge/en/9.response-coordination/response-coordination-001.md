# Declaring an Incident and Creating a Unified Identifier

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between an **alert**, a **service incident**, and an **incident declaration decision**.
2. Use actual impact or credible risk to decide when to trigger the response process, even when the root cause is unknown.
3. Generate a **unique, stable incident ID** and link that ID to the coordination channel, timeline log, notifications, and postmortem.
4. Write a concise, verifiable declaration; assign a coordinator; and guide the response team's initial steps.
5. Properly handle common edge cases: duplicate alerts, simultaneous detection by multiple teams, severity changes, and merging or splitting incidents.

This lesson belongs to the **Response Coordination** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** competency: managing service incidents from detection, impact classification, Incident Command organization, investigation, and mitigation through recovery verification, communications, blameless postmortems, runbook improvements, and drills.

## 1. What Is Incident Declaration Actually?

**Incident declaration** is the formal decision that an observed phenomenon is degrading or has a credible potential to degrade a service significantly enough to activate coordinated response mechanisms. The declaration timestamp is an event on the operational timeline; afterward, the team establishes a commander, a central place for status updates, communication rules, and the next review cadence.

Three concepts must be distinguished:

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Signal/alert** | What did the monitoring system detect? | HTTP 5xx response rate exceeded the threshold for 3 minutes. |
| **Incident** | How are the service and users being impacted or put at risk? | A group of customers cannot complete checkout. |
| **Incident declaration** | Does the organization activate formal coordination and tracking? | On-call declares `SEV-2`, assigns ID `INC-20260416-0042`, and opens the coordination channel. |

An alert may be noise and never become an incident; conversely, an incident may be reported by customer support or users before monitoring fires an alert. **You do not need to know the root cause to declare an incident.** Recording "under investigation" is more accurate than guessing a culprit.

Timely declaration solves three problems: multiple people troubleshooting without a single point of coordination; information scattered across separate chats; and missing decision timestamps that leave investigation, communications, and post-incident review without evidence.

## 2. When Should You Declare?

Specific rules must come from the organization's severity policy, SLOs/SLAs, and runbooks. When no absolute threshold exists, the on-call engineer must weigh **impact severity, rate of spread, signal confidence, and coordination needs** simultaneously.

### 2.1. Signals Usually Strong Enough to Trigger Immediate Evaluation

| Situation | Signs to Check | Recommended Handling |
| --- | --- | --- |
| Core function outage | Login, payment, or essential APIs fail across multiple sessions | Assess scope; declare early if impact is ongoing. |
| Significant reliability degradation | Errors, latency, backlog, or timeout rate rising; rapid SLO burn | Compare against baseline, affected region, and urgency of action. |
| Risk of spread | Shared components, control plane, DNS, or primary database showing instability | May declare before all users are affected if risk is credible. |
| User or support reports | Multiple independent reports at the same time about the same failing behavior | Perform minimal verification using requests, traces, logs, or functional checks. |
| Security or data integrity event | Suspected data leak, data corruption, or unauthorized access | Activate restricted-access security channels and procedures; do not expose sensitive details publicly. |
| Single alert with no evidence of impact | Brief spike on one pod that self-recovers | Monitor per runbook; declaration is not necessarily required yet. |

The signs in the table above are **examples for decision-making**, not mandatory thresholds for every service. Imperfect confidence in an initial report is not a default reason to delay when potential impact is high.

### 2.2. Do Not Confuse "Declaration" with "Severity Classification"

Declaration answers **whether to open a formally managed incident**. Severity answers **what the current response priority level is**. Initial severity is an assessment that can be adjusted; the incident ID remains unchanged when severity changes.

An illustrative classification example:

| Level | Impact Characteristics | Typical Coordination Cadence |
| --- | --- | --- |
| `SEV-1` | Critical service down broadly, severe damage or risk | Mobilize Incident Commander and essential teams immediately; frequent updates. |
| `SEV-2` | Critical function significantly degraded but not completely down broadly | Form coordination group, identify mitigation options, and update on schedule. |
| `SEV-3` | Limited impact, workaround available, controllable risk | Clear single owner; lighter process may be used. |

**Note:** Level names, response times, and activation conditions are internal policies of each organization. Do not infer fixed numbers from this illustrative table.

Three questions can be used for a quick decision:

1. Are users or critical operational objectives currently impacted or at credible risk?
2. Are multiple teams, prioritized coordination, centralized communications, or emergency mechanisms needed for mitigation?
3. If we wait a short period to be "certain," could the damage or recovery time increase significantly?

If the answer to question 1 and either of the other two is "yes," favor declaring under on-call authority, even if the severity is initially provisional. If unclear, the on-call engineer logs assumptions, quickly consults the backup commander, and sets a re-evaluation checkpoint; avoid leaving an indefinite "looking into it" state.

## 3. Who Has Authority to Declare and Who Coordinates?

Organizations must define **who has authority to make decisions while on call**, so incidents do not stall waiting for an offline manager. A reference model:

| Role | Responsibilities at Declaration Time |
| --- | --- |
| **Detector / on-call** | Gather minimal evidence, perform initial assessment, declare per policy or escalate to an authorized person, issue/attach incident ID. |
| **Incident Commander (IC)** | Take command of coordination, lock in priority objectives, assign roles, maintain update cadence, and make major decisions. |
| **Operations Lead** | Lead investigation, isolate impact, execute mitigation options within the scope agreed with the IC. |
| **Communications Lead** | Maintain internal updates; coordinate external messaging per the active approval workflow. |
| **Scribe / timeline keeper** | Record timestamps, facts, decisions, owners, and links to evidence. |

In small incidents, one person may temporarily wear multiple hats; **they must state explicitly which roles they are covering** and hand them off when the appropriate people join. The initial declarer does not have to remain IC for the entire incident.

If the IC has not yet acknowledged handoff, the on-call engineer or the person designated in the runbook acts as interim coordinator. Waiting for role confirmation must not delay recording the declaration.

## 4. Unified Identification: One Incident, One Canonical ID

### 4.1. Why Is a Stable Incident ID Needed?

In the same event, monitoring has an alert ID, the ticketing system has an issue ID, chat has a channel ID, and the status page has its own incident ID. All of these may exist, but **they should not compete to be the canonical incident ID**.

The canonical incident ID is the key used to link:

- The declaration record and severity across updates.
- The Incident Command channel, meeting links, tickets, dashboards, logs, and timeline.
- Status notifications, mitigation history, and recovery verification.
- Postmortem reports, action items, and subsequent replay/rehearsal drills.

An **illustrative** convention example: `INC-YYYYMMDD-NNNN`, where `YYYYMMDD` is the date **in UTC** when the ID is issued and `NNNN` is a sequential number issued centrally for that day.

`INC-20260416-0042` might carry the short title "Elevated payment errors in Southeast Asia." **The ID is the immutable key; the title is a description that can be updated as impact becomes clearer.** Do not put unverified root causes, emails, phone numbers, usernames, or confidential data into the ID or public channel names.

Date conventions, prefixes, and lengths may vary across organizations; what matters is **uniqueness, immutability, searchability, and consistency across tools**.

### 4.2. How to Issue IDs Without Collisions

Safe procedure:

1. **Check open records** by time window, service, and symptoms to avoid issuing two IDs for the same incident.
2. If no matching incident exists, request the **registry/incident-management tool** to create a record and issue an ID via an atomic operation. A local counter on a personal machine or concatenating timestamps alone does not guarantee uniqueness when multiple people act concurrently.
3. Use deduplication on retries if the tool supports it (such as an `idempotency_key` bound to the same creation request).
4. Copy the canonical ID into notification titles, tickets, coordination channels, and the timeline; add bidirectional links from tools back to the primary record.
5. When two teams declare simultaneously, agree on one record as **canonical** and mark `duplicate_of`/`merged_into` on the other. Preserve history and redirect links; do not silently delete traces.

A format validation pattern if the system chooses the exact convention above:

```regex
^INC-[0-9]{8}-[0-9]{4}$
```

The expression only validates **format**; it does not prove the ID was issued, is unique, or is valid in the registry.

When the registry is unavailable, open an emergency channel and use a **temporary** ID that clearly states the source and issuer (for example `TEMP-payments-oncall-20260416T0212Z`). When the system recovers, issue a canonical ID, record the "temporary ID → canonical ID" mapping, update links, and keep the alias searchable. Do not invent official sequence numbers that risk collision.

### 4.3. Minimum Fields of an Incident Record

| Field | Meaning | Example |
| --- | --- | --- |
| `incident_id` | Immutable canonical ID | `INC-20260416-0042` |
| `title` | Summary of known symptoms/impact | "Elevated payment error rate" |
| `declared_at` | Formal activation timestamp with timezone | `2026-04-16T09:12:00+07:00` |
| `detected_at` | First detection timestamp, may differ from declaration time | `2026-04-16T09:09:00+07:00` |
| `severity` | Current level, subject to change | `SEV-2 (provisional)` |
| `state` | Operational lifecycle state | `INVESTIGATING` |
| `impact` | Who is affected, where, what phenomenon; separate facts from estimates | "Subset of APAC transactions failing with 5xx" |
| `commander` / `owner` | Person responsible for coordination | "Payments on-call (interim IC)" |
| `coordination_url` | Canonical coordination location | Response channel/room URL |
| `timeline_url` | Chronological log | Incident record URL |
| `next_update_at` | Next scheduled update checkpoint | `2026-04-16T09:27:00+07:00` |

Lists of affected services, regions, quantitative impact metrics, and dashboard links can be added as evidence emerges. Do not delay declaration just because optional fields are not yet filled. System timestamps should be stored in ISO 8601 with offset or UTC; when communicating with teams in Vietnam, `ICT (UTC+07:00)` may be displayed with the timezone explicitly stated.

## 5. Practical Workflow from Signal to Incident Command

```mermaid
flowchart TD
    A["Detect signal or user report"] --> B["Verify impact and check open incidents"]
    B --> C{"Does a canonical incident already cover this phenomenon?"}
    C -- "Yes" --> D["Attach evidence to existing incident, notify IC"]
    C -- "No" --> E{"Meets activation criteria / significant risk?"}
    E -- "Not yet" --> F["Monitor per runbook and set re-evaluation checkpoint"]
    E -- "Yes" --> G["Declare, choose provisional severity, and issue ID"]
    G --> H["Assign IC, open channel and timeline record"]
    H --> I["Notify internally: impact, actions, next update"]
    I --> J["Investigate, mitigate, update, and re-evaluate severity"]
    F --> B
```

A practical sequence for the first minute, with **illustrative checkpoints**, not replacing internal SLAs:

1. **Detect and quickly verify:** look at independent signals when possible (error rate, synthetic check, customer reports), identifying the service, region, and earliest known start time.
2. **Check for duplicates:** look up open incidents; if one already exists, join under the same ID rather than opening a competing coordination stream.
3. **Declare:** clearly record "Declared," declaration timestamp, initial severity, and rationale based on impact or risk.
4. **Establish a single point of control:** issue the canonical ID, assign an IC or interim IC, open the channel and timeline, and notify required teams.
5. **Set objectives and the next checkpoint:** the IC locks in priorities to protect users, reviews mitigation options, and sets the next update time. If customers are affected, the Communications Lead prepares messaging per policy.

Do not turn this step into a "root-cause meeting" before mobilizing. The initial priority is **identifying impact, protecting users, mitigating, and maintaining a shared operational picture**.

### 5.1. Declaration Template in the Internal Channel

```text
[DECLARE] INC-20260416-0042 | SEV-2 (provisional)
Declared at: 2026-04-16 09:12 ICT (UTC+07:00)
Service: Payments API | State: INVESTIGATING
Observed: 5xx rate elevated above baseline since ~09:09 ICT.
Known impact: Subset of APAC transactions failing to complete.
Unverified: Root cause; exact percentage of affected customers.
IC: Payments on-call (interim), awaiting handoff.
Coordination channel: <internal link>
Timeline/canonical record: <incident INC-20260416-0042 link>
Immediate actions: Isolate by region/version; evaluate rollback.
Next update: before 09:27 ICT.
```

The declaration should distinguish **verified observations**, **estimates**, **hypotheses**, and **unknowns**. Do not write "caused by the new deployment" if temporal correlation has not been verified. If personal data or security data is used for investigation, place it only in appropriately authorized locations.

### 5.2. Notifications, Channels, and Sources of Truth

- **Incident registry/record** holds the ID, severity, state, owner, and links; this is the canonical lookup point.
- **Coordination channel** is used to make decisions, state action owners, and confirm progress.
- **Timeline** records events and evidence chronologically; distinguish "event occurred at" from "recorded at."
- **Status page or customer notification** may have its own display ID but must link to the canonical incident in the internal system; publication follows Communications Lead authority.
- **Engineering tickets** may be created later; a ticket number does not replace the incident ID.

A helpful rule: in every official update, start with the **same incident ID**. In every major decision, record **who decided, based on what evidence, when, and what the next action is**.

## 6. End-to-End Scenario: Payment Errors After a Change

Suppose an e-commerce system has a Payments API, a transaction processing queue, and a monitoring dashboard. In this scenario, the numbers are for learning purposes only.

| Time (ICT) | Observation or Action | Effect |
| --- | --- | --- |
| **09:09** | Dashboard shows Payments API 5xx rising from ~0.3% to 18%; synthetic checkout begins failing. | At least two sources of evidence; urgent assessment needed. |
| **09:10** | On-call verifies no incident is open for the same symptom; CS reports additional failed transactions. | Reinforces impact evidence, avoids duplicate records. |
| **09:12** | On-call declares provisional `SEV-2`; registry issues `INC-20260416-0042`. | Begins coordinated response, records `declared_at`. |
| **09:13** | Opens coordination channel, pins dashboard, assigns interim IC and Operations Lead. | Single point of coordination, separates command from execution. |
| **09:16** | Hypothesis: latest change might be related; not yet concluded. | Team checks the change and mitigation options in parallel. |
| **09:20** | IC approves controlled rollback per runbook; records executor and result. | Traceable mitigation action. |
| **09:26** | Error rate drops; IC shifts to monitoring instead of declaring immediate recovery. | Must verify functionality, backlog, and residual impact. |
| **09:40** | Metrics stabilize and checkout tests pass; IC records recovery confirmation and updates state. | Keeps the same incident ID until the lifecycle closes. |

At 09:12, the cause is unknown, yet declaration is justified because an essential function is clearly degraded. By 09:20, the hypothesis may turn out right or wrong; **the identifier does not change with the hypothesis**. When lowering severity, transitioning states, or writing the postmortem, `INC-20260416-0042` is still used.

Abridged timeline example:

```yaml
incident_id: INC-20260416-0042
title: "Elevated 5xx errors on Payments API"
declared_at: "2026-04-16T09:12:00+07:00"
detected_at: "2026-04-16T09:09:00+07:00"
severity: SEV-2
state: MONITORING
impact: "Subset of APAC payment transactions failing"
timeline:
  - at: "2026-04-16T09:12:00+07:00"
    event: "Declared"
    by: "payments-oncall"
  - at: "2026-04-16T09:20:00+07:00"
    event: "Started rollback per IC decision"
    by: "operations-lead"
  - at: "2026-04-16T09:26:00+07:00"
    event: "Error metrics decreased; moved to monitoring"
    by: "incident-commander"
```

This YAML snippet is an **operational record example**, not the lesson metadata schema, and does not require every system to implement the exact same field names.

## 7. Confusing Edge Cases

### Two Teams Declare Simultaneously

Suppose Payments and API Gateway both observe a wave of errors and generate two IDs. The IC must check **the time window, causal/dependency evidence, scope, and recovery tasks**. If it is truly the same incident, select one canonical ID and mark the other record as duplicate/merged. Audit history, old links, and people already notified must continue to work. If the two are independent failures requiring different recovery plans, keep both IDs and add a `related_incidents` link.

### One Incident Involving Multiple Services

Do not automatically issue additional IDs just because multiple services fire alerts. If there is a shared coordination and recovery strategy, one incident listing affected services may be appropriate. If they are independent events with separate command, timelines, or recovery cycles, create separate incidents and link parent–child or related relationships per policy.

### Severity Changes

When broader impact is discovered, update `SEV-2 → SEV-1` in the same record, logging the timestamp, rationale, and decision-maker; re-notify stakeholders per policy. Lowering severity also requires evidence. **Do not create a new ID just because severity changed.**

### False Declaration or Late Detection

If an incident was declared but investigation shows no actual impact, close it with an appropriate resolution (for example `false alarm`), document the reason, and improve alert thresholds. If an incident is detected some time after it began, keep `detected_at`, `started_at` (if estimable), and `declared_at` separate; do not backdate the declaration time to make response appear faster.

### Recurrence After Recovery

If the same symptoms return right during monitoring and the prior recovery was not firmly verified, the IC considers continuing or reopening the existing incident per policy. If recovery was confirmed, the incident was closed, and after an independent interval a new event occurs, a new ID is usually created and linked with `recurrence_of`. The decision must be based on lifecycle and evidence, not service name alone.

### Coordination Tool Unreachable

Prioritize emergency communication on the designated fallback channel and keep a temporary timeline with an assigned owner. Once the registry returns, reconcile IDs and backfill event timestamps using the original occurrence times. Never lose logs, and never post sensitive data onto an unprotected fallback channel.

## 8. Quality Criteria and Pitfalls to Avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Waiting for root cause before declaring | Delayed mobilization and prolonged impact | Declare based on impact/risk; mark cause as unknown. |
| Each team invents its own code in chat | Fragmented timeline, duplicated work, inaccurate reporting | Use the registry and one canonical ID; attach aliases if merged. |
| Naming the incident after an unproven culprit | Biases investigation and spreads misinformation | Use a title describing symptoms or impact. |
| Omitting timezone or next update checkpoint | Hard to reconstruct events and align across teams | Use ISO 8601 timestamps with offset; state the next update time. |
| Having an ID without an IC | Unprioritized actions and ambiguous authority | Assign an interim IC, then perform a recorded handoff. |
| Changing ID on severity change or rollback | Breaks links to postmortem and metrics | Keep ID immutable; update only attributes/state. |
| Sending external updates without authorization | Unverified claims or sensitive detail leaks | Route through Communications Lead and publication policy. |

Process quality can be tracked via: **time from detection to declaration**, percentage of incidents with clear ID and IC, number of duplicate records needing reconciliation, on-time update rate, and timeline completeness. Measure to improve systems and runbooks; never use a single metric to blame individuals. An unusually low metric should also be checked to see whether teams are hesitant to declare.

## 9. Ready-to-Use On-Call Checklist

Before transitioning from detection to deep technical troubleshooting, the coordinator confirms:

- [ ] There is a signal/report and an evidence-based description of impact or risk.
- [ ] Open incidents were checked to avoid creating a duplicate incident.
- [ ] A decision was made to declare, or the rationale for continued monitoring with a re-evaluation checkpoint was recorded.
- [ ] If declared: there is a **canonical ID**, declaration timestamp with timezone, and provisional severity.
- [ ] There is an **IC or interim IC**, a coordination channel, and a primary timeline record.
- [ ] The initial notice separates known facts, unknowns, and immediate actions.
- [ ] A communications owner, next update checkpoint, and severity escalation rules are established.
- [ ] Tickets, dashboards, status page, and other documents link back to the same incident ID.
- [ ] Subsequent decisions and state transitions are logged with timestamps and owners.

## 10. Practice and Self-Assessment

**Exercise A — Declaration decision.** Within 4 minutes, checkout error rate spikes in one region, synthetic checks fail, and customer support reports multiple incomplete transactions. No data yet confirms the cause. What do you do first?

*Suggested answer:* Check open incidents, quickly verify impact, declare per policy if thresholds/risk warrant it; issue a canonical ID, set a provisional severity, assign an IC, and send the first update. Cause investigation can proceed in parallel; do not wait for root cause confirmation.

**Exercise B — Choosing a canonical ID.** The Database team opens `INC-20260416-0042`; the Payments team opens `INC-20260416-0043` for symptoms in the same timeframe. Should you merge them immediately just because the timing overlaps?

*Suggested answer:* No. Compare causal/dependency evidence, impact scope, recovery path, and coordination ownership. If it is the same incident, merge per procedure and preserve aliases. If they are two independent incidents, keep both IDs and link them.

**Exercise C — Drafting the initial notice.** Write a 6–8 line update containing the ID, declaration time, provisional severity, known impact, unknowns, IC, coordination channel, and next update time. Ask a teammate to check whether a latecomer can understand the current status and know where to join.

### Review Questions

1. Why can an incident be declared before a root cause is identified?
2. When escalating from `SEV-2` to `SEV-1`, which elements change and which must remain unchanged?
3. Are a timestamp, ticket ID, and channel name sufficient as a canonical identifier? Why or why not?
4. What should you do when two teams issue IDs simultaneously or when the registry is unavailable?
5. Why should **detection**, **impact start**, **declaration**, and **recovery** timestamps be recorded separately?

**Expected outcome:** Learners can turn an incomplete signal into **a well-founded declaration, a unified identifier, and a clear coordination point**; enabling the team to execute fully traceable investigation, mitigation, communication, and recovery verification.

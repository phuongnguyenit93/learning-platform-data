# Setting Update Cadence Based on Severity and Live Developments

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what **update cadence** means in Incident Command and why incidents require scheduled status checkpoints alongside event-driven alerts.
2. Set update cadences based on **severity, impact scale, rate of change, uncertainty, response phase, and each audience's needs**, rather than forcing one fixed interval on everything.
3. Distinguish **internal command checkpoints, individual task report-back times, stakeholder updates, customer updates**, and **recovery ETA**.
4. Identify triggers requiring **immediate off-schedule updates**; adjust cadence when severity escalates/de-escalates or when transitioning to recovery monitoring.
5. Write consistent updates when news arrives, when nothing new is confirmed, when metrics conflict, when monitoring loses data, or when an update owner is unavailable.
6. Sustain and evaluate update mechanisms from incident declaration through recovery confirmation, handoff, and blameless postmortem.

This lesson belongs to the **Response Coordination** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** competency: managing service incidents from detection, impact classification, and Incident Command organization through investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvements, and drills. Update cadence keeps **one shared operational picture** while multiple teams act concurrently.

> **Core Principle:** Commit to **when the next update will arrive** even before knowing when the service will recover. High-impact developments must be reported **as soon as verified enough to act on**, while periodic checkpoints prove response remains actively coordinated.

## 1. What Is Update Cadence?

**Update cadence** is the schedule and rule set governing information releases across the incident lifecycle. It consists of:

- **Frequency/cadence:** expected interval between consolidated status updates.
- **Next checkpoint (`next_update_at`):** concrete timestamp when recipients can expect a new bulletin.
- **Accountable owner:** who compiles, approves, and sends the update.
- **Audience/channel:** response command, technical teams, customer support, leadership, partners, or end users.
- **Schedule-breaking triggers:** developments that must be announced immediately rather than waiting for the next tick.
- **Cadence-adjustment rules:** when severity, impact, risk, or phase shifts, who decides to adjust and how it is announced.

Update cadence is **not** a mandatory meeting forcing every engineer to stop working and talk. The IC can synthesize updates via an action board, structured messages, and brief syncs; teams keep investigating or mitigating unless their input is directly required.

Good response combines **periodic scheduling** and **event-driven urgent paths**. Relying solely on schedules communicates critical shifts too late. Communicating only upon news leaves stakeholders unable to tell active work from lost contact.

### 1.1. Each Cadence Answers a Different Question

| Cadence Type | Question Answered | Primary Publisher |
| --- | --- | --- |
| **Task report-back (`report_by`)** | Where does task A stand; any evidence, blockers, or decisions needed? | Individual task owner to Ops/IC. |
| **Command sync / SITREP** | How have overall impact, priority objectives, risks, and next actions changed? | IC or delegated Scribe; IC owns decision content. |
| **Internal stakeholder updates** | What do dependent teams, CS, business ops, or managers need to coordinate? | Communications Lead (Comms) with IC. |
| **Customer / status page updates** | Which service is impacted, what mitigation progress exists, what safe guidance applies, and when is the next update? | Policy-authorized publisher with Comms. |
| **Event-driven urgent alert** | Did a critical shift occur requiring immediate action or correction of published info? | Discoverer alerts IC/owners immediately; Comms updates audiences after needed verification/approval. |
| **Shift handoff** | Does the incoming owner have current state, decisions, and committed update deadlines? | Outgoing and incoming ACKed owners, updated by IC/Scribe. |

These cadences may coincide in time, yet **that does not mean sending the exact same message to everyone**. Different audiences need different detail levels and access scopes, while **the underlying verified facts must remain consistent**.

### 1.2. Timestamps That Must Never Be Conflated

- `detected_at`: when the signal was detected.
- `declared_at`: when the incident was formally declared.
- `as_of`: effective time of the state described in the summary.
- `observed_window`: time span covered by cited metrics.
- `published_at`: when the bulletin was actually sent/posted.
- `next_update_at`: committed time for the next update.
- `report_by`: when a task owner must report status.
- **Recovery ETA:** estimated time until service meets recovery criteria, stated only with sound basis.

For example, "SITREP `as_of 09:20`, metrics window `09:15–09:19`, published `09:22`, next update `09:32 ICT`" is unambiguous. **`09:32` is an update deadline, not a recovery promise**.

Store ISO 8601 timestamps with offsets or UTC in systems (e.g., `2026-04-16T09:22:00+07:00`). Display **ICT (UTC+07:00)** for teams in Vietnam. Across multiple timezones, anchor to one canonical timezone and avoid vague phrases like "in ten minutes" without an absolute time.

## 2. Basis for Choosing Cadence: Severity Plus Live Reality

Severity is a sensible starting point: severe incidents usually demand **more frequent decisions and status sharing**. Yet severity alone is insufficient to pick cadence.

A rapidly spreading `SEV-2` showing potential data loss may require immediate tight cadence matching a higher level before formal reclassification finishes. Conversely, after mitigation stabilizes, a long-tail monitoring incident may loosen command sync frequency while still honoring customer update promises.

### 2.1. Variables to Weigh

| Variable | When to Tighten Cadence? | When to Consider Loosening Cadence? |
| --- | --- | --- |
| **Severity and impact scale** | Core functions down broadly, high financial/data/user impact | Impact contained and scope narrowing with evidence. |
| **Rate of change** | Error rate, latency, backlog, or affected regions shifting fast | Metrics stable across a valid observation window. |
| **Uncertainty and risk** | Data integrity, blast radius, or mitigation effectiveness unclear | Core hypotheses/risks checked and guardrails active. |
| **Phase** | Just declared, choosing mitigation, running high-risk production edits | Post-mitigation monitoring with no signs of recurrence. |
| **Team count and dependencies** | Multiple teams making coordinated decisions on shared resources | Owners, actions, and dependencies clear; mostly async verification. |
| **Audience needs** | CS needs safe guidance, heavy customer impact, business decisions pending | Only scheduled monitoring checkpoints remain, no urgent action needed. |
| **Policy / compliance** | SLOs, SLAs, status page commitments, or notification obligations mandate intervals | Loosen only if policy allows and revised schedule is announced. |

Some variables pull in opposite directions. For instance, the IC wants rapid updates to decide on rollback, yet forcing every SME to write long reports every few minutes **slows remediation**. Solve this with short delta updates, single workstream leads, and immediate urgent-event reporting—tuning format and channel rather than mechanically multiplying meetings.

### 2.2. Reference Cadence Matrix, Not a Rigid Mandate

The table below is **strictly a runbook-design example**. Its intervals are not universal industry rules and do not replace your organization's severity policy, SLOs/SLAs, customer contracts, or legal obligations.

| Illustrative State | Internal IC / SITREP Sync | Stakeholder / Customer Bulletin* | Operational Approach |
| --- | --- | --- | --- |
| **SEV-1, major impact & fast-moving** | May need short updates every **5–10 minutes** plus immediate event alerts | E.g., **15–30 minutes**, or faster per policy and impact | IC prioritizes status, decisions, blockers; Comms keeps current facts ready. |
| **SEV-2, significant impact, steady coordination** | E.g., **10–20 minutes** | E.g., **30–60 minutes** if policy requires messaging | Track task `report_by` and tighten fast if risk rises. |
| **SEV-3, limited/contained impact** | Milestone-based or e.g., **30–60 minutes** while active | Per impact thresholds and publication rules | Skip unnecessary meetings; retain clear owners and check times. |
| **Mitigated, verifying / monitoring** | Per observation window and recurrence risk | Keep promised checkpoints; update status once evidence suffices | Specify who monitors and what triggers returning to tight cadence. |

\* Not every incident warrants a public status page post. **Once an update commitment is made to an audience**, honor it or announce a revised schedule under proper authority. Organizations may use completely different bands; **data/security risks and legal regulations** may require separate, access-restricted notification workflows.

Illustrative figures highlight one relationship: **internal decision cadence** is usually tighter than **external updates** because audiences require different granularity. Never infer that internal bulletins must always wait 5 minutes or external notices must always lag.

### 2.3. Never Treat Cadence as an End in Itself

Cadence exists to **cut impact duration, reduce uncertainty, and sustain stakeholder trust**. A "every 5 minutes" rhythm hurts if the IC interrupts Ops just to ask the same question again. Improve signal-to-noise by:

- Requesting only **deltas since the last update**, not the entire timeline.
- Letting owners post async paragraph updates for Scribe/IC synthesis.
- Separating short blocker-clearing calls from status page updates.
- Keeping one canonical source of facts linking dashboards and timeline.
- Routing non-urgent stakeholder questions to Comms so Ops stays focused.

## 3. Classifying Events That Require Immediate Notification

**Event-driven updates** take priority over scheduled ticks whenever an event alters actions, risk assessments, or previously published claims. This need not be a long SITREP: the discoverer sends a crisp signal, the IC coordinates decisions, and Comms updates relevant audiences.

### 3.1. Typical Immediate Triggers

| Event | Who Must Be Notified Immediately? | Minimum Content |
| --- | --- | --- |
| Impact spreads to new region/service or spikes sharply | IC, Ops, service owners; Comms if messaging affected | Source, timestamp, new scope, certainty level, immediate action. |
| Potential data loss, duplication, or exposure found | IC, Data Safety/Security leads, and Ops per playbook | Access-appropriate evidence, guardrails, actions to halt, authorized deciders. |
| Severity changes or policy triggers escalation | IC, coordination role holders, Comms, management contacts | Old/new level, rationale, timestamp, impact on cadence and staffing. |
| Mitigation ineffective or worsens system | IC, Ops, owners of conflicting actions | Before/after measurements, stop conditions, revert/escalation plan. |
| Major production change decision made | IC, Ops, Scribe; Comms if customer-visible | Option, approval authority, executor, blast radius, measurement points. |
| Key evidence disproves active hypothesis | IC, Investigation/Ops | Source, eliminated hypothesis, plan implications. |
| Mitigation/recovery criteria met, or recurrence occurs | IC, Ops, Comms | Evidence, verification window, residual risks, official state. |
| Primary comms channel or incident tool fails | IC, Scribe, Comms, active responders | Fallback channel, owner, next checkpoint, timeline backfill plan. |

**Access-control rule:** for suspected security, personal data, or legally sensitive events, use designated playbooks and restricted channels. "Report immediately" never means publishing unapproved sensitive details publicly; high-level service impact can be communicated appropriately while evidence stays restricted.

### 3.2. Major Event Between Two Scheduled Ticks: How to Handle the Clock

Suppose the next internal bulletin is promised at **09:30 ICT**, and at **09:23** Ops discovers the rollback introduced new errors:

1. Discoverer posts `[RISK]` or `[EVENT]` in the primary channel **immediately**.
2. IC decides next actions, updates SITREP, or sends a brief alert with verified facts.
3. Comms checks which audiences need immediate updates per policy—never holding them until 09:30 if safety guidance changes.
4. **The 09:30 checkpoint stays active unless explicitly rescheduled.** A 09:23 urgent update does not automatically erase the 09:30 promise.
5. If IC/Comms sets a new cadence, announce the exact revised checkpoint, channel, and owner.

This avoids a classic error: sending an off-cycle bulletin and silently resetting the clock while customers/CS wait at the promised time for an update that never arrives.

## 4. Setting Cadence at Incident Declaration

A sequence fit for runbooks:

1. **Check policy:** look up active severity, status-page/contract requirements, and per-audience cadences. If severity is provisional, apply cautious risk judgment and review once evidence arrives.
2. **Assign owners:** IC sets command cadence; Comms owns stakeholder/customer schedules; Ops/Investigation set task `report_by` times. Scribe maintains timeline.
3. **Pick the first checkpoint:** concrete timestamp with timezone; never write "will update soon" open-endedly.
4. **Link sources:** incident ID, channel, current SITREP, verification metrics, decisions, and open task list.
5. **Announce immediate triggers:** spreading impact, severity shift, data risk, failed rollback, confirmed recovery.
6. **Sanity-check feasibility:** did owners ACK, are backups ready, do Ops deadlines arrive early enough for Comms to synthesize?
7. **Log in the incident record:** timestamps, cadence, owners, links, and criteria for changing cadence.

### 4.1. Initial Cadence Notice Template

```text
[UPDATE CADENCE] INC-20260416-0042 | 09:15 ICT (UTC+07:00)
Severity: SEV-2 (provisional) | State: INVESTIGATING
IC: @ic-oncall (ACKed)
Command channel SITREP: next update before 09:25 ICT, owner @ic-oncall
Ops/Investigation: key tasks report back before 09:23 ICT,
  or IMMEDIATELY if impact spreads or transaction risk appears.
CS/stakeholder bulletin: before 09:30 ICT, owner @comms-oncall (ACKed)
Status page: per organizational publication policy and approval;
  Comms will confirm schedule if activated.
Immediate triggers: data risk, severity change, worsening mitigation,
  service recurrence, or recovery verification.
Source of truth: <incident record/SITREP> | Timeline: <link>
```

This template illustrates the mechanism. If Comms has not ACKed yet, do not list them as confirmed owner: the IC assigns interim coverage and pages backup. If business commitments mandate faster notices, honor those commitments.

### 4.2. Staggering Task Deadlines to Feed Publishing Deadlines

Suppose the IC needs a SITREP at **09:25** and Comms updates CS at **09:30**. Never set technical owners' first `report_by` at **09:30**, leaving Comms zero time to verify or get approval. Coordinate instead:

| Illustrative Checkpoint | Owner | Deliverable |
| --- | --- | --- |
| **09:21** | Investigation | Latest evidence, unknowns, confidence level. |
| **09:23** | Ops | Actions executed, measured effect, risks, IC decisions needed. |
| **09:25** | IC / Scribe | Lock SITREP and immediate objectives. |
| **Before 09:30** | Comms and approver | Audience-appropriate bulletin drafted and approved. |
| **09:30** | Comms | Send committed CS update; state next checkpoint. |

This is not a rigid waterfall: if an emergency surfaces at 09:19, every relevant role gets notified immediately.

## 5. Structure of a Brief Yet Actionable Update

An Incident Command SITREP must let the IC answer: **what is current impact, what changed since last time, who is doing what, what needs deciding, and when do we learn more?**

Core sections:

| Field | Requirement |
| --- | --- |
| **ID, severity, state, `as_of`** | Matches incident record; includes timezone. |
| **Impact and trend** | Affected services/users/regions; metrics cite units, denominators, and windows. |
| **New since last update** | New findings, technical changes, impact shifts, or risks. |
| **Confirmed vs unknown** | Separates verified facts, estimates, and hypotheses. |
| **Actions and owners** | Active tasks, outcomes, blockers, pending decisions. |
| **Guardrails** | Prohibited actions without authorization; major risks watched. |
| **Next update** | Specific timestamp and accountable owner. |
| **Evidence links** | Timeline, dashboards, decisions, authorized tickets. |

### 5.1. Update Showing Progress

```text
[SITREP] INC-20260416-0042 | as of 09:25 ICT
Severity: SEV-2 | State: MITIGATING
Impact: APAC checkout still seeing errors; some transactions fail to complete.
Evidence: Gateway 5xx fell from ~16% (09:15–09:19)
          to ~9% (09:22–09:24); synthetics still failing in one region.
New: Rollout halted and partial traffic shift applied per decision D-03.
Unknown: Callback backlog and transaction integrity remain under reconciliation.
In progress: @ops-lead measuring post-change; @db-oncall checking timeouts/commits.
Risk: Do not batch-replay before safety verification and approval.
Decision needed: Expand traffic shift? Ops reports proposal before 09:29.
Next SITREP: 09:35 ICT | Record/timeline: <link>
```

**"Error rate fell" does not equal "service recovered."** Verify user journeys, observation durations, queues, transactions, and runbook-specific criteria.

### 5.2. Keeping Commitments When Nothing New Was Found

```text
[SITREP — NO MATERIAL CHANGE] INC-20260416-0042 | 09:35 ICT
No verified changes to impact or severity since 09:25.
Ops continues monitoring traffic shift; DB continues callback reconciliation.
Insufficient evidence to confirm recovery; all guardrails remain active.
Blocker: Awaiting callback queue logs within approved access scope.
Blocker owner: @queue-oncall, reporting back before 09:40.
Next SITREP: 09:45 ICT | Timeline: <link>
```

"No change" still delivers value when it states **active work, what is blocking, and the next checkpoint**. Never copy-paste stale metrics under a fresh timestamp if underlying sources aged out or actions shifted.

### 5.3. Conflicting Facts or Missing Telemetry

```text
[SITREP — INCOMPLETE EVIDENCE] INC-20260416-0042 | 09:45 ICT
Gateway 5xx declined per 09:39–09:43 metrics; cannot confirm end-to-end
checkout as Singapore synthetic still fails 4/5 attempts.
Cluster B telemetry missing since 09:41; cannot conclude cluster B healthy.
Owner: @ops-lead checking region/client segmentation and collector lag.
Remaining in MITIGATING, not declaring RESOLVED.
Next update: 09:55 ICT or immediately if impact widens.
```

**Never equate "no data" with "no errors."** When measurement sources degrade, state the limitation explicitly and assign someone to obtain alternative evidence.

## 6. Adapting Cadence Across Response Phases

Response typically moves through distinct phases. Cadence should be **re-evaluated** at evidence-backed phase transitions:

```mermaid
flowchart TD
    A["Declare incident: choose initial cadence by policy/severity"] --> B["Investigating: issue SITREPs, track task report_by"]
    B --> C{"Did impact or risk change significantly?"}
    C -- "Yes" --> D["Report immediately, review severity, tighten cadence if needed"]
    D --> B
    C -- "No" --> E["Mitigating: measure before/after, keep fitting cadence"]
    E --> F{"Impact reduced and safe enough to monitor?"}
    F -- "Not yet" --> B
    F -- "Yes" --> G["MONITORING: announce new cadence and revert triggers"]
    G --> H{"Recurrence or verification check failed?"}
    H -- "Yes" --> D
    H -- "No" --> I["Confirm recovery per runbook, Comms sends final notice"]
    I --> J["Close incident schedule, hand off post-incident follow-ups"]
```

### 6.1. Newly Declared or Rapidly Worsening Phase

Prioritize **short, frequent, decision-oriented updates**. The IC needs current impact, ACKed teams, blocked tasks, and proposals awaiting approval. If signal volume spikes, delegate consolidation to Scribe; Ops reports deltas and risks only.

Too slow a cadence leaves teams unaware of active changes. Too fast a cadence fragments critical engineering work; tune interval to rate of change and real team capacity.

### 6.2. Actively Mitigating

Set **action-linked checkpoints**: pre-change, immediately if guardrails trip, upon completion, and after a valid measurement window. Never assume a fixed 5 minutes always suffices for sampling. Measurement time depends on traffic volume, telemetry lag, queue cycles, and service behavior.

When a change worsens conditions, **report immediately**, and evaluate halting/reverting per authority and runbook. The next SITREP may need to pull closer; the IC records schedule adjustments explicitly.

### 6.3. Post-Mitigation Monitoring

You may **reduce command sync frequency** when:

- Core functions show evidenced improvement and risk of spread is lower.
- Open verification, backlog, and data tasks have clear owners and `report_by` times.
- Monitoring coverage remains trustworthy and recurrence criteria are defined.
- Comms knows the upcoming publishing schedule and remaining unverified caveats.
- The IC announces triggers for returning to tight cadence—such as errors crossing runbook limits or failed transaction checks.

**Never loosen cadence just because responders are tired or chat is noisy**; verify safety conditions and retain an accountable monitoring owner.

### 6.4. Confirming Recovery and Ending Cadence

Once Ops/service owners supply evidence meeting runbook criteria and the authorized role confirms state, IC/Comms send appropriate closure messaging: which scope recovered, verification timestamp, remaining post-incident cleanup, and where follow-ups live. Once the incident closes, **formally end emergency update cadences** and move follow-up action items to standard work queues.

Never turn off update reminders before fulfilling committed bulletins; conversely, never sustain an emergency cadence indefinitely for long-term postmortem tasks lacking immediate user impact.

## 7. Ownership, ACK, and Backups for Update Cadences

A schedule works only when someone **genuinely accepts responsibility**. The IC sets overall rhythm yet should not draft every bulletin while commanding. Split roles cleanly:

| Role | Cadence Responsibility |
| --- | --- |
| **Incident Commander** | Sets and adjusts command cadence, decides when events require escalation/pivots, ensures SITREP reflects live state. |
| **Operations / Investigation Lead** | Sets task report-back times, compiles evidence and risks for SITREP; alerts immediately upon hazard triggers. |
| **Communications Lead** | Manages per-audience schedules, verifies facts and approvals, honors `next_update_at` commitments. |
| **Scribe / Timeline Keeper** | Logs promised vs. actual send times, SITREP versions, bulletin links, and cadence-change decisions. |
| **Backup / Incoming On-call** | ACKs handoff, knows scheduled bulletins and published messages; prevents gaps across shifts. |

### 7.1. Cadence Assignment Template

```text
[CADENCE ASSIGN] INC-20260416-0042 | 09:16 ICT
@comms-primary: take CS update schedule before 09:30 ICT,
based on IC's SITREP; follow active approval workflow.
Please [ACK COMMS CADENCE] or [DECLINE COMMS CADENCE].

[ACK COMMS CADENCE] INC-20260416-0042
Accepting CS schedule from 09:16 ICT. Next checkpoint 09:30 ICT.
If schedule adjustment is needed or facts are insufficient, I will notify IC before deadline.
```

Without an ACK, record interim ownership and page backup per runbook. When escalating, stop promising new deadlines unless an available owner is assigned to deliver them.

### 7.2. Approaching a Deadline Without Fresh Facts

Comms can publish the **latest verified status**, note what is under investigation, and omit any unverified ETA. If waiting on a decisive metric, publish the current verified update on time or formally announce a revised schedule under appropriate authority **before the deadline passes**. Never go silent just "waiting for better numbers."

An on-time message saying "no new verified updates; work continues" helps—provided it includes owners, active work, and the next checkpoint, rather than becoming a mindless placeholder hiding unresolved blockers.

### 7.3. When an Owner Is Absent or a Bulletin Runs Late

Procedure:

1. Scribe/Comms spots an imminent or missed deadline and alerts the IC and backup.
2. Identify **who currently holds publishing authority** and which facts remain valid.
3. Send a clear status or delay notice through the appropriate channel with a newly owned checkpoint.
4. Log the real operational cause: missing owner ACK, approval bottleneck, data lag, or tool outage; never backdate timestamps to hide lateness.
5. IC adjusts schedule, permissions, or owners to prevent recurrence—feeding the blameless postmortem.

**Never auto-repost stale content** just to satisfy an update SLA if it misleads recipients about live status.

### 7.4. Shift Handoffs Across Timezones

```text
[CADENCE HANDOFF] INC-20260416-0042 | 10:00 ICT
Outgoing Comms: @comms-a -> proposed Incoming Comms: @comms-b
Sent bulletins: CS 09:30, internal 09:45, status page 09:50.
Current severity/state: SEV-2 / MONITORING.
Open unknowns: Callback backlog state; owner @db-oncall.
Commitments: CS before 10:15 ICT; status page per published schedule.
Draft awaiting approval: <link>.
Immediate escalation required if synthetics fail or severity rises.
@comms-b please reply [ACK CADENCE HANDOFF] after reviewing sources.

[ACK CADENCE HANDOFF] Accepting from 10:00 ICT; reviewed sent notices,
open deadlines, publishing permissions, and approver.

[ROLE UPDATE] Comms transferred @comms-a -> @comms-b at 10:00 ICT.
```

Until ACK arrives, the outgoing or runbook-designated owner keeps commitments covered; never assume "@mentioning the next shift" completes transfer.

## 8. One Source of Facts, Multiple Audiences, Multiple Schedules

In practice, **three information clocks** run concurrently:

1. **Technical clock:** tasks and telemetry shift second-by-second/minute-by-minute; owners report hazards immediately.
2. **Command clock:** IC locks objectives and situation status on a cadence matching decision needs.
3. **Stakeholder clock:** internal teams/customers receive verified facts tailored by audience on committed schedules.

These are three frequencies **referencing one live source of truth**: incident record, SITREP, decision log, and appropriately permissioned dashboards.

### 8.1. Translating Facts into Audience-Specific Messaging

| Dimension | Technical / Command Channel | CS and Business Owners | Customers / Status Page |
| --- | --- | --- | --- |
| Impact | Segments, metrics, measurement sources | Affected functions, customer segments, support guidance | Confirmed customer-facing impact. |
| Cause | Labeled hypotheses and supporting/refuting evidence | Only guidance needed to direct handling | Never publish hypotheses as conclusions. |
| Actions | Technical edits, owners, guardrails, approvals | Progress affecting business operations | Investigating/mitigating/monitoring when authorized. |
| Checkpoints | Owner `report_by`, decision gates, next SITREP | Next CS update and coordination tasks | Next update timestamp; avoid unfounded ETAs. |
| Sensitive data | Least-privilege access per task | Omit unnecessary technical detail | Never expose internal details/PII/tokens/security evidence. |

For example, Comms can state "Checkout is improving while we verify pending transactions" even while Ops debates routing vs. connection pools internally. That is **the same underlying reality**, tailored appropriately per audience.

### 8.2. Concurrent Updates Without Creating Three Truths

Publish one `as_of`-stamped SITREP and derive channel messages from it. If a major event breaks right after approving a draft, Comms checks whether the draft stays accurate; if not, halt the stale version, revise, and highlight what changed. Never post "service recovered" off an old SITREP right after the IC confirmed a recurrence.

If tooling supports automated publishing, enforce version checks and approval gates; bots must never infer recovery from one metric or resend stale text.

## 9. End-to-End Case Study: Checkout Degradation with Escalating Then De-escalating Severity

Simulated scenario for an e-commerce platform with Checkout API, Payments Service, and a callback queue. All metrics, times, and cadence rules below **are for learning only**.

Incident `INC-20260416-0042` is declared at **09:12 ICT** due to failing APAC checkouts. IC is confirmed. Under the **simulated drill team's policy**, `SEV-2` uses roughly 10-minute SITREPs and scheduled CS updates; `SEV-1` demands tighter internal cadence. Always consult your real organizational runbook.

### 9.1. Timeline and Cadence Commitments

| Time (ICT) | Development | Cadence and Required Updates |
| --- | --- | --- |
| **09:12** | Declared `SEV-2`, APAC checkout errors, cause unknown. | IC assigns owners, Comms ACKs; sets first SITREP at 09:15. |
| **09:15** | First SITREP: Gateway 5xx ~16%, synthetics failing, unknown if timed-out transactions committed. | Commits SITREP **09:25**, CS bulletin **09:30**; data task due before 09:23. |
| **09:20** | DB finds some timeouts committed; replay risk unclear. | **Immediate report** to IC/Ops, logs no-replay guardrail; off-cycle risk update. |
| **09:21** | IC sees higher risk, provisionally escalates to `SEV-1` per drill policy. | Announces cadence change: next short SITREP **09:25** then tighter cadence; Comms checks who needs immediate notice. |
| **09:25** | Ops halted rollout; limited traffic-shift plan ready. | Scheduled SITREP citing sources, owners, pending approval; next **09:35** if policy/events allow. |
| **09:28** | Approved traffic shift executes; Gateway 5xx drops, synthetics still unstable. | Ops reports results and risks immediately; IC notes "improving," not recovered. |
| **09:30** | Promised CS checkpoint arrives. | Comms delivers verified update on time, without fabricating recovery ETA. |
| **09:35** | Scheduled SITREP: backlog still reconciling, no new risks seen. | Keeps monitoring schedule, adds evidence; does not loosen cadence while verification remains open. |
| **09:42** | Synthetics across test probes improve; callback checks continue. | May report progress early if it alters stakeholder expectations; IC evaluates moving to monitoring. |
| **09:45** | IC transitions to `MONITORING` per drill criteria; verification tasks stay open. | Announces looser SITREP cadence, e.g., next **10:05**, plus urgent trigger if errors spike. |
| **09:50** | Published status-page checkpoint arrives in drill. | Comms updates "monitoring," refraining from "resolved" until backlog criteria pass. |
| **10:05** | Ops confirms end-to-end tests and reconciliation meet simulated runbook criteria. | IC reviews recovery confirmation, Comms prepares closing update; timeline preserved. |
| **10:10** | Authorized role confirms recovery and publishes per workflow. | Closes emergency cadence after fulfilling update promises; hands off post-incident action items. |

**Key learning points:**

- At **09:20**, data risk reports immediately despite a 09:25 SITREP scheduled.
- At **09:30**, earlier off-cycle news **does not cancel the committed** CS bulletin.
- At **09:45**, tighten-to-loose cadence changes happen only after evidenced improvement and clear monitoring owners; announce **the new checkpoint** alongside re-escalation triggers.
- At **10:05**, falling errors alone do not close the incident; functional and data criteria per runbook must pass.
- Throughout, `INC-20260416-0042` stays the canonical identifier regardless of severity or phase changes.

### 9.2. Transparently Changing Severity and Cadence

```text
[SEVERITY / CADENCE CHANGE] INC-20260416-0042 | 09:21 ICT
Severity: SEV-2 -> SEV-1 (per simulated drill policy)
Reason: Discovered risk of committed timed-out transactions; must investigate
        scope and prevent unsafe replay.
State: INVESTIGATING / MITIGATING per tool's official state.
Done: Halted ad-hoc replays; tasked DB reconciliation and Ops error reduction.
Next SITREP: 09:25 ICT, after which IC will announce fitting cadence.
Promised CS update: before 09:30 ICT, unchanged.
Notify IMMEDIATELY upon signs of duplicate writes, data loss, or wider impact.
IC: @ic-oncall | Comms: @comms-oncall | Timeline: <link>
```

In real operations, `State` must show **one current official state**; the example displays two possibilities to illustrate overlapping phases and should not use a slash in a live registry.

### 9.3. Announcing Reduced Cadence Once Safer

```text
[CADENCE CHANGE] INC-20260416-0042 | 09:45 ICT
Severity: per current assessment; do not infer downgrade automatically.
State: MONITORING (confirmed per phase-transition criteria)
Basis: Errors and synthetics improving, no signs of spread;
       backlog reconciliation still needs completion.
IC/SITREP: next checkpoint shifted to 10:05 ICT.
Ops @ops-lead: monitor synthetics/error rate, report immediately on recurrence.
DB @db-oncall: verify backlog, report back before 10:00 ICT.
Comms: continue CS/status page updates on committed schedule.
Re-tightening triggers: failed transaction check, rising errors,
                       new data risk, or severity change.
Timeline: <link>
```

Loosening cadence **is not lowering severity**. Severity changes only per organizational definitions and authority. Entering monitoring also does not mean full recovery is confirmed.

## 10. Update Schedules in Tooling: Config Examples and Checks

An incident-management tool may store separate cadences per bulletin stream. **Illustrative operational YAML example**:

```yaml
incident_id: INC-20260416-0042
severity: SEV-2
state: INVESTIGATING
cadence_updated_at: "2026-04-16T09:15:00+07:00"
streams:
  command_sitrep:
    owner: ic-oncall
    acknowledged: true
    last_published_at: "2026-04-16T09:15:00+07:00"
    next_update_at: "2026-04-16T09:25:00+07:00"
    channel: "<incident-command-channel>"
  customer_support:
    owner: comms-oncall
    acknowledged: true
    last_published_at: null
    next_update_at: "2026-04-16T09:30:00+07:00"
    channel: "<internal-cs-channel>"
    approval_required: true
  technical_tasks:
    - task_id: INV-03
      owner: db-oncall
      report_by: "2026-04-16T09:23:00+07:00"
    - task_id: MIT-02
      owner: ops-lead
      report_by: "2026-04-16T09:23:00+07:00"
immediate_update_triggers:
  - "Impact widens or severity escalates"
  - "Suspected data loss, duplication, or exposure"
  - "Mitigation worsens system or hits stop condition"
  - "Evidenced recovery or recurrence detected"
fallback:
  owner: comms-backup
  channel: "<approved-backup-channel>"
source_of_truth: "<incident-record-and-timeline>"
```

This structure is an **example**, not lesson metadata or a mandatory schema. In real systems, owner/ACK, severity, and state fields must pull from authoritative sources. Never let bots infer task acceptance merely from an `@mention`.

### 10.1. What Should Reminder Logic Safeguard?

A scheduler or reminder bot should:

1. Track **distinct checkpoints** per audience/channel rather than one global timer.
2. Remind the right owner and backup **ahead of deadline** per organizational configuration.
3. Mark sent only after **confirmed publication proof** with actual timestamp.
4. On send failure, alert IC/Comms and trigger fallback channels rather than auto-completing.
5. Preserve cadence-change history: who decided, rationale, old/new timestamps.
6. Never silently erase a published deadline upon an event update unless explicitly rescheduled.
7. Guard against publishing two conflicting versions while one awaits approval.
8. Block publishing stale data; require `as_of` and accountable verification.

Prevent **duplicate sends** on retries: if a notification times out, check whether the message already posted, using message IDs / idempotency keys where supported. Content automation differs from governance: external bulletins still obey approval authority.

## 11. Measuring Cadence Quality and Improving Runbooks

A good update cadence is not judged by "sending as often as possible." Metrics should reflect **timeliness, accuracy, usefulness, and interruption cost**.

| Metric / Question | What It Helps Improve | Interpretation Warning |
| --- | --- | --- |
| **On-time update rate vs. commitments** | Ownership, backups, approval loops, reminder tooling | On-time updates containing wrong or stale facts remain quality failures. |
| **Lag in escalating critical events** | Speed of routing risks to decision-makers | Cannot evaluate without separating event occurrence time from verification time. |
| **Rate of bulletins citing `as_of`, source, and `next_update_at`** | Clarity and traceability | Filling all fields does not guarantee useful content. |
| **How often stakeholders ask "what is the current status?"** | Discoverability and completeness of updates | May indicate missing access permissions or unmapped audiences. |
| **Bulletins revised due to contradiction/unverified claims** | Sync loop among Ops, IC, and Comms | Inspect data sources, deadlines, and approval gates; never blame individuals. |
| **Specialist time lost to status meetings** | Tuning length, frequency, and async reporting | Cutting syncs too aggressively can blind the IC. |
| **Continuity across handoffs** | Backup training, logs of sent and pending bulletins | Fast ACK fails if incoming owners lack data sources or permissions. |

In a **blameless postmortem**, ask: "Why couldn't we deliver accurate, on-time updates? What did assignment mechanics, permissions, telemetry lag, or approval loops contribute?" Never turn on-time percentages into context-free individual scorecards.

### 11.1. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Hard-coding a 5-minute cadence for every severity | Excess noise, interrupts critical work | Base cadence on policy, volatility, phase, and audience. |
| Updating only after root cause is known | Stakeholders go dark during long investigations | Commit to update checkpoints at declaration; state unknowns. |
| Urgent news arrives and silently pushes all deadlines | Broken information commitments | Keep existing deadline or explicitly announce a revised schedule. |
| Promising "will recover at 10:00" because update is at 10:00 | Creates unfounded ETAs | Separate update checkpoints from recovery forecasts. |
| Saying "no errors" when monitoring drops data | False sense of user safety | Report missing telemetry; use alternative signals. |
| Repeating "nothing new" for multiple cycles | Audience doubts work is progressing | Name owners, blockers, active steps, and review checkpoints. |
| Loosening cadence right when 5xx drops | Misses recurrence, backlogs, and data bugs | Loosen only once criteria pass and monitoring ownership is confirmed. |
| Comms out of sync with Ops decisions | Stale or contradictory bulletins | Use canonical SITREP, event triggers, and sync channels. |
| No backup when Comms goes off shift | Missed updates, dropped audiences | Hand off committed schedules with ACK and backups. |
| Sending unapproved technical figures externally | Security exposure, confusion, lost trust | Tailor messaging by audience via approvals and evidence. |
| Tracking send frequency while ignoring substance | "On-time" updates that enable zero decisions | Verify updates include impact, risks, actions, and next checkpoint. |

## 12. Ready-to-Use Incident Command Cadence Checklist

**At incident start:**

- [ ] Incident ID, provisional/official severity, IC, and canonical coordination channel exist.
- [ ] Audiences identified: responders, CS, business ops, management, customers/partners if applicable.
- [ ] Checked severity policy, notification requirements, publishing authority, and sensitivity limits.
- [ ] SITREP schedule, Comms schedule, and key task `report_by` times set with timezones.
- [ ] Every update stream has an ACKed owner, backup, and fallback channel if needed.
- [ ] Next update checkpoint and immediate-notification triggers announced.
- [ ] Scribe logs commitments in the canonical incident record.

**During response:**

- [ ] Every bulletin has `as_of`, impact, deltas, unknowns, actions, risks, and next checkpoint.
- [ ] Technical owners report at `report_by` even if unfinished, and immediately on major changes.
- [ ] IC adjusts cadence when severity, risk, volatility, or phase shifts.
- [ ] Urgent updates do not erase existing commitments unless explicitly rescheduled.
- [ ] Comms releases only audience- and permission-appropriate verified facts, never guessing causes.
- [ ] Metrics cite window, denominator, and caveats; never infer "no errors" from "no data."
- [ ] If a deadline slips, log true send time and notify recipients/backups promptly.

**During mitigation, recovery, and handoff:**

- [ ] Cadence loosens only after confirming evidence and announcing re-escalation triggers.
- [ ] Accountable owners monitor synthetics, error rates, backlogs, and integrity per runbook.
- [ ] Incoming shift ACKs committed deadlines and pending drafts awaiting approval.
- [ ] Recovery confirmed under proper authority and evidence; Comms issues closing notice.
- [ ] Post-incident action items handed off separately; emergency cadence formally closed.
- [ ] Timeline preserves data for blameless postmortem and cadence/runbook improvements.

## 13. Practice Exercises and Self-Assessment

### Exercise A — Designing Cadences for Two Different Scenarios

**Scenario 1:** Region-wide checkout fails most transactions, duplicate-write risk exists, investigators do not yet know the cause.  
**Scenario 2:** An internal reporting feature is mildly degraded with an available workaround, affecting one user group.

**Prompt:** Explain how to select IC and stakeholder cadences for each scenario by **principles** rather than mandatory minute counts. Name two triggers requiring immediate updates.

*Suggested answer:* Scenario 1 needs tighter IC updates, clear Comms/CS ownership, and policy-based escalation; prioritize data safety, mitigation choices, and approvers. Scenario 2 can update by milestones or looser intervals if scope stays stable. Both still need clear next checkpoints. Triggers: data loss/duplication, spreading impact, failed mitigation, or severity shift.

### Exercise B — Urgent News Arrives Before a Promised Checkpoint

Comms promised a CS update at **14:30 ICT**. At **14:23**, Ops confirms errors spread to a second region and IC raises severity.

**Prompt:** Outline immediate coordination steps at 14:23 and how to handle the 14:30 commitment.

*Suggested answer:* Ops alerts IC immediately with source and scope; IC updates severity/decisions and notifies role holders; Comms sends an early policy-appropriate alert to impacted audiences. The 14:30 deadline does not vanish: still update as promised, or formally announce a rescheduled checkpoint with owner ACK.

### Exercise C — Update Checkpoint Arrives Without Root Cause

At SITREP time, root cause remains unknown. Metrics remain bad, DB checks transactions, and Ops paused rollout without yet seeing whether it helped.

**Prompt:** Draft a 6–10 line SITREP with incident ID, impact, known facts, unknowns, owners, blockers/risks, and next update time.

*Suggested answer:* Cite impact with source/window, "root cause unverified," "Ops paused rollout and monitoring before/after," "DB checking transactions to rule out duplicate writes"; avoid declaring recovery or ETA, and commit to the next checkpoint. A timely bulletin without a new discovery can still be accurate and valuable.

### Exercise D — Loosen Cadence Now or Not Yet?

Post-rollback, 5xx falls, yet synthetic checkout in one region still fails and backlog remains unreconciled. IC proposes loosening cadence from 10 minutes to 1 hour because "it's better now."

**Prompt:** Identify missing evidence, the right decision, and how to adjust once criteria genuinely pass.

*Suggested answer:* Verify end-to-end journeys, affected regions, transaction integrity, and backlog; keep cadence aligned to open risks. Once runbook monitoring criteria genuinely pass, IC announces the new checkpoint, monitoring owners, and triggers to tighten cadence again; Comms honors existing commitments.

### Exercise E — Cross-Timezone Comms Handoff

Outgoing Comms sent a status page update at **09:50 ICT**, promising the next at **10:20 ICT**. Incoming shift starts at 10:00 without ACKing yet, while the 10:20 draft awaits approval.

**Prompt:** Write the handoff message and state what must happen before the outgoing shift steps down.

*Suggested answer:* Include ID, severity/state, sent updates, next deadline, approver, SITREP link, urgent triggers, and fallback channel. Incoming Comms must ACK schedule ownership, verify source access, and know which draft awaits approval. Without ACK, the policy-designated owner keeps interim coverage/escalates.

### Exercise F — Adaptive Cadence Drill

Split into IC, Ops, Investigation, Communications Lead, and Scribe. Facilitator injects four simulated events:

1. Newly declared `SEV-2` incident, cause unknown.
2. Mid-cycle, data risk appears and severity escalates.
3. Rollback shows improvement, yet synthetics still fail.
4. Post-verification, system stabilizes into monitoring and recovery.

At each event, the team must announce **SITREP checkpoint**, **stakeholder checkpoint**, task **`report_by`** times, **immediate triggers**, **owner ACKs**, and **why cadence changed or held**. Scribe records promised vs. actual send times.

Observers need only open the incident record/timeline to answer: **Which SITREP is latest? What changed? Who updates next, when, and for whom? If a new risk surfaces right now, how is it reported?** If unanswerable, coordination fell short.

### Review Questions

1. Why must cadence reflect both severity **and** live developments?
2. How do `report_by`, `next_update_at`, and recovery ETA differ?
3. Why doesn't an off-schedule event update automatically cancel a committed periodic update?
4. When no new findings exist, what must an on-time bulletin include to be useful?
5. What conditions permit loosening cadence when moving into monitoring?
6. Why can't you infer "service healthy" when telemetry stops reporting?
7. How do you prevent Comms from sending an outdated draft right after severity escalates?
8. At shift change, what commitments and records must be handed over?
9. Which metrics evaluate update cadence without encouraging pointless spam?
10. What data must be preserved so a postmortem can examine missed updates blamelessly?

**Expected outcome:** Learners can design, operate, and adapt **update cadences matching severity and live developments**, ensuring critical changes surface promptly, communication commitments hold, and every bulletin rests on credible facts with clear accountability—allowing Incident Command to maintain aligned decisions without needlessly interrupting investigation, mitigation, and recovery verification.

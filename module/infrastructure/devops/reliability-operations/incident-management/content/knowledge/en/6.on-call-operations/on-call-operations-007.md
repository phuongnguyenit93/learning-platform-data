# Handing Over On-Call Shifts Using System State, Risks, and Open Work

## Learning Objectives

After this lesson, learners will be able to:

- Explain why an **on-call handover** is a **confirmed transfer of operational accountability**, not merely changing a name on a schedule.
- Summarize **system state at handover time** using observable facts: services, SLIs/SLOs, alerts, changes, dependencies, and recent trends.
- Distinguish **ongoing incidents**, **risks not yet escalated into incidents**, and **open work**; represent all three with impact levels, owners, actions, and concrete check-in deadlines.
- Execute handovers across primary, backup, incoming on-call, and Incident Commander (IC) without losing incident ownership or dropping remaining work.
- Handle edge cases such as an unresolved Sev1 at shift change, an incoming responder lacking permissions, an unreachable outgoing responder, broken tools, or a new outage right at handover time.
- Design handover templates, test via drills, and measure handover quality to improve runbooks, schedules, and blameless postmortems.

This lesson belongs to the **On-Call Operations** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, where learners build service incident management capability from **detection, impact severity classification, Incident Command, investigation, mitigation, and recovery verification** through **emergency communications, blameless postmortems, runbook improvements, and response drills**. A shift may end on the calendar, yet risks and recovery tasks can continue for hours or days. Reliable handovers ensure **continuous response accountability across time and people boundaries**.

> **Principle:** A good handover lets the receiver immediately answer: "What state is the system in? What could get worse? What work remains unfinished? Who owns each item? When must I act, and how is it proven I accepted accountability?" If those cannot be answered, the shift has not been safely handed over.

## 1. Handover Is Transferring Accountability, Not Just Information

The on-call schedule defines **who receives new alerts** starting at a given timestamp. Shift handover defines **who holds context and real operational accountability** for current system health, open incidents, temporary changes, and unfinished work.

An automatic schedule rollover never guarantees:

- The incoming responder knows a component is degraded while its alert is temporarily silenced.
- The incoming responder understands why a feature flag is in emergency mode and the conditions to revert it.
- An incident has a separate IC and technical responder working across shifts; nobody may unilaterally swap roles without a decision.
- A vendor is investigating an issue with an agreed update deadline and ticket ID to watch.
- Queued backlogs, unreconciled data, or open recovery tasks exist.
- The incoming responder holds permissions to act safely and can actually receive pages.

Simply sending "next shift looks fine, quiet today" causes the receiver to miss **live hazards that are not currently emitting new alerts**.

### 1.1. Three Core Outputs

| Output | Question it must answer | Example |
| --- | --- | --- |
| **System state** | How is the service behaving now and where is the evidence? | Payment API recovered transaction success rate, yet retry queue remains elevated |
| **Open risks** | What could turn dangerous and what signal requires action? | Failover holds load in backup region; if latency crosses threshold, page platform team |
| **Open work** | Who needs to do what, by when, and what is the expected outcome? | Chi checks reconciliation of 500 transactions at 10:00 ICT, reports in incident |

All three must carry **timestamps, confidence levels, and owners**. Status without a timestamp may already be stale; risk without a trigger is hard to spot; work without an owner/deadline gets forgotten.

### 1.2. Distinguishing Types of Transfer

| Transfer type | What transfers | Completion condition |
| --- | --- | --- |
| **Scheduled shift rotation** | Intake of new alerts for service/support-hours scope | Schedule, overrides, and routing active; incoming responder verifies page receipt |
| **Operational state handover** | System context, risks, alerts, changes, open items | Receiver reviews/discusses and confirms what they now own |
| **Technical task handover** | A specific item such as checking a queue or rollback | Assignee confirms task, expected outcome, and update time |
| **Incident responder handover** | Active investigation/mitigation and execution rights | IC or authorized role approves reassignment and incoming responder ACKs |
| **Incident Command handover** | Orchestration role, severity, timeline, update cadence, and rulings | Incoming IC confirms taking command and announces to entire incident |
| **Post-incident handover** | Reconciliation, recurrence watch, improvement tickets, postmortem | Assigned owner and tracking plan until closure |

**Never equate** the schedule switching primary with automatically reassigning the IC or technical responders of an ongoing incident. Explicitly state who continues and when any role transitions occur.

## 2. Participants and Accountability Boundaries

| Role | Before handover boundary | At handover boundary | After handover |
| --- | --- | --- | --- |
| **Outgoing primary** | Prepares snapshot, risks, open tasks, and active changes | Presents, answers questions, confirms incoming takeover | Handover complete; continues in incident only if explicitly assigned |
| **Incoming primary** | Checks schedule, permissions, tools, and docs | Reads back state, asks clarifying questions, confirms ownership | Watches triggers and handles new alerts per schedule |
| **Incoming backup** | Ready to step in, knows scope and escalation path | Verifies contacts, access, and duty if primary fails to accept | Handles escalations or parallel tasks when assigned |
| **Incident Commander** | Tracks incident progress, severity, owners, and comms | Decides if technical lead/IC must change, preserves timeline continuity | Coordinates until recovery/closure per policy |
| **SME / dependency team** | Maintains specialist workstream, updates risks | Confirms who continues the task and when updates arrive | Continues assigned investigation/remediation |
| **Communications lead** | Holds verified facts and update deadlines | Clarifies who owns next update, channel, and approved message | Sends aligned updates without guessing root cause |

**An outgoing responder must never walk away from a major incident without an eligible receiver.** Conversely, outgoing staff should not be held indefinitely because scheduling lacked backup depth: call IC/backup/duty management to arrange relief and recovery rest.

### 2.1. Which "Owners" Must Be Named Explicitly?

An incident can have multiple distinct owners:

- **Service owner:** team accountable for the service and customer impact.
- **Incident Commander:** overall coordinator, assigning roles and approving update cadence per policy.
- **Technical action owner:** person accountable for a specific action or check.
- **Risk owner:** person monitoring a hazard and triggering action if thresholds trip.
- **Communication owner:** person keeping stakeholder updates on cadence.
- **Open-work owner:** person finishing follow-up work, who may differ from the next on-call primary.

In handover notes, never simply write "handed everything to An." Separate **An will take new alerts** from **Binh continues investigating DB for the incident** and **Chi still leads transaction reconciliation**.

## 3. Preparing System State Data (System Snapshot)

A snapshot should be brief enough to read fast yet precise enough to act on. Never simply paste dashboard screenshots while omitting metrics' meaning and scope.

### 3.1. Minimum Contents

| Category | Required data | Verification source |
| --- | --- | --- |
| **Time and scope** | Snapshot time, time zone, service, region, environment | Consistent timestamp; service catalog |
| **Service health** | Relevant SLIs/SLOs, error rate, latency, end-to-end checks, trends | Dashboards/monitoring with time range and links |
| **Alerts** | Firing alerts, ACKed alerts, silenced/inhibited alerts, noisy alerts to watch | Alert dashboard and owned silence policy |
| **Incidents and severity** | Incident ID, state, impact level, IC, responders, next update | Incident record/bridge/timeline |
| **Deployment changes** | Releases, migrations, feature flags, rollouts, freezes, available rollbacks | Change log and live state |
| **Capacity and dependencies** | Database, queues, external providers, backup regions, remaining headroom | Dashboards and dependency owner contacts |
| **Residual data** | Backlogs, retries, dead-letter queues, unreconciled transactions, open customer requests | Authorized logs/tickets/business reports |
| **Tooling/limits** | Missing prod access, broken dashboard, slow pager, stale runbook | Access check, operational tickets |
| **Confidence level** | What is verified vs. still a hypothesis | Cite sources and mark "unknown" when needed |

### 3.2. Separating State, Assessment, and Hypotheses

A useful handover note distinguishes:

- **Observation:** "Payment success rate 98.7% over the last 15 minutes in Region A, Dashboard X at 08:45 ICT."
- **Assessment:** "Above temporary recovery threshold per runbook, though short of required observation time to close incident."
- **Unverified:** "Suspect errors stem from external provider; no vendor confirmation yet."
- **Action:** "If success drops below defined incident threshold, summon IC and integrations team; monitored by incoming primary."

Never write "payments look good" while **queued backlogs or unverified transactions remain**. System health at handover time can differ from business-data health after impact subsides.

### 3.3. Illustrative Snapshot Table

Suppose Payment API runs across two regions. Metrics below are **hypothetical for practice**:

| Item | State at **08:45 ICT** | Evidence / action |
| --- | --- | --- |
| Production Payment API | 98.7% success over 15 min; still below normal service SLO | Payment dashboard; monitor per runbook |
| Region A | Serving ~40% of traffic post-shift | Watch latency and 5xx; do not raise load unverified |
| Region B | Carrying 60%; spare capacity reduced | Saturation alert configured; call platform if rising |
| Payment queue | 500 retry requests waiting | Reconciliation job incomplete; has owner |
| External provider | Vendor ticket awaiting conclusion | Vendor update check at 10:00 ICT |
| Incident INC-EXAMPLE-52 | Sev1 impact reduced, full recovery not yet confirmed | IC keeps coordinating, next update 09:00 ICT |
| Feature flag | Fallback mode enabled | Only disable upon technical lead/IC ruling and rollback checks |

Though illustrative, this table shows snapshots must capture **temporary configs and derived risks**, not just one average number.

## 4. Building an Open Risk Register

A risk is **anything that could become an issue or worsen an incident** even without firing an alert yet. Writing "DB risk exists" leaves the incoming responder guessing what to watch or do.

### 4.1. Required Attributes for Each Risk

| Field | Meaning |
| --- | --- |
| **Risk ID and scope** | Which service/region/incident/change the risk attaches to |
| **Concrete description** | What could happen; projected impact on users, data, operations |
| **Trigger condition** | Metric, event, or timestamp signaling action is required |
| **Likelihood and impact** | Qualitative assessment, noting confidence; never fabricate probabilities |
| **Current mitigations** | Workaround, load cap, monitoring, preventive guardrails |
| **Action on trigger** | Who to call, which runbook, when to open/upgrade severity, which approvals needed |
| **Owner** | One primary person/team watching and confirming accountability |
| **Review milestone & closure criteria** | When to reassess, what evidence removes it from handover |

### 4.2. Example Risk Register

| ID | Risk and impact | Trigger / action | Owner / review |
| --- | --- | --- | --- |
| **R-01** | Region B carrying heavy load post-failover; latency degradation risk | If saturation crosses dashboard/runbook threshold: call Platform, assess traffic split | Incoming primary / 09:15 ICT |
| **R-02** | 500 payments pending retry; risk of duplicates or reconciliation gaps | If backlog stalls or reconciliation flags mismatch: call Data & Payment, keep incident open per criteria | Chi / 10:00 ICT |
| **R-03** | Fallback feature flag active outside normal config; higher cost | Do not disable unilaterally; requires IC/owner ruling per rollback checks | Technical lead / 09:30 ICT |
| **R-04** | Vendor has not confirmed root cause; issue may recur | If error rate climbs per defined signal: contact vendor and update incident | Integrations team / 10:00 ICT |

**Triggers must bind to concrete actions.** Risks without owners and review timestamps linger indefinitely, especially if silences or feature flags hide symptoms.

### 4.3. Security, Data, and Access Risks

Provide enough context for responders while protecting secrets:

- On intrusion indicators, hand over **incident ID, severity, Security team, and evidence-preservation process**—never paste tokens or PII into shared docs.
- For sensitive transactions or data, state **unreconciled scope, owner, and verification criteria**; keep customer identifiers out of unauthorized channels.
- If the incoming responder lacks permissions, treat that as an **operational risk to resolve before granting independent shift control**, not a footnote to ignore.

## 5. Tracking Open Work as Hand-Off-Ready Tasks

**Open work** covers every unfinished action continuing past shift boundary: incidents, vendor tickets, data checks, backlog cleanup, temporary rollbacks, alert fixes, stakeholder updates, runbook edits, or postmortems.

### 5.1. Format of a Well-Formed Task

An open task needs at minimum:

1. **ID or link** to incident/ticket/change to prevent duplicates.
2. **Expected outcome (definition of done)**, not just an activity label.
3. **Primary accountable owner**, plus helpers if needed.
4. **Current status** and progress evidence.
5. **Clear next step**, dependencies, or pending approvals.
6. **Deadline or next check-in time** with time zone.
7. **Impact-based priority**, plus trigger to page if worsening.
8. **Closure/handover criteria** and where evidence is stored.

Weak note: "Remember to check queue." Actionable note: "TASK-15: Chi checks Payment API retry queue at 10:00 ICT; confirm backlog returns below runbook threshold and reconciliation shows zero duplicate transactions; if backlog grows or mismatches appear, page IC/Data Platform; update ticket by 10:15 ICT."

### 5.2. Illustrative Open-Work List

| ID / link | Status | Next step and completion criteria | Owner | Check-in time |
| --- | --- | --- | --- | --- |
| **INC-EXAMPLE-52** | Sev1 impact reduced, unclosed | Verify SLIs, end-to-end flow, queue, data before IC confirms recovery | IC and technical lead | 09:00 ICT |
| **TASK-15** | 500 retry requests unreconciled | Reconciliation complete, zero unowned mismatches | Chi | 10:00 ICT |
| **CHG-08** | Failover flag still active | Evaluate return to baseline config, authorized ruling | Technical lead | 09:30 ICT |
| **VENDOR-21** | Awaiting reply | Get vendor update, log in incident, assess impact | Integrations team | 10:00 ICT |
| **OPS-33** | Controlled alert silence active | Watch expiration, remove silence when safe; verify alert re-arms | Incoming primary | 09:20 ICT |

All IDs, counts, and times here are **illustrative**. In live operations, link to official records and update state in **one owned source of truth**. Handover notes must not become a parallel tracker where closed tickets still look open to responders.

### 5.3. Categorizing Work by Urgency

| Category | Examples | Transfer method |
| --- | --- | --- |
| **Immediate continuation** | Sev1 with active impact, in-flight changes, data-loss risk | Synchronous handover with confirmed assignee; IC coordinates |
| **Trigger-watched** | Recent failover, low headroom, silenced alert | Risk register + dashboards/runbook + assigned watcher |
| **Scheduled within shift** | Vendor callback, queue reconciliation, nearing cert expiry | Ticket with owner and check-in time |
| **Non-urgent improvement** | Alert tuning, dashboard additions, runbook edits | Owner backlog; no after-hours page without impact |
| **Post-incident** | Postmortem, status page wrap-up, cost review | Assigned to proper roles per post-incident workflow |

Never page after hours to remind someone of routine backlog work; equally, never punt a serious data risk to "tomorrow's work" merely because a shift is ending.

## 6. Standard Handover Process from Preparation to Confirmation

### 6.1. Preparation Timing

Run within an **agreed handover overlap**, e.g., 10–15 minutes for critical services; this figure is illustrative, not a universal rule.

~~~mermaid
flowchart TD
    A["Outgoing responder summarizes system state"] --> B["Review risks and open work"]
    B --> C["Verify owners, deadlines, access, and schedule"]
    C --> D["Sync discussion / send structured handover"]
    D --> E{"Receiver understands and confirms shift takeover?"}
    E -- "Not yet" --> F["Clarify, add resources / call backup or IC"]
    F --> D
    E -- "Confirmed" --> G["Log handover time + verify pager routing"]
    G --> H["Early-shift monitoring and follow-through on open items"]
~~~

### 6.2. Step-by-Step Execution

1. **Take timestamped snapshot:** outgoing responder inspects dashboards, alerts, incidents, change logs, dependencies, and queues. Record data timestamp.
2. **Compile risks:** note temporary states, anomalous metrics, active protections, and action triggers.
3. **Audit open work:** query incidents/tickets/changes/vendors in scope, confirm owners and check-in times, avoid duplicates.
4. **Verify schedule and intake readiness:** incoming responder is present, matches primary/backup, has permissions and functioning pager.
5. **Communicate in writing and synchronously when needed:** prioritize live walkthrough for open Sev1/Sev2, high-risk actions, rollbacks, silences, and unreconciled data.
6. **Receiver reads back key points:** current health, top three risks, immediate tasks, who holds incident/IC, when to call for help.
7. **Confirm transfer of accountability:** timestamp, outgoing/incoming names, service scope, exceptions, and owners of unfinished items.
8. **Post-transition check:** verify new alerts route to the right person; critical work is not dropped across shifts.

In Step 3, official queries may pull items tagged by the owning team for the shift; **do not copy months of old backlog**, only items affecting safe operations or needing action in the upcoming window.

### 6.3. Sample Receiver Confirmation

> **09:00 ICT – Confirming primary takeover for production Payment API.** Verified pager, dashboards, and production read access. Taking watch on Region B headroom, silence OPS-33 expiring at 09:20, and updating IC as requested. INC-EXAMPLE-52 remains coordinated by current IC; technical lead continues handling without role transfer. Chi handles TASK-15 reconciliation at 10:00. Will summon backup/IC if documented triggers fire or if unable to monitor.

Confirmations **explicitly state what was accepted and what was not**. Calendar names do not automatically swap specialist incident owners.

## 7. Handing Over an Unrecovered Incident

This is the highest-risk scenario because the incoming responder must absorb context while responding under pressure.

### 7.1. Mandatory Incident Handover Elements

| Category | Required details |
| --- | --- |
| **Incident ID / severity** | Impact level, start time, affected users/services/regions |
| **Roles** | Current IC, technical lead, SMEs, comms lead, scribe, and task owners |
| **Response objective** | Which impact is being mitigated, primary/backup plans, stop conditions |
| **Key timeline** | Deployments, detection, symptoms, decisions, and outcomes |
| **Already tried** | Diagnostics, runbooks, rollbacks/feature flags, production edits and results, avoiding repeating risky commands |
| **Unknowns** | Open hypotheses, conflicting signals, next tests needed |
| **Risks & guardrails** | Data risks, remaining capacity, approvals needed, rollback points |
| **Communications** | Last notice, shareable facts, next update time |
| **Recovery verification** | SLIs, synthetic/end-to-end checks, data, backlog, required soak time |
| **New owners** | Who continues investigation and who holds IC; timestamp each person accepts |

### 7.2. Choosing Cross-Shift Handover Models

**Option A — Current IC and technical lead continue** until stabilized: incoming primary takes new pages and auxiliary work. Ensure rest schedules, well-being, and relief mobilization capacity.

**Option B — Swap technical lead/responder while IC stays:** often fits when technical shift ends while IC can still coordinate. Incoming responder receives direct walkthrough of changes, runbooks, hypotheses, and active tasks.

**Option C — Swap IC:** requires a dedicated command handover covering all responders, incident bridge, update cadence, pending decisions, and stakeholders; incoming IC confirms and announces in the main channel.

Avoid swapping every role simultaneously just because the clock hit shift boundary during a high-risk production change. The IC weighs **safe transition points** and outgoing fatigue, mobilizing enough staff to preserve continuity.

### 7.3. Do Not Close Incidents Merely on Green Graphs

When a workaround cuts errors while unreconciled data, backlogs, retries, or customer obligations remain, handovers must state:

- Current serving capacity and supporting data.
- Remaining affected user scope and recurrence indicators.
- Unverified data items, who checks them, and how duplicates/losses are detected.
- Observation window and criteria for IC/authorized role to confirm recovery.
- Who sends updates to customers, vendors, and stakeholders.

**Technical recovery** and **business impact closure** can happen at different times; handover must preserve accountability for both.

## 8. Handing Over Temporary Changes, Silences, and Rollback Conditions

One dangerous failure mode is an incoming responder unaware the system is running outside baseline configuration.

### 8.1. Temporary Changes to Record Explicitly

- **Feature flags / circuit breakers:** current state, who toggled it, why, and criteria to disable or keep.
- **Traffic shifting / failover:** which region carries load, remaining headroom, rollback mechanism.
- **Config or hotfixes:** version, scope, change link, alerts triggered.
- **Migrations / schemas / jobs:** completed steps, running processes, halt signals.
- **Alert silences / inhibitions:** ID, reason, owner, scope, expiration, how to verify alerts re-arm.
- **Security controls:** temporary exceptions, approver, time limit, review requirement.
- **Maintenance windows:** start/end times, paging rules if unexpected impact occurs.

### 8.2. Temporary Change Log Example

| Field | Example |
| --- | --- |
| Change | `CHG-08: payment-provider-fallback = enabled` |
| Reason | Primary provider failing; workaround reduces impact |
| Effective | 08:10 ICT, per incident decision |
| Owner | Core Payment technical lead |
| Risk | Higher fee cost, Region B carrying load |
| Monitoring | Payment success, Region B latency/saturation, retry backlog |
| Re-evaluation trigger | Impact grows, load limit hit, or primary vendor recovery verified |
| Return to baseline | Per IC/authorized ruling and rollback runbook |
| Verification owner | Technical lead at 09:30 ICT |

**Never unilaterally revert a temporary change merely because the previous shift ended.** The receiver must know decision rights and check criteria before altering state.

## 9. Handing Over Multi-Team Risks and Dependencies

An incident may span Payment API, database, network, and payment providers. If each team hands over independently without syncing, "handed to another team" happens with nobody watching overall impact.

### 9.1. Per-Workstream Ownership Model

| Scope | Owning team | Active work | Result verification owner |
| --- | --- | --- | --- |
| Payment API / checkout UX | Core Payment | Monitoring SLIs and app-level rollback | Payment technical lead |
| Shared database | Data Platform | Checking pool/replicas and consistency | Data Platform responder |
| Payment provider | Integrations / vendor contact | Tracking ticket and vendor reply | Integrations owner |
| Cross-team incident | IC | Role assignment, update cadence, joint decisions | Active IC or ACKed new IC |
| Business data | Authorized Data/Finance owner | Reconciliation, resolving duplicates/gaps | Reconciliation owner |

Different teams may rotate shifts at different times. **The IC maintains one shared status**, updating contacts promptly. If a team fails to confirm an incoming assignee, IC and related teams continue escalating per policy so no workstream goes unowned.

### 9.2. Multi-Team Handover Rules

1. Each dependency task has a **named team and assignee**, status, and update deadline.
2. Major dependency state changes feed back into the **main incident timeline**.
3. The product team stays responsible for verifying user journeys even if the fault is infrastructural.
4. When an SME rotates off, transfer the specialist work item **with confirmation**; never silently drop technical accountability in the incident record.
5. For business/management rulings, record the authorized approver, scope, and execution bounds.
6. Mitigation outcomes and recovery criteria must be verified by relevant parties before closure.

## 10. Ready-to-Use Markdown Handover Template

This template is an **illustrative structure**; replace placeholders with live facts and links to controlled records. Never put passwords, tokens, personal phone numbers, or sensitive customer data into broadly readable docs.

~~~markdown
# ON-CALL HANDOVER — <service / scope>

## 1. Shift info
- Snapshot at: <YYYY-MM-DD HH:mm TZ>
- Service / environment / region:
- Outgoing shift end, incoming shift start:
- Outgoing primary / backup:
- Incoming primary / backup:
- Official schedule, pager policy, fallback channel:
- Confirmation status: DRAFT / ACCEPTED / ESCALATED
- Handover accepted at:

## 2. System state
- Overview: HEALTHY / DEGRADED / ACTIVE INCIDENT / UNKNOWN
- SLIs/SLOs, trends, and observation window:
- Dashboards / logs / traces / synthetic checks:
- Firing alerts, ACKs, active silences/inhibitions:
- Deployments, config changes, feature flags, failover:
- Database, queue, vendor, and dependency state:
- Uncertainties, missing data:

## 3. Open incidents
| ID | Severity / impact | IC / responders | Current state | Next action / update |
| --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... |

## 4. Open risks
| ID | Risk / impact | Trigger / action | Owner | Review time |
| --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... |

## 5. Unfinished work
| Ticket / change | Desired outcome | Owner | Status and next step | Deadline / dependency |
| --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... |

## 6. Temporary changes and rollback conditions
- Change, version, reason:
- Who approved and who executes:
- Risks / stop conditions:
- When / who may return to baseline:
- Next check time:

## 7. Key timestamps in upcoming shift
- <HH:mm TZ> — <Item> — <Owner> — <Trigger if worsening>
- <HH:mm TZ> — <Item> — <Owner> — <Update channel>

## 8. Takeover confirmation
- Receiver checked pager, dashboards, permissions, and runbooks: YES / NO
- Accepted risks/tasks:
- Tasks remaining with prior owner / SME / IC:
- Blockers and escalation path:
- Receiver confirmed at:
- Outgoing confirmed completion at:
~~~

**Source of truth:** the handover note is an "entry summary," while final states of incidents, tickets, changes, and schedules live in their respective official systems. Use links and timestamps to avoid conflicting records.

### 10.1. Handover Quality: Weak vs. Actionable Comparison

| Weak handover | Actionable handover |
| --- | --- |
| "DB is a bit slow." | "DB cluster A P95 query latency rising for 20 min, below incident threshold; watch Dashboard X; if it crosses trigger in Runbook Y, page Data Platform." |
| "Payments issue not done." | "INC-EXAMPLE-52 Sev1 open; IC is Binh, technical lead Chi; 09:00 update, still checking queue and duplicates." |
| "Silence expiring soon." | "OPS-33 silence on Alert X expires 09:20 ICT; incoming An checks alert re-arms, do not extend without approval." |
| "Asked vendor." | "VENDOR-21 awaiting vendor reply by 10:00 ICT; Integrations team owns follow-up into INC-EXAMPLE-52; if overdue, call contractual escalation path." |
| "System looks fine." | "SLIs within mitigation target, insufficient soak time yet; Region B carrying load, watch headroom and R-01 triggers." |

## 11. Case Study: Payment Outage Spanning Shift Handover

**Hypothetical context:** Production Payment API has a Sev1 recently mitigated via traffic shifting. Outgoing shift runs 21:00 to **09:00 ICT** with **Binh primary, Dung backup**. Incoming shift at 09:00 has **An primary, Chi backup**. Current IC is **Ha**, distinct from primary. Retry queue and data checks remain.

### 11.1. Before Handover

| Time (ICT) | Event | Handover significance |
| --- | --- | --- |
| **08:20** | Payment success climbs after traffic shift; failover active | Impact reduced, full recovery not yet confirmed |
| **08:35** | Database free of major errors; queue still holds 500 retries | Reconciliation and backlog watch tasks exist |
| **08:43** | Binh compiles dashboards, incident ID, temporary changes, risks | Timestamped snapshot |
| **08:47** | Chi (technical lead) confirms keeping data checks; Ha stays IC | Not every role swaps on schedule rollover |
| **08:50** | Binh syncs with An and Dung/Chi, highlighting Region B risk and silence | Receivers ask questions and read back |
| **08:57** | An verifies pager, dashboards, access, and backup path | Ready for new alerts |
| **09:00** | An confirms primary schedule takeover and watching R-01/OPS-33 | Clear ownership boundary |
| **09:05** | Ha posts incident update: Ha stays IC, Chi stays technical lead, An watches new alerts and headroom | Prevents assuming incoming primary is IC |
| **09:20** | An verifies silence OPS-33 expired and alert re-armed | Open item verified |
| **10:00** | Chi checks queue, data, and vendor callback | Pre-closure verification milestone |

### 11.2. What An Must Understand at 09:00

- **State:** new transactions succeed better, yet full recovery is unconfirmed; traffic distribution is non-standard.
- **Risk:** Region B has tight headroom; if saturation/latency crosses defined threshold, page Platform and IC; never increase load unilaterally.
- **Tasks:** An watches silence expiring at 09:20; Chi owns reconciling 500 requests; Integrations tracks 10:00 vendor update.
- **Ownership:** Ha stays IC; Chi continues technical lead; An takes pager and scoped risk watch, with Chi as incoming shift backup.
- **Prohibited ad-hoc actions:** toggling off failover flag or declaring full recovery before data review and runbook/policy decision.
- **Communication:** single main incident channel, update cadence announced by Ha.

### 11.3. If An Receives a New Sev2 at 09:02

As active scheduled primary, An takes the new alert, triages, and opens ticket/incident per impact. Since Sev1 already has technical lead and IC, An flags the new load and may ask Chi/another team for help if overloaded. Never auto-merge the Sev2 into the old Sev1 solely due to timing proximity; require evidence of shared cause.

### 11.4. If Binh Must Leave Before An Confirms

Dung/backup or final tier per policy takes temporary ownership with logged timestamp and IC notice. Handover is never complete merely because a Markdown doc was sent. Coordinator must **secure a capable receiver**, check pager routing, and avoid coverage gaps.

### 11.5. If Incoming Shift Lacks Access to Reconciliation Data

Never borrow Binh's account. An notes the gap, summons Chi or an authorized team, requests proper access via procedure if needed, and logs temporary confirmed assignment. This is an intake-capability risk to solve immediately upon discovery.

### 11.6. If Graphs Are Green While Queue Is Unverified

IC does not declare full recovery solely on low error rates. Verify **end-to-end transactions, backlog, duplicate/lost data checks, and stability soak criteria**. If post-incident follow-ups remain after urgent impact ends, IC may close the incident per policy and convert remaining items into owned, deadlined tickets. Decisions require evidence and notice—never "let next shift figure it out."

Names and times in this scenario are **hypothetical for training**.

## 12. Exceptions: When Normal Handover Cannot Proceed

### 12.1. Incoming Responder Fails to Respond

Without receiver confirmation, **handover is incomplete**. Outgoing responder or coordinator:

1. Checks schedule and contacts via primary channel.
2. Upon timeout, calls **backup / escalation tier**.
3. If needed, assigns an eligible temporary receiver and updates official schedule.
4. Logs whether a gap occurred and who held interim accountability.
5. Afterward, investigates root cause: schedule, leave, understaffing, pager, or comms channel.

If the outgoing responder faces a health issue or cannot continue, the organization must use backup coverage rather than forcing indefinite duty.

### 12.2. Outage Erupts Right at Handover

If a Sev1 triggers near 09:00:

- **Ensure one responder accepts and starts responding immediately** per live routing.
- Identify **which timestamp the schedule honored** and who actually ACKed.
- When an IC exists, IC announces who holds technical lead during transition; never swap mid-flight during an active production command.
- Outgoing shares needed context; incoming confirms understanding and execution ability.
- Record transition timestamp and contacts, preventing two people changing configs simultaneously.

Transition timing can flex based on risk, provided a **valid accountable responder is always active** during committed hours.

### 12.3. Network, Dashboard, or Ticketing Outage

Handover may use an approved fallback channel to transmit essentials: incident/severity, accountable owners, impact, risks, immediate steps, next checkpoint, and contacts. Once primary tools recover, **reconcile contents back into official records**. Never send sensitive data over unapproved channels.

### 12.4. Time Zones, Night Shifts, and Follow-the-Sun

- Record timestamps as **YYYY-MM-DD HH:mm +offset** or UTC, adding display time zones if helpful.
- In follow-the-sun models, specify exactly when region accountability flips and who owns open incidents.
- Watch Daylight Saving Time (DST) shifts where applicable; local times may repeat or skip.
- Schedules and paging tools must accurately reflect overrides, holidays, and recovery shifts.
- Staff coming off overnight incidents need handover to get recovery rest per policy, lowering fatigue-driven mistake risks.

## 13. Testing Handover Through Drills

A polished template does not prove the next shift can operate. Test using mock data, test alerts, or observed tabletop exercises.

### 13.1. Scenario Test Suite

| ID | Scenario | Pass criteria |
| --- | --- | --- |
| **H01** | Quiet shift, no incidents | Snapshot present, schedule/pager verified, receiver actively confirms |
| **H02** | Active Sev1 spanning shift change | IC, technical lead, responders, and update cadence retain clear ownership |
| **H03** | Silenced alert expiring post-handover | Has ID, owner, expiry, and verification that alert re-arms |
| **H04** | Temporary failover or feature flag active | Receiver knows risk, rollback conditions, and change authority |
| **H05** | Unreconciled data backlog | Owner and business verification criteria defined before closing recovery |
| **H06** | Receiver lacks production permissions | Caught before independent duty; authorized operator assigned, no shared accounts |
| **H07** | Receiver fails to ACK handover | Backup/final tier called; interim accountability clear |
| **H08** | New alert fires right at shift boundary | Hits active scheduled person with no gap or duplicate handling |
| **H09** | Vendor/SME active across two shifts | Incident/ticket ID, follow-up owner, and update deadline clear |
| **H10** | Two concurrent incidents, receiver overloaded | Load split across owners, backup/IC summoned, impact-prioritized |
| **H11** | Primary ticket/chat system unavailable | Handover over approved fallback, reconciled upon recovery |
| **H12** | Outgoing held a hypothesis later disproven | Receiver separates facts/hypotheses, updates state per evidence |
| **H13** | Schedule flips cleanly while incident owner stays | Receiver does not silently override IC/responder roles |
| **H14** | Risk trigger fires post-handover | Receiver calls right path and runs defined step |
| **H15** | Sensitive data in handover | Kept out of broad channels; uses access-controlled links/evidence |

### 13.2. Evaluating the Incoming Responder

Facilitators may ask the receiver—**without looking back at the outgoing person for the first two minutes**—to answer:

1. What is current system state, and when was the data checked?
2. Which incidents remain open, and who are IC and technical lead?
3. What are the top two risks, their triggers, and matching actions?
4. In the next 30–60 minutes, what tasks must finish and who owns them?
5. Which feature flags, silences, or rollouts differ from baseline?
6. If you lack permissions or cannot reach an SME, what support path triggers?
7. What criteria confirm recovery, and who is authorized to close the incident?
8. If a brand-new Sev1 fires right now, will the pager hit the right active responder?

Grade on **ability to locate accurate info and make safe decisions**, not memorizing raw logs. If they cannot answer, fix templates, runbooks, permissions, or overlap time.

## 14. Measuring Handover Quality and Improving

| Metric | Suggested measurement | Signal to investigate |
| --- | --- | --- |
| **Confirmed handover rate** | Shifts with receiver ACKed within window / total handovers | Schedule mismatch, missing staff, unconfirmed chat handovers |
| **Handover completeness** | Required items having state/risk/work/owner/timestamp per checklist | Missing snapshots, tasks without deadlines or owners |
| **Open-work ownership coverage** | Critical open items with owner and check-in / total critical items | Ticket ping-pong, nobody owns follow-up |
| **Risks with triggers and owners** | Open risks with action criteria and owner / total handed-over risks | Generic "DB risk," non-actionable notes |
| **Incidents impacted by handover gaps** | Incidents/alerts where postmortem cited handover gap | Missing facts, unlogged temporary configs, expired silences |
| **Post-handover mispage rate** | Pages hitting wrong person or unowned around transition window | Overrides, schedule cache, time zone, device issues |
| **Overdue item slippage** | Tasks/risk checks missed due to handover failure | Stale tickets, missing trigger reminders |
| **Handover load and fatigue** | Overlap length, cross-shift incidents, overnight response hours | Understaffed team, overly long shifts, lack of recovery rest |

### 14.1. Example Formulas

~~~text
Open-work ownership coverage (%) =
    Critical open items with valid owner and check-in milestone
    ---------------------------------------------------------- × 100
                   Total critical open items

Handover acknowledgment rate (%) =
    Shifts with receiver confirmation within agreed window
    ------------------------------------------------------ × 100
                 Total shifts requiring handover
~~~

Metrics show only part of quality. A 100% checklist score is worthless if copied verbatim from yesterday or silent on new risks. **Sample contents and run drills** to verify real ownership acceptance and response speed when triggers trip.

### 14.2. Feeding Findings Into Blameless Postmortems

If handover prolonged an incident, instead of asking "who forgot to mention it?", ask:

- Did schedules and handovers display the **right accountable owners**?
- Was there sufficient overlap/capacity when a Sev1 crossed shifts?
- Did the snapshot carry timestamps, SLIs, and relevant links?
- Did the risk register carry concrete triggers and owners rather than generic warnings?
- Did open work share one source of truth and clear deadlines?
- Could the receiver access required tools, runbooks, and data?
- Did silences, feature flags, and temporary changes have expiration alerts?
- Can templates, queries, bots, or dashboards reduce manual effort without hiding human accountability?

Outputs should be **action items with owners and completion criteria**: fix templates, auto-populate dashboards, test paging around transitions, update runbooks, add backup, or adjust shift models.

## 15. Comprehensive Practice Exercise

### 15.1. Scenario Prompt

You are incoming primary for Payment API starting at **09:00 ICT**. Outgoing sends:

> "Payment API errored last night; looks okay now. Some retries left, vendor looking. One temp silence. Chi is working with Data Platform. Incoming shift, please take over."

Checking hypothetical dashboards reveals:

- Payment success is 98.7% over 15 min, below normal operational threshold.
- Region B carries 60% of load from failover.
- Queue holds 500 requests, reconciliation inconclusive.
- One alert silence expires at 09:20 ICT.
- Sev1 incident still open; IC is Ha, next update 09:00.
- Vendor callback scheduled 10:00; technical lead is Chi.

**Tasks:**

1. Rewrite a **5–8 line snapshot** with timestamps, impact, temporary changes, and unknowns.
2. Build **at least three risks** with triggers, actions, owners, and review times.
3. List **at least four open tasks** with expected outcomes, owners, and deadlines.
4. Distinguish **who receives new pages**, **who holds IC**, and **who owns data reconciliation**.
5. Write a shift acceptance message: which tools checked, which tasks accepted, which not accepted?
6. State actions if incoming primary cannot open production dashboards or fails to ACK handover.

### 15.2. Solution Guide

**Snapshot:** "08:50 ICT, production Payment API impact reduced post-failover, transaction success 98.7%/15m, full recovery unconfirmed. Region B serving ~60% of traffic. Queue holds 500 pending requests; duplicate-transaction risk exists. Vendor root cause unknown, callback 10:00. Silence OPS-33 expires 09:20. Sev1 INC-EXAMPLE-52 remains open; Ha is IC, Chi technical lead."

**Risks:** R-01 Region B headroom; R-02 unreconciled data; R-03 temporary failover/feature flag; R-04 expiring silence. Give each a trigger and owner. Never invent numeric thresholds absent from runbooks: link to approved thresholds and flag verification work.

**Tasks:** check risk R-01 start of shift; verify silence at 09:20; Chi reconciles queue at 10:00; integrations team updates vendor callback; technical lead/IC decides rollback readiness. Link tickets/incidents to avoid parallel records.

**Ownership:** incoming primary receives new alerts and handed-over monitoring items; **Ha stays IC** and **Chi stays technical lead** until formal role transition. Data accountability stays with the assigned reconciliation owner/team.

**Confirmation:** only log accepted after physically checking pager, dashboards, permissions, runbooks, and support triggers. If missing access, arrange an authorized replacement/pair and resolve access via procedure; never borrow outgoing shift credentials.

### 15.3. Evaluation Criteria

A passing submission includes:

- **Exact timestamps, scope, and data sources**; separates observations from hypotheses.
- **All three pillars**: state, risks, open work.
- Every critical item has **owner, action, done criteria, check-in time**.
- Separates **IC, responders, primary/backup**; never swaps everything automatically with the calendar.
- Recognizes **data risks, temporary configs, and silences**, avoiding premature closure.
- Includes **handover ACK and escalation** if incoming is unavailable.
- Keeps sensitive data out of public docs and avoids out-of-scope production actions.

## 16. Pre-Handover Checklist

### System State

- [ ] Snapshot includes timestamp/time zone and service, environment, region scope.
- [ ] Checked SLIs, dashboards, alerts, incident status, and recent trends.
- [ ] Separated verified facts, open hypotheses, and data gaps.
- [ ] Documented deployments, maintenance, failovers, feature flags, and active silences.
- [ ] Dependencies, vendors, queues, and data state have assigned watchers.

### Risks and Open Work

- [ ] Every key risk has trigger, action, owner, review time, and closure condition.
- [ ] Every key item has official link, done criteria, assignee, deadline, and next step.
- [ ] Residual items (data, rollback, vendor callbacks, comms) have owners.
- [ ] Separated immediate tasks, trigger-watched risks, and backlog items.
- [ ] Temporary changes will not be reverted without meeting conditions/approvals.

### Ownership and Shift Acceptance

- [ ] Primary/backup schedules active at boundary, distinct people, qualified.
- [ ] Receiver tested pager, access permissions, dashboards/runbooks, and fallback channels.
- [ ] For open incidents: IC, technical lead, SMEs, and comms owner recorded separately.
- [ ] Receiver confirmed taking accountability; never treat sending a doc as complete.
- [ ] If receiver is absent or lacks rights, backup/escalation and interim owner assigned.
- [ ] Logged handover timestamp and parties; verified new alerts route accurately post-transition.
- [ ] Recovery rest plan exists for responders finishing overnight/prolonged incidents.

### Post-Shift Improvement

- [ ] Due items updated in official sources; zero "unowned" tasks left behind.
- [ ] Logged handover gaps, mispages, stale statuses, and permission/tooling friction.
- [ ] Updated runbooks/templates, ran drills, and held blameless postmortems when needed.

## Summary

A strong on-call handover carries **evidence-backed system state, trigger-bound risks, and owned open work**. Calendar rollovers only govern who receives new alerts; active incidents, temporary changes, and remaining tasks require **confirmed transfer with clear role separation**.

When the incoming shift knows **what is happening, what could worsen, who owns what, and when to react**, Incident Command continues cleanly across shifts without losing context. Use snapshots, risk registers, open-work trackers, drills, and blameless postmortems to continuously improve handovers, speed up mitigation, and verify safe service recovery.

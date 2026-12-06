# The Scribe, Timekeeper, and Task Tracker Roles

When a service goes down, the response team must simultaneously handle alerts, analyze logs, coordinate changes, answer customers, and rotate shifts. Under pressure, a decision is easily forgotten, an update promise can slip past its deadline, and multiple people may assume "someone is handling that." The **Scribe (Timeline Owner), Timekeeper, and Task Tracker (Action Coordinator)** help the Incident Commander (IC) maintain a shared, traceable, and actionable picture.

This lesson belongs to the **Incident Command** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capability from detection, impact severity classification, and Incident Command to investigation, mitigation, and recovery verification—while practicing emergency communications, blameless postmortems, runbook improvement, and response drills. This lesson focuses on **recording events, keeping cadence, and tracking commitments** during response; the templates and intervals shown are illustrative and must be adapted to organizational policy.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the responsibilities and authority limits of the Scribe, Timekeeper, and Task Tracker from those of the IC, Technical Lead (TL), change executor, and Communications Lead.
2. Build an incident timeline with reliable timestamps, evidence sources, and clear separation of observations, hypotheses, decisions, and actual actions.
3. Establish checkpoint cadences, send reminders, and escalate when handling or updates slip—without inventing recovery ETAs.
4. Maintain a live task list with a single clear owner, deadline/checkpoint, blockers, status, and definition of done.
5. Hand off shifts and deliver quality records for recovery verification, communications, blameless postmortems, and runbook improvements.

## 1. Why Does an Incident Need Three Support Functions?

In Incident Command, **the IC holds coordination accountability**: setting priorities, assigning roles, requesting escalations, and deciding response cadence and incident status. The TL owns technical direction; the executor operates within authorized scope and permissions; the Communications Lead standardizes stakeholder updates. The three support functions below ensure decisions from those roles **are not lost over time**.

| Function | Question to answer | Primary output |
| --- | --- | --- |
| **Scribe / Timeline Owner** | "What happened, when, according to which source, and how far has it been verified?" | Timestamped timeline with data sources, decisions, and evidence links. |
| **Timekeeper** | "When is the next review, update reminder, or escalation milestone?" | Checkpoint schedule, reminders, overdue tracking, and notices to IC/relevant leads. |
| **Task Tracker / Action Coordinator** | "Who committed to do what, by when, where is it blocked, and how is it considered done?" | Live action board with owners, statuses, deadlines, blockers, and verification outcomes. |

All three roles may be **combined into one person** in smaller incidents; in multi-team incidents, split them so the scribe does not miss events while calling out timers or tracking dozens of tasks. Regardless of whether the team uses tickets, Kanban boards, shared docs, or bots, each function must have **a clearly accountable person**.

### Authorities That Do Not Automatically Belong to These Roles

- The Scribe **never unilaterally declares** root cause, severity, or resolved status simply from observing a signal.
- The Timekeeper **never unilaterally changes** checkpoint schedules, ETAs, or external commitments without aligning with IC/Communications Lead.
- The Task Tracker **never unilaterally reassigns** engineers, alters technical priorities, approves rollbacks, or marks tasks done on an owner's behalf.
- None of the three holds **special privileges** to access production, customer data, security details, or approve emergency changes.

They do have authority to **remind, request confirmation, and surface blockers** to responsible owners. For instance, the Scribe may ask "Who approved the rollback?", the Timekeeper may alert "Status page update is nearly due," and the Task Tracker may note "Transaction reconciliation lacks an owner." Required decisions remain with authorized role holders.

## 2. Establishing a Single Source of Truth

Incidents quickly spiral out of control when information is scattered across channels: part in a call, part in chat, part on a task board, and part in dashboards. The team needs one **primary incident record** (unique incident ID and link) linking out to specialized systems.

A minimal structure:

| Component | What it holds | Typical updater |
| --- | --- | --- |
| **Incident header** | ID, current SEV, affected service/impact, status, IC/TL/Comms, response channel, checkpoint time. | IC confirms, Scribe maintains. |
| **Timeline** | Observations, notices, changes, decisions, outcomes, role transfers, recovery confirmation. | Scribe logs with verification source. |
| **Decision log** | Options, rationale, risks, approval authority, owner, re-evaluation time. | IC/TL decide; Scribe records. |
| **Action tracker** | Tasks, owners, deadlines, statuses, blockers, result links. | Owners report; Task Tracker synthesizes. |
| **Communication log** | Sent notices, approvers, audiences, send times, next update. | Communications Lead and Scribe coordinate. |
| **Evidence links** | Dashboards, queries, logs, traces, change tickets, business tests, runbooks. | Evidence producers supply; Scribe links. |

**A single source of truth** does not mean copying all raw data into one place. Keep links to specialized systems with proper access controls, and mark clearly which version is canonical when corrections occur. Never put passwords, tokens, exploit details, or personal data into broadly accessible timelines.

### Information Flow Diagram

~~~mermaid
flowchart TD
    A["Monitoring, Support, TL, and Operator"] --> B["Observations and evidence"]
    B --> C["Scribe: sourced, timestamped timeline"]
    D["IC: priorities and coordination decisions"] --> E["Decision log"]
    E --> C
    D --> F["Task Tracker: owner, status, blocker"]
    G["Timekeeper: checkpoint schedule / comms milestones"] --> D
    F --> H["Execution and verification teams"]
    H --> B
    C --> I["Shared Incident Record"]
    E --> I
    F --> I
    J["Communications Lead: approved content"] --> K["Communication log"]
    K --> I
    I --> L["Handoff, recovery, postmortem, and improvement"]
~~~

This diagram illustrates **flow of accountability**, not mandatory tools or approval chains. In practice, multiple roles may edit the same board, while authority to confirm content remains distinct.

## 3. The Scribe: Building a Trustworthy Timeline

### 3.1. What Events Should Be Recorded?

A useful timeline allows someone not on the call to understand **events, decisions, and outcomes**. Prioritize recording:

1. **Initial signals:** alerts, user reports, support detections, or metrics with timestamp and source.
2. **Impact and scope:** services, regions, business flows, figures, and *verified* start time.
3. **Command decisions:** incident declaration, SEV, role assignments, priority shifts, escalations, update cadence.
4. **Hypotheses and interim conclusions:** who proposed them, supporting evidence, verified or not.
5. **Technical changes:** executor, target, before/after version or config, approval authority, start/end times, and outcome.
6. **Checkpoints:** measurements, next actions, blockers, decisions to pivot or continue.
7. **Communications:** when and where updates were sent, and when the next update is promised.
8. **Recovery and handoff:** metric and user-flow evidence, monitoring/resolved transitions, owners of residual work.

There is no need to transcribe every spoken sentence on the call. The Scribe should summarize **enough facts to reconstruct context** and link to detailed sources. Unverified verbal statements must be labeled accordingly.

### 3.2. Distinguishing Types of Timestamps

An incident has multiple "start times" that are easily conflated:

| Milestone | Meaning | Risk if confused |
| --- | --- | --- |
| **First known impact** | Earliest verified evidence of user impact; sometimes backfilled from data. | Must not be assumed as actual failure onset without proof. |
| **Detection time** | When the team or system detected the anomaly. | Differs from when impact began. |
| **Acknowledged time** | When on-call confirmed receipt of the alert. | Does not guarantee full scope was checked. |
| **Declared time** | When the IC or authorized person declared and classified the incident. | Does not mean the service just started failing. |
| **Action start/end** | Start and end time of a specific operation. | "Command finished" does not mean "service recovered." |
| **Mitigated time** | When impact dropped to an acceptable threshold per response criteria. | Backlog or residual risk may remain. |
| **Recovered/verified time** | When technical and business verification criteria pass. | Must state who confirmed and with what data. |
| **Resolved/closed time** | When the IC transitions incident state per procedure. | Differs from the last failing request timestamp in logs. |

Terms like MTTD and MTTR also vary by organization: some measure MTTR to *mitigation*, others to *recovery* or *resolution*. The Scribe must log **raw timestamps with definitions**; post-incident metrics aggregation must apply a consistent standard rather than shifting definitions to look good.

### 3.3. Standardizing Timestamps, Sources, and Confidence

Good practices:

- Use **ISO 8601 with timezone** (e.g., `2026-12-01T10:12:35+07:00`) or consistent UTC; state team convention clearly.
- Separate **when the event occurred** from **when it was recorded**. If logs only show "around 10:02," record it as approximate; never invent exact seconds.
- For milestones backfilled from dashboards, log "per query/dashboard X" and the aggregation window, as metric data may lag or round.
- Check for clock skew across systems if multi-source logs conflict; never reorder events solely on untrusted timestamps.
- Log the source person, evidence link, and verification level; if unclear, mark **verifying** rather than asserting.
- When adding details later, mark as an "addendum" with edit timestamp and source link; never silently rewrite key history.

### 3.4. Separating Facts, Hypotheses, Decisions, and Outcomes

| Entry type | Appropriate wording | Avoid writing |
| --- | --- | --- |
| **Observation** | "10:02 ICT: dashboard shows checkout 5xx rose from 0.4% to 27% in region-a." | "10:02: new release broke payments" before verification. |
| **Hypothesis** | "TL suspects connection pool change causes timeouts; inspecting traces." | "Root cause found" purely from release timing. |
| **Decision** | "IC prioritizes rollback after TL checks compatibility; needs change owner approval." | "Team agreed" without stating who decided and under what conditions. |
| **Action** | "Operator started rollback in region-a at 10:18; change ticket CH-012." | "Fixing it" without owner, target, or timestamp. |
| **Outcome** | "10:24: 5xx down to 0.6%; TL still verifying live transactions and queue lag." | "All done" simply because a dashboard turned green. |

Under lean staffing, the Scribe may enter notes a few minutes later from raw scratch notes, marking the recording timestamp and confirming with involved parties. Prioritize honesty over artificial completeness.

### 3.5. Sample Timeline Rows

| Occurred (ICT) | Recorded (ICT) | Type | Entry | Source/confirmation | Link |
| --- | --- | --- | --- | --- | --- |
| 10:02 | 10:04 | Observation | Checkout 5xx ~27% in region-a, began spiking around 10:02. | Regional dashboard, TL confirmed. | Metric query |
| 10:06 | 10:06 | Decision | IC declares provisional SEV-2, assigns TL to check recent changes. | IC. | Incident channel |
| 10:11 | 10:12 | Hypothesis | TL suspects connection pool; DB dependency not ruled out. | TL/trace. | Trace link |
| 10:17 | 10:18 | Approval | Change approver authorizes rollback strictly in region-a after preflight. | Ticket/approver. | Change ticket |
| 10:18 | 10:19 | Action | Operator begins rollback r42 to r41 in region-a. | Operator. | Deploy log |
| 10:24 | 10:26 | Outcome | 5xx dropped to 0.6%, new transactions still under test. | Metrics and TL. | Dashboard |

If response involves data unsuitable for public storage, record only a safe summary and link to evidence stored in an access-controlled system.

## 4. Decision Log: Why and Who Chose an Approach?

The timeline records **what happened**; the decision log records **why an option was chosen under incomplete information**. The two records link together but do not replace each other.

Each significant decision should include:

- **ID/timestamp and decision maker**, relevant authority; if needed, technical change approver.
- **Facts available at decision time**, including data limits, impact, and certainty level.
- **Options considered**, benefits, risks, scope, reversibility.
- **Approved choice**, execution owner, preconditions, and operational guardrails.
- **Success/failure criteria**, where to verify, re-evaluation time, pivot plan.
- **Evidence links** so post-incident review can reconstruct the situation at that moment.

Example:

~~~text
DEC-07 | 10:15 ICT | Type: mitigation measure
Priority decision maker: IC
Technical proposal: Checkout TL
Available facts: 5xx 27% in region A; region B shows no errors; release r42 recently deployed;
                 connection pool hypothesis unproven.
Option: Roll back only region A after confirming r41 schema compatibility.
Risks: In-flight transactions, app/DB version incompatibility, cross-region impact.
Mandatory approval: Change approver per emergency procedure.
Executor: Region A on-call Operator.
Success signals: Errors, latency, and transaction completion rate meet agreed thresholds.
Abort conditions: Anomalous data state or rising errors during rollout.
Checkpoint: 10:25 ICT | Links: change ticket + dashboard.
~~~

The Scribe **does not become the approver** by writing this entry. If an approver is not yet confirmed, mark status as "pending" and notify the IC; never infer that IC prioritization equals execution authorization.

## 5. The Timekeeper: Protecting the Response Cadence

The Timekeeper keeps relevant milestones **visible and prompted on time**. The goal is not to pressure engineers into guessing repair times, but to avoid losing cadence: late updates, unescalated blockers, or stalled decisions with no owner.

### 5.1. Three Types of Clocks

| Clock type | Tied to whom? | Example |
| --- | --- | --- |
| **Internal checkpoint** | IC, TL, investigation tracks, executor. | "10:15 synthesize evidence; 10:25 evaluate rollback." |
| **Stakeholder update** | Communications Lead, approvers, Support, or status page. | "10:20 ICT update impact and ongoing work, even with no progress." |
| **Deadline / escalation trigger** | Task owner, IC, or approver. | "If data integrity is unverified by 10:30, page DBA/data owner." |

A figure like "update in 15 minutes" is a **communication schedule**, not a **recovery ETA commitment**. The Timekeeper must remind participants of this if anyone confuses the two.

### 5.2. Scheduling by Severity

Actual frequencies must be based on the organization's runbook/SEV policy. In a drill example with significant payment impact, the team might choose 5–10 minute internal checkpoints and 15–30 minute stakeholder updates; this is **not a mandatory standard**.

Sample operating schedule:

| Time (ICT) | Type | Owner | What the Timekeeper does |
| --- | --- | --- | --- |
| 10:05 | Declare incident, assign roles | IC | Logs time, creates checkpoint schedule. |
| 10:15 | Review initial analysis | TL | Prompts before deadline, asks owners for one-line conclusion and blockers. |
| 10:20 | Impact notice | Communications Lead | Reminds Comms ahead of deadline, confirms content is verified/approved. |
| 10:25 | Evaluate rollback measure | TL/Operator/IC | Reminds of before/after metric requirements and continue-vs-pivot decision. |
| 10:35 | Escalate if data remains unclear | IC/DBA | Alerts IC before threshold breach; logs escalation outcome. |
| 10:40 | Next stakeholder update | Communications Lead | Tracks sent vs. blocked; alerts IC immediately if delayed. |

### 5.3. Reminding Without Disrupting

The Timekeeper should:

1. Maintain a single **upcoming milestones** list with exact times, owners, and purpose.
2. Prompt just early enough for owners to prepare data per process, avoiding constant pinging.
3. At the milestone, ask "do we have results, blockers, or a re-evaluation time?" rather than "when will it be fixed?"
4. If an owner is performing a risky operation, prompt via the appropriate coordination channel; never force halting a live operation just for a long verbal report.
5. When a milestone slips, record **the actual delay**, known cause, who set the new time, and who must be notified.
6. For public notice deadlines, coordinate with the Communications Lead rather than posting directly.

**A deadline does not automatically mandate stopping a production operation.** When risk is high or asynchronous changes are running, TL/Operator judge technical safety while IC coordinates priorities; the Timekeeper simply states the milestone has arrived and its actual status.

### 5.4. Prompts and Escalations

A useful prompt contains all four elements: **milestone — task — owner — expected response**.

~~~text
10:13 ICT | 10:15 checkpoint reminder
Checkout TL: please share remaining hypotheses, new evidence, and proposed option.
Operator: please share rollback preflight status, approval, and discovered risks.
If unable to conclude yet, please state blocker + re-evaluation time for IC.
~~~

If no response arrives by the deadline, the Timekeeper does not unilaterally mark it "overdue therefore failed." They must **alert the IC** to the information gap and request a decision: maintain priority, swap owner, extend with reason, or escalate. Extensions must be logged in the timeline/action tracker; never erase promised milestones.

## 6. The Task Tracker: Turning Talk into Owned Work

In an incident channel, "someone check the DB please" is not an actionable task. An action needs at least **a concrete verb, one accountable owner, expected deliverable, and check-in time**. The Task Tracker gives the IC visibility into active and missing work, while domain owners remain responsible for execution.

### 6.1. Anatomy of a Good Task Card

| Field | Description | Example |
| --- | --- | --- |
| **ID** | Unique code linking timeline and decisions. | ACT-014 |
| **Action** | Specific, unambiguous task. | Inspect region A DB timeout errors by checkout version. |
| **Owner** | Single person accountable for reporting results; others may assist. | Data-dependency TL. |
| **Priority** | Priority agreed by IC/TL; adjustable as impact shifts. | High – supports mitigation decision. |
| **Due/checkpoint** | When results or blockers must be reported; not necessarily repair completion. | 10:15 ICT. |
| **Status** | Not Started / In Progress / Blocked / Pending Verification / Done / Canceled. | In Progress. |
| **Blocker/dependency** | Missing condition and who can unblock it. | Waiting on DB trace read access; Security/DBA. |
| **Definition of done (DoD)** | Specific evidence required to close the task. | Conclusion with trace link and error scope. |
| **Evidence/result** | Link and summary of outcome; who confirmed. | Dashboard, query, TL note. |

A task assigned to "Backend Team" without a named person tracking it is easily dropped. If no owner is identified yet, mark **UNASSIGNED** and prompt the IC to assign someone; never make up a placeholder name.

### 6.2. Task States and Transition Rules

~~~mermaid
flowchart LR
    A["Not Started"] --> B["In Progress"]
    B --> C["Blocked"]
    C --> B
    B --> D["Pending Verification"]
    D --> B
    D --> E["Done"]
    A --> F["Canceled"]
    B --> F
    C --> F
    D --> F
~~~

- **Not Started:** has owner, check-in time, and scope; execution not yet begun.
- **In Progress:** owner actively working with a place to report progress.
- **Blocked:** cannot proceed due to missing access, info, approval, or dependency; must have an owner to clear the blocker.
- **Pending Verification:** action executed, but results are not yet sufficient to confirm completion.
- **Done:** meets DoD with evidence and appropriate verifier.
- **Canceled:** no longer needed or risk outweighs benefit; log decision maker and reason.

**Execution complete does not mean verification complete.** For example, the operator finished rolling back, yet the "restore checkout" action still requires the TL and business leads to verify errors, latency, transaction success rate, and side effects.

### 6.3. Task Categories in an Incident

To avoid focusing solely on debugging, the Task Tracker should span:

- **Investigation:** measure scope, gather logs/traces, compare hypotheses.
- **Mitigation:** prepare and run authorized changes, check risks, fallback.
- **Recovery verification:** check business flows, latency, backlog, cross-region effects, data.
- **Communications:** draft/approve/send updates, Support FAQ, partner notices.
- **Risk management and escalations:** access permissions, approvers, DBA/Security, vendors.
- **Post-incident work:** reconcile stuck transactions, postmortem, runbook updates, telemetry additions, drills.

Post-incident work should be **separated or migrated to long-term tracking systems** once the incident is resolved, with dedicated owners and due dates, so items do not vanish when the response channel closes.

### 6.4. Illustrative Action Tracker Table

| ID | Task and DoD | Owner | Checkpoint | Status | Blocker/result |
| --- | --- | --- | --- | --- | --- |
| ACT-01 | Segment checkout impact by metric and log. | Checkout TL | 10:15 | In Progress | Waiting on region A traces. |
| ACT-02 | Confirm rollback r42→r41 causes no schema incompatibility. | DBA + TL; TL is owner | 10:16 | Blocked | Waiting on DBA compatibility confirmation. |
| ACT-03 | Review/approve emergency change per policy. | Change approver | 10:18 | Not Started | Depends on ACT-02. |
| ACT-04 | Execute rollback and record pre/post states. | Operator | 10:25 | Not Started | Depends on ACT-03. |
| ACT-05 | Verify 5xx, p95, and new transactions post-rollback. | Checkout TL | 10:30 | Not Started | Depends on ACT-04; DoD: metrics + test. |
| ACT-06 | Send status to Support and status page. | Communications Lead | 10:20 | In Progress | Waiting on IC impact confirmation. |

In this table, "DBA + TL; TL is owner" shows **one clear accountable owner** and a supporting contributor—far better than listing two names in the owner column with nobody accountable for closing the outcome. If an approved operation goes overdue, never auto-execute on someone's behalf or transfer execution permissions unilaterally; notify IC/TL to reassess.

### 6.5. Tracking Dependencies and the Critical Path

The Task Tracker needs visibility into **prerequisite chains**, especially items blocking recovery goals. Example:

~~~mermaid
flowchart LR
    A["Verify rollback data compatibility"] --> B["Approve emergency change"]
    B --> C["Operator executes rollback"]
    C --> D["TL verifies metrics and transactions"]
    D --> E["IC considers transition to monitoring"]
    F["Communications Lead prepares notice"] --> G["Publish update matching confirmed status"]
    E --> G
~~~

If ACT-02 is blocked because a DBA cannot be reached, what the IC needs to hear is **"unable to decide whether rollback is safe yet,"** not just "ACT-02 is delayed." Tying blockers to blocked decisions helps the IC prioritize escalations effectively.

## 7. Activity Loop of the Three Roles Across Phases

| Phase | What Scribe does | What Timekeeper does | What Task Tracker does |
| --- | --- | --- | --- |
| **Intake / declaration** | Logs alert, first verified timestamp, incident ID, IC, SEV, and known scope. | Sets first checkpoint and info update time. | Logs initial tasks, finds owners for investigation and comms. |
| **Establish Incident Command** | Stores roles, channel, primary metric source, priority decisions. | Displays IC/TL/Comms schedule, aligns reminder style. | Builds action board with deadlines and dependencies. |
| **Investigation** | Logs new facts and sourced hypotheses, scope changes. | Prompts tracks to report outcomes at deadlines. | Updates statuses/owners/blockers; drops low-value tasks per IC/TL decision. |
| **Mitigation** | Logs decisions, approvals, execution times, pre/post evidence. | Reminds of guardrail check and measurement milestones. | Tracks preflight, change, fallback, verification tasks. |
| **Monitoring** | Logs recovery evidence and residual impacts. | Sets stability observation and stakeholder update milestones. | Refuses closure before DoD; assigns owners for backlog/side effects. |
| **Resolved / handoff** | Logs IC closure confirmation, final timeline, remaining uncertainties. | Confirms no promised update commitments are forgotten. | Moves remaining work to follow-up tracker with owners/due dates. |
| **Postmortem / drill** | Supplies linked timeline and correction history. | Supplies planned vs. actual schedule, delays, and bottlenecks. | Supplies blocker history, reprioritized tasks, and improvement actions. |

### Short Loop at Checkpoints

1. **Before checkpoint:** Timekeeper prompts owners; Task Tracker flags due/blocked tasks; Scribe prepares timeline and metric links.
2. **During checkpoint:** IC asks for current impact, changes since last time, key hypotheses, next options, and decisions needed. TL/Operator/Comms answer their parts.
3. **Immediately after checkpoint:** Scribe records decisions and evidence; Task Tracker updates owners/DoD/new milestones; Timekeeper announces next schedule and reminds Comms of update times.
4. **Between checkpoints:** log only meaningful events, new blockers, and timely risk escalations; avoid message spam that does not aid decisions.

### Short Coordination Script Example

~~~text
Timekeeper: 2 minutes to the 10:25 checkpoint. TL and Operator, please prepare
            rollback status and before/after metrics.
TL: Rollback finished, 5xx is down, checking transaction backlog now.
Scribe: Logged rollback completed at 10:22, metrics at 10:24, resolved not yet verified.
Task Tracker: ACT-04 moved to Pending Verification/Done per its DoD;
              ACT-05 in progress, owner TL, checkpoint 10:30.
IC: Continue monitoring; Comms update status as improved while verification continues.
Timekeeper: Stakeholder update due 10:30; next technical checkpoint 10:35.
~~~

Here, **nobody self-declares recovery** just because the rollback command succeeded. Each role contributes a necessary piece for the IC to make an evidence-based decision.

## 8. Tools and Note-Taking Under Emergency Conditions

A complex incident management platform is not mandatory. A collaborative doc template, issue board, and reminder bot work well if they satisfy these principles:

- **Fast to open and edit when needed:** on-call engineers know the link from the runbook; fallback exists if the primary tool is down.
- **Proper permissions:** responders can read/write; important edits have audit or version history.
- **Quickly scannable:** events, decisions, owners, deadlines, blockers, and recovery metrics are immediately visible.
- **No duplicate sources of truth:** link between task board, timeline, and chat channel; avoid three boards asserting three different statuses.
- **Accurate timestamps:** includes timezone, editor identity, and edit/correction history.
- **Data protection:** never paste tokens, payment data, personal info, or sensitive security details into broadly accessible templates.
- **Resilient on unstable calls:** supports scratch notes entered subsequently with actual recording time, never faking real-time entries.

Bots can assist with timer reminders, ticket links, or status snapshots. However, **never automatically treat every chat message as a decision**, mark tasks done from exit codes, or infer root cause from a single graph. Authorized humans must confirm key conclusions.

### Minimal Incident Record Template

~~~yaml
# Example note data; not a live system configuration.
incident_id: "INC-2026-042"
title: "Elevated checkout error rate in region-a"
severity: "SEV-2 (provisional per internal policy)"
state: "mitigating"
timezone: "Asia/Ho_Chi_Minh"
first_known_impact: "2026-12-01T10:02:00+07:00 (estimated from dashboard)"
detected_at: "2026-12-01T10:04:00+07:00"
declared_at: "2026-12-01T10:06:00+07:00"
incident_commander: "On-call IC"
technical_lead: "Checkout TL"
communications_lead: "On-call Comms"
scribe: "On-call Scribe"
timekeeper: "On-call Timekeeper"
task_tracker: "On-call Action Coordinator"
impact: "Subset of region A checkout requests failing; scope under verification"
next_technical_checkpoint: "2026-12-01T10:25:00+07:00"
next_stakeholder_update: "2026-12-01T10:30:00+07:00"
timeline: "[link to timeline]"
actions: "[link to action tracker]"
evidence: "[link to access-controlled dashboard]"
~~~

The **first_known_impact** field notes "estimated" so readers do not mistake an aggregated metric bucket for the exact timestamp of the first failing request. When new facts shift this timestamp, save the source and log the correction explicitly.

## 9. Practice Scenario: Post-Deployment Checkout Errors

*This is a hypothetical scenario. SEV, times, metrics, actions, and roles are solely to illustrate note-taking and coordination; do not apply mechanically to production.*

### Context

At **10:02 ICT**, per subsequently queried metrics, the region A checkout error rate rose from roughly **0.4% to 27%**. Monitoring fired an alert at **10:04**. The team receives reports of payments with unclear status, so advising customers to retry repeatedly must be avoided until safety is verified. At **10:06**, the IC declares the incident with a provisional SEV and assigns TL, Operator, Communications Lead, and the three scribe/timekeeper/task-tracker roles.

### Timeline Updated During Response

| Event time (ICT) | Type | What Scribe records | Evidence or remaining gap |
| --- | --- | --- | --- |
| **10:02 (est.)** | Observation | Aggregated graph shows region A checkout 5xx spiking sharply. | Dashboard link; sampling interval must be noted. |
| **10:04** | Detection | Checkout alert paged to on-call. | Alert ID. |
| **10:06** | Command | IC declares provisional SEV-2, opens channel, assigns roles. | IC message, SEV runbook. |
| **10:10** | Hypothesis | TL suspects DB connection change in new release; dependency failure not ruled out. | Traces and diff insufficient to conclude. |
| **10:15** | Decision | IC prioritizes evaluating region-A-scoped rollback; TL must verify data compatibility. | DEC-07, owner TL, check time 10:17. |
| **10:17** | Approval | Authorized approver approves emergency change per procedure after preflight. | Change ticket and approver. |
| **10:18** | Action | Operator begins region A rollback; region B untouched. | Change/deploy log. |
| **10:22** | Action | Rollback finished per tooling; recovery not yet concluded. | Rollout status. |
| **10:24** | Observation | 5xx dropped to 0.6%; new transactions under test, backlog unclear. | Dashboard, TL verifying. |
| **10:30** | Comms | Comms sends update: service improved while verification continues. | Approved notice link. |
| **10:38** | Verification | Test transactions pass; backlog assigned reconciliation owner. | TL and business lead confirm. |
| **10:45** | Decision | IC transitions to resolved after observation window meets agreed team criteria. | Decision log, metrics, final notice. |

### Which Milestones Does the Timekeeper Protect?

At 10:06, the Timekeeper receives the 10:15 checkpoint from the IC and the 10:20 update schedule from Communications Lead. Before 10:15, the Timekeeper prompts the TL to present options with risks and verification criteria. By 10:17, if approval is still pending, the Timekeeper **does not authorize the rollback**, instead alerting the IC: "approval is blocking the option; need approver coordination."

At 10:20, if no new info exists, the Timekeeper still prompts Comms to send an on-time update with verified impact and next milestone. In this illustrative scenario, the actual schedule may be adjusted by IC/Comms with stated reasons; the table above only logs the update sent at 10:30. **Never assume** a 10:30 send was on time if 10:20 was previously promised without a rescheduling decision. Delays must be recorded.

### What Does the Task Tracker Show the IC?

| ID | Task / deliverable criteria | Owner | Due/checkpoint | Status at 10:19 |
| --- | --- | --- | --- | --- |
| ACT-01 | Segment impact: metric links by region/version. | Checkout TL | 10:12 | Done, dashboard linked. |
| ACT-02 | Check r42→r41 rollback data compatibility. | TL + DBA support; TL is owner | 10:17 | Done, confirmed. |
| ACT-03 | Approve emergency change, log ticket. | Change approver | 10:18 | Done. |
| ACT-04 | Roll back region A only, record pre/post versions. | Operator | 10:25 | In Progress. |
| ACT-05 | Verify 5xx/p95, new checkouts, and backlog. | Checkout TL | 10:38 | Not Started, waiting on ACT-04. |
| ACT-06 | Update status page / Support with approved info. | Communications Lead | 10:20 | In Progress. |
| ACT-07 | Reconcile stuck transactions post-recovery. | Product/Payments owner | Post-resolved, owner-confirmed due date | Not Started, moved to follow-up. |

When the operator says "rollback done" at 10:22, the Task Tracker moves **ACT-04 to Done per its execution DoD** but **does not close ACT-05**. This is the crucial separation between **technical action** and **user-experience confirmation**.

### When the Hypothesis Is Wrong

Suppose the rollback finishes, yet by 10:25 the error rate is still 27%. The Scribe must log **no improvement observed**, never editing the past timeline to claim "rollback was never proposed." The TL re-evaluates hypotheses; the IC selects the next investigation track; the Task Tracker cancels or updates tasks per recorded decisions; the Timekeeper sets new check-in and update times. Evidence refuting the initial hypothesis is vital to a blameless postmortem.

## 10. Shift Handoffs and Role Rotations

Incoming responders must know **actual current state**, **pending decisions**, and **active time commitments**. A handoff cannot just say "read the logs."

### Scribe Handoff

- Incident ID, status, active IC/TL/Comms, and primary record link.
- Which timestamps are verified vs. estimated or subject to clock skew.
- Open hypotheses, key decisions/approvals, active changes, evidence still needed.
- Unconfirmed or unentered timeline items and who can verify them.
- Links to sensitive evidence in restricted systems; never copy secrets into handoff notes.

### Timekeeper Handoff

- Next technical checkpoint and stakeholder update deadlines with **explicit timezones**.
- Which milestones slipped, known causes, and whether IC/Comms agreed to reschedule.
- Active escalation triggers and accountable owners.
- Reminder channels and fallback contacts if bots/tools fail.

### Task Tracker Handoff

- All open tasks, owners, deadlines, DoDs, and statuses.
- Which dependencies sit on the critical path, which blockers require IC escalation.
- In-flight changes and who is the sole controlling operator.
- Tasks executed yet pending verification, and items moved to follow-up.

### Shared Handoff Template

~~~text
INCIDENT: [ID] | SEV: [...] | STATUS: [...]
Current IC/TL/COMMS: [...]
Outgoing -> Incoming Scribe/Timekeeper/Task Tracker: [...]
PRIMARY SOURCES: [incident record, timeline, action board]
VERIFIED MILESTONES: [...]
ESTIMATED / NEEDS-CORRECTION MILESTONES: [...]
ACTIVE DECISIONS / APPROVALS / CHANGES: [...]
OPEN TASKS: [ID, owner, deadline, DoD, blocker]
NEXT TECHNICAL CHECKPOINT: [time + timezone]
NEXT STAKEHOLDER UPDATE: [time + timezone, owner]
ESCALATION THRESHOLDS: [...]
RESIDUAL RISKS / IMPACTS: [...]
INCOMING CONFIRMATION: "I assume the role and milestones as of [time]".
~~~

The incoming responder should **read back upcoming deadlines and critical blockers** to avoid dropped commitments during shift change. If a role holder drops unexpectedly, the IC temporarily assigns a replacement and announces it in the coordination channel.

## 11. Preserving Evidence for a Blameless Postmortem

A good timeline **is not meant to find someone at fault**. It reconstructs the decision environment during the incident: which data the team saw, which tools lagged, which permissions were missing, why a chosen path seemed reasonable at the time, and what friction prolonged recovery.

For the postmortem, the three roles contribute:

| Function | Evidence supplied | Improvement questions |
| --- | --- | --- |
| **Scribe** | Sequence of observations, changes, decisions, notices, outcomes; timestamp certainty. | "Why wasn't region B impact seen initially? What dashboard/trace segmentation was missing?" |
| **Timekeeper** | Planned vs. actual milestones, late updates, escalations. | "Why did emergency approvers take long to respond? Do we need backups or automation?" |
| **Task Tracker** | Tasks, owners, blockers, dependencies, verification waits, canceled/pivoted work. | "Which tasks lacked owners or DoDs; how should the runbook be updated?" |

Figures such as **time to detect**, **time to mitigate**, and **time to recover** must be calculated from clearly defined milestones and reliable evidence. If data is missing, record "insufficient evidence." Never backfill a timestamp just to hit an SLA target.

Examples of turning findings into concrete improvements:

- **Finding:** task board lacked an owner to check queue lag. **Improvement:** add "assign backlog verification owner" to the checkout runbook; verify in drills someone always takes it.
- **Finding:** status page slipped due to missing backup approver. **Improvement:** add escalation path and delegated approvers; test scenario where primary approver does not respond.
- **Finding:** timeline mixed local timezones, scrambling event order. **Improvement:** standardize ISO 8601 with offsets, split `occurred_at`/`recorded_at`, check clock sync.
- **Finding:** operator finished change and "service recovered" task was immediately closed. **Improvement:** separate execution DoD from business DoD; require verification evidence.

Each improvement needs an owner, due date, and verification method in a game day/drill or subsequent incident.

## 12. Common Pitfalls and Remedies

| Pitfall | Consequence | How to handle |
| --- | --- | --- |
| Scribe writes a nearly verbatim meeting transcript. | Wastes time, buries decisions, misses key events. | Log meaningful milestones, decision makers, sources, and detail links. |
| Recording hypotheses as facts. | Biases investigation, misleads comms, skews postmortem. | Label "hypothesis/verifying," update status after check. |
| Mixing impact time, alert time, and declaration time. | Distorts time metrics and response analysis. | Log raw milestones separately, noting source and certainty. |
| Rewriting timeline history to look "cleaner." | Destroys audit trail, makes decision reconstruction impossible. | Add timestamped addenda/corrections with reasons, preserving history per policy. |
| Timekeeper only nags "hurry up" without milestones. | Interrupts engineers without driving decisions. | Prompt with exact time, owner, needed info, and escalation path. |
| Equating update time with recovery ETA. | Creates false customer commitments. | Always separate comms schedule from ETA; never invent ETAs. |
| Assigning tasks to "Team X" with no owner. | Nobody feels accountable for reporting outcomes. | Assign one individual owner or tell IC the task is unassigned. |
| Marking task "done" when deploy exits 0. | Misses user impact and data consequences. | Separate execution from verification; require DoD and evidence. |
| Blocked on approval without telling IC. | Wastes wait time, misses escalations. | Tie blocker to the blocked decision; prompt the right authority. |
| Support roles change SEV, close incident, or approve changes. | Exceeds authority and corrupts state. | Update only after confirmation from IC/authorized owner. |
| Chat, task board, and status page show different statuses. | Recipients lose trust and act on stale info. | One primary record, linked broadcasts, sync after every decision. |
| Closing incident with unowned remaining work. | Failing transactions or improvements are dropped. | Move follow-ups to tracking system with concrete owners and due dates. |

## 13. Checklists for the Three Roles

### Upon Assuming the Role

- [ ] Confirmed with IC who serves as Scribe, Timekeeper, and Task Tracker; clearly stated if dual-hatted.
- [ ] Have incident ID, primary channel, current SEV/status, and trusted metric sources.
- [ ] Logged IC, TL, Communications Lead, approvers, and operator once assigned.
- [ ] Set technical checkpoint, stakeholder update schedule, and escalation conditions.
- [ ] Created action tracker with accountable owners, DoDs, and check-in times.
- [ ] Aligned on timestamp/timezone convention and where evidence links live.

### During Response

- [ ] Timeline separates observations, hypotheses, decisions, actions, and outcomes.
- [ ] Backfilled or addendum entries are marked with source and certainty.
- [ ] Every key decision records who decided, why, who approved, and when to re-check.
- [ ] Every active task has one owner, status, deadline, blocker, and DoD.
- [ ] In-flight changes record operator, scope, start/end, ticket link, and pre/post evidence.
- [ ] Timekeeper prompts active deadlines and alerts IC to delay/escalation risks.
- [ ] Communications Lead knows next update time and verified status.
- [ ] No sensitive data copied into channels with improper access permissions.

### Before Handoff or Closure

- [ ] Timeline, decision log, and action tracker align on major milestones.
- [ ] Incoming assignee reads back upcoming deadlines, blockers, and in-flight work.
- [ ] IC/TL confirmed recovery criteria using technical and business evidence.
- [ ] Final communications confirmed/sent by authorized roles per procedure.
- [ ] Residual actions have owners/due dates in the follow-up system.
- [ ] Update history, delay timestamps, and evidence links suffice for a blameless postmortem.

## 14. Practice Exercises and Evaluation Hints

### Exercise A — Classifying Entries

You receive four messages: (1) "Looks like the new release overloaded the DB"; (2) "Metrics show p95 rose to 4s around 09:15"; (3) "IC decided to prioritize disabling the feature flag after check"; (4) "Operator disabled flag at 09:24, error rate unchanged." Classify into **hypothesis, observation, decision, action/outcome** and identify missing info in each.

*Hint:* (1) is a hypothesis needing TL and trace verification; (2) is an observation needing metric source/window; (3) is a decision needing owner, scope, approval, and abort conditions; (4) is an action with timestamp and initial outcome, needing change/metric links to conclude.

### Exercise B — Handling Delayed Updates

Status page promised an update at **11:00 ICT**. At 10:59, the TL is running a production change and has no new figures. What should the Timekeeper do?

*Hint:* Remind Communications Lead to use already verified facts, briefly query IC/TL if safe, and publish on time noting "no significant change" if accurate. If unable to send, alert IC and record delay duration plus new promised time; never invent a recovery ETA.

### Exercise C — Spotting Unowned Tasks

Chat contains "need to check duplicate transactions before closing." Nobody claims it; the IC is about to declare resolved because 5xx returned to normal. What must the Task Tracker do?

*Hint:* Log an unassigned action with DoD to check duplicates and business impact; notify IC/TL that this is a **verification gap** needing resolution or authorized risk acceptance. Do not self-close the action or override the IC on resolved status.

### Exercise D — Reconstructing the Timeline

Application logs show **03:05 UTC**, the responder's dashboard displays **10:06 ICT**, and the Scribe enters it into the doc at **10:09 ICT**. Which timestamps should be stored?

*Hint:* 03:05 UTC equals 10:05 ICT if clocks are synced and meanings match; 10:06 may be dashboard observation time, 10:09 is recording time. Verify sources, metric lag/sampling windows, log `occurred_at`/`observed_at`/`recorded_at` appropriately, and note assumptions rather than collapsing everything into one timestamp.

### Exercise E — Shift Handoff Drill

Prepare a one-minute handoff from a real or simulated timeline and action tracker. The recipient must read back **the two nearest checkpoints, three top blockers, and tasks pending verification**. Measure whether any customer update was missed or any task was marked done before meeting its DoD.

## Key Takeaways

**The Scribe preserves what happened and the evidence; the Timekeeper protects commitment cadences; the Task Tracker ensures every task has an owner, completion criteria, and check-in time.** Together they serve the IC, TL, Operator, and Communications Lead by maintaining one shared source of truth, preventing lost decisions, and enabling teams to coordinate under pressure. An honest timeline, clear update schedule, and verifiable action board form the foundation for **reducing impact, confirming recovery, handing off safely, and learning from incidents without blame**.

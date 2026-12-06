# Reassessing Impact and Resources as the Situation Evolves

## Learning Objectives

After this lesson, learners will be able to:

1. Recognize **signals that change the incident picture** and proactively trigger reassessment instead of continuing under initial assumptions.
2. Re-evaluate **scope, severity, and impact trends** using data on users, services, business journeys, SLIs/SLOs, data integrity, and risk of spread.
3. Audit **real response capacity**: people, roles, domain skills, shift hours remaining, approval authorities, access permissions, tooling, and target system headroom.
4. Propose policy-based severity upgrades/downgrades, adjust objectives, reprioritize queues, and add or release staffing without disrupting critical tasks.
5. Record reassessment decisions, communicate accurately by audience, and hand off cleanly when multiple teams, regions, or concurrent incidents unfold.
6. Practice the loop **detect change → reassess impact and response capacity → decide → reallocate → verify → update**, with examples and checklists ready for runbooks.

This lesson belongs to the **Response Coordination** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** competency. The competency spans managing service incidents from detection, impact classification, and Incident Command through investigation, mitigation, and recovery verification—alongside emergency communications, blameless postmortems, runbook improvements, and drills. The focus here is not scoring severity once at open, but **reassessing when reality diverges from the latest summary**.

> **Principle:** Severity, remediation plans, and staffing are **assessments that evolve with evidence**. Freezing them just to avoid re-notifying stakeholders can worsen the incident; changing them erratically without evidence creates noise and churn. The Incident Commander (IC) must clarify **what changed, who is impacted, whether capacity remains sufficient, and which decisions need adjustment**.

## 1. Why Is Continuous Reassessment Needed?

At declaration time, on-call engineers often see only partial symptoms: rising error rates in one region, one service dropping connections, or one workflow failing. Minutes later, fresh evidence can show:

- Initial API errors actually break the **end-to-end checkout journey**.
- One region looks healthy while customer reports show users on a specific device segment still fail.
- Mitigation cuts 5xx, yet **backlogs and duplicate-transaction risks** remain.
- Failure spreads from one component into a shared dependency.
- Error rates stop climbing, yet **monitoring loses data**, leaving stability unconfirmed.
- The active Ops Lead gets pulled into a second incident, lacks production change authority, or approaches shift end mid-operation.

In every case above, clinging to initial severity, staffing, and action order fails. **Reassessment** is a deliberate effort to update the picture and adjust plans when warranted—not merely updating the timestamp on a SITREP.

### 1.1. Three Layers Reassessed Together

| Layer | Core Question | Example |
| --- | --- | --- |
| **Impact** | Who, which functions, and which regions are affected; what are the data and risk implications? | APAC checkout fails 12% of requests; some timed-out transactions committed backend. |
| **Response demand** | How many investigation/mitigation/comms tracks and approval authorities does this impact require? | Needs Payments, DB, Gateway, Security if data risk deepens, plus Comms for CS. |
| **Response capacity** | Do we actually have matching people, tools, permissions, time, and focus? | 2 on-call responders, yet one dual-hats IC/Ops and no authorized DBA is present. |

**Impact and capacity interact bidirectionally.** Spreading impact raises staffing demand; lacking skilled responders or observability slows impact reduction, requiring revised objectives and messaging. Assessing one layer while ignoring the other two yields unworkable plans.

### 1.2. Reassessment vs. Routine Status Updates

- **Status update:** "Error rate dropped from 16% to 8%, Ops re-measuring, next update 09:30."
- **Reassessment:** "Error rate fell yet callback backlog is rising and transaction integrity remains unproven. Not ready for recovery; keeping P0 reconciliation task, paging queue-oncall, holding replay."
- **Plan adjustment:** "Since impact expanded to EU, adding EU Gateway workstream, reviewing severity, and shifting 1 SME from root-cause deep dive to user-impact verification."

A good SITREP is both input and output of reassessment. Not every new fact changes severity or staffing; yet **every material shift must be evaluated and its conclusion recorded**.

## 2. When Must Reassessment Trigger?

The IC can reassess on the runbook's periodic cadence, yet **never wait for the clock when critical signals arrive**.

### 2.1. Impact- and Risk-Driven Triggers

| Signal | Why Revisit? | Initial Action |
| --- | --- | --- |
| Errors appear in a **new region, service, or user journey** | Blast radius exceeds assumptions; may alter severity and paging | Verify source/scope, update impact map, page dependency owner. |
| Failure rate or latency climbs sharply | Current plan may not keep pace | Alert IC immediately; evaluate containment/tightening cadence. |
| **Data loss, duplication, exposure, or corruption** detected | Availability metrics understate severity | Trigger relevant playbooks, lock guardrails, summon domain/approval authorities. |
| Critical SLO/SLI or business journeys worsen | Small technical bug may carry major business harm | Re-check severity criteria against fresh evidence. |
| Monitoring / synthetics / CS **contradict** | May misjudge severity or miss impacted user cohorts | Assign verification and mark unverified scope; hold recovery claims. |
| Mitigation **underperforms, causes side effects, or hits stop triggers** | Objectives, risks, and staffing must pivot immediately | Halt/revert per runbook, align Ops/IC, summon needed help. |
| Partial recovery while backlog or data stays unclear | Risk of downgrading severity or releasing staff too early | Shift focus to verification, keep monitoring owners. |
| Recovery confirmed or recurrence detected | Must transition phase, cadence/staffing, or reopen actions | Match runbook criteria and announce changes appropriately. |

### 2.2. Capacity-Driven Triggers

| Signal | Potential Problem | What to Review |
| --- | --- | --- |
| One owner holds multiple P0 tasks and starts missing `report_by` | Overload or insufficient observation bandwidth | Split tasks, transfer ownership, or cut WIP. |
| Missing specialist or authorized approver | Safe options cannot execute | Escalate per runbook, re-scope, or pick authorized alternatives. |
| Shift ends mid-rollback or failover | Coordination gap and conflicting-edit risk | ACKed handoff, verify server job state before switching control. |
| Another concurrent incident demands the same SME or tool | Resource contention and priority clashes | Coordinate across incidents, call backups, announce capacity limits. |
| Vendor or external dependency unresponsive | Changes recovery timeline and option assumptions | Trigger vendor/contract escalation and cut impact on our side. |
| Chat, pager, dashboard, or system access fails | Loss of visibility or coordination | Switch to fallback channels; mark states "unverified." |
| Responders fatigued or error-prone from prolonged shifts | Operational error risk rises even though headcount looks flat | Schedule relief handoffs; add peer checks on risky actions. |

**Roster presence is not capacity:** seeing three names "on call" does not prove all three are available or accepted roles. Confirm ACKs, permissions, current load, and ability to report on time.

## 3. Reassessing Impact: Moving from Technical Signals to User Reality

Severity and staffing should reflect **real consequences and credibly foreseeable risk**, never a single 5xx chart alone.

### 3.1. Six Dimensions of Impact to Check

| Dimension | Question | Example Evidence |
| --- | --- | --- |
| **Availability and quality** | Which flows are unusable, how high is latency, is there a workaround? | SLIs, APM, end-to-end synthetics, business success rates. |
| **Scope** | Which regions, tenants, cohorts, devices, or versions are hit? | Segmentation by region/client/version, CS tickets, test probes. |
| **Timing** | When did it start, is it sustained or recurring, is data fresh? | Timezone-aware timestamps, metric windows, alert history. |
| **Integrity / security** | Any risk of data loss, corruption, duplication, exposure, or suspicious access? | Transaction reconciliation, audit logs, authorized security evidence. |
| **Business / user consequence** | Which core journeys, revenue, operations, or obligations are affected? | Failed orders, CS load, business stakeholders. |
| **Spread and dependencies** | Could it cascade to other services, pools, regions, or vendors? | Dependency maps, capacity, traces, failover/queue lag. |

Separate three levels of claims:

- **Confirmed:** "Synthetic checkout failed 7/10 runs at Singapore probe, 09:10–09:15 ICT."
- **Bounded estimate:** "Roughly 10–15% of APAC checkout requests show errors in available telemetry; cannot translate to unique customer count."
- **Hypothesis/risk:** "Timed-out requests may have committed; reconciling to evaluate retry risk."

Never write "15% of customers impacted" just because a metric reads "15% failed requests." **Units, denominators, scope, and time windows** must stay explicit; request volume does not equal users or transactions.

### 3.2. Mapping Blast Radius via Dependencies

A Database incident rarely affects only the service named DB. Ask:

1. Which services depend on it directly or transitively?
2. Which user journeys traverse that service?
3. Are any regions/tenants/traffic slices still healthy as controls?
4. Do mitigations like traffic shifting push load onto other components?
5. If errors clear at the Gateway, could queues or downstream reconciliation still carry damage?

Illustrative diagram:

```mermaid
flowchart LR
    U["Checkout Users"] --> G["API Gateway"]
    G --> P["Payments API"]
    P --> D[("Transaction DB")]
    P --> Q["Callback Queue"]
    Q --> W["Fulfilment / Reconciliation"]
    G --> A["Auth Service"]
    D -. "Saturation / timeout" .-> P
    P -. "Timed out yet possibly committed" .-> Q
```

If errors surfaced at Gateway while root risks touch DB and queues, **the impact map must expand**. You may still need owners checking transaction integrity and callback backlogs even after Gateway metrics drop.

### 3.3. Data Reliability Must Also Be Reassessed

Teams can lose monitoring right when infrastructure breaks. When data goes missing:

- Record **UNKNOWN / TELEMETRY DEGRADED** with when gaps started—never substitute "no errors."
- Use synthetics, customer reports, or dependency metrics as supplemental evidence, noting limits.
- Assign an owner to restore observability if it affects active decisions.
- Maintain guardrails, vigilance, and uncertainty notices rather than downgrading severity just because charts went silent.

Conflicting evidence does not automatically mean one source is broken: Gateway 5xx may fall while checkout still fails downstream. **Check measurement scope**, never average metrics across incompatible units.

## 4. Updating Severity by Policy, Not Gut Feel

Severity drives mobilization and priority. It usually mirrors **impact magnitude and urgency**, while exact definitions, decision rights, and notification obligations **belong to organizational policy**.

### 4.1. Principles for Re-Evaluating Severity

1. **Gather fresh facts:** scope, function, data, safety, duration, spread potential.
2. **Check active severity table:** apply internal criteria; never adopt illustrative lesson percentages as rules.
3. **Acknowledge evidence gaps:** respond conservatively under high risk even before full metrics arrive; record rationale and reviewer.
4. **Confirm decision authority:** IC or policy-designated role; involve Security/Privacy/Business when needed.
5. **Log old → new severity, effective time, basis, and updated ownership.**
6. **Trigger operational effects:** page additional roles, adjust cadence, update messaging and approval paths.
7. **Publish to right audiences:** Comms aligns internal/external notices per process so three teams don't use three severities.

Do not wait for every technical hypothesis to settle before upgrading severity when real impact is clear. Conversely, **never auto-downgrade severity right after one positive graph** while backlogs and data integrity remain unverified.

### 4.2. Illustrative Scenario: Changing Severity

| New Fact | Questions to Weigh | Reasonable Decision |
| --- | --- | --- |
| Errors rise in one region, core flow impacted | Meets current level thresholds? Verified scope? | Maintain provisional severity, prioritize mitigation. |
| Impact spreads across multiple regions or core business channels | Crosses higher level criteria? Needs extra IC/Comms/Ops? | Propose severity upgrade per policy, mobilize backups. |
| Signs of potential duplicate transactions | Do data/security policies define separate triggers? | Prioritize data protection, summon specialists, consider escalation. |
| 5xx drops post-rollback while one region's synthetics fail | Are recovery criteria met and risks closed? | Hold off downgrading based on one metric alone. |
| Regions stabilize and reconciliation passes runbook checks | Still need emergency response or move to monitoring? | Consider loosening cadence/releasing staff and confirming recovery properly. |

This is not a hard-coded map from scenarios to SEV-1/SEV-2/SEV-3. Organizations define severity by revenue, user counts, SLOs, data sensitivity, notification mandates, or combinations thereof.

### 4.3. Severity-Change Decision Template

```text
[IMPACT / SEVERITY REVIEW] INC-20260416-0042 | 09:24 ICT
Current severity: SEV-2 (provisional) | Proposed: SEV-1
New evidence: Synthetic checkout failing in APAC and a subset of EU users;
              reconciliation sample shows timed-out requests may have committed.
Known impact: Subset of payments incomplete; exact affected user scope and
              transaction integrity remain unverified.
Policy mapping: <internal severity criteria applied>
Decision authority: <authorized role per policy>
Decision: <approved or pending, with rationale>
Operational consequences:
  - Page EU Gateway owner, DB/reconciliation, and backup Comms.
  - Update cadence, SITREP, action board, and runbook escalations.
Next reassessment: 09:34 ICT or IMMEDIATELY on new risks.
Evidence/timeline: <link>
```

`Decision` must be completed by someone actually holding authority; templates do not substitute for approval. While pending, display current active severity clearly alongside vigilance and immediate-alert rules.

## 5. Auditing Capacity: Counting Heads Is Not Enough

Response capacity is more than people online. Check **workload, skills, permissions, tooling, time, and coordination bandwidth**.

### 5.1. Practical Capacity Audit Table

| Resource Group | What to Check | Signs of Shortage |
| --- | --- | --- |
| **Command / coordination** | IC ACKed, backup available, Scribe and cadence active? | IC debugging directly while decisions pile up; nobody maintaining timeline. |
| **Investigation** | SMEs covering key dependencies, tools/logs, read access, consolidator? | Many hypotheses untested; teams citing conflicting dashboards. |
| **Mitigation / recovery** | Ops Lead, executor, verifier, production edit rights, rollback plan? | Approver absent; `READY` tasks stalled with no safe executor. |
| **Communications** | Comms/backup ACKed, publishing authority, approval path? | CS pinging engineers directly, status-page deadlines slipping, conflicting info. |
| **Infrastructure / tools** | Metrics, logs, traces, pager, chat, incident tool, bridge, automation up? | Cannot measure outcomes, issue commands, or communicate. |
| **Time and focus** | Shift time left, tasks per person, competing incidents? | Owners repeatedly miss `report_by`; urgent work interrupted by sync pings. |
| **Vendors / external dependencies** | Support contacts and required escalation paths ready? | Downstream degradation drags on with zero vendor confirmation. |
| **Authority and compliance** | Approvers, Security/Privacy/Legal available when incident type demands? | Technically viable option blocked from executing. |

A five-person team with only one DB expert already holding three P0 tasks can be **more capacity-constrained than a three-person team with balanced ownership**. Reassess based on **real bottlenecks**, never blaming "lack of effort."

### 5.2. Distinguishing Available, Assigned, and Loaded

| Responder Status | Count as Usable Capacity? | Action Needed |
| --- | --- | --- |
| Listed on schedule yet hasn't replied to page | **Not yet** | Page backup / escalate per runbook. |
| ACKed role yet handling another incident | **Only up to confirmed remaining capacity** | Align cross-incident priorities; pull others if overloaded. |
| Skilled yet lacks production/approval rights | **Can help prep/investigate**, not execute | Summon authorized roles; never bypass policy. |
| Running async production operation | **Occupied with risky work**, add no conflicting tasks | Monitor job, protect focus, prep backup. |
| Near shift end with ACKed successor | **Eligible for controlled handoff** | Transfer state, permissions, risks, and effective time. |
| Finished work with no remaining risk | **Eligible to reassign/release** | IC updates board and roster instead of holding them on bridge indefinitely. |

Track **capacity to take new work**, not merely "online" status. Someone pulled in for 10-minute advice does not automatically own an entire workstream.

### 5.3. Tracking WIP, Bottlenecks, and Dependencies

**Work in progress (WIP)** is active unfinished work. When WIP outstrips capacity, context-switching spikes and top-priority items stall.

IC/Ops should ask:

- How many **imminent-decision items** does each owner carry right now?
- Which tasks stall waiting on one person, input, or approval?
- Is low-priority work tying up an engineer needed on a P0 risk?
- Which edits can wait to protect a critical production change?
- Can async reports and stream leads replace holding everyone on a bridge?

For example, `DB-01` reconciliation and `MIT-04` replay prep both rely on one DBA. Instead of piling on five more items, IC protects the DBA's time for reconciliation, keeps replay `BLOCKED`, and assigns another SME to watch dashboards.

## 6. Structured Reassessment Loop

Reassessment can be quick when facts are clear, or deeper as impact expands. Keeping a steady question structure avoids missed risks and gaps.

```mermaid
flowchart TD
    A["Trigger: impact, risk, or capacity changes"] --> B["Verify fresh evidence and data gaps"]
    B --> C["Reassess scope, severity, and spread risk"]
    C --> D["Audit capacity: owners, WIP, skills, permissions, tools, shifts"]
    D --> E{"Current plan still sufficient and safe?"}
    E -- "Yes" --> F["Hold plan; record rationale and next review"]
    E -- "No" --> G["IC/authorized role adjusts priorities, escalations, guardrails"]
    G --> H["Reallocate tasks, staffing, scope, and cadence"]
    H --> I["Owners ACK; verify active changes and dependencies"]
    I --> J["Update SITREP, action board, decision log, Comms"]
    F --> J
    J --> K["Verify post-change; return to watching triggers"]
    K --> A
```

### Step 1 — Catch Triggers Early Without Waiting for a Meeting

Any owner spotting spreading errors, data risks, unowned hazardous work, or broken observability reports immediately via urgent paths. Initial notice contains at least:

- Incident ID and timestamp.
- Observations/sources/windows separated from hypotheses.
- New impact/risk delta vs. latest SITREP.
- Any active tasks needing immediate halt or protection.
- Who must join the decision right away.

### Step 2 — Build a "Before and After" Picture

Reassessment must answer **what shifted since the plan was locked**:

| Dimension | Before | After / Newly Learned | Gap Requiring Action |
| --- | --- | --- | --- |
| Scope | APAC only | EU reports arriving, not fully checked | Page EU owner, segment metrics by region. |
| Failure mode | Checkout failing | Some timeouts committed | Hold no-replay guardrail, pull in DB. |
| Trend | 5xx climbing | 5xx dropped post-mitigation yet synthetics still fail | Shift capacity to end-to-end verification. |
| Capacity | Ops has 2 owners | One owner pulled to another incident | Reassign tasks and get backup ACK. |
| Tooling | Dashboards current | Pool B telemetry lagging 10 min | Do not conclude healthy; use synthetics/alt sources. |

The "After" column can read **unverified**. Never freeze every decision waiting to fill every cell perfectly; take cautious authorized steps meanwhile.

### Step 3 — Lock Impacts on Objectives and Severity

IC decides whether immediate objectives must shift:

- From "find checkout 5xx root cause" to "protect transaction integrity and halt spread."
- From "execute rollback" to "verify traffic shift and block conflicting edits."
- From "cut errors fast" to "check stability, backlog, and transactions before declaring recovered."

If evidence crosses policy severity thresholds, the authorized role upgrades/downgrades and logs it. Mitigations **never gain extra execution rights or skip approvals** merely because severity rose.

### Step 4 — Compare Capacity Against Demand and Locate Bottlenecks

Skip fake mathematical staffing formulas; ask operational questions:

- Do we have **the right people with skills and permissions** on top risks right now?
- At current load, can P0 tasks deliver before the next decision cycle?
- Are tasks blocked on missing approvers/permissions, or is someone double-booked on conflicting work?
- Must IC step back from debugging, or add Scribe/Comms/SME help for new dependencies?
- If we summon more responders, do they have concrete deliverables or just add noise?

Add people **only to clear roles and deliverables**. Inviting 30 engineers with no owners or outputs swamps the IC further.

### Step 5 — Make Reallocation Decisions

Options include:

- Paging **backup/secondary on-call** for a workstream.
- Naming a **sub-lead** for a new branch to reduce direct pings to IC.
- Shifting an SME from non-urgent root-cause digging to data-risk checks.
- Canceling obsolete tasks or holding conflicting queue edits.
- Pulling an approver or Security/Privacy/Business liaison for **one exact decision**.
- Splitting long responses into ACKed shifts before operators burn out.
- Cutting all-hands calls and shielding Ops/Investigation focus.
- Once stable: shrinking the war room and returning staff while retaining monitoring owners.

Every reassignment requires **incoming owner ACK and handoff time**; never leave two people assuming the other is driving.

### Step 6 — Publish and Verify After Adjusting

Decisions must produce **concrete updates** across the incident record, SITREP, action board, role roster, and Comms. Then verify whether adding people or shifting priorities **actually cleared the bottleneck** rather than just lengthening the board.

## 7. Reassessment Templates for Incident Command

### 7.1. "Reassessment Card" Template

```text
[REASSESSMENT] INC-20260416-0042 | as of 09:28 ICT (UTC+07:00)
Trigger: checkout errors spreading to EU; DB saw committed timeouts.
Current severity: SEV-2 (provisional); upgrade review: checking policy.
Impact CONFIRMED: APAC checkout failing; EU synthetics failing in new sample.
Impact UNKNOWN: actual customer count, whether duplicate transactions occurred.
Data/source: <dashboard> 09:23–09:27; <synthetic> 09:26–09:28.
Risk/guardrail: Do not replay callbacks; do not declare recovery.
Objectives:
  O1 — protect transaction integrity (P0), owner @db-oncall.
  O2 — cut checkout errors by region (P0), owner @ops-lead.
  O3 — verify EU scope and align messaging (P1), owner @eu-oncall.
Response capacity:
  IC: @ic-oncall (ACK); Ops: @ops-lead (ACK, holding 2 actions).
  DB: @db-oncall (ACK, needs queue-oncall support).
  EU: @eu-oncall (PENDING ACK).
  Comms: @comms-primary (ACK); backup: @comms-secondary.
  Approval/tool blockers: <if any>.
Decisions requested:
  1. Page EU backup if primary fails to ACK per runbook.
  2. Hold replay BLOCKED, focus capacity on reconciliation.
  3. Review severity/cadence per policy once EU impact confirmed.
Next review: 09:38 ICT, or IMMEDIATELY on data loss/duplication.
Record/timeline: <link>
```

Notice how it separates **knowns and unknowns** before mapping staffing needs. Never treat `PENDING ACK` as active ownership; IC arranges interim coverage or backups.

### 7.2. Resource Reallocation Decision Template

```text
[RESOURCE / PRIORITY DECISION] INC-20260416-0042 | D-07 | 09:30 ICT
Evidence: EU synthetics show new failures; transaction retry safety unproven.
Priority objective: protect data before replay; contain multi-region impact.
Decisions:
- INV-ROOTCAUSE-04: deprioritize; keep owner yet defer production tests.
- INV-DB-02: continue reconciliation, owner @db-oncall; page @queue-oncall to assist.
- INV-EU-01: assign @eu-oncall, require ACK and report back before 09:36.
- MIT-REPLAY-03: remain BLOCKED, no ad-hoc execution.
- Comms: prepare scope update citing verified facts only.
Constraint: all production changes obey active approvals and guardrails.
Decision owner: <IC / policy-authorized role>
Scribe: update board, timeline, and SITREP; next review 09:38.
```

Strong decisions clarify **what stops, what continues, who genuinely owns it, and when it re-evaluates**. Saying "pull in EU team" without deliverables adds attendees without adding recovery capacity.

### 7.3. Reprioritizing When Impact Drops Yet Risk Remains

```text
[PHASE / RESOURCE REVIEW] INC-20260416-0042 | 10:05 ICT
Status: Gateway 5xx improved; regional synthetics passed runbook observation
        window. Callback backlog still under reconciliation.
Verified: mitigation functioning within tested scope.
Unverified: queued transaction handling and safe retry boundaries.
Decisions:
- Retain @db-oncall + @queue-oncall accountable for reconciliation.
- Ops shifts focus from deployment to VERIFYING/MONITORING.
- Release SMEs with no open tasks once they ACK handoff/completion.
- IC announces looser update cadence per policy, keeping recurrence triggers.
- Comms updates "monitoring," without declaring RESOLVED prematurely.
Next review: <exact timestamp with timezone>.
```

## 8. Escalating When Demand Exceeds Current Capacity

**Escalation** secures extra skills, approvals, staffing, cross-team alignment, or vendor help. It does not mean "dumping accountability upward."

### 8.1. Picking the Right Escalation Path

| Bottleneck | Escalation Target | Info to Prepare |
| --- | --- | --- |
| Missing technical owner | Backup on-call, service owner, shift coordinator | ID, impact, needed skills, response deadline, concrete task. |
| Missing production rights or approval | Approver / emergency change authority per policy | Option, benefits, risks, blast radius, rollback, evidence. |
| Data / security suspicion | Security/Privacy/DB/Legal per playbook | Permission-appropriate facts, scope, evidence preservation, stop conditions. |
| Two incidents fighting over one SME | Both ICs and authorized resource coordinator | Impact/priority per incident, WIP, substitutes, delay risks. |
| Vendor dependency | Vendor support / contract contact and internal liaison | Ticket, impact, region, timestamps, shareable technical facts. |
| Coordination / observability tool failure | Tool owner and fallback channels | Failure scope, state-loss risk, temporary timeline plan. |
| Prolonged incident, fatigued on-call team | Operations manager / staffing lead per process | Roster, active tasks, what needs handoff and when. |

### 8.2. Strong Support-Request Message

```text
[ESCALATION — RESOURCE NEEDED] INC-20260416-0042 | 09:31 ICT
Current level: SEV-2 (under reassessment per policy)
Impact: APAC checkout failing; suspected spread to EU; transaction integrity unclear.
Need: 1 queue SME with callback read permissions and safe reconciliation skill.
Specific task: assist INV-DB-02 checking backlog/idempotency, read-only.
Why urgent: replay/recovery decisions depend on this output.
Guardrail: Do not replay or alter data without approval.
Desired reply: <per runbook/escalation>;
               reply ACK/DECLINE so IC can allocate tasks.
Channel/record: <incident link> | Contact: @ic-oncall
```

Never paste raw sensitive logs or PII into escalation calls. Provide permissioned links when recipients genuinely need raw evidence.

### 8.3. If the Paged Responder Still Cannot Help

- Track page/ACK/DECLINE trail and runbook escalation timers.
- Keep tasks in `PENDING_ACK/BLOCKED` until owned; never pretend work is underway.
- Look for safe alternative mitigations within current authority, noting limits.
- Update uncertainty levels and credible ETAs if any; **never promise recovery just because you escalated**.
- For regulated urgent obligations, invoke policy priority paths; missing specialists never justify skipping guardrails.

## 9. Coordinating Capacity Across Concurrent Incidents

One on-call may receive pages for two incidents at once; a shared dependency (like a Database) may create staffing or deployment contention across incidents.

### 9.1. Never Prioritize by Who Pings Loudest

When competing for resources, ICs or authorized coordinators compare facts:

- User impact and data/safety risks of each incident.
- Policy severity and urgency of pending decisions.
- Skills/permissions held uniquely by one person vs. backup availability.
- Which actions will stall and the cost of delaying each.
- Can one specialist consult briefly instead of owning both incidents?
- Do both incidents risk editing a shared resource concurrently?

Example:

| Resource | Incident A | Incident B | Sound Resolution |
| --- | --- | --- | --- |
| Sole DBA with schema rights | Reconciling transactions at risk of duplicate writes | Analyzing a low-impact reporting bug | Prioritize by impact/risk; find a log-reading SME for B. |
| Gateway executor | Shifting checkout traffic | Another incident wants to roll back shared ingress | Assign a change coordinator and execution sequence; block concurrent writes. |
| Communications Lead | Both incidents need customer notices | Update windows overlap | Page backup, split schedule owners, keep messages and IDs distinct. |

Keep **separate incident IDs, timelines, and decisions** unless policy confirms both reports describe one single incident. On shared dependencies, name a liaison and cross-link records; never merge solely due to overlapping timing.

### 9.2. Never "Steal" Capacity via Stale Ownership

When the IC moves an SME to a higher-priority incident:

1. Check for in-flight tasks or active production changes.
2. Hand off tasks formally, confirm incoming **ACK**, and lock effective time.
3. Log active guardrails and decisions; ensure old automation cannot keep firing.
4. Update owners/task boards across both incidents to mirror live work.
5. Notify dependent stakeholders of revised report-back times.

Leaving a bridge does not stop jobs an engineer already triggered; verify live system state and concurrency controls before transferring edit control.

## 10. Shift Handoffs and Sustainable Operations

Incidents can outlast safe human attention spans. When reassessing capacity, distinguish **theoretical headcount** from **sustainable shift coverage**.

### 10.1. Risks of Prolonged Responses

- IC stays on continuously and loses big-picture judgment.
- Executor keeps tweaking configs without peer guardrail checks.
- Incoming shift lacks dashboard, pipeline, data-store, or channel access.
- Outgoing owner signs off while `report_by` reminders still target them.
- Staff stay pinned on a bridge with zero active work, starving response to new incidents.

The fix is not imposing one arbitrary shift length worldwide, but applying your on-call welfare policy and **arranging successors early before outgoing owners burn out**.

### 10.2. Risk-Focused Handoffs Over Reciting Full History

```text
[REASSESSMENT / SHIFT HANDOFF] INC-20260416-0042 | 10:00 ICT
Role transfer: Operations Lead @ops-a -> @ops-b (proposed)
Severity/state: SEV-2 / MITIGATING (per incident record)
Current impact: APAC checkout improving; backlog unverified.
Objective: Verify end-to-end and transaction integrity before resolved.
Active action: MIT-07 updated route; VER-03 measuring synthetics.
Guardrail: Do not replay callbacks without reconciliation and approval.
Risk: Pool B headroom tight; watch closely as traffic climbs.
Blocker: INV-DB-02 waiting on queue-oncall; link <task board>.
Open decision: Expand traffic shift after measurement window?
Report checkpoints: Ops 10:12, DB 10:15, Comms 10:20 ICT.
Sources: <SITREP> <change log> <timeline>
@ops-b please [ACK OPS HANDOFF] after verifying job, dashboards, and permissions.

[ACK OPS HANDOFF] Taking Ops from 10:00 ICT;
checked job state, guardrails, and open tasks.

[ROLE UPDATE] Ops @ops-a -> @ops-b effective 10:00 ICT.
```

Never mark handoff complete before successor ACK. If the outgoing shift drops unexpectedly, the IC activates runbook fallbacks and records interim ownership, prioritizing safety of running changes.

### 10.3. When Should Staffing Be Released?

Consider returning unneeded SMEs when:

- Impact is contained within acceptable scope and no imminent decisions depend on that SME.
- Their tasks are `DONE`, `CANCELLED`, or cleanly handed off.
- Guardrails, edit locks, and production jobs are in safe states.
- Monitoring/verification owners, backups, and re-page triggers exist.
- Comms knows who receives updates and when.

**Releasing people is not closing the incident.** You can scale down from a large response to a lean monitoring crew while recovery and reconciliation verification continue.

## 11. Case Study: Regional Spread Amid Missing Data Permissions

Simulated learning scenario, not a real incident. IDs, timestamps, metrics, and thresholds illustrate decision logic; **use your real organizational policies for severity and authority**.

An e-commerce platform runs Gateway, Payments API, Transaction DB, and Callback Queue. APAC checkout starts failing; on-call declares `INC-20260416-0042` at **09:12 ICT**, provisional `SEV-2`. IC and Ops ACK; DBA runs reconciliation; Comms preps CS notice.

### 11.1. Initial Picture

```text
[SITREP #1] INC-20260416-0042 | as of 09:16 ICT
Severity: SEV-2 (provisional) | State: INVESTIGATING
Impact confirmed: APAC checkout errors elevated; Gateway 5xx ~16%
                  of requests in 09:11–09:15 window.
Unknown: customer count, root cause, timed-out transaction status.
Objectives:
  - O1: prevent spread, owner @ops-lead.
  - O2: protect transaction integrity, owner @db-oncall.
Resources:
  - IC @ic-a (ACK), Ops @ops-a (ACK), DB @db-a (ACK), Comms @comms-a (ACK).
Next update: 09:26 ICT | Evidence: <dashboard> <timeline>
```

Initially only one region is known and no data risk is proven. The team pauses rollout, checks routing, and checks transaction safety.

### 11.2. Event Stream Shifting Response Demand

| Time (ICT) | Fact or Shift | Reassessment Implication |
| --- | --- | --- |
| **09:18** | DB sees some timed-out requests committed on backend. | Retry/replay risk unclear; add guardrail and prioritize reconciliation. |
| **09:21** | CS gets EU user reports; EU synthetics fail 4/10 runs. | Possible blast-radius expansion; do not generalize to all EU yet. |
| **09:23** | Ops proposes controlled traffic shift off pool A, yet pool B headroom is tight. | Assign capacity verifier/approver; never shift traffic blindly. |
| **09:25** | DBA investigates yet lacks callback-log read rights; backup DBA handles another incident. | Capacity short despite "two DBAs on roster"; escalate for proper access. |
| **09:28** | IC reallocates adding EU owner and queue-oncall; reviews severity per policy. | New assignees must ACK; updates queue and cadence. |
| **09:34** | EU lead confirms errors cluster on route A traffic; helps check capacity. | Reinforces scoped mitigation; root cause still unverified. |
| **09:39** | Approved traffic shift cuts 5xx to ~5%; synthetics still fail in one region. | Partial impact relief; shift staff to `VERIFYING`, do not declare recovered. |
| **09:48** | Ops-a pulled to another issue; Ops-b ACKs handoff. | Log job state, guardrails, monitor points; prevent two route editors. |
| **10:05** | Synthetics and reconciliation meet simulated runbook recovery criteria. | IC evaluates phase transition, updates, and controlled staff release. |

All figures are illustrative. Falling 5xx does not prove full checkout recovery; telemetry lags or end-to-end flows may still fail criteria.

### 11.3. "Before / After" Matrix at 09:28

| Dimension | 09:16 Assumption | 09:28 New Reality | Adjustment |
| --- | --- | --- | --- |
| Scope | APAC | EU signals present, magnitude unverified | Page EU owner, split metrics by region. |
| Data risk | Unclear | Timeouts may have committed | Block replay, prioritize reconciliation/idempotency. |
| Objective | Cut 5xx | Cut errors **and** prevent data side effects | New guardrails and verification checks. |
| Staffing | One DBA suffices | DBA lacks callback access, backup busy | Summon queue-oncall, consider splitting work. |
| Production edit | Can shift traffic | Target pool has tight capacity | Check headroom, get approval, execute incrementally. |
| Severity | Provisional SEV-2 | Possible multi-region impact and data risk | Authorized role assesses per policy; never guess by feel. |
| Comms | CS knows APAC | Potential impact in new region | Comms verifies and updates confirmed scope, holds schedule. |

This drives **real organizational reallocation**, not just adding a bullet to the SITREP. Without an EU owner or queue access, verification stays stuck even with plenty of Gateway engineers online.

### 11.4. Sample Coordination Channel Exchange

```text
09:21 [EARLY IMPACT ALERT] INC-20260416-0042
EU synthetics failed 4/10 runs 09:18–09:21; matching CS tickets arriving.
Actual EU scope unverified. Ask IC to review severity and page EU owner.

09:25 [RESOURCE GAP] INC-20260416-0042 | INV-DB-02
@db-a ACKed and reconciling; lacks callback log access.
@db-backup handling another incident, unavailable.
Need queue-oncall or read-authorized owner per process.
Guardrail: No replay. Report back 09:35.

09:28 [IC REASSESSMENT]
Keep objectives protecting data and reducing impact. Open INV-EU-01
awaiting @eu-oncall ACK; page queue-oncall to assist INV-DB-02.
Ops prepares partial traffic shift yet waits on approval.
Severity under policy review; Comms verifies impact before publishing.
Next update 09:38 or immediately if impact/risk shifts.

09:34 [ACK/RESULT INV-EU-01]
@eu-oncall accepted; EU synthetic failures concentrated on route A.
Segmented evidence; Ops needs to assess shift scope against capacity.

09:39 [MITIGATION RESULT]
Traffic shift applied within approved scope; 5xx improved.
One region's synthetics still failing; backlog remains to reconcile.
NOT concluding recovery; verifier @ops-verifier reports at 09:48.
```

Readers see **why staffing grew, who must ACK, and how findings reshaped plans**. If the IC upgrades severity, log a formal decision citing policy mapping and effective time; never treat "under review" as already upgraded.

### 11.5. Scaling Up Then Scaling Down Safely

At 09:28, the incident needed more expertise: EU, queue, DB, capacity, Comms. Once mitigation stabilizes, keeping every SME on a bridge adds no value. The IC:

1. Identifies `DONE` tasks with no remaining dependencies on those specialists.
2. Shifts Ops to `VERIFYING`/`MONITORING` with clear monitoring owners, check times, and re-page triggers.
3. Retains DB/queue until data verification finishes—**never deprioritizing data just because 5xx fell**.
4. Completes ACKed handoff to Ops-b, confirming no Ops-a pipelines/jobs remain running and no two people edit routing.
5. Announces updated cadence per risk/policy, honoring existing CS promises.
6. Once criteria pass, authorized role confirms recovered/resolved, Comms updates, and post-incident items move to owned tickets.

**Adding people on time and releasing them on time** are both staffing decisions—driven by open tasks and real risk rather than "more people means safer."

## 12. Special Cases

### 12.1. Dashboards Look "Green" While Users Still Report Errors

Never downgrade just because a dashboard hits baseline. Check sampling windows, journey synthetics, affected regions, backlogs, CS tickets, and data consistency. Reassessment may conclude you need to **move engineers from watching metrics to verifying user journeys**, rather than starting another broad root-cause hunt.

### 12.2. Alerts Spike Due to Broken Telemetry, Not Proven Service Outage

Do not rush to raise severity from unreliable alerts; equally, never assume the service is healthy. Check independent signals, inspect monitoring health, and assign a task to restore observability. If insufficient data exists to rule out major impact, follow cautious organizational escalation rules.

### 12.3. Security Risks or Sensitive Data Surface

An availability incident can expose or intersect a security event. The IC follows security/privacy playbooks, restricts evidence access, and engages proper authorities and notification workflows. Never drop tokens/PII/sensitive transaction logs into broad channels. Adding a Security/Privacy Lead **adds specialized expertise**, not an automatic conclusion that a breach occurred.

### 12.4. Scaling Staffing Too Fast Floods the Channel

A big page can pull dozens of people posting guesses and commands at once. IC assigns **stream leads**, per-person tasks/outputs, ACK rules, an action queue, and appropriate side channels. Preserve one command channel and canonical timeline; dismiss unneeded participants from the bridge.

### 12.5. Skilled Responders Lack Permissions

Never share accounts or credentials to "move faster." Page authorized owners, use formal emergency-access paths if available, and preserve audit trails. While waiting, skilled engineers can prepare options, risk assessments, rollback criteria, and verification queries without overstepping authority.

### 12.6. Vendor Degraded with Unreliable ETA

Assign a vendor liaison, yet do not turn the entire investigation crew into people waiting on vendor replies. Seek safe impact-reduction steps on your side; state clearly **external dependency, known facts, blockers, and next update time**. Never turn an unverified vendor ETA into a customer commitment.

### 12.7. Multiple Related Incidents Unclear Whether to Merge

Initially keep separate IDs and owners so history stays intact. Reassess connections using technical evidence and user impact. If policy calls for merging, designate the canonical record, aliases/links, severity, command channel, and open task owners; never erase timelines or assume shared root cause solely from overlapping timing.

## 13. Structured Data Model for a Reassessment

This YAML is an **illustrative operational record**, not lesson metadata, and does not mandate an identical schema across incident tools:

```yaml
incident_id: INC-20260416-0042
reassessment_id: R-03
as_of: "2026-04-16T09:28:00+07:00"
trigger:
  type: impact_expansion_and_resource_gap
  summary: "EU synthetics failing; missing callback read permissions"
current:
  severity: SEV-2
  state: INVESTIGATING
  severity_review_status: pending_authorized_decision
impact:
  confirmed:
    - "APAC checkout errors elevated"
    - "Sample timed-out requests committed on backend"
  estimated:
    - "Affected customer count not yet quantified"
  unconfirmed:
    - "EU impact scope"
    - "Duplicate-write risk upon retry"
  evidence:
    - source: "<gateway-dashboard>"
      window: "2026-04-16T09:23:00+07:00/2026-04-16T09:27:00+07:00"
    - source: "<synthetic-eu>"
      window: "2026-04-16T09:26:00+07:00/2026-04-16T09:28:00+07:00"
resources:
  command:
    owner: ic-oncall
    acknowledged: true
  operations:
    owner: ops-lead
    acknowledged: true
    risk: "Holding multiple production changes"
  transaction_integrity:
    owner: db-oncall
    acknowledged: true
    blocker: "Missing callback read access"
  eu_investigation:
    proposed_owner: eu-oncall
    acknowledged: false
  communications:
    owner: comms-oncall
    acknowledged: true
actions:
  - task: INV-DB-02
    decision: continue
    guardrail: "Do not replay before reconciliation and approval"
  - task: INV-EU-01
    decision: assign_and_request_ack
    report_by: "2026-04-16T09:36:00+07:00"
  - task: MIT-REPLAY-03
    decision: keep_blocked
  - task: MIT-TRAFFIC-04
    decision: require_capacity_and_approval
next_reassessment_at: "2026-04-16T09:38:00+07:00"
incident_record_url: "<incident-record>"
decision_log_url: "<timeline>"
```

Live tools need **authoritative status sources, version trails, permissions, and real timestamps**. If automation pulls metrics and suggests severity changes, an authorized human must confirm; bots must never auto-upgrade/downgrade severity or mark proposed owners as ACKed without confirmation.

### 13.1. Consistency Checks for a Reassessment

- Current severity matches the incident record; proposed vs. approved severity are distinct.
- Every metric includes **unit, source, measurement window, and scope**.
- New facts are labeled confirmed/estimated/hypothesis.
- Dependency maps and staffing reflect newly affected regions/services.
- Un-ACKed proposed owners are not marked "working."
- Every blocker has an owner, report-back time, and escalation path.
- Production actions carry approvals and guardrails; no conflicting concurrent executors.
- Committed SITREP/Comms deadlines are kept or formally rescheduled.
- "Improved" and "recovered" maintain separate evidence and states.
- Sensitive details stay in properly permissioned stores; timeline retains decisions and evidence links.

## 14. Measuring Reassessment Quality and Improving Runbooks

Never judge reallocation effectiveness by "how many people were paged." Useful metrics ask **whether changing evidence led to timely, fitting decisions and staffing**.

| Metric / Question | Improvement Value | Pitfall to Avoid |
| --- | --- | --- |
| Time from new impact signal to IC awareness | Quality of urgent reporting paths | Separate occurrence, detection, and reporting times. |
| Time from needing an SME to owner ACK | Effectiveness of rotations, backups, escalations | Fast ACK does not guarantee right permissions/skills. |
| P0 tasks with owner, guardrails, and `report_by` | Execution discipline and priority tracking | Complete fields do not automatically cut impact. |
| Tasks blocked by missing permissions or tools | Runbook/access readiness | Evaluate in security context; never promote bypassing permissions. |
| Evidenced severity transitions with timeline entries | Policy consistency | Never optimize for "fewer severity changes" when real impact changes. |
| Concurrent task load (WIP) per owner | Spots bottlenecks and context-switching risk | Never turn WIP into an isolated personal scorecard. |
| Handoffs with ACK and verified job state | Cuts accountability gaps | Inspect handoff substance, not just ACK clicks. |
| Duration specialists held after work ends | Staffing efficiency and rotation health | Never release too early before critical verification finishes. |
| Rate of new risks updating guardrails in time | Real-time learning from evidence | Avoid knee-jerk pivots from insufficient data. |

In **blameless postmortems**, look for systemic roots: why skilled responders were scarce, why rotations lacked backups, why permissions blocked work, why dashboards hid regional impact, or why boards held stale owners. Turn answers into **runbook, rotation, cross-training, observability, and drill improvements** with clear owners and checkpoints.

### 14.1. Common Anti-Patterns

| Anti-Pattern | Risk | Correction |
| --- | --- | --- |
| "Scored SEV-2 at open, so keep it to the end." | Fails to reflect growing impact or spread | Reassess on triggers, confirm per policy, log rationale. |
| "5xx fell, dismiss everyone." | Misses backlog, transaction integrity, or recurrence | Keep verification and monitoring owners per runbook criteria. |
| "Pull everyone into the war room." | Overloads IC, causes conflicting edits, interrupts work | Invite by skill/task, assign leads, require ACKs. |
| "Name is on the rotation, so capacity is covered." | Responder un-ACKed or stuck on another incident | Verify real availability, permissions, WIP, and ACK. |
| "No DBA around, just replay to clear backlog." | Risk of duplicate writes or data corruption | Keep guardrails, escalate to proper authority, pick safe alternatives. |
| "Downgrade severity because graphs went quiet." | Telemetry may be failing | Log observability gap, check independent sources. |
| "Swap owner on the board without a handoff." | Accountability gaps and colliding edits | ACKed handoff, verify job state, set effective time. |
| "Vendor says almost fixed, so give firm customer ETA." | Unfounded commitment | Note confidence level; commit to update times instead of ETAs. |
| "One SME can run IC, Ops, DB, and Comms all shift." | Bottleneck, lost oversight, fatigue | Split roles as load rises, call backups, protect coordination focus. |
| "Reassess every minute without new signals." | Churn, wasted time, thrashing priorities | Use triggers and fitting cadence; keep steady plans when safe. |

## 15. Ready-to-Use On-Shift Reassessment Checklist

**When changes appear:**

- [ ] Incident ID, `as_of`, and trigger clear; IC alerted immediately if impact/risk severe.
- [ ] Confirmed facts, estimates, hypotheses, and unknowns separated.
- [ ] Before/after scope, flows, users, and dependencies compared.
- [ ] Data cites source, window, unit, plus freshness/reliability caveats.
- [ ] Security, data, financial/business, and spread risks reviewed.
- [ ] Severity checked against policy; never marked changed until authorized role confirms.

**When auditing capacity:**

- [ ] IC/Ops/Investigation/Comms/Scribe have genuine ACKed owners, not mere tags.
- [ ] Know who dual-hats, WIP, P0 tasks, dependencies, and report-back deadlines.
- [ ] Required skills, permissions, approvers, tools, and system capacity confirmed.
- [ ] Checked competing incident demand, approaching shift ends, and vendor responsiveness.
- [ ] Blocked tasks have owners and runbook escalation paths.
- [ ] Staffing added only for concrete tasks/outputs, not headcount theater.

**After decisions:**

- [ ] Announced what changed and why: severity, objectives, priority, staffing, cadence, guardrails.
- [ ] Every new/reassigned task has an ACKed owner and `report_by`.
- [ ] Cancelled/paused items communicated so owners stop stale work.
- [ ] Conflicting production edits controlled; permissions/approvals remain valid.
- [ ] SITREP, action board, timeline, and Comms reflect the same version.
- [ ] Next reassessment checkpoint or event trigger set; reallocation outcomes verified.
- [ ] When stable, staff released cleanly while retaining monitoring owners and follow-up tasks.

## 16. Practice Exercises and Self-Assessment

### Exercise A — Change Impact, Staffing, or Objective?

Incident `INC-20260416-0081` is declared for EU Auth API. Initially synthetic logins partially fail; provisional severity follows drill policy. Twelve minutes later, CS reports issues from another region where metrics lag by 8 minutes.

**Prompt:** Write a `[REASSESSMENT]` (max 12 lines) with trigger, confirmed/unconfirmed facts, new impact to measure, objective, specialists to page, and next review checkpoint. Do not claim all users in the new region are impacted.

*Suggested answer:* Treat CS tickets as real signals requiring verification; telemetry lag lowers confidence in calling the new region "healthy." Assign an owner to check synthetics/client segmentation, inspect dependencies, and review severity per policy; preserve guardrails and commit to next SITREP. Incoming owner must ACK.

### Exercise B — Impact Drops Yet Capacity Cannot Drop Yet

Post-rollback, Payments 5xx returns to operational thresholds, yet callback backlog stays unreconciled and some client timeouts committed. IC proposes releasing all DBAs since "errors stopped."

**Prompt:** Propose a different evidence-backed decision and explain when DBAs may be released.

*Suggested answer:* Retain DB/reconciliation ownership until transaction integrity, retry/idempotency, and backlog pass runbook safety checks. Unneeded investigators can step back, provided open tasks keep ACKed owners and deadlines. Release DBAs once outputs are verified or handed off with ACK to an authorized successor.

### Exercise C — Three P0 Tasks, One Specialist

One SRE covers Ops Lead, must approve emergency changes, and analyzes routing—while a second Auth incident opens and every meeting pings this SRE.

**Prompt:** Propose a reallocation plan, WIP control, and escalation chain.

*Suggested answer:* Identify which decisions truly require that SRE's authority vs. what other SMEs can prep; split IC/Ops if policy and staffing permit, summon backups/alternate approvers, defer non-critical root-cause digging, keep one production change coordinator, and formally hand off transferred tasks. Prioritize across incidents by impact/risk, not loudest channel.

### Exercise D — Upgrading Severity With Incomplete Data

APAC checkout failures climb; EU synthetics just started failing on a small sample. Duplicate-write risk exists yet no duplicate has been proven. One person says "upgrade to SEV-1 right now," another says "lacks proof, stay SEV-3."

**Prompt:** Design a safe decision approach without inventing severity thresholds.

*Suggested answer:* Consult official policy first: business impact, data risk, spread potential, and verification criteria. Pull in the decision authority, record evidence/caveats, protect data during investigation, and apply cautious response priority per policy. Publish the approved severity, roles to mobilize, and next review time—never shifting levels on emotion or a lone graph.

### Exercise E — Owner's Shift Ends Mid-Production Change

Ops-a triggered a traffic shift. Terminal timed out so server execution state is unknown. Ops-a's shift ends soon; Ops-b is paged yet has not ACKed.

**Prompt:** Write a handoff procedure preventing two concurrent executors.

*Suggested answer:* Mark execution state unverified; inspect server-side job ID/audit/revision before retrying; keep guardrails and block conflicting changes. Page Ops-b, require verifying permissions/tools and ACK, record transfer time; until ACK arrives, IC maintains runbook interim coordination. Never treat terminal timeout as command failure.

### Exercise F — Staffing Adaptation Drill

Assign IC, Ops, Investigation, DB/Queue, Communications, Scribe, and resource coordinator. Facilitator injects four packets sequentially:

1. APAC checkout errors spike, scope unclear.
2. EU tickets arrive alongside suspected committed timeouts.
3. DB on-call lacks permissions, Ops carries two changes, and a second incident appears.
4. Post-mitigation, 5xx improves yet backlog remains; shift handoff arrives.

In each round, the team must:

- Update the **impact matrix**: confirmed/estimated/unknown, scope, and trend.
- Check severity against the facilitator's simulated policy; name the decision authority.
- Audit the **resource matrix**: ACKs, WIP, skills/permissions, blockers, remaining capacity.
- Make up to three key decisions: add staffing, reprioritize, keep guardrails, escalate, or release people.
- Publish one `[REASSESSMENT]`, update task board/SITREP, and set next review.
- Hand off at least one task with ACK, verifying job state before changing executors.

Observers evaluate whether a latecomer can tell: **How does current impact differ from start? What are the new risks? Was severity confirmed per policy? Who holds authority and real accountability? What bottleneck blocks recovery? When is the next review?**

### Self-Check Questions

1. Why doesn't falling 5xx suffice to lower severity or release staffing?
2. How do "impact – response demand – response capacity" interact?
3. Does appearing on an on-call schedule count as usable capacity? What must be verified?
4. When metrics and customer reports conflict, what should the IC do before pivoting plans?
5. Which triggers require immediate reassessment rather than waiting for the scheduled SITREP?
6. Why can adding people to a channel degrade response effectiveness?
7. When missing an approver or data permissions, should you bypass procedures to recover faster?
8. When two incidents compete for the same SME, which facts govern priority?
9. What distinguishes changing severity, moving to monitoring, and confirming resolved?
10. Why does changing owners require an ACK and job-state verification for production edits?
11. What evidence belongs in the timeline to explain reallocation decisions in a postmortem?
12. When should staffing scale up, and when should people return to regular duties?

**Expected outcome:** Learners can proactively spot when old assumptions break, reassess **user impact and real response capacity**, and adjust severity, objectives, staffing, permissions, sequencing, and communications with evidence-backed decisions—scaling response up as risk grows and scaling down safely as systems stabilize without compromising data integrity or traceability.

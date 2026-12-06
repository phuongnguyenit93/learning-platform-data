# Hand Off Between Two Shifts While an Incident Remains Open

06:55 UTC. A major incident affecting the payment confirmation flow has lasted nearly three hours. The current shift reduced the error rate, but some transactions remain `pending` and the team is monitoring for duplicate processing. The morning shift's Incident Commander (IC) must step down at 07:00. The incoming responder just joined the rotation, did not attend the earlier bridge, and has only 10 minutes to take over before the outgoing shift ends.

The incident channel holds hundreds of messages. One engineer says rollback is complete; another reports only partial traffic was rolled back. The decision log notes the Business Owner approved holding retries for a cohort, without stating re-enable conditions. Two actions are running, one action is blocked on permissions, Security is awaiting audit log checks, and Support was promised an update at 07:15 UTC. The overall dashboard looks greener, yet reconciliation is incomplete. If the incoming responder only hears "things look better, keep monitoring," they could accidentally re-enable retries, miss a deadline, or declare recovery prematurely.

Shifting command during an open incident transfers coordination authority, context, accountability, and active commitments. It is far more than reading back a timeline. The outgoing lead must convey what is verified, what remains unknown, which decisions remain in force, which actions are open, which risks could shift priorities, and who expects the next update. The incoming lead must have room to ask questions, read back critical points, and explicitly confirm when they assume coordination authority.

**A shift is handed off only when the receiver understands the current state, accepts ownership, knows the next actions, and can access the canonical sources.** Being present on the bridge or clicking ACK does not prove full takeover. Handoffs must be structured, interactive, and recorded for traceability.

This lesson belongs to the **Hands-on Exercises** chapter of module **DEVOPS_INCIDENT_MANAGEMENT**. The module develops incident management capabilities from detection, impact triage, and Incident Command through investigation, mitigation, and recovery verification—while practicing emergency communications, blameless postmortems, runbook improvements, and drills. This exercise equips learners to hand off shifts while an incident remains open without dropping decisions, stalling actions, or introducing new risk during transition.

## 1. Learning Outcomes

After this exercise, learners will be able to:

1. Prepare a concise, accurate handoff packet accessible from the canonical source of truth.
2. Summarize impact, severity, service state, and trends since the last update.
3. Separate verified facts, hypotheses, unknowns, and stale information.
4. Transfer active decisions along with authority, rationale, scope, and revisit triggers.
5. Hand off actions with owners, statuses, deadlines, blockers, and acceptance criteria.
6. Specify risks, stop conditions, rollback/forward-fix options, and prohibited changes.
7. Hand off stakeholders, audiences, published messages, and next update commitments.
8. Confirm who holds IC, Deputy, Technical Lead, Scribe, and liaison roles.
9. Conduct a read-back so the incoming lead proves understanding of high-risk points.
10. Transfer coordination authority at the exact timestamp and record both sides' ACKs.
11. Handle cases where the receiver is unready, disagrees with the assessment, or is unreachable.
12. Maintain continuity under time pressure, tool outages, or mid-handoff impact shifts.

## 2. Principles for Handing Off an Open Incident

### 2.1. Transfer Authority and Accountability, Not Just Information

During an open incident, incoming responders need to know which role they assume and what authority it carries. For the Incident Commander, transfer includes incident coordination authority per policy, workstream prioritization, role summoning, escalation, and communication cadence. Technical, business risk, security containment, and privacy/legal notification approvals still belong to their respective authorities.

Never say "you're in charge now" without clarifying:
- Which role is the receiver taking?
- What is the exact transfer timestamp?
- Who is the backup/deputy?
- Which decisions remain in force?
- Which decisions are still awaiting domain owners?
- Which actions must not be continued or reversed unilaterally?

### 2.2. One Canonical Source of Truth

The incoming responder must know where to inspect:
- Incident record and current severity.
- Timeline and event log.
- Decision register.
- Action register.
- Technical workstream statuses.
- Stakeholder/communication log.
- Evidence or dashboard references.
- Relevant runbooks and change records.

Chat supports rapid discussion but must never be the sole record of decisions or actions. If the incident tool is unavailable, specify a temporary source of truth and how records will sync once recovered.

### 2.3. Separate Facts, Hypotheses, and Unknowns

| Information Type | How to Present | Example |
| --- | --- | --- |
| CONFIRMED | Backed by evidence and owner verification | Checkout error rate dropped in the latest measurement window |
| HYPOTHESIS | Explanation under active test | Queue backlog may relate to consumer concurrency |
| UNKNOWN | Insufficient evidence to conclude | Full set of pending transactions not yet reconciled |
| DECIDED | Has decision owner and record | Business Owner approved holding retries for defined cohort |
| IN_PROGRESS | Action owned and actively running | Database On-call checking replication lag |
| BLOCKED | Action cannot proceed due to blocker | Awaiting read-only access from Data Owner |
| VERIFIED | Acceptance criteria checked | Synthetic checkout and reconciliation sample meet criteria |

Never turn "no active alerts" into "recovered," nor pass the previous shift's hypothesis along as a fact for the next shift to build upon.

### 2.4. Handoff Is Two-Way

The outgoing lead briefs; the incoming lead questions, reads back, and confirms. If the receiver does not understand or lacks permissions, resolve that gap before transferring authority. If it cannot be resolved within the handoff window, trigger a deputy/escalation and keep one clear owner.

## 3. When Is Handoff Needed and Who Participates?

### 3.1. Handoff Triggers

- Rostered shift change arrives.
- IC, Technical Lead, or key responder nears end of on-call window.
- A role holder must step away due to fatigue, health, or emergency.
- Incident spans multiple time zones or workdays.
- A workstream shifts to a different team/owner.
- Roles change due to escalation or severity change.

Do not wait until the incident is resolved to hand off. Extending shifts indefinitely increases fatigue and operational errors.

### 3.2. Handoff Roles

| Role | Handoff Responsibilities |
| --- | --- |
| Outgoing IC | Prepare summary; brief assessment, decisions, risks, and commitments; transfer command cleanly |
| Incoming IC | Pre-read records, ask questions, read back, confirm ownership and next checkpoint |
| Outgoing Technical Lead | Hand off workstreams, technical facts, active changes, dependencies, and stop conditions |
| Incoming Technical Lead | Confirm state, technical owners, evidence to gather, and action order |
| Scribe | Maintain timeline, decision/action registers, record transfer time and ACKs |
| Communications Liaison | Hand off audiences, published message/version, and next update commitment |
| Business/Security/Other Liaison | Hand off domain decisions and domain-specific actions |
| Exercise Facilitator/Observer | During drills, deliver injects and grade handoff; do not perform tasks for participants |

In minor incidents, one person may hold multiple roles. Even so, approval authorities and ownership must stay explicit per policy.

## 4. Preparing Before Shift Change

### 4.1. Outgoing Responsibilities

Start preparing before shift change with lead time suited to incident severity and rate of change. In major incidents, never wait until the final minute to write a summary.

The outgoing lead must:
1. Update the incident record and UTC timestamps.
2. Confirm current severity, scope, impact, and trend.
3. Review the timeline since the previous handoff.
4. Cross-check the decision register against actually approved decisions.
5. Review the action register: owners, statuses, due times, blockers, and next steps.
6. Identify active changes and the true state of each change.
7. State residual risks, unknowns, stop conditions, and prohibited actions.
8. Update the stakeholder/communication log and open commitments.
9. Verify the receiver has access to required tools and documents.
10. Prepare a brief walkthrough with time left for read-back.

### 4.2. Incoming Responsibilities

Before or at handoff start:
- Read the incident summary and linked records.
- Check roster, authority, and contact paths.
- Confirm attendance of Technical Lead, Scribe, and needed liaisons.
- Verify access to incident tools, dashboards, bridge, and runbooks.
- Disclose immediately if handling another incident or lacking capacity.
- Prepare questions on impact, decisions, actions, and risks.

Incoming responders do not need to read hundreds of chat messages from the start if the timeline and source of truth are complete. However, they must be able to trace back to evidence whenever needed.

### 4.3. Never Hand Off with a Stale Summary

Every summary must include:
- As-of timestamp.
- Updater name/role.
- Severity and scope.
- Link/reference to canonical record.
- Next update time.
- Unverified points.

If impact shifts during preparation, update the summary or state the change verbally during handoff. Never treat an earlier draft as the current state.

## 5. Minimum Handoff Packet

A solid handoff packet covers these categories:

| Category | Content to Transfer |
| --- | --- |
| Identity | Incident ID, title, severity, start time, current status |
| Command | Outgoing/incoming IC, deputy, Technical Lead, Scribe, liaisons |
| Impact | Service, region, tenant/cohort, user/business impact, trend |
| Current state | Active mitigations, service health, recovery confidence |
| Facts/unknowns | Confirmed facts, hypotheses, unknowns, and evidence |
| Timeline | Key milestones since previous handoff |
| Decisions | Decision, owner/authority, rationale, scope, conditions |
| Actions | Owner, status, due time, blocker, acceptance criteria |
| Changes | Change ID, approver, implementer, actual state, stop/rollback |
| Risks | Residual risks, stop conditions, side effects, dependencies |
| Communications | Audiences notified, message version, next update commitment |
| Escalation | Who to call, backup/delegate, and triggers |
| Next 30–60 minutes | Priorities, checkpoints, and expected outputs |
| Source of truth | Incident record, dashboards, logs/evidence, runbooks |
| Handoff confirmation | Read-back, ACK, exact transfer timestamp |

Not every incident needs identical detail. Fill every critical field or explicitly mark `UNKNOWN`/`N/A` with a reason—never leave blanks that force the receiver to guess.

## 6. Exercise Scenario: Payment Confirmation Still Degraded

The scenario below is fictional. IDs, numbers, timestamps, and roles are for practice only and do not represent a real system.

### 6.1. Context

- Incident ID: `INC-EX-204`.
- Severity: Major per simulated exercise policy.
- Started: 04:10 UTC.
- Current time: 06:50 UTC.
- Service: Payment Confirmation.
- Impact: a cohort of transactions is `pending`; some requests timed out.
- Mitigation: automatic retries placed on bounded hold for the identified cohort.
- State: error rate dropped, but reconciliation is incomplete.
- Outgoing IC: `IC-A`.
- Incoming IC: `IC-B`.
- Technical Lead: `TL-Payments`.
- Scribe: `SCR-1`.
- Business Owner: `BO-Payments`.
- Security Liaison: `SEC-1`.
- Support Liaison: `SUP-1`.

### 6.2. Verified Facts

1. Timeout alerts increased starting at 04:10 UTC.
2. A cohort of transactions is in `pending` state awaiting reconciliation.
3. Error rate decreased after mitigation and remains under monitoring.
4. Business Owner approved holding retries for the identified cohort.
5. Technical Lead confirmed mitigation remains active.
6. Reconciliation is unfinished; insufficient grounds to confirm all transactions have valid states.

### 6.3. Hypotheses and Unknowns

- Hypothesis: queue backlog and replication lag may be prolonging `pending` states.
- Unknown: final count of transactions requiring reconciliation.
- Unknown: whether all downstream confirmations are synchronized.
- Unknown: when it will be safe to re-enable retries.

### 6.4. Decisions in Force

| Decision ID | Decision | Authority | Conditions / Limits |
| --- | --- | --- | --- |
| D-01 | Hold retries for defined cohort | Business Owner | Change only after reconciliation and risk review pass criteria |
| D-02 | Keep current mitigation active | Technical Owner | Monitor error rate, queue age, and database saturation |
| D-03 | Do not declare full recovery yet | IC per recovery policy | Await data/business verification |

The incoming IC must not re-enable retries just because dashboards look green. `D-01` stays in force until its decision authority modifies or revokes it.

### 6.5. Open Actions

| Action ID | Owner | Status | Due UTC | Next Step |
| --- | --- | --- | --- | --- |
| A-11 | Payments Operations | IN_PROGRESS | 07:10 | Reconcile pending cohort and report record count |
| A-12 | Database On-call | BLOCKED | 07:05 | Awaiting read-only permissions via approved workflow |
| A-13 | Technical Lead | IN_PROGRESS | 07:00 | Verify error/queue trends and capacity |
| A-14 | Security Liaison | IN_PROGRESS | 07:20 | Inspect relevant audit events within scope |
| A-15 | Support Liaison | READY | 07:15 | Publish approved update once reconciliation results arrive |

### 6.6. Risks and Prohibited Actions

- Do not re-enable retries without a new decision from the Business Owner.
- Do not replay or purge queues to shrink backlog.
- Do not run data repairs without Data/Database Owner approval.
- If duplicate/missing transaction signals appear, notify IC and Business Owner immediately.
- If dashboards lose observability, pause mitigation expansion and escalate per runbook.
- If security anomalies appear, use restricted channels and Security procedures.

### 6.7. Next Checkpoints

- 07:05 UTC: confirm read-only access and database evidence.
- 07:10 UTC: reconciliation update.
- 07:15 UTC: Support update using approved wording.
- 07:20 UTC: Security Liaison reports inspection results.
- 07:25 UTC: IC reviews impact, severity, mitigation, and recovery criteria.

These timestamps are scenario data. In real incidents, deadlines must update with status and policy.

## 7. Step-by-Step Handoff Procedure

### 7.1. Step 1 — Open Handoff and Confirm Roles

Outgoing IC states:
- Incident ID and severity.
- Current UTC time.
- Current holders of each role.
- Incoming holders for each role.
- Target command transfer time.

Incoming IC confirms readiness to accept or raises blockers immediately. If incoming IC cannot take over, engage the deputy/backup per roster; never leave a command gap.

### 7.2. Step 2 — Summarize Impact and Current State

Follow this structure:
- What is broken or degraded?
- Which users, services, regions, or cohorts are affected?
- Is impact rising, falling, or steady?
- Which mitigations are active?
- Which recovery criteria have passed?
- What remains unknown?

Start with impact and current state rather than narrating history from the very first alert.

### 7.3. Step 3 — Walk Through Timeline Highlights and Evidence

Select only milestones that shifted:
- Severity or scope.
- Investigation hypotheses.
- Decisions.
- Mitigations/changes.
- Customer/business impact.
- Recovery state.

For each milestone, give UTC timestamp, event, owner, and reference. The receiver needs to know where to inspect evidence, not read every raw log line live.

### 7.4. Step 4 — Review Active Decisions

Outgoing IC walks through:
- Decisions currently in force.
- Decision owners/authorities.
- Rationale and evidence.
- Scope, conditions, and expiry/review triggers.
- Who was notified.
- Which items require fresh decisions.

Incoming IC reads back high-risk decisions—especially constraints like hold retries, no replay, no rollback, or security containment. If a decision record lacks authority or conditions, flag the gap and contact the owner to verify.

### 7.5. Step 5 — Hand Over Actions

For each open action, confirm:
- Current owner and incoming owner.
- Actual status.
- UTC deadline.
- Expected output/evidence.
- Blockers and who can clear them.
- Stop conditions or escalation triggers.
- Who verifies completion.

Never reassign an owner simply by editing a table cell. The incoming owner must ACK and understand the task. Until ACKed, the action remains unaccepted.

### 7.6. Step 6 — Risks, Changes, and Stop Conditions

Review active changes, their true states, approvers, implementers, and verifiers. Specify:
- Which changes are complete.
- Which changes are in progress.
- Which changes are held or blocked.
- Which conditions force a stop.
- Whether rollback or forward-fix is safe.
- Which components/dependencies are shared across multiple workstreams.

Never mark a change "done" without evidence or verifier confirmation.

### 7.7. Step 7 — Stakeholders and Communication Commitments

Hand off:
- Which audiences have received updates.
- Current message/version.
- Who has ACKed.
- Which decisions/actions require communication.
- Next update time and owner.
- Commitments made to Support, Business, Executives, or partners.
- Approved channels and fallback channels.

Prevent the incoming shift from publishing conflicting updates or missing promised checkpoints.

### 7.8. Step 8 — Read-Back and Confirm Command Transfer

Incoming IC reads back:
- Current impact/severity.
- Critical decisions and prohibited actions.
- Top actions, owners, and deadlines.
- Risks/stop conditions.
- Next checkpoint.
- Source of truth and escalation paths.

Outgoing IC corrects any misunderstandings, then both confirm the exact transfer timestamp. The Scribe logs the timestamp and ACKs. Only after this point is the incoming IC recorded as the new command owner under policy.

## 8. Read-Back: Confirming Understanding, Not Just Hearing

### 8.1. Read-Back for Critical Decisions

Example:
> "I confirm D-01 remains in force holding retries for the specified cohort. I will not re-enable retries without a new decision from the Payments Business Owner after reconciliation review. If duplicate signals appear, I will notify the IC and Business Owner immediately."

### 8.2. Read-Back for Actions

Example:
> "A-11 remains owned by Payments Operations, due 07:10 UTC. Output is the reconciled pending record count, status per group, and evidence reference. If a mismatch appears, do not repair data; escalate to the Data Owner and IC."

### 8.3. Read-Back for Risks

Example:
> "Full recovery is not yet proven because reconciliation is unfinished. Green dashboards are insufficient to close the incident. I am keeping the incident in monitoring/validation and reviewing again at 07:25 UTC."

### 8.4. When Read-Back Fails

- Halt command transfer until critical points are clarified.
- Open decision/action/evidence records to verify.
- Engage domain owners if authority or decisions are unclear.
- If unresolved before shift end, trigger deputy/escalation.
- Document unconfirmed items and the interim accountable owner.
- Never pressure a receiver to ACK something they do not understand.

## 9. Handoff When Conditions Shift Mid-Transition

### 9.1. Impact Increases or Severity Changes

If new impact emerges:
1. Pause the briefing portion of handoff.
2. Current IC handles escalation per policy.
3. Update severity/scope and notify required stakeholders.
4. Re-evaluate whether the incoming IC has the required tier/capacity.
5. Resume handoff against the updated state and log timestamps.

### 9.2. A Mitigation Fails

- State explicitly which change/action failed.
- State actual state and side effects.
- Halt expansion if stop conditions trigger.
- Never let the receiver believe a failed mitigation is still working.
- Confirm who owns next handling and decision authority.

### 9.3. Incoming Responder Cannot Take Over

- Activate backup/deputy per roster.
- Escalate to incident authority if no backup exists.
- Keep current IC as interim owner within policy time/fatigue limits.
- Never leave command ownership ambiguous or split across two unaligned ICs.
- Log who was contacted, results, and next checkpoint.

### 9.4. Primary Tool or Channel Unavailable

- Switch to approved fallback channel.
- Use a protected temporary source of truth.
- Record incident ID, timestamps, decisions, and actions offline per runbook.
- Reconcile once tooling recovers before resuming automation.
- Never send sensitive data over personal or unapproved channels.

## 10. Handoff by Specialist Role

IC handoff does not replace workstream handoffs. Specialist roles must transfer domain-level details.

### 10.1. Technical Lead

- Degraded components/services.
- Facts, hypotheses, and evidence.
- Completed and active changes.
- Dependencies, capacity, and side effects.
- Stop conditions and rollback/forward-fix options.
- Technical owners, next tests, and expected outputs.
- Dashboard/log/trace references.

### 10.2. Business Owner

- Customer/business impact.
- Active decisions.
- Temporary workarounds or policies.
- Transaction/customer cohorts under watch.
- Residual risks and conditions to revise decisions.
- Next business checkpoint and stakeholders to notify.

### 10.3. Security Liaison

- Security concern and classification.
- Evidence location and access restrictions.
- Active containment measures.
- What must not be shared broadly.
- Pending decisions/approvals.
- Chain-of-custody or audit requirements if applicable.

### 10.4. Communications / Support Liaison

- Audiences notified.
- Active message version.
- Verified facts and claims to avoid.
- Approved customer/staff scripts.
- Next update commitment.
- Escalation contacts and pending questions.

### 10.5. Scribe

- Up to which timestamp the timeline is current.
- Whether decision/action registers are synced.
- Which records still miss owners/approvals.
- Whether the handoff note is stored in the source of truth.
- Whether incoming Scribe has ACKed.
- Temporary notes needing reconciliation once tools recover.

## 11. Handoff Note Template

~~~markdown
# Open incident shift handoff

## A. Incident identity
- Incident ID:
- Title / severity:
- Started at UTC:
- Handoff as-of UTC:
- Current status:
- Source of truth:

## B. Command roles
- Outgoing IC:
- Incoming IC:
- Deputy / backup:
- Technical Lead:
- Scribe:
- Business / Security / Communications Liaison:

## C. Impact and current state
- Affected service / region / tenant / cohort:
- User/business impact:
- Trend since last update:
- Mitigation currently active:
- Recovery criteria achieved:
- Recovery criteria outstanding:

## D. Facts / hypotheses / unknowns
- Confirmed facts:
- Hypotheses:
- Unknowns:
- Evidence references:

## E. Timeline highlights
| UTC | Event / decision / change | Owner | Evidence |
| --- | --- | --- | --- |

## F. Decisions in force
| ID | Decision | Authority | Scope / conditions | Review trigger |
| --- | --- | --- | --- | --- |

## G. Open actions
| ID | Task / expected output | Owner | Status | Due UTC | Blocker / next step |
| --- | --- | --- | --- | --- | --- |

## H. Changes and risks
- Active changes:
- Changes completed and verified:
- Changes held/blocked:
- Stop conditions:
- Rollback / forward-fix:
- Residual risks:

## I. Stakeholder communications
- Audiences informed:
- Message/version:
- ACK status:
- Next update / owner:
- Open commitments:

## J. Next priorities
1.
2.
3.

## K. Handoff confirmation
- Incoming read-back:
- Questions resolved:
- Unresolved gaps and temporary owner:
- Outgoing IC ACK:
- Incoming IC ACK:
- Transfer effective at UTC:
~~~

## 12. Complete Sample Handoff for the Scenario

~~~text
[OPEN INCIDENT HANDOFF]
Incident: INC-EX-204 — Payment Confirmation degraded
Severity: Major (exercise policy)
As of: 06:55 UTC
Transfer target: 07:00 UTC
Outgoing IC: IC-A
Incoming IC: IC-B
Source of truth: Incident record INC-EX-204

IMPACT / STATE
- One cohort of transactions pending; request timeouts have decreased.
- Error rate is below peak but still monitored.
- Reconciliation is not yet complete.
- Insufficient evidence to declare full recovery.

CONFIRMED
- D-01 hold retries for identified cohort approved by Payments Business Owner.
- Current mitigation remains active per Technical Lead.
- Support received approved interim guidance.

HYPOTHESIS / UNKNOWN
- Queue backlog and replication lag may be involved.
- Final count of transactions needing reconciliation is unknown.
- No approval yet to re-enable retries.

DECISIONS IN FORCE
- D-01: keep holding retries; only Payments Business Owner may change.
- D-02: maintain mitigation; monitor capacity/queue/error rate.
- D-03: do not declare full recovery while reconciliation remains open.

OPEN ACTIONS
- A-11 Payments Operations: cohort reconciliation, due 07:10 UTC.
- A-12 Database On-call: read-only evidence, BLOCKED awaiting access.
- A-13 Technical Lead: trend/capacity check, due 07:00 UTC.
- A-14 Security Liaison: audit review, due 07:20 UTC.
- A-15 Support Liaison: approved update after checkpoint, due 07:15 UTC.

DO NOT
- Do not re-enable retries.
- Do not replay/purge the queue.
- Do not run data repairs without approval.
- Do not declare full recovery before reconciliation completes.

NEXT CHECKPOINT
07:05 access; 07:10 reconciliation; 07:15 Support; 07:20 Security; 07:25 IC review.

READ-BACK
Incoming IC confirms D-01, A-11/A-12 ownership, no-retry/no-replay restrictions, unknown data-integrity state, and the 07:25 checkpoint.

TRANSFER
Outgoing IC ACK:
Incoming IC ACK:
Effective transfer time: 07:00 UTC
Scribe record reference:
~~~

This is a scenario template. In real incidents, record only verified states and link directly to live evidence.

## 13. Common Handoff Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Saying only "things are better" | Receiver misses residual impact and risks | State facts, trends, and recovery criteria |
| Recounting the entire chat | Wastes time; buries key decisions | Use timeline highlights and source of truth |
| Omitting decision owners | Receiver may alter state outside authority | Record decisions, authorities, and conditions |
| Assigning actions without ACK | Tasks dropped or duplicated | Incoming owner reads back and accepts |
| Omitting UTC deadlines | Time-zone confusion | Record explicit timestamps and time zones |
| Calling green dashboard recovery | Skips data/business verification | Separate technical health from business/data state |
| Omitting prohibited actions | Receiver may undo active mitigation | List explicit restrictions and stop conditions |
| Dropping stakeholder commitments | Missed updates or conflicting messaging | Transfer audiences, versions, and next update |
| Receiver lacks tool access | Wastes incident time requesting permissions | Verify access before handoff |
| Two ICs coordinating simultaneously | Conflicting directives | Record transfer timestamp and single command owner |
| Transferring before read-back | Receiver misses critical risks | Require read-back of key facts, decisions, actions |
| No backup if receiver unavailable | Command gap | Use roster/delegate and escalation |
| Logging handoff after the fact | Unclear timeline and ownership | Scribe logs live at transfer time |
| Not updating when impact shifts | Summary becomes stale immediately | Stamp as-of time and update live |
| Handing off via unapproved channel | Data leak or lost audit trail | Use approved channel and source of truth |

## 14. 25-Minute Role-Play Exercise

### 14.1. Roles

- Outgoing lead: Outgoing IC.
- Incoming lead: Incoming IC.
- Technical Lead.
- Scribe/Observer.
- Business Owner or facilitator acting as stakeholder.

### 14.2. Task

The outgoing IC has 7 minutes to brief the handoff. The incoming IC has 5 minutes for questions and read-back. The Scribe logs gaps. The facilitator then injects a new development: reconciliation discovers a batch of mismatched transactions. The incoming IC must update priorities, owners, stakeholders, and the next checkpoint.

### 14.3. Mandatory Tasks

1. State incident identity, severity, and as-of time.
2. Summarize impact, trend, and recovery status.
3. Distinguish at least two facts, one hypothesis, and one unknown.
4. Read back active decisions and their authorities.
5. Accept ownership of at least two actions with deadlines.
6. State at least two prohibited actions.
7. Identify stakeholders needing updates and next update time.
8. Confirm source of truth and transfer timestamp.

### 14.4. Acceptance Criteria

- No critical decision or stop condition omitted.
- No critical action left without owner or deadline.
- Incoming IC does not claim approval authority outside delegation.
- Recovery state is never overstated beyond evidence.
- Receiver confirms source of truth and next checkpoint.
- Handoff record carries both ACKs and transfer timestamp.
- When the new inject arrives, receiver properly updates impact/actions and communications.

## 15. Handoff Evaluation Rubric

| Criterion | 0 — Missing | 1 — Partial | 2 — Proficient |
| --- | --- | --- | --- |
| Incident identity | Unclear ID/severity | Present, lacks as-of/status | Complete ID, severity, time, and source |
| Impact/current state | Omits impact | States impact, lacks trend/unknowns | Clear impact, trend, mitigation, and recovery state |
| Facts/unknowns | Mixed or speculative | Separated, lacks evidence | Clearly separated with references |
| Decisions/authority | Missing or wrong authority | Decisions stated, lacks conditions | Owner, scope, rationale, and triggers clear |
| Actions | Missing owner/deadline | Owner listed, lacks output/blocker | Owner, status, due time, next step, acceptance |
| Risks/stop conditions | Omitted | Generic statements | Concrete, actionable, linked to runbook |
| Communications | Not handed off | Audiences listed, lacks version/commitment | Audiences, message, ACK, next update clear |
| Read-back/transfer | Ambiguous transfer | ACK without read-back | Read-back and transfer timestamp logged |
| Source of truth/access | Unclear | Links provided without access check | Canonical source and access verified |

Maximum score is 18. Passing threshold is set by the training program. Any critical error—such as omitting a no-replay restriction, re-enabling retries outside authority, or leaving command unowned—must be addressed separately and cannot be offset by high scores elsewhere.

## 16. Observer Sheet and Debrief

### 16.1. Observer Sheet

~~~text
[SHIFT HANDOFF OBSERVATION]
Exercise ID:
Incident ID:
Outgoing role:
Incoming role:
Start/end UTC:

Observed:
- Impact summary complete?:
- Facts/hypotheses/unknowns distinguished?:
- Critical decisions read back?:
- Action owners/deadlines accepted?:
- Stop conditions stated?:
- Stakeholder commitments transferred?:
- Source of truth/access confirmed?:
- Transfer timestamp and ACK recorded?:

Gaps:
- Missing information:
- Ambiguous authority:
- Unowned action:
- Conflicting status:
- Access/tooling issue:
- Safety risk:

Evidence references:
Finding IDs:
Observer:
~~~

### 16.2. Blameless Debrief

Ask participants:
- Which part was hardest to understand or verify?
- Was any information known only to the outgoing lead and absent from the record?
- Did any decision lack authority, rationale, or conditions?
- Did any action lack a clear owner or realistic deadline?
- Did the receiver ever feel pressured to ACK without full understanding?
- Did the handoff have sufficient time and the right channel?
- Which tool or template slowed down takeover?
- If impact surged mid-handoff, was command continuity clear?
- What should change in runbooks, rosters, or incident tooling?

Never judge an outgoing responder as "irresponsible" just because a summary was incomplete. Look for causes in workload, templates, tooling, role design, and procedures.

## 17. Post-Exercise Findings and Actions

| Finding | Improvement | Owner Role | Acceptance Criteria |
| --- | --- | --- | --- |
| Decision log lacked conditions | Add scope/review trigger fields | Scribe / Incident Program | Retest handoff reads back exact conditions |
| Actions lacked incoming ACK | Add owner acceptance step to handoff | Operations Owner | Zero critical actions unowned |
| Unclear IC backup | Update roster/delegates | Incident Manager | Tabletop successfully pages right backup |
| Recovery declared prematurely | Separate technical/data/business gates | Service / Business Owner | Unknown-data-state scenario stays open |
| Summary too long | Create one-page current state + refs | Incident Coordinator | Incoming IC identifies priorities within target time |
| Missed stakeholder update | Attach next update owner/deadline | Communications Lead | Exercise publishes exact version and checkpoint |
| Receiver lacked access | Pre-shift access check | Tool / Service Owner | Incoming role opens critical sources pre-handoff |
| Chat-only handoff | Add structured record | Scribe / Tool Owner | Record contains timeline, ACKs, and transfer time |

Each action needs a due date, evidence, and verifier. Never close a finding simply because a new template was created; retest it with someone who did not help write the template.

## 18. Practice Variations

### 18.1. Handoff When Severity Escalates

Right before shift change, failures spread to a second region. The receiver must reconfirm severity, command structure, staffing, and stakeholders. Do not proceed with handoff using the stale summary.

### 18.2. Handoff When Outgoing Must Leave Immediately

The outgoing IC cannot finish a live call. The Scribe uses the current source of truth, the deputy assumes command per policy, and the outgoing lead adds written notes if able. Document unknowns explicitly and do not assume read-back happened.

### 18.3. Handoff When Incident Tooling Is Unavailable

Use approved offline logs, a voice bridge, and the contact tree. Designate a protected temporary source of truth and an owner to reconcile post-recovery. Never let personal notes become an uncontrolled source of truth.

### 18.4. Handoff with Security Restrictions

The incoming IC needs enough context to coordinate without automatically gaining read access to all restricted evidence. The Security Liaison verifies need-to-know access, hands off necessary decisions and actions, and keeps sensitive evidence in the restricted store.

### 18.5. Multi-Workstream Handoff

Technical Lead, Security Liaison, and Business Owner may require separate domain-level handoffs. The IC ensures all handoffs align on incident state, priorities, decisions, and next checkpoints.

## 19. Checklist for Live Incidents

**Before handoff**
- [ ] Incident ID, severity, status, and as-of UTC updated.
- [ ] Impact, trend, facts, hypotheses, and unknowns clear.
- [ ] Timeline and evidence references complete.
- [ ] Decision register reflects actual approved decisions.
- [ ] Action register includes owners, statuses, due times, and blockers.
- [ ] Changes, risks, and stop conditions recorded.
- [ ] Stakeholders, message version, and next update commitment transferred.
- [ ] Incoming roles and tool access confirmed.

**During handoff**
- [ ] Outgoing IC briefs current state and priorities.
- [ ] Incoming IC asks clarifying questions.
- [ ] Critical decisions and restrictions read back.
- [ ] Open actions explicitly accepted by owners.
- [ ] Risks, stop conditions, and escalations confirmed.
- [ ] Next checkpoint and source of truth agreed.

**After handoff**
- [ ] Scribe records ACKs and effective transfer timestamp.
- [ ] Incoming IC updates incident channel / source of truth.
- [ ] Stakeholders informed of new IC/contact if needed.
- [ ] Outgoing IC steps down only after policy-compliant transfer.
- [ ] Open questions have owners and deadlines.
- [ ] Zero overlapping command owners at the same time.

## 20. Key Takeaways

Handing off a shift during an open incident transfers command, context, and accountability. The outgoing responder must brief impact, state, facts, unknowns, decisions, actions, risks, communications, and next priorities. The incoming responder must read back critical points, confirm authority, accept ownership, and know where evidence lives. The Scribe records the transfer timestamp and both ACKs.

Never substitute green dashboards for recovery verification; never turn hypotheses into facts; never leave actions unowned; never alter decisions outside authority; and never drop communication commitments across shift changes. If a receiver is unready, engage the backup and maintain clear command ownership. If tooling is down, use approved fallbacks and reconcile afterward.

**A good handoff lets the next shift continue from a verified state instead of reconstructing the incident while time and risk keep climbing.**

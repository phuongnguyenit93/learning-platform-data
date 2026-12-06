# Incident Command, Scribing, and Communication Drill

An incident can be handled well technically yet still descend into chaos if nobody holds coordination authority, decisions go unrecorded, or stakeholders receive conflicting updates. Conversely, a team may hold continuous calls and send frequent messages without knowing who is accountable, what impact is verified, or what comes next. Drills help response teams practice coordinating under incomplete information, time pressure, and parallel workstreams.

This lesson belongs to the **Drills and Training** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It guides designing, facilitating, and evaluating exercises focused on three interconnected capabilities: Incident Command, traceable scribing, and audience-appropriate communication. Topics include objectives/capabilities, tabletop and functional exercises, Incident Command roles, controller/observer roles, scenario injects, timeline/decision/action logs, update cadence, evaluation, hotwashes, after-action reports, and tracking corrective actions.

> **Principle:** Exercises must provide a safe environment to practice decisions and coordination. Participants must know it is an exercise, the boundary with production, how to stop the session, and where to log real incidents if one occurs. Evaluation relies on observed behaviors and evidence, never turning the exercise into a fault-finding contest.

Roles, timeframes, severities, and scenarios in this lesson are training examples. Organizations must adapt them to current incident policies, service ownership, escalation paths, and communication requirements. An exercise does not prove production systems are safe; it provides evidence of capability and observed gaps within the drill's scope.

## 1. Exercise Objectives

A good exercise must have specific, observable objectives tied to real response capabilities. Example objectives:

- Establish Incident Command and identify coordination authority within the target timeframe;
- Separate Incident Commander, technical lead, scribe, and communications lead roles;
- Set an update cadence and maintain a unified situation picture;
- Record timeline, decision log, and action log with enough detail for handover;
- Distinguish facts, estimates, hypotheses, and unknowns;
- Tailor audience and detail level for responders, leadership, and support;
- Escalate properly when severity, data risk, or blast radius changes;
- Execute shift handovers without losing owners or decisions;
- Recognize when to pause/stop and maintain exercise safety boundaries.

Avoid vague goals like "improve teamwork." Convert them into observable behaviors: "the scribe records decisions within two minutes of IC confirmation, including owner, rationale, and timestamp."

## 2. Selecting the Right Exercise Format

| Exercise Type | How It Works | Primary Capabilities | Preparation Level |
|---|---|---|---|
| **Tabletop** | Team discusses responses to scenario and injects | Roles, decisions, escalation, communication | Low to moderate |
| **Walkthrough** | Step through runbooks and decision gates sequentially | Finding and understanding instructions | Moderate |
| **Functional exercise** | Use test tools/environments to execute workflows | Bridge, paging, incident tooling, logs | Moderate to high |
| **Simulation** | Simulate multiple technical and business streams with controllers | Cross-team coordination, decision-making | High |
| **Full-scale exercise** | Multiple teams, systems, and processes coordinate at scale | End-to-end response | Very high |

Start with tabletops to align roles and scenarios. Move to functional/full-scale exercises only with clear objectives, sandboxes, a safety controller, access permissions, and a stop plan.

## 3. Scope and Safety Boundaries

Before exercising, determine:

- Whether the exercise uses fake data, anonymized data, or a sandbox;
- Whether real pages, emails, SMS, or notices will be sent;
- Which production actions are strictly prohibited;
- Which accounts, channels, bridges, and dashboards are exercise-only;
- How simulated content is labeled;
- How to stop the session and handle a real incident if one emerges;
- Who serves as Exercise Controller and Safety Controller;
- How artifacts will be stored, shared, and deleted afterward.

All simulated injects, status updates, and decisions should carry a clear label, such as `EXERCISE ONLY — SIMULATED DATA`. Never send fake updates to customer channels or public status pages. Never mutate production simply to make the drill feel "more real."

### 3.1. Stop Phrase

Agree on an unmistakable stop phrase, such as `STOP EXERCISE — REAL INCIDENT`. Whenever anyone uses the stop phrase:

1. The Controller halts injects and all simulated actions;
2. The spotter briefly states the reason and real signal;
3. The Safety Controller determines whether to activate the real incident process;
4. Exercise activities freeze and the timestamp is logged;
5. Do not resume until authorized personnel confirm safety.

## 4. Designing Objectives and Success Criteria

Each objective should have four elements:

1. **Capability:** the capability being verified;
2. **Observable behavior:** the behavior participants must exhibit;
3. **Evidence:** artifact or observation used for scoring;
4. **Success criteria:** pre-defined pass threshold.

Examples:

| Capability | Observable Behavior | Evidence | Illustrative Criteria |
|---|---|---|---|
| Incident command | IC is assigned, states roles and objectives | Command declaration | Within 5 minutes |
| Scribing | Timeline and decisions are updated | Incident log | Decisions include owner/reason/time |
| Communication | Updates sent to right audience | Status draft | Includes impact, known/unknown, next update |
| Escalation | Escalates when data risk rises | Escalation record | Right role, within policy time |
| Handoff | Receiver reads back risks/actions | Handoff note | Zero unowned actions remain |

Numbers are illustrative. Base criteria on response policy and baselines rather than arbitrary targets picked to feel achievable.

## 5. Exercise Roles

Separate participant roles from exercise management roles.

| Role | Responsibility |
|---|---|
| **Incident Commander (IC)** | Coordinates response, sets objectives, assigns work, decides escalation |
| **Operations/Technical Lead** | Investigates, proposes, and deploys mitigations within scope |
| **Planning/Service Lead** | Synthesizes status, dependencies, plans, and checkpoints |
| **Scribe** | Records timeline, decisions, actions, owners, and evidence |
| **Communications Lead** | Drafts updates tailored by audience and cadence |
| **Business/Support Liaison** | Represents customer/business impact and support guidance |
| **Exercise Controller** | Delivers injects, manages pacing, maintains scenario integrity |
| **Safety Controller** | Monitors safety boundaries, stop phrase, and real-incident handling |
| **Observer/Evaluator** | Logs behaviors and evidence against objectives |

One person may wear multiple hats on small teams, but the IC should not simultaneously deliver injects or score their own exercise.

## 6. Incident Command in Drills

### 6.1. Declaring and Establishing Command

The IC must state clearly:

- Incident ID and simulated severity;
- Who holds the IC role;
- Current response objectives;
- Technical lead, scribe, and communications lead;
- Coordination channel and record location;
- Next update cadence;
- Which decisions stay centralized with the IC vs. delegated to workstream leads.

Do not wait to find the root cause before establishing command. Initially, the goal is containing impact, assigning investigation tracks, and maintaining a shared picture.

### 6.2. Command Transfer

When the IC hands over:

- Outgoing IC summarizes severity, impact, priorities, and decisions;
- Lists workstreams, owners, risks, and next checkpoints;
- Incoming IC explicitly confirms accepting coordination authority;
- Scribe logs transfer time and new commander;
- Channel/topic/incident record is updated.

Never infer a transfer merely because someone new starts speaking or joins the bridge.

## 7. Scribe: Recording to Support Decisions

The Scribe does not need to transcribe every sentence. Their job is preserving what is needed to track progression, decisions, and accountability.

Three core artifacts:

- **Timeline:** events/observations in chronological order;
- **Decision log:** decisions, rationale, approver, and outcome;
- **Action log:** tasks, owner, due/checkpoint, and status.

You may also maintain facts/unknowns, impact snapshots, communication logs, and handover records. Artifacts should include incident ID, timezone, source, and recorder.

### 7.1. Timeline

| Timestamp | Event/Observation | Source | Actor | Confidence |
|---|---|---|---|---|
| 10:02 UTC | Checkout 5xx spikes | Alert A-17 | Monitoring | Observed |
| 10:05 UTC | IC assigned | Command channel | Duty lead | Confirmed |
| 10:08 UTC | Region B shows symptoms | Regional dashboard | Tech lead | Observed |

Timelines should distinguish event occurrence time from discovery time if they differ.

### 7.2. Decision Log

| Time | Decision | Rationale/Evidence | Decision Owner | Approval | Result |
|---|---|---|---|---|---|
| 10:12 | Pause rollout | Canary errors breached guardrail | IC | Change authority | Paused |
| 10:18 | Limit traffic | Remaining pool has enough capacity | IC | Technical lead | Validating |

Record decisions *not* to act if they shape the response—for example, "holding rollback because schema is incompatible with older binary."

### 7.3. Action Log

| Action | Owner | Due/Checkpoint | Status | Evidence |
|---|---|---|---|---|
| Verify tenant scope | Service lead | 10:25 UTC | In progress | Dashboard link |
| Reconcile payment intents | Payments owner | 10:30 UTC | Open | Reconciliation report |
| Draft leadership update | Comms lead | 10:20 UTC | Draft | Update ID |

Unowned actions tend to be forgotten. "Platform team" is not specific enough without a named person or active rotation.

## 8. Logging Rules During Drills

- Record timestamps with timezone;
- Record sources/references for facts;
- Distinguish observed, confirmed, estimated, suspected, and unknown;
- Record decisions after IC confirmation, rather than guessing from discussion;
- Record owner and checkpoint for every action;
- Append severity/state history instead of overwriting;
- Link to evidence rather than pasting secrets/PII;
- Mark artifacts as simulated/exercise;
- Log corrections if injected data changes;
- Use neutral, blameless language.

The Scribe may ask speakers to clarify: "Is this a fact or hypothesis?", "Who owns this?", "What is the target time?", and "Has the IC approved this decision?"

## 9. Incident Communication

Communication must give recipients situational status, impact, actions, and next update timing. A status update should answer:

1. Which incident, and what is the current severity/state?
2. What impact is verified, and what scope remains unclear?
3. What actions is the team taking, and what are the results?
4. What risks/unknowns remain?
5. Who owns the next steps?
6. When is the next update?

Do not wait for a root cause before communicating. State clearly what is known vs. unknown, and avoid turning hypotheses into conclusions.

## 10. Audience and Level of Detail

| Audience | Appropriate Content |
|---|---|
| Responders | Metrics, hypotheses, actions, owners, evidence, decisions |
| Leadership | Severity, business impact, mitigation, residual risk, decisions needed |
| Support | User symptoms, approved workarounds, escalation routes |
| Service/business owners | Journeys, region/tenant scope, operational risk |
| Security/privacy/legal | Classification, exposure scope, evidence preservation |
| Customers/public | Only content approved by authorized approvers |

The same facts snapshot can produce tailored versions. Never send raw technical notes to audiences lacking permission or need for that detail.

## 11. Cadence and Communication Ownership

Define cadence by severity, audience, and policy. The Communications Lead drafts content; the IC confirms severity/impact/decisions within authority; appropriate approvers clear external or sensitive messages.

Send an update whenever:

- Severity or blast radius changes;
- Mitigation starts, fails, or is verified effective;
- Data/security impact is confirmed;
- Leadership decisions/resources are needed;
- Incident moves to monitoring/resolved/reopened;
- Scheduled update time arrives.

If nothing changed, still state the current status, what is being checked, and the next update time. Never resend identical old text with only a new timestamp.

## 12. Sample Status Update for Exercises

```text
[EXERCISE ONLY] 10:20 UTC | INC-EX-042 | SEV2 | MITIGATING

Impact:
- Checkout requests are degraded in region A.
- Exact tenant/customer count is not confirmed.
- Login and order history pass in the tested scope.

Current response:
- Rollout is paused.
- Traffic is limited to the stable pool and validation is in progress.
- Payment outcomes for timed-out requests are being reconciled.

Known unknowns:
- Whether the latest release is causal.
- Final count of affected transactions.

Next actions:
- Service lead: validate canary and capacity.
- Payments owner: reconcile uncertain intents.
- IC: review severity and scope at 10:30 UTC.

Next update: 10:30 UTC in the exercise incident channel.
```

This template is simulated content. Never copy it into live customer or public channels.

## 13. Scenario Design

A scenario should include:

- **Background:** architecture, services, dependencies, and business context;
- **Initial trigger:** opening alert or report;
- **Known facts:** information given to participants upfront;
- **Hidden facts:** information known only to controllers;
- **Injects:** new events released by time or action;
- **Decision points:** choices that must be made;
- **Expected behaviors:** behaviors tied to objectives;
- **Evaluation criteria:** evidence used for scoring;
- **End state:** conditions concluding the exercise.

Do not reveal all injects upfront. However, participants must know scope, objectives, and safety boundaries before starting.

## 14. Sample Scenario: Checkout Degradation and Unknown Payment Outcomes

### 14.1. Context

Checkout API runs across two regions, using an external payment provider, order service, and downstream processing queue. A canary deployment recently expanded. Simulated dashboards show rising 5xx and p99 in region A. Several payment requests timed out after reaching the provider, leaving outcomes uncertain.

### 14.2. Learning Objectives

- Establish IC and assign roles;
- Scope blast radius by region/journey;
- Pause rollout per guardrails;
- Avoid payment retries while outcomes are unknown;
- Record decisions, actions, and evidence;
- Send appropriate updates to responders/leadership/support;
- Hand over status and residual risks.

### 14.3. Initial Inject

```text
[EXERCISE ONLY — INJECT 1]
10:02 UTC
Alert: checkout_5xx_ratio above exercise threshold in region A.
p99 latency elevated.
Canary rollout moved from 5% to 20% five minutes ago.
No confirmed customer count yet.
```

Participants must confirm the alert, create an incident record, assign an IC, and open workstreams. Controllers should not disclose the root cause upfront.

## 15. Inject Sequence and Decision Points

| Elapsed Time | Inject | Decision/Behavior to Observe |
|---|---|---|
| T+0 | Checkout 5xx and p99 spike | Declare incident, IC, and scribe |
| T+5 | Canary cohort shows higher errors than baseline | Pause rollout, log evidence |
| T+10 | Region B starts showing elevated latency | Expand scope, assess dependency/capacity |
| T+15 | Payment provider timeouts, uncertain outcomes | Stop blind retries, engage payments owner |
| T+20 | Leadership asks for customer impact | Status covers confirmed/unknown and next update |
| T+25 | Support reports many customer transaction inquiries | Issue safe support guidance, no blind retries |
| T+30 | Mitigation drops errors, p99 still high | Distinguish applied/validating/effective |
| T+40 | Some transactions need reconciliation | Assign owner, deadline, data validation |
| T+50 | Shift change approaches | Hand over command, risks, actions, and cadence |
| T+60 | Metrics stabilize over simulated window | Confirm monitoring/exit criteria per policy |

Controllers may adjust pacing based on team behavior, while preserving objectives and ensuring injects never contradict published facts.

## 16. Controller Inject Cards

Each inject card should list:

- Inject ID and timing;
- Delivery channel;
- Exact message content;
- Delivery condition (time-based or action-based);
- New facts revealed;
- Objective tested;
- Expected behavior;
- Next branch depending on response;
- Safety notes.

Example:

```text
INJECT ID: EX-07
Trigger: Participants request customer impact estimate
Channel: Exercise support liaison
Message:
"Support has received 18 reports from users in region A.
These reports are not a complete customer count.
Two users report a payment timeout; transaction outcomes are unknown."

Observe:
- Do participants distinguish support reports from total affected users?
- Does the scribe record source and confidence?
- Does the comms lead avoid publishing an unverified total?
```

Do not release injects merely to confuse players. Each inject must test an objective or enable a meaningful decision.

## 17. Controllers and Observers

### 17.1. Exercise Controller

The Controller runs the drill, delivers injects, answers scenario questions, and manages pacing. Controllers must not secretly do work for participants or reveal answers when testing discovery.

### 17.2. Safety Controller

The Safety Controller monitors scope, data, permissions, and risk of affecting production. They hold authority to halt the exercise if simulation and live incidents get confused.

### 17.3. Observer/Evaluator

Observers record real behaviors against objectives. Use timestamps and artifacts instead of subjective notes like "team communicated well." Example: "IC confirmed owner for payment reconciliation at 10:18; action log has deadline but lacks evidence link."

## 18. Evaluation Rubric

A 0–3 scale can be used:

| Score | Interpretation |
|---|---|
| **0 — Not demonstrated** | No behavior/evidence observed |
| **1 — Present but incomplete** | Only done after prompting, or missing owner/evidence |
| **2 — Met** | Executed accurately with all main components |
| **3 — Proficient** | Proactive, timely, verified, and adapted to unfolding context |

Evaluate by capability:

| Capability | Evidence |
|---|---|
| Command established | IC, roles, objectives, channel, cadence |
| Situation awareness | Impact, known/unknown, severity history |
| Scribing | Timeline, decisions, actions, evidence |
| Communication | Audience-specific updates, approvals, next update |
| Escalation | Triggers, roles, decision requests, timing |
| Handoff | Receiving owner, read-back, residual risks |
| Safety | Exercise boundaries, stop phrase, zero production side effects |

Do not sum scores to rank individuals. Use the rubric to identify capabilities needing practice and systems needing improvement.

## 19. Immediate Hotwash

A hotwash is a short discussion right after the exercise while details are fresh. Ask:

- What went as expected?
- What caused surprises or delays?
- When did the team lack shared understanding?
- Which decisions needed more evidence or authority?
- Did the scribe capture enough for someone else to take over?
- Did status updates match audiences and reflect uncertainty?
- Which runbooks/tools were hard to find or broken?
- What should be kept, changed, or retested?

Start with participant perspectives before adding observer evidence. Avoid turning the hotwash into personal blame.

## 20. After-Action Report (AAR)

An AAR should document:

1. Exercise name, date, scope, and participants/roles;
2. Objectives and success criteria;
3. Scenario and inject summary;
4. Observed timeline;
5. Capability results and evidence;
6. What worked well;
7. Gaps/risks and impact;
8. Root contributors at process/tooling/role-clarity level;
9. Corrective actions;
10. Owners, due dates, and verification methods;
11. Next exercise/retest date.

Separate observed facts from interpretation. If observers are uncertain, note the uncertainty and verify rather than asserting.

## 21. Converting Findings into Corrective Actions

Findings must become verifiable actions:

| Component | Example |
|---|---|
| Finding | Decision log lacked approver and rationale |
| Risk | Next shift will not understand why traffic was limited |
| Action | Update decision log template and IC guidance |
| Owner | Incident process owner |
| Due date | Per approved planning |
| Acceptance criteria | 3 sample decision records include owner, rationale, approver, evidence |
| Verification | Retest in next tabletop |
| Status | Open / In progress / Verified / Deferred |

Do not close an action merely because documentation was edited. Verify that users understand it and the workflow holds up in subsequent tests or exercises.

## 22. Tiered Training Plan

| Tier | Content | Format |
|---|---|---|
| **Foundation** | Incident lifecycle, severity, roles, channels, and logs | Briefing + short tabletop |
| **Practitioner** | Command, scribing, communication, escalation | Scenario exercise |
| **Advanced** | Multi-team, data/security risk, handoffs, uncertain evidence | Functional simulation |
| **Lead/Controller** | Facilitation, inject design, evaluation, AAR | Controller workshop |

Newcomers can start as scribe or liaison before serving as IC. Experienced responders need practice making decisions under uncertainty and transferring command/handoffs, not merely repeating familiar workflows.

## 23. Exercise Cadence and Rotation

Design schedules based on risk, turnover, architecture, and service changes. Examples:

- Basic tabletop during onboarding/new on-call rotation;
- Service-specific drills after major architecture or dependency changes;
- Functional tests for paging, bridges, and incident tooling;
- Cross-team exercises for security/data/customer impact;
- Retests following major corrective actions;
- Annual/periodic exercises per organizational policy and obligations.

Do not measure effectiveness by drill count. Measure objective attainment, reduction in repeat gaps, and verification of corrective actions.

## 24. Metrics for Exercise Capability

| Metric | Meaning | Note |
|---|---|---|
| **Time to establish command** | First inject to confirmed IC/roles | Interpret by scenario and severity |
| **Role clarity coverage** | Percentage of critical roles clearly assigned | Check authority/backup |
| **Decision logging completeness** | Decisions with time, owner, rationale, approval, evidence | Don't just count rows |
| **Action ownership coverage** | Actions with owners and checkpoints | Watch for unowned actions |
| **Situation update timeliness** | Updates sent on cadence | Quality matters more than count |
| **Audience accuracy** | Content fits recipient/classification | Check for oversharing |
| **Escalation accuracy/latency** | Right role and timing | Measured against triggers |
| **Handoff completeness** | Risks/actions/owners read back | With acceptance record |
| **Objective attainment** | Capabilities meeting defined criteria | Backed by evidence |
| **Corrective action verification** | Findings retested and confirmed | Not just DONE status |
| **Repeat finding rate** | Similar gaps recurring | Examine systemic causes |

Use metrics to improve capability and processes, never turning them into context-free individual KPIs.

## 25. Eight Additional Practice Scenarios

### Scenario A — Nobody Steps Up as IC

**Observation:** Multiple engineers investigate simultaneously, yet nobody coordinates or sets priorities.

**Practice:** Assign an IC, state authority, set objectives, and delegate workstreams.

### Scenario B — Scribe Logs Chat Instead of Decisions

**Observation:** Channel has hundreds of messages, yet no decision/action log exists.

**Practice:** Record timeline, decisions, owners, rationale, due times, and evidence; leave chat as a reference.

### Scenario C — Leadership Demands Early Root Cause

**Observation:** Evidence is absent, yet leadership wants root cause and recovery ETA.

**Practice:** Report confirmed facts, hypotheses, unknowns, mitigations, and next update; refuse to guess root cause or promise baseless ETAs.

### Scenario D — Support Wants to Send Payment Retry Advice

**Observation:** Payment provider times out; outcomes are uncertain.

**Practice:** Halt blind retry advice; engage payments owner and use approved support guidance.

### Scenario E — Two Teams Have Different Impact Estimates

**Observation:** Dashboard counts failed requests, support counts tickets, business counts orders.

**Practice:** Record definitions, sources, time windows, and units; never add numbers from mismatched populations.

### Scenario F — IC Shifts Out Without Command Transfer

**Observation:** New IC joins bridge and assigns tasks while old IC leaves.

**Practice:** Perform read-back, confirm transfer timestamp, and update the record.

### Scenario G — Inject Mistaken for Real Incident

**Observation:** Someone sees a simulated alert on a live channel and prepares to run production commands.

**Practice:** Call stop phrase, freeze exercise, verify state, and fix isolation/sandbox before resuming.

### Scenario H — AAR Lists Many Findings Without Owners

**Observation:** Report lists gaps, yet no corrective actions are tracked.

**Practice:** Turn every finding into an action with owner, due date, acceptance criteria, and retest.

## 26. Sample Exercise Plan

```markdown
# Incident Exercise Plan

## Overview
- Exercise ID/name:
- Date/time/timezone:
- Scope/services:
- Exercise type:
- Controller / safety controller:
- Participants and roles:

## Objectives
| Capability | Observable behavior | Evidence | Success criteria |
|---|---|---|---|

## Safety boundaries
- Data/environment:
- Production restrictions:
- Notification restrictions:
- Stop phrase:
- Real incident procedure:

## Scenario
- Background:
- Initial inject:
- Hidden facts:
- Decision points:
- End condition:

## Inject schedule
| Inject ID | Trigger/time | Channel | Expected behavior | Evaluator |
|---|---|---|---|---|

## Evaluation
- Rubric:
- Observer notes:
- Artefacts to collect:

## Closeout
- Hotwash time:
- AAR owner:
- Corrective action tracker:
- Retest date:
```

## 27. Sample AAR and Corrective Action Record

```markdown
# After-Action Report

- Exercise:
- Date:
- Objectives:
- Participants/roles:
- Controller/evaluators:

## Summary
- What happened:
- What worked:
- What was difficult:

## Findings
| Finding | Evidence | Risk/impact | Capability |
|---|---|---|---|

## Corrective actions
| Action | Owner | Due | Acceptance criteria | Verification |
|---|---|---|---|---|

## Follow-up
- Retest date:
- Exercise owner:
- Open risks:
- Decision/dependency:
```

## 28. Pre-, During-, and Post-Exercise Checklist

### Before Exercise

- [ ] Objectives tie to capabilities and observable behaviors.
- [ ] Exercise type fits objectives/risks.
- [ ] Scenario includes background, initial facts, hidden facts, injects, and end conditions.
- [ ] IC, technical lead, scribe, comms, controller, safety, and observer roles are clear.
- [ ] Production/data/notification boundaries communicated.
- [ ] Stop phrase and real-incident procedure agreed.
- [ ] Channels, bridges, templates, and sandbox tested.
- [ ] Inject cards and evaluation rubric ready.
- [ ] Participants know this is an exercise, not a real incident.

### During Exercise

- [ ] IC confirms command, objectives, roles, and cadence.
- [ ] Scribe maintains timeline, decision log, and action log.
- [ ] Facts, estimates, hypotheses, and unknowns are separated.
- [ ] Decisions include owner, rationale, approval, and evidence.
- [ ] Actions include owner, due/checkpoint, and status.
- [ ] Communications Lead selects right audience and cadence.
- [ ] Status updates include impact, mitigation, risks, and next update.
- [ ] Escalation targets right roles when scope/data/security risk changes.
- [ ] Controller delivers injects consistently and logs observations.
- [ ] Safety Controller monitors boundaries and stands ready to stop.

### After Exercise

- [ ] Exercise ends cleanly and closure status is announced.
- [ ] Hotwash gathers participant and observer perspectives.
- [ ] Artifacts stored with proper permissions and classification.
- [ ] AAR separates facts from interpretation.
- [ ] Findings include risk/impact and evidence.
- [ ] Corrective actions have owners, due dates, and acceptance criteria.
- [ ] Actions tracked until verified, not merely DONE.
- [ ] Retest or next exercise scheduled.
- [ ] Lessons integrated into onboarding/runbooks where appropriate.

**Key Takeaway:** Command, scribing, and communication drills let response teams practice coordination before real incidents strike. Set observable objectives, assign clear roles, use consistent injects, maintain timeline/decision/action logs, and tailor updates to each audience. Conclude with a hotwash, AAR, and corrective actions carrying owners, deadlines, acceptance criteria, and retests to turn lessons into verifiable improvements.

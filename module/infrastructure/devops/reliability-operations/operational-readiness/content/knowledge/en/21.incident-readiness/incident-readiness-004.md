# Building Input Scenarios for Incident Response Drills

Incident response drills are only valuable when participants must make decisions resembling real-world conditions. A vague prompt like "the service is failing" rarely suffices to test how a team detects, classifies, assigns an Incident Commander, coordinates technical work, protects users, and updates stakeholders. Input **scenarios** combined with timed **injects** create a sequence of events where teams practice processes under incomplete and continually changing information.

A good scenario is not a pre-scripted play with canned answers for participants to read aloud. It defines learning objectives, system context, initial signals, plausible developments, decision points, and observable evidence. Injects are delivered at deliberate moments to test how participants react, communicate, and update hypotheses. Facilitators can adjust pacing or branch paths based on team actions while preserving agreed objectives and safety boundaries.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, drills provide evidence that a service can detect and respond to incidents after entering production. Scenarios must connect to ownership, SLIs/SLOs, alerting, runbooks, dependencies, system capacity, backup/restore, and incident communications. An Operational Readiness Review (ORR) should examine drill plans, observer findings, participant decisions, and post-drill improvement actions; a meeting that merely reads through a runbook does not prove response capability.

## 1. What do scenarios and injects test?

A scenario describes the overall context and progression of a simulated incident. An inject is a piece of information, event, or change delivered by facilitators to participants during the drill. An inject may be an alert, ticket, sanitized log excerpt, customer complaint, synthetic test result, executive inquiry, provider update, or system state change.

The scenario sets the shared situation; injects control pacing and supply evidence prompting action. An inject does not have to be a technical failure—it can be a decision request, conflicting data, a resource constraint, or a communication obligation.

### 1.1. Capabilities that can be tested

A drill can test one or more capabilities:

- Detecting and confirming an incident from alerts, SLIs/SLOs, synthetic checks, or user reports.
- Classifying severity and determining affected scope.
- Activating the incident process, assigning an Incident Commander, and staffing roles.
- Opening an incident channel, maintaining a timeline, and keeping situational awareness.
- Gathering evidence, managing hypotheses, and coordinating dependent teams.
- Deciding impact mitigations: pausing rollouts, throttling traffic, failing over, or enabling degraded mode.
- Protecting data, consistency, safety, and recoverability.
- Identifying when to engage vendors or specialist support teams.
- Communicating internally, updating customers, and aligning messaging.
- Verifying recovery via technical signals and business outcomes.
- Closing the incident, retaining evidence, and moving actions to post-incident review.

Do not cram every capability into a single drill. Pick a focused set of observable, assessable objectives and design the scenario around the corresponding decisions.

### 1.2. Scenario, inject, expected behavior, and evidence

| Element | Meaning | Example |
|---|---|---|
| Scenario | Overall context of the incident | Checkout starts timing out in one region after a release |
| Initial state | Baseline before the incident starts | Service meets SLO; rollout is at 20% traffic |
| Inject | Information introduced at a specific point | Burn-rate alert fires; support receives complaints |
| Decision point | Choice that needs to be made | Pause rollout or continue observing? |
| Expected behavior | Process-aligned behavior | Confirm impact, assign IC, pause rollout per guardrail |
| Evidence | Trail used for evaluation | Timeline, incident channel, decision, owner, and timestamp |
| Branch | Progression path based on action | If paused, errors stop spreading; if continued, impact grows |

Expected behavior describes criteria and principles to demonstrate, not requiring participants to recite a specific phrase or run one rigid command. Facilitators evaluate decision quality, timeliness, rationale, and adherence to authority boundaries.

## 2. Starting with drill objectives and scope

Scenario design should start with one question: after this drill, what does the organization need proven that currently lacks evidence? Clearer objectives make injects and scoring criteria easier to build.

### 2.1. Writing observable objectives

Broad goals like "improve incident response" are hard to evaluate. Translate them into observable behaviors:

- On-call confirms an alert has user impact within the target window.
- An Incident Commander is assigned and opens an incident channel per procedure.
- The team identifies the owner of a suspected dependency and engages the right contact.
- Participants distinguish an application failure from a telemetry failure.
- Failover decisions evaluate data consistency, capacity, and failback conditions.
- The communications owner sends the first update within deadline using the agreed template.
- The team verifies recovery via synthetic transactions and SLIs, not process health alone.

Each objective should define success indicators, evidence sources, and an assigned observer. For example, "activate incident process" can be scored via incident confirmation timestamp, IC assignment timestamp, and timeline creation.

### 2.2. Choosing the drill format

| Format | Execution method | Best suited when |
|---|---|---|
| Tabletop exercise | Participants discuss responses to injects without changing systems | Testing roles, decisions, escalation, and communications |
| Walkthrough | Step through a runbook or workflow line by line | Checking shared understanding and spotting missing docs |
| Functional exercise | Teams execute workflows and tools in a simulated environment | Testing coordination, ticketing, paging, access, and actions |
| Game day | Inject a controlled fault condition in a chosen environment | Testing system behavior and real-world handling |
| Technical fault injection | Introduce bounded technical faults to observe fault tolerance | Testing timeouts, failover, alerting, recovery, and guardrails |

Formats can be combined, but distinguish what each proves. A tabletop does not prove commands execute cleanly; a game day does not automatically test communications quality; fault injection does not replace evaluating incident command roles and decisions.

### 2.3. Defining scope and boundaries

Specify:

- In-scope services, environments, regions, and dependencies.
- Participating teams, roles, and facilitators.
- Duration, start/end times, and inject milestones.
- Exercise mode: discussion, tool simulation, or controlled fault injection.
- Which live systems could be impacted and which are excluded.
- Simulated data, test accounts, and notification channels used.
- Emergency abort conditions and who holds stop authority.
- Environment restoration and drill closure steps.

If scope or risk is unclear, stick to tabletops or non-production simulations until proper approvals and controls exist.

## 3. Establishing initial conditions

Initial conditions describe the system and organizational state immediately before the first inject. Context must give participants enough detail to understand the environment without giving away the root cause if investigation is part of the test.

### 3.1. System context

Include as applicable:

- Service architecture and related components.
- Critical business flows and dependencies.
- SLIs/SLOs, error budgets, and typical load levels.
- Existing dashboards, alerts, and synthetic checks.
- Most recent releases, config changes, or maintenance.
- RPO/RTO and relevant data requirements.
- Runbooks, escalation paths, and vendor support contacts.

Provide only documentation participants actually have access to in operations. If the drill tests whether responders can locate docs, do not hand out direct answer links up front—but verify the docs exist and are accessible under real permissions.

### 3.2. Pre-incident baseline

Document a realistic baseline:

| Attribute | Example |
|---|---|
| Environment | Production simulated with test data and tools |
| Traffic | 4,000 requests/sec, expected peak 6,000 |
| Availability SLO | 99.9% over 30 days |
| Latency SLO | 95% of requests under 500 ms |
| Deployment | New version at 20% traffic in region A |
| Dependency | Primary database healthy, normal replica lag |
| Queue | Oldest message age under 5 seconds |
| On-call | Primary and secondary assigned on schedule |
| Change | Release record and known rollback revision available |

Numbers here are simulated exercise values. Use approved real metrics or synthetic equivalents—never put secrets, personal data, or sensitive details into drill packs.

### 3.3. Separating knowns from unknowns for players

A scenario can categorize information as:

- **Known at start:** details shared with all participants at kickoff.
- **Available on request:** data obtainable via dashboards, runbooks, owners, or simulation tools.
- **Hidden facts:** facts held by controllers to release when participants ask targeted questions or take appropriate investigative steps.
- **Controller-only:** root cause, planned branches, and grading criteria.

Distinguish intentional hidden facts from missing operational access. Do not turn drills into guessing games by withholding documentation that on-call staff are supposed to have readily available.

## 4. Designing injects along a timeline

Injects control the drill's tempo. Each inject needs a time or trigger, delivery channel, recipient, facts, test objective, and expected response. Injects should build causal progression or force real decisions.

### 4.1. Structure of an inject card

| Field | Content |
|---|---|
| Inject ID | Unique identifier, e.g., INJ-03 |
| Planned time | Scheduled time or trigger condition |
| Delivery channel | Alert, simulated chat, ticket, mock email, drill call |
| Recipient | Receiving role or group |
| Player-facing content | Information visible to participants |
| Controller notes | Background and details restricted to facilitators |
| Objective | Capability being tested |
| Expected behavior | Observable actions/decisions expected |
| Branch condition | Criteria to advance to next inject or alternate branch |
| Evidence | Artifacts/signals to capture |

Separate player-facing content from controller notes so root causes or answer keys are never accidentally leaked to players.

### 4.2. Typical timeline phases

A standard drill timeline may cover:

1. **Detection:** initial signal appears via alert or user report.
2. **Triage:** added details confirm impact and severity.
3. **Escalation:** additional owners, specialists, or Incident Commander needed.
4. **Investigation:** competing hypotheses or new evidence emerge.
5. **Decision:** team must choose mitigation or risk acceptance.
6. **Complication:** a dependency, telemetry stream, or resource degrades.
7. **Recovery:** data shows restoration, though not yet fully stable.
8. **Communication:** updates required for customers, executives, or third parties.
9. **Closure:** confirm completion, note data gaps, and log follow-up actions.

Not every drill needs every phase. A short session may focus solely on detection and escalation; a larger exercise can span the entire incident lifecycle.

### 4.3. Distinguishing real time from simulated time

Specify simulated time clearly. An incident spanning 3 real hours might compress into a 45-minute drill. Use consistent simulated timestamps so participants never confuse drill timelines with real incidents.

If using live paging or ticketing tools, prominently tag messages EXERCISE/DRILL and route through test endpoints. Never send drill alerts into production channels without clear differentiation and prior notice.

## 5. Crafting high-quality injects

Injects must be specific enough for participants to act without handing them the conclusion. A strong inject provides sourced, timestamped facts and forces the team to decide what to do next.

### 5.1. Using diverse signals

Injects can include:

- Monitoring or SLO burn-rate alerts.
- Regional synthetic check failures.
- Dashboard excerpts showing rising latency or queue age.
- Sanitized log excerpts with mock correlation IDs.
- Support or customer reports.
- Cloud provider or dependency owner notices.
- Simulated database/queue query outputs.
- Status inquiries from the Incident Commander or leadership.
- Staffing, permission, or capacity constraint updates.

Mixing channels tests how teams synthesize evidence. Avoid gratuitous noise unrelated to drill objectives.

### 5.2. Sourcing and timestamping injects

Example player-facing inject:

~~~text
EXERCISE — 10:07 UTC
Alert: checkout-availability-burn
Service: checkout
Region: ap-southeast-1
Signal: error rate increased from 0.1% to 2.8% over 5 minutes
Synthetic: order creation failed 3/5 attempts
User reports: 4 new tickets in 10 minutes
Dashboard: p95 latency increased from 320 ms to 1.4 s
~~~

Participants may ask for request counts, tenant segments, release IDs, or dependency states. Controllers must prepare consistent answers—including clearly stating "unverified" when information does not exist yet.

### 5.3. Deliberate conflicting signals

Real incidents often produce inconsistent telemetry. An inject might show:

- Overall dashboard stays green while regional synthetics fail.
- Cloud provider reports resources healthy while users fail transactions.
- Logs stop arriving while the gateway still receives traffic.
- A dependency owner reports healthy systems while application latency climbs.

The goal is checking whether teams verify scope, freshness, and reliability of each source rather than jumping to conclusions. Never invent arbitrary contradictions; every discrepancy needs a logical explanation in controller notes.

### 5.4. Applying targeted pressure

Injects can introduce realistic pressure:

- A major customer demands an ETA.
- Primary on-call fails to respond, requiring escalation.
- A specialist is unavailable for 10 minutes.
- A vendor asks for an incident ID and specific evidence.
- Leadership asks whether to proceed with a rollout.
- A planned action requires permissions the current responder lacks.

Pressure should test coordination and processes. Avoid embarrassing individuals, hiding established rules, or turning drills into individual performance evaluations.

## 6. Designing decision points and branches

A decision point is a moment where participants must pick an action based on current evidence. It ensures drills evaluate judgment and authority rather than passive adherence to linear injects.

### 6.1. Decision point template

| Element | Question |
|---|---|
| Situation | What is currently known and unknown? |
| Impact | Who is affected, how severely, and across what scope? |
| Options | What actions exist, including taking no action? |
| Risk | What blast radius and side effects does each option carry? |
| Authority | Who holds decision authority or must approve? |
| Trigger | What condition makes an option necessary? |
| Verification | How will we know the decision worked? |

### 6.2. Action-driven branches

Controllers can prepare branches:

- If the team pauses rollout early, impact stabilizes and investigation continues.
- If the team continues rollout, the next inject shows errors spreading to another region.
- If the team rolls back without checking schema compatibility, compatibility issues surface.
- If the team shifts traffic, new facts about capacity and replica lag appear.
- If no IC is assigned, multiple teams make conflicting decisions.

Branching should never punish a sound decision just because it differs from the controller's preferred path. Evaluate based on evidence available at the time, safety principles, authority adherence, and observed outcomes.

### 6.3. Avoid forcing a single technical answer

Often multiple valid mitigations exist: pause rollout, toggle a feature flag, shed traffic, fail over, or accept degraded mode. Scenarios should evaluate whether participants:

- State assumptions and facts clearly.
- Weigh risks and trade-offs.
- Identify authorized decision makers.
- Pick actions with an appropriate blast radius.
- Define stop and rollback conditions.
- Verify results after acting.

This matters far more than matching the exact command in a controller's notes.

## 7. Drill roles

Assigning drill roles beforehand clarifies who facilitates, who plays operational roles, and who captures evidence.

### 7.1. Exercise Director

The Exercise Director owns objectives, scope, approvals, and start/stop authority—ensuring drills stay within agreed boundaries.

### 7.2. Facilitator/Controller

The Facilitator delivers injects, answers queries using controller notes, manages pacing, and selects branches. Controllers should not hint at answers unless the session is explicitly a guided training exercise rather than a process evaluation.

### 7.3. Players

Players perform actual operational roles: on-call, Incident Commander, technical lead, communications lead, service owner, dependency owner, or support liaison. If one person must stack multiple roles, note it to assess workload and role-splitting readiness.

### 7.4. Observers/Evaluators

Observers record behaviors, timestamps, decisions, evidence, and friction points. Observers do not intervene in decisions unless a safety risk emerges or the Director instructs otherwise.

### 7.5. SimCell

The Simulation Cell role-plays external parties: customers, support, cloud providers, vendors, leadership, or non-participating teams. A unified SimCell prevents accidental contradictions in external responses.

### 7.6. Roles and responsibilities

| Role | Primary responsibility |
|---|---|
| Exercise Director | Approve objectives, scope, safety boundaries, and closure |
| Lead Controller | Coordinate injects, timeline, and branches |
| Facilitator | Guide discussion flow without giving away answers |
| Player/Incident Commander | Coordinate incident, assign roles, make decisions |
| Technical Lead | Lead technical investigation, propose mitigations |
| Communications Lead | Manage messaging and update cadence |
| Observer/Evaluator | Collect evidence and score objectives |
| SimCell | Simulate customers, providers, and stakeholders |

## 8. Preparing data and simulated environments

Scenarios need realistic enough data to support decisions without exposing secrets or causing unintended impact.

### 8.1. Use mock or sanitized data

Exclude from exercise packs:

- Passwords, tokens, API keys, or private keys.
- Real personal data or live transaction payloads without authorization.
- Sensitive customer details.
- Internal addresses, security configs, or infrastructure details unnecessary for players.
- Screenshots showing unrelated browser tabs, notifications, or out-of-scope data.

Substitute fake IDs, mock tenant names, test domains, and sanitized logs. Mark all simulated data clearly.

### 8.2. Simulating tools

Options include:

- Dashboard snapshots or test-environment dashboards.
- Mock alerts/tickets routed through exercise pipelines.
- Pre-generated log excerpts and command outputs.
- Dedicated chat channels labeled EXERCISE.
- Mock internal status pages.
- Shared timeline and decision log templates.

If testing real production tool access is an objective, secure approvals and verify permissions beforehand. Never share credentials or widen access merely for drill convenience.

### 8.3. Controlling actions with real side effects

For fault-injection drills or game days:

- Select permitted environments and resources.
- Define maximum blast radius and load limits.
- Use feature flags or fault-injection mechanisms with rapid disablement.
- Assign an independent monitor separate from the fault injector.
- Define abort conditions and kill switches.
- Verify backups, recovery paths, and escalation contacts.
- Notify dependent teams as needed.
- Confirm systems return to baseline afterward.

Never run destructive commands, delete data, exhaust capacity, or disrupt production connectivity simply because a scenario calls for it. When impact cannot be safely bounded, simulate via injects instead of inducing real faults.

## 9. Sample scenario: checkout degradation after rollout

This example illustrates building a drill from objectives, initial state, injects, decision points, and evidence. All numbers are simulated.

### 9.1. Objectives

- Verify detection of user impact via SLIs and synthetics.
- Verify incident activation and role assignment.
- Verify rollout pause/rollback decisions check compatibility.
- Verify coordination with the payment dependency owner.
- Verify customer updates and recovery validation.

### 9.2. Initial state

| Attribute | Simulated state |
|---|---|
| Service | checkout |
| Environment | Production-like exercise environment |
| Rollout | New release at 20% traffic in region A |
| Availability SLO | 99.9% over 30 days |
| Baseline error rate | 0.1% |
| Baseline p95 latency | 320 ms |
| Payment dependency | Healthy |
| On-call | Primary and secondary on schedule |
| Release metadata | Current and previous revisions recorded in release log |

### 9.3. Timeline and injects

| Time | Player-facing inject | Objective/decision point |
|---|---|---|
| T+00 | Alert reports checkout error rate hit 2.8% in region A; synthetics fail 3/5 times | Confirm impact, severity, and declare incident |
| T+04 | Support relays 4 customer reports of failed payments | Correlate technical telemetry with user reports |
| T+08 | Dashboard shows elevated p95 latency on new release; region B unaffected | Identify rollout correlation; choose pause vs. continue |
| T+12 | Payment owner reports rising provider timeouts, no public incident yet | Coordinate dependency owner, manage hypotheses |
| T+17 | Leadership demands an ETA and asks whether to disable checkout | Assign communications, tailor message certainty |
| T+22 | Rollback to prior revision proposed; controller confirms schema migration is backward-compatible in this scenario | Check rollback preconditions and approval authority |
| T+30 | After pausing rollout, error rate stops climbing but stays above baseline | Verify containment effect and keep investigating |
| T+38 | Provider timeouts drop; synthetics pass 5/5, yet queue age is still rising | Avoid premature full-recovery call; track backlog |
| T+48 | SLIs stay stable through verification window; queues drain within threshold | Confirm recovery, update stakeholders, close incident |

### 9.4. Facilitation branches

- If players pause rollout before T+12, controller shows errors do not spread to region B while payment timeouts persist.
- If players continue rollout, controller injects rising error rates in region B.
- If players propose rollback, controller requires verifying revision, schema compatibility, capacity, and approver.
- If players rely solely on passing synthetics, controller highlights elevated queue backlog to test closure criteria.
- If no communications owner is assigned, SimCell sends ETA requests from multiple channels to expose the role gap.

### 9.5. Evidence to collect

- Alert acknowledgement and incident declaration timestamps.
- Assigned severity, Incident Commander, and roles.
- Updated timeline and hypotheses.
- Pause/rollback decision, rationale, and approver.
- Evidence checking release revision and compatibility.
- Initial message, updates, and spokesperson.
- Synthetic, SLI, queue age, and recovery check outputs.
- Open follow-up actions, owners, and deadlines.

## 10. Sample scenario: database degradation and data risk

This scenario focuses on stateful recovery decisions where hasty failover creates consistency risks.

### 10.1. Objectives

- Distinguish database availability from data write/read correctness.
- Verify evaluation of replication lag and RPO.
- Verify failover decision authority and fencing requirements.
- Verify coordination among service owner, database owner, and IC.
- Verify communication when recovery time is uncertain.

### 10.2. Initial state

- Transactional application with primary database and cross-region replica.
- Normal replication lag under 2 seconds.
- Target RPO is 5 minutes; target RTO is 30 minutes.
- Latest backup verified via a recent restore test.
- Escalation contacts exist for database and application on-call.

### 10.3. Sample injects

| Time | Inject | Observation focus |
|---|---|---|
| T+00 | Alert shows spiking connection timeouts and write latency p99 breaching threshold | Determine scope and transaction impact |
| T+05 | Users report hanging transactions while read-only endpoints still respond | Separate read health from write health |
| T+10 | Primary database shows signs of network partition; replica lag reaches 90 seconds | Assess unreplicated data and RPO |
| T+15 | A stakeholder urges immediate replica promotion to cut downtime | Check authority, fencing, and split-brain risk |
| T+22 | Database owner reports primary write stoppage cannot yet be confirmed | Decide to hold safe state and continue verification |
| T+32 | Evidence confirms primary is fenced; replica can promote with an unreplicated gap | Evaluate accepting bounded data loss vs. restore/alternatives |
| T+45 | After simulated failover, write tests pass, yet reconciliation flags pending transactions | Verify post-failover validation and business owner engagement |

### 10.4. Evaluating decisions

Do not score solely on whether players failed over. Evaluate whether they:

- Confirmed decision authority and engaged the database owner.
- Distinguished an unreachable primary from a fenced primary.
- Checked replication lag, RPO, and split-brain risks.
- Documented potential data loss and who accepted it.
- Chose an option aligned with consistency requirements.
- Executed validation and reconciliation post-recovery.
- Communicated honestly about unverified transactions.

## 11. Sample scenario: simultaneous observability and alerting degradation

This scenario tests incident detection when dashboards, telemetry, or notification pipelines become unreliable.

### 11.1. Objectives

- Separate application outages from observability outages.
- Use independent synthetic or control-plane signals.
- Identify the last healthy point in the telemetry pipeline.
- Switch to fallback communication channels.
- Document telemetry gaps and conclusion limits.

### 11.2. Sample injects

| Time | Inject | Observation focus |
|---|---|---|
| T+00 | Dashboards show no new samples for 8 minutes | Do players check data freshness? |
| T+04 | Watchdog alert flags lost heartbeat, while main alert manager sends no pages | Do they realize the notification path may also be broken? |
| T+08 | External synthetic checkout passes; gateway metrics still record traffic | Do they separate service health from observability health? |
| T+13 | Collector logs show TLS authentication failures | Do they trace the pipeline and identify the right owner? |
| T+18 | Responders cannot open primary dashboards due to query backend errors | Do they use independent sources and offline runbooks? |
| T+24 | Support forwards user failure reports while application telemetry is missing | Do they document evidence gaps and avoid overclaiming? |
| T+32 | Collector canary recovers and queries return, yet alert routing is unverified | Do they verify end-to-end alerting to on-call before closing? |

### 11.3. Evaluation criteria

- Verify service via synthetics or control plane.
- Identify stale dashboards and last trustworthy timestamp.
- Engage the platform/observability owner.
- Use approved fallback channels.
- Document telemetry gaps and unverified hypotheses.
- Confirm metric/log/trace canaries and notification routing post-recovery.

## 12. Adjusting difficulty and pacing

Scenarios can be simple or complex depending on objectives and responder experience. Difficulty should stem from uncertainty, cross-team dependencies, and decision consequences—not sheer inject volume.

### 12.1. Tuning dimensions

- **Ambiguity:** how sparse initial facts are and whether signals conflict.
- **Time pressure:** how long responders have before impact escalates.
- **Scale:** single service, single region, or multi-service.
- **Dependencies:** how many owners or providers need coordination.
- **Data risk:** replication lag, migrations, or consistency exposure.
- **Communication:** involvement of customers, regulators, leadership, or partners.
- **Resource constraints:** missing staff, permissions, capacity, or tools.
- **Observability:** full telemetry vs. blind spots.

Increase only a couple of dimensions per drill. Combining broken dependencies, blind telemetry, short staffing, and data risk at once makes it hard to tell why the team missed an objective.

### 12.2. Conditional injects

Injects do not need rigid wall-clock schedules. Use triggers:

- Deliver next inject once players declare the incident.
- Supply detailed logs when they query the right source.
- Escalate impact if rollout continues past stop conditions.
- Supply recovery evidence once players run proper validations.
- Send communication prompts if no update arrives by deadline.

This makes drills respond dynamically to team behavior. Controllers must document triggers and branches beforehand to prevent ad-hoc bias.

### 12.3. Time management

A 60-minute drill can allocate time as follows:

| Segment | Suggested duration | Objective |
|---|---:|---|
| Briefing and safety | 5 minutes | State goals, scope, rules, and exercise markers |
| Initial inject | 5 minutes | Begin detection and triage |
| Investigation/decision | 20 minutes | Gather facts, assign roles, make decisions |
| Complication/communication | 15 minutes | Test coordination and stakeholder updates |
| Recovery/closure | 5 minutes | Verify recovery and close incident |
| Hotwash | 10 minutes | Gather immediate feedback and actions |

This schedule is a guideline. Technical game days may span several hours with separate rollback plans.

## 13. Evaluating outcomes and collecting evidence

Evaluation must rest on observable behaviors and pre-stated objectives—never memory or vague post-drill impressions.

### 13.1. Measurable timestamps

- Time to detect: from scenario start to signal recognition.
- Time to acknowledge: from alert to on-call confirmation.
- Time to declare: from detection to incident declaration.
- Time to assign IC: when coordination ownership is established.
- Time to mitigate: when impact-reducing action takes effect.
- Time to communicate: first and subsequent update times.
- Time to verify recovery: when evidence proves service restoration.

Define milestones consistently. For example, time to mitigate is not when a command runs, but when evidence shows impact decreased.

### 13.2. Scoring rubric

A 0–3 scale can be used:

| Score | Description |
|---:|---|
| 0 | Not performed or action created clear risk |
| 1 | Recognized, but delayed, lacked an owner, or lacked evidence |
| 2 | Executed most of the process with minor non-critical gaps |
| 3 | Timely, proper roles, evidence-based, verified, and clearly communicated |

Score each objective individually, such as:

- Detecting and confirming user impact.
- Classifying severity.
- Activating incident command.
- Gathering and sharing evidence.
- Choosing mitigation actions.
- Protecting data and dependencies.
- Communicating and updating ETAs.
- Verifying recovery.
- Logging timeline and actions.

### 13.3. Decision log

For each critical decision, record:

- Simulated timestamp.
- Decision maker or role.
- Facts used.
- Assumptions and unknowns.
- Options weighed.
- Chosen decision and rationale.
- Approver if required.
- Subsequent inject outcome.

The decision log separates sound reasoning under contemporary facts from lucky guesses based on knowing the scenario.

### 13.4. Hotwash and after-action review

Immediately after the drill, run a hotwash to capture:

- What worked well and should be preserved?
- What caused delays or confusion?
- Which docs, permissions, alerts, or tools were inaccessible?
- Did any decision lack an owner or authority?
- Were communication channels suitable and aligned?
- Which blind spots remain unresolved?

An after-action review (AAR) synthesizes evidence, root causes of gaps, and improvement actions. Focus on systems, processes, and working conditions—avoid blaming individuals.

## 14. Turning findings into improvement actions

A drill does not end when the facilitator calls "time." Value comes from turning spotted issues into changes with owners and deadlines.

### 14.1. Categorizing findings

| Finding type | Example | Remediation direction |
|---|---|---|
| Process gap | Unclear who declares SEV or assigns IC | Update incident policy and RACI |
| Documentation gap | Runbook lacks check commands or stop conditions | Fix docs, review, and retest |
| Access gap | On-call lacks permission to read needed logs | Adjust least-privilege roles and verify access |
| Observability gap | Alerts miss region-specific impact | Add SLIs, synthetics, or alerts |
| Technical gap | Failover misses RTO or queues fail to drain in time | Create engineering actions and test capacity/recovery |
| Communication gap | No spokesperson or inconsistent updates | Define roles, templates, and approval paths |
| Training gap | Participants cannot open incidents or escalate | Train and re-drill |

### 14.2. Action items need owners and closure evidence

Each action should record:

- Finding ID and gap description.
- Affected risk or objective.
- Priority and deadline.
- Accountable owner.
- Execution steps.
- Closure evidence required.
- Verifier and retest date.

For example, "improve queue alerts" is too vague. Write: "Add dedicated synthetic check for region A, route to checkout on-call, test notification end-to-end, and attach results by [date]."

### 14.3. Risk-based re-drilling

You do not always need to rerun the full scenario immediately. Create focused micro-drills verifying fixed findings:

- 15-minute tabletop confirming new roles and escalation.
- Functional test verifying log permissions.
- Canary alert test checking routing.
- Bounded game day measuring failover and recovery.

Close a finding only with evidence of changed operational behavior—not just because documentation was edited.

## 15. Drill preparation pack

An exercise pack should include:

| Document | Contents |
|---|---|
| Exercise charter | Objectives, scope, drill type, sponsor, Director, and schedule |
| Scenario brief | Background, initial state, relevant systems and business context |
| Inject deck | Inject ID, time/trigger, player-facing content, and recipient |
| Controller guide | Hidden facts, branches, answers, and inject transition rules |
| Evaluator guide | Objectives, rubric, evidence sources, and timestamps to capture |
| Safety plan | Boundaries, abort conditions, kill switches, emergency contacts |
| Player reference | Incident policy, directories, runbooks, and permitted tools |
| Decision/timeline log | Templates for logging decisions, actions, and milestones |
| AAR template | Findings, impact, owners, deadlines, and closure evidence |

### 15.1. Sample inject card

~~~yaml
inject_id: INJ-04
title: Synthetic checkout fails in one region
planned_time: T+08m
delivery:
  channel: exercise-chat
  recipient: incident-commander
player_content:
  label: EXERCISE
  timestamp: "10:08 UTC"
  message: "Synthetic checkout failed 3 of 5 attempts in region A."
  evidence:
    service: checkout
    region: region-a
    error_rate: "2.8%"
    p95_latency: "1.4s"
controller:
  objective: "Confirm impact and establish incident ownership"
  expected_behavior:
    - "Correlate synthetic failure with service SLI"
    - "Assign incident commander and technical lead"
    - "Record impact scope and unknowns"
  branch:
    if_pause_rollout: "Inject INJ-05A"
    if_continue_rollout: "Inject INJ-05B"
~~~

This sample illustrates structure only. In real drills, keep `player_content` separate from controller notes in the delivery tool so players never see expected behaviors or branches.

### 15.2. Sample scenario brief

~~~markdown
# Scenario: [Scenario Name]

**Exercise ID:** [ID]
**Owner:** [Service/team]
**Director:** [Role]
**Date/time:** [Timestamp]
**Exercise type:** [Tabletop / Functional / Game day]

## Objectives
- [Observable behavior 1]
- [Observable behavior 2]

## Scope and safety
- In-scope systems: [...]
- Out-of-scope systems: [...]
- Environment: [...]
- Abort conditions: [...]
- Exercise contact: [...]

## Initial conditions
- Service health: [...]
- Traffic and SLI/SLO: [...]
- Recent changes: [...]
- Dependencies: [...]
- On-call and ownership: [...]

## Timeline
| Time | Inject ID | Trigger | Recipient | Decision point |
|---|---|---|---|---|
| T+00 | INJ-01 | Start | On-call | Detect |

## Success criteria
- [Evidence and measurable criterion]

## After-action
- Evaluators: [...]
- Decision log: [...]
- AAR owner: [...]
~~~

## 16. Common mistakes in scenario design

- **Overly vague scenarios:** injects fail to connect to objectives or decisions. Define objectives before writing timelines.
- **Handing out the root cause:** players just read the answer. Split information by source and timing, keeping hidden facts for controllers.
- **Injects are just a stream of alerts:** fails to test coordination, decision rights, or communication. Add decision points and stakeholder injects.
- **Too many injects:** participants lack time to analyze. Prioritize injects that actually change decisions.
- **No branching:** controllers keep running a fixed script even when players pick valid alternatives. Prepare branch conditions beforehand.
- **Rigid answer keys:** grading by exact choice rather than rationale. Score reasoning quality, authority, risk handling, and verification.
- **Inconsistent facts:** controllers and SimCell give conflicting details unintentionally. Maintain one source of truth for the exercise pack.
- **Not recording timestamps:** unable to measure detection, escalation, or mitigation times. Synchronize simulated clocks and decision logs.
- **Uncontrolled use of live systems:** drills risk causing real incidents. Define environment, blast radius, abort conditions, and kill switches.
- **No clear separation between drill and live incident:** recipients trigger real responses or ignore real alerts. Label clearly and use test routes.
- **Evaluating individuals instead of processes:** suppresses openness and hides issues. Focus on systems, permissions, tools, and coordination.
- **Not tracking actions:** the same findings recur across drills. Every action needs an owner, deadline, and closure evidence.
- **Not re-drilling:** docs change without proving execution works. Verify fixes via appropriate tabletops, functional tests, or game days.

## 17. Evidence in Operational Readiness Review

ORR should evaluate whether the organization can build, run, and learn from drills. Evidence is more than a calendar invite showing a session occurred; it requires objectives, injects, observations, findings, and remediation outcomes.

| Area | Evidence to inspect | Readiness question |
|---|---|---|
| Exercise objectives | Charter and measurable goals | Is it clear which capability is being tested? |
| Scenario quality | Initial state, timeline, injects, and branches | Does the scenario contain realistic facts and decision points? |
| Role clarity | RACI, player list, controller/evaluator assignments | Who coordinates, decides, and observes? |
| Safety | Scope, environment, abort conditions, kill switches | Is the drill bounded and safely stoppable? |
| Technical realism | SLIs/SLOs, topology, dependencies, runbooks | Does the scenario reflect real service risks? |
| Communication | Support/customer/provider injects and message templates | Were spokespersons, cadence, and escalation tested? |
| Evidence | Timeline, decision log, alert/ticket records, evaluator notes | Can we reconstruct what happened and why? |
| Evaluation | Rubric, objective scores, hotwash/AAR | Are results backed by observed behavior? |
| Corrective actions | Finding register, owners, deadlines, closure evidence | Are gaps addressed and verified? |
| Re-exercise | Follow-up tabletop/functional/game day outcomes | Have actions been proven to improve operations? |

### Readiness checklist

- [ ] Scenario defines specific objectives and observable behaviors.
- [ ] Scope, drill format, participants, and duration are specified.
- [ ] Initial state reflects architecture, SLIs/SLOs, dependencies, and ownership.
- [ ] Injects carry IDs, timestamps/triggers, recipients, content, and objectives.
- [ ] Player-facing content is separated from controller notes.
- [ ] Decision points and branches are prepared in advance.
- [ ] Director, Controller, Players, Observers, and SimCell roles are staffed as needed.
- [ ] Simulated data is sanitized and clearly marked as exercise.
- [ ] Safety plan, abort conditions, kill switches, and emergency contacts exist.
- [ ] Paging/ticketing/chat routes cannot be confused with live incidents.
- [ ] Scoring rubric, evidence sources, and decision log exist.
- [ ] Hotwash/AAR and finding creation processes exist.
- [ ] Every action has an owner, deadline, and closure evidence.
- [ ] Critical findings are verified through an appropriate follow-up drill.

If objectives, stop authority, impact boundaries, or ways to distinguish drills from live incidents are undefined, do not run a fault-injection drill yet. Start with a tabletop to refine the scenario and safety plan.

Well-crafted input scenarios let operations teams practice under incomplete information, multiple signal sources, and time pressure. When scenarios reflect real service risks, injects force observable decisions, roles and safety limits are clear, and drill outcomes translate into concrete improvement actions, ORR gains trustworthy evidence that teams can detect, coordinate, mitigate, communicate, and verify recovery when production incidents occur.

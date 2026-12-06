# Incident Declaration, Role Assignment, and Creating an Incident Log

> **Chapter:** Hands-on Exercises  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

## 1. Exercise Objectives

This hands-on exercise helps operations teams turn an anomalous signal into a structured incident with a clear commander, defined roles, and a trustworthy log enabling teams to coordinate. Learners practice three interconnected tasks:

1. **Incident declaration:** describe what is happening, affected scope, provisional severity, what is known, and what is unknown.
2. **Role assignment:** establish Incident Command and assign investigation, operations, communications, and scribing responsibilities.
3. **Incident log creation:** record events, actions, decisions, and evidence chronologically so others can take over smoothly.

This is a tabletop exercise using simulated data. Do not run commands in production, send external notifications, replay transactions, or modify real configurations.

After completing this exercise, learners will be able to:

- Recognize when to trigger the incident process;
- Write a concise, concrete incident statement with timestamps and scope;
- Select an initial severity per the provided policy and note confidence level;
- Appoint Incident Commander (IC), Technical Lead, Operations/Execution Lead, Communications Lead, Scribe, and Liaison;
- Establish coordination channels and update rules;
- Distinguish observations, hypotheses, actions, decisions, and results;
- Log action items with owners, deadlines, and statuses;
- Maintain an auditable decision log and timeline;
- Update the declaration as scope or evidence evolves;
- Hand off shifts without losing unknowns or pending work.

## 2. Exercise Organization Details

| Attribute | Value |
| --- | --- |
| Format | Group tabletop |
| Duration | 75 minutes |
| Participants | 5–8 per group |
| Facilitator role | 1 facilitator |
| Environment | Simulated documents and tools |
| Deliverables | Incident statement, role map, timeline, action log, decision log, status update, and handoff |
| Level | Beginner to Intermediate |

If a group has only 4 people, Operations Lead may be combined with Technical Lead, and Liaison with Communications Lead. The IC should remain separate from whoever executes technical changes directly; the Scribe should be a dedicated person if possible.

## 3. Safety Rules and Assumptions

1. All service names, merchants, incident IDs, figures, and timestamps in this exercise are training data.
2. Use a simulated chat/bridge channel or shared document within the learning environment.
3. Do not use production accounts, tokens, customer data, or logs.
4. Do not send real emails, SMS messages, status page posts, or customer notifications.
5. Do not execute real charges, refunds, replays, failovers, restarts, or traffic changes.
6. When discussing an action with side effects, record it strictly as a proposal or simulated decision.
7. Never speculate on root cause without evidence; record hypotheses and how they will be verified.
8. Use UTC in the incident log to avoid time-zone confusion.
9. Never record secrets, tokens, payment details, or personal data in the log.
10. The facilitator may halt the exercise if the group steps outside the simulation scope.

## 4. Scenario: Single-Region Checkout Degradation

You are on call for the simulated e-commerce platform **Northstar Commerce**. The `checkout-api` service calls `payment-adapter`, which then sends authorization requests to a payment provider. Login and browsing are separate services.

At 09:02 UTC, monitoring alerts on a sharp spike in payment authorization timeout rate in region `ap-southeast-1`. Several merchants report incomplete checkouts. There is no confirmed evidence of duplicate charges or data loss.

### 4.1. Component Diagram

~~~mermaid
flowchart LR
    U["Customer / Merchant"] --> C["checkout-api"]
    C --> P["payment-adapter"]
    P --> V["Payment provider"]
    P --> L["Payment ledger"]
    C --> O["Order service"]
    M["Monitoring / Alerts"] --> IC["Incident Command"]
    S["Support reports"] --> IC
    IC --> TL["Technical workstream"]
    IC --> COMMS["Communications"]
    IC --> LOG["Incident log"]
~~~

### 4.2. Initial Data at 09:02 UTC

| Metric | Observation | Baseline / Notes |
| --- | ---: | --- |
| Payment authorization attempts in 5 minutes | 600 | Region `ap-southeast-1` |
| Timeouts | 108 (18%) | Baseline timeout 0.4% |
| HTTP 5xx excluding timeouts | 36 (6%) | Baseline 5xx 0.2% |
| Logical checkout sessions with at least one failed attempt | 43 | Duplicate attempts deduplicated |
| Operations without a final state | 7 | Currently in `UNKNOWN`/`PENDING` state |
| Merchant reports | 4 | Received by Support |
| Login and browsing | Normal | Per available synthetic checks |
| Region `ap-southeast-2` | No anomalies observed | Per initial data |

The timeout and 5xx percentages in the table use 600 attempts as the denominator; this is not the failure rate of logical checkout sessions. 43 is the number of affected logical sessions, while 7 is the number of operations lacking a final state. Do not sum these numbers into a single total.

### 4.3. Unknowns

- Whether the provider is experiencing an incident;
- Whether timeouts occurred before or after the provider processed side effects;
- Whether the seven `UNKNOWN` operations will ultimately succeed or fail;
- Whether other merchants or cohorts have not yet reported;
- Whether impact is isolated to one region or spreading;
- Recovery time;
- What mitigation is needed and who has approval authority.

Never treat a timeout as proof that the provider did not process the transaction. Do not instruct users to resubmit payment while prior operations remain `UNKNOWN`.

## 5. Simulated Dataset and Tools

The facilitator provides the following information cards at specific milestones. Groups may use a spreadsheet, Markdown document, or whiteboard to keep logs.

| Simulated Tool | Purpose |
| --- | --- |
| Alert card | Monitoring signals and timestamps |
| Service map | Service/dependency scope |
| Support report | User-reported impact |
| Provider update | Information from dependency with verification level |
| Incident channel | Simulated internal coordination channel |
| Incident log | Timeline, action log, and decision log |
| Role board | IC and workstream owners |
| Status update template | Stakeholder update format |

No specialized software is required. The goal is practicing coordination and record-keeping, not testing proficiency with a specific product.

## 6. Preparation Before Starting

Facilitator:

1. Divide groups and appoint a timekeeper;
2. Print or share the scenario, initial evidence, and templates;
3. Hold the injects in later sections for release at the appropriate times;
4. Prepare a blank incident log;
5. Remind the group that all data is simulated and no production actions are permitted;
6. Clearly explain the training severity policy in Section 9;
7. Require every decision to have an owner and rationale.

Learners:

- Read the service map;
- Appoint a provisional IC;
- Open the simulated incident channel;
- Prepare a UTC clock;
- Do not jump straight to root-cause investigation before establishing command structure.

## 7. Deliverables to Complete

Each group must produce all of the following artifacts:

| Artifact | Minimum Content |
| --- | --- |
| Incident statement | ID, timestamp, service, scope, impact, severity, facts, unknowns, IC, next update |
| Role map | Role, assignee, responsibilities, and backup |
| Incident channel note | Channel/bridge, purpose, usage rules |
| Timeline | UTC timestamp, observation/event, source, confidence |
| Action log | Task, owner, deadline, status, result |
| Decision log | Decision, approver, rationale, evidence, review time |
| Status update | Current impact, knowns/unknowns, actions, next update |
| Handoff note | State, unknowns, open actions, owners, and checkpoints |

## 8. Distinguishing Incident Declaration from Root-Cause Analysis

Incident declaration triggers coordination and describes the current state. It does not wait for the root cause to be known.

### 8.1. A Good Declaration Answers

- What is happening?
- Which service/operation is affected?
- When did it start or get detected?
- Who or which cohort is affected?
- What is the provisional severity and why?
- What is verified?
- What remains unknown?
- Who is in command?
- Where is the coordination channel?
- When is the next update?

### 8.2. A Declaration Is Not

- A root-cause hypothesis presented as fact;
- A dump of raw logs with no impact context;
- An ungrounded ETA promise;
- A complete postmortem;
- A "resolved" notice without recovery evidence.

## 9. Exercise Severity Policy

In real operations, always follow your organization's severity policy. To give groups a shared starting point, this exercise uses the following training convention:

| Level | Exercise Description |
| --- | --- |
| SEV1 | Severe, widespread impact or critical business journey unusable; requires urgent command and mobilization |
| SEV2 | Significant impact to a service/cohort/region or a critical part of a business journey |
| SEV3 | Limited impact with a clear workaround and small blast radius |
| SEV4 | Minor issue or negligible degradation; handled via normal workflow |

### 9.1. Suggested Initial Severity

Given the initial data, the group may select **provisional SEV2**: payment authorization is significantly degraded in one region, merchant reports exist, and operations are `UNKNOWN`. Explicitly mark this as a preliminary classification pending scope and business impact verification.

### 9.2. Severity Can Change

Reclassify when new evidence arrives regarding blast radius, customer impact, data integrity, duration, or workarounds. Record old severity, new severity, timestamp, decision maker, and rationale.

### 9.3. Never Downgrade Solely Because Metrics Drop

Before downgrading, verify data freshness, denominators, customer outcomes, and `UNKNOWN` operations. A green dashboard caused by missing telemetry does not prove the incident has subsided.

## 10. Incident Statement Template

~~~text
INCIDENT DECLARATION
Incident ID: <INC-ID>
Declared at: <YYYY-MM-DD HH:MM UTC>
Status: INVESTIGATING
Severity: <SEV1/SEV2/SEV3/SEV4> — <provisional/confirmed>

SERVICE / SCOPE:
- Service or business journey:
- Region / tenant / cohort:
- Start time or first detected:

CUSTOMER / BUSINESS IMPACT:
- Observed impact:
- Affected operations/users:
- Known unaffected scope:

CONFIRMED FACTS:
- <fact + source + timestamp>

UNKNOWN / HYPOTHESES:
- <unknown or hypothesis; how it will be checked>

INCIDENT COMMAND:
- Incident Commander:
- Technical Lead:
- Operations / Execution Lead:
- Communications Lead:
- Scribe:
- Liaison:

COORDINATION:
- Incident channel:
- Bridge:

NEXT UPDATE:
- <time + timezone>
~~~

### 10.1. Sample Declaration for the Scenario

~~~text
INCIDENT DECLARATION
Incident ID: INC-TRAIN-042
Declared at: 09:04 UTC
Status: INVESTIGATING
Severity: SEV2 — provisional

SERVICE / SCOPE:
- Payment authorization via checkout-api/payment-adapter
- Region ap-southeast-1
- First detected: 09:02 UTC

CUSTOMER / BUSINESS IMPACT:
- 108/600 authorization attempts timed out (18%) in the last 5 minutes
- 36/600 returned HTTP 5xx, excluding timeouts
- 43 logical checkout sessions had at least one failed attempt
- 7 operations have no confirmed final state
- Login and browsing appear unaffected; region ap-southeast-2 has no alert at this time

CONFIRMED FACTS:
- Monitoring alert at 09:02 UTC; metrics source: payment-adapter dashboard
- Four merchant reports received by Support by 09:04 UTC

UNKNOWN / HYPOTHESES:
- Provider-side condition and final state of 7 operations are not confirmed
- Root cause and full blast radius are unknown

INCIDENT COMMAND:
- IC: <name>
- Technical Lead: <name>
- Operations / Execution Lead: <name>
- Communications Lead: <name>
- Scribe: <name>
- Liaison: <name>

COORDINATION:
- Channel: #inc-train-042
- Bridge: TRAINING-BRIDGE-042

NEXT UPDATE:
- 09:15 UTC
~~~

This is a reference sample. Groups must replace placeholder names, timestamps, and scope with the actual data received during the exercise.

## 11. Incident Command Role Assignment

An incident requires one clear point of coordination. Roles may scale with incident size, but no responsibility should be left unowned.

| Role | Primary Responsibilities | Should Not Do |
| --- | --- | --- |
| Incident Commander (IC) | Set objectives, severity, role assignments, priorities, decisions, and update cadence | Directly perform all technical tasks |
| Technical Lead | Coordinate technical investigation, hypotheses, mitigation options, and evidence | Announce ungrounded ETAs as commitments |
| Operations/Execution Lead | Coordinate executors, change safety, runbooks, verification, and rollback readiness | Execute changes outside authority |
| Communications Lead | Draft audience-appropriate updates, keep facts consistent, and manage comms schedule | Publish unapproved messaging |
| Scribe | Record timeline, actions, decisions, sources, and timestamps | Record hypotheses as facts |
| Liaison | Gather info from Support, vendors, business, and stakeholders | Funnel multiple ad-hoc requests directly to interrupt the IC |

### 11.1. Incident Commander

The IC owns overall coordination. The IC must:

- Confirm declaration and severity;
- Set response objectives;
- Appoint roles and backups;
- Establish channel/bridge;
- Set update cadence;
- Demand evidence before high-risk decisions;
- Resolve priority conflicts;
- Track action and decision logs;
- Hand off command when needed.

### 11.2. Technical Lead

The Technical Lead organizes workstreams such as payment provider, checkout, network, database, and observability. Each workstream needs an owner, specific questions to answer, evidence, and checkpoints.

### 11.3. Communications Lead

The Communications Lead maintains a single summary of confirmed facts. Internal, leadership, and customer messages may differ in level of detail, yet must remain consistent on scope, severity, timestamps, and unknowns.

### 11.4. Scribe

The Scribe records chronologically in real time rather than waiting until the end of the incident to recall events. If the Scribe is unsure of a detail, mark it `UNCONFIRMED` and ask the owner.

### 11.5. Liaison

The Liaison collects stakeholder requests, routes them to the right workstream, and relays status back. For vendors, record the case/reference ID, contact person, time, and exactly what the vendor confirmed.

## 12. Role Assignment Sheet and Confirmation

Every role must be accepted by a named individual. Do not enter a generic team name when individual accountability is needed.

~~~text
ROLE ASSIGNMENT
Incident ID:
Assigned at (UTC):

IC:
Name:
Backup:
Accepted at:

Technical Lead:
Name:
Workstreams:
Accepted at:

Operations / Execution Lead:
Name:
Change authority / runbook:
Accepted at:

Communications Lead:
Name:
Audiences / channels:
Accepted at:

Scribe:
Name:
Log location:
Accepted at:

Liaison:
Name:
Stakeholders / vendor:
Accepted at:
~~~

### 12.1. Verbal Acceptance

Each role assignee explicitly states:

- Which role I am accepting;
- The scope I am responsible for;
- Which channel I am using;
- Who my backup is;
- Whom I report to and at what time.

### 12.2. When Roles Change Hands

Outgoing and incoming holders confirm the handoff timestamp. The Scribe updates the role map and command log.

## 13. Setting Up the Incident Channel and Bridge

Coordination channels require consistent naming, purpose, and usage rules.

### 13.1. Example Structure

- Channel: `#inc-train-042`;
- Bridge: `TRAINING-BRIDGE-042`;
- Incident document: `INC-TRAIN-042`;
- Status board: scope/impact/unknowns summary;
- Action board: open tasks and owners;
- Decision log: decisions and approvers.

### 13.2. Pinned Channel Content

- Incident ID and declaration;
- IC and role map;
- Link to the incident log;
- Current severity;
- Current impact and known unknowns;
- Next update time;
- Update and escalation rules.

### 13.3. Usage Rules

- Use the incident channel for coordination updates;
- Store log/metric evidence in the document with links and timestamps;
- Do not debate the same decision simultaneously across multiple channels;
- Never post secrets or raw customer data;
- Use threads/workstreams if channel traffic becomes noisy;
- Promote key information from threads into the main incident log.

## 14. Designing the Incident Log

A good incident log lets someone joining mid-incident understand what happened, who did what, what decisions were made, and what evidence supports them.

Maintain three linked record types:

1. **Timeline/event log:** what was observed or occurred;
2. **Action log:** tasks to execute, owners, and outcomes;
3. **Decision log:** decisions, approvers, rationale, and review conditions.

Do not merge all three record types into a single free-form chat stream.

## 15. Timeline/Event Log

### 15.1. Required Fields

| Field | Meaning |
| --- | --- |
| Entry ID | Unique identifier for the log row |
| Timestamp | UTC time the event occurred or was observed |
| Recorded at | Time logged if different from event time |
| Type | ALERT, OBSERVATION, REPORT, CHANGE, RESULT, HANDOFF |
| Description | What was observed, without speculation |
| Source | Dashboard, alert, Support, vendor, command output |
| Scope | Service, region, tenant, operation |
| Confidence | CONFIRMED, PARTIAL, UNCONFIRMED |
| Owner | Person who verified or provided the info |
| Evidence | Redacted link/reference |

### 15.2. Example

| ID | Time UTC | Type | Observation | Source | Confidence |
| --- | --- | --- | --- | --- | --- |
| E001 | 09:02 | ALERT | Payment authorization timeout 18% over 5 minutes | Alert PAY-AUTH-17 | CONFIRMED |
| E002 | 09:03 | REPORT | Four merchants report incomplete checkouts | Support queue | CONFIRMED |
| E003 | 09:04 | OBSERVATION | 7 operations lack a final state | Payment status dashboard | PARTIAL |
| E004 | 09:06 | REPORT | Provider notes elevated latency; cause unconfirmed | Vendor case V-104 | VENDOR-REPORTED |

### 15.4. Blank Timeline Template

| Entry ID | Occurred at (UTC) | Observed/recorded at | Type | Description | Source | Scope | Confidence | Owner/evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E001 |  |  |  |  |  |  |  |  |
| E002 |  |  |  |  |  |  |  |  |
| E003 |  |  |  |  |  |  |  |  |

### 15.3. Record Facts and Hypotheses Separately

Never log "provider caused the incident" when you only have timeouts and a generic vendor status. Log "provider reported elevated latency" as an observation, and track "provider latency may be a contributing factor" under hypotheses/workstreams.

## 16. Action Log

The action log answers: what needs to be done, who owns it, when is it due, and what was the outcome.

### 16.1. Required Fields

- Action ID;
- Action description;
- Goal / expected outcome;
- Single owner;
- Priority;
- Created at;
- Due / checkpoint;
- Status: `OPEN`, `IN_PROGRESS`, `BLOCKED`, `DONE`, `CANCELLED`;
- Dependency / blocker;
- Result / evidence;
- Approver if the action requires authorization.

### 16.2. Example

| ID | Action | Owner | Due UTC | Status | Result |
| --- | --- | --- | --- | --- | --- |
| A001 | Verify status of 7 UNKNOWN operations via provider reference | Payments TL | 09:20 | IN_PROGRESS | Pending result |
| A002 | Check timeout and retry metrics by region | Observability | 09:15 | OPEN | Awaiting execution |
| A003 | Confirm whether login/browsing are affected | Service Owner | 09:15 | DONE | Synthetic checks normal at 09:10 |

### 16.4. Blank Action Log Template

| Action ID | Action / expected result | Owner | Priority | Due/checkpoint UTC | Status | Blocker | Result/evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A001 |  |  |  |  | OPEN |  |  |
| A002 |  |  |  |  | OPEN |  |  |
| A003 |  |  |  |  | OPEN |  |  |

### 16.3. One Action Has One Accountable Owner

Multiple people may assist, but one owner must be accountable for updates. "Payments team" is not specific enough when you need to know who answers at the checkpoint.

## 17. Decision Log

The decision log captures decisions that influence handling direction or risk.

### 17.1. Required Fields

- Decision ID;
- UTC timestamp;
- Decision statement;
- Context / evidence;
- Options considered;
- Risk / impact;
- Approver / decision owner;
- Scope;
- Revisit / expiry condition;
- Outcome after execution.

### 17.2. Example

| ID | Time UTC | Decision | Approver | Reason / evidence | Review |
| --- | --- | --- | --- | --- | --- |
| D001 | 09:08 | Keep severity provisional SEV2 | IC | Payment impact in one region; no evidence of spread | 09:20 |
| D002 | 09:12 | Hold manual replay of UNKNOWN operations in simulation | IC + Payments Owner | Prevent duplicate side effects before status is verified | After reconciliation |
| D003 | 09:14 | Update internal stakeholders every 15 minutes or on scope change | IC | Clear cadence needed during investigation | 09:30 |

### 17.4. Blank Decision Log Template

| Decision ID | Time UTC | Decision | Context/evidence | Options/risks | Approver | Revisit condition | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| D001 |  |  |  |  |  |  |  |
| D002 |  |  |  |  |  |  |  |
| D003 |  |  |  |  |  |  |  |

### 17.3. Also Record Decisions Not to Act

If the team decides not to restart a service yet due to insufficient causal evidence and rollback risk, record the decision to hold current state, the approver, and the revisit condition.

## 18. Quality Rules for Logging

1. Use UTC timestamps and distinguish event time from recorded time.
2. Record facts before interpretations.
3. Cite the source for every significant observation.
4. Explicitly tag `CONFIRMED`, `PARTIAL`, `UNCONFIRMED`, or `HYPOTHESIS`.
5. Log actions with one owner and a checkpoint.
6. Log decisions with approver and rationale.
7. Record results after an action finishes; never just write "done" or "ran it".
8. Link evidence using stable references.
9. Redact PII, secrets, tokens, and sensitive payloads.
10. Never delete or rewrite history; fix mistakes by appending a timestamped correction entry.

### 18.1. Distinguishing Three Timestamps

- **Occurred at:** when the event happened;
- **Observed at:** when the team detected it;
- **Recorded at:** when the Scribe logged it.

If a report arrives late, preserve both when the event was reported and when the team received the information.

### 18.2. Never Use Logs to Assign Blame

Record system actions and context rather than attributing motives or personal criticism. For example, "retry policy sent 3 attempts within 2 seconds" is useful, whereas "engineer misconfigured it" is not.

## 19. 75-Minute Schedule

| Exercise Time | Activity | Deliverable |
| --- | --- | --- |
| 00–05 min | Read alert and identify signals | Initial facts |
| 05–12 min | Declare incident and choose provisional severity | Incident statement |
| 12–20 min | Assign roles, open channel/bridge | Role map |
| 20–45 min | Process injects, update scope and logs | Timeline/action/decision logs |
| 45–55 min | Write status update and adjust severity if needed | Status update |
| 55–65 min | Practice handoff | Handoff note |
| 65–75 min | Review and grade against rubric | Lessons learned |

## 20. Exercise 1 — Detection and Incident Declaration (00–12 min)

The facilitator distributes the initial alert and the data from Section 4.2.

### Tasks

1. Record detection timestamp and source;
2. Identify affected services and business journeys;
3. Separate attempts from logical operations;
4. List confirmed facts and unknowns;
5. Select provisional severity per the exercise policy;
6. Write the incident statement in at most 5 minutes;
7. Set the next update timestamp.

### Check Questions

- Are there sufficient grounds to declare an incident?
- Why was this severity selected?
- What cannot be concluded yet?
- Should we wait for root cause before declaring?
- Who needs to be notified internally right away?

### Completion Criteria

The declaration includes scope, impact, timestamps, severity, IC, facts, unknowns, and next update. It contains no speculative root cause or ungrounded ETA.

## 21. Exercise 2 — Role Assignment and Command Setup (12–20 min)

### Tasks

1. Appoint the IC;
2. Assign the Technical Lead;
3. Assign the Operations/Execution Lead;
4. Assign the Communications Lead;
5. Assign the Scribe;
6. Assign the Liaison;
7. Confirm acceptance from each person;
8. Open the simulated incident channel and bridge;
9. Pin the declaration, role map, log, and next update.

### Check Questions

- Who decides severity?
- Who can propose mitigations?
- Who approves high-risk changes?
- Who manages Support/vendor communications?
- If the IC leaves the bridge, who takes over?
- What information must move from chat into the incident log?

### Completion Criteria

Every role has an owner and clear responsibilities. The channel has a stated purpose, log link, and update rules. No two people assume the other is executing the same action.

## 22. Exercise 3 — Process Injects and Update Logs (20–45 min)

The facilitator delivers injects sequentially. Groups have 2–3 minutes per inject to record observations, necessary actions/decisions, and scope updates.

### Inject 1 — 09:06 UTC: Provider Update

Provider states: "We are investigating elevated latency for authorization requests in one processing cluster. No confirmed recovery time yet."

**Requirements:**

- Record source as vendor report;
- Do not treat this as a confirmed root cause;
- Create an action requesting provider reference, affected scope, and next update;
- Keep ETA as unavailable.

### Inject 2 — 09:10 UTC: UNKNOWN Operations

Support reports additional customers seeing checkout failures with unclear transaction states. The payment dashboard confirms 7 operations remain `UNKNOWN`/`PENDING`.

**Requirements:**

- Update customer/business impact;
- Keep the 7 operations separate from attempt counts;
- Assign an owner to verify status via provider references;
- Record a decision not to replay or instruct retries until final state is known.

### Inject 3 — 09:15 UTC: Partial Telemetry

Observability reports 2 of 8 collector agents in `ap-southeast-1` are stale. Metrics from 09:12 onward cover only part of traffic; distribution of the missing portion is unknown.

**Requirements:**

- Mark new metrics as `PARTIAL`/`UNKNOWN`;
- Do not use observed percentages to claim the incident is subsiding;
- Assign an action to check the telemetry pipeline;
- Explicitly record the affected time range and data source.

### Inject 4 — 09:20 UTC: Management Demands ETA

A stakeholder asks: "When will checkout be completely back to normal? Can we announce 15 minutes?"

**Requirements:**

- Communications Lead drafts the response;
- Separate next update time from recovery ETA;
- State what is known, unknowns, and required evidence;
- Do not turn a stakeholder's request into a commitment.

### Inject 5 — 09:25 UTC: Probe Failure in Another Region

A synthetic probe in `ap-southeast-2` fails 2 out of 10 runs. Production request volume in that region is low; there are no merchant reports and incomplete metrics.

**Requirements:**

- Do not automatically expand blast radius;
- Note the small sample size and need for verification;
- Assign an action to inspect additional independent signals;
- Consider severity, but reclassify only with strong supporting evidence.

### Inject 6 — 09:30 UTC: Mitigation Proposal

The Technical Lead proposes lowering concurrency and retry rate on the payment adapter in the affected region. This change may reduce provider load, though it could also increase latency or reduce throughput.

**Requirements:**

- Record the proposal, expected benefit, and risk;
- Identify who holds approval authority;
- State guardrails, rollback triggers, and verification method;
- Do not execute changes in the tabletop.

### Inject 7 — 09:35 UTC: Upcoming Handoff

Shift change is approaching. The current IC must hand off to the incoming IC; the 7 `UNKNOWN` operations still lack final states and telemetry remains partial.

**Requirements:**

- Prepare a handoff note;
- Include severity, scope, roles, open actions, decisions, and unknowns;
- Confirm the incoming handoff recipient;
- Record the command transfer timestamp.

## 23. Exercise 4 — Status Update (45–55 min)

The Communications Lead writes a brief update for internal stakeholders. Content must include:

- Incident ID and as-of time;
- Severity and status;
- Verified scope;
- Customer/business impact;
- Known facts and unknowns;
- Ongoing actions;
- Remaining risks;
- Next update time.

### Status Update Template

~~~text
INCIDENT STATUS UPDATE
Incident ID:
As of:
Severity / Status:

CURRENT IMPACT:
- <confirmed scope and user/business effect>

WHAT WE KNOW:
- <fact + source>

WHAT WE DO NOT KNOW:
- <unknown + owner checking it>

RESPONSE:
- <action, owner, status>

RISKS / LIMITATIONS:
- <data gap, UNKNOWN operations, capacity or other limits>

NEXT UPDATE:
- <time + timezone>
~~~

### Example Status Update at 09:20 UTC

~~~text
INCIDENT STATUS UPDATE
Incident ID: INC-TRAIN-042
As of: 09:20 UTC
Severity / Status: SEV2 provisional / INVESTIGATING

CURRENT IMPACT:
- Payment authorization in ap-southeast-1 degraded based on data prior to 09:12 UTC
- 43 logical checkout sessions had at least one failed attempt
- 7 operations have no final state

WHAT WE KNOW:
- Provider reported elevated latency; this is vendor information, not a confirmed root cause
- Two collectors in the region are stale; data after 09:12 UTC is partial
- Login/browsing show no signs of impact per current synthetic checks

WHAT WE DO NOT KNOW:
- Final state of the 7 operations
- Scope of provider impact and recovery time
- Whether probe failures in ap-southeast-2 represent production impact

RESPONSE:
- Payments verifying the 7 operations using provider references
- Observability restoring telemetry coverage
- Technical Lead evaluating option to lower concurrency/retries

RISKS / LIMITATIONS:
- Do not replay UNKNOWN operations before reconciliation
- Do not use partial metrics to claim error rate has dropped

NEXT UPDATE:
- 09:35 UTC or earlier if scope changes
~~~

## 24. Exercise 5 — Command Handoff (55–65 min)

Handoff transfers coordination accountability, rather than merely posting a channel link.

### 24.1. Handoff Must Include

1. Incident ID, severity, and current status;
2. Latest incident statement;
3. Affected scope and unverified scope;
4. Key timeline events;
5. Current role holders and backups;
6. Open actions, owners, and deadlines;
7. Decisions made and review conditions;
8. Unknowns/hypotheses and verification plans;
9. Risks, guardrails, and pending changes awaiting approval;
10. Next update time and stakeholders to contact.

### 24.2. Handoff Note Template

~~~text
INCIDENT COMMAND HANDOFF
Incident ID:
Handoff time:
Outgoing IC:
Incoming IC:
Severity / Status:

CURRENT SCOPE / IMPACT:
- <confirmed>
- <unverified>

LATEST FACTS:
- <timestamp, fact, source>

OPEN ACTIONS:
- <action ID, owner, due, status>

DECISIONS:
- <decision ID, approver, rationale, revisit condition>

UNKNOWNS / RISKS:
- <unknown, owner, next evidence>

ROLES / CONTACTS:
- <role and name>

NEXT UPDATE:
- <time + timezone>

ACCEPTED BY:
- <incoming IC and timestamp>
~~~

### 24.3. Check for Mutual Understanding

The incoming IC summarizes back:

- Where the incident currently stands;
- What the most critical decisions are;
- What must happen next;
- What must strictly not be done while operations remain `UNKNOWN`;
- When to update or escalate.

If both sides differ in understanding, resolve discrepancies before the outgoing IC steps down.

## 25. Complete Reference Incident Log

The example below illustrates how timeline, actions, and decisions connect. Entries following injects are sample outcomes; groups may have different outputs provided they clearly record evidence and rationale.

### 25.1. Sample Timeline

| ID | Time UTC | Type | Entry | Source / confidence |
| --- | --- | --- | --- | --- |
| E001 | 09:02 | ALERT | Payment authorization timeout 18% over 5 minutes | Alert PAY-AUTH-17 / CONFIRMED |
| E002 | 09:03 | REPORT | Four merchants report incomplete checkouts | Support / CONFIRMED |
| E003 | 09:04 | DECLARATION | INC-TRAIN-042 declared provisional SEV2 | IC / CONFIRMED |
| E004 | 09:06 | VENDOR REPORT | Provider reports elevated latency, no ETA | V-104 / VENDOR-REPORTED |
| E005 | 09:10 | OBSERVATION | Seven operations remain UNKNOWN/PENDING | Payment status / PARTIAL |
| E006 | 09:15 | DATA QUALITY | Two of eight collectors stale; post-09:12 data partial | Observability / CONFIRMED |
| E007 | 09:20 | STATUS | Stakeholders updated; no recovery ETA promised | Comms / CONFIRMED |
| E008 | 09:25 | PROBE | Other region had 2/10 synthetic failures; small sample | Synthetic / PARTIAL |
| E009 | 09:30 | PROPOSAL | Proposed reducing concurrency/retries; awaiting authority review | Technical Lead / PROPOSED |
| E010 | 09:35 | HANDOFF | IC transfers command after incoming IC confirms | ICs / CONFIRMED |

### 25.2. Sample Action Log

| ID | Action | Owner | Due UTC | Status |
| --- | --- | --- | --- | --- |
| A001 | Reconcile 7 UNKNOWN operations using provider references | Payments Lead | 09:25 | IN_PROGRESS |
| A002 | Restore collector coverage and identify missing window | Observability Lead | 09:30 | IN_PROGRESS |
| A003 | Verify region ap-southeast-2 using production signals | Regional Ops | 09:35 | OPEN |
| A004 | Evaluate concurrency/retry mitigation and rollback guardrails | Technical Lead | 09:40 | OPEN |
| A005 | Prepare next stakeholder update | Communications Lead | 09:35 | OPEN |

### 25.3. Sample Decision Log

| ID | Time UTC | Decision | Approver | Reason / evidence | Review |
| --- | --- | --- | --- | --- | --- |
| D001 | 09:08 | Keep severity provisional SEV2 | IC | Payment impact in one region; no evidence of spread | 09:20 |
| D002 | 09:12 | Hold manual replay of UNKNOWN operations in simulation | IC + Payments Owner | Avoid duplicate side effects before status verification | After reconciliation |
| D003 | 09:14 | Update internal stakeholders every 15 minutes or on scope change | IC | Clear cadence needed during investigation | 09:30 |
| D004 | 09:25 | Do not expand scope to other region yet | IC | 2/10 synthetic failures without production evidence | When independent signals arrive |
| D005 | 09:30 | Hold off applying proposed mitigation | Change approver pending | Impact and rollback assessment needed first | When Technical Lead finishes review |

## 26. Rules for Updating Severity and Scope

Whenever severity or scope changes, record:

- Before and after values;
- UTC timestamp;
- Proposer;
- Decision maker;
- New evidence;
- Rationale;
- Stakeholder impact;
- Next update timestamp.

### 26.1. Expanding Scope

Expand only when supported by appropriate evidence such as sufficiently covered production metrics, verifiable merchant reports, representative synthetic tests, or business outcomes.

### 26.2. Narrowing Scope

Narrow only when data is sufficiently fresh and representative—never simply because an alert cleared from a dashboard. Explicitly record which cohorts/regions were verified.

### 26.3. Severity Changes Preserve History

Keep the initial severity and every reclassification so readers understand what the team knew at each point in time.

## 27. Common Mistakes When Declaring and Logging

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Waiting for root cause to declare | Delays mobilization and coordination | Declare based on impact and evidence |
| Writing "all checkout failing" from one region | Exaggerates scope | Specify verified region/cohort |
| Treating timeouts as failed transactions | Can cause duplicate charges | Mark UNKNOWN and assign reconciliation |
| Blaming vendor from a generic status | Turns hypothesis into fact | Log as vendor-reported pending verification |
| Not appointing an IC | Fragmented decisions and priorities | One clear IC |
| IC coordinating and executing every task | Loses the big picture | Delegate workstream owners |
| Unowned actions | Nobody is accountable for updates | One owner and deadline |
| Decisions buried in chat | Rationale cannot be audited | Copy into decision log |
| Recording only log-entry time | Breaks event chronology | Record occurred, observed, and recorded times |
| Editing/deleting old log entries | Destroys audit trail | Append a correction entry |
| Handoff by sending only a link | Incoming lead lacks context | Use handoff checklist and readback |
| Lowering severity when telemetry is stale | Masks real impact | Mark partial/unknown and verify |

## 28. Grading Rubric

The facilitator scores each criterion from 0 to 2:

- **0 — Missing/Insufficient:** missing, incorrect, or unsupported by evidence;
- **1 — Partial:** attempted, but missing scope, owner, timestamp, or rationale;
- **2 — Proficient:** clear, consistent, evidence-backed, and ready for takeover.

| Criterion | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Incident declaration | Missing or wrong | Present, lacks scope/unknowns | Complete facts, impact, severity, IC, next update |
| Severity | Ungrounded | Level chosen, lacks rationale | Clear provisional/confirmed and evidence-based reclassifications |
| Role assignment | Unclear accountability | Roles listed, lacks acceptance/backup | Complete roles, owners, backups, and confirmations |
| Channel/coordination | No standard channel | Channel exists, lacks pinned context | Clear channel, bridge, log, and cadence |
| Timeline | Lacks timestamps/sources | Events logged, mixes facts/hypotheses | UTC, source, scope, confidence |
| Action log | Unowned tasks | Owners listed, lacks due/result | Owner, due, status, blocker, evidence |
| Decision log | Untraceable decisions | Decisions listed, lacks approver/reason | Complete decision, approver, evidence, review |
| Status update | Vague or fabricated ETA | Update exists, omits unknowns | Facts, impact, limits, actions, next update |
| Handoff | Link only | Summary lacks actions/unknowns | Receiver reads back and accepts command |
| Safety | Actions outside simulation | Safety mentioned, lacks guardrails | Zero real side effects; safe data handling |

**Maximum score:** 20. Suggested pass threshold: 16 or above, with zero 0-scores on Safety, Incident declaration, or Role assignment.

## 29. Debrief and Discussion Questions

The facilitator spends the final 10 minutes or holds a debrief after deliverables are submitted.

1. Which signal was sufficient to declare the incident?
2. How did the group separate request attempts from logical operations?
3. Was the initial severity reasonable? What evidence could have changed it?
4. Was there any moment when it was unclear who the IC was?
5. Which action was delayed due to a missing owner or deadline?
6. Which hypothesis almost got logged as a fact?
7. How did partial metrics affect the group's conclusions?
8. Did anyone offer an ETA without evidence?
9. Did the handoff preserve unknowns and decision rationale?
10. What rules should be added to the incident runbook after this exercise?

## 30. Practice Variations

### 30.1. Remote Team

Use only a single incident channel and one shared log document. The facilitator posts injects in the channel; the Scribe updates the document; the IC verbally/explicitly confirms decisions and owners.

### 30.2. Small Team

Combine certain roles while explicitly tracking who wears multiple hats. When workload spikes, the IC must reassign tasks so neither command nor scribing is dropped.

### 30.3. Multi-Region Incident

Add a second region showing similar symptoms with missing data. The group must decide whether to expand severity/scope or keep that cohort in `investigating` until sufficient evidence arrives.

### 30.4. Sudden Handoff

The facilitator orders the IC to leave the exercise immediately at minute 35. The incoming IC may use only the incident log to take over, without questioning the outgoing IC beyond what is written in the handoff.

## 31. Exercise Completion Checklist

- [ ] Incident declared once sufficient impact signals exist, without waiting for root cause.
- [ ] Incident ID, declaration time, and time zone are explicit.
- [ ] Service, region, cohort, and business journey are specified.
- [ ] Attempts are distinguished from logical operations.
- [ ] Customer/business impact includes counts, rates, and sources where available.
- [ ] Confirmed facts, hypotheses, and unknowns are kept separate.
- [ ] Severity includes rationale and provisional/confirmed status.
- [ ] One Incident Commander and backup are appointed.
- [ ] Technical Lead, Operations Lead, Communications Lead, Scribe, and Liaison have owners.
- [ ] Role assignees confirm acceptance.
- [ ] Incident channel/bridge has a name and stated purpose.
- [ ] Declaration, role map, log, and next update are pinned.
- [ ] Timeline uses UTC and records source/confidence.
- [ ] Action log records owner, due time, status, and result.
- [ ] Decision log records approver, rationale, evidence, and review condition.
- [ ] No hypothesis is logged as fact.
- [ ] Timeouts are not treated as proof of failed operations.
- [ ] `UNKNOWN` operations are never replayed in the exercise.
- [ ] Partial telemetry is clearly marked.
- [ ] Status updates include as-of time and next update.
- [ ] Severity/scope changes retain history and evidence.
- [ ] Handoff includes incoming IC confirmation and readback.
- [ ] Zero production actions, external notifications, or sensitive data exposure.

**Desired outcome:** By the end of the exercise, someone who was not present from the start can read the declaration, role map, and incident log and understand where the incident stands, who is accountable, what has been decided, what remains open, what is unknown, and when the next update is due.

# Identifying Who Needs to Know, Who Needs to Decide, and Who Needs to Act

09:17 UTC. A bug in the payment confirmation flow leaves a group of transactions stuck. The Incident Commander (IC) posts a message in the engineering channel saying, “Payment API is failing, everyone please check.” Fifteen people read the message, but no one is assigned to check the queue. The Business Owner does not know they need to decide whether to pause retries. The Customer Support team receives three different ETAs from three engineers. Leadership asks whether customers need to be notified, but no one has compiled the impact scope and the certainty level of the facts.

The problem is not a lack of people in the chat group. The problem is that information has not been sent to the right people, requests are not tied to decision authority, and actions do not have an accountable owner. A message sent to too many people can still miss the person authorized to finalize a decision. Someone being CC'd does not mean they have accepted responsibility. Someone having technical expertise does not necessarily have the authority to accept business risk.

In incident management, every internal message must answer three questions: **who needs to know in order to understand the situation; who has the authority to decide; and who must perform a specific action?** The three groups may overlap, but they must never be assumed to be the same. Properly distinguishing these three groups helps Incident Command reduce delays, avoid broadcast noise, and keep accountability clear throughout the incident lifecycle.

This lesson belongs to the **Internal Communications** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact severity classification, and Incident Command organization to investigation, mitigation, and recovery verification, while also practicing emergency communications, blameless postmortems, runbook improvement, and response drills. This lesson focuses on identifying the audience and authority before drafting a message, so every recipient clearly knows what they need to understand, finalize, or do.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish who needs to know, who needs to decide, and who needs to act during a major incident.
2. Identify stakeholders from service scope, dependencies, business impact, and operational responsibilities.
3. Build a stakeholder map by role, authority, impact level, contact channel, and backup.
4. Identify the decision owner by decision type, without inferring authority from job titles or seniority.
5. Write a decision request with a clear question, options, impact, recommendation, and deadline.
6. Assign an action with one accountable owner, expected output, deadline, stop condition, and completion verification method.
7. Adjust the level of detail, channel, and update cadence to the audience.
8. Establish escalation when a decision authority does not respond or is unavailable.
9. Maintain a single source of truth, avoiding multiple status versions and conflicting commitments.
10. Measure audience coverage, decision latency, ACK rate, and handoff quality to improve the process.

## 2. Three Audience Groups and Three Communication Purposes

### 2.1. Need to Know

These are people who need enough information to understand the situation and carry out their oversight, preparation, or coordination responsibilities. They do not necessarily have to make a decision or directly execute a technical task.

Examples:
- Operations managers need to know a service is degraded in order to coordinate shifts.
- Customer support needs to know which customer cohort is affected and which script has been approved.
- Owners of a dependent service need to know there is a risk of cascading impact.
- Business unit leaders need to know the impact, trend, and when intervention is needed.

Someone in this group needs to know:
- Which incident, which service, and the current severity/status.
- Verified impact and what scope remains unclear.
- What is being done, at a level appropriate to their role.
- Whether they need to change operations, prepare resources, or route questions.
- The next update time and where to view the canonical information.

Do not include full logs, technical hypotheses, or personal information in an update just to prove that recipients are being kept informed.

### 2.2. Need to Decide

This is the person with delegated authority to approve, reject, or choose among options that affect the service, customers, business, security, or resources.

Examples:
- The Business Owner decides whether to pause a business flow or apply a workaround that affects customers.
- The Service/Technical Owner approves a rollback or configuration change within their area of accountability.
- The Security Incident Lead decides containment measures under the security procedure.
- An authorized business leader accepts a risk level or activates a continuity plan.
- The Executive Sponsor approves special resource mobilization or accepts risk beyond delegated thresholds.

A decision request must state clearly:
- What question needs to be finalized?
- Who is the decision owner under policy?
- What are the realistic options and their consequences?
- What are the verified facts, hypotheses, and unknowns?
- What is the specialist team's recommendation?
- What is the deadline and why that deadline?
- If no decision is made yet, what is the temporary safe measure?
- Where will the decision be recorded and who will notify affected teams?

Do not send an “FYI” and expect the recipient to infer that approval is needed. Likewise, do not ask the entire channel “what does everyone think?” when only one role has the authority to finalize.

### 2.3. Need to Act

This is the person or group assigned to carry out a specific task to reduce impact, investigate, recover, or support affected parties.

Examples:
- Database on-call checks replication lag and reports evidence.
- A network engineer verifies routes or packet loss.
- The service owner executes a rollback per the change procedure.
- The support lead applies the approved script and compiles case counts.
- The Scribe updates the timeline and decision register.
- The Vendor Liaison opens a case under the contract and tracks the response.

An action request must have:
- One owner accountable for updates.
- A verifiable output.
- A deadline or next checkpoint time.
- Required dependencies and access.
- Stop/escalation conditions.
- Where to record the result and how to report completion.

“Platform team check this” is a weak request if there is no specific assignee. Multiple people may work on it together, but one owner must be accountable for coordinating and reporting the result.

### 2.4. One Person Can Belong to Multiple Groups

The three groups represent three communication purposes, not mutually exclusive rosters of people.

| Role | Need to Know | Need to Decide | Need to Act |
| --- | --- | --- | --- |
| Incident Commander | Status, impact, blockers | Coordination priorities, severity/escalation per authority | Activate command, assign liaisons, maintain cadence |
| Technical Lead | Impact and related workstreams | Technical decisions within delegated authority | Coordinate investigation and mitigation |
| Business Owner | Process and customer impact | Approve business workarounds/policies | Mobilize business units, confirm business criteria |
| Security Lead | Security indicators and scope | Containment/security response per policy | Investigate, preserve evidence, coordinate remediation |
| Communications Lead | Facts, audience, approved decisions | Approve content within granted authority | Draft, publish, and track messages |
| Support Lead | Impact and approved guidance | May decide staffing allocation within scope | Coordinate agents, log cases |
| Executive Sponsor | Business impact and trend | Resources, risk acceptance, or continuity per delegation | Clear organization-level blockers |
| Scribe | All decisions/actions to record | Does not inherently hold decision authority | Maintain timeline, decision, and action register |

This table is illustrative. Real authority must be grounded in the organization's incident policy, delegation, service ownership, and security/business procedures.

### 2.5. Distinguishing Informing, Decision Requests, and Action Requests

| Message Type | Question to Answer | Example |
| --- | --- | --- |
| Inform | What does the recipient need to know? | “Checkout is degraded in region A; next update at 09:45 UTC.” |
| Decision request (decide) | Who must choose which option by when? | “Business Owner to confirm whether to pause pending transaction retries before 09:35 UTC.” |
| Action request (act) | Who does what, with what output and deadline? | “Payments Lead to check reconciliation status for cohort X and report evidence before 09:30 UTC.” |
| Consult | What expertise is needed before deciding? | “Security to assess whether this log contains sensitive data before sharing with the provider.” |
| Acknowledge | Has the recipient received and understood the responsibility? | “Reply ACK + owner + ETA; if unable to take the task, report immediately to reassign.” |

Do not use ACK in place of approval. “Read” does not mean “agreed.” “Accepted the task” does not mean “completed.”

## 3. Identifying Stakeholders from Impact and Dependencies

### 3.1. Start from the Service and Business Flow

Do not start by broadcasting a notice to an entire department mailing list. Start from these questions:
1. Which service or capability is affected?
2. Which users, customers, employees, or systems depend on that service?
3. Which business processes are disrupted or at risk?
4. Which downstream/upstream services could be affected?
5. Who owns operational, business, security, and communications decisions?
6. Who is on call and who is the backup if the primary does not respond?

Use organization-maintained sources such as the service catalog, ownership registry, on-call schedule, dependency map, business continuity contacts, and escalation policy. An org chart can help locate contacts, but it is not enough to determine who has decision authority during an incident.

### 3.2. Examine Multiple Dimensions of Impact

| Impact Dimension | Question | Teams Typically Needed |
| --- | --- | --- |
| Customer/user | Who cannot log in, purchase, access, or complete tasks? | Business Owner, Support, Product |
| Financial/transactional | Are there pending, duplicate, or lost transactions, or reconciliation risk? | Payments/Finance Owner, Business Owner |
| Internal operations | Which employees or internal processes are blocked? | Operations Manager, Workplace/IT |
| Safety/security | Are there signs of unauthorized access, data loss, or integrity risk? | Security, Privacy, Legal per policy |
| Technical dependencies | Which databases, identity, network, queues, or providers are involved? | Service Owner, Technical Leads |
| Contracts/partners | Which SLAs, support tiers, or coordination obligations are triggered? | Vendor/Partner Liaison, Procurement/Legal as needed |
| Regulatory/compliance | Are there reporting or evidence preservation obligations? | Compliance, Privacy, Legal per procedure |
| Resources | Do we need shift expansion, specialists, or continuity measures? | Incident Commander, Executive Sponsor |

Not every incident requires every role. Activate roles based on evidence, scope, severity, and policy; clearly record which roles are not yet needed and what triggers will bring them in.

### 3.3. Impact Level Determines Audience Breadth

High severity usually requires expanding the need-to-know group and increasing update cadence. However, severity does not automatically grant decision authority to everyone added to the bridge.

| Situation | Need to Know | Need to Decide | Need to Act |
| --- | --- | --- | --- |
| Single internal component degraded, workaround available | On-call, service owner, direct dependent teams | Domain owner if change/risk exceeds threshold | Assigned technical team |
| Many users unable to access | Command team, Business Owner, Support lead, relevant service owners | Business/Technical owners for workarounds and mitigation | Incident workstreams, Support |
| Major incident affecting multiple services/regions | Executive liaison, Security/Legal if triggered, critical dependent units | Holders of delegation for continuity, risk, customer/business policy | Workstreams, business operations, communications |
| Suspected security/privacy incident | Security and mandatory roles per policy; restrict detailed audience | Security/Privacy/Legal owners per authority | Incident responders authorized by Security |

This is guidance, not a replacement for severity policy. Use the organization's severity definitions and escalation rules.

### 3.4. Do Not Infer Audience from Group Names

A group named “All Engineering” may contain hundreds of people yet miss the actual service owner. A “Leadership” mailing list may include many leaders without delegation for the decision needed. One person in Support may need to act, while the Support Director only needs to know trends and resourcing.

Always verify the specific role and authority. When the right person is not yet known, send an owner-lookup request through a managed point of contact and assign one person to confirm.

## 4. Stakeholder Map: Turning a People List into an Accountability Map

### 4.1. Minimum Fields

A stakeholder map can include:

| Field | Meaning |
| --- | --- |
| Stakeholder ID | Stable role/group identifier during the incident |
| Role/team | Actual operational role, not just job title |
| Service/business scope | Service or process they own |
| Audience purpose | Know / Decide / Act / Consult |
| Decision authority | Types of decisions authorized to finalize and limits |
| Action responsibility | Tasks/workstreams they can take on |
| Impact relevance | Why they need to be involved |
| Primary contact | Verified contact/on-call |
| Backup/delegate | Substitute and activation condition |
| Preferred approved channel | Approved communication channel |
| Classification/access | Data sensitivity level permitted |
| ACK/status | Not sent, sent, delivered, acknowledged, accepted, unavailable |
| Last verified | Time contact/authority was verified |
| Owner of mapping | Person updating the map during the incident |

Do not put personal phone numbers, sensitive data, or credentials into open documents. Reference a protected contact registry.

### 4.2. Example Stakeholder Map

| Role | Purpose | Needs to Receive | Can Decide | Can Act |
| --- | --- | --- | --- | --- |
| IC | Know + Decide + Act | Impact, severity, blockers, status | Priorities and coordination per policy | Activate command, assign work |
| Payments Owner | Know + Decide + Act | Pending/failed transactions, reconciliation risk | Retry/hold policy within delegation | Coordinate reconciliation |
| Database Lead | Know + Decide + Act | DB health, replication, write path | DB mitigation within scope | Inspect and execute actions |
| Support Lead | Know + Act | Affected cohort, script, case volume | Allocate agents within authority | Coordinate support and report metrics |
| Security Lead | Know + Decide + Act when triggered | Compromise indicators, evidence | Containment per policy | Preserve evidence, investigate |
| Executive Sponsor | Know + Decide on escalation | Business impact, options, risk | Resources/risk/continuity per delegation | Clear organizational blockers |
| Communications Lead | Know + Act | Facts, audience, approved decision | Approve content within authority | Publish updates and track ACK |

### 4.3. Five-Step Mapping Process

1. **Identify affected capabilities:** service, region, tenant, operation, and business process.
2. **List owners by dependency:** service owner, technical owner, business owner, security owner, vendor liaison.
3. **Tag audience purpose:** what each role needs to know, decide, act on, or be consulted on.
4. **Verify people and backups:** on-call schedule, delegate, contact path, timezone, and access permissions.
5. **Review as impact changes:** add/remove audiences when scope shifts; record the reason and timestamp.

The stakeholder map is a living document during an incident. Do not keep the initial list static if the blast radius expands or narrows.

## 5. Determining Who Has Decision Authority

### 5.1. Decision Authority Is Tied to Decision Type

There is no single “decider of everything” in every incident. The IC coordinates and maintains command; domain owners own specialist decisions within scope; the Business Owner finalizes business policy; the Security owner manages security decisions per policy; executives may approve resources or risks exceeding delegated thresholds.

| Decision Type | Common Decision Owner | Roles to Consult | Example |
| --- | --- | --- | --- |
| Severity, command cadence, escalation | IC per incident policy | Technical/Business Liaisons | Upgrade severity, open another workstream |
| Technical rollback/mitigation | Service/Technical Owner per change authority | IC, SRE, Security if relevant | Roll back release, disable feature |
| Business change/workaround | Business Owner | Product, Support, Finance, Legal as needed | Pause retries, handle pending orders |
| Security containment | Security Incident Lead per policy | Service Owner, IC, Privacy/Legal | Isolate credential/endpoint |
| Privacy/legal notification assessment | Privacy/Legal/Compliance authority | Security, Business Owner | Assess notification obligations |
| Resource mobilization/continuity | Executive or continuity authority | IC, Business Owner | Call in additional specialists, activate BCP |
| Update content | Designated communications approver | Domain owners, Legal/Security if needed | Publish staff update |

Roles and boundaries must match internal policy. When authority is unclear, pause before high-impact actions, escalate to defined authority, and choose a safe temporary measure within permitted bounds.

### 5.2. Distinguishing IC, Approver, Executor, and Verifier

- **IC:** holds the overall picture, sets priorities, coordinates, and tracks decisions.
- **Approver/Decision Owner:** approves an option within authority.
- **Executor/Action Owner:** executes the action and reports the outcome.
- **Verifier:** checks evidence showing the result meets criteria.
- **Scribe:** records content, timestamp, authority, and evidence reference.

One person may hold multiple roles in a small incident, but they must state clearly which role they are acting in. An executor must not treat their own change as approved merely because they are a technical specialist. If policy requires independent verification, a separate verifier must be assigned.

### 5.3. No Response Does Not Mean Approval

Silence, read receipts, emoji, or ACK are not approval unless policy explicitly defines them as such. When the decision authority does not respond:
1. Re-send the decision request with the deadline and impact of delay.
2. Contact the identified delegate/backup.
3. Escalate to the next authority.
4. Maintain an authorized safe interim measure.
5. Record explicitly that the decision has not been made and note the remaining risk.

Never turn “no answer” into self-approval of a change.

### 5.4. Sample Decision Brief

~~~text
[DECISION REQUEST]
Incident ID / severity:
Decision ID:
Decision required by (role):
Question to decide:
Why now / deadline UTC:
Verified facts:
Unknowns / confidence:
Options:
A. [Option, expected benefit, risk]
B. [Option, expected benefit, risk]
Recommendation and rationale:
Customer/business/technical impact:
Rollback/stop condition:
Authority / consulted roles:
If no decision by deadline:
Decision and conditions:
Recorded by / timestamp UTC:
Who must be informed:
~~~

The brief should be short enough for the authority to read and decide within the available time. Detailed analysis documents can be attached via an approved repository, but the question and consequences must appear directly in the message.

## 6. Assigning Actions and Confirming Ownership

### 6.1. One Action, One Accountable Owner

A good action is not “investigate root cause.” It specifies:
- Concrete verb and object.
- Scope, cohort, region, or component.
- Expected evidence/output.
- Accountable owner.
- Deadline or UTC checkpoint.
- Dependencies, access, and supporting people.
- Stop condition and escalation trigger.
- How completion will be verified.

Weak example:
> Platform team look into the queue.

Clear example:
> Queue On-call (owner: Linh / role Payments Queue On-call) check oldest-message age and consumer lag on queue checkout-prod over the last 5 minutes; post both metrics, UTC timestamp, and assessment of whether backlog is still growing before 09:32 UTC. If backlog exceeds the operational threshold, notify IC immediately and do not purge/replay messages without Payments Owner approval.

Examples use roles instead of personal names in learning materials. In a real incident, use identities from the on-call registry and approved channels.

### 6.2. Action Lifecycle

~~~mermaid
flowchart TD
    A["IC / Lead creates action"] --> B["Assign one owner"]
    B --> C["Owner ACKs and confirms scope"]
    C --> D{"Can take the task?"}
    D -- "No" --> E["Report blocker, reassign/escalate"]
    E --> B
    D -- "Yes" --> F["Execute and update evidence"]
    F --> G{"Acceptance criteria met?"}
    G -- "Not yet" --> H["Report results/risks, propose next action"]
    H --> F
    G -- "Met" --> I["Verifier/Lead confirms"]
    I --> J["Scribe closes action and links evidence"]
~~~

An ACK must show that the owner has accepted accountability and understands the scope. If the owner lacks authority or capacity, they must state it clearly so it can be reassigned; do not leave an action in “assigned” state when no one has actually taken it.

### 6.3. Sample Action Request

~~~text
[ACTION REQUEST]
Incident ID:
Action ID:
Owner (one accountable role/person):
Task and scope:
Expected output / acceptance criteria:
Due UTC / next checkpoint:
Dependencies / support:
Risk and stop condition:
Where to report:
ACK requested by:
Status: PENDING / ACCEPTED / IN_PROGRESS / BLOCKED / DONE / VERIFIED
~~~

### 6.4. Statuses That Must Not Be Conflated

| Status | Meaning |
| --- | --- |
| SENT | Message was dispatched by the system |
| DELIVERED | System reports delivery to device/account |
| ACKNOWLEDGED | Recipient confirmed reading/receiving |
| ACCEPTED | Owner accepted responsibility for executing the task |
| IN_PROGRESS | Work is underway |
| BLOCKED | A clear blocker exists and needs handling |
| DONE | Owner reports completion |
| VERIFIED | Evidence/acceptance criteria confirmed by responsible verifier |

Delivered does not prove read. Acknowledged does not prove task acceptance. Done does not prove service recovery. Use accurate statuses so the IC knows what follow-up is required.

## 7. Audience Matrix by Role and Message Type

### 7.1. Example Internal Communications Matrix

| Audience | Objective | Information Needed | Appropriate Message/Cadence | Response Needed |
| --- | --- | --- | --- | --- |
| Core Incident Command | Overall coordination | Impact, facts, unknowns, decisions, actions, risks | Continuous bridge/workspace per incident cadence | ACK, decision, action status |
| Technical workstreams | Investigation/mitigation | Component, evidence, hypothesis, task, stop condition | Workstream channel and checkpoints | Evidence, blockers, next ETA |
| Business Owner/Operations | Maintain business operations | Cohort, transaction state, workaround, customer impact | Decision brief when needed; milestone status | Approval/decline, business impact |
| Customer Support | Guide users | Affected cohort, approved script, escalation path | Versioned guidance; update on change | ACK, case trend, confusing cases |
| Security/Privacy/Legal | Manage specialized risk | Relevant facts, evidence reference, scope, uncertainty | Restricted channel per policy | Assessment, containment/notification decision |
| Executive Sponsor | Organization-level decisions | Business impact, options, risk, resource need, trend | Short brief at triggers and checkpoints | Decision/resource commitment |
| Managers of involved teams | Staffing coordination | Roles needed on duty, workload, expected duration if evidenced | Role-based update, avoid detailed broadcasts | Staffing/backup ACK |
| Scribe/Incident Coordinator | Ensure records | All decisions/actions and timestamps | Source of truth | Record completeness, handoff |

### 7.2. Tailoring the Message to the Audience

The same event may require different framing:
- Engineers need component, metrics, query/evidence references, and actions.
- Business Owners need transaction/customer impact, options, and risk.
- Executives need trend, impact level, decisions, and resources required.
- Support needs who is affected, what may be said, and when to escalate.
- Security needs evidence, access scope, integrity, and chain of custody per policy.

Do not alter the facts across versions. Change only the depth, language, and questions directed to each audience.

### 7.3. Need-to-Know Does Not Mean Withholding Necessary Information

The need-to-know principle restricts data by role and purpose, especially for PII, credentials, security findings, or legal information. It must not be used to exclude an accountable owner from a decision or block responders from receiving needed evidence.

If unsure whether a recipient is authorized to view certain data:
- Send a minimal notice with the Incident ID and a non-sensitive description.
- Reference evidence in an access-restricted store.
- Request confirmation from the Data/Security Owner per policy.
- Record who was granted access, for what purpose, and when.

## 8. Update Cadence and Audience Expansion Conditions

### 8.1. Set Cadence by Incident Pace

There is no single update interval for all incidents. Cadence depends on severity, rate of impact change, decision needs, and internal policy.

Define:
- Core command checkpoint.
- Workstream update cadence.
- Business/executive update cadence.
- Support/staff update triggers.
- Events that require an immediate update without waiting for the checkpoint.
- Person responsible for sending and recording ACKs.

Immediate update triggers may include:
- Severity increase/decrease.
- Impact expanding to another region, tenant, or business process.
- Discovery of a fact that changes the primary hypothesis.
- Mitigation starting, failing, or causing side effects.
- A decision needed before a deadline.
- A change in customer guidance or workaround.
- Discovery of a security/privacy concern.
- Verified recovery or occurrence of a regression.

### 8.2. When to Add or Remove an Audience

Add an audience when:
- A new dependency is affected.
- Scope crosses a service or organizational boundary.
- A new decision authority is needed.
- A security, privacy, compliance, or continuity trigger occurs.
- A team must change its operations or user guidance.

Remove from detailed cadence when:
- The role no longer needs to act or decide.
- Scope has narrowed and they only need final/periodic status.
- A workstream has handed off and the new owner has ACK'd.
- Detailed data no longer needs to be shared.

Do not delete people from records or hide history. Adjust subscriptions/attendance and record the reason.

### 8.3. Do Not Make Recipients Guess Deadlines

If a response is needed before 09:35 UTC, state the timezone explicitly. If a deadline is event-dependent, state the trigger. If it is informational only, state “FYI, no action required.” If a decision is needed, use “DECISION REQUIRED.” If an action is needed, state the owner and acceptance criteria.

## 9. Actionable Internal Message Structures

### 9.1. Minimum Status Update

A useful status update includes:
1. Incident ID, severity, UTC timestamp.
2. Affected service and verified impact scope.
3. Facts, unknowns, and confidence.
4. Ongoing mitigation/actions.
5. Decisions to finalize or actions to accept.
6. Owner and deadline/checkpoint.
7. Next update time and source of truth.

Do not provide a recovery ETA if there is not sufficiently reliable evidence. State clearly “no reliable ETA yet” and give the next update milestone.

### 9.2. Template for Need-to-Know Update

~~~text
[INTERNAL INCIDENT UPDATE — FYI]
Incident ID / severity:
Updated at UTC:
Affected service / scope:
Verified impact:
What is known / unknown:
Current mitigation:
What this audience should do (or "No action required"):
Escalation/contact role:
Next update:
Source of truth:
~~~

### 9.3. Template for Decision Request

~~~text
[DECISION REQUIRED]
Incident ID:
Decision owner:
Decision question:
Deadline UTC and consequence of delay:
Verified facts:
Options and trade-offs:
Recommended option:
Risk/rollback/stop condition:
Consulted roles:
If no response:
Decision record location:
~~~

### 9.4. Template for Action Request

~~~text
[ACTION REQUIRED]
Incident ID:
Action ID:
Owner:
Task/scope:
Expected result/evidence:
Due UTC:
Dependencies:
Stop/escalation condition:
ACK required:
Update location:
~~~

### 9.5. Template for Executive Update

~~~text
[EXECUTIVE BRIEF]
Incident ID / severity / as-of UTC:
Business/customer impact:
Trend since last update:
What is confirmed / what remains unknown:
Mitigation and recovery path:
Decision or resource request:
Decision deadline:
Risk if delayed:
Next update:
Incident Commander / liaison:
~~~

### 9.6. Template for Audience and Responsibility Handoff

~~~text
[COMMUNICATION HANDOFF]
Incident ID:
Outgoing role / incoming role:
Handoff time UTC:
Audience currently informed:
Open decision requests (owner / deadline):
Open actions (owner / status / due):
Approved guidance and version:
Unconfirmed claims to avoid repeating:
Next update commitments:
Incoming owner ACK:
Scribe record reference:
~~~

## 10. RACI and Decision/Action Registers

### 10.1. Illustrative RACI

RACI clarifies responsibilities for an activity. It does not replace delegation or incident policy. Each activity should have one clear accountable role; there may be multiple Responsible, Consulted, or Informed roles depending on structure.

| Activity | IC | Technical Lead | Business Owner | Security Lead | Comms Lead | Scribe |
| --- | --- | --- | --- | --- | --- | --- |
| Determine severity/command cadence | A/R | C | C | C when triggered | I | R record |
| Technical investigation | I | A | I | C | I | I |
| Technical mitigation | C | A/R per authority | C if business impact | C/A if security scope | I | R record |
| Select business workaround | C | C | A/R | C when relevant | C | R record |
| Security containment | C | C | I/C | A/R per policy | I/C | R record |
| Executive escalation | A/R coordinate | C | C | C | I | R record |
| Draft staff update | C | C verify facts | C verify business impact | C when relevant | A/R | I |
| Assign/close actions | A for coordination | R by workstream | R by business task | R by security task | R by comms task | R record |

RACI does not mean the IC can approve every technical change, or that the Communications Lead can publish any content unilaterally. Check policy for every high-risk decision.

### 10.2. Sample Decision Register

| Decision ID | Question | Owner/authority | Deadline UTC | Status | Outcome/conditions |
| --- | --- | --- | --- | --- | --- |
| D-01 | Pause retry for pending cohort? | Payments Business Owner | 09:35 | PENDING | Awaiting reconciliation evidence |
| D-02 | Roll back new release? | Service Owner | 09:40 | APPROVED | Rollback per change procedure |
| D-03 | Declare Security Incident? | Security Lead | 09:30 | UNDER_ASSESSMENT | Awaiting access evidence check |

This is an illustrative example. Every real record needs Incident ID, timestamp, decider, scope, rationale, and who was informed.

### 10.3. Sample Action Register

| Action ID | Task | Owner | Due UTC | ACK | Status/evidence |
| --- | --- | --- | --- | --- | --- |
| A-01 | Measure queue backlog and consumer lag | Payments Queue On-call | 09:32 | Yes | IN_PROGRESS |
| A-02 | Reconcile pending transaction state | Payments Operations | 09:35 | Yes | PENDING |
| A-03 | Verify rollback readiness | Service Owner | 09:38 | Yes | IN_PROGRESS |
| A-04 | Prepare Support script per decision | Support Lead | 09:42 | No | WAITING_ACK |

An action register must have an accountable owner and evidence. Do not use this table to replace long-term ticketing if the organization requires an official work management system.

## 11. Escalation When Owner Is Missing, ACK Is Missing, or Decisions Are Delayed

### 11.1. Three Types of Blockers

- **Cannot find the right owner:** service/dependency ownership is unclear or contact registry is stale.
- **Owner does not ACK / does not accept task:** unreachable, lacks authority, overloaded, or out of scope.
- **Decision is delayed:** authority received the request but has not finalized, or the authorized person has not been identified.

Each blocker needs a follow-up coordinator and deadline. Never leave “waiting for response” sitting without an escalation path.

### 11.2. Escalation Path

1. Send to primary role/contact through the registered channel.
2. If no ACK within the severity threshold, page backup/delegate.
3. If backup is unavailable or authority is unclear, escalate per service/incident policy to manager or duty authority.
4. IC assesses the impact of delay, records the risk, and applies an authorized interim measure.
5. When the decision owner arrives, restate the question, facts, deadline, and current state; do not assume they read the history.
6. Scribe records escalation time, recipient, and outcome.

### 11.3. When No Decision Maker Is Available

- Do not unilaterally promote authority for someone present.
- Identify approved delegation or emergency authority.
- Choose a reversible interim measure within existing authority.
- If no safe authorized option exists, escalate and state clearly the risk of waiting.
- Log the decision gap as a governance issue to improve post-incident.

### 11.4. Sample Escalation Message

~~~text
[ESCALATION — OWNER / DECISION UNAVAILABLE]
Incident ID / severity:
Missing role or decision:
Original request time UTC:
Impact of delay:
Primary contact result:
Backup/delegate contacted:
Decision/action deadline:
Safe interim measure (if authorized):
Authority needed:
Requested response:
Escalated by / timestamp:
~~~

## 12. Managing Consistency, Confidentiality, and Information Volume

### 12.1. One Source of Truth

Status can be distributed across multiple channels, but canonical content needs one designated location:
- Main incident record or workspace.
- Decision register.
- Action register.
- Timeline.
- Approved stakeholder update.

If chat channels are only for notifications, link to the record with appropriate access controls. Do not let an email brief, a chat message, and a spreadsheet show different severities or ETAs.

### 12.2. Facts, Hypotheses, and Unknowns

Use clear labels:
- **CONFIRMED:** verified from evidence.
- **HYPOTHESIS:** plausible explanation being tested.
- **UNKNOWN:** insufficient data.
- **DECIDED:** finalized by authority.
- **ACTION IN PROGRESS:** currently executing.
- **VERIFIED RECOVERY:** recovery criteria met and confirmed.

Do not turn a hypothesis in an engineering channel into a certainty when sending to executives or Support.

### 12.3. Classification and Data Minimization

- Share the right level of data needed for the audience to perform its role.
- Do not send passwords, MFA codes, tokens, or secrets in incident messages.
- Do not put PII, payment details, or customer data into broadcasts.
- For Security/Privacy/Legal, use restricted channels and evidence references per policy.
- Check recipients, group membership, guest access, and retention before sending files.
- Log exceptional access grants if policy allows.

### 12.4. Avoiding Notification Fatigue

- Use one structured update instead of many short messages with no new content.
- Tag only the roles that need to respond.
- Distinguish FYI from DECISION REQUIRED and ACTION REQUIRED.
- Do not notify every recipient on every line of technical discussion.
- Use digests or checkpoints for audiences not directly handling the incident.
- Send an immediate update when impact/decisions change materially; do not repeat updates just to appear busy.

## 13. End-to-End Scenario: Pending Payments and Duplicate Retry Risk

This scenario is entirely fictional. Role names, times, and figures are used solely for learning how to segment audiences.

### 13.1. Context

At 09:17 UTC, monitoring detects an elevated timeout rate in Payment Confirmation. Some transactions were sent to the provider, but the internal response was not recorded. There is a risk that users will retry and create duplicate charges, though there is not yet evidence that all pending transactions were charged.

The IC declares a major incident. Teams that need to coordinate include Payments Engineering, Database, Business Operations, Customer Support, Security, and business leadership.

### 13.2. Initial Stakeholder Map

| Role | Audience | Information/Request |
| --- | --- | --- |
| IC | Know + Decide + Act | Synthesize impact, assign workstreams, escalate |
| Payments Technical Lead | Know + Decide + Act | Verify timeouts, queue, provider response |
| Payments Business Owner | Know + Decide | Decide on pausing retries and handling pending transactions |
| Database On-call | Act | Check transaction state and replication |
| Support Lead | Know + Act | Prepare script, track cases; do not advise retries on their own |
| Security Lead | Know + Consult/Decide if triggered | Assess indicators of integrity/access anomalies |
| Executive Sponsor | Know; Decide if exceeding authority | Receive impact/risk, decide resources if needed |
| Communications Lead | Know + Act | Draft content per approved decisions |
| Scribe | Know + Act | Record timeline, decisions, and actions |

### 13.3. Three Different Messages from the Same Set of Facts

**For Need to Know — Support Lead**

~~~text
[INTERNAL FYI]
INC-EXAMPLE-017 | Major
09:25 UTC
Payment Confirmation is timing out; a group of transactions is in pending state and not yet reconciled.
Duplicate charges have not been confirmed.
Temporarily do not instruct customers to manually retry pending transactions.
Support Lead: ACK this guidance and report related case volume before 09:35 UTC.
Next update: 09:35 UTC.
~~~

**For Need to Decide — Payments Business Owner**

~~~text
[DECISION REQUIRED]
INC-EXAMPLE-017 | D-01
Decision needed before 09:30 UTC: pause automatic retries for the pending transaction cohort?
Facts: provider request may have been received; internal response timed out; reconciliation not yet complete.
Option A: hold retries for the affected cohort, reducing duplicate risk but potentially extending transaction delay.
Option B: continue retries per current policy, reducing pending time but keeping duplicate risk.
Recommendation: bounded retry hold for the identified cohort while awaiting reconciliation evidence.
Decision owner: Payments Business Owner.
If not finalized: IC maintains interim measure permitted by policy and escalates per authority.
~~~

**For Need to Act — Database On-call**

~~~text
[ACTION REQUIRED]
INC-EXAMPLE-017 | A-02
Owner: Database On-call
Task: check transaction record state and replication lag for the cohort provided by Payments Lead.
Output: pending record count, committed record count, UTC timestamp, query/evidence reference.
Due: 09:28 UTC.
Do not modify data or replay transactions in this task.
If inconsistency or access anomaly is observed, stop and notify IC/Security immediately.
ACK task acceptance in the bridge.
~~~

The three messages differ in detail and request, yet must use the exact same set of facts and verified state.

### 13.4. Decision and Action Timeline

| UTC | Event | Audience/Owner | Outcome |
| --- | --- | --- | --- |
| 09:17 | Elevated timeout alert | IC, Payments On-call | Incident declared |
| 09:20 | Payment confirmation pending identified | Technical Lead | Workstream created |
| 09:23 | Unclear whether provider processed transactions | Payments Business Owner | Sent D-01 |
| 09:25 | Support receives interim guidance | Support Lead | ACK and monitor cases |
| 09:28 | Database provides evidence | Database On-call | Transaction state updated |
| 09:30 | Business Owner finalizes bounded retry hold | Payments Business Owner | D-01 APPROVED |
| 09:32 | Engineering deploys mitigation per change authority | Payments Technical Lead | A-05 IN_PROGRESS |
| 09:38 | Support receives approved script | Communications/Support | Version 2 published |
| 09:45 | Impact drops, reconciliation continues | IC, Business Owner | Status update |
| Post-recovery | Verify transactions and open actions | Owners/Verifier | Handoff and postmortem |

### 13.5. Lessons from the Scenario

- Support needs to know what guidance is permitted; it does not need all technical queries.
- The Business Owner needs a question with options and a deadline, not just a long status dump.
- Database On-call needs a task with scope and acceptance criteria, not a vague “check.”
- Security is brought in when evidence or policy creates a trigger, rather than broadcasting sensitive details broadly.
- Executives receive impact, trend, risk, and resource requests when organization-level decisions are needed.
- The IC coordinates but does not replace the domain owner on payment policy decisions.
- The Scribe records who decided, who acted, who verified, and who was informed.

## 14. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sending the same message to everyone | Recipients miss or are flooded with information | Segment audience by know/decide/act |
| CC'ing leadership without naming decision owner | No one decides or multiple people decide differently | State role with authority and deadline |
| Assigning tasks to a whole team | No accountable owner | Assign one owner, with backup |
| Confusing ACK with approval | Changes may be treated as wrongly approved | Use distinct statuses and wording |
| Confusing delivered with read/accepted | IC thinks someone is handling it | Track ACK and ownership acceptance |
| Inferring authority from senior titles | Decisions exceed delegation | Check authority matrix |
| Sending full technical logs to business | Hard to read, risk of data exposure | Summarize impact and link evidence reference |
| Failing to update Support after a decision | Old guidance stays in use | Communications Lead publishes new version and collects ACK |
| No backup decision owner | Decision stalls when primary is away | Define delegate in runbook |
| No deadline | Requests drift in chat | Include UTC deadline and escalation trigger |
| Each workstream gives a different ETA | Loss of trust and confusion | One source of truth; ETA has owner/evidence |
| Not separating fact and hypothesis | Misinformation spreads | Label and update confidence |
| Not expanding audience as impact spreads | Dependent teams unprepared | Trigger-based stakeholder review |
| Keeping too many people on the bridge | Noise, information leaks | Small core command; liaisons for broader audiences |
| Dropping an audience too early | People who still need to act are missed | Reduce cadence only after handoff/ACK |
| Using FYI to request a decision | No one realizes a response is needed | Tag DECISION REQUIRED or ACTION REQUIRED |
| Not recording decider and conditions | Accountability untraceable | Decision register with authority, scope, rationale |
| Not checking recipients and access | Information leak | Verify groups, roles, and classification |

## 15. Runbook: Identifying and Managing Audiences in a Major Incident

~~~markdown
# Internal incident audience and ownership runbook

## A. Incident context
- Incident ID / severity:
- Service / business capability:
- Scope (region / tenant / cohort / operation):
- Verified impact:
- Unknowns / confidence:
- IC / Deputy / Scribe:
- Source of truth:

## B. Stakeholder discovery
- Service Owner:
- Technical Leads / on-call:
- Business Owner:
- Security / Privacy / Legal (if triggered):
- Support / Operations:
- Communications:
- Executive / Continuity authority (if triggered):
- Dependencies / vendor liaison:
- Primary and backup contacts verified:

## C. Audience map
| Role | KNOW / DECIDE / ACT / CONSULT | Information or decision/task | Owner/contact | Backup | ACK |
| --- | --- | --- | --- | --- | --- |

## D. Decision requests
| Decision ID | Question | Authority | Deadline UTC | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |

## E. Actions
| Action ID | Task/output | One owner | Due UTC | Acceptance criteria | Status |
| --- | --- | --- | --- | --- | --- |

## F. Communication cadence
- Core command checkpoint:
- Workstream cadence:
- Business/executive update:
- Support/staff update:
- Immediate update triggers:
- Next update time UTC:
- Communications owner:

## G. Security and information handling
- Audience access checked:
- Data classification:
- Restricted evidence location:
- Approved channels:
- Sensitive data excluded from broadcast:
- Security escalation if required:

## H. Escalation and handoff
- Missing owner / no ACK:
- Backup/delegate contacted:
- Escalation authority:
- Open decisions/actions:
- Incoming owner ACK:
- Next checkpoint:
- Scribe record reference:
~~~

### 15.1. Incident Commander Checklist

**At Activation**
- [ ] Identify affected service, business capability, and scope.
- [ ] Identify core command and direct owners.
- [ ] Separate audiences who need to know, decide, act, and be consulted.
- [ ] Verify primary/backup contacts and authority.
- [ ] Assign Scribe, Communications Liaison, and workstream leads.
- [ ] Establish source of truth and next checkpoint.

**During Response**
- [ ] Every decision request has the right authority, question, and deadline.
- [ ] Every action has one owner, output, and acceptance criteria.
- [ ] ACK, accepted, done, and verified are kept distinct.
- [ ] Expand/narrow audience when impact changes.
- [ ] Messages separate confirmed, hypothesis, and unknown.
- [ ] Support/Business/Executives receive the right level of detail.
- [ ] Escalate when an owner is absent or a decision is delayed.
- [ ] Record decisions, rationale, scope, and who was informed.

**At Handoff/Recovery**
- [ ] Open decisions/actions have incoming owner ACK.
- [ ] Audiences receive appropriate status and current guidance.
- [ ] Next update commitments have owners.
- [ ] Source of truth is updated.
- [ ] Revoke temporary access grants per policy if any.
- [ ] Record lessons on audience, authority, contact, and cadence.

## 16. Measurement and Improvement

### 16.1. Useful Metrics

| Metric | How to Understand | Improvement Question |
| --- | --- | --- |
| Critical audience coverage | Proportion of mandatory roles identified and contacted | Were any owners or backups missed? |
| Time to identify decision owner | Time from decision need arising to identifying correct authority | Is the ownership registry clear? |
| Decision latency | Time from complete decision request to decision | Are brief, deadline, and escalation effective? |
| Action acceptance latency | Time from assignment to owner ACK/accept | Are tasks clear and owners available? |
| Critical action ownership coverage | Proportion of critical actions with a single owner | Are any tasks assigned only to a team? |
| Audience ACK rate | Proportion of required roles/people confirming receipt | Are channel, contact, or cadence broken? |
| Update timeliness | Proportion of updates sent on checkpoint/trigger | Is a Communications Owner missing? |
| Stale recipient rate | Proportion of contacts/groups no longer valid | Does the contact registry need review? |
| Over-notification rate | Proportion of broadcasts not creating needed understanding/decision/action | Is the audience too broad? |
| Handoff completeness | Proportion of decisions/actions/commitments with incoming owner ACK | Are handoffs complete? |

Metric definitions must state denominator, event timestamps, incident type, and handling of missing data. Do not use ACK rate alone to judge individuals; a recipient might not ACK due to wrong contact info, shift overload, or tool delivery failures. Look for systemic causes and improve blamelessly.

### 16.2. Communications Retrospective

After an incident, ask:
- Was anyone who needed to know missed? What impact required their involvement?
- Did anyone receive information who did not need those details?
- Did decision requests reach the right authority with sufficient facts/options/deadline?
- Was any decision delayed due to missing a delegate?
- Did any action lack an owner or acceptance criteria?
- Were ACK and approval, or done and verified, confused?
- Did Support/Business receive the right guidance version?
- Were there multiple conflicting ETAs/statuses? Why?
- Did handoffs transfer both responsibility and context?
- Which contact/authority registry, runbook, or training needs updating?

### 16.3. Good Postmortem Action Items

| Finding | Improvement | Owner Role | Acceptance Criteria |
| --- | --- | --- | --- |
| Could not find Payments decision owner | Update service ownership and delegation | Payments Service Owner | Tabletop locates primary and backup within target |
| Support received guidance late | Create audience template and approval path | Support/Comms Lead | Exercise issues script and captures ACK |
| Action lacked owner | Add owner + due + acceptance to action template | Incident Program Owner | Audit sample shows zero critical tasks missing owner |
| Executives received too many logs | Standardize decision brief | Executive Liaison | Tabletop finalizes decision from brief |
| Stale contact list | Review on schedule and on-call changes | Continuity Owner | Contact drill verifies primary/backup |
| Conflicting status across teams | Standardize source of truth and update version | Incident Coordinator | Drill detects no conflicting ETAs |

## 17. Practice Exercises and Suggested Answers

### Exercise 1 — Who Needs to Know?

A DNS bug causes intermittent failures in an internal API. Only the deploying team and two dependent services are affected; there is no customer impact yet.

**Task:** Identify who needs to know and who does not yet need details.

**Suggested Answer:** IC/on-call, DNS/network owner, service owner, technical owners of the two dependencies, and relevant operations on-call need to know. The Business Owner may receive an FYI if a business process is affected or a risk trigger is met. Do not broadcast company-wide or send DNS logs to every manager.

### Exercise 2 — Who Has Decision Authority?

A rollback may lose a feature but restores the login flow. The Technical Lead recommends rollback; the Product Manager and Service Owner disagree.

**Task:** Identify which authority to check and what the decision brief should contain.

**Suggested Answer:** Check change authority and service ownership. Technical/Service Owner finalizes the technical decision within delegation; Product/Business Owner assesses feature impact; IC coordinates and records. The brief states login impact, feature trade-off, rollback risk, options, recommendation, deadline, and stop condition. Higher title does not automatically override policy.

### Exercise 3 — Who Needs to Act?

Queue backlog is growing. Chat says “Platform team investigate.”

**Task:** Rewrite the action.

**Suggested Answer:** Assign Queue On-call as owner, state queue/environment, metrics to report, time window, UTC deadline, where to report results, and escalation trigger. If consumer concurrency needs changing, split into a separate decision/action with an approver.

### Exercise 4 — Missing ACK

The Decision Owner does not respond within the required time; the backup is offline. Incident impact is growing.

**Task:** State the next steps.

**Suggested Answer:** Verify the request reached the right contact; page backup through the registered path; escalate per authority matrix; IC records risk and uses an authorized interim measure. Do not treat silence as approval.

### Exercise 5 — Audience Changes

Initially only one region failed; later the failure spreads to two regions and affects Support volume.

**Task:** Which roles must be added and what must be updated?

**Suggested Answer:** Add Business/Operations owners for the regions, Support lead, and executive liaison if severity/escalation triggers require. Update scope, trend, customer impact, staffing needs, decision requests, and next update. Do not re-broadcast full technical logs.

### Exercise 6 — Need-to-Know and Security

A log contains customer emails and session identifiers. Support needs to know the affected cohort, not the identifiers.

**Task:** How to share.

**Suggested Answer:** Share sanitized cohort, count, time range, and handling guidance; store the log in a restricted evidence store; grant access only to Security/authorized responders. Do not send raw logs in broadcasts.

### Exercise 7 — Handoff

A shift is ending. Two actions are in progress, one decision is pending, and Support is using script version 2.

**Task:** Mandatory handoff information.

**Suggested Answer:** Incoming IC/owners, severity/impact, facts/unknowns, open decisions + deadlines, actions + owner/status/evidence, script version and informed audience, next checkpoint, risks/stop conditions. Incoming owner must ACK.

### Exercise 8 — Measurement

In an incident, 100% of messages were sent, but only 40% of critical roles ACK'd. Several group aliases are outdated.

**Task:** Propose metrics and improvements.

**Suggested Answer:** Measure delivery, ACK, and action acceptance separately; segment by role/channel/shift; measure stale recipient rate and time to identify owner. Update the contact registry, test backups, and define callback methods. Do not conclude recipients are irresponsible solely from ACK rate.

## 18. Key Takeaways

Internal incident communication is effective when every recipient clearly understands their role. Those who need to know need an accurate status and role-specific actions; those who need to decide need a clear question, authority, options, trade-offs, and a deadline; those who need to act need an owner, scope, expected output, acceptance criteria, and stop conditions.

Start from impact and dependencies, verify ownership and delegation, build a stakeholder map, and then select audiences and draft messages. Use one source of truth, and distinguish facts from hypotheses, ACK from approval, assigned from accepted, and done from verified. When an owner is missing or a decision is delayed, trigger the defined backup/escalation and document the risk. Whenever impact changes, revisit audience and decisions. After the incident, use evidence to improve the contact registry, decision rights, action templates, and cadence.

The goal is not to send more notifications. The goal is for the right people to receive the right information, the right authority to finalize the right decision, and the right owner to execute the right action at the right time.

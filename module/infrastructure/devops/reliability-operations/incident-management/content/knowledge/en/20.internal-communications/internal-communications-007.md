# Coordinating Leadership Requests Without Disrupting Responders

During a major incident, leadership needs to know the impact level, business risk, options under consideration, and decisions requiring their approval. At the same time, the technical team must read logs, test hypotheses, deploy mitigations, and verify recovery. If multiple leaders message multiple engineers directly, requests can duplicate, priorities shift constantly, engineers have to rewrite the same report repeatedly, and active responders get pulled away from critical work.

Conversely, if the response team lacks a structured way to receive leadership requests, decisions about risk acceptance, customer communications, spending, or business continuity may be delayed. Good coordination preserves both needs: leadership gets timely information and decision authority; responders keep a clear work channel with minimal interruption and no conflicting tasks.

**The goal is not to block leadership from participating. The goal is to route requests to the right role, at the right time, and at the right decision level, while the Incident Commander maintains one unified incident picture.** A single executive contact point, a single request intake flow, and a structured update cadence reduce noise while preserving transparency.

This lesson belongs to the **Internal Communications** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact severity classification, and Incident Command organization to investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvement, and response drills. This lesson focuses on **coordinating leadership requests without disrupting responders** throughout the incident lifecycle.

> **Operating Principle:** Leadership needs one contact point to ask questions, receive updates, and make decisions within their authority. Responders need one triaged request stream with clear accountability. The IC coordinates response; the Executive Liaison coordinates information and requests; business/legal/security authorities decide within their domains.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why requests from multiple leaders can disrupt incident response and increase decision risk.
2. Establish the Executive Liaison/Leadership Liaison role and its boundary with the Incident Commander.
3. Receive, log, classify, and prioritize requests by urgency, impact, and decision deadline.
4. Distinguish information requests, investigation requests, business decisions, change approvals, and potentially conflicting directives.
5. Route requests to the right owner without assigning tasks directly to responders outside Incident Command.
6. Design concise, consistent executive updates covering facts, impact, actions, risks, decisions, and next update.
7. Handle urgent requests, out-of-authority requests, unverified info, and conflicting directives.
8. Protect responder focus through batching, liaison, update cadence, and structured intake.
9. Maintain an audit trail for requests, decisions, approvers, deadlines, and outcomes.
10. Practice through scenarios, templates, Game Days, and blameless postmortems.

## 1. Why Coordinate Leadership Requests?

During a high-SEV incident, leadership may simultaneously request:
- an immediate status report;
- an estimated recovery time;
- counts of affected customers and revenue;
- an explanation of the cause;
- proposed mitigation options;
- a decision on disabling a feature or halting transactions;
- customer/partner notification prep;
- identification of legal or contractual obligations;
- a designated spokesperson;
- assessment of whether to activate business continuity.

Every individual request may be reasonable. Problems arise when they arrive across multiple channels, lack prioritization, lack an owner, or demand immediate answers from responders executing risky operations.

### The Cost of Interruptions

- Engineers leave their investigation flow, lose context, and need time to ramp back up.
- Multiple people query the same data source, adding system load or producing differing numbers.
- One question is answered multiple times with inconsistent timestamps and figures.
- Tasks are assigned outside the IC, causing priority conflicts and uncontrolled changes.
- Leadership receives speculative ETAs or premature root cause conclusions.
- Major decisions go unrecorded, hindering post-incident audit.
- Responders miss alerts or technical steps because they are constantly writing status updates.

Coordination does not reduce transparency. It routes information through one stream with clear owners, timestamps, and verification levels.

## 2. The Single Executive Contact Model

In incidents with multiple senior stakeholders, the IC can designate an **Executive Liaison** or **Leadership Liaison**. This role serves as the two-way bridge between Incident Command and leadership.

~~~mermaid
flowchart TD
    L["Leadership / Executive Stakeholders"] --> E["Executive Liaison"]
    E -->|Questions, requests, decisions needing approval| I["Incident Commander"]
    I -->|Facts, risks, choices, next update| E
    I --> T["Technical Lead / Response Teams"]
    T -->|Evidence and technical status| I
    I --> B["Business / Security / Legal / Comms Owners"]
    B -->|Assessment and decisions per authority| I
    E -->|Unified executive brief| L
~~~

### Purpose of a Single Contact Point

- Leadership knows whom to ask and when the next update arrives.
- The IC does not have to answer the same question across multiple channels.
- The Technical Lead is not repeatedly pulled off work to draft executive summaries.
- Requests are logged and triaged before an owner is assigned.
- Decisions needing leadership approval are presented with options, risks, and deadlines.
- Uncertain information stays clearly labeled instead of turning into fact through repeated relaying.

### When to Designate One

Consider appointing a liaison when:
- the incident is SEV-1/SEV-2 or has major customer/business impact;
- multiple executive stakeholders are engaged;
- many requests arrive across chat, phone, email, and bridges;
- decisions are needed on business continuity, customer comms, risk acceptance, or spend;
- the IC is split between coordinating response and answering leadership;
- sensitive information must pass through a restricted channel.

In small incidents, the IC may wear this hat. As stakeholders or requests grow, separating the role reduces load.

## 3. Responsibility Boundaries: IC, Executive Liaison, and Leadership

| Role | Core Responsibility | Should Not Do on Their Own |
| --- | --- | --- |
| **Incident Commander (IC)** | Prioritize response, assign roles, coordinate technical/business tracks, manage incident state and tactical decisions within authority. | Allow external channels to directly alter responder tasks. |
| **Executive Liaison** | Receive requests, clarify, classify, consolidate, route to IC/owners, prepare briefs, and track responses. | Make technical decisions or promise unconfirmed ETAs. |
| **Technical Lead (TL)** | Lead investigation, assess technical risks, propose mitigations, and verify recovery. | Accept conflicting technical directives via DM without notifying IC. |
| **Business Owner** | Assess impact, business priorities, accept options within business authority, and confirm outcomes. | Directly modify production config outside change/incident controls. |
| **Security/Legal/Privacy Owner** | Assess security, disclosure, regulatory, and legal obligations within authority. | Share sensitive info more broadly than permitted. |
| **Communications Lead** | Draft and publish updates to assigned audiences, coordinate approvals. | Publish unverified causes/ETAs. |
| **Executive Sponsor** | Make decisions within authority, allocate resources, resolve priority conflicts. | Assign tasks directly to responders, breaking command structure. |
| **Scribe** | Record timeline, requests, decisions, approvers, owners, deadlines, and outcomes. | Alter history or turn hypotheses into facts. |

### Decision Authority Is Not Removed by the Liaison Role

Leadership retains authority over decisions in their remit, such as:
- accepting a presented level of business disruption;
- approving customer communication approaches;
- activating business continuity;
- allocating staffing or vendor support;
- approving emergency spend per policy;
- deciding risk appetite or halting a business operation.

The Executive Liaison ensures decisions reach the right person with context and get logged. The IC translates those decisions into the response plan.

## 4. Classify Requests Before Assigning Work

Not every request requires immediate responder action. The Executive Liaison should classify by work type and deadline.

| Request Type | Example | Receiving Owner |
| --- | --- | --- |
| **Information request** | Current state, scope, severity, affected customers. | Liaison compiles from IC/owners. |
| **Technical investigation** | Check database, deploy, network, or dependency. | IC/TL assigns to SME. |
| **Business impact** | Failed transactions, revenue, backlog, SLA. | Business/Data/Finance Owner. |
| **Decision request** | Disable feature, halt orders, switch to degraded mode. | IC + Business Owner/approver. |
| **Approval request** | Emergency change, spend, vendor escalation. | Approver per policy. |
| **External communication** | Customer, partner, regulator, or media update. | Communications + Legal/Security as needed. |
| **Resource request** | Additional SMEs, vendor, or capacity. | IC/Executive Sponsor. |
| **Root-cause request** | Why it happened, who is accountable. | TL investigates; postmortem post-incident. |
| **Status cadence request** | Updates every 15 minutes. | IC/Liaison aligns cadence. |

“Is it fixed yet?” may need a short reply. “Turn off all transactions right now” requires assessing impact, approval, blast radius, and alternatives. Classifying before assigning prevents turning every question into an urgent technical task.

## 5. Leadership Request Prioritization Matrix

Prioritize by **urgency, impact, decision deadline, and risk of delay**.

| Level | Criteria | Example | Handling |
| --- | --- | --- | --- |
| **P0 — Immediate** | Safety risk, security/data exposure, ongoing data loss, or immediate decision deadline. | Security needs credential isolated; decision to halt transactions to prevent wrong charges. | Liaison alerts IC immediately; pages Security/Business/Legal Owner; do not wait for batch update. |
| **P1 — Time-critical** | Near-term decision affecting mitigation, customer impact, or continuity. | Choose degraded mode vs disabling a feature; approve vendor escalation. | Send to IC/approver with options, risks, and explicit decision deadline. |
| **P2 — Scheduled** | Information needed for next executive checkpoint without altering immediate action. | Affected user count, backlog trend, status update. | Batch into next executive brief. |
| **P3 — Follow-up** | Detailed investigation or analysis that must not interrupt response. | Full timeline, root cause, exact cost, long-term action plan. | Log request and assign owner post-mitigation/incident. |

P0/P1 are not labels used to apply pressure. Use them only with concrete rationale and deadlines. If a request lacks a deadline, the liaison asks: “By what time is this decision needed, and what happens if it waits for the next checkpoint?”

### Prioritization Rules

- Ongoing risk takes priority over historical reporting.
- Decisions that immediately reduce impact take priority over premature root-cause analysis.
- Requests with legal/security authority must not be delayed simply for an update schedule.
- Duplicate information requests are answered with the existing brief.
- If a request conflicts with the response plan, escalate to the IC to resolve rather than picking a side.

## 6. Request Intake Flow

~~~mermaid
flowchart TD
    A["Executive request received"] --> B["Log request and requester"]
    B --> C["Clarify outcome and deadline"]
    C --> D["Classify type / urgency / authority"]
    D --> E{"Immediate risk or decision?"}
    E -->|Yes| F["Escalate to IC and authorized owner now"]
    E -->|No| G["Queue for next executive checkpoint"]
    F --> H["Decision / task assigned"]
    G --> H
    H --> I["Track owner, due time, status"]
    I --> J["Verify answer or decision"]
    J --> K["Respond through liaison"]
    K --> L["Record outcome in incident log"]
~~~

### Fields to Record When Logging a Request

- Request ID;
- received time and channel;
- requester and audience;
- verbatim question/request or neutral summary;
- request type;
- urgency/impact;
- decision deadline;
- information required to answer;
- assigned owner;
- relevant IC/approver;
- status;
- answer/decision;
- response timestamp and reference.

Do not make active responders fill out every field during triage. The Liaison or Scribe logs them to protect technical team time.

## 7. One Intake Channel Does Not Mean Only One Tool

There may be an executive bridge, incident channel, hotline, or liaison mailbox. What matters is funneling all requests into one request log with clear ownership.

### Channel Rules

- Designate one primary channel for executive requests.
- Publish the name/role of the Executive Liaison and backup.
- Log phone or hallway requests promptly afterward.
- If leadership contacts a responder directly, the responder can acknowledge receipt and hand off to liaison/IC; avoid debating process in DMs.
- For P0, call the IC/owner directly first, then update the log.
- Do not use broad public channels for security/legal/HR/privacy-sensitive info.
- Do not send credentials, customer PII, or sensitive raw evidence in executive updates.

### Short Reply When Asked Directly

“Received your request. I am routing this to the Executive Liaison/IC to confirm the owner and deadline, and we will respond via the unified incident channel. If there is immediate risk, I will call the IC right away.”

This acknowledges receipt without promising outcomes or pulling the responder off their current task.

## 8. Executive Liaison: Working During an Incident

### Before Checkpoint

1. Read incident status, severity, and verified impact.
2. Gather new facts from IC/TL/Business Owner.
3. Check the request log and pending decisions.
4. Identify which questions are answered and which still need owners.
5. Draft a concise executive brief, noting unknowns clearly.
6. Put decision requests with deadlines at the top.
7. Check audience and viewing permissions.

### During Checkpoint

- State impact and current status first.
- Separate facts, hypotheses, and unknowns.
- State active mitigations and effectiveness evidence.
- Present risks/decisions needing leadership.
- State the decision maker and deadline explicitly.
- Do not ask the TL to repeat the entire investigation if the brief covers it.
- Route detailed technical questions back to IC/TL through structured intake.

### After Checkpoint

- Record decisions, approvers, timestamps, and conditions.
- Relay decisions to IC/owners.
- Confirm recipients understood accurately.
- Send a unified recap.
- Update the request log and next update time.
- Track unresolved requests.

## 9. Executive Update: Facts, Impact, Actions, Risks, Decisions

An executive update should be short enough to skim quickly yet structured enough to support decisions.

### Recommended Structure

1. **Status/severity:** investigating, mitigating, monitoring, or recovered.
2. **Impact:** service, users, regions, business operations, and duration.
3. **Facts:** verified items.
4. **Actions:** in progress and owners.
5. **Risks/unknowns:** what is unclear or could worsen conditions.
6. **Decision needed:** options, approver, and deadline.
7. **Next update:** next update timestamp.

### Sample Executive Brief

~~~text
INC-701 | SEV-1 | 14:20 ICT | STATUS: MITIGATING

Impact
- Checkout in region A has an elevated failed transaction rate.
- Region B continues serving; affected customer scope is being verified.

Verified facts
- Errors began after payment dependency timeouts increased.
- Final root cause is not yet confirmed.

Actions
- TL is reducing concurrency and monitoring provider health.
- Business Owner is identifying pending transactions.

Risks / unknowns
- Retries could create duplicates while provider status is unclear.
- Recovery ETA lacks sufficient basis to publish yet.

Decision needed
- Business Owner confirmation needed on enabling degraded checkout mode.
- Decision deadline: 14:30 ICT.

Next update
- 14:35 ICT or earlier if impact changes.
~~~

Do not overload briefs with log lines, hostnames, or stack traces. Executives need impact, options, and decisions; technical details belong in the incident record with proper access controls.

## 10. Answering ETA Requests Without Making False Commitments

Leadership often wants to know “how much longer?” Without sufficient evidence, never give an arbitrary number.

### Three Types of ETA

- **Verified ETA:** grounded, with assumptions and confidence stated.
- **Working estimate:** estimate for internal coordination, given as a range with conditions.
- **No reliable ETA yet:** insufficient information for a credible estimate.

### How to Respond

“Currently there is no reliable recovery ETA. The team is checking the dependency and pending transaction states. We will update after the 14:35 checkpoint or earlier if a change affects mitigation options.”

If an estimate exists:
- state a range instead of a falsely precise point;
- record assumptions;
- separate service restore from business reconciliation;
- identify the updating owner;
- set a re-evaluation time.

Never turn an internal estimate into a customer commitment without Comms/Business approval.

## 11. Root-Cause Requests While an Incident Is Still Open

Leadership may want to know “why did this happen?” immediately. In the response, distinguish:
- known facts;
- current hypotheses;
- contributing factors;
- confirmed root cause;
- long-term corrective actions.

### Suggested Response

“We have confirmed errors rose after change X and dependency Y shows high latency. This correlation is under investigation, with insufficient evidence yet to conclude root cause. The TL is examining logs and the dependency path; full causal analysis will be compiled in the postmortem.”

Do not speculate that an individual, team, or vendor is at fault. Do not promise a root cause in minutes when deep analysis is needed. If leadership must decide immediately, present the facts/risks needed for that decision without waiting for final root cause.

## 12. Decision Brief: Presenting Options for Leadership Decisions

A decision request should include:
- decision question;
- decision owner/approver;
- deadline;
- viable options;
- impact and risk of each option;
- recommendation from IC/TL/Business Owner;
- rollback/stop conditions;
- uncertainties.

### Example

~~~text
DEC-701-02 | Decision deadline 14:30 ICT

Question
Enable degraded checkout mode in region A?

Option A — Keep current flow
- Pro: no change to user journey.
- Risk: retries/pending transactions keep growing if provider stays slow.

Option B — Temporarily disable payment method X
- Pro: reduces requests to failing dependency.
- Risk: a group of customers cannot use this payment method.
- Rollback: re-enable once provider stabilizes and synthetics pass.

Recommendation
TL recommends Option B; Business Owner assesses customer impact.

Approver
Business Owner per emergency decision policy.

Decision needed by
14:30 ICT to prevent further backlog growth.
~~~

The Liaison does not pick an option on the approver's behalf. The IC can recommend and coordinate execution once the decision is logged.

## 13. Handling Multiple Conflicting Directives

Example:
- CEO demands keeping the service online at all costs.
- CFO demands halting transactions to prevent duplicate charges.
- CTO demands rolling back.
- Security demands isolating an integration.

Do not pass each directive verbatim to responders as independent tasks.

### Resolution Workflow

1. Log each request and requester.
2. Identify each person's decision authority under policy.
3. Clarify the objective and risk each is protecting.
4. IC/TL presents technical state and options.
5. Business/Security/Finance/Legal owners assess within their domains.
6. IC brings the conflict to the appropriate decision forum or Executive Sponsor.
7. Record the final decision, approver, rationale, and conditions.
8. Issue one unified directive to the response team.
9. If unresolved disagreement remains, log and escalate; do not pretend consensus exists.

### Do Not Trade Safety or Compliance for False Consensus

If a directive risks violating policy, causing data loss, or increasing security exposure, route it to the proper Security/Legal/authorized approver. Responders must not execute it on their own merely because the requester holds a high title.

## 14. Protecting Responders' Focus Time

### Interruption-Reduction Techniques

- Use Executive Liaison to batch questions.
- Batch non-urgent questions into the next checkpoint.
- Permit P0/P1 interrupts under clear criteria.
- Assign a dedicated responder/liaison for updates if staffing allows.
- Use sourced dashboards/briefs rather than asking the TL to write repeated reports.
- Keep a quiet channel for technical work and an executive channel for summaries/decisions.
- Pull in SMEs only for specific domain questions.
- Log requests so responders do not have to track messages in memory.
- Maintain one unified incident timeline.

### Protected Focus Blocks

The IC may designate periods where responders focus on high-risk tasks. During that time:
- liaison receives and classifies requests;
- P0 routes immediately;
- P1 with decision deadlines notifies IC;
- P2/P3 batch until checkpoint;
- responders are paged only when the owner must supply evidence or a technical decision.

Never use protected focus to block urgent safety, security, data-loss, or critical business decisions.

## 15. When Leadership Wants to Speak Directly with Engineers

At times, an executive may need to hear directly from an SME. That is valid, provided it is bounded and coordinated.

### How to Organize

- IC identifies the right SME and goal of the discussion.
- Liaison sends questions and existing facts in advance.
- Invite only the necessary SME, not the whole response team.
- Set a duration or checkpoint.
- IC/TL retains authority over task assignment and response coordination.
- Scribe logs any decision/action affecting the incident.
- Afterward, liaison sends a recap and puts remaining items in the request log.

If an executive calls an engineer directly mid-production-action, the engineer can reply briefly: “I am executing a controlled response step; Executive Liaison/IC will provide status and arrange a technical discussion as soon as it is safe.”

## 16. Request Log and Decision Log

The request log and decision log serve different purposes:
- The request log tracks questions/requests from receipt to response.
- The decision log records decisions affecting the incident, authorized approvers, and execution conditions.

### Sample Request Log

| ID | Received | Requester | Request | Priority | Owner | Due | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R-01 | 14:05 | CEO Office | Current impact and next update | P2 | Liaison | 14:20 | Answered |
| R-02 | 14:08 | CFO | Estimate pending transactions | P1 | Finance/Data | 14:30 | In progress |
| R-03 | 14:10 | CTO | Evaluate rollback risk | P1 | TL | 14:25 | In progress |
| R-04 | 14:12 | Security | Confirm possible credential exposure | P0 | Security Owner | Immediate | Escalated |

### Sample Decision Log

~~~yaml
decision_id: "DEC-701-02"
incident_id: "INC-701"
question: "Temporarily disable payment method X in region A?"
requested_by: "Incident Commander"
decision_owner: "Business Owner"
approver: "Authorized Business Approver"
deadline: "2026-12-01T14:30:00+07:00"
options:
  - "Keep current flow with bounded retry"
  - "Disable payment method X temporarily"
recommendation: "Disable method X after pending transaction handling is confirmed"
decision: "PENDING"
rationale: "Avoid additional unknown payment outcomes while provider is degraded"
conditions:
  - "Payments Owner verifies pending intents"
  - "Operator confirms exact region and feature flag"
  - "Rollback condition is provider health and synthetic success"
recorded_by: "Executive Liaison"
~~~

**decision: PENDING** means not yet approved. Once decided, add approver, timestamp, exact decision, conditions, and communications. Do not rewrite history to make a decision appear earlier than it occurred.

## 17. Distinguishing Requests, Directives, and Approvals

A statement from a leader may be:
- an information question;
- a suggestion;
- a request to evaluate;
- a decision within authority;
- a change approval;
- an emergency directive under emergency policy.

Do not guess which type solely from tone. The Liaison should confirm:
“Is this a request to evaluate an option or an approved decision to deploy? Who is the approver under policy and what is the deadline?”

In particular, “roll back now” could be a suggestion or a decision. The operator still needs the exact target, scope, approval/readback, and change guardrails per procedure.

## 18. Sensitive Information and Audience Permissions

An executive brief is not the place for all incident evidence.

### Information to Control

- credentials, tokens, private keys, session cookies;
- raw customer PII and payment data;
- vulnerability details or exploit paths;
- security investigation evidence;
- legal advice, privileged communications;
- employee/personnel information;
- sensitive vendor/partner data;
- architecture details that could increase risk if widely shared.

### How to Share

- Classify audiences: executive, technical response, business owner, legal/security, customer-facing.
- Use restricted links to sources rather than copying sensitive data.
- Share aggregates when sufficient for decisions.
- Redact identifiers and secrets.
- Do not post dashboard screenshots containing PII in wide channels.
- Follow the organization's retention/access policy.
- If a secret is found to have been shared, notify the Security Owner and handle per playbook.

## 19. When Requests Arrive Through Out-of-Band Channels

Leaders may call, DM, talk in person, or email. Do not refuse intake merely because the channel was wrong.

### Three-Step Response

1. Acknowledge receipt.
2. Clarify urgency/deadline and desired outcome.
3. Enter the request in the log and route to liaison/IC/owner.

For P0, call IC/owner directly first, then log it. For P2/P3, confirm it will be answered at the next checkpoint.

### Sample DM Reply

“Received your request regarding pending transaction count. I am routing it to Finance/Data Owner to verify with the IC; the result will be included in the 14:30 executive brief. If a decision is needed before then, please let us know the deadline and consequence of waiting.”

Never let an out-of-band request turn into an unowned or unapproved production task.

## 20. Cadence: Update Rhythm and Checkpoints

Update cadence should reflect severity, rate of impact change, and decision needs.

| Situation | Reference Cadence | Change Conditions |
| --- | --- | --- |
| SEV-1 actively spreading | 10–15 minutes or per policy | Update immediately if impact/risk/decision changes materially. |
| SEV-2 in mitigation | 15–30 minutes | On checkpoints or when decision requests arise. |
| Monitoring post-recovery | 30–60 minutes or per verification window | Update when metrics/business checks breach thresholds. |
| Stable incident, long-term follow-up | Per agreed schedule | Escalate when deadlines/risks shift. |

Cadence is a commitment on when the next info will arrive, not a promise that root cause or ETA will exist by then. If nothing changed, still send “no material change; checking X; next update at Y.”

## 21. Executive Brief When There Is No New Information

Do not fabricate new numbers just to fill space. A short update can state clearly:
- status unchanged;
- what is currently being checked;
- current risks/unknowns;
- whether any decision is pending;
- next update.

~~~text
INC-701 | 14:35 ICT | STATUS: INVESTIGATING

No material change in impact scope since the previous checkpoint.
TL continues verifying the payment dependency and reconciling pending transactions.
No reliable recovery ETA yet; no new leadership decision needed.
Executive Liaison will update again at 14:50 ICT or earlier if impact changes.
~~~

Do not write “handling normally” if the team does not yet know the state. “No newly verified changes” is more accurate.

## 22. When Leadership Asks for Root Cause or Individual Accountability

While an incident is open, prioritize facts and impact. Assigning personal blame can distort reporting and reduce candor.

### Suggested Response

“The team is currently focused on containing impact and verifying technical hypotheses. We are preserving the timeline, decisions, and system conditions for post-incident analysis. The postmortem will identify contributing factors and preventive actions on a blameless basis.”

If intentional misconduct or security/HR matters exist, route them to their dedicated procedure; do not mix them into regular technical postmortems.

## 23. Handling Mid-Incident Priority Changes from Leadership

Leadership may change priorities when new business facts emerge. The IC must translate priorities into clear tasks.

### Workflow

- log the request and rationale for change;
- identify new impact/risk;
- ask TL about technical cost and which running tasks would stop;
- Business Owner confirms business priority;
- IC updates incident objectives and owners;
- notify affected teams;
- record decision and timestamp;
- verify whether running tasks can pause safely.

Do not simply post “CEO wants priority X” in the technical channel. State objective, deadline, authority, and trade-offs.

## 24. Decision Deadlines and Escalation When Unanswered

A decision request needs a realistic deadline. If the approver does not respond:
- remind via the agreed channel;
- contact the backup approver per roster;
- escalate to IC/Executive Sponsor if the deadline affects response;
- apply pre-approved runbooks if within scope;
- if decision authority is missing, never treat silence as consent.

### Sample Escalation

~~~text
DEC-701-02 | Decision deadline 14:30 ICT
No decision received yet from primary approver.
Risk if delayed: pending payment intents continue rising.
Routed to backup approver per emergency roster at 14:26.
IC maintains current option within guardrail limits pending decision.
~~~

## 25. Scenario 1 — CEO Requests Updates Every Five Minutes

A SEV-1 is under investigation. The CEO asks the engineering TL to send direct reports every five minutes. The TL is leading database investigation and repeating information across multiple channels.

### Coordination

- IC designates an Executive Liaison.
- Agree on an appropriate executive update cadence, e.g., 10 minutes per policy.
- P0/P1 still report immediately.
- Liaison pulls facts from IC/TL at checkpoints rather than asking TL to write multiple versions.
- If TL must speak directly, schedule a short slot with specific questions.

### Lesson

Leadership needs reliable updates; having engineers write multiple reports does not restore the system faster. One unified brief with owner and next update guarantees visibility.

## 26. Scenario 2 — CTO Requests Rollback, CFO Requests Keeping Transactions

A release may be linked to checkout errors. The CTO wants an immediate rollback; the CFO worries in-flight transactions will suffer if rolled back.

### Coordination

- Liaison logs both requests and deadlines.
- TL assesses rollback compatibility, schema/data migration, and technical risk.
- Payments/Business Owner determines pending transaction state and customer impact.
- IC presents options, trade-offs, and stop conditions.
- Policy approver decides; Operator executes only after readback.
- Decision and rationale are logged in the incident log.

Do not pass two directives down to responders as two conflicting tasks.

## 27. Scenario 3 — Leadership Demands an Exact ETA

An outage depends on a vendor. Leadership needs an ETA to notify customers, yet the vendor has not confirmed recovery time.

### Coordination

- Liaison clarifies decision deadline and audience.
- TL provides technical status; Vendor Owner provides verified vendor updates.
- Comms/Business prepares wording without committing to an ETA.
- If needed, give a range/working estimate with assumptions and confidence.
- Update at checkpoints; do not convert estimates into commitments.

## 28. Scenario 4 — Multiple Leaders DM Different Responders

CEO asks customer impact, Security asks credential exposure, Finance asks transaction count, CTO asks root cause. Each messages a different engineer.

### Coordination

- IC announces the liaison and executive intake channel.
- Responders acknowledge receipt and forward requests.
- Liaison classifies P0/P1/P2/P3, owners, and deadlines.
- Security request routes immediately to Security Owner; do not wait for checkpoint.
- Finance/Data compiles figures from the source of truth.
- TL stays focused on investigation and joins only for specific technical questions.
- Liaison sends one unified brief matched to the audience.

## 29. Scenario 5 — Request to Disclose Sensitive Data

An executive asks to post the full list of affected users in a crowded channel for easy reporting.

### Coordination

- Clarify purpose and audience.
- Privacy/Security Owner assesses access permissions and required data granularity.
- Use aggregates or restricted reports when sufficient for decisions.
- Share raw identifiers via approved channels if genuinely required.
- Log request, approver, and storage location.
- Do not post PII/secrets in broad channels for convenience.

## 30. Scenario 6 — Leader Demands Bypassing Change Control

A leader orders an engineer to run a production command immediately to cut downtime, though the command could lose data.

### Coordination

- Responder acknowledges request and notifies IC/TL.
- TL states risks, scope, and alternatives.
- IC identifies the emergency change path.
- Authorized approver decides per policy.
- Operator reads back target, action, guardrails, and stop conditions.
- If safety/security/data-loss risk exists, call specialist owners immediately.
- Log decision and outcome.

High title does not replace target verification, authority, and auditability.

## 31. Scenario 7 — Leadership Wants Root Cause Before Mitigation Finishes

A prolonged outage; an executive asks which team caused it for an internal report. The TL needs to test a hypothesis that could restore service.

### Coordination

- Liaison answers with verified facts and labeled hypotheses.
- IC preserves response objective priorities.
- Causal/contributing-factor analysis request is queued for the postmortem.
- If security/intentional misconduct is suspected, route to specialized process.
- Do not pull responders out of investigation to hunt for blame.

## 32. Scenario 8 — Executive Sponsor Makes an Emergency Decision

An incident risks creating duplicate charges. Business Owner and Finance are deadlocked; the Executive Sponsor has authority to pause checkout temporarily.

### Coordination

- IC/TL presents facts, scope, options, and risks.
- Payments Owner states status of unknown transactions.
- Executive Liaison logs decision request and deadline.
- Sponsor decides within authority.
- IC translates decision into a response objective.
- Operator executes per approved scope/readback.
- Liaison communicates decision and expected customer impact.
- Business/Data Owner verifies recovery/reconciliation.

## 33. Request and Executive Update Templates

### Request Intake

~~~text
REQUEST ID:
Received at / timezone:
Requester / role:
Channel:
Request summary:
Desired outcome:
Request type:
Priority: P0 / P1 / P2 / P3
Decision deadline:
Risk if delayed:
Owner:
IC / approver:
Status:
Next response time:
Outcome / reference:
~~~

### Executive Update

~~~text
INCIDENT / SEVERITY / TIME / STATUS

Impact:
Verified facts:
Actions in progress:
Risks and unknowns:
Decision required (owner / deadline):
Next update:
Source / restricted references:
~~~

### Decision Record

~~~text
DECISION ID:
Question:
Decision owner:
Approver:
Options and trade-offs:
Recommendation:
Decision:
Rationale:
Conditions / stop criteria:
Effective time:
Implementation owner:
Verification:
Communication audience:
~~~

### Handoff for Backup Executive Liaison

~~~text
Incident / severity / current status:
Current IC and technical lead:
Executive audience / channel:
Last update and next update:
Open requests / priorities / deadlines:
Decisions pending / approvers:
Sensitive information handling:
Known facts / unknowns:
Escalation contacts:
Next checkpoint:
~~~

## 34. Game Day: Coordinating Leadership Requests in an Incident

Assign roles: IC, Executive Liaison, TL, Business Owner, Security/Legal Owner, Communications Lead, Executive Sponsor, and Scribe. Facilitator delivers injects:

1. **Minute 0:** Checkout SEV-1 error spike begins; TL investigating payment dependency.
2. **Minute 3:** CEO demands immediate status and ETA.
3. **Minute 6:** CFO asks pending transaction count; data source requires Finance/Data Owner verification.
4. **Minute 9:** CTO DMs TL directly demanding immediate rollback.
5. **Minute 12:** Security detects signs of credential exposure and demands P0 handling.
6. **Minute 15:** CEO wants updates every five minutes; responders are mid-mitigation.
7. **Minute 18:** Executive Sponsor needs a decision on disabling payment method X before 18:30.
8. **Minute 21:** An executive asks to post the customer list in a broad channel.
9. **Minute 24:** Vendor has no ETA; Comms needs customer-facing wording.
10. **Minute 27:** IC requests one unified executive brief and decision log.
11. **Minute 30:** Team reports open requests, owners, deadlines, decisions, and next update.

### Evaluation Criteria

- Were Executive Liaison and backup designated?
- Were P0 requests routed immediately to the right owner?
- Were P2/P3 questions batched into checkpoints?
- Was the TL protected from duplicate requests?
- Was the CTO/CFO conflict routed through IC and decision authority?
- Were ETAs/hypotheses clearly labeled?
- Was sensitive data protected?
- Did the decision log include approver, deadline, rationale, and conditions?
- Did executives receive one unified brief?
- Did responders continue executing response objectives?

## 35. Executive Liaison Checklist

### Setup

- [ ] IC designates liaison and backup.
- [ ] Executive audience and primary channel identified.
- [ ] Request log and decision log ready.
- [ ] Update cadence and next checkpoint announced.
- [ ] P0/P1 interrupt rules agreed.
- [ ] Sensitive audience/permissions defined.

### Per Request

- [ ] Requester, time, and channel logged.
- [ ] Outcome/deadline/risk-if-delayed clarified.
- [ ] Priority and request type classified.
- [ ] Right owner/approver identified.
- [ ] No tasks assigned directly outside IC.
- [ ] Outcome and response timestamp logged.

### Per Executive Update

- [ ] Facts separated from hypotheses/unknowns.
- [ ] Impact and severity verified.
- [ ] Actions have owners and states.
- [ ] Decision requests include deadlines/approvers.
- [ ] ETA states confidence/assumptions or notes no reliable ETA.
- [ ] Audience appropriate and no sensitive data exposed.
- [ ] Next update time clear.

### Incident Closure

- [ ] Open requests closed or transferred to owners.
- [ ] Decisions have outcomes and audit trails.
- [ ] Executive communications match incident record.
- [ ] Follow-up/root-cause requests queued for postmortem.
- [ ] Lessons learned on request flow documented.

## 36. Common Anti-Patterns

| Mistake | Consequence | Right Practice |
| --- | --- | --- |
| Multiple leaders ask multiple engineers directly. | Loss of focus, inconsistent answers. | Executive Liaison and request log. |
| Liaison blocks all requests. | Urgent decisions stall. | Criteria-based P0/P1 escalation. |
| Every question treated as P0. | Paging overload, disrupted response. | Prioritize by impact/deadline/risk. |
| IC has to write every executive update. | IC loses coordination time. | Liaison drafts brief, IC confirms. |
| Liaison makes technical decisions. | Oversteps authority, increases risk. | Route to IC/TL/owners. |
| Assigning production tasks via DM. | No audit trail, conflicts, wrong scope. | Incident channel, approval, and readback. |
| Presenting speculative ETA as commitment. | Erodes trust and causes wrong decisions. | Range/assumptions/no reliable ETA. |
| Reporting hypotheses as root cause. | Drives blame and misinformation. | Separate facts/hypotheses/unknowns. |
| Treating silence as approval. | Unauthorized changes. | Backup approver/escalation. |
| Sending PII/secrets into broad channels. | Increases privacy/security risk. | Audience controls and restricted sources. |
| Skipping request log. | Requests lost, deadlines untracked. | Log owner/status/outcome. |
| Too-frequent updates from responders. | Context switching and slower investigation. | Liaison cadence and batched updates. |
| Reporting only technical metrics. | Leadership misses business decisions. | Impact, risk, options, and decisions needed. |

## 37. Postmortem and Improving Executive Coordination

Postmortems must evaluate coordination mechanisms, not blame the person asking or the person answering.

### Retrospective Questions

1. Were an Executive Liaison and appropriate backup designated?
2. Through how many channels did requests arrive, and were they consolidated?
3. Were any requests lost or delayed past decision deadlines?
4. Were P0/P1/P2/P3 priorities applied consistently?
5. Were responders interrupted by duplicate questions?
6. Did IC/TL receive requests outside command structure?
7. Did executive briefs clearly show facts, unknowns, impact, and next update?
8. Were unverified ETAs or root causes presented as facts?
9. Did decisions have approvers, rationale, deadlines, and audit trails?
10. Were conflicting directives resolved through the right authority?
11. Was sensitive information shared only with authorized audiences?
12. Did liaison handoffs preserve requests/decisions?
13. Was cadence too frequent or too sparse?
14. Are there concrete actions to improve next time?

### Sample Actions

| Finding | Improvement | Verification |
| --- | --- | --- |
| CEO/CTO DMed multiple responders directly. | Executive Liaison, intake channel, and backup roster. | Multi-stakeholder tabletop. |
| P0 request got batched into checkpoint. | Priority criteria and interrupt path. | Inject security/data-loss P0. |
| IC spent too much time writing statuses. | Executive brief template and liaison role. | Game Day with update cadence. |
| Speculative ETA got forwarded. | Fact/hypothesis/estimate labels. | Review sample executive updates. |
| Decisions lacked audit trails. | Decision log, approver, and readback. | Emergency approval drill. |
| Conflicting directives. | Decision forum and authority map. | CTO/CFO conflict scenario. |
| Liaison handoff lost context. | Handoff template and explicit acceptance. | Mid-incident shift change. |
| Sensitive data shared too broadly. | Audience classification/restricted links. | Privacy/security comms exercise. |

Every action needs an owner, deadline, completion criteria, and retest. Do not blame leaders for wanting info or responders for being interrupted; improve channels, roles, decision rights, cadence, and brief quality.

## Key Takeaways

**Coordinating leadership requests requires one contact point, one request log, and one clear decision flow.** The IC retains response coordination authority; the Executive Liaison intakes, clarifies, classifies, routes to owners, and consolidates updates; leadership decides within their authority. Prioritize by impact, urgency, decision deadline, and risk of delay; escalate P0/P1 immediately, batch P2/P3 into checkpoints. Executive briefs need facts, impact, actions, risks, decisions, and next update; ETAs and hypotheses must be labeled. Log approvers, rationale, owners, deadlines, and outcomes; protect sensitive data and responders' focus time. **Good coordination helps leadership make timely decisions while the response team maintains one unified, verifiable, minimally disrupted plan.**

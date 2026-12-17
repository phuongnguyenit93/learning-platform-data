# Incident Commander

## Learning Objectives

After this lesson, learners will be able to:

- Explain the role and responsibilities of the Incident Commander in information security incident governance.
- Distinguish incident command authority from technical investigation, system operations, and business decision-making responsibilities.
- Activate a command structure appropriate to incident severity and impact scope.
- Establish coordination structures, assign roles, and maintain a unified situational picture.
- Make timely decisions based on evidence, impact, risk, and authority.
- Coordinate containment, eradication, recovery, communications, and external coordination activities.
- Manage decision logs, command handovers, and incident closure criteria.
- Evaluate command effectiveness through exercises, post-incident reviews, and operational metrics.

## 1. Who is the Incident Commander?

The **Incident Commander (IC)** is the designated individual responsible for overall coordination and command of the response to an incident. The IC is accountable for maintaining response objectives, setting priorities, assigning owners, resolving resource conflicts, making or coordinating decisions within delegated authority, and ensuring stakeholders share a common understanding of the situation.

In an information security incident, multiple teams often participate simultaneously: SOC detects and analyzes alerts; the incident response team investigates; IT isolates or restores systems; business owners assess impact; legal and privacy review obligations; communications prepares messaging; and leadership decides matters beyond operational authority. Without a clear single point of command, teams may work toward conflicting goals, issue contradictory directives, delay decisions, or drop responsibilities.

The IC establishes a unified coordination mechanism. This individual does not need to be the best technical expert and does not directly execute every task. The IC needs sufficient context to ask questions, evaluate options, and require specialists to provide evidence, while keeping response activities orderly, goal-oriented, and accountable.

For example, when indicators of compromise appear on a privileged account, information security may propose locking the account immediately. However, that account is used to operate a critical service. The IC coordinates impact assessment, requests fallback options, identifies who holds authority to approve isolation, and aligns execution timing. Technical teams remain responsible for the correctness of technical execution; the IC is responsible for coordinating response decisions within delegated scope.

## 2. Why is an Incident Commander Needed?

Incidents typically unfold under incomplete information, high time pressure, and competing stakeholder interests. A command mechanism moves the organization from fragmented reactions to coordinated, goal-driven execution.

The IC helps:

- **Establish shared priorities:** protect people, data, critical services, and recoverability in the right order.
- **Create a unified situational picture:** consolidate verified facts, assumptions, and unknowns.
- **Assign clear accountability:** determine who investigates, who executes, who approves, who notifies, and who tracks.
- **Accelerate decisions:** identify options, risks, authorized decision-makers, and decision deadlines.
- **Reduce conflicts:** resolve contradictory directives, duplicated effort, and resource contention.
- **Ensure cross-functional coordination:** connect information security, IT, business, legal, privacy, HR, and communications.
- **Preserve evidence and accountability:** record decisions, approvers, rationale, and outcomes.
- **Manage phase transitions:** transition from detection to containment, eradication, recovery, and controlled closure.
- **Protect continuity:** balance incident containment against maintaining essential services.

Without an IC, one team might isolate a system to limit spread while another simultaneously reboots it to restore service. Both actions may seem reasonable in isolation, yet without coordination they can destroy evidence or widen the incident.

## 3. Incident Commander and Related Roles

The IC commands overall response without replacing the technical expertise or legal accountability of other functions. Coordination authority must be clearly distinguished from technical/business ownership and compliance obligations.

| Role | Primary Responsibility | Relationship to IC |
|---|---|---|
| Incident Commander | Overall command, priorities, delegation, decision coordination, and reporting | Single point of command at any given time |
| Technical Lead / Incident Response Lead | Coordinates technical investigation, root cause analysis, and proposes measures | Provides technical assessments and executes per agreed plan |
| SOC / Detection Lead | Verifies alerts, monitors signals, provides detection data | Maintains visibility on indicators and observation scope |
| Operations Lead | Executes isolation, configuration changes, recovery, and operations | Technically responsible for operational execution |
| Business Owner | Assesses impact on processes, customers, and services | Sets business priorities and accepts operational impact within authority |
| Legal Counsel | Advises on legal, contractual obligations, record preservation, and disputes | Provides legal counsel; IC coordinates execution |
| Privacy / Data Protection Lead | Assesses personal data, individual rights, and notification obligations | Supports determining data scope and required actions |
| Communications Lead | Prepares internal, customer, partner, and public messaging | Coordinates messaging per decisions and approval workflows |
| HR / Safety Lead | Handles employee issues, human safety, and staff support | Participates when incidents involve employees or physical sites |
| Risk / Compliance Lead | Links incidents to risk appetite, obligations, residual risk, and reporting | Tracks risk decisions and control obligations |
| Executive Sponsor | Provides authority, resources, and strategic decisions | Receives reports, handles issues exceeding IC authority |
| Scribe / Recorder | Logs situational updates, decisions, actions, and milestones | Supports the IC in maintaining accurate records |

In small organizations, one person may wear multiple hats. However, the IC should avoid executing every task personally and self-approving every decision. For high-impact actions, specialist verification, authorized approval, and independent recording should be separated where feasible.

## 4. Authority and Limits of the IC

IC authority must be pre-defined in the incident response policy, contingency plans, authority matrix, or designation charter. During an incident, time must not be wasted debating who has the right to convene teams or request information.

### 4.1. Commonly Delegated Authorities

Within delegated scope, the IC may:

- Activate response mechanisms and convene cross-functional teams.
- Assign workstream leads and establish coordination channels.
- Request status updates, evidence, and impact assessments.
- Set response objectives and phase priorities.
- Coordinate isolation, access restrictions, or service suspension within authority.
- Require evidence preservation and restrict actions that could alter the scene.
- Coordinate resources, schedules, and vendor support.
- Approve operational actions within delegated limits.
- Escalate to leadership when decisions exceed authority or risk appetite.
- Approve internal situational updates per procedure.

### 4.2. Decisions Typically Requiring Higher Authority

Depending on policy and applicable law, the IC may need to escalate for:

- Accepting residual risk exceeding thresholds or majorly impacting organizational objectives.
- Prolonged suspension of a critical service or altering business operations.
- Emergency spending beyond delegated limits.
- Official notifications to government authorities, customers, or the public when procedural approval is required.
- Decisions involving disputes, legal liabilities, or communications strategy.
- Approving broad or prolonged security exceptions.
- Decisions involving sensitive personnel matters or internal investigations.

The IC must not assume legal authority not granted by the organization or law. If time-bound notification obligations apply, the IC must initiate coordination with legal and authorized personnel as soon as sufficient indicators exist; waiting for full investigation completion may cause missed deadlines.

### 4.3. Authority Must Accompany Conditions

Each emergency authority should specify scope, limits, activation conditions, alternate approvers, and post-action review. For instance, authority to order server isolation must specify who can issue the order, who executes it, when service owners must be consulted, how data is preserved, and how the decision is recorded.

## 5. When to Designate an IC?

Organizations should define activation criteria based on severity, uncertainty, impact scope, and coordination needs. Large command structures are unnecessary for every minor alert, yet early activation is vital when an incident may exceed a single team's scope.

Indicators typically requiring IC designation:

- Multiple systems, units, or locations affected simultaneously.
- Signs of unauthorized access to sensitive data or privileged accounts.
- Disruption or risk of disruption to critical services.
- Potential for spread or undetermined scope.
- Need to coordinate multiple technical and business teams.
- Potential legal, contractual, or notification obligations.
- Vendor or supply chain involvement.
- Potential impact on customers, employees, partners, or reputation.
- Need for rapid decisions on isolation, suspension, recovery, or risk acceptance.

### 5.1. Incident Tiering

An illustrative tiering scale:

| Level | Characteristics | Reference Command Mechanism |
|---|---|---|
| SEV 1 - Critical | Widespread impact, critical services, sensitive data, or high spread risk | IC designated immediately; cross-functional command group; short-cadence executive reporting |
| SEV 2 - High | Significant impact on several services or units; requires multi-team coordination | IC or on-call commander; cross-team coordination and regular tracking |
| SEV 3 - Moderate | Limited scope, manageable by one team's playbook but requires oversight | Response team lead may serve as IC; escalate if scope expands |
| SEV 4 - Low | Controlled alert or event with no significant impact yet | Operations team handles per standard procedure; log and close per criteria |

Level names and thresholds must be defined by the organization according to services, data, and tolerance. Do not rely solely on affected machine count; a single system can be mission-critical.

### 5.2. Activation Can Escalate or De-escalate

Initial tiering is based on available information and must update as new evidence emerges. The IC may propose escalating when additional affected data is discovered, scope spreads, controls fail, or recoverability degrades. Downgrading requires rationale and documented reasoning.

## 6. Pre-Incident Preparation

Command effectiveness depends heavily on preparation. If contact lists are outdated, authority is unclear, or backup channels are missing, the IC will lose time on organizational issues instead of incident response.

### 6.1. Preparation Elements

- Incident response policy and activation criteria.
- Authority matrix and IC alternates.
- Contact lists for internal teams, vendors, and stakeholders.
- Command group structure and role descriptions.
- Tested primary and backup communication channels.
- Templates for incident logs, decision logs, and situation reports.
- Inventory of critical services, assets, and owners.
- Dependency maps, vendors, and data flows.
- Playbooks for common incident categories.
- Evidence preservation and investigation coordination procedures.
- Communication and notification approval workflows.
- Mechanisms to engage legal, privacy, insurance, and external specialists.
- Exercise and post-incident review plans.

### 6.2. Designating ICs and Alternates

Organizations must maintain a roster of individuals capable of serving as IC by shift, unit, or severity. Alternates must be trained and have access to information, contact lists, forms, and coordination channels. Do not rely on a single individual.

### 6.3. Training Command Capabilities

ICs must practice:

- Assessing situations with incomplete information.
- Concise communication and directive read-backs.
- Structured decision-making and recording assumptions.
- Facilitating meetings and resolving disagreements.
- Understanding business impact and security risk.
- Managing pressure, work cadence, and handovers.
- Recognizing when escalation is required.

## 7. Incident Command Structure

For major incidents, teams can be organized into functional branches so the IC does not directly manage every executor.

~~~mermaid
flowchart TD
    IC[Incident Commander]
    IC --> OPS[Operations / Technical Lead]
    IC --> PLAN[Planning / Situation Lead]
    IC --> LOG[Logistics / Resource Lead]
    IC --> COMMS[Communications Lead]
    IC --> LEGAL[Legal / Privacy / Compliance]
    IC --> SCRIBE[Scribe / Decision Recorder]
    OPS --> SOC[SOC / Detection]
    OPS --> IR[Incident Response]
    OPS --> IT[IT / Platform Operations]
    OPS --> BIZ[Business Service Owners]
    PLAN --> SITREP[Situation Report]
    PLAN --> IMPACT[Impact and Dependency Analysis]
    LOG --> PEOPLE[People / Tools / Vendor Support]
    COMMS --> INTERNAL[Internal Updates]
    COMMS --> EXTERNAL[Customer / Partner Updates]
~~~

This is a reference structure that can scale down or up. A small incident may only need an IC, a technical lead, and a scribe. A widespread incident may require dedicated branches for operations, planning, logistics, communications, and legal.

### 7.1. Single Point of Command Principle

At any given time, one clearly announced person must serve as IC. Specialists can offer recommendations and authorized individuals can decide matters within their remit, yet overall coordination directives must align through the IC. If the commander changes, a formal handover must occur.

### 7.2. Reasonable Span of Control

The IC should manage branch leads rather than receiving updates from every individual engineer. The technical lead aggregates technical status; the communications lead consolidates information needs; the planning lead maintains the situational picture. This reduces overload and lets the IC focus on decisions.

### 7.3. When Multiple Command Groups Are Needed

Incidents spanning multiple companies, partners, or units may require a unified or coordinated command mechanism. Each organization retains its own authority and accountability, but must align on points of contact, shared objectives, information exchange methods, and decision boundaries. Never assume one organization's IC has authority to order another organization's personnel.

## 8. Phases of Incident Command

The IC coordinates throughout the response lifecycle. Phases may run in parallel and iterate as new information arrives.

### 8.1. Activation and Establishing Command

- Confirm the event meets activation criteria.
- Announce the IC and alternate.
- Select communication channels and coordination room or bridge.
- Convene required roles.
- Determine initial severity, known scope, and missing information.
- Set immediate response objectives and update cadence.

### 8.2. Situational Assessment

The IC asks teams to answer:

- What happened and when was it detected?
- Which assets, data, and services may be affected?
- Which evidence is verified?
- What remains a hypothesis?
- Are there signs the incident is ongoing?
- Are current measures effective?
- Which decisions must be made immediately?

### 8.3. Containment

The IC coordinates the selection of measures to limit impact and stop spread. Measures may include revoking credentials, restricting access, isolating components, blocking data flows, or suspending functions. Assess business impact, evidence preservation, and recovery conditions.

### 8.4. Eradication

Technical teams address identified causes or weaknesses, remove unauthorized access, fix configurations, patch, or replace affected components. The IC tracks objectives, dependencies, residual risk, and conditions to transition to recovery.

### 8.5. Recovery

The IC coordinates recovery according to business priority, verifies controls, and monitors for recurrence. Do not reopen full services just because components have booted; verify integrity, access permissions, monitoring, and operational readiness.

### 8.6. Closure and Transition to Improvement

The IC confirms closure criteria are met, residual risks have owners, necessary communications are coordinated, and records are complete. Afterward, the organization conducts a post-incident review and tracks improvement actions.

## 9. Setting Response Objectives and Priorities

Response objectives help teams understand the outcomes to achieve within a timeframe. Objectives must be specific, verifiable, and tied to impact.

Example objectives:

- Determine the scope of accounts and systems showing signs of compromise.
- Prevent continued access by suspected compromised identities.
- Preserve logs and evidence needed for investigation.
- Maintain minimum business services within approved risk limits.
- Identify personal or sensitive data potentially impacted.
- Restore services in priority order and verify controls.
- Provide scheduled situational updates to leadership and stakeholders.

### 9.1. Prioritizing by Impact

When resources are limited, the IC prioritizes based on:

- Human safety and essential operations.
- Data sensitivity and scope.
- Service criticality and outage tolerance.
- Likelihood of incident continuation or spread.
- Evidence preservation capability.
- Legal, contractual obligations, and notification deadlines.
- Recoverability and shared dependencies.

### 9.2. Do Not Equate Urgent with Highest Priority

A request may be urgent for one team without having the greatest organizational impact. The IC must balance immediate demands against overarching goals and clearly explain priority order.

## 10. Building a Common Operating Picture

A Common Operating Picture (COP) is an agreed-upon body of information so all teams share the same understanding of incident state. A COP prevents each team from operating on a different version of the truth.

### 10.1. COP Contents

- Incident ID, severity, and commander.
- Detection time, estimated start time, and key milestones.
- Description of verified events.
- Potentially affected systems, services, data, and units.
- Containment, investigation, eradication, and recovery status.
- Decisions made and pending decisions.
- Risks, assumptions, unknowns, and dependencies.
- Action owners, deadlines, and status.
- Notification obligations and approval status.
- Next update timestamp.

### 10.2. Distinguishing Facts, Hypotheses, and Conclusions

Each key piece of information should be tagged as:

- **Verified:** supported by evidence or reliable sources.
- **Verifying:** indicators exist, insufficient evidence yet.
- **Hypothesis:** possibility under consideration.
- **Ruled out:** hypothesis tested and no longer applicable.

This distinction prevents repeated hypotheses from being mistaken for confirmed facts.

### 10.3. Situation Report (SITREP) Template

~~~text
INCIDENT ID: IR-YYYY-NNN
SEVERITY: SEV 1 / SEV 2 / SEV 3 / SEV 4
INCIDENT COMMANDER:
UPDATE TIMESTAMP:

1. SITUATION SUMMARY
2. VERIFIED EVENTS
3. SYSTEM / DATA / SERVICE SCOPE
4. BUSINESS AND CUSTOMER IMPACT
5. ACTIONS IN PROGRESS
6. DECISIONS MADE
7. RISKS AND UNKNOWNS
8. DECISIONS REQUIRING ESCALATION
9. OWNERS AND DEADLINES
10. NEXT UPDATE TIME
~~~

SITREPs should be concise, consistent, and audience-tailored. Leadership briefs focus on impact, options, decisions, and resources; technical briefs can detail indicators, systems, and tasks.

## 11. Decision-Making Under Incomplete Information

ICs rarely have complete data before having to act. A structured decision process is needed to reduce bias and prevent unnecessary delays.

### 11.1. Decision Structure

For each major decision, record:

1. Issue to resolve.
2. Objective to achieve.
3. Verified evidence and assumptions.
4. Viable options.
5. Benefits, risks, and impacts of each option.
6. Authorized decision-maker.
7. Decision deadline.
8. Action, owner, and verification criteria.
9. Conditions for review or rollback.

### 11.2. Example: Should a Service Be Isolated?

The technical team detects signs of anomalous access on a server supporting customer service. Isolating the server stops continued access but disrupts part of customer care operations.

The IC asks the technical team to evaluate evidence and narrow-scope isolation options; the service owner determines impact and operational workarounds; legal/privacy identifies potential obligations; and an authorized executive approves if the decision exceeds IC limits. The decision must record rationale, timestamp, executor, accepted risk, and effectiveness check method.

### 11.3. Setting Decision Deadlines

Not every question needs resolution before acting. The IC can set a short deadline to gather essential facts, then decide based on available evidence. For ongoing threats, consider temporary reversible actions while investigation continues.

### 11.4. Handling Disagreements

The IC should ask parties to present evidence, impact, and options rather than arguing by title. If an issue exceeds authority or involves accepting major risk, escalate to the authorized decision-maker. Record disagreements and resolutions if they influence the decision.

## 12. Decision Logs and Action Logs

Logs provide crucial evidence for reconstructing the response, justifying decisions, and improving procedures.

### 12.1. Decision Log

| Field | Content |
|---|---|
| Decision ID | Unique identifier |
| Timestamp | Time and time zone |
| Decision-maker | IC or authorized person |
| Issue | Question to decide |
| Evidence | Verified info and sources |
| Assumptions | Unverified items |
| Options | Alternatives considered |
| Decision | Chosen action and rationale |
| Accepted risk | Residual impact or risk |
| Executor | Action owner |
| Deadline | Target completion milestone |
| Outcome | Effectiveness, deviations, and next decisions |

### 12.2. Action Log

The action log records what was assigned, who executes it, status, start/end times, and outcome. Distinguish "requested," "in progress," "completed," and "verified." A task reported complete has not necessarily achieved its objective.

### 12.3. Time Synchronization

When multiple systems and teams participate, record timestamps with time zone or consistent UTC convention. Clock skew complicates reconstructing event sequences. Scribes should retain source timestamps and note any conversions.

### 12.4. Protecting Logs

Incident logs may contain sensitive details, personal data, investigation info, or technical secrets. Restrict access, protect integrity, retain per policy, and avoid putting authentication secrets into notes.

## 13. Coordinating Containment, Eradication, and Recovery

The IC coordinates objectives and task sequencing; specialist teams are responsible for proposing and executing technical operations within delegated scope.

### 13.1. Containment

The goal is limiting impact and halting incident progression. Actions may include:

- Revoking or rotating suspected credentials.
- Suspending unauthorized accounts or sessions.
- Isolating affected components per assessed scope.
- Restricting data flows or external connections.
- Suspending functions risking additional impact.
- Increasing monitoring on related systems.

Before executing, weigh service impact, potential evidence loss, workarounds, and recovery conditions. Some actions require coordination with service owners or vendors.

### 13.2. Eradication

Eradication addresses the root cause or conditions enabling the incident. This may include fixing configurations, patching components, removing invalid privileges, rotating keys, restoring baseline configurations, or replacing services. The IC requires evidence that the cause is addressed and recurrence risk is reduced.

### 13.3. Recovery

Recovery returns services to an acceptable operational state. Verify:

- Data integrity and accessibility.
- Identities, privileges, and credentials.
- Security configurations and segmentation.
- Logging, alerting, and monitoring.
- Backups, restore capability, and rollback readiness.
- External integrations and dependencies.
- Operational readiness and user support.

### 13.4. Priority-Based Recovery

Systems need not all recover simultaneously. Business owners and continuity teams provide recovery order based on impact, tolerance, RTO/RPO, and dependencies. The IC coordinates resources and resolves conflicts across teams.

### 13.5. Verification Before Closing Actions

Every action requires completion criteria. For example, "account locked" must be verified on the system; "restored" requires testing service and data; "malware removed" needs appropriate scan results. Avoid closing actions on verbal assurances alone.

## 14. Evidence Preservation and Investigation Coordination

During incident response, operational decisions can affect evidence needed for technical investigation, legal proceedings, or audit requirements. The IC must ensure investigation and remediation activities are coordinated.

### 14.1. Preservation Principles

- Designate who is responsible for collecting and managing evidence.
- Record source, timestamp, collector, and method.
- Protect integrity and restrict access.
- Maintain a chain of custody for evidence transfers.
- Keep originals or forensic copies per appropriate procedure.
- Do not unilaterally alter, delete, or overwrite data potentially needed for investigation.
- Document emergency actions taken prior to evidence collection.

### 14.2. Balancing Containment and Investigation

In some situations, rapid action is needed to stop damage; in others, collecting evidence before an action is critical. The IC coordinates so investigation and operations teams weigh options, without replacing forensic expertise or legal counsel.

### 14.3. Chain of Custody

Evidence records should capture ID, description, source, collector, timestamp, method, integrity hash values where applicable, storage location, recipients, and every transfer. Procedures must match investigative, policy, and legal requirements.

### 14.4. Record Access Scope

Investigative data can be sensitive. Only personnel with a need to perform duties should access it; updates for leadership or external parties must strip unnecessary details. Never send evidence or personal data through unapproved channels.

## 15. Coordinating Communications and Notifications

Incident communications must be accurate, timely, consistent, and audience-appropriate. The IC coordinates information, while official spokespersons or authorized functions typically issue external statements.

### 15.1. Recipient Groups

- Internal employees and management.
- Executive leadership or the Board of Directors.
- Affected customers and users.
- Vendors, partners, and data processors.
- Regulators or competent authorities when obligations apply.
- Law enforcement when the organization decides or is obligated to coordinate.
- The public and media.

### 15.2. Messaging Principles

Messages should state what is known, what is being verified, confirmed impacts, actions the organization is taking, and recipient guidance if needed. Do not speculate on causes, scope, or liability without evidence.

### 15.3. Approval Workflow

The IC determines update needs and timing; the communications lead drafts messaging; legal, privacy, and business owners review relevant content; the spokesperson or authorized executive approves per policy. Record versions, approvers, and release timestamps.

### 15.4. Notification Obligations

Notification obligations and deadlines depend on laws, contracts, industry, and incident/data types. The IC must ask legal and privacy to determine applicable requirements as soon as relevant indicators appear; do not assume a single universal deadline for all incidents. Obligation assessment can run in parallel with investigation.

### 15.5. Avoiding Inconsistent Information

Teams must not independently release external information. Maintain one official source of information, designated spokespersons, an update process, and a correction method if discrepancies arise.

## 16. Coordinating with Vendors and Third Parties

Incidents can occur at vendors, subcontractors, or shared components. The IC needs to know who holds authority to coordinate each party and what information may be shared.

### 16.1. Advance Preparation

- Roster of critical vendors and response contacts.
- Incident notification clauses and coordination deadlines.
- Rights to receive information, logs, reports, and evidence.
- Emergency support invocation mechanisms and authorized contacts.
- List of subprocessors and related dependencies.
- Service continuity or transition plans.

### 16.2. When an Incident Involves a Vendor

The IC must:

- Identify affected organizational services and data.
- Open formal coordination channels with the vendor.
- Request verified facts, scope, timelines, and actions.
- Clarify who investigates, who preserves evidence, and who owns remediation.
- Assess impact on other services sharing that vendor.
- Determine replacement or fallback options.
- Track commitments, deadlines, and completion evidence.

### 16.3. Do Not Relinquish Command

The vendor commands their own internal response team, yet the organization's IC remains accountable for coordinating organizational impacts and decisions. Agree on points of contact and information-sharing mechanisms to prevent conflicting directives to the same execution team.

## 17. Executive Reporting and Escalation

Leadership needs sufficient information to make decisions, allocate resources, and accept risk within authority. Reports should not merely list technical indicators without business impact and options.

### 17.1. Executive Report Contents

- Incident severity and trend.
- Potentially affected services, data, customers, and units.
- What is verified and what remains unclear.
- Measures underway and observed effectiveness.
- Current impact and plausible worst-case scenarios.
- Decisions required from leadership.
- Required resources, budget, or support.
- Notification obligations and legal risks under evaluation.
- Expected next update milestone.

### 17.2. Timely Escalation

The IC must escalate when:

- Decisions exceed authority or limits.
- Residual risk exceeds appetite.
- Impacts span multiple units or strategic objectives.
- Conflicts arise between service continuity and containment measures.
- Legal or notification obligations require executive decisions.
- Current resources are insufficient to control the situation.
- The incident is prolonged or exceeds the response team's capacity.

### 17.3. Presenting Clear Options

When seeking a decision, the IC should present options, impacts, risks, costs, timelines, and a recommendation. If no completely safe option exists, clearly state the residual risk and what the authorized person must accept.

## 18. Command Handover

The IC may need to hand over due to shift changes, prolonged duration, severity changes, or the need for different authority. Handovers must be structured so no information is lost or command gaps created.

### 18.1. When Is Handover Needed?

- End of shift or working hours.
- Incident extending across multiple phases.
- Severity increase requiring a higher-tier IC.
- Current commander unable to continue.
- Transitioning to crisis command or inter-organizational coordination.

### 18.2. Handover Contents

1. Incident summary and current severity.
2. Current response objectives being pursued.
3. Verified impact scope and unknowns.
4. Actions completed, in progress, and pending.
5. Key decisions, rationale, and accepted risks.
6. Issues needing escalation and active handlers.
7. Contacts, vendors, and stakeholders.
8. Notification obligations, deadlines, and approval status.
9. Next update time and scheduled meetings.
10. Location of records, logs, and evidence.

### 18.3. Handover Confirmation

The incoming IC must confirm understanding of the situation and accept the role. Record end and start timestamps of command authority. Two people should never be perceived as the current IC simultaneously.

## 19. Incident Closure Criteria

An incident should not be closed merely because alerts stopped or services resumed. The IC must confirm closure conditions per policy.

Reference criteria:

- Impact is contained and no signs of ongoing incident within the defined monitoring scope.
- Root causes or key conditions are addressed or have a residual risk management plan.
- Services are restored and confirmed by business owners.
- Security controls, monitoring, and backups are verified.
- Temporary access and related credentials are handled.
- Necessary evidence is preserved.
- Notification and coordination obligations are fulfilled or assigned an owner and deadline.
- Open actions have owners and due dates.
- Incident record and decision log are updated.
- Residual risks are transferred into the appropriate risk management process.

Closing an incident does not mean every improvement action is finished. Emergency command can close while long-term actions move into a tracked remediation plan.

## 20. Post-Incident Review and Improvement

After the response phase ends, the organization must conduct a post-incident review or lessons learned. The goal is understanding what happened, what worked well, what needs improvement, and who owns execution.

### 20.1. Review Questions

- Were detection and tiering timely?
- Was the IC designated promptly with sufficient authority?
- Was the role structure clear and appropriate?
- Was situational information accurate, consistent, and current?
- Were major decisions substantiated and within authority?
- Did any actions cause evidence loss or increase impact?
- Was coordination across technical, business, legal, and communications effective?
- Did vendors meet obligations and coordination timelines?
- Did recovery meet business requirements?
- Which controls need modification and what risks remain?

### 20.2. Do Not Turn Reviews into Blame-Seeking

Reviews must focus on events, decisions, systemic conditions, and improvement opportunities. Where signs of intentional violations arise, handle them under separate investigative processes; do not infer personal liability solely from incident outcomes.

### 20.3. Action Plan

Each finding requires:

- Issue description and evidence.
- Root cause or hypothesis to verify.
- Corrective/preventive action.
- Owner and approver.
- Priority, deadline, and resources.
- Completion criteria and effectiveness check method.
- Status, closure evidence, and residual risk.

### 20.4. Updating Governance Documentation

Review results may require updating playbooks, contact lists, authority matrices, dependency maps, risk registers, policies, contracts, or training programs. The IC must ensure findings reach the proper owners rather than sitting solely in a report.

## 21. Exercising Command Capabilities

Exercises test coordination and decision-making before a real incident occurs. Do not test technical steps alone; assess the IC's ability to maintain a situational picture and coordinate authorized decision-makers.

### 21.1. Exercise Formats

- **Tabletop exercise:** scenario-based discussion focusing on decisions, roles, and information.
- **Functional exercise:** teams execute parts of procedures and coordinate over simulated channels.
- **Technical simulation:** tests detection, investigation, isolation, and recovery in a controlled environment.
- **Crisis communication exercise:** tests approval and release of internal/external messages.
- **Handover exercise:** simulates IC handovers across shifts or severity changes.

### 21.2. IC Evaluation Criteria

- Time to activate and designate commander.
- Clarity of objectives and priorities.
- Ability to delegate and confirm accountability.
- Quality of SITREP and COP.
- Decision speed and rationale.
- Timely escalation capability.
- Completeness of decision logs.
- Cross-functional coordination quality.
- Ability to hand over without losing information.
- Completion rate of post-exercise actions.

### 21.3. Learning from Exercises

After exercises, document strengths, gaps, actions, owners, and deadlines. If missing IC alternates or outdated contact rosters are found, treat them as tracked governance issues with an owner.

## 22. Command Effectiveness Metrics

Metrics help evaluate whether command mechanisms support effective response. Never rely on a single metric to judge IC quality.

| Metric | Meaning | Notes |
|---|---|---|
| Time from detection to command activation | Organizational response speed | Compare across severity and incident types |
| Time to designate IC | Clarity of authority mechanism | Include cases requiring commander handover |
| Time to produce first SITREP | Speed of forming shared picture | Quality and accuracy outweigh raw speed |
| Percentage of actions with owner and deadline | Clarity of accountability | Check if actions are verified complete |
| Percentage of major decisions logged | Accountability | Assess rationale quality and decision-maker |
| Time to escalate when exceeding authority | Access to decision-makers | Check appropriateness of receiving tier |
| Handover completeness rate | Command continuity | Verify incoming IC understands and confirms status |
| Percentage of post-incident actions completed on time | Improvement effectiveness | Measure post-completion effectiveness verification |
| Percentage of exercises meeting objectives | Command mechanism readiness | Requires measurable goals and suitable scenarios |
| Count of conflicting or duplicated directives | Coordination quality | Analyze root causes in authority and channels |

Each metric needs a definition, data source, owner, measurement period, and action threshold. The goal is not minimizing time at all costs; fast decisions lacking rationale or proper authority can increase risk.

## 23. Practical Example: Coordinating a Suspected Customer Data Exposure Incident

An enterprise detects anomalous access activity on a customer care application service account. SOC verifies queries exceeding normal thresholds. It is unclear which data was viewed or exported; the customer care service is live and depends on this service account.

### 23.1. Activating Command

Per organizational criteria, the incident is escalated to a high tier due to potential customer data involvement and the service account's broad access scope. The on-call lead is designated IC. The IC opens a coordination channel, summoning the technical lead, SOC, service owner, IAM, privacy, legal, and scribe.

### 23.2. Setting Initial Objectives

- Determine access scope and potentially affected data.
- Prevent continued anomalous access.
- Preserve application, IAM, and data platform logs.
- Maintain customer care operations via a safe fallback option.
- Determine notification obligations and decision milestones.

### 23.3. Delegation

| Workstream | Owner | Deliverable |
|---|---|---|
| Investigation | Technical Lead and SOC | Timeline, indicators, access scope |
| IAM | IAM Owner | Account status, tokens, permissions, and revocation plan |
| Service Operations | Application Owner | Impact of locking account and fallback option |
| Data / Privacy | Privacy Lead and Data Owner | Data types, subject groups, and potential impact |
| Legal | Legal Counsel | Contractual, notification, and preservation obligations |
| Communications | Communications Lead | Internal messaging and drafts if needed |
| Recording | Scribe | SITREP, decisions, actions, and timeline milestones |

### 23.4. Containment Decision

The technical lead proposes revoking tokens and restricting account permissions. The service owner evaluates using a replacement account with least privilege to maintain operations. The IC asks to verify where the token is used, revocation impacts, and log preservation methods. An authorized executive approves if actions exceed delegated limits. Decisions and conditions are logged in the decision log.

### 23.5. Monitoring and Reporting

The IC requires updates on a consistent cadence. The SITREP distinguishes verified data from scope under investigation; it does not claim a leak occurred without evidence. Privacy and legal assess obligations based on confirmed facts. Communications prepares messages but releases only after proper approval.

### 23.6. Recovery and Closure

After revoking tokens, rotating credentials, narrowing privileges, and verifying monitoring, the technical team tests service operation. The business owner confirms stable operations. The IC verifies temporary permissions, evidence, notification obligations, and open actions. Once closure criteria are met, the IC closes the emergency command phase and transitions improvement actions to a tracked plan with owners.

This example shows the IC does not need to investigate queries or rotate tokens personally. The IC's role is maintaining shared objectives, coordinating specialists, ensuring decisions follow proper authority, and tracking until closure conditions are verified.

## 24. Common Pitfalls

- **Failing to designate a commander:** multiple teams make independent decisions and issue conflicting directives.
- **Choosing an IC solely by title:** the designee lacks the time, skills, or appropriate authority.
- **IC doing specialists' work:** the commander interferes in technical operations without sufficient specialist knowledge.
- **Failing to publish authority limits:** the response team does not know which decisions the IC may make.
- **Focusing solely on technology:** overlooking business, customer, privacy, and contractual obligations.
- **Lacking a common operating picture:** teams rely on different timelines, scopes, and hypotheses.
- **Failing to separate hypotheses from facts:** unverified info spreads as conclusion.
- **Meeting constantly without decisions:** meetings lack objectives, owners, and deadlines.
- **Failing to keep decision logs:** inability to explain post-incident why an action was chosen.
- **Neglecting evidence preservation:** emergency operations wipe logs or alter scenes undocumented.
- **Inconsistent communications:** multiple teams independently send external messages.
- **Delayed escalation:** the IC tries to handle issues exceeding authority or resources.
- **No formal handover:** incoming leads lack context and open decisions.
- **Closing incidents too early:** services resume while privileges, monitoring, or root causes remain unverified.
- **Failing to track post-incident actions:** lessons are recorded without owners or deadlines.
- **Relying on a single IC:** lacking alternates or succession training.

## 25. Self-Test Exercise

**Scenario:** An online service provider detects multiple anomalous access alerts on its customer management platform. SOC suspects a privileged account may be abused; operations wants to suspend certain features to restrict access; business fears suspension will disrupt customer transactions. The platform vendor is investigating a similar event in shared infrastructure. No evidence confirms data exfiltration yet.

Perform the following tasks:

1. Determine activation criteria and initial incident severity; list info to verify.
2. Designate a command structure and assign at least six appropriate workstreams.
3. Establish three initial response objectives.
4. Explain how the IC resolves disagreement between operations and business over suspending features.
5. Draft a brief SITREP distinguishing verified events, hypotheses, and missing information.
6. Identify decisions requiring logging and cases requiring escalation.
7. Outline coordination needs with the vendor, legal, privacy, and communications.
8. Propose recovery criteria, incident closure criteria, and post-incident review actions.

A sound approach designates a single IC and assigns technical lead, SOC, operations, business owner, legal/privacy, communications, and scribe. Initial objectives should focus on verifying scope, restricting anomalous access, and preserving evidence. The feature suspension decision must weigh impacts and alternatives, have proper authorized approval, and include review conditions. The SITREP must clearly state no evidence confirms data exfiltration; vendor event details must be independently verified. Recovery is confirmed only after permissions, configurations, monitoring, and business operations are checked.

## Conclusion

The Incident Commander is the central point accountable for overall response coordination, maintaining shared objectives, delegating responsibilities, managing information, and ensuring decisions are made within proper authority. Effective command requires advance preparation via policies, activation criteria, authority matrices, alternates, role structures, and communication channels. During an incident, the IC maintains a unified situational picture and coordinates containment, eradication, recovery, communications, and third-party coordination, while ensuring complete decision logs, evidence, and handovers. Post-incident, findings must become actions with owners, deadlines, and verification criteria to strengthen organizational resilience.

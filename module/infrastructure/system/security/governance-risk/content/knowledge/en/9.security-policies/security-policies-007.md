# Incident Response Policy

In the **Security Policies** chapter, an *incident response policy* governs how an organization prepares for, detects, reports, assesses, handles, and learns from information security incidents. The policy establishes objectives, scope, principles, roles, authorities, and minimum requirements so all units coordinate consistently when an event may affect assets, data, services, or business operations.

In the **SECURITY_GOVERNANCE_RISK** module, the incident response policy is part of risk governance. It links asset identification, impact assessment, response measure selection, and residual risk tracking to decisions by authorized parties. It also requires defining accountability and preserving sufficiently reliable evidence to support governance, compliance, and auditing.

## 1. What Is an Incident Response Policy?

An incident response policy is a governance-level document stating an organization's commitments and mandatory requirements when handling information security incidents. The policy answers key questions:

- Which assets, units, personnel, and vendors does the policy cover?
- Which events must be reported and when is an event classified as an incident?
- Who is responsible for intake, assessment, command, and action approval?
- Who has authority to isolate systems, suspend services, revoke credentials, or activate continuity plans?
- When must leadership, customers, partners, or regulatory authorities be notified?
- What evidence must be preserved and who is responsible for managing it?
- When is an incident considered resolved, and who tracks post-incident remediation?

The policy establishes general requirements and authorities. An *incident response plan* describes how the organization activates and coordinates response capabilities. Procedures or *playbooks/runbooks* provide concrete steps for specific incident types, such as ransomware, data exposure, account takeover, or denial-of-service attacks.

These three tiers must align: technical procedures must not exceed authority defined in the policy; the response plan must specify how to mobilize roles and resources; and the policy must be clear enough for practitioners to know their responsibilities and reporting lines.

## 2. Policy Objectives and Principles

The policy aims to reduce incident impact, sustain critical operations, protect people and data, meet applicable obligations, and enable safe recovery. It also helps the organization learn from incidents to reduce recurrence likelihood.

Foundational principles include:

1. **Timely reporting:** employees and vendors must know how to report anomalies without needing to complete full verification beforehand.
2. **Safety and impact reduction first:** protect people, contain spreading damage, and sustain essential services in defined priority order.
3. **Clear command authority:** designate an authorized person to coordinate, assign teams, and escalate decisions.
4. **Proportionate response:** select actions based on severity, blast radius, asset sensitivity, and risks introduced by the response action itself.
5. **Evidence preservation:** record source, timestamps, handlers, and any changes made to evidence.
6. **Controlled coordination:** connect technical teams, business units, legal, communications, HR, vendors, and leadership per assigned roles.
7. **Accurate information:** separate verified facts, hypotheses, and unknowns; only authorized spokespersons issue official statements.
8. **Safe recovery:** confirm root causes are addressed and necessary controls are active before restoring systems to full operation.
9. **Continuous improvement:** examine root causes, process weaknesses, and response effectiveness after every incident or exercise.

The organization should encourage good-faith reporting. Those discovering incidents must be guided on how to report and protect necessary information. A culture of blame or punishing reporters can cause incidents to be hidden and escalate damage.

## 3. Scope of Applicability

The policy must clearly state scope to prevent gaps when incidents span different units, systems, or vendors. Scope typically includes:

- Employees, managers, collaborators, and individuals granted access to organizational assets.
- Information systems, applications, endpoints, networks, cloud environments, and storage media.
- Data owned, processed, or entrusted to the organization for protection, including customer, employee, and partner data.
- Business processes and critical services, including those dependent on third parties.
- Vendors, outsourcers, and partners with contractual reporting or coordination duties.
- Office, remote, mobile, and other operating environments.

Define how incidents outside infrastructure directly managed by the organization are handled when they may impact organizational data or services. Vendor contracts should specify points of contact, notification methods, coordination timelines, evidence request rights, and investigation support duties to the extent permitted by law.

## 4. Distinguishing Events, Alerts, and Incidents

Not every alert is an incident, but all suspicious signs must be evaluated against agreed criteria.

- **Security event:** an observation or activity related to information security, such as a login, configuration change, or data transfer.
- **Alert:** a signal generated by a person or system when a notable condition is detected. An alert may be a true positive or false positive.
- **Security incident:** one or more confirmed or reasonably substantiated events indicating that confidentiality, integrity, availability, or another security requirement has been compromised, or posing a significant risk of impacting the organization.
- **Data breach:** a form of incident involving unauthorized access, disclosure, alteration, loss, or processing of data under applicable definitions and obligations.

The organization must define classification criteria suited to operations and legal/contractual requirements. Do not wait for absolute proof before opening an incident record; initial information may be incomplete and updated during investigation.

For example: one failed login may just be an event. Multiple anomalous logins from unfamiliar locations may trigger an alert. When evidence shows an account was compromised and used for unauthorized data access, the event must be managed as an incident.

## 5. Severity Classification and Prioritization

Classification helps mobilize appropriate resources and decide escalation levels. Evaluation may consider:

- Sensitivity and volume of affected data.
- Criticality of impacted systems or processes.
- Scope of affected users, customers, partners, or locations.
- Service disruption level and expected recovery time.
- Potential for lateral spread, persistent unauthorized access, or recurrence.
- Financial, legal, contractual, human safety, and reputational impact.
- Ability to meet notification obligations or mandatory deadlines.
- Certainty of current facts and risk of delaying action.

Example of a four-level model:

| Level | Reference Characteristics | Governance Handling |
|---|---|---|
| Critical | Major impact on critical services, widespread sensitive data, multiple units, or risk of severe harm | Activate senior response command, notify leadership per thresholds, mobilize priority resources, and evaluate notification obligations |
| High | Signs of intrusion or significant disruption affecting important systems or protected data | Prioritize investigation and appropriate containment, escalate to risk owners and functional leaders |
| Medium | Limited scope, compensating controls exist, and no major impact on critical operations observed | Assign to handling team, track deadlines, and update records |
| Low | Minor potential impact or alert needing verification, no evidence of significant compromise | Log, analyze per procedure, and close when substantiated |

These levels are examples. The organization must define measurement thresholds, response times, approvers, and escalation triggers. An incident can be upgraded when new evidence emerges. Avoid relying solely on a single composite score if it masks severe impact in one dimension, such as sensitive data or legal obligations.

## 6. Roles and Responsibilities in Incident Response

The policy must separate who commands, who executes, who advises, and who holds approval authority. Job titles vary by organization, but the following functions typically need clear assignment.

| Role | Response Responsibilities |
|---|---|
| Board or designated committee | Oversee critical incidents at the governance level, review decisions exceeding authority, and require accountability |
| Executive management | Ensure resources, decide business priorities, approve actions within authority, and coordinate units |
| Incident commander | Coordinate response, set objectives, assign teams, manage situational picture, and escalate decisions |
| InfoSec team / CSIRT | Conduct technical analysis, investigation, scoping, propose and execute approved response measures |
| System or service owners | Assess business impact, provide system knowledge, and coordinate isolation and recovery |
| Data owners | Identify data types, sensitivity levels, impact, and protection requirements |
| Risk owners | Assess residual risk, propose options, and decide within delegated limits |
| Legal and compliance | Advise on legal, contractual, record-retention, and notification obligations |
| Privacy / data protection | Assess personal data impact and coordinate related obligations |
| Communications and customer relations | Prepare approved messaging, manage channels, and respond to stakeholders |
| Human resources | Support employee, account, behavioral, and internal communication matters |
| Vendors | Report, preserve information, and coordinate handling per contract |
| Internal audit | Independently evaluate post-incident per audit scope and charter |

The incident commander needs clear coordination authority. However, command authority does not automatically include accepting business risk, making external public disclosures, or making legal commitments. Those decisions belong to properly authorized roles.

The organization must maintain backups when primary role holders are unavailable. Contact lists, activation channels, and emergency access must be tested periodically to avoid single-person dependency.

## 7. Phases of the Response Process

Policies typically require maintaining a consistent response lifecycle. Phases may occur iteratively or in parallel depending on the situation.

### 7.1. Preparation

Pre-incident preparation includes:

- Designating response teams, incident commanders, and alternates.
- Building plans, procedures, and playbooks for priority scenarios.
- Maintaining inventories of systems, assets, owners, and criticality.
- Establishing normal and emergency reporting channels, plus backup comms if primary channels are affected.
- Preparing investigation, evidence preservation, backup, and recovery tools.
- Agreeing on contacts with vendors, partners, and external support providers.
- Training, conducting exercises, and testing resource mobilization.
- Identifying relevant legal, contractual, and record-retention requirements.

### 7.2. Detection and Reporting

Incidents may be detected via monitoring systems, vendor alerts, or reports from employees, customers, partners, or external agencies.

Reporters must provide at minimum:

- Discovery time and reporter identity.
- Involved systems, accounts, data, or locations.
- Observed indicators and detection source.
- Known or suspected impact.
- Initial actions taken.
- How to contact the reporter again.

The policy must define routine and emergency reporting channels, including alternatives if email or collaboration platforms are disrupted. Reporters do not need to investigate on their own or delete traces before notifying.

### 7.3. Intake, Verification, and Triage

The intake team creates an incident record, checks initial information, and decides whether to activate the response process. Triage must record rationale, severity level, preliminary scope, confidence level, and approver.

When information is insufficient, the record should note an undetermined status and a plan to gather additional data. Severity must be re-evaluated as scope or impact changes.

### 7.4. Containment and Isolation

The objective is to limit spread and reduce damage. Measures may include isolating devices or network segments, revoking login sessions, disabling exposed credentials, blocking attack indicators, or suspending a function.

Containment must weigh operational and evidence impacts. Urgent actions must follow approved authority, be logged, and be coordinated with system owners. Do not abruptly power off systems or delete data if doing so could destroy evidence or hinder investigation, unless needed to protect human safety or prevent severe harm and decided under emergency mechanisms.

### 7.5. Eradication of Cause and Entry Points

Once scope is controlled, technical teams identify and remove root causes—such as malware, compromised accounts, misconfigurations, vulnerabilities, or improper access. Inspect related systems to verify whether threat actors or weaknesses persist elsewhere.

Closing an alert or deleting one suspicious file is insufficient to conclude the incident is eradicated. Substantiated evidence must show entry vectors, unauthorized access, and causal conditions have been adequately addressed.

### 7.6. Recovery and Safe Confirmation

Recovery must follow business priorities and continuity plans. Before returning systems to full operation, verify:

- Incident root cause and scope are addressed at an acceptable level.
- Systems are restored from trusted sources.
- Accounts, keys, configurations, and access rights are verified.
- Enhanced monitoring is established where needed.
- Service owners confirm operational criteria and data quality.
- Residual risk is evaluated and accepted by the proper authority.

Service restoration does not mean all risks have vanished. If weaknesses or interim measures remain, record the owner, deadline, and remediation conditions.

### 7.7. Closure and Lessons Learned

When emergency response activities conclude, finalize the record and transition to tracking post-incident actions. Post-incident reviews should examine:

- What happened and the timeline.
- Affected assets, data, systems, and stakeholders.
- Direct causes and root causes.
- Which controls worked, failed, or were missing.
- Which decisions were effective, delayed, or lacked information.
- Whether notifications and coordination met requirements.
- Needed improvements, accountable owners, and deadlines.
- Residual risks and follow-up acceptance or treatment decisions.

Lessons learned should focus on improving systems and processes. Merely looking for individuals to blame risks overlooking design, resourcing, training, or governance root causes.

General response flow:

~~~mermaid
flowchart TD
    A["Preparation"] --> B["Detection and reporting"]
    B --> C["Intake, verification, and triage"]
    C --> D["Containment and isolation"]
    D --> E["Eradication of cause"]
    E --> F["Recovery and safe confirmation"]
    F --> G["Closure and lessons learned"]
    G --> H["Update risks, policies, and controls"]
    H --> A
    C -->|New info or higher severity| D
    F -->|Safety criteria not met| D
~~~

## 8. Incident Notification and Coordination

The policy must distinguish notification streams:

- **Internal notification:** to the incident commander, executive management, risk, system, and data owners, and affected units.
- **Customer and partner notification:** executed by authorized roles per contracts and communication plans.
- **Regulatory notification:** evaluated and executed by legal, compliance, or designated functions per applicable obligations.
- **Public notification:** only authorized spokespersons or delegated authorities may release official statements.

Notification deadlines must follow laws, industry regulations, contracts, and involved data types. Do not use a single internal deadline to replace evaluating each obligation. Legal and data protection functions must engage early whenever external notification duties may arise.

Messaging must be accurate, consistent, and updated based on evidence. When root cause or scope is not yet fully established, clearly state what is known, what is under investigation, and expected next update time. Avoid speculation, blame, or publishing technical details that could increase risk.

## 9. Evidence Preservation and Incident Record Management

Evidence may include system logs, data copies, state snapshots, alerts, emails, relevant credentials, change records, interview notes, and analysis results.

The policy must require:

- Recording evidence source, collector, timestamp, and collection method.
- Maintaining originals or controlled copies, minimizing actions that alter data.
- Logging transfer, access, analysis, and storage of evidence.
- Protecting integrity, confidentiality, and traceability.
- Synchronizing system clocks or noting time skew that could affect investigation.
- Restricting record access by role and business need.
- Retaining records per policy and legal, contractual, or investigative obligations.
- Applying special preservation holds when legal requirements or disputes arise.

For digital evidence, hashes, read-only copies, and *chain of custody* logs help prove integrity. Collection methods must fit the device, system, and investigation needs. If an incident may lead to litigation or formal investigation, coordinate with specialists and legal before taking actions that could alter evidence.

An incident record should include an ID, discovery time, reporter, classification, involved assets, timeline, decisions, actions, evidence, notifications, impact, recovery status, and post-incident actions.

## 10. Exceptions, Emergency Authority, and Risk Acceptance Decisions

Incidents may require actions outside routine procedures. The policy must define:

- Who holds authority to activate emergency privileges and under what conditions.
- Who may isolate systems, revoke access, or suspend services.
- How rationale, scope, timestamps, and approvers are recorded.
- When additional notifications or approvals are required.
- Validity duration and review methods for emergency measures.
- How risks introduced by response actions are evaluated.

Residual risk acceptance decisions must follow risk appetite and the delegation matrix. The incident commander can decide technical actions within assigned authority, but does not automatically hold authority to accept long-term business impacts or waive legal obligations.

If an exception is needed, the record must state rationale, risk, compensating controls, approver, duration, and termination conditions. Emergency exceptions must undergo post-audit within an organization-defined timeframe.

## 11. What Should the Policy Stipulate?

An incident response policy can be structured into the following sections:

| Component | Content to Define |
|---|---|
| Purpose and commitment | Objectives to reduce impact, protect assets, and sustain operations |
| Scope | Covered people, systems, data, locations, and vendors |
| Terms and classification | Definitions of event, alert, incident, data breach, and severity levels |
| Principles | Timely reporting, proportionate response, evidence preservation, and safe recovery |
| Roles and authorities | Reporters, commander, response teams, owners, and approvers |
| High-level process | Preparation, detection, assessment, containment, eradication, recovery, and lessons learned |
| Notification and coordination | Reporting lines, external contacts, spokespersons, and deadline requirements |
| Evidence and records | Collection, preservation, access, retention, and chain of custody |
| Exceptions and emergency rights | Activation conditions, boundaries, post-audit, and risk acceptance |
| Training and exercises | Competency requirements, frequency, and outcome evaluation |
| Monitoring and reporting | Metrics, thresholds, frequency, and report recipients |
| Policy review | Owner, approver, review cycle, and update triggers |

The policy should be concise enough for governance approval and for users to understand obligations. Detailed technical instructions belong in plans and playbooks so they can be updated as technologies or threats evolve without revising the high-level policy for every operational detail.

## 12. Policy Governance, Approval, and Review

The policy needs a clear owner, drafter, consulted parties, and approving authority. A typical mechanism includes:

1. InfoSec or risk management drafts based on objectives and applicable requirements.
2. Business, system, and data owners confirm scope and operational impact.
3. Legal, compliance, and data protection review relevant obligations.
4. Executive management or a committee reviews and recommends per governance rules.
5. Proper authority approves and sets the effective date.
6. Policy owner communicates, trains, and monitors execution.
7. Periodically evaluate effectiveness and submit for approval upon material changes.

The policy must be reviewed on the scheduled cycle and upon serious incidents, legal changes, critical service shifts, vendor changes, or audit findings showing current rules are no longer suitable.

Each version requires an ID or version number, effective date, approver, change history, owner, and next review date. Expired versions must be clearly marked to prevent accidental use.

## 13. Training and Exercises

The policy is only useful when stakeholders know how to fulfill their obligations. Training must be role-based:

- Employees know indicators to report, reporting channels, and details to provide.
- Support teams know intake, initial triage, and escalation procedures.
- Technical teams know evidence preservation, isolation, and recovery procedures.
- Commanders know coordination, prioritization, and decision escalation.
- Leadership knows approval, notification, and oversight responsibilities.
- Legal, communications, and privacy know how to coordinate on external obligations.

Exercises may include *tabletop exercises*, communication drills, technical incident simulations, or recovery exercises. After each exercise, document objectives, participants, timing, decisions, bottlenecks, and improvement actions.

Do not merely count training sessions. Evaluate whether participants correctly recognize scenarios, report via proper channels, understand authorities, and execute their roles.

## 14. Measuring Incident Response Effectiveness

Metrics must reflect speed, quality, impact, and learning capability. Examples:

| Category | Reference Metric | Interpretation |
|---|---|---|
| Detection | Mean time from incident start to detection (MTTD) | Evaluates monitoring and recognition capability |
| Response | Time from intake to owner assignment or action start (MTTA) | Evaluates mobilization and assignment speed |
| Containment | Time from incident confirmation until spread is controlled | Evaluates containment effectiveness |
| Recovery | Time to restore service to defined operational levels | Evaluates resilience capability |
| Impact | Number of affected services, data records, or customers | Tracks real-world consequences |
| Record quality | Percentage of records with complete timeline, decisions, and evidence | Evaluates traceability and audit readiness |
| Learning | Percentage of post-incident actions completed on time; repeat incidents with same cause | Evaluates improvement and root-cause remediation |
| Exercises | Percentage of exercise objectives met; unresolved bottlenecks | Evaluates readiness level |

MTTD, MTTA, and recovery time require consistent definitions for start times, end times, and handling prolonged or late-detected incidents. Averages can obscure severe incidents, so also track percentiles, severity levels, and trends.

Do not set time targets that pressure teams to skip verification, evidence preservation, or impact assessment. Metrics must be read alongside handling quality and residual risk levels.

## 15. Example: Responding to Ransomware and Suspected Data Exposure

An enterprise receives alerts that multiple file servers are being encrypted anomalously. Several users lose access to data, and monitoring detects outbound data transfers prior to encryption. The systems may hold customer information and business records.

Under the policy, the intake team opens an incident record and notifies the incident commander. The commander assigns an initial Critical severity due to potential impact on sensitive data and essential operations. Executive management, system owners, data owners, legal, privacy, and communications are mobilized along defined lines.

Key actions include:

1. **Verification and scoping:** the response team checks alerts, servers, accounts, and exfiltration indicators; distinguishes verified facts from hypotheses.
2. **Containment:** isolate affected systems per approved authority, protect backup systems, and evaluate revoking potentially exposed credentials.
3. **Evidence preservation:** capture logs, forensic copies, timeline, alert sources, and records of actions taken.
4. **Impact assessment:** data owners identify data types; service owners assess disruption; legal and privacy evaluate notification obligations.
5. **Eradication:** technical teams identify entry vectors, remove malware, fix vulnerabilities or compromised accounts, and check related systems.
6. **Recovery:** restore from trusted backups after verifying the environment, access rights, and monitoring controls.
7. **Communication:** authorized spokespersons provide verified updates to stakeholders per applicable requirements and deadlines.
8. **Lessons learned:** analyze root causes and weaknesses in backups, network segmentation, identity management, monitoring, and escalation procedures.

If residual risk exceeds appetite, the risk owner must escalate to the proper authority for decision. Successfully restoring servers is not enough to close the incident if unauthorized data access scope remains undetermined or notification obligations remain unresolved.

The final record must show the timeline, decisions, approvers, evidence, impacts, recovery status, and corrective actions. Actions must have owners and deadlines tracked to completion.

## 16. Common Pitfalls When Building the Policy

- **Describing only technical tools:** policy fails to specify who holds decision authority, who reports, and who is accountable.
- **Missing definitions and triage criteria:** teams evaluate the same event differently.
- **Requiring full verification before allowing reports:** slows detection and increases impact.
- **Failing to designate commanders and alternates:** response stalls when primary leads are unavailable.
- **Unclear emergency authority:** response teams do not know how far they can isolate or halt operations.
- **Omitting vendors:** third-party incidents are not reported or coordinated on time.
- **Overlooking notification obligations:** risks missing legal or contractual deadlines.
- **Failing to preserve evidence:** rushed actions destroy data needed for investigation or auditing.
- **Recovering too early:** systems return to service while root causes or unauthorized access persist.
- **Failing to track post-incident actions:** lessons are noted but never converted into owned improvements.
- **Measuring effectiveness by speed alone:** ignores investigation quality, impact, and residual risk.
- **Unreviewed policies:** content grows misaligned with current systems, vendors, or requirements.

## 17. Self-Check for an Incident Response Policy

When drafting or reviewing a policy, check:

1. Are purpose, scope, covered people, and assets clear?
2. Do events, alerts, incidents, and data breaches have definitions and triage criteria?
3. Are there routine and emergency reporting channels, including when primary comms are disrupted?
4. Are incident commanders, response teams, alternates, and approvers designated?
5. Are authorities to isolate, suspend services, revoke access, and activate continuity clearly bounded?
6. Does the process cover detection, assessment, containment, eradication, recovery, and lessons learned?
7. Are notification obligations to customers, partners, and authorities evaluated on time?
8. Does evidence have provenance, timelines, custodians, and access controls?
9. Do residual risks and exceptions have approvers, durations, and review conditions?
10. Are there plans for training, exercises, measurement, and policy updates?

An effective incident response policy enables coordinated action under incomplete information and high time pressure. When scope, authority, processes, notifications, and evidence are defined beforehand, the organization can reduce impact, recover safely, and turn incident lessons into stronger risk governance.

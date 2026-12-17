# Incident Severity

## Learning Objectives

After this lesson, learners will be able to:

- Explain incident severity and its role in information security incident governance.
- Distinguish severity from priority, urgency, and the impact level of a service request.
- Assess incidents based on impact to data, systems, services, people, obligations, and business operations.
- Apply classification criteria and thresholds to determine incident severity consistently.
- Escalate, mobilize appropriate roles, and adjust severity as new information emerges.
- Record rationale, decisions, timestamps, and supporting evidence for classification.

## 1. What is Incident Severity?

**Incident severity is an assessment of the scale and actual or potential impact of an incident on the organization, data, systems, services, customers, and related obligations.** This level helps the organization determine the required response level, which management tiers must participate, what resources to mobilize, and the level of communication.

In information security risk governance, an incident can affect the confidentiality, integrity, or availability of information and systems. An incident can also disrupt operations, affect customers, trigger notification obligations, or create legal, financial, and reputational risks. Severity classification enables the organization to respond according to impact rather than relying solely on alert type or the technical name of an event.

For example, two anomalous login alerts can have different severity levels. An alert on a test account with no data access permissions may only require investigation via standard procedures. A similar indicator on an administrative account with access to critical systems requires higher-level review due to greater potential impact, even before unauthorized data access is confirmed.

Severity is a governance assessment based on evidence and agreed criteria. It can change during an investigation as scope, consequences, or potential spread become clearer. The initial level should be sufficiently cautious to trigger an appropriate response; downgrading requires rationale and confirmation by an authorized person.

## 2. Distinguishing Severity, Priority, and Urgency

These terms are often used together but answer different questions.

| Concept | Primary Question | Meaning |
|---|---|---|
| Severity | How serious is the incident? | Assessment of the actual or potential impact of the incident. |
| Priority | Which work needs to be handled first? | Order of allocating resources and tasks relative to other incidents. |
| Urgency | How quickly is action needed? | Time sensitivity before impact grows or the window to act closes. |
| Business impact | Which operations and objectives are affected? | Description of consequences for processes, customers, revenue, obligations, and services. |

A high-severity incident usually requires high priority, but handling order also depends on timing, spread potential, and concurrent incidents. For example, two incidents of the same severity may require different handling priorities if one is ongoing and the other is already isolated.

Urgency is not synonymous with severity. A moderate-impact error spreading rapidly may require immediate action. Conversely, a severe incident that has been isolated may still require deep investigation and executive management, even though immediate time pressure has decreased.

Organizations must define separate fields for severity, priority, and handling status in ticketing or incident management systems. A single label should not be used to replace them all.

## 3. Principles of Severity Classification

A useful classification model must be consistent, easy to apply under incomplete information, and defensible post-incident.

### Base on Impact, Not Just Event Type

Event names such as malware alert, account compromise, or service outage are insufficient to determine severity. Assets, data, privileges, scope, and related consequences must be examined. The same event type can produce different impacts on different systems.

### Consider Both Actual and Potential Impact

When sufficient evidence is lacking, do not assume zero impact. If a privileged account shows signs of compromise, the organization must consider the possibility that the account was used to access or modify systems, while clearly recording what is confirmed and what remains under investigation.

### Use Clear Escalation Thresholds

Criteria such as impact on sensitive data, critical systems, large customer counts, human safety, or mandatory obligations can automatically require escalation. A low average score should not override a critical threshold.

### Err on the Side of Caution When Information Is Incomplete

If scope is undetermined but credible indicators of severe impact exist, provisionally classify at a level sufficient to mobilize a response and review once evidence arrives. Label this level as preliminary to avoid mistaking it for confirmed impact.

### Record Rationale and Decision-Makers

Each classification or severity change requires rationale, timestamp, assessor, approver if needed, and evidence sources. This supports coordination, auditing, and lessons learned.

### Separate Classification from Blame

Severity describes the impact of the incident, not the fault level of an individual or department. Do not lower severity out of concern for a unit's metrics, or raise severity to assign blame to a team.

## 4. Impact Dimensions to Assess

No single factor fully reflects an incident's severity. Assessors should examine multiple dimensions, select relevant ones, and record evidence.

### Confidentiality

Assess the likelihood that information was viewed, disclosed, or transferred to unauthorized persons. Examine data type, record count, sensitivity, recipients, copyability, and evidence of access.

For example, re-disclosure of public data has a different impact than identity data, HR records, financial information, or trade secrets.

### Integrity

Assess the likelihood that data, configurations, transactions, or software were altered without authorization or corrupted. Examine which data is affected, whether it can be detected and restored, and which business decisions may have relied on incorrect data.

For example, unauthorized modification of payout account details can have high impact even if few records were altered.

### Availability

Assess the extent of disruption or degradation of systems and services, number of affected users, duration of disruption, availability of fallback options, and alignment with RTO/RPO.

For example, a brief outage of a non-critical internal system may have lower impact than disruption to a payment system or essential service.

### Impact on People and Customers

Consider potential impact on rights, safety, privacy, service accessibility, or experience of customers, employees, and partners. An incident involving few systems that directly impacts a vulnerable group or an essential service can still be severe.

### Operational and Business Impact

Assess which processes are disrupted, continuity capability, dependencies, recovery costs, transaction losses, and impact on objectives. Do not measure system downtime alone; examine whether business operations actually halted or if workarounds exist.

### Legal, Regulatory, and Contractual Obligations

Examine data types, the organization's role, geographic scope, contract clauses, notification deadlines, and record preservation obligations. Do not independently conclude an event is a legal violation based solely on technical indicators; refer to legal/compliance for assessment against applicable sources.

### Financial and Reputational Impact

Estimate response, recovery, compensation costs, revenue loss, and impact on trust. Use organization-approved financial thresholds if available; avoid inventing a generic dollar figure misaligned with company size and industry.

### Spread Potential and Dependencies

Consider whether the incident can affect other systems, subcontractors, other customers, or shared components. Scope may be unconfirmed, yet architectural dependencies can raise potential impact.

## 5. Additional Factors: Scope, Time, and Controllability

In addition to impact types, assess:

- **Scope:** number of affected users, records, systems, locations, customers, or units.
- **Time:** start time, duration, time to detect, and rate of progression.
- **Status:** ongoing, isolated, partially restored, or controlled.
- **Recoverability:** whether usable backups, fallback options, and recovery capability within targets exist.
- **Certainty:** what is confirmed, what is estimated, and what is unknown.
- **Recurrence:** whether the incident repeats or indicates foundational control failure.
- **Detectability:** whether the organization has sufficient logs and data to determine scope.
- **Dependencies:** whether vendors, platforms, or shared services are involved.

Missing data does not necessarily make severity lower. If the organization cannot determine scope due to missing logs, that very lack of observability may increase uncertainty and require escalation.

## 6. Multi-Tier Severity Model

Organizations often use three to five levels to balance simplicity with differentiation. The table below is a reference four-tier model; names, thresholds, and examples must be tailored to industry, size, risk appetite, and internal requirements.

| Level | Label | General Description | Reference Governance Response |
|---|---|---|---|
| SEV-1 | Critical | Very large impact or direct threat to critical data/systems, many customers, essential operations, human safety, or major obligations; incident may be spreading. | Activate executive incident command, mobilize cross-functional teams, brief leadership on short cadence, and evaluate notification obligations immediately. |
| SEV-2 | High | Significant impact on important services, sensitive data, privileged accounts, or a group of customers/units; requires multi-team coordination and risks expansion. | Escalate to management, designate coordination lead, prioritize resources, and monitor progression closely. |
| SEV-3 | Moderate | Limited impact, single system or user group affected; controls or workarounds exist, but coordinated handling is required. | Assigned team handles per procedure, notifies service owner, and updates at defined milestones. |
| SEV-4 | Low | Minor impact, narrow scope, no signs of affecting critical data or services; already controlled or manageable via routine process. | Record, handle within assigned team, monitor, and aggregate trends. |

### Qualitative Threshold Examples

| Impact Dimension | SEV-1 | SEV-2 | SEV-3 | SEV-4 |
|---|---|---|---|---|
| Data | Signs of widespread loss/disclosure/modification or very high-impact data. | Sensitive data or significant volume may be affected. | Small data scope, limited and controlled impact. | No evidence of affected data; contained event. |
| Service | Essential service or multiple critical services significantly down. | Important service noticeably degraded or fallback options limited. | One function disrupted but workarounds exist. | Minor impact, no significant operational effect. |
| Customers/Users | Widespread impact or risk of severe consequences. | Significant group or key customers affected. | Some users affected within a narrow scope. | Very limited impact or unconfirmed effect. |
| Obligations | Likely triggers major obligation or very short deadline requiring executive action. | Likely creates notification/compliance obligation requiring urgent assessment. | Needs obligation review with no signs of major impact yet. | No emerging obligations seen; still record if needed. |
| Spread | Incident actively spreading or likely to affect multiple environments/units. | Potential to spread to other systems or stakeholders. | Scope contained but requires ongoing monitoring. | Contained within a small scope. |

Do not apply the table as a mechanical point sum. One particularly severe impact can dictate the severity level even if other dimensions are low. Conversely, several moderate impacts combined can make the overall situation more severe than each factor alone.

## 7. Scoring Methods and Level Transition Rules

Some organizations use scoring scales to support consistency. If used, criteria, weights, thresholds, and handling of unknown data must be defined prior to an incident.

### Scoring by Impact Dimension

Each dimension can be scored from 1 to 4, where 1 is low and 4 is very high. Dimensions may include confidentiality, integrity, availability, customers, obligations, financial, and spread. Assessors must record rationale for each score and evidence sources.

Do not take a simple average and treat it as severity by default. For example, an incident with very high impact on sensitive data but low operational impact may still require SEV-1 or SEV-2 depending on organizational thresholds. Averaging can dilute critical impact dimensions.

### Using the "Highest Substantiated Level" Rule

A cautious approach is determining severity by the highest substantiated impact dimension, then reviewing context and combined factors. If a mandatory threshold is met, apply the corresponding minimum level. This rule prevents low scores on less relevant dimensions from reducing the severity of a critical impact.

### Handling Unknown Information

When information is missing, record confidence levels and needed investigation. If credible indicators of high impact exist, provisionally assign a high level to mobilize a response; review later when evidence clarifies. Do not automatically score "undetermined" fields as low.

### Mandatory Escalation Thresholds

Organizations can define conditions that always require escalation, regardless of total score:

- Signs of compromise of privileged accounts or core security mechanisms.
- Potential unauthorized access to sensitive data, personal data, or trade secrets.
- Critical services exceeding approved disruption thresholds.
- Potential impact on human safety or essential operations.
- Potential notification obligations with short deadlines.
- Incidents affecting multiple units, customers, or vendors.
- Inability to determine scope due to missing critical evidence alongside signs of spread.

Thresholds must be approved in procedures and linked to the escalation matrix. On-call staff should not independently downgrade severity due to lack of evidence if escalation conditions are met.

## 8. Initial Classification Process

Initial classification must happen quickly enough to trigger a response while maintaining minimum justification.

```mermaid
flowchart TD
    A[Receive alert or incident report] --> B[Verify initial information]
    B --> C[Identify related assets, data, and services]
    C --> D[Assess impact dimensions and scope]
    D --> E[Check mandatory escalation thresholds]
    E --> F[Propose preliminary severity and confidence]
    F --> G{Immediate escalation needed?}
    G -->|Yes| H[Activate corresponding roles and resources]
    G -->|No| I[Assign handling per level]
    H --> J[Record decision and reassessment milestone]
    I --> J
    J --> K[Update severity when new evidence arrives]
```

Key steps:

1. **Intake:** record timestamp, reporting source, description, systems, and contact person.
2. **Preliminary verification:** distinguish alerts, events, and incident indicators; do not delay escalation if severe thresholds exist.
3. **Determine scope:** related assets, data, services, users, vendors, and environments.
4. **Assess impact:** examine relevant dimensions and potential impact.
5. **Check thresholds:** determine whether mandatory escalation conditions are met.
6. **Propose level:** record preliminary severity, confidence, assumptions, and missing information.
7. **Activate response:** notify appropriate roles, priority, and update cadence.
8. **Set reassessment time:** specify who updates severity and when to review next.

Initial classification need not wait for full investigation completion. The purpose is selecting an appropriate response while verification continues.

## 9. Reviewing and Changing Severity During Handling

Severity is a dynamic assessment. As new information emerges, the level may increase or decrease.

### When to Increase Severity?

- Additional affected systems, accounts, customers, or data are discovered.
- Unauthorized access, data exfiltration, or data modification is confirmed.
- Incident spreads to other environments or subcontractors.
- Fallback options fail or outage duration exceeds thresholds.
- Notification obligations or significant legal impacts are discovered.
- Initial controls fail, incident recurs, or containment fails.
- New evidence indicates greater potential impact than initially assessed.

### When Can Severity Be Decreased?

- Scope is verified smaller with credible evidence.
- Affected accounts or components are isolated with no signs of spread within an adequate inspection scope.
- Data is confirmed not accessed or modified per agreed investigation criteria.
- Services are restored and residual impact is controlled.
- Obligations and customer impact are fully assessed, with higher thresholds no longer met.

Downgrading severity requires caution. "No evidence found" does not always equal "did not happen," especially when logs are incomplete or retention does not cover the full period. Investigation limitations and authorized confirmation must be recorded.

### Severity Change Log

Each change must log previous level, new level, timestamp, decision-maker, rationale, new evidence, resource impact, and notified parties. If a change reduces update cadence or releases resources, confirm relevant teams have received the update.

## 10. Severity and the Escalation Process

Escalation is the transfer of information and coordination authority to an appropriate tier or team when an incident exceeds handling capacity, impact thresholds, or defined conditions.

The escalation matrix must state:

- Severity levels and activation thresholds.
- Person responsible for initial classification.
- Person authorized to confirm or change the level.
- Technical, business, and management teams to mobilize.
- Notification deadlines and contact channels.
- Incident commander and alternates.
- Update cadence, report format, and decision logging mechanism.
- Conditions for ending escalation or handing over to recovery.

Example role matrix:

| Level | Coordinating Role | Typical Participating Teams | Management Reporting |
|---|---|---|---|
| SEV-1 | Enterprise Incident Commander or designee | Information Security, SOC/IR, IT, Service Owner, Legal/Compliance, Privacy, Communications, Continuity Management, and relevant executives. | Executive leadership at defined cadence; consider activating crisis management. |
| SEV-2 | Incident Manager or Response Lead | Relevant technical teams, Service Owner, Information Security, Legal/Compliance as needed. | Unit leadership and Risk Owner. |
| SEV-3 | Assigned Operations/Response Lead | System teams, Application Owner, and necessary support. | Functional management per procedure. |
| SEV-4 | Assigned team or Service Desk | Handler and Asset Owner as needed. | Aggregated in operational reporting. |

This matrix is an example and must be tailored to size and structure. A small organization may combine roles, but must still clearly define decision-makers, executors, and those to be informed.

## 11. Severity and Incident Communications

Severity influences communication methods and frequency, but should not be used as the sole basis for all external notification decisions.

### Internal Communications

Recipients typically include the response team, service owners, leadership, legal/compliance, privacy, HR, vendor management, and customer support. Content must state current level, confirmed facts, unknowns, impact, actions, and next update milestone.

### Customer and Partner Notifications

Notification depends on impact, contracts, the organization's role, and applicable obligations. Content approval, data verification, and communications coordination are required. Do not send speculative information or disclose investigation details that could increase risk.

### Regulator or Individual Notifications

Obligations and deadlines must be verified by legal/compliance and privacy functions based on specific instruments, data types, geographic scope, and the organization's role. There is no single deadline applicable to every incident. High severity may increase urgency, but does not replace legal analysis.

### Updating When Severity Changes

When the level increases or decreases, notify roles whose decisions or actions are affected. Do not allow leadership to continue relying on an outdated severity report after conditions have changed.

## 12. Roles and Responsibilities in Classification

| Role | Severity-Related Responsibilities |
|---|---|
| Detector / Intake point | Report promptly, provide initial indicators and details; do not draw conclusions beyond authority. |
| SOC / Monitoring team | Verify alerts, provide technical data, identify preliminary scope. |
| Incident Manager / Incident Commander | Coordinate classification, confirm severity within authority, mobilize resources, and update decisions. |
| System / Service Owner | Assess impact on services, users, dependencies, and recoverability. |
| Data Owner | Assess data types, sensitivity, scope, and impact on data. |
| Legal / Compliance / Privacy | Assess obligations, notification criteria, preservation requirements, and legal risk. |
| Communications / Customer Relations | Prepare approved messaging and coordinate communication channels. |
| Authorized Leadership | Decide priorities, resources, risk acceptance, and enterprise-level actions. |
| Incident Scribe | Maintain timeline, decision log, severity changes, and action lists. |

Classifiers need access to necessary information and an understanding of criteria. If teams disagree, the incident commander or designated authority must make an interim decision, record dissenting views, and assign follow-up verification.

## 13. Severity Classification Records and Evidence

Records must enable future readers to understand why the organization chose a level, who decided, and what information was available at that time.

| Record Field | Content |
|---|---|
| Incident ID | Unique incident identifier. |
| Detection/intake time | Date, time, time zone, reporting source. |
| Description and event type | Indicators, systems, accounts, and related activities. |
| Assets/services | Owner, criticality, environment, and dependencies. |
| Data | Type, sensitivity, scope, and impact status. |
| Impact by dimension | Confidentiality, integrity, availability, customers, operations, obligations, financial, and reputation. |
| Initial severity | Level, timestamp, assessor, and confidence level. |
| Escalation thresholds | Which conditions were met and how applied. |
| Rationale/evidence | Logs, alerts, system confirmations, reports, and data sources. |
| Unknowns | Assumptions, investigation limitations, and verification plan. |
| Escalation decisions | Notified personnel, mobilized teams, and timestamps. |
| Change history | Prior/new level, rationale, new evidence, and approver. |
| Communication impact | Parties to notify, approver, and obligation assessment status. |

Not every field needs a conclusion at intake. "Under verification" may be recorded and updated. It is essential to distinguish unknown information from information inspected with no findings.

## 14. Comprehensive Example: Cloud Platform Administrative Account Incident

An organization uses a cloud platform to operate a customer portal. The monitoring team detects an anomalous login to a service provider administrative account. The account has privileges to modify environment configurations and view some customer data. Initially, it is undetermined whether unauthorized actions succeeded.

### Initial Classification

The intake team records timestamp, account, platform, and alert source. Because this is a high-privilege account capable of accessing customer data, the incident is provisionally classified as SEV-2 or the equivalent high tier in the internal model, and escalated for verification. This is a preliminary level based on potential impact, not a conclusion that data was accessed.

### Evidence Gathering

The IAM team and vendor verify account status, login history, and active sessions. Operations checks configuration changes; the data owner identifies data types accessible to the account. Legal/compliance and privacy evaluate obligation conditions if evidence of data access arises.

### Updating Severity

If verified that the account did not log in successfully, had no active sessions, and log coverage is sufficiently reliable, severity may be considered for downgrade upon authorized confirmation. If sessions are found to have accessed sensitive data or modified configurations affecting many customers, severity must increase per defined thresholds.

### Decision Record

The incident log must retain the initial level, impact dimensions, evidence, log limitations, escalation decisions, and rationale for level changes. Do not erase initial assessments when downgrading severity; the history demonstrates the organization responded cautiously based on information available at the time.

## 15. Other Scenarios Requiring Attention

### Ransomware or Malware Affecting Services

Severity must consider the number of affected systems and units, spread potential, data status, recoverability, disruption extent, and availability of fallbacks. Do not rely solely on alerted device count. A single critical server can have greater impact than many less critical endpoints.

### Limited Data Leakage

Record count is not the sole factor. Examine sensitivity, personal identifiability, recipient access rights, exposure duration, retrievability, and related obligations. A small amount of highly sensitive data can still create severe impact.

### Service Disruption

Assess which services are affected, which users cannot continue work, outage duration, cascading impacts, and recoverability. A non-critical internal page may be treated differently from payment, healthcare, or systems supporting essential operations.

### Vendor Incidents

Do not examine only the directly disrupted service. Check organizational data, subcontractors, shared components, remote access permissions, and the vendor's ability to provide evidence. If scope is unclear but indicators point to critical service impact, escalate early.

## 16. Monitoring Classification Quality

Organizations can use metrics to evaluate whether classification is consistent and supports effective response.

| Metric | Meaning | Notes |
|---|---|---|
| Time from intake to initial classification | Measures preliminary assessment speed. | Distinguish wait time for information from handling time. |
| Percentage of incidents classified within SLA | Measures adherence to procedural classification deadlines. | Analyze by severity and shift. |
| Severity change rate | Shows volatility of initial assessments. | Increases are not necessarily errors; check causes and initial info quality. |
| Rate of severity downgrades without new evidence | Flags insufficiently justified change decisions. | Sample review and check decision authority. |
| Percentage of incidents crossing thresholds without timely escalation | Measures escalation effectiveness. | This metric requires priority attention. |
| Percentage of records with sufficient classification rationale | Measures decision traceability. | Examine both evidence and unknowns. |
| Post-audit / post-incident reclassification rate | Indicates criteria or training may need improvement. | Analyze by incident type and unit. |

Metrics require definitions, data sources, owners, frequency, and thresholds. Do not set a goal of "zero severity changes"; classification must update as evidence changes. The goal is timely, substantiated, and documented decisions.

## 17. Common Pitfalls in Determining Incident Severity

- **Relying on alert names:** the same alert type can have vastly different impacts depending on involved assets and privileges.
- **Considering only confirmed impact:** ignoring potential impact when data is scarce delays response.
- **Using average scores to dilute severe impacts:** one critical dimension gets masked by several low ones.
- **Confusing severity with urgency:** fast action does not necessarily mean severe impact and vice versa.
- **Lacking escalation thresholds:** on-call staff decide by intuition, yielding inconsistent outcomes.
- **Downgrading due to lack of information:** "unknown" is treated as "no impact."
- **Failing to re-evaluate:** initial level stays in use even after scope and consequences change.
- **Failing to record rationale for changes:** inability to explain decisions to leadership or auditors.
- **Looking only at systems, ignoring data and people:** underestimating impacts on customers, employees, or obligations.
- **Ignoring third-party dependencies:** overlooking cascading impacts through vendors or shared components.
- **Equating service recovery with incident closure:** data, root causes, and obligations may remain unresolved.
- **Using severity to evaluate individual performance:** creates incentives to downgrade or conceal incidents.

## 18. Applied Exercise

An online ordering business receives three reports in the same shift:

- A non-critical internal application experiences a brief outage; users have a workaround.
- A production administrative account has an anomalous login; it is undetermined whether the session succeeded.
- A vendor reports an incident in a shared storage component; it is unclear whether the company's data lies within the affected scope.

**Tasks:**

1. Distinguish severity, priority, and urgency for each report.
2. Identify impact dimensions to assess and missing information.
3. Propose initial severity and explain rationale, assumptions, and confidence.
4. Determine conditions requiring immediate escalation despite unconfirmed full impact.
5. Assign roles and teams needed for verification.
6. List evidence to collect and when to re-evaluate severity.
7. Describe conditions that could raise or lower the level upon new information.
8. Identify content to record in the decision log and internal notifications.

**Analysis Hints:**

- The internal application with a workaround may have lower severity, but outage duration and dependent processes must be verified.
- A high-privilege administrative account must be treated cautiously; verify authentication logs, active sessions, configuration changes, and access scope.
- The vendor incident requires identifying related services, storage regions, data, and subcontractors; unclear scope does not mean zero impact.
- Initial levels must follow organizational criteria and thresholds; provisionally classify higher to mobilize teams when credible signs of major impact exist.
- When new evidence emerges, record prior/new level, rationale, decision-maker, and escalation impact.

## Key Takeaways

- Incident severity assesses the actual or potential impact of an incident on data, systems, services, people, obligations, and operations.
- Severity differs from priority and urgency; maintain these fields separately.
- Assess multiple dimensions: confidentiality, integrity, availability, customers, operations, obligations, financial, reputation, and spread potential.
- When information is incomplete, clearly document knowns/unknowns and apply escalation thresholds; never assume unknown means unaffected.
- A severity model requires criteria, thresholds, roles, deadlines, and corresponding responses.
- Do not use average scores to dilute a severe impact; apply mandatory thresholds and the highest substantiated level rule.
- Severity can increase or decrease with new evidence; every change must include rationale, decision-maker, and history.
- Records must link classification, evidence, escalation, communications, and decisions.

Consistent incident severity classification helps organizations mobilize the right resources, escalate promptly, and communicate substantiated impact. When criteria are clear, decisions are updated with evidence, and history is thoroughly recorded, incident response becomes transparent and better supports information security risk governance.

# Operational risk

## Introduction: operational risk arises from daily work

A customer support representative receives an urgent email, assumes the sender is a manager, exports customer data, and sends it to an external address. Another operations team deploys a network configuration change without full testing, disrupting transaction services. In another case, a cloud provider experiences a prolonged outage, leaving the organization unable to access systems even though internal infrastructure remains healthy. These three situations have different causes, yet all affect operations and can cause organizational loss.

These situations fall within **operational risk**: the risk of loss or failure to achieve objectives resulting from people, processes, systems, or external events. In information security governance, operational risk can lead to data exposure, data corruption, service disruption, loss of recovery capability, breach of obligations, or erosion of trust.

A **risk taxonomy** is a structured classification system that helps organizations describe and group risks using consistent criteria. A good taxonomy enables units to identify similar issues in a common language, aggregate data, compare exposure levels, assign owners, and report trends. Without a taxonomy, one unit might label the same situation a technology risk, another a people risk, and a third a compliance risk; aggregation and prioritization will lack accuracy.

In the **SECURITY_GOVERNANCE_RISK** module, classifying operational risk helps organizations identify assets, define risk appetite, assess impact, select treatments, and track residual risk. A taxonomy must tie to accountable roles, controls, metrics, and evidence to support both management decisions and audits.

## 1. What is operational risk?

Operational risk is the possibility of loss or adverse impact resulting from inadequate or failed internal processes, people, systems, or external events. Exact scope varies by industry and governance framework. In some financial risk frameworks, legal risk is included within operational risk, while strategic and reputational risks may be managed separately. An organization must clearly define boundaries in its own taxonomy.

In an information security context, operational risk can arise when:

- Employees make errors, lack skills, violate policies, or fall victim to social engineering.
- Approval, verification, handoff, or monitoring processes omit critical steps.
- Systems, software, infrastructure, or devices fail or are misconfigured.
- Data is inaccurate, altered without authorization, lost, or shared improperly.
- Vendors, partners, or external services fail to meet commitments.
- Physical events, natural disasters, power outages, fire, flooding, or connectivity disruptions affect operations.
- Technology or business changes are not properly evaluated, tested, and controlled.

Operational risk is not synonymous with an incident that has already occurred. Risk describes a potential future situation; an incident is an event that has happened; an active issue is an existing weakness or gap requiring remediation. These three concepts are related but must be recorded separately so the organization manages future exposure alongside current remediation.

### Operational risk, information security risk, and technology risk

These domains overlap without being identical:

| Concept | Focus | Example |
| --- | --- | --- |
| Operational risk | Loss from people, processes, systems, or external events | Entering incorrect payment data because reconciliation lacks a verification step. |
| Information security risk | Impact on confidentiality, integrity, availability, and information protection requirements | Account takeover leading to exposure of customer records. |
| Technology / ICT risk | Failure or weakness in technology, infrastructure, software, data, and ICT services | Storage failure causing loss of database access. |

An information security risk is often a subset of operational risk when its cause or event involves people, processes, systems, or external factors. However, not every operational risk is an information security risk. For example, manual reconciliation mistakes can cause financial loss without any security breach. Conversely, information security risks can trigger legal, reputational, or strategic consequences extending beyond operations.

## 2. Why is an operational risk taxonomy needed?

**Create a common language.** Units apply shared definitions and categories to describe similar situations, reducing discrepancies caused by naming habits or organizational silos.

**Identify blind spots.** A taxonomy prompts consideration of multiple cause and event categories, preventing teams from focusing solely on technical defects while overlooking people, processes, vendors, or physical conditions.

**Aggregate and compare.** Organizations can aggregate risk counts, losses, incidents, weaknesses, and controls by category, unit, asset, or service.

**Prioritize resources.** Classification highlights concentrated risk areas, heavily exposed assets, and priority control investments.

**Clarify accountability.** A taxonomy helps connect risks with process owners, asset owners, risk owners, and control functions.

**Track trends and root causes.** Consistent incident classification reveals recurring errors, systemic weaknesses, or overreliance on a single vendor.

**Support reporting and audit.** Structured records let managers trace why a risk was categorized a certain way, which assessment criteria were used, and which measures control it.

A taxonomy does not reduce risk by itself. Its value lies in enabling better identification, comparison, accountability assignment, and data-driven action.

## 3. Taxonomy structure: multi-dimensional classification

Do not try to force every risk into a single label. One situation typically involves multiple facets: cause, event, asset, process, and consequence. A practical approach is a multi-dimensional taxonomy where one primary dimension supports aggregation and other dimensions support analysis.

### 3.1. Cause dimension: people, processes, systems, and external events

This is the foundational classification grouping for operational risk:

| Cause category | Description | Information security examples |
| --- | --- | --- |
| People | Behavior, competence, errors, fraud, or lack of awareness | Employee emails wrong customer file; admin uses shared account; staff tricked into revealing credentials. |
| Process | Inadequate design, documentation, approval, handoff, or execution of processes | No recipient confirmation step before exporting data; permissions not reviewed upon internal transfer. |
| Systems / technology | Software, infrastructure, configuration, integration, data, or technical capability failures | Update defect breaks service; storage configured for public access; backup cannot be restored. |
| External events | Events beyond the organization's direct control | Vendor outage; natural disaster severing connectivity; external attack; widespread power outage. |

An event may involve multiple causes. For instance, an employee deploys a misconfiguration (people) because the change process lacks independent review (process) on a platform lacking guardrails against insecure configuration (systems). When classifying, choose the primary cause based on evidence and record contributing factors rather than forcing a single cause.

### 3.2. Event dimension: what could happen?

Grouping by event helps describe the type of failure or behavior that can cause loss. An operational taxonomy for information security may include:

| Event category | Description | Examples |
| --- | --- | --- |
| Internal fraud or privilege abuse | Insider intentionally misuses permissions or assets | Administrator copies customer data without authorization. |
| External fraud or attack | External actor deceives, intrudes, hijacks, or sabotages | Phishing leads to account takeover; ransomware encrypts servers. |
| Employment practices and personnel conduct | Acts or omissions involving employees, contractors, and working conditions | Departed employee retains active account; data handling rules violated. |
| Process and execution failure | Inadequate process, non-compliance, or missing verification | Wrong person grants approval; production change deployed without testing or rollback. |
| System and infrastructure disruption | Technology or service fails to operate as expected | Storage hardware failure, software bug, network outage, or capacity exhaustion. |
| Data and information processing error | Data lost, corrupted, duplicated, altered, or misused | Sync bug corrupts balances; data file sent to wrong recipient. |
| Asset and physical management | Physical assets or workspace lost, damaged, or accessed without authorization | Laptop lost; server room flooded; storage media stolen. |
| Vendors and third parties | Failure of external services, controls, or obligations | Vendor fails to report incident on time; SaaS service suffers outage. |
| Change and project management | Uncontrolled design, deployment, migration, or upgrade | Data migration lacks reconciliation; patch deployment causes prolonged outage. |
| Response and recovery | Organization fails to detect, contain, or recover within capability | Alerts go unaddressed; backups encrypted alongside primary systems. |

This catalog is a reference model. Organizations can tailor it by industry, scale, and objectives; avoid creating too many granular categories that confuse users or overlapping categories without disambiguation rules.

### 3.3. Affected asset and process dimension

A risk must be linked to specific assets or activities to pinpoint accountability and consequences. Categories may include:

- Data and information records.
- Applications, software, and integration interfaces.
- Compute, storage, network infrastructure, and endpoints.
- Identities, accounts, and access privileges.
- Business services and operational processes.
- Vendors, partners, and supply chains.
- Physical facilities, locations, and equipment.
- Monitoring, response, and recovery capabilities.

One risk can affect multiple assets. For example, failure of a centralized identity service can disrupt many applications even when those applications have no faults of their own. The taxonomy should capture dependencies so systems are not assessed in isolation.

### 3.4. Consequence dimension: what is impacted?

Consequences must be classified to evaluate impact against organizational objectives:

| Impact category | Assessment question | Examples |
| --- | --- | --- |
| Financial | Are there costs, lost revenue, or compensation liabilities? | Recovery, investigation, external specialist, or refund costs. |
| Operations / service | How long and how severely is a service or process disrupted? | Unable to process orders during peak hours. |
| Customers and individuals | How are customer rights, interests, or experiences affected? | Personal data exposed or customers locked out of accounts. |
| Legal and compliance | Are laws, regulations, contracts, or notification duties breached? | Missing applicable incident notification deadlines. |
| Reputation and trust | How severely is customer, partner, or market trust eroded? | Customers lose confidence following a data incident. |
| Human safety and environment | Are health, safety, or the environment affected? | Control system fault endangers operators. |
| Confidentiality, integrity, availability | Is information disclosed, altered, or unavailable? | Records exposed, transaction data altered, or access lost. |

A single event can produce multiple consequences. Do not select only “financial impact” if the event also affects customers, services, and legal obligations.

## 4. Multi-dimensional taxonomy in the risk register

A risk record should maintain separate classification fields to support multiple perspectives. Example:

| Field | Purpose | Illustrative value |
| --- | --- | --- |
| Risk ID | Unique identifier | OR-042 |
| Risk name | Short description | Unauthorized access to customer data via support account |
| Primary cause category | People / process / systems / external | Process |
| Contributing factors | Additional causes | People, systems |
| Event category | Type of event that may occur | Privilege abuse |
| Asset / process | Affected object | CRM, customer records, support process |
| Service / unit | Operational scope | Customer care service |
| Impact category | Potential consequences | Privacy, legal, reputation |
| Risk owner | Person accountable for monitoring | CRM service manager |
| Key controls | Existing measures | Named individual accounts, MFA, access logs |
| Inherent / raw risk level | Rating per methodology | High |
| Residual risk | Rating after considering controls | Medium |
| Treatment status | Plan status | Mitigating |

A record can carry multiple secondary tags, but should follow a rule for picking the primary category. For example, if an employee sends data to the wrong recipient due to a missing recipient check step, the organization might pick “process failure” as primary, tag “people” as a contributing factor, and tag “data disclosure” as the event/consequence category per its taxonomy.

Do not mix causes, events, and consequences in one flat list. “Phishing” is an attack method or event; “lack of training” is a contributing cause; “data exposure” is an event/consequence; “financial loss” is an impact type. Separating dimensions sharpens root cause analysis and control selection.

## 5. How to write a clear operational risk statement

A good risk description should state cause, event, and impact. A useful structure is:

**Because of [cause or condition], [event] may occur, leading to [impact on asset, service, or objective].**

Example:

> Because the access revocation process does not receive timely HR change notifications, accounts of employees who transferred departments may retain access to customer data, leading to unauthorized disclosure or misuse of data and incident handling obligations.

This statement clearly shows:

- Cause: delayed change notification and access revocation process.
- Event: outdated accounts continue accessing data.
- Asset: customer data.
- Impact: disclosure or misuse, incident handling obligations.

### Avoiding overly vague risk statements

| Weak description | Problem | Better description |
| --- | --- | --- |
| Risk of hacker attack | Omits asset, condition, and consequence | Because a public-facing server lacks critical patches, attackers may exploit it to gain control and expose customer data. |
| Employees make mistakes | Does not specify which mistake or impact | Because data export lacks a recipient check, employees may send files containing personal data to unauthorized addresses. |
| System may fail | Fails to specify system, cause, and impact | Because the storage cluster lacks independent redundancy, hardware failure may disrupt the transaction database and prolong recovery. |
| Vendor risk | Too broad to assign specific accountability | Because the contract and oversight process omit incident notification timelines, the organization may not receive timely alerts to protect data and services. |

Descriptions must be specific enough for assessment and accountability assignment without assuming unproven root causes. When the root cause is not yet established, state the hypothesis to be verified and update after investigation.

## 6. Operational risk categories in information security environments

This section examines common categories so learners can apply the taxonomy during inventory and assessment.

### 6.1. People and behavioral risk

People risk stems from mistakes, skill gaps, lack of awareness, intentional acts, or manipulation. Examples:

- Employee clicks a phishing link and enters credentials.
- User sends data to the wrong recipient via email or collaboration tools.
- Administrator uses a shared account without protecting credentials.
- Employee intentionally copies data when preparing to resign.
- Contractor accesses systems from a non-compliant personal device.
- Operator ignores alerts due to lack of training or overload.

Controls can include role-based training, strong authentication, least privilege, segregation of duties, recipient checks, behavioral monitoring, safe reporting channels, and disciplinary processes. Training alone is insufficient if processes and technology allow a simple mistake to cause severe harm.

### 6.2. Process risk

Process risk arises when processes are poorly designed, lack clear accountability, miss verification steps, or go stale. Examples:

- Provisioning access without data owner approval.
- Production changes lacking impact assessment or rollback plans.
- Skipping data reconciliation after system migration.
- Lacking an exception management and expiration process.
- Incidents not triaged or escalated promptly.
- Backups created without a restore testing schedule.

Measures typically include process standardization, RACI definition, mandatory control checkpoints, independent verification, automated validation, and periodic reviews. Verify that processes are executed in practice rather than existing only on paper.

### 6.3. System and technology risk

This category covers software, hardware, configuration, integration, capacity, performance, monitoring, and operational defects:

- Software bug or update corrupting data.
- Cloud storage configured with public access.
- Storage capacity exhaustion causing transaction failures.
- Central identity system outage locking users out of multiple applications.
- Clock synchronization failure hindering log correlation.
- End-of-support legacy systems receiving no security patches.
- Backups sharing the same administrative domain as primary systems.

Controls may include redundant architecture, baseline configurations, change management, testing, monitoring, capacity management, patching, isolated backups, and recovery plans.

### 6.4. Fraud and malicious acts risk

Fraud can originate internally or externally. Motives may include financial gain, retaliation, data theft, or sabotage. Scenarios include privileged account abuse, record tampering, fabricated transactions, credential theft, ransomware, and business email compromise.

Controls should focus on segregation of duties, privileged identity management, strong authentication, sensitive transaction approval, behavioral monitoring, log protection, verification of anomalous requests, and investigation procedures. Do not rely solely on signed confidentiality agreements.

### 6.5. Data risk

Data risk can affect confidentiality, integrity, availability, quality, and lineage:

- Data sent to wrong recipients or shared beyond intended purpose.
- Data altered without authorization or corrupted by sync errors.
- Incomplete or unreadable backups.
- Data retained past retention limits or not destroyed when purpose ends.
- Test data containing unmasked production personal information.
- Lack of visibility into which vendors or storage regions hold copied data.

Measures include classification, access controls, encryption, integrity checks, lineage management, data minimization, retention and disposal, backup, and data flow monitoring.

### 6.6. Third-party and supply chain risk

Organizations may depend on cloud providers, software vendors, managed service providers, data processors, or support contractors. Risks emerge when vendors are compromised, suffer outages, alter terms, use unvetted subcontractors, or fail obligations.

Controls require pre-contract due diligence, criticality tiering, security clauses, audit rights, incident notification, service monitoring, third-party access management, continuity plans, and exit strategies. Assessments must examine subcontractors and concentration dependencies.

### 6.7. Physical and environmental risk

Equipment and data can be affected by power loss, fire, flooding, temperature, HVAC failure, theft, or unauthorized entry into restricted areas. Measures may include physical access control, appropriate CCTV, environmental sensors, backup power, hardware protection, offsite backup storage, and recovery drills.

Physical risk does not affect only data centers. Mobile devices, paper documents, meeting rooms, visitor areas, and remote work locations can also create exposure points.

### 6.8. Change, project, and transformation risk

System or process changes can introduce temporary or lasting risks:

- Security requirements omitted during design.
- Incomplete or structurally flawed data migration.
- Changes not tested under realistic load.
- Test accounts or temporary privileges never revoked.
- Old and new systems running concurrently with inconsistent synchronization.
- Cutover plan lacking a rollback option.

Controls include early project risk assessments, architecture approvals, testing, deployment controls, post-change validation, and closing temporary privileges.

### 6.9. Response and recovery risk

Even when an event is detected, organizations can suffer major losses if they fail to respond effectively:

- Alerts have no assigned responder.
- Incident command roles are unclear.
- Logs are deleted or unsynchronized.
- System isolation decisions are delayed.
- Backups are compromised alongside production environments.
- Recovery plans omit actual system dependencies.
- Post-incident lessons are never converted into actions.

Measures include response procedures, incident severity tiers, exercises, evidence preservation, out-of-band communications, isolated backups, restore testing, and post-incident action tracking.

## 7. Distinguishing risk, cause, event, issue, and incident

Distinguishing these concepts helps the taxonomy reflect actual status accurately:

| Concept | Practical definition | Example |
| --- | --- | --- |
| Cause | Condition or weakness increasing event likelihood | Lack of MFA on administrative accounts. |
| Threat | Actor or situation capable of causing harm | Attacker using stolen credentials. |
| Risk event | What might happen and impact objectives | Administrative account takeover. |
| Consequence | Impact if the event occurs | Unauthorized data access, service outage. |
| Weakness / issue | Existing deficiency or adverse condition | Administrative accounts currently lack MFA. |
| Incident | Event that has occurred and requires handling | Unauthorized login detected on admin account. |
| Control | Measure modifying likelihood or impact of a risk | MFA, login monitoring, least privilege. |

An existing weakness can generate one or more risks. When an event occurs, the organization must invoke incident management while updating risk records to assess recurrence likelihood or residual impact.

### Relationship diagram

```mermaid
flowchart TD
    A[Cause or weakness] --> B[Creates conditions for event]
    C[Threat or actor] --> B
    B --> D[Potential risk event]
    D --> E[Consequences to assets and objectives]
    F[Controls] -. reduce likelihood .-> D
    F -. reduce impact .-> E
    D --> G{Has event occurred?}
    G -->|No| H[Manage and monitor risk]
    G -->|Yes| I[Manage incident, remediate, and update risk]
```

## 8. Assessing and prioritizing operational risk

Taxonomy classifies; risk assessment determines attention level and action priority. Specific methods must follow organizationally approved criteria.

### 8.1. Likelihood assessment

Likelihood can be assessed qualitatively or quantitatively. Organizations must define scales, timeframes, and evidence used. Factors to consider include:

- Frequency of similar past events.
- Exposure level of assets and services.
- Exploitability of weaknesses or error proneness.
- Prevalence of threats.
- Capability and reliability of controls.
- Recent changes in people, processes, systems, or vendors.

Do not treat recorded incident counts as the sole proxy for likelihood. Data may be incomplete due to weak detection or poor reporting mechanisms.

### 8.2. Impact assessment

Impact must be evaluated across multiple dimensions such as financial, operational, customer, legal, reputational, data, and human safety. Assessment may evaluate worst credible consequence, separate dimensions, or an approved composite method.

For example, an incident exposing data of 200 customers may carry low direct remediation cost yet major privacy impact and notification duties. Do not rate severity solely by financial loss.

### 8.3. Inherent risk and residual risk

**Inherent risk** is the risk level before considering the effectiveness of specific controls. **Residual risk** is the risk level remaining after accounting for existing controls and their actual effectiveness.

Do not lower a risk rating merely because a control is written in policy. Evidence is required showing the control is properly designed and operating effectively. If controls are untested, note uncertainty or apply conservative scoring per organizational methodology.

### 8.4. Likelihood and impact matrix

Illustrative 5 × 5 matrix example:

| Likelihood \ Impact | 1 - Negligible | 2 - Minor | 3 - Moderate | 4 - Major | 5 - Severe |
| --- | --- | --- | --- | --- | --- |
| 5 - Very frequent | Medium | High | High | Very high | Very high |
| 4 - High likelihood | Low | Medium | High | Very high | Very high |
| 3 - Possible | Low | Medium | High | High | Very high |
| 2 - Unlikely | Low | Low | Medium | High | High |
| 1 - Rare | Low | Low | Medium | Medium | High |

This matrix is illustrative only, not a universal standard. Organizations must define each level and rating rules clearly, including handling severe impacts even at low likelihood. For risks with catastrophic consequences, do not let an average score mask scenarios requiring escalation.

### 8.5. Example risk assessment

**Scenario:** Because the access revocation process upon department transfer does not receive automatic updates from the HR system, old accounts may retain access to customer data beyond business need, resulting in unauthorized access and privacy impact.

| Component | Illustrative assessment |
| --- | --- |
| Primary cause | Process |
| Contributing factors | HR and IAM systems unsynchronized; infrequent data owner reviews |
| Event | Accounts retaining old rights continue accessing data |
| Assets | Customer records and CRM system |
| Impact | Privacy, compliance, reputation, and handling costs |
| Inherent risk | High |
| Existing controls | Quarterly access review, manager sign-off, access logs |
| Control weakness | No automated notification upon role transfer |
| Residual risk | Medium to high until process is improved and verified |
| Risk owner | CRM service manager or assigned role |
| Actions | Integrate notification feed, review transferred accounts, verify rights |

Scores and role titles are illustrative. In practice, organizations must apply approved scales, authority matrices, and actual data.

## 9. Linking taxonomy to controls and treatment options

Accurate classification helps organizations choose measures matching the cause and event. One event may require multiple controls across different layers.

| Risk category | Preventive controls | Detective controls | Corrective controls |
| --- | --- | --- | --- |
| People | Role-based training, least privilege, strong auth | Behavioral analytics, suspicious email reporting, access reviews | Revoke access, supplemental training, discipline, fix process |
| Process | Standardization, segregation of duties, approvals | Sample audits, SLA and exception monitoring | Fix process, add control gates, re-verify |
| Systems / technology | Hardened baselines, testing, redundancy, patching | Monitoring, alerting, integrity checks | Restore, patch, rollback, replace component |
| Third party | Due diligence, contracts, access limits, security terms | SLA tracking, assurance reports, access reviews | Activate continuity plan, mandate remediation, switch vendor |
| Physical / environment | Access control, power, environmental controls | Sensors, appropriate CCTV, equipment alerts | Relocate, recover at backup site, replace hardware |
| Data | Classification, encryption, access rights, data validation | DLP, logging, reconciliation, anomaly alerts | Restore, revoke sharing, sanitize data, notify as obligated |

### Four treatment options

- **Mitigate:** add or improve controls to reduce likelihood or impact.
- **Avoid:** stop, eliminate, or alter the activity generating the risk.
- **Transfer / share:** shift part of the impact or responsibility via contract, insurance, or agreement; the organization retains appropriate management responsibility.
- **Accept:** an authorized person accepts residual risk within an approved scope and timeframe.

Selection must weigh cost, benefit, feasibility, dependencies, and newly introduced risks. If residual risk exceeds appetite, escalate rather than defaulting to acceptance.

## 10. Metrics and data for monitoring operational risk

A taxonomy enables aggregation of incident and risk data. Reference metrics include:

| Category | Suggested metric | Meaning |
| --- | --- | --- |
| People | Misdirected data incidents; training completion rate; phishing report rate | Tracks behavior and detection capability |
| Process | % of critical changes approved and tested; overdue exceptions | Detects weak or bypassed processes |
| Systems | Downtime duration; critical defect count; overdue vulnerability rate | Tracks reliability and technical exposure |
| Data | Data loss/exposure/corruption incidents; % of sensitive datasets with owners | Tracks data protection and governance |
| Vendors | Service incident count; % of critical vendors assessed on schedule | Tracks third-party dependencies |
| Recovery | % of tests meeting RTO/RPO; untested backup count | Evaluates actual recovery capability |
| Governance | % of critical risks with owners and plans; expired acceptances | Tracks accountability and residual risk |

Each metric needs a definition, scope, data source, denominator, owner, cadence, target, and alert threshold. Combine leading indicators with lagging indicators. For instance, percentage of tested changes is a process indicator; post-change incident count is an outcome indicator.

Do not use incident count alone to conclude an organization is safer or less safe. Rising recorded incidents can reflect higher risk, or improved detection and reporting. Analyze alongside asset scope, severity, time-to-detect, losses, and root causes.

### Incident and loss analysis

When an operational incident occurs, records should capture:

- Date/time, affected systems, services, and scope.
- Cause category, event category, and contributing factors.
- Affected assets and objectives.
- Outage duration and number of affected individuals or records.
- Direct loss and handling costs, where determinable.
- Controls that worked, failed, or were missing.
- Root cause and corrective actions.
- Accountable person and deadline.

Incident information must be classified and protected per policy. Root cause analysis should examine systemic and process conditions behind the event, rather than simply blaming the last operator involved.

## 11. Process for using a taxonomy in risk management

A practical workflow may include:

1. **Establish context:** clarify objectives, services, assets, processes, and stakeholders.
2. **Describe scenario:** write risks using cause – event – impact structure.
3. **Select cause category:** people, process, systems/technology, or external event; record contributing factors.
4. **Select event category:** identify potential failure mode or behavior.
5. **Link assets and processes:** record affected systems, data, services, and dependencies.
6. **Classify consequences:** evaluate financial, operational, customer, legal, reputational, data, and safety impacts.
7. **Assess risk:** apply approved methodology and scales.
8. **Record controls and owner:** identify accountability and available evidence.
9. **Select treatment option:** mitigate, avoid, transfer/share, or accept.
10. **Monitor residual risk:** update status, metrics, deadlines, and reporting triggers.
11. **Review taxonomy:** adjust when new risk categories emerge or existing ones cease to fit.

A taxonomy must be stable enough for comparisons over time yet flexible enough to reflect new technologies, operating models, and threats. All catalog updates should be version-controlled with mapping rules from legacy categories to new ones.

## 12. Real-world scenario: classifying risks from a phishing incident

A finance employee receives an email impersonating a vendor, requesting an update to payment bank account details. The employee clicks the link, enters login credentials, and approves an anomalous wire transfer request. Systems detect the transaction after the transfer order has been submitted.

**Step 1 — Log the event.** This is an occurred incident requiring handling under incident response and fraud workflows. The organization records time, accounts, transactions, data, and affected systems.

**Step 2 — Describe the related risk.** Because the process for verifying vendor bank account changes does not require out-of-band confirmation via an independent channel, fraudsters may spoof payment change requests, resulting in misdirected funds and financial loss.

**Step 3 — Classify by cause.** Primary cause category is process; contributing factors include people and authentication systems. Event category is external fraud combined with credential compromise. Related assets include email accounts, payment systems, and vendor records.

**Step 4 — Classify impact.** Impacts include financial, operational, data, and reputation. If personal data or credentials were accessed, assess additional related obligations.

**Step 5 — Assess and handle the incident.** Responders lock affected accounts, revoke sessions, contact banks and the vendor, preserve evidence, and determine whether the transfer can be recalled.

**Step 6 — Assess operational risk.** The process owner assesses recurrence likelihood, transaction scope, existing controls, and residual risk. The incident is linked to the risk record to track improvements.

**Step 7 — Select controls.** The organization adds vendor bank detail verification via pre-registered contact numbers, segregation between transaction creator and approver, account change alerts, phishing training, and strong authentication.

**Step 8 — Monitor effectiveness.** The organization samples payment detail changes, reviews permissions, monitors alerts, and conducts scenario drills. Actions close only once new controls have operating evidence.

This scenario illustrates how one event can carry multiple classification tags. Recording only “user error” would cause the organization to overlook weaknesses in verification processes and transaction controls. A multi-dimensional taxonomy surfaces systemic root causes that can be fixed.

## 13. Governing and maintaining the taxonomy

A taxonomy needs an owner and usage rules. If each unit adds categories or alters definitions independently, aggregated data loses comparability.

### 13.1. Ownership and change governance

An accountability model may include:

| Role | Responsibility |
| --- | --- |
| Risk management / GRC function | Manage taxonomy, definitions, guidance, versions, and aggregated reporting |
| CISO / information security | Ensure security risk categories are properly defined and mapped to controls |
| Process / asset owner | Apply classification to in-scope risks and flag ill-fitting categories |
| Risk owner | Confirm description, primary category, contributing factors, and status |
| Data analytics or data governance | Ensure classification data quality, consistency, and traceability |
| Internal audit | Independently assess how the taxonomy is governed and applied |

Proposals to add, modify, or retire a category must state rationale, real examples, reporting impact, and mapping for existing records. Changes are approved per authority delegation and communicated to users.

### 13.2. Criteria for a good taxonomy

- **Complete:** covers key sources and event types relevant to the organization.
- **Minimal overlap:** provides rules for picking a primary category while allowing secondary tags when needed.
- **Hierarchical:** parent and child categories are organized consistently.
- **Understandable:** names, definitions, and examples are clear enough for consistent selection across units.
- **Extensible:** new categories can be added without breaking current structure.
- **Stable:** definitions change under change control so time-series data remains comparable.
- **Actionable:** categories support identifying owners, controls, and reports.

### 13.3. Handling multi-category cases

One risk may span multiple categories. The organization can specify:

1. Select one primary cause category based on the largest contributing factor or remediation focus.
2. Record contributing causes in a separate field.
3. Attach event types and consequences across other dimensions.
4. Document classification rationale if disputed.
5. Allow the risk management function to review complex cases.

Do not duplicate one risk into multiple records just to attach multiple categories, as this inflates counts artificially and obscures aggregate risk levels. If a situation comprises independent scenarios with distinct owners or controls, split them into separate risks linked by event or service ID.

## 14. Evidence for governance and audit

Organizations should retain evidence showing the taxonomy is defined, applied, and used in decisions:

- Versioned taxonomy documentation with definitions, hierarchy, and examples.
- Classification rules for primary categories, secondary tags, and overlap resolution.
- Risk register containing classification fields, owners, assets, controls, and residual risk.
- Incident and loss records classified under the same methodology.
- User guidance and training records for the taxonomy.
- Change proposals, approvals, and version history for the taxonomy.
- Trend reports by category, unit, asset, and impact type.
- Data quality review logs and remediation of misclassified records.
- Decision minutes on prioritization and treatment plans informed by analytical findings.

Reviewers must be able to trace from summary reports down to source records, understand category definitions, and verify how classifications were applied. When the taxonomy changes, retain history and mapping rules to explain variances across reporting periods.

## 15. Common mistakes

- **Classifying only by technology.** Operational risk also originates from people, processes, vendors, and physical environments.
- **Mixing causes, events, and consequences.** This impedes root cause analysis and control selection.
- **Creating too many granular categories.** Users struggle to pick and data fragments.
- **Overly broad or undefined categories.** Units place disparate situations under one label without analytical value.
- **Forcing every risk into one overall label.** One situation can have multiple causes and consequences; use a multi-dimensional taxonomy.
- **Counting incidents as risks.** An incident is an occurred event; maintain linked incident and risk records.
- **Rating risk solely from recorded incident counts.** Missing data or weak detection can underestimate risk.
- **Lowering scores for paper controls.** Assess design and operating effectiveness using evidence.
- **Risks without owners.** Classification without assigned accountability produces no action.
- **No taxonomy version management.** Silent definition changes destroy trend comparability.
- **Reporting only average scores.** Severe-impact risks can be masked by aggregation.

## 16. Operational risk taxonomy self-check

When evaluating how an organization classifies operational risk, ask:

1. Does the taxonomy cover people, processes, systems, and external events?
2. Does it distinguish cause, threat, event, issue, incident, and consequence?
3. Is each risk described using the cause – event – impact structure?
4. Are risks linked to assets, processes, services, and dependencies?
5. Are there rules for picking primary categories, recording contributing factors, and handling multi-category cases?
6. Are definitions and examples clear enough for units to classify consistently?
7. Are inherent risk, existing controls, and residual risk recorded separately?
8. Are owners, treatment options, deadlines, and tracking metrics defined?
9. Can incident and loss data link back to the risk register?
10. Does the taxonomy have a steward, version control, and an update mechanism?
11. Can reports trace back to source records and evidence?

If any answer is unclear, identify the missing definition, data, or accountability and address it through taxonomy governance.

## Conclusion

Operational risk encompasses the threat of loss from people, processes, systems, or external events. In information security, these risks can impact data, services, customers, obligations, and resilience. A taxonomy helps organizations classify consistently across causes, events, assets, processes, and consequences—surfacing blind spots, aggregating trends, and assigning accountability.

For a taxonomy to deliver value, organizations must write risks in a cause – event – impact structure, distinguish risks from issues and incidents, assess inherent and residual risk using evidence, and connect results to controls, owners, and treatment plans. When the catalog is governed and updated under change control, operational risk decisions can be explained, tracked, and audited consistently.

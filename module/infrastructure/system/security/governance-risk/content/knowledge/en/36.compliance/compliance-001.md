# Compliance governance

An organization operates in an environment with many requirements it must comply with: laws and regulations, licenses, customer contracts, partner commitments, industry standards, and internal policies. In the information security domain, these requirements may relate to data protection, privacy, access management, record retention, incident response, service continuity, vendor security, and reporting to competent authorities.

If each unit interprets requirements on its own and stores evidence in its own way, the organization can easily miss obligations, apply controls inconsistently, or fail to detect in time when regulations change. **Compliance governance** is the system of mechanisms, roles, processes, and oversight activities that helps an organization identify applicable obligations, translate obligations into responsibilities and controls, track fulfillment levels, handle deviations, and report to competent levels.

Within the SECURITY_GOVERNANCE_RISK module, compliance governance connects risk governance with policies, controls, evidence, and management decisions. The goal is to help the organization understand what it must meet, who is responsible, how fulfillment can be demonstrated, and what actions are needed when gaps exist.

## 1. What is compliance governance?

Compliance governance is how an organization establishes oversight authority, accountability, policies, processes, and assurance mechanisms to manage compliance obligations. This scope includes identifying requirements, determining applicability, assigning owners, designing and operating controls, tracking changes, assessing fulfillment levels, and handling instances of non-compliance.

A well-governed compliance program should be able to answer the following questions:

- Which laws, regulations, contracts, standards, and policies must the organization comply with?
- Which requirements apply to specific legal entities, services, locations, data, and roles?
- Who is responsible for interpreting, implementing, operating, and monitoring each obligation?
- Which policies, processes, and controls are obligations translated into?
- What evidence does the organization collect to demonstrate the level of fulfillment?
- Who tracks changes, exceptions, violations, and corrective actions?
- What reports does leadership receive to oversee and decide on resources?

Compliance governance is not merely preparing documents for an audit or completing a questionnaire. It is an ongoing activity tied to how the organization designs services, processes data, manages vendors, and operates controls.

## 2. Objectives and value of compliance governance

Compliance governance helps an organization meet obligations systematically and reduce risks arising from misunderstanding, omission, or inconsistent execution.

The main objectives include:

1. **Comprehensive obligation identification:** determining requirements from laws, regulations, licenses, contracts, standards, and internal policies.
2. **Determining applicability:** clarifying which requirements apply to the specific organization, legal entities, services, data, locations, and activities.
3. **Assigning responsibilities:** identifying the person responsible for managing the obligation, the control owner, and the approval authority.
4. **Translating requirements into operations:** embedding obligations into policies, processes, architecture, contracts, controls, and operating guidelines.
5. **Tracking fulfillment levels:** reviewing the implementation, operation, and effectiveness of controls on an appropriate cycle.
6. **Managing change:** recognizing new regulations, contract amendments, and service changes, and updating corresponding controls.
7. **Handling deviations:** detecting, classifying, escalating, and remediating instances of non-compliance.
8. **Providing information for decisions:** reporting risks, exceptions, trends, and resource needs to leadership.

Effective compliance governance can reduce the risk of penalties, disputes, service disruption, contract loss, and reputational damage. However, having a compliance program does not automatically guarantee that violations will not occur. The organization still needs to verify actual practice, handle exceptions, and update when the context changes.

## 3. Distinguishing compliance, risk management, governance, and audit

These activities are closely related, yet they do not replace one another.

| Concept | Focus | Key question |
|---|---|---|
| Governance | Direction, decision rights, oversight, and accountability | Who directs, approves, and oversees? |
| Compliance | Meeting applicable obligations | Which requirements must the organization meet and to what extent is it meeting them? |
| Risk management | Identifying, analyzing, evaluating, and treating uncertainty affecting objectives | What could happen, what are the consequences, and how should it be treated? |
| Internal audit | Independent assurance on governance, risk management, and controls | Are governance and control mechanisms appropriately designed, implemented, and operating? |
| Compliance monitoring | Tracking and checking the fulfillment of obligations | Do controls and evidence meet criteria during the period? |

A compliance obligation can create risk if the organization fails to meet it. Risk management helps evaluate the likelihood and impact of non-compliance; compliance governance defines responsibilities and mechanisms to ensure requirements are carried out; internal audit provides independent evaluation within its assigned scope.

For example, a contract requires notifying the customer when a certain type of incident occurs within a specified timeframe. Compliance governance identifies which contracts apply, who receives incident information, who decides on notification, the process, and the evidence to retain. Risk management assesses the risk of missing the deadline and its consequences. Internal audit may independently review the process, records, and control effectiveness.

## 4. Sources of compliance obligations

Compliance obligations originate from many sources and may vary by legal entity, industry, location, data processing role, and service.

| Obligation source | Common content | Examples in information security |
|---|---|---|
| Laws and statutory instruments | Mandatory legal requirements | Data protection, cybersecurity, record retention, incident notification within applicable scope |
| Regulations and guidance from regulators | Industry requirements, licenses, reporting, or inspections | Requirements for financial institutions, telecommunications, or essential services |
| Licenses and operating conditions | Conditions to be permitted to provide services or operate in a sector | Requirements on capability, security, reporting, or retention |
| Customer contracts | Commitments regarding services, data, incidents, and inspection rights | SLAs, notification deadlines, data processing locations, audit rights |
| Vendor contracts | Responsibilities for confidentiality, data processing, and support | Access control clauses, incident notification, and data return/deletion |
| Standards and voluntary codes | Requirements the organization commits to adopt or uses to demonstrate capability | ISO/IEC 27001, ISO/IEC 27002, industry criteria sets, or customer requirements |
| Internal policies and standards | Requirements established by the organization itself | Access control, encryption, logging, and change management policies |
| Public commitments and other agreements | Statements or commitments that may create expectations and responsibilities | Security commitments, privacy notices, terms of service |

Not every standard is a legal obligation. A voluntary standard can become a contractual obligation when incorporated into a contract or commitment. Internal policies may not be law, yet they remain mandatory requirements within the organization and may be examined during control assessments.

When identifying a source, record the version, issue date, effective date, geographic scope, affected subjects, and current status. Do not rely on an outdated summary or content on an unauthoritative site to conclude legal obligations.

## 5. Determining obligation applicability

Not every obligation applies to every unit or every service. Determining applicability must be based on the actual legal, operational, and data context.

Factors to consider:

- **Legal entity and role:** is the organization a data controller, data processor, service provider, licensed entity, or service recipient?
- **Geography:** in which countries/territories is the organization incorporated, operating, providing services, or processing data?
- **Industry and service type:** does the service fall under a regulated sector or licensing conditions?
- **Data types:** personal data, sensitive data, financial data, medical records, trade secrets, or customer data?
- **Involved parties:** customers, employees, children, partners, end users, or government agencies?
- **Contractual relationships:** which contracts contain security clauses, retention periods, audit rights, or notification requirements?
- **System scope:** which systems, environments, vendors, and processes handle data or deliver the service?
- **Timing:** has the obligation taken effect yet, or is there a transition period or expiration clause?

The applicability determination process should have inputs, reviewers, rationale, and approvals. For complex legal matters or multiple jurisdictions, input from the legal department or competent specialists is required. Technical teams should not infer on their own that a regulation applies or does not apply merely from the service name.

### 5.1. Example of determining applicability

An enterprise provides a customer care platform for corporate clients. The platform stores contact details, support history, and some attached files. Data is stored on a cloud service; a sub-provider performs technical monitoring.

To determine obligations, the organization needs to clarify the contracting legal entity, its role in data processing, where customers and data subjects reside, storage and access locations, actual data types, contract clauses, the role of the sub-provider, and sector-specific requirements if any. Only after verifying these factors can an applicability conclusion be established for each obligation.

## 6. Governance model and lines of responsibility

Compliance governance requires participation from leadership, business units, specialist functions, and independent audit. A commonly used model is the three-lines approach, tailored to the organization's size and structure.

| Line / Role | Primary responsibility in compliance |
|---|---|
| Line 1 – Business and operational units | Owns operations, fulfills obligations day-to-day, operates controls, and produces evidence |
| Line 2 – Legal, compliance, risk management, specialized information security | Establishes methodology, advises, monitors, challenges, and aggregates compliance posture |
| Line 3 – Internal audit | Provides independent assurance on governance, risk management, and controls per charter and authority |
| Governing body / Leadership | Sets direction, approves appetite and policies, oversees results, allocates resources, and decides on material matters |

The three lines are a way of delineating roles and do not necessarily correspond to three separate departments. In a small organization, one person may hold multiple functions; in such cases, conflicts of interest and appropriate independent checks must be identified.

### 6.1. Responsibilities of leadership and the governing body

Leadership must ensure the compliance program has scope, policies, resources, accountable owners, and reporting mechanisms. The governing body or authorized committee oversees material obligations and risks, and reviews severe violations, above-threshold exceptions, and remediation progress.

### 6.2. Responsibilities of the compliance function

The compliance function typically maintains the obligation identification methodology, applicability assessment guidelines, compliance register, change tracking, monitoring coordination, and consolidated reporting. This function advises and challenges units, but does not by default own all operational controls.

### 6.3. Responsibilities of obligation owners and control owners

The obligation owner is responsible for understanding the requirement and coordinating fulfillment. The control owner is responsible for designing and ensuring the control operates. The two roles may differ; it must be clearly documented who is ultimately accountable and who provides evidence.

### 6.4. Independence of internal audit

Internal audit may use information from the compliance function and evaluate the compliance program. However, internal audit should not replace executive management in defining or operating controls, approving compliance exceptions, or owning remediation. This helps protect objectivity when subsequently auditing those activities.

## 7. Policies and compliance program structure

A compliance governance program needs to be expressed through appropriate policies and operational documentation. The documentation suite does not need to be overly complex, but it must clearly define scope, responsibilities, processes, and how fulfillment is demonstrated.

A structure may include:

1. **Compliance policy:** commitment, scope, principles, responsibilities, and oversight mechanisms.
2. **Obligation management process:** identifying sources, assessing applicability, approving, and updating obligations.
3. **Compliance obligations register:** catalog of obligations and links to owners, controls, and evidence.
4. **Change tracking process:** recognizing and assessing new or amended regulations, contracts, or standards.
5. **Obligation–control matrix:** translating requirements into objectives, controls, frequencies, and evidence.
6. **Compliance monitoring plan:** inspection activities, sampling, reporting, and conclusion criteria.
7. **Breach handling process:** classification, escalation, investigation, remediation, and reporting.
8. **Exception management process:** approval, duration, compensating measures, and review.
9. **Training and communication mechanism:** ensuring relevant personnel understand obligations and responsibilities.
10. **Leadership reporting and review mechanism:** providing information, making decisions, and tracking actions.

Policies must be approved with proper authority, communicated to applicable audiences, and reviewed when changes occur. Publishing a document does not prove users have understood it or that the process has been implemented.

## 8. Compliance obligations register

The compliance obligations register is a structured catalog recording the organization's compliance obligations. It serves as the foundational data source for assigning responsibilities, designing controls, monitoring, and reporting.

Data fields to consider:

| Field | Content |
|---|---|
| Obligation ID | Unique identifier |
| Obligation source | Law, regulation, contract, standard, license, or policy |
| Title and reference | Document name, clause, version, or official source link |
| Requirement description | Description of the requirement in clear, testable language |
| Applicability | Applicable / not applicable / needs verification and rationale |
| Scope | Legal entity, service, location, data, system, and unit involved |
| Effective date | Start date of applicability and transition period if any |
| Obligation owner | Role responsible for interpretation and tracking |
| Related controls | Control ID, objective, and control activity |
| Evidence | Evidence type, source, frequency, and storage location |
| Related risks | Risk ID, impact if unmet |
| Fulfillment status | Compliant, partially compliant, non-compliant, not assessed, or not applicable |
| Exceptions / actions | Exception ID, remediation plan, owner, and due date |
| Review date | Most recent check date and next review date |
| Version / history | Updated by, date, reason, and approval |

Do not simply copy full legal texts into the register. Each record needs to translate the requirement into specific content, define the scope, and link to actionable activities. When a single document contains multiple independent requirements, it can be split into multiple records for easier assignment and verification.

## 9. Translating obligations into controls

Obligations are often written as requirements or outcomes to be achieved. The organization must translate requirements into control objectives and specific activities.

For example, a contractual requirement to "notify the customer when an incident affecting customer data occurs within the agreed timeframe" can be translated into:

- Objective: in-scope incidents are identified, assessed, and notified on time per the contract.
- Control: an incident response process with steps to identify affected customers, determine deadlines, approve content, and record notification timestamps.
- Owner: incident response manager coordinating with legal, service owner, and customer management.
- Frequency: triggered per incident; periodic process review and exercises.
- Evidence: incident timeline, scope assessment, notification decision, sent content, delivery confirmation, and approval.
- Criteria: all in-scope cases are assessed and handled per applicable clauses; exceptions are escalated.

### 9.1. Obligation–control matrix

| Obligation | Control objective | Control | Evidence |
|---|---|---|---|
| Only authorized persons access data | Restrict unauthorized access | Role-based provisioning, MFA, and access reviews | Tickets, permission matrix, configurations, logs, review minutes |
| Protect data in transit | Prevent data exposure on transmission channels | Connection encryption and certificate management | TLS configuration, scan results, certificate logs |
| Retain records per retention period | Data is retained and disposed of per applicable policy | Retention schedule and disposal process | Lifecycle configuration, deletion logs, legal hold approvals |
| Notify incidents per contract | Meet notification deadlines and content requirements | Triage process, customer identification, and notification approval | Timeline, scope assessment, notification text, delivery confirmation |
| Manage vendors | Third parties meet committed security requirements | Due diligence, contractual clauses, periodic assessments | Due diligence, contracts, assurance reports, assessment minutes |

One obligation may require multiple controls; one control may also support multiple obligations. Many-to-many relationships must be managed rather than assuming each requirement has only one corresponding control.

## 10. Compliance risk assessment

Not all deviations carry the same level of risk. The organization needs to assess the likelihood and impact of failing to meet an obligation in order to prioritize resources.

Common factors to consider:

- Mandatory nature and materiality of the obligation.
- Detectability and duration of the deviation.
- Scale of affected subjects, data, services, or transactions.
- Legal, financial, operational, contractual, reputational, and individual rights impacts.
- Likelihood of inspection, complaints, disputes, or accountability requests.
- Degree of dependency on vendors and data processors.
- Violation history, repeat findings, and current control effectiveness.
- Remediability and time needed to reach compliant status.

An obligation may carry high impact even when the likelihood of violation is low. Conversely, a frequent deviation with small individual impact may still require treatment because repetition indicates ineffective controls. Assessment must follow an approved risk management methodology and explicitly document assumptions.

### 10.1. Classifying fulfillment status

The organization may use the following statuses, with clear criteria:

| Status | Meaning |
|---|---|
| Compliant | Appropriate controls and sufficient evidence exist showing the requirement is met within the assessment scope/period |
| Partially compliant | Some requirements or scope are met, but identified gaps remain |
| Non-compliant | Evidence indicates the requirement has not been implemented or controls fail criteria |
| Not assessed | Insufficient assessment activities have been performed to reach a conclusion |
| Not applicable | Appropriate rationale and approval exist for concluding the requirement does not apply |
| Needs verification | Information on scope, role, or interpretation is missing to conclude applicability |

"Not assessed" and "not applicable" are not synonymous with "compliant." Avoid using the not applicable status merely to exclude a difficult-to-implement obligation from reports.

## 11. Tracking legal, contractual, and standards changes

Obligations can change when instruments are amended, contracts are renewed, services change, or the organization expands into new markets. Compliance governance needs an owned change-tracking process.

A change-tracking process may include:

1. Identifying official information sources and reliable update feeds.
2. Monitoring new, amended, superseded, or repealed instruments, or new guidance.
3. Recording the change, publication date, effective date, and transition clauses.
4. Assessing applicability to legal entities, services, data, and contracts.
5. Performing a gap analysis between new requirements and current controls.
6. Defining actions, owners, resources, and deadlines.
7. Updating policies, processes, contracts, configurations, and training.
8. Verifying implementation and retaining evidence.
9. Reporting material changes and unfinished items to competent authorities.

Do not merely send an email announcing a new instrument and consider the task complete. It is necessary to determine which activities the change affects, who is responsible, and how to prove the organization is compliant before the effective date.

### 11.1. Example of vendor change

An enterprise migrates its customer record storage service to a new cloud provider. The change may affect data storage locations, sub-processors, support access rights, retention periods, data export capabilities, and incident notification clauses. The compliance function must coordinate with legal, information security, architecture, data owners, and procurement to review obligations and update the register before the transition.

## 12. Compliance monitoring and assessment

Compliance monitoring is periodic or event-driven inspection to determine whether controls meet obligations within the assessment scope and period.

Methods may include:

- Control owner self-assessments using standardized criteria and templates.
- Inspection of documents, contracts, configurations, logs, and transaction records.
- Sampling of accounts, changes, incidents, or vendors.
- Technical testing and configuration scanning.
- Process observation or exercises.
- Data analysis and compliance metrics.
- Independent assessment by assurance or audit functions within scope.

A monitoring plan must define the obligation, control objective, scope, assessment period, data sources, methods, performers, conclusion criteria, and how findings are handled. Frequency should be based on risk level, rate of change, specific requirements, and testability.

### 12.1. Evidence quality

Evidence must be relevant, reliable, sufficient, timely, and traceable. Policies prove that requirements have been established; configurations prove state at the time of collection; logs and transaction records can support conclusions about operation during the period. A single source is usually insufficient to prove an entire obligation.

For example, a vulnerability scan report shows the results of one scan, but does not by itself prove that all assets were in scope or that vulnerabilities were remediated on time. It must be reconciled against asset inventory, scanning policy, remediation results, patching tickets, and rescan results.

## 13. Managing exceptions and non-compliance

When an unmet obligation is detected, the organization must respond according to severity and applicable obligations. Do not automatically treat every deviation as a permitted exception.

### 13.1. Distinguishing exceptions from violations

- **Approved exception:** a temporary deviation or alternative means of fulfillment that has been assessed, approved with proper authority, and has conditions, an expiration date, and compensating measures.
- **Non-compliance:** an applicable requirement is not met or lacks sufficient evidence to confirm fulfillment against criteria.
- **Undetermined:** information is missing or under investigation; it cannot yet be concluded whether a violation occurred.

An internal exception cannot waive a legal or contractual obligation unless permitted by the competent authority. Do not use internal management approval to replace regulatory or customer consent when required by the obligation.

### 13.2. Deviation handling process

1. Confirm the requirement and applicable scope.
2. Record the event, evidence, timestamp, and detection source.
3. Assess severity, impact, and notification/escalation obligations.
4. Take immediate measures to limit consequences if needed.
5. Analyze immediate and systemic root causes.
6. Develop corrective actions, owners, and deadlines.
7. Approve the exception or treatment plan per authority.
8. Verify effectiveness after implementation.
9. Update the compliance register, risk register, and related records.
10. Report and track until completion.

For issues that may trigger notification obligations to regulators, customers, or data subjects, escalate immediately to legal/compliance and authorized incident response contacts. Do not guess notification deadlines or conditions without verifying applicable regulations and contracts.

## 14. Leadership reporting and review

Leadership needs sufficiently clear information to understand fulfillment levels, risks, and decisions required. Reporting should focus on material issues and trends, rather than merely listing the number of completed documents or activities.

Report contents may include:

- Overview of obligations by source group and materiality.
- Percentage of obligations with assigned owners and linked controls.
- Fulfillment status: compliant, partially compliant, non-compliant, not assessed, not applicable.
- Significant legal/contractual changes and effective dates.
- Violations, exceptions, repeat findings, and impact levels.
- Compliance risks exceeding appetite or requiring acceptance/escalation decisions.
- Overdue corrective actions, dependencies, and resource needs.
- Monitoring and audit results, and confidence level of evidence.
- Trends, root causes, and improvement recommendations.

### 14.1. Example dashboard

| Metric | Illustrative result | Interpretation |
|---|---:|---|
| Obligations with owners | 92% | Some obligations still lack an accountable focal point |
| Obligations mapped to controls | 85% | Need to identify gaps between requirements and controls |
| Obligations with evidence in period | 78% | Some controls have not provided sufficient or timely evidence |
| Open high-severity compliance findings | 3 | Need to track escalation and remediation plans |
| Overdue actions | 5 | Need to review root causes, risk levels, and resources |
| Changes taking effect next quarter | 4 | Need to assess impact and prepare implementation |

These figures are illustrative data only. In actual use, define the numerator, denominator, scope, source, and data cutoff point. A high percentage does not automatically prove effective compliance if classification criteria or the population are incomplete.

## 15. Compliance program tracking metrics

Metrics help monitor program operability and identify areas needing improvement. Coverage, quality, timeliness, and outcome metrics should be combined.

| Metric | Meaning | Notes |
|---|---|---|
| Percentage of obligations with owners | Level of responsibility assignment | Must check whether owners have authority and understand the obligation |
| Percentage of obligations assessed for applicability | Completeness of scoping | Do not count "needs verification" as fully assessed |
| Percentage of obligations mapped to controls | Extent of translating requirements into controls | Mapping must have substance and evidence, not just reference codes |
| Percentage of controls with timely evidence | Readiness to demonstrate fulfillment | Must evaluate quality and completeness of evidence |
| Number of violations or repeat findings | Sign of ineffective controls or corrective actions | Must standardize classification and time scope |
| Obligation change processing time | Speed of assessing and implementing changes | Compare against effective dates and materiality |
| On-time corrective action rate | Ability to remediate deviations | Analyze both quality and effectiveness, not just closure speed |
| Number of overdue exceptions | Obligations temporarily unmet under approved conditions | Must escalate and re-evaluate risk |
| Mandatory training completion rate | Reach of training | Course completion does not automatically prove compliant behavior |

Do not set "zero recorded violations" as the sole metric. That target can create incentives not to report. Early detection and reporting should be encouraged, alongside measuring resolution time and recurrence rates.

## 16. Practical example: governing customer data protection obligations

An enterprise provides an online service platform storing customer identification details, contact information, and transaction history. Data is processed by an internal application and a cloud provider. Customer contracts contain clauses on security, access control, incident notification, and data return/deletion upon service termination.

### 16.1. Identifying obligations

The compliance team coordinates with legal, data owners, information security, and vendor management to determine:

- The enterprise's legal role in each data processing activity.
- Data types and affected subject groups.
- Geographic scope and accountable legal entities.
- Applicable legal obligations and specific contract clauses.
- Responsibilities of vendors and sub-providers.
- Retention periods, return/deletion conditions, and notification requirements.

### 16.2. Mapping obligations to controls

| Requirement | Control | Owner | Evidence |
|---|---|---|---|
| Only authorized persons access data | IAM, MFA, least privilege, periodic review | Data owner / IAM | Access lists, tickets, logs, review minutes |
| Protect data at rest and in transit | Encryption, key management, connection configuration | Cloud / Security Operations | Configurations, test reports, key and certificate logs |
| Manage incidents affecting data | Triage, investigation, and notification process | Incident Manager / Legal | Timeline, scope assessment, decisions, and notifications |
| Retain and delete data | Retention policy, deletion process, and vendor confirmation | Data Owner / Vendor Manager | Retention configs, deletion logs, certificates or confirmations |
| Oversee vendors | Due diligence, contractual clauses, and periodic assessments | Vendor Risk | Due diligence, contracts, assurance reports, review minutes |

### 16.3. Discovering a gap

Through monitoring, the organization discovers that some vendor support accounts have data access rights but were not included in the periodic access review list. This is a gap in population completeness and access control. The compliance team records the related obligation, coordinates with the control owner to assess impact, restricts access if needed, opens a corrective action, and re-verifies the account scope.

### 16.4. Reporting and updating

The compliance function updates the obligation status, Risk Register, findings, and action plan. If contract clauses or regulations require reporting to relevant parties, the competent department assesses the obligation and executes it per process. Leadership receives information on impact levels, remediation deadlines, residual risk, and decisions requiring approval.

This example does not establish a specific legal obligation for every enterprise. Actual obligations must be verified by legal entity, processing role, data type, location, current regulations, and contracts.

## 17. Training, communication, and compliance culture

Policies and registers are insufficient if employees do not know the obligations related to their work. Training must be tied to roles and real-world scenarios.

For example:

- Customer support staff need to understand how to verify identity, handle data requests, and report incidents.
- Engineers need to understand requirements for secrets management, code review, vulnerability management, and production changes.
- Procurement staff need to know when to include security clauses, audit rights, and notification obligations in contracts.
- Service managers need to understand SLAs, notification obligations, retention, and vendor responsibilities.
- Leadership needs to understand material obligations, above-threshold risks, and decisions to be made.

A compliance culture is strengthened when employees can ask questions, report deviations, and raise issues without being incentivized to conceal them. Whistleblower protection, conflict-of-interest handling, and consistent discipline must align with policy and applicable law.

## 18. Common mistakes

- **Focusing solely on laws:** overlooking contractual obligations, licenses, committed standards, and internal policies.
- **Copying checklists without determining applicability:** requirements from other industries or countries may not fit the organization.
- **Not recording sources and versions:** making it difficult to determine which content was in effect at the time of assessment.
- **Storing documents without translating them into controls:** the organization knows the requirement but does not define who executes it and what evidence is needed.
- **No owner:** obligations exist in the register, yet no one is responsible for tracking them.
- **Equating compliance with having documentation:** an issued policy does not prove actual operations meet requirements.
- **Using "not applicable" without rationale:** excluding obligations from scope without analysis and approval.
- **Treating internal exceptions as legal waivers:** internal approvals cannot alter external obligations without proper basis.
- **Tracking changes solely by email:** failing to assess impact, owners, deadlines, and implementation.
- **Measuring only completion rates:** ignoring control quality, evidence, repeat violations, and residual risk.
- **Not linking the compliance register with the Risk Register:** unmet obligations are not reflected in risk assessments.
- **Letting the compliance function operate all controls itself:** Line 1 loses operational ownership and Line 2 may lose independent oversight capability.
- **Letting internal audit approve compliance:** undermining independence when auditing the program.
- **Not updating when services or vendors change:** obligations and applicable scope may have shifted while records remain outdated.

## 19. Self-check exercise

An enterprise provides a software service to customers in multiple countries. The service stores user data, uses a cloud provider, and uses another vendor to send notifications. Customer contracts stipulate security requirements, incident notification, data retention periods, and inspection rights. Several development teams are using a new SaaS tool not yet included in the vendor catalog.

Develop a compliance governance plan:

1. Identify the obligation sources to review.
2. List the information to collect to determine applicability.
3. Propose data fields for the compliance obligations register.
4. Translate at least three obligations into specific objectives and controls.
5. Define the roles of Line 1, Line 2, Line 3, and leadership.
6. Propose how to track new SaaS tools and obligation changes.
7. State how to handle discovering a vendor has data access without having undergone due diligence.

**Suggested answers:**

- Sources to review include laws/regulations by legal entity and market, customer contract clauses, cloud and notification vendor contracts, committed standards, and internal policies.
- Need to verify data processing roles, data types, where data subjects reside, where data is stored and accessed, contracting legal entities, sub-processors, service scope, and obligation effective dates.
- The register needs Obligation ID, source/version, description, applicability, scope, effective date, owner, controls, evidence, status, and actions.
- Data protection obligations can translate into IAM/encryption controls; incident notification obligations into an incident notification process; retention obligations into lifecycle configuration and deletion checks; audit rights into evidence delivery and inspection coordination processes.
- Line 1 owns services and operates controls; Line 2 guides, monitors, and aggregates; Line 3 evaluates independently; leadership approves policies, resources, and material decisions.
- New SaaS tools must enter vendor management and change management processes; assess data types, access rights, processing locations, contracts, controls, and related obligations before approving use.
- If an unvetted vendor is discovered, determine access scope, limit immediate risk, review contracts and obligations, assess impact, open corrective actions, and escalate per severity. Do not assume usage can continue merely because the service is already running.

This is a methodology exercise. Conclusions on specific laws or obligations must be verified with legal/compliance based on current regulations and relevant contracts.

## 20. Connecting compliance governance to the risk governance cycle

Compliance governance creates links between external/internal obligations and how the organization manages risk. Obligations are identified and assessed for applicability; they are then translated into objectives, controls, and evidence. Monitoring activities uncover gaps, and results are fed into the Risk Register and treatment plans. Leadership reviews reports, approves resources, and oversees actions.

```text
Identify obligation sources
          ↓
Assess applicability and scope
          ↓
Record in compliance obligations register
          ↓
Map obligation → risk → control → evidence
          ↓
Implement, train, and operate controls
          ↓
Monitor, assess, and detect deviations
          ↓
Remediate / escalate / report to leadership
          ↓
Update obligations, risks, and controls
```

A quality compliance governance system must show which obligations apply, on what basis, who is responsible, which controls meet the requirements, where the evidence resides, how deviations are handled, and how leadership exercises oversight. When these links are maintained and updated, the organization can manage compliance proactively, consistently, and accountably.

# Privacy risk

## Introduction: privacy is part of risk governance

An enterprise deploys a new customer care platform. To shorten support times, the system records interaction content, contact information, transaction history, and some identifying data. The product team wants to use this data to train a request classification model; the platform provider also proposes storing a copy of the logs in their environment to assist with troubleshooting. Each proposal may bring operational benefits, but if the organization does not clearly define the purpose, data scope, access rights, retention period, provider role, and how customers are notified, the data processing can create privacy risk.

**Privacy risk** is the likelihood that collecting, using, storing, sharing, combining, inferring, or deleting data related to an individual adversely affects that individual's rights, interests, safety, or ability to control their information. Risk can arise from inappropriate data processing, lack of transparency, misuse of purpose, unauthorized access, disclosure, inaccuracy, excessive retention, or failure to fulfill an individual's requests.

In the **SECURITY_GOVERNANCE_RISK** module, privacy risk governance is part of information security risk governance. The organization needs to identify data and processing activities, understand purposes and context, assess impacts on individuals, select controls, assign accountable owners, and retain evidence. This approach connects privacy with risk appetite, policies, controls, vendor management, incident handling, and risk acceptance decisions.

Privacy risk is closely related to information security, though they do not completely overlap. A security incident can cause privacy impacts, yet data processing that is valid from a security standpoint can still create risk if the purpose is inappropriate, collection is excessive, or transparency is lacking. Conversely, a processing activity may follow internal procedures while still needing evaluation of whether the data is protected from unauthorized access, alteration, or loss.

## 1. What is privacy risk?

Privacy risk is risk to individuals arising from how data related to them is processed and from the potential consequences when data is used, disclosed, combined, or inferred. Impacts can occur even without an attack or technical incident.

Examples:

- An application collects location continuously even though the core feature only needs location at the moment the user requests a service.
- Employees can view customer records outside their job duties.
- Customer support data is used for advertising without individuals being appropriately informed.
- Old records continue to be retained after the processing purpose has ended.
- A subprocessor uses received data for its own purposes.
- Automated classification results based on inaccurate data cause an individual to be denied service.
- Records that have had names removed can still identify an individual when combined with other data.
- An individual cannot exercise rights to access, correct, or delete data under the applicable process.

### 1.1. Personal data and processing activities

**Personal data** is information relating to an identified individual or an individual who can be identified directly or indirectly. The exact scope and legal definition may vary by jurisdiction and type of activity.

**Data processing** may include:

- Collecting from individuals, devices, partners, or public sources.
- Recording, classifying, organizing, and storing.
- Accessing, viewing, using, or analyzing.
- Combining with other data sources.
- Sharing, transmitting, publishing, or providing to third parties.
- Inferring, profiling, or making automated decisions.
- Backing up, archiving, anonymizing, deleting, or destroying.

A privacy assessment needs to examine the entire processing lifecycle, including data generated from initial data such as scores, behavioral profiles, segments, or prediction outputs.

### 1.2. Data subjects and participating parties

A **data subject** is the individual to whom the data relates. Depending on the operating model, parties involved in processing may include:

- **Controller / bên kiểm soát dữ liệu:** determines the purposes and means of processing as defined by applicable law.
- **Processor / bên xử lý dữ liệu:** processes data on behalf of the controller according to instructions and agreements.
- **Joint controllers / các bên đồng kiểm soát:** jointly determine the purposes or means of processing where provided by applicable law.
- **Subprocessor / bên xử lý phụ:** a vendor engaged by a processor to carry out part of the processing activity.
- **Recipient / bên nhận:** an organization or individual that receives data under a defined basis and purpose.

Contractual labels do not by themselves determine legal roles. Actual roles must be determined based on activities, decision-making authority, and applicable regulations. An organization may be a controller in one activity and a processor in another.

### 1.3. How privacy risk differs from information security risk

| Aspect | Privacy risk | Information security risk |
| --- | --- | --- |
| Focus | Rights, interests, and data control of individuals | Confidentiality, integrity, and availability of information/systems |
| Causes | Excessive collection, purpose misuse, lack of transparency, inappropriate inference, unauthorized access | Attacks, misconfiguration, device loss, sabotage, operational errors |
| Impacts | Discrimination, loss of control, financial, reputational, or personal safety harm | Data leakage, modification, loss, service disruption |
| Controls | Data minimization, purpose limitation, transparency, individual rights, lifecycle governance | IAM, encryption, logging, backup, hardening, incident response |
| Relationship | Can arise when data is processed in a technically valid way that is inappropriate for privacy | Can affect personal data and create privacy risk |

Both risk groups need to be assessed together. Encryption can reduce the risk of data disclosure when a device is lost, but it does not resolve excessive data collection or using data for an unintended purpose.

## 2. Why does an organization need to govern privacy risk?

**Protecting individuals.** The most important goal is to limit adverse impacts that data processing activities can cause to people.

**Maintaining trust.** Individuals need to understand what data is used, why, by whom, and what choices or rights they have.

**Supporting compliance.** Systematic governance helps the organization identify applicable obligations, evidence, and accountability.

**Reducing losses and disruption.** Privacy incidents can lead to complaints, investigations, remediation costs, disputes, and loss of customer relationships.

**Supporting responsible product design.** Reviewing privacy from the start helps identify unnecessary data requirements before they become technical or contractual dependencies.

**Managing third parties.** Data often flows through multiple vendors, platforms, and partners. Privacy risk governance helps clarify purposes, rights, obligations, and data flows.

**Improving business decisions.** Structured assessment helps weigh the benefits of processing against impacts on individuals and control costs.

Privacy governance is not solely the job of legal or a specialized function. Product, data, process, technology, information security, procurement, and executive owners all hold responsibilities within their scope.

## 3. Foundational principles of privacy governance

The principles below are common foundational practices. Specific wording, conditions, and legal obligations must be cross-checked against laws and regulations applicable to the organization.

### 3.1. Purpose specification

The organization needs to specify the reason for processing data before collecting or using it. The purpose needs to be specific, understandable, and aligned with actual operations.

For example, "improve service" is too broad if it does not explain which data is used, to improve which aspect, and in what context. It can be defined more clearly: "analyze support request resolution times to adjust shift schedules, using de-identified data where possible."

### 3.2. Purpose limitation

Data collected for one purpose should not automatically be used for an incompatible new purpose. When a new purpose arises, the organization must assess the processing basis, compatibility, necessity, information provided to individuals, and consent or notice requirements under applicable law.

### 3.3. Data minimization

Only collect and use data necessary for the specified purpose. Do not collect data "just in case" without an appropriate purpose, basis, and retention period.

For example, a scheduling service may only need a name, contact information, and time slot. Requesting occupation details, contact lists, or continuous location requires a separate justification and necessity assessment.

### 3.4. Transparency

Information provided to individuals needs to be clear, accessible, and accurately reflect actual processing activities. Content typically needs to explain purposes, data categories, recipients, retention periods, individual rights, and contact channels as required by applicable rules.

Notices should not exist only inside lengthy legal documents that users struggle to find. Presentation should fit the time of collection and context of use.

### 3.5. Accuracy

Data needs to be kept accurate and up to date to a degree appropriate for the purpose. Inaccurate data can lead to unfair decisions, service denial, or contacting the wrong person.

### 3.6. Storage limitation

Data should not be kept longer than necessary for valid purposes and obligations. The organization needs to define retention periods, storage conditions, deletion or anonymization mechanisms, and backup handling.

### 3.7. Security and integrity

Data needs to be protected from unauthorized access, disclosure, alteration, loss, or destruction. Controls must match sensitivity, scale, context, and potential impact.

### 3.8. Accountability

The organization needs to be able to demonstrate that decisions and processing activities are properly managed. This requires roles, policies, records, assessments, evidence, and oversight mechanisms.

## 4. Identifying data and processing activities

Privacy risk cannot be assessed if the organization does not know what data is being processed, where it flows, who accesses it, and how long it is kept.

### 4.1. Building a data inventory

The inventory can record:

- Relevant groups of individuals: customers, employees, users, candidates, partners, or visitors.
- Data categories: identifiers, contact, transaction, location, behavioral, device, or inferred data.
- Sensitivity levels under applicable laws and internal policies.
- Collection sources and collection methods.
- Purposes and bases for processing.
- Systems, applications, and storage repositories.
- Internal users and external recipients.
- Vendors, processors, and subprocessors.
- Storage locations and data transfer flows.
- Retention periods, deletion mechanisms, and backups.
- Individual rights and request fulfillment workflows.

### 4.2. Data flow mapping

A data flow diagram can show:

~~~text
Data subject
   |
   v
Collection channel
   |
   v
Business application
   |             \
   v              v
Primary storage   Analytics platform
   |              |
   v              v
Authorized users  Derived profile / report
   |
   v
Processor / service provider
   |
   v
Retention, deletion or anonymization
~~~

The diagram should show what data is transferred, the purpose, transmission method, recipients, locations, safeguards, and deletion conditions. It must also include secondary flows such as logs, backups, test environments, remote support, and analytics tools.

### 4.3. Identifying inferred and combined data

Privacy risk does not reside only in initial data fields. A model can infer health, preferences, financial capacity, or behavior from multiple seemingly low-sensitivity data points. Data with names removed can still identify an individual when combined with other sources.

Therefore, it is necessary to evaluate:

- Attributes or profiles generated from data.
- Ability to link with other sources.
- Groups of individuals that could be inferred.
- Intended use of inference outputs.
- Whether individuals can understand or object to the use.
- Risks of bias or discrimination.

### 4.4. Checking inventory completeness

The inventory can be cross-checked against system architectures, application catalogs, contracts, process diagrams, service accounts, data warehouses, vendor lists, and platform cost reports. Interviewing owners is necessary, but it should not be the sole source.

## 5. Identifying privacy risk scenarios

A good risk scenario describes the cause, processing activity or event, data, and potential impact on individuals.

### 5.1. Scenario structure

The following structure can be used:

> Due to [cause or condition], [processing activity or event] may lead to [impact on individuals], affecting [relevant rights, interests, or objectives].

Example:

> Because the application collects location continuously when it is unnecessary for the scheduling function, detailed location data may be used outside the original purpose, exposing movement habits and affecting user safety or privacy.

### 5.2. Common scenario categories

| Category | Scenario | Potential impact |
| --- | --- | --- |
| Excessive collection | Collecting unnecessary data fields | Loss of information control and greater consequences if exposed |
| Purpose misuse | Using data for an incompatible new purpose | Individuals tracked or evaluated beyond expectations |
| Lack of transparency | Incomplete or hard-to-understand notice | Individuals do not know how their data is used |
| Unauthorized access | Employees or outsiders viewing data outside duties | Information disclosure or intrusion into private life |
| Improper sharing | Data sent in error or shared with an unsuitable party | Loss of control and risk of further use |
| Data inaccuracy | Outdated or inaccurate data used for decisions | Individuals evaluated or treated unfairly |
| Inappropriate inference | Combining data to build sensitive profiles | Categorization, exclusion, or discrimination |
| Excessive retention | Data persists after the purpose has ended | Increased likelihood of misuse or exposure |
| Incomplete deletion | Copies or derived data continue to exist | Deletion requests not fully executed |
| Third parties | Processor or subprocessor uses data outside instructions | Loss of control, disclosure, or inappropriate processing |
| Data transfers | Data moves to a new jurisdiction or recipient | Obligations and protection levels may change |
| Automation | Decisions affecting individuals based on poorly controlled models | Biased outcomes, lack of explanation, or difficulty appealing |

### 5.3. Reviewing the entire lifecycle

Risks can emerge at any stage:

1. Purpose design and data selection.
2. Collection and notice.
3. Transmission, ingestion, and data validation.
4. Storage, access, and use.
5. Analysis, combination, and inference.
6. Sharing and processing by third parties.
7. Long-term archiving, backup, and recovery.
8. Responding to individual requests.
9. Deletion, anonymization, or termination of processing.

Assessing only at the time of collection can miss risks in analysis, sharing, backups, and deletion.

## 6. Assessing impacts on individuals

Privacy risk needs to place individuals at the center of analysis. An organization should not measure only its own financial loss or reputational impact.

### 6.1. Types of impact

- **Financial:** fraud, account takeover, financial loss, or remediation expenses.
- **Identity:** impersonation, profile linkage, or using information to assume an identity.
- **Discrimination:** adverse treatment resulting from inference or data classification.
- **Autonomy:** loss of ability to choose or control how data is used.
- **Reputational harm:** personal information disclosed in an adverse context.
- **Psychological:** anxiety, stress, or feeling surveilled.
- **Personal safety:** exposure of location, schedule, or information that may increase harassment risk.
- **Service access:** denial, restriction, or improper handling due to inaccurate data.
- **Loss of opportunity:** effects on employment, credit, education, or other services.
- **Collective harm:** impacts on a vulnerable group or community.

An impact can be hard to reverse even after the organization deletes data from its systems. For example, information already copied by others or used to make a decision can continue affecting the individual.

### 6.2. Factors that increase impact severity

- Data category and sensitivity level.
- Number of individuals affected.
- Direct or indirect identifiability.
- Context and reasonable expectations of individuals.
- Vulnerability or dependence on the service.
- Duration for which data is exposed or misused.
- Linkability with other data.
- Degree of automation and decision impact.
- Reversibility and remediability.
- Geographic scope and groups of individuals involved.

### 6.3. Considering likelihood and severity

A qualitative model may assess:

| Level | Likelihood | Impact severity on individuals |
| --- | --- | --- |
| 1 - Very low | Rare, with multiple preventive conditions | Minor impact, easy to remediate |
| 2 - Low | Unlikely under current conditions | Limited impact, short-lived |
| 3 - Medium | Possible when deviations or changes occur | Significant impact on some individuals |
| 4 - High | Likely to occur or showing recurring signs | Serious impact, hard to remediate, or prolonged |
| 5 - Very high | Very likely or clear enabling conditions exist | May cause severe harm to rights, interests, or safety |

Score multiplication can be used to support screening:

\[
\text{Privacy risk score} = \text{Likelihood} \times \text{Severity}
\]

A score does not replace contextual analysis. A low-likelihood scenario that could cause very severe consequences still needs priority attention. Assumptions, affected groups, data, and assessment limitations must be documented.

### 6.4. Separating impact on individuals and impact on the organization

| Impact on individuals | Impact on the organization |
| --- | --- |
| Loss of data control | Complaints and loss of trust |
| Financial or identity harm | Investigation and remediation costs |
| Discrimination or exclusion | Regulatory inquiries, sanctions, or disputes |
| Exposure of private information | Operational and contractual disruption |
| Safety or psychological impact | Reputational and revenue damage |

The assessment must examine both groups, but business benefits must not overshadow impacts on individuals.

## 7. Process-based privacy risk assessment

A structured process helps the organization embed privacy into decisions before processing begins and continue monitoring throughout the lifecycle.

### 7.1. Step 1 — Define context and purpose

Record:

- Proposed activity, product, or process.
- Processing purpose and expected benefits.
- Groups of individuals involved.
- Business units and participating parties.
- Jurisdictions and potentially applicable obligations.
- Deployment timeline and planned changes.

An unclear purpose is a signal to pause and clarify before continuing the assessment.

### 7.2. Step 2 — Map the data

Identify data, sources, data fields, systems, users with access, recipients, transfer flows, retention periods, and deletion mechanisms. Derived data, logs, copies, and test environments must also be checked.

### 7.3. Step 3 — Identify processing basis and conditions

Cross-check the activity against processing bases, notice obligations, consent conditions, or other mechanisms under applicable law. Determine whether a new purpose is compatible with the original purpose or requires supplemental assessment and information.

Do not assume that a single notice template or one-time consent suffices for every processing activity. Requirements depend on context, roles, and relevant regulations.

### 7.4. Step 4 — Identify scenarios and impacts

For each processing flow, determine:

- What could go wrong or be misused?
- Who could be affected?
- Which data and how many individuals are involved?
- What are the direct and indirect impacts?
- Could the impact be long-lasting or hard to reverse?
- Are there groups requiring additional protection?

### 7.5. Step 5 — Evaluate existing controls

Examine existing measures for:

- Data minimization and purpose limitation.
- Transparency notices and individual choice management.
- Authorization and authentication.
- Encryption, logging, and monitoring.
- Accuracy and data correction processes.
- Retention periods, deletion, and copy handling.
- Processor contracts, instructions, and oversight.
- Intake of individual requests.
- Incident detection, reporting, and response.

Assess based on design, deployment coverage, and operational evidence—not solely on controls written in policy.

### 7.6. Step 6 — Determine residual privacy risk

Assess the remaining risk after controls. State:

- Remaining scenarios and impacts.
- Likelihood and severity levels.
- Assumptions and limitations.
- Groups of individuals still exposed.
- Controls not yet implemented or not yet verified.
- Conditions that would cause risk to rise again.

### 7.7. Step 7 — Select risk treatment options

Options may include:

- Avoiding the data processing or stopping unnecessary features.
- Reducing data and narrowing the purpose.
- Redesigning the flow or architecture.
- Applying technical and organizational measures.
- Transferring part of an activity to a capable party while managing accountability.
- Accepting residual risk with proper authority when permitted and justified.

Transferring an activity to a vendor does not automatically transfer the organization's full legal or governance responsibility.

### 7.8. Step 8 — Approve and monitor

Record the approver, conditions, owner, due date, metrics, and reassessment triggers. The assessment must be updated when purpose, data categories, vendors, technology, or scale change.

## 8. Privacy Impact Assessment and DPIA

Privacy Impact Assessment (PIA) and Data Protection Impact Assessment (DPIA) are structured approaches to identifying and evaluating the impacts of data processing activities. Exact names, mandatory triggers, contents, and procedures depend on the jurisdiction and organizational policy.

### 8.1. PIA

A PIA is commonly used as a method to assess privacy impacts during the design or modification of a processing activity. It helps identify:

- Processing purpose and benefits.
- Data categories and groups of individuals.
- Necessity and proportionality.
- Data flows and participating parties.
- Risks to individuals.
- Mitigations and responsibilities.

An organization can use a PIA as an internal workflow for many project types, even when law does not require a formal DPIA.

### 8.2. DPIA

A DPIA is a data protection impact assessment mandated by some jurisdictions for processing activities likely to pose high risk to individuals' rights and freedoms. Mandatory triggers, contents, and consultation requirements must be determined under applicable law.

Factors commonly reviewed during screening:

- Processing sensitive data or data capable of causing severe consequences.
- Systematic or large-scale monitoring.
- Combining multiple data sources.
- Making automated decisions with significant impact.
- Processing data of vulnerable groups.
- New technologies or processing methods with high uncertainty.
- Activities that could restrict individuals' rights or opportunities.

This list provides indicators for review and does not replace legal criteria. Not every factor automatically triggers a DPIA obligation in every jurisdiction.

### 8.3. PIA/DPIA is not a rubber-stamp formality

The assessment must occur early enough to influence design. Once a project is fully deployed, mitigations may be costly or infeasible.

A useful PIA/DPIA needs to:

- Describe the actual processing activity.
- Evaluate necessity and proportionality.
- Analyze impacts on individuals.
- Define controls and owners.
- Document residual risk and decisions.
- Record consultations or relevant opinions when needed.
- Include a mechanism for reassessment after changes.

### 8.4. Distinguishing privacy risk assessment and DPIA

A privacy risk assessment can be a routine governance activity at the process, system, or organizational level. A DPIA is a specific assessment form that may be required under certain legal conditions. A privacy risk assessment can provide inputs to a DPIA, but it should not be assumed that every internal assessment satisfies all DPIA requirements.

## 9. Privacy risk controls

Controls should be selected based on scenarios and impacts, combining process design, organizational controls, and technical measures.

### 9.1. Privacy by design and privacy by default

**Privacy by design** embeds privacy requirements into system, product, and process design from the outset. **Privacy by default** aims for default configurations that process only the amount of data needed for the specified purpose within an appropriate scope.

Examples:

- Location features operate only when needed for a user-requested function.
- Profile sharing defaults to private.
- Test data is synthetic or anonymized.
- Retention periods are configured rather than indefinite.
- Access permissions align with roles and job duties.
- Unnecessary data fields are removed from forms.

### 9.2. Data minimization

Ways to implement:

- Remove unnecessary data fields.
- Reduce precision or granularity when the purpose permits.
- Collect on an event basis rather than continuously.
- Use aggregated or synthetic data for testing.
- Limit user groups and access scope.
- Separate identifying data from analytics data where appropriate.

### 9.3. Anonymization and pseudonymization

**Pseudonymization** replaces direct identifiers with a code or other value; data can still be linked back to an individual if additional information is available. **Anonymization** aims to ensure an individual can no longer be identified by means reasonably likely to be used in the applicable context.

Removing names or substituting IDs should not be treated as complete anonymization. Re-identification potential, auxiliary data, group size, uniqueness, and linkability must be evaluated.

### 9.4. Access management and security

- Role-based and need-to-know authorization.
- Strong authentication for sensitive permissions.
- Separation of administrative and business permissions.
- Appropriate encryption in transit and at rest.
- Logging of access and changes.
- Periodic access reviews and reviews upon role changes.
- Limits on data exports and sharing.
- Control over vendor remote support access.

### 9.5. Accuracy management and individual rights

- Identify authoritative data sources.
- Allow correction of inaccurate data through defined workflows.
- Handle access, deletion, or objection requests under applicable law.
- Verify requester identity at an appropriate level.
- Record timelines, outcomes, and cases that cannot be fulfilled.
- Synchronize changes with recipients or related systems when needed.

### 9.6. Storage limitation and deletion

- Define retention periods based on purposes and obligations.
- Automate deletion schedules where possible.
- Identify data in backups and archives.
- Manage legal holds or preservation requirements.
- Verify deletion in primary systems and copies per policy.
- Retain deletion evidence only as needed, avoiding retention of unnecessary data.

## 10. Third-party and data flow governance

Vendors may process data for hosting, analytics, customer care, notifications, authentication, technical support, or infrastructure operations. Each participating party increases complexity and can introduce loss-of-control points.

### 10.1. Pre-engagement assessment

Before selecting a vendor, examine:

- What data will be shared and why.
- Roles and processing instructions of the parties.
- Processing and storage locations.
- Subprocessors and rights to change subcontractors.
- Security controls and access permissions.
- Mechanisms supporting individual rights.
- Incident notification and response assistance.
- Retention periods, data return, and deletion.
- Rights to inspect, assess, and receive evidence.
- Termination and data portability at service end.

### 10.2. Processing clauses and instructions

Agreements need to clarify purposes, scope, data categories, groups of individuals, duration, confidentiality obligations, individual rights support, incident handling, subprocessors, audits, and data deletion/return as required.

Generic clauses such as "the vendor complies with all regulations" are usually insufficient to govern a specific processing flow. Responsibilities and proof mechanisms must be described.

### 10.3. Ongoing oversight during engagement

- Review access rights of vendor personnel.
- Check changes in subprocessors and locations.
- Evaluate assurance reports and exceptions.
- Track incidents, complaints, and corrective actions.
- Check data deletion or return upon termination.
- Verify that access permissions have been revoked.

### 10.4. Cross-border data transfers

When data is accessed, stored, or transferred to another jurisdiction, applicable law, party roles, transfer mechanisms, safeguards, and notice or assessment obligations must be identified. Server location should not be assumed to be the sole factor; remote support access and subprocessors can also create data flows.

## 11. Managing individual requests and rights

Depending on applicable law, individuals may have rights to access, rectify, delete, restrict, object, port data, or withdraw consent. Scope, conditions, and exceptions vary across jurisdictions.

### 11.1. Intake workflow

A workflow may include:

1. Receive the request through a published channel.
2. Verify requester identity and authority.
3. Identify relevant data, systems, and units.
4. Check scope of rights and legal exceptions.
5. Assign tasks to data owners or systems.
6. Collect, correct, delete, or process per valid request.
7. Check relevant recipients and copies when needed.
8. Respond within the applicable deadline.
9. Retain evidence and reasons if full fulfillment is not possible.

### 11.2. Control points

- Easy-to-find and easy-to-use intake channels.
- Appropriate identity verification rules.
- Ability to locate data across multiple systems.
- Assigned owners and SLAs.
- Process for handling complex cases or disputes.
- Verification of updates to recipients when needed.
- Logging of request history and outcomes.

### 11.3. Avoiding new risks during verification

Identity verification should not require collecting excessive additional data. Use methods commensurate with sensitivity and impersonation risk, while avoiding sending personal data to the wrong person during response delivery.

## 12. Privacy incidents and personal data breaches

A privacy incident is an event that may affect privacy or how personal data is processed. Some events may simultaneously constitute information security incidents or personal data breaches as defined by applicable law.

Examples:

- Sending a data spreadsheet to an unintended recipient.
- Account compromise leading to access to personal records.
- Loss of a device containing data.
- Data exposed publicly due to misconfiguration.
- Vendor using data outside instructions.
- Incomplete data deletion after purpose completion.
- Automated model using inaccurate data and affecting individuals.

### 12.1. Response workflow

1. Receive and log the event.
2. Preserve evidence and contain further access.
3. Identify involved data, individuals, systems, and recipients.
4. Assess identifiability, scope, and impacts on individuals.
5. Coordinate privacy, security, legal, business, and vendors.
6. Determine notification obligations to individuals or competent authorities under applicable law.
7. Execute mitigations and support affected individuals when needed.
8. Investigate root causes, remediate, and re-verify.
9. Update risk register, findings, and lessons learned.

### 12.2. Distinguishing security events and data breaches

Not every security alert is a personal data breach. Conversely, processing data for an improper purpose can create a privacy incident even without unauthorized access. The organization must evaluate according to legal definitions and obligations, not solely based on cybersecurity tool classifications.

### 12.3. Notification timelines

Notification deadlines and conditions can vary by law, data category, role, and incident severity. A legal/privacy point of contact is needed to determine obligations and applicable timelines. Do not apply a single timeline to all events or wait until the entire investigation finishes before considering notification obligations.

## 13. Data governance in analytics and AI

Analytics, profiling, and AI usage can create new privacy risks because data is combined, inferred, or used to make decisions.

### 13.1. Assessing purpose and input data

- Is the data necessary for the function?
- Can aggregated, synthetic, or less granular data be used?
- Is the training purpose compatible with the collection purpose?
- Does the data contain sensitive or restricted information?
- Is there third-party data or data from unclear usage rights?
- Can identifiers be removed prior to analysis?

### 13.2. Assessing outputs and inferences

- Can the model infer sensitive personal information?
- Are outputs used to rank or make decisions about individuals?
- Is there risk of bias or discrimination?
- Can individuals know about or request review of decisions?
- Can outputs be explained and corrected when input data is wrong?
- Can individuals be re-identified from outputs or aggregated data?

### 13.3. Controls to consider

- Separate training and production environments.
- Limit input data and retention duration.
- Control data access and export permissions.
- Test data and model outputs.
- Monitor inference behavior and re-identification risk.
- Record purposes, model versions, and usage decisions.
- Provide human review mechanisms where appropriate.
- Reassess when data, models, or purposes change.

## 14. Integrating privacy governance into the governance system

Privacy governance needs to be integrated with GRC processes so it does not become an isolated set of records.

### 14.1. Policies and standards

Privacy policies should define principles, scope, roles, responsibilities, approval mechanisms, data management, third-party requirements, incident handling, and oversight. Standards or procedures can detail how to build inventories, conduct impact assessments, fulfill individual rights, and retain evidence.

### 14.2. Risk register

Privacy risks should be recorded with:

- Risk ID and scenario description.
- Processing activity and groups of individuals.
- Data categories and purposes.
- Impacts on individuals and the organization.
- Inherent risk and residual risk.
- Controls, owner, and evidence.
- Treatment plan, deadline, and decision.
- Reassessment triggers and schedule.

### 14.3. Control register

Privacy controls need objectives, scope, frequency, owner, executor, effectiveness criteria, and evidence references. For example, a control reviewing processing purposes before launching a new feature needs assessment records, decisions, and evidence of condition fulfillment.

### 14.4. Third-party risk management

Vendor assessments should incorporate personal data, processing roles, locations, subprocessors, access rights, incidents, individual rights support, and contract termination.

### 14.5. Change management and project governance

Changes in purpose, data fields, integrations, AI models, vendors, or processing locations must trigger privacy risk reassessment. Privacy checkpoints are needed across the project lifecycle, from ideation through deployment and operations.

## 15. Roles and responsibilities

| Role | Responsibilities |
| --- | --- |
| Board / governing body | Oversee direction and material privacy risk levels |
| Executive management | Provide resources, approve policies, and make decisions within authority |
| Privacy officer / DPO if applicable | Advise, monitor obligations, and support assessments per assigned role |
| Business / process owner | Define purposes, processes, and data processing needs |
| Data owner | Manage data, quality, access rights, and retention periods |
| Product owner | Embed privacy requirements into product design and changes |
| CISO / security team | Protect data, monitor, handle incidents, and provide security evidence |
| Legal / compliance | Identify legal obligations, contracts, and notification requirements |
| GRC / risk management | Maintain methodology, risk register, action tracking, and reporting |
| Procurement / vendor manager | Assess and monitor vendors, clauses, and subprocessors |
| IT / engineering | Implement technical controls, logging, retention, and deletion |
| HR | Manage employee data and access rights across the employment lifecycle |
| Internal audit | Independently assess governance, controls, and evidence |

An organization may not have a dedicated privacy officer or DPO title. In that case, clearly designate the responsible person or function and ensure competence and independence appropriate to applicable obligations.

### 15.1. Segregation of duties

The person proposing a processing purpose should not unilaterally approve all related risks if they exceed their authority. System operators do not independently determine legal obligations. Independent reviewers should not be responsible for operating controls they evaluate. The responsibility matrix should state who proposes, who advises, who approves, who executes, and who monitors.

## 16. Measuring and monitoring privacy governance

Metrics help track governance coverage and quality, while avoiding turning volume into a target that replaces actual individual protection outcomes.

| Metric | Meaning | Governance question |
| --- | --- | --- |
| Processing inventory coverage | Percentage of processing activities recorded | Are any activities missing from the inventory? |
| PIA/DPIA completion | Percentage of in-scope projects completing assessment | Are assessments performed before deployment? |
| High residual privacy risks | Number of privacy risks remaining high | Which risks require decisions or resources? |
| Data retention exceptions | Cases retained past due or without retention periods | Which data requires action? |
| Data subject request timeliness | Percentage of requests handled within applicable deadlines | Is the process serving individuals effectively? |
| Privacy incident trend | Trend of privacy events and breaches | Which root causes recur? |
| Third-party assessment coverage | Percentage of data-processing vendors assessed | Are any parties unmonitored? |
| Deletion verification rate | Percentage of deletion requests with verification evidence | Are data and copies properly handled? |
| Privacy training completion | Training completion by role group | Have high-risk groups been trained? |
| Open remediation actions | Number of open/overdue privacy actions | Which owners need support or escalation? |

Each metric needs a definition, denominator, data source, reporting cadence, owner, and action threshold. For example, PIA/DPIA completion rate must clearly define the set of in-scope projects; do not divide by total projects if many do not process personal data.

### 16.1. Tracking changes

Reassess when:

- A new processing purpose arises.
- Additional data categories or new groups of individuals are collected.
- Scale or retention duration increases.
- Data is used for AI, profiling, or automated decision-making.
- Vendors or subprocessors are added.
- Storage locations or remote access rights change.
- Incidents, complaints, or regulatory inquiries occur.
- Laws or policies change.

## 17. Evidence for governance and audit

The organization needs to retain evidence showing that privacy is considered, decided, and monitored in practice.

Records may include:

- Processing activity inventory and data flow maps.
- Purposes, processing bases, and notices to individuals.
- Privacy policies, standards, and procedures.
- PIA/DPIA, screening, and approvals.
- Risk register, control register, and residual risk decisions.
- Data minimization and privacy-by-default design records.
- Data processing agreements and vendor assessments.
- Individual request records and response outcomes.
- Access, modification, and data sharing logs.
- Retention schedules, deletion evidence, and copy checks.
- Incident records, impact assessments, and notifications where applicable.
- Training results, inspections, and corrective actions.
- Metric reports, management reviews, and audits.

### 17.1. Attributes of evidence

Evidence must be:

- Directly relevant to the objective and scenario.
- Clear in source, timestamp, and scope.
- Complete and accurate.
- Verifiable and traceable.
- Protected against unauthorized modification or access.
- Reflective of the assessment period.
- Assigned an owner and change history when needed.

### 17.2. Protecting privacy evidence itself

Privacy evidence often contains personal data. When storing assessment or audit records, minimize unnecessary identifying data, use reference IDs, restrict access, and retain only content needed as proof. Do not create extra copies of sensitive data just for records if de-identified reports or system evidence can be used.

## 18. Practical scenario: privacy risk assessment for a customer care platform

An enterprise wants to deploy a new customer care platform. The platform receives contact details, transaction history, interaction content, and attachments. The vendor hosts data and provides technical support services. The product team proposes using interaction content for quality analysis and training a request classification model.

### 18.1. Defining purposes and scope

The project team separates purposes:

1. Receiving and resolving support requests.
2. Measuring response time and service quality.
3. Detecting fraud or platform abuse.
4. Analyzing content to train or improve models.

Each purpose must be assessed individually for necessity, processing basis, information provided to individuals, and required data. Do not automatically bundle the model-training purpose into the customer support purpose.

### 18.2. Data mapping

The team identifies contact data, customer IDs, interaction content, attachments, access logs, analytics records, and data sent to the vendor. The map shows that support staff, vendor administrators, and analytics teams have different access levels.

### 18.3. Identifying scenarios

- Employees may view interaction content outside their duties.
- Attachments may contain unnecessary sensitive data.
- Remote vendor support may access production data.
- Data may be used to train models outside the original purpose.
- Data in logs or backups may not be deleted alongside primary data.
- Automated classification results may mishandle customer requests.

### 18.4. Assessing impacts

Impacts may include exposure of private information, loss of data control, misclassification, or unexpected use of information. The team evaluates data categories, number of individuals, identifiability, recipients, and reversibility.

### 18.5. Selecting controls

- Collect only data fields needed for support handling.
- Warn users not to send unnecessary data via attachments.
- Authorize access by ticket group and role duties.
- Restrict remote support access, log sessions, and review sessions.
- Define a separate training purpose, assess the processing basis, and de-identify where appropriate.
- Define retention periods for interaction content, logs, and copies.
- Include deletion/return and subprocessor requirements in vendor agreements.
- Test model outputs and establish review mechanisms when misclassification occurs.

### 18.6. Approval and monitoring

The privacy owner coordinates with product, legal, information security, and the vendor to complete the assessment. Unmet conditions are recorded as actions with owners and deadlines. Launch the feature only after mandatory conditions are resolved or properly authorized decisions are documented.

### 18.7. Evidence

- Data inventory and flow diagrams.
- Purpose descriptions and notices.
- Screening/PIA/DPIA results where applicable.
- Permission matrices and review reports.
- Data processing agreements.
- Retention configurations and deletion test results.
- Vendor access logs.
- Model test results and bias/error handling records.
- Approval decisions and risk register.

This scenario shows that privacy risk arises from multiple decisions within the same product. Separating purposes, data flows, and responsibilities helps the organization choose appropriate controls for each activity.

## 19. Common mistakes

- **Treating privacy solely as a legal issue.** Design and operational risks are not addressed early.
- **Assessing only technical security.** A system can be secure yet still collect or use data inappropriately.
- **Overly broad purposes.** It becomes impossible to determine which data is actually necessary.
- **Collecting "just in case."** Data without a clear need increases exposure.
- **Treating pseudonymization as anonymization.** Re-identification risk is not evaluated.
- **Ignoring derived data.** Inferred profiles and model outputs are excluded from scope.
- **Not mapping flows.** Logs, copies, test environments, and subcontractors are overlooked.
- **Using one consent for all purposes.** Processing bases and compatibility are not examined.
- **Not managing retention periods.** Data persists longer than its purpose.
- **Assuming the vendor bears all responsibility.** Organizational roles and obligations are not defined.
- **Assessing after deployment.** Designs become hard to change and remediation costs rise.
- **Measuring only PIA/DPIA counts.** Assessment quality and risk-reduction effectiveness are not measured.
- **Ignoring impacts on individuals.** Analysis focuses only on organizational loss and reputation.
- **Not updating after changes.** New risks go unassessed.
- **Storing excessive evidence containing real data.** Audit records become a new source of privacy risk.

## 20. Privacy governance self-check

When evaluating a data processing activity, ask:

1. Is the processing purpose specific, valid, and approved?
2. Are groups of individuals and data categories fully identified?
3. Are there inferred data, derived data, or linkability with other sources?
4. Are data flows, systems, recipients, and subprocessors mapped?
5. Have processing bases, notices, and applicable conditions been reviewed?
6. Is data minimized relative to the purpose?
7. Have impacts on individuals been analyzed, including hard-to-reverse impacts?
8. Is a PIA or DPIA required under applicable law and policy?
9. Are access controls, security, accuracy, and retention periods appropriate?
10. Are processes in place for individual requests and incident handling?
11. Do vendors have appropriate instructions, contracts, and oversight mechanisms?
12. Is residual privacy risk compared against appetite and approved with proper authority?
13. Are there reassessment triggers when purpose, data, technology, or vendors change?
14. Is evidence traceable and protected from inappropriate access?
15. Do metrics reflect individual protection outcomes rather than merely document counts?

If answers are unclear, record the gaps, assign owners, and complete the assessment before proceeding with activities carrying significant risk.

## Conclusion

Privacy risk is the likelihood that data processing activities adversely affect an individual's rights, interests, safety, or ability to control their information. Risks can arise from excessive collection, purpose misuse, lack of transparency, inappropriate inference, uncontrolled sharing, excessive retention, or improper handling of individual requests. Therefore, assessments must examine the full data lifecycle and center on impacts to individuals.

Privacy risk governance begins by defining purposes, data, groups of individuals, processing flows, and party roles; followed by identifying scenarios, assessing likelihood and impact severity, reviewing controls, and determining residual risk. PIA/DPIA, privacy by design, data minimization, vendor management, individual rights handling, and incident response are components that help reduce risk in context. When responsibilities, decisions, and evidence are linked to the risk register and control register, the organization can account for how data is used, track changes, and improve its protection of individuals.

# Vendor risk assessment

Organizations often rely on vendors to operate cloud infrastructure, store data, develop software, process payments, support customers, or deliver specialized services. Outsourcing enables faster access to capabilities and technology, but it also introduces dependencies and new risk pathways. A vendor may access sensitive data, connect to internal networks, process critical operations, or depend further on sub-vendors. If an organization fails to understand and manage these relationships, an external incident can directly affect the organization's operations, customers, and obligations.

**Vendor risk assessment** is the process of identifying, analyzing, and evaluating risks arising from selecting, using, changing, or terminating a vendor relationship. It examines service criticality, data and access privileges, the vendor's control capabilities, dependencies, fourth parties, and consequences if the service is compromised or disrupted.

Vendor risk assessment is part of third-party risk management. This activity does not stop at a pre-contract questionnaire. Organizations must assess risks across the relationship lifecycle, from identifying needs, pre-selection due diligence, contracting, onboarding, ongoing monitoring, and change management to renewal or termination. The level of due diligence and monitoring must be commensurate with the risk of the service.

## Learning Objectives

After this lesson, learners can:

- Explain the purpose and scope of vendor risk assessment in information security risk governance.
- Identify a vendor's services, data, access privileges, dependencies, and criticality.
- Classify vendors by risk level and select the appropriate due diligence tier.
- Assess inherent risk, vendor controls, and residual risk.
- Collect, examine, and interpret due diligence evidence.
- Define security requirements, audit rights, incident notification, and responsibilities in contracts.
- Establish treatment plans, continuous monitoring, and reassessment upon changes.
- Manage subcontractor risk, dependencies, and service exit plans.

## 1. Concept and Scope of Vendor Risk

A vendor or supplier is an organization or individual that provides products, services, platforms, personnel, or capabilities used by the organization. In an information security context, the concept of a third party can be broader than a direct vendor, encompassing partners, subcontractors, data processors, intermediary platforms, and participants in the supply chain.

Vendor risk is the risk that may affect an organization's objectives due to external relationships. Risk can arise when:

- A vendor fails to protect data or systems as required.
- A service stops operating, degrades in performance, or fails to recover on time.
- Vendor personnel access beyond scope or abuse privileges.
- A vendor is compromised and becomes an intrusion pathway into the organization.
- Data is processed at unapproved locations or by unapproved sub-parties.
- Product, configuration, personnel, or business model changes occur without timely notification to the organization.
- A vendor loses financial viability, ceases operations, or discontinues service support.
- The contract does not clearly define responsibilities, notification timelines, or audit rights.

### 1.1. Common Risk Categories

| Risk category | Description | Example |
|---|---|---|
| Data confidentiality | Data is disclosed or accessed without authorization | A support vendor can download customer data beyond the necessary scope |
| Data integrity | Data is modified, deleted, or processed incorrectly | An integration service records incorrect transaction statuses |
| Service availability | The service is unresponsive or disrupted | A cloud platform outage impacts critical applications |
| Access and identity | Third-party accounts or privileges are improperly managed | A support account remains active after contract termination |
| Supply chain | Risk arising from subcontractors or external components | A notification service relies on another infrastructure provider |
| Legal and contractual | Failure to meet obligations or commitments | Failure to report an incident within the contractual timeline |
| Operational and capability | Vendor lacks personnel, processes, or recovery capability | Lack of support staff during required hours |
| Financial and continuity | Vendor loses the ability to sustain the service | A vendor abruptly ceases business operations |
| Reputational and ethical | Vendor conduct harms reputation or organizational objectives | Privacy violations or inappropriate business practices |
| Strategic and lock-in | Difficulty replacing or migrating away from the service | Data uses proprietary formats with high switching costs |

A single event can span multiple categories. For example, a security incident at a cloud provider can cause data leakage, service disruption, notification obligations, and reputational damage.

### 1.2. Direct Vendors and Supply Chain

A direct vendor may engage other parties to host, support, monitor, or process data. These parties are commonly referred to as subcontractors, subprocessors, or fourth parties depending on the relationship and context.

Organizations need to understand dependencies that are material to their services. It is not always necessary to list every vendor across the entire chain, but it is essential to know the parties that can access critical data, operate essential components, or significantly alter risk levels. Contracts and notification mechanisms must help the organization recognize when a vendor changes sub-parties.

### 1.3. Boundaries of Responsibility

Outsourcing an activity does not mean transferring all risk governance responsibility. The vendor is responsible for fulfilling committed obligations within its scope; the organization still must determine what data is shared, the purpose of use, access privileges, monitoring requirements, and how to respond when the service experiences an incident.

For example, a cloud provider may be responsible for protecting physical infrastructure, but the customer must still configure access privileges, protect credentials, and control data within its own environment. The division of responsibilities depends on the service model, architecture, and contract.

## 2. Vendor Risk Management Lifecycle

Risk assessment must be conducted throughout the relationship lifecycle. A single pre-contract due diligence review cannot cover changes that occur over multiple years of use.

1. **Need identification:** clarify the service to be procured, objectives, and related data and systems.
2. **Initial classification:** determine criticality and preliminary risk to decide the due diligence level.
3. **Pre-selection due diligence:** collect information and evidence and evaluate the vendor's control capabilities.
4. **Decision and approval:** review residual risk, treatment options, and acceptance authority.
5. **Contracting and onboarding:** incorporate security requirements, responsibilities, and monitoring mechanisms into contracts and integration design.
6. **In-use monitoring:** track metrics, incidents, assurance reports, changes, and corrective actions.
7. **Reassessment:** perform periodically or when events alter risk.
8. **Renewal, change, or termination:** re-evaluate needs, terms, transition capability, access revocation, and data disposition.

<CodeBlock language="mermaid" editable>
flowchart TD
    A["Identify service need"] --> B["Classify vendor"]
    B --> C["Conduct due diligence and risk assessment"]
    C --> D{"Is risk manageable?"}
    D -->|No| E["Reject or choose alternative"]
    D -->|Yes| F["Approve and sign contract"]
    F --> G["Onboard and provision access"]
    G --> H["Continuous monitoring"]
    H --> I{"Changes or incidents?"}
    I -->|Yes| J["Reassess and treat"]
    J --> H
    I -->|No| K["Periodic review / renewal"]
    K --> H
    H --> L["Terminate and exit service"]
</CodeBlock>

Each stage must have defined outputs and an accountable owner. For example, a vendor should not be granted access to production data before completing approval and mandatory onboarding controls, unless an exception is managed under proper authority.

## 3. Determining Criticality and Classifying Vendors

Not every vendor requires the same level of due diligence. An office supplies vendor typically poses lower information security risk than a vendor hosting customer records or operating a payment system. Classification helps allocate resources appropriately and focus on relationships capable of causing major impact.

### 3.1. Classification Factors

| Factor | Assessment question |
|---|---|
| Service criticality | If the service stops, which processes halt or degrade? |
| Data type | Does the vendor process personal data, sensitive data, trade secrets, or critical data? |
| Access privileges | Does the vendor access internal networks, privileged accounts, source code, or production environments? |
| Volume and scope | How many records, users, systems, or units are affected? |
| Tolerable downtime | How long can the organization operate if the service is unavailable? |
| Substitutability | Is another vendor or internal alternative feasible? |
| Dependency level | Is the service a single point of failure or dependent on another platform? |
| Obligations and commitments | Are legal, contractual, licensing, or customer requirements involved? |
| Supply chain | Do any sub-parties access data or operate essential components? |
| History and risk indicators | Are there notable incidents, findings, disputes, or financial issues? |

### 3.2. Grouping by Risk Level

A straightforward approach is to divide vendors into three tiers:

| Tier | Typical characteristics | Due diligence level |
|---|---|---|
| High / Critical | Processes sensitive data, accesses critical systems, supports essential services, or is hard to replace | In-depth due diligence, specialist review, strict contractual clauses, and frequent monitoring |
| Medium | Processes data or provides important support services with limited scope and access | Focused questionnaire, key evidence, and periodic review |
| Low | Does not process critical data, has no system access, and is easy to replace | Basic check, standard clauses, and review upon change |

Classification thresholds must be defined by the organization. A vendor may be classified as high risk even if it processes only a small volume of data if that data is particularly sensitive or the service is an essential dependency.

### 3.3. Do Not Rely Solely on Aggregate Scores

Composite scores help with ranking, but they can mask a severe factor. For example, a vendor may have a low average score while holding direct administrative privileges in production. Organizations need escalation criteria or mandatory overrides to prevent an average score from understating a critical risk.

Classification records should document factors, input data, rationale, approver, and review date. If information is incomplete, the status must be marked unverified and the initial due diligence tier should be conservative.

## 4. Inherent Risk Assessment

Inherent risk is the level of risk before considering the effectiveness of applied controls. In vendor assessment, it is necessary to examine the nature of the service and the exposure created by the relationship.

### 4.1. Identifying the Service and Data Flows

Before sending a questionnaire, the organization needs to understand:

- What product or service does the vendor provide?
- Which processes and objectives does the service support?
- What data is collected, stored, transmitted, accessed, or deleted?
- Where is the data processed and by which parties?
- What types of accounts or access privileges does the vendor need?
- Is there connectivity from the vendor into the organization's systems?
- Does the service integrate with other systems or vendors?
- If the service is disrupted, which processes are affected and for how long?

Data flow diagrams and integration diagrams help establish boundaries of responsibility. If a vendor merely states "data is stored securely" without clarifying location, access privileges, and sub-parties, the organization does not yet have sufficient information to assess risk.

### 4.2. Developing Risk Scenarios

Scenarios should state the conditions or causes, the event that may occur, and the consequences for objectives.

Example:

> Because the vendor's support account has broad access privileges and is not time-bound, the account could be abused or compromised to access customer data, leading to information disclosure, notification obligations, and loss of customer trust.

Other example scenarios:

- The vendor ceases service due to an infrastructure outage, disrupting business processes.
- A vendor's sub-party is compromised and leaks data processed in the supply chain.
- The vendor deploys unannounced changes, introducing vulnerabilities or affecting integrity.
- The vendor cannot provide data in a portable format, locking the organization in.
- The vendor fails to meet committed notification timelines or response support.

### 4.3. Assessing Likelihood and Impact

Likelihood assessment may consider exposure level, expected control maturity, incident history, complexity, access privileges, and dependencies. Impact assessment must examine:

- Confidentiality, integrity, and availability of data.
- Ability to sustain critical services and processes.
- Impact on customers, employees, and partners.
- Legal, regulatory, and contractual obligations.
- Remediation, disruption, and vendor transition costs.
- Reputation and trust.

Precise scores should not be assigned when data is lacking. Explicitly document assumptions, uncertainty levels, and information needed.

## 5. Vendor Control Due Diligence

Due diligence is the process of collecting and evaluating information before selecting or continuing to use a vendor. The goal is to determine whether the vendor has capabilities and controls commensurate with the risk level.

### 5.1. Due Diligence Domains

| Domain | Areas to review |
|---|---|
| Information security governance | Policies, roles, risk management, leadership oversight |
| Personnel management | Appropriate screening, confidentiality agreements, training, and access revocation |
| Identity and access | Strong authentication, least privilege, privileged accounts, and reviews |
| Data protection | Classification, encryption, key management, retention, deletion, and sharing |
| Infrastructure security | Configuration, segmentation, endpoint protection, vulnerability and patch management |
| Software development | Source code control, security testing, secrets management, and releases |
| Monitoring and response | Logging, alerting, investigation, notification, and incident coordination |
| Business continuity | Backup, recovery, redundancy, exercises, and recovery capability |
| Subcontractors | Due diligence, approval, monitoring, and change notification |
| Compliance and audit | Certifications, assurance reports, findings, and corrective actions |
| Financial and operational | Service sustainability, staffing, support, and exit planning |

### 5.2. Using Due Diligence Questionnaires

Questionnaires help standardize information gathering, but they should not rely solely on Yes/No answers. Questions must require descriptions of scope, operational execution, and evidence.

Examples:

| Question | Evidence or information to request |
|---|---|
| How are privileged accounts managed? | Provisioning procedure, authentication, logs, and review results |
| Where is customer data encrypted? | Scope of encryption in transit/at rest, key management, and exceptions |
| How are incidents reported? | Procedure, points of contact, timelines, and exercise examples or sanitized records |
| How is the service recovered? | Recovery objectives, test results, and limitations |
| How are subcontractors managed? | List of relevant sub-parties, due diligence criteria, and notification mechanism |
| How are audit findings handled? | Reports, remediation plans, owners, and status |

A vendor may respond that it complies with a standard or holds a certification. Organizations must verify certification scope, legal entity, services, locations, validity period, and exclusions. A certification held by one division does not automatically cover every service the organization purchases.

### 5.3. Due Diligence Evidence

Evidence may include:

- Independent certifications or assessment reports.
- Relevant policies and procedures.
- Architecture diagrams, data flows, and lists of processing locations.
- Descriptions of access controls, encryption, logging, and vulnerability management.
- Recovery test and business continuity exercise results.
- Subcontractor management records.
- Shareable incident reports and corrective actions.
- Contract terms and security schedules.

Evaluate evidence reliability by source, scope, currency, completeness, and verifiability. Self-prepared vendor presentations can be useful for understanding the model, but they are not equivalent to independent reports. Independent reports must also be carefully read for assessment period, scope, exceptions, and the assessor's opinion.

### 5.4. Interviews and Verification

For high-risk vendors, it may be necessary to interview subject-matter experts, request explanations of findings, observe control demonstrations, or conduct on-site/remote assessments under contractual rights. Objectives and scope should be prepared in advance, avoiding unnecessary requests for sensitive data.

If evidence cannot be accessed due to contractual or confidentiality restrictions, document the limitation and assess its impact. Never assume a vendor has strong controls simply because they cannot share documentation.

## 6. Assessing Control Effectiveness and Residual Risk

After reviewing controls, the organization evaluates residual risk. This is the level of risk that remains after accounting for implemented and effective controls.

### 6.1. Distinguishing Commitment, Design, and Operation

- **Commitment:** the vendor states it will implement a measure in a policy or contract.
- **Design:** the measure is described adequately to address the risk within the intended scope.
- **Implementation:** the measure has been deployed in systems and is active.
- **Operation:** there is evidence that the measure is performed consistently over the period.
- **Effectiveness:** results show the measure achieves its objective and reduces risk as expected.

For example, a vendor stating it performs daily backups is design information. Job reports showing tasks ran provide partial operational evidence. Data restore test results meeting target scope and time provide stronger evidence of recovery capability.

### 6.2. Evaluating Residual Risk

To assess residual risk:

1. Identify the inherent risk scenario.
2. List relevant controls and their scope of application.
3. Assess the quality of evidence for each control.
4. Identify gaps, exceptions, and dependencies.
5. Estimate post-control risk level according to the organization's methodology.
6. Compare against risk appetite, thresholds, and acceptance authority.
7. Determine treatment actions or monitoring conditions.

Risk scores should not be reduced merely based on the number of controls. Assess whether measures address the actual root causes or consequences, whether they are independent of one another, and whether they are tested.

### 6.3. Example Assessment Table

| Scenario | Controls reviewed | Gaps | Residual risk and actions |
|---|---|---|---|
| Support account abused | MFA, restricted privileges, session approval, logging | No confirmation of access revocation timeframe | Time-bound access, require logs, and verify revocation |
| Service outage | Backups, redundancy, recovery plan | No recent test results | Require exercise and results report |
| Data transferred to unclear sub-party | Contract clauses, sub-party list | Incomplete list | Require sub-party disclosure and change notification mechanism |

### 6.4. Treatment Decisions

Depending on residual risk, the organization may:

- Accept the vendor and monitor according to plan.
- Require vendor remediation before deployment.
- Add internal controls to reduce dependency or restrict privileges.
- Change the scope of data or services.
- Negotiate additional clauses or audit rights.
- Select another vendor or perform the service in-house.
- Reject or terminate the relationship if risk is unmanageable.

Acceptance decisions must be made by authorized personnel with rationale, scope, duration, and conditions. If risk exceeds appetite or involves mandatory obligations, escalate or select an appropriate alternative.

## 7. Security Requirements in Contracts

Contracts are a vital mechanism for translating due diligence results into enforceable obligations. Clauses must fit the service type, data, access privileges, risk level, and applicable laws.

### 7.1. Topics to Consider

| Topic | Possible provisions |
|---|---|
| Service scope | Services, systems, data, locations, and usage limits |
| Information security | Security obligations, processing purpose, and disclosure limits |
| Access rights | Authorized personnel, authentication, least privilege, and revocation |
| Data protection | Encryption, key management, retention, deletion, and return |
| Subcontractors | Conditions of use, due diligence, notification, and liability |
| Incidents | Timelines, channels, notification content, and response coordination |
| Audit and assurance | Rights to receive reports, inspect, assess, or require remediation |
| Business continuity | Recovery objectives, backups, exercises, and fallback plans |
| Change management | Notification of material changes to service, architecture, or location |
| SLA and support | Service levels, response times, resolution times, and escalation |
| Liability and indemnification | Allocation of responsibility, caps, and remedies as agreed |
| Termination and exit | Transition assistance, data return/deletion, access revocation, and completion confirmation |

### 7.2. Incident Notification Clauses

Clauses should clarify the types of incidents requiring notification, when the clock starts, points of contact, communication channels, minimum content, and update obligations. Do not merely write "prompt notification" if the organization needs specific timelines and procedures.

A vendor may not know the full scope of an incident during initial notification. The contract can specify preliminary information and subsequent updates, depending on legal requirements and agreement. The organization must verify that contractual timelines do not conflict with its own direct obligations.

### 7.3. Audit Rights and Assurance Reports

Audit rights must define scope, notice, confidentiality, access methods, and handling of findings. For shared services, vendors may provide independent assessment reports instead of allowing direct audits by every customer. The organization must evaluate whether the report covers the exact services, legal entity, locations, period, and relevant controls.

If the contract does not allow direct inspection, there must be sufficiently reliable alternative assurance, or the limitation must be documented and risk reassessed.

## 8. Managing Subcontractors and the Supply Chain

Subcontractors may process data, operate components, or deliver essential services. Lack of visibility into these parties can cause the organization to under-scope assessments and miss notifications when the supply chain changes.

### 8.1. Information to Identify

- List of subcontractors relevant to the service.
- Role and service portion performed by each party.
- Data or systems they can access.
- Processing or storage locations.
- Criticality and substitutability.
- Controls and due diligence mechanisms of the primary vendor.
- Notification method when adding, replacing, or terminating subcontractors.

### 8.2. Allocation of Responsibility

The primary vendor is typically contractually liable for subcontracted services, yet the organization still needs to understand the risks and oversight mechanisms. Clarify whether security obligations, incident notification, audit rights, and data deletion requirements flow down appropriately to subcontractors.

Do not assume a primary vendor's certification covers the entire chain. Identify report scope, covered sub-parties, and related exclusions.

### 8.3. Subcontractor Changes

If a vendor changes a sub-party, the organization must assess whether the change alters data locations, access privileges, legal risks, architecture, or resilience. Contractual mechanisms should specify notification methods, objection periods, or reassessment requirements according to the agreement and applicable law.

## 9. In-Use Vendor Monitoring

Risk evolves throughout the relationship. A vendor may acquire another company, change infrastructure, experience incidents, lose key personnel, or degrade in capability. Therefore, a monitoring plan commensurate with risk is needed.

### 9.1. Monitoring Content

- Service levels, availability, and incident resolution times.
- Security incidents, notifications, and corrective actions.
- Changes in architecture, locations, data, and subcontractors.
- Status of certifications and independent assessment reports.
- Open audit findings and remediation deadlines.
- Access privileges of vendor personnel.
- Backup, recovery, and continuity exercise results.
- Financial health, support capacity, and ownership changes where relevant.
- Fulfillment of contractual obligations and compliance requirements.

### 9.2. Reassessment Frequency

Frequency should be based on risk level and rate of change. Example:

| Vendor tier | Illustrative monitoring activities |
|---|---|
| High / Critical | Frequent metric tracking, quarterly or periodic evidence review, comprehensive annual assessment and event-driven reviews |
| Medium | Periodic cycle review, report verification, and review of significant changes |
| Low | Basic review on a longer cycle or upon change |

This is an example of schedule design, not a mandatory frequency for every organization. Adjust based on contracts, regulations, risk levels, and evidence accessibility.

### 9.3. Tracking Metrics

| Metric | Meaning | Notes |
|---|---|---|
| On-time corrective action rate | Capability to resolve findings | Must verify quality of action closure |
| Number of service-related incidents | Incident trend | Must examine severity and scope, not just count |
| Service availability | Ability to deliver service as committed | Verify calculation method and SLA exclusions |
| Incident notification time | Coordination and commitment responsiveness | Define start trigger and receipt timestamp |
| Reviewed access privilege rate | Coverage of access reviews | Verify completeness of total population |
| Unassessed subcontractor changes | Outstanding supply chain risk | Determine materiality of each change |
| Assurance report status | Currency of evidence | Check scope, period, exceptions, and audit opinion |

Metrics need sources, definitions, thresholds, owners, and actions when thresholds are breached. A vendor meeting uptime SLAs can still pose data security risks; never use a single service metric to represent overall risk.

### 9.4. Reassessment Triggers

Conduct an immediate or enhanced reassessment when:

- A severe incident or indicator of data compromise occurs.
- The vendor changes access privileges, architecture, locations, or sub-parties.
- Certifications expire, are suspended, or reveal severe exceptions.
- The vendor fails SLAs or exhibits recurring findings.
- Laws, contracts, or data types change.
- The organization expands its scope of service usage.
- The vendor faces financial distress or ownership changes that could impact service.
- Recovery or exit plans are no longer feasible.

## 10. Managing Vendor-Related Incidents

An incident at a vendor can affect the organization even if internal systems have not been breached. Organizations need defined communication channels, points of contact, impact assessment methods, and coordination procedures.

### 10.1. Pre-Incident Preparation

- Record the vendor's technical, service management, legal, and response contacts.
- Define how notifications are received and verified.
- Clarify which data, systems, and customers could be affected.
- Agree on log and evidence preservation methods.
- Define investigation, remediation, and communication responsibilities.
- Determine notification obligations to customers, partners, or competent authorities.
- Prepare options to restrict access or disconnect integrations when needed.

### 10.2. When an Incident Occurs

1. Receive notification or signals from internal monitoring.
2. Verify affected services, data, and systems.
3. Activate internal response procedures and vendor contacts.
4. Assess scope, severity, timeline, and potential propagation.
5. Preserve evidence and coordinate investigation.
6. Implement containment, recovery, or temporary integration suspension as needed.
7. Determine notification obligations and execute within applicable timelines.
8. Track remediation, verify results, and assess residual risk.
9. Update vendor records, the risk register, and the monitoring plan.

### 10.3. Post-Incident

Evaluate root cause, notification quality, contract effectiveness, coordination capability, and vendor responsiveness. Identify necessary actions such as adding controls, revising clauses, increasing monitoring frequency, or terminating the service. Lessons learned must be translated into concrete changes with assigned owners.

## 11. Continuity and Exit Planning

A vendor may cease operations, raise prices, alter terms, or fail to meet requirements. Without a transition plan, dependency can become a severe risk.

### 11.1. Resilience

Resilience assessment must examine:

- Whether recovery time and recovery point objectives meet needs.
- Whether location, infrastructure, or vendor redundancy exists.
- Whether recovery test results are verified.
- Whether the organization can access data and operate during a vendor outage.
- Whether there is reliance on a single region, platform, or administrative account.
- Whether emergency support operates outside business hours.

### 11.2. Exit Plan

An exit plan describes how to terminate the relationship and transition the service to an alternative. Content should include:

- Conditions triggering the exit plan.
- Decision-maker and coordinator.
- Data to export, formats, and transfer methods.
- Timeline, costs, and transition assistance.
- Methods to verify data completeness and integrity.
- Revocation of accounts, keys, certificates, and connections.
- Data deletion at the vendor and subcontractors as agreed.
- Completion confirmation and proof of data deletion or return.
- Interim operational workarounds and replacement vendors.

### 11.3. Avoiding Vendor Lock-In

Vendor lock-in arises when data uses proprietary formats, applications rely on proprietary APIs, migration costs are high, or staff lack alternative skills. Evaluate data exportability, interoperability, usage rights, and technical documentation right from the selection stage.

An exit plan on paper is not enough. For critical services, the organization should test data export capability, transition time, and alternative operational readiness commensurate with risk.

## 12. Practical Example: Assessing a Cloud Platform Vendor

An enterprise wants to use a cloud platform to host customer records and run a service application. The vendor operates infrastructure across multiple regions, provides backup services, and offers remote technical support.

### 12.1. Initial Classification

The service is classified as high risk because it:

- Processes customer data.
- Supports an application serving core operations.
- Involves support personnel who can access the environment.
- Incurs substantial cost and time to switch vendors.
- Involves subcontractors in infrastructure and support.

### 12.2. Risk Scenarios

| Scenario | Cause/condition | Consequence |
|---|---|---|
| Unauthorized data access | Support account has broad privileges or is compromised | Data exposure, triggering notification obligations and customer impact |
| Service disruption | Regional outage or infrastructure dependency | Application unavailable, operational disruption |
| Failure to recover on time | Inadequate backup plan or testing | Data loss or prolonged downtime |
| Risk from subcontractors | Sub-party processes data without prior assessment | Expanded access scope and loss of supply chain control |

### 12.3. Evidence to Collect

- Independent assessment report and covered service scope.
- Description of the shared responsibility model.
- Information on data storage and processing regions.
- Identity management, support access, and logging mechanisms.
- Encryption scope, key management, and data deletion.
- Recovery test results and recovery objective details.
- List of relevant subcontractors.
- Incident notification procedure and support contacts.
- Audit, service change, and termination clauses.

### 12.4. Evaluation and Decision

Suppose the independent report has appropriate scope, but indicates that certain remote support controls fall outside the assessment scope. The organization must verify how the vendor controls support sessions, approvals, time limits, and logs. If evidence is insufficient, additional measures such as privilege restriction, per-session approval, and log reviews may be required.

After assessing residual risk, an authorized decision-maker determines whether deployment is allowed, accompanied by conditions and a monitoring schedule. Approval should not rely solely on brand reputation or generic vendor certifications.

### 12.5. Post-Deployment Monitoring

During use, the organization tracks availability, incidents, subcontractor changes, assurance reports, and corrective action outcomes. Before renewal, criticality, residual risk, control effectiveness, and exit readiness must be re-evaluated.

## 13. Vendor Management Records and Evidence

Records must be sufficient for others to understand why the vendor was selected, what risks were identified, who approved them, and how the organization monitors them.

### 13.1. Minimum Records

| Record | Contents |
|---|---|
| Vendor profile | Legal entity, services, contacts, locations, and sub-parties |
| Service description | Objectives, scope, systems, data, and integrations |
| Risk classification | Criticality level and classification rationale |
| Inherent assessment | Scenarios, likelihood, impact, and assumptions |
| Due diligence records | Questionnaires, documents, reports, and interviews |
| Control assessment | Design, implementation, operation, exceptions, and limitations |
| Residual risk | Assessment results and comparison with appetite |
| Decision | Approver, rationale, conditions, and duration |
| Contract | Security, data, SLA, incident, and exit clauses |
| Monitoring plan | Metrics, frequency, contacts, and thresholds |
| Incidents and findings | Records, root causes, actions, and verification |
| Renewal/termination | Reassessment, transition, access revocation, and data disposition |

### 13.2. Protecting Records

Vendor records may contain audit reports, architecture diagrams, vulnerability details, personal data, and commercial terms. Access must be restricted, sharing protected, retention periods defined, and versions tracked. Never transmit vendor security reports over unapproved channels or store them in uncontrolled repositories.

## 14. Roles and Responsibilities

Vendor risk management requires coordination among the business unit using the service, procurement, legal, information security, technology, compliance, and risk management.

| Role | Typical responsibilities |
|---|---|
| Business owner | Define needs, criticality, and impact if the service is disrupted |
| Procurement | Coordinate selection, vendor documentation, and commercial processes |
| Information security | Assess controls, access privileges, data, incidents, and evidence |
| Legal/compliance | Review obligations, contracts, audit rights, and notification clauses |
| Technology/infrastructure | Assess architecture, integrations, configuration, and technical dependencies |
| Risk owner | Review residual risk and track treatment actions |
| Vendor relationship owner | Monitor performance, changes, renewals, and termination |
| Approving authority | Decide on selection, risk acceptance, or exceptions within authority |

RACI can be used to define who is responsible, accountable, consulted, and informed. One person may hold multiple roles, but critical decisions must undergo appropriate review with no accountability gaps.

## 15. Common Pitfalls in Vendor Risk Assessment

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Assessing only before signing | Misses risks emerging during use | Establish monitoring and event-driven reassessment |
| Using one questionnaire for all vendors | Over- or under-assessing vendors | Classify by data, access, criticality, and dependencies |
| Relying solely on self-attestation | Risk of accepting unverified claims | Request evidence and verify scope |
| Treating certifications as total assurance | Misses out-of-scope services, locations, or exclusions | Verify scope, period, legal entity, and exclusions |
| Not understanding data flows | Overlooks sub-parties or processing locations | Require data flow, integration diagrams, and party lists |
| Ignoring support access privileges | Leaves broad access pathways into the environment | Restrict privileges, time, approvals, and session monitoring |
| Failing to assess residual risk | Selection decisions lack foundation | Link controls, evidence, gaps, and risk appetite |
| Contracts lacking operational clauses | Difficult to demand notification, audit, or remediation | Review security and service terms before signing |
| Not monitoring subcontractors | Misses supply chain changes | Require notification and assess material sub-parties |
| Lacking an exit plan | Lock-in or disruption upon termination | Prepare data transfer, access revocation, and alternatives |
| Failing to track findings | Issues recur or become overdue | Assign owners, deadlines, and verify effectiveness |
| Closing records without evidence | Cannot prove risk was managed | Document open limitations and conditions |

## 16. Practical Vendor Assessment Workflow

The following workflow can be applied to a new service or an existing relationship reassessment:

1. **Define the service:** describe objectives, scope, data, systems, and users.
2. **Map dependencies:** identify connections, data flows, direct vendors, and sub-parties.
3. **Classify:** evaluate criticality, access privileges, data, and substitutability.
4. **Identify scenarios:** state potential causes, events, and consequences.
5. **Plan due diligence:** select suitable questionnaires, evidence, interviews, and inspection depth.
6. **Assess controls:** examine design, implementation, operation, and evidence limitations.
7. **Evaluate residual risk:** compare against risk appetite and acceptance criteria.
8. **Determine treatment:** require remediation, add controls, adjust scope, or reject.
9. **Approve and contract:** identify authorized approver and embed requirements into the contract.
10. **Onboard securely:** verify integrations, access privileges, data, and monitoring mechanisms.
11. **Monitor:** review metrics, incidents, reports, and changes.
12. **Reassess or exit:** review upon trigger events, renewal, or termination.

## 17. Self-Check

### Question 1

A vendor only stores encrypted data and has no system administration privileges. Can we assume the vendor is low risk? Why or why not?

**Hint:** Consider who manages the encryption keys, whether data is encrypted in all required states, whether the vendor can access metadata or copies, how critical the service is, and whether sub-parties are involved. Encryption does not eliminate all risks.

### Question 2

A vendor presents a valid information security certification. What must be checked before using the certification as due diligence evidence?

**Hint:** Check the legal entity, services, locations, certification scope, standard and version, certification body, validity period, exclusions, and out-of-scope systems. Supplement evidence for service-specific risks if not covered by the certification.

### Question 3

Why must vendor assessment also examine subcontractors?

**Hint:** Sub-parties may process data, operate essential components, or hold access privileges. Changes at a sub-party can alter processing locations, data flows, security posture, and resilience of the primary service.

### Question 4

A vendor meets its availability SLA but has an unresolved critical audit finding. Can we conclude vendor risk is well managed?

**Hint:** No. SLAs only reflect part of service performance. You must evaluate the finding, scope, impact, remediation plan, evidence, and residual risk.

### Practical Exercise

Select a hypothetical service such as a cloud platform, HR management system, payment service, or technical support provider. Create a vendor assessment record:

| Item | Requirement |
|---|---|
| Service and data | Describe objectives, data, systems, access privileges, and processing flows |
| Classification | Determine risk tier and explain deciding factors |
| Scenarios | Write at least three scenarios with cause, event, and consequence |
| Due diligence | Prepare questions and evidence for key control domains |
| Residual risk | Document gaps, assumptions, and post-control risk level |
| Contract | Specify required clauses for data, incidents, audit, sub-parties, and exit |
| Monitoring | Select metrics, frequency, and reassessment triggers |
| Decision | Propose conditional acceptance, remediation requirement, or alternative |

Once completed, ask someone else to review the record and answer: what service is the organization buying, what data and privileges are shared, what are the key risks, what evidence supports the assessment, who is accountable, and what conditions trigger reassessment? If these cannot be answered, add the missing details before proposing approval.

## Key Takeaways

Vendor risk assessment helps organizations understand and manage risks arising from using external products, services, and capabilities. Assessment must begin with the service, data, access privileges, and dependencies; classify vendors by criticality; verify controls with evidence; assess residual risk; embed requirements into contracts; and monitor across the entire lifecycle. Subcontractors, incidents, service changes, and exit capability must all be addressed. Outsourcing does not eliminate the organization's risk governance responsibility.

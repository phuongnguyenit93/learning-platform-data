# Data controller and processor

## Learning objectives

After this lesson, learners can:

- Explain the roles of data controller and data processor in personal data governance.
- Distinguish between the party determining processing purposes and means and the party performing processing under instructions.
- Determine party roles based on actual activities, decision-making authority, and responsibilities in each processing operation.
- Identify scenarios involving multiple controllers, joint controllers, processors, and subcontractors.
- Translate legal roles into responsibilities, contractual clauses, controls, and evidence.
- Manage risks when selecting, monitoring, and terminating relationships with data processors.

## 1. Why distinguish between data controller and data processor?

Organizations regularly collect, store, use, share, or delete personal data to deliver products and services. Some activities are carried out by the organization itself; others are delegated to platform providers, hosting services, support centers, analytics firms, or technology partners. When multiple parties participate, it is necessary to determine who decides why data is processed, who determines the essential means, and who executes operations under instructions.

A **data controller** is typically the entity that determines the purposes and essential means of processing personal data. A **data processor** is typically the entity that processes personal data on behalf of the controller according to authorized instructions. This distinction is used across many data protection frameworks, though exact terminology, criteria, and obligations depend on applicable law.

Accurately distinguishing roles helps an organization define legal and operational responsibilities, structure contracts, select vendors, conduct impact assessments, control access, handle data subject requests, and respond to incidents. If an organization labels a vendor a processor while in practice the vendor independently decides processing purposes, the classification on paper may not reflect actual operations.

For example, an enterprise decides to collect names, addresses, and purchase histories to deliver products, provide customer care, and manage warranties. The enterprise chooses the purposes, data categories, and retention periods. It engages a platform provider to host and retrieve data under instructions. In this activity, the enterprise typically acts as controller while the vendor typically acts as processor. However, if the vendor uses customer data for its own independently determined purposes, that activity must be evaluated separately for role and processing basis.

## 2. What is a data controller?

The controller is the entity responsible for deciding the reason and objective of processing personal data, along with the essential means to achieve that objective. The controller typically determines which data to collect, what it is used for, which groups of data subjects are involved, who receives the data, and when it must be deleted or retained under obligations.

Examples of decisions typically belonging to the controller:

- Determining the purpose of collecting customer data to deliver services, process payments, or fulfill warranties.
- Deciding necessary data categories and relevant data subject groups.
- Identifying the lawful basis or condition for processing under applicable law.
- Deciding data recipient categories and sharing purposes.
- Defining retention periods based on purposes, legal obligations, and business needs.
- Establishing workflows to receive and fulfill data subject requests.
- Deciding whether impact assessments or regulatory notifications are required.

A controller may engage other parties to perform technical operations, but outsourcing does not automatically transfer all governance responsibility to the processor. The controller must still define purposes, select capable processors, issue valid instructions, monitor execution, and handle obligations belonging to it.

A controller does not need to operate servers directly or view every data record. An organization can use cloud services, SaaS platforms, and external support centers and still remain the controller if it determines the purposes and essential means of processing.

## 3. What is a data processor?

A processor is an entity that processes personal data on behalf of a controller under instructions and within an authorized scope. A processor may perform storage, transmission, backup, requested analytics, customer support, notification delivery, or infrastructure operations. Processors often have discretion over certain technical and organizational means to deliver the service, but they must not unilaterally alter processing purposes or exceed valid instructions.

Examples of processor activities:

- Storing customer data on a cloud platform according to configurations and retention periods set by the controller.
- Sending transactional emails using recipient lists and content provided by the controller.
- Operating a payroll system according to rules and data supplied by the enterprise.
- Supporting customer requests by accessing records within a granted scope.
- Backing up and restoring data per service requirements.
- Processing data using algorithms approved by the controller solely for agreed purposes.

A processor may determine non-essential means such as organizing support teams, internal monitoring tools, or detailed technical configurations, provided contracts and laws allow it. However, when a processor independently decides a new purpose—such as using data for its own advertising, training proprietary products, or selling data—that activity may exceed processing on behalf of the controller and trigger different responsibilities.

Processors typically must ensure personnel are authorized and bound by confidentiality, deploy appropriate security safeguards, assist controllers in fulfilling obligations, notify incidents, control subcontractors, and handle data at service termination per contract and applicable law.

## 4. Distinguishing controller and processor

| Criterion | Data controller | Data processor |
|---|---|---|
| Core role | Determines purposes and essential means of processing | Processes on behalf of the controller under instructions |
| Processing purpose | Defines why processing is needed | Does not set independent purposes for delegated activities |
| Data categories | Determines data needed for the purpose | Processes data within authorized scope |
| Data subjects | Determines groups whose data is processed | Accesses those groups' data to deliver the service |
| Retention period | Sets retention requirements based on purposes and obligations | Executes agreed retention and deletion/return instructions |
| Data recipients | Decides sharing and sharing purposes | Shares only under instructions or permitted grounds |
| Data subject rights | Responsible for organizing request workflows per role and applicable law | Supports the controller when requests involve data under processing |
| Subcontractors | Decides or approves use of processors under applicable mechanisms | Uses subprocessors only under permitted conditions and remains accountable per agreement |
| Oversight | Selects, assesses, and monitors processors | Provides information, evidence, and inspection support |
| Data incidents | Assesses obligations, decides notifications, and coordinates controller duties | Notifies the controller promptly and assists investigation and remediation |
| Accountability | Accountable for decisions within its control | Accountable for processor obligations and contractual commitments |

Role classification should not rely solely on contractual labels or org charts. Examine who actually decides purposes, who holds authority over essential means, how data is used, and what activities each party performs.

## 5. Purposes and means of processing

Distinguishing controller and processor depends heavily on determining who decides the purposes and means of processing. Both concepts must be understood in terms of actual operations.

### 5.1. Purpose of processing

The processing purpose answers: why is the data processed? Examples:

- Creating and managing user accounts.
- Performing sales or service delivery contracts.
- Processing payments and reconciliation.
- Sending order or service change notifications.
- Detecting fraud and protecting systems.
- Meeting legal retention or reporting obligations.

An organization may have multiple distinct purposes for the same dataset. Each purpose must be defined and evaluated separately for necessity, processing basis, data scope, duration, and recipients.

### 5.2. Essential means

Essential means usually involve major decisions such as data categories, subject groups, recipients, retention periods, and usage methods that significantly impact individual rights. Whoever decides these factors may be a controller or joint controller depending on context and applicable law.

### 5.3. Non-essential technical means

A processor may be permitted to choose technical details to deliver a service, such as server types, storage partitioning, backup mechanisms, or monitoring tools, provided instructions, security standards, and contractual limits are met. Selecting technical details does not automatically make a processor a controller.

The boundary between essential and non-essential means can vary by law and context. When a vendor's decision affects purposes, scope, data categories, or individual rights, re-evaluate roles rather than assuming it is merely a technical choice.

## 6. Determining roles based on actual activities

An organization can be a controller in one activity, a processor in another, and a joint controller with another party in a third activity. Roles are not necessarily fixed across an entire contract or organization.

### 6.1. Questions to determine roles

When analyzing a processing activity, ask:

1. Who decides why the data is processed?
2. Who defines the data subject groups and data categories to collect?
3. Who decides who receives the data and for what purpose?
4. Who sets retention periods or deletion criteria?
5. Can the service provider use the data for its own purposes?
6. Which party issues instructions and which party executes them?
7. Who is responsible for receiving and responding to data subject requests?
8. Who decides how to proceed when purposes or scope change?
9. Do parties jointly determine a purpose or essential means?
10. Does operational reality match the role allocation in the contract?

### 6.2. Example of a party holding multiple roles

A technology company provides HR management services to enterprises. When hosting client employee records under instructions, the technology company may act as a processor. However, the company also collects contact details of client representatives to manage its own contracts and billing. For that commercial relationship management activity, the company may independently determine purposes and act as a controller.

Therefore, do not assign a single role label to an entire relationship if multiple distinct processing activities exist. Map each purpose or processing activity and determine the corresponding role.

## 7. Joint controllers and third parties

### 7.1. Joint controllers

In some situations, two or more parties jointly determine the purposes and essential means of a processing activity. Depending on the applicable legal framework, they may be considered joint controllers. Merely using the same vendor or deriving mutual benefit from data does not automatically create joint controllership; substantive participation in processing decisions is required.

For example, two businesses jointly design a loyalty program, jointly deciding what data to collect, analytical purposes, target audiences for offers, and how profiles are shared between them. That activity may require assessing potential joint controllership under applicable law.

When joint controllership exists, parties must define in writing how responsibilities are allocated—especially regarding transparent notices, data subject request handling, security, incident notification, and contact points. Internal allocation agreements do not necessarily eliminate individual rights or statutory legal liabilities.

### 7.2. Third parties

A third party is another entity participating in or receiving data in a processing activity that is not necessarily the controller, processor, or joint controller in that same relationship. Formal definitions depend on applicable law. For instance, an organization may receive data for its own purpose and become an independent controller for subsequent processing.

Do not assume every data recipient is a processor. A partner receiving data to provide its own service may independently determine its purposes and obligations. Before sharing, determine roles, sharing basis, purpose, data scope, protection duties, and transparency mechanisms for data subjects.

### 7.3. Subprocessor

A processor may engage another vendor to perform part of the service, such as a data center, email delivery provider, or support contractor. This downstream vendor is commonly called a subprocessor if it processes data on behalf of the processor within the service chain.

Using subprocessors must comply with controller conditions, contracts, and applicable law. The processor must ensure subprocessors are bound by appropriate data protection obligations and maintain responsibility under the main agreement. The controller needs mechanisms to be informed, assess, and object to or approve changes per agreed terms.

## 8. Governance responsibilities of a controller

The controller must govern all processing activities within its decision scope. Specific obligations vary by applicable law, but from a governance perspective typically include:

- Defining clear, lawful, and necessary processing purposes.
- Establishing the legal basis or processing condition under law.
- Collecting only relevant data and limiting scope to what is necessary.
- Providing transparent information to data subjects as required.
- Setting retention periods and deletion or anonymization criteria.
- Ensuring data access and sharing are controlled.
- Selecting capable processors with suitable safeguards.
- Executing data processing agreements and issuing clear instructions.
- Monitoring compliance by processors and subprocessors.
- Conducting impact assessments and managing risks when required by law or risk level.
- Establishing workflows to receive data subject requests.
- Coordinating incident response and fulfilling its notification obligations.
- Maintaining records, evidence, and accountability.

A controller cannot offload all responsibility via a clause stating the processor "bears all responsibility for data." Contracts can allocate tasks and liabilities between parties, but they do not automatically eliminate statutory obligations resting on the controller.

## 9. Governance responsibilities of a processor

A processor must deliver services within scope, safeguard data, and support the controller. Specific obligations vary by law and contract, but an appropriate governance model typically includes:

- Processing data only under valid instructions and authorized scope.
- Ensuring authorized personnel are subject to confidentiality obligations.
- Implementing technical and organizational measures appropriate to risk.
- Assisting the controller in fulfilling data subject requests where possible.
- Supporting impact assessments, reviews, and supplying necessary information.
- Notifying the controller upon discovering data incidents or breaches per agreed timelines and applicable law.
- Not engaging subprocessors without satisfying agreed approval or notification conditions.
- Maintaining processing records and providing evidence within necessary scope.
- Supporting audits or assessments per contractual terms.
- Returning, deleting, or handling data at service termination per instructions and applicable retention mandates.
- Notifying the controller if an instruction appears to violate law, via an appropriate mechanism.

A processor needs instruction management mechanisms to avoid processing based on unclear sources or unauthorized requests. When a controller requests purpose changes or data expansion, the processor should verify instructions, assess impacts, and update agreements before deployment.

## 10. Data Processing Agreement (DPA)

When a controller engages a processor to process data, the parties typically require a Data Processing Agreement (DPA) or equivalent contractual clauses. A DPA clarifies scope, instructions, responsibilities, and oversight mechanisms. A DPA does not replace the service agreement or statutory obligations; it supplements them with specialized terms for data processing.

### 10.1. Required components

| Component | Content to define |
|---|---|
| Parties and roles | Controller, processor, and accountable points of contact |
| Subject matter of processing | Type of service or processing activity contracted |
| Duration | Processing timeframe and termination conditions |
| Purpose | Purposes for which the processor is authorized to process data |
| Data categories | Categories of personal data processed |
| Data subject categories | Customers, employees, users, or other groups |
| Instructions | How controller instructions are issued, changed, verified, and stored |
| Confidentiality | Personnel confidentiality obligations and access controls |
| Security of processing | Technical and organizational measures and verification mechanisms |
| Subprocessors | Conditions of use, notification, approval, and accountability |
| Individual rights | Assistance with intake and fulfillment of requests |
| Data incidents | Timelines, content, contacts, and response assistance |
| Assessments and audits | Reports, inspection rights, scope, and finding remediation |
| Data transfers | Locations, recipients, mechanisms, and transfer conditions |
| Service termination | Data return, deletion, backups, and confirmation |
| Liability and coordination | Allocation of tasks, costs, notifications, and dispute handling |

### 10.2. Processing instructions

Instructions must be specific enough for the processor to understand which data is processed, for what purpose, using which operations, for what duration, and who holds authority to request changes. Instructions can sit in contracts, annexes, service configurations, or approved documents, provided they are traceable and verifiable.

If instructions change via email or ticketing systems, ensure senders are authorized and records are retained. Vague instructions such as "use data to improve service" must be clarified regarding data categories, purposes, scope, duration, and access rights.

### 10.3. Contracts do not replace oversight

A DPA establishes responsibility allocation but does not by itself prove processor compliance. The controller still needs pre-signing due diligence, periodic reviews, incident tracking, assurance report reviews, subprocessor checks, and deletion verification at termination.

## 11. Selecting and monitoring processors

Selecting a processor is a risk management decision. Cost or product features are insufficient to evaluate whether a vendor is fit for the entrusted data and services.

### 11.1. Pre-selection due diligence

The controller should evaluate:

- Technical and organizational capability to protect data.
- Experience processing similar data categories and scale.
- Identity, privileged access, and authentication management.
- Encryption, key management, backup, and recovery.
- Monitoring, logging, and incident response.
- Vulnerability, change, and software development management.
- Processing locations and data transfer mechanisms.
- Subprocessor lists and dependency chains.
- Ability to supply evidence, reports, and audit support.
- Business continuity, service exit, and data return plans.
- History of incidents, findings, and corrective actions.

### 11.2. Monitoring during service delivery

Monitoring should reflect data sensitivity, processing scale, potential impact, and dependency level. It can combine:

- Reviewing assurance reports or certifications.
- Tracking SLAs and service metrics.
- Examining incident reports and corrective actions.
- Assessing subprocessor, location, or service changes.
- Checking compliance with instructions and purpose limits.
- Reviewing access rights and support accounts.
- Conducting inspections or audits per contract.
- Testing capabilities for data return, deletion, and transfer.

### 11.3. Reassessing upon changes

Reassess when the vendor changes architecture, locations, subprocessors, usage purposes, data categories, support permissions, or security mechanisms. Severe incidents, audit reports with major findings, or legal changes can also trigger reassessment.

Do not assess a processor once before signing and treat that result as valid indefinitely. Data processing relationship risks evolve with services, technologies, personnel, and supply chains.

## 12. Data subject rights and inter-party coordination

Data subjects may hold rights under applicable law, such as rights to be informed, access, rectify, delete, restrict, or object to certain processing activities. Specific lists and conditions for exercising rights vary across legal frameworks.

The controller is typically responsible for organizing workflows to receive, verify, and respond to requests. The processor must assist the controller when data resides in processor-operated systems or when retrieval, correction, export, or deletion is needed.

Coordination procedures should specify:

- Intake channels and accountable points of contact.
- How requester identity is verified.
- How requests route to the right controller.
- Deadlines within which the processor must search or supply data.
- How data is corrected, exported, restricted, or deleted in systems.
- How backups, logs, and data at subprocessors are handled.
- How results and response evidence are logged.

A processor should not independently answer an individual rights request at its own discretion if the contract requires forwarding to the controller, unless applicable law or specific circumstances require otherwise. Simultaneously, the processor needs timely forwarding processes so the controller does not miss statutory deadlines.

## 13. Data incidents and coordinated response

Incidents involving personal data can occur at the controller, processor, or subprocessor. An incident at a vendor may affect data across multiple clients; an incident at a controller may also involve systems operated by a processor.

### 13.1. Coordination responsibilities

The processor must notify the controller within contractual timelines and applicable legal requirements, supply available details, preserve evidence, and assist investigation. The controller assesses scope, data categories, subject groups, consequences, notification duties, and mitigations within its responsibility.

### 13.2. Initial notification contents

Initial notifications should supply known information, such as:

- Time of discovery and estimated incident start time.
- Involved systems, services, and data categories.
- Groups of data subjects potentially affected.
- Nature of the incident and signs of access, loss, alteration, or disruption.
- Containment and remediation steps already taken.
- Coordination contact and schedule for next updates.
- Missing information and verification plan.

Do not delay contractual notification simply because investigation is incomplete if terms require prompt initial notice. Send confirmed facts, clearly note unknowns, and update as progress unfolds.

### 13.3. Procedures must be tested

Parties should test contact lists, timelines, fallback channels, log preservation workflows, investigative access rights, and decision-making mechanisms. If a processor can only contact the controller during business hours while services operate 24/7, that is a gap requiring remediation before an incident occurs.

## 14. Data transfers and processing locations

Personal data may be stored or accessed from multiple countries, territories, or cloud regions. Cross-border data transfers or remote access may be subject to specific legal, contractual, and policy requirements.

The controller must identify:

- Where data is stored and from where it can be accessed.
- Which processors and subprocessors participate in processing.
- Whether data is forwarded to other parties.
- Legal mechanisms or conditions governing data transfers.
- Safeguards during transmission, storage, and access.
- Notification and approval processes when locations change.
- Evidence to retain proving assessment and control.

The processor must be transparent about processing locations and chains within contractual scope, notify changes per agreed mechanisms, and never transfer data beyond authorized boundaries.

Do not assume that encryption or security clauses automatically satisfy all transfer requirements. Specific obligations depend on laws of relevant jurisdictions, data categories, party roles, and transfer conditions.

## 15. Terminating a data processing relationship

When a service ends, the controller must ensure data is returned, migrated to another vendor, or deleted per instructions and applicable retention duties. Closing a service account or terminating a contract does not automatically prove data has been removed from all copies.

A termination plan should include:

- Identifying data, copies, logs, and configurations within handover scope.
- Selecting usable formats and transfer methods.
- Verifying completeness and integrity of returned data.
- Revoking processor accounts, keys, connections, and access permissions.
- Defining deletion timelines for primary data, backups, and subprocessor data.
- Handling data subject to legal retention obligations or valid disputes.
- Obtaining return or deletion confirmations per contract terms.
- Maintaining transition support for the required period.
- Retaining evidence and updating risk registers and vendor catalogs.

The processor must execute contractual termination instructions, ensure subprocessors carry out corresponding obligations, and supply evidence within required scope. If data must be retained for legal duties, specify the scope, duration, purpose, and access controls during that retention window.

## 16. Practical example: enterprise engaging a customer care platform

A retail enterprise provides customer care via phone, email, and mobile app. The enterprise collects names, phone numbers, delivery addresses, order histories, and interaction content to handle requests, deliveries, and warranties. It engages a SaaS vendor to store records, route requests, and support data lookups.

### 16.1. Determining roles

The enterprise decides data usage purposes, data categories, customer groups, retention periods, and employee access groups. The enterprise is typically the controller for customer management activities.

The SaaS vendor stores and processes records per configurations, instructions, and service scope. For this activity, the vendor is typically the processor. The vendor may choose technical details such as storage partitioning or monitoring tools, provided contractual terms are met and purposes are not unilaterally altered.

If the vendor wants to use interaction content to develop its own products or train its own models, purposes, roles, processing bases, and data subject rights must be evaluated separately. This activity cannot be assumed to fall within initial processing instructions.

### 16.2. Required controls and clauses

| Topic | Controller responsibilities | Processor responsibilities |
|---|---|---|
| Purpose and data | Define purposes, data categories, and necessary limits | Process solely within assigned scope |
| Access rights | Approve user groups and business roles | Protect operational accounts, restrict support staff |
| Security | Define requirements and monitor compliance | Implement committed encryption, logs, and technical controls |
| Customer requests | Receive, verify, and decide responses | Assist with lookup, export, correction, or deletion |
| Incidents | Assess obligations and decide notifications | Notify promptly, preserve evidence, and assist investigation |
| Subprocessors | Review and approve per contractual mechanism | Disclose changes, bind obligations, and monitor sub-parties |
| Service end | Instruct handover or data deletion | Return, delete, and supply confirmation per agreement |

### 16.3. Emerging scenario

The vendor announces a new subprocessor to support call quality analysis. The controller needs to determine whether the subprocessor accesses call content or identifying data, what the processing purpose is, where data is stored, who holds access, and whether contract terms require prior approval.

If the subprocessor needs to use call recordings for its own purposes, parties must reassess roles and processing bases. If the subprocessor analyzes solely under the processor's instructions to deliver services for the controller, processing chain assessments, contracts, and control evidence must be updated.

This example illustrates that roles are defined per activity rather than merely by company name. A vendor can be a processor for client customer data inside a SaaS system while acting as a controller for contact and billing data of its enterprise clients.

## 17. Records and evidence for role governance

To demonstrate role allocation and oversight, an organization needs traceable records.

| Record | Content |
|---|---|
| Processing activity map | Purposes, data, data subjects, participants, and data flows |
| Role assessment | Rationale determining controller, processor, joint controller, or third party |
| Contracts and DPA | Instructions, scope, obligations, subprocessors, incidents, audits, and termination |
| Vendor assessments | Capabilities, controls, certifications, risks, and selection decisions |
| Subprocessor catalog | Name, service, data, locations, approval status, and review date |
| Instruction evidence | Processing requests, approvals, changes, and communication history |
| Incident records | Notification timing, scope, evidence, actions, and updates |
| Individual rights records | Requests received, forwarding, responses, and outcomes |
| Oversight reports | SLAs, audits, periodic assessments, findings, and remediation |
| Termination records | Handover, permission revocation, deletion confirmations, and remaining duties |

Records must be protected according to sensitivity. Avoid placing live personal data into tracking tables when reference IDs suffice. Access permissions, retention periods, and change histories of records must be controlled.

## 18. Common mistakes

- **Trusting contractual labels:** calling a party a processor when in practice it independently decides processing purposes.
- **Assuming outsourcing transfers all responsibility:** controller stops monitoring or accounting for processing activities.
- **Lumping all activities into one role:** failing to distinguish activities a vendor executes on behalf of a client from activities performed for its own purposes.
- **Confusing technical means with purposes:** thinking a processor choosing technical tools automatically becomes a controller, or overlooking when they decide new purposes.
- **Overly generic DPAs:** failing to specify data categories, instructions, duration, incidents, subprocessors, and termination procedures.
- **Not controlling instructions:** accepting change requests from unauthorized persons or failing to log history.
- **Overlooking subprocessors:** not knowing who receives data and where it resides.
- **Relying solely on certifications:** failing to check scope, exceptions, reporting periods, and customer-side responsibilities.
- **Lacking coordination workflows for individual rights:** processor does not know how to forward requests; controller misses deadlines.
- **Delayed incident notification:** contracts lack contacts, timelines, or fallback communication channels.
- **Ignoring data at termination:** missing backups, accounts, subprocessor data, or retention obligations.
- **Treating a company as having only one role:** failing to assess roles per specific processing activity.

## 19. Self-check exercise

**Scenario:** A bank engages a behavioral analytics platform provider to detect anomalous transactions. The bank defines the anti-fraud purpose, transaction data categories provided, and alert thresholds to use. The vendor operates the platform and selects infrastructure and technical models. In the contract, the vendor proposes retaining input data for a longer period to "improve models" and also wants to share data with some identifying fields removed with an affiliated company.

Complete the following tasks:

1. Determine the roles of the bank and the vendor for the initial fraud detection activity.
2. Distinguish technical means the vendor may choose from decisions about processing purposes.
3. Analyze the proposal to retain data longer and use data to improve models.
4. Identify information needing clarification regarding data with identifying fields removed and sharing with the affiliated company.
5. Propose DPA clauses, controls, and evidence needed before approving changes.
6. Explain how to reassess roles if the vendor independently decides to use data for its own purposes.

A sound response should identify that the bank is typically controller for the anti-fraud purpose it determines; the vendor is typically processor when operating the platform under instructions. Retaining data longer or using it to improve models can alter purposes, retention, and roles, requiring clarification of data, re-identification risk, purpose, recipients, processing basis, and legal requirements. Removing some identifying fields should not be treated as sufficient proof that data is anonymized. Any change must be assessed, approved, recorded, and reflected in contracts before implementation.

## Conclusion

Data controller and data processor are distinguished primarily by who determines the purposes and essential means of processing versus who performs processing on behalf of another under instructions. An organization may hold different roles across different activities; thus, assessment must follow actual data flows and decisions rather than contractual labels alone. The controller must define purposes, select and monitor processors, and ensure its obligations are fulfilled. The processor must follow instructions, protect data, control subprocessors, support individual rights, and coordinate incident response. DPAs, role records, oversight evidence, and termination plans turn role allocation into verifiable governance.

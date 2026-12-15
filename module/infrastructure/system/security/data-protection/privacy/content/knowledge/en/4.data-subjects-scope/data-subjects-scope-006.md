# Data Processor

## 1. Role of the processor in a privacy program

In digital systems, personal data is often processed by multiple organizations. A learning platform may operate its own application while hiring vendors for cloud storage, transactional emails, support ticket management, backups, or learning analytics. An organization holds the **data processor** role when processing personal data **on behalf of and on the instructions of a data controller** in a specific activity, as commonly understood in frameworks such as the GDPR.

In the **Data Subjects and Scope** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, understanding processors answers essential privacy governance questions: **who decides purposes**, **who performs processing operations**, **who receives data**, **who has authority to issue instructions**, **who is responsible for protection**, and **how data will be returned or deleted** when services end.

This lesson connects the processor role to the entire personal data protection lifecycle: purpose specification, collection minimization, transparency, **Privacy by Design**, sharing management, retention, deletion, exercising data subject rights, and privacy impact assessment.

After this lesson, learners can:

- Distinguish processors from controllers, joint controllers, subprocessors, and other data recipients.
- Classify roles **by each purpose and processing activity**, rather than merely by company name or contract.
- Identify core requirements for data processing agreements, valid instructions, and subprocessors.
- Explain coordination mechanisms for rights requests, purpose changes, incidents, audits, retention, and deletion.
- Evaluate a vendor chain in an online learning platform scenario.
- Apply a checklist to verify that safeguards actually operate.

> **Legal scope:** The terms *controller* and *processor* are widely used, yet exact names, responsibilities, contractual mechanisms, and procedures vary across jurisdictions. GDPR is one example with clear rules for both roles. Vietnamese law also contains corresponding concepts for personal data subjects and processing roles. In implementation, identify the effective legislation, scope of application, and specific duties of each party; examples in this lesson serve learning purposes and are not legal conclusions for every scenario.

## 2. Who is a processor and what do they do?

### 2.1. Functional definition

Under the distinction in **GDPR Article 4(7)–(8)**:

- **Controller** is the party that, alone or jointly with others, **determines the purposes and essential means** of processing personal data.
- **Processor** is the party that **processes personal data on behalf of the controller**.

Controllers typically decide *why* processing is needed, whom data relates to, collection scope, retention period, and usage purposes. Processors typically execute services within an instruction framework: hosting, transmitting data, operating software, handling technical requests, backing up, analyzing per assigned tasks, or deleting upon contract end.

A processor need not be a tech company. A data-entry service firm, call-center operator, payroll provider, printing house handling identifying data, or record-processing contractor can all be processors **for a specific activity**, if they meet the functional criteria.

**Example:** Training company A decides to collect emails and learning progress to manage learner accounts. A hires company B to host the database and perform backups under contract. If B only operates infrastructure and processes data according to A's purposes, scope, and instructions, A typically acts as controller while B acts as processor for that learning data.

### 2.2. “Processing” is broader than reading content

Data can be processed through operations: collecting, recording, storing, organizing, transmitting, querying, matching, transforming, disclosing, backing up, restoring, restricting access, and deleting. An encrypted storage provider can still participate in processing personal data, even when its staff cannot see plaintext content.

Do not conclude “a vendor is not a processor because they cannot read the data”. Examine **the actual service, role regarding the data, and processing capabilities**. Encryption reduces unauthorized access risk, but does not automatically exclude legal roles.

### 2.3. Essential processing means and routine technical means

Role classification does not require the controller to pick every server, patch, or compression algorithm. A processor may choose **non-essential technical and organizational means** to deliver the service: server partitioning, load balancing, software versions, operational tooling, and security patching schedules within agreed limits.

The dividing line lies in the question: **which party decides the purposes and essential elements of the processing activity?**

If a vendor independently decides to use learner data for advertising, sell datasets, train models for its own purposes, or build profiles for other customers, its role for that new activity must be **re-evaluated**. One cannot assume everything they do always falls under customer instructions.

## 3. Distinguishing parties in the data ecosystem

| Role | Identifying question | Illustrative activity | Notes |
|---|---|---|---|
| **Data subject** | Which individual does the data relate to? | Learner whose email and progress are recorded | Holds rights under applicable law |
| **Controller** | Who decides purposes and essential means? | Platform deciding to record learning progress so learners can resume lessons | Must establish basis, purpose, transparency, and accountability |
| **Processor** | Who processes **on behalf of** the controller under instructions? | Vendor operating the learner database | Bound by instructions and applicable obligations; still carries separate protection duties |
| **Subprocessor** | Does the processor hire another party to further process on its behalf? | App vendor hiring a storage service for customer data | Usually requires authorization mechanism, flow-down obligations, and oversight |
| **Joint controllers** | Do multiple parties **jointly determine** essential purposes/means? | Two organizations co-deciding purpose and mechanics of a joint study program | Must evaluate joint decision-making; not merely two parties touching data |
| **Independent controller** | Does the recipient independently decide a valid separate purpose? | Partner using data for its own service that it controls | Must determine sharing basis, each party's duties, and corresponding notices |
| **Person authorized to process under an organization's authority** | Acting within the scope of authority of a controller/processor? | Internal support staff viewing tickets per assigned permissions | Does not automatically become a separate legal processor entity |

**Not every data recipient is a processor.** Two controllers can share data for independent purposes; one vendor can hold multiple roles across different activities; an employee acting within an organization is not necessarily a separate processor.

Some legal regimes also recognize a role of **party simultaneously controlling and processing data**, which should not be mechanically equated with GDPR's *joint controller*. Check the specific definitions and duties of each legal regime.

## 4. Classifying by activity, not by company label

### 4.1. One organization can hold multiple roles

Suppose SaaS vendor B serves learning platform A:

| B's activity | Who decides purpose? | Role to evaluate |
|---|---|---|
| Storing learning progress under contract with A | A | B may be processor |
| Backing up learning data on schedule within A's requested service scope | A, with B's appropriate technical choices | B may be processor |
| Managing employees and payroll for B itself | B | B is controller for its own employee data |
| Managing customer contact info to bill B's service fees | B, depending on purpose and obligations | B may be independent controller for this data |
| Using A's learner behavior to build B's own ad product | B independently sets new purpose | Must evaluate B's controller role and lawfulness of activity; not deemed within A's instructions |
| Hiring C to host A's learner data to deliver the service | A sets main purpose; B hires C to execute | C may be B's subprocessor |

A blanket statement “B is a processor” is insufficient: **datasets, purposes, and processing activities** must be specified. This prevents missing activities where B independently determines purposes.

### 4.2. Who decides what?

Use four screening questions:

1. **Purpose:** Who has authority to determine *why* data is processed, or change the purpose?
2. **Data and subjects:** Who decides data types, affected groups, scope, and essential duration?
3. **Instructions:** Is the service provider obligated to follow verifiable customer instructions, or does it decide data usage itself?
4. **Reuse rights:** Can the service provider combine, sell, analyze, or train models on the data for its own purposes?

Results must rest on **actual activities** and technical/contractual documentation. Labeling something “DPA”, “vendor”, or “partner” does not determine the role if actual decision authority differs from the label.

### 4.3. Two common mistakes

- **Assuming every outsourced entity is a processor:** A receiving entity may be an independent controller if it sets purposes itself; a service contract alone does not prove the role.
- **Assuming every tool provider is a controller:** A vendor permitted to pick technical implementation within service scope can still be a processor, provided it does not determine essential purposes and means of processing.

## 5. Controller – processor – subprocessor relationship diagram

~~~mermaid
flowchart TB
    DS[Learner: data subject]
    C[Learning platform A: controller]
    P[SaaS vendor B: processor]
    S1[Storage vendor C: subprocessor]
    S2[Email vendor D: subprocessor]
    DS -->|Provides data / exercises rights| C
    C -->|Purpose, scope, instructions, and agreement| P
    P -->|Authorized service| S1
    P -->|Authorized service| S2
    S1 -.->|Incidents, deletion support, processing info| P
    S2 -.->|Incidents, deletion support, processing info| P
    P -.->|Reports, rights assistance, evidence| C
~~~

This is **one role example**, not a default configuration. If A contracts directly with D instead of via B, D may be A's direct processor rather than B's subprocessor. If C or D uses data to decide purposes independently, classify that activity separately.

In the main flow, individuals usually interact with the controller regarding notices and rights under applicable law; the processor must support handling within its obligations and instructions. A processor may also incur direct duties to individuals or authorities where law provides.

## 6. When must a data processing agreement be established?

In frameworks like the GDPR, the controller–processor relationship must be governed by a **binding contract or legal act** containing specific content. This agreement is commonly called a **Data Processing Agreement (DPA)** or **Data Processing Addendum**.

A DPA can be a standalone document or an addendum to a service contract. Crucially, terms must clearly specify **permitted activities** and party obligations; a generic sentence like “protect customer information” is not enough.

### 6.1. Core components

Following the common structure in GDPR Article 28(3), clarify:

| Component | Question to answer | Illustration |
|---|---|---|
| Subject-matter and duration | Which data does the service process, for how long? | Store progress for contract term and specified return window |
| Nature and purpose | What is the specific activity and what does it serve? | Operate account DB per instructions |
| Data types | Which fields are processed? | Learner ID, email, completion status |
| Subject categories | Whom does data relate to? | Learners, authorized administrators |
| Controller rights and duties | Who sets purposes, instructions, and handles rights? | A approves purposes, duration, and deletion requests |
| Documented instructions | What may the processor do, including international transfers? | Act only on valid documented instructions, unless statutory duty applies |
| Personnel confidentiality | Who gets access, and under what confidentiality binding? | Only authorized personnel under confidentiality obligations |
| Security measures | Which technical/organizational controls are required? | Permissions, encryption, logs, backups, testing |
| Subprocessors | Is prior authorization and change notification required? | Subprocessor list and objection mechanism where appropriate |
| Rights and incident assistance | Who supplies data, responses, and evidence? | B locates relevant data and notifies A of incidents |
| Impact assessments | Does B supply info for A to assess risks? | Provide flows, measures, recipients, and retention periods |
| End of contract | Return or delete data; how are copies handled? | Export in agreed format then delete on schedule, accounting for retention obligations |
| Audits and monitoring | How does B demonstrate compliance? | Audit reports, records, and appropriate inspection mechanisms |

If the service shifts from **storage** to **behavioral analytics or AI model integration**, the DPA and data map may need updating. Old contracts do not automatically cover new purposes.

### 6.2. Clauses requiring concrete specification

A statement like “the processor will process lawfully” barely helps engineering implement controls. Specify concretely:

- **Instruction channels:** tickets, written documents, admin UI, APIs, or approval workflows; who has authority to issue instructions?
- **Usage limits:** is using data for ads, resale, or training proprietary models prohibited?
- **Processing locations:** where is the service/storage located and which regions have remote access?
- **Internal response SLAs:** within what window must the processor relay incidents, rights requests, or subprocessor changes so the controller can meet its obligations?
- **Evidence:** security reports, logs, audit results, deletion confirmations, and corresponding inspection rights.

Do not turn an illustrative internal SLA into a statutory deadline. Mandatory deadlines depend on applicable regulations; contractual SLAs must enable the controller to meet those deadlines.

## 7. Controller instructions: the most critical operational principle

### 7.1. What are documented instructions?

A processor should have **clear, traceable instruction sources**: contracts, approved configuration documents, formal service requests, or operational commands from authorized personnel. Instructions need not always be individual emails; what matters is that **purpose, scope, and authority source** are verifiable.

Example instruction:

> “Store learner IDs, lesson IDs, and completion statuses in the system serving account A; do not use this data for ads or training proprietary models; transfer only to approved subprocessors; process deletion requests per workflow and valid exceptions.”

A vague request like “analyze customer data to find insights” must be clarified: dataset, output, purpose, recipients, reuse rights, and retention period.

### 7.2. When an instruction appears unlawful

Under GDPR Article 28(3)(h), the processor must immediately inform the controller if, in its opinion, an instruction infringes GDPR or relevant EU or member-state data protection provisions. Processing must obey applicable law and specific duties; one should not blindly execute an instruction clearly signaling privacy harm simply because a customer asked.

Internal workflows need a way to **raise concerns, pause operations when appropriate, escalate to legal/privacy, and document decisions**. Never turn operators into people unilaterally changing data purposes.

### 7.3. Processor unilaterally using data for its own purposes

If a processor **independently determines essential purposes and means** beyond its assigned role, it may be deemed a controller for that processing under applicable law; under GDPR, Article 28(10) addresses this consequence when a processor infringes by determining purposes and means.

That **does not automatically make the new activity lawful**. Legal basis, transparency, individual rights, and resulting liabilities still require evaluation.

## 8. Subprocessors: sub-processors and the vendor chain

A subprocessor is a party hired by a processor to carry out part of the processing **on behalf of the controller**. For example, B provides an LMS to A but hires C to manage the data store or send emails on B's service's behalf.

### 8.1. Authorization before engaging subprocessors

Under GDPR Article 28(2), a processor must not engage another processor without **prior written authorization** of the controller, either **specific** or **general**. With general authorization, the processor must inform the controller of intended additions/replacements so the controller has an opportunity to object.

A subprocessor list should state:

| Field | Purpose |
|---|---|
| Legal entity name | Identify who actually processes |
| Service provided | Know what they do on the processor's behalf |
| Data types and subject groups | Identify risk level |
| Processing and access regions | Assess data flows and international transfers |
| Key safeguards | Verify controls |
| Start/stop dates and list version | Trace changes |
| Notice / objection mechanism | Ensure controller can decide |

Lists should **not** merely say “global vendors” or “trusted partners”, as that fails to show where data is processed.

### 8.2. Obligations must flow down the chain

Under GDPR Article 28(4), the processor must impose substantively equivalent data protection obligations on the subprocessor as bind the processor toward the controller, via a contract or appropriate legal act. The initial processor remains fully liable to the controller for the subprocessor's failure to fulfill obligations under that mechanism.

Operationally, B cannot merely say “C had an incident so it is not our responsibility”. B must be able to obtain info from C, assist A in investigations, execute deletion requests, and prove data-entrustment conditions were met.

### 8.3. Changing subprocessors

Suppose B switches from storage service C to D. This can be a significant change affecting processing location, safeguards, receiving country, or rights execution capability. Workflows need **notification, review, decision logging, updating data maps, and plans to migrate/delete data at C**.

Do not treat swapping servers or adding an SDK as purely internal when it genuinely exposes personal data to a new party.

## 9. Protecting data via Privacy by Design and Privacy by Default

Even though purpose decisions sit with the controller, processors can and must design services helping controllers **enforce privacy in practice**. This matters especially when infrastructure is complex and data lives in multiple copies.

### 9.1. Data minimization and purpose limitation

Questions for vendors:

- Does the API **require** sending phone numbers, birth dates, or locations when the feature does not need them?
- Can an internal ID replace email as the processing key?
- Can logs and diagnostics be configured to strip sensitive data?
- When turning off a feature, does the system stop collecting data tied to that feature?
- Does the vendor create extra user profiles or inferred data for its own purposes?

**Example:** A tool sending lesson-completion notifications needs only destination address and notification content. Including full learner profiles, learning history, and health info in the payload for “convenient debugging” signals excessive collection and sharing.

### 9.2. Default access restriction

A processor service should support:

1. Only authorized accounts and roles see personal data.
2. Access permissions are task-scoped and revocable.
3. Privileged admin access is controlled, logged, and reviewed.
4. Separation of data across customers (*tenant isolation*) if multi-tenant.
5. Replicas, reports, search, logs, and export tools carry matching controls.
6. Test accounts, demo data, and dev environments do not use real personal data by default.

### 9.3. Minimum technical controls by risk

| Risk | Measures commonly considered | Verification evidence |
|---|---|---|
| B's staff viewing data without duty | IAM, RBAC/ABAC, time-bound access, monitoring | Permission lists, review results, and logs |
| Data exposure in transit or at rest | Encryption, key protection, channel configuration | Architecture, configs, and related tests |
| Cross-customer data mixing | Tenant isolation, query controls, and testing | Cross-tenant access tests |
| Exposure via logs | Filtering/masking sensitive fields, limiting logs and retention | Sample audit logs, configs, and workflows |
| Data loss or erroneous recovery | Backups, restore testing, copy controls | Restore test results, retention mechanisms |
| Exposure via subprocessor | Due diligence, contracts, monitoring, and flow limits | Subprocessor list, compliance reports |
| Data persisting after deletion request | Deletion workflows, retention schedules, and confirmations | Deletion records, secondary-system checks |
| Data used to train AI out of scope | Service/term restrictions and configuration | DPA, settings, logs, or valid evidence |

**Security and privacy are related yet not identical.** A strongly secured system can still process too much data, misuse purposes, or retain longer than necessary.

## 10. Processor and data subject rights

Rights may include information, access, rectification, erasure, restriction of processing, objection, or others depending on law. In controller–processor relationships, the controller typically manages bases and decides responses to requests, while the processor **must have necessary support processes** per applicable obligations and instructions.

### 10.1. Example: learner requests data deletion

~~~mermaid
flowchart TD
    A[Learner submits request] --> B[Controller receives and verifies appropriately]
    B --> C[Controller determines scope, basis, and exceptions]
    C --> D[Processing instruction sent to processor]
    D --> E[Processor locates records, copies, and relevant subprocessors]
    E --> F[Execute deletion, restriction, or valid exception retention]
    F --> G[Processor confirms outcome and uncompleted cases]
    G --> H[Controller responds to learner and logs record]
~~~

Pay special attention:

- A processor must not unilaterally disclose data to someone emailing and claiming to be the account owner without appropriate verification and authority.
- If a learner sends a request directly to the processor, the processor must **forward or handle per defined workflow**, not assume decision authority on the controller's behalf.
- A request can touch **primary stores, caches, search indexes, logs, analytics data, exports, backups, and subprocessors**.
- Exceptions involving retention obligations or non-absolute rights must be decided under law with clear role allocation.
- When a processor reports “deleted”, understand precisely **where it was deleted, which data, when, and what remains under valid policy**.

### 10.2. Preparing systems to answer requests

A well-run processor should be able to:

- Find all records linked to an identifier provided by the controller.
- Retrieve, rectify, restrict, or delete within permitted instruction scope.
- Support appropriate export formats when needed.
- Locate and coordinate handling with relevant subprocessors.
- Report verifiable status and exceptions.
- Restrict access to info inside rights-request records.

If B takes weeks just to figure out where data sits, promises of rights execution in the DPA do not reflect actual design.

## 11. Processor in data retention and deletion management

The controller typically sets **purposes and retention policies** under applicable law; the processor implements mechanisms meeting instructions and any valid independent retention obligations if applicable.

### 11.1. Account for the full lifecycle

| Stage | Controller role | Processor role |
|---|---|---|
| Collection | Choose purposes, data types, and notices/processing bases | Receive/collect only within service scope and instructions |
| Use | Decide permitted activities and applicable conditions | Perform assigned operations, never expand purposes unilaterally |
| Sharing | Approve recipients and appropriate sharing conditions | Control subprocessors, flows, and authorization evidence |
| Retention | Set periods/criteria by purpose and law | Provide TTLs, deletion schedules, copy info, and ensure execution |
| Exercising rights | Assess requests and instruct appropriate actions | Look up, export, restrict, delete, confirm results |
| Incidents | Assess impact and fulfill controller duties | Detect, contain, report, assist investigation |
| End of service | Choose return/deletion under valid conditions | Execute, coordinate subprocessors, provide evidence |

The table shows typical roles. Law may impose **direct obligations** on processors; do not read the table as exempting processors from responsibility.

### 11.2. End of contract

Under GDPR Article 28(3)(g), the processor must, at the choice of the controller, **delete or return all personal data after the end of services**, and delete existing copies unless law requires continued storage. The DPA must state how this is implemented and how exceptions are handled.

Practical questions:

1. In what format, over what channel, and with what integrity checks is data returned?
2. How long does the controller need to migrate services or restore data?
3. During migration, does the processor continue processing data and for what purposes?
4. How are production stores, replicas, logs, caches, exports, and subprocessor data deleted?
5. What lifecycle do backups follow, and what prevents deleted data from being reintroduced?
6. Which info must be kept by law, who determines it, for how long, and how is purpose bounded?
7. What constitutes evidence of completed return/deletion?

Do not promise “instant deletion of all copies” if backup architecture does not permit it. Agreements must be **transparent and verifiable**, stating copy-management controls during valid existence.

## 12. Incident handling and notification obligations

Suppose an admin account of processor B suffers unauthorized access and learner data controlled by A faces exposure risk. Clear role allocation before an incident cuts time spent determining responsibility and containing impact.

Under **GDPR Article 33(2)**, the processor must notify the controller **without undue delay** after becoming aware of a personal data breach. Subsequent notification duties of the controller to authorities or individuals depend on corresponding legal conditions. Service agreements usually need notification windows and channels early enough for the controller to meet its duties; **never assume one fixed deadline applies to every country**.

### 12.1. Illustrative handling flow

~~~mermaid
flowchart LR
    A[Processor detects incident signals] --> B[Contain, preserve evidence, triage]
    B --> C[Notify controller via agreed channel]
    C --> D[Coordinate identifying data, individuals, and involved parties]
    D --> E[Controller assesses notification duties and individual protections]
    E --> F[Remediate, verify, and post-incident report]
~~~

Incident notices from a processor should provide what is **known**, while continuing updates as new info emerges:

- Service and detection timestamp; incident scope under investigation.
- Potentially affected data categories, subject groups, and systems.
- Likelihood data was read/exfiltrated; countries or vendors involved if known.
- Containment measures taken; uncontrolled risks remaining.
- Point of contact, update cadence, and coordination needs.
- Appropriate evidence for the controller to evaluate notifications and assist individuals.

Do not wait until “investigation is 100% finished” to notify if doing so delays applicable duties. On the other hand, **do not speculate or state unverified claims as certain**.

### 12.2. Post-incident responsibilities

The processor must inspect root causes and remediations: misconfigured permissions, public settings, leaked access secrets, data logged unintentionally, subprocessor compromise, or tenant isolation bugs. The controller evaluates consequences for individuals and decides steps within its responsibility.

Coordination must rely on **technical evidence**, rather than merely saying “fixed”. Examples: before/after configs, relevant access logs, data scope, key revocation details, recovery test results, and residual risk evaluation.

## 13. Cross-border data transfers and processing locations

When using a processor in another country, data may be stored in one country yet **accessed, operated, backed up, or supported from another country**. A vendor “having a domestic datacenter” does not prove all processing happens domestically.

To control this, map:

- Storage locations for primary data, backups, logs, and analytics stores.
- Locations from which support teams and admins can access data.
- Countries of subprocessors and related data transfer flows.
- Automatic region failover during outage recovery or restores.
- Conditions on transfers, safeguard mechanisms, filings, or extra procedures under applicable law.

Under GDPR, rules on **transfers outside the EEA** may apply depending on transfer structure and actual circumstances, alongside controller–processor rules. Other legal systems carry their own conditions and procedures.

**Example:** B advertises “storing data in Region X”, yet its error-monitoring system sends payloads containing emails and learner IDs to a platform in Region Y. That monitoring flow also needs examination in inventories, contracts, access controls, retention, and transfer assessments.

## 14. Processor's role in PIA/DPIA

**Privacy Impact Assessment (PIA)** and, where required by relevant law, **Data Protection Impact Assessment (DPIA)** examine a processing activity's impact on individuals, necessity and proportionality, along with risks and mitigations.

The controller typically decides purposes and leads the assessment. The processor must **assist using information it holds** about its service and processing activities. Under GDPR Article 28(3)(f), the processor is obligated to assist the controller in fulfilling certain duties, including impact assessments, within prescribed scope taking into account the nature of processing and available information.

### 14.1. Information a processor should provide

| Content | Why is it needed for impact assessment? |
|---|---|
| Data flow diagrams, systems, copies, and APIs | Identify every touchpoint data traverses |
| Data types and involved person groups | Spot sensitive data, children, or broad scale |
| Personnel, roles, and access locations | Assess unauthorized access risks |
| Subprocessor list, storage/access regions | Assess supply-chain and transfer risks |
| Actual retention periods and deletion mechanisms | Check ability to comply with retention policies |
| Security audit results and incident procedures | Demonstrate control level |
| Automated analytics or AI | Detect out-of-purpose inference and secondary processing |
| Product technical limitations | Distinguish promises from realistic capability |

Early-warning questions: does the processor want to **train AI on customer data**, is the processor unable to delete copies at subprocessors, or does a new architecture track individuals more heavily? These can be changes requiring re-assessment before approval.

## 15. Auditing and demonstrating compliance

A trustworthy processor must prove **what was processed, under which instructions, by whom, in which systems, and how controls operate**. Policy documents are necessary, yet do not replace practical verification.

### 15.1. Commonly needed evidence package

| Topic | Illustrative evidence |
|---|---|
| Role and scope | Service contract, DPA, processing activity diagram |
| Instructions | Approved configurations, service requests, change logs |
| Subprocessors | Current list, authorizations, notice mechanisms, and contracts |
| Information security | Permission model, review results, logs, and tests |
| Exercising rights | Intake/coordination workflows, retrieval and deletion reports |
| Retention / deletion | Retention schedules, TTL settings, deletion status, copy handling |
| Incidents | Runbooks, drill evidence, notification logs, and post-mortem reports |
| Data transfers | Processing regions, access flows, and documentation of applied safeguards |
| End of contract | Data return records, deletion confirmations, and valid retention exceptions |

Independent audit reports or infosec certifications can support evaluation, yet **do not automatically prove every privacy clause is met**. Check **report scope, period covered, systems included in assessment, and exclusions**.

### 15.2. Audit and oversight rights

Under GDPR Article 28(3)(h), the processor must make available all information necessary to demonstrate compliance with Article 28 obligations and allow for and contribute to audits, including inspections, within contractual scope. Practical execution should be agreed proportionately to risk, security, and legitimate interests of the parties.

For controllers using many processors, risk-based oversight can be applied:

- Low-sensitivity data, small scope: review service scope, DPA, configurations, and standard documentation.
- Sensitive data or large scale: deeper inspection of access controls, subprocessors, safeguards, and test evidence.
- Purpose changes, severe incidents, or vendor switches: re-evaluation focused on changes and new risks.

## 16. End-to-end scenario: learning platform and three vendors

### 16.1. Context

Online learning platform **Học Mở** manages user accounts and learning progress. Học Mở hires:

- **CloudStore** to host databases and backups.
- **MailFlow** to send lesson-completion notifications.
- **InsightKit** to analyze usage events, with a toggleable setting to use customer data to improve general predictive models.

Organization names in the example are fictional.

### 16.2. Classifying each flow

| Flow | Purpose | Roles to assess | Privacy decisions |
|---|---|---|---|
| Học Mở → CloudStore | Store accounts and progress | Học Mở may be controller, CloudStore processor | Limit storage region, permissions, backups, and deletion |
| Học Mở → MailFlow | Send notifications per instructions | MailFlow may be Học Mở's processor | Send only necessary email and content; restrict logs |
| Học Mở → InsightKit | Defined event statistics | InsightKit may be processor if acting strictly per instructions | Inspect payloads, legal basis, retention, recipients |
| InsightKit uses data itself to train general models | InsightKit's own product development | Must assess controller role for independent activity | Not permitted by default; check basis, notice, contract, and individual rights |
| CloudStore → secondary storage infra | Provide hosting for Học Mở | May be CloudStore's subprocessor | Verify authorization and flow-down duties |

**Key takeaway:** A contract stating “InsightKit is a processor” **does not resolve** the self-training model purpose. Examine actual activities and data terms: is reuse allowed, who decides, which data is used, and how are learners informed/protected?

### 16.3. Design checks

An implementation team can set requirements:

1. **CloudStore:** deletion API by learner ID; documentation on backup retention; admin access logs and tenant-isolation testing.
2. **MailFlow:** payloads omit detailed exam scores when sending confirmation emails; no independent marketing list maintained without appropriate basis and requirements.
3. **InsightKit:** approved event allowlist; filter emails and sensitive data if unneeded; settings blocking proprietary-purpose data use when unpermitted; purpose-based retention policy.
4. **Học Mở:** update transparency notices, data inventory, recipient map, DPA, retention periods, and rights-fulfillment workflows.
5. **All parties:** incident mechanisms, subprocessor management, operational reports, deletion support, and service-termination plans.

### 16.4. Checking an account deletion scenario

Learner X requests account deletion. Học Mở deletes the account from the app, yet InsightKit still holds the user ID and learning events in analytics; MailFlow still holds notification content logs.

Conclusion: **deleting in the product alone is insufficient**. The controller must determine scope and valid exceptions, then instruct processors. Processors must locate, process, and report back on data in their services as well as relevant subprocessors. The final result should reflect **what was deleted, what remains validly retained, why, and when it will be handled next**.

## 17. Coordination matrix for implementation

A RACI matrix helps avoid mixing up **decision-makers** and **executors**. The table below is a governance example only: final legal accountability must be checked against law and actual roles.

| Task | Controller | Processor | Subprocessor |
|---|---|---|---|
| Choose processing purposes | Decides and is accountable | Executes within assigned scope | Does not independently decide main purposes |
| Determine legal basis of activity | Evaluates and stores evidence | Provides info, appropriate assistance | Provides info via processor |
| Create data subject notices | Decides appropriate content | Supplies processing flow and recipient details | Supplies needed info |
| Design access controls, encryption, backups | Sets requirements and oversees | Designs/implements within service | Implements in assigned part |
| Select subprocessors | Sets authorization/control mechanisms | Proposes, seeks approval, contracts, and oversees | Complies with corresponding obligations |
| Handle access/deletion requests | Assesses, instructs, and responds | Locates, acts, and confirms within scope | Assists via processor |
| Detect and investigate incidents | Coordinates, evaluates overall duties | Contains, reports early, investigates service portion | Reports and assists processor |
| Impact assessments | Leads when required/needed | Supplies technical data and safeguards | Supplies relevant info |
| End of service | Selects appropriate return/deletion option | Executes, logs evidence | Completes flowed-down duties |

Internal RACI can further separate product, legal, privacy, security, procurement, and operations. Any multi-team task needs **one approval owner and one place to record decisions**.

## 18. Common misconceptions about processors

| Misconception | Appropriate understanding |
|---|---|
| “Any outsourced organization under contract is a processor.” | Roles depend on decision authority over purposes/means for each activity. |
| “A processor can do anything with data as long as SLAs are met.” | Processors are bounded by instructions and applicable duties; SLAs do not authorize new purposes. |
| “The controller bears all liability; processors have no direct duties.” | Processors may carry separate legal duties for security, assistance, subprocessors, incidents, and more. |
| “The processor encrypts data so it does not process personal data.” | Storing, transmitting, and managing encrypted data can still constitute personal data processing. |
| “Processors can hire subprocessors without telling the controller.” | Under GDPR, prior authorization and appropriate change notification mechanisms apply. |
| “Vendors automatically get to use data to train AI.” | Using data for independent purposes must be evaluated separately for role and lawfulness. |
| “Having a DPA makes every activity lawful.” | A DPA does not replace processing basis, notices, necessity, real controls, and other duties. |
| “Transferring data abroad is always unlawful.” | Must check scope, conditions, and transfer mechanisms under applicable law. |
| “Deleting from the dashboard means deleted from the processor.” | Data may persist in caches, logs, backups, analytics systems, or subprocessors. |
| “Only external companies can be processors.” | Roles depend on structure and rules; internal staff are typically persons under authority, whereas service vendors are processors when criteria match. |

## 19. Checklist for evaluating a processor before use

Use this checklist when signing new contracts, onboarding vendors, changing processing scope, or running periodic audits. Any unverified item is an issue requiring clarification with the responsible party.

### A. Role classification and scope

- [ ] Clearly identified controller, processor, and activities carrying other roles.
- [ ] Documented **purposes, nature of processing, subject groups, data categories, and duration**.
- [ ] Created diagrams of data flows, APIs, logs, copies, and processing locations.
- [ ] Determined whether the processor uses data for proprietary purposes or AI training.
- [ ] Cross-checked applicable statutory obligations against actual activities.

### B. Instructions and contracts

- [ ] Established appropriate DPA/contract clearly describing scope when needed.
- [ ] Defined instruction channels, authorized requesters, and workflows for anomalous instructions.
- [ ] Included security terms, safeguards, and audit evidence.
- [ ] Defined mechanisms to assist with rights, impact assessments, and incident handling.
- [ ] Defined how data is returned/deleted and copies handled at termination.

### C. Subprocessors and data transfers

- [ ] Subprocessor list and suitable authorization/change-notification mechanisms exist.
- [ ] Data protection obligations flow down the vendor chain.
- [ ] Evaluated storage locations, access locations, backups, and international data transfers.
- [ ] Ways exist to obtain evidence when subprocessors suffer incidents or must delete data.

### D. Operational controls

- [ ] Collect/receive only minimal data for approved purposes.
- [ ] Access controls, tenant isolation where needed, admin access controls, and logs exist.
- [ ] Sensitive data is not written into logs, test environments, or out-of-scope reports.
- [ ] Capability exists to locate and handle data for rights requests.
- [ ] Retention schedules, deletion/backup workflows, and execution evidence exist.
- [ ] Rapid incident notification mechanisms and coordinated drills exist.
- [ ] Triggers exist to re-evaluate when adding purposes, features, AI, subprocessors, or processing regions.

## 20. Self-check questions

**Q1.** A decides to collect learner emails to send course confirmations; B only sends emails per lists supplied by A. What are the typical roles of both parties?

**Guidance:** A is typically controller because it decides purpose; B is typically processor for sending emails per instructions. Check whether B independently uses emails for other purposes.

**Q2.** A SaaS vendor says “we are a processor in every situation” yet independently uses customer data to develop ad profiles. Is that answer sufficient?

**Guidance:** No. The advertising activity must be analyzed separately for purpose-decision authority and lawful basis; a contract labeling them processor does not determine the role by itself.

**Q3.** B hires C to perform part of storage. Can B skip A's approval if C already holds an infosec certification?

**Guidance:** Do not infer so. Under GDPR Article 28, appropriate prior authorization and flow-down duties to subprocessors are required; certification is an evaluation input, not a substitute for authorization obligations.

**Q4.** When a learner requests account deletion, must B send all data directly to the requester?

**Guidance:** Not by default. The processor must verify authority scope and act per workflows, instructions, and applicable duties, without disclosing data to unauthenticated persons.

**Q5.** B's ops team deleted data in the primary DB, yet identifying info remains in logs and reporting stores. Can B report “fully deleted”?

**Guidance:** No. Deletion scope, retention periods, valid exceptions, and handling across relevant systems must be determined before issuing a grounded confirmation.

**Q6.** A processor provides technical infrastructure and independently chooses encryption algorithms and patching schedules within contractual limits. Does that automatically make them a controller?

**Guidance:** No. Examine who decides purposes and essential means; choosing non-essential technical means can fall within the processor role.

**Q7.** A vendor places its DB domestically yet provides remote support from another country. Do geographic factors still need extra assessment?

**Guidance:** Yes. Inspect countries where data is actually accessed, transferred, backed up, and processed; check applicable regulations, not solely datacenter street addresses.

## 21. Comprehensive scenario exercise

**Prompt:** A training company uses a SaaS vendor to manage learner profiles, store progress, send emails, and build analytics dashboards. The SaaS vendor hires a storage service and an AI tool to summarize learner support tickets. Learners may enter health info when seeking support. The current contract merely states “vendor keeps customer information confidential”.

Prepare a short assessment containing:

1. **Activity-level role map:** who is controller, processor, subprocessor; which activity requires assessing an independent controller role?
2. **Data map:** data fields, potentially sensitive data types, API flows, logs, backups, AI, and access regions.
3. **DPA additions needed:** purposes, instructions, data categories, controller rights, security, subprocessor authorization, rights support, incidents, impact assessment, audits, and service termination.
4. **Three measures to reduce collection or sharing:** e.g., avoiding sending medical records to AI if only de-identified support ticket summaries are needed.
5. **Rights fulfillment flow:** when a learner requests access or deletion, who verifies, decides, executes, and confirms?
6. **Incident scenario:** when the AI tool leaks summaries containing health info, reporting lines and needed technical evidence.
7. **Re-evaluation triggers:** vendor changes subprocessor, enables model-training features using customer data, or shifts storage regions.

**Passing criteria:** Do not rely on the “processor” label to overlook proprietary-purpose data use; demonstrate links between purpose, instructions, contracts, and real systems; specify lifecycle safeguards and auditable evidence.

## 22. Key takeaways

A processor is **a party processing personal data on behalf of a controller in a defined activity**. Roles are determined by **decision authority over purposes and essential means, instruction relationships, and actual processing practices**. One organization can be a processor for customer data and a controller for other data or its own purposes.

To govern processors effectively, establish **clear processing agreements, documented instructions, subprocessor controls, Privacy by Design, rights-fulfillment capabilities, incident workflows, retention limits, and verifiable data deletion**. Correct roles on paper are only the starting point; the ultimate goal is ensuring personal data is processed strictly for valid purposes and privacy is protected across the entire supply chain.

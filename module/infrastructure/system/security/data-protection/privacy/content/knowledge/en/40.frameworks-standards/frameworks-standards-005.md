# ISO 29100 and Privacy Terminology

## 1. Learning Objectives and Context

After this lesson, learners can:

- Explain the role of ISO/IEC 29100 in providing a privacy framework, common terminology, party roles, and principles for protecting personally identifiable information.
- Distinguish PII, PII principal, PII controller, PII processor, PII recipient, third party, and privacy stakeholder.
- Translate privacy principles into actionable requirements across architecture, products, processes, and contracts.
- Distinguish reference frameworks, management system standards, technical standards, and legal regulations.
- Apply consistent terminology to data inventories, data flows, DPIAs/PIAs, APIs, vendor management, retention, deletion, and data subject rights.
- Recognize cases where an organization holds different roles across different processing activities.

In the SECURITY_DATA_PROTECTION_PRIVACY module, privacy must be protected throughout the entire personal data lifecycle: purpose specification, collection minimization, transparency, managing data subject rights, sharing governance, retention, deletion, and impact assessment. The Frameworks and Standards chapter helps product, engineering, security, data, and legal teams share a common way of describing processing activities.

**ISO/IEC 29100** is a privacy framework in the field of information technology. This framework provides terminology, descriptions of actors/roles, considerations regarding personally identifiable information, and a set of privacy principles to support designing, implementing, and evaluating processing activities.

> **Key point:** consistent terminology helps organizations accurately describe data, roles, and responsibilities. Using the right terms is only the first step; organizations must still determine applicable legal obligations and implement real controls.

## 2. What Is ISO/IEC 29100?

The English title of the standard is Information technology — Security techniques — Privacy framework. It is an information technology privacy reference framework intended to help organizations define and communicate PII protection requirements in systems and processing workflows.

The framework can be viewed across five content areas:

1. **Common terminology:** defines privacy concepts so stakeholders share a uniform understanding.
2. **Roles and actors:** identifies the individual whose data is processed, the organization deciding purposes/means, parties processing on behalf, recipients, and third parties.
3. **PII considerations:** examines whether data can identify or be linked to an individual in a specific context.
4. **Privacy principles:** provides guidance to consider during processing activities.
5. **Control foundation:** supports building policies, architectures, processes, risk assessments, and safeguards.

The framework can benefit product developers, service providers, internal data processing units, or third parties. Practical application depends on the system, PII types, organizational role, and relevant regulations.

### 2.1. A Reference Framework Is Not the Entire Privacy Program

ISO/IEC 29100 helps answer which concepts and principles must be understood and considered. For complete governance, an organization typically also needs:

- Privacy policies and procedures.
- Data inventory, purposes, data flows, and recipient lists.
- Assignment of responsibilities, decision-making authority, and oversight mechanisms.
- Impact assessment, subject rights handling, and incident response workflows.
- Technical controls such as IAM, encryption, logging, minimization, retention, and deletion.
- Auditing, measurement, nonconformity handling, and continuous improvement.

Merely citing ISO/IEC 29100 in architecture documentation does not prove a system complies with all privacy principles.

## 3. Why Is a Unified Privacy Language Needed?

A real-world system can include a mobile app, website, API gateway, microservices, cloud, analytics, AI, and partners. Each team may call the same operation by a different name: product says “enable feature”, engineering says “emit event”, data says “ingest warehouse”, vendor says “process telemetry”, while users understand it as “my information is sent to another party”.

Without a shared vocabulary, organizations easily miss accountability or confuse technical permissions with processing purposes.

A statement like “data is shared internally” is not clear enough. You must specify: who is the individual with PII; which party decides the purpose; whether the receiving service processes on behalf or decides its own purpose; what data is disclosed; who the onward recipient is; who is accountable for deletion requests and incidents.

A data-flow diagram containing only service names without roles, purposes, and transmitted data may depict architecture accurately yet still lack the privacy picture.

## 4. PII – Personally Identifiable Information

**PII (Personally Identifiable Information)** is information that can be used to identify an individual or can be linked to that individual in a given context. Classification must consider direct identification, indirect identification, linkable data sources, and processing context.

| Group | Examples | Considerations |
| --- | --- | --- |
| Direct identifiers | Full name, government ID number, account-linked email | Can identify directly. |
| Contact details | Phone number, home address | Can be tied to an individual or household. |
| Online identifiers | Cookie ID, advertising ID, IP in certain contexts | Can be linked to a person when combined with other sources. |
| Account identifiers | User ID, customer reference, account number | Without a name, can still link to a person's profile. |
| Location | GPS, venue visit history | Can infer home, workplace, or private activities. |
| Transactions | Purchase history, invoices, payment timestamps | Can reveal habits and interests. |
| Biometrics | Face template, fingerprint, voiceprint used for recognition | Can link permanently to an individual's body. |
| Health | Diagnoses, measurement results, treatment records | Can reveal health status. |
| Inferred attributes | Interests, health risks, behavioral segments | Can constitute personal information when linkable to a person. |

**Not all data is always PII in every context.** A sufficiently large statistic that cannot be linked to an individual by reasonable means may cease to be PII in a specific assessment. Conversely, pseudonymous codes can still be linked via mapping tables or underlying data.

### 4.1. PII and Personal Data in Law

The term PII in a standard and the term personal data in a legal statute may not have completely identical scope, definitions, and legal consequences. Do not replace legal analysis with a one-to-one mapping.

When operating across multiple countries, determine which regulations apply; definitions of personal data and special/sensitive data; scope of subjects and organizations; specific rights, processing conditions, timelines, and transfer obligations. ISO/IEC 29100 does not independently determine all legal obligations across every legal system.

## 5. PII Principal – Individual Whose Information Is Processed

**PII principal** is the individual to whom the PII relates. This person may be a service user, customer, patient, employee, student, or someone whose information appears in a record.

Examples:
- A patient is the PII principal for clinical examination record data.
- An emergency contact whose phone number is in the file is also a PII principal for their own contact info.
- An email recipient whose address is on a mailing list is the PII principal for that address.
- A child in a learning record is the PII principal; parents/guardians may hold representative roles depending on context and law.

### 5.1. Distinguishing the Principal from the System Operator

The person creating a record, paying, or owning an account is not necessarily the individual to whom all PII in the record relates.

A parent creating a family account may enter information about themselves, children, another caregiver, and an emergency contact. Access control should not assume the account creator holds full rights over all PII. Verify representation basis, permission scope, and relationship changes over time.

## 6. PII Controller – Party Deciding Purposes and Means

**PII controller** is the privacy stakeholder that determines the purposes and means of processing PII as described by the framework's definitions. This role usually attaches to the organization or unit deciding why and how processing happens, though actual activity substance must be examined rather than contract labels alone.

Examples:
- A hospital deciding to collect and use records to deliver care may act as controller for that activity.
- A retail platform deciding what data to collect to manage orders may be the controller of the ordering flow.
- An organization hiring an analytics provider while independently determining measurement goals may still be the controller for that activity.

A controller must be able to answer: which purposes are approved; which PII is needed and why; which processing conditions apply; who accesses it; with whom data is shared; how long it is retained; how deletion is handled; how subject rights are fulfilled; who assesses risk and oversees vendors.

Hiring a processor or using cloud services does not automatically eliminate controller responsibilities under applicable regulations.

## 7. PII Processor – Party Processing on Behalf

**PII processor** is the privacy stakeholder that processes PII on behalf of and in accordance with the instructions of a controller, within the scope of applicable roles and agreements.

Examples:
- A cloud provider storing a database per customer configuration and instructions.
- An SMS provider processing phone numbers to deliver notifications.
- A support ticket platform accessing needed content to resolve requests under instructions.
- An analytics platform processing events per customer configuration if its actual role is indeed processor.

Items needing management include:
- Scope, PII types, and permitted purposes.
- Processing instructions and agreements.
- Personnel, service account, and subprocessor access permissions.
- Storage locations, data transfers, and protection in transit/at rest.
- Retention, return, or deletion of data upon service end.
- Support for subject rights, audits, and incident notification.
- Service changes, onward processors, and contract termination workflows.

### 7.1. Do Not Infer Roles Solely from Contract Titles

A vendor can be a processor in one flow yet hold a different role in another activity if it independently determines its own purposes/means. Analyze each activity, actual decision-making authority, and applicable regulations.

A contract titled “data processor agreement” is important governance evidence, yet it is insufficient to turn every independent activity of a vendor into processing on behalf.

## 8. PII Recipient and Third Party

**PII recipient** is a privacy stakeholder to whom PII is disclosed. A recipient may be a controller, processor, or another party depending on context and applicable definitions.

**Third party** is a privacy stakeholder other than the PII principal, PII controller, and PII processor for the activity under consideration. Do not assume simplistically that every vendor is a third party in the exact same way.

Examples:
- A company sending a customer list to an email provider discloses PII to a recipient.
- An analytics tool may be a processor or hold another role depending on autonomy and actual activity.
- An organization receiving data to make decisions for its own purposes may no longer be a mere processor acting on instructions.

### 8.1. Recipient Map

| Question | Details to Identify |
| --- | --- |
| Who receives PII? | Internal services, affiliates, cloud, analytics, partners. |
| What data types are received? | Email, reference IDs, location, health, events. |
| For what purpose is it received? | Transaction support, reminders, care, measurement. |
| Who decides how it is used? | Sender, recipient, or both per activity? |
| Is it shared onward? | Subprocessors, secondary APIs, backups, other providers. |
| Can it be handled/deleted? | APIs, contracts, workflows, and verification proof. |

Data-flow diagrams should record sender, recipient, role, purpose, data, conditions, retention, and deletion path—not just arrows between two systems.

## 9. Privacy Stakeholders and Participating Parties

**Privacy stakeholder** is any party having an interest or role related to privacy in a processing activity. This may include the PII principal, controller, processor, recipient, third party, product/engineering/security/data/legal teams, vendors, competent authorities, and appropriate representatives.

Not every stakeholder holds the same access or decision rights. Clarify who is affected, who decides, who processes, who receives, who oversees, and who has obligations to act.

| Activity | PII Principal | Controller | Processor | Recipient |
| --- | --- | --- | --- | --- |
| Purpose definition | Informed and exercises rights per context | Decides and bears accountability | Acts per instructions within role scope | Uses per defined role/conditions |
| Collection | Provides or is informed depending on context | Defines needed data and mechanisms | Collects on behalf if tasked | May supply data per flow |
| Access | Requests rights per applicable law | Manages workflow and decisions | Supports retrieval per instructions | Responds within scope of responsibility |
| Deletion | Can submit valid requests | Coordinates and defines scope | Executes per instructions/conditions | Handles received data when obligated |
| Incidents | May be notified/supported | Coordinates assessment and accountability | Reports/cooperates per agreement and law | Cooperates, limits impact per role |

The table is an operational example. Actual rights and obligations must be determined by law, contract, and specific activity.

## 10. Common Privacy Terms

### 10.1. Processing

Processing can include collecting, recording, organizing, storing, adapting, retrieving, consulting, using, disclosing, transmitting, combining, restricting, erasing, or destroying data. Specific legal scope may vary.

Reading a database is not the only processing activity. Generating embeddings, putting PII into prompts, emitting events, caching, backing up, searching, and deleting are all activities requiring review.

### 10.2. PII Disclosure

PII disclosure is making PII known or accessible to another entity/recipient depending on context. Sharing APIs, sending emails, creating public files, feeding data into analytics, or displaying records in a UI can all constitute disclosure.

### 10.3. Privacy Breach and PII Breach

A privacy incident may involve improper processing, lack of control, or privacy impact. A PII breach typically describes an event affecting the confidentiality, integrity, or availability of PII; definitions and reporting criteria must be checked against applicable regulations.

Do not conclude that only unauthorized access matters. Data loss, improper alteration, inability to access needed data, or out-of-purpose disclosure can carry different implications depending on context.

### 10.4. De-identification, Pseudonymization, and Anonymization

| Term | Practical Interpretation | What to Avoid |
| --- | --- | --- |
| De-identification | Transforming data to reduce identifiability in a context | Do not assume all transformed data is unlinkable. |
| Pseudonymization | Replacing direct identifiers with codes/aliases; additional info typically remains for linking | Do not call data anonymous when a mapping table or linking means exists. |
| Anonymization | Process aimed at ensuring data no longer relates to an identifiable individual under applicable criteria | Do not treat deleting names or hashing IDs as sufficient. |

Identifiability depends on underlying data, technology, other sources, time, and recipient capabilities. Assess realistically, especially with rare attributes or small groups.

### 10.5. Privacy Policy, Privacy Notice, and Consent

- **Privacy policy:** policy describing commitments and how the organization governs privacy.
- **Privacy notice:** information directed at individuals about processing activities, rights, and required transparency disclosures.
- **Consent:** agreement in cases where this is an appropriate basis or condition for processing under applicable regulations.

The three terms are related but not interchangeable. A user reading a notice does not automatically prove consent; a checkbox also does not automatically prove valid consent for every purpose.

## 11. Privacy Principles in ISO/IEC 29100

ISO/IEC 29100 compiles privacy principles as a foundation for defining PII protection requirements. When applying them, read the version of the standard used by the organization and map it to laws, contracts, and real-world context.

Commonly presented principles include:

1. **Consent and choice**
2. **Purpose legitimacy and specification**
3. **Collection limitation**
4. **Data minimization**
5. **Use, retention and disclosure limitation**
6. **Accuracy and quality**
7. **Openness, transparency and notice**
8. **Individual participation and access**
9. **Accountability**
10. **Information security**
11. **Privacy compliance**

Do not treat the principles as independent checkboxes. A single new identifier field can simultaneously affect purpose, collection limitation, minimization, disclosure, retention, transparency, and security.

## 12. Consent and Choice

This principle emphasizes considering individuals' ability to know and choose in processing activities per applicable context and conditions.

Implementation:
- Identify which activities require choice/consent mechanisms.
- Present distinct purposes separately.
- Do not bundle unrelated purposes into one vague checkbox.
- Record notice version, state, timestamp, and choice scope when needed.
- Allow changing or withdrawing where applicable and propagate state to services/destinations.
- Do not fire SDKs or pipelines before checking required conditions.

Evidence can include decline/allow/withdrawal tests, network captures, audit metadata, notice version history, and inspections of queues, retries, caches, and vendors.

Do not equate consent with every lawful basis. Some activities may rely on other bases under applicable regulations; determine and document clearly.

## 13. Purpose Legitimacy and Specification

Every processing activity needs a clear, identifiable purpose appropriate to context. Vague purposes like “improve service” are usually insufficient to determine data, access permissions, retention, or recipients.

A purpose statement should state:
- Specific business outcome.
- Relevant individual groups and data types.
- Why the data is needed.
- Systems/recipients using it.
- Permitted actions and boundaries.
- End point or re-evaluation conditions.
- Regulatory basis and processing conditions.

Example: using an appointment ID and verified contact channel to send appointment reminders; do not put diagnoses or consultation notes into the notification provider.

If data collected for customer support is later used for ad scoring, review purpose compatibility, processing conditions, transparency, choices, recipients, retention, and risks. A new column name, API version, or service does not automatically legitimize a new purpose.

## 14. Collection Limitation and Data Minimization

These two related principles ask different questions:

- **Collection limitation:** are collection scope and methods limited to what is needed?
- **Data minimization:** is every piece of data collected or processed necessary, relevant, and adequate without being excessive?

For example, a feature counting lesson completions might only need:
~~~json
{
  "event_name": "lesson_completed",
  "properties": {
    "lesson_category": "privacy_basics",
    "completion_bucket": "complete"
  }
}
~~~

If individual-level analysis is unnecessary, the system should not automatically send name, email, full URL, answer text, and persistent device ID merely because an SDK collects them by default.

Verify via approved field catalogs, schema allowlists, actual network payloads, out-of-catalog field counts, and periodic reviews of fields with no remaining consumers. Reducing column counts is not a sufficient metric alone: a single persistent identifier or free-text note can reveal more than dozens of low-sensitivity status fields.

## 15. Use, Retention and Disclosure Limitation

This principle requires controlling what data is used for, how long it is kept, and to whom it is disclosed.

| Dimension | Question | Safeguards |
| --- | --- | --- |
| Use | Who uses PII for what purpose? | Purpose registry, authorization, policies, and audits. |
| Retention | When is data no longer needed? | Retention schedule, TTL, deletion workflows, and managed exceptions. |
| Disclosure | To whom is data sent, under what conditions? | Destination inventory, field allowlists, contracts, and recipient checks. |

A notification service only needs appointment ID, time, contact channel, and minimized reminder content. It does not need the entire health record. Services belonging to the same organization do not automatically make a sharing flow appropriate.

A “delete after 90 days” policy does not prove the system deletes properly. Check databases, read models, caches/search, queues/DLQs, event archives, exports, logs, analytics, vendors, backups, and restore workflows. Retention must be set by purpose and applicable obligations, with no single number applying to every data type.

## 16. Accuracy and Quality

Inaccurate, outdated, or incomplete data can cause privacy and business harm:
- Wrong representative lets an unauthorized person view a child's record.
- Incorrect email sends information to the wrong person.
- Legacy preference states get misassigned during migration.
- A model infers a wrong sensitive attribute and saves it to the profile.
- Historical records fail to distinguish source and update timestamp.

Measures include source verification, storing provenance and timestamps where needed, correction workflows, distinguishing declared/verified/inferred values, and testing migrations and syncs. Do not treat predicted scores as verified facts without basis.

Metrics can track profile rate with verified owner/source, mapping errors, identity conflicts, inferred data lacking source labels, and access errors caused by data defects. Dashboards should use statistics and restricted reference IDs without exposing profiles.

## 17. Openness, Transparency and Notice

An organization must provide information so individuals understand relevant processing activities. Transparency is not merely having a privacy policy page.

Information to consider:
- Who processes data and appropriate contact channels?
- Which purposes and data types are used?
- Does data come from the individual, devices, other organizations, or inference?
- Who receives or has access?
- Retention duration or criteria for determining retention?
- Rights and how to exercise them?
- Are automated/AI activities involved?
- Are there changes in purpose, recipients, or processing requiring notice?

Notices must fit the context. A health app can explain whether measurement data resides on the device or server and which specialists receive it. Notices for children need plain language and consideration of representative roles.

Test whether users find information at decision time, understand purposes and recipients, whether notices match real payloads, and whether SDK/vendor changes trigger review.

## 18. Individual Participation and Access

Individuals need mechanisms to participate and exercise corresponding rights within applicable context and law. Scope of rights, conditions, and exceptions vary across regulations.

Systems need to:
- Verify the requester and appropriate representation authority.
- Locate data by identifier across relevant systems.
- Provide information/data in proper scope without disclosing other people.
- Have workflows for correction, deletion, restriction, objection, or other rights where applicable.
- Log requests, deadlines, status, exceptions, and evidence.
- Synchronize handling with processors/recipients and copies when needed.
- Provide accessible support channels.

~~~mermaid
flowchart TD
    A["Receive request"] --> B["Verify identity and representation authority"]
    B --> C{"Verification sufficient?"}
    C -->|"Not yet"| D["Provide safe guidance / request appropriate info"]
    C -->|"Yes"| E["Search via data inventory and lineage"]
    E --> F["Review rights, scope, and exceptions"]
    F --> G["Assemble response, minimize others' data"]
    G --> H["Approve and deliver via secure channel"]
    H --> I["Record evidence and close request"]
~~~

A “download my data” button is only UI. Actual capability depends on locating all data, identifying copies, handling other people's data, and delivering securely.

## 19. Accountability

Accountability requires an organization to demonstrate how it manages and protects PII. Claiming to have a policy is insufficient; decisions, accountable owners, records, and evidence are required.

Example evidence:
- Data inventory and appropriate record of processing.
- Purposes, field justifications, and change approvals.
- Data-flow diagrams and destination inventories.
- DPIAs/PIAs, action trackers, and residual risk decisions.
- Access permissions, reviews, audits, and exception handling.
- Contracts, processor instructions, vendor assessments.
- Retention jobs, deletion evidence, and restore drills.
- Test results, incidents, remediation, and improvements.

When adding a birth date field to an API, the product owner states the purpose; data owner classifies it; privacy/legal review conditions and transparency; architecture defines the flow; engineering checks permissions and projections; QA runs negative tests; data governance updates retention/lineage; an authorized owner approves release.

## 20. Information Security

Information security protects confidentiality, integrity, and availability of information. For PII, controls help prevent unauthorized access, modification, loss, or disclosure.

Common control groups include:
- Authentication, authorization, and least privilege.
- Tenant, network, and environment segmentation.
- Encryption in transit/at rest and key governance.
- Secret, token, and service identity management.
- Controlled logging/auditing and retention.
- Anomaly detection and incident response.
- Backup, recovery, and restore capability testing.
- Secure SDLC, testing, and vulnerability management.

Security is essential but does not cover all of privacy. A system with encryption and MFA can still over-collect data, misuse purposes, or fail to deliver actual rights to individuals.

## 21. Privacy Compliance

This principle aims to ensure processing activities are reviewed against applicable privacy requirements. Organizations must determine:
- Which regulations, contracts, policies, and sector rules apply.
- Who is responsible for tracking changes.
- Whether purposes and processing conditions are appropriate.
- How notices, rights, retention, data transfers, and incidents are implemented.
- How audits, evidence, and nonconformities are handled.

ISO/IEC 29100 helps structure thinking and controls, yet does not replace data protection laws. Conversely, quoting laws in a policy does not prove the system implements them properly. Link requirements, principles, specific controls, owners, evidence, and test methods.

## 22. Mapping Principles to the Data Lifecycle

| Stage | Relevant Principles | Example Activities |
| --- | --- | --- |
| Design | Purpose, accountability, privacy compliance | Define purposes, owners, and reviews. |
| Collection | Collection limitation, minimization, choice | Minimize fields, appropriate choices, schema allowlists. |
| Use | Purpose, security, accuracy | Task-based authorization, validation. |
| Transparency | Openness, transparency, notice | Just-in-time notices matching data flows. |
| Sharing | Use/retention/disclosure limitation, accountability | Recipient inventory, field mapping, contracts. |
| Storage | Retention limitation, information security | Retention, access control, encryption, backups. |
| Deletion | Retention limitation, individual access, accountability | Cross-system deletion, verifying copies. |
| Testing | Accountability, accuracy, privacy compliance | Regression tests, DPIA/PIA reviews, evidence. |
| Incidents | Information security, accountability, transparency | Containment, impact reduction, notification evaluation. |

Principles overlap and reinforce one another. The table guides analysis; not every activity requires the same set of controls.

## 23. Practical Example: Health Appointment Scheduling App

Assume an app allows booking consultations, receiving reminders, and sharing info with a chosen specialist.

### 23.1. Assumed Parties and Roles

| Party | Assumed Role |
| --- | --- |
| Booking user | PII principal for their own data. |
| App operator | May be controller for purposes and means it decides. |
| Cloud provider | May be processor for storage services under instructions. |
| SMS provider | May be processor when solely transmitting notifications per instructions. |
| Specialist/care facility | Role depends on purposes and decisions of the specific activity. |
| Analytics provider | Role must be evaluated based on processing on behalf vs. deciding own purposes. |

This is a learning example. Real roles must be determined from actual activities and agreements; do not blindly copy labels from examples.

### 23.2. Simplified Data Flow

~~~mermaid
flowchart LR
    A["PII principal"] --> B["Booking App"]
    B --> C["API / controller service"]
    C --> D[("Database")]
    C --> E["Notification processor"]
    E --> F["SMS provider"]
    C --> G["Authorized specialist"]
    C --> H["Purpose-scoped analytics"]
    D --> I["Backup / retention"]
    J["Access / deletion rights"] --> C
~~~

### 23.3. Applying Principles

- **Purpose:** use appointment ID and contact channel to send reminders; do not send diagnoses via SMS unnecessarily.
- **Collection limitation:** do not request health info if only creating an appointment slot.
- **Minimization:** notification service receives appointment ID, time, and channel; does not receive full records.
- **Transparency:** clearly disclose recipients and types of shared info.
- **Choice:** adjust reminder channels per applicable conditions.
- **Security:** view permissions scoped by actor, specialist, task, and resource.
- **Quality:** verify contact info and appointment status.
- **Retention:** appointment data, logs, and copies have distinct policies.
- **Subject rights:** appropriate access/correction/deletion workflows.
- **Accountability:** store owners, mappings, tests, and decisions.

### 23.4. Test Cases

1. User A cannot read User B's appointments.
2. SMS provider does not receive diagnoses or clinical notes.
3. When reminder channel preference changes, background jobs apply the proper state.
4. Exports return only fields the requester is authorized to access.
5. Deletion requests process in-scope tables, caches, and destinations.
6. Audit logs do not record raw profiles or tokens.
7. Providers hold no permissions outside their role.
8. When services change schemas, regression tests still block extra fields.

## 24. Applying Terminology to Data Inventory and Architecture

A good inventory records roles and data paths.

| Inventory Field | Content |
| --- | --- |
| Data asset/flow ID | Dataset, event, or flow identifier. |
| PII category | Data category and sensitivity. |
| PII principal category | Users, employees, children, contacts. |
| Controller | Party determining purposes/means per activity. |
| Processor | Party processing on behalf per instructions, if any. |
| Recipient/third party | Recipient/other party per definitions and context. |
| Purpose | Specific purpose and policy version. |
| Source/destination | Source, service, API, store, processing region. |
| Processing conditions | Applicable conditions and assessment owner. |
| Access policy | Actor, action, resource, tenant, scope. |
| Retention/deletion | Duration, deletion trigger, and target systems. |
| Transparency/rights | Corresponding notice and rights workflow. |
| Controls/evidence | Tests, audits, contracts, DPIA/PIA, monitoring. |

Example YAML record:
~~~yaml
data_flow_id: appointment-reminder-01
data_categories:
  - contact_identifier
  - appointment_reference
pii_principal_categories:
  - registered_customer
controller:
  organization: appointment-platform
  purpose: send_appointment_reminders
processors:
  - provider: sms-gateway
    activity: transmit_minimized_notification
recipients:
  - customer_selected_contact_channel
allowed_fields:
  - appointment_ref
  - scheduled_time
  - contact_channel
excluded_fields:
  - diagnosis
  - clinical_notes
retention_policy: reminder-retention
controls:
  - server_side_authorization
  - field_allowlist
  - deletion_workflow
  - audit_metadata
~~~

This is an illustrative structure, not a mandatory standard schema. Do not hard-code role names into systems without a review process when relationships or flows change.

## 25. ISO/IEC 29100 in Relation to Other Standards

ISO security and privacy documents address different layers of problems. The table below is a conceptual map, not an up-to-date catalog or certification claim.

| Standard/Framework | Overview Role | How Used with Privacy Framework |
| --- | --- | --- |
| ISO/IEC 29100 | Privacy framework, terminology, roles, and principles | Provides vocabulary and topics to define requirements. |
| ISO/IEC 27001 | Requirements for information security management system (ISMS) | Governs information security risks related to protecting PII. |
| ISO/IEC 27002 | Guidance on information security controls | Reference for technical/organizational safeguards. |
| ISO/IEC 27701 | Privacy information management system (PIMS) | Supports privacy governance per standard scope. |
| ISO/IEC 27018 | Guidance on protecting PII in public clouds within relevant scope | Reference for cloud controls. |
| ISO/IEC 29134 | Guidelines for privacy impact assessment | Supports DPIA/PIA methodology. |

Names, scope, versions, and relationships among standards can change through revision cycles. When building formal policies or contracts, consult official catalogs and the specific edition adopted by the organization.

### 25.1. Frameworks and Management Systems Differ

- **Framework:** organizes concepts, roles, principles, or problem domains to guide design and assessment.
- **Management system standard:** specifies requirements for a management system such as policies, roles, planning, operation, evaluation, and improvement.
- **Technical standard/guideline:** provides technical requirements or guidance for a specific domain.

Do not assume all ISO standards are of the same type or share a single certification. Identify goals, standard content, assessment schemes, and scope.

## 26. Organizational Adoption Roadmap

1. **Define scope:** products, organization, jurisdictions, data, individual groups, and systems.
2. **Align terminology:** create a shared glossary for PII principal, controller, processor, recipient, purpose, and processing.
3. **Build data inventory:** inventory data, sources, destinations, flows, roles, and retention.
4. **Compare against principles:** identify gaps in purpose, collection, minimization, transparency, rights, retention, and security.
5. **Map requirements:** connect principles to laws, contracts, policies, and sector rules.
6. **Select controls:** design technical and procedural controls based on risk.
7. **Assign owners:** clearly assign who decides, executes, verifies, and accepts risk.
8. **Test:** APIs, SDKs, events, access rights, retention, deletion, notices, and vendors.
9. **Monitor:** metrics, audits, incidents, recipient changes, and subject requests.
10. **Improve:** revise controls when products, data, regulations, or technologies change.

### 26.1. Gap Analysis Template

| Principle | Assessment Question | Illustrative Gap | Action | Evidence |
| --- | --- | --- | --- | --- |
| Purpose specification | Does every flow have a clear purpose? | Some events only say analytics | Write purpose statements and field mappings | Registry and data-flow reviews |
| Minimization | Do APIs return extra fields? | Entities serialize entirely | Create DTO allowlists | Contract negative tests |
| Transparency | Do notices match SDKs? | SDK collects extra referrer | Fix collector and review notice | Network captures and notice versions |
| Retention | Do datasets have deletion jobs? | Cache lacks TTL | Set TTL and deletion tests | Job reports and cache tests |
| Accountability | Who approves vendors? | Owner unclear | Vendor approval process | RACI and review evidence |

Gap analysis must distinguish not applicable, unassessed, defined, implemented, and verified. Do not mark complete just because a project or ticket exists.

## 27. Measuring and Improving by Principle

| Principle | Example Metric | Interpretation Caveat |
| --- | --- | --- |
| Consent and choice | Choice and withdrawal test pass rate | Do not optimize for opt-in rate. |
| Purpose | Percentage of flows with verified purpose/owner | Does not prove purpose validity alone. |
| Collection limitation | Number of out-of-catalog fields in payloads | Depends on monitoring coverage. |
| Data minimization | Percentage of endpoints/events passing field allowlist | Do not only count fields. |
| Use/retention/disclosure | Percentage of destinations/datasets with verified retention | Having a policy does not mean deleted. |
| Accuracy/quality | Verified mapping/identifier error rate | Do not expose profiles in reports. |
| Transparency | Notice comprehension test results | Evaluate across groups and contexts. |
| Individual access | Percentage of valid requests handled within applicable limits | Report backlogs and unverified states too. |
| Accountability | Percentage of high-risk actions closed with evidence | Closing tickets does not equal effectiveness. |
| Information security | Access test coverage for sensitive data | Security metrics do not represent all of privacy. |
| Privacy compliance | Percentage of activities screened for obligations | Needs clear owners and scope. |

Metrics must use minimal data and appropriate access controls. Measuring privacy effectiveness should not create a new detailed surveillance datastore.

## 28. Common Errors When Using Terminology and Frameworks

| Error | Why It Is Wrong | Fix |
| --- | --- | --- |
| Treating PII as only names/emails | Misses IDs, location, cookies, and inferred data | Assess identifiability/linkability in context. |
| Calling every vendor a processor | Overlooks parties deciding their own purposes | Analyze actual activities and roles. |
| Calling pseudonymous data anonymous | Mapping tables/auxiliary data may exist | Review linkability and re-identification risk. |
| Equating controller with database owner | Deciding purposes/means does not always match infra control | Evaluate each processing activity. |
| Treating recipient as always third party | Confuses roles in the framework and context | Use exact definitions and relationships. |
| Writing only a privacy policy | Does not ensure systems enforce correctly | Map principles to controls, tests, and evidence. |
| Treating ISO 29100 as law | Standards do not replace legal obligations | Conduct separate legal mapping. |
| Treating ISO 29100 as PIMS certification | Confuses a framework with a management system | Identify goals and corresponding standards. |
| Tying every activity to consent | May misapply lawful bases/conditions | Analyze by law and context. |
| Treating security as sufficient for privacy | Over-collection, wrong purpose, retention, and rights still fail | Assess the entire lifecycle. |
| Failing to update roles when systems change | Data flows and relationships may shift | Review glossary, inventory, and contracts. |

## 29. Implementation Checklist

- [ ] Agreed on a glossary for PII, PII principal, controller, processor, recipient, third party, and processing.
- [ ] Identified PII by direct/indirect identifiability and linkability context.
- [ ] Every data flow has a clear purpose, source, destination, data type, and owner.
- [ ] Controller/processor/recipient roles are determined by activity, not contract titles alone.
- [ ] Privacy principles are mapped to specific processes and controls.
- [ ] Evaluated collection limitation and minimization for fields, events, and endpoints.
- [ ] Notices suit user groups and match real data flows.
- [ ] Applicable choice/consent conditions are enforced at client, API, queue, and destination.
- [ ] Controls cover purpose, access rights, and disclosure at each service/recipient.
- [ ] Retention covers databases, caches, events, logs, backups, and vendors.
- [ ] Workflows exist to execute PII principal rights with processing evidence.
- [ ] Checks exist for accuracy, provenance, and inferred data.
- [ ] Security is applied without replacing minimization, purpose, and rights.
- [ ] Accountability includes owners, approvals, audits, tests, and residual risk.
- [ ] Framework is mapped separately to applicable regulations/standards.
- [ ] Metrics, review schedules, and re-assessment triggers exist when data, purposes, tech, or recipients change.

## 30. Self-Check Questions

**Question 1.** A system stores only `customer_8F2A` instead of full names. Why can this code still be PII?

*Hint:* linkability via mapping tables, accounts, logs, or other sources.

**Question 2.** A cloud provider processes data on instructions, yet simultaneously uses separate telemetry for product goals it determines itself. Can a single role be assigned to the provider across all activities?

*Hint:* analyze each activity and actual decision-making authority.

**Question 3.** Why does a thorough privacy notice not automatically prove a processing activity is appropriate?

*Hint:* transparency is one principle; purpose, processing conditions, minimization, rights, and enforcement must still be examined.

**Question 4.** How does pseudonymization differ from anonymization?

*Hint:* additional information, linkability, and identification context.

**Question 5.** An organization encrypts all databases yet collects continuous GPS even though only province/city is needed for reporting. Which principles are being ignored?

*Hint:* collection limitation, data minimization, and purpose specification.

**Question 6.** Why does ISO/IEC 29100 not replace determining legal obligations per country?

*Hint:* frameworks and laws differ in scope, definitions, rights, and legal consequences.

## 31. Practical Exercise: Building a Glossary and Data Flow Under ISO/IEC 29100

An online learning platform serves adults and may include underage students. The system collects accounts, emails, learning progress, submissions, profile photos, caregiver information, and analytics events. The service uses cloud storage, an email provider, an analytics SDK, and AI to recommend content.

Perform the following:

1. Create a glossary for PII, PII principal, controller, processor, recipient, third party, processing, and disclosure.
2. Identify direct PII, indirect PII, inferred data, and linkable data categories.
3. Draw the data flow from learners/apps to APIs, databases, cloud, email, analytics, and AI services.
4. Analyze each organization's role per flow; do not assign roles solely by vendor name.
5. Map the 11 privacy principles into specific design requirements.
6. Propose ways to minimize analytics events so answers, full URLs, or persistent IDs are not sent unnecessarily.
7. Build retention and deletion mappings for databases, storage, analytics, AI inputs/outputs, and backups.
8. Write at least eight test cases covering access permissions, choices, field allowlists, sharing, notices, and deletion.
9. Identify items requiring separate legal evaluation when processing children's data or transferring data to providers.
10. Build a gap analysis with owners, evidence, status, and review schedules.

**Completion criteria:** use terminology consistently, identify data and roles accurately, translate principles into verifiable controls, and explain the limits of ISO/IEC 29100 in relation to laws and other standards.

## 32. Conclusion

**ISO/IEC 29100 and privacy terminology** provide a shared language for organizations to identify PII, understand party roles, and situate processing activities within a structured set of privacy principles. Terms such as PII principal, controller, processor, recipient, and third party clarify whose data it is, who decides, who processes on behalf, and where data goes.

The value of the framework emerges when principles become decisions and evidence: clear purposes, minimal data, transparency, enforceable rights, controlled sharing, accurate retention and deletion, appropriate security, and accountability. Organizations must combine this framework with applicable laws and specialized standards, and re-review whenever products, data, technologies, or vendor relationships change.

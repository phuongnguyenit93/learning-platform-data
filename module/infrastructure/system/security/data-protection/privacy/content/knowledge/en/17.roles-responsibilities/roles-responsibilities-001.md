# Privacy owner and data owner

> **Chapter:** Roles and responsibilities  
> **Scope:** Establishing privacy and data governance accountability across the entire personal data lifecycle: purpose specification, collection minimization, transparency, basis for processing, consent and choice management, access control, sharing, retention, data deletion, fulfilling data subject rights, and privacy impact assessment.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what internal governance roles **Privacy Owner** and **Data Owner** are, what responsibilities they carry, and why they should not be collapsed into a vague single title.
2. Distinguish internal governance roles from **controller/processor**, the Data Protection Officer (**DPO**, where applicable), and the roles of Data Steward, Data Custodian, Product Owner, Security, Legal, and Vendor Owner.
3. Design a clear **RACI** from creating a processing purpose to data deletion, leaving no sensitive decision “unowned”.
4. Assign **decision rights, accountability, consultation duties, and escalation mechanisms**, especially when the Privacy Owner and Data Owner disagree.
5. Connect responsibilities to the **data catalog, processing register, purpose-to-field mapping, retention policy, sharing register, consent notice, DSAR, and PIA/DPIA**.
6. Create metadata, workflows, and technical controls so that a new activity is not deployed when an owner, purpose, or mandatory assessment is missing.
7. Evaluate governance quality using evidence of **decisions and actual system behavior**, not merely whether an `owner` column has a value.
8. Handle practical scenarios such as changing a vendor, changing a purpose, deletion requests, data exposure, staff turnover, or small-scale organizations.

## 1. Opening Question: “Who is responsible for this data?”

A team developing a ticketing application holds buyer emails, registration history, optional phone numbers, login logs, and analytics events. Product wants to add an advertising SDK, Engineering wants to send the entire JSON payload for fast delivery, Marketing wants to retain data indefinitely, while Security asks whether access controls are tight enough.

Each group has its own rationale and expertise. Yet who will answer:

- **Why** does the new activity need to use the data?
- **Which fields** are genuinely needed, and which types must be dropped?
- Have **legal conditions and transparency requirements** been assessed?
- **Who is authorized to approve** sharing with a new partner?
- **How long** is data retained, and who verifies timely deletion?
- If an individual requests access, rectification, deletion, or withdrawal of consent, **who coordinates**?
- If Privacy and Business disagree, **who holds decision authority and what are the limits**?

If the answer is “the whole company,” “the engineering team,” or “the DPO handles everything,” then in practice **accountability gaps** very easily emerge.

Two governance roles commonly used to close this gap are **Privacy Owner** and **Data Owner**. They collaborate, yet they are not identical.

### 1.1. Working Definitions

**Privacy Owner** is the person or group assigned organizational responsibility for coordinating, establishing, or operating privacy requirements, policies, and controls within an assigned scope. The role may manage the privacy program, support risk assessments, track transparency and data subject rights obligations, require control evidence, and report issues.

**Data Owner** is the person holding business accountability for a **defined dataset, data domain, or data activity**: what the data is created and used for, quality requirements, who has a legitimate need, retention duration, sensitivity level, and proper use within delegated authority.

**Important:** These are **operational definitions for learning governance design**, not two legal titles carrying identical meaning in every country or organization. Titles may differ: Privacy Lead, Head of Privacy, Data Domain Owner, Business Data Owner, Information Asset Owner, Processing Owner. Each title must be bound to **specific scope, decision rights, and responsibilities**, without assuming that a title by itself creates legal authority.

### 1.2. Short Example

For **event registration and ticket delivery** data:

- The Data Owner of the `event_registration` domain is business-accountable that email is needed for ticket delivery, does not arbitrarily demand GPS, defines valid usage channels, requires maintaining record quality, and has a disposition plan.
- The Privacy Owner checks that the activity has an assessed purpose/processing basis, accurate notice, bounded sharing with the ticket sender, separated newsletter choices, a handling path for data subject rights, and reporting of residual risks.
- Engineering designs minimal DTOs, per-registration authorization, sender configuration, and deletion jobs; they **do not unilaterally decide** a new marketing purpose simply because they can write an API.
- Legal/DPO or the corresponding focal point performs legal/advisory/oversight functions according to actual roles and applicable law.

No one among these groups may use their title to **bypass mandatory legal conditions**.

## 2. Role Map: Who Differs from Whom?

| Role | Typical Focus | Question the Role Must Answer |
| --- | --- | --- |
| **Privacy Owner** | Privacy program, requirements, risk/impact, transparency, rights, controls, monitoring, and escalation | Has the processing activity been assessed and equipped with appropriate measures? |
| **Data Owner** | Business purpose and value of a data domain/dataset, quality, scope of use, retention, and access needs | Which task does this data serve, who genuinely needs it, and when is it no longer needed? |
| **Processing Activity Owner** | A specific processing operation such as sending newsletters or evaluating applications | Why must the process run, and what are its scope, inputs, and outputs? |
| **Product Owner** | Product functionality, user journey, priorities, and business value | Can the feature achieve its goal with less data? |
| **Data Steward** | Metadata, data dictionary, data quality, lineage, and operational rules | What does this field mean, where does it come from, and who maintains it? |
| **Data Custodian/Engineering** | Systems storing and transmitting data, permissions, security, implementation, backups, deletion | How are policies enforced and verified? |
| **Security Owner/CISO** | Confidentiality, integrity, availability, threats/vulnerabilities, security incidents | Who could gain unauthorized access and what controls prevent it? |
| **Legal/Compliance** | Verifying regulations, contracts, obligations, and legal boundaries | Which conditions apply in this jurisdiction, sector, and timeframe? |
| **DPO, if applicable** | Advisory, monitoring, and contact-point functions under applicable law | What are the DPO-related obligations, and how are independence and conflicts of interest protected? |
| **Vendor/Third-party Owner** | Relationship, contract, onward processing, jurisdiction, and offboarding with recipients | What may the external party receive, how may it use it, and when must it delete it? |
| **DSAR/Privacy Operations** | Intake, triage, tracking, and coordination of rights requests | Has the request been handled within proper scope and deadlines? |

One person may hold multiple roles in a small organization, yet **roles must still be separated on decision records**. Otherwise, interests can conflict: the person wanting to collect more data is also the person self-certifying that no privacy risk exists without review.

### 2.1. A Data Owner does not “own” personal data in the sense of doing anything with it

The label *Owner* is a way of designating **internal governance accountability**, not absolute property rights over an individual’s information.

A Data Owner:

- May not arbitrarily sell or share data beyond its purpose.
- May not manufacture a processing basis by declaring “my team created this data.”
- May not use data quality responsibility to retain data indefinitely.
- May not reject all rights requests simply because “the data belongs to our department.”
- May not self-approve an activity for which law requires another condition or decision-making authority.

**Data subject rights and the organization’s legal responsibilities still exist**, regardless of which internal owner is attached to the data.

### 2.2. A Privacy Owner does not automatically hold veto power or signing authority for every department

Within an organization, a privacy owner may be delegated authority to hold back launching a flow that fails conditions, escalate, or decide certain controls. However, that authority must come from an **approved governance charter**, not arise automatically from the title “Privacy Owner.”

If the Privacy Owner is simultaneously a **DPO under laws requiring independence**, advisory/oversight functions must be safeguarded, ensuring they are not instructed contrary to regulations and avoiding conflicts of interest. Do not push a DPO into deciding the purposes and means of processing if doing so creates a conflict with the DPO function. Authorized management of the organization must still retain accountability.

## 3. Distinguishing Internal Roles from Legal Roles

This is the easiest point to confuse when learning accountability in personal data systems.

### 3.1. What are controller, processor, and joint controller?

In frameworks such as the GDPR:

- **Controller** is the entity that determines the purposes and means of processing as defined by applicable law.
- **Processor** processes data on behalf of the controller within the corresponding scope of roles and instructions.
- **Joint controllers** may exist when multiple parties jointly determine relevant elements under statutory conditions.
- **DPO** has a separately regulated role when an organization falls under mandatory designation or voluntarily designates one under the relevant legal structure.

Legal concepts in Vietnam or other regions may differ in definitions, obligations, scope, and effective dates. **Do not assume GDPR terminology applies directly** to every Vietnamese organization; applicable law and roles must be determined based on actual operations.

### 3.2. Table to Avoid Confusion

| Scenario | Appropriate Classification |
| --- | --- |
| A company assigns Ms. A as Data Owner of the customer domain | **Internal assignment**; does not turn Ms. A into a separate controller |
| A company hires a vendor to send emails within service scope | Must assess **the legal roles of the organizations** based on facts; do not infer solely from the word vendor |
| A company has a Privacy Owner | Does not automatically prove a **valid DPO** exists or that statutory requirements are met |
| A DPO monitors the privacy program | Does not mean the DPO personally bears all legal obligations of the controller |
| Two enterprises jointly design how data is used | Must analyze roles and agreements; two Data Owners do not automatically establish joint controllers |
| An operations staff member has permission to edit a table | **Technical permission** does not confer legal decision-making authority over purposes |

Key takeaway: **legal roles attach to processing activities and actual decision-making**, whereas Privacy/Data Owner is a mechanism helping the organization allocate duties, enforce controls, and demonstrate accountability.

## 4. Core Responsibilities of the Privacy Owner

Depending on organizational structure, the Privacy Owner is often the focal point connecting Product, Data, Engineering, Security, Legal, and rights-fulfillment teams.

### 4.1. Governing Purposes and Processing Conditions

The Privacy Owner coordinates:

- Maintaining the register of processing activities, purposes, and references to reviewed legal bases/conditions.
- Checking whether new activities are described specifically enough, within proper scope, and transparently.
- Embedding data minimization, purpose limitation, and privacy by default criteria into change reviews.
- Supporting identification of optional activities requiring choice or consent under applicable law.
- Monitoring material changes: adding recipients, extending retention, generating inferred data, or shifting processing jurisdictions.

The Privacy Owner **should not infer a legal basis** from a checkbox or a purpose code in code; legal conclusions require proper authority and conditions.

### 4.2. Governing Notices and Rights

- Designing transparency criteria: who processes, why, data categories, recipients, retention, rights, and contact details.
- Tracking privacy notice versions, layered notices, and just-in-time contextual notices.
- Defining choice/consent management workflows when required, including withdrawal and synchronization to recipients.
- Coordinating DSAR/DSR: access, rectification, erasure, restriction, objection, portability, and other rights where applicable.
- Verifying responses go to the right person, on time, without disclosing another person’s data.

Rights requests involving exceptions must be evaluated **per right and per dataset**; there is no single “deny all” switch.

### 4.3. Governing Privacy Risk and PIA/DPIA

The Privacy Owner can:

1. Set screening criteria and impact assessment triggers.
2. Guide teams to describe **consequences to individuals**, not just organizational regulatory fines.
3. Require actual data flows and recipients.
4. Track inherent/residual risk, owners, mitigations, and testing evidence.
5. Escalate uncontrolled risks or unmet obligations.
6. Propose halting, modifying, or restricting features within delegated authority.
7. Record conclusions, scope, and reassessment schedules.

Do not use a `LOW` score as a license to skip mandatory obligations or a DPIA when required by law.

### 4.4. Monitoring Effectiveness Rather Than Merely Publishing Policies

A polished privacy policy while an SDK continues transmitting improper data is an operational failure. The Privacy Owner must coordinate verification that:

- Unconsented states do not allow optional SDKs to send information when the activity requires consent.
- Sharing purposes match actual payloads.
- Partners receive deletion/rectification requests within proper scope.
- Retention jobs and backup restores do not resurrect data that was validly processed under a rights request.
- Notice translations, app versions, and new data do not contradict one another.

The Privacy Owner does not run every test personally; they must help the organization **know what evidence is needed, from whom, and who is accountable when discrepancies occur**.

## 5. Core Responsibilities of the Data Owner

A Data Owner is assigned to a **data domain or dataset**, not merely as the person naming database columns.

### 5.1. Business Need and Necessity

The Data Owner explains:

- **Which purpose** and which business outcome does this data serve?
- Can the goal be achieved with fewer fields, lower precision, or aggregated data?
- Which systems are creating, modifying, copying, or using the data?
- Does any recipient genuinely need a specific field?
- When the activity ends, which data must be deleted, restricted, or preserved under obligations?

For example, the event ticket domain may need `event_id`, `email`, and `registration_id`; however, the Data Owner must provide clear justification if seeking to collect `date_of_birth`, GPS, or contacts. Marketing saying “we might need it later” is insufficient to justify collecting data now.

### 5.2. Data Quality, Semantics, and Provenance

- Define fields and purposes—for instance, `contact_phone` is a contact number for delivery, not a general identifier for every campaign.
- Confirm which fields are personal data, inferred data, or data linkable to an individual.
- Record data sources and confidence levels.
- Determine who may edit data and how erroneous data and historical records are handled.
- Coordinate with Stewards/Custodians to track lineage, schemas, and data changes.

The Data Owner is not the only person touching the database, yet must be **business-accountable for how data is defined and used** within assigned scope.

### 5.3. Access Control and Purpose-Bound Sharing

The Data Owner proposes/approves within authority:

- Which role groups, services, or partners need access.
- Field scope, record volume, purpose, duration, and conditions.
- How data is segregated per consumer: API DTOs, projections, aggregated reports.
- Cross-organizational sharing rules aligned with relevant decisions and assessments.
- How access is revoked when users, partners, or staff no longer have that duty.

**Access should not be approved solely by department name**. “Support staff” is a weak condition if they are not assigned the case of the person being viewed; object-level authorization and minimal data fields are required.

### 5.4. Retention and Disposition

The Data Owner helps specify **when data loses value for its purpose**, while Records/Legal checks retention obligations under law, contract, or legal hold where applicable. Engineering operates deletion/archiving, and Privacy tracks adequacy and data subject rights.

Do not set `retain_forever=true` simply because the Data Owner does not know the duration. Conversely, do not delete accounting/transaction records without reviewing existing obligations.

### 5.5. Do Not Use Data Domain Names to Ignore Privacy Impact

A Data Owner for `student_progress` must not only be asked “how many records does the dashboard need,” but also work with the Privacy Owner to examine **whether publishing rankings exposes students to comparison, stigma, or tracking**. Academic results may be needed for learning features, yet are not automatically eligible for public sharing.

## 6. Boundary of Responsibilities: What Do the Privacy Owner and Data Owner Decide Together?

| Topic | Data Owner Focus | Privacy Owner Focus | Coordination Point |
| --- | --- | --- | --- |
| Processing purpose | Business need and genuinely needed data | Purpose limitation, transparency, and reviewed legal conditions | Do not expand purpose merely because data already exists |
| Collection | Fields, sources, and precision required for functionality | Minimization, privacy by default, and appropriate choice | Collect only once need/basis is established |
| Quality | Semantics, accuracy, editors, lineage | Risk when inaccurate data affects rights or decisions | Provide a correction/rectification path |
| Access control | Roles/groups needing data for tasks | Least-access principles and individual rights | Engineering implements and tests object-level auth |
| Sharing | Recipients, needed fields, business contract | Conditions, legal roles, transparency, risk, and rights | Vendor/Legal/Security participate |
| Retention | Reason to retain and when need ends | Retention/privacy obligations and erasure rights | Records/Legal verify exceptions |
| Consent/choice | Optional purposes and business journey | Validity conditions, evidence, and withdrawal mechanism | Do not treat a blanket `consent=true` as sufficient |
| Privacy notice | Description of actual processing, recipients, duration | Transparency requirements, versioning, accessibility | Text must match data flows |
| DSAR/DSR | Locating records, proving purpose, coordinating edit/deletion | Triaging rights, exceptions, deadlines, and responses | Legal verifies when restrictions apply |
| PIA/DPIA | Business, system, data, and alternative options description | Risks to individuals, safeguards, workflow | Legal entity holds final accountability under law |
| Incident | Identifying affected data and individuals | Assessing privacy impact and related obligations | Security operates technical response |

**Conclusion:** The Data Owner helps answer **“What activity does this data serve and how much is needed?”**; the Privacy Owner helps answer **“How is that activity bounded and how is privacy protected, and what evidence demonstrates accountability?”**.

Both questions are essential. A Data Owner focused only on KPIs may over-collect; a Privacy Owner who only writes policy without understanding actual schemas and processes may under-assess or misjudge.

## 7. RACI: Do Not Let “Everyone Is Responsible” Turn Into Nobody Doing It

**RACI** is a responsibility assignment table for a task:

- **R – Responsible:** the person doing the work.
- **A – Accountable:** the person accountable for the outcome/decision within internal governance.
- **C – Consulted:** the person consulted before or during decision-making.
- **I – Informed:** the person who needs to be updated.

A sound RACI typically designates **one clear A per internal activity**, without inferring that only a single individual bears the organization’s legal obligations. The DPO or advisory function may be **C** on many decisions to preserve statutory independence, rather than defaulting to A for deciding purposes and means of processing.

### 7.1. Illustrative RACI Matrix

This table is a **learning template** and must be adapted to each enterprise’s structure, laws, and delegation of authority.

| Task | Product/Processing Owner | Data Owner | Privacy Owner | Engineering/Custodian | Security | Legal/DPO by Role |
| --- | --- | --- | --- | --- | --- | --- |
| Propose new purpose/feature | **A/R** | C | C | C | C | C |
| Define required data and field mapping | C | **A** | C | **R** | C | C |
| Review privacy controls and data reduction options | C | C | **A/R** | R | C | C |
| Determine legal basis and conditions | A for business decision within delegated scope | C | R coordination | I | C | **C/specialist** per legal structure and authority |
| Implement API/DB/SDK/retention controls | C | C | C | **A/R** | C | I |
| Define data for a new partner | **A** | R | C | R | C | C |
| Check sharing/notice/risk conditions | C | C | **A/R** for control workflow | R flow verification | C | C |
| Fulfill DSAR – locate and process records | I | **A** for assigned dataset | R coordination | **R** | C | C when exceptions exist |
| Respond to rights request per procedure | I | C | **A/R** for response operations | R providing evidence | C | C |
| Test access controls and storage configs | I | C | C | **R** | **A** for security verification | I |
| Maintain domain catalog/lineage | I | **A** | C | R | C | I |
| Investigate security incident | I | C | C privacy impact | R | **A/R** | C as needed |
| Maintain privacy risk register | C | R for own data | **A/R** for register process | R evidence | C | C |
| Decide deployment of risky change | **A** within delegated approval authority | R/C | C or designated block/escalate right | R | C | C |

**Read the table carefully:** The “legal basis” row does not mean the Product Owner has authority to interpret the law independently; it represents **the manager business-accountable for the decision to put the product into operation**, while legal conclusions must be assessed with authorized roles under governance. In a specific organization, A for this decision may be senior management, Compliance, or an approval board. Adjust accurately.

### 7.2. Common RACI Mistakes

- One row has **four A’s** and nobody steps up to conclude.
- A is simply the person building the feature, self-evaluating every exception without consultation.
- The DPO is placed as A for **every processing purpose**, creating a risk of oversight role conflict.
- Privacy Owner is R for deletion without technical permissions and without a Custodian R.
- Data Owner is a shared mailbox with no directly accountable individual or title.
- Everyone is **C**, nobody is R for testing and evidence.
- RACI is not updated when a system changes teams or a Data Owner leaves the company.

### 7.3. One A Does Not Mean Decisions Overriding Law Are Acceptable

RACI is an **assignment tool**, not a delegation license to bypass mandatory requirements. If the A wants to enable a sharing flow without the necessary basis or assessment, the workflow must halt/escalate according to policy rather than assuming “A agreed so it is valid.”

## 8. Scoping Ownership: Which Data Does a Data Owner Own?

A company may have `customer`, `orders`, `payment`, `support`, `analytics`, and `security_events` domains. Do not simply record one person as “owner of all data” and then fail to pinpoint field-level accountability.

### 8.1. Example Catalog Table

| Data domain | Business Owner | Data Types | Custodian | Privacy Connection Needed |
| --- | --- | --- | --- | --- |
| `event_registration` | Event Operations Lead | Email, registration ID, ticket status | Event Platform Team | Ticket delivery, optional newsletter, retention/deletion |
| `customer_contact` | Customer Operations Lead | User-provided email and contact number | CRM Team | Contact purpose, edit/delete, sharing |
| `payment_records` | Finance Operations Lead | In-scope vouchers and transactions | Payment Platform Team | Retention obligations, recipients, sensitive data |
| `learning_progress` | Learning Product Lead | Progress, lessons, scores, and inferences | Learning Engineering | Learner rights, public visibility, accuracy |
| `security_events` | Security Operations Lead | IP, device/session metadata, events | SRE/Security Platform | Log limits, view permissions, investigation, disclosure |
| `analytics_optional` | Analytics Product Lead | Events/IDs per approved purpose | Data Platform Team | Purpose limitation, choice, linking, retention |

These are **hypothetical roles**. Real individuals and actual structures must be defined by the organization/unit according to operations; do not treat names in the table as proof of approved assignment.

### 8.2. Overlapping Zones: Who Owns `email`?

An email address may appear in CRM, event tickets, support, and billing. **“One field” does not necessarily have a single owner across all copies and purposes**.

Distinguish:

1. **Data domain owner:** accountable for the definition, quality, and governance of the `customer_contact` domain.
2. **Processing owner:** separate purposes such as ticket delivery, newsletters, or transactions.
3. **Custodian:** where data is stored/used in each system.
4. **Privacy governance:** conditions and limits of processing per purpose/recipient.

Assigning one Data Owner to all `email` instances without mapping each use allows the system to reuse transactional emails for out-of-scope advertising.

## 9. Using Metadata to Assign Auditable Accountability

Metadata connects the promise “an owner exists” with data flows and evidence.

### 9.1. Recommended Fields for a Processing Register

| Field | Purpose |
| --- | --- |
| `processing_activity_id` | Stable identifier for a processing activity |
| `business_purpose` | Specific purpose, not merely “improve service” |
| `data_domain_id` | Relevant data domain |
| `data_owner_id` | Authorized owner for the domain/dataset |
| `processing_owner_id` | Person accountable for the business activity |
| `privacy_owner_id` | Person governing privacy requirements/assessments for the activity |
| `technical_custodian` | Team responsible for implementation/evidence |
| `data_subject_groups` | Subject groups and context |
| `data_categories` | Data fields/categories, including inferred data where relevant |
| `lawful_basis_review_ref` | Reference to verified processing condition assessment |
| `notice_id` and `version` | Related notice, if version tracking is needed |
| `recipients` | Approved systems, partners, subcontractors |
| `retention_policy_ref` | Reviewed retention schedule/disposition criteria |
| `rights_workflow_ref` | How rights are executed across copies |
| `pia_dpia_ref` | Screening/impact assessment outcome where relevant |
| `approval_state` | DRAFT, UNDER_REVIEW, APPROVED, SUSPENDED, RETIRED |
| `next_review_at` | Trigger or time when reassessment is required |

**A metadata row does not by itself prove an activity is lawful.** For example, `lawful_basis_review_ref: reviewed` is an insufficient label without an assessment record matching the law, purpose, and timeframe.

### 9.2. Unapproved Governance YAML Example

```yaml
processing_activity_id: ticket-delivery
data_domain_id: event_registration
purpose: deliver_registered_event_ticket
data_owner_id: event-operations-owner
processing_owner_id: event-product-owner
privacy_owner_id: privacy-program-owner
technical_custodian: event-platform
data_subject_groups:
  - event_attendees
data_categories:
  - attendee_email
  - registration_reference
  - event_reference
recipients:
  - approved-ticket-email-provider
lawful_basis_review_ref: PENDING_LEGAL_REVIEW
notice_id: event-registration-notice
notice_version: PENDING_PUBLISHED_VERSION
retention_policy_ref: PENDING_RETENTION_APPROVAL
rights_workflow_ref: event-attendee-rights-process
pia_dpia_screening_ref: PENDING_SCREENING
approval_state: DRAFT
next_review_at: null
```

These `PENDING` and `DRAFT` values are **deliberate warnings**: do not take the example and deploy it to production as though approved. The schema may live in a CMS, database, or registry; YAML is only one representation.

### 9.3. When the Data Owner or Privacy Owner Changes

Do not simply overwrite the new owner’s name in a table and erase traces of the previous owner without a handover record. You may need:

- Effective date and handover approver.
- Inventory of activities, systems, risks, open requests, and unclosed exceptions.
- Policies/notices/retentions awaiting review.
- Access permissions transferred within proper scope; old permissions revoked promptly.
- Incoming owner confirming acceptance of responsibilities.

**Do not let the system keep opening new shares because a departed employee’s `owner_id` still sits in the database.**

## 10. Assigning Responsibilities Across the Entire Data Lifecycle

```mermaid
flowchart TD
    START[Feature / purpose proposal] --> PO[Product / Processing Owner defines need]
    PO --> DO[Data Owner defines fields, source, quality, and purpose]
    DO --> PR[Privacy Owner coordinates rights, risk, and transparency review]
    PR --> LEG[Legal / DPO in advisory and review role]
    LEG --> DEC{Conditions and approval authority met?}
    DEC -->|No| HOLD[Pause or adjust design]
    HOLD --> DO
    DEC -->|Yes| ENG[Engineering implements DTOs, access, retention, and logs]
    ENG --> TEST[Security, QA, and Privacy verify]
    TEST --> RELEASE[Authorized owner decides release]
    RELEASE --> MONITOR[Reconcile actual data, vendors, rights, and risks]
    MONITOR --> CHANGE{Purpose / data / recipients changed?}
    CHANGE -->|Yes| DO
    CHANGE -->|No| RET[Retention, rights, deletion, and periodic review]
```

The diagram emphasizes:

- **The Data Owner knows the data and business limits**.
- **The Privacy Owner knows the requirements and risks to assess**.
- **Legal/DPO helps determine obligations by role**.
- **Engineering implements**, without unilaterally substituting for governance decisions.
- **The delegated approver** decides release based on actual conditions, not merely a verbal “OK.”

Some organizations place Privacy Review before or concurrently with field definition; task order can vary, yet mandatory control conditions must be met **before enabling processing that requires them**.

## 11. Example: Adding a Newsletter Feature to an Event App

**Context:** The company already has buyer emails to deliver tickets; Product wants to send newsletters about other events.

### 11.1. Which Decision Belongs to Whom?

**Data Owner:**

- Defines the `event_newsletter_email` purpose independently from `ticket_delivery`.
- Reviews email source, accuracy, update method, mail sender, and retention limit for the new purpose.
- Assesses whether new fields are needed—for example, not pulling date of birth for segmentation.

**Privacy Owner:**

- Requires identifying the processing basis and notice for the newsletter purpose under applicable law.
- If the activity relies on consent, checks the choice UI and withdrawal workflow.
- Tracks which provider data flows to and checks onward use scope.
- Ensures newsletters are not turned on automatically for people who only registered for tickets.
- Assesses linking, profiling, and sharing risks.

**Engineering/Custodian:**

- Stores consent state by `subject + purpose + context` where appropriate, with evidence and version.
- Separates the transactional sender and newsletter sender.
- Checks active status before sending, avoiding stale caches.
- Uses a DTO containing only email/fields needed for the newsletter and avoids logging excess PII.
- Syncs withdrawals to queues and vendors.

**Legal/DPO by role:** reviews basis, notice duties, rights, and relevant conditions; does not assume a checkbox automatically legitimizes the entire purpose.

### 11.2. Common Wrong Decisions

- Product says “the email is already in the database so just use it.”
- Data Owner agrees because only an existing field is needed, ignoring the new purpose.
- Privacy Owner updates the notice without checking the newsletter worker.
- Engineering uses the same `consent=true` flag for all purposes.
- Vendor is allowed to store/market independently because the general contract states no limits.
- User withdraws consent yet old campaigns keep sending.

A **shared workflow** is needed, not treating chat messages as approval.

## 12. Example: Learning Data and Public Leaderboards

A learning platform wants to make learner progress and rankings public. Children may be among the user group.

| Question | Data Owner Answers | Privacy Owner and Related Roles Review |
| --- | --- | --- |
| What is progress for? | Self-tracking for learners and teacher support | Is making it public to others genuinely necessary for that purpose? |
| Which fields are needed? | Scores, lesson counts, courses | Can pseudonyms or aggregated figures be displayed without identification? |
| Who may view? | Learners, teachers of that exact class | Private by default, object-level access; risk of exposing children’s info |
| How long? | Per school term and educational need | Retention, archive, edit/delete rights, and applicable exceptions |
| Are there recipients? | Hosting and analytics providers | Roles, data contracts, jurisdiction, onward use |
| Is an impact assessment needed? | Business description and alternatives | PIA/DPIA screening per law/risk level, especially for vulnerable groups |

**Sample risk statement:** “If learning progress is public by default, individuals without legitimate need may link learners to personal performance, causing stigma, pressure, or loss of information control.”

The Data Owner may propose a leaderboard using aggregated numbers only, while the Privacy Owner requires testing private defaults and access controls before release. What matters is that **decision-makers have full information and controls are enforced**.

## 13. Handling Disagreements Between Privacy Owner and Data Owner

Disagreement does not necessarily mean one side is “blocking revenue.” It usually reflects unanswered questions.

**Example:** The Data Owner argues that retaining identified data for three years improves analytics; the Privacy Owner argues the current purpose only requires short-term aggregated reporting.

### 13.1. Practical Escalation Process

1. **Define the issue:** which activity, data types, purposes, and durations are under dispute?
2. **Gather evidence:** business need, feasibility analysis, data flows, legal conditions, individual risk, and less intrusive options.
3. **Test alternatives:** aggregated statistics, lower granularity, shorter retention, computation at source.
4. **Record stakeholder positions:** specialist conclusions, remaining uncertainties, and impact.
5. **Escalate to the proper level:** authorized manager/risk committee; respect the advisory, oversight, and independence role of the DPO where present.
6. **Do not open the flow before mandatory conditions**; if law or required review is unmet, must pause/modify.
7. **Scoped and conditional decision:** approved within what limits, controls, owner, deadline, verification method.
8. **Reassess** when conditions, scale, data sources, or laws change.

### 13.2. Decision Record Template

```yaml
decision_id: DEC-PRIV-EXAMPLE-001
processing_activity_id: optional-event-analytics
question: retain-identified-event-history
proposed_by: analytics-data-owner
privacy_owner: privacy-program-owner
options:
  - retain-identified-history
  - aggregate-and-delete-direct-identifiers
  - disable-optional-analytics
data_owner_position: requires-evidence
privacy_position: minimize-and-review-legal-basis
legal_review_reference: PENDING
pia_dpia_reference: PENDING_SCREENING
decision_authority: designated-product-risk-approver
decision: NOT_APPROVED
conditions_to_reconsider:
  - demonstrate-purpose-necessity
  - complete-legal-and-privacy-review
  - validate-technical-controls
next_review_at: null
```

This is an **unapproved simulated template**. Do not treat a `decision_authority` line as proof that the named party holds proper authority in the organization.

### 13.3. Risk of “Accepting Instead of Law”

A risk board may decide investment levels, pilot scope, and acceptance of **residual risk within permissible bounds**. Yet it cannot sign a minute “agreeing to waive erasure rights” if law requires fulfillment, or invent a processing condition for business goals.

## 14. When Users Exercise Rights: Responsibility Does Not Stop at the Privacy Team

**Scenario:** An individual requests deletion of data no longer needed, yet their email exists in CRM, orders, the newsletter system, logs, analytics, and vendors.

### 14.1. Workflow Assignment

```mermaid
sequenceDiagram
    participant User as Data Subject
    participant Privacy as Privacy/DSAR Owner
    participant Data as Data Owner
    participant Legal as Legal/Privacy Review
    participant Eng as Custodian/Engineering
    participant Vendor as Recipient
    User->>Privacy: Submit delete/rectify/access request
    Privacy->>Privacy: Verify appropriately and determine law, deadline
    Privacy->>Data: Request identification of purpose, datasets, and copies
    Data-->>Privacy: Data inventory, retention, system list
    Privacy->>Legal: Review exceptions where applicable
    Legal-->>Privacy: Approved conclusion/scope
    Privacy->>Eng: Assign actions for exact datasets
    Eng->>Vendor: Forward appropriate request to recipient
    Vendor-->>Eng: Confirm per obligation and verifiability
    Eng-->>Privacy: Technical results and incomplete items
    Privacy-->>User: Respond accurately on scope, deadline, and status
```

In a system with multiple Data Owners, Privacy may coordinate **multiple data domains**. Parties not involved in the intake channel must still provide data, account for it, and execute assigned tasks within scope.

### 14.2. Four Statuses Not to Confuse

- `REQUEST_RECEIVED`: received, **not yet verified or executed**.
- `ACTION_QUEUED`: queued for processing, **not yet completed**.
- `VENDOR_REQUEST_SENT`: sent to recipient, **does not mean the recipient has processed it**.
- `CONFIRMED_COMPLETE`: evidence exists that the action completed within the specific task scope.

The Privacy Owner is responsible for coordination and **honest responses**; the Data Owner verifies datasets and retention reasons; the Custodian executes; Legal reviews exceptions; the Vendor bears corresponding obligations.

### 14.3. Exceptions Do Not Permit Keeping the Whole Account

If a voucher must be retained under a valid obligation, the voucher Data Owner and Records/Legal must verify the **field set, duration, and access limits**. The newsletter Data Owner may not keep the entire marketing list simply because the user once placed an order.

Do not turn difficulties with backups, archives, or a partner into a default excuse to deny all rights. A handling plan and transparent status under applicable law are required.

## 15. When Data Is Shared: Who Is Accountable Before and After the API Call?

An API returning `200 OK` only proves the technical request was handled according to endpoint semantics. It does not prove sharing was **purpose-bound, lawful, minimal, notified, and retained/deleted on schedule**.

### 15.1. Condensed RACI for Sharing

| Step | Data Owner | Privacy Owner | Engineering | Vendor Owner |
| --- | --- | --- | --- | --- |
| Define purpose and needed fields | **A/R** within data scope | C | C | C |
| Review privacy/notice/choice | C | **A/R** for control process | C | C |
| Assess contract, processing location, and onward transfer | C | C | C | **A/R** with Legal/Security |
| Design DTO/endpoint/scope | C | C | **A/R** | C |
| Test transmitting only approved fields | R confirm mapping | C | **A/R** | C |
| Verify retention and onward use | **A** on business need | C on rights/limits | R internal data | R coordinate recipient |
| Stop sharing and close contract | **A** on ending purpose | C | R | **R** |

Real processes may require independent approvers or Legal confirmation of certain items. RACI does not automatically determine controller/processor roles or statutory notification duties.

### 15.2. Mandatory Questions Before Adding a Partner

- Who is the **actual recipient**, including SDKs running in the browser?
- Does that party process on instructions or have its own purpose?
- Has the Data Owner justified needing individual `email`, `phone`, `address`, or `location` fields?
- Has the Privacy Owner reconciled notice, choice, rights, and risks?
- Have Legal/Vendor reviewed contracts, subcontractors, jurisdictions, and related duties?
- Has Engineering blocked bulk exports, PII in URLs, tokens in logs, and out-of-DTO fields?
- Who verifies data deletion/return when the contract ends?

If you do not know who is accountable for one of these questions, **that itself is a governance gap to fix before expanding the flow**.

## 16. Is the DPO the Privacy Owner?

Not necessarily. **DPO is a role with specific content and requirements under applicable law**, whereas Privacy Owner is an internal governance label.

Possible models include:

- Privacy Owner leads the privacy program, while **DPO is another person/focal point** holding statutory and oversight functions.
- One individual holds both titles within permissible limits, yet must **check conflicts of interest and independence conditions** under applicable law.
- The organization is not required to have a DPO under relevant law, yet maintains a Privacy Owner for data governance.
- An organization has multiple Privacy Owners by product domain, while a DPO is designated across a broader structure.

In the GDPR, Articles 37–39 describe DPO designation cases, tasks, and related safeguards. Do not assume every company in every country must have a DPO under this exact mechanism. When law requires the DPO to have no conflict of interest, avoid assigning them to determine purposes and means of processing and then oversee those same decisions.

**Key message:** Do not dump all data protection obligations onto a single DPO or Privacy Owner. Responsibilities of the organization/legally obligated entity remain and require participation from management, Data Owners, Product, Engineering, and partners.

## 17. Privacy Owner, Data Owner, and Security Owner: Collaborating Without Replacing Each Other

An incident may have both security and privacy impacts, yet **consequence assessment requires two perspectives**.

**Example:** A support datastore is misconfigured so outsiders can view documents containing health information.

- **Security Owner:** stop public access, inspect access logs, identify vulnerability, restore configuration, preserve technical evidence.
- **Data Owner:** identify which records, which fields, which user groups, which sources/partners are involved, and the accuracy of the affected population.
- **Privacy Owner:** assess impact on individuals, coordinate privacy notification/response duties under law, rights, and support channels.
- **Legal/DPO by role:** review reporting/notification duties and applicable conditions.
- **Engineering:** fix configuration bug, check copies, deploy controls, and run regression tests.
- **Management:** decide remediation, resources, and escalation per authority delegation.

Fixing IAM and closing the incident alone may miss individual impact and information duties. Sending a privacy notice without remediating public access is also insufficient.

### 17.1. Do Not Confuse Privacy Risk with Business Risk

A Privacy Owner must focus on the **likelihood and severity of harm to individuals** from excessive tracking, misuse, inaccurate data, discrimination, lack of transparency, or difficulty exercising rights. Regulatory fines and reputational damage to the company may be assessed additionally, yet do not replace impact on data subjects.

The Data Owner provides business context to evaluate concrete consequences; writing only “high risk because the company could be fined” leaves the privacy assessment incomplete.

## 18. Building a Role-Based Change Approval Workflow

A release may add fields, change SDKs, modify API scopes, switch vendors, or extend retention. These changes must trigger proportional reviews.

### 18.1. Change Classification

| Change | Data Owner Must Do | Privacy Owner Must Do | Gate to Open Flow |
| --- | --- | --- | --- |
| Add mandatory field | Justify why functionality fails without that field | Check purpose, minimization, notice, and rights | Collect only after conditions are met |
| Change field from private to public | Define public need and viewer group | Analyze impact, privacy by default, and duties | Do not enable for unauthorized scopes |
| Enable analytics SDK | Define events and needed business outcomes | Review recipients, processing/consent conditions, and network | SDK transmits only when conditions are met |
| Switch email provider | Explain fields and work scope | Review sharing, jurisdiction, notice, risk | Vendor/Legal/Security verify relevant conditions |
| Extend retention | Prove need and data types | Review rights, risk, and statutory duties | Approve policy and update job |
| Add AI scoring | Define goal, inputs, use of outputs | Assess profiling, explainability, and PIA/DPIA if needed | Technical/legal/safeguard review per risk |
| Export data to third party | Finalize data contract and fields | Review purpose, rights, notice, and recipient | Policy gate and real request testing |
| Retire product | List records and remaining retention needs | Review rights, retention, notices, and partners | Disposition per data category |

**Small code changes can have big privacy impact.** One line adding `@JsonProperty` to a DTO, a flag enabling an SDK, or a new export permission can expose large volumes of data without changing the purpose written in the engineering ticket.

### 18.2. Release Gate Workflow

```mermaid
flowchart TD
    C[Pull request / new processing proposal] --> DATA[Data Owner confirms purpose and fields]
    DATA --> PRIV[Privacy Owner reviews impact and controls]
    PRIV --> LEGAL{Legal / DPO / PIA-DPIA review needed?}
    LEGAL -->|Yes| REVIEW[Consult proper roles, record conclusion]
    LEGAL -->|No| TECH[Engineering implements rules]
    REVIEW --> TECH
    TECH --> QA[Test fields, rights, notice, vendor, retention]
    QA --> GATE{Mandatory conditions and evidence complete?}
    GATE -->|No| BLOCK[Do not enable feature, create remediation]
    GATE -->|Yes| APPROVAL[Authorized person approves release]
    APPROVAL --> RUN[Monitor and review on change]
```

**Do not collapse every Legal/DPO action into a single “approved” checkbox** if the legal role is actually advisory/oversight. Record clearly who assessed what and who decided within delegated authority.

## 19. Managing Governance Metadata in Systems: PostgreSQL Example

A governance database can store **who is assigned**, to which data domains and activities, along with review states. The goal is **supporting governance**, not self-legitimizing processing.

```sql
CREATE TABLE governance_role_assignment (
    assignment_id UUID PRIMARY KEY,
    scope_type TEXT NOT NULL CHECK (
        scope_type IN ('DATA_DOMAIN', 'PROCESSING_ACTIVITY')
    ),
    scope_id TEXT NOT NULL,
    role_type TEXT NOT NULL CHECK (
        role_type IN ('DATA_OWNER', 'PRIVACY_OWNER',
                      'PROCESSING_OWNER', 'CUSTODIAN')
    ),
    principal_reference TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    approved_by TEXT NOT NULL,
    CHECK (effective_until IS NULL
           OR effective_until > effective_from)
);

CREATE TABLE governance_processing_activity (
    processing_activity_id TEXT PRIMARY KEY,
    data_domain_id TEXT NOT NULL,
    business_purpose TEXT NOT NULL,
    lawful_basis_review_reference TEXT,
    privacy_notice_reference TEXT,
    retention_policy_reference TEXT,
    status TEXT NOT NULL CHECK (
        status IN ('DRAFT','UNDER_REVIEW','APPROVED',
                   'SUSPENDED','RETIRED')
    ),
    reviewed_at TIMESTAMPTZ
);

CREATE TABLE governance_decision (
    decision_id UUID PRIMARY KEY,
    processing_activity_id TEXT NOT NULL REFERENCES
        governance_processing_activity(processing_activity_id),
    decision_type TEXT NOT NULL,
    rationale TEXT NOT NULL,
    reviewer_reference TEXT NOT NULL,
    authority_reference TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL
);
```

In production, add:

- Constraints for active owners per scope/role, preventing two overlapping active assignments when governance disallows it; use exclusion constraints or appropriate transactional logic.
- Validation that `principal_reference` is an active, authorized person/group, not an arbitrary string.
- Catalog of domain/processing IDs, referential integrity checks, and version history.
- Database access permissions, auditing, separation between edit and approval rights.
- Data retention for governance records; do not copy user PII into rationale fields.
- Mechanisms ensuring decisions and assignments are handed over when staff leave a role.

### 19.1. Query to Detect Activities Missing a Data Owner or Privacy Owner

```sql
-- PostgreSQL illustration, omitting multi-level scopes
-- where an organization defines explicit inheritance.
SELECT p.processing_activity_id, p.status
FROM governance_processing_activity p
WHERE p.status = 'APPROVED'
  AND (
    NOT EXISTS (
      SELECT 1
      FROM governance_role_assignment a
      WHERE a.scope_type = 'PROCESSING_ACTIVITY'
        AND a.scope_id = p.processing_activity_id
        AND a.role_type = 'DATA_OWNER'
        AND a.effective_from <= CURRENT_TIMESTAMP
        AND (a.effective_until IS NULL
             OR a.effective_until > CURRENT_TIMESTAMP)
    )
    OR NOT EXISTS (
      SELECT 1
      FROM governance_role_assignment a
      WHERE a.scope_type = 'PROCESSING_ACTIVITY'
        AND a.scope_id = p.processing_activity_id
        AND a.role_type = 'PRIVACY_OWNER'
        AND a.effective_from <= CURRENT_TIMESTAMP
        AND (a.effective_until IS NULL
             OR a.effective_until > CURRENT_TIMESTAMP)
    )
  );
```

This query is a **governance exercise**, not a conclusion that an activity is unlawful. If an organization assigns roles at the data domain level and inherits down to activities, the query must incorporate approved inheritance rules. Returning zero rows also does not prove real individuals are acting accountably; what it detects is **metadata gaps or inconsistencies**.

## 20. Java 17/Spring Boot: Checking Owners Before Enabling New Activities

The snippets below are **illustrative architectural slices**, not a standalone compilable application. Repositories and policy catalogs are depicted as components you must build.

### 20.1. Governance Roles and Approval Status

```java
public enum GovernanceRole {
    DATA_OWNER,
    PRIVACY_OWNER,
    PROCESSING_OWNER,
    CUSTODIAN
}

public enum ProcessingApprovalStatus {
    DRAFT,
    UNDER_REVIEW,
    APPROVED,
    SUSPENDED,
    RETIRED
}
```

### 20.2. Record Containing Owners, Purpose, and Review References

```java
import java.time.Instant;

public record ProcessingActivityGovernance(
    String processingActivityId,
    String dataDomainId,
    String purpose,
    String dataOwnerReference,
    String privacyOwnerReference,
    String processingOwnerReference,
    String lawfulBasisReviewReference,
    String retentionPolicyReference,
    String noticeReference,
    ProcessingApprovalStatus status,
    Instant reviewedAt
) {}
```

This record helps detect **missing governance info**; a person’s name or `lawfulBasisReviewReference` does not prove consent, necessity, or a legal conclusion.

### 20.3. Guard Checking Metadata Before Activation

```java
public final class GovernanceApprovalGuard {

    public void requireReadyForEnable(
            ProcessingActivityGovernance activity) {

        if (activity.status() != ProcessingApprovalStatus.APPROVED) {
            throw new IllegalStateException(
                "Processing activity has no active approval");
        }

        if (isBlank(activity.dataOwnerReference())
                || isBlank(activity.privacyOwnerReference())
                || isBlank(activity.processingOwnerReference())
                || isBlank(activity.purpose())
                || isBlank(activity.lawfulBasisReviewReference())
                || isBlank(activity.retentionPolicyReference())
                || isBlank(activity.noticeReference())
                || activity.reviewedAt() == null) {
            throw new IllegalStateException(
                "Required governance metadata is missing");
        }
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

**Limits of the guard:**

- This is only a **structural metadata check**; references must be validated against trusted registries, current versions, authority, and scope.
- Not every activity has identical notice/retention requirements; the illustrative structure includes references for teaching governance. Production rules should rely on activity classification and real obligations.
- `APPROVED` status does not replace object authorization, field restrictions, consent when required, or runtime safeguards.
- Do not let the frontend send `status=APPROVED` or `privacyOwnerReference` and treat that as a valid control.
- Approval rights must be independent from the proposing actor when required to reduce conflicts of interest.

### 20.4. Using Purpose-Scoped DTOs Instead of Serializing Entities

```java
import java.util.UUID;

public record TicketDeliveryPayload(
    UUID registrationReference,
    String attendeeEmail,
    String eventTitle
) {}
```

Example DTO containing only fields suitable for the evaluated ticket delivery purpose. Do not use `UserEntity` containing phone number, risk score, marketing choices, and support notes as a default payload.

The Data Owner is accountable for **assessing which fields are needed**, the Privacy Owner participates in reviewing purpose and risks, and Engineering is accountable for **implementing the allowlist via DTOs/projections, object authorization, and testing**.

## 21. Testing Decision Authority, Not Only Endpoints

### 21.1. Unit Tests for the Metadata Gate

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class GovernanceApprovalGuardTest {

    private final GovernanceApprovalGuard guard =
        new GovernanceApprovalGuard();

    @Test
    void activityWithoutPrivacyOwnerCannotEnable() {
        var activity = new ProcessingActivityGovernance(
            "ticket-delivery",
            "event_registration",
            "send registered ticket",
            "event-data-owner",
            null,
            "event-product-owner",
            "legal-review-reference",
            "retention-policy-reference",
            "notice-reference",
            ProcessingApprovalStatus.APPROVED,
            Instant.parse("2026-11-30T00:00:00Z")
        );

        assertThrows(IllegalStateException.class,
            () -> guard.requireReadyForEnable(activity));
    }

    @Test
    void onlyCompleteMetadataPassesStructuralGuard() {
        var activity = new ProcessingActivityGovernance(
            "ticket-delivery",
            "event_registration",
            "send registered ticket",
            "event-data-owner",
            "privacy-program-owner",
            "event-product-owner",
            "legal-review-reference",
            "retention-policy-reference",
            "notice-reference",
            ProcessingApprovalStatus.APPROVED,
            Instant.parse("2026-11-30T00:00:00Z")
        );

        assertDoesNotThrow(
            () -> guard.requireReadyForEnable(activity));
    }
}
```

Unit tests only prove **the presence/absence of minimal fields**, not that owners exist, accepted accountability, or that the purpose is lawful. Integration tests with IAM governance, policy registries, approval permissions, and system data are required.

### 21.2. Testing Organizational Behavior

| Scenario | Expected Outcome |
| --- | --- |
| No Data Owner for new activity | Cannot auto-transition to ready without an assignment mechanism |
| Data Owner leaves | Handover process, replacement owner, permission revocation, and data review exist |
| Privacy Owner is outside the project team | Review/escalation channel and deadlines exist; mandatory assessments are not skipped |
| Proposer self-sets `APPROVED` | Rejected by workflow authorization |
| Sensitive field added to entity | Responses/APIs/partners do not automatically expose the new field |
| New vendor engaged | Review of contract, role, processing location, notice, and data occurs |
| User withdraws consent | Synced to sender/queue/vendor; activity relying on withdrawn choice stops |
| Deletion request awaiting vendor | Do not report complete until recipient processes relevant obligations |
| Retention policy expires | Data Owner/Records/Privacy review and Engineering executes properly |
| DPO has role-conflict risk | Organizational check and safeguards for independence under applicable law |
| Incident involves multiple copies | Data Owner traces and Security/Privacy coordinate impact assessment |
| Impact assessment incomplete when required | Do not open flow simply because Product set a schedule |
| Risk register lists planned control | Do not treat residual risk as reduced without evidence |
| Multiple tenants share platform | Owners and permissions scoped per tenant; no cross-tenant access |
| Running feature loses owner | Alert, interim assignment, and handover plan; proportional risk review |

## 22. Governance Metrics to Detect Accountability Gaps

A good dashboard does not stop at “98% of tables have an owner.” It also measures **control effectiveness**.

| Metric | Question to Answer | Limitation |
| --- | --- | --- |
| Percentage of processing activities with active Data Owner | Who explains the dataset’s need? | A name in DB may have left or not know the system |
| Percentage of activities with Privacy Owner or clear review channel | Who coordinates privacy obligations? | Having an owner does not prove review occurred |
| Number of confirmed purpose-to-field mappings | Do fields serve real purposes? | Mapping must match code/data flows |
| Number of sharing flows lacking vendor/recipient review | Are partners receiving unrecorded data? | SDKs and subprocessors can be missed |
| Number of retention exceptions overdue for review | Is there indefinite retention risk? | Requires execution outcome after review |
| Percentage of DSARs with domain-level owner assigned | Can locate/edit/delete be coordinated? | ACK message does not equal completion |
| Number of purpose changes without notice/PIA review | Were new purposes overlooked? | Not every change requires the same assessment |
| Percentage of policy controls with fresh test evidence | Are defaults and permissions enforced? | Tests must cover real flows |
| Number of activities unowned after staff turnover | Does handover work? | Metric needs resolution SLA |
| Percentage of relevant incidents with Data Owner + Privacy participation | Were data and individual impact assessed properly? | Attendance does not guarantee quality analysis |
| Number of exception decisions lacking approver/rationale | Is decision authority abused? | Metadata alone does not prove valid basis |

**Do not use approval counts or ticket closure speed as the sole metric.** A fast workflow that grants overly broad access or retains data forever still reflects poor governance.

## 23. Privacy by Design: Accountability Must Appear in Every Sprint

Roles do not just meet once before launch. Privacy by Design embeds accountability into **user stories, code reviews, testing, deployment, operations, support, and retirement**.

### 23.1. Example Acceptance Criteria for a User Story

**User story:** “As an attendee, I want to receive my ticket by email after registering.”

Criteria should include:

- Data Owner confirms fields required for ticket delivery and does not require phone number if unneeded.
- Processing Owner describes ticket delivery purpose and sending flow.
- Privacy Owner confirms transparency/basis duties have been assessed under applicable workflow.
- DTO sends only email and ticket data needed for the approved provider.
- API callers can view only their own ticket or authorized resources.
- Logs do not contain raw requests or tokens.
- Retention for registrations and ticket files links to an owned policy.
- A rights handling channel and accountability for vendor-held data exist.
- Criteria are tested, reviewed, and evidenced before enabling.

This is the **intersection of governance and code**: role names are not just for slides, they must drive verifiable actions.

### 23.2. Condensed Definition of Done

```text
[ ] Purpose defined and has an owner
[ ] Data Owner confirms fields / source / retention need
[ ] Privacy review and legal obligations addressed within scope
[ ] Recipients / transfers / notice / choice updated as needed
[ ] DTO / authorization / minimization tested
[ ] Rights workflow and lifecycle defined
[ ] Residual privacy risk has an owner and evidence
[ ] Release approved per governance
```

**Do not use checkboxes to replace substantive review**. If an item is missing yet still required, assign an action and accountable person; if an obligation does not apply, record the rationale instead of fake checkmarks.

## 24. When One Person Serves as Both Privacy Owner and Data Owner

In startups or small teams, sometimes one person manages product, data, and privacy. This is not automatically prohibited in all contexts, yet carries risks requiring control.

### 24.1. Issues to Assess

- Does that person propose expanding collection and self-decide there is no risk?
- Do they have sufficient expertise in privacy and relevant law?
- Is there a legal advisory point when needed?
- Who reviews high-impact decisions or rights exceptions?
- Who backs them up when on leave or unavailable?
- If they also hold a statutory DPO role, are there independence requirements or conflicts of interest to avoid?

### 24.2. Minimum Organizational Setup

- **Record the two roles and scopes separately** in the assignment register.
- Use **assessment templates with rationale and evidence**, not just subjective judgment.
- Use an independent reviewer or another approval tier for high-risk decisions, per governance.
- Separate permission to edit assessment content from permission to sign off when needed.
- Engage or consult specialist expertise practically, especially for sensitive data.
- Designate a backup and continuity plan.

Do not build heavy bureaucracy beyond what is needed, yet **never abandon clear accountability and conflict controls** merely because the company is small.

## 25. Owner Change and Responsibility Handover Process

Staff turnover is a primary cause of forgotten retention, DSARs, and sharing risks.

### 25.1. Handover Checklist

1. List all data domains and processing activities owned by the departing person.
2. Assign the replacement person/group, authority scope, and effective date.
3. Identify unfinished PIAs/DPIAs, risks, and exceptions.
4. Identify open DSARs, deadlines, and pending vendor responses.
5. Hand over notices/versions, retention schedules, data sharing registers, and incident follow-ups.
6. Update permissions in registries, issue trackers, approval systems, and datastores.
7. Revoke old permissions at the right time, avoiding continuity gaps or lingering access.
8. Incoming owner confirms reading and accepting responsibilities and knows escalation channels.
9. Update RACI and test a critical flow: deletion request, vendor change, or new purpose.
10. Keep handover history as needed without retaining identified data indefinitely solely for audit.

### 25.2. When No Replacement Is Found

An activity involving significant personal data whose owner is absent must be **escalated** to designated management for interim assignment. Do not automatically treat “no owner” as justification to delete all records or ignore rights requests; nor continue launching new purposes as if nothing happened.

A sound rule is to **halt expansion of unreviewed processing**, preserve existing operating conditions and obligations within permissible bounds, and resolve the owner gap with an assigned accountable person and target date.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “Privacy Owner bears all privacy responsibility” | Product/Data/Engineering fail to execute their parts | Activity-based RACI and evidence |
| “Data Owner is the legal owner of personal data” | Abuse via out-of-purpose use/sharing | Distinguish internal assignment from legal role |
| “Data Owner = database admin” | Technical management only, no purpose definition | Assign to business-authorized person; Custodian separate |
| “Having a DPO means the company is compliant” | Organizational obligations go unexecuted | Owner mechanisms, decisions, conditions, testing |
| DPO approves every purpose they themselves decided | Potential conflict with independent function | Review law, separation of powers, and advisory/oversight role |
| One RACI row has multiple un-scoped A’s | Nobody accountable for the outcome | Assign A for decisions within clear scope |
| No R to implement safeguards | Controls exist only on paper | Assign Custodian/Engineering and test |
| Owner is a generic group with no focal point | Nobody picks up emergencies | Active principal/role and escalation |
| One owner for the email field across all purposes | Cross-used for marketing/transactional | Map data domain + processing purpose |
| Owner manually sets `APPROVED` in YAML | Bypasses authority controls | Authenticated/authorized approval workflow |
| Legal basis is the string `LEGAL_OK` | Cannot prove conditions | Reference review, timestamp, and scope |
| Data Owner wants indefinite retention for analytics | Increased risk, lack of time limits | Retention per verified purpose and need |
| Privacy only edits policy without inspecting systems | Notice mismatches SDK/queue/vendor | Network, integration, and data flow tests |
| Delete in primary DB then close DSAR as complete | Copies/recipients still processing | Track per-store status and ACKs |
| Change vendor without updating owner/risk | Missing jurisdiction, scope, subprocessor review | Accountable change review |
| Owner lost upon resignation | Privacy risk, DSARs, and retention stall | Handover and owner-gap alerts |
| Risk acceptance used to skip mandatory law | Obligations go unmet | Stop/remediate, legal review |
| Counting signed tickets as primary KPI | Pretty dashboard while controls do not run | Test evidence and real rights outcomes |

## 27. Case Exercises

### Exercise 1 — Mandatory Field Dispute

**Context:** Product requests `dateOfBirth`, `address`, and `phone` for e-ticket registration, even though only email and registration ID are needed for core functionality.

**Task:** Assign roles for Data Owner, Privacy Owner, Product Owner, and Engineering. Write necessity evaluation questions for each field; describe who proposes, who reviews, and who implements the decision.

*Hint:* Separate mandatory and optional functions; do not assume available fields are necessary. If a real age requirement exists, consider eligibility verification instead of collecting full date of birth.

### Exercise 2 — Using Transactional Email for Newsletters

**Context:** Marketing wants to send promotions to everyone who ever received a ticket; the Data Owner says “email belongs to my department.”

**Task:** Identify the limits of that statement. Design an assessment flow for purpose, notice, choice if needed, data contract, and sender owner.

*Hint:* Separate ticket delivery and newsletters; review basis under applicable law, consent state per purpose if consent-based, send-time checks, and withdrawal rights.

### Exercise 3 — Sharing with an AI Partner

**Context:** A support system wants to send entire tickets containing emails, addresses, payment history, and health notes to an AI partner for summarization.

**Task:** Draft a minimal RACI, list which data can be dropped or reduced, who assesses the recipient’s role, and which conditions must finish before enabling.

*Hint:* Do not pass `SupportTicketEntity` directly; consider internal processing or stripping sensitive fields; review recipient, contract, jurisdiction, retention, and PIA/DPIA where needed.

### Exercise 4 — DSAR with a Retention Exception

**Context:** A customer requests account deletion; one invoice must be kept under a verified obligation, while newsletter data is no longer needed. The email vendor has not confirmed deletion.

**Task:** Assign responsibilities per dataset, and explain why `COMPLETED` cannot be marked as soon as the job sending to the vendor is created.

*Hint:* Data Owner knows purposes/records; Privacy coordinates, Legal reviews exceptions, Engineering executes, Vendor tracks ACK, honest response.

### Exercise 5 — DPO and Conflict of Interest

**Context:** A company plans to appoint the person deciding all marketing purposes to also hold the DPO role, and asks them to sign off that their own collection is fully compliant.

**Task:** Explain potential conflicts, distinguish DPO from Privacy Owner, and propose a decision and oversight structure.

*Hint:* Roles and independence rules depend on applicable law; do not assume all dual-hatting is banned, nor allow one person to self-oversee conflicted decisions under statutory conditions.

### Exercise 6 — Departing Owner and Vendor Jurisdiction Shift

**Context:** The Data Owner of `customer_contact` resigns just as the CRM vendor moves storage locations and adds a subprocessor.

**Task:** Propose a handover plan, interim accountable party, change checklist, and privacy review triggers.

*Hint:* Assignment register, effective date, access permissions, approver, recipient location, transfer conditions, notice, retention, and fallback if owner is missing.

### Exercise 7 — Leaderboard for Young Learners

**Context:** A learning platform makes scores, nicknames, and classes public by default. Product wants engagement, Data Owner wants easy score comparison, Privacy Owner worries about harm to students.

**Task:** Write a risk statement, a less intrusive alternative, a RACI, and at least five test criteria.

*Hint:* Public-by-default, linking nicknames to real people, class-scoped viewers, age, API/search, cache, rights, and opt-out of sharing.

### Exercise 8 — Proving Governance Works

**Context:** A dashboard reports every dataset has a Data Owner, yet API logs show data absent from the notice being sent via an SDK; several DSARs have waited weeks for a vendor.

**Task:** Explain why owner coverage metrics are insufficient; propose additional metrics, evidence to collect, and who is accountable for remediation.

*Hint:* Reconcile network traffic against processing/sharing registers, verify active owners, notices, data minimization, SDK gates, DSAR statuses, and control evidence.

### Exercise 9 — Designing a Model for a Small Startup

**Context:** A team has one Product Lead, two engineers, one operations person, and no dedicated Privacy department. The product processes emails, learning progress, and device logs.

**Task:** Design a minimal role model without dropping controls; identify decisions requiring external reviewers or escalation when risk is high.

*Hint:* One person can hold multiple duties while keeping roles distinct on records; check conflicts and DPO requirements under applicable law, use review templates and mandatory checkpoints.

## 28. Privacy Owner and Data Owner Implementation Checklist

- [ ] Every personal data domain/dataset has an **assigned, active Data Owner who understands their responsibilities**.
- [ ] Every processing activity has a clear **Processing Owner** and Privacy review focal point.
- [ ] Internal definitions exist for Privacy Owner/Data Owner, decision rights, scope, and escalation paths.
- [ ] Internal owners are clearly distinguished from controller/processor/DPO under actually applicable law.
- [ ] A DPO is not tasked with self-deciding and self-overseeing purposes when that creates a statutory conflict.
- [ ] RACI specifies A/R/C/I for purpose, fields, notice, sharing, retention, rights, incidents, and risk.
- [ ] A data inventory/catalog exists by domain, field, data subject groups, and copies.
- [ ] Every processing activity has a purpose, reviewed basis/conditions, and accountable owner.
- [ ] Purpose-to-field mapping exists to prevent excess collection or cross-purpose reuse.
- [ ] Privacy Owner and Data Owner jointly review changes to purpose, fields, SDKs, recipients, and retention.
- [ ] Privacy notices/choices are updated when needed and match real processing flows.
- [ ] Access permissions by duty, object, tenant, field, and duration are verified by Engineering/Security.
- [ ] APIs/DTOs, queues, logs, analytics, SDKs, archives, backups, and vendors have specific owners and limits.
- [ ] Retention schedules have Data Owners for business need, Records/Legal verifying exceptions, and Custodians executing.
- [ ] DSARs have an intake point, data owners per dataset, recipient workflows, and honest statuses.
- [ ] Privacy risk register has risk owners, control owners, evidence, residual risks, and review triggers.
- [ ] PIA/DPIA screening or equivalent assessment exists per law/risk level where applicable.
- [ ] Vendor sharing has accountable persons for contracts, onward transfers, retention/deletion, and rights.
- [ ] Requesters cannot self-mark `APPROVED` outside workflow and authority.
- [ ] On disagreement, decisions are documented; mandatory obligations are not overridden by risk acceptance.
- [ ] Handover processes exist when owners change, revoking old access and preserving continuity.
- [ ] Practical tests exist: exact-field responses, object authorization, SDK network, consent, retention, DSAR, restore.
- [ ] KPIs reflect **operational outcomes**, not merely the percentage of tables with an owner name.
- [ ] Governance records themselves are access-controlled, minimized, and retained for appropriate periods.

## 29. Summary

1. **Data Owner** holds business accountability for a dataset/domain: purpose, necessity, quality, access needs, recipients, and lifecycle within assigned scope.
2. **Privacy Owner** is accountable for the privacy program/controls: principles, risk, transparency, rights, and coordinating reviews; does not replace Data Owners or Engineering.
3. **Internal owners do not equal statutory controller/processor/DPO.** Obligations of the organization holding legal roles do not vanish upon appointing an individual.
4. **Decisions require authority and evidence.** A person’s name, a YAML `APPROVED` flag, or a ticked checklist does not prove valid basis and controls.
5. **RACI binds accountability to executors and decision-makers**, with consultation and escalation mechanisms when disagreements arise.
6. **Privacy by Design requires both roles collaborating across the lifecycle**: minimal collection, proper purpose, bounded sharing, proper retention/deletion, and executing subject rights.
7. **Good governance must function when systems change**: adding SDKs/vendors, changing purposes, staff turnover, incidents, or rights requests; not just one-time assignment.

> **Most important code review and design review question:** “For *this data field* and *this purpose*, who can explain why processing is needed, who confirms privacy limits, who holds approval authority, who enforces it in code, who verifies the outcome — and when any of those people leaves their role, how does the system still preserve accountability?”

# Identifying Recipients and Receiving Purposes

> **Chapter:** Data Sharing and Disclosure  
> **Scope:** Accurately identifying the individuals, teams, systems, and organizations that can receive or access personal data; precisely describing **which data they receive, for what purpose, in what role, how far they may reuse it, and when they must stop**. This lesson connects sharing governance with Privacy by Design/Default, purpose limitation, minimization, transparency, data subject rights, retention, deletion, and privacy impact assessments.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish the **disclosing party**, **recipient**, **categories of recipients**, internally authorized personnel, **processors acting on instructions**, parties independently determining purposes, and onward processors, according to context and applicable law.
2. Build an **actual recipient map**, covering APIs, SDKs, SaaS, cloud services, subcontractors, authorized employees, analytics partners, and public Internet disclosure.
3. Fully answer for each sharing flow: **who receives, from whom, what data, about whom, for what purpose, on what basis/conditions, how it is reused, how long it is kept, and how rights are handled**.
4. Distinguish **the disclosing party's purpose** from **the recipient's actual purpose**, detecting cases where a recipient uses data for its own out-of-scope purposes.
5. Apply **data minimization** per recipient and use case: fields, records, timing, frequency, and duration.
6. Design a **recipient register, data-flow map, sharing agreement, field-level data contract**, and approval/change mechanisms.
7. Explain the relationship between **privacy notices, choice/consent where required, legal roles, risk assessments, data transfers, and data subject rights**.
8. Build illustrative controls using YAML, PostgreSQL, Java 17/Spring Boot, DTOs, recipient allowlists, and tests for payload changes.
9. Identify and handle **onward transfers**, subcontractors, vendor drift, SDK data leaks, misdirected sends, accidental publication, and data deletion at recipients.
10. Plan verification using technical evidence that **data went to the right place, for the right purpose, and within the right limits**, rather than relying solely on contracts or checkboxes.

## 1. Opening Scenario: "Who Is This Data Being Sent To?"

A learning platform holds learner profiles, emails, progress, quiz results, and login logs. The product uses:

- An email provider to send verification codes and service notifications.
- An analytics platform to measure lesson completion rates.
- Cloud infrastructure to store databases, backups, and run operations.
- A support team to resolve tickets.
- An engagement-tracking SDK on the website.
- An AI partner proposing to receive full learning history to "improve recommendations."

When asked "Who receives learner data?", the project team answers: "Only the email provider." Yet in reality, the SDK may already be transmitting events containing learner IDs, the analytics platform receives detailed data, the support vendor has session-based access, and the backup service processes copies.

This is a **data-map gap**. Even when individual parties have contracts, an inaccurate answer makes it difficult for the organization to account for purposes, notices, recipient limits, retention, and learner rights.

**Core principle:**

> Do not ask only "Is data being shared?". Ask **"Which parties can receive or access which data, at what point, for what purpose, in what role, and what actually happened?"**

### 1.1. "Receiving" Is Not Just a CSV Sent by Email

A party can access data via:

- Backend-to-backend APIs.
- SDKs running directly from browsers or mobile apps.
- User accounts accessing SaaS systems or databases.
- Event buses, webhooks, queues, ETL pipelines, and connectors.
- File repositories, buckets, shared URLs, or reports with public links.
- Remote technical support sessions or screen sharing.
- Backups, monitoring systems, tracing, and logs.
- AI tools receiving prompts, files, embeddings, or training datasets.
- Onward processors engaged by the primary vendor.

Therefore, **a recipient inventory must be based on data flows**, not merely a list of "companies that procurement remembers."

## 2. Definitions: Disclosure, Sharing, Access, and Recipient

**Disclosure** in this lesson refers to the act of making personal data provided, visible, or accessible to a person/party outside the scope under examination. **Data sharing** typically emphasizes exchanging or granting access within a specific collaborative relationship or workflow.

A **recipient** in technical governance is a person, system, or organization that actually receives data, is granted access, or can use data in a defined flow.

**Legal terminology warning:** Laws may define "recipient", "third party", "controller", "processor", or "transfer" differently. For example, under the GDPR framework, `recipient` has a specific definition that is not simply synonymous with "third party", and does not mean every authorized employee is a separate legal third party. This lesson uses an **operational recipient map** so real flows are not missed; when preparing legal documentation, use the **definitions of applicable law** rather than turning technical labels into legal conclusions.

### 2.1. Recipients Can Be Known at Multiple Levels

| Level | Example | Why It Still Needs Recording |
| --- | --- | --- |
| Direct receiving organization | Transactional email company | Determine roles, contracts, and purposes |
| Internal team | Support agents assigned to a ticket | Limit access by task and data |
| Internal system | Reporting Worker consuming events | Control purpose and fields during downstream processing |
| Infrastructure provider | Cloud storage/backup | Review role, access capability, processing region, subprocessors |
| Subcontractor | Delivery sub-provider used by email vendor | Control onward processing/sharing |
| Destination SDK or API | Partner analytics endpoint | May receive data before the backend |
| Public audience | Anyone accessing a public URL | Completely different risk from a defined recipient list |
| Unintended recipient | Person receiving a misdirected email/file | May be an incident requiring response, not an authorized flow |

**Do not call everything a "third party"**, as doing so obscures distinctions between members of the same organization, separate legal entities, processors, and independent controllers.

### 2.2. Distinguish Potential Access Capability from Actual Receipt

A cloud provider may have operational capabilities over infrastructure without being permitted to read or use customer content for its own purposes. An inventory must distinguish:

- Data is **stored or processed** on systems provided by that party.
- Does that party have **potential technical access** to plaintext, or only process encrypted data?
- Is access **restricted by contract/procedure**, logged, and monitored?
- Was data **actually accessed or transmitted** via a specific event?

Do not use "runs on cloud" to claim a vendor has read every record; nor use "encrypted" to skip analyzing flows, roles, and obligations.

## 3. Recipient Differs from Receiving Purpose

This is the central focus of the lesson.

**Recipient** answers: "Who is granted access to or receipt of the data?"

**Receiving purpose** answers: "For **what specific activity** does that party receive the data, serving whom and producing what outcome?"

Both questions must be linked for **each flow**, rather than recording just a vendor name and a generic purpose like "service."

### 3.1. Example: Same Email, Multiple Recipients

| Recipient | Receiving Purpose Under Review | May Need | Not Automatically Permitted |
| --- | --- | --- | --- |
| Ticket Email Provider | Deliver ticket for valid registration | Destination email, ticket code, event info | Using email for its own advertising |
| SMS Provider | Send reminders when feature/conditions apply | SMS number, message, send schedule | Receiving full learning history |
| Support Agent | Resolve assigned ticket | Status and error-related data | Looking up all profiles out of curiosity |
| Reporting Service | Course completion rate statistics | Course ID, date, count | Pulling emails if only aggregates are needed |
| AI Recommendation Vendor | Conditions not yet established | Only after review; consider low-identifiability data | Self-training on full profiles just because "there is an API" |
| Public Audience | Display user-chosen leaderboard under valid conditions | Minimal display name if basis exists | Auto-publishing every learner's email/scores |

If an email vendor needs an email address to deliver a ticket, that **does not grant the vendor its own marketing purpose**. If the organization wants a partner to use data for an independent purpose, the **role, lawful basis, notice, rights, contract, and limits** of that activity must be assessed.

### 3.2. Sender and Recipient Purposes Must Match or Be Assessed Separately

The disclosing party's purpose may be `deliver_registered_ticket`. The sender engages a vendor to **perform part of the workflow on its behalf**. However, if the vendor also uses emails to build advertising profiles for itself, **another purpose** has emerged.

Records should clarify:

- `sender_purpose`: why the organization transfers the data.
- `recipient_processing_purpose`: what the recipient is authorized to process to perform the task.
- `recipient_independent_purpose`: whether the recipient intends to use data for itself, and which conditions apply.
- `onward_recipients`: whether the recipient uses subcontractors or transfers onward.

**Never assume two purposes are identical just because both parties say "improving service quality."**

## 4. Distinguishing Legal Roles: Controller, Processor, and Other Recipients

Commercial labels such as "vendor", "partner", "affiliate", or "platform" **do not determine legal roles**.

Under frameworks like the GDPR:

- **Controller** determines the purposes and means of processing per applicable definitions.
- **Processor** processes data on behalf of the controller within the scope of the relationship and instructions.
- **Joint controllers** may exist when parties jointly determine relevant elements under the law.
- **Subprocessor** is an onward processor engaged by a processor within permitted bounds.
- One party may hold **different roles across different activities**.

**In Vietnam and other jurisdictions**, terms, definitions, and legal obligations may differ and evolve over time. Determine the law applicable to **the activity, organization, data categories, subject groups, and jurisdiction**; do not mechanically apply every GDPR requirement to Vietnamese systems.

### 4.1. Table for Avoiding False Inferences

| Scenario | Conclusion Not to Rush To |
| --- | --- |
| Company hires an email provider | "Vendor" does not prove processor status for every purpose |
| Two companies co-develop a product sharing data | Having two companies does not automatically establish joint controllership |
| A corporate group has multiple subsidiaries | Shared branding does not automatically allow transfers between legal entities |
| Support staff accesses a profile | Internal access does not turn an employee into an independent controller by label |
| Cloud vendor stores encrypted copies | Do not assume the vendor has rights to use plaintext for its own purposes |
| Partner claims data is "anonymous" | Does not prove data can no longer be linked to individuals |
| DPO receives privacy reports | DPO does not become the decision-maker for all processing purposes |

### 4.2. Why Accurate Classification Matters

Actual roles affect requirements around **processing instructions, contracts, transparency, rights, liability, further use, and data transfers**. Yet a classification table cannot replace legal and technical review.

A processor may need permissions to execute operations to deliver a service; those permissions do not mean building its own advertising product from the data. A party determining an independent purpose must be assessed as a separate activity, not simply appended to a processor list.

## 5. Nine-Question Model to Identify a Recipient

Before each sharing flow, ask:

1. **Who receives?** Legal entity name, service/endpoint, user group, and actual subprocessors.
2. **From whom?** Organization, system, data owner, and source processing activity.
3. **Which data?** Fields, granularity, inferred data types, records, frequency, subject set.
4. **For what purpose?** Disclosing party's purpose, **recipient's purpose**, and output products.
5. **Under what conditions?** Lawful basis/legal conditions, contract, notice, choice/consent where required.
6. **In what role?** Legal classification and authority based on actual processing.
7. **Where?** Country, storage region, remote access locations, where subcontractors operate.
8. **How long and onward sharing?** Retention, deletion/return, onward transfers, backups.
9. **What evidence?** Approval, data contract, version, outbound tests, rights-handling ACKs, and audits.

You do not need to repeat all nine questions on every HTTP request. Maintain a **recipient/processing register** and policies for systems to reference. However, approving a vendor name is meaningful only within a **specific scope**; that vendor may receive different datasets for multiple independent purposes.

## 6. Drawing Data Flows to Uncover Hidden Recipients

```mermaid
flowchart TD
    STUDENT[Learner] --> WEB[Web / Mobile]
    WEB --> API[Learning Backend]
    WEB -.-> SDK[Analytics SDK / Endpoint]
    API --> DB[(Profile + Progress DB)]
    API --> EMAIL[Transactional Email Vendor]
    API --> BUS[Event Bus / Queue]
    BUS --> REPORT[Internal Reporting]
    BUS --> AI{AI use case approved?}
    AI -->|Not yet| STOP[Do not export data]
    AI -->|Conditions met| MODEL[Approved Model Recipient]
    DB --> BACKUP[(Backup / Cloud Infrastructure)]
    EMAIL --> SUB[Email Subprocessor if any]
    API --> SUPPORT[Ticket-scoped Support Access]
    DB --> RIGHTS[DSAR / Retention / Erasure]
    REG[Recipient + Purpose Register] -.-> API
    REG -.-> WEB
    REG -.-> EMAIL
    REG -.-> REPORT
    REG -.-> MODEL
    REG -.-> RIGHTS
```

The diagram shows that data can flow **directly from client to SDK**, bypassing the backend. If a team only reads controller source code, they can miss a recipient receiving `device_id`, URLs, hashed emails, or learner-linked events.

### 6.1. Practical Inventory Methods

- **Application:** outbound endpoints, webhooks, file exports, shared links, OAuth integrations.
- **Client:** SDKs, cookies, pixels, mobile permissions, and network requests.
- **Infrastructure:** cloud accounts, storage, backups, monitoring/APM, log collectors.
- **Data platform:** ETL, warehouses, notebooks, BI, materialized views, data clean rooms.
- **Human access:** employees/contractors, support tickets, admin privileges, and remote sessions.
- **Vendor relationships:** contracts, subprocessor lists, processing regions, onward transfers.
- **Identity/access:** service accounts, token scopes, ACLs, links, public bucket permissions.

**Do not equate inventorying with authorization.** The primary purpose of inventorying is discovering **system reality**, including unapproved flows. Only afterward do you classify, block, or remediate.

## 7. Recipient Register: Each Record Describes a Specific Receiving Activity

A list like "Cloud A, Vendor B, Vendor C" is insufficient. Link recipients to **activities, purposes, fields, and permissions**.

### 7.1. Recommended Metadata

| Field | Question Answered |
| --- | --- |
| `sharing_activity_id` | Stable identifier for the sharing flow |
| `sender_processing_activity_id` | Source processing activity |
| `sender_purpose_id` | Why the organization supplies the data |
| `recipient_id` / legal entity | Which party directly receives |
| `recipient_system` / endpoint | Which system or service the data reaches |
| `recipient_role_review_ref` | Reviewed legal role classification |
| `recipient_purpose_id` | What the recipient processes data for |
| `independent_use_allowed` | Whether an independent purpose has been reviewed |
| `data_subject_groups` | Groups of individuals whose data is shared |
| `field_allowlist` | Exact data categories/fields |
| `record_scope` | Tenant, order, class, ticket, or filter condition |
| `operation` | Send, read access, sync, export, publish |
| `lawful_condition_review_ref` | Reference to verified conditions |
| `notice_ref` / `choice_rule` | Transparency and choice if required |
| `agreement_ref` | Reviewed agreement/contract/addendum |
| `onward_recipient_refs` | Onward processors and corresponding purposes |
| `processing_locations` | Storage/processing regions and remote access permissions |
| `retention_policy_ref` | Duration/criteria for ending use |
| `rights_workflow_ref` | Mechanism for rectification/erasure/restriction/rights response |
| `risk_review_ref` | Screening, PIA/DPIA where relevant |
| `owner`, `approver`, `status` | Accountability, effective period, and decision |
| `last_verified_at` / `review_trigger` | When actual reconciliation occurred |

**A record with a `recipient_id` does not prove data has not moved to another recipient.** The registry must be **reconciled** against networks, data pipelines, logs, contracts, and runtime configurations.

### 7.2. When to Use Recipient Categories

For user-facing communications, some laws allow or require providing **recipients or categories of recipients** depending on circumstances. For internal governance, know **specific recipients** well enough to locate data and fulfill obligations.

For example, "infrastructure providers" may help explain service categories, yet is insufficient to determine who must receive an erasure request or where data sits. Verify notice methods and required specificity under applicable law; **do not use vague categories to hide high-risk flows**.

## 8. Case Study: Learning Platform and Five Recipients

Suppose the system holds `learner_id`, email, courses, progress, grades, session logs, and support notes. An initial analysis table:

| Recipient | Specific Receiving Purpose | Fields/Granularity to Review | Sample Status |
| --- | --- | --- | --- |
| Email Sender | Send account activation email | Email, short-lived token/protected link | Need to verify vendor scope and conditions |
| Assigned Support | Handle assigned ticket | Status and error-related support data | Only during task duration |
| Course Reporting | Completions per course/week | Course ID, week, count | Prefer aggregates, no emails |
| Analytics SDK | Measure engagement via approved events | Minimal events, no persistent tracking ID | Review SDK/network and conditions where needed |
| AI Recommendation Vendor | Recommend learning content | Must define purpose and low-data options | **REVIEW_REQUIRED**, do not send full history yet |

From this table, the team can make three practical decisions:

1. **Do not pass raw entities** to Email Sender; build a dedicated payload.
2. **Separate reporting dashboards** from identified stores; use aggregated data if sufficient.
3. **Do not enable AI export** until recipient role, needed data, legal conditions, risks, and retention are determined.

### 8.1. One Vendor, Multiple Purposes

The same cloud provider may operate email, analytics, and storage. Do not merge them into a single `recipient=cloud-vendor, purpose=all` flow.

Each service may have **different inputs, copies, subcontractors, durations, and conditions**. Separate use cases by activity, not merely by legal entity.

## 9. Data Minimization by Recipient

To decide whether a field can go to a recipient, ask:

- Does the recipient **genuinely need** that field to complete the assigned task?
- Can a token/reference ID replace email, ID number, address, or full name?
- Can **aggregated information** be supplied instead of individual profiles?
- Can data be fetched for a **specific order/class/ticket** rather than everyone's list?
- Does the recipient need **continuous** access or only at the time of action?
- Can computation be brought **to the data** instead of sending raw data out?
- Does the data include sensitive inferred fields or third-party information?
- If given extra data, will the party create copies/logs/model training sets?

### 9.1. Example Data Contracts by Purpose

| Purpose | Recipient | Fields Considered | Fields Not Automatically Needed |
| --- | --- | --- | --- |
| Send e-ticket | Transactional Sender | `attendeeEmail`, `ticketRef`, `eventName` | `phone`, `birthDate`, `homeAddress`, `healthNote` |
| Deliver physical ticket | Order-specific Carrier | `recipientName`, `postalAddress`, `shipmentRef` | Buyer's entire event history |
| Opted-in SMS reminder | SMS Gateway | `phone`, required message and schedule | Grades, unrelated transactions |
| Weekly report | Internal Reporting | `courseId`, `week`, `completionCount` | Emails, individual learner IDs if unneeded |
| Order support | Assigned Support | Status, minimal error details | Sensitive data outside the ticket |

**Do not infer legal outcomes from sample tables.** Fields genuinely needed in a specialized sector may differ. However, every shared field requires a **specific justification**, not "the provider wants extra fields for convenience."

### 9.2. HTTPS Does Not Replace Choosing the Right Fields

A TLS connection protects data in transit. If the payload contains unnecessary, excessive, or misdirected fields, sharing still carries privacy risk. Control **both destination and content**, not just transport encryption.

## 10. Privacy Notices, Lawful Basis, and Choices

**Transparent notices** must reflect actual data usage/sharing under applicable law. Yet a sentence in a notice does not automatically grant permission to share with every party.

Distinguish:

- **Purpose:** why data is provided and processed.
- **Lawful basis/legal conditions:** conditions that must be met for the activity.
- **Notice:** content and explanation provided to data subjects.
- **Consent/choice:** when required by the activity, state must be valid, properly scoped, and withdrawable/adjustable per rules.
- **Data contract:** limits on recipients, fields, reuse rights, and duration.
- **Technical controls:** ensuring actual flows do not exceed defined limits.

### 10.1. One Checkbox Does Not Authorize Every Recipient

Suppose the interface has `acceptPrivacyPolicy=true`. This value does not clarify:

- Which advertising purposes the user consented to, if consent is required?
- Which vendors or categories will receive the data?
- Whether vendors may use data for their own purposes?
- Whether the user withdrew their choice prior to dispatch?
- Whether data is used in other countries/jurisdictions?

Do not substitute a generic boolean for per-purpose analysis. **Not every activity requires consent**; some activities are evaluated under other bases. Yet if a purpose requires consent, verify **exact subject, purpose, scope, validity, and evidence** where relevant.

### 10.2. Notices Must Match Network Behavior

If a notice only describes sending tickets via an email provider, yet the page loads an SDK collecting behavioral events before required conditions are met, that is a **mismatch between documentation and behavior**. The fix is not merely editing text; examine already-executed flows, processing conditions, impact, and SDK configuration.

## 11. Vendors and Onward Processors: Inspecting the Data Receipt Chain

A recipient may engage other parties to store, route mail, analyze, or support. **Onward transfer/onward processing** sends data further than the direct recipient.

Example:

```text
Learning Platform
    -> Transactional Email Provider
         -> Email Delivery Subprocessor
         -> Security/Monitoring Provider
    -> Analytics Provider
         -> Data Storage Subprocessor
```

These branches are an **illustrative model**; do not assume every vendor uses these exact subprocessor types. Organizations must obtain real information from vendors and verify onward-use rights, locations, and change mechanisms.

### 11.1. Due Diligence Questions

1. What specific data does the vendor receive, and how?
2. Do they process **strictly on instructions** or have independent purposes?
3. Which tasks, operations, and outputs fall within service scope?
4. Is data used for product analytics, advertising, or training their own models?
5. Which **subprocessors** are involved, in what jurisdictions, and how are changes handled?
6. Which vendor staff groups have viewing access? Is there JIT/break-glass?
7. Does data enter logs, support tickets, backups, and monitoring systems?
8. How long is data retained, and how is it deleted/returned upon termination?
9. When users request rectification/deletion or restriction, how does the vendor assist?
10. Are there incident reporting, change notifications, and appropriate verification evidence?
11. Are there legal conditions on data transfers or specific data categories?
12. Who internally is accountable for tracking vendors and contract changes?

An NDA or security certification **does not answer all questions about receiving purposes**. Security reduces unauthorized access risk, whereas privacy also addresses **proper purpose usage, valid recipients, transparency, rights, and retention**.

### 11.2. Contracts Must Be Operational

Depending on law and roles, agreements may need to specify:

- Processing scope and receiving purpose.
- Data categories, subject groups, and operations.
- Instructions, reuse restrictions, and authorized accessors.
- Required security/organizational measures.
- Subcontractors, change rights, and related requirements.
- Support for subject rights, incident handling, and inspection requests.
- Processing jurisdictions and data transfer conditions if applicable.
- Retention, deletion/return, and backup handling upon termination.
- Contact channels, liability, and evidence.

Do not copy a template contract and assume all legal clauses suffice. **Legal/Privacy/Vendor Owners must review per activity and applicable law**.

## 12. Cross-Border Data Transfers and Remote Access

A recipient may host servers in one country while support staff access them from another; or data may be stored in one region while backups/monitoring use another.

The recipient map should record:

- Verified storage and processing regions/countries.
- Locations with administrative or remote support access.
- Relevant subprocessors and onward transfer routes.
- Data categories and number of subjects crossing boundaries.
- Legal conditions, assessments/safeguards required.
- Rights to stop/relocate/terminate processing, if genuinely provided.
- Review triggers when processing locations or laws change.

**Do not assert by default** that hosting in a specific cloud region meets all transfer obligations, or that remote access from abroad always carries the same legal classification. Verify definitions and conditions under **the law applicable at the time of execution**.

### 12.1. Processing Region Is Not Just a Config Setting

If `region=ap-southeast-X` is set in YAML, yet an SDK still sends events directly to a different endpoint, conclusions based solely on config files are unreliable. Reconcile against network traffic, contracts, vendor documentation, and runtime behavior within authorized scope.

## 13. Internal Sharing vs. Sharing Between Legal Entities

Marketing and Support teams sharing a CRM may belong to the same legal entity; two subsidiaries in the same corporate group are separate legal entities. A multi-tenant platform may serve many independent organizations.

**Never use "internal" as blanket permission to use data for any purpose.**

- Employees view data only with appropriate **duties, roles, relationships, and resource scopes**.
- Internal analytics must still satisfy purpose limitation and data minimization.
- Transfers between subsidiaries require reviewing legal roles and actual activities.
- Tenant A admins do not automatically gain access to Tenant B data.
- Sharing a data warehouse does not automatically merge distinct purposes.

### 13.1. Scoping Internal Recipients

For each internal receiving group, define:

```text
team + task/purpose + resource/tenant + allowed_fields
+ operation + expiry + approval
```

For example, a Support agent assigned a ticket only needs account status and relevant login errors. They do not need full learning history for every request. Expire access when the ticket closes or ownership changes.

## 14. When Data Is Published: Recipients Cannot Be Pre-Identified

"Public sharing" differs fundamentally from sending to a known vendor.

Examples:

- Public learner leaderboard.
- CSV file placed in a publicly readable bucket.
- Unauthenticated report link.
- Sharing a dashboard screenshot containing emails in a community channel.
- Website allowing search engines to index user information.

In these cases, recipients can be an **uncontrolled set**, and data can be copied or archived beyond retraction.

### 14.1. Publication Check Questions

1. Is publication **genuinely necessary** for the defined purpose?
2. Can sharing be restricted to a group, class, or tenant?
3. Are real identities, emails, and detailed scores needed, or just nicknames/aggregates?
4. Have users been informed and given appropriate choices/controls?
5. Are children, vulnerable groups, or sensitive fields involved?
6. Do URL previews, search caches, screenshots, and CDNs create copies?
7. When users request stopping publication or rectifying data, within what scope can the system act?
8. Is a PIA/DPIA or special review required under law/risk?

**An unguessable URL is not a sufficient authorization control** for sensitive personal data. And "already public once" does not automatically permit others to scrape data in bulk or reuse it for new purposes.

## 15. Sensitive Data, Children, and Inference

A recipient needing only **one attribute** can still cause major privacy harm if that attribute is sensitive or capable of driving adverse decisions.

Examples:

- Sending detailed grades and real names of students to an ad partner.
- Passing health details to an analytics tool that does not need that content.
- Sending ID document photos via webhook just to check order status.
- Sharing embeddings linkable to an individual while calling them "anonymous."
- Publishing statistics on very small groups where readers can deduce individuals.

### 15.1. Additional Checks

- Does data belong to special/sensitive categories under applicable law?
- Does the recipient need details, or can it receive a **pass/fail signal**?
- Are minors or vulnerable groups involved?
- Can the recipient combine the data with other datasets to infer private attributes?
- Is there risk of profiling, surveillance, discrimination, identity theft, or physical harm?
- Can processing occur at source or use aggregates instead of sharing personal data?
- Is a PIA/DPIA and specialist review needed before opening the flow?

**Do not treat hashes, UUIDs, pseudonyms, or vectors as anonymous merely because the name column was removed.** Assess linkability and re-identification within the recipient's context.

## 16. Sharing with AI and Provider Data-Use Purposes

An AI tool may receive information via prompts, uploads, APIs, or training pipelines. "Internal AI use" can still constitute **sharing with an external recipient** if data passes through another organization's service.

### 16.1. Separate at Least Three Purposes

1. **On-demand inference:** generating a response or summary from specific input.
2. **Service monitoring/anti-abuse and operations:** activities with separate scope and retention.
3. **Model training/improvement for the provider or others:** may be an independent purpose requiring separate evaluation.

Do not assume a recipient uses data "for inference only" from a product label or because they offer a `no training` setting. Check terms of service, account settings, vendor agreements, logs, and actual subprocessors.

### 16.2. Support Ticket Data Example

A ticket contains email, order ID, health notes, and private exchanges. Summarizing support issues **does not automatically require** all fields.

Minimization options:

- Strip unrelated details and isolate text needing summarization.
- Use reference IDs or synthetic data for testing.
- Prefer processing in governed environments when requirements are met.
- Constrain models/vendors by purpose, fields, retention, and permissions.
- Never feed outputs/inferences automatically into ad systems.
- Assess quality, bias, and consequences for individuals if outputs affect decisions.

A confidentiality agreement **does not replace lawful basis, transparency, or receiving-purpose requirements**.

## 17. Illustrative YAML for an Unapproved Sharing Flow

```yaml
sharing_activity_id: learning-ticket-email
sender_processing_activity_id: deliver_registered_ticket
sender_purpose_id: send_event_ticket_to_attendee
sender_data_owner: event-operations-owner
privacy_owner: privacy-program-owner
technical_custodian: event-platform
recipient:
  id: transactional-email-provider
  legal_entity_ref: PENDING_VENDOR_VERIFICATION
  service: ticket-email-api
  role_review_ref: PENDING_LEGAL_ROLE_REVIEW
  permitted_purpose: send_transactional_ticket
  independent_use_allowed: false
data_subject_groups:
  - registered_event_attendees
field_allowlist:
  - attendee_email
  - ticket_reference
  - event_title
record_scope: current_authorized_registration_only
operation: SEND
onward_recipients: PENDING_SUBPROCESSOR_VERIFICATION
processing_locations: PENDING_LOCATION_REVIEW
lawful_condition_review_ref: PENDING_LEGAL_REVIEW
privacy_notice_ref: PENDING_NOTICE_VERIFICATION
choice_rule: evaluated_under_applicable_basis
agreement_ref: PENDING_SIGNED_AGREEMENT
retention_ref: PENDING_RETENTION_REVIEW
rights_workflow_ref: event-attendee-rights
risk_screening_ref: PENDING_SCREENING
approval_state: DRAFT
effective_from: null
review_triggers:
  - recipient_changed
  - new_data_field
  - new_purpose
  - new_subprocessor
  - processing_location_changed
  - retention_changed
```

**Meaning:** `DRAFT` and `PENDING` values indicate missing information. This is an **unapproved instructional structure**; never treat the file's existence as proof the flow is allowed to run.

Production requires a trusted registry, versioning, authorized approvers, edit access controls, and runtime condition verification.

## 18. Per-Recipient Data Contracts and Policy Enforcement

A data contract should specify **exactly what is sent**, not just "can access user data."

Example:

```text
Sharing Activity: deliver_registered_ticket
Recipient: approved transactional sender
Operation: SEND
Purpose: send ticket for a specific authorized registration
Allowed fields: attendeeEmail, ticketReference, eventTitle
Forbidden by default: phone, birthDate, paymentData,
                      learningProgress, internalNotes
Subject scope: current registered attendee only
Payload size: one delivery task, no bulk export
Condition: approved policy/recipient, lawful review,
           applicable choice checks, valid task
Retention: per reviewed agreement and schedule
Re-use: no independent marketing/model training under this grant
```

This is an example policy model, **not a conclusion** that every ticket-delivery email must use one type of basis or that all vendors share identical obligations.

### 18.1. Deny-by-Default for New Recipients

If an endpoint is unrecognized or lacks an approved policy, treat it as **`REVIEW_REQUIRED`** and do not send personal data in the new flow.

However, distinguish activities with independent bases and obligations; an issue with marketing consent should not automatically disable legitimate transactional emails if that activity is permitted under its own conditions.

### 18.2. Do Not Use Client-Supplied Dynamic Destinations

This is a dangerous design:

```json
{
  "recipientUrl": "https://unreviewed.example.test/collect",
  "purpose": "service",
  "includeAllFields": true
}
```

Do not let clients freely dictate personal data destinations or use `purpose=service` to bypass restrictions. Destinations must come from a **server-side approved recipient registry/policy**, paired with anti-SSRF measures, hostname allowlists, service authentication, and network egress controls where appropriate.

## 19. Java 17/Spring Boot: Controlling Recipients and Fields Before Sending

The examples below are **architectural slices**, not a complete buildable project. Repositories, policy catalogs, identity, transport, exceptions, and legal verification integrations must be defined by the real system.

### 19.1. Typed Payload Instead of Full Entity

```java
import java.util.UUID;

public record TicketDeliveryPayload(
    String attendeeEmail,
    UUID ticketReference,
    String eventTitle
) {}
```

Do not pass full `CustomerEntity` or `RegistrationEntity` objects to a vendor hoping the vendor will strip unneeded fields.

### 19.2. Dispatch Decision Model

```java
import java.util.Set;

public enum DisclosureDecision {
    PERMIT, DENY, REVIEW_REQUIRED
}

public record DisclosureRequest(
    String sharingActivityId,
    String senderServiceId,
    String recipientId,
    String purposeId,
    String resourceReference,
    Set<String> fields
) {}

public record DisclosureResult(
    DisclosureDecision decision,
    String policyVersion,
    String reasonCode
) {}
```

A `DisclosureRequest` should contain only metadata needed for the decision, not an entire personal profile. References within the request may still constitute personal data and require protection.

### 19.3. Policy Permits Only When Scope Matches

```java
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public class DisclosurePolicyService {

    private final ApprovedSharingPolicyRepository policies;
    private final ScopedResourceAccess resourceAccess;

    public DisclosurePolicyService(
            ApprovedSharingPolicyRepository policies,
            ScopedResourceAccess resourceAccess) {
        this.policies = policies;
        this.resourceAccess = resourceAccess;
    }

    public DisclosureResult evaluate(DisclosureRequest req) {
        if (req == null
                || req.sharingActivityId() == null
                || req.senderServiceId() == null
                || req.recipientId() == null
                || req.purposeId() == null
                || req.fields() == null) {
            return deny("INVALID_CONTEXT");
        }

        var policy = policies.findActiveApproved(
            req.sharingActivityId()).orElse(null);

        if (policy == null) {
            return new DisclosureResult(
                DisclosureDecision.REVIEW_REQUIRED,
                "none", "NO_APPROVED_SHARING_ACTIVITY");
        }

        if (!policy.senderAllowed(req.senderServiceId())
                || !policy.recipientAllowed(req.recipientId())
                || !policy.purposeAllowed(req.purposeId())
                || !policy.allowedFields().containsAll(req.fields())) {
            return deny("ACTOR_RECIPIENT_PURPOSE_OR_FIELD_OUT_OF_SCOPE");
        }

        if (!resourceAccess.canShare(
                req.senderServiceId(),
                req.resourceReference(),
                req.purposeId())) {
            return deny("RESOURCE_NOT_AUTHORIZED");
        }

        return new DisclosureResult(
            DisclosureDecision.PERMIT,
            policy.version(),
            "APPROVED_SCOPED_DISCLOSURE");
    }

    private static DisclosureResult deny(String code) {
        return new DisclosureResult(
            DisclosureDecision.DENY, "none", code);
    }
}
```

`ApprovedSharingPolicyRepository`, `ScopedResourceAccess`, and policy objects are **hypothetical interfaces/types**. This service **does not yet verify all conditions** of a production system.

Add according to context:

- Trusted source for `senderServiceId`; never accept client self-claims.
- Checks for tenant, subject, relationship, validity window, and resource status.
- Active choice/consent checks for the **exact subject and purpose where required**.
- Contract status, role, recipient endpoint, region, version, and approval expiry checks.
- Ensuring no excess data in **queries and serialization**, not just `PERMIT`.
- Request size limits, bulk operations, retries, queues, and revoked permissions.
- Egress allowlists, secrets management, TLS, and appropriate vendor authentication.
- Distinguishing `DENY` from `REVIEW_REQUIRED` per workflow, while ensuring neither **sends** data in the new flow.

### 19.4. Service Sending Typed Payload to Fixed Recipient

```java
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class TicketNotificationService {
    private final DisclosurePolicyService disclosurePolicy;
    private final TicketReader ticketReader;
    private final ApprovedTicketSender ticketSender;

    public TicketNotificationService(
            DisclosurePolicyService disclosurePolicy,
            TicketReader ticketReader,
            ApprovedTicketSender ticketSender) {
        this.disclosurePolicy = disclosurePolicy;
        this.ticketReader = ticketReader;
        this.ticketSender = ticketSender;
    }

    public void sendTicket(
            AuthenticatedService actor,
            UUID registrationId) {

        var decision = disclosurePolicy.evaluate(
            new DisclosureRequest(
                "learning-ticket-email",
                actor.serviceId(),
                "transactional-email-provider",
                "send_event_ticket_to_attendee",
                registrationId.toString(),
                Set.of(
                    "attendeeEmail",
                    "ticketReference",
                    "eventTitle")
            ));

        if (decision.decision() != DisclosureDecision.PERMIT) {
            throw new DisclosureNotAuthorizedException();
        }

        // Queries must also be scoped by permissions and purpose.
        TicketDeliveryPayload payload =
            ticketReader.readAuthorizedDeliveryPayload(
                actor, registrationId);

        // Adapter uses server-side configured approved endpoint.
        ticketSender.send(payload);
    }
}
```

`AuthenticatedService`, `TicketReader`, `ApprovedTicketSender`, and the exception are hypothetical application components. `TicketReader` must ensure it reads only **the exact registration, tenant, and three approved fields**.

**TOCTOU note:** If policies or choices change between check time and send time, the application needs mechanisms ensuring freshness/validity. For queued workers, **re-check at send-time**, not only at enqueue time. Sending and retry flows must support idempotency and prevent duplicate sends where required.

## 20. PostgreSQL: Registry for Recipients, Purposes, and Data Contracts

The example below focuses on governance metadata; do not store copies of learner data in the registry.

```sql
CREATE TABLE privacy_recipient (
    recipient_id TEXT PRIMARY KEY,
    legal_entity_reference TEXT,
    recipient_kind TEXT NOT NULL CHECK (
        recipient_kind IN (
            'INTERNAL_SERVICE', 'INTERNAL_TEAM',
            'EXTERNAL_ORGANIZATION', 'PUBLIC_DISCLOSURE'
        )
    ),
    role_review_reference TEXT,
    active BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE privacy_sharing_activity (
    sharing_activity_id TEXT PRIMARY KEY,
    sender_processing_activity_id TEXT NOT NULL,
    sender_purpose_id TEXT NOT NULL,
    recipient_id TEXT NOT NULL
        REFERENCES privacy_recipient(recipient_id),
    recipient_purpose_id TEXT NOT NULL,
    sender_data_owner TEXT NOT NULL,
    privacy_owner TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
        approval_state IN (
            'DRAFT', 'UNDER_REVIEW', 'APPROVED',
            'SUSPENDED', 'RETIRED'
        )
    ),
    legal_review_ref TEXT,
    agreement_ref TEXT,
    notice_ref TEXT,
    retention_ref TEXT,
    approved_at TIMESTAMPTZ,
    effective_until TIMESTAMPTZ
);

CREATE TABLE privacy_sharing_field (
    sharing_activity_id TEXT NOT NULL
        REFERENCES privacy_sharing_activity(sharing_activity_id),
    field_key TEXT NOT NULL,
    PRIMARY KEY (sharing_activity_id, field_key)
);
```

In production, add **recipient endpoints/certificates, tenant/record scope, operations, allowed geography, subprocessor links, choice conditions, versions, auditing, authority, source systems, and role-specific reviews**. Do not treat this illustrative schema as a complete policy.

### 20.1. Query Finding Approved Sharing Activities Missing Metadata

```sql
SELECT a.sharing_activity_id, a.recipient_id,
       a.sender_purpose_id, a.recipient_purpose_id
FROM privacy_sharing_activity a
WHERE a.approval_state = 'APPROVED'
  AND (
      a.legal_review_ref IS NULL
      OR a.agreement_ref IS NULL
      OR a.retention_ref IS NULL
      OR a.approved_at IS NULL
  );
```

The result is a **missing-metadata warning**, not an automatic finding of legal violation: agreements or documentation forms vary by role, context, and applicable law. Real registries should support **justified and reviewed non-applicability** rather than forcing one contract type onto every flow.

### 20.2. Query Detecting Disabled Recipients with Still-APPROVED Flows

```sql
SELECT a.sharing_activity_id, a.recipient_id
FROM privacy_sharing_activity a
JOIN privacy_recipient r
  ON r.recipient_id = a.recipient_id
WHERE a.approval_state = 'APPROVED'
  AND r.active = FALSE;
```

This query does not prove data is still **actively being sent**; compare against runtime, events/egress, credentials, and pipelines. If a vendor contract expires, merely setting `active=false` in a table while tokens remain valid leaves **access revocation incomplete**.

### 20.3. Checking Policy Validity

```sql
SELECT sharing_activity_id, recipient_id
FROM privacy_sharing_activity
WHERE approval_state = 'APPROVED'
  AND effective_until IS NOT NULL
  AND effective_until <= CURRENT_TIMESTAMP;
```

Runtime must read **active valid policy versions**, avoiding expired allow rules. Design safe fallbacks when registry connections fail and manage caching according to the activity's risk.

## 21. Testing Exact Recipients and Exact Fields

### 21.1. Unit Test for Unlisted Recipients

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;

class DisclosurePolicyServiceTest {

    @Test
    void missingApprovedSharingActivityDoesNotPermit() {
        var policies = mock(ApprovedSharingPolicyRepository.class);
        var resources = mock(ScopedResourceAccess.class);

        when(policies.findActiveApproved("unreviewed-ai-export"))
            .thenReturn(Optional.empty());

        var service = new DisclosurePolicyService(
            policies, resources);

        var result = service.evaluate(new DisclosureRequest(
            "unreviewed-ai-export",
            "learning-worker",
            "unreviewed-ai-vendor",
            "train-general-model",
            "learner-group-ref",
            Set.of("email", "lessonHistory")
        ));

        assertEquals(
            DisclosureDecision.REVIEW_REQUIRED, result.decision());
        verifyNoInteractions(resources);
    }
}
```

This is a mock test for **missing approved policy**, not proof of all contracts or laws. For a real policy, add tests for `recipientAllowed=false`, `purposeAllowed=false`, excess fields, cross-tenant resources, and expired policies.

### 21.2. Exact-Field Test with Jackson

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class TicketDeliveryPayloadTest {
    @Test
    void senderPayloadContainsOnlyContractFields()
            throws Exception {
        var dto = new TicketDeliveryPayload(
            "example@example.test",
            UUID.fromString(
                "11111111-1111-4111-8111-111111111111"),
            "Workshop A");

        var node = new ObjectMapper()
            .readTree(new ObjectMapper().writeValueAsString(dto));

        Set<String> actual = new HashSet<>();
        node.fieldNames().forEachRemaining(actual::add);

        assertEquals(
            Set.of("attendeeEmail", "ticketReference", "eventTitle"),
            actual);
    }
}
```

This test verifies **the three-field structure**, not that each field is lawful, the recipient is right, object authorization holds, or `eventTitle` does not accidentally contain PII. Add integration tests across network adapters and live policies.

### 21.3. Full-Flow Test Matrix

| Scenario | Expectation |
| --- | --- |
| Send ticket to approved provider | Exactly three fields and exact registration |
| Client changes `recipientId` to another endpoint | Does not alter server-side destination |
| Entity payload adds phone number | Vendor payload does not auto-emit new field |
| Caller sends another person's registration ID | Cannot read or send their data |
| Worker running while vendor is suspended | Does not continue sending under old approval |
| SDK executes before required conditions | Does not transmit unconditioned events |
| Vendor adds subprocessor | Review trigger fires before scope change |
| Email withdraws marketing choice | Marketing sender stops using old consent; transactional handled separately |
| Relocate data center or remote support region | Triggers condition checks and inventory updates |
| Public URL created by mistake | Inaccessible without appropriate scope/authorization |
| Exporting many records beyond task | Blocks or routes bulk permission to separate review |
| DSAR requests erasure at recipient | Tracks sent, received, processed, and verified states within scope |
| Restore old backup | Does not resurrect terminated sharing activities |
| Vendor contract ends | Tokens, accounts, webhooks, and export jobs revoked |
| Audit logs | Do not record full PII payloads or secrets |

## 22. When Recipients Change: Do Not Use Old Approvals as New Licenses

Common changes include:

- Email provider migrates infrastructure or adds a subcontractor.
- SDK upgrades and emits additional events/attributes.
- An internal service shifts from aggregate reporting to per-individual analysis.
- An AI partner begins retaining prompts longer or training on data.
- A vendor enables support access from a new region/country.
- Adding a `birthDate` field to an API contract.
- A dashboard previously restricted to staff is switched to a public link.
- Corporate organizational relationships change or new contracts are signed.

### 22.1. Change Gate Before Enabling New Flows

```mermaid
flowchart TD
    CHANGE[Propose new recipient or receiving purpose] --> INV[Inspect actual recipients and data routes]
    INV --> NEED[Data Owner verifies purpose and minimum fields]
    NEED --> ROLE[Privacy/Legal reviews role, basis, notice, rights]
    ROLE --> VENDOR[Vendor/Security reviews contract, region, subprocessors]
    VENDOR --> RISK{Conditions and risks addressed?}
    RISK -->|Not yet| HOLD[Hold sharing; adjust or reject]
    HOLD --> NEED
    RISK -->|Sufficient| APPROVE[Authorized person approves exact scope]
    APPROVE --> DEV[Engineering implements DTO, allowlist, egress policy]
    DEV --> QA[Test network, authz, fields, rights, and retention]
    QA --> ACTIVE[Share per active policy]
    ACTIVE --> MONITOR[Reconcile recipients, payloads, and subprocessors]
    MONITOR --> CHANGE
```

**Never allow the party requesting sharing to self-update status to `APPROVED` and open network routes** outside authorization controls. Legal/Privacy performs functional reviews, while business decisions and organizational accountability rest with authorized leaders.

## 23. Coordinating Data Subject Rights with Recipients

When an individual requests access, rectification, erasure, restriction, objection, or consent withdrawal within applicable scope, the organization must know **where data sits and who received it**.

### 23.1. Erasure Request Example

A learner wants to delete unneeded information. Their email exists in:

- Account database.
- Email provider.
- Marketing system with a separate purpose.
- Analytics warehouse.
- Logs and backups.
- Support vendor holding ticket copies.

You cannot simply delete the row in `learner_profile` and report "deleted everywhere" if other systems hold processing requiring assessment.

### 23.2. Recipient Coordination Workflow

```mermaid
sequenceDiagram
    participant User as Data Subject
    participant Privacy as Privacy/DSAR
    participant Owner as Data Owner
    participant Eng as Data Custodian
    participant Vendor as Recipient/Vendor
    User->>Privacy: Rights request under applicable law
    Privacy->>Privacy: Proportionate verification, classify right
    Privacy->>Owner: Identify purposes, datasets, and recipients
    Owner-->>Privacy: List of copies and obligations to review
    Privacy->>Eng: Action orders per dataset/purpose
    Eng->>Vendor: Forward appropriate request per role/obligation
    Vendor-->>Eng: Confirmation, limits, or unhandled parts
    Eng-->>Privacy: System and recipient evidence
    Privacy-->>User: Respond accurately on status, scope, and timeline
```

### 23.3. Do Not Confuse Request Sent with Completed Outcome

- `REQUEST_RECEIVED`: subject's request received.
- `VENDOR_ACTION_QUEUED`: only queued for processing.
- `VENDOR_NOTIFIED`: sent to the recipient.
- `ACKNOWLEDGED`: vendor confirmed receipt, **not necessarily executed**.
- `ACTION_VERIFIED`: evidence of action within assigned scope.
- `PARTIAL_OR_EXCEPTION`: partially unfinished or verified exception.

Response deadlines/conditions depend on law; **do not invent a fixed number of days** across all organizations or rights.

### 23.4. One Retention Exception Does Not Retain Every Copy

If a receipt must be kept under a verified obligation, retain **only the right portion for the right purpose**; do not allow marketing email to keep using it. Data Owners, Records/Legal, and Privacy must classify by dataset/purpose/recipient rather than treating everything with `deleteAllowed=false`.

## 24. Retention and Contract Termination with Recipients

Recipients may continue holding data post-transmission due to caches, backups, logs, exports, or processing copies.

Specify controls across locations:

| Location | What Must Be Controlled |
| --- | --- |
| Recipient primary storage | Retention limit/criteria and deletion/return action |
| Logs and tracing | Minimal payload, field masking, TTL |
| Queues/DLQs | TTL, retries, payload minimization, purge as needed |
| Backups/archives | Lifecycle, access permissions, restore, and reconciliation |
| Subprocessors | Flow-down obligations, retention, and confirmation where appropriate |
| Notebooks/training data | Independent copies, embeddings/model artifacts, reuse limits |
| File exports/manual copies | Owner, permissions, share expiry, link revocation |
| Token/webhook configs | Revoke credentials when contract or purpose ends |

### 24.1. Ending Sharing Is More Than Turning Off an API

When a contract ends:

1. Disable new flows within proper scope.
2. Revoke service accounts, API keys, tokens, webhooks, SFTP, and remote access.
3. Reconcile datasets, copies, and subprocessors.
4. Trigger deletion/return/restriction clauses per obligations.
5. Track and verify actions with appropriate evidence.
6. Update recipient registers and notice/rights workflows as needed.
7. Identify portions requiring retention under obligations, if any, and restrict reuse.
8. Test that data is not re-sent by old retries, queues, or restores.

**Do not promise immediate deletion of all vendor backups** without technical, legal, and contractual verification. Yet neither use backups as an excuse for indefinite further processing; implement lifecycle controls and prevent out-of-scope restoration.

## 25. Unintended Disclosure and Incident Response

Not every actual recipient is an approved recipient. Incidents can occur:

- Misdirected email/file containing personal data.
- API exposing data to another tenant.
- S3/object storage with public permissions.
- SDK sending IDs or sensitive data outside the field contract.
- Employee posting support documents into a public chat channel.
- Recipient using data beyond agreement or suffering a breach.

Distinguish **sharing policy violations**, **security incidents**, **personal data incidents**, and **related legal obligations**, which may overlap.

### 25.1. Responsible Response Steps

1. **Contain continuation:** stop jobs, revoke links, tokens, or SDK configs where possible.
2. **Preserve essential evidence:** avoid creating widespread extra PII copies.
3. **Identify actual recipients:** who received it, did they download/access it, and when?
4. **Classify data and scope:** fields, subjects, volume, sensitivity, timeframe.
5. **Assess impact on individuals:** risk of tracking, fraud, harm, discrimination, loss of control.
6. **Check handling and notification duties:** per law, contracts, roles, and applicable deadlines.
7. **Remediate at recipient:** request deletion/restriction, verify, and address subprocessors where appropriate.
8. **Fix controls:** DTOs, policies, permissions, networks, tests, and change management workflows.
9. **Monitor consequences:** subject requests, assistance, and residual impact.

Do not claim "the sent email was recalled" simply because the sender deleted it from their mailbox. Report strictly what is **verifiable**.

## 26. RACI: Who Determines Recipients and Receiving Purposes?

| Task | Processing/Product Owner | Data Owner | Privacy Owner | Legal/DPO by role | Vendor Owner | Engineering/Security |
| --- | --- | --- | --- | --- | --- | --- |
| Propose sharing and business purpose | **A/R** | C | C | C | C | C |
| Identify required fields/subject groups | C | **A/R** | C | C | C | R mapping |
| Review legal roles/basis | C | C | R coordination | **C/specialist** per authority | C | I |
| Check notice, rights, PIA/DPIA | C | R data description | **A/R** process | C | C | R evidence |
| Check contracts/subprocessors/regions | C | C | C | C | **A/R** | C security |
| Design DTOs/allowlists/authz | C | C | C | I | C | **A/R** implement |
| Test outbound and recipient drift | I | R confirm fields | C | I | R vendor updates | **A/R** test/monitor |
| Retention and deletion at vendor | C | **A** need | R rights coordination | C obligations | **R** per contract | R technical |
| Respond to misdirected sharing | I | R data impact | R privacy impact | C obligations | R vendor contact | **A/R** containment |
| Stop sharing/end contract | **A** business per authority | R scope | C | C | **R** vendor | **R** technical revoke |

RACI is an **internal template** to be tailored to laws and actual delegation. "A" does not legally establish controller status, and a DPO (if appointed) may need to preserve advisory/oversight independence and avoid conflicts of interest. No one has authority to sign off on skipping a mandatory condition merely to hit KPIs.

### 26.1. When Roles Disagree

For instance, the Data Owner wants to send full learning history so AI performs better; the Privacy Owner argues low-identifiability features suffice, while the vendor demands training rights for its own product.

Process:

- Write **sender purpose and recipient purpose** as two separate statements.
- Compare benefits, minimum data, and raw-data-free options.
- Verify roles, contracts, lawful basis, notices, rights, and other conditions.
- Assess privacy risks to individuals and PIA/DPIA where needed.
- Do not open the flow if **mandatory conditions are unmet**.
- Escalate to authorized decision-makers within permitted bounds; document rationale, controls, validity, and review triggers.

**Risk acceptance cannot validate an inherently impermissible processing purpose.**

## 27. Measuring Recipient Map Quality

A dashboard claiming "100% of vendors have contracts" is insufficient if network traffic sends data to endpoints missing from the sharing register.

| Metric/Evidence | What It Detects | Limitation |
| --- | --- | --- |
| % of sharing activities with specific recipients | Are recipients identified? | Having a name does not prove correct role |
| % of recipients with purpose/field mapping | Are recipients clearly bounded? | Mapping must match real payloads |
| Count of endpoints/SDKs outside register | Vendor drift and hidden sharing | Must check client/mobile too |
| Count of extra fields in network contract tests | DTO or SDK auto-expansion | Tests must cover schema changes |
| Count of unreviewed subprocessors | Missing downstream chain | Vendor self-reports may fall short |
| Count of unreviewed processing-region changes | Transfer conditions may shift | Must account for remote access |
| % of vendor rights requests with verified outcomes | Do deletion/rectification/restriction work? | ACK differs from execution |
| Count of stopped recipients with active tokens | Incomplete offboarding | Check runtime/network/tokens |
| Count of out-of-purpose export flows | Internal permission or purpose creep | Must reconcile approvals with behavior |
| % of sharing policies with recent evidence | Are controls working? | Paper approval does not equal tests |
| Count of unintended public disclosures | Leaking links, buckets, reports | Must identify actual incidents |
| Unmitigated high privacy risks | Unaddressed impact on individuals | Scores do not replace legal conditions |

**Do not optimize metrics by deleting recipients from the registry.** If an out-of-scope flow exists, block, assess, and fix the system; do not hide it via reporting.

## 28. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Only one vendor receives data" despite SDKs/ETL | Missing actual recipients | Inventory network, client, queues, cloud, support |
| Recording vendor name without receiving purpose | Uncontrolled reuse | Recipient-to-purpose mapping |
| Calling every party a "third party" | Obscures legal role differences | Classify by activity and applicable law |
| "Internal company, so share everything" | Purpose creep/over-access | Task, object, field, and tenant scopes |
| Same group, so exchange without review | Skips legal entities/conditions | Verify roles, purposes, and obligations |
| Processor uses data for own marketing | Exceeds instructions and conditions | Contracts, technical controls, independent review |
| Treating NDA as full assurance | Missing rights, retention, onward use | Role- and scope-appropriate agreements |
| Notice states vague "partners" | Transparency fails to reflect reality | Verify notice content against law and catalog |
| Blanket checkbox `consent=true` | Lacks scope or current state | Purpose-specific choice where needed |
| Serializing full entities for vendors | New fields leak automatically | Typed DTOs, field allowlists, exact-field tests |
| SDK fires before applicable conditions | Data leaves device before user choice | Gating and E2E network testing |
| Using hashed email and calling it anonymous | Linkable/re-identifiable | Assess real identifiability |
| Checking cloud region only, ignoring remote support | Missing processing routes | Data-flow and vendor location reviews |
| Vendor silently adds subprocessor | Out-of-scope data chain | Change notifications and reviews |
| Reporting "deleted" right after emailing vendor | Misrepresents reality | Track ACKs and processing evidence |
| Only disabling API at contract end | Tokens/exports/backups/queues stay live | End-to-end offboarding |
| Using a permanent `APPROVED` flag | Approvals lag behind changes | Versions, effective dates, review triggers |
| Public sharing via unguessable URL | Data can be copied widely | Authz, private defaults, publication assessments |
| Sending sensitive data because "AI needs it" | Elevates privacy harm | Minimize data, review, and PIA/DPIA where needed |
| No network evidence stored | Unknown what actually flowed | Egress/contract testing and minimal audits |
| Audit logs full PII JSON | Creates a new copy store | Minimal metadata and retention |
| Granting bulk export via read permissions | Broad disclosure | Operation-scoped export approval |
| Risk acceptance replacing legal conditions | Unmet obligations | Stop/redesign, consult specialists |

## 29. Scenario Exercises

### Exercise 1 — Drawing an Actual Recipient Map

**Context:** Learning Platform uses cloud hosting, an email provider, a web analytics SDK, a logging service, and a BI dashboard. Documentation lists only "email provider."

**Requirement:** Draw the data flow, list direct/indirect recipients, identify access details needing verification, and note unknowns.

*Hint:* Do not assume every vendor reads plaintext; distinguish sources, access capability, actual flows, and subcontractors.

### Exercise 2 — Ticket-Delivery Email Used for Ads

**Context:** A ticket-delivery vendor asks to use attendee emails and attendance history to advertise its own courses.

**Requirement:** Write sender and recipient purposes. Analyze why ticket-delivery approval cannot be reused, review conditions, and options to prohibit reuse.

*Hint:* Legal roles, independent purpose, basis, notice, rights, contract, and field limits.

### Exercise 3 — SDK Sending Hashed Email

**Context:** An SDK claims it sends only `SHA256(email)`, `deviceId`, and lesson URLs, arguing this is no longer personal data.

**Requirement:** Identify recipients, actual data, linkability, receiving purpose, lawful basis/conditions, restriction measures, and network tests.

*Hint:* Hashing does not prove anonymity; client endpoints can run before backend checks.

### Exercise 4 — AI Partner Wants Full Profiles

**Context:** The Learning team wants to send full progress, grades, emails, and support notes to an AI tool to "improve learning."

**Requirement:** Separate inference/training/monitoring purposes, identify required data, review vendor, run PIA/DPIA screening, and design a data contract.

*Hint:* Prefer minimal feature sets, aggregate data, or processing at source; reject vague purposes.

### Exercise 5 — Vendor Changes Subprocessor

**Context:** The email provider switches its mail-delivery subcontractor and enables support access from a new region.

**Requirement:** Identify facts to gather, role reviews, notice/contract triggers, and conditions to continue operations.

*Hint:* Review contracts, processing regions, data, onward transfers, access rights, and current law.

### Exercise 6 — Misdirected Data File

**Context:** An employee emails a CSV containing emails, dates of birth, and grades to an external address.

**Requirement:** Explain how to determine actual recipients, data scope, containment, individual impact assessment, obligations, and remediation evidence.

*Hint:* Do not promise "recalled" without verification; avoid creating extra copies during investigation.

### Exercise 7 — Erasure Request and Slow Vendor Response

**Context:** A user requests erasure of unneeded data. CRM deleted it, yet the analytics vendor only acknowledged receipt without executing.

**Requirement:** Design workflow and tracking states, note retention exceptions, and draft an honest user response.

*Hint:* `ACKNOWLEDGED` differs from `ACTION_VERIFIED`; erase per scope and obligations rather than claiming full completion.

### Exercise 8 — Leaderboard Made Public

**Context:** A grade dashboard previously restricted to teachers was switched to a public link by a developer for parents' convenience; the link exposes names and grades of every student in the class.

**Requirement:** Identify potential recipients, new purpose, risks to children, field minimization, and access controls.

*Hint:* An unguessable URL does not replace object authorization; consider individual per-subject reports.

### Exercise 9 — Designing a Policy Gate for Sender

**Context:** A ticket service accepts `recipientId`, `recipientUrl`, and `payload` directly from requests and sends the full entity if policy permits `SEND`.

**Requirement:** Propose a server-side allowlist architecture, typed DTOs, object scope, purpose, tenant checks, and tests preventing extra fields.

*Hint:* Never trust dynamic URLs, never treat `PERMIT` as permission to serialize all fields, and check retries.

### Exercise 10 — Scoring Sharing Governance Maturity

**Context:** 100% of vendors have NDAs, yet 30% of outbound endpoints are missing from the registry; there is no subprocessor process and erasure requests are not reconciled.

**Requirement:** Propose at least five priority KPIs/evidence metrics, RACI assignments, and a plan to remediate unlisted flows.

*Hint:* Measure real network flows and rights fulfillment, not just signed contract counts.

## 30. Pre-Sharing Checklist for Personal Data

- [ ] Specific **sender purpose and recipient purpose** defined with accountable owners.
- [ ] Actual recipients identified: legal entity, service, endpoint, or access group.
- [ ] Legal roles distinguished per activity and applicable law, not inferred from "vendor."
- [ ] Inventory includes direct recipients, subprocessors, internal systems, and public exposures.
- [ ] Reviewed SDKs/browser/mobile, ETL, warehouses, logs, backups, and remote support.
- [ ] Purpose-to-field mapping and field allowlist defined per recipient.
- [ ] Records/tenants/events scoped to exact subject groups and tasks.
- [ ] Trusted sources authenticate sender, recipient, and resource; client URLs never trusted.
- [ ] Contracts/agreements/instructions reviewed for exact roles and applicable conditions.
- [ ] Clarified whether recipient has an independent purpose or processes strictly on instructions.
- [ ] If independent use exists, separately evaluated purpose, basis, notice, rights, and risks.
- [ ] Lawful basis and legal conditions for sharing reviewed.
- [ ] Privacy notice/collection-point info reflects recipients or categories per obligations.
- [ ] Consent/preferences where required have matching scope, evidence, validity, and withdrawal paths.
- [ ] Sensitive data, children, inferences, and re-identification risks assessed separately.
- [ ] Processing countries/regions, remote support, onward transfers, and subprocessors inventoried.
- [ ] PIA/DPIA screening or corresponding risk/legal assessments conducted where needed.
- [ ] Outbound data uses DTOs/projections, not default full-entity serialization.
- [ ] SDKs and outbound endpoints have network/egress monitoring matching allowed recipients.
- [ ] Per-recipient policies have version, owner, approver, status, validity window, and review triggers.
- [ ] `DRAFT`, `PENDING`, and `REVIEW_REQUIRED` are never treated as `PERMIT`.
- [ ] Tests cover extra fields, wrong recipients, cross-tenant access, bulk export, and expired policies.
- [ ] Workers/queues/retries re-check active conditions at use time where required.
- [ ] Vendor/service account permissions are scoped and revoked upon termination.
- [ ] Each recipient has defined retention/disposition and deletion/return terms.
- [ ] DSAR/rights workflows track which recipients hold copies and verify outcomes.
- [ ] Vendor ACKs are not treated as completed rights fulfillment before execution.
- [ ] Backups/restores and subprocessors have safeguards against reopening terminated processing.
- [ ] Incident procedures cover misdirected sends, accidental publication, and out-of-purpose sharing.
- [ ] Audits and evidence provide accountability without storing unneeded full PII payloads.
- [ ] Changes to vendors, fields, purposes, regions, or reuse rights trigger review prior to expansion.
- [ ] NDAs, notices, HTTPS, or a single `APPROVED` flag never substitute for comprehensive controls.

## 31. Summary

1. **Recipient identification must follow actual data flows**, not merely procurement vendor lists. Recipients can be services, SDKs, partners, subcontractors, authorized staff, or viewers of public links.
2. **Recipient and receiving purpose are two independent dimensions.** An organization receiving an email to deliver a ticket does not automatically gain rights to use that email for marketing or model training.
3. **Legal roles must be determined per activity and applicable law**, not by partner/vendor/affiliate labels; obligations differ across controllers, processors, joint arrangements, and subprocessors.
4. **Minimize sharing per recipient:** only fields, records, timing, and durations needed for the specific task; authorization, data contracts, and DTOs must enforce this.
5. **Transparency and processing conditions must match system reality**; notices or consent for one purpose do not authorize new recipients or new purposes.
6. **Sharing does not end at HTTP 200**: track onward use, subject rights, retention, subprocessors, region changes, and termination revocation.
7. **Controls require evidence** from networks, payloads, policy registries, access rights, and verified rectification/deletion—not just paper approvals.
8. **When recipients or purposes change, re-review** within legal and risk bounds, especially for sensitive data, children, AI, and broad publication.

> **Final design review question:** "Which **people and systems—including indirect recipients—can this data reach**, **which exact fields** are they permitted to receive **and for what purpose**, how may they reuse or onward-transfer it, how long may they keep it, and **what evidence** proves this holds true in code, networks, contracts, logs, and rights-fulfillment workflows?"

# Assigning Owners to Each Data Category

> **Chapter:** Data Discovery and Mapping  
> **Scope:** Identifying accountable owners for each personal data category and processing activity; tying accountability to collection purpose, transparent notice, Privacy by Design, sharing controls, retention periods, deletion, data subject rights, and privacy impact assessments.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what a **data owner (in internal governance terms)** is, and distinguish it from **data subject**, **data controller**, **data processor**, **data steward**, and **data custodian**.
2. Design a workflow assigning one **clear accountable point of contact** for each data category and each processing purpose in the data map.
3. Build a **data inventory** containing owner info, systems, recipients, retention periods, and privacy request handling paths.
4. Use a **RACI** matrix to clarify who decides, who executes, who is consulted, and who is informed.
5. Handle scenarios where data spans multiple systems, departments, or partners, or when personnel and organizational structures change.
6. Establish criteria for verifying data ownership during product development, external integrations, PIA/DPIA, retention, and deletion.

## 1. Why Does Every Data Category Need an Accountable Person?

Imagine an e-commerce app collecting email to send receipts. Email subsequently lands in the orders database, customer support tool, mail delivery service, error logs, and analytics warehouse. When a customer asks: "Who uses my email, for what purpose, and how do I delete it?", teams give conflicting answers:

- Product says the data belongs to Backend because they built the API.
- Backend says the data belongs to Marketing because Marketing uses customer lists.
- Marketing says they only receive data from Data Platform.
- Data Platform says they only store it at other teams' request.
- The mail vendor says they process under contract and await instructions from the enterprise client.

The problem is not merely where data is stored, but that **nobody is assigned accountability to make decisions and coordinate the data lifecycle**. Consequences can include out-of-purpose collection, unreviewed sharing, unknown retention periods, or incomplete deletion requests.

**Assigning a data owner** connects three elements:

1. **Data:** field sets, sources, personal data categories, systems, and copies.
2. **Purpose:** why it is processed, appropriate processing basis, who may use it, and until when.
3. **Accountability:** who holds internal decision authority within delegated scope, who implements controls, who oversees, and who must prove outcomes.

Effective Privacy by Design is impossible if development teams do not know who approves adding data fields or changing usage purposes.

## 2. Understanding "Data Owner" Properly

### 2.1. Data owner does not mean owning people or personal rights

In data governance, a **data owner** is typically an **internal role** assigned accountability by the organization for a domain, dataset, or processing activity: deciding business requirements, permitted usage purposes within delegated authority, quality, necessary access rights, retention, and exception handling.

The phrase "data owner" **does not equate to absolute ownership over personal information**, nor does it permit freely selling, sharing, or using data for arbitrary purposes.

The person whom the information is about remains the **data subject** with corresponding rights under applicable law. Designating an internal accountable person never extinguishes those rights.

### 2.2. Distinguishing the roles

| Role | Typical responsibilities | Example in a retail system |
| --- | --- | --- |
| **Data subject** | Individual whom personal data relates to; holds corresponding rights under regulations | Customer with email and transaction history |
| **Data controller (or equivalent role under law)** | Organization/party determining purposes and means of processing under applicable legal definitions | Enterprise deciding to collect email for transactions |
| **Data processor (or equivalent role under law)** | Processes data according to role and appropriate instructions/contracts | Vendor sending emails on behalf of the enterprise |
| **Internal data owner** | Accountable for a data category/purpose within assigned scope | Head of E-Commerce responsible for order records |
| **Data steward** | Maintains definitions, metadata, quality, catalogs, statuses, and daily coordination tasks | Customer data catalog governance specialist |
| **Data custodian / system operator** | Operates infrastructure, implements controls, stores, backs up, deletes, and monitors per decisions | Database or Cloud Platform team |
| **System owner** | Accountable for operating an application or service | CRM lead |
| **Privacy / DPO or equivalent contact** | Advises, oversees privacy requirements, assesses risks, coordinates rights handling | Privacy department |
| **Security** | Evaluates security, access controls, encryption, monitoring, and incident response | Information Security team |
| **Legal / Compliance** | Verifies obligations, processing bases/conditions, retention or transfer requirements under regulations | Legal department |

Role titles vary across organizations. Specifically, legal controller/processor roles must be determined by **who actually decides purposes and how processing occurs**, not merely by an "owner" label in a metadata table. One organization may act as controller in one flow while acting as processor on instructions in another.

**Important example:** A CRM staff member labeled owner of the "marketing email list" does not automatically gain authority to use transactional emails for advertising. Changing purpose must still be evaluated for processing basis, necessity, notice, and data subject rights.

## 3. At What Level Should Owners Be Assigned?

An application may contain hundreds of columns, a customer may appear across many systems, and one field may serve multiple purposes. Assigning solely "Database Team" as owner of all data is usually too coarse.

Common governance levels:

| Level | Example | When useful? | Limitations |
| --- | --- | --- | --- |
| **Data domain** | Customers, orders, HR, payments | Assigns high-level governance accountability | Insufficient to decide retention limits per field set |
| **Data product / dataset** | Seminar registration table, support record set | Assigns owner for published or specifically shared datasets | One dataset may serve multiple purposes |
| **Data category** | Contact info, location, purchase history | Defines sensitivity levels and safeguards | The same category may serve differing purposes |
| **Processing activity / purpose** | Ticket delivery, fraud prevention, marketing newsletter | Defines basis, notice, retention, and rights | Must link to real systems and data |
| **System / storage** | PostgreSQL, CRM, Kafka, S3 | Assigns operational custodian and technical controls | Does not replace business-accountable owner |

**Practical approach:** structure governance records by the combination **data category + processing purpose + primary flow/system**, with one designated **accountable owner** and collaborating parties. One owner may oversee multiple records; one data category may also need **multiple records across distinct purposes**.

Example with the same email:

- **Email for sending receipts:** business owner in Orders team; serves transactions.
- **Email for newsletters:** owner in Marketing team; distinct purpose and choice/basis.
- **Email in support records:** owner in Customer Care team; separate retention period.
- **Email in application logs:** logging-flow owner collaborating with Security and source systems to strip or minimize unnecessary personal info.

Even if **one domain-level owner** is required, accountability for each purpose and copy must still be explicitly specified; having a high-level owner does not erase granular responsibilities.

## 4. What Information Must Be Recorded in the Data Map?

Every data inventory record should answer: **what data, whose data, why it exists, where it sits, who uses it, until when, who is accountable, and what mechanisms protect it?**

### 4.1. Recommended metadata fields

| Metadata group | Example fields | Meaning |
| --- | --- | --- |
| Identity | `dataset_id`, `data_category`, `description` | Stable ID, business definition, and data category |
| Data subjects | `data_subject_group`, `sensitivity` | Customer/employee/partner; contextual risk level |
| Purpose | `processing_purpose`, `lawful_basis` | Why processed and reviewed appropriate basis |
| Source | `source_system`, `collection_point` | Form/API, originating system, partner |
| Flows | `downstream_systems`, `recipients` | Receiving stores, external services, sharing scope |
| Accountability | `accountable_owner`, `data_steward`, `technical_custodian` | Who is accountable, who manages metadata, who executes technically |
| Permitted actions | `permitted_uses`, `access_policy` | Business scope, authorized users/roles |
| Lifecycle | `retention_trigger`, `retention_rule`, `deletion_workflow` | Expiration start event, retention criteria, and deletion method |
| Data subject rights | `rights_contact`, `rights_procedure` | Where to route access, edit, deletion, and related requests |
| Governance | `status`, `last_reviewed_at`, `policy_version` | Approved, needs review, or retired |
| Risks | `pia_reference`, `third_party_review` | Audit trail of impact assessments and recipients |

Every field need not be populated for every system on day one. Minimally, however, you must have **an accountable owner, purpose, data category, primary system, and rights-request contact**; then complete lifecycle and risk evidence. Sensitive metadata—such as locations of stores holding special records—also requires access control.

### 4.2. YAML metadata template

Illustrative example for a seminar registration system; not a mandatory application config file:

```yaml
dataset_id: event-registration-email
data_category: contact_email
description: Email for delivering seminar tickets
data_subject_group: event_attendees
source_system: event-registration-api
collection_point: POST /api/event-registrations
processing_purpose: deliver_event_ticket
lawful_basis: reviewed_for_this_processing_activity
accountable_owner:
  role: Event Operations Lead
  team: Event Operations
  contact: owner-directory:event-operations
data_steward:
  team: Data Governance
technical_custodian:
  team: Backend Platform
downstream_systems:
  - ticket-database
  - email-delivery-queue
recipients:
  - service: email-provider
    purpose: deliver_event_ticket
retention_trigger: event_completed_at
retention_rule: governed-by-approved-retention-policy
deletion_workflow: event-registration-erasure
rights_contact: privacy-request-workflow
status: approved
last_reviewed_at: 2026-11-30
policy_version: privacy-inventory-v1
```

Team names and workflow paths here are **example data**. In real deployments, `lawful_basis` must describe the actual evaluated basis rather than using a placeholder value like in the example. `last_reviewed_at` reflects when the record was genuinely reviewed, not an auto-generated file date.

### 4.3. Owners must be reachable and replaceable

Storing only one employee's personal email as contact can cause "lost owner" when staff leave. The catalog should store **official roles or teams** alongside current assignees and delegates.

Example:

- `accountable_role = Head of Customer Operations`
- `responsible_team = Customer Operations`
- `owner_directory_id = ...` (reference to assignment directory)
- `delegate_role = Customer Operations Deputy`

Control edit permissions on the owner field; do not let anyone arbitrarily overwrite `owner` to shift accountability during an incident.

## 5. Six-Step Process for Assigning Data Owners

### Step 1 — Discover existing data

Discovery sources can include API contracts, database schemas, architecture docs, event bus configs, SDKs, export stores, logs, caches, BI reports, and vendor lists. Automated schema scanning is helpful, yet cannot independently understand purpose and accountability.

Consult both business and engineering teams, because:

- A `user_id` field does not state whether it is used for behavioral profiling.
- A table storing only `session_id` can still link to users.
- Hashed or pseudonymized data can still re-attach to individuals.
- Data sent to an email provider or analytics no longer lives solely inside internal databases.

**Output:** preliminary list of datasets, data categories, locations, and transfer flows.

### Step 2 — Identify purposes and decision-making units

For each dataset, ask:

1. Who decides **why** data is collected or used?
2. Which feature or process needs the data to operate?
3. Who has authority to propose adding fields, sharing with partners, or changing retention?
4. Who understands the impact if data is wrong, lost, or no longer used?
5. Is this processed for the enterprise's own purpose or under another organization's instructions?

The department owning the **business need and processing purpose** is usually the fitting candidate for accountable owner. Approvals must still follow organizational policies and obligations; owners cannot bypass Legal/Privacy review when needed.

### Step 3 — Assign accountability per data–purpose record

Every record needs **one clear accountable point of contact** so two teams cannot pass the buck. Multiple parties may be responsible for execution and consulted.

A sufficiently clear record should state:

> "Event Operations owns email for seminar ticket delivery; Backend Platform operates the data store; Privacy advises on notice, retention limits, and subject rights; the mail vendor processes data within contract scope."

When the same email serves newsletters, create or link a **newsletter** purpose record with its respective owner. Do not treat Event Operations holding ticket-delivery emails as authority to share those emails for marketing.

### Step 4 — Owner confirms and accepts accountability

Merely typing a department name into a spreadsheet is not completion. The owner must:

- Confirm data categories and purposes are accurately described.
- Agree to coordinate controls, access rights, usage limits, retention limits, and privacy request handling.
- Designate fitting stewards and custodians.
- Confirm known systems/recipients or supply missing ones.
- Understand change processes, risk reporting, and handoff procedures on staff changes.

**Status `owner_assigned` should differ from `owner_accepted`.** A metric reading "100% have owner names filled in" reflects zero quality if named individuals do not know they hold accountability.

### Step 5 — Link owners across flows and copies

A dataset in the primary store may be copied to caches, queues, CRM, analytics stores, backups, and mail providers. Establish:

- **Accountable owner of the purpose** remains responsible for coordinating decisions when data is shared or copied for that purpose.
- **Owner of a new purpose** must be identified and approved when data is used for an independent purpose.
- **Custodian of each system** implements technical controls and supplies evidence.
- **External vendors** have responsibilities defined by legal role, contract, and actual processing flows; do not treat them as an "internal owner" replacing organizational accountability.

If a dataset is copied into an analytics system, clearly specify who maintains source mapping and who receives deletion or scope-change requests from the owner.

### Step 6 — Publish the catalog and review on changes

Once confirmed, metadata needs appropriate lookup access for developers, API reviewers, rights-request handlers, and operators. Raw data need not be published; **publish metadata with access controls** so teams know who is accountable.

Review-triggering events include:

- Adding new fields or personal data categories.
- Changing purpose or analyzing/inferring data in new ways.
- Adding SDKs, partners, storage countries, or data sharing.
- Changing retention limits, legal holds, deletion architecture, or subject-rights workflows.
- Product owner transitions, team splits/mergers, or system migrations.
- Discovering "orphan" datasets lacking owners, risks, or incidents.

## 6. Diagram Connecting Owners, Data, and Systems

```mermaid
flowchart LR
    DS[Data subject] --> FORM[Seminar registration form]
    FORM --> API[Registration API]
    API --> DB[(Ticket store)]
    API --> Q[Ticket delivery queue]
    Q --> EXT[Email partner]
    DB --> REPORT[Ticket count report]
    FORM -.->|Separate choice if applicable| MKT[Newsletter system]

    OWNER[Ticket-delivery owner: Event Operations] -.-> API
    OWNER -.-> DB
    OWNER -.-> Q
    CUSTODIAN[Custodian: Backend / Cloud] -.-> DB
    CUSTODIAN -.-> Q
    STEWARD[Steward: Data Governance] -.-> OWNER
    PRIVACY[Privacy / Legal] -.-> OWNER
    MKTOWNER[Newsletter owner: Marketing] -.-> MKT
```

Solid lines depict illustrative data flows; dashed lines link governance roles rather than showing data flowing to owners. Two distinct owners can touch the same email because **processing purposes differ**; each flow still requires matching controls and bases.

## 7. Dividing Work with a RACI Matrix

RACI prevents "everyone is responsible" resulting in no one executing. Definitions:

- **R — Responsible:** person/team performing the work.
- **A — Accountable:** single final point accountable for the outcome within delegated authority.
- **C — Consulted:** person/team providing input before decisions/actions.
- **I — Informed:** person/team notified of outcomes.

Sample table for the seminar system. This is an **illustrative organizational structure** that must be adapted to actual authority boundaries. If an organization's mandatory workflow puts A in another department, adjust the table rather than applying the template mechanically.

| Activity | Business Owner | Data Steward | Backend/Custodian | Privacy | Legal | Security |
| --- | --- | --- | --- | --- | --- | --- |
| Define purpose and needed data | **A/R** | C | C | C | C | I |
| Update data catalog/metadata | **A** | **R** | C | C | I | I |
| Design API outputting only needed fields | **A** | C | **R** | C | I | C |
| Grant access permissions per policy | **A** | C | **R** | C | I | C |
| Define retention per business need | **A** | R | C | C | C | I |
| Execute deletion jobs per policy | **A** | C | **R** | C | C | C |
| Assess sharing to new vendor | **A** | C | R | C | C | C |
| Coordinate data subject requests | **A** | R | R | C | C | I |
| Implement encryption/monitoring controls | I | I | **R** | C | I | **A** |
| Determine statutory retention duties | C | I | I | C | **A/R** | I |

In the matrix above, some rows have multiple **R**s for joint execution; each row has **one A**. Real organizational workflows may assign A for subject-request handling to Privacy rather than the business owner. What matters is **stating clearly who makes final decisions and ensuring they hold real authority**.

### 7.1. Approvals must not exceed authority

A business owner can propose purpose or retention, yet cannot unilaterally declare a legal obligation inapplicable. A data custodian cannot self-grant access to personal profiles merely because they hold admin privileges. Privacy leads do not replace engineering teams executing deletions in systems. RACI must be **anchored in policy and law**, never serving as a liability-dodging shield.

## 8. Practice Example: Customer Data in a Retail App

Suppose a platform has four teams: Commerce, Marketing, Customer Support, and Data Platform.

### 8.1. Purpose-based responsibility table

| Data type | Purpose | Accountable owner | Primary system / custodian | Items to check |
| --- | --- | --- | --- | --- |
| Transactional email | Send receipts, order updates | Commerce Lead | Order DB / Backend | Do not auto-send ads |
| Shipping address | Deliver orders and resolve issues | Fulfillment Lead | Fulfillment DB / Platform | Reduce granularity, limit retention post-delivery |
| Newsletter email | Send newsletters on proper basis | Marketing Lead | Preference Service / Marketing Ops | Choice status, updates/withdrawals |
| Support ticket content | Handle customer inquiries | Support Lead | Helpdesk / Customer Support Ops | View rights, excess data, retention |
| Behavioral analytics events | Evaluate checkout funnel | Product Analytics Lead | Analytics / Data Platform | Prevent unneeded identifiers or inferences |
| Access and security logs | Protect, detect abuse | Security Operations Lead | Central Logging / Security Engineering | Minimization, permission and duration limits |
| Statutory retention records | Fulfill transaction/accounting duties | Finance Records Lead | Archive / Platform | Legal verifies retention requirements and scope |
| `customer_id` mapping table | Link accounts per purpose | Customer Identity Lead | Identity Service / IAM | Control linkage, lookup, and deletion |

Team names here only illustrate responsibility splits; they are not the only organizational design. Nor is it assumed every organization must store all listed data types.

### 8.2. One data category, many copies

For example, transactional email may follow this path:

```mermaid
flowchart TD
    ORDER[Order Service] --> MAIN[(Order DB)]
    ORDER --> EVENT[Ticket/Email Event]
    EVENT --> MAIL[Email Provider]
    MAIN --> CRM[Customer Support View]
    MAIN --> BAK[(Backup)]
    MAIN -.-> ANALYTICS[Analytics Pipeline]

    INV[Data Inventory] -.-> MAIN
    INV -.-> EVENT
    INV -.-> MAIL
    INV -.-> CRM
    INV -.-> BAK
    INV -.-> ANALYTICS
```

When inventorying, record **purpose owner**, custodian per storage location, and edit/deletion mechanisms. For instance:

- Commerce decides when transactional email is still needed.
- Backend operates DB and queues; coordinates TTL and end-of-lifecycle tasks.
- Support operates the helpdesk UI and must review profile copies and read permissions.
- Mail vendor must have data scope and matching duties in its agreement.
- For the Analytics branch, prove email is truly needed or whether counts/less-linkable event IDs suffice.
- Backups need lifecycle policies and restore handling to avoid resurrecting deleted data.

**Principle:** Copies do not "dilute accountability" away from the original purpose owner. Conversely, when data serves a new independent purpose, register that purpose under a new owner and re-evaluate processing conditions.

## 9. What Is an Owner Accountable for at Each Lifecycle Stage?

| Stage | Decisions owner must coordinate | Evidence / controls |
| --- | --- | --- |
| **Purpose specification** | Is collecting and using this data category necessary? | Purpose description, appropriate processing basis, necessity check |
| **Collection** | Mandatory/optional fields, notices, choices where applicable | API schemas, UX, tests against over-collection |
| **Usage** | Which teams may use it, and for which purposes | Access matrix, catalog, new-purpose approvals |
| **Sharing** | Which partners need which fields, under what conditions | Data flow maps, contracts, recipient reviews |
| **Retention** | Start trigger, duration, and valid exceptions | Retention policy, owners, retention metadata |
| **Edit / access** | Scope and systems needing coordination on rights requests | Request intake/verification/execution workflows |
| **Deletion** | When purpose ends, where deletion or restriction applies | Disposition plan, jobs, and readback evidence |
| **Risk assessment** | Is impact on users acceptable? | PIA/DPIA, decisions, approvers, mitigation actions |
| **Retirement or handoff** | Who takes accountability for remaining stored records? | Handoff record, new owner confirmation, catalog update |

Notably, **the owner does not necessarily click the delete button personally**. They are accountable for ensuring requests are properly evaluated and outcomes coordinated; engineering executes and verifies operations across systems.

## 10. Embedding Owners into Privacy by Design

### 10.1. Before adding a personal data field

Suppose an engineer proposes adding `birthDate` to the signup API for "future customer segmentation". Before merging, the team must know:

1. Who is the owner of this processing purpose?
2. Is `birthDate` truly needed or does age bracket suffice?
3. Are purpose and processing basis clearly described?
4. Is notice appropriate? Are any choices or rights required?
5. Which DBs, logs, caches, analytics, and partners will receive the data?
6. What are retention duration and deletion mechanism?
7. Who assesses impact on data subjects, especially if users include vulnerable individuals?

Without an owner **accepting accountability**, field additions should route back to purpose and ownership definition rather than letting data proliferate before inventorying.

### 10.2. Using data contracts/metadata in development

A data contract describing schema alongside governance accountability can carry:

```yaml
contract_name: order-created-v2
producer: order-service
consumer_scope:
  - fulfillment-service
purpose: fulfill_order
contains_personal_data: true
categories:
  - contact_email
  - delivery_address
accountable_owner: commerce-operations
steward: data-governance
custodian: backend-platform
allowed_fields:
  - orderId
  - deliveryAddress
  - notificationEmail
retention_reference: approved-order-fulfillment-policy
privacy_review: required-for-new-consumers-or-purpose
```

This is an illustrative description, not a standard tool schema. Upon adding new consumers, changing purposes, or adding fields, development teams must re-evaluate contracts, catalogs, and policies. **Automated checks for blank metadata** can catch missing owners, yet human verification of purpose and accountability remains necessary.

### 10.3. Preliminary checks with SQL

Suppose a catalog system has a `data_inventory` table storing purpose-linked records. Records missing an owner or unconfirmed can be queried:

```sql
-- Illustrative query, adapt to actual metadata schema.
SELECT
    dataset_id,
    data_category,
    processing_purpose,
    accountable_owner,
    owner_status
FROM data_inventory
WHERE accountable_owner IS NULL
   OR TRIM(accountable_owner) = ''
   OR owner_status <> 'ACCEPTED';
```

This query flags **missing information in the catalog**, not proof that a dataset handles privacy correctly. Full verification requires comparing the catalog against actual schemas and flows, checking access rights, retention limits, recipient scope, and owner confirmation.

## 11. Owners for Shared, Outsourced, and Inferred Data

### 11.1. When external vendors are involved

If an app sends emails to a delivery vendor, the **ticket-delivery purpose owner** still needs to know which fields are sent, why, retention limits, and rights-handling workflows. Vendor governance and Legal/Privacy collaborate to define party roles, agreements, and controls.

Vendors may carry independent obligations depending on role and applicable law. Never assume a vendor is always a processor; nor does a vendor having a "data owner" title on its own system alter legal roles.

### 11.2. When data is joined or inferred

An analytics model combines transactional emails, purchase history, and device IDs to create `customer_segment`. The model owner cannot merely say "inputs belong to source systems". Must:

- Record the **inferred output** category and potential impacts on individuals.
- Assign an owner for the segmentation purpose accountable for explaining result usage.
- Verify input usage conditions, joining limits, and accuracy.
- Assess viewing permissions, result retention limits, and ability to correct/delete/recalculate inferences when needed.
- Assess impacts on vulnerable groups or discrimination risks when decisions rely on profiles.

Inferred data can also be personal data even without full names. **Source table owners are not automatically the sole owners of every new inferred data product**.

### 11.3. When multiple departments want to use one dataset

Never resolve disputes by setting `owner: everyone`. Instead:

1. Designate a **domain owner** and steward to coordinate the shared source.
2. Register purpose-specific processing activities with distinct **accountable owners**.
3. Define decision boundaries: source schema, access permissions, forwarded fields, retention limits, data subject rights.
4. Agree on conflict resolution procedures and final escalation authority.
5. Verify corresponding bases and obligations before expanding usage.

## 12. Handling Data Subject Requests by Owner

Depending on applicable rules, data subjects may have rights of access, rectification, erasure, objection, restriction of processing, withdrawal of consent, or related rights. A workable workflow requires a **central intake contact** and **owners per purpose/dataset** acting within scope.

```mermaid
flowchart TD
    A[Data subject request] --> B[Intake and verification contact]
    B --> C[Look up data map and purposes]
    C --> O1[Orders owner]
    C --> O2[Newsletter owner]
    C --> O3[Support records owner]
    O1 --> T1[Custodian handles DB / backups / partners]
    O2 --> T2[Custodian handles preferences / mailing]
    O3 --> T3[Custodian handles helpdesk / logs]
    T1 --> D[Reconcile outcomes and exceptions]
    T2 --> D
    T3 --> D
    D --> E[Respond with status and appropriate evidence]
```

The owner role helps determine **which data qualifies for action under the request, which carries retention obligations, and why**. Specific decisions require Legal/Privacy collaboration under applicable rules. Never reply "all deleted" simply because one API deleted from the primary database.

### 12.1. An email deletion scenario

A customer asks to stop marketing and delete their account after completing an order. The system may split responsibilities:

| System / purpose | Coordinating owner | What to assess and verify |
| --- | --- | --- |
| Marketing newsletter | Marketing | Halt processing for withdrawn-consent purpose if that is the basis; update partners and pending jobs |
| Login account | Identity / Customer Account | Process account, sessions, and unneeded data |
| Order records | Commerce | Portions eligible for deletion; portions with retention duties must restrict use |
| Statutory records | Finance / Legal | Mandatory fields, retention duration, and permitted usage scope |
| Caches, queues, and logs | Corresponding custodian and purpose owner | Reconcile affected data, retention limits, and deletion execution |
| External services | Purpose owner and Vendor Management | Notification workflow, confirmation, and contractual duties |

One generic "email owner" cannot make decisions across every purpose. A **map of purposes and accountability** enables consistent handling.

## 13. Owner Changes, Product Retirement, and "Orphan" Data

Orphan data is a dataset **lacking an active owner or anyone accepting accountability**, despite still existing in systems. This signals weak governance, risking over-retention, overly broad access, or dropped privacy requests.

### 13.1. Owner handoffs must be recorded

When a team dissolves, a manager leaves the company, or a service transfers teams, hand over:

1. List of in-scope datasets and processing activities.
2. Recorded data subjects, data categories, purposes, and processing bases.
3. Data flows, storage locations, recipients, and copy locations.
4. Access policies, retention limits, legal holds, or open exceptions.
5. In-flight data subject requests, risks, and unfinished PIA/DPIA actions.
6. New accountable person, effective date, handoff confirmation, and backup contacts.

Until a new owner exists, data is not "unmanaged": enforce temporary assignment or escalation to authorized data governance leads. Never arbitrarily delete records potentially under retention duties; nor expand usage while purposes are unclear.

### 13.2. Data assets of retired products

When an application shuts down, teams often keep databases "just in case". The owner must approve a data decommissioning plan: which records carry retention duties, which fields can be deleted, which systems hold copies, which parties must receive deletion requests, who acts as custodian for remaining archives, and when final deletion occurs.

Shutting down an API **does not mean data has reached end of lifecycle**.

## 14. Measuring Ownership Assignment Quality

Operational metrics can be tracked, while avoiding optimizing for "every column filled" at the expense of accuracy.

| Metric | Interpretation | Easy pitfall |
| --- | --- | --- |
| Percentage of datasets with accepted owners | Datasets with an actual confirmed A person/role | Having a name listed does not mean accepted |
| Percentage of processing activities with clear purposes | Records with owner-verified purpose | Overly vague purposes still need fixing |
| Percentage of datasets with complete data flows | Storage, copies, and recipients inventoried | Old diagrams may miss new SDKs or queues |
| Percentage of records with retention and disposition workflow | Retention schedule and verification mechanism exist | Paper policies do not prove jobs run |
| Number of orphan datasets / overdue reviews | Places lacking clear accountability | Prioritize by risk level, not count alone |
| Rights-request turnaround time | Coordination speed between owners and custodians | Measuring speed alone hides improperly handled requests |
| Number of unreviewed purpose changes | Degree of bypassing governance workflows | Not every change is bad; categorize properly |

**Cadence model:** owners and stewards review upon significant changes, alongside periodic reviews scaled to risk and internal policy. No single frequency fits every business; sensitive data and fast-changing flows may need more frequent review.

### 14.1. Supplemental checks with technical evidence

Some checks can be automated:

- Alert when a table holding personal data is unregistered in the catalog.
- Warn when schemas add personal fields or new events lacking owner/purpose.
- Reconcile data-source scan outputs against approved metadata.
- Compare outbound partner flows against registered recipient lists.
- Flag datasets past review due dates or owners no longer in HR directories.
- Verify presence of retention limits and expiration tasks.

Automation helps **detect discrepancies**, yet cannot replace humans deciding legal bases, necessity, or harm to data subjects.

## 15. Connecting Owners to PIA/DPIA and Risk Treatment

When launching new features involving sensitive data, large-scale tracking, inferred profiling, or high-risk new sharing, the organization may need a privacy impact assessment (**PIA/DPIA**) per policy and applicable legal frameworks.

The owner plays a pivotal role:

- Describe **actual purpose**, necessity, and less-intrusive alternatives.
- Coordinate inventorying data flows, partners, and retention limits.
- Identify affected users and consequences of improper processing.
- Collaborate with Privacy, Legal, Security, and custodians to build controls and confirm evidence.
- Accept or escalate residual risks to authorized decision-makers per organizational governance.
- Define triggers and timing for re-assessment when purpose, scale, storage country, or data types change.

**A PIA stating "Data Platform owns everything" is usually insufficient**, because Data Platform normally only operates storage and transport; business owners must explain purpose, proportionality, and human impacts.

### 15.1. Illustrative risk register

| Risk | Cause | What must accountable owner do? | How do custodian/steward support? |
| --- | --- | --- | --- |
| Transactional email used for out-of-purpose marketing | Ungoverned sharing flow | Confirm purpose scope, stop or evaluate new flow | Trace data flows, block improper exports/events |
| Personal data lingers in logs too long | No owner for logging flow | Define need and duration, partner with Security | Redact data, configure log retention and test |
| Failure to delete across all locations on request | Copies and partners unknown | Coordinate per-purpose decisions, track completion | Map copies, run jobs, verify status |
| Analytics report exposes tiny groups | Re-identification unassessed | Review purpose and aggregation level | Design disclosure thresholds, test data |
| Team ownership changes without handoff | Missing transition workflow | Assign receiver and confirm handoff | Update catalog, permissions, and reminders |
| Statutory records misused out of purpose | Legal-retention data unsegregated | Define valid purpose scope; coordinate Legal | Restrict archive, query, and export permissions |

## 16. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Owner = database table creator | Nobody accountable for usage purpose and subject rights | Owner by purpose/data; engineering acts as custodian |
| Assigning "IT" or "everyone" to all datasets | Ambiguous accountability, unclear approver | One real accountable owner, delegate, and collaborating roles |
| One email permitted only one company-wide owner | Cannot manage multiple purposes and retention periods | Records per data–purpose pair, linked to domain owner as needed |
| Assigning owner only to primary DB | Misses caches, queues, logs, analytics, backups, and partners | Tie purpose/owner to flows and custodians at every point |
| Owner self-approves using data for new purpose | Risk of exceeding basis and transparency gaps | Policy-driven approval, consulting Privacy/Legal when needed |
| Updating spreadsheets only at audit time | Metadata rapidly goes stale | Update upon schema, integration, org, and purpose changes |
| Owner listed but unaware | No one actually taking accountability | Accepted status and confirmation, handoff workflow |
| Skipping inferred data because real names absent | Behavioral data still links to individuals | Inventory technical identifiers and inferred data |
| Waiting for a deletion request to hunt for owners | Slow or wrong subject-rights scope | Define owner, retention, and deletion at design time |
| Owner keeps all records "for legal reasons" | Over-retention, blocks deletion | Legal verifies obligation scope; separate fields and stores appropriately |

## 17. Assignment and Verification Checklist

- [ ] Each personal data category is defined and inventoried from sources to receiving systems.
- [ ] Every processing activity has a purpose and **accountable owner** empowered within assigned scope.
- [ ] Owners have **confirmed accountability**, with role/team contacts and delegates.
- [ ] Data steward, technical custodian, and system owner clearly distinguished from business owner.
- [ ] Legal controller/processor roles determined from actual processing flows.
- [ ] Data map covers DBs, APIs, logs, caches, queues, exports, analytics, backups, and relevant partners.
- [ ] New purposes reusing the same data are registered with independent owners and evaluated bases.
- [ ] Metadata records sources, recipients, access permissions, retention, deletion mechanisms, and rights contacts.
- [ ] RACI or equivalent clarifies who decides / executes / is consulted.
- [ ] Workflows exist for owner transitions, orphan datasets, and data retirement when products shut down.
- [ ] Review mechanisms cover changes to schemas, partners, purposes, sensitivity, and lifecycles.
- [ ] High-risk flows undergo PIA/DPIA with assigned mitigation owners.
- [ ] Catalog is reconciled against live systems, not merely a declared list.
- [ ] Deletion tasks and subject-rights handling track through required custodians and partners.

## 18. Case Study Exercises

### Exercise 1 — Who is the owner?

**Context:** A medical appointment app has an `appointment` table storing name, email, clinic ID, and user-entered notes. Data Engineering created the table, Appointment Product decides how it is used, and Support reads parts to answer questions. Marketing proposes exporting all emails to send promotions.

**Task:** Assign accountable owner, steward, custodian, and state who must evaluate the export proposal.

**Hints:**

- The business owner of scheduling is typically the team accountable for the scheduling purpose, e.g., Appointment Product Lead.
- Data Engineering or DB operations is custodian; steward maintains definitions and metadata.
- Support may be an authorized data user within approved scope, not automatically owner of all fields.
- Marketing cannot infer marketing authority merely from technical export access. Must assess new purpose, basis, notice/choice, separate owner, and sharing controls.
- Notes may contain contextually sensitive data; consider field limits and access controls before storing or exporting.

### Exercise 2 — Designing a lifecycle owner map

**Context:** An event system holds `registration_email` in DB, ticket queue, error logs, email provider, and backups. A user requests deletion of registration data; newsletters also use the same email.

**Task:** Build a table with **dataset/purpose, owner, custodian, location, retention limit, deletion action, verification status**.

**Hints:** Separate ticket delivery and newsletter purposes; owners for the two purposes may differ. Backend and vendor execute per respective duties; inspect logs/queues/backups, identify valid retention duties, and never report "deleted" without confirmation.

### Exercise 3 — Owner leaves the organization

**Context:** A manager overseeing behavioral analytics leaves the company; access permissions remain in the analytics warehouse and the analytics partner continues receiving events.

**Task:** List actions needed during handoff.

**Hints:** Transfer owner and delegate, update catalog, revoke/transfer account access per policy, review purposes and recipients, verify retention limits, assess open PIA/DPIA tasks, and sync subject-rights contacts; continue only activities with valid purpose and basis.

### Exercise 4 — Dispute between two teams

**Context:** Commerce and Marketing both want to own `customer_email`. Commerce needs email for transactions; Marketing wants it for promotional segmentation.

**Task:** Propose how to prevent disputes and describe what happens if Marketing changes usage purpose.

**Hints:** You can maintain a domain owner or steward for the shared email field, yet **register transactional and marketing processing separately**, each with its own accountable owner, basis, access rights, and purpose-based retention. Any proposal to use email for new segmentation requires re-assessment before data flows to Marketing systems.

## 19. Summary

- **Assigning owners is not naming someone who owns people's data**, but establishing verifiable governance accountability per data category and processing activity.
- **One data record can serve multiple purposes**, so accountability must be documented by purpose and flow, not just database column.
- **Business owner, steward, custodian, system owner, Privacy, Legal, and Security** hold distinct duties; RACI clarifies coordination and authority.
- **Privacy needs accountable owners across the full lifecycle**: collection, use, sharing, retention, deletion, and subject-rights fulfillment.
- **Data maps must stay aligned with reality**, especially when adding fields, changing purposes, integrating vendors, rotating staff, or retiring products.

> **Practical check:** "If tomorrow a deletion request arrives or an improper sharing flow is discovered, who has authority to decide, who must execute on each system, and who confirms the outcome?" If you cannot answer that yet, data ownership assignment is not truly complete.

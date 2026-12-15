# What is a Data Inventory?

> **Chapter:** Data Discovery and Mapping  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification, data minimization, transparent notice, and data subject rights to Privacy by Design, sharing, retention, deletion, and privacy impact assessment.  
> **Audience:** Product/Business Analysts, Data Engineers, Backend Developers, Security, Privacy/Legal, Operations, and data stewards.  
> **Objective:** Understand **data inventory**, know how to build an inventory useful for privacy protection, and maintain it as systems change.

## 1. Definition: What is a data inventory?

A **data inventory** is a structured, managed catalog that records **which datasets an organization holds or processes, whom the data relates to, where it is located, where it comes from, what it is used for, who is responsible, who can access or receive it, how long it is kept, and how processing ends**.

For privacy protection, a data inventory does not stop at a list of database tables. A store may contain personal data in exports, logs, emails, images, queues, analytics systems, vendors, and backups. Even when a system does not store full names, account identifiers, device IDs, behavioral history, or fields that can be combined to identify an individual still need to be examined.

**Example:** A seminar registration application has a registration table with names and emails, a ticket-sending service via an email provider, API logs, an analytics dashboard, a CSV file once downloaded by staff, and backups. All of these can be **inventory points**, even though the user only sees a single registration form.

A good inventory answers six operational questions:

1. **What data?** Field groups, categories of personal data, contextual sensitivity level, format.
2. **Whose data?** Users, unauthenticated visitors, employees, delivery recipients, job applicants, individuals mentioned in free-text content.
3. **Why?** Specific purposes and processing activities, including secondary purposes such as analytics or marketing.
4. **Where and through whom?** Sources, systems holding or accessing the data, sharing flows, vendors, and copies.
5. **Until when?** Retention start trigger, retention rules, deletion/anonymization locations, exceptions, and backups.
6. **Who is accountable and what is the evidence?** Business owner, technical custodian, verification status, update schedule, open risks.

A data inventory is a **living document and ongoing process**, not a one-time export of a table list saved in a spreadsheet. Without owners and an update mechanism, an inventory can become outdated right after the next release.

### Expected Learning Outcomes

After this lesson, you will be able to:

- Distinguish a data inventory from a data catalog, data mapping, data lineage, an asset inventory, and a Record of Processing Activities (ROPA) where applicable.
- Determine the appropriate level of granularity for inventorying without duplicating personal data itself.
- Create a minimal inventory record for a dataset and add fields supporting purpose, data subject rights, sharing, retention, and deletion.
- Establish an inventorying workflow by system, flow, and data subject group; reconcile it against actual operations.
- Find commonly missed points such as SDKs, logs, caches, unstructured data, test environments, exported files, and vendors.
- Use the inventory as an input for Privacy by Design, privacy impact assessments, and change control.

## 2. Why is a data inventory important in Data Protection Privacy?

An organization cannot protect, minimize collection of, or properly delete data if it **does not know everywhere the data exists**. Seemingly unrelated problems often share the same root cause: lacking a reliable view of datasets and their journeys.

| Situation | Without a reliable inventory | How does an inventory help? |
| --- | --- | --- |
| A user requests to access or delete data | Only finds data in the accounts table, missing data in vendors and exported files | Lists datasets related to the data subject, storage locations, owners, and points to check |
| Product proposes adding a date-of-birth field | Unclear where this data is already collected and for what purpose | Compares purposes, existing data, and ways to use less data |
| A breach is detected in a support system | Wastes time identifying the data, affected groups, and recipients | Supports initial scoping and finding responsible teams, then verifying with incident evidence |
| A new vendor needs customer data | Unclear exactly which data will leave or whether sensitive data is included | Describes datasets and purposes, linking to data flows and recipient review workflows |
| Need to establish retention/deletion rules | Each team sets its own timeframe, leaving unhandled copies | Finds storage locations and stakeholders to implement and verify rules |
| Preparing a PIA/DPIA | Data subject categories, processing activities, and data flows lack evidence | Provides inputs to analyze necessity, proportionality, risks, and controls |
| Adding a dashboard or AI model | Unclear where training, analytics, or inference data comes from | Tracks sources, purposes, access permissions, retention periods, and reuse eligibility |

**An inventory does not by itself prove that a processing activity is lawful or secure.** It produces an information map so Product, Legal/Privacy, Security, and Engineering can ask questions, implement controls, and check applicable conditions.

## 3. Concepts commonly confused with a data inventory

Tools may bundle multiple capabilities, but each concept serves a different purpose.

| Concept | Focus | Typical output | Relationship to data inventory |
| --- | --- | --- | --- |
| **Data inventory** | Which datasets are being processed, who is accountable, purpose, data subjects, storage locations, retention | Catalog of datasets with owners and metadata for governance | Foundation for identifying and managing data |
| **Data catalog** | Finding, understanding, and reusing data assets, schemas, business glossary, and quality | Technical catalog with tables, columns, descriptions, tags, owners | Can supply much metadata to the inventory, but does not by default cover privacy obligations |
| **Data mapping / Data flow map** | How data moves and transforms across sources, processing, and recipients | Node/edge diagrams, inbound/outbound flows, sharing points | Clearly answers "where does the data go?" based on items in the inventory |
| **Data lineage** | Origin, transformations, and dependencies across datasets | Table/column/job-level data flow from source to output products | Supports tracing copies, derived data, and propagation scope |
| **Processing activity record / ROPA** | Record of processing activities under the applicable legal regime | Activities/purposes, data subject categories, recipients, retention periods, safeguards, legally required fields | The inventory can feed data into it, but ROPA has its own structure/obligations |
| **IT asset inventory / CMDB** | Servers, applications, infrastructure accounts, assets, and configuration relationships | Asset list, custodians, environments, hardware/software lifecycle | Indicates where data may reside, but is insufficient to infer data types/purposes |
| **Data classification** | Categorizing data by sensitivity, protection level, or policy | Labels such as internal/confidential/restricted or personal data categories | Serves as an attribute and control within the inventory |

**Example of the difference:** A CMDB records "server-analytics-01" and the operations team; a data catalog records the "event_stream" table with its columns; the inventory records "behavioral events linked to session ID", purpose, data subject group, source, retention period, and recipients; the data map shows the flow website → collector → analytics store → dashboard.

Do not try to turn a database field list into a ROPA simply by renaming it. Conversely, a business-level record of processing activities may lack enough detail for engineers to verify data in logs, jobs, or backups. The two layers need to be linked together.

## 4. Choosing the inventory unit and level of granularity

Before filling in hundreds of rows, define the **unit of a single row** so teams enter data consistently. There are three common levels:

| Level | Example | When is it appropriate? |
| --- | --- | --- |
| **System / service** | CRM system, delivery system, analytics platform | Starting scope discovery and identifying points of contact; insufficient to describe each purpose |
| **Dataset / data asset** | Customer profiles, orders, login logs, behavioral events | Core level of the inventory, balancing granularity and maintainability |
| **Data field or sensitive element** | Email, IP, device ID, delivery address, learning results | Needed when fields have distinct purposes, risks, retention periods, or access permissions |

In addition, **processing activities** such as account registration, invoice delivery, fraud prevention, and marketing must be identified. One activity can use multiple datasets; one dataset can be used in multiple activities. This relationship can be stored using a junction table or list fields. If there is only a single row "customer data" for all purposes, it is very hard to detect unintended reuse.

### Principles for defining dataset boundaries

- Group fields that share relatively similar **purpose, owner, accessors, storage location, and processing cycle**.
- Split into separate records if data has significantly different legal conditions, sensitivity levels, recipients, or retention periods.
- Link derived data, copies, and reports using reference IDs; do not assume they always share the same legal basis or retention period as the source.
- Store **metadata**, avoiding copying customer records, tokens, or secret values into the inventory.
- When unsure whether to split, choose a data granularity sufficient to make decisions and test, document the assumption, and review it later.

## 5. What should a data inventory record contain?

Minimum information must serve **discovery, operations, and privacy**, rather than hoarding as much metadata as possible. Key fields can be rolled out first and then expanded according to risk.

### 5.1. Identification and accountability fields

| Field | Meaning | Illustrative example |
| --- | --- | --- |
| **Inventory ID** | Unique, stable identifier to link diagrams, tests, and documentation | INV-REG-001 |
| **Dataset name** | Clear, content-descriptive name rather than just a table name | Seminar registration |
| **Description and scope** | What the dataset includes and excludes | Name, email, ticket code; excludes payment |
| **Business owner** | Person accountable for the business purpose and lifecycle | Event operations lead |
| **Technical custodian** | Team/person knowing locations, flows, and control implementation | Backend/Data team |
| **Storage/processing system** | Service name, environment, and subsystem | Registration API, primary database |
| **Status and evidence** | Verified/unverified, review date, supporting evidence | Confirmed via data flow and schema review |

### 5.2. Privacy protection fields

| Field | Question to answer | Illustrative example |
| --- | --- | --- |
| **Data subject group** | Whom does the data relate to? | Attendees, third-party ticket buyers |
| **Personal data category** | Does it contain direct/indirect identifiers, sensitive data, or inferred data? | Email, ticket code, attendance status |
| **Data source** | Entered by individual, provided by another party, observed by device, or inferred by system? | Registration form or person registering on someone's behalf |
| **Processing activity and purpose** | Why is the data obtained and used? Are there secondary purposes? | Send tickets, confirm attendance; marketing is a separate purpose |
| **Basis and processing conditions** | Under applicable regulations, which basis/conditions have been verified? | Unverified — route to Legal/Privacy |
| **Transparency and data subject rights** | Where is the notice? When a request arrives, how are records located? | Notice on form, support channel |
| **Recipients / sharing** | Who receives the data, for what purpose, and in which environment or region? | Transactional email provider |
| **Access / classification** | Who can view, edit, export; what protection level applies? | Authorized support staff |
| **Retention / deletion** | Duration, start trigger, deletion scope, and exceptions? | Per approved policy; includes copies |
| **Controls and risks** | Which controls apply and what unresolved points need assessment? | Restrict list exports, reduce logging, verify deletion |

Do not automatically fill in **"consent"** for every purpose just because the system has a checkbox. Legal basis, proportionality, individual rights, and response timelines must be determined according to applicable law and actual circumstances. The inventory should have an **unverified** status rather than fabricating legal conclusions without evidence.

### 5.3. Metadata reliability must also be managed

For each critical piece of information, record the source of evidence: running configuration, schema definition, controlled API snapshot, approved documentation, contract, or owner confirmation. Distinguish:

- **Declared:** The owner or documentation asserts the data/flow exists.
- **Observed:** A tool or review activity observed actual metadata/flows.
- **Verified:** An authorized person reconciled both source and purpose and resolved discrepancies.
- **Unverified / stale:** Not yet confirmed or past the scheduled review date.

Do not mechanically use these statuses to prove compliance. They indicate the reliability level of the **inventory** so the governance team knows what still requires verification.

## 6. How does the data inventory connect to the data lifecycle?

~~~mermaid
flowchart LR
    A["Define purpose<br/>and necessary data"] --> B["Collect from individual<br/>or other source"]
    B --> C["Store / process<br/>and enforce access control"]
    C --> D["Share / analyze<br/>and derived data"]
    D --> E["Retain and<br/>review retention periods"]
    E --> F["Delete, anonymize<br/>or other valid disposition"]
    I["DATA INVENTORY<br/>identifiers, owner, flows,<br/>subject groups, retention"] -.-> A
    I -.-> C
    I -.-> E
    F --> G["Verify logs, copies,<br/>backups, and recipients"]
~~~

When a dataset is entered into the inventory, cataloging helps ask Privacy by Design questions at **every stage**:

| Stage | Questions using the inventory to check |
| --- | --- |
| Purpose and design | Does equivalent data already exist for the same purpose? Can fields be reduced, identifier creation avoided, or data aggregated? |
| Collection | Is the data declared with the right source and data subject group? Does the associated notice reflect reality? |
| Processing | What access permissions are needed? Is data unexpectedly entering logs, telemetry, or staging? |
| Sharing | Which datasets are sent to recipients? Which contracts and processing conditions need verification? |
| Retention | Which purpose is the retention period tied to? Where are expiration jobs, triggers, exceptions, and copies? |
| Data subject rights | By which key is an individual's data located across systems; is other people's data at risk of disclosure? |
| Deletion/anonymization | Has the action reached downstream systems and vendors? Is there a risk of restoring deleted data? |
| PIA/DPIA | Which groups of people are affected, at what scale, what sensitive data, inference activities, and risks arise? |

An inventory needs to be **linkable**, and does not necessarily have to store all evidence directly inside it. For example, the inventory keeps reference IDs linking to contract documents, flow diagrams, retention schedules, PIA decisions, and test cases, while access permissions to detailed documents remain controlled.

## 7. Data discovery sources: looking beyond the database

In practice, a large portion of personal data resides **outside primary business tables**. During discovery, use multiple sources to reduce blind spots.

| Source group | Things to inspect | Privacy considerations |
| --- | --- | --- |
| Relational / NoSQL databases | Schemas, collections, event tables, key relationships, replicas | Technical keys or JSON fields may contain identifiers |
| Object storage, folders, and files | CSVs, JSON exports, images, documents, attachments | Files may contain multiple data subjects or sensitive data |
| APIs, message queues, and ETL | Request/response schemas, events, topics, jobs, data pipelines | Data may be transmitted without persisting long at the source |
| Logging, monitoring, and analytics | Request logs, traces, crash reports, user sessions, tracking SDKs | Avoid raw payloads containing emails, tokens, addresses, or sensitive data |
| Cache, search indexes, and backups | Redis, search indexes, snapshots, recovery copies | Must understand retention time, deletion, restore, and resurrection risks |
| SaaS and third parties | CRM, email, payments, shipping, support, cloud, AI tools | Verify purposes, recipients, processing locations, and deletion/return capabilities |
| Dev/test/staging environments | Test data, dumps, test accounts, data copied from production | Do not assume non-production environments contain no real data |
| Personal machines and manual processes | Exports, spreadsheets, email attachments, sync tools | Easy to miss access permissions and lifecycle when staff change |
| Unstructured content | Emails, chats, tickets, images, video, audio, PDFs | May contain data of individuals who do not use the service |
| Inferred/derived data | Risk scores, predictions, segments, vectors/embeddings | May relate to individuals and create new impacts |

**Safe practice principle:** Prioritize **metadata, configurations, schema descriptions, service lists, API documentation, and owner verification**. If content sampling is needed to identify data types, perform it under existing authorization, in a controlled environment, with limited quantity, masked data, and without putting real personal values into the inventory or training materials. Do not run broad scans on sources you are not authorized to access.

### Tools can assist, but do not replace people

Organizations can use metadata extraction scripts, data catalogs, data classification, API traffic observation, sensitive field discovery tools, and request management workflows. Automated results often have **false positives/false negatives**: a field named "comment" may contain personal data even if the scanner does not label it; conversely, an "email_template" column may contain only message templates.

Therefore, automated results require someone who understands the context to verify and add **purpose, data subject groups, retention periods, and recipient relationships**.

## 8. Process for building a data inventory from scratch

### Step 1 — Choose boundaries and priorities

Define the scope: one product, process, environment, or the entire organization. Prioritize systems containing personal data, sensitive data, external sharing, tracking/inference activities, groups facing difficulty exercising rights, or places where discrepancies previously occurred. Document what is out of scope and why; avoid claiming a "complete" inventory when only one team has been surveyed.

**Output:** scope list, inventorying objective, priority order, accountable owners.

### Step 2 — Find business owners and system custodians

Product explains purpose and needs; Engineering/Data knows schemas and pipelines; Security controls permissions; Operations knows logs/backups; Legal/Privacy verifies required obligations. A row without an owner easily becomes stale after staff changes.

**Output:** contact list and update rules.

### Step 3 — Compile the initial list of systems and datasets

Combine team interviews with existing technical information. Do not only ask "Which databases exist?" but also ask "Where is data exported?", "Which SDKs exist?", "Who receives data via API?", "Where are backups and logs stored?", "Does anyone email lists or download files?".

**Output:** draft dataset-level inventory tagged with storage locations, sources, and owners.

### Step 4 — Classify data and data subject groups

Record key field categories: identifiers, contact, behavioral, location, financial, health, biometric, inferred data, and other contextual information; identify whom the data relates to. The person entering the data is not necessarily the only data subject. Classify protection levels per applicable policies and frameworks, noting unclear points.

**Output:** data subject groups and sensitivity attributes for each dataset.

### Step 5 — Connect sources, destinations, and processing purposes

For each ingress/egress point, record **source → destination → data type → purpose → accountable party → transfer method → whether data remains stored**. If information is transformed or copied, link the derived record to the source record. This step connects the inventory to the data map and lineage.

**Output:** flow diagram and recipient catalog; additions for copies and secondary processing locations.

### Step 6 — Determine retention duration, deletion method, and data subject rights

Collaborate to record approved retention policies or mark as needing verification, retention start trigger, exceptions, deletion job types, target locations for execution, and verification approach. Check whether a person without an account can appropriately exercise rights, or whether a record containing multiple people's data risks exposing others' data on export.

**Output:** retention/deletion matrix and method for locating data related to a data subject.

### Step 7 — Reconcile against systems and check completeness

Compare declarations against reality via schemas, configurations, pipelines, APIs, and observed metadata. Prioritize reviewing **high-risk flows** and areas with signs of discrepancy. Confirm evidence, inspection date, verifier, and open items; do not record "no personal data" simply because none has been found yet.

**Output:** inventory with verified/unverified statuses, evidence links, and action item list.

### Step 8 — Publish internally, attach change control, and maintain

Store the inventory in a location with access control and a revision mechanism. Any change in purpose, data fields, SDKs, pipelines, third parties, storage locations, or retention periods must trigger an update. Attach an inventory update task to the design/release checklist rather than waiting for an annual inventory campaign.

**Output:** authoritative baseline for reference, record-level owners, review cadence, and rules for handling legacy data.

~~~mermaid
flowchart TD
    A["Scope and priority levels"] --> B["Owners / points of contact"]
    B --> C["Discover systems and datasets"]
    C --> D["Classify data and data subjects"]
    D --> E["Flows / recipients / purposes"]
    E --> F["Retention, rights, deletion"]
    F --> G["Reconcile evidence and review"]
    G --> H["Publish internal inventory"]
    H --> I{"Data or processing<br/>activity changed?"}
    I -->|"Yes"| C
    I -->|"Not yet"| J["Scheduled and risk-based review"]
    J --> G
~~~

## 9. End-to-end example: inventory for a seminar registration application

Suppose users enter their name, email, and desired event. The system generates a ticket code, sends an email via a provider, writes operational logs, and aggregates attendance counts. In some cases, a buyer registers on behalf of someone else.

### 9.1. High-level flow diagram

~~~mermaid
flowchart LR
    U["Registrant<br/>or proxy registrant"] --> F["Registration form"]
    F --> A["Registration API"]
    A --> DB[("Registration store")]
    A --> Q["Ticket delivery queue"]
    Q --> M["Email provider"]
    A --> LOG["Operational logs<br/>data-minimized"]
    DB --> P["Aggregation job"]
    P --> R["Aggregate report"]
    DB --> BK["Backups"]
~~~

### 9.2. Initial inventory table

| ID / dataset | Data and data subject groups | Purpose | Storage / recipients | Items remaining to verify |
| --- | --- | --- | --- | --- |
| **INV-REG-001: Event registrations** | Name, email, ticket code, status; attendees, proxy registrant if any | Create registration and support ticket check-in | Registration DB; authorized operations team | Basis, notice to individuals registered by proxy, retention period |
| **INV-MAIL-002: Ticket delivery** | Recipient address, message body, ticket code; email recipients | Send confirmation and event updates | Queue; email provider | Vendor retention policy, access rights, deletion mechanism |
| **INV-LOG-003: API logs** | Timestamp, request ID, status, IP if actually needed; visitors/users | Troubleshoot errors and protect operations | Logging platform, operations support | Whether payload is logged, retention period, and identifier minimization |
| **INV-STAT-004: Attendance report** | Counts per session, possibly derived data | Aggregate attendance demand statistics | Reporting store; analysts | Is data sufficiently aggregated or linkable back to individuals? |
| **INV-BACKUP-005: Registration backups** | Copies of DB fields | Recover data upon incident | Restricted-access backup store | Rotation schedule, lifespan, handling when restoring after a deletion request |

**Unverified cells are not blanks to be filled with defaults.** Responsible owners must gather evidence and decide based on purpose, operational obligations, and applicable law. There is no single retention period universally valid for every data type and organization.

### 9.3. Distinguishing copies and processing activities

For example, an email may be sent from **INV-REG-001** to **INV-MAIL-002**. That is a flow and may be a processing activity tied to the "ticket delivery" purpose. **INV-BACKUP-005** is a recovery copy of registration data, not a completely independent business purpose, yet it must be inventoried because it affects retention, access, and recovery. **INV-STAT-004** may be aggregate data with low identifiability; actual fields and linkability still need to be checked before drawing conclusions.

If an attendee requests data deletion where permitted, the system must examine all related records, target locations requiring action, and valid exceptions. The inventory helps identify **destinations and points of contact**, while actual deletion requires separate technical flows, testing, and verification.

## 10. Applicable inventory record template

The following YAML example uses only **metadata and simulated data**, containing no real personal data. Field names are suggested learning examples, not a mandatory standard or the only possible structure.

~~~yaml
inventory_id: INV-REG-001
dataset_name: "Event registrations"
description: "Registration records and ticket codes"
status: "verified"
verification:
  verified_by_role: "Data owner + Engineering"
  evidence: "Schema review / API flow / process owner confirmation"
  reviewed_at: "<YYYY-MM-DD>"
business_owner: "Event Operations"
technical_custodian: "Registration Engineering"
processing_activities:
  - id: ACT-REGISTER
    purpose: "Create registration and verify tickets"
    legal_basis_status: "pending_privacy_review"
data_subject_groups:
  - "Attendees"
  - "Proxy registrants if related data is stored"
data_categories:
  - "Display name"
  - "Contact email"
  - "Ticket code"
  - "Registration status"
sources:
  - "Registration form"
  - "Proxy registration API"
stores:
  - system: "Registration database"
    environment: "production"
  - system: "Backup storage"
    role: "recovery_copy"
data_flows:
  - destination: "Transactional email provider"
    purpose: "Deliver tickets"
    fields: ["Contact email", "Ticket code"]
    verification_status: "pending_vendor_check"
access:
  classification: "personal_data"
  allowed_roles: ["Event support with approved scope"]
retention:
  policy_reference: "pending_approval"
  start_event: "event_end"
  duration: "pending_approval"
  deletion_scope: ["primary", "index", "derived_copies", "downstream"]
  backup_handling: "pending_operational_design"
data_subject_requests:
  intake_channel: "Privacy/Support channel"
  lookup_method: "approved identity and registration correlation"
risk_notes:
  - "Proxy registrant may differ from attendee"
  - "Need to verify data retained by vendor after sending email"
review_triggers:
  - "new_data_field"
  - "new_purpose"
  - "new_vendor"
  - "retention_change"
~~~

### Reading the template properly

Columns such as **business owner**, **data category**, **source**, **store**, **retention**, and **status** are baseline metadata. The **processing_activities** column links the dataset to activities with specific purposes; do not lump a single default processing basis across all purposes. **Data flows** lists major sharing points, while detailed flow maps may be stored separately. **Review triggers** turns the inventory into a living document.

In practice, if the system already has a data catalog, it is not necessary to manually duplicate metadata. The two systems can be linked by ID while managing additional privacy fields in an appropriate place.

## 11. From inventory to rights execution, retention, and impact assessment

### 11.1. Locating data when an individual submits a request

Suppose a person requests to know what information the organization processes about them. The inventory helps start with **data subject group, datasets, activities, correlation keys, and storage locations**. Then authorized systems verify identity, scope of rights, and exceptions; locate records; avoid disclosing others' data; fulfill/respond to the request per applicable regulations; and retain appropriate minimal evidence.

Do not put the requester's email, ID number, or secret keys into a shared inventory table. The inventory describes **valid lookup methods**, rather than becoming another store of personal information.

### 11.2. Retention and deletion

A practical retention rule needs a **purpose, start trigger, verified duration, expiration action, accountable owner, exceptions, and verification method**. A dataset for invoicing and a dataset solely for visit counting may have different rules. The inventory records where to check and links to policy; it does not execute deletion itself.

Note difficult points: logs; previously exported CSV files; search indexes; caches; backups that cannot be modified record-by-record immediately; data copies at vendors; and derived data that may still relate to individuals. In restore procedures, controls are needed so validly deleted records do not automatically return to active use.

### 11.3. Sharing and impact assessment

A new recipient, behavioral tracking SDK, predictive model, or data transfer to a new location must trigger an inventory update. From there, teams can assess **purpose, necessity, data subject groups, data categories, recipients, mitigation mechanisms, transparency, individual rights, and risks**.

A PIA or DPIA may be required depending on risk level and the applicable legal framework. The inventory is an input; PIA/DPIA documentation also requires impact analysis, proportionality, mitigation measures, accountability, and residual risk decisions.

### 11.4. When an incident occurs

If a store is accessed without authorization, the inventory helps quickly identify **data categories, data subject groups, systems, and points of contact to coordinate**. However, incident scope must be investigated from actual evidence; do not infer the number of affected people solely from total record counts described in the inventory. Security coordinates technical investigation; Legal/Privacy assesses relevant obligations; Product/Support assists communication per approved decisions.

## 12. Who builds and who maintains the inventory?

A pragmatic collaboration model:

| Role | Primary responsibilities |
| --- | --- |
| **Product / Business owner** | Describe activities, purposes, rationale for needing data, affected groups, and proposed changes |
| **Engineering / Data owner** | Confirm datasets, sources, schemas, pipelines, storage locations, copies, lookup and deletion methods |
| **Security** | Assess protection levels, access permissions, weaknesses, logs/backups, and security controls |
| **Legal / Privacy** | Review processing basis/conditions, transparency, data subject rights, sharing, retention, and impact assessment needs |
| **Operations / SRE** | Verify runtime environments, backups, incidents, logs, data rotation, and technical vendors |
| **QA / Support** | Verify actual behavior, data subject requests, proxy entry scenarios, and execution evidence |
| **Data governance / inventory coordinator** | Define fields, IDs, evidence standards, statuses, edit permissions, and review cadence |

**A business owner is accountable for the accuracy of the record**, which does not mean they personally verify every legal condition, schema, or technical control. Teams are responsible for evidence within their domain of expertise. Depending on the organization, one person may wear multiple hats and approval workflows may vary.

### When is an update needed?

Not only when requested by an audit. Update when:

1. Adding collected fields, or changing data meaning or structure.
2. Adding a new purpose, inference algorithm, report, or AI use case.
3. Adding a partner, vendor, API, or SDK; changing storage/processing regions.
4. Migrating data, changing architecture, creating a new derived store, cache, or analytics tool.
5. Changing retention periods, deletion processes, backup vendors, or recovery methods.
6. Discovering unexpected data in logs, tickets, exported files, or test environments.
7. Legal requirements, internal policies, or impact assessment conclusions change in ways that affect inventory content.

Each change should link to a ticket, PR, business request, or approval record. After the change, verify **which inventory records and data flows are impacted**; do not merely update a generic service description.

### Quality metrics you can use

| Metric | Useful interpretation | Limitations |
| --- | --- | --- |
| **Coverage across identified systems** | How many in-scope systems have an inventory record and owner | Does not prove all out-of-scope systems have been discovered |
| **Percentage of recently verified records** | Number of records with evidence within the review period | "Verified" is only meaningful when sufficiently reliable sources are checked |
| **Percentage of records missing owner/purpose/retention** | Governance gaps requiring remediation | Do not encourage filling fields arbitrarily just to hit targets |
| **Number of unverified sharing flows** | Unclear recipients and conditions needing prioritization | Needs risk tiering, not just counting |
| **Time to reflect changes in inventory** | Degree of integration with releases and operations | Fast updates that are inaccurate still cause harm |
| **Percentage of reconciled discrepancies resolved** | Ability to detect and resolve drift | Must record scope and reliability of discovery methods |

Metrics help steer the work; they do not by themselves certify compliance.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "A data inventory is just a list of tables and columns." | Misses purpose, data subjects, recipients, retention, and deletion | Add business/privacy metadata and link data flows |
| "Without email there is no personal data." | Loses track of device IDs, inferred data, IDs with mapping tables | Assess direct and indirect identifiability |
| "Only inventory the production database." | Misses logs, SaaS, exports, test environments, backups, and unstructured data | Survey all processing points and copies in scope |
| "The same data type has the same retention period." | Keeps data too long or deletes data legally required to be retained | Tie purpose and retention conditions to each activity/dataset |
| "Set all legal fields to consent." | May misstate legal basis and obscure other purposes | Have Legal/Privacy verify per applicable framework; mark pending when unclear |
| "Automated scanners already found all the data." | Misses free-text content, SDKs, unlogged flows, or mislabeled fields | Combine tools, owner interviews, evidence, and contextual checks |
| "The inventory must contain real sample values to be useful." | Creates another store of personal data, increasing risk | Store metadata and simulated data; control any sampling operation |
| "Filling it out once is enough." | Every release causes documentation to drift from reality | Tie updates to changes and periodic reviews |
| "The inventory replaces ROPA, DPIA, or request handling." | Lacks obligation analysis and actual operational execution | Use inventory as input and link corresponding records/workflows |

## 14. Hands-on exercise: build a minimal inventory for a food delivery service

**Context:** A food delivery app receives orders from customers, stores recipient addresses (which may differ from the buyer), sends delivery data to drivers, processes payments via a partner, and stores support tickets. The app has a behavioral analytics SDK, API logs, and backup snapshots. The product team plans to add dish recommendations based on history.

### Tasks

1. **Define scope:** List the systems and at least six datasets that should be inventoried. Which data subject groups may not necessarily have accounts?
2. **Create metadata:** For the three most critical datasets, fill in ID, owner, data subject group, data category, source, purpose, storage/recipients, retention, and verification status.
3. **Draw flows:** Show customer/buyer → app → order processing → delivery unit/payment partner → logging/analytics, including where data may be copied.
4. **Find blind spots:** Name at least four places where data may still exist after an order ends.
5. **Privacy by Design:** Propose three ways to reduce collection or risk, including controls for recipient addresses and SDK events.
6. **Purpose change:** Assess which fields or relationships in the inventory must be updated for the dish recommendation feature; state Legal/Privacy questions to verify.
7. **Data subject rights:** Describe how to locate data of a recipient who has no account without disclosing the buyer's payment information.

### Reference guidance

Datasets may include order records, delivery details, payment transactions or payment reference IDs, support history, analytics events, API logs, backups, and derived recommendation data. Data subjects may include buyers, recipients, drivers, support staff, and unauthenticated guests.

Blind spots commonly include data at the delivery partner, backups, search indexes, CSV files, analytics tools, and logs. Reduce risk by sending drivers only necessary fields, restricting address visibility after delivery, excluding email/phone from SDKs if unnecessary, using aggregate data where sufficient for purpose, and defining retention rules per activity.

For the dish recommendation feature, review the new purpose, derived data, retention period, notice/processing conditions, and affected individuals. Mark unverified points as **pending review**; do not infer that having transaction data automatically permits personalization.

### Completion rubric

Self-assess on a 0–2 scale (0: not yet able; 1: able with guidance; 2: perform independently and explain with evidence):

| Competency | Sign of achieving level 2 |
| --- | --- |
| Scope definition | Identifies data outside the primary database and individuals without accounts |
| Record design | Each dataset has ID, owner, purpose, data subjects, source, and storage locations |
| Flow tracing | Connects datasets to real systems and recipients, including copies |
| Privacy lifecycle | Identifies questions to answer for retention, individual rights, and deletion |
| Reliability | Distinguishes verified from needing verification and assigns points of contact |
| Maintenance | Names inventory update triggers when adding SDKs/purposes/partners |

Maximum score **12**; a practical target may be **10/12** without leaving purpose, data subjects, recipients, or lifecycle completely blank. This is a self-study rubric, not a compliance certification.

## 15. End-of-lesson self-check questions

1. On what core question does a data inventory differ from a data flow map?
2. Why is a list of tables in production insufficient for privacy protection?
3. Why should dataset records be linked to **processing activities and purposes**, rather than only attaching system names?
4. What forms of data can be personal data even without a name or email?
5. How does an inventory help process deletion requests, yet remain insufficient on its own to prove complete deletion?
6. What should be recorded when it is unknown how long a vendor retains data copies?
7. During discovery, why should real personal values not be copied into the inventory spreadsheet?
8. Which product changes require reviewing the inventory?
9. Why cannot an inventory completely replace a ROPA or PIA/DPIA?
10. How do business owners and technical custodians contribute different information?

**Answer hints:** Inventory tells what exists and governance metadata; data map explains flows between points. Need to inventory logs, caches, files, SaaS, vendors, and backups; assess indirect identifiability. Purpose determines necessity, processing conditions, and retention; deletion requires separate execution/verification. Unknown points must record status, owner, and evidence to collect. Update when sources, purposes, data, storage locations, recipients, retention policies, or deletion methods change. ROPA/DPIA have distinct purposes and contextual requirements.

## 16. Key takeaways and application

**A data inventory is an owner-assigned, evidence-backed catalog of data being processed by an organization, especially personal data and its relationships to purposes, affected individuals, systems, recipients, retention, and deletion.** It bridges business needs with technical understanding, risk governance, and privacy protection.

When starting a project, pick a real feature, create **5–10 inventory records using metadata**, find commonly overlooked flows and copies, flag unverified items, and review with Product, Engineering, Security, and Legal/Privacy. Keep updating it with every product change. Once the inventory is sufficiently reliable, the team has a concrete basis to collect less, be more transparent, limit sharing, support data subject rights, retain/delete appropriately, and assess privacy impacts.

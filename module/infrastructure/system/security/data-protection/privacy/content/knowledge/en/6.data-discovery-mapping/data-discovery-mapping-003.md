# Identifying Sources, Destinations, and Data Paths

> **Chapter:** Data Discovery and Mapping  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Focus:** Locate exactly where personal data is created or received, identify all destinations, and describe every hop of transmission, processing, copying, transformation, sharing, retention, and deletion.

A product team knows customer data sits in the accounts database. Upon receiving a deletion request, they delete the record there and believe the task is complete. However, the same data may still reside in the CRM, analytics tools, partner exports, access logs, search indexes, and backups. If an organization only knows the **primary storage location**, it cannot explain where data has gone, who is using it, and how to fulfill individual requests across all systems.

That is why **data discovery and mapping** is the foundation of privacy governance. A reliable map must answer three questions: **where data comes from (sources), where it goes (destinations), and which paths it takes (data flows)**. It must also record **why the data is processed, who is accountable, how the data has changed, and when it must be deleted**.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, this skill operationalizes explicit processing purposes, data minimization, transparent notice, Privacy by Design, sharing governance, retention and deletion, data subject rights support, and privacy impact assessments.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **data sources, collection points, ingesting systems, data stores, recipients, final destinations, transmission paths, and transformations**.
2. Read and independently construct a Data Flow Diagram (DFD) for a process involving personal data.
3. Distinguish **data inventory**, **data flow mapping**, and **data lineage**; know when to use each perspective.
4. Detect commonly missed paths such as SDKs, API gateways, logs, queues, caches, exported files, SaaS services, and backups.
5. Gather evidence from design documents, running systems, and business contacts to verify the map.
6. Link each flow to purpose, data categories, party roles, access controls, retention periods, and data subject rights mechanisms.
7. Use the map to evaluate a new feature, trace incidents, and prevent unnecessary sprawl of personal data.

## 2. Sources, Destinations, and Paths: Understanding Exactly What to Find

### 2.1. Data source

A **source** is where data originates or where the system under review receives data from. Distinguish:

- **Business origin:** User enters info on a form; a measuring device generates data; staff create a record; a partner provides a list under an agreement.
- **Immediate upstream technical source:** Service or store sending data into the current step, e.g., API gateway, CRM, event bus, or CSV file on temporary storage.
- **Derived source:** System computing scores, segments, linkages, or inferences from existing data. Inferred outputs can also be personal data.

Within a flow, system A may be the **destination of data from the browser**, while simultaneously acting as the **source of data sent to system B**. Therefore, "source" and "destination" must be recorded **per hop or per processing activity**, rather than assigning a static label to the whole system.

Example: The shipping address entered by a customer is the business origin; the order API is the immediate source of the message sent to the shipping service. Recording only "source: order API" drops **how the data was originally collected**.

### 2.2. Data destination

A **destination** is a system, store, service, or recipient to which data is transferred, or where it is accessed or stored. Destinations can be:

| Destination type | Example | Questions to clarify |
| --- | --- | --- |
| **Operational system** | Order database, customer profiles, HR system | Who uses the data, for what purpose, and for how long? |
| **Analytics store** | Data warehouse, data lake, reporting tables | Does it keep direct identifiers or linkability back to individuals? |
| **Temporary storage** | Caches, queues, temporary upload files | How long does data persist and is it deleted properly? |
| **Operational tooling** | Access logs, traces, error trackers, support tools | Does it log payloads, emails, tokens, locations, or URLs containing personal data? |
| **External service** | Shipping, payments, email, analytics SDKs, SaaS | What is the recipient role, fields sent, onward processing, and subprocessors? |
| **Redundant copy** | Backups, multi-region replicas, snapshots | What are retention cycles, access controls, and post-restore handling? |
| **Manual recipient** | Staff receiving files, partners receiving reports | Are recipient accuracy and copying/forwarding controlled? |

A destination **does not have to store data long-term**. For example, a fraud-check tool may receive data briefly and return a verdict; the flow sending data to that tool still needs to be mapped.

### 2.3. Data path / flow

A **path** is the sequence of hops data traverses from a source to one or more destinations. At each hop, activities may occur:

1. **Transmission:** API call, webhook, message queue, database sync, exported file, or email.
2. **Ingestion and validation:** Source authentication, schema validation, field filtering, authorization, and error handling.
3. **Transformation:** Normalization, joining, splitting, hashing, pseudonymization, aggregation, classification, or inference.
4. **Storage or copying:** Writing to tables, creating indexes, backups, caches, logs, analytics copies.
5. **Sharing or access:** Other systems subscribing to events, staff exporting reports, partners ingesting data.
6. **Disposition:** Deletion, anonymization when conditions are genuinely met, or continued retention under valid obligations.

A path can **branch**. A linear map like "browser → API → database" is usually incomplete when the same request also produces logs, traces, telemetry, or queued messages.

### 2.4. Practical terminology

| Term | Meaning in mapping |
| --- | --- |
| **Upstream / downstream** | System at an earlier / later hop relative to a specific system or processing step |
| **Ingress / egress** | Point where data enters / exits a system, network zone, or governance boundary |
| **System of record** | Source managing authoritative business records; does not imply it is the only copy |
| **Source of truth** | Preferred reference source when multiple systems hold differing data; must be defined per data type |
| **Sink** | Receiving endpoint or where data terminates within a flow under review |
| **Transformation** | Operation producing new fields, formats, structures, or derived data |
| **Trust boundary** | Boundary between domains with different permissions, accountable parties, or trust levels |
| **Lineage** | Trail of provenance, transformations, and dependencies of data across systems |

## 3. Distinguishing Inventory, Flow Map, and Lineage

These three tools complement one another while answering different questions.

| Tool | Primary question | Unit of record | Example output |
| --- | --- | --- | --- |
| **Data inventory** | Which data categories is the organization processing, in which systems? | Dataset, table, application, owner, data category | "CRM stores customer emails and interaction history" |
| **Data flow map** | From which source to which destination is data transferred, via what path, and why? | A transfer hop, activity, and party relationships | "Checkout API sends name and address to delivery service" |
| **Data lineage** | From which source was a field or report created, how was it transformed, and what does it depend on? | Table/column/field dependencies, transformations, versions | "Customer segment table pulls from order_items + customer_accounts" |

**Inventory** tells where to look. **Flow mapping** tells where data has moved or can move. **Lineage** helps trace a field or profile backward to its source and forward to see which places are affected by source changes.

In privacy protection work, these three views must connect to answer: "In which systems does precise location data appear, where was it inferred from, does it reach any vendors, and upon a deletion request which copies must be handled?"

### 3.1. Granularity of the map

A map can be built across multiple layers:

- **Business layer:** Registration program, order fulfillment, customer support, user research.
- **System layer:** Applications, API services, databases, SaaS, partners.
- **Flow layer:** API connections, events, sync tables, exported files, dashboard viewing permissions.
- **Data layer:** Data categories or specific fields, e.g., email, user ID, address, token, location.
- **Transformation layer:** Joining rules, cleansing, hashing, aggregation, categorization.

It is unnecessary to describe every packet byte. Choose granularity **sufficient to identify purpose, data scope, recipients, risks, and controls**. For highly sensitive fields or high-risk flows, column- or attribute-level lineage may be needed.

## 4. Setting Boundaries and Defining Scope Before Discovery

An organization may have hundreds of applications and thousands of data flows. Start from a **business purpose or a verifiable data journey**, then expand in a controlled manner.

### 4.1. Choosing the discovery unit

For example, choose the scope "order processing and delivery":

- **Inputs:** Customer places order, support agent edits address, partner updates status.
- **Outputs:** Delivery request, customer notification, revenue report, operational logs.
- **In-scope systems:** Web/mobile, gateway, order service, database, queue, notification service, and carrier.
- **Stakeholders:** Product owner, engineering, security, data governance, partners, legal/privacy.
- **Exclusions to document:** For instance, accounting reports are treated as a downstream flow to be analyzed in the next cycle; do not assume that flow does not exist.

Record the **date and inspected environment** (production, staging, or development), as actual flows may differ. Architecture documentation from a test environment is insufficient to represent real production data.

### 4.2. Starting from personal data

Certain types of data should be prioritized during discovery:

- Direct identifiers: full name, phone number, email, government ID numbers.
- Linkable identifiers: user ID, cookie ID, device ID, customer code.
- Financial, health, location, biometric data, or sensitive information depending on legal context.
- Transaction history, behavior, app events, and inferences about individuals.
- Authentication credentials: passwords, tokens, secret keys, or session IDs; require strict controls and must not be copied into mapping records.

Relevance to an individual must be assessed in the **context of linkability**. Pseudonymized data can still be personal data if the organization or another party can re-identify individuals using supplementary information. Do not claim "anonymous" merely because the name column was removed.

## 5. Process for Discovering Sources, Destinations, and Each Hop

### Step 1 — Identify the activity purpose and owner

State clearly why data is processed and which team holds business accountability. For example, "confirm and deliver orders" is more specific than "improve operations". Identify who has authority to change purpose, data categories, or recipients. Do not infer controller or processor roles solely from a vendor name.

### Step 2 — List data creation and ingestion points

Follow the actual journey: input screens, forms, APIs, events, batch imports, partners, customer support, automated integrations. Interview operators to uncover manual flows often absent from technical diagrams.

For each collection point, determine:

- Is data directly provided by the user, automatically observed, or inferred from existing data?
- Are the technical source and business origin the same?
- For what purpose is data collected; how are affected individuals informed?
- Are there an appropriate processing basis and sharing conditions under applicable rules?

### Step 3 — Find all forwarding hops and copies

Cross-check multiple angles: endpoints, events published to a bus, consumers, webhook configs, ETL/ELT jobs, sync schedules, backup configs, export jobs, vendor accounts, and manual transfer channels.

At each connection, ask: **who is the sender, who is the receiver, which fields pass through, and does the receiver store or forward them further?**

### Step 4 — Mark transformations and data linkages

Identify operations:

- Normalization: splitting full names, reformatting phone numbers, standardizing timestamps.
- Linking: joining user ID with orders, cookie with account, email with CRM.
- Pseudonymization: replacing direct identifiers with an ID backed by a lookup table.
- Aggregation: from individual events to daily or group counts.
- Inference: predicting preferences, risk tiers, frequent locations.

An inference output table may still need to be treated as personal data even without the original input fields. The map should show **provenance relationships and where derived data is stored or shared**.

### Step 5 — Record purpose, roles, and trust boundaries

Each flow needs an assigned reviewer. Especially flag where data crosses from internal systems to SaaS, independent partners, or subprocessors; where environments or storage regions change; and where access permissions shift significantly.

**Technical boundaries** and **legal boundaries** do not always align. An internal system may process data for a different purpose; a single vendor may operate multiple services with different roles per activity.

### Step 6 — Check actual state and store evidence

Do not rely solely on design docs. Compare diagrams against API contracts, system configurations, **masked** sample messages, event catalogs, database schemas, access permissions, and traffic inspection results in authorized environments.

Tag which flows are **verified**, **newly declared by system owners**, or **still uncertain**. When access is not permitted or logs are insufficient, document the limitation and assign a verification task rather than treating "not observed" as "non-existent".

### Step 7 — Add lifecycle, individual rights, and deletion

Each destination needs a retention policy; identify mechanisms for updates, deletion, data return, and contract termination handling. Data subject requests must be traced across primary data, copies, derived data, vendors, logs, and backups within applicable obligations.

### Step 8 — Approve and maintain the map

Business owners, system custodians, and privacy/security leads confirm their respective portions. Establish mandatory review triggers when adding fields, adding SDKs, changing vendors, moving data to new regions, changing purposes, changing retention, or discovering undeclared flows.

Do not treat a once-drawn diagram as permanently valid evidence. **The map is a living document**, requiring an owner, version, verification date, and list of discrepancies to resolve.

## 6. Illustrative Diagram from Origin to Destinations

Example of an e-commerce system processing shipping addresses and order data:

~~~mermaid
flowchart TD
    A[Customer enters shipping info] --> B[Web or mobile app]
    B --> C[API gateway]
    C --> D[Order service]
    D --> E[(Order store)]
    D --> F[Field-minimized shipping message]
    F --> G[Shipping carrier]
    G --> H[Status webhook]
    H --> D
    D --> I[Event bus]
    I --> J[Notification system]
    I --> K[Analytics store]
    C -. Operational metadata .-> L[Access logs and monitoring]
    D -. Trace and error info .-> L
    E -. Controlled backup .-> M[(Backup)]
    K --> N[Aggregate report]
~~~

**Reading the diagram in three tiers:**

1. **Origin:** Customer creates data on the shipping screen.
2. **Path:** App → gateway → order service → store; then branching to delivery partner, event bus, notification system, and analytics.
3. **Additional destinations:** Logs, traces, backups, and reports. These destinations may store data for different durations and at different granularities.

The diagram illustrates **possibilities to investigate**, not an assertion that every system sends data down every branch. For example, the "operational metadata" branch must be verified for whether it actually contains personal data and how long it is kept.

### 6.1. Reading a path at the field level

Suppose `deliveryAddress` appears in the form:

| Hop | How is the data used? | Controls and questions to verify |
| --- | --- | --- |
| Form → API | User submits address to create order | Define purpose, notice, HTTPS, keep address out of URLs |
| API → Order DB | Service stores address for active order | Per-order access control, appropriate retention period |
| Order DB → Shipping partner | Sends address parts needed for delivery | Right recipient, field limits, sharing and onward-use conditions |
| API/Order service → Logs | May record path, error status, sometimes payload | Inspect actual logs, mask or omit detailed data |
| Order DB → Backup | Backed up for recovery | Key management, permissions, retention cycle, post-restore handling |
| Order DB → Analytics store | May have ETL producing regional reports | Check if full address is needed or only region code/aggregates |

If the address is transformed into a **delivery zone** for reporting, record the transformation and determine whether the reporting store can still trace back to individuals. Avoid assuming derived data is anonymous.

### 6.2. Easily overlooked branches

When investigating a flow, also ask:

- Does the gateway or WAF keep request copies in logs?
- Do error-tracking tools capture payloads, headers, or session snapshots?
- Do SDKs automatically append IP, device ID, or URL?
- Does the event bus have little-known consumers or a dead-letter queue?
- Are there copies from production to test environments?
- Are periodic CSV reports sent via email or shared folders?
- Are there re-import, restore, or delayed-sync jobs recreating copies after a deletion request?

For every "maybe" answer, seek evidence. Do not mark a destination "confirmed" simply because it is common in similar architectures.

## 7. Gathering Evidence While Protecting Data

**Data discovery should not become an excuse for bulk-copying personal data into a new place.** Prioritize discovering **metadata and configurations** first; inspect real data samples only with proper purpose, authorization, and safeguards.

### 7.1. Common evidence sources

| Evidence source | What it can verify | Limitations to note |
| --- | --- | --- |
| Business docs, architecture diagrams | Intended purpose, system owners, approved integrations | May be outdated or omit manual flows |
| API schemas, OpenAPI, event schemas | Fields capable of crossing an interface | Does not prove which fields are actually sent in production |
| ETL/ELT configs, sync jobs | Source tables, target tables, schedules, transformations | Manual work or external scripts may still exist |
| DB catalog, warehouse metadata | Tables, columns, data labels, owners | Column names can be ambiguous; automated classification has errors |
| SDK configs, web/mobile, and network | Endpoints and event types transmitted | Behavior depends on environment, version, and user choices |
| Data-minimized connection logs | Endpoints, transfer volume, errors, timestamps | Do not automatically show payloads; absent logs do not prove absent flows |
| IAM, ACLs, and contracts | Access permissions, recipients, intended processing accountability | Granted permissions differ from used permissions; contracts may lag actual behavior |
| System owner and ops interviews | Exports, manual processes, out-of-hours flows, shadow IT | Needs corroboration via configs, process samples, or other evidence |
| Restore and backup procedures | Where copies exist, retention duration, recovery path | Must check cycles and potential for data recreation |

### 7.2. Controlled evidence collection

Do:

1. Use metadata: dataset names, field types, systems, owners, classification labels, and connections.
2. Use synthetic or dummy data to test flows whenever possible.
3. Mask identifiers, tokens, and personal content in illustrations or evidence.
4. Restrict access to discovery documentation because maps can reveal where sensitive data resides.
5. Record evidence source, timestamp, environment, and verifier without attaching unnecessary raw dumps.

Avoid:

- Running `SELECT *` queries and exporting all personal data just to see what columns exist.
- Copying authentication secrets or internal URLs with tokens into documentation.
- Creating test datasets from production without proper basis and safeguards.
- Assuming automated scanner results are 100% accurate; verify high-impact findings.

### 7.3. Confidence levels of findings

Three simple tiers can be recorded:

- **Verified:** Reconciled against active configuration or equivalent evidence in the relevant environment.
- **Declared:** Confirmed by documentation/system owner but not yet technically verified at survey time.
- **Undetermined:** Signals of existence or missing critical information on fields, recipients, or retention period.

Attaching **verification date** and **system version** helps teams know whether the map still reflects current state. Gaps must be assigned to owners rather than disappearing when reports are exported.

## 8. Standardizing Results into a Data Flow Record

A map that only looks visually neat without data and purpose details is hard to govern. Structured records should be maintained for each critical flow.

### 8.1. Fields to include

| Field | Purpose |
| --- | --- |
| `flow_id`, `flow_name` | Identify and explain a flow |
| `business_purpose` | Tie the flow to an approved business purpose |
| `data_origin` | Original source of the information |
| `source_system`, `destination_system` | Two endpoints of a hop |
| `transfer_method` | API, webhook, queue, batch, direct access, export |
| `data_categories` or `fields` | Data types, granularity, sensitivity level |
| `transformation` | Filtering, normalization, joining, hashing, aggregation, inference |
| `controller`, `processor`, `recipient` | Roles of parties in the specific activity |
| `processing_location` | Processing/storage location, if needed to assess obligations |
| `security_controls` | Authentication, authorization, encryption, audit, and access limits |
| `retention`, `deletion_procedure` | Data lifecycle at destination and copies |
| `data_subject_rights_path` | How individual requests are handled to the destination |
| `owner`, `verification_status`, `last_verified` | Maintenance accountability and confidence level |
| `evidence_reference` | Reference to controlled documentation, configs, or review records |

The `processing_location` field should not be oversimplified to one country if data can be replicated to other regions or administered remotely from elsewhere. Actual locations and applicable legal requirements must be verified.

### 8.2. Illustrative YAML record example

~~~yaml
flow_id: "shipping-001"
flow_name: "Send delivery details to shipping provider"
business_purpose: "Fulfill placed orders"
data_origin: "Buyer entered during checkout"
source_system: "order-service"
destination_system: "approved-shipping-provider"
transfer_method: "HTTPS API"
data_categories:
  - "Order reference ID"
  - "Recipient name"
  - "Contact phone number"
  - "Delivery address"
transformation:
  - "Map according to approved field allowlist"
  - "Do not send purchase history or loyalty points"
controller: "Store operator, verify per activity"
recipient_role: "Assess per activity and actual processing conditions"
security_controls:
  - "Service authentication and partner-scoped authorization"
  - "TLS and access key protection"
  - "Do not log full payload in standard logs"
retention: "Per approved retention schedule at each party"
deletion_procedure: "Per defined workflow and obligations"
data_subject_rights_path: "Support team coordinating with vendor"
owner: "Order management team"
verification_status: "declared"
last_verified: "Pending technical verification"
evidence_reference: "Internally managed contract and API docs"
~~~

This is a **learning template**, not real system data or a claim that a shipping partner's role is always a processor. Values must be replaced with evidence, role analysis, and concrete approval decisions. Do not store secrets, real account info, or customer data in the catalog.

### 8.3. One flow can generate multiple dependent records

For instance, `shipping-001` may entail:

- Order service publishing a success event to the event bus.
- Gateway creating an access log with some metadata.
- Shipping partner returning status via webhook.
- Backup store copying order data.

If branches have **different destinations, purposes, or retentions**, represent them as separate provenance-linked flows rather than merging everything into one "share delivery info" row.

## 9. Forward Tracing and Backward Tracing with Lineage

A complete map must support both directions:

**Forward tracing:** Given a source field or input event, find dependent systems/reports/recipients. Useful when changing schemas, adding sensitive data, or responding to breach incidents.

**Backward tracing:** Given a table, report, or inference profile, find the origin and transformations that produced it. Useful for explaining data sources, spotting out-of-purpose use, or verifying accuracy.

### 9.1. Dependency table example

| Source | Transformation | Destination | Is individual linkability needed? |
| --- | --- | --- | --- |
| `orders.delivery_address` | Normalize address | `shipping_requests.address` | Yes, to deliver the right order |
| `orders.delivery_address` | Extract region code | `analytics.region_count` | Possibly no, if aggregated at right level |
| `orders.customer_id` + `orders.items` | Join and sum | `customer_spend_summary` | Yes, if totaled per customer |
| `checkout_events` | Count per day | `checkout_daily_totals` | Identifiers can be stripped if only totals are needed |

A table called a "report" can still contain personal data if each row ties to a User ID or very small group. Actual linkability and inference must be assessed.

### 9.2. Graph traversal mindset

Model-wise, treat **systems and datasets as nodes**, and **flows or transformations as edges**. To find where data may have gone, start at the source node and traverse outgoing edges. To trace a report's origin, traverse incoming edges.

~~~text
Mapped graph example:

checkout_form -> order_api -> orders_db
                         \-> operational_logs
orders_db -> shipping_export -> shipping_provider
orders_db -> analytics_job -> daily_region_report
orders_db -> backup_archive

Forward trace from orders_db:
shipping_export, shipping_provider, analytics_job,
daily_region_report, backup_archive

Backward trace from daily_region_report:
analytics_job, orders_db, order_api, checkout_form
~~~

These are **dependency relationships** and do not by themselves prove that all data in `orders_db` exists in every destination. Tracing a specific field accurately requires column/field-level mapping and transformation rules. Tracing an individual also requires record linkage mechanisms and access-rights checks to avoid exposing data during lookup.

### 9.3. When to use tracing?

- **Schema changes:** If date of birth is added to a shared event, who will receive the new field?
- **Incident response:** An export bucket was left public; from which source did the data come and where else are copies?
- **Deletion requests:** After deleting at the primary source, which systems must receive requests and how is old data prevented from syncing back?
- **Impact assessment:** A new feature wants to join location with purchase behavior; which systems and recipients gain new inference capability?
- **Quality control:** A report has wrong figures; did the error come from source, transformation, or sync schedule?

## 10. Connecting the Map to Privacy Obligations

Data mapping only carries governance value when its outputs help answer questions about **purpose, necessity, transparency, rights, and risks to affected individuals**.

### 10.1. Specifying purpose per branch

Suppose `customer_email` goes to three destinations:

| Destination | Proposed purpose | Privacy check |
| --- | --- | --- |
| Account system | Login and necessary notifications | Is it consistent with account activity and processing basis? |
| Invoicing tool | Deliver transaction records | Are recipient, data scope, and retention period right? |
| Advertising platform | Segmentation and ads | Are there a separate purpose/processing basis, transparency, and appropriate choice for this activity? |

**The same data field** may carry different processing conditions on each branch. Do not use "the user provided their email" as a blanket basis across all paths.

### 10.2. Minimizing collection and sharing

For each edge, ask: Does the destination need the **full field**, **part of the field**, a **reference ID**, **reduced-precision data**, or only **aggregate counts**?

For example, a report on orders by province does not need street addresses and phone numbers transferred. A shipping partner may need full delivery address to fulfill delivery, but does not need loyalty points or full transaction history.

**Privacy by Design** can be expressed through concrete engineering requirements: data contracts with field allowlists, per-recipient authorization checks, scoped identifiers, purpose-separated streams, and outbound payload testing.

### 10.3. Transparency on recipients and processing

The map helps verify whether privacy notices accurately reflect **actual recipients or categories of recipients**, corresponding purposes, and disclosures required under applicable rules.

Internal infrastructure need not be publicized to the point of creating security risk, yet descriptions should not be vague when data is actually used for purposes or shared outside what individuals can understand from the notice.

### 10.4. Controller, processor, and recipient roles

For each flow, determine which party determines **essential purposes and means**, which processes **on behalf of and under instructions**, which has an independent purpose, and whether **joint control** exists. Roles are analyzed **per specific activity**, not inferred from vendor name or mere existence of a contract.

This helps determine who is accountable for notice, coordinating data subject rights, data protection, vendor oversight, and incident handling under relevant laws/contracts.

### 10.5. Retention, deletion, and preventing data resurrection

Each node and edge storing data may have different lifespans:

- Operational databases have retention schedules per record type.
- Queues, dead-letter queues, and caches have separate technical TTLs.
- Logs, traces, and error records have operational/security retention periods.
- Analytics stores, exports, backups, and vendors have their own policies.

The map must record **where deletion is required**, **where retention obligations apply**, **how use is restricted while retained**, and **where deletion-reversal risks exist** from replay, delayed sync, or backup restores.

Do not claim a deletion request is complete everywhere if evidence only confirms deletion in the primary database. State scope and processing status accurately.

## 11. Using the Map for Risk Assessment and PIA/DPIA

A **Privacy Impact Assessment (PIA)** or, under certain legal frameworks, **Data Protection Impact Assessment (DPIA)** helps assess necessity, proportionality, and risks to individuals when processing data. A source–destination–flow map is a critical input because it shows where data goes, how it transforms, and who can access it.

### 11.1. Signals warranting deeper review

| Signal on the map | Assessment question |
| --- | --- |
| Sensitive data traversing multiple systems | Can number of copies, recipients, or granularity be reduced? |
| Location or behavioral data joined long-term | Does it introduce tracking, sensitive inference, or expectation mismatch? |
| One source sending to many SDKs/partners | What is each recipient's purpose? Are retention and onward transfer controlled? |
| One data table serving many purposes | Can teams access and reuse it beyond necessary scope? |
| Customer classification using derived data | Is there risk of inaccurate inference, discrimination, or high-impact decisions? |
| Data crossing multiple jurisdictions | Are there additional transfer and processing obligations? |
| Unidentified owner or retention period | Who is accountable for remediation and demonstrating proper processing? |
| Personal data appearing in logs and support tools | Can logged data be minimized and access restricted? |

Legal triggers for requiring a PIA/DPIA and mandatory contents **vary by applicable legal system**. The map helps spot situations needing assessment, but does not replace legal analysis or impact documentation.

### 11.2. Risks from path changes

A seemingly small architectural decision can alter privacy posture:

- Adding a field to an event with many subscribers.
- Switching an SDK to another provider whose defaults collect more metadata.
- Allowing analysts to query per-customer data stores directly.
- Creating a production clone for testing.
- Using data originally collected for delivery to train recommendation models.
- Moving processing flows to a new storage region or new recipient.

When this happens, update the map and re-check **purpose, processing basis, notice, rights, contracts, controls, and retention** before approving the change.

## 12. Verifying the Map and Maintaining Quality

### 12.1. Comparing "intended" against "actual"

The map should clearly distinguish:

- **Designed flow:** Exists in documentation or intended configuration.
- **Active flow:** Has deployment evidence or actual data transmission within the surveyed scope.
- **Historical flow:** Stopped, yet data remains at destinations, copies, or contracts.
- **Unverified flow:** Has signals or assertions without sufficient evidence.

An integration that stopped sending API requests **does not mean all prior data was deleted**. Conversely, an endpoint in documentation does not prove users actually transmitted data through it.

### 12.2. Quality check rules

| Check question | Sign requiring remediation |
| --- | --- |
| Does every node have a name, system owner, and data categories? | "Shared database" with unclear management |
| Does every edge have source, destination, and purpose? | "Sync" arrow with unclear data types |
| Are hidden branches and transformations included? | No logs/queues/backups despite systems known to use them |
| Is the original business origin described? | Only shows "received from CRM", unknown where CRM got the data |
| Is derived data distinguished from raw source data? | Risk-score table lacking lineage |
| Are party roles and sharing boundaries identified? | A SaaS destination without purpose or accountable party |
| Are retention and rights-handling mechanisms included? | Copies lacking deletion schedule and owner |
| Are evidence and verification dates present? | Only an old diagram with unknown validity |

### 12.3. Useful tracking metrics

Operational metrics can help prioritize checks:

- Percentage of personal-data-processing systems with an **owner** and data classification.
- Percentage of critical flows with **source, destination, purpose, recipients, and verification evidence**.
- Number of flows with unclear purpose, unclear origin, or missing retention period.
- Number of undocumented flows discovered during reviews.
- Number of integration/schema changes updated on the map prior to release.
- Percentage of relevant destinations discoverable during a data request or simulated incident drill.

Do not use "number of arrows on the diagram" as a measure of success. Quality comes from **accuracy, traceability, currency, and actionability**.

### 12.4. Change and update mechanism

~~~mermaid
flowchart TD
    A[Proposed feature or integration change] --> B[Check impact on sources, fields, and destinations]
    B --> C{New flow or purpose?}
    C -- Yes --> D[Update map and assess risks]
    C -- No --> E[Confirm no change to relevant data]
    D --> F[Review purpose, notice, sharing, retention, and rights]
    F --> G[Approve per applicable process]
    E --> G
    G --> H[Deploy and verify actual flow]
    H --> I[Record verification date and accountable owner]
~~~

For high-risk changes, conduct a PIA/DPIA or specialist review per applicable rules before deployment. Do not treat diagrams as a rubber-stamp formality after a feature has already begun sharing data automatically.

## 13. Practical Scenarios

### Scenario A — Discovering an analytics SDK receives extra data

An e-commerce app has a diagram showing only "app → backend → database". During an actual inspection, the team finds the analytics SDK also receives screen-view events, URLs, device IDs, and sometimes email after login.

**Source–destination–path analysis:**

1. **Origin:** User activity in the app; account info linked after login.
2. **Technical source:** SDK embedded in the app; may include fields automatically appended by the library.
3. **Destination:** Analytics provider endpoint and downstream processing stores needing verification.
4. **Path and risk:** Direct client-to-third-party flow absent from the backend diagram, alongside risk of capturing unnecessary identifying info.

**Actions:** Update inventory and map, inspect payloads across usage states, identify recipients and roles, reconcile purpose/notice, strip unnecessary fields, and control retention. Mark unverified branches instead of guessing where the provider stores data.

**Lesson:** Observe actual paths on the **client-app and SDK side**, not only servers directly managed by the team.

### Scenario B — Deletion request fails to reach downstream systems

A customer requests deletion of unneeded information. Engineering deletes it in the account system, yet the email address still appears in the CRM and newsletter tool because both receive copies via sync jobs.

**How to use the map:**

1. From field `account.email`, forward-trace sync flows and target tables.
2. Reconcile each destination against purpose, retention basis, and applicable rights/exceptions.
3. Identify update/deletion flows to CRM, email platform, and derived copies.
4. Check whether sync jobs can **recreate the email after deletion**; design deletion signals or proper versioning.
5. Record execution outcomes and practical limits of backups/vendors.

**Lesson:** Data subject requests must be traced across **all relevant paths**, not only to the original data store.

### Scenario C — Internal report creates sensitive inferences

HR exports a work summary table from multiple apps. The report contains only employee ID and evaluation scores, yet administrators hold a mapping table linking IDs to identities. A new analytics service wants the full table to predict attrition likelihood.

**Analysis:**

- Employee ID is a linkable identifier; insufficient basis to call the data anonymized.
- The report has **sources and transformations** from multiple systems, requiring field-level tracing.
- Attrition prediction is new inferred data that can impact workers.
- The new analytics destination and new purpose require separate review, including risks, recipient role, transparency, and applicable legal requirements.

**Remediation:** Document lineage of input fields and output scores, minimize data where possible, restrict access, consider a PIA/DPIA where appropriate, and govern how outputs are used.

**Lesson:** Maps track not only **copied data** but also **new information inferred** from existing sources.

### Scenario D — Manual exports outside the map

A customer care team downloads CSVs from the CRM to handle urgent requests, saves them temporarily in a shared folder, and emails them to a support vendor. Because this integration uses no API, it never appeared in diagrams.

**Analysis:**

- Technical source: CRM and export file.
- Path: CRM → workstation or staging area → shared folder → email/attachment → vendor.
- Destinations may include workstations, mailboxes, shared folders, downloaded copies, and partner systems.
- Risks: wrong recipients, overly broad file permissions, excess data, lingering copies, and lack of deletion evidence.

**Remediation:** Interview operators, fully document manual flows, determine genuinely needed data and recipient permissions, adopt a managed channel, set retention limits and deletion accountability, and add approval/check processes.

**Lesson:** Automated architecture discovery misses **human-executed flows** unless combined with business process surveys.

## 14. Ready-to-Use Checklist

| Question | Expected evidence or outcome |
| --- | --- |
| Are purpose and scope of the mapped activity stated? | Activity name, business owner, involved systems |
| What is the original source of the data? | Individual provider, generating system, partner, or inference |
| Are immediate sources and destinations recorded per hop? | Flow list with IDs, senders, receivers |
| What are the data categories and granularity on each hop? | Field or data category list, classification labels |
| Are transformations and individual linkability recorded? | Joining, pseudonymization, aggregation, or inference rules |
| Are paths outside core systems considered? | SDKs, logs, caches, queues, backups, exports, SaaS, emails |
| Who is accountable and what are party roles? | Owner, controller/processor/recipient per activity |
| Have purpose and sharing conditions of each branch been verified? | Purpose map, contracts, and appropriate review |
| Can fields, copies, or recipients be reduced? | Minimization measures and contract changes |
| Are retention limits and deletion workflows defined at destinations? | Retention schedule, handling accountability, and verification |
| Is tracing supported when individual requests arrive? | Forward/backward tracing and coordination workflow |
| Has the diagram been compared against running reality? | Evidence, verification status, timestamp/version |
| Is the map protected and updated upon changes? | Document permissions, owner, review workflow |
| Are there risks needing deeper impact assessment? | PIA/DPIA decision or review per rules |

## 15. Common Misconceptions

**"Knowing which table data lives in is enough."** The primary table does not show which recipients received the data, how it transformed, or where copies reside.

**"The data source is always the server sending the request."** The sending server is often only the source of the current hop; the business origin may be a user, partner, or inference.

**"A network diagram replaces a privacy data map."** Network diagrams show connectivity, whereas privacy maps must also record purpose, data categories, recipients, retention periods, and individual rights.

**"It is encrypted, so we do not need to know where data goes."** Encryption aids security, yet does not determine purpose appropriateness, sharing validity, or deletion request fulfillment.

**"Data in logs or caches does not need mapping."** Those copies can contain personal data or secrets; actual contents and lifecycles must be identified.

**"A third party is just a passthrough and needs no assessment."** Receipt, storage, usage, and onward transfer by recipients must be examined against actual activities and applicable rules.

**"Hashed or report data cannot identify anyone."** Linkability and re-identification depend on auxiliary data, mapping keys, granularity, and context.

**"Last year's approved diagram is always accurate."** Adding SDKs, consumers, fields, or vendors renders maps stale; verify periodically and upon change.

**"Seeing no traffic during one check means no flow exists."** A flow may run on a schedule, trigger only on errors, or occur only for certain accounts; survey limits must be stated.

## Conclusion

**Identifying sources, destinations, and data paths** turns scattered processing activities into a **verifiable map**. Sources tell where information originates, destinations tell who or which systems can access it, and paths and lineage explain transmission, copying, transformation, and inference between those points.

A useful map must combine **technical evidence, business understanding, and governance accountability**. By tying each flow to purpose, minimal data, party roles, access rights, notice, retention periods, and mechanisms supporting data subject rights, an organization establishes the basis for **Privacy by Design**, sharing and deletion governance, privacy impact assessments, and incident response across the full personal data lifecycle.

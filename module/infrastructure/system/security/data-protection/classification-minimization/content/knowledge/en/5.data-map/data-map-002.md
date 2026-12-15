# Data Flow Map

## Learning Objectives

After this lesson, learners can:

- Explain what a **data flow map** is and distinguish it from an architecture diagram, data inventory, data lineage, and network diagram.
- Identify components that must be represented: origin sources, external entities, processing steps, data stores, transmission flows, transformation points, copies, and trust boundaries.
- Map from an overview to a detailed level of a feature; describe **data categories, purposes, recipients, sensitivity labels, transmission methods, retention, and responsibilities**.
- Use the map to detect over-collected or over-shared data fields, logging paths containing sensitive data, uninventoried copies, and points needing masking.
- Trace the impact of policy changes, data deletion requests, schema changes, and third-party integrations throughout the lifecycle.

## 1. What Is a Data Flow Map?

A **data flow map** is a structured description of **where data originates, which processing steps it passes through, which data stores or recipients it reaches, and how it transforms along the way**. A good map helps viewers answer all three questions:

1. At which points is data **collected, generated, or ingested**?
2. Through which components is data **processed, copied, transmitted, and shared**?
3. Where is data **retained, used, and deleted**, by whom, and for which purpose?

For example, an ordering app receives name, phone, and delivery address. The API writes to PostgreSQL, generates an event sent via a message broker, a worker calls a shipping partner API, logs record processing outcomes, and the backup system backs up the database. Looking only at the `orders` table, the development team might miss data sitting in retry queues, logs, exported files, or partner systems. A data flow map connects those points into a reviewable processing chain.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, this map is a practical tool for designing **data classification, collection limits, purpose-bound sharing, masking, retention, data deletion, and protection of logs, copies, and test data**. A label such as `RESTRICTED` is only useful if operators know at which points along the flow data carrying that label appears.

> **A data flow map answers "where did the data go and how was it processed?"**; a data inventory records the catalog of those assets and corresponding owners. The two tools complement each other and must be updated together.

### 1.1. Do Not Confuse Data Flow with Request Path

An HTTP request may finish in a few hundred milliseconds, yet information in the request continues to be copied into databases, event streams, caches, logs, backups, or reports. Therefore, a `Client → API → Database` path usually does not fully describe the data flow.

Conversely, not every network connection is a flow containing sensitive data. Specify **what data** is actually transmitted; avoid drawing an arrow meaning "has connection" and inferring that all data types pass through it.

### 1.2. The Map Must Have Clear Scope and Granularity

A system can have thousands of interactions. There is no need to cram everything into one diagram. You can start from **one business process**, such as order creation, receipt delivery, or handling account deletion requests, and then drill down into high-risk flows.

At the overview level, one arrow represents "shipping details." At the detailed level, it can split out `recipient_name`, `recipient_phone`, `address`, `shipment_id`, transmission method, retry queue, and copies at the carrier. Granularity should be sufficient to make control decisions.

## 2. Distinguishing Data Map, Data Flow Diagram, Inventory, and Lineage

| Concept | Focus | Value for Data Protection |
|---|---|---|
| **Data map** | Overview of where data is created, passes through, is retained, and is shared | Reveals processing points, recipients, and copies needing control |
| **Data Flow Diagram (DFD)** | Notation representing external actors, processes, data stores, and flows across levels | Helps decompose, explain, and reconcile processing paths |
| **Data inventory** | Catalog of data assets with metadata, owner, purpose, and lifecycle | Locates specific assets and governs verification status |
| **Data lineage** | Source–transformation–target relationships, potentially down to table/column level | Identifies origin, propagation scope, and change impact |
| **Architecture diagram** | Services, databases, infrastructure, connections, and dependencies | Adds deployment location; may not show data fields and purposes |
| **Network diagram** | Hosts, subnets, firewalls, connection directions | Shows network boundaries; does not inherently tell what data is processed |
| **Business process diagram** | Work steps, roles, decisions, sequence | Explains when data is needed; needs integration with the data map |

**Data map** is the term describing the mapping goal; **DFD** is a representation technique commonly used to achieve that goal. A practical data governance map can combine DFDs, metadata tables, and lineage as needed.

For example, a DFD may draw the flow `Order Service → Data Warehouse`. Detailed lineage shows the `customer_region` column transformed into `region_code` in an aggregated table. The inventory stores the owner, location, and retention of the warehouse table. This information can cross-reference via the same `asset_id`.

## 3. Basic Components on the Map

### 3.1. Functional Symbols

A classic DFD typically has four main groups:

| Component | Role | Example |
|---|---|---|
| **External entity** | Party sending/receiving data outside the boundary of the process being described | Customer, shipping carrier, email service |
| **Process** | Processes, validates, transforms, or generates data | Checkout API, Payment Adapter, Export Job |
| **Data store** | Place where data is stored or can be retrieved later | PostgreSQL, object storage, persistent message queue, log store |
| **Data flow** | Data moving between entities, processes, and data stores | Order information, events, partner responses |

In a data protection map, add annotations for **trust boundary**, **sensitivity labels**, **usage purpose**, **jurisdiction if relevant**, **copies**, and **lifecycle policies**. These annotations clarify risks and responsibilities; they do not replace the four basic components.

### 3.2. Arrow Direction and Data Naming

Arrows indicate **data transfer direction**, not just function call direction. If an API sends an address to a partner and then receives delivery status, represent two separate flows: `Delivery request` and `Delivery status`. An unnamed bidirectional arrow easily hides differing contents.

Name flows with **nouns describing the data**, such as `shipping_details`, `order_status_event`, or `receipt_pdf`. Names like "API call" or "sync data" are insufficient to understand data types, purposes, and protection requirements.

### 3.3. Trust Boundaries

A trust boundary is where the level of control or ownership changes. For example:

- **Customer browser → Backend:** data arrives from a user device, requiring authentication/input validation and log restrictions.
- **Backend → External carrier:** data moves to a recipient with separate responsibilities and sharing conditions.
- **Production → Staging:** data moves to an environment with different purpose and access permissions.
- **Processing service → Observability system:** data may appear in logs, traces, and observability providers.

Do not assume services within the same private network share the same privilege level. An internal flow still requires authentication, authorization, and data minimization if there is a difference in purpose or responsibility.

## 4. Drawing Maps at Multiple Levels

### 4.1. Context Level (Level 0)

A context diagram shows the functional scope under study and interacting actors. Example delivery workflow:

```mermaid
flowchart LR
    C[Customer] -->|Order and delivery details| S[Sales System]
    S -->|Minimal shipping request| P[Shipping Partner]
    P -->|Delivery status| S
    S -->|Order confirmation and status| C
    O[Support Staff] <-->|Order info per permissions| S
```

At this level, readers identify the sender, recipient, and main purpose. However, databases, logs, queues, backups, and copies are not yet shown.

### 4.2. Main Processing Level (Level 1)

Decompose the scope into key processing steps and data stores:

```mermaid
flowchart TD
    C[Customer] -->|Order and delivery details| A[Checkout API]
    A -->|Validated order| DB[(Order DB)]
    A -->|Order created event| Q[(Event Broker)]
    Q -->|Info to process| W[Shipping Worker]
    W -->|Required delivery info| P[Shipping Partner]
    P -->|Tracking ID and status| W
    W -->|Status| DB
    DB -->|Recovery copy| B[(Backup)]
    A -->|Error metadata| L[(Application Log)]
    W -->|Processing status| L
```

**Note:** The diagram illustrates one possible implementation; it does not assert that the broker stores the full profile, or that backups share the same retention as the source. Those details must be verified and placed into metadata.

### 4.3. Detailed Level for High-Risk Flows (Level 2)

If the `Shipping Worker → Shipping Partner` flow contains name, phone, and address, describe further:

- Where does the worker fetch data from and under what permissions?
- Which fields must actually be sent to the partner? Are date of birth, purchase history, or internal notes sent?
- Is data transmitted via direct API, batch file, or queue? Are there retries and dead-letter queues?
- Are request bodies, traces, or copies logged at the gateway or partner system?
- After delivery completes, how long does the recipient keep the data, under what agreement, and who verifies deletion?

You do not have to draw each field as an arrow. You can attach a `flow_id` to the diagram and use a **field-level flow description table** to keep the diagram readable.

### 4.4. Consistency Rules Across Levels

When decomposing, inbound/outbound flows of a process in the parent diagram must be correspondingly explained in the child diagram. If the context diagram shows data going to a shipping partner but the level 1 diagram lacks the partner or corresponding flow, re-examine the design.

Detailed levels can be organized by **process**, **system**, or **sensitive data group**. Each diagram should record scope, version, update timestamp, owner, and unverified parts.

## 5. Metadata to Record for Each Flow

A map with only boxes and arrows usually lacks information to make minimization and classification decisions. Each flow should have a record linked to the inventory.

| Field | Purpose | Illustrative Example |
|---|---|---|
| `flow_id` | Stable identifier for the flow | `flow.shipping.partner_request` |
| `source_asset` / `destination_asset` | Corresponding source and destination in inventory | `shipping.worker` → `partner.shipping_api` |
| `business_purpose` | Business purpose | Fulfill delivery of active order |
| `trigger` / `frequency` | Creation condition, frequency, or timing | Order ready event |
| `data_fields` / `categories` | Fields and data categories | `shipment_id`, name, phone, address |
| `classification` | Label and rationale per policy | `RESTRICTED`, needs assessment per dataset |
| `transport` | Transmission method; any intermediate storage? | HTTPS API, request/response |
| `transformations` | Filtering, masking, aggregation, format conversion | Project only fields needed for delivery |
| `recipient` / `access_scope` | Recipient and accessible roles | Approved shipping partner |
| `storage_points` | Places where copies may be retained | Gateway log, retry queue, provider |
| `retention` / `deletion_path` | Duration, exceptions, expiration and deletion mechanisms | Per verified partner regulations |
| `control_evidence` | Protection evidence | Redaction config, API permissions, contract |
| `owner` / `verification_state` | Responsible party, verification status | Logistics; `owner_reviewed` |

A flow may carry multiple data types with different labels. When data is **combined**, evaluate whether the combined set introduces higher risk than individual fields. Do not simply take the lowest label or assume hashed fields are always non-sensitive.

### 5.1. YAML Example of Flow Metadata

```yaml
flow_id: flow.shipping.partner_request
from_asset: shipping.worker
to_asset: partner.shipping_api
purpose: fulfill_active_shipment
trigger: shipment_ready
transport: https_api
data_fields:
  - shipment_id
  - recipient_name
  - recipient_phone
  - delivery_address
classification: RESTRICTED
transformations:
  - select_required_fields
  - omit_internal_order_notes
trust_boundary: internal_to_external
retention:
  recipient_rule: contractual_shipping_retention
  status: needs_partner_confirmation
related_copies:
  - shipping.retry_queue
  - partner.processing_records
controls:
  - service_authentication
  - transit_encryption
  - request_body_log_redaction
owner: logistics-platform
verification_state: owner_reviewed
```

This is **hypothetical metadata for learning**, not a configuration that automatically triggers encryption, deletes logs, or enforces contract clauses. The `RESTRICTED` label is also from an illustrative policy; organizations must define their own label taxonomy and specific requirements.

Keep `verification_state` clear: `discovered` means just detected; `owner_reviewed` means business confirmation exists; `verified` should be based on corresponding technical and business evidence. Do not replace unverified information with certain assumptions.

## 6. Process for Building a Data Flow Map

### Step 1. Lock Business Scope and Data to Track

Define the feature/process, inputs/outputs, and priority data groups. For example: "Flow of name, phone number, and delivery address from checkout until end of retention."

Specify environments to examine: production, staging, test, backup, analytics warehouse, and partners. Also identify the **data owner**, technical lead, and stakeholders.

### Step 2. Gather Evidence Sources

Cross-check multiple sources:

- Current design docs and architecture diagrams, API contracts, event schemas.
- Database schemas, ETL job configs, buckets, queues, gateways, caches, logs, backups.
- Inspect code locations creating payloads, exporting CSVs, calling partner APIs, writing logs, or saving files.
- Interview data owners, operations teams, support tool users, and partners when appropriate.
- ACL configs, retention settings, backup schedules, sharing conditions, and approved deletion procedures.

Design diagrams are **intended**; actual configurations and manual work may create additional transmission paths. Record evidence sources, verification dates, and confidence levels. When inspecting real data is necessary, use least privilege and avoid creating new sensitive copies during review.

### Step 3. Identify Origin Points, Processes, and Data Stores

For each processing point, answer: where does data enter from, what is processed, what is stored, where is it sent out, and are temporary copies created? Include intermediate systems often missed:

- Retries, dead-letter queues, temporary files, worker state.
- Application and client caches, search indices.
- Logs, traces, error monitoring systems, and audit trails.
- Snapshots, backups, restore copies, and test data.
- Manual exports, downloaded reports, and email attachments.
- Storage at third-party processors if sharing/retention responsibilities must be tracked.

Do not guess the contents of inaccessible places; mark `needs_review` along with the person responsible for clarifying.

### Step 4. Draw Inbound/Outbound Flows and Boundaries

Place unidirectional arrows with meaningful data names. For each receiving point, distinguish whether data **merely passes through**, is **temporarily stored**, is **long-term stored**, or is **transformed**.

Mark critical boundaries: user to application, different internal environments, production to test, organization to partner. Boundaries can depend on organization, environment, and ownership; they are not just firewall lines.

### Step 5. Link to Inventory, Classification, and Purpose

Each source/store links to an `asset_id` in the inventory; each key arrow has a `flow_id`. Add data category, sensitivity label, purpose, receiving role, retention, and end-of-lifecycle handling mechanism.

If the map reveals new data absent from the inventory, add it to the **governed catalog via the appropriate process**; if a label is assigned at the database level but an export combines multiple data groups, require re-classification at the dataset level.

### Step 6. Evaluate Minimization and Control Points

Ask for each flow:

1. Is it necessary to collect/transmit all fields, all records, and all history?
2. Can the recipient use **references**, just-in-time queries, or aggregated data instead of storing copies?
3. Is it necessary to keep data after the purpose completes? Do TTL and retention have enforcement evidence?
4. Is sensitive data blocked from entering logs, traces, caches, queues, or test environments?
5. Are there role/purpose-based permissions, masking, encryption in transit/at rest, and corresponding sharing controls?
6. When data is modified/deleted, which copies must be updated, expired, or handled under exceptions?

The risk of **sending only IDs instead of payloads** must also be evaluated: consumers may depend on the source API during source outages. Minimize while still meeting availability and recovery requirements.

### Step 7. Verify and Keep Updated

With owners and engineering teams, verify critical flows using evidence such as API contracts, event schemas, deployment configurations, safely filtered logs, retention settings, or control tests.

Update the map when adding sensitive columns, changing APIs/events, changing vendors, creating exports, changing logging or backup logic, splitting services, changing storage locations, or expanding usage purposes. A neat but outdated diagram easily leads to wrong risk assessments.

## 7. End-to-End Example: Data Flow of an Order

Suppose a buyer places an order via the web and provides name, phone number, and delivery address. The system records the order, sends delivery info to a partner, issues a receipt via email, and uses logs and backups for operations.

### 7.1. Key Flows Table

| Flow ID | Source → Destination | Data and Purpose | Controls / Questions to Verify |
|---|---|---|---|
| `F01` | Browser → Checkout API | Cart, name, address, phone to place/deliver order | HTTPS, contextual auth, validation; is body logged? |
| `F02` | Checkout API → Order DB | Order ID, items, delivery info | Read/write permissions, column labels, purpose-based retention |
| `F03` | Checkout API → Order Event | Order ID, order creation event | Does it accidentally broadcast the full customer profile? |
| `F04` | Shipping Worker → Partner API | Tracking ID, recipient name, contact number, address | Field restrictions, approved partner, retention/usage scope |
| `F05` | Partner API → Shipping Worker | Tracking ID, delivery status | Is there any need to receive additional personal data? |
| `F06` | Order DB → Backup | Recovery data copy | Encryption, RPO/RTO, restore permissions, retention, post-restore handling |
| `F07` | API/Worker → Log Collector | Request ID, error code, timestamp, and safe metadata | Block sensitive payloads, secrets, headers/tokens before writing |
| `F08` | Order DB → BI Pipeline | Data for order analytics | Can it aggregate by week/region instead of syncing identities? |
| `F09` | Receipt Service → Email Provider | Email address and receipt to send | Recipient, content scope, stored copy at provider, sharing terms |
| `F10` | Database/Snapshot → Test Environment | Data used for testing | Prefer synthetic data, verified transformations, permission and time limits |

In this example, the recipient's name and address are typically needed for delivery; date of birth, auth tokens, or marketing preferences are not necessarily relevant. The map helps find places **still transferring the whole object** and evaluate whether fields can be reduced.

### 7.2. Decomposing a High-Risk Flow

For `F04`, accurate handling requires verifying:

- Are name, phone, and address fetched directly from Order DB or from the event payload?
- Are batch files created outside the API, or are copies held in a retry queue?
- Does the partner receive internal `customer_id`? Do they actually need an identifier capable of linking profiles?
- Do the API gateway, monitoring system, or error-handling jobs record request contents?
- When the buyer edits the address before delivery, which flow updates info for the partner?
- After delivery, under what conditions does data at the partner expire, and who confirms?

If a fallback CSV export job is discovered, add a **new flow**; do not treat it merely as an attribute of the API flow. A CSV file can create an independent recipient chain and lifecycle.

### 7.3. Before and After Minimization

| Component | Before | After Map Review |
|---|---|---|
| Order created event | Full customer object | Only order ID, event type, and necessary metadata |
| Shipping partner | Receives date of birth, marketing status, and purchase history | Only the field set needed for the active shipment |
| Error logs | Raw request body and response containing phone/address | Request ID, error code, status; sensitive data redaction |
| Reports | Copying buyer details into analytics warehouse | Use purpose-appropriate aggregated data; assess re-identification potential |
| Staging | Frequently restoring production data | Use synthetic data or controlled exception with transformed data |
| Backup | Copies with unclear owner and retention | Inventoried, recovery targets and lifecycle rules defined |

Reducing data in transit does not automatically protect existing copies. Update the inventory, review exports, and handle historical data per approved policy.

## 8. Applying the Map to Masking, Retention, and Deletion

### 8.1. Masking Must Be Placed Where Data Is Exposed

Suppose support staff view a phone number in the UI. Masking `0901234567` to `090****567` in the UI reduces visual exposure, yet the original number might still sit in the API response, browser cache, logs, database, or export files.

Using the map, teams can mark **display, data transfer, and storage points** requiring separate controls: restricting API returned fields, permissions to read full values, log redaction, export controls, and handling cached data. Masking is not synonymous with deletion, anonymization, or replacing access control.

### 8.2. Retention Must Follow Each Store and Copy

Do not attach the same retention number everywhere. Data in Order DB, queues, caches, logs, backups, export files, and third parties serves different purposes and obligations.

A governance map should indicate the **retention trigger** (e.g., order completed), retention period per policy, expiration mechanism, owner, exceptions, enforcement evidence, and related downstream points. Timeframes in learning examples are not universal legal retention periods.

### 8.3. Tracing Correction/Deletion Requests

A valid data deletion request may proceed as follows:

```mermaid
flowchart TD
    R[Data processing request] --> V[Verify scope and exceptions]
    V --> I[Check inventory and flow map]
    I --> DB[(Source data)]
    I --> C[(Cache / Index)]
    I --> E[(Export / Analytics)]
    I --> P[External partner]
    I --> B[(Backup / Archive)]
    DB --> X[Confirm result or record exception]
    C --> X
    E --> X
    P --> X
    B --> X
    X --> A[Update evidence and track backlog]
```

Branches do not imply **immediate deletion is permitted or possible**. For example, certain immutable backups or data subject to retention obligations must be handled per retention, access restriction, and approved restore procedures. Partners may need to confirm execution per agreement. When restoring an old backup, mechanisms are needed so validly deleted data does not accidentally reappear in active systems.

Deletion evidence should be metadata such as request ID, timestamp, asset, outcome, and exceptions; not a new copy containing the requester's sensitive information.

## 9. Pitfalls and Common Mistakes

| Mistake | Why Dangerous | How to Improve |
|---|---|---|
| Drawing only services and databases | Cannot see data types, purposes, copies, recipients | Attach `flow_id`, data names, storage locations, and governance metadata |
| Drawing only synchronous request paths | Misses retry queues, batches, logs, backups, and exports | Review asynchronous, temporary, and manual flows |
| Treating every arrow as bidirectional | Unclear transmission direction and returned data | Place two separate flows with exact data names |
| Not marking boundaries | Data leaves organization or crosses to test uncontrolled | Record trust boundaries, owners, and sharing conditions |
| Labeling at source and assuming downstream is safe | Combined datasets or exports may carry different risks | Check labels, permissions, masking, and recipients at each flow |
| Drawing from design without verifying reality | Manual exports, payload logs, or legacy workflows may exist | Combine schemas, configs, code, operations, owners, and evidence |
| Not recording uncertain states | Decisions made on unverified information | Use `needs_review` and assign owner to verify |
| Focusing only on inbound data flows | Cannot track retention, deletion, and generated copies | Add outbound flows, backups, archives, downstream, and lifecycle |
| Putting real data into public diagrams | Creates another leak point for data and sensitive topology | Use field names, data categories, fake IDs; restrict diagram access |
| Not updating after releases | Diagram becomes stale documentation | Tie updates to schema, API, vendor, log, and backup changes |

### 9.1. When Is Column-Level or Record-Level Mapping Needed?

Do not assume every flow needs column-level lineage from the start. Prioritize deep description when there is:

- Highly sensitive data or authentication secrets.
- Flows from production to test or to third parties.
- Combined data carrying re-identification risk.
- Masking, retention, and deletion requirements needing exact propagation paths.
- Transformations changing data meaning or quality.
- A schema change that could impact many tables, reports, or recipients.

For low-risk, stable flows, level 1 with metadata may suffice; decisions should match review needs.

## 10. Practice Exercise: Mapping Data Flows for a Receipt Delivery Feature

**Scenario:** A user makes a purchase and requests an electronic receipt. Checkout API retrieves the customer's email and order details, Receipt Service generates a PDF, stores the PDF for seven days in object storage for re-downloading, and forwards the PDF to an email provider. The system logs delivery status; object storage has backups; the analytics team only needs statistics on the number of successfully sent receipts.

**Tasks:**

1. Draw a **context diagram** with customer, receipt delivery system, and email provider.
2. Decompose into **level 1** including Checkout API, Order DB, Receipt Service, PDF Storage, Email Adapter, Log Collector, Backup, and BI if needed.
3. Number at least eight `flow_id`s and fill metadata for each flow: source, destination, data category, purpose, owner, recipient, retention, or state needing verification.
4. Mark boundaries between internal systems and the email provider, and between production and any test environment.
5. Point out at least three paths that could generate sensitive data copies: temporary PDF, error logs, retries, backups, sent emails, or downloaded files.
6. Propose ways to **minimize data** in logs and analytics warehouse, restrict PDF download permissions, and handle seven-day PDF expiration.
7. Describe conditions to check before declaring all receipts deleted everywhere; specifically consider data at the email provider and backups.

### 10.1. Suggested Decomposition

```mermaid
flowchart LR
    C[Customer] -->|Order, email| O[Checkout API]
    O -->|Order| D[(Order DB)]
    D -->|Data sufficient for receipt| R[Receipt Service]
    R -->|Receipt PDF| S[(PDF Storage)]
    R -->|PDF and recipient email| E[Email Adapter]
    E -->|Message, attachment| P[Email Provider]
    E -->|Status code and request ID| L[(Log Collector)]
    S -->|Recovery copy| B[(Backup)]
    E -->|Daily success count| A[(Analytics)]
```

This map is only an architectural example. An actual implementation might have queues, retries, gateways, temporary files when building PDFs, and download caches; add them after verification.

### 10.2. Sample Table for Flows

| Flow | Data Category | Purpose and Verification Points |
|---|---|---|
| `O → D` | Order and contact info | Identify fields to store, permissions, and order retention |
| `D → R` | Receipt generation data | Fetch only fields needed on PDF, not the entire profile |
| `R → S` | PDF containing customer data | View permissions, download link, seven-day TTL in storage, other copies |
| `R → E → P` | Email and PDF | Authorized partner, whether attachments are stored, retention/deletion conditions |
| `E → L` | Delivery status | Do not store raw PDF, email, or tokens unless serving a valid need |
| `S → B` | PDF backup | Retention and how to avoid restoring expired PDFs into active systems |
| `E → A` | Successful send count | Transfer only aggregated statistics needed, assess re-identification potential |

**Checking results:** If a reviewer can locate where email/PDF appears, who has authorized access, the corresponding purpose and retention, data minimization approaches, and traceability upon deletion, the map has served its governance goal. Do not put real customer info into diagrams or tables.

## 11. Checklist for Design and Review

- [ ] Scope, process, owner, version, and map verification date are clearly stated.
- [ ] Data sources, processing steps, data stores, external actors, and inbound/outbound flows are identified.
- [ ] Every significant arrow has a data name, transmission direction, and `flow_id`.
- [ ] Descriptions exist for fields or data categories, purposes, recipients, transformations, and sensitivity labels.
- [ ] Boundaries between systems, environments, organization, and partners requiring control exist.
- [ ] Caches, queues, retries, logs, traces, exports, backups, staging, BI, and manual files have been inspected.
- [ ] Data stores and flows link to data inventory and lineage at the needed level.
- [ ] Collection limits, sharing restrictions, masking, and access permissions have been evaluated.
- [ ] Retention, deletion/expiration points, backup exceptions, and verification methods exist where needed.
- [ ] A process exists to reconcile design against reality and update after changes.

**Remember:** A data flow map turns the question "where does data reside?" into a fuller answer: **where does data come from, where does it pass through, how is it copied or transformed, whose hands does it reach, and how long does it persist**. Combined with inventory, classification, and minimization, it places safeguards at the right points across the entire data lifecycle.

# System Map: Drawing a Data Map for Data Classification and Minimization

## Learning Objectives

After this lesson, learners can:

1. Explain what a **system map** is in data governance and distinguish it from an architecture diagram, data inventory, data flow map, and data lineage.
2. Identify systems that create, collect, process, store, transmit, back up, and delete data within the scope of a business workflow.
3. Draw **system nodes**, **directed data flows**, **trust boundaries**, **recipients**, **deployment environments**, and **control points** on a verifiable map.
4. Link each system and flow to **processing purpose**, **sensitivity classification**, **data labels**, **necessity**, **access permissions**, **masking**, **retention**, and **deletion**.
5. Detect gaps such as logs containing sensitive data, uninventoried copies, excessive sharing flows, real data in test environments, or incomplete deletion paths.
6. Establish how to maintain the map when new services, APIs, vendors, data fields, purposes, or environments appear.

> **A system map answers:** Which **systems** does data pass through, where does it go from and to, why does it pass through there, where does it reside, and who is responsible for protecting it?

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, this is a design artifact enabling an organization to see the entire data lifecycle. With a reliable map, implementation teams can classify and label data in the right places, limit collection/sharing, design masking, establish retention periods, control logs, copies, and test data, and check the impact of deletion requests.

## 1. What Is a System Map?

A **system map** is a model describing **the systems involved in a business scope and the data exchange relationships between them**. A system on the map can be an application, API, microservice, database, queue processor, analytics tool, storage repository, observability platform, external vendor, or backup platform.

For data protection, drawing icons and connecting arrows alone is not enough. Each node and edge needs to include the governance information required to answer:

- **Source:** Who creates or provides the data?
- **Destination:** Which system, department, or vendor is the data transferred to?
- **Content:** Which fields, data types, sensitivity, and volume of data pass through?
- **Purpose:** What outcome does the destination need the data to produce?
- **Processing:** Read-only, store, transform, aggregate, copy, export, or delete?
- **Trust:** Does the flow cross environment, organizational, network, or privilege boundaries?
- **Protection:** Where are encryption in transit/at rest, authentication, authorization, masking, monitoring, retention, and deletion enforced?
- **Ownership:** Who is responsible for verifying the information and updating it when changes occur?

A good system map helps answer a very practical question: **if a data field must be deprecated or deleted, which systems need to be changed and inspected?**

### 1.1. Distinguishing Four Closely Related Artifacts

| Artifact | Focus | Typical Question | Relationship to System Map |
|---|---|---|---|
| **System map** | Systems and data transmission/reception relationships | Which systems process the data, across which boundaries? | Overall framework of nodes and flows |
| **Data inventory / data catalog** | Assets, fields, owners, classification, and metadata | What data exists, where is it stored, who owns it? | Adds details to each node |
| **Data flow map / DFD** | Flows, operations, data stores, and actors | Which steps does a request go through? | Makes edges and operations concrete |
| **Data lineage** | Origin and input/output data transformations | Where does a field in a report originate? | Traces data across multiple nodes |
| **Deployment/network diagram** | Servers, subnets, network zones, infrastructure | Where do services reside and how do they connect? | Identifies technical boundaries and control points |

It is not necessary to create four separate diagrams for every project. You can use **one overview map and linked metadata tables** and add appropriate views. The key point is that artifacts must not produce contradictory conclusions.

**Example:** a system diagram shows Order Service sending data to Analytics. The catalog specifies which fields are classified as CONFIDENTIAL; lineage shows which column a report table pulls information from; the flow table specifies whether Analytics receives aggregated data or plaintext addresses.

## 2. Defining Scope Before Drawing

A data map without boundaries easily falls into two extremes: too high-level to be useful, or too detailed and impossible to maintain.

Start with the **business unit and purpose**:

- Business workflow: ordering, delivery, payment, order support, operations reporting.
- Starting point: user enters data, external system sends events, internal job generates data.
- Ending point: business completion, sharing with a recipient, long-term archiving, expiration and deletion.
- Environments: production, staging, development, analytics, backup/restore, partner environments.
- Organizational boundaries: internal services, other teams within the organization, external processors.
- Focus data types: contact details, addresses, transaction history, authentication credentials, inferred data, sensitive data.
- Granularity: systems/services on the overview map; endpoints/topics/tables in accompanying tables or sub-maps.

### 2.1. Scope Description Template

| Attribute | Illustrative Value |
|---|---|
| Map ID | MAP-ORDER-LIFECYCLE-EXAMPLE |
| Objective | Find all places where order data is collected, used, copied, shared, and deleted |
| Processing purposes | ORDER_FULFILLMENT, DELIVERY, PAYMENT_CONFIRMATION, SUPPORT, OPERATIONS_REPORT |
| Systems in scope | Customer application, API, Order Service, database, queue, delivery service, analytics, logs, backup, test |
| External parties | Delivery partner, payment provider per integration |
| Key data | order_id, shipping_address, contact_channel, order_items, payment_reference |
| Environments | Production and places where copies are created for backup, reporting, testing |
| Owners | Order Data Owner together with system owners |
| Completion criteria | No critical data transmission edge missing destination, purpose, field group, owner, or policy |

**Do not assume every system resides in a single cloud account.** A flow may pass through SaaS, email services, delivery partners, manually exported spreadsheets, or employee machines. These points must be brought into scope when data actually resides there.

### 2.2. Choosing an Appropriate Level of Abstraction

**Level 0 map:** major zones such as users, business platform, partners, analytics, and storage.

**Level 1 map:** specific services such as API Gateway, Order Service, Fulfillment Integration, Order Database, Event Bus, Observability, Backup.

**Level 2 map:** flows for sensitive data types/points, potentially down to endpoint, event topic, table, column, and job levels.

There should be one readable overview map with **ID references** to detailed tables. A diagram with hundreds of data columns is hard to review; a diagram with only three large boxes makes it hard to evaluate classification and data minimization.

## 3. Mandatory Components of a System Map

### 3.1. Nodes: Places That Process or Hold Data

| Node Type | Example | Minimum Metadata |
|---|---|---|
| **Data subject/source** | Buyer, employee, device, external system | Source type, collection method, data scope |
| **Entry point** | Web/mobile app, API gateway, upload form | Accepted fields, authentication, validation |
| **Processing service** | Order Service, Billing, Fraud Check | Purpose, operation, owner, access conditions |
| **Data store** | RDBMS, object storage, cache | Asset/table, classification, location, retention |
| **Message/movement** | Queue, event bus, ETL, file export | Payload, recipient, lifespan, retry/DLQ |
| **Analytics/AI** | Data warehouse, BI, model pipeline | Input/output data, re-identification risk, permissions |
| **Observability** | Log/APM/trace | Loggable fields, redaction, view permissions, TTL |
| **Backup/restore** | Snapshot, archive | Backup schedule, retention period, keys, restore and deletion handling |
| **External recipient** | Delivery partner, SaaS | Minimum received data, purpose, sharing conditions |
| **Non-production** | Staging, development, test | Test data source, permissions, post-test cleanup |

A system that does not store data still belongs on the map if it **reads, transforms, forwards, or logs** data. A service without a database that forwards personal emails to an external provider is still a critical processing point.

### 3.2. Edges: Directed Flows

Each arrow needs at least **source ID → destination ID**, flow name, and direction. If there is a return direction containing data, represent it as **a separate edge**.

Information to record:

| Edge Attribute | Meaning |
|---|---|
| edge_id | Unique identifier of the flow |
| source / destination | Sending and receiving systems |
| transport / trigger | HTTPS API, event, batch, file export; when transmitted |
| data_categories / fields | Fields or data types passing through |
| purpose_id | What purpose the destination needs the data for |
| operation | READ, WRITE, TRANSFORM, EXPORT, DELETE... |
| classification | Sensitivity level of the payload or source |
| recipient_scope | Recipient, allowed account/role groups |
| controls | Authentication, encryption, allowlist, masking, audit |
| storage / retention | Whether destination stores a copy; retention period and deletion mechanism |
| owner / evidence | Who confirms; based on which API contract, code, or configuration log |
| review_state | VERIFIED, UNVERIFIED, NEEDS_REVIEW... |

**Do not use empty "API" arrows.** Two services may call each other via API, where one flow carries only an order ID and another carries an address and phone number. If merged, it becomes very difficult to check for excessive data.

### 3.3. Trust and Environment Boundaries

Mark where data crosses boundaries:

- From **device/customer** into the organization's backend.
- From **business service** to data warehouse or operations team.
- From **production** to analytics, test, or other environments.
- From **organization** to partner or SaaS provider.
- From **narrow-privilege zone** to logging, support, or file export platforms.
- From **encrypted state** to decryption zone or where keys reside.

A boundary does not have to be a firewall. It can be a **privilege, governance, contractual, purpose, or environment** boundary. Record who controls access, what data passes through, where it is stored, and the corresponding safeguards.

## 4. Sales System Map Example

Suppose an e-commerce platform has customers buying physical products, an application, a backend, a delivery service, and internal reporting. The following diagram is a **hypothetical architecture for learning purposes**, not describing an actual production system.

~~~mermaid
flowchart LR
    U["Customer"] -->|"Order and delivery details"| A["Web/Mobile"]
    subgraph PROD["Production Zone - Organization"]
        G["API Gateway"]
        O["Order Service"]
        DB[("Order Database")]
        Q["Event Bus / Queue"]
        F["Fulfillment Integration"]
        P["Payment Adapter"]
        L["Log / Trace"]
        B[("Backup Storage")]
        T["ETL / Aggregation"]
    end
    subgraph EXT["External to Organization"]
        SHIP["Delivery Partner"]
        PAY["Payment Provider"]
    end
    subgraph DATA["Reporting Zone"]
        DW[("Warehouse / BI")]
    end
    subgraph NONPROD["Non-production"]
        GEN["Test Data Generator"]
        TEST[("Synthetic Test Data")]
    end
    A -->|"Validated request"| G
    G --> O
    O -->|"Read/write order data"| DB
    O -->|"Minimal event"| Q
    Q --> F
    F -->|"Necessary delivery info"| SHIP
    O -->|"Payment reference"| P
    P --> PAY
    P -->|"Payment result"| O
    O -->|"Error metadata, no secrets"| L
    DB -->|"Controlled backup"| B
    DB -->|"Only fields needed for aggregation"| T
    T -->|"Risk-assessed results"| DW
    GEN -->|"Generate test dataset per scenario"| TEST
~~~

**Diagram note:** The arrows describe intended paths. The diagram does not prove that an actual system already meets security requirements. During implementation, verify against API contracts, event schemas, queue configurations, data store permissions, backup flows, and data transfer traces.

In this example:

1. **A → G → O:** flow collecting data from buyers; requires validation and field restriction right at the boundary.
2. **O → DB:** order data is stored for defined purposes and retention periods; email/address columns may carry sensitive labels.
3. **O → Q → F → SHIP:** carries only the information needed to deliver the order, without exporting the entire customer profile.
4. **O → P → PAY:** transmits payment data according to the integration contract; does not store sensitive card details in Order Service by default.
5. **O → L:** necessary technical logs, avoiding copying request bodies and secrets.
6. **DB → B:** backups inherit protection requirements and require retention/deletion/restore procedures.
7. **DB → T → DW:** aggregated in an authorized zone, reducing granularity before delivering reports to recipients.
8. **TEST:** test environment uses appropriate synthetic datasets; if an exception uses production data, it must be inventoried and separately approved.

**GEN → TEST** illustrates generating an independent test dataset by scenario. In actual implementation, document the test data source, scope of generated data, owner, and deletion method. If there is an exception bringing production data into test, add the exact actual flow edge and dedicated controls.

## 5. Converting the Diagram into a System Inventory Table

Diagrams help understand relationships; tables help query, reconcile, and automate. Each node on the diagram should have a stable system ID.

| System ID | System | Role | Related Data | Zone | Controls to Clarify |
|---|---|---|---|---|---|
| SYS-APP | Web/Mobile | Collect based on user actions | Cart and order info | External device | Do not silently collect unnecessary fields, validate input |
| SYS-ORDER | Order Service | Process orders | Order ID, items, destination, status | Production | AuthN/AuthZ, purpose, audit, export restrictions |
| SYS-DB | Order Database | Store order data | Transaction, Personal Contact/Location | Production data | Column labels, permissions, encryption, retention |
| SYS-EVENT | Event Bus | Relay events | Only approved event fields | Production | Schema, ACL, TTL, DLQ, and logs |
| SYS-FUL | Fulfillment Integration | Create delivery requests | Order ID, destination, needed contact | Production | Field allowlist, purpose, and recipient |
| SYS-SHIP | Delivery Partner | Execute delivery | Minimal delivery payload | External | Sharing contract, usage limits, and retention |
| SYS-PAY | Payment Adapter/Provider | Process/reconcile payments | References, transaction results per contract | Mixed | Payment data limits, connection secrets |
| SYS-LOG | Logging/Tracing | Operational diagnostics | Route, status, trace ID | Observability | Redaction, TTL, view permissions |
| SYS-BACKUP | Backup Storage | Recovery | Snapshots of order data | Backup zone | Encryption, lifecycle, restore, deletion handling |
| SYS-ETL | Aggregation Pipeline | Process reports | Fields needed for aggregation | Production analytics boundary | Projection, re-identification, permissions |
| SYS-BI | Warehouse/BI | Provide reports | Aggregate, metrics | Analytics | Derived dataset labels, access, retention |
| SYS-TEST | Test Data Generator | Create test data | Synthetic data with test characteristics | Non-production | Do not pull production by default, data cleanup |

**Do not infer ownership solely from the system name.** The system owner and data owner can be different. For example, the infrastructure operations team is responsible for backups, while the data owner decides the retention policy of the source data based on purpose and obligations.

### 5.1. Directed Data Flow Table

| Flow ID | From → To | Fields or Data Categories | Purpose | What to Verify |
|---|---|---|---|---|
| FLOW-01 | App → Order API | Items, fulfillment_method, delivery fields when needed | ORDER_PLACEMENT | API rejects or does not store fields outside the contract |
| FLOW-02 | Order → DB | Order ID, items, necessary delivery info | ORDER_FULFILLMENT | Classification/labeling by column, retention |
| FLOW-03 | Order → Event Bus | Order ID, fulfillment state | FULFILLMENT_EVENT | Event does not accidentally carry the full customer object |
| FLOW-04 | Event → Fulfillment → Partner | Reference order ID, delivery location, needed contact channel | PHYSICAL_DELIVERY | Authorized destination, transmission channel, and copies |
| FLOW-05 | Order → Payment | References and contract-compliant data | PAYMENT_CONFIRMATION | No secret leakage, payment data boundary |
| FLOW-06 | Order → Log | Technical metadata needed for diagnostics | OPERATIONS_OBSERVABILITY | Does not contain address, token, request body |
| FLOW-07 | DB → Backup | Copies of backed-up data portions | DISASTER_RECOVERY | Access, encryption, retention, restore |
| FLOW-08 | DB → Aggregator → BI | Values needed for aggregation and results | OPERATIONS_REPORTING | Do not export plaintext for reports needing only statistics |

Each flow should link to a **technical contract ID** (API, event schema, or job), payload classification, owner, and verification evidence. The table above is a simplified version for ease of learning.

## 6. Attaching Classification and Data Labeling to the Map

A map serving data protection must connect **systems/edges** with **data assets and labels**. Simply coloring a database as "Sensitive" still lacks the granularity needed to control each purpose.

### 6.1. Where to Classify?

Classification can be done at multiple levels, depending on scale and tooling capabilities:

- **System level:** a store containing sensitive data requires corresponding safeguards.
- **Dataset/table level:** e.g., the orders table contains customer data.
- **Column/field level:** email and delivery address require role-based masking.
- **Record level:** data belonging to different customers/orders requires permission-based control.
- **Payload/flow level:** events sent externally may contain only reference IDs or sensitive plaintext.
- **Derived data level:** aggregated results or combined sources carry distinct risks.

A system may hold data at multiple classification levels. **Evaluating the protection level of a system** typically must consider the most sensitive assets accessible through it, while column-level permissions still require granular decisions.

### 6.2. Metadata Attachment Example

~~~yaml
system_id: SYS-DB
asset_id: sales.orders.shipping_address
asset_type: COLUMN
data_category: PERSONAL_LOCATION
sensitivity: CONFIDENTIAL
source_purpose: PHYSICAL_DELIVERY
data_owner: order_data_owner
allowed_operations:
  - READ_FOR_ASSIGNED_DELIVERY
  - UPDATE_BY_APPROVED_ORDER_FLOW
retention_policy_id: RET_ORDER_DELIVERY_V1
label_state: APPROVED
lineage:
  produced_by: FLOW-02
  consumed_by:
    - FLOW-04
    - FLOW-08_CONTROLLED_DERIVATION
~~~

This is an **illustrative schema example**, not a universal mandatory YAML structure. Values for purpose, owner, sensitivity, operation, and policy ID must be consistently defined. Do not put **real addresses or emails** into label metadata; store only references to assets and protection decisions.

**Data labeling does not automatically enforce masking, permissions, or deletion.** There must be an enforcement system using the labels together with identity, purpose, operation, environment, and effective policy.

### 6.3. Protection Levels Change When Data Is Transformed

For example, ETL transforms a delivery address into a **delivery zone** and weekly total orders. The aggregated dataset may carry lower risk than plaintext addresses, but does not automatically become PUBLIC. If groups are too small or external data enables re-identification, the report still needs protection.

Therefore, the map must show **transformation points** and **classification assessment at the output**. Lineage helps trace the source; the classification result and sharing conditions of derived sets must be confirmed separately.

## 7. Using the System Map to Enforce Data Minimization

At every **data transfer edge**, ask: does the recipient need all the fields being sent?

| Flow | Over-Sending Approach | Data-Minimizing Approach |
|---|---|---|
| App → Checkout | Require everyone to enter address and date of birth upon account creation | Collect address when home delivery is chosen; consider separate age verification if needed |
| Order → Fulfillment | Transfer full customer profile | Send only info sufficient to deliver the specific order |
| Order → Payment | Transfer cart, address, support notes when unnecessary | Use transaction reference and fields the provider actually requires |
| Order → Analytics | Copy entire orders table with email and address | Aggregate at a controlled boundary; export assessed results |
| App/Order → Logs | Log request body, tokens, and contact info | Log route, error code, trace ID, and metadata needed for diagnostics |
| Production → Test | Copy production database daily | Generate synthetic/artificial data per test case |
| Database → Backup | Retain copies indefinitely, broad permissions | Approved backup/retention schedule and restore permissions |

Reducing data on an edge does not mean deleting the source data immediately: the source system may still have a valid purpose to retain it. Decisions on **collection**, **use**, **transmission**, **display**, and **retention** must be separated.

### 7.1. Necessary Data per Flow

For FLOW-04 (Order → Delivery Partner):

1. Purpose: deliver one package.
2. Outcome: partner receives enough info to deliver and report status.
3. Data potentially needed: package reference ID, delivery location, delivery instructions, appropriate contact channel.
4. Data not automatically needed: date of birth, full order history, full payment details, unrelated support notes.
5. Conditions: only orders assigned to that partner, within the order processing window.
6. Controls: field allowlist, recipient identity, sharing contract, transport encryption, audit, and retention termination process.

The most important minimization exercise is **inspecting actual payloads**, because services can send more than designed when developers reuse a DTO containing the entire customer profile.

### 7.2. Purpose — Recipient — Data Tuple

One modeling approach is recording each flow as a relation:

**(asset, purpose, operation, recipient, environment) → allowed fields + required controls**

Example:

~~~text
(asset = sales.orders)
purpose = OPERATIONS_REPORTING
operation = READ_AGGREGATE
recipient = analytics_service
environment = PROD_ANALYTICS

allowed_output = [
  reporting_day,
  product_group,
  order_count
]

excluded_from_output = [
  customer_email,
  shipping_address,
  authentication_token
]
~~~

If the purpose or recipient changes, **re-evaluate necessity and limits**. Do not use a generic **internal** label to assume every system in the organization may receive every field.

## 8. Trust Boundary and Control Point Analysis

To turn the map into policy, identify where data crosses boundaries and which entity has the capability to enforce controls.

| Boundary | Common Risks | Controls to Consider |
|---|---|---|
| User → API | Excess input, forged data, uploads containing extra info | Validation, field allowlist, authentication, log limits |
| Service → DB | Over-privileged access, writing unnecessary fields | Task-based permissions, column/record protection, audit |
| Service → Event Bus | Overly broad DTO, long-lived events, DLQ containing plaintext | Schema version, producer/consumer ACL, TTL, redaction |
| Internal → External | Sharing beyond purpose, hard to control copies | Contract, projection, permissions, transport, evidence |
| Operational → Analytics | Unnecessary plaintext access, re-identification | Aggregation, query control, derived dataset review |
| Production → Non-production | Copying real customer data to broader-access places | Synthetic data by default, controlled exceptions |
| Online store → Backup | Expired data remaining in snapshots | Encryption, retention, restore permissions, reconciliation |
| Runtime → Log/APM | Tokens, addresses, or payloads leaking into logs | Redaction, appropriate sampling, TTL, access control |

**Bypass example:** The API masks emails when returning to the UI, yet the orders table has a SQL export for analytics without corresponding policy enforcement. The system map must represent the **DB → export/warehouse** path, not just **API → UI**. Only then will you discover controls are needed elsewhere.

### 8.1. Identifying "Shadow Data Flows"

Common hidden flows:

- Debug loggers recording full requests/responses.
- APM systems or crash reporting tools capturing data in exceptions.
- Queues with **dead-letter queues** holding failed payloads.
- Employees exporting CSVs and sending them via email or shared drives.
- Retry mechanisms writing copies in object storage.
- Automated database snapshots stored across multiple regions.
- Analytics notebooks keeping data downloaded from the warehouse.
- Customer support tools or SaaS syncing profiles by default.
- Staging environments restored from production to investigate bugs.

Not every system has all of these paths. They must be **verified** and documented when they exist; do not fill in assumptions as production facts.

## 9. Building the Map from Actual Evidence

A map built solely from interviews is only a starting point. It must be verified against both design information and authorized execution traces.

### Step 1 — Gather the List of Systems in Scope

Establish system IDs and owners. Ask who operates them, where they run, which service accounts access them, who the recipients are, and whether data goes to SaaS or employee devices.

### Step 2 — List Assets and Data Groups

For each node, identify related tables, objects, topics, endpoints, reports, log indices, backup sets, test datasets, and storage locations. Label data types, sensitivity levels, and currently approved purposes.

### Step 3 — Trace Each Business Workflow

Go from **data source to processing points and end points**. Pay attention to asynchronous activities: events, retries, batches, webhooks, exported files, ETL. Draw return flows as well if payloads carry protected information.

### Step 4 — Verify Flows and Payloads

Useful evidence sources include:

- API contracts or endpoint schemas.
- Event schemas, topics/subscribers, queue configurations.
- Service account, IAM, and database access permissions.
- Replication, backup, ETL, and warehouse configurations.
- Logging/observability, redaction, and retention settings.
- Approved data export processes or partner integrations.
- Controlled payload sample checks, stripping sensitive values when recording evidence.

**Avoid putting real data into map documentation.** Store field types, categories, and references, not verbatim tokens or customer information.

### Step 5 — Attach Purposes and Check Necessity

For each flow, describe the specific output and inspect each field group. If a recipient only needs aggregated figures, do not transfer detailed records. If a source lacks a purpose ID or approval, mark it **NEEDS_REVIEW** instead of assigning APPROVED yourself.

### Step 6 — Identify Retention, Copies, and Deletion

Check where data **persists longer than the request**: databases, queues, caches, logs, warehouses, exports, backups, test environments. Link each location to a retention policy, deletion method, and related restore requirements.

### Step 7 — Mark Evidence Quality and Confirmer

Distinguish:

- **DISCOVERED:** system/flow detected.
- **DOCUMENTED:** has description and owner.
- **VERIFIED:** cross-checked against appropriate actual evidence.
- **NEEDS_REVIEW:** missing information or discrepancy exists.
- **RETIRED:** no longer active; residual data must be confirmed.

Do not use **VERIFIED** status based solely on old diagrams or unverified interviews. Each critical edge needs a review date, evidence source, and responsible system.

### Step 8 — Publish the Map as a Versioned Artifact

Maintain map version, approver, scope, effective date, and review milestones. Link to architecture/API change requests and partner onboarding workflows to detect new flows.

## 10. Representing the Map in Machine-Readable Form

Mermaid or diagrams suit human readers; structured metadata supports querying and automatically detecting flows missing an owner, purpose, or retention.

Minimal example:

~~~yaml
map_id: MAP-ORDER-LIFECYCLE-EXAMPLE
version: "1.0"
scope: "Placing and delivering physical orders"
systems:
  - id: SYS-ORDER
    name: Order Service
    environment: production
    owner: order_platform_team
  - id: SYS-FUL
    name: Fulfillment Integration
    environment: production
    owner: logistics_integration_team
  - id: SYS-SHIP
    name: Approved Delivery Partner
    environment: external
    owner: logistics_vendor_manager
flows:
  - id: FLOW-04A
    from: SYS-ORDER
    to: SYS-FUL
    purpose_id: PHYSICAL_DELIVERY
    data_categories: [ORDER_REFERENCE, DELIVERY_LOCATION]
    allowed_fields:
      - order_reference
      - delivery_address_when_home_delivery
    classification: CONFIDENTIAL
    review_state: VERIFIED
  - id: FLOW-04B
    from: SYS-FUL
    to: SYS-SHIP
    purpose_id: PHYSICAL_DELIVERY
    data_categories: [ORDER_REFERENCE, DELIVERY_LOCATION]
    approved_recipient: true
    sharing_policy_id: SHARE_DELIVERY_V1
    retention_policy_id: RET_PARTNER_DELIVERY_V1
    review_state: NEEDS_REVIEW
~~~

This is **illustrative metadata**. A value like **approved_recipient: true** is meaningful only when linked to an approved decision with managed expiration; a boolean flag should not be used to bypass review. When needed, an actual schema should contain evidence IDs, contract versions, control paths, time conditions, and derived data flows.

### 10.1. Consistency Checks Between Diagrams and Tables

At minimum, ensure:

1. Every **node ID** on the diagram has a system record and owner.
2. Every **edge ID** has existing source, destination, and **purpose ID**.
3. Every flow containing sensitive data has classification and appropriate safeguards.
4. Every external recipient has a sharing decision and field allowlist.
5. Every storage location has a clear retention or **NEEDS_REVIEW** status.
6. Every significant derived dataset has lineage back to its source.
7. Every path transferring production to non-production is assessed.
8. Every location holding data has a deletion enforcement point or constraints to handle.

A piece of data may appear on multiple edges. Do not duplicate protection rationales as arbitrary strings; **use standardized reference IDs** to track policy changes from a single place.

## 11. Using the Map for Retention, Deletion, and Incidents

### 11.1. Tracing a Deletion Request

Suppose a data field has reached the end of its retention purpose per policy and needs to be deleted or restricted. The map helps identify:

1. **Primary source:** database or object containing the record.
2. **Direct copies:** caches, event payloads, queues, export files.
3. **Derived sets:** warehouses, reports, or intermediate tables still capable of linking.
4. **Long-term copies:** backups, snapshots, archives.
5. **Third parties:** partners that received data under contract.
6. **Non-production:** test environments or incident investigation data.

You cannot conclude "fully deleted everywhere" just because a DELETE statement in the primary DB succeeded. You must determine **where retention grounds remain**, partner processing obligations, how backups are handled upon restore, and deleting/blocking data once expired under actual policy.

A deletion flow is also an operation to model: which system receives the deletion event, who issues the command, how retries work, how verification is performed, and where error states are reported.

### 11.2. Investigating Exposed Data

If logs are found containing tokens or addresses, the system map helps isolate:

- Which services send logs to the collector?
- Which log indices, object archives, or copies contain that field?
- Who has read access, and is it shared externally?
- During which time window did the data exist, and was it exported further?
- Which source loggers, redaction pipelines, TTLs, permissions, and copies need fixing?

An effective diagram not only speeds up incident response but also helps assess impact and propose collection-reduction measures right at the origin.

## 12. Scenarios Requiring Special Attention

### 12.1. Logs Are Not "Harmless Technical Data"

Logs can contain user info, addresses, tokens, and request contents. **Classification must be based on actual content**, not on the logging product name. The map should show both log-generating sources and where logs are queried, exported, and retained.

### 12.2. Backups Are Not "Outside the Lifecycle"

Backups may contain data that expired at the source or data whose usage permissions changed. Identify frequency, retention, restore permissions, storage locations, and mechanisms to re-apply deletion/restriction decisions after restore.

### 12.3. Test Environments Can Be New Data-Receiving Systems

When a production snapshot is brought into staging, a new sharing/processing flow has occurred. Evaluate conditions, actually needed data, permissions, synthetic alternatives, and post-test deletion.

### 12.4. Transferring Data to AI/Analytics May Create a New Purpose

Do not assume customer support or transaction data can be transferred verbatim to AI tools for training, search, or scoring. The map needs source, payload, recipient, where prompts/logs are kept, embeddings, outputs, retention, and approval decisions for the corresponding purpose.

### 12.5. Combining Data Can Change Classification

Two separate datasets may be low-sensitivity, but when joined by identifier or behavior they create new inference capabilities. The map must indicate where JOIN/ETL happens and who has permission to read the resulting set, so risk and sharing necessity can be re-evaluated.

## 13. Updating the System Map When Architecture Changes

A map drawn once and left to age quickly loses value. Map updates must be tied to actual change workflows:

| Change Trigger | What Needs Updating |
|---|---|
| Adding an endpoint or field | Collection point, payload, necessity, classification, logs |
| Adding a service or database | Node, owner, storage location, permissions, retention |
| Adding an event consumer | New edge, received payload, purpose, and access limits |
| Onboarding SaaS or partner | Organizational boundary, sharing purpose, minimal data, duration |
| Adding analytics/AI pipeline | Lineage, transformations, outputs, re-identification risk |
| Opening a new test environment | Test data source, permissions, retention period, copies |
| Changing retention or deletion workflow | Storage locations and deletion/restore flows |
| Changing usage purpose | Re-check fields, classification, labels, recipients, and permissions |
| Decommissioning a system | Check residual data, exports, backups, deletion, and close access |

Reviews should be organized both by **impacting changes** and on a **periodic cadence** suited to risk; do not wait for an audit to discover a service has been transferring new data for months.

### 13.1. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| **Business/Purpose owner** | Defines activities, purposes, and business outcomes |
| **Data owner** | Defines usage scope and data governance decisions |
| **System owner** | Verifies system, interfaces, transmission paths, storage locations, and permissions |
| **Data steward** | Maintains catalog, lineage, taxonomy, metadata, review status |
| **Security/Privacy/Compliance** | Assesses risks and protection conditions per applicable policy |
| **Engineering/Operations** | Configures collection, storage, logging, backup, deletion, and monitoring |
| **Vendor/Partner owner** | Confirms exchange scope with external organizations |

The owner of **a flow** may differ from the owners of the two nodes. Clarify who is responsible for data contract changes and who approves recipients.

## 14. Common Mistakes When Building a System Map

| Mistake | Consequence | How to Fix |
|---|---|---|
| Drawing only application architecture | Missing what is transferred and why | Document each flow with purpose, payload, and owner |
| Listing only databases | Missing APIs, queues, logs, exports, and partners | Inventory every point that reads/writes/transfers/holds data |
| Grouping all fields as "customer data" | Unable to determine which part needs sharing | Attach field categories and field allowlists |
| Ignoring trust boundaries | Failing to see data leaving organization or environment | Mark privilege zones, destinations, recipients, controls |
| Treating encrypted data as needing no classification | Overlooking decryption/restore risks | Classify by content and accessibility |
| Copying source labels to all outputs | Missing risk changes upon transformation/combination | Assess derived datasets, store lineage |
| Drawing flows solely from interviews | Hidden flows and actual configs are missed | Inspect APIs, events, IAM, ETL, logs, backups |
| Treating missing labels as PUBLIC | May misconfigure permissions | Mark NEEDS_REVIEW, apply safe defaults |
| Omitting backups/test | Not knowing where data still exists | Add storage locations, retention, restore, deletion workflows |
| Using one overly detailed diagram | Impossible to maintain and review | One overview diagram, metadata tables, and sub-maps |
| Not updating when features/partners are added | Outdated map, wrong minimization decisions | Tie updates to change reviews |
| Using the map as complete security proof | Diagram exists but policy is unenforced | Test behavior and permissions at control points |

## 15. Practical Exercise: Drawing a System Map and Finding Excessive Flows

An ordering service has the following components:

- Mobile App collects product, quantity, delivery method, and delivery details when needed.
- Order Service saves orders to Orders DB.
- Payment Adapter calls the payment provider.
- Fulfillment Service sends info to the delivery partner.
- Event Bus transmits **OrderCreated** events.
- Analytics Job generates order counts by region and day.
- Logging Platform stores application logs.
- Backup Platform backs up Orders DB.
- Staging is periodically refreshed by an engineering team from production snapshots.

**Scenario:** The engineering team discovers the OrderCreated event contains the entire customer object, logging middleware records the request body, and staging holds real customer data. The analytics team only needs order counts by region/day but is directly reading plaintext emails and detailed addresses.

### Requirements

1. Draw a map with at least **nine nodes** and realistic edges, distinguishing production, external, analytics, and staging.
2. For each edge, note purpose, field groups, expected classification, and control approach.
3. Point out **four flows/storage locations showing signs of excessive processing**.
4. Propose adjustments to fulfill the purpose while minimizing data.
5. Design checks to verify whether sensitive fields still appear in logs, events, and staging after remediation.
6. If a customer needs data deleted per policy, list the systems to inspect besides Orders DB.

### Suggested Solution

| Point to Review | Issue | Improved Design |
|---|---|---|
| Order → Event Bus | Event contains full customer object though consumers only need order ID/status | Build minimal event schema and control versioning |
| App/API → Log | Request body may contain address, contact info, tokens | Log necessary technical metadata; redaction and log sink testing |
| Orders DB → Staging | Production snapshot brings real data to another environment | Use synthetic data; only approved exceptions with controls |
| Orders DB → Analytics | Job reads/transmits plaintext though only needing aggregates | Aggregate within a narrow-privilege zone, restrict output projection |
| Orders DB → Backup | Copies need protection and distinct lifecycle | Document retention, access, encryption, restore, and reconciliation |
| Fulfillment → Partner | Easy to over-send fields | Contract/field allowlist per order, delivery purpose |

**Checks:** compare event payloads against allowlist; create test request scenarios containing controlled test values and confirm sensitive values do not appear in logs; verify staging dataset source and exceptions; verify BI receives only approved aggregated fields.

**Deletion:** besides Orders DB, inspect events/queues, logs, analytics, staging, backups, export files, and data shared with partners within policy scope, obligations, and system capabilities. Do not equate deleting primary data with immediately deleting all copies.

## 16. System Map Quality Checklist

- [ ] Map purpose, scope, environments, owner, and version exist.
- [ ] All places creating, reading, transferring, transforming, storing, and deleting important data are described.
- [ ] Each node has a stable ID, owner, system type, and environment.
- [ ] Each edge has direction, source, destination, purpose, operation, field groups, and recipient.
- [ ] External, production/non-production, and privilege-zone boundaries are shown.
- [ ] Sensitive fields/assets are linked to classification, labels, and catalog metadata.
- [ ] Derived data and key aggregations have lineage for risk assessment.
- [ ] Each recipient has only a field allowlist corresponding to its necessary purpose.
- [ ] Logs, queues, caches, exports, backups, test, and easily forgotten places have been reviewed.
- [ ] Retention, deletion, restore, and lifecycle verification policies exist at storage locations.
- [ ] Evidence confirming actual flows, confidence level, and review status exists.
- [ ] An update process exists when APIs, schemas, partners, purposes, environments, or retention change.
- [ ] Tests show policies attached to the diagram are enforced at actual access points.

**Remember:** A system map is valuable when it enables someone to **trace the path and lifecycle of data** from origin to usage, copies, and end points. It is the foundation for evaluating classification, labeling, and minimization against actual data, rather than relying on assumptions about what an application "ought" to process.

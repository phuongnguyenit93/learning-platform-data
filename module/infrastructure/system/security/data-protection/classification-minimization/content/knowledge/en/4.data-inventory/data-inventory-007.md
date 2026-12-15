# System of record in data inventory

A **System of record (SoR)** is a system designated by the organization as the **authoritative source** for a specific set of business information within a defined scope. This system is responsible for managing valid changes and supplying or confirming the status treated as official when other systems need to reconcile.

For example, an order management system may be the SoR for order IDs, line items, and order statuses; an identity management system is the SoR for account status; a shipping system may be the SoR for the latest delivery scan. Dashboards, caches, or analytics warehouses may display those values, yet that does not make them authorized to modify them.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, identifying the SoR is a key step of **data inventory**: knowing where data originates, who is accountable, which copy receives authoritative updates, and which are merely replicas. From this map, the organization can apply sensitivity labels, limit collection and sharing, apply masking, define retention, delete data, and protect logs, backups, and test data across the entire lifecycle.

## 1. Why identify the System of record?

Modern systems distribute information across APIs, message brokers, data warehouses, search indexes, caches, and reporting tools. Without knowing which system holds authority, several problems occur:

- Two places edit a customer address simultaneously and produce conflicting values.
- Operations does not know where to route data correction requests.
- Analytics consumes stale data and reports inaccurate statuses.
- Personal data copies persist across multiple systems even after the usage purpose has ended.
- Deletion requests are executed in the primary app while data lingers in indexes, exports, logs, or test environments.
- Source data is classified as sensitive, yet a copy receives broader read permissions.

An SoR helps answer foundational questions:

1. **Which record is authoritative?** When two copies differ, which source decides the official value?
2. **Who is permitted to modify?** Which system or workflow may create, update, correct, and end the lifecycle of a record?
3. **Who is accountable?** Which data owner decides meaning, quality, classification, and policy?
4. **Where does data go?** Which systems copy, transform, index, log, or archive the data?
5. **When data changes or must be deleted, which systems must be updated?**

Designating an SoR does not automatically solve these issues. It establishes an **accountability boundary** for designing workflows, APIs, permissions, and lifecycle controls.

## 2. Distinguishing commonly confused concepts

| Concept | Meaning | Key difference to remember |
| --- | --- | --- |
| **System of record (SoR)** | System with authority to record and manage information within a specific scope. | Answers which system holds authority over business state. |
| **Source of truth** | Source trusted to answer a question or verify a value. | Often overlaps with SoR; may be a governed calculation/view across multiple SoRs. Define context rather than using the two terms arbitrarily. |
| **Master data management (MDM)** | Method/process to synchronize and govern master data such as customers, products, organizations. | An MDM hub may hold standardized records or merged identities; not automatically the SoR for every source attribute. |
| **Operational data store (ODS)** | Repository aggregating data for operational queries, typically from multiple sources. | Often holds derived data and lacks authority to alter official values. |
| **Data warehouse/lake** | Store built for analytics or large-scale retention. | Commonly contains snapshots, history, or transformed data; freshness and purpose differ from operational SoRs. |
| **Cache/read replica/search index** | Copies used to accelerate access or search. | Rebuilt or synced from a source; usually not an authoritative write location. |
| **Data inventory/catalog** | Directory of assets, owners, locations, purposes, sensitivity levels, and data flows. | The catalog **describes** SoRs and copies; it does not necessarily hold raw business data. |

An organization may call a source its "single source of truth," but that helps only when paired with **specific scope and conflict resolution rules**. "The CRM system is the SoR for customers" can be overly broad: CRM may manage contacts and marketing channels, identity management governs login state, while billing manages invoice details.

## 3. An SoR must have a clear scope

An SoR need not be a single enterprise-wide database. Authority is typically scoped by **entity, attribute, business process, and point in time**.

Example in a retail platform:

| Information | Illustrative SoR | Consuming systems/copies | Who performs official updates? |
| --- | --- | --- | --- |
| Account activation status | Identity service | Web app, admin UI, cache | Account lifecycle flows inside identity service |
| Order notification email | Customer preference service | Order service, notification worker | Customer or authorized update flow |
| Line items, price at checkout | Order service | Reporting warehouse, customer support | Controlled order creation/adjustment flow |
| Confirmed payment status | Payment service | Order service, dashboard | Payment service via valid reconciliation flow |
| Parcel delivery scan | Logistics service | Order view, tracking page | Authorized shipping system |
| Support ticket content | Support service | Search index, analytics system | Authorized ticket handling workflow |

This example illustrates a **responsibility allocation model**, not a claim that a given system is always the SoR in every enterprise. An organization may design differently, provided authority boundaries are documented explicitly.

### Characteristics of a well-governed SoR

- Clear **data definitions and business rules**, e.g., which states are valid and who may transition states.
- **Controlled write permissions**; consuming systems cannot arbitrarily modify source data.
- **Stable identifiers and reconciliation mechanisms**, e.g., `orderId` and change versions.
- Designated **data owner**, system operators, and discrepancy resolution processes.
- **Change publication rules**, API contracts, or events for downstream copies.
- **Classification, access, retention, and deletion policies** bound to data in its scope.

An SoR can be implemented by a service, a database, or a multi-component workflow. What matters is **where business authority sits and how changes are governed**, not the storage technology name.

## 4. Relationship between SoR and data flow maps

A record can enter an SoR, pass through services, and replicate across multiple places. Recording only the main database name in the inventory is insufficient.

~~~mermaid
flowchart TD
    U["User / business action"] --> API["API checking auth and validation"]
    API --> SOR["Order service + Order SoR"]
    SOR --> EV["Order change event"]
    EV --> VIEW["Read model / status cache"]
    EV --> SEARCH["Search index"]
    EV --> DW["Analytics warehouse"]
    SOR --> BACKUP["Recovery backup"]
    SOR --> LOG["Logs / audit events"]
    VIEW --> WEB["Status UI"]
    SEARCH --> CS["Support agents"]
    DW --> REPORT["Aggregated reports"]
~~~

In the diagram, the SoR manages authoritative order details. The VIEW, SEARCH, and DW branches may be optimized for different purposes. **That does not mean** every copy needs all fields from the SoR.

A sufficiently useful inventory must document:

1. **Origin and authoritative SoR:** where data is created and who approves changes.
2. **Consuming targets and purpose:** which people or services need the data and why.
3. **Sync mechanism:** direct API, events, CDC, batch, manual export, or snapshots.
4. **Transferred fields:** exact columns and granularity; whether encrypted, masked, or transformed.
5. **Latency and consistency:** whether copies update near real time or lag.
6. **Destination access rights and retention:** which systems can read, edit, export, and delete.
7. **Change/deletion propagation:** what the SoR emits so replicas update accurately.

### Do not confuse "freshest data" with "authoritative"

A newly updated cache may hold a newer state than a batch report, yet remain merely a copy. A real-time event collector might also hold raw signals unverified by the SoR. When copies conflict, rely on **designed authority and reconciliation rules**, rather than blindly picking the newest timestamp.

## 5. How to inventory a System of record

Inventory at two levels: **data assets** and **critical data attributes/flows**. An inventory table can include:

| Metadata group | Information to record | Example |
| --- | --- | --- |
| Asset identification | assetId, entity, description | orders_core, "Confirmed customer orders" |
| Asset role | SoR, read replica, derived data, archive | SoR |
| Authority scope | Entities and attributes under system responsibility | orderId, items, orderStatus |
| Owner and steward | Accountable business unit, metadata maintainer | Order Operations / Data Steward |
| System and environment | Service, data store, production/test | order-service, production database |
| Classification | Asset-level and field-level labels where needed | CONFIDENTIAL for personal-linked order data |
| Purpose, processing basis | Usage purpose, applicable basis and obligations | Order fulfillment, delivery, support |
| Consumers | APIs, services, partners, reports | support-service, reporting |
| Flows and sharing method | API/event/CDC, fields, receiving conditions | order-status event |
| Retention and deletion | Policy, timing, related copies | ORDER_RETENTION_POLICY |
| Controls | Access permissions, appropriate encryption, masking, audit | Role-based read-only access |
| Quality and reconciliation | ID, version, latency, drift alerts | orderId, monotonically increasing version |

Metadata should be stored in an updatable, auditable format, such as an organizational data catalog or registry. Do not embed real personal data or secret keys inside catalog entries merely to describe an asset.

### Example catalog record in YAML

This is an illustrative metadata model, not a syntax supported by every catalog tool:

~~~yaml
assetId: order_core
logicalEntity: Order
systemOfRecord: true
authorityScope:
  fields:
    - orderId
    - orderStatus
    - items
  operations:
    - create
    - update
    - cancel
dataOwner: order_operations
technicalOwner: order_platform
environment: production
classification: CONFIDENTIAL
fieldPolicies:
  orderId:
    classification: INTERNAL
    note: "May become more sensitive when joined with accounts"
  shippingAddress:
    classification: CONFIDENTIAL
    note: "Authority must be determined separately for address field"
purposes:
  - order_fulfilment
  - customer_support
consumers:
  - system: order_read_model
    mode: event
    allowedFields: [orderId, orderStatus]
  - system: reporting
    mode: batch
    allowedFields: [orderDate, region, orderCount]
retentionPolicyRef: ORDER_DATA_RETENTION
deletePropagationRef: ORDER_DATA_DELETION_FLOW
reviewTriggers:
  - owner_change
  - new_consumer
  - new_data_field
  - retention_change
~~~

The example intentionally leaves `shippingAddress` with a note "authority must be determined separately." **Never assume** every column inside the order database falls under the order service's authoritative ownership. A field could be copied from customer profiles or logistics systems. When unclear, the inventory must mark it as needing clarification and assign an owner to resolve it.

## 6. Determining the SoR when data is replicated or conflicting

The process for identifying an SoR should rely on **business authority**, not simply where the most data sits:

1. **Frame the business question:** "What is the official payment status of the order?" differs from "What status should the webpage display in the next few seconds?".
2. **List sources holding values:** transactional databases, event streams, read models, support tables, analytics warehouses, export files.
3. **Trace authorized write paths:** which API or workflow produces accepted new values; who has authority to correct errors?
4. **Check conflict rules:** when two systems disagree, which process determines the canonical value and fixes drift?
5. **Document authority scope and approvers:** per entity/attribute; distinguish business state from display state.
6. **Verify against live flows:** trace how changes are emitted, received, and applied, and check for unauthorized writers.
7. **Maintain catalog and review schedule:** architectural, integration, and business process changes can shift the SoR.

If multiple systems are allowed to modify the same attribute, establish **orchestration, precedence, or conflict resolution rules**. Do not record "both are SoRs" and leave winner selection undefined.

### Example of handling inconsistent data

A support ticket shows "delivered," while the courier app shows "in transit." The fix is not picking whichever service has the newer wall-clock timestamp. First verify **which system has authority to confirm delivery**, what each status means, whether any events were delayed, and replay mechanisms. Once the SoR confirms, copies must be updated or flagged for reconciliation.

## 7. How does SoR relate to data classification?

The SoR is a good anchor to establish **semantics, ownership, and initial classification** of data. Still, labels must be evaluated by **content and context at each place of use**, especially when copies are enriched with other data.

| Case | Impact on classification |
| --- | --- |
| Order service stores full delivery address | May fall under CONFIDENTIAL in illustrative policy. |
| Cache stores full address from SoR | Requires commensurate protection, even if short-lived. |
| Search index joins address with email, name, delivery history | Risk may increase because data is easily queryable and linkable. |
| Dashboard shows only monthly order counts in large groups | A lower level may be considered after assessing inference risk, publishing rights, and purpose. |
| Order database backup | Still holds source data; encrypting backups does not automatically lower the label. |
| Logs accidentally record access tokens | Must be treated as holding sensitive secrets and handled as an incident per policy. |

Levels like PUBLIC, INTERNAL, CONFIDENTIAL, and RESTRICTED are **reference models only**. Label names, tier criteria, and enforcement rules must follow the organization's specific policy.

Classification can apply at dataset, field, file, asset, event, or export levels. If a dataset mixes fields of different levels, **actual access permissions to that set** must account for the most sensitive field a user can read.

## 8. SoR, data minimization, and sharing scope

Knowing the SoR avoids re-collecting unnecessary information. Rather than asking users to re-enter emails or copying entire profiles across services, a feature can look up **exact required fields** under approved permissions and purposes.

For example, a delivery tracking screen needs only:

~~~json
{
  "orderId": "ORD-1024",
  "deliveryStatus": "IN_TRANSIT",
  "updatedAt": "2026-11-30T08:30:00Z"
}
~~~

This information can come from a read model synced from the SoR. That screen normally does not need emails, phone numbers, full addresses, payment details, or support chat transcripts.

### Ways to limit replicated data

- **Need-based queries:** read only fields and rows required for a task; queries must enforce resource authorization.
- **Dedicated DTOs or APIs:** responses tailored by role and purpose; avoid exposing full entities or database schemas.
- **Minimal events:** publish reference identifiers and required change fields; subscribers needing extra data must hold separate authorization.
- **Reduced granularity:** use counts, categories, booleans, reference IDs, or masking when objectives are still met.
- **Short retention:** set TTLs and deletion policies on caches, exports, queues, indexes, and intermediate data.
- **Gate new purposes:** every new consumer must be assessed for required fields, access conditions, and retention.

Reducing copies does not mean **every consumer must query the SoR database directly**. Architectures may still need caches or read models for performance, availability, and load isolation. The goal is **keeping the right data, for the right duration, under proper permissions**—not banning all copies.

### Example of designing a minimal event

**Overly broad event:**

~~~json
{
  "type": "OrderStatusChanged",
  "orderId": "ORD-1024",
  "status": "IN_TRANSIT",
  "customerEmail": "customer@example.test",
  "shippingAddress": "<full-address>",
  "paymentDetails": "<payment-data>",
  "supportHistory": ["..."]
}
~~~

**Status-update-only event:**

~~~json
{
  "type": "OrderStatusChanged",
  "eventId": "evt-451",
  "orderId": "ORD-1024",
  "status": "IN_TRANSIT",
  "version": 18,
  "occurredAt": "2026-11-30T08:30:00Z"
}
~~~

The second event reduces shared data and adds `version` so consumers detect stale or out-of-order events. Still, `orderId` and `eventId` can link back to individuals in other systems and require suitable classification and protection. When extended details are needed, consumers should use a separate authenticated and authorized access flow.

## 9. Syncing changes and protecting data across copies

Having an **authoritative SoR for updates** does not mean all replicas stay synchronously up to date. Event-driven or batch architectures exhibit **eventual consistency**. The inventory must document acceptable lag and how stale copies are detected.

Scenarios to address:

| Scenario | Risk | Handling mechanism |
| --- | --- | --- |
| Delayed events | Users see stale status | Expose last-updated timestamps, latency SLOs, periodic reconciliation. |
| Duplicate events | Consumer processes twice | Use `eventId`, idempotency, and appropriate deduplication state. |
| Out-of-order events | Copy reverts to older state | Check per-entity version/sequence before applying. |
| Consumer downtime | Missed updates or deletion requests | Retries, protected dead-letter queues, replay capability, reconciliation. |
| Schema changes | New data misinterpreted or sensitive fields leaked | Schema versioning and field-scope checks on deployment. |
| Broken partner sync | Partner keeps expired or stale data | Exchange contracts, update/deletion confirmations, remediation workflow. |

Event publication must avoid **succeeding at the SoR write while failing and losing event emission**. Consider transactional outbox or equivalent patterns where suitable. Consumers must handle retries and idempotency; never assume exactly-once or ordered delivery across every infrastructure layer.

### Example consumer logic with version check

~~~text
on OrderStatusChanged(event):
    if not authorizedSubscription(event):
        reject()
    current = localReadModel.get(event.orderId)
    if current exists and event.version <= current.version:
        acknowledgeAsDuplicateOrStale()
        return
    applyOnlyAllowedFields(
        orderId = event.orderId,
        status = event.status,
        version = event.version
    )
    acknowledge()
~~~

This **pseudocode** illustrates field restriction and version checks. Production systems must handle atomic version updates, missing versions, sender authenticity, schema validation, and infrastructure failures.

## 10. Retention and data deletion with an SoR

A major benefit of identifying the SoR is knowing the exact authoritative system where **correction, deletion, or end-of-lifecycle** begins. However, deleting a record at the SoR alone is insufficient to conclude data no longer exists elsewhere.

Suppose a customer requests profile deletion and the request is valid under policy after considering retention obligations:

1. **Intake and verify request:** verify identity, data scope, rights, or applicable processing basis.
2. **Determine SoR scope:** which attributes can be deleted, which must be retained due to specific obligations, and who approves.
3. **Execute at authoritative source:** delete, hide, disable, or separate retained portions per approved decision.
4. **Notify consumers and copies:** read models, search indexes, caches, data warehouses, service providers, exports, and systems that received data.
5. **Handle logs and backups:** account for data in logs, immutable backups, archives, and rotation schedules; control restore paths so deleted data does not reappear.
6. **Track outcomes and errors:** record processing status per target, retries, reconciliation, and exception handling.
7. **Retain minimal evidence:** log the request and outcome sufficiently to demonstrate compliance, under its own appropriate retention period.

~~~mermaid
flowchart TD
    R["Deletion request / retention expired"] --> V["Verify scope and obligations"]
    V --> O["SoR processes authoritative data"]
    O --> P["Propagate changes / copy handling requests"]
    P --> C["Caches, read models, indexes"]
    P --> W["Warehouse / exports / partners"]
    P --> B["Archives, logs, backups per policy"]
    C --> Q["Reconcile status"]
    W --> Q
    B --> Q
    Q --> X{"Any unprocessed target?"}
    X -->|Yes| Y["Retry / handle exceptions"]
    Y --> Q
    X -->|No| Z["Record completion within verified scope"]
~~~

**Do not automatically delete every category of data merely because an entity is deleted from the SoR.** Accounting records, transaction evidence, or audit logs may carry separate retention obligations; assess valid basis, scope, and duration. Conversely, never use the existence of a backup copy as an excuse to retain operational data indefinitely once its purpose has ended.

For immutable backups, policies may require lifecycle expiration/rotation rather than immediate per-record deletion, combined with controls preventing deleted data from being restored into live operations. Reporting "completed" must reflect actually processed scope and clearly state documented exceptions in internal procedures.

## 11. SoR, logs, backups, and test data

Copies outside the main business path are often missed during inventory:

| Copy or generated data | What to record in inventory | Critical controls |
| --- | --- | --- |
| **Logs and traces** | Emitting system, possible fields, receiver, read permissions, retention | Do not log tokens, passwords, excess payloads; restrict event fields and exports. |
| **Backups** | Backed-up source, data scope, schedule, storage location, expiration date, restore process | Protect commensurate with source data; verify restore permissions and lifecycle. |
| **Cache/read model** | Copied fields, TTL, lag, invalidation mechanism | Limit fields, enforce read permissions, handle SoR updates/deletions. |
| **Search index** | Searchable fields, linkability, query/export rights | Do not index unnecessary sensitive fields; protect index per contents. |
| **Data warehouse** | Source tables, transformations, usage rights, granularity, retention | Prefer aggregated data; limit individual linking when unneeded. |
| **Test/staging** | Whether real data is used, data generation source, lifecycle | Prefer dummy data; any exception must be approved and protected equivalently. |
| **File exports** | Creator, recipient, purpose, timestamp, fields | Protect transfer channels, restrict sharing, set deletion deadlines. |

Copying production to test **does not make the data less sensitive** simply because it sits in a test environment. Masking or pseudonymization also does not automatically render data anonymous: evaluate re-identification risk and whether mapping data still exists.

For logging, record only **strictly necessary event metadata** such as correlation IDs, action types, statuses, and durations. If logs accidentally capture secrets or sensitive profiles, stop new emission, assess where data propagated, and handle via incident response.

## 12. Governance responsibilities and common mistakes

### Who does what?

- **Data owner:** accountable for business definitions, SoR scope, classification, purpose, sharing, and retention decisions.
- **Technical owner:** implements APIs, write controls, source operations, and reliable change publication.
- **Data steward:** maintains metadata, reference data, quality rules, drift tracking, and review schedules.
- **Consumer owner:** justifies data retrieval needs, protects and deletes copied data per approved policy.
- **Security/privacy:** assists in assessing risk, sensitivity labels, access/sharing scope, and processing obligations.
- **Operations/recovery:** manages backups, logs, reconciliation, incidents, and restore workflows.

One person or team may hold multiple roles, provided responsibilities are explicitly assigned.

### Mistakes to avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "One database is the SoR for everything." | Ignores per-attribute ownership or externally synced sources. | Record SoR per entity/field and business process. |
| "Whichever system has the newest data is the SoR." | Confuses real-time copies or unverified records with official data. | Use approved authority and reconciliation rules. |
| "With an SoR, we don't need to inventory copies." | Misses indexes, warehouses, logs, backups, and partner data. | Record lineage and consumers for every flow. |
| "Every consumer can fetch the entire entity." | Increases excess data, exposure risk, and ops cost. | API/event contracts expose only fields needed for purpose. |
| "Deleting at the SoR means deletion is finished." | Copies persist, get restored, or keep exporting elsewhere. | Track propagation, reconciliation, backup lifecycle, and exceptions. |
| "Backups, logs, and tests don't need classification." | Sensitive data moves into broadly accessible environments. | Classify by actual content and purpose everywhere stored. |
| "SoRs are identified once and never change." | Accountability maps rot during system refactoring. | Review when adding fields, integrations, purposes, or migrating services. |

## 13. Case exercise: customer data inventory

A team operating a retail system finds the following assets:

~~~text
identity-db: accountId, loginStatus
customer-profile-db: accountId, contactEmail, notificationPreference
orders-db: orderId, accountId, items, status
support-search-index: ticketId, accountId, contactEmail, message
analytics-csv: accountId, orderId, deliveryStatus, contactEmail
backup-archive: snapshot of orders-db and customer-profile-db
test-db: partially processed copy from production
~~~

The business team asks to build a dashboard: **"Weekly successfully delivered orders"** and wants read access to all seven assets "to ensure completeness."

### Requirements

1. Which assets are likely the SoR for account status, contact information, and order status?
2. Which assets are likely copies/derived data? Who must own their classification and retention?
3. Which fields does the dashboard actually need? Does it need emails, ticket contents, or login status?
4. When a contact email update arrives, which system performs the official change and which systems must be updated?
5. Upon a valid deletion request for a customer, which targets must be evaluated under policy?

### Suggested solution

**Question 1.** In this illustrative architecture, `identity-db` likely holds authority for account status; `customer-profile-db` likely holds email and notification preferences; `orders-db` likely holds official order info. Verify where changes are accepted and approved rather than concluding solely from database names.

**Question 2.** The search index, CSV file, archive, and `test-db` are likely copies or derived data. They still require accountable owners, purposes, labels, access permissions, and distinct retention lifecycles. Logs/backups in particular may retain source data at matching sensitivity levels.

**Question 3.** To count weekly successfully delivered orders, aggregation may need date/week, status, and a deduplicated order count. The output needs only week and count. Emails, ticket messages, login status, and attachments contribute nothing to that goal. Apply duplicate-counting safeguards and small-group suppression checks where needed.

**Question 4.** Update the email at the authoritative SoR for `contactEmail`, then notify authorized consumers. The search index or CSV are not appropriate places for users to edit official emails. Copies should retain emails only when backed by an approved purpose.

**Question 5.** Evaluate the corresponding SoRs, search index, exported CSVs, caches if any, archives/backups, logs, and test data, as well as partners that received data. Do not bypass retention obligations or immutable backup mechanics; document actual scope, limits, and outcomes.

### Self-assessment checklist

- Can I pinpoint the **SoR per entity/attribute** and explain the business rationale?
- Do I know **who holds write authority** and how consuming systems obtain data?
- Does the inventory document **copies, purposes, recipients, fields, classification, and retention**?
- Do API/event contracts exclude **fields not serving the purpose**?
- Are **sync, reconciliation, error handling, and cascading deletion** defined when source data changes?
- Are logs, backups, exports, and test data **protected per actual content**?
- Are owners and review triggers set when **data flows, workflows, or architectures** change?

**Expected learning outcome:** learners accurately identify Systems of record with clear authority boundaries, distinguish SoRs from copies and derived sources, build inventories capturing lineage, use classification labels and minimization principles to restrict shared fields, and govern updates, retention, and deletion across consuming systems.

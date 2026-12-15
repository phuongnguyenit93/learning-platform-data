# Data inventory

## Learning Objectives

After this lesson, learners can:

- Explain what **data inventory** is, its purpose, and its role in data classification, minimization, and protection policies.
- Define the inventory scope from source data to data transmitted via APIs, queues, caches, logs, backups, exports, analytics systems, testing environments, and third parties.
- Design an inventory record containing **asset, content, location, owner, purpose, recipients, sensitivity label, retention period, and deletion mechanism**.
- Diagram data flows and explain why data sources, copies, transformations, and receiving systems must be linked in the inventory.
- Conduct a verified inventory cycle, keep it updated when systems change, and use the results to reduce collection, restrict sharing, apply masking, and manage the data lifecycle.

## 1. What is data inventory?

**Data inventory** is the activity of **discovering, describing, recording, and maintaining a catalog of the data assets that an organization collects, generates, stores, processes, transmits, or shares**. A useful inventory must allow operators to locate data, know who is accountable for it, understand why it exists there, trace where it flows, and know how it is handled from creation until expiration.

For example, a retail application has a phone number field in the customer table. Knowing only the column name `customers.phone` is not enough. The phone number may also appear in JSON sent to shipping carriers, daily CSV exports, lookup caches, event records, error logs, backups, and test data. **A data inventory must capture the relevant locations and replication flows**, even when the data no longer resides only in the source table.

You can think of an inventory as an operational map:

- **What:** which data exists, including data categories, fields/attributes, and record sets?
- **Where:** in which systems, environments, repositories, and logical locations does the data reside?
- **Why:** what is the purpose of collecting, using, sharing, and retaining it?
- **Who:** who is the owner, who operates it, who has read access, and who receives the data?
- **How:** how is the data created, transmitted, transformed, copied, protected, and deleted?
- **When:** when is the data created, how long is it retained, and when is the inventory updated?

**The most important output** is a queryable, verifiable, and maintainable catalog—not merely a one-time spreadsheet.

### 1.1. Inventory is the foundation for data protection

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, the goal is to design data classification and minimization policies across the entire lifecycle. The inventory is one of the essential inputs for this work:

- **Classification:** knowing which datasets need assessment and sensitivity labeling, without missing copies or combined datasets.
- **Minimization:** identifying over-collected data fields, copies that no longer have a purpose, and sharing paths broader than necessary.
- **Masking and access control:** knowing where data must be masked, who is allowed to see raw values, and which downstream systems need equivalent policies.
- **Retention and deletion:** finding every place holding data to apply retention periods, valid deletion requests, retention exceptions, and recovery procedures.
- **Protecting logs, backups, and test data:** avoiding situations where the primary database is tightly protected while sensitive data leaks through logs, snapshots, or testing environments.

An inventory **does not automatically protect data**: it provides the catalog and context for people, processes, and tools to enforce controls.

## 2. Related but non-identical concepts

| Concept | Core question | Output or scope |
|---|---|---|
| **Data inventory** | What data exists, where is it, why does it exist, and who is accountable? | Asset catalog, owner, purpose, storage location, inbound/outbound flows, lifecycle |
| **Data classification** | How sensitive is the data and how must it be protected? | Labels, sensitivity criteria, protection requirements, and basis for application |
| **Data catalog** | Which datasets can users discover and understand? | Tool or system storing metadata, glossary, search, and descriptions |
| **Data lineage** | Where did the data come from, how was it transformed, and where does it go? | Source–destination relationships, processing flows, dependencies, and transformations |
| **Data mapping** | Which systems, organizations, or third parties do data flows traverse? | Processing diagrams, ingress/egress points, recipients, purposes |
| **Data minimization** | Can we collect, keep, or share less? | Decisions to restrict fields, records, copies, retention periods, and recipients |
| **Retention schedule** | How long must/may data be kept based on purpose and obligations? | Retention periods, trigger events, exceptions, expiration/deletion procedures |

A data catalog can serve as **the place where the inventory is stored**, but buying or installing a catalog does not prove the inventory is complete. Lineage is a very useful component of an inventory; classification labels should be attached to the catalog, yet they must still originate from the organization's **classification policy**.

For example, the inventory confirms that `shipping_exports` resides in object storage, is managed by the Logistics team, and is sent to a partner. Classification evaluates that an export containing names, addresses, and phone numbers may require a high level of protection. Minimization recommends exporting only active orders and deleting the file after an approved period. Those three activities are distinct decisions, but they rely on shared information about the asset.

## 3. What should be inventoried?

Do not inventory only production databases. The scope must be defined based on **actual data and processing flows**. Common categories include:

| Asset group | Examples | Easy-to-miss items |
|---|---|---|
| Primary databases and storage | PostgreSQL, MySQL, MongoDB, object storage, file servers | Temporary tables, legacy archives, flexible JSON fields, multi-region storage |
| Transmission and processing flows | REST APIs, webhooks, ETL, message queues, event streams, batch jobs | Payloads in retries, dead-letter queues, memory buffers, debug content |
| Caches and indexes | Redis, search indexes, CDN caches | TTLs differing from source, cache keys containing data, snapshots and replicas |
| Logs and telemetry | Application logs, access logs, audit logs, traces, APM | Request/response bodies, headers, tokens, error payloads, intermediate collectors |
| Copies and recovery | Database replicas, backups, snapshots, archives | Inconsistent retention, old restore points, immutable copies |
| Analytics and reporting | Warehouses, BI, aggregate tables, data lakes | Combined datasets, full history, extracts sent to other teams |
| Testing and development | Staging databases, test fixtures, demo environments | Production copies, test logs, shared accounts, manual data |
| Exports and collaboration files | CSVs, spreadsheets, PDFs, email attachments | Local downloads, shared folders, public links, re-uploads |
| Third-party integrations | Shipping carriers, email services, payment providers, customer support | Data after transmission, onward processors, permission scope, and retention time |

You can **inventory with progressive granularity**: start at the system and dataset level for coverage, then describe sensitive columns/fields and flows requiring strict governance. It is not necessary to create a separate inventory record for each business row. Choose an inventory unit small enough to manage owners, labels, permissions, retention, and deletion consistently.

### 3.1. Data categories to identify

To prepare for classification, the inventory should describe **data categories**, such as:

- Identifying/contact information: names, emails, phone numbers, addresses, and identifiers linkable to an individual.
- Account, transaction, contract, and payment data.
- Authentication secrets: tokens, API keys, passwords, or privileged credentials; the inventory itself **must never store secret values**.
- Behavioral and event data: access timestamps, user actions, location if processed.
- Internal or business-confidential data: product roadmaps, enterprise customer information, algorithms, operational documentation.
- Public data authorized for release.

Do not assume `customer_id` or hashed strings are harmless by default. If they can be linked with another table to trace back to an individual, they still require contextual assessment. "Data category" describes nature; "sensitivity label" is a policy decision.

## 4. Which fields does an inventory record need?

Organizations may manage metadata using spreadsheets, YAML, databases, or dedicated catalogs. Regardless of the tool, distinguish **minimum fields needed for identification and accountability** from extended governance fields.

| Field | Meaning and question to answer |
|---|---|
| `asset_id`, `asset_name` | Stable identifier and asset name; avoid relying on mutable display names |
| `asset_type`, `environment` | Database/table/file/event/log/backup; production, staging, or test? |
| `system`, `location` | Storage system/logical path/bucket/schema; do not record passwords, keys, or URLs containing credentials |
| `data_owner`, `technical_custodian` | Who decides purpose, access, and retention; who holds technical responsibility? |
| `data_categories`, `fields` | Notable data categories and fields; does it contain direct/indirect identifiers? |
| `source`, `downstream` | Source, destinations, transformations, copies, partners; can it be traced back to the origin? |
| `purpose` | Why is it collected/processed/stored/shared; is the purpose confirmed or merely assumed? |
| `classification` | Policy label and rationale; is it re-evaluated when data is combined? |
| `access_scope` | Authorized roles or groups, administrative permissions, external sharing, and export conditions |
| `retention_rule` | Retention start trigger, duration, permitted exceptions, and policy document |
| `deletion_mechanism` | Expiration jobs, deletion APIs, handling on backup restore, and verifier |
| `last_verified_at`, `review_owner` | Most recent verification time and who is responsible for updates |
| `verification_state`, `evidence` | Verified/unverified; evidence sources: schema scan, owner review, config, audit |
| `policy_reference` | Reference to approved classification, sharing, minimization, and retention policies |

**Minimum viable fields** typically include identifier, location, category/content, owner, purpose, source/destinations, and verification status. Fields for classification, retention, deletion mechanism, and access permissions should be added early for assets containing sensitive data or subject to lifecycle governance requirements.

When information is missing, record `unknown`/`needs_review`, a deadline for clarification, and an owner to resolve it; never fill in assumed values as verified data.

### 4.1. Example YAML describing an asset

The example below is **illustrative metadata**, not a configuration capable of automatically enforcing permissions, masking, or deletion:

```yaml
asset_id: orders.shipping_details
asset_name: Shipping details
asset_type: database_table
system: order-service
environment: production
location:
  engine: postgresql
  database: orders
  schema: public
  table: shipping_details

data_owner: logistics-operations
technical_custodian: order-platform
purpose:
  - fulfill_customer_orders

data_categories:
  - customer_contact
  - delivery_address
fields:
  - name: order_id
    category: linkable_identifier
    classification: CONFIDENTIAL
  - name: recipient_phone
    category: direct_contact
    classification: RESTRICTED
  - name: delivery_address
    category: physical_address
    classification: RESTRICTED

sources:
  - checkout-api
downstream:
  - asset_id: shipping.dispatch_event
    transfer: event
  - asset_id: operations.backup
    transfer: scheduled_backup
  - asset_id: logistics.partner_delivery
    transfer: approved_integration

access_scope:
  - order-fulfillment-role
  - approved-support-role

retention_rule: shipping-data-lifecycle-policy
deletion_mechanism: lifecycle-job-with-backup-exceptions
classification_policy: data-protection-policy-v1
verification_state: verified
last_verified_at: "2026-11-30"
review_owner: data-governance
```

In the example above, `CONFIDENTIAL` and `RESTRICTED` are **hypothetical labels from a sample policy**, not a universal mandatory standard. Classification must rely on actual policy, purpose, and impact level. Listing a `retention_rule` in YAML does not mean the system has implemented a deletion job; separate operational evidence is required.

## 5. Executing data inventory as a process

A practical process combines technical discovery with business confirmation. Schema scanning can point out a `phone` column, but it cannot on its own explain **why the organization keeps it, who it is shared with, and how long it is retained**.

### Step 1: Define scope and accountable owners

List systems, environments, business units, priority data types, and the goal of the inventory cycle. Identify the data owner who approves usage and retention; operations engineers can serve as technical custodians. In small teams, one person may hold both roles, but accountability must still remain transparent.

You may prioritize assets containing customer data, authentication secrets, financial information, systems exporting to third parties, and assets lacking an owner. Risk-based prioritization helps start early, while still maintaining a plan to **cover the entire scope**.

### Step 2: Discover systems and data assets

Combine sources:

- Application and repository lists maintained by infrastructure teams; job, cache, message broker, log collector, and backup configurations.
- Database schemas, metadata from API contracts, event schemas, object storage structures, and file shares.
- Business workflows, owner interviews, and personnel performing manual export/import tasks.
- Partner integration documentation, reports, and data pipelines.

Discovery or DLP tools help detect sensitive data patterns, but false positives/false negatives and scan scope must be verified. In sensitive environments, **prioritize reading metadata rather than extracting real content**; if sampling is needed, proper permissions, purpose, limits, and safeguards must be in place.

Example of querying column metadata on PostgreSQL without fetching customer data:

```sql
SELECT table_schema, table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name, ordinal_position;
```

A column list only aids discovery; names like `payload` or `notes` do not confirm whether a field holds sensitive data. Application context and owner confirmation must be added.

### Step 3: Describe purpose, access, and lifecycle

For each asset, ask:

1. For what purpose is the data collected or generated?
2. Which users, services, roles, and partners receive or access it?
3. Which fields and records are genuinely necessary for that purpose?
4. Does the asset have production/test partitions, copies, history, temporary data, or backups?
5. Who decides retention periods and exceptions, and where is the deletion mechanism?
6. Do logs, traces, queues, and exports contain the same data?

Record **source evidence** and mark unverified information. Verbal answers often diverge from live permissions and running configurations; reconcile both.

### Step 4: Diagram flows and link copies

An inventory is far more valuable when it is not just a disconnected list. Record **source → transform → destination** relationships with flow type (API, event, ETL, file export, backup), frequency, field scope, destination, owner, and purpose.

```mermaid
flowchart LR
    U[Customer] --> A[Checkout API]
    A --> D[(Order DB)]
    A --> Q[Order event]
    Q --> S[Shipping integration]
    S --> T[Shipping partner]
    D --> R[(Read replica)]
    D --> B[(Backup)]
    D --> W[Analytics warehouse]
    A --> L[Logs and traces]
    D --> X[Staging/test]
```

The diagram above is an **assumption to be verified**. Reality may also include caches, object storage, retry histories, dead-letter queues, downloaded reports, or third-party systems managed by partners.

### Step 5: Map to classification and protection policies

Based on content, linkability, and the impact if data is exposed, altered, or unavailable, link each asset to its policy label. A table containing fields of varying sensitivity may need column-level metadata; an export combining multiple fields must be re-evaluated in context.

Once the label is known, determine required controls: need-to-know permissions, appropriate masking, encryption, logging rules, sharing controls, retention/deletion, and copy checks. The inventory records **intended/existing controls** with evidence; if not yet implemented, record the missing state rather than assuming "protected."

### Step 6: Review with owners and maintain

Business owners confirm purpose and recipients; engineering confirms locations, configurations, lineage, retention, and deletion mechanisms. Record the verification timestamp and review schedule, and integrate inventory updates into the change management process.

Events that should trigger a review include: creating a new table/column, adding an API/event field, integrating a new vendor, deploying an ETL job, changing a retention policy, changing a storage location, exporting data to a new system, creating a production snapshot, or changing the purpose of use.

**Inventory is a continuous activity**, which can be supported by automated drift detection and verification by accountable owners.

## 6. End-to-end example: inventorying an ordering system

Suppose customers register accounts and place orders on a website. The application needs names, phone numbers, and addresses for delivery, while the analytics team wants order counts by region. Engineering operates logs, staging, and backups.

### 6.1. Initial catalog

| ID / asset | Data / purpose | Owner | Source and downstream | Lifecycle to verify |
|---|---|---|---|---|
| `customer.profile` — production PostgreSQL | Name, phone, email; account management | Customer Operations | Registration API → order-service, cache, backup | Per account lifecycle and applicable obligations |
| `order.shipping` — shipping table | Recipient name, phone, address, order ID; delivery | Logistics | Checkout → shipping event, partner | After order closure, evaluate retain/delete conditions |
| `shipping.dispatch_event` — queue | Order ID, status, payload if any; dispatch | Order Platform | Order API → shipping worker, DLQ | Queue and DLQ retention must be declared separately |
| `analytics.order_summary` — BI warehouse | Order counts by week and region; reporting | Analytics | ETL from orders → dashboard | Per approved reporting period |
| `app.request_log` — log collector | Request ID, endpoint, error code; investigation | SRE | Gateway, API → log store and archive | TTL and error log contents must be inspected |
| `staging.customer_fixture` — test data | Simulated buyer data; testing | QA | Generator or approved copy | Keep only for testing duration |
| `recovery.orders_backup` — backup | Order data snapshots; recovery | Infrastructure | PostgreSQL → backup store → recovery environment | Per RPO/RTO and backup retention schedule |
| `partner.shipping_payload` — carrier | Fields needed for delivery; contractual processing | Logistics / Partner Manager | Shipping worker → partner | Storage, onward sharing, and deletion agreement |

This table already shows **location, content, purpose, owner, and destinations**, yet several items still require live verification. That is the right behavior: an inventory must not be marked "complete" if DLQ retention, export storage locations, or carrier deletion mechanisms are unknown.

### 6.2. From inventory to minimization decisions

| Finding from inventory | Assessment question | Example decision |
|---|---|---|
| Event contains the entire customer object | Does the worker need every field? | Send `order_id` and minimal metadata; fetch details as needed if availability requirements allow |
| Error log contains request body | Are phone numbers/addresses needed for debugging? | Use request ID and error codes; redact before logging |
| BI warehouse holds detailed customer tables | Do reports need identifiers? | Aggregate order counts by region/period; assess re-identification risk |
| CSV export to partner contains all orders | Can it be limited to orders in transit? | Transmit only the required orders, fields, and timing |
| Staging receives production snapshots | Can testing use synthetic data? | Generate simulated data or handle approved exceptions with time limits |
| Backup lacks a clear expiration schedule | How many copies are needed for recovery? | Evaluate RPO/RTO, retention requirements, encryption, permissions, and documented retention |

**Key connection:** Inventory tells *where data exists*, classification indicates *sensitivity level*, and minimization asks *whether presence, content, and lifespan can be reduced*. The inventory must be updated alongside deployed changes, or the catalog will quickly drift.

## 7. Data inventory for retention and deletion management

A valid deletion request or retention expiration policy cannot be fulfilled completely by knowing only the primary database. **Originals, copies, transformations, exports, and receiving systems** must be traced.

A typical workflow:

1. **Identify the subject and processing scope:** Which assets hold relevant data? Are any retention obligations or exceptions applicable?
2. **Look up lineage and copies:** Databases, caches, search indexes, queues, logs, exports, analytics, staging, backups, and partners.
3. **Plan per asset:** Delete, hide/mask, isolate from access, expire per lifecycle, or record approved exceptions, depending on data type and obligations.
4. **Execute and verify:** Run deletion/expiration workflows, verify results, monitor errors, and handle controlled retries.
5. **Handle recovery copies:** For immutable backups, individual record deletion may not be feasible; restrict access, apply authorized retention, and enforce re-deletion upon restore when required.
6. **Update the inventory:** Record status, evidence, and flow changes; avoid writing sensitive values into deletion audit logs.

**Note:** Recording "deleted at source" does not prove deletion across all copies. Cache TTLs also do not automatically purge data in cache backups, retry queues, or downloaded exports. Verification scope and remaining exceptions must be documented explicitly.

### 7.1. Copies outside direct control

When sending data to a partner, the inventory must record: **recipient, field set, purpose, policy basis/sharing conditions, retention period, protection obligations, contact person, and how to request deletion confirmation**. Do not assume data vanishes immediately when your side calls a revocation API. Downloaded files or email attachments may also remain outside the system.

Backups may need to be kept for recovery and retention obligations. Policy must specify how access is restricted and how data is handled when a backup is restored, rather than promising that all backups are modified immediately.

## 8. Safe inventorying: do not expose data while creating an inventory

The inventory process itself can inadvertently create a new copy of sensitive data. Therefore, minimization principles must be applied **to the inventory itself**:

- **Store metadata, do not collect full real values.** Usually only table/column names, data categories, logical locations, and labels are needed. Avoid copying phone numbers, emails, tokens, passwords, or customer records into inventory spreadsheets.
- **Restrict who can view the inventory.** Asset names, security locations, system relationships, or permission details can be sensitive. Do not expose connection strings containing credentials or administrative endpoints.
- **Tier information on a need-to-know basis.** Business staff may view descriptions and owners; operations teams may view configuration details; unrelated personnel do not need the entire topology.
- **Scan data in a controlled manner.** Use least-privilege accounts, limit sampling, protect results, and avoid sending real data into logs or unapproved tools.
- **Keep reasonable change history.** Record who changed metadata, why, when, and the evidence source; change logs also need retention and access policies.
- **Distinguish discovery from verification.** Automated tools inferring data types from column names or sample values can be wrong. Use statuses such as `discovered`, `owner_reviewed`, `verified`, or equivalent.

A well-designed inventory reduces risk; an inventory containing raw customer data and shared broadly can become a new leak vector.

## 9. Maintaining accuracy and measuring inventory quality

Completeness does not mean every cell has a value. A catalog with many fields that is not updated across releases quickly becomes useless.

### 9.1. Embedding inventory into change management

Checkpoints can be placed in feature design and release workflows:

- When adding a table/column, API field, or event: check purpose, data category, owner, label, and destinations.
- When adding a pipeline/partner: record source–destination, field set, access permissions, retention, and deletion responsibilities.
- When changing logs, backups, or observability config: check whether data is copied elsewhere.
- When changing retention or deletion policies: update asset mappings, workflows, and execution evidence.
- When discovering an unlisted asset: create an item **requiring review** and assign an owner rather than silently ignoring it.

Automated drift detection between schemas/infrastructure definitions and the inventory is helpful, but accountable people must still confirm business context.

### 9.2. Quality metrics

| Metric | Interpretation | Caveats to note |
|---|---|---|
| **Coverage** | Share of in-scope assets included in the inventory | Requires an independent reference list; cannot use only inventory counts as the denominator |
| **Ownership completeness** | Share of assets with a confirmed owner | Having an owner name listed does not prove that person accepted accountability |
| **Purpose completeness** | Share of assets with a clear processing purpose | "Internal use" is too vague for minimization decisions |
| **Lineage coverage** | Share of critical flows/destinations documented | Must inspect out-of-band copies such as CSVs, emails, and backups |
| **Classification coverage** | Share of sensitive assets with confirmed labels | Stale labels can be wrong when data changes or is combined |
| **Retention coverage** | Share of assets with retention rules and end-of-lifecycle mechanisms | Policy name alone is insufficient; execution must be verified |
| **Freshness** | Share of assets reviewed within the defined interval | Review cadence should reflect risk and rate of change |
| **Unowned/unknown assets** | Number of assets without confirmed owner, purpose, or destination | Track trends and resolution time; avoid "hiding" unclear assets |

There is no single mandatory percentage threshold for all organizations. Choose targets, review cadences, and evidence methods based on scale, data sensitivity, operational needs, and applicable policies.

## 10. Common mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Inventorying only production databases | Missing logs, snapshots, test environments, reports, and exports | Survey data in transit, temporary, replicated, and shared data |
| Assuming listing table/column names is enough | Purpose, owner, destinations, and retention remain unknown | Add business metadata, lineage, lifecycle, and evidence |
| Storing real data inside the inventory file | The catalog becomes a new sensitive copy | Use metadata, data categories, and references instead of real values |
| Equating data labels with the inventory | Cannot find locations or copies despite having a policy | Separate asset discovery from sensitivity assessment, then link both |
| Labeling only at the database level | Datasets with highly sensitive fields are under-protected | Classify down to column/file/flow level when needed |
| Treating every column name as definitive proof | Missing JSON, free text, tokens in logs; false positives | Combine technical scans, business context, and owner review |
| Not linking sources to downstream consumers | Unknown where to update/delete when data changes | Record lineage and destinations for each key flow |
| Populating the inventory only once | Catalog becomes stale after releases | Set update triggers on schema, API, integration, and storage changes |
| Filling "30-day retention" for every asset | May conflict with purpose, recovery, or retention obligations | Define rules by purpose, asset type, and approved policy |
| Assuming UI masking covers every copy | Logs, backups, exports, and test still hold raw data | Inventory and control each place where data actually exists |

## 11. Lab: building an inventory for a receipt-sending feature

**Scenario:** An ordering application builds an email receipt feature. An API generates a PDF containing customer name, order ID, total amount, and delivery address. The PDF is stored in object storage for seven days for re-download. An email service forwards the file to an external provider. The system logs send operations, backs up object storage under recovery policy, and syncs order data to the BI warehouse.

**Requirements:**

1. List at least eight assets or processing points to inventory, including copies: API request, order in database, PDF, object storage, email service, email provider, logs, backups, and BI if relevant.
2. For each asset, record `asset_id`, owner, environment/logical location, data category, purpose, source, destination, retention period, and expiration handling. Mark unknown information as `needs_review`.
3. Sketch the flow `order data → PDF generator → object storage → email provider → recipient` along with log, backup, and BI branches.
4. Identify which fields require sensitivity label evaluation; explain why the PDF may be more sensitive than a standalone order ID.
5. Propose three data reduction actions, such as not logging raw PDFs, limiting download link lifespan, and keeping only appropriate aggregated metrics in BI.
6. Describe how to verify a seven-day deletion or expiration requirement without assuming backups/partners also deleted immediately.

### Suggested solution

| Asset | Inventory entries to record | Next questions or actions |
|---|---|---|
| `orders.order` | Order data source, owner, order fields, purpose, retention | Which fields are truly needed to generate a receipt? |
| `receipts.pdf_object` | Bucket, logical object key, data inside PDF, owner, source, 7-day TTL | Does the PDF include an unnecessary address? Are download limits and auto-expiry enforced? |
| `email.send_request` | Transmission path, recipient, fields, retries, status | Why keep the body/attachment after sending? |
| `email.external_provider` | Provider, purpose, data types, retention time, and processing terms | Is there a mechanism to confirm deletion/retention per agreement? |
| `logs.receipt_delivery` | Log collector, logged fields, owner, permissions, and retention | Are emails, addresses, document links, or tokens in logs? |
| `backup.receipts` | Recovery copies, retention schedule, encryption, restore permissions | If an expired PDF is restored, is there a process to re-apply deletion? |
| `analytics.order_metrics` | Data types ingested into BI warehouse and purpose | Can it be reduced to daily count of successfully sent receipts? |
| `support.download_activity` | Download/export history, accessor, timestamp | Are additional downloaded files or external share URLs created? |

The seven-day mark in the scenario applies only to **the PDF in object storage under the exercise assumptions**. It should not be generalized as the retention period for the recipient's email, backups, transaction metadata, or other assets without determining actual policy.

**Pass criteria:** The inventory enables someone who did not directly build the feature to determine **where the data resides, who is accountable, why it is kept, who receives it, how it is protected, and which copies must be handled when the lifecycle ends**.

## 12. Checklist for operationalizing data inventory

- [ ] Systems, environments, and data scope to inventory are defined.
- [ ] Each asset has a stable ID, type/content, location, and accountable owner.
- [ ] Confirmed processing purpose and data source/destinations are documented.
- [ ] Key copies are mapped: caches, logs, queues, exports, BI, backups, test, and third parties.
- [ ] Data categories, classification labels, or pending-assessment status are recorded.
- [ ] Access permissions, sharing scope, and corresponding masking requirements are documented.
- [ ] Retention rules, expiration/deletion mechanisms, and exception/backup handling are defined.
- [ ] Discovery/verification evidence, review timestamps, and update owners are recorded.
- [ ] Processes exist to detect new assets and update the inventory when designs change.
- [ ] The inventory does not store raw sensitive data or unnecessary authentication secrets.

**Takeaway:** Data inventory does not merely record "which tables exist." A useful inventory describes **the data, usage context, accountable people, locations, sharing flows, and lifecycle**. When properly maintained, it enables classification, minimization, masking, retention, data deletion, and protection of commonly overlooked copies.

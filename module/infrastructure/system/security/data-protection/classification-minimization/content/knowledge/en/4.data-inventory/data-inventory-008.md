# Data location

## 1. What is data location in a data inventory?

In a **data inventory**, *data location* describes **which places and components data resides in or is processed at**: business systems, databases, buckets, analytics warehouses, copies, devices, infrastructure regions, and third-party systems.

Distinguish this concept from **an individual's personal location data** such as GPS coordinates, delivery addresses, or movement history. In this lesson, *data location* refers to **where the data asset sits within the system architecture**. A dataset may contain personal location details—that is the *data content*—whereas data location is *where that dataset is stored or processed*.

For example, a customer email may exist simultaneously in:

- The `customers.email` column in an operational database.
- A notification queue and a service cache.
- Intermediate staging files inside an ETL job.
- A table in a data warehouse.
- API payloads, application logs, or error tracking systems if misconfigured.
- Snapshots, backups, recovery copies, or test datasets.
- A partner's email delivery platform receiving contact addresses.

**Knowing only the original database name does not mean knowing every location of the data.** An inventory adds value when it answers: *Where is a given category of sensitive data located, why is it there, who has access, where did it come from, can it be copied onward, and when is it deleted?*

### Learning objectives

After this lesson, learners can:

1. Distinguish **logical**, **infrastructure/physical**, **processing**, **transit**, and **copy** locations of the same dataset.
2. Build an inventory record with location details granular enough to support classification, minimization, access control, and retention.
3. Uncover commonly overlooked locations: caches, logs, queues, exports, staging, backups, test data, and third-party services.
4. Map data paths including **source, destination, owner, region, purpose**, and sensitivity level.
5. Verify inventory records using technical evidence, owner confirmation, and review schedules.
6. Use location information to restrict copying, sharing, cross-region transfers, and deletion across the entire lifecycle.

## 2. Five dimensions to record for every data location

Data locations have multiple dimensions. A single entry reading "stored in the cloud" is too vague to determine authorized parties, infrastructure scope, or deletion targets.

| Dimension | Question to answer | Example |
|---|---|---|
| **Logical** | Which application, database, schema, table, bucket, folder, index, or topic holds the data? | `commerce-db.public.customers` |
| **Infrastructure/physical** | Which account/cloud project, infrastructure region, datacenter, or device hosts the data? | Production account, `region-a`, database cluster `pg-prod-01` |
| **Role in flow** | Here, is it the primary source, read replica, temporary processing, cache, backup, export, or receiving system? | `primary`, `replica`, `staging`, `backup`, `export` |
| **Permissions and accountability** | Who are the owning team, provider, operations unit, and authorized accessors? | Order team, data platform, email provider |
| **Time/lifecycle** | On what event is the data created, synced, expired, retained, and deleted? | Cache TTL, backup lifecycle, record retention policy |

Addresses and region names in this lesson's examples are **illustrative identifiers**, not references to real configurations.

### 2.1. Logical location vs. infrastructure location

Logical location helps operators find the exact component, such as `orders.delivery_address` in the `orders` table. Infrastructure location tells where that component runs and which account/system manages it. Link both using a **stable asset ID**, because instance names or hostnames can change during upgrades or migrations.

For example:

~~~text
Asset ID: ds-orders-primary
Logical path: commerce/orders_db/public/orders
Environment: production
Provider/account: example-cloud / commerce-prod
Infrastructure zone: region-a / managed-postgres-cluster
Runtime role: primary operational database
Owner: order-platform-team
~~~

If infrastructure provisions a new instance and cuts the service over, the inventory must update the live location; **never create the false impression data was deleted at the old location** if volumes, snapshots, or copies remain.

### 2.2. Storage location and processing location can differ

An object in a bucket may be stored in `region-a` yet processed by a job running in `region-b`. The job loads data into RAM, writes temporary files, or outputs statistics to another repository. Therefore, the inventory should separate:

- **Storage location:** where data is stored persistently or temporarily.
- **Processing location:** where tasks read, transform, or decrypt data.
- **Transfer path:** route between source and destination, protocol, and protections.
- **Access location:** region/system from which users or services access data; not identical to storage location.

If a task requires evaluating data transfer boundaries, recording only the initial storage location is insufficient.

### 2.3. Data residency, sovereignty, and access are distinct

**Data residency** generally refers to the physical/territorial region where data is stored or processed. **Data sovereignty** concerns jurisdictional frameworks and obligations applying to the data, provider, or processing activities. **Access location** is where actors consume data, which may differ from storage and processing locations.

Physical location alone does not determine all legal obligations. Assess data categories, subjects, systems, transfer/receipt workflows, contracts, and applicable regulations. This lesson does not mandate a specific country residency rule for every organization.

## 3. Inventories must find all copies

To build the inventory, treat the **dataset** as the content object and **location records** as each place that dataset exists. One dataset may have many location records.

| Location type | Examples | Why easily missed? | Must explicitly record |
|---|---|---|---|
| **Primary store** | Transactional DB, origin object store | Often cataloged, yet missing owner/purpose | Asset name, schema, region, permissions |
| **Replica / failover** | Read replica, standby cluster | Automated replication creates full copies | Region, lag, deletion propagation, access rights |
| **Backup / snapshot** | Scheduled backups, volume snapshots | Outside application schemas | Backup vault, lifecycle, keys, restore process |
| **Cache / session store** | Redis, CDN cache, app memory | TTLs and distributed copies change constantly | Cached contents, TTL, region, flush/invalidation |
| **Queue / event stream** | Message broker, dead-letter queue | Messages retain payloads longer than expected | Topic, consumers, retention, copies |
| **ETL / staging** | Temp tables, intermediate files, data lake staging | Pipelines create copies outside origin DB | Source, job, processing region, cleanup |
| **Warehouse / BI** | Analytics tables, materialized views | Joining data raises new sensitivity levels | Lineage, needed fields, export policies |
| **Search / index** | Search indexes, vector/index metadata | Holds copies or representations traceable back | Indexed fields, permissions, delete sync with source |
| **Logs / traces / monitoring** | Request logs, error tracking, telemetry | Sensitive data leaks through errors/debug | Logged fields, redaction, retention |
| **Exports / file shares** | CSV, Parquet, partner transfer files | Leaves source control boundaries | Recipient, target path, deletion deadline |
| **Test / development** | Test databases, cloned snapshots | Production data copied for testing convenience | Real/dummy status, sensitivity-reduction measures |
| **Third-party / SaaS** | Email providers, customer support platforms | Data leaves internal governance perimeter | Recipient, purpose, data categories, regions/subprocessors |
| **Endpoints / local files** | User laptops, engineer workstations, browser storage | Offline downloads outside standard stores | Actor, managed device status, lifespan |

**Not every system requires logging individual memory addresses or cache keys.** Pick an inventory granularity adequate to manage risk, substantiate policy, and pinpoint deletion targets. For `Restricted` data, granularity down to tables/columns, topic/event fields, and external recipients may be needed; for public data, dataset- and system-level inventorying may suffice.

## 4. Data model for a location inventory

Separate three entity types:

1. **Dataset:** business-meaningful data content, e.g., `customer-contact` or `order-fulfillment`.
2. **Location:** a specific container/storage or processing state, e.g., `orders-db`, `warehouse.staging`, `email-provider`.
3. **Flow/lineage:** relationships describing data transmitted, replicated, or transformed from one location to another.

For each location record, capture at least the following fields:

| Group | Key fields | Purpose |
|---|---|---|
| Identification | `asset_id`, `dataset_id`, `location_id`, `resource_path` | Identify exact object and prevent duplication |
| Description | `data_types`, `schema`, `fields`, `classification` | Understand content and sensitivity |
| Accountability | `owner`, `custodian`, `processor`, `contact` | Identify who verifies and remediates |
| Infrastructure | `environment`, `platform`, `account/project`, `region` | Define governance scope and region |
| Location role | `storage_role`, `processing_role`, `copy_of` | Distinguish primary, replica, staging, export |
| Purpose | `purpose`, `legal_or_policy_basis_ref`, `recipients` | Assess whether presence and sharing are necessary |
| Permissions | `access_roles`, `network_boundary`, `encryption` | Link to protective controls |
| Lifecycle | `created_by`, `retention_policy_ref`, `deletion_trigger`, `ttl` | Determine where and when to delete |
| Evidence | `evidence_source`, `observed_at`, `verified_by`, `confidence` | Separate declared assumptions from verified locations |
| Changes | `last_modified`, `last_reviewed`, `status` | Catch stale inventory records |

**Never store secret keys, access tokens, passwords, or real personal data inside the inventory itself.** The inventory mainly stores *metadata* and pointers to controls; the inventory itself must also be access-controlled because location maps reveal system architecture and high-value data stores.

### 4.1. Example of a location record

The YAML below is an **illustrative sample in this lesson**, not a mandatory schema for any tool:

~~~yaml
location_id: loc-customer-contact-primary
dataset_id: customer-contact
resource:
  logical_path: commerce-db/public/customers
  fields: [customer_id, email, phone]
  platform: managed_postgresql
  environment: production
  account: commerce-prod
  region: region-a              # Illustrative region code
  storage_role: primary
  processing_role: operational
governance:
  owner: customer-platform-team
  custodian: database-platform-team
  classification: restricted
  purposes: [account_management, transaction_notice]
  recipients: [identity_service, notification_service]
  policy_ref: policies/customer-data
protection:
  at_rest_encryption: required
  in_transit_encryption: required
  access_policy_ref: policies/customer-access
lifecycle:
  retention_ref: policies/customer-retention
  deletion_triggers: [purpose_end, qualified_deletion_request]
discovery:
  method: cloud_inventory_and_schema_review
  observed_at: 2026-11-30
  verified_by: customer-platform-team
  confidence: confirmed
status: active
~~~

The `deletion_triggers` field does not define the deletion obligation by itself. The corresponding policy must also state durations, legal/policy bases, approved exceptions, and copy/backup handling. Likewise, `region` attaches to the resource component based on technical evidence; do not assume downstream processing paths reside in the same region.

### 4.2. Example catalog of one dataset across multiple locations

| Location ID | Role | Region | Data | Owner | Purpose/retention |
|---|---|---|---|---|---|
| `loc-01` | Primary DB | region-a | Email, phone, customer ID | Customer Platform | Account management per policy |
| `loc-02` | Read replica | region-b | Near-full copy of primary | DB Platform | Standby; sync deletions |
| `loc-03` | Backup object store | region-b | Encrypted backup | Backup Platform | Recovery; backup lifecycle |
| `loc-04` | Notification queue | region-a | Email and event metadata | Messaging Platform | Send notices; queue retention |
| `loc-05` | Email provider | Location to be verified with vendor | Recipient email and message payload | Vendor Owner | Send notices; receipt and deletion terms |
| `loc-06` | Analytics warehouse | region-a | Controlled customer ID and metrics | Data Platform | Approved analytics |
| `loc-07` | Logs/traces | region-a | Non-sensitive metadata only by design | SRE | Operations; log retention |

This catalog shows how a single data type travels across multiple copies. `loc-05` cannot be considered verified merely because the app calls the vendor's API; collect contracts, service settings, and actual processing paths where feasible.

## 5. Mapping data locations and transmission flows

A plain location list shows where data was found. **Data flows** clarify how data moves, where it is transformed, and which copies are generated.

~~~mermaid
flowchart LR
  U["User<br/>submits info"] --> API["App/API<br/>checks purpose"]
  API --> DB[("Primary database<br/>region-a")]
  DB --> REPL[("Read replica<br/>region-b")]
  DB --> BK[("Encrypted backup<br/>region-b")]
  API --> Q["Notification queue<br/>region-a"]
  Q --> MAIL["Email provider<br/>location needs verification"]
  DB --> ETL["ETL / staging<br/>region-a"]
  ETL --> WH[("Warehouse<br/>region-a")]
  API --> LOG["Logs / traces<br/>minimized"]
  ETL --> EXPORT["Report export<br/>authorized"]
~~~

Every edge in the diagram should carry metadata: **data categories**, task/purpose, source and destination, frequency, protocol, transit encryption, operator, and destination retention rules. Edges may carry a **subset** of the source dataset; do not automatically assign the warehouse the same field set as the primary database if pipelines filter columns.

Example metadata for one flow:

~~~yaml
flow_id: flow-transaction-notice
from_location: loc-customer-contact-primary
to_location: loc-04
trigger: order_confirmed
purpose: transaction_notice
fields: [email, order_id, notice_template_id]
transport: authenticated_tls
transformation: select_required_fields
downstream: [loc-05]
retention_ref: policies/notification-queue
review_owner: notification-platform-team
~~~

Note that `order_id`, though not an email, is an identifier linkable to transaction data. What counts as sensitive must be assessed in context and lookup permissions, not by column names alone.

## 6. Process for discovering and verifying data locations

### Step 1: Lock scope and granularity

Select target systems/business domains, environments, and data types: e.g., **everywhere customer emails appear** or **everywhere order data is stored**. Define sensitivity, purpose, and needed granularity: dataset, table, column, JSON path, topic, or copy.

Do not start with an unrestricted scan of all production payloads; that easily creates new copies of sensitive data inside the discovery tool itself.

### Step 2: Gather infrastructure and application metadata

Suggested sources include:

- Catalogs of database instances, schemas, tables, views, and columns.
- Catalogs of buckets, prefixes, object lifecycles, search indexes, and file stores.
- Queue/topic configurations, retention, dead-letter queues, consumers.
- Service lists, ETL jobs, BI dashboards, destinations, and data contracts.
- Replica/failover configs, backups/snapshots, cross-region copies, DR mechanisms.
- Caches, CDNs, log pipelines, error tracking, traces, developer machines, and exports.
- Vendor/partner contracts, service descriptions, and account configurations.

For PostgreSQL, a metadata query reads **schema, table, and column names** without fetching row contents:

~~~sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name, ordinal_position;
~~~

This query does **not** detect data in caches, backups, external storage, receiving systems, or free-text fields. Metadata query privileges may also restrict which tables an account can see. Combine query results with configuration checks and owner confirmation.

### Step 3: Trace copy creation and egress points

Follow every output of source data: replication, message producers, consumers, batch jobs, BI extracts, partner APIs, webhooks, downloaded reports. For each branch, ask:

- Is a **new copy written** or only processed in memory? How long do temporary copies last?
- Does the target system have separate access controls and deletion lifecycles?
- Does it cross regions, cloud accounts, providers, or environment tiers?
- Does the copy preserve sensitive columns or has it been minimized, encrypted, masked, or aggregated?
- Is it exported onward to subprocessors, user machines, or other analytics tools?

Do not inspect only active connections. A CSV export downloaded last month may still sit in a shared folder or environment even after the export pipeline was turned off.

### Step 4: Mark discovery confidence

Distinguish:

| Status | Meaning | Example evidence |
|---|---|---|
| `declared` | Location self-reported by project team | Architecture diagrams, deployment docs |
| `observed` | Automatically recorded evidence | Resource APIs, IaC configs, job manifests, metadata |
| `confirmed` | Owner verified alignment with reality | Inventory sign-off, live state and flow reconciliation |
| `needs_review` | Missing owner, region, or data type | Backup with unclear location, unlisted webhook |
| `retired_pending_deletion` | Decommissioned, yet copies remain | Legacy snapshots or buckets awaiting handling |

Every finding should carry `observed_at` and `evidence_ref` to prevent treating stale scan results as current state. **Never automatically mark "confirmed" based solely on a single tool's output.**

### Step 5: Reconcile and request remediation

Reconcile the data map with technical owners, business owners, security teams, and vendor managers. Outputs should resolve "unknown" locations, unnecessary storage, unapproved sharing paths, or locations lacking retention control.

### Step 6: Turn discovery into a continuous workflow

Insert checkpoints when:

- Creating new databases, buckets, queues/topics, indexes, backup jobs, or replicas.
- Modifying schemas, adding sensitive columns, or enabling telemetry/debug logging.
- Deploying ETL pipelines, partner integrations, or opening export APIs.
- Changing regions, accounts, owners, or infrastructure environments.
- Deleting/migrating resources or modifying retention policies.

Periodic inventorying remains helpful, yet insufficient if systems continuously spin up copies. Link registries with IaC, CMDBs, data catalogs, pipeline metadata, and change approval workflows.

## 7. Connecting data location to classification and minimization policies

Data location turns "protect `Restricted` data" into verifiable questions at every location:

| Scenario | Control question | Appropriate action |
|---|---|---|
| Email exists in customer table | Who can read plaintext? Which columns are needed? | Task-scoped permissions, masking, appropriate encryption |
| Table is replicated to warehouse | Are emails needed to calculate revenue? | Drop redundant columns pre-ETL; control joins |
| Queue retains delivery payloads | Are TTL and dead-letter queues appropriate? | Reduce fields, tune retention, monitor consumers |
| Logs contain request bodies | Why would logs need emails or addresses? | Drop sensitive fields; redact at source |
| Data is exported to a vendor | Are recipient, purpose, and storage target verified? | Approve target and minimize shared data; track deletion |
| Snapshot transfers to another region | Is the new region permitted by policy? | Review pre-transfer; adjust retention/keys |
| Database cloned into test | Is real data needed for testing? | Prefer mock/synthetic data; limit copies |

**Propagate protection labels to copies by default**, then evaluate downgrading only after verifying transformed content, linkability, and output context. Encrypted data can still be high sensitivity; encryption does not alter processing purpose or justify keeping an unnecessary storage location.

### 7.1. Data location and access control

The inventory must link locations to **read/write/delete permissions**, bulk export rights, and snapshot restore rights. Two systems holding the same data can carry very different risks: one permits access only to the order service, while another lets reporting accounts scan entire tables.

When enforcing controls, verify permissions across databases, apps/APIs, data warehouses, file stores, and vendor accounts. A UI restriction does not stop backend accounts or batch jobs from accessing data.

### 7.2. Locations and data transfer paths

Having a source in an approved region does not prove every processing job, log, backup, or receiving system stays inside that boundary. To assess processing/sharing boundaries, examine all **nodes and edges** in the data flow.

Having "TLS enabled" protects data in transit as configured, but does not tell whether data is permitted to transfer to that recipient or infrastructure region. Processing location and outbound transfer requirements must be evaluated against internal policy and applicable obligations.

## 8. Data location in retention and deletion

Retention periods should not be guessed from server names. The same data type may be stored in different places for different purposes and durations: order fulfillment, operational monitoring, dispute resolution, or disaster recovery.

Deletion workflows must rely on the **location map**:

1. Identify datasets/records and deletion trigger events per valid policy.
2. Look up source, copy, and recipient locations from lineage.
3. Determine actions per location: delete records, delete objects, invalidate caches, update indexes, set TTLs, request recipient deletion.
4. Handle backups per system lifecycle and restore controls; do not claim immediate per-record deletion if backups do not support it.
5. Track locations not yet actionable, expected policy deadlines, and approved exceptions.
6. Verify: deletion job logs **exclude sensitive data**, copy state, query/read-back behavior, and post-restore re-deletion workflow.
7. Mark outcomes in the inventory and archive audit-ready evidence.

Example deletion matrix:

| Location | Illustrative handling | Verification condition |
|---|---|---|
| Operational database | Delete/update records or strip fields per policy | Queries/apps no longer return deleted data |
| Read replica | Sync delete operations and check lag | Replica caught up with source state |
| Search index | Delete documents or indexed fields | No longer searchable by ID/related queries |
| Cache | Invalidate keys or wait out controlled TTL | Data absent across required nodes |
| Warehouse | Propagate deletion/correction via lineage | Derived tables no longer hold out-of-scope records |
| Logs | Redact, purge per policy, or expire via log lifecycle | Verify log pipeline and retention limits |
| Backups | Follow backup lifecycle and post-restore handling | Deleted data not reintroduced to production on restore |
| Vendors | Issue processing request per agreement/workflow | Obtain appropriate confirmation or completion evidence |
| Local exports | Revoke/delete within actual control scope | Recipient/device status updated |

**Never infer "data deleted" solely from deleting in the primary database.** Also do not blindly destroy shared encryption keys as a way to delete a single customer; key scope and plaintext copies must be assessed first.

## 9. Practical scenario: uncovering locations missing from initial diagrams

An ordering app team describes its architecture briefly as:

~~~text
Web app -> Orders API -> PostgreSQL (production)
~~~

During an inventory cycle, the team additionally uncovers:

- The DB has a read replica in a standby region and daily snapshots.
- `Orders API` puts `customer_email` and `delivery_address` into order-creation messages.
- The dead-letter queue keeps failed messages longer than the main queue.
- A nightly job pushes the entire `orders` table to the warehouse for revenue calculations.
- Support agents previously exported CSVs containing names, emails, and order statuses to a file-sharing system.
- QA has a copy of real customer data snapshotted several months ago.
- The APM tool logs request bodies when certain endpoints error.
- A delivery partner receives recipient addresses and phone numbers.

### Requirements

1. List at least **eight location records** and classify each as primary, replica, queue, log, warehouse, export, test, or third-party.
2. Flag which locations may contain personal data and which lack clarity on **region, owner, purpose, or retention**.
3. Trace the flow from API to warehouse, queue, APM, and partner; indicate what generates each copy.
4. Propose three changes to eliminate unnecessary storage locations.
5. Outline a plan to fulfill a valid deletion request without claiming all backups are deleted immediately.

### Reference solution guidance

The table below lists example records to create; unverified fields are marked `needs_review`:

| Location | Role | Key issue | Action |
|---|---|---|---|
| Production PostgreSQL | Primary | Sensitive fields and DB permissions | Classify by column, restrict access |
| Read replica | Replica | Region/lifecycle and deletion sync | Reconcile replication settings |
| Snapshot store | Backup | Retention, keys, and recovery | Record backup policy and test restores |
| Order processing queue | Queue | Payload holds personal info | Reduce fields/TTL, verify consumers |
| Dead-letter queue | Secondary queue | Payloads live longer than expected | Dedicated retention/retry/deletion policy |
| Data warehouse | Derived copy | Full table exported when only revenue is needed | Minimize ETL columns, control aggregates |
| File-sharing system | Export | CSV holds contact data, unclear target/recipients | Review permissions, lifecycle, remove excess files |
| QA database | Test copy | Real data outside production | Replace with mock/synthetic data |
| APM | Log/monitoring | Sensitive request bodies | Disable payload capture or redact at source |
| Delivery provider | Third party | Recipient processing location unverified | Verify terms, received scope, and deletion |

Three high-impact improvements: **prevent sensitive data from entering APM**, **replace QA's production copy with synthetic data**, and **strip ETL columns so the warehouse does not receive emails/addresses if revenue reporting does not need them**. Follow up by governing CSV exports and narrowing queue payloads to match purpose.

For deletion requests, look up all location records tied to the customer/order, identify ongoing retention obligations, handle primary, replica, cache, search, warehouse, QA, file shares, and partners, track snapshots/backups under approved procedures, and reconcile evidence. Unverified items must remain marked needing verification rather than falsely marked complete.

**Pass criteria:** the map includes both *location + flow*, explicitly showing **source, owner, label, purpose, region, recipients, and end of retention**; data-reduction proposals rely on actual needs of each system.

## 10. Common mistakes

| Mistake | Why dangerous | How to improve |
|---|---|---|
| "Data lives only in the production database" | Misses backups, replicas, caches, logs, and partners | Trace flows and discover every copy |
| "The system runs in region-a so all data stays in region-a" | Pipelines, backups, or recipients may run elsewhere | Record storage, processing, and transfer separately |
| Labeling by bucket name without checking contents | One bucket can mix datasets and sensitivity tiers | Classify by dataset/field; link locations |
| Treating automated scan results as verified | Misses accounts, vendors, or legacy flows | Record evidence source, owner, confidence, timestamp |
| Recording only IPs/server names | Fails to capture purpose, owner, lifecycle | Use asset ID + governance metadata |
| Omitting error queues and temporary data | May retain payloads longer than primary flows | Inspect dead-letter queues, staging, caches |
| Using real data in test without inventorying | Expands access surface | Use synthetic data and dedicated test policies |
| Assuming encrypted data needs no location governance | Plaintext still exists at decryption points; keys and backups exist | Keep labels/lineage; control permissions and locations |
| Assuming deleting primary handles every copy | Replicas or restores bring data back | Use location-based deletion matrix and verify |
| Not updating inventory on deployment | Maps rapidly grow stale | Tie updates to resource/pipeline creation and reviews |

## 11. Checklist for operating a data location inventory

- [ ] Every key dataset has a `dataset_id`, owner, purpose, and classification level.
- [ ] Location records exist for primary, replica, backup, cache, queue, warehouse, log, export, test, and third-party locations where present.
- [ ] Each location includes both logical **and** infrastructure/processing region identifiers where determinable.
- [ ] Unclear locations are marked `needs_review` with an owner assigned to verify.
- [ ] A source → destination flow map documents transferred fields and purpose.
- [ ] The inventory is verified against technical metadata, configs, and owner attestation.
- [ ] Every location holding sensitive data has appropriate access controls, encryption/masking, and retention.
- [ ] Unneeded data in warehouses, queues, APM, QA, or exports is eliminated or minimized.
- [ ] Deletion requests propagate to copies/recipients per capability and policy; backups have dedicated procedures.
- [ ] When regions, providers, schemas, pipelines, or policies change, the inventory is reviewed and updated.
- [ ] Each inventory record carries evidence, verification timestamp, and an accountable owner.
- [ ] The inventory itself is protected; no sensitive plaintext, credentials, or secrets appear in metadata.

**Key takeaway:** *Data location* is not merely a database address. It is the map of **every place data is stored, processed, copied, and transferred**, tied to accountable owners, data categories, purposes, controls, and retention deadlines. Only by knowing all locations can an organization execute classification, minimization, masking, retention, and data deletion consistently across the entire lifecycle.

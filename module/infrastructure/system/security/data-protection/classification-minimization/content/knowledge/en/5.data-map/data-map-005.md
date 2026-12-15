# Data Storage Locations

## 1. Purpose of the Storage Location Map

A system may declare only one primary database while keeping the same information in multiple places: caches, exported files, application logs, dead-letter queues, analytics warehouses, recovery copies, and test environments. If only the primary database is protected, sensitive data can still be exposed through uninventoried copies or storage points.

A **storage location (storage point)** in a **data map** is a logical or physical location where data **is written and may remain for a period of time**, accompanied by information about the managing system, access permissions, copies, purpose, and lifecycle rules. A location can be a database table, object storage bucket, topic retaining messages, search index, temporary directory, centralized log store, user device, or partner data store.

This is the **"Data Storage Locations"** lesson in the **Data map** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's goal is to build data classification and minimization policies from inventorying, sensitivity labeling, and defining purposes and sharing scope, to masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle. The storage location map is the tool for enforcing those decisions on real systems.

After studying, you can:

1. Distinguish **data asset**, **storage location**, **transmission flow**, **copy**, and **system of record**.
2. Identify overlooked storage points beyond databases, including logs, queues, caches, backups, BI warehouses, and endpoints.
3. Record metadata needed to locate where a sensitive data type resides, identify accountable parties, and verify usage purpose.
4. Draw a data map diagram showing sources, receiving points, copies, and time-bounded storage branches.
5. Link each point to classification labels, access permissions, sharing scope, retention, and deletion or de-identification processes.
6. Reconcile the map against actual configurations, resources, and operations to find **unmanaged storage locations**.

## 2. Identifying the Right Objects to Map

Related terms that are not synonymous:

| Concept | Question | Example |
| --- | --- | --- |
| **Data asset** | What data has business value/semantics? | Recipient contact details, order history |
| **System of record** | Where is it authoritative to create and update values? | Order Service manages an order's shipping address |
| **Storage location** | Where does data actually reside? | Orders table, Redis cache, log store, object bucket |
| **Data flow** | Where does data move from and to, and for what purpose? | Delivery API sends address to shipping partner |
| **Copy (replica/copy)** | Are there versions of data other than the authoritative source? | Read replica, CDC sink, CSV, backup, staging snapshot |
| **Data recipient** | Who or which system can access the data? | Services, business teams, SaaS, vendors |

**A storage location does not have to be a physical disk device.** For cloud databases, you can start with an instance, schema, or table to describe governance obligations; during risk assessment, go deeper into replicas, snapshots, geographic regions, or resources with distinct permission policies. Choose granularity according to the questions to answer, yet **every copy with different access policies, retention, or custodians must be identified**.

### 2.1. Are Pass-Through Points Storage Locations?

An API gateway might only forward requests, yet it can also write access logs, cache responses, or store records for error handling. Therefore:

- **Pure transmission flows** are represented by edges/arrows in the data map.
- **Temporary storage in memory, queues, buffers, caches, or logs** must be recorded when data can persist long enough to affect security, privacy, or deletion.
- **Observability software, proxies, and agents** are points to check for whether they create storage; do not assume they hold no data.
- **Data on user devices** such as browser storage, offline caches, downloaded files, and desktop sync data must be assessed according to application scope and practical control capability.

You do not need a separate inventory entry for every byte in RAM, but you must identify **temporary or persistent storage areas that can create exposure or retain data after a task ends**.

## 3. Storage Location Categories to Identify

| Category | Common Places | Core Questions |
| --- | --- | --- |
| **Transactional databases** | Tables, collections, materialized views, read replicas | Which fields are sensitive? Are there replicas or change history? |
| **Object/file stores** | Object buckets, blobs, NAS, file servers | Who can download? Are there CSVs, images, documents, exports? |
| **Caches** | Redis, application caches, CDN caches | Do payloads hold personal data? What are TTL and invalidation mechanisms? |
| **Queues, streams, and dead-letter** | Message brokers, event streams, DLQs | Do payloads have sensitive fields? How long are messages retained? Do retries multiply copies? |
| **Logs, traces, monitoring** | Application logs, reverse proxies, APM, error tracking | Are requests/responses, tokens, cookies, contact info, or stack traces with raw data logged? |
| **Search and indices** | Search indices, full-text indices, vector indices | Are full document texts, sensitive metadata, or person-linked embeddings copied? |
| **Analytics/BI warehouses** | Data lakes, warehouses, ETL tables, dashboard extracts | Are unnecessary detailed records retained? Can individuals be inferred from aggregated data? |
| **Backups and recovery** | Snapshots, full/differential backups, archives, DR replicas | How many copies exist, where, who can restore, and when do they expire? |
| **Dev/test environments** | Staging DBs, production snapshots, fixtures, test output files | Are real data or production secrets used? |
| **User endpoints** | Local files, browser storage, mobile offline DBs, CSV downloads | Is data stored off-server? Who manages the device and when is it cleaned up? |
| **Integrations and partners** | SaaS CRM, payment/shipping providers, partner SFTPs | Which fields does the recipient store, where, for how long, and can they share onward? |
| **Temporary storage** | Temporary directories, batch outputs, unprocessed uploaded files | Is there a cleanup schedule on success, failure, timeout, or cancellation? |
| **Secrets and configs** | Secret managers, vaults, configs holding keys, CI artifacts | Are credentials copied into configs, logs, artifacts, or personal machines? |

This list is a **discovery method**, not a requirement that every organization uses every storage type. The goal is to identify points **that actually exist** in the managed system.

### 3.1. Hidden Copies Within the Same Service

One service can spawn multiple storage locations even if a designer sees only one table:

- Databases have **write-ahead logs, change data capture, read replicas, and snapshots**.
- BI tools have **local extracts, query history, saved result sets, and downloaded files**.
- **Dead-letter queues** may retain payloads longer than the main queue.
- Logging systems have **buffers, indices, archives, and forwarding systems**.
- Pipelines create **intermediate files**, new partitions, staging tables, and processed data.

Not every technical copy needs a separate business owner; however, it must be represented well enough to enforce permissions, retention policies, and deletion or recovery procedures. Do not write the phrase "encrypted" as a substitute for answering "where does the data exist?".

## 4. Drawing a Storage-Centric Data Map

Start from a data asset **carrying a sensitive label**, then trace where it is written, read, sent, copied, transformed, and deleted.

~~~mermaid
flowchart TD
    A[Customer places order] -->|Delivery info| API[Order API]
    API --> DB[(Orders DB: primary copy)]
    DB --> REP[(Read replica)]
    DB --> BK[(Backup with expiration schedule)]
    DB -->|Assigned order| SHIP[Delivery API]
    SHIP --> PARTNER[(Shipping partner: received copy)]
    DB -->|Controlled aggregation| DWH[(BI Warehouse)]
    API --> LOG[(Filtered event log)]
    DB --> CACHE[(Cache with TTL)]
    TEST[(Synthetic data)] --> STAGING[(Staging)]
    DB -->|Purpose and retention obligation ended| ERASE[Delete/de-identify]
~~~

In the diagram, arrows represent **data generation or transmission** relationships; cylindrical nodes are storage locations. The **Filtered event log** edge represents a design condition: no raw contact payloads flow into logs. Testing must verify this condition is actually enforced.

When building the map, distinguish at least three layers:

1. **Business layer:** what the data asset is, which purpose needs it, data owner, and authorized recipients.
2. **Processing layer:** services, APIs, batches, workflows, ETL, and data transfer arrows.
3. **Storage layer:** where data is actually written, in what form, sensitivity level, permissions, storage location, copies, retention/deletion schedule.

You do not need one massive diagram for the entire system. For large systems, create maps by **data domain** and link shared points; each point has a stable code to trace back to the data inventory.

### 4.1. Appropriate Granularity

| Problem | Appropriate Level of Description | Why |
| --- | --- | --- |
| Enterprise-wide preliminary review | Systems, stores, vendors, storage regions | Determine coverage and accountability |
| Auditing personal data in an app | Tables/collections, fields, APIs, and copies | Know which fields go where |
| Remediating token exposure in logs | Services, log types, collection flows, indices, and archives | Can remove/revoke tokens and handle old records |
| Executing deletion requests | Identifiers, tables, caches, indices, copies, recipients, and backup schedules | Avoid missing places where data persists |
| Assessing offshore storage | Regions, resources, replicas, SaaS, and cross-border flows | Determine actual processing locations to assess applicable obligations |

Do not lower review scope by drawing one "Cloud" node and treating it as all storage locations. Conversely, you do not need to list every physical drive of a provider if organizational policy relies on governed resources and storage regions.

## 5. Minimum Metadata for Each Point

A storage point record should allow answering immediately: **who is accountable, what data, why is it there, who can read it, and when can it be deleted?**

| Group | Attributes to Record | Meaning |
| --- | --- | --- |
| **Identification** | storage_id, point type, related data assets | Links the point to assets and copies |
| **System** | service name, environment, technology, specific resource | Locates where to implement changes |
| **Location** | deployment region, logical location, provider, legal scope if needed | Identifies infrastructure boundaries and operator |
| **Accountability** | data owner, data steward, technical owner/custodian | Knows who approves and who executes |
| **Content** | record types, sensitive fields, source, transformations | Distinguishes original vs. derived data |
| **Classification** | label, rationale, review timestamp | Maps to corresponding protection requirements |
| **Purpose** | purpose, processing scope, recipients | Checks whether data belongs here |
| **Permissions & protection** | roles, export rights, masking, encryption, key management, audit | Evaluates access paths and controls |
| **Lifecycle** | retention, TTL, delete trigger, delete method, backup status | Plans expiration for each copy |
| **Reconciliation** | evidence source, last_verified_at, open issues | Distinguishes intended map from actual state |

If a storage point contains multiple data tiers, record **multiple data assets/fields** with corresponding labels. For mixed data, apply the highest protection level to the entire copy if the system cannot reliably isolate by field or subject.

### 5.1. Example Record

This is **illustrative YAML** for a storage point, not a mandatory schema of any software:

~~~yaml
storage_id: orders.delivery-cache
kind: cache
system: order-service
environment: production
provider_or_platform: managed-redis
region: approved-region
technical_owner: order-platform-team
data_owner: order-operations
data_steward: order-domain-steward
source_storage_id: orders.primary-db
assets:
  - asset_id: order.delivery_contact
    classification: CONFIDENTIAL
    fields:
      - order_id
      - recipient_name
      - delivery_address
purpose: "Accelerate delivery processing of active orders"
record_scope: "active_orders_only"
access:
  readers:
    - order-service
  allow_bulk_export: false
  audit_policy: "Controlled administrative access"
controls:
  encryption_in_transit: true
  encryption_at_rest: true
  masking_for_support_views: true
retention:
  cache_ttl: "Per business-needed duration"
  invalidate_on_order_deletion: true
  backup_policy_ref: "approved-cache-backup-policy"
deletion:
  method: "Expire keys and invalidate affected records"
  exception_process: "Per approved data deletion policy"
review:
  last_verified_at: "2026-11-30"
  evidence:
    - "cache-schema-review"
    - "role-access-review"
    - "ttl-configuration-review"
~~~

Values like **approved-region** or **approved-cache-backup-policy** are placeholders replaced by confirmed references in the real system. The line **encryption_at_rest: true** is an **illustrative requirement**, only marked implemented after verifying configuration. Values describe metadata and should not contain real personal data or credentials.

### 5.2. Avoid Omitting Sources and Replication Relationships

Include two separate fields:

- **source_storage_id:** the source point or system supplying the copy.
- **downstream_storage_ids:** points created from or receiving data from the current point.

These relationships do not necessarily form a simple tree: a point can receive data from multiple sources, a report can join info from CRM and orders, and data can travel via both batch and API. When there are multiple sources, use a lineage list with transformation types or separate links per flow.

## 6. Practical Example: One Field Passing Through Multiple Points

Consider the **shipping address** field in a sales system. The initial purpose is identifying where to deliver goods, yet data can appear in more places than expected:

| Point | Data Permitted to Keep | Risk if Poorly Designed | Remediation Approach |
| --- | --- | --- | --- |
| **Production orders table** | Address needed for delivery and valid post-sale handling | Overly broad access, indefinite storage | Access control, purpose/obligation-based retention, delete or de-identify when appropriate |
| **Read replica** | Copy needed for read load | Replica forgotten after architecture changes | Inherit labels, restrict permissions, and record in storage diagram |
| **Active order cache** | Fields used in current task | Cache retained too long or broadly accessed | TTL, permission limits, invalidate on change/delete |
| **Delivery API** | Exact assigned order and fields driver needs | API returns full buyer profile | Server-side field projection and record scoping |
| **BI Warehouse** | Region/area and total orders if enough for reports | Copying detailed addresses for statistics | Aggregate at source, check small groups and re-identification |
| **Error logs** | Request ID, error code, operation type needed for diagnostics | Logging raw address payload | Block payload at source, filter, and test |
| **Downloaded CSV files** | Only records serving an approved task | Long-lived share links, stored on personal machines | Export limits, expiration schedule, trace downloads |
| **Backup** | Copy needed for recovery per approved targets | Old copies outlive source and are easily exploited | Restore permissions, equivalent protection, and expiration period |
| **Staging/test** | Synthetic data testing delivery | Production snapshot exposed in less-controlled environment | Prefer synthetic data, verify no real copies |
| **Shipping partner** | Fields of assigned orders within contract scope | Storing, reusing, or onward sharing outside purpose | Manage recipients, scope, duration, and sharing termination process |

Notable point: although all hold **shipping address**, retention periods and storage needs for cache, transactional table, partner, and backup can differ. The data map must help determine each rule rather than mechanically placing "retention = 1 year" on every copy.

### 6.1. Classification Must Follow the Data Contained

- If a table holds personal identifiers, placing it on an internal network does not make it public data.
- If a log accidentally records an **active token**, that log record must be handled under secret-appropriate protection; stop logging, assess exposure scope, and revoke/rotate keys when needed.
- If BI contains only aggregated statistics, a lower label may be assessed **after proving** individuals cannot be inferred from results and combined data.
- If a snapshot copies the entire database, assume it retains sensitivity equivalent to the source, unless there is evidence that sensitive fields were reliably removed or transformed.

Encryption, UI masking, and access control can **reduce processing risks** but do not replace knowing where data actually resides.

## 7. Process to Find Real Storage Locations

A self-reported list from each team can miss system-generated copies. Therefore, combine **business declarations, technical discovery, and evidence reconciliation**.

### Step 1 – Select Priority Assets or Flows

Prioritize data with high exposure consequences: credentials, personal identification data, financial data, contact records, sensitive business info, or assets with special retention/deletion obligations. Record asset IDs and owners before searching storage locations.

### Step 2 – Identify Origin Systems and All Outbound Flows

Interview data owners and implementers to understand where data is created/updated, APIs, events, batches, webhooks, reports, and exports. From each receiving point, keep asking whether it stores directly, transforms, caches, or forwards elsewhere.

### Step 3 – Reconcile with Technical Traces

Inspect **cloud resource lists, database schemas/catalogs, deployment configs, pipelines, message brokers, storage policies, log routing, backup jobs, and recipient metadata**. Check resources outside official pipelines too, such as manual buckets or approved individual exports.

Do not assume a field is definitely stored just because a service has read permission: verify design or observe appropriately. Conversely, an undocumented flow showing file-copy traces must be investigated and added.

### Step 4 – Assess Each Point

For each point, fill metadata from Section 5; check actual data, permissions, purpose, and duration. An unowned storage point or one with unclear purpose is an **issue needing resolution**, not marked compliant merely because it has a name in the catalog.

### Step 5 – Propose Copy Reduction

Ask yourself:

1. Is this copy needed for an approved purpose?
2. Can only actually needed fields, fewer records, or lower granularity be retained?
3. Can aggregation happen at the source instead of exporting all data?
4. Can only reference IDs with controlled retrieval be stored instead of raw payloads?
5. Can synthetic data be used in staging, avoiding copying production?
6. Can shorter TTLs or deletion schedules be set while still meeting retention obligations?

Not all data must be deleted immediately: recovery copies or safe logs may be necessary. What matters is that **every holding location has a purpose, limits, and control evidence**.

### Step 6 – Verify and Maintain Across Changes

Data stewards maintain the map and reconcile periodically; technical owners verify configurations and operations; data owners approve purposes, classifications, or exceptions per authority. Whenever adding fields, integrations, environments, data stores, log types, or changing retention, update related nodes and edges.

## 8. Linking Storage Locations to Lifecycle and Data Deletion

To execute properly scoped deletion or de-identification, first know **where data exists**. A retention schedule can be designed per asset, but technical requirements must be translated for each point:

| Stage / Point | Needed Information | Example Controls |
| --- | --- | --- |
| **Primary source** | Record retention purpose and obligations; expiration condition | Record deletion or de-identification rules |
| **Cache/index** | TTL, dependencies, and invalidation method | Invalidate cache / remove from index on delete event |
| **Queue/DLQ** | Retention and handling of aged failed records | Message lifetime limits and payload view permissions |
| **Analytics warehouse** | Lineage relationships and handling of raw/aggregated data | Propagate delete requests if personal data remains |
| **Temp files/exports** | Creator, download permissions, expiration time | Clean files, revoke links, and control downloads |
| **Logs** | Permitted logged fields, retention schedule, access limits | Do not log secrets, minimize payloads, delete per log schedule |
| **Backup/DR** | Retention period and selective deletion capability | Expire copies, restrict restores, and process to reapply deletions post-restore |
| **Partners** | Duration rules and deletion request mechanisms | Request handling per agreement, record evidence when appropriate |

### 8.1. Where Must a Deletion Request Travel?

~~~mermaid
flowchart TD
    REQ[Valid deletion request / retention expired] --> CHECK[Check retention basis and exceptions]
    CHECK --> LOC[Query data map by asset and identifier]
    LOC --> MAIN[Handle primary source]
    LOC --> CACHE[Handle caches and search indices]
    LOC --> DERIVED[Handle identifiable derived data]
    LOC --> PARTNER[Coordinate recipients with deletion obligations]
    LOC --> BACKUP[Apply backup schedule and safeguards]
    MAIN --> VERIFY[Verify and store evidence]
    CACHE --> VERIFY
    DERIVED --> VERIFY
    PARTNER --> VERIFY
    BACKUP --> VERIFY
~~~

In practice, **deleting individual records from immutable backups** may not be immediately feasible. Policy must state existence duration, access restrictions, expiration plans, and mechanisms preventing deleted data from returning to active use after recovery. Do not report "deleted everywhere" when only the source table was deleted.

### 8.2. Shorter Retention Is Not Always Right

Minimization requires retaining **no longer than necessary** for relevant purposes and obligations. If data is needed to execute transactions, reconcile accounts, resolve disputes, or recover from incidents, retaining within an approved duration can be justified. The data map helps distinguish **valid retention of the primary copy** from **temporary copies with no remaining purpose**.

## 9. Storage Locations and Threat Modeling

A storage point can increase risk by adding accounts, transmission paths, permission policies, processing regions, or recipients. When reviewing each node, construct at least one scenario of data exposure, tampering, or loss.

| Point and Scenario | What to Assess | Risk Reduction Example |
| --- | --- | --- |
| Export bucket with public link | Anonymous read rights, link lifespan, volume, and data label | Block public access, issue short-lived links, and clean exports |
| Cache shared across tenants | Key isolation, authentication, permission separation | Tenant-aware keys and server-side authorization checks |
| Log receiving active tokens | Log access rights, archives, and token lifespan | Stop logging, remediate logs, revoke/rotate tokens |
| Unmanaged read replica | Authorized groups, deployment location, replica lifecycle | Inventory and apply protection equivalent to source |
| Staging from production copy | Real data level, engineer access, external integrations | Replace with synthetic data, test secrets |
| BI warehouse with bulk export rights | Detailed data, user scope, inference queries | Aggregate and limit fields/records, control exports |

To assess risk, you can use a **likelihood × impact** scale, while distinguishing **content classification level** from **scenario risk at the storage point**. Removing unnecessary copies reduces both access paths and affected data volume. Encryption can reduce unauthorized reading in some scenarios, yet does not prove the copy is still needed.

## 10. Checking Completeness and Accuracy of the Data Map

A neat map is not necessarily accurate. Common situations:

- **Point missing from map yet actually exists:** manual CSV files, logs with payloads, SaaS storage, old migration buckets.
- **Point on map yet decommissioned:** leaves misleading records, omits deletion tasks and permission revocation.
- **Wrong field scope:** catalog states "stores only order ID," yet queue payloads carry phone numbers too.
- **Missing indirect copies:** backups, DLQs, caches, or search indices still hold data after source deletion.
- **Wrong location/permissions:** resource moved regions or changed roles without updating metadata.
- **Wrong retention:** policy states 24-hour TTL yet actual configuration has no expiration set.

### 10.1. Suitable Evidence Sources

| Question to Verify | Usable Evidence |
| --- | --- |
| Does the point exist? | Resource lists, cloud inventory, infrastructure configs, deployment diagrams |
| What data types are present? | Schemas, API contracts, serializer/pipeline configs, safely sanitized data samples |
| Who can access? | IAM, database roles, service accounts, bucket permissions, admin access logs |
| Where are copies created from? | CDC configs, ETL jobs, message subscriptions, backup schedules, integration flows |
| How long is data stored? | Runtime TTLs, lifecycle rules, retention policies, archive and backup configs |
| Is deletion effective? | Test results, cleanup job logs, copy/index checks, and restore procedures |
| What do partners receive? | Contracts, approved payloads, destination docs, reconciliation/approval evidence |

When missing metadata or conflicting evidence is found, file an **issue** with an assignee, priority, deadline, and closing verification condition. Do not mark "inventoried" just because a form field has a value.

### 10.2. Illustrative Automated Verification Rules

Python pseudocode example checking a list of storage points exported from a catalog. The goal is **detecting missing metadata**, not self-certifying system security:

~~~python
REQUIRED = {
    "storage_id",
    "kind",
    "system",
    "environment",
    "technical_owner",
    "assets",
    "purpose",
    "retention",
}

def audit_storage_point(point):
    issues = []
    for field in sorted(REQUIRED):
        if not point.get(field):
            issues.append(f"missing:{field}")

    for asset in point.get("assets", []):
        if not asset.get("classification"):
            issues.append(f"unclassified:{asset.get('asset_id', 'unknown')}")

    if point.get("kind") in {"cache", "temporary_file", "queue"}:
        retention = point.get("retention", {})
        if not retention.get("cache_ttl") and not retention.get("rule_ref"):
            issues.append("review:temporary_storage_without_ttl_or_rule")

    if not point.get("review", {}).get("evidence"):
        issues.append("missing:verification_evidence")

    return issues
~~~

The rules above are only suggestive. A queue has system-managed retention while a temporary file has a different cleanup schedule; actual tooling should have **point-type-specific schemas**, check the right fields, link to real configurations, and avoid false alerts from differing metadata names.

### 10.3. Governance Metrics to Track

| Metric | Calculation | Notes |
| --- | --- | --- |
| **Storage location coverage** | Inventoried points / total discovered points | Denominator must include auto-discovered points and out-of-band copies |
| **Ownership rate** | Points with valid technical owner and data owner / points in scope | Do listed people actually accept accountability? |
| **Classification rate** | Sensitive points with appropriate labels / total sensitive points | Do labels reflect content and mixed data? |
| **Retention rate** | Points with approved rules and enforcement evidence / total points needing bounded retention | Does it include caches, queues, backups, exports? |
| **Points with no remaining purpose** | Points confirmed no longer needed yet unhandled | Must track until retired, deleted, or granted approved exception |
| **Map update time** | From system change to metadata verification | Helps detect lag causing inventory drift |

Number of storage locations **is not the sole safety metric**: one location holding all secrets uncontrolled is still riskier than multiple partitioned, protected locations with valid purposes. Labels, permissions, retention periods, impact, and control quality must be examined together.

## 11. Common Design Mistakes

| Mistake | Consequence | Adjustment |
| --- | --- | --- |
| Drawing only primary databases | Misses copies in caches, logs, BI, staging, backups | Trace each flow and receiving point; check for copies |
| Merging all cloud storage into one node | Unclear which resource, region, permissions, or lifecycle to fix | Decompose by control boundaries and accountability |
| Describing only transmission points, not write points | Cannot enforce retention or deletion per location | Separate storage nodes from transmission/transformation arrows |
| Setting one retention for all copies | Caches/CSVs kept too long or source deleted early violating obligations | Define distinct purposes and schedules per location |
| Assuming encryption makes data less sensitive | Labels downgraded wrongly, skipping minimization requirements | Label by content and impact; encryption is a control |
| Assuming temporary files vanish on their own | Files may remain after errors or timeouts | Cleanup mechanisms, expiration limits, failure scenario testing |
| Assuming source deletion completes everything | Copies and partners still retain data | Trace via lineage, verify each location and backup exceptions |
| Ignoring BI and log export permissions | Users can extract data despite lacking source DB access | Check permissions at each point, restrict fields and records |
| Storing real data inside catalog | Catalog becomes a new sensitive data store | Store only metadata and controlled references |
| Not updating map when systems change | Actual permissions, regions, and storage points diverge from docs | Tie map review to change management and testing |

## 12. Practice Exercise: Finding Missing Storage Locations

**Scenario:** A service-booking app has a production database holding name, phone number, address, and appointment time. Current data map docs show only **Appointment API → PostgreSQL**. Operations reports the app also has a Redis cache, centralized logs, BI reports, a bucket holding daily export files, snapshots for recovery, staging copied from production, and an SMS partner sending appointment reminders. On errors, the app logs raw request payloads; export files have no deletion schedule.

Perform these tasks:

1. Add the missing storage locations and transmission flows, distinguishing source from copies.
2. For each point, record purpose, related assets/fields, label, custodian, permissions, and retention to verify.
3. Propose three ways to reduce copies or unnecessary data fields.
4. Indicate which cases need rapid remediation and which evidence verifies the fix afterward.
5. Describe the workflow for handling a valid deletion request related to an appointment and which copies need review.

### 12.1. Guided Answer

**Points to add:** PostgreSQL (source), Redis (cache copy), log store (event records), BI warehouse and extracts, object bucket (exports), backups/snapshots, staging (test copy), plus the SMS partner system receiving phone numbers and needed appointment info. Also check queues, temp directories, downloaded files, and API paths if used by infrastructure.

**Data and purpose:** PostgreSQL serves appointment operations; Redis caches only necessary records short-term; BI should receive aggregated figures instead of addresses and phones; SMS partner receives only phone number and message/timing needed to send; logs keep request ID, status, and error code instead of contact payloads; staging prefers synthetic data. Each point has its own owner, recipient scope, and retention schedule.

**Risk reduction priorities:** Stop logging sensitive payloads, assess and remediate existing log data per process; set expiration and permissions on export files; replace production snapshots in staging with synthetic data; trim data sent to BI and partners if not serving the purpose. If logs contain valid tokens or secrets, apply incident handling and appropriate credential revocation.

**Verification:** compare API schemas, event payloads, log filter configs, bucket permissions, lifecycle policies, file cleanup evidence, staging data, and partner contracts/sharing conditions. Test error cases since that is when payloads are often logged unintentionally.

**Deletion:** verify valid request and retention exceptions, handle primary copy, invalidate Redis, inspect identifiable indices/BI, logs and export files per process, coordinate with partner; backups per approved schedule and recovery policy. Save completion evidence or clearly time-bounded exceptions.

### 12.2. Checklist for Self-Reviewing a Storage Location

- [ ] Has a specific identifier, system, and environment; not just "database" or "cloud."
- [ ] Knows **source**, **related copies**, and at least one inbound/outbound flow.
- [ ] Knows data types, sensitive fields, and **classification label** based on real content.
- [ ] Has data owner, inventory maintainer, and technical owner accountable for execution.
- [ ] Has purpose, record/field scope, and authorized people/recipients.
- [ ] Has resource, storage region, and provider info when needed for assessment.
- [ ] Has read, write, export, restore permissions and suitable technical controls.
- [ ] Has retention/TTL, delete triggers, and handling for copies, backups, test data.
- [ ] Has inspected logs, caches, queues, temp files, indices, and partner data.
- [ ] Has evidence reconciling current state, inspection date, and owners of open issues.

**Remember:** a data map is useful when it answers **"Where does this data currently exist and why?"** at an actionable level. Identifying storage locations must cover both source data and tangible or automatically generated copies. Only then can an organization consistently apply classification, sharing limits, masking, retention, deletion, and protection of logs, backups, and staging across the entire lifecycle.

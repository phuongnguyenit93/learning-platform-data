# Auditing Where Data Is Replicated

## 1. Why Audit Copies Instead of Protecting Only the Source?

**Minimized sharing** is the principle of restricting how many components, subjects, and processing paths can reach an asset—especially when data contains secrets, personal info, or multi-tenant records. In practice, a system can lock down its primary database yet **leak data through copies**: caches, search indexes, file exports, queues, dead-letter queues (DLQs), logs/traces, analytics, snapshots, backups, or test environments.

For example, an ordering SaaS lets Customer A read only A's orders in Orders DB. Yet Reporting Worker writes CSVs into a broadly readable bucket, the API logs raw shipping addresses, and a debug job copies the production database to staging. If party B downloads the CSV, or staff barred from Orders DB view PII in logs, **controls on the source table failed to follow the data to its copy destinations**.

### Scope Definition in This Lesson

A **data copy / replica** is data stored, retransmitted, or re-represented from an original source in an independently storable or usable form: full records, extracted fields, search indexes, events, cache entries, potentially disclosing aggregates, files, images, DB snapshots, transient payloads, traces, and other transformations.

A copy **need not match the source byte-for-byte**. Tokenized customer IDs, text embeddings, partially masked records, or small-group statistics can still disclose information depending on linkage/re-identification potential and access rights. **Minimizing sharing does not ban all caches or backups**: share **the least data to the fewest needed places for only the required duration**, while governing lifecycles and verifying permissions at every location.

The lesson **"Auditing Where Data Is Replicated"** belongs to the **Minimized sharing** chapter in module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. It supports applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**; practicing **trust boundary** identification, **attack surface** reduction, and pre-deployment architecture review.

After this lesson, you will be able to:

1. Inventory **every place data is copied, retained, or transformed**, including secondary paths omitted from main request diagrams.
2. Build a **data-flow / data-lineage inventory** with data owner, classification, tenant, purpose, authorized viewers, location, lifetime, and onward copies.
3. Identify **new trust boundaries** as data leaves DBs/services for caches, queues, search, analytics, files, logs, backups, vendors, or user devices.
4. Design **source data reduction**, scoped access, masking, encryption/key isolation, retention, deletion, and point-of-use authorization checks.
5. Distinguish **source deletion**, **per-copy deletion**, **removing live access**, and **backup/retention lifecycle expiry**.
6. Prove through testing that copies **neither widen privileges** nor **extend retention** beyond approved decisions.

### Core Mental Rule

> A record still needs protection even after it **leaves the source table**. Every place holding data, derived data, or retrieval paths must be treated as an asset with its own permissions and lifecycle.

## 2. Distinguishing Data Sharing, Replication, Derivation, and Exposure

| Concept | Examples | Security questions |
| --- | --- | --- |
| **Replication** | DB replicas, backup snapshots, object mirrors | Who can read/restore the copy? Does it preserve tenant/keys/retention? |
| **Caching** | Redis, CDN, local disk, app memory | Are cache keys, ACLs, TTL, and invalidation properly scoped? |
| **Materialization** | Search indexes, materialized views, reports | Which source fields were chosen? Did sensitive fields tag along? |
| **Derivation** | Aggregates, tokens, features, embeddings, fingerprints | Can original data be inferred, or linked to users/tenants? |
| **Export / egress** | CSVs, JSON, email attachments, signed URLs | Who receives, reshares, retains for how long, and how is it revoked? |
| **Operational copies** | Logs, traces, DLQs, crash dumps, debug archives | Does operations hold broader access than the data owner? |
| **Backup / recovery copies** | Physical snapshots, logical dumps, PITR archives | Can restores preserve exact tenants and permissions? |
| **Test / dev copies** | Staging restores, developer laptops, sample datasets | Does it contain real data, prod secrets, or identifying metadata? |
| **Third-party transfers** | Payment, marketing, support, analytics vendors | Does the vendor need the exact fields sent? How are rights and retention bound? |

Never ask merely "Is the database copied?" Ask **how many data forms originate from the source and where each can be accessed**. Sending an order confirmation email creates a **copy in the email system**; even without a CSV, content lives in mailboxes, relays, archives, and recipient devices.

### Do Not Confuse Transient Access with Copies

When a service reads a row into memory, data may live briefly and be released. Yet if the response hits logs, crash dumps, distributed traces, or caches, **a persistent or retrievable copy now exists**. Even memory-only data needs runtime access controls, core-dump limits, process isolation, and secret handling where relevant to the threat model.

### Limiting Copy Counts and Granularity

A delivery notification task may need **order ID, delivery address, and ETA**, without card numbers, full purchase history, or customer profile snapshots. Instead of forwarding the whole object:

~~~json
{
  "event": "shipment.ready",
  "event_id": "evt-401",
  "tenant_ref": "tenant-a",
  "order_ref": "ord-101",
  "shipping_contact_ref": "contact-21",
  "estimated_delivery_date": "2026-12-07"
}
~~~

This payload is an **example**, insufficient by itself to prove event authorization: consumers must verify **producer identity/provenance, tenant, resource scope, and contact-read permissions** when dereferencing. Keeping full customer objects out of queues concentrates sensitive data in a tighter-controlled data service; the trade-off is requiring authorized queries and handling dependency failures safely.

## 3. Threat Model: How Copies Expand Blast Radius

In a multi-tenant system, assume one or more of the following:

- Customer A alters order IDs, report IDs, tenant headers, or download URLs they send.
- A workload permitted to write logs is untrusted to read all customer data.
- A service account leaks; the attacker holds only that service's rights yet reaches secondary datastores.
- A queue producer can emit messages without rights to read every tenant.
- An operator permitted to create backups is not permitted to export copies to a personal bucket.
- A SaaS vendor can view transferred data under its separate service terms.
- A misconfiguration exposes caches/CDNs/storage buckets publicly or widens staging access.
- A data subject requests restriction or deletion while unsynchronized copies remain unhandled.

| Risk | Copy path | Consequence | Required controls |
| --- | --- | --- | --- |
| **Cross-tenant disclosure** | Cache keys/report URLs lack tenant scope | A receives B's data | Resource authz, cache keys, object ACLs |
| **Excessive exposure** | Queues/analytics copy full DTOs | Secondary readers see unneeded fields | Field allowlists, minimal payloads, purpose binding |
| **Privilege drift** | Backup/warehouse roles stronger than source API | One secondary credential reads all tenants | Narrow IAM/grants, SoD, effective-permission reviews |
| **Retention drift** | Data lake keeps records indefinitely after source delete | Data kept past purpose | Retention schedules, lifecycles, purge evidence |
| **Restoration leak** | Production snapshot restored to test | Secrets/PII leak to weak environment | Target validation, masking, key separation |
| **Replay / integrity** | DLQ/CDC replays stale payloads | Overwrites data, resurrects deleted records | Event provenance, versions, idempotency, tombstones |
| **Availability interference** | One tenant fills shared cache/queue | Other tenants starved of resources | Quotas, partitions, bounded retention |
| **Hidden egress** | Logs, traces, crash dumps, error emails | Data crosses boundaries unexpectedly | Redaction, sink ACLs, data-flow reviews |

An essential goal is checking **confidentiality, integrity, availability, and deletion/revocation** across copies. Turning on encryption at rest alone does not fix broad read rights, excess copies, or cross-tenant bleed.

## 4. Drawing Lineage Diagrams Showing Where Copies Arise

A linear **Client → API → DB** request diagram misses copy branches. Draw **directional data flows** and receiving zones, including admin/maintenance paths.

~~~mermaid
flowchart LR
    U[Customer / Support] -->|B1: request| API[Orders API / PEP]
    API -->|B2: scoped SQL| DB[(Primary Orders DB)]
    DB -->|B3: replication| READ[(Read Replica)]
    API -->|B4: cache projection| CACHE[(Cache)]
    API -->|B5: event summary| Q[(Queue)]
    Q --> WORK[Reporting / Notification Worker]
    Q -->|B6: retries| DLQ[(Dead Letter Queue)]
    WORK -->|B7: index| IDX[(Search Index)]
    WORK -->|B8: report| OBJ[(Private Object Storage)]
    DB -->|B9: CDC| LAKE[(Analytics Warehouse)]
    DB -->|B10: snapshot/PITR| BAK[(Backup Vault)]
    API -->|B11: log/trace| OBS[(Observability Store)]
    WORK -->|B12: external transfer| VENDOR[Approved Vendor]
    BAK -.->|B13: controlled restore| NONPROD[(Test Recovery Environment)]
    OBJ -.->|B14: download| U
    OPS[Operator / CI] -->|B15: admin| BAK
    OPS -->|B16: data pipeline config| LAKE
~~~

Labels **B1–B16** are illustrative boundaries. Each arrow marks a point where **a copy is created or read**, though not every product includes every branch.

### How to Read the Diagram for Security

1. **Source:** which tenant/owner does data belong to? How sensitive is it? Which actions does source policy allow?
2. **Transformation:** full copy, selected fields, masked, tokenized, aggregated, encrypted, or converted to reference?
3. **Destination:** which infra location, team/vendor, or identity holds access? Are IAM, encryption, and networks isolated?
4. **Lifetime:** when is the copy created, updated/deleted on what signal, and what is backup/replica lag?
5. **Egress:** can users/partners download, query, restore, forward, or join with other sources?
6. **Failures & ops:** do error queues send raw payloads to DLQs? Does debugging duplicate bodies? Can restores bring back deleted records?

**Never treat encrypted channels as "having no trust boundary."** TLS protects data in transit; once decrypted at the destination, destination readers enforce their own privileges and policies.

## 5. Inventory: Every Copy Needs an Owner, Purpose, and Deletion Path

A practical **Data Copy Inventory** lists more than system names. For each copy or collection, record what it holds, origin, justification, who can read it, and when it ends.

| Inventory field | Question |
| --- | --- |
| Copy ID / destination | Which object, topic, table, index, bucket/prefix, or log sink? |
| Source + transformation | Source? Fields stripped, masked, aggregated, tokenized, or raw? |
| Data classification | Public/internal/confidential/restricted and which sensitive fields? |
| Tenant / data owner | How are ownership and data partitioning maintained? |
| Purpose + legal/org basis | Which task needs the copy, who approved it, usage limits? |
| Producer / consumer identities | Who creates, reads, edits, decrypts, exports, or restores? |
| IAM / key scope | Credentials, bucket policies, key grants, DB grants, admin paths? |
| Region / environment / vendor | Production, staging, laptop, vendor, geographic region? |
| Retention / TTL / purge | Max lifetime? Deletion trigger/mechanism and verifier? |
| Restore / replay behavior | Can old data be restored or deleted records replayed? |
| Evidence / owner / review date | Tests, manifests, ACLs, purge logs, owner, review schedule? |

### Example Inventory Record

~~~yaml
copy_id: reports-order-summary-v2
source: orders-db.orders
destination: private-report-bucket
transformation: order-summary-projection
classification: confidential
tenant_scope: bound-to-verified-export-job
purpose: customer-authorized-order-export
producer_identity: reporting-worker
readers:
  - authorized-requester-via-download-PEP
retention:
  default_ttl: 24h
  delete_signal: export-expired-or-revoked
  backups_follow_separate_retention_policy: true
encryption:
  required: true
  key_scope: workload-and-resource-policy
owner: reporting-team
evidence:
  - cross-tenant-download-test
  - expiry-and-revocation-test
status: pending-verification
~~~

These values are **illustrative only**, not a universal YAML standard or claim of statutory compliance. The **24h** TTL is assumed for the exercise; real policies must follow actual purposes, organizational rules, and applicable legal obligations. In production, enforce schema validation and review dates.

### Do Not Inventory Only "Storage Buckets"

One bucket can store multiple data classes, while one logical dataset may spread across buckets, indexes, and staff laptops. Model **data asset → copy instance/collection → downstream copies**, avoiding the illusion that "inventorying the bucket" reveals every file and derived copy inside.

## 6. Caches: Fast Copies That Can Bypass Permissions

Caches sit closer to apps than canonical sources and carry distinct access models: in-memory singletons, Redis, CDNs, reverse proxies, or browser storage. When caching **permission-filtered outputs**, know **who may reuse that cached output**.

### Anti-Pattern: Caching by Resource ID Alone

~~~python
# WRONG: users with different permissions share one result.
cache_key = f"order:{order_id}"
cached = redis.get(cache_key)
if cached is not None:
    return cached

result = orders_api.read_order_for(actor, order_id)
redis.set(cache_key, result)
return result
~~~

If actor A sees customer addresses while actor B sees only status, **sharing one key** can give B extra fields. If order IDs collide across tenants, risk escalates further.

### Scoping Cache Keys and Contents

~~~python
# Pseudocode: context must originate from a verified source.
def read_order_summary(verified_actor, order_ref):
    scope = authz.authorized_scope(
        verified_actor, action="orders.summary.read", resource=order_ref
    )
    if scope is None:
        return deny_without_data()

    key = cache_key_for(
        tenant=scope.tenant,
        resource=scope.resource_id,
        projection="order-summary-v2",
        authorization_scope_version=scope.policy_cache_version,
    )
    cached = cache.get(key)
    if cached is not None and scope.may_use_cached_result(cached):
        return cached.safe_projection

    result = repository.read_authorized_projection(scope)
    cache.set_with_ttl(key, result, ttl=scope.cache_ttl)
    return result
~~~

This illustrates structure only. Keys must include **principal/role or equivalent authorization class** whenever outputs vary per user; `scope.policy_cache_version` does not protect by itself if ownership changes or permissions revoke outside that version. Recheck permissions at return time per policy, and never use stale caches forever when the authorization service fails.

### Controls by Cache Type

| Cache type | Typical risk | Control |
| --- | --- | --- |
| App in-memory | Global object holding stale tenant context | Request-scoped/immutable state, cleanup, avoid sensitive singletons |
| Redis / memcached | Key collisions and cluster-wide read roles | Scope-aware keys, ACLs/network, TTL, quotas, suitable encryption |
| CDN / shared HTTP cache | Private responses cached as public | `Cache-Control` policies, separate public/private, avoid caching sensitive wrongly |
| Browser / offline storage | Shared devices, app backups | Limit fields, local lifecycles, proper logout cleanup |
| Materialized API responses | Permissions change while result stays cached | Data/policy versions, permission checks, invalidation |
| Search result cache | Tenant filter applied only on initial query | Recheck scope before returning or cache per scope |

**TTL is not authorization.** Within a 10-minute TTL, a user's access may be revoked; decide whether that window is acceptable or requires immediate invalidation/recheck. Deleting a server cache entry also does not guarantee CDN nodes or browsers discarded their copies.

## 7. Search Indexes and Materialized Views: Copies Outside the Source DB

For fast search, systems copy titles, descriptions, emails, addresses, tags, and metadata into a search engine. Data may be:

- Copied directly from the primary DB.
- Tokenized into n-grams or tokens that reveal content.
- Aggregated into **facets, counts, autocomplete, highlights**, or embeddings.
- Stored across multiple shards/indexes, snapshots, or search cluster replicas.

The main API might enforce order authorization while the **search** endpoint still leaks **existence, counts, snippets, or emails** of another tenant's orders.

### Mistake: Filtering in App Code Only After Searching

~~~text
search_index.search("customer@example.com")
   -> 100 hits across tenants A, B, C
   -> Service filters to return only A's 10 hits.

Remaining flaws:
- Total hits, facet counts, highlights, or timing can leak info.
- Service/reporting role reads raw results of every tenant.
- Error logs may capture pre-filter results.
~~~

Depending on threat model, enforce **tenant/resource filters inside controlled queries**, index permissions, field allowlists, and avoid exposing out-of-scope aggregates/metadata. If a cluster shares one credential reading the entire index, app-level filtering mitigates only happy-path bugs without limiting blast radius on service compromise.

### Control Table for Search / Derived Data

| Path | Question | Check |
| --- | --- | --- |
| Indexing pipeline | Are unneeded sensitive fields indexed? | Schema/field allowlists and sample docs |
| Search API | Are tenant/resource filters enforced before returning? | Cross-tenant negative tests, counts/facets/highlights |
| Index access | Who can query or download index snapshots directly? | Effective IAM/index permissions, network |
| Re-indexing | Are weakly controlled staging datasets used to rebuild? | Source manifests, target policies, purges |
| Delete / update | When source edits/deletes, does the index sync? | Tombstones, lag metrics, backlog, rebuild tests |
| Index backups | Do index snapshots carry sensitive docs? | Encryption/IAM, lifecycles, restore tests |

**Derived data is not harmless by default.** Internal-text embeddings or tiny-group statistics can reveal or correlate sensitive facts; evaluate inference, joinability, and minimization rather than just field names.

## 8. Queues, Event Streams, and DLQs: Commonly Overlooked Async Copies

Putting a **full Customer object** into an event creates serial copies: broker logs, consumer offset stores, retry topics, DLQs, observability, local temp files, and independent consumer stores. Readers multiply far beyond the initial service diagram.

### Designing Message Contracts by Need

~~~json
{
  "event_id": "evt-402",
  "event_type": "orders.status.changed",
  "tenant_ref": "tenant-a",
  "order_ref": "ord-101",
  "new_status": "SHIPPED",
  "occurred_at": "2026-12-03T10:00:00Z",
  "schema_version": 2
}
~~~

Keeping only needed fields **reduces copied data**, yet **does not create security by itself**: consumers must verify producer, schema, authoritative resource/tenant source, additional-field read rights, and replay handling. If a consumer needs an email, query a **PEP-guarded Contact Service** instead of broadcasting raw emails to every subscriber.

### Decisions to Document for Events

| Property | Design requirement |
| --- | --- |
| Data minimization | Never send full records/credentials when subscribers need only ID + status |
| Producer identity | Only authorized workloads publish specific events/topics |
| Consumer isolation | Only approved consumers read; never open to all internal apps by default |
| Tenant boundary | Message carries trusted scope; workers never trust self-asserted tenant IDs to widen access |
| Event integrity | Versions/provenance, schema and value validation, prevent forged messages |
| Replay / idempotency | Event IDs / state machines prevent duplicate effects |
| Retention | Brokers/topics and DLQs enforce purpose-bound retention |
| Retries and DLQs | PII-bearing payloads redacted/ACL'd/encrypted and purged like sources |
| Deletion | Tombstone/erasure events processed in proper order, version, and authority |
| Monitoring | Never log raw payloads into error dashboards |

### A DLQ Is Not a "Safe Trash Bin"

On message failure, workers often route the **entire message** to a DLQ for debugging, and more operators tend to have read access to DLQs than production topics. That **widens read privileges**. Store **event ID, error class, minimal metadata, and a reference to protected payloads** rather than duplicating PII; if raw payloads must stay, enforce matching **ACLs, encryption, retention, audits, and retrieval procedures**.

### Be Careful with Deletion Events

If the source deletes a customer yet a slow consumer processes an **old upsert** after the **delete**, search/warehouse copies can **resurrect the record**. Pipelines need versions/sequences, tombstones, and rules **never to overwrite newer deletes with stale data**; handle out-of-order events and rebuild from authorized sources.

Do not let **delete** messages linger forever on brokers or permit any consumer to issue arbitrary deletes. Bound producer rights, resource scopes, and deletion-control lifetimes.

## 9. Logs, Traces, Metrics, and Crash Dumps: Copies from Observability

An effective observability stack can become a **massive shadow copy of sensitive data** if it records:

- HTTP headers containing bearer tokens or API keys.
- Request/response bodies holding names, emails, addresses, phone numbers, or payment metadata.
- SQL statements with bind parameters or errors dumping full rows.
- Signed URLs, session cookies, OTPs, secrets, or KMS plaintext.
- Stack traces, heap dumps, or core dumps exposing in-memory data.
- Queue payloads, uploaded file contents, or AI prompts/completions with sensitive data.

### Allowlist-Based Logging

~~~python
# WRONG: logs full requests and responses.
logger.info("export", extra={"request": request.__dict__,
                              "result": export_result.__dict__})

# BETTER: logs minimal metadata per contract.
logger.info("export_requested", extra={
    "request_id": request_id,
    "principal_ref": safe_principal_ref,
    "tenant_ref": safe_tenant_ref,
    "action": "orders.export",
    "projection": "order-summary",
    "outcome": "accepted",
})
~~~

This illustrates the principle only: IDs can still be sensitive, requiring pseudonymization or restricted ACLs where appropriate. **Never rely solely on regex redaction** since sensitive data takes many forms across nested JSON, error strings, or attachments. Better yet, **avoid emitting/logging those fields at the source**.

### Observability Sink Inventory

| Sink | Typical readers | Risks | Controls |
| --- | --- | --- | --- |
| App logs | Devs/on-call, log vendors | Full requests/responses, tokens, PII | Logging schemas, allowlists, ACLs, retention |
| Distributed tracing | SREs and multiple services | Tags/baggage holding user/tenant secrets | Attribute allowlists, sampling, source redaction |
| Metrics | Broad dashboards | PII in labels, high cardinality | No raw PII labels, display restrictions |
| Error trackers | Developers and vendors | Stacks/locals holding credentials | Scrubbing, SDK config, view access controls |
| Crash/core/heap dumps | Ops/support | Memory holding plaintext and keys | Restrict dumps, encrypt, block public storage |
| Audit logs | Security/auditors | Subject/action/resource can be sensitive | Tamper resistance, separate read rights & retention |
| Debug endpoints | Internal engineers | State dumps lacking PEPs | Off by default, JIT/approval if needed |

**Audit logs and debug logs serve different roles.** Audits need enough traceability of data usage; they do not need verbatim copies of customer dossiers. Any change to log schemas must be reviewed like **adding a new data export** to the monitoring platform.

## 10. Analytics, CDC, and Data Lakes: Source Data Becomes Secondary Data

Analytics pipelines copy data across multiple tiers:

~~~text
Transactional DB
  -> CDC / Change Log
  -> Raw Landing Zone
  -> Transformation Jobs
  -> Data Warehouse
  -> BI Dashboards / Notebooks
  -> Scheduled Emails / CSV Exports
~~~

A **read-only** data warehouse role can still view PII across thousands of tenants if the warehouse pooled everything. Read-only is not least privilege if table/row/column access exceeds the task.

### Raw Data, Cleaned Data, and Reports Are Distinct Assets

| Layer | Likely contents | Specific requirements |
| --- | --- | --- |
| Raw landing | Full CDC rows, change history, deletes | Very narrow access, minimal retention, encryption/keys, barred from direct BI |
| Cleaned / staged | Selected/masked/tokenized fields | Verify transform effectiveness and residual sensitivity |
| Curated datasets | Business tables per purpose, tenant, or group | Table/row/column access, owners, versions |
| Aggregated dashboards | Counts, ratios, top-N, time series | Small-group risks, filtering, cross-report inference |
| Notebooks / extracts | Local caches, export files, chart data | ACLs, download controls, data expiration |

**Aggregates are not automatically anonymous.** If a dashboard filters down to one customer or lets repeated queries deduce personal values, data remains sensitive. Weigh group sizes, joinability, metadata, and access policies rather than treating all statistics as public.

### Checks for CDC

1. Does the pipeline auto-copy new columns after migrations without review?
2. Which role runs the CDC connector, and which schemas/tables can it read?
3. Do topics/landing stores retain **before-images** or previously deleted data?
4. Do deletes/tombstones propagate through all transforms and the warehouse?
5. On schema changes, are sensitive-classified fields excluded from export by default?
6. Can BI users run SQL/joins to cross tenants or access the raw zone?
7. Are BI notebooks/CSVs/emails inventoried with download/retention/deletion policies?
8. Can a service account alter pipeline config to redirect data to another sink?

**Data lineage is incomplete unless it reaches final outputs:** dashboards, scheduled emails, downloaded CSVs, local notebooks, and analytics APIs. Inspecting only DB→warehouse misses downstream copies.

## 11. Backups, Snapshots, and Replicas: Recovering Data Without Widening Access

Backups are vital for **recoverability, availability, and integrity**, so minimized sharing **never means deleting all backups**. The goal is defining **what to back up, who creates/reads/restores, where copies live, how long they stay, how they are tested, and how boundaries survive restores**.

### Backup Copy Classes

| Type | Characteristics | Specific risks |
| --- | --- | --- |
| Read replica | Near real-time; queryable | Replica users/roles hold broad rights or skip RLS/grants |
| Physical DB snapshot | Covers whole DB, multiple tenants, secrets/metadata | Full-system snapshot downloaded to weakly protected zone |
| Logical dump | Selected tables/schemas or filtered data | Tool exports out of scope or targets wrong destination |
| WAL / binlog / PITR | Change history, potentially deleted records | Archives preserve old data; strong restore permissions |
| Object versioning | Multiple versions per object | Deleting current version leaves prior versions readable |
| Immutable / offline backup | Anti-tampering/ransomware, retention-bound | Cannot instantly purge single records; requires transparent retention |
| Search/warehouse snapshots | Secondary sensitive copies | Snapshots carry different fields/ACLs than source |

Never assume backups are safe merely because they are **encrypted**: anyone permitted to download copies and decrypt keys can still read everything. Moreover, multi-tenant physical backups normally **cannot immediately delete single records** without compromising recoverability. Communicate real retention constraints honestly to data owners.

### Challenge: Restores Can Resurrect Deleted Data

~~~mermaid
sequenceDiagram
    participant DB as Primary DB
    participant BK as Backup Vault
    participant DEL as Deletion Controller
    participant OPS as Restore Operator
    participant NEW as Restored Environment
    DB->>BK: Snapshot at T1
    DEL->>DB: Delete subject X at T2
    Note over DB,BK: Snapshot T1 may still contain X
    OPS->>BK: Request restore T1
    BK-->>NEW: Restore snapshot with record X
    OPS->>NEW: Apply deletion ledger and current access policies
    Note over NEW: Never serve restored environment before verification
~~~

A **deletion ledger** is one possible design: recording minimal references for subjects/resources required to stay deleted/hidden per policy and re-applying them on restore. It is not the only mechanism; ledgers themselves must be minimized, integrity-protected, retention-bound, and access-controlled. Alternatives include **key shredding, tombstones, restore-time remediation**, or bounded backup windows; evaluate each technology's limits.

### Controlling Backups and Restores

1. **Dedicated backup principal:** holds only create/read-backup rights; cannot issue public URLs or mutate app data.
2. **Dedicated restore principal/workflow:** restore rights are typically more sensitive than backup rights; enforce target validation, approval, and audits.
3. **Encryption at rest/in transit and key management:** evaluate key access alongside snapshot access together.
4. **Asset/environment scoping:** isolate production/test; never allow staging to access live production backups.
5. **Clear retention:** avoid keeping data forever unnecessarily while meeting recovery and compliance needs.
6. **Restore testing:** verify data, grants, owners, tenant mappings, policies, credentials, and deletion states before putting into service.
7. **Object versions and archives:** inventory snapshot copies, replicas, cross-region copies, archives, and manual operator dumps.
8. **Drift detection:** alert when backup/bucket ACLs, vault policies, retention, key grants, or restore targets change.

**Fail secure:** if targets, policies, or deletion states cannot be verified, never restore sensitive data into open environments, move backups into public buckets, or use "temporary" global admin keys.

## 12. Exports, Downloads, Emails, and Attachments: Where Data Leaves

A valid export request creates **a new asset**. Authorization to generate a file **does not automatically mean** anyone may download, share, or keep it indefinitely.

### Export Flow Boundaries to Verify

~~~text
User -> Export API (who/action/resource/projection)
     -> Job Queue (scope/provenance)
     -> Worker (execution authority)
     -> Primary DB (read rights)
     -> Private File Store (object ownership + TTL)
     -> Download Service / Signed URL (recipient authorization)
     -> Client device / email inbox (outside server control)
~~~

From this diagram, verify:

- **Right fields exported:** summary data never implicitly pulls addresses, emails, payment refs, or raw tokens.
- **Right scope exported:** tenant, object set, filters, and row caps; queries, pagination, and batches stay bounded.
- **Right destination:** files/buckets and recipients come from controlled mappings, never arbitrary client URLs.
- **Right downloader:** object ID, owner, requester, recipient, and expiry enforced at download.
- **No metadata leakage:** filenames, object keys, content dispositions, and 404/403 errors must not leak identity/tenant via raw PII.
- **Copy cleanup:** worker temp files, incomplete multipart uploads, report previews, CDN caches, and old versions.
- **Practical revocation:** downloaded/forwarded links and files saved on recipient devices exceed direct server control.

### Signed URLs Are Not Full Business Authorization

A signed URL acts as a **bounded capability** wherever storage validates the signature. Any holder can download within its scope/TTL; if forwarded, others can use it unless bound by proxy or session checks.

| Approach | Benefit | Risks / conditions |
| --- | --- | --- |
| Download via API / PEP | Checks live authorization at download | Bandwidth cost; needs scaling/caching care |
| Short-lived signed URL | Offloads API, bounds exposure window | Forwardable; must restrict object, method, expiry |
| Proxy with session binding | Verifies recipient and supports revocation | Must protect sessions and avoid logging URLs |
| Per-recipient file encryption | Restricts reading if keys stay separate | Key sharing/revocation; decrypted files persist |

For email attachments, **email providers, relays, mailboxes, recipient devices, and backups** all create copies. Weigh whether sending a **link to a protected portal** beats attaching raw PII; long-lived bearer links carry similar risks.

### Narrow Export Contract Example

~~~json
{
  "action": "orders.export.summary",
  "tenant_ref": "tenant-a",
  "resource_set_ref": "set-41",
  "projection": "order-summary-v2",
  "format": "csv",
  "max_rows": 1000,
  "destination_ref": "tenant-a-private-reports",
  "request_id": "req-445"
}
~~~

This represents only **requested intent**, not proof of authority. The server verifies identity, resources, projections, quotas, and destinations from trusted sources, then the worker verifies execution authority. Never let clients set `destination_ref` to an out-of-scope bucket or `projection` to an unauthorized `raw_all_fields`.

## 13. Development, Staging, CI, and Employee Devices

A frequent source of unplanned copies is **using real production data to debug or test**. Production may enforce tight IAM while developer laptops, CI artifact stores, staging DBs, or test buckets grant broad read access.

### Common Copy Paths

- Restoring production DB dumps into staging to reproduce bugs.
- Exporting CSVs into support tickets/issues, chat threads, or emails.
- Downloading customer datasets for local notebooks.
- Committing real API fixtures into repositories or build artifacts.
- Taking dashboard screenshots with PII or recording user sessions.
- Feeding real data into load tests, demos, training, or unapproved AI tools.
- Downloading backups to test restores on personal laptops.
- Running scripts that save `sample.json` from production payloads and commit it.

### Layered Protections

| Option | When helpful | Limitations to understand |
| --- | --- | --- |
| **Synthetic data** | General tests, demos, automation | May miss obscure production edge cases |
| **Masked / redacted subsets** | Debugging needing realistic structure | Re-identifiable if links or rare fields survive |
| **Tokenized / pseudonymized data** | Preserving joins/relations | Remains personal/sensitive via mappings or joins |
| **Ephemeral controlled environments** | Bounded incident triage | Requires ACLs, TTLs, audits, post-task storage/snapshot/log wipe |
| **Remote debug in guarded zones** | Avoids pulling raw datasets to laptops | Needs session policies, command audits, redaction |
| **Approved production diagnostics** | Bugs unreproducible synthetically | Narrow scope, approvals, JIT, retention, evidence |

**Never treat "names removed" as complete anonymization.** Combining birth dates, locations, order histories, and rare attributes re-identifies people. Assess sensitivity on actual data and joinability, not merely whether email/phone columns remain.

### Policy for Non-Production Copies

1. Concrete justification and **data owner** approval of scope.
2. Minimal fields, records, and duration; prefer synthetic data.
3. Never carry production secrets, password hashes, private keys, or live credentials into tests.
4. Separate identities, DB roles, buckets, encryption keys, and networks; block nonprod from calling prod providers with live credentials.
5. Set environment lifetimes and clean up data, snapshots, logs, test artifacts, and access rights.
6. Run negative tests with unauthorized users, not just confirming files copied.
7. Maintain disposal evidence and traceability of who created/pulled copies.

## 14. Partners and External Services: Where Else Is Data Copied?

A SaaS connects to payment providers, email/notification providers, support tools, marketing platforms, analytics vendors, or managed logging services. Each transfer can create **copies governed by another organization**; you cannot assume source permissions and deletion semantics carry over automatically.

### Vendor Data-Flow Contract

| Attribute | Review question |
| --- | --- |
| Purpose | Which exact task does the vendor perform? Does it reuse data elsewhere? |
| Fields | Are unneeded fields, secrets, PII, and free-text stripped? |
| Data owner / tenant | Who authorizes transfers, and what is the exact scope? |
| Destination | Approved endpoints, accounts, regions, projects, and identities? |
| Subprocessors / downstream | Does the vendor forward data or store logs/archives? |
| Authentication / integrity | API identity, token scopes, mTLS/signatures, replay controls? |
| Storage / retention | How long are live data, retry queues, logs, backups, and exports kept? |
| Deletion / termination | How are deletion requests, reconciliation, and access termination executed? |
| Audit / access | Who at the vendor or company can read contents? |
| Failure / retry | On delivery failure, does it route to alternate sinks/logs or duplicate sends? |

Conditions must align with **contracts and technical reality**; this lesson makes no specific legal claims. Where legal or contractual retention/deletion mandates apply, verify against real organizational/regional rules.

### Example: Sending Notices via Providers

Wrong: sending full **Customer profiles, payment references, internal notes, and order history** just to deliver an order confirmation email.

Better: Notification Adapter accepts **template ID, recipient reference, order reference, and approved display fields**, resolves contact info strictly within scope, and sends the minimal payload to the provider.

**Trimming request fields is not enough** if the adapter holds cross-tenant credentials and lets callers pick arbitrary recipients; enforce **resource authorization, purpose checks, rate limits, and audits**.

### External Data Is Hard to Retract

Once recipients download CSVs or vendors ingest data into backups, deleting from Orders DB **cannot guarantee immediate erasure of external copies**. Thus **vetting transfer necessity before copying** is cheaper and more effective than chasing copies later.

## 15. Encryption, Tokenization, and Key Boundaries Across Copies

Encryption adds protection yet never replaces **minimizing data** or **reducing principals with access**.

| Control | Protects against | Does not protect alone against |
| --- | --- | --- |
| TLS in transit | Eavesdropping/tampering on channel within threat model | Authorized receiver violating business scope |
| Encryption at rest | Raw storage/media theft | Services/IAM principals holding read + decrypt rights |
| Envelope encryption | Separates DEKs/KEKs via KMS | Apps granted decrypt on all keys still read all tenants |
| Key-per-zone / tenant | Reduces blast radius if one key/grant leaks | Services holding all-zone rights or plaintext copied to logs |
| Tokenization / pseudonymization | Hides raw values without mapping | Re-identification via mappings/joins |
| Hashing / digests | Integrity or matching where designed safely | Low-entropy data can be guessed; hashes don't hide everything |
| Redaction / masking | Drops unneeded output fields | Wrong fields masked or values still inferable |
| Cryptographic erasure | Renders ciphertext unreadable via key destruction | Plaintext copies, snapshots with other keys, caches, exported keys |

**A single DEK for all tenants** or one KMS role allowed to decrypt every copy creates a wide blast radius; consider splitting key grants by **data zone, tenant, workload, action, environment, and lifetime** where the threat model demands it. Excessive key splitting adds backup/restore and rotation overhead; weigh trade-offs and verify real permissions.

### Key Questions for Every Copy

1. **Where is data decrypted**, and does that component write plaintext to logs/caches/temp files?
2. Who can call **Decrypt/Sign/GenerateDataKey** vs. **modify grants/policies**, and are they separated?
3. When copies cross environments or regions, do key policies widen?
4. On key rotation/revocation, how long remain old copies, snapshots, and running jobs readable?
5. Could decryption keys or capabilities sit inside backups, CI artifacts, or heap dumps?
6. If KMS goes offline, does the system halt sensitive actions or fall back to global/default keys?

**Fail secure:** never export plaintext, skip encryption, or fall back to system-wide keys just to push a job through when key policies fail. Return controlled errors and manage state per recovery plans.

## 16. Retention and Deletion: Deleting at Source Does Not Delete All Copies

**Deleting data**, **purpose expiration**, **revoking access**, **hiding from UI**, **destroying keys**, and **purging backups** have distinct effects. Accurate policies state what each layer guarantees.

### Data Lifecycle Model

~~~mermaid
stateDiagram-v2
    [*] --> Active: collect/receive authorized data
    Active --> DerivedCopies: create purpose-bound copies
    DerivedCopies --> Active: valid sync updates
    Active --> DeletionPending: retention/erasure policy triggers
    DerivedCopies --> DeletionPending: subject request or purpose ends
    DeletionPending --> PurgeInProgress: issue controlled purge commands
    PurgeInProgress --> VerifiedLivePurge: verify active copies
    VerifiedLivePurge --> BackupRetention: backups/archives within approved window
    BackupRetention --> Completed: retention expires or handled per policy
    PurgeInProgress --> Failed: sink fails to process
    Failed --> PurgeInProgress: bounded retries + reconciliation
    Completed --> [*]
~~~

This is one taxonomy, not a mandatory state machine. **Completed** must be defined cleanly: e.g., **active data and queryable secondary copies deleted, while retention-bound backups remain governed and excluded from routine queries**; never claim "zero bytes exist anywhere" while offline backups, vendor copies, or downloaded files persist.

### Cross-System Deletion Workflow

1. **Verify authority and scope:** which subject/resource, caller permissions, and any retention/legal hold exceptions?
2. **Create deletion intent with ID/version:** never trigger arbitrary deletes from client headers; bind asset/tenant/purpose.
3. **Prevent new copies:** update access policies, source state, or tombstones so queued jobs do not rehydrate records.
4. **Delete / restrict at source:** DB and object stores per policy, including managed originals.
5. **Signal inventoried sinks:** caches, search, analytics, queues, DLQs, reports, controlled local exports, and supporting partner workflows.
6. **Collect per-sink results:** success, retryable failure, out-of-scope, retention exception; never mark all complete just because a queue accepted the message.
7. **Reconcile and prevent replay:** scan/rebuild or enforce generations/versions; stale CDC upserts must not revive deleted data.
8. **Govern backups:** follow retention and restore-time reconciliation rather than blindly destroying snapshots required for recovery.
9. **Verify live access and retrieval:** test queries/downloads as previously authorized principals, checking derived assets and direct paths.
10. **Minimal audit:** record disposal evidence without logging unneeded raw subject PII in deletion ledgers.

### Per-Sink Deletion Manifest

~~~yaml
deletion_job:
  id: purge-1002
  subject_ref: pseudonymous-subject-41
  tenant_ref: tenant-a
  data_scope: customer-contact-data
  version: 8
  policy_reason: retention-expired
  live_copies:
    primary-db: completed
    redis-cache: completed
    search-index: completed
    analytics-warehouse: retry-required
    export-files: completed
  backup_copies:
    status: controlled-retention-pending-expiry
    restore_guard_required: true
  vendor_copies:
    notification-provider: pending-confirmation
  status: partial
  owner: data-platform-team
~~~

This is an educational example. Never accept a service's self-reported status string as sole proof: verify **actual data absence, permissions, and retention**, alongside sink-level verification rules.

### Common Deletion Failures

| Failure | Why dangerous | Control |
| --- | --- | --- |
| Delete source row without clearing index/cache | Copies keep returning data | Lineage + purge events + access tests |
| Enqueue delete without tracking consumers | One sink fails while system reports success | Manifests, retries, per-sink evidence |
| Retention runs alongside import/re-indexing | Deleted records get recreated | Versions/tombstones, guards in importers/indexers |
| Delete current object while versions remain | Prior versions stay readable | Versioning checks and lifecycles |
| Destroy encryption key while plaintext sits in logs | Key shredding leaves raw log copies | Govern all plaintext sinks |
| Store full PII inside deletion ledgers | Creates another unneeded copy | Pseudonymous refs, scopes, minimal policies |
| Arbitrarily delete backups to "comply instantly" | Breaks mandatory recovery/retention | Approved backup retention and restore remediation |
| Unauthenticated delete broadcasts | Can delete other tenants' data | Delete authority, source integrity, tenant binding |

**Deletion is a stateful, verified workflow**, not a single SQL DELETE.

## 17. Discovering Real Copies: Combining Diagrams with Operational Evidence

Never assume design diagrams list everything; copies emerge via **default SDK logging, retries, feature flags, unexpected IAM, scripts, support exports, or shadow pipelines**.

### Evidence Layers

| Evidence source | What it reveals | Limitation |
| --- | --- | --- |
| DFDs / architecture docs | Designed flows, intended owners | May be outdated or omit debug/legacy paths |
| Code / config reviews | Producers, serializers, exports, log sinks, crons | Runtime flags or IAM drift may differ |
| Cloud / storage inventory | Buckets, volumes, snapshots, object versions | Does not show file contents or purposes |
| DB / schema / role inventory | Replicas, backups, warehouse tables, grants | Misses local CSVs or vendor archives |
| Broker / topic inventory | Topics, consumers, DLQs, retention | Payloads may differ from expected schemas |
| Data lineage / catalogs | Source→dataset→dashboard mappings | Often misses ad-hoc exports |
| Access logs / flow telemetry | Who accessed or sent data where | Logs may lack coverage or contain sensitive data themselves |
| DLP / content classification | Sensitive data types across scanned sinks | False positives/negatives; scan scope/permissions need limits |
| Vendor integration inventory | Accounts, endpoints, scopes, data classes | Downstream third-party copies remain opaque |
| Tickets / runbooks / support paths | One-off exports, debug dumps, restores | Often unstandardized or lacking records |

You do not need bulk access to raw PII to build inventories. Prefer **data-path metadata**, schema/field classifications, access configurations, **approved sampling**, or properly permissioned discovery tooling. Include discovery tools in the threat model since they often hold broad read rights.

### Testing the Hypothesis "Data Lives Only in Orders DB"

1. Pick **specific fields** (email, phone, shipping address, payment reference, free text).
2. Trace producer paths: API serializers, event publishers, logging middleware, report/export jobs, CDC connectors, search indexers.
3. Follow sinks: cache keys, topics/DLQs, index mappings, warehouse columns, file templates, vendor payloads.
4. Check effective permissions per sink under **real principals**, not just documented owners.
5. Inspect retention, backups, snapshots, object versions, and restore paths.
6. Run controlled canary tests: create synthetic marked data, inspect sinks, then update/delete and observe behavior.
7. Classify findings: **Verified, Unresolved, or Unexpected Copy**, assigning owners and remediation criteria.

### Using Synthetic Marked Test Data

In integration tests, create a synthetic customer using an email/string **belonging to no real person**, with a unique marker per tenant and test case. Search authorized sinks for that marker to trace copying and purging. Markers prove presence, **not total absence of other real data types** or alternate copy paths triggered by feature flags.

**Observing zero markers in one sink** does not prove it never stores PII. Combine contract/field allowlists, runtime configs, and multi-path tests.

## 18. Security Invariants for Copy Lifecycles

Every copy should obey explicit **invariants**:

| Code | Invariant | Suggested evidence |
| --- | --- | --- |
| M01 | No sensitive field copied unless sink has approved purpose and permissions | Schema/serializer reviews and content tests |
| M02 | Tenant A cannot read B's copies via APIs, caches, indexes, files, or vendor accounts | Cross-tenant negative tests |
| M03 | Sink permissions never exceed task needs, including admin/backup rights | Effective IAM/DB grants and role tests |
| M04 | Every copy has traceable owner, classification, purpose, and lifetime | Data Copy Inventory / lineage |
| M05 | Data updates/deletes sync to linked copies within committed windows | Event lag, purge manifests, access tests |
| M06 | Restores never expose expired/deleted records before reconciliation | Restore drills and deletion reconciliation |
| M07 | Logs/traces/DLQs contain no raw secrets or out-of-contract fields | Fault injection + sink reviews |
| M08 | Exports/downloads enforce projection, recipient, destination, TTL, and scope | Object-level authorization tests |
| M09 | Pipelines/vendors do not auto-widen fields/purposes on schema/account edits | Contract/version reviews, field allowlists |
| M10 | Credentials/keys/backups are bounded by workload/action/data zone | IAM/KMS policies and negative tests |
| M11 | Dependency errors never fall back to public buckets, plaintext, or global privileges | Fault injection at sinks |
| M12 | Discovery, monitoring, and deletion controllers create no new exposure paths | Tool permissions, minimal metadata, audits |
| M13 | Changes to ingress, topics, sinks, reports, logging SDKs, or vendors trigger lineage review | Change management checklists |
| M14 | Authorized business copies remain functional within quotas/SLAs | Positive functional and load tests |

### Every Sink Is a Distinct Boundary, Not "Source Policy Is Enough"

An Orders API PEP may prove read rights before answering, yet a worker running under different privileges **reading the warehouse directly**, an operator **restoring a snapshot**, or a user downloading a **signed URL** are separate paths needing independent controls. Always distinguish:

- **Permission to create copies** (copy/export/replicate).
- **Permission to read or use copies**.
- **Permission to edit, reshare, or restore copies**.
- **Permission to delete/revoke copies**.
- **Permission to modify sink policies, keys, routing, and retention**.

This is where **least privilege, defense in depth, complete mediation, and non-bypassability** intersect. Backup creation rights do not grant reading every snapshot; log viewing rights do not grant viewing raw customer dossiers; topic publish rights do not grant reading the whole topic.

## 19. Test Matrix for Auditing Replicated Data

Scenarios use synthetic A/B data, realistic test-environment role identities, and authorized observable sinks. Never execute destructive deletion/restore tests in production without approved procedures, permissions, and recovery plans.

| Code | Scenario | What must be proven |
| --- | --- | --- |
| D01 | User A reads A's order via source API | Only permitted fields returned, no B leaks |
| D02 | User A requests B's report/order | Cannot read, discover, or download B's data |
| D03 | Identical order ID in Redis for A and B | Never returns another tenant's cache entry |
| D04 | User permissions restricted after cache populated | Cache invalidated/rechecked per approved authz retention |
| D05 | CDN caches private response as public | Never serves private content to another user |
| D06 | Browser/offline app logout | Local data handled per contract and threat model |
| D07 | A searches against B's data | No hits, highlights, facets, or counts leaked |
| D08 | Search index receives unneeded PII field | Field stripped/minimized in indexing pipeline |
| D09 | Source deletes record while search indexer lags | Purge/tombstones and lag alerts stay within bounds |
| D10 | Re-index from old snapshot | Does not revive deleted records or retired fields |
| D11 | Queue carries full customer object when consumer needs ID | Contract minimizes payload; tests catch excess fields |
| D12 | Producer lacks permission to emit tenant B data | ACL/provenance blocks out-of-scope copies |
| D13 | DLQ stores raw PII on message failure | Access, redaction, and retention match policy |
| D14 | Old upsert event replays after delete | Never resurrects data via older event version |
| D15 | Worker retry logs full request body | Logs hold no raw secrets/PII outside contract |
| D16 | Trace baggage carries bearer token or signed URL | Sensitive values never reach tracing sink |
| D17 | Metric labels use email/user ID | No PII/high-cardinality labels emitted |
| D18 | Crash dumps contain plaintext/keys | Dumps restricted by permissions, lifecycle, and location |
| D19 | CDC source adds sensitive column | Field allowlists/governance block unintended auto-copy |
| D20 | Read-only warehouse user queries multi-tenant raw PII | Role/row/column scope enforces bounds |
| D21 | BI dashboard aggregates single-customer bucket | Disclosure stays within policy protections |
| D22 | Notebooks/CSVs exported from BI | Downloads enforce authority, owners, and TTL |
| D23 | Database replica has broader roles than primary | Effective permissions and scopes reviewed/fixed |
| D24 | Backup operator downloads multi-tenant physical snapshot | Restricted to authorized principals, vaults, and keys |
| D25 | User A tries calling backup/restore API | Denied snapshot read/restore |
| D26 | Restore old snapshot after customer deleted in primary | Restore-time deletion reconciliation stops resurrection |
| D27 | Restore production backup to weak staging | Workflow/target validation denies or protects properly |
| D28 | Object storage versioning retains deleted files | Lifecycles/version access reviewed and tested |
| D29 | Valid export creates order-summary for A | Only approved fields, row limits, and destination |
| D30 | Export worker tries adding `customer_email` to projection | Field contract and executor block it |
| D31 | Caller passes destination URL outside registry | Emits nothing to unapproved sinks |
| D32 | Signed URL from A used by B or after expiry | Download policy/capability honors contract |
| D33 | Export TTL ends while temp files remain | Storage/worker cleanup and versioning handled properly |
| D34 | Email attachment carries more data than notification purpose | Payload fields and approved templates restricted |
| D35 | Developer copies prod DB to laptop/staging | Controls/IAM block or restrict to approved safe subsets |
| D36 | Test artifacts contain production credentials | Artifact/CI scanners and controls prevent leakage |
| D37 | Masked data remains joinable/re-identifiable | Re-identification assessed per data/purpose |
| D38 | Vendor receives extra uncontracted field | Serialization allowlist/version/approval blocks it |
| D39 | Vendor/processor deletion requested | Request/confirmation channels and reconciliation per contract |
| D40 | KMS unavailable during export | Never falls back to plaintext or global keys |
| D41 | Tenant A KMS grant tries decrypting B's copy | Wrong key/scope denied |
| D42 | Deletion controller deletes A while analytics sink times out | Partial/retry state accurate; never reports all-complete |
| D43 | Deletion event replayed/out-of-order with old upsert | Versions/tombstones preserve deletion rule |
| D44 | Export job queued before tenant offboarding | Never recreates copies outside authority/lifecycle |
| D45 | Operator enables full-payload debug logging in prod | Blocked by change policy or tightly controlled alerts |
| D46 | One tenant floods cache/queue quotas slowing B | Resource isolation/fairness meets targets |
| D47 | User requests deletion while valid offline backups exist | Status/response accurately reflects backup retention policy |
| D48 | Valid backup recovery drill | Restores exact assets, grants, keys, deletion state, and valid data |

### Run Tests with Real Permissions and Observe Side Effects

An API test returning **403** that still wrote an export file, logged the payload, or emitted a PII event **fails**. A delete test returning **200** while Redis/search/warehouse still serves the record also fails if the contract promises removing those copies.

Record results across:

1. **Initiation:** actor, action, resource/tenant, policy, and test data.
2. **Replication points:** which sinks/topics/indexes/buckets/files/replicas changed.
3. **Effective readability:** what valid vs. unauthorized callers can retrieve.
4. **Timing:** when copies appear/disappear and whether lag fits committed bounds.
5. **Side effects:** logs, DLQs, temp files, snapshots, exports, vendor calls, restore paths.
6. **Trails:** audit/correlation IDs, policy versions, manifests/per-sink states.

**Permit tests matter equally:** wiping every copy passes every negative test yet breaks authorized backup/recovery, reporting, or search. The goal is **justified minimization**, not erasing all replication.

## 20. Comprehensive Hands-On Exercise: Tracing Customer Data Copies

### Context

A commerce SaaS serves enterprises A, B, and C. Users input customer details (name, email, phone, address), orders, payment statuses, and support notes. Current architecture:

- **Orders API** enforces per-order and tenant checks via a PEP; DB grants are reasonably narrow.
- **Redis cache** uses keys `order:<id>`, returning full serialized order objects.
- **Search Index** copies customer name, email, notes, and order status; the search API filters tenants only **after** the engine returns all hits.
- **Orders Service** emits events to a shared topic carrying the full order object; Notification and Reporting both subscribe.
- **DLQ** keeps failed payloads indefinitely and grants broad developer read access.
- **Logs / Tracing** save full HTTP requests, SQL parameters, and report download links on exceptions.
- **CDC pipeline** streams all Orders DB changes into a raw data lake, then a curated BI warehouse.
- **Report Export** writes CSVs into a shared bucket; signed links live for days without recipient binding.
- **Snapshots / PITR** back up the entire multi-tenant DB; operators can restore into staging using a shared account.
- **QA / staging** occasionally receives full production dumps; some files end up on employee laptops.
- **Payment provider and email vendor** receive payloads containing extra unneeded fields.
- **Deletion API** deletes only from Orders DB and returns "completely deleted."

One proposal suggests **enabling encryption at rest on all buckets** and calling it done. Another wants to **delete all caches, queues, and backups** to keep zero copies, ignoring availability and recovery.

### Part A — Build Data Lineage

Trace from **customer record** to every sink:

~~~text
Customer -> Orders API -> Orders DB
                         |-- Redis Cache
                         |-- Search Index
                         |-- CDC -> Raw Lake -> Curated BI -> Notebooks/CSVs/Emails
                         |-- Snapshots / WAL / Backups -> Staging Restores
Orders API -> Event Topic -> Notification/Reporting Workers -> DLQ
Orders API -> Logs/Traces/Error Tracker
Reporting Worker -> CSV Export -> Bucket/CDN/Signed URL -> User
Notification Worker -> Email Provider -> Mailboxes/Devices
Payment Adapter -> Provider -> Provider-side storage
Support/Developer -> Ad-hoc CSVs / Laptops / Tickets
~~~

Identify every **trust boundary** where data changes **owner, principal, environment, sensitivity, or access rights**. Add operational copy paths such as crash dumps, retry topics, index backups, file previews, and object versions.

### Part B — Build Inventory and Sensitivity Ratings

List at least **12 copy entries**, each specifying:

1. Copy ID and exact source (table/field/event/index/file).
2. Purpose and **minimal fields** needed.
3. Tenant/owner, sensitivity, and read/edit/delete/restore rights.
4. Runtime identities, IAM/KMS grants, and environment locations.
5. Retention/expiry, deletion trigger, backup status.
6. Test evidence and accountable team.

Reference examples:

| Copy | Fields truly needed | Should not tag along | Owner |
| --- | --- | --- | --- |
| Shipment notification | Order ref, contact ref, shipping status | Payment ref, support notes, full order history | Notification |
| Order search | Order ref, display status, approved search fields | Payment tokens, secrets, unneeded PII | Search Platform |
| BI revenue aggregate | Permitted revenue/currency/time/segment | Raw emails, addresses, customer notes | Analytics |
| Refund workflow | Order/payment ref, amount, state, approval | Full customer profile, arbitrary tenant SQL | Billing/Payments |
| Support diagnostics | Correlation ID, error class, safe resource ref | Raw bearer tokens, secrets, full customer JSON | Operations |

### Part C — Propose Minimization While Preserving Functionality

Pick targeted improvements:

- Replace full DTOs in events with **IDs + needed fields + provenance**; consumers fetch details via authorized APIs when needed.
- Scope Redis keys by **tenant, projection, and permissions**, invalidating on permission/data changes.
- Bound indexed fields; enforce tenant/access filters in search before returning results, hiding out-of-scope counts/facets.
- Log via **allowlists** instead of request/response dumps; tighten DLQ retention and ACLs.
- Apply schema/field controls to CDC pipelines and enforce separate permissions across raw/curated tiers.
- Have export workers emit approved projections as private objects with TTLs and download authz.
- Ban default production copies to nonprod; prefer synthetic/masked datasets tested against re-identification where needed.
- Separate backup/restore operator roles and enforce target/deletion checks on restore.
- Send vendors only needed fields/purposes, verifying account permissions and deletion workflows.

For each improvement, document **trade-offs**: API call volume, latency, quotas, operational complexity, cost, observability, offline capability, and backup recovery. Never treat "reference-only events" as universally optimal if systems must function while source APIs are offline; a **bounded, scoped, encrypted minimal snapshot** can work when backed by clear business justification and controls.

### Part D — Design End-to-End Deletion

A customer requests deletion of contact details while the system must retain certain financial records under applicable obligations. Specify:

1. Which data classes are **deleted** vs. **retained with bounds** for valid purposes/obligations.
2. Scoped deletion job creation, blocking callers from asserting deletes across tenants.
3. Blocking **new copies** and stopping stale events from rehydrating deleted records.
4. Sending purges/tombstones to caches, search, analytics, reports, relevant log sinks, and vendors.
5. Per-sink reconciliation, reporting **partial** if the warehouse or vendor lags/fails.
6. Backup retention and **restore-time remediation**, without claiming instant byte erasure while valid snapshots remain.
7. Verification using **synthetic marker data** under realistic roles: prior readers no longer retrieve records from active systems.
8. Addressing client-downloaded files or provider backups outside immediate control.

### Part E — Testing and Risk Model

Select at least **15 from D01–D48**, mandatory including:

- Cross-tenant caches and post-revocation caches.
- Search counts/facets/index fields.
- Queues/DLQs/logging carrying out-of-purpose PII.
- Improper warehouse raw/curated permissions.
- Cross-tenant or expired export signed URLs.
- Snapshot restores post-deletion.
- Production → staging and secrets.
- Vendor payloads exceeding contract fields.
- KMS key/decrypt scopes and offline key-service faults.
- Valid **Permit** tests for search/export/restore flows.

Assert more than HTTP status codes. Inspect **actual sink contents, ACLs, versions, lifetimes, side effects, access logs, and deletion states**. For items outside direct verification (such as internal vendor retention), note contractual/certification/audit evidence and limits rather than pretending you can scan external systems.

### Part F — Comparing Three Options

| Option | Description | Benefits | Drawbacks |
| --- | --- | --- | --- |
| **A – Enable encryption at rest, keep current data flows** | No changes to fields/ACLs/permissions/retention | Improves storage-media protection | Fixes neither cross-tenant leaks, logs, vendors, retention, nor decrypt privileges |
| **B – Data minimization + copy inventory + per-sink controls** | Trim fields/copies, tenant IAM, TTLs, purges, audits, tests | Controls risk across boundaries while preserving sensible backups | Requires data catalogs/owners, migrations, pipelines, ongoing governance |
| **C – B plus separate keys/accounts/runtimes for sensitive zones** | Adds isolation for high-risk tenants/zones | Shrinks credential or shared-infra blast radius | Ops cost, secret rotation, restore overhead, multiple policies |

Choose based on **assets, threat model, and operational capacity**. In most multi-copy systems, encryption alone is inadequate; yet key/account partitioning depth should fit risk rather than applying a rigid blanket rule.

**Passing criteria:** learners identify **everywhere data goes within the reviewed scope**, provide control and lifecycle evidence per copy, ensure data is not copied out of purpose, never widens permissions, and cannot resurrect improperly via restore/replay.

## 21. Sample Architecture Decision Record (ADR)

~~~text
ADR-SEC-MINIMIZED-SHARING-010
Title: Inventory and Restrict Customer Data Copies

Context:
  Orders SaaS has primary DB, caches, search, events/DLQ,
  logs/traces, CDC/lake/BI, report files, backup/restore,
  nonprod copies, and partner integrations.
  Permissions, field-level purposes, and retention vary inconsistently across sinks.

Assets:
  Customer PII, orders, payments, support notes,
  export files, credentials, keys, backups, and derived data.

Threat model:
  Tenant A accesses B via cache/search/signed URL;
  service credential leaks; logs/DLQs hold raw PII;
  BI viewer reads raw datasets; backups restore into weak environments;
  stale events resurrect records; vendors keep out-of-purpose copies.

Boundaries:
  Client/API; API/DB; DB/Replica/Backup;
  API/Cache; API/Queue/Worker/DLQ;
  CDC/Warehouse/BI; Worker/Storage/Download;
  Service/Vendor; Operator/Restore; Prod/Nonprod.

Invariants:
  M01-M14: no excess copied fields, no cross-tenant access,
  no widened permissions/retention at sinks, clear owners and delete paths.
  Restores never bring expired/deleted records live without authorization.
  When policy/keys/identities are invalid, create no protected copies.

Options:
  A. Keep current flows, only encrypt storage.
  B. Data Copy Inventory + owned lineage; field allowlists,
     scoped IAM/keys, log policies, export TTLs, async purges,
     backup/restore safeguards, and per-sink testing.
  C. Like B, plus dedicated isolation for high-risk zones/tenants.

Illustrative decision:
  Adopt B as baseline, consider C per threat model.
  Forbid full customer DTOs in shared events/logs by default.
  Caches/indexes/analytics enforce tenant scope and classification.
  Report files private-by-default; downloads follow separate policies.
  Nonprod defaults to synthetic data; prod copies require approval.
  Backups enforce separate access/retention and restore reconciliation.
  Deletions run via tracked workflows, not SQL DELETE alone.
  No global key/admin fallbacks on sink failures.

Trade-offs:
  Increases owner/catalog duties, pipeline schema checks, ACLs,
  deletion propagation, testing, and quota/latency management.
  Reference-only events can increase source API dependencies.
  Backup retention and imperfect revocation limits must be stated clearly.

Residual risks:
  Offline backups, vendor-side retention, recipient devices;
  uninventoried copies, ad-hoc exports, broad-privilege operators;
  faults/replays, deletion propagation lag, and aggregate inference.

Acceptance evidence:
  Data Flow Diagram, Copy Inventory, grants/KMS policies,
  tests D01-D48, purge manifests, cache/search/analytics checks,
  restore drills, vendor data-flow contracts, and audits.

Release gate:
  Authorized flows meet business requirements.
  No known unauthorized copies within test scope.
  Every sensitive sink has owner, purpose, scope, retention, and evidence.
  Unverified copies/paths have owners and remediation deadlines.

Owners:
  Data owners, Orders/Reporting teams, Platform/SRE,
  IAM/Security, Analytics, Operations, and Vendor Management.
~~~

This ADR is an **illustrative sample**, not an approved decision for a specific production system. When applying it, add real retention rules, applicable obligations, infrastructure versions, backup topologies, purge SLAs, test outcomes, and **effective-permission** evidence.

## 22. Checklists and Self-Assessment Questions

### Pre-Deployment Checklist

- [ ] Identified assets, owners, tenants, classifications, purposes, and authorized readers.
- [ ] Mapped **full data flows** from sources to caches, search, queues, DLQs, analytics, logs, exports, backups, vendors, and nonprod.
- [ ] Diagrams include **secondary paths**: debug logs, crash dumps, feature flags, ad-hoc CSVs, emails, laptops, CI artifacts.
- [ ] Built a **Data Copy Inventory** recording owners, fields, transformations, IAM, keys, retention, locations, and evidence.
- [ ] Every sink receives only needed fields; new fields never auto-copy out of contract.
- [ ] Tenant/resource and field scopes hold across caches, indexes, warehouses, reports, and downloaders.
- [ ] Never share one all-powerful role/service account merely to simplify access to multiple copies.
- [ ] Backups enforce scoped permissions, encryption, restore approvals, retention, and restore drills.
- [ ] Prod-to-nonprod copying is controlled, preferring synthetic/safe data.
- [ ] Raw credentials, tokens, and unneeded PII are excluded from logs, traces, DLQs, and error trackers.
- [ ] Queues enforce producer/consumer ACLs, schemas/provenance, retention, and idempotency.
- [ ] Search enforces field allowlists, scope filters, count/highlight protections, and update/delete sync.
- [ ] CDC/warehouses/BI enforce permissions across raw, curated, dashboards, and notebook/CSV exports.
- [ ] Exports verify approved actor/action/resource/projection/destination, private storage, and access expiry.
- [ ] Download URLs cannot be guessed or shared against rights; TTL/revocation match contracts.
- [ ] Vendors receive minimal data at approved accounts/endpoints under retention/deletion workflows.
- [ ] KMS/key grants protect each data zone; faults never fall back to plaintext/global keys.
- [ ] Copies have clear retention/expiry, owners, and purge mechanisms covering object versions and snapshots.
- [ ] Deletion workflows track each sink, retry/reconcile, and never falsely report completion.
- [ ] Restores from older snapshots apply deletions/lifecycles and verify grants before serving.
- [ ] Deleted records cannot be revived via replays, re-indexing, migrations, or stale workers.
- [ ] Negative/positive tests run with real principals verifying sink contents and side effects.
- [ ] Changes to pipelines, log fields, vendors, routes, buckets, and retention trigger lineage reviews.
- [ ] Undiscovered or unverified copies carry `Unresolved` status and assigned owners.
- [ ] ADRs document trade-offs, blast radius, backup recovery, privileges, and residual risks.

### Self-Check Questions

1. Why is protecting only the primary DB insufficient to protect customer data?
2. When can transformed or aggregated copies still hold sensitive data?
3. How should permissions to **create, read, restore, and delete** a copy be separated?
4. Which fields belong in a Data Copy Inventory to track lifecycles?
5. Why can caching by order ID leak cross-tenant data even when the DB uses a PEP?
6. When a user's permission is revoked, how must existing cached TTLs be handled?
7. A search API returns filtered hits yet total hit count spans all tenants: what is the risk?
8. Why can DLQs and logs end up with broader read rights than the source datastore?
9. Why is sending a full Customer DTO on a queue dangerous? When do reference-only events fit?
10. What bug occurs in search/warehouses if a delete event processes slower than an older upsert?
11. When CDC picks up a new column automatically, which controls need rechecking?
12. Is a read-only BI role sufficient to restrict raw-lake data exposure?
13. Why can a small-group aggregate still disclose personal information?
14. Do encrypted backups block an operator holding decrypt rights from reading all data?
15. What must happen when restoring a snapshot containing records deleted from primary after snapshot time?
16. Should you promise instant erasure across all copies if retention-bound immutable backups exist? Why?
17. How do signed URLs differ from object-level authorization in a download API?
18. Which copies appear when sending a CSV as an email attachment?
19. Why does deleting a file on the server fail to retract files already downloaded by recipients?
20. How do masking, pseudonymization, tokenization, and truly non-identifiable data differ?
21. Beyond DB permissions, what risks arise from loading production dumps into staging?
22. Which threats does encryption at rest mitigate, and which does it fail to solve?
23. How does key-per-tenant reduce risk, and when is that benefit lost if workloads access all keys?
24. How do you verify a sink stops serving data after deletion, including across backup restores and event replays?
25. Does a marker test finding nothing in logs prove PII can never leak under any condition?
26. When a warehouse purge fails, how should the deletion API report and track state?
27. If a vendor retains backups of their own, how should an organization assess and communicate deletion limits?
28. Why is eliminating every copy in a system not necessarily a sound architectural decision?

**Key takeaway:** **minimized sharing is not just reducing how many services read the database, but governing everywhere data is copied or derived**. Build **lineage and inventories**, bound fields, tenants, permissions, purposes, and lifetimes at **each sink**, protect caches/search/queues/logs/analytics/backups/exports/vendors, and govern both **deletion and recovery**. Whenever authority or copy-protection policies cannot be verified, **default against opening broader sharing paths**. That shrinks attack surface, contains blast radius, and delivers secure design anchored in least privilege, defense in depth, and fail-secure behavior.

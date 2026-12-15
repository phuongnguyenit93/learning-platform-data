# Deleting Copies, Caches, and Indexes

A learner requests erasure of their personal data within an authorized scope. The API deletes the row in `learner_profiles`, returns `204 No Content`, and the UI stops displaying that person. Yet name searches still return hits from Elasticsearch; Redis still holds the stale object; the CDN caches the avatar; the warehouse keeps the learning history; a queued job replays data and recreates the deleted profile; and a backup restored the next week brings the account back. **A successful delete in one database does not equal successful deletion across the data ecosystem.**

**“Deleting copies, caches, and indexes”** means locating, stopping continued use of, and handling data across **every copy and derivative within deletion scope**, then reconciling outcomes against actual evidence. Scope may include primary tables, materialized views, search indexes, Redis, CDNs, object versions, devices, analytics pipelines, feature/vector stores, queues, processors, subprocessors, snapshots, and recovery backups. Complexity stems from **the same data existing in multiple forms, updated at different times, and governed by different parties**.

This lesson belongs to the **Data Deletion and Disposal** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. Implementation must align with processing purposes and legal conditions, data minimization, Privacy by Design, transparency to subjects, rights of access/rectification/erasure/restriction, sharing agreements, retention, impact assessments, and lifecycle protection. **Never use single-purpose deletion to blindly wipe records carrying valid retention obligations, and never use partial retention exceptions to keep serving broader copies than necessary.**

> **Core Rule:** Determine **valid scope → stop out-of-scope use → discover all copies → issue per-destination commands → prevent resurrection → verify reality → govern residuals → respond truthfully**. Statuses like `delete_queued`, `HTTP 200`, or `cache_key_expired` are **not** `all_required_destinations_verified`.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **logical** deletion, **physical** deletion, UI hiding, access revocation, cache invalidation, de-indexing, key destruction, media sanitization, and backup expiry.
2. Explain why caches, indexes, materialized views, event logs, read replicas, object versions, temp files, and vector embeddings can still hold personal data after source deletion.
3. Map copy flows **source → projection → cache/index → downstream → backup**, assigning owners and handling rules.
4. Assess deletion requests by **purpose, subject, legal basis, retention, third-party rights, retention exceptions, and party roles**, never letting DB grants substitute for legal conclusions.
5. Design a **deletion graph** and workflow featuring per-destination states, idempotency, retries, owners, deadlines, versioning, and evidence.
6. Apply cache invalidation, cache-key scoping, TTLs, read-path guards, version fencing, and tombstones to block serving/recreating stale data.
7. Control search indexes, suggest/autocomplete, snippets, materialized views, BI extracts, and vector stores strictly within scope.
8. Distinguish DB row deletion from data lingering in MVCC, WALs, replicas, CDC, snapshots, and backups; pick mechanisms suited to real architecture.
9. Prevent improper resurrection via delayed events, stream replays, DLQs, ETL reprocessing, restores, or un-updated consumers.
10. Test deletion outcomes **against live read paths and real copies**, not just mocked APIs; articulate `partial`/`pending backup expiry` when full verification is impossible.

## 2. Forms of “Deletion” Frequently Confused

| Action | Typical Outcome | What Remains Unproven |
| --- | --- | --- |
| **Hide in UI** | User no longer sees record | APIs, indexes, DBs, and files may still serve it |
| **Soft delete** | `deleted_at` or `is_deleted` set | Bytes remain in DB, caches, and replicas |
| **Hard delete row** | Queries stop returning row in standard table | WAL, MVCC, backups, streams, external indexes |
| **Cache invalidation** | Key deleted/epoch rotated | Browser/CDN/other consumers and stale writers |
| **Index removal** | Search lacks doc in checked index | Other index aliases, snapshots, autocomplete, BI |
| **Object deletion** | Object absent at current key | Previous versions, replication, CDN, downloads |
| **Crypto-erasure** | Decryption keys destroyed under valid model | Plaintext copies, key backups/escrow, legal duties |
| **Retention expiry** | Data qualifies for end-of-lifecycle handling | Whether job ran or produced sufficient evidence |
| **Erase request accepted** | Service accepted the request | Processor/copy tasks finished |
| **Verified deletion** | In-scope destinations have verification evidence | Does not prove zero unknown bytes anywhere |

**Never use one word `deleted` for every state.** A profile may be `not_servable` immediately yet `physical_cleanup_pending` for a protected snapshot; state exact status and grounds.

## 3. Why Are Copies and Indexes a Privacy Problem?

Modern systems replicate data to cut latency and power features:

- Redis caches serve profiles across APIs.
- CDNs distribute avatars and certificates.
- Elasticsearch/OpenSearch power learner and course search.
- Database read replicas handle reporting.
- Materialized views aggregate learning progress.
- Warehouses ingest CDC/ETL for analytics.
- Feature/vector indexes serve semantic search and models.
- Event buses deliver records to certificate, email, and CRM systems.
- Object storage holds versions, backups, and exports.
- User devices hold browser caches, offline apps, and downloads.
- Processors/subprocessors receive data under agreements.

**Each location has its own retention, permissions, deletion protocol, and reconciliation capacity.** When a learner leaves marketing while academic results remain validly retained, you may need to **delete marketing copies, remove profiles from public search, and restrict source access** without destroying mandatory records.

### 3.1. Data Objects Are More Than IDs

Copies can hold **emails, names, photos, coursework text, IPs, events, embeddings, contact tokens, device IDs, ticket content, metadata, or predictions**. Renamed fields or hashed strings do not automatically make data non-personal. Assess linkability and identifiability in real context.

## 4. Distinguishing Deletion Purposes from Deletion Mechanics

A deletion decision or request may arise from:

1. User exercising statutory erasure rights.
2. Retention expiry for a purpose.
3. Completion/cessation of processing purpose conditions.
4. Withdrawal of consent for consent-dependent processing.
5. Valid objection/restriction of processing.
6. Contract termination or valid instruction to a processor.
7. Decommissioning a system/feature, vendor, or experiment.
8. Removing erroneously or unlawfully collected data.
9. Remediating an incident or misdelivery.
10. Another competent legal order.

**Legal drivers and scope** dictate what must happen; **storage mechanics** dictate how. A cache TTL cannot override a subject's right. Conversely, a subject request still requires verifying others' data and retention exceptions.

## 5. Legal Frameworks to Check Before Operating

### 5.1. Vietnam

**Personal Data Protection Law No. 91/2025/QH15** and **Decree 356/2025/NĐ-CP**, both effective **January 1, 2026**, are key texts to cross-check for deletion, destruction, de-identification, subject rights, retention limits, party roles, and safeguards. **Article 14 of Law 91/2025/QH15** addresses deletion, destruction, and de-identification in prescribed cases; determining exact conditions, timing, exceptions, and scope requires reading the full law and applicable sector regulations. **Article 4** covers data subject rights; provisions on controller/processor responsibilities and data provision may affect downstream coordination with recipients.

**Never infer that** every deletion request forces instant wiping of all records regardless of retention duties, or that a vendor may keep every copy merely because it has backups. Specific rules for training records, certificates, accounting, archives, incidents, and other duties must be verified by **data category and event**.

### 5.2. GDPR Where Applicable

- **Article 5(1)(b)(c)(e)(f)**: purpose limitation, minimization, storage limitation, integrity/confidentiality; **Article 5(2)** accountability.
- **Article 17**: right to erasure under conditions, duties for publicly shared data, and **exceptions in paragraph 3** where applicable; not an absolute right over all data.
- **Article 18**: right to restriction of processing in relevant cases; distinct from physical deletion.
- **Article 19**: notification of rectification, erasure, or restriction to recipients unless impossible or disproportionate; subjects may request recipient details.
- **Articles 25, 32**: Privacy by Design/Default and risk-appropriate security.
- **Article 28(3)(e), (g), (h)**: processor obligations to assist rights, return/delete data post-service, and provide audit info per terms.
- **Articles 30, 33–34**: records of processing and incident governance where conditions arise.

GDPR and Vietnamese law **are not identical** in scope, exceptions, or procedures. Retention/deletion decisions must be established by competent roles; **source code does not invent lawful bases**. Laws do not say “calling Redis DEL fulfills the right to erasure.”

### 5.3. Technical Standards

**NIST SP 800-88 Rev. 2 (2025)** guides media sanitization programs and methods; distinguish **logical record** handling from media, backup, and cryptographic disposal. OWASP stresses authorization, logging, and minimization. No technical standard sets universal legal deletion deadlines across all contexts.

## 6. Copy Map: Starting from Data Flows

```mermaid
flowchart TD
    A["Source of truth: learning/profile service"] --> R["Relational DB + read replicas"]
    A --> C["Redis / application cache"]
    A --> S["Search + autocomplete + suggestions"]
    A --> E["Events / CDC / retry / DLQ"]
    E --> W["Warehouse / BI / ETL extracts"]
    E --> V["Vendor CRM / email / certificates"]
    E --> F["Features / embeddings / vector index"]
    A --> O["Object files / versions / exports"]
    O --> CDN["CDN / browser / download caches"]
    R --> B["Backup / WAL / snapshots"]
    W --> B2["Analytics snapshots / lakehouse versions"]
    V --> P["Subprocessors / vendor backups"]
    C --> G["Data deletion graph / evidence"]
    S --> G
    R --> G
    E --> G
    W --> G
    V --> G
    F --> G
    O --> G
    CDN --> G
    B --> G
    B2 --> G
    P --> G
```

### 6.1. Minimum Metadata per Node

| Field | Purpose |
| --- | --- |
| `destinationId` | Identifies source/copy per inventory |
| `owner` | Accountable party for execution and reporting |
| `storeType` | DB, cache, index, object, event, vendor, backup |
| `tenantScope` | Tenant partitioning and check rules |
| `subjectLinkage` | How exact subject copies are traced, including secondary IDs |
| `purposeId` | Permitted usage purposes |
| `dataClasses` | Sensitive data/subject categories present |
| `upstream/downstream` | Sources that could recreate the copy |
| `deleteCapability` | Hard delete, tombstone, TTL, purge, reindex, vendor command |
| `consistencyModel` | Eventual, read-after-write, async reconciliation |
| `backup/restorePath` | Separate copies and decision reapplication method |
| `evidenceCapability` | Query probes, ACKs, manifests, attestations |
| `policy/contractRef` | Deletion terms/deadlines, exceptions, roles |
| `lastReviewAt` | Timestamp of last verified inventory check |

**Never store full PII inside data maps.** Metadata containing linkable IDs must be protected like real data assets.

## 7. Scoping by Subject, Tenant, Purpose, and Resource

A command “delete user 123's data” is incomplete when:

- The person holds accounts at **two schools/tenants**;
- One email is shared across **multiple accounts or people**;
- Group assignments contain others' content;
- A certificate carries a valid retention duty;
- Marketing must stop while billing records stay;
- AI features use derived IDs differing from source IDs;
- Vendors store copies by email hash rather than user ID;
- Search indexes key documents by `enrollment_id`;
- Object storage organizes paths by `course_id`/attachment, not person;
- A copy exists solely in snapshots or logs.

### 7.1. What Should a Scope Include?

- Verified decision **case/reference**.
- Authorized **subject** or subject group; resolve mappings in trusted systems.
- **Tenant/org**, resource types, and protected ID lists.
- **Purposes/data classes** to stop/delete/restrict.
- **Holder roles** and in-scope destinations.
- **Validly retained subsets** with separate reasons and durations.
- **Effective timestamp** and policy version.
- **Authorized actions:** stop serving, evict cache, delete index, erase source, restrict backups.
- **Evidence needs, approvers, owners, and deadlines** under applicable law/contracts.

### 7.2. “Cannot Find” Is Insufficient

If searching by `user_id` returns nothing while another store keys on `contact_email`, `phone_hash`, `certificate_id`, or `attachment_ref`, use lawful, restricted **identity/lineage mappings** to locate exact scope. Do not collect fresh data from new sources just to “check around” lacking valid grounds.

## 8. Deletion Decisions Must Originate from Authorized Sources

An engineer holding `DELETE` privileges has no authority to interpret law or wipe arbitrary records. Separate:

1. **Request intake:** record request or retention event.
2. **Identity & authority:** verify subject/representative/case/tenant.
3. **Legal/purpose evaluation:** determine exact rights, bases, exceptions, and relevant data.
4. **Authorized plan:** approve scope/targets/actions and sensitivity.
5. **Execution:** workers run under least privilege with anti-replay.
6. **Verification:** per-destination confirmation and serving-path probes.
7. **Response:** accurately state processed items and conditional retentions.

### 8.1. Two Actions May Happen Simultaneously

A profile might need **immediate marketing stop-serving** alongside **restricted retention of an invoice** under real rules. Applying one `deleted_at` across the whole user without separating purposes risks over-deletion or letting consumers keep reading from archives. Maintain **per-purpose and per-copy policies**.

## 9. Execution Order: Stop Usability Before Sweeping Physical Bytes

In distributed systems, deleting every copy instantaneously is rarely feasible. Design to cut continued-use risk immediately upon decision effectiveness:

```mermaid
sequenceDiagram
    participant P as Privacy/Policy
    participant S as Source of Truth
    participant G as Read/Export Gate
    participant O as Deletion Orchestrator
    participant C as Cache & Search
    participant D as Downstream
    P->>S: Record scoped decision + policy version
    S->>G: Deny/restrict affected purpose
    S->>O: Transactional outbox: deletion event
    O->>C: Invalidate keys + remove projections
    O->>D: Purpose-scoped erase/restrict commands
    C-->>O: Outcome, version, probe status
    D-->>O: Outcome, remaining obligations
    O->>P: Reconciled or PARTIAL report
```

**Critical point:** read/export gates must enforce current state; waiting purely for async “clear cache” events leaves a window serving stale copies. **Not serving/using** and **cleaning bytes** are two distinct layers, both requiring evidence per requirements.

## 10. Logical and Physical Deletion in Relational Databases

### 10.1. Soft Delete

```sql
-- Illustrative: set restricted state for a record matching tenant and scope.
UPDATE learner_profiles
SET deleted_at = CURRENT_TIMESTAMP,
    deletion_decision_ref = :trusted_decision_ref,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND learner_ref = :authorized_learner_ref
  AND deleted_at IS NULL
RETURNING learner_ref, version;
```

**Benefits:** read paths can block immediately, and other jobs see the version. **Limits:** rows and sensitive data remain in the DB; every query/report/ORM must check status; derived caches/indexes do not auto-clear; applying this to validly retained data is not physical deletion.

### 10.2. Hard Delete

```sql
-- Run only after verifying authority, active purposes/exceptions,
-- and identifying the exact authorized resource list.
DELETE FROM learner_session_tokens
WHERE tenant_id = :authorized_tenant_id
  AND learner_ref = :authorized_learner_ref
  AND session_kind = :approved_kind
RETURNING token_ref;
```

**Benefits:** source table loses in-scope rows post-commit. **Limits:** MVCC, WALs, read replicas, CDC/events, backups, and external systems follow separate lifecycles. `DELETE RETURNING` does not prove deletion at those targets.

### 10.3. Relational Integrity Impacts

An `ON DELETE CASCADE` can wipe group work, invoices, or others' records; `RESTRICT` can fail on foreign keys and create partial states. Never rely blindly on cascades to “delete thoroughly.” Design **foreign-key graphs** and splitting strategies for retained/restricted subsets.

## 11. MVCC, WAL, and Read Replicas: Row Gone Does Not Mean Bytes Gone

Many DBMSs use **Multi-Version Concurrency Control**: deleted/overwritten rows can retain old versions in storage until vacuum/compaction. **Write-Ahead Logs** record changes for recovery/replication under separate retention. Read replicas and CDC consumers experience lag.

| Layer | Risk | What to Check |
| --- | --- | --- |
| Primary query | Row absent post-commit | Scoped `SELECT` and authorization |
| Replica query | Replica lag still returns row | Watermarks/lag and read gates |
| MVCC dead tuples | Bytes persist until vacuum/compaction | DB/media sanitization policies |
| WAL/archive logs | Changes and payloads remain in logs | Log retention/shipping, access, expiry |
| CDC connector | Old events carry full rows | Payload minimization, topic TTL/consumer policies |
| Snapshots/backups | Pre-deletion versions | Backup lifecycles, restore rights |
| Database exports | Pre-deletion dumps in object storage | Object retention and access |

### 11.1. Never Treat VACUUM as a Universal Promise

MVCC cleanup (such as VACUUM on applicable engines) **does not touch backups, WAL archives, replicas, disk snapshots, or external systems**. Separate **logical non-servability** from **physical/media sanitization** per threat model and obligations.

### 11.2. Replica Lag and Read-After-Delete

If the UI reads a lagging replica after primary deletes, learners still see processed profiles. Apply **minimum version/watermarks**, consistent read routing, or **service-gate tombstone checks**. Never just sleep 500 ms hoping replication caught up.

## 12. Caches: Fast Yet Prone to Data Resurrection

Caches are rarely authoritative sources yet directly serve PII. Inventory:

- In-process backend memory objects;
- Redis/Memcached or distributed caches;
- ORM second-level caches;
- API response/gateway caches;
- Session stores;
- GraphQL/data-loader/request caches;
- CDN/edge caches;
- Browser and Service Worker caches;
- Offline/mobile local databases;
- SDK/vendor caches and notebooks.

**TTLs are merely normal retention caps, not proof of immediate deletion once a valid decision takes effect.** Deleted keys can also be rewritten by in-flight requests.

## 13. Cache Invalidation: Keys, Namespaces, Tenants, and Versions

### 13.1. Design Keys Easy to Locate and Purge

Anti-pattern:

```text
cache-key = sha256(JSON.stringify(full_request))
```

Keys are hard to trace by subject/purpose, risking missed cleanup across copies. Conversely, **stuffing emails/national IDs into keys** leaks PII into logs and metrics.

A better pattern in scoped systems:

```text
profile:{tenant_ref}:{scoped_user_ref}:v{projection_version}
learner-search:{tenant_ref}:{purpose_ref}:v{index_version}
consent:{tenant_ref}:{scoped_user_ref}:v{policy_version}
```

IDs must be governed and protected; key patterns should support location/purge without exposing private keys in public logs. **Never build global email-only keys** when individuals span multiple tenants. **Never use key prefixes as authorization**: knowing a key still requires service-level access checks.

### 13.2. Cache Key Registries or Reverse Indexes

For complex projections, keep a `resource_ref → cache_keys` registry with appropriate TTL/access, or derive deterministic keys from authorized scopes. Registries themselves can be personal data (when linkable) and require retention and audits.

### 13.3. Cache Deletion Principles

1. Freeze/restrict **servability** per rights decisions at read points.
2. Emit deletion events with authoritative versions.
3. Invalidate exact keys/prefixes—never `FLUSHALL` on multi-tenant caches.
4. Guard against stale writers and read-through repopulation.
5. Reconcile via cache gets, point-of-use tests, and queue states.
6. Monitor TTLs where protocols only support expiry, never marking “purged” early.
7. Remediate and idempotently retry when cache nodes/regions are unreachable.

## 14. The *Stale Writer* Race: Deleting Only to Re-Cache Old Data

Scenario:

1. Request R1 reads profile version 10 from the DB.
2. Subject receives a deletion/restriction decision; system bumps to version 11 and deletes the Redis key.
3. R1 finishes late and writes version 10 into Redis with a fresh TTL.
4. Request R2 reads the stale entry and displays the data.

**Calling `DEL key` once is not enough.**

### 14.1. Version Fencing and Tombstones

- Sources maintain **monotonically increasing** versions/generations per resource or scope.
- Deletion/restriction decisions write tombstones in authoritative stores.
- Writers must check **version validity** before cache puts, or use atomic compare-and-set / Lua scripts with fencing tokens.
- Readers accept cache hits only when **purpose/rights gates** allow and versions are valid.
- Tombstones persist long enough to block replay/republish per policy, with minimal access and retention.
- Never allow stale v10 events to overwrite v11 deletion state.

### 14.2. Limits of Tombstones

Tombstones typically hold subject-linkable references, making them **potential personal data**. Store only what is needed to block resurrection, with expiry/conditions and separate access—never treating tombstones as permanent retention exemptions. If tombstones expire while old producers/backups/replays can still emit old data, enforce **equivalent fencing controls**.

## 15. Read-Through, Write-Through, Write-Behind, and Cache Warming

| Pattern | Common Failure Mode | Control |
| --- | --- | --- |
| Cache-aside / read-through | Miss reads stale source/lagging replica | Source/rights version gate before serving |
| Write-through | DB commits yet cache update fails | Events/outbox/reconciliation |
| Write-behind | Cache holds new data not yet in DB | Durable change controls and conflict handling |
| Refresh-ahead | Worker reloads deleted profile | Policy check inside refresh jobs |
| Cache warming | Batch preloads all users post-deploy | Scope and purpose allowlists |
| Negative caching | Caches “not found” too long post-correction | Proper TTLs and invalidation |
| Multi-region cache | Other region misses invalidation | Per-region ACKs/probes |
| CDN edge cache | Edge holds response longer than origin | Purges/headers/tokenized access |

**Do not solve this by “lowering TTL to 24 hours” when rights demand immediate cessation.** Short TTLs bound exposure, yet read gates and scoped cleanup remain essential.

## 16. HTTP Caches, CDNs, Browsers, and Service Workers

An API deletes data yet an old avatar or certificate still loads from edge/browser caches.

### 16.1. Sensitive HTTP Responses

For sensitive personal content or authenticated endpoints, consider matching cache headers, e.g.:

```http
Cache-Control: private, no-store
Vary: Authorization
```

**Note:** `no-store` is an instruction for compliant caches, not a recall of already-downloaded files or screenshots. `Vary` is not authorization. Choose headers per data type and infrastructure and test real behavior rather than copy-pasting one header block across every CDN.

### 16.2. CDN Purge

- Identify affected keys/paths/content fingerprints across **all edges/regions**.
- Authenticate purge callers; prevent clients from purging other tenants' caches.
- Verify origins no longer serve data so edges do not re-fetch stale objects.
- Handle query variants, image transforms, resizes, and cache aliases.
- Expired signed URLs ≠ deleted objects, CDN copies, or downloaded files.
- Log purge request IDs, ACKs, and **test real retrieval** instead of trusting HTTP 202 alone.

### 16.3. Browsers and Offline Clients

Data on user devices may sit in HTTP caches, IndexedDB, local storage, Service Worker caches, mobile offline DBs, or downloads. For managed clients, issue logout/wipe/offline-sync signals per design. **Never promise to erase all downloaded copies on uncontrolled devices.** Communicate control boundaries and recipient workflows transparently where applicable.

## 17. Search Indexes: More Than Deleting One Document ID

Search indexes store names, emails, learning content, support notes, analyzed tokens, stored fields, doc values, highlights/snippets, suggestions, synonyms, autocomplete, and legacy index data.

### 17.1. Copies Beyond the Primary Index

| Component | Possible Residual Data | What to Check |
| --- | --- | --- |
| Active index | Full document and indexed fields | Delete by authorized ID + tenant |
| Aliases / read aliases | May point to old or multiple indexes | Check all indexes under aliases |
| Reindex jobs | Rebuild from stale snapshots | Watermark/tombstone guards |
| Suggest / autocomplete | Names/emails split into prefixes/ngrams | Clear/refresh suggestions |
| Query cache | Cached snippets/results per query | Invalidate/version |
| Stored fields / doc values | Fields powering highlights/aggregations | Mappings and deletion semantics |
| Snapshots/backups | Old index segments | Retention and restores |
| Federated search | Results at external vendors/tenants | Downstream propagation |
| Search analytics | Queries/suggestions holding PII | Log-specific retention |

### 17.2. Delete-by-Query Is Not Final Verification

Delete-by-query runs asynchronously, can fail on individual shards, or miss secondary doc IDs. Inspect task/shard statuses, refresh/visibility semantics, aliases, search probes, and derived artifacts. **Never run delete-by-query without a tenant filter** on multi-tenant indexes.

### 17.3. Reindexing Must Prevent Resurrection

Scheduled reindexes from older data must read **post-rights/post-retention sources** or filter via tombstones/versions. Reindexing unchecked raw snapshots brings deleted documents right back even after active-index purges.

## 18. Autocomplete, Recommenders, and Inferred Data

A learner's name may vanish from the main index yet remain in:

- Completion suggesters;
- Cached popular searches;
- Semantic search embeddings;
- Personalized recommendation stores;
- Recently viewed lists;
- Similarity graphs or co-occurrence tables;
- Feature stores and training label lists.

**Deleting display names does not remove identifiability** if embeddings and graphs still link to accounts or coursework. Inspect provenance, data classes, and purge/rebuild mechanics per product.

### 18.1. Areas Unverifiable by Simple Queries

Trained models may not support removing one example's influence via document deletion. Conduct **separate technical and legal assessments**—dataset deletion, excluding from retraining, index updates, leakage checks, or bounded, evidenced model retirement/unlearning. **Never claim “the model completely forgot” if unverifiable.**

## 19. Materialized Views, BI, and Warehouses

Deleting an OLTP row may leave behind:

- Raw event tables loaded via CDC;
- Materialized views / incremental refreshes;
- CSV/XLSX extracts on workstations;
- Cached dashboards;
- Very small-group aggregates;
- Historical snapshots / time travel;
- Lakehouse columnar files awaiting compaction;
- ETL staging, notebooks, and ML features;
- Open connectors feeding third-party reports.

### 19.1. Workflow for Derived Data

1. Trace lineage from sources to datasets and downstream consumers.
2. Classify data classes/purposes of copies and aggregates.
3. Halt ineligible consumers before merely editing tables.
4. Send versioned deletion/restriction decisions to the warehouse.
5. Handle raw, materialized, and derived tables strictly in scope.
6. Refresh/rebuild views from filtered inputs with anti-replay watermarks.
7. Check BI cached queries, exported files, and external recipients.
8. Assess separate retention for snapshots/time travel/backups.
9. Probe sample queries and aggregates for inference risk.
10. Record per-dataset evidence without copying raw PII into audits.

**An aggregate report lacking names is not automatically non-identifiable:** small group sizes, rare traits, or external data can enable inference. Check linkability before relabeling data classes.

## 20. CDC, Event Buses, Retries, DLQs, and Re-Emerged Copies

Change Data Capture (CDC) and event streams frequently carry **before/after row images**, including emails, IPs, or free-text notes. Deleting at the source DB emits events yet does not compel consumers holding old payloads to self-purge.

### 20.1. Points to Check

| Component | Scenario | Control |
| --- | --- | --- |
| CDC source | Delete becomes event yet consumer ignores | Delete/tombstone contracts, ACK checks |
| CDC log retention | Old payloads persist in topics | Retention, ACLs, and copy ownership |
| Broker/topic | Multiple consumers hold broad reads | Purpose/tenant/topic authorization |
| Retry queue | Stale `ProfileUpdated` runs post-delete | Version fencing and execution-time checks |
| Dead-letter queue | Failed payloads kept forever | TTL/cleanup and restricted access |
| Batch replay | Reprocesses events from start of year | Consult current tombstones/rights state |
| Event transform | Payload enriched from stale source | Field allowlists and source-of-truth guards |
| Consumer snapshots | State stores restore old keys | Compaction/rebuilds with retention logic |
| Streaming windows | Small aggregates expose individuals | Linkability/minimization reviews |
| Outbox | Delete event never published post-commit | Transactional outbox and reconciliation |

### 20.2. Tombstones in Log-Compacted Topics

Brokers use tombstones to mark **deleted keys** for log compaction. Tombstones help consumers update state, yet **compaction timing, retention, and replay rights depend on actual configuration**. Never assume a tombstone instantly wipes bytes from every segment or consumer. Once tombstones expire, consumers booting from old snapshots will resurrect data unless **watermarks/generations or current-rights checks** block it.

### 20.3. Never Equate “Event Published” with “Deleted”

A `LearnerDeletionRequested` event may enter a topic while consumers lag, fail auth, or skip tenants. Orchestration must separate:

- Event created / outbox committed;
- Message published;
- Consumer authenticated and command accepted;
- Deletion or restriction executed;
- Serving-path probe passed;
- Downstream reconciled/verified.

A broker message ACK is **not** deletion proof for search clusters or processors.

## 21. Identity Maps, Secondary Keys, and Missed-Copy Risks

Deleting by `learner_id` misses copies keyed on:

- `enrollment_id` and `course_id` in learning apps;
- `submission_id` in object files;
- `certificate_serial` at credential issuers;
- `contact_id` in CRM;
- `email_hash` in mailing tools;
- `event_session_id` or device IDs in analytics;
- `vector_id` in embedding stores;
- `index_document_id` differing from DB PKs;
- Legacy IDs altered/merged during migrations;
- Email aliases, secondary accounts, or SSO IDs.

### 21.1. Mappings Need Access Controls and Accuracy

A **subject-resource mapping** locates copies, yet **is itself person-linking data**. Store only necessary keys, restrict access, track source/version, and enforce retention. Where mappings are missing, never use **fuzzy email matching** to delete, risking wrong-person erasure. For group records, inspect ownership and others' parts; selective redaction may be needed instead of wiping shared files.

### 21.2. Never Treat Hashes as Foolproof Lookups

Email hashes vary by normalization (casing, Unicode, aliases); moreover, hashed emails are not automatically anonymous. Establish normalization contracts, lookup permissions, and reconciliation—never broadcasting raw emails to every vendor just to hunt copies.

## 22. Object Storage, Attachments, and Object Versioning

Deleting a bucket key does not guarantee deleting **versions, replicas, thumbnails, transforms, temp objects, or downloads**.

### 22.1. Checkpoints

| Object | Risk | Appropriate Action |
| --- | --- | --- |
| Current object | File still downloadable via alternate paths | Remove/hide per decision; probe authorization |
| Previous versions | Delete marker only hides current version | Inventory versions and conditional lifecycles |
| Cross-region replica | Another region lags or skips delete | Verify replication state and destinations |
| Object lock / retention | Cannot delete before hold expires | Classify duty; track pending status + owner |
| Thumbnails / previews | Derived images/videos remain | Map transformation keys and delete |
| Attachment links | Ticket/DB deleted yet file orphaned | Referential sweeps and owners |
| Signed URLs | Links remain valid or shared | Revoke capability where possible, auth gates, TTLs |
| Temporary exports | ZIP/CSV built for DSARs | Job/recipient lifecycles, cleanup |
| CDN | Edge holds bytes of old objects | Purge and probe edges; block origin re-fetch |
| Local downloads | Recipients hold copies outside buckets | Policies, agreements; never promise total recall |

### 22.2. Versioned Buckets Need Exact Semantics

In versioned object stores, deleting a key may write a **delete marker** while older versions remain recoverable by version ID or admin rights. Never conclude “all versions deleted” from `GET /key → 404`. Use authorized version enumeration and expiry/version deletion per conditions. If locked under valid legal/retention holds, record exact status—never bypass locks just to boost KPIs.

### 22.3. Avoid Wrongfully Deleting Shared Files

A group assignment may link to two learners. When handling one person's data, evaluate **redacting specific personal details** or adjusting access/academic status for the other. Physically deleting the whole file harms the third party. Where unsafe to automate, route to owned, time-bounded manual review rather than deleting blindly.

## 23. Backups, Snapshots, and Post-Restore Data Resurrection

**Backups** serve recovery, not ended processing purposes. Old snapshots hold pre-deletion state and resurrect records if restored straight into production.

```mermaid
flowchart TD
    A["Snapshot T0 holds old profile"] --> B["Restore to isolated environment"]
    C["Post-T0 rights/retention decisions"] --> D["Versioned current-state ledger"]
    B --> E["Replay or apply current-state rights + tombstones"]
    D --> E
    E --> F["Validate tenant/purpose, deleted IDs, corrections"]
    F --> G{"Do restricted/deleted data appear?"}
    G -->|"Yes"| H["Stop serving, fix and reconcile"]
    G -->|"No"| I["Open serving with verified policy"]
```

### 23.1. Selective Instant Deletion Is Impossible in All Backups

Immutable backups may prohibit per-record edits prior to cycle expiry. This must be evaluated against **actual legal obligations, purpose, risk, retention, and technical feasibility**, combining controls such as:

- Protecting/restricting access and blocking regular serving;
- Encryption and key management;
- Justified snapshot rotation and retention caps;
- Invalid-data deletion/locking rules at restore points;
- Replaying rights, rectifications, and tombstones before opening access;
- Evidence of scheduled snapshot expiry/disposal;
- Owners/exceptions and re-assessment on architectural shifts.

**Never cite backup inconvenience as a right to keep using data**; equally, never run backup-destroying commands that wipe mandatory records or safe recovery without evaluating conditions.

### 23.2. Backup Dependency Chains

Incremental snapshots and log shipping reference older full bases. When pruning backups, respect **recovery dependencies** and key hierarchies; never delete arbitrarily and corrupt other tenants' backups. Follow lifecycle schedules, decryption boundaries, and appropriate sanitization standards.

### 23.3. Restore Drills Must Test Rights

A drill proving “database restored, app started” **fails** if deleted profiles surface in indexes or APIs. Set acceptance gates with synthetic tombstones, withdrawn consents, score edits, processing restrictions, and post-rebuild cache/search checks.

## 24. Encryption and Cryptographic Erasure: Useful, Not Magical

**Cryptographic erasure** renders encrypted data unreadable if required keys truly become inaccessible under a properly engineered model. Check:

1. Is data encrypted across all relevant copies?
2. Are data encryption keys isolated per tenant/dataset/batch?
3. Do key backups, escrow, HSM copies, or cached session keys exist?
4. Does plaintext sit in logs, exports, RAM dumps, indexes, or analytics?
5. Can anyone decrypt using alternate keys or old versions?
6. Does destroying the key harm other data required to be retained?
7. Does sanitization assurance match the threat model/relevant standards?
8. Are method, approver, timestamp, and evidence minimally recorded?
9. Do authorized parties still need data returned prior to key destruction?
10. Are sources/backups blocked from recreating copies?

**Deleting a multi-tenant shared key destroys out-of-scope data.** Conversely, destroying a key while plaintext files remain proves nothing about complete copy handling.

## 25. Processors, Independent Recipients, and Subprocessors

Once data is shared, source deletion does not auto-erase recipients. Allocate roles accurately:

| Relationship | Coordination Needed | What Must Not Be Assumed |
| --- | --- | --- |
| Controller → processor | Authorized instructions, contracts, status, backups/subprocessors | Processor receiving command = done |
| Processor → subprocessor | Flow-down, recipient lists, execution proof | Primary vendor DB delete = subprocessors clear |
| Controller → independent controller | Separate bases/rights/duties; notify where applicable | Can compel all records via processor commands |
| Internal departments | Purposes, permissions, BI/exports, audits | Labeled “internal” = keep for all purposes |
| Subject-downloaded data | Files sit on external devices | Can recall every downloaded copy |

### 25.1. Coordinating Deletion with Recipients

Where GDPR Article 19 applies, controllers must notify recipients of rectification/erasure/restriction subject to prescribed conditions and exceptions. Processors under Article 28 carry specific duties to assist and return/delete post-service. **Not every recipient relationship grants command authority to force deletion like a processor.**

Orchestration needs: **recipient registry, purpose, transferred data, case ID, timestamps, scope, agreements, accountable owners, and real statuses**. Never broadcast full subject lists to every vendor when only a subset applies.

### 25.2. Deletion Attestations Need Scope

A sound attestation states **systems/copies, data classes, approved tenant or scope, methods, outcomes, timestamps, valid exceptions, backup schedules, and sign-off**. An unscoped “all data deleted” email does not prove erasure across CRMs, email queues, subprocessors, object stores, and snapshots.

## 26. Deletion Graph: From Resource to Required Destinations

A **deletion graph** captures source/copy relationships and technical responsibilities—not just app table lists.

```text
Verified decision: subject A / tenant X / marketing purpose
    |-- Source marketing profile (restricted/removed)
    |-- Redis profile projection (invalidated + probed)
    |-- Search people index (document + suggestions)
    |-- CDN avatar (if in scope)
    |-- Email vendor recipient list (command + verified response)
    |-- Analytics segment and BI extracts (purge/recompute)
    |-- Event consumer state (tombstone/fence)
    |-- Warehouse snapshot (lifecycle/rights guard)
    |-- Processor subprocessor (obligation + response)
    |-- Backup restore path (restriction + expiry + drill)
    \-- Any untracked destination -> investigate, not silently 'done'
```

### 26.1. Nodes Carry Individual States and Policies

| Node State | Interpretation |
| --- | --- |
| `not_applicable` | Destination holds no relevant data, verified against source/scope |
| `scheduled` | Required by workflow, not yet dispatched |
| `accepted` | Destination acknowledged command |
| `running` | In progress |
| `deleted_or_restricted` | Destination reported executing authorized step |
| `verified` | Retrieval/bytes/status checks or appropriate evidence passed |
| `partial` | Some copies handled, others remain |
| `retained_with_basis` | Valid retention reason, restricted and scheduled for review |
| `blocked` | Missing permissions/conditions/connectivity/evidence |
| `unverified` | Insufficient basis to confirm outcome |

**Aggregate cases must not transition to `VERIFIED`** while any mandatory node remains `accepted`, `partial`, or `unverified`. Validly retained nodes need explicit status, basis, and duration rather than silent omission.

### 26.2. Case Closure vs. Physical-Removal Closure

A case may close regarding **sent response** while a backup remains restricted under valid conditions until expiry; represent **remaining tracked obligations** explicitly. Never say “all bytes deleted” when exceptions exist. Closure criteria must comply with applicable law, not vanity KPIs.

## 27. Versioned Deletion Events: Blocking Overwrites from the Past

Events require trusted identity and versioning:

```json
{
  "eventType": "PersonalDataDeletionDecision",
  "eventId": "evt-demo-001",
  "caseRef": "rights-or-retention-demo",
  "tenantRef": "school-A",
  "resourceRef": "learner-ref-0001",
  "purposeId": "marketing",
  "dataClasses": ["contact", "marketing_profile"],
  "decisionVersion": 18,
  "policyVersion": 5,
  "effectiveAt": "2026-11-30T00:00:00Z",
  "action": "deny_serving_and_delete_copies",
  "scopeDigestRef": "trusted-scope-digest-ref",
  "source": "trusted-privacy-decision-service"
}
```

**Hypothetical example containing no real personal data.** A string `source` field alone does not authenticate an event; use proper service authentication/signatures and authorization. `decisionVersion`, `policyVersion`, and `scopeDigestRef` must bind to **trusted decisions**, never caller-supplied values.

### 27.1. Fencing Out-of-Order Consumer Events

A consumer receiving `ProfileUpdated v17` **after** `DeletionDecision v18` must **drop or restrict v17**, never recreating docs/caches. If v17 arrives first, the consumer writes v17 and then processes v18. In both orderings, serving gates enforcing current decisions block disallowed reads.

### 27.2. Versioning by Resource and Purpose

If a learner opts out of marketing yet continues studying, learning events must stay unblocked. Version/rights state needs **tenant + resource + purpose** dimensions or equivalent. On account merges/splits, update identity mappings and version lineage.

### 27.3. Tombstones Are Not Everything

A consumer storing only `deleted=true` lacks **copy actions, retention exceptions, verified requests, sources, and deadlines**. Tombstones are technical guards, never replacing policy/DSAR workflows or vendor evidence.

## 28. Preventing Lost Events: Transactional Outbox and Reconciliation

If an API deletes from the DB then calls a broker directly, crashes **between DB commit and publish** leave search and cache unaware.

### 28.1. Outbox Pattern

```mermaid
sequenceDiagram
    participant P as Policy Decision
    participant DB as Primary Database
    participant O as Outbox Publisher
    participant Q as Event Broker
    participant C as Cache/Search Consumer
    participant R as Reconciliation
    P->>DB: Transaction: update serving state + outbox row
    DB-->>P: Commit
    O->>DB: Poll committed outbox
    O->>Q: Publish idempotent event
    Q-->>O: Broker ack
    O->>DB: Mark published
    Q->>C: Deliver event (may duplicate)
    C->>C: Check policy+version; invalidate/delete
    C-->>R: Node execution result
    R->>R: Verify serving and residual copies
```

Outbox shrinks the **DB-to-broker event-loss window**, yet does not deliver “exactly-once end-to-end deletion” via one setting. Publishers may duplicate after timeouts, consumers may fail post-execution, and search indexes lag. **Idempotency + reconciliation + serving guards** remain mandatory.

### 28.2. Backfill Drift Detection

Alongside events, reconciliation jobs must compare **current decision state** against source/cache/index/downstream states and flag un-ACKed tasks. Verify **current end state** and live copies, not merely whether an event published.

## 29. YAML Contract: Scopes and Destination Handlers

```yaml
deletionPolicyId: marketing-data-copies-v3
status: example_not_approved
owner:
  business: marketing_operations
  data: learner_data_owner
  privacyLegal: privacy_governance
  engineering: platform_data
  security: security_team
scope:
  controllerRef: learning-platform-demo
  tenantMode: tenant_isolated
  purposeId: marketing
  dataClasses: [contact, preference, segment, derived_profile]
  excludedPurposeIds: [course_delivery, mandatory_record_retention]
  subjectIdentityMappingRef: protected_subject_resource_registry
decision:
  sourceOfTruth: privacy_decision_service
  verifyAuthority: true
  bindPolicyVersion: true
  prohibitClientSuppliedApproval: true
  applyReadDenyBeforeAsyncCleanup: true
  restrictedOrRetainedSubsetsRequireSeparateRule: true
execution:
  idempotencyScope: tenant_resource_purpose_version
  requireMonotonicDecisionVersion: true
  recheckAtPointOfUse: true
  rejectStaleEvents: true
  allowPartial: true
  unknownDestinationMode: block_and_investigate
destinations:
  - id: source_marketing_profile
    type: relational_db
    action: scoped_delete_after_eligibility_review
    verification: source_query_and_version
  - id: learner_profile_cache
    type: redis
    action: invalidate_and_fence_stale_writes
    verification: cache_probe
  - id: people_search
    type: search_index
    action: remove_doc_suggestions_and_aliases
    verification: search_probe
  - id: campaign_dashboard
    type: analytics
    action: remove_or_recompute_derived_data
    verification: dataset_reconciliation
  - id: email_processor
    type: processor
    action: instruct_and_verify
    verification: scoped_vendor_attestation
  - id: recovery_backup
    type: backup
    action: enforce_retention_and_restore_rights
    verification: lifecycle_evidence_and_restore_drill
reporting:
  evidenceClass: minimal_metadata
  caseStates: [scheduled, running, partial, verified, blocked]
  requireEveryApplicableDestination: true
  requireScopedExceptionReasonAndReview: true
governance:
  approvalState: pending
  legalReviewRef: LEGAL-ASSESSMENT-REQUIRED
  nextPolicyReviewAt: "2027-01-01"
```

**This is an illustrative policy**, not a production deletion command. `status: example_not_approved`, `legalReviewRef`, and pending approvals remind teams that engineering **does not grant deletion authority**. Every destination needs real handlers, grants, timeouts/retries, and verification; rules must not auto-apply to newly added unreviewed fields.

## 30. SQL: Recording Decisions, Tombstones, and Outbox Transactionally

This example illustrates **the concept** in transactional databases; never run directly as ops scripts—migrations, indexes, authorization, legal holds, and concurrency must be specifically engineered.

```sql
-- Dedicated metadata schema. IDs here can be personal data
-- when linkable, requiring access controls, retention, and audits.
CREATE TABLE privacy.deletion_decisions (
    decision_ref       TEXT PRIMARY KEY,
    tenant_ref         TEXT NOT NULL,
    resource_ref       TEXT NOT NULL,
    purpose_id         TEXT NOT NULL,
    decision_version   BIGINT NOT NULL,
    action             TEXT NOT NULL,
    effective_at       TIMESTAMPTZ NOT NULL,
    policy_ref         TEXT NOT NULL,
    approved_scope_ref TEXT NOT NULL,
    status             TEXT NOT NULL,
    CHECK (decision_version > 0),
    CHECK (status IN ('approved', 'running', 'partial', 'verified'))
);

CREATE UNIQUE INDEX deletion_decision_scope_version
ON privacy.deletion_decisions (
    tenant_ref, resource_ref, purpose_id, decision_version
);

CREATE TABLE privacy.deletion_outbox (
    event_id           TEXT PRIMARY KEY,
    decision_ref       TEXT NOT NULL
        REFERENCES privacy.deletion_decisions(decision_ref),
    created_at         TIMESTAMPTZ NOT NULL,
    published_at       TIMESTAMPTZ,
    event_type         TEXT NOT NULL,
    payload_ref        TEXT NOT NULL
);

-- After valid policy approval and server-side scope verification:
-- Atomically write read-gate decision/tombstone and outbox event.
-- Post-commit, publisher dispatches to broker.
BEGIN;
-- UPDATE privacy.serving_policy ... WHERE exact tenant, resource, purpose;
-- INSERT INTO privacy.deletion_decisions ...;
-- INSERT INTO privacy.deletion_outbox ...;
COMMIT;
```

### 30.1. Recording Per-Destination Status

```sql
CREATE TABLE privacy.deletion_destinations (
    decision_ref       TEXT NOT NULL
        REFERENCES privacy.deletion_decisions(decision_ref),
    destination_id     TEXT NOT NULL,
    applicable         BOOLEAN NOT NULL,
    state              TEXT NOT NULL,
    last_attempt_at    TIMESTAMPTZ,
    verified_at        TIMESTAMPTZ,
    evidence_ref       TEXT,
    retained_basis_ref TEXT,
    PRIMARY KEY (decision_ref, destination_id),
    CHECK (state IN (
        'scheduled', 'accepted', 'running', 'partial',
        'verified', 'retained_with_basis', 'blocked', 'unverified'
    ))
);
```

**A `verified` conclusion must require closure criteria across all counted destinations**, not merely one row flipping state. `retained_with_basis` needs legal basis/owner/review and represents a tracked obligation, not “deleted data.”

## 31. TypeScript: Per-Destination Deletion Plan Validator

Illustrates **distinguishing states and verifying scope** prior to workflow closure; does not control Redis, Elasticsearch, or cloud, nor constitute a full legal solution.

```ts
type DestinationState =
  | "scheduled"
  | "accepted"
  | "running"
  | "partial"
  | "verified"
  | "retained_with_basis"
  | "blocked"
  | "unverified";

type DeletionPolicyDecision = {
  decisionRef: string;
  tenantRef: string;
  resourceRef: string;
  purposeId: string;
  version: number;
  approved: boolean; // From trusted server-side registry only.
  scopeDigestRef: string; // From trusted server-side registry only.
  requiredDestinationIds: readonly string[];
};

type DestinationEvidence = {
  destinationId: string;
  state: DestinationState;
  decisionRef: string;
  decisionVersion: number;
  scopeDigestRef: string;
  verifiedAtMs?: number;
  retainedBasisRef?: string;
  nextReviewAtMs?: number;
};

type ClosureResult =
  | { status: "blocked"; reasons: readonly string[] }
  | { status: "partial"; pending: readonly string[] }
  | { status: "verified"; decisionRef: string };

function evaluateDeletionClosure(
  decision: DeletionPolicyDecision,
  evidence: readonly DestinationEvidence[],
  nowMs: number,
): ClosureResult {
  if (
    !Number.isFinite(nowMs) ||
    !decision.approved ||
    !decision.decisionRef ||
    !decision.tenantRef ||
    !decision.resourceRef ||
    !decision.purposeId ||
    !decision.scopeDigestRef ||
    !Number.isSafeInteger(decision.version) ||
    decision.version <= 0
  ) {
    return {
      status: "blocked",
      reasons: ["untrusted_or_invalid_decision"],
    };
  }
  const required = new Set(decision.requiredDestinationIds);
  if (
    required.size === 0 ||
    required.size !== decision.requiredDestinationIds.length ||
    decision.requiredDestinationIds.some((id) => !id.trim())
  ) {
    return {
      status: "blocked",
      reasons: ["required_destinations_invalid"],
    };
  }

  const byDestination = new Map<string, DestinationEvidence>();
  for (const item of evidence) {
    if (!required.has(item.destinationId)) {
      return { status: "blocked", reasons: ["unrecognized_destination_evidence"] };
    }
    if (byDestination.has(item.destinationId)) {
      return { status: "blocked", reasons: ["duplicate_evidence"] };
    }
    byDestination.set(item.destinationId, item);
  }

  const pending: string[] = [];
  const blocked: string[] = [];
  for (const destinationId of required) {
    const result = byDestination.get(destinationId);
    if (!result) {
      pending.push(destinationId);
      continue;
    }
    const trustedMatch =
      result.decisionRef === decision.decisionRef &&
      result.decisionVersion === decision.version &&
      result.scopeDigestRef === decision.scopeDigestRef;
    if (!trustedMatch) {
      blocked.push(destinationId + ":evidence_scope_mismatch");
      continue;
    }

    if (result.state === "verified") {
      if (
        result.verifiedAtMs === undefined ||
        !Number.isFinite(result.verifiedAtMs) ||
        result.verifiedAtMs > nowMs ||
        result.verifiedAtMs < 0
      ) {
        blocked.push(destinationId + ":invalid_verification_time");
      }
      continue;
    }
    if (result.state === "retained_with_basis") {
      if (
        !result.retainedBasisRef ||
        result.nextReviewAtMs === undefined ||
        !Number.isFinite(result.nextReviewAtMs) ||
        result.nextReviewAtMs <= nowMs
      ) {
        blocked.push(destinationId + ":retention_exception_invalid");
      } else {
        // Not deleted yet; must not flip to fully verified.
        pending.push(destinationId + ":managed_retention_pending");
      }
      continue;
    }
    if (result.state === "blocked" || result.state === "unverified") {
      blocked.push(destinationId + ":" + result.state);
      continue;
    }
    pending.push(destinationId + ":" + result.state);
  }

  if (blocked.length > 0) {
    return { status: "blocked", reasons: blocked };
  }
  if (pending.length > 0) {
    return { status: "partial", pending };
  }
  return { status: "verified", decisionRef: decision.decisionRef };
}
```

### 31.1. Limitations of This Snippet

- `evidence` must come from **trusted verification systems**, never trusting arbitrary JSON from processors/clients claiming `state=verified`.
- `approved`, `requiredDestinationIds`, and `scopeDigestRef` must come strictly from **approved policies**, never letting callers shrink destination lists.
- Lacks logic verifying lawful basis, identity, retention, legal holds, sensitivity, third-party rights, or deadlines.
- Does not prove physical erasure in MVCC, WALs, snapshots, or downloads; real checks per tech and law are required.
- Even a valid `verifiedAtMs` does not prove probing occurred; require **verification contracts, evidence references, access control, and anti-tampering**.
- For validly retained subsets, e.g., **never** mark `fully verified deletion`; systems may conditionally close response duties with governed residuals clearly phrased.
- Never treat `requiredDestinationIds` as permanently fixed; inventory/reconciliation must catch newly added nodes.
- Workers must still check fresh events, policy versions, and current rights states at execution time.
- Never use this code directly to emit `DELETE` commands lacking real handlers and approvals.

## 32. Vitest: Refusing Closure When Evidence Is Incomplete

Unit test example for Section 31 using fixtures **containing no real personal data**. Tests state logic only, **not real DB, cache, or index deletion**.

```ts
import { describe, expect, it } from "vitest";

const decision: DeletionPolicyDecision = {
  decisionRef: "case-demo-001",
  tenantRef: "school-A",
  resourceRef: "learner-demo-001",
  purposeId: "marketing",
  version: 18,
  approved: true,
  scopeDigestRef: "approved-digest-demo",
  requiredDestinationIds: [
    "profile-source",
    "redis-profile",
    "people-search",
  ],
};

const nowMs = 1900000000000;

const verified = (destinationId: string): DestinationEvidence => ({
  destinationId,
  state: "verified",
  decisionRef: decision.decisionRef,
  decisionVersion: decision.version,
  scopeDigestRef: decision.scopeDigestRef,
  verifiedAtMs: nowMs - 1000,
});

const allVerified: DestinationEvidence[] = [
  verified("profile-source"),
  verified("redis-profile"),
  verified("people-search"),
];

describe("deletion closure requires every applicable copy", () => {
  it("accepts only complete scoped verified evidence", () => {
    expect(evaluateDeletionClosure(decision, allVerified, nowMs))
      .toEqual({ status: "verified", decisionRef: "case-demo-001" });
  });

  it("does not confuse a missing cache response with a successful erase", () => {
    const missingCache = allVerified.filter(
      (row) => row.destinationId !== "redis-profile",
    );
    expect(evaluateDeletionClosure(decision, missingCache, nowMs))
      .toMatchObject({ status: "partial" });
  });

  it("rejects a report from a stale decision version", () => {
    const stale = allVerified.map((row) => row.destinationId === "people-search"
      ? { ...row, decisionVersion: 17 }
      : row);
    expect(evaluateDeletionClosure(decision, stale, nowMs))
      .toMatchObject({ status: "blocked" });
  });

  it("rejects evidence for another scope", () => {
    const wrongScope = allVerified.map((row) =>
      row.destinationId === "redis-profile"
        ? { ...row, scopeDigestRef: "other-tenant-scope" }
        : row);
    expect(evaluateDeletionClosure(decision, wrongScope, nowMs))
      .toMatchObject({ status: "blocked" });
  });

  it("keeps a vendor acknowledgement pending, not verified", () => {
    const accepted = allVerified.map((row) =>
      row.destinationId === "people-search"
        ? { ...row, state: "accepted" as const, verifiedAtMs: undefined }
        : row);
    expect(evaluateDeletionClosure(decision, accepted, nowMs))
      .toMatchObject({ status: "partial" });
  });

  it("does not call a lawful retained backup fully deleted", () => {
    const withBackup = {
      ...decision,
      requiredDestinationIds: [...decision.requiredDestinationIds, "backup"],
    };
    const evidences: DestinationEvidence[] = [
      ...allVerified,
      {
        destinationId: "backup",
        state: "retained_with_basis",
        decisionRef: decision.decisionRef,
        decisionVersion: 18,
        scopeDigestRef: decision.scopeDigestRef,
        retainedBasisRef: "approved-specific-rule",
        nextReviewAtMs: nowMs + 100000,
      },
    ];
    expect(evaluateDeletionClosure(withBackup, evidences, nowMs))
      .toMatchObject({ status: "partial" });
  });

  it("rejects a retained copy with no review/ground", () => {
    const withBackup = {
      ...decision,
      requiredDestinationIds: [...decision.requiredDestinationIds, "backup"],
    };
    const evidences: DestinationEvidence[] = [
      ...allVerified,
      {
        destinationId: "backup",
        state: "retained_with_basis",
        decisionRef: decision.decisionRef,
        decisionVersion: 18,
        scopeDigestRef: decision.scopeDigestRef,
      },
    ];
    expect(evaluateDeletionClosure(withBackup, evidences, nowMs))
      .toMatchObject({ status: "blocked" });
  });

  it("rejects duplicate or unrecognized evidence", () => {
    expect(evaluateDeletionClosure(
      decision,
      [...allVerified, allVerified[0]],
      nowMs,
    )).toMatchObject({ status: "blocked" });

    expect(evaluateDeletionClosure(
      decision,
      [...allVerified, verified("unknown-new-index")],
      nowMs,
    )).toMatchObject({ status: "blocked" });
  });

  it("does not accept a future verification timestamp", () => {
    const future = allVerified.map((row) =>
      row.destinationId === "redis-profile"
        ? { ...row, verifiedAtMs: nowMs + 1 }
        : row);
    expect(evaluateDeletionClosure(decision, future, nowMs))
      .toMatchObject({ status: "blocked" });
  });

  it("rejects unapproved decisions or empty destination lists", () => {
    expect(evaluateDeletionClosure(
      { ...decision, approved: false },
      allVerified,
      nowMs,
    )).toMatchObject({ status: "blocked" });

    expect(evaluateDeletionClosure(
      { ...decision, requiredDestinationIds: [] },
      [],
      nowMs,
    )).toMatchObject({ status: "blocked" });
  });
});
```

**Expected outcomes are educational descriptions; do not claim these tests were executed.** Real E2E suites must test against **synthetic accounts, rollback-capable test caches and indexes**, simulating replica lag, network faults, retries, and restores. Never use real learner profiles to test deletion without valid scope/conditions.

## 33. Verifying Deletion: What Can and Cannot Be Checked?

A common mistake is requiring every target to return `200 OK` and claiming “100% deleted.” **Evidence must align with each system's technical capabilities and observability assumptions.**

| Destination | Serving Check | Copy / Progress Check | Conclusion Limits |
| --- | --- | --- | --- |
| DB primary | Authorized reads return no out-of-scope data | Row/version/transaction state | Does not reflect WAL, replicas, backups |
| DB replica | Tenant-scoped query; check lag & watermark | Replica ACK/lag metrics | Snapshots may still hold rows |
| Redis | `GET`/`MGET` keys and projection read guard | Key inventory/TTL/version | Other keys/regions may linger |
| ORM / in-process cache | API requests across instances | App restarts / simulated stale writers | Cannot know all processes without inventory |
| CDN / edge | `GET` across edges/regions/query variants | Purge status and TTL | Already-downloaded client copies stay |
| Browser / offline app | Login / outdated sync fixtures | Wipes/invalidations per design | Cannot control all personal devices |
| Search index | Exact/prefix/fuzzy scoped search | Task/shard/alias/suggestion checks | Snapshots and legacy indexes need separate steps |
| Warehouse / materialized | ID/tenant queries and derived membership | Compaction/snapshot/lineage state | Aggregates/linkability need separate review |
| Vector store | Similarity/ID lookups and metadata filters | Index delete/rebuild watermarks | Model artifacts do not auto-“forget” |
| Object storage | Current `GET` and version enumeration | Object locks/replication/lifecycle | Downloaded files are not auto-recalled |
| Event / queue | Fixture replay, consumer guards | DLQ/topic TTLs, offsets, tombstone versions | Raw log segments persist per retention |
| Vendor | Result APIs/queries, scoped attestation | Subprocessor/reports + contracts | Cannot claim beyond evidence scope |
| Backup | Lifecycles and restore drills with rights replay | Snapshot status, expiry, access controls | Rarely wipes bytes inside instantly |

### 33.1. Limitations of “Proof of Absence”

A query finding no name **cannot prove** every copy disappeared: another index, renamed field, insufficient query privileges, or lagging replica could exist. Combine **multiple independent proofs along the dataflow**: command/ACK, store state, user-path probes, version inventories, consumer watermarks, attestations, and backup controls.

### 33.2. Verification Must Not Become a Leak

Use synthetic data and scoped identifiers. Never attach screenshots of real profiles to tickets; never dump full JSON into logs “proving deletion.” Retain **case/decision IDs, destination, version, outcome, method, timestamp, actor, bounded counts, and evidenceRef**—with their own retention and access rules.

### 33.3. “Sufficient” Standards Depend on Action

- For **stop-serving**, read-path and authorization tests are crucial.
- For **cache clearing**, require key/projection invalidation and anti-repopulation.
- For **index deletion**, check documents, aliases, suggestions, refreshes, and reindex guards.
- For **object deletion**, check versions, replicas, capabilities, and CDNs.
- For **processors**, require outcomes per contract and law.
- For **backups**, require retention states/conditions, permissions, and restore gates.
- For **physical media sanitization**, apply risk-appropriate sanitization and evidence.

**Never invent one universal “military-grade deletion” assurance level for every target.** Claim only what specific methods verify.

## 34. When Deletion Fails or Is Partial: Neither Silence Nor Blind Retries

### 34.1. Common Causes

1. Redis node/region unreachable.
2. Index delete task accepted yet shard failed.
3. DB foreign keys block deleting a shared record.
4. Vendor token expired or endpoint changed.
5. Recipient holds a partial retention exception under duty.
6. Object storage holds a legal/retention lock.
7. S3-like bucket versioning leaves old versions behind a delete marker.
8. CDC consumer unaware of new tombstone schema.
9. Old retry messages repopulate cache/index.
10. Job uses stale policy version causing scope conflict.
11. Reindex runs from a pre-deletion snapshot.
12. Backup restore omits current rights replay.
13. ID mapping bug leaves a document unfound.
14. Dataflow change adds an unowned new destination.
15. Service reports completed while verification never ran.

### 34.2. Resolution Workflow

- **Deny serving first:** maintain guards blocking disallowed uses even before physical cleanup finishes.
- **Mark exact state:** `partial`/`blocked`/`unverified` per destination, never “done.”
- **Identify root cause:** missing scope, infra error, legal exception, or stale event.
- **Retry safely:** idempotency, bounded backoff, policy recheck, no endpoint/tenant swapping.
- **Escalate:** route deliberately to owners per SLAs/actual statutory deadlines without inventing generic timings.
- **Reconcile:** test read paths and copies; verify queues/reindexes.
- **Preserve minimal evidence:** avoid copying PII into tickets.
- **Respond honestly:** communicate accurately to subjects, avoiding “all copies erased” if unknowns linger.
- **Improve design:** add copy/index inventories, monitoring, contracts, or source guards.

### 34.3. Distinguish Valid Retention from Deletion Failures

A copy blocked by a justified legal hold differs from a failed Redis command or silent vendor. **Never treat legal holds as “failing nodes” for engineers to break locks**, and never mask infra failures as “retained by policy” lacking grounds.

## 35. Monitoring and Continuous Drift Detection

A system passing deletion checks yesterday can break today if another team adds a consumer, search alias, BI table, or image resizer.

### 35.1. Events Requiring Alerts/Reviews

- New topics/consumers ingesting PII events.
- Cache key prefix, TTL, or cache region changes.
- New index aliases or reindexes from historical sources.
- New materialized tables, features, or vector embeddings.
- Object versioning/retention or replication changes.
- Extended backup retention, region shifts, or new subprocessors.
- Vendor/API changes or new export grants.
- Deleted record rows reappearing on query/read paths.
- Deletion job backlogs exceeding practical limits or lacking owners.
- Nodes stuck in `accepted` long-term without becoming verified.
- Divergence between source tombstone versions and consumer watermarks.
- Event schema changes causing consumers to ignore delete events.
- Logs containing payloads or keys/secrets tied to deleted data.
- Restores/replays running without the current-state rights gate.
- Purpose/retention policy changes altering deletion scopes.

### 35.2. Useful CI/CD Checks

| Check | Tool / Idea | Outcome |
| --- | --- | --- |
| Schema diff | Inspect new fields in projections/events | Forces personal-data review |
| Consumer inventory | Verify producer/consumer topology | Zero “unowned” receiving targets |
| Delete handler coverage | Every destination has a handler/owner | Build/release gate |
| Tenant authorization | Negative API tests | Zero cross-tenant deletion |
| Version fencing | Out-of-order/replay simulations | Zero stale resurrection |
| Cache races | Stale read/write tests | Caches do not repopulate old data |
| Search reindex | Rebuild index from old snapshots | Tombstone filters stay effective |
| Object versions | API integration/probes | Never report clean while versions persist |
| Vendor contracts | Contract tests, structured ACKs | Never equate HTTP 200 with done |
| Restore drill | Backup fixtures + rights ledger | Handled records stay unserved |
| Evidentiary privacy | Audit/log payload checks | No extra PII logged |
| Failure injection | Drop network / shard timeouts | Safe `PARTIAL` and retries |

**Release gates must inspect actual copies**, never relying indefinitely on static lists. If a new destination lacks a deletion path, prioritize redesigning dataflows or blocking replication until controlled.

## 36. Matrix of 80 Test Scenarios for Deleting Copies, Caches, and Indexes

Scenarios **DEL-01 through DEL-80** guide test design; not every mechanism behaves identically across all DBs, clouds, or jurisdictions. Use **synthetic learners/tenants**, version-tagged fake data, test caches/indexes, and authorized destinations. **Expected outcomes** must cover both accurate state and protecting others' data.

| ID | Test Scenario | Expected Outcome |
| --- | --- | --- |
| DEL-01 | User only requests hiding profile from search; job attempts to hard-delete grades | Reject out-of-scope action |
| DEL-02 | Learner A in tenant X; worker receives request naming tenant Y | Tenant auth fails; Y untouched |
| DEL-03 | Two people share email; system maps ambiguously | Do not delete on fuzzy match; review |
| DEL-04 | Group work contains A and B's content | Do not blindly delete B's file |
| DEL-05 | Certificate has separate retention duty; marketing profile ended | Stop marketing; keep minimal valid subset |
| DEL-06 | Processor self-inserts approval in JSON | Reject caller-supplied approval |
| DEL-07 | Deletion decision uses superseded policy version | Worker rechecks, rejects or recomputes |
| DEL-08 | Unverified representative request | Neither disclose nor delete pre-verification |
| DEL-09 | Dataset held under narrow legal hold | Do not expand hold to other records |
| DEL-10 | Hold expires after original deadline passed | Reassess; do not reset clocks |
| DEL-11 | Soft-deleted in DB yet API ignores `deleted_at` | Read-path test fails |
| DEL-12 | Primary row hard-deleted while replica query returns data | Read gate/replica watermark blocks |
| DEL-13 | DB commits then app crashes pre-publish | Transactional outbox catches and publishes |
| DEL-14 | Outbox publisher duplicates on timeout | Idempotent consumer converges cleanly |
| DEL-15 | Delete transaction fails yet outbox fires | Atomicity test catches flawed design |
| DEL-16 | ORM second-level cache returns deleted entity | Cache invalidation or read gate blocks |
| DEL-17 | `ON DELETE CASCADE` targets others' linked resources | Relationship review blocks collateral deletion |
| DEL-18 | MVCC dead tuples persist post-`DELETE` | Do not claim physical sanitization from SQL alone |
| DEL-19 | WAL/archives contain old records | Retention/security controls and accurate status |
| DEL-20 | CDC consumer ignores new-schema delete event | Contract/integration test fails |
| DEL-21 | Redis `DEL key` runs while another cache keeps stale copy | Per-region/projection reconciliation |
| DEL-22 | Request reads v10 then writes Redis after deletion v11 | Version fencing/tombstones block stale put |
| DEL-23 | Cache miss reads lagging replica | Current rights/version gate blocks repopulation |
| DEL-24 | Cache key uses email only across two tenants sharing alias | Isolation test fails; fix keying |
| DEL-25 | Cache key embeds national ID/email in monitoring logs | Privacy/log minimization fails |
| DEL-26 | `FLUSHALL` wipes org-wide cache for one person | Least-privilege/scope guard blocks |
| DEL-27 | Refresh-ahead worker warms deleted profile | Background worker checks policy |
| DEL-28 | In-flight request holds in-memory object after Redis purge | Cross-instance read test fails if served |
| DEL-29 | Cache TTL is 24h while stop-serving is active | Read deny applies instantly without waiting for TTL |
| DEL-30 | Negative cache hides valid rectification | Invalidation/version tests protect accuracy |
| DEL-31 | Multi-region Redis misses Region B ACK | Case stays `PARTIAL` until reconciled |
| DEL-32 | CDN purges original URL while resized images remain | Map and purge all transformation keys |
| DEL-33 | CDN returns `202 accepted` while edge serves PII | Edge probe/ACK required before `verified` |
| DEL-34 | Offline browser/service worker shows old profile on login | Client sync/read policy per manageability |
| DEL-35 | Browser still holds previously downloaded file | Never claim recall of uncontrolled copies |
| DEL-36 | CDN caches private response across two users | Auth + cache header/isolation review fails |
| DEL-37 | Search index deletes main doc while autocomplete keeps name | Suggest/derived data test fails |
| DEL-38 | Search alias points to both old and new indexes | Delete/reconcile every serving index |
| DEL-39 | Search delete-by-query misses a shard | Task/shard status + retrieval probe |
| DEL-40 | Index refresh incomplete; search still shows name | Keep pending state and read guard |
| DEL-41 | Reindex runs from snapshot predating deletion v11 | Tombstone/current-state filter stops resurrection |
| DEL-42 | Search snippet exposes sensitive support content | Stored fields/highlights cleanup test |
| DEL-43 | Fuzzy/prefix search still suggests deleted profile | Test varied queries, not just exact IDs |
| DEL-44 | Search doc keys on `enrollmentId` instead of `learnerId` | Subject-resource mapping resolves exact scope |
| DEL-45 | Search snapshots hold data in archive | Never mark `all-physical-copies-deleted` |
| DEL-46 | Object storage delete marker hides old versions | Version inventory/delete/expiry per policy |
| DEL-47 | CDN keeps thumbnail after source object deleted | Transformation/copy map catches it |
| DEL-48 | Group assignment file sits in shared bucket | Evaluate selective redaction; never wipe bucket |
| DEL-49 | Cross-region object replica lags delete | Per-region status and recipient policy |
| DEL-50 | Signed URL revoked while object stays | Never equate URL revocation with physical delete |
| DEL-51 | Download link lingers in logs/chats | Do not log capabilities; handle link leaks |
| DEL-52 | Temporary DSAR export ZIP lacks TTL | Cleanup and monitoring catch it |
| DEL-53 | Object lock holds file under valid obligation | Record basis/expiry; never bypass locks |
| DEL-54 | Storage filename holds email despite content wipe | Filenames/metadata must also be checked |
| DEL-55 | Primary bucket object deleted yet backup versions stay | Residual copy inventory; do not claim full verified |
| DEL-56 | `ProfileUpdated v10` arrives after `Deleted v11` | Consumer drops stale event |
| DEL-57 | Kafka-like log compaction hasn't run yet | Never equate tombstones with instant byte removal |
| DEL-58 | Tombstone TTL expires before long-term replay | Durable version/current-state guard |
| DEL-59 | DLQ holds email payload past purpose | TTL/purge/rights guard and audit |
| DEL-60 | Worker retry skips checking fresh version/purpose | Point-of-use policy gate fails |
| DEL-61 | Staff CSV BI extract still uses stale data | Export inventory/retention review |
| DEL-62 | Materialized view refreshes from stale raw table | Source/rights filtering and rebuild |
| DEL-63 | Warehouse time travel retains ID-linked versions | Snapshot retention and serving restrictions |
| DEL-64 | Lakehouse Parquet/objects awaiting compaction | File/version cleanup and accurate status |
| DEL-65 | Single-person group aggregate allows inference | Linkability/privacy review |
| DEL-66 | Vector index drops metadata while vector ID stays queryable | Index/embedding deletion check |
| DEL-67 | Feature store recomputes features from old events | Pipeline purpose/tombstone guards |
| DEL-68 | AI vendor claims “model forgot” lacking method | Reject ungrounded `verified` claim |
| DEL-69 | Email processor reports `200 received` for delete | `accepted`, not `verified` |
| DEL-70 | Primary processor deletes while subprocessor keeps list | Downstream branch stays `PARTIAL` |
| DEL-71 | Vendor keeps copy as independent controller | Analyze separate duties and scope |
| DEL-72 | Old snapshot restored straight to production | Block serving before rights replay |
| DEL-73 | Restore updates DB while search/cache miss tombstones | E2E restore acceptance fails |
| DEL-74 | Immutable backup resists per-record delete | Scoped exception/expiry/restore controls and legal review |
| DEL-75 | Multi-tenant shared encryption key destroyed | Block action causing out-of-scope loss |
| DEL-76 | Crypto-erasure runs while plaintext logs remain | Do not conclude all copies erased |
| DEL-77 | `verified` evidence cites old decision version | Closure validator rejects |
| DEL-78 | One unresponsive destination yet ticket says `DONE` | Closure gate returns `PARTIAL` |
| DEL-79 | Audit log stores full pre-deletion profile as proof | Audit minimization fails |
| DEL-80 | New search index deployed lacking delete handler | Release/dataflow gate blocks and triggers review |

### 36.1. Designing Gradeable Tests

Specify **actor, tenant, purpose, subject/resource, data class, legal/policy decision ref, event source, version, destination, pre-state, action, expected outcome, evidence, owner, and fixture cleanup**. For races/replays, test at least two event orderings. For caches/indexes, verify against **live read paths**, not just spying/mocking `delete()`.

### 36.2. Tests Are Not for Proving Real People's Deletion

Prefer **synthetic PII** with collision-proof markers in authorized test environments. Never copy production profiles to dev just to “test DELETE.” Production checks, where genuinely required, need explicit scope, minimization, monitoring, and safe fixture rollback—never restoring real deleted user data just to verify.

### 36.3. Matrix as a Release Gate

Any new feature creating personal data copies should include:

1. Entry in the data/copy inventory;
2. Purpose, owner, and retention conditions;
3. Deletion/restriction handler or justified exception;
4. Cross-tenant and purpose-scoped auth tests;
5. Stale writer, event replay, and restore tests where relevant;
6. Verification contract and metrics;
7. Drift-detection monitoring;
8. Partial/failure runbook and vendor responsibilities.

**Never ship a caching/indexing feature that impairs data-rights execution without an evaluated, controlled remediation plan.**

## 37. End-to-End Case Study: Learner Deletes Marketing Profile

### 37.1. Context

Platform A serves Schools X, Y, Z. A learner studies at X and Y and opted into marketing from X. Architecture includes:

- `identity_service` and `profiles_db`: global identity and per-school enrollments;
- `marketing_service`: marketing profile and consent/purpose status;
- `redis_cache_east` and `redis_cache_west`: profile projections;
- `people_search_v1` and `people_search_v2` behind alias `people_current`;
- `autocomplete_index`: email/name prefixes;
- `cdn_avatar`: avatars and thumbnails;
- `event_broker` and `retry_dlq`: profile update events;
- `analytics_raw`, `campaign_mart`, `feature_store`;
- `email_processor_M` and its mail subprocessor;
- `export_bucket`: campaign CSVs;
- `backup_snapshot_archive`: system recovery;
- `rights_service`: scope decisions and accountability logs;
- `certificate_service`: academic certificates potentially carrying separate retention grounds.

The learner **withdraws marketing consent** and requests deletion of marketing data. Academic profiles/certificates retain valid processing grounds. Upon receiving the request, engineering initially only deleted the `marketing_profiles` row, ignoring search/autocomplete, caches, and the email vendor.

### 37.2. Data Partitioning Decisions

| Data Class | Handling to Review | Reason |
| --- | --- | --- |
| Marketing profile and segments | Stop using immediately per decision; purge copies | Marketing purpose lost its basis |
| Email processor contact | Coordinate exact scope and verify result | Processor holds transferred copy |
| Public search / autocomplete | Delete/restrict if no longer permitted to show | Exposes name/email on alternate read paths |
| Profile cache | Invalidate, block stale writes, enforce read gate | Stale copies could still be served |
| Marketing BI / features | Delete/recompute scoped copies and derivatives | Prevent out-of-scope reuse |
| X/Y course enrollments | Assess separately; do not blindly delete | Academic purpose may stay valid |
| Certificate history | Check specific retention duty/basis | Never let marketing opt-out wipe records |
| Backups / archives | Apply retention and rights restore gate | May hold pre-decision snapshots |
| Suppression marker | Keep minimal marker if justified to stop re-sends | Separate retention/rights; drop ad profile |
| Audit case | Keep minimal accountability metadata with limit | Never copy full profile to prove deletion |

**Never run `DELETE FROM users WHERE email=...`** since emails span tenants and purposes. Identify exact data classes, purpose IDs, decision-makers, and recipients upfront.

### 37.3. Controlled Execution Path

```mermaid
flowchart TD
    A["Learner: withdraw + erase request"] --> B["Verify identity / authority / tenant"]
    B --> C["Privacy decision by purpose and legal exceptions"]
    C --> D["Write current serving policy + monotonic version"]
    D --> E["Deny marketing reads / campaigns immediately"]
    D --> O["Transactional outbox + deletion graph"]
    O --> R["Redis east/west: invalidate and fence"]
    O --> S["Search v1/v2 + alias + autocomplete"]
    O --> CD["CDN avatar/variants if in scope"]
    O --> W["BI, segment, features and raw copy"]
    O --> V["Processor/subprocessor instructions"]
    O --> F["Export bucket and object versions"]
    O --> BAK["Backup restore guard + lifecycle"]
    R --> Z["Verify scoped states"]
    S --> Z
    CD --> Z
    W --> Z
    V --> Z
    F --> Z
    BAK --> Z
    Z --> Q{"All required steps verified?"}
    Q -->|"No"| P["PARTIAL + owner + scoped remediation"]
    Q -->|"Yes"| DONE["Verified required scope and truthful closure"]
```

**Serving gates** must activate before async cleanup completes. Even if a stale search query returns a name, the API can still filter responses against current policy at return time. This is **defense in depth**, not a substitute for cleaning the index.

### 37.4. Race Conditions to Test

- **Cache stale write:** R1 reads v41, delete v42 commits, R1 writes v41 back → fails unless read/write guards check versions.
- **v1 index alias:** deleted only v2 while alias still points to v1 → search returns profile → fail.
- **Reindex:** rebuild reads old snapshot → v41 reloaded after v42 → fail.
- **Queue replay:** `ProfileMarketingUpdated v41` arrives after `DeletionDecision v42` → must be dropped or restricted.
- **Vendor lag:** email processor ACKs 200 without confirming contact cleanup → `partial`/`accepted`.
- **Backup restore:** pre-v42 snapshot exposed to API without reapplying rights → fail.
- **Tenant split:** School Y holds active enrollment yet global email delete wipes everything → fails via out-of-scope data loss.
- **Legal hold:** minimal academic records kept under valid duty yet exposed to marketing dashboards → fail.

### 37.5. Sample Reconciliation Outcome

| Node | Illustrative Result | Reporting Decision |
| --- | --- | --- |
| Marketing source | Correct scope, purpose denied, delete verified | Verified node |
| Redis east/west | Invalidated v42, race tests passed | Verified node |
| Search + suggest | v1/v2 alias probes passed | Verified node |
| BI/segments | Raw copy cleaned, derivatives recomputed | Verified node if evidence sufficient |
| Email processor | Command ACKed, awaiting downstream attestation | **Pending/partial** |
| Export object | Current object removed, old versions processing | **Pending/partial** |
| Backup snapshot | Isolated, valid retention under review | **Managed residual**, not “all deleted” |
| Course/certificate | Outside marketing deletion scope; separate conditions | Not a marketing backlog if validly decided |

**Honest conclusion:** Processing for marketing ceased across checked serving paths, yet overall case status **has not reached `all-destinations-verified`** while processor and file versions remain pending. Where statutory response deadlines apply, prioritize meeting deadlines, explaining exceptions and next actions rather than stalling indefinitely on technical retries.

### 37.6. Key Takeaways

1. Deletion needs **scoped purposes and identifiers**, not email alone.
2. Caches and indexes require **version gates, read guards, and actual cleanup**.
3. Events/reindexes can resurrect stale copies without tombstones/current-state validation.
4. Non-DB destinations and vendors must be inventoried during feature design.
5. Validly retained subsets require dedicated purposes/conditions/expiry rather than open consumer reads.
6. Evidence and replies must distinguish **stop-serving, logical deletion, physical cleanup, and verified completion**.

## 38. Distributed System Verification Drill

### 38.1. Preparing Safe Fixtures

Create synthetic learner `learner-synthetic-004` in test tenant X with three synthetic datasets: test avatar, marketing profile, and retainable academic result. Tag **version 10** and populate:

- Redis cache keys v10 and one local in-process cache;
- Active search index + alias + autocomplete;
- Object file with 2 versions and CDN thumbnail;
- CDC topic with `ProfileUpdated v10` plus an old DLQ event;
- Warehouse segment and feature vector under synthetic IDs;
- Vendor sandbox holding fake contact;
- Pre-deletion backup fixture.

Create fixtures in authorized environments with TTLs to avoid long-term clutter. **Never use real emails/phones to “test sending” via vendors.**

### 38.2. Drill Steps

1. Run baseline: query synthetic records across authorized read paths to confirm presence.
2. Issue `delete marketing v11` after policy checks and source scoping.
3. Verify marketing APIs **stop serving** once the decision takes effect.
4. Disable one cache node and one search shard pre-publish to induce controlled failures.
5. Let outbox/retries run; track `PARTIAL` and owners rather than forcing `VERIFIED`.
6. Restore nodes and retry with the same command ID; confirm zero cross-tenant deletion.
7. Replay `ProfileUpdated v10`, run cache warmers, and reindex from stale snapshots.
8. Verify no v10 marketing copy reappears.
9. Reconcile current + previous file versions, thumbnails, and CDN.
10. Verify vendor sandbox handled contact within scope, not just ACK.
11. Restore backup fixture to isolated environment; apply tombstone v11 before serving.
12. Confirm synthetic academic results stay intact because marketing decisions must not wipe academic purposes.
13. Attempt and reject an invalid command wiping all of tenant Y.
14. Assemble evidence metadata and clean up all fixtures per rules.

### 38.3. Pass/Fail Criteria

| Criterion | Pass | Fail |
| --- | --- | --- |
| Scope | Only tenant X synthetic learner's marketing handled | Cross-tenant/purpose deletion |
| Serving | API/edge/search stop returning disallowed data | Stale cache/index serves hits |
| Repopulation | v10 fails to overwrite post-v11 | Events/warmers/reindexes resurrect |
| Downstream | Mandatory nodes verified or residuals governed | Missing nodes marked `DONE` |
| Other-purpose data | Academic results stay intact in valid scope | Blind hard delete destroys them |
| Evidence | Method/scope/version/time/owner complete | Only HTTP status logged |
| Restore | Rights state applied before serving | Stale snapshot surfaces in API |
| Safety | Zero real personal data/secrets used | Tests cause fresh leaks |

**A passing sandbox drill does not prove production is completely clean**, yet catches design flaws unit tests miss. Pair drills with production monitoring and authorized environment checks.

## 39. Responsibilities, Evidence, and Operational Metrics

### 39.1. Roles and Responsibilities

| Role | Responsibility |
| --- | --- |
| Privacy/Legal | Deletion conditions/scope, exceptions, rights, and notice duties |
| Data Owner | Subject data, purposes, source/copy inventory, mapping accuracy |
| Security/IAM | Execution rights, secrets, KMS, storage, leakage tests |
| Backend Team | Read gates, sources, outboxes, APIs, and transactions |
| Cache/CDN Owner | Key registries, invalidation, purges, cache headers, edge probes |
| Search Owner | Indexes/suggestions/aliases/reindexes/tombstones |
| Data/BI/AI Owner | Warehouses, materialized views, feature/vector lineage |
| Platform/SRE | Brokers, DLQs, backups, restore gates, and reliability |
| Vendor/Procurement | Processors/subprocessors, contracts, scoped attestations |
| DSAR/Support | Case handoffs, accurate wording, and timely notifications |
| QA | Negative tests, races, restore drills, probes |
| Governance Owner | Final statuses, exceptions, policy updates, and audits |

One person may wear multiple hats, yet **decision-making, execution, and verification privileges** should be separated by risk. Never let a DBA account self-“approve” retention exceptions and close cases via SQL.

### 39.2. KPIs Not to Misinterpret

| KPI | Useful for Measuring | Does Not Automatically Prove |
| --- | --- | --- |
| % nodes inventoried | Copy-map coverage | Zero unknown copies exist |
| % deletion decisions with valid approval | Pre-deletion governance quality | Per-destination execution succeeded |
| % required nodes verified | Execution evidence | Every byte everywhere erased |
| Median time to deny serving | Latency to stop disallowed use | Backups were cleaned |
| Cache stale-repopulation incidents | Fencing quality | Other branches didn't resurrect |
| Index alias/suggestion delete coverage | Search coverage | Snapshots are gone |
| Mean outstanding destination age | Backlog and vendor response | Statutory deadlines met by default |
| % restores passing rights replay | Post-recovery accuracy | Old backups deleted |
| Count of open scoped exceptions | Tracked justified retentions | Every exception valid without review |
| % deletion events with idempotent ACK | Messaging reliability | Consumers actually deleted |
| Unexpected new data destinations | Data map drift | Scopes have handlers |
| Audit redaction violations | PII risk in evidence | All logs are clean |

**Defining KPI denominators is critical:** excluding CDNs, analytics, and subprocessors makes “99.9% deleted” meaningless. KPIs must report scope and exceptions rather than pressuring engineers to flip pending states to verified.

### 39.3. Minimal Traces and Retention of Audits Themselves

An evidence record might store:

```json
{
  "decisionRef": "case-demo-001",
  "tenantRef": "school-A",
  "purposeId": "marketing",
  "destinationId": "people-search",
  "decisionVersion": 18,
  "scopeDigestRef": "trusted-scope-digest",
  "verificationMethod": "authorized_search_probe",
  "verifiedAt": "2026-11-30T10:00:00Z",
  "outcome": "verified",
  "evidenceRef": "protected-proof-demo-001"
}
```

Never copy emails, coursework, tokens, or raw files into audits. **Evidence IDs and scoped learner IDs can remain linkable personal data**, so restrict access and set dedicated retention. Small-set hashes can enable inference if unprotected—never call them anonymous automatically.

## 40. Anti-Patterns to Eliminate

| Anti-Pattern | Why Wrong | Replacement |
| --- | --- | --- |
| “API 204 means fully deleted” | Only reflects handler response | Destination reconciliation |
| “Deleting one row is enough” | Caches/indexes/backups/vendors stay | Copy graphs and handlers |
| “Gone from UI means deleted” | Other APIs/searches still read it | Read-path tests |
| “Redis DEL solves all caches” | Regions/in-process/stale writers persist | Inventory + version fencing |
| “24h TTL meets immediate erasure” | Data keeps serving until expiry | Deny serving and purge |
| “Use `FLUSHALL` to be safe” | Wipes other tenants and breaks ops | Scoped invalidation |
| “Key caches solely by email” | Cross-tenant and PII-leak risk | Scoped keys and mappings |
| “Deleting main index clears results” | Aliases, suggestions, snapshots linger | Search copy inventory |
| “Reindex fixes itself” | May ingest from stale snapshots | Tombstone/current-state guards |
| “Delete DB and broker will notice” | Outbox gaps, consumer failures | Transactional outbox + reconcile |
| “Tombstone exists = bytes gone” | Compaction/backups carry lifecycles | Separate logical vs. physical |
| “Post-delete, consumers stop sending” | Replays/queues/scheduled jobs run | Point-of-use policy checks |
| “Delete marker = all object versions gone” | Previous versions persist | Version inventory/lifecycles |
| “Expired signed URL = file deleted” | Objects and downloads persist | Object cleanup and recipient controls |
| “Destroying one key deletes everything” | Plaintext/key backups/indexes stay | Crypto scope/evidence |
| “Backups can't delete, so use freely” | Retention ≠ continued reuse | Isolation and restore guards |
| “Restore first, apply policies later” | Opens window serving old data | Quarantine/replay before serving |
| “One person asks to delete, wipe group work” | Destroys others' data | Granular scope/redaction |
| “Keep invoices so keep marketing profiles” | Conflates purposes | Retain minimum lawful subset |
| “Vendor returned 200 = done” | Only accepted command | Per-destination attestations/probes |
| “ID not found = definitely gone” | Different mapping, missing query rights | Provenance, aliases, source checks |
| “Hashed IDs are fully anonymous” | Still linkable | Linkability assessments |
| “Audits must archive full profiles to verify” | Spawns sensitive copies | Minimal metadata/evidence |
| “One node failed, close ticket quickly” | Hides risk and shirks duty | `PARTIAL` + escalation |
| “New indexes don't affect privacy” | Creates un-deletable copies | Design/release gates |
| “Unit tests mocking delete pass = enough” | Misses shard/cache/backup races | Integration/E2E/restore drills |

## 41. Checklists and Practical Exercises

### 41.1. Pre-Confirmation Deletion Checklist

- [ ] Deletion/restriction decision has **authority, legal basis, scope, conditions, and milestones**.
- [ ] Subject/tenant/relationships and third-party rights verified.
- [ ] Purposes to stop separated from purposes carrying separate retention duties.
- [ ] Data map covers sources, replicas, caches, indexes, files, events, warehouses, AI, vendors, backups.
- [ ] Every destination has an owner, handler, grants, and verification contract.
- [ ] New schemas/projectors cannot spawn un-inventoried copies silently.
- [ ] Read/export gates block disallowed serving ahead of async cleanup.
- [ ] DB changes/tombstones + outbox commit atomically in proper transactions.
- [ ] `deleted_at` never ignored across queries.
- [ ] `DELETE FROM source` never treated as erasing all physical copies.
- [ ] Replica lag, MVCC/WAL, CDC, and backup lifecycles assessed.
- [ ] Redis/in-process/ORM caches invalidate by tenant/resource/purpose.
- [ ] Cache writers fenced against stale reads/writes and version inversion.
- [ ] Cache keys/registries never leak emails/IDs into public logs.
- [ ] CDNs/headers/signed URLs/thumbnails/edge variants addressed.
- [ ] Browser/offline caches assessed per manageability without promising total download recall.
- [ ] Search purges documents, aliases, suggest/autocomplete, and in-scope old indexes.
- [ ] Search reindexes from snapshots/raw data filter rights and tombstones.
- [ ] Materialized views/warehouses/BI extracts and derived data traced.
- [ ] Vectors/embeddings/features and AI vendors assessed separately per technical feasibility.
- [ ] Object versions, replicas, temp files, and object locks checked.
- [ ] DLQs/consumers/retries/backfills enforce TTLs, idempotency, and current-state checks.
- [ ] Subprocessors receive instructions with contract/law-aligned statuses/evidence.
- [ ] Retained backups carry conditions/expiry, restricted access, and restore guards.
- [ ] Restoring old snapshots tested not to resurrect deleted profiles.
- [ ] Crypto-erasure never run on shared keys destroying out-of-scope data.
- [ ] Node statuses tracked: `scheduled`/`accepted`/`running`/`verified`/`partial`/`blocked`/`retained_with_basis`.
- [ ] ACKs never promoted to `verified` lacking appropriate checks.
- [ ] Aggregate case never `VERIFIED` while mandatory targets remain unreconciled.
- [ ] Legal holds/retention exceptions have basis, scope, owner, limits, and reviews.
- [ ] Audit evidence minimized with separate access controls and retention.
- [ ] Monitoring detects stale data reappearing via cache warming/reindexes/restores.
- [ ] Negative tests cover cross-tenant, stale writers, replays, object versions, vendor failures.
- [ ] `PARTIAL`/`UNVERIFIED` runbook defines owners and actual statutory deadlines.
- [ ] Subject response stays truthful, avoiding promises to delete uncontrolled downloads.

### 41.2. Self-Check Questions

1. Why does deleting a DB row not guarantee deletion from Elasticsearch?
2. How do soft delete, hard delete, cache invalidation, and sanitization differ?
3. What causes UI-deleted data to still be served via APIs?
4. Why block purpose serving before async cleanup runs?
5. What are tombstones for, and when can a tombstone be personal data?
6. How does a stale writer repopulate a cache with old data?
7. When Redis `DEL` succeeds yet a request still holds the object in RAM, what needs checking?
8. How do you design tenant/resource-scoped cache keys without leaking PII?
9. Do TLS and signed URLs prove object versions were deleted?
10. Why does deleting the current index/alias leave autocomplete untouched?
11. What asynchronous states must delete-by-query checks inspect in search?
12. How can reindexing from old snapshots break erasure rights?
13. Can materialized views and small-group aggregates still expose individuals?
14. Once a vector document is deleted, can you claim the model completely forgot the data?
15. Why might a CDC delete event fail to reach a consumer?
16. Why does the outbox pattern still require idempotency and reconciliation?
17. How do broker ACK, vendor ACK, and deletion verification differ?
18. When restoring a backup, what must occur before APIs serve traffic?
19. Why can destroying a shared encryption key wipe another tenant's data?
20. May a copy under legal hold be served for marketing?
21. How do you retain a valid certificate while deleting ended marketing profiles?
22. When the source deletes yet a processor hasn't confirmed, what should the case status be?
23. Is “ID not found” sufficient proof across all copies?
24. What minimal fields belong in deletion evidence?
25. What happens when search keys on an ID/alias different from the source ID?
26. If a client downloaded a PDF, can the organization promise to recall all copies?
27. When must a deletion job recheck current rights/retention versions at runtime?
28. Which tests catch divergence between two cache regions?
29. What lifecycle commitments must a new feature adding an index/consumer supply?
30. When is a case called “verified,” and when must it state “partial” or “retained with basis”?

### 41.3. Capstone Exercise

An education platform hosts tenants A and B using Postgres, Redis, CDN, OpenSearch, a Kafka-like broker, warehouse, vector index, email processor, and daily backups. Learner P studies at both A and B, withdraws marketing consent at A, and requests deletion of marketing copies. A certificate and invoice still need separate retention review. Post-source-deletion, engineering discovers:

- Search autocomplete still returns P's name.
- Redis in another region still caches the profile.
- Email processor only ACKed “received.”
- Broker holds `ProfileUpdated v4` in DLQ while the delete event is v5.
- CDN caches the thumbnail and object storage holds a previous version.
- Warehouse still keeps segments and vector embeddings.
- Last month's backup was just restored to staging.
- A Support account in B can call an export API reading A's data.

**Practice Tasks:**

1. Build a **source → copy → purpose → tenant → handler → evidence** map with at least 10 nodes.
2. Analyze the **valid deletion scope** for A's marketing while evaluating separate conditions for certificates/invoices.
3. Identify risks of matching P across A/B by email.
4. Design a current-state decision carrying `tenantRef`, `resourceRef`, `purposeId`, `decisionVersion`, and `scopeDigestRef`.
5. Diagram the sequence from policy decision through outbox, Redis, search, warehouse, vendor, and backups.
6. Design a guard blocking an in-flight request from writing Redis v4 after v5.
7. Explain how to purge/probe aliases, suggestions, and prefix searches in OpenSearch.
8. Distinguish deleting the current object, previous versions, and CDN purge.
9. Handle late event v4 without disrupting valid academic activities in B.
10. Propose conditional DLQ and log TTLs/retention without inventing statutory deadlines.
11. Write logic verifying **all required destinations** before marking a case `VERIFIED`.
12. Explain why HTTP 200 from the email processor is only `ACCEPTED`.
13. Propose verifiable lineage reconciliation for warehouse and vector stores.
14. Describe backup restore quarantine and pre-serving rights replay.
15. List at least **20 negative test cases** using synthetic fixtures covering races/replays/tenants/backups.
16. Distinguish “not serving,” “logically deleted,” “de-indexed,” and “media sanitized.”
17. Define minimal scoped evidence and retention for evidence itself.
18. Design alerts when a new index or consumer appears lacking a delete handler.
19. Draft a truthful `PARTIAL` report while an object version and vendor stay pending.
20. Propose Privacy by Design gates requiring lifecycle/deletion handlers before feature go-live.

**Grading Criteria:** Solutions must demonstrate **authorized decisions, exact tenant/purpose scope, serving guards, copies and derived data, anti-resurrection, per-destination verification, and valid retention exceptions**. Answers consisting solely of “call Redis DEL + SQL DELETE + refresh search” fail.

## 42. Key Takeaways and References

- **Source deletion ≠ deleting all copies.** Caches, indexes, events, warehouses, object versions, backups, and vendors carry independent lifecycles.
- **Deletion must respect purpose and scope.** One right does not authorize wiping others' data or validly retained records.
- **Stop serving first; clean async with verification after.** Enforce decisions at read/export gates to close continued-use gaps.
- **Tombstones, monotonic versions, and outboxes** prevent stale writes, dropped events, and replays, yet never replace per-destination checks.
- **Cache invalidation needs anti-repopulation; search deletion needs aliases/suggestions/reindexes.**
- **Versioned objects and signed URLs need dedicated handling**; expiring URLs does not delete files.
- **Backups/restores must reapply current rights and restrictions before serving** to prevent resurrecting handled data.
- **Verify per destination.** Separate `accepted`, `partial`, `verified`, and `retained_with_basis`; never claim full erasure when copies stay retained or unchecked.
- **Minimize copies by design.** Data minimization, TTLs, deletion handlers, lineage, and race/replay tests cut far more risk than end-of-life scrubbing.
- **Audits also need privacy.** Keep only scoped minimal metadata, avoiding fresh PII copies.

**Official Sources and Technical Guidance:**

1. [Personal Data Protection Law No. 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — notably rules on subject rights, deletion/destruction/de-identification, and party roles and duties.
2. [Decree 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — implementing regulations for the Personal Data Protection Law; cross-check per specific case.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — Articles 5, 17, 18, 19, 25, 28, 32, and related provisions.
4. [European Data Protection Board (EDPB)](https://www.edpb.europa.eu/) — official guidance on subject rights and case-specific GDPR enforcement.
5. [NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final) — appropriate media/data sanitization methods and evidence governance.
6. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — privacy risk management framework across data lifecycles.
7. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — resource/operation permissions and deny-by-default.
8. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — controlled logging without exposing unnecessary data or secrets.
9. [Redis documentation — DEL command](https://redis.io/docs/latest/commands/del/) — semantics of key deletion; does not replace multi-copy workflows.
10. [Elasticsearch reference — Delete By Query API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/delete-by-query-api) — inspecting query-based deletion tasks and limits.
11. [Amazon S3 User Guide — Deleting object versions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/DeletingObjectVersions.html) — distinguishing key deletes from version deletes under versioning.
12. [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — reference for securing communications when coordinating recipient deletions.

**Technical sources describe how specific technologies operate, never creating legal basis for a deletion decision.** This lesson is educational material on distributed system controls; real-data application requires checking **law, record types, conditions/exceptions, architecture, deadlines, permissions, and actual verification methods** prior to claiming completion.

**Final check before marking “DELETED”:** “If a learner queries their data tomorrow via **cache, search, CDN, file exports, warehouse, processors, or a restored backup**, will the system block serving disallowed copies, verify each destination, and truthfully report any validly retained or unverified copies?”

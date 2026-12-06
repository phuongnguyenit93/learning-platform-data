# Lifecycle-Based Data Deletion and Verification of Related Copies

In the **Data Safety** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, deleting data does not end at `DELETE FROM ...`. A customer profile may disappear from SQL query results while matching data still persists in read replicas, caches, search indexes, analytics warehouses, message queues, object storage, logs, snapshots, or disaster-recovery backups. Without knowing where those copies live and when they are processed, a Java application cannot make a verifiable deletion claim.

This lesson covers designing **data lifecycles, retention policies, multi-system deletion workflows, and verification evidence**. The focus is establishing clear persistence boundaries for Java: which DB is the source of truth, which transaction guards the deletion request state, which copies must be updated or purged, and how to prevent deleted data from resurrecting after retries, replays, or restores.

> **Core principle:** "No longer visible via the API", "logically deleted record", "processed by downstream systems", and "zero recoverable bits remaining across all copies" are **different assurance levels**. Claim only the level supported by your architecture, operational workflows, and actual evidence.

## 1. Data Deletion Is Part of a Lifecycle, Not a Single Button

A data object typically moves through these states or phases:

```mermaid
flowchart LR
    A["Collect / create"] --> B["Use for approved purpose"]
    B --> C["Read-only / restricted use"]
    C --> D["Eligible for deletion"]
    D --> E["Block access and new writes"]
    E --> F["Delete at source and copies"]
    F --> G["Verify and keep minimal evidence"]
    G --> H["Completed per policy"]
    D --> I["Justified pause: retention / legal hold"]
    I --> D
```

This diagram is **an illustrative model**. Real systems can enforce distinct retention periods per data category, valid deletion holds, or anonymization workflows instead of hard deletion, depending on purpose and applicable obligations.

### 1.1. Distinguishing Actions Commonly Grouped Under "Delete"

| Action | What changes | What is **not** guaranteed |
| --- | --- | --- |
| **Hide from UI** | API/UI stops displaying the object | Full data can still reside in DB and downstream systems |
| **Soft delete** | Sets `deleted_at`, `status=DELETED` | Sensitive contents remain in rows, indexes, and backups |
| **DB hard delete** | Logically removes row from normal queries | Old bytes may persist in MVCC pages, WAL, backups, snapshots |
| **Anonymization** | Alters data so individuals can no longer be linked using suitable methods | Fails if mapping tables, decryption keys, or linkability remain |
| **Pseudonymization** | Replaces direct identifiers with stand-in codes | Still re-identifiable; usually still protected as personal data |
| **TTL/expiration** | Schedules when copies expire or get swept | Not necessarily immediate; many systems sweep asynchronously |
| **Crypto-erasure** | Renders ciphertext undecryptable by properly destroying keys | Does not remove plaintext in caches/logs/exports or copies under other keys |
| **Media sanitization** | Physical storage disposal via specialized procedures | Not equivalent to SQL `DELETE`; requires device/provider verification |

**Logical deletion** is essential for stopping the application from serving data, yet a promise of **removal across all copies** requires much more. If policy requires only halting usage after a deadline, state that precisely; if removing all servable copies is required, track every propagation path.

### 1.2. Running Example: Deleting a Customer Profile

Suppose `customer_id=101` is stored across an e-commerce platform:

```text
Java API
  ├── PostgreSQL primary: customers, addresses, contact_preferences
  ├── PostgreSQL read replica
  ├── Redis: customer:101, account_sessions:101
  ├── Search index: customer document 101
  ├── Event broker: CustomerUpdated / OrderCreated
  ├── Analytics warehouse: customer dimension table
  ├── Object storage: avatars, invoices, user files
  ├── Application logs, traces, audit events
  └── Backups/PITR snapshots across multiple systems
```

Running `DELETE FROM customers WHERE id=101` **does not automatically remove** every item in that tree. Moreover, an order may require retaining transaction records or minimal metadata for a separate retention period, whereas obsolete contact details must be purged. Deletion targets must therefore be defined by **data scope and purpose**, never assuming all linked tables must be wiped unconditionally.

## 2. Defining Deletion Scope and the Authoritative Source

Before writing code, answer: **what is deleted, who owns it, under what policy, within what deadline, and who verifies completion?**

| Question | Verifiable example answer |
| --- | --- |
| Subject | Identity profile of customer 101 in tenant X |
| Scope | Addresses, contact emails, avatar, sessions, search doc; transaction data handled separately |
| Authoritative source | PostgreSQL customer service; object metadata in DB, actual files in object storage |
| Downstream systems | Redis, search, warehouse, broker, email vendor |
| Retention basis | Each data class follows approved retention schedule or hold rules |
| Deadlines | Cutoff to stop serving and deadline to finish per policy |
| Orchestration ID | Unique `deletion_request_id`, stable across retries |
| Verification | Source state, consumer ACKs, reconciliation against target manifest |
| Failures | Bounded retries, route to ops review queue, never fake completion |

Do not rely solely on `customer_id` as the orchestration key if IDs can be reused after deletion or a new entity can be created with a similar ID. Include **tenant ID, subject type, generation/version, and deletion request ID** to distinguish data lifetimes.

### 2.1. Data Inventory and Lineage Maps

A **data inventory** catalogs data types, storage locations, owners, and retention. **Data lineage** traces where data is copied and transformed, such as from a `CustomerUpdated` event into a search index and data warehouse.

An internal manifest might record:

| Group | Target resource | Handling method | Expected evidence |
| --- | --- | --- | --- |
| Primary DB | `customers`, `addresses` | Hard delete or strip fields per policy | Committed transaction + verification query by key |
| Search index | Doc by stable key | Delete/tombstone + post-refresh check | ACK + consistent API search check |
| Cache | Tenant/customer-scoped keys | Evict + TTL/version barrier | Zero stale hits, miss repair |
| Analytics | Detailed records, dimensions, materialized views | Delete/transform/rebuild | Job completion + row/identifier count check |
| Object storage | Files, versions, thumbnails | Delete objects/versions + policy | Version listing or provider API confirmation |
| Backups | Snapshots, WAL, off-site copies | Scheduled expiration, restore controls | Inventory/retention policy + restore drills |

Never treat the manifest as a static list forever. Every new pipeline creating a **data copy** must register its owner, retention, deletion method, and recovery test. Otherwise the system reports "deleted everywhere" across known stores while overlooking a new sink.

### 2.2. Separating Personal Data from Linked Business Records

Not every row reachable by joining `customer_id` should be deleted:

- Orders may require retaining invoices/financial records; unnecessary contact fields can be minimized or anonymized.
- Aggregated statistics may no longer identify individuals **when reasonable re-identification risk is absent** in context.
- An audit event proving deletion occurred may retain minimal state, yet **must never retain the full payload requested for deletion**.
- Data linked to one person yet describing others too (e.g., shared orders) needs specific scoping and policies rather than indiscriminate deletion.

These decisions span product, security, and compliance obligations. This lesson covers **engineering principles**, not legal determinations of retention schedules for your organization.

## 3. Retention Policies, Legal Holds, and Deletion Eligibility

A sound deletion architecture defines rules **before data is collected**:

1. **Data class:** identity data, contact info, transactions, telemetry, audits, attachments.
2. **Purpose:** why is it collected, who accesses it, which systems receive it?
3. **Retention trigger:** from creation, transaction completion, account closure, or contract end?
4. **Retention duration:** policy-approved period, never defaulting to "forever".
5. **Deletion action:** hard delete, anonymize, revoke access, controlled archive, or a combination.
6. **Exceptions/holds:** who can place, extend, and lift holds? How are deletes blocked while holds are active?
7. **Verification/attestation:** what proof suffices to mark completion?

Illustrative metadata model:

```text
data_class           = CUSTOMER_CONTACT
retention_start      = account_closed_at
retention_duration   = policy-defined
eligible_at          = computed retention deadline
legal_hold           = true/false + approved reason reference
deletion_action      = REMOVE_DIRECT_IDENTIFIERS
verification_policy  = PRIMARY_AND_DERIVED_STORES
```

Retention durations here **have no universal default numbers**. Different domains and workflows require distinct periods; never invent one standard TTL for all data classes.

### 3.1. Separating "No Longer Served" from "Deleted"

A profile may immediately qualify to **stop being served via APIs** while an immutable backup persists until its cycle expires. Application contracts should separate states:

```text
ACTIVE
  ↓ request authenticated and accepted
RESTRICTED            (sensitive data no longer served on normal paths)
  ↓ evaluate scope/retention/holds
ELIGIBLE_FOR_ERASURE
  ↓ delete at source and emit deletion intent
PROPAGATING_DELETION  (cleaning downstream copies)
  ↓ sufficient evidence per policy
COMPLETED

Exceptions:
ON_HOLD / PARTIALLY_RETAINED / NEEDS_REVIEW / FAILED_RETRYABLE
```

Never record `COMPLETED` merely because a SQL `DELETE` returned `1 row affected` if the contract requires verifying search, analytics, and object storage.

### 3.2. Consistent Time and Authority

Across timezones, store timestamps using absolute instant types like PostgreSQL `TIMESTAMPTZ`, and compute eligibility against a properly managed clock. Never calculate retention deadlines from untrusted client clocks or let users arbitrarily alter retention fields.

Between scanning "eligible for deletion" and executing `DELETE`, a new legal hold could be placed. **Check hold conditions at commit time or use proper locking/coordination**, rather than reading an hours-old candidate list and deleting blindly.

## 4. Soft Delete, Hard Delete, and Targeted Data Minimization

### 4.1. Soft Delete Is Useful for Business State

Example table:

```sql
CREATE TABLE customers (
    tenant_id   BIGINT NOT NULL,
    id          BIGINT NOT NULL,
    email       TEXT,
    name        TEXT,
    status      TEXT NOT NULL DEFAULT 'ACTIVE',
    deleted_at  TIMESTAMPTZ,
    version     BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, id)
);
```

When closing an account, the app can mark:

```sql
UPDATE customers
SET status = 'DELETION_PENDING',
    deleted_at = now(),
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :customer_id
  AND status = 'ACTIVE';
```

This SQL uses **named parameters** common in Spring JDBC; plain JDBC uses `?`. Check affected rows: `0` can mean missing record, already deleted, or concurrent state change. Never infer from `0` rows that auxiliary copies need no handling.

Soft delete offers benefits: early access blocking, workflow continuity, fencing older writers, and tracking progress. Yet `email` and `name` **still hold raw values**. When the goal is erasing identifying data, soft delete must be an **intermediate state** or paired with scrubbing/anonymizing fields per policy.

### 4.2. Risks of Relying Solely on `WHERE deleted_at IS NULL`

- A new JDBC query forgets the predicate.
- Joins, reports, exports, stored procedures, or analytics jobs keep reading soft-deleted rows.
- Unique indexes block re-registering an email even after an account was "deleted".
- Caches keep serving `ACTIVE` snapshots despite the DB marking `DELETION_PENDING`.
- Legacy async workers pull queued jobs and send emails or recreate copies.
- Tenant queries need **both** tenant/authorization predicates and deletion-state checks; `deleted_at` alone does not secure data.

For critical queries, enforce repository boundaries and automated tests. Views or row-level security can help in certain setups, yet **do not replace privilege controls and limits on high-privilege DB accounts**. Never assume soft delete is secure merely because an ORM applies a default filter annotation.

### 4.3. Hard Delete and Foreign Keys

```sql
BEGIN;

DELETE FROM customer_addresses
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id;

DELETE FROM customer_preferences
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id;

DELETE FROM customers
WHERE tenant_id = :tenant_id
  AND id = :customer_id;

COMMIT;
```

Tables may have foreign keys, triggers, or other constraints; build statement lists from the real schema rather than running snippets blindly without knowing dependencies. When child tables reference a customer, deleting the parent fails under `RESTRICT`/`NO ACTION`; some relations use `ON DELETE CASCADE`. **Cascading has real impact** and must never be enabled broadly just to avoid FK errors: it can accidentally wipe financial records, orders, or legally retained history.

Maintain a **deletion dependency graph** showing which rows to delete, which to decouple and minimize, which to anonymize, and which to preserve. For instance, orders might keep a non-identifying reference ID after contact fields are purged, depending on business purpose and retention rules.

### 4.4. Anonymization Is More Than Scrubbing One Column

Replacing `email` with `deleted@example.invalid` does not anonymize records if `phone`, addresses, IPs, behavioral histories, or join keys still allow re-identification. Assess **linkability across tables, external datasets, and privileged viewers**.

A secret-keyed HMAC obscures direct identifiers in certain pipelines, yet remains personal/pseudonymous data whenever reversible from source lists or linkable to identities. Never label hashed values "anonymous" without evaluating re-identification risk.

### 4.5. Batched Deletion Avoids Long-Held Transactions

Deleting millions of rows in one transaction inflates WAL, lock durations, replication lag, bloat, and recovery times. In PostgreSQL, process small batches using a CTE with `FOR UPDATE SKIP LOCKED` so concurrent workers avoid fighting over the same rows:

```sql
WITH batch AS (
    SELECT id
    FROM expired_events
    WHERE expires_at <= now()
      AND hold_flag = false
    ORDER BY expires_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT 500
)
DELETE FROM expired_events AS e
USING batch
WHERE e.id = batch.id
  AND e.expires_at <= now()
  AND e.hold_flag = false
RETURNING e.id;
```

This assumes `expired_events.id` is the primary key. It illustrates periodic retention cleanup, **not** a complete personal-data erasure workflow, which must coordinate child tables and holds. `SKIP LOCKED` cuts contention among workers yet may return partial batches while rows are locked; loop until no eligible rows remain and handle long-locked rows. Tune batch sizes by measurement and commit between batches.

For properly time-partitioned data, **dropping/detaching partitions** is much cheaper than row-by-row deletes—only when the **entire partition** is eligible, holds zero locked/held rows, and violates no foreign keys or separate retention rules. DDL operations carry lock modes, version constraints, and backup implications that must be tested.

## 5. PostgreSQL MVCC: Why `DELETE` Does Not Mean Immediate Physical Erasure

PostgreSQL uses **Multi-Version Concurrency Control (MVCC)** so transactions read row versions matching their snapshot/isolation rules. A committed `DELETE` makes the row **invisible to newer snapshots per MVCC rules**, while old tuple versions persist in storage until eligible for cleanup.

```mermaid
sequenceDiagram
    participant App as Java service
    participant DB as PostgreSQL
    participant Old as Transaction holding old snapshot
    participant V as VACUUM
    App->>DB: DELETE customer WHERE id=101
    DB-->>App: COMMIT succeeds
    Note over DB: Row invisible to new snapshots
    Old->>DB: Query under valid older snapshot
    Note over DB,Old: Depending on isolation/snapshot, old version must remain
    V->>DB: Reclaims dead tuples once eligible
```

Distinguish clearly:

- **Visibility:** rows no longer appear to new queries following DB rules.
- **Storage reclamation:** dead tuples/index entries are vacuumed so space can be reused.
- **Physical sanitization:** bytes that once held sensitive values are no longer recoverable from pages, files, snapshots, or physical media.

**`VACUUM` is not a "secure erase" command for personal data.** It reclaims dead tuples and maintains space efficiency; it does not promise overwriting every physical disk location that ever held sensitive bytes. Old pages, deleted files, filesystem/storage copies, and backups exist outside standard `VACUUM` control.

### 5.1. `VACUUM FULL` Does Not Guarantee All Traces Are Gone Either

`VACUUM FULL` rewrites tables to compact space, acquiring heavy locks and incurring high I/O; rewriting/recreating files does not prove old bytes vanished from underlying storage blocks, snapshots, or backups. Never run `VACUUM FULL` in production just to "ensure PII erasure" without understanding downtime, I/O impact, and true sanitization requirements.

### 5.2. WAL and PITR

**Write-Ahead Logs (WAL)** enable crash recovery and replication and record change details needed to replay modifications; logical decoding can emit row values too. Even after primary rows are deleted, WAL segments persist due to replication slots, archive retention, or **Point-in-Time Recovery (PITR)** backups.

Blindly deleting or forcing WAL cleanup to reduce traces can **destroy recoverability** and break replication. Policies must clarify:

1. Where is WAL stored and for how long?
2. Is WAL archived to object storage or third parties?
3. Which replicas or CDC consumers hold checkpoints or replication slots?
4. When restoring to a point **prior to deletion**, what process ensures deletion requests are **replayed** before serving traffic?

Never treat `DELETE ... COMMIT` as proof data cannot reappear from an earlier PITR restore.

### 5.3. Indexes, TOAST, Materialized Views, and Read Replicas

Large values can live out-of-line in **TOAST** storage separate from the main heap. Indexes also maintain separate structures needing cleanup. **Materialized views** and summary tables continue holding extracted values until refreshed or rebuilt.

Asynchronous read replicas apply WAL behind the primary, creating a window where the primary omits a row while replicas still return it. For sensitive deletions, do not route reads to lagging replicas and claim data is inaccessible.

**Never use a read replica as the sole verification source** right after deleting if replication lag exists. Verify against the authoritative primary or track replication lag/LSN positions appropriately.

## 6. Backups, Snapshots, and Restores: Deleted Copies Can Come Back

Backups protect against hardware loss and operational disasters. Yet a T1 backup holds profiles deleted at T2; restoring back to T1 at T3 brings those profiles back.

```mermaid
sequenceDiagram
    participant DB as Database primary
    participant BK as Backup repository
    participant OPS as Restore workflow
    DB->>BK: Snapshot T1 (contains customer 101)
    DB->>DB: T2 DELETE customer 101, COMMIT
    Note over DB: Primary has no customer after T2
    OPS->>BK: Select restore point prior to T2
    BK-->>OPS: Snapshot still has customer 101
    OPS->>DB: Restore environment or new cluster
    Note over OPS,DB: Must block traffic and replay deletions before go-live
```

Consequently, compliant deletion requires **two parallel tracks**:

1. **Deleting live serving data** at the primary, active replicas, and sinks.
2. **Governing recovery retention** with approved schedules, restricted access, and **post-restore resurrection prevention**.

### 6.1. Why You Cannot Edit Every Backup In Place

Many backups are compressed/deduplicated snapshots, incremental chains, immutable WORM objects, or ransomware-protected archives. Editing individual records inside every backup is often impossible or breaks restore integrity. Practical workflows instead:

- Stop emitting new copies containing deletion-eligible data.
- Lock down access to existing backups, encrypt them, and bound retention.
- Enforce verifiable expiration schedules across backups, snapshots, replica backups, and off-site copies.
- Maintain a **durable deletion ledger/tombstone** independent of DB restore points tracking what must be re-deleted.
- Restore strictly into isolated zones, replay pending deletions, rebuild/invalidate caches/search/analytics, and only then open traffic.

This does **not assert keeping data in backups is always permitted**. Policies and obligations may impose stricter limits or deadlines. Engineering must uphold committed bounds and state honestly which copies **cannot be physically purged immediately**.

### 6.2. Where Should the Deletion Ledger Live?

Storing a `deletion_requests` table inside the same DB being deleted is convenient for transactions, yet **if you restore the entire DB to before the request arrived**, the ledger loses that history too. To prevent resurrection after restores, maintain a **durable deletion source outside the DB restore boundary**, or replay from an orchestrator untouched by the DB snapshot.

This ledger needs only identifiers sufficient for re-execution/reconciliation per policy—never full names, emails, or the sensitive payloads requested for deletion. Use stable internal IDs, tenant scopes, versions/generations, and tamper-evident controls as appropriate.

### 6.3. Auditing True Backup Lifecycles

Saying "backups expire in 30 days" is incomplete if there are still:

- Volume/storage snapshots outside the primary backup schedule.
- Cloned images used for test/staging.
- Ad-hoc CSV exports.
- Backups of read replicas, search clusters, data warehouses, or object storage.
- WAL archives outliving base backup retention.
- Incident-response copies or vendor-hosted backups.

Every copy class needs an owner, access rules, retention, and cleanup evidence. **Never restore real-data production backups into weakly protected dev environments**, even for restore drills.

## 7. Cryptographic Erasure: Effective Only with Proper Key Partitioning

**Crypto-erasure** renders encrypted data **undecryptable** by destroying all recoverable copies of the required key. It helps for media that cannot be byte-erased immediately or immutable backups, yet its effectiveness depends completely on key boundaries and where plaintext copies exist.

Example:

```text
Customer 101 plaintext
       |
   encrypt with DEK-101
       |
 DB / object storage / backup: ciphertext
       |
DEK-101 wrapped by KMS key
```

When each subject or tight group has a dedicated **Data Encryption Key (DEK)**, destroying every recoverable copy of that DEK renders matching ciphertexts unusable. However:

- Destroying a **shared master key** bricks unrelated customers' data.
- If the DEK ever leaked to logs, files, caches, memory dumps, or other backups, deleting one KMS record is insufficient.
- If plaintext entered search indexes, reports, queues, or logs, DB crypto-erasure **leaves those plaintext copies intact**.
- Routine key rotation **is not key destruction**; old keys often stay active to decrypt old data.
- Cloud KMS systems enforce deletion waiting periods, recovery windows, provider limits, and audit rules; verify **when keys truly become unrecoverable**.
- Volume/disk encryption sharing one key across tenants cannot selectively erase one customer.

**Claim crypto-erasure succeeds only after proving zero valid decryption paths remain and zero plaintext copies exist outside that key boundary.**

### 7.1. Copies Encrypted Under Different Keys

An uploaded file might be:

1. Stored originally under a bucket key.
2. Converted into thumbnails under another key.
3. Cached by a CDN in plaintext.
4. Processed by OCR/indexing or analytics.
5. Downloaded by users or partners.

Destroying the original file's key **does not touch** derived artifacts. Track lineage by **content ID, object key, version, and derivation relationships**.

## 8. Replicas, CDC, and Events: Data Can Resurrect

In distributed systems, copies arise beyond `SELECT`s and backups. **Change Data Capture (CDC)** pipelines, streams, and event-sourcing logs can replay older events into fresh read models.

### 8.1. Tombstones and Out-of-Order Events

Suppose a search consumer receives:

```text
CustomerUpdated(id=101, version=7, payload with email)
CustomerDeleted(id=101, version=8)
```

If `CustomerDeleted(v8)` arrives first and retries/replays deliver `CustomerUpdated(v7)` afterward, a naive `UPSERT` consumer **resurrects the deleted record**.

Safe rules require:

1. Events carry **stable identifiers and monotonic version/generation** matching source state.
2. Consumers track the **minimum applied version** or deletion tombstone.
3. Any event older than the tombstone is ignored rather than recreating the record.
4. Retries with the **same event ID** are idempotent and never reapply stale payloads.
5. Tombstones stay retained as long as older events can arrive from brokers, archives, or replay pipelines.

```text
Consumer state: customer 101 deleted_at_version=8

Receive Update(v7) → ignore
Receive Delete(v8) → idempotent
Receive Create(v9) → accept only if domain permits
                     creating a fresh generation, not resurrecting old profile
```

When IDs can be reused, add **generation/epoch** to separate new subjects from deleted ones. Never rely on unsynchronized machine timestamps as strict global ordering without reliable clock/ordering guarantees.

### 8.2. Database Replication and CDC Have Independent Checkpoints

The primary commits a delete at time T, yet:

- Read replicas may not have replayed the delete's LSN yet.
- CDC connectors may not have published the event to the broker yet.
- Consumers may have read the event without committing downstream updates.
- Search engines may have acknowledged delete before refreshing query segments.
- Analytics jobs may be running against a snapshot taken prior to T.

**An ACK at one layer is not an ACK at the next.** Workflows must track `status` and verified checkpoints per target system rather than one global boolean `deleted=true`.

### 8.3. Dynamo-Style Stores Require Sufficiently Long Tombstones

In asynchronously replicated stores using anti-entropy repair, deleting a key requires **tombstones** so offline replicas learn of newer deletes. Purging tombstones before stale copies expire or repair completes lets recovering replicas **resurrect deleted data**.

Engines expose tombstone TTL and garbage-collection settings. **Never shorten tombstone retention** to save disk without accounting for max replica offline windows, repair cycles, and node recovery workflows.

### 8.4. Event Sourcing and Immutable Logs

In event sourcing, current state is rebuilt from long-lived event logs. Appending `CustomerDeleted` hides the customer from **current projections**, while earlier events still retain personal data. When payload removal is genuinely required, design explicitly:

- Avoid embedding raw PII directly in immutable events wherever possible.
- Store tokenized references or payloads encrypted with erasure-scoped keys.
- Define purge/redaction strategies, snapshot rebuilds, and safe replay behavior.
- Account for downstream subscribers or exports that already consumed earlier plaintext.

**Tombstones enforcing logical delete semantics do not erase historical event payloads.**

## 9. Caches and Search Indexes: Query Copies Easy to Miss

### 9.1. Cache-Aside Suffers Delete-Then-Refill Races

Suppose `GET customer` uses Redis:

```text
1. Reader A: cache miss, SELECT customer 101 → reads old data.
2. Deletion worker: DELETE customer 101, COMMIT.
3. Deletion worker: Redis DEL customer:101.
4. Reader A: cache PUT customer:101 with stale data from step 1.
5. Reader B: GET customer:101 from cache → sees deleted data.
```

Even when `DEL` runs **after commit**, a slow reader refilling the cache can overwrite with stale data. A single eviction never guarantees "never seen again".

Mitigations depending on requirements:

- **Block serving at the authoritative source** upon accepting deletion, before propagating deletes.
- Attach **version/generation** metadata; readers `PUT` only if version is not older than the boundary.
- Keep a per-key **tombstone/barrier** long enough to reject fills loaded before deletion.
- Configure short TTLs and repair mechanisms if an instance misses invalidation events.
- For highly sensitive profiles requiring immediate cutoff, **bypass caches and check authoritative deletion state** on critical reads.

For example, a consumer handling `CustomerDeleted(version=8)` should update cache state atomically:

```text
atomic applyDelete(customerKey, version=8):
    if currentDeletionVersion < 8:
        mark minimumAcceptedVersion = 8
        remove cached profile payload

atomic cachePut(customerKey, snapshot):
    if snapshot.generation/version <= deletion boundary:
        reject
    else:
        store snapshot
```

This is **pseudocode**: comparisons and updates must be genuinely atomic in the cache store; separate `GET` then `SET` across instances leaves races open. Account re-creation rules must handle new generations intentionally rather than relying solely on version numbers.

### 9.2. Multi-Layer Caches and CDNs

Systems often stack in-JVM L1 caches, Redis L2, API gateway caches, and CDNs. Deleting Redis does not clear a `ConcurrentHashMap` in instance B or edge-cached responses. Audit:

- Key namespaces by `tenant_id`, `customer_id`, and generation.
- TTLs at **every** layer, not just Redis.
- Invalidation broadcasts, subscription rights, and catch-up when instances restart.
- HTTP `Cache-Control` headers preventing shared caching of private responses.
- CDN purge workflows for static exports, thumbnails, and distributed URLs.

A 5-minute TTL in Redis does not mean data disappears in 5 minutes if another tier keeps it or a stale pipeline keeps refilling it.

### 9.3. Search Indexes Are Usually Eventually Consistent

Search engines can ACK a delete before queries stop returning the document, depending on refresh intervals, segments, and snapshots. Stale ingestion workers can also re-index documents after deletion.

Verification strategy:

1. Persist tombstone/version at source and emit deletion outbox event.
2. Consumer deletes documents with exact document ID and tenant scope.
3. Wait for the search engine's refresh/visibility fence.
4. Query through the **real search path** with valid tenant permissions to confirm absence.
5. When rebuilding/reindexing from older snapshots, filter through the deletion ledger before switching traffic.

A search query returning zero hits **does not prove bytes were physically wiped from disk segments or snapshots**. It proves **search visibility**, which should be recorded accurately within that scope.

## 10. Object Storage, File Versions, and Derived Artifacts

Customer files may occupy multiple bucket keys:

```text
uploads/tenant-1/customer-101/avatar-original.jpg
thumbnails/tenant-1/customer-101/avatar-128.jpg
exports/2026-11/customer-101.zip
ocr-results/documents/customer-101.json
```

Object deletion semantics vary by provider and bucket settings:

- **Object versioning:** deleting without a version ID may only insert a delete marker while older versions stay accessible by version ID.
- **Object lock/legal hold:** objects may block deletion until lock periods expire.
- **Cross-bucket/region replication:** check replication status and deletion propagation rules.
- **Archive/cold storage tiering:** copies may exist in Glacier/archive tiers.
- **Derived objects:** thumbnails, OCR text, transcripts, previews, and exports do not automatically vanish when the original object is deleted.
- **CDN caches and signed URLs:** handle URL expiration, serving checks, and CDN purges per policy.

### 10.1. Tracking Object References Explicitly

If the DB stores only `avatar_url`, finding all related artifacts is hard. Better metadata tracks:

```text
object_id
owner_type / owner_id / tenant_id
storage_provider / bucket / object_key
version_id (if applicable)
derivation_of (for thumbnails/OCR/exports)
retention_class / hold_status
deletion_status / last_checked_at
```

Values in this metadata table can themselves be sensitive; protect access and purge metadata after completion. Never store object storage credentials or access tokens in manifests.

### 10.2. Deleting Files Does Not Delete Downloaded Copies

Users or third parties may have downloaded files beforehand. Systems can guarantee deletion only within **systems under their direct control or processing contracts**; for data transferred to partners, follow formal deletion-request workflows and collect partner confirmations where contracts require.

Never report `COMPLETED_ALL_COPIES` if you only wiped internal buckets without verifying partner-held copies.

## 11. Data Warehouses, Analytics, Logs, Traces, and Exports

### 11.1. Analytics Often Replicate and Transform Data

PostgreSQL records flow into data warehouses, dimension/fact tables, materialized views, data lakes, and ML feature stores. Source `DELETE`s **never automatically propagate to all derived datasets**.

Key questions:

- Do pipelines receive **delete events**, or only inserts/updates?
- Do sinks support keyed deletes, or require partition/file rewrites?
- If a dataset rebuilds from **older snapshots**, does it reapply the deletion ledger?
- Are summary reports truly anonymous by rigorous criteria, or still joinable/re-identifiable?
- Did data scientists export ad-hoc notebooks, CSVs, or training sets?
- Which fields must fact tables retaining transaction history scrub instead of deleting entire rows?

Append-only pipelines retain old copies even after primary deletion. Implement **deletion-aware ingestion** and **reconciliation** backed by a durable deletion ledger.

### 11.2. Logs and Traces Are Secondary Stores That Can Hold PII

Harmful logging examples:

```java
log.info("Creating customer: {}", customer);  // toString() may leak PII.
log.error("SQL insert failed: {}", ex.getMessage()); // May leak bind values.
```

After deleting the customer from the DB, anything written to logs survives until log retention expires. Safer design **avoids logging unnecessary sensitive data upfront**:

```java
log.info("customer_operation op={} requestId={} outcome={}",
         "close_account", safeRequestId, "accepted");
```

This logs only the operation and a controlled request ID—no raw emails, tokens, customer names, SQL parameters, or whole entities. Retain minimal troubleshooting metadata under tight permissions and TTLs. Note that **request IDs can become linkable identifiers** if shared across systems; govern access accordingly.

### 11.3. Post-Deletion Audit Trails

Systems often need proof that:

- A deletion request was authenticated and authorized properly.
- Scope and legal/policy basis were determined.
- Manifest targets completed or hold approved exceptions.
- Results were verified against concrete timestamps.

**Audit trails must never keep the sensitive data requested for deletion** just to prove it was deleted. Store `deletion_request_id`, subject type, tenant scope, policy version, status, and timestamps; minimize identifying values, restrict access, and expire per separate schedules.

### 11.4. Data in ML Models and Feature Stores

Once personal data enters feature stores, training datasets, or trained model artifacts, deleting a DB row does not update models. Assess model type, how training data contributed, dataset/artifact retention policies, and whether **retraining, exclusion, or validated unlearning techniques** are needed.

Never assume any model can "unlearn" an individual via a single delete call, nor assume models automatically memorize raw inputs without evidence. Coordinate ML-scope requests with pipeline owners under dedicated evaluation standards.

### 11.5. Partner Systems and Subprocessors

Email/SMS providers, CRMs, payment processors, support desks, and external analytics platforms maintain separate retention rules. Manifests must distinguish **directly controlled systems**, **external systems needing deletion requests**, valid exceptions, and received confirmations.

An HTTP `200 OK` from a partner's "request deletion" API may confirm only **receipt**, not physical erasure. Poll status/receipts per partner contract and record the exact assurance achieved.

## 12. Designing a Durable Multi-System Deletion Workflow

Deletion workflows must survive crashes occurring **after DB commit yet before Redis/search deletion**, or **after object deletion before receiving ACK**. Separate external stores cannot share one local JDBC transaction, so use a **state machine backed by durable orchestration records** and idempotent steps.

```mermaid
flowchart TD
    A["API: authenticate request, verify scope"] --> B["DB transaction: lock state / insert deletion_request"]
    B --> C["Restrict access and fence data recreation"]
    C --> D["DB commit + outbox: DeletionRequested"]
    D --> E["Deletion coordinator / worker"]
    E --> F["Cache + search + read models"]
    E --> G["Object storage + versions"]
    E --> H["Analytics + partners"]
    E --> I["Primary/replica verification"]
    F --> J["Record per-target outcome"]
    G --> J
    H --> J
    I --> J
    J --> K{"All targets & evidence complete?"}
    K -->|No| L["Retry / manual review / hold"]
    L --> E
    K -->|Complete per policy| M["COMPLETED within declared scope"]
```

### 12.1. Why Track State Per Target?

A single boolean `deleted=true` hides crucial differences:

```text
Primary DB: completed
Redis: completed
Search index: pending refresh
Object storage: version 3 still present
Analytics: worker failed on permission error
Backup: retention window still open
Partner CRM: received, waiting for confirmation
```

Marking `COMPLETED` as soon as the primary DB returns success leaves downstream failures **unrecoverable**. Track statuses per target (at minimum `PENDING`, `PROCESSING`, `VERIFIED`, `RETRYABLE_ERROR`, `MANUAL_REVIEW`, `EXCEPTION_APPROVED`) bound to scope and policy version.

### 12.2. Reference Orchestration Schema

PostgreSQL example:

```sql
CREATE TABLE deletion_requests (
    request_id       UUID PRIMARY KEY,
    tenant_id        BIGINT NOT NULL,
    subject_type     TEXT NOT NULL,
    subject_id       TEXT NOT NULL,
    subject_generation BIGINT NOT NULL,
    policy_version   TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    state            TEXT NOT NULL
                     CHECK (state IN (
                         'ACCEPTED', 'ON_HOLD', 'RESTRICTED',
                         'PROPAGATING', 'VERIFYING',
                         'COMPLETED', 'NEEDS_REVIEW'
                     )),
    accepted_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at     TIMESTAMPTZ
);

CREATE TABLE deletion_targets (
    request_id UUID NOT NULL
               REFERENCES deletion_requests(request_id),
    target_name TEXT NOT NULL,
    target_state TEXT NOT NULL
                 CHECK (target_state IN (
                     'PENDING', 'PROCESSING', 'VERIFIED',
                     'RETRYABLE_ERROR', 'NEEDS_REVIEW',
                     'EXCEPTION_APPROVED'
                 )),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    last_verified_at TIMESTAMPTZ,
    verification_scope TEXT,
    PRIMARY KEY (request_id, target_name)
);
```

`subject_id` may be a linking code to the deletion target; **if it is itself identifying**, govern ledger retention and protection accordingly. `request_fingerprint` must never store raw PII for comparisons and must use algorithms/keys suitable for detecting mismatched ID reuse.

This illustrative schema omits lease/claim columns, domain foreign keys, retention, RLS, and auditing. Targets can represent *system classes* or *individual child objects* depending on scale and verification needs. Avoid spawning millions of target rows when a dataset-level batch API gives reliable proof.

### 12.3. Recording State and Deletion Intent in One Transaction

```text
BEGIN
  validate authority and current retention/hold decision
  lock/conditional update subject state → RESTRICTED
  INSERT deletion_requests(...) / verify request_id reuse
  INSERT deletion_targets(...) for accepted scope
  INSERT outbox_events(type='DeletionRequested', request_id, version)
COMMIT
```

If the transaction rolls back, both the restricted state and **event intent** roll back together. Once committed, the outbox lets workers recover work after app crashes without relying solely on Spring `afterCommit` callbacks.

**Ordering note:** some architectures must briefly inspect source data before erasing derived copies—for example, enumerating file/object keys, search doc IDs, or partners holding data. **Snapshot the minimal target manifest** inside the transaction or a controlled preparation step before deleting reference keys so you never lose track of copies needing cleanup.

### 12.4. Execution Sequence Tailored to Real Policies

A sound sequence for many systems:

1. **Receive and authenticate the request**; determine scope, excluding non-erasable records and legal holds.
2. **Block new usage** via `RESTRICTED` state or access policy; fence legacy jobs from spawning new copies.
3. **Capture minimal reference manifest** covering files, search docs, and downstream sinks.
4. **Persist orchestration state and outbox in one transaction** so crashes never drop work.
5. **Delete/anonymize source records per policy**, emitting versioned deletion/tombstone events.
6. **Process downstream targets asynchronously** with bounded idempotent retries, discovering new in-flight targets while open.
7. **Verify each target** according to observable guarantees and refresh timings.
8. **Mark completed within scope**—or `NEEDS_REVIEW` if proof is missing; apply backup expiration and post-restore replay separately.

No single ordering fits every domain. For example, before destroying a subject-specific encryption key, ensure you no longer need it to locate/resolve remaining ciphertexts and metadata. Conversely, if immediate access revocation is required, **fence serving paths** before running slower physical cleanup batches.

## 13. Java/Spring Example: Transaction Boundary for Deletion Requests

This illustrates **intent**: a service method persists the deletion request and restricts further use of the profile, while background workers purge downstream copies later. Repositories, DTOs, and exceptions are application-defined abstractions.

```java
public record DeleteCustomerCommand(
    UUID requestId,
    long tenantId,
    long customerId,
    long customerGeneration
) {}

public record DeletionReceipt(
    UUID requestId,
    String state
) {}
```

```java
@Service
public class CustomerDeletionService {
    private final CustomerRepository customers;
    private final DeletionRequestRepository requests;
    private final OutboxRepository outbox;
    private final RetentionPolicyService policy;

    public CustomerDeletionService(
            CustomerRepository customers,
            DeletionRequestRepository requests,
            OutboxRepository outbox,
            RetentionPolicyService policy) {
        this.customers = customers;
        this.requests = requests;
        this.outbox = outbox;
        this.policy = policy;
    }

    @Transactional
    public DeletionReceipt accept(DeleteCustomerCommand command) {
        // 1. Authorization must run at a trusted boundary
        //    checking caller identity, tenant, and request scope.
        var existing = requests.findByRequestId(command.requestId());
        if (existing.isPresent()) {
            // Must verify scope and fingerprint before returning old receipt.
            return requests.receiptIfSameCommand(existing.get(), command);
        }

        // 2. Check retention/holds with concurrency protection against
        //    a new hold placed while this transaction executes.
        var target = customers.lockForDeletion(
            command.tenantId(),
            command.customerId(),
            command.customerGeneration()
        );
        policy.requireDeletionAllowed(target);

        // 3. Stop serving or writing to the old profile generation.
        customers.markRestricted(target);

        // 4. Persist intent, manifest, and outbox in current transaction.
        requests.insertAccepted(command, target);
        requests.insertRequiredTargets(command.requestId(), target);
        outbox.insertDeletionRequested(
            command.requestId(),
            command.tenantId(),
            command.customerId(),
            command.customerGeneration()
        );
        return new DeletionReceipt(command.requestId(), "ACCEPTED");
    }
}
```

Methods like `lockForDeletion`, `requireDeletionAllowed`, `insertRequiredTargets`, and `receiptIfSameCommand` are **abstracted** here; implement them within the same transaction with proper concurrency checks. If hold policies live in an external system, a local DB row lock **does not protect** against concurrent holds placed externally; use an authoritative decision boundary or coordination protocol.

### 13.1. Why `@Transactional` Does Not Cover Redis, Search, or Object Storage

Spring's `@Transactional` coordinates only resources enlisted in its transaction manager. Calling:

```java
@Transactional
public void deleteEverywhere(long customerId) {
    customerRepository.delete(customerId);
    redisClient.del("customer:" + customerId);
    searchClient.deleteDocument(customerId);
    objectStore.deleteObject(...);
}
```

means a DB commit failure **after Redis/search/object deletion** will not roll back those external deletes; and crashing after commit before deleting search leaves stale copies behind. Even a successful object delete whose ACK drops requires retries. **Never mix external network calls into a DB transaction merely because they sit in the same method.**

### 13.2. API Deletion Responses Must Report Accurate Status

An HTTP `DELETE` can return `202 Accepted` with a status-tracking ID once the workflow **durably persisted the deletion intent** while downstream copies are still being purged. Only when everything in contract completed synchronously use a synchronous completion code like `204 No Content`. **Never return `204` implying all copies are gone while workers have not run or verified yet.**

Illustrative async response payload:

```json
{
  "deletionRequestId": "6d2c2e6b-19e8-4d42-9a16-5e7a8128a0da",
  "state": "PROPAGATING",
  "message": "Deletion request accepted and currently processing."
}
```

Public responses must not leak SQL, internal bucket names, third-party IDs, or sensitive hold reasons. Status-lookup endpoints must verify **authorization for that specific deletion request**, never letting anyone holding a request ID view progress or subject identity.

## 14. Copy-Deletion Workers: Idempotency, Retries, and Avoiding False Completion

Workers can crash at any step:

```text
1. Worker calls search DELETE document 101.
2. Search engine receives and executes delete.
3. Worker loses network before receiving ACK.
4. Worker restarts and sees target still PENDING.
```

You cannot tell whether the call executed. Make deletes **idempotent per object/version** where target systems permit, then verify results:

- Deleting an already-absent object usually satisfies **absence verification** if provider/scope match, while checking versioning/object locks/replication.
- Deleting search docs by ID paired with deletion barriers prevents old events from re-inserting them.
- Deleting cache keys can retry safely, paired with stale-fill race defenses rather than `DEL` alone.
- Deleting warehouse records via manifest requires idempotency so retries never delete newly created valid records sharing an ID in a new generation.
- Async delete APIs returning HTTP 202 must transition to **verified completion**, never `VERIFIED` upon initial 202 acceptance.

### 14.1. Claiming Work and Leases Across Multiple Workers

Using `deletion_targets` in PostgreSQL, workers can claim distinct targets in short transactions via `FOR UPDATE SKIP LOCKED`. Real tables should add `claim_token`, `locked_until`, `attempt_count`, `last_error_category`, and `next_attempt_at`.

Conceptual algorithm:

```text
BEGIN
  SELECT eligible PENDING/RETRYABLE_ERROR targets
  FOR UPDATE SKIP LOCKED LIMIT batchSize
  UPDATE target → PROCESSING, fresh claim_token, bounded lease expiry
COMMIT

Call external system (NEVER hold DB transactions across HTTP/Redis calls)

If verification succeeds:
  BEGIN
    UPDATE target → VERIFIED
    WHERE request_id/target_name/claim_token still owned by this worker
  COMMIT

If transient error:
  BEGIN
    UPDATE target → RETRYABLE_ERROR, next_attempt_at = backoff
    WHERE claim_token still valid
  COMMIT
```

Add **expired lease reclamation** for crashed workers. If an external delete outlasts a lease, a second worker may re-process the same target—making idempotency and fencing tokens vital. Update target status only when ownership matches so stale workers never overwrite newer `VERIFIED` state.

### 14.2. Bounded Retries and Error Classification

| Error class | Examples | Handling |
| --- | --- | --- |
| Transient | Network timeout, throttling, search temporarily unavailable | Exponential backoff with jitter, keep retryable, track attempts |
| Uncertain ACK | Provider processed delete yet response lost | Query current status, retry with idempotent ID/semantics |
| Config/auth error | Bad credentials, missing permissions, changed endpoint | Alert and fix config; never spam infinite retries |
| Hold state | Object lock or active legal hold | Transition to hold/review state, never try breaking holds |
| Object not found | Already deleted in an earlier attempt | Confirm scope/version, treat as desired absence |
| Ambiguous identity | Multiple objects share external ID or missing tenant | Halt blind deletion; escalate for scope verification |

When external APIs return errors, never dump error bodies containing tokens, signed URLs, or PII into logs or HTTP responses. Log **target system code**, error category, attempt count, and controlled correlation ID.

### 14.3. Deletion Outbox and Duplicate Events

When publishing `DeletionRequested` via transactional outbox, publishers crashing after broker ACK yet before marking sent will **re-publish**. Consumers must deduplicate by `request_id`, target, subject generation, and event version.

For updates in another database, pair with an **inbox marker** in the same target transaction where supported. For external HTTP APIs, check idempotency-key support; otherwise rely on safe idempotent deletes + verification rather than claiming exactly-once delivery.

## 15. Verifying Deletion Outcomes: What Constitutes Strong Proof?

Deletion evidence must record **scope, timestamp, verification source, policy, and exact claim proven**, rather than a bare `success=true`.

### 15.1. Evidence Levels

| Level | How checked | What it proves | What it does **not** prove |
| --- | --- | --- | --- |
| **Application** | API rejects access and new writes | That serving path no longer exposes data | All DBs/caches/backups are wiped |
| **Logical DB** | Authoritative query finds zero matching rows/sensitive fields | Invisible under checked snapshot/query and role | Zero bytes left in WAL, pages, or backups |
| **Replica/read path** | Confirm replica passed delete LSN and GET returns none | Checked read paths reflect deletion | Future replicas or out-of-scope copies |
| **Search/cache** | Verify delete post-refresh/version barrier; test query | Checked entries unservable per contract | Disk segments or externally cached copies |
| **Object storage** | Query/list version IDs and metadata with right permissions | Objects/versions in scope absent per provider API | External copies or unlisted media snapshots |
| **Analytics/partner** | Receipts, batch job completion, verification queries | Target completed per contract/check path | Uninventoried ad-hoc exports |
| **Backup lifecycle** | Inventory/retention records and restore drills | Backups governed per policy; deletes replayed on restore | Physical sanitization while unexpired snapshots exist |
| **Physical erasure** | Controlled media sanitization/crypto-erasure attestation | Verified within hardware/key boundary | Plaintext copies outside that boundary |

Never substitute weak checks for strong claims. `SELECT COUNT(*)=0` in PostgreSQL does not prove data vanished from WAL. A search HTTP `404` does not prove an offline replica will not resurrect the row later.

### 15.2. Post-Deletion Reconciliation Manifest

A `deletion_request` can track expected targets under the **policy version** active at acceptance:

```text
request_id: 6d2c...
scope: CUSTOMER_CONTACT / tenant=1 / generation=3
policy_version: data-retention-v5

targets:
  PRIMARY_DB        VERIFIED at T1 by primary-read check
  REDIS_CACHE       VERIFIED at T2 by key+barrier check
  SEARCH            VERIFIED at T3 after refresh
  OBJECT_AVATAR     VERIFIED at T4 for versions [v1,v2]
  ANALYTICS         PENDING at T5
  CRM_PARTNER       RECEIVED, not yet confirmed
  BACKUP_ARCHIVE    RETAINED_UNTIL approved policy date

overall_state: PROPAGATING
```

This is illustrative; real systems may govern `BACKUP_ARCHIVE` on a separate policy track rather than as an immediate per-request target. What matters is **distinguishing "deleted", "request sent", "retained with justification", and "unverified"**. Use `COMPLETED` strictly per product/security-approved definitions without hiding pending targets.

### 15.3. DB Verification Queries

Logical check:

```sql
SELECT EXISTS (
    SELECT 1
    FROM customers
    WHERE tenant_id = :tenant_id
      AND id = :customer_id
) AS still_exists;
```

Returning `false` means the row does not exist **in that query's snapshot, under that source and access role**. It does not prove child tables are clean or zero copies persist. If policy retains an anonymized record, verify **the specific sensitive fields were cleared** rather than expecting zero rows.

If the DB role is subject to Row-Level Security, `false` might merely mean the row is hidden from the verifier principal. Verification jobs must hold **properly governed verification permissions**, check tenants explicitly, and never confuse "invisible to me" with "deleted".

### 15.4. Job Exit Success Does Not Equal Data Proof

`worker_state=SUCCESS` may only mean no exception was thrown. Verify it actually:

- Targeted the right customer/tenant/generation;
- Enumerated all object versions and derived artifacts;
- Waited for search refreshes or replication cursors;
- Reconciled expected vs. processed item counts;
- Recorded inaccessible targets or active holds honestly;
- Caught any resurrection caused by replays after completion.

At scale, inspecting every byte per request is unnecessary; combine **target-level verification, periodic reconciliation, and restore drills** per policy while stating clearly what is verified and what remains bounded by retention.

## 16. Dangerous Races: Concurrent Writes During Deletion

### 16.1. In-Flight Writes After Restricting Status

Suppose Thread A reads `Customer(status=ACTIVE)` and pauses. Thread B accepts deletion and sets `status=RESTRICTED`. Thread A resumes and calls `UPDATE addresses` or publishes `CustomerUpdated` from its stale read.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Delete request B
    participant DB as Database
    participant Sink as Downstream sink
    A->>DB: SELECT customer 101 → ACTIVE
    B->>DB: UPDATE status=RESTRICTED; COMMIT
    B->>Sink: Emit CustomerDeleted(v8)
    A->>DB: UPDATE address from stale snapshot
    A->>Sink: Emit CustomerUpdated(v7)
    Note over Sink: Risk of recreating data after deletion
```

Prevent resurrection by **fencing on status/version at the write source**:

```sql
UPDATE customer_addresses AS a
SET city = :new_city
WHERE a.tenant_id = :tenant_id
  AND a.customer_id = :customer_id
  AND EXISTS (
      SELECT 1
      FROM customers AS c
      WHERE c.tenant_id = a.tenant_id
        AND c.id = a.customer_id
        AND c.status = 'ACTIVE'
        AND c.version = :expected_customer_version
  );
```

This query **illustrates a statement-level guard**, not complete proof against all concurrency hazards. Depending on isolation level and row locking, concurrent transactions can still race between check and commit. Under strict requirements, **synchronize writes with deletion transitions** via appropriate locks, optimistic versioning/serializable protocols, or a shared decision authority—and verify with real database integration tests.

Child tables should also enforce sensible foreign keys preventing inserting addresses for hard-deleted profiles, without turning raw FK errors into insecure public messages.

### 16.2. Don't Forget Async Jobs and Queued Messages

Background workers may hold snapshots read before deletion:

- Email senders preparing messages to old addresses.
- Batch exports buffering data in RAM.
- Search indexers preparing `UPSERT`s from older events.
- ETL jobs replicating rows into a data lake.
- Notification queues holding messages with PII payloads.

A sound design places **deletion fences** at sensitive sinks: before publishing or materializing content, consumers check version/generation or trusted restriction state. Not every consumer must hit the DB per message, yet protocols must ensure tombstones are never skipped across replays or restarts.

### 16.3. Duplicate Requests and Idempotency

Clients retry deletion requests on timeouts. Two concurrent requests sharing `request_id` may both miss an existing record and race to `INSERT`. `PRIMARY KEY(request_id)` prevents duplicates, yet the service must **catch the conflict, re-read, and verify matching scope/fingerprint**—never treating every unique error as success.

If users can close an account and later create a fresh one, deleting the old generation **must never wipe the new generation** due to email collisions or ID reuse. Carry exact scope/generation across all deletion events and target operations, especially in search indexes and unversioned cache keys.

### 16.4. Legal Holds and Eligibility Decisions Can Change

Deletion workflows can span hours. During that window:

- A valid hold may be placed before targets finish deleting.
- An existing hold may be lifted, making data eligible again.
- Retention policies may increment versions.

Maintain an **authoritative decision source** and clear policy-evaluation timing rules. Never let workers act on stale eligibility snapshots when a new hold must be honored. Conversely, you cannot magically "undo" an already executed hard delete if a hold arrives late; coordinate dependencies upfront and report impossible reversals honestly.

### 16.5. Backup Restores Are a Large-Scale Race

If an environment restores from T1 while the deletion ledger records requests at T2, the restore workflow must:

1. **Isolate the newly restored environment from public traffic.**
2. Gather all deletion/hold updates after T1 from the external ledger.
3. Reapply deletions/restrictions under verified policies.
4. Scrub or rebuild caches, search indexes, and analytics/projections.
5. Verify no deleted accounts, sensitive data, or old generations resurrected.
6. Reopen traffic only after passing approved **restore acceptance criteria**.

Test this restore workflow regularly. A doc claiming "we will replay deletions" without ever executing it does not prove resurrection protection during a real outage.

## 17. Testing the Full Deletion Lifecycle

A single test asserting `DELETE ... RETURNING` is insufficient. Combine policy unit tests, DB integration tests, consumer/contract tests, fault injection, and restore drills.

### 17.1. Minimum Test Matrix

| Scenario | Setup | What to verify |
| --- | --- | --- |
| Tenant-scoped deletion | Two tenants sharing identical local IDs | Only the authorized tenant's data is affected |
| Soft delete | Create customer, mark restricted | APIs stop serving; if PII remains, never claim physical erasure |
| FK/retention | Orders, invoices, addresses present | Each class deleted/anonymized properly without breaking retained records |
| New legal hold | Place hold between worker prep and commit | Worker respects authoritative decision and aborts deletion |
| DB transaction rollback | Inject failure after recording deletion intent | No half-committed orphaned orchestration state |
| App crash after DB commit | Kill service before post-commit publish | Outbox retains intent; worker picks up and completes |
| Lost search delete ACK | Search deletes then drops response | Idempotent retry recovers rather than failing permanently |
| Stale update after delete | Deliver `Deleted(v8)` before `Updated(v7)` | Consumer never resurrects document |
| Cache stale fill | Old reader writes after cache eviction | Version/tombstone blocks stale fill or test documents bounded staleness |
| Object versioning | Multiple versions and thumbnails | Manifest tracks and verifies all versions and derived artifacts |
| Analytics replay | Rebuild from pre-deletion snapshot | Deletion ledger filters/reapplies before serving dataset |
| Replica lag | Read from lagging replica right after delete | Sensitive paths never return deleted data |
| Duplicate deletion requests | Send identical `request_id` concurrently | Single workflow, identical receipt if fingerprint matches; mismatched scope rejected |
| Lost ACK at commit | Simulate network drop after commit | No conflicting duplicate request; lookup by `request_id` works |
| Pre-deletion restore | Restore older snapshot into isolated zone | Deletions replayed before opening traffic |
| Verifier permissions | Run with restricted read principal | Tests never confuse `not visible` with `not present` |

### 17.2. Synthetic Canary Data for Leak Detection

In test environments, create a synthetic *canary* identity:

```text
tenant=1001
customer_id=101
email=sample-delete-case-101@example.invalid
object_key=test-assets/customer-101/avatar.png
request_id=test-specific UUID
```

After running the deletion workflow, scan every system in test scope to confirm neither the canary email nor the old object remains servable. **Never use real production PII or live secrets** in fault-injection tests. Canary scans help catch leaks yet **do not prove** uninventoried copies lack other sensitive data.

### 17.3. Testing Against Real PostgreSQL

Mock repositories and in-memory DBs miss PostgreSQL MVCC, FKs, isolation, WAL, replication lag, and lock behavior. Test transaction hazards on a production-like DB:

- Transaction A holds an open snapshot while B deletes and commits; verify isolation visibility.
- One worker holds a row lock while another scans with `SKIP LOCKED`; verify it does not wrongly conclude "no work left" while locked rows remain.
- One worker places a hold while a retention batch selects rows; verify race protection.
- Drop the connection right after commit in a test with a **`request_id`** to verify idempotent retry.
- Verify long-running open transactions delay `VACUUM` dead-tuple reclamation as expected.

Never run `VACUUM FULL`, partition drops, or replication disruptions on real user environments just to demonstrate lessons. Keep recovery/corruption tests isolated, time-bound, and reversible.

### 17.4. Clear PASS/FAIL Definitions

Each test should record:

```text
Scenario: stale search upsert arrives after delete
Input: customer version 7, deletion version 8
Expected: document 101 stays absent after replaying v7
Evidence: tenant-scoped search query + consumer offset/version
Failure: document reappears, or request falsely reports completed
```

Assertions should verify **business/security invariants** and **final steady state**, not just absence of exceptions. In async flows, use bounded deadlines and controlled eventual-state polling rather than arbitrary `Thread.sleep` calls that flake under load.

## 18. Operating and Monitoring Deletion Progress

Multi-target deletion workflows cannot rely on log lines saying `"deleted successfully"`. Track **accepted counts**, pending counts, holds, target error rates, and policy-deadline compliance.

| Metric | What it reveals | Action |
| --- | --- | --- |
| Count of `ACCEPTED/RESTRICTED/PROPAGATING` requests | Growing backlog | Inspect workers, rate limits, scope, and downstream health |
| Age of oldest incomplete request | Risk of breaching policy SLA | Prioritize investigation and escalate to owner |
| Count of `RETRYABLE_ERROR` targets | Which sink fails persistently | Check backoff, connectivity/auth, resilience |
| Count of `NEEDS_REVIEW` targets | Non-retryable failures | Ops review workflow with recorded decisions and ownership |
| Search/cache resurrection rate | Stale events overwriting tombstones | Inspect versioning, consumers, and replay paths |
| CDC/replica lag | Deletes not yet reaching copies | Track offsets/LSNs and active read routing |
| Unprocessed object versions | Base file deleted yet versions/thumbnails remain | Fix inventory and derived-object lineage |
| Overdue backup expirations | Snapshots/archives past retention | Check retention locks and purge permissions |
| Restore drill pass rate | Are deletion replays working? | Block production cutovers until criteria pass |
| Scope-mismatched ID reuse | Duplicate or abusive idempotency keys | Reject, security-alert, and audit callers |

### 18.1. Minimal Operational Logging

Standardized operational event:

```json
{
  "event": "deletion_target_verified",
  "requestId": "6d2c2e6b-19e8-4d42-9a16-5e7a8128a0da",
  "targetType": "SEARCH_INDEX",
  "policyVersion": "data-retention-v5",
  "verification": "query_after_refresh",
  "attempt": 2
}
```

Never put `customer.email`, addresses, file contents, raw SQL parameters, or access tokens into event logs. If `requestId` can link back to a person, bound its retention, access permissions, and joinability. Metric labels should use **target type, outcome, policy**, never per-customer identifiers that explode cardinality.

### 18.2. When Deadlines Pass Without Completion

Never silently mark `COMPLETED` to clear a backlog. Workflows should:

1. Record the blocking target, error category, and attempt count.
2. Distinguish **transient failures**, **valid holds**, **manual intervention**, and **unreachable targets**.
3. Escalate to owners before deadlines, prioritizing halting serving access if policy mandates.
4. Keep minimal evidence of approved exceptions.
5. Retry/reconcile once root causes are fixed and update status truthfully.

A dashboard claiming "99% deletions completed" must define its denominator: requests, targets, objects, or bytes—each means something different. One stalled target holding highly sensitive PII outweighs thousands of deleted cache keys.

### 18.3. Periodic Reconciliation Workflows

Beyond per-request verification, run **reconciliation jobs** to catch resurrection:

```text
Periodically:
  sample/select COMPLETED deletion requests
  → re-check targets prone to resurrection
  → inspect event lag, cache/search state, object versions
  → compare against ledger + policy version
  → open incident/repair if discrepancies appear
```

Never keep full PII in the ledger just for reconciliation; use minimal IDs/generations or protected lookup keys. For backups, run **isolated restore drills** on schedule verifying deletion replay before reopening restored environments.

## 19. Checklist for Designing a Verifiable Deletion Workflow

When adding account closure, data expiration, or copy cleanup, review in order:

1. **Are subject and scope clearly defined?** Tenant, subject type, subject ID, generation, data classes, and requester authority.
2. **Do data inventory and lineage exist?** Primary, child tables, caches, search, object versions, analytics, queues, logs, backups, partners, and derived copies.
3. **Where are retention/holds decided?** Policy versioning, owners, and race protection if holds change mid-flight.
4. **Is soft delete confused with hard delete?** Do hidden columns still hold PII; can any queries skip the filter?
5. **Do foreign keys/cascades match policy?** Are retained records preserved or anonymized instead of wiped?
6. **Which steps commit atomically?** Restriction state, deletion request, target manifest, and outbox in one transaction?
7. **Are concurrent writes fenced?** In-flight requests, async workers, versions/generations, and cache stale-fill races.
8. **Are workers idempotent?** Retries after timeouts/lost ACKs purge exact scope without harming newer generations?
9. **Is state tracked per sink?** `PENDING`, `VERIFIED`, `NEEDS_REVIEW`, approved exceptions, and verification timestamps.
10. **Is logical deletion distinguished from physical erasure?** MVCC/WAL/TOAST/indexes/snapshots/backups explained accurately?
11. **Can search/caches/replicas resurrect data?** Event ordering, tombstones, replica lag, and TTLs addressed?
12. **Does object storage track versions?** Thumbnails, OCR, exports, CDNs, and derived objects included in manifests?
13. **Do partners or ML pipelines hold data?** Clear owners and evidence mechanisms defined?
14. **Do backup retention and restores align?** External deletion ledger outside restore points and replayed before go-live?
15. **How strong is the verification claim?** DB visibility, search query, provider receipt, crypto-erasure, or physical sanitization?
16. **Does the deletion workflow avoid logging PII?** Minimal metadata and restricted access on audit trails.
17. **Are SLOs/deadlines and escalations enforced?** Never fake `COMPLETED` when targets fail or remain pending.
18. **Have failure/concurrency/restore cases been tested?** Stale fills, event replays, hold races, duplicate requests, post-commit crashes.

## 20. Self-Check Questions

**Question 1.** `DELETE FROM customers WHERE id=101` committed. Can you claim customer 101's data is unrecoverable anywhere?

**Hint:** No. The row is invisible under DB query rules, yet copies can remain in WAL, MVCC pages, backups, replicas, caches, search, object storage, and auxiliary sinks.

**Question 2.** Has a record with a non-NULL `deleted_at` truly been deleted?

**Hint:** It proves only soft-delete state; identifying fields often remain in the row. Clarify whether the goal is hiding, restricting use, anonymizing, or removing data.

**Question 3.** Why can a transaction holding an old snapshot delay PostgreSQL from reclaiming dead tuples?

**Hint:** MVCC preserves versions still needed by active transactions/snapshots. Physical reclamation waits, and `VACUUM` is still not secure physical erase.

**Question 4.** Does deleting a Redis key after commit guarantee no stale profile re-enters the cache?

**Hint:** No. A reader may have read before commit and written `PUT` after invalidation. Use version/generation barriers or authoritative checks per contract.

**Question 5.** A search index returned HTTP 200 to a delete request. Should you record `VERIFIED_PHYSICAL_ERASE` immediately?

**Hint:** No. Distinguish request acceptance, refresh/query visibility, disk segments/snapshots, and older replayable versions. Claim only what was proven.

**Question 6.** Why can an outbox event `CustomerDeleted` be delivered twice?

**Hint:** Publishers can crash after broker ACK before marking dispatched. Consumers must be idempotent by event ID/subject generation and reject stale events after tombstones.

**Question 7.** A T1 backup still holds a customer deleted at T2; at T3 you restore T1. What must happen before reopening the API?

**Hint:** Isolate the restored environment, fetch the external deletion ledger, replay pending deletions, and sync/verify auxiliary read paths before go-live.

**Question 8.** Is destroying a single database-wide master key appropriate for deleting one customer?

**Hint:** No when customers share the key. Crypto-erasure needs properly scoped keys, auditing all key copies, and handling plaintext outside the encrypted boundary.

**Question 9.** A partner API replies `"deletion request accepted"`; can you conclude they deleted the data?

**Hint:** Not yet. That may only be an intake receipt. Obtain completion status/attestation matching the contract and scope.

**Question 10.** The same `request_id` arrives again for a different tenant/subject. Should idempotency return the previous receipt?

**Hint:** No. Verify matching scope and fingerprint; reject mismatched ID reuse to prevent deleting the wrong data.

**Question 11.** Is an aggregated report without an email column guaranteed anonymous?

**Hint:** No. Individuals can still be re-identified via IDs, small group sizes, linked tables, or external data; assess contextually.

**Question 12.** Why can a request stay in `PROPAGATING` even though PostgreSQL primary deletion succeeded?

**Hint:** Search, caches, analytics, object versions, partners, and other copies may remain pending or unverified. Completion status must reflect the **entire committed scope**.

**Key takeaway:** **Safe data deletion is a lifecycle workflow with defined scope, retention, transaction boundaries, idempotency, and verification evidence—never just a `DELETE` statement.** Inventory copies, fence stale writes and propagation, track downstream work durably, guard backups/restores against data resurrection, and report completion strictly at the assurance level verified.

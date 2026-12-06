# Restoring Origin Data First, Then Rebuilding Indexes or Derived Models

## 1. Problem: The System Is Back Up, Yet Data Must Be Accurate

In a Java system accessing multiple NoSQL models, business data is often written in one place and represented across several others for fast queries: a MongoDB collection holds orders, Redis keeps latest order status, Cassandra stores per-customer timelines, Neo4j models customer–product relationships, and a search index supports keyword filtering. These read copies may be updated via events, Change Data Capture (CDC), a transactional outbox, or periodic jobs.

When an incident occurs, **you cannot simply restart every store at once and consider recovery done**. If the origin store is restored to 10:00 while Redis or a search index still holds 10:30 updates, users can observe records that do not exist in the restored source. If an old cache is restored after replaying newer events, the cache can overwrite valid data. If data was deleted from the origin for privacy compliance yet an index is rebuilt from an overly old snapshot, deleted records risk reappearing.

The overarching principle of this lesson is to **identify and restore the authoritative source first, then build and publish derived copies from a verified source state**. This ordering is a data dependency relationship, not necessarily a sequential process-startup command: infrastructure or isolated rebuilds may be prepared in parallel, but never serve user reads from a derived copy before it matches the accepted source state.

This lesson belongs to the **Backup and Recovery** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. It focuses on how Java applications using MongoDB, Redis, Cassandra, and Neo4j perform verifiable recovery, covering snapshots, backups, consistency, transactions, indexes, scaling, and error handling.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Identify the **source of truth**, read replicas, caches, indexes, event logs, and distinct authoritative sources per data domain.
2. Build a recovery dependency graph and choose the right recovery point based on RPO, RTO, schema versions, commit times, and retention/deletion rules.
3. Restore origin data, validate integrity, and then rebuild MongoDB indexes, Redis caches, Cassandra query tables, Neo4j graph projections, or search indexes in dependency order.
4. Combine snapshots/backfills with CDC or outbox replay so no changes are missed during rebuilds.
5. Design checkpoints, version guards, tombstones, idempotency, reconciliation checks, and cutover/rollback for Java services.
6. Author runbooks, recovery tests, and quantitative acceptance criteria without declaring success solely because containers restarted.

## 2. Classifying Source vs. Derived Data

A record existing in multiple databases does not make every copy canonical. Determine **who decides the final value**, **who can create/delete records**, and **whether that copy can be reconstructed solely from retained sources**.

| Component | Possible Role | Reliable Recovery Source | When Must It Be Restored First? |
|---|---|---|---|
| MongoDB orders collection | Business transaction source | Valid snapshot/backup, oplog/PITR if available, verified compensating events | Whenever orders are authoritative records |
| MongoDB secondary index | Query structure over the collection | Source records and index specs: fields, uniqueness, collation, partial filter, TTL | After origin data and schema are accurate; unique constraints may need protection during import |
| Redis status cache | Derived copy with TTL | Reading current state from source, or snapshot plus events | After confirming source and TTL rules |
| Redis Streams | Can act as a queue or authoritative event log | Redis backups, retention policies, producer/consumer checkpoint reconciliation | **Before** projections if Streams is the sole remaining event source |
| Cassandra query table | Can act as a read model | Business source plus key design, transformations, and events | After source; if Cassandra is the primary write store, restore Cassandra first |
| Neo4j nodes/relationships | Can be an origin graph or a graph projection | Origin graph backup, or business data and graph-building logic | Depends on actual role; never assume Neo4j is derived by default |
| Search index, vector index | Derived copy for search | Source records, mappings/analyzers, embedding model version, access permissions | After source and index definitions |
| Transactional outbox / CDC log | Change log, potentially mandatory for catch-up | Complete retained log starting from finalized watermark | Must be available before replay begins; never purge early |
| Audit, payment confirmation | Evidence or another authoritative system | Origin recording system, immutable logs, external receipts | Requires separate reconciliation; never treat as rebuildable cache |

**Identification rule:** if wiping an entire store still lets you reconstruct every record, access control, deletion, and version order accurately from other retained sources, that store is **derived** within the scope considered. If not reconstructible, it holds authoritative state requiring independent backup and recovery.

For example, if staff can edit relationships directly in Neo4j and those edits are never written back to MongoDB or an event log, the graph is no longer purely derived. Rebuilding the graph from MongoDB would **lose** those valid edits. Fix the source architecture or treat Neo4j as a separate authoritative source during planning.

### 2.1. Dependency Graph of a Java System

~~~mermaid
flowchart TD
    B[Backup/PITR of business source] --> S[Restore and verify source]
    L[Outbox / event log retained from watermark] --> C[Replay and catch up changes]
    S --> X[Snapshot / backfill at finalized state]
    X --> RM[Redis cache and materialized view]
    X --> CA[Cassandra read model]
    X --> GR[Neo4j graph projection]
    X --> SI[Search / vector index]
    C --> RM
    C --> CA
    C --> GR
    C --> SI
    RM --> V[Reconcile and verify new generation]
    CA --> V
    GR --> V
    SI --> V
    V --> P[Switch read routing / publish recovery]
~~~

This diagram uses MongoDB orders as the example source; in other systems, swap node **S** to Cassandra, Neo4j, Redis, or another service if that holds authoritative data. With multiple origin sources, draw one dependency graph per aggregate or domain, specifying recovery points and cross-domain constraints to reconcile.

### 2.2. Distinguishing Four Consistency Levels During Recovery

| Guarantee Needed | Verification Question | Example |
|---|---|---|
| **Source integrity** | Were transactions committed before the recovery point preserved intact? | An order and its outbox event coexist, with zero half-written records |
| **Transformation consistency** | Do projections apply the right schema and mapping logic? | `PAID` status in MongoDB appears as `PAID` in Redis, not `CREATED` |
| **Version/order consistency** | Can old events overwrite newer state? | Version 41 is not replaced by event version 40 |
| **Publication consistency** | Do clients see projections from misaligned timestamps? | Composite APIs do not return new search results alongside stale detail views |

No single-database restore automatically ensures all four levels across a multi-store architecture. Design synchronization boundaries or accept bounded, measurable eventual consistency.

## 3. Selecting the Recovery Point and RPO/RTO Criteria

**RPO (Recovery Point Objective)** is the maximum acceptable data loss measured in time or event count. **RTO (Recovery Time Objective)** is the deadline for the service to resume at its committed operational level. The two differ: restoring rapidly from a very old backup may meet RTO while breaching RPO; restoring the newest data too slowly may meet RPO while breaching RTO.

Example ordering system specification:

- Origin data RPO ≤ **5 minutes** for classified failures.
- Order details API ready within **30 minutes**; search and analytics allowed to recover later, within **90 minutes**, provided the UI clearly discloses degraded limitations.
- Payment records reconciled against the payment provider because external confirmations do not automatically roll back upon database restore.
- Legally mandated data deletions must not reappear simply because an old snapshot still held those records.

Numbers here are **purely SLO examples**; substitute your product's objectives.

### 3.1. Defining a Clear Recovery Milestone

Do not just log "restored from last night's backup." Record a **recovery manifest** containing:

~~~yaml
recovery_id: order-recovery-2026-example
source_domain: orders
source_store: mongodb
backup_id: snapshot-2026-example
backup_verification: checksum-and-restore-test-passed
recovery_point_utc: "2026-11-28T10:00:00Z"
source_schema_version: 12
projection_schema_version: 8
projection_generation: rebuild-g42
event_log_start: retained-from-or-before-source-watermark
event_log_high_watermarks:
  partition_0: 89310
  partition_1: 52900
restrictions:
  writes: gated-during-restore
  reads: source-only-until-cutover
acceptance:
  no_duplicate_business_ids: true
  no_deleted_record_resurrection: true
  projection_lag_seconds_max: 30
~~~

This manifest is illustrative, not a format mandated by MongoDB or Kafka. **Watermarks must denote meaningful positions in the event source**: log sequence numbers, outbox sequences within guaranteed ordering scope, valid CDC resume tokens, or per-partition offsets. UTC timestamps are strictly reference info; concurrent writers can exhibit clock skew or commit out of wall-clock order.

A partitioned topic **lacks a single global offset**. If events spread across four partitions, the recovery checkpoint is a **vector of four offsets**, and completion criteria must hold for every partition. For dependencies across aggregates in multiple partitions, use barriers, business versions, or dependency reconciliation rather than inferring total order from offsets.

### 3.2. Restoring Multiple Independent Sources

If a system keeps MongoDB orders, a Cassandra ledger, and Neo4j permissions as separate origin stores, restoring each database to the same wall-clock timestamp **does not guarantee** a cross-system transactionally consistent snapshot. Without a shared cross-store transaction protocol, observation and commit times can diverge.

Reasonable steps:

1. Identify **per-domain authoritative sources** and irreversible external transactions (payments, shipping, emails).
2. Choose a **provable** recovery point per domain, documenting skew and dependencies.
3. If a transaction succeeded in system A while its event to system B was lost, use outbox/audit logs or reconciliation to backfill per business rules.
4. Where evidence is insufficient, flag the transaction for manual review rather than assuming "failed" and re-executing blindly.

## 4. Before Restoring: Freeze Write Paths and Preserve Evidence

Sequencing prior to modifying data determines recoverability and forensic clarity.

### 4.1. Preventing Error Propagation Through Projections

When origin corruption is suspected or rolling back to an earlier point:

- Block or queue **business write paths** per operational decision; clarify handling for in-flight requests and events.
- Pause **CDC/outbox consumers and backfill jobs** that might push new or corrupt mutations into live targets; preserve checkpoints and replayable log ranges.
- Retain **backups, change logs, transaction evidence, audits, and manifests** used for reconciliation. Never shorten retention out of habit right after restoring.
- Expose read-only, degraded, or unavailable states for dependent APIs instead of returning 200 OK with unverified data.
- Separate recovery accounts and environments from production when running drills or inspecting snapshots to avoid dangerous commands hitting live stores.

In multi-tenant systems, determine whether the fault affects one tenant, one partition, or the entire cluster. Restoring one tenant from an older snapshot requires reconciling updates and deletes after that point; never overwrite unrelated tenants simply because they share a database.

### 4.2. Assessing Whether a Backup Is Truly Usable

Check usability beyond mere file existence:

| Check | Required Evidence |
|---|---|
| Backup completeness | Required snapshots, incrementals, WAL/oplog/commitlogs present from the chosen point |
| Consistency | Application-consistent backup or supported recovery mechanism; clear transaction boundaries |
| Data integrity | Checksums, object manifests, counts, recent test-restore passes |
| Compatibility | Backup format compatible with engine, extensions, drivers, schemas/migrations |
| Permissions and secrets | KMS decryption keys, TLS certs, credentials, policies, IAM/ACLs, restore rights |
| Addressing and topology | Replica/cluster/shard mappings, node names, DCs, RF, replication, and capacity |
| Deletions | Tombstones, erasure requests, suppression lists from trusted sources |
| CDC/catch-up | Logs retained from at or before the snapshot watermark with zero unexplained gaps |

**A backup with valid checksums can still be wrong for business recovery**: a snapshot may have been captured after a bug accidentally deleted data; a full backup may lack logs needed for PITR. Selecting the recovery point must rely on application evidence, not file health alone.

## 5. Phased Plan with Acceptance Gates

| Phase | Purpose | Gate to Advance |
|---|---|---|
| 0. Investigate & isolate | Block corrupt writes, preserve copies and logs | Incident scope, sources, RPO/RTO, and recovery manifest finalized |
| 1. Restore source | Restore into isolated/green env; apply PITR and matching schema | Source passes data integrity, relationship, and business constraint checks |
| 2. Prepare projection baseline | Create new generation, configure mappings, indexes, constraints | New target ready for backfill, unpublished to production reads |
| 3. Backfill & CDC catch-up | Build derived copy from source, apply post-snapshot mutations | Zero gaps, checkpoints confirmed, lag within threshold |
| 4. Reconcile | Compare source vs. projections, verify deletes/ACLs/errors | Skew bounds and canary tests pass per use case |
| 5. Cutover | Shift read paths incrementally, open controlled writes | APIs, data, and monitors meet criteria; rollback decision ready |
| 6. Observe & close | Watch for stale/duplicate/lag issues, archive evidence, postmortem | SLOs stable; logs, checkpoints, and versions retained per policy |

Use **blue/green** or **generation-based rebuilds** for derived copies: construct the new generation alongside the serving one, verify it, then flip pointers/aliases. This avoids periods where users query a half-built index containing 30% of records. If memory/storage prevents running two generations, enforce read locks or explicit degraded mode.

### 5.1. Distinguishing Two Strategies During Rebuilds

**Strategy A — Temporary write freeze:** after restoring the source, block business writes and keep state steady throughout backfill/validation/cutover. Easier to prove consistency, at the cost of longer RTO and write downtime.

**Strategy B — Source continues accepting writes:** retain durable change logs **starting before the snapshot watermark**, backfill onto the new generation, then replay/catch up to a finalized watermark. Requires handling concurrency between backfill and CDC, deletions, version guards, and per-key ordering. Strategy B scales better yet demands stricter preconditions; if needed logs truncate, you must resnapshot or apply provable reconciliation proving zero missed updates.

## 6. Restoring Origin Data: Data First, Query Features Second

### 6.1. Logical Order Differs from Physical Operation Order

"Source first, indexes second" is a **correctness dependency order**. Many physical database backup tools restore data pages, secondary indexes, and metadata together as part of one physical restore; there is no universal rule forcing you to drop existing indexes and rebuild them. In logical restores, collections, schemas, or unique constraints may need creation **before or during import** to uphold data constraints.

What is mandatory is **never publishing an index or derived copy built from an unverified/unrestored source**, and never using index outputs to "prove" source validity.

### 6.2. When Origin Is MongoDB

If MongoDB holds primary order writes:

1. Rely on backup/PITR tooling **matched to your deployment model** (replica set, sharded cluster, or managed service). Never combine dumps from different shards at different times and treat them as a cross-cluster snapshot.
2. Verify source collection states, document counts, unique business keys, permissions, schema validation, transaction invariants, and related collections like outbox.
3. Verify recoverability of **committed** writes per chosen write concern and journaling/backup policies; reconcile ambiguous transaction outcomes by business key.
4. Confirm replica set elections, replication lag, and read preferences if reading from secondaries. Do not mistake a lagging secondary for lost data.
5. Only after the source is verified, recreate missing/broken indexes from versioned manifests or reviewed migrations; verify unique, partial filter, collation, TTL, sparse, text/wildcard indexes, and critical query plans.

Example recreating order-lookup indexes (MongoDB Sync Driver):

~~~java
MongoCollection<Document> orders = database.getCollection("orders");

// Business key must be truly unique within tenant scope.
orders.createIndex(
    Indexes.ascending("tenantId", "orderId"),
    new IndexOptions().unique(true).name("ux_tenant_order"));

// Query path for viewing a customer's history.
orders.createIndex(
    Indexes.compoundIndex(
        Indexes.ascending("tenantId", "customerId"),
        Indexes.descending("createdAt")),
    new IndexOptions().name("ix_customer_history"));
~~~

This assumes imports for `Document`, `MongoCollection`, `Indexes`, and `IndexOptions`, with `database` connected to `MongoDatabase`. This builds **secondary indexes on existing data**, not backup restoration. Before building unique indexes, check for and resolve duplicate records per business policy; duplicates cause MongoDB to reject index builds. Large indexes consume CPU, I/O, and temp space; schedule build timing/traffic around RTO.

**Caution with TTLs:** once a TTL index is restored, records with expired timestamps can continue being deleted asynchronously by the TTL monitor. During investigations or reconciliation, understand TTL impact before re-enabling; never assume "not gone yet" means still valid.

### 6.3. When Origin Is Cassandra

If Cassandra is authoritative, do not wipe the keyspace and reload it like a projection. Follow **version- and topology-supported** snapshot/SSTable/commitlog/PITR procedures, paying attention to:

- **Schema prior to or matching data restore:** partition/clustering keys, UDTs, table options, compaction, TTL, replication strategy, and DCs must align.
- **Replication and repair:** verify RF, token ownership, node state, schema agreement, and replica recovery workflows. A node showing `UN` does not guarantee all partitions have converged replicas.
- **Tombstones and GC:** resurrecting records from an old snapshot when deletes/tombstones on other replicas already compacted past grace periods risks **zombie data**. Never mix snapshots/replicas from misaligned times arbitrarily; follow Cassandra restore/repair rules.
- **Write timestamps and TTL:** Cassandra uses last-write-wins by write timestamp on many mutations. Backfilling with fresh timestamps does not preserve business version order; delayed events carrying older payloads can overwrite newer state.
- **Consistency levels:** test reads/writes at production CLs (`LOCAL_QUORUM`, `QUORUM`, ...); never weaken to `ONE` during acceptance tests without disclosure.

Only after confirming Cassandra has recovered accurate source state should you build other query tables or downstream pipelines. If a table is designed purely as a projection and fully backfillable, rebuild it separately as described in Section 12.

### 6.4. When Origin Is Neo4j

If relationships, permissions, or graph topology are core business state, use backup/restore mechanisms supported by your version and edition. Post-restore:

- Confirm node/relationship counts by label/type and invariants: no permission edges pointing to invalid nodes, unique business keys, proper cardinality.
- Verify schema constraints, indexes, record types, and cluster/routing info.
- Use transactions and appropriate **bookmarks** when verifying read-after-write via Neo4j Java Driver in clusters; an open Bolt port does not mean reads observe the latest transaction.
- Restore relevant audit or event logs if they are the only input explaining past permission changes.

Conversely, if the graph builds solely from MongoDB/Cassandra, avoid prioritizing restoring an old graph backup; regenerating a fresh graph generation from source and reconciling is often safer.

### 6.5. When Origin Is Redis

Redis is not always just a cache. A system may use Redis Streams, sorted sets, or key-value pairs as a primary write store for a domain. In that case, use proper backup mechanisms (RDB/AOF, persistence/replication policies, offsite copies) to restore **authoritative values** before building derived views.

When Redis is solely a cache, **clearing or isolating a fresh cache generation namespace** and repopulating from source is usually preferable; restoring caches from old backups seldom aids correctness checks and risks resurfacing expired or deleted entries. Never run `FLUSHALL`/`FLUSHDB` on shared multi-app Redis instances without strict scoping—use namespaces/generations/prefixes or dedicated instances.

## 7. Verifying the Source Before Rebuilding from It

Never rely on total record count as the sole oracle. Two datasets both holding 1 million documents can differ across tens of thousands of payloads, permissions, and links.

| Verification Group | Order Example | Action on Failure |
|---|---|---|
| Completeness | Order counts by tenant, day, status vs. manifest/ledger | Halt publishing; revisit backup and recovery point |
| Uniqueness | Unique `(tenantId, orderId)`; unique outbox `eventId` | Determine if restore/replay caused duplicates or source already had them |
| Atomicity | Created orders have mandatory outbox events; zero partial transactions | Classify transaction outcomes and apply business fixes |
| Relations | Customers exist, foreign references valid per model, zero orphan graph edges | Restore dependent sources or flag records for repair |
| Time/version | Valid versions, `updatedAt`, state transitions; no state regression | Reconcile against event/audit logs to pick correct version |
| Deletes & privacy | Confirmed deletes/erasures remain applied; tenant ACLs intact | Block reads; reapply deletions/suppressions from authoritative source |
| Serviceability | Health, replica quorum, core access-pattern queries, latency within limits | Hold consumers/backfill until source stabilizes |

Reconciliation **can use canonical hashes** per partition/tenant or ID range: hash business fields after standardizing field order, timestamp/decimal formatting, null representation, and schema version. Hashing raw JSON bytes from two different drivers can differ despite identical semantics; never leak PII in unprotected logs or hashes.

Verification metrics must link to external evidence: backup manifests, audits, ledgers, external providers, CDC logs, or source snapshots. Computing aggregates solely from the newly restored DB and comparing against itself checks only internal self-consistency, proving neither RPO nor zero data loss.

## 8. Rebuilding from Snapshots and Replaying Changes: Closing the Gap

Suppose a database restores to a steady state **S0** and resumes accepting orders. Scanning 20 million documents into Redis/Cassandra can take hours. Meanwhile, users keep updating order statuses. A read replica built solely from the initial scan becomes **stale before the rebuild even finishes**.

Standard solutions combine two paths:

- **Backfill/snapshot:** read complete authoritative state at a consistent point to populate a new projection generation.
- **Change stream/outbox replay:** apply changes occurring after that point while respecting ordering scope, business keys, and version rules.

Never open a source cursor first and start capturing events afterward without a **shared boundary**; mutations occurring between the two steps can vanish permanently. In a CDC pipeline, ensure logs are retained **from before or at the snapshot watermark**, with clear criteria identifying which records entered the snapshot so replay misses nothing.

### 8.1. Safe Timeline

~~~mermaid
sequenceDiagram
    participant A as Source of truth
    participant L as Durable change log
    participant B as Java backfill worker
    participant P as Projection generation G42
    participant R as Reader
    Note over A,L: Establish snapshot S0 at watermark W0
    A-->>L: Write events after W0, retain log
    B->>A: Scan snapshot S0 by page/partition
    B->>P: Upsert snapshot by business key/version
    L-->>B: Replay events after W0, overlap allowed
    B->>P: Apply-if-newer, delete/tombstone, idempotent
    Note over B,P: Wait for checkpoints on all partitions to reach barrier W1
    B->>P: Reconcile source and projection, check ACL/deletes
    B->>R: Switch reads to G42 once acceptance passes
    R->>P: Read published generation
~~~

Example correct flow:

1. Identify **W0**, the log position matching the restored snapshot, or a provable barrier losing zero updates. Extend log retention across the rebuild window.
2. Provision empty target generation **G42** with schemas/constraints, isolated from serving **G41**.
3. Backfill state **S0** by partition or keyset, carrying **businessId**, **version**, and deletion/expiration flags per record.
4. Replay **all valid events** from boundary **W0**, permitting overlap at the start. Every sink must apply idempotently; older events must never overwrite newer record versions.
5. Upon backfill completion, fix **W1** per partition and wait for sinks to acknowledge all events through **W1**. Under continuous logs, use a brief write pause or a **barrier event** for a crisp read cut.
6. Reconcile **G42** against source and logs, then publish **G42**. Ongoing events continue updating **G42** via production consumers.

**When recovering to undo corrupt writes**, do not blindly replay every event after **W0**. Events inside the fault window may carry the very operations that broke the source. Determine the **allowable subset of events** using business/audit evidence, logging dropped, repaired, or manually handled events. Technical event delivery success does not mean its business effect remains valid post-recovery.

### 8.2. Why Snapshots and CDC Cannot Be Stitched by Timestamp Alone

A transaction may start at 09:59:59 and commit at 10:00:03. If the snapshot cuts at 10:00:00 and a consumer filters events with timestamps > 10:00:00 stamped at start time, that transaction can be skipped. Furthermore, services experience clock skew, events can publish asynchronously after transactions, and retries arrive late.

**Reliable ordering** typically uses:

- MongoDB change stream tokens/cluster times within supported stream and topology scope;
- outbox sequences or per-aggregate versions paired with transaction commit boundaries;
- positions in a durable log, such as per-partition Kafka offsets;
- bookmarks/commit references or engine-guaranteed changelogs per documentation.

A MongoDB change stream resume token **is not a permanent identifier and is not guaranteed to remain usable after restoring MongoDB**. Validity depends on oplog history, topology, resume history, and restore method. After PITR or cluster rebuilds, verify whether tokens still align with source logs; otherwise use externally persisted change logs, robust reconciliation, or a guarded resnapshot. Never reuse a token from a replaced cluster and assume it resumes cleanly on a new one.

### 8.3. Per-Aggregate Order vs. Global System Order

An `orderId` belongs to one aggregate. When change streams for the same `orderId` route consistently to one partition, processing sequentially per partition enforces monotonically increasing versions. However, **version 14 of order A is not globally newer than version 13 of order B**. Never use one `globalVersion` across all orders unless the source truly provides a global total order.

If version 17 arrives before version 16 due to retries/rebalances:

~~~text
Source: Order O-1, version 17, status PAID
Arriving at G42: 15 (CREATED), 17 (PAID), 16 (CONFIRMED)
Expected result: version 17, PAID
Wrong result: version 16, CONFIRMED
~~~

**Full-state events** can be ignored when version < target state. **Delta events** (e.g., increment balance by 10) cannot simply skip a missing version and apply the next; they must wait, replay, or reconcile full state. Gap handling depends on event semantics. For money and inventory, maintain a ledger or authoritative source rather than relying solely on cache versions.

### 8.4. Handling Deletions During Rebuilds

Suppose snapshot **S0** contains customer C1, followed later by a DELETE event at version 25. A slow backfill worker may write the customer from snapshot **S0** after the consumer already processed the DELETE. If the sink performs unconditional upserts, **the deleted record resurrects**.

Apply both defenses:

1. **Version guard:** operations with versions lower than already-processed versions do not alter projections; DELETEs carry versions too.
2. **Durable tombstones or deletion ledgers:** record that C1 was deleted at version 25 for longer than any old snapshot/source could replay. Never purge tombstones while old workers or snapshots could still write.

For personal-data erasure requests, **prioritize deletion compliance**: backups may still retain older records, so apply deletion suppression before publishing any restored environment and verify zero erased records appear in any readable projection. Retaining minimal deletion proof must comply with product privacy policies; never turn tombstones into new full PII copies.

## 9. Data Contracts for Rebuildable Projections

To make recovery technically solvable, every record and event needs stable identifiers and meaningful versions.

| Field | Meaning | Example |
|---|---|---|
| tenantId | Prevents cross-tenant data mixing | shop-01 |
| businessId | Stable identifier serving as upsert/delete key | order-42 |
| aggregateVersion | Monotonic sequence per aggregate | 17 |
| eventId | Deduplication key for event delivery | evt-8c12 |
| schemaVersion | Rules for parsing payload | 3 |
| occurredAt / committedAt | Investigation timestamps; never replaces commit order | 2026-11-28T10:02:00Z |
| operation | UPSERT, DELETE, or explicit business type | OrderPaid |
| sourcePointer | Source/log reference for auditing | partition 2 / offset 1902 |
| generation | Materialized view generation being built | G42 |

Treat **aggregateVersion** as authoritative per business key. Generating versions from unsynchronized clocks across multiple JVMs is not reliable ordering. In MongoDB, update the record and insert into the outbox within the same transaction; on other stores, use conditional/atomic writes within supported scope.

### 9.1. Example Order Source and Derived Views

~~~json
{
  "_id": {"$oid": "6560e3d3d1a37a392cb01324"},
  "orderId": "order-42",
  "tenantId": "shop-01",
  "customerId": "customer-7",
  "status": "PAID",
  "totalCents": 125000,
  "version": 17,
  "updatedAt": "2026-11-28T10:02:00Z",
  "deleted": false
}
~~~

Derived representations may include:

- Redis hash **cache:G42:shop-01:order-42** storing status, `totalCents`, version, and delete flag.
- Cassandra table **orders_by_customer_v42**, partitioned by tenant/customer for fast history reads.
- Neo4j **OrderProjection** node and **PLACED_BY** edge linking to the customer.
- Search index **orders_v42** with versioned mappings and composite document ID from `tenantId`/`orderId`.
- MongoDB secondary indexes on the origin collection: `tenantId`/`orderId`, `customerId`/`createdAt` for source queries.

Ensure source correctness before worrying about caches: if `PAID` in MongoDB reflects only part of a payment flow whose external ledger mismatches, accurately rebuilding from MongoDB still reproduces an **unreconciled business state**.

### 9.2. Full-State Snapshots vs. Sparse Events

For rebuilding from scratch, snapshots must hold enough fields for all required projections, or allow querying the source during construction. A "status changed" event lacking `customerId`/`totalCents` suffices to update an existing cache yet **cannot rebuild a projection** if the snapshot omits origin fields.

Three clear options exist:

1. From a **full-state** source, run full backfill followed by delta events for catch-up.
2. Use a complete **event sourcing log** with schema evolution to replay from inception; logs must be intact from inception or a valid snapshot.
3. Combine a watermarked snapshot with a **gap-free** log stream starting at that watermark.

Never mix approaches casually. If logs between W0 and W1 are missing while the source keeps mutating, you cannot claim an accurate projection from one scan plus recent events.

## 10. Java Backfill: Bounded Memory, Checkpoint After ACK

This example reads pages from a **restored, steady MongoDB source** and updates projections via a sink implementing **applyIfNewer**. Code focuses on scan loops and checkpointing without coupling to one sink SDK; `ProjectionSink` and `CheckpointStore` are application-implemented adapters.

### 10.1. Backfill Against a Steady Source

~~~java
import com.mongodb.client.FindIterable;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.types.ObjectId;

import java.util.Objects;

record OrderView(
        String tenantId,
        String orderId,
        String customerId,
        String status,
        long version,
        boolean deleted) {}

interface ProjectionSink {
    // Returns only after target confirms idempotent upsert/delete.
    void applyIfNewer(String generation, OrderView view);
}

interface CheckpointStore {
    ObjectId lastCompletedId(String generation);
    // Must persist durably; call only after all mandatory sinks ACK.
    void saveCompletedId(String generation, ObjectId id);
}

final class MongoOrderBackfill {
    private static final int PAGE_SIZE = 500;

    private final MongoCollection<Document> source;
    private final ProjectionSink sink;
    private final CheckpointStore checkpoints;

    MongoOrderBackfill(MongoCollection<Document> source,
                       ProjectionSink sink,
                       CheckpointStore checkpoints) {
        this.source = Objects.requireNonNull(source);
        this.sink = Objects.requireNonNull(sink);
        this.checkpoints = Objects.requireNonNull(checkpoints);
    }

    void rebuild(String generation) {
        ObjectId lastId = checkpoints.lastCompletedId(generation);

        while (true) {
            var filter = lastId == null
                    ? new Document()
                    : Filters.gt("_id", lastId);

            FindIterable<Document> page = source.find(filter)
                    .sort(Sorts.ascending("_id"))
                    .limit(PAGE_SIZE)
                    .batchSize(PAGE_SIZE);

            int processed = 0;
            try (MongoCursor<Document> cursor = page.iterator()) {
                while (cursor.hasNext()) {
                    Document doc = cursor.next();
                    ObjectId currentId = doc.getObjectId("_id");
                    OrderView view = new OrderView(
                            doc.getString("tenantId"),
                            doc.getString("orderId"),
                            doc.getString("customerId"),
                            doc.getString("status"),
                            doc.getLong("version"),
                            Boolean.TRUE.equals(doc.getBoolean("deleted")));

                    sink.applyIfNewer(generation, view);
                    checkpoints.saveCompletedId(generation, currentId);
                    lastId = currentId;
                    processed++;
                }
            }
            if (processed == 0) {
                return;
            }
        }
    }
}
~~~

**Mandatory preconditions for this example:**

- Collection uses `ObjectId` for `_id`, `version` is stored as `long`, and data does not mutate during scanning; adapt accordingly if `_id` is UUID/String. The source must be an isolated restored state or an appropriate consistent snapshot.
- Checkpoints save **after** sink ACKs. If the process crashes between apply and checkpoint save, the record replays and the sink **must be idempotent**. Saving checkpoints before ACKs risks permanently dropping records on crashes.
- When writing to Redis, Cassandra, and Neo4j, advance **per-target** checkpoints only when each target ACKs, or maintain a coordinated manifest reflecting each target accurately. One shared checkpoint saved before every target completes loses updates on slower targets.
- Never scan an actively mutating collection with `_id > lastId` and assume it yields a global snapshot. Updates/deletes on documents with `_id` below the cursor are missed; rely on **CDC starting before W0** and version guards instead.
- To optimize throughput, checkpoint per page rather than per record, provided all items in the page ACKed and replay is idempotent. You can shard scans across tenants or `_id` ranges without overlapping or leaving gaps between workers.

The code illustrates the **backfill path** only; it does not perform PITR, take snapshots, run CDC, orchestrate cutover, or enforce erasure rules. Those steps belong to subsequent sections.

### 10.2. Budgeting Memory and Rate

Suppose each deserialized document averages 3 KiB; a 500-record page takes at least ~1.5 MiB for payloads. Actual memory usage is higher due to `Document`, `String`, network buffers, sink structures, and GC overhead; **measure actual heap/RSS** rather than treating back-of-the-envelope math as a hard cap.

Inside read/write loops, control:

- Page size, batch write size, and concurrent open transactions/sessions.
- Total unacknowledged payload bytes, listener/consumer queues, and retry durations.
- Source throughput throttling so backfill does not spike p99 on user-facing APIs.
- Backpressure: slow down reading when sinks lag; never buffer unbounded results or accumulate all `Future`s in an unbounded list.
- Advance partition checkpoints only once **all writes are acknowledged**, not merely enqueued locally.

A modest, restartable worker with meaningful progress checkpoints is far more reliable than a blazing-fast job that restarts from zero on every failure.

## 11. Redis: Cache Generations, Versions, and Tombstones

When Redis serves as a cache, creating a fresh generation namespace **G42** lets clients keep reading the existing generation (unless revoked due to bad data) and switch pointers after reconciling **G42**. If the old cache holds corrupt or sensitive data, fall back temporarily to source or disable caching during rebuilds.

### 11.1. Preventing Stale Events from Overwriting Newer State

A Redis Lua script on one hash can check versions and update state atomically on **a single key**:

~~~lua
-- KEYS[1]: key namespaced by generation and tenant
-- ARGV[1]: aggregateVersion >= 0
-- ARGV[2]: new status (unused when isDelete = 1)
-- ARGV[3]: "1" if DELETE, otherwise "0"
local key = KEYS[1]
local incoming = tonumber(ARGV[1])
if not incoming then
  return redis.error_reply("INVALID_VERSION")
end

local previous = tonumber(redis.call("HGET", key, "version") or "-1")
if incoming <= previous then
  return 0
end

redis.call("HSET", key, "version", incoming)
if ARGV[3] == "1" then
  redis.call("HDEL", key, "status")
  redis.call("HSET", key, "deleted", "1")
else
  redis.call("HSET", key, "status", ARGV[2], "deleted", "0")
end
return 1
~~~

Example:

~~~text
cache:G42:shop-01:order-42
  version = 17
  status  = PAID
  deleted = 0

event version 16 -> returns 0, keeps PAID
event version 18 DELETE -> version=18, deleted=1, removes status
event version 17 UPSERT -> returns 0, keeps tombstone version=18
~~~

In Redis Cluster, this script touches a single key and avoids multi-slot transactions; if adding separate version/ledger keys, ensure co-accessed keys share the **same hash slot** or adjust the design. Lua guarantees atomic execution within Redis's interleaving model; it **does not** automatically provide durability across restarts or prevent losing acknowledged writes on asynchronous failover.

**Critical warning:** if a TTL expires the entire hash holding the version, stale events arriving after expiry could recreate corrupt state. Therefore:

1. While building an unpublished generation, retain versions/tombstones throughout the replay and validation window.
2. If cache values require TTLs, maintain a **version guard/deletion ledger** sufficiently long in a durable store, or bump epochs/generations to isolate all older events.
3. Derive derived TTLs from **business `expiresAt`** or justified cache policies—never accidentally reset full lifespans on every backfill.
4. On cache reads, treat `deleted=1` records as **non-existent**, even while metadata stays to block resurrection.

### 11.2. Restoring TTLs Relative to Real Time

Suppose a session has `expiresAt=10:30 UTC`, the snapshot was at 10:00 UTC, and the system rebuilds at 11:00 UTC. Loading it with a fixed 30-minute TTL would resurrect an expired session for another half hour.

Compute:

~~~text
remainingTtl = max(0, expiresAt - currentTime)
if remainingTtl == 0:
    do not load active session into cache
else:
    load with TTL based on remainingTtl
~~~

However, **do not equate cache TTL with business lifespan**: you might cache order status for 5 minutes even though the order lives for years. Separate **business expiry** (enforced at the source) from **cache eviction TTL** (performance tuning). MongoDB TTL indexes and Cassandra TTLs also have engine-specific behaviors—records do not always vanish at the exact millisecond of `expiresAt`.

### 11.3. Do Not Blindly Prewarm All of Redis

Caches are built to tolerate misses. Preloading the entire dataset can waste hundreds of GiB of RAM, overload the source, or trigger an eviction storm after cutover. Prefer:

- Safe cache-aside: misses read from verified source and repopulate with version guards.
- Rate-limited, prioritized prewarming of hot keys within RAM budgets.
- Jittering TTLs rather than giving all keys identical expirations that trigger a **cache stampede**.
- Monitoring hit ratio, miss p99, evictions, memory, and replication lag, throttling warm-up if the source saturates.
- Keeping the old cache namespace temporarily for controlled rollback if clean and deletion-compliant.

If using Redis Streams as a source log, never substitute cache-aside for stream restoration. Retention, consumer groups, pending entries, acknowledgments, and idempotency must be restored and reconciled as an authoritative component.

## 12. Cassandra: Rebuilding Query Tables from Source and Handling Write Order

NoSQL modeling often denormalizes data to serve specific queries. For instance, Cassandra table **orders_by_customer** is maintained from the order source to query per-customer daily histories.

### 12.1. Designing the Recovery Table

~~~sql
CREATE TABLE orders_by_customer_v42 (
    tenant_id text,
    customer_id text,
    day_bucket date,
    order_id text,
    status text,
    total_cents bigint,
    aggregate_version bigint,
    PRIMARY KEY ((tenant_id, customer_id, day_bucket), order_id)
);
~~~

Illustrative design: each customer/day_bucket forms a partition; production models must size orders per partition, data growth, date queries, pagination, and load balance. Never pick an arbitrary partition key solely for even distribution if queries require tenant/customer lookups.

A write reconstructing from source:

~~~sql
INSERT INTO orders_by_customer_v42 (
  tenant_id, customer_id, day_bucket,
  order_id, status, total_cents, aggregate_version
) VALUES (?, ?, ?, ?, ?, ?, ?);
~~~

This statement **does not block** lower-version events from overwriting higher versions. Cassandra resolves conflicts via cell-level write timestamps and does not treat `aggregate_version` as a causal guard. Therefore, serialize consumers per aggregate or apply appropriate conditional checks alongside a unified backfill/replay strategy.

### 12.2. Avoiding Write Timestamp Conflicts

A dangerous bug:

1. Today's backfill writes source version 10 into Cassandra, receiving a large current write timestamp.
2. CDC version 11 replays from an older log using the **event's original timestamp**, which is smaller than the backfill mutation's timestamp.
3. Cassandra keeps version 10 due to its higher write timestamp, even though business version 11 is newer.

Never assume a stored `aggregateVersion` column protects versions automatically. Choose an explicit mechanism:

- Route all updates for a key through a single ordered writer/partition using consistent timestamp rules;
- Encode monotonic versions into write timestamps **only when representation bounds and mappings are provably safe**, handling equal versions, deletes, and TTLs properly;
- Use conditional LWT/CAS where contention demands it, accepting the cost; or
- Build the new table while source writes are paused, opening consumers only after backfill finishes with gapless log retention and non-overlapping replay.

**LWT does not provide general multi-partition ACID transactions**, and logged batches do not replace version synchronization across concurrent writers. Deletions in Cassandra create tombstones; mixing old backup data or stale write timestamps with already-compacted replicas can resurrect data unless proper restore/repair procedures are followed.

### 12.3. Ensuring Throughput and Consistency

With the Java Cassandra Driver, use prepared statements, proper paging/`AsyncResultSet`, accurate local datacenter, bounded outstanding requests, and explicit consistency levels. Never read a huge Cassandra table using an **unbounded `SELECT *`**; design token-range/partition scans, rate limits, checkpoints, and compaction awareness.

When Cassandra tables are projections, build a separate **_v42** table rather than mutating the live `v41` table serving reads. After acceptance, switch Java queries via controlled config or repository routing. Cassandra lacks search-engine-style alias swaps; table switching/routing must be engineered at the application layer.

## 13. Neo4j: Rebuilding Nodes and Relationships by Business Keys

When the graph is a projection, rebuilds must preserve not just node counts but relationship correctness: right tenants, right edge types, zero business-orphan edges, zero revoked access paths, and zero duplicate edges from replay.

### 13.1. Preparing Constraints Before Loading

In Neo4j 5.x, example schema for a new graph projection:

~~~cypher
CREATE CONSTRAINT order_projection_unique_v42 IF NOT EXISTS
FOR (o:OrderProjectionV42)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;

CREATE CONSTRAINT customer_projection_unique_v42 IF NOT EXISTS
FOR (c:CustomerProjectionV42)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;
~~~

Labels can embed versions or reside in a separate database per policy. Versioned labels are **not mandatory** for every system; the goal is isolating rebuilds from live serving graphs.

Example upserting an order and linking to its customer:

~~~cypher
MERGE (o:OrderProjectionV42 {
  tenantId: $tenantId,
  orderId: $orderId
})
ON CREATE SET o.version = -1
WITH o
WHERE o.version < $version
SET o.version = $version,
    o.status = $status,
    o.deleted = false
WITH o
MERGE (c:CustomerProjectionV42 {
  tenantId: $tenantId,
  customerId: $customerId
})
MERGE (o)-[:PLACED_BY]->(c);
~~~

The `o.version < $version` predicate prevents version overwrites under **single-writer-per-aggregate** or serialized execution. **Do not assume this Cypher statement alone gives strict compare-and-set across concurrent writers**: examine transaction isolation, lock contention, retries, and writer coordination. If concurrent events can arrive from multiple workers, enforce stronger synchronization (e.g., single ordered worker per key or controlled update locking).

To handle DELETEs, keep a lightweight tombstone node `(tenantId, orderId, version, deleted=true)` to block stale events while detaching projection edges in the same transaction. Hard-delete tombstones only after all replayable history is processed or a durable external deletion ledger covers them.

### 13.2. Calling from the Neo4j Java Driver

~~~java
try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    session.executeWrite(tx -> {
        tx.run(
            """
            MERGE (o:OrderProjectionV42 {
              tenantId: $tenantId, orderId: $orderId
            })
            ON CREATE SET o.version = -1
            WITH o WHERE o.version < $version
            SET o.version = $version,
                o.status = $status,
                o.deleted = false
            """,
            Values.parameters(
                "tenantId", view.tenantId(),
                "orderId", view.orderId(),
                "version", view.version(),
                "status", view.status()))
            .consume();
        return null;
    });
}
~~~

This assumes `driver` is `org.neo4j.driver.Driver` and `view` is `OrderView`, with imports for `Session`, `SessionConfig`, and `Values`. `executeWrite` transaction functions can be retried by the driver on transient failures, so callbacks must contain only idempotent Neo4j work. Side effects like publishing events or calling payment APIs must never live directly inside retryable callbacks.

In routed Neo4j clusters, Java read/write sessions need proper URIs and routing metadata; use bookmarks when causal read-after-write is required. For large projection backfills, throttle transaction counts and batch sizes instead of locking huge numbers of nodes in a single transaction.

### 13.3. Reconciling Graph Relationships Accurately

Counting nodes alone will not catch a customer from tenant A mistakenly linked to an order from tenant B. Verify:

- Total order nodes by tenant and status against the source.
- `PLACED_BY` edge count per order matching expected cardinality.
- Edges connecting to customers in the same tenant with matching business keys.
- Revoked ACL/permission edges from before the recovery point not reappearing.
- Domain graph invariants (no forbidden cycles, no dangling product links, etc.).

In some models, Neo4j cannot derive all relationships from order documents alone. If origin records lack relationship data, identify supplemental event logs/sources before treating the graph as rebuildable.

## 14. Search Indexes, Vector Indexes, and Internal Indexes

Search index contents are usually rebuildable, yet producing equivalent results requires preserving **not only documents** but transformation definitions.

### 14.1. Index Manifests Must Be Versioned

A proper search index recovery tracks:

| Component | Why Preserve It |
|---|---|
| Mapping/schema | Field types, nested objects, keyword/text, ranges, and filters |
| Analyzer/tokenizer | Tokenization, normalizers, stop words, stemming rules |
| Index templates and pipelines | Transforms, ingest processors, canonical fields |
| Document ID | Stable identity so upserts/deletes avoid duplicates |
| Access-filter fields | Tenant, ACL, visibility; omission risks data leaks |
| Source version / external version | Blocks overwrites by older events |
| Embedding model version | Vectors from different models are not comparably compatible |
| Alias/routing and shard settings | How Java clients reach the active index; rebuild resources |

With Elasticsearch/OpenSearch, a common pattern creates `orders_v42`, backfills with bulk rate limits, replays events to the finalized checkpoint, verifies, and then **swaps the alias** read by the application. Atomic alias swaps within **one search cluster** do not create atomic cutover across Redis, Cassandra, Neo4j, and MongoDB. Across stores, use a generation-aware coordinator/feature flag and clear publication order.

Comparison checks must also verify **search results**:

- Deleted or access-revoked documents **no longer appear**, including in autocomplete/vector retrieval.
- Keyword, phrase, tenant-filtered, sort, pagination, and facet queries match test fixtures.
- Analyzers and mappings suit product language and schemas.
- Post-W0 updates apply under the same version rules; no queries hit half-built indexes.

For vector indexes, pin model/tokenization/normalization, vector dimensions, ANN parameters, and filter metadata. Switching embedding models changes search results even for identical documents; treat that as a **migration with search-quality evaluation**, not a simple restore bug.

### 14.2. MongoDB, Cassandra, and Neo4j Internal Indexes Differ from External Read Models

MongoDB, Cassandra, and Neo4j maintain internal indexes over their own base data. Exact restoration depends on backup type and version:

- Physical backups may include index metadata/data files and restore indexes alongside the database.
- Logical exports/imports may require re-running `createIndex`/`CREATE INDEX`/constraint migrations per plan.
- Specialized external search/vector features may use external services or separate metadata, needing additional rebuild pipelines/resources.

**Do not mass-drop native indexes merely to "follow an order."** Verify which indexes remain valid, which are missing or mis-mapped, and schedule rebuilds accounting for CPU/I/O, query latency, and disk space. Unique constraints or validation indexes may be prerequisites for safe importing.

## 15. Checkpoints, Retries, and External Side Effects

The hardest component to recover is often the **synchronization pipeline**, bridging stores with differing semantics. A producer may commit the source yet fail to publish the event; a consumer may update a projection yet crash before ACKing; a bulk write may time out even though several items succeeded.

### 15.1. Where to Persist Checkpoints

~~~text
Read event e@offset 901
    |
    v
Validate schema, version, tenant, deletion
    |
    v
Apply to projection G42
    |
    +--> ACK succeeded and all items verified
    |        |
    |        v
    |    Persist checkpoint offset 901
    |
    +--> Timeout / unknown outcome
             |
             v
        Read/verify target or retry idempotently
             |
             v
        Only then persist checkpoint
~~~

Saving **checkpoints before projection ACKs** risks losing events on crash. Saving **checkpoints after ACKs** can replay events on crash before checkpointing. Hence **at-least-once + idempotency** is usually the practical design across multiple stores. Any "exactly-once" claim must state its exact boundary: one transaction may guarantee atomic write+offset inside a single system, not across MongoDB, Redis, Cassandra, Neo4j, and external parties.

### 15.2. Retrying by Error Category

| Scenario | Appropriate Handling |
|---|---|
| Transient network error, idempotent request | Exponential backoff with jitter, bounded retries within deadline |
| Projection write timeout, outcome unknown | Read-verify by business key/version or retry with version guard |
| MongoDB transaction outcome unknown | Follow driver commit-retry / reconciliation mechanisms and idempotency keys |
| LWT/version conflict | Read current version, drop stale update or investigate gap |
| Unrecognized event schema | Route to controlled DLQ, halt partition checkpoint if event is mandatory |
| Insufficient quorum / routing unavailable | Report degraded, wait within deadline; never skip mandatory writes |
| Event missing at source after policy rollback | Quarantine, investigate whether replay is permitted |
| Delete rejected by ACL or permission error | Halt publishing, fix permissions/reconcile; prevent deleted data exposure |

Retries must never amplify external side effects. If a MongoDB/Neo4j write callback can retry, sending emails, charging cards, or firing notifications inside that callback can execute multiple times. Keep authoritative state inside proper transactions and emit externally via idempotent outbox/consumers with external reconciliation.

### 15.3. Poison Events and Dead-Letter Queues

Events with bad schemas or missing mandatory fields must not be silently skipped just to move faster. Classify them:

- **Auto-fixable:** legacy-to-new schema mappers, reviewed defaults for optional fields.
- **Retryable:** network/rate-limit glitches, temporary locks, missing dependency nodes not yet created.
- **Unsafe to resolve automatically:** contradictory payloads, missing source records, cross-tenant errors, versionless deletes.

The third class can route to a DLQ with minimal technical metadata; **advance the checkpoint past it only if policy explicitly allows conditional quarantine/loss without corrupting published projection state**. If the event is critical for correctness, stop the affected partition/generation and fail acceptance. Never dismiss a rising DLQ metric as minor during cutover reports.

### 15.4. Schema Changes Across Recovery Windows

A snapshot from schema version 9 might be replayed by service version 12. If v1 payloads held `total` as a decimal string while v3 uses integer `totalCents`, naively parsing JSON into Documents and writing to Redis can corrupt monetary amounts.

Safe process:

1. Retain **code/schemas for released versions** or tested migrations.
2. Normalize into a **canonical domain representation** with explicit rounding, timezone, null/default, and Unicode rules.
3. Ensure G42 projection code can read all events from W0 onward plus the chosen source snapshot.
4. Test schema transitions against golden records—especially money, permissions, identities, enums, and deletes.
5. Record generation `schemaVersion` in manifests; when mappings change materially, create a new generation and re-reconcile.

## 16. Read Cutover Without Exposing Half-Built Data

Cutover switches clients from old projection **G41** to new **G42** after proving **G42** is complete and fresh enough. During transition, in-flight requests may hit G41 while new ones hit G42; design for acceptable behavior.

### 16.1. Mandatory Cutover Gates

Suggested gate sequence:

~~~text
SOURCE_RESTORED
    -> SOURCE_VALIDATED
    -> PROJECTIONS_CREATED
    -> BACKFILL_COMPLETE
    -> CDC_CATCHUP_COMPLETE
    -> SOURCE_VS_PROJECTIONS_RECONCILED
    -> PRIVACY_AND_ACL_VALIDATED
    -> CANARY_READ_PASSED
    -> CUTOVER_APPROVED
    -> GENERATION_ACTIVE
    -> OBSERVABILITY_STABLE
~~~

Never jump directly from `BACKFILL_COMPLETE` to `GENERATION_ACTIVE`. **Backfill completeness at W0** differs from **catching up with the source at W1**. Under live source writes, enforce watermarks/checkpoints and lag thresholds.

### 16.2. Read Cutover by Use Case

| Flow | Dependency | Suggested Rollout |
|---|---|---|
| Get order by ID | Origin MongoDB | Can open early after source validation, with permission/state guards |
| Get recent orders | Cassandra read model | Open only after new table is complete and caught up; optional source fallback |
| Search orders | Search index | Pause alias/route or keep old index only if safe; swap alias after acceptance |
| Recent order status | Redis cache | Read source on miss; enable G42 after TTL/version and tenant checks |
| Customer relationship view | Neo4j graph | Enable only after verifying nodes, edges, and ACLs |
| Cross-store aggregate dashboard | Redis + Cassandra + search + graph | Requires coordinated generation policy or explicit degraded labeling |

A **read gateway/repository router** can read active generation from versioned config. To prevent composite requests from mixing G41/G42, capture **one generation snapshot at request start** and pass it down to repositories, or fall back to source/restrict endpoints while stores finish preparing. This is application-tier responsibility: no atomic cross-store alias swap spans Redis, Cassandra, Neo4j, and search engines together.

### 16.3. Safe Cutover Mechanics

1. Pin target barriers **W1** per log partition and confirm events ACKed through them.
2. Verify counts, IDs, canonical hashes, deletes/ACLs, and sample query outputs on generation G42.
3. Run **canary reads** or shadow comparisons on selected requests/tenants without writing test artifacts into business data.
4. Publish new generation/alias config in one controlled change; Java clients refresh routes per strategy without caching pointers forever.
5. Monitor 4xx/5xx, stale reads, projection errors, p95/p99, cross-tenant leakage, and event lag.
6. Only once stable, permit retiring the old generation per retention and erasure policies.

If the source restored to a point earlier than **G41**, **G41 may hold unapproved or divergent data**. Never keep serving G41 by default during rebuilds. In origin-recovery incidents, disabling secondary queries or reading the source directly is generally safer than exposing stale projections.

### 16.4. Post-Cutover Rollback

Rolling a pointer back from G42 → G41 is safe only if G41 remains valid and caught up on new events. If G41 stopped receiving updates once G42 activated, G41 becomes stale and can violate recent deletions/ACLs. Choose one option:

- Keep G41 synced during the rollback window while ensuring it contains zero revoked data; or
- Route API reads directly to source / enter degraded mode while building another generation; or
- Pause writes and run a verified catch-up before switching back.

Rolling back a projection **does not mean rolling back the business source**. If the origin already accepted new transactions post-recovery, never revert the source to an old snapshot just to fix an index bug. Keep actions scoped to origin boundaries.

### 16.5. Freshness at Cutover

Suppose log partition A reached 10:04 while B only reached 10:01. Claiming "rebuild finished as of 10:04" is false if orders in partition B are missing. Record exact per-partition positions in the manifest:

~~~yaml
generation: G42
backfill_completed: true
required_barrier:
  partition_A: 10200
  partition_B: 20500
acked_checkpoint:
  partition_A: 10204
  partition_B: 20503
pending_required_events: 0
validation:
  source_sample_mismatch: 0
  duplicate_business_keys: 0
  forbidden_deleted_records: 0
cutover_state: READY
~~~

If the source log cannot guarantee offsets across all partitions, define another completion signal—such as a barrier event acknowledged per partition. Never pick the highest offset from one partition to represent the whole log.

## 17. Budgeting RTO and Rebuild Capacity

Recovery can miss time targets even when every command is correct. Restoring 12 million documents at an effective pipeline rate of 4,000 docs/sec requires **3,000 seconds (50 minutes)** just for the ideal scan, excluding source queries, network transfers, retries, multi-sink writes, indexing, catch-up, validation, and cutover. When source and sinks contend for I/O or a newly restored cluster is actively replicating, throughput drops sharply.

Budget time by phase:

~~~text
T_ready_critical =
    T_detect_and_isolate
  + T_restore_source
  + T_validate_source
  + T_enable_safe_critical_reads

T_ready_all =
    T_detect_and_isolate
  + T_restore_source
  + T_validate_source
  + T_prepare_generations
  + T_backfill_dependent_projections
  + T_catchup_and_reconcile
  + T_cutover
~~~

If projections are mutually independent with ample resources, total backfill time nears **max(per-sink duration)** rather than their sum. Yet parallel backfills contend for source reads, network, and CPU, slowing each sink down. Benchmark under realistic topology, volume, and load limits.

### 17.1. Prioritizing Critical Serving Paths

Search, recommendations, and dashboards do not always need to return simultaneously. For example:

| Service | Post-Restore Serving Source | Priority | Minimum Condition |
|---|---|---|---|
| Get order by ID | Verified origin MongoDB | High | Valid transactions and ACLs, acceptable latency |
| Order status | Origin MongoDB or fresh Redis cache | High | Never return stale status for canceled/edited orders |
| Orders by customer | New Cassandra read model or bounded source query | Medium | Accurate pagination, catch-up, and reconciliation complete |
| Full-text search | New-generation search index | Medium | Complete mappings, ACLs, deletes, finished indexing |
| Recommendation graph | New Neo4j projection | Low or domain-dependent | Accurate edges, zero revoked links exposed |
| Analytics dashboard | Aggregate projection or source recompute | Per SLO | Explicit freshness labels and data coverage indicators |

Priorities are examples; fraud detection might require the graph back up before accepting payments. The key is **separating the milestone for minimum critical serviceability from full restoration of every derived view**.

### 17.2. Conditional Optimizations

- **Work sharding** by tenant, date, key range, or token range; give workers isolated checkpoints and bounded concurrency.
- **Batching** upserts into Redis/Cassandra/search/Neo4j where SDK semantics fit, checking per-item results if APIs allow partial failures.
- **Projected reads:** fetch only fields needed for materialization, skipping large blobs or unused sensitive fields.
- **Index build ordering:** if permissible, consider bulk loading before building large indexes; otherwise maintain critical constraints during loading. Decide by engine, version, and I/O testing.
- **Throttle by source SLO:** a freshly restored source may still be healing replicas, warming page caches, or running repairs; backfills must not starve critical APIs.
- **Incremental rebuilds** when baseline and gapless logs exist; never run incrementally without proving zero gaps.
- **Durable manifests and checkpoints** to resume from the last ACKed position after worker restarts without full re-scans.

Never cut source validation or deletion checks just to hit a time target. If the current architecture cannot satisfy both correctness and RTO, report the gap and redesign backup/projection strategies before the next incident.

## 18. Operational Runbook: From Detection to Declaring Recovery

A runbook is a repeatable execution sequence with concrete specifics: versions, targets, owners, deadlines, and evidence. Never depend on engineers memorizing commands mid-incident.

| Step | Owner/Team | Action | Evidence and Decision Gate |
|---|---|---|---|
| 01. Confirm scope | Incident commander + domain owner | Identify origin systems, data domains, fault window, affected tenants | Incident ID, impact scope, authoritative data owners |
| 02. Isolate | Application/SRE | Gate writes/consumers and declare degraded mode | Zero uncontrolled write paths to stores needing restore |
| 03. Preserve evidence | SRE/DBA/Security | Retain backups, change logs, audits, keys, schemas, fault state | Manifests, retention protected across full rebuild |
| 04. Select recovery point | Domain owner + DBA | Weigh RPO, real transactions, external side effects, fault timestamp | Business-approved recovery point |
| 05. Prepare target | DBA/Platform | Provision storage, topology, network, KMS, volumes, permissions | Isolated restore target with sufficient space and access |
| 06. Restore source | DBA | Restore backup, apply supported PITR | Restore job finished, zero engine errors |
| 07. Validate source | Domain + SRE | Verify transactions, unique keys, counts/hashes, deletes, ACLs, replicas | Source validation passes; halt if any failure |
| 08. Provision generation | Data/Java team | Create schemas, indexes, constraints on new derived targets | Schema/mapping versions and generation ID logged |
| 09. Backfill | Data/Java team | Scan steady source by page/partition; idempotent writes | Progress, checkpoints after sink ACKs, per-sink errors |
| 10. CDC catch-up | Data/Java team | Replay valid events from W0 to barrier W1 | Zero gaps, blocking DLQ items resolved |
| 11. Reconciliation | Domain + QA | Compare IDs, payloads, relationships, TTLs, deletes, ACLs, queries | Mismatch report and acceptance criteria passed |
| 12. Cutover | SRE + service owner | Enable approved generation per API | Live routing, canary pass, monitoring stable |
| 13. Open writes / full recovery | Service owner | Lift write gate cleanly; monitor incoming events | Source/projections continue converging; SLOs met |
| 14. Close incident | Incident commander | Archive evidence and drill results, evaluate RTO/RPO | Postmortem, backup/rebuild backlog improvements |

During real incidents some steps merge or run concurrently, yet **valid source gate, gapless logs, and verified derived data** must never be skipped. Any gap in evidence must enter explicit statuses like **BLOCKED**, **NEEDS_RECONCILIATION**, or **DEGRADED**, never a fake PASS.

### 18.1. Decision Matrix When Completion Fails

| Symptom | Safe Action | What Not to Do |
|---|---|---|
| Source backup checksum fails | Try an earlier verified backup/PITR path, investigate | Force restore and publish unverified data |
| Missing logs W0 → W1 | Halt cutover, resnapshot or reconcile with full evidence | Skip the gap to make dashboards look "green" |
| Source diverges from payment ledger | Hold affected transactions for reconciliation, involve payment owner | Re-charge payments merely because DB lacks records |
| Index built with wrong mapping | Discard bad generation, rebuild with right schema | Swap alias and wait for user bug reports |
| Redis cache shows stale deletes | Disable/bypass cache, verify tombstones/versions and retention | Run `FLUSHALL` on a shared instance |
| Cassandra read model out of order | Stop consumers, check timestamps/versions, rebuild target | Retry old writes indefinitely |
| Graph has wrong tenant/ACL | Block route immediately, fix from right source, audit exposed data | Leave running because node counts match |
| Validation drags past RTO | Open critical source reads if safe, declare degraded mode | Skip deletion/ACL checks to look compliant on paper |

## 19. Measuring, Monitoring, and Auditing Recovery

To know whether a rebuild is progressing or silently dropping data, measure at least four areas: **source**, **derived progress**, **correctness**, and **service impact**.

### 19.1. Recommended Metrics

| Group | Metric / Attribute | Meaning |
|---|---|---|
| Source | `source_restore_duration_seconds` | Origin restore duration |
| Source | `source_validation_failed_total` | Unmet source invariants |
| Progress | `projection_processed_total` per target/generation | Events/records processed |
| Progress | `projection_successful_writes_total` | Successfully ACKed writes |
| Progress | `checkpoint_offset` / `checkpoint_age` | Position and freshness of real progress |
| Progress | `event_lag_seconds` or `event_lag_records` | Distance behind source |
| Data | `projection_mismatch_total` | Records disagreeing with source per reconciliation rules |
| Data | `stale_event_dropped_total` | Stale events dropped by guards |
| Data | `deleted_record_resurrection_total` | Any deleted record reappearing; triggers critical investigation |
| Data | `cross_tenant_violation_total` | Tenant/ACL leak detected; must block publication |
| Errors | `projection_retry_total`, `dlq_event_total` | Risk of stalled progress, failure modes |
| Impact | `db_cpu/io`, `heap`, `gc_pause`, `pool_wait`, `p99` | Whether backfill overloads source/sinks |
| Service | `read_fallback_total`, `stale_response_total` | Whether users experience wrong reads or degraded service |
| Coordination | `active_generation` / `generation_cutover_epoch` | Which generation clients actively query |

Use bounded-cardinality labels such as **service, environment, target, generation, partition group**. Never place `orderId`, `customerId`, email, token, or full payloads into metric labels or logs. Technical logs should capture **recoveryId**, **sourceWatermark**, **generation**, **safe tenant scope**, **pseudonymized eventId if needed**, ACK status, and error reasons.

### 19.2. Tying Observability to Decisions

Examples:

- **ALERT:** event log retention has 1 hour left while estimated catch-up takes 3 hours → extend retention / halt publishing before logs expire.
- **BLOCKER:** found 1 record violating deletion suppression → block routing for the affected domain.
- **WARNING:** low Redis cache hit ratio in first 30 minutes → acceptable if source fallback satisfies SLOs.
- **BLOCKER:** partition 4 consumer checkpoint has not passed barrier while others have → hold domain-wide data cutover.
- **WARNING:** projection counts match source yet search p99 doubled → inspect index/mapping/capacity before increasing canary traffic.

Define severities and thresholds before drills; the figures above illustrate turning metrics into decision gates.

### 19.3. Preserving Post-Recovery Evidence

The record should preserve:

~~~yaml
recovery_id: order-recovery-2026-example
incident_id: INC-example
source:
  store: mongo-replica-set
  restore_point: "2026-11-28T10:00:00Z"
  validation: PASS
  actual_rpo_seconds: measured-not-estimated
projections:
  redis:
    generation: G42
    backfill: PASS
    cdc: PASS
  cassandra:
    generation: G42
    backfill: PASS
    cdc: PASS
  neo4j:
    generation: G42
    backfill: PASS
    cdc: PASS
  search:
    generation: G42
    backfill: PASS
    cdc: PASS
cutover:
  validation: PASS
  canary: PASS
  actual_rto_seconds: measured-not-estimated
open_followups:
  - Reconcile external side effects for ambiguous commits
~~~

Replace `measured-not-estimated` with actual incident measurements; leaving placeholders means **unaccepted**. Depending on system needs, record snapshot/log/schema/driver versions and detailed outputs in restricted object storage or an incident audit repository.

## 20. Testing Recovery Before a Real Incident Hits

An untested backup is merely a **candidate for recovery**. Scheduled drills reveal whether backups, decryption keys, restore tools, timings, event log retention, and rebuild code still work together.

### 20.1. End-to-End Test Matrix

| ID | Precondition | Fault or Change Scenario | Mandatory Oracle |
|---|---|---|---|
| B01 | Source snapshot with order version 10 | Restore MongoDB, build indexes | Zero lost orders, valid unique constraints, customer query uses expected index |
| B02 | Source order + outbox in same transaction | Cut connection near commit, restore from valid cut | Zero half-applied order/outbox; ambiguous commits reconciled by key |
| B03 | Snapshot at W0, events v11, v12 after W0 | Backfill while CDC continues | Projection holds v12; zero skipped events |
| B04 | Backfill writes record, worker crashes before checkpoint | Restart worker from prior checkpoint | Replay yields at most one business record, no spurious version bumps |
| B05 | Event v13 arrives before v12 | Out-of-order delivery | Result stays v13, never overwritten by v12 |
| B06 | Snapshot v20 holds record, event DELETE v22 | Delete arrives before slow backfill worker | Record never reappears post-cutover; version guard/tombstone keeps v22 |
| B07 | Session expires prior to rebuild | Rebuild Redis and verify TTL | Expired sessions do not resurrect |
| B08 | Event log misses segment from W0 | Simulate short retention or lost partition checkpoint | CDC catch-up gate fails; cutover blocked |
| B09 | Cassandra target holds v11, log emits v10 | Replay with potentially conflicting write timestamp | v10 never overwrites; check version and query output |
| B10 | Source has 100 orders, graph builds 99 links | Inject partial Neo4j batch failure | Graph validation fails; generation unpublished |
| B11 | New search index lacks ACL filter | Run multi-tenant canary searches | Zero tenant leaks; missing ACL blocks cutover |
| B12 | Consumer hits unknown outcome writing sink | Timeout after sink applied write | Idempotent retry/reconciliation, checkpoint after ACK |
| B13 | Source restores to before payment callback | Reconcile with external ledger | No duplicate charge; business state reconciled from evidence |
| B14 | Multiple domain sources restored to different points | Restore two stores and build dashboard | Inconsistency explicitly disclosed; no false multi-store transaction claim |
| B15 | G42 rebuild loses power midway | Restart with manifest/checkpoints intact | Resumes safely without resetting progress or duplicating |
| B16 | Redis/Neo4j/Cassandra target slows down | Throttle bandwidth or inject latency | Worker stays memory-bounded with controlled backpressure and timeouts |
| B17 | Long-running request during cutover | Switch generation mid-request | Single request never mixes sources/generations per defined API rules |
| B18 | Personal data deletion effective post-snapshot | Restore from older backup | Deletion suppression reapplies before publication |

**Oracle notes:** B01 tests secondary indexes only when engine/restore workflows require rebuilding them. B09 must query via a real Cassandra driver, since checking only `aggregate_version` without `status`/`value` can miss silent overwrites.

### 20.2. Structured Test Example (JUnit 5)

Below is a contract test for a project-provided **recovery harness**. `RecoveryHarness` and `ProjectionSnapshot` are illustrative interfaces/fixtures, not standard Java library classes. It tests a real-world race: a delete arriving before stale backfill.

~~~java
@Test
void deletedOrderMustNotReappearWhenOldSnapshotIsBackfilledLate() {
    String businessKey = "shop-01/order-42";
    RecoveryHarness harness = testFixture.newIsolatedRecovery("G42");

    // Consumer processes newer DELETE before slow backfill arrives.
    harness.replayDelete(businessKey, 22L);
    harness.backfillUpsert(businessKey, 20L, "PAID");

    ProjectionSnapshot result = harness.readProjection(businessKey);
    assertTrue(result.isDeleted());
    assertEquals(22L, result.version());
    assertFalse(harness.readPublicOrder(businessKey).isPresent());
}
~~~

Model-level tests prove only adapter contracts. Run **integration tests against real Redis Lua/version ledgers**, real Cassandra, and real Neo4j to expose write-timestamp, TTL, transaction, and locking nuances. Use Testcontainers, Docker Compose, or staging clusters depending on technology and resources. Never use mocks to claim durability, CDC retention, topology/replica elections, or cutover are tested.

### 20.3. Injecting Failures at Different Points in Time

Do not kill a worker just once. For every pipeline:

1. Stop before reading snapshot: does it leave a broken generation?
2. Stop after reading yet before sink write: is replay safe?
3. Stop after sink ACK yet before checkpoint: does it duplicate or resurrect data?
4. Stop while persisting checkpoint: does restart read the last valid state?
5. Stop after backfill completes yet before CDC catches up: is cutover blocked?
6. Stop during alias/config switch and reopen: is routing deterministic and retry safe?
7. Stop one target while others continue: do independent checkpoints and acceptance status stay accurate?

For network faults, also simulate **timeouts with unknown outcomes** rather than merely killing containers; timeouts do not prove a write failed.

### 20.4. What Counts as PASS?

A drill passes only if:

- Recovery point, source version, log watermarks, and generation ID are traceable.
- Source validation passes critical invariants and deletion/ACL checks.
- Target projections complete full backfill, catch-up, and source comparison with all discrepancies explained.
- All DLQ or log-gap cases follow policy, with zero blocking pending events.
- Java clients read the right generation, query accurately, and handle retries/timeouts cleanly.
- RPO/RTO are **measured** and within published goals (or breaches clearly reported).
- Evidence proves mid-run restarts cause zero duplicate writes or data resurrection.

"Docker Compose is up and all containers are healthy" is never enough for PASS.

## 21. Common Architectural and Operational Mistakes

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Restoring search index from backup newer than MongoDB source | Search shows non-existent orders or mismatched states | Restore/pin source first, rebuild search from authoritative source |
| Using cache to recover a lost source | Turns incomplete/TTL-bound data into business state | Treat cache strictly as supporting evidence; restore from source backups/logs |
| Stopping CDC at backfill start without retaining logs | Loses updates arriving during rebuild | Retain continuous logs from W0 or freeze writes and take a valid snapshot |
| Replaying all post-snapshot events to "catch up" | Replays the exact corrupting actions or reversed transactions | Filter valid events by fault timeline and business provenance |
| Writing older events unconditionally | Overwrites newer state, resurrects deletes | Version guards and tombstones/deletion ledgers |
| Setting overly short TTLs on version guards | Once version keys expire, stale events get accepted | Retain guards across replay horizon or isolate generations |
| Using one offset to represent multiple partitions | Misses events on slower partitions | Per-partition barriers/checkpoints |
| Saving checkpoints before target ACKs | Crashes silently drop unpersisted events | Save after ACKs; ensure idempotent replay |
| Assuming MongoDB change-stream tokens always survive restores | Resume fails or creates gaps | Verify token/log retention; use durable CDC logs or resnapshot |
| Using arbitrary Cassandra write timestamps in backfills | Newer event versions overwritten by older mutations | Standardize timestamp/ordering, LWT, or fenced rebuilds |
| Ignoring Neo4j relationships/ACLs when checking node counts | Broken business relationships and permission leaks | Reconcile edges, cardinality, tenants, and permissions |
| Swapping search aliases immediately after bulk job exits | Undetected partial errors or CDC lag | Check per-item errors, catch-up, shadow comparisons, canaries |
| Deleting G41 immediately after flipping pointers | Loses safe fallback if G42 fails | Retain prior generation through rollback/retention window |
| Rolling back to an unsynced G41 | New updates vanish from read paths | Keep G41 synced or fall back to source |
| Sharing one checkpoint across asynchronous targets | Slower targets silently drop events | Per-target checkpoints or multi-target ACK barriers |
| Restoring old snapshots while ignoring erasure policies | Deleted personal data reappears | Mandatory deletion suppression, audit, and validation pre-publish |
| Opening traffic before validating source | Entire derived layer built on corrupt data | Source gate first, then materialization |
| Running full-speed backfills into a freshly restored cluster | Overloads cluster, spikes latency, lengthens RTO | Rate-limit per SLO, prioritize critical APIs |

## 22. Applied Exercises and Self-Assessment Questions

### Exercise A: MongoDB Source → Redis Cache

**Prompt:** MongoDB holds orders; Redis holds only status by `orderId`. Backup at W0 holds `order-42` at version 10. Event logs contain `PAID` version 11 and `DELETE` version 12.

**Requirements:**

1. Restore MongoDB from allowed backup/PITR and verify `order-42` at version 10.
2. Initialize Redis namespace G42 and load snapshot version 10.
3. Replay version 11 and `DELETE` version 12, then attempt replaying version 11.
4. Prove the API never returns the deleted order; version guards remain intact to reject stale events.
5. Measure duration and replay counts, comparing against Redis cache-aside warming only hot keys.

**Pass criteria:** zero resurrection post-`DELETE`, accurate versions, restartable checkpoints, G42 published only after all tests pass.

### Exercise B: MongoDB Source → Cassandra Timeline

**Prompt:** a Java service stores origin orders in MongoDB and builds a Cassandra table by `tenant/customer/day`. The recovery point falls amid 100,000 concurrently updated orders.

**Requirements:** create a recovery manifest, choose W0, design appropriate partition keys and paged/batched reads; test both strategies (freeze writes vs. CDC catch-up); delay events for the same order to verify version handling; reconcile per-tenant/day counts and hashes.

**Pass criteria:** zero lost orders on worker crash, zero timestamp overwrites, verified via Cassandra queries at the application's consistency level.

### Exercise C: Order Source → Neo4j Graph and Search Index

**Prompt:** MongoDB is the order source; Neo4j builds customer–order relationships; a search index handles keyword and tenant search.

**Requirements:** create Neo4j constraints and generation G42 with idempotent nodes/edges; create search index mapping G42; replay deletes/ACL revocations; run shadow comparisons and canaries before cutover.

**Pass criteria:** zero cross-tenant graph links, zero revoked records leaked in search, composite requests never mix unready generations, source fallback works.

### Exercise D: Time-Boxed Recovery Drill

**Prompt:** target RPO 5 minutes, primary API up within 30 minutes, dashboard back within 90 minutes.

**Requirements:** run a staging restore at near-production volume, time every phase, inject a crash between sink ACK and checkpoint, log all DLQ/retries, write an actual RPO/RTO report and improvement plan.

**Pass criteria:** reviewers can read logs/manifests and reproduce recovery-point decisions, recovery order, cutover justification, and PASS/FAIL evidence.

### Quick Questions

1. **Why not restore an old Redis cache and use it to update origin MongoDB?** Caches can lack keys, expire, evict, or lag; if derived, caches lack authority over the source.
2. **If physical MongoDB restore includes indexes, must you drop and rebuild them?** No. Verify indexes against the manifest; rebuild only missing/broken ones or where engine/workflow requires it.
3. **Can you cut over at 100% backfill when CDC lags by 3 hours?** Only for use cases explicitly disclosed as stale and approved by product; for freshness guarantees, block until caught up to the barrier.
4. **Why does saving checkpoints after ACKs risk duplicate events?** Workers can crash between target ACK and checkpoint save, requiring idempotent applies.
5. **Why are matching counts insufficient?** Counts miss corrupted payloads, broken relationships, wrong permissions, or swapped IDs; verify contents and invariants.
6. **Do delete commands require versions?** Yes—version guards or durable tombstones/ledgers prevent old events/snapshots from recreating deleted records.
7. **Can privacy-erased data restored from an old snapshot be exposed to readers right away?** No. Apply deletion/suppression and verify before publishing.
8. **Why doesn't a Cassandra projection table guarantee latest version merely by having a `version` column?** The `version` column is ordinary data; Cassandra does not enforce business version ordering on upserts, and write timestamps can overwrite newer state.
9. **Is a Neo4j graph always derived from MongoDB?** No; if the graph holds unique edits, it carries its own authority.
10. **What if a CDC log segment is missing while the source kept accepting writes?** Halt publication; locate log backups, take a fresh boundary-aligned snapshot, or reconcile with sufficient evidence to avoid losing updates.

## 23. Checklist Before Declaring the System Recovered

- [ ] Authoritative source confirmed per aggregate/domain; never treat all NoSQL copies as equal origins.
- [ ] Recovery point and RPO scope chosen from backups/logs and business evidence.
- [ ] Plan covers external side effects like payments, shipping, and notifications.
- [ ] Backups/PITR, decryption keys, topology, schemas, and CDC logs verified.
- [ ] No unplanned write paths or consumers remain able to mutate data.
- [ ] Restored source passes transaction, count, unique-key, relationship, and correctness checks.
- [ ] Deletion/ACL policies reapplied and verified against PII resurrection.
- [ ] Existing internal indexes verified or rebuilt per manifest for the exact engine.
- [ ] Each projection targets a clear generation, never mutating unprotected live generations.
- [ ] Snapshots/backfills carry watermarks tied to continuous event logs.
- [ ] Read/write workers are memory-bounded, apply backpressure, and checkpoint durably after ACKs.
- [ ] Duplicate events, out-of-order events, unknown outcomes, and deletes/tombstones handled safely.
- [ ] Cassandra timestamps/LWT, Neo4j relationships/ACLs, Redis TTL/versions, and search mappings tested per engine traits.
- [ ] Checkpoints across all partitions and targets reach required barriers.
- [ ] Zero unresolved DLQ/gap items impacting published outputs.
- [ ] Reconciliation covers payloads/IDs/versions/relationships/permissions, not just total counts.
- [ ] Canary and shadow reads against source pass for critical queries.
- [ ] Cutover uses a crisp generation policy with a truly safe fallback/rollback path.
- [ ] Metrics and logs record recovery IDs/epochs without leaking PII or secrets.
- [ ] RTO/RPO measured with real numbers, with breaches and owners documented.
- [ ] Disconnection, post-ACK crashes, and checkpoint restarts rehearsed.
- [ ] Old generations, logs, and backups cleaned up only after rollback/reconciliation needs end and retention allows.

## 24. Takeaways and References

The right sequence in multi-store NoSQL recovery is **identify authoritative sources → restore/validate sources → build isolated projections → replay missing changes → reconcile → publish**. This protects three pillars: sources recover on solid evidence; derived views build from one accepted logical state; and Java clients read only data passing acceptance gates.

There is no one-size-fits-all recipe across MongoDB, Redis, Cassandra, and Neo4j. Each engine has its own backup, transaction, replication, consistency, TTL, and indexing mechanics. System designers must align **storage-engine traits**, **application data contracts**, and **replay/audit capabilities**—those constraints determine whether derived data is truly rebuildable after an incident.

Official documentation for version-specific requirements in your deployment:

- MongoDB Manual — Backup Methods, Restore, Transactions, Change Streams, and Indexes: https://www.mongodb.com/docs/manual/
- Redis Documentation — Persistence, Replication, Sentinel, Cluster, and Key Expiration: https://redis.io/docs/latest/
- Apache Cassandra Documentation — Backup/Restore, Replication, Consistency, Tombstones, and CQL: https://cassandra.apache.org/doc/
- Neo4j Operations Manual and Java Driver Manual — Backup/Restore, Cluster, Constraints, Routing, and Bookmarks: https://neo4j.com/docs/
- Elasticsearch Reference — Index aliases, mappings, bulk indexing, and external versioning: https://www.elastic.co/guide/en/elasticsearch/reference/current/
- Testcontainers for Java — Building isolated integration test environments: https://java.testcontainers.org/

# Reconciliation, Drift Detection, and Rebuilding Derived Data

## 1. When All APIs Still Work but Derived Data Is No Longer Accurate

A Java system stores shipment information in MongoDB as the **authoritative source**, while creating copies to serve multiple read patterns:

- **Redis** holds a cache of the latest status for fast lookups.
- **Cassandra** stores scan event history by partition and time.
- **Neo4j** stores relationships between packages, shipping routes, hubs, and partners.
- **Search/analytics index** (if present) serves search, filtering, and reporting.

After a failover, consumers may stop; events may arrive late or be processed twice; mappers may change schemas without rebuilding old data. Shipment `S-101` in MongoDB has transitioned to `DELIVERED`, yet Neo4j still records `IN_TRANSIT`, and the search index does not list that shipment. All APIs may return `200 OK` while **returning inconsistent information**.

This article **"Reconciliation, Drift Detection, and Rebuilding Derived Data"** belongs to the **Change and Synchronization** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module explores how Java accesses document, key-value, wide-column, and graph NoSQL stores via MongoDB, Redis, Cassandra, and Neo4j; it evaluates indexing, consistency, transactions, scalability, and error handling. The focus of this lesson is **verifying and recovering derived data when the synchronization pipeline encounters failures**, without assuming the stores form a single distributed transaction.

**Learning Objectives:**

1. Distinguish **source of truth**, projection, cache, event log, replica, and backup.
2. Classify **missing, stale, mismatched, extra, ahead, duplicate, schema drift**, and states with insufficient evidence.
3. Design identity, `sourceVersion`, canonical digest, schema version, coverage, and watermarks.
4. Distinguish genuine drift from eventual consistency/consumer lag within an acceptable timeframe.
5. Reconcile using keysets/partitions, counts, hashes, and per-key comparisons.
6. Remediate using idempotent reapply, backfill, or rebuild from snapshot + CDC without losing update windows.
7. Handle deletions/tombstones, event ordering, retries, and races with new writers.
8. Write Java workers, test fault injection, monitor SLOs, and author runbooks.

**Core Principle:** derived data must be able to answer the question: **"From which source, which version, by what logic was it produced, how far has it covered, and what evidence shows it is accurate?"**

## 2. Different Data Types Do Not Share the Same Responsibilities

| Type | Function | How to Reconcile? |
| --- | --- | --- |
| **Authoritative store** | Decides the state of an entity/field within its scope of ownership | Acts as the ground truth in the **ownership contract** |
| **Materialized projection** | State computed from the source, stored to serve a specific access pattern | Compare the fields/relations promised in the projection |
| **Redis cache** | Data subject to TTL/eviction, refilled as needed | Cache misses are usually normal; verify **existing** entries |
| **Search index** | Documents projected and indexed | Compare membership, indexed fields, version, schema |
| **Event log/outbox** | Stream of changes for replay/propagation | Compare offset, sequence, gaps, delivery, and retention |
| **Same-database replica** | Replicates data via the DB's native replication mechanism | Check read concern/consistency, replication lag, and DB repair |
| **Backup/Cold archive** | Recovery evidence at a point in time | Not a continuously up-to-date read model |
| **Analytical rollup** | Aggregated by buckets/dimensions | Compare count/sum/coverage, not 1:1 raw records |

An organization may have **multiple authoritative stores per field or aggregate**: MongoDB owns `Shipment.status`, whereas Neo4j owns `Route.capacity` updated by another system. Do not assume "MongoDB is always right for all fields" if ownership has not been defined.

### 2.1. A Projection Is Not a Full Copy

If Neo4j only needs `shipmentId`, `currentHubId`, and relationships, it does not need to copy `recipientPhone` or payment details from MongoDB. Comparing an entire BSON document against Neo4j properties both generates false positives and increases PII exposure risk.

Reconciliation requires a **projection contract** specifying fields, transformations, eligibility, uniqueness, schema version, and access permissions.

### 2.2. A Cache Miss Is Different from a Missing Projection

Redis TTL/eviction is designed so keys can disappear; a miss alone is not drift. An index tasked with holding **every** eligible shipment means a missing item beyond the freshness SLO could be drift. If using Redis as a **materialized authoritative read model** rather than just a cache, a separate completeness/durability contract is required.

## 3. Define "Correctness" Before Running Reconciliation

A reconciliation contract must explicitly state:

1. **Ownership:** who determines the value of each field?
2. **Identity:** is `tenantId + shipmentId` or which composite key immutable?
3. **Eligibility:** which records must appear in the projection?
4. **Transformation:** which calculations/mappers produce target data, and are they deterministic?
5. **Ordering:** how are per-entity increasing versions, event IDs, and commit/log positions scoped?
6. **Deletes:** hard-delete, soft-delete, tombstone, TTL, and personal data erasure rights.
7. **Freshness:** acceptable delay/eventual lag and error reporting conditions.
8. **Coverage:** snapshot/manifest, partition set, watermarks, and verification boundaries.
9. **Accuracy:** exact equality, subset, tolerance for floats/aggregates.
10. **Repair authority:** who is permitted to upsert, delete, rebuild, or cut over?
11. **Security:** tenant boundaries, fields allowed to be hashed/logged, IAM/roles.
12. **Success evidence:** based on which invariants is completion declared?

Example contract template, **not a built-in MongoDB configuration**:

```yaml
projection: shipment-search-v3
source: mongodb.shipments
target: search.shipments_v3
identity: [tenantId, shipmentId]
eligibility: "status != ARCHIVED"
projectionSchemaVersion: 3
sourceVersion: monotonically_increasing_per_shipment
canonicalFields:
  - shipmentId
  - status
  - currentHubId
  - statusUpdatedAt
freshnessSloSeconds: 120
deletePolicy: tombstone_then_remove
repairMode: conditional_upsert
snapshotRequired: true
```

If an `ARCHIVED` shipment is absent from the index, that is an **intentional absence**, not a missing error.

## 4. Classify Drift to Choose the Right Remediation

| Status | Example | Diagnosis |
| --- | --- | --- |
| **IN_SYNC** | Matching sourceVersion/schema/digest | Correct within the scope of evidence |
| **MISSING** | Source has S-101, index does not | Check eligibility, lag, and read permissions |
| **STALE** | Mongo version 18, Neo4j version 15 | Check consumer lag, event gaps |
| **CONTENT_MISMATCH** | Same version 18, different `currentHubId` | Transform bug, corruption, or schema issue |
| **EXTRA/ORPHAN** | Target has S-102, source deleted it | Need tombstone/absence proof before deletion |
| **AHEAD** | Target version 21, source reads version 18 | Source replica lag, conflict, or target bug |
| **SCHEMA_MISMATCH** | Target mapper v2, contract v3 | Migration/rebuild |
| **DUPLICATE** | One event created multiple graph nodes | Key/constraint/consumer idempotency |
| **BROKEN_RELATION** | Neo4j edge missing endpoint or wrong tenant | Projection ordering/schema/authorization |
| **AGGREGATE_DRIFT** | Hourly count != sum of valid events | Missing, duplicated, or wrongly filtered events |
| **UNKNOWN** | Source timeout, snapshot unreadable | **Do not conclude drift/deletion** |

**Never map a MongoDB timeout to "source item absent" and mass-delete Neo4j/index records.** Keep it as `UNKNOWN` and defer repair until reliable evidence is available.

### 4.1. Transient Lag Is Different from Persistent Drift

If a consumer has a 120-second freshness SLO, a projection lagging by 5 seconds is not necessarily an incident. Use watermark, age, and consumer state to classify **PENDING_CONVERGENCE**. If it exceeds the SLA, remains stuck at v15, or has matching versions with differing content, investigation and repair are needed.

A **CONTENT_MISMATCH at the same version/schema** is immediately suspicious; simply waiting longer will not fix it if all transforms are deterministic.

## 5. A State Divergence Timeline Between MongoDB and Neo4j

```mermaid
sequenceDiagram
    participant API as Java Command API
    participant M as MongoDB Source
    participant O as Outbox / Change Stream
    participant C as Projector Consumer
    participant N as Neo4j Projection
    participant R as Reconciler
    API->>M: Update S-101 to DELIVERED, version 18
    M-->>API: Durable ACK
    M-->>O: Change event v18
    Note over C,O: Consumer lags or crashes
    R->>M: Authoritative read v18
    R->>N: Projection read v15
    R-->>R: STALE candidate
    O-->>C: Deliver v18, possibly repeated
    C->>N: Conditional idempotent apply v18
    R->>N: Recheck version and canonical digest
    N-->>R: Version 18, matching digest
```

Step `R` must determine whether v15 is **within the grace period** or past the freshness SLO. Do not continuously fire repair commands for every event still in flight. After a repair or once the consumer catches up on its own, **verify again** instead of treating command submission as fixing the issue.

## 6. Store Provenance and Version on the Projection

MongoDB source:

```json
{
  "_id": "SHOP-A:S-101",
  "tenantId": "SHOP-A",
  "shipmentId": "S-101",
  "status": "DELIVERED",
  "currentHubId": "H-9",
  "sourceVersion": 18,
  "updatedAt": "2026-11-29T09:00:00Z"
}
```

The projection needs to retain metadata:

```json
{
  "projectionKey": "SHIPMENT#SHOP-A#S-101",
  "status": "DELIVERED",
  "currentHubId": "H-9",
  "sourceVersion": 18,
  "projectionSchemaVersion": 3,
  "sourceEventId": "event-S-101-v18",
  "canonicalDigest": "sha256:example-not-real-hash",
  "materializedAt": "2026-11-29T09:00:02Z"
}
```

`sourceVersion` increases **per shipment**, not as a global ordering. `materializedAt` is the processing time at the destination and does not prove all events have been applied. `canonicalDigest` compares permitted fields per the contract, rather than certifying every system is correct.

### 6.1. Version Guard at the Sink Prevents Out-of-Order Events

```text
Target currently v18; incoming v17  -> stale, ignore/audit
Target currently v18; incoming v18, same digest -> no-op
Target currently v18; incoming v18, different digest -> conflict
Target currently v18; incoming v19 -> conditional apply, update digest
```

When transitioning a mapper from schema v3 to v4, the same sourceVersion v18 can legitimately produce a different digest. Therefore, also compare `projectionSchemaVersion` and use a dedicated migration/rebuild procedure; do not treat every event with the same sourceVersion as a duplicate.

### 6.2. Good Versions Must Be Generated Where Write Authority Resides

The `updatedAt` timestamp can collide, suffer clock skew, or be written late; it should not be used by default for version ordering. Generate a conditionally incremented version within the same appropriate atomic update/transaction of the source aggregate. If the source lacks a version, design ordering/receipts and clearly bound what can be proven.

A per-entity `sourceVersion` may skip numbers if coalescing occurs; checking for **missing events** requires separate log sequences/offsets or outbox receipts, rather than relying solely on version gaps.

## 7. Canonical Digest: Compare Business Semantics, Not Raw JSON

Computing checksums directly from the source's JSON/BSON string and the target's JSON string often produces false positives because:

- Field order differs despite identical values.
- `null` and an absent property may carry different semantics.
- `Decimal128` gets converted to `double`, distorting monetary amounts.
- Timestamps have differing millisecond or microsecond precision.
- Unicode has multiple normalization forms.
- Some arrays have business ordering, while others are merely sets.
- `materializedAt`, TTL, and correlation IDs change on every rebuild.
- Neo4j has internal node/relationship IDs that are not stable business keys.

**Canonicalization** is a function that converts a valid record into a deterministic byte sequence according to the projection contract:

```text
Input:
  tenantId=SHOP-A, shipmentId=S-101
  sourceVersion=18
  status=DELIVERED
  currentHubId=H-9
  materializedAt=(ignored)

Canonical projection v3:
  "SHOP-A" | "S-101" | 18 | "DELIVERED" | "H-9"

Digest:
  SHA-256(canonical bytes)
```

Separators are illustrative only. In a real implementation, do not concatenate strings with delimiters that the data itself might contain; use deterministic serialization with length-prefixes/type tags, timezone normalization, numeric/Unicode/set ordering, and schema version.

### 7.1. Equal Counts Do Not Prove Two Sets Are Equal

```text
Source keys = {A, B, C}
Target keys = {A, B, D}
Count(source) = Count(target) = 3

D is EXTRA.
C is MISSING.
```

Two sets have the same count yet differ by two records. `sum(sourceVersion)` also does not prove set equality; errors can cancel each other out.

Partition-level hashes/checksums help **prioritize finding suspect regions**. To draw firmer conclusions, compare key sets, versions, canonical digests, or business invariants; any hash still carries a collision probability. If the canonicalization function is buggy, running the same buggy function on source and target may yield matching digests even when the business outcome is wrong.

### 7.2. Sensitive Data and Hashing

Raw hashes of emails/phone numbers have low entropy and can be guessed via dictionary attacks. Do not log digests containing information that enables inferring PII without controls. Protect raw payloads, keys, signatures, and reports with least-privilege access, retention, and appropriate encryption.

## 8. Choose Comparison Points to Avoid Mistaking Propagation Lag for Drift

A comparison like:

```text
09:00:00.000 read MongoDB v18
09:00:00.010 MongoDB writer publishes v19
09:00:00.020 read Neo4j v18
=> compare v18 source vs v18 target
```

does not reflect the v19 version that just occurred. Conversely:

```text
09:00:00.000 read source v19
09:00:00.010 read projection v18
09:00:00.100 consumer applies v19
```

is a valid **transient lag** state if permitted by the SLO.

Reading from two different stores **does not create a distributed snapshot**. The reconciler must state the **scope of its conclusion**, for example:
- "Matches source snapshot/manifest `M` at watermark `W`."
- "Projection v18 differs from source v19, but age 25s is under the 120s SLO."
- "Same schema/version yet canonical fields differ: confirmed mismatch."
- "Unable to verify due to source read timeout: UNKNOWN."

### 8.1. Watermarks Have Different Types and Scopes

| Watermark | Meaning | Does Not Prove |
| --- | --- | --- |
| **Source commit watermark** | Which committed writes exist on the source up to a position | That the target has applied them |
| **Consumer last-fetched** | Which event the consumer has read | That the sink effect is durable |
| **Consumer last-applied** | Which position has had effects ACKed and checkpointed | That independent streams have caught up |
| **Projection published watermark** | Which point the read model announces it covers | That every entity system-wide has the same version |
| **Reconciliation scan watermark** | Which segment the job has inspected/compared | That newer records afterward cannot change |
| **Aggregate finalization watermark** | Window/bucket eligible for sealing per policy | That no late corrections will arrive afterward |

If only `lastFetchedToken` is persisted, the consumer might read an event and crash before writing to Neo4j. Marking "caught up" based on the fetched token is wrong. Persist a **durable last-applied token only after the sink ACKs** or via an equivalent transaction/receipt.

### 8.2. Do Not Compare Offsets Across Systems Without a Shared Log

A MongoDB change stream resume token, a Redis Stream ID, and a Cassandra per-partition sequence do not share a direct common scale. Never assume a larger number means newer data on another system. Map via `sourceEventId` / `sourceVersion` / provenance and an **evidenced cutover point**.

### 8.3. Set Grace Periods Based on SLOs

For example:
- Freshness SLO: 120s for the majority of updates within the committed scope.
- Current consumer lag: 35s.
- Reconciler observes target v17, source v18 with change age 20s.

This can be marked `PENDING_CONVERGENCE` and rechecked later. However, if the version is already 30 minutes stale, or has the same version with a differing digest, escalate repair priority.

Exceeding an SLO **does not automatically prove** drift simply because 120s passed; before repairing, check authoritative source reads, eligibility, schema, projection owner, and CDC health. An active consumer may also race with the reconciler, so the sink must enforce a version guard.

## 9. Two-Way Reconciliation by Business Key: Missing and Extra Are Both Important

Scanning only the source and looking up the target detects `MISSING`, `STALE`, and `MISMATCH`, but **does not detect target-only records**. To find `EXTRA/ORPHAN`, you must scan the target or have an authoritative tombstone/manifest of permitted keys.

### 9.1. Sorted Two-Stream Merge Algorithm

Assume both source and target can return key lists **using the same comparator**, from defined input sets:

```text
Source sorted: A, B, C, E, G
Target sorted: A, B, D, E, F, G

A -> compare version/digest
B -> compare version/digest
C -> MISSING on target
D -> EXTRA on target (verify deletion/eligibility)
E -> compare version/digest
F -> EXTRA on target (verify)
G -> compare version/digest
```

The two-pointer algorithm has linear comparison cost in the number of keys and can stream page by page:

```text
while sourceNext or targetNext:
  if onlySource: record MISSING; advance source
  if onlyTarget: record EXTRA; advance target
  if key(source) < key(target): MISSING; advance source
  if key(target) < key(source): EXTRA; advance target
  if equal key:
      compare version, schema and canonical digest
      advance both
```

**Preconditions:** both streams must be sorted using **the same comparator/collation**, keys must be unique, and partition/manifest bounds must be fixed. Java `String.compareTo` may differ from MongoDB collation or Cypher ordering if locale/case-insensitive indexes are used; normalize keys within the same contract.

### 9.2. Dataset Changes During a Scan Skew Comparisons

If Java reads source page 1 at t0, target page 1 at t1, and source page 2 at t2 amidst concurrent writes, the merge may report false drift or miss items. Options:

- **Immutable source/target generation**: compare two snapshots corresponding to the same point.
- **Snapshot + committed log barrier**: freeze the input and apply events up to a confirmed watermark.
- **Version guard + double-read**: compare candidates, then re-read both sides and verify before repairing.
- **Eventual convergence audit**: tolerate transient false positives, persist pending state, and run follow-up scans.

Never assume a multi-page `Query/Scan` automatically provides snapshot isolation; paginating the same query does not guarantee a frozen set.

### 9.3. Keyset Pagination Instead of Deep OFFSET

With MongoDB, a query by immutable composite key with an appropriate index can typically resume using `lastKey`. With Cassandra, follow the partition/clustering model. With Neo4j, use business keys and indexes/constraints. Redis `SCAN` has no stable ordering or snapshot and can return duplicates: it cannot be merged as a sorted immutable stream without first materializing/key-deduplicating into an appropriate manifest.

A `lastFetchedKey` **is not** a post-repair checkpoint. Persist `lastVerifiedKey` after processing/recording findings for prior keys, even across job crashes.

## 10. Multi-Tier Checks: From Cheap Signals to Item-by-Item Comparison

Reading full raw payloads from every store is not always necessary. You can design three tiers:

1. **Health/lag checks**: consumer heartbeat, last-applied watermark, DLQ, backlog, TTL, projection generation, and error rate.
2. **Partition summaries**: distinct key counts, tombstone counts, version histograms, and canonical aggregate digests/checksums under the same contract.
3. **Key-level diff**: fetch keys, versions, fields/digests; compare in detail and generate a repair plan for suspect regions.

For example, sharding by `(tenantId, hash(shipmentId) % 256)` bounds each scan. However, **the same hash function, serialization, modulus, and schema version** must be applied across all sides, and the modulus must not change mid-job.

### 10.1. Hash Trees / Merkle Trees Help Localize, Not Replace Semantics

A per-partition hash tree can compare root hashes and drill into differing branches to locate faulty keys. Requirements:
- Leaf keys are stable and unique.
- Leaf digests follow the canonical projection contract.
- Same key set, same ordering, same snapshot/cutover generation.
- Consistent handling of deletes/eligibility.
- Accepted collision probability with necessary verification.

If source and target are scanned at different times, differing root hashes may merely indicate replication lag rather than corruption. A Merkle tree does not turn mutable data into a snapshot.

### 10.2. Sampling Only Detects Sampled Faults

Randomly checking 1% of items is cheap and useful as a canary, yet it does not prove the remaining 99% are accurate. Combine:
- Scheduled full keyset audits.
- Priority sampling for error-prone tenants/partitions.
- Sampling recently updated, deleted, and high-risk business entities.
- Independent verification of critical relationships/aggregates.

When reporting, explicitly record `sampledCoverage` and `fullCoverage`; never label a sampled result a full reconciliation.

## 11. Audit Manifest and Checkpoints for a Reconciliation Run

A reconciliation run should have an immutable ID and metadata:

```json
{
  "auditId": "reconcile-2026-11-29-SHOP-A",
  "projection": "shipment-search-v3",
  "tenantId": "SHOP-A",
  "projectionSchemaVersion": 3,
  "sourceSnapshotId": "manifest-SHOP-A-2026-11-29",
  "targetGeneration": "shipments-v3-generation-7",
  "sourceWatermark": "opaque-source-token",
  "partitionCount": 256,
  "currentPartition": 42,
  "lastVerifiedKey": "SHOP-A:S-00219",
  "state": "RUNNING",
  "ownerId": "reconcile-worker-2",
  "leaseEpoch": 19,
  "checkpointVersion": 83,
  "counters": {
    "verified": 32018,
    "missing": 5,
    "stale": 9,
    "mismatch": 2,
    "extra": 1,
    "unknown": 0
  }
}
```

**Important:** `sourceWatermark` in the example is an opaque token and holds no meaning until tied to the exact source log/pipeline. `targetGeneration` cannot change mid-job without recording a reset or migration.

Checkpoints advance along a **contiguous verified prefix**, with CAS/versioning and ownership/fencing; never mark a partition complete merely because the count of *fetched* keys equals the expected count. You can run audit-only or audit+repair per policy, while tracking stages separately:
- `SCANNED`: read.
- `CLASSIFIED`: validly compared.
- `REPAIR_PLANNED`: proposed.
- `REPAIRED`: sink confirmed repair applied.
- `VERIFIED`: read back and matched contract.
- `COMPLETED`: entire partition/manifest meets criteria.

### 11.1. Never Let an Audit Job Become a New Source of Drift

A high-concurrency repair job can contend with active CDC consumers, causing write amplification or version regressions. Enforce per-tenant rate limits/bulkheads, target compare-and-set, idempotency, and policies that repair only after exceeding SLOs or confirming mismatches.

## 12. Repair Algorithm: Conditional Updates and Post-Write Verification

A repair workflow for `S-101`:

```mermaid
flowchart TD
    A[Read authoritative source and projection] --> B{Both reads valid?}
    B -->|No| U[UNKNOWN: retry later without deletion]
    B -->|Yes| C[Classify drift and eligibility]
    C -->|Within lag grace| P[PENDING_CONVERGENCE]
    C -->|Drift confirmed| D[Prepare deterministic expected projection]
    D --> E[Conditional idempotent write with version guard]
    E --> F{Write ACK / receipt?}
    F -->|No| G[Unknown outcome: reconcile same operation]
    F -->|Yes| H[Read back projection]
    H --> I{Matches source version/schema/digest?}
    I -->|Yes| J[VERIFIED]
    I -->|No| K[Recheck newer source and schedule follow-up]
```

Never update the source from a projection's value simply because the projection has a higher version; first verify that the source is being read with the right consistency/Region and ownership contract.

### 12.1. Only Idempotent Repairs Are Safe Under Timeouts

```text
Operation ID:
  reconcile:shipment-search-v3:SHOP-A:S-101:v18

Attempt 1: target commits, ACK lost
Attempt 2: same operation, guarded upsert
Result: one logical projection state, no duplicate graph edges
```

For Redis cache, `SET` with the same value/version is typically repeatable, provided it never overwrites a newer version. For Neo4j, `MERGE` requires unique constraints and must update only properties/relations belonging to the matching version. For Cassandra, upserting the same primary key does not automatically protect `counter`s, TTL resets, or timestamp conflicts. For search indexes, use deterministic document IDs and external versioning/compare-and-set if the engine supports exact semantics.

### 12.2. Repair Does Not End at "Command Sent"

After the target ACKs, read back at an appropriate consistency level to verify version, schema, and digest. If a CDC update v19 executes between v18 repairs, the target may legitimately be at v19; **do not force it back to v18** just because that was the job's snapshot. A `VERIFIED` outcome must log which source/target versions were compared, the watermark, and whether concurrent writes occurred.

### 12.3. When Partial Repair Falls Short

Some projections are **aggregates or multi-entity dependent graphs**. Fixing one node may fail to restore path indexes, counters, or aggregate totals. When errors are widespread, mapping schemas change, input logs lose history, or applied effects cannot be determined, a **full-generation rebuild** is usually far safer than piecemeal patches.

## 13. Rebuilding While the Source Is Still Taking Writes: No-Gap Snapshot + CDC

An incorrect approach:

```text
t0: Begin scanning MongoDB
t1: Read S-101 version 17 in page 1
t2: Writer commits S-101 version 18
t3: Scan finishes without rereading S-101
t4: Publish new index => index still contains version 17
```

A rebuild **without halting writes** must have a protocol bridging snapshot data with changes that occur during the scan.

### 13.1. Target Flow

```mermaid
sequenceDiagram
    participant S as Source Database
    participant L as Retained Change Log
    participant B as Backfill Worker
    participant T as Shadow Projection
    participant V as Verifier
    B->>L: Establish durable cutover position W0
    B->>S: Read consistent snapshot or fixed manifest
    S-->>B: Source items and versions
    B->>T: Idempotent conditional backfill
    B->>L: Replay changes since W0
    L-->>B: Updates and deletes
    B->>T: Version guarded apply
    V->>T: Verify coverage, versions, digests
    V->>L: Verify last applied watermark W1
```

This is an **architectural contract**, not a generic method available across all NoSQL stores. Avoiding gaps requires at least one proven mechanism:

- Source snapshot tied to an exact log position.
- Transactional outbox containing complete changes since the cutover point.
- Fixed manifest paired with CDC started early enough and retaining history for the backfill duration.
- Controlled writer pause if the system cannot support concurrent snapshot + CDC.
- Evidenced follow-up reconciliation if the pipeline only provides eventual convergence instead of tight snapshots.

**Do not** finish scanning first and then call `watch()`, as intervening writes can be lost; likewise, do not merely keep watch tokens in RAM assuming events are retained indefinitely. Durable tokens/checkpoints, sufficient log retention, and an exact handoff are required.

### 13.2. Backfill and CDC May Process the Same Key Out of Order

```text
Backfill reads S-101 version 18
CDC applies S-101 version 19
Delayed backfill attempts version 18
Result required: retain version 19, never downgrade
```

**Target-side version guards** are mandatory. If a delete at v20 recorded a tombstone, a late v19 event must not resurrect the item. For multi-entity aggregates, add invariant verification rather than comparing single-item versions alone.

### 13.3. Without CDC History, No-Gap Cannot Be Claimed

If backfill takes 8 hours while oplog/history only retains 2 hours under actual write load, token W0 may expire. You must increase history retention, shorten backfill duration, use an alternative snapshot/export protocol, or restart the rebuild from a still-valid cutover. **Never** resume from "now" and mark the rebuild complete.

Multiple streams/partitions do not necessarily share a directly comparable global order. Watermarks must describe the source and partition scope, verifying all scopes before publishing a new generation.

## 14. Shadow Rebuild and Safe Generation Cutover

Instead of deleting the serving projection, create a new version alongside it:

```text
Current reads -> shipment_projection_gen7
Rebuild       -> shipment_projection_gen8
                   |
                   +-- source backfill
                   +-- CDC catch-up
                   +-- full/key-level verification

Cutover when ready:
  reads -> gen8
  keep gen7 temporarily for rollback
```

### 14.1. Multi-Phase Process

| Step | Action | Gate Before Proceeding |
| --- | --- | --- |
| PLAN | Lock mapper, eligibility, source, schema, and budget | Clear contract + rebuild/generation ID |
| PREPARE | Provision new generation, indexes, constraints, ACLs | Target schema ready |
| BACKFILL | Scan manifest/snapshot, apply idempotent writes | Sufficient input coverage, checkpoints, and DLQ |
| CATCH_UP | Replay changes since safe cutover | No lost history; versions/tombstones accurate |
| VERIFY | Compare membership/fields/hashes/relations/aggregates | Audit meets criteria; unknowns resolved |
| CUTOVER | Switch alias/router/version pointer | Cutover atomicity and rollback verified |
| OBSERVE | Monitor canary, latency, correctness | SLO met, rollback window active |
| RETIRE | Decommission old generation per policy | No remaining clients; backups/privacy controlled |

An alias switch is atomic **only within that routing mechanism**; if multiple Java services cache configs or connect to multiple endpoints, design rollout/compatibility so gen7 and gen8 are never mixed unintentionally.

### 14.2. Mapper v2/v3 and Rollback

Changing target schemas requires ensuring active readers understand the new version; temporary dual-read/dual-write may be needed. Keep the old generation for rollback, but do not assume it automatically tracks new writes post-cutover. On rollback, replaying CDC to the old generation or entering a temporary read-only mode may be necessary.

### 14.3. Cutover Gates Go Beyond Row Counts

- All partitions/manifests have complete coverage.
- Source and target key sets match eligibility.
- Versions/schemas/digests are verified to the committed tier.
- Deletes/tombstones have been applied.
- Consumer last-applied watermark meets the cutover SLO.
- No unresolved DLQ/UNKNOWN items outside policy.
- Neo4j relationships and aggregate invariants are accurate.
- Performance/latency, tenant isolation, and resource quotas are satisfied.
- Rollback/RPO/RTO procedures are clear.

If inputs were deleted by TTL and no archive remains, record the **unrebuildable scope**; never claim data can be fully reconstructed from an aggregate missing raw fields.

## 15. Deleting Data: Tombstones, TTL, and Preventing Zombie Resurrection

Sources can delete in multiple ways: soft-delete with `sourceVersion`, hard-delete, status transitions losing eligibility, TTL expiration, or privacy erasure. Projections need explicit contracts for each.

### 15.1. Preventing Deleted Data from Being Recreated

```text
v19: S-101 status DELIVERED
v20: S-101 deleted, tombstone v20
v19: Delayed event arrives
Correct: do not recreate S-101 from v19
```

If the target deletes physically immediately and forgets v20, replaying v19 can `upsert` the record back. Keep a minimal tombstone/negative receipt with version or generation long enough to block replay—at minimum **longer than the possible event replay window**, or rely on another rebuild/source-version verification mechanism.

If business keys can be reused, add an `incarnationId` or domain epoch to distinguish old entities from new ones, never comparing versions across two separate lifecycles.

### 15.2. Deleting Extras Requires Authoritative Proof

Target has `S-102` while a single source read returned empty. Before deleting:
1. Confirm the source read succeeded against the right tenant/Region/read concern.
2. Verify the source genuinely deleted it or the record lost eligibility.
3. Check tombstones/manifests and whether the source read might be stale.
4. Ensure no newer source write makes target v19 valid.
5. Execute a conditional delete scoped by target version/generation.
6. Write an audit record and read back to verify.

**Never** turn a source timeout or permission error into a target delete statement.

### 15.3. TTL Semantics Differ Across Stores

MongoDB TTL deletes asynchronously; Redis TTL/eviction makes cache misses normal; Cassandra TTL creates tombstones requiring repair/compaction; Neo4j usually requires explicit graph deletion workflows. Do not assume every TTL triggers a complete domain event over CDC. For privacy-erasure data, inspect backups, indexes, caches, graphs, exports, and derived aggregates per policy.

## 16. MongoDB: Source, Change Streams, and Point-in-Time Concerns

MongoDB fits well as an authoritative document store when ownership is clear. Reconcilers commonly rely on composite identities `(tenantId, shipmentId)`, atomically updated `sourceVersion`, indexes supporting keyset scans, and Change Streams/outbox to capture updates.

### 16.1. Reading a Keyset Page in Java

Assuming `shipmentId` is immutable and unique within a tenant, backed by a `(tenantId, shipmentId)` index with matching collation and a defined source input manifest.

```java
import java.util.ArrayList;
import java.util.List;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;

import org.bson.Document;
import org.bson.conversions.Bson;

final class MongoPageReader {
    private final MongoCollection<Document> collection;

    MongoPageReader(MongoCollection<Document> collection) {
        this.collection = collection;
    }

    List<Document> readNext(
        String tenantId,
        String lastExclusiveId,
        String upperInclusiveId,
        int pageSize
    ) {
        if (pageSize < 1 || pageSize > 500) {
            throw new IllegalArgumentException("pageSize must be 1..500");
        }

        List<Bson> filters = new ArrayList<>();
        filters.add(Filters.eq("tenantId", tenantId));
        filters.add(Filters.lte(
            "shipmentId", upperInclusiveId));

        if (lastExclusiveId != null) {
            filters.add(Filters.gt(
                "shipmentId", lastExclusiveId));
        }

        return collection.find(Filters.and(filters))
            .sort(Sorts.ascending("shipmentId"))
            .limit(pageSize)
            .into(new ArrayList<>());
    }
}
```

This is strictly a **page reader**, not a multi-page snapshot. Concurrent writes or backdated inserts can cause misses without a manifest/CDC handoff or follow-up reconciliation.

### 16.2. MongoDB Change-Stream Tokens Are Not Indefinitely Usable Cursors

Per MongoDB documentation:
- `resumeAfter` resumes after an event token while history remains.
- `startAfter` handles resuming after `invalidate` per API conditions.
- Pipeline/options upon resume must match; altering them can cause unpredictable behavior.
- The oplog must retain sufficient history; otherwise gaps/unresumable errors occur.
- Tokens are opaque; do not increment or parse meaning into them.
- Drivers may auto-resume certain errors; business `lastAppliedToken` must be persisted **only after sink ACK**.

```text
Event E18, token T18
  -> conditional apply E18 to Neo4j
  -> sink durable ACK
  -> persist lastAppliedToken=T18
  -> restart with resumeAfter(T18)
```

Saving the token before applying E18 risks skipping the event on crash. Applying before saving the token may replay E18 on crash: the sink must be idempotent. If the token falls out of history, run a rebuild/backfill from a new cutover.

### 16.3. Be Careful with `fullDocument` and Update Lookup

A change event may be enriched by looking up the current document; under concurrent writes, the looked-up data is not guaranteed to reflect the snapshot at **each** event's exact instant. If final state is needed, fetch the authoritative source by key and version-guard; if exact change history is required, use event payloads/outbox or pre/post-images where supported by configuration. Do not persist an event's change token until all effects promised by the pipeline are applied.

### 16.4. MongoDB `bulkWrite` Can Have Partial Failures

Use deterministic target IDs, unique constraints, and conditional version updates. An unordered bulk operation may succeed on some rows and fail on others; checkpoints may only advance past the **verified/processed prefix** or per chunk once all operations in the chunk are ACKed. If an ACK is lost, read back the target version/digest and retry with the same operation identity.

## 17. Redis: Cache Drift Differs from Lost Data in Streams

Redis can serve two distinct roles in the same system: a **state cache** or an **event source via Redis Streams**. They require separate reconciliation strategies.

### 17.1. Redis Cache: Checking Existing Entries and Refill Rules

A cache value might store:

```json
{
  "shipmentId": "S-101",
  "status": "DELIVERED",
  "sourceVersion": 18,
  "projectionSchemaVersion": 3,
  "cachedAt": "2026-11-29T09:00:02Z"
}
```

On a cache hit, if a minimum required source version is known, Java can reject a stale cache entry and read the authoritative source. A cache miss **is not a MISSING projection** when TTL/eviction is allowed.

Policies:
- Namespace cache keys by tenant and schema/generation.
- Use version/TTL to prevent serving excessively stale data.
- Invalidate by event or cache-aside depending on the contract.
- When the source updates to v19, a late v18 invalidation event must neither delete the newer cache entry nor overwrite it with v18.
- Simple `SET` with the same value can be idempotent, yet **not** if an older version overwrites a newer version.
- Never store durable CDC checkpoints solely in a key subject to eviction/trimming unless durability/RPO is fully engineered.

### 17.2. Redis `SCAN` Does Not Create Snapshots and May Return Duplicates

Incremental Redis `SCAN` is convenient for inspecting keyspaces, with official caveats:

- A key may be returned **multiple times**.
- A `SCAN` call may return **0 keys** even when the next cursor is non-zero.
- `COUNT` is a **hint**.
- Keys added or removed mid-scan may or may not appear; it is not a snapshot.
- If the keyspace keeps growing, iteration may have no practical termination bound.

```text
SCAN 0 MATCH tracking:* COUNT 100
 -> cursor 235, keys [A, B, C]
SCAN 235 MATCH tracking:* COUNT 100
 -> cursor 510, keys []
SCAN 510 MATCH tracking:* COUNT 100
 -> cursor 0, keys [C, D]  // C can repeat
```

Therefore, never use the number of keys observed via `SCAN` as absolute proof that "Redis contains the entire source." If you truly need exact reconciliation of a **mandatory resident key set**, first build an inventory/manifest per contract and control writers/eviction accordingly.

### 17.3. Redis Streams: Pending Entries and ACKs Belong to the Sync Workflow

With a Redis Streams consumer group:
- `XREADGROUP` delivers events to consumers; un-`XACK`ed events remain in the pending entries list (PEL).
- `XPENDING` helps inspect the pending backlog.
- `XAUTOCLAIM` can reclaim idle pending events after a worker crash.
- `XACK` should only execute **after the sink effect is durable**, unless ownership has been safely handed off to another durable store.

```text
Read event E18
 -> apply version-guarded Neo4j projection
 -> sink ACK
 -> XACK E18

Crash after sink, before XACK:
 -> event reclaimed and replayed
 -> target must stay logically identical
```

If a stream is trimmed via `XTRIM` or deleted too early, pending entries may lose their payloads for replay. Redis 8.2 added `KEEPREF/DELREF/ACKED` options across deletion/trimming operations; **do not assume identical behavior across all Redis releases**. Event retention must exceed worst-case downtime/backfill/reconciliation duration, not just normal consumer processing time.

## 18. Cassandra: Intra-Replica Anti-Entropy Does Not Fix Application Read Models

Cassandra includes **intra-cluster** repair mechanisms to synchronize replica data within token ranges. Per Apache Cassandra documentation, `nodetool repair` compares datasets (Merkle trees) and streams differences among replicas; hints are best-effort and do not replace repair.

**Yet `nodetool repair` knows nothing about a Neo4j projection, Redis cache, or search index built by a Java consumer from Cassandra.**

| Mechanism | Scope | Cannot Handle |
| --- | --- | --- |
| Cassandra read/write consistency level | Requested visibility/durability inside the Cassandra cluster | Lagging MongoDB/Neo4j projections |
| Hints | Assists delivering missed writes to replicas | Not 100% guaranteed, does not replace repair |
| `nodetool repair` | Anti-entropy across Cassandra replicas/token ranges | Buggy Java mappers, lost external outbox events |
| Application reconciliation | Compares Cassandra authoritative rows against derived models | Cannot fix internal replica inconsistency if source reads are untrustworthy |
| CDC/outbox consumer | Emits events to projections | Cannot prove completeness if retained logs lack history |

Ensure source reads use an appropriate consistency level and understand TTLs/tombstones before treating Cassandra as the ground truth. If replicas diverge due to missed repairs or weak consistency levels, the Java reconciler may report false drift.

### 18.1. Iterate by Partition/Clustering Key Rather Than "Scanning Every Row"

Suppose scan event history is modeled as:

```sql
CREATE TABLE scan_events_by_shipment (
    tenant_id text,
    shipment_id text,
    sequence_no bigint,
    event_id text,
    event_type text,
    source_version bigint,
    PRIMARY KEY ((tenant_id, shipment_id), sequence_no)
) WITH CLUSTERING ORDER BY (sequence_no ASC);
```

Querying within a known partition:

```sql
SELECT sequence_no, event_id, event_type, source_version
FROM scan_events_by_shipment
WHERE tenant_id = ?
  AND shipment_id = ?
  AND sequence_no > ?
  AND sequence_no <= ?
LIMIT ?;
```

To iterate **all shipments**, you need a manifest of `(tenantId, shipmentId)` from an authoritative source, or a pipeline/lookup table maintained under contract. Cassandra is not a general SQL analytics DB for arbitrary `WHERE` clauses lacking a partition key. The Java driver's `PagingState` is bound to the exact query/params and is not itself a business checkpoint or snapshot.

### 18.2. Tombstones and Replay Operations

A Cassandra record can expire via TTL, creating a tombstone; if repair/compaction and `gc_grace_seconds` are not managed properly for the topology, deleted data risks resurfacing in certain failure scenarios. Do not assume "running repair on one node" completes the whole cluster or external projections. When idempotency is required, avoid using `COUNTER` updates to replay the same event without proper receipt/transaction semantics.

### 18.3. Aggregating Projections from Cassandra

A shipment has 100 scan events; Neo4j only retains `lastHub`. When scan events arrive out of order, picking the "most recently arrived event" can be wrong if event-time/sequence differs from ingest order. Use a stable sequence and deterministic domain tie-breaker to compute `lastHub`, then persist `sourceVersion/sequence`. If older events are backfilled, protect the projection from downgrades.

## 19. Neo4j: Verify Nodes, Relationships, and Graph Integrity

A graph projection can have the right number of nodes while missing edges or containing cross-tenant relationships. Thus, comparing `count(:Shipment)` alone is insufficient.

**Business identity** should combine `tenantId + shipmentId` with an appropriate constraint; never store Neo4j internal node IDs as durable keys across restores/migrations.

Example constraint on a dedicated projection label:

```cypher
CREATE CONSTRAINT shipment_projection_identity IF NOT EXISTS
FOR (s:ShipmentProjection)
REQUIRE (s.tenantId, s.shipmentId) IS UNIQUE;
```

In production, constraints depend on Neo4j edition/version, data types, and schema; verify syntax and scope for your running release.

### 19.1. Detecting a Class of Tenant Isolation Violations in Relationships

```cypher
MATCH (s:ShipmentProjection)-[:CURRENT_AT]->(h:Hub)
WHERE s.tenantId <> h.tenantId
RETURN s.tenantId AS shipmentTenant,
       s.shipmentId AS shipmentId,
       h.hubId AS hubId,
       h.tenantId AS hubTenant
LIMIT 100;
```

This query catches **one class** of cross-tenant mismatch on existing edges; it does not detect shipments that should have an edge yet **have none**. Detecting missing relations requires comparing expected edges from the source/manifest against existing edges using stable keys for both endpoints and the relationship type.

If a `Hub` can be shared across tenants by business contract, adjust the predicate above; do not assume every cross-tenant link is invalid when the domain permits shared resources.

### 19.2. Conditional Upserts Must Guard Against Concurrent Writers

`MERGE` on business keys prevents duplicate nodes if constraints are configured. However, `SET s.sourceVersion=17` can still overwrite v18 backward. Checking the version in Java followed by an unconditional `SET` **is insufficient** under concurrent transactions; use transactions/locking and conditional update predicates with retries and verification.

A graph projection may also require updating multiple relationships **together for a single shipment version**. If a node is at v18 while its edges remain at v17, checking only node properties falsely reports `IN_SYNC`. Design a `projectionRevision` spanning node + edges, or rebuild per source event with appropriate atomicity.

### 19.3. Neo4j CDC Has Specific Scope and Retention Rules

Neo4j offers Change Data Capture (CDC) in certain editions/offerings, exposing `db.cdc.earliest`, `db.cdc.current`, `db.cdc.query`, and database-scoped change identifiers.

Key caveats:
- Change identifiers **are only valid for the database that generated them**; do not copy them to a restored database as universal tokens.
- CDC mode and transaction log enrichment (`OFF/DIFF/FULL`) depend on configuration/edition.
- Altering or toggling CDC off/on can break continuity or change event structure.
- Transaction log retention can cause change identifiers to expire.
- `elementId` is not universally durable across backup restore/import.
- A CDC stream is not a mechanism for copying all database metadata.

When Neo4j is the **target**, the consumer should persist the last-applied source watermark; when Neo4j is the **authoritative source for another domain**, consume Neo4j's own CDC within its contract and retention bounds. Never confuse Neo4j bookmarks (causal reads) with CDC change identifiers (event positions).

## 20. Aggregations and Non-1:1 Transformations

An `analytics_read_model` may store `countEventsPerHour` or p95 latency rather than individual events. Here, 1:1 key comparison against the source makes no sense. Reconcile **aggregation invariants** instead:

| Metric | Reconciliation Basis | What Not to Do |
| --- | --- | --- |
| Count | Distinct eligible event IDs in window | Count duplicate deliveries as new events |
| Sum | Sum of quantities matching units/eligibility | Add values from overlapping windows |
| Average | `sum/count` or weighted sum/weight | Take an unweighted average of averages |
| Min/Max | Extremes of the eligible set | Infer max from average |
| Ratio | Total numerator / total denominator | Average ratios when denominators differ |
| Percentile | Merge compatible histograms/sketches or raw data | Average per-partition p95 values |
| Distinct count | Exact set or mergeable sketch | Add distinct counts if sets overlap |

### 20.1. Late Events and Correction Propagation

An event timestamped 09:02 might arrive at 09:20. Bucket 09:00–09:05 was already published `FINAL`, yet policy permits corrections. Recomputing the 5m bucket must propagate updates to 1h and 1d rollups, bump `rollupVersion`, and invalidate caches. If raw data passed retention, an archive/replay input is required, or the inability to accurately recompute must be declared.

Matching 1h bucket digests do not prove every event is present if the hash only inspects counts or averages. At minimum, retain mergeable states and `inputCoverage` so recomputation remains possible.

### 20.2. Projection Reconciliation Is Not a Backup

An hourly aggregate table cannot reconstruct lost raw events; a shortest-path graph projection does not preserve all route node attributes. Never claim "keeping 5 years of rollups" satisfies a 5-year raw data retention requirement if business or compliance demands raw history.

## 21. Java 17: Classify Drift Using Explicit Domain Types

The comparison layer should stay decoupled from MongoDB BSON, Redis bytes, Cassandra `Row`, or Neo4j `Record`. Each adapter normalizes inputs into a model adhering to the projection contract.

```java
import java.util.Objects;
import java.util.Optional;

record EntityKey(String tenantId, String shipmentId)
        implements Comparable<EntityKey> {
    @Override
    public int compareTo(EntityKey other) {
        int byTenant = tenantId.compareTo(other.tenantId);
        return byTenant != 0
            ? byTenant
            : shipmentId.compareTo(other.shipmentId);
    }
}

record SourceState(
    EntityKey key,
    long version,
    boolean deleted,
    String status,
    String hubId
) {}

record ProjectionState(
    EntityKey key,
    long sourceVersion,
    int schemaVersion,
    String status,
    String hubId
) {}

enum DriftKind {
    IN_SYNC,
    MISSING,
    STALE,
    AHEAD,
    CONTENT_MISMATCH,
    SCHEMA_MISMATCH,
    DELETE_PENDING
}

record AuditFinding(
    EntityKey key,
    DriftKind kind,
    long sourceVersion,
    Long targetVersion
) {}

final class DriftClassifier {
    private DriftClassifier() {}

    static AuditFinding compare(
        SourceState authoritative,
        Optional<ProjectionState> current,
        int requiredSchemaVersion
    ) {
        Objects.requireNonNull(authoritative);
        Objects.requireNonNull(current);

        if (current.isEmpty()) {
            return new AuditFinding(
                authoritative.key(),
                authoritative.deleted()
                    ? DriftKind.IN_SYNC
                    : DriftKind.MISSING,
                authoritative.version(),
                null
            );
        }

        ProjectionState target = current.orElseThrow();

        if (!authoritative.key().equals(target.key())) {
            throw new IllegalArgumentException(
                "Projection returned a different entity key"
            );
        }

        DriftKind kind;
        if (authoritative.deleted()) {
            kind = DriftKind.DELETE_PENDING;
        } else if (target.sourceVersion()
                    > authoritative.version()) {
            kind = DriftKind.AHEAD;
        } else if (target.schemaVersion()
                    != requiredSchemaVersion) {
            kind = DriftKind.SCHEMA_MISMATCH;
        } else if (target.sourceVersion()
                    < authoritative.version()) {
            kind = DriftKind.STALE;
        } else if (!Objects.equals(
                    authoritative.status(), target.status())
                || !Objects.equals(
                    authoritative.hubId(), target.hubId())) {
            kind = DriftKind.CONTENT_MISMATCH;
        } else {
            kind = DriftKind.IN_SYNC;
        }

        return new AuditFinding(
            authoritative.key(),
            kind,
            authoritative.version(),
            target.sourceVersion()
        );
    }
}
```

**Code scope:** processes *readable source keys* and compares a subset of fields; it does not detect target-only extras. `DELETE_PENDING` is only a candidate: if the projection keeps a tombstone matching the latest version, extend the model/logic to compare target tombstones rather than blindly demanding node deletion.

`DriftClassifier` does not handle timeouts. If source or target adapters fail reads, they **throw up to the audit layer**, never returning `Optional.empty()` on exceptions. An older source snapshot can legitimately make a target appear `AHEAD`; never downgrade versions based on a single comparison.

### 21.1. Example Test Checking Mismatches by Version and Content

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Optional;
import org.junit.jupiter.api.Test;

final class DriftClassifierTest {
    @Test
    void sameVersionDifferentHubIsContentMismatch() {
        EntityKey key = new EntityKey("SHOP-A", "S-101");

        SourceState source = new SourceState(
            key, 18, false, "DELIVERED", "H-9"
        );

        ProjectionState target = new ProjectionState(
            key, 18, 3, "DELIVERED", "H-8"
        );

        AuditFinding finding = DriftClassifier.compare(
            source, Optional.of(target), 3
        );

        assertEquals(
            DriftKind.CONTENT_MISMATCH,
            finding.kind()
        );
    }

    @Test
    void versionAheadMustNotBeOverwritten() {
        EntityKey key = new EntityKey("SHOP-A", "S-101");

        SourceState source = new SourceState(
            key, 18, false, "DELIVERED", "H-9"
        );

        ProjectionState target = new ProjectionState(
            key, 19, 3, "RETURNED", "H-1"
        );

        assertEquals(
            DriftKind.AHEAD,
            DriftClassifier.compare(
                source, Optional.of(target), 3
            ).kind()
        );
    }
}
```

This is a unit test for the classifier; it does not prove snapshot consistency, Neo4j transaction isolation, or Redis script atomicity. Those require integration tests.

## 22. Java Reconciliation Worker: Checkpoint Only After Persisting Findings

A worker can run in **AUDIT_ONLY** mode first to build a discrepancy list without mutating systems. Only once policies/contracts are verified should **REPAIR** mode run against approved findings.

The pattern below uses interfaces with explicit contracts:

```java
import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicBoolean;

record AuditScope(
    String auditId,
    String tenantId,
    String manifestId,
    int requiredSchemaVersion,
    EntityKey upperBound
) {}

record AuditCheckpoint(
    String auditId,
    String manifestId,
    String tenantId,
    int requiredSchemaVersion,
    String ownerId,
    long leaseEpoch,
    long checkpointVersion,
    EntityKey lastVerifiedKey
) {}

interface ManifestSource {
    // Already sorted, unique, scoped, and from frozen input.
    List<SourceState> nextPage(
        AuditScope scope,
        EntityKey lastExclusive,
        int maxItems
    );

    boolean sourceCoverageComplete(AuditScope scope);
}

interface ProjectionReader {
    // Empty = successful read, key genuinely absent in target.
    // On errors, throw; NEVER translate timeout into empty.
    Optional<ProjectionState> read(EntityKey key);
}

interface DurableFindings {
    // Idempotent key (auditId, entityKey), durable ACK.
    void record(AuditScope scope, AuditFinding finding);
}

interface AuditCheckpoints {
    AuditCheckpoint claim(AuditScope scope, String worker);
    AuditCheckpoint renew(AuditCheckpoint current);

    // Atomic CAS on owner, leaseEpoch and checkpointVersion.
    AuditCheckpoint advance(
        AuditCheckpoint current,
        EntityKey lastVerified
    );

    // Only SOURCE-side pass, not entire two-way audit.
    void markSourcePassComplete(AuditCheckpoint current);
}

final class ReconciliationAuditWorker {
    private static final int PAGE_SIZE = 100;

    private final ManifestSource source;
    private final ProjectionReader target;
    private final DurableFindings findings;
    private final AuditCheckpoints checkpoints;
    private final AtomicBoolean stopping = new AtomicBoolean();

    ReconciliationAuditWorker(
        ManifestSource source,
        ProjectionReader target,
        DurableFindings findings,
        AuditCheckpoints checkpoints
    ) {
        this.source = source;
        this.target = target;
        this.findings = findings;
        this.checkpoints = checkpoints;
    }

    void requestStop() {
        stopping.set(true);
    }

    void run(AuditScope scope, String workerId) {
        AuditCheckpoint cp = checkpoints.claim(scope, workerId);

        if (!cp.auditId().equals(scope.auditId())
            || !cp.tenantId().equals(scope.tenantId())
            || !cp.manifestId().equals(scope.manifestId())
            || cp.requiredSchemaVersion()
                != scope.requiredSchemaVersion()
            || scope.upperBound() == null) {
            throw new IllegalStateException("Invalid audit scope");
        }

        while (!stopping.get()
            && !Thread.currentThread().isInterrupted()) {

            cp = checkpoints.renew(cp);

            List<SourceState> page = source.nextPage(
                scope, cp.lastVerifiedKey(), PAGE_SIZE
            );

            if (page.size() > PAGE_SIZE) {
                throw new IllegalStateException(
                    "Page budget exceeded"
                );
            }

            if (page.isEmpty()) {
                if (!source.sourceCoverageComplete(scope)) {
                    throw new IllegalStateException(
                        "Manifest has not been fully verified"
                    );
                }
                checkpoints.markSourcePassComplete(cp);
                return;
            }

            EntityKey previous = cp.lastVerifiedKey();

            for (SourceState row : page) {
                if (stopping.get()
                    || Thread.currentThread().isInterrupted()) {
                    return;
                }

                if (!scope.tenantId().equals(row.key().tenantId())
                    || (previous != null
                        && row.key().compareTo(previous) <= 0)
                    || row.key().compareTo(scope.upperBound()) > 0) {
                    throw new IllegalStateException(
                        "Source ordering/scope violated"
                    );
                }

                cp = checkpoints.renew(cp);
                Optional<ProjectionState> actual =
                    target.read(row.key());

                AuditFinding finding = DriftClassifier.compare(
                    row, actual, scope.requiredSchemaVersion()
                );

                findings.record(scope, finding);
                cp = checkpoints.advance(cp, row.key());
                previous = row.key();
            }
        }
    }
}
```

**Key point:** invoke `findings.record` before `checkpoints.advance`. If the process dies between the two steps, upon restart it re-checks that source key and writes the same finding using an **idempotent audit key**; no observed result is dropped without being durable.

### 22.1. An Illustrative Worker Does Not Replace a Production System

Production additionally requires implementing and testing:
- Source manifest/snapshot with verified **sufficient coverage**, not merely a config flag.
- Checkpoint store with durable CAS, owner/leaseEpoch, versioning, and key-regression prevention.
- Source mutations occurring between audit and recheck: freshness/SLOs and read modes defined by adapters.
- `target.read` error handling; never swallow exceptions.
- Connection limits, jittered retries with deadlines, circuit breakers, and cancellation.
- Retention, encryption, and tenant isolation for audit findings.
- **Target-only pass** scanning the target generation and verifying authoritative absence before marking the full audit complete.
- Separate repair worker using a conditional idempotent sink, re-verifying before delete/upsert.
- Metrics distinguishing scanned/classified/findingRecorded/repaired/verified.

A `SourceState` with `deleted=true` must come from an authoritative source tombstone/receipt. If source hard-deletes erase keys entirely, this worker cannot detect extras on its own, necessitating the separate target-only audit described above.

### 22.2. Handling Failures Between Recording Findings and Checkpointing

```text
Classify S-101 as STALE
Persist finding (audit-77, SHOP-A:S-101) -> committed
CRASH before checkpoint
Restart from previous lastVerifiedKey
Classify S-101 again
Persist same finding ID -> no duplicate logical finding
Advance checkpoint
```

A system should support reclassification: the second pass may observe that the target caught up and record `IN_SYNC` instead of `STALE`. Thus audit results can be **versioned/upserted** by `(auditId, key, observationRevision)` or stored as an observation journal, avoiding locking the initial stale verdict permanently as current reality.

## 23. Separate Audit, Repair, and Rebuild into Three Operational Permissions

A safe production posture distinguishes three modes:

| Mode | Allowed To Do | Forbidden From Doing |
| --- | --- | --- |
| **AUDIT** | Read, compare, record findings/metrics, and report | Mutating/deleting/upserting data |
| **REPAIR** | Conditional upserts/deletes on findings with sufficient proof | Mutating `UNKNOWN`, regressing versions |
| **REBUILD** | Create shadow generation, backfill, CDC catch-up, verify, cut over | Deleting active generation before rollback is ready |

If 10,000,000 `MISSING` findings appear after a 1-minute MongoDB read timeout, **do not let auto-repair run**. Enforce safeguards:
- Stop-the-world or circuit breaker on sudden spikes in missing ratios.
- Sampling/canary verification prior to bulk mutations.
- Per-job/tenant deletion quotas.
- Two-person approval or change management for high-impact bulk deletions.
- Dry-run diff reports and inventory snapshots.
- Lock generation/manifest/schema version into the repair plan.
- Idempotent operations with auditing on every apply.

### 23.1. Decision Hierarchy

```text
Candidate drift
  |
  +-- Source or target read error? -> UNKNOWN, do not mutate
  |
  +-- Within freshness SLO? -> PENDING, recheck later
  |
  +-- Wrong schema version? -> migrate or rebuild
  |
  +-- Confirmed stale/missing and repairable? -> guarded upsert
  |
  +-- Confirmed extra with tombstone/eligibility proof? -> guarded delete
  |
  +-- Widespread corruption or lost CDC history? -> shadow rebuild
  |
  +-- Missing authoritative data/archive? -> incident/limited recovery
```

Once a repair finishes, update the **finding resolution state** and read back to confirm. A "queued" task job does not mean source and target have converged.

## 24. Observing Drift, Lag, and Remediation Progress

Do not monitor only "consumer is alive" or "recent last event time." A consumer can read steadily while failing writes on thousands of events; a projection may display a fresh watermark while old data in one partition stays broken.

| Metric / Signal | Meaning |
| --- | --- |
| `source_committed_watermark` | Committed position per source and partition |
| `consumer_last_fetched_watermark` | Read position, **not** successful processing position |
| `consumer_last_applied_watermark` | Position with confirmed sink effects |
| `projection_published_generation` | Generation/read model currently serving traffic |
| `projection_lag_seconds` | Applied lag within the defined scope |
| `reconciliation_scan_coverage_ratio` | Fraction of manifest key set inspected |
| `reconciliation_keys_verified_total` | Keys validly compared, not merely fetched |
| `reconciliation_findings_total` | Findings count by type and projection |
| `reconciliation_pending_convergence_total` | Discrepancies within the grace period |
| `reconciliation_unknown_total` | Insufficient evidence due to read/snapshot/ACL failures |
| `reconciliation_false_positive_total` | Candidates resolved upon recheck/lag convergence |
| `reconciliation_oldest_unresolved_age` | Age of the oldest unremediated drift |
| `repair_attempts/success/conflict_total` | Repair counts and version guard/CAS conflicts |
| `repair_replay_total` | Repair retries with the same operation ID |
| `repair_delete_candidates_total` | Volume of delete candidates awaiting verification |
| `rebuild_backfill_progress` | Fraction of manifest materialized in shadow |
| `rebuild_cdc_catchup_lag` | Distance remaining to the cutover watermark |
| `rebuild_verification_failures` | Partitions failing invariant checks |
| `change_stream_history_headroom` | Time remaining before resume tokens expire |
| `dead_letter_unresolved_total` | Unprocessed/unreconciled events |
| `graph_integrity_mismatches` | Orphan nodes, missing edges, wrong tenants |
| `aggregate_count_sum_diff` | Rollup metric discrepancies |
| `source_target_query_latency_p95/p99` | Reconciliation read cost/latency |
| `tenant_scan_budget_exceeded` | Risk of one tenant exhausting shared resources |

Never use `shipmentId`, `eventId`, `resumeToken`, or user IDs as metric labels: cardinality and privacy issues quickly become severe. When investigating specific records, use access-controlled, retention-bounded audit logs.

### 24.1. Freshness SLOs Can Be Measured by Version and Time

Example operational target: **99.9% of eligible updates become visible in the projection within 120 seconds**. Measuring this accurately requires source commit timestamps and proof the target applied the matching version, not merely timestamps emitted by Java consumer logs.

This SLO does not imply every external `Query` is a strong read. If the target is eventually consistent, measure when the **read path can observe** the new version per contract. Batch analytics may permit watermarks several hours behind; never apply one SLO across all projections.

### 24.2. Alerts Must Inspect Per-Partition Backlog and Error Rates

If one consumer partition stalls while others proceed, the global max watermark still looks fresh. Monitor the **minimum per-partition applied watermark**, lag distribution, oldest unresolved finding, DLQ, and source history retention headroom. When source retention is nearing exhaustion with an unprocessed backlog, prioritize preserving history/starting recovery before minor optimizations.

### 24.3. A Reconciliation Report Must Declare Its Conclusion Boundaries

```json
{
  "auditId": "audit-77",
  "projection": "shipment-search-v3",
  "snapshotManifest": "manifest-2026-11",
  "generation": "gen8",
  "scanCoverage": 1.0,
  "sourceSidePassComplete": true,
  "targetOnlyPassComplete": true,
  "verifiedKeys": 1000000,
  "pendingConvergence": 100,
  "unresolvedDrift": 4,
  "unknown": 0,
  "lastAppliedWatermark": "opaque-source-position",
  "result": "FAILED_VERIFICATION"
}
```

`scanCoverage=1.0` here represents coverage of the closed manifest, not "100% of all shipments ever existing historically." `result=FAILED_VERIFICATION` because 4 unresolved drifts remain; never flip it to PASS merely because `verifiedKeys` is large.

## 25. Runbook: Handling Large-Scale Drift Without Harming the Source

### 25.1. Investigate Before Repairing

1. **Determine scope:** tenant, projection, generation, schema, data class, and earliest observed mismatch.
2. **Check health:** MongoDB read concern/primary, Redis eviction/Streams pending, Cassandra replica availability, Neo4j transactions/CDC.
3. **Separate known vs. unknown:** if the source is unhealthy, never issue deletes based on empty results.
4. **Check freshness SLO:** is the gap converging or past acceptable bounds?
5. **Sample authoritative keys** at proper consistency alongside target version/schema/digest.
6. **Verify mapper/contract:** did a recent schema change alter canonical fields?
7. **Inspect change sources:** outbox/CDC retention, tokens, DLQ, event gaps, source ownership.
8. **Check version conflicts:** does the target hold newer versions, or is a consumer concurrently applying updates?
9. **Isolate:** single tenant/partition or whole generation; correlated with any deployment?
10. **Formulate repair plan:** audit-only or small conditional repairs first; shadow rebuild if widespread.
11. **Execute with guardrails:** concurrency limits, dry runs, delete quotas, rollback plan, and audit logging.
12. **Verify post-repair:** key membership, field versions, canonical digests, tombstones, graph edges, aggregates, and watermarks.
13. **Close incident:** root cause, gap duration, UX/privacy impact, preventive action items.

### 25.2. When to Pause Auto-Repair

Pause immediately if any of these signals appear:
- `MISSING` spikes simultaneously with source read errors.
- Source snapshot/manifest is no longer trustworthy.
- CDC resume token lost history, leaving an unknown gap of missed events.
- Reconciler reports target `AHEAD` at large scale without explanation.
- Repair version guards trigger widespread conflicts.
- Personal data deletion requests arrive while retention/tombstone policies are unclear.
- Inconsistent schemas/mappers are currently rolled out across instances.
- Target indexes/constraints are not ready.
- Rebuild meets row counts yet fails graph/aggregate invariants.

Never chase "zero drift" by disabling guards or ignoring `UNKNOWN`; that turns an audit into a new source of corruption.

### 25.3. When to Switch to Rebuild

Prefer a shadow rebuild when:
- A buggy mapper release generated malformed projections at scale.
- Event logs lack sufficient history to replay missing segments.
- Constraints or identity mappings changed incompatibly.
- Many target-only/orphan records cannot be accurately resolved via small patches.
- Aggregate states cannot reverse individual contributions.
- The projection is no longer trustworthy for proving per-record lineage.
- Upgrading index/schema versions requires verified migration.

If source data itself is lost, trigger backup/archive/incident response; never claim a rebuild can recover data whose source no longer exists.

## 26. Test Matrix: From Routine Drift to Crash-During-Rebuild

Tests should span unit, integration, fault-injection, and load tests. Scenarios involving failovers, stream expiration, or bulk deletions must execute only in authorized test environments.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| D01 | Source and target share key/version/schema/fields | `IN_SYNC` |
| D02 | Key in source, absent in target, past SLO | Confirmed `MISSING` candidate |
| D03 | Target version lower than source | `STALE`, do not immediately alert within grace |
| D04 | Same version, differing field | `CONTENT_MISMATCH` |
| D05 | Target schema v2, contract v3 | `SCHEMA_MISMATCH`, requires migration/rebuild |
| D06 | Target version higher than source read | `AHEAD`, do not downgrade |
| D07 | Source hard-deleted, target still holds item | `EXTRA` only after authoritative absence proof |
| D08 | Source read timeout, target still holds item | `UNKNOWN`, strictly no auto-delete |
| D09 | Redis cache key removed by TTL | Normal cache miss, not a missing required projection |
| D10 | Redis cached entry matches key with stale version | Stale cache, refill/invalidate per policy |
| D11 | Redis `SCAN` returns duplicate keys | Deduplicated/idempotent audit, no double counting |
| D12 | Redis `SCAN` returns empty page, non-zero cursor | Continue iteration |
| D13 | Redis keyspace mutates mid-SCAN | Do not claim snapshot |
| D14 | Redis Streams sink commits, crash before XACK | Safely reclaimed/replayed, no duplicate effects |
| D15 | Redis Streams trims a pending message | Detect lost payload, open recovery gap |
| D16 | Redis 8.2+ trim options vs. older releases | Capability/version verified |
| D17 | MongoDB Change Stream duplicate delivery | Idempotent target update |
| D18 | MongoDB event v17 arrives after v18 | Version guard keeps v18 |
| D19 | MongoDB token within history retention | Resumes from last-applied without dropping events |
| D20 | MongoDB token beyond history retention | `NEEDS_REBUILD` or backfill, never silent resume from now |
| D21 | MongoDB invalidate event | Follow `startAfter` protocol if supported/eligible |
| D22 | MongoDB pipeline changed on resume | Reject/initiate verified cutover |
| D23 | Snapshot scanned before opening CDC too late | Test catches gap, replaced with no-gap handoff |
| D24 | Backfill v18 arrives after CDC v19 | Target retains v19 |
| D25 | Delete v20 followed by replayed insert v19 | Tombstone prevents resurrection |
| D26 | Matching versions, differing canonical digests | Report conflict, never overwrite silently |
| D27 | Differing JSON field order | Canonical digests match |
| D28 | Differing timestamp/decimal serialization | Canonicalization preserves semantics/precision |
| D29 | Source count == target count, differing keys | Two-way key diff detects missing/extra |
| D30 | Source-side scan without scanning target | Do not claim target-only extras were checked |
| D31 | Page fetched only, finding not persisted | Do not advance `lastVerifiedKey` |
| D32 | Finding persisted, crash before checkpoint | Replaying same audit key causes no duplication |
| D33 | Two competing audit workers | Lease/CAS/fencing rejects stale owner |
| D34 | Source key mutates between two pages | Manifest/snapshot detects mismatch or triggers reconciliation |
| D35 | Target has duplicate graph node due to missing constraint | Integration test catches duplicate |
| D36 | Neo4j nodes present, `CURRENT_AT` edge missing | Relationship audit detects it |
| D37 | Neo4j edge links across tenants | Policy/graph check detects violation |
| D38 | Neo4j CDC identifier from restored database | Reject incompatible token |
| D39 | Neo4j CDC toggled OFF then ON | Detect broken continuity, trigger rebuild/cutover |
| D40 | Unrepaired Cassandra replicas, varying read CL | Never use stale reads as deletion proof |
| D41 | Cassandra `nodetool repair` completes | Does not mark Neo4j projection repaired |
| D42 | Cassandra paging state with altered params | Reject token, enforce consistent query/manifest |
| D43 | Cassandra tombstone TTL and late replay | Prevent recreating deleted data due to missing negative receipt |
| D44 | 5m aggregate corrected for late event | 1h/1d rollups invalidated/recomputed |
| D45 | Average across 2 windows with different counts | Merge `sum/count`, never average averages |
| D46 | p95 histogram across partitions | Merge histograms/sketches, never average p95s |
| D47 | Target-only extra with source read permission error | `UNKNOWN`, no deletion |
| D48 | Auto-repair suddenly sees 90% missing records | Circuit breaker/dry run blocks bulk delete |
| D49 | Repair write ACK lost | Readback/version/receipt check then retry same operation |
| D50 | Repair v18 races with CDC v19 | Never downgrade; recheck v19 |
| D51 | Shadow gen8 backfill done while CDC lags | Do not cut over |
| D52 | Shadow gen8 caught up yet checksum differs | `FAILED_VERIFICATION`, no cutover |
| D53 | Rebuilding mapping v4 while readers support v3 only | Compatibility gate rejects switch |
| D54 | Cut over to gen8; gen7 stops receiving updates | Rollback requires CDC catch-up/conditions |
| D55 | Target scan finishes while source scan still runs | Audit incomplete |
| D56 | Tenant A requests auditing tenant B's keys | Scope/ACL denies request |
| D57 | Resume token/PII appears in metric labels/logs | Redaction policy prevents leak |
| D58 | 1% audit sampling finds zero errors | Do not claim full audit |
| D59 | One partition lags while global max watermark is fresh | Monitor min/partition lag distribution |
| D60 | Source data TTL-expired with no archive | Report recovery limits, never fake completeness |

### 26.1. Unit Tests Do Not Prove Integration Guarantees

`DriftClassifierTest` only verifies internal Java comparison logic. It does not prove:
- Correct MongoDB source snapshot coverage and read concern.
- Actual Redis pending claim and stream retention behavior.
- Cassandra replica repair or tombstone correctness.
- Neo4j unique constraints, transaction retries, or cross-tenant paths.
- Atomicity of search index alias switches across all clients.
- That driver cancellations/timeouts leave no ambiguous effects.

Integration tests against real database versions, topologies, and failure modes (in test environments) are needed, along with load tests spanning millions of records/partitions.

### 26.2. A Valuable Rebuild Verification Sequence

1. Build a manifest of 1,000 shipments, 100 archived/ineligible records, and 10 hard deletes with tombstones.
2. Seed gen7 with several stale/missing/extra/mismatched edges.
3. Establish a valid cutover log position and start backfilling gen8.
4. During backfill, write v19 for a shipment already read at v18.
5. Verify CDC v19 applies before backfill v18 arrives, and the target never downgrades.
6. Execute delete v20, then replay v19; verify the target does not resurrect it.
7. Inject a crash after sink ACK but before checkpointing; confirm the worker resumes idempotently.
8. Force a MongoDB Change Stream history gap; verify the job fails with `NEEDS_REBUILD` instead of silently publishing gen8.
9. Without a gap, replay to watermark, run full keyset diff plus graph/aggregate checks.
10. Test a canary generation switch; validate query latency and tenant isolation.
11. Once gen8 is live, continue writes; test planned rollback to verify gen7 does not silently become stale.
12. Re-audit after 24h to confirm drift stays within SLO with zero unknown findings.

## 27. Hands-On Exercise: Reconciling and Rebuilding a Shipment Tracking View

A delivery platform uses:
- **MongoDB Shipments** as the source for `status`, `currentHubId`, and version.
- **Redis** as a TTL cache for lookup statuses.
- **Cassandra** storing scan event history by shipment/sequence.
- **Neo4j** as the read model for hub/tracking relationships.
- **Search index** for list filtering; currently schema v2, upgrading to v3.
- Java workers emitting changes via transactional outbox or MongoDB Change Streams.

Simulated incidents:
- MongoDB recorded `S-101 v18 = DELIVERED`; Neo4j is still at v16.
- Search index is missing S-103 even though the record is active.
- Neo4j has a relationship from S-105 pointing to a hub owned by another tenant.
- Redis cache holds S-104 v17 while the source is at v19.
- Shipment S-106 was deleted at v20, yet event v19 gets replayed.
- `shipment_search_v2` must be rebuilt into `shipment_search_v3` while writes continue.

**Tasks:**

1. Draw an ownership map per store, distinguishing cache/authoritative/projection/event log.
2. Define projection contracts for Neo4j and the search index with eligibility and `schemaVersion`.
3. Design `EntityKey`, `sourceVersion`, `sourceEventId`, `canonicalDigest`, and tombstones.
4. Classify scenarios S-101..S-106, stating what additional evidence is required before repair.
5. Implement a canonicalizer with type tags/field ordering and test null/missing, decimals, and timestamps.
6. Implement the Java classifier returning `IN_SYNC`, `MISSING`, `STALE`, `AHEAD`, `CONTENT_MISMATCH`.
7. Build per-tenant/partition audit manifests using keyset pagination and `lastVerified` checkpoints.
8. Implement source-side + target-only passes to catch both missing and extra entries.
9. Test a 20-second consumer lag against a 120-second SLO; explain why it is not yet an incident.
10. Design version-guarded upserts ensuring v19 cannot be downgraded to v18.
11. Design negative receipts/tombstones preventing v19 from resurrecting S-106 deleted at v20.
12. For MongoDB, explain no-gap snapshot + Change Stream handoff and oplog retention bounds.
13. For Redis, distinguish cache misses from missing required projections; test duplicate/empty `SCAN` pages.
14. For Redis Streams, describe `XREADGROUP`, `XACK`, `XPENDING`, and `XAUTOCLAIM` after crashes.
15. For Cassandra, distinguish replica `nodetool repair` from application reconciliation.
16. For Neo4j, check orphan relationships, uniqueness constraints, and database-scoped CDC identifiers.
17. Create shadow gen3, backfill from manifest, replay CDC to the cutover watermark, and run a full audit.
18. Test changing mapper versions mid-rebuild, ensuring `sourceVersion` and `schemaVersion` are never confused.
19. Propose generation routing/alias switches and rollback procedures under ongoing writes.
20. Enforce max mutation/delete quotas, canary checks, and approvals for bulk repairs.
21. Write at least 15 tests from D01..D60, including 5 fault-injection tests at data-loss boundaries.
22. Build dashboards tracking consumer lag, unresolved findings, oldest drift, rebuild coverage, and stream history headroom.
23. Simulate a source timeout; prove it generates zero delete commands.
24. When source history is lost without archives, clearly document what **cannot** be recovered.

**Passing Criteria:** never treat all derived data as authoritative, never emit deletes from read errors, include identity/version/idempotency in all repairs, and cut over only when the new generation **covers exact inputs, catches up on changes, and passes verification**.

## 28. Production Checklist for Auditing, Repairing, and Rebuilding

1. **Clear ownership:** every field/aggregate has a confirmed authoritative source.
2. **Projection contract:** identity, eligibility, transformations, schema version, and deletes.
3. **Distinguish caches from required indexes:** a cache miss alone is not drift.
4. **Track provenance:** `sourceVersion`, `schemaVersion`, `eventId`, generation, and watermarks.
5. **Proper canonicalization:** normalize types/units/nulls/timestamps/sets; do not arbitrarily hash raw JSON.
6. **Go beyond counts:** check keysets, versions, digests, and graph/aggregate invariants.
7. **Only successful source reads count as proof:** timeouts/permission errors never mean "absent."
8. **SLO-based grace periods:** separate normal lag from persistent drift.
9. **Scoped watermarks:** source committed differs from consumer fetched/applied.
10. **Two-way reconciliation:** source-only and target-only passes avoid missing extras.
11. **Use snapshots/manifests:** multi-page scans do not automatically share one point-in-time.
12. **Durable checkpoints:** `lastVerified` advances only after comparison/repair outcomes are persisted.
13. **CAS, leases, and fencing:** prevent stale workers from writing backward.
14. **Idempotent repairs:** the same operation ID yields the same logical effect.
15. **Version guards:** older events never overwrite newer versions.
16. **Tombstones/negative receipts:** deletes cannot be resurrected by stale events.
17. **No-gap cutovers:** snapshot + CDC/outbox handoffs must have proven boundaries.
18. **Sufficient log retention:** backfill + retry + recovery fit within replayable history.
19. **Never hide lost tokens:** mark `NEEDS_REBUILD` or run a backfill.
20. **MongoDB:** opaque Change Stream tokens, matching pipeline/options, valid oplog history.
21. **Redis cache:** TTL/eviction is normal; do not enforce full completeness on caches.
22. **Redis SCAN:** duplicates/empty pages/mutating keyspaces; never a snapshot.
23. **Redis Streams:** pending entries, reclaim, and `XACK` after durable sink effects.
24. **Cassandra:** internal replica repair differs from application projection repair.
25. **Cassandra data model:** partition/clustering keys, TTL/tombstones, CL, and paging constraints.
26. **Neo4j:** verify node/edge identity, uniqueness, tenant isolation, and relationship integrity.
27. **Neo4j CDC:** verify edition, database ID, log retention, and CDC mode.
28. **Aggregates:** reconcile mergeable states/coverage; never average p95 values.
29. **Shadow rebuilds:** provision new generation, backfill, catch up, verify, then cut over.
30. **Conditional rollback:** old generations can go stale after cutover.
31. **Dry-runs and mutation quotas:** block auto-repair from mass deletion.
32. **Treat UNKNOWN as a first-class state:** never force it into `MISSING` or `IN_SYNC`.
33. **Measure quality:** oldest drift, unresolved count, reconciliation coverage, per-partition lag.
34. **Security:** tenant isolation, least privilege, and keeping PII and resume tokens out of logs/metrics.
35. **Integration/fault tests:** test crash windows, stale events, token loss, tombstones, and failovers.
36. **Runbooks:** define repair/rebuild/cutover authority, rollback paths, and incident escalation triggers.

## 29. Technical References and Version Boundaries

- [MongoDB Change Streams](https://www.mongodb.com/docs/manual/changestreams/): `resumeAfter`, `startAfter`, matching pipeline/options, oplog history, and resume tokens.
- [MongoDB Java Sync Driver](https://www.mongodb.com/docs/drivers/java/sync/current/): keyset/aggregation/bulk writes, transactions, and error handling.
- [Redis SCAN](https://redis.io/docs/latest/commands/scan/): duplicate keys, empty pages, `COUNT` hint, and limited guarantees when the keyspace mutates.
- [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/): consumer groups, pending entries, and stream lifecycle.
- [Redis XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/): reclaiming pending messages and handling trimmed payloads.
- [Redis XTRIM](https://redis.io/docs/latest/commands/xtrim/): retention/trimming and `KEEPREF/DELREF/ACKED` behavior changes in Redis 8.2+.
- [Apache Cassandra Repair](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/repair.html): Merkle trees, replica consistency, `nodetool repair`, and anti-entropy scope.
- [Apache Cassandra Java Driver Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/): `PagingState`, `AsyncResultSet`, and identical-query constraints.
- [Neo4j CDC Introduction](https://neo4j.com/docs/cdc/current/): edition/feature scope and identity caveats.
- [Neo4j CDC Procedures](https://neo4j.com/docs/cdc/current/procedures/): `db.cdc.current`, `db.cdc.earliest`, and database-scoped change identifiers.
- [Neo4j CDC Troubleshooting](https://neo4j.com/docs/cdc/current/troubleshooting/): invalid identifiers, transaction-log retention, and continuity.
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/): sessions, managed transactions, and resource lifecycle.
- [Neo4j Cypher Manual](https://neo4j.com/docs/cypher-manual/current/): unique constraints, matching, and query execution.

**Implementation Note:** driver releases, editions, topologies, and retention policies evolve over time. Before operating in production, verify which features are actually enabled in MongoDB, Redis, Cassandra, and Neo4j. The Java/Cypher examples in this article illustrate contracts and checkpoints and do not replace integration tests or an approved migration script.

**Conclusion:** reconciliation is not a one-off row-count check; it is a disciplined process of **defining authoritative sources, fixing scope, comparing exact identities/versions/schemas/content, distinguishing lag from drift, and repairing conditionally**. When derived data is no longer trustworthy, build a shadow generation from a source with sufficient history, bridge the snapshot with CDC without update gaps, verify thoroughly, and switch traffic only afterward. For Java applications accessing MongoDB, Redis, Cassandra, and Neo4j, quality is determined not by retry counts, but by **proof of completeness, correctness, and rebuildability of derived data**.

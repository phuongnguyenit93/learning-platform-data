# Batch Export/Import and Resumable Progress Tracking in NoSQL

## 1. Problem: The Process Crashed After Importing 80 Million Records

A Java system must migrate 100 million documents from an old NoSQL cluster to a new one. On the first attempt, the deployment team runs:

```text
Source NoSQL --read all--> Java process --insert all--> Target NoSQL
```

After 12 hours, about 80 million records had been processed when the job host lost connectivity. There is no reliable record of which records were durably written, which were merely buffered in memory, or which batches the server committed without returning a response to the client. One person suggests restarting from scratch; another wants to skip the first 80 million records.

Both approaches are dangerous:

- Restarting with non-idempotent `insert` operations can create duplicate business records or unique key errors.
- Skipping 80 million records based on an in-memory counter risks **losing data** if the trailing items were never durably written.
- Using `skip(80000000)` can be extremely slow; if the source mutates during export, offset positions shift.
- A timed-out write batch may have **committed partially or completely** even though the program saw an exception.
- If the source continues receiving writes throughout those 12 hours, copying data at staggered instants does not produce a consistent snapshot.

This lesson belongs to the chapter **Migration and Evolution** of the **Database NoSQL** module. Its goal is to design a **batch export/import pipeline capable of pausing, resuming, tracking progress, and recovering from faults** while preserving data correctness and limiting impact on the live serving system.

Core idea:

> **How far a job has "read" is not necessarily how far it has "durably written." A trustworthy resume point must sit behind a durable processing boundary, be bound to the source identity, and be verified via idempotency/reconciliation.**

## 2. Learning Objectives

After this lesson, you should be able to:

1. Distinguish **bulk export**, **bulk import**, **online migration**, **backfill**, **read model rebuild**, and **snapshot + CDC catch-up**.
2. Plan a migration around schemas, partitioning, indexes, sensitive data, consistency, and downtime budgets.
3. Choose source traversal mechanisms: **keyset pagination**, cursors, partition scans, opaque continuation tokens, and snapshot boundaries.
4. Size **batches** by record count, bytes, time, throughput, and per-engine NoSQL limits.
5. Define checkpoints by **run ID, source identity, partition/range, cursor/last key, snapshot generation, and sink commit**.
6. Explain why **at-least-once + idempotent writes** is usually easier to operate than vague "exactly-once" promises.
7. Design idempotency at the document/item level, conditional revision updates, and output chunk manifests.
8. Handle crash windows, ambiguous commits, partial write failures, retries, poison records, and expired continuation tokens.
9. Measure progress via **records/bytes processed, persisted, verified, lag, and confidence-bounded ETAs**, rather than an arbitrary percentage.
10. Apply these practices with MongoDB, DynamoDB, Cassandra, Redis, Elasticsearch/OpenSearch, and Java 17.
11. Build runbooks from dry-run to cutover, rollback, verification, and decommission.

## 3. Core Terminology: All Are "Migrations," Yet Contracts Differ

| Task | Input | Output | Characteristics |
|---|---|---|---|
| **Export** | Source NoSQL | File/object stream or staging dataset | May require snapshots and manifests |
| **Import** | File/object stream or other source | Target NoSQL | Requires durable writes, retries, and indexing |
| **Backfill** | Existing source | New fields/indexes/read models | Typically runs while writes continue |
| **Offline migration** | Source writes paused | Target after bulk copy | Simpler cutover, requires downtime |
| **Online migration** | Source taking live writes | Target in parallel | Requires change capture and cutover |
| **CDC replay** | Ordered change log | Sink projection | Requires offsets/tokens and idempotency |
| **Restore** | Backup/snapshot + logs | System state at recovery point | RPO/RTO and integrity |

### Two Layers of Goals

**Data correctness:** no missing records, no duplicate side effects, no old versions overwriting newer ones, no lost deletes/TTLs, and intact tenant isolation.

**Operational stability:** bounded load, clear visibility into job phases, resumability across restarts/failovers, resource monitoring, and rollback paths.

Reading 100 million records proves only that the source read path ran; **it does not prove the target serves equivalent business outcomes**.

## 4. Overall Architecture of a Safe Job

```text
                   CONTROL / METADATA PLANE
          +------------------------------------+
          | jobId, source identity, schema     |
          | snapshot boundary, partitions     |
          | checkpoint, lease, counters       |
          | chunk manifest, audit, errors     |
          +------------------------------------+
                  ^                      |
                  | progress             | work assignment
                  |                      v
Source NoSQL --> Reader --> Transformer --> Bounded queue --> Writer --> Target
                   |             |                            |
                   |             |                            v
                   |             +-----------------------> Verify/repair
                   |
           Source snapshot / change log
```

Components:

- **Reader:** fetches data in a resumable order or partition strategy.
- **Transformer:** converts schemas, normalizes data types, filters permitted fields, and maps IDs.
- **Writer:** pushes records into the target via bulk/conditional APIs and inspects per-item outcomes.
- **Checkpoint store:** persists durable progress markers and run metadata independently of process heap.
- **Manifest:** describes generated chunks, checksums, counts, ranges, and versions.
- **Verifier:** reconciles counts, hashes/revisions, and business invariants.
- **Controller:** assigns ranges, manages timeouts/leases/fencing, pause/resume/cancel, and throttling.

Some implementations combine these components into a single Java application. What matters are the **boundaries and contracts**, not necessarily deploying separate microservices.

## 5. Define Scope and Acceptance Criteria Before Writing Code

An example plan:

```yaml
migration:
  id: "orders-v2-2026-11"
  purpose: "move order read model to new NoSQL target"
  source:
    cluster_id: "orders-source-prod"
    database: "orders"
    collection: "orders"
    scope: "approved tenant partitions"
  target:
    cluster_id: "orders-target-prod"
    database: "order_views"
    collection: "orders_by_customer"
  schema_version: 2
  consistency: "snapshot-and-cdc"
  correctness:
    unique_order_identity: true
    preserve_deletes: true
    no_stale_overwrite: true
  constraints:
    load_budget: "approved source and target capacity"
    max_parallelism: "measured limit"
  rollback: "source remains authoritative until acceptance"
```

This is **illustrative metadata**, not a ready-made tool configuration.

### Questions to Answer Before Running

1. Which database/cluster/version are source and target?
2. Are we migrating all data or a tenant/time-range subset?
3. Are attachments, indexes, TTLs, tombstones, ACLs, and metadata included?
4. Do data types change? How are BSON Date, UUID, Decimal, binary, and null/missing converted?
5. Does the source keep taking writes during bulk copy?
6. Is consistency required at a single snapshot or is eventual convergence acceptable?
7. What are the RTO/downtime/cutover deadlines?
8. Is rolling back to source safe once target has accepted writes?
9. Who is authorized to read/move PII and where are dumps stored?

Without clarifying these questions, tuning batch size or worker count is optimizing **an undefined job**.

## 6. Distinguish Four Progress Milestones

A batch of 500 records may pass through:

```text
SOURCE READ       500 records obtained
      |
      v
TRANSFORMED       498 valid, 2 quarantined
      |
      v
SINK REQUESTED    498 writes sent
      |
      v
SINK CONFIRMED    496 applied, 2 retryable
      |
      v
CHECKPOINTED      only contiguous durable prefix advanced
      |
      v
VERIFIED          source/target correctness checked
```

These numbers **differ intentionally**.

| Counter | Meaning | Usable as Recovery Checkpoint? |
|---|---|---|
| `records_read` | Reader fetched data | **No** if writer is not yet durable |
| `records_transformed` | Transformation succeeded | No |
| `records_attempted` | Sink API invoked | No |
| `records_applied` | Sink ACKed at configured level | Supporting evidence, insufficient alone under async/partial errors |
| `records_checkpointed` | Contiguous durable progress persisted | **Yes**, per protocol |
| `records_verified` | Reconciled against source/expected state | Independent correctness evidence |

A job with `records_read=1000000` yet `records_checkpointed=700000` is only safe to resume from 700000 with idempotent retries. If a dashboard displays "100%" from read counts, operators draw false conclusions.

## 7. Define the Source Snapshot Boundary

When the source accepts concurrent writes, reading page by page at different instants produces a "blended snapshot":

```text
T0 source: O1=PENDING, O2=NEW
T1 export page 1 includes O1=PENDING
T2 writer changes O1=PAID, O2=CANCELED
T3 export page 2 includes O2=CANCELED
```

The export file contains states from **two different instants**. That may be acceptable for an eventual backup under contract, yet it cannot be claimed as snapshot-consistent without a proper mechanism.

### Three Strategies

1. **Temporary write pause:** pick a freeze boundary, export, import, verify, cut over. Easier to reason about, requires downtime.
2. **Snapshot-consistent read:** if the engine offers a snapshot/PITR/read timestamp with sufficient retention, read at a single point.
3. **Snapshot + CDC:** establish a baseline at a snapshot/high-water mark, then replay changes from that boundary until target catches up for cutover.

The third option is most often needed for online migration, yet harder because you must coordinate **zero gaps between scan and change capture**.

## 8. Snapshot + CDC: Avoiding Lost-Update Gaps

Anti-pattern:

```text
09:00 start full scan
09:40 scan complete
09:41 start CDC from "now"
```

An update occurring at 09:20 on a record **already scanned at 09:05** is absent from the latest baseline and absent from CDC starting at 09:41 → **lost update**.

### Sounder Model

```text
Source
  |
  +-- establish consistent snapshot boundary S
  |         |
  |         v
  |      bulk scan at S -----------> target baseline
  |
  +-- retain/capture changes from S
            |
            v
        CDC replay ----------------> target revisions
            |
            v
      catch up to verified boundary C
            |
            v
         cutover
```

Depending on the engine, CDC may need to start **before the snapshot**, use a connector-coordinated snapshot phase, or rely on a guaranteed log position/transaction timestamp. Never guess `now()` as a substitute for a source-consistent position.

### Handling Late-Arriving Events

During concurrent snapshot loading and replay:

```text
CDC updates O1 to revision 12.
Later snapshot loader writes O1 revision 9.
```

With unconditional upserts, snapshot v9 can **overwrite newer data**. Use source revision/ordering guards or a staging/cutover protocol so the final state stays revision 12.

## 9. Choosing a Source Traversal Strategy

| Technique | Best Fit | Resume Limitations |
|---|---|---|
| Offset/`skip` | Small, static datasets | Deep scans expensive; inserts/deletes shift positions |
| Keyset/seek by immutable key | Stable index-ordered scans | Requires unique key, exact sort/predicate |
| Server cursor | Streaming within one session | Cursor has TTL and breaks on process crash |
| Opaque SDK paging token | APIs like DynamoDB/Cassandra | Token bound to query/partition, may be short-lived |
| Partition/range scan | Large datasets, parallelizable | Must avoid overlaps/gaps and checkpoint per range |
| Snapshot/file chunks | Staged object-storage exports | Needs manifests, immutable parts, and integrity checks |
| Change-log offset | Incremental CDC replay | Must guarantee source retention/identity |

### Avoid Deep Offsets as "Checkpoints"

```text
Resume with skip(80_000_000)
```

In many databases, the server still walks through vast numbers of records. When the source mutates, offset positions shift and cause duplicates or gaps.

### Keyset with Descending Sort

Sorting `createdAt DESC, id DESC`, the next page needs:

\[
createdAt<t_{\mathrm{last}}\;\lor\;
(createdAt=t_{\mathrm{last}}\land id<id_{\mathrm{last}})
\]

Persist the full sort tuple in the checkpoint. Timestamps can collide; saving only `createdAt` skips unexported records sharing the same timestamp.

### Keyset Is Not a Snapshot

If sort keys are mutable or records are inserted/deleted mid-scan, keyset traversal can still miss or duplicate records relative to a point-in-time set. Therefore define a **consistency boundary, immutable keys, and CDC** when exact accuracy is required.

## 10. Partitioning Data for Parallel Export/Import

Do not force a single worker to walk the entire keyspace. You can partition:

```text
Source key space
  Range A:  [0000, 2500)
  Range B:  [2500, 5000)
  Range C:  [5000, 7500)
  Range D:  [7500, MAX]

Worker A -> checkpoint A
Worker B -> checkpoint B
Worker C -> checkpoint C
Worker D -> checkpoint D
```

### Mandatory Conditions

- Every record belongs to **one range** under the defined partition strategy.
- `[start, end)` boundaries do not overlap.
- Keys/collations/BSON types compare accurately.
- Each range has an independent checkpoint.
- Upon reassignment, the old worker cannot keep writing illicitly.
- Aggregate progress never uses a job-wide `max(lastKey)`.

### Skewed Data Distributions

Splitting by raw ID ranges might put 90% of records in Range A while three other ranges stay nearly empty. Use histograms/sampling/counters/hash or partition-key splits, or adaptive splitting—while preserving **snapshot definition, ownership, and checkpoints**.

### Partition Scope Matters More Than Worker Count

In Cassandra/DynamoDB, reading the same hot partition with 100 workers can worsen contention. In a MongoDB sharded cluster, splitting along shard keys/snapshot indexes avoids costly scatter-gather. Measure actual read units, disk I/O, and per-shard pressure before increasing parallelism.

## 11. Opaque Continuation Tokens Are Not Sequence Numbers

A source API response:

```json
{
  "items": ["..."],
  "nextToken": "opaque-source-token"
}
```

The token may encode partition positions, query plans, last evaluated keys, or session state. Never parse, modify, or reconstruct it from a page number.

### Bind Tokens to Queries

Checkpoints should store:

```text
source_cluster_id
table_or_collection
partition/range
query/filter/sort fingerprint
page size / schema version if required
opaque token bytes or last key
snapshot generation / source log boundary
```

Changing filters, tenants, or shard layouts while reusing an old token can resume the wrong dataset.

### Token Expiry and Topology Changes

Some paging state/cursor tokens become invalid after restarts, resharding, TTL expiration, or source log truncation. Your program must detect this and **halt cleanly or restart the range from a durable point**, rather than silently resetting to page 1 and reporting normal progress.

## 12. Never Use a Single Global Counter as a Checkpoint

Three workers:

```text
Range A: committed through key 120
Range B: committed through key 650
Range C: committed through key 830
```

The checkpoint is not `lastKey=830` for the whole job. If workers A/B die and resume from 830, the remainder of A and B is skipped.

A proper state record:

```json
{
  "jobId": "MIG-007",
  "generation": 4,
  "ranges": [
    {"id": "A", "lastCommittedKey": "120"},
    {"id": "B", "lastCommittedKey": "650"},
    {"id": "C", "lastCommittedKey": "830"}
  ]
}
```

This is illustrative; real keys may be composite objects, opaque paging states, or log positions rather than numeric strings.

## 13. What Should a Reliable Checkpoint Contain?

An example:

```json
{
  "jobId": "MIG-007",
  "runGeneration": 5,
  "source": {
    "clusterId": "source-cluster-A",
    "collection": "orders",
    "snapshotId": "snapshot-2026-11-14",
    "schemaVersion": 2
  },
  "target": {
    "clusterId": "target-cluster-B",
    "collection": "orders_by_customer",
    "mappingVersion": 7
  },
  "rangeId": "tenant-T01-day-2026-11-14",
  "rangeEndExclusive": "2026-11-15T00:00:00Z",
  "lastDurableSourceKey": {
    "createdAt": "2026-11-14T10:00:00Z",
    "orderId": "O12345"
  },
  "lastDurableChunkId": "chunk-000045",
  "lastVerifiedChunkId": "chunk-000042",
  "attemptedRecords": 120000,
  "confirmedRecords": 119997,
  "quarantinedRecords": 3,
  "updatedAt": "2026-11-14T11:00:00Z"
}
```

**Warning:** this record is for design illustration; never copy raw sensitive IDs/tenant IDs into public logs, telemetry, or dashboards. Choose structures suited to your engine and data classification.

### Essential Fields

| Category | Role |
|---|---|
| Source identity | Prevents resuming against a recreated cluster by mistake |
| Query identity | Prevents applying tokens across differing filters/sorts/schemas |
| Range identity | Binds progress strictly to a shard/partition/range |
| Generation/owner epoch | Stops stale workers from overwriting checkpoints after replacement |
| Durable boundary | Source position durably processed by the sink |
| Sink outcome/manifest | Reconciles unknown commits and partial failures |
| Snapshot/CDC boundary | Connects baseline to changes without gaps |
| Counters/timestamps | Observability and debugging, never sole authority |

### Never Store Secrets in Checkpoints

Checkpoints may contain access tokens, resume tokens, or source identifiers; enforce access scoping, encryption at rest, and auditing. **Never place raw DB passwords or KMS keys** inside job metadata.

## 14. A Checkpoint Is a Promise, Not the "Current Reader Cursor"

Distinguish three positions:

```text
Reader position:   record 1200 was fetched
Sink durable:      record 1160 was committed
Checkpoint stored: through record 1100
```

If the process crashes, resume from **record 1101** per cursor/last-key checkpoint contracts, not 1201.

Why not resume from 1161? Because the sink committed up to 1160, yet that checkpoint was not persisted durably. You can:

1. Query/reconcile the sink to confirm 1160 is durable.
2. Or re-read 1101..1160 and apply them **idempotently**.

The second option is usually simpler when the target supports deterministic keys and conditional writes. However, if the write is `INCR` or an un-deduplicated append event, replay can produce duplicate effects.

### Boundaries Must Have Clear Directionality

In Kafka, a committed offset is typically the **next offset to read**. In last-key keyset pagination, the checkpoint is usually the **last completed key**, and the next query excludes it. In DynamoDB `LastEvaluatedKey` or Cassandra paging state, semantics follow the API.

**Never switch between "last completed" and "next to read" without unambiguous field naming.**

## 15. State Machines per Range and for the Whole Job

Job:

```text
CREATED -> VALIDATING -> SNAPSHOTTING -> EXPORTING
                                        |
                                        v
                                   IMPORTING
                                        |
                                        v
                                   CDC_CATCHUP
                                        |
                                        v
                                   VERIFYING
                                        |
                                        v
                                   READY_TO_CUTOVER
                                        |
                                        v
                                   CUTOVER -> COMPLETED
```

Other states:

```text
PAUSING -> PAUSED -> RESUMING
FAILED_RETRYABLE
FAILED_PERMANENT
CANCELED
ROLLING_BACK -> ROLLED_BACK
```

### State per Range

```text
PENDING -> LEASED -> READING -> WRITING -> CHECKPOINTED
                                   |
                                   v
                              RETRY_WAIT
                                   |
                                   v
                                WRITING

CHECKPOINTED -> VERIFYING -> VERIFIED
```

A job transitions to `COMPLETED` **only when every range and all final conditions have passed**, never simply because `records_read` equals an estimate.

### Terminal Outcomes

An unresolvable schema error may leave a range in `FAILED_PERMANENT` or `QUARANTINED`. If policy allows terminal quarantine, track unimported items and ensure cutover **never assumes they were imported**.

## 16. Four Critical Crash Windows

### A. Crash After Read, Before Write

```text
read 100 records -> crash -> none written
```

If the checkpoint did not advance, replaying 100 records is correct.

### B. Crash After Checkpoint, Before Write

```text
read -> checkpoint advanced -> crash -> write never occurs
```

This is a **data-loss anti-pattern**. Checkpoints must never advance before durable effects.

### C. Crash After Sink Commit, Before Checkpoint

```text
read -> sink commit -> crash -> checkpoint unchanged
```

Replay is expected. This is the normal **at-least-once** window; idempotency or conditional state updates are mandatory.

### D. Sink Commits, Yet ACK Is Lost

```text
client sends batch
target commits some/all items
network drops response
client sees timeout/unknown
```

The client cannot conclude "nothing was written"; query/reconcile by keys/event IDs or retry idempotently.

### Summary

| Window | Outcome Known? | Safe Response |
|---|---|---|
| Read before write | Nothing written | Replay from checkpoint |
| Checkpoint before write | Wrong order | Fix protocol; find gaps |
| Commit before checkpoint | Sink may have written | Idempotent replay or reconcile |
| Timeout after dispatch | Unknown/partial | Per-item status, idempotent retry |

## 17. Why Is "Pipeline-Wide Exactly-Once" Hard?

Source, checkpoint store, and target are often **three separate systems**:

```text
Source Cassandra
    |
    v
Java migration worker
    |
    +--> MongoDB target write
    |
    +--> PostgreSQL checkpoint store
```

Without a shared transaction covering **target effect + checkpoint**, crashing between the two commits causes either a replay or a gap. Distributed transactions can be attempted where supported, yet many NoSQL combinations lack practical atomic cross-system commits.

### Operable Design

1. Read in deterministic order/ranges.
2. Write **idempotently** to target.
3. Confirm durable effect per target API.
4. Advance and durably store checkpoint after success.
5. On restart, replay safely from the prior checkpoint as needed.

The desired outcome is **one correct business state**, even if the transport pipeline processes the same record multiple times.

### Exactly-Once Has Boundaries

A database transaction can guarantee exactly-once within its supported transaction/ledger scope. Kafka transactions cover participating Kafka operations, not an external Redis `INCR` or MongoDB write outside them. Always state **system boundaries** when claiming guarantees.

## 18. Designing Target Idempotency

Techniques:

| Technique | Example | Considerations |
|---|---|---|
| Deterministic key | `targetId=sourceOrderId` | Tenant scope, collisions, source recreation |
| Idempotent replacement | `SET state=v7` | Vulnerable to older version overwrites |
| Conditional revision | "Update only if `sourceVersion` is newer" | Source revisions must be monotonic and compared properly |
| Event ledger/inbox | Unique processed `eventId` | Ledger and effect need an atomic boundary |
| Provider idempotency key | External API accepts same key | Provider TTL and semantics |
| Chunk identity | `part-0034` immutable/conditional write | Prevents duplicate parts on retry |

### Why Is `UPSERT` Not Enough?

Suppose CDC already applied order revision 12, then a bulk loader retries revision 10:

```text
target = revision 12
bulk retry: upsert revision 10
target = revision 10  <-- regression
```

Upserting the same key avoids duplicate documents yet **does not prevent stale overwrites**. You need revision conditions or a staging/cutover strategy.

### What If the Source Lacks Revisions?

You may need to:

- Introduce a stable source change position/version before migrating.
- Use a separate snapshot phase followed by strictly ordered change emission.
- Enforce single-writer per entity with deterministic ordering.
- Perform a full replace from a fresh snapshot during cutover if downtime permits.

Never compare timestamps between two servers subject to clock skew to pick a winner when strong consistency is required.

## 19. Per-Item Atomicity vs. Whole-Batch Atomicity

A target may offer atomic single-item conditional writes while bulk batches report outcomes per item:

```text
Batch [A,B,C,D]
  A committed
  B committed
  C throttled
  D committed
```

If the pipeline requires strict A→B→C→D ordering on the same entity, you cannot checkpoint past D while C is not durable. If items are independent, track per-item outcomes, retry C, and advance checkpoints along the **contiguous completed prefix**.

### Computing Contiguous Progress

```text
Offsets delivered:    100,101,102,103,104
Completed offsets:    100,101,103,104
Next safe checkpoint: 102
```

Once 102 succeeds, the next safe checkpoint jumps to 105 if 103 and 104 are already durably persisted.

### Never Assume Bulk Equals Transaction

MongoDB bulk operations, DynamoDB `BatchWriteItem`, Cassandra CQL `BATCH`, Redis pipelines, and the Elasticsearch Bulk API each have distinct limits and semantics. "One network request" does not mean "one atomic commit."

## 20. Output Manifests for Export Files

If exporting to object storage before importing, split into **immutable chunks**:

```text
exports/MIG-007/
   manifest.json
   chunks/
       range-A-000001.enc
       range-A-000002.enc
       range-B-000001.enc
       ...
```

A manifest can record:

```json
{
  "exportId": "MIG-007",
  "sourceClusterId": "source-cluster-A",
  "snapshotBoundary": "source-specific-boundary",
  "schemaVersion": 2,
  "format": "ndjson-v2",
  "compression": "gzip",
  "encryption": "managed-key-reference",
  "chunks": [
    {
      "chunkId": "range-A-000001",
      "rangeId": "range-A",
      "firstKey": "A00001",
      "lastKey": "A10000",
      "records": 10000,
      "sizeBytes": 5120000,
      "sha256": "actual-digest-generated-by-exporter"
    }
  ],
  "state": "SEALED"
}
```

This is an illustrative logical format; the digest shown is not a real hash.

### Writing Manifests Safely

1. Write chunks to temporary keys or immutable destinations.
2. Verify upload completion and bytes/checksum per protocol.
3. Record each chunk in the durable manifest/control store.
4. Once **all snapshot chunks are verified**, seal the manifest.
5. Importers accept only `SEALED` manifests with verified file checksums.

### Crash After Upload, Before Manifest Write

An orphan chunk may exist. On resume, inspect the object by deterministic chunk ID, verify content/generation, and either finalize the manifest entry or clean up per lifecycle policy. Never append the same data under two different chunk IDs without dedup/reconciliation.

### Integrity vs. Authenticity

File SHA-256 detects corruption **if digests are protected reliably**. If an attacker alters both the object and the manifest, a plain hash cannot prove provenance; a signed/authenticated manifest or appropriate trust boundary is required.

## 21. What Is an Import Checkpoint When Reading from a Manifest?

Suppose 500 chunks are sealed:

```text
chunk 001 imported and verified
chunk 002 imported and verified
chunk 003 imported but ACK lost
chunk 004 not yet started
```

On restart, the worker reads the **durable import ledger** keyed by `(jobId, chunkId, targetGeneration)`:

```json
{
  "jobId": "MIG-007",
  "targetGeneration": 4,
  "chunks": {
    "001": "VERIFIED",
    "002": "VERIFIED",
    "003": "UNKNOWN"
  }
}
```

For chunk 003, reconcile target records by IDs/revisions/checksums before deciding to retry. If imports are idempotent, replay 003 and mark verified only after checks pass.

### Never Treat File Existence as Success

`chunk-003.csv` existing in object storage proves only that the export file exists; **it does not prove the importer wrote all records to the target**. Distinguish `EXPORTED`, `IMPORTED`, and `VERIFIED`.

## 22. Checkpoint Stores Need Durability and Concurrency Control

A checkpoint stored in:

```text
worker local file /tmp/checkpoint.json
```

vanishes when a host is replaced or the job moves. If using a shared object store or DB:

- Persist durably with appropriate consistency.
- Use conditional updates/CAS tied to owner generation.
- Prevent stale workers from rolling progress backward.
- Retain audit/version history to recover from operator mistakes.
- Keep job/chunk state synchronized with real outcomes.

### Optimistic Concurrency

```text
READ checkpoint version=9, ownerEpoch=4
WORK ...
UPDATE checkpoint to version=10
IF version=9 AND ownerEpoch=4
```

If a new worker acquired `epoch=5`, updates from `epoch=4` must fail.

### Source Read Access Must Remain Valid on Resume

Even a perfect checkpoint is useless if the snapshot/PITR token expired or the source log truncated. Maintain **retention headroom** and define a restart-from-new-snapshot/rebuild policy if boundaries expire.

## 23. Worker Ownership, Leases, and Fencing Tokens

With multiple workers, the controller assigns Range A to worker W1:

```text
T0 W1 acquires lease epoch=7
T1 W1 reads range A, starts batch 20
T2 W1 pauses due to long GC/network partition
T3 lease expires; W2 acquires epoch=8
T4 W2 processes batch 20 and checkpoint advances
T5 W1 wakes, attempts to update checkpoint
```

If W1 still writes stale checkpoints or data, it can **regress state**.

### Fencing Must Be Enforced

```text
W1 update checkpoint with epoch=7 -> REJECT
W2 update checkpoint with epoch=8 -> ACCEPT
```

More importantly, if W1 can write directly to the target without a revision guard or identity fence, blocking only the checkpoint **does not block stale target writes**. Enforce writer ownership or rely on idempotent/versioned sink semantics.

### Lease TTL Alone Is Insufficient

Lease TTL expiration does not kill the old process. In distributed systems, a paused worker can emit delayed network writes after ownership changed. That is why **generations/epochs and conditional writes** are needed at enforceable boundaries.

### Thought Exercise

Ask: "If two workers process the same range concurrently for 1 second, does the final data remain accurate?" Without proof, your resume plan is not yet sound.

## 24. Batch Size: Optimize by Items, Bytes, and Time

No single batch size fits every NoSQL store. One pattern:

```text
Flush batch when any condition holds:
  itemCount >= maxItems
  estimatedBytes >= maxBytes
  elapsedSinceFirstItem >= maxWait
```

### Why Not Count Documents Alone?

```text
99 documents x 2 KiB   = 198 KiB
1 document x 900 KiB   = 900 KiB
Total                  = 1098 KiB
```

A batch of 100 records can exceed byte budgets despite a small count. Meanwhile, a single record exceeding API limits must follow a **large-item policy**, rather than leaving an empty batch retrying endlessly.

### Independent Parameters

| Parameter | Impact |
|---|---|
| Items/batch | Per-call overhead |
| Serialized bytes/batch | Network/memory/API size limits |
| Max wait time | Latency during low traffic |
| Max in-flight batches | Throughput vs. DB queueing |
| Max queued bytes | Heap/backpressure |
| Retry budget/backoff | Recovery capability vs. overload |
| Transaction size/time | Locks/conflicts/timeouts (if transactional) |

### Do Not Assume Larger Batches Are Always Faster

Large batches cut RTTs yet increase p99, memory, GC, retry cost, and partial-failure blast radius. A batch of 50,000 updates may be split, throttled, or rejected by server limits.

## 25. A Simple RTT Calculation

Suppose 120,000 records, batch size 100, and each sequential request has a 10 ms RTT:

\[
R=\left\lceil\frac{120000}{100}\right\rceil=1200
\]

Estimate **just the RTT wait component**:

\[
T_{\mathrm{RTT}}\approx1200\times10\mathrm{ms}=12\mathrm{s}
\]

Increasing batch size to 1,000:

\[
R=120,\quad T_{\mathrm{RTT}}\approx1.2\mathrm{s}
\]

Yet this is not actual completion time:

- Total payload bytes remain roughly unchanged.
- Transfer time, parse/serialization, disk/CPU, and index updates remain.
- Large batches may exceed memory or response caps.
- Concurrent requests overlap RTTs.
- Retries/partial failures increase total requests.

**Measure actual network calls and bytes**, rather than picking configs from idealized formulas alone.

## 26. Backpressure: Readers Must Not Outrun Writers Indefinitely

A pipeline:

```text
Source reader:     10,000 records/s
Target writer:      2,000 records/s
Queue growth:       8,000 records/s
```

After 60 seconds, the queue grows by:

\[
(10000-2000)\times60=480000\text{ records}
\]

At an average of 4 KiB serialized bytes per record, raw payload alone approaches 1.83 GiB; actual Java heap usage is larger due to objects, buffers, and GC.

### Safeguards

1. Bound queues by both **items and bytes**.
2. Stop fetching new pages when buffers are full.
3. Cap max in-flight writes.
4. Decouple read and write capacities with rate limiters.
5. When the sink throttles, back off and slow the reader.
6. Route unconvertible records to a dead-letter/quarantine workflow.
7. Keep checkpoints at durable boundaries, never pacing ahead with fetch speed.

### Reactive Pipelines Are Not Automatically Safe

Reactive Streams provide demand/backpressure mechanisms, yet if code inside `flatMap` spawns unbounded futures or commits checkpoints upon dispatch, memory and correctness bugs still happen.

## 27. Imports Must Classify Errors, Never Retry Blindly

| Error | Example | Response |
|---|---|---|
| Transient network | Connection reset, timeout | Retry with idempotency and backoff |
| Rate limit/throttle | Capacity exhausted | Reduce concurrency, backoff per policy |
| Invalid schema | Unsupported field type | Quarantine or fix transform |
| Authorization | Permission denied | Stop, inspect roles; do not retry forever |
| Unique conflict | Target ID already exists | Reconcile: true duplicate vs. data conflict |
| Oversized record | Exceeds item/document cap | Split model/alternate storage/quarantine |
| Stale revision | Event older than target | Skip with evidence; do not overwrite |
| Unknown commit | Timeout after target commit | Read/reconcile or idempotent retry |
| Source token expired | Cursor/log position invalid | Stop/resnapshot per runbook |
| Integrity mismatch | Bad file checksum | Quarantine artifact, halt import |

### Never Treat Every Unique Error as Success

If the target already holds key `O1001` belonging to another tenant or an incompatible version, "duplicate key → skip" drops data or hides cross-tenant corruption. Verify **identity scope and business invariants**.

## 28. Partial Batch Failures: Track Per-Item Outcomes

Example:

```text
Input:    E100 E101 E102 E103 E104 E105
Result:    OK   OK   FAIL  OK   OK   WAIT
```

If import order matters, you cannot checkpoint at `E104` merely because it succeeded. Handling steps:

1. Record success/terminal status per source item ID.
2. Retry `E102` idempotently.
3. Wait for `E105` to become durable or quarantine terminally per policy.
4. Advance checkpoints only along the **contiguous completed prefix**.
5. Do not discard `E103/E104` successes; on replay, version/idempotency guards handle them safely.

### DynamoDB

`BatchWriteItem` can return `UnprocessedItems`; HTTP 200 **does not mean every item was written**. Retry unprocessed items with backoff while respecting capacity limits.

### Elasticsearch/OpenSearch

The Bulk API returns a response containing **per-item statuses**. Inspect each action's status/error and checkpoint only once all relevant effects in the contiguous segment are durable per contract, never judging solely by the top-level HTTP status.

### MongoDB

Ordered/unordered bulk writes can produce write errors and write-concern errors; distinguish partial success from unknown outcomes, and never treat a bulk batch as a transaction unless an actual transaction covers that scope.

## 29. Poison Records and Quarantine Do Not Erase Completeness Obligations

A record violating schema:

```json
{
  "orderId": "O123",
  "totalMinor": "not-a-number"
}
```

When unimportable, the workflow can:

- **FAIL_FAST:** halt the job to fix transforms/migrations.
- **QUARANTINE:** write the record to a controlled area and mark a terminal exception per policy.
- **REPAIR_THEN_RETRY:** fix the mapping and re-run.

### When Can a Checkpoint Advance Past a Failed Record?

Only if the business contract allows terminal quarantine with durable evidence, an assigned owner/reconciliation path, and cutover criteria explicitly accounting for **unimported records**. Never silently skip records and report "100% imported."

### Quarantine Security

Quarantines/DLQs often hold sensitive raw payloads longer than normal transit data. Enforce encryption, least privilege, retention, auditing, and never paste full records into alerts/chat.

### Never Let One Record Hang the Pipeline Forever

Retrying a permanent schema error infinitely wastes load and freezes checkpoints. Separate transient from permanent errors by error class; log redacted diagnostics sufficient for synthetic reproduction.

## 30. Quantifying Progress When Total Record Count Is Unknown

Many NoSQL engines lack cheap, snapshot-consistent exact counts:

```text
Estimated records = 100 million
Processed records = 80 million
```

You cannot claim an exact **80% complete** if the source gained 20 million records or the estimate came from stale statistics.

### Three Confidence Levels

1. **Exact total**: manifest has fixed chunk/record counts in a sealed snapshot, or total was counted at the exact same consistency boundary.
2. **Estimated total**: statistics/scan estimates; display `~80% estimated`.
3. **Unknown total**: show only records/bytes, completed ranges, and throughput—do not invent an exact percentage.

### Distinguish Imported from Verified

```text
Exported:      100.0% of sealed chunks
Imported:       97.8% of chunks
Verified:       95.1% of chunks
CDC catch-up:   14 seconds behind source
Cutover-ready:  NO
```

A single progress bar easily hides unfinished verification or CDC catch-up.

## 31. ETA Formula and Its Limits

Given exact remaining bytes $D_{\mathrm{left}}$ and sustained average throughput $v$ bytes/s:

\[
\mathrm{ETA}\approx \frac{D_{\mathrm{left}}}{v}
\]

Suppose 120 GiB remain at a sustained 40 MiB/s:

\[
\mathrm{ETA}\approx\frac{120\times1024}{40}\text{ s}
=3072\text{ s}\approx51.2\text{ minutes}
\]

Yet ETAs fail when:

- Trailing records are larger than leading ones.
- A hot shard slows the tail stage.
- Target throttling or compaction rises.
- Live CDC continuously adds work.
- Workers rebalance/retry and reprocess.
- Verification/index builds are omitted from the estimate.

### Better Display

```text
Estimated import ETA: 45–70 minutes (based on last 15m)
Snapshot export stage: completed
Verified chunks: 810/1000
Source CDC oldest unprocessed age: 2m 15s
Readiness to cutover: blocked by sink validation
```

Include **measurement window, uncertainty range, and phase** so operators do not treat a rough figure as an SLA commitment.

## 32. Sustained Write Rate Differs from Read Rate

A job exports 20,000 docs/s yet imports only 5,000 docs/s. If a dashboard reports 20,000 docs/s as "migration throughput," stakeholders may assume completion is four times closer than reality.

Track:

- `read_records_per_second`.
- `transformed_records_per_second`.
- `durably_written_records_per_second`.
- `verified_records_per_second`.
- `source_bytes_per_second` and `sink_bytes_per_second`.
- `retry_records_per_second`.
- `quarantined_records_total`.
- `oldest_unapplied_change_age_seconds`.

### Distinguish Units

Records/s is misleading when document sizes vary widely. MiB/s reflects byte volume yet cannot substitute for correctness: a job copying lots of bytes into the wrong target still reports "high throughput."

## 33. Progress by Chunks and Ranges

A job:

```text
Range A: 100/100 chunks verified
Range B:  60/100 chunks verified
Range C:  99/100 chunks verified
Range D:   5/100 chunks verified
```

If chunks hold equal records/bytes, roughly 66% of chunks are done. When chunk sizes vary, weight by bytes/records or use an exact manifest.

### Why Does Progress Stall at 99%?

- The trailing range hits a hot partition.
- A chunk contains an oversized record.
- Target index building or compaction is running.
- Quarantined items await human decisions.
- CDC has not caught up to the source.
- Verification/reconciliation still reports mismatches.

**Never manually "force 100%" while data remains unverified.** Dashboards must surface phases and blockers.

## 34. Progress API for Operators

A sample response:

```json
{
  "jobId": "MIG-007",
  "state": "IMPORTING",
  "sourceSnapshot": "snap-2026-11-14",
  "progress": {
    "rangesCompleted": 18,
    "rangesTotal": 24,
    "chunksImported": 870,
    "chunksVerified": 851,
    "chunksTotal": 1000,
    "recordsApplied": 8800000,
    "recordsQuarantined": 2,
    "bytesWritten": 8500000000
  },
  "rate": {
    "durableRecordsPerSecond": 12000,
    "windowSeconds": 300
  },
  "estimatedCompletion": {
    "secondsRange": [600, 1200],
    "confidence": "low"
  },
  "cutoverEligible": false
}
```

Numbers are **illustrative**, not empirical. A real API requires authentication/authorization, redaction of source IDs/tokens, and protection against exposing sensitive checkpoint contents.

### Atomic Snapshots of Progress?

Counters updated by multiple workers may not align instantaneously. For audit reports, read a consistent snapshot/generation from the control store or annotate metrics as **eventually consistent**. **Never use a progress dashboard as the sole authority for cutover decisions.**

## 35. MongoDB: Exporting via Cursors and `batchSize`

The MongoDB Java Sync Driver supports streaming via `MongoCursor`:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Sorts.*;
import static com.mongodb.client.model.Projections.*;
import org.bson.Document;

public final class MongoExportReader {
    public void exportTenant(
        MongoCollection<Document> collection,
        String verifiedTenantId,
        java.util.function.Consumer<Document> sink) {

        try (MongoCursor<Document> cursor = collection.find(
                eq("tenantId", verifiedTenantId))
                .sort(ascending("_id"))
                .projection(include("_id", "tenantId",
                    "status", "createdAt", "sourceRevision"))
                .batchSize(500)
                .iterator()) {

            while (cursor.hasNext()) {
                sink.accept(cursor.next());
            }
        }
    }
}
```

### Limitations

- `batchSize(500)` is a **cursor batch size hint**, not a guarantee of 500 docs per network fetch; the server enforces byte limits.
- An open cursor is not a durable checkpoint; a process crash invalidates the cursor.
- The `Consumer` in this example must feed a bounded, durable sink; collecting into an unbounded `ArrayList` risks OOM.
- `_id` serves as a stable resume key only if ordering/type/collation and scope match.
- Projections do not provide snapshot read consistency on their own.

### Use Keyset Pagination for Long-Running Resume

Next page by ascending `_id`:

```java
var query = and(
    eq("tenantId", verifiedTenantId),
    gt("_id", lastCommittedId)
);
var page = collection.find(query)
    .sort(ascending("_id"))
    .limit(501)
    .batchSize(500);
```

The first page with no prior key omits the `gt` predicate. Fetch 500 records and inspect the 501st (if present) to detect more pages, yet **bind the checkpoint to the last durably written record**, never the unprocessed look-ahead item.

### MongoDB Sharded Sources

If the shard key is not `_id`, cluster-wide queries sorted by `_id` may scatter-gather. For large datasets, inspect shard-aware ranges/query plans and the exact sharding version, and preserve mappings during resharding.

## 36. MongoDB: `mongodump`/`mongorestore` vs. Custom JSON Migration

Some workloads call for logical backups rather than Java document transformations.

| Tool/Flow | Best Fit | Notes |
|---|---|---|
| `mongodump` | Exporting BSON/metadata via native tool | Consistency, version compatibility, access controls |
| `mongorestore` | Importing MongoDB archives/dumps | Namespace mapping, indexes, write concerns, conflicts |
| Custom cursor exporter | Schema changes/tenant subsets/projections | Self-managed checkpoints/transforms |
| Managed snapshot/restore | Provider-level cluster recovery/migration | RPO/RTO, account/region/KMS/retention |
| Change Streams/CDC | Capturing updates in online migrations | Resume tokens and oplog history |

### Do Not Assume `mongodump` Supports Record-by-Record Resume

Logical dump tools have version-specific options and restart behaviors. An interrupted archive cannot automatically be byte-appended or seeked to record N like a custom manifest-backed exporter. Follow official version-specific docs, verify outputs, and plan restarts.

### Indexes and Write Performance

When importing millions of records, indexes/unique constraints protect integrity yet increase write amplification. Building indexes after bulk loading on an **offline/staging target** can be considered if the plan allows, but:

- Duplicates can cause index builds to fail.
- Live queries may require indexes during import.
- TTLs/index options/collations must remain compatible.
- Index build memory, disk, and duration count toward cutover readiness.

Never drop active production indexes just to speed up an import.

## 37. MongoDB: Conditional Updates by Source Revision

When reading snapshot v8 and CDC v10 for the same order, "apply only newer versions" is required.

Model example:

```text
Target contains:
  _id=O1, sourceRevision=10, status=PAID

Incoming snapshot:
  _id=O1, sourceRevision=8, status=PENDING

Expected:
  ignore stale revision 8
```

Condition:

```javascript
db.target.updateOne(
  {
    _id: "O1",
    sourceRevision: { $lt: 8 }
  },
  {
    $set: {
      status: "PENDING",
      sourceRevision: 8
    }
  }
);
```

**This example illustrates updating an existing document with a lower `sourceRevision`.** If the document does not yet exist, putting `sourceRevision` in the filter complicates upsert: you must design a uniqueness/conditional-insert/CAS protocol that handles races without creating duplicates or unhandled unique-key errors. Never blindly combine `upsert=true` with a revision filter and treat duplicate errors as "success."

### Scoped Revisions

Timestamps or integer revisions are only comparable safely when issued by the **same authority for the same entity** under clear ordering rules. If source revisions reset upon re-creation, include a source incarnation/epoch in the identity.

### Delete Tombstones

A delete event at revision 11 must stop a revision-8 snapshot write from resurrecting the document. Retain tombstone/version metadata until all stale replay sources are guaranteed finished. Purging tombstones too early lets a retried old snapshot reinsert the record.

## 38. DynamoDB: `Scan`, `Query`, and `LastEvaluatedKey`

DynamoDB `Scan`/`Query` returns continuation state via `LastEvaluatedKey`. A page is capped at **roughly 1 MB of data read** by the API before filtering/projection, so `Limit` does not guarantee the exact number of items returned.

### Java AWS SDK v2: Reading One Query Page

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;

public final class DynamoPageReader {
    private final DynamoDbClient client;

    public DynamoPageReader(DynamoDbClient client) {
        this.client = client;
    }

    public QueryResponse onePage(
        String verifiedTenantId,
        Map<String, AttributeValue> exclusiveStartKey
    ) {
        var builder = QueryRequest.builder()
            .tableName("Orders")
            .keyConditionExpression("tenantId = :tenant")
            .expressionAttributeValues(Map.of(
                ":tenant",
                AttributeValue.builder()
                    .s(verifiedTenantId).build()
            ))
            .limit(100);

        if (exclusiveStartKey != null
                && !exclusiveStartKey.isEmpty()) {
            builder.exclusiveStartKey(exclusiveStartKey);
        }

        return client.query(builder.build());
    }
}
```

**Condition:** the table/index must have a key schema supporting `Query` by tenant as shown. If the table cannot query by tenant, use a GSI or redesign the data model; never simulate `Query` with a full-table `Scan` plus a filter.

### Key Points for Checkpointing

- Pass the exact `LastEvaluatedKey` from the response to the next page, bound to the same table/index/query/filter/operation.
- A page that is **empty after `FilterExpression`** can still return a non-null `LastEvaluatedKey`; never stop just because `Items.isEmpty()`.
- A non-null token does not guarantee more matching items exist.
- Multi-page iteration does not provide a point-in-time snapshot by default.
- For Parallel Scan, each segment needs its own checkpoint, and `totalSegments`/segment identity must stay consistent for the run.

### Never Checkpoint the Token Before Target Durability

After receiving page P and token T, process items and confirm sink durability before saving T as the next-page boundary. If items in P fail and T advances past them, data is lost.

## 39. DynamoDB: `BatchWriteItem` and Per-Item Retries

Typical `BatchWriteItem` limits:

- Up to 25 put/delete requests per call.
- Up to 16 MB total request payload per API limits.
- Up to 400 KB per item.
- No support for condition expressions or `UpdateItem` inside this batch API.
- **Not atomic across the batch**; may return `UnprocessedItems`.

### Pseudocode

```text
for each bounded chunk:
    pending = chunk
    while pending not empty and retry budget remains:
        result = BatchWriteItem(pending)
        pending = result.UnprocessedItems
        if pending not empty:
            exponentialBackoffWithJitter()

    if pending not empty:
        mark range/chunk retryable, do not checkpoint past it
    else:
        durable checkpoint / verify according to contract
```

### Blind Put Risks

`PutRequest` can overwrite newer items; if conditional source revisions are required, use conditional `PutItem`/`UpdateItem` or `TransactWriteItems` within API limits, even though it takes more requests. Never sacrifice correctness just to use `BatchWriteItem`.

### BatchGetItem

When reading multiple keys, `BatchGetItem` has key/byte limits and can return `UnprocessedKeys`; response items are not guaranteed to preserve request order. Match by key and retry unprocessed items rather than relying on array index.

## 40. Cassandra: Partition-Aware Scans and Paging State

Cassandra performs best when queries align with partition keys and clustering columns. Example table:

```sql
CREATE TABLE orders_by_tenant_day (
    tenant_id text,
    bucket_day date,
    created_at timestamp,
    order_id text,
    status text,
    PRIMARY KEY (
        (tenant_id, bucket_day),
        created_at, order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC, order_id DESC
);
```

A migration job can split work into **tenant×day buckets** and checkpoint each bucket independently—far more controllable than scanning the whole cluster with `ALLOW FILTERING`.

### Java Driver Paging

```java
var prepared = session.prepare(
    "SELECT order_id, created_at, status " +
    "FROM orders_by_tenant_day " +
    "WHERE tenant_id=? AND bucket_day=?"
);

var statement = prepared.bind(tenantId, bucketDay)
    .setPageSize(200);

var rs = session.execute(statement);
for (var row : rs) {
    processRow(row);
}
```

This assumes `session` is a `CqlSession` and bound values have matching types. The synchronous iterator transparently fetches subsequent pages; **one `execute` call does not imply a single network round trip**.

### Paging State and Resume

Driver-returned paging state must remain bound to the **exact query, bound values, and driver semantics**. It is not a generic offset number. If a token expires or becomes invalid, workers need a plan to restart the bucket/range idempotently or build a fresh snapshot.

### RF / Consistency / Large Partitions

- Read consistency level affects availability and visible data.
- Tombstones can make pages return few rows despite heavy server-side scanning.
- Large partitions slow down both scans and compaction.
- Token-range scans require understanding token ownership, replicas, and topology.
- Avoid excessive concurrent scans against the same hot partition.

### CQL `BATCH` Is Not a Bulk-Loader Accelerator

Grouping thousands of writes across many partitions inside `BEGIN BATCH` increases coordinator/batchlog overhead and causes timeouts. For independent partitions, prefer **bounded asynchronous prepared statements** rather than using logged multi-partition batches as a network optimization.

## 41. Redis: `SCAN` Is an Unstable Iterator Over a Mutating Keyspace

`SCAN`:

```redis
SCAN 0 MATCH app:orders:* COUNT 100
```

returns the next cursor and a list of keys. **`COUNT` is a hint**, not a guarantee of 100 keys. It can return 0 keys with a non-zero cursor; stop only when the cursor returns `0` per protocol.

### Redis Data Export

Different approaches:

- RDB/AOF and managed snapshots: suited for backup/restore; understand persistence/durability tradeoffs.
- `SCAN` + reading values: logical export for subsets/migrations, **not a consistent snapshot**.
- Application-managed key lists/indexes: enable deterministic traversal if pre-designed.
- Redis Streams: checkpoint via stream IDs/consumer group semantics, not `SCAN` cursors.

### Duplicates/Missing Keys

On a mutating keyspace, `SCAN` can return duplicate keys and does not capture a single point-in-time snapshot. A resume protocol storing only a `SCAN` cursor **cannot guarantee complete coverage**.

### Redis Cluster

Each node/shard maintains its own cursor depending on client topology; do not assume a single cursor traverses the entire cluster. Resharding requires mapping/repair protocols. Prefer **freezing a source/backup snapshot** or maintaining an authoritative key index for migrations.

### TTL

If a source key has 30 seconds of TTL left and is imported 10 minutes later with a fresh 30-second TTL, its lifetime is illegally extended. Persist an **absolute expiry timestamp** and compute remaining TTL at import time; for already-expired keys, do not resurrect them unless policy explicitly dictates otherwise.

## 42. Elasticsearch/OpenSearch: Bulk Import and `search_after`

For search indexes:

- Deep `from + size` pagination is costly and hits result window limits.
- `search_after` with a stable sort key traverses deeply more efficiently.
- PIT (*point in time*) keeps a search view stable for a bounded duration.
- The Bulk API ingests faster than single requests, yet **every item has its own status**.

### Illustrative Bulk Request

```text
{ "index": { "_index": "orders-v2", "_id": "O1" } }
{ "tenantId": "T01", "status": "PAID", "sourceRevision": 12 }
{ "index": { "_index": "orders-v2", "_id": "O2" } }
{ "tenantId": "T01", "status": "NEW", "sourceRevision": 3 }
```

This illustrates an NDJSON-style bulk payload; real execution must obey API byte framing, endpoints, and authentication. Check per-item statuses, not just HTTP 200.

### Stale Overwrites

Use deterministic document IDs and a source revision/versioning strategy. Replaying v8 after v12 overwrites the projection if indexed unconditionally. External versioning/optimistic concurrency (where supported) or subscriber-side revision guards must match the API.

### "Imported" Differs from "Search-Visible"

An index API ACK does not mean queries immediately see the data due to refresh intervals. Verification must measure **source-to-search-visible lag** and query correctness, never treating bulk ACKs as the sole cutover criterion.

### Mappings and Alias Cutover

One strategy:

```text
Existing alias "orders-search" -> index-v1
Import into index-v2
Verify index-v2
Replay remaining changes
Switch alias atomically if supported
```

An alias switch can atomically update routing metadata within API scope, yet must stay synchronized with source writes/CDC/versioning so the target does not immediately fall behind; never assume alias switching handles all in-flight clients and write routing by itself.

## 43. Graph and Vector Stores: More Than Record Counts

For graphs:

- Nodes often must be imported before edges.
- New node IDs must map consistently across all relationships.
- Edge uniqueness/direction, properties, and tenancy must hold.
- Concurrent imports can create dangling edges unless node/edge checkpoints coordinate.
- Post-import traversal correctness matters more than edges sent.

For vector stores:

- Embedding dimensions/model versions must match.
- Vector quantization/index building may occur after raw ingestion.
- Search quality (`recall@k`, filters, metadata consistency) is a verification gate.
- Bulk vector ingestion incurs distinct memory and index-compaction costs.

### Separate Progress Milestones

```text
Nodes imported      100%
Edges imported       98%
Edge integrity       96%
Index built          70%
Query-ready           NO
```

A graph/vector import job is complete only when **target queries operate per contract**, not when written bytes match an estimate.

## 44. Schema Migration During Export/Import

Source has:

```json
{
  "orderId": "O1",
  "total": "123.45",
  "createdAt": "2026-11-14T09:00:00Z"
}
```

Target needs:

```json
{
  "_id": "O1",
  "totalMinorUnits": 12345,
  "currency": "VND",
  "createdAtEpochMillis": 1794646800000,
  "schemaVersion": 2
}
```

**This example only illustrates field mapping; actual timestamps and money require real conversions based on currency/timezone/business rules.** VND typically lacks fractional decimal subunits like USD; never blindly multiply all prices by 100 without a currency exponent policy.

### Easy-to-Miss Issues

- Missing fields differ from `null` and empty strings.
- Decimal precision/overflow, binary/UUID/ObjectId handling.
- Unicode normalization and collation.
- Timestamp timezones and precision.
- How TTL/expiry is anchored in time.
- Nested arrays, free text, and mixed schema versions.
- New partition/shard keys and hot partitions.
- Historical event decoders vs. new writer schemas.
- Legacy data failing new validation rules.

### Transforms Must Be Versioned

If mapping code deploys from v7 to v8 mid-job, an earlier checkpoint may have imported half the data under v7. Options:

1. Pin the mapping version for the entire run.
2. Or store transform versions per chunk with explicit reconciliation/upgraders.
3. Or restart/rebuild a fresh target staging generation.

Never silently change mapping rules while keeping an 80% progress bar as if every record shared the same contract.

## 45. Deleted Data and Tombstones: Do Not Resurrect Records

An online migration:

```text
T0 snapshot O1 revision=5 ACTIVE
T1 source DELETE O1 revision=6
T2 CDC applies DELETE O1 revision=6 to target
T3 slow snapshot worker retries UPSERT O1 revision=5
```

If the target deleted the record without retaining a **version/tombstone**, the retried v5 upsert resurrects O1.

### Rules

Retain metadata for the highest applied source revision:

```json
{
  "recordId": "O1",
  "sourceRevision": 6,
  "deleted": true
}
```

An incoming revision 5 must be ignored. Purge tombstones only once no snapshot/CDC/retry can possibly replay older revisions per **replay retention and migration lifecycle**.

### Tombstones Are Not Free

Tombstone storage holds extra state, requires TTL/compaction/retention, and can cause write/read amplification. Size retention based on the **max replay window**; never purge immediately just because the UI hides the item.

### Privacy Deletions

If a record containing PII is deleted under policy, export files, DLQs, snapshots, and staging targets may still hold historical copies. Migration must coordinate **deletion reconciliation and data disposition**, not just apply deletes to the live table.

## 46. TTL/Expiry and Absolute Time

Source:

```text
Source record created 12:00, expires 13:00.
Export at 12:50, import at 13:10.
```

Re-importing with `TTL=60 minutes` keeps the record alive until 14:10, **illegally extending data lifetime**.

### Design

- Export an absolute `expiresAt` timestamp where the data model permits.
- On import: `remainingTTL = expiresAt - now`.
- If `remainingTTL <= 0`, skip or tombstone per policy.
- Account for clock skew and precision.
- For engine-specific TTLs that cannot be extracted cleanly, define approximate behavior and verify.

### TTL vs. Physical Deletion

A logically expired record may not be physically reclaimed immediately; snapshots/CDC logs have their own retention. Never use TTL alone to prove data was erased from all copies.

### TTL and CDC

Some TTL expirations do not emit the same CDC events as explicit deletes depending on engine/configuration. If online migration relies on CDC, design a strategy to sync expiry/`expireAt` on the target.

## 47. Event Ordering and Causal Dependencies During Import

Independent records can be imported in parallel:

```text
Order O1, Order O2, Order O3
```

Yet events for the same entity require ordering or revisions:

```text
O1 revision 1: NEW
O1 revision 2: PAID
O1 revision 3: CANCELED
```

If async workers apply revision 3 before 2 and then 2 overwrites 3, the target is wrong.

### Solutions

1. Serialize per entity key if throughput permits.
2. Use conditional max `sourceRevision` checks.
3. Use full-state snapshots instead of delta-only events when replaying out of order.
4. Track sequence gaps if updates must apply in exact order.

### Delta-Only Is Harder Than Full-State

```text
Inventory quantity +2
Inventory quantity -1
```

You cannot just keep the highest revision and skip smaller events if missing a delta alters the final balance. Delta-only streams require ordered application or a complete event history/ledger, plus reconciliation against the source.

### Cross-Entity Invariants

Order/Payment/Inventory may live across multiple partitions. Final data must preserve business relationships, not just individual document correctness. Staging + transactionally coordinated cutover, foreign-key-style validation, or workflow compensation may be needed depending on the model.

## 48. Referential Integrity for Denormalized Read Models

A source:

```text
orders:          O1(customer=C1)
customers:       C1(name=N)
ordersByCustomer:C1 -> [O1]
searchIndex:     O1 + C1 summary
```

During import:

- Order O1 may arrive before customer C1.
- Customer ID mappings may change.
- Read models/indexes may be built afterward.
- Customer update events may arrive mid-bulk import.

### Two Approaches

**Approach A:** Import authoritative entities first, then rebuild derived models from the target.

**Approach B:** Import concurrently using consistent source revisions/CDC and check cross-reference invariants.

Approach A is often easier to verify when the end goal is a rebuildable read model, though you must budget rebuild/indexing time and cutover readiness.

### Separate Checkpoints

```text
customersImported = 100%
ordersImported = 100%
ordersByCustomerRebuilt = 92%
searchVisible = 75%
cutoverReady = false
```

Never lump everything into "target data migration 100%."

## 49. Reconciliation: Matching Counts Is Not Enough

Two datasets both have 1 million records yet differ:

```text
Source: O1, O2, O3, O4
Target: O1, O2, O3, O5
Count: 4 == 4
```

### Layered Verification

| Layer | Check | Limitation |
|---|---|---|
| Counts | Records per tenant/range/chunk | Misses record substitutions |
| IDs/keys | Set of keys or hashed key sets | Does not verify payloads |
| Hash/checksum | Canonical normalized payload digest | Requires identical canonicalization and snapshot |
| Field-level diff | Critical fields/schema mapping | Expensive; often sampled |
| Revisions | Highest applied source revision, deletes | Requires clear revision semantics |
| Business invariants | Uniqueness, sums, references, authorization | Requires domain-specific logic |
| Query parity | Compare source vs. target query results | Must account for consistency windows |

### Do Not Hash Raw Bytes Across Schema Changes

If JSON field order differs, `1.0` vs. `1.00`, or timestamp precision shifts, raw byte hashes differ despite identical business facts. Build a **canonical representation** before hashing, governed by mapping version and normalization rules.

### Avoid an Undebuggable Global Digest

If a global checksum differs without identifying which range failed, you must rescan everything. Store **per-range/per-chunk digests**, counts, and versions so isolating, rescanning, or repairing is fast.

## 50. Sampling and Full Verification: Choosing the Right Confidence Level

Comparing every record in full is expensive, yet 0.01% sampling cannot guarantee **zero missing records**.

### Risk-Based Policy

- Financial ledgers/critical invariants: full reconciliation or strong protocol checks.
- Search read models: combine counts/hashes with query-parity sampling and repair modes.
- Analytics: verify aggregates/boundaries and sample per acceptance criteria.
- Migration cutover: fields/IDs governing business correctness require commensurate verification.

### Sampling Can Be Biased

Checking the first 1,000 records tests only one key range and misses errors at the tail or in small tenants. Use stratified/range-aware sampling plus edge cohorts like null/missing, TTL, large docs, and Unicode.

### Snapshot Boundaries

Comparing live source at T2 against target snapshot T1 triggers expected "mismatches" from ongoing writes. Verification must align on a **comparable data boundary** or replay CDC to the same source revision before comparing.

## 51. Cutover: Switching Read/Write Authority With Sufficient Evidence

An online migration flow can use:

```text
1. Build target staging from snapshot.
2. Continuously capture/replay CDC.
3. Validate target indexes and business invariants.
4. Observe CDC lag until within threshold.
5. Quiesce writes or perform agreed fencing/epoch barrier.
6. Establish final source position C.
7. Replay target through C and validate.
8. Switch routing/alias/authority under controlled protocol.
9. Monitor writes/reads, latency, integrity.
10. Retain rollback capability according to policy.
```

### Who Is the Source of Truth?

Before cutover, the source is typically authoritative. After cutover, the target may become authoritative. Never let both **accept authoritative writes simultaneously** without conflict resolution, fencing, and bidirectional sync.

### CDC Lag = 0 Is Not Enough

A broker consumer can show zero offset lag while:

- The source connector stopped publishing.
- The sink has pending index refreshes.
- A DLQ holds a failed event.
- The projection is missing records.

Cutover must rely on a **source-to-target verified boundary** and application query parity, never a single metric.

### Cutover Is a Protocol

A DNS or feature-flag flip may not immediately affect every JVM client, connection pool, or cached endpoint. Monitor clients on both old and new paths and enforce ways to block writes to the old authority.

## 52. Dual-Write and Why Caution Is Needed

An application:

```text
Business write
    +-- write source
    +-- write target
```

If source succeeds and target fails, the two systems diverge. Retrying the target with a non-idempotent operation can duplicate effects.

### Options

- **Source-of-truth + CDC/outbox:** one authoritative write; downstream consumes changes/replays.
- **Dual-write with idempotency and reconciliation:** accepts operational complexity with queues to heal drift.
- **Shared transactional boundary:** only when the engine/architecture genuinely supports it.

Never call two consecutive write calls in Java an "atomic dual-write."

### Rollback After Target-Only Writes Exist

After cutover, the target accepts new writes. Routing all reads/writes back to the old source without reverse replay **loses those writes from the source**. Rollback must:

1. Block/fence writers appropriately.
2. Identify target-only changes.
3. Reconcile/replay in business order.
4. Verify source authority before routing traffic back.

Or choose a **forward fix** instead of rolling back if reverse migration is unsafe.

## 53. Shadow Reads and Query Parity

Before cutover, you can run:

```text
Client request
  |
  +-- primary read source -> response to user
  |
  +-- shadow read target -> compare asynchronously
```

### Benefits

- Exercises target access patterns/indexes under near-real traffic.
- Catches missing IDs, pagination differences, and sort/collation mismatches.
- Measures target p95/p99 and read capacity.
- Avoids exposing target results to users prematurely.

### Conditions

- Shadow reads must cause zero side effects.
- Enforce traffic sampling/rate limits to avoid overloading the target.
- Compare against aligned source revisions/snapshots or allow bounded eventual lag.
- Redact PII and enforce access controls.
- Never fall back to serving target responses if the comparator fails during shadow testing.

### Avoid Average Latency

A target with faster averages yet 10× slower p99 on large tenants still fails SLOs. Run query parity by tenant tier, hot partitions, and endpoint classes—not only global aggregates.

## 54. Write the Rollback Plan Before Cutover

A runbook should define:

```text
Before cutover:
  source authoritative and read/write
  target staging, CDC catch-up
  rollback = stop import and discard/rebuild target

During cutover:
  fence old writers, final boundary verification
  routing change guarded by generation
  rollback = controlled route reversal if safe

After target-only writes:
  rollback may require reverse sync/reconciliation
  or prefer forward fix
```

### Do Not Keep the Old Source Forever Without a Policy

Post-migration, the old source costs money, retains PII, and risks becoming an unpatched, unmonitored backdoor. Decommission only after:

- Cutover remains stable through the observation window.
- Backups/restore and key retention meet policy.
- The approved rollback window expires.
- All downstream consumers have migrated.
- Audit and data deletion obligations are complete.

### Never Delete the Source Before Target Verification

Metrics like `records_imported=100%` do not substitute for verified business state. Deleting the source prematurely removes the authority needed to repair data inconsistencies.

## 55. Java 17: Modeling Resumable Range Checkpoints

First model source items and state cleanly:

```java
import java.time.Instant;
import java.util.List;

record SourceRecord(
    String tenantId,
    String sourceId,
    long sourceRevision,
    boolean deleted,
    String payload
) {}

record SourcePage(
    List<SourceRecord> records,
    String nextToken
) {}

record RangeCheckpoint(
    String jobId,
    String rangeId,
    long ownerEpoch,
    long checkpointVersion,
    String nextPageToken,
    long confirmedRecords,
    Instant updatedAt
) {}
```

### What Do These Fields Mean?

- `jobId`: distinguishes migration runs; never share checkpoints across differing source/target generations.
- `rangeId`: partitions work by partition/range; boundary metadata lives in the job spec.
- `ownerEpoch`: guards against stale workers after lease expiry.
- `checkpointVersion`: conditional update/CAS when multiple writers touch state.
- `nextPageToken`: the position the source SDK understands **to read next**.
- `confirmedRecords`: confirmed durable outcomes per contract, not read counts.

### Never Store Payload Fields Inside Checkpoints

Payloads can be huge and sensitive. Store only positions, minimal IDs/provenance, and counters, encrypted and protected per data classification.

### An Explicit Assumption

The Java example below assumes source paging tokens remain valid across process restarts and source read results remain stable within the job's snapshot. **If the engine does not guarantee this, replace the token with an appropriate stable keyset/snapshot protocol.**

## 56. Java: Source, Target, and Checkpoint Interfaces

```java
import java.util.List;

interface PageSource {
    SourcePage readPage(
        String rangeId,
        String nextPageToken,
        int maxRecords
    ) throws Exception;
}

record WriteOutcome(
    String sourceId,
    boolean durable,
    boolean retryable,
    String reason
) {}

interface IdempotentTarget {
    // Implementation must enforce source ID + tenant scope
    // and reject obsolete revisions/deletes.
    List<WriteOutcome> applyBatch(
        List<SourceRecord> records
    ) throws Exception;
}

interface DurableCheckpointStore {
    RangeCheckpoint load(
        String jobId,
        String rangeId
    ) throws Exception;

    // Atomic compare-and-set; false means version/owner changed.
    boolean saveIfVersionMatches(
        RangeCheckpoint expected,
        RangeCheckpoint updated
    ) throws Exception;
}
```

### Critical Contract

`IdempotentTarget.applyBatch` **does not merely fire requests**. Returning `durable=true` for an item means the adapter verified a durable outcome per the target API and configured write concern.

`DurableCheckpointStore.saveIfVersionMatches` must perform an **atomic conditional update**, never:

```text
read checkpoint version
if version looks equal:
    blind write
```

because two workers can read the same old version and overwrite each other.

### What Storage Backends Work?

MongoDB conditional updates, DynamoDB conditional updates, SQL transactions, a consistent metadata service, or object-store conditional ETag/generation checks **when the API and ownership provide real CAS**. Never ascribe atomicity to a JSON file on a shared volume if the filesystem/protocol lacks it.

## 57. Java 17: Simple Page Loop Checkpointing After Write

This is an **educational skeleton**, intentionally running one page sequentially to highlight boundaries; production requires cancellation, retry policies, byte limits, and observability.

```java
import java.time.Instant;
import java.util.List;

public final class ResumablePageWorker {
    private final PageSource source;
    private final IdempotentTarget target;
    private final DurableCheckpointStore checkpoints;

    public ResumablePageWorker(
        PageSource source,
        IdempotentTarget target,
        DurableCheckpointStore checkpoints
    ) {
        this.source = source;
        this.target = target;
        this.checkpoints = checkpoints;
    }

    public void runOnePage(
        String jobId,
        String rangeId,
        int pageSize
    ) throws Exception {
        RangeCheckpoint current =
            checkpoints.load(jobId, rangeId);

        SourcePage page = source.readPage(
            rangeId, current.nextPageToken(), pageSize
        );

        List<SourceRecord> records = page.records();
        List<WriteOutcome> outcomes =
            target.applyBatch(records);

        if (outcomes.size() != records.size()) {
            throw new IllegalStateException(
                "Target must report one outcome per input record"
            );
        }

        for (int i = 0; i < records.size(); i++) {
            if (!records.get(i).sourceId().equals(
                    outcomes.get(i).sourceId())
                || !outcomes.get(i).durable()) {
                throw new IllegalStateException(
                    "Page not fully durable; checkpoint unchanged"
                );
            }
        }

        // Only after ALL page items have durable outcomes.
        RangeCheckpoint next = new RangeCheckpoint(
            current.jobId(),
            current.rangeId(),
            current.ownerEpoch(),
            current.checkpointVersion() + 1,
            page.nextToken(),
            current.confirmedRecords() + records.size(),
            Instant.now()
        );

        boolean stored = checkpoints.saveIfVersionMatches(
            current, next
        );
        if (!stored) {
            throw new IllegalStateException(
                "Checkpoint owner/version changed"
            );
        }
    }
}
```

### Why Checkpoint After Target Write?

If a crash hits before `applyBatch`, the checkpoint does not move. If a crash hits after sink commit and before `saveIfVersionMatches`, the page replays and `IdempotentTarget` prevents duplicate side effects.

### Production Adjustments Needed

1. `WriteOutcome` is assumed to match **input order**; some bulk APIs do not preserve order, so adapters must map by deterministic item key/index.
2. Source tokens may be null at EOF; maintain an explicit `hasMore`/EOF state so restarts do not re-read page 1.
3. Item-level partial failures need budgeted retry/quarantine loops or prefix checkpointing; this sample **halts the whole page** on any failure.
4. If records share `sourceId` across tenants, map using composite identities to avoid collisions.
5. `ownerEpoch` must be checked in checkpoint CAS, and the target must guard against stale worker writes where required.
6. Validate `pageSize > 0`, memory/byte budgets, and timeouts.
7. If source pages mutate between retries, the same token may yield different contents; snapshot consistency is required for this reasoning.
8. `confirmedRecords` increments per successful page; if the metadata update returns unknown, reload the checkpoint before retrying.

## 58. Java: Cursor EOF and Explicit Terminal Status

A common bug:

```text
nextToken = null
persist checkpoint
restart job
readPage(null) => first page again
```

If the source API treats `null` as **start from the beginning**, `null` cannot simultaneously represent "end of data" and "first page."

### Design

```java
enum RangeState {
    NEW,
    IMPORTING,
    EOF_REACHED,
    VERIFYING,
    VERIFIED,
    FAILED
}

record RangeProgress(
    String jobId,
    String rangeId,
    RangeState state,
    String nextPageToken,
    String lastDurableKey,
    long ownerEpoch,
    long checkpointVersion
) {}
```

### Contract

- `NEW` + null token: start at page 1.
- `IMPORTING` + token: continue.
- `EOF_REACHED`: stop calling source reads.
- `VERIFYING`: check correctness; can revert to repair.
- `VERIFIED`: range complete.

When a source returns **empty items with a non-null next token**, do not mark EOF. This is especially critical for APIs that filter after read limits, such as DynamoDB.

### Empty Pages and Loop Guards

Some sources return consecutive empty pages. Loops must follow token state while guarding against **non-advancing tokens** or infinite repeated tokens, catching protocol bugs without silently skipping data.

## 59. Java 17: Computing Contiguous Prefixes for Parallel Imports

During parallel imports, completions arrive out of order. Starting from offset 20:

```text
Completed order:
  20, 23, 22, 24, 21, 25
```

Safe checkpoint milestones:

| After completing | Durable set | Next safe offset |
|---|---|---:|
| Initial | None | 20 |
| 20 | {20} | 21 |
| 23 | {20,23} | 21 |
| 22 | {20,22,23} | 21 |
| 24 | {20,22,23,24} | 21 |
| 21 | {20..24} | 25 |
| 25 | {20..25} | 26 |

An illustrative class:

```java
import java.util.HashSet;
import java.util.Set;

public final class ContiguousProgress {
    private long nextUncommitted;
    private final Set<Long> finishedOutOfOrder =
        new HashSet<>();

    public ContiguousProgress(long initialOffset) {
        if (initialOffset < 0) {
            throw new IllegalArgumentException("initialOffset");
        }
        this.nextUncommitted = initialOffset;
    }

    public synchronized long markDurable(long offset) {
        if (offset < nextUncommitted) {
            return nextUncommitted; // already committed prefix
        }
        finishedOutOfOrder.add(offset);
        while (finishedOutOfOrder.remove(nextUncommitted)) {
            nextUncommitted++;
        }
        return nextUncommitted;
    }

    public synchronized long nextUncommittedOffset() {
        return nextUncommitted;
    }
}
```

### Limitations

This class holds state in RAM and **is not a durable checkpoint store**. On crash, offsets rewind and replay. Persist `nextUncommitted` durably after sink outcomes are confirmed.

If an offset fails permanently, never skip it unless a policy-approved, durably recorded **terminal quarantine** handles it. Cap in-flight offsets so the Set cannot grow unboundedly.

An offset is meaningful only within **one partition/range**; never treat a single max offset across an entire Kafka topic as a unified checkpoint.

## 60. Java: Count- and Byte-Bounded Batcher

A utility for imports:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.ToLongFunction;

public final class BoundedBatcher<T> {
    private final int maxItems;
    private final long maxBytes;
    private final ToLongFunction<T> byteEstimator;
    private final List<T> pending = new ArrayList<>();
    private long pendingBytes;

    public BoundedBatcher(
        int maxItems,
        long maxBytes,
        ToLongFunction<T> byteEstimator
    ) {
        if (maxItems <= 0 || maxBytes <= 0) {
            throw new IllegalArgumentException("limits");
        }
        this.maxItems = maxItems;
        this.maxBytes = maxBytes;
        this.byteEstimator = byteEstimator;
    }

    public synchronized List<List<T>> add(T item) {
        long bytes = byteEstimator.applyAsLong(item);
        if (bytes <= 0 || bytes > maxBytes) {
            throw new IllegalArgumentException("oversized item");
        }

        List<List<T>> flushed = new ArrayList<>();
        if (!pending.isEmpty() &&
            (pending.size() >= maxItems
                || pendingBytes + bytes > maxBytes)) {
            flushed.add(drain());
        }

        pending.add(item);
        pendingBytes += bytes;

        if (pending.size() >= maxItems) {
            flushed.add(drain());
        }
        return flushed;
    }

    public synchronized List<T> flush() {
        return drain();
    }

    private List<T> drain() {
        if (pending.isEmpty()) return List.of();
        List<T> batch = List.copyOf(pending);
        pending.clear();
        pendingBytes = 0;
        return batch;
    }
}
```

### Limitations of This Example

- Lacks a max-wait timer, so flush explicitly at range end or scheduled deadlines.
- `byteEstimator` is only an estimate; leave headroom below hard request-size caps.
- RAM buffers are not durable; crashes before write require replaying from the source checkpoint.
- Never treat batcher output as proof of a successful sink write.
- With highly variable item sizes, combine count caps with byte-weighted semaphores/queues.
- Guard against arithmetic overflow if `byteEstimator` returns extreme values.

## 61. Java 17: Bounding Writer Concurrency

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Semaphore;

interface AsyncTarget<T> {
    CompletableFuture<Void> writeDurably(List<T> items);
}

public final class LimitedDispatcher<T> {
    private final Semaphore permits;
    private final AsyncTarget<T> target;

    public LimitedDispatcher(
        int maxInFlight,
        AsyncTarget<T> target
    ) {
        if (maxInFlight < 1) {
            throw new IllegalArgumentException("maxInFlight");
        }
        this.permits = new Semaphore(maxInFlight);
        this.target = target;
    }

    public CompletableFuture<Void> send(List<T> items)
        throws InterruptedException {
        permits.acquire();
        List<T> batch = List.copyOf(items);

        try {
            CompletableFuture<Void> future =
                target.writeDurably(batch);
            return future.whenComplete(
                (ignored, error) -> permits.release()
            );
        } catch (RuntimeException ex) {
            permits.release();
            throw ex;
        }
    }
}
```

### Lessons from the Code

- `Semaphore` applies **backpressure** to the producer thread.
- Permits release when the future completes per sink contract.
- Callers **must retain/await futures** to inspect errors; never advance checkpoints upon dispatch alone.
- Timing out or cancelling a future does not roll back a remote write; unknown outcomes need reconciliation.
- If a future never completes, permits leak permanently; enforce deadlines/cancellation policies.
- An in-flight batch limit is not a byte limit; pair with a bounded byte budget.
- On range reassignment, target-side fencing/idempotency remains mandatory.

Do not treat this snippet as a production-ready ingestion framework; it illustrates the boundaries to protect.

## 62. Java: Checkpoint CAS and Ambiguous Metadata Commits

Suppose the target batch committed and the job persists the checkpoint:

```text
CAS checkpoint version=20 -> 21
Metadata store commits
Response lost
Worker sees timeout
```

The worker cannot assume CAS failed. Handling:

1. Reload the durable checkpoint.
2. If `version=21` and `ownerEpoch`/next token match expected state → already complete.
3. If `version=20` → retry CAS per policy.
4. If `ownerEpoch` changed/version differs → worker lost ownership; stop and notify controller.
5. If metadata store is unavailable → keep job in unknown state and retry/reconcile; never invent a fresh checkpoint.

### Avoid Double-Counting Progress

Incrementing counters with `+batchSize` during blind CAS retries can double-count if the prior save had actually committed. Metadata updates should write an **expected cumulative count** tied to a specific state version, rather than blindly adding on each retry.

### Stateful Source API Tokens

Even if checkpoint CAS succeeds, if the source cursor token was session-local and expires on worker restart, you still need a **recovery fallback** like a stable keyset or job resnapshot—never "resume" with an invalid token.

## 63. Protocol-Driven Pause and Resume, Not Just Killing Processes

An operator clicks "Pause" while 10 batches are in flight. Killing the worker immediately without state management forces resolving many unknown outcomes later.

### Graceful Pause

```text
PAUSE_REQUESTED
   |
   v
Stop fetching new pages
   |
   v
Let in-flight writes settle up to deadline
   |
   v
Checkpoint confirmed contiguous prefixes
   |
   v
Release/expire range leases
   |
   v
PAUSED
```

### Force Cancel

If a job hangs and cannot pause gracefully:

- Record controller state `CANCELING`.
- Stop issuing new ranges/epochs.
- Cancel eligible futures/cursors/requests.
- **Never assume cancel rolls back DB writes**.
- Inspect/reconcile ambiguous outcomes upon resume.
- Revoke short-lived credentials where appropriate.

### Resume

Before resuming:

1. Verify source identity/snapshot/log position remains valid.
2. Verify target generation and mapping version have not changed against policy.
3. Inspect which ranges are `VERIFIED`, retryable, or unknown.
4. Issue a new `ownerEpoch`.
5. Re-run incomplete records/chunks idempotently.
6. Verify post-resume progress and data correctness.

## 64. Upgrading Code While a Job Is Running

A multi-day migration may span a worker version deployment.

### Metadata Requiring Versioning

```text
source schema version
target schema version
mapping/transform version
checkpoint serialization version
manifest format version
driver SDK version
chunk encryption/compression version
```

### Strategies

- **Pin version per run:** avoid changing mappers mid-run; deploy compatible workers under the same schema.
- **Versioned checkpoints:** support reading older checkpoints and transforming per recorded mapping versions.
- **Restart a new generation:** if semantic mappings change drastically, build a new staging target and cut over cleanly.

### Never Silently Change Token Formats

Opaque paging tokens across different SDK versions are not guaranteed to decode or restore. When upgrading SDKs, check docs and resumability; without guarantees, checkpoints must store stable boundaries or restart ranges.

### Rolling Deployments

Two versions processing ranges concurrently must enforce **owner epoch + CAS** and data version guards. Never let an old worker overwrite target state produced by a new worker.

## 65. Sizing Cost and Impact on Live Sources

Bulk exports can cause:

- Full scans driving disk I/O and cache pressure.
- Cross-shard fan-out.
- Replication lag and compaction pressure.
- Network egress costs.
- Long-held snapshots pinning resources/retention.
- Lock/transaction overhead if snapshot isolation uses long transactions.

Bulk imports can cause:

- High target write units/IOPS.
- Index write amplification.
- Compaction/flushing/GC.
- Network ingress and disk capacity pressure.
- Temporary index-build and query latency spikes.

### Set Budgets

```text
Source read budget: bounded QPS/bytes/s
Target write budget: bounded ops/s or capacity units
Max concurrent partitions: measured limit
Allowed p99 impact on production: pre-agreed SLO
Max retry amplification: bounded
Max source log retention headroom consumption: monitored
```

### Do Not Measure Job Throughput Alone

A job importing 100,000 rows/s while pushing checkout p99 past SLO **is not a successful optimization**. Monitor **interactive workloads** and apply admission control, scheduling, and traffic shaping.

## 66. Security in Export/Import and Checkpoints

Export targets may be object storage, filesystems, stream brokers, or CI workspaces. Classify every copy by content sensitivity, never by labels like "temporary."

### A Secure Data Flow

```text
Approved source access
    |
    v
Worker with short-lived identity
    |
    v
TLS + minimal projection
    |
    v
Encrypted temp/chunk output
    |
    v
Private object storage + KMS + scoped IAM
    |
    v
Authorized import worker
    |
    v
Target with tenant ACL and audit
```

### Controls

- Export approval, purpose, data minimization, and region policies.
- Least privilege for source reads, target writes, and KMS decryption.
- Encryption at rest/in transit, plus manifest integrity/authenticity.
- No secrets in checkpoints, logs, filenames, or pre-signed URLs.
- No raw PII in metrics/alerts.
- Encrypt, scope access, and enforce retention on quarantines/DLQs.
- Lifecycle policies for object versions/replicas, stale dumps, and snapshot copies.
- Separate credentials and buckets between staging and prod.
- Audit exports, downloads, restores, cutovers, and rollbacks.

### Snapshots May Span Multiple Tenants

A physical snapshot/volume export rarely isolates a single authorized tenant. When only a subset is needed, use scoped, validated logical extraction rather than sharing whole-volume snapshots.

### Data Erasure During Migration

Data deletion/consent revocation may require syncing to target before cutover and purging old exports/chunks per retention policy. A successful import does not make intermediate copies any less sensitive.

## 67. Actionable Monitoring and Alerting

| Signal | Meaning | When to Act |
|---|---|---|
| `last_durable_checkpoint_age` | Durable progress stalled | Stuck worker or sink failure |
| `read_minus_committed_records` | Backlog between reader and writer | Queue growing, memory risk |
| `retry_rate` | Requests retrying | Throttling/network/unknown outcomes |
| `partial_batch_errors` | Incomplete bulk items | Classify retryable vs. permanent |
| `unknown_commit_outcomes` | Ambiguous sink outcomes | Reconcile, never mark complete |
| `quarantined_records` | Unimported items per policy | Does it block cutover? |
| `source_log_retention_headroom` | Remaining window to resume CDC | Risk of forced resnapshot |
| `cdc_oldest_unapplied_age` | Freshness lag | Approaching/breaching SLO |
| `worker_lease_expirations` | Frequent ownership churn | Worker/pool/network health |
| `checkpoint_cas_conflicts` | Workers contending on progress | Fencing/rebalance |
| `snapshot_expiry_remaining` | Snapshot/PITR nearing expiry | Risk of unresumable job |
| `bytes_in_flight` | Memory/network pressure | Backpressure |
| `verified_chunk_ratio` | Verification progress | Cutover readiness |
| `source_target_mismatch_count` | Correctness violations | Investigate/repair |
| `interactive_p99_during_migration` | Production impact | Throttle/pause job |

Metric names are examples, not built-in engine metrics.

### Targeted Alerts

**Alert** when the job stalls past error/recovery budgets, source log retention nears exhaustion, non-reconcilable mismatches appear, or job load breaches user SLOs.

**Do not page** simply because a batch retried successfully or a cursor rotated tokens normally. Group by `jobId, range class, error category`, never by individual source record IDs.

### Missing Telemetry

If workers/exporters die, metrics can vanish and error-rate queries return empty. Add independent worker heartbeats and no-data alerts on job progress; never treat missing telemetry as healthy.

## 68. Runbook: Job Progress Stalled

Scenario:

```text
job.state=IMPORTING
lastDurableCheckpointAge=45m
recordsRead increasing
recordsCommitted flat
retryRate increasing
```

### Steps

1. Verify `jobId`, source/target generations, and current ownership.
2. Check source read latency, token validity, and snapshot/log retention.
3. Inspect sink throttling, index builds, disk/CPU/connection pools.
4. Check partial successes, queued bytes, and in-flight batches.
5. Distinguish transient errors from permanent schema failures.
6. If source log headroom is low, prioritize preserving history or preparing a resnapshot plan.
7. Throttle/pause the job if production traffic is impacted.
8. Reconcile unknown outcomes before resuming or skipping.
9. Verify checksums/row counts and target data versions.
10. Resume idempotently from the durable checkpoint.

### What Not to Do

- Crank concurrency up indefinitely because "the job is slow."
- Manually force progress=100% or advance checkpoints over errors.
- Delete checkpoints to restart without inspecting existing sink effects.
- Skip poison records without saving evidence.
- Delete source logs or old targets before confirming correctness.

### Post-Incident

Document root cause, impacted record count, time to recovery, retries, mismatches, and updates to runbooks/metrics.

## 69. Runbook: Uncertain Whether a Write Batch Committed

```text
Batch B42 sent
Connection lost
Target response unknown
```

Do not assume every item failed. Steps:

1. Retrieve the immutable batch/chunk ID and list of source IDs/revisions from the manifest.
2. Query the target by identity/tenant/version where API and consistency permit.
3. Classify each item: already correct, stale, missing, conflicting, or unknown.
4. Retry **missing/retryable** items using deterministic keys/conditional updates.
5. Quarantine conflicts requiring manual resolution; never overwrite blindly.
6. Mark the chunk complete only when every item reaches an appropriate terminal durable outcome.
7. Persist the checkpoint via CAS and record evidence.

### What If the Target Cannot Query All IDs?

Migration design must provide an alternative: per-item ledgers, conditional writes, immutable chunk generations, or idempotent full replays. Never discover mid-incident that there is no way to tell whether a write committed.

### Avoid Non-Atomic "Read Target Then Decide to Insert"

Two workers can both read "missing" and both insert. Enforce uniqueness/conditional put/CAS at the **authority**, not merely via client-side prechecks.

## 70. Runbook: Source Paging Token Expired

```text
Checkpoint contains token T at 70% progress
Resume call -> TOKEN_EXPIRED
```

Questions:

1. Did a server-bound cursor expire by TTL, or was source history truncated?
2. Can snapshot S still be reconstructed or read?
3. Is there a stable last durable key to seek from?
4. Did query identity/filter/sort change?
5. Is the data range still valid after resharding/topology changes?

### Options

- If a stable snapshot/keyset exists: restart the range from **last durable key** under the same snapshot.
- If the token is gone yet immutable chunk files exist: resume **importing from the sealed manifest** without re-reading the source.
- If the historical source boundary is lost: halt online catch-up, establish a **new consistent snapshot + new CDC boundary**, and rebuild/reconcile the target per protocol.

### Never Reset Tokens to Null Automatically

A `null` token can mean "page 1." A worker resetting to null and saving checkpoints causes uncontrolled duplicates or gaps. If restarting a range is unavoidable, bump generation/epoch, log why, and rely on idempotency.

## 71. Runbook: Verification Mismatch After Import

Scenario:

```text
Source snapshot:
  range A count=10,000 hash=H1

Target:
  range A count=10,000 hash=H2

H1 != H2
```

### Triage

- Do canonicalization and field mappings match?
- Were source and target compared at the same snapshot/revision boundary?
- Are there semantic differences in null/missing, Decimal, timezone, or Unicode?
- Did TTL expirations, deletes, or CDC updates occur during comparison?
- Were there ID collisions or tenant-scoping bugs?
- Do chunk files pass checksum/integrity checks?
- Did the target suffer stale overwrites or partial errors?

### Repair

1. Isolate by range/chunk ID.
2. Diff keys and canonical records with proper authorization.
3. Identify missing, extra, or stale records.
4. Replay/replace **with version guards** or rebuild the range from the snapshot.
5. Re-run verification.
6. Cut over only when acceptance criteria pass or a documented exception is approved.

Never alter hashes in the manifest to turn dashboards green. If a mismatch stems from approved transform semantics, **update the canonicalization/version** and re-verify—never fudge expected values.

## 72. Fault Injection: Testing Dangerous Crash Windows

Rehearse in lab/staging with synthetic data; never disrupt production without authorization.

| Fault Injected At | Expectation |
|---|---|
| After source read, before transform | Safe replay |
| After transform, before target write | Checkpoint does not advance |
| After sink commit, before checkpoint | Replay causes no duplicates or stale overwrites |
| After checkpoint CAS commit, before ACK | Re-read metadata, no double-counting |
| Partial bulk success | Retry only failed items or replay idempotently |
| Worker lease expires while paused | Old worker gets fenced |
| Cursor/token expires on restart | Halt/rebuild per protocol |
| Crash mid-chunk upload | Incomplete chunk not published |
| Chunk uploaded, manifest not yet written | Reconcile orphan chunk |
| Manifest sealed, one chunk missing | Integrity check blocks import |
| Source reshard/recreate | Source identity mismatch detected |
| Mapping version changed mid-run | Versions never silently mixed |
| Import batch contains oversized record | Quarantined/failed per policy, no OOM |
| Source filter returns empty page + next token | Not treated as EOF |
| Concurrent CDC and snapshot updates | No stale overwrites |
| Delete event arrives before stale snapshot row | Tombstone prevents resurrection |
| Source log retention too short | Recovery required, never silently skipped |
| Target disk/throughput throttled | Backpressure engages without breaching source SLO |
| Network partition during cutover | Old/new authority fenced, no split-brain |
| Target backup restored before cutover | Target checkpoint and output reconciled |
| Job cancelled with 20 batches in flight | Terminal state explicitly flags unknown outcomes |
| PII exported to wrong destination | Authorization/policy blocks, incident audited |

### Evaluation Criteria

A test concluding merely "worker restarted cleanly" is insufficient. Prove:

- No acknowledged business records or required changes were lost.
- No unauthorized duplicate effects occurred.
- Checkpoints never advanced past un-durable data.
- Token/source generations remained valid.
- Target queries/read models stayed accurate post-recovery.
- Resource pressure stayed within bounds.
- Progress metrics and alerts told the truth.

## 73. Sample Rehearsal Report

```text
Job: MIG-007
Environment: isolated preproduction
Source boundary: snapshot S + CDC position C
Fault: worker killed after sink batch commit before checkpoint
Expected: replay same page, no duplicated logical records

Observed (hypothetical):
  source records in test range: 10,000
  first attempt durably applied: 9,950
  commit ACK lost for some items: 50
  replayed from last checkpoint: 500
  final target unique records: 10,000
  data mismatches after verify: 0
  checkpoint owner/version: expected
  PII leak or unauthorized export: none

Verdict: PASS for specified scenario only
Follow-up: test changing source schema and token expiry
```

Numbers above are **hypothetical**, not a real benchmark. Passing applies strictly to the tested fault scope and conditions; it does not prove every migration or engine will behave identically.

## 74. Case Study A: Checkpoint Advanced Before Target Commit

An old program:

```text
READ page 1: O1..O100
SAVE nextToken=T2
SEND bulk write O1..O100
CRASH after first 60 writes
```

Upon restarting from T2, records O61..O100 are never re-sent. The job may report "finished scanning source" while the target is missing 40 records.

### Find and Fix

1. Block cutover.
2. Use the manifest/source snapshot/range to locate the missing gap.
3. Reconcile O1..O100 against target keys/revisions.
4. Replay missing records idempotently.
5. Change protocol: **checkpoint only after sink durable success**.
6. Add a fault test crashing right inside the checkpoint-before-write window.

### Lesson

This is **data loss caused by commit ordering**, not a retry/backoff bug. Adding more workers will not fix it.

## 75. Case Study B: Crash After Commit Causes Duplicate Side Effects

A migration applies delta event `InventoryAdjusted(+5)` via target `INCR`:

```text
T0 sink INCR +5 commits
T1 worker crashes before checkpoint
T2 worker restarts and replays +5
Target counter increased by +10
```

### How to Fix

- Derive a stable event ID from the source change position/operation ID.
- Use a unique processed-event ledger **atomic with the counter mutation** under a supported transaction/conditional protocol.
- Or build target state from an authoritative absolute balance/revision if business rules permit.
- Reconcile results after import.

### Key Point

"Same document ID" does not make `INCR` idempotent. **Versioned absolute state writes** and **ledger-backed delta applies** are two distinct designs.

## 76. Case Study C: Source Mutates During Offset Scan

Initially:

```text
Ordered records: A,B,C,D,E,F
Page 1 skip=0 limit=3 -> A,B,C
```

A writer inserts X at the front:

```text
Now: X,A,B,C,D,E,F
Page 2 skip=3 limit=3 -> C,D,E
```

C is read twice. If a record prior to the cursor is deleted, another record is skipped.

### Changes

- Use snapshot-consistent reads or immutable keyset/partitioned traversal.
- If the source takes writes, align with a CDC boundary.
- Target-side dedup does not cure **skipped records**.
- Prove coverage via verification, not page counts.

## 77. Case Study D: Job Shows 100%, Yet Search Is Unusable

```text
Imported documents: 100%
Search mapping/index build: 60%
Source-to-search visible lag: 15 minutes
Query parity pass rate: 82%
Operator dashboard: "COMPLETE"
```

### Flaw

The dashboard used `records_attempted` or `records_written` as overall job progress, ignoring query-visible correctness, CDC catch-up, and target readiness.

### Fix

Define explicit phases:

```text
EXPORT_COMPLETE
IMPORT_COMPLETE
INDEX_READY
CDC_CAUGHT_UP
VERIFIED
CUTOVER_READY
```

The controller permits cutover only when every phase satisfies its acceptance criteria. If a phase fails, repair or roll back rather than tweaking percentages.

## 78. Case Study E: Old Token Reused After Source Recreation

A source collection is dropped and recreated with the same name `orders`, yet new IDs and shard layouts. A worker holds a checkpoint containing token T from the old collection.

Checking only the collection name lets it resume at a meaningless position, causing missing or duplicate records.

### Fix

- Store source cluster/table incarnation or snapshot generation where provided by the engine.
- Bind checkpoints to query fingerprints and schema versions.
- On identity mismatch, halt and start a fresh run/snapshot; never assume old tokens stay valid.
- Never write target updates using source revisions from a different generation.

### Lesson

**The same resource path does not mean the same dataset.**

## 79. Thirty Practice Exercises

### Exercise 1 — Four Progress Milestones

A batch of 500 records was read, 497 transformed cleanly, 495 durably ACKed by sink, and 2 hit transient errors. How should you report `read`, `transformed`, `applied`, and `checkpointed`? Can the batch be marked complete?

### Exercise 2 — Crash Window

Describe what happens if a worker persists the next page's continuation token **before** sending the bulk import. Design a safe protocol and matching test.

### Exercise 3 — Ambiguous Commit

Target committed 40/50 documents before the connection timed out. Whether the remaining 10 committed is unknown. Which metadata/IDs are needed to reconcile without creating duplicates?

### Exercise 4 — Idempotency

A migration replays `$inc amount +10` after a crash. Why is a deterministic document key insufficient? Propose a ledger transaction or absolute revision state.

### Exercise 5 — Last-Key Semantics

Source sorts `createdAt DESC, id DESC`. Write the next-page predicate and explain why non-unique timestamps make saving only `createdAt` insufficient.

### Exercise 6 — Shifted Offsets

With source records A..F and page size 3, insert X at the front between two `skip/limit` calls. Identify duplicates/omissions and propose keyset + snapshot/CDC.

### Exercise 7 — Opaque Tokens

A paging token came from querying tenant T01, yet a worker applies it to tenant T02. Which checkpoint/query-fingerprint metadata must catch this?

### Exercise 8 — Range Partitioning

A dataset splits into A:[0,100), B:[100,200), C:[200,300). Worker B crashes after committing key 150; worker C finishes. Why is a global checkpoint=300 invalid?

### Exercise 9 — Hot Ranges

90% of records sit in one range while three others are tiny. Propose adaptive range splitting and explain how to protect ownership/checkpoints when adding workers.

### Exercise 10 — Fencing

Worker W1 (epoch 7) pauses; W2 (epoch 8) finishes, then W1 wakes up. Name two places where stale writes must be blocked: **target data** and **checkpoint store**.

### Exercise 11 — Keyset Is Not a Snapshot

An already-scanned record has its sort key updated past the checkpoint. Can it be read again or cause another record to be missed? What gives the business a consistent export?

### Exercise 12 — Snapshot/CDC Boundary

Full scan starts at 09:00, finishes at 09:40, and CDC starts at 09:41. A writer updates an already-scanned record at 09:20. Why is the update lost and from where should capture begin?

### Exercise 13 — Stale Overwrites

Target received O1 revision 12 from CDC, then a bulk snapshot retries O1 revision 8. Write a conditional update rule keeping target at revision 12.

### Exercise 14 — Tombstones

Delete O1 revision 15 arrives before snapshot O1 revision 10. If O1 is hard-deleted and then upserted at v10, what happens? Why are tombstones/version metadata required?

### Exercise 15 — TTL

A source key expires at 10:00, is exported at 09:55, and imported at 10:10. Should it be recreated with a 5-minute TTL? Design an expiry-preserving transform.

### Exercise 16 — Chunk Manifests

An export writes 20 chunks; chunk 17 uploaded, yet the manifest failed to record it due to a crash. Design deterministic IDs, integrity validation, and orphan cleanup.

### Exercise 17 — Integrity

An attacker modifies both a chunk file and its SHA-256 in the manifest. Why does the checksum no longer prove authenticity? Propose a verified/signed manifest or alternative trust boundary.

### Exercise 18 — MongoDB

A Java exporter uses `find().into(new ArrayList<>())` over 30 million docs and hits OOM. Rewrite using cursors/batchSize/streaming and durable last-key checkpoints. State server cursor limits on restart.

### Exercise 19 — DynamoDB Query

Query `Limit=100` with `FilterExpression` returns 0 items yet a non-empty `LastEvaluatedKey`. Should the worker mark EOF? When can that token be checkpointed?

### Exercise 20 — DynamoDB BatchWriteItem

You have 93 put/delete requests. Split into API-compliant batches, handle `UnprocessedItems`, and explain why it cannot perform conditional version updates.

### Exercise 21 — Cassandra

A migration scans an entire keyspace using `ALLOW FILTERING`, `pageSize=1000`, without partition keys. How can this impact the cluster? Propose partition/bucket scans and bounded async writes.

### Exercise 22 — Redis SCAN

`SCAN` returns 0 keys with `cursor=12345`. Is stopping right or wrong? With concurrent writes/deletes, how do you achieve consistent snapshot/coverage?

### Exercise 23 — Elasticsearch

Bulk API returns HTTP 200 yet the body lists 12 failed items. The worker marks the chunk COMPLETE. What goes wrong? After retrying, when is the search projection truly query-ready?

### Exercise 24 — Graph Import

Nodes imported 100%, edges imported 85%, indexes still building. Can you cut over? Design integrity checks for references, edge counts, paths, and query parity.

### Exercise 25 — ETA

200 GiB remain at 50 MiB/s durable write throughput. Compute linear ETA, then give at least five reasons the ETA may shift.

### Exercise 26 — Backpressure

Source fetches 12,000 records/s; sink writes 4,000 records/s. After 45 seconds, how big is an unbounded queue? Design item/byte queue budgets, fetch pause/resume, and retry throttling.

### Exercise 27 — Unknown Checkpoint CAS Outcome

Metadata CAS from version 22→23 commits, yet the ACK is lost. If the worker retries blindly with "increment `confirmedRecords` +500," what breaks? Write a readback-reconcile procedure.

### Exercise 28 — Cutover

Source still accepts writes; CDC backlog is 30 seconds and search lag is 60 seconds. Target SLO demands max 10 seconds freshness. Define cutover criteria and pre-flip steps.

### Exercise 29 — Rollback

Post-cutover, the target accepted 100 new orders while the old source is out of sync. Can you flip DNS back to the source immediately? Propose reverse sync/epoch fencing/reconciliation or a forward fix.

### Exercise 30 — End-to-End Design

Design a migration:

```text
MongoDB source (live writes)
  -> snapshot export to encrypted chunks
  -> manifest and per-range checkpoints
  -> Java import workers
  -> DynamoDB or Elasticsearch target
  -> CDC catch-up
  -> verification and cutover
```

Specify source boundary, chunk IDs, byte/count/time batch limits, idempotency, TTL/deletes, schema versioning, progress/ETA, retries/quarantine, target consistency, security, fault injection, rollback, and decommission.

## 80. Pre-Run Export/Import Checklist

### 80.1. Data Definition and Contracts

1. Are **source/target identities** pinned to exact cluster/table/collection/incarnation?
2. Are tenant scopes, partitions, time ranges, and filters approved?
3. Are schema/mapping versions pinned for the run?
4. Is this an offline snapshot or online snapshot + CDC?
5. Will the source continue receiving writes and deletes during execution?
6. Does the snapshot/CDC boundary guarantee **zero gaps**?
7. Are source revisions/ordering defined per entity?
8. Are sensitive types handled: decimal, null/missing, UUID, timestamps, TTL, binary?
9. Are there denormalized read models and relationship invariants to verify?
10. Are RPO/RTO/downtime, freshness, and cutover criteria explicit?

### 80.2. Work Partitioning and Resume Points

11. Does the reader use keyset/cursor/token/range scans with documented semantics?
12. Are unnecessary deep offset scans avoided?
13. If using keyset, does sorting include a unique immutable tie-breaker?
14. If using opaque tokens, are they bound to query fingerprints/source generations?
15. Do cursor/PITR/source log retentions exceed job duration?
16. Do ranges have non-overlapping, gapless boundaries and per-range checkpoints?
17. Is there a split/load-balancing policy for huge/hot ranges?
18. Does the checkpoint store enforce durable CAS/`ownerEpoch` and access controls?
19. Is there an explicit EOF/terminal state rather than an overloaded null token?
20. Are stale workers after lease expiry fenced at both checkpoints and targets where required?

### 80.3. Batching and Failure Handling

21. Are batches bounded by items, bytes, and max wait time?
22. Are max in-flight batches/bytes and bounded backpressure enforced?
23. Are p95/p99, retry amplification, and source/target capacity measured?
24. Do sink APIs return per-item outcomes and does the client inspect all of them?
25. Are HTTP 200 responses with `UnprocessedItems`/partial errors handled properly?
26. Do retries use budgets/backoff/jitter and stable item IDs?
27. Is there a reconciliation plan for unknown commits?
28. Do checkpoints advance only after durable sink effects or durable approved quarantine?
29. Are stale overwrites blocked via revision/tombstone guards or ordered protocols?
30. Have crashes been tested after commit before checkpoint, and after checkpoint CAS before ACK?

## 81. Pre-Cutover and Post-Migration Checklist

### 81.1. Verification

31. Is the export manifest sealed with all chunks present and checksums valid?
32. Has the import ledger `VERIFIED` all required chunks/ranges?
33. Are counts, IDs, canonical digests, revisions, and deletions reconciled?
34. Are unique constraints, references, tenant isolation, and business invariants verified?
35. Are source and target compared at the same snapshot/CDC boundary?
36. Are target query parity, latency, and capacity tested under representative load?
37. Are search/graph/vector indexes query-ready, not merely import-ACKed?
38. Are there any unapproved permanent errors/quarantined records?
39. Are TTLs/expiries and source deletes verified against resurrection?
40. Is source-to-target CDC lag within budget with coverage evidence?

### 81.2. Cutover and Rollback

41. Who holds write authority before/after cutover, and is fencing or write quiescing active?
42. How will old clients, caches, DNS, and connection pools re-route?
43. Are post-cutover requests still hitting the old source monitored?
44. Is there a plan for in-flight writes and unknown outcomes?
45. Are monitoring/alerts active for data mismatches and source log retention?
46. Is rollback still safe once the target accepts target-only writes?
47. Is there a reverse-sync/reconciliation mechanism if rollback is triggered?
48. Are source/backups/keys retained through the rollback window and legal policies?
49. Are pause/stop/import-repair procedures and owner escalation paths clear?
50. Once finished, are sources decommissioned and temporary exports purged per retention?

### 81.3. Progress and Operations

51. Does the progress API separate read/transformed/applied/checkpointed/verified?
52. Are exact totals, estimates, and unknown totals displayed honestly?
53. Are ETAs based on sustained throughput with stated uncertainty/windows?
54. Is per-range/chunk progress visible to spot slow regions?
55. Do alerts fire on stalled checkpoints, expired source tokens, low log headroom, or mismatches?
56. Are metrics free of raw PII, raw IDs, and unbounded cardinality?
57. Are production source SLOs protected by rate limits, quotas, and schedules?
58. Are audit events for exports, imports, cutovers, and rollbacks securely persisted?
59. Do fault tests use synthetic data within approved boundaries?
60. Is every "complete" claim backed by evidence from a **durable, verified target**?

## 82. Summary: A Reliably Resumable Pipeline

To connect every concept, view the full flow:

```text
1. Define scope, source identity, schema and acceptance criteria.
                         |
                         v
2. Establish snapshot and CDC consistency boundary.
                         |
                         v
3. Partition source by stable ranges / supported paging.
                         |
                         v
4. Read bounded page and transform under pinned version.
                         |
                         v
5. Write idempotently to target with per-item outcomes.
                         |
                         v
6. On success, CAS durable checkpoint per range/owner.
                         |
                         v
7. On crash, resume from last durable boundary and replay safely.
                         |
                         v
8. Verify chunks, IDs, revisions, deletes and business queries.
                         |
                         v
9. Catch up CDC and establish final source position.
                         |
                         v
10. Controlled cutover with fencing, monitoring and rollback plan.
                         |
                         v
11. Observe, reconcile and decommission according to policy.
```

### Six Principles to Remember

1. **Checkpoints must follow durable boundaries.** Never equate fetched cursors, attempted writes, and committed progress.
2. **Replays are normal; duplicate business effects are bugs.** Use deterministic identities, revision guards, inbox/event ledgers, or chunk manifests.
3. **Batches are not atomic by default.** Inspect every item and handle partial successes and unknown outcomes.
4. **Snapshots and CDC must meet seamlessly.** Never start CDC "from now" after a full scan finishes and hope no updates slipped through.
5. **Progress is multidimensional.** Read, written, checkpointed, verified, index-ready, and caught-up differ; ETAs must disclose uncertainty.
6. **Cutover depends on correctness and serving readiness**, never on a "100% read" counter.

### The Decisive Question

> **If the process dies right after the target commits part or all of a batch yet before the checkpoint is saved, what durable record tells us where to resume reading, and what stops the replay from writing duplicates or overwriting newer versions?**

Only when you can answer that with **source boundaries, per-range checkpoints, owner epochs, idempotent target semantics, manifests, and verification** does a NoSQL export/import pipeline have a sound foundation for crash recovery and controlled production migration.

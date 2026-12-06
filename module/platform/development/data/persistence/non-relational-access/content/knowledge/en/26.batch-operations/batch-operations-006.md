# Checkpointing and Resuming After Process Termination

## 1. Why Does a Batch Need a Durable Checkpoint?

A Java service must transfer millions of shipment events from MongoDB to an analytics store, read Cassandra history, update Redis, and build Neo4j projections. The job can run for hours. Workers can be terminated by deployments, `SIGKILL`, node failures, network timeouts, memory exhaustion, or poison records.

Suppose the batch processes events `E001..E1000` sequentially. The target wrote `E450`, yet the process dies before saving progress. Upon restart, it must answer accurately:

- Resume from `E450` or `E451`?
- If `E450` is written twice, does the outcome change?
- If the worker timed out, is the write guaranteed to have failed?
- If two workers pick up the job concurrently, who is allowed to update the checkpoint?
- If source data changed, does the old pointer still point to the right position?
- When is there enough proof to mark the job completed?

The lesson **"Checkpointing and resuming after process termination"** belongs to the **Batch Operations** chapter of module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. The module explores NoSQL document, key-value, wide-column, and graph access with MongoDB, Redis, Cassandra, and Neo4j—covering drivers, indexes, consistency, transactions, failures, and scaling. This lesson focuses on **data-correct batch recoverability**, not merely saving an `offset` variable.

**Learning objectives:** distinguish position/token types, design post-sink-ACK checkpoints, understand at-least-once and idempotency, build keyset/high-watermark ordering, leases/fencing, Java workers, per-NoSQL-store pagination, and fault-injection tests.

**Most important rule:** a checkpoint must represent **work confirmed safely processed**, never the last record merely fetched from the source.

## 2. Distinguishing Cursors, Paging States, Resume Tokens, Watermarks, and Checkpoints

| Concept | Purpose | Is it automatically a business checkpoint? |
| --- | --- | --- |
| DB cursor | Maintains read state within one session/query | No; may expire or stay bound to a connection |
| Page token / paging state | Points to the next page of a query | No; typically tied to query/params/version |
| Offset / row count | Number of rows skipped | Unreliable when datasets mutate |
| Keyset position | Last processed key in a unique ordering | Can serve as checkpoint if invariants hold |
| MongoDB change-stream resume token | Position in the change stream | Can be stored durably; valid only while history exists and pipeline matches |
| Redis Streams ID / consumer group PEL | Message position/ownership in stream | Aids recovery; effects still need confirmation before `XACK` |
| High watermark / upper bound | Upper boundary of **assigned work** | No; differs from completed progress |
| Durable checkpoint | Confirmed progress for a specific job/partition/version | Yes, if durably stored with concurrency guards |
| Lease/owner | Who currently holds execution rights for a partition | Does not replace processing position |
| Fencing epoch | Which ownership generation is newer | Prevents stale workers from overwriting state backward |
| Idempotency receipt | Whether a target operation already applied | Prevents duplicate effects; does not fetch subsequent data |

If `lastKey=E450`, clarify whether it means `read`, `validated`, `sentToSink`, `sinkAcknowledged`, or `committedCheckpoint`. Same key, completely different guarantees.

### 2.1. Job Identity Must Be Fixed

A job carries metadata such as `jobId`, `tenantId`, `source`, `target`, `pipelineVersion`, `queryFingerprint`, `partitionId`, `upperBound`, and `checkpointSchemaVersion`. Never reuse a checkpoint after changing filters, tenants, sort keys, schema mappers, or targets without a verified migration.

For example, a checkpoint from a job exporting `PAID` orders to Elasticsearch **must not** be used for a deletion job or exporting `CANCELLED` orders, even on the same MongoDB collection.

## 3. Crash Window: Save Checkpoint Before or After Writing the Target?

```mermaid
sequenceDiagram
    participant W as Java Worker
    participant S as Source
    participant T as Target
    participant C as Durable Checkpoint
    W->>S: Fetch E450
    S-->>W: E450
    W->>T: Idempotent upsert(E450)
    T-->>W: Durable ACK
    W->>C: Set lastCompleted=E450
    C-->>W: Checkpoint ACK
```

| Moment killed | Sink | Checkpoint | Recovery |
| --- | --- | --- | --- |
| Before sink write | E450 not applied | E449 | Re-read E450 |
| **After sink commit, before checkpoint ACK** | E450 applied | E449 | Re-read E450; requires idempotency |
| After durable checkpoint ACK | E450 applied | E450 | Continue after E450 |

### 3.1. Checkpointing Before the Sink Risks Data Loss

```text
read E450
persist checkpoint E450
CRASH
sink never receives E450
restart after E450 -> E450 permanently skipped
```

This yields **at-most-once** behavior unsuitable for complete migrations/ETLs. Recording position immediately after `fetch` is wrong unless another durable queue owns the remaining work.

### 3.2. Sink Before Checkpoint Yields Controlled Reprocessing

```text
read E450
sink upsert(destinationId=E450) -> committed
CRASH before checkpoint
restart: read E450 again
sink upsert(destinationId=E450) -> same logical effect
checkpoint advances E450
```

The practical design is **at-least-once processing + idempotent effects**. Running the callback twice is harmless if both runs produce **the same single correct state at the target**. Yet `INCR`, sending emails, charging money, and appending logs without unique operation IDs are generally **not idempotent**.

### 3.3. A Timeout After Sending Does Not Prove the Command Failed

```text
worker sends write(E450)
target commits
network loses ACK
worker times out
```

The worker does not know whether the target committed. Retries must preserve **the same operation identity** or reconcile receipts rather than minting a new business operation. Never advance the checkpoint just because "it was sent"; nor assume the database rolled back a write it may have completed.

## 4. Guarantees Must Be Named Accurately

| Model | Technique | Limitation |
| --- | --- | --- |
| At-most-once | May advance early without retrying | Risk of silent data loss |
| At-least-once | Sink ACK before checkpoint; replay on doubt | Same event may process again |
| Exactly-once observable effect | At-least-once + idempotent/transactional sink | Depends on key, version, transaction boundaries |
| Atomic sink + checkpoint | Single transaction covering both effect and position | Not natively feasible across two distinct stores |
| Source exactly-once delivery | Stream protocol has its own delivery contract | Does not automatically apply downstream effects once |

### 4.1. Idempotency Is More Than Just the Same Primary Key

An `UPSERT` with the same ID can usually repeat, **yet** replaying an older version after a newer one overwrites newer data. Store `sourceVersion` and enforce compare-and-set/conditional updates or fence stale writers.

- MongoDB: `replaceOne(..., upsert=true)` with deterministic ID, adding a version predicate under concurrent updates.
- Redis: `SET key value` repeats cleanly with the same value, whereas `INCR` does not; Lua/transactions need an atomic receipt for increments.
- Cassandra: inserts with the same primary key/values usually converge, yet TTL/timestamp/counter and conflict semantics must be checked.
- Neo4j: `MERGE` on a business key prevents duplicate nodes/relationships given proper constraints; `SET x.count = x.count+1` is not idempotent.
- External side effects: payment APIs, notifications, or file exports need separate idempotency keys/receipts.

If sink and checkpoint share one valid MongoDB transaction, they can commit together. If the checkpoint is in MongoDB while the sink is Neo4j, **the MongoDB transaction does not cover Neo4j**; you need idempotency/outbox/reconciliation.

## 5. Stable Ordering: Choose Keyset Pagination Over Deep Offsets

Offset pagination like `skip(500000).limit(500)` or `SKIP 500000 LIMIT 500` is poorly suited for resuming. Inserts/deletes shift offsets, causing replays to duplicate or skip items. Deep offsets also force the engine to scan and discard huge numbers of rows.

### 5.1. Sort Keys Must Be Unique and Immutable

For a tenant's events sorted by `(createdAt, eventId)`:

```text
ORDER BY createdAt ASC, eventId ASC
lastCompleted = ("2026-11-29T09:10:00Z", "E450")

Next:
WHERE (createdAt, eventId) > lastCompleted
ORDER BY createdAt, eventId
LIMIT 500
```

Using `createdAt > lastTime` alone drops events sharing a timestamp. If `createdAt` can change after checkpointing, ordering becomes unstable too. Require a unique primary/tie-breaker key, deterministic collation/types, and matching indexes.

### 5.2. High Watermarks Bound Scope Without Creating a Snapshot

A job can cap its range:

```text
lowerExclusive = (09:00, E000)
upperInclusive = (12:00, E900)
lastCompleted  = (09:10, E450)

Resume keys in (lastCompleted, upperInclusive]
```

**Warning:** capturing `upperBound` at launch does not freeze the entire dataset as immutable. A writer can insert a document with `createdAt=08:00` after the worker has passed that position, causing the job to miss it.

To prove completeness, require **one of these conditions**:
- Source is a fixed key manifest/snapshot.
- Data is append-only with monotonic keys in **commit order** and no backdated inserts into scanned ranges.
- Source-supported snapshot/export mechanism with proper lifecycle.
- Source change stream/log safely bridging backfill to tailing via a cutover token and reconciliation.
- Supplemental sweep/reconciliation when eventual consistency is acceptable.

A multi-hour MongoDB cursor, Cassandra paging state, or Neo4j bookmark **does not automatically freeze the entire source dataset**.

### 5.3. Never Use Event Timestamp as Commit Order When Late Data Exists

Sensor `eventTime` can lag days behind ingestion time. An event arriving at 12:00 carrying `eventTime=09:00` is invisible to a checkpoint already past 09:00 if scanning `eventTime > last`. Choose **ingest-sequence/snapshot input manifests** or domain-appropriate late-event reconciliation instead of overloading timestamp semantics.

## 6. Durable Checkpoints Must Capture Job Identity and Validity

Example checkpoint for one partition:

```json
{
  "_id": "export-november:tenant-SHOP-A:shard-04",
  "jobId": "export-november",
  "partitionId": "shard-04",
  "tenantId": "SHOP-A",
  "pipelineVersion": 3,
  "checkpointSchemaVersion": 2,
  "sourceKind": "mongo-keyset",
  "queryFingerprint": "sha256-of-frozen-definition",
  "inputManifestId": "manifest-2026-11",
  "upperBound": {
    "createdAt": "2026-11-29T12:00:00Z",
    "eventId": "E900"
  },
  "lastCompleted": {
    "createdAt": "2026-11-29T09:10:00Z",
    "eventId": "E450"
  },
  "state": "RUNNING",
  "processedCount": 450,
  "ownerId": "worker-7",
  "leaseEpoch": 12,
  "leaseUntil": "2026-11-29T12:00:30Z",
  "checkpointVersion": 38,
  "updatedAt": "2026-11-29T12:00:10Z"
}
```

| Field | Meaning |
| --- | --- |
| `jobId`, `partitionId` | Progress position for a fixed slice of work |
| `tenantId` | Prevents cross-tenant recovery |
| `pipelineVersion`, `checkpointSchemaVersion` | Blocks reusing progress across different schemas/logic |
| `queryFingerprint` | Binds query/filter/sort/params |
| `inputManifestId`, `upperBound` | Assigned input set and termination bound |
| `lastCompleted` | Last key of the **contiguous prefix** with confirmed effects |
| `processedCount` | Metric/reconciliation aid; not a cursor source |
| `state` | `PENDING`/`RUNNING`/`RETRY`/`PAUSED`/`FAILED`/`COMPLETED` |
| `ownerId`, `leaseEpoch`, `leaseUntil` | Job ownership |
| `checkpointVersion` | Compare-and-set preventing lost updates |

Checkpoints must be written to a **durable store aligned with RPO**: proper write acknowledgment/replication, backup/restore, access control, retention, and encryption. Keeping them only in RAM loses them on process death. Storing them solely in Redis with eviction/TTL or insufficient RDB/AOF durability can lose resume positions on failover.

When `checkpointSchemaVersion` or `queryFingerprint` mismatches, the worker must report **INVALID_CHECKPOINT/NEEDS_RECONCILIATION**, never silently reset `lastKey` to the start and rerun unprotected side effects.

## 7. Leases, Fencing Tokens, and Compare-and-Set

Worker A stalls longer than its lease; worker B claims the job and advances to E480. Worker A wakes up and attempts to write checkpoint E460:

```text
t0 A claims epoch=12
t1 A stalls; lease expires
t2 B claims epoch=13
t3 B saves lastCompleted=E480
t4 A tries to save E460   <-- must be rejected
```

Every checkpoint update needs an atomic condition checking:
1. `ownerId` matches the worker holding ownership.
2. `leaseEpoch` matches the current claim generation.
3. Lease is still valid per trusted clock/lease policy.
4. `checkpointVersion` matches the latest read.
5. New `lastKey` increases monotonically per the job/partition comparator.
6. Job definition/manifest has not changed.

MongoDB CAS illustration:

```javascript
const result = db.job_checkpoints.updateOne(
  {
    _id: checkpointId,
    ownerId: workerId,
    leaseEpoch: expectedEpoch,
    checkpointVersion: expectedVersion,
    leaseUntil: { $gt: now }
  },
  {
    $set: { lastCompleted: nextKey, updatedAt: now },
    $inc: { checkpointVersion: 1 }
  }
);

if (result.matchedCount !== 1) {
  throw new Error("Stale owner, lease or checkpoint version");
}
```

Checking that `nextKey` is greater must happen atomically inside the CAS or under strict read/contention control—never blindly trust a raw `nextKey` from a buggy worker. If the checkpoint update times out, **re-read the committed version** instead of guessing an incremented version.

**Fencing checkpoints does not protect other sinks:** A might still send a Redis `SET` or Neo4j `MERGE` after its lease expires. Target stores need event version/fencing checks or idempotent updates that cannot regress state. A MongoDB lease does not atomically lock Redis/Cassandra/Neo4j.

### 7.1. Heartbeats and Graceful Shutdown

- Periodically renew the lease while still holding epoch and ownership.
- If renewal fails, stop taking new chunks and avoid emitting further side effects.
- `SIGTERM`: stop accepting work, finish in-flight items if time permits, checkpoint only ACKed effects, and close sessions.
- `SIGKILL`/kernel crash: no shutdown hook runs, so recovery relies strictly on previously persisted durable state.
- Lease expiration lets another worker reclaim ownership, yet never proves prior in-flight writes rolled back.

## 8. Chunking and Contiguous Prefixes Under Concurrency

Checkpointing can occur per item, per subchunk (20 records), or per page (500 records). Coarser granularity means fewer checkpoint writes yet larger replays after crashes.

**Batch size does not equal atomicity:** MongoDB `bulkWrite`, Redis pipelining, Cassandra `BATCH`, and multiple Cypher statements have distinct partial-failure semantics. When a batch returns per-item errors, never mark all items succeeded just because a response arrived.

### 8.1. Never Skip Gaps When Concurrency Exceeds One

```text
E451 DONE
E452 DONE
E453 PENDING
E454 DONE
E455 DONE

Safe checkpoint: E452
Unsafe checkpoint: E455
```

Saving E455 would skip E453 on restart. Advance only the **contiguous completed prefix**, or shard the source into partitions with separate owners/checkpoints. You can store a bitmap/receipts for out-of-order completions to trim replays, never the highest key finished by the fastest thread.

### 8.2. Choosing Batch Size Empirically

Bound by:
- Driver page size and request/response bytes.
- Transaction timeout/row budgets.
- In-flight requests, connection pool, and heap/GC.
- Ability to identify failed items.
- Replay cost upon crash.
- Throttling rates, timeouts, and p95/p99 latency.

A 100,000-item batch can trigger timeouts, obscure committed items, and waste round trips on retries. Raising size is not the only path to higher throughput.

## 9. Standard Processing Loop: Fetch → Apply → Confirm → Checkpoint

```mermaid
flowchart TD
    A[Claim lease + validate manifest] --> B[Read lastCompleted and upperBound]
    B --> C[Fetch bounded page]
    C --> D{Has records?}
    D -->|No| E{Source completeness verified?}
    E -->|Yes| F[CAS mark COMPLETED]
    E -->|No| G[Pause and reconcile]
    D -->|Yes| H[Validate tenant, order, bounds]
    H --> I[Apply idempotent sink effect]
    I --> J{Durable ACK or receipt?}
    J -->|No| K[Bounded retry or pause]
    J -->|Yes| L[CAS checkpoint contiguous prefix]
    L --> M{Still owns lease?}
    M -->|Yes| C
    M -->|No| G
```

If the sink is a durable queue, `ACK enqueue` suffices only when the job is defined as **handing off to that queue**; it does not prove downstream consumers completed.

### 9.1. Handling Partial Failures and Poison Records

- **Retryable:** timeouts, connection resets, throttling; retry with backoff, jitter, and deadlines.
- **Invalid/poison:** malformed schemas or unfixable rule violations; emit a durable DLQ/audit record and pause the partition, or skip **only when business policy permits**.
- **Unknown effect:** ACK lost after sending write; reconcile/enforce idempotency before retrying.
- **Authorization/permanent:** fix config/IAM/permissions or data; never retry endlessly.

When a sink reports mixed successes and failures, advance the checkpoint only up to the last key of the **gap-free prefix**. Never use fetched/submitted record counts or progress bars as checkpoints. For skippable poison items, store a durable skip receipt with reason and version for auditability.

## 10. Java 17: A Resumable Per-Item Checkpointing Worker

The following pattern decouples source, sink, and checkpoints via interfaces without tying to one SDK. It assumes inputs belong to an **immutable manifest**, have a stable upper bound, and each event has a unique sort key.

```java
import java.time.Instant;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

record EventKey(Instant createdAt, String eventId)
        implements Comparable<EventKey> {
    @Override
    public int compareTo(EventKey other) {
        int byTime = createdAt.compareTo(other.createdAt);
        return byTime != 0
            ? byTime
            : eventId.compareTo(other.eventId);
    }
}

record SourceEvent(
    String tenantId,
    EventKey key,
    long sourceVersion,
    String payload
) {}

record JobScope(
    String jobId,
    String tenantId,
    String manifestId,
    int pipelineVersion
) {}

record JobCheckpoint(
    String jobId,
    String tenantId,
    String manifestId,
    int pipelineVersion,
    String ownerId,
    long leaseEpoch,
    long checkpointVersion,
    EventKey lastCompleted,
    EventKey upperBound
) {}

interface BatchSource {
    // Returns sorted rows in (exclusive, upperInclusive].
    // A fixed input manifest and stable index are prerequisites.
    List<SourceEvent> fetch(
        JobScope scope,
        EventKey exclusive,
        EventKey upperInclusive,
        int maxItems
    );

    boolean coverageVerified(JobScope scope);
}

interface IdempotentSink {
    // Return only after the target effect is durably accepted
    // according to the declared sink contract.
    void apply(
        String operationId,
        SourceEvent event,
        long fencingEpoch
    );
}

interface DurableCheckpointRepository {
    JobCheckpoint claim(
        JobScope scope,
        String workerId
    );

    JobCheckpoint renew(JobCheckpoint current);

    // Atomic CAS: owner, epoch, version, validity, monotonic key.
    // Throws if ownership is stale or the write cannot be verified.
    JobCheckpoint advance(
        JobCheckpoint current,
        EventKey nextCompleted
    );

    void markCompleted(JobCheckpoint current);
}

final class ResumableBatchWorker {
    private static final int PAGE_SIZE = 100;

    private final BatchSource source;
    private final IdempotentSink sink;
    private final DurableCheckpointRepository checkpoints;
    private final AtomicBoolean stopping = new AtomicBoolean();

    ResumableBatchWorker(
        BatchSource source,
        IdempotentSink sink,
        DurableCheckpointRepository checkpoints
    ) {
        this.source = source;
        this.sink = sink;
        this.checkpoints = checkpoints;
    }

    void requestStop() {
        stopping.set(true);
    }

    void run(JobScope scope, String workerId) {
        JobCheckpoint cp = checkpoints.claim(scope, workerId);
        requireCompatible(scope, cp);

        while (!stopping.get()
                && !Thread.currentThread().isInterrupted()) {

            cp = checkpoints.renew(cp);

            List<SourceEvent> page = source.fetch(
                scope, cp.lastCompleted(),
                cp.upperBound(), PAGE_SIZE
            );

            if (page.size() > PAGE_SIZE) {
                throw new IllegalStateException(
                    "Source exceeded page budget");
            }

            if (page.isEmpty()) {
                if (!source.coverageVerified(scope)) {
                    throw new IllegalStateException(
                        "Input manifest not verified");
                }
                checkpoints.markCompleted(cp);
                return;
            }

            EventKey previous = cp.lastCompleted();
            for (SourceEvent event : page) {
                if (stopping.get()
                    || Thread.currentThread().isInterrupted()) {
                    return;
                }

                if (!scope.tenantId().equals(event.tenantId())) {
                    throw new SecurityException(
                        "Cross-tenant source event");
                }

                EventKey key = event.key();
                if ((previous != null
                        && key.compareTo(previous) <= 0)
                    || key.compareTo(cp.upperBound()) > 0) {
                    throw new IllegalStateException(
                        "Source ordering or bound violated");
                }

                cp = checkpoints.renew(cp);

                String operationId =
                    scope.jobId() + ":" +
                    scope.manifestId() + ":" +
                    key.eventId() + ":" +
                    event.sourceVersion();

                sink.apply(
                    operationId, event, cp.leaseEpoch()
                );

                cp = checkpoints.advance(cp, key);
                previous = key;
            }
        }
    }

    private static void requireCompatible(
        JobScope scope, JobCheckpoint cp
    ) {
        if (!scope.jobId().equals(cp.jobId())
            || !scope.tenantId().equals(cp.tenantId())
            || !scope.manifestId().equals(cp.manifestId())
            || scope.pipelineVersion() != cp.pipelineVersion()
            || cp.upperBound() == null
            || (cp.lastCompleted() != null
                && cp.lastCompleted().compareTo(cp.upperBound()) > 0)) {
            throw new IllegalStateException(
                "Checkpoint belongs to another job definition");
        }
    }
}
```

**What this code guarantees at the interface boundary:** never advances before `sink.apply`; detects tenant/ordering violations; CAS-updates checkpoints; stops safely between items; marks complete on empty pages only if the source verified the input manifest.

**What the code does not guarantee on its own:** interfaces need truly durable/atomic implementations; `coverageVerified` requires real proof the source closed rather than returning `true` from a config flag; `renew` needs reliable lease semantics; the sink must be idempotent and block stale writes; driver timeouts, backoff, retry budgets, and resource lifecycles belong in the adapters.

### 10.1. Why Checkpoint Per Item in This Example?

Even with `PAGE_SIZE=100`, `Source.fetch` does not imply 100 atomic writes. Advancing the checkpoint per item limits replay to roughly the uncheckpointed effect right before a crash. If checkpoint writes are too expensive, switch to subchunk commits while verifying **the entire subchunk** before jumping to its last key, even under partial failure.

### 10.2. Errors in `advance` Must Halt Progress

`checkpoints.advance` may throw `CAS conflict`, lease expired, or timeout after the DB already saved. Never catch the exception and keep sending more events with a guessed checkpoint version. Re-read the checkpoint from the durable store and reclaim valid ownership/epoch, or let the orchestrator restart the job per recovery policy.

### 10.3. Graceful Shutdown Does Not Rely Only on Loop Boundaries

`requestStop()` stops picking up new items between pages, yet does not replace configuring:
- HTTP/DB client timeouts so the sink never blocks indefinitely.
- Lease heartbeats for long operations.
- Session/transaction cleanup on exceptions.
- Container graceful shutdown deadlines.
- Replay/idempotency when processes get killed without running cleanup.

## 11. MongoDB: Indexed Keyset Queries and Checkpoint CAS

Assume a source collection with immutable documents containing:
- `tenantId` string.
- `manifestId` string identifying the closed input set.
- Immutable `createdAt` BSON date.
- `eventId` string unique within the set with consistent collation.

Matching index:

```javascript
db.shipment_events.createIndex({
  tenantId: 1,
  manifestId: 1,
  createdAt: 1,
  eventId: 1
});
```

Subsequent queries compare the **key pair**, not timestamp alone:

```javascript
db.shipment_events.find({
  tenantId: "SHOP-A",
  manifestId: "manifest-2026-11",
  $and: [
    {
      $or: [
        { createdAt: { $gt: ISODate("2026-11-29T09:10:00Z") } },
        {
          createdAt: ISODate("2026-11-29T09:10:00Z"),
          eventId: { $gt: "E450" }
        }
      ]
    },
    {
      $or: [
        { createdAt: { $lt: ISODate("2026-11-29T12:00:00Z") } },
        {
          createdAt: ISODate("2026-11-29T12:00:00Z"),
          eventId: { $lte: "E900" }
        }
      ]
    }
  ]
}).sort({ createdAt: 1, eventId: 1 }).limit(100);
```

For the first page without `lastCompleted`, omit the lower-bound predicate instead of faking a `0` timestamp if older data might exist. When multiple records share a timestamp, the `eventId` tie-breaker prevents skipping items at page boundaries.

### 11.1. Java MongoDB Synchronous Driver Building the Keyset Filter

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;

final class MongoKeysetSource {
    private final MongoCollection<Document> events;

    MongoKeysetSource(MongoCollection<Document> events) {
        this.events = events;
    }

    List<Document> nextPage(
        String tenantId,
        String manifestId,
        EventKey exclusive,
        EventKey upper,
        int maxItems
    ) {
        if (maxItems < 1 || maxItems > 500) {
            throw new IllegalArgumentException(
                "maxItems outside 1..500");
        }

        List<Bson> conditions = new ArrayList<>();
        conditions.add(Filters.eq("tenantId", tenantId));
        conditions.add(Filters.eq("manifestId", manifestId));

        if (exclusive != null) {
            Date lower = Date.from(exclusive.createdAt());
            conditions.add(Filters.or(
                Filters.gt("createdAt", lower),
                Filters.and(
                    Filters.eq("createdAt", lower),
                    Filters.gt("eventId", exclusive.eventId())
                )
            ));
        }

        Date upperTime = Date.from(upper.createdAt());
        conditions.add(Filters.or(
            Filters.lt("createdAt", upperTime),
            Filters.and(
                Filters.eq("createdAt", upperTime),
                Filters.lte("eventId", upper.eventId())
            )
        ));

        return events.find(Filters.and(conditions))
            .sort(Sorts.ascending("createdAt", "eventId"))
            .limit(maxItems)
            .into(new ArrayList<>());
    }
}
```

Here `EventKey` is defined in Section 10. MongoDB stores `Date` at millisecond precision; align source timestamp precision with Java `Instant` without inconsistent rounding. Ensure `eventId` collation matches Java's comparator; custom collations can sort strings differently from Java. Never use `Date` as a unique ID when multiple events share the same millisecond.

### 11.2. MongoDB Checkpoint CAS and Durability

A checkpoint update filtering on `_id`, `ownerId`, `leaseEpoch`, `checkpointVersion`, and lease expiry—combined with `$set:lastCompleted` and `$inc:checkpointVersion`—must verify `matchedCount=1`. Use write and read concerns matching failover durability requirements; if an ACK is lost, re-read state before deciding to retry.

**Do not rely blindly on write concern:** primary failovers or timeouts can still leave outcomes uncertain. Use checkpoint versions and sink idempotency to recover rather than advancing optimistically.

### 11.3. Using MongoDB `bulkWrite` in a Replayable Way

```javascript
// Idea: use a deterministic ID, never a random ID generated on retry:
{
  updateOne: {
    filter: { _id: "job-123:E450", sourceVersion: 5 },
    update: { $set: { status: "PROCESSED" } },
    upsert: true
  }
}
```

An `upsert` keyed by deterministic ID/`sourceVersion` reconciles cleanly. Yet if a unique key covers only event ID and a newer version already exists at the target, replaying an older version must be blocked by version/conditional logic. When an unordered bulk hits partial errors, collect per-item outcomes and checkpoint **only the completed prefix**, never relying on aggregate matched/modified counts.

## 12. MongoDB Change Streams: Save the Resume Token After the Effect Completes

A **change-stream** batch differs from a document scan. MongoDB change streams emit events carrying an opaque `resume token`. Streams can reopen via `resumeAfter` or `startAfter` when conditions hold.

```text
change event E450 with resume token T450
 -> apply sink idempotently
 -> durable ACK
 -> persist T450 as lastAppliedToken
 -> next startup watch().resumeAfter(T450)
```

Key points:
- `resumeAfter` resumes **after** the event matching the token. Persisting the token before processing E450 skips E450 on crash.
- `startAfter` can resume after an `invalidate` event under MongoDB-supported conditions; `resumeAfter` cannot be used after `invalidate`.
- Tokens only work while the **oplog retains enough history** to reposition; pausing too long triggers `ChangeStreamHistoryLost` or similar errors.
- Keep the **same pipeline/options and namespace semantics**; altering filters can prevent the token from matching as expected.
- Resume tokens are not sequence numbers to decode and add 1 to; treat them as opaque.
- The driver may automatically retry/resume certain errors; the durable business checkpoint remains the **processed** token, not the token just fetched prior to sink success.

If a token expires, never "resume from now" and claim zero events were lost. Backfill/reconcile from a durable source/fresh snapshot, flag the gap, and handle per SLA.

### 12.1. Combining Initial Snapshot with Tailing Without Gaps

Initializing a projection typically requires:
1. Pinning the source change-stream position/cutover boundary under a safe protocol.
2. Scanning the snapshot or manifest of existing data.
3. Applying changes from that boundary idempotently by key/version.
4. Checking gap/lag and publishing the projection-ready watermark.

Never assume "scan first, then open `watch()`" because writes occurring between the two steps are lost. Correctness requires a proven cutover/snapshot protocol or accepted reconciliation.

## 13. Redis `SCAN`: Cursor Aids Iteration Yet Guarantees No Snapshot

Redis `SCAN` is a cursor-based command for iterating keys; `HSCAN`/`SSCAN`/`ZSCAN` share the same principles.

```text
SCAN 0 MATCH tracking:* COUNT 100
 -> cursor 301, returnedKeys=[...]
SCAN 301 MATCH tracking:* COUNT 100
 -> cursor 791, returnedKeys=[...]
...
SCAN 0 (cursor returned as 0) -> full iteration ended
```

Critical warnings:
- The cursor may return **the same key multiple times**: sinks/processors must be idempotent.
- A call may return **0 keys even while the cursor is non-zero**.
- `COUNT` is a hint, not a guarantee of returning `COUNT` items.
- When the keyspace mutates, keys added/deleted during iteration may or may not appear per contract; this is **not a snapshot**.
- A Redis cursor carries no sink business-success state; saving the new cursor right after `SCAN` before finishing all returned keys risks skipping keys on restart.

If you need "export all keys existing at one point in time," design a **snapshot/manifest** or persist key IDs to a durable set beforehand; `SCAN` over a mutating keyspace cannot prove absolute completeness.

### 13.1. Save the Cursor Only After Fully Processing the Response Batch

If `SCAN cursor=301` returns 200 keys and `nextCursor=791`, checkpoint `791` only after **all 200 keys are safely processed** or durably handed off to a queue with receipts. On crash after 199 keys, keep cursor 301 to rerun the batch and deduplicate the 199 already done.

Never treat a `SCAN` cursor as an eternal snapshot checkpoint; state loses validity across major keyspace changes or lifecycle events.

## 14. Redis Streams: Consumer Groups, Pending Entries, and Reclaiming

Unlike `SCAN`, Redis Streams provide stream IDs and consumer groups with a `pending entries list (PEL)` for messages delivered yet not `XACK`ed.

One processing cycle:

```text
XREADGROUP GROUP export-group worker-A
  COUNT 100 STREAMS shipment-events >

Process message ID 1700000000000-0
  -> write idempotent sink effect
  -> receive durable ACK
  -> XACK shipment-events export-group 1700000000000-0
```

If worker A crashes before `XACK`, the message stays pending (unless stream trimming/deletion or policy removes it). Worker B can inspect pending entries via `XPENDING` and reclaim idle messages via `XAUTOCLAIM` per version/policy rules, instead of only reading new messages with `>`.

### 14.1. `XACK` Is Also a Commit Barrier

- **ACK before sink:** crashing after ACK prevents other workers from reclaiming the message → risk of data loss.
- **Sink before ACK:** crashing leaves the message pending, so a new worker reclaims it → may reprocess; requires idempotency.
- ACK timeout: inspect PEL/stream state rather than assuming the command succeeded or failed.

Never conflate "message delivered from Redis" with "effect committed in MongoDB/Neo4j." Receiving a message is not enough to `XACK`.

### 14.2. Retention and Trimming Can Break Recovery

If a stream is `XTRIM`med or `DEL`eted too early, a pending ID may lose its payload for replay. Define:
- Max processing delay.
- Stream retention longer than max lag/retry/recovery.
- PEL reclaim policy, idle threshold, and owner naming.
- Audited DLQ/dead-letter handling when payloads go missing.
- Idempotency TTL exceeding the maximum message replay window.

`XREADGROUP ... >` fetches messages **never yet delivered** to the group, never reclaiming pending entries from dead workers. A consumer group needs flows for both **new** and **stale pending** entries plus sink checkpoints/receipts.

## 15. Cassandra: Paging State Differs from Business Checkpoints

The Apache Cassandra Java Driver supports:
- Synchronous `ResultSet`, automatically fetching the next page as the iterator needs rows.
- Asynchronous `AsyncResultSet` with `currentPage()`/`hasMorePages()`/`fetchNextPage()`.
- `PagingState` to resume the same statement when processing spans pauses.

**Critical contract:** paging state must be used with the **exact same query string and parameters**. It is an opaque driver/protocol token, not a business ID. Safe paging-state wrappers detect mismatches early; never edit bytes or reuse a token across tenants/partitions.

### 15.1. Paging State Usually Points to the **Next Page**

For a 100-row query page:

```text
Fetch page P1: E001..E100
Driver exposes next-page pagingState = PS2

Process E001..E075
CRASH

If persisted PS2 already: resume from E101 -> E076..E100 are LOST.
```

Therefore **never checkpoint the next page's paging state before finishing the entire current page**. To checkpoint mid-page, store the **last processed business key** or per-row receipts; on resume, re-read from the start of the page and replay idempotently.

`getAvailableWithoutFetching()` and `getExecutionInfo().getSafePagingState()` in the synchronous driver help isolate the current page and next-page token. Fully consume the page before checkpointing the next token. With `AsyncResultSet.currentPage()`, fetch the next page only after finishing processing per your chosen semantics.

### 15.2. Partition + Clustering-Key Queries Can Be More Stable Than Opaque Paging State

Suppose a partition holds finalized events with a unique, immutable `seq_no`:

```sql
CREATE TABLE event_history_by_shipment (
    tenant_id text,
    shipment_id text,
    seq_no bigint,
    event_id text,
    payload text,
    PRIMARY KEY ((tenant_id, shipment_id), seq_no)
) WITH CLUSTERING ORDER BY (seq_no ASC);
```

A job for a specific shipment can read:

```sql
SELECT seq_no, event_id, payload
FROM event_history_by_shipment
WHERE tenant_id = ?
  AND shipment_id = ?
  AND seq_no > ?
  AND seq_no <= ?
ORDER BY seq_no ASC
LIMIT ?;
```

`lastCompletedSeq` is a far more verifiable business checkpoint than opaque paging state, **provided** all assigned `seq_no` values belong to a fixed input set in matching order. Never assume increasing sequence numbers equal commit order if sequence allocation and event writes happen separately; gaps can appear from uncommitted writes or late arrivals.

### 15.3. Paging State Does Not Create a Snapshot

A paged Cassandra query does not prevent the table from mutating between requests. Tombstones, TTLs, new writes, and consistency levels affect results. Moreover, an oversized partition makes paging and reprocessing expensive even when the driver tracks state. Require:
- Source read models partitioned around access patterns.
- TTL/retention longer than the recovery window.
- Consistency level matching data requirements.
- No reckless cluster scans with `ALLOW FILTERING` or full-table scans in critical batches.
- Keyset/manifests or reconciliation when exact input membership is required.

### 15.4. Scanning Multiple Partitions Requires Separate Checkpoints

Cassandra optimizes queries by partition key. If a job must process all shipments for a tenant, generate/close a reliable **manifest of shipment IDs/partition ranges** and maintain a separate checkpoint per partition—never run a keyspace-wide query relying on a single `pagingState` as business position.

Token-range scans used for some backup/migration workflows need dedicated APIs; Cassandra tokens do not represent business event order, and topology changes complicate them. Test on realistic datasets/drivers instead of treating one small sample partition as representative of the cluster.

## 16. Neo4j: Resume by Node Key, Never Use Bookmarks as Page Cursors

Neo4j `Session` and `Result`/`ReactiveResult` are scoped to sessions/transactions. A streaming `Result` cursor **is not an object you can arbitrarily serialize** and reopen after process termination.

For an immutable export node collection, use a keyset:

```cypher
CREATE CONSTRAINT export_event_key IF NOT EXISTS
FOR (e:ExportEvent)
REQUIRE (e.tenantId, e.eventId) IS UNIQUE;
```

```cypher
MATCH (e:ExportEvent {
    tenantId: $tenantId,
    manifestId: $manifestId
})
WHERE e.eventId > $lastCompletedId
  AND e.eventId <= $upperBoundId
RETURN e.eventId AS eventId,
       e.payload AS payload
ORDER BY eventId ASC
LIMIT $pageSize;
```

This assumes `eventId` shares one collation/ordering and is immutable, and `manifestId` is closed. Handle the first page explicitly when `lastCompletedId` is absent—never pass `null` into the predicate hoping comparisons with `null` evaluate true.

### 16.1. Java Neo4j Driver: Session Per Unit, Map Inside Transaction

```java
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

final class Neo4jKeysetReader {
    private final Driver driver;
    private final String database;

    Neo4jKeysetReader(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    List<String> nextIds(
        String tenantId,
        String manifestId,
        String lastId,
        String upperId,
        int pageSize
    ) {
        if (lastId == null) {
            throw new IllegalArgumentException(
                "first-page query must be selected explicitly");
        }
        if (pageSize < 1 || pageSize > 1000) {
            throw new IllegalArgumentException("invalid page size");
        }

        String cypher = """
            MATCH (e:ExportEvent {
                tenantId: $tenantId,
                manifestId: $manifestId
            })
            WHERE e.eventId > $lastId
              AND e.eventId <= $upperId
            RETURN e.eventId AS eventId
            ORDER BY eventId ASC
            LIMIT $limit
            """;

        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {

            return session.executeRead(tx ->
                tx.run(
                    cypher,
                    Map.of(
                        "tenantId", tenantId,
                        "manifestId", manifestId,
                        "lastId", lastId,
                        "upperId", upperId,
                        "limit", pageSize
                    )
                ).list(record ->
                    record.get("eventId").asString()
                )
            );
        }
    }
}
```

This reads **one small page** and closes the session once mapped. With `executeRead`, the callback can retry on transient errors; keep it **read-only**, never emitting side effects to Redis or Cassandra inside the callback.

`Neo4j bookmarks` ensure causal visibility/read-your-writes in cluster setups; they **do not represent the last exported node**. Bookmarks do not replace business checkpoints and do not turn multiple pages into an immutable snapshot.

### 16.2. Never Paginate Path Enumeration Like Node Exports

A graph query like `MATCH p=(a)-[:NEXT_HOP*1..10]->(b) RETURN p SKIP ...` can explode in path counts and cycles. If the goal is exporting **nodes**, scan stable node IDs by manifest/index. If the goal is full paths, bound depth, ordering, allowed paths, duplicate policies, and dedicated budgets; a trailing `LIMIT` does not automatically bound traversal work.

A sink `MERGE` also requires matching constraints to avoid duplicate nodes/relationships; if `revision` is already newer, replaying an older record must not regress it.

## 17. Partitioned Jobs: Each Shard Needs Its Own Lease and Checkpoint

Large jobs can be partitioned:
- By tenant and manifested shipment IDs.
- By immutable key ranges.
- By closed business date buckets.
- By database-aligned source shards/ranges.

```text
job shipment-export-2026-11
  partition 00: keys A..D  -> worker 1, checkpoint K018
  partition 01: keys E..H  -> worker 2, checkpoint K120
  partition 02: keys I..N  -> worker 3, checkpoint K054
  partition 03: keys O..Z  -> pending
```

Each partition must have **non-overlapping ranges** per ordering/manifest, its own owner/`leaseEpoch`, `lastCompleted`, and state. One scalar job-level checkpoint **cannot** prove all partitions completed.

### 17.1. Job-Wide Completion Conditions

Mark `job=COMPLETED` only when:
1. All partitions in the input manifest are `COMPLETED`.
2. Zero partitions are `FAILED/PAUSED` or have unhandled poison items per policy.
3. Sink effects/receipts are fully confirmed, not merely `fetchedCount`.
4. Counts/checksums/versions reconcile within applicable bounds.
5. No unowned input ranges/gaps remain between boundaries.
6. With downstream projections, "written to queue" is never confused with "reached end of pipeline."

`processedCount=1000000` can be skewed by duplicates; verify manifest keys, distinct IDs, summaries, and invariants rather than summing counters alone.

### 17.2. Parallel Completion Barrier

When a partition runs 8 concurrent tasks, `lastKey` can advance only along the **completed ordered prefix**. A partition coordinator can track a bitmap of completed keys beyond a gap; once E453 finishes, it immediately advances past E455 if the corresponding receipts are durable. Avoid growing an unbounded completion bitmap in RAM if one item stalls long-term while later tasks keep running.

## 18. Retries, DLQs, and Resumable Failures

| Error | Effect known? | Response |
| --- | --- | --- |
| Disconnect before sending command | Unsent, if driver confirms | Bounded retry |
| Timeout after sending write | **Unknown** | Same operation ID + receipt/reconciliation |
| Source read timeout | No reliable page | Re-fetch from `lastCompleted` |
| Sink validation error | Failed schema | Quarantine/DLQ; pause or skip with audit |
| MongoDB duplicate key | Effect may already exist | Compare payload/version/receipt; never treat all duplicates as success |
| Redis `XACK` timeout | ACK unknown | Inspect pending/claim state; sink remains idempotent |
| Cassandra write timeout | May have partially applied | Never blindly retry non-idempotent counters |
| Neo4j managed tx retry | Callback may re-run | Keep non-idempotent external effects out of callback |
| Lease CAS conflict | Worker lost ownership | Stop and let the new owner proceed |
| Checkpoint parse/version mismatch | Position untrusted | Stop, migrate/reconcile |
| Paging token expired/incompatible | Cannot resume by token | Fall back to business key/manifest with safe replay |
| Snapshot/manifest data TTL-deleted | Real data gap | Restore source, open incident, never mark complete |
| Target partial success | Only a subset ACKed | Idempotent replay; advance prefix only |
| Permission error | Unauthorized | Fix auth/ACL; never fall back to privileged accounts |

### 18.1. Retries Need an End-to-End Budget

If every item retries 10 times in a 500-item chunk, batch duration can exceed leases/HTTP deadlines. Apply:
- Exponential backoff and jitter.
- Max attempts / max elapsed time.
- Circuit breakers/bulkheads when backends saturate.
- Dead-lettering or pausing on prolonged errors.
- Logging error codes and correlation IDs with PII redaction.
- Renewing leases properly during backoff periods.

Never set `maxRetries=∞` just because a job runs for days. A job wedged on E453 while source TTL slowly deletes data is **a data incident**, not normal progress.

## 19. Recovering from Corrupted Tokens, Lost Checkpoints, or Pipeline Changes

### 19.1. Invalid Tokens

- MongoDB change-stream resume token too old: check oplog/history and run backfill/reconciliation.
- Cassandra paging state from a different query: error or untrusted result; fetch a same-statement safe token or fall back to keyset.
- Redis `SCAN` cursor over a mutating keyspace: proves no snapshot; rerun/dedupe or use an input manifest.
- Neo4j driver result after session close: cannot serialize and reopen; query by business key.

**Never** ignore errors and set `COMPLETED`. Expose `NEEDS_REBUILD/NEEDS_RECONCILIATION` for operators.

### 19.2. Pipeline/Schema Version Changes

A running batch uses `mapperVersion=3` while a new deployment rolls out mapper v4. Continuing the same job could leave half the target in v3 and half in v4. Strategies:
1. Pin the running job to v3 implementation/version until finished.
2. Pause, then run an audited migration/rebuild with checkpoint compatibility tests.
3. Launch a new v4 job on a fresh manifest writing to a new namespace, cutting over after reconciliation.
4. Dual-write/versioned read models if business rules accept it.

Never bump `pipelineVersion` on an old checkpoint just to silence the error.

### 19.3. Complete Loss of Checkpoints

If the checkpoint is lost while the sink retains idempotency receipts, rebuild progress via:
- Source manifest, bounded rescanning/reprocessing with deduplication.
- Sink receipts by `operationId` to verify the completed prefix.
- Cross-checking counts/digests and source watermarks.
- A verified checkpoint backup with valid version/epoch.

If both source history and receipts are gone, **you cannot guarantee zero data loss or zero duplicates**. Report the limitation, open an incident, and determine recovery per RPO/RTO.

## 20. Operations: Track Real Progress, Not Just Rows Read

| Metric | Question |
| --- | --- |
| `source_records_fetched_total` | How many records were read? |
| `sink_effects_acked_total` | How many effects were durably confirmed? |
| `checkpoint_commits_total` | How many progress commits succeeded? |
| `checkpoint_lag_seconds/keys` | How far remains to the job boundary? |
| `replayed_records_total` | How many events replayed after restarts? |
| `idempotency_conflicts_total` | How many operations were detected as duplicates? |
| `checkpoint_cas_conflicts_total` | Are there owner/lease/version races? |
| `lease_renewal_failures_total` | Are workers losing ownership? |
| `inflight_items/chunks` | Is uncheckpointed work piling up? |
| `dead_letter_records_total` | Are poison records awaiting attention? |
| `source_retention_headroom` | Will source data expire before the job catches up? |
| `job_restart_count` | How often do crashes/failovers occur? |
| `sink_latency_p95/p99` | How slow is the target getting? |
| `source_query_duration_p95/p99` | Do page/read patterns fit indexes/partitions? |
| `job_partitions_completed/total` | How much of the whole job actually finished? |
| `reconciliation_mismatches` | Are there count/checksum/projection version mismatches? |

A progress bar should distinguish `fetched`, `applied`, `checkpointed`, `verified`, and `published`. Showing 99% based on fetch count misleads operators when the sink has been failing for hours.

### 20.1. Log by Operation/Correlation Without Exposing Sensitive Data

Log `jobId`, `partitionId`, epoch, checkpoint version, error code, elapsed time, and correlation IDs per policy. Never log raw payloads, credentials, tokens (Mongo change stream, Cassandra paging state, Redis sessions), or arbitrary PII. Exposed checkpoint tokens can grant unauthorized read positions; encrypt and restrict access.

### 20.2. Post-Crash Recovery Runbook

1. Identify which job/partition is `RUNNING`/`STALE` and its last owner/epoch.
2. Verify whether the lease expired or the old worker is still valid.
3. Claim a new epoch via CAS without overwriting an active runner.
4. Validate checkpoint schema, query fingerprint, manifest, and upper bound.
5. Verify source data/stream history is still intact.
6. Resume reading after **`lastCompleted`**, never after `lastFetched`.
7. Idempotently replay effects within the crash window.
8. Monitor CAS conflicts, source gaps, partial sink errors, and DLQ.
9. Reconcile before marking partition/job completed.
10. Close the incident with input/output/retention evidence and remediation items.

A good runbook also covers **unresumable cases** where input expired, tokens invalidated, or schemas changed; there the fix is backfill/rebuild rather than hitting "resume" endlessly.

## 21. Fault-Injection Matrix: Test Crashes Between Steps

Tests require **intentional stop points** inside the worker/adapter, a fixed source, and a receipt-tracking sink. Run in test environments—never kill production databases to verify known protocol behavior.

| ID | Scenario | Outcome to verify |
| --- | --- | --- |
| C01 | Kill before fetching E450 | Resumes from old `lastCompleted`, E450 not lost |
| C02 | Kill after fetch, before sink | Does not advance; re-reads E450 |
| C03 | **Kill after sink commit, before checkpoint** | E450 replays; target holds one logical effect |
| C04 | Kill after checkpoint ACK | Resumes after E450 without reprocessing |
| C05 | Sink commits yet response lost | Retries same `operationId` or reconciles; no double effect |
| C06 | Checkpoint update commits yet ACK lost | Reads back checkpoint version/epoch rather than guessing |
| C07 | Worker A stalls past lease | Worker B claims new epoch |
| C08 | A wakes and writes backward checkpoint | CAS/fencing rejects it |
| C09 | A sends sink effect after losing lease | Sink idempotency/version guard blocks stale overwrite |
| C10 | Graceful shutdown mid-page | Only ACKed rows are checkpointed |
| C11 | `SIGKILL`, no shutdown hook runs | Recovers from durable checkpoint |
| C12 | Checkpoint tracks only `lastFetched` | Test catches skip risk (do not use as `lastCompleted`) |
| C13 | Two events share `createdAt` | Keyset tie-breaker `eventId` skips neither |
| C14 | New event with older `eventTime` arrives later | Reconciliation/manifest catches it; no false snapshot claim |
| C15 | Sort key mutates mid-job | Job fails invariant or snapshot stays fixed |
| C16 | Source deletes item before processing | Coverage mismatch; no false completion |
| C17 | Offset pagination during inserts/deletes | Test shows repeats/skips; prefer keyset |
| C18 | `UpperBound` alters during resume | Query fingerprint/job definition check blocks |
| C19 | `ManifestId` changes | Old checkpoint refused on new input set |
| C20 | Worker v4 reads checkpoint schema v3 | Verified migration or rejection |
| C21 | Partial bulk: E451,E452 ACK; E453 fail; E454 ACK | Checkpoint at most E452 |
| C22 | Parallel completions arrive out of order | Only contiguous prefix advances |
| C23 | Unparseable poison event | Durable DLQ/audit; pause or skip per policy |
| C24 | DLQ write timeout | Do not treat poison as handled without receipt |
| C25 | Source read timeout | Re-fetch after `lastCompleted`; never skip page |
| C26 | Redis `SCAN` returns duplicate key | Sink idempotent; no double side effect |
| C27 | Redis `SCAN` returns 0 keys with non-zero cursor | Continues iteration |
| C28 | Redis `SCAN` over mutating keyspace | Makes no snapshot claim |
| C29 | Redis Streams ACK before sink then crash | Test exposes message loss; forbidden by design |
| C30 | Redis Streams sink succeeds, crash before `XACK` | PEL/reclaim reprocesses safely |
| C31 | Dead consumer leaves pending messages | `XPENDING`/`XAUTOCLAIM` recovers cleanly |
| C32 | `XREADGROUP` reads only `>` after crash | Must not abandon pending entries |
| C33 | Stream trimmed before replay | Detects missing payload; alerts retention gap |
| C34 | Valid Mongo change-stream token | `resumeAfter` neither drops nor duplicates unprocessed event |
| C35 | Token from different pipeline | Reject/migrate; never reuse arbitrarily |
| C36 | Mongo change-stream history lost | Rebuild/backfill; never silently resume from now |
| C37 | `Invalidate` event | Evaluates `startAfter` within supported bounds |
| C38 | Snapshot scan then stream opened too late | Test catches race/missed event; use safe cutover |
| C39 | Cassandra paging state saved mid-page | Does not drop remaining rows in page |
| C40 | Cassandra paging state from wrong query/params | Safe wrapper detects mismatch |
| C41 | Cassandra TTL/tombstones between pages | Makes no false snapshot/coverage claim |
| C42 | Scanning multiple Cassandra partitions | Separate checkpoint/owner per partition |
| C43 | Neo4j result after session closed | Never serialize live cursor as checkpoint |
| C44 | Neo4j bookmark confused with `lastKey` | Separates causal visibility from job progress |
| C45 | Deep Neo4j `SKIP` on mutating graph | Keyset/manifest avoids skips/duplicates |
| C46 | Neo4j managed read callback retries | No duplicate external side effects |
| C47 | Target Redis `INCR` re-executed | Test detects double increment; swap for idempotent effect |
| C48 | Sink version 8 written; replay version 7 | Conditional update blocks backward write |
| C49 | Input manifest has unowned partition | Job cannot reach `COMPLETED` |
| C50 | `FetchedCount` = expected yet sink ACKs missing | Never complete solely on fetched count |
| C51 | Idempotency receipt TTL shorter than replay window | Detects double-effect risk; extend retention |
| C52 | Worker fails to renew lease during long retry backoff | Loses ownership and stops safely |
| C53 | Sustained throttling | Retries apply jitter/budget; no retry storm |
| C54 | Checkpoint store failover drops acknowledged write | Durability/RPO test and reconciliation |
| C55 | Restore from older checkpoint backup | Idempotent replay; newer data version not overwritten |
| C56 | Tenant A accesses tenant B's checkpoint/cursor | Scope/ACL blocks cross-tenant access |
| C57 | Tampered `QueryFingerprint` | Integrity check blocks resuming different query |
| C58 | Logs contain raw resume tokens/PII | Logging policy redacts sensitive data |
| C59 | Partition completed while downstream projection lags | Separate watermarks; do not publish prematurely |
| C60 | Schema mapper changes mid-deployment | Pin version/migrate/rebuild; never resume halfway |

### 21.1. Unit Test Verifying Ordering on Matching Timestamps

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

final class EventKeyTest {
    @Test
    void distinguishesEventsAtSameTimestamp() {
        Instant time =
            Instant.parse("2026-11-29T09:10:00Z");

        EventKey first = new EventKey(time, "E450");
        EventKey second = new EventKey(time, "E451");

        assertTrue(first.compareTo(second) < 0);
        assertTrue(second.compareTo(first) > 0);
    }
}
```

This tests only the **Java comparator**, not whether MongoDB collation or Cassandra clustering sorts identically. Integration tests with real data and schemas are still required.

### 21.2. Small-Model Unit Test for an Idempotent Sink

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

final class ReplayEffectTest {
    @Test
    void replayAfterCommitBeforeCheckpointHasOneEffect() {
        Map<String, String> sinkState = new HashMap<>();

        String operationId =
            "export-november:manifest-2026-11:E450:v1";

        // The first sink call commits successfully.
        sinkState.putIfAbsent(operationId, "PROCESSED");

        // Crash before durable checkpoint; restart replays E450.
        sinkState.putIfAbsent(operationId, "PROCESSED");

        assertEquals(1, sinkState.size());
        assertEquals("PROCESSED", sinkState.get(operationId));
    }
}
```

This is a **logic model**, not proof that two replicas or two concurrent writers calling Java `putIfAbsent` form a database transaction. Real targets need unique constraints/conditional writes/transactions providing atomicity and durability.

### 21.3. Mandatory Integration Test Scenarios

A realistic recovery test suite should:
1. Generate 1,000 events in an immutable manifest, including matching timestamps and duplicate event IDs handled per policy.
2. Run the worker up to E450; inject a crash right **after sink ACK, before checkpoint write**.
3. Start a new worker with a fresh owner/epoch.
4. Measure replay count and verify 1,000 distinct operation IDs at the sink with zero missing/duplicates.
5. Use a failpoint to time out a checkpoint write after commit; re-read version with zero lost progress.
6. Wake the old worker after lease expiry to attempt an old effect/checkpoint write; verify the stale owner is blocked.
7. Trigger a partial bulk failure at E453 while E454 ACKs; verify progress never advances past E453.
8. Alter query fingerprint/manifest; verify the worker refuses to resume.
9. Shorten source retention so a token loses history; verify `NEEDS_REBUILD` triggers.
10. Reconcile counts/checksums and per-partition statuses before marking complete.

Never test only a mocked `CheckpointRepository`: test real servers for MongoDB write concern, Redis PEL reclaim, Cassandra paging state, and Neo4j session/transaction retries along actual production paths.

## 22. Capstone Lab: Building a Resumable Shipment-History Migration Batch

A logistics company wants to migrate historical data from MongoDB to an analytics store. A Java worker reads **1 million events** by tenant and key range; each event has `eventId`, `createdAt`, `sourceVersion`, and payload. Redis receives progress notifications, Cassandra stores partitioned scan history, and Neo4j receives relationship projections where business requires.

**Product requirements:**
- Job has `jobId`, `tenantId`, `pipelineVersion`, and an immutable input manifest.
- Each partition has `lastCompleted`, `upperBound`, lease, and durable CAS checkpoints.
- Max page size 500; configurable max concurrency of 8 workers/partition.
- An event must never create two logical effects at the target on replay.
- Enforces deadlines, jittered retries, and DLQ for bad records.
- Stopping/restarting never loses events or regresses versions.
- Marks completed only after all partitions verify with zero gaps.

### 22.1. Tasks

1. Draw timelines for crashes before fetch, after fetch, after sink ACK, and before/after checkpoint ACK.
2. Explain why checkpoint-before-sink risks losing events while checkpoint-after-sink allows safe replay when idempotent.
3. Choose an indexed `(createdAt,eventId)` key and define exactly when the input set becomes immutable.
4. Lock down an input manifest/snapshot or a gap-free backfill + change-stream cutover plan.
5. Design a YAML/JSON checkpoint containing job/partition/query fingerprint, `lastCompleted`, `upperBound`, `leaseEpoch`, and `checkpointVersion`.
6. Implement `claim`, `renew`, `advance`, and `markCompleted` via CAS with proper owner/epoch fields.
7. Write a Java `BatchSource` returning sorted pages while validating boundaries and tenants.
8. Write an `IdempotentSink` using deterministic `operationId` + version checks.
9. Test `SIGKILL` after sink ACK before checkpoint; verify effects do not duplicate.
10. Simulate losing the ACK of a checkpoint update; re-read state/epoch before retrying.
11. Let worker A expire its lease and worker B claim a new epoch; prove A cannot regress the checkpoint.
12. Create a partial batch where E453 fails while E454/E455 succeed; prove `lastCompleted` does not pass E452.
13. Inject an event carrying an older `eventTime` after the job scanned past that time; design reconciliation.
14. Compare MongoDB keyset against change-stream resume tokens and specify the window when history expires.
15. Iterate Redis `SCAN` with duplicate/empty pages; explain why the cursor proves no snapshot.
16. Use Redis Streams consumer groups and PEL reclaiming; ACK only after the effect succeeds.
17. Use Cassandra `AsyncResultSet` and paging state; demonstrate how saving the token early drops rows in the page.
18. Use Neo4j keyset pagination to export nodes with stable IDs, never using bookmarks as cursors.
19. Partition the 1-million-event job across shards, defining manifest source and completion criteria.
20. Add monitoring for checkpoint lag, replay count, ownership conflicts, dead-letters, and retention headroom.
21. Write at least 15 tests from matrix C01..C60, including 5 crash/fault-injection tests against real backends.
22. Prepare a runbook for when input history is TTL-deleted and direct resume is impossible.
23. Deploy a new mapper version mid-job; design pin/migrate/rebuild policies.
24. Propose idempotency receipt retention exceeding both retry/recovery lifecycles and source replay windows.

**Passing criteria:** fetched work is **never** treated as processed, target state verifies cleanly after replay, checkpoints advance monotonically under ownership/version checks, batches never skip holes, and `COMPLETED` is published only once the input range is verified.

## 23. Pre-Production Checklist for Resumable Batches

1. **Progress definition:** `lastCompleted` reflects ACKed effects, not `lastFetched`.
2. **Clear input set:** manifest/snapshot/high watermark plus invariants covering late inserts.
3. **Unique sort key:** includes tie-breaker, immutable after scanning begins.
4. **No deep `OFFSET` checkpoints:** prefer keyset or contract-aligned partition tokens.
5. **Durable checkpoint:** write concern/RPO/backup/restore/retention tested.
6. **Checkpoint metadata:** includes `jobId`, `partitionId`, tenant, `pipelineVersion`, `schemaVersion`, `queryFingerprint`.
7. **Upper bound present:** job has a termination boundary rather than chasing live writes forever.
8. **CAS/lease/fencing:** stale workers cannot regress checkpoints.
9. **Idempotent sink:** stable operation ID and version guards.
10. **Explicit unknown outcomes:** post-write timeouts are not treated as confirmed failures.
11. **Checkpoint after sink ACK:** never commit position without durable effect.
12. **Proper partial batching:** advance only along the contiguous completed prefix.
13. **Bounded retries:** backoff, jitter, deadlines, no retry storms.
14. **Explicit poison handling:** durable DLQ/receipts and approved skip policy.
15. **Never confuse batching with transactions:** Mongo bulk/Redis pipeline/Cassandra BATCH/Neo4j writes have distinct semantics.
16. **Source retention headroom:** unprocessed tokens/chunks do not expire before recovery.
17. **MongoDB keyset:** compound index, stable keys, and matching collation.
18. **MongoDB change streams:** token saved post-ACK, identical pipeline, oplog retains history.
19. **Redis `SCAN`:** tolerates duplicate and empty pages; never treated as a snapshot.
20. **Redis Streams:** `XACK` post-effect, pending reclaim, and adequate retention.
21. **Cassandra paging:** checkpoint next-page token only after completing the current page.
22. **Cassandra partition model:** large batches follow manifests and per-partition checkpoints.
23. **Neo4j:** bookmarks are not business cursors; sessions/resources close cleanly.
24. **Non-overlapping shards:** manifest and owner per slice.
25. **Verified completion:** reconciled beyond `fetchedCount` or progress bars.
26. **Shutdown and crash tested:** graceful `SIGTERM` and hookless `SIGKILL`.
27. **Old backup restore:** idempotent replay never regresses data versions.
28. **Token/PII protection:** encryption/ACLs; never log raw cursor secrets.
29. **Pipeline change policy:** pin versions, run audited migrations, or rebuild.
30. **Complete monitoring:** lag, replays, CAS conflicts, DLQ, pool saturation, retention headroom.
31. **Honest exactly-once claims:** state exact effect boundaries accurately.
32. **Unresumable runbook:** rebuild/backfill/reconcile instead of faking success.

## 24. Technical References and Version-Specific Checks

- [MongoDB Change Streams](https://www.mongodb.com/docs/manual/changestreams/): `resumeAfter`, `startAfter`, `invalidate`, resume tokens, and oplog history requirements.
- [MongoDB Java Sync Driver](https://www.mongodb.com/docs/drivers/java/sync/current/): `find`, sorting, pagination, bulk writes, write concern, and transactions.
- [Redis `SCAN`](https://redis.io/docs/latest/commands/scan/): duplicate keys, empty pages, `COUNT` hint, and snapshot limitations.
- [Redis `XREADGROUP`](https://redis.io/docs/latest/commands/xreadgroup/), [`XPENDING`](https://redis.io/docs/latest/commands/xpending/), [`XAUTOCLAIM`](https://redis.io/docs/latest/commands/xautoclaim/), [`XACK`](https://redis.io/docs/latest/commands/xack/): consumer groups, pending/reclaim/ack.
- [Apache Cassandra Java Driver Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/): `ResultSet`, `AsyncResultSet`, safe paging state, and same-statement limits.
- [Apache Cassandra Java Driver Non-blocking](https://apache.github.io/cassandra-java-driver/4.18.0/core/non_blocking/): async pages and resource lifecycles.
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/): sessions, managed transactions, bookmarks, and query patterns.
- [Neo4j Cypher Manual](https://neo4j.com/docs/cypher-manual/current/): `ORDER BY`, keyset, indexes, transaction semantics.
- [Java `ExecutorService` and Concurrency APIs](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/package-summary.html): cancellation, thread interruption, and lifecycle.

**Version limitations:** token formats and driver APIs can change. Never deserialize Cassandra paging states or Mongo resume tokens using guessed structures; never reuse cursors across different queries/tenants; never treat Redis `SCAN` as a snapshot over mutating keyspaces. Verify against your running release and test on real topologies, especially failover/TTL scenarios.

**Conclusion:** safe resumable batching is a **work-completion protocol**, not merely saving an `offset` number. Choose a stable source set and ordering, persist durable checkpoints **after sink confirmation**, tolerate crash-window replays while blocking duplicate effects, enforce lease/CAS/fencing, and declare completion only after all partitions reconcile. Across MongoDB, Redis, Cassandra, and Neo4j, cursors or paging tokens resume queries under defined conditions, yet **the business checkpoint must prove which work was safely processed**.

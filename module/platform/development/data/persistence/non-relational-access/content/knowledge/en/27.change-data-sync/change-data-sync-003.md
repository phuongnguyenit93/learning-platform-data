# Persisting Resume Cursors and Handling Connection Interruptions

## 1. Introduction: Reconnecting Alone Is Not Enough to Prevent Data Loss

Suppose a Java service synchronizes document changes from MongoDB to Redis, Cassandra, or Neo4j. The service listens to a change stream, processes events, and writes a **resume cursor** (resume token/checkpoint) so it can restart after failures.

A common failure sequence:

```text
MongoDB source: events E100, E101, E102, E103...

Worker receives E101
  -> saves token E101
  -> starts updating destination store
  -> loses connection before destination commits

Worker restarts:
  -> resumeAfter(E101)
  -> receives E102 onward

E101 was permanently skipped at the destination.
```

The bug is not "not knowing how to reconnect", but **when the checkpoint is written**. To preserve data, the cursor must represent a **durably completed processing boundary**, not simply the record just read.

Conversely, if the write succeeds and then the process crashes before saving the checkpoint:

```text
Worker receives E101
  -> updates destination successfully
  -> crashes before saving checkpoint

Restarts from E100:
  -> E101 is replayed
  -> destination store may receive the operation a second time
```

Therefore, practical designs usually target **at-least-once delivery + idempotent processing**. To claim end-to-end exactly-once effects, you must prove a concrete transaction protocol, deduplication, or source/sink atomic coordination—never infer it from buzzwords like "CDC" or "resume token".

The lesson **"Persisting Resume Cursors and Handling Connection Interruptions"** belongs to the **Change and Data Synchronization** chapter of the learning service `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. The module scope covers how Java accesses NoSQL document, key-value, wide-column, and graph models (MongoDB, Redis, Cassandra, Neo4j), along with consistency, transactions, scaling, and error handling. In this lesson, **checkpoint durability, replay, gap detection, and disconnect handling** are central.

After this lesson, you can:

1. Distinguish resume tokens, stream IDs, partition offsets, CDC change IDs, pagination cursors, and causal bookmarks.
2. Choose where to store checkpoints and the right commit boundaries for each workflow.
3. Design at-least-once replay with operation IDs, version guards, and durable checkpoints.
4. Recover from timeouts, disconnects, leader elections, consumer restarts, and source history expiration.
5. Use MongoDB change streams, Redis Streams consumer groups, Neo4j CDC, and Cassandra CDC according to their characteristics.
6. Combine an initial snapshot with a change stream without creating gaps.
7. Write Java adapters with retry budgets, leases/fencing, per-partition processing, and observability.
8. Test failures right before/after commit, before/after checkpoint, when the source has purged history, and race conditions.

## 2. "Resume Cursors" Come in Many Forms and Are Not Interchangeable

A cursor can represent a position in a **change stream**, in a **paginated query**, or causal state; they do not share the same contract.

| System / Mechanism | Stored Position | Primary Meaning | What It Is Not |
| --- | --- | --- | --- |
| MongoDB change streams | `BsonDocument` resume token | Resume event stream after a retained point | An arbitrary timestamp or document `_id` |
| Redis Streams `XREAD` | Entry ID `milliseconds-sequence` | Read position of an entry in one stream | Processed ACK |
| Redis consumer groups | Group last-delivered ID + PEL | Distributes and tracks unACKed entries | Durable sink commit |
| Kafka Connect / Debezium | Connector-managed offset | Source-log snapshot/stream progress | Automatic business exactly-once |
| Neo4j CDC | Change identifier as an opaque string | Read changes after a point in a database | Neo4j causal bookmark |
| Cassandra built-in CDC | CommitLog segment/position via CDC consumer | Read mutation log when configured | CQL paging state |
| DynamoDB Streams | Per-shard sequence number + topology | Continue reading records from a shard | Full-table snapshot |
| Database Query paging | Next page token, paging state | Continue iterating query results | CDC checkpoint |
| Neo4j bookmark | Causal dependency across transactions | Read-after-write by dependency | Event offset / page cursor |

**Rule:** a token is meaningful only for the **source, scope, query/options, version/protocol, and retained history** that produced it. Do not take a MongoDB token from collection A to open a stream on collection B, or pass a Neo4j bookmark to `db.cdc.query` as a change ID.

### 2.1. Read Cursor Differs from Applied Checkpoint

A worker may have two positions:

```text
READ_POSITION    = event 105 just received
APPLIED_POSITION = event 102 finished writing to destination store
```

Only `APPLIED_POSITION` qualifies as the checkpoint to resume **without missing events**. The gap between the two positions is in-flight work. On every crash, events from the applied mark onward may need to re-run.

### 2.2. Durable Does Not Mean Impossible to Get Wrong

A token written durably to Redis/SQL/MongoDB can still cause data loss if **updated too early**. Correctness requires all of:

- Choosing the right token position.
- Advancing only after the effect is durable.
- Writing the token durably with ownership/ordering.
- Knowing replay can repeat.
- Not continuing when source history is gone.

### 2.3. States That Must Be Distinguished

- `RECEIVED`: event arrived in Java.
- `PROCESSING`: work is running.
- `APPLIED`: sink confirmed a durable write per contract.
- `CHECKPOINTED`: resume state advanced to the applied event.
- `ACKNOWLEDGED`: for sources with separate ACKs (Redis Streams/Kafka), the source received the protocol ACK.
- `UNKNOWN`: client lost the decisive outcome of a write/ACK.
- `DEAD_LETTERED`: event cannot be applied per policy; skip only after an explicit durable decision.
- `GAP_DETECTED`: insufficient history remains to replay.

Never equate `RECEIVED = APPLIED = ACKNOWLEDGED`.

## 3. Lifecycle of a Safely Processed Event

```mermaid
sequenceDiagram
    participant SRC as CDC source
    participant APP as Java consumer
    participant SINK as Destination store
    participant CP as Checkpoint store
    SRC-->>APP: E101 + sourcePosition
    APP->>APP: validate key/revision/tenant
    APP->>SINK: applyIdempotently(E101)
    SINK-->>APP: durable success
    APP->>CP: save checkpoint E101
    CP-->>APP: checkpoint durable success
    APP->>SRC: ACK if source protocol requires
    Note over APP: E101 safe to replay or skip on restart
```

The order above is a **safe baseline for at-least-once**, not a claim that all steps share one transaction. When the checkpoint store/sink/ACK are independent systems, any disconnect between them can cause replay—hence the sink must be idempotent.

### 3.1. Crash Matrix

| Crash Point | Does Sink Have Effect? | Did Checkpoint Advance? | What Must Restart Do? |
| --- | --- | --- | --- |
| Before receiving event | No | No | Read from old checkpoint |
| After receive, before write | No | No | Replay event |
| After write sent, before ACK | **Possibly** | No | Reconcile/write idempotently |
| After sink commit, before checkpoint | Yes | No | Replay, deduplicate |
| After checkpoint commit, before source ACK | Yes | Yes | Source may redeliver pending; dedup then ACK |
| After source ACK | Yes | Yes | Complete per policy |
| Checkpoint advances before sink commit | Uncertain | Yes | **Data loss risk** |

### 3.2. Why Is Early Checkpointing a Critical Bug?

If you save position `E101` and then call `resumeAfter(E101)`, the source emits starting **after E101**, while the sink may not have E101. This is **data loss**, which cannot be fixed by retrying an event the source will no longer send from the chosen position.

### 3.3. Late Checkpointing Is an Acceptable Failure Mode to Handle

If the sink committed E101 while the checkpoint remained at E100, E101 can repeat on reconnect. With operation IDs/revision guards, duplicate application creates no additional business effect. Therefore, **late checkpoint + idempotency** is usually safer than **early checkpoint**.

## 4. Delivery Guarantees: At-Most-Once, At-Least-Once, and Exactly-Once Effect

| Level | Basic Rule | Risk |
| --- | --- | --- |
| **At-most-once** | Advance/ACK before processing or no replay | Can lose events on crash |
| **At-least-once** | Durable processing before checkpoint/ACK | Events may execute repeatedly |
| **Exactly-once processing effect** | Dedup/transactions ensure a business intent takes effect once | Requires coordinating transactions, idempotency, and retention |

A system can emit an event **multiple times** yet update a projection **once logically**. That is the desired outcome in many CDC pipelines.

### 4.1. Exactly-Once Within What Scope?

State clearly:

- Exactly-once **writing to the same database** if sink write + checkpoint use the right shared transaction?
- Exactly-once **Kafka processing** within specific transaction/offset boundaries?
- Exactly-once **sending an HTTP email to a customer**? Harder because the mail system does not join the transaction.
- Exactly-once **updating Redis + Neo4j + MongoDB**? No default shared transaction exists.

Never write a blanket line "CDC guarantees exactly-once" without describing the transaction boundary and failure cases.

### 4.2. Operation ID Does Not Replace Source Position

`eventId` or `sourceId + revision` is the duplicate detection key. `resumeToken` is the stream position. Both must be stored in their separate roles:

```text
resumeToken = "opaque-position-from-source"
eventId     = "tenant-A:order-701:revision-42"
```

If you store only `eventId`, there is no valid way to derive the exact token to ask a MongoDB change stream. If you store only the token, replay can write twice because the sink lacks dedup.

## 5. Choosing Where to Store Checkpoints

A checkpoint must survive restarts/pod deletions and meet the chosen reliability/latency requirements. Storage options:

| Location | When Appropriate | Caution Needed |
| --- | --- | --- |
| Same database as projection sink | Can wrap sink update + checkpoint in one transaction | Source token has different type; transaction size/contention |
| RDBMS checkpoint table | Easy CAS/leases/auditing | Not atomic with an independent Mongo/Redis sink |
| MongoDB checkpoint collection | BSON tokens stored intact; session transactions available | Requires proper replica set/transaction semantics |
| Redis durable keys/streams | Low latency; expiry/streams available | Persistence/eviction/replication policy; not durable like RDBMS by default |
| Kafka Connect offset store | Suits Debezium/Kafka Connect | Do not arbitrarily edit offsets bypassing connector protocol |
| Distributed KV/config store | Supports lease/CAS if engine provides it | Separate from sink; needs fencing |
| Pod local file | Demo/test only | Pod replacement loses file; not shared across instances |
| In-memory AtomicReference | Tracks transient worker state | Not a durable checkpoint |

### 5.1. Checkpoints Should Carry Complete Control Records

Example:

```json
{
  "consumerId": "orders-to-search",
  "sourceSystem": "mongodb",
  "sourceScope": "shop.orders",
  "sourceEpoch": "replica-cluster-A",
  "partitionId": "single-watch-scope",
  "positionType": "MONGODB_RESUME_TOKEN",
  "position": {"_data": "opaque-token"},
  "pipelineFingerprint": "sha256-of-watch-pipeline-and-options",
  "schemaVersion": 2,
  "leaseOwner": "worker-3",
  "fencingEpoch": 184,
  "appliedThrough": "source-event-opaque",
  "updatedAt": "2026-11-29T08:00:00Z"
}
```

This example is an **internal format**, not a client-facing token or a universal cross-store JSON standard. For systems issuing BSON/binary tokens, exact serialization without altering the token is required.

### 5.2. Fields That Should Not Be Missing

- **Source identity + scope**: cluster/database/collection/stream/group.
- **Partition/shard identity**: if there are multiple independent sources.
- **Opaque position**: never convert arbitrarily into an integer.
- **Pipeline/filter/version fingerprint**: prevents resuming with a changed query meaning.
- **Lease owner/fencing epoch**: prevents two workers from advancing together.
- **Checkpoint schema version**: supports serialization upgrades.
- **Audit timestamp/progress**: for lag metrics, not replacing source order.
- **Status/recovery mode**: RUNNING, REPLAYING, GAP_DETECTED, REBUILDING.

### 5.3. Use Encryption/Restricted Access When Needed

Resume tokens sometimes contain source-specific metadata. Do not expose raw tokens in public URLs, unprotected logs, or telemetry labels; restrict IAM/DB permissions on the checkpoint store. With multi-tenant workers, checkpoint keys must include tenant/scope so tenant A's position is never used for tenant B.

## 6. Checkpoints Advance by Order, Not Completion Time

A mistake under concurrent processing:

```text
Source order: E100, E101, E102
Worker A processes E100 slowly
Worker B processes E101 quickly
Worker C processes E102 quickly

Worker C saves checkpoint E102
Worker A crashes before sink commits E100

Restart after E102 -> E100 lost.
```

If a checkpoint denotes **a point through which all prior events are durably processed**, it may advance only across a **contiguous prefix**.

### 6.1. A Basic Algorithm

Suppose source event sequences increase and are comparable within the **same partition**:

```text
appliedThrough = 99
completeSet = {}

E101 finishes -> completeSet = {101}, checkpoint stays 99
E100 finishes -> completeSet = {100,101}, checkpoint = 101
E102 finishes -> completeSet = {102}, checkpoint = 102
```

If tokens are opaque and do not permit arithmetic comparison, the consumer must still preserve internal **delivery order** or serialize per partition to checkpoint validly. Never parse a MongoDB resume token to deduce "E101 > E100" like an offset.

### 6.2. Simpler: Sequential Processing per Source Partition

A safe approach:

```java
Flux<ChangeEvent> events = source.events();

return events.concatMap(event ->
    applyIdempotently(event)
        .then(checkpoints.save(event.position()))
);
```

This is **Reactor pseudocode**: `source`/`checkpoints`/`ChangeEvent` are application interfaces. It preserves order within **one subscription**, not distributed ownership or sink atomicity. When throughput is needed, partition by aggregate key and process concurrently **across partitions**, preserving order within each partition.

### 6.3. Without Global Order, Vector Offsets Are Required

A topic with 8 partitions needs per-partition offset state. Do not collapse them into one global `max(offset)`. Event E100 on partition 0 and E100 on partition 7 are not the same position.

```json
{
  "positions": {
    "partition-0": "offset-1051",
    "partition-1": "offset-903",
    "partition-2": "offset-1204"
  }
}
```

Actual checkpoints must preserve the source system's exact types/formats; do not pass illustrative strings like those above into SDK calls.

## 7. Atomic Sink Write and Checkpoint: Where Can the Failure Window Shrink?

If the sink update and checkpoint live in the **same database transaction**, they can be written together:

```text
BEGIN transaction
  UPSERT projection for event E101
  UPDATE checkpoint to E101 with owner/epoch guard
COMMIT
```

When commit succeeds, both effects become durable together per the database's isolation/transaction guarantees. If the commit response is lost, the client may still need to **reconcile**. Transactions must also obey size, lifetime, and topology limits.

### 7.1. If Sink and Checkpoint Are Two Different Stores

For example, Neo4j sink and MongoDB checkpoint:

```text
Neo4j commit succeeds
MongoDB checkpoint write fails
```

There is no default shared atomic transaction. You must accept replay and use `eventId`/source revision to avoid erroneous duplicate business writes.

### 7.2. A Checkpoint Transaction Does Not Replace Source ACK

Even if sink+checkpoint is atomic, Redis Streams still requires a separate `XACK` or broker offset commit. ACK failure can cause message redelivery. That is **normal behavior under at-least-once**, not a reason to drop idempotency.

### 7.3. Do Not Use a Distributed Lock to Replace Idempotency

Leases/locks help prevent two workers from processing one partition simultaneously, yet:

- A pod can pause, lose its lease, and continue writing.
- Network partitions can leave an old owner believing it still holds ownership.
- A sink write sent before lock expiry can commit after a new worker takes over.

You need **fencing epochs and revision guards** where effects/checkpoints are decided, or a processor designed to handle replay safely.

## 8. Initial Snapshot + CDC: Bootstrapping Without Gaps

An existing table has 5 million documents. Starting only from a new change stream leaves the projection missing historical data. Scanning the table alone can miss writes occurring during the 3-hour backfill.

A plan:

```mermaid
flowchart TD
    A["Plan source scope + target generation"] --> B["Establish source change capture boundary"]
    B --> C["Snapshot/backfill existing records"]
    C --> D["Replay captured changes"]
    D --> E["Catch up to watermark"]
    E --> F["Reconcile coverage, deletes, ACL"]
    F --> G["Activate projection / route traffic"]
    G --> H["Continuous CDC from committed checkpoint"]
```

### 8.1. Two Common Approaches

**Consistent snapshot + CDC boundary**: use a source mechanism that ties a snapshot to a log position, read the snapshot, then replay all changes after the boundary.

**Capture-first + scan/reconcile**: open and durably persist changes before scanning, use source revisions/guards to stop old events from overwriting newer ones, then replay and verify; without a strong snapshot, state limits/reconciliation explicitly.

### 8.2. Do Not Open the Change Stream After Scanning Finishes

```text
T0 scan begins
T1 source updates document A
T2 scan skips/has already read A
T3 scan finishes
T4 CDC stream starts at now
=> A update between T1-T4 can be lost
```

You need a provable snapshot-log boundary or capture changes before/concurrently with scanning; do not simply save `Instant.now()` before scanning and assume every source accepts a cursor at that timestamp.

### 8.3. Do Not Use Record Count as Proof of Completeness

Backfilling 5 million documents and seeing 5 million items in the target does not prove:

- All source IDs/revisions match.
- No tombstones/deleted docs remain alive.
- No duplicate entries exist.
- Source watermark has been caught up.
- ACL/tenant metadata is current.
- Model/index/schema versions match.

Reconcile by ID/revision, source offsets, and domain invariants.

## 9. When Tokens Expire: Source History May No Longer Exist

Resume tokens are not "tickets to rewind anytime". Sources retain finite history:

- MongoDB needs the oplog to still hold sufficient history to locate the corresponding event/time.
- Redis Streams entries can be trimmed/deleted; the group may keep PEL entries whose payloads are gone.
- Cassandra built-in CDC requires raw commitlog segments to be collected before exceeding storage/retention policies.
- Neo4j CDC needs transaction logs containing the change ID.
- DynamoDB Streams retains records for a finite period.

An error like `ResumeTokenExpired` or "cannot find log entry" must not be handled by **reading from now** and reporting success: that skips all events across the lost window.

### 9.1. Procedure When a Gap Is Detected

```text
1. Stop advancing checkpoint
2. Mark pipeline = GAP_DETECTED / NEEDS_REBUILD
3. Alert + record last valid checkpoint/source identity
4. Stop or quarantine target writes when correctness requires
5. Re-establish source snapshot + log boundary
6. Rebuild/reconcile target generation
7. Replay available changes and verify deletions/ACL
8. Cut over only after quality/coverage/watermark gates
```

### 9.2. Retain More History Than Expected Recovery Time

A retention budget should exceed:

```text
worst expected downtime
+ maximum backfill duration
+ recovery/replay delay
+ operational investigation window
+ safety margin
```

Even so, long retention does not create automatic snapshots and carries storage costs. Monitor **time lag remaining before log eviction**, not just event-count lag.

## 10. Connection and Recovery State Diagram

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> LEASE_ACQUIRED
    LEASE_ACQUIRED --> READING
    READING --> PROCESSING
    PROCESSING --> CHECKPOINTING
    CHECKPOINTING --> READING
    READING --> RETRY_WAIT: resumable I/O error
    PROCESSING --> RETRY_WAIT: transient sink error
    CHECKPOINTING --> RETRY_WAIT: transient checkpoint error
    RETRY_WAIT --> RECONNECTING
    RECONNECTING --> READING: resume succeeds
    RECONNECTING --> GAP_DETECTED: history unavailable
    READING --> STOPPED: shutdown/cancel
    RETRY_WAIT --> PAUSED: retry budget exhausted
    GAP_DETECTED --> REBUILDING
    REBUILDING --> VERIFYING
    VERIFYING --> READING: new validated boundary
    PAUSED --> RECONNECTING: operator approves retry
    STOPPED --> [*]
```

### 10.1. Retry Only When Justified

- Connection reset, leader election, read timeout: reconnect per driver capability.
- Misconfiguration/authentication failure: usually do not retry indefinitely; fix credentials/permissions.
- Invalid token/scope: do not retry with the same token forever.
- History trimmed: rebuild needed; do not loop `resumeAfter` endlessly.
- Validation/schema incompatibility: pause/quarantine; do not drop events.
- Sink write timeout: outcome may be UNKNOWN; reconcile on retry.

### 10.2. Do Not Sleep Forever in a Loop

Choose a retry policy with:

- Max attempts or max elapsed budget.
- Exponential backoff and jitter.
- Per-request connect/read/write timeouts.
- Shutdown cancellation.
- Circuit breakers or admission control to avoid retry storms.
- Metrics and operator alerts when budget is exhausted.

If the source comes back after downtime exceeding retention, endlessly retrying only makes history even more likely to expire.

## 11. Two Recovery Layers: Driver Retry and Application Replay

A MongoDB driver can automatically resume certain change stream errors. Kafka Connect/Debezium also has offset handling. If the application wraps an outer `retryWhen`, specify **who owns reconnect** and **which checkpoint** is authoritative.

### 11.1. Driver-Level Resume Does Not Replace App Checkpoints

The driver can remember a token inside a live cursor/session and survive brief failovers. However, when the JVM/pod dies, **in-memory state vanishes**. The application still needs a durable checkpoint or reliable connector offset store.

### 11.2. Application-Level Resubscribe Can Re-Run Side Effects

If a Reactor `Flux` is built from a cold change stream publisher:

```java
Flux<ChangeEvent> stream = createChangeStream();

stream.retryWhen(retryPolicy);
```

Retry can open a new subscription. If checkpoints were saved early or the pipeline has duplicate side effects before the error, the system can lose/multiply events. **Separate source subscription, idempotent apply, and checkpoint commit**; on reconnect, load the durable checkpoint rather than relying on an automatic retry operator to remember "how far we processed".

### 11.3. Block Concurrent Reconnect Sessions

An old retry timer and a new supervisor can both open consumers on one partition after a network flap. Leases/fencing with ownership, cancellation, and deadlines help avoid multiple owners; sink revisions/idempotency remain the last line of defense.

## 12. Saving Cursors Must Include Owner and Generation Protection

Worker A holds lease epoch 5; a new worker holds epoch 6. If the old worker wakes up and writes a higher checkpoint without having processed everything, events can be lost.

```text
Worker A: epoch=5, lastApplied=E101
A paused; lease expires

Worker B: epoch=6, replays E102 safely
B writes checkpoint E102

A wakes and attempts checkpoint E110
  -> must be rejected due to stale epoch
```

### 12.1. CAS Checkpoint

Pseudocode:

```text
UPDATE checkpoint
SET position = :newPosition, updatedAt = now()
WHERE consumer_id = :id
  AND partition_id = :partition
  AND fencing_epoch = :currentEpoch
  AND position = :expectedPreviousPosition
```

Beyond owner epoch, ensure position advancement follows **source order** without comparing opaque tokens arbitrarily. If the source does not support numeric position comparison, use expected-position equality + serialized worker progress.

### 12.2. Lease Expiry Does Not Cancel Already-Sent Commands

Worker A might send a sink write before losing its lease, with the response returning after B replaces it. Without an epoch/revision guard or stable event ID at the sink, A's side effect can corrupt state. Checkpoint CAS protects the **checkpoint**, not automatically the **sink**.

### 12.3. Multi-Tenant Checkpoint Isolation

The consumer/partition key should include source dataset, required tenant/scope, and pipeline version when semantics change. Do not let a tenant B worker accidentally pick up tenant A's checkpoint, or reuse a token from an old filter after widening watch scope.

## 13. MongoDB Change Streams: Store BSON Resume Tokens Intact

MongoDB change streams let Java applications watch updates on a collection, database, or deployment when replica set/sharded cluster requirements are met. Each change event carries a **resume token** in the event's `_id`; the Java Driver exposes `ChangeStreamDocument.getResumeToken()`.

Abbreviated example:

```json
{
  "_id": {"_data": "OPAQUE_RESUME_TOKEN"},
  "operationType": "update",
  "ns": {"db": "shop", "coll": "orders"},
  "documentKey": {"_id": "ORDER-701"},
  "updateDescription": {
    "updatedFields": {"status": "PAID"}
  }
}
```

This is illustrative JSON, not full EJSON. Actual tokens can carry other BSON fields; **never** derive tokens from `documentKey._id`, `updatedAt`, or decoding `_data` into an arbitrary timestamp.

### 13.1. Event Tokens and High-Watermarks

MongoDB has **event resume tokens** and **post-batch resume tokens** that can represent progress when no new events match. A consumer can checkpoint a high-watermark if supported by driver/server, but only when **every event before that point has been durably applied**. Never grab a newer high-watermark while older events are still in-flight and treat them as complete.

### 13.2. Tokens Depend on Watch Scope and Options

MongoDB recommends keeping the change stream's scope, pipeline, and options consistent when resuming. Changing filters, `fullDocument`, or source deployment while reusing an old token can cause errors or alter the event set. Store `pipelineFingerprint` alongside the checkpoint and enforce a rebuild protocol when the contract changes.

### 13.3. BSON Round-Trip

```java
import org.bson.BsonDocument;

BsonDocument token = event.getResumeToken();
String encoded = token.toJson();
BsonDocument decoded = BsonDocument.parse(encoded);

org.junit.jupiter.api.Assertions.assertEquals(token, decoded);
```

`event` is a `ChangeStreamDocument` in this test example. Persist full BSON/EJSON (with format/version) or store a BSON subdocument in the checkpoint collection; do not extract only `_data` and discard other fields.

## 14. MongoDB Java Sync Driver: Read, Write Destination, Checkpoint

Java Sync Driver example using **sequential processing**:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoChangeStreamCursor;
import com.mongodb.client.ChangeStreamIterable;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import org.bson.BsonDocument;
import org.bson.Document;

public final class MongoConsumer {
    private final MongoCollection<Document> source;
    private final MongoCheckpointStore checkpoints;
    private final ProjectionSink sink;

    public MongoConsumer(
        MongoCollection<Document> source,
        MongoCheckpointStore checkpoints,
        ProjectionSink sink
    ) {
        this.source = source;
        this.checkpoints = checkpoints;
        this.sink = sink;
    }

    public void consumeUntilStopped(StopSignal stop) {
        String consumerId = "orders-to-search";
        BsonDocument saved = checkpoints.loadToken(consumerId);

        ChangeStreamIterable<Document> watch = source.watch();
        if (saved != null) {
            watch = watch.resumeAfter(saved);
        }

        try (
            MongoChangeStreamCursor<ChangeStreamDocument<Document>> cursor =
                watch.cursor()
        ) {
            while (!stop.isStopped()) {
                var event = cursor.tryNext();

                if (event == null) {
                    // An idle poll, not the end of history.
                    continue;
                }

                BsonDocument token = event.getResumeToken();
                if (token == null) {
                    throw new IllegalStateException(
                        "Change event without resume token"
                    );
                }

                sink.applyIdempotently(event);
                checkpoints.saveToken(consumerId, token);
            }
        }
    }
}
```

`MongoCheckpointStore`, `ProjectionSink`, and `StopSignal` are project interfaces. The example omits retry supervisors, multi-worker lease/fencing, token validity checks, timeouts, and gap-handling runbooks.

### 14.1. `tryNext()==null` Does Not Mean the Stream Has Finished

A change stream may have no new events in the current poll yet continue emitting in the future. Do not mark `COMPLETED` or delete the checkpoint when the query goes temporarily quiet.

### 14.2. Do Not Write the Token Before Sink Commit

```java
// Wrong: if sink fails, the event is skipped after resumeAfter.
checkpoints.saveToken(consumerId, event.getResumeToken());
sink.applyIdempotently(event);
```

Correct order: sink confirms durability, then checkpoint. A crash in between causes replay, so the sink must deduplicate.

### 14.3. Do Not Forge Resume Tokens from the Java Clock

A high-watermark resume token is a protocol token issued by the server. Never use `Instant.now()` or compute positions from `clusterTime` without a proven bootstrap/retention protocol.

## 15. MongoDB: `resumeAfter`, `startAfter`, and `startAtOperationTime`

| Option | Meaning | When to Use |
| --- | --- | --- |
| `resumeAfter(token)` | Continue after the event with this token | Normal reconnects |
| `startAfter(token)` | Start a new stream after the event, including after invalidate | When handling `invalidate` appropriately |
| `startAtOperationTime(ts)` | Start from the specified server timestamp | Bootstrapping while history is retained |
| No parameter | Start per watch default | Only when historical events are unneeded |

These three options cannot be combined simultaneously on one change stream.

### 15.1. Invalidate and Collection Lifecycle

If a collection is dropped/renamed, the stream may emit `invalidate`. Do not pass an invalidate event's token to `resumeAfter`; MongoDB provides `startAfter` to open a new stream afterward. However, resuming notifications does **not automatically rebuild the projection** from the new collection: verify namespace, collection identity, source schema, and permissions.

### 15.2. Oplog History Must Remain

A validly stored token still fails if MongoDB has trimmed the corresponding oplog history. Never switch to `startAtOperationTime(now)` to hide the lost window; mark `GAP_DETECTED` and run a provable snapshot+CDC or reconciliation.

### 15.3. `fullDocument(UPDATE_LOOKUP)` Is Not an Absolute Historical Post-Image

Lookup can fetch a document version **newer** than the update event being processed. For pipelines needing every state transition, use source revisions/guards and pre/post-image policies per server capability; do not assume every `fullDocument` is an exact snapshot at the moment of the event.

### 15.4. Driver Auto-Resume Does Not Replace Durable Checkpoints

The Java Driver can automatically resume some transient change stream errors in-process, yet when the JVM/pod dies, in-memory state is lost. A checkpoint repository remains mandatory if replay across restarts is needed.

## 16. MongoDB Reactive Streams with Reactor: `concatMap`

```java
import com.mongodb.reactivestreams.client.MongoCollection;
import com.mongodb.reactivestreams.client.ChangeStreamPublisher;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import org.bson.BsonDocument;
import org.bson.Document;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<ChangeStreamDocument<Document>> openWatch(
    MongoCollection<Document> source,
    BsonDocument saved
) {
    ChangeStreamPublisher<Document> publisher =
        source.watch();

    if (saved != null) {
        publisher = publisher.resumeAfter(saved);
    }

    return Flux.from(publisher);
}

public Mono<Void> consume(
    Flux<ChangeStreamDocument<Document>> events,
    AsyncSink sink,
    AsyncCheckpointStore checkpoints
) {
    return events.concatMap(event ->
        sink.applyIdempotently(event)
            .then(checkpoints.persist(
                event.getResumeToken()
            ))
    ).then();
}
```

`AsyncSink` and `AsyncCheckpointStore` return `Mono<Void>`; this is a composition skeleton. Long-lived change streams do not naturally `onComplete`; workers need a shutdown/cancel/reconnect supervisor.

### 16.1. Why `concatMap`?

It preserves processing and checkpoint order within one subscription. Unbounded `flatMap` can write checkpoint E105 before E103 completes. When parallel processing is needed, manage a **contiguous completed prefix** and partition events rather than just picking the largest offset.

### 16.2. Reload Checkpoint on Reconnect

A `Flux` created from token E100 and wrapped with `retryWhen` can retry using token **E100** even after checkpointing E150. The supervisor should load the durable checkpoint after each disconnect and create **a new publisher**, stopping/rebuilding when the token is invalid or history is exhausted.

## 17. MongoDB Restores, Schema Changes, and Poison Events

When a database is restored, a collection is replaced, a watch pipeline changes, or source incarnation differs, an old token may no longer be valid. Verify token/scope, preserve the checkpoint for investigation, and re-bootstrap when needed.

An event with a new schema or codec error can cause the worker to fail repeatedly at the same token. Do not blindly "skip the event and advance the checkpoint" without a poison event policy:

1. Safely quarantine the raw event/metadata.
2. Durably record the cause and evidence.
3. Decide to retry after a code/schema fix, or execute an approved skip.
4. Advance the checkpoint only after the decision and business reconciliation.

Using `onErrorResume(e -> Mono.empty())` across all codec errors can silently drop events without monitoring noticing.

## 18. Redis Streams: IDs, Group Offsets, and Pending Entries List

In Redis Streams consumer groups, distinguish:

- **Stream entry ID** `milliseconds-sequence` generated by `XADD`.
- **Group last-delivered ID** managed by Redis.
- **PEL (Pending Entries List)** holding delivered entries not yet `XACK`ed.
- **Consumer owner** currently assigned the entry.
- **Sink ledger** recording which business events were applied.
- **`XAUTOCLAIM` cursor** is a PEL scan cursor, not a source checkpoint.

### 18.1. Where Does a Group Start?

```redis
XGROUP CREATE orders-events orders-projector $ MKSTREAM
```

`$` starts from the current stream tail and does not automatically process older entries. To traverse retained history:

```redis
XGROUP CREATE orders-events orders-projector 0-0 MKSTREAM
```

When building a new projection, pick the start boundary via a snapshot+stream protocol rather than defaulting to `$` and skipping existing data.

### 18.2. `XREADGROUP ... >` Does Not Fetch Old Pending Entries

```redis
XREADGROUP GROUP orders-projector consumer-A COUNT 10 BLOCK 2000 STREAMS orders-events >
```

`>` normally fetches entries **never yet delivered** to the group; it does not automatically pick up pending entries from a dead pod. In newer Redis versions offering other claim options, check capabilities.

### 18.3. Pending ≠ Processed

An entry in the PEL might not have been applied to the sink yet, or it might have been applied while the ACK was lost. `XACK` must be based on durable sink success, not merely event delivery.

## 19. Redis Streams: ACK After Sink Commit

```mermaid
sequenceDiagram
    participant R as Redis Stream PEL
    participant W as Java consumer
    participant D as Projection sink
    R-->>W: XREADGROUP E101
    W->>D: applyIdempotently(E101)
    D-->>W: durable ACK
    W->>R: XACK E101
    R-->>W: removed from PEL
```

```redis
XACK orders-events orders-projector 1795953600000-0
```

`XACK` removes the ID from the **PEL**, not from the Redis Stream. Trimming/`XDEL` is a separate operation and can remove payloads before consumers process them.

### 19.1. Crash After Sink Commit, Before ACK

The event can be reclaimed and reprocessed. Sink idempotency by event ID/revision prevents double effects; only after verifying `ALREADY_APPLIED` may the consumer `XACK`.

### 19.2. ACK Before Sink Commit Causes Data Loss

```text
XREADGROUP E101
XACK E101
sink.apply(E101) -> failure
```

The PEL no longer holds E101. Without another durable log/ledger, the entry cannot easily be recovered. `NOACK` should only be used when business rules tolerate occasional loss.

### 19.3. `XACK` Returning 0 Needs Inspection

`XACK` can return 0 when the ID is not in the PEL—for instance, already ACKed or nonexistent. Do not map every case to a connection error and blindly retry the business mutation; inspect group/sink state.

## 20. Redis Pending Recovery: `XPENDING` and `XAUTOCLAIM`

A consumer reads **its own** pending entries using ID `0`:

```redis
XREADGROUP GROUP orders-projector consumer-A STREAMS orders-events 0
```

If a new pod `consumer-B` replaces dead `consumer-A`, use claim/reclaim:

```redis
XPENDING orders-events orders-projector
XAUTOCLAIM orders-events orders-projector consumer-B 60000 0-0 COUNT 100
```

`XAUTOCLAIM` (Redis 6.2+) selects pending entries idle long enough, transfers ownership, and returns a cursor to keep scanning. Returning cursor `0-0` means the **scan pass** ended, not that no eligible pending items remain next time.

### 20.1. Early Claiming Causes Concurrent Processing

If A is taking a long time on E101 and B claims after too short a min-idle-time, A and B can apply E101 concurrently. Min-idle and lease settings reduce overlap, yet **they do not replace sink idempotency**.

### 20.2. Trim/DEL Entries in the PEL

If the Redis Stream is trimmed, a PEL entry may lack its payload. Redis versions support cleaning up missing IDs during reclaim; **do not equate PEL cleanup with "business event processed"**. Observe missing history and reconcile against the authoritative source/ledger.

### 20.3. Redis Versions Differ in Recovery Syntax

Features like `XREADGROUP CLAIM`/`XNACK` were added in newer Redis releases. Do not copy newer syntax for Redis 6/7; pin versions and verify APIs.

## 21. Java Spring Data Redis: Read, Apply, ACK

A worker using the Spring Data Redis blocking template (do not run on an event loop):

```java
import java.time.Duration;
import java.util.List;
import org.springframework.data.redis.connection.stream.*;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisGroupConsumer {
    private final StringRedisTemplate redis;
    private final ProjectionSink sink;

    public RedisGroupConsumer(
        StringRedisTemplate redis,
        ProjectionSink sink
    ) {
        this.redis = redis;
        this.sink = sink;
    }

    public void pollOneBatch() {
        String stream = "orders-events";
        String group = "orders-projector";

        List<MapRecord<String, Object, Object>> batch =
            redis.opsForStream().read(
                Consumer.from(group, "consumer-A"),
                StreamReadOptions.empty()
                    .count(10)
                    .block(Duration.ofSeconds(2)),
                StreamOffset.create(
                    stream, ReadOffset.lastConsumed()
                )
            );

        if (batch == null) {
            return;
        }

        for (var record : batch) {
            sink.applyIdempotently(record);
            redis.opsForStream().acknowledge(
                stream, group, record.getId()
            );
        }
    }
}
```

`ReadOffset.lastConsumed()` and groups map per Spring Data Redis/Redis protocol; verify against the exact dependency version. This code omits pending recovery, graceful shutdown, leases, error mapping, and retries. If using `ReactiveRedisTemplate`, do not bridge blocking code directly onto the Netty event loop.

### 21.1. Startup and Checking Pending Entries

- Query the PEL to inspect the backlog.
- Claim entries from old consumers past the idle threshold.
- Apply idempotently + ACK.
- Resume reading new entries.
- Repeat pending recovery periodically, not only once at startup.

### 21.2. Maintain Adequate Stream History

If `XTRIM` deletes E101 while still pending in the PEL, recovery cannot recreate the lost payload. Retention, persistence/replication, and maxmemory policies must match your recovery budget.

## 22. Cassandra CDC: Checkpoints Belong to the Commitlog Collector, Not CQL Paging

Apache Cassandra's built-in Change Data Capture operates via **commitlog segments** and the `cdc_raw` area in supported configurations. There is no universal CQL API like `WATCH table RESUME AFTER token` as in MongoDB.

A collector must track:

```text
source cluster/node identity
CDC-enabled keyspace.table
commitlog segment ID
position within segment
source mutation/event identity
schema/decoder version
applied sink checkpoint
lease owner/fencing epoch
```

The actual position format depends on the collector/connector, rather than a cluster-wide global offset integer.

### 22.1. Each Node Has Its Own Low-Level History

Cassandra has multiple nodes/replicas; one logical mutation can appear across multiple commitlogs depending on replication/connector. Do not take node A's segment file order as cluster-wide mutation order, and do not assume source CDC automatically deduplicates by business event ID.

### 22.2. When to Clean Up `cdc_raw`?

If the collector deletes a segment after **reading** it yet before the sink commits, a crash can lose replay. If left uncleaned, CDC disk quota fills up; Cassandra can **reject writes to CDC-enabled tables** once capacity runs out per config.

A runbook must include:

- Size limits and alerts on the CDC directory.
- Retention/backlog budget relative to consumer speed.
- Durable collector checkpoints and sink ACKs.
- Safe segment deletion procedures.
- Recovery when segments are missing/damaged.
- Schema change and tombstone testing.

### 22.3. CQL Paging State Is Not a CDC Cursor

`AsyncResultSet.fetchNextPage()` or `PagingState` is a position within a single query result, not a mutation log. It does not guarantee a consistent end-to-end snapshot under concurrent writes, nor can it resume CDC event history.

### 22.4. Dedicated Connectors Have Their Own Contracts

If using a collector such as DataStax CDC, Debezium, or shipping commitlogs to Kafka, the **connector's offset store** becomes the corresponding source of truth for progress. Do not fabricate timestamp-based tokens in Java and overwrite connector-managed offsets.

## 23. Neo4j CDC: Change IDs Differ from Transaction Bookmarks

Neo4j CDC provides procedures on supported editions/deployments/versions returning **opaque change identifiers**. A change ID is tied to a specific database.

```cypher
CALL db.cdc.earliest()
```

Retrieves the earliest available change ID.

```cypher
CALL db.cdc.current()
```

Retrieves the current change ID per procedure semantics.

```cypher
CALL db.cdc.query($from)
YIELD id, txId, seq, metadata, event
RETURN id, txId, seq, metadata, event
LIMIT $limit
```

`db.cdc.query` returns changes **after** `from`. Once the sink applies an event, persist the returned `id`; do not parse it into timestamps/transaction counters to compute the next ID.

### 23.1. Java Query and Saving the ID

```java
try (var session = driver.session(
    org.neo4j.driver.SessionConfig.forDatabase("neo4j")
)) {
    var records = session.executeRead(tx ->
        tx.run("""
            CALL db.cdc.query($from)
            YIELD id, txId, seq, event
            RETURN id, txId, seq, event
            LIMIT $limit
            """,
            java.util.Map.of(
                "from", lastCommittedId,
                "limit", 100
            )
        ).list()
    );

    for (var row : records) {
        String changeId = row.get("id").asString();
        sink.applyIdempotently(row);
        checkpoints.saveNeo4j("graph-to-index", changeId);
    }
}
```

Illustrative code; omits polling, retry supervisor, stream initialization, leases/fencing, and batching. If `lastCommittedId` is null, pick the boundary via `db.cdc.earliest/current` or a snapshot+CDC protocol; do not blindly pass null and assume full history was read.

### 23.2. Retention and Backup Restores

When transaction logs containing a change ID have been pruned, CDC can raise `ScanFailure`/`InvalidIdentifier`. Change IDs from database A do not work on B; backup restores can change incarnation. Do not reset to `db.cdc.current()` to "restart quickly" and skip changes.

### 23.3. Bookmark ≠ Change ID

Neo4j bookmarks preserve causal consistency across transactions. CDC change IDs locate positions in the event stream. Passing a bookmark as `$from` to `db.cdc.query` is wrong.

### 23.4. CDC Does Not Clone Metadata Verbatim

CDC is suitable for syncing node/relationship events, not reproducing all database metadata/internal IDs in every scenario. When an exact copy is needed, backup/cluster/restore has a different contract.

## 24. DynamoDB Streams: Per-Shard Checkpoints, Short-Lived Iterators

DynamoDB Streams provides another managed CDC example. Consumers must:

1. Discover shards via the stream ARN.
2. Obtain a shard iterator at the right position.
3. Call `GetRecords` to receive a batch.
4. Apply durably to the sink/ledger.
5. Save the **applied sequence number** per shard.
6. Track closed/child shards and continue reading.
7. Handle iterator expiry by requesting a fresh iterator.

### 24.1. A Shard Iterator Is Not a Durable Checkpoint

Shard iterators expire. Do not persist an iterator as a resume token across long downtimes; save stream identity, shard ID, and last successfully applied sequence number. On recovery, obtain a new iterator at `AFTER_SEQUENCE_NUMBER` or equivalent per contract; never fabricate sequence numbers from timestamps.

### 24.2. Retention Is Only 24 Hours

DynamoDB Streams retains events for roughly **24 hours**; older records can be trimmed. If a worker disconnects longer than this window, rebuild/reconcile from the source table or another durable log—retained checkpoints cannot replay pruned history.

### 24.3. No Global Offset Across All Shards

Shards have independent sequence orders and can split/close into child shards. One table-wide `lastSequenceNumber` is insufficient. Maintain per-shard offsets, lineage, and owner checkpoints so new child shards are not missed.

### 24.4. Table Scan Pagination Does Not Replace Stream Sequences

`LastEvaluatedKey`/`ExclusiveStartKey` from Query/Scan is a data-traversal cursor, not an event sequence, and does not create a consistent table-wide snapshot. Bootstrap+stream needs a protocol bridging both observation sources.

## 25. Debezium/Kafka Connect: Separating Source Offsets from Sink Consumer Offsets

An architecture often has two stages:

```mermaid
flowchart LR
    S[("MongoDB / Cassandra / Database")] --> C["CDC connector"]
    C --> K[("Kafka topics")]
    K --> W["Java projection consumer"]
    W --> D[("Redis / Neo4j / Search")]
    C --> O1["Connector offset store"]
    W --> O2["Consumer group offset / checkpoint"]
```

**These two offsets are not synonymous**:

- Connector offset tracks source capture progress into Kafka per the connector's protocol.
- Java consumer offset tracks processing progress of Kafka records at the sink.

If the connector published event E101 to Kafka while Java has not yet applied it, the consumer offset must not advance past E101.

### 25.1. Kafka Connect Flush Interval and Replay

A connector can emit events after its last flushed offset and crash before writing the new durable offset. On restart, the connector can re-emit some events. That is why **at-least-once downstream processing** and sink idempotency remain essential.

### 25.2. Debezium MongoDB Source Metadata

In corresponding Debezium versions, event metadata may carry MongoDB's `source.resume_token` as Extended JSON, while the connector stores internal offsets in its own format. Never arbitrarily edit/parse Kafka Connect internal offsets and treat them like MongoDB driver tokens.

Snapshot read events do not necessarily carry per-document resume tokens like change-stream events; the connector uses its own snapshot boundary protocol. Do not treat a null token on a snapshot record as "lost metadata".

### 25.3. Commit Kafka Consumer Offset After Sink Durability

A consumer processing model:

```text
poll Kafka partition P, offset 100
apply idempotently to sink
receive durable ACK
commit offset 101 as next position
```

If the consumer group coordinator reassigns a partition due to rebalance, the old worker must stop and not advance checkpoints/side effects against the new owner; event replay must remain safe.

### 25.4. One Multi-Partition Kafka Topic Has No Global Order

Ordering in Kafka is per partition. To preserve update order for the same aggregate, choose consistent keys/partitioning and revision guards. Do not merge offsets from P0/P1 into a global max.

## 26. Java Design: Separating `SourcePosition`, `EventId`, and `Checkpoint`

A multi-source interface should not pretend every position is a `long`.

```java
public sealed interface SourcePosition
        permits MongoPosition, RedisPosition, Neo4jPosition,
                CassandraPosition, DynamoShardPosition {}

public record MongoPosition(
    org.bson.BsonDocument token
) implements SourcePosition {}

public record RedisPosition(
    String stream,
    String entryId
) implements SourcePosition {}

public record Neo4jPosition(
    String database,
    String changeId
) implements SourcePosition {}

public record CassandraPosition(
    String nodeId,
    String segment,
    long byteOffset
) implements SourcePosition {}

public record DynamoShardPosition(
    String streamArn,
    String shardId,
    String sequenceNumber
) implements SourcePosition {}
```

**Design idea**: use sealed types to prevent passing the wrong token across adapters. It does not dictate the serialization format for real connectors—for instance, a Cassandra connector may use an offset schema other than a byte offset.

### 26.1. A Normalized Event Envelope with Provenance

```java
public record ChangeEnvelope<T>(
    String sourceName,
    String partitionKey,
    String eventId,
    String entityId,
    long entityRevision,
    String operationType,
    SourcePosition position,
    T payload
) {}
```

If the source lacks `entityRevision`, do not substitute a local timestamp arbitrarily. Use source-specific ordering/operation identity or application-level source snapshot/fencing. `eventId` must stay stable across replays.

### 26.2. Separating Source Reader and Sink Writer

```java
public interface ChangeSource<T> {
    reactor.core.publisher.Flux<ChangeEnvelope<T>> streamFrom(
        SourcePosition checkpoint
    );
}

public interface ProjectionWriter<T> {
    reactor.core.publisher.Mono<ApplyOutcome> applyIdempotently(
        ChangeEnvelope<T> event
    );
}

public interface CheckpointStore {
    reactor.core.publisher.Mono<Checkpoint> load(
        String consumerId,
        String partitionId
    );

    reactor.core.publisher.Mono<Checkpoint> persistApplied(
        Checkpoint expected,
        SourcePosition newAppliedPosition
    );
}

public enum ApplyOutcome {
    APPLIED,
    ALREADY_APPLIED,
    REJECTED_REQUIRES_REPAIR
}
```

`Checkpoint` is an application type holding source identity, current position, fencing epoch, and audit metadata. `persistApplied` must enforce **CAS/fencing semantics** instead of blind overwrites under multi-instance execution, returning the **newly committed Checkpoint** for the worker to pass as expected state on the next event.

### 26.3. Interfaces Do Not Create Identical Guarantees

`ChangeSource.streamFrom` requires distinct implementations for MongoDB tokens, Redis group PELs, Neo4j CDC, Cassandra collectors, or Kafka offsets; do not assume one shared `Flux` gives every source identical retry/resume behavior.

## 27. Java Reactor Pipeline: Ordered Commit Within a Partition

For a partition owned by **one subscription/worker**, sequential processing keeping the latest checkpoint:

```java
public Mono<Void> runPartition(
    String consumerId,
    String partitionId
) {
    return checkpointStore.load(consumerId, partitionId)
        .flatMapMany(initial ->
            Flux.defer(() -> {
                // State belongs strictly to this subscription.
                var progress =
                    new java.util.concurrent.atomic.AtomicReference<>(initial);

                return changeSource.streamFrom(initial.position())
                    .concatMap(event ->
                        projectionWriter.applyIdempotently(event)
                            .flatMap(outcome -> {
                                if (outcome ==
                                        ApplyOutcome.REJECTED_REQUIRES_REPAIR) {
                                    return Mono.<Checkpoint>error(
                                        new IllegalStateException(
                                            "Repair required"
                                        )
                                    );
                                }

                                Checkpoint expected = progress.get();
                                return checkpointStore.persistApplied(
                                        expected,
                                        event.position()
                                    )
                                    .doOnNext(progress::set);
                            })
                    );
            })
        )
        .then();
}
```

**Important:** `concatMap` keeps `progress` updates in order within this subscription; after each successful `persistApplied`, the expected value for the next event comes from the **just-persisted checkpoint**, not the initial one. This remains a skeleton: add leases/fencing, source identity checks, driver cleanup, a reconnect supervisor, and CAS in the checkpoint store. Never share `progress` across multiple partitions/subscriptions or switch to concurrent `flatMap` assuming order holds.

### 27.1. A Clearer Stateful Consumer

Intent-clarifying pseudocode:

```text
checkpoint = checkpointStore.load()
while lease remains valid:
    event = source.nextAfter(checkpoint.position)
    outcome = sink.applyIdempotently(event)
    if outcome is APPLIED or ALREADY_APPLIED:
        checkpoint = checkpointStore.advanceCAS(
            expected = checkpoint,
            newPosition = event.position
        )
    else:
        pause and require repair
```

In Reactor, implement with a state carrier inside `concatMap` or an actor/partition worker with serialized state. Never use a shared mutable `AtomicReference` with concurrent `flatMap` losing ordering control.

### 27.2. Do Not Call `subscribe()` Internally and ACK Immediately

```java
// WRONG: subscribe is fire-and-forget.
sink.applyIdempotently(event).subscribe();
return checkpointStore.persistApplied(
    currentCheckpoint, event.position()
);
```

`persistApplied` can complete before the write. Properly **compose publishers** via `then(...)` rather than subscribing separately and detaching lifecycle from checkpointing.

### 27.3. Source Reconnect Must Reload State

With a standard `retryWhen`, upstream resubscribe may restart from an earlier captured token. A supervisor should:

1. Catch retryable errors.
2. Cancel/close the old source subscription.
3. Apply bounded backoff/jitter.
4. **Reload the persisted checkpoint**, checking lease/epoch.
5. Open a new stream at the appropriate mark.
6. Deduplicate any replayed events.

## 28. Transactional Checkpointing and Fencing Inside the Same Sink

If the sink is MongoDB, a transaction can update the projection and checkpoint collection **in the same MongoDB transaction** per deployment support. Pseudocode:

```text
begin MongoDB transaction
  UPSERT projection entity with sourceRevision guard
  INSERT/VERIFY operation ledger eventId
  CAS checkpoint:
    sourceId + partitionId + ownerEpoch + previousToken
    -> newToken
commit
```

If the commit ACK is lost, verify via the ledger/checkpoint rather than simply assuming rollback. Transaction size/lifetime, write conflicts, and multi-document transaction limits must be checked.

### 28.1. Do Not Expect a Single Transaction Across Multiple NoSQL Stores

When MongoDB is source, Neo4j is projection, and Redis is checkpoint:

```text
Mongo CDC -> Neo4j apply -> Redis checkpoint
```

No default shared ACID transaction exists. Use idempotent Neo4j `MERGE`/uniqueness/operation ledgers, Redis checkpoints with persistence/leases, and reconcile when a phase fails.

### 28.2. Outbox Pattern Links Source Writes to Events

If the application controls source writes directly, it can write the business record + outbox event in the same **source database** transaction. A connector reads the outbox and fans out; this closes the dual-write gap between source record and event creation.

Still, an outbox does not make Kafka/Redis/Neo4j consumers exactly-once. Downstream still requires idempotency/ack discipline.

### 28.3. Dedup Ledgers Need Retention

An operation ID can be retried days later. If the dedup ledger is purged before the maximum replay window, old events can re-apply. Size retention around source history, queue redelivery, DR/rebuilds, and business requirements.

## 29. Handling Disconnects: Who Decides When to Retry?

A reconnect strategy should specify:

| Error Type | Retry? | What to Do Before Resuming? |
| --- | --- | --- |
| Connection reset/read timeout | Yes, bounded | Close cursor, reload checkpoint |
| Primary failover/election | Yes, driver-aware | Verify owner/source identity |
| Auth expired | After refreshing credentials | Do not bypass security |
| Permission revoked | Not blindly | Fix IAM/roles |
| Invalid token/source scope | No | Stop and investigate/bootstrap |
| History trimmed | Do not replay from old mark | Gap/reconciliation/rebuild |
| Sink throttled/transient 5xx | Yes | Idempotency, bounded backoff |
| Sink validation/schema fail | Not blindly | Quarantine/repair |
| Checkpoint CAS stale owner | No | Release ownership/reload lease |
| Write timeout after send | Outcome UNKNOWN | Reconcile `eventId`/revision |

### 29.1. Retry Budget Must Be Smaller Than Retention Risk

If the event log holds only one day, a reconnect loop retrying the same failure for 36 hours lets history vanish. Once attempt/time budgets expire, the pipeline should **pause and alert**, not silently spin in "retrying" forever.

### 29.2. Avoid Retry Storms When the Source Recovers

100 pods reconnecting simultaneously to MongoDB/Redis can cause a load spike. Use exponential backoff+jitter, cap connection attempts and resource pools, and rate-limit cleanup/recreation so backlogs do not worsen.

### 29.3. Circuit Breakers Do Not Pause Backlog Aging

Circuit breakers protect resources when a sink is unavailable, yet source retention keeps advancing. When a breaker stays open too long, alert on **remaining retention headroom** and switch to durable buffering or rebuild.

## 30. Subscription Cancellation, Shutdown, and Source Cursor Lifecycle

A running `Flux` can be cancelled when:

- The pod receives SIGTERM.
- The worker loses its lease.
- A circuit breaker/supervisor stops the source.
- An HTTP client disconnects.
- A Reactor timeout operator switches to fallback.

**Cancel** asks the stream to stop reading/running; it does not prove in-flight writes were rolled back.

### 30.1. Graceful Shutdown in the Right Order

```text
STOP accepting new work
STOP fetching source batches
DRAIN in-flight operations within deadline
VERIFY durable sink acknowledgments
ADVANCE contiguous checkpoints
ACK source pending entries if protocol requires
CLOSE source cursor/session
RELEASE lease/ownership
EXIT
```

If the deadline hits before in-flight work completes, keep the old checkpoint and allow replay; never advance the mark merely for a "clean" shutdown.

### 30.2. HTTP Subscribers Must Not Own Durable CDC Workers

An SSE subscription serving a UI gets cancelled when the user closes a browser tab. If the CDC worker only runs inside a `GET /events` response, user disconnects halt business synchronization. Separate workers/source processors with independent lifecycles from display streams.

### 30.3. Resource Cleanup Covers All Three Paths

With Reactor, `usingWhen` can manage async cleanup for complete/error/cancel, while `doFinally` records outcomes. Test:

- Query cursor closes after an error.
- Retries do not keep an old cursor alive concurrently.
- Session/connection leases return to the pool.
- Unapplied pending events can still replay.
- Leases are not released before finishing/abandoning in-flight sink calls per policy.

## 31. Per-Key Ordering, Tombstones, and Version Guards

CDC does not just need "every event seen"—it needs **the right version** applied.

```text
E100: order-701 revision 10 -> PENDING
E101: order-701 revision 11 -> PAID
E102: order-701 revision 12 -> DELETED
```

If E102 applies first and E101 retries later, a naive `upsert(status=PAID)` can resurrect the deleted record. Needed:

- Authoritative monotonic versions.
- Per-key ordered processing or atomic revision CAS.
- Tombstones/deletion ledgers with version.
- Stable idempotency keys.
- Query filters excluding deleted revisions.

### 31.1. Do Not Arbitrarily Replace Source Revisions with Wall Clocks

Multiple sources/hosts suffer clock skew. A worker's `Instant.now()` does not guarantee E101 happened before E102. If the source has no revision, choose a sequence/protocol with provable ordering or treat conflicts as needing reconciliation.

### 31.2. Checkpoint Coverage Differs from Materialized View Correctness

A worker can checkpoint E102 while the sink still holds `PAID` because it skipped the delete handler. A valid processing checkpoint does not prove the business projection is right; add audit/invariant tests:

```text
source says DELETED rev12
target must not expose order-701
ledger must report applied rev12
```

### 31.3. Rebuilds Must Never Resurrect Deleted Content

During snapshot+CDC, a backfill worker may be indexing an old revision right when a newer delete event already processed. Revision fences and deletion ledgers must apply during new index construction as well, not only in steady state.

## 32. Multi-Consumer Operations: Leases, Rebalances, and Ownership

Scaling 10 workers across 100 partitions requires managing:

- Partition-to-owner assignment.
- Lease timeouts/heartbeats.
- Monotonically increasing fencing epochs on ownership changes.
- In-flight draining and checkpoint commits.
- Safe handoff during rebalances.
- Rules preventing two active writers.
- Idempotency and source revision guards.

### 32.1. Rebalance Is a Normal Disconnect

Kafka consumer group rebalances, Redis worker replacements, and shard reassignments all shift ownership. Do not log every rebalance as "database corruption", yet ensure old owners cannot checkpoint against a stale epoch.

### 32.2. Leases Must Have Fencing

```text
worker A epoch=20
  paused for GC
lease expires
worker B epoch=21
  commits E201

A wakes with E210 and stale epoch 20
  checkpoint must reject
  sink writes must be fenced or idempotent
```

A distributed lock without fencing still lets an old owner execute a late write.

### 32.3. Do Not Separate Ownership from Sink Correctness

Checkpoint CAS prevents wrong cursor advances, yet if the sink already received an old write, business state can still regress. Enforce source revision CAS, deterministic event IDs, or sink-enforced single-writer ownership.

## 33. Checkpoint Security and Recovery

A resume token/offset can contain source metadata; a checkpoint can reveal tenant/source identity or tie to data-read privileges. Required:

- Encrypt connections and checkpoint storage.
- Restrict read/write permissions on checkpoints to the exact service role.
- Never place raw tokens into public URLs or metric labels.
- Validate source scope, tenant, and pipeline fingerprint before resuming.
- Audit manual resets, rebuilds, and ownership transfers.
- Never silently run `start at latest` to mask permission errors.
- On privacy-mandated deletions, ensure replays do not resurrect revoked documents.
- Distinguish checkpoint corruption from invalid credentials; do not overwrite checkpoints to "fix" errors.

### 33.1. Do Not Treat Tokens as Credentials, Yet Protect Them

A token alone might not grant source access without IAM/DB credentials, but it can leak environment details or guide queries; treat it as an ACL-protected operational secret/metadata, never public.

### 33.2. Enforce Tenant Context Across Retries

A worker reading tenant A's checkpoint and retrying with tenant B's context due to mutable global state can read/write the wrong tenant's data. Derive the tenant from a trusted principal/job manifest and bind it to both the checkpoint key and every query/filter across all reconnects.

## 34. Metrics for Observing Progress

| Group | Suggested Metric | Meaning |
| --- | --- | --- |
| Source ingest | `events_read_total` | How many events received |
| Sink application | `events_applied_total` | How many durable effects |
| Duplicate detection | `events_already_applied_total` | Replay/idempotency hits |
| Checkpoint | `checkpoint_committed_total` | Advances persisted |
| Last applied | `applied_source_position` (opaque in logs) | Durable mark per partition |
| Lag | `cdc_lag_seconds` / source sequence delta | Risk of exceeding retention |
| Retention | `history_headroom_seconds` | Time left before trimming |
| Reconnect | `reconnect_attempts_total` | Connection health |
| Retry | `retry_budget_exhausted_total` | Needs operator intervention |
| Gap | `source_gap_detected_total` | Rebuild required |
| PEL | `redis_pending_entries` | Un-XACKed entries |
| Cassandra CDC | `cdc_raw_bytes` | Write-blocking risk |
| Lease | `stale_fencing_attempts_total` | Contending owners |
| Security | `cursor_scope_mismatch_total` | Wrong tenant/source/pipeline |
| Deletions | `tombstone_application_lag` | Resurrection risk |
| Outcome unknown | `write_unknown_total` | Needs reconciliation |

### 34.1. Never Use Raw Tokens as Labels

Opaque resume tokens have high cardinality and may be sensitive. Metric labels should use store, partition class, operation type, error class, and deployment; detailed tokens belong in secured logs/traces only when truly needed.

### 34.2. Monitor Retention Headroom

A pipeline still marked "running" with 22 hours of applied lag on a 24-hour DynamoDB Stream is a critical warning. Measure headroom from source retention, consumption throughput, and applied checkpoints—not just reconnect counts.

### 34.3. Verify Outcomes via Reconciliation

Do not rely solely on pipeline counters:

- Count of eligible source entities vs. target distinct IDs.
- Applied revision watermark.
- Tombstones/deletes reflected.
- Zero missing events across every partition.
- No duplicate business side effects.
- ACL/tenant invariants.
- Unresolved poison/DLQ rate.

## 35. Disconnect and Checkpoint Test Matrix

A unit test merely verifying `sink.applyIdempotently` was called is insufficient. Test each interval in an event's lifecycle.

| Code | Fault / Condition | Result to Prove |
| --- | --- | --- |
| T01 | Consumer crashes before receiving event | Restarts from last committed checkpoint |
| T02 | Received E101, crashes before sink call | E101 replayed |
| T03 | Sink call sent, response lost before ACK | UNKNOWN; idempotency/reconcile |
| T04 | Sink commits, checkpoint not yet written | E101 replayed with no double effect |
| T05 | Checkpoint committed, Redis XACK not called | E101 pending/reclaimed, deduped then ACKed |
| T06 | Redis XACK before sink write | Test catches data-loss design; fix order |
| T07 | MongoDB watch has no events in one poll | Not treated as stream complete |
| T08 | MongoDB `resumeAfter` valid token | Receives events after checkpoint |
| T09 | MongoDB `invalidate` event | Does not use `resumeAfter` across invalidate |
| T10 | Mongo oplog lacks token | `GAP_DETECTED`, never start from now |
| T11 | Mongo watch pipeline fingerprint changed | Validly rejected/re-bootstrapped |
| T12 | Mongo BSON token has fields besides `_data` | Serialized/deserialized intact |
| T13 | Redis worker dies with pending E101 | `XAUTOCLAIM` then apply + ACK |
| T14 | Low Redis idle threshold, two workers claim | No double business effect |
| T15 | Redis PEL entry trimmed | Gap alert/reconcile; never silently ACK |
| T16 | Neo4j database restore/wrong DB token | Invalid change ID detected |
| T17 | Neo4j CDC log retention expired | Does not reset to current ID automatically |
| T18 | Cassandra CDC collector lag/disk quota | Alert before source writes blocked |
| T19 | Cassandra segment partially processed then restart | Resumes/dedups per connector protocol |
| T20 | DynamoDB shard iterator expired | Recreates iterator from checkpoint sequence |
| T21 | DynamoDB Streams exceeds 24h retention | Gap/rebuild |
| T22 | Child shard after parent closes | No missed shard lineage |
| T23 | Kafka connector crashes before offset flush | Replay possible; sink idempotent |
| T24 | Kafka consumer rebalance while in-flight | Old owner fenced, checkpoint accurate |
| T25 | E102 completes before E101 | Checkpoint does not jump past E101 |
| T26 | Stale-epoch worker wakes up | CAS checkpoint rejected |
| T27 | Old worker writes sink late after delete | Revision/tombstone fence blocks it |
| T28 | Checkpoint store unavailable | Does not ACK source prematurely |
| T29 | 100 pods reconnect simultaneously | Backoff/jitter; no storm |
| T30 | Auth/permission revoked | Fail closed; do not swap tokens to bypass |
| T31 | Shutdown mid-100 in-flight events | Bounded drain; remainder replays |
| T32 | Delete event during active backfill | Deleted entity not resurrected |
| T33 | Snapshot+CDC with concurrent inserts/updates | Zero gaps; coverage accurate |
| T34 | Unparseable poison event | Quarantined/repaired; checkpoint does not skip blindly |
| T35 | Index/cursor queried under wrong tenant | Scope mismatch rejected |
| T36 | Replay after DLQ retention expires | Runbook resolves gap transparently |

### 35.1. Tests Need Exact Fault Injection Points

```mermaid
flowchart LR
    A["Receive event"] --> B["Send sink write"]
    B --> C["Sink commit"]
    C --> D["Persist checkpoint"]
    D --> E["ACK source"]
    A -. Fault1 .-> F1["Crash before sink"]
    B -. Fault2 .-> F2["Unknown write outcome"]
    C -. Fault3 .-> F3["Replay possible"]
    D -. Fault4 .-> F4["Pending redelivery"]
```

A fault **after commit before response** differs from a fault **before sending**, even though Java observes a timeout in both. Use a controlled proxy/test harness or fault-injection hooks in staging—never cause failures in production.

### 35.2. Verify Source and Sink State, Not Only API Responses

A test should read back:

- Source event ID/revision exists.
- Sink state is correct, with no duplicates/staleness.
- Where the durable checkpoint was actually saved.
- Corresponding PEL/committed consumer offset (if source has ACK).
- Actual application count/ledger entries.
- Recovery state/alerts on gaps.

Merely calling `StepVerifier.verifyComplete()` on a fake publisher does not prove transactions and ACKs in external stores.

## 36. Java Test Example for Commit Order and Replay

Given interfaces:

```java
public interface Sink {
    reactor.core.publisher.Mono<Void> apply(String eventId);
}

public interface CursorStore {
    reactor.core.publisher.Mono<Void> save(String token);
}
```

A test using Reactor `Sinks.One` to control sink completion:

```java
import reactor.core.publisher.Mono;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

@Test
void doesNotCheckpointBeforeSinkAcknowledges() {
    Sinks.One<Void> sinkAck = Sinks.one();

    AtomicInteger writes = new AtomicInteger();
    AtomicReference<String> savedToken =
        new AtomicReference<>();

    Sink sink = eventId -> Mono.defer(() -> {
        writes.incrementAndGet();
        return sinkAck.asMono();
    });

    CursorStore cursor = token -> Mono.fromRunnable(
        () -> savedToken.set(token)
    );

    Mono<Void> processing = sink.apply("E101")
        .then(cursor.save("TOKEN_E101"));

    StepVerifier.create(processing)
        .expectSubscription()
        .then(() -> {
            assertEquals(1, writes.get());
            assertNull(savedToken.get());
            sinkAck.tryEmitEmpty();
        })
        .verifyComplete();

    assertEquals("TOKEN_E101", savedToken.get());
}
```

This is a unit test of **publisher ordering**, not proof of durable sink commit on a real database. `Sinks.One` lives in memory; integration tests must simulate a commit happening while the ACK is dropped.

### 36.1. Testing Replay After Checkpoint Failure

```text
Initial checkpoint: TOKEN_E100
Event E101 reaches sink: APPLIED
Checkpoint save TOKEN_E101 fails
Restart from TOKEN_E100
E101 delivered again
Sink returns ALREADY_APPLIED
Checkpoint advances TOKEN_E101
Final state: one logical effect
```

Assert the effect count, not just call count: the sink may receive two requests while business state reflects exactly one execution.

### 36.2. Testing Contiguous Progress

```text
E100 processing slow
E101 done
E102 done

Checkpoint must remain before E100
E100 completes
Checkpoint may advance through E102
```

If source tokens are opaque, the test uses **internal batch ordinals** strictly to track contiguous acks, never serializing ordinals as substitutes for source tokens.

### 36.3. Testing Reconnect Does Not Use a Stale Checkpoint

The worker initially opens from `TOKEN_E100`, applies E101/E102, and persists `TOKEN_E102`. When the socket resets, the supervisor must reload `TOKEN_E102` from the durable store instead of creating a new publisher with `TOKEN_E100` captured in an old closure.

## 37. Scenario Exercises

### A. Checkpoint Before Sink Write

A worker receives E101, immediately saves the resume token, and then updates Neo4j. Neo4j times out and the worker restarts.

**Question:** can the event be lost? How should it be fixed?

**Hint:** checkpointing before durable sink creates a gap. Save after commit, and rely on sink idempotency when ACKs are lost.

### B. No Events for 30 Seconds

Mongo change stream `tryNext()` returns null. The worker treats it as `onComplete` and shuts down the job.

**Hint:** null on a poll is idle; long-lived streams continue waiting, governed by shutdown signals/health checks. High-watermark tokens can be updated when supported by the driver on safe boundaries.

### C. Retrying MongoDB After Collection Drop

The change stream receives `invalidate` when a collection is dropped and recreated. The worker simply calls `resumeAfter(invalidateToken)`.

**Hint:** `startAfter` crosses `invalidate` to open a new stream; however, you must still verify source identity, content reconstruction, and projection rebuild.

### D. Truncated BSON Token

The checkpoint store only saves `token._data` and drops `_typeBits`. After a driver upgrade, resuming fails.

**Hint:** store **`BsonDocument`** intact, with serialization versioning and round-trip tests.

### E. Redis Group Reading Only `>` After Restart

Consumer-A received E101 without XACKing and crashed. Consumer-B only reads `XREADGROUP ... >` and never sees E101.

**Hint:** PEL recovery via `XPENDING`/`XAUTOCLAIM`/`XCLAIM`, idempotent apply, then ACK.

### F. Redis `XAUTOCLAIM` Too Early

E101 needs 2 minutes to apply, yet min-idle-time is only 10 seconds. Two consumers process it concurrently.

**Hint:** align capacity/idle timeouts with SLAs, use heartbeats/ownership, and enforce an idempotent sink. Claim is not a distributed exactly-once lock.

### G. Neo4j Change ID from Another Database

A worker saves a CDC ID from `neo4j` and uses it on `tenant_b` after changing database config.

**Hint:** change IDs are database-local; validate checkpoint key/scope and abort/re-bootstrap. Neo4j bookmarks cannot substitute for change IDs.

### H. Cassandra CDC Disk Quota Full

The collector fails for three days, `cdc_raw` fills up, and Cassandra begins rejecting writes.

**Hint:** alert on headroom, size/design capacity, restore the collector, and never delete unprocessed segments as a quick fix.

### I. DynamoDB Streams Down Over 24 Hours

An app holds the last sequence number, yet experiences 48 hours of downtime.

**Hint:** records may have been trimmed. Lost data cannot be resumed; rebuild/snapshot/reconcile and establish a new stream boundary.

### J. Two Partitions Share the Same Offset Number

Kafka P0 and P1 both have offset 100. The app saves a single `max=100` for the whole topic.

**Hint:** offsets are per-partition; never merge into a global position.

### K. Highest Checkpoint from Fast Task

E101 and E102 finish; E100 is still applying. Java saves E102.

**Hint:** contiguous prefix; never checkpoint past unapplied E100.

### L. A Pod Loses Its Lease Unknowingly

Worker A epoch=5 pauses; worker B epoch=6 takes the partition. A wakes up and saves checkpoint E200.

**Hint:** CAS/fencing epoch rejects A; the sink needs idempotency/revision guards so A cannot regress state.

### M. Schema-Change Poison Event

Event E101 fails to parse after a schema migration. The worker saves checkpoint E101 and moves on.

**Hint:** event loss. Durable quarantine, fix decoder, or execute an approved/audited skip decision.

### N. Backfill First, Enable Stream Later

A job scans 2 million records over 3 hours, opening the change stream only after the scan completes.

**Hint:** gap between scan and stream; capture first or use a source-guaranteed snapshot+log boundary, then replay/verify.

### O. Sink Committed Yet App Saw Timeout

Redis `INCR` or Neo4j `CREATE` committed, ACK lost; worker retries and increments a second time.

**Hint:** `UNKNOWN`, stable operation IDs, ledgers, conditional writes, `MERGE`/constraints per business invariant; never retry blindly.

### P. HTTP Client Disconnect Stops Job

A WebFlux endpoint runs the entire CDC projector inside the request. Closing the browser tab cancels the whole pipeline.

**Hint:** decouple durable worker lifecycle from HTTP subscribers; SSE should only stream read/status updates.

## 38. Anti-Patterns and Fixes

| Anti-pattern | Consequence | Replace With |
| --- | --- | --- |
| Save token right on read | Can skip unapplied events | Commit checkpoint after sink ACK |
| Complete stream on empty poll | Consumer dies when source idles | Long-lived polling + lifecycle |
| Token is just a Java timestamp | Outside source protocol | Opaque source resume token |
| Parse/increment token manually | Invalid cursor | Keep BSON/ID/offset intact |
| Use paging state as CDC offset | Does not track mutations | CDC-specific position |
| Reconnect retry without reloading checkpoint | Replays huge history/stale state | Reload durable applied cursor |
| One offset for multiple partitions | Skips events | Per-shard/per-partition offsets |
| Checkpoint max finished ID | Skips smaller in-flight events | Contiguous completed prefix |
| Don't pin source pipeline/options | Resumes wrong scope | Checkpoint fingerprint |
| Mongo `resumeAfter` across invalidate | Invalid stream resume | `startAfter` + rebuild policy |
| Expired token starts at "now" | Silently loses history | `GAP_DETECTED` + rebootstrap |
| Redis reads only `>` | Orphaned pending messages | `XPENDING`/`XAUTOCLAIM` recovery |
| Redis `XACK` before commit | Data loss | Durable sink then ACK |
| Redis `XTRIM` ignoring consumers | Lost event payloads | Retention/reconciliation |
| Redis `XAUTOCLAIM` minIdle too short | Two consumers process together | Ownership + idempotency |
| Cassandra CDC segments kept unbounded | CDC disk full, write failures | Collector capacity/runbook |
| Neo4j bookmark as change ID | Wrong cursor type | `db.cdc.query` ID |
| Use MongoDB checkpoint on another tenant | Cross-tenant leak | Source/tenant scoped keys |
| No fencing on leases | Old worker writes late checkpoint | Epoch CAS, sink revision guards |
| Random event ID per retry | Cannot deduplicate | Stable intent/event ID |
| Dedup ledger expires before replay window | Old event double applied | Retention matching recovery policy |
| Unlimited retries on every error | Retry storm, history trim | Error classification + bounded budget |
| `subscribe()` async write then checkpoint immediately | Checkpoint before sink | Compose `Mono`/`Flux` via `then`/`concatMap` |
| One transaction across Redis+Neo4j+Mongo | Fake atomicity | At-least-once/outbox/ledger |
| Checkpoint moved means target is right | Deletes/schemas may still be wrong | Business reconciliation |
| Backfill first, CDC later | Misses writes in gap | Snapshot+CDC boundary |
| Never test lost ACKs | Double side effects in production | Fault injection after commit |
| Don't decouple durable worker from HTTP | User disconnect stops sync | Independent worker lifecycle |

## 39. Code Review and Deployment Checklist

### 39.1. Source and Cursor

- [ ] Identified source scope, database, collection/stream/table, and deployment identity?
- [ ] Tokens/IDs/offsets preserved **opaque** per the source SDK?
- [ ] Distinguished source CDC cursors from query paging cursors?
- [ ] Included pipeline/options fingerprint and checkpoint schema version?
- [ ] Can serialize/deserialize tokens intact across restarts?
- [ ] If multiple partitions/shards exist, tracked separate checkpoints per partition?
- [ ] Bootstrap strategy with gap-free snapshot+CDC boundary?
- [ ] Understood invalidation/history retention of the specific source?
- [ ] Policy for expired tokens without silently starting at latest?

### 39.2. Sink, Checkpoint, and ACK

- [ ] Sink writes idempotent by event ID/aggregate revision?
- [ ] Guards prevent older events from overwriting newer revisions?
- [ ] Tombstones/deletion ledgers prevent resurrecting deleted entities?
- [ ] Checkpoints advance **only after** durable sink acknowledgment?
- [ ] Contiguous-prefix commits when concurrency > 1?
- [ ] If sink and checkpoint share a transaction, isolation/limits verified?
- [ ] If in different stores, replay handled via deduplication?
- [ ] Redis `XACK` or broker commits executed after sink/checkpoint per policy?
- [ ] `ACK`/checkpoint timeouts handled via `UNKNOWN` outcome?
- [ ] Dedup retention covers full retry/redelivery/rebuild window?

### 39.3. Reconnect, Ownership, and Operations

- [ ] Retry owner, backoff/jitter, time budgets, and error classification defined?
- [ ] Each reconnect reloads the last **applied** checkpoint?
- [ ] Old source cursors/sessions closed before opening new connections?
- [ ] Leases/fencing for multi-worker/partition ownership?
- [ ] Old workers prevented from advancing checkpoints or regressing sink?
- [ ] Graceful drain and replay of unfinished in-flight work?
- [ ] Monitoring for lag, retention headroom, stuck pending items, and CDC disk?
- [ ] `GAP_DETECTED` and rebuild/restore runbooks?
- [ ] Fault injection before/after sink commits and checkpoints?
- [ ] Failover, rebalances, and pod restarts tested on realistic topology?

### 39.4. Security and Business Correctness

- [ ] Checkpoint store has ACL/tenant isolation and TLS?
- [ ] Raw tokens/PII excluded from metric labels?
- [ ] Auth/permissions re-verified on reconnect?
- [ ] Replays cannot recreate privacy-erased data?
- [ ] Source/target revision reconciliation and delete verification?
- [ ] Audit trail for manual cursor resets/skips/rebuilds?
- [ ] Delivery guarantees documented per connector/engine version?
- [ ] Limitations of Redis Pub/Sub, Cassandra paging, and Mongo `updateLookup` documented?

## 40. Brief On-Call Runbook When a Consumer Is Interrupted

When monitoring alerts on rising CDC lag, reconnect loops, or invalid tokens, proceed in order:

1. **Confirm source and scope**: connector, database/tenant, partition, pipeline version; avoid touching the wrong consumer.
2. **Read checkpoint state**: last applied position, owner epoch, last updated time, and source history headroom; do not edit tokens manually.
3. **Classify error**: transient network, auth, schema, invalid cursor, trimmed history, sink/CP failure.
4. **Inspect sink**: check whether business revisions/tombstones/ledgers show applied events near the checkpoint.
5. **Enforce ownership**: release stale owners, bump fencing epochs, ensure two workers are not committing the same mark.
6. **If transient**: bounded reconnect, reload durable checkpoint, idempotent replay, monitor lag.
7. **If history missing**: mark `GAP_DETECTED`, halt auto-resets, initiate snapshot+CDC/reconciliation plan.
8. **Verify deletions/ACLs**: ensure source deletes are not resurrected by backfill/replay.
9. **Verify catch-up**: source head/target watermark, per-partition coverage, duplicates, pending backlog.
10. **Record audit**: before/after positions, root cause, operator actions, and proof of recovery.

Never flip `status=RUNNING` or delete checkpoints to turn dashboards green without proving the target is accurately synchronized.

## 41. Takeaways

- **A resume token is a source position; a checkpoint is a durably processed position.** The two match only when no events remain in flight and the checkpoint has committed.
- **Write sink first, save checkpoint after** is the foundational rule to avoid skipping events. Crashing after sink but before checkpoint requires accepting replay.
- **At-least-once + idempotency** is usually the pragmatic choice. Exactly-once effects require explicit transactions/fencing/dedup—they do not come automatically from Reactor or CDC.
- **Different sources have different cursors**: MongoDB BSON tokens, Redis groups/PELs, Neo4j CDC change IDs, Cassandra CDC commitlogs, DynamoDB Streams shard sequence numbers.
- **MongoDB `resumeAfter` differs from `startAfter`**, and tokens only work while oplog history remains and pipeline/options match.
- **Redis `XREADGROUP ... >` does not reclaim pending entries**; you need `XPENDING`/`XAUTOCLAIM` and `XACK` after durable sink writes.
- **Neo4j change IDs are not causal bookmarks**, Cassandra paging states are not CDC offsets, and temporary DynamoDB shard iterators are not long-term checkpoints.
- **Never checkpoint past in-flight events**: process sequentially per partition or commit via a contiguous prefix.
- **When history is trimmed, never silently start at "now"**; mark `GAP_DETECTED` and run rebuild/reconciliation.
- **Leases need fencing and sink revision guards** so old workers cannot write late after losing ownership.
- **Client cancels/timeouts do not prove write rollback**. Lost ACKs leave outcomes `UNKNOWN`; use operation ledgers and idempotency.
- **Snapshot+CDC needs a gap-free boundary**, especially across long backfills.
- **Measure correctness alongside lag**: source revisions, delete/ACL state, pending entries, retry budgets, and retention headroom.

## 42. Official References

APIs, defaults, edition limits, and error codes vary by version; verify against your exact driver/server:

- [MongoDB Change Streams — Resume tokens, resumeAfter/startAfter, postBatchResumeToken](https://www.mongodb.com/docs/manual/changestreams/)
- [MongoDB Java Sync Driver — Change Streams](https://www.mongodb.com/docs/drivers/java/sync/current/logging-monitoring/change-streams/)
- [MongoDB Java Reactive Streams Driver — Change Streams](https://www.mongodb.com/docs/languages/java/reactive-streams-driver/current/logging-monitoring/change-streams/)
- [Redis — XREADGROUP and Pending Entries List](https://redis.io/docs/latest/commands/xreadgroup/)
- [Redis — XACK](https://redis.io/docs/latest/commands/xack/)
- [Redis — XPENDING](https://redis.io/docs/latest/commands/xpending/)
- [Redis — XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/)
- [Apache Cassandra — Change Data Capture](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/cdc.html)
- [Neo4j CDC — Procedures db.cdc.earliest/current/query](https://neo4j.com/docs/cdc/current/procedures/)
- [Neo4j CDC — Troubleshooting retention/invalid IDs](https://neo4j.com/docs/cdc/current/troubleshooting/)
- [DynamoDB Streams — Stream retention, shards, API](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html)
- [Debezium MongoDB Connector — Resume tokens and Kafka Connect offsets](https://debezium.io/documentation/reference/stable/connectors/mongodb.html)
- [Spring Data Redis — Redis Streams](https://docs.spring.io/spring-data/redis/reference/redis/redis-streams.html)
- [Reactor — Error Handling and Testing](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html)

**Verification scope:** This lesson covers design, Java examples, recovery strategies, and test scenarios at the Knowledge authoring stage. Source/sink checkpoint interfaces are illustrative and must be implemented for your specific engine/version. Running integration tests, fault injection on real clusters, and deeper academic content validation belong to the subsequent Content QA stage.

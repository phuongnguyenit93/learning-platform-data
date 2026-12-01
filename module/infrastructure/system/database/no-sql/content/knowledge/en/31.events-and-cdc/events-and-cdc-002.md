# Change Data Capture Using Logs, Streams, or System-Specific Mechanisms

## 1. What Problem Does CDC Solve in NoSQL Architectures?

A Java application stores order information in MongoDB, while also needing to:

- Update Elasticsearch/OpenSearch for search.
- Delete or update the Redis cache.
- Send data to an analytics warehouse.
- Emit events to the shipping service.
- Build a change history for reconciliation.

An intuitive approach is to write to the database and then send a message:

```text
Order Service
    |
    +---- 1. MongoDB: UPDATE Order O100
    |
    +---- 2. Kafka: PUBLISH OrderUpdated
```

However, if MongoDB commits in step 1 and the process crashes before step 2, the data has changed while downstream remains unaware. Reversing the order to send the message first and then commit the database introduces the risk that **a message is emitted for a change that never committed**.

**Change Data Capture (CDC)** is a technique for observing, recording, and forwarding **changes that have occurred in a data source** without requiring every application to send an independent message for every write operation.

An example architecture:

```text
                  Java Order Service
                          |
                          | commit
                          v
                      MongoDB
                          |
                    Change Stream
                          |
                          v
                      CDC Relay
                          |
                          v
                    Kafka Topics
                    /     |     \
                   v      v      v
             Search Index Cache Analytics
```

The goal is not merely “reading changes,” but **being able to catch up, resume after failures, handle duplicates, preserve ordering within the required scope, and know when to resynchronize**.

This lesson belongs to the **Events and CDC** chapter, explaining CDC based on logs, streams, and specific mechanisms in each NoSQL database, along with how to integrate them into Java applications.

## 2. Definition and Limits of CDC

**CDC** is a technique for detecting and extracting operations that alter the state of a data source, then delivering change information to a consumer or target system.

A change can be:

- Inserting/creating an item or document.
- Updating one or more fields.
- Deleting a key/document.
- Changing relationships in a graph.
- Changes via TTL, depending on what event type the product records.
- Metadata or schema changes, if supported by the capture mechanism.

The output typically contains:

```json
{
  "source": "orders-db",
  "entityId": "O100",
  "operation": "UPDATE",
  "sourcePosition": "opaque-position",
  "capturedAt": "2026-11-14T10:10:00Z",
  "after": {
    "status": "PAID"
  }
}
```

This is an **illustrative envelope normalized by an application/connector**, not the default format of MongoDB, DynamoDB, or Cosmos DB.

### 2.1. CDC Is Not a Scheduled Query Operation

CDC typically emphasizes tracking changes directly from a log/stream or notification mechanism. Still, some architectures use **polling on an `updatedAt` column or outbox table** to simulate change extraction. Polling has its own limitations and should not be advertised as equivalent to log-based CDC.

### 2.2. CDC Does Not Automatically Produce a Fully Meaningful Business Event

The database may know:

```text
Order O100.status: PENDING -> PAID
```

But it does not automatically know whether that is:

- `PaymentCaptured`;
- `PaymentAuthorizationSucceeded`;
- `OrderManuallyOverridden`;
- `FraudReviewResolved`.

A **mutation event** describes data; a **domain/integration event** describes a designed business fact. To get semantically rich events, you usually need a transactional outbox or a well-defined event mapping with clear rules.

### 2.3. CDC Does Not Guarantee End-to-End Exactly-Once on Its Own

Even if a source event is produced once, a relay or consumer can reprocess it when checkpoints/ACKs are lost. Target systems also have their own transactions and timeouts.

## 3. Four Approaches to Capturing Changes

| Collection method | Mechanism | Benefits | Limitations |
|---|---|---|---|
| Log-based CDC | Reads commit log, oplog, WAL, or replication stream | Close to source commit, avoids full data scans | Log retention, decoding, access permissions, and versions |
| Native change stream/feed | API with cursor, token, iterator, or feed | Easy to integrate, usually an officially supported interface | Ordering, history window, and payload vary by product |
| Trigger/hook | Runs logic on DB mutation | Can capture events at the write site | Increases coupling and write-path cost; durability depends on trigger |
| Polling | Scans records by version/`updatedAt`/outbox status | Easy to implement on systems without streams | Can miss deletes/changes, expensive scans, needs watermarks |

A NoSQL system can use a **native stream built atop an internal log**; the two approaches are not mutually exclusive.

### 3.1. Log-based

```text
Client write -> Storage engine -> Commit/replication log
                                        |
                                        v
                                  CDC reader
```

The source log is normally written for recovery/replication, and CDC reuses it. However, not every commit log exposes a stable **public CDC API**; reading raw logs may require officially supported tooling.

### 3.2. Native Change Feed

```text
Application -> NoSQL storage
                    |
                    v
             Managed Change Feed
                    |
               Cursor/Token
                    |
                    v
                 Consumer
```

The provider may manage part of the log decoding and publish metadata for clients.

### 3.3. Trigger

```text
OnDocumentUpdated:
    emit event / write side table
```

You must ask whether the trigger runs in the same atomic transaction, whether it can retry, what happens to the source transaction when an external destination is down, and what permissions the trigger code has.

### 3.4. Polling

```text
SELECT records
WHERE updatedAt > lastSeen
ORDER BY updatedAt, id
```

This approach can **miss** updates with the same timestamp, hard deletes, and records committed late carrying an older `updatedAt`; it requires a composite cursor, tombstones, a monotonic source version, and an appropriate overlap window.

## 4. How Does CDC Differ from Replication, Event Sourcing, and Outbox?

| Concept | Primary purpose | Data source/ordering |
|---|---|---|
| Replication | Maintain copies with identical data | Replication protocol/log |
| CDC | Extract and transmit committed changes | Native log/stream/change feed |
| Transactional outbox | Persist state and event intent in one local transaction | Outbox in the source DB |
| Event sourcing | Use event history as the authoritative source to build state | Append-only domain event log |
| Pub/Sub | Distribute messages to subscribers | Broker or notification channel |
| CQRS projection | Build a query-optimized read model | Events/CDC/commands from source |

**CDC is a change-transmission technique**; it does not decide data ownership, event modeling, or cross-service transaction semantics on its own.

### 4.1. CDC and Replication Use the Same Log but Have Different Contracts

Replication may be optimized to keep replicas identical; CDC usually must provide a feed for downstream readers with cursors/checkpoints. An internal replication protocol is not necessarily a stable consumer-facing API.

### 4.2. CDC Does Not Automatically Turn a Source Database into an Event-Sourced System

If the source stores current-state documents and merely uses CDC to sync search, it remains a **state-based database**. A CDC stream can exceed retention and does not hold the entire business history from the beginning.

### 4.3. CDC + Outbox Can Complement Each Other

```text
Local DB transaction:
    UPDATE Order.status = PAID
    INSERT Outbox(PaymentRecorded event)
    COMMIT

CDC connector reads Outbox -> Broker
```

This way CDC transports **integration events already named and atomically persisted by the application**, rather than forcing downstream consumers to guess business meaning from every field change.

## 5. End-to-End CDC Pipeline

A typical system:

```text
 Source NoSQL
      |
      | append committed change
      v
 Native log / change feed
      |
      v
 Source connector / tailer
      |
      | decode, normalize, filter, route
      v
 Broker / durable stream
      |
      | partitions, offsets
      v
 Consumer / projector
      |
      | idempotent mutation
      v
 Search / Cache / Analytics / Service DB
      |
      v
 Sink checkpoint / ACK
```

Within the pipeline, **multiple checkpoints** exist:

1. Position in the source log/change feed.
2. Offset of the event durably published to the broker.
3. Offset of the event finished by the consumer.
4. Last version or sequence applied to the sink.

Do not treat these numbers as a single milestone. A connector publishing an event does not prove Elasticsearch finished indexing it, and a committed broker offset does not prove a payment provider received a side effect.

## 6. Anatomy of a CDC Event

An illustrative envelope:

```json
{
  "eventId": "orders:partition-3:sequence-8842",
  "source": {
    "system": "orders-mongo",
    "database": "commerce",
    "collection": "orders",
    "partition": "partition-3",
    "position": "opaque-resume-token"
  },
  "operation": "UPDATE",
  "key": {
    "orderId": "O100"
  },
  "before": {
    "status": "PENDING"
  },
  "after": {
    "status": "PAID"
  },
  "changedFields": ["status"],
  "sourceTimestamp": "2026-11-14T10:00:00Z",
  "capturedTimestamp": "2026-11-14T10:00:01Z",
  "schemaVersion": 3
}
```

This is a **suggested schema**; there is no single mandatory envelope across all NoSQL databases.

### 6.1. `eventId`

Helps consumers deduplicate, but it must remain stable across relay retries. Generating a new `UUID.randomUUID()` on every publish attempt causes two copies of the same source change to look like two distinct events.

### 6.2. `sourcePosition`

Can be an offset, resume token, sequence number, shard iterator, LSN, commit timestamp, or opaque token. **Do not assume you can use `>` to compare any two arbitrary tokens.**

### 6.3. `before`/`after`

Not every feed provides both. Full document images increase bandwidth and may require enabling specific features.

### 6.4. `changedFields`

An update event might only describe a delta without a full document. The sink must know whether to apply a patch or reload state.

### 6.5. Timestamps

Distinguish **event/source time**, **commit time**, **capture time**, and **sink apply time**. Do not use receipt timestamps as a decisive order when multiple writers exist without proven guarantees.

### 6.6. Sensitive Metadata

Feeds may contain PII, payment details, or fields prior to deletion. The CDC pipeline must comply with IAM, encryption, retention, redaction, and data-governance policies.

## 7. Bootstrap: Why Tracking Only New Events Is Not Enough

When building a new search index from a database with millions of documents, a CDC listener started at the present time only receives mutations **after it starts**.

```text
Source already has 1,000,000 documents
             |
             v
Start CDC at T0
             |
             v
Search sees only changes after T0
```

Building a complete read model requires:

1. **Initial snapshot/backfill:** reading the current state.
2. **Continuous change capture:** receiving mutations that occur while the snapshot is running.
3. **Reconciliation:** stitching the snapshot and stream together without missing changes or overwriting newer state with an older snapshot.

### 7.1. Why Not Finish the Snapshot First and Then Open the Stream?

```text
T0: Snapshot starts
T1: Order O100 updated
T2: Snapshot completes
T3: CDC starts from "now"
```

If O100 was read before T1, search could retain the old value forever; changes between the snapshot read and CDC start are missed.

### 7.2. Why Not Stream First and Then Blindly Backfill Upserts?

```text
T0: CDC started
T1: CDC applies O100 version 12
T2: Backfill upserts O100 version 9
```

If the sink lacks a version guard, the older snapshot overwrites the newer event.

### 7.3. A Clear Boundary Must Be Designed

Example of a general algorithm:

```text
1. Pick a start checkpoint P0 per the source contract.
2. Open or ensure stream retention from P0.
3. Run a consistent snapshot/scan.
4. Apply the snapshot with a version guard.
5. Replay the stream from P0 in order / per source partition.
6. Persist progress durably.
7. Transition to steady-state streaming.
```

This is a **conceptual model**, not an algorithm that can be copied verbatim to every NoSQL database. How to obtain a snapshot consistent with P0 depends on the system; if the source provides no snapshot/log boundary, an overlap window or extra reconciliation is required.

## 8. Consistent Snapshot Is a Specific Guarantee

A snapshot reading millions of records can take hours. During that time, the database still accepts writes.

Snapshot levels you may encounter:

- A database transaction/snapshot timestamp within supported scope.
- A checkpointed scan that does **not** represent a single unified point-in-time state.
- A physical backup/snapshot with its own semantics.
- Per-partition/per-shard snapshots with separate checkpoints.
- Connector-provided incremental snapshots or snapshot-plus-stream modes.

### 8.1. Scans Are Not Always Consistent

If A is scanned at 10:00 and B at 10:30, the result is not automatically a consistent snapshot as of 10:00 or 10:30.

### 8.2. Watermark

A **watermark** or source position can mark the mutations covered. Watermarks must be defined per partition/shard/log; do not invent a meaningful global number if the source does not provide one.

### 8.3. Key Changes

If a primary key/partition key changes, CDC may represent it as delete+insert, a special update, or an identity change depending on the engine. Rebuilds must know how to avoid orphan records.

### 8.4. Deleted-Before-Snapshot-Finish

A record is deleted after being snapshotted but before the stream catches up; the delete event must reach the sink and win over the stale snapshot.

## 9. Source Positions, Offsets, and Resume Tokens

A connector must remember where it has read up to.

```text
Source stream: E1 E2 E3 E4 E5 E6
                     ^
               checkpoint E3
```

On restart, it resumes from the appropriate position per the source API, potentially receiving some data again.

### 9.1. Position Is Not Synonymous with Timestamp

An opaque resume token holds internal information and cannot necessarily be compared as a string or converted to an epoch timestamp.

### 9.2. Safe Checkpoint Ordering

If you do:

```text
1. Save checkpoint for E4
2. Apply E4 to sink
```

a crash between the two steps can cause E4 to be **permanently skipped**.

If you do:

```text
1. Apply E4 to sink
2. Save checkpoint for E4
```

a crash between the two steps causes E4 to be reprocessed. Consumer idempotency is required.

### 9.3. Atomic Sink Mutation + Checkpoint

When the sink and checkpoint share a supported database/transaction scope, both can be committed atomically. Otherwise, design for at-least-once delivery + deduplication/version-aware handling.

### 9.4. Multiple Partitions

Each shard/partition usually has its own checkpoint:

```json
{
  "shard-A": "sequence-101",
  "shard-B": "sequence-901",
  "shard-C": "sequence-402"
}
```

Do not use a fabricated single global offset if the connector actually reads multiple independent streams.

## 10. Retention: Source Logs Do Not Keep History Forever

A native change stream has a history window. A consumer paused for too long may be unable to resume from an old checkpoint.

```text
Log retention window
|----------------------------|
                 ^          ^
             oldest       newest

Consumer checkpoint too old < oldest => gap
```

Consequences:

- Resume tokens may become invalid/expired.
- Shard iterators become invalid.
- The source has already purged mutations that needed to be read.
- The connector can no longer guarantee full downstream accuracy.

### 10.1. Never Silently Skip to “Now”

If CDC cannot resume, jumping straight to the latest position and continuing can cause the index to miss every update/delete that occurred during the gap.

### 10.2. Proper Recovery

- Transition the pipeline into `GAP_DETECTED` state.
- Stop claiming the projection is fully synchronized.
- Identify the affected data scope.
- Rebuild/backfill using a consistent snapshot+stream algorithm.
- Perform source version reconciliation.
- Return to healthy status only after verification.
- Record the loss window and incident if applicable.

### 10.3. Capacity Planning for Retention

If a CDC consumer might be down for 8 hours and a rebuild takes 4 hours, source retention must have sufficient margin; however, you cannot simply add hours when write throughput can cause a size-based oplog to wrap around faster.

## 11. Ordering: Within What Scope?

Not every CDC stream has a **database-wide total order**.

You may encounter:

- Order within a shard.
- Order by partition key.
- Order by aggregate/item.
- Commit order within a single transaction log.
- Unordered delivery across multiple regions.
- Message broker ordering only within a single partition.

### 11.1. Example

```text
Order O100:
  version 10 -> CREATED
  version 11 -> PAID
  version 12 -> CANCELLED
```

If a consumer receives v12 then v11, a blind upsert leaves search showing `PAID` even though the source is `CANCELLED`.

### 11.2. Snapshot Events and Delta Events

- If each event contains a **full snapshot** with a monotonic version, you can apply only the newest event.
- If each event is a **delta** such as `INCREMENT +1`, skipping version 11 and applying version 12 loses a delta.
- If an event triggers a side effect, an operationId/idempotency key is required; picking the latest timestamp is insufficient.

### 11.3. Do Not Compare Sequences Across Different Streams

`shard-A:sequence=100` is not necessarily earlier or later in real time than `shard-B:sequence=90`. Joining across partitions requires correlation, transaction metadata, or a workflow.

### 11.4. Broker Partition Key

Route events with the same `aggregateId` to the same partition when per-aggregate ordered processing is needed. Repartitioning, retries, snapshotting, and concurrent producers still require explicit rules.

## 12. Transaction Boundaries and CDC

A source transaction may modify multiple documents/items. The feed may:

- Emit one event per document;
- Carry transaction ID/commit metadata;
- Batch or split records depending on the connector;
- Expose only part of the events to consumers at a given moment.

### 12.1. There Is No Automatic Cross-Sink Transaction

For example, the source atomically commits two records:

```text
Order.status = PAID
PaymentAttempt.status = APPROVED
```

CDC turns them into two events. Elasticsearch might apply the first event before the second. During that interval, the projection is **not atomically identical to the source**.

### 12.2. When an Atomic Projection Is Needed

- Design an aggregate snapshot event for fields that must appear together.
- Use a sink transaction if supported and if the full transaction group is known.
- Use event grouping/transaction metadata and apply after receiving the whole group.
- Accept eventual consistency with intermediate states in the read model.
- For critical decisions, read from the authoritative source rather than the projection.

### 12.3. A CDC “Commit” Event Differs from a Business Commit

A mutation `status=PAYMENT_PENDING` committed in the DB does not mean payment succeeded. Downstream must understand the domain state machine.

## 13. Delivery Semantics: At-Most-Once, At-Least-Once, and Exactly-Once

| Semantics | Meaning | Trade-off |
|---|---|---|
| At-most-once | Can drop events, does not retry delivery | Few duplicates, possible loss |
| At-least-once | Redelivers until acknowledged per policy | Must handle duplicates |
| Exactly-once within scope | An outcome committed once within a specific mechanism's boundary | Scope and preconditions are critical |

CDC pipelines commonly use **at-least-once across boundaries** paired with idempotent sinks.

### 13.1. Why Duplicates Are Legitimate

```text
T0: Connector sends E100 to broker
T1: Broker persists E100 successfully
T2: ACK to connector is lost
T3: Connector restarts from old checkpoint
T4: Connector sends E100 again
```

The source did nothing wrong; the network caused a single source event to be published twice.

### 13.2. Broker Exactly-Once Does Not Solve External APIs

A Kafka Streams transactional flow may provide guarantees within the configured Kafka scope. However, a consumer calling a Payment Provider over HTTP or writing to an external DB must design its own idempotency/transaction boundary.

### 13.3. Do Not Confuse Retrying Delivery with Re-Executing a Business Command

Replaying an `OrderPaid` CDC event should not re-run `chargePayment`; it is an event about an outcome that already occurred, not an instruction to charge again.

## 14. Idempotent Sinks: The Key to Reliable CDC

A sink should detect **duplicate events** and **stale versions**.

Example projection:

```json
{
  "orderId": "O100",
  "status": "CANCELLED",
  "sourceVersion": 12
}
```

Receives event:

```json
{
  "orderId": "O100",
  "status": "PAID",
  "sourceVersion": 11
}
```

Rule:

```text
IF event.version > stored.sourceVersion:
    update state and version atomically
ELSE:
    ignore stale/duplicate
```

### 14.1. Where Does the Atomic Condition Live?

In the sink database. A broken pattern:

```text
GET stored version=10
Another consumer writes version=12
Current consumer writes version=11
```

If compare and update are not atomic, the version guard still suffers from race conditions.

### 14.2. When Events Have No Source Version

You can use persisted event IDs (inbox), per-partition source positions, or rebuild from the authoritative source. Do not use `System.currentTimeMillis()` in the consumer to synthesize a “newer” order.

### 14.3. Deletes Also Need Markers

If a DELETE v12 event causes the sink to also delete `lastVersion`, an UPSERT v11 arriving later can recreate the old record. Retain a tombstone/version marker long enough or use source lookups to prevent resurrection.

### 14.4. Additive Operations

A `+1` event requires an applied-operation ID or an ordered event log; comparing only the max version while skipping gaps can lose increments.

## 15. Deletes, TTL, and Tombstones

Data deletion is often the hardest case in CDC.

### 15.1. Hard Delete

If the source emits a DELETE with a key, the sink must know which record to delete even without a full `after` image:

```json
{
  "operation": "DELETE",
  "key": { "orderId": "O100" },
  "after": null
}
```

### 15.2. Soft Delete

The application might update:

```json
{
  "deleted": true,
  "deletedAt": "2026-11-14T10:00:00Z"
}
```

CDC sees an UPDATE, not a DELETE. The sink must interpret `deleted=true` per domain/schema policy.

### 15.3. TTL Expiration

A TTL mechanism may remove data sometime after expiration; **whether the feed emits an expiration event** depends on the product, mode, and source stream semantics.

Do not assume a TTL expiry behaves identically to an explicit DELETE event in every NoSQL database.

### 15.4. Database Tombstone Differs from Broker Tombstone

- Cassandra tombstone: deletion metadata used during storage reconciliation/compaction.
- Kafka compacted-topic tombstone: typically a message with a key and null value signaling key state removal in a log-compacted topic.
- Search sink tombstone: a marker/version preventing stale events from recreating a document.

Same word “tombstone,” yet **different lifecycles and semantics**.

### 15.5. Deletion for Privacy

A CDC pipeline may copy PII to search/warehouses/backups before the source deletes it. You need a data inventory, delete propagation, retention limits, DLQ sanitization, snapshot/log retention policies, and downstream deletion policies.

## 16. Schema Evolution in CDC

NoSQL documents often have flexible schemas:

```json
// Version 1
{
  "orderId": "O100",
  "status": "PAID"
}
```

```json
// Version 2
{
  "orderId": "O100",
  "payment": {
    "state": "PAID",
    "method": "CARD"
  }
}
```

Older consumers may not know about `payment.state`.

### 16.1. Breaking Changes

- Renaming fields.
- Changing `int` to `string` or vice versa.
- Turning a nested object into an array.
- Splitting one collection into multiple collections.
- Changing primary key/partition key.
- Changing currency or date/time encoding.
- Adding an enum value that consumers do not yet understand.

### 16.2. Event Schema Version

Include the version in the envelope/payload and manage migrations:

```json
{
  "eventType": "OrderStatusChanged",
  "schemaVersion": 2,
  "payload": {
    "orderId": "O100",
    "state": "PAID"
  }
}
```

### 16.3. Expand–Migrate–Contract

1. The producer emits data compatible with both old and new schemas if possible.
2. Consumers update to read both.
3. Backfill/rebuild projections.
4. The producer switches to the new schema.
5. Drop the old schema only after the retention/replay window passes and all consumers are upgraded.

### 16.4. CDC Does Not Require Providing a Schema Registry

Some connectors support Avro/Protobuf/JSON Schema and a schema registry, while others return raw JSON/BSON only. Define the contract explicitly.

## 17. MongoDB Change Streams: Native Mechanism

MongoDB provides **Change Streams** for supported deployments (typically replica sets/sharded clusters), leveraging the oplog and internal mechanisms to emit change events.

A pipeline:

```text
MongoDB writes
     |
     v
Replica set oplog / change stream infrastructure
     |
     v
collection.watch() / database.watch() / client.watch()
     |
     v
Java Consumer
```

Events typically contain metadata such as:

- `operationType`: insert/update/replace/delete and others depending on scope/version.
- `documentKey`: identifying key.
- `namespace`: database/collection.
- `fullDocument`: if available and requested by mode.
- `updateDescription`: fields changed in an update.
- `resumeToken`: to resume from a read position.
- `clusterTime`: source timestamp with its own semantics.

### 17.1. `fullDocument` Is Not Always the After-Image at the Exact Moment of the Update

With `FullDocument.UPDATE_LOOKUP`, the driver/server may look up the document after the update event, and if the document changed again before the lookup, `fullDocument` may reflect a **newer state** than the delta event.

If you need exact before/after images under server-provided semantics, review change stream pre-/post-image features and configurations/versions instead of assuming `updateLookup` is a transactional snapshot of the event.

### 17.2. Pre/Post Images

Depending on version and collection settings, MongoDB supports change stream pre-images/post-images with dedicated retention. Not every deployment enables them by default or retains images forever.

### 17.3. Resume Token

The token is an **opaque BSON document**; do not decode it into a numeric string or sort it lexicographically.

### 17.4. Retention

The oplog history window affects resumability. Extended consumer downtime or persisting an invalid token may force a resnapshot.

## 18. Java MongoDB Driver: Watching a Change Stream

Example using the MongoDB Java Driver synchronous API; assumes a configured replica set/sharded cluster, proper permissions, and a MongoDB URI.

```java
import com.mongodb.client.ChangeStreamIterable;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.client.model.changestream.FullDocument;
import org.bson.Document;

public final class MongoChangeStreamExample {

    public static void main(String[] args) {
        String uri = System.getenv("MONGODB_URI");

        try (MongoClient client = MongoClients.create(uri)) {
            MongoCollection<Document> orders =
                    client.getDatabase("commerce")
                            .getCollection("orders");

            ChangeStreamIterable<Document> feed =
                    orders.watch()
                            .fullDocument(
                                    FullDocument.UPDATE_LOOKUP
                            );

            try (MongoCursor<ChangeStreamDocument<Document>>
                         cursor = feed.iterator()) {

                while (cursor.hasNext()) {
                    ChangeStreamDocument<Document> event =
                            cursor.next();

                    System.out.println(
                            "type=" + event.getOperationType()
                    );
                    System.out.println(
                            "key=" + event.getDocumentKey()
                    );
                    System.out.println(
                            "token=" + event.getResumeToken()
                    );

                    // Production:
                    // 1. Process idempotently at sink.
                    // 2. Persist token only after sink success.
                    // 3. Catch resume errors and recover.
                }
            }
        }
    }
}
```

### 18.1. Why This Example Is Not Enough for Production

- Does not load a prior checkpoint and use `resumeAfter(...)`.
- No handling for stream idle, network disconnects, or shutdown.
- Does not separate `UPDATE` from `DELETE`, `INVALIDATE`, or collection drop/rename.
- No handling for poison payloads or schema migrations.
- No atomic sink version/idempotency.
- `System.out.println` is not a message broker.
- No bounded retries/backoff.
- No ordering checks when scaling across multiple consumers.

### 18.2. Cursors Can Block

Sync `hasNext()`/`next()` is a blocking API. Do not invoke it on a WebFlux event-loop thread. Use the MongoDB reactive streams driver with proper flow/backpressure instead.

### 18.3. Watch Scope

Collection-level, database-level, and deployment-level watches differ in scope, permissions, and system events. Pick the narrowest scope needed.

### 18.4. Do Not Turn Change Streams into an In-Transaction Side-Effect Trigger

The listener runs **after the source change**, and consumers can experience delays/retries; you cannot use an unarrived event as proof that payment/inventory committed atomically with MongoDB.

## 19. MongoDB Resume, Invalidation, and Checkpoints

A recovery flow:

```text
Startup:
  token = checkpointStore.read("orders-consumer")
  feed = orders.watch().resumeAfter(token)

Loop:
  event = next(feed)
  applyToSinkIdempotently(event)
  checkpointStore.save(event.resumeToken)
```

This is workflow pseudocode; null tokens and appropriate change stream options must be handled.

### 19.1. When Is the Token Saved?

After the sink processes successfully and metadata is durably persisted, not immediately upon receiving the event.

### 19.2. Saving the Token Separately Can Cause Replays

If the sink commits but saving the checkpoint fails, the event arrives again on restart. This is why sinks need idempotency.

### 19.3. Do Not Assume Every Resume Token Stays Valid Forever

If required oplog entries have been pruned, `resumeAfter` may fail to recover. You must detect the error and run a snapshot/reconciliation.

### 19.4. Invalidation Events

Operations such as drop/rename can emit an `invalidate` event for a stream depending on scope; resuming after invalidation has specific semantics/APIs, and you cannot arbitrarily reuse every token like a normal event.

### 19.5. Scale-Out

Multiple consumers calling `watch()` on the same collection will receive the same events unless work is sharded/assigned. Distribute work and prevent two readers from writing duplicates to the sink, or make the sink idempotent.

## 20. MongoDB: Combining Initial Snapshot with Change Streams

An index-building workflow:

1. Determine a connector-supported snapshot and start position.
2. Ensure source oplog retention is sufficient during the snapshot.
3. Scan documents from MongoDB via a cursor with an appropriate batch size.
4. Write to Elasticsearch using a source version/consistent snapshot guard.
5. Tail changes that occurred during the scan.
6. Reconcile deletes/updates and persist the resume token.
7. Continue steady-state streaming.

### 20.1. Do Not Treat a Regular Query as a Consistent Snapshot

A `find()` spanning several minutes may see data mutating during the scan. Without snapshot isolation/connector coordination, overlap/reconciliation is necessary.

### 20.2. Do Not Increase Oplog Retention by Guessing

The oplog is constrained by size/window, and write bursts can evict history rapidly. Monitor the actual oplog window and source connector lag.

### 20.3. Consumers Can Use Change Streams to Update Caches

However, cache invalidation happens **after the source commit**, so do not rely on it for reads that require strict synchronization with the source.

## 21. DynamoDB Streams: Tracking Item Changes

DynamoDB provides **DynamoDB Streams** for enabled tables, recording item change information according to the configured stream view.

Diagram:

```text
DynamoDB Table
      |
      | committed item changes
      v
 DynamoDB Streams
      |
    shards
      |
      +--> Lambda event source mapping
      |
      +--> Custom consumer using Streams API
```

Common stream view types:

| View type | Contents |
|---|---|
| `KEYS_ONLY` | Key of the changed item |
| `NEW_IMAGE` | Item image after the mutation per semantics |
| `OLD_IMAGE` | Item image before the mutation |
| `NEW_AND_OLD_IMAGES` | Both before and after images |

Not every application needs both images; larger payloads increase bandwidth and processing cost.

### 21.1. Retention

DynamoDB Streams retains records for **approximately 24 hours** per the service contract. A consumer down longer than that window can lose the ability to replay from its old position.

### 21.2. Ordering

Records are ordered per shard/item semantics, but **you must not infer a total order across all items across all shards**. Each consumer must manage checkpoints/shard lineage.

### 21.3. TTL Deletes

DynamoDB TTL may delete items asynchronously and emit events to Streams. Metadata identifying service deletions has region- and replication-specific scope/behavior; do not assume every region receives an identical TTL event.

### 21.4. Global Tables

When using multi-region replication, Streams and change consumers in each region may observe mutations/replication events per mode semantics. Design deduplication/ordering to avoid triggering two business effects from one intent.

## 22. Java DynamoDB Streams: Processing Records

A consumer can read records using AWS SDK for Java v2 `DynamoDbStreamsClient`, or receive batches via Lambda event source mapping.

Handler pseudocode:

```java
public final class DynamoStreamProjector {

    public void handle(StreamRecordEnvelope event) {
        String eventId = event.eventId();
        String eventName = event.eventName();
        String orderId = event.key("orderId");

        if ("REMOVE".equals(eventName)) {
            projection.deleteIfNewer(
                    orderId,
                    event.sourceVersion(),
                    eventId
            );
            return;
        }

        if ("INSERT".equals(eventName)
                || "MODIFY".equals(eventName)) {

            projection.upsertIfNewer(
                    orderId,
                    event.newImage(),
                    event.sourceVersion(),
                    eventId
            );
        }
    }

    private final ProjectionStore projection;

    public DynamoStreamProjector(
            ProjectionStore projection
    ) {
        this.projection = projection;
    }

    public interface ProjectionStore {
        void upsertIfNewer(
                String id,
                Object image,
                long version,
                String eventId
        );

        void deleteIfNewer(
                String id,
                long version,
                String eventId
        );
    }

    // Adapter must map AWS record to an envelope
    // with identity/version provided by the source contract.
    public interface StreamRecordEnvelope {
        String eventId();
        String eventName();
        String key(String name);
        Object newImage();
        long sourceVersion();
    }
}
```

**Important limitation:** This is **pseudocode interfaces** for an adapter, not AWS SDK classes. DynamoDB stream records do not automatically provide a monotonically increasing business `sourceVersion()` for every item; the table schema or adapter must supply appropriate metadata. If the stream only provides a per-shard sequence number, do not turn it into a global entity version without checking scope.

### 22.1. If Using Lambda

Lambda event source mapping may retry a batch when the function fails. Idempotent handlers and partial batch failure handling (per configuration) must be designed; otherwise a single failing event can cause already-succeeded events to replay.

### 22.2. If Using a Custom Poller

You must handle shard iterators, checkpoints, iterator expiry, child shards, throttling, and retention. Do not just loop `GetRecords` forever while ignoring shard topology changes.

### 22.3. DynamoDB Streams Differs from Kinesis Data Streams

DynamoDB can integrate to export changes to Kinesis Data Streams in supported configurations, yet **DynamoDB Streams and Kinesis are two distinct services with different retention and consumer semantics**. Do not treat a stream ARN interchangeably as a Kinesis ARN.

## 23. DynamoDB CDC for an Inventory Table

An item:

```json
{
  "PK": "PRODUCT#P100",
  "SK": "INVENTORY",
  "available": 5,
  "reserved": 2,
  "version": 42
}
```

Source mutations use an atomic conditional write:

```text
IF available >= 1 AND version=42:
    available -= 1
    reserved += 1
    version = 43
```

Post-commit stream events can update a read model showing estimated inventory.

### 23.1. The Stream Does Not Decide Whether a Reservation Is Allowed

Clients must not read the inventory projection and promise a reservation. Conditions must be enforced on the authoritative DynamoDB item/transaction.

### 23.2. Duplicate Events

`version=43` delivered twice: the projector must perform an idempotent upsert.

### 23.3. Late-Arriving Records

The projection already holds v44 and then receives v43: it must not roll back v44.

### 23.4. TTL

If a reservation item expires via TTL, the consumer needs to distinguish service expiration from explicit user cancellation if required by the business. Because TTL has no millisecond-exact deadline, do not treat the arrival time of a stream record as an exact millisecond expiry event.

## 24. Cassandra: CDC Relies on the Commit Log, Not an Automatic Kafka Topic

Apache Cassandra has a **CDC mechanism tied to commitlog mutations** in supported versions/configurations. For a table with `cdc = true`, the system can expose CDC data as commitlog segments/metadata for tooling to process.

A conceptual diagram:

```text
Client -> Cassandra coordinator -> Replicas
                                      |
                                      v
                              Commitlog mutations
                                      |
                                      v
                              CDC raw log segments
                                      |
                                      v
                                CDC consumer
                                      |
                                      v
                                  Broker
```

### 24.1. Table-Level CDC Setting

In versions supporting the feature, CQL can configure:

```sql
ALTER TABLE orders_by_id
WITH cdc = true;
```

This does not automatically launch a managed Kafka connector. Infrastructure is needed to read, decode, checkpoint, and publish the data.

### 24.2. Commitlog Is Not a Domain Event Log

The commitlog stores mutations for durability/recovery. Consumers must interpret partition keys, timestamps, tombstones, and schema/serialization according to format/version.

### 24.3. Duplicates Can Occur

Inter-node replication and retries mean a single logical business operation can be observed as mutations across multiple replicas if the connector lacks proper deduplication. Do not assume “each row update creates one unique cluster-wide event.”

### 24.4. CDC Storage/Backpressure

Cassandra CDC raw log retention and disk capacity require careful operations. When consumers fail to drain CDC segments quickly enough under disk limits, source write availability can be impacted depending on configuration. This differs from a managed stream that buffers for a few hours and silently trims.

### 24.5. Version Note

Cassandra distributions and compatible systems such as ScyllaDB have different CDC features, formats, and APIs. Do not apply a Cassandra 3.x binary commitlog guide as a universal procedure for every engine.

## 25. Cassandra: Deletes, TTL, and LWW When Emitting Events

Cassandra uses timestamp reconciliation, tombstones, and TTL semantics. CDC consumers must distinguish:

- Cell insert/update;
- Row/partition/range delete;
- TTL/expiration;
- Client- or coordinator-assigned mutation timestamps;
- Replay/hints/repair;
- Per-partition/per-replica order.

### 25.1. A Mutation Event Is Not Always a Full Post-Commit Row

A CQL `UPDATE` may modify only a few cells. Building a full document at the sink may require materialization/lookup.

### 25.2. LWW Timestamps Are Not Automatically a Global Transaction Order

Two updates with client-supplied timestamps may reconcile differently from arrival order. If a projector uses “last event received wins,” the sink may diverge from the source.

### 25.3. Tombstones and Zombie Data

A replica offline for a long time can miss tombstones. After grace periods/compaction and improper repairs, old data may resurrect. Downstream CDC consumers must not treat a broadcast DELETE mutation as proof that the source can never resurrect data under any circumstance.

### 25.4. TTL May Not Appear as an Expected Separate Expiry Event

Check the CDC semantics for your table/engine/version and manage expiration in projections via an `expiresAt`/TTL contract.

## 26. Azure Cosmos DB Change Feed

Azure Cosmos DB provides a **Change Feed** for applicable APIs/accounts and modes, enabling tracking of item changes inside a container.

```text
Cosmos DB Container
        |
        v
     Change Feed
        |
        +--> Change Feed Processor
        |
        +--> Custom iterator/SDK
        |
        v
     Java Consumer
```

### 26.1. Latest-Version Mode

A common mode surfaces item changes under latest-version semantics, suited for updating projections from the latest state. Do not assume it always provides every intermediate update or every DELETE as an independent event.

### 26.2. All Versions and Deletes / Full-Fidelity Mode

Certain features/modes support observing multiple versions and deletes, subject to account, retention, API, and configuration conditions. This is not the default for every Cosmos DB deployment.

### 26.3. Ordering

The Change Feed generally provides ordering guarantees within a logical partition key scope; do not assume a global total order across partition keys.

### 26.4. Change Feed Processor

The SDK processor can manage leases/checkpoints and distribute partitions across workers. However, duplicate messages, retries, and downstream idempotency remain design responsibilities.

### 26.5. Transactional Batch

A transactional batch within the same logical partition key can atomically write state and outbox items within API scope. The Change Feed then transports outbox events to a broker/downstream.

### 26.6. Java

The Java SDK provides Change Feed APIs/processors per version. Before implementing, verify the exact package, SDK version, feed mode, lease container, and checkpoint method; do not copy old processor code into a new SDK while ignoring breaking changes.

## 27. Cosmos DB Change Feed: Snapshots and Processor Leases

Suppose a service scales from one worker to three workers:

```text
Feed ranges:
  range-0 -> Worker A
  range-1 -> Worker B
  range-2 -> Worker C
```

The processor manages lease ownership/checkpoints according to the SDK's mechanism.

### 27.1. Leases Do Not Mean Atomic Sink Writes

Worker A may process an event and crash before checkpointing; Worker B takes over and reprocesses it. Sinks must be idempotent.

### 27.2. Scale-Out and Partitions

Do not let two workers claim ownership of the same range outside the lease protocol. On lease-expiry faults, a stale worker might still execute external writes; fencing/version guards in the sink help.

### 27.3. Retention and Start Point

In certain modes, you can read from the beginning of the change feed history currently retained by the service; do not assume the feed keeps every version for infinite time. Read the exact mode/account contract.

### 27.4. Delete Handling

If using a latest-version feed that does not record all deletes, you may need a **soft-delete marker** or a mode supporting delete capture to ensure downstream deletion.

## 28. Couchbase: Database Change Protocol (DCP)

Couchbase uses **Database Change Protocol (DCP)** as the foundation for several streaming/indexing/replication features and connectors.

```text
Couchbase Data Service
       |
       v
DCP mutation stream
       |
       v
Connector / consumer
       |
       v
Kafka / search / analytics
```

### 28.1. vBuckets and Sequences

DCP tracks mutations per vBucket, with sequence numbers and rollback/failover semantics. A sequence number from vBucket A cannot be directly compared with vBucket B to form a total order.

### 28.2. Failover/Rollback

Under certain failover conditions, consumers must handle rollback requests/checkpoints to avoid trusting invalidated history. Using a supported connector reduces the risk of misimplementing a complex protocol.

### 28.3. Deletes and Expiry

DCP has mutations/deletions and event types depending on version/mode. Verify whether the connector translates expirations into delete events suitable for downstream.

### 28.4. Data vs. Index Updates

A newly committed document in the KV service may lag in the index/query service; a CDC/DCP pipeline does not automatically make all index reads linearizable.

## 29. Neo4j: Graph Changes and CDC

For a graph database, CDC can include:

- Node creation/update/deletion.
- Relationship creation/update/deletion.
- Labels, properties, and relationship endpoints.
- Transaction metadata.

Neo4j provides CDC capabilities in supported versions/editions, with its own query/procedure/API contract. Do not assume every Neo4j server exposes a MongoDB-style `watch()` method.

### 29.1. Graph Mutations Differ from Row Mutations

```text
CREATE (u:User {id:"U42"})-[:FOLLOWS]->(v:User {id:"U99"})
```

Consumers building a recommendation graph at the destination must handle both nodes and relationships with proper ordering/identity.

### 29.2. Relationship Deletions

If you only track node snapshots, edge deletions can be missed. Subscribe to the appropriate change types or use graph-specific reconciliation.

### 29.3. Stable Identifiers

Internal graph IDs may have a different lifecycle from business IDs. Integration events should use stable external/business keys defined by the domain.

### 29.4. Transaction Scope

A single graph transaction can modify many nodes/relationships. A CDC exporter may split these into separate events, so the sink must choose semantics when observing partial changes.

## 30. Redis: Streams Are Not Automatic CDC for Every Key

Redis has several mechanisms that are **easily confused**:

1. **Redis Streams (`XADD`, `XREAD`, consumer groups):** a stream data structure where applications explicitly append events.
2. **Keyspace notifications:** Pub/Sub notifications for certain key operations.
3. **AOF/replication stream:** internal persistence/replication mechanisms.
4. **Modules/connectors:** may provide product-specific integrations.

### 30.1. Redis Streams

Example:

```text
XADD order-events * orderId O100 status PAID
```

The application **must emit the event with XADD** or via a related mechanism. Redis does not automatically convert every `SET order:*` into a record in the `order-events` stream.

### 30.2. Keyspace Notifications

Notifications can be enabled per policy. However, being Pub/Sub-based, they **do not guarantee durable replay** for offline subscribers. Do not use them as reliable CDC for ledgers or critical deletions.

### 30.3. AOF

AOF serves Redis persistence; it is not a stable public change-feed API for building arbitrary external CDC decoders.

### 30.4. Redis Streams Consumer Groups

They offer pending entries, acknowledgement, and reclaim/claim semantics; however, calling `XACK` after sink commit still leaves a duplicate window. Calling `XACK` before sink commit risks losing business effects.

### 30.5. Is Redis a Cache or a Source?

If Redis is merely caching MongoDB, CDC should normally come from the **authoritative MongoDB DB**, rather than watching Redis key mutations and treating them as business source events.

## 31. Elasticsearch/OpenSearch: Index Changes Differ from Source CDC

Elasticsearch/OpenSearch is usually a destination search projection receiving CDC from MongoDB/DynamoDB/Cassandra or the application.

Do not assume a search index exposes a native public CDC feed with the same semantics as a source DB's oplog/Change Streams. Hooks, integrations, snapshots, or update-reading mechanisms may exist per system, but the contract must be verified.

### 31.1. Bulk Indexing Is Not an All-or-Nothing Batch Transaction

If a batch of 100 documents indexes and 3 fail, the response may report partial failures. Connectors must retry only failed items properly.

### 31.2. External Versioning

Use source versions to stop stale events from overwriting newer records, via appropriate external-version/version-conflict API semantics. For deletes, examine retention/version-marker behavior so old events do not recreate documents.

### 31.3. Refresh Lag

A successful sink write does not mean a search query immediately sees the record. Elasticsearch refresh semantics and projection lag are distinct stages.

### 31.4. Index Rebuild

You can build a new index in parallel, tail CDC, catch up to a watermark, verify correctness, and switch the alias via procedure; do not delete the old index before a rollback path exists.

## 32. Kafka Connect and Source Connectors

**Kafka Connect** is a framework for running connectors between external systems and Kafka.

```text
NoSQL DB
   |
   v
Source Connector
   |
   | Connect tasks, source offsets
   v
Kafka topic(s)
   |
   v
Sink Connector / Consumer
   |
   v
Search / Warehouse / Cache
```

### 32.1. Source Connector

Reads CDC/change feeds and publishes records, managing checkpoints within source and framework capabilities.

### 32.2. Sink Connector

Consumes Kafka records and writes to databases/search/analytics. Delivery and atomicity depend on the connector.

### 32.3. Task Parallelism

Increasing task count does not automatically increase throughput if the source has a single partition or an indivisible stream. Account for source partition topology, broker partitions, and sink capacity.

### 32.4. Kafka Connect Offsets

Source offsets and Kafka broker offsets belong to different scopes. Connectors may flush offsets periodically, creating a duplicate window on crashes.

### 32.5. Connector Version

A connector supporting MongoDB version X does not automatically support MongoDB version Y or all document/pre-image features. Check supported versions and licensing.

### 32.6. There Is No Single “Standard” YAML for Every Connector

Every connector has its own config: source URI, included collections, snapshot mode, converters, schema registry, dead-letter policy, and offset storage.

## 33. Debezium and Outbox Architecture

Debezium is a CDC connector ecosystem commonly used in event-driven architectures with Kafka Connect as well as other integration modes.

Individual source connectors/transformations have specific database/version support scopes. **Do not assume an official connector exists for every NoSQL database or every distribution.**

### 33.1. Outbox Pattern

```text
Business DB Transaction
    |
    +-- UPDATE Order O100
    +-- INSERT Outbox Event E100
             |
             v
        CDC Connector
             |
             v
          Broker
```

### 33.2. Why Outbox Is Better Than Inferring Domain Events from Raw Row Updates

An outbox event contains:

```json
{
  "eventId": "E100",
  "aggregateType": "Order",
  "aggregateId": "O100",
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "payload": {
    "orderId": "O100",
    "paymentIntentId": "PI100"
  }
}
```

Consumers do not need to deduce “why the status field changed” by diffing BSON.

### 33.3. Outbox Requires Genuine Atomicity

If Order lives in partition A and the outbox event in partition B while the database **does not** support cross-partition transactions, code issuing two writes does not form a transactional outbox.

### 33.4. An Outbox Event Can Be Published Twice

A source connector can restart after publishing to the broker but before checkpointing. Use a stable `eventId` and inbox/consumer deduplication.

### 33.5. Outbox Cleanup

Do not purge outbox records too early before the connector has reliably read and checkpointed them. Cleanup retention must factor in CDC lag, broker availability, and recovery.

## 34. From Raw CDC to Integration Events

A raw mutation:

```json
{
  "operation": "UPDATE",
  "collection": "orders",
  "documentKey": {
    "_id": "O100"
  },
  "changedFields": {
    "status": "PAID"
  }
}
```

If the Payment Service consumes raw mutations, it must deduce state/domain rules itself. This creates tight coupling between the database schema and consumers.

### 34.1. Anti-Corruption Layer

Insert a translation layer:

```text
Raw CDC -> Mapper/Validator -> Domain Integration Event
```

It needs:

- Entity identity.
- Schema version.
- Expected state transition.
- Source transaction/aggregate version.
- Correlation/operation ID.
- Payload privacy filter.
- Business event naming.

### 34.2. When You Should Not Infer

If the same `status=PAID` can come from an actual capture, manual repair, or data migration, raw CDC is not reliable enough to emit `PaymentCaptured`. An outbox written at the point of business execution is more appropriate.

### 34.3. When Raw CDC Suffices

Search indexing, cache invalidation, and source-schema analytics capture can often consume raw `INSERT/UPDATE/DELETE` events without complex domain events.

## 35. Java Consumer: Idempotent Projection Handler

A general interface:

```java
import java.util.Map;

public record ChangeEvent(
        String eventId,
        String aggregateId,
        long aggregateVersion,
        Operation operation,
        Map<String, Object> image
) {
    public enum Operation {
        UPSERT, DELETE
    }
}

public interface VersionedProjectionStore {
    // Contract: compare version and mutation must be atomic.
    boolean applyIfNewer(ChangeEvent event);
}
```

Handler:

```java
public final class OrderProjectionConsumer {

    private final VersionedProjectionStore store;

    public OrderProjectionConsumer(
            VersionedProjectionStore store
    ) {
        this.store = store;
    }

    public void onEvent(ChangeEvent event) {
        if (event.eventId() == null
                || event.aggregateId() == null
                || event.aggregateVersion() < 0) {
            throw new IllegalArgumentException(
                    "Invalid CDC event"
            );
        }

        store.applyIfNewer(event);

        // Broker ACK/checkpoint after sink succeeds.
        // If ACK is lost, retries are handled idempotently.
    }
}
```

### 35.1. Who Issues the Version?

The `aggregateVersion` value in this example is a **field issued by the authoritative source**, not a built-in property of every native CDC feed. If the source lacks a business version, the adapter must establish another suitable deduplication/ordering mechanism.

### 35.2. `applyIfNewer` Must Be Truly Atomic

Do not implement it as separate `get()` and `save()` calls when multiple consumers can contend on the same aggregate.

### 35.3. Delete Handling

A DELETE applied at version 12 must leave an appropriate marker so a late-arriving UPSERT at version 11 does not resurrect the record.

### 35.4. Do Not ACK Poison Events as Success Without a Policy

When a schema is invalid, route to a DLQ/quarantine with safe diagnostics; do not silently drop events if data loss is unacceptable.

## 36. Java: MongoDB-to-Projector with Checkpoint Abstraction

In practice, checkpoints should be a separate component:

```java
import org.bson.BsonDocument;

public interface ResumeTokenStore {
    BsonDocument load(String consumerId);
    void save(String consumerId, BsonDocument token);
}

public interface ChangeSink {
    // Idempotent transaction/update at destination.
    void apply(String eventType, String documentId,
               Object payload, String stableEventId);
}
```

Conceptual processing loop:

```java
public final class ChangeStreamRunner {
    private final ResumeTokenStore tokens;
    private final ChangeSink sink;

    public ChangeStreamRunner(
            ResumeTokenStore tokens,
            ChangeSink sink
    ) {
        this.tokens = tokens;
        this.sink = sink;
    }

    public void processEvent(
            String consumerId,
            String type,
            String documentId,
            Object payload,
            String stableEventId,
            BsonDocument resumeToken
    ) {
        // Must process the sink idempotently.
        sink.apply(
                type, documentId, payload, stableEventId
        );

        // Event may retry if process crashes
        // between apply and checkpoint.
        tokens.save(consumerId, resumeToken);
    }
}
```

### 36.1. The Code Does Not Prove Exactly-Once

If the sink update commits but saving the token fails, the event replays. `ChangeSink` must enforce deduplication/version rules.

### 36.2. Do Not Arbitrarily Convert Tokens to Strings

A MongoDB resume token is an opaque BSON token; the checkpoint store must serialize/deserialize it intact using a compatible representation.

### 36.3. Expired Token Errors

Do not catch the error and restart `watch()` from now without alerting. You need a resnapshot/reconciliation because a segment of data may have been missed.

### 36.4. Multi-Instance

Multiple runners sharing the same `consumerId` must not race for ownership and overwrite checkpoints; use leases/fencing or a partition-managing connector framework.

## 37. Sink Updates with Optimistic Version Guards

Suppose the Order source is MongoDB and the sink is also MongoDB; you can design a projector collection:

```json
{
  "_id": "O100",
  "status": "CANCELLED",
  "sourceVersion": 12,
  "deleted": false
}
```

Rule:

```text
UPDATE projected_orders
IF sourceVersion < incoming.sourceVersion OR item absent
SET status, sourceVersion, deleted
```

When using MongoDB's native `updateOne`, you can place the condition in the filter, but **upserting with a version-constrained filter** under concurrency requires a unique key and explicit duplicate-key/conflict handling. Do not assume an arbitrary upsert filter acts as an atomic max-register across all race paths.

### 37.1. Distinguishing Duplicates from Gaps

If a sink currently at v10 receives v12:

- For a snapshot state event: v12 may be acceptable if business semantics allow skipping v11.
- For a delta v12: you must wait/replay v11 or handle the gap.
- For grouped transactional events: you may need the entire group before applying.

### 37.2. Event-ID Inbox

A sink can record `Inbox(eventId)` alongside the business update in a local transaction. Retention must cover the replay window.

### 37.3. External Effects

If a consumer sends emails instead of only updating a projection, `sourceVersion` does not replace idempotency in the email provider/workflow.

## 38. Monitoring: Knowing Whether CDC Is Catching Up or Losing Data

Recommended metric groups:

| Group | Metrics/observations | Meaning |
|---|---|---|
| Source | Log size, oldest retained position, oplog window | Can consumers still resume? |
| Connector | Source position, last poll time, retries/errors | Is stream reading making progress? |
| Broker | Publish lag, topic partitions, write errors | Are events reaching the broker? |
| Consumer | Lag, last checkpoint, retry count | How far has the sink processed? |
| Sink | Applied version, write failures, stale events rejected | Is the projection up to date? |
| Snapshot | Records scanned, snapshot watermark, progress | Is the bootstrap stuck? |
| Schema | Serialization/decode failures, unknown versions | Did a schema change break the pipeline? |
| Delete | Tombstones applied, orphan records | Are deletes propagating to the sink? |
| Capacity | Queue backlog, throughput, hot partitions | Is there congestion/backpressure? |
| Business | Missing orders in search, stale cache, orphan payments | Are final invariants intact? |

### 38.1. Lag Has Multiple Definitions

- Source event time → connector capture time.
- Connector capture time → broker publish time.
- Broker publish time → sink apply time.
- Source commit version → sink applied version.

A pipeline reporting “consumer lag=0” on the broker while the source connector is stalled and publishing nothing can still suffer **severe missing updates**.

### 38.2. Oldest Available Position

When checkpoints advance slower than the log retention window moves, alert before history is lost.

### 38.3. Coverage

Monitor source item counts, sample checksums, key coverage, and reconciliation results; low CDC lag does not guarantee every record is accurate.

### 38.4. SLO-Based Alerts

For example, “90% of Product updates appear in Search within 10s; p99 within 60s” is only an example SLO to measure, not a default guarantee of CDC.

## 39. Backpressure and Load Shifts

Suppose:

```text
Source emits:        20,000 events/s
Connector processes: 15,000 events/s
```

In a simple model:

\[
\text{backlog growth}=20\,000-15\,000=5\,000\ \text{events/s}
\]

After 10 minutes, the backlog grows by roughly 3 million events if rates stay constant without coalescing.

### 39.1. Adding Workers Does Not Always Help

If a single shard is the bottleneck, adding 10 consumers may not scale throughput proportionally. Check partition topology and sink bottlenecks.

### 39.2. Bursts

Snapshots/backfills sending millions of writes into Elasticsearch cause spikes. Use appropriate batch sizes, bulk APIs, throttling, and traffic isolation.

### 39.3. Source Safety

Some CDC implementations can affect disk/CPU or source write availability if outputs are not drained. Never treat CDC as “reading logs for free.”

### 39.4. Bounded Queues

Unbounded queues mask incidents by growing memory/disk until crashing. Cap capacity, reject/throttle, or scale in a controlled way.

### 39.5. Retry Budgets

Use exponential backoff, jitter, and a DLQ for poison events. Retry storms can slow down both source and sink.

## 40. CDC Security and Access Control

CDC is typically more sensitive than ordinary queries because it can observe **every change in a collection**, including deleted data or fields never exposed via application APIs.

### 40.1. Least Privilege

Connectors should only have read permissions on required collections/logs; avoid granting admin/root if the API supports scoped roles.

### 40.2. TLS, Secrets, and Rotation

Protect connections among source, connector, broker, and sink. Never hardcode credentials in YAML/config files in Git.

### 40.3. PII and Before Images

A before image may hold an old phone number/address that a user requested to delete. Persisting it in a broker/DLQ requires retention and deletion policies.

### 40.4. Audit

Log connector identities, configuration changes, last checkpoints, and who has permission to read replay logs.

### 40.5. Multi-Tenant Isolation

If multi-tenant events share a topic, subscribers must be authorized. Indexing a record under the wrong tenant due to missing `tenantId` in the key can cause a data leak.

### 40.6. DLQs Also Store Data

Do not push raw customer payloads to a dead-letter topic indefinitely and claim source data deletion requirements are satisfied.

## 41. Case Study A: MongoDB to Elasticsearch

**Context:** MongoDB holds authoritative products. Search is the read model for full-text queries.

```text
Product Service
     |
     v
MongoDB products
     |
     v
Change Streams
     |
     v
Kafka / CDC relay
     |
     v
Elasticsearch products_v2
```

### 41.1. Bootstrap

- Create a versioned index `products_v2`.
- Start CDC from an appropriate checkpoint.
- Snapshot products.
- Apply with a version guard.
- Reconcile deletes and late updates.
- Wait for the CDC consumer to catch up to the watermark.
- Verify counts/samples and switch the alias.

### 41.2. UPDATE

A raw `$set` event may only contain a delta; fetch the full document per mode or materialize state before indexing. Avoid assuming `updateLookup` is always an exact after-image for every event.

### 41.3. DELETE

Use `documentKey` to delete the right index ID. Keep a source version/tombstone strategy to guard against old upsert replays.

### 41.4. Query Freshness

After a MongoDB commit, search may not yet reflect the record due to CDC lag and index refresh. Checkout/pricing must not use the Search index as the authority.

### 41.5. Failures

If a resume token is too old, rebuild rather than skipping events. On Elasticsearch bulk partial failures, retry failed items idempotently.

## 42. Case Study B: DynamoDB Streams to Cache Invalidation

**Context:** DynamoDB is the source; Redis cache holds public product views.

```text
DynamoDB Product table
      |
      v
DynamoDB Streams
      |
      v
Lambda consumer
      |
      v
Redis DEL product:P100
```

### 42.1. The Fundamental Issue

Delete events can arrive slightly after source updates. During that window, Redis holds stale data.

### 42.2. Stale Fill Race

A reader loads version 41 from a stale source and populates the cache after event version 42 already invalidated it. If monotonic cached state is needed, use version-aware cache updates or a source `minVersion` path.

### 42.3. Stream Retention

If Lambda/connectors stop longer than the retention window, you cannot rely on Streams to replay all updates; you need a way to rebuild/invalidate the whole namespace or reconcile.

### 42.4. Do Not Turn Events into Payment Triggers

A product description mutation must not trigger payments/fulfillment; the consumer only updates its assigned projection/cache.

## 43. Case Study C: Cassandra CDC to Analytics

**Context:** Cassandra stores device time-series data, and analytics wants change data.

```text
Java Ingest
    |
    v
Cassandra time_series_by_device
    |
    v
CDC commitlog stream / connector
    |
    v
Kafka
    |
    v
Warehouse
```

### 43.1. Row Update vs. Metric Event

If Cassandra stores an aggregate row updated repeatedly, CDC capturing row mutations does not automatically represent one business event per sensor reading.

### 43.2. TTL

Time-series data expires via TTL. Warehouse retention may differ from Cassandra; define deletion, expiration, and privacy policies.

### 43.3. Repair/Replay

Cassandra reconciliation and CDC commitlog semantics differ from arrival order. Use appropriate mutation timestamps/versions/operationIds to block stale updates.

### 43.4. Source Pressure

If consumers fall behind, CDC raw log disks can fill up; enforce disk thresholds, API-compliant cleanup, alerts, and a recovery runbook.

## 44. Case Study D: Order + Transactional Outbox via CDC

**Context:** The Order Service wants to emit `OrderConfirmed` to other services.

```text
Local transaction:
  Order O100.status=CONFIRMED
  Outbox E100=OrderConfirmed
  COMMIT
       |
       v
  CDC on Outbox
       |
       v
  Broker order-events
       |
       v
  Shipping, Notification, Analytics
```

### 44.1. Distinguishing Mutation from Intent

Source `Order.status` holds only state. Outbox `OrderConfirmed` represents the business fact.

### 44.2. Deduplication

E100 has a stable eventId. If the connector republishes after a crash, shipping does not create two shipments for the same `orderId/shipmentOperationId`.

### 44.3. Unknown Payment Results

A `PaymentCaptured` event must not be inferred from an API timeout. The Payment Service emits the fact only after the provider outcome is verified.

### 44.4. Compensation

If a shipment was already created and the order is canceled, a cancellation workflow is needed—you cannot “roll back a Kafka message.”

### 44.5. When Is a Saga Needed?

When Order, Inventory, and Payment own separate local DBs, CDC/outbox transmits events but **does not automatically create an atomic cross-service transaction**. Sagas/TCC and idempotency solve the workflow.

## 45. Choosing CDC by Use Case

| Use case | Typically suitable approach | Notes |
|---|---|---|
| Sync MongoDB to search | MongoDB Change Streams/connector | Resume token, snapshot, delete, refresh |
| DynamoDB item changes to Lambda | DynamoDB Streams | 24h retention, shards, duplicate batches |
| Cosmos DB to projection | Change Feed/Processor | Feed mode, partitions, deletes, leases |
| Cassandra table with CDC | Native CDC/connector | Commitlog decode, disk, tombstones, versions |
| Couchbase to Kafka | Supported DCP connector | vBucket seq/rollback |
| Neo4j graph changes | Native CDC feature per version | Nodes + relationships, stable IDs |
| Redis app needing durable event flow | App-emitted Redis Streams, or source CDC | Do not confuse keyspace notifications with durable CDC |
| Order domain events | Transactional outbox + CDC | Do not infer domain facts from every raw mutation |
| Analytical backfill | Snapshot + streaming | Watermarks, schema, reconciliation |
| Cache invalidation | CDC/outbox -> consumers | Lag and stale-fill races |
| Billing/ledger external effects | Authoritative transaction + event intent | Idempotency/provider reconciliation |
| Systems without native CDC | Polling outbox/version or app-emitted events | Avoid missing deletes/timestamp collisions |

This table is a guide, not a substitute for compatibility matrices or service documentation.

## 46. Common Misconceptions

**“CDC and replication are the same thing.”** No. They may use the same log, yet differ in goals and consumer contracts.

**“Having a stream means you automatically have business events.”** No. Raw mutations cannot express full business intent.

**“Once published to Kafka, downstream is already updated.”** No. Sinks have their own checkpoints/lag.

**“A source event arrives only once.”** No. Retries/replays can produce duplicates.

**“Starting a connector from now copies the whole database.”** No. Snapshot/backfill is required.

**“Finishing the snapshot before opening the stream avoids gaps.”** False if writes happen during the snapshot.

**“Just write the checkpoint first to avoid duplicates.”** Dangerous because events can be lost if a crash occurs before the sink commits.

**“Resume tokens last forever.”** No; logs/feeds have retention and invalidation semantics.

**“A higher sequence on shard B is always newer than shard A.”** No. Sequences are scoped.

**“One source transaction produces one Kafka message.”** Not by default; it can split into multiple change events.

**“An event arriving later represents newer state.”** No. Out-of-order delivery vs. source timestamps/versions.

**“After deleting, all markers can be removed.”** Be careful—old upserts can resurrect documents.

**“TTL expiry always appears as a DELETE event in every DB.”** No. Depends on engine/mode.

**“MongoDB UPDATE_LOOKUP always returns the exact post-image at update time.”** Not a general guarantee.

**“DynamoDB Streams keeps all data forever.”** No; retention is finite.

**“Setting cdc=true in Cassandra automatically publishes a Kafka topic.”** No. Needs a consumer/connector.

**“Cosmos Change Feed always includes deletes in every mode.”** No.

**“Redis Streams captures every SET automatically.”** No; the app must call XADD or use a specific integration.

**“Keyspace notifications are enough for durable auditing.”** No; Pub/Sub does not guarantee replay.

**“Kafka exactly-once makes emails/payments exactly-once.”** Not across external APIs by default.

**“Search bulk success means the whole batch indexed successfully.”** You must inspect per-item results.

**“Adding unlimited consumers eliminates lag.”** Not if the source shard or sink is the bottleneck.

**“CDC lag=0 means all data is accurate.”** No; the connector could be stalled or the sink could be dropping events.

**“CDC of deleted data needs no retention/privacy policy.”** False; logs/DLQs/warehouses can still retain PII.

## 47. Testing Critical Failure Modes

### Test 1 — Source Update and Capture

Write `Order O100.status=PAID`; verify one change is observed with the right key.

### Test 2 — Connector Crash Before Broker Publish

Read event then crash; restarting from checkpoint must reprocess it without dropping the event.

### Test 3 — Broker Publish Succeeds, ACK Lost

Connector republishes; consumer must detect the duplicate.

### Test 4 — Sink Commits Then Checkpoint Fails

Restart replays; sink keeps one accurate result via idempotency.

### Test 5 — Premature Checkpoint

Intentionally simulate saving the checkpoint before the sink update and crashing; observe the lost-event hazard. This is an anti-pattern for learning, never deploy to production.

### Test 6 — Oplog/Stream Retention Gap

Stop the consumer past the window; the pipeline must report `GAP_DETECTED`, not silently jump to latest.

### Test 7 — Snapshot and Concurrent Update

Snapshot reads v9, CDC applies v12, snapshot v9 arrives later. Sink must not roll back.

### Test 8 — Snapshot and Delete

Snapshot writes an old document, delete event arrives. Outcome must be properly deleted.

### Test 9 — Out-of-Order

Deliver v12 then v11; full-state projection must retain v12.

### Test 10 — Delta Gap

Deliver increment v12 before v11; consumer must detect missing delta and hold/replay rather than arbitrarily skipping.

### Test 11 — Multi-Partition

Events from shard A/B arrive out of order; rely on ordering only within supported scope.

### Test 12 — Cross-Document Transaction

Source commits two documents in one transaction; does the sink tolerate the intermediate state?

### Test 13 — CDC Delete/No Before Image

Sink still deletes the record using the document key.

### Test 14 — TTL

Source TTL expires; verify what record the feed mode emits and how the sink learns of expiry.

### Test 15 — Schema Rename

Producer renames `status` to `payment.state`; older consumer handles backward compatibility or quarantines properly.

### Test 16 — Poison Event

An invalid payload must not cause an infinite worker crash loop or silent unlogged skipping.

### Test 17 — Slow Sink

Throttle sink throughput; observe backlog, retention risk, and backpressure.

### Test 18 — Search Partial Bulk Failure

A batch has 3 failing records; retry only failed records without duplicating successful ones.

### Test 19 — Consumer Rebalancing

Worker A loses its lease, B takes over; prevent stale writes from A from rolling back the sink.

### Test 20 — Multi-Region Duplicates

The same logical mutation may appear across multiple region feeds; prevent executing external side effects twice.

### Test 21 — CDC Outage Followed by Resnapshot

Restart pipeline with a fresh snapshot, handling races with the live stream and deletes.

### Test 22 — GDPR-Style Deletion

Delete a user at the source; verify search, warehouse, cache, DLQ retention, and backfills do not recreate data.

### Test 23 — Change Stream Invalidation

Drop/rename a MongoDB collection; verify token/stream lifecycle and recovery path.

### Test 24 — DynamoDB TTL Event

Verify DELETE metadata behavior under the exact stream view and region mode.

### Test 25 — Cassandra CDC Raw Logs

Consumer stops draining; observe disk budget and source write pressure in staging.

### Test 26 — Duplicate Event ID Collision

Two different payloads share the same eventId; system must detect the integrity error.

### Test 27 — Replay Old Update After Delete

DELETE v12 applied, UPSERT v11 replays; sink does not resurrect the record.

### Test 28 — Replay Payment Event

`PaymentCaptured` is received twice; do not invoke the provider charge again.

### Test 29 — Misleading Consumer Lag Metric

Broker lag is near zero while the source connector stops reading for 20 minutes; monitoring must detect the stalled source position.

### Test 30 — Migration Cutover

Build new index, catch up to watermark, compare counts/sample queries, switch alias, and keep a rollback route.

## 48. Hands-on Exercises

### Exercise 1 — Distinguish CDC and Outbox

A service only writes `Order.status=PAID` to MongoDB and Change Streams emits an UPDATE.

**Question:** Is this already a reliable `PaymentCaptured` business event?

**Hint:** Not yet; a raw mutation does not fully explain the business cause. A transactional outbox can be used.

### Exercise 2 — Dual Write

MongoDB commits, then the process crashes before Kafka publish.

**Question:** What gap does CDC/outbox solve?

**Hint:** Detecting/recording intent after source commit without relying on a separate publish call.

### Exercise 3 — Snapshot Gap

Snapshot completes at 11:00, CDC starts at 11:01.

**Question:** Why could an update at 10:59 be lost?

**Hint:** The snapshot had already scanned that key earlier.

### Exercise 4 — Stale Backfill

CDC v12 is indexed, then snapshot v9 arrives later.

**Question:** What is needed?

**Hint:** Version-aware conditional apply.

### Exercise 5 — Checkpointing

Consumer processes an event then checkpoints, but crashes between the two steps.

**Question:** Can the event be redelivered? How do you make it safe?

**Hint:** Yes; an idempotent sink.

### Exercise 6 — Checkpoint Before Sink

Consumer saves checkpoint then crashes before updating the sink.

**Question:** What is the risk?

**Hint:** Lost event.

### Exercise 7 — Opaque Token

A team compares MongoDB resume tokens lexicographically to decide which token is greater.

**Question:** Is this valid?

**Hint:** No; tokens are opaque—follow the API/documentation.

### Exercise 8 — Retention

Consumer downtime exceeds oplog/stream history.

**Question:** Can you restart from newest and report healthy?

**Hint:** No; resnapshot/reconciliation is required.

### Exercise 9 — DynamoDB Streams

You want both before and after images.

**Question:** Which view type should you choose?

**Hint:** `NEW_AND_OLD_IMAGES`.

### Exercise 10 — DynamoDB 24h

Consumer is down for 36 hours.

**Question:** Can you rely on Streams to replay everything?

**Hint:** No; retention is roughly 24 hours. Recovery is needed.

### Exercise 11 — Cassandra CDC

You set `cdc = true`, without installing a connector/reader.

**Question:** Does Kafka automatically have a topic containing events?

**Hint:** Not by default.

### Exercise 12 — Cosmos Latest-Version Feed

Consumer wants every intermediate update and all deletes.

**Question:** Is the default latest-version mode enough?

**Hint:** Do not assume so; check all-versions/deletes modes and their limits.

### Exercise 13 — Redis Streams

The app calls `SET order:O100 PAID` without calling XADD.

**Question:** Does the `order-events` stream get a record automatically?

**Hint:** No.

### Exercise 14 — Redis Keyspace Notifications

A subscriber is offline for 5 minutes.

**Question:** Can it replay all missed events from Pub/Sub notifications?

**Hint:** Not by default.

### Exercise 15 — Delete Tombstone

Sink receives DELETE v12 followed by UPSERT v11.

**Question:** What happens if the delete erased `lastVersion`?

**Hint:** The old record can resurrect; retain a marker/version.

### Exercise 16 — Delta Stream

`INCREMENT +1` events v11 and v12 arrive out of order.

**Question:** Is keeping only the highest version correct?

**Hint:** No; an increment can be lost.

### Exercise 17 — Search Lag

MongoDB commits Order v12, Elasticsearch does not show it yet.

**Question:** Does that prove the source write failed?

**Hint:** No; CDC projection/index refresh can lag.

### Exercise 18 — Schema Evolution

`status` changes to `payment.state`.

**Question:** Why do consumers need a schema version?

**Hint:** To avoid misdecoding/misinterpreting old and new payloads.

### Exercise 19 — Multi-Shard Ordering

Event shard A seq=100 and shard B seq=120.

**Question:** Can we conclude B occurred after A?

**Hint:** Not if sequences are scoped per shard.

### Exercise 20 — Two-Phase Order

One MongoDB transaction modifies 2 documents, CDC emits 2 events.

**Question:** Does the sink see both atomically?

**Hint:** Not automatically.

### Exercise 21 — MongoDB fullDocument

`UPDATE_LOOKUP` returns a `fullDocument` with a newer state than the delta event.

**Question:** Why can this happen?

**Hint:** The lookup occurs after the event; the document may have been modified again.

### Exercise 22 — Couchbase DCP

After failover, the connector receives a rollback instruction.

**Question:** Can it blindly resume from the old seq?

**Hint:** No; the failover/rollback protocol must be handled.

### Exercise 23 — Neo4j Edge Deletion

Consumer only rebuilds nodes, ignoring relationship events.

**Question:** Will the graph projection be accurate?

**Hint:** No; edges require dedicated event handling.

### Exercise 24 — Outbox Duplicate

CDC relay publishes outbox E100 twice.

**Question:** What must the Shipping Service do?

**Hint:** Inbox/idempotent shipment creation keyed by operation identity.

### Exercise 25 — Payment Event

Consumer receives `PaymentCaptured` and calls charge payment again.

**Question:** What is wrong?

**Hint:** The event reports an outcome that already happened, not a command to charge.

### Exercise 26 — SLO

Connector lag is 0, yet the source log position has been frozen for 20 minutes despite continuous writes.

**Question:** What metric is missing?

**Hint:** Source progress/freshness and end-to-end reconciliation.

### Exercise 27 — Privacy Impact

A user requests data erasure; the source deletes it, but the DLQ still holds raw before images.

**Question:** Is the request complete?

**Hint:** Policies are needed for all copies, retention, backups, and downstream stores.

### Exercise 28 — Scale-Out

One source shard handles at most 1,000 events/s, and you add 20 consumers.

**Question:** Will throughput definitely increase 20x?

**Hint:** No; shard and sink limits apply.

### Exercise 29 — Initial Index Cutover

Build `products_v2` from a snapshot then tail CDC, without verifying deletes.

**Question:** Should you switch the alias immediately?

**Hint:** No; verify completeness, deletes, lag/watermark, and parity.

### Exercise 30 — Architecture Design

A company uses MongoDB for Orders, DynamoDB for Inventory, Redis for cache, Elasticsearch for search, and Kafka as broker.

**Requirement:** Propose CDC/outbox per source, checkpoints, idempotency, delete handling, and a runbook after a 2-day downtime.

**Hint:** MongoDB Change Streams+outbox, DynamoDB Streams with retention risk, Redis cache is not a CDC source, index version guards, snapshot/rebuild on gaps, write-authorization APIs still read from the authoritative source.

## 49. Production CDC Design Checklist

- [ ] Distinguished raw mutation events from business/integration events.
- [ ] Identified source of truth and ownership for each collection/table.
- [ ] Identified whether log-based, native feed, trigger, or polling is used.
- [ ] Read the exact CDC contract for the database edition/version.
- [ ] Clearly selected capture scope (collection/table/partition/region).
- [ ] Verified source positions and whether tokens are opaque.
- [ ] Designed initial snapshot alongside stream boundaries.
- [ ] Handled concurrency between backfill and live updates.
- [ ] Designed deletes, soft deletes, TTL, and tombstone retention.
- [ ] Checked whether before/after images are available or require lookup.
- [ ] Avoided assuming `UPDATE_LOOKUP` is always an exact post-image.
- [ ] Defined ordering scope by shard/key/aggregate.
- [ ] Established stable eventIds or atomic source versions for deduplication.
- [ ] Implemented sink idempotency/version-aware apply.
- [ ] Handled delta events and version gaps.
- [ ] Checkpointed only after sink success per contract.
- [ ] Defined policy for checkpoint-save failures and event replays.
- [ ] Implemented detection when source history exceeds retention.
- [ ] Prevented silently skipping to latest when a gap occurs.
- [ ] Documented backfill/rebuild/reconciliation runbooks.
- [ ] Defined schema evolution and compatibility policies.
- [ ] Implemented retries, DLQ/quarantine, and poison event policies.
- [ ] Planned backpressure, bounded queues, and throughput capacity.
- [ ] Provisioned sufficient source log/disk retention margins.
- [ ] Defined connector ownership/leases and rebalance strategies.
- [ ] Tested multi-region duplicates and failover semantics.
- [ ] Added metrics for source position, connector lag, and sink version.
- [ ] Added business completeness/freshness checks beyond broker lag.
- [ ] Enforced TLS, IAM, least privilege, and secrets rotation.
- [ ] Enforced PII redaction, retention, auditing, and delete propagation.
- [ ] Avoided turning CDC into an imaginary distributed ACID transaction.
- [ ] Avoided treating broker exactly-once as payment/email exactly-once.
- [ ] Rehearsed snapshots, replays, rollbacks, failovers, and cutovers.
- [ ] Verified production SLAs for source streams and sink indexing.

## 50. Summary

**Change Data Capture** helps applications obtain committed changes from NoSQL databases without performing a separate dual write for every database mutation. Yet each system provides a different mechanism:

- **MongoDB:** Change Streams/oplog with resume tokens, update descriptions, and configurable fullDocument/pre-post images.
- **DynamoDB:** Item/shard-based Streams with stream view types and a short history window, typically around 24 hours.
- **Cassandra:** CDC tied to commitlog/mutations, requiring consumers/connectors and managing disk, tombstones, and timestamps.
- **Cosmos DB:** Change Feed/Processor with modes, partition ordering, leases, and configurable delete capture.
- **Couchbase:** DCP with vBucket sequences and rollback/failover semantics.
- **Neo4j:** CDC tailored to graph nodes/relationships in supported versions/editions.
- **Redis:** Application-written Streams differ from keyspace notifications or AOF; not automatically CDC for every mutation.

A reliable CDC pipeline requires **gap-free snapshot + stream, properly timed checkpoints, idempotent sinks, correctly scoped ordering, delete/tombstone handling, schema evolution, retention-aware recovery, and end-to-end observability**.

When you need to transmit **business intent** rather than just raw data state, combine **transactional outbox with CDC** to decouple local transactions from message relaying. When workflows span multiple services, use Sagas/transactions/idempotency within proper boundaries; CDC does not create atomic commits across target systems on its own.

**Core principle:** *Reliable CDC is not just receiving events when everything works normally—it is proving no changes are lost during snapshots, network failures, consumer restarts, schema changes, deletions, log retention expirations, and data replays.* If you cannot prove that, treat the read model as a copy requiring reconciliation rather than a source of truth.

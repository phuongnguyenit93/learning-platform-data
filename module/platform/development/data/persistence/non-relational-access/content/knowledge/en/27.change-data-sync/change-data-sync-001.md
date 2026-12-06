# Reading Change Streams from Datastores and the Guarantee Scope of Each Mechanism

## 1. Why Read Changes from a Datastore?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph), designing reads/writes, indexes, consistency, transactions, scaling, and error handling. When an object changes at the **authoritative data source**, other components often need to know in order to update their read models:

```text
Product service / MongoDB
    ├─ Product renamed → update Elasticsearch/OpenSearch index
    ├─ Product price changed → delete/overwrite Redis cache
    ├─ Product deleted → hide from read models and search results
    └─ New Product → update relationships in Neo4j

Order service / Cassandra
    ├─ A new audit event → forward to the data lake when needed
    └─ A business state changed → notify the appropriate consumer
```

A simple approach is for Java to call all related systems sequentially after each `save()`. However, **dual-write** can fail midway: MongoDB has already committed while the cache/graph/search index has not changed. When the application crashes, an HTTP response is lost, or the broker is temporarily unavailable, operations that are not replayed will cause projections to drift out of sync.

**Change Data Capture (CDC)** is a group of techniques for reading changes that have been recorded by a storage system, or reading an event log created concurrently with the change, and then forwarding them to other consumers. However, there is no single "unified CDC API" across MongoDB, Redis, Cassandra, and Neo4j:

- Some mechanisms are based on an **operation log/transaction log** and allow resuming.
- Some mechanisms only emit **ephemeral notifications**, which are lost if the subscriber is offline.
- Some mechanisms are **append-only streams written by the application itself**, rather than automatically tracking every update in the database.
- Some mechanisms only emit **commit information/low-level mutations** without yet being a business event like "OrderPaid".
- Some mechanisms require a specific **connector, broker, plugin, or server version**.

**Core thesis:** before saying "sync via CDC", specify the exact **event source, commit boundary, retention, ordering, how read position is persisted, replay capability, and what happens when the log expires**.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish **CDC, change streams, commit logs, keyspace notifications, Redis Streams, transactional outbox**, and business domain events.
2. Compare the guarantee scopes of **MongoDB Change Streams, Redis Pub/Sub/keyspace notifications/Streams, Cassandra CDC, and Neo4j CDC**.
3. Explain **at-most-once, at-least-once, bounded-scope exactly-once**, per-key/per-partition ordering, and **unknown outcomes**.
4. Write a Java consumer with **stable event identity, resume token/checkpoint, error handling, bounded concurrency, and idempotent apply**.
5. Distinguish **insert/update/replace/delete/invalidate** events and **pre-/post-image** values, and understand the limitations of fetching the full document after an update.
6. Design **snapshot bootstrap + tail changes** without losing events during backfill.
7. Determine when an **outbox** is needed, when a store-native stream can be used, and when **reconciliation/rebuild** is required.
8. Test process crashes, stream disconnections, log retention expiry, duplicate delivery, reordering, and receiving stale events after deletion.

### 1.2. Version Scope

The Java examples are based on **Java 17+**, the MongoDB Java Reactive Streams Driver, and compatible versions of Project Reactor/Spring Data. The MongoDB Change Streams API requires an appropriate topology and features; Redis Pub/Sub/Streams availability depends on server/version and client; Cassandra CDC typically requires specific configuration and processing pipelines; Neo4j CDC depends on the **supported edition/version/CDC features**. Do not assume a class name or connector exists in every release.

Log retention limits, mutation distribution, CDC endpoints, pre/post events, and failover behavior can vary by **server version, topology, connector, and configuration**. The illustrative examples focus on **contracts and design pitfalls**, and do not replace checking the documentation for a specific deployment.

## 2. Four Layers of a Change Stream

Separate the layers instead of calling everything "an event":

1. **Origin:** has a write reached the database yet, and is it within a transaction?

2. **Change record:** does the event reside in an oplog/commitlog/stream, or is it only broadcast over an ephemeral notification channel?

3. **Delivery to consumer:** through which cursor, connector, stream group, or message broker does the consumer receive the event, and is there an ack/offset/checkpoint?

4. **Effect at destination:** how does the consumer update Redis/Neo4j/the search index, handle duplicates/out-of-order events, and persist progress?

```mermaid
flowchart LR
    A[Business write] --> B[(Authoritative store)]
    B --> C[Database log / CDC feed / outbox]
    C --> D[Connector / broker / subscriber]
    D --> E[Java projector]
    E --> F[(Read model / cache / graph / search)]
    E --> G[Durable checkpoint / receipt]
    G -.resume.-> D
```

### 2.1. Technical Events Differ from Business Events

Suppose MongoDB updates:

```json
{
  "_id": "order-o-42",
  "status": "PAID",
  "revision": 21,
  "updatedAt": "2026-11-29T10:00:00Z"
}
```

A **database change event** might state "updated field `status` from some value to `PAID`". A **business event** such as `PaymentCaptured` also needs to explain the business intent, operation ID, transaction/payment identity, and invariants verified by the source. Do not assume every update `status=PAID` is equivalent to "payment successfully captured" if data can come from a migration or an admin correction.

| Information Type | Example | Limitation |
|---|---|---|
| Physical/low-level mutation | Updating bytes/columns/fields of a row | Does not inherently carry business intent |
| Database change event | Document Insert/Update/Replace/Delete | Does not inherently guarantee full domain context |
| Outbox/domain event | OrderPaid with aggregate revision, event ID | Only accurate if written in the same source transaction/invariant |
| Cache invalidation notification | Product key changed | Does not contain a full snapshot or replay guarantee |
| Search projection command | Upsert ProductSearchDocument version 21 | Is a **consumer action**, not a source log |

### 2.2. Six Questions Before Choosing a Tool

| Question | Why It Matters |
|---|---|
| Is the event created **before or after commit**? | Do not want downstream to see rolled-back writes |
| If the consumer is offline, **does the event still exist**? | Determines log/stream retention and replay capability |
| Is there a stable **position/token**? | Needed to resume after a crash without losing a segment |
| Within what scope is **ordering** guaranteed? | Prevents an older revision from overwriting a newer revision |
| What if an event is processed but not yet checkpointed? | Determines idempotency and duplicate handling |
| What if log retention is exceeded? | Requires bootstrap/reconciliation, not retrying an expired token forever |

### 2.3. "Continuous Reading" Differs from "Reading Full History"

A feed that lets you subscribe from the **current point in time** does not mean it can reconstruct a table that has existed for years. Similarly, a replayable log only keeps records within its **retention window**. To build a projection initially or after a long outage, you typically need:

1. Snapshot/backfill of the source state.
2. Change capture starting from a suitable boundary.
3. Catch-up/replay for changes that occurred during backfill.
4. Transition to continuous tailing.
5. Correctness verification via revision/count/sample/checksum.

## 3. Guarantee Scope Matrix: Do Not Equate Every "Stream"

| Mechanism | Source of Changes | Stores Events for Replay? | Meaningful Ordering Scope | Core Caveats |
|---|---|---|---|---|
| **MongoDB Change Streams** | Oplog/change stream of a replica set/sharded deployment | Resume **within a valid history window** using a token/operation | Per change stream semantics; be careful with total order across multiple sources/shards | Oplog expiration, invalidate, pre/post-images, and fullDocument semantics |
| **Redis Pub/Sub** | Application `PUBLISH` or Pub/Sub channels | **No durable replay** for disconnected subscribers | Per-channel/connection delivery when active; no durable global order | At-most-once delivery per Redis Pub/Sub mechanics; offline means lost |
| **Redis keyspace notifications** | Redis emits keyspace/keyevent notifications itself | **No durable replay** | Ephemeral notifications, not transaction history | Requires config enabled; not a complete feed of every mutation with payload |
| **Redis Streams** | Application/producer calls `XADD` | **Stores entries** until trimmed/deleted/expired | Stream ID order within a single stream | **Does not automatically CDC all Redis keys**; consumer groups require pending/ack management |
| **Cassandra CDC** | Node commitlog/CDC logs for CDC-enabled tables | Configured staging/retention pipeline; **not infinite durable replay** | Per-partition/connector mutation/order; no global total order guarantee | CDC is a low-level feed, requiring a connector and disk/lag management |
| **Neo4j CDC** | Transaction changes exposed by supported CDC feature | Resume/cursor within retained history per version/config | Transaction/change ordering within API scope; partitions/clusters must be accounted for | Features, edition, retention, selectors, and payload depend on version |
| **Transactional outbox** | Application writes event in the same source transaction | Can be durably stored per retention policy | Per aggregate sequence when properly designed | Clear business context; requires a relay and idempotent consumer |

**This table does not promise end-to-end exactly-once in any row.** An API with cursor/ack does not automatically combine source commit, checkpoint, and destination mutation into a cross-datastore atomic transaction.

### 3.1. Three Layers of "Durability"

1. **Write durability:** how durably the database persists source data according to write concern/CL/transaction?
2. **Event durability:** is the change record retained long enough for the consumer to re-read it?
3. **Sink durability:** has the destination committed the mutation and is there a receipt/checkpoint?

For example, a majority-committed MongoDB Order does not automatically make a subsequent Redis Pub/Sub notification durable. Conversely, a Redis Stream retains events, but if the producer calls `XADD` **after** a MongoDB transaction and crashes before `XADD`, the event can still be lost.

### 3.2. Delivery Levels by Observable Outcome

| Model | Mental Model | Trade-off |
|---|---|---|
| **At-most-once** | Marks as read beforehand or has no replay; can lose on failure | Avoids redelivery but does not guarantee completeness |
| **At-least-once** | Checkpoints/acks after processing; crashing between apply and ack causes re-reading | Requires idempotent sink/dedup |
| **Exactly-once effect within a defined scope** | Each logical event produces only one effect via transaction/condition/receipt | Scope must be stated (same DB or atomicity at sink); not automatically exactly-once across four stores |

A consumer may receive a message **multiple times** yet produce **one effect** via a unique event ID, revision guard, or conditional update. This is a more practical goal than the slogan "transport exactly once".

## 4. Event Envelope Design and Synchronization Keys

An envelope with sufficient information for rebuild/projection:

```json
{
  "eventId": "evt-20261129-001",
  "source": "mongo-orders",
  "namespace": "orders",
  "aggregateType": "ORDER",
  "aggregateId": "o-42",
  "tenantId": "t-7",
  "aggregateRevision": 21,
  "operation": "UPSERT",
  "schemaVersion": 2,
  "occurredAt": "2026-11-29T10:00:00Z",
  "payload": {
    "orderId": "o-42",
    "status": "PAID"
  }
}
```

This is an **application-level event envelope**, not the raw format of every MongoDB/Redis/Cassandra/Neo4j CDC event. Native stream metadata such as a MongoDB resume token, Redis Stream ID, or Neo4j CDC cursor should be stored **separately** from the event ID with a clear mapping.

### 4.1. Business Identity and Event Identity

- **Aggregate/business key:** `(tenantId, aggregateType, aggregateId)` identifies the data entity.
- **Event ID:** identifies **one logical change**; do not generate a new UUID for the same event on replay.
- **Revision:** a monotonically increasing number within the aggregate scope if the source can guarantee it; used to resolve order.
- **Cursor/offset/token:** read position in a feed; **cannot always substitute for an event ID or revision**.
- **Schema version:** allows the consumer to distinguish payload versions and handle migration/compatibility.

If a log only has an opaque token without a revision, evaluate whether it suffices for ordering/dedup requirements. **Do not turn MongoDB token bytes or Redis Stream IDs into a cross-store business revision**.

### 4.2. Update Events Differ from the Latest Snapshot

A CDC event may describe:

```json
{
  "type": "UPDATE",
  "documentKey": {"_id": "o-42"},
  "updatedFields": {"status": "PAID"},
  "removedFields": ["legacyFlag"]
}
```

A consumer using **deltas** must know the prior state and handle missing events/ordering. If a consumer only needs the **latest snapshot**, it can fetch the authoritative document and upsert by revision. However, fetching later may return a **newer state** rather than the exact snapshot at the time of the event. Choose the approach based on the contract; do not mix deltas, snapshots, and event timestamps arbitrarily.

### 4.3. Delete Events Need Tombstones and a Retention Policy

Suppose:

```text
rev21: UPDATE Order -> status PAID
rev22: DELETE Order
Delivery: rev22 then rev21
```

If the consumer deletes the projection after rev22 and then blind-upserts rev21, the Order is **resurrected**. A tombstone/ledger holding the delete revision is needed, or the consumer must fetch the source and confirm the Order no longer exists. The TTL of the tombstone/receipt must match the retry/replay window; database token history does not substitute for a long-lived business tombstone.

### 4.4. PII, Tenants, and Authority

Change feeds often carry **sensitive data, even before/after images**. Do not log raw events/tokens in a way anyone can read, do not push unnecessary fields into Redis/search/graph, and do not turn CDC into an authorization bypass channel. Encrypt in transit/at rest, apply least privilege for watch/streams/CDC readers, and define retention for event logs, DLQs, and snapshots.

## 5. MongoDB Change Streams: Document-Level Changes and Resume Capability

### 5.1. Conditions for Watching

MongoDB Change Streams read change events from a supported **replica set or sharded cluster** deployment, using the corresponding driver/API. Do not assume a standalone MongoDB created for unit tests always supports Change Streams like production. Operations are emitted at the **collection**, **database**, or deployment scope depending on permissions/APIs and features.

A logical flow:

```text
Java application
   -> MongoDB primary write
   -> oplog/change history
   -> watch() cursor
   -> Java CDC consumer
   -> destination projection
   -> checkpoint resume token
```

A MongoDB change stream event can include `operationType`, `documentKey`, `_id` **resume token**, `ns`, `clusterTime`, `updateDescription`, and depending on options, `fullDocument`/pre-/post-image fields. The exact structure depends on operation type, configuration, and server version.

### 5.2. Common Change Types

| Operation | Typical Data | How the Consumer Should Interpret It |
|---|---|---|
| `insert` | Document key and post-image/document | Create projection by identity/revision |
| `update` | Modified/removed fields; fullDocument depending on option | Do not treat a delta as a full snapshot |
| `replace` | Document after replacement | Can upsert full projection if schema is sufficient |
| `delete` | Document key; pre-image when appropriately configured | Delete/tombstone; must preserve identity/ordering |
| `invalidate` | Signal that stream/cursor is invalidated on namespace changes such as drop/rename per semantics | Do not retry forever with the same cursor; handle namespace lifecycle |
| Other DDL/expanded events | Depends on server version and options | Do not assume every event is a document CRUD |

Example change stream event describing an update (abbreviated, **not the full BSON response**):

```json
{
  "_id": { "_data": "opaque-resume-token" },
  "operationType": "update",
  "ns": { "db": "commerce", "coll": "orders" },
  "documentKey": { "_id": "o-42" },
  "updateDescription": {
    "updatedFields": { "status": "PAID", "revision": 21 },
    "removedFields": ["legacyFlag"]
  }
}
```

The **resume token** in the event's `_id` is server-issued metadata and may be a BSON object with an opaque structure. Do not build a parser on the `_data` string to infer "revision=21", do not modify the token, and do not assume a token has the same meaning across two different clusters.

### 5.3. `fullDocument=updateLookup` Is Not a Before/After Snapshot at Update Time

When Java enables `FullDocument.UPDATE_LOOKUP`, MongoDB can look up the current version of the document after the update. However, if the document is updated again or deleted before the lookup runs, **`fullDocument` may reflect a newer state or no document** depending on semantics and actual races.

Example:

```text
T1  UPDATE o-42: status=PAID, revision=21
T2  UPDATE o-42: status=SHIPPED, revision=22
T3  CDC reader receives T1 event, fullDocument via updateLookup
T4  fullDocument may contain revision=22
```

Therefore, do not take `fullDocument.revision=22` and claim it is the **exact snapshot at event revision 21**. If point-in-change images are required, evaluate properly configured pre-/post-images along with retention/cost and server/version limits, or a **business outbox** written with the snapshot in the same transaction.

### 5.4. Pre-/Post-Images Are a Conditional Capability

MongoDB offers change stream **pre-images/post-images** depending on version/topology and appropriate collection configuration. When enabled, pre-/post-operation images can be retrieved in supported cases, but:

- It does not mean every collection has it enabled by default.
- Storing images increases storage/retention responsibilities.
- Images can expire or become unavailable during a late resume.
- Change event size limits and projection policies must be checked.
- Before/after info does not replace the **business intent** of a command.

If the system needs accurate auditing of old→new price changes, a domain event emitted by the source in a transaction can be clearer in meaning than a raw MongoDB field update.

### 5.5. Transaction Visibility

For writes inside a supported MongoDB transaction, the change stream reflects committed changes per the corresponding semantics; rolled-back writes must not be treated by consumers as committed changes for building projections. However, **do not assume a multi-document transaction will appear as a single business event**: one transaction can produce multiple change events. Consumers need a separate aggregate/operation ID if the business logic requires updating multiple projections for a single logical command.

### 5.6. When Is a Resume Token Used?

When a consumer reads an event and processes it successfully, it persists the **token of the processed event** in a durable store. After restart:

```text
load checkpoint token T42
-> watch(resumeAfter=T42)
-> receive subsequent changes while history suffices
```

Stream startup options have different semantics:

| Option | Use When | Caveat |
|---|---|---|
| No token | Starting a new watch from an appropriate server point | Does not automatically read old history that occurred earlier |
| `resumeAfter(token)` | Continuing after a validly checkpointed event | Token must still exist in history and match scope/options |
| `startAfter(token)` | Per version semantics, can start after an invalidate event in supported cases | Do not use unconditionally in place of resumeAfter |
| `startAtOperationTime(time)` | Starting from an appropriate operation time | Time is not always a unique event identifier; history still has limits |

**Only one compatible start/resume selector may be used on a single watch**, per the driver contract. If the token is no longer valid because the oplog has rolled over, no amount of retrying will recover lost history; you must **rebuild/reconcile**.

## 6. MongoDB Java Reactive Streams Driver: Consuming and Checkpointing

### 6.1. Lazily Initializing the Subscription

With the MongoDB Reactive Streams Driver and Reactor:

```java
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.client.model.changestream.FullDocument;
import com.mongodb.reactivestreams.client.MongoCollection;
import org.bson.Document;
import reactor.core.publisher.Flux;

final class MongoOrderFeed {
    private final MongoCollection<Document> orders;

    MongoOrderFeed(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    Flux<ChangeStreamDocument<Document>> watchNow() {
        return Flux.defer(() ->
            Flux.from(orders.watch()
                .fullDocument(FullDocument.UPDATE_LOOKUP)));
    }
}
```

`MongoCollection<Document>` is obtained from the application's shared reactive MongoDB client. `Flux.defer` makes it clear that we **create/subscribe to the stream per subscription**, rather than starting async I/O immediately when initializing a singleton service. The driver manages cursor resources when the subscription is cancelled/completed, but client closing and lifecycle still need to be verified in integration tests.

**Do not call `watchNow().subscribe()` directly inside a constructor or startup bean** without a supervisor managing disposables, retry budget, health, shutdown, and checkpoints; a subscription that errors and disappears will cause "CDC silently stopped".

### 6.2. Opening from a Saved BSON Resume Token

```java
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.reactivestreams.client.MongoCollection;
import org.bson.BsonDocument;
import org.bson.Document;
import reactor.core.publisher.Flux;

Flux<ChangeStreamDocument<Document>> resumeOrders(
        MongoCollection<Document> collection,
        BsonDocument resumeToken) {
    if (resumeToken == null) {
        throw new IllegalArgumentException("Resume token required");
    }
    return Flux.defer(() ->
        Flux.from(collection.watch().resumeAfter(resumeToken)));
}
```

The token must be stored **intact** as BSON or a lossless round-trip representation. Do not slice the token yourself to extract an operation timestamp; do not take a token from another table/shard namespace and try it senselessly.

### 6.3. Checkpointing After Successful Apply

Define abstractions with clear contracts:

```java
import org.bson.BsonDocument;
import reactor.core.publisher.Mono;

interface ResumeTokenStore {
    Mono<BsonDocument> load(String subscriptionId);
    Mono<Void> save(String subscriptionId, BsonDocument token);
}

interface OrderProjection {
    Mono<Void> apply(
        com.mongodb.client.model.changestream.ChangeStreamDocument<
            org.bson.Document> event);
}
```

A **sequential** processing pipeline (without per-event parallelism):

```java
import org.bson.BsonDocument;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<BsonDocument> consumeAndCheckpoint(
        Flux<com.mongodb.client.model.changestream.ChangeStreamDocument<
            org.bson.Document>> changes,
        OrderProjection sink,
        ResumeTokenStore checkpoints) {

    return changes.concatMap(event -> {
        BsonDocument token = event.getResumeToken();
        if (token == null) {
            return Mono.error(new IllegalStateException(
                "Change event without resume token"));
        }
        return sink.apply(event)
            .then(checkpoints.save("commerce-orders-projector", token))
            .thenReturn(token);
    });
}
```

**What the above order guarantees:** the program only advances the checkpoint **after the `sink.apply(event)` Publisher signals completion**. However, apply and checkpoint across two stores can be **non-atomic**:

```text
T1  apply event E42 to Neo4j → succeeds
T2  process crashes before saving token E42
T3  restart from token E41
T4  receive E42 again
```

Therefore, the pipeline has **at-least-once delivery/application by recovery design**, not exactly-once effect. The Neo4j sink must be idempotent by event ID/business revision, or have a strong enough ledger/constraint. If you reverse the order and save the token **before** apply, a crash after checkpoint can **lose events**.

### 6.4. Do Not Checkpoint Past In-Flight Events When Running in Parallel

Anti-pattern:

```java
changes.flatMap(event ->
    sink.apply(event)
        .then(checkpoints.save(
            "orders", event.getResumeToken())),
    64);
```

Suppose E42 processes slowly while E43 finishes first and checkpoints E43. If the process crashes before E42 finishes, restarting after E43 may skip E42. To preserve proper progress:

1. Use `concatMap` for a single stream if throughput allows.
2. Or partition/serialize by aggregate key and use a **contiguous acknowledged frontier** before advancing the checkpoint.
3. Do not treat completion order as source order.
4. If the source has multiple partitions/shards, manage checkpoints at the connector's proper **position unit**.

### 6.5. Starting With and Without a Checkpoint

Startup logic:

```text
if checkpoint exists and is valid:
    resumeAfter(savedToken)
else if this is a brand-new projection:
    run coordinated bootstrap snapshot + catch-up
else:
    fail/rebuild/reconcile; DO NOT quietly watch from NOW
```

**Having no token** in a new consumer does not mean "all data is already synchronized"; if the database already contains Orders before subscription time, a snapshot/bootstrap step is required.

### 6.6. Driver Auto-Resume Does Not Replace Application State Management

The MongoDB driver can automatically retry resuming a change stream for certain resumable errors per the driver contract. However:

- It cannot reopen if the required history has been purged.
- It does not solve mapping/data errors at the sink.
- It does not know which events have committed to Neo4j/Redis/Cassandra.
- It does not manage business revisions, DLQs, or backlog shedding.
- It cannot turn listener process crashes into exactly-once delivery.

The application still needs **persistent checkpoints, error classification, metrics, a failover/resume policy, idempotency, and reconciliation**.

### 6.7. Invalidate Events and Namespace Changes

When a collection is dropped/renamed or index/namespace lifecycle changes per supported semantics, the consumer can receive an invalidate event and the stream terminates. Do not write `retryWhen(retryForever)` expecting `resumeAfter` with the same token to always succeed. Decide:

- Is watching the new namespace allowed?
- Does the collection/index need to be recreated or the watch scope changed?
- In what way does the previous data still exist?
- Is `startAfter` needed per the API/version?
- Must we bootstrap/rebuild if continuity is not guaranteed?

This is a **schema/lifecycle** incident, not merely a transient network error.

## 7. Redis Pub/Sub and Keyspace Notifications: Ephemeral Events, Not Durable CDC

### 7.1. Redis Pub/Sub Has Different Semantics from Stored Logs

Redis Pub/Sub uses `PUBLISH channel message` and `SUBSCRIBE channel`:

```text
Publisher                     Redis                 Subscriber A
   |  PUBLISH orders:update     |                         |
   +--------------------------->|------------------------>|
   |                            |                         |
   |                            | Subscriber A disconnect |
   |  PUBLISH orders:update     |     (offline)           |
   +--------------------------->|   no durable replay      |
```

Pub/Sub messages **are not stored by Redis for offline consumers to re-read**. Under standard Pub/Sub semantics, delivery is described as **at-most-once**: events can be lost during connection interruptions or when subscribers are not listening, with no consumer-group pending list for replay like Redis Streams.

**Do not use Pub/Sub as a reliable audit source or outbox replacement** when every business event must arrive completely. It is suitable for ephemeral notifications such as "refresh your view/cache" when backed by a TTL, cache miss, or reconciliation fallback.

### 7.2. Keyspace Notifications

Redis can emit **keyspace/keyevent notifications** for key operations when configured, such as when a key expires or is deleted. Configuration via `notify-keyspace-events` determines which event groups are emitted. Channel names and event types must match the actual configuration/server/cluster mode.

Conceptual example:

```text
SET session:s-42 "..." EX 1800
...
Redis detects expiration of session:s-42
-> publish keyevent notification such as "expired"
-> active subscriber receives notification
```

Things that **must not be assumed**:

- Expiration events arrive **at the exact moment TTL hits 0**. Redis detects key expiration on access and via internal expiration sweeps, which have latency.
- Every event contains the **key value before deletion**. Keyevent notifications typically contain the **key/event name**, not the full document state.
- Offline subscribers can read them later. **No**.
- Every Redis Cluster node will automatically forward all notifications from the entire cluster to a single subscription. Node/cluster scope must be verified; you may need to subscribe to multiple nodes.
- A key expiry notification equals a business "OrderCancelled". **No**; it is a key-expiration signal.

### 7.3. Example of Why Redis Notifications Are Insufficient for Building Read Models

Suppose a Redis Product cache has a TTL and a subscriber listens to `expired` to delete the Product from Elasticsearch:

```text
MongoDB Product is still ACTIVE.
Redis cache key expires on its own.
Subscriber receives expired.
Subscriber deletes Product from search index.  <-- WRONG.
```

A cache key expiring **does not mean the Product in the source database was deleted**. Cache changes are not business source mutations. Do not use eviction/expired events as the primary source for business deletions, payments, or inventory state.

### 7.4. Appropriate Use Cases

Pub/Sub/keyspace notifications can assist with:

- Notifying multiple instances that a cache entry just changed.
- Revalidating UI/dashboards via best-effort signals.
- Observing certain key expiration events for metrics/diagnostics.
- Acting as a "hint" to re-read from the source, **not an unlosable command**.

When a consumer goes offline, there must be a self-healing mechanism: cache TTL, periodic refresh, version checks, or another durable stream/outbox.

### 7.5. Java Reactive Redis Pub/Sub

Spring Data Redis provides reactive abstractions for subscribing to Redis channels in compatible versions. Example illustrating the API idea:

```java
import org.springframework.data.redis.connection.ReactiveSubscription;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import org.springframework.data.redis.listener.ChannelTopic;
import reactor.core.publisher.Flux;

// In a Spring Data Redis version that supports the corresponding API:
Flux<ReactiveSubscription.Message<String, String>> messages =
    redisTemplate.listenTo(new ChannelTopic("product:invalidations"));
```

Specific message/method types and reconnect handling must be checked against the Spring Data Redis version. Regardless of how well the Java framework handles reconnects, **Pub/Sub does not become a durable feed** after the client reconnects; messages published during disconnection are still not replayed.

## 8. Redis Streams: Replayable, But **Not Automatically CDC**

### 8.1. Streams Are an Append-Only Data Structure Written by Producers

A Redis Stream stores entries when a producer calls `XADD`. Example:

```text
XADD orders:events * type ORDER_PAID orderId o-42 revision 21
  -> 1795946400000-0
XADD orders:events * type ORDER_SHIPPED orderId o-42 revision 22
  -> 1795946400001-0
```

IDs in the example only illustrate the `milliseconds-sequence` syntax. IDs are ordered within a single stream according to Redis rules; they are **not a system-wide business revision** and do not guarantee ordering across two streams/Redis clusters.

If a Product changes in MongoDB, **Redis does not automatically execute XADD** unless the application/connector has designed a forwarding pipeline. Calling Redis Streams "CDC" is only appropriate when referring to a **pipeline using Streams to transport events already captured at another source**, or when the app writes events directly under a clear transaction boundary.

### 8.2. XREAD and XREADGROUP

| Read Method | Scope | Caveats |
|---|---|---|
| `XREAD` with last ID | Single consumer reads entries after a given ID | Consumer must store cursor/checkpoint; no built-in consumer group ack |
| `XREADGROUP` | Consumers share work in the same consumer group | Delivered entries are tracked in the **Pending Entries List (PEL)** until acked |
| `XACK` | Confirms entry was processed within the group | **Does not delete the stream entry**; only removes the group's pending record |
| `XPENDING` | Inspects currently pending entries | Helps detect dead/slow consumers |
| `XCLAIM`/`XAUTOCLAIM` | Transfers/claims pending work when supported conditions/version are met | Does not mean the event was not previously applied at the sink |
| `XTRIM`/maxlen | Caps the number of retained entries | Can lose replay capability; retention must be calculated |

### 8.3. Creating a Consumer Group from the Beginning or from Now

When creating a consumer group, the starting point matters:

```text
XGROUP CREATE orders:events projectors 0 MKSTREAM
   -> group re-reads entries from the beginning of what remains in the stream.

XGROUP CREATE orders:events projectors $ MKSTREAM
   -> group starts with new entries added after the current point.
```

If the system already has events and you create a group with `$`, those old entries **are not automatically fed into the new processing flow** as if an "initial bootstrap" had completed. Choose the start ID according to requirements, runbooks, and backfill mechanisms.

### 8.4. Java Lettuce: Producer XADD Is an Async Operation

Example with the Lettuce client (version supporting the APIs below), with connection managed by the application:

```java
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.Map;
import reactor.core.publisher.Mono;

final class RedisStreamProducer {
    private final RedisAsyncCommands<String, String> redis;

    RedisStreamProducer(StatefulRedisConnection<String, String> connection) {
        this.redis = connection.async();
    }

    Mono<String> appendOrderEvent(
            String orderId, long revision, String eventId) {
        return Mono.defer(() ->
            Mono.fromCompletionStage(
                redis.xadd("orders:events", Map.of(
                    "eventId", eventId,
                    "orderId", orderId,
                    "revision", Long.toString(revision),
                    "type", "ORDER_UPDATED"))));
    }
}
```

**The purpose of `Mono.defer`** is to avoid sending XADD before subscription. However, if `appendOrderEvent()` is re-subscribed after a timeout, calling XADD again can create **an entry with a different ID for the same logical event**, even if `eventId` in the fields is identical. Redis Streams **does not automatically enforce a unique constraint on a payload `eventId`**. To ensure exactness per `eventId` in Redis, you need proper producer-side deduplication (such as an atomic script/ledger with retention) or consumer idempotency.

### 8.5. Java Lettuce: Reading a Consumer Group and Acking After Processing

Reading one batch from an existing group:

```java
import io.lettuce.core.Consumer;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.XReadArgs;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

interface OrderEventSink {
    Mono<Void> apply(String eventId, String orderId, long revision);
}

Flux<String> consumeNewBatch(
        RedisAsyncCommands<String, String> redis,
        OrderEventSink sink) {

    return Mono.defer(() ->
        Mono.fromCompletionStage(redis.xreadgroup(
            Consumer.from("projectors", "worker-1"),
            XReadArgs.Builder.count(100),
            XReadArgs.StreamOffset.lastConsumed("orders:events"))))
        .flatMapMany(Flux::fromIterable)
        .concatMap((StreamMessage<String, String> message) -> {
            var values = message.getBody();
            String eventId = values.get("eventId");
            String orderId = values.get("orderId");
            long revision = Long.parseLong(values.get("revision"));
            return sink.apply(eventId, orderId, revision)
                .then(Mono.defer(() ->
                    Mono.fromCompletionStage(redis.xack(
                        "orders:events", "projectors", message.getId()))))
                .thenReturn(message.getId());
        });
}
```

This is **a single non-blocking batch read**, not an infinite loop. A daemon consumer needs a supervisor/polling loop (blocking read APIs can be used on a dedicated connection per contract), cancellation, shutdown, and a retry policy. The `Lettuce` connection and async commands have an application-managed lifecycle; do not close the connection before the Publisher completes.

**Important:** The example does not handle poison events (missing fields/parse errors), pending recovery, multi-consumer concurrency, or broker outages. For production:

1. Validate event schema; malformed entries → DLQ/reconciliation instead of blocking the group forever.
2. The sink must be idempotent by event ID/revision.
3. Only `XACK` after the sink confirms apply or the event is confirmed as a valid stale/duplicate.
4. Recover the PEL via XPENDING/XAUTOCLAIM based on idle time/consumer liveness policy.
5. Monitor trimming/retention so unprocessed entries are not lost.

### 8.6. XACK Does Not Mean Exactly-Once

Timeline:

```text
T1  XREADGROUP delivers entry E42 to worker-1.
T2  Worker-1 writes E42 to Neo4j successfully.
T3  Worker-1 crashes before XACK.
T4  Worker-2 XAUTOCLAIMs E42.
T5  Worker-2 writes E42 a second time if sink does not dedup.
```

**PEL + XACK aims at delivery/recovery**, not replacing sink uniqueness or atomic receipts. Conversely, if XACK runs before the sink commits, a crash can remove the event from pending without it being properly processed.

### 8.7. Trim/Retention and Pending Entries

Redis Stream entries can be trimmed or the key deleted/expired by policy. PEL bookkeeping may still point to entries whose payload is gone, and recovery API behavior varies by version. Do not assume "being pending means the payload is kept forever". For a stream serving audit/rebuild:

- Size retention for **max downtime + catch-up time + safety margin**.
- Do not just use `MAXLEN` without consumer lag metrics.
- Alert before the oldest retained ID overtakes a consumer's lagging position.
- Use another durable source if long-term history retention is needed.
- When a segment is lost, perform reconciliation/snapshot; do not pretend the event payload still exists.

### 8.8. Redis Cluster and Consumer Topology

Redis Cluster distributes stream keys across hash slots. Multi-key Lua/transactions and streams across multiple shards have same-slot/ordering constraints when using the corresponding APIs. A group belongs to a **specific stream key**, and does not automatically create a global order across all stream keys. If splitting streams by tenant/partition to increase throughput, consumers must manage multiple groups/positions and event order within the proper key scope.

## 9. Cassandra CDC: Commitlog, CDC Staging, and Distributed Limits

### 9.1. Cassandra CDC Is Unlike MongoDB Collection Watch

Apache Cassandra has CDC capabilities based on the **commit log** when tables are configured to capture changes in supported versions and settings. On deployments with this feature, commitlog segments/CDC files are stored in a dedicated CDC location (e.g., the `cdc_raw` area) for a connector to process.

**This does not mean every `INSERT` in Cassandra automatically emits a JSON business event streamed straight to a Java client.** Typically a **CDC agent/connector** is required to read raw mutations/logs, handle schemas and routing, and publish to Kafka/Pulsar or another message backbone.

```mermaid
flowchart LR
    A[Java CQL write] --> B[(Cassandra replicas / commitlogs)]
    B --> C[CDC raw data per node]
    C --> D[CDC agent / connector]
    D --> E[Kafka / Pulsar / durable queue]
    E --> F[Java CDC consumer]
    F --> G[(Projection / audit / search)]
    F --> H[Checkpoint / dedup]
```

A write can create mutation records on **multiple replicas**. The connector must understand deduplication, timestamps, schemas, and topology so it does not emit **three independent business events** just because three replicas recorded the same logical mutation.

### 9.2. Configuring a CDC Table

Illustrative CQL for a supported deployment:

```cql
CREATE TABLE events_by_user (
    tenant_id text,
    user_id text,
    event_time timeuuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, user_id), event_time)
) WITH cdc = true;
```

Or enable CDC on an existing table using the command appropriate to the server version. **Enabling `cdc=true` does not automatically create a broker topic, connector, or Java subscription.** The cluster also needs node-level CDC/commitlog storage configuration and throughput control.

### 9.3. CDC Disk Capacity and Backpressure Can Affect Source Writes

CDC raw storage is not infinite. If the CDC consumer/agent falls behind and CDC staging fills up to the node-level limit, Cassandra versions/configurations may **reject writes to CDC-enabled tables** instead of keeping logs unbounded. This means a **downstream CDC outage** can become a **source write availability issue**.

Runbooks need to measure:

- Size and age of CDC raw segments on each node.
- Connector lag and number of processed/pending segments.
- Producer throughput, mutation size, and TTL/tombstone rate.
- Disk capacity, commitlog/CDC limits, and disk pressure.
- Number of failed events due to schema changes or corrupt/incomplete segments.

Do not blindly increase CDC retention/disk quota without calculating catch-up speed, node replacement capability, and expected outage duration.

### 9.4. Mutations Are Not Always Enough to Build a Business Event

Cassandra has:

- Inserts/updates (some CQL updates are represented as mutations/upserts).
- Deletes/tombstones.
- TTL expiration, compaction, and lifecycle behaviors.
- Counter mutations and conditional LWTs with their own semantics.

**Do not assume every TTL expiration emits a CDC event at the exact second of expiration** equivalent to an application-issued `DELETE`. In many Cassandra designs, TTL/tombstones operate through the read path/data lifecycle; a connector may capture **write-time mutation/TTL metadata**, but a "business expiration event" at actual expiry time is not a default guarantee.

If the business requires `SessionExpired` at a specific time, use an appropriate scheduler/domain state machine; do not treat the raw CDC log as a timer.

### 9.5. Ordering in Cassandra

A logical partition key such as `(tenantId,userId)` may require event ordering. However, Cassandra distributes writes across multiple replicas, timestamps can be client- or server-assigned, and last-write-wins/reconciliation depends on semantics. A CDC connector may provide **per-partition/topic-key ordering**, but does not automatically create a total order of all writes across the cluster.

**A CQL write timestamp is not a guaranteed monotonically increasing business revision in every situation.** If the source needs per-aggregate order, store the revision under business conditions or use an event-write model with an appropriate sequence; account for LWT contention if generating sequences via conditional writes.

### 9.6. LWT and CDC Have Two Different Jobs

```cql
INSERT INTO order_receipts (
    tenant_id, operation_id, order_id, status
) VALUES (?, ?, ?, ?)
IF NOT EXISTS;
```

LWT supports conditional writes in Cassandra within its supported scope. CDC only helps **observe the mutation** afterward. If the application wants each order event to produce one projection update, the sink still needs idempotency. A successful CDC delivery **does not prove an LWT condition was applied** unless the connector/source event contract explicitly defines the committed data.

### 9.7. Choosing a Connector with Clear Provenance

Options in the Cassandra ecosystem are typically ecosystem connectors/agents, Kafka Connect/Pulsar integrations, or corresponding managed services. Do not treat every product named "Cassandra CDC connector" as a core Apache Cassandra component or assume identical semantics.

Before choosing:

1. Verify the Cassandra server/distribution/version and CDC feature.
2. Verify the connector is **supported** and has a suitable maintenance path.
3. Determine where source offsets/checkpoints are stored and what happens when the agent crashes.
4. Document how duplicates from replicas and schema evolution are handled.
5. Check tombstones/deletes, TTLs, counters, and collection mutations.
6. Check CQL→event schema/Avro/JSON mapping and schema registry.
7. Calculate disk, lag, broker retention, replay, and disaster recovery.

### 9.8. Java Consuming Cassandra CDC via Kafka/Reactor Kafka

Suppose a connector publishes **a normalized event** to topic `cassandra.orders.cdc`. Java consumer using Reactor Kafka (with compatible dependencies/versions):

```java
import java.util.List;
import java.util.Properties;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.kafka.receiver.KafkaReceiver;
import reactor.kafka.receiver.ReceiverOptions;
import reactor.kafka.receiver.ReceiverRecord;

// Kafka client properties (bootstrap, group.id, deserializers,
// security settings) are passed from secure configuration.
Properties properties = new Properties();
properties.putAll(kafkaSettings);

ReceiverOptions<String, String> options =
    ReceiverOptions.<String, String>create(properties)
        .subscription(List.of("cassandra.orders.cdc"));

Flux<ReceiverRecord<String, String>> records =
    KafkaReceiver.create(options).receive();

records.concatMap(record ->
    decodeAndValidate(record.value())
        .flatMap(event -> idempotentSink.apply(event))
        .doOnSuccess(ignored -> record.receiverOffset().acknowledge())
);
```

`kafkaSettings`, `decodeAndValidate`, and `idempotentSink` are application-provided abstractions; the example illustrates **acking after the sink Publisher completes**. In practice, you must **return/subscribe to the chain under runtime supervision**; this snippet does not run on its own because there is no subscription. `acknowledge()` may only mark the offset for the receiver to commit later per policy; **it does not automatically commit atomically with Neo4j/MongoDB**.

With multiple topic partitions, a single global `concatMap` can slow throughput; you can process **per Kafka partition/aggregate key** with per-partition checkpoints and a contiguous acknowledged frontier. However, for accurate per-aggregate ordering, **message keys must be produced consistently**; rebalances, revokes, broker retention, and duplicate delivery must also be handled.

## 10. Neo4j CDC: Graph Changes and Transaction Boundaries

### 10.1. Neo4j CDC Depends on Edition/Feature

Neo4j provides **Change Data Capture** in supported versions/editions, allowing changes to be queried from transaction history via the corresponding APIs/procedures. Check:

- Whether the edition/tier and server version support CDC.
- CDC enabled configuration, transaction log retention, and database scope.
- Permissions to call procedures, selectors, and graph data exposure.
- Cluster/topology, database restarts/failovers, and snapshots/rebuilds.

Do not blindly apply `db.cdc.*` snippets from one Neo4j version's docs to every Community/Enterprise/Aura instance assuming they will run. In some older systems, users relied on **transaction event handlers, APOC triggers, or Kafka connectors**; these have different trigger/rollback/replay semantics than the official **CDC transaction log**.

### 10.2. Graph Change Events Differ from Document Events

Neo4j stores nodes, relationships, labels, and properties. A graph transaction might do:

```cypher
MATCH (a:User {uid: $userId, tenantId: $tenantId})
MATCH (b:Order {orderId: $orderId, tenantId: $tenantId})
MERGE (a)-[r:PLACED]->(b)
SET r.updatedAt = datetime();
```

The corresponding CDC event can reflect **relationship create/update** and node/property/label changes, depending on feature/selector. However, consumers must distinguish:

- **Element/internal identifier:** has its own lifecycle and stability, and should not be used as a cross-store business ID.
- **Business key:** e.g., `(tenantId,uid)`, `(tenantId,orderId)`, requiring uniqueness constraints at the source.
- **Relationship identity:** endpoints, relationship type, and business relationship key if any.
- **Transaction grouping:** a transaction has multiple changes; it is not automatically a single domain event.

Do not treat a change on `:PLACED` as proof of "OrderPaid" unless the domain source defines it so.

### 10.3. Neo4j CDC Cursor/ID and Query

In Neo4j CDC versions supporting the corresponding procedures, the usage pattern can be:

```cypher
// Obtain an appropriate starting point before subscribing/tailing,
// syntax must be verified against the server version:
CALL db.cdc.current() YIELD id RETURN id;

// Query changes since an identified position:
CALL db.cdc.query($from, $selectors)
YIELD id, txId, seq, metadata, event
RETURN id, txId, seq, metadata, event;
```

This is illustrative syntax **for versions that have these procedures**; fields/option signatures and tail/poll capabilities may vary. Java must check token/id types, current/earliest available boundaries, retention, and selectors. Do not parse `id` into time/business revision if the API treats it as an opaque position.

### 10.4. Java Neo4j Driver: Cursors Are Valid Only Within DB/API Scope

A better abstraction than coupling business logic directly to procedure names:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record GraphChange(
    String cursor,
    String transactionId,
    long sequence,
    String entityBusinessKey,
    String operationType
) {}

interface GraphChangeSource {
    Flux<GraphChange> readFrom(String cursor);
}

interface GraphChangeCheckpoint {
    Mono<String> load(String subscriptionName);
    Mono<Void> save(String subscriptionName, String cursor);
}

interface GraphProjection {
    Mono<Void> apply(GraphChange event);
}

Flux<GraphChange> projectGraphChanges(
        GraphChangeSource source,
        GraphChangeCheckpoint checkpoint,
        GraphProjection sink,
        String validCursor) {
    return source.readFrom(validCursor)
        .concatMap(change -> sink.apply(change)
            .then(checkpoint.save("graph-projector", change.cursor()))
            .thenReturn(change));
}
```

`GraphChangeSource` is an adapter implemented using the **compatible Neo4j Java Driver/procedures** for the pinned version. A CDC cursor is only scoped to the **database/CDC stream/history**; it cannot be used as a Kafka offset or MongoDB resume token. Like MongoDB, crashing after apply but before checkpoint will redeliver, so the sink must be idempotent.

### 10.5. Transaction Event Handlers/Triggers Do Not Replace Durable CDC

A Neo4j procedure/trigger can run logic before/after a transaction within different scopes. However:

- **Before-commit hooks** are not committed change events; the transaction may still roll back.
- **After-commit callbacks** can fail/crash before sending an external message, losing the event without a durable outbox.
- An APOC trigger may have edition/version availability limits and add overhead to the write path.
- A Kafka connector may provide delivery per its own configuration; snapshot modes/replay guarantees must be distinguished.

If durable at-least-once delivery is needed for business events, consider **graph-local outbox nodes** written in the same Neo4j transaction (when appropriate), followed by relay/retry and cleanup; or Neo4j CDC where it actually has a suitable contract. Do not emit external Kafka messages inside a transaction callback and claim cross-store atomicity.

### 10.6. Transaction History Retention and Rebuild

Neo4j CDC depends on history/transaction logs retained by the server within its supported scope. If the projector is offline longer than retention:

1. The old cursor may no longer be resumable.
2. The connector cannot "replay" purged logs merely by retrying.
3. You need to backfill/snapshot the current graph, typically with enough identity and version to reconcile.
4. Catch up on changes that continue occurring during the snapshot.
5. If the source must retain business history longer, write a separate **domain outbox/event store**.

Graph snapshots must also account for **relationship fan-out and supernodes**, pagination, and resource limits; do not load the entire graph into RAM via one huge Cypher query/Java list.

### 10.7. Ordering Between MongoDB Order and Neo4j Relationship

If Order is authoritative in MongoDB and Neo4j is only a projection:

```text
MongoDB Order Created rev1
  -> outbox ORDER_CREATED
  -> projector MERGE User-[:PLACED]->Order
Neo4j CDC may emit "relationship created"
```

**Do not create an infinite loop:** a Neo4j CDC consumer treating projection changes as a new business source event to write a new MongoDB Order Created. **Define source ownership**, event origin/correlation IDs, filtering, and avoid re-emitting the same logical command in a cycle between stores.

## 11. Transactional Outbox: When "Data Commit + Event Emission" Must Stay Together

### 11.1. The Dual-Write Problem

An API:

```java
// ANTI-PATTERN: no shared transaction between MongoDB and Redis.
mongoRepository.save(order);
redisPubSub.publish("orders:events", "ORDER_CREATED");
```

If MongoDB commits and the process crashes before `PUBLISH`, the Order exists but the event is lost. If Redis publishes first and MongoDB rolls back, downstream may see an Order that was never committed.

**Transactional outbox** stores an event record in the **same source transaction**:

```mermaid
flowchart LR
    A[Java command handler] --> B[MongoDB source transaction]
    B --> C[Order + Outbox record]
    C --> D[Commit]
    D --> E[Outbox relay]
    E --> F[Broker / Redis Stream]
    F --> G[Java projector]
    G --> H[Neo4j / Cassandra / Redis / Search]
```

The source transaction guarantees (within the supported topology/version and proper design) that **Order and Outbox commit together or roll back together**. The relay can read the outbox via **MongoDB Change Stream**, indexed state polling, or an appropriate connector.

### 11.2. An Outbox Schema with a Contract

```json
{
  "_id": "evt-20261129-001",
  "aggregateType": "ORDER",
  "tenantId": "t-7",
  "aggregateId": "o-42",
  "aggregateRevision": 21,
  "eventType": "ORDER_STATUS_CHANGED",
  "payload": {
    "status": "PAID"
  },
  "schemaVersion": 2,
  "createdAt": "2026-11-29T10:00:00Z",
  "publishedAt": null
}
```

Place a unique index on `_id`/business operation ID, and define revision ordering at the source. An outbox event contains full business context when needed, rather than forcing downstream to infer semantics from a `status` update in CDC.

**Do not generate a new event ID when the relay retries:** an outbox record must keep a stable identity. `publishedAt` is operational metadata, not a guarantee that the broker processed the event exactly once.

### 11.3. Outbox Relay Still Has Duplicate Delivery

```text
T1  Relay reads outbox evt-42.
T2  Broker acknowledges receiving evt-42.
T3  Relay crashes before marking publishedAt.
T4  Relay restarts, re-emits evt-42.
```

This is the common **at-least-once relay**. The sink must be idempotent by `eventId/revision`; do not delete the outbox event before receiving durable delivery confirmation. With broker transactions/outbox connectors, "exactly once" generally holds only within **the described broker or connector scope**, and does not automatically include transactions in Redis/Neo4j/Cassandra.

### 11.4. Outbox vs. Native CDC

| Criterion | Native Change Stream/CDC | Transactional Outbox |
|---|---|---|
| Covers writes from diverse tools | Can capture admin/import updates to source too | Only emits events for write paths that explicitly write outbox |
| Business intent | Must be inferred from database mutation; easily lost | Explicit event type/operation ID/revision |
| Payload | Delta, image, low-level mutation depending on source | Designed around consumer contract |
| Atomic with source | Change log tied to source commit semantics | Event record in the same source transaction |
| Replay | Limited by feed history/retention | Outbox can be retained longer depending on retention and storage |
| Operations | Change stream/connector/cursor management | Relay, publication state, cleanup, and dedup |
| Schema migration | Coupled to raw source schema | Explicit schemaVersion and domain compatibility |

Not every datastore supports multi-record transactions suitable for an outbox:

- **MongoDB:** can write document + outbox collection in the same transaction when topology supports it.
- **Neo4j:** can store graph mutation + outbox node in the same Neo4j transaction if designed properly.
- **Redis:** can write state + append stream using a script/MULTI within the appropriate Redis scope, though Redis persistence/failover semantics differ from other ACID sources.
- **Cassandra:** must be designed around actual partition/conditional/atomic batch guarantees; do not claim a generic outbox table in another partition commits all-or-nothing like a MongoDB multi-document transaction.

### 11.5. Outbox Polling and Change-Stream Tailing

| Relay Method | Pros | Cons |
|---|---|---|
| Poll `publishedAt=null` via index | Easy to explain, few raw CDC dependencies | Query load, locking/leases, duplicate claims, polling latency |
| Watch outbox collection via MongoDB Change Stream | Near real-time, no continuous scanning | Needs resume token, oplog retention, bootstrap for unpublished records |
| Connector reading change/transaction log | Managed pipeline, broker integration | Version/config/offset complexity, schema/format contract |

Critical systems often keep a **reconciliation/polling fallback** in case the change stream cursor loses history or the relay fails for a long time. Do not use `watch()` from now and assume all outbox events have already been emitted.

### 11.6. Do Not Call External Services Inside a Retryable Transaction Callback

MongoDB/Neo4j transaction callbacks may be re-executed under retry policies. If a callback calls:

```text
payment.charge()
redis.incr()
email.send()
```

those side effects may occur more than once even if the database transaction ultimately commits only once. Write an **outbox event/operation receipt** inside the source transaction and let a separate worker perform external side effects under an idempotency contract.

## 12. Snapshot + CDC: Initializing Projections When the Source Already Has Data

### 12.1. Why "Subscribe and Start from NOW" Is Insufficient

Suppose MongoDB Orders already has 3 million documents. A new Neo4j projection only calls `watch()` from deployment time:

```text
Old Orders: o-1 ... o-3,000,000 -> no new events.
New Order o-3,000,001 -> has a change event.
```

The graph then only knows the new Order; all old Orders **are missing from the read model** even though they exist in the source.

### 12.2. The "Capture First, Backfill Later" Flow

A common solution if the connector/driver/topology allows holding a valid starting point:

```mermaid
flowchart TD
    A[Create empty target projection v2] --> B[Establish capture point T0]
    B --> C[Start durable CDC capture from T0]
    C --> D[Backfill source snapshot in batches]
    D --> E[Replay / catch up changes since T0]
    E --> F[Compare revisions + tombstones]
    F --> G{Caught up and validated?}
    G -->|No| H[Continue catch-up / repair]
    H --> F
    G -->|Yes| I[Switch read alias / route consumers to v2]
```

**Capture must start early enough**, before reading the entire snapshot, and history must be retained throughout the process. Do not take the Java machine's wall clock as "token T0" if the database feed only supports opaque cursors. You need an API-supported mechanism to obtain the CDC point and consistent synchronization conditions with the source/version.

### 12.3. Races Between Snapshot and Events

Example:

```text
T0  Start capture.
T1  Snapshot worker reads Product p-42 revision=21.
T2  Product p-42 is deleted at revision=22.
T3  CDC consumer receives Delete revision=22.
T4  Snapshot worker later writes p-42 revision=21 to target.
```

A blind snapshot upsert at T4 **resurrects** the Product. You should:

1. Record version/revision for every source record.
2. When upserting the projection, apply only if **revision is newer** than stored state.
3. Keep a tombstone/ledger for delete revision=22.
4. For sources without strong enough revisions, **separate backfill and catch-up phases** on a new index so snapshot writers do not overwrite consumers; duplicates/deletes/consistency still need handling.
5. Do not use the snapshot processing timestamp to determine the latest version.

### 12.4. A Snapshot Is Not Automatically a Cluster-Wide Point-in-Time Cut

Reading a MongoDB collection, Cassandra partitions, Redis keys, or a Neo4j graph over several hours **does not automatically produce a single point-in-time snapshot**. Data can change between pages, and a record can be scanned before or after a mutation.

To achieve consistency, design around actual capabilities:

- Snapshot/read concerns or backup/export mechanisms supported by the source system.
- CDC from a point **no later than** ongoing writes.
- Revision guards to resolve snapshot/stream races.
- Deduplication for records read more than once.
- Ensuring the log has enough retention until catch-up completes.

Do not call `findAll()` or `MATCH (n) RETURN n` and assume it provides a consistent global checkpoint across a cluster without a corresponding transaction/snapshot contract.

### 12.5. When the Log No Longer Retains T0

If backfill takes longer than retention of the oplog/CDC files/Redis stream/trx logs:

1. Token T0 may no longer be valid.
2. A segment of changes will not be replayed.
3. You cannot "make the pipeline green" simply by resetting the cursor to now.
4. You must increase retention/shorten backfill duration or restart the process from a verifiable point.

Therefore, **estimate snapshot + catch-up duration and set up alerts for the CDC history horizon** before running a large backfill.

### 12.6. Knowing What "Caught Up" Means

The count of received events is not enough: there are in-flight events, broker pending items, other queues, and sink commits. A reliable cutoff can rely on:

- Source watermark/position per supported CDC mechanism.
- Partition offsets that have been **applied and checkpointed** contiguously up to the target mark.
- No stale event revisions still pending at the consumer.
- Reconciliation sampling on values/tombstones and schema.
- P95/p99 projection lag meeting SLA.

If consumers write across multiple shards in parallel, do not advance a global checkpoint just because one shard has reached the watermark.

## 13. Checkpoints, Acks, and Transactional Apply: Why Duplicates Are Normal

### 13.1. Two Things That Must Be Stored

**Source position:** how far the feed has been read, e.g., resume token, stream ID/group pending offset, Kafka topic-partition offset, Neo4j CDC cursor.

**Sink progress:** which events/revisions have produced a business effect at the destination, typically:

```text
projection_receipts:
    subscriptionId
    eventId
    aggregateKey
    aggregateRevision
    appliedAt
    resultHash
```

Source position and sink progress **are not the same thing**. If stored in two different datastores, crashing between the two writes creates a race.

### 13.2. Matrix of Every Crash Point

| Crash Occurs | Sink Applied? | Checkpoint Written? | Action After Restart |
|---|---|---|---|
| Before processing event | No | No | Normal replay |
| During sink request, no ACK | **Unknown** | No | Resolve/dedup; do not assume unapplied |
| After sink commit, before checkpoint | Yes | No | Duplicate replay; sink must be idempotent |
| After durable checkpoint write | Yes (if ordered properly) | Yes | Resume after recorded event |
| Checkpoint before sink apply | No | Yes | **Event loss** on crash; avoid this design |

This is why **checkpoint after apply + idempotent sink** is usually the foundational model for a CDC consumer.

### 13.3. Idempotent Projection by Revision

Suppose an Order has revision 21. The projection can do:

```text
IF target.currentRevision >= incomingRevision:
    recognize STALE_OR_DUPLICATE; do not overwrite
ELSE:
    update target values and storedRevision atomically
```

"Atomically" must be implemented using an appropriate mechanism:

- **MongoDB sink:** conditional update/transaction+unique index within scope.
- **Redis sink:** atomic Lua/SET conditional protocol, considering cluster key slots.
- **Cassandra sink:** LWT/conditional statement when needed, without overusing on every hot write.
- **Neo4j sink:** transaction/uniqueness and version-guarded updates; test concurrent writers.
- **Search index sink:** version/CAS or per-key serialized consumer/snapshot fetch.

A Java sequence "GET revision then IF then SET" consists of **two operations without an atomic guard** and can race when two workers apply revisions 21/22 concurrently. A database condition/transaction or guaranteed per-key single-writer is required.

### 13.4. Same Revision, Different Payload

If event E21 is received a second time with the **same revision but a different payload**, it should not be treated as a valid duplicate. Possible causes:

- Producer modified the event payload after emission.
- Two writers emitted the same revision without source uniqueness.
- Schema conversion/canonicalization bug.
- Misused/reused Event ID.

The consumer should store/hash the canonical payload or verify against the source, classify **REVISION_CONFLICT**, and alert. Blindly doing "`>=` ignore" can hide serious data bugs.

### 13.5. "Exactly-Once" Must State Its Scope

If the sink mutation and event receipt are written in the **same datastore transaction** (or a suitable atomic script/conditional write), the application can guarantee **one logical event produces one effect** at that sink under specific conditions. However:

- The broker may still deliver the event multiple times.
- The CDC reader may resume and see duplicate events.
- Updates to another sink may fail.
- External side effects outside the transaction (email, HTTP payments) still require idempotency/compensation.

**Do not infer end-to-end exactly-once** merely from `XACK`, MongoDB resume tokens, Neo4j CDC cursors, or Kafka consumer transactions.

### 13.6. Checkpoints Need Versioning

A checkpoint should include:

```json
{
  "subscriptionId": "mongo-orders-to-neo4j-v2",
  "sourceCluster": "commerce-rs",
  "sourceNamespace": "commerce.orders",
  "pipelineVersion": 2,
  "positionType": "mongo-resume-token",
  "position": "opaque-serialized-token-reference",
  "updatedAt": "2026-11-29T12:00:00Z"
}
```

The example puts `position` as an illustrative reference/representation, **not a usable real BSON token**. In production, store the exact type/round-trip representation and protect access permissions. When changing watch pipelines, filters, namespaces, index versions, or source clusters, **old tokens may no longer be appropriate**; you need a migration/rebootstrap policy rather than mistakenly attaching a v1 checkpoint to v2.

## 14. Ordering, Parallelism, and Out-of-Order Conflicts

### 14.1. There Is No Global Order Across All Stores

A business command might write to:

```text
MongoDB : Product price revision 41
Redis   : cache invalidation
Neo4j   : Product-category relationship
Cassandra: audit row
```

Each store has its own commit position and clock; **there is no single absolute order** derivable from MongoDB resume tokens, Redis Stream IDs, Cassandra write timestamps, and Neo4j CDC cursors. Resolving conflicts requires a **business revision issued by the authoritative source** or an explicit state machine/causal contract.

### 14.2. Per-Aggregate Order Differs from Per-Topic/Partition Order

Suppose there are two Products:

```text
Product p-42: rev20 -> rev21 -> rev22
Product p-51: rev07 -> rev08
```

A consumer can process p-42 and p-51 **in parallel**, yet each Product must be applied in the right revision order. A Kafka broker routing the same aggregate key to one partition helps ordering, but:

- It does not guarantee aggregate events are emitted in revision order if the producer itself is out-of-order.
- It does not guarantee global order across partitions.
- During rebalances, retries, or sink rebuilds, older events can still appear.
- If the key is omitted or partitioning changes, ordering guarantees can break.

Therefore, **per-key serial processing + sink revision guard** is usually safer than either one alone.

### 14.3. Parallel Apply with Contiguous Checkpoints

Anti-pattern:

```java
events.flatMap(event ->
    sink.apply(event)
        .then(checkpoints.advance(event.position())),
    64);
```

If E104 finishes before E103, checkpointing E104 can skip E103 after a crash. A proper model when parallelism is desired:

1. Route events into **partition lanes** by aggregate key.
2. Ensure the same key enters the same lane/ordered sequence.
3. For each source partition, advance only the **largest contiguous processed offset**.
4. Lanes with independent progress can be checkpointed separately if the source API allows.
5. Measure lag and stalled keys/lanes to avoid a poison event blocking indefinitely without a DLQ policy.

**Do not use an atomic long "maxSeenToken"** in place of a contiguous acknowledged frontier when processing in parallel. Opaque MongoDB/Neo4j cursors also do not necessarily support arithmetic `max`; the connector must track emission order and checkpoint accurately.

### 14.4. Source Timestamps Are Not a Universal Solution

An event:

```text
occurredAt = 2026-11-29T10:00:00Z
```

might be generated by a skewed client clock, suffer clock skew, or share a timestamp with another event. Cassandra write timestamps also have their own conflict resolution semantics. **Do not treat event time as a strictly increasing revision** if the source does not commit to monotonicity.

If there is no strong revision:

- Fetch the latest snapshot from the source when the consumer processes.
- Use conditional/CAS/unique constraints to resolve conflicts.
- Track event IDs for dedup.
- Generate business revisions in a source transaction or use an event-sourced aggregate with explicit ordering.

### 14.5. Out-of-Order Delete vs. Upsert

```text
rev31 CREATE user-u42
rev32 UPDATE displayName
rev33 DELETE user-u42

Arrival order at Neo4j:
rev33 DELETE -> rev32 UPDATE -> rev31 CREATE
```

The expected final state is **User deleted**, not existing. If the Neo4j node was hard-deleted, the sink no longer has `revision=33` to compare against rev31; a tombstone/ledger or query to the authoritative source is needed. Another model is keeping a `deleted=true` and `revision=33` node for some time, though do not use this to delay mandatory PII deletion requirements.

### 14.6. Event Schema Evolution and Ordering

A v2 producer might change the `price` field from String to `priceMinor` Long. An old consumer that does not understand it will fail mapping or silently drop the field. Needed:

- `schemaVersion` and compatibility policy.
- Consumers understanding at least the schema versions still within replay retention.
- Rolling deployment: expand first, switch writes next, then contract.
- DLQ when a payload cannot be converted; **do not ack and lose the event**.
- Reindex/rebuild projections after mapping changes.

## 15. CDC Error Classification and Corresponding Responses

### 15.1. Common Error Categories

| Error Category | Example | Recommended Response |
|---|---|---|
| Network/transient | MongoDB/Redis/broker disconnect, Neo4j leader failover | Bounded retry with backoff/jitter; keep cursor/checkpoint |
| Cursor/history expired | MongoDB oplog no longer has token; CDC transaction history rolled over; Redis Stream trimmed | **Stop**, report continuity gap, run snapshot/reconcile |
| Permission/config | Token lacks watch permission, Redis notifications disabled, Neo4j CDC unavailable | Fix config/ACL; do not retry forever |
| Schema/deserialize | CQL mutation mapping error; JSON missing required field | DLQ + alert + schema conversion |
| Sink overload | Redis timeout, Neo4j transaction contention, Search 429 | Backpressure, idempotent retries; do not advance checkpoint |
| Domain conflict | Stale event revision, duplicate event ID, different payload hash | Resolve stale/duplicate or alert on inconsistency |
| Sink unknown outcome | Java timeout after sending write | Reconcile sink receipt/source, retry safely |
| Disk/retention pressure | Cassandra CDC raw full, broker retention nearly exhausted | Mitigate capacity, reduce lag, alert on continuity risk |
| Namespace invalidation | MongoDB drop/rename; CDC scope changed | Reconfigure watcher and evaluate bootstrap |
| Shutdown/rebalance | Consumer partition revoked while in-flight | Drain/commit contiguous progress and recover pending |

### 15.2. Exponential Backoff and Jitter

A policy:

```text
Attempt 1: reconnect/retry after transient error
Attempt 2: random delay in 0..200 ms
Attempt 3: random delay in 0..400 ms
Attempt 4: random delay in 0..800 ms
Attempt 5: random delay in 0..1600 ms

After budget: stop/alert or move to durable retry workflow.
```

Numbers are illustrative; appropriate timings depend on SLA, socket/driver timeouts, quotas, and consumer instance count. Circuit breakers and rate limiting can be added when the sink is overloaded. **Do not retry an expired resume token like a transient socket reset**, and do not endlessly retry a mapping error when the payload remains invalid.

### 15.3. Reactor `retryWhen` Needs the Right Scope

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.util.retry.Retry;

Flux<DomainEvent> supervised =
    eventSource.readFrom(checkpoint)
        .retryWhen(
            Retry.backoff(5, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(10))
                .jitter(0.5)
                .filter(this::isResumableTransientError));
```

`eventSource`/`checkpoint`/`isResumableTransientError` are example abstractions. **Problem:** `checkpoint` in the code above is the value captured before `retryWhen`; if the sink advanced the checkpoint during execution, a retry may resubscribe with the **old token**. This may be safe only if the sink is idempotent and log retention remains, yet it causes unnecessary replay and risks history expiration.

A production supervisor should **load the latest checkpoint at the start of each attempt**:

```java
Flux<DomainEvent> restarted =
    Flux.defer(() ->
        checkpointStore.load("orders")
            .flatMapMany(token -> eventSource.readFrom(token)))
    .retryWhen(retryPolicy);
```

When no checkpoint exists, the bootstrap branch must be designed **explicitly**; do not use a `switchIfEmpty(watchFromNow())` that accidentally skips existing data.

### 15.4. Apply Errors Are Not Read Errors

Do not let a sink mapping exception be caught by an outer stream-wide `retryWhen` that reconnects to MongoDB indefinitely. Distinguish:

- **Read error:** watcher/socket/token/CDC source failure.
- **Decode error:** schema compatibility/poison event.
- **Apply error:** Redis/Neo4j/Cassandra/search sink failure or conflict.
- **Checkpoint error:** sink applied but failed to save position; requires idempotent replay.

A robust worker has an **error taxonomy**, layered retry policies, a DLQ, and alerts. When DLQ-ing an event while still advancing the source checkpoint, there must be a clear contract that **the durable DLQ now owns recovery responsibility**; if writing to the DLQ fails, do not ack and lose the event.

### 15.5. Retrying Does Not Always Mean Safe

If a sink operation is:

```text
Redis INCR orderCount
Cassandra counter += 1
Neo4j CREATE (u)-[:NOTIFIED]->(p)
```

replaying an event can multiply side effects. Choose:

- Setting state via a **versioned snapshot** where possible.
- Deduplicating event IDs inside a sink transaction/atomic script.
- Unique constraints and conditional writes.
- Aggregating derived counts from a replayable ledger, not blind increments.

## 16. Retention, Lag, and Recovery Capability

### 16.1. Retention Must Exceed Unread Time Plus Catch-Up Time

A rough estimate:

\[
\text{required history window}
\;\ge\;
\text{maximum planned outage}
+\text{restore time}
+\text{catch-up time}
+\text{safety margin}.
\]

Example:

```text
Max expected outage:     6 hours
Repair/restore:          2 hours
Catch-up:                3 hours
Safety margin:           3 hours
=> History target >= 14 hours
```

This is an illustrative operational target; **it is not a default quota** of MongoDB oplog, Redis Streams, Cassandra CDC, or Neo4j transaction logs. Change rate and log size also determine the actual age of remaining data. A 100 GB oplog may hold several days at low write rates yet only a few hours during a burst.

### 16.2. Connector Rate Must Exceed Source Rate After Recovery

If the source emits 5,000 changes/s and the projector processes 4,000/s, the backlog grows by 1,000/s indefinitely at steady traffic. If the backlog is already 10 million events, processing at 5,000/s—matching the incoming rate—**will never catch up**.

Theoretical catch-up time:

\[
\text{catch-up seconds}
\approx
\frac{\text{backlog events}}{
\text{consumer sustained rate}
-\text{source event rate}
}
\]

applies only when consumer rate exceeds source rate under stable assumptions. In real systems, account for skew, partition bottlenecks, batch sizes, sink throttling, and retries. If consumer rate cannot exceed source rate, you must scale/shed load or change the architecture.

### 16.3. Watermarks and Event Time

Measure:

- **Source progress:** last source token/stream ID/offset processed.
- **Sink progress:** last revision applied/receipt committed.
- **Event age:** time from source commit/event time to consumer apply.
- **Backlog:** pending entries/lag by partition/connector.
- **History horizon:** is the token/oldest available event still behind the checkpoint?
- **Data drift:** number of wrong/missing/tombstone-mismatched records.

A "last event timestamp" metric based on client clocks is not always an accurate watermark. Use contracted source/connector progress metadata when available.

### 16.4. Prolonged Outages Can Halt Source Writes

Unlike Redis Pub/Sub which drops events without holding a backlog, a CDC pipeline retaining raw data can create storage pressure. Cassandra CDC raw fullness is a clear example; a full broker/queue or MongoDB oplog rotation can also cause outages/rebuilds.

**Runbooks must balance source availability and feed continuity.** If retention is cleared to save disk space, record a continuity gap and trigger reconciliation; do not claim all events were retained.

### 16.5. Do Not Disable CDC Without Cleaning Up Impact

When disabling a connector:

1. Determine whether source writes are still continuing.
2. Record the last checkpoint and earliest remaining history.
3. Account for consumer groups and pending entries.
4. Check outbox/broker/CDC raw disk retention.
5. Plan bootstrap/replay after re-enabling.
6. Check downtime/lag SLAs and product behavior.

Do not delete `cdc_raw`, stream keys, broker topics, or checkpoints to "clear an error" without a complete recovery plan.

## 17. Designing Sync by Destination Data Type

### 17.1. Redis Cache: Invalidate Is Usually Safer Than Copying State

Suppose the authoritative Product lives in MongoDB while Redis holds a cache:

```text
MongoDB Product revision 41: price=1199000
MongoDB Product revision 42: price=1099000
```

If two events arrive out of order and the consumer runs `SET cachedProduct = event.fullDocument` without a version guard, the cache can revert to revision 41. A simpler option:

```text
CDC ProductChanged -> DEL redis product:{tenant}:{productId}
Next API read       -> load latest Product from MongoDB -> SET cache with TTL
```

**Invalidate can be safer than updating the cache with an old event snapshot**, yet it also has a race:

```text
T1  Reader cache miss, starts reading MongoDB rev41.
T2  Source updates rev42 -> CDC invalidates Redis.
T3  Reader T1 finishes late, SETs cache rev41.
```

To handle this, store the revision with the cache and conditionally SET only if newer, use versioned cache keys, or apply a read-through policy with short TTL/revalidation. A duplicate `DEL` command is usually idempotent on key state, though if there are other side effects you still need dedup.

### 17.2. Neo4j Graph: Updates with Business Identity

A Product changes category from `keyboards` to `accessories`:

```text
CDC rev21: categoryId=accessories
-> MATCH Product by (tenantId,productId)
-> remove old category relation for that Product
-> MERGE new category relation
-> SET projectionRevision=21
```

If Java runs `MATCH old edge → DELETE → MERGE new edge` in **multiple independent requests outside a Neo4j transaction**, a consumer crash can leave the graph missing a relationship. A graph-local transaction can protect the unit of work **within Neo4j**, but does not protect the source MongoDB commit. Source revision/conditional guards and uniqueness constraints are still required for duplicate/out-of-order delivery.

Do not use Neo4j internal element IDs as cross-store keys without a stability contract. Use business IDs, and optionally operation IDs for per-event deduplication.

### 17.3. Cassandra Audit Timeline: Append with Event ID

An audit table:

```cql
CREATE TABLE audit_by_order (
    tenant_id text,
    order_id text,
    event_time timeuuid,
    event_id text,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, order_id), event_time)
);
```

If the consumer generates a **new `event_time=timeuuid()` on every retry**, one event can appear as two rows with different clustering keys. For idempotency:

- The event must carry a **stable event ID and stable clustering key** assigned when the source creates the event; a pre-assigned timeuuid preserved with the event can be used.
- For unique event IDs independent of timeuuid, a properly scoped receipt table/LWT may be required.
- Do not rely on repeated `INSERT`s across a changing row key and conclude there are no duplicates.

The audit store can retain events durably, yet **CQL record ordering by clustering key** does not prove actual business causal order if keys were generated from skewed clocks or concurrent producers.

### 17.4. Search Index: Full Snapshot + Revision Guard

A Java projector receives ProductChanged and writes to Elasticsearch/OpenSearch:

```text
Source Product revision 41 -> sink _id=t-7:p-42, _source.revision=41
Source Product revision 42 -> sink _id=t-7:p-42, _source.revision=42
Late source revision 41   -> must NOT overwrite revision 42
```

Use:

- Stable document ID derived from the business key.
- Full snapshot on index/replace.
- External versioning/CAS or per-key serialized consumer per engine/version.
- Delete tombstones/ledger to prevent resurrection.
- Backfill+catch-up when mappings/analyzers change.

A search write ACK also **does not mean the document is immediately search-visible** due to near-real-time refresh. Sync lag metrics must distinguish source commit, sink write ACK, and search visibility.

### 17.5. Why Not Use CDC as a Synchronous RPC?

If an HTTP API does:

```text
POST /orders -> MongoDB commit -> wait Neo4j CDC -> wait Redis invalidation
             -> wait Cassandra audit -> return 200
```

then latency/availability depends on the entire pipeline; one slow projection can fail the request even though the authoritative write succeeded. If the business allows eventual consistency, return a receipt/source state after the source commit and expose projection lag/status separately.

If downstream confirmation is truly required before displaying a critical feature, design an explicit **workflow state machine** and transparent deadline; do not attach a vague blocking await to every CDC path.

## 18. Security, Access Control, and Privacy of Change Feeds

### 18.1. CDC Readers Often Have Broad Data Visibility

A consumer granted permission to watch an entire database or transaction history can read updates/delete metadata and, when pre/post images are configured, personal data that normal APIs do not expose to users.

Principles:

1. **Least privilege:** grant read access only to the exact collections/databases/streams/CDC procedures needed.
2. **Separate credentials:** CDC readers must not hold privileges to drop databases, edit roles, or reconfigure clusters.
3. **TLS/authentication:** enable TLS, verify certificates, and manage secrets via a vault/identity system.
4. **Tenant boundaries:** enforce authenticated tenant filters inside the projector, not only in the dashboard/UI.
5. **Data minimization:** do not push full before/after images to every sink if only an ID is needed to invalidate.
6. **Audit:** log who enabled CDC, read/replayed logs, and accessed DLQs.
7. **Retention:** define age limits for CDC raw, streams, outbox, Kafka topics, DLQs, and backups per policy.

### 18.2. Redaction and Logs

Anti-pattern:

```java
log.error("Change event failed: {}", changeStreamEvent);
```

A raw event may contain usernames, addresses, emails, tokens, or pre-deletion fields. Instead log:

```text
source=mongo-orders
operation=UPDATE
namespace=commerce.orders
eventType=ORDER_STATUS_CHANGED
aggregateKeyHash=...
errorClass=SCHEMA_MISMATCH
checkpointId=...
```

Do not log raw `resumeToken`s if tokens are considered sensitive data under policy; if needed for debugging, store a reference/hash and restrict real token access to authorized accounts. Do not put user IDs or event IDs into metric labels due to unbounded cardinality.

### 18.3. Hard Delete and CDC Retention

Deleting a document at the source does not automatically delete its copies:

```text
MongoDB current state
  -> CDC history / pre-images
  -> broker topic / outbox
  -> Redis cache
  -> Neo4j projection
  -> Cassandra audit
  -> Search index
  -> backups / logs / DLQ
```

A privacy deletion workflow must address **purpose, retention period, audit/legal hold exceptions, recoverability, and access control**. Do not simply send a Delete event to Redis and declare the user deleted across the entire system.

Some audit events may need to be retained by regulation, while payloads may require pseudonymization/redaction; that is a policy decision, not something automatically provided by a CDC API.

### 18.4. CDC Is Not Authorization by Itself

If an event arrives:

```json
{
  "tenantId": "t-7",
  "aggregateId": "o-42",
  "operation": "UPSERT"
}
```

you cannot conclude a consumer is authorized to write into another tenant merely because the event contains `tenantId`. You must verify the event originates from a **trusted source/connector**, prevent spoofing at the broker, verify event schema/signatures when needed, and ensure sink write queries are always scoped by tenant/business identity.

### 18.5. Encryption and Retention Also Depend on Backups

Removing a CDC entry from a stream or receiving `XACK` does not mean the raw event has disappeared from backups/snapshots/object storage. Retention workflows must define metadata and actual retention for each layer. If storing outbox events in MongoDB and TTL-ing them after 7 days, TTL also has deletion lag; do not use TTL as a second-accurate deletion guarantee.

## 19. Observability: Measuring "How Synchronized We Are" with Evidence

### 19.1. Minimum Dashboard

| Group | Metrics / Questions |
|---|---|
| Source writes | Change events/s by namespace and operation |
| Source history | Oldest replayable position/retention horizon |
| Consumer | Connect/reconnect count, active subscriptions, poll failures |
| Progress | Received source offset/token vs **applied** checkpoint |
| Lag | Event age, processing lag, end-to-end source→sink latency |
| Backpressure | In-flight records, per-partition queue, sink concurrency |
| Redis Streams | Group lag when supported, PEL size/age, claims, oldest pending |
| Cassandra CDC | `cdc_raw` disk usage, agent lag, connector errors |
| Neo4j CDC | Cursor age/history availability, query latency, transaction log retention |
| MongoDB Change Streams | Oplog window, resume failures, cursor liveness |
| Sink | Apply errors, duplicate receipts, revision conflicts, p95/p99 |
| Reconciliation | Missing/stale/deleted mismatch count, repair throughput |
| DLQ | Records, oldest age, schema errors, reprocess outcomes |

Do not infer CDC latency from **consumer processing time** alone. If an event sat in the broker for 5 hours, Java may process each event in 5 ms while the projection is still 5 hours behind. Track **event age at apply time**, source commit timestamps/offsets, and backlogs.

### 19.2. Distinct Progress States

An operational state machine:

```text
CAPTURED  -> CHANGE_EXPORTED -> DELIVERED
                                   |
                                   v
                               APPLYING
                                   |
                    +--------------+--------------+
                    |                             |
                    v                             v
                 APPLIED                       FAILED/UNKNOWN
                    |                             |
                    v                             v
               CHECKPOINTED                 RETRY / RECONCILE
```

If the broker receives an ack before sink apply, the `DELIVERED` state **cannot be reported as data synchronized**. Source `CAPTURED` likewise does not mean the change has been used by the destination.

### 19.3. SLOs and Alarms

Example business-aligned service SLOs:

```text
99% Product updates:
  source commit -> search-visible within 15 seconds.

99.9% Redis invalidations:
  source commit -> invalidate applied within 5 seconds.

No acknowledged Order event:
  may be silently dropped; every unresolved event must be in
  pending retry, DLQ, or reconciliation workflow.
```

These numbers are examples, **not default SLAs of the databases**. For non-critical read models, longer windows may be chosen; for permissions/pricing/payments, source-of-truth reads/authorization need stronger mechanisms than relying on projection lag alone.

### 19.4. Runbook When Consumer Lag Increases

1. Verify whether the **source event rate** increased.
2. Check sink errors/latency and quotas, locks, hot partitions/graph supernodes.
3. Measure queue lag per Kafka partition/Redis group/connector.
4. Check in-flight request counts and retry storms.
5. Compare the retention horizon against the oldest checkpoint.
6. Increase throughput **in the right place**: batching, concurrency, partition keys, sink capacity.
7. Do not raise concurrency in a way that breaks per-key ordering/checkpoints.
8. Alert before history rolls over.
9. If a gap has already occurred, stop the affected pipeline and switch to reconciliation.
10. After recovery, compare revisions/counts/tombstones against the source before declaring sync restored.

### 19.5. Runbook When a Token Can No Longer Resume

```text
Symptom: MongoDB resume error / Neo4j CDC cursor invalid /
         Redis Stream entry trimmed / Cassandra CDC history missing.
```

Do not:

```text
catch (Exception e) {
    checkpoint = null;
    watchFromNow(); // Skips all lost changes.
}
```

Instead:

1. Record source/namespace/last durable checkpoint and timestamp.
2. Confirm a gap/history loss rather than a mere transient network error.
3. Block advertising "fully synchronized" status.
4. Initialize a new target or reconcile all potentially affected entities.
5. Capture the change stream from a valid point **before** the snapshot.
6. Rebuild/catch-up/check versions/tombstones.
7. Switch traffic to the verified projection and file an incident report.

### 19.6. Runbook When Duplicates Increment a Counter

1. Locate the event ID and attempts in the broker/CDC reader.
2. Check whether the sink `INCR`/counter update has a receipt.
3. Compare logical event count in the source against the materialized aggregate.
4. Rebuild the count from a durable event ledger if miscounted and data exists.
5. Add an idempotency guard inside the sink with appropriate atomicity.
6. Test crashing after apply but before ack/checkpoint.

Do not "fix" it by disabling retries for all events: that merely trades a duplicate bug for an **event loss** bug.

## 20. Testing CDC: Functionality, Failures, Ordering, and Continuity

### 20.1. Per-Datastore Matrix

| Scenario | Environment | Minimum Assertion |
|---|---|---|
| MongoDB insert/update/delete | Test replica set with Change Streams | Event types, documentKey, token present |
| MongoDB transaction commit | Supported transaction | Committed mutations appear per semantics |
| MongoDB transaction rollback | Inject failure before commit | No spurious committed change event emitted |
| MongoDB `UPDATE_LOOKUP` race | Update rev21 then rev22 rapidly | Do not treat fullDocument rev22 as snapshot rev21 |
| MongoDB resume after restart | Persist BSON resume token | No changes skipped while in history |
| MongoDB oplog retention expired | Controlled history gap test | Consumer fails/rebuilds; does not silently watch-from-now |
| MongoDB collection drop/rename | Invalidate watch | Does not retry same token forever |
| Redis Pub/Sub disconnected | Disconnect subscriber between two PUBLISHes | No backlog replay for missed message |
| Redis expired key notification | Enable notifications, wait for key expiry | Notification not guaranteed at exact TTL deadline |
| Redis Streams consumer group | XREADGROUP + XACK | Entry not acked before sink commit |
| Redis Streams process crash | Crash after sink apply before XACK | Pending/reclaim and idempotent sink |
| Redis Streams trimmed pending entry | XTRIM/retention in test | Missing payload detected; not assumed processed |
| Cassandra CDC enabled table | Cassandra + compatible agent/connector | Mutation appears in feed after committed write |
| Cassandra CDC raw pressure | Controlled staging disk/lag | Alerts/source write availability per config |
| Cassandra replica duplication | Multi-node connector | Does not multiply one business event into multiple effects |
| Cassandra TTL/tombstone | Write with TTL/delete | Do not assume expiration is a timed business event |
| Neo4j graph transaction commit | Neo4j CDC enabled test | Change event and business IDs correct |
| Neo4j graph transaction rollback | Inject error before commit | No committed graph event emitted on rollback |
| Neo4j invalid/expired CDC cursor | History retention test | Gap handling/rebuild present |
| Neo4j relationship delete | Pre-existing relationship | Sink projection updates properly, not just node changes |

Not every test in this table can run on a simple Docker image. You need the right **server edition/version/cluster topology and feature flags** (especially for Neo4j CDC, MongoDB transactions, and Cassandra CDC). If a feature is unsupported in the test environment, document the coverage gap; do not use mocks to claim native guarantees are verified.

### 20.2. Fault Injection Matrix Across Commit/Checkpoint Order

| Fault Point | Potential Consequence | Expected Recovery |
|---|---|---|
| Before source database commit | No source change | No business event emitted |
| After source commit, before outbox relay | Outbox exists unpublished | Relay re-reads event |
| After broker publish, before relay marks sent | Duplicate publish after restart | Consumer dedups by event ID |
| After CDC read, before sink write | Event not yet applied | Replay |
| During sink write timeout | Unknown outcome | Query receipt/revision, retry safely |
| After sink commit, before ACK/checkpoint | Effect exists, not checkpointed | Replay; effect must be idempotent |
| After checkpoint | Event applied per pipeline | Resume next |
| After log retention expiry | Event segment gone | Rebuild/reconcile; never silently skip |
| During snapshot backfill | Race between snapshot and CDC | Version guard, catch-up |
| During alias/index switch | Writers/readers split | Cutover procedure and revision checks |
| During consumer rebalance | In-flight acks/ownership change | Contiguous per-partition checkpoint, idempotency |
| During ungraceful shutdown | Streams close abruptly | Durable retry/receipt and resume |

### 20.3. Out-of-Order Event Test

Create three events:

```json
[
  {"eventId":"e20","aggregateId":"o-42","revision":20,"status":"CREATED"},
  {"eventId":"e21","aggregateId":"o-42","revision":21,"status":"PAID"},
  {"eventId":"e22","aggregateId":"o-42","revision":22,"operation":"DELETE"}
]
```

Send to the projector in the orders:

```text
20, 21, 22     -> deleted
22, 20, 21     -> deleted
21, 21, 20, 22 -> deleted
20, 22, 21     -> deleted
```

Assert the **final authoritative projection state**, not just the `onNext` count. With hard deletes, a durable tombstone/revision ledger is needed so stale events do not cause resurrection.

### 20.4. Unit Testing Checkpoint Ordering with a Fake Sink

Self-contained example abstractions, not tied to a driver:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertEquals;

record Change(String id, String token) {}

class CheckpointOrderTest {
    @Test
    void savesTokenOnlyAfterApply() {
        List<String> trace = new ArrayList<>();
        Flux<Change> feed = Flux.just(
            new Change("e-1", "t-1"),
            new Change("e-2", "t-2"));

        Flux<String> result = feed.concatMap(event ->
            Mono.fromRunnable(() -> trace.add("apply:" + event.id()))
                .then(Mono.fromRunnable(() ->
                    trace.add("checkpoint:" + event.token())))
                .thenReturn(event.id()));

        StepVerifier.create(result)
            .expectNext("e-1", "e-2")
            .verifyComplete();

        assertEquals(List.of(
            "apply:e-1",
            "checkpoint:t-1",
            "apply:e-2",
            "checkpoint:t-2"
        ), trace);
    }
}
```

This is a **unit test of operator ordering**; it does not prove the real sink committed or that checkpoint persistence is atomic. Integration tests against the actual database with fault injection at the apply/ack boundary are needed.

### 20.5. Testing "Checkpoint Jumping Over a Gap" Under High Parallelism

Create fake events E1, E2, E3; sink E2 blocks while E3 completes:

```text
E1 complete
E2 starts but hangs
E3 completes
Crash before E2 completes
```

If the checkpoint moved to E3, the test must **fail** because E2 was skipped. With a per-partition acknowledged frontier, the checkpoint must stay at E1 until E2 finishes or has a durable alternate recovery path. Only after E2 retries and succeeds may it advance.

### 20.6. Testing Bootstrap with a Concurrent Delete Race

1. Initialize a new empty index/search target.
2. Lock in the capture point before backfill.
3. Scan Product p-42 revision=10.
4. During scan, source deletes p-42 revision=11.
5. Apply the delete/tombstone event before the snapshot writer finishes.
6. Snapshot writer attempts to write revision=10.
7. Assert the final target remains **deleted=revision11**, not resurrected.
8. Restart the consumer, replay duplicate events, and assert the result does not change.

### 20.7. Retention Tests Must Measure Real Time and Load

Do not configure 60-second broker retention and conclude the log is "sufficient" because your test finished in 10 seconds. Measure:

- Sustained peak writes/s and average event bytes.
- Actual retention window of oplog/commitlog/stream/trx log.
- Consumer restore time after a crash.
- Backfill+catch-up duration.
- Headroom if a sink is throttled.

For tests inducing full history loss, do not run them on production or run dangerous cluster log deletions. Use isolated staging configured with short windows, clear authorization, and defined goals.

### 20.8. Testing Domain Invariants

An `ORDER_PAID` event should result in only:

```text
One authoritative Order revision
At most one payment effect for that logical operation
At most one audit record by eventId
Graph projection reflects newest revision
Redis cache not older than chosen consistency policy
CDC checkpoint never skips unapplied event
```

Transport may deliver an event multiple times; **what must be verified is the final effect and recoverability**, not "the consumer callback was invoked exactly once".

## 21. Common Mistakes When Reading Change Feeds

| Misconception | Consequence | Fix |
|---|---|---|
| Redis Pub/Sub has a backlog like a broker | Offline subscribers cannot replay | Use Redis Streams or durable outbox/broker |
| Keyspace notifications store every SET/DEL | Lost events, no full payload | Use only as hints with fallback/reconcile |
| Redis Streams auto-writes when MongoDB changes | No XADD occurs without a producer | Write a contracted relay/connector |
| XACK deletes an event from a Redis Stream | Confuses PEL with stream storage | Manage trimming/retention separately |
| XREADGROUP auto-redelivers all pending on restart | Pending entries need proper recovery/claim | XPENDING/XAUTOCLAIM, sink idempotency |
| MongoDB oplog is an infinite event log | Resume token expires | Monitor history, snapshot/reconcile |
| updateLookup is an exact post-image at update time T | Can return state after a newer update | Pre/post images when supported or outbox snapshot |
| Neo4j triggers always equal native durable CDC | Different commit/replay semantics | Check edition/version/CDC features |
| Cassandra `cdc=true` automatically produces business events in Java | Needs connector, schema conversion, broker | Design pipeline and monitor CDC raw |
| Cassandra TTL always creates a CDC event at exact expiry | No general guarantee | Separate scheduler/domain event when needed |
| Resume token is a business revision | Opaque token, valid only in one scope | Generate monotonically increasing revision at source |
| Kafka offset creates global order | Offset is per-partition | Per-key ordering and revision guard |
| Later-arriving event is definitely newer | Late events can be older | Compare source revision, not arrival time |
| Same event ID with different payload is a valid duplicate | Hides data conflicts | Hash payload, conflict alert, and reconcile |
| Once deleted, old events cannot resurrect it | Blind upsert recreates it | Tombstone/ledger and version guard |
| `flatMap(64)` then checkpointing per result is safe | Fast events jump ahead of unapplied ones | Contiguous acknowledged frontier |
| MongoDB save then Redis PUBLISH is one transaction | Crashes cause lost/phantom events | Transactional outbox |
| Message delivered means sink committed | Wrong checkpoints | Ack after confirmed apply |
| Checkpoint before sink to avoid duplicates | Can lose events | Apply first, checkpoint after, dedup |
| Sink apply and checkpoint in two stores are atomic | Crash between steps causes replay | Idempotent sink, receipt/CAS |
| Retry invalid 400 payload forever | Poison event blocks stream | DLQ, fix schema, controlled replay |
| On expired token, watch from now | Silently skips event history | Stop and rebuild/reconcile |
| Source CDC needs no storage monitoring | Disk pressure and history rollover | Capacity, lag, retention alarms |
| Use Redis INCR per event and retry freely | Count incremented multiple times | Event ledger/atomic idempotency |
| All projections must update before HTTP 200 | Poor availability, very slow requests | Source commit receipt + async projection SLO |

### 21.1. Choosing a Mechanism by Requirement

| Requirement | Suitable Approach | Avoid Choosing |
|---|---|---|
| MongoDB Product → search index | Change Streams/outbox + version guard | Redis key expiration events |
| Emit OrderPaid event with business context | Transactional outbox/domain event | Raw field update when semantics are insufficient |
| Best-effort cache invalidation | Pub/Sub or durable message depending on SLA | Pub/Sub if no event may ever be lost |
| Redis-native work queue with replay | Redis Streams + consumer group/PEL | Keyspace notifications |
| Cassandra → analytics/audit | CDC agent/connector + broker/schema | Unbounded full-table Poll Scans |
| Graph changes sourced in Neo4j | Version-appropriate Neo4j CDC or graph outbox | Before-commit trigger sending external side effects |
| Multi-store privacy deletion | Explicit workflow + reconciliation | TTL/key expiration notifications alone |
| Rebuild read model spanning years | Authoritative snapshot/event store + catch-up | Short oplog history |
| Current payments/access permissions | Authoritative source + authorization | Eventual projection as sole guard |

### 21.2. Architectural Trade-offs

**Native Change Streams** can be simple for projections that only need to reflect state, whereas **outbox** makes business intent, operation identity, and transaction boundaries clearer. **Redis Streams** is useful for replayable work queues, yet calling XADD **after** a MongoDB commit is still a dual-write. **Cassandra CDC** captures mutations from multiple write paths, at the cost of operating agents, retention, and handling replica/schema semantics. **Neo4j CDC** fits when the graph itself is the authoritative source; if the graph is merely a projection from MongoDB, feeding graph CDC back into MongoDB can create a loop.

## 22. Practical Exercises

### Exercise 1 — Distinguishing Source CDC and Durable Brokers

For MongoDB, Redis, Cassandra, and Neo4j:

1. List the underlying change source: oplog, keyspace notifications, XADD Stream, CDC commitlog, graph transaction changes.
2. Note which mechanism offers durable replay within a **retention window** and which loses events when subscribers are offline.
3. Identify the cursor/token/offset/ack API per store.
4. State **within what scope** ordering is guaranteed, without assuming global total order.
5. Explain how a consumer recovers after being disconnected for 24 hours.
6. Point out when snapshot/rebuild is mandatory.

**Output:** a table with at least six columns: source, durability, cursor, ordering, retention, failure recovery.

### Exercise 2 — MongoDB Change Stream Java Consumer

A MongoDB replica set holds the `commerce.orders` collection:

1. Use reactive driver `collection.watch()` to read insert/update/replace/delete.
2. Log necessary metadata without logging raw customer PII.
3. Save the BSON resume token **after** the sink processes the event.
4. Restart from the token and prove no events are missed while in the valid oplog.
5. Test `FullDocument.UPDATE_LOOKUP` with rapid rev21 then rev22 updates; explain why a newer state may be observed.
6. Trigger collection drop/rename to observe invalidation/namespace lifecycle.
7. Simulate a token too old for history; design the rebuild.

### Exercise 3 — Checkpointing Under Parallel Processing

Given E40, E41, E42, where E41 takes 10 seconds and E42 finishes in one second:

1. Write the anti-pattern `flatMap(event -> apply.then(saveToken))`.
2. Prove advancing the checkpoint to E42 will lose E41 on a crash.
3. Fix it with `concatMap` and evaluate throughput.
4. Design a **contiguous acknowledged frontier** when processing in parallel per partition.
5. Write a test `E41 hangs, E42 completes`.
6. Explain why arithmetic `max()` cannot be used on opaque resume tokens.

### Exercise 4 — Redis Pub/Sub and Redis Streams

1. Use Pub/Sub to publish ProductChanged notifications, disconnect the subscriber during publishing, and verify message loss.
2. Create Redis Stream `product:events` and `XADD` business events with stable IDs.
3. Create one group from `0` and another from `$`; explain the difference.
4. `XREADGROUP`, apply to sink, and `XACK` after confirmed success.
5. Crash after sink apply before XACK, reclaim pending, and verify idempotency.
6. Trim the stream before replaying a pending entry; describe the continuity gap.
7. Explain why a SET in MongoDB **does not automatically write XADD** in Redis.

### Exercise 5 — Redis Keyspace Notifications and TTL

1. Enable the appropriate notification flags on a test Redis instance.
2. Write a session key with a TTL and measure when the expired notification arrives.
3. Verify the event does not automatically contain the entire session payload.
4. Disconnect the subscriber and try to replay events missed while offline.
5. Why does an expired cache key not mean a Product/Order was deleted in the authoritative store?
6. Design session authorization based on authoritative expiresAt/revocation instead of waiting for notifications.

### Exercise 6 — Cassandra CDC Pipeline

1. Enable CDC on a Cassandra table with a primary key fitting the use case.
2. Choose a connector/agent and identify where CDC raw logs, checkpoints, and broker topics are stored.
3. Test insert/update/delete; analyze how the emitted payload differs from a business event.
4. Handle duplicates from replicas/connector per contract.
5. Test TTL/tombstones and explain why expiry does not automatically emit a punctual event.
6. Simulate connector lag to evaluate CDC raw disk pressure and source write availability.
7. Make the Java consumer ack only after sink success; check broker offsets on rebalance.
8. Migrate the consumer when the CQL schema adds a column.

### Exercise 7 — Neo4j CDC Graph Changes

Given the graph:

```cypher
(:User {uid:'u-42'})-[:PLACED]->(:Order {orderId:'o-42'})
```

1. Check whether the test Neo4j edition/version supports CDC.
2. Create/modify properties/delete relationships inside transactions.
3. Read the change cursor using the API supported by the deployment.
4. Roll back a transaction and verify no corresponding committed event is emitted.
5. Map nodes/relationships by business IDs, not just element IDs.
6. Persist the cursor and restart the projector.
7. Simulate history expiry and design graph snapshot + catch-up.
8. Compare native CDC with APOC triggers/transaction event handlers regarding commit, durability, and replay.

### Exercise 8 — Transactional Outbox in MongoDB

An Order command must write:

```text
orders:
    orderId, tenantId, status, revision
outbox:
    eventId, tenantId, aggregateId, revision, eventType, payload
```

1. Write Order and Outbox in the **same valid MongoDB transaction**.
2. Intentionally fail the Outbox insert and verify Order rolls back.
3. Watch the outbox collection with a Change Stream.
4. Relay to Kafka/Redis Stream and checkpoint only after broker confirmation.
5. Crash the relay after publish ACK before marking sent, and observe duplicates.
6. Design consumer receipts with unique eventId and revision guard.
7. When the oplog no longer has the token, poll/reconcile pending outbox entries instead of watching from now.

### Exercise 9 — Bootstrap Snapshot + CDC Catch-Up

MongoDB has two million Products and needs search index v2 created:

1. Establish capture point T0 per the CDC contract before starting the snapshot.
2. Backfill in batches with document ID and source revision.
3. Right as the snapshot reads p-42 rev10, the source deletes p-42 rev11.
4. Prove a blind snapshot write after Delete resurrects the Product.
5. Add tombstone/revision guard so the final result remains rev11 deleted.
6. Replay source changes from T0 and checkpoint by source position.
7. If history expires before catch-up finishes, how do you handle the continuity gap?
8. Validate by revision/count/hash/tombstones before switching the alias.

### Exercise 10 — Syncing Four Stores from One Authoritative Source

Architecture:

```text
MongoDB  → Order authoritative
Redis    → Order summary cache
Cassandra → audit timeline
Neo4j    → User-Order graph
Search   → keyword/filter projection
```

1. Choose the MongoDB transaction boundary and define the outbox.
2. Design eventId, tenantId, aggregateId, aggregateRevision, schemaVersion.
3. Use Redis invalidation with a policy avoiding stale-cache races.
4. Use Neo4j MERGE relationships with uniqueness and revision guards.
5. Use Cassandra deterministic audit event keys, without generating a new timeuuid per retry.
6. Use search external version/CAS or per-key ordering to prevent stale overwrites.
7. Design replay/DLQ, checkpoints, lag SLO, and reconciliation.
8. When MongoDB commits during a Neo4j outage, what should the HTTP response reflect?

### Exercise 11 — Same Event ID, Different Payload

```json
[
  {"eventId":"e42","aggregateId":"p-42","revision":42,"priceMinor":1199000},
  {"eventId":"e42","aggregateId":"p-42","revision":42,"priceMinor":1299000}
]
```

1. Why can't both simply be accepted as normal duplicates?
2. Design a canonical payload hash/fingerprint and tenant-scoped event identity.
3. When the same revision has a different payload, choose the error type and alert.
4. Reconcile against the authoritative source revision=42.
5. Write a sink receipt conflict test.
6. Test different schemaVersions with semantically equivalent payloads and define canonicalization rules.

### Exercise 12 — Retention and Backlog Analysis

Suppose:

```text
Source rate:      5,000 events/s
Sink capacity:    4,000 events/s
Outage duration:  6 hours
Log retention:    about 8 hours under normal traffic
```

1. Calculate how many events the source emits in 6 hours.
2. Explain why a 4,000/s consumer **cannot** catch up to a 5,000/s source.
3. If traffic triples and retention is byte-limited, how can the time window change?
4. Design an alert comparing checkpoint age vs. oldest replayable position.
5. Propose scaling/sharding/batching so sink rate exceeds source rate with headroom.
6. When the token expires, outline the rebuild runbook and criteria to declare sync restored.

### Exercise 13 — Choosing Technology by Reliability Requirement

A team proposes using Redis Pub/Sub to emit financial transaction events that must never be lost.

1. Write a risk assessment when subscribers disconnect.
2. Propose a MongoDB outbox/authoritative ledger or suitable durable mechanism.
3. Distinguish *at-least-once delivery* from *exactly-once business effect*.
4. Design event receipts and duplicate handling.
5. Simulate a crash after payment commit before event ack.
6. State the remaining limitations even when using Kafka transactions or Redis Streams.

## 23. Self-Check Questions

1. How does CDC differ from full-table polling and from a business domain event?
2. Why must we distinguish source write durability, event history durability, and sink commit durability?
3. Does Redis Pub/Sub provide durable replay for offline subscribers?
4. Are Redis keyspace notifications guaranteed to fire at the exact moment a key's TTL expires?
5. How do Redis Streams differ from Pub/Sub in retention, consumer groups, and acknowledgment?
6. Does a `SET key value` command automatically create an entry in a Redis Stream?
7. Does `XACK` delete a stream entry or only update the consumer group's pending state?
8. When a consumer crashes before XACK, what are `XPENDING`/`XAUTOCLAIM` used for?
9. When a stream is trimmed, can pending metadata remain while the payload is lost?
10. Which deployment/topology types do MongoDB Change Streams require?
11. In what cases does MongoDB `resumeAfter` differ from `startAfter`/`startAtOperationTime`?
12. Why must the token in `ChangeStreamDocument.getResumeToken()` be preserved in its exact BSON type?
13. Can `fullDocument=updateLookup` return a newer state than the update event?
14. Are MongoDB pre-/post-images enabled automatically on every collection?
15. Must a MongoDB transaction writing three documents always appear as a single CDC event?
16. When a MongoDB collection drop or rename invalidates a stream, how must it be handled?
17. Which storage component does Cassandra CDC rely on, and why is a connector needed?
18. When Cassandra CDC raw storage fills up, what can happen to source writes?
19. Does Cassandra TTL expiration necessarily generate a punctual "Expired" business event?
20. Is a Cassandra CQL timestamp a monotonically increasing business revision in all cases?
21. How does Neo4j CDC differ from transaction event handlers/APOC triggers?
22. Does a graph relationship change carry enough information to conclude an OrderPaid business event?
23. Why should Neo4j internal element IDs not be used as durable cross-store keys?
24. Why can't cursors/offsets from two datastores be compared directly to establish a global order?
25. Why does checkpointing after sink apply lead to the possibility of duplicate replay?
26. If you checkpoint **before** apply and the process crashes, what happens?
27. Why can parallel `flatMap` followed by saving tokens in completion order lose events?
28. Through what mechanism can an old-revision event arriving after a delete resurrect a projection?
29. Does merely storing revision in the payload without conditional writes protect against lost updates?
30. Why should same event ID + same revision with a different payload be treated as a conflict?
31. When is transactional outbox more useful than native change streams?
32. Does an outbox relay automatically guarantee publishing only once?
33. Why must you capture first and backfill afterward when initializing a projection for existing source data?
34. When a snapshot writer and CDC consumer write concurrently, what condition prevents stale overwrites?
35. Why must log retention exceed downtime **plus** restore/catch-up?
36. Can a consumer rate equal to the source rate reduce an accumulated backlog?
37. If a resume token has expired due to oplog rollover, will retrying that token forever recover events?
38. What is the difference between "event delivered", "sink applied", and "checkpointed"?
39. If a Redis cache key expires, can you infer the Product in MongoDB was deleted?
40. Why can't a Kafka offset commit form a single transaction with a Neo4j sink?
41. When should cache invalidation be preferred over copying a full snapshot from an event?
42. What private data can leak through pre/post images, DLQs, and logs?
43. In a multi-tenant CDC consumer, where must filters/authorization be checked?
44. Does a test asserting `onNextCount(1)` prove an exactly-once effect at the sink?
45. What evidence is required before declaring a projection fully rebuilt/caught up?

## 24. Implementation Checklist and Conclusion

### 24.1. Source-to-Destination Design Flow

```mermaid
flowchart TD
    A[Choose authoritative source and business invariants] --> B[Choose CDC/outbox mechanism]
    B --> C[Define event identity + revision + schema]
    C --> D[Define source cursor and retention]
    D --> E[Snapshot/bootstrap if target lacks data]
    E --> F[Java reader + bounded concurrency]
    F --> G[Idempotent sink + conditional version guard]
    G --> H[Ack/checkpoint after confirmed apply]
    H --> I[Error retry + DLQ + history gap policy]
    I --> J[Reconciliation + monitoring + failure tests]
    J --> K[Production rollout + SLO/runbook]
```

### 24.2. Event Source Checklist

| Question | Required Evidence |
|---|---|
| Which datastore is authoritative? | Ownership contract and business invariants |
| CDC or outbox? | Rationale and commit/replay scope |
| Do events come from committed changes? | Transaction commit/rollback tests |
| Is the event a mutation or a business fact? | Clear schema and eventType semantics |
| Are there stable event IDs and business IDs? | Contract, uniqueness/dedup tests |
| Is there a per-aggregate source revision? | Concurrency/ordering tests |
| What scope does the position/token belong to? | Namespace/stream/partition/DB metadata |
| How long is history retained? | Retention metrics and oldest replayable position |
| What if the consumer is offline for long? | Replay/resume and rebuild runbook |
| How is snapshot bootstrap organized? | T0, backfill, catch-up, reconciliation |
| Do deletes have tombstones/revisions? | Late-event resurrection tests |
| Do schema changes have a compatibility policy? | Versioned events and backfill tests |

### 24.3. Consumer and Sink Checklist

| Question | Required Evidence |
|---|---|
| Can the reader resume after a crash? | Persisted token/offset, restart integration test |
| Is checkpoint saved after sink commit? | Apply→ack fault injection |
| Does parallelization jump checkpoints? | Contiguous ack frontier test |
| Does the sink have idempotent effects? | Replaying the same event ID multiple times |
| Is there a real version guard in the DB? | Concurrent stale/new update test |
| How is same revision + different payload handled? | Conflict policy/metrics |
| How are unknown outcomes resolved? | Lost ACK/timeout injection |
| Do non-retryable schema/auth errors go to DLQ? | Poison event test |
| Is the DLQ durable and PII-protected? | Retention/ACL/encryption policy |
| Is sink overload backpressured? | Bounded queues, concurrency, latency |
| Are there source→sink lag metrics? | Dashboard + SLO |
| On lost history, does it stop and rebuild? | Token expiry test |
| During rebuild, are deletes missed? | Snapshot/CDC race test |
| Is multi-tenant data isolated? | Identity/filter/auth tests |

### 24.4. One-Sentence Summary per Mechanism

| Mechanism | Key Takeaway |
|---|---|
| **MongoDB Change Streams** | Reads committed document changes via stream/oplog history; use scoped resume tokens and guard against history expiry and updateLookup races |
| **Redis Pub/Sub** | Ephemeral notifications; offline subscribers lose events with no durable replay |
| **Redis keyspace notifications** | Hints about operations/key expiry, not business CDC with snapshots or history |
| **Redis Streams** | Producer-written XADD log; consumer groups/PEL/XACK support replay but require idempotency and retention |
| **Cassandra CDC** | Low-level commitlog capture via connector; requires managing CDC raw, schemas, and replica semantics |
| **Neo4j CDC** | Graph changes from transaction history when supported by version/edition; cursors/history must be tracked |
| **Transactional outbox** | Business event and source state in the same source transaction; relay may duplicate, so sink must be idempotent |

### 24.5. Non-Negotiable Principles

1. **Do not call every notification durable CDC.** Redis Pub/Sub/keyspace notifications have no replay; Redis Streams has replay only for entries written by producers.
2. **Having a cursor is not enough to prevent event loss.** Valid history must remain and checkpoints must be saved after applying to the sink; parallel processing requires contiguous progress.
3. **At-least-once delivery is normal.** Design around stable event IDs, business revisions, idempotent receipts, and conditional/versioned sink writes.
4. **A CDC event is not automatically a business event.** When OrderPaid/PaymentCaptured with explicit semantics is required, use domain events/outbox at the authoritative source.
5. **Snapshots and streams must be coordinated.** When existing data is present, watching from NOW is not enough; establish a capture point before backfill, catch up, and verify tombstones/revisions.
6. **Never lose history silently.** If MongoDB oplog/Redis Streams/Cassandra CDC/Neo4j transaction logs expire past retention, report a gap and rebuild/reconcile.
7. **Datastores do not share a single transaction.** Java stream connectors, Kafka offsets, Redis XACK, and Neo4j commits do not automatically form a distributed atomic commit.
8. **Measure both correctness and operations.** Lag, oldest retained position, PEL/CDC raw, retries/DLQ, stale revisions, and data drift matter just as much as throughput.

**Conclusion:** Reading change streams in a multi-store Java system is a problem of **event origin, durability, ordering, checkpointing, and destination effect**. MongoDB Change Streams, Redis Pub/Sub/Streams, Cassandra CDC, Neo4j CDC, and transactional outbox cover different scopes; none automatically guarantees every event is processed exactly once across MongoDB, Redis, Cassandra, and Neo4j. A reliable architecture needs an **authoritative source, event identity/revision, verifiable capture and bootstrap, idempotent sinks, retention headroom, DLQ/reconciliation, and fault-injection tests**. By stating each guarantee and failure mode precisely, you can scale the system while knowing how far read models are synchronized and what to do when a history gap occurs.

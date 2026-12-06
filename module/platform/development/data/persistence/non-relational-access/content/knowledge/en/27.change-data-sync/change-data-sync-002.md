# Distinguishing Change Streams, CDC, Event Streams, and Ephemeral Notifications

Suppose a Java learning platform stores courses in MongoDB, uses Redis for caching, Cassandra for keyed writes, Neo4j for relationship queries, and Elasticsearch/OpenSearch for search. When a course changes its title from **"Java Basics"** to **"Java and Security"**, the system wants to **invalidate the cache**, **update the search index**, **notify the recommendation service**, and also be able to **replay changes** after the search system has been down for an hour.

Several mechanisms sound similar: **change streams**, **change data capture (CDC)**, **event streams**, and **ephemeral notifications** such as Redis Pub/Sub. Yet they are not synonymous:

- A **change stream** is an API/stream for observing changes in a data source, such as **MongoDB Change Streams**. It may use change data recorded in the database's internal log, but does not automatically replace a durable queue for every consumer.
- **CDC** is a family of techniques for capturing changes that have occurred in a datastore, such as reading oplog/WAL/binlog or using a native change stream. CDC can produce **before/after** change records, not necessarily a **business event** with domain meaning.
- An **event stream** represents events emitted and consumed over time. When backed by a **durable log/broker** with retention policies, offsets, and replay mechanisms, consumers can re-read within the retention window. However, not every stream is durable.
- An **ephemeral notification** typically pushes only to subscribers **connected at the moment of emission**. If a consumer is offline, the notification can be lost and there is no historical log to replay.

**Core point: where changes are detected and how durably the delivery channel retains them are two independent axes.** CDC can be exported into Kafka, Redis Streams, or another transport; a business event can be written to an outbox and published to a durable broker; or a change can simply be signaled over Pub/Sub to refresh a real-time UI. You must explicitly define **what must never be lost** and **from what point recovery must be possible** before choosing a technology.

This lesson belongs to the **Change and Data Synchronization** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. Within the context of Java applications accessing NoSQL document, key-value, wide-column, and graph stores via MongoDB, Redis, Cassandra, and Neo4j, this lesson explains mechanisms for capturing changes, storing and distributing events, ensuring guarantees under retries/offline consumers, updating search/cache/read models, handling deletes, transactions, consistency, and operations.

After this lesson, you can:

- Distinguish **storage-level data changes**, **business/domain events**, **delivery messages**, and **notifications**.
- Identify the roles and limits of MongoDB Change Streams, CDC connectors, Kafka-style durable logs, Redis Streams, and Redis Pub/Sub.
- Explain **retention, checkpoints, offsets, resume tokens, acks, pending entries, replay, ordering scope, at-most-once, and at-least-once**.
- Recognize that "written to the primary database" differs from "event emitted", "consumer processed", and "read model updated".
- Design **transactional outbox**, initial snapshot + catch-up, idempotency, event versioning, delete/tombstone handling, and reconciliation.
- Write sample Java adapters for MongoDB Change Streams and Redis Pub/Sub/Streams, while verifying constraints before production.
- Build recovery procedures and test disconnects/consumer crashes/replays aligned with sync SLOs.

## 1. A Change Can Pass Through Four Distinct Layers

Let us separate them:

~~~text
Source of truth
  MongoDB Course changes title, revision 18
       |
       v
Change detection
  MongoDB Change Stream or CDC connector
       |
       v
Packaging and distribution
  Kafka topic / Redis Stream / outbox relay
       |
       v
Business consumers
  Search indexer / cache invalidator / recommendation projector
       |
       v
Read models and side effects
  Elasticsearch index / Redis cache / UI
~~~

**Not every system needs all four layers.** Lightweight cache invalidation can go directly from the service to Redis Pub/Sub. A simple application might read a MongoDB Change Stream directly and update Elasticsearch. However, when you need **zero lost events, multiple independent consumers, multi-day replay, and auditable recovery**, the system typically needs a **durable event log/outbox** or a storage mechanism with equivalent guarantees.

### 1.1. Distinguishing Business State from Change Information

Source example:

~~~json
{
  "tenantId": "org-42",
  "courseId": "course-100",
  "title": "Java và bảo mật",
  "status": "PUBLISHED",
  "revision": 18
}
~~~

A **CDC/change-stream record** might state:

~~~json
{
  "operationType": "update",
  "documentKey": {
    "_id": "source-mongo-id"
  },
  "updateDescription": {
    "updatedFields": {
      "title": "Java và bảo mật",
      "revision": 18
    },
    "removedFields": []
  }
}
~~~

This is an **illustrative simplified payload** matching MongoDB change event semantics; real events carry metadata such as **_id resume token**, namespace, clusterTime, and fields depending on operation/options/version. A CDC record describes **what changed in the database**.

An application-designed **domain event** might look like:

~~~json
{
  "eventId": "evt-9001",
  "eventType": "CoursePublished",
  "eventVersion": 1,
  "tenantId": "org-42",
  "courseId": "course-100",
  "aggregateRevision": 18,
  "occurredAt": "2026-11-29T09:00:00Z"
}
~~~

A domain event expresses a **meaningful event in the business language**, not merely "the status field changed". A multi-field UPDATE may relate to a business action, yet **not every UPDATE is a domain event**, and a business event may require context not present in the row change.

### 1.2. Source of Truth and Consumers Must Have Clear Boundaries

In this system:

| Component | Role | Typical Consistency |
| --- | --- | --- |
| MongoDB Course aggregate | Authoritative source for courses | Per chosen read/write/transaction semantics |
| Redis cache | Copy for fast reads | Can be stale, TTL/invalidation |
| Elasticsearch/OpenSearch | Search projection | Eventual consistency due to lag/refresh |
| Neo4j graph projection | Derived relationships if synced | Can lag behind events |
| Kafka/Redis Streams | Event transport/storage | Depends on acks, retention, durability/replication config |
| Redis Pub/Sub | Real-time notifications | Lost when subscriber is not listening; no history replay |

An event just emitted **does not mean the search index is updated**, and a search hit appearing **does not prove current permissions/state**. Endpoints granting access, processing payments, or downloading content must still verify against the authoritative source.

## 2. Comparison Table of the Four Concepts

| Question | Change stream | CDC | Durable event stream | Ephemeral notification |
| --- | --- | --- | --- | --- |
| Nature | API/stream observing source changes | Technique for capturing changes from data/logs | Stream of records with retention/offsets/replay | Signal pushed to current listeners |
| Primary data | Insert/update/delete and metadata | Row/document changes, snapshot/log positions | Business events or change records | ID, hint, invalidation signal |
| Origin | Native DB API | Log-based, trigger, native API, polling depending on system | Application/outbox/CDC connector/producer | Producer sends directly |
| Durable after emission | Per source log, finite retention | **Not guaranteed by itself**, depends on sink | Yes when broker/storage is configured for durability | Usually **no** |
| Re-read after offline | Only while resume/log window remains valid | Depends on source/checkpoint/sink | Per retention, offsets, and permissions | No history to replay |
| Delivery semantics | Depends on cursor/token and consumer handling | Depends on connector and checkpoint | Depends on broker/consumer ack/commit | Usually best-effort/at-most-once |
| Ordering | Depends on source and topology | Depends on connector partitions/logs | Usually per partition/key, not global | Arrival time is not global order |
| Handling long gaps | Snapshot/reconcile when log expires | Bootstrap or resnapshot | Retention/replay or resnapshot | Cannot recover from this channel |
| Examples | MongoDB Change Streams | Debezium from DB logs, Mongo change capture | Kafka topic, appropriately configured Redis Stream | Redis Pub/Sub, WebSocket notifications without replay |
| Use cases | Near-source sync, audit/change feed | Building data-change pipelines | Multiple consumers, replay, projections | UI alerts, cache invalidation with repair |

**These are not four mutually exclusive technologies.** MongoDB Change Streams is an API that can serve as a **CDC source**. A CDC connector can **publish into a durable event stream**. A consumer of a durable event stream can in turn send a Redis Pub/Sub message to tell the UI "new data is available, please refetch".

### 2.1. Three Design Axes to Ask Independently

1. **Origin:** is the change captured from a database log, from an outbox written inside a transaction, or does the application explicitly emit a domain event?
2. **Retention and replay:** where is data durably stored, for how long, who holds the checkpoint, and can an offline consumer re-read?
3. **Semantics and impact:** is the record a data diff, business event, command, or merely a hint notification; do loss, duplicates, or reordering break business correctness?

For example, "refresh the course list in the browser" can tolerate losing a notification because the page will refresh anyway. However, "sync the CourseRevoked event to remove content from the search index" may require replay and stronger guarantees; relying solely on ephemeral Pub/Sub poses an access-control risk.

## 3. Change Stream: Seeing Changes from the Database

**MongoDB Change Streams** is the native API for watching data mutations recorded by MongoDB, via the **$changeStream** aggregation stage and driver watch methods. In common deployments, change streams rely on MongoDB's replication log and require a **replica set or sharded cluster** with compatible configuration/versions.

A typical event may carry:

- **Operation type:** insert, update, replace, delete, invalidate, and other types depending on server version.
- **Document key:** key identifying the source document.
- **Namespace:** corresponding database/collection.
- **Cluster time** and metadata for observing order under source semantics.
- **Resume token:** an opaque value in the **_id** field of the change stream event.
- **Full document** if configuration permits/supports it, with query-timing caveats.
- **Update description:** fields modified/removed in an update event.

Crucially: **a change stream is not a Kafka topic**. Consumers cannot assume they can rewind to an arbitrary event months later using only a resume token. Once the oplog/log data needed to resume is gone or the stream is invalidated, resuming from that token can fail; **rebuild/snapshot/reconciliation** is required.

### 3.1. A Resume Token Is a Technical Position, Not a Business ID

A resume token helps the driver/server locate where to continue per the API. However:

- It is **opaque**: do not parse it to infer business revision, epoch, or tenant.
- It is not guaranteed to remain valid forever; it is bounded by log retention/stream validity.
- It should not be stored interchangeably with `eventId` as if they shared the same identity/semantics.
- Saving a checkpoint before the consumer side effect succeeds can lose data on a process crash.
- Saving a checkpoint after the side effect succeeds can result in **at-least-once** (duplicate processing if crashing before checkpoint).
- If a consumer processes multiple events concurrently, it must protect ordering/checkpointing by **contiguous progress**, not simply checkpointing whichever event finishes fastest.

### 3.2. Does a Native Change Stream Need a Broker in Between?

Not necessarily. A worker can watch a MongoDB change stream directly and update Redis/Elasticsearch. However, if multiple consumers need independent replay or a consumer stays down longer than the oplog window, a durable broker/outbox is usually more appropriate. **A change stream does not equal an infinite historical CDC log and does not replace the guarantees of a durable broker.**

## 4. CDC: A Technique for Capturing Changes, Not Synonymous with Business Events

**Change Data Capture (CDC)** is a broad concept: capturing inserts/updates/deletes from a datastore to send elsewhere. Common approaches:

| CDC Approach | Pros | Limitations / Trade-offs |
| --- | --- | --- |
| **Log-based CDC** | Reads committed changes from WAL/binlog/oplog per source capability, avoiding scanning all records | Retention, log-read permissions, schema evolution, checkpointing, and recovery |
| **Native change stream** | Official DB API, driver-integrated | Version-dependent, oplog/change history, invalidation, options |
| **Trigger-based** | Can write records when a table/document changes | Write-path overhead, depends on DB trigger support |
| **Polling by updatedAt/version** | Easy to implement when DB lacks a good change feed | Can miss deletes, duplicate timestamps, large scans, races |
| **Application transactional outbox** | Explicitly selects business events, tightly bound to source transaction when supported | Must operate relay, outbox cleanup, dedup, and schema |

**Not every datastore in this module supports every option.** MongoDB Change Streams is a native example; certain Cassandra versions/features have CDC mechanisms with different consumption/retention workflows; DynamoDB Streams provides change streams with specific retention policies and APIs; Neo4j CDC has features and limits depending on version/edition. Do not apply MongoDB's watch API verbatim to Cassandra or Neo4j.

### 4.1. A CDC Record Is a Physical/Logical Change Depending on the Connector

A data update might be represented as:

~~~json
{
  "source": "courses",
  "op": "u",
  "before": {
    "courseId": "course-100",
    "status": "DRAFT"
  },
  "after": {
    "courseId": "course-100",
    "status": "PUBLISHED"
  }
}
~~~

This is a **conceptual envelope** to distinguish before/after, not a payload usable as-is for every Debezium connector or source. Some connectors only provide the key and modified fields; **before images/full documents** also depend on source, configuration, snapshots, update semantics, and retention.

From CDC **status DRAFT → PUBLISHED**, the application might infer the business event `CoursePublished`, yet it should not blindly infer that from every physical operation. An update run to fix corrupt data, migrate, retry, or replay a workflow may carry different semantics. If domain consumers need accurate business events, **an application outbox/domain event usually expresses intent far more clearly than raw CDC**.

### 4.2. Does CDC Account for Initial State?

Not by default. If a connector starts at 10:00, data that already existed from the day before **does not automatically appear as new changes**, unless the pipeline performs an **initial snapshot/backfill** or the connector emits snapshot records per configuration. A new projection usually needs:

~~~text
1. Capture a snapshot/backfill at a defined source point.
2. Record the corresponding log position/resume point.
3. Consume/catch up changes occurring during backfill.
4. Resolve out-of-order events and deletes during backfill.
5. Reconcile the projection and switch read routing.
~~~

**Snapshot + live stream is not simply reading two sets sequentially and concatenating them.** If the source changes between reading the snapshot and enabling the stream, gaps or duplicates can occur. You must use the connector/DB's **consistent snapshot + log position** capability, or a verified watermark/version/reconciliation protocol.

## 5. Durable Event Streams: Retaining Events So Consumers Track Their Own Progress

When requirements state **a consumer may be stopped for a period and then re-read**, you need a channel with suitable log/storage retention. Kafka is a classic example of a partitioned **append-only event log**; Redis Streams also provides stored entries, IDs, and consumer groups inside Redis, though durability depends on persistence/replication/failover configuration and retention/trimming.

A record in a Kafka topic may have:

~~~text
topic:    course-events
key:      org-42/course-100
value:    {"eventId":"evt-9001","type":"CoursePublished",...}
partition: 3
offset:    50981
~~~

This is a conceptual example: topic, partition, and offset are broker metadata; **eventId/aggregateRevision** are defined by the application. The partition number is not a system-wide business sequence number. In Kafka, a consumer group can track read positions; events are retained per retention/compaction policies until removed from the log. **Committing an offset does not delete the record from the Kafka topic**, nor does it prove a side effect in Elasticsearch has completed if code commits at the wrong time.

### 5.1. Independent Consumers and Replay

~~~mermaid
flowchart LR
    A["Outbox / CDC producer"] --> B["Durable topic: course-events"]
    B --> C["Consumer group Search"]
    B --> D["Consumer group Analytics"]
    B --> E["Consumer group Graph"]
    C --> F["Search index"]
    D --> G["Metrics / reports"]
    E --> H["Neo4j projection"]
~~~

Each group has its own consumption position per broker mechanics. The Search worker can go down and catch up within the retention window while Analytics continues running. When adding a new consumer, **replay capability from the beginning** holds only if the log still retains the needed events under its retention/compaction policy; otherwise, snapshot/backfill is required.

### 5.2. Event Streams Do Not Equal Business Exactly-Once

Common delivery models:

| Model | Meaning at a Specific Boundary | Risk |
| --- | --- | --- |
| **At-most-once** | May be received once or not at all; typically no retry on loss | Event loss |
| **At-least-once** | Retried/replayed until processed per policy; same event may arrive multiple times | Duplicate side effects |
| **Exactly-once** within supported scope | Guaranteed within a defined boundary and protocol, e.g., transactional log read/write in a single broker | Does not automatically guarantee transactions with arbitrary external databases |

**Kafka has idempotent producers and transactions**, yet that **does not create automatic atomicity between a Kafka consumer offset and a MongoDB/Elasticsearch/Redis write**. If a consumer updates the search index and crashes before committing its offset, the event can reappear. This is an **at-least-once processing path**, requiring deterministic IDs and idempotent/version-aware processing.

### 5.3. Ordering Has a Scope

A topic partition generally has append order by offset, but:

- There is no guaranteed **total order** across all partitions.
- Two aggregates with different keys can be processed concurrently out of order.
- An aggregate changing partitions due to a different key/partitioner change can lose prior ordering expectations.
- Consumers using async worker pools can **complete** events out of order even if **received** in order.
- Retried events can arrive after a newer version.

When syncing a Course aggregate, you typically choose a stable partition key like **tenantId + courseId** to keep related order in one partition, while using a **monotonically increasing `aggregateRevision`** at the source to prevent races/replays. At high throughput, design hot-key distribution carefully.

## 6. Redis Pub/Sub: Ephemeral Signals, Not a History Store

**Redis Pub/Sub** broadcasts messages to subscribers currently subscribed to a channel. It is useful for brief notifications, such as "course-100 changed, refetch it" or "push a UI event to an active connection".

~~~text
Publisher:
  PUBLISH course.changed "org-42/course-100"

Subscriber A: connected    => receives (under normal network conditions).
Subscriber B: disconnected => no history to re-read.
Subscriber C: subscribes later => old messages are not replayed.
~~~

In standard Redis Pub/Sub, **there are no persisted message IDs, consumer group pending lists, or offsets for replay**. The publisher seeing a subscriber count in the `PUBLISH` return value (per command/topology) **does not prove subscribers processed the message successfully**. This is an operationally best-effort/at-most-once distribution mechanism and should not be the sole source for executing a mandatory side effect.

### 6.1. When Is Pub/Sub Appropriate?

| Use Case | Can Redis Pub/Sub Be Used? | Why |
| --- | --- | --- |
| Notify UI "new course available" | Yes | User can refresh/fetch current state |
| Cache invalidation with TTL/repair | Yes, if a stale window is acceptable | Missed notifications are repaired by TTL/reconcile |
| Signal to wake a background worker | Yes, if the worker still reads from a durable queue | Message is just a hint, not the source of truth |
| Mandatory payment recording | Should not be the sole channel | Offline subscribers can lose messages |
| Mandatory sync of sensitive data deletion | Should not be the sole channel | No replay when consumer is down |
| Rebuild entire search index from history | No | No event log |

**Ephemeral notifications can complement a durable event stream**: a worker saves events to a broker/outbox, and Pub/Sub merely sends "new event available" to wake UIs/workers. If the hint is lost, the worker still reads from the durable store on schedule/checkpoint.

### 6.2. Distinguishing WebSocket/SSE from Event Storage

**WebSocket and Server-Sent Events (SSE)** are client/server communication transports. They do not inherently provide durable event history. SSE has an **id** field and browsers can send **Last-Event-ID**, yet actual resume capability depends on **whether the server stores events by ID and can still replay them**. If the backend merely forwards Redis Pub/Sub, `Last-Event-ID` cannot resurrect lost notifications.

## 7. Redis Streams: Has Entry IDs, Consumer Groups, and ACKs

**Redis Streams** differs from **Redis Pub/Sub** in its ability to store entries under a stream key, providing stream IDs and commands such as **XADD, XREAD, XREADGROUP, XACK, XPENDING, XCLAIM/XAUTOCLAIM** depending on version. Redis Streams can serve as an event channel requiring consumer recovery, provided you design **persistence, retention, pending entries, failover, and trimming**.

~~~text
XADD course-events * eventId evt-9001 type CoursePublished courseId course-100
XGROUP CREATE course-events search-group 0 MKSTREAM
XREADGROUP GROUP search-group worker-1 COUNT 10 STREAMS course-events >
... worker processes projection ...
XACK course-events search-group <entry-id>
~~~

This is an **illustrative command sequence**, not a cross-database-and-Redis transaction. `XREADGROUP` with **`>`** receives new entries not yet delivered to the group per consumer group semantics; a message delivered but not yet ACKed stays in the **Pending Entries List (PEL)** and requires recovery. **`XACK`** marks it processed within the group, without deleting the entry from the stream. If the stream is trimmed/deleted before processing, history can be lost even when using consumer groups.

### 7.1. Redis Streams Is Not Kafka Under Another Name

| Aspect | Redis Streams | Kafka-style durable topic |
| --- | --- | --- |
| Identifier | Redis Stream ID (typically ms-sequence) | Topic-partition-offset |
| Consumer groups | Yes, pending/ack/reclaim | Yes, assignment/committed offsets |
| Storage | Redis memory + persistence per config | Broker log storage/retention/replication config |
| Replay | Read by stream ID/consumer group semantics while entries exist | Seek/reset offsets while records exist |
| History deletion | XTRIM/MAXLEN/MINID/DEL depending on operation | Retention/compaction/delete policy |
| Failover/durability | Depends on AOF/RDB, replication, acknowledgement/failover | Depends on acks/replication/min ISR/retention and operations |
| Partitioning/ordering | Per stream key/entry IDs | Per partition/key |

This is a comparison of **features and models**, not a claim that any Redis Streams configuration equals the durability of any Kafka configuration. To use Redis Streams for critical business events, examine **Redis write durability**, AOF fsync/RDB policy, failover, eviction/memory policy, and crash recovery. Do not equate **`XADD` returning success** with a cross-system durable transaction.

### 7.2. States After Consumption

~~~mermaid
flowchart TD
    A["XADD: entry in stream"] --> B["XREADGROUP: delivered to consumer"]
    B --> C["Pending entry (unACKed)"]
    C --> D{"Processing succeeded?"}
    D -- "Yes" --> E["XACK"]
    D -- "Crash / timeout" --> F["Kept pending while entry remains"]
    F --> G["Another consumer claims per policy"]
    G --> D
~~~

Worker crashes after updating Elasticsearch but before **`XACK`** → the message remains pending and can be reprocessed. Thus an **idempotent consumer** is required. Conversely, **`XACK` before the update succeeds** → the worker can miss the side effect on a crash.

**Pending entries are not automatically reprocessed by endlessly calling `XREADGROUP` with `>`.** You need a procedure to read the PEL/reclaim—such as `XPENDING` and `XAUTOCLAIM` matching your Redis version—defining idle thresholds, retry limits, DLQ/poison message policies, and ownership.

## 8. Ephemeral vs. Durable: Where and How Long?

Asking **"after which component's crash does event data survive?"** is more concrete than asking "is this platform durable?".

| Failure | MongoDB Change Stream | Kafka-style topic | Redis Stream | Redis Pub/Sub |
| --- | --- | --- | --- | --- |
| Consumer process restart | Can resume if token/log remains valid | Can read from offset while log remains | Can read from ID/PEL while entries remain | Messages lost while offline |
| Consumer down for a long time | Resume may fail when oplog rolls over | Depends on retention/log compaction | Depends on trim/persistence | No replay |
| Broker/database crash | Depends on source durability/replica/transaction | Depends on acks, replication, storage config | Depends on AOF/RDB/replica/failover | No history |
| Consumer receives duplicates | Possible when checkpointing after side effect | Possible when committing offset after side effect | Possible after crash before XACK | No replay; no default dedup |
| Reading months of full history | Not guaranteed | When retention fits or archived | When retention/storage fits | No |

**At-least-once does not mean "never lose an event under any failure".** It is a guarantee within defined boundaries and depends on the record being persisted properly, retention remaining, offsets/checkpoints being sound, the broker staying operational, and recovery being operated. When a consumer is offline longer than source retention, you need **snapshot/reconciliation**.

### 8.1. Ack, Commit, Checkpoint, and Resume Differ

- **Ack:** consumer confirms a message to the broker/group, e.g., `XACK`.
- **Commit offset:** consumer saves a progress position in a partitioned log.
- **Checkpoint:** application/connector writes a durable processing mark, e.g., a resume token.
- **Resume:** attempts to continue from a saved mark within supported scope.

These actions **do not themselves prove the side effect is durable**, unless the workflow enforces the proper ordering/transaction boundary. For a consumer syncing a search index, checkpoint only after writing/committing the side effect per contract; when processing multiple events in parallel, checkpoint at the **contiguous processed position** so you do not skip older failing events.

## 9. Java and MongoDB Change Streams: Reading Changes from the Source

In a Java application with a MongoDB replica set, a worker can watch a collection using **`watch()`**. There are synchronous and Reactive Streams MongoDB drivers. Method names match, yet return types/execution semantics differ.

### 9.1. Synchronous MongoDB Java Driver: Cursor Can Block the Thread

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoChangeStreamCursor;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import org.bson.Document;

public final class SyncCourseChangeReader {
    private final MongoCollection<Document> collection;

    public SyncCourseChangeReader(
            MongoCollection<Document> collection) {
        this.collection = collection;
    }

    public void loop() {
        try (MongoChangeStreamCursor<ChangeStreamDocument<Document>>
                 cursor = collection.watch().cursor()) {
            while (cursor.hasNext()) {
                ChangeStreamDocument<Document> event =
                    cursor.next();
                // Do not just log and drop the event:
                processOne(event);
            }
        }
    }

    private void processOne(
            ChangeStreamDocument<Document> event) {
        // Application adapter: process, checkpoint, retry.
    }
}
~~~

This is a **skeleton for reading the API**, without reconnect/backoff, a resume token store, or graceful shutdown. **`hasNext()/next()`** can wait for a new batch, so **do not run this loop on the WebFlux/Netty event loop**. If using the synchronous API, run it on a worker/dedicated thread with an explicit lifecycle, and do not create a new `MongoClient` per event.

**`processOne`** must not be considered successful if it merely enqueues an ephemeral task and returns. If you checkpoint immediately at that point, a worker crash can lose events not yet applied to the projection.

### 9.2. MongoDB Reactive Streams Driver + Reactor

~~~java
import com.mongodb.reactivestreams.client.MongoCollection;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.client.model.changestream.FullDocument;
import org.bson.Document;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class ReactiveCourseChangeReader {
    private final MongoCollection<Document> collection;
    private final CourseProjector projector;
    private final ChangeCheckpointStore checkpoint;

    public ReactiveCourseChangeReader(
            MongoCollection<Document> collection,
            CourseProjector projector,
            ChangeCheckpointStore checkpoint) {
        this.collection = collection;
        this.projector = projector;
        this.checkpoint = checkpoint;
    }

    public Flux<ChangeStreamDocument<Document>> events() {
        return Flux.from(collection.watch()
            .fullDocument(FullDocument.UPDATE_LOOKUP));
    }

    public Mono<Void> runUntilCancelled() {
        return events()
            .concatMap(event ->
                projector.apply(event)
                    .then(checkpoint.save(
                        event.getResumeToken()))
            )
            .then();
    }
}
~~~

**`CourseProjector`** and **`ChangeCheckpointStore`** are hypothetical application interfaces. **`projector.apply`** and **`checkpoint.save`** must return **`Mono<Void>`** representing the confirmed result per contract, and those implementations themselves must not block the event loop. With **`concatMap`**, the example processes sequentially within one subscription, simplifying checkpoint order; switching to parallel **`flatMap`** requires redesigning for contiguous checkpoints.

Important notes:

- **`fullDocument(UPDATE_LOOKUP)`** can fetch the **current document at lookup time**, not necessarily the exact state at the update event if the document was modified again; do not use it as an immutable event snapshot when exact history is required.
- For **`delete`**, `fullDocument` may lack a document; use `documentKey`, `operationType`, and appropriate metadata.
- **Resume token** is an **opaque `BsonDocument`**; must be serialized/restored with exact types and saved after the side effect succeeds.
- **`invalidate`** or resume errors can occur when a namespace changes/drops or logs are too old; build a recovery policy rather than retrying an expired token forever.
- The snippet starts watching at the default position on subscribe; **it does not yet load checkpoint/`resumeAfter`**, nor handle initial snapshot, retry, backoff, loss windows, or auth.
- MongoDB Change Streams requires suitable deployment/privileges and verification against the exact server/driver versions.

### 9.3. Resuming from a Saved Checkpoint

Structural example:

~~~java
import org.bson.BsonDocument;
import com.mongodb.reactivestreams.client.MongoCollection;
import com.mongodb.reactivestreams.client.ChangeStreamPublisher;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import org.bson.Document;

ChangeStreamPublisher<Document> publisher =
    collection.watch();

if (storedResumeToken != null) {
    publisher = publisher.resumeAfter(storedResumeToken);
}

// Flux.from(publisher) allows processing subsequent events.
~~~

This is an **illustrative fragment**; variables **`collection`** and **`storedResumeToken: BsonDocument`** are provided by the adapter. A properly formatted saved resume token does not guarantee the server still holds the corresponding log. Distinguish transient connection errors from **history lost/invalid resume token** errors; the latter usually requires a **snapshot rebuild/catch-up** under a separate procedure.

**Do not build recovery by silently discarding the old resume token and starting from "now"** if the pipeline requires no lost events: changes during the offline period will be skipped. Accept "starting fresh" only if business rules allow loss or after backfill/reconciliation has run.

### 9.4. Java Checkpoint Store Must Be Durable and Tied to Side Effects

A checkpoint interface could be:

~~~java
import org.bson.BsonDocument;
import reactor.core.publisher.Mono;

public interface ChangeCheckpointStore {
    Mono<BsonDocument> load(String consumerId);
    Mono<Void> save(BsonDocument token);
}

public interface CourseProjector {
    Mono<Void> apply(
        com.mongodb.client.model.changestream
            .ChangeStreamDocument<org.bson.Document> event);
}
~~~

These are **sample interfaces**; standardize how the store identifies `consumerId` in **`save`** in production (e.g., changing the contract to `save(consumerId, token)`). More important than method signatures: the checkpoint must be **durable** and updated in the proper order. If the same event is reprocessed after a crash, the consumer must be **idempotent**.

## 10. Java and Redis Pub/Sub: No Replay API

With Jedis's synchronous API, you can publish/subscribe as follows (class/method names must be locked to the library version):

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPubSub;

public final class CourseNoticeSubscriber {
    public void listen() {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            jedis.subscribe(new JedisPubSub() {
                @Override
                public void onMessage(
                        String channel, String message) {
                    System.out.println(
                        "Notice " + channel + ": " + message);
                }
            }, "course.changed");
        }
    }
}
~~~

**`subscribe`** in the Jedis synchronous example is a blocking call on the calling thread; do not put it in a WebFlux event-loop callback. The example also only illustrates the API, **without handling TLS/auth, reconnect, shutdown, or parsing**. In production, do not print raw events containing PII to logs.

Producer:

~~~java
import redis.clients.jedis.Jedis;

try (Jedis jedis = new Jedis("localhost", 6379)) {
    jedis.publish("course.changed", "org-42/course-100");
}
~~~

If the subscriber disconnects while the producer publishes, **there is no offset or persisted entry for it to catch up**. After reconnecting, the subscriber receives new notices. Therefore, a consumer performing critical side effects should not rely solely on Pub/Sub.

### 10.1. Pub/Sub Fits as an Invalidation Hint

A cache design can send:

~~~json
{
  "type": "COURSE_CHANGED",
  "tenantId": "org-42",
  "courseId": "course-100",
  "revision": 18
}
~~~

Upon receiving it, the subscriber **does not trust the payload as the latest state**, instead using the business key to invalidate or refetch from the source. If a notification is missed, **TTL** and reconciliation protect against infinite staleness. For sensitive permission/visibility changes, long TTL + Pub/Sub alone may not meet requirements; check the authoritative permission source or use durable invalidation.

### 10.2. Two Misconceptions About Pub/Sub

- **`PUBLISH` succeeding** does not mean every subscriber received and processed it successfully.
- An **application-added message ID inside JSON** does not create replay if there is no storage/log retaining messages by ID.

To guarantee recovery, you must have a durable event store/queue (Redis Streams, Kafka, outbox, or another mechanism with appropriate config) or accept message loss with a repair mechanism.

## 11. Java and Redis Streams: ACK After Processing, Not Before

Redis Streams are usually operated with consumer groups. A minimal consumer protocol:

~~~text
Producer:
  XADD course-events * tenant org-42 course course-100 revision 18

Worker:
  XREADGROUP GROUP search-group search-1
             COUNT 10 BLOCK 1000 STREAMS course-events >
  for each entry:
      validate event schema and tenant
      update search index idempotently by tenant/course/revision
      if success: XACK course-events search-group entry-id
      if transient error: keep pending for retry/reclaim
      if poison event: write durable DLQ then apply policy

Recovery:
  XPENDING ... to inspect unacked entries
  XAUTOCLAIM ... per idle time/Redis version
  process retries up to limit, then XACK on success
~~~

**This is protocol pseudocode**, not a runnable shell script. Commands require exact syntax/conditions for your Redis instance and an existing consumer group. **`XACK`** confirms within the group but does not delete the stream entry. The stream is trimmed per retention; if trimmed too early, the group may have no data left to recover.

### 11.1. Crash Windows of Redis Streams

| Crash Timing | Status | Must Handle |
| --- | --- | --- |
| Before XREADGROUP | Event remains in stream if durable/retained | Consumer can read it |
| After XREADGROUP, before side effect | Event pending | Claim and reprocess |
| After search update, before XACK | Search may be updated, event pending | Idempotent retry; no duplicate/regressed revision |
| After XACK | Group considers it processed | Reconcile if actual side effect was not durable |
| Entry trimmed before processing | History may be lost | Report data gap and snapshot/rebuild |

On a Redis cluster without proper durability configuration, a producer seeing `XADD` reply does not guarantee the entry survives a crash/failover. **Durability is a property of the deployment**, not just of the `XADD` command.

### 11.2. When Not to Use Redis Streams

If you need to retain years of large events, reprocess long histories, support many complex consumer groups, or handle volumes exceeding acceptable Redis RAM/durability, a dedicated broker/log or object archive may be better. Conversely, a moderate workload using Redis Streams with proper persistence/retention and clear repair paths can fit well. Choose based on **RPO/RTO, SLO, capacity, consumer count, and operational expertise**, not the word "stream".

## 12. Java and Kafka-Style Consumers: Commit Offsets at the Right Time

A Search worker using Kafka clients can read records sequentially in batches and **commit only after all required records are processed**:

~~~java
import java.time.Duration;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;

public final class CourseEventConsumer {
    private final KafkaConsumer<String, String> consumer;
    private final CourseIndexWriter indexWriter;

    public CourseEventConsumer(
            KafkaConsumer<String, String> consumer,
            CourseIndexWriter indexWriter) {
        this.consumer = consumer;
        this.indexWriter = indexWriter;
    }

    public void run() {
        consumer.subscribe(
            java.util.List.of("course-events"));

        try {
            while (!Thread.currentThread().isInterrupted()) {
                ConsumerRecords<String, String> batch =
                    consumer.poll(Duration.ofSeconds(1));

                for (ConsumerRecord<String, String> record
                        : batch) {
                    indexWriter.applyIdempotent(
                        record.key(), record.value());
                }

                // Only after the entire batch has succeeded.
                consumer.commitSync();
            }
        } finally {
            consumer.close();
        }
    }
}
~~~

**`CourseIndexWriter`** is an application-defined adapter and **`applyIdempotent`** must report success only after downstream processing reaches the contract's required durability. This sample assumes consumer config **`enable.auto.commit=false`**, synchronous sequential processing, single-thread `KafkaConsumer` usage, and no error-swallowing to fake success. It does not handle rebalances, wakeup/shutdown, partial batch failures, long processing exceeding `max.poll.interval.ms`, DLQs, partition-wise commits, backpressure, or metrics.

Crash after `indexWriter` succeeds and before `commitSync` → records may be redelivered. **Storing the offset is not in the same atomic transaction as the Elasticsearch write**, so the indexer must be idempotent/version-aware. When running parallel processing, do not commit offsets past unfinished records in that partition; track **contiguous processed offsets** separately.

### 12.1. Do Not Share One Consumer Group Across Independent Projections

If Search and Analytics **each need to read all events**, use **separate consumer groups** in the Kafka model. Two workers in the same group normally split partitions for the same workload rather than each receiving every event. With Redis Streams, a consumer group likewise distributes entries among consumers in that group; different groups track independent positions.

## 13. Transactional Outbox: Closing the Gap Between DB Commit and Publish

Suppose a Java API executes:

~~~text
1. MongoDB Course update succeeds.
2. Java calls producer.send(Kafka/Redis Streams).
3. Producer reports success.
4. HTTP response 200.
~~~

This is a **dual-write across two independent systems**. If the process crashes right after step 1 and before step 2, the source state changed yet the consumer never receives an event. If the producer succeeds before the DB commits and the DB rolls back, the consumer sees an event for a change **that never happened**. There is no automatic transaction between two resources just because code invokes them in the same method.

**Transactional outbox** closes this gap by writing the **business change** and the **outbox record** within the same transaction scope of the **source datastore**, after which an independent relay publishes outbox records to the broker.

~~~mermaid
flowchart LR
    A["HTTP updates Course"] --> B["MongoDB transaction"]
    B --> C["Update Course revision 18"]
    B --> D["Insert outbox event evt-9001"]
    C --> E["Commit with outbox"]
    D --> E
    E --> F["Outbox relay poll/CDC"]
    F --> G["Durable broker"]
    G --> H["Search indexer"]
    G --> I["Graph projector"]
    H --> J["Elasticsearch/OpenSearch"]
    I --> K["Neo4j"]
~~~

The diagram depicts **a single source transaction in MongoDB**, not a distributed transaction spanning Kafka/Neo4j/Elasticsearch.

### 13.1. Sample Outbox Record

~~~json
{
  "_id": "evt-9001",
  "aggregateType": "COURSE",
  "tenantId": "org-42",
  "aggregateId": "course-100",
  "aggregateRevision": 18,
  "eventType": "CoursePublished",
  "schemaVersion": 1,
  "payload": {
    "title": "Java và bảo mật",
    "status": "PUBLISHED"
  },
  "createdAt": "2026-11-29T09:15:00Z",
  "publicationStatus": "PENDING"
}
~~~

This is an **application-designed schema**, not a rigid document format required to carry every field. Another design might store ID + revision and let the relay/consumer hydrate from the source. Distinguish:

- **`eventId`**: replay/dedup identifier of a logical event.
- **`aggregateId + tenantId`**: identifies the business object.
- **`aggregateRevision`**: monotonically increasing version for the aggregate when source supports it.
- **`schemaVersion`**: version of the event envelope/payload, not the Course data version.
- **`createdAt`**: useful for observing lag; **cannot replace the ordering/version key**.
- **`publicationStatus`**: relay management state; not proof that the search index has updated.

Outboxes should not contain secrets, raw payment information, or PII unneeded by consumers. When personal data must be erased, establish retention/purge policies for the outbox, durable broker, DLQ, and backups accordingly.

### 13.2. Java: Writing the Aggregate and Outbox in One MongoDB Transaction

The example below uses the **MongoDB synchronous Java Driver** and two collections in the same MongoDB deployment supporting transactions. Do not run this directly on the WebFlux/Netty event loop; use an imperative service, offloading, or the corresponding reactive transaction API.

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

public final class CoursePublishWithOutbox {
    private final MongoClient client;
    private final MongoCollection<Document> courses;
    private final MongoCollection<Document> outbox;

    public CoursePublishWithOutbox(
            MongoClient client,
            MongoCollection<Document> courses,
            MongoCollection<Document> outbox) {
        this.client = client;
        this.courses = courses;
        this.outbox = outbox;
    }

    public void publish(
            String tenantId,
            String courseId,
            long expectedRevision,
            String eventId) {

        long nextRevision = expectedRevision + 1;

        try (ClientSession session = client.startSession()) {
            session.withTransaction(() -> {
                UpdateResult result = courses.updateOne(
                    session,
                    Filters.and(
                        Filters.eq("tenantId", tenantId),
                        Filters.eq("courseId", courseId),
                        Filters.eq("revision", expectedRevision)),
                    Updates.combine(
                        Updates.set("status", "PUBLISHED"),
                        Updates.set("revision", nextRevision)));

                if (result.getMatchedCount() != 1) {
                    throw new IllegalStateException(
                        "Revision conflict or course missing");
                }

                Document event = new Document("_id", eventId)
                    .append("eventType", "CoursePublished")
                    .append("tenantId", tenantId)
                    .append("aggregateId", courseId)
                    .append("aggregateRevision", nextRevision)
                    .append("schemaVersion", 1)
                    .append("publicationStatus", "PENDING");

                outbox.insertOne(session, event);
                return null;
            });
        }
    }
}
~~~

**This is a conceptual example, not a production-ready transaction handler.** Needed:

- MongoDB **replica set/sharded deployment** and proper transaction/write concern configuration.
- **Stable `eventId`** for a logical action, ideally determined by request idempotency/business operation; do not generate a new ID on each external retry.
- Transaction retry/unknown commit result rules per driver/documentation; **`withTransaction` may re-run the callback** during retries.
- Unique constraints/indexes on `tenantId`/`courseId` and outbox `eventId`, handling duplicates/conflicts.
- Do not make HTTP calls, send to brokers, send emails, process payments, or trigger external side effects **inside the transaction callback** because the callback can be re-executed.
- Authorization checks before modifying the course and validation of source state.
- Controlled outbox retention/purge and metrics for overdue pending events.

**Atomicity covers only the Course update and outbox insert in the same MongoDB transaction.** Relaying to the broker and projecting to other DBs happen post-commit under eventual consistency.

### 13.3. Relay: Succeeding on Send Then Crashing Still Produces Duplicates

Flow:

~~~text
Outbox event PENDING
  -> relay reads
  -> publishes event to Kafka/Redis Streams
  -> broker confirms
  -> relay marks SENT/checkpoint
~~~

If the relay crashes **after publishing but before marking SENT**, the event will be published again. This is why outboxes generally provide **at-least-once** under durable conditions rather than promising cross-system exactly-once. Consumers must use **`eventId`, deterministic target IDs, revisions/versions, and dedup methods**.

If the relay marks SENT **before publishing**, a crash can lose the event. Never reverse the order just to avoid duplicates. Prefer idempotently handleable duplicates over unrecoverable event loss.

### 13.4. Must an Outbox Be Relayed via CDC?

No. A relay can **poll an outbox collection** using claims/leases, or a CDC connector can read outbox inserts/updates from the DB log. **Outbox is the atomic write pattern at the source**, CDC is **a way to detect/emit committed records**, and Kafka/Redis Streams is the **consumption channel**.

When polling the outbox:

- Index on status/`createdAt` and use a limit to avoid full scans.
- Use leases/claims or partitioning rules so multiple workers do not contend unexpectedly.
- Use backoff and failed/poison states without holding a DB transaction open while sending to the broker.
- On cleanup, do not delete outbox records too early before retention, audit, and replay needs.

When CDC-ing the outbox:

- Filter the outbox on the right namespace/schema.
- Understand the initial snapshot/snapshot mode to avoid unintended historical republishing.
- Relay/connector checkpoints only after the sink achieves required guarantees.
- Have a strategy when the source log is lost and can no longer be resumed.

## 14. Initial Snapshot + Live Changes: Avoiding Gaps During Bootstrap

Suppose a new Search index starts empty while the primary DB has 1 million Course documents. Watching the change stream from now will **not automatically populate** the 1 million existing courses. Scanning the source for 3 hours and turning on the stream afterward can miss changes during those 3 hours.

~~~mermaid
sequenceDiagram
    participant DB as MongoDB Source
    participant Feed as Change feed
    participant Backfill as Snapshot job
    participant Search as Search index v2
    DB->>Feed: Record starting point L
    DB->>Backfill: Read snapshot/source
    Backfill->>Search: Upsert documents with revision
    DB->>Feed: Changes during backfill
    Feed->>Search: Replay from L by version
    Backfill->>Search: Reconcile IDs/revisions/deletes
    Search-->>Backfill: Ready after catch-up
~~~

This sequence illustrates the idea. To build a real system, **choose a consistent snapshot + log offset algorithm** supported by the source/connector, or a scan/reconcile strategy with strong revisions. A change-stream resume point does not automatically grant a MongoDB snapshot read at the "exact same moment" without configuring read concern/transactions or proper snapshot mechanisms.

### 14.1. Common Race During Backfill

~~~text
T1: Backfill reads Course v17, old title.
T2: Source updates Course v18, new title.
T3: Live consumer writes search doc v18.
T4: Slow backfill writes search doc v17 -> title reverts to old.
~~~

Do not solve this by "waiting for backfill to finish before emitting the stream" if retention/ordering is not guaranteed. You need **version-aware upserts**, or properly designed serialization/catch-up/reconciliation. Define a monotonically increasing version per `(tenantId, courseId)`, and allow only newer snapshots/events to overwrite.

### 14.2. Deletes Do Not Appear in Snapshots

When a Course is deleted between snapshot and live catch-up, it is absent from the source scan yet search v2 may have received an older copy. The pipeline needs **delete/tombstone events** and verification that deleted documents are not resurrected. For permissions/PRIVATE data, this is not merely a UX bug—it can leak metadata/access.

### 14.3. What to Do When Logs Expire?

If a consumer is down longer than oplog retention or Kafka/Redis Streams retention and can no longer replay:

1. **Detect the gap**: based on resume errors, out-of-range offsets, missing entries, revision drift, or age/backlog metrics.
2. **Do not silently skip** ahead to the new position if the pipeline is critical.
3. Pause or restrict side effects at risk of corruption; choose fail-safe behavior per business impact.
4. Run **snapshot/reindex/reconcile** from the authoritative source.
5. Catch up new events through a controlled handoff point.
6. Verify counts, revisions, deletes, and tenant visibility, and only then mark healthy.

There is no single recovery protocol for every datastore: MongoDB, DynamoDB Streams, Cassandra CDC, and Neo4j CDC have different retention, checkpoints, topologies, and snapshot mechanisms.

## 15. Duplicates, Out-of-Order Events, and Idempotent Consumers

When using CDC/change streams/durable brokers, **duplicate processing** is not just possible—it is an expected part of recovery:

~~~text
Event E18 = CourseUpdated(revision=18)

Consumer:
  receives E18
  writes Elasticsearch doc revision=18 successfully
  crashes before checkpoint/ack

Restart:
  receives E18 again
  -> must yield an equivalent outcome to processing once.
~~~

If every event arrival creates a search document with a **random ID**, one Course gets multiple hits. If every arrival runs **`INCR viewCount`**, the count will be wrong. Establish rules:

1. **Stable business key**: `(tenantId, aggregateType, aggregateId)`.
2. **Stable Event ID**: retries/relays do not generate new IDs for the same logical event.
3. **Stable revision/sequence**: monotonically increasing per aggregate or an explicitly contracted ordering scheme.
4. **Idempotent operations**: upsert by deterministic ID/version, or dedup table/conditional write.
5. **Separate side effects**: emails, charges, notifications have their own operation IDs/dedup and protocols.
6. **Checkpoint after success**: progress saved only after confirming side effects per contract.

### 15.1. Use Revision Instead of Event Receipt Time

~~~text
Source Course:
  v18: title = "Java căn bản"
  v19: title = "Java bảo mật"

Worker B processes v19 fast -> Search = v19
Worker A processes v18 slow -> Search = v18 if unconditional upsert
~~~

**Event order** at the broker only helps within a partition/consumer scope. A consumer with multiple workers, retries, or rebuild pipelines can still process out of order. For read models, use conditional compare-and-set by **revision** or engine-appropriate external versioning. The key is never letting v18 overwrite v19.

Do not use **`occurredAt`** as the sole version if producer clocks differ or timestamp precision is insufficient. If the source lacks a revision, design a durable ordering/watermark scheme—potentially combining source log position and aggregate identity—while understanding the source's limits.

### 15.2. DELETE Events and Tombstones

A dangerous case:

~~~text
v18 Course = PUBLISHED
v19 Course = PRIVATE / DELETE

Worker processes v19 first -> removes Course from search.
Worker reprocesses v18 later -> upserts old Course.

Consequence: hidden content reappears in search.
~~~

Solutions can include:

- A **tombstone record** carrying business key + revision in projection state or a durably replayable store.
- Conditional writes applying events only if newer than the last accepted revision.
- Consumers hydrating current source state before allowing a public projection, especially for permissions.
- Periodic reconciliation comparing source vs. projection and applying deletes.
- When bootstrapping a new index, guarding against old snapshots resurrecting deleted items.

**Do not rely on a search engine's internal version metadata as a permanent tombstone.** Under some versioning/delete schemes, history retention is limited; after reindexing or cleanup, delayed old events can resurrect documents. When correctness is critical, keep a **durable revision watermark** or source-verification mechanism for DELETE/PRIVATE.

### 15.3. Kafka Log Compaction Tombstones Differ from Business Tombstones

In a **compacted Kafka topic**, a tombstone can be a **record with a key and a null value** representing key deletion in the compaction protocol. It differs from a domain event:

~~~json
{
  "eventType": "CourseDeleted",
  "tenantId": "org-42",
  "courseId": "course-100",
  "revision": 19
}
~~~

A topic may use full event envelopes deleted by retention, or a state changelog with null tombstones under compaction. Pick a clear model; **do not equate removing a record from the broker with deleting the Course at the source**, and do not assume tombstone retention keeps delete watermarks forever.

### 15.4. Consumer Deduplicates Search Yet Sends Duplicate Emails

Suppose an indexer does:

~~~text
apply search projection
send notification email
save checkpoint
~~~

If it crashes after sending the email, a retry will send the email again even though the search upsert is idempotent. This demonstrates that **idempotency must be evaluated per side effect**, not just by search document ID. For emails, payments, and access rights, design an operation ledger/dedup key and status, or offload to a dedicated outbox.

## 16. Differences Among Source Changes, Domain Events, and Commands

Three message types often loosely called "events" carry different contracts:

| Type | Example | Meaning | Question to Ask |
| --- | --- | --- | --- |
| **CDC/source change** | Course document updated fields | A write to the source occurred | Is there enough data to update the projection? |
| **Domain event** | CoursePublished v18 | A business change occurred | Are event type/version and invariants defined? |
| **Command** | PublishCourse(courseId) | Request to perform an action; may be rejected | Who owns the action, idempotency, and response? |
| **Notification/hint** | CourseChanged(courseId) | Should re-check state | Can it be lost without long-term error? |

A **command** is not proof the action succeeded. A **notification** does not need to carry full state. A **CDC record** might be a migration update rather than a direct domain action. A **domain event** should only be emitted once the business action has committed per the defined protocol.

### 16.1. Event-Carried State Transfer or Source Fetch?

Two ways to update a projection from an event:

**Option A — Event carries sufficient projection fields:**

~~~json
{
  "eventType": "CourseChanged",
  "tenantId": "org-42",
  "courseId": "course-100",
  "revision": 18,
  "publicSearchDocument": {
    "title": "Java và bảo mật",
    "status": "PUBLISHED",
    "tags": ["java", "security"]
  }
}
~~~

**Pros:** consumers do not need to fetch the source for each event; data matches the revision. **Trade-off:** larger messages in the broker, harder schema changes, easier to duplicate sensitive data; updating projections requires an explicit field allowlist.

**Option B — Event carries only key + revision:**

~~~json
{
  "eventType": "CourseChanged",
  "tenantId": "org-42",
  "courseId": "course-100",
  "revision": 18
}
~~~

**Pros:** small events, more stable schema; consumers fetch the current source. **Trade-off:** increases DB reads, source may already be at revision 19 when the consumer processes event v18, or the document may be deleted. Consumers need a **hydrate current state + apply latest revision** protocol, not mistaking the current read snapshot for exact historical data at revision v18.

### 16.2. Hint Notifications Work Only with a Reconstruction Path

If the browser only needs "data changed, GET again", a brief Pub/Sub notification may suffice. If the Search indexer must rebuild a new index from ordered history, an ephemeral hint is insufficient. Classify messages by **the consequence of loss**, not by whether the payload looks like a JSON event.

## 17. Schema Evolution: Source Changes Must Not Break Every Consumer

A MongoDB source may rename **title** to **displayName**; a CDC connector may add metadata; a domain event may evolve from v1 to v2. Every consumer needs a compatibility strategy.

### 17.1. Event Envelope Is Independent of Aggregate Version

~~~json
{
  "eventId": "evt-9002",
  "type": "CourseUpdated",
  "schemaVersion": 2,
  "tenantId": "org-42",
  "aggregateId": "course-100",
  "aggregateRevision": 19,
  "occurredAt": "2026-11-29T09:16:00Z",
  "payload": {
    "displayName": "Java bảo mật",
    "visibility": "PUBLIC"
  }
}
~~~

**`schemaVersion=2`** describes the payload **format**, whereas **`aggregateRevision=19`** tracks the **Course data mutation number**. Do not use `schemaVersion` as an ordering key.

### 17.2. Compatibility Rules

- Define **required/optional fields**, defaults, and null/missing rules.
- Use a schema registry or versioned JSON/Avro/Protobuf contracts when appropriate.
- Can a v1 consumer handle v2? If not, use multi-phase compatible deployments.
- If source CDC changes BSON/JSON types (String → UUID/ObjectId, timestamp seconds → millis), consumers must convert with verification.
- Never silently change the meaning of an old event type; consider a new event type/version.
- Keep event IDs, business IDs, and tenant IDs stable across migrations.
- Reprocessing/replaying historical data requires **decoders for older schemas** within the retention window.
- For breaking changes in projection mappings/analyzers, create a new index version, backfill, and switch the alias after catch-up.

### 17.3. Events Are Not a Place to Dump Secrets for "Consumer Convenience"

CDC can copy sensitive source fields that domain events do not need. Before publishing to a broker:

1. Select only necessary fields per data minimization.
2. Apply transport/storage security controls, TLS, credentials, and ACLs.
3. Enforce topic/channel/consumer-group permissions per service.
4. Mask/strip PII in logs, DLQs, metrics, and traces.
5. Design delete/retention policies for logs, snapshots, and backups; a source delete does not automatically erase old events.

If an event carries **`PRIVATE`** status, broker ACLs alone do not prove the projection API stopped serving old data. Read-side visibility validation and consumer lag monitoring are required.

## 18. Transaction and Consistency Guarantees Across Multiple Systems

A pipeline has at least these milestones:

~~~text
T0: MongoDB Course commit.
T1: CDC/outbox event published to broker.
T2: Consumer writes search index successfully.
T3: Search index refreshes, user queries see data.
~~~

**T0 ≠ T1 ≠ T2 ≠ T3.** Even when every step works properly, they can diverge in time. An API must not assert "Course was published so search always sees it immediately" if the pipeline has latency.

### 18.1. Guarantees at Each Point

| Boundary | What Can Be Guaranteed | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| Source transaction commit | Business mutation and outbox commit together if transaction is valid | Event is already in broker or search |
| Change stream receives event | Source write/change log is observed | Consumer has written read model |
| Broker publish ack | Broker confirmed per acks/durability config | All consumers have processed |
| Consumer poll/XREADGROUP | Worker received message | Side effect succeeded |
| Consumer XACK/offset commit | Progress recorded per group/consumer | External DB durability if code acks wrongly |
| Search index write ack | Search engine accepted operation per API | Document immediately searchable in all queries |
| Search refresh | Document can appear in search per NRT semantics | Source still permits access |

There is no **"end-to-end exactly-once across all NoSQL systems"** just from flipping a broker setting. You need transactional boundaries, idempotent consumers, and reconciliation per side effect.

### 18.2. Transactional Outbox Does Not Replace Access Control

An outbox ensures the event does not detach from the source commit within the transaction scope, yet a lagging consumer can still serve `PUBLISHED` data that was set to `PRIVATE` at the source. For content downloads or financial actions, continue verifying authorization and current state at the source.

## 19. Choosing Mechanisms by Criticality and Recoverability

There is no one-size-fits-all answer like "pick Kafka for everything" or "Redis Pub/Sub is fastest so it's enough". Start from **correctness if an event is lost**:

| Need | Usually Suitable Mechanism | Reason |
| --- | --- | --- |
| Browser shows "course updated" badge | Redis Pub/Sub, WebSocket/SSE notification | Lost hint can be fixed by refetching |
| Short-TTL cache invalidation with lazy refresh | Pub/Sub + TTL/periodic refresh | Missed notification does not stay stale forever under proper policy |
| Search index catching up to MongoDB quickly | MongoDB Change Streams/CDC + checkpoint/reconcile | Captures committed data; must handle oplog gaps |
| Multiple independent projections needing replay | CDC/outbox → Kafka-style durable topic | Retention, independent consumer groups, offset replay |
| Small/medium app queue already on Redis needing ack/reclaim | Redis Streams with proper persistence/retention | Stream IDs, consumer groups, pending list |
| Emit domain events tied to Course transactions | Transactional outbox → relay → broker | Avoids dual-write gap |
| Rebuild an entire new read model | Source snapshot + event catch-up | Event history may be insufficient under bounded retention |
| Syncing sensitive permissions/PRIVATE status | Durable change path + revision/delete + source authorization | Lost events can cause data leaks |
| Notify "worker should scan queue now" | Pub/Sub usable as a hint | Durable queue remains the source of work |
| Financial transactions across multiple DBs | Outbox/saga/ledger/idempotency | Do not rely on Pub/Sub or brokers as distributed ACID |

### 19.1. Design Questions to Answer Before Selecting

1. **Is losing an event acceptable?** If yes, what is the max stale time and self-healing mechanism?
2. **How long can a consumer be offline?** 1 minute, 1 hour, 1 week? Does actual log retention cover it?
3. **Who is responsible for replay?** Driver/connector, broker consumer, outbox relay, or reconciler?
4. **Is bootstrapping historical data needed?** If yes, how are snapshot consistency and cutover handled?
5. **Do multiple consumers need to read the same event independently?** How are groups/partitions/checkpoints organized?
6. **What level of ordering is required?** Per aggregate, tenant, partition, or system-wide?
7. **Can events arrive duplicated or late?** What is the idempotency/versioning approach?
8. **Are there DELETE/PRIVATE changes?** How do you stop delayed old events from resurrecting data?
9. **What if the broker loses history?** Is there a source of truth, reconciliation, full rebuild, and runbook?
10. **Who owns the schema and permissions?** Are data minimization, ACLs, retention, and tenant isolation enforced?

### 19.2. Simple Decision Tree

~~~mermaid
flowchart TD
    A["Data changes: need to notify consumers"] --> B{"Does losing notification cause business error?"}
    B -- "No, has refresh/reconcile" --> C["Ephemeral notification may fit"]
    B -- "Yes or unsure" --> D{"Is change tied to source commit?"}
    D -- "Yes" --> E["CDC/change stream or transactional outbox"]
    D -- "Explicit business event" --> F["Outbox/domain event producer with durable contract"]
    E --> G{"Multiple consumers need independent replay?"}
    F --> G
    G -- "Yes" --> H["Durable event log/broker + groups + retention"]
    G -- "No, source retention suffices" --> I["Direct CDC consumer + checkpoint/reconcile"]
    H --> J["Idempotent projection + ack/commit after success"]
    I --> J
~~~

This is a **selection guide**, not a substitute for operational testing. For instance, direct CDC may suffice for a small single consumer, while long recovery requirements can make a durable broker necessary. With Redis Streams, evaluate durability/retention per deployment rather than just seeing the word "Streams".

## 20. Monitoring Workflow: Observing Lag, Event Loss, and Drift

A pipeline can still return HTTP 200 on the source API while the Search or Graph projector has been stopped for hours. **Do not measure only "producer sent successfully"**; measure end-to-end:

~~~text
Source commit time:        T0
Outbox/CDC captured:       T1
Event acknowledged broker: T2
Consumer processed:        T3
Projection visible:        T4

Capture lag:       T1 - T0
Publish lag:       T2 - T1
Consumer lag:      T3 - T2
Read-model lag:    T4 - T0
~~~

All these lag timestamps must be measured with consistent **clock sources, timestamp semantics, and sampling**. Do not rely solely on client-supplied event **`occurredAt`** if clocks are unsynchronized. For a search index, **T3 (index write ack) can precede T4 (search refresh)**.

### 20.1. Key Metrics

| Metric | What Does It Warn About? |
| --- | --- |
| **Oldest unprocessed event age** | Oldest unprocessed event stuck in pipeline |
| **Checkpoint/resume position age** | Reader stopped or falling behind source |
| **Broker consumer lag** | Offset/message gap; combine with age and throughput |
| **Outbox pending count/age** | Relay failing to emit or confirm |
| **Redis Streams XPENDING counts/idle** | Pending entries not ACKed/reclaimed |
| **DLQ age/size** | Poison messages needing investigation/fix |
| **Duplicate/stale event rate** | Relays/retries/out-of-order exceeding expectations |
| **Version gap/revision drift** | Projection diverging from source of truth |
| **Consumer error/429/5xx** | Downstream overloaded or contract mismatch |
| **Log retention remaining** | Risk of losing replay capability before catching up |
| **Reconnect/resume failures** | Disconnects, invalid tokens, oplog lag |
| **Delete/PRIVATE propagation lag** | Risk of revoked data remaining visible |

**Consumer lag in record count alone is insufficient:** 10,000 records might be 1 second or 1 day of work depending on throughput and record size. Combine lag by **time**, bytes/s, retry count, PEL, and processing rate.

### 20.2. Illustrative SLOs

~~~text
Search indexing lag p95:     <= 10 seconds
Cache invalidation lag p95:  <= 3 seconds
Unprocessed event older 5m: trigger alert
DLQ active backlog:          trigger investigation
Unauthorized metadata leak:  zero accepted incidents
~~~

These are **example SLOs for discussion**, not fixed limits of MongoDB/Redis/Kafka. Set thresholds by risk level. For **PRIVATE/delete**, allowing any specific delay must be reviewed against system security requirements; where zero delay is required, **read current permissions from the source** or fail closed.

### 20.3. Metrics/Traces Must Not Leak PII

Do not put `tenantId`, `courseId`, email, or raw resume tokens into high-cardinality metric labels that risk data exposure. Log **eventId, hashed business key, event type/version, correlation ID, consumer group, sanitized partition/offset/checkpoint**, latency, and error classification; configure separate audit permissions when full data must be retained for investigation.

## 21. Recovery: Runbook After Consumer Down Longer Than Retention

Scenario: the search indexer stops for 2 days; upon restart, the MongoDB Change Stream reports it cannot resume from the token because history was truncated.

**Recommended runbook:**

1. **Confirm impact scope**: which consumer, from which revision/checkpoint, which tenant/index, and disconnection duration.
2. **Do not skip ahead to the latest token** and mark healthy if zero-loss guarantees are required.
3. **Protect sensitive data**: decide whether to temporarily block certain search/access paths or verify at the source on read, per policy.
4. **Create recovery source**: snapshot/backfill from the primary DB, using a version watermark or consistent snapshot mechanism.
5. **Catch up new changes** with proper ordering/IDs/tombstones and retry handling.
6. **Compare source and projection**: counts, sampled IDs, revisions, deletes, tenant visibility; detect drift.
7. **Switch traffic/alias or re-enable consumer** once the projection is proven sufficiently fresh/accurate.
8. **Review alert thresholds and log retention**: why offline exceeded the window; increase capacity/retention/recovery automation if needed.
9. **Document incident report and lessons learned**: checkpoint policy, recovery duration, duplicated side effects, security impact.

**Reconciliation is not running `SELECT COUNT(*)` and declaring correctness.** Having the same document count while one document is missing and one extra exists still yields equal counts; reconcile business keys/revisions/delete state and sample or hash/range compare by design.

### 21.1. When the DLQ Has a Poison Event

A record with a `schemaVersion` unsupported by the decoder or a document exceeding mapping limits can cause repeated failures:

- Do not retry schema-invalid payloads endlessly in a hot loop.
- Write to a **durable DLQ** with `eventId`, source position, error class, sanitized payload/reference, and timestamp.
- Decide **whether the checkpoint may advance past the failing event**: if it is a mandatory event for an aggregate, skipping can break correctness; the DLQ does not fix the projection by itself.
- After fixing the decoder/mapping, replay using the original `eventId`/revision.
- Monitor DLQ age and ensure retention covers repair time.

**Writing to the DLQ successfully before acking the source** is a necessary condition if policy allows quarantining poison events, yet transaction/ack boundaries must still be checked so neither the event nor the DLQ record is lost in a crash window. Do not treat "saved to DLQ" as "business side effect applied".

## 22. Security and Multi-Tenancy in the Change Pipeline

If a durable broker carries events from multiple organizations, topic/group access control is as important as DB read permissions:

- **Producer ACL:** only the service owning the data may publish to the corresponding topic/channel.
- **Consumer ACL:** the Search worker must not automatically have permission to read Analytics payment/PII data.
- **Payload minimization:** publish keys, revisions, and allowed fields; avoid full source BSON containing secrets.
- **Tenant isolation:** always validate tenant at source, event envelope, projection write, and consumer query.
- **Event provenance:** never accept a Pub/Sub JSON claiming `CourseDeleted` sent by an arbitrary client as valid proof.
- **Idempotency replay:** an eventId/aggregate key must never let a consumer apply side effects into a different tenant.
- **DLQ/storage encryption:** logs, snapshots, and backups hold copies of sensitive events.
- **Schema migration:** enforce compatibility and decoder fallbacks.
- **Revocation:** revoking user access must not rely solely on eventual-consistency pipelines if immediate denial is required.

### 22.1. Event Ordering and Access Rights

~~~text
v19: PUBLISHED -> PRIVATE (revokes access immediately at source)
v20: PRIVATE -> PUBLISHED (grants access again)

Consumer receives v20 before v19:
  if v19 applies later: search wrongly hides the newest state.

Consumer receives v19 before v20:
  if v19 is lost: search may temporarily expose the old state.
~~~

**Revision-based compare-and-set** and source verification help achieve the right final state. During lag windows, sensitive endpoints still need to check current permissions. Do not use non-durable Pub/Sub as the sole mechanism for propagating permission policies.

## 23. Tests More Important Than "Was the Message Received?"

Unit testing a handler that parses a JSON payload is necessary, yet it does not test crash windows, oplog retention, topic offsets, or Redis PELs. Test across boundaries:

| Test Layer | Goal | Scenarios |
| --- | --- | --- |
| **Schema contract** | Event v1/v2 and optional fields | Unknown version, missing tenantId, invalid revision |
| **Source transaction** | Course and outbox atomicity | Transaction rollback, duplicate eventId, revision conflict |
| **Change capture** | Resume/checkpoint | Reader restart, transient disconnect, invalid token |
| **Broker consumer** | Proper ACK/offset | Crash before/after side effect, rebalance, partial batch |
| **Redis Streams** | PEL/reclaim | Consumer crash before XACK, XAUTOCLAIM, trim |
| **Redis Pub/Sub** | No replay when offline | Subscriber disconnect, publish, reconnect |
| **Projection** | Idempotent/out-of-order | v18 after v19, duplicate evt, tombstone |
| **Bootstrap** | Snapshot/live cutover | Update/delete during backfill |
| **Security** | Tenant/visibility | Pub/Sub forged event, wrong-tenant message, PRIVATE |
| **Load/recovery** | Lag and resources | Long consumer outage, large backlog, downstream 429 |

### 23.1. Testing Pub/Sub Offline

~~~text
1. Subscriber A receives notification COURSE_CHANGED v17.
2. Disconnect A.
3. Publisher sends v18 to Redis Pub/Sub.
4. Reconnect A.
5. Verify A does NOT receive v18 merely by reconnecting.
6. A fetches current state from source/repair path.
~~~

**Expectation:** losing notifications is expected behavior of the model, not a bug in the test. If business rules cannot tolerate it, switch channels or add a durable event path.

### 23.2. Testing Durable Stream Crash After Side Effect

~~~text
1. XADD/produce event E18.
2. Worker receives E18.
3. Worker updates search projection v18.
4. Kill worker before XACK/offset commit.
5. Worker restarts/reclaims.
6. E18 may be processed again.
7. Search holds exactly one document at revision 18.
~~~

**Expectation:** duplicate events do not produce duplicate projections; checkpoints are updated properly after success. With external versioning that rejects equal versions, the handler must recognize equal-version duplicates appropriately rather than retrying conflicts forever.

### 23.3. Testing Out-of-Order and Delete

~~~text
Source:
  E18 = CoursePublic
  E19 = CoursePrivate

Consumer:
  processes E19 first, removes from public index;
  reprocesses E18 afterward.

Expectation:
  document must not reappear.
~~~

Also test when **tombstones have passed the search engine's retention window**, or when rebuilding a new index without delete watermarks. Do not test only within a few seconds right after DELETE.

### 23.4. Testing Snapshot/CDC Race

~~~text
Backfill reads Course v17.
Source updates v18.
Live worker writes v18.
Backfill writes v17 afterward.

Expectation: search v18 still wins.
~~~

Also test source DELETE during backfill and expired event logs requiring re-snapshot. Testing only small happy-path datasets easily misses races that surface when scanning millions of documents.

### 23.5. Never Test Destructive Failures on Production

Integration/fault tests require a test environment with Redis persistence/replicas, a MongoDB replica set, and sufficiently equivalent broker configuration to reproduce issues. Do not kill production databases or alter real cluster log retention merely to verify behavior. Isolate test data, topic namespaces, and secrets under least privilege.

## 24. Troubleshooting Table

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| MongoDB change stream receives no events | Not on appropriate replica set/sharded deployment, wrong permissions/watch namespace, uncommitted writes | Verify deployment, permissions, watch scope, read preference/server config |
| Resuming from old token errors | Oplog history truncated, namespace invalidated, or corrupt token | Classify error; backfill/rebuild instead of skipping |
| Change stream receives update but fullDocument is newer | UPDATE_LOOKUP fetches current document after another change | Use revision/patch event semantics, pre/post images when supported |
| Consumer sees only new data, missing all old data | Snapshot not bootstrapped | Snapshot + catch-up with watermark |
| Redis Pub/Sub offline subscriber misses messages | Channel has no history | Accept hint + repair or use a durable stream |
| XADD succeeds yet failover loses entries | Redis persistence/replication/ack durability config insufficient | Review AOF/RDB, replication/failover, and RPO |
| Redis Streams PEL grows endlessly | Worker crash, forgot XACK, missing reclaim, poison event | XPENDING/XAUTOCLAIM, DLQ, retry policy |
| Redis Stream trimmed before consumer reads | Retention too short or misconfigured trimming | Extend retention, increase capacity, snapshot/reconcile |
| Kafka consumer receives record again after restart | Offset committed after side effect; crash before commit | Design idempotent/versioned consumer |
| One event stalls an entire Kafka partition | Poison message, unclassified error handling | DLQ/recovery with responsible checkpoint policy |
| Analytics sees only part of messages when sharing group with Search | Two workloads in the same consumer group split partitions | Independent groups per projection |
| Events arrive in order yet search updates out of order | Parallel workers finishing out of order | Revision/CAS, per-key serialization |
| CourseDeleted emitted yet search still shows it | Consumer lag, skipped/failed delete, replay bug | Measure delete lag, reconcile, and check source authorization |
| Outbox pending grows continuously | Relay failing, broker down, lease/retry bug | Monitor pending age, bounded retries, backpressure |
| Source commits yet no outbox record exists | Outbox written outside transaction or missed code path | Atomic transaction + coverage tests |
| Consumer lag is 0 yet data is wrong | Premature checkpoint, projection mapping bug, or stale event | Revision reconciliation, DLQ audit, repair |
| Backfill resurrects old documents | Snapshot v17 written after event v18/v19 | Conditional version + tombstone watermark |
| CDC payload structure change crashes consumer | Breaking schema change, incompatible decoder | Versioned schema, rollout, DLQ/replay |
| Dashboard shows event count without seeing slowness | Missing age/oldest-event metrics | Add end-to-end lag, p95/p99 freshness |
| Event topic contains unneeded PII | Full raw CDC payload forwarded | Projection whitelist, ACL, retention, scrub logs |

### 24.1. A Consumer Cannot Be Measured Healthy Merely Because the Process Is Running

A worker can be **alive** and still polling the broker while every event goes to DLQ, projections are rejected due to mapping errors, or checkpoints advance before side effects succeed. Health must reflect **useful progress**:

- How many events were applied successfully recently?
- Are event age/oldest lag decreasing?
- Is the last successful projection revision close to the source?
- Are DLQ/retry backlogs being resolved?
- Are any private/deleted items being resurrected?

**Liveness and correctness are two different metrics.**

## 25. Change Pipeline Design Checklist

- Distinguished **CDC/source change**, **domain event**, **command**, and **ephemeral notification**?
- Know whether the detection channel is **Mongo Change Stream, CDC connector, or application outbox**?
- Identified **source of truth** and transaction boundaries?
- Is event loss permitted; if so, what is the repair mechanism and max stale time?
- Does the broker/stream have suitable **persistence, retention, replication, and acknowledgement policies**?
- What is the longest consumer downtime; does the log have enough replay window?
- Do MongoDB Change Streams have the right deployment/permissions and resume policy?
- Checkpoints/resume tokens/offsets **never committed before side effect success**?
- Consumer groups properly separated per workload/independent projection?
- Redis Pub/Sub used only for hints/UI or loss-tolerant use cases?
- Redis Streams has **XACK, XPENDING/XAUTOCLAIM, trimming, DLQ** strategies?
- Kafka partitions/keys preserve the required **ordering scope**?
- Events properly define **`eventId`, `tenantId`, `aggregateId`, `revision`, `schemaVersion`**?
- Solutions in place for **duplicates/retries/out-of-order** per side effect?
- DELETE/PRIVATE handled with tombstones/watermarks to prevent stale resurrection?
- Initial snapshot/backfill and **catch-up** ready if rebuilding from scratch?
- When log history expires, is there a **gap detection + reconciliation** runbook instead of skipping?
- Outbox written **atomically** with primary DB changes in a real supported transaction?
- Relay handles **publish success followed by crash before checkpoint**?
- Retry/backoff limits, transient vs. poison error handling, and durable DLQ?
- Schema evolution contracted for v1/v2 and historical data replay?
- Events, logs, DLQs, and snapshots contain only needed fields without leaking PII?
- Topic/stream/tenant permissions checked at producers/consumers?
- Monitoring for **end-to-end lag, oldest event, PEL, pending outbox, drift, DLQ**?
- Tested outages, consumer restarts, snapshot/update/delete races, duplicates/out-of-order, and recovery?
- Never confuse **broker ACK** with **projector processed**, or **index write ACK** with **search-visible**?

## 26. Common Misconceptions

**"CDC and Change Streams are two completely separate technologies."** No. A database's change stream can be one implementation of CDC; CDC is the broader concept.

**"A CDC record equals a CoursePublished domain event."** No. CDC may only be a status field update; domain semantics require an app contract.

**"An event stream is always durable."** No. Events can flow over non-retaining Pub/Sub; durability belongs to the transport/storage and its configuration.

**"MongoDB change stream resume tokens can be reused forever."** No. Resuming depends on the corresponding log remaining and stream validity.

**"Just watching MongoDB makes courses from last month appear in a new index."** No. Snapshot/backfill is required.

**"Enabling a change stream and scanning the database never loses or duplicates events."** No. Snapshot/stream handoffs need watermarks and race handling.

**"Redis Pub/Sub PUBLISH returning the subscriber count means all subscribers succeeded."** No. There is no default processing ACK/replay.

**"Putting an eventId in Pub/Sub JSON creates replay."** No. Without history storage, `eventId` is just data inside the message.

**"Redis Streams XADD automatically prevents event loss across all failovers."** No. It depends on persistence/replication and RPO.

**"Redis Streams XACK deletes the record from the stream."** No. `XACK` confirms within the consumer group; the entry remains until trimmed/deleted.

**"Just using XREADGROUP with `>` reprocesses all pending entries."** No. Pending/reclaiming needs a separate protocol.

**"Kafka commit offset means Elasticsearch durably wrote it."** Only if code tied the order/contract properly; committing an offset itself does not inspect external DBs.

**"Kafka exactly-once automatically covers MongoDB/Redis/Neo4j."** No. Guarantees have scope; external side effects must be idempotent/reconciled.

**"Every Kafka consumer in one group receives all events."** No. Consumers in the same group share work across partitions.

**"Kafka guarantees global order across all partitions."** No. Ordering is per-partition.

**"Having an aggregate revision guarantees events arrive in order."** No. Revisions help **detect/handle** out-of-order events; they do not force the transport to deliver in order.

**"Using timestamps as versions always resolves races."** No. Clock skew, resolution, and write/receipt timing can break it.

**"Once deleted from the index, old events can never resurrect a document."** No. Durable tombstones/watermarks and proper versioning are required.

**"Transactional outbox means broker publish is also inside the MongoDB transaction."** No. Outbox is only atomic at the source; relaying happens post-commit.

**"The relay cannot publish duplicates if an outbox is used."** False. Crashing after broker ACK but before checkpointing can produce duplicates.

**"An event sent to the DLQ means the business action was performed."** No. A DLQ merely holds errors for intervention; correctness still requires repair.

**"Consumer lag equals 0 means the search index is right."** No. Premature checkpoints, skipped poison events, or stale versions may have been applied.

**"Equal read counts prove the projection is right."** No. Missing and extra items can cancel each other out.

**"Source deletion also removes data in brokers/snapshots."** No. Retention/erasure on copies requires separate planning.

**"SSE Last-Event-ID automatically recovers lost Redis Pub/Sub events."** No. The server must keep corresponding history to replay.

**"Just adding more consumer workers fixes any lag."** No. Sink DBs, hot partitions, ordering, pools, and rate limits can be bottlenecks.

## 27. Scenario Exercises

**Q1 — Classification.** A Java service listens to a MongoDB Change Stream to detect title changes. Is this CDC, a domain event, a durable broker, or an ephemeral notification? Can it belong to multiple categories?

**Q2 — Domain semantics.** MongoDB CDC emits a record updating status DRAFT → PUBLISHED. Why shouldn't every similar update automatically be treated as a `CoursePublished` domain event without a business contract?

**Q3 — Redis Pub/Sub offline.** A subscriber disconnects for 15 minutes while a producer PUBLISHes 100 notifications. After reconnecting, can it receive the 100 old notices?

**Q4 — SSE Last-Event-ID.** A WebSocket/SSE gateway merely forwards Redis Pub/Sub, yet the frontend sends `Last-Event-ID` on reconnect. Will it replay lost events?

**Q5 — Source snapshot.** A new index is created after MongoDB already has 10 million Course documents. Can watching only from index creation rebuild the entire index?

**Q6 — Oplog retention.** A MongoDB indexer goes down longer than log retention. `resumeAfter` with the old token fails. Should you discard the token and start at current time so the pipeline turns green immediately?

**Q7 — Full document lookup.** MongoDB `UPDATE_LOOKUP` for update event v18 returns a document already at revision v19. Why, and which version should the consumer record?

**Q8 — CDC vs. event stream.** A Debezium connector reads database logs and publishes change records to Kafka. Which mechanism is CDC, and which is the durable event stream?

**Q9 — Kafka group.** Search and Analytics share the same consumer group. Analytics misses some events that Search sees. Why?

**Q10 — Kafka partition order.** A producer sends Course v18 and v19 to different partitions because the key changed. Is the consumer guaranteed to apply v18 before v19?

**Q11 — Kafka offset.** A worker updates search successfully and crashes before `commitSync`. What happens after restart and what property must the consumer have?

**Q12 — Early commit.** A worker commits its offset right after polling before writing to search. It crashes. What is the risk?

**Q13 — Redis XACK.** A worker runs `XREADGROUP`, updates search successfully, and runs `XACK`. Does `XACK` delete the stream entry?

**Q14 — Pending Redis entry.** A worker crashes after `XREADGROUP` but before `XACK`. A new consumer only calls `XREADGROUP` with `>`. Does it automatically receive that pending entry?

**Q15 — Redis durability.** An app uses `XADD` for critical events, yet Redis lacks proper persistence. Does `XADD` returning success suffice to conclude a power outage will not lose events?

**Q16 — Dual write.** An API updates MongoDB and then sends to Kafka. What does a crash between the two steps do? How does transactional outbox help?

**Q17 — Relay duplicate.** An outbox relay publishes an event to the broker successfully and crashes before marking SENT. On restart, what can happen?

**Q18 — Outbox transaction.** A developer inserts the outbox first, commits, then updates Course outside the transaction and the update fails. Is this the right pattern?

**Q19 — Checkpoint.** A change stream consumer saves the resume token first and then updates Elasticsearch. The process crashes between the two commands. What is the risk?

**Q20 — Parallel processing.** A consumer processes record offsets 100, 101, 102 in parallel. Offset 102 finishes first; 101 errors. Should it checkpoint past 102?

**Q21 — Revisions.** Course v18 then v19. Worker v19 writes first; slow worker v18 writes afterward. Which solution protects the final state?

**Q22 — Delete.** v19 removes a course from the public index; later replaying v18 makes the document reappear. How do you protect long-term?

**Q23 — Backfill race.** A snapshot job reads v17, an event consumer writes v18, and the snapshot job arrives late to write v17. What is needed?

**Q24 — Schema version.** An event has `schemaVersion=3` and `aggregateRevision=100`. Which field checks the decoder, and which orders the business aggregate?

**Q25 — PII.** A CDC connector publishes the entire MongoDB document containing emails and internal notes to a shared broker topic. What are the risks and fixes?

**Q26 — Cache invalidation.** An application tolerates up to 30 seconds of cache staleness with a matching TTL and uses Pub/Sub for early invalidation. Can this be appropriate?

**Q27 — Authorization.** A Course switches to `PRIVATE` in the primary DB, while the search index lags by 5 seconds. The download endpoint trusts the search hit alone. Is this right?

**Q28 — End-to-end lag.** Outbox relay publishes in 20 ms, yet the search consumer waits 15 minutes and refreshes afterward. Does an SLO of "publish latency under 100 ms" prove the UI is up to date?

**Q29 — DLQ.** A consumer moves a mapping-error event to the DLQ, ACKs the source, and continues. Why shouldn't the projection be marked correct just because of the DLQ?

**Q30 — Recovery.** Kafka retention only holds 2 days, yet a consumer is down for 1 week. What is the recovery path when the needed records are gone?

**Q31 — Kafka exactly-once.** A system uses Kafka transactions for producers, while the consumer still updates Neo4j outside Kafka transactions. Can you claim exactly-once across both?

**Q32 — Redis Streams vs. Pub/Sub.** A team needs multiple consumers in a group sharing work, ACKing after processing, and recovering crashed workers. Which Redis feature fits better and what config is needed?

**Q33 — Native change stream.** Two consumers directly watch a MongoDB change stream, each with its own resume token. How do you avoid one lagging consumer losing resume capability?

**Q34 — CDC polling.** A job uses `updatedAt > lastSeen` to sync, yet the source hard-deletes a record. Why can it miss the delete operation?

**Q35 — Consumer lag.** The dashboard reports consumer lag=0, yet search contains wrong-revision data. What could have happened?

**Q36 — Event ordering.** Why can't `eventId` and timestamps replace `aggregateRevision` or a source ordering key by default?

### Suggested Answers

1. MongoDB Change Streams is a **native change-stream API** and can be used as a **CDC source**; it is not an infinitely retained broker itself, and records are not domain events by default.
2. CDC sees a **storage update operation**, which could stem from a migration, manual repair, or another workflow; a domain event requires clearly defined business meaning/cause and commit boundaries.
3. **No.** Pub/Sub usually sends only to connected subscribers; there is no historical log to replay when a subscriber reconnects.
4. **No.** `Last-Event-ID` only enables replay when the gateway/server keeps durable history by ID; merely forwarding Pub/Sub is not enough.
5. **No.** A live change feed only holds changes within its watch window; you need a source snapshot/backfill and properly sequenced catch-up changes.
6. **No if zero-loss is required.** Detect the gap, snapshot/rebuild/reconcile, catch up to the right watermark, and only then mark the pipeline healthy.
7. `UPDATE_LOOKUP` can read the **current state after the event**, not an immutable v18 snapshot. Identify the actual document's revision and use version-aware processing or proper event payloads/pre-images.
8. **Debezium/log reader is CDC**, while the Kafka topic is the configured durable event stream channel. The CDC record and event log message may carry the same payload yet play different roles.
9. Within the same group, partitions are **distributed** among consumers. Use separate groups so each projection receives the whole topic per retention/assignment.
10. **No.** Kafka ordering is per-partition; pick a stable key per aggregate and handle revisions when needed.
11. The record may be replayed; the index writer must be **idempotent/version-aware** using business ID, `eventId`/revision.
12. The offset overtakes actual processing; a crash can prevent the record from **being reprocessed** by the group, risking lost side effects.
13. **No.** `XACK` marks acknowledged in the group; the entry stays in the stream until trimmed/deleted.
14. **Not by default.** Pending items must be inspected via PEL/reclaim, e.g., `XPENDING`/`XAUTOCLAIM` per Redis version/idle threshold.
15. **No.** Redis persistence/replication/failover/ack configs with suitable RPO are required; `XADD` replying alone is insufficient against all failures.
16. The source committed yet the event was not published, causing desync. **Outbox writes the change and event in the same source transaction**, and the relay publishes post-commit.
17. The event may be published **again**. Consumers need dedup/idempotency rather than assuming an exactly-once relay.
18. **No.** Outbox and business change must be inside the same source-supported transaction; otherwise phantom events or lost events occur.
19. The checkpoint was saved too early; a crash prevents event replay while search remains un-updated. Place checkpoints after success and prepare for duplicate retries.
20. **No** if 101 is unfinished: checkpointing past it creates a gap. Track contiguous progress per partition/stream and handle partial failures.
21. Use a monotonically increasing **`aggregateRevision`**, conditional compare-and-set/external versioning, and deterministic search IDs. Older events cannot beat newer revisions.
22. Use **durable delete watermarks/tombstones**, source-state verification, and replay/reindex protocols; do not rely solely on temporary search-engine version metadata.
23. Use version-aware snapshot writes and live catch-up with watermarks; apply snapshots only if not older than the current revision.
24. **`schemaVersion`** selects decoder/schema compatibility; **`aggregateRevision`** orders changes within an aggregate.
25. Risk of leaking PII across brokers, logs, DLQs, and backups. Whitelist projection fields, mask/strip data, use TLS/ACL, and enforce retention/deletion policies.
26. **Possibly.** Pub/Sub only accelerates refreshes while TTL/repair protects against lost notifications; verify the actual stale window meets requirements.
27. **No.** Search is an eventual projection; downloads must verify current permissions/state at the source of truth or an access system with fitting guarantees.
28. **No.** Publish latency measures T1/T2; users see data after consumer apply and refresh T4. Measure end-to-end source-to-visible lag.
29. The DLQ holds failing messages for repair; **it does not apply the projection**. Reprocess or enforce consistency/fail-safe handling before marking correct.
30. Must **rebuild from a source snapshot**, replay any remaining log if available, handle revisions/deletes, and reconcile; do not reset offsets and pretend no data was lost.
31. **No.** Kafka transactions guarantee only within configured Kafka scope; Neo4j side effects outside the transaction need idempotency/`operationId`/reconciliation.
32. **Redis Streams** fits better: `XREADGROUP`/`XACK`/PEL/reclaim, provided persistence, retention, failover, bounded consumers, and DLQs are configured properly.
33. Monitor lag/oldest event per consumer, enlarge the oplog window if needed, or export to a durable broker with appropriate retention and recovery/reconcile. Each consumer's resume token still has limits.
34. Hard deletes remove records, leaving no row with a newer `updatedAt` for polling to see. You need soft-delete/tombstones, CDC logs, or a guaranteed delete feed.
35. Commits/checkpoints may have happened before apply, poison events skipped, schema/mapping wrong, events lost between snapshot/live, stale versions applied, or deletes resurrected; reconcile by IDs/revisions/deletes.
36. **`eventId`** identifies a message; **timestamps** suffer clock skew and resolution limits. `aggregateRevision`/log positions provide clearer ordering contracts within their scope.

## Takeaways

**Change streams, CDC, event streams, and ephemeral notifications describe different layers and guarantees.** A change stream is a way to observe changes from a database; CDC is a technique for capturing committed changes; a durable event stream is a channel retaining records with retention/checkpoints/replay; Redis Pub/Sub is an example of ephemeral notifications that can be lost when subscribers are offline. In a Java application combining MongoDB, Redis, Cassandra, Neo4j, and a search index, identify upfront the **source of truth, commit points, acceptable data loss, replay capability, event identity/version, and recovery time**. For critical updates, you typically need **outbox or checkpointed CDC, durable transport where appropriate, idempotent/version-aware consumers, snapshot + catch-up, delete tombstones, and reconciliation**. Finally, measure **source-to-visible lag**, enforce event/tenant permissions, and test crashes/reconnects/replays instead of declaring success just because a publisher or consumer received a message.

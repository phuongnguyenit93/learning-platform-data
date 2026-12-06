# Change Ordering by Key or Partition

## Learning Objectives

After this lesson, you can:

- Distinguish **global total order**, **per-partition order**, **per-business-key order**, and **causal order** in data-change pipelines.
- Explain why Kafka, Change Data Capture (CDC), Redis Streams, DynamoDB Streams, or other change feeds **do not automatically create a unified order across all entities and NoSQL stores**.
- Choose a **partition/routing key** aligned with the boundary where ordering must be preserved, and understand the impact of increasing partition counts, changing keys, or migrating producers.
- Build an event envelope carrying `eventId`, `aggregateKey`, `sourceVersion`, `operation`, `sourceCommitPosition`, and metadata for retries/replays.
- Design **source-side sequences/versions**, transactional outbox, snapshot + live changes, conditional writes, tombstones, and reconciliation to prevent older updates from overwriting newer ones.
- Understand Kafka producer ordering, consumer group rebalances, parallel workers, **contiguous per-partition** offset commits, and the risk of async tasks completing after subsequently dispatched ones.
- Write Java 17 code with Kafka Consumer and a version-aware event-applying adapter, distinguishing idempotent replays, gaps, conflicts, timeouts, and unknown outcomes.
- Test out-of-order arrivals, duplicate delivery, retries after timeout, delete resurrection, repartitioning, partial batches, snapshot cutovers, and lag.

## 1. Problem Statement: All Events Processed, Yet Final State Is Still Wrong

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications connect to MongoDB, Redis, Cassandra, Neo4j, and other NoSQL models, evaluating indexes, transactions, consistency, scaling, and failures. The **Change and Data Synchronization** chapter addresses capturing changes from a source and updating projections/caches/search/read models in other stores.

Consider an order in MongoDB:

~~~text
Order shop-a/o-117

10:00:00  version 7: CREATED
10:00:02  version 8: PAID
10:00:03  version 9: REFUNDED
~~~

Redis and Elasticsearch destinations are updated by Java workers. If network or thread scheduling causes:

~~~text
Worker A: receives event v7 -> slow
Worker B: receives event v8 -> writes successfully
Worker C: receives event v9 -> writes successfully
Worker A: retries event v7 -> overwrites destination state

Final state at destination: CREATED (wrong)
Authoritative state: REFUNDED (right)
~~~

**Having all three events does not mean they were applied in the right order.** Ordering guarantees must be defined for the exact scope (per key/per partition) across producers, brokers, consumers, retry queues, and sinks.

### 1.1. Core Message

> A system can preserve record order **within a partition**, yet still corrupt the order **of a single entity** if that entity is spread across multiple partitions, independent workers, or retry paths lacking version guards.

Conversely, if every event for the same entity carries a trustworthy sequence and the sink rejects stale version writes, the application can achieve **final-state convergence** even when transport and processing are not strictly sequential. Distinguish **applying every transition** from **converging the projection to the latest state**: the two goals may demand different strategies.

### 1.2. Simplified Model

~~~mermaid
flowchart TB
    A[(MongoDB source of truth)] --> O[Transactional outbox / CDC]
    O --> P[Partition routing by aggregateKey]
    P --> K1[Partition 0]
    P --> K2[Partition 1]
    P --> K3[Partition 2]
    K1 --> W1[Java consumer lane 0]
    K2 --> W2[Java consumer lane 1]
    K3 --> W3[Java consumer lane 2]
    W1 --> S[Version-aware sink]
    W2 --> S
    W3 --> S
    S --> R[(Redis / Search / Cassandra / Neo4j projection)]
    S --> C[Checkpoint + retry/DLQ + reconciliation]
~~~

The diagram does **not** claim an ACID transaction spanning all stores. Transactional outbox solves atomicity between the **business mutation and outbox record in the supported source**, while updating sinks remains asynchronous projection.

## 2. Exactly Which "Order" Is Guaranteed?

### 2.1. Four Types of Order

| Type | Definition | Example | Limitation |
| --- | --- | --- | --- |
| **Global total order** | Every event in the set is placed in one single sequence | A single-partition log | Bottlenecks and does not auto-extend to other stores |
| **Per-partition order** | Records in the same partition have sequential offsets/positions | Kafka partition 3, offsets 40, 41, 42 | Defines no order relative to partition 4 |
| **Per-key order** | All changes of the same aggregate follow one valid sequence | Order o-117: v7 → v8 → v9 | Needs proper routing/versions/consumers; not inferred across partitions |
| **Causal/happens-before** | A precedes B by defined causal relationship | PaymentConfirmed leads to ShipmentCreated | May span aggregates/streams and require separate orchestration |

**Per-partition order** can implement **per-key order** when all events of a key route to one stable partition and every stage preserves order. The converse is false: one partition holds many keys; the log order of different keys does not necessarily equal business causal order.

### 2.2. A Partition Does Not Create "Business Order" Once Producers Are Wrong

~~~text
MongoDB source commits:
  v8 at T1
  v9 at T2

Two independent producers:
  producer B publishes v9 first
  producer A publishes v8 later

Broker partition log:
  offset 100: v9
  offset 101: v8
~~~

The broker faithfully preserves the **order appended to the partition**, which is not the source commit order. If event publishing has concurrency, Kafka offset order may reflect **publish order**, not business logic order.

To protect source order, you need source-assigned versions/transaction positions and compatible producer/dispatcher strategies; **merely setting the same `key` on two Kafka records is not enough**.

### 2.3. "Per-Key" Must Specify Which Key

Example order service:

~~~text
tenantId=shop-a
customerId=c-99
orderId=o-117
paymentId=p-888
~~~

You can group by:

- `orderKey = tenantId + ":" + orderId` to protect **each order's** state.
- `customerKey` to serialize updates to **total credit/customer balance**.
- `paymentKey` to update **one payment**.
- `warehouseKey` for **one warehouse's** inventory.

No single key choice preserves all invariants automatically. If a money transfer between two accounts updates **two account keys**, per-account order alone does not create an atomic cross-account transfer.

### 2.4. Log Order, Processing Order, and Destination Commit Order

~~~text
Log:        v10 -> v11 -> v12
Start work: v10 -> v11 -> v12
Finish:     v11 -> v12 -> v10
Sink:       v11 -> v12 -> v10  (wrong if ordinary overwrite)
~~~

Three distinct orders:

1. **Record append/consume order**.
2. **Task start/completion order**.
3. **Durable mutation order at the sink**.

Every asynchronous step can decouple them. To ensure final correctness, **serialize per-key writes** or **fence stale writes at the sink via version/condition**, ideally combining both.

### 2.5. Event Order Differs from Wall-Clock Time

An event has:

~~~json
{
  "eventId": "evt-900",
  "aggregateKey": "shop-a|order:o-117",
  "sourceVersion": 9,
  "occurredAt": "2026-11-29T10:00:03.000Z",
  "publishedAt": "2026-11-29T10:00:05.000Z",
  "consumedAt": "2026-11-29T10:00:08.000Z"
}
~~~

Timestamps help measure lag, yet **cannot serve as a general version** across multi-producer clock skew, equal timestamp precision, late events, or restores. Use a **monotonic sequence/version tied to the aggregate at the source** whenever business logic needs to compare newer/older updates.

## 3. Event Envelopes Must Carry Enough Information to Decide Order

### 3.1. Recommended Structure

~~~json
{
  "eventId": "01J7-evt-009",
  "aggregateType": "Order",
  "tenantId": "shop-a",
  "aggregateId": "o-117",
  "aggregateKey": "shop-a|Order|o-117",
  "sourceVersion": 9,
  "eventType": "OrderRefunded",
  "schemaVersion": 2,
  "sourceCommitPosition": "opaque-source-position",
  "sourceCommittedAt": "2026-11-29T10:00:03Z",
  "payload": {
    "status": "REFUNDED",
    "refundAmountMinor": 129900
  }
}
~~~

`sourceCommitPosition` is a source-specific **opaque** identifier; never parse or compare it across MongoDB, Kafka, Redis, and Cassandra. `sourceVersion=9` applies **to order o-117**, not implicitly to the 9th version of the entire database.

### 3.2. Field Meanings

| Field | Role |
| --- | --- |
| `eventId` | Dedup/retry, DLQ, audit, correlation |
| `aggregateKey` | Partition/lane routing, ordering unit |
| `sourceVersion` | Detecting stale, duplicate, or gapped events per aggregate |
| `eventType` | Determining mutation and transition semantics |
| `schemaVersion` | Selecting deserializer/upcaster |
| `sourceCommitPosition` | Snapshot/CDC checkpoint within the matching source domain |
| `sourceCommittedAt` | Measuring lag; does not replace sequence |
| `payload` | New snapshot or delta, with distinct contracts |

Having only a random `eventId` without `aggregate`/`sourceVersion` lets you deduplicate the same event, yet **leaves you unable to tell in what order two different events modified the same entity**.

### 3.3. Identity Stability Across Replays

~~~text
First delivery:
  eventId = evt-900, aggregateKey = shop-a|Order|o-117, version = 9

Replay after failure:
  eventId = evt-900, aggregateKey = shop-a|Order|o-117, version = 9
~~~

Do not generate a new event ID on **each retry** of the same business event. Consumers must distinguish **same-event replay** from **a new event with identical content**.

### 3.4. Snapshot Payloads and Delta Payloads Have Different Semantics

**Full-state event**:

~~~json
{
  "eventType": "OrderStateChanged",
  "sourceVersion": 9,
  "payload": {
    "status": "REFUNDED",
    "totalAmountMinor": 129900,
    "refundedMinor": 129900
  }
}
~~~

If v8 is lost yet v9 is a **full snapshot**, a projection can update directly from v7 to v9 after verifying versions, provided the business/read-model contract allows skipping intermediate transitions.

**Delta event**:

~~~json
{
  "eventType": "BalanceDebited",
  "sourceVersion": 9,
  "payload": {
    "deltaMinor": -5000
  }
}
~~~

With deltas, skipping v8 and applying v9 loses an adjustment. You must preserve a **contiguous sequence**, detect gaps, and replay/snapshot-repair; never allow "keep only the highest version" when invariants depend on every addition/subtraction.

### 3.5. Versions Are Only Trustworthy If Assigned Properly by the Source

A safe way is assigning the version inside the **same conditional transaction/mutation** updating the aggregate:

~~~text
read current version = 8
condition version == 8
update entity version = 9
insert outbox event (aggregateKey, version=9)
commit both at authoritative source
~~~

If two workers both compute `v9` without proper compare-and-set/transactions, they can produce duplicate versions with **different payloads**. A consumer detecting `same version, different fingerprint` must treat it as a **data conflict**, never arbitrarily picking whichever arrived later.

## 4. Diagram of Boundaries Where Ordering Can Break

### 4.1. A Single Consumer Thread Is Not Enough When Source Publishers Run in Parallel

~~~mermaid
flowchart LR
    S[(Source version order)] --> P1[Producer A]
    S --> P2[Producer B]
    P1 --> B[Broker partition]
    P2 --> B
    B --> C[One consumer thread]
    C --> D[(Sink)]
~~~

A consumer can preserve only the **order of records it received**, not undo source commit inversions caused by concurrent producers. Fixing this requires `sourceVersion`, source ordering/dispatchers, or version guards.

### 4.2. Risk Points

1. **Source:** two concurrent updates assigned wrong versions or transaction missing outbox.
2. **CDC/publisher:** multiple processes publishing the same aggregate on independent schedules.
3. **Broker:** same key changing partitions due to routing/partition count changes; multiple topics lack total order.
4. **Consumer:** processing multiple records of one partition using parallel futures.
5. **Batcher:** sending batch B before A, or callback B completing before A.
6. **Retry:** older event sent to a delay queue and reaching destination after newer event.
7. **Sink:** ordinary upsert lacking CAS/version guard.
8. **Migration:** old snapshot/backfill writing after newer live event.
9. **Rebalance/failover:** old worker still holding in-flight I/O while new worker processes the partition.
10. **Restore:** projection restored from an old snapshot then consuming an insufficiently replayed log.

### 4.3. Three Complementary Defense Layers

~~~text
Source:    trustworthy aggregateVersion + atomic outbox
Transport: stable partition routing + ordered dispatch per key
Sink:      conditional/version-aware mutation + repair
~~~

Do not rely on a single layer. When **conditional writes at the sink** are unavailable, minimize reordering sources and document guarantee limits; strict version fences cannot be created with `Thread.sleep`.

## 5. Kafka: Partition Key Determines Log Ordering Scope

### 5.1. One Topic Has Multiple Partitions

~~~text
orders-changes:
  partition 0: [o-117 v7][o-117 v8][o-117 v9]
  partition 1: [o-552 v3][o-552 v4]
  partition 2: [o-003 v1][o-003 v2]
~~~

Kafka provides **offset order within a partition**. It **does not provide global total order** between partitions 0 and 1. Even if two records have different timestamps, you cannot merge offsets from two partitions to deduce total business order.

### 5.2. Setting Message Keys from Aggregate Keys

~~~java
import org.apache.kafka.clients.producer.ProducerRecord;

String topic = "orders-changes";
String key = tenantId + "|Order|" + orderId;
String payload = serializedEventJson;

ProducerRecord<String, String> record =
    new ProducerRecord<>(topic, key, payload);
~~~

This is the standard way to keep messages with the same key **routed to the same partition** as long as producer, partitioner, and topic topology stay consistent. **It is not guaranteed forever** if partition counts/partitioners change or producers use custom routing. Verify key encoding is collision-free and both snapshot publishers and live publishers use **the same policy**.

### 5.3. Producer Configs That Help Reduce Internal Reordering

~~~java
import java.util.Properties;
import org.apache.kafka.clients.producer.ProducerConfig;

Properties producerProps = new Properties();
producerProps.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
        "kafka.example.test:9092");
producerProps.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        "org.apache.kafka.common.serialization.StringSerializer");
producerProps.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        "org.apache.kafka.common.serialization.StringSerializer");
producerProps.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");
producerProps.put(ProducerConfig.ACKS_CONFIG, "all");
producerProps.put(ProducerConfig.RETRIES_CONFIG,
        String.valueOf(Integer.MAX_VALUE));
// Max in-flight and idempotence behavior must be checked per Kafka client version.
~~~

`enable.idempotence=true` and `acks=all` support producer behavior per the **Kafka contract and topic/broker config**; they **do not** prevent two independent producers from publishing v9 before v8, nor create exactly-once updates between Kafka and MongoDB/Redis/Elasticsearch. Do not set `retries=MAX_VALUE` while omitting an overall delivery timeout; configure `delivery.timeout.ms`/application deadlines and proper error callbacks.

### 5.4. `partition(key)` Does Not Replace Source Versions

Even within the same Kafka partition:

~~~text
Offset 100: Order v9
Offset 101: Order v8
~~~

Kafka preserved append order in the log, yet the application must still detect **v8 is stale**. Final correctness depends on a version-aware sink/repair, not the broker "auto-sorting by payload".

### 5.5. Changing Partition Count Can Change a Key's Routing

With default key partitioning based on hash modulo partition count, increasing topic partitions can send a key previously on partition 1 to a new partition. During transition, old and new records can sit on **two partitions with two consumers**, affecting end-to-end per-key order.

Options by workload:

- Keep partitioning stable on topics requiring strict per-key order.
- Use a routing layer/versioned topic with barrier/checkpoint cutover if repartitioning is mandatory.
- Drain old partitions/backlog or fence writes by source version.
- Never assume increasing partitions is always safe simply because the string key stayed the same.

### 5.6. One Consumer Group, One Partition Assignment at Steady State

A Kafka consumer group normally assigns each partition to **one member** of the group at steady state; this does not guarantee all async work by an old consumer stops before rebalance.

During a rebalance:

~~~text
Consumer A is processing partition 0, event v8 in-flight.
Rebalance moves partition 0 to Consumer B.
Consumer B processes v9.
Consumer A's network write v8 completes late.
~~~

Manage revoke/cancel/drain, fencing/epochs where possible, and **sink version guards**; do not rely solely on Kafka read assignment to prevent stale in-flight writes.

## 6. Kafka Offsets and Consumer Commit Order

### 6.1. Offsets Are Log Positions, Not Source Versions

~~~text
topic orders-changes / partition 3
  offset 210: order o-117 v7
  offset 211: order o-552 v4
  offset 212: order o-117 v8
~~~

Offsets increase per partition, while each order's `sourceVersion` has an independent sequence. Do not use `offset 212 > 210` to compare versions of **two different orders**.

### 6.2. Commit the Next Offset, and Only When Safe

In Kafka Consumer, committing offset `213` means the consumer confirms it is **ready to resume from 213** on that partition. If the event at 211 is unprocessed/not durably handed off and you commit 213, Kafka **will not automatically replay offset 211** after a restart.

~~~text
offset 210: SUCCESS
offset 211: RETRY_PENDING but not persisted
offset 212: SUCCESS

Commit 213 = risk of losing responsibility for offset 211.
~~~

Maintain a **contiguous processed frontier** per `TopicPartition`, or durably hand off unresolved events to an owned retry/DLQ before advancing the checkpoint.

### 6.3. Async Processing Breaks Completion Order

Counter-example:

~~~java
records.forEach(r ->
    java.util.concurrent.CompletableFuture.runAsync(
        () -> applyToSink(r)));
consumer.commitSync(); // WRONG: did not wait for each outcome.
~~~

Bugs include:

- Sink jobs can run concurrently and reorder the same key.
- `commitSync()` can run before any write finishes.
- On job failure, there is no durable retry handoff.
- During rebalance, jobs can keep running.

Do not "fix" this with `Thread.sleep(500)` before commit; that only makes races rarer in tests.

### 6.4. Bounded Parallelism While Preserving Per-Key Semantics

An approach:

~~~text
Kafka poll thread (no long blocking)
   |
   +--> lane hash(aggregateKey) mod K
            lane A FIFO queue
            lane B FIFO queue
            lane C FIFO queue
   |
   +--> outcome tracker per TopicPartition
   |
   +--> commit only contiguous durable outcomes
~~~

**Requirements:** each aggregate enters the same lane throughout the policy scope; operations within a lane execute sequentially, queues are bounded, and rebalances/restarts drain/fence. If `K` changes between deployments, lane routing can shift; sink version guards remain necessary to protect transitions.

### 6.5. Sometimes Sequential Processing Is the Right Choice

When workloads are moderate or partitions have few mutations, using **one Kafka consumer poll thread processing records synchronously** can make correctness far easier to prove than complex futures. Once bottlenecks are measured, increase **partitions and consumers** to parallelize across keys rather than parallelizing recklessly inside one partition.

## 7. MongoDB Change Streams: Resume Tokens Are Not Business Sequences

### 7.1. Reading Change Streams with the Java Driver

MongoDB supports **Change Streams** on eligible deployments; the Java Sync Driver can open a stream and read change events:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.client.model.changestream.FullDocument;
import org.bson.Document;

void consumeChanges(MongoCollection<Document> collection) {
    try (MongoCursor<ChangeStreamDocument<Document>> cursor =
            collection.watch()
                    .fullDocument(FullDocument.UPDATE_LOOKUP)
                    .iterator()) {
        while (cursor.hasNext()) {
            ChangeStreamDocument<Document> event = cursor.next();
            // Persist/process with event ID, aggregate version and checkpoint.
            // Do NOT commit a resume token ahead of unfinished sink writes.
            handleEventWithCheckpoint(event);
        }
    }
}
~~~

`handleEventWithCheckpoint` is an **illustrative application function**, not part of the MongoDB API; this snippet does not compile standalone without the helper. Add lifecycle, shutdown, credentials, timeouts, versioning, resume logic, and `invalidate`/history-loss handling per deployment.

### 7.2. `resumeToken` Locates the Stream, Not Entity Versions

A change event has resume token `_id`; MongoDB uses it to continue reading the stream while sufficient history and conditions hold. **Never** decode the token and treat it as `aggregateVersion` for documents, or compare tokens from two pipelines to infer system-wide order.

~~~text
Source document order o-117:
  v7, v8, v9

Mongo change stream:
  opaque resume token for each delivered event

Java indexer:
  needs sourceVersion to reject stale event
  and resume token/checkpoint to restart stream
~~~

The two fields solve **two different problems**: where the source resumes reading and which state is newer.

### 7.3. `fullDocument: updateLookup` May Not Be the Snapshot at Event Time

When choosing `UPDATE_LOOKUP`, the driver/server looks up the **current** document version at lookup time, not necessarily the image immediately after the mutation that triggered the event. If the document was edited again, an update event for v8 may carry a `fullDocument` at v9.

Therefore:

- Use `documentKey`, operation type, and trustworthy versions from the source/event.
- Do not treat a late-looked-up `fullDocument` as the exact historical snapshot of **that event**.
- When building a current-state read model, you can proactively fetch the **latest version from the source** and upsert with a version guard.
- When exact per-transition replay is needed, design outbox/change events carrying payloads/versions generated **within the business transaction**.

### 7.4. Multi-Document Transactions and Ordering Across Aggregates

A MongoDB transaction can modify multiple documents. Consumers receiving change events may need `lsid`, transaction metadata, or an application event envelope to understand relationships across changes. **Do not assume** a single stream yields a linearly increasing global version across all aggregates.

If an invariant requires syncing two documents as one business transaction, an outbox record for the **business operation** may fit better than two projections reading/modifying independently; sinks still have no cross-store ACID.

### 7.5. When a Resume Token Can No Longer Be Used

History can be truncated by oplog window/retention, tokens become invalid when namespaces/topologies change, or the stream is invalidated by corresponding events. When resuming fails:

~~~text
DO NOT:
  catch exception -> start at "now" -> silently skip gap

DO:
  mark stream NEEDS_RECOVERY
  identify authoritative snapshot / restore point
  rebuild affected projection
  capture delta from safe fence/watermark
  reconcile counts, versions, deletes
~~~

Do not hold an old resume token and promise infinite replay; retention is an architectural constraint.

## 8. Redis Streams: Ordered per Stream, Not Across All of Redis

### 8.1. Stream IDs and Consumer Groups

Redis Streams has entry IDs and consumer groups. Example:

~~~redis
XADD orders:shop-a * orderId o-117 version 7 status CREATED
XADD orders:shop-a * orderId o-117 version 8 status PAID
XADD orders:shop-a * orderId o-117 version 9 status REFUNDED
~~~

Entry ID ordering applies within **one stream**; do not infer global order between `orders:shop-a` and `orders:shop-b`. With concurrent producers, `XADD` order reflects stream append order on the server, not automatically MongoDB source transaction order.

### 8.2. `XREADGROUP` and Pending Entries

A consumer group can deliver different entries to multiple consumers. Processing requires:

1. Reading entries per scope/consumer.
2. Applying projections by aggregate key/version.
3. Writing durable outcomes.
4. `XACK` only after safe processing.
5. Handling pending entries (`XPENDING`, `XAUTOCLAIM` per version and policy) when a consumer dies.

Reclaimed entries can run **after** newer entries, creating real replay/out-of-order cases. Do not treat stream IDs or consumer-group delivery order as a sink version guard.

### 8.3. When Is One Stream per Aggregate Needed?

One stream per entity simplifies local ordering yet creates **huge numbers of keys/streams**, consuming memory, retention, and complicating consumer group management. One shared stream per tenant/shard can be far more efficient while still carrying `aggregateKey` in each entry and checking versions.

Do not create millions of streams just to avoid writing a version check if workload and resource budgets forbid it.

### 8.4. Redis Cluster and Cross-Slot

Streams/keys in different hash slots can live on different nodes; do not assume cross-slot ordering or atomic multi-slot transactions. If using a Lua script to check versions on an aggregate, **all keys touched by the script must obey cluster slot rules**.

### 8.5. Redis Streams Does Not Replace Source Transactions

If MongoDB commits v9 and the publisher dies before `XADD`, the Redis Stream lacks event v9; this is a **dual-write gap**. Transactional outbox in MongoDB or suitable CDC solves emission ownership; Redis Streams can serve as transport, not retroactively recover missed source mutations.

## 9. Cassandra, Neo4j, and DynamoDB: Ordering Scope Depends on the API

### 9.1. Cassandra: Commit Log / CDC Is Not a Global Ordered Queue

Cassandra has per-node replication and commit logs; data is distributed by partition key. A CDC/log reader can see mutations from multiple nodes/replicas, and processing order does not automatically form a **cluster-wide total order**.

Check in your specific Cassandra/connector version:

- Which node/replica does the CDC source read from?
- Event identity and dedup across replicas/retries.
- Ordering by partition key, clustering key, or file/node?
- Mutation timestamps and last-write-wins handling.
- How tombstones/TTLs are represented.
- CDC raw data quotas/retention and overflow/backpressure.

**Do not** assume `writetime` is a strictly increasing sequence per business aggregate; timestamps can collide, arrive from multiple writers, and resolve under Cassandra's rules.

### 9.2. Cassandra Per-Partition Writes and Sequences

Telemetry example:

~~~text
partition key: (tenantId, deviceId, day)
clustering key: eventTime

Reading sequence 300 has eventTime 10:00:03
Reading sequence 301 has eventTime 10:00:01 (late measurement)
~~~

**Ingest** order, **`sourceSequence`** order, and **clustering key/`eventTime`** order can all differ. `ORDER BY eventTime` returns results by measurement time, which does not mean message sequences were consumed in that order. For cumulative calculations, use dedup/sequences; for immutable time-series events, late events may be accepted and rollups recomputed by watermark.

### 9.3. Neo4j: Commits/Bookmarks Are Not Business Entity Versions

The Neo4j Java Driver supports managed transactions and **bookmarks** to coordinate causal visibility when sessions/bookmark managers are used properly. Bookmarks allow clients to ensure dependent transactions observe appropriate progress per Neo4j's contract—they are **not** business event IDs for comparing across MongoDB and Redis.

A graph event:

~~~text
DeviceMoved:
  aggregateKey=factory-a|Device|pump-07
  sourceVersion=42
  oldSite=site-1
  newSite=site-2
~~~

If v43 (move to site-3) applies before v42, an ordinary `SET d.siteId=...` can revert the graph to site-2. Use trustworthy source versions with conditional/version-safe graph updates or a serialized per-key pipeline.

### 9.4. Neo4j Managed Transaction Retries Do Not Equal Exactly-Once External Side Effects

The Java Driver may retry a transaction function on transient errors per policy. If the callback both modifies the graph and calls a search SDK:

~~~java
session.executeWrite(tx -> {
    tx.run("MATCH ... SET ...");
    externalSearchSdk.upsert(...);  // Should NOT be here.
    return null;
});
~~~

The external SDK may have applied the write on the first callback attempt before the callback retried. There is no synchronized rollback between the graph transaction and the search store. Emit an outbox/change event and apply sinks separately; idempotent projections are mandatory.

### 9.5. DynamoDB Streams: Per-Item Ordering, Not Whole-Table

DynamoDB Streams records table changes when enabled and provides sequence identifiers. Per AWS docs, Streams preserves **modification order for a given item**; multiple stream shards can be processed in parallel, **creating no total order across all items in a table**.

If two items `order:o-117` and `order:o-552` change, never use sequence numbers from different shards to infer who committed first across items.

With Kinesis/DynamoDB Streams consumers, follow checkpointing, shard lineage, and API/connector limits. Never subtract `sequenceNumber` values as business version arithmetic; store **`sourceVersion`** on the item if projections need version guards.

### 9.6. Summary Matrix

| Source | Ordering Unit You Can Rely On | What Is NOT Automatically Guaranteed |
| --- | --- | --- |
| Kafka | Offset order per topic-partition | Global order across partitions |
| MongoDB Change Streams | Event order within stream per server contract; resume token | Source aggregate version or exact snapshot from lookup |
| Redis Streams | Entry order within a single stream | Global order across multiple streams/consumer claims |
| Cassandra CDC | Per verified connector/node/partition semantics | Global cluster order |
| Neo4j transactions/bookmarks | Transaction/causal visibility per driver contract | Cross-store event order |
| DynamoDB Streams | Ordered modifications of one item | Global table order |
| Elasticsearch/OpenSearch Bulk | Per-item response for submitted ops; index mutation semantics | Pipeline-wide business order when multiple bulks are in-flight |

**Choose the strongest scope truly needed**, then verify source/version/routing/consumer/sink end-to-end; never assume an ordering promise from a product name.

## 10. Java: Sequential Kafka Consumer and Safe Commits

### 10.1. Contract for the Event-Receiving Adapter

This snippet uses the Kafka Consumer API and an **application-defined `OrderedProjectionSink`**. It does not bind MongoDB/Redis/Elasticsearch clients to the consumer layer.

~~~java
record ChangeEvent(
        String eventId,
        String aggregateKey,
        long sourceVersion,
        String eventType,
        String payloadJson) {}

enum ApplyOutcome {
    APPLIED,
    DUPLICATE_OR_STALE,
    GAP_NEEDS_RECOVERY,
    PERMANENT_FAILURE
}

interface OrderedProjectionSink {
    // Returns only after the outcome/durable handoff per contract is confirmed.
    ApplyOutcome apply(ChangeEvent event) throws Exception;
}

interface DurableQuarantine {
    // Return only after durable acknowledgement of the handoff.
    void send(ChangeEvent event, String category) throws Exception;
}
~~~

`DUPLICATE_OR_STALE` can be treated as terminal only when **policy distinguishes** same-event replay, stale superseded events, and same-version payload conflicts. Do not lump every `version <= current` into success if different data with the same version is possible.

### 10.2. Basic Consumer Poll Loop

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;

final class OrderedKafkaProjector {
    private final OrderedProjectionSink sink;
    private final DurableQuarantine quarantine;

    OrderedKafkaProjector(
            OrderedProjectionSink sink,
            DurableQuarantine quarantine) {
        this.sink = sink;
        this.quarantine = quarantine;
    }

    void run(Properties consumerProps) throws Exception {
        try (KafkaConsumer<String, String> consumer =
                new KafkaConsumer<>(consumerProps)) {
            consumer.subscribe(List.of("orders-changes"));

            while (!Thread.currentThread().isInterrupted()) {
                ConsumerRecords<String, String> records =
                        consumer.poll(Duration.ofMillis(500));

                // Each partition is processed sequentially within the poll batch.
                for (TopicPartition tp : records.partitions()) {
                    long nextSafeOffset = -1L;

                    for (ConsumerRecord<String, String> record :
                            records.records(tp)) {
                        ChangeEvent event = decodeAndValidate(record);

                        // Do not commit until processed successfully
                        // or durably handed off.
                        ApplyOutcome result = sink.apply(event);

                        if (result == ApplyOutcome.GAP_NEEDS_RECOVERY) {
                            // Fail/stop; keep offset for replay/repair.
                            throw new IllegalStateException(
                                "Gap requires recovery: "
                                + event.aggregateKey());
                        }
                        if (result == ApplyOutcome.PERMANENT_FAILURE) {
                            quarantine.send(event, "INVALID_EVENT");
                        }

                        nextSafeOffset = record.offset() + 1;
                    }

                    if (nextSafeOffset >= 0) {
                        consumer.commitSync(Map.of(
                            tp, new OffsetAndMetadata(nextSafeOffset)));
                    }
                }
            }
        }
    }

    private ChangeEvent decodeAndValidate(
            ConsumerRecord<String, String> record) {
        // Demo seam: replace by tested JSON deserializer + schema validation.
        return parseChangeEvent(record.key(), record.value());
    }

    private ChangeEvent parseChangeEvent(
            String key, String json) {
        throw new UnsupportedOperationException(
            "Implement schema-aware deserialization and key validation");
    }
}
~~~

**Critical assumptions in this example:**

- `consumerProps` must set `enable.auto.commit=false`, `group.id`, bootstrap, deserializers, and proper security; never let auto-commit run alongside.
- `sink.apply()` returns **only after the durable outcome is truly confirmed**; returning early upon sending an async HTTP call makes the commit **unsafe**.
- `quarantine.send()` must be durable with an owner/SLA; if it fails, the poll loop stops and **does not commit the failing event**.
- `decodeAndValidate` is an **illustrative seam**, requiring JSON/Avro/Protobuf schema parsing + checking `record.key()` matches `event.aggregateKey`.
- The code simplifies rebalance/shutdown/heartbeats and processing time limits: a slow `poll` can exceed `max.poll.interval.ms`. Production needs pause/resume, bounded processing, `ConsumerRebalanceListener`, and commit-failure handling.
- Processing **per partition on the same thread** preserves local processing order, yet cannot fix producers publishing out of source order, multiple writers to the same sink, or late arrivals from another retry queue.

### 10.3. Explicit Consumer Configuration

~~~java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
        "kafka.example.test:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG,
        "order-projection-v1");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        "org.apache.kafka.common.serialization.StringDeserializer");
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        "org.apache.kafka.common.serialization.StringDeserializer");
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, "100");
~~~

`100` is strictly an **operational example**. It does not define source ordering or a transaction boundary; measure latency and ensure `max.poll.interval.ms`/heartbeats fit processing duration. `KafkaConsumer` must not have `poll/commit` invoked concurrently from multiple application threads; async helpers require coordination/ownership.

### 10.4. Rebalances and Zombie Writers

When an assignment is revoked while an old thread or future still has a pending write:

~~~text
A -> partition 1 -> event v20, async write unfinished
Rebalance
B -> partition 1 -> event v21, sink success
A -> async write v20 completes late
~~~

To protect against this:

1. Stop accepting new work/revoke the partition's lanes.
2. Wait for or cancel pending tasks **per SDK semantics**, never assuming `cancel()` means the server did not write.
3. Commit only contiguous completed offsets.
4. Use sink-side `sourceVersion`/CAS or reliable fencing epochs to block stale mutations.
5. If outcomes are uncertain, retain records for replay/repair.

**Fencing at the sink** matters because consumer group assignment does not automatically abort already-dispatched external RPCs.

## 11. Per-Key Processing Lanes When More Concurrency Is Needed

### 11.1. Partition Affinity and Lane Affinity

A consumer can receive many records in one poll. To parallelize across keys, split into lanes:

~~~text
lane = stableHash(aggregateKey) mod laneCount

lane 0 FIFO: order-A v1, order-A v2, order-B v5
lane 1 FIFO: order-C v8, order-D v4
lane 2 FIFO: order-E v1
~~~

**Requirements:** dispatch **in log order** into each lane with at most one in-flight mutation per key. Each lane needs a bounded queue; failure on one key must not allow a newer event of the same key to jump ahead when full transition order is required.

### 11.2. Distinguish "Strict Sequential" from "Latest State Wins"

| Case | Rule |
| --- | --- |
| Product snapshot updates | Can apply highest version (with sink version fence) |
| Per-transaction loyalty points addition | Must apply every event/dedup; gaps cannot be skipped |
| Order state machine transitions | May require valid transition checks, not just `MAX(version)` |
| Immutable telemetry writes | May accept late/out-of-order points with unique event ID/key |
| Search materialized view | Full-state v9 can supersede v8; deletion fence mandatory |

A `lastVersion=9` at the sink does not prove **all** side effects of v1...v8 executed. Choose strategies by business invariant rather than coding convenience.

### 11.3. Bounded Reorder Buffer

If delta events arrive in order:

~~~text
current=20
receive v22 (missing v21)
receive v23
receive v21
~~~

You can hold v22/v23 in a small buffer while waiting for v21, then apply 21→22→23. This requires:

- Max buffered events per key.
- Max bytes per buffer.
- Gap timeout and deadline/recovery policy.
- Source re-fetch/replay or DLQ if v21 never arrives.
- Persisting buffer/replay position if crashes must not drop events.
- Never waiting endlessly and tripping `max.poll.interval.ms`.

Never maintain an unbounded per-key `TreeMap<Long,Event>` waiting forever for gaps to heal themselves.

### 11.4. Pure Java Reducer Example for Deltas

~~~java
record AccountState(long version, long balanceMinor) {}
record DebitEvent(long version, long deltaMinor) {}

final class StrictVersionReducer {
    static AccountState apply(
            AccountState current,
            DebitEvent event) {
        if (event.version() <= current.version()) {
            // For equal version, real implementations must verify
            // fingerprint/eventId before treating as duplicate.
            return current;
        }
        if (event.version() != current.version() + 1) {
            throw new IllegalStateException(
                "Version gap: current=" + current.version()
                + " incoming=" + event.version());
        }
        return new AccountState(
            event.version(),
            Math.addExact(current.balanceMinor(),
                          event.deltaMinor()));
    }
}
~~~

This reducer is **not thread-safe when multiple threads read/modify state concurrently**; run it inside a single lane/transaction or use store CAS. `Math.addExact` detects overflow yet does not replace ledger/dedup requirements of a financial system.

### 11.5. Reasonable Parallelism Granularity

Increase partitions and workers to scale **across aggregates**, keeping per-key sequential order where needed. However, if a single key generates 90% of events, that key remains a hot spot; splitting 1 key across 8 partitions breaks invariants. Change the **business model** (e.g., sharded counters with aggregation semantics) instead of promising both total per-key order and unbounded parallel writes.

## 12. Source Version Guards: Correct Final State Even When Events Arrive Out of Order

### 12.1. The Rule: "Once a Newer Version Is Received, Never Regress"

For a **full-state projection**, suppose:

~~~text
Sink has version=12, state=REFUNDED.
Receive event version=11, state=PAID.

Decision:
  version 11 < 12 -> STALE, do not overwrite.
~~~

This is a **monotonic version fence**. It defends against retries of old events, valid only when `version` is genuinely ordered **for the same aggregate** and payloads carry full snapshots/semantics permitting skipping intermediate versions.

### 12.2. Four Mandatory Comparisons

| Incoming vs. Stored | Case | Action |
| --- | --- | --- |
| `vIncoming > vStored` | Newer event | Apply if full-state + provider guard valid; deltas must check gaps |
| `vIncoming == vStored`, same `eventId`/fingerprint | Replay of same event | `DUPLICATE`; no repeated side effects |
| `vIncoming == vStored`, different payload/fingerprint | Producer/source conflict | Report invariant error; quarantine/reconcile |
| `vIncoming < vStored` | Stale/late event | `STALE_SKIPPED` per contract |

**Never** call two events with the same version duplicates if their payloads differ. That can mask a version-assignment bug at the source.

### 12.3. Why Read-Then-Write Is Not Enough

Counter-example:

~~~text
Sink version=10.
Worker A reads 10, wants to write 11.
Worker B reads 10, wants to write 12.
Worker B writes 12.
Worker A writes 11.
~~~

Both workers "checked the version" before writing, yet A still regressed state due to a **TOCTOU race**. The condition **must be checked atomically where the mutation commits** (CAS/conditional update/transaction) if invariants must hold under concurrency.

### 12.4. When the Sink Does Not Support CAS

Do not fake strong CAS with:

~~~java
if (readVersion(id) < event.version()) {
    sdk.upsert(event); // Race between read and write.
}
~~~

You can restrict to **one writer/lane per aggregate**, use a durable fencing/coordinator layer, store `sourceVersion` in metadata, and run reconciliation. However, if an old worker still has in-flight I/O or concurrent migrations run, races remain possible. **Document the limitation** and pick another store if invariants strictly forbid stale overwrites.

## 13. Redis Lua: Apply Full-State Event Only If Version Is Newer

### 13.1. Choosing the Right Atomic Scope

Redis executes Lua scripts atomically per server semantics. A script touching **one hash key** can read `sourceVersion` and write state **in a single execution**, avoiding read-then-write races across clients on that key.

Key design:

~~~text
Key: projection:{shop-a|Order|o-117}
Hash fields:
  sourceVersion = "9"
  eventFingerprint = "sha256:..."
  payloadJson = "{...}"
  deleted = "false"
~~~

`{...}` in the key is an illustrative **Redis Cluster hash tag**; encode aggregate keys collision-safely and never pass untrusted input directly into keys. In multi-key scripts, ensure all keys map to the same slot; here only one key is used.

### 13.2. Version-Aware Lua Script

~~~lua
local key = KEYS[1]
local incomingVersion = tonumber(ARGV[1])
local fingerprint = ARGV[2]
local payload = ARGV[3]
local deleted = ARGV[4]

if incomingVersion == nil or incomingVersion < 1 then
    return "INVALID_VERSION"
end

local storedVersionRaw =
    redis.call("HGET", key, "sourceVersion")

if storedVersionRaw ~= false then
    local storedVersion = tonumber(storedVersionRaw)
    if storedVersion == nil then
        return "CORRUPT_VERSION"
    end
    if incomingVersion < storedVersion then
        return "STALE"
    end
    if incomingVersion == storedVersion then
        local oldFingerprint =
            redis.call("HGET", key, "eventFingerprint")
        if oldFingerprint == fingerprint then
            return "DUPLICATE"
        else
            return "CONFLICT"
        end
    end
end

redis.call("HSET", key,
    "sourceVersion", ARGV[1],
    "eventFingerprint", fingerprint,
    "payloadJson", payload,
    "deleted", deleted)
return "APPLIED"
~~~

**Critical limitation:** Redis Lua `tonumber` uses double-precision floats; use this illustrative script only when `sourceVersion` is a **positive integer within the exact-representation range** (up to `2^53-1`). For large 64-bit sequences, use an exact integer comparison mechanism or **fixed-width zero-padded decimal** string comparison per tested rules; never let `tonumber` silently round versions.

### 13.3. Invoking the Script with Lettuce

~~~java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

String result = redis.eval(
    versionAwareLua,
    ScriptOutputType.VALUE,
    new String[] { projectionKey },
    Long.toString(event.sourceVersion()),
    event.fingerprint(),
    event.canonicalPayloadJson(),
    Boolean.toString(event.deleted()));
~~~

`redis`, `versionAwareLua`, `projectionKey`, and `event` are assumed to be provided by the application; this is an **integration snippet**, not a standalone runnable class. Add imports and verify method overloads per your Lettuce version. Hash/namespace and tenant must be bound by a trusted principal and configuration.

### 13.4. Interpreting the Outcomes

~~~text
APPLIED          -> updated Redis projection hash.
DUPLICATE        -> same version + same fingerprint; valid replay.
STALE            -> lower version than stored.
CONFLICT         -> same version but different payload; source invariant bug.
INVALID_VERSION  -> invalid input data.
CORRUPT_VERSION  -> stored data unparseable; repair required.
~~~

**Do not** treat `APPLIED` as proof the write is safe against every failure. Lua atomicity does not equal AOF/RDB replication/quorum/backup durability; evaluate write acknowledgments and persistence per your Redis configuration.

### 13.5. Preventing Delete Resurrection

When the source deletes at v10:

~~~text
event(v10, deleted=true) -> hash keeps version=10 and deleted flag.
event(v9, deleted=false) arrives late -> STALE.
~~~

This is a **logical tombstone**. If you `DEL` the Redis hash entirely on delete without keeping the generation in another durable guard, a late v9 event can recreate the key as brand new.

Keeping tombstones long-term can conflict with retention/privacy rules; store **minimal metadata (ID hash/generation/version)** in authorized storage with TTL covering the source replay window, or use a sink supporting external versions/delete tombstones. Never `EXPIRE` a tombstone after 1 minute when a retry queue can hold old events for 7 days.

### 13.6. Writing Higher Versions Does Not Change Delta Rules

The script above allows jumping from `v7` to `v9`, fitting **full-state snapshots** per event. If each event is `increment(counter)`, comparing greater version alone is **wrong**: jumping v7→v9 drops v8. For deltas:

~~~text
Require incomingVersion == storedVersion + 1
else GAP -> replay or source repair.
~~~

If the system has a current authoritative state snapshot, it can switch to upserting full state after a gap, provided policy explicitly permits **not executing intermediate side effects**.

## 14. MongoDB Sink: Conditional Updates by Version and Handling Races

### 14.1. Why Update Filters Must Include Version

In a projection collection `order_views`:

~~~json
{
  "_id": "shop-a|Order|o-117",
  "sourceVersion": 8,
  "status": "PAID",
  "lastEventId": "evt-8"
}
~~~

To apply v9 when current is v8, use an **atomic conditional update**:

~~~java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.set;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

UpdateResult result = collection.updateOne(
    and(
        eq("_id", "shop-a|Order|o-117"),
        eq("sourceVersion", 8L)),
    combine(
        set("sourceVersion", 9L),
        set("status", "REFUNDED"),
        set("lastEventId", "evt-9")));

if (result.getMatchedCount() == 0L) {
    // Do not blindly treat as success or permanent failure.
    // Read back sourceVersion/lastEventId to distinguish
    // duplicate, stale, gap, or concurrent update.
}
~~~

MongoDB `updateOne` evaluates the filter and applies the mutation atomically on **a single document**. This approach assumes no cross-store transaction with Redis/Elasticsearch, and **does not create the document if it does not yet exist**.

### 14.2. `upsert=true` with a Version Filter Can Trigger Duplicate Key Errors

Common mistake:

~~~java
collection.updateOne(
    and(eq("_id", id), lt("sourceVersion", incomingVersion)),
    updates,
    new UpdateOptions().upsert(true));
~~~

If document `_id` already exists with a newer version, the filter **does not match**, so `upsert(true)` attempts to insert a new document with the same `_id` and raises a duplicate-key error rather than "silently skipping stale".

A strategy:

1. For new aggregates, `insertOne` with deterministic `_id` and unique index, handling duplicate-key by re-reading.
2. For existing aggregates, `updateOne` with version/CAS filter; avoid blind upserts.
3. If CAS does not match, read current `sourceVersion`/`eventId` to classify stale, duplicate, gap, or race.
4. Retry CAS within a **budget** for resolvable races.
5. Keep tombstone/version metadata if stale resurrection must be prevented.

**Never** catch every duplicate-key error and report success; it could be the same ID with a different payload/tenant.

### 14.3. Can Full-State Updates Skip Gaps?

Suppose the read model is a full `OrderSummary`:

~~~text
Source: v9 REFUNDED
Sink:   v7 CREATED
Event v9 payload is full state
~~~

You can **apply v9 directly** if the application only needs current state and does not need to execute v8/v9 transitions as side effects. However, if the app sends an `OrderPaid` email on v8, skipping v8 is invalid. Separate **current-state projectors** from **event-processing workflows** with per-transition invariants.

### 14.4. Source Version and Storage Engine Version Are Not the Same

A MongoDB document can have an application-managed `sourceVersion`; Redis does not natively interpret it; Cassandra write timestamps and Neo4j bookmarks live in different domains too. **Never compare**:

~~~text
MongoDB sourceVersion=42
Kafka offset=901
Redis stream ID=1740000000000-0
Neo4j bookmark=<opaque>
~~~

as if they belonged to one sequence. Each value is valid only **within its defined scope**; propagate the source entity version across stores to protect state.

## 15. Snapshot + CDC: Preventing Old Backfills from Overwriting Newer Live Events

### 15.1. Migration Problem

You need to reindex 10 million products:

~~~text
T0: start MongoDB snapshot, Product p-01 version=7.
T1: user updates p-01 to version=8.
T2: live CDC event v8 indexed into Elasticsearch.
T3: snapshot backfill v7 is written late to the index.
~~~

If ordinary `index` lacks a version guard, the search projection can revert to v7 after already seeing v8. This is a **backfill/live race**, very common during migrations/restores.

### 15.2. Fenced Cutover Procedure

A typical architecture:

~~~mermaid
sequenceDiagram
    participant DB as Authoritative DB
    participant CDC as Change log
    participant BF as Backfill worker
    participant S as Search projection
    DB-->>CDC: Start capturing from safe position P0
    DB-->>BF: Snapshot data around P0
    BF->>S: index snapshots with sourceVersion
    CDC->>S: replay changes after P0 with version guard
    Note over S: v9 always beats v8 for the same aggregate
    S-->>DB: validate completeness / lag watermark
~~~

The hard part is creating a **snapshot aligned with a log position**. Depending on the DB/CDC connector, use supported snapshot protocols, high-watermarks/low-watermarks, dual reads, bounded overlap, and reconciliation. Never pick `P0` by reading the worker's wall clock and assuming all earlier writes appeared in the snapshot.

### 15.3. Two Organizational Options with Trade-Offs

**Option A: snapshot first, replay deltas afterward**

- Choose a snapshot boundary and start retaining the change log at that position.
- Backfill data.
- Replay deltas from the boundary.
- Switch to live consumption once caught up.

**Option B: snapshot and live concurrently**

- Both streams write to the sink in parallel.
- Mandatory **sink version guard** so old snapshots never overwrite newer live events.
- Must identify records deleted during the snapshot.
- Must monitor both snapshot progress and CDC lag.

Do not pick Option B when the sink lacks version/CAS and multiple independent workers run, while promising zero stale overwrites.

### 15.4. Deletions During Snapshots Are Especially Tricky

~~~text
Snapshot reads p-01 v7 active.
Live event deletes p-01 v8.
Backfill p-01 v7 arrives at destination after delete.
~~~

If deleting at the destination **removes all version guards**, snapshot v7 can recreate the item. Solutions: logical tombstones/ledger versions valid throughout the replay window, version-aware deletes, or explicit replay-based reconciliation. Also respect physical/PII deletion rules and retention; do not keep the full deleted payload inside tombstones.

### 15.5. Change Log Retention Is a Recovery Constraint

If the log/stream holds only 24 hours while backfill takes 48 hours, you can **lose the ability to replay the beginning**. Needed:

- Retention > snapshot/backfill duration + contingency for outages/retries.
- Checkpoints by source positions and key ranges/segments.
- Alerts when consumer lag approaches retention limits.
- Fresh snapshot/reconciliation mechanism if history is lost.

Never catch `resume token expired`, continue from latest, and report the projection complete.

## 16. Retries, Timeouts, and Handling Unknown Outcomes

### 16.1. On a Network Timeout, the Write May Have Applied

~~~mermaid
sequenceDiagram
    participant W as Java Worker
    participant S as Sink
    W->>S: apply v9
    S->>S: Commit v9
    S--xW: response lost
    Note over W: Unknown outcome
    W->>S: replay same eventId v9
    S-->>W: DUPLICATE, already v9
~~~

Never assume a timeout guarantees the write failed. If the record is a **non-idempotent** increment/delta, retrying can double effects; use an event ledger/dedup transactionally with the mutation or source-snapshot compensation.

### 16.2. Retry Queues Can Reorder Events

~~~text
v7 -> 429 -> delayed retry queue (backoff 30 s)
v8 -> success immediate
v9 -> success immediate
v7 -> retry after 30 s
~~~

If business logic demands every transition in order, **block v8/v9 for that same key** until v7 is processed/durably remediated; per-key FIFO queues with head-of-line retries and poison-event safeguards are needed. If business logic only needs current state, a version guard lets late v7 classify as **STALE**.

### 16.3. Bounded Retries and Poison Events

Classify:

| Failure | Action |
| --- | --- |
| 429 / transient 5xx / node unavailable | Retry with backoff + jitter, deadline, reduce concurrency |
| Validation/mapping error | Quarantine/DLQ; fix schema/transformer before replay |
| Same version, different payload | Source version conflict; investigate |
| Gap (delta missing v8) | Halt key; replay missing range or load authoritative snapshot |
| Timeout after send | Unknown; idempotent replay or reconcile |
| Auth denied | Fail closed, alert; do not loop retries unbounded |
| Resume token/history loss | Rebuild/recovery path; never silent skip |

Do not use one `catch(Exception) -> retry()` for everything. When an event goes to the DLQ, specify whether **subsequent events of the same aggregate may proceed**. For strict-order deltas, skipping a failing event breaks invariants.

### 16.4. Durable Handoff Before Checkpointing

~~~text
Kafka offset 200: v9, sink 429
Producer writes retry queue
Retry queue durable ACK
Consumer may commit 201 per policy if responsibility transfers completely
~~~

This is **safe only** if the retry queue owns the event (payload/event ID, retention, DLQ, monitoring) and can preserve per-key order/version invariants against subsequent events. Otherwise, leave the source offset uncommitted for broker redelivery.

### 16.5. Do Not Let SDK Retry Policies Accidentally Multiply Attempts

~~~text
SDK attempts=3
Application attempts=5
Queue redeliveries=4
~~~

Total attempts can explode when a dependency is failing. Set an **end-to-end retry budget**, account for SDK internal retries, distinguish worker retries from business replays, stop past deadlines/ages, and use durable quarantine instead of spin-loops.

## 17. Deletes, Tombstones, and TTL: Ordering Must Survive Data Removal

### 17.1. Early Physical Deletion Can Lose the Version Fence

~~~text
v10: OrderDeleted, sink physically deletes projection.
v9:  OrderUpdated arrives late, sink sees absent item.
v9:  ordinary upsert recreates document.
~~~

This is **resurrection**. If a projection stores versions directly inside items, physical deletion erases the `v10` proof.

### 17.2. Options

| Approach | Benefit | Limitation |
| --- | --- | --- |
| Logical tombstone (`deleted=true`, `version=10`) | Fence lives at sink | Queries must filter; retention/privacy |
| Separate version ledger | Can purge payload from index while retaining generation | Two places need proper transaction/CAS |
| Provider-native external version delete | Engine can block stale writes for a window | Version tombstone retention may be finite |
| Strict serialized stream + replay fence | Avoids infinite tombstones if no late retries exist | Rebalances/migrations/restores still have windows |
| Rebuild from authoritative snapshot | Restores final state | Time-consuming; requires log retention |

No simple mechanism guarantees preventing all stale resurrection **forever** if a system permits infinite retries/replays without keeping any version/generation trace.

### 17.3. Sink TTL Differs from Version Retention

A Redis cache may `EXPIRE` after 1 day while a message retry queue keeps events for 7 days. After TTL expiry, replaying an old event looks like a "first record". For rebuildable caches, a stale window may be acceptable **with authoritative read-through**; for sensitive access rights or business states, keep a long-lived barrier/guard or fail closed.

### 17.4. Never Drop Deletions via Event Filters

A CDC consumer filtering out `delete` to "save load" leaves stale records in Elasticsearch/Redis/Neo4j. Verify:

- Delete types: hard delete, soft delete, TTL expiry, GDPR erasure.
- Whether CDC emits corresponding events; TTL/compaction does not always emit events in every connector.
- When backfill omits deleted items, how old projections are removed.
- How backups/DLQs/read models are purged per retention and privacy policies.

Never assume "source returned no record in snapshot" suffices to delete projections if the snapshot used filters or partial coverage.

## 18. When a Business Operation Touches Multiple Aggregates or Partitions

### 18.1. Per-Key Ordering Does Not Equal Cross-Key Transactions

Example balance transfer from account A to B:

~~~text
Transfer t-901:
  Debit Account A, sourceVersion A=15.
  Credit Account B, sourceVersion B=22.
~~~

If the two accounts route to two Kafka partitions:

~~~text
partition 0: A v15 -> applied
partition 1: B v22 -> delayed 429
~~~

Per-account ordering is completely intact, yet a screen viewing both projections may briefly see the debit without the credit. If the business must enforce **conservation of balance** transactionally, enforce the invariant at the **authoritative source** inside an appropriate transaction boundary, then emit a business transfer event or saga/state machine for read models.

### 18.2. Transactional Outbox and Operation IDs

At the source:

~~~text
BEGIN TRANSACTION
  update authoritative aggregate(s)
  insert outbox(eventId=t-901, transactionId=tx-901,
                affectedKeys=[A,B], source positions...)
COMMIT
~~~

Atomicity between source mutations and the outbox depends on the **actual database/transaction used**. Kafka transactions or MongoDB transactions within one system **do not** create ACID across Redis, Cassandra, Neo4j, and search engines.

### 18.3. Ways to Represent Results for Read Models

1. **Per-aggregate projection:** update each key by version; views may briefly look unsynchronized across keys.
2. **Business-operation projection:** consume `TransferSettled(t-901)` and update a read model keyed by `transferId`.
3. **Saga/process manager:** track `PENDING/COMPLETED/FAILED` steps, ensuring retries and compensation per policy.
4. **Snapshot/cutoff read:** display data up to a proven dataset watermark where supported, if reporting consistency is required.

Do not solve this by cramming unrelated keys into one Kafka partition and calling it an ACID transaction; partition ordering handles append sequence, not atomic writes across multiple sinks.

### 18.4. Causal Ordering Across Streams

A shipping event depends on payment:

~~~text
PaymentCaptured(payment p-1)
  -> OrderMarkedPaid(order o-1)
  -> ShipmentCreated(shipment s-1)
~~~

If three aggregates sit on three partitions, `ShipmentCreated` can be consumed before `OrderMarkedPaid` at a read model. Use `causationId`, `correlationId`, `requiredVersion`, or dependency checks in a coordinator; when prerequisites are unmet, park boundedly and replay/repair. Never take event timestamps as proof all prerequisites applied at the sink.

## 19. Repartitioning, Schema Migration, and Changing Routing Keys

### 19.1. Changing Hash/Partition Count Can Split a Key's Sequence

Initial design:

~~~text
topic orders-v1 (4 partitions)
key shop-a|Order|o-117 -> partition 1
~~~

After scaling to 8 partitions or changing the partitioner:

~~~text
topic orders-v1 (8 partitions)
same key -> partition 5

Old v7 remains in partition 1.
New v8 goes to partition 5.
~~~

Two partitions are consumed independently with no total order between them. While a backlog remains, v8 can write before v7 or vice versa. A fenced plan is required if strict per-key order is mandatory.

### 19.2. Controlled Migration Plan

1. **Version the routing policy** and log topic/partition/producer versions in telemetry.
2. Pause/stop new emissions or establish a cutover barrier for the affected aggregate scope.
3. Drain/checkpoint old partitions to a safe boundary.
4. Enable new routing, ensuring producers/CDC/snapshots all use the new policy.
5. Keep source version guards at sinks throughout migration.
6. Reconcile aggregates spanning the crossover and late retries.
7. Do not delete the old topic/queue until replay/retention plans permit.

For high-throughput systems that cannot pause, migrate to a **new versioned topic**, using dual-read/forwarders with clear ownership and sink fences; run fault injection, not just a smoke test.

### 19.3. Business Key Changes and Identity Mapping

If an entity changes `customerId` or switches tenants, using `customerId` as the Kafka key scatters its event stream across partitions. Consider an **immutable technical ID** as the aggregate key while keeping tenant/customer fields as attributes with an explicit migration workflow.

In multi-tenant designs, prevent ID collisions across tenants:

~~~text
aggregateKey = encode(tenantId, aggregateType, immutableEntityId)
~~~

Encoding must be collision-safe; never concatenate `tenantId + id` without escaping/separators. If tenant ownership transfers, define whether source aggregate identity changes and delete/tombstone old projections accordingly.

### 19.4. Schema Evolution Must Not Lose Version Fields

A new `schemaVersion=3` event may add nested attributes, rename statuses, or alter types. Upcasters/serializers must:

- Preserve `eventId`, `aggregateKey`, and `sourceVersion` intact.
- Never alter aggregate keys when decoding old events.
- Never populate missing `sourceVersion` with `System.currentTimeMillis()`.
- Test events already enqueued under older schemas before deployment.
- Run replay tests against real/fixture historical event logs.

If an old event lacks a version, route it through an explicit **compatibility migration** policy; never let an SDK adapter "guess" versions.

### 19.5. Changing the Number of Worker Lanes

Even if Kafka partition routing stays untouched, increasing `laneCount` from 4 to 8 while old futures are still in-flight can put the same `aggregateKey` into two lanes during rollout. Use drain/restart fencing and sink version guards; across multiple instances, local lane numbers are not a distributed lock.

## 20. Observability: Measuring Reorders, Gaps, and Freshness in the Right Scope

### 20.1. Do Not Measure Only Consumer Lag

| Metric | Meaning |
| --- | --- |
| `source_event_lag_seconds` | Source commit to consume/index |
| `consumer_lag_records{topic,partition}` | Pending records per partition |
| `event_apply_outcome_total{class}` | APPLIED, DUPLICATE, STALE, GAP, CONFLICT |
| `out_of_order_events_total` | Events older than stored version, per source scope |
| `version_gap_total` | Missing sequence in strict-delta flows |
| `gap_wait_seconds` | Wait time for missing versions |
| `per_key_queue_depth` sampled/aggregate | Head-of-line blocking |
| `retry_pending_events` | Work not yet durably applied |
| `source_checkpoint_lag` | Source position durably handled |
| `checkpoint_commit_failures` | Broker/checkpoint issues |
| `late_delete_resurrections_detected` | Deletion fence violations |
| `reconciliation_divergence_total` | Source vs. projection mismatches |
| `snapshot_cdc_catchup_lag_seconds` | Rebuild/cutover progress |
| `rebalance_inflight_writes` | Remaining work when partition revoked |
| `sink_write_unknown_total` | Timeouts/transport with unknown outcome |

**Low Kafka consumer lag does not prove the projection is accurate.** A consumer may have committed offsets too early while a retry queue is un-persisted, or applied stale events leaving wrong final data.

### 20.2. Never Use Business Keys as Metric Labels

Avoid putting directly into metric labels:

~~~text
aggregateKey, eventId, customerId, orderId, raw resumeToken
~~~

High cardinality and data exposure risks result. Use low-cardinality labels like `aggregateType`, `tenantTier`, `partition`, `outcome`, `schemaVersion`, `provider`; put specific correlation IDs into access-controlled, retention-governed traces/logs.

### 20.3. Tracing a v7→v9 Sequence

~~~text
aggregateKeyHash=...
source:
  event v7 committed at T1
  event v8 committed at T2
  event v9 committed at T3

transport:
  v7 Kafka p3/o210
  v8 Kafka p3/o211
  v9 Kafka p3/o212

sink:
  v7 APPLIED
  v8 RETRY_PENDING 429
  v9 deferred (strict delta) OR APPLIED (full-state)
  v8 recovered / STALE according to contract
~~~

If a full-state read model permits skipping versions, `v9 APPLIED` before `v8` can be valid. Under strict deltas, that order must block until v8 applies. **You cannot look at a reorder metric and declare a bug without knowing the domain policy.**

### 20.4. SLOs Should Separate Correctness and Freshness

Example SLOs **proposed by a project team**, not vendor guarantees:

~~~text
Freshness:
  99% ProductUpdated events become searchable within 20 seconds.

Correctness:
  0 detected stale-overwrite after sourceVersion fence.
  Every unresolved event is durably owned by retry/DLQ.

Recovery:
  Snapshot + CDC cutover completes within planned RTO.
  Source event retention covers maximum outage + rebuild.

Security:
  Authorization revocation never exposed by stale projection
  for protected download endpoints.
~~~

20-second freshness does not guarantee monotonic source versions or accurate balance arithmetic. Set SLOs per projection and access path rather than one generic "sync fast" number.

### 20.5. Detecting Reorders via Sample Reconciliation

A job reads:

~~~text
Source order o-117: version=12, status=REFUNDED
Redis view:         version=12, status=REFUNDED
Search view:        version=11, status=PAID
Graph view:         version=12, site=site-2
~~~

The job can enqueue the search view for repair using **source snapshot v12**, never pushing search v11 backward to the source. Each projection has its own version/lag and may omit fields, so compare **canonical projected fields**, not raw JSON with differing schemas.

## 21. Correctness and Failure Test Matrix

### 21.1. Unit Tests of Event Ordering

| Scenario | Expectation |
| --- | --- |
| v7, v8, v9 in order | Final result v9 |
| v9, v7, v8 with full-state | No regression; final v9 |
| v7 repeated with same event ID/fingerprint | Duplicate/no side effect |
| Same version, different payload | Conflict; never treat as duplicate |
| Strict delta: v9 arrives when current is v7 | Gap; do not apply v9 |
| Strict delta: v8 arrives after gap | Proceeds v8 then v9 |
| Delete v10, late old update v9 | No resurrection |
| TTL deletes version guard before retry | Test catches risk/policy |
| Two writers CAS same doc | Only one mutation wins per expected version |
| Timeout after server commit | Replay-safe, no double effect |
| Producer publishes v9 before v8 | Sink still blocks stale |
| Rebalance while v8 I/O in-flight | Old writer does not overwrite v9 |
| Partition count increases, shifting key | Cutover + version guard |
| Snapshot v7 applies after live v8 | v7 stale-skipped |
| Redis stream pending reclaims v7 | State does not regress |
| Kafka poll batch fails on middle offset | Does not commit past unresolved |
| DLQ durable handoff succeeds before commit | Event durably owned |
| Source CDC resume history lost | Stop/rebuild; never silent skip |

### 21.2. Java Reducer Unit Tests

The **JUnit 5** example below verifies state transitions across version sequences at the pure-function level, not concurrency against a real database.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class StrictVersionReducerTest {
    @Test
    void appliesOnlyNextDelta() {
        AccountState initial = new AccountState(7, 10_000);
        AccountState next = StrictVersionReducer.apply(
            initial, new DebitEvent(8, -1_000));
        assertEquals(8L, next.version());
        assertEquals(9_000L, next.balanceMinor());
    }

    @Test
    void rejectsGapInsteadOfSkippingDelta() {
        AccountState initial = new AccountState(7, 10_000);
        assertThrows(IllegalStateException.class, () ->
            StrictVersionReducer.apply(
                initial, new DebitEvent(9, -1_000)));
    }

    @Test
    void duplicateDoesNotApplyIncrementTwice() {
        AccountState initial = new AccountState(8, 9_000);
        AccountState result = StrictVersionReducer.apply(
            initial, new DebitEvent(8, -1_000));
        assertEquals(initial, result);
        // Production tests must also verify eventId/fingerprint.
    }
}
~~~

These are **unit tests for an illustrative reducer**, proving neither sink CAS/concurrent safety nor Kafka offset semantics. Integration/fault tests are needed for the remaining layers.

### 21.3. Testing Kafka Ordering and Offset Commits

A fixture:

~~~text
TopicPartition: orders-changes-3
offset 100: order A v7 -> applied
offset 101: order B v9 -> sink 429
offset 102: order A v8 -> applied
~~~

Under a **pause partition until retry** policy, the maximum safe checkpoint is **101** (Kafka next committed offset after offset 100), not 103. If event 101 was durably handed off to a retry queue preserving per-key order for B, the consumer can checkpoint further **per verified ownership policy**.

Tests should assert:

- Commit happens **after durable outcome**.
- Offsets are never committed past gaps.
- Consumer restarts replay without double-applying.
- Rebalances with async work do not cause stale overwrites.
- `record.key()` matches `aggregateKey` or misrouting is caught.

### 21.4. CDC Integration Tests

With MongoDB Change Streams in a valid test environment:

1. Create source document v1.
2. Commit v2, v3 per transaction/version policy.
3. Read change events and checkpoint resume tokens.
4. Restart consumer, resume from checkpoint, verify zero gaps.
5. Test `UPDATE_LOOKUP` when the document is further updated: do not assume payload is historical.
6. Execute deletes and verify tombstone/repair behavior.
7. Induce history loss in an isolated environment if possible; verify code transitions to recovery instead of skipping.

Behavior can vary by replica set/sharded cluster/topology/version. Do not treat one unit-level run as proof of universal ordering across all MongoDB deployments.

### 21.5. Testing Redis Streams and Lua Version Fence

- `XADD` v7, v8, v9 to a stream.
- Run the consumer group and verify `XACK` happens only after durable apply.
- Leave v7 pending, apply v9 first, then `XAUTOCLAIM`/replay v7.
- Lua must return `STALE`; Redis hash keeps v9.
- Send same version/payload fingerprint → `DUPLICATE`.
- Send same version, different fingerprint → `CONFLICT`.
- Send delete v10, replay update v9 → no resurrection.
- Test version > `2^53-1`: **never** let `tonumber` silently round it.

### 21.6. Testing Concurrency and CAS Sinks

Two workers attempt to apply different versions to the same document:

~~~text
Worker A: version 8
Worker B: version 9
Network completion order nondeterministic
~~~

Assert the terminal projection is version 9 **under full-state semantics**, independent of thread scheduling. If an API/version guard lacks support for this, the test should expose the limit rather than faking a pass.

### 21.7. Fault Injection on Network and Storage Failures

- Lost ACK after sink write.
- Kafka broker disconnect/rebalance.
- Worker crash between apply and offset commit.
- Retry queue ACK lost after persist.
- Redis unavailable, cache TTL expired.
- MongoDB source restored to an older snapshot.
- Search index rebuild where snapshot backfill arrives after live CDC.
- Graph consumer writing v8 on a node/cluster with stale reads.
- Delta gap that is never filled.
- Source event retention expires before rebuild completes.

Measure **final state, invariants, missing records, and checkpoint ownership** rather than merely asserting exceptions.

## 22. Case Study: Syncing Order State Across Multiple NoSQL Stores

### 22.1. Context

An e-commerce platform:

| Component | Role |
| --- | --- |
| MongoDB `orders` | Authoritative order state and version |
| MongoDB `outbox` | Events in the same transaction with eligible mutations |
| Kafka `orders-changes` | Durable log, routed by `tenantId/orderId` |
| Redis | Current-state cache for fast reads |
| Elasticsearch/OpenSearch | Order search/listing projection |
| Cassandra | Event timeline/audit projection by order and time |
| Neo4j | Order–customer–product relationships where truly needed |
| Java consumers | Consume, classify, apply projections, retry, and checkpoint |

The business wants order screens to update fast, orders to be searchable, and history viewable. However, **authoritative payment status** resides in the MongoDB/payment domain, never confirmed solely by an Elasticsearch hit.

### 22.2. Aggregate and Events

~~~json
{
  "eventId": "evt-order-117-v9",
  "aggregateKey": "shop-a|Order|o-117",
  "sourceVersion": 9,
  "eventType": "OrderStateChanged",
  "schemaVersion": 2,
  "payload": {
    "orderId": "o-117",
    "status": "REFUNDED",
    "paidMinor": 129900,
    "refundedMinor": 129900
  }
}
~~~

Here `OrderStateChanged` carries the **full state of fields projections need**. That allows Redis/search to receive v9 before v8 and still converge to v9 (with a version fence). If emitting `RefundApplied(delta=-129900)` as a balance addition/subtraction, you must preserve the strict delta sequence or maintain a separate ledger/dedup.

### 22.3. Routing and Offsets

~~~text
aggregateKey: shop-a|Order|o-117

orders-changes topic:
  Partition 3, offset 210: o-117 v7 CREATED
  Partition 3, offset 211: o-117 v8 PAID
  Partition 3, offset 212: o-117 v9 REFUNDED

Order o-552 may be on another partition.
~~~

Keeping the same key in one partition enables sequential consumption **when producers publish in source order**. Source-assigned versions must still exist to handle replays and cross-stage order checks.

### 22.4. Incident: v8 Fails in Redis While v9 Reaches Search

~~~text
Redis worker:
  v7 APPLIED
  v8 TIMEOUT UNKNOWN
  v9 APPLIED via full-state version fence
  later v8 retry -> STALE

Search worker:
  v7 indexed
  v8 429 -> retry queue
  v9 indexed
  later v8 -> version conflict / STALE according to strategy

Cassandra audit worker:
  v7 appended eventId=evt-v7
  v8 appended eventId=evt-v8
  v9 appended eventId=evt-v9
~~~

Each projection has different logic:

- **Redis current-state:** only needs final version=9 and status=REFUNDED; v8 timeout can reconcile via v9.
- **Elasticsearch current-state:** must protect against stale writes at the sink. Without conditional/external versioning or equivalent, retrying `v8` can overwrite `v9`.
- **Cassandra audit timeline:** must keep **every unique event**; cannot skip v8 just because v9 arrived. Use stable event IDs/keys and fitting idempotency policies.

Therefore, **never apply one uniform retry/ordering policy to all read model types**.

### 22.5. Another Incident: Order Deleted

~~~text
v10 OrderDeleted (authorized retention workflow)
v9 OrderStateChanged arrives late from old retry queue
~~~

Redis/search need version/tombstone fences so v9 does not rebuild the order. Cassandra audit data retention and PII erasure have different policies. Under privacy-mandated deletions, tombstones must not retain unnecessary sensitive payloads; version metadata may need to sit in authorized storage with explicit lifetimes.

### 22.6. When Kafka Increases Partition Count

During migration:

~~~text
old partition: v10 (delete)
new partition: v11 (recreate authorized with new generation)
~~~

If there is a **legitimate re-create** after deletion, source version/generation must represent the new incarnation. Reusing an ID with version reset to 1 without a generation can get blocked by a v10 tombstone from the previous lifetime or corrupted by stale replays from it.

A stronger envelope:

~~~json
{
  "aggregateKey": "shop-a|Order|o-117",
  "generation": 2,
  "sourceVersion": 1,
  "eventType": "OrderCreated"
}
~~~

Compare `(generation, sourceVersion)` **only when both are source-assigned and clearly ordered**; do not compare tuples if generation is merely an environment string. Never silently reset versions on restore/re-create.

### 22.7. When Source Event History Expires

If a consumer stops for two days while Kafka retention is one day, the projection may miss v8/v9 with the old offset gone. Never silently reset the offset to latest and report synced. Plan:

1. Pause/mark the projection as rebuilding.
2. Take an authoritative snapshot and reliable boundary.
3. Backfill using source versions/conditional writes.
4. Replay remaining change log from the fence.
5. Reconcile deletes, counts, and sampled checksums.
6. Advertise searchable/ready only after meeting freshness/correctness SLOs.

### 22.8. Selection Table by Read Model Type

| Read Model | Ordering Priority | Protection |
| --- | --- | --- |
| Redis current-state | Never regress version | Atomic Lua/CAS, tombstones |
| Search index | Stale updates do not overwrite | External version/OCC or serialized writers + repair |
| Cassandra append-only audit | Each event appears once logically/deduped | Unique event key, source sequence/gap handling |
| Neo4j relationship projection | Links must match source version | Conditional updates/transactions and reconciliation |
| Kafka source checkpoint | Never skip unresolved offsets | Contiguous frontier/durable handoff |

### 22.9. Final Invariant Check

~~~text
Authoritative:
  Order o-117 version=9, REFUNDED

Redis:
  sourceVersion=9, status=REFUNDED

Search:
  sourceVersion=9, status=REFUNDED

Audit:
  eventIds v7, v8, v9 present exactly as intended

Kafka:
  all events before committed offset are terminal
  or durably handed off with retained ownership
~~~

If one table meets invariants while another does not, report projection lag/reconciliation status; never claim the whole system is synced just because one worker has zero backlog.

## 23. Practical Exercises and Answers

### 23.1. Does Per-Partition Order Guarantee Source Order?

**Scenario:** Producer A publishes v8 slowly; producer B publishes v9 fast. Both use the same Kafka key.

**Answer:** No. The broker appends v9 before v8 if they arrive in that order. Using the same key only routes them to one partition under stable routing; you need source versions/ordered publishers or sink guards.

### 23.2. Do Two Aggregates in the Same Partition Share a Version Domain?

~~~text
offset 100: Order A v7
offset 101: Order B v9
offset 102: Order A v8
~~~

**Answer:** No. Offsets order log positions in the partition; `sourceVersion` orders updates **within each aggregate**. Do not compare `Order B v9` with `Order A v8` to deduce entity freshness.

### 23.3. Why Is `eventId` Not Enough?

**Answer:** `eventId` helps dedup/replay **a single** event. Two distinct events modifying the same entity require source versions or a source ordering policy to recognize staleness/causal relationships.

### 23.4. Full-State v9 Arrives Before v8

**Question:** Can v8 be skipped?

**Answer:** Only when the destination is a **materialized current-state projection**, event v9 carries complete state, `sourceVersion` is trustworthy, and the sink has a version guard. If v8 represents an independent side effect (email, ledger transaction), skipping v8 is wrong.

### 23.5. Delta v9 Arrives When Current Is v7

**Answer:** You cannot add delta v9 and call it complete. You need v8 or an authoritative snapshot/reconciliation to reconstruct state while preserving required side effects per the business contract.

### 23.6. Same Version, Different Payload

**Question:** Can it be treated as a duplicate merely because `sourceVersion=11` equals the stored version?

**Answer:** No. Compare `eventId`/fingerprint and source data; this may be a duplicate-version source bug or corruption. Raise a conflict/reconcile.

### 23.7. Kafka Commit Past a Failing Offset

~~~text
Offset 10 success.
Offset 11 error, not yet enqueued for retry.
Offset 12 success.
~~~

**Answer:** Do not commit offset 13. At most commit next offset 11 if 10 is safe, or durably hand off 11 per policy before advancing further.

### 23.8. Retrying Event v6 After v8

**Answer:** For current-state projections, the version guard should return `STALE` and not overwrite v8. For delta workflows, verify v6 was applied/ledgered rather than skipping an unexecuted side effect merely from current state.

### 23.9. Rebalance and In-Flight Write

**Answer:** Consumer A can finish an old RPC after B takes over the partition. Use revoke/drain, epochs/fencing where appropriate, and atomic source version guards at the sink.

### 23.10. Redis Lua Version Too Large

**Question:** Can `tonumber("9007199254740993")` compare versions with exact precision?

**Answer:** No; that number exceeds double's exact integer range. Use exact integer representations and comparisons or keep sequences within a verified range; test boundaries.

### 23.11. MongoDB `updateLookup` After an Event

**Question:** Is `UPDATE_LOOKUP` attached to change event v8 guaranteed to be the exact snapshot of the document at v8?

**Answer:** No. The document may have been modified further before lookup; you may receive a newer state. For full history, emit event payloads inside a source transactional outbox and verify versions.

### 23.12. Does DynamoDB Streams Provide Table-Wide Order?

**Answer:** No. Per-item modification ordering is supported within the stream service contract; never compare sequence IDs across shards/items to construct global order.

### 23.13. Snapshot v7 Written After Live v8

**Answer:** Use a version fence so snapshot v7 never regresses state; snapshot/CDC cutovers require exact checkpoints/boundaries and reconciliation, not an arbitrary timestamp.

### 23.14. Does Redis `XACK` Replace Source Persistence?

**Answer:** No. `XACK` marks a consumer-group pending entry as processed per policy; it does not form a shared transaction with MongoDB mutations or search projections. Only ack after durable outcomes are confirmed.

### 23.15. When Must Global Ordering Be Designed?

**Answer:** Only when an invariant genuinely requires all events across a shared domain to be linearly ordered. That costs throughput/liveness and should usually be resolved at the proper authority/transaction/ledger rather than making every Kafka topic single-partition by default.

### 23.16. Design Exercise

Sketch a flow:

~~~text
MongoDB Order (versioned) -> Outbox -> Kafka partition by orderKey
  -> Java version-aware projector
  -> Redis + Search + Audit event store
  -> Retry/DLQ + source checkpoint
~~~

In your design, answer:

1. Who assigns `sourceVersion`, and is uniqueness/monotonicity guaranteed?
2. Why choose `orderKey` as the partition key?
3. What barriers/fencing apply if the partition count changes?
4. What happens if `v8` errors while `v9` arrives?
5. Does `Redis delete v10` retain the tombstone/version long enough?
6. If Kafka retries after a sink timeout, where does idempotency live?
7. When source history is truncated, is there a rebuild path?
8. Which metrics prove state correctness and freshness meeting SLOs?

## 24. Anti-Patterns to Catch in Code Reviews

### 24.1. Using Timestamps as Default Versions

~~~java
long version = System.currentTimeMillis();
~~~

Clock skew, resolution, and concurrent producers can collide or invert. Use a source-owned sequence/conditional version within the right scope; timestamps remain useful for observability.

### 24.2. Treating `hash(key) % partitionCount` as an Eternal Contract

When partition counts/partitioners change, `key → partition` mappings shift. You need migration barriers/consistent routing policies and sink version guards.

### 24.3. Launching Parallel Consumer Futures and Committing Immediately

~~~java
for (var record : records) {
    executor.submit(() -> sink.apply(record));
}
consumer.commitSync(); // Writes not yet guaranteed to have succeeded.
~~~

This both reorders the same key and commits past pending/failed work. Manage per-key lanes, completion outcomes, contiguous offset frontiers, and rebalances.

### 24.4. Read-Before-Write Without CAS

~~~java
if (store.getVersion(id) < version) {
    store.upsert(id, payload);
}
~~~

Two writers still race. Use atomic conditional updates when supported by the provider, or document limitations with serialized writers + repair.

### 24.5. Retrying Events with a New `eventId`

Causes dedup systems to treat replays as new business actions. Keep `eventId`/`operationId` stable for the same business mutation.

### 24.6. Deleting Data While Losing the Version Fence

Old updates can recreate records after deletion. Use tombstones/generations/retention policies, not merely `DEL key` or `DELETE document`.

### 24.7. Committing Source After Queuing into RAM

An in-memory retry list is lost on process crash. Use durable queues/replay checkpoints and confirm ownership before committing.

### 24.8. "Kafka Has Exactly-Once" So MongoDB + Elasticsearch Are Also Exactly-Once

Kafka transactions/Streams processing guarantees have **supported scope** inside Kafka and compatible connectors; they do not automatically form a distributed transaction across external databases. External sinks require idempotency, fitting transactional patterns, version guards, and reconciliation.

### 24.9. Skipping Failing Events to "Unblock" a Partition

For deltas, skipping v8 corrupts v9; for full-state, v9 may recover if the contract permits. Decisions must be domain-driven and audited, never made for convenience.

### 24.10. Counting Consumed Events Instead of Checking Correct Final Data

A worker with `consumer_lag=0` can still:

- Write older versions over newer ones.
- Drop events when retry queues fail.
- Resurrect deleted records.
- Fail to index the full initial snapshot.

Always run reconciliation against the authoritative source and test end states.

## 25. Checklist for Applying Ordering by Key or Partition

1. **Identify whether invariants need per-key, per-partition, causal, or global order**.
2. **Define an immutable aggregate key** with tenant scope/collision-safe encoding.
3. **Source assigns a trustworthy sequence/version** in a fitting atomic mutation/transaction.
4. **Never treat event timestamps, Kafka offsets, or resume tokens as `sourceVersion`** when domains differ.
5. **Keep Event IDs stable** across retries/redeliveries.
6. **Give schema versions/encodings a migration policy**, never losing keys/versions.
7. **Producers and CDC snapshots use the same partitioning policy**.
8. **Verify producer ordering under concurrent publishers**, not trusting Kafka keys alone.
9. **Never implicitly promise total order across Kafka partitions**.
10. **Partition count/routing changes have cutover barriers, drains, and sink fences**.
11. **Consumers preserve record order when dispatching into lanes**.
12. **Never leave two writes for the same key concurrently in-flight uncontrolled** when strict order is required.
13. **Handle rebalances/drains/late completions from old workers**.
14. **Commit offsets along a contiguous frontier per `TopicPartition`**.
15. **Retry/DLQ must be durable before source checkpointing** when transferring ownership.
16. **Distinguish full-state projections from strict delta workflows**.
17. **Full-state sinks have native version/CAS guards** when protecting against overwrites.
18. **Delta flows detect gaps and have bounded buffer/replay/repair policies**.
19. **Same version, different fingerprint is a conflict**, not automatically a duplicate.
20. **Treat transport timeouts as unknown outcomes**, ensuring retries are replay-safe.
21. **Separate Cassandra event time, write timestamps, and source sequences**.
22. **Never decode MongoDB resume tokens into business versions**.
23. **Redis Streams pending/reclaims must not regress state**.
24. **Never inflate DynamoDB Streams per-item ordering into whole-table order**.
25. **Neo4j bookmarks are causal visibility tools, not global source sequences**.
26. **Snapshot + live CDC has a boundary and version fence**.
27. **Deletes/TTLs have tombstones/generations and retention/PII policies**.
28. **CDC/history retention covers outages + rebuilds**, with a recovery path on expiry.
29. **Cross-aggregate invariants are solved at the authority/saga**, not by pretending partition order is ACID.
30. **Metrics measure stale, gap, conflict, unknown, lag, and reconciliation**, not just consumer offset lag.
31. **Integration/fault tests cover producer reorders, rebalances, retries, deletes, and cutovers**.
32. **Contract documentation states exact ordering scopes and limitations**.

## Conclusion

**Change ordering by key or partition** is more than attaching a Kafka key to a message. Kafka preserves append order within a partition; MongoDB Change Streams uses resume tokens to continue streams; Redis Streams has per-stream entry IDs; Cassandra CDC, Neo4j transactions/bookmarks, and DynamoDB Streams each have **their own ordering scopes**. No single system automatically creates global order, a cross-store transaction, or a universal business version.

A resilient Java design needs the **right aggregate key**, a trustworthy source-assigned **`sourceVersion`**, transactional outbox/CDC with replay retention, stable routing, proper consumer lanes/offset checkpoints, **conditional/version-aware sink writes**, and DLQ/reconciliation. With **full-state projections**, a newer version can supersede older snapshots and still converge to the current state; with **deltas and business side effects**, every transition must be handled completely or backed by an explicit invariant recovery strategy. Deletes/tombstones, retries after timeouts, rebalances, and snapshots/backfills must all be verified under the same contract.

The pipeline's goal is not "all events received", but **data applied with the right semantics, the required order, zero dropped ownership, and reconcilability when networks, versions, or topologies change**.

## Official References

- [Apache Kafka documentation — Design](https://kafka.apache.org/documentation/#design) — partitions, offsets, producer/consumer behavior, and consistency scope.
- [Apache Kafka Producer configs](https://kafka.apache.org/documentation/#producerconfigs) — idempotence, retries, ordering, delivery timeouts, and partitioning behavior by version.
- [Apache Kafka Consumer configs](https://kafka.apache.org/documentation/#consumerconfigs) — manual offset commits, polling, rebalances, and processing limits.
- [MongoDB Change Streams](https://www.mongodb.com/docs/manual/changeStreams/) — stream/resume tokens, `fullDocument` lookup, and invalidation.
- [MongoDB Java Driver — Change Streams](https://www.mongodb.com/docs/drivers/java/sync/current/aggregation/change-streams/) — Java API and resume behavior.
- [Redis Streams documentation](https://redis.io/docs/latest/develop/data-types/streams/) — entries, IDs, consumer groups, and pending messages.
- [Redis XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/) — transferring ownership of pending entries.
- [Apache Cassandra CDC documentation](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/cdc.html) — CDC mechanics and operational limits per deployment.
- [Neo4j Java Driver transaction documentation](https://neo4j.com/docs/java-manual/current/transactions/) — managed transactions, retries, and bookmarks.
- [Amazon DynamoDB Streams](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html) — item-level ordering and stream processing.
- [Debezium outbox event router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html) — outbox event envelope and key routing.

**Implementation note:** Ordering guarantees must be re-verified against **SDK/connector/broker/database versions, actual topology, partitioner/routing policy, and event schemas**. The business examples here are learning models; never treat illustrative configs as vendor guarantees or system-wide commitments without integration and fault tests.

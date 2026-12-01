# Checkpoints, Offsets, and When Processing Is Confirmed Successful in Events and CDC

## 1. Opening Scenario: Does Reading an Event Mean Processing Is Done?

A NoSQL service stores orders in MongoDB. Every change flows through CDC (*Change Data Capture*) and becomes an event on a topic. A Java worker consumes the event and updates a search index:

```text
 MongoDB source              CDC connector               Message broker             Search worker
      |                           |                             |                        |
      | order O1 -> PAID          |                             |                        |
      |-------------------------->|                             |                        |
      |                           | publish OrderPaid           |                        |
      |                           |---------------------------->|                        |
      |                           |                        offset 104                   |
      |                           |                             |---- deliver 104 ------>|
      |                           |                             |                        | update search
      |                           |                             |                        |  ...?
```

Suppose the worker **marks offset 105 as consumed** immediately upon receiving message 104, and then the process crashes before updating search. Upon restart, the broker resumes from offset 105. Event 104 may **never run again**, even though the index still holds the stale state. Users see the order as PAID in the source while search shows PENDING.

The reverse case:

1. The worker receives the message at offset 104.
2. Search updates successfully.
3. The process crashes **before** committing checkpoint 105.
4. It restarts from offset 104 and processes the same event again.

The second delivery is not a broker bug: the system has no durable proof that the worker finished. If the handler merely sets status to PAID, re-running may be relatively safe; if the handler sends an email, increments a counter, or charges a card via an external API, **the business effect can occur twice**.

So when is the exact moment of “confirmed successful processing”?

- The source database committed?
- The CDC connector read the record?
- The broker appended the event to its log?
- The consumer received the event?
- The worker began processing?
- The sink write committed?
- The result became visible in the read model?
- The checkpoint was persisted so no replay is needed?

**Each milestone is a different commitment.** Reliable CDC design must explicitly define *whose checkpoint it is, which log the offset belongs to, and which durable action the ACK represents*.

## 2. Learning Objectives

After this lesson, you should be able to:

1. Distinguish **source position, broker offset, consumer position, committed offset, checkpoint, resume token, and watermark**.
2. Understand that offsets are positions **per partition/shard/log**, not a default “system-wide sequence number.”
3. Determine the right **checkpoint commit timing** relative to applying side effects to a NoSQL sink.
4. Analyze the crash window between **effect commit** and **checkpoint commit**, distinguishing at-most-once, at-least-once, and scoped exactly-once.
5. Design **idempotent consumers, inbox ledgers, conditional updates, source revision guards**, transactions, or outboxes.
6. Understand the limits of **Kafka transactions**, cross-system atomicity, and the phrase “exactly once.”
7. Handle batching, parallel processing, partition ordering, group rebalances, fencing, and handoffs.
8. Conceptually understand checkpoints for MongoDB Change Streams, PostgreSQL WAL CDC, DynamoDB Streams, Kafka Connect, and other feeds.
9. Plan snapshot + streaming, retention, backpressure, poison messages, DLQs, replays, and incident recovery.
10. Practice with Java, state-machine models, failure-schedule tables, and fault-injection tests.

## 3. An Event Pipeline Has Multiple Different ACK Points

```text
     ┌─────────────────┐
     │ Source database │
     │ COMMIT order v8 │
     └────────┬────────┘
              │ change log/CDC
              ▼
     ┌─────────────────┐
     │ Source reader   │── source position S
     │ read/transform  │
     └────────┬────────┘
              │ publish event
              ▼
     ┌─────────────────┐
     │ Durable broker  │── broker partition offset P
     │ append accepted │
     └────────┬────────┘
              │ consume
              ▼
     ┌─────────────────┐
     │ Java consumer   │── in-memory position
     │ dispatch work   │
     └────────┬────────┘
              │ apply
              ▼
     ┌─────────────────┐
     │ NoSQL sink      │── business effect committed?
     │ / Search index  │
     └────────┬────────┘
              │ checkpoint
              ▼
     ┌─────────────────┐
     │ Offset store    │── durable consumer checkpoint C
     └─────────────────┘
```

Timeouts, crashes, network partitions, or failovers can occur at any point. An upstream ACK does not automatically become a downstream ACK:

| Layer | What “success” usually means | What it does not prove yet |
|---|---|---|
| Source DB | Write committed per source consistency/durability contract | Event is in the broker |
| CDC reader | Record read from change log | Event durably written to broker |
| Broker producer | Broker accepted record per producer ACK/config | Consumer applied it to sink |
| Consumer poll/read | Event delivered to process/buffer | Handler executed or persisted |
| Sink write | Sink ACKed per write concern/transaction semantics | Offset committed; other side effects succeeded |
| Consumer offset commit | Checkpoint advanced in offset store | Handler itself was business-correct |
| UI/API read | Read model returns state | Other replicas converged or external side effects finished |

**Rule:** Only ACK a milestone when you have durable proof matching what that milestone promises, while knowing which remaining work must still be retried.

## 4. Defining Offset, Position, and Checkpoint

### 4.1. Offset

An offset is a position or progress identifier within **one log/shard/partition**. For example, Kafka:

```text
Topic: order-events
Partition 0:
    offset 102: OrderCreated(O1)
    offset 103: OrderUpdated(O2)
    offset 104: OrderPaid(O1)
    offset 105: OrderCanceled(O3)
```

Offset **104** is only meaningful inside partition 0 of that topic; you cannot compare it directly against offset 104 of partition 1 to tell which event occurred first system-wide.

### 4.2. Consumer Position

The position from which the **current consumer** will fetch the next record or has fetched up to. It can advance ahead of actual processing progress:

```text
poll() returned offsets 100..199
consumer current fetch position: 200
business processing finished only through: 106
```

### 4.3. Committed Offset

A durable checkpoint recorded by the consumer group/offset store. In Kafka, a committed offset typically represents **the offset of the next record** to consume upon recovery.

If record offset 104 has been safely processed, the committed value is **105**, not 104:

```text
Processed: 100, 101, 102, 103, 104
Committed next offset: 105
Recovery begins from: 105
```

### 4.4. Checkpoint

A checkpoint is a **durable recovery milestone**. It may be:

- A Kafka committed offset per topic-partition.
- A MongoDB change stream resume token.
- A source log position/LSN with its corresponding partition/slot identifier.
- A sequence number or iterator state per shard in a stream.
- A tuple of snapshot phase, cursor, source position, and schema version.
- A consumer position stored transactionally alongside sink data.

There is no universal `long offset` type across all CDC backends.

### 4.5. Watermark

A watermark in stream processing is typically an **event-time milestone** used to evaluate completeness of time windows, optionally accommodating late events per policy. It **differs** from a committed source position:

```text
Committed offset: no need to replay earlier broker records.
Event-time watermark: windows earlier than time T can progress
                      under assumptions about late events.
```

Do not treat watermarks as durable checkpoints or offsets as event creation times.

## 5. One Source Can Produce Multiple Position Types

| Source | Reference position type | Key characteristics to note |
|---|---|---|
| Kafka topic | Topic + partition + offset | Per-partition order; no global order |
| MongoDB Change Streams | Opaque resume token | Resumes per stream/pipeline semantics and available history |
| PostgreSQL logical decoding | WAL LSN and transaction/slot metadata | Read/flush/apply/restart positions differ; WAL retention |
| MySQL binlog CDC | Binlog file/position or GTID | Scoped by source/timeline; GTID semantics depend on topology |
| DynamoDB Streams | Stream ARN + shard + sequence/iterator context | Per-shard ordering and retention; resharding/shard lineage |
| Kafka Connect source | Source partition + source offset | Connector-specific; distinct from Kafka sink offsets |
| Cassandra-style CDC | Commitlog/CDC segments and connector-specific cursor | No default global Kafka offset |
| Application outbox | Outbox ID, transaction sequence, source revision | Depends on schema, transaction, and workers |

This table is conceptual and does not replace version/connector-specific documentation. In particular, resume tokens can be **opaque** and must never be parsed into synthetic timestamps.

## 6. Checkpoints Are Partition Vectors, Not Necessarily Single Numbers

A consumer reads three partitions:

```text
topic order-events:
  partition 0 -> committed next offset 301
  partition 1 -> committed next offset 84
  partition 2 -> committed next offset 152
```

The checkpoint state is actually a map:

```json
{
  "order-events-0": 301,
  "order-events-1": 84,
  "order-events-2": 152
}
```

If one partition stalls while others progress fine, each partition's progress differs. Never use the **topic-wide maximum offset** to skip unprocessed records on other partitions.

### When Partitions Change

Repartitioning, resharding, or recreating a stream can produce a new identity/epoch. Checkpoints must include **source identity**, not just the number 301. The same number on two different streams **does not mean the same thing**.

### Per-Entity Ordering

If the business requires OrderCreated → OrderPaid → OrderCanceled in order for **one order**, producers should pick an appropriate partition/shard key and consumers must preserve per-key ordering. Still, events across multiple entities/partitions can interleave, and CDC across multiple collections/tables does not automatically carry a global causal order unless the source provides one.

## 7. Three Independent Axes: Read, Apply, and Checkpoint

Let:

- **R:** record is fetched/read.
- **E:** business effect is committed to the sink.
- **C:** checkpoint is committed.

We can observe:

```text
R -> E -> C    (at-least-once processing pattern)
R -> C -> E    (at-most-once risk)
R -> [E + C atomically] (when same transactional authority supports it)
```

### Never Infer E from R

A `poll()`, `onNext()`, `getRecords()`, or “received” callback only proves the message reached one layer. If the worker crashes before writing to the sink, replay is needed.

### Never Infer C from E

A successful sink write before durable checkpointing causes a **replay** on restart. Handlers must tolerate it.

### Never Infer E from C

If the checkpoint commits before the sink effect succeeds, restarts may **skip the message**. This risks losing business data.

## 8. Crash Schedule A: Checkpoint Before Side Effect

```text
T0 Consumer poll offset 104.
T1 Consumer commits offset 105.
T2 Process crashes.
T3 NoSQL sink still has old state.
T4 Consumer restarts from offset 105.
```

Message 104 is no longer on the consumer group's normal replay path. Without an independent audit/reconciliation, that effect may **never execute**.

This “early ACK” pattern yields **at-most-once delivery/handling in certain setups**, which is usually unsuitable for businesses that cannot lose events.

### When Is At-Most-Once Acceptable?

Low-priority telemetry/metrics may favor latency and accept minor sampling loss. However, for:

- Payments.
- Ledgers.
- Official search synchronization.
- Quota updates.
- Mandatory notifications.
- Audit/compliance events.

you should almost never commit progress before the effect is guaranteed per contract.

## 9. Crash Schedule B: Side Effect First, Then Checkpoint

```text
T0 Consumer poll offset 104.
T1 Sink applies update version 8, acknowledges success.
T2 Process crashes before committing offset 105.
T3 Consumer restarts at offset 104.
T4 Handler receives offset 104 again.
```

No event is lost, though **reprocessing can occur**. This is the standard **at-least-once** pattern: once stabilized, a record may be applied one or more times without deduplication.

### “Sink ACK” Must Also Be Understood Accurately

A database ACK may correspond to:

- Write accepted by the primary.
- Write reaching write concern/quorum.
- Transaction committed.
- Update appended to a durable log.
- Search index accepted the update, yet not yet refreshed to be query-visible.

Read the sink's consistency/durability contract. Never treat an HTTP 200 from a wrapper service as proof that all replicas converged or search is immediately visible.

### Two Distinct States

```text
businessEffectCommitted = true
checkpointCommitted = false
```

This is a valid intermediate state. The system needs **idempotent replay**, not rolling back committed effects just to make history look tidy.

## 10. Crash-Point Matrix

| Crash point | Sink committed? | Checkpoint durable? | After restart | Hazard |
|---|---|---|---|---|
| Before fetch | No | Unchanged | Fetches normally | None |
| After fetch, before process | No | No | Replays/re-fetches | None if within retention |
| After early checkpoint, before sink | No | Yes | Skips event | **Lost effect** |
| During sink write, timeout | Unknown | No | Replays | Duplicate if write committed |
| After sink commit, before checkpoint | Yes | No | Replays | **Duplicate attempt** |
| During checkpoint write, timeout | Yes | Unknown | May replay or skip | Needs idempotency |
| After sink commit and checkpoint commit | Yes | Yes | Resumes after event | Normal |
| After source position ACK, before broker publish | Broker durability uncertain | Source advanced | CDC may drop event | **Lost handoff** |
| Broker ACKed, consumer not yet processed | Not yet | Consumer checkpoint unchanged | Redelivery while log retained | Latency/retention |

Each row describes possible outcomes under specific designs, not claiming every CDC engine commits at identical steps.

## 11. At-Most-Once, At-Least-Once, and Exactly-Once by Scope

### At-Most-Once

A message is never retried after an upfront ACK; effects can be lost on processing failures. Suitable only where loss is acceptable.

### At-Least-Once

The system retries delivery/processing until recorded successful or reaching an intentional terminal state. Duplicates can occur.

At-least-once **does not guarantee unbounded liveness** if log retention expires, processes stay down indefinitely, or a message is unparseable; liveness depends on recovery capability and error policies.

### Exactly-Once Delivery vs. Exactly-Once Effect

An engine may guarantee once-only processing **within an internal transaction/stream scope**, yet that **does not** automatically make:

- Calling a payment provider.
- Sending SMTP email.
- Incrementing a Redis counter.
- Writing to MongoDB outside the Kafka transaction.
- Calling a non-idempotent HTTP endpoint.

produce only one business effect.

**Always ask “exactly-once *where*?” before accepting a claim.**

### Desired Outcome in Most Business Systems

At-least-once delivery + idempotent handlers + durable checkpoints/reconciliation usually achieve **one logical business effect per event** within the protected authority boundary, even across multiple delivery attempts.

## 12. Distinguish Source Checkpoints from Consumer Checkpoints

In the pipeline:

```text
Source DB -> CDC Connector -> Kafka -> Consumer A -> Search
                                 |
                                 +-> Consumer B -> Analytics
```

there are at least three progress trackers:

1. **Source connector checkpoint:** which changes moved from source to broker.
2. **Consumer A checkpoint:** which offsets processed into search.
3. **Consumer B checkpoint:** which offsets processed into analytics.

If the source connector ACKs position S after durably publishing to Kafka, that **does not** mean search or analytics have applied the event.

Consumers A and B maintain **independent** checkpoints and can progress at different speeds. A slow Consumer B should not automatically report as a source-publish failure when the architecture allows independent fan-out.

### Why Two Checkpoint Layers Matter

If the connector checkpoints the source before the broker persists durably, crashes can drop the bridged event. If the connector waits for every final downstream consumer to ACK, independent fan-out disappears and source retention/latency gets coupled to the slowest consumer.

In practice, choose **durable responsibility handoff points** between layers: from source log to durable broker log, then from broker to consumer effects.

## 13. Kafka: Committed Offsets Point to the “Next Record”

With the Kafka Consumer API, when committing offsets manually:

```text
TopicPartition(order-events, 0)
last fully processed record offset = 104
commit offset = 105
```

Logical example:

```java
TopicPartition tp =
    new TopicPartition("order-events", 0);

Map<TopicPartition, OffsetAndMetadata> commitPositions =
    Map.of(tp, new OffsetAndMetadata(105L));

consumer.commitSync(commitPositions);
```

Do not confuse `commit offset 104` with “processed record 104”: recovering from 104 will typically **re-read 104**.

### Offset Commits Do Not Verify Business State

The broker saves whatever position the consumer reports; it does not inspect MongoDB to verify an invoice was written, nor check an email provider to verify delivery. If application code commits prematurely, the broker will not stop it.

### Auto-Commit

When auto-commit is enabled, the client may periodically commit polled positions **without waiting for your async business processing**. For handlers with critical or long-running side effects, consider manual offset commits, bounded in-flight work, and explicit completion tracking.

## 14. Ordering and the “Contiguous Completed Prefix”

Suppose a partition has:

```text
Offset:        10  11  12  13  14
Status:        OK  OK  RUN OK  OK
```

If offset 12 is still running, **do not commit next offset 15** just because 13 and 14 finished: recovery would skip 12.

You may only confirm the **contiguous completed prefix starting from the prior checkpoint**:

```text
Processed safely: 10, 11
Still pending:     12
Completed later:   13, 14
Commit next offset: 12
```

Once 12 finishes, the checkpoint can jump past 13 and 14 provided all remain durably confirmed.

### Consequences of Parallel Processing

Parallel processing within a partition boosts throughput, yet requires a **per-partition completion tracker** instead of committing the max completed offset.

If the domain requires ordered effects per entity, parallel processing must never let `PAID` finish after `CANCELED` and overwrite newer state. Either serialize per partition/key, or enforce entity revisions/CAS to block stale events.

### Independent Partition Commits

If partition 0 stalls at 12 while partition 1 finishes through 300, you can commit partition 1 at 301 without waiting on partition 0, if the consumer design supports it.

## 15. Offsets, Event IDs, and Entity Revisions Do Not Replace Each Other

An event may carry:

```json
{
  "eventId": "EV-9081",
  "aggregateId": "ORDER-1001",
  "aggregateRevision": 8,
  "eventType": "OrderPaid",
  "sourcePosition": "opaque-source-position",
  "occurredAt": "2026-11-14T10:00:00Z"
}
```

After publishing to Kafka it also gains:

```text
topic=order-events
partition=2
offset=104
```

Each field serves a different purpose:

| Field | Purpose |
|---|---|
| `eventId` | Deduplicate the same event across retries/republishes |
| `aggregateId` | Route/serialize events for one entity |
| `aggregateRevision` | Block stale overwrites, detect missing versions |
| `sourcePosition` | Resume CDC from the source per its protocol |
| Topic/partition/offset | Replay along the broker log |
| `occurredAt` | Event-time/windowing/auditing, not a checkpoint |
| `processedAt` | Tracing/SLO, not proof of effect commit |

Never use `occurredAt` or worker machine clocks to claim an event has a newer offset across partitions, or convert opaque source positions into synthetic numeric sequences.

## 16. Idempotent Consumers: Re-Running the Same Event Yields One Logical Effect

If a system accepts **at-least-once**, handlers must tolerate duplicates. One pattern is an **inbox ledger**:

```text
Incoming event EV-9081
    |
    v
Check/claim eventId at authoritative sink
    |
    +-- Already committed -> no-op / return stored outcome
    |
    +-- First time -> apply business mutation
                    -> record event as processed
                    -> COMMIT atomically
    |
    v
Commit broker offset AFTER durable sink outcome
```

Distinguish **per-event deduplication** from **per-delivery-attempt deduplication**. If a retried event receives a different offset or a relay publishes a duplicate, the same `eventId` must identify one *logical event*—never use each attempt's Kafka offset as the unique business key.

### Inbox Example

```json
{
  "tenantId": "T01",
  "subscriberId": "search-indexer",
  "eventId": "EV-9081",
  "aggregateId": "ORDER-1001",
  "sourceRevision": 8,
  "state": "APPLIED",
  "appliedAt": "2026-11-14T10:00:02Z"
}
```

Uniqueness keys must be scoped by **subscriber and tenant/source identity** when multiple subscribers process an event independently. If the same `eventId` could be reused across two sources, include a source namespace.

### Why `exists(eventId)` Followed by `insert` Is Insufficient

Two workers can receive the same event concurrently:

```text
Worker A: inbox.exists(EV-9081) -> false
Worker B: inbox.exists(EV-9081) -> false
Worker A: apply +1
Worker B: apply +1
Worker A: insert inbox
Worker B: insert inbox (duplicate error)
```

A double effect already occurred before the duplicate was caught. You need a **unique conditional claim/transaction** binding the claim and business effect in the same scope.

## 17. Inbox and Sink Update Must Share the Same Transaction Boundary

Suppose you increment a counter upon receiving an event:

```text
Step 1: INSERT inbox(eventId) IF ABSENT
Step 2: INCREMENT counter
```

If the two steps run in two separate databases/transactions:

- Crash after inbox insert before increment → restart sees duplicate and **skips increment**.
- Crash after increment before inbox insert → restart executes increment a second time.

This is a **dual-write** bug right inside the consumer.

### Option A: Same-Authority Transaction

```text
BEGIN TRANSACTION
  conditional insert processed_events(eventId)
  update order projection / increment counter
COMMIT
THEN checkpoint consumer offset
```

When both mutations are supported atomically by the database, the event is marked processed **at the exact moment** the effect becomes durable.

### Option B: Single Atomic Conditional Update

If business state and event metadata can reside in the same document/item/partition per API, one conditional update can do:

```text
IF eventId not applied:
  append/dedup mark
  apply update
  advance revision
```

Watch document size/retention limits if storing unbounded event IDs.

### Option C: External Provider with Idempotency Keys

If the effect charges a payment in an external system:

```text
record durable intent with provider idempotency key
invoke provider with same key on retries
verify provider outcome/reference
record terminal result
checkpoint event only after agreed terminal handling
```

**No NoSQL transaction automatically commits together with an external provider.** Provider idempotency and reconciliation are part of the business protocol.

## 18. MongoDB: Transaction Between Inbox and Projection

Example design:

```text
Collection: processedEvents
  _id = subscriberId + ":" + sourceId + ":" + eventId
  unique

Collection: orderSearchProjection
  tenantId + orderId -> projection fields, sourceRevision
```

Within a MongoDB transaction supported by deployment and driver:

```javascript
await session.withTransaction(async () => {
  await db.collection("processedEvents").insertOne(
    {
      _id: processedKey,
      eventId: event.eventId,
      subscriberId: "search-indexer",
      tenantId: event.tenantId
    },
    { session }
  );

  await db.collection("orderSearchProjection").updateOne(
    {
      tenantId: event.tenantId,
      orderId: event.orderId,
      sourceRevision: { $lt: event.revision }
    },
    {
      $set: {
        state: event.state,
        sourceRevision: event.revision
      }
    },
    { session }
  );
});
```

This is **MongoDB-style pseudocode**, not a complete production implementation: handle absent documents, unique indexes, null prior revisions, `matchedCount`, duplicate-key errors, transaction retry/commit ambiguity, authorization, and write concerns.

### Crucial Warning on Callback Retries

MongoDB's `withTransaction` can re-run the transaction callback on certain transient errors. Never place non-idempotent email sends, charges, or event publishes **inside the callback** assuming it executes only once.

### After Transaction Commit

Only after the transaction succeeds per required contract should the consumer commit its offset. If MongoDB commit returns an **unknown result**, do not proceed assuming definite failure; inspect the inbox/projection or use commit retries per driver contract.

### On Duplicate Keys

When `processedEvents` already holds the key in a valid APPLIED state, the event may be treated as processed and the checkpoint advanced after **verification**. However, a duplicate key caused by a **different payload with the same `eventId`** is an integrity error and must not be silently dropped.

## 19. Conditional Projections with Source Revisions

A handler updates a materialized view:

```text
Event Order v7 -> state=CREATED
Event Order v8 -> state=PAID
Event Order v9 -> state=CANCELED
```

Network/retries can deliver v7 after v9. If the handler overwrites unconditionally, the view regresses from CANCELED to CREATED.

### Version Guard

```text
apply(event):
  if event.revision <= current.sourceRevision:
      no-op (duplicate or stale)
  else:
      update projection to event.revision
```

Comparison and update must be **atomic within the projection's scope**.

### Can You Jump from Revision 7 to 9?

Depends on event semantics:

- **Full-state replacement events:** if v9 contains the complete valid state, some read models can apply v9 and skip v8.
- **Delta events:** if v8 adds funds and v9 subtracts funds, skipping v8 corrupts totals. Enforce **contiguous revisions**, buffering, fetching a source snapshot, or repairing gaps.

### Do Not Use a System-Wide Max Revision

Revisions of Order O1 and O2 may be incomparable; scope them per **aggregate/source**. Some sources lack monotonic revision numbers, in which case idempotency/ordering needs a different source protocol.

## 20. What Do Kafka Transactions Guarantee?

Kafka supports producer transactions, and certain stream-processing models can **atomically write output records to Kafka and commit consumed offsets** within the same Kafka transaction using the appropriate APIs.

Diagram:

```text
Kafka input topic (offset 104)
   |
   v
Consume -> transform
   |
   +-- Produce output to Kafka topic
   +-- Send input offset 105 to Kafka transaction
   |
   v
Commit Kafka transaction atomically
```

Readers configured with `isolation.level=read_committed` see only committed transactional records per protocol. Producer fencing and transaction IDs protect against stale producer instances within Kafka scope.

### Yet Major Limits Exist

A Kafka transaction **does not commit atomically** with:

- MongoDB updates.
- DynamoDB conditional writes.
- Redis `INCR`.
- HTTP payment calls.
- Email/SMS providers.
- External search engines.

If outputs live solely in Kafka and offset commits also live in Kafka, stronger guarantees are possible. If the sink is an external database, you need transactional sinks/inboxes/idempotency or proper connector-specific mechanisms.

### “Exactly-Once” Must Always Define Its Boundary

Never cite “Kafka exactly once” as an excuse to omit an inbox for a non-idempotent external side effect. Prove that **the two things requiring atomicity** genuinely share an authority, or build a recovery/reconciliation protocol when they cannot be atomic.

## 21. Source Outbox: Checkpoints Cannot Fix Dual-Write Failures

Suppose a service executes:

```text
1. Update order in MongoDB
2. Publish OrderPaid to Kafka
```

Crash between 1 and 2:

```text
Order committed, event not published
```

No consumer checkpoint can rescue an event that was never emitted.

### Transactional Outbox

Inside a supported source transaction:

```text
BEGIN
  update order -> PAID
  insert outbox(eventId, orderId, revision, payload)
COMMIT
```

Afterward, CDC/an outbox relay publishes the event. The relay can publish duplicates if the broker response is lost or a crash occurs before marking delivery complete. Hence consumers still require idempotency.

### Two Distinct Milestones

- **Source transaction commit:** business state and outbox intent exist durably.
- **Relay checkpoint:** the event reached the durable broker under relay-accepted conditions.

Never mark an outbox event `published=true` **before** the appropriate broker ACK and consider the job done. Likewise, never assume a broker ACK proves all subscribers processed it.

### During Broker/Relay Outages

The outbox retains pending events, growing its backlog while preserving intent (within retention/capacity bounds). Monitor queue age, retries/backoff, DLQs, and disk usage. Distinguish **relay lag** from **each downstream consumer's lag**.

## 22. Java Kafka Consumer: Commit After Durable Effect

Java example using the Kafka Consumer API with manual commits. This snippet prioritizes illustrating **processing order**, not full production retry/rebalance handling.

```java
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
import org.apache.kafka.common.serialization.StringDeserializer;

public final class OrderEventConsumer {
    interface DurableSink {
        // Return only after atomic inbox+effect commit (or a
        // verified duplicate with committed business outcome).
        void applyIdempotently(
            String topic,
            int partition,
            long offset,
            String eventJson
        ) throws Exception;
    }

    public static void run(
        String bootstrapServers,
        DurableSink sink
    ) throws Exception {
        Properties props = new Properties();
        props.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            bootstrapServers
        );
        props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-search-indexer");
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName());
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName());
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
        props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

        try (KafkaConsumer<String, String> consumer =
                new KafkaConsumer<>(props)) {
            consumer.subscribe(List.of("order-events"));

            while (!Thread.currentThread().isInterrupted()) {
                ConsumerRecords<String, String> records =
                    consumer.poll(Duration.ofMillis(500));

                for (ConsumerRecord<String, String> event : records) {
                    // If this throws, fail this processing loop:
                    // do not advance offset past the failed event.
                    sink.applyIdempotently(
                        event.topic(),
                        event.partition(),
                        event.offset(),
                        event.value()
                    );

                    TopicPartition tp = new TopicPartition(
                        event.topic(), event.partition());

                    // Checkpoint points to the NEXT record.
                    consumer.commitSync(Map.of(
                        tp, new OffsetAndMetadata(event.offset() + 1L)
                    ));
                }
            }
        }
    }
}
```

### Why Does This Example Commit Per Event?

This simplifies reasoning: **durable sink effect first, next offset commit second**. It incurs extra network round trips and lowers throughput. Production systems often batch commits or commit asynchronously, while still protecting contiguous prefixes, group rebalances, and commit retries.

### What This Code Does Not Yet Solve

- If `sink.applyIdempotently` throws, you need bounded retries, pause/seek, or failing and restarting via orchestration; this snippet lets the exception propagate so it **does not keep polling and skip the failed event**.
- `consumer.commitSync` can throw due to rebalances, timeouts, or broker unavailability; the effect already committed, so reprocessing must be idempotent.
- `auto.offset.reset=earliest` **does not recover data purged by retention**. It only applies when the group lacks a valid committed offset.
- Does not show clean shutdown with `consumer.wakeup()`, signal handling, or rebalance listeners.
- The Consumer API is generally **not thread-safe**; here one polling thread owns the consumer.
- Does not prove event schema/authorization, source ordering, or correctness of `DurableSink`.
- Committing per event on one topic partition never checkpoints another partition.

## 23. Batch Processing: ACK Only the Completed Prefix

A batch:

```text
Offsets delivered: 100, 101, 102, 103, 104
Sink committed:    100, 101, 102
Failed:            103
Not started:       104
```

If the worker wants to advance its checkpoint, it may only commit next offset **103** for that partition; never commit 105.

### All-or-Nothing Batches

If all batch writes and inbox claims sit in **one sink transaction**, you can do:

```text
BEGIN -> apply 100..104 + ledger -> COMMIT
THEN commit offset 105
```

If the transaction aborts, do not commit 105. If the sink commits and offset commit fails, the batch replays and deduplicates.

### Partial Batch Successes

If the sink writes per record, 100..102 may succeed while 103 fails and 104 has not started. Persist enough progress or replay from 103..; never assume the entire batch succeeded just because `bulkWrite` returned HTTP 200 for some items.

### Bulk APIs Returning Partial Failures

A NoSQL bulk API or search bulk endpoint can report some records succeeding and others failing. **HTTP-level success** does not mean **all items committed**. Inspect per-item statuses, classify retryable vs. permanent errors, and never advance checkpoints past gaps.

## 24. Async Workers: Offsets Must Not Follow Max Completed

A consumer polls a batch and dispatches:

```text
offset 50 -> worker A  DONE
offset 51 -> worker B  SLOW
offset 52 -> worker C  DONE
offset 53 -> worker D  DONE
```

The valid checkpoint is 51 (next after 50), **not 54**.

### Completion Tracker Pseudocode

```text
state per TopicPartition:
  nextCommittableOffset
  completedOffsetsSet
  outstandingAttempts

onDurableSuccess(offset):
  mark offset complete
  while nextCommittableOffset is complete:
      remove it from completed set
      nextCommittableOffset += 1
  commit nextCommittableOffset only if
      this consumer still owns partition generation
```

### Memory and Backpressure

If offset 51 stalls while thousands of subsequent offsets finish, `completedOffsetsSet` can grow large. Bound in-flight counts per partition and pause input at a threshold rather than processing endlessly while the checkpoint stays stuck.

### Order-Sensitive Sinks

If updating an account/order via deltas, never process two events for the same aggregate out of order and expect a contiguous checkpoint to save you. Checkpoints track delivery progress; entity state needs its own **ordering/transaction/revision logic**.

## 25. Consumer Group Rebalances: Can an Old Processor Still Commit?

When group members join/leave, partitions shift to other consumers:

```text
Consumer A owns partition P
  poll offset 104
  dispatch slow worker W

Group rebalance
  P reassigned to Consumer B
  B starts at last committed checkpoint

W wakes and writes late
```

If W still writes with stale ownership, **two consumers may concurrently apply effects** for the same event.

### Safeguards

- In the revoke callback, stop dispatching new work, finish or cleanly cancel in-flight work, and commit **only the safe prefix** while still valid.
- After revocation, the old worker must not commit offsets for partitions it no longer owns.
- Enforce **generation/lease fencing** at the sink when using long async tasks or transferable ownership.
- When an external side effect cannot be fenced, rely on provider idempotency and reconciliation.
- Never share one Kafka `Consumer` across multiple worker threads polling/committing concurrently.

### Rebalances Do Not Guarantee One Active Handler at Every Physical Instant

The broker controls group assignment/commits, yet a task dispatched prior to revocation can still be running on a CPU or making a network call. **Nominal exclusive assignment does not mean external effects are fenced.**

### `max.poll.interval.ms` and Long Workloads

If a consumer processes too long without polling, the group may consider it dead and trigger a rebalance. The fix is not blindly raising timeouts forever: consider bounded dispatching, pause/resume, worker isolation, and manual tracking.

## 26. Checkpoints Inside the Sink Transaction Itself

One way to shrink the dual-write window is persisting the **consumer checkpoint alongside the business effect in the same NoSQL transaction**, when both share a supported authority:

```text
BEGIN SINK TRANSACTION
  apply OrderPaid to order_projection
  update checkpoint(topic, partition, consumerGroup) to 105
COMMIT
```

On restart, the consumer **reads the checkpoint from the sink** and `seek`s the source stream to the matching offset. Both share a single commit point at the sink.

### Required Preconditions

- The transaction is genuinely atomic across projection + checkpoint.
- The checkpoint record distinguishes topic, partition, group, and source incarnation.
- Only one valid owner can update the checkpoint; enforce CAS/generation fencing on rebalances.
- Advance checkpoints by **contiguous prefix**, not highest seen record.
- Source offsets remain within retention, or a snapshot/recovery plan exists.
- Define how to reconcile when Kafka committed offsets and sink checkpoints diverge.

### Not Every Multi-Key NoSQL Transaction Exists

A DynamoDB item/transaction and a MongoDB transaction have different boundaries than a Redis Cluster or Cassandra partition. Never assume a distributed transaction spans a datastore and a Kafka broker.

### Why Still Use Kafka Offset Commits?

You can commit Kafka offsets for **observability/operational convenience**, while treating the sink checkpoint as the source of truth for progress. Define which authority wins if they differ, and never take the **max of the two offsets** because that can skip unprocessed gaps.

## 27. Checkpoints and External APIs: Need a Durable Workflow

A handler receives `OrderPaid` and sends an email:

```text
Consume OrderPaid
Call email provider
Checkpoint offset
```

The provider may **have sent the email while the response was lost**. A timeout cannot prove the email was not sent. Retrying can send twice.

### Pattern

1. Create a durable notification job with **`eventId`/`notificationId`** inside the sink/inbox transaction.
2. Commit the input processing checkpoint once the job is durably accepted.
3. A dedicated worker sends the email with an idempotency key if supported by the provider.
4. Record status `SENT`/`UNKNOWN`/`RETRYABLE`/`FAILED_FINAL`.
5. Reconcile against provider references before any retry that risks duplication.

This changes the semantics:

- The input event is considered “successfully processed” when the **durable notification intent is persisted**.
- **Email delivery** is a separate workflow with its own checkpoint/status.

Never report “email sent” to the business solely because the Kafka consumer offset committed.

### When Provider Idempotency Is Absent

Sometimes a single external effect cannot be strictly guaranteed. Document the duplicate risk, choose a retry/manual-review policy, and include business reconciliation in requirements; never claim unproven exactly-once guarantees.

## 28. Poison Messages, Retries, and DLQs

An event cannot be processed due to:

- Malformed payload.
- Incompatible schema version.
- Unknown enum value.
- Missing reference that the source will eventually supply.
- Transient sink unavailability.
- Permission/tenant mismatch.
- Violated business invariant.

Without an error policy, one record can **block an entire partition** forever.

### Classification

| Error | Suggested handling |
|---|---|
| Timeout/transient sink outage | Bounded retry with backoff/jitter |
| Rate limiting | Respect `retry-after`/quotas |
| Temporary missing dependency | Retry/reconcile per source revision |
| Malformed payload | Quarantine/DLQ preserving safe raw reference |
| Unsupported schema | Pause/route to DLQ, alert incompatibility |
| Tenant scope violation | Security incident; never silently skip |
| Already-applied duplicate event | No-op, then may checkpoint |
| Permanent business rejection | Terminal status per contract, audited |

### Can You Commit the Offset After Sending to a DLQ?

**Conditionally.** If policy states “durably moving to a DLQ for later handling” satisfies the main consumer's responsibility, you may commit the offset **after the DLQ append succeeds durably**. The DLQ then has its own **processing workflow and checkpoint**.

Never commit before the DLQ ACK and assume the event was preserved.

### Kafka Transactions for DLQs

If the DLQ is also a Kafka topic and the input offset sits inside a properly configured Kafka transaction, you can atomically commit **DLQ record + consumed offset** within Kafka scope. If the DLQ is an external database, use an appropriate idempotency/outbox pattern.

### Ordering Risks When Skipping

If record at offset 103 carries a critical delta and goes to a DLQ, continuing to apply delta 104 can corrupt state. A “quarantine and continue” policy must depend on **event type**, dependencies, and repairability—never simply wanting offsets to advance.

## 29. Retention: A Stalled Checkpoint Does Not Keep Data Forever

Kafka and many change streams have **finite retention**. On a long consumer outage:

```text
Committed offset 100
Broker log now retains only offsets >= 500
Consumer restarts -> offset 100 no longer available
```

No simple retry can re-read records already purged from the live source.

### Planning Needed

- Monitor lag as both **offset lag** and **time lag**.
- Alert before gaps approach the retention window.
- Scale capacity or resolve poison messages to avoid stalling.
- If history is lost: recover from backups/snapshots/alternate replays or rebuild the projection from source via data-specific mechanisms.
- Never silently auto-reset to `latest` on critical consumers; that drops an entire span of events.

### Offsets Outside Retention

`auto.offset.reset=earliest` moves the consumer to the **earliest still-retained record**, not back in time to fetch retention-purged data. `latest` is also not “resume from last checkpoint”; it skips the backlog.

### Inbox Retention

If events can replay after 30 days while inbox dedup IDs have a 7-day TTL, the system can re-apply older events. Align retention with **possible source replays, broker retention, DLQ/redrives, snapshots, and external provider windows**.

## 30. CDC Sources Also Feel Backpressure from Checkpoints

Unlike a consumer reading a durable broker log, a CDC connector reads the **source database's transaction log**.

For example, PostgreSQL logical replication can retain WAL segments due to replication slots or lagging consumers. A connector failing to advance confirmed positions can cause **WAL disk growth** at the source, requiring monitoring and limits.

MongoDB Change Streams depend on remaining change log/oplog history to resume. If a consumer disconnects too long and its token leaves history, resnapshot/rebuild mechanisms are needed.

### Two Sides of Checkpointing

- **Advancing too early:** risks losing events during handoff.
- **Advancing too slowly:** increases log retention/backlog/disk pressure and latency.

Therefore, designs must optimize not only for “zero lost messages,” but also **steady durable progress, bounded resources, and recovery strategies**.

### Monitor Source Retention

Do not watch Kafka consumer lag alone. For CDC, also monitor source WAL/oplog retention headroom, slot lag, connector publish failures, snapshot progress, and whether the source still retains history to resume.

## 31. MongoDB Change Streams: Checkpointing via Resume Tokens

MongoDB Change Streams return change events carrying a **resume token**, typically in the change event's `_id` field. This is a token for the **stream resume protocol**, not an arbitrary application event ID, and must not be parsed into a simple numeric offset.

Conceptual example:

```json
{
  "_id": { "_data": "opaque-resume-token" },
  "operationType": "update",
  "ns": {
    "db": "shop",
    "coll": "orders"
  },
  "documentKey": { "_id": "ORDER-1001" },
  "updateDescription": {
    "updatedFields": { "state": "PAID" }
  }
}
```

This event is illustrative; real events vary by operation, stream scope, and MongoDB version.

### Safe Order in a CDC Relay

```text
1. Read change event E with token T.
2. Transform E into business event with stable identity.
3. Publish E to durable broker; wait for required ACK.
4. Persist checkpoint T under correct stream identity.
5. Continue.
```

If a crash occurs between steps 3 and 4, resuming from the old token republishes E. Consumers need event identity/deduplication.

If T is persisted **before** the broker durably accepts E, a crash causes the connector to **skip E** upon resuming.

### Resume Options Are Not All Identical

Options like `resumeAfter`, `startAfter`, and `startAtOperationTime` have different preconditions and support scopes depending on MongoDB version and stream state. In particular, an `invalidate` event affects how resuming works. Never copy a token from another stream/pipeline and assume it is valid.

### Tokens Must Belong to the Right Stream

Checkpoints should include:

- Cluster/connection identity per managed topology.
- Database/collection/stream scope.
- Pipeline/options compatible with resuming.
- Resume token received from the stream.
- Consumer/connector ownership or generation.

### When History Has Been Truncated

If a token can no longer resume because history/oplog rolled over, the connector must not silently start from “now” and drop a data gap. Report **recovery required**, run resnapshot/rebuild, or recover from another historical source.

### Full Document Lookup Is Not the Event's Source Snapshot

In change streams, fetching the current full document has specific semantics. A document may mutate **after** the event's mutation yet **before** the lookup, so never assume every `fullDocument` lookup is the exact after-image at event time. If the business needs exact before/after state and revisions, use source-supported features/settings or build explicit event payloads.

## 32. PostgreSQL WAL CDC: Reading an LSN Differs from Confirming an LSN

A CDC connector reading PostgreSQL's logical change stream encounters several milestones:

```text
Database WAL record written/committed
   |
   v
Logical replication sender
   |
   v
Connector receives changes up to LSN X
   |
   v
Broker publication and durable ACK
   |
   v
Connector reports/persists safe source position
```

The **WAL LSN** (*Log Sequence Number*) is a position in PostgreSQL's log, not a Kafka offset. A single source transaction can produce multiple records/change events; handle transaction boundaries and connector metadata properly.

### Do Not Conflate These Milestones

- LSN **read up to**.
- LSN **delivered into connector buffers**.
- LSN whose **corresponding events the broker durably received**.
- LSN **confirmed safe** by the connector/checkpoint mechanism.
- Position where the replication slot must still **retain WAL** for replay.

These milestones can differ by protocol/connector configuration. Never take the latest offset of a Kafka partition and convert it into a Postgres LSN.

### Backpressure Impacts the Source Database

If a replication slot fails to advance due to a stalled connector, WAL segments accumulate and can fill disk. This is a critical operational hazard: a source connector down too long does not merely leave search stale—it threatens primary storage.

### One Source Transaction Has Multiple Row Changes

If a transaction updates order, payment ledger, and outbox together, the connector must preserve source log/transaction boundary semantics when publishing. If a sink expects an **aggregate-consistent snapshot**, processing three disconnected row changes without transaction context can expose temporary inconsistencies.

## 33. Kafka Connect and Debezium: Source Offsets Are Not Sink Offsets

A Kafka Connect **source connector** typically tracks:

```text
sourcePartition:
  which database/stream/shard?

sourceOffset:
  up to which source log position?
```

When written to Kafka, a CDC record also receives a **Kafka topic/partition/offset**. These two positions belong to **two different log systems**.

Conceptual example:

```text
Source DB: change position S=LSN-X
Kafka output: topic=orders.cdc, partition=3, offset=948

Source connector checkpoint: S
Consumer checkpoint: 949 for topic partition 3
```

### Connector Offset Storage

In Kafka Connect deployments, source offsets and connector metadata reside in an offset backing store chosen by runtime/config. Exact formats are connector-specific. Never hand-edit an offset key and assume it will resume safely.

### Debezium Snapshot + Streaming

Debezium has connector-specific snapshot/streaming/change-event metadata mechanisms. Source offsets may encode snapshot progress, log positions, and more. Never force everything into a `long offset`.

### Heartbeats

Some connectors emit heartbeats to indicate progress when a partition/source sees few changes. A heartbeat does not mean “a business mutation was processed.” Understand whether heartbeats advance checkpoints or affect lag metrics under your connector config.

### Kafka Producer ACK Does Not Mean Sink Applied

If Connect source publishing succeeds and the source checkpoint advances, the search worker can still lag behind. Downstream progress belongs to Kafka retention + consumer group offsets. That is why monitoring separates **source connector lag** from **consumer lag**.

## 34. DynamoDB Streams: Per-Shard Sequence Numbers

DynamoDB Streams emits item change records with stream/shard metadata and sequence ordering per protocol.

A worker may process:

```text
Stream S
  Shard A: sequence 101, 102, 103
  Shard B: sequence 501, 502
```

**Never compare** 103 on shard A with 501 on shard B to infer global transaction order.

### Iterators Are Not Checkpoints

A **shard iterator** is an API mechanism to read records at a position, with its own lifetime/limits. Checkpoints must durably store sequence/record identity and shard lineage so the worker can reconstruct iterators on restart.

### Shard Splitting/Resharding

A stream can spawn new shards with parent/child relationships. Workers must obey the API's ordering/lineage contract, checkpoint per shard, and avoid applying child-shard records in ways that violate designed ordering guarantees.

### Finite Retention

Never treat streams as permanent backups. If a worker stops longer than record retention, you may need to rescan the DynamoDB table/source, rebuild projections, or use alternate recovery data. During rebuilds, handle updates occurring during the scan and the handoff boundary to the stream.

### Lambda Event Source Mapping

When using AWS Lambda to read streams, *batch success/failure handling* and retry semantics depend on the event source mapping and configuration. Never treat “the function was invoked” as proof the batch was checkpointed. With partial batch responses, understand which records replay per the API rather than computing checkpoints from max successful sequences.

## 35. Redis Streams: `XACK` Differs from `XDEL`

Redis Streams consumer groups differ from Kafka yet raise similar ACK questions.

Example:

```redis
XGROUP CREATE order-stream search-workers 0 MKSTREAM
XREADGROUP GROUP search-workers consumer-1 COUNT 1 STREAMS order-stream >
```

After a consumer reads an entry, it sits in the group's **Pending Entries List (PEL)**. The consumer should apply the effect to the NoSQL sink before ACKing:

```redis
XACK order-stream search-workers 1699999999999-0
```

The ID is illustrative. `XACK` marks the entry **processed/acknowledged by the group** per Redis Streams mechanics; it **does not delete the entry from the stream**. `XDEL` is a separate command modifying stream entries.

### Crash Windows

```text
Receive entry -> XACK -> crash before sink
    => entry no longer pending for this group; effect lost.

Receive entry -> sink commit -> crash before XACK
    => entry remains pending; can be claimed/replayed.
```

### Pending Entries and Claiming

When a consumer dies, another consumer can inspect pending entries and claim/recover them via supported APIs (such as pending/auto-claim mechanisms in supporting versions). Retries/idempotency remain necessary because the old worker might recover.

### Retention/Trimming

Stream trimming or deletion can remove data before a group finishes processing. Understand how PEL metadata relates to stream entries in your version/config. Never assume ACKing later guarantees entries remain available for replay. Bound retention, pending age, and recovery policies.

### Redis Durability/Failover

Redis replication/persistence differs from Kafka's commit log. An ACK after a primary write does not necessarily survive every failover. Pick an appropriate durability contract if the stream carries critical events.

## 36. Initial Snapshots and Transitioning to Streaming Without Gaps

A new consumer wants to build a search index from all 10 million orders. Reading CDC only from start time misses older orders that receive no updates. You need **snapshot + stream**.

```text
T0: Start snapshot / establish log boundary
T1: Scan historical documents
T2: Concurrent writes continue at source
T3: Catch up changes during snapshot
T4: Finish snapshot, enter steady-state CDC
```

### Wrong: Scan First, Then Enable CDC

```text
T0 scan begins
T1 order O1 updated while scan running
T2 scan finishes
T3 CDC subscription starts from "now"
```

The update at T1 can disappear from both the final snapshot and the CDC tail depending on scan semantics. This is a **snapshot-to-stream gap**.

### A Strategy with Safe Boundaries

1. Establish a replayable source log cursor/boundary at the appropriate point.
2. Snapshot data under the consistency model supported by the source.
3. While the snapshot runs, retain changes occurring after the boundary in a sufficiently durable log/buffer.
4. Apply snapshot rows and changes with source revisions/ordering rules so stale state cannot overwrite newer state.
5. Checkpoint **snapshot progress** and **log positions** per protocol.
6. Declare “caught up” only after applying required changes past the cutover boundary.

### A Snapshot Cannot Be Described by One Offset Alone

A checkpoint might look like:

```json
{
  "phase": "SNAPSHOT",
  "collection": "orders",
  "lastScannedKey": "ORDER-4000000",
  "streamBoundary": "opaque-source-position",
  "targetSchemaVersion": 3
}
```

This structure is illustrative. Consistent snapshotting differs across MongoDB change streams, DynamoDB tables, and PostgreSQL tables; use connector support where available rather than inventing cluster-wide transactions.

## 37. Race Between Snapshot Rows and CDC Updates

Suppose:

```text
Snapshot scan reads ORDER-1 revision 7.
CDC observes update to revision 8.
Sink applies CDC revision 8.
Snapshot worker later writes revision 7.
```

If the snapshot writer performs a blind upsert, the projection regresses from v8 to v7.

### Required Guard

```text
applySnapshotRow(row):
  update only when row.revision > current.sourceRevision

applyCdcEvent(event):
  update only when event.revision > current.sourceRevision
```

These checks must execute **atomically at the sink**. However, for **delta-only events** requiring contiguous revisions, keeping only the max revision is insufficient.

### Snapshot Progress Must Also Be Durable

If scanning 9 million rows crashes before saving a snapshot checkpoint, startup re-scans many rows. That beats dropping data when sink updates are idempotent, yet consumes heavy resources; persist progress and enforce rate limits.

### Premature “Snapshot Complete” Checkpoints

Marking complete before all rows reach the sink creates a hole: restart switches straight to CDC and skips unscanned rows. Transition phases only when cutover conditions hold.

## 38. One Source Transaction Can Emit Multiple Events

Example source transaction:

```text
TX-1001:
  Update order O1 -> PAID
  Insert payment ledger L1
  Insert outbox notification N1
COMMIT
```

A connector may emit multiple records. A downstream consumer might process:

```text
order updated    -> sink committed
payment ledger   -> sink pending
notification     -> sink pending
```

If a read model requires an **atomic snapshot of the whole transaction**, per-record checkpointing alone does not provide atomic visibility. You need a protocol recognizing source transaction boundaries, buffering/grouping, or sink transactions within supported API scope.

### Do Not Group Unrelated Sources into Fake Transactions

If a connector drops transaction IDs/boundaries or disparate sources lack a shared transaction authority, you cannot arbitrarily group events by timestamp and claim transactional consistency.

### Should an Event Be a Business Fact or a Row Mutation?

Raw CDC row mutations can lack business context. An **outbox event** can carry a transactionally committed business fact. Pick event types based on sink needs rather than assuming every CDC update statement means “payment completed.”

## 39. Deletes, Tombstones, and Checkpointing Delete Events

A NoSQL document is deleted:

```text
Source: DELETE customer C01
CDC: CustomerDeleted event
Sink: remove/mark deleted in search
Checkpoint: advance only after durable handling
```

If the consumer checkpoints before updating the search index, a deleted customer at the source can **remain searchable indefinitely**.

### Physical Deletion Differs from Logical Deletion

A sink can keep a tombstone:

```json
{
  "tenantId": "T01",
  "customerId": "C01",
  "sourceRevision": 30,
  "deleted": true
}
```

Tombstones/versions block a late-arriving `CustomerUpdated` event from resurrecting the record.

### Tombstone and Inbox TTLs

If tombstones get garbage-collected while stale replays can still arrive, the sink can resurrect deleted records. Align retention with source logs, broker logs, DLQ redrives, restored snapshots, and rejoin policies.

### Privacy

Delete events may require purging caches, indexes, projections, and backups per policy; one consumer's checkpoint does not mean every physical copy has been erased. Each downstream needs its own completion tracking and audit trail.

## 40. Schema Evolution and Checkpointing Unreadable Events

A CDC event may contain:

```json
{
  "eventType": "OrderPaid",
  "eventSchema": 4,
  "payload": {
    "amountMinorUnits": 500000,
    "currency": "VND"
  }
}
```

The consumer only understands schema 3. If it reads offset 104 and commits 105 before decoding, event 104 can be silently dropped.

### Clear Policies

- **Backward/forward compatibility:** decoders handle new schemas per contract.
- **Pause & upgrade:** hold checkpoint, deploy updated reader, replay.
- **Quarantine/DLQ:** durably route the event to a separate path so the main consumer advances, if the business permits.
- **Fail closed:** for security/financial events, never guess fields or substitute unsafe defaults.

### A Schema Registry Does Not Eliminate Business Policy

A registry manages schemas and compatibility; it cannot automatically decide “when `total` switches from VND to minorUnits, what default value is safe.” You need both semantic versioning and migration plans.

### What Versions Should Checkpoints Store?

Source checkpoints do not need the schema of every message, yet snapshot/connector states may need **schema history/serialization versions** to resume. A checkpoint that cannot be deserialized after a deploy blocks recovery; plan migrations or keep controlled legacy decoders.

## 41. Defining “Successful Processing” per Consumer

An `OrderPaid` event can have three subscribers:

```text
                   OrderPaid
                      |
       +--------------+--------------+
       |              |              |
       v              v              v
   Search index     Email service   Analytics
   update index     schedule mail   aggregate view
```

Subscribers do not necessarily share the same definition of success:

| Subscriber | Action considered successful before checkpointing | Remaining work |
|---|---|---|
| Search indexer | Search mutation durably accepted per sink contract or durable intent recorded | Refresh lag may remain |
| Email orchestrator | Durable notification job/outbox persisted | Provider sends email and reports status later |
| Analytics aggregator | Event applied to aggregate + dedup ledger atomically | Downstream dashboard refresh |
| Billing projector | Ledger/projection transaction committed | External audit/reconciliation if any |
| Audit archiver | Object/batch durably written per storage contract | Index/search archiving, retention policy |

If a subscriber is only responsible for **creating a durable intent** for another worker, checkpointing after persisting the durable intent makes sense. Still, APIs/reports must say “job accepted,” not claim “email sent.”

### A Suggested State Machine

```text
RECEIVED
    |
    v
VALIDATED
    |
    v
APPLYING -----> RETRYABLE_ERROR ------> RETRYING
    |                                      |
    |                                      +----> APPLYING
    v
APPLIED_DURABLE
    |
    v
CHECKPOINT_PENDING
    |
    +--> CHECKPOINT_COMMITTED

Permanent failure -> QUARANTINED/DLQ (durable alternative)
Unknown sink outcome -> RECONCILIATION_REQUIRED
```

Not every project needs to persist all these states for every delivery. However, **explicit modeling** ensures checkpoints sit in the right place and metrics are classified accurately.

## 42. The Checkpoint Store Itself Can Fail or Time Out

Suppose the sink updated order v8 and the consumer calls `commitSync(offset=105)`, then the broker/network times out. Two worlds:

**A — Checkpoint genuinely did not persist:**

```text
Sink v8 exists
Committed offset remains 104
Restart -> reprocess 104
```

**B — Checkpoint persisted, response lost:**

```text
Sink v8 exists
Committed offset is 105
Caller sees timeout
Restart -> 105
```

From a timeout alone, the app cannot tell A from B. Usually it does not need to in order to preserve correctness **if effects are idempotent and retries/restarts are controlled**.

### Never Increment the Offset Extra Times

If committing 105 is ambiguous, never “try 106 just to be sure.” Offset 106 skips record 105 if it was not yet handled.

### Prevent Old Commit Callbacks from Regressing Checkpoints

With async commits, callbacks can arrive out of order; retrying an older low-offset commit can regress progress if unmanaged. Enforce **monotonic checkpoints per partition/ownership generation** and avoid uncoordinated racing commits.

### When the Checkpoint Store Is Partitioned

Never let a consumer keep marking events done in RAM and continue processing unboundedly when checkpoints fail to persist and retention is draining. Pause/throttle intake, mark degraded, keep buffers bounded, and retry with backoff.

## 43. Idempotency Keys and Retention During Replays

An event identity may require:

```text
subscriberId
sourceSystemId
tenantId
eventId
```

If the same `eventId=42` occurs in two different source clusters, deduplicating solely by `42` can wrongly drop a valid event. When an event is republished to a new topic, keep its business `eventId` stable so deduplicating subscribers recognize it.

### Kafka Offsets Are Not Always Business IDs

A relay can republish the same event at:

```text
first publish:  topic A, partition 0, offset 104
second publish: topic A, partition 0, offset 109
``

Two different Kafka offsets, yet **the same logical event**.

### Intentional Reprocessing of an Event

For example, rebuilding a search index via old-event replay:

```text
same eventId EV-9081
subscriberId = search-indexer-v2
```

If it shares the `search-indexer-v1` inbox ledger, the replay is treated as a duplicate and fails to populate the new index. Hence dedup scopes sometimes include a **sink generation/rebuild ID**. However, issuing a new generation for a **payment effect** would charge again; never apply rebuild patterns mechanically to financial effects.

### Retention

A ledger holding `eventId`s for 7 days while a DLQ can redrive after 30 days is unsafe for non-idempotent effects. Base retention on the **practical replay window**, not broker retention alone.

## 44. Checkpoints and Sinks Without Shared Authority: Practical Options

| Architecture | Strengths | Risk window |
|---|---|---|
| Sink commit → Kafka offset commit | Easy to implement, at-least-once | Replay after sink commit |
| Kafka offset commit → sink commit | May reduce replays | **Lost effect** on crash |
| Inbox + sink effect in one DB tx → offset commit | Duplicates do not repeat effects within DB | Offsets can replay; needs retention |
| Sink effect + sink checkpoint in one transaction | Single commit point at sink | Rebalance/fencing, source log retention |
| Kafka transaction output + Kafka input offsets | Atomic within Kafka boundary | External DB/API outside transaction |
| Durable outbox job → checkpoint → external worker | Decoupled, clear responsibilities | External job needs retry/idempotency/status |
| Idempotent full-state projection by revision | Tolerates replays/out-of-order for some events | Unsuited to deltas/gaps without repair |

Choose based on invariants and authority. A system can combine patterns: transactional outbox at source, Kafka log in the middle, transactional inbox at sink, and reconciliation with payment providers.

### Do Not Demand “One Transaction Across Everything” and Accidentally Lock the System

Cross-system distributed transactions carry heavy cost and limits; not every service/NoSQL engine supports them. A durable workflow with state machines, idempotency, and compensation is often the right design when whole-system atomicity is infeasible.

## 45. Checkpoints, Visibility, and Projection Consistency

Suppose the sink is Elasticsearch/OpenSearch:

```text
T0 index update accepted
T1 consumer commits offset
T2 search query still returns old result
T3 refresh makes new result visible
``

There is not necessarily a bug: **write acceptance** and **search visibility** have distinct semantics. If the consumer succeeds at T0 and commits its checkpoint, the read model still lags until refresh.

### Define the Contract

- If the goal is “event durably accepted by search engine,” ACK after the matching write contract response.
- If the goal is “immediately query-visible,” use API-supported refresh/read-after-write strategies (at a performance cost) or read from the authoritative source.
- If the goal is “all dashboards updated,” multiple sinks/replicas sit behind it; one consumer's checkpoint does not prove whole-pipeline convergence.

### Naming Metrics

Do not use a single `processed_total` metric for all stages. Split them:

```text
events_fetched_total
events_sink_applied_total
events_checkpoint_committed_total
events_projection_visible_total (if measurable)
``

## 46. Latency and Throughput When Committing Checkpoints

Committing offsets after every event is easy to reason about, yet adds overhead. Batch commits improve throughput at the cost of larger replay windows after crashes.

Example:

```text
Rate: 1,000 events/s
Checkpoint every 10 s
Potential replay window from checkpoint lag: about 10,000 events
``

These numbers are **steady-state estimates**, not SLAs; event sizes, partition throughput, batch boundaries, and crash timing govern actual behavior.

### Two Optimization Axes

1. **Performance:** reduce commit frequency via batching.
2. **Recovery:** limit replay volume, catch-up lag, and sink pressure.

If handlers are idempotent and the sink has headroom, replaying a few thousand events is acceptable. If every event invokes an expensive external provider, build a durable workflow first before increasing batch sizes.

### Committing Too Frequently

- Increases request load on broker/offset store.
- Raises network overhead and p99 latency.
- Can cause contention across many consumers.

### Committing Too Infrequently

- Increases replay size on crashes/rebalances.
- Lengthens recovery time.
- Raises retention-expiry risks when progress stalls.

### Hybrid Policies

Commit when:

- N events have been **contiguously** applied.
- Or T seconds have elapsed.
- Or prior to revocation/shutdown while ownership still holds.

Checkpoints must never pass incomplete offsets and must keep in-flight state bounded.

## 47. Observability: Measure Lag at the Right Layer

A dashboard can separate:

### Source → Connector

- Commit time/position of source mutations.
- CDC connector last-read source position.
- Connector safely checkpointed/published source position.
- Source WAL/oplog/stream retention headroom.
- Snapshot progress/phase.
- Connector error/restart counts.

### Connector → Broker

- Produce ACK latency/errors.
- Broker topic partition end offsets.
- Backlog event age.
- Duplicate publish/retry attempts.

### Broker → Consumer

- Committed offset per topic-partition.
- Last fetched position.
- Last durably applied position.
- Contiguous completion watermark (offset-based, distinct from event-time watermark).
- Consumer lag (records and time).
- Poll/rebalance frequency.

### Consumer → Sink

- Sink write latency/errors.
- Inbox dedup hits.
- Unknown sink commit outcomes.
- Version conflicts/stale events ignored.
- DLQ/quarantine backlogs.
- Projection/read visibility lag.

### Ops

- OOM/restart events.
- Checkpoint store failures.
- Worker lease/fencing rejections.
- Redrive duration.
- Time to rebuild projections.

Actual metric names depend on your Kafka exporter, MongoDB/Redis/drivers, connectors, and infrastructure. **Never measure system-wide lag with a single Kafka offset.**

## 48. Distinguishing Three Kinds of Lag

### Record/Offset Lag

\[
\mathrm{lagRecords}_p =
\mathrm{endOffset}_p-\mathrm{committedOffset}_p
\]

This illustrative formula uses offsets from the **same partition and semantics**. It tells how many log positions remain uncheckpointed, not time-based data staleness directly.

### Processing-Time Lag

```text
now - time when event was durably applied
``

Account for clock skew, queue delays, retries, and source event timestamps. Events without reliable timestamps make exact time lag hard to compute.

### End-to-End Freshness Lag

```text
source commit time -> query-visible sink state time
``

This is usually the metric the business cares about most: how long until a user sees a PAID order in search? Measuring it requires verified source revisions/timestamps and read-visibility probes, not just broker checkpoints.

### Example

```text
Kafka lag = 0
Search visibility lag = 2 seconds
``

Both numbers can simultaneously be true due to index refresh intervals or stale caches.

## 49. Runbook: Consumer Stuck at an Offset

### Step 1 — Identify Context

Record:

```text
consumerGroup
topic / partition / offset
eventId / aggregateId / revision
source connector and source position
sink target and deployment version
``

Avoid logging PII, credentials, or sensitive full event payloads without authorization and redaction controls.

### Step 2 — Check Whether the Record Still Exists in the Log

Verify earliest/latest offsets, retention gaps, and topic recreation/repartitioning. If data is gone, do not retry forever.

### Step 3 — Classify the Stall Cause

- Sink unavailable.
- Poison event/schema incompatibility.
- Deadlocks/long transactions.
- Retry storms/rate limits.
- Group rebalances.
- Offset store errors.
- Worker applied effect but failed to commit offset.

### Step 4 — Verify Business Effect at the Authority

Check the inbox/event ledger, projection revision, transaction outcome, or provider reference. **Never conclude from a consumer log saying “handler started” that the effect succeeded.**

### Step 5 — Choose Recovery

- Retry with the same `eventId` when idempotent.
- Pause and deploy a schema fix.
- Reconcile unknown commits.
- Route durably to a DLQ if policy permits.
- Rebuild snapshots when log gaps prevent replay.

### Step 6 — Never Blindly Advance Offsets

An admin command shifting offsets can drop thousands of events. Use it only with a **change ticket, audit trail, snapshot/repair plan, and scope sign-off**. For monetary/permission/audit events, prove impact before skipping.

### Step 7 — Observe After Remediation

Confirm lag drains, DLQ/inbox health, source retention headroom, accurate sink revisions, and zero duplicate business effects.

## 50. Runbook: Duplicate Effect Observed Despite Correct Checkpoint

Suppose a report finds two emails or two counter increments for the same `eventId`.

### Investigation Timeline

```text
Event published
Worker A sink commit
Worker A crash before checkpoint
Worker B reprocess
Worker B sink commit
Checkpoint advances
``

This can be an at-least-once consumer delivering normally while the **sink lacks idempotency**.

### Fix Root Cause

- Check whether `eventId` stayed constant across republishes.
- Check whether inbox claims are atomic with side effects.
- Check whether consumer group rebalances left an old worker running.
- Check whether ledger TTL is shorter than the replay window.
- Check whether exception handlers retried external APIs with a new ID.
- For counters, verify whether retries incremented twice or analytics aggregation duplicated rows.

### Remediate Impact

If a double charge occurred, follow payment/refund workflows and audits; do not simply delete a log row to “fix the count.” Search projections can rebuild from source; already-sent emails cannot be rolled back like a DB transaction.

### Business Conclusion

A clean checkpoint does not prove business exactly-once. A system can cleanly checkpoint **after two side effects** if the handler is not idempotent.

## 51. What Do Checkpoints Protect During Disaster Recovery?

After losing an entire sink cluster, recovery may face:

- Sink backup at time B.
- CDC/broker log still retaining events after B.
- Consumer checkpoint at time C, where C is ahead of B.

If you restore the sink to B yet resume the consumer from checkpoint C:

```text
Sink restored before events B..C
Consumer starts after C
=> missing effects in rebuilt sink
``

### Coordinate with the Source of Truth

Options:

1. Restore **sink and checkpoints from the same consistent backup**.
2. Rewind/replay from before the sink backup and rely on idempotent handlers.
3. Rebuild the sink from authoritative source snapshot + CDC.
4. Use a new replay generation with its own inbox scope for projections, while avoiding repeating external effects.

### RPO/RTO

- **RPO:** maximum data/events that can be lost after a disaster per architecture/retention.
- **RTO:** how long it takes to restore the service/read model to usable state.

Checkpoints contribute to both; retention, backup consistency, replication, replay throughput, and external side effects matter just as much.

### Do Not Arbitrarily Copy Checkpoints Across Environments

Topic/stream identity, partition layout, incarnation, source cluster ID, and sink snapshot must match. Offsets restored onto a recreated topic can point to completely different records or fail to exist.

## 52. Fault-Injection Plan: Inject Faults in Dangerous Windows

Test in **lab/staging with synthetic data**; never intentionally break networks or purge production logs.

| Fault injection point | Expected if design is sound | What to observe |
|---|---|---|
| After `poll`, before sink write | Event replays | Offset did not advance |
| After offset commit, before sink write (anti-pattern) | Test exposes lost effect | Projection missing record |
| After sink commit, before offset commit | Replay does not double effect | Inbox duplicate / revision guard |
| Lost sink commit response | Reconciles unknown state | No new effect with different ID |
| Lost offset commit response | May replay; stays safe | Ledger catches duplicate |
| After source log read, before broker ACK | Connector safely re-reads/republishes | Source checkpoint has not passed record |
| After broker ACK, before source checkpoint | Duplicate publish possible | Stable event identity |
| Consumer rebalance during async work | Old owner fenced or side effect idempotent | Generation/lease logs |
| Offset 12 pending, 13-15 done | Does not commit past 12 | Contiguous progress |
| Consumer offline longer than retention | Explicitly reports recovery gap | No silent reset to latest |
| Mongo resume token falls out of history | Resnapshots/rebuilds per policy | Error not swallowed |
| Concurrent CDC snapshot and update | Newer source revision not overwritten by old snapshot | Projection revision |
| Out-of-order delete/update | Deleted state does not resurrect | Tombstone/version guard |
| Kafka batch partial failure | Does not skip failed record | Per-item status, checkpoint |
| DLQ publish timeout | Input offset not committed | Event not lost |
| Search write ACK before refresh | Processed vs. visible status distinguished | Read visibility lag |
| Old sink backup + newer offset restored | Gap detected/replayed | Consistent restore |
| Inbox ledger TTL before redrive | Test catches duplicate risk | Retention policy |
| Provider ACK lost after charge | Does not re-charge with new ID | Provider reference/status |
| Source WAL backlog grows | Alerts before disk fills | WAL/slot headroom |

### Evaluation Criteria

A test must ask more than “did the consumer restart?” It must verify:

1. No records are dropped outside documented policy.
2. Replays create no duplicate business effects beyond contract.
3. Checkpoints reflect a **durably processed contiguous prefix**.
4. Poison messages cause no silent data drops.
5. Source/broker retention remains sufficient for recovery.
6. Read models meet promised correctness and freshness.
7. Stale workers cannot commit after ownership transfers.

## 53. Mini-Lab: Computing Checkpoints for a Parallel Batch

Suppose a source partition has:

```text
Committed offset initially: 20
Delivered offsets: 20,21,22,23,24,25
```

Workers complete in this order:

```text
Time T1: 20 complete
Time T2: 23 complete
Time T3: 22 complete
Time T4: 24 complete
Time T5: 21 complete
Time T6: 25 complete
``

Contiguous completed prefix:

| Time | Completed set | Next committable offset |
|---|---|---|
| Start | empty | 20 |
| T1 | {20} | 21 |
| T2 | {20,23} | 21 |
| T3 | {20,22,23} | 21 |
| T4 | {20,22,23,24} | 21 |
| T5 | {20,21,22,23,24} | 25 |
| T6 | {20,21,22,23,24,25} | 26 |

Never commit 24 at T2 just because offset 23 finished; that skips offsets 21 and 22. If a crash happens at T4, replay resumes from 21, and handlers recognize 22/23/24 are already applied or recorded in the inbox.

### Variant: Offset 21 Routed to DLQ

If event 21 is permanently malformed, policy may allow **durable quarantine** before considering 21 complete for the main consumer:

```text
21 -> DLQ durable ACK
22..24 -> sink effects already durable
next checkpoint -> 25
``

This requires the DLQ to have an owner, retention, redrive plan, and audit trail. If 22..24 depend on 21's effect, advancing is no longer valid even if technical checkpoints could advance.

## 54. Java 17 Lab: Simulating Crash Between Effect and Checkpoint

The goal is separating **business effects** from **committed offsets** without needing a real Kafka cluster. This example simulates solely in memory; it has no real durability and must never be used as production proof.

```java
import java.util.HashSet;
import java.util.Set;

record Event(long offset, String eventId, int amount) {}

final class SimulatedSink {
    private final Set<String> inbox = new HashSet<>();
    private long total = 0;

    void applyIdempotently(Event event) {
        if (!inbox.add(event.eventId())) {
            return; // duplicate logical event
        }
        total += event.amount();
    }

    long total() {
        return total;
    }
}

public final class CheckpointCrashDemo {
    public static void main(String[] args) {
        SimulatedSink sink = new SimulatedSink();
        Event event = new Event(104L, "EV-104", 10);

        long committedNextOffset = 104L;

        // First process attempt:
        sink.applyIdempotently(event);

        // SIMULATED CRASH: committedNextOffset not advanced.

        // Restart from committed offset 104:
        sink.applyIdempotently(event);
        committedNextOffset = 105L;

        System.out.println("total=" + sink.total()); // 10
        System.out.println(
            "nextOffset=" + committedNextOffset);    // 105
    }
}
```

### Why Is This Example Purely Illustrative?

`HashSet` and `long total` both live in RAM, so in a real crash both vanish; production requires inbox and effect to **commit durably together in one transaction/atomic operation** or equivalent protocol. Even JVM `synchronized`/locks cannot substitute for NoSQL transactions across multiple workers.

### Intentional Failure Variant

Remove inbox deduplication and increment `total` twice; the output becomes 20. That demonstrates the exact hazard when **sink effects commit before checkpoints**, followed by replay.

## 55. Twenty Hands-on Exercises

### Exercise 1 — Draw the Exact Timeline

Source DB commits OrderPaid, CDC connector reads, Kafka appends, consumer polls, MongoDB sink updates, Kafka offset commits. Draw every ACK and explain which ACKs do not prove subsequent steps succeeded.

### Exercise 2 — Next Offset

Consumer durably processes Kafka offsets 91, 92, and 93 of partition 2. What committed offset value should be recorded? If an error forces a restart, which record comes next?

### Exercise 3 — Two Partitions

Partition 0 processed through offset 200; partition 1 processed only through offset 15. Design the checkpoint map. Why is using `max(200,15)` for the whole topic wrong?

### Exercise 4 — Commit Before Effect

Consumer commits offset 105 and crashes before writing event 104 to the NoSQL sink. Analyze the consequences and recovery options if the source log still exists.

### Exercise 5 — Effect Before Checkpoint

Consumer writes counter +1 successfully and crashes before committing the offset. If the event replays, what happens? Propose an inbox transaction/operation ID.

### Exercise 6 — Unknown Sink Result

MongoDB transaction committed while the ACK was lost. The handler wants to retry by inserting a new document with a different ID. Why is that dangerous? How do you verify the ledger by `eventId`?

### Exercise 7 — Inbox Claim Race

Two workers both read `processedEvents`, see no `eventId`, and both increment the counter. Write out the duplicate-producing schedule. Fix it with a unique constraint and atomic effect+claim.

### Exercise 8 — Revision Guard

Search projection sits at Order revision 9; event revision 8 arrives late. If the event is full-state replacement, how should it be handled? If delta-only, why is it harder?

### Exercise 9 — Kafka Transaction Boundary

An app consumes Kafka, produces Kafka output, and calls Redis `INCR`. Which operations does a Kafka transaction make atomic? What must Redis do to avoid double incrementing?

### Exercise 10 — Transactional Outbox

A service updates an order to PAID and then publishes an event. It crashes before publishing. Design an outbox so business writes and publish intent cannot diverge.

### Exercise 11 — Partial Batch Failure

Batch 100..105: 100/101/102 succeed, 103 fails, 104/105 unprocessed. Which offset may the consumer commit up to? What if 104/105 finished out of order?

### Exercise 12 — Async Processing and Rebalance

Consumer A dispatches offset 104 to worker W, then the partition transfers to B. W recovers and attempts to write to the sink. Where are generation/fencing or idempotency needed?

### Exercise 13 — Redis Streams

A consumer group reads a message via `XREADGROUP` and ACKs immediately before updating MongoDB. What happens on a crash? Distinguish `XACK` from `XDEL`.

### Exercise 14 — MongoDB Resume Token

A CDC relay persists resume token T after reading a change event yet before Kafka ACK. On a crash, what can be lost? What is the safer checkpoint order?

### Exercise 15 — PostgreSQL WAL Retention

A connector fails to publish to the broker and does not advance its logical replication position for hours. What risk arises at the source database? Which metrics must be monitored?

### Exercise 16 — Snapshot Cutover

A job scans the entire source and only starts CDC from “now” afterward. Which updates can slip past both snapshot and CDC? Design a snapshot boundary + log catch-up.

### Exercise 17 — DynamoDB Streams

A stream has two shards and one shard splits. Why is a single stream-wide `long` checkpoint insufficient? When one shard lags, can the other shard advance its own checkpoint?

### Exercise 18 — DLQ

Offset 103 has an unsupported event schema; 104/105 are valid events. When is committing past 103 after sending to a DLQ permissible? Why must you check whether 104/105 depend on 103?

### Exercise 19 — Disaster Recovery

A sink is restored from backup version v7 while Kafka committed offsets have already passed events that brought the sink to v9. What happens if resuming from current offsets? Propose replay/rebuild.

### Exercise 20 — End-to-End Design

Diagram `MongoDB source -> CDC -> Kafka -> Java consumer -> NoSQL search projection`. Identify source tokens, Kafka offsets, consumer checkpoints, inbox/`eventId`, entity revisions, DLQ, snapshot boundaries, retention SLOs, and corresponding fault injections. State the exact **moment each layer is allowed to emit an ACK**.

## 56. CDC/Consumer Implementation Checklist

1. **What is the source position?** Kafka offset, Mongo resume token, WAL LSN, stream shard sequence, or connector-specific tuple?
2. **Do checkpoints carry full identity?** Cluster/stream/topic/partition/group/generation/snapshot phase?
3. **Are committed offsets understood as the next record?**
4. **Are fetched positions distinguished from durably applied positions?**
5. **Are offsets ever committed before durable sink effects?** If so, is event loss accepted in the contract?
6. **Can committed side effects without advanced checkpoints replay safely?**
7. **Are `eventId`s stable across publish retries and scoped by tenant/source/subscriber?**
8. **Do inbox ledgers and effects share the same atomicity boundary?**
9. **For external providers, are idempotency keys, status lookups, and reconciliation in place?**
10. **Do handlers process source revisions, out-of-order events, and delta gaps properly?**
11. **Are Kafka transactions relied upon strictly for components inside Kafka's boundary?**
12. **Do batches check partial failures and per-partition contiguous completion?**
13. **Do async workers bound in-flight work and avoid using max completed offsets as checkpoints?**
14. **Do rebalances enforce revoke handoffs, generation fencing, and proper cleanup?**
15. **Are consumer loops safe from auto-commits advancing past in-flight effects?**
16. **Do poison events have bounded retries, durable quarantine/DLQs, and remediation owners?**
17. **Do input offsets commit only after alternative durable handling succeeds?**
18. **Does inbox/tombstone retention cover source/broker/DLQ replay windows?**
19. **Do snapshot + CDC cutovers prevent missing updates?**
20. **Is source WAL/oplog/stream retention headroom monitored?**
21. **Do expired resume tokens trigger recovery-required instead of silent skips?**
22. **Are sink visibility and processed status distinguished per contract?**
23. **Do metrics separate source lag, broker lag, consumer lag, and end-to-end freshness?**
24. **Are sink backups and checkpoints restored consistently or backed by a replay plan?**
25. **Have you tested crashes right after sink commits and right before/after checkpoint commits?**
26. **Have you tested duplicate publishes, out-of-order events, failovers, rebalances, DLQs, and expired retention?**
27. **Is there a runbook verifying authority-side effects before manually seeking offsets?**
28. **Are data privacy/audit controls enforced for event logs, payloads, and checkpoint metadata?**

## 57. Conclusion

In **Events and CDC**, a checkpoint is not a number proving “everything is done.” It is a **recovery promise at a specific boundary**: where a process can resume reading while still honoring its processing contract.

Core principles:

1. **One pipeline has multiple checkpoints.** Source positions, broker offsets, consumer group offsets, and sink progress are independent concepts.
2. **Offsets are usually per-partition/shard.** Never use the topic-wide maximum or a timestamp as a shared checkpoint.
3. **Committing offsets after durable effects prevents lost events**, yet allows replays if crashing before checkpoint commit—a hallmark of at-least-once processing.
4. **Never commit past unfinished holes.** In async/batch processing, only confirm each partition's contiguous completed prefix.
5. **Idempotency is the missing link between replays and business correctness.** Inbox ledgers, atomic conditional updates, source revisions, and provider idempotency prevent duplicate effects.
6. **Exactly-once must specify a clear scope.** Kafka transactions can bind Kafka outputs and consumed offsets; they do not automatically wrap MongoDB, Redis, or email providers.
7. **Source CDC must checkpoint at durable handoff points.** Never advance Mongo resume tokens or WAL positions before events are durably preserved downstream per contract.
8. **Snapshots and streaming require safe cutovers.** Historical scans and tail changes must leave zero gaps, and stale snapshot rows must never overwrite newer events.
9. **Rebalances, retention, DLQs, and disaster recovery are part of the semantics.** A consumer can behave properly in normal runs yet fail on worker revocation, token expiration, or mismatched backup/checkpoint restores.
10. **“Processed” must be defined by each subscriber's responsibility.** Durable notification intent is not email delivery; search ACKs do not guarantee search visibility; offset commits do not prove whole-system convergence.

The deciding question:

> **“If the process dies right after committing a side effect yet right before persisting its checkpoint, which event will the system re-read, will it execute any additional business effects, and how can we prove it using durable data?”**

If an architecture can answer this question at **every boundary—source → connector → broker → consumer → sink**—while maintaining valid retention and replay plans, it has a solid foundation for running reliable events and CDC in NoSQL.

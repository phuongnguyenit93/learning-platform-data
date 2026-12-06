# Event Identity, Partition Keys, and Read Position

In **DATA_PROCESSING**, a pipeline does not just process data records; it must also know **which event is being processed**, **which partition the event is routed to**, and **how far the consumer has safely processed**. These three pieces of information often travel together in a record from an event stream, yet they solve three distinct problems and **must never be used interchangeably**.

For example, a payment transaction might be redelivered after a network failure. The retry still represents **the same business event**, even though it may occupy **a new log position**. Two different update events for the same order must be treated as **two separate events**, yet usually need to go to the same partition to preserve per-order processing order. When a consumer writes results to a database and crashes before checkpointing, the event may be re-read; proper event identification prevents double-counting, while read position indicates where to resume fetching data.

This lesson in the **Event Streams** chapter focuses on three pillars:

1. **Event identity:** determining whether an event is a replay of an already-known event.
2. **Partition key:** governing data routing, local ordering scope, and where keyed processing state resides.
3. **Read position (offset/cursor):** tracking read progress, recovery, and consumer checkpointing.

These rules connect directly to normalization, filtering, transformation, deduplication, grouping, joins, and aggregation with **Java Collections and Stream API**; they also determine the correctness of batch, streaming, micro-batch, and distributed systems under state, time windows, backpressure, failures, and retries.

## 1. What Does an Event Stream Record Usually Contain?

An example of a **message envelope** (the metadata layer wrapping a payload):

~~~json
{
  "topic": "order-events",
  "partition": 2,
  "offset": 84015,
  "key": "tenant-a|order-1001",
  "headers": {
    "schemaVersion": "order-event-v3",
    "producer": "checkout-service"
  },
  "value": {
    "source": "checkout-service",
    "eventId": "evt-7a91",
    "tenantId": "tenant-a",
    "orderId": "order-1001",
    "eventType": "OrderPaid",
    "occurredAt": "2026-11-29T03:12:40Z",
    "amount": "250000.00",
    "currency": "VND"
  }
}
~~~

This is an **illustrative format**; exact field names and how a broker represents metadata depend on the specific product/protocol. Distinguish:

| Information | Role | Do they identify the same thing? |
|---|---|---|
| `eventId` | Logical ID of **a single event** | Not an offset |
| `source` or namespace | Defines the uniqueness domain of `eventId` | May need to be combined into the event key |
| `orderId` | ID of the **business entity** referenced by the event | One order has many events |
| `tenantId` | Identity/access isolation scope | Usually part of keys |
| `key` | Key for routing/partitioning, sometimes used for compacted state | Not inherently equal to eventId |
| `topic,partition,offset` | Position of a message in a specific log partition | Not a business ID |
| `occurredAt` | Timestamp when the event occurred at the source | Not an offset or commit position |
| `schemaVersion` | How to interpret the payload | Not event identity |
| `correlationId` or trace ID | Links steps across a processing flow | Does not uniquely identify a single event |

There can be three records with the same `orderId` yet different `eventId` and `eventType`: order created, paid, refunded. All are valid. Conversely, two messages at different offsets can share the same `eventId` due to retries; in that case, business logic typically wants **a single application** of the event.

**First, separate business data from transport metadata.** The same event can be copied to another topic, replayed into a staging environment, or re-ingested by a new pipeline. The copy's offset/partition changes, but its event identity should not change merely from moving environments.

## 2. Three Different Questions Need Three Types of Identifiers

An order processing system might receive:

| Message | eventId | orderId | partition key | Log position |
|---|---|---|---|---|
| Order created | E-100 | O-10 | `tenant-a|O-10` | `topic/P0/50` |
| Order paid | E-101 | O-10 | `tenant-a|O-10` | `topic/P0/51` |
| Payment replay | E-101 | O-10 | `tenant-a|O-10` | `topic/P0/55` |
| Another order created | E-102 | O-11 | `tenant-a|O-11` | `topic/P1/20` |

Assume both `E-101` messages contain **the same event and business content**.

- `E-100` and `E-101` are **not duplicate events** despite sharing `orderId`.
- The two `E-101` messages may be a **replay** despite differing offsets `51` and `55`.
- `O-10` serves as a partition key so events for the same order **are likely routed to the same partition** under the active partitioning policy.
- `P0/51` and `P1/20` cannot be compared as two points on **one** global timeline.

### Selection Table by Need

| Problem | Suitable Key/Scope | Common Mistake |
|---|---|---|
| Prevent reprocessing the same event | `(source,eventId)` or global ID per contract | Using offset as event ID |
| Collect history of multiple events of an order | `(tenantId,orderId)` | Deduplicating all events by orderId |
| Join payments with orders | Business key `(tenantId,orderId)` plus time/version criteria | Joining by message ID/offset |
| Preserve order within an entity | Partition key by defined entity/tenant | Partitioning by random eventId |
| Consumer recovery | Topic/partition and next offset/checkpoint | Storing only last eventId |
| Aggregate by event time | `occurredAt`, window, and group key | Using offset as a timestamp |
| Trace requests across services | `correlationId/traceId` | Assuming trace ID implies only one event |

## 3. Event ID: Minimum Properties

A good `eventId` must satisfy an **event identity contract**:

1. **Stable across retries:** redelivering the same event must keep its assigned ID; do not generate a new UUID on every publish attempt.
2. **Unique within namespace:** if unique only per producer/source, the dedup key must include source; if globally unique, the system must guarantee it.
3. **Immutable per event:** when a payload is replayed, the ID does not change. A new business update must have a new ID or an explicit revision protocol.
4. **Portable across systems:** sinks, audits, and downstream consumers can record the ID for reconciliation.
5. **Independent of offsets:** retries or topic migrations do not alter logical identity.
6. **Validated:** missing, blank, or malformed IDs must never silently collapse into one shared null key.

### UUID, ULID, Sequences, and Source-Assigned IDs

A UUID is a common choice, yet **ID format alone does not create an exactly-once guarantee**. If each retry mints a new UUID, you cannot recognize the same event by ID. A monotonic sequence **within one producer** is not guaranteed unique across multiple producers or service restarts.

A ULID-style ID may have convenient storage/sorting traits in some systems, yet you should not infer **global commit order** solely from the ID representation. If business logic requires entity ordering, provide an `entityVersion` field or a source-guaranteed sequence with a defined scope.

### Data Without an Event ID

Options to consider:

- Ask the producer to add an event ID at the source; this is usually clearest.
- Identify a sufficiently strong business key, e.g., `(source,transactionId,operationVersion)`.
- Generate an ID **once** at a durably persisted entry point before retries, and propagate it downstream.
- Use payload fingerprinting only after careful evaluation: **two independent transactions can have identical contents**, and hashes carry collision risk.

If identity cannot be verified, never silently claim absolute deduplication. For financial data, unidentifiable records usually go to an error/quarantine branch or an audited ID-assignment workflow.

## 4. Event ID, Entity ID, Correlation ID, and Idempotency Key

A payment flow might involve:

~~~text
requestId       = R-900  (an HTTP request)
correlationId   = C-800  (a processing flow spanning multiple services)
orderId         = O-10   (order entity)
paymentId       = P-10   (payment entity)
eventId         = E-101  (PaymentCompleted event)
idempotencyKey  = K-700  (identifies an operation request to prevent double execution)
~~~

These values may be related, yet **should not be assumed identical**.

- One `correlationId` can span dozens of events.
- One `orderId` can have many state versions and many events.
- An `idempotencyKey` can protect a **create-payment command** before an event is emitted; if retried, the producer can return the same result.
- An `eventId` identifies **one emitted event**. If business logic issues a correction or reversal, it typically should be a **new event** with its own ID referencing the corrected event.

For example, `PaymentCompleted` and `PaymentRefunded` sharing `paymentId` are not duplicates. Misusing `paymentId` as an event dedup key drops the refund event and corrupts cashflow metrics.

## 5. Partition Key Governs Routing, Not Event Identity

An event broker distributes records across partitions for parallel reads/writes. For a multi-partition topic, producers can use a **key** to choose a partition:

~~~text
Event E-100  key=O-10  ──┐
Event E-101  key=O-10  ──┼──> Partition 0
Event E-102  key=O-11  ─────> Partition 1
Event E-103  key=O-12  ─────> Partition 2
Event E-104  key=O-10  ──┘    Partition 0
~~~

This is an illustrative diagram; actual algorithms and partition counts depend on the broker, producer, and topic. Typically, keys are serialized to bytes and passed through a partitioner, which may apply a hash function modulo partition count to pick the target partition.

### Choosing Keys by Downstream Operation

| Goal | Reference Partition Key | Considerations |
|---|---|---|
| Build order state | `(tenantId,orderId)` | Same-order events need ordering/state |
| Aggregate payments per customer | `(tenantId,customerId)` | Hot customers, key skew |
| Compute device state | `(fleetId,deviceId)` | Clock/event time, offline devices |
| Sessionization | `(tenantId,userId)` or contract session key | Data must gather in proper session scope |
| Event deduplication | Proper event key or store keyed by event ID | Partitioning by orderId doesn't guarantee cross-partition copies meet |
| Enrich with customer | `customerId` at the join stage | May require repartitioning from orderId to customerId |
| Regional analytics | `region` at the aggregation stage | Hot regions and low cardinality |

A pipeline may **repartition** between stages: first keying by `orderId` to manage order state correctly, then keying by `region` to aggregate revenue. However, every repartition can incur a **network shuffle**, shift ordering boundaries, and introduce new state/checkpoints.

**There is no single partition key optimal for every stage.**

## 6. Missing, Malformed, and Unstable Partition Keys

Cases requiring explicit decisions:

| Problem | Consequence | Reference Handling |
|---|---|---|
| `orderId=null` | Undefined ordering/state scope | Validate/quarantine; never route all into one hot key |
| Same key differing in case/whitespace | May land in different partitions | Normalize per explicit schema before serialization |
| Different composite key encodings | `tenant|order` can collide if unescaped | Use canonical format separating components |
| Producers use two different partitioners | Same key can land in two partitions | Govern version/serializer/partitioner |
| Increasing partition count | `hash(key) mod P` may map differently | Plan rekey/repartition and ordering migration |
| Key changes during entity lifecycle | Same entity's events go elsewhere | Immutable routing ID or state transfer mechanism |
| Key too coarse | One partition receives most traffic | Pick appropriate grain, handle hot keys |
| Key too fine | Events needing ordering get split | Repartition by entity or redesign state |

### Composite Keys Must Be Encoded Unambiguously

`tenantId="a|b", orderId="c"` and `tenantId="a", orderId="b|c"` both produce `"a|b|c"` under naive concatenation with `"|"`. If used for partitioning, joining, or deduplication, distinct entities can collide into one key.

The safe approach is schema-driven encoding: typed/length-prefixed tuples, stable canonical serializers, or escaped, versioned delimiters. In Java, `record OrderKey(String tenantId, String orderId)` preserves structure in application logic, yet **the bytes sent to the broker** must still be defined independently.

### Security and Multi-Tenant Notes

If IDs are unique only **within each tenant**, every key for dedup, joins, and state must include the tenant per contract. Never let tenant A's events mutate tenant B's state merely because they share an `orderId`. Shared partitions do not enforce access isolation automatically; data-layer validation, authorization, and isolation are still required.

## 7. Within What Scope Is Ordering Guaranteed?

Many log systems provide clear ordering **within each partition**, without an absolute order across a multi-partition topic.

~~~text
Partition 0: (offset=50, E-100) → (51, E-101) → (52, E-104)
Partition 1: (offset=20, E-102) → (21, E-105)
Partition 2: (offset=70, E-103)
~~~

We can state `P0/50` precedes `P0/51` **by log position in P0**. We cannot state whether `P0/51` precedes or follows `P1/20` by comparing 51 and 20.

Layers of ordering to distinguish:

1. **Business occurrence order:** which event happened first per source rules?
2. **Producer append order in broker:** which event did the broker append first per partition?
3. **Consumer processing order:** which event did workers finish computing first?
4. **Sink commit order:** which result became visible first in the database/warehouse?

All four orders can differ. An event from 10:00 might be published at 10:07 due to an offline source; an event from 10:04 may already have been processed. When business logic requires **versioned entity state**, offsets do not replace `entityVersion` if multiple producers can emit out of business order.

### Does the Same Key Always Keep the Same Partition?

With a stable partitioning configuration and compliant producers, messages sharing a key are normally routed to the same partition. Still, watch out for:

- partition count changes;
- producers using different partitioners/serializers;
- some messages lacking keys;
- producers explicitly overriding partitions;
- events traversing another topic and getting repartitioned;
- uncoordinated multi-producer sends lacking a business sequence.

Thus, "same key" **does not automatically guarantee total business ordering across time, config changes, or topics**.

## 8. Java 17: A Simple Partitioner to Show Properties and Limits

The Java sample below only illustrates mapping a key to a partition number. It is **not the default partition algorithm of Kafka or any specific broker**.

~~~java
import java.util.List;
import java.util.Objects;

public final class PartitionKeyDemo {

    record OrderKey(String tenantId, String orderId) {
        OrderKey {
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(orderId, "orderId");
            if (tenantId.isBlank() || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing key field");
            }
        }
    }

    static int choosePartition(OrderKey key, int partitionCount) {
        Objects.requireNonNull(key, "key");
        if (partitionCount <= 0) {
            throw new IllegalArgumentException("Invalid partition count");
        }
        // Simple hash, suitable only for illustration in Java.
        return Math.floorMod(key.hashCode(), partitionCount);
    }

    public static void main(String[] args) {
        List<OrderKey> keys = List.of(
                new OrderKey("tenant-a", "O-10"),
                new OrderKey("tenant-a", "O-10"),
                new OrderKey("tenant-a", "O-11"),
                new OrderKey("tenant-b", "O-10"));

        for (OrderKey key : keys) {
            System.out.println(
                    key + " -> P" + choosePartition(key, 3));
        }

        // Same key, same partitionCount, same implementation:
        System.out.println(
                choosePartition(keys.get(0), 3)
                == choosePartition(keys.get(1), 3)); // true
    }
}
~~~

Points to understand:

- `Math.floorMod` handles negative hash values to yield a partition index in `[0,P)`.
- `OrderKey` is an immutable record with component-based `equals/hashCode`.
- Changing `partitionCount=3` to `4` **may** map the same key to a different partition.
- Java's `hashCode` on records/types is **not a cross-language standard wire protocol/partitioner**. Production must use the hash, serialization, and partitioner defined by the broker/producer.
- Hashing does not guarantee uniform distribution for every workload; a few hot keys can still dominate traffic.

If a system maintains state by `orderId`, changing partition counts is not merely scaling throughput; you must evaluate **state migration/recovery**, replay, and ordering preservation.

## 9. Offset Is a Log Position, Not an Event Key

In a partitioned log, an **offset** typically represents a record's position within a partition. It can be used to:

- read sequentially within a partition;
- resume reading after worker restarts;
- confirm committed progress;
- calculate backlog/lag by source and partition;
- define batch or micro-batch slices such as `[startOffset,endOffset)`.

For example, a consumer successfully processes messages at offsets `0,1,2` of P0 and commits **next offset = 3**. On restart, it resumes from the next position per the source protocol.

~~~text
Partition P0:
offset    0        1         2           3
          |        |         |           |
message  E100     E101      E101       E102
                            replay
                                     ^
                        checkpoint nextOffset=3
                        next read starts at 3
~~~

**Specify exactly what the checkpoint means.** Some APIs/brokers record commit position as **next offset to consume**; others record **last processed offset** or a cursor token. Do not mix them: storing `lastProcessed=2` and restoring as `next=2` re-reads one record; storing `next=3` and restoring as `last=3` plus one skips one.

### Offsets Are Not a Business Event Counter

One event ID can appear at **multiple offsets** due to producer retries, relay redelivery, or replay to a new topic. Conversely, two different events can share `orderId` yet always occupy distinct offsets when coexisting in the log.

Some logs exhibit **gaps in observable offsets** after compaction, retention, or isolation/filtering policies. Never write production code assuming every offset seen by a consumer increments strictly `0,1,2,...`. An offset jump does not automatically mean a lost business event; understand the log format and source behavior.

## 10. Read Position Is a Per-Partition Vector

For a three-partition topic, a checkpoint might look like:

~~~json
{
  "consumerGroup": "sales-aggregator",
  "positions": [
    { "topic": "order-events", "partition": 0, "nextOffset": 103 },
    { "topic": "order-events", "partition": 1, "nextOffset": 211 },
    { "topic": "order-events", "partition": 2, "nextOffset": 75 }
  ],
  "stateVersion": "aggregation-state-v5",
  "checkpointId": "checkpoint-0088"
}
~~~

This is an illustrative example. Checkpoints can also hold keyed/window state, transaction info, schema/policy versions, watermark data, assignment epochs, or engine-specific metadata.

You cannot collapse the entire position array into **one maximum offset**:

~~~text
P0: nextOffset = 103
P1: nextOffset = 211
P2: nextOffset = 75

max = 211  // Does NOT represent the position of P0 and P2
~~~

Storing 211 for all three partitions risks skipping many unprocessed records in P0 and P2.

**A consumer group is also a distinct state scope.** Two different consumer groups can read the same topic at independent positions: one powering a real-time dashboard, another performing audits. Do not share checkpoints across groups with different roles, sinks, or access permissions.

## 11. Position States: Fetched, Processed, and Committed

A consumer may have **received data from the broker** without having **safely processed it**. Distinguish:

| Position | Meaning | Safe as a recovery checkpoint? |
|---|---|---|
| **Fetched/read position** | Broker returned records to client or buffered them | Not necessarily, since records may be unprocessed |
| **Processed position** | Passed validation/transformation/aggregation in worker | Not necessarily, since sink/state may be uncommitted |
| **Committed/acknowledged position** | Progress persisted under a fault-tolerant protocol | Safe only if aligned with sink/state commits |
| **Event-time watermark** | Estimates event-time progress | Not an offset and does not replace checkpoints |

For instance, a consumer fetched up to offset 120, yet output committed safely only up to 100. On crash, it must use the **safe checkpoint** rather than jumping to 121.

With concurrent processing **within the same partition**, offset 12 may finish before offset 11. Never commit offset 13 while offset 11 is still unsafe if restoring would skip 11. Track a **contiguous committed frontier** or use a processing/commit protocol guaranteeing no holes among unfinished work.

**Do not confuse concurrency with ordering:** you may process events asynchronously for speed, yet checkpoints must respect boundaries of completed work; final per-entity results may need versions/tie-breakers.

## 12. Crashes: Event ID and Offset Solve Different Parts

Consider an event `E-101`:

~~~text
offset 51: read E-101
          |
          v
process and write sink successfully
          |
          X  CRASH before committing nextOffset=52
          |
restart at offset 51
          |
          v
re-read E-101
~~~

If the sink executes `total = total + amount` on every read, the total can be double-added. If the sink has **event-key idempotency** and a proper write protocol, the re-read can become a no-op.

The opposite scenario:

~~~text
read E-101
   |
commit nextOffset=52
   |
   X  CRASH before writing sink
   |
restart from offset 52 -> E-101 output may be lost
~~~

Therefore, API call order **does not substitute for an atomicity protocol**. Design checkpoints/state/sinks according to the guarantee level:

- **At-most-once:** events can be lost on failure; acknowledged work is usually not replayed.
- **At-least-once:** replays on uncertain commits; may process/write multiple times.
- **Exactly-once effect within a defined scope:** final sink outcome applies logically once via coordinated transactions or idempotency/identity/versioning and checkpoints.

Never say "the broker guarantees exactly-once" and infer that databases, email systems, or external APIs automatically get an exactly-once effect. Identify the **guarantee boundary**: inside the log, between the log and a transactional sink, or extending to non-rollbackable external side effects.

## 13. Java 17: Standalone Simulation of Event ID, Partitions, and Checkpoints

The example below can be saved as `EventStreamIdentityDemo.java` and run with Java 17 **without broker libraries**. Goals:

- Event keys use `(source,eventId)` to prevent duplication.
- Two distinct events can share `orderId`.
- Read positions store `nextOffset` **per topic/partition**.
- The same event ID arriving at a new offset is treated as a duplicate when its logical payload matches.
- If checkpoint loss is simulated and re-read from the start, an idempotent sink retains the same final state.

**Intentional limitations:** the sink is an **in-memory** Map, proving neither durability nor transactions. The simulated source emits records **in increasing offset order per partition**. Production requires proper connector/broker-native checkpoints, state stores, and idempotent/transactional sinks.

~~~java
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class EventStreamIdentityDemo {

    record EventKey(String source, String eventId) {
        EventKey {
            Objects.requireNonNull(source);
            Objects.requireNonNull(eventId);
            if (source.isBlank() || eventId.isBlank()) {
                throw new IllegalArgumentException("Missing event key");
            }
        }
    }

    record Event(
            EventKey key,
            String tenantId,
            String orderId,
            Instant occurredAt,
            long amountCents) {
        Event {
            Objects.requireNonNull(key);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(occurredAt);
            if (tenantId.isBlank() || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing business key");
            }
        }
    }

    record TopicPartition(String topic, int partition) {
        TopicPartition {
            Objects.requireNonNull(topic);
            if (topic.isBlank() || partition < 0) {
                throw new IllegalArgumentException(
                        "Invalid topic or partition");
            }
        }
    }

    record Envelope(TopicPartition location, long offset, Event event) {
        Envelope {
            Objects.requireNonNull(location);
            Objects.requireNonNull(event);
            if (offset < 0) {
                throw new IllegalArgumentException("Negative offset");
            }
        }
    }

    // Example demonstrating a sink with stable event keys.
    // Neither durable storage nor a thread-safe structure.
    static final class IdempotentSink {
        private final Map<EventKey, Event> events = new HashMap<>();

        boolean apply(Event event) {
            Event old = events.putIfAbsent(event.key(), event);
            if (old == null) {
                return true; // New logical event.
            }
            if (!old.equals(event)) {
                throw new IllegalStateException(
                        "Same event key, conflicting payload: "
                        + event.key());
            }
            return false; // Identical redelivery.
        }

        int uniqueEvents() {
            return events.size();
        }
    }

    static final class Consumer {
        private final IdempotentSink sink;
        private final Map<TopicPartition, Long> nextOffsets;

        Consumer(IdempotentSink sink,
                 Map<TopicPartition, Long> restoredCheckpoint) {
            this.sink = Objects.requireNonNull(sink);
            this.nextOffsets = new HashMap<>(
                    Objects.requireNonNull(restoredCheckpoint));
        }

        // false: record at an already-passed offset or duplicate logical event.
        boolean process(Envelope record) {
            TopicPartition tp = record.location();
            // Demo assumes source starts at offset 0.
            long next = nextOffsets.getOrDefault(tp, 0L);

            if (record.offset() < next) {
                return false; // This position is already checkpointed.
            }

            // Assumes source delivers offsets per partition in order.
            // Offsets may still have log gaps; does not require +1 each step.
            boolean firstLogicalEvent = sink.apply(record.event());

            // In this example sink.apply finishes before advancing cursor.
            // Production requires safe commits between sink and checkpoint.
            nextOffsets.put(tp, Math.addExact(record.offset(), 1L));
            return firstLogicalEvent;
        }

        Map<TopicPartition, Long> checkpointSnapshot() {
            return Map.copyOf(nextOffsets);
        }
    }

    static Event event(String id, String orderId, long amount) {
        return new Event(
                new EventKey("checkout-service", id),
                "tenant-a",
                orderId,
                Instant.parse("2026-11-29T03:00:00Z"),
                amount);
    }

    public static void main(String[] args) {
        TopicPartition p0 = new TopicPartition("orders", 0);
        TopicPartition p1 = new TopicPartition("orders", 1);

        Event e100 = event("E-100", "O-10", 100);
        Event e101 = event("E-101", "O-11", 50);
        Event e102 = event("E-102", "O-10", 120);
        Event e103 = event("E-103", "O-12", 20);

        List<Envelope> log = List.of(
                new Envelope(p0, 0, e100),
                new Envelope(p1, 0, e101),
                new Envelope(p0, 1, e100), // Replay same event ID
                new Envelope(p1, 1, e103),
                new Envelope(p0, 2, e102)  // Update O-10, new event
        );

        IdempotentSink sink = new IdempotentSink();
        Consumer firstRun = new Consumer(sink, Map.of());

        int newEvents = 0;
        int logicalDuplicates = 0;
        for (Envelope row : log) {
            if (firstRun.process(row)) {
                newEvents++;
            } else {
                logicalDuplicates++;
            }
        }

        System.out.printf("new=%d duplicate=%d uniqueInSink=%d%n",
                newEvents, logicalDuplicates, sink.uniqueEvents());
        System.out.println(
                "P0 next=" + firstRun.checkpointSnapshot().get(p0));
        System.out.println(
                "P1 next=" + firstRun.checkpointSnapshot().get(p1));

        // Simulate lost checkpoint while sink retains data.
        Consumer restarted = new Consumer(sink, Map.of());
        for (Envelope row : log) {
            restarted.process(row);  // Replay does not multiply unique events.
        }
        System.out.println(
                "afterReplay uniqueInSink=" + sink.uniqueEvents());
    }
}
~~~

Output:

~~~text
new=4 duplicate=1 uniqueInSink=4
P0 next=3
P1 next=2
afterReplay uniqueInSink=4
~~~

**Read the meaning of the results carefully:**

- `E-100` appears twice at `P0/0` and `P0/1`, counted as **one logical event**.
- `E-100` and `E-102` share `orderId=O-10` with distinct event IDs, so both are preserved as **two events**.
- `P0 next=3` and `P1 next=2` are **two independent progress marks**, not collapsed into a single max.
- The simulation keeps all events in a Map, making memory unbounded. Production requires a dedup horizon, TTL, or durable store as needed.
- On a replayed record at a new offset, the consumer must still record that **that offset has been safely processed** after recognizing it as a duplicate; otherwise it would keep re-reading it forever.
- If `E-100` had the same event ID but a different `amountCents`, `apply` detects the conflict rather than ignoring it silently.
- Never replace this `Map` with a Set keyed solely by `orderId`: it would drop the valid update E-102.

### Why Is There No `synchronized` in the Example?

The code runs **sequentially** in one process. `HashMap` is unsafe for concurrent updates; if multiple workers write to a sink simultaneously, you need a shared store with unique constraints/transactions/conditional upserts and conflict handling. Dedup keys and checkpoints must also survive restarts for real guarantees.

### When Has the Source Skipped Some Offsets?

The condition in the code only requires the received offset to be **not lower than next offset** per partition; it does not demand the next record equal `next`. That reflects observable offset gaps in log sources. Yet it also **assumes the source returns records in order and does not silently skip records requiring processing**. If an adapter jumps from offset 5 to 10 while 6–9 remain unprocessed, checkpointing 11 loses data. Production must rely on the connector's fetch/isolation rules and acknowledgment semantics rather than guessing from offset numbers.

## 14. Deduplication by Event ID Is Not Latest-State Selection

An event sequence might be:

~~~text
E-100: OrderCreated  order=O-10 version=1
E-102: OrderPaid     order=O-10 version=2
E-180: OrderRefunded order=O-10 version=3
~~~

Deduplicating by `(source,eventId)` keeps all three events. Building the **current state** of the order is a separate operation: selecting or applying events by `orderId` and `entityVersion`, with rules for conflicts and late arrivals.

If events are **full snapshots**, a higher version can replace an older one in a per-order Map. If events are **deltas** like "add 100," keeping only the last delta version is wrong; you may need to apply the full valid change sequence or consult another source of truth.

**Offsets do not always replace entityVersion.** A version 3 event can arrive before version 2 due to networks, replays, partition changes, or multiple producers. A naive `Map.put(orderId,event)` by arrival order can overwrite newer state with older state.

## 15. Producer Retries, Broker Duplicates, and Consumer Replays

There are at least three reasons messages appear more than once:

| Duplicate Source | Scenario | Solution / Limit |
|---|---|---|
| **Producer retry** | Send succeeded yet ACK was missed; retried | Producer idempotence/transactions if broker supports them, stable event ID |
| **Relay/outbox retry** | Event published yet relay crashed before marking sent | Outbox event ID + consumer dedup, don't assume exactly-once |
| **Consumer replay** | Sink wrote yet checkpoint wasn't committed | Idempotent/transactional sink, proper offset recovery |
| **Multi-source fanout/merge** | One event arrives via two integration paths | Namespaced event ID and cross-source dedup policy |
| **Reprocessing/backfill** | New job re-reads historical data | Clear result scope, run ID, and upsert/rebuild policy |
| **Bad source data** | Two independent events mistakenly share an ID | Conflict detection and audit/quarantine handling |

A broker's **idempotent producer** feature reduces log-level duplicates from retries, yet does not guarantee that **two business calls** with different messages/IDs collapse into one transaction, nor does it make downstream sinks idempotent on its own.

### Same ID, Different Payload

Never assume every duplicate event ID is a harmless redelivery. Two distinct payloads with the same `(source,eventId)` may signal a producer bug, corruption, ID reuse, or misusing an entity ID as an event ID.

Policy should choose one explicit path:

1. Quarantine and investigate the conflict; never overwrite silently.
2. Fail the stage if strict integrity is required.
3. Process by version/revision **if the source truly defines the ID as an entity version**, not an immutable event ID.
4. Emit a correction event with a **new ID** referencing the old ID.

Retaining fingerprints/payloads for comparison costs storage, whereas storing only a Set of IDs cannot tell when two records sharing a key carry different content.

## 16. Defining Dedup Horizon and State TTL

An unbounded streaming consumer cannot retain every ever-seen event ID in RAM by default. Receiving millions of unique IDs daily causes a `HashSet` to grow with event volume.

Options include:

- **Within-run dedup:** deduplicates only within one batch run; replays in later runs may be re-accepted.
- **Window-scoped dedup:** keeps keys for a defined event-time or processing-time window.
- **Time-bounded dedup:** retains IDs for 24 hours, 7 days, etc., matching source/retry contracts.
- **Durable unique index:** durable uniqueness enforcement by event key at the sink/DB.
- **Compacted event-state store:** retains latest ID/state per key with suitable retention and update rules.
- **Bloom filter/sketch:** use only where false positives are acceptable or as a lookup pre-filter; **never** as definitive proof to drop critical transactions.

Once TTL expires, a replayed event with the same ID may be treated as new. Thus "24-hour dedup" does **not mean** "dedup forever." Measure actual retry delays/replay horizons, offline periods, log retention, and audit requirements.

### Dedup State and Aggregate State Are Different

Dedup state holds `eventId` to avoid recomputation. Aggregate state holds `sum/count` by `region/window`. If a consumer restores aggregates from a checkpoint while dedup state is lost or older, replays can double-add events. Related states must share consistent checkpoint/recovery rules, or outputs must be rebuildable idempotently.

## 17. Event Time, Ingestion Time, Processing Time, and Read Position

For an event:

~~~text
occurredAt:        10:00:00  (event occurred at source)
broker append:     10:03:00  (source was offline 3 minutes)
consumer receive:  10:04:00  (broker had backlog)
processing end:    10:04:01  (worker processed)
offset:            P2/84015  (position, not timestamp)
~~~

These are **four distinct pieces of information**:

- **Event time:** assigns windows, computes business temporal relations, and handles late data.
- **Ingestion/broker append time:** records when the broker received or appended the message per config.
- **Processing time:** tracks latency, processing-time TTLs, or system throttling.
- **Offset:** identifies position within a log/partition for resuming reads and checkpointing.

Do not use `offset=84015` to claim an event occurred after `offset=80000` on a different partition. Even within one partition, append order need not match event-time order for delayed devices.

### Watermark Is Not an Offset Checkpoint

A watermark expresses an assessment of **event-time progress** across one or more inputs. It signals when a window can emit or clean up state. An offset checkpoint tracks **source read/processing progress**.

For example, a consumer has read up to the latest offset yet all messages have `occurredAt` from 30 minutes ago; offset lag can be 0 while event-time lag remains high. Conversely, a watermark can advance quickly while the sink has not committed safely; watermarks cannot prove "all offsets are processed."

Monitor independently: **source lag, end-to-end latency, watermark lag, checkpoint age**, and late-event ratio.

## 18. Per-Key Ordering and Handling Late Events

Suppose a device sends:

~~~text
E1: deviceId=D1, seq=10, occurredAt=10:00
E2: deviceId=D1, seq=12, occurredAt=10:02
E3: deviceId=D1, seq=11, occurredAt=10:01  (arrived later)
~~~

Even if all three share a partition, log order may be `E1,E2,E3`. If business logic requires contiguous version application:

- Per-device `seq` reveals business order.
- You may need to buffer `seq=12` waiting for `seq=11`, or detect gaps and handle them per timeout/contract.
- If events carry full state snapshots, `max(seq)` can keep the latest state and classify older ones.
- If events carry non-commutative deltas, never apply them out of order and take only the final value.

Sharing a key does not protect against **clock skew**, pre-producer data loss, differing transaction orderings, or missing IDs/versions.

### Tie-Breakers and Version Collisions

If two `D1/seq=11` events have different payloads, the sequence is conflicted. Never pick the later arrival arbitrarily. If business rules break ties using `occurredAt`, equal timestamps still need a stable secondary key; verify the tie-breaker matches semantics.

## 19. Consumer Groups, Assignment, and Rebalancing

A **consumer group** divides partitions among multiple consumers for parallel reading. When consumer counts change or a worker dies, partitions can be reassigned.

~~~text
Before rebalance:
  Worker A -> P0, P1
  Worker B -> P2

After Worker A fails:
  Worker B -> P0, P1, P2
~~~

When a partition changes owners, the new worker must:

1. Know the **committed read position** for that partition.
2. Restore the corresponding **keyed/window state**, if processing is stateful.
3. Prevent outputs from the old worker if it lost ownership yet kept writing.
4. Resume reading with proper retry/idempotency policies.
5. Synchronize watermark/timer/late-event state if required by the engine.

### Zombie Workers and Fencing

An old worker may lose broker connectivity temporarily, be declared dead, yet keep running and writing to a sink. Meanwhile, a new worker takes over the partition. If both write, double-counting or state corruption can occur.

Architectures need **generations/epochs, fencing, leases, or transactional/conditional writes** so only one valid owner can commit results. Consumer group assignment alone does not tell external sinks which worker still holds authority.

### Read Position After Rebalance Is Not Per-Worker

Logical position belongs to **(topic/partition, consumer group/checkpoint)**, never bound permanently to a hostname. When P0 moves from A to B, `P0 nextOffset` must still be restored from the valid checkpoint rather than reset to B's private progress.

## 20. Batch and Micro-Batch Processing from a Partitioned Log

Log processing is not limited to event-at-a-time reading. A finite batch can pin ranges:

~~~text
P0: offsets [100, 200)
P1: offsets [500, 650)
P2: offsets [20, 80)
~~~

Each `[start,end)` range is right-open. Pinning **topic + partition + offset range + source/log version** tells tasks the exact data scope to process.

### Example Batch Manifest

~~~json
{
  "runId": "orders-rebuild-2026-11-29-v1",
  "source": "order-events",
  "ranges": [
    {"partition": 0, "startOffset": 100, "endOffsetExclusive": 200},
    {"partition": 1, "startOffset": 500, "endOffsetExclusive": 650},
    {"partition": 2, "startOffset": 20, "endOffsetExclusive": 80}
  ],
  "policyVersion": "order-aggregation-v3",
  "status": "INPUT_RANGE_FINALIZED"
}
~~~

This is an illustrative manifest, not an actual file created by the task. If the log experienced partial retention/compaction, offset ranges do not prove the **readable record count** equals `end-start`. Reconcile actual records read and handle expired positions explicitly.

### Chunks/Micro-Batches Are Not Event-Time Windows

A micro-batch covering offsets `[100,200)` can span multiple event-time windows; a window `[10:00,10:05)` can receive records from multiple micro-batches. Hence:

- **Offset range** defines finite reading work.
- **Event-time window** defines business grouping.
- **Checkpoint** defines safe processing progress.
- **Watermark** defines event-time emission/closure policy.

Never merge these four concepts into a single timestamp.

## 21. Impact on Filtering, Transformation, Joins, and Aggregation

### Filter and Skip

Suppose an event fails `status=PAID` and is filtered out of reports. The consumer must still commit **the processed offset per policy**; otherwise restarts will loop over that event forever. "Filtered out" does not mean "unprocessed."

If a record fails to parse, choose one:

- route to dead-letter/quarantine with a reason, then commit per policy;
- retry if the error is transient;
- or fail/pause the partition to avoid losing data.

Never silently skip malformed records and commit offsets without an audit trail if the contract requires auditing.

### FlatMap and Cardinality

One `OrderCreated` event may carry 3 line items. After `flatMap`, 1 source event yields 3 child records. Deduplicating by `eventId` **after splitting** without preserving `lineId` can drop 2 valid line items. You can:

- deduplicate parent events before splitting;
- or use child key `(source,eventId,lineId)` if children need independent replay protection.

Output counts can exceed input counts; offsets do not identify individual post-transformation rows.

### Join

Two streams can be repartitioned by `orderId` or correlation key for joining. Offsets in stream A and stream B are two independent progress spaces. A message arriving in A does not prove its counterpart in B has arrived, so temporal joins need two-sided state, event time, watermarks/lateness, and unmatched policies.

### Aggregation

If each `PaymentCompleted` counts once, regional totals update from unique events. If a consumer re-reads the same event ID and adds again, revenue multiplies. Event dedup or idempotent partial writes are needed. If a record is an **UPSERT changing amount 100 → 150**, never add 150 to the existing 100 without retracting/adjusting the old contribution.

## 22. Partition Ordering, Key Skew, and Resource Limits

Using `orderId` as a key distributes load evenly when there are many distinct orders. Yet if a few orders or customers emit hundreds of thousands of events per second, their partition becomes a **hot partition**:

~~~text
P0:  1.000 events/s
P1:  1.200 events/s
P2: 70.000 events/s  <-- hot key/partition
P3:  1.100 events/s
~~~

This data is illustrative. Doubling the consumer count **does not necessarily** help P2 if a partition has only one group owner at a time and same-key events must run sequentially.

Design options:

| Solution | Benefit | Condition / Trade-off |
|---|---|---|
| Finer-grained key | Reduces load concentration if business scope allows | Must not break entity ordering |
| Planned partition increase | Greater parallelism | Repartition/state migration, key mapping shifts |
| Local pre-aggregation | Cuts network/downstream load | Valid only for associative aggregations |
| Split hot key into subkeys | Increases parallelism | Must re-merge and preserve ordering semantics if needed |
| Efficient state store/index | Cuts per-event I/O | Storage and checkpoint overhead |
| Backpressure and bounded queues | Keeps RAM bounded | Adds latency, requires lag monitoring |
| Higher sink throughput | Relieves write bottleneck | Won't fix hot keys directly if processing is serial |

**Never use random event IDs as partition keys just to spread load** when the pipeline needs per-orderId state/ordering. Doing so scatters same-order events randomly, forcing shuffles or causing state bugs.

### Retention and Consumer Lag

If a consumer falls too far behind, the broker may delete old records per retention before the worker reads them. An offset checkpoint surviving in metadata **does not prove** records at that position remain readable. Detect out-of-range/expired positions, halt or trigger resnapshot/backfill workflows, and **never silently reset to latest and report success**.

## 23. Safe Checkpointing in Distributed Systems

A stateful processing diagram:

~~~mermaid
flowchart TD
    A[Broker: topic + partition + offset] --> B[Consumer reads and validates]
    B -->|Invalid schema| Q[Quarantine/retry per policy]
    B -->|Valid| C[Dedup by event ID]
    C -->|Identical duplicate| D[Acknowledge no-op]
    C -->|Conflict| X[Quarantine conflict]
    C -->|New event| E[Transform / join / aggregate]
    E --> F[Prepare and commit sink]
    D --> G[Checkpoint source position and state]
    F --> G
    Q --> G
    X --> G
    G --> H[Continue reading next offset]
~~~

The diagram illustrates logic, **not** an automatic transaction. If quarantine or conflict outputs must be durable, offset acknowledgment must wait for those branches to commit safely as well. With independent sinks/state, use transactions/conditional writes/idempotency and recovery plans.

### Design Priority Order

1. Define event identity and duplicate/conflict handling.
2. Choose partition keys aligned with business state/ordering.
3. Identify sources and read-position scope: topic/partition/offset, LSN, sequence, or cursor token.
4. Design safe commits across **state + sink + checkpoint**.
5. Design timeouts, retries, backoff, dead-lettering, and source failure handling.
6. Verify rebalance/zombie workers, data retention, and replay.
7. Reconcile final state rather than merely watching `consumer lag = 0`.

## 24. Log Offsets and CDC/DB Cursors Are Not Identical

Not every event stream uses log-broker offset terminology. A CDC source may use a **log sequence number**, transaction position, binlog coordinate, or resume token. An API may use pagination cursors or source watermarks.

| Source | Progress Concept | Ordering Scope |
|---|---|---|
| Partitioned append log | `(topic,partition,offset)` | Within partition |
| Database transaction log/CDC | Log position, transaction ID, LSN, etc. | Per DB and connector mechanics |
| Outbox table | Record/event ID, change position, relay checkpoint | Must understand transaction/commit order |
| Paginated API | Cursor token or `(updatedAt,id)` key pair | Per API/snapshot contract |
| File batch | File version + byte/record range | Per immutable snapshot |

An `updated_at` column on live rows **is not** a reliable default change-log position. Multiple rows can share timestamps, transactions can commit late with older timestamps, and DELETEs make rows disappear. If every INSERT/UPDATE/DELETE is needed, use CDC or an outbox with proper commit design.

Conversely, reading CDC at the right position does not determine a transaction's **event time**. Commit positions drive read resumption; event time still drives windows and business rules.

### Reading from Replicas or Compacted Sources

If a consumer reads from a replica, it must know what safe position the replica has reached and account for replication lag; never checkpoint "ahead" of data not yet present on the reader source. On compacted logs, older offsets may lack records; reconstructing current state requires understanding snapshots, tombstones, compaction horizons, and state bootstrapping.

## 25. Schema Evolution and Partition Key Changes

A new schema might add `tenantId` to the key or change `orderId` from integer to string. If old producers key by `orderId` while new producers key by `(tenantId,orderId)`:

- events for the same entity may route to different partitions;
- state from old owners may fail to migrate;
- dedup may mix two key formats, missing duplicates or mis-grouping;
- downstream joins may miss tenant attributes;
- old checkpoints may be incompatible with the new state format.

A migration plan must define:

1. Envelope/schema versions and partition-key serialization.
2. Data conversion and old-to-new namespace rules.
3. How to rebuild or migrate state, including dedup and window state.
4. Preventing two producer versions from emitting inconsistent keys simultaneously.
5. Backfill/replay scope and idempotent result keys.
6. Testing both **per-entity ordering** and **state consistency**, not just schema parsing.

Changing a partition key is an architectural change in stateful streaming, not a simple field rename.

## 26. Testing Each Type of Identifier and Position

| Scenario | Input / Operation | Expectation |
|---|---|---|
| Two messages, same event ID & payload | E-100 at offsets 0 and 1 | Applied once; later offset still advances |
| Two messages, same event ID, differing payload | E-100 amount 100 then 999 | Conflict, never silently dropped |
| Two distinct event IDs, same entity | E-100 and E-102 both for O-10 | Both events retained |
| Two sources using same raw event ID | A/E-1 and B/E-1 | Namespaced if IDs are only source-unique |
| Missing event ID | `eventId=null` | Quarantine/validate; never collapse all nulls |
| Invalid partition key | Missing tenant/order | Explicit validation or routing policy |
| Composite key collision | `a|b` + `c` and `a` + `b|c` | Collision-free canonical encoding |
| Same key, same partition config | Multiple events for same order | Same partition per configured partitioner |
| Partition count increase | P=3 to P=4 | Detect mapping change, migrate state |
| Two partitions with equal offset | P0/10 and P1/10 | Two distinct positions |
| Checkpoint vector | P0 next=10, P1 next=30 | Restored independently, never max |
| Checkpoint next vs. last | Commit last=9 or next=10 | Restored per protocol, no off-by-one |
| Broker offset gaps | After offset 3 receive offset 7 | Do not assume offsets 4–6 were lost records |
| Same event ID across two topics | Replay/backfill | Explicit dedup scope, offset-independent |
| Producer retry | Lost ACK | Stable event ID, configured idempotence |
| Consumer crash after sink | Sink written, offset uncommitted | Replay does not double results |
| Consumer crash before sink | Offset committed early | Test catches lost output |
| Filtered event | Record outside business filter | Still acknowledged after proper handling |
| Quarantine error | Bad schema and DLQ failure | Never commit safely before required side output |
| Rebalance between workers | P0 moves owners | Restore offset/state, fencing |
| Zombie worker | Old worker writes after losing ownership | Never two owners committing same state |
| Offset past retention | Resume at expired offset | Raise error, resnapshot/backfill per policy |
| Out-of-order event time | 10:05 arrives before 10:02 | Event-time windowing, proper late handling |
| Versioned entity updates | v3 arrives before v2 | Do not overwrite latest state with v2 |
| Delta events with gaps | Receive v3, missing v2 | Never take max version and declare complete |
| Event split into multiple children | 1 event with 3 line items | Do not dedup away two siblings |
| Hot key | One order/customer with heavy traffic | Preserve correctness and measure bottleneck |
| Sink aggregation | Replay PaymentCompleted | Never double-add money |
| CDC DELETE | Delete event with tombstone | State/sink retracts data properly |

### End-to-End Invariant Check

With a scoped source, each valid record maps to exactly one branch:

~~~text
inputRecords
  = newlyAcceptedEvents
  + identicalReplays
  + conflictingReplays
  + invalidRecords

newlyAcceptedEvents = count of first-seen event keys within dedup horizon
~~~

If a source retries across runs, these counts hold **within the defined dedup state and snapshot/retention scope**. Track physical messages read separately from unique business events.

For a consumer group and assigned partitions, checkpoints must reflect **each partition's safe progress**, excluding uncommitted positions. After restore/replay, verify **final sink/aggregate state** matches a reference computed from properly deduplicated data under the same policy.

## 27. Metrics, Tracing, and Practical Reconciliation

| Metric | Operational Question |
|---|---|
| `stream_records_received_total` | How many physical messages were received? |
| `stream_events_accepted_total` | How many new logical events were accepted? |
| `stream_duplicate_events_total` | How many identical redeliveries occurred? |
| `stream_event_id_conflicts_total` | How many event keys had conflicting payloads? |
| `stream_invalid_event_ids_total` | Are missing/malformed IDs rising? |
| `stream_invalid_partition_keys_total` | How many events lacked valid routing keys? |
| `consumer_lag_records` | How far behind the source is the consumer per partition? |
| `consumer_commit_lag_records` | How far has fetching outpaced safe commits? |
| `checkpoint_age_seconds` | How long since the last safe checkpoint? |
| `checkpoint_failures_total` | Are progress commits failing? |
| `partition_records_per_second` | Which partitions are hot? |
| `partition_state_bytes` | How large is per-partition state? |
| `rebalances_total` | Is ownership changing frequently? |
| `replay_records_total` | Volume re-read after restarts/failovers |
| `watermark_lag_seconds` | Is event-time progress stalling? |
| `late_events_total` | How many events exceeded allowed lateness? |
| `sink_idempotency_conflicts_total` | Is the sink catching duplicate/conflicting writes? |
| `source_position_expired_total` | Are any checkpoints outside retention? |

Understand that broker **lag** may be calculated by offsets and does not always equal actual remaining readable records when compaction gaps or filtered layers exist. Combine lag with throughput and age to assess backlogs.

Never place specific `eventId`, `orderId`, or `tenantId` values into metric labels due to cardinality explosion. When tracing is needed, controlled logs/traces can record `eventId`, partition, offset, source, chunk/run ID, version, and reason codes while respecting security/PII policies.

### Sensitive Data and IDs

An event ID or order ID may allow looking up customer data. Publicly logging IDs carries risk; log minimal details, enforce access control and retention, and tokenize if necessary. Partition keys should not embed raw secrets merely for convenient grouping.

## 28. Common Mistakes

1. **Using offsets as event IDs.** Retries/republishes receive new offsets yet remain the same event.
2. **Using orderId as event ID.** Erases valid updates to the same order.
3. **Generating a new UUID on every producer retry.** Breaks redelivery detection.
4. **Using correlationId as a unique event key.** One request spans multiple events.
5. **Failing to namespace locally unique IDs.** Collides data across sources/tenants.
6. **Partitioning by eventId when per-entity state is needed.** Scatters same-order events across workers.
7. **Treating partition keys as idempotency keys.** Different goals.
8. **Assuming same key guarantees absolute business order.** Multi-producers, replays, and partition changes break this.
9. **Comparing offsets across two partitions.** Two numbers without a shared coordinate system.
10. **Saving one max offset for an entire topic.** Loses individual partition progress.
11. **Confusing next offset with last processed offset.** Causes off-by-one skips or re-reads.
12. **Checkpointing fetched offsets before sink durability.** Loses data on crashes.
13. **Lacking idempotency on replay after sink commit.** Causes double-counting.
14. **Skipping offset commits for validly filtered/quarantined messages.** Consumer loops infinitely.
15. **Ignoring same event ID with conflicting payloads.** Masks source bugs.
16. **Using an in-memory Set and claiming exactly-once.** Crashes/rebalances wipe state.
17. **Assuming offsets stay contiguous after log compaction.** Mistakes compaction holes for lost events.
18. **Using offsets as event time.** Corrupts windows and temporal joins.
19. **Using watermarks instead of checkpoints.** Cannot tell how far the sink safely committed.
20. **Increasing partitions without state/ordering migration plans.** Keys shift owners unexpectedly.
21. **Not fencing zombie workers on rebalance.** Two owners write concurrently.
22. **Setting dedup TTL shorter than replay horizon silently.** Old replays sneak in as new events.
23. **Inferring external sink exactly-once from broker idempotence.** Wrong guarantee scope.
24. **Watching consumer lag=0 and declaring numbers accurate.** Joins, dedup, checkpoints, or aggregates can still be wrong.

## 29. Event Stream Design Checklist

- [ ] Distinguished event ID, entity ID, correlation ID, idempotency key, and partition key by business meaning.
- [ ] Event ID stable across retries, documented namespace/uniqueness, and handling for missing/conflicting IDs.
- [ ] Partition key chosen for state, ordering, and grain; composite keys canonically encoded with tenant when needed.
- [ ] Verified producers/serializers/partitioners and migration plans when partition counts or schemas evolve.
- [ ] Never assumed same key implies total business order; versions/sequences/tie-breakers used as needed.
- [ ] Read positions stored per topic/partition/group or proper source cursor scope, distinguishing next offset vs. last processed.
- [ ] Never comparing offsets cross-partition or using offsets as timestamps.
- [ ] Procedures for offset gaps, retention/compaction, lag, and expired positions.
- [ ] Distinguished fetched, processed, and committed progress; checkpoints never pass safely handled state/outputs.
- [ ] Under retries, sinks have idempotent keys, transactions/commit protocols, or equivalent mechanisms per guarantee level.
- [ ] Dedup state retention/horizon aligns with source replay, checkpoints, and audit needs.
- [ ] For stateful processing, state/watermark/timer recovery on rebalance and fencing for stale owners.
- [ ] For event time, watermarks, allowed lateness, TTL, versioning, and output updates/retractions per contract.
- [ ] For batch/micro-batch, half-open offset ranges, snapshot/log versions, and per-partition checkpoints.
- [ ] For joins/aggregations/flatMap, cardinality understood without dropping or multiplying records via wrong IDs.
- [ ] Tests cover duplicates, conflicts, gaps, two-point crashes, cross-partition, rebalances, late events, and expired positions.
- [ ] Physical record counts reconciled against logical events, lag/state/sink metrics, and controlled audits.

**Key takeaway:** **Event ID** answers *"is this the same event?"*; **partition key** answers *"which processing/state/ordering lane does this event belong to?"*; **read position** answers *"how far has the consumer read and safely committed in the log?"* These three concepts are related yet **cannot substitute for one another**. In **DATA_PROCESSING**, a reliable event-stream pipeline preserves business identity, routes partitions consistently, tracks per-partition read progress, checkpoints state, and writes idempotently so filtering, transformation, joins, and aggregation stay accurate across retries, batches, streaming, and distributed execution.

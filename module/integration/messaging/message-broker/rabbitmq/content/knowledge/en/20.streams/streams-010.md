# Per-Partition Ordering and Multi-Consumer Processing with RabbitMQ Streams

## Lesson Objectives

After this lesson, you will be able to:

1. Explain what **per-partition ordering** means and why a super stream does not provide global ordering across partitions.
2. Choose the right **partition key** so events for the same business entity land in the same partition.
3. Distinguish two multi-consumer models: **every consumer receives all data** vs. **instances in the same group share partitions**.
4. Combine **super streams** with **Single Active Consumer (SAC)** in the RabbitMQ Stream Java Client.
5. Design parallel processing, offset storage, failover, and idempotency without corrupting business update order.
6. Read logs, test partitioning, and diagnose consumer duplicates, stalled reads, or out-of-order processing.

**Context:** The **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module progresses from exchanges, queues, bindings, routing, and Java/Spring AMQP to publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, security, and cluster operations. In the **Streams** chapter, splitting an event stream across multiple partitions boosts storage and processing capacity. In return, the application must clearly define ordering boundaries and coordination across consumers.

## 1. Starting From the Data Model: Stream, Super Stream, and Partition

A RabbitMQ **stream** is an append-only message log readable by **offset**. A **super stream** is a logical entity composed of multiple sub-streams called **partitions**. For example, super stream `orders` with three partitions:

```text
                         Super stream: orders
                  routing key = orderId (stable)
                                |
                    hash/orderId routing
                     /          |          \
                    v           v           v
              orders-0      orders-1     orders-2
              --------      --------     --------
              O-100:A       O-200:A      O-300:A
              O-100:B       O-200:B      O-300:B
              O-100:C       O-200:C      O-300:C
                |             |            |
           own offsets   own offsets   own offsets
```

In the diagram, `A` is a creation event, `B` is an update, and `C` is completion. All events for `O-100` go into `orders-0` **if** the producer uses the same `orderId` as the routing key and keeps routing consistent. Likewise, `O-200` may land in `orders-1`.

**Core rule:** RabbitMQ preserves record order **within a single partition** according to the order records are written to the stream. There is no single shared offset or global order spanning `orders-0`, `orders-1`, and `orders-2`.

> **Note:** Routing does not promise that the three order IDs in the diagram land in three separate partitions. That is purely illustrative. Hashing can map multiple keys to the same partition.

### 1.1. Why Must "Correct Order" Be Defined Explicitly?

Consider the business flow:

```text
Order O-100: CREATED -> PAID -> SHIPPED
Order O-200: CREATED -> CANCELLED
```

The typical business rule is that `PAID` for **O-100** must not be applied before `CREATED` for **O-100**. However, `CANCELLED` for **O-200** can be processed concurrently with `SHIPPED` for **O-100**. By routing on `orderId`, you preserve ordering **per individual order** while allowing different orders in separate partitions to run in parallel.

| Concept | What RabbitMQ Guarantees / Supports | What the Application Must Still Do |
| --- | --- | --- |
| Storage order within one partition | Each message is placed at a position (offset) in its stream | Publishers must emit business events in the intended sequence |
| Order across multiple partitions | No global ordering is created automatically by super streams | Never assume A on partition 0 always occurs before B on partition 1 |
| Callback order within one partition | Consumer receives data in stream order, with one active consumer per group | Do not process in parallel and commit results in arbitrary completion order |
| Order after failover/replay | New consumer can resume from the partition's offset/checkpoint | Guard against duplicate processing and avoid skipping failed messages |
| Business time ordering | Offsets reflect write position, not global event time | If sorting by real-world time is needed, add version/sequence/timestamp |

### 1.2. Write Order Differs From Processing Completion Order

Suppose a consumer receives three messages for `O-100` in sequence:

```text
offset 10: CREATED   -- takes 500 ms to process
offset 11: PAID      -- takes  20 ms to process
offset 12: SHIPPED   -- takes  30 ms to process
```

If the callback hands all three messages off to an unconstrained thread pool, `PAID` and `SHIPPED` can **finish before** `CREATED` even though the stream stored them in exact order 10 → 11 → 12. SAC prevents **multiple active consumers on one partition within the same group**, yet SAC **does not fix asynchronous out-of-order execution bugs in your code**.

For state machines, ledgers, and entity-consistent systems, process sequentially per key, and advance progress markers only after prior work has succeeded.

## 2. The Partition Key Defines the Ordering Scope

### 2.1. Choosing the Key by the Entity Requiring Order

| Use Case | Suitable Partition Key | Reason | Keys to Avoid |
| --- | --- | --- | --- |
| Order lifecycle | `orderId` | CREATED/PAID/SHIPPED for the same order share a partition | Random `eventId` |
| Account transaction stream | `accountId` | Movements on the same account are processed sequentially | Per-transaction `transactionId` |
| Inventory updates per SKU | `skuId` or `warehouseId:skuId` | Updates to the same stock item stay ordered | Round-robin ignoring SKU |
| IoT device state | `deviceId` | Each device maintains a consistent state stream | Message timestamp |
| User session tracking | `sessionId` | Steps in a session stay in the same lane | Fresh UUID per event |

Choosing a random `eventId` as the key scatters events for one order across multiple partitions where they race. Choosing `country` in a global system funnels all traffic from the highest-volume country into one partition, creating a **hot partition**.

### 2.2. Conditions for Keeping the Same Key on the Same Partition

- Producers must extract the exact **same logical key** across all related events. `orderId = "O-100"` and `"o-100"` are normally treated as two different keys.
- Use a consistent routing strategy (same hash function, partition set, and config), especially when producers are written in multiple languages.
- Changing partition counts or switching hash algorithms **can change** the `key -> partition` mapping. Never assume scaling from 3 to 6 partitions keeps every existing key on its original partition. Plan migrations, versioned routing, or producer coordination during transitions.
- Routing the same key to the same partition preserves **write order** only. If two independent publishers emit `PAID` and `CREATED` concurrently, the broker does not infer business sequence; order depends on actual write arrival. Enforce business sequencing via a single sequence owner, event versions, or producer coordination.
- Control retries and publisher confirms: retries can duplicate messages or alter order if publish sequence and publishing IDs are unmanaged. Include `eventId` and `entityVersion` for business validation.

### 2.3. An Important Example of Cross-Partition Interleaving

```text
orders-0:  [O-100 CREATED] [O-100 PAID] [O-100 SHIPPED]
orders-1:  [O-200 CREATED] [O-200 CANCELLED]

Application processing timeline:
           O-200 CREATED → O-100 CREATED → O-200 CANCELLED → O-100 PAID...
```

Interleaved console logs are normal. You should only diagnose **out-of-order processing** if two events for the same entity are applied in reverse version order, or if the system claims a cross-partition ordering requirement without a mechanism to enforce it.

## 3. Multiple Consumers: Independent Subscriptions or Work Sharing?

In RabbitMQ Streams, simply creating more consumers **does not turn them into competing consumers** as in classic or quorum queues.

### 3.1. Two Consumers Reading Independently From the Same Stream

```text
         orders-0 (append-only)
          A -> B -> C -> D
            |          |
            v          v
   Consumer Analytics  Consumer Search
     A B C D              A B C D
```

Each consumer can read the same data, maintain its own offset progress, and never delete messages from the other consumer. This suits multiple **distinct business services** reacting to events: one builds reports, one updates search indexes, and one writes audit trails.

Running two replicas of **the same service** as ordinary consumers (without SAC) means both process **the exact same messages**. If both update the same target table without deduplication, totals get double-counted.

### 3.2. Single Active Consumer (SAC) on a Single Stream

SAC on streams (available since RabbitMQ 3.11) lets multiple consumer instances share **the same consumer name** on **the same stream**, while keeping only **one active instance** in that group at a time:

```text
           stream: orders-0
                  |
          group name: billing-v1
                  |
              [ACTIVE] ──> instance A (receives messages)
                  |
              [IDLE]   ──> instance B (standby)
                  |
              [IDLE]   ──> instance C (standby)

    If A disconnects: B or C can be promoted.
```

The consumer name serves as both the group identity and the reference key for offset tracking. Another consumer group, such as `analytics-v1`, can have its **own active consumer** on the same stream, independently processing all messages for a different business purpose.

**Limitation:** One stream + one SAC group = **at most one active consumer** at a time. Running 10 extra instances does not turn a single stream into 10 parallel workers for the same group; extra instances simply wait on standby for failover.

### 3.3. SAC on a Super Stream: One Active **Per Partition**

With a super stream, the client creates a **composite consumer**: a logical consumer managing multiple child consumers, one per partition.

Suppose a super stream has 3 partitions and 3 JVM instances running the same code, with the same `name("order-projector-v1")` and `singleActiveConsumer()` enabled:

```text
                         Group: order-projector-v1
                            (3 app instances)
                              A     B     C
orders-0                 -> [A]   (B)   (C)
orders-1                 -> (A)   [B]   (C)
orders-2                 -> (A)   (B)   [C]

[X] = active for partition; (X) = standby for partition
```

This is **one illustrative assignment**, not a fixed placement algorithm or guarantee of perfectly balanced distribution at all times. In the example there are **3 × 3 = 9 child consumers**, yet only **3 active** at once for that group: one active per partition. The client and broker rebalance when instances join or leave.

If you have only **2 partitions** and run **5 instances** in the same group, at most **2** child consumers will be active. To achieve greater useful parallelism, you need more partitions matched to your key design and load.

### 3.4. Quick Model Comparison

| Configuration | Who Receives Messages? | Load Shared Within One Group? | Best Fit |
| --- | --- | --- | --- |
| One stream, 2 regular consumers | Both can receive all messages according to their offsets | No | Two independent systems |
| One stream, 3 SAC consumers with same name | One active, two standby | Not parallel on that stream | Strict total order on one log |
| 3-partition super stream, 2 regular consumers | Each composite consumer reads all 3 partitions | No; causes duplicate work | Two separate business applications |
| 3-partition super stream, 3 SAC instances with same name | 3 active total, 1 active per partition | Yes, per partition | Scale out while keeping per-partition order |
| Super stream, 2 different group names | Each group has its own active consumer per partition | Within each group, yes | E.g., `billing-v1` and `analytics-v1` running concurrently |

**Do not confuse group name with partition key:** `name("billing-v1")` identifies **the consumer group**, while `orderId` routes **which message goes to which partition**. Both must be right to scale and keep order.

## 4. Practice with the RabbitMQ Stream Java Client

The examples use the **native Stream Java Client**, connecting to the RabbitMQ stream protocol (default typically TCP 5552) rather than an AMQP 0-9-1 listener on port 5672. Assume the Streams plugin, networking, permissions, and `com.rabbitmq:stream-client` dependency are configured.

### 4.1. Creating a Three-Partition Super Stream

Run once during infrastructure setup:

```java
import com.rabbitmq.stream.Environment;

Environment environment = Environment.builder()
    .host("localhost")
    .port(5552)
    .build();

environment.streamCreator()
    .name("orders")
    .superStream()
    .partitions(3)
    .creator()
    .create();

// Child streams are typically named: orders-0, orders-1, orders-2.
// Close environment when the admin utility finishes.
environment.close();
```

A super stream has topology corresponding to an exchange, partition streams, and bindings; the Stream Java Client fetches metadata automatically to locate partitions and route. You do not open separate connections per partition manually when using the composite client.

### 4.2. Producer: Routing All Events for an Order to the Same Partition

This snippet demonstrates a producer using **`orderId` as the routing key**, with `eventId` as a unique event identifier. Assume `orders` already exists, using a valid `Environment` as in the prior section:

```java
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.Producer;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

Producer producer = environment.producerBuilder()
    .superStream("orders")
    .routing(message -> {
        Object key = message.getApplicationProperties().get("orderId");
        if (key == null) {
            throw new IllegalArgumentException("Message missing orderId");
        }
        return key.toString();
    })
    .producerBuilder()
    .build();

// Call sequentially for the same orderId to preserve business order.
String orderId = "O-100";
String[] states = {"CREATED", "PAID", "SHIPPED"};

for (int version = 0; version < states.length; version++) {
    String eventId = UUID.randomUUID().toString();
    String state = states[version];

    Message message = producer.messageBuilder()
        .applicationProperties()
            .entry("orderId", orderId)
            .entry("eventId", eventId)
            .entry("version", version + 1)
        .messageBuilder()
        .addData(state.getBytes(StandardCharsets.UTF_8))
        .build();

    producer.send(message, status -> {
        if (!status.isConfirmed()) {
            // Example: log / route to a controlled retry flow.
            // Production must ensure retries do not reorder business events.
            System.err.println("Publisher confirm failed: " + eventId);
        }
    });
}

// Close producer only after pending publishes are confirmed/handled.
// producer.close();
```

**What to observe:** the three messages with `orderId=O-100` always go through the same hash algorithm and topology, so they route to the same partition. Distinct `eventId` values do not affect partition selection. Never use a random `eventId` as the partition key when you want ordering per `orderId`.

This code issues `send` calls in a loop; publisher confirm callbacks execute asynchronously. It does **not** guarantee every message is broker-confirmed before the loop finishes. In a production publisher, handle retries, timeouts, and in-flight tracking to preserve order—especially if multiple producers can write for the same `orderId`. With streams, publisher confirms measure write progress while consumer checkpoints measure read progress—two distinct mechanisms.

### 4.3. Consumer: Multiple Instances in One Group, One Active per Partition

Run the following application across **three processes/JVMs**, using the same name `order-projector-v1`. Each process creates a composite consumer:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import java.nio.charset.StandardCharsets;

Environment environment = Environment.builder()
    .host("localhost")
    .port(5552)
    .build();

Consumer consumer = environment.consumerBuilder()
    .superStream("orders")
    .name("order-projector-v1")           // same group across all instances
    .singleActiveConsumer()              // one active per partition
    .offset(OffsetSpecification.first())  // when no offset is stored yet
    .messageHandler((context, message) -> {
        String partition = context.stream();  // orders-0 / orders-1 / orders-2
        long offset = context.offset();        // partition-specific offset
        String orderId = String.valueOf(
            message.getApplicationProperties().get("orderId"));
        String state = new String(
            message.getBodyAsBinary(), StandardCharsets.UTF_8);

        // Simple example: synchronous, sequential processing inside handler.
        // Production: update state + deduplicate by eventId/version.
        System.out.printf(
            "partition=%s offset=%d order=%s state=%s%n",
            partition, offset, orderId, state);
    })
    .build();

// Keep app running; close consumer and environment on shutdown.
// consumer.close();
// environment.close();
```

Meaning of the configuration calls:

1. `.superStream("orders")` creates a composite consumer and discovers partitions.
2. `.name("order-projector-v1")` identifies the shared group and enables offset tracking.
3. `.singleActiveConsumer()` instructs RabbitMQ to keep only one active child consumer per partition for this group.
4. `.offset(first())` sets the start position when the group has no stored offset yet. Once a checkpoint exists, the client can resume from the stored offset instead of replaying from the beginning.
5. `context.stream()` and `context.offset()` form the **location pair** for logging and checkpointing. Never store only an offset number and apply it across all partitions.

**Do not misread console output:** lines from `orders-0` and `orders-1` may interleave because partitions are processed in parallel. Verify ordering by checking offset and business version sequence **within the same partition / same orderId**.

### 4.4. What If the Consumer Does Not Enable SAC?

If you replace `.name(...).singleActiveConsumer()` with an ordinary consumer:

```java
Consumer auditConsumer = environment.consumerBuilder()
    .superStream("orders")
    .offset(OffsetSpecification.first())
    .messageHandler((context, message) -> {
        System.out.println(context.stream() + "@" + context.offset());
    })
    .build();
```

Every process running this code can read all partitions from the specified position. That works well for **independent services** wanting a full feed or replay, yet causes **duplicate processing** if you expected multiple replicas of the same service to divide the workload.

## 5. Offsets and Checkpoints: One Position per Partition

Suppose group `order-projector-v1` has processed:

| Partition | Last Processed and Stored Offset | Effect on Restart |
| --- | ---: | --- |
| `orders-0` | 120 | Can resume right after `orders-0`'s progress |
| `orders-1` | 450 | Does not apply `orders-0`'s 120 to `orders-1` |
| `orders-2` | 87 | Resumes independently using `orders-2`'s checkpoint |

In the Stream Java Client, a named consumer uses **automatic offset tracking** by default; the client periodically persists progress. With a composite consumer on a super stream, tracking operates per partition. If storing externally, key your checkpoints by `(consumerGroup, partitionName, lastSuccessfullyProcessedOffset)`.

### 5.1. Automatic Tracking and Limitations of Async Handlers

Automatic tracking fits when `messageHandler` completes work synchronously, because the client can store the offset after the callback finishes. If the callback only calls `executor.submit(...)` and returns immediately, the checkpoint can advance **before** the background task updates the database.

```java
// RISKY PATTERN - do not use where accurate checkpoints are required:
.messageHandler((ctx, msg) -> {
    executor.submit(() -> updateDatabase(msg));
    // Callback finishes, yet updateDatabase may still be running or have failed.
})
```

If async processing is needed, adopt one of these designs:

- One sequential worker per partition/key; only store the offset once all messages **up to that offset** succeed.
- Use a completion barrier: track in-flight tasks and never commit past an incomplete offset.
- If checkpoints and database writes cannot share an atomic transaction, persist **eventId + version** in storage to reject duplicates.

### 5.2. Manual Tracking for Multi-Partition Consumers

The Java Stream Client supports `.manualTrackingStrategy()` and `context.storeOffset()`. With a composite super stream consumer, use **`context.storeOffset()`**—do not call `consumer.store(offset)` on the composite consumer, because a bare numeric offset cannot identify which partition to update.

```java
Consumer consumerWithManualCheckpoint = environment.consumerBuilder()
    .superStream("orders")
    .name("order-projection-manual-v1")
    .singleActiveConsumer()
    .manualTrackingStrategy()
    .builder()
    .messageHandler((context, message) -> {
        applyEventIdempotently(message); // business method you implement
        context.storeOffset();           // clear example, though storing per message is costly
    })
    .build();
```

This is a short snippet showing where to call the API. Under real load, store offsets in batches or on a timer to cut I/O, maintain per-partition checkpoints, and ensure processing succeeds before storing. If the handler throws an exception, enforce a retry/replay policy and never accidentally store a checkpoint past a failing event.

### 5.3. Active Ownership Handoff When a Consumer Dies

Typical sequence:

```mermaid
sequenceDiagram
    participant A as Instance A (active orders-0)
    participant R as RabbitMQ
    participant B as Instance B (standby orders-0)
    participant DB as Database
    R->>A: Deliver offset 101
    A->>DB: Apply event 101
    Note over A,R: A disconnects before storing new checkpoint
    R-->>B: Promote B for orders-0
    B->>R: Fetch resume position / checkpoint
    R->>B: May redeliver offset 101
    B->>DB: Check eventId/version, skip if already applied
```

SAC provides **continuity** by promoting a standby instance. However, if the database committed before the offset was stored, the successor consumer **may see the old message again**. This gives at-least-once delivery in typical architectures; never claim "having SAC means exactly-once."

With **manual tracking** and SAC, the client cannot automatically know which offset the application actually finished processing when a partition changes hands. Implement `consumerUpdateListener` or an equivalent checkpoint mechanism: read the right checkpoint when becoming active, and store the **completed** position for that specific partition when becoming inactive. The callback provides `context.stream()` to identify the partition. With automatic tracking and synchronous handlers, the client coordinates ownership transitions and persists progress using its tracking strategy.

## 6. Preserving Business Order When Using Multiple Processing Threads

### 6.1. Right Way: Parallel Across Partitions, Sequential Within Each Partition

```text
orders-0:  O-100 v1 -> O-100 v2 -> O-100 v3     Partition 0 worker
orders-1:  O-200 v1 -> O-200 v2                 Partition 1 worker
orders-2:  O-300 v1 -> O-300 v2 -> O-300 v3     Partition 2 worker

        Three workers can run concurrently.
        Each worker applies events in the partition's stored order.
```

This is the straightforward choice for an `orderId`-keyed state machine. If messages in the same partition span multiple `orderId`s, you can dispatch per-key inside the worker, but per-partition checkpoint commits must still wait until every message below the target offset finishes.

### 6.2. Why "Just Spin Up a Thread Pool" Causes Bugs

Suppose:

```text
offset 50: UPDATE balance +100  (takes 800 ms)
offset 51: UPDATE balance -70   (takes  20 ms)
```

A parallel executor can apply `-70` before `+100`. For simple commutative arithmetic the final number might happen to match, yet for credit checks, account freezes, state transitions, or fraud alerts, changing order breaks business logic.

The fix is pinning events for the same entity to a sequential lane or checking versions / optimistic locking in the database. If events across different partitions modify **the same database row**, partitioning by `orderId` may be insufficient; consider partitioning by `accountId`, `skuId`, or whichever entity requires serialized updates.

### 6.3. Versioning Events to Detect Anomalies

Example payload:

```json
{
  "eventId": "evt-8ac2",
  "orderId": "O-100",
  "version": 3,
  "eventType": "OrderShipped",
  "occurredAt": "2026-11-28T06:00:00Z"
}
```

In the read model, store `lastAppliedVersion` per `orderId`:

1. If `version == lastAppliedVersion + 1`: apply the event and update the version.
2. If `version <= lastAppliedVersion`: treat as already applied (check `eventId` to confirm duplicate) and skip safely.
3. If `version > lastAppliedVersion + 1`: halt updates for that entity and alert on a missing event or out-of-order publish.

Exact rules depend on the domain: some systems emit multiple event types without contiguous entity versions, requiring a dedicated sequence field. **Timestamps cannot replace versions** because timestamps can collide, suffer clock skew, or arrive late.

## 7. Scaling and Operating a Consumer Group

### 7.1. Partition Count Caps Parallelism for a Single SAC Group

| Partitions | App Instances in Same SAC Group | Max Active Child Consumers | Practical Reality |
| ---: | ---: | ---: | --- |
| 1 | 4 | 1 | Three remaining instances sit mostly on standby |
| 3 | 1 | 3 | One instance can still process all three partitions concurrently |
| 3 | 3 | 3 | Actives can spread across multiple instances |
| 3 | 8 | 3 | Adding instances does not increase active partition concurrency |
| 8 | 4 | 8 | Each instance can be active on multiple partitions |

The active counts above are **maximums** when healthy and every partition has an eligible consumer. Actual throughput also depends on key distribution, message size, broker I/O, handler speed, and database overhead. **A single hot key still bottlenecks throughput even with more partitions**, because all events for that key land in one partition.

### 7.2. Rebalancing, Failover, and Operational Boundaries

- **An instance stops:** RabbitMQ promotes a standby consumer for affected partitions. The new consumer resumes from the stored offset or configured policy.
- **Adding instances:** active assignments may redistribute; never assume a given instance permanently owns a specific partition.
- **Renaming the group:** `order-projector-v2` is a new consumer identity; it does not automatically inherit `order-projector-v1`'s checkpoints. Choose the initial read offset deliberately.
- **Running two business groups:** `inventory-v1` and `billing-v1` keep independent checkpoints and read the same partitions for separate purposes.
- **Retention:** a checkpoint older than retained data cannot recover messages already pruned from the stream.

### 7.3. What Metrics Should You Monitor?

| Metric / Log Field | What to Observe | Purpose |
| --- | --- | --- |
| `groupName`, `partition`, `instanceId` | Which instance is active vs. standby | Detect skewed assignments or rebalance thrashing |
| Last received / processed / stored offset **per partition** | Gap between delivery, completion, and checkpoint | Detect backlogs or premature checkpoints |
| End offset / consumer lag **per partition** | Which partition is falling behind | Spot hot partitions and slow handlers |
| Receive/process rate, handler latency | Throughput and processing time | Bottleneck analysis and sizing |
| Duplicate, version-mismatch, retry, poison counts | Business logic errors or failovers | Data integrity and incident investigation |
| Publisher confirm timeouts / negative confirms | Uncertain write persistence | Never ignore publish errors; control retries |

When building dashboards, never add or subtract offsets across **different partitions** to compute ordering or message counts. Offsets are scoped to one partition, can have gaps, and do not equate to message counts.

## 8. Common Failure Scenarios

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Two app instances both process every event | Regular composite consumer without SAC | To share load within one service, share `name` and enable `singleActiveConsumer()` |
| Fourth app instance logs nothing despite traffic | Three partitions already have three actives; fourth is standby | Expected SAC design; verify ownership |
| `OrderPaid` updates before `OrderCreated` | Different routing keys or unordered async execution | Pin routing key to `orderId`; process sequentially / validate versions |
| Old events repeat after failover | DB committed before offset was stored | Enforce idempotency by `eventId`; audit checkpoint timing and retries |
| One partition always has huge lag | Hot key or multiple hot keys colliding on one partition | Analyze key distribution, workload, and partitioning strategy |
| Adding instances does not raise throughput | Partition count or database is the bottleneck | Measure lag/CPU/DB; revisit partition key and sizing |
| Renaming `name` triggers replay or skips backlog | New group has no prior checkpoint | Define explicit initial offset policy for new groups |
| Offset 250 from `orders-2` applied to `orders-1` | External checkpoint key omits partition name | Key checkpoints by `(group, partition, offset)` |
| Scaling partitions shifts where keys land | Hash mapping changes with topology | Plan migration/versioned routing; avoid ad-hoc changes when order is strict |
| Combined logs interleave despite valid per-order sequence | Parallel partition execution | Inspect by `orderId`, `partition`, `version`; do not sort by console log order |

## 9. Verifiable Practice Lab

**Step 1: Create super stream** `orders` with 3 partitions as in Section 4.1.

**Step 2: Publish** `O-100` events versions 1, 2, 3 and `O-200` events versions 1, 2. Keep the routing key consistent per order. Include `eventId` and `version` in messages for later verification.

**Step 3: Start 2 regular consumers** with `first()`. Observe both printing historical messages across all three partitions.

**Step 4: Run 3 SAC instances** sharing `name("order-projector-lab-v1")`. Log instance, partition, offset, and `orderId`. Verify each partition has at most one active consumer in the group at a time, and partitions distribute across instances.

**Step 5: Stop the active instance** holding a partition and watch another instance take over. Verify processing continues, accepting potential redelivery if checkpoints lagged.

**Step 6: Test an async handler** in a test environment: intentionally delay version 1 relative to version 2 and observe what order reaches the database. Fix it with sequential processing or version checking, re-run, and compare.

**Step 7: Verify per-partition checkpoints.** Record processed offsets separately for `orders-0`, `orders-1`, `orders-2`; restart the group and verify checkpoints are never mixed across partitions.

Pass criteria:

- Events for the **same `orderId`** consistently land in the same partition under the test configuration.
- Each order's version sequence is **applied in order** to the read model.
- There is **only one active consumer per partition within an SAC group**.
- Adding instances does not cause duplicate processing during normal operation; during failover, idempotency handles redelivered messages.
- You can accurately explain why combined logs across multiple partitions interleave.

## 10. Self-Check Questions

1. **A super stream has 4 partitions and an SAC group runs 7 instances. At most how many child consumers are active?** — At most **4**, one per partition for the group.
2. **Two regular consumers both use `first()` on a super stream. Is each message "split in half" between them?** — **No.** Both consumers can read the same dataset independently.
3. **Why is `orderId` generally better than `eventId` as a partition key?** — So all events for the same order go to the same partition, preserving per-entity order.
4. **Does SAC guarantee `exactly once` with a database?** — **No.** A crash between DB commit and checkpointing can still cause reprocessing.
5. **Two partitions both having offset 100 means their messages have a related order?** — **No.** Offsets are scoped independently per partition.
6. **SAC is enabled yet version 3 finishes before version 2—what should you check?** — Check the routing key, producer send order, and whether the callback processes asynchronously.
7. **Can you scale indefinitely by adding consumer replicas on a single partition?** — **No.** One SAC group has at most one active consumer on that partition.

## Conclusion

- **Ordering is defined per partition**, with no global super-stream ordering.
- **Stable routing keys per business entity** allow related events to preserve sequence within a partition.
- **Multiple consumers** read the same data independently by default; to have replicas of one service split partitions, use **Single Active Consumer + a shared consumer name**.
- **One active consumer per partition per group** preserves delivery order, yet does not preserve business commit order if your handler fans out work arbitrarily in parallel.
- **Per-partition offsets/checkpoints, idempotency, and version checks** are essential for production and failover.

## References

- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): stream semantics, super streams, Single Active Consumer.
- [RabbitMQ Stream Java Client — Stable reference](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): Super Streams, routing, consuming, SAC, offset tracking, and `consumerUpdateListener`.
- [RabbitMQ Stream Java Client — Java API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/): `ConsumerBuilder`, `MessageHandler.Context`, `ProducerBuilder`, `MessageBuilder`.

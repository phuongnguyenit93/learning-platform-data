# Offset Tracking and Resuming Each Consumer's Progress in RabbitMQ Streams

In RabbitMQ Streams, multiple applications can independently read the same data stream. To restart after deployments, disconnects, or crashes without re-reading from the beginning, each application needs to know **how far it has safely processed**. RabbitMQ Streams supports saving this progress as **offset tracking**.

This lesson focuses on the Stream protocol and the Java Stream Client. This is the progress-tracking mechanism for stream consumers; it differs from `basicAck` used by consumers on traditional AMQP queues.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish **message offset**, **stored offset (checkpoint)**, and **next read position**.
- Organize independent progress per consumer using stable identifiers.
- Configure automatic and manual offset tracking in the Java Stream Client.
- Recover after crashes, understand checkpoint limitations, and design for duplicate handling.
- Identify issues involving asynchronous processing, super streams, and retention expiration.

## 2. Why Does Each Consumer Need Its Own Progress?

Suppose the `orders-stream` stream contains `OrderCreated` events. Two applications read the stream:

- `billing-service` generates invoices; it is currently processing up to offset 520.
- `analytics-service` builds reports; it has only processed up to offset 410.

If both services shared a single checkpoint, `billing-service` moving faster would cause `analytics-service` to skip data. Instead, each service needs **its own consumer name** and corresponding stored progress:

| Stream | Consumer name | Processed and checkpointed offset (illustrative) |
| --- | --- | ---: |
| `orders-stream` | `billing-service-v1` | 520 |
| `orders-stream` | `analytics-service-v1` | 410 |

When `analytics-service-v1` restarts, the client can use the offset stored for **that exact name** to resume reading. It does not depend on how far `billing-service-v1` has progressed.

> **Design rule:** Keep `name` stable across restarts of the same logical consumer. Use a different name for an application that needs independent read progress. Accidentally changing the name usually makes the client treat it as a brand-new consumer.

## 3. What Is an Offset and What Does a Checkpoint Store?

A stream is an append-only log. Each message has an **offset**, representing its position in the stream. A consumer can choose to read from an older position without deleting data being read by other consumers. Messages are removed only according to the stream's **retention**, not because a consumer has processed them.

Three frequently confused concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| Message offset | Position assigned to the message by the broker within a stream | The message just processed has offset `520` |
| Stored offset / checkpoint | Marker recorded by the consumer so it can recover | `billing-service-v1` stores `520` |
| Read position on recovery | Where the client resumes looking for messages on resubscribe | First message with offset `521` or higher, if still retained in the log |

The checkpoint should represent a **successfully processed message**, not merely a message received over the network. If a consumer has received offset `530` but business work has only completed up to `520`, you must not store `530` as a safe checkpoint.

**Offsets are not necessarily contiguous:** offset 520 does not mean there were exactly 521 messages. A stream also contains internal entries such as tracking records; therefore, do not use `offset % 100 == 0` to conclude 100 messages were processed, and do not subtract two offsets to get an exact backlog message count.

```mermaid
flowchart LR
    S["orders-stream<br/>append-only log"] --> B["billing-service-v1"]
    S --> A["analytics-service-v1"]
    B --> BC["Separate checkpoint<br/>offset 520"]
    A --> AC["Separate checkpoint<br/>offset 410"]
    BC --> R1["Restart billing:<br/>read after 520"]
    AC --> R2["Restart analytics:<br/>read after 410"]
```

The numbers in the diagram are purely illustrative; the actual resume position also depends on which messages are still retained by the stream.

## 4. How Does RabbitMQ Store and Look Up Checkpoints?

RabbitMQ Streams supports **server-side offset tracking**: the broker stores offset metadata per named consumer directly in the stream. Applications do not strictly need to create an extra database table just to record read positions.

For this mechanism to work in the Java Stream Client, two conditions are required:

1. The consumer has a stable `name`, such as `billing-service-v1`.
2. The client **periodically stores the offset**, either via an automatic strategy or via manual store calls.

For example, if the previous run stored offset `520`, when a new run uses the same name and stream, the Java client will prioritize the stored offset to resume. The configured start offset only serves as the fallback for the **initial run when no checkpoint exists yet**.

**Do not share a name casually.** RabbitMQ does not strictly enforce uniqueness of `name`. Two independent consumers on the same stream with the same name writing checkpoints can overwrite or interleave each other's progress. If your goal is one active consumer and one standby consumer, look into **single active consumer** instead of running two independent consumers fighting over the same checkpoint.

## 5. Choosing an Offset When Starting to Read

The Java Stream Client provides `OffsetSpecification`:

| Setting | Behavior when **no** stored checkpoint exists |
| --- | --- |
| `OffsetSpecification.first()` | Reads from the earliest message currently still retained |
| `OffsetSpecification.next()` | Waits only for new messages appearing after subscription; this is the default if no start point is configured |
| `OffsetSpecification.last()` | Reads from the current **last chunk**, which may contain multiple messages; not equivalent to "only the final message" |
| `OffsetSpecification.offset(n)` | Requests starting at offset `n` (or the next valid position if that exact offset is absent) |

When a consumer uses server-side tracking and already has a stored offset, **the client prioritizes the checkpoint position** over `.offset(OffsetSpecification.first())` or `.next()` at initialization. To intentionally replay a data range, design a dedicated replay flow rather than merely changing `.offset(...)` on an existing consumer and assuming the checkpoint is ignored.

## 6. Automatic Offset Tracking: A Starting Solution

With the Java Stream Client, simply giving a consumer a name enables **automatic tracking** by default. You can specify the strategy explicitly and tune its frequency:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.OffsetSpecification;
import java.time.Duration;

// Assume `environment` is already created and `orders-stream` exists.
Consumer consumer = environment.consumerBuilder()
    .stream("orders-stream")
    .name("analytics-service-v1")
    .offset(OffsetSpecification.first()) // Used if no checkpoint exists yet
    .autoTrackingStrategy()
        .messageCountBeforeStorage(5_000)
        .flushInterval(Duration.ofSeconds(5))
    .builder()
    .messageHandler((context, message) -> {
        // Complete synchronous processing here before the handler returns.
        processAnalyticsEvent(message);
    })
    .build();
```

In the example above, `processAnalyticsEvent` is the business method your application must implement. The client counts messages processed by the handler and periodically stores the offset. According to the Java Stream Client documentation, the current defaults for the automatic strategy are **10,000 messages** before count-based storage and **5 seconds** for the idle flush check interval; the example above lowers the threshold to 5,000.

**Critical condition:** the handler must not return as if it succeeded while actual work is still running inside a `CompletableFuture`, thread pool, or internal queue. If work is handed off asynchronously, automatic tracking can record a checkpoint prematurely. In that case, you need an explicit completion-tracking mechanism so checkpoints only advance past safely completed messages.

Automatic tracking fits handlers that are sequential, synchronous, and safe to re-run without incorrect side effects. Storing more frequently reduces duplicate reprocessing after a crash, at the cost of extra tracking metadata writes.

## 7. Manual Offset Tracking: Controlling When Writes Happen

Manual tracking lets the application call `context.storeOffset()` after processing succeeds. The example below stores a checkpoint every 500 successful messages to reduce store operations:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.OffsetSpecification;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong processed = new AtomicLong();

// `environment` is already created; `processOrderIdempotently` is business logic.
Consumer consumer = environment.consumerBuilder()
    .stream("orders-stream")
    .name("billing-service-v1")
    .offset(OffsetSpecification.first())
    .manualTrackingStrategy().builder()
    .messageHandler((context, message) -> {
        try {
            // Return only after the business transaction commits successfully.
            processOrderIdempotently(message);

            if (processed.incrementAndGet() % 500 == 0) {
                context.storeOffset(); // Store the current message's offset.
            }
        } catch (Exception failure) {
            System.err.printf("Error at offset %d: %s%n",
                context.offset(), failure.getMessage());
            // Stop reading so we do not checkpoint past a failed message.
            context.consumer().close();
        }
    })
    .build();
```

This is an **illustrative snippet** for a synchronous handler; business methods and `Environment` lifecycle management must be added in a real application. For complex error handling, use a controlled retry or error-lane policy before allowing the checkpoint to advance.

Notes when using manual tracking:

- `context.storeOffset()` stores the offset of the current message; you do not need to pass `offset + 1` here.
- For a **single stream**, you can also store an explicit offset with `consumer.store(long)`; the developer must ensure all earlier messages have completed.
- On graceful consumer shutdown, drain in-flight work and store the final completed offset if you want to minimize re-reads on restart.
- Do not call `storeOffset()` merely after *receiving* a message or before business processing commits successfully.
- There is no need to store on every single message under heavy load. Each tracking store writes an additional record into the stream; choose an interval balancing I/O cost against acceptable replay volume.

For example, if the application stops after 780 messages with the latest checkpoint at message 500: after a crash, the next run may re-read messages 501 through 780. This is normal under **at-least-once** processing semantics.

## 8. Recovery Flow After a Consumer Stops

Imagine a run with 1,000 messages ready in the stream:

1. `billing-service-v1` reads and processes successfully; its last checkpoint records the offset of message 600.
2. The service processes up to message 650 and then crashes abruptly. Business results for 601–650 may already be committed, though not yet checkpointed.
3. The service restarts with the **same consumer name**, same stream, and same tracking configuration.
4. The Java client retrieves the stored checkpoint and asks RabbitMQ to replay from after that offset. Messages already processed but not yet checkpointed may be redelivered.
5. The application handles repeated messages via idempotency and then continues reading new messages.

```mermaid
sequenceDiagram
    participant B as Billing consumer
    participant R as RabbitMQ Stream
    participant D as Business DB
    B->>R: Subscribe (name=billing-service-v1)
    R-->>B: Message @600
    B->>D: Commit result @600
    B->>R: Store offset @600
    R-->>B: Messages @601..650
    B->>D: Commit results
    Note over B: Crash before next checkpoint
    B->>R: Resubscribe (same name)
    R-->>B: Replay after offset @600
    B->>D: Apply idempotency on redelivery
```

This pattern provides **progress recovery**, but does not guarantee business effects execute strictly once. Writing to the database and storing an offset on the broker are two independent operations; a crash can always occur between them.

### Using Idempotency to Handle Redelivered Messages

A common approach is giving each event a stable `eventId`. Either the business table has a unique constraint on `eventId`, or a `processed_events` table records processed IDs. Inside **the same database transaction**:

1. Atomically check/record `eventId` (for example via a unique constraint).
2. If new, create the invoice or apply the business state change.
3. Commit the transaction; only then allow the consumer to advance its checkpoint.

If a crash occurs after step 3 but before checkpointing, replay will encounter the existing `eventId` and skip creating a second invoice. Do not use an in-memory boolean flag as a processed marker, since that state disappears on crash.

### Why Is Early Checkpointing Dangerous?

| Operation Order | Crash Scenario | Consequence |
| --- | --- | --- |
| Process successfully → store offset | Crash before storing offset | May re-read; safely handled by idempotency |
| Store offset → process business logic | Crash after storing but before processing | May **skip business work** because progress already moved past the message |
| Async processing → checkpoint on job submit | Job fails after checkpoint | May lose business work without completion tracking |

If multiple tasks run in parallel, track the **contiguous completed frontier**, rather than immediately storing the highest completed offset. For example, if message 105 finishes while offset 104 is still running, the checkpoint must not move past 104.

## 9. Situations Requiring Explicit Decisions

### First-Time Consumer With No Checkpoint

Choose `first()` to read retained history, or `next()` if you only want new data. A new consumer name does not automatically inherit the old name's offset. Document this choice intentionally when renaming services, changing environments, or versioning consumers.

### Consumer Outage Longer Than Retention

Streams may enforce `max-age` and/or `max-length-bytes` policies, deleting older segments. If the log portion needed for recovery has been removed, offset tracking **cannot recreate lost messages**. Size retention above expected outage duration plus catch-up time, and maintain a backfill procedure from the original data source when needed.

### An Application With Multiple Replicas

If every replica needs to read the **entire** stream, give them distinct consumer names. If replicas serve **one** logical workload with a shared checkpoint and need failover, look into **single active consumer**. Do not assume that giving two simultaneously active consumers the same `name` automatically creates a work-sharing group like competing consumers on a standard queue.

### Super Streams (Partitioned Streams)

In a super stream, offsets are meaningful only **within each sub-stream/partition**. There is no single numeric offset across all partitions. The Java client manages tracking per partition and exposes `context.stream()` to identify the partition being processed.

- With manual tracking on a super stream, use `context.storeOffset()`; `Consumer#store(long)` cannot identify which partition to update and is not the right API here.
- When combining super streams with single active consumer, pay attention to partition handoff. With automatic tracking, the client assists with checkpointing on active state changes; with manual tracking, the application may need `consumerUpdateListener` to save the last position and determine the starting offset on ownership transfer.
- If using an external store, the checkpoint key must include at least **logical consumer + partition/stream**, rather than `consumerName` alone.

### Storing Checkpoints Outside RabbitMQ

You can store offsets in a database table or another state store. In that case, the application reads the stored offset itself and specifies the starting point on subscribe (usually **after the last processed offset**), including when re-subscribing after connection drops. The Java client provides `subscriptionListener` for this purpose; that API is marked experimental in the client docs. With single active consumer, `consumerUpdateListener` helps determine the offset when a replica becomes active.

The advantage of an external store is that you can persist the processed marker and business changes in the same transaction (when the design allows). The trade-off is that the application must handle consistency, recovery, network errors, and monotonic checkpoint protection itself.

## 10. Monitoring Progress and Operational Troubleshooting

Monitor the following signals for **each consumer name and stream/partition**:

| Signal | Interpretation | What to Check |
| --- | --- | --- |
| Offset of most recently processed message | How far the consumer has actually finished | Slow handlers, business errors, in-memory backlog |
| Checkpointed offset | Position recoverable after crash | Gap relative to completed work; tracking config |
| Time of last checkpoint | Whether progress is advancing | Consumer stopped, offset store errors, quiet periods |
| Age of unprocessed messages / processing lag | Ability to keep up with producers | Ingestion rate, replica/partition count, resources |
| Reprocessed / idempotency-suppressed count | Stability across failovers | Crash loops, overly sparse checkpoints, re-subscriptions |

Do not compute the exact count of unprocessed messages purely via `latestOffset - storedOffset`, because offsets can be non-contiguous. Combine client metrics, broker metrics, and business counters when evaluating lag.

Typical issues:

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Restart reads from the beginning or only gets new messages | Renamed `name`, changed stream, no checkpoint; `first()`/`next()` behavior differs from expectations | Verify consumer identity and bootstrap offset |
| Duplicate messages processed after restart | Latest checkpoint lags behind business commits | Ensure idempotency; tune store frequency |
| Risk of skipped messages despite fresh checkpoints | Checkpointing before work completes or untracked async work | Checkpoint only up to safely completed work |
| Two replicas exhibit erratic progress | Accidentally shared the same `name` between two independent readers | Separate consumer names or enable single active consumer |
| Cannot replay older data | Data exceeded retention | Increase retention appropriately, plan backfill |

## 11. Practice Lab: Proving Independence and Resumability

**Preparation:** RabbitMQ with `rabbitmq_stream` enabled and Stream protocol port open (typically `5552`), a stream `orders-stream`, Java Stream Client, and a producer capable of sending events with recognizable `eventId` values. You can use the RabbitMQ Management UI or an appropriate tool to create the stream before running consumers.

1. Send 200 events into `orders-stream`. Run `billing-service-v1` with `OffsetSpecification.first()` and manual tracking; in the lab, store every 20 messages so you can observe checkpoint changes.
2. Let the consumer process 60 events and stop it after a checkpoint; restart with the exact same `name`. Verify it resumes from messages after the stored marker.
3. Let the consumer process 15 more events, then kill it abruptly **before** the next checkpoint. Restart and inspect `eventId` values: events after the checkpoint may appear again, but the business results table must have no duplicate rows.
4. Run a second consumer named `analytics-service-v1` with `first()`. Verify it reads its own history independently rather than using `billing-service-v1`'s progress.
5. Try renaming `billing-service-v1` to `billing-service-v2`: explain why this is a new identity and why the starting point when no checkpoint exists must be chosen intentionally.
6. Increase message volume, raise the checkpoint interval from 20 to 1,000, and measure how many messages are replayed after a crash. Note the trade-off between checkpoint write frequency and replay volume.

**Completion criteria:** you can explain why consumers maintain independent progress, resume without depending on other consumers, and avoid duplicate invoices even when messages are replayed.

## 12. Self-Check Questions

1. Why is `context.offset() + 1` not the value to pass to `context.storeOffset()`?
2. What is the risk of assigning the same `name` to two independent consumers running concurrently?
3. Why can a handler that submits a job to a thread pool and returns cause automatic tracking to mis-time checkpoints?
4. After a crash, why can an already-successfully-processed message still appear again?
5. Why must retention exceed the expected outage duration? If old data has been deleted, can a checkpoint recover it?
6. For super streams, why must offsets be tracked per partition?

## References

- [RabbitMQ Stream Java Client — Tracking the Offset for a Consumer](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/#tracking-the-offset-for-a-consumer): automatic/manual tracking, offset recovery, single active consumer, and super streams.
- [RabbitMQ Stream Tutorial — Offset Tracking (Java)](https://www.rabbitmq.com/tutorials/tutorial-two-java-stream): practicing offset storage and resuming on restart.
- [RabbitMQ Docs — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): offsets, retention, and stream characteristics vs queues.

**Remember:** A checkpoint is a promise that a consumer can safely move forward from the stored marker. Name consumers consistently, store checkpoints only after successful processing, and always design to tolerate message replay.

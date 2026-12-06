# Offsets and Choosing Where to Start Reading in RabbitMQ Streams

## Lesson Objectives

After this lesson, you will be able to:

- Explain what an offset represents in a RabbitMQ Stream and why an offset differs from a delivery tag, message sequence number, or traditional queue acknowledgement.
- Accurately distinguish `first`, `last`, `next`, numeric offsets, and timestamps when initializing a consumer.
- Choose the right starting position for real-time services, historical data reprocessing, post-incident recovery, and time-window queries.
- Use the RabbitMQ Stream Java Client to set the reading position, store progress, and resume after a consumer restart.
- Recognize scenarios prone to data loss or duplicate processing: retention, delayed checkpoints, consumer naming, chunks, timestamps, and super streams.

**Context:** The RabbitMQ module covers building asynchronous messaging systems from exchanges, queues, bindings, and routing to Java/Spring AMQP, acknowledgements, retries, dead-lettering, quorum queues, and operations. With **Streams**, applications read an append-only message log that can be retained and read multiple times. Therefore, deciding *where to read from* becomes a business design decision, not merely a connection setting.

## 1. What Is an Offset in a Stream?

A RabbitMQ Stream stores records in order inside an append-only log. Each record has an **offset**, which is its logical position within that *specific stream*. When a consumer subscribes, the broker needs to know **where to start delivering data**. Once the consumer finishes processing, the application can store a **checkpoint** (the processed offset) so the next run can resume from there.

For example, the `orders-stream` stream contains these events:

| Illustrative Offset | Event | Meaning |
| ---: | --- | --- |
| 0 | `OrderCreated(O-01)` | Order created |
| 1 | `PaymentReceived(O-01)` | Payment received |
| 2 | `OrderCreated(O-02)` | Next order |
| 3 | `OrderShipped(O-01)` | Handed off to carrier |
| 4 | `OrderCancelled(O-02)` | Order cancelled |

An order reporting consumer can read from offset 0 to rebuild metrics. A real-time alerting consumer might only read newly arriving data. Both can read the same stream without requiring messages to disappear right after being read.

> **Modeling note:** An offset is a **position within a stream**, not a business identifier like `orderId`. *Message* offsets are not guaranteed to be contiguous `0, 1, 2, 3` in every situation: a stream also contains internal entries such as checkpoint tracking records. Therefore, do not use `offset + 1` to infer the actual message count or `offset % N` to trigger logic every N messages.

### 1.1. Offset, Start Position, and Checkpoint Are Three Related but Distinct Concepts

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Message offset** | Where does this message sit in the stream? | `context.offset() == 320` |
| **Start reading position** | Where should this subscription begin reading? | `OffsetSpecification.first()` |
| **Stored checkpoint** | How far has the application recorded its progress? | Consumer `billing-v1` stored offset 320 |

Setting `first()` does not automatically mean a checkpoint will be saved. Conversely, saving a checkpoint does not mean the stream will delete earlier messages. The stream's retention policy determines how long or how much data is kept.

### 1.2. Streams Are Transported in Chunks

RabbitMQ groups messages into **chunks** for storage and delivery. Suppose at a given moment there are two chunks:

```text
Chunk A                          Chunk B
┌─────┬─────┬─────┬─────┬─────┐  ┌─────┬─────┬─────┐
│  0  │  1  │  2  │  3  │  4  │  │  5  │  6  │  7  │
└─────┴─────┴─────┴─────┴─────┘  └─────┴─────┴─────┘
  ↑                 ↑              ↑                 ↑
first            offset(3)        last              next
```

This diagram is **illustrative** and does not assume real offsets are always contiguous. Key takeaway: `last` selects the **last chunk**, so it can return multiple already-existing messages; `next` waits for messages written after the consumer subscribes. Confusing these two modes can easily cause a real-time monitor to unexpectedly replay old data.

## 2. Ways to Choose the Starting Position

### 2.1. Quick Selection Table

| Option | How It Reads | Suitable Use Cases | What to Watch Out For |
| --- | --- | --- | --- |
| `first` | From the **earliest still-retained offset** | Rebuilding read models, initial data load, inspecting history | Retention may have already deleted the beginning |
| `last` | From the **last existing chunk** | Wanting a slice of recent data and continuing live | May re-read multiple older messages in that chunk |
| `next` | Only from messages **written after subscribing** | Dashboards, new subscribers only interested in the future | Does not read existing backlog |
| Numeric offset, e.g., `5000` | From the specified position | Resuming from a checkpoint, positional replay | Not a message count; must account for retention |
| Timestamp | From the chunk matching when the broker received the message | Post-incident replay from a specific hour, time-based backfill | Approximate at chunk boundaries; may receive messages earlier than the timestamp |
| Interval, e.g., `"1h"` | From a relative time window before now | Reading only data from roughly the past hour | Used with the AMQP 0-9-1 `x-stream-offset` argument; there is **no** `interval()` factory in `OffsetSpecification` in the Java Stream Client |

With the **RabbitMQ Stream Java Client**, a consumer without an explicit offset defaults to `next`. With **AMQP 0-9-1**, omitting `x-stream-offset` also starts at `next`. However, if you use a **named consumer that has previously stored an offset**, the broker-stored checkpoint can take precedence over the offset specified when creating the consumer; see Section 4.

### 2.2. `first`: Re-reading All Retained Data

`first` is suitable when a newly deployed service needs to build its state from history. For example, a revenue reporting service reads all `OrderPaid` events to compute daily revenue.

- If the stream has not been trimmed by retention/truncation, the beginning typically starts at offset 0.
- If old segments have expired, `first` starts from the **earliest still-retained record** and cannot recover deleted data.
- Long replays can generate heavy read I/O, CPU, and network load; plan resources and monitor consumer lag accordingly.

### 2.3. `last`: Reading the Last Chunk, Not "Just One Message"

`last` is sometimes misunderstood as "only the final message." In reality, the starting point is the **last written chunk**. If that chunk contains 500 messages, the consumer may receive all messages in that chunk before continuing with newly arrived data.

Useful scenario: a monitoring UI wants to show a snapshot very close to the present before switching to the live feed. If the business requirement is to **receive no old messages at all**, use `next`.

### 2.4. `next`: Following Only Messages That Appear From Now On

`next` is the straightforward choice for a new consumer that only cares about events occurring after subscription time. If the stream already holds 2 million messages before the consumer connects, a `next` consumer does not have to read through those 2 million messages.

A `next` consumer may temporarily **print nothing** if no producer is writing new events. That is normal behavior, not evidence that the consumer is broken.

Key decision point: if a business consumer must process **every** order, starting it with `next` on its first run can skip orders created before it started. Skipping backlog must be an intentional decision.

### 2.5. Numeric Offset: Reading From a Known Position

`OffsetSpecification.offset(5000)` requests starting at offset 5000 in *that stream*. A typical case is when processing progress is stored in a database and, on restart, you pick the corresponding position.

Two common usage patterns:

1. **Intentional replay:** specify the offset of the message to reprocess; accept the possibility of duplicate processing.
2. **Resume after checkpoint:** if an external store holds the "last successfully processed offset" `k`, you can request from `k + 1` to skip already-completed messages. Understand the checkpoint contract carefully so you do not add 1 twice or confuse it with server-side tracking.

The value `k + 1` is a **valid starting position**, even if no message exists at that exact number due to offset gaps.

If the numeric offset falls outside the retained range, the broker may clamp it to the start or end of the available segment. However, do not rely on this adjustment as a substitute for retention checks: **no offset setting can read expired messages**.

### 2.6. Timestamp: Reading Around Broker Ingestion Time

The timestamp used in an offset specification is compared against **when the message reached the broker / was written to the stream**, not a business JSON field like `createdAt`. RabbitMQ locates the appropriate chunk by timestamp; because a chunk shares timestamp metadata, a consumer may receive some messages older than the requested time.

For example, suppose you need to replay orders from 09:00:

```text
08:59:58   08:59:59   09:00:00   09:00:01   09:00:02
   |---------- chunk X ---------|------ chunk Y -----|
                     ^
           Requested start 09:00
```

The consumer may start at chunk X and read messages from 08:59:58 as well. If the business rule strictly requires `eventTime >= 09:00`, you must **filter further by the business timestamp in the application** (while also accounting for late-arriving events and clock skew).

In the **Java Stream Client**, `OffsetSpecification.timestamp(long)` takes Unix time in **milliseconds**. In **AMQP 0-9-1**, you can pass a `java.util.Date` in `x-stream-offset`; the POSIX timestamp representation on the wire has one-second precision. Do not mix up epoch **seconds** and **milliseconds** when switching between APIs.

## 3. Practice with the RabbitMQ Stream Java Client

The following example assumes RabbitMQ has the stream protocol enabled, a stream named `orders-stream` exists, and the application includes a `com.rabbitmq:stream-client` dependency compatible with the broker. The default stream protocol port is typically **5552** (different from AMQP 0-9-1 port 5672).

### 3.1. Setting the Position When Creating a Consumer

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;

import java.time.Duration;
import java.time.Instant;

// Stream "orders-stream" has already been created.
Environment environment = Environment.builder()
    .host("localhost")
    .port(5552)
    .build();

// Swap one of the following lines to try different start modes.
OffsetSpecification startAt = OffsetSpecification.first();
// OffsetSpecification startAt = OffsetSpecification.last();
// OffsetSpecification startAt = OffsetSpecification.next();
// OffsetSpecification startAt = OffsetSpecification.offset(5000L);
// OffsetSpecification startAt = OffsetSpecification.timestamp(
//     Instant.now().minus(Duration.ofHours(1)).toEpochMilli());

Consumer consumer = environment.consumerBuilder()
    .stream("orders-stream")
    .offset(startAt)
    .messageHandler((context, message) -> {
        long position = context.offset();
        byte[] body = message.getBodyAsBinary();
        System.out.printf("received offset=%d bytes=%d%n", position, body.length);
        // Perform synchronous business processing here.
    })
    .build();

// Keep the process alive so the callback continues receiving messages.
// On application shutdown: consumer.close(); environment.close();
```

Explanation:

1. `environment.consumerBuilder()` configures a **stream protocol** consumer.
2. `.stream("orders-stream")` specifies the log to read.
3. `.offset(startAt)` specifies the starting point **at subscription time**, for a new consumer with no prior checkpoint.
4. `context.offset()` provides the actual offset of the message passed into the callback; use this value for logging, auditing, or checkpointing.
5. The consumer remains active and processes messages in the callback; close both `consumer` and `environment` during application shutdown.

**Try it out:** run first with `first` to see existing data; switch to `next`, restart, and observe the consumer waiting; publish a new message and verify the callback starts firing. Then try `last` to verify that output can include multiple messages from the last chunk.

### 3.2. Replaying From One Hour Ago

```java
long oneHourAgoMillis = Instant.now()
    .minus(Duration.ofHours(1))
    .toEpochMilli();

Consumer replay = environment.consumerBuilder()
    .stream("orders-stream")
    .offset(OffsetSpecification.timestamp(oneHourAgoMillis))
    .messageHandler((context, message) -> {
        // May receive messages from a chunk written before the 1-hour mark.
        // If exact filtering is required, check eventTime in the payload.
        processReplay(message); // business method implemented by your app
    })
    .build();
```

This serves as a starting point for reading relatively recent data by time, **not a guarantee of exact per-message timestamp filtering**. If running scheduled replays, fix a deterministic timestamp per batch instead of repeatedly using `Instant.now()`, keeping results reproducible and auditable.

## 4. On Restart: How Do Specified Offsets and Checkpoints Interact?

What matters in production is not only *where to start the very first time*, but also *where to resume after an application crash, redeployment, or connection loss*.

RabbitMQ Stream supports **server-side offset tracking**: the broker stores the offset saved by a consumer. With the Java Stream Client, the application must assign a **consumer name** via `.name(...)` to use this feature.

### 4.1. Automatic Tracking

```java
Consumer billingConsumer = environment.consumerBuilder()
    .stream("orders-stream")
    .name("billing-processor-v1")
    .offset(OffsetSpecification.first()) // initial position when no checkpoint exists
    .autoTrackingStrategy()
        .messageCountBeforeStorage(5_000)
        .flushInterval(Duration.ofSeconds(5))
    .builder()
    .messageHandler((context, message) -> {
        applyBillingRule(message); // finish processing before callback returns
    })
    .build();
```

In this example, the client periodically saves progress based on message count or time. When consumer `billing-processor-v1` reconnects, **the offset already stored on the broker (if present) takes precedence over the initial `first()` setting**. That prevents the application from re-scanning the entire stream on every deployment.

The client also enables tracking automatically when `.name(...)` is set without configuring a strategy; the Java Stream Client defaults are roughly every **10,000 messages** and a flush check interval of roughly **5 seconds**. These numbers are client defaults and may vary by version or configuration.

### 4.2. Manual Tracking

When you want explicit control over when checkpoints are written, use manual tracking:

```java
import java.util.concurrent.atomic.AtomicLong;

AtomicLong processedCount = new AtomicLong();

Consumer batchConsumer = environment.consumerBuilder()
    .stream("orders-stream")
    .name("billing-manual-v1")
    .offset(OffsetSpecification.first())
    .manualTrackingStrategy()
    .builder()
    .messageHandler((context, message) -> {
        applyBillingRule(message); // must succeed before recording checkpoint

        // Count actual messages processed; do not use modulo on offset.
        if (processedCount.incrementAndGet() % 1_000 == 0) {
            context.storeOffset();
        }
    })
    .build();
```

`context.storeOffset()` requests storing the current message's offset. This is a simple example for a sequential handler. With asynchronous or multi-threaded processing, **do not** store a checkpoint past incomplete messages: track completion order and only commit up to the contiguous completed frontier. Also handle checkpointing on graceful shutdown and failures on the final store.

Avoid storing an offset after *every* message in high-throughput systems: offset-tracking entries are themselves written to the stream, increasing storage overhead. Conversely, storing too infrequently increases the number of messages that may be reprocessed after a crash.

### 4.3. Failure Scenario and Consequences

Suppose:

- The most recent stored checkpoint is offset 1000.
- The application successfully processes messages up to offset 1070.
- The process crashes **before saving a new checkpoint**.
- On restart, it resumes from the broker-side checkpoint.

Messages roughly from 1000 to 1070 **may be redelivered**, depending on the resume mechanics. This is why services must be designed to be **idempotent**: for instance, recording a unique event ID in a `processed_event` table using a unique constraint or upsert, and updating balances or orders only when the event has not yet been applied.

A checkpoint is a progress marker, **not an atomic transaction tied to the business database**. If you store the checkpoint before the DB write succeeds, you risk skipping unfinished work. If the DB write succeeds before the checkpoint is stored, you risk duplicate processing. Error handling, idempotency, and progress observability must be designed together.

### 4.4. Want to Replay From `first` but the Consumer Keeps Resuming Mid-Stream?

A common cause is that the consumer uses the **same name** that already stored a checkpoint. In that case, the stored offset can override the `first` setting specified when creating the consumer.

For an independent replay job, assign a **separate consumer name** (such as `rebuild-report-2026-11`) or run a consumer without server-side tracking if only doing a test read. Do not casually delete the checkpoint of a production consumer. Uniqueness of consumer names is not strictly enforced by the broker; running two consumers with the same name on the same stream can interleave checkpoints unpredictably.

## 5. Reading via AMQP 0-9-1 and Spring AMQP

RabbitMQ also allows reading a stream through the **AMQP 0-9-1** interface in addition to the stream protocol. In that case, choose the starting position via the consumer argument `x-stream-offset`. With the Java AMQP client, for example:

```java
// Assume "channel" is an open com.rabbitmq.client.Channel
// and "orders-stream" is a previously declared stream-type queue.
channel.basicQos(100); // AMQP 0-9-1 stream consumers require QoS/prefetch

channel.basicConsume(
    "orders-stream",
    false, // manual acknowledgement in AMQP 0-9-1
    java.util.Map.of("x-stream-offset", "first"),
    (consumerTag, delivery) -> {
        // Perform processing and implement an appropriate error branch in the app.
        processOrderBytes(delivery.getBody());
        channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
    },
    consumerTag -> { }
);
```

`x-stream-offset` supports `"first"`, `"last"`, `"next"`, a numeric offset, a timestamp, and relative intervals such as `"1h"`. A numeric offset example is `Map.of("x-stream-offset", 5000L)`; a timestamp example is `Map.of("x-stream-offset", new java.util.Date(...))`. With Spring AMQP, the corresponding idea is configuring consumer arguments for the stream queue on the appropriate listener; the exact configuration API depends on the Spring AMQP version and listener type.

Distinguish the two interfaces to avoid mistakes:

| Aspect | Stream Java Client (stream protocol port) | AMQP 0-9-1 / Spring AMQP using a stream queue |
| --- | --- | --- |
| Setting start position | `.offset(OffsetSpecification.*)` | Consumer argument `x-stream-offset` |
| Completing processing | Consumer offset/progress tracking | `basicAck` for AMQP delivery |
| Built-in offset tracking | Named consumer, auto/manual tracking | Does not use the same native client tracking API |
| `last` | Starts from the last chunk | Starts from the last chunk |
| `next` | Waits for new messages | Waits for new messages |

**Do not confuse an AMQP `deliveryTag` with a stream offset.** `basicAck` is an AMQP channel operation to acknowledge delivery; it does not turn a stream into a queue that deletes messages on ack. The stream still obeys its retention policy.

## 6. Choosing Offsets for Real-World Use Cases

| Use Case | Recommended Position | How to Control It |
| --- | --- | --- |
| Newly deployed analytics service needing historical data | `first` | Verify retention is long enough, stay idempotent on replay |
| Dashboard showing only changes after the user opens the page | `next` | Accept skipping older data, log subscription time |
| Screen needing recent context plus live updates | `last` | Accept receiving the last chunk again, filter if needed |
| Recovering a billing service from its checkpoint | Stored checkpoint of a **named consumer** | Commit only after work succeeds; deduplicate |
| Fixing a reporting logic bug from a specific hour | `timestamp(t)` | Use a fixed timestamp and filter by business timestamp in the app |
| Selectively rerunning from a known point | `offset(k)` | Record stream, offset, logic version, and data range |
| Reading roughly the last hour via AMQP 0-9-1 | `x-stream-offset = "1h"` | Treat as a relative interval, check retention |

### 6.1. An Auditable Recovery Procedure

Suppose an inventory calculation system discovers a processing bug between 09:00 and 10:00:

1. Identify the **stream/partition**, failure window, retention policy, and list of affected services.
2. Create a dedicated replay job with a dedicated consumer name and a timestamp offset starting *slightly earlier* than 09:00 to avoid missing messages at chunk boundaries.
3. In code, filter by business conditions, event version, and the target time window; do not rely on the broker timestamp as the sole business time source.
4. Use upserts or event IDs to avoid applying inventory updates twice.
5. Monitor read rate, errors, applied event count, and when the job catches up; store a separate checkpoint if the job is long-running.
6. Reconcile results against source data, then shut down the replay job. Do not alter the production consumer's offset without a clear operational plan.

### 6.2. When a Consumer Does Not Read as Expected

| Symptom | Likely Cause to Check | Resolution |
| --- | --- | --- |
| Consumer sits idle even though the stream has data | Using `next` with no new messages | Publish a new message to test, or choose `first` if backlog is needed |
| Set `first` yet still starts mid-stream | Named consumer with a broker-stored checkpoint | Use a separate name for replay or check tracking config |
| Ran `last` and saw many old messages | `last` means **last chunk** | Use `next` if you only want messages published after subscribing |
| Set timestamp 09:00 but saw 08:59 | Timestamp lookup resolves by chunk | Filter further by business timestamp in the consumer |
| Reading `first` no longer shows old records | Retention deleted older segments | Check retention policy, add external storage/backup |
| Duplicate messages after restart | Delayed checkpoint or DB committed before checkpoint | Implement idempotency and monitor checkpoint lag |
| Counting messages via offset difference gives wrong numbers | Message offsets may be non-contiguous | Count actual messages received/processed |

## 7. Operational Limits to Remember

### Retention and Replayability

A stream retains messages according to size and/or time policies. Replays using `first`, `offset(k)`, and `timestamp(t)` can only access **still-existing** data. If your organization needs to rebuild 90 days of history while the stream retains only 7 days, you must add long-term storage or adjust retention **before** a replay is needed. Setting an earlier offset cannot bring back deleted segments.

### Checkpoints and Successfully Completed Work

To reduce risk, record checkpoints after the corresponding business operation completes. With async handlers, do not let the library assume that *callback return* means *all background work is done*. Manage completion tracking, flow control, and in-order commits explicitly.

### Super Streams

A super stream consists of multiple sub-streams/partitions. **An offset is meaningful only within each partition**; there is no single global offset covering all partitions. If storing checkpoints externally, the checkpoint key should include at least **consumer identity + stream/partition**; when replaying, choose a starting position per partition. Native client callbacks expose the stream name so you do not mix offsets across partitions.

### Replay and Operational Cost

Replaying large volumes consumes disk I/O, network bandwidth, and CPU, and can increase latency for other consumers. Rate-limit replays, monitor backlog/lag and successful processing counts, and isolate replay consumers from live traffic consumers.

## 8. Knowledge-Check Scenarios

**Scenario A:** A stream already holds 10,000 messages and no producer publishes anything for the next 30 seconds. What will a new consumer configured with `next` receive? **No historical messages**, and it will wait for new ones. If switched to `last`, it may re-read messages from the last chunk.

**Scenario B:** Consumer `invoice-v1` has a stored checkpoint at offset 800. You change the code from `next` to `first` while keeping `.name("invoice-v1")`. What happens? **The stored checkpoint can take precedence**; to reprocess history independently, use a replay consumer with a different identity.

**Scenario C:** A consumer checkpoints every 1,000 messages, has processed up to offset 5,900, and its latest checkpoint is 5,200. The app crashes. What is the expected outcome? Upon resuming from the checkpoint, **some already-processed messages may be redelivered**. Idempotent design is essential.

**Scenario D:** Replaying from 14:00 by timestamp delivers a message with `eventTime = 13:59:59`. Is this definitely a broker bug? **No.** Chunk-based lookup can start earlier than the requested timestamp; also check the difference between broker arrival time and business event time.

## Key Takeaways

- `first` = start of **currently retained data**; `last` = **last chunk**; `next` = **new messages after subscription**.
- `offset(k)` identifies a position within **one stream**, not a message count, and offsets are not guaranteed to be contiguous.
- `timestamp(t)` selects approximately by **when the broker wrote/received the message**, not by each message's exact business timestamp.
- A **named** consumer can resume from its stored checkpoint, so changing the initial offset specification may not trigger a replay as expected.
- Checkpointing helps resume progress, but does not replace idempotency, business transactions, or adequate retention.

## References

- [RabbitMQ — Streams and Superstreams: Consuming, Offsets, and Retention](https://www.rabbitmq.com/docs/streams).
- [RabbitMQ Stream Java Client — Specifying an Offset, Tracking the Offset for a Consumer](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/).
- [RabbitMQ Stream Java Client — `OffsetSpecification` API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/OffsetSpecification.html).

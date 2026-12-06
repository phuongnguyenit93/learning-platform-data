# Stream Publisher Deduplication and Guarantee Boundaries

## Learning Objectives

After this lesson, you will be able to:

- Explain why a message already persisted by a RabbitMQ Stream can still be resent by an application when a publisher confirm is lost.
- Accurately describe how the broker uses **producer name** and **publishing ID** to filter duplicate publishes.
- Design ordered producer recovery using stable identities and a replayable data source.
- Distinguish stream-side deduplication guarantees from **at-least-once**, **exactly-once**, consumer idempotency, and cross-system transactions.
- Identify configurations or usage patterns where deduplication no longer guarantees the intended outcome.

## 1. Why Does a Stream Need Publisher Deduplication?

In asynchronous messaging systems with RabbitMQ, a producer can send an event such as `OrderCreated` to the `orders` stream and wait for a **publisher confirm**. The confirm indicates that the broker accepted/stored the message, yet the network connection can fail after the broker writes the data and before the application receives the confirm.

For example:

1. The producer sends `OrderCreated(orderId=123)`.
2. RabbitMQ Stream persists the event successfully.
3. The connection drops, so the confirm never reaches the producer.
4. Not knowing whether step 2 succeeded, the producer resends the event.
5. Without deduplication, the stream can store both copies.

This is a case of an **uncertain publish outcome**, not merely a network error. Skipping retries risks losing messages; retrying without recognizing the prior attempt risks creating duplicates. RabbitMQ Stream publisher deduplication addresses repeating the **same logical publish** when the application keeps identity and order stable.

```mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant S as RabbitMQ Stream
    P->>S: Publish (producer=orders-writer, id=42)
    S->>S: Store message; highest ID = 42
    Note over P,S: Connection drops before confirm reaches P
    P->>S: Reconnect; resend id=42
    S->>S: 42 <= highest ID: filter duplicate publish
    S-->>P: Publisher confirm (success)
```

**Key point:** receiving a confirm after a resend **does not mean** the broker just appended a new message. The broker still sends a confirm for the filtered message so the producer can stop retrying.

## 2. The Two Identifiers Behind Deduplication

RabbitMQ Stream uses the pair **(stream, producer name)** to maintain state and compares the **publishing ID** of messages sent by that producer.

| Component | Role | Crucial Rule |
| --- | --- | --- |
| `stream` | Scope of deduplication state | Two different streams do not share the same ID threshold. |
| `producer name` | Logical identity of the publishing source on a stream | Must remain stable across restarts, and only **one active producer** may use that name on the stream at a time. |
| `publishing ID` | Sequence number of the logical publish | Must **strictly increase in send order**; gaps are allowed, and it does not have to start at 0. |
| `highest publishing ID` | Highest ID the broker has recorded for the `(stream, producer name)` pair | The broker compares against this watermark rather than storing a list of every past ID. |

According to the behavior described in RabbitMQ documentation:

```text
On receiving publish(stream, producerName, publishingId):
  limit = highestId(stream, producerName)

  if publishingId <= limit:
      do not append the message
      still send publisher confirm
  else:
      append the message to the stream
      update highestId = publishingId
      send publisher confirm
```

This is a conceptual model; persistence, wire framing, and error handling are handled by RabbitMQ. Storing only the highest ID explains both how deduplication works and the feature's most important limitation.

### Example of the ID Threshold

Suppose the broker has recorded `highest ID = 10` for producer `orders-writer` on stream `orders`:

| Send Attempt | Publishing ID | Broker Action | Watermark After Handling |
| --- | ---: | --- | ---: |
| Send next message | 11 | Append and confirm | 11 |
| Retry message 11 | 11 | Filter, still confirm | 11 |
| Send ID 14 (skipping 12, 13) | 14 | Append and confirm | 14 |
| Send ID 12 **for the first time** | 12 | **Filtered even though content was never stored** | 14 |
| Send ID 15 | 15 | Append and confirm | 15 |

The gap `11 → 14` is **valid under the increasing-ID rule**, yet RabbitMQ **does not check** whether 12 and 13 were ever stored. If the application sends 14 before 12, the data for 12 can be permanently lost from the stream while the producer still receives a confirm. Therefore, **actual publishing order must match publishing ID order**.

Similarly, if you resend ID 11 with a completely different payload, the broker still filters by ID; deduplication **does not compare message content**, does not compare order IDs, and does not use AMQP's `messageId` as a deduplication key.

## 3. Enabling and Using Deduplication with the RabbitMQ Stream Java Client

In the RabbitMQ Stream Java Client, setting `name(...)` when building a producer enables deduplication for that producer. The library can assign increasing IDs automatically; when recovering from a durable source, the application can set IDs explicitly with `publishingId(...)`.

The example below uses a fixed list of events to demonstrate restart capability. A real application reads events from an outbox table, file, or another ordered replayable source. Assume `environment` is an already-connected `com.rabbitmq.stream.Environment` and stream `orders-stream` has already been created:

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.Producer;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class DeduplicatingPublisher {
    public static void publish(Environment environment) throws Exception {
        // Same data, same order when the application restarts.
        List<String> events = List.of(
            "OrderCreated:101",
            "OrderCreated:102",
            "OrderCreated:103"
        );

        try (Producer producer = environment.producerBuilder()
                .stream("orders-stream")
                .name("orders-writer-v1")
                .subEntrySize(1)
                .confirmTimeout(Duration.ZERO)
                .build()) {

            // This pattern deliberately starts IDs at 1 to avoid ambiguity at ID 0.
            long nextId = Math.max(1L, producer.getLastPublishingId() + 1L);

            for (long id = nextId; id <= events.size(); id++) {
                Message message = producer.messageBuilder()
                    .publishingId(id)
                    .addData(events.get((int) id - 1)
                        .getBytes(StandardCharsets.UTF_8))
                    .build();

                CompletableFuture<Boolean> confirmation =
                    new CompletableFuture<>();
                producer.send(message, status ->
                    confirmation.complete(status.isConfirmed()));

                // Wait for the result before moving to the next ID.
                if (!confirmation.get(30, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Publish failed at ID " + id);
                }
            }
        }
    }
}
```

Meaning of the key parts:

- `name("orders-writer-v1")` preserves the logical identity across restarts; do not generate a random name on each run.
- `publishingId(id)` ties the publish to the event's position in a replayable source. **Do not mix** client-assigned IDs with manually specified IDs on the same producer.
- `getLastPublishingId()` queries the watermark recorded for the named producer to determine where to resume. With **1-based** numbering, `0` is a safe starting state to begin from ID 1.
- `subEntrySize(1)` avoids sub-entry batching mode, because sub-entry batching does not guarantee per-message deduplication as shown in this example.
- `confirmTimeout(Duration.ZERO)` disables the library's background confirm-timeout check, fitting a persistent retry model. The 30-second limit on `confirmation.get(...)` in the example is only to keep the demo from waiting forever; **a timeout does not prove the message was not stored**.
- Waiting for confirmation one message at a time keeps ordering simple in this exercise. High-throughput systems can send multiple unconfirmed messages sequentially, provided failures and retries are managed so lower IDs are never bypassed and dropped.

> **Note on the example:** The sample code throws on a negative confirm or timeout. A production system needs a restart/re-read mechanism from a durable source and must retry sending with the **exact old ID** for unconfirmed events; a timeout must never be treated as a reason to assign a new ID to the same event. Nor should source data be deleted before the publish outcome is known to be safe.

### When Letting the Client Assign IDs Automatically

If you only need duplicate protection across retries within a single producer's lifetime/recovery, you can name the producer without manually calling `publishingId(...)`. However, if the entire process restarts, the application must still ensure it **reproduces the exact same messages and order** if it wants to continue a lossless stream. When backed by an outbox or event log file, tying the ID to a durable sequence is easier to reason about and test.

## 4. Recovering After Failure: Choosing Where to Resume

Suppose an application stores events in an outbox with an increasing `sequence` and has only one writer for the stream:

1. Create the producer with the **exact same name** as the previous run.
2. Call `producer.getLastPublishingId()` to retrieve the highest ID recorded by the broker.
3. Query the next events from the durable source where `sequence > lastPublishingId`, reading in ascending order.
4. Send with `publishingId = sequence` and handle the confirm. If the outcome is uncertain, retry the same message/same ID, or restart and re-query the broker watermark.
5. Never skip over a failing lower-sequence event to publish a higher-sequence event.

If the app sends ID 42, the broker persists it, and the confirm is lost, after restart `lastPublishingId` returns 42; the app can start at 43. If it needs to resend 42 to resolve an uncertain state, the broker filters 42 and confirms it. If the broker never stored 42, the watermark remains 41 and the app must resend 42 from the durable source.

**Foundational requirement:** `sequence` must correspond to **a single logical event**, the source must still be able to re-read unconfirmed events, and the source must never reorder or alter content for an already-used ID. If you use an auto-increment database primary key as the ID, but a query filters for "ready" rows and causes a larger ID to be sent before a smaller ID that is still pending, deduplication can silently drop the smaller record. Strict publishing order must be enforced, even when multiple concurrent transactions insert into the outbox.

## 5. Guarantee Boundaries: What Deduplication Prevents and What It Does Not Solve

| Aspect | What RabbitMQ Stream Deduplication Provides | Limits You Must Handle Yourself |
| --- | --- | --- |
| Retry after lost confirm | With the same producer name and publishing ID, an already-stored message is not appended again. | Retries must preserve the exact ID and logical payload; a lost confirm still leaves an uncertain state. |
| Send ordering | Strictly increasing IDs allow the broker to recognize previously stored publishes. | The broker does not check for missing intermediate IDs; sending a higher ID early can drop a lower ID. |
| Scope | Watermarks are tracked per **producer name on each stream**. | A different producer name or different stream has its own watermark; running two producers with the same name concurrently is a misuse. |
| Recovery durability | Producers can query the broker watermark and resume from a replayable source. | The source must be durable; stream data safety and availability configurations still matter. |
| Consumers | The stream avoids appending duplicates during well-behaved publisher retries. | Consumers can re-read the same offset after restart; DB/HTTP side effects can still repeat. |
| Related systems | Can serve as one building block in an effectively-once pipeline. | **Does not create an exactly-once transaction across RabbitMQ, databases, and external services.** |

Deduplication here is **publisher-side stream deduplication**, not a global filter for identical messages across all of RabbitMQ. Nor is it a quorum queue or dead-letter exchange mechanism, and it does not replace consumer acknowledgements, publisher confirms, or error-handling strategies.

### At-Least-Once, Deduplication, and Effectively-Once

- **At-least-once**: the application keeps resending unconfirmed messages to prevent loss. The trade-off is multiple send attempts.
- **Stream deduplication**: the broker filters retries already recorded under `producer name + publishing ID`; within the feature's preconditions, a logical event is appended only once.
- **Effectively-once in a read-process-write pipeline**: if each processing step from a source stream emits **one** result to a target stream, uses the source offset as the publishing ID, sends in order, and has a single named publisher, progress state can stay synchronized with what was written to the target stream. After a crash, processing code may rerun, yet results on the target stream are not duplicated in this pattern.
- **System-wide exactly-once**: requires analyzing all other side effects. If a handler both writes to a target stream and calls a payment-charge API, RabbitMQ cannot guarantee that API is called only once. Use idempotency keys, unique constraints, transaction/outbox/inbox patterns, or appropriate business mechanisms.

In particular, **a publishing ID is not the new message's offset in the target stream**. The ID serves producer deduplication and does not automatically become part of the payload consumers read. If consumers need a business ID, explicitly put it in `messageId` or message application properties.

## 6. Scenarios That Break Expectations

**Two instances sharing one producer name.** Instance A sends ID 100 while instance B is about to send ID 98. Once 100 is stored first, 98 gets filtered. A producer name must have a **single active owner**; during failover, ensure the old instance stops publishing before the new instance takes over.

**Multiple threads publishing out of order.** Even if IDs are generated sequentially, message 8 arriving at the broker before message 7 causes 7 to be filtered. With the Java Stream Client and publisher deduplication, the documentation recommends a single publishing thread per named producer.

**Changing the producer name after restart.** `orders-writer-v2` does not inherit `orders-writer-v1`'s watermark. Replaying older events under a new name causes the broker to append duplicates.

**Reusing an ID for a different event.** If ID 20 previously represented `OrderCreated:101`, after a restart ID 20 cannot be reused for `OrderCreated:999`. The broker only inspects the ID, so the new event can be filtered out.

**Enabling sub-entry batching and assuming per-message deduplication.** The Stream Java Client notes that deduplication is **not guaranteed** when `subEntrySize > 1`. Distinguish sub-entry batching from frame batching multiple messages into one publishing frame: normal frame batching can still be used with `subEntrySize(1)`.

**Changing stream lifecycle.** Publisher state is tied to a specific stream. Do not assume deleting and recreating a stream preserves deduplication history; you need a proper data recovery and identity plan when recreating streams.

**Confusing publisher confirm with business completion.** A confirm applies only to the publish phase into RabbitMQ. It does not prove a consumer has finished running or that data was written to the destination system.

### When the Destination Is a Super Stream

A super stream consists of multiple partitions, which are individual streams. Deduplication state is fundamentally managed per partition/stream and producer name. The Java Stream Client provides named producer support for super streams, yet recovery logic and resume points must account for **how IDs are distributed across partitions**; do not assume `getLastPublishingId()` on a super stream equals a single-stream watermark. Design and test against the exact documentation for the client version you use.

## 7. Verification Lab

**Preparation:** RabbitMQ with the stream protocol/plugin enabled, a test stream `orders-stream`, and a Java Stream Client application. Use a producer named `lab-orders` with explicit IDs; observe data from a consumer starting at the beginning of the stream.

1. **Normal case:** send IDs 1, 2, 3 in order with distinct payloads. Verify the consumer reads all three messages.
2. **Resend case:** resend ID 2 with new content `second-attempt`. Verify the producer receives a confirm, yet the consumer does **not** see a new message appended.
3. **Simulated lost-confirm case:** after sending ID 4, simulate the app failing to record the confirm; recreate the producer with the same name and resend ID 4. Expect the broker to filter the duplicate. This simulates an "uncertain" state; never rely on killing a connection at a random moment to assert a message was stored.
4. **Out-of-order case (lab only):** send ID 10, then send ID 9 for the first time. Expect ID 9 to be filtered even though no message with ID 9 ever existed before.
5. **Renamed-producer case:** replay an already-used ID using a producer with a different name. Observe that it can become a new message in the same stream because watermarks per producer name are independent.
6. **Restart case:** create a producer with a fixed name, call `getLastPublishingId()`, compare with the highest stored ID, and resume from a replayable source.

Record the **actual number of messages appearing in the stream**, the attempted IDs, and confirm outcomes; looking only at confirm callbacks will not distinguish a new append from a broker-filtered duplicate. Use a dedicated lab stream so business data is not corrupted.

## 8. Implementation Checklist

- [ ] Each `(stream, producer name)` pair has at most one active producer publishing at any time.
- [ ] Producer names stay stable across restarts and are not reused for a different logical event sequence.
- [ ] Publishing IDs strictly increase **in broker arrival order**, and each ID maps to one fixed logical event.
- [ ] The event source remains readable after a crash; every retry reuses the original ID.
- [ ] Never skip over a failing message to publish a higher ID, unless it is an intentional gap and no lower ID will ever need to be published.
- [ ] Handle publisher confirms, negative confirms, disconnects, and timeouts as uncertain outcomes; protect the outbox until confirmed safe.
- [ ] If per-message deduplication is required, keep `subEntrySize(1)` and test any batching optimizations.
- [ ] Consumers and all external operations still have their own idempotency mechanisms.
- [ ] Test restarts, ownership handoffs, duplicate ID resends, and out-of-order sends before going to production.

## Self-Check Questions

1. Why does the broker still send a confirm when it receives an already-recorded publishing ID?
2. Why is the sequence `1, 2, 5` accepted, yet sending `3` after `5` can lose data?
3. What happens if an application changes its producer name after restarting and replays the entire outbox?
4. A consumer writes to a database and calls an external API; does publisher deduplication guarantee the API is called only once? Why or why not?
5. Why do you need **a replayable data source**, **publisher confirms**, **stable identities**, and **send ordering** all at the same time?

## References

- [RabbitMQ — Streams and Super Streams: Deduplication of Published Messages](https://www.rabbitmq.com/docs/streams#deduplication-of-published-messages)
- [RabbitMQ Stream Java Client — Message Deduplication](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/#message-deduplication)
- [RabbitMQ — Effectively-Once Stream Processing](https://www.rabbitmq.com/docs/stream-effectively-once-processing)
- [RabbitMQ Blog — Message Deduplication with RabbitMQ Streams](https://www.rabbitmq.com/blog/2021/07/28/rabbitmq-streams-message-deduplication)

# Batch Confirm Waiting and Handling Partial Batch Failure in RabbitMQ

## 1. Lesson Objectives and Real-World Problem

In RabbitMQ's **Publisher Confirms** chapter, we examine a very common scenario: **Order Service** needs to emit 1,000 `orders.created` events from its database to RabbitMQ. If it calls `basic.publish` and waits for the broker to confirm each message one by one, throughput can be low due to the number of network round-trips. To improve efficiency, the application sends a **batch** of messages first and **waits for publisher confirms once for the entire batch**.

This saves wait time, but raises an important question:

> When a batch of 100 messages fails or times out, are all 100 messages guaranteed to have failed so we can safely resend all of them?

**No.** RabbitMQ publisher confirms operate per **individual publish** and may confirm cumulatively via the `multiple` flag. An application-grouped batch **is not an atomic transaction**. Some messages may have been accepted, some NACKed, and some left unconfirmed due to connection loss or timeout. Resending the whole batch risks creating **duplicate messages**.

This lesson belongs to module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, supporting asynchronous messaging architectures across exchanges, queues, and bindings using Java or Spring AMQP, combined with publisher confirms, consumer acknowledgements, retries/dead-lettering, quorum queues, load limiting, security, and cluster operations.

After this lesson, you can:

1. Explain **publisher confirm ACK/NACK**, sequence numbers, and the `multiple` flag per AMQP channel.
2. Compare **per-message waiting**, **batch waiting**, and **asynchronous confirm handling**.
3. Use `confirmSelect`, `waitForConfirms`, and `waitForConfirmsOrDie` with exact semantics.
4. Distinguish **known NACK**, **timeout**, **channel/connection loss**, and **unroutable message**.
5. Determine **confirmed / rejected / unknown** status at the individual event level.
6. Write a Java client that tracks publish sequences and handles `multiple=true` properly.
7. Use Spring AMQP `CorrelationData` and publisher confirms/returns to obtain per-event outcomes.
8. Combine **outbox, idempotency, and bounded retries** to recover from partial batch failures.
9. Tune batch size, wait timeouts, and in-flight limits based on benchmarks rather than guesswork.

> **Scope:** `basic.publish`, `confirm.select`, `basic.ack`, `basic.nack`, and `basic.return` are explained under **RabbitMQ AMQP 0-9-1**. Do not conflate these APIs with AMQP 1.0 or the RabbitMQ Stream Protocol.

## 2. What Does a Publisher Confirm Actually Confirm?

A publisher sends a message to an **exchange**. Based on the routing key and bindings, the exchange routes it to one or more queues. When the publisher enables **confirm mode** on a channel, the broker returns outcomes asynchronously for publishes on that channel:

- **Publisher confirm ACK:** The broker completed responsibility for processing the publish under RabbitMQ's confirmation semantics and the relevant destination queues.
- **Publisher confirm NACK:** The broker could not confirm successful publish processing in an error condition, typically rarer than ACKs in normal operation.
- **No confirm received yet:** The broker may still be processing, the connection dropped, the client timed out, or the broker processed the confirm but it never reached the publisher.

```mermaid
sequenceDiagram
    participant P as Order Publisher
    participant X as RabbitMQ Exchange
    participant Q as Billing Queue
    participant C as Billing Consumer
    P->>X: basic.publish #1
    X->>Q: Route and enqueue
    Q-->>X: Queue confirms per storage semantics
    X-->>P: Publisher confirm ACK #1
    Q-->>C: basic.deliver
    C->>C: Validate and commit DB
    C->>Q: Consumer basic.ack
```

**Confirm ACK does not mean the consumer has processed the message.** An ACK in confirm mode goes **broker → publisher**, whereas a consumer acknowledgement goes **consumer → broker** and occurs independently.

### 2.1. Confirms and Durability

Message durability also depends on queue type, queue durability, message delivery mode, storage policies, and cluster state:

| Component | Role | Does Not Replace |
| --- | --- | --- |
| Exchange/binding | Routes to queues | Queue existing and having a valid route |
| Durable queue | Recovers queue definition across restarts; queue type defines storage semantics | Persistent message, publisher confirm |
| Persistent message | Requests saving message per persistence semantics | Consumer ACK or business processing |
| Publisher confirm | Tells publisher how far the broker processed the publish | Consumer ACK or business confirmation |
| Consumer ACK | Consumer confirms a delivery was processed | Publisher confirm or idempotency |
| Quorum queue | Replicates messages via quorum when properly configured and operated | Backups, retries, business transactions |

Never state "having a publisher confirm ACK guarantees data can never be lost." Total storage loss, misconfigured topology, routing to an unexpected queue, or resource deletion remain distinct risks.

### 2.2. Confirm ACK Does Not Prove Successful Routing

A message sent to an **existing exchange with no matching binding** can **still receive a publisher confirm ACK**, even when no queue receives it and the message is dropped.

To detect **unroutable** messages, use `mandatory=true` with `basic.return`, or a deliberate alternate exchange/monitoring path. RabbitMQ sends `basic.return` before the publisher confirm for an unroutable mandatory publish; the application must combine both signals before concluding the event reached its target.

**Confirm NACK differs from NO_ROUTE return**:

- Confirm NACK: the broker could not confirm the publish succeeded.
- `basic.return`: the broker processed a mandatory publish but **found no route** (subject to alternate exchange rules).
- Consumer NACK: the consumer rejected a **delivery already in a queue**, not a publish attempt outcome.

## 3. What Batch Confirms Are — and What They Are Not

A **batch** is an **application-defined** group of publishes, such as events with IDs `evt-1001` through `evt-1100`.

```text
Step 1: confirmSelect()
Step 2: publish event 1
Step 3: publish event 2
...
Step 101: publish event 100
Step 102: waitForConfirms(timeout)
Step 103: process batch result
```

**Batching** reduces how often the publisher thread must wait for the broker before sending the next message. It does **not** turn 100 `basic.publish` calls into an "all-or-nothing" operation.

| Statement | True/False | Explanation |
| --- | --- | --- |
| "100 publishes are grouped into one AMQP transaction" | **False** | Publisher confirms are not AMQP transactions |
| "One ACK with `multiple=true` can confirm many publishes" | **True** | Unconfirmed sequences up to the tag are ACKed |
| "Batch wait succeeding means all publishes in the batch were ACKed" | **True, within pending publishes on that channel** | Does not prove consumers finished |
| "Batch wait failing means the entire batch was rejected" | **False** | Some may be ACKed, some NACKed, some unknown |
| "Timeout means the broker definitely did not receive the events" | **False** | Confirms may be delayed/lost after broker processing |
| "We can automatically retry the whole batch with zero duplicates" | **False** | The prior batch may have been partially processed |
| "Unroutable mandatory return is replaced by confirm NACK" | **False** | Return and confirm are two different signals |
| "A batch can target multiple routing keys/queues" | **True** | Confirms attach to publishes, not a single queue |

### 3.1. Do Not Use AMQP Transactions as a Direct Replacement

RabbitMQ supports AMQP transactions (`tx.select`/`tx.commit`), but transaction mode and publisher confirm mode are distinct approaches and cannot be enabled simultaneously on one channel. Nor is an AMQP transaction equivalent to a distributed transaction spanning RabbitMQ and a business database.

To achieve higher throughput with per-event status visibility, **publisher confirms** are usually the better choice. If you need a single source of truth alongside DB transactions, pair them with a **transactional outbox** rather than assuming batch confirms yield exactly-once.

## 4. Three Strategies for Waiting on Publisher Confirms

The RabbitMQ Java client offers three common implementation patterns:

### 4.1. Strategy A — Wait Individually Per Message

```java
channel.confirmSelect();

for (OrderEvent event : events) {
    channel.basicPublish(
        "orders.events",
        "orders.created",
        true,
        properties(event),
        encode(event));
    channel.waitForConfirmsOrDie(5_000);
}
```

**Pros:** Simple to understand; when waiting fails, the scope of investigation is usually the single publish just sent; no complex tracker needed.

**Cons:** The thread waits a round-trip/confirm for every message. With thousands of messages, throughput can remain low even when the broker has ample capacity.

### 4.2. Strategy B — Send `N` Messages Then Wait for the Batch

```java
channel.confirmSelect();

for (OrderEvent event : batch) {
    channel.basicPublish(
        "orders.events",
        "orders.created",
        true,
        properties(event),
        encode(event));
}

channel.waitForConfirmsOrDie(10_000);
```

**Pros:** Leverages publish pipelining; lower wait overhead than per-message, relatively easy to add to existing code.

**Cons:** A successful wait reports all were confirmed, but on NACK/timeout, the synchronous API **does not return a complete list of ACKed vs NACKed events**. If per-event selective retry is required, track sequences via listeners or go asynchronous.

### 4.3. Strategy C — Asynchronous Confirms and Per-Message Tracking

Register two confirm callbacks on the channel:

```java
channel.confirmSelect();

channel.addConfirmListener(
    (sequenceNumber, multiple) -> onAck(sequenceNumber, multiple),
    (sequenceNumber, multiple) -> onNack(sequenceNumber, multiple)
);
```

The application maintains a `sequenceNumber → eventId` map or status objects. It can keep publishing while the broker sends ACKs/NACKs, while capping **in-flight message count** to prevent unbounded memory growth and overload.

### Comparison

| Strategy | Complexity | Relative Throughput | Know Which Event Failed? | Best Fit |
|---|---|---|---|---|
| Wait per message | Low | Usually low | Small scope, though timeout remains uncertain | Demos, infrequent publishes |
| Batch send then synchronous wait | Medium | Better | **Not directly** from batch fail result | Small/medium batch jobs accepting reconciliation |
| Async confirm + outstanding map | Higher | Can be high | **Yes** for received ACK/NACK; timeout still UNKNOWN | Outbox, high-throughput publishers |
| Spring correlated confirms | Medium–high | Can pipeline many publishes | Yes via `CorrelationData`; must handle returns & timeouts | Spring Boot production |

**Choose based on requirements**, rather than copying another service's batch size or callback model as a default.

## 5. Synchronous Waiting: `waitForConfirms` and `waitForConfirmsOrDie`

Before publishing in confirm mode, **you must call `confirmSelect()` on the right channel**.

### 5.1. `waitForConfirms(timeout)`

```java
channel.confirmSelect();

// Publish one or more messages...

boolean allAcked = channel.waitForConfirms(10_000);

if (allAcked) {
    System.out.println("All pending publishes were ACKed");
} else {
    System.err.println("At least one publish was NACKed");
}
```

Meaning:

- `true`: all outstanding publishes in the wait scope were ACKed by the broker.
- `false`: **at least one** publisher confirm NACK occurred in the pending group.
- Exception/timeout/channel shutdown: could not confirm all via this call; classify indeterminate states as **unknown**.

**Important:** `false` **does not tell you which event NACKed**. Nor does it promise "the entire batch failed."

### 5.2. `waitForConfirmsOrDie(timeout)`

```java
try {
    channel.waitForConfirmsOrDie(10_000);
    System.out.println("All outstanding publishes confirmed");
} catch (Exception failedOrUnknown) {
    // Cannot conclude all events never reached the broker.
    // Persist batch/event IDs for reconciliation and safe retry.
    recordUnknownOrFailedBatch(failedOrUnknown);
}
```

`waitForConfirmsOrDie` makes "succeed or throw" cleaner than a boolean, but **it does not make a batch transactional** and provides no per-message breakdown on error. Check whether the channel is still open before reusing it; certain error/NACK cases may close the channel depending on the client API.

If the application needs accurate per-event classification, never rely solely on `catch(Exception) { retryEntireBatch(); }`.

### 5.3. An Easily Missed Detail: Waiting Is Per **Channel**, Not Per Java List

The wait method operates on unconfirmed publishes **on that channel**. It does not accept the Java `eventId` list that your application calls a batch.

If multiple threads publish concurrently on the same channel while another thread calls `waitForConfirms`, the boundaries of "batch A" and "batch B" blur. The RabbitMQ Java client advises against uncoordinated concurrent publishing on one channel; frames can interleave and confirm correlation becomes unreliable.

**Sensible design:** One publish owner/thread uses one channel at a time, or each publisher worker gets its own channel; each channel owns **its own sequence numbers and outstanding map**.

## 6. On Partial Batch Failure: Which States Are Actually Known?

Suppose a batch has 8 events with sequence numbers 201–208. Illustrative scenario:

```text
Sequence        201  202  203  204  205  206  207  208
Event            A    B    C    D    E    F    G    H
Broker confirm  ACK  ACK  NACK ACK  ACK  ---  ---  ---
```

`---` means the publisher **has not received a confirm**, which **does not prove the broker did not process it**.

A proper classification:

| Event | Signal Received | Publish Status | Recommended Decision |
| --- | --- | --- | --- |
| A, B, D, E | Confirm ACK | `BROKER_ACKED` | Do not retry merely because the batch failed; check returns if mandatory |
| C | Confirm NACK | `BROKER_NACKED` | Controlled retry from durable data source |
| F, G, H | Timed out / no confirm | `UNKNOWN` | Reconcile/retry with stable ID and consumer idempotency |
| Event got `basic.return` + confirm ACK | Return + ACK | `UNROUTABLE` | Fix topology; do not treat as successful send |

**Three categories must never be mixed:**

- **NACK:** broker explicitly sent a negative confirmation.
- **UNKNOWN:** no reliable evidence of outcome. May have been accepted by the broker.
- **UNROUTABLE:** known to have no matching queue even if the confirm was ACK.

### 6.1. Why Can `waitForConfirms` Return False While Some Messages Succeeded?

The broker sends ACKs/NACKs per publish sequence. A synchronous `waitForConfirms` collapses outcomes into **a single boolean**, losing per-message detail. It does not roll back previously ACKed publishes when another publish NACKs.

**There is no "batch-level rollback"**: RabbitMQ does not pull messages back out of the Billing queue simply because the 3rd event in a batch NACKed.

### 6.2. Why Can Timeout Never Be Used as Proof of Failure?

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant Q as Billing queue
    P->>R: publish event G
    R->>Q: Enqueue event G
    R--xP: Confirm ACK lost with connection
    Note over P: Timeout: status UNKNOWN
    P->>R: Retry event G after reconnect
    R->>Q: Enqueue event G again
    Note over Q: May have two copies with same eventId
```

If the client retries after a timeout, duplicate messages can occur. This is not a RabbitMQ bug: **a publisher cannot distinguish "broker never processed" from "broker processed but ACK was lost" from a timeout alone**.

To safeguard business logic:

1. Keep the **`eventId` unchanged** across send attempts.
2. Persist publish state in an **outbox/database** before publishing.
3. Retry with backoff, caps, and observability.
4. Consumers record processed `eventId` values and are **idempotent**.
5. Never mint a new `eventId` when retrying the same event if deduplication is required.

## 7. Publisher Sequence Numbers and the `multiple` Flag

Once `confirmSelect()` is called, publisher confirms use **sequence numbers** per **AMQP channel**. Before publishing, the RabbitMQ Java client provides:

```java
long nextSequence = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, routingKey, true, properties, body);
```

`getNextPublishSeqNo()` tells you the sequence number of the **next publish on the channel in confirm mode**. It is typically used to store the association:

```text
channel ID / generation + publishSeqNo → eventId
```

Never share a single JVM-wide sequence counter across multiple channels. When a channel is recreated upon reconnect, **the sequence space resets**, so you must initialize a new tracker and mark unconfirmed publishes on the old channel as `UNKNOWN`.

### 7.1. Single-Publish ACK/NACK

RabbitMQ may send:

```text
basic.ack(deliveryTag=205, multiple=false)
```

Here `deliveryTag` on the **publisher confirm channel** is the publish sequence number, **not a consumer delivery tag**. When `multiple=false`, only the event at sequence 205 is confirmed.

### 7.2. Cumulative ACK/NACK

RabbitMQ may send:

```text
basic.ack(deliveryTag=205, multiple=true)
```

This means **confirm all still-outstanding publishes with sequence ≤ 205 on that channel**. It does not mean "ACK message 205 five times."

Example outstanding map:

```text
{201:A, 202:B, 203:C, 204:D, 205:E, 206:F}

ACK tag=205, multiple=true
→ removes {201:A, 202:B, 203:C, 204:D, 205:E}
→ remaining outstanding: {206:F}
```

Conversely, NACK with `multiple=true` can mark a **range** of outstanding entries as NACKed.

**Affect only entries still outstanding**: if 202 was individually ACKed earlier, do not process/dedupe it a second time. That is why an atomic-remove map structure is needed instead of simply assuming `lastAckedSeq + 1` in all cases.

### 7.3. Confirm Order Need Not Match Publish Order

The broker may emit confirms **out of send order** when publishes undergo different queue/replication/storage processing. Callback handlers must support single tags and `multiple`, never assuming "receiving ACK 205 implies all earlier ones ACKed" when `multiple=false`.

**Do not draw conclusions from missing tag numbers**: the broker may use cumulative ACKs, and the handler must settle the corresponding range.

## 8. Java Client — Synchronous Batch Waiting Example

This first example creates an isolated lab topology and sends 30 messages in three batches of 10. It illustrates the benefit of waiting once for multiple publishes as well as the **`ALL_ACKED` / `NACK_IN_BATCH` / `UNKNOWN`** branches.

For lab isolation, it uses a randomly named exchange and an **exclusive, non-durable server-named queue**. Lab messages are strictly for testing, not for retaining real business data.

### 8.1. Maven

Example dependency in a Java 17+ project:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

Use a stable, compatible version vetted by your project policy. The program assumes RabbitMQ is listening on `localhost:5672`; if using different credentials/vhost, configure `ConnectionFactory` accordingly.

### 8.2. Java Code with Clear Batch Boundaries

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

public class SynchronousBatchConfirmDemo {

    record Event(String id, byte[] body) {}

    static List<Event> newBatch(int batchNumber, int size) {
        List<Event> events = new ArrayList<>();
        for (int i = 0; i < size; i++) {
            String id = "batch-" + batchNumber + "-event-" + i;
            events.add(new Event(
                    id,
                    ("{\"eventId\":\"" + id + "\"}")
                            .getBytes(StandardCharsets.UTF_8)));
        }
        return events;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection("batch-confirm-lab");
             Channel channel = connection.createChannel()) {

            String exchange = "lab.confirm."
                    + UUID.randomUUID().toString().replace("-", "");
            String queue = channel.queueDeclare(
                    "", false, true, false, null).getQueue();

            channel.exchangeDeclare(
                    exchange, BuiltinExchangeType.DIRECT, false);
            channel.queueBind(queue, exchange, "orders.created");

            // Enable confirm mode BEFORE publishing.
            channel.confirmSelect();

            try {
                for (int batchNo = 1; batchNo <= 3; batchNo++) {
                    List<Event> batch = newBatch(batchNo, 10);

                    for (Event event : batch) {
                        com.rabbitmq.client.AMQP.BasicProperties props =
                                new com.rabbitmq.client.AMQP.BasicProperties
                                        .Builder()
                                        .messageId(event.id())
                                        .contentType("application/json")
                                        .build();

                        channel.basicPublish(
                                exchange,
                                "orders.created",
                                true, // mandatory
                                props,
                                event.body());
                    }

                    // Wait ONLY ONCE for the 10 sent publishes.
                    try {
                        boolean allAcked = channel.waitForConfirms(10_000);

                        if (allAcked) {
                            System.out.println(
                                    "Batch " + batchNo + ": ALL_ACKED");
                        } else {
                            // Cannot tell which event NACKed from this boolean alone.
                            System.err.println(
                                    "Batch " + batchNo + ": NACK_IN_BATCH");
                            // Production: keep individual events for reconciliation.
                            break;
                        }
                    } catch (Exception unknown) {
                        System.err.println(
                                "Batch " + batchNo + ": UNKNOWN, cause="
                                + unknown);
                        // Do not blindly retry the whole batch.
                        break;
                    }
                }
            } finally {
                // Delete only the lab exchange created by this program.
                if (channel.isOpen()) {
                    channel.exchangeDelete(exchange);
                }
            }
        }
    }
}
```

**Under normal conditions**, all three batches report `ALL_ACKED`. You cannot reliably trigger a confirm NACK simply by sending an invalid routing key: an **unroutable publish can still receive an ACK**. The NACK and UNKNOWN handlers are shown for illustration, but require fault injection or broker error conditions to observe.

**Intentional limitations of the example:**

- The lab queue is non-durable. `ALL_ACKED` does not mean the queue/messages survive a restart.
- The code sets `mandatory=true` but **registers no return listener**, because the routing key is pre-bound. Production must handle returns if delivery to a queue is required.
- When the code prints `NACK_IN_BATCH`, it **lacks per-event information** for selective retry; the next section shows a detailed tracker.
- Never use `System.out.println` as the state store for business events.
- Never run labs against production; isolating queues/exchanges in a separate vhost reduces risk to real data.

### 8.3. If Using `waitForConfirmsOrDie`

Replace the `waitForConfirms` block with:

```java
try {
    channel.waitForConfirmsOrDie(10_000);
    // Only concludes: all outstanding publishes were ACKed.
} catch (Exception failedOrUnknown) {
    // Some may already be ACKed; do not blindly retry all.
    // Record event IDs and route to idempotent reconciliation/retry.
}
```

`OrDie` is handy for linear code, yet per-event diagnostic detail on error is **no richer** than `waitForConfirms`'s boolean. Systems requiring exact failure classification should use confirm callbacks/`CorrelationData`.

## 9. Java Client — Per-Message Tracker for Non-Atomic Batches

To accurately distinguish publishes **that received ACK vs. NACK**, tracking must begin before sending.

A typical tracker includes:

- `ConcurrentNavigableMap<Long, Pending> outstanding`: sequence number → event awaiting confirm.
- `Map<String, Pending> byEventId`: event ID → consolidated state, including returns.
- `ConfirmCallback` for ACK and NACK.
- `ReturnListener` to mark **unroutable** when `mandatory=true`.
- `CountDownLatch`/`CompletableFuture` or similar mechanism to wait up to a batch deadline.
- Timeout and recovery: only entries still `PENDING` are marked `UNKNOWN`, **never equated with NACK**.

### 9.1. State Structure

```text
PENDING
   ├── broker confirm ACK ──► ACKED
   ├── broker confirm NACK ─► NACKED
   └── timeout/disconnect ──► UNKNOWN

Independent flag:
  returned = true if basic.return received

Final conclusion:
  ACKED + returned=false → broker confirmed, routed per return signal
  ACKED + returned=true  → UNROUTABLE, fix route
  NACKED                 → controlled retry
  UNKNOWN                → safe retry/reconciliation, duplicates possible
```

Store **stable event IDs** in a database/outbox. The tracker's in-memory state serves only a single publish session. If the JVM crashes, events needing handling must be reconstructed from durable storage.

### 9.2. Java Async Confirm Example Classifying Individual Events

The example below uses **one publish thread** and one channel. Java client callbacks may execute on another dispatcher thread, so data structures must be thread-safe and callbacks must not run heavy I/O or transactions.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public class AsynchronousBatchConfirmDemo {

    enum Status { PENDING, ACKED, NACKED, UNKNOWN }

    static final class Pending {
        final long sequence;
        final String eventId;
        final AtomicReference<Status> status =
                new AtomicReference<>(Status.PENDING);
        final AtomicBoolean returned = new AtomicBoolean(false);

        Pending(long sequence, String eventId) {
            this.sequence = sequence;
            this.eventId = eventId;
        }
    }

    private static void complete(
            ConcurrentNavigableMap<Long, Pending> outstanding,
            long sequence, boolean multiple, boolean ack,
            CountDownLatch latch) {

        // With multiple=true, ACK/NACK all UNCONFIRMED entries
        // with sequence <= the broker's mark on this channel.
        if (multiple) {
            for (Map.Entry<Long, Pending> entry
                    : outstanding.headMap(sequence, true).entrySet()) {

                if (outstanding.remove(
                        entry.getKey(), entry.getValue())) {
                    entry.getValue().status.compareAndSet(
                            Status.PENDING,
                            ack ? Status.ACKED : Status.NACKED);
                    latch.countDown();
                }
            }
        } else {
            Pending pending = outstanding.remove(sequence);

            if (pending != null) {
                pending.status.compareAndSet(
                        Status.PENDING,
                        ack ? Status.ACKED : Status.NACKED);
                latch.countDown();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        List<String> eventIds = new ArrayList<>();
        for (int i = 0; i < 20; i++) {
            eventIds.add("evt-" + i);
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        // Assumes exchange orders.events is provisioned and
        // queue/binding for orders.created are ready.
        try (Connection connection = factory.newConnection("async-confirm");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();

            ConcurrentNavigableMap<Long, Pending> outstanding =
                    new ConcurrentSkipListMap<>();
            Map<String, Pending> byEventId =
                    new ConcurrentHashMap<>();

            CountDownLatch latch = new CountDownLatch(eventIds.size());

            channel.addConfirmListener(
                    (sequence, multiple) -> complete(
                            outstanding, sequence, multiple, true, latch),
                    (sequence, multiple) -> complete(
                            outstanding, sequence, multiple, false, latch)
            );

            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey,
                     properties, body) -> {

                        String id = properties.getMessageId();
                        Pending p = byEventId.get(id);

                        if (p != null) {
                            p.returned.set(true);
                        }

                        System.err.println("BASIC.RETURN id=" + id
                                + " code=" + replyCode
                                + " reason=" + replyText);
                    });

            // Only ONE thread calls getNextPublishSeqNo
            // and basicPublish on this channel.
            for (String eventId : eventIds) {
                long seq = channel.getNextPublishSeqNo();
                Pending p = new Pending(seq, eventId);

                outstanding.put(seq, p);
                byEventId.put(eventId, p);

                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("application/json")
                                .deliveryMode(2)
                                .build();

                byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                        .getBytes(StandardCharsets.UTF_8);

                try {
                    channel.basicPublish(
                            "orders.events",
                            "orders.created",
                            true,
                            properties,
                            body);
                } catch (Exception sendError) {
                    // Publish may have reached broker or not.
                    // Do not continue sending on an uncertain channel.
                    p.status.compareAndSet(
                            Status.PENDING, Status.UNKNOWN);
                    outstanding.remove(seq, p);
                    latch.countDown();
                    System.err.println(
                            "Publish uncertain id=" + eventId
                            + ": " + sendError);
                    break;
                }
            }

            // A single wait for the whole batch.
            boolean allReported =
                    latch.await(10, TimeUnit.SECONDS);

            if (!allReported) {
                System.err.println("Batch confirm timeout");
            }

            // Unconfirmed publishes become UNKNOWN, not NACK by default.
            for (Pending p : byEventId.values()) {
                p.status.compareAndSet(
                        Status.PENDING, Status.UNKNOWN);
            }

            for (String eventId : eventIds) {
                Pending p = byEventId.get(eventId);

                if (p == null) {
                    // Never started publishing due to earlier error.
                    System.out.println(eventId + " NOT_ATTEMPTED");
                    continue;
                }

                System.out.println(
                        eventId
                        + " seq=" + p.sequence
                        + " status=" + p.status.get()
                        + " returned=" + p.returned.get());
            }

            // Production: write outcomes to outbox DB via separate worker;
            // never treat RAM logs as durable state.
        }
    }
}
```

### 9.3. Explaining the Tracker's Correctness

**Before publish:** Read `getNextPublishSeqNo()` and insert the outstanding entry **before** sending, so a confirm never arrives before the map is ready.

**On single ACK/NACK:** Remove the exact sequence entry, transition `PENDING → ACKED/NACKED`, and decrement the latch.

**On `multiple=true`:** Iterate `headMap(sequence,true)` and remove entries still outstanding. Never assume contiguous tags with no gaps; some publishes may have been confirmed individually earlier.

**On return:** Use the `messageId` attached to the message to flag `returned`. The broker sends returns before confirms on the same protocol channel, yet the application should still store return and confirm status separately for reconciliation.

**On timeout:** Entries lacking a confirm become `UNKNOWN`. They may have reached the broker; never record them as `NACKED`.

**Code limitations:** This is a **classification algorithm illustration**. If a publish fails early, subsequent unsent events are `NOT_ATTEMPTED`; `CountDownLatch` will not reach 0 because the initial count exceeds attempted items, forcing a wait until timeout. Production code should track `attemptedCount`/batch lifecycle separately and **never wait on events that were never published**. The example also lacks a state store, shutdown drain, retry budget, confirm timeout watchdog, and uniqueness enforcement on `eventId` across the source.

### 9.4. Do Not Do Heavy Work Inside Confirm Callbacks

Callbacks are dispatched by the Java client; making slow DB calls, REST calls, or synchronous per-event DB transactions inside a callback can stall confirm processing, causing cascading artificial timeouts and high latency.

Production pattern:

```text
Confirm callback
   → update in-memory state very quickly
   → enqueue completion event into a bounded queue
   → independent worker updates outbox DB
   → handle retries/errors with backoff
```

**A bounded queue** matters: if the producer sends too fast and the background state worker falls behind, merely shifting the backlog from RabbitMQ onto the JVM heap does not solve resource pressure.

### 9.5. Channel Recovery Concerns

When a channel is lost:

- **Unconfirmed** publishes on the old channel must be treated as **UNKNOWN**.
- Recreate the channel, call `confirmSelect`, and register fresh callbacks.
- Sequence numbers belong to the new channel scope; **never correlate a confirm on the new channel with the old outstanding map**.
- Even if the Java client automatically recovers topology/channels, the application must still **republish** unconfirmed events per policy; automatic recovery **does not automatically guarantee resending** all unconfirmed publishes.

## 10. Example Analysis of a Partial Batch Failure

Suppose Order Service sends a batch of 1,000 messages:

```text
Batch ID: orders-2026-11-28-001
Messages: evt-0001 ... evt-1000
Exchange: orders.events
Routing key: orders.created
Mandatory: true
Persistent: true
Destination queue: billing.order-created.q (quorum)
```

Before sending, all 1,000 records already exist in the transactional outbox.

### 10.1. Scenario A — 995 ACK, 3 NACK, 2 UNKNOWN

The application receives per-message outcomes for 998 publishes and then loses its connection. Classification:

| Group | Event Count | Action |
| --- | ---: | --- |
| ACK, not returned | 995 | Mark `BROKER_CONFIRMED` per publish contract; do not retry merely due to batch error |
| NACK | 3 | Transition to capped retry state |
| UNKNOWN | 2 | Safely retry with the same `eventId`; accept possible duplicate delivery |
| RETURNED | 0 assumed | No event known to be NO_ROUTE |

With the simple synchronous `waitForConfirms` API, you might only know "the batch failed" without the breakdown above. With confirm callbacks/outstanding maps, detailed outcomes remain in memory **if the process stays alive**, and must be persisted to the DB to survive crashes.

### 10.2. Scenario B — 1,000 ACK, 2 RETURN

A batch can receive all 1,000 publisher confirm ACKs **and still have two events receive `basic.return`** because their routing keys matched no binding on the exchange.

Correct classification:

```text
BROKER_ACKED + returned=false  → 998
BROKER_ACKED + returned=true   → 2 (ROUTING_FAILED)
```

**Do not mark all 1,000 events as successfully emitted under a "Billing must receive" contract** solely from confirms. You must handle returns and potentially monitor the destination queue or use application-level confirmation if the business requires it.

### 10.3. Scenario C — Entire Batch Times Out, No Confirm Callbacks

Zero callbacks **does not mean** "0 events were received by the broker." The broker may have processed all of them just before the connection dropped before confirms reached the publisher.

Safe decisions:

- Mark attempted events as `UNKNOWN`.
- Do not delete outbox rows.
- Wait for reconnect/check topology and retry using stable event IDs.
- Use an idempotent consumer to turn duplicate deliveries into business no-ops.
- Alert on confirm timeout rates and event age in `UNKNOWN` state.

### 10.4. Scenario D — A Message Fails to Publish Due to Channel Error

If the program is sending a batch and the broker closes the channel, **stop sending the rest of the batch on that channel**. Earlier publishes may or may not have reached the broker; subsequent events were never attempted.

Distinguish:

- `NOT_ATTEMPTED`: code never called publish for the event.
- `ATTEMPTED_UNKNOWN`: publish was called, unknown whether the broker received it.
- `BROKER_NACKED`: explicit NACK received.
- `BROKER_CONFIRMED`: ACK received, with returns checked if needed.

This separation avoids unnecessarily "retrying every event in the list."

## 11. Spring AMQP: Correlated Confirms Per Event in a Batch

In Spring Boot with `spring-boot-starter-amqp`, you can use `RabbitTemplate` and `CorrelationData` to obtain confirmation outcomes per publish instead of a single shared boolean.

### 11.1. Configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

- `publisher-confirm-type: correlated` enables publisher confirms linked to `CorrelationData`.
- `publisher-returns: true` allows the application to receive returned message details.
- `template.mandatory: true` requests the broker to return unroutable messages.

**Do not confuse** `CorrelationData` with `messageId` or the business `eventId`. Construct correlation IDs from event ID/attempt ID using a clear convention, especially when an event is retried multiple times.

### 11.2. Send the Whole Batch Then Wait on Confirm Futures

The code below illustrates **waiting on a single shared deadline for the whole batch** instead of waiting ten seconds sequentially per message. It assumes `orders.events` and the queue/binding are already provisioned.

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

@Service
public class SpringBatchPublisher {

    record Attempt(String eventId, CorrelationData correlation) {}

    private final RabbitTemplate rabbitTemplate;

    public SpringBatchPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishBatch(List<String> eventJsons)
            throws InterruptedException {

        List<Attempt> attempts = new ArrayList<>();

        for (int i = 0; i < eventJsons.size(); i++) {
            String eventId = "evt-" + i;
            CorrelationData correlation = new CorrelationData(eventId);

            attempts.add(new Attempt(eventId, correlation));

            // Each event gets its own CorrelationData.
            rabbitTemplate.convertAndSend(
                    "orders.events",
                    "orders.created",
                    eventJsons.get(i),
                    correlation);
        }

        CompletableFuture<?>[] futures = attempts.stream()
                .map(a -> a.correlation().getFuture())
                .toArray(CompletableFuture[]::new);

        try {
            CompletableFuture.allOf(futures).get(
                    10, TimeUnit.SECONDS);
        } catch (TimeoutException timeout) {
            System.err.println("Some publishes still UNKNOWN");
        } catch (java.util.concurrent.ExecutionException error) {
            System.err.println(
                    "Some confirm futures failed: " + error);
        }

        for (Attempt attempt : attempts) {
            CompletableFuture<CorrelationData.Confirm> future =
                    attempt.correlation().getFuture();

            String status;

            if (!future.isDone()) {
                status = "UNKNOWN";
            } else {
                try {
                    CorrelationData.Confirm confirm = future.join();

                    if (!confirm.isAck()) {
                        status = "BROKER_NACKED";
                    } else if (attempt.correlation().getReturned() != null) {
                        status = "UNROUTABLE";
                    } else {
                        status = "BROKER_ACKED";
                    }
                } catch (CompletionException failed) {
                    status = "UNKNOWN";
                }
            }

            System.out.println(
                    attempt.eventId() + " -> " + status);
            // Production: persist status to outbox DB.
        }
    }
}
```

**Limitations of the example:**

- `eventId = "evt-" + i` is illustrative only. Production must obtain stable event IDs from outbox records rather than regenerating them by batch index on each retry.
- `convertAndSend` may throw an exception **immediately when sending**. Production must catch per-event exceptions, distinguish unattempted vs. attempted-unknown events, and still process previously created futures.
- One shared deadline caps the batch wait; unfinished futures must be treated as UNKNOWN, not NACK.
- If payloads are JSON `String`s, configure converter/`contentType` per contract; never assume every `String` is automatically JSON.
- `CorrelationData.getReturned()` is only useful when publisher returns and mandatory are enabled properly. An ACK with no return does not prove the consumer committed to DB.
- When sharing a `RabbitTemplate`, avoid multiple components overwriting its callbacks without a clear owner. Spring can store returns in each publish's correlation data.

### 11.3. Spring Callbacks for Streaming Results

In addition to futures, `RabbitTemplate` supports:

```java
rabbitTemplate.setConfirmCallback(
        (correlation, ack, cause) -> {
            if (ack) {
                System.out.println(
                        "Confirmed " +
                        (correlation == null
                            ? "unknown"
                            : correlation.getId()));
            } else {
                System.err.println("NACK: " + cause);
            }
        });

rabbitTemplate.setReturnsCallback(returned -> {
    System.err.println("RETURN: "
            + returned.getReplyText()
            + " exchange=" + returned.getExchange()
            + " key=" + returned.getRoutingKey());
});
```

**Callbacks must be configured in one place that owns the template**, not repeatedly set across multiple service beans. When using both futures and callbacks, designate a single place responsible for updating outbox state so the same signal is not processed twice.

## 12. Outbox and Safe Retry When a Batch Only Partially Succeeds

Publisher confirms tell you how the broker handled publishes; they do not provide an **atomic transaction** between RabbitMQ and Order Service's database. A useful pattern is the **transactional outbox**:

```mermaid
flowchart TD
    API["Create order"] --> DB["Database transaction:<br/>orders + outbox events"]
    DB --> W["Outbox publisher worker"]
    W --> B["Send batch to RabbitMQ<br/>confirmSelect/CorrelationData"]
    B --> ACK{"Outcome per event"}
    ACK -->|"ACK and no return"| SENT["Mark BROKER_CONFIRMED"]
    ACK -->|"NACK"| RETRY["Retry with backoff"]
    ACK -->|"RETURN"| FIX["ROUTING_FAILED<br/>Fix topology then replay"]
    ACK -->|"Timeout / connection lost"| UNKNOWN["UNKNOWN<br/>Safe retry by eventId"]
    RETRY --> W
    FIX --> W
    UNKNOWN --> W
```

### 12.1. Suggested State Table

| Outbox State | Basis for Setting State | Action |
| --- | --- | --- |
| `NEW` | DB transaction committed the event | Wait for publisher to pick batch |
| `IN_FLIGHT` | Publish attempted, attempt ID/deadline stored | Await confirm/return |
| `BROKER_CONFIRMED` | Confirm ACK and no return per routing contract | Publish obligation can be completed |
| `BROKER_NACKED` | Received confirm NACK | Retry with backoff, capped |
| `ROUTING_FAILED` | Received `basic.return` / detected missing route | Fix binding/topology; keep event |
| `UNKNOWN` | Timeout, channel/connection lost, callback unclear | Retry keeping event ID + dedupe |
| `NOT_ATTEMPTED` | In batch, never called publish | Can make first attempt; do not conflate with timeout |
| `FAILED_PERMANENT` | Unpublishable due to schema/permission error needing intervention | Alert and handle manually |

**Publish status is not business processing status.** If Billing receives the message and hits a DB error, Order's status may be `BROKER_CONFIRMED` while Billing is retrying or dead-lettering. End-to-end SLAs must also track the consumer side.

### 12.2. Claiming Batches from the Outbox Without Dual Ownership

If multiple publisher instances read the outbox in parallel, use a DB **claim/lease** mechanism so two workers do not concurrently publish the same record under normal conditions. Example strategy:

1. Transaction selects up to `N` ready rows using locking/leases suited to the database.
2. Attach `leaseOwner`, `leaseUntil`, and `attemptId`.
3. Publish events in the batch and track confirm sequences.
4. Persist per-event outcomes into the outbox using compare-and-set or version/`attemptId` guards.
5. When a lease expires while rows remain `IN_FLIGHT`, another worker transitions them to `UNKNOWN` and retries per policy.

**A lease alone does not guarantee exactly-once.** A worker can crash after RabbitMQ accepts the event but before writing the DB result; another worker will retry. Consumers must be idempotent.

### 12.3. Consumer-Side Deduplication

For order events:

```sql
-- PostgreSQL example; choose table name and key types fitting your project.
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Inside **the same transaction** as Billing's business logic:

1. Attempt to insert `(billing-service, eventId)`.
2. If it already exists, skip side effects since the event was already processed.
3. If the insert succeeds, create the invoice/update data and commit.
4. Consumer ACKs the delivery **after** the DB transaction succeeds.

If the DB commits but the consumer's ACK is lost on the network, the message redelivers, yet the unique constraint prevents creating a second invoice.

### 12.4. How to Retry NACK vs. UNKNOWN?

- **Known NACK:** valid reason to retry publishing, while retaining `eventId` and tracking attempt counts.
- **UNKNOWN:** retry may create duplicates; safe only when consumers are idempotent or equivalent dedupe/reconciliation exists.
- **UNROUTABLE:** retrying immediately to the same exchange/routing key while bindings are still wrong only generates more failures; **fix topology first**.
- **BROKER_CONFIRMED:** never retry just because another event in the same batch NACKed.
- **NOT_ATTEMPTED:** send for the first time; do not count toward broker NACK statistics.

Capping retries, backoff with jitter, alerting on outbox backlog age, and bounding in-flight counts are essential operational controls.

## 13. Choosing Batch Size and Timeout

No single batch size fits every system. Suppose a worker gathers `N` messages, sends them, and waits at a confirm barrier:

- Small batches: easy failure isolation, fewer UNKNOWN messages on disconnect, but more waits and overhead.
- Large batches: better pipelining, yet higher outstanding counts, first-message latency, memory usage, and **uncertainty blast radius** on error.
- Async confirms: continuous pipelining, typically strong throughput, but require bounded in-flight tracking, timeout watchdogs, and state management.

### 13.1. An Illustrative Model, Not a Real Benchmark

Assume network/client wait averages ~`20 ms` per barrier round-trip, ignoring send and processing cost:

```text
Per-message wait:
  100 × 20 ms ≈ 2,000 ms in wait time alone

Batch wait of 100 messages:
  1 × 20 ms ≈ 20 ms barrier wait alone,
  plus send time, broker processing, storage/replication, and other overhead
```

This model **illustrates why batching reduces round-trip waits**, not a promise of 100x throughput. In practice, confirm latency depends on queue type, disk, quorum replication, destination queue count, and infrastructure.

### 13.2. Starting Guidelines for Batch Sizing

A starting point for benchmarking might be `N=100`, `N=500`, or a **bytes per batch** cap like a few MiB, depending on message size and SLAs. Do not treat these figures as RabbitMQ rules.

Control simultaneously:

- **Max count per batch:** avoid unbounded batches of tiny messages.
- **Max bytes per batch:** avoid 100 multi-MiB messages causing heap pressure.
- **Max waiting age:** do not hold events too long just to fill a batch.
- **Max inflight confirms:** cap total outstanding per channel/JVM.
- **Confirm timeout/deadline:** based on empirical p95/p99 and outage policy.
- **Retry rate:** prevent retry storms when the broker/cluster slows down.

### 13.3. Batch Size and First-Message Latency

If you wait for 500 events before publishing, an event arriving during low traffic may sit in the outbox long while the broker is idle. Use flush triggers:

```text
Flush batch when:
  event count >= MAX_BATCH_SIZE
  OR wait time since first event >= MAX_BATCH_WAIT
  OR total bytes >= MAX_BATCH_BYTES
```

For high-throughput publisher confirms, **publishing concurrently with receiving confirms** and applying backpressure is usually more effective than building giant batches and blocking threads too long.

## 14. Load Limits and Thread/Channel Safety

### 14.1. The Outstanding Map Is Also a Resource to Bound

If a publisher emits 100,000 messages/second while the broker confirms 20,000 messages/second, `outstanding` grows rapidly. An unbounded map consumes heap and retains many bodies/event states, slowing the app and risking OOM.

Apply:

- Semaphores/credits capping pending confirms.
- Bounded queues for callback completion events.
- Metrics for current in-flight count and oldest pending publish age.
- Intake pausing/rate reduction when broker flow control, disk/memory alarms, or timeouts spike.
- Never perform slow DB I/O inside confirm callbacks.

### 14.2. A Channel Should Be Driven by One Publish Owner

Safe practice:

```text
Publisher worker 1:
  channel 1
  confirmSelect()
  sequence map 1
  callback map 1

Publisher worker 2:
  channel 2
  confirmSelect()
  sequence map 2
  callback map 2
```

Avoid having multiple threads call `getNextPublishSeqNo` and `basicPublish` on one channel without strict synchronization. If sequence numbers mismatch payloads, per-event ACK/NACK recording becomes corrupted—worse than a whole batch failing.

### 14.3. Do Not Confuse Memory Pressure with Quorum Durability

Quorum queues use replication and majority voting to provide reliability guarantees. Publisher confirms to quorum queues may slow down under load or node/disk issues. **Increasing batch size does not fix an unavailable quorum**; it increases outstanding/UNKNOWN counts.

Monitor broker resource alarms, disk usage, queue leader health, network RTT, and cluster availability. For critical messages, use publisher confirms and an outbox to recover when the cluster is unavailable.

## 15. Relationships with Returns, Consumer ACK, Retry/DLQ, and Security

### 15.1. `mandatory` Returns Must Not Be Ignored

Batching that classifies solely by publisher ACK/NACK can misrecord **unroutable messages** as successful. When exchanges/bindings change during a deploy:

```text
Event E:
  basic.publish(exchange=orders.events, key=orders.missing, mandatory=true)
  basic.return(NO_ROUTE, eventId=E)
  publisher confirm ACK
```

Correct conclusion: **ROUTING_FAILED**, not "entered Billing queue." If an alternate exchange routed the message to a fallback queue, no return may occur; monitor the **backup queue** and define intended routing contracts.

### 15.2. Consumer ACKs Are Completely Independent

After a publish is confirmed, the Billing consumer can still:

- Process successfully and `basic.ack`.
- NACK with `requeue=true` and get redelivered.
- NACK with `requeue=false` and route to DLX/DLQ.
- Crash after DB commit before ACK, leading to redelivery.

A successful publisher batch never removes the consumer's obligation for idempotency and error handling.

### 15.3. Publisher Retry Is Not Consumer Retry

**Publisher retry**: resends an event due to NACK/UNKNOWN/routing failure. It may create a new copy in the queue if the broker already received the prior one.

**Consumer retry**: reprocesses a delivery already in a queue, via NACK/requeue or retry topologies.

Both need the same stable `eventId` and tracing, yet **count attempts separately**: `publishAttempt` is not `consumerDeliveryCount`.

### 15.4. Security

- Runtime publishers normally need only `write` on exchanges, not permissions to create/delete consumer queues.
- Use isolated vhosts and least-privilege accounts; manage TLS and secrets properly.
- Do not log full bodies or sensitive correlation data just to debug confirms.
- With an outbox, event payloads may contain PII; enforce retention and database security.
- Security denials or publishing to a non-existent exchange usually trigger **channel-level protocol errors**, not something resolved by confirm NACK retries.

## 16. How to Test Batch Failures Without Misinterpreting Signals

### 16.1. Reliably Reproducible Experiments

| Experiment | What to Observe | Is This How to Trigger Confirm NACK? |
| --- | --- | --- |
| Send 100 valid publishes with proper binding | Confirm ACK and queue reception | **No** |
| Send mismatched key, `mandatory=false` | Broker may ACK while message is dropped | **No** |
| Send mismatched key, `mandatory=true` | `basic.return(NO_ROUTE)` + confirm ACK | **No** |
| Drop/disrupt network mid-batch | UNKNOWN messages, connection recovery | **Does not guarantee** NACK |
| Use multiple channels, each with its own tracker | Sequences isolated per channel | **No** |
| Use fake confirm callbacks in unit tests | Simulate exact ACK/NACK/`multiple` | **Tests algorithm logic**, not real broker NACK |
| Broker/quorum storage fault in isolated environment | May cause NACK, timeout, or channel loss | **No guaranteed** single outcome |

A common instructional misconception is "send to a non-existent routing key to trigger a publisher confirm NACK." In reality, **unroutable publishes typically still receive confirm ACKs**. To test per-message NACK handling deterministically, use **tracker unit tests** emitting simulated callbacks instead of expecting RabbitMQ to NACK merely because no binding exists.

### 16.2. Unit Test Simulating Partial Batch Failure

Given initial outstanding map:

```text
{1:A, 2:B, 3:C, 4:D, 5:E, 6:F}
```

Trigger handlers in order:

```text
ACK(sequence=2, multiple=true)   → A, B ACKED
NACK(sequence=4, multiple=false) → D NACKED
ACK(sequence=5, multiple=false)  → E ACKED
Timeout                          → C, F UNKNOWN
```

**Expected outcomes:**

| Event | Status |
| --- | --- |
| A, B, E | `ACKED` |
| D | `NACKED` |
| C, F | `UNKNOWN` |

Verify:

- No event is marked with a final outcome twice.
- `multiple=true` processes only **outstanding ≤ tag**.
- Previously ACKed events are never subsequently NACKed.
- Timeout does not turn the whole batch into NACK.
- Every event keeps its `eventId` for retry.

### 16.3. Testing Restarts and Connection Loss

In a test environment, you can simulate:

1. Publisher writes 100 outbox rows.
2. Sends part of them, abruptly drops the connection before receiving all confirms.
3. Restart publisher, reload unfinished rows from DB.
4. Retry with the same `eventId`.
5. Consumer processes idempotently.
6. Verify **zero duplicate business side effects** even if duplicate messages occurred.
7. Reconcile that every row ultimately reaches a clear final state or alerts for intervention.

Never kill a broker or inject network faults on a production cluster to test algorithms. Real fault testing requires an isolated test broker.

## 17. Monitoring and Runbook for Batch Confirm Incidents

### 17.1. Minimum Metrics

| Metric | Meaning |
| --- | --- |
| `publisher_confirm_ack_rate` | Per-message ACK rate |
| `publisher_confirm_nack_rate` | NACK rate; alert when rising |
| `publisher_confirm_timeout_rate` | Timed-out publishes/batches; reflects UNKNOWN |
| `publisher_confirm_latency_p95/p99` | Broker confirm latency |
| `publisher_outstanding_count` | Unconfirmed publish count |
| `publisher_oldest_pending_age` | Age of oldest in-flight message |
| `publisher_return_no_route_rate` | Unroutable mandatory publishes |
| `outbox_pending/unknown_age` | Unfinished outbox events |
| `outbox_retry_rate` | Retry rate; retry storm risk |
| `consumer_redelivery_rate` | Consumer-side duplicate/redelivery measure |
| `messages_ready/unacknowledged` | Target queue depth and consumption progress |
| `broker_memory/disk_alarms` | Broker resource exhaustion |
| `quorum_queue_health` | Quorum/leader/storage availability |

Metric names are **application/dashboard naming suggestions**, not a guarantee that RabbitMQ exports every field under these exact names. Check your Management/Prometheus exporter by version and instrument the publisher yourself.

### 17.2. Batch Failure Investigation Procedure

1. **Identify the batch ID**, list of `eventId`s, channel ID/generation, and publish timestamp.
2. **Separate statuses** into ACKED/NACKED/RETURNED/UNKNOWN/NOT_ATTEMPTED. Never rely on a single "batch failed" flag.
3. Inspect **exchange, vhost, routing keys, bindings, queues**, and mandatory returns.
4. Inspect **connection/channel shutdowns**, publisher callback errors, and timeouts.
5. Check broker **disk/memory alarms, cluster/quorum health**, and queue rates.
6. Retry selectively by `eventId` with **backoff and caps**, never blindly resending the entire batch.
7. Verify consumer **idempotency/deduplication** to guarantee no duplicate business effects.
8. If routing was wrong, **fix topology before replaying**.
9. If outbox backlog grows rapidly, throttle emission rate, safely scale capacity, or pause intake per SLA.
10. Post-incident, reconcile emitted count, broker confirmed/returned count, consumer processed count, and items needing manual action.

### 17.3. Structured Logging

```text
batchId=orders-2026-11-28-001
eventId=evt-1001
attemptId=evt-1001-attempt-3
channelGeneration=17
publishSeqNo=205
confirm=ACK
returned=false
publishOutcome=BROKER_CONFIRMED
latencyMs=34
exchange=orders.events
routingKey=orders.created
```

`attemptId` differs from `eventId` to distinguish retry attempts; **`eventId` stays unchanged** for consumer deduplication. Never use publish sequence as a system-wide event ID because sequences are channel-scoped.

## 18. Common Design Mistakes

| Mistake | Why Is It Dangerous? | Fix |
| --- | --- | --- |
| Batch `waitForConfirms` returns false → retry all | Part of batch already ACKed; duplicate deliveries | Per-message tracker or retry with stable ID + idempotency |
| Timeout = NACK | Broker may already have enqueued | Mark UNKNOWN, retry safely |
| Confirm ACK = consumer succeeded | Two independent confirmation scopes | Track consumer ACK and business state separately |
| Confirm ACK = a queue received it | Unroutable publishes can ACK | Mandatory returns/alternate exchange monitoring |
| Using wrong routing key to "test NACK" | `NO_ROUTE` is not a confirm NACK | Unit-test tracker, valid fault injection |
| Ignoring `multiple` flag | Can leak many ACKed/NACKed publishes | Remove `headMap(tag,true)` from outstanding |
| JVM-wide sequence counter | Sequences are per channel | Map per channel/generation |
| Calling `getNextPublishSeqNo` from multiple threads sharing a channel | Sequences mismatch payloads | One publish owner per channel |
| Unbounded outstanding | Map/heap explodes when broker slows | Credit/semaphore + bounded queues |
| Heavy DB writes inside confirm callback | Callback stalls, cascading timeouts | Offload completions to separate worker |
| Deleting outbox when `basicPublish` throws no error | API-level send does not confirm broker processing | Complete only upon confirm + returns |
| Minting new `eventId` on retry | Consumer cannot dedupe | Keep `eventId`, use separate `attemptId` |
| Treating `waitForConfirmsOrDie` like transaction commit | Does not roll back earlier publishes | Outbox + per-event status |
| Conflating `NOT_ATTEMPTED` and `UNKNOWN` | Broken retry/metrics, unclear broker state | Record attempts before/after publish |
| Choosing huge batch size | Larger UNKNOWN blast radius, higher latency and RAM | Batch count/bytes/age/inflight limits |
| Enabling confirms without handling NACK/timeout | Merely "checking a config box" with no recovery | Track outcomes, retry, and alert |
| Assuming Spring listener exception causes publisher confirm NACK | Consumer failure happens after publish | Use separate retry/DLX/consumer ACK |
| Keeping old channel's outstanding map after reconnect | Sequences get reused and mis-correlate confirms | Epoch/channel generation and mark UNKNOWN |

## 19. Exercises and Answers

**Q1.** A batch has 10 events; `waitForConfirms(10_000)` returns `false`. Did the broker definitely reject all 10?

**Answer:** No. You only know at least one publish NACKed; the others may have ACKed. Use sequence-based confirm callbacks if classification is needed.

**Q2.** A batch times out after 5 seconds. Should the publisher mark all events `BROKER_NACKED`?

**Answer:** No. Timeout is **UNKNOWN**, because the broker may have enqueued them and lost the confirm or is still persisting/replicating.

**Q3.** A message matches no binding with `mandatory=false`. Can the broker ACK the publisher confirm?

**Answer:** Yes. An unroutable publish can be confirmed as processed and dropped. Confirms do not replace mandatory returns.

**Q4.** A publisher receives `basic.return(NO_ROUTE)` and then confirm ACK for the same event. Can it delete the outbox row under a "Billing must receive" contract?

**Answer:** No. The event was unroutable; fix topology and replay. Return means something different from confirm.

**Q5.** Outstanding = `{101:A,102:B,103:C,104:D}`. Broker sends ACK tag=103, `multiple=true`. Which events ACK?

**Answer:** A, B, and C if all three are still outstanding. D remains PENDING.

**Q6.** Outstanding = `{101:A,102:B,103:C}`. Broker sends NACK tag=102, `multiple=false`. Are A and C NACKed?

**Answer:** No. Only B is NACKed. A and C must await their own confirms.

**Q7.** A batch of 100 events gets 98 ACK, 1 NACK, 1 UNKNOWN. Which ones should be retried?

**Answer:** NACK and UNKNOWN under a safe retry strategy; do not retry ACKs merely because the batch failed. UNKNOWN can duplicate, so keep `eventId` and consumer idempotency.

**Q8.** Two publish threads interleave `getNextPublishSeqNo()` and `basicPublish()` on the same channel without locking. What is the risk?

**Answer:** `seq → event` mapping corrupts; ACKs/NACKs get attributed to the wrong business events. Use one publish owner per channel or proper synchronization.

**Q9.** Increasing batch size from 100 to 10,000 while the broker is slow and the connection drops. What increases?

**Answer:** Outstanding/UNKNOWN event count, memory usage, wait latency, and reconciliation blast radius. Throughput/SLAs will not necessarily improve.

**Q10.** Spring Boot enables `publisher-confirm-type=correlated` without passing a distinct `CorrelationData` per message. Is it easy to know which event ACKed/NACKed?

**Answer:** Business correlation is insufficient without an ID. Pass a `CorrelationData` with a unique ID per attempt while preserving a stable `eventId`.

**Q11.** Spring `getFuture()` has not completed when the batch deadline arrives. Can it be treated as NACK?

**Answer:** No. That is an UNKNOWN state; handle via reconciliation/retry by design.

**Q12.** Why is an idempotent consumer required even when the publisher uses confirms?

**Answer:** Because an ACK can be lost after broker processing, causing the publisher to retry the event and create a duplicate. Consumers also face redeliveries if they crash before consumer ACK.

**Q13.** Publishing to a quorum queue yields no confirms because the majority is unavailable. Can increasing batch size to 50,000 fix it?

**Answer:** No. Address cluster/quorum availability, disk/network, and reduce in-flight load; large batches only increase UNKNOWNs.

**Q14.** Does `waitForConfirms` called on channel A wait for outstanding publishes on channel B?

**Answer:** No. Confirms and sequence numbers are scoped **per channel**, not across the whole connection or JVM.

**Q15.** Confirm ACK was received for event A, yet Billing later calls `basicNack(requeue=false)` and routes A to DLQ. Was the publisher confirm wrong?

**Answer:** No. The broker confirmed the publish; consumer processing/DLQ is a separate stage. Observe end-to-end separately.

**Q16.** If one event in a batch NACKs while another is still unconfirmed, does `waitForConfirmsOrDie` roll back all publishes?

**Answer:** No. Wait APIs provide no transactional atomicity; already-processed publishes can still remain on the queue.

## 20. Pre-Production Checklist for Batch Publishers

- **Is `confirmSelect()` enabled** on the right channel with clear channel lifetime management?
- **Have you chosen** per-message wait, batch wait, or async correlated confirms per SLA?
- **Are batch boundaries defined**: size, bytes, age, and in-flight limits?
- **Is `eventId` stable**, separate from `attemptId` and channel publish sequence?
- **Does the outstanding map** handle single tags and `multiple=true` properly?
- **Do timeouts/connection losses transition to UNKNOWN**, rather than all NACK?
- **Are NOT_ATTEMPTED, NACKED, UNKNOWN, ACKED, and RETURNED clearly separated?**
- **Are mandatory/returns enabled** when the contract requires messages to route to a queue?
- **Is alternate exchange/backup queue monitoring present** if the topology uses an AE?
- **Is there a durable outbox** or reliable replay data source?
- **Is the consumer idempotent** to handle publisher retries and consumer redeliveries?
- **Are channels never shared unsafely** across multiple publishing threads?
- **Are confirm callbacks short**, avoiding long blocking DB/API calls?
- **Is backpressure implemented** for slow brokers, memory/disk alarms, or unavailable quorums?
- **Are logging/metrics capturing** confirm latency, ACK/NACK, returns, UNKNOWN, and outbox age?
- **Have partial failures been unit-tested** simulating ACK/NACK/`multiple`/timeout?
- **Has recovery been tested** across network failures, JVM restarts, and potential duplicate replays?
- **Do runbooks cover** misrouting, broker outages, quorum failures, and outbox backlogs?

## 21. Summary

**Waiting for publisher confirms in batches is a performance optimization that sends multiple publishes before waiting, not an atomic transaction.** When a batch succeeds, all outstanding publishes are confirmed processed. When a batch hits a NACK or timeout, **never conclude the entire batch failed**: individual events may have been ACKed, NACKed, returned, or left in an unknown state.

Key points to remember:

1. **`confirmSelect` before publishing; wait per channel.**
2. **`waitForConfirms`/`waitForConfirmsOrDie` are simple but do not identify which individual events failed.**
3. **Sequence numbers + `multiple` + outstanding map** enable per-publish ACK/NACK classification.
4. **Timeouts and disconnects = UNKNOWN**, not definitive NACK.
5. **Publisher confirm ACK does not replace mandatory returns or consumer ACK.**
6. **Outbox, retries with stable event IDs, and consumer idempotency** enable safe recovery on partial batch success.
7. **Batch size, timeouts, and in-flight limits** must be empirically tuned for your queue type, message size, and RabbitMQ cluster health.

This forms the foundation for building a reliable **publisher → exchange → binding → queue → consumer** flow combining publisher confirms, consumer acknowledgements, retry/DLX, quorum queues, backpressure, security, and cluster operations.

### References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Publisher Confirms: Tutorial Seven (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [RabbitMQ — Publishers: Unroutable Messages, Returns and Reliability](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Java Client API Guide: Publishing and Recovery](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template-confirms.html)
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)

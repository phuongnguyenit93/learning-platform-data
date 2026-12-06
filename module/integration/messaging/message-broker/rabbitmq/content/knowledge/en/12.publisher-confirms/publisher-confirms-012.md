# Choosing a Confirmation Mechanism Based on Safety and Performance Requirements in RabbitMQ

## 1. Why Must You Choose a Confirmation Mechanism?

In an asynchronous system, calling `basicPublish(...)` without throwing an exception **is not enough to conclude** RabbitMQ received and persisted the message as required. Data may still sit in a socket buffer, the broker may not have flushed to disk, a queue may miss it due to misrouting, or the connection may drop before the publisher learns the outcome.

RabbitMQ provides **publisher confirms** so sending applications know how far the broker processed a publish attempt. Yet there are three usage patterns with different trade-offs:

1. **Wait for confirm after each message:** simple, easy to reason about; throughput is usually low.
2. **Send in batches then wait for confirms:** better throughput, though on batch errors it is hard to tell which individual messages succeeded using only an aggregate wait API.
3. **Process confirms asynchronously with correlation:** high throughput and per-message failure visibility; requires more complex state management, timeouts, backpressure, and recovery.

The point of this lesson is **choosing the right solution for your target safety and performance**, not merely learning how to call each API.

This lesson sits in the **Publisher Confirms** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. It places publisher confirms within the full path **publisher → exchange → binding → queue → consumer**, with Java client and Spring AMQP examples, alongside consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

### Expected Outcomes

After this lesson, you can:

- Accurately describe **publisher confirm ACK/NACK, timeouts, `basic.return`**, and unknown states.
- Select a confirm model based on **publish rate, throughput, p95/p99 latency, business criticality, duplicate tolerance, and operational cost**.
- Distinguish **broker responsibility transfer**, **routing to queues**, and **consumer processing success**.
- Estimate pending ACK counts and configure appropriate in-flight limits.
- Write Java client code for per-message waiting and async confirms; configure Spring `RabbitTemplate`/`CorrelationData`.
- Define recovery steps after NACKs, returns, timeouts, and channel loss without confusing "unknown" with "unsent."
- Build a pre-production testing and benchmarking checklist.

> **Scope:** This lesson explains RabbitMQ with AMQP 0-9-1. Publisher confirms are a RabbitMQ confirmation mechanism; do not assume identical commands apply to the Stream Protocol or AMQP 1.0.

## 2. What Can Publisher Confirms Protect?

A normal AMQP channel publishes asynchronously; the broker sends no per-`basic.publish` success response by default. To receive publisher confirms, enable confirm mode **once per channel**:

```java
Channel channel = connection.createChannel();
channel.confirmSelect();
```

Afterward, RabbitMQ emits `basic.ack` (publisher confirm ACK), or in certain error cases `basic.nack`, on that channel.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant X as Exchange
    participant Q as Queue
    participant C as Consumer
    P->>X: basic.publish(exchange, routingKey, body)
    X->>Q: Route by binding
    Q-->>X: Accepted per queue semantics
    X-->>P: Publisher confirm ACK
    Q-->>C: Delivery
    C->>C: Process + commit DB
    C->>Q: Consumer basic.ack
```

Distinguish three questions:

| Question | Mechanism That Helps Answer | Cannot Be Inferred |
| --- | --- | --- |
| Did the broker process the publish successfully? | **Publisher confirm ACK/NACK** | Consumer finished business logic |
| Was the message not dropped due to **missing bindings**? | **`mandatory=true` + publisher returns**, or alternate exchange monitoring | Every consumer committed to DB |
| Did the consumer process and acknowledge the delivery? | **Consumer ACK** and application state | End-to-end transaction from publisher to consumer is exactly-once |

### 2.1. Publisher ACK and Consumer ACK Are Two Different Flows

Both share the protocol frame name `basic.ack`, yet direction and meaning are completely different:

- **Broker → publisher:** Confirms one or more publish attempts.
- **Consumer → broker:** Confirms one or more deliveries processed by the consumer.

**Never use publisher confirms in place of consumer acknowledgements.** Even after the publisher receives ACK, the consumer can still fail, requeue, or dead-letter.

### 2.2. Broker ACK Across Queue Types

RabbitMQ confirms a routed message once target queues accept it per queue rules:

- For **persistent messages** sent to a **durable queue**, ACK relates to durable persistence per broker storage mechanics.
- For **quorum queues**, the leader requires a majority of replicas (quorum) to accept/confirm per replication mechanics.
- When a message routes to **multiple queues**, confirm reflects acceptance across the relevant targets, not just one queue the publisher cares about.
- If **no queue receives it** due to a missing binding, the broker can still **ACK the processed publish**, rather than NACKing merely because of `NO_ROUTE`.

These describe ACK semantics—they **do not promise zero data loss** if underlying storage/clusters are destroyed or topology is deleted. Pair confirms with durability, backups, and proper operations.

## 3. Before Picking an API: Clarify Safety Requirements

Start from **the business impact of losing vs. duplicating a message**, rather than starting from library features.

| Flow Type | Consequence of Missing Message | Consequence of Duplicate | Protection Direction |
| --- | --- | --- | --- |
| Regenerable logs/telemetry | Low or partial loss acceptable | Usually low | Confirms optional per budget; monitor sampling/loss |
| Email/notifications | Missed notification | Duplicate sends annoy users | Confirms + state tracking, idempotent send |
| `orders.created` to Billing | Missing invoice | Could create two invoices | Outbox + confirms + returns + consumer dedupe |
| Payment capture command | Very high | Very high | State machine, idempotency keys, confirms, reconciliation |
| Audit/compliance events | High | Duplicates handleable with IDs | Durable data source, confirms, retention, replay |
| Bulk cache invalidation | Usually regenerable | Usually acceptable | Batch confirms/async per latency requirements |

**Some streams tolerate occasional lost events; most business workflows do not.** However, enabling confirms alone never guarantees exactly-once processing: the client can lose an ACK after broker acceptance and resend the event; consumers must handle duplicates via a stable event ID.

### 3.1. Three Guarantee Levels to State in Designs

1. **Best effort:** attempt to send, log errors, may drop messages on connection failure. Valid only when data loss is acceptable.
2. **Broker-confirmed at-least-once publishing:** retain source data to retry until ACK/required routing conditions are met; accept potential duplicates.
3. **Business-level reliable processing:** add an outbox, consumer manual ACK after commit, idempotency, DLQ/retries, business confirmations, or reconciliation.

Choose **level 2 or 3** for critical data; "wait per message vs. async" is purely **how you implement publisher-level protection**.

## 4. Three Confirm Usage Patterns: Core Decision Table

| Criterion | Per-Message Wait | Batch Wait | Asynchronous Confirms |
| --- | --- | --- | --- |
| Typical Java API | `basicPublish` then `waitForConfirmsOrDie` | Publish N messages then `waitForConfirms` | `addConfirmListener` + `getNextPublishSeqNo` |
| Wait style | Blocks after each publish | Blocks per batch | Callbacks, non-blocking per publish |
| Complexity | **Low** | **Medium** | **Higher** |
| Potential throughput | Lowest under high RTT | Better | Typically highest when built well |
| First-message publish latency | Awaits ACK immediately | May wait for full batch + ACK | No fixed batch-flush delay |
| Identify which event NACKed | Easy to isolate with one outstanding | **Insufficient** from batch wait result alone | Yes, by sequence |
| Timeout handling | Still needs idempotent retry | Many events become UNKNOWN | Classify individual events by deadline |
| In-flight state | Minimal | Holds batch in RAM | Bounded outstanding map |
| Parameters to tune | Confirm timeout | Batch count/bytes/age + timeout | Max in-flight + callbacks + timeout |
| Best fit | Low publish volume, simple setups | Small/medium synchronous batches, rare errors | High-volume production traffic, outbox publishers |
| Primary drawback | Frequent network round-trips | Partial failures/timeouts hard to reconcile | Race conditions, recovery, memory/backpressure |

**Short conclusion:** Safety does not follow "more async = less safe" or "more sync = guaranteed." Safety stems primarily from **durable publish state, correlation, UNKNOWN handling, and idempotency**. All three patterns can be reliable when designed properly; the main difference is **the trade-off between throughput and complexity**.

## 5. Option A — Waiting for Confirm After Each Message

### 5.1. Execution Flow

```mermaid
sequenceDiagram
    participant P as Java publisher
    participant R as RabbitMQ
    P->>R: publish A
    R-->>P: confirm ACK A
    P->>R: publish B
    R-->>P: confirm ACK B
    P->>R: publish C
    R-->>P: confirm ACK C
    Note over P: No pipelining B before A is ACKed
```

One thread **waits** for A's confirmation before sending B. When RTT or disk/replication time is significant, cumulative wait times create a bottleneck.

### 5.2. Java Client — Runnable Example

Java 17+ example using `com.rabbitmq:amqp-client` and RabbitMQ on `localhost:5672`. The lab queue and exchange use random names so production topology is untouched.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class IndividualConfirmDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection =
                     factory.newConnection("individual-confirm-lab");
             Channel channel = connection.createChannel()) {

            String exchange = "lab.individual."
                    + UUID.randomUUID().toString().replace("-", "");
            String queue = channel.queueDeclare(
                    "", false, true, false, null).getQueue();

            channel.exchangeDeclare(
                    exchange, BuiltinExchangeType.DIRECT, false);
            channel.queueBind(queue, exchange, "orders.created");

            channel.confirmSelect();

            for (int i = 0; i < 10; i++) {
                String eventId = "evt-individual-" + i;
                byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                        .getBytes(StandardCharsets.UTF_8);

                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("application/json")
                                .build();

                channel.basicPublish(
                        exchange, "orders.created", true,
                        properties, body);

                // Only one publish is outstanding at a time here.
                channel.waitForConfirmsOrDie(5_000);

                System.out.println("Broker confirmed: " + eventId);
            }

            channel.exchangeDelete(exchange);
        }
    }
}
```

**Behavior:** Every `basicPublish` is followed by a wait. When `waitForConfirmsOrDie` returns normally, the channel's outstanding publish was ACKed by the broker. If the wait throws an exception, **never infer the message definitely missed the broker**: timeouts or connection loss can leave outcomes unknown.

**Lab limitations:**

- Queue is temporary and non-durable; confirms do not make messages survive broker restarts on their own.
- `mandatory=true` is set, yet the example lacks a return listener because lab routing is fixed. Production needs returns when queue delivery is required.
- No outbox; the example illustrates the wait mechanism, not a complete safety pipeline.

### 5.3. When Should You Choose This?

Per-message waiting makes sense when:

- Emitting only a few messages per user action or admin task.
- Simplicity, readability, and failure isolation matter more than throughput.
- The next send **genuinely depends** on the prior send's outcome.
- The team lacks capacity to operate a monitored async tracker and retry pipeline.
- Measured latency/throughput already meets SLOs.

**Unsuitable** when publishing tens of thousands of events/minute over links with noticeable RTT: sequential waiting dominates payload preparation time.

## 6. Option B — Batch Send Then Wait Together

### 6.1. Execution Flow

```mermaid
sequenceDiagram
    participant P as Java publisher
    participant R as RabbitMQ
    P->>R: publish A
    P->>R: publish B
    P->>R: publish C
    R-->>P: ACK A / ACK B
    R-->>P: ACK C
    Note over P: waitForConfirms after publishing entire batch
```

Sending multiple messages ahead of time amortizes network/disk wait overhead. RabbitMQ may emit individual or cumulative confirms, and ACK timing need not strictly match publish order.

### 6.2. Java Client — Batch Barrier

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;

import java.nio.charset.StandardCharsets;
import java.util.List;

public class BatchConfirmExample {
    // Fragment: channel is open, exchange exists,
    // events carry durable eventIds in an outbox.
    public static boolean publishBatch(
            Channel channel, List<String> eventIds) throws Exception {

        // Caller already invoked channel.confirmSelect() ONCE
        // before the first batch on this channel.

        for (String eventId : eventIds) {
            byte[] body = eventId.getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .build();

            channel.basicPublish(
                    "orders.events", "orders.created",
                    true, properties, body);
        }

        // Wait for confirms of outstanding publishes on the channel.
        return channel.waitForConfirms(10_000);
    }
}
```

Returning `true` means outstanding publishes received confirm ACK. Returning `false` means **at least one publish was NACKed**, not all of them. On timeout/connection failure, **part of the batch may be UNKNOWN**.

**Crucial caveats:** This snippet registers no return listener; `true` alone is insufficient if contracts require a specific queue to receive messages. Also, call `confirmSelect` once per channel in confirm mode, never before every batch.

### 6.3. A Batch Is Not an Atomic Transaction

Suppose a batch contains:

```text
Publish sequence   1   2   3   4   5
Event ID           A   B   C   D   E
Confirm            A   A   N   ?   ?
```

Where `A` = ACK, `N` = NACK, `?` = unknown (timeout/disconnect).

Never write:

```java
// ANTI-PATTERN: Unsure which messages ACKed; risks duplicates.
if (!channel.waitForConfirms(10_000)) {
    retryAllEvents(batch);
}
```

Retrying the whole batch can deliver events A and B a second time. To retry selectively per event, use **confirm callbacks + a sequence map**, or at minimum **outbox + idempotent consumer** to tolerate duplicates.

### 6.4. When Should You Choose This?

Batch barriers fit when:

- A batch job emits a bounded set of messages.
- Blocking the thread at batch boundaries is acceptable.
- Higher throughput than per-message is needed without extreme async streaming complexity.
- Durable source data exists for reconciliation on batch failure.
- Retries remain safe despite potential duplicates.

**Avoid inflating batch sizes excessively.** Huge batches produce large numbers of outstanding events and UNKNOWN states on channel loss, while forcing early events in the batch to wait longer before flushing.

## 7. Option C — Asynchronous Publisher Confirms

### 7.1. Core Mechanism: Publish Sequence + Outstanding Map

A channel in confirm mode assigns publish sequence numbers starting from 1. Before each publish, the Java client exposes:

```java
long seq = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, key, true, properties, body);
```

Store the association:

```text
(channel generation, publishSeqNo) → eventId / attemptId
```

When RabbitMQ responds:

- `basic.ack(tag=12,multiple=false)` → confirms publish #12.
- `basic.ack(tag=12,multiple=true)` → confirms **all still-outstanding publishes with sequence ≤ 12** on that channel.
- `basic.nack(tag=12,multiple=false/true)` → negative confirm for one or more outstanding publishes.
- Timeout/channel loss → unconfirmed publishes become **UNKNOWN**.

**Publish sequences are not consumer delivery tags**, not system-wide event IDs, and hold no meaning across different channels.

### 7.2. Load-Bounded Async Architecture

```mermaid
flowchart LR
    DB["Outbox / durable event source"] --> P["Publisher thread"]
    P --> SEM["Max in-flight credit"]
    SEM --> R["RabbitMQ"]
    R -->|"ack/nack + multiple"| CB["Confirm callback"]
    CB --> M["Outstanding map<br/>seq → eventId"]
    M --> STORE["Completion worker<br/>update outbox"]
    STORE -->|"retry with backoff"| DB
```

Confirm callbacks must stay **short and non-blocking**; offload DB writes and retries to a separate worker backed by a bounded queue. When outstanding hits the cap, the publisher **stops taking new work** or awaits credit rather than buffering messages endlessly in RAM.

### 7.3. Java Client — Tracked and Bounded In-Flight Async Example

This example keeps one channel driven by a single publisher thread, capped at 16 unconfirmed messages. It separates `ACKED`, `NACKED`, and `UNKNOWN`, while flagging `returned` if the broker sends `basic.return`.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public class BoundedAsyncConfirmDemo {
    enum Outcome { PENDING, ACKED, NACKED, UNKNOWN }

    static final class Pending {
        final String eventId;
        final long sequence;
        final AtomicReference<Outcome> outcome =
                new AtomicReference<>(Outcome.PENDING);
        final AtomicBoolean returned = new AtomicBoolean(false);
        final CompletableFuture<Outcome> completion =
                new CompletableFuture<>();

        Pending(String eventId, long sequence) {
            this.eventId = eventId;
            this.sequence = sequence;
        }
    }

    static void handleConfirm(
            ConcurrentNavigableMap<Long, Pending> outstanding,
            Semaphore credit, long tag, boolean multiple, boolean ack) {

        // Remove exact still-outstanding publishes before releasing credit.
        if (multiple) {
            for (Map.Entry<Long, Pending> entry
                    : outstanding.headMap(tag, true).entrySet()) {
                Pending p = entry.getValue();
                if (outstanding.remove(entry.getKey(), p)) {
                    Outcome result = ack ? Outcome.ACKED : Outcome.NACKED;
                    p.outcome.compareAndSet(Outcome.PENDING, result);
                    p.completion.complete(result);
                    credit.release();
                }
            }
        } else {
            Pending p = outstanding.remove(tag);
            if (p != null) {
                Outcome result = ack ? Outcome.ACKED : Outcome.NACKED;
                p.outcome.compareAndSet(Outcome.PENDING, result);
                p.completion.complete(result);
                credit.release();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        // Exchange and queue/binding must be provisioned beforehand.
        List<String> eventIds = List.of(
                "evt-1001", "evt-1002", "evt-1003",
                "evt-1004", "evt-1005");

        try (Connection connection =
                     factory.newConnection("bounded-async-confirm");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();

            final Semaphore credit = new Semaphore(16);
            final ConcurrentNavigableMap<Long, Pending> outstanding =
                    new ConcurrentSkipListMap<>();
            final Map<String, Pending> byEventId =
                    new ConcurrentHashMap<>();
            final List<Pending> attempted = new ArrayList<>();

            channel.addConfirmListener(
                    (tag, multiple) -> handleConfirm(
                            outstanding, credit, tag, multiple, true),
                    (tag, multiple) -> handleConfirm(
                            outstanding, credit, tag, multiple, false));

            channel.addReturnListener(
                    (code, reason, exchange, routingKey, props, body) -> {
                        Pending pending =
                                byEventId.get(props.getMessageId());
                        if (pending != null) {
                            pending.returned.set(true);
                        }
                        // Callback updates state only; no slow I/O.
                    });

            // ONE thread owns getNextPublishSeqNo + basicPublish.
            for (String eventId : eventIds) {
                if (!credit.tryAcquire(10, TimeUnit.SECONDS)) {
                    System.err.println("Backpressure timeout");
                    break;
                }

                long seq = channel.getNextPublishSeqNo();
                Pending pending = new Pending(eventId, seq);

                // Register before publishing so fast callbacks aren't missed.
                outstanding.put(seq, pending);
                byEventId.put(eventId, pending);
                attempted.add(pending);

                AMQP.BasicProperties props =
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
                            true, // mandatory: receive basic.return if unroutable
                            props, body);
                } catch (Exception sendError) {
                    // Cannot tell whether broker received publish.
                    if (outstanding.remove(seq, pending)) {
                        pending.outcome.compareAndSet(
                                Outcome.PENDING, Outcome.UNKNOWN);
                        pending.completion.complete(Outcome.UNKNOWN);
                        credit.release();
                    }
                    System.err.println("Publish uncertain: " + eventId);
                    break;
                }
            }

            CompletableFuture<?>[] confirmations = attempted.stream()
                    .map(p -> p.completion)
                    .toArray(CompletableFuture[]::new);

            try {
                CompletableFuture.allOf(confirmations)
                        .get(15, TimeUnit.SECONDS);
            } catch (java.util.concurrent.TimeoutException timeout) {
                System.err.println("Some confirms still unknown");
            }

            // After deadline, close session: mark remaining as UNKNOWN.
            // Production must synchronize lifecycle with callbacks/reconnect.
            for (Pending p : attempted) {
                if (outstanding.remove(p.sequence, p)) {
                    p.outcome.compareAndSet(
                            Outcome.PENDING, Outcome.UNKNOWN);
                    p.completion.complete(Outcome.UNKNOWN);
                    credit.release();
                }
            }

            for (Pending p : attempted) {
                Outcome result = p.outcome.get();
                boolean unroutable = p.returned.get();

                System.out.println(p.eventId + " seq=" + p.sequence
                        + " confirm=" + result
                        + " returned=" + unroutable);

                // Production:
                // ACKED && !returned → confirmed per routing contract
                // ACKED && returned  → ROUTING_FAILED
                // NACKED             → controlled retry
                // UNKNOWN            → retry/reconcile, duplicates possible
            }
        }
    }
}
```

**Key points of the example:**

1. `Semaphore(16)` caps outstanding publishes, **not consumer prefetch**.
2. Read publish sequence and insert the outstanding entry **before** `basicPublish`.
3. `multiple=true` removes only **still-outstanding** entries with seq ≤ tag.
4. Confirm callbacks run on a dispatcher thread; use thread-safe collections and update state only.
5. On `basic.return`, mark `returned` by `messageId`. A confirm ACK alongside a return **is not routing success**.
6. On disconnect before confirm, unsettled outcomes are **UNKNOWN**, never definitive NACK.
7. After reconnect, the new channel gets a new sequence namespace; never match callbacks from the new channel against the old map.

**Demo scope:** Lacks an outbox database, retry worker, per-message deadline watchdog, and full graceful shutdown. The end only prints logs; production must persist outcomes durably. The code also assumes `eventId` is unique for the tracked emission and that the exchange/binding exist. Never use this lab code to emit live payment events without adding those safeguards.

### 7.4. When Should You Choose Async?

Prefer async when:

- Message volume is large, publishing is continuous, and blocking must be minimized.
- You need per-event visibility into ACK/NACK/return/timeout.
- The team can operate correlation state, outbox, retries, and alerting.
- In-flight limits, heap/worker bounds, and reconnect recovery can be enforced and tested.
- End-to-end SLAs require high throughput while keeping stable event IDs for deduplication.

**Do not choose async solely because it is "fastest"** if a service sends 10 events/day and the team lacks procedures for UNKNOWN states, callbacks, and idempotency.

## 8. A Practical Decision Tree

```mermaid
flowchart TD
    A["Flow needs to send messages?"] --> B{"Is message loss<br/>acceptable?"}
    B -->|"No"| O["Design outbox, returns,<br/>confirms, idempotency"]
    B -->|"Bounded tolerance"| C{"High throughput/latency<br/>demands?"}
    O --> C
    C -->|"Low"| S["Wait per publish<br/>simple, easy to verify"]
    C -->|"Medium, batched"| T["Send in batches<br/>wait at confirm barrier"]
    C -->|"High, continuous"| U["Async confirms<br/>bounded in-flight + correlation"]
    S --> V["Measure p95/p99, errors, retries"]
    T --> V
    U --> V
    V --> W{"Meets SLA &<br/>recovery tests?"}
    W -->|"Not yet"| A
    W -->|"Yes"| Z["Deploy with monitoring"]
```

**Decision order:** Data source/reliability first; confirm waiting mechanism second; benchmarks and fault tests last. Confirm mechanisms never replace end-to-end message delivery design.

### 8.1. Choosing by Concrete Scenario

| Scenario | Starting Option | Why? |
|---|---|---|
| Admin script sending 5 config updates/day | Per-message wait | Simple, low traffic |
| REST API emitting a command after critical action | Outbox + worker; worker can start with per-event wait | Avoids blocking main transaction, keeps retry source |
| Batch ETL 2,000 events/hour | Batch confirms with outbox/IDs | Adequate performance, easy to run if reconciliation cost is acceptable |
| Order Service 20,000 events/minute | Async confirms + bounded credit + outbox | Cuts blocking, tracks individual events |
| Audit must persist every single event | Pick confirm style by load; **mandatory** durable source + returns/routes + dedupe | Safety does not come from sync vs. async |
| Many very large messages | Byte-capped batches or small async credits | Limits heap and in-flight bytes |
| Quorum queue ACKs slowly under load | Async/batch with moderate in-flight + cluster monitoring | Never inflate batches endlessly to mask incidents |

## 9. Safety: Confirm ACK Does Not Mean "Reached the Right Queue"

### 9.1. `mandatory=true` and `basic.return`

Publish:

```java
channel.basicPublish(
        "orders.events", "orders.missing",
        true, // mandatory
        properties, body);
```

If the exchange exists yet no queue matches and no alternate exchange routes it:

- The broker sends `basic.return` with a reason such as `NO_ROUTE` back to the publisher.
- Afterward, the broker can still send a **publisher confirm ACK**.
- **Return = routing failure**, not confirm NACK.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    P->>R: basic.publish(mandatory=true, wrong key)
    R-->>P: basic.return(NO_ROUTE, payload)
    R-->>P: publisher confirm ACK
    Note over P: Never treat this ACK as<br/>entering the business queue
```

**Formula for evaluating send success under a contract requiring queue delivery:**

```text
broker confirm ACK
AND not returned as unroutable
AND topology/alternate-exchange properly designed
→ confirms broker/routing per contract.

DO NOT infer: consumer completed business logic.
```

Note: If an **alternate exchange** routed the message to a backup queue, no return may fire; monitor the backup queue to detect events **missing the primary route**.

### 9.2. What Publisher Confirms Do Not Solve

| Incident | Are Confirms Enough? | Complementary Mechanism |
|---|---|---|
| Exchange does not exist | **No** | Channel shutdown/error handling, provisioning |
| Routing key matches no binding | **No** | `mandatory` returns / alternate exchange |
| Consumer not running | **No** | Queue Ready/Unacked metrics, alerts |
| Consumer crashes between commit and ACK | **No** | Consumer idempotency + redelivery |
| Invalid schema at consumer | **No** | Validation, nack/DLX/DLQ |
| Producer DB commits yet never publishes | **No** | Transactional outbox |
| Broker received yet confirm was lost | **No** | `UNKNOWN` → retry with stable `eventId` |
| Quorum lacks majority / storage alarm | Confirms may time out/slow down | Cluster health, capacity, retry policy |
| Queue accidentally deleted after confirm | **No** | Permissions, IaC, backups, runbooks |

## 10. Data Persistence Mechanics: Persistent, Durable, Classic, and Quorum

For critical events, confirm model choice must align with the **storage model**:

### 10.1. Durable Queue and Persistent Message

```java
// Durable queue provisioned beforehand.
channel.queueDeclare(
        "billing.orders.q", true, false, false, null);

// Persistent message.
AMQP.BasicProperties props =
        new AMQP.BasicProperties.Builder()
                .deliveryMode(2)
                .contentType("application/json")
                .messageId("evt-1001")
                .build();
```

- `durable=true` preserves queue definitions across broker restarts per RabbitMQ semantics.
- `deliveryMode=2` marks messages as persistent.
- Publisher confirms tell the publisher the broker **accepted/persisted** per queue properties, rather than just knowing the client wrote to a socket.

Even then, catastrophic physical faults, queue deletion, TTL/max-length policies, operational mistakes, and other limits still require management.

### 10.2. Quorum Queues

With quorum queues, the broker requires a quorum of replicas to accept the message per RabbitMQ semantics before confirming. This strengthens durability and node-failure tolerance, while tying confirm latency to replication and cluster health.

**False statement:** "With quorum queues, confirms aren't needed." If a publisher does not know which events the broker accepted, it still lacks accurate send status after network failures.

**Also false:** "Increasing batch size to 10,000 fixes a quorum lacking majority." When quorum is unavailable, publishes block/time out; raising outstanding counts only amplifies indeterminate messages and resource consumption.

### 10.3. Choosing by Requirements

- Short-lived, low-risk, regenerable messages → classic queue or fitting topology, confirms per budget.
- Critical business events → durable topology, persistent messages, confirms, queue type matching availability/durability needs.
- Quorum when needing replicated durable queues and accepting majority/leader costs; factor in disk, network, and node topology.
- Never try to "solve all durability" with a single queue flag or wait method.

## 11. Estimating Throughput and Pending Publish Counts

### 11.1. Wait Style Determines How Many Messages Can Pipeline

Assume a confirm barrier takes ~**20 ms** (an illustrative number only to understand mechanics):

- Waiting per message on one thread: 1 message / 20 ms ≈ **50 messages/second**, excluding processing.
- Waiting on a batch of 100 messages: amortizes barrier wait over 100 messages, though publish time, broker storage, and networking still apply.
- Async: keeps sending while credit lasts; ACKs/NACKs arrive independently of the sending thread.

**Never treat this math as a production benchmark.** RabbitMQ batches fsync/replication, confirm latency follows a distribution, and results vary by queue type, RTT, CPU, and message size. Measure real numbers on your own infrastructure.

### 11.2. Little's Law for Estimating In-Flight

A useful approximation in steady state:

```text
Outstanding ≈ PublishRate × AverageConfirmLatency
```

Example:

```text
PublishRate            = 500 message/s
AverageConfirmLatency  = 0.08 s

Outstanding ≈ 500 × 0.08 = 40 messages
```

This shows that to sustain 500 messages/s when confirms average 80 ms, the publisher needs capacity for **about 40 pending publishes**. Add headroom for p95/p99, never growing unbounded.

### 11.3. Bound by Bytes, Not Only Message Count

```text
MAX_INFLIGHT_MESSAGES = 500
MAX_INFLIGHT_BYTES    = 16 MiB
MAX_BATCH_WAIT        = 50 ms
MAX_CONFIRM_WAIT      = deadline matching p99 + outage policy
```

These values are **starting points for load testing**, not universal RabbitMQ thresholds. If average payload size is 1 MiB, 500 pending messages can consume significant RAM even though the message count looks modest.

Limits to consider:

| Limit | What Does It Protect? |
|---|---|
| In-flight message count | Count of events with uncertain outcomes |
| In-flight bytes | Heap/network pressure from large payloads |
| Batch max size | Blast radius on timeout/failure |
| Max batch age | Latency of the first event in a batch |
| Confirm timeout | Unusually long hangs |
| Retry rate/budget | Prevents retry storms when broker fails |
| Outbox backlog/age | End-to-end SLA when publishing slows |

## 12. Spring AMQP: Correlated Confirms and Returns

In Spring Boot with `spring-boot-starter-amqp`, enable publisher confirms and returns:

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

**Requirement:** Must use a `CachingConnectionFactory` properly configured with correlated confirms/returns. `RabbitTemplate` does not turn an ordinary `convertAndSend` into a blocking ACK unless you await the future or use callbacks.

### 12.1. `CorrelationData` Per Publish Attempt

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

public class SpringConfirmOnce {
    private final RabbitTemplate template;

    public SpringConfirmOnce(RabbitTemplate template) {
        this.template = template;
    }

    public boolean sendAndWait(String eventId, String json)
            throws Exception {

        // Correlation ID must only be unique per publish attempt.
        CorrelationData cd =
                new CorrelationData(eventId + "-" + UUID.randomUUID());

        template.convertAndSend(
                "orders.events", "orders.created",
                json, cd);

        CorrelationData.Confirm confirm =
                cd.getFuture().get(5, TimeUnit.SECONDS);

        // Broker ACK != guaranteed queue entry without returns check.
        return confirm.isAck();
    }
}
```

`sendAndWait` demonstrates awaiting confirm in Spring. **Never rely on this boolean alone as the final outcome** for critical events, because routing returns, timeouts, and outbox state must also be handled.

### 12.2. Configuring Callbacks to Catch Unroutable

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;
import jakarta.annotation.PostConstruct;

@Component
public class SpringPublishCallbacks {
    private final RabbitTemplate template;

    public SpringPublishCallbacks(RabbitTemplate template) {
        this.template = template;
    }

    @PostConstruct
    void setup() {
        template.setReturnsCallback(returned -> {
            System.err.println(
                    "UNROUTABLE exchange=" + returned.getExchange()
                    + ", key=" + returned.getRoutingKey()
                    + ", reason=" + returned.getReplyText());

            // Production: record eventId / ROUTING_FAILED status,
            // not merely logging.
        });

        template.setConfirmCallback((correlation, ack, cause) -> {
            if (!ack) {
                System.err.println("PUBLISH NACK: " + cause);
            }
            // Keep callback short; persist final state via separate worker.
        });
    }
}
```

**Note:** Each `RabbitTemplate` supports only one returns/confirm callback pair; avoid multiple components overwriting each other. To map returns accurately back to events, set `messageId` in message properties or use `CorrelationData`/returned properties per your framework version.

When both confirms and returns are enabled, Spring attaches the returned message to `CorrelationData` and ensures the returned property is set before the ACK future completes per framework mechanics. If `getReturn()`/`getReturned()` naming varies by version, check the exact Javadocs for your version; never write a return check against an unverified method name.

### 12.3. Waiting on Each Event's Future or Waiting for the Whole Batch

```java
List<CorrelationData> correlations = new ArrayList<>();

for (OutboxEvent event : batch) {
    CorrelationData cd = new CorrelationData(event.attemptId());
    correlations.add(cd);
    template.convertAndSend(
            "orders.events", event.routingKey(),
            event.payload(), cd);
}

CompletableFuture<?>[] futures = correlations.stream()
        .map(CorrelationData::getFuture)
        .toArray(CompletableFuture[]::new);

try {
    CompletableFuture.allOf(futures).get(10, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    // Only unfinished futures are UNKNOWN.
}

// Inspect per-correlation results; check ACK/NACK, returned, and errors.
// Do not treat the whole batch as an atomic transaction.
```

This is a **snippet** assuming `template`, `batch`, `OutboxEvent`, and imports are present. For production, handle per-event `convertAndSend` exceptions, persist `eventId`/`attemptId` durably, and configure converters/content-types matching your payloads.

## 13. Classifying Outcomes: What Is Safe to Retry?

This is a critical reference table for every confirm mechanism:

| Publisher Signal | Suggested State | Action |
| --- | --- | --- |
| Confirm ACK, not returned per contract | `BROKER_CONFIRMED` | Mark sent at broker layer; track consumer separately |
| Confirm NACK | `BROKER_NACKED` | Bounded retry from durable data source |
| `basic.return(NO_ROUTE)`, then confirm ACK | `ROUTING_FAILED` | Fix topology/routing key then replay |
| Timeout before confirm | `UNKNOWN` | Safe retry with same event ID; duplicates possible |
| Connection/channel lost mid-publish | `UNKNOWN` for attempted unconfirmed events | Reconnect, create fresh tracker, replay from outbox |
| Event never called publish | `NOT_ATTEMPTED` | Send first time; do not count as NACK |
| Publish to non-existent exchange | Channel error/`NOT_FOUND` | Fix provisioning/name; do not hot-retry |
| Permission error `ACCESS_REFUSED` | Config/security error | Fix permissions per least privilege |
| Confirm ACK yet consumer moves to DLQ | Publisher succeeded at broker layer | Handle DLQ/consumer separately |

### 13.1. Timeout Is an Indeterminate State

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant Q as Billing queue
    P->>R: Publish(eventId=evt-1001)
    R->>Q: Queue receives event
    R--xP: ACK lost over network
    Note over P: Timeout → UNKNOWN
    P->>R: Retry same evt-1001
    R->>Q: May receive second copy
    Note over Q: Consumer must dedupe by eventId
```

If you assume timeout means "broker definitely never received it" and generate a **new event ID**, the consumer can execute two side effects. Always **keep `eventId`** on retry, optionally incrementing `attemptId` to trace the new attempt.

### 13.2. Never Hot-Retry Every Error

- Broker short on disk/quorum → retry with backoff and cluster monitoring, without flooding millions in-flight.
- Wrong binding or exchange → fix topology first; immediate retries never create new queues.
- Missing `write` permission → fix ACL; retrying does not grant permissions.
- Outbox row already confirmed → never retry just because another item in the batch NACKed.
- `UNKNOWN` → accept duplicate possibility and rely on consumer idempotency.

## 14. Transactional Outbox and Consumer Idempotency

For business events like `orders.created`, the recommended architecture is:

```mermaid
flowchart TD
    API["Create Order"] --> DB["Single DB transaction:<br/>Order + outbox event"]
    DB --> W["Outbox publisher worker"]
    W --> R["RabbitMQ publish<br/>confirm + mandatory"]
    R --> CHECK{"Outcome"}
    CHECK -->|"ACK and valid route"| SENT["Mark BROKER_CONFIRMED"]
    CHECK -->|"NACK"| RETRY["Retry with backoff"]
    CHECK -->|"NO_ROUTE"| FIX["Fix topology,<br/>replay later"]
    CHECK -->|"Timeout"| UN["UNKNOWN, safe retry"]
    RETRY --> W
    FIX --> W
    UN --> W
    R --> C["Billing consumer"]
    C --> DEDUPE["Idempotent DB transaction"]
    DEDUPE --> ACK["Consumer ACK"]
```

### 14.1. Why Is an Outbox Needed?

If the API commits an Order in the database and crashes before publishing, publisher confirms **cannot help**, because no publish ever happened to confirm. Transactional outbox closes that gap by saving **the order and the event to emit in the same DB transaction**.

An outbox row can contain:

```text
eventId         = evt-1001
aggregateId     = ORD-1001
eventType       = order.created.v1
payload         = { ... }
status          = PENDING / IN_FLIGHT / ACKED / UNKNOWN / FAILED
attemptId       = evt-1001-attempt-3
createdAt       = ...
lastAttemptAt   = ...
nextRetryAt     = ...
```

The worker selects a batch via lease/claim, publishes, and writes outcomes. If the worker crashes after the broker receives the event but before the outbox records ACK, the row replays; **consumer idempotency** prevents repeating side effects.

### 14.2. Consumer Deduplication

For example, Billing stores `processed_events(consumer_name,event_id)` with a unique key inside **the same DB transaction** as invoice creation:

- If `eventId` is new: write invoice and processed event, commit, then consumer ACK.
- If `eventId` already exists: skip side effect, consumer ACK the new delivery.
- If DB fails: do not ACK early; handle via retry/DLX policy.

This achieves **at-least-once delivery + effectively-once business effect given idempotency**, rather than claiming RabbitMQ guarantees end-to-end exactly-once automatically.

### 14.3. NACKs and Batch Rollback

A 100-message batch with 99 ACKs and 1 NACK **cannot roll back the 99 messages already in the queue** simply from a batch-level error. The outbox must track per-event status or accept controlled duplicate replays.

## 15. Optimizing Does Not Mean Removing Limits

### 15.1. Controlling Publisher Rate

An async publisher with unbounded outstanding entries can suffer:

- Heap bloat from maps retaining events/bodies.
- Mass timeouts from stalled callbacks/executors.
- Large counts of `UNKNOWN` publishes after one connection loss.
- Downstream failures/retry storms from emitting too fast.
- Broker disk/memory alarms degrading publish intake.

Enforce a `Semaphore` or credit window on **outstanding message count**, and bound **bytes**, not just message count.

### 15.2. Channel Thread-Safety

The RabbitMQ Java client advises against sharing a `Channel` for **concurrent** publishing across multiple threads without strict synchronization. With confirms:

- `getNextPublishSeqNo()` must stay atomic with its `basicPublish`.
- A single publish owner/thread per channel keeps correlation clean.
- Multiple workers can use **multiple channels** on one connection, each with its own tracker.
- Confirm callbacks run on client-managed threads; never block them with DB I/O.
- Never republish directly inside a confirm callback; hand retries off to a publisher worker.

### 15.3. Client Recovery Does Not Auto-Republish

When a connection drops:

1. Mark unconfirmed publishes on the old channel as `UNKNOWN`.
2. Let the client/framework recover connection/channel/topology as configured.
3. Initialize fresh sequence mappings for the new channel.
4. Rely on the outbox to **republish** unfinished events per policy.
5. Monitor duplicates and consumer idempotency.

**Automatic connection recovery does not automatically resend unconfirmed publishes.**

## 16. Designing Benchmarks to Decide Based on Data

Never compare the three mechanisms using a single localhost run of a few dozen messages. Measure with representative queue types, payload sizes, and networks matching production.

### 16.1. Experiment Matrix

| Variable | Suggested Test Values |
|---|---|
| Confirm mechanism | Per-message, batch, async |
| Batch size | 1, 20, 100, 500 |
| Max in-flight async | 20, 100, 500 (per bytes/heap) |
| Payload | 1 KiB, 10 KiB, 256 KiB |
| Queue type | Classic/quorum matching production |
| Queue durability + message mode | Durable/persistent for safety benchmarks |
| Network | Localhost, LAN / realistic latency |
| Consumer behavior | Fast consumer, slow consumer, no consumer |
| Broker state | Healthy, backlogged, disk/cluster constrained |
| Failure injection | Network loss, client restart, bad binding, lost quorum in lab |

### 16.2. Mandatory Metrics to Measure

- `publish_throughput_messages_per_second`.
- `publisher_confirm_latency_p50_p95_p99`.
- `publisher_outstanding_count` and oldest pending age.
- `publisher_confirm_nack_count`.
- `publisher_confirm_timeout_count`.
- `publisher_return_no_route_count`.
- `outbox_backlog_size` and oldest event age.
- Publisher CPU, heap, GC, thread counts.
- Broker disk/memory alarms, queue Ready/Unacked, storage/quorum health.
- Retry/duplicate rate and **consumer business completion latency**.

These names are **application instrumentation suggestions**, not identical built-in metric names across all RabbitMQ exporters.

### 16.3. Load Testing Procedure

1. Verify exchanges, queues, bindings, and permissions before traffic.
2. Run a per-message wait baseline; measure throughput and p99 confirm latency.
3. Run batches with the same message count/payload/queue; measure batch throughput and wait impact.
4. Run async with bounded in-flight; verify the map never grows unbounded.
5. Vary one parameter at a time, e.g., batch size or max outstanding.
6. Test outages: kill client mid-publish, drop connections, broker failover in a lab environment.
7. Reconcile `eventId`s: source record count, broker-confirmed count, returned/`UNKNOWN` count, and consumer side-effect count.
8. Select the **simplest configuration meeting SLAs with safety margin**; record RabbitMQ/client versions, queue type, and cluster specs alongside benchmarks.

Never inject disruptive faults on a production cluster just to validate a confirm API.

## 17. Practical Selection Workflow for Three System Types

### 17.1. Small System, Low Event Rate

**Example:** Inventory admin emitting 20 updates/day.

- Mechanism: **per-message wait** or Spring `CorrelationData.getFuture().get`.
- Safety: if critical, still persist an outbox and enable mandatory/returns.
- Operations: per-event logging, sensible timeouts, capped retries.
- Optimization: skip complex async trackers if SLOs are already met.

### 17.2. Periodic Batch ETL

**Example:** A job aggregating 10,000 audit events nightly.

- Mechanism: **batch confirms** bounded by count/bytes/age.
- Safety: store source IDs and checkpoints/leases; never delete sources on batch timeout.
- Error handling: tolerate full/partial replays via idempotent consumers if not tracking per event.
- Operations: monitor job completion time, `UNKNOWN` counts, and backlogs.

If ETL emits across multiple channels for throughput, each channel owns its own sequences/tracker; **never treat one `waitForConfirms` as a barrier for the entire JVM**.

### 17.3. High-Load Event-Driven Commerce

**Example:** Order Service continuously emitting events for Billing, Shipping, and Audit.

- Mechanism: **async correlated publisher confirms**.
- Safety: transactional outbox, durable event IDs, mandatory/returns, consumer idempotency.
- Controls: max in-flight, max bytes, bounded completion queues, retry budgets.
- Broker: durable exchanges/queues per contract, persistent messages, and quorum queues where replication is needed.
- Operations: per-event/batch metrics, alerts on confirm latency, returns, outbox age, and DLQs.

**Invariant across all three cases:** For critical data, **durable emission sources and duplicate handling** matter far more than synchronous vs. asynchronous waiting.

## 18. Common Mechanism Selection Mistakes

| Flawed Design | Consequence | Alternative |
|---|---|---|
| "Async confirm is unsafe because it doesn't block" | Misses high-throughput mechanism | Use async + correlation + outbox + bounded in-flight |
| "Sync wait guarantees zero duplicates" | Timeouts still cause retry duplicates | Stable event ID + idempotent consumer |
| "Confirms on means Billing definitely got it" | Unroutable can still ACK | Mandatory returns / AE monitoring |
| "Durable queue means confirms aren't needed" | Publisher doesn't know if broker saved it | Persistent + confirms |
| "Quorum queues eliminate all timeouts" | Cluster/network faults still happen | Recovery + outbox, monitor majority |
| "Batch ACK failing means whole batch rolled back" | Retries duplicate already-ACKed events | Per-message outcomes or idempotency |
| "Timeout means broker rejected it" | Blind retries duplicate | `UNKNOWN`, safe retries |
| "Prefetch caps pending publishes" | Wrong flow-control mechanism | Separate max publisher in-flight |
| "One channel shared across all publish threads" | Corrupts sequence/event ID mapping | Explicit channel owner, separate trackers |
| "Callbacks can run slow DB transactions" | Stalls dispatch / triggers timeouts | Separate completion worker |
| "Bigger batch size is always better" | Inflates blast radius and RAM | Cap count/bytes/age |
| "Retry every exception immediately" | ACL/topology bugs never heal | Classify errors, backoff/circuit breaker |
| "RabbitMQ auto-republishes after reconnect" | Unconfirmed events silently skipped | Outbox replay |
| "Publisher ACK means consumer committed DB" | Hides DLQs/consumer failures | Track business processing separately |
| "Use consumer `deliveryTag` as publisher `eventId`" | Wrong tag scope | Stable `eventId` and channel publish sequence |

## 19. Scenario Exercises with Answers

**Q1.** A service publishes only 10 messages/day with generous latency SLOs. Should it build a complex async tracker right away?

**Answer:** Not necessarily. Per-message waiting is easy to implement and fast enough; if messages are critical, still keep an outbox, returns, and idempotency.

**Q2.** A publisher waits per message, confirm times out, and it retries the same event. Can two copies appear in the queue?

**Answer:** Yes. The broker may have received the publish before the confirm was lost. Keep `eventId` and deduplicate at the consumer.

**Q3.** A 100-event batch gets 1 NACK and 99 ACKs. Using only `waitForConfirms` returning `false`, can you tell which event NACKed?

**Answer:** No. Aggregate batch waits do not provide an exact list; use sequences/callbacks or tolerate safe idempotent retries.

**Q4.** An async publisher sends 50,000 messages with no outstanding limit while the broker slows down. Main risk?

**Answer:** Heap, pending map, `UNKNOWN` counts, callback backlogs, and retry storms spike. Enforce credit/message+byte limits.

**Q5.** A publisher gets a confirm ACK yet the message matched no binding. Can this happen?

**Answer:** Yes. Confirm ACK is not routing success; enable `mandatory` and handle `basic.return`, or monitor AEs/backup queues.

**Q6.** A publisher sends persistent messages to a quorum queue with confirms disabled. Does it know for sure the broker accepted them?

**Answer:** No. Queue durability gives the publisher no feedback upon disconnect; confirms are required.

**Q7.** A benchmark records `λ=400 msg/s` with average confirm latency `W=0.1 s`. Approximate average outstanding count?

**Answer:** Roughly **40 messages** (`L ≈ λ×W`), before adding p99 headroom.

**Q8.** Setting a 100 ms timeout solely because healthy queues average 20 ms ACKs. Is that safe?

**Answer:** Measure p95/p99 and load/quorum behavior first; too low a timeout causes false `UNKNOWN`s and needless retries.

**Q9.** Three publish threads share one channel and call `getNextPublishSeqNo` then `basicPublish` unsynchronized. What is the risk?

**Answer:** Sequences can attach to the wrong events; assign one owner per channel or synchronize properly.

**Q10.** Channel drops after publishing 10 events: 7 ACKed, 3 unconfirmed. How should you handle them?

**Answer:** Keep the 7 ACKs as confirmed, mark 3 `UNKNOWN`. Create a new channel/tracker and retry those 3 via outbox/idempotency.

**Q11.** Spring sets `publisher-confirm-type=correlated` and `publisher-returns=true`, yet `template.mandatory=false`. Will `NO_ROUTE` returns arrive as expected?

**Answer:** Not under mandatory return mechanics; enable `mandatory` for publishes requiring unroutable detection.

**Q12.** An event gets `basic.return(NO_ROUTE)` followed by publisher confirm ACK. Can the outbox mark it `BROKER_CONFIRMED`?

**Answer:** Not under a "must reach business queue" contract. Mark `ROUTING_FAILED`, fix bindings/topology, and replay.

**Q13.** Why do 1,000 publisher ACKs not prove 1,000 invoices were generated?

**Answer:** ACKs confirm broker-side publishing. Consumer processing/DB commits and delivery ACKs are a separate stage.

**Q14.** If an event has a 5 MiB payload, what happens when raising max outstanding from 100 to 10,000?

**Answer:** Massive memory/byte pressure, higher latency/GC, and huge `UNKNOWN` counts on disconnect. Bound by bytes as well as message count.

**Q15.** When is batch waiting a reasonable middle ground?

**Answer:** When workloads naturally emit batches, need higher throughput than per-message waits, can tolerate per-batch blocking, and have reconciliation/recovery mechanisms.

**Q16.** Can RabbitMQ send ACK for sequence 10 before ACK for sequence 9?

**Answer:** Confirm order can diverge from publish order in some scenarios. Never assume "ACK 10 ⇒ ACK 9" unless ACK 10 has `multiple=true` and earlier sequences are still outstanding.

**Q17.** A publisher has an outbox, yet the consumer is not idempotent. Is that safe enough?

**Answer:** No. When confirms are lost, outbox retries can place the same event in the queue twice; consumers must deduplicate.

**Q18.** A quorum queue lacks majority; should you raise batch size to 100,000 to make up throughput?

**Answer:** No. Restore cluster availability first, cap in-flight, and monitor timeouts and outbox backlogs.

## 20. Pre-Production Checklist

- **Are safety requirements stated:** how missing/duplicate messages impact the business, and is an outbox/replay source present?
- **Was the confirm mechanism chosen from measurements**, not assumptions that sync is safer or async is always faster?
- **Is `confirmSelect()` enabled** on the right Java channel, or correlated confirms in Spring?
- **Are `mandatory=true`/returns enabled** for contracts requiring queue delivery, plus alternate exchange monitoring if used?
- **Is `eventId` durable**, cleanly separating `eventId`/`attemptId`/publish sequence?
- **Are outcomes classified** as ACKED/NACKED/RETURNED/UNKNOWN/NOT_ATTEMPTED?
- **Are timeouts treated as non-NACK**, preserving sources for safe retries?
- **Is consumer idempotency enforced**, ACKing after commit with bounded retries/DLQs?
- **Is durability matched to requirements:** queue type, durable, persistent, quorum when needed?
- **Are in-flight count and bytes bounded**, with callbacks avoiding blocking DB/API calls?
- **Are channels never unsafely shared** for concurrent publishing, with per-channel/generation trackers?
- **Were slow brokers, connection drops, restarts, and channel shutdowns tested** in a lab?
- **Were throughput and p95/p99 confirm latency measured** with realistic payload sizes/networks/queue types?
- **Do metrics track returns, confirms, `UNKNOWN`, outbox age, retries, CPU/heap, disk/memory/quorum?**
- **Do runbooks exist** for misconfigured topology, broker congestion, outbox backlogs, and DLQ alerts?
- **Are least-privilege permissions, TLS, and secrets management enforced**, with no PII logged in payloads?

## 21. Summary

**Choosing publisher confirms based on safety and performance requirements is not a choice between "safe" and "fast."** Every option must sit inside a complete message-protection architecture.

- **Per-message waiting:** easy to implement and reason about, fits low frequencies; throughput is bounded by sequential waiting.
- **Batch waiting:** balances simplicity and performance; however, batches are non-atomic, so partial failures/timeouts require careful handling.
- **Async correlated confirms:** effective for high load and per-message classification; requires sequence tracking, bounded in-flight, timeout recovery, thread safety, and monitoring.

**No confirm waiting style automatically replaces** mandatory returns, durable topology, persistent messages, transactional outboxes, consumer acknowledgements, retries/DLX, quorum health, or idempotency.

For critical business systems, design **a durable emission source + publisher confirms + returns + `UNKNOWN` handling + consumer idempotency**, and then pick the **simplest synchronous/batch/asynchronous strategy that meets your measured SLOs**.

### References

- [RabbitMQ — Publisher Confirms, NACK, Ordering and Durability](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Tutorial 7: Reliable Publishing with Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [RabbitMQ — Publishers and Unroutable Messages](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Queues and Durability](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template-confirms.html)
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)

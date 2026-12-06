# Handling Asynchronous Confirms and Updating the Pending List in RabbitMQ

## 1. Context and Objectives

Order Service continuously emits `OrderCreated` and `OrderPaid` events to RabbitMQ. Calling `basicPublish` and waiting on `waitForConfirmsOrDie` for **each individual message** incurs network round-trip latency and broker disk/quorum persistence time on every send, sharply reducing throughput.

An effective solution is **asynchronous publisher confirms**:

1. Enable confirm mode on the publisher channel.
2. Register ACK/NACK callbacks before sending.
3. Record each publication in a **pending map** along with its sequence number and business ID.
4. Send consecutive publications without blocking for each confirm.
5. When the broker sends ACK/NACK, the callback locates and updates **the exact pending entries**.
6. On NACK/timeout/channel loss, hand off to a retry coordinator and outbox—**never retry directly inside the callback**.

This lesson belongs to the **Publisher Confirms** chapter in the RabbitMQ module, connecting to exchanges, queues, bindings, routing, and Java Client/Spring AMQP. It focuses on the asynchronous confirmation handling algorithm while clarifying its relationship with consumer acknowledgements, publisher returns, retries/dead-lettering, quorum queues, load limiting, security, and cluster operations.

After this lesson, you can:

- Distinguish publisher confirm ACK/NACK, mandatory `basic.return`, and consumer ACK.
- Use `confirmSelect()`, `getNextPublishSeqNo()`, and `addConfirmListener(...)`.
- Correctly handle `multiple=false` and `multiple=true` using an ordered concurrent map.
- Correlate confirmations with logical events and publication attempts.
- Avoid races between publishing, callbacks, timeouts, and connection recovery.
- Bound pending count/bytes to prevent OOM when the broker slows down.
- Use Spring `RabbitTemplate` and `CorrelationData` with `CompletableFuture`.
- Design an outbox, idempotent retries, observability, and verification labs.

> A publisher confirm tells you **the broker processed the publication under its semantics**. It does not prove the consumer finished business processing.

## 2. Placing Publisher Confirms in the AMQP Flow

~~~mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| X["Exchange"]
    X -->|"binding"| Q["Queue classic / quorum"]
    Q --> C["Consumer"]
    Q -.->|"publisher confirm ACK/NACK"| P
    C -.->|"consumer ACK/NACK"| Q
~~~

| Signal | Direction | Meaning | Does Not Guarantee |
| --- | --- | --- | --- |
| Publisher confirm `basic.ack` | Broker → publisher | Broker took responsibility for publication per queue/route | Consumer succeeded |
| Publisher confirm `basic.nack` | Broker → publisher | Broker could not take responsibility for publication | That no destination queue ever received it |
| `basic.return` | Broker → publisher | Mandatory publication did not route to a queue under applied rules | That confirm must be NACK |
| Consumer `basic.ack` | Consumer → broker | Delivery was acknowledged by consumer | DB/external API is definitely correct if handler ACKed wrongly |
| Consumer `basic.nack` | Consumer → broker | Consumer rejected a delivery | That publisher will receive a corresponding confirm NACK |

### 2.1. When Does the Publisher Receive an ACK?

RabbitMQ can ACK an unroutable publish after finishing routing evaluation; if `mandatory=true`, the broker sends `basic.return` **before** the publisher confirm ACK.

For persistent messages to a durable classic queue, confirms are affected by durable persistence per queue mechanics. For quorum queues, confirms also depend on quorum replicas accepting the publication. When an exchange routes to multiple queues, confirmation responsibility spans the destination queues, not merely the fastest one.

That is why confirm latency is not constant and pipelining multiple messages boosts throughput.

## 3. Enabling Confirm Mode with the Proper Scope

In the RabbitMQ Java Client:

~~~java
Channel channel = connection.createChannel();
channel.confirmSelect();

channel.addConfirmListener(
    (sequenceNumber, multiple) -> handleAck(sequenceNumber, multiple),
    (sequenceNumber, multiple) -> handleNack(sequenceNumber, multiple)
);
~~~

Here `handleAck` and `handleNack` are application-implemented methods. Callbacks receive two arguments: `long sequenceNumber` and `boolean multiple`.

Key points:

- Confirm mode belongs to the **channel**, not globally to the entire connection by default.
- Call `confirmSelect()` once when initializing the channel, not before every publish.
- Sequence numbers are scoped per **channel**; two channels can both see sequence `1`.
- A channel using confirm mode cannot simultaneously be in `tx.select` transaction mode.
- Confirms can arrive after multiple publishes, in batches, and must not be assumed to strictly follow send order.
- When creating a new channel after recovery, manage pending maps and sequences under a **new generation**.
- Maintain clear channel ownership; never arbitrarily call `basicPublish` concurrently from multiple threads on the same channel.

## 4. Why Is a Pending List Needed?

Suppose a publisher sends five messages with no confirms yet:

~~~text
publisher channel A
  seq=101 -> evt-A, attempt-a1
  seq=102 -> evt-B, attempt-b1
  seq=103 -> evt-C, attempt-c1
  seq=104 -> evt-D, attempt-d1
  seq=105 -> evt-E, attempt-e1
~~~

If a callback receives `ACK(sequence=103, multiple=true)`, the publisher must know which events `101`, `102`, and `103` belong to so it can update each event's outcome. Without a pending map, there is no way to tell which exact events the broker confirmed.

Each entry should store:

| Attribute | Role |
| --- | --- |
| `channelGeneration` | Prevent mixing confirms from old and new channels |
| `publishSeqNo` | ACK/NACK lookup key within the channel |
| `eventId` | ID of the **logical business event** |
| `attemptId` | Unique ID for **this specific publish attempt** |
| `exchange` and `routingKey` | Trace topology and mandatory returns |
| `publishedAtNanos` | Compute confirm latency and timeouts |
| `outboxId`/payload reference | Locate durable data if retry is needed |
| `brokerOutcome` | `PENDING`, `ACK`, `NACK`, `UNKNOWN` |
| `routingOutcome` | `RETURNED` or no return observed |

**The pending map is runtime memory** and does not replace a transactional outbox when an event must survive a publisher crash.

## 5. The `multiple` Flag: One Publication or a Range?

### 5.1. `multiple=false`

~~~text
Pending before: {11:A, 12:B, 13:C, 14:D}
ACK(sequence=13, multiple=false)
Pending after:  {11:A, 12:B, 14:D}
~~~

Only entry `13` was ACKed.

### 5.2. `multiple=true`

~~~text
Pending before: {11:A, 12:B, 14:D, 15:E}
ACK(sequence=14, multiple=true)
Pending after:  {15:E}
~~~

All **still-pending** publications with sequence `≤14` are confirmed, including non-contiguous sequences. `13`, which was confirmed individually earlier, is no longer in the map and is not counted again.

### 5.3. Callback Pattern Verification Table

| Pending Before | Callback | Pending After | Outcome to Record |
| --- | --- | --- | --- |
| `{1,2,3,4}` | ACK `(2,false)` | `{1,3,4}` | ACK 2 |
| `{1,3,4,5}` | ACK `(3,true)` | `{4,5}` | ACK 1,3 |
| `{4,5,6}` | NACK `(5,false)` | `{4,6}` | NACK 5 |
| `{4,6,7,8}` | NACK `(7,true)` | `{8}` | NACK 4,6,7 |
| `{8}` | ACK `(8,false)` | `{}` | ACK 8 |

**The most common bug is removing only the current sequence when `multiple=true`.** Entries already ACKed by the broker stay in the map, causing leaks, false timeouts, and erroneous retries.

## 6. The Right Data Structure: `ConcurrentSkipListMap`

The RabbitMQ Java tutorial recommends an ordered concurrent map:

~~~java
ConcurrentNavigableMap<Long, Pending> outstanding =
    new ConcurrentSkipListMap<>();
~~~

Benefits:

- Sequence keys are **sorted in ascending order**.
- `headMap(seq, true)` selects the exact subset with sequence **≤seq**, inclusive of `seq`.
- Safe between the publisher thread and confirm callback thread.
- Entries can be removed atomically with `remove(key, value)` to prevent double completion.
- Old entries can be scanned for timeouts if guarded by a race-safe state machine.

`ConcurrentHashMap` is also thread-safe, but lacks ordered range queries. Plain `HashMap` is unsafe under concurrent access by the publisher and callback threads.

### 6.1. Inclusive Range Syntax

~~~java
ConcurrentNavigableMap<Long, Pending> prefix =
    outstanding.headMap(sequenceNumber, true);
~~~

The `true` argument means **inclusive**. Passing `false` leaves behind the entry whose key equals `sequenceNumber`. When `multiple=false`, do not use `headMap`: just call `remove(sequenceNumber)`.

## 7. Registering the Entry Before Publishing

Safe order when a single thread owns the publisher channel:

~~~java
long sequence = channel.getNextPublishSeqNo();
outstanding.put(sequence, pending);
channel.basicPublish(exchange, routingKey, properties, body);
~~~

Register first because the broker can confirm rapidly. Reversing the order allows a callback to fire while the map **still lacks the entry**:

~~~text
WRONG:
  basicPublish(event A)
  broker ACKs event A
  callback remove(seq A) -> null
  pending.put(seq A, event A)
  => entry stuck forever

RIGHT:
  seq = getNextPublishSeqNo()
  pending.put(seq, event A)
  basicPublish(event A)
  broker ACKs event A
  callback remove(seq A) -> success
~~~

~~~mermaid
sequenceDiagram
    participant T as Publisher thread
    participant M as Pending map
    participant B as RabbitMQ
    participant C as Confirm callback
    T->>T: seq=getNextPublishSeqNo()
    T->>M: put(seq, attempt)
    T->>B: basic.publish
    B-->>C: basic.ack(seq, multiple)
    C->>M: remove matching entries
    C->>T: enqueue outcome for coordinator
~~~

### 7.1. A Channel Must Have a Coordinated Publish Order

Two threads calling `getNextPublishSeqNo()` and `basicPublish` on the same channel without serialization can **mismatch sequences and events** or trigger errors because `Channel` does not support concurrent publishing that way.

Solutions:

- A single publisher worker owns the channel and reads publish requests from a bounded queue; or
- A channel pool granting exclusive ownership during use.

**A concurrent map does not make the `Channel` object thread-safe.**

### 7.2. What If Publish Throws an Error?

If `basicPublish` throws an exception or the socket drops after the call starts, you cannot know whether the message reached the broker. **Mark UNKNOWN**, do not assume the broker rejected it. For critical events, retain the outbox row and retry idempotently.

## 8. Correct ACK/NACK Handling Algorithm

~~~java
void onConfirm(long sequence, boolean multiple, boolean ack) {
    if (multiple) {
        for (Map.Entry<Long, Pending> entry
                : new ArrayList<>(
                    outstanding.headMap(sequence, true).entrySet())) {
            if (outstanding.remove(
                    entry.getKey(), entry.getValue())) {
                recordOutcome(entry.getValue(), ack);
            }
        }
    } else {
        Pending one = outstanding.remove(sequence);
        if (one != null) {
            recordOutcome(one, ack);
        }
    }
}
~~~

This snippet illustrates the algorithm; `outstanding`, `Pending`, and `recordOutcome` belong to your application's publisher manager.

### 8.1. Why `remove(key, value)`?

A timeout scanner, shutdown coordinator, and confirm callback can concurrently touch an entry. Conditional removal prevents a callback from settling an entry already resolved by another path, though it is **not enough on its own** to guarantee durable state or late-ACK correctness: you need a state machine or DB transaction if competing retries occur.

### 8.2. Process Each Entry Before Forgetting It

On `NACK(tag=500,multiple=true)`, do not just log "NACK 500" and call `headMap(500,true).clear()`. Every event in the range must record:

- The attempt NACKed and is no longer pending.
- Its corresponding event ID/outbox row.
- The broker/framework reason if available.
- Retry/backoff per policy.
- Release of exactly one pending slot.
- Per-message latency and metrics.

**Removing from the pending map does not mean deleting the event from the durable outbox.** On NACK, the logical event has not finished publishing.

## 9. Confirm Callbacks Are Not the Place to Retry Directly

Wrong:

~~~java
channel.addConfirmListener(
    (seq, multiple) -> cleanAck(seq, multiple),
    (seq, multiple) -> {
        channel.basicPublish(exchange, key, props, body);
    }
);
~~~

Java Client callbacks run on the library's dispatch thread; per RabbitMQ documentation, you must not perform channel operations inside confirm callbacks because doing so can block/deadlock or stall confirmation handling.

Better:

~~~mermaid
flowchart LR
    P["Publisher owns Channel"] -->|"basic.publish"| B["RabbitMQ"]
    B -->|"confirm ACK/NACK"| C["Callback: update pending"]
    C -->|"enqueue lightweight outcome"| F["Bounded feedback queue"]
    F --> W["Retry / outbox worker"]
    W -->|"schedule bounded retry"| P
~~~

Callbacks should stay lightweight: grab metadata, update the map, increment metrics, and enqueue outcomes to a controlled handoff. **Never invoke slow DB/API calls, log huge bodies, or retry-loop infinitely inside callbacks**.

An in-memory handoff queue can still be lost on process crash. A durable outbox/journal must remain the source of truth for critical events. If the feedback queue fills up, never silently drop NACKs; alert and reconcile.

## 10. Java Client: Asynchronous Publisher Confirm Lab

This lab uses Java 11+, artifact `com.rabbitmq:amqp-client`, and broker `localhost:5672`. Set `RABBITMQ_USER` and `RABBITMQ_PASSWORD` in your lab environment.

Declare direct exchange `lab.async.confirms`, queue `lab.async.confirms.orders` bound with `order.created`. Out of 8 messages:

- Key `order.created` routes normally.
- Key `order.unknown` matches no binding; with `mandatory=true`, it can receive `basic.return`.
- Each publication carries a unique `attemptId` in `messageId`.
- The `pending` map is keyed by publisher sequence on the same channel.
- Callbacks handle ACK/NACK, including `multiple=true`.
- The main thread waits once at the end for **demo** verification, not after every publish.

### 10.1. Full Java Program

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;
import java.util.Queue;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class AsyncPublisherConfirmLab {
    private static final String EX = "lab.async.confirms";
    private static final String Q = "lab.async.confirms.orders";
    private static final int COUNT = 8;

    private static final class Pending {
        final String eventId;
        final String attemptId;
        final long sentNanos;

        Pending(String eventId, String attemptId, long sentNanos) {
            this.eventId = eventId;
            this.attemptId = attemptId;
            this.sentNanos = sentNanos;
        }
    }

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String pass = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || pass == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(pass);

        ConcurrentNavigableMap<Long, Pending> pending =
            new ConcurrentSkipListMap<>();
        Set<String> returned = ConcurrentHashMap.newKeySet();
        Queue<String> outcomes = new ConcurrentLinkedQueue<>();
        CountDownLatch done = new CountDownLatch(COUNT);

        try (Connection conn =
                 factory.newConnection("async-confirm-lab");
             Channel channel = conn.createChannel()) {

            channel.exchangeDeclare(
                EX, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(Q, true, false, false, null);
            channel.queueBind(Q, EX, "order.created");

            channel.confirmSelect();

            channel.addReturnListener(message -> {
                String id =
                    message.getProperties().getMessageId();
                if (id != null) {
                    returned.add(id);
                }
            });

            channel.addConfirmListener(
                (seq, multiple) -> settle(
                    seq, multiple, true,
                    pending, returned, outcomes, done),
                (seq, multiple) -> settle(
                    seq, multiple, false,
                    pending, returned, outcomes, done)
            );

            // One thread owns the channel and publishes sequentially.
            for (int i = 0; i < COUNT; i++) {
                String eventId = "evt-" + i;
                String attemptId = UUID.randomUUID().toString();
                String key = (i % 3 == 0)
                    ? "order.unknown" : "order.created";

                AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                        .messageId(attemptId)
                        .contentType("application/json")
                        .deliveryMode(2)
                        .build();

                byte[] body =
                    ("{\"eventId\":\"" + eventId + "\"}")
                        .getBytes(StandardCharsets.UTF_8);

                // Register beforehand to avoid races.
                long seq = channel.getNextPublishSeqNo();
                pending.put(
                    seq,
                    new Pending(
                        eventId, attemptId, System.nanoTime())
                );
                channel.basicPublish(EX, key, true, props, body);
            }

            // Wait only at the end of the lab batch; callbacks do the work.
            boolean complete = done.await(10, TimeUnit.SECONDS);

            for (String result : outcomes) {
                System.out.println(result);
            }

            if (!complete || !pending.isEmpty()) {
                for (Map.Entry<Long, Pending> entry
                        : pending.entrySet()) {
                    System.err.println(
                        "UNKNOWN seq=" + entry.getKey()
                        + " eventId=" + entry.getValue().eventId);
                }
                throw new IllegalStateException(
                    "Some publications remain unresolved");
            }
        }
    }

    private static void settle(
            long seq, boolean multiple, boolean ack,
            ConcurrentNavigableMap<Long, Pending> pending,
            Set<String> returned,
            Queue<String> outcomes,
            CountDownLatch done) {

        if (multiple) {
            // Inclusive: all pending seq <= tag.
            for (Map.Entry<Long, Pending> entry
                    : new ArrayList<>(
                        pending.headMap(seq, true).entrySet())) {
                if (pending.remove(
                        entry.getKey(), entry.getValue())) {
                    record(
                        entry.getKey(), entry.getValue(), ack,
                        returned, outcomes, done);
                }
            }
        } else {
            Pending one = pending.remove(seq);
            if (one != null) {
                record(seq, one, ack, returned, outcomes, done);
            }
        }
    }

    private static void record(
            long seq, Pending p, boolean ack,
            Set<String> returned, Queue<String> outcomes,
            CountDownLatch done) {

        boolean wasReturned = returned.remove(p.attemptId);
        long latencyMs = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - p.sentNanos);

        outcomes.add(
            "seq=" + seq
            + " eventId=" + p.eventId
            + " confirm=" + (ack ? "ACK" : "NACK")
            + " returned=" + wasReturned
            + " latencyMs=" + latencyMs);

        done.countDown();
    }
}
~~~

### 10.2. Expected Output in a Clean Lab Vhost

~~~text
seq=1 eventId=evt-0 confirm=ACK returned=true ...
seq=2 eventId=evt-1 confirm=ACK returned=false ...
seq=3 eventId=evt-2 confirm=ACK returned=false ...
seq=4 eventId=evt-3 confirm=ACK returned=true ...
...
~~~

- ACK can still appear for `returned=true` publications: the broker processed the publish, yet routing found no matching queue.
- `done` counts down **once per successfully removed entry**.
- Once all confirmations are processed, `pending` is empty.
- Callbacks may use `multiple=false` or `multiple=true`; **there is no guarantee the broker picks `multiple=true` in a given lab run**. Test that logic with simulated unit tests as in Section 11.

### 10.3. Important Demo Limitations

- No durable outbox: `pending`, `returned`, and `outcomes` live only in RAM.
- `messageId=attemptId` correlates **a specific publication**, not the business event ID; `eventId` is inside the body.
- The program does not automatically retry NACK or UNKNOWN.
- If `basicPublish` throws an IOException or loses connection, the attempt must not be assumed definitely not to have reached the broker.
- `returned=false` only means the return callback did not fire; it does not prove arrival at the **right business queue**, especially with an alternate exchange.
- Do not share the channel across multiple threads concurrently; callbacks must not call publish again.
- Each run appends messages to the durable lab queue; never run against a production queue and never auto-purge.

## 11. Unit Testing `multiple` Callbacks with Simulated Data

The broker does not guarantee emitting cumulative ACKs for your exact lab batch. Therefore, test map handling independently of the broker:

~~~text
pending = {10:A, 11:B, 12:C, 13:D, 14:E}

onAck(11, multiple=false)
=> ACK B
=> pending {10:A, 12:C, 13:D, 14:E}

onNack(13, multiple=true)
=> NACK A,C,D
=> pending {14:E}

onAck(14, multiple=false)
=> ACK E
=> pending {}
~~~

Assertions:

- Every entry is settled exactly **once**.
- `multiple=true` removes entries with seq `≤ tag`, inclusive.
- Cumulative NACK produces full NACK outcomes for affected entries.
- Duplicate/late callbacks after removal do not release extra slots or count down again.
- Correlation stays scoped per channel.
- Timeout racing with confirm never yields two uncoordinated terminal states.
- Return + confirm ACK are represented as **two distinct events**.

## 12. Managing Outcome States Semantically

Do not use only `published=true/false`.

| Broker State | Condition | Handling |
| --- | --- | --- |
| `PENDING` | Sent, awaiting confirm | Maintain pending slot and timeout budget |
| `ACK` | Broker confirmed publication | Check routing outcome, then complete outbox per policy |
| `NACK` | Broker did not take responsibility for publication | Retry/reconcile per contract |
| `UNKNOWN` | Timeout, channel lost, crash after send | Do not assume message never reached broker; retry idempotently |
| `RETURNED+ACK` | Mandatory unroutable yet broker ACKed | Fix topology, do not mark business destination successful |

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PENDING: put pending then publish
    PENDING --> ACKED: Confirm ACK
    PENDING --> NACKED: Confirm NACK
    PENDING --> UNKNOWN: Timeout / channel loss
    ACKED --> COMPLETE: Routing policy met
    ACKED --> NEEDS_FIX: Return / wrong route
    NACKED --> RETRY: Retry coordinator
    UNKNOWN --> RECONCILE: Outbox / event ID
    NEEDS_FIX --> RETRY: After topology fixed
    RETRY --> PENDING: New attempt
    COMPLETE --> [*]
~~~

**A publication can receive both a return and an ACK.** Never convert a return into a NACK; it reports routing, whereas confirm reports broker publish handling.

## 13. Timeouts and Late ACKs: A Race Requiring a State Machine

Suppose a scanner sees `seq=52` has waited too long and marks it UNKNOWN, and immediately afterward the broker delivers ACK seq=52.

~~~text
T0: Timeout scanner sees pending seq=52.
T1: Confirm callback receives ACK seq=52.
T2: Both sides try to decide whether the event needs retry.
~~~

Without coordination, the scanner may schedule a retry **even after the confirm ACK arrived**, or the callback may mark the event done while a retry attempt was already spawned.

Solutions:

1. Use atomic state transitions or conditional DB updates so one actor owns processing the attempt.
2. Once a timeout is recorded, a late ACK can still provide useful reconciliation info; do not blindly overwrite state.
3. Do not treat `pending.remove` alone as a durable transaction.
4. For critical events, the outbox must persist both `eventId` and attempt states.
5. Retry with backoff/jitter and attempt caps.
6. Set timeouts based on observed p95/p99 confirm latency, not localhost demo timings.

**Timeout is not a publisher NACK.** It is an uncertain outcome; the broker may be flushing to disk, awaiting quorum, or the confirm may be in transit.

## 14. Channel Recovery: Never Reuse Sequences from an Old Session

Channel A has pending entries:

~~~text
channel A, generation=old
  seq=101 -> evt-X
  seq=102 -> evt-Y
~~~

Connection drops. The application creates channel B:

~~~text
channel B, generation=new
  seq=1 -> retry evt-X
  seq=2 -> retry evt-Y
~~~

Sequence numbers belong strictly to a **publisher channel**, so a process-wide map keyed solely by `long seq` could mis-correlate B's ACK with A's entry.

### 14.1. Full Correlation Key

At the application layer, identify attempts by:

~~~text
publisherInstance + channelGeneration + publishSequence
~~~

Separate:

~~~text
eventId=evt-X
attemptId=attempt-001
(channel=A, seq=101)

eventId=evt-X
attemptId=attempt-002
(channel=B, seq=1)
~~~

Both attempts carry the **same event ID** for consumer deduplication, while remaining two distinct publish attempts.

### 14.2. Recovery Workflow

1. Confirm the old channel is no longer usable.
2. Mark pending entries on that channel as `UNKNOWN`; never default to failed.
3. Ensure the outbox still has full data for resending.
4. Create a new channel or let the client's recovery mechanism manage it, **never doing both uncoordinatedly**.
5. Enable confirm mode and listeners on the new channel.
6. Initialize a new pending map/generation, registering before each publish.
7. Retry from the outbox with the old event ID and a new attempt ID.
8. Consumers must handle duplicates safely because the first publication **may have been received by the broker**.

### 14.3. Do Not Wait Forever for Confirmations

If channel A closes, A's pending entries may **never receive callbacks**. Without lifecycle cleanup, the application retains the pending map indefinitely and hangs callers waiting for confirms.

Handle:

- Channel shutdown callbacks.
- Connection recovery started/completed events.
- Expiry timers aligned with SLOs.
- Publisher service shutdown with a deadline.
- Durable outbox reconciliation.

Never reuse old channel sequences after reconnect. With Spring `RabbitTemplate`, use `CorrelationData` rather than trying to track raw channel sequences manually over cached channels.

## 15. Backpressure: Never Let the Pending Map Grow Unbounded

If a publisher sends 8,000 messages/second while the broker confirms only 5,000 messages/second for a period, the pending map grows by **~3,000 entries/second**; after one minute, the delta alone equals 180,000 entries.

Each pending entry can also retain:

- Event metadata.
- Serialized body if the application is poorly designed.
- Callbacks/futures.
- Timeout tasks.
- Tracing context.
- References to numerous heap objects.

**Asynchronous does not mean free memory.** You must bound both **the count of waiting messages** and **the payload/reference bytes retained in RAM**.

### 15.1. Credit-Based Publisher

A simple design:

~~~java
Semaphore permits = new Semaphore(1_000);

// Runs ONLY on the publisher owner thread:
permits.acquire();
long seq = channel.getNextPublishSeqNo();
pending.put(seq, publication);
channel.basicPublish(exchange, key, props, body);

// When callback actually removes an entry:
if (pending.remove(seq, publication)) {
    permits.release();
    outcomeQueue.offer(publication);
}
~~~

This is a skeleton, **not production-complete code**: the same logic must cover `multiple=true`, ACK/NACK, send exceptions, timeouts, and channel loss. Crucially: **each entry must release a permit exactly once**—never let both an ACK callback and a timeout scanner release the same permit.

Never call `Semaphore.acquire()` inside a confirm callback. The publisher thread waits for capacity, while the callback processes quickly and frees capacity.

### 15.2. Pending Bytes Differ from Pending Count

Suppose an application stores bodies in the map:

~~~text
100 pending messages × 1 MiB body
≈ 100 MiB for payloads alone
~~~

Not counting headers, byte-array copies, object graphs, futures, or GC overhead. Therefore:

- Store `eventId/outboxId` instead of full bodies if payloads can be re-read from persistent storage.
- Enforce a `pendingBytes` budget to avoid OOM from large messages.
- Cap message sizes at publisher and consumer.
- Optimize serialization and avoid unnecessary base64 encoding.
- Monitor heap, GC pauses, and RabbitMQ disk/memory alarms.

### 15.3. Estimating In-Flight Count with Little's Law

With average publish rate `λ` messages/second and average confirm latency `W` seconds, the average pending count can be estimated as:

\[
L \approx \lambda \times W
\]

For example, `λ = 2,000` msg/s and `W = 0.2` seconds yields `L ≈ 400` pending. Leave headroom for p95/p99, network jitter, batching, quorum delays, and traffic bursts.

Choose in-flight limits from **real measurements**, rather than copying `1,000` from a skeleton into every production environment.

## 16. `basic.return` and Publisher Confirm Are Two Different Dimensions

If a publication has `mandatory=true` and the exchange finds no matching destination queue, the broker sends `basic.return`. Per RabbitMQ, returns are sent **before** publisher confirms for unroutable mandatory publications.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    P->>B: basic.publish(mandatory=true, key=missing)
    B-->>P: basic.return(NO_ROUTE, properties, body)
    B-->>P: basic.ack(publisher confirm seq=8)
    Note over P: brokerOutcome=ACK<br/>routingOutcome=RETURNED
~~~

Never write:

~~~java
if (publisherConfirmedAck) {
    markBusinessDestinationDelivered();
}
~~~

without accounting for returned messages, alternate routes, and specific business rules.

### 16.1. `basic.return` Has No Publisher Sequence in a Common Field

A return carries `replyCode`, `replyText`, `exchange`, `routingKey`, properties, and body. It **does not automatically include the raw confirm sequence number** in a broker-provided common field.

With 100 concurrent publications sharing the same exchange/routing key, you cannot reliably match returns by key or by "the 3rd return matches the 3rd pending." Instead use:

- A unique `attemptId` per publish attempt.
- `messageId=attemptId` or a custom header to look up the publication record.
- An `attemptId → record` map for returns.
- A `sequence → record` map for confirms.
- Combine both in a single outcome record.

**Never use `eventId` as `attemptId`** when multiple attempts of the same logical event can be awaiting results simultaneously.

### 16.2. Alternate Exchanges Change What "No Return" Means

An exchange with no matching binding that configures an **alternate exchange (AE)** can route the message to a fallback queue. In that case, the publisher receives no return even though the message **never reached the business queue**.

Hence `RETURNED` is a concrete signal, while `NO_RETURN_OBSERVED` **does not prove** the transaction was properly handled at the subscriber. When using an AE, monitor the alternate queue and define an explicit routing policy.

### 16.3. Return Callbacks Should Not Block

Return callbacks are also not the place for long DB transactions, network calls, or infinite retries. With the Java Client, keep it fast by merely flagging the returned attempt ID. With Spring, `CorrelationData.getReturn()` lets you inspect the returned message once the confirm future completes per framework rules.

## 17. Spring AMQP: Correlated Confirms Instead of Raw Sequence Maps

Spring Boot with `spring-boot-starter-amqp` uses `RabbitTemplate` backed by channel caching. Regular application code should not manually read `getNextPublishSeqNo()` from Spring-managed cached channels.

Spring AMQP supports **correlated publisher confirms** via `CorrelationData`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: labpass-change-me
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

This is a **lab** configuration; use a secret manager or environment variables in real deployments.

| Component | Role |
| --- | --- |
| `publisher-confirm-type: correlated` | Enables confirm correlation on Spring's connection factory |
| `publisher-returns: true` | Enables receiving publisher returns |
| `template.mandatory: true` | Enables mandatory on template publications |
| `CorrelationData` | Identifies a publish attempt |
| `CorrelationData.getFuture()` | `CompletableFuture` for ACK/NACK |
| `CorrelationData.getReturn()` | Returned message if any |
| `RabbitTemplate.ConfirmCallback` | Alternative/complementary confirmation callback API |
| `RabbitTemplate.ReturnsCallback` | API receiving mandatory returned messages |

In current Spring AMQP versions, `getFuture()` returns `CompletableFuture<CorrelationData.Confirm>`. Older versions may expose different future APIs; verify against your exact version.

### 17.1. One Attempt, One Correlation Rule

~~~java
CorrelationData correlation =
    new CorrelationData("attempt-001");

rabbitTemplate.convertAndSend(
    "lab.async.confirms",
    "order.created",
    payload,
    correlation
);

correlation.getFuture().whenComplete((confirm, error) -> {
    if (error != null) {
        // UNKNOWN or framework error.
    } else if (confirm.isAck()) {
        // Check correlation.getReturn() as well.
    } else {
        // Broker/framework NACK.
    }
});
~~~

To prevent a callback from running before the **application** registers its pending record, insert the pending record and attach `whenComplete` **before** calling `convertAndSend`/`send`.

## 18. Spring AMQP: Managing Pending Attempts via `CompletableFuture`

This example uses:

- A stable `eventId` per logical event.
- A unique `attemptId` per publish attempt.
- In-memory `ConcurrentMap<String, PendingAttempt>` for correlation.
- `CorrelationData.getFuture().whenComplete(...)` as an asynchronous callback.
- `CorrelationData.getReturn()` to distinguish returns from broker ACKs.
- Only records outcomes in a demo queue; production requires a durable outbox.

### 18.1. Spring Publisher Service Example

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.Queue;

@Service
public class AsyncSpringPublisher {
    private static final String EXCHANGE = "lab.async.confirms";

    private final RabbitTemplate rabbit;
    private final ConcurrentMap<String, PendingAttempt> pending =
        new ConcurrentHashMap<>();
    private final Queue<String> outcomes =
        new ConcurrentLinkedQueue<>();

    public AsyncSpringPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    private static final class PendingAttempt {
        final String eventId;
        final String attemptId;

        PendingAttempt(String eventId, String attemptId) {
            this.eventId = eventId;
            this.attemptId = attemptId;
        }
    }

    public String publish(String eventId, String json) {
        String attemptId = UUID.randomUUID().toString();

        MessageProperties props = new MessageProperties();
        props.setMessageId(attemptId);
        props.setHeader("event-id", eventId);
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding("utf-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8), props);

        CorrelationData correlation =
            new CorrelationData(attemptId);

        PendingAttempt attempt =
            new PendingAttempt(eventId, attemptId);

        // Register pending and callback before sending.
        pending.put(attemptId, attempt);

        correlation.getFuture().whenComplete((confirm, error) -> {
            PendingAttempt current = pending.remove(attemptId);
            if (current == null) {
                // Another owner already transitioned the attempt
                // for reconciliation; avoid double-completion.
                return;
            }

            if (error != null) {
                outcomes.add(
                    "UNKNOWN event=" + current.eventId
                    + " attempt=" + current.attemptId);
                return;
            }

            if (!confirm.isAck()) {
                outcomes.add(
                    "NACK event=" + current.eventId
                    + " cause=" + confirm.getReason());
                return;
            }

            if (correlation.getReturn() != null) {
                outcomes.add(
                    "RETURNED+ACK event=" + current.eventId
                    + " code=" +
                    correlation.getReturn().getReplyCode());
            } else {
                outcomes.add(
                    "ACK_NO_RETURN_OBSERVED event="
                    + current.eventId);
            }
        });

        try {
            rabbit.send(
                EXCHANGE,
                "order.created",
                message,
                correlation
            );
        } catch (RuntimeException sendError) {
            // Outcome may be UNKNOWN.
            // Only one actor settles the attempt in RAM.
            if (pending.remove(attemptId, attempt)) {
                outcomes.add(
                    "UNKNOWN_SEND_EXCEPTION event=" + eventId);
            }
            throw sendError;
        }

        return attemptId;
    }

    public int pendingCount() {
        return pending.size();
    }
}
~~~

### 18.2. Example Limitations

- `pending` and `outcomes` are **in-memory** data, unsafe across crashes. Production needs an outbox or durable journal, and batched feedback processing.
- `CorrelationData.getFuture()` is registered before sending so fast completions are never missed.
- `eventId` must remain constant across retries of the same business event; `attemptId` changes per publish.
- Spring manages cached channels, so never use global raw sequences for manual correlation.
- Callbacks only enqueue outcomes in RAM; avoid DB transactions or infinite retries inside callbacks.
- `pending.remove` avoids double completion in RAM, yet timeout scanners/recovery require a durable state machine for critical tasks.
- `getReturn()==null` does not prove a subscriber processed it; an alternate exchange could have received the message.
- With multiple publisher instances, each process's map reflects only that instance's attempts.

### 18.3. Traditional `RabbitTemplate` Callbacks

~~~java
rabbitTemplate.setConfirmCallback((correlation, ack, cause) -> {
    String attemptId =
        correlation == null ? "unknown" : correlation.getId();
    System.out.println(
        "confirm attempt=" + attemptId + " ack=" + ack
        + " cause=" + cause);
});

rabbitTemplate.setReturnsCallback(returned -> {
    System.err.println(
        "return key=" + returned.getRoutingKey()
        + " code=" + returned.getReplyCode());
});
~~~

A `RabbitTemplate` supports only **one confirm callback** and **one returns callback** directly; multiple components calling setters can overwrite each other. Register them during bean initialization, never per HTTP request.

Spring documentation notes that `CorrelationData.getReturn()` is populated before the confirm future completes when returns/confirms are enabled and callbacks obey framework timing constraints. Avoid using both futures and callbacks for **the exact same bookkeeping logic** if doing so causes duplicate handling.

## 19. Durable State: Transactional Outbox Instead of Trusting In-Memory Pending Maps

If business rules prohibit losing events even when the publisher crashes, maintain an outbox table with event IDs and payloads committed alongside business data.

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant DB as DB + outbox
    participant D as Outbox dispatcher
    participant B as RabbitMQ
    participant C as Consumer

    API->>DB: BEGIN / UPDATE order + INSERT outbox(evt-42)
    DB-->>API: COMMIT
    D->>DB: Read NEW/RETRYABLE outbox rows
    D->>B: basic.publish(evt-42, attempt-1)
    B-->>D: confirm ACK/NACK or timeout
    D->>DB: Update outbox status per outcome
    B-->>C: basic.deliver(evt-42)
    C->>DB: Inbox unique eventId + business update
    C->>B: consumer ACK
~~~

### 19.1. Outbox State Model

| State | Meaning | Decision |
| --- | --- | --- |
| `NEW` | Event committed, not yet published | Dispatcher sends first attempt |
| `IN_FLIGHT` | Attempt awaiting confirm | Avoid spawning excessive attempts for same event |
| `CONFIRMED` | Broker ACK and routing policy met | Mark complete at publisher layer |
| `NEEDS_ROUTE_FIX` | Mandatory return or AE indicates bad route | Alert, fix topology |
| `RETRYABLE` | NACK/transient error per policy | Retry with backoff/jitter |
| `UNKNOWN` | Timeout/connection loss | Reconcile or idempotent retry |
| `DEAD` | Exceeded limits or unrecoverable error | Manual intervention/reconciliation |

If the publisher receives ACK and **crashes before marking SENT**, the dispatcher may republish the logical event. Consumers need inbox idempotency; never rely solely on `redelivered` because a new publication can be delivered for the first time with `false`.

### 19.2. Consumer Inbox Prevents Duplicate Side Effects

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Inside one DB transaction, the consumer inserts the unique inbox record and applies the business update. If the record already exists, skip side effects and ACK the delivery. Otherwise, commit business logic **before ACKing**.

For external APIs such as payment gateways, use API idempotency keys and operation state/reconciliation; a DB transaction alone cannot cover external side effects.

## 20. Classic/Quorum Queues, Fanout Publishing, and Confirm Latency

| Publish Path | Factors Affecting ACK | Notes |
| --- | --- | --- |
| Unroutable exchange | Broker finishes routing, may return before ACK | ACK does not mean a destination queue existed |
| Durable classic queue + persistent message | Durable persistence per queue mechanics | Disk flush/batching affects latency |
| Quorum queue | Quorum replicas accept message | Depends on leader/replication/cluster health |
| One exchange → many queues | Broker fulfills responsibility for all target queues | Slow/overflowing queue can affect ACK/NACK |

### 20.1. NACK Does Not Necessarily Mean Every Queue Is Empty

With a fanout/topic exchange routing to multiple queues, a queue using `reject-publish` overflow policy may reject a publication while another queue accepted it. A publisher receiving a NACK does not prove **no queue received the message**.

When retrying, keep the event ID and enforce idempotency per consumer/subscriber so resending does not trigger a second business effect in another service.

### 20.2. Slow Quorum Causes Pending Growth

When a quorum loses its leader, replicas lag, disks run low, or the broker hits memory/disk alarms:

- Confirm latency rises.
- The outstanding map holds entries longer.
- The publisher hits its in-flight limit.
- Effective throughput drops.
- Timeouts create many UNKNOWN attempts.

Fix capacity, cluster health, resource alarms, and backpressure—**not** merely raising the pending limit.

## 21. Multiple Channels and Multiple Instances: Correlation Scope

~~~text
Publisher instance A:
  Channel A1: seq=1,2,3,...
  Channel A2: seq=1,2,3,...

Publisher instance B:
  Channel B1: seq=1,2,3,...
~~~

Sequence `2` across three channels can represent three completely different publications.

Rules:

1. Separate pending maps per channel owner, or composite key `generation + seq`.
2. Confirm listeners attach to the channel whose ACKs/NACKs they receive.
3. Never pass a channel between publishing threads while entries are pending.
4. Retry attempts get new IDs while keeping the event ID.
5. Spring uses per-attempt `CorrelationData` instead of app-wide raw sequences.
6. When a channel closes, isolate old pending entries and mark UNKNOWN for durable outbox reconciliation.

## 22. Observability and Operational Metrics

| Suggested Metric | Meaning |
| --- | --- |
| `publisher_pending_count` | Number of waiting publications |
| `publisher_pending_bytes` | Estimated memory/bytes held for pending |
| `publisher_confirm_ack_total` | ACKed publication count, not just callback count |
| `publisher_confirm_nack_total` | NACKed publication count |
| `publisher_confirm_latency_seconds` | Latency histogram; track p95/p99 |
| `publisher_return_total` | Mandatory returned message count |
| `publisher_unknown_total` | Timeouts/connection losses |
| `publisher_inflight_slots_used` | Credit utilization |
| `publisher_retry_attempts_total` | Scheduled retries |
| `outbox_oldest_age_seconds` | Oldest unfinished event age |
| `queue_ready` / `queue_unacked` | Backlog and consumer deliveries |
| `broker_blocked_connections` | Broker memory/disk alarms or flow control |

These names are **application instrumentation suggestions**, not claims that RabbitMQ exports all of them by default. Never put event IDs or attempt IDs directly into metric labels due to high cardinality; use structured logs/tracing.

### 22.1. Correlated Logging

~~~text
eventId=evt-42
attemptId=attempt-a1
publisherInstance=order-3
channelGeneration=A1
publishSequence=310
exchange=orders.events
routingKey=order.created
brokerOutcome=ACK
routingOutcome=NO_RETURN_OBSERVED
confirmLatencyMs=84
~~~

Do not log payloads, tokens, or PII in ACK/NACK callbacks. Log concisely yet sufficiently to correlate with outbox rows and subscriber inboxes.

### 22.2. Management UI and CLI

With the Management Plugin at `http://localhost:15672`:

1. Inspect **Connections/Channels** and blocked/flow status.
2. Inspect **Exchanges** and bindings when returned messages occur.
3. Inspect **Queues and Streams**: queue type, Ready/Unacked, consumer count.
4. Check quorum queue leader/replicas and disk/memory alarms.
5. Cross-check pending count and p99 confirm latency against broker metrics.

CLI when the Docker Compose service is `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmq-diagnostics status
~~~

Select the right virtual host; columns/commands vary by version and permissions. Never delete a queue to "reset" a pending map—the pending map is the publisher's responsibility.

## 23. Lab A: Asynchronous Confirms

1. Start local lab RabbitMQ with the Java Client dependency.
2. Declare direct exchange `lab.async.confirms` and queue `lab.async.confirms.orders`.
3. Create binding `order.created`.
4. Run `AsyncPublisherConfirmLab` from Section 10.
5. Verify ACK/NACK callbacks match sequences and the pending map ends empty.
6. Publish key `order.unknown` with `mandatory=true` and confirm a return occurs when no other binding/AE exists.
7. Observe `order.created` messages in the queue; the lab does not auto-consume or purge.
8. Compare callback count vs. ACKed publication count; one `multiple=true` callback can confirm **multiple publications**.

### 23.1. Lab B: Deterministic `multiple=true` Testing

Without relying on the broker emitting cumulative confirms during a live run:

~~~text
pending {10:A, 11:B, 12:C, 13:D, 14:E}

ACK (11,false) => pending {10,12,13,14}
NACK(13,true)  => pending {14}
ACK (14,false) => pending {}

Outcomes: ACK B, NACK A/C/D, ACK E
~~~

Verify each entry is settled exactly once, no pending entries leak, and each NACK retains its event ID for the retry coordinator.

### 23.2. Lab C: Timeouts and Late ACKs

1. Create a pending entry with a mockable clock.
2. Run both the timeout scanner and confirm callback against that entry.
3. Verify atomic transitions prevent double slot release.
4. Late ACKs are logged/reconciled without losing business events.
5. Retries must rely on event ID/outbox, never treating "haven't seen ACK" as absolute proof the broker did not receive it.

### 23.3. Lab D: Connection Loss

1. On a lab queue/vhost, publish a batch and sever the connection while entries remain pending.
2. Record those attempts as UNKNOWN.
3. Open a new channel, enable confirm mode, and register listeners.
4. Verify the new map/generation **never uses old sequences**.
5. Retry needed events from durable source data.
6. Verify the consumer checks its unique event ID inbox on duplicate arrival.

### 23.4. Lab E: Spring `CorrelationData`

1. Enable `publisher-confirm-type=correlated`, `publisher-returns=true`, and `mandatory=true`.
2. Send a publication with `CorrelationData(attemptId)`.
3. Observe `getFuture().whenComplete(...)`.
4. With a valid key, verify ACK and `getReturn()==null` in a healthy lab.
5. With an unbound key, observe that ACK can accompany a returned message.
6. Reconcile pending attempts against outcomes; never treat `pendingCount()==0` as proof consumers finished processing.

### 23.5. Result Recording Table

| Scenario | Publish Count | ACK/NACK | Return | Final Pending | Action |
| --- | ---: | --- | --- | ---: | --- |
| Routed publish | … | … | … | … | … |
| Unroutable mandatory | … | … | … | … | … |
| Simulated NACK multiple | 5 | … | — | 0 | Retry NACKs |
| Timeout/connection loss | … | UNKNOWN | Uncertain | … | Reconcile |
| Spring future | … | … | … | … | … |

## 24. Common Bugs and Fixes

| Bug | Consequence | Fix |
| --- | --- | --- |
| Publish first, put pending afterward | Early confirm arrives, map lacks entry | Put **before** publishing |
| `multiple=true` yet only removing current tag | Pending leaks and false timeouts | `headMap(seq,true)` |
| `headMap(seq,false)` | Skips entry at exact sequence | Use inclusive=true |
| Range NACK logging only one event | Loses retry chance for other events | Process every pending entry |
| Plain `HashMap` across publisher/callback threads | Races, corrupted data | Concurrent ordered map |
| Single map keyed by seq across multiple channels | ACKs correlate wrong events | Channel-local map or generation |
| Retrying directly in Java Client callback | Blocks I/O, deadlock/retry loop | Feedback handoff + coordinator |
| Callback clearing map without recording outcomes | Loses event correlation | Record per-entry outcomes |
| Unbounded pending | Heap bloat/OOM | Semaphore/byte budget |
| Storing huge message bodies in map | GC/memory pressure | Store outbox reference |
| Confirm ACK treated as consumer ACK | Marks business logic done prematurely | Separate consumer ACK/inbox |
| Return+ACK treated as routed | Message missed business queue | Track returns/AE |
| Timeout treated as definitive NACK | Blind retries create duplicates | UNKNOWN + idempotency |
| Channel loss leaves old pending entries unresolved | Hangs forever, leaks | Recovery lifecycle |
| Spring omits CorrelationData | Hard per-attempt reconciliation | CorrelationData per publish |
| Multiple callback setters on same RabbitTemplate | Overwrites callbacks | Single callback owner |
| Retrying after confirm loss without event ID | Duplicate side effects | Transactional outbox + inbox |

## 25. Review Questions

1. Why does waiting on `waitForConfirmsOrDie` per message usually reduce throughput?
2. Does `confirmSelect()` apply to the connection or the channel?
3. What does `getNextPublishSeqNo()` represent?
4. Why must pending entries be registered before `basicPublish`?
5. How does `multiple=true` differ from `multiple=false`?
6. With pending `{10,11,12,13}` and ACK `(12,true)`, which entries remain?
7. With pending `{10,13,15}` and NACK `(13,true)`, which entries must be NACKed?
8. Why is `ConcurrentSkipListMap` more suitable than `HashMap`?
9. On a NACK callback, why not republish directly inside the callback?
10. Why does a NACK not always prove every queue never received the message?
11. How does a publisher ACK differ from a consumer ACK?
12. When a mandatory return accompanies a confirm ACK, what is the full outcome?
13. Why can `basic.return` not be matched directly by raw sequence number?
14. How should `eventId` and `attemptId` be generated on retries?
15. Does connection loss turn pending entries into NACK or UNKNOWN?
16. What atomic transition do a competing timeout scanner and confirm callback need?
17. Why do sequence numbers require a channel generation?
18. What problem does Spring `CorrelationData` solve?
19. What two distinct questions do `getFuture()` and `getReturn()` answer?
20. Why is inbox idempotency still needed even with an outbox deployed?
21. Does consumer prefetch replace publisher pending limits?
22. When a quorum queue slows down, which metrics should you inspect?
23. Does an empty in-memory pending map prove all events were processed by consumers?
24. When an ACK `multiple=true` settles 10 entries, how many slots must be released?
25. Before publisher shutdown, how should outstanding attempts be handled?

## 26. Production Checklist

- [ ] Enable confirm mode on each Java publisher channel or use Spring correlated confirms.
- [ ] Register confirm listeners before publishing.
- [ ] Read sequence and insert pending **before** calling `basicPublish`.
- [ ] Use a thread-safe, ordered map when handling `multiple=true`.
- [ ] Use inclusive bound `≤sequence` and process every entry in the range.
- [ ] Ensure ACK/NACK/timeout never settle the same entry twice in RAM.
- [ ] Correlation includes channel generation, seq, `eventId`, and `attemptId`.
- [ ] Callbacks perform no direct retries and no long blocking I/O.
- [ ] Bounded handoff and durable outbox exist for critical events.
- [ ] In-flight count and pending byte limits are enforced.
- [ ] Timeouts, backoff, reconciliation, and UNKNOWN states are implemented.
- [ ] Recovery policy handles channel/connection loss.
- [ ] Mandatory returns/AE monitoring exist when queue routing is required.
- [ ] Publisher ACK is never equated with consumer processing.
- [ ] Consumers enforce idempotent `eventId` checks and ACK after processing.
- [ ] Fanout/multi-queue/overflow/quorum confirm semantics are evaluated.
- [ ] Metrics cover pending count, bytes, latency, NACK, returns, UNKNOWN, and outbox age.
- [ ] Unit tests cover `multiple=true` ACK/NACK and timeout races.
- [ ] Publisher restarts and lost confirms are tested in a lab vhost/queue.
- [ ] Large payloads, PII, and secrets are excluded from logs; RabbitMQ permissions/TLS are enforced.
- [ ] Specific APIs are verified against your RabbitMQ Java Client/Spring AMQP versions.

## 27. Summary

Handling publisher confirms asynchronously lets a publisher send many messages while still tracking broker outcomes. The core requirement is an **accurate per-channel pending list**:

1. Enable `confirmSelect()` and listeners.
2. Read `getNextPublishSeqNo()` and record pending **before** `basicPublish()`.
3. `multiple=false` ACK/NACK settles one entry.
4. `multiple=true` ACK/NACK settles all entries **≤sequence** using `headMap(seq,true)`.
5. Remove pending entries after recording outcomes and release slots exactly once.
6. Never retry directly inside callbacks; use a coordinator and outbox with backoff.
7. Separate **ACK**, **NACK**, **RETURNED+ACK**, and **UNKNOWN**.
8. Isolate sequences per channel/generation; never use a system-wide `long` seq map.
9. Spring AMQP uses `CorrelationData.getFuture()` and `getReturn()` for per-attempt feedback.
10. Consumer idempotency remains mandatory because publisher retries can emit duplicate logical events.

Executing these steps avoids **pending leaks, wrong event confirmations, retry loops, unbounded RAM growth, and false success marking**. Combine with quorum capacity planning, dead-letter/retry flows, monitoring, access controls, and graceful shutdown to operate RabbitMQ reliably.

### References

- [RabbitMQ — Reliable Publishing with Publisher Confirms (Java Tutorial 7)](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [Spring AMQP — AmqpTemplate and Correlated Publisher Confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Connection and Publisher Confirm Settings](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)

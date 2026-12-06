# Tracking Outstanding Unconfirmed Messages During Asynchronous Publishing

**Chapter:** Message Publishing  
**Scope:** RabbitMQ AMQP 0.9.1, Java client, and Spring AMQP; related to exchanges, queues, routing, publisher confirms, consumer acknowledgements, retries/dead-lettering, quorum queues, load control, security, and cluster operations.

An order-creation API commits a transaction and publishes an `OrderCreated` event to RabbitMQ. The `basicPublish(...)` call can return immediately while RabbitMQ is still routing, persisting, and preparing to confirm the publish. If the application marks the event "sent" as soon as the call returns, a disconnect or broker overload can leave the event **unconfirmed** with the application no longer tracking it for recovery. Conversely, waiting for each individual message to be confirmed before sending the next severely degrades throughput.

**Asynchronous publisher confirms** solve this problem: the publisher keeps sending while maintaining a list of **outstanding/pending messages** and processing each ACK/NACK as the broker responds. This mechanism requires accurately correlating **channel + publish sequence number**, bounding the count of unconfirmed messages, applying controlled timeouts, and designing a recovery strategy for uncertain outcomes.

> **Core takeaway:** "Called publish," "broker ACK," "routed to queue," "consumer ACK," and "business work completed" are **distinct milestones**. A reliable publisher tracks each milestone according to its exact responsibility.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning of publisher confirms and why confirms are asynchronous even though `basicPublish` may return earlier.
2. Enable `confirmSelect()` and track `getNextPublishSeqNo()` on the **right channel**.
3. Manage a `publish sequence → eventId/metadata/state` mapping with a data structure safe for confirm callbacks.
4. Handle ACK/NACK with `multiple=false` and `multiple=true` accurately, including out-of-order confirms.
5. Distinguish confirm ACK from `basic.return`, non-existent exchange errors, and consumer ACK.
6. Bound the number of outstanding messages to prevent memory exhaustion and maintain publisher-side backpressure.
7. Handle timeouts, connection/channel drops, and automatic recovery without falsely claiming messages never reached the broker.
8. Write Java AMQP 0.9.1 and Spring `RabbitTemplate`/`CorrelationData` examples.
9. Design outbox, safe retries, idempotency, metrics, and lab exercises verifying outstanding count rising and falling.

## 2. Why track outstanding messages?

Consider a stream publishing 10,000 events per second while the broker takes 50–200 ms to confirm each write batch. If the publisher must wait for a confirm after **each** `basicPublish`, it stalls despite ample network bandwidth and broker capacity.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue

    P->>B: publish(seq=1, event=A)
    P->>B: publish(seq=2, event=B)
    P->>B: publish(seq=3, event=C)
    Note over P: outstanding = {1:A, 2:B, 3:C}
    B->>Q: Route/write message
    B-->>P: basic.ack(tag=2, multiple=true)
    Note over P: Remove 1,2; outstanding={3:C}
    B-->>P: basic.ack(tag=3, multiple=false)
    Note over P: outstanding={}
```

From the moment the publisher registers an event for sending until it receives an ACK/NACK (or handles another outcome per policy), the event is in a state **awaiting final confirmation outcome** from the broker.

A system must manage:

- **Identity:** which message is awaiting confirmation (`eventId`, outbox ID)?
- **Transport correlation:** which channel did it go over, and what is its publish sequence?
- **Time:** when did waiting begin, and has it exceeded the expected deadline?
- **Outcome:** ACK, NACK, RETURNED with confirm ACK, timeout, or lost channel/connection?
- **Recovery:** when a retry is needed, where is the payload retrieved from, and how are duplicates prevented?

### 2.1. Three ways to wait for confirmation

| Method | Approach | Pros | Cons |
|---|---|---|---|
| **Synchronous per message** | Publish A → `waitForConfirmsOrDie` → publish B | Easy to understand and test | Waits on network/disk per message; low throughput |
| **Batched** | Publish N messages → wait for whole batch confirm | Simpler and usually faster than per-message sync | Hard to identify individual failed messages on batch NACK/timeout |
| **Asynchronous (streaming confirms)** | Publish continuously within a cap; callbacks settle each sequence | Achieves high throughput while observing per-message outcomes | Requires pending map, concurrency control, timeouts, and recovery |

This lesson focuses on the **third approach**, which RabbitMQ recommends considering when both high performance and per-message outcome tracking are required. See [Tutorial #7 — Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java).

## 3. What does a publisher confirm actually confirm?

In AMQP 0-9-1, a publisher enables confirm mode per channel:

```java
Channel channel = connection.createChannel();
channel.confirmSelect();
```

Thereafter, the broker sends `basic.ack` or `basic.nack` for publishes on that channel once confirmation criteria for routing/queue type/delivery mode are met.

| Signal | Sender | Meaning |
|---|---|---|
| `basicPublish(...)` returns | Java client | Client-side send call ran; **not a confirm yet** |
| **Publisher `basic.ack`** | Broker → publisher | Broker processed publish per publisher-confirm semantics |
| **Publisher `basic.nack`** | Broker → publisher | Broker could not confirm publish success; requires failure handling |
| `basic.return` | Broker → publisher | Message with `mandatory` ultimately routed to no queue |
| Consumer `basic.ack` | Consumer → broker | Consumer confirms a delivery after processing; **separate domain** from publisher confirms |
| Business receipt/event | Business service → another service | May report business completion; must be explicitly designed |

With persistent messages and durable queues, ACK timing usually depends on the broker ensuring the durability/replication level of the queue type. With quorum queues, confirms tie to replica-group acceptance under quorum rules. **Confirm ACK does not prove the consumer processed the message** or committed its business transaction. See [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms).

### 3.1. Missing confirm does not automatically mean publish failed

If the network drops after the broker processed the message yet before the ACK reaches the publisher, the application only knows it **did not receive an ACK**, not whether the message is in the queue.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Durable queue

    P->>B: publish(eventId=E-101)
    B->>Q: Persist message
    B--xP: ACK lost due to connection fail
    Note over P: State UNKNOWN
    P->>B: After reconnect: retry E-101
    B->>Q: May create a second copy of E-101
```

If the publisher retries to avoid losing data, the consumer may receive duplicate messages. Therefore, publisher confirms commonly pair with a **transactional outbox** and **consumer idempotency**. RabbitMQ **does not deduplicate by default** on `messageId` or payload.

### 3.2. Publisher ACK can accompany a returned message

A message published with `mandatory=true` to an existing exchange that finds no destination queue can be **returned** by the broker via `basic.return` and **still receive a publisher confirm ACK**. ACK means the broker handled the publish per protocol; **it does not mean routing succeeded**.

If an alternate exchange exists and routes successfully to a parking queue, the message generally **is not returned**, even though it did not reach the intended business queue.

Applications must combine **returns + confirms + business checks** to classify outcomes accurately.

## 4. Two kinds of sequences/tags that must never be confused

Publisher confirms use an incrementing sequence number on the **publisher channel**. Consumer acknowledgements use a delivery tag belonging to the **consumer channel** receiving the message.

```text
Publisher channel P:
  publish E1 → seq 1
  publish E2 → seq 2
  publish E3 → seq 3
  broker ACK(seq 3, multiple=true)

Consumer channel C:
  deliver E2 → deliveryTag 7
  consumer ACK(tag 7, multiple=false)
```

Numbers in these two domains have **no identity relationship**. Publisher `seq=2` does not become `deliveryTag=2` at the consumer.

### 4.1. Calling `getNextPublishSeqNo` at the right moment

In the Java client:

```java
channel.confirmSelect();

long seqNo = channel.getNextPublishSeqNo();
outstanding.put(seqNo, new Pending(eventId, System.nanoTime()));
channel.basicPublish(exchange, routingKey, properties, body);
```

Order matters:

1. Enable confirm mode **once on the channel** before publishing.
2. Immediately **before a specific publish**, fetch `getNextPublishSeqNo()`.
3. Register the pending entry **before** `basicPublish(...)`, so even an ultra-fast ACK finds the record.
4. Publish **on the exact channel whose sequence you just fetched**.

If you call `getNextPublishSeqNo()` *after* publishing, it typically returns the sequence for the **next publish**, causing ACKs to map to the wrong message. If using two channels while keying a single map solely by sequence number, `seq=1` on channel A and channel B will collide.

**Proper key in multi-channel apps:** `(channel-generation, sequence-number)` or a **separate map per channel**. When a channel closes and reopens, sequence numbers reset; `channel-generation` must increment accordingly.

### 4.2. Thread safety

The Java client lets multiple threads share a `Connection`, yet **concurrent threads should not publish on the same `Channel`**. That can interleave frames and corrupt sequence-to-message mappings.

A manageable model:

- One long-lived connection.
- Each publisher worker owns one long-lived channel (or checks out one channel at a time from a pool).
- Each channel has its own `ConcurrentNavigableMap<Long, Pending>`.
- Callback threads read/modify the map; the publisher thread inserts into the map.
- Never execute RPCs or republish directly inside the Java client's confirm callback.

Per the [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide), confirm callbacks can run on a **client-owned I/O thread**; callbacks must stay short and never block the network dispatch loop.

## 5. Handling ACK/NACK with `multiple=true`

Confirm callbacks receive two key arguments:

```java
channel.addConfirmListener(
    (sequenceNumber, multiple) -> onAck(sequenceNumber, multiple),
    (sequenceNumber, multiple) -> onNack(sequenceNumber, multiple)
);
```

- `multiple=false`: settles **only the one publish** with sequence equal to `sequenceNumber`.
- `multiple=true`: settles **all outstanding publishes** on the channel with sequence **less than or equal to** `sequenceNumber`.

Suppose the map currently holds:

```text
Outstanding = {
  11: E-11,
  12: E-12,
  13: E-13,
  14: E-14,
  15: E-15
}
```

Upon receiving `ACK(tag=13, multiple=true)`, remove 11, 12, and 13 from outstanding; 14 and 15 remain.

```text
After ACK(tag=13, multiple=true):
  ACKED       = {11, 12, 13}
  OUTSTANDING = {14, 15}
```

If `NACK(tag=15, multiple=true)` arrives next, handle both 14 and 15 as **not successfully confirmed by the broker**, then remove them from pending. Do not process only seq 15.

### 5.1. Why not use a plain `ConcurrentHashMap`?

`ConcurrentHashMap<Long, Pending>` can look up individual sequences, yet finding **all keys ≤ tag** for `multiple=true` requires scanning or maintaining order manually. `ConcurrentSkipListMap` implements `ConcurrentNavigableMap`, supporting `headMap(tag, true)` to access the exact range needed.

Conceptual example:

```java
ConcurrentNavigableMap<Long, Pending> outstanding =
        new ConcurrentSkipListMap<>();

// multiple ACK:
outstanding.headMap(sequenceNumber, true).clear();

// single ACK:
outstanding.remove(sequenceNumber);
```

The snippet above only illustrates **map removal**. When updating metrics, retry state, or releasing permits, extract each `Pending` and settle it exactly once rather than calling `clear()` before recording necessary data.

### 5.2. Never assume ACKs always arrive in publish order

Usually the broker confirms on a channel in send order, yet RabbitMQ explicitly notes confirmations can arrive **out of order** due to differences between persistent/transient messages and queue behaviors. Applications should correlate by tag, **never assuming the "latest ACK" confirms all prior publishes** when `multiple=false`.

```text
Initial pending: [1,2,3,4,5]

ACK(tag=4, multiple=false)
  → remove only 4
  → remaining pending [1,2,3,5]

ACK(tag=3, multiple=true)
  → remove 1,2,3
  → remaining pending [5]

ACK(tag=5, multiple=false)
  → pending empty
```

If you removed 1–4 upon receiving ACK 4 with `multiple=false`, the app would mark unconfirmed messages as successfully sent.

### 5.3. Confirm NACK is rare, yet must still be handled

Publish NACK differs from consumer `basicNack`. Broker NACK can stem from internal errors, queues failing to accept messages under certain conditions, or `reject-publish` overflow. On NACK:

- Record the exact `eventId`/sequence affected.
- Do not mark the outbox event as `SENT`.
- Schedule a retry/backoff or transition to an investigation state per policy.
- If publishing to multiple queues, one queue might have received the message even though another rejected it; **do not assume NACK means no target received it**.
- Keep the idempotency key stable on retry.

## 6. Designing the outstanding record

A minimal `Pending` record can include:

```text
PendingPublish {
  eventId              // logical event/outbox ID, stable across retries
  channelGeneration    // identifies the active channel instance
  publishSequence      // from getNextPublishSeqNo()
  exchange
  routingKey
  publishedAtMonotonic // measures in-process latency
  deadline
  attemptNo
  payloadRef           // outbox/object reference; avoid holding large bodies
  outcome              // PENDING, CONFIRMED, NACK, RETURNED, UNKNOWN...
}
```

Avoid keeping full large payloads unbounded in an in-memory map; with an outbox, the map only needs a reference to the durable record. Without an outbox, you must accept that RAM-only pending entries vanish on process crash.

### 6.1. State model

```mermaid
flowchart TB
    N["Outbox NEW"] --> REG["Register seq + pending"]
    REG --> SENT["basicPublish called<br/>PENDING_CONFIRM"]
    SENT -->|"ACK"| ACK["CONFIRMED_BY_BROKER"]
    SENT -->|"NACK"| NACK["REJECTED / RETRY_POLICY"]
    SENT -->|"Channel lost, expired"| UK["UNKNOWN_OUTCOME"]
    SENT -->|"basic.return (mandatory)"| RET["RETURNED / NO_ROUTE"]
    RET -->|"Broker ACK after return"| RR["UNROUTABLE_CONFIRMED"]
    RET -->|"Broker NACK or disconnect"| RU["RETURNED + handle per policy"]
    NACK --> RETRY["Retry with backoff<br/>same eventId"]
    UK --> RETRY
    RETRY --> REG
    ACK --> DONE["Mark outbox published<br/>when routing policy satisfied"]
```

The diagram shows **application logical states**, not states automatically saved by the broker. `basic.return` and confirm are **two signals**, so `RETURNED` can appear before confirm ACK; never prematurely conclude "published successfully" from ACK if a return was recorded.

### 6.2. Which state counts as completed?

A practical decision table:

| Signal | Conclusion publisher can draw | Action |
|---|---|---|
| ACK, no return, routing valid per contract | Broker confirmed publish; routed to queue(s) per routing path (does not prove consumer processed) | Mark `PUBLISHED` per policy if appropriate |
| ACK and `basic.return` occurred | Broker processed publish yet found no final destination queue | Keep/set `UNROUTABLE`, inspect topology, do not treat as business success |
| NACK | Broker did not confirm publish success | Retry/backoff or investigate, keep in outbox |
| Past deadline without confirm | **UNKNOWN**, cannot be sure message did not arrive | Alert, recover, and retry with idempotency |
| Channel/connection closed before confirm | **UNKNOWN** for unresolved outstanding items | Retire old generation, do not mix with new channel sequences |
| Publish call throws exception | Outcome may be unknown depending on failure timing | Handle by exception type; do not assume "not sent" by default |
| Confirm ACK yet consumer has not ACKed | Publish path confirmed, consumer incomplete | Track consumer/queue separately |

**Do not put a TTL on the pending map and treat expired messages as "definitely failed"**: a timeout means **no confirmation arrived**, not proof the broker rejected it.

## 7. Java AMQP 0.9.1 example: tracking pending and async callbacks

This is a self-contained lab program using:

- **One connection and one publisher channel**, never shared concurrently.
- A fresh durable queue per run, with no consumer started during the test.
- `confirmSelect()` and both confirm callbacks.
- `ConcurrentSkipListMap<Long, Pending>` to correlate `seq → eventId`.
- `CountDownLatch` to **wait for lab completion**, not blocking **after each publish**.
- `mandatory=true` and a return callback.
- Nine valid messages to the queue and **one message using a non-existent routing key**, to illustrate **ACK + RETURN**.

### 7.1. Environment requirements

Use JDK 17+ compatible with the Java client and RabbitMQ AMQP 0.9.1 running on `localhost:5672`. Example if an isolated Docker RabbitMQ is needed:

```bash
docker run -d --name rabbitmq-publish-confirm-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

If RabbitMQ is already on that port, do not launch a conflicting container; change the host port and app configuration. The `labuser/labpass` credentials are for local labs only, never shared/production environments.

Maven dependency for AMQP 0-9-1 Java client:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

This version gives the lesson a concrete reproducible baseline; cross-check supported releases and your project's dependency management when deploying.

### 7.2. Program

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class AsyncPublisherConfirmsLab {
    private static final int MESSAGE_COUNT = 10;

    record Pending(String eventId, long startNanos) { }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String queue = "lab.confirms."
                + UUID.randomUUID().toString().substring(0, 8);

        ConcurrentNavigableMap<Long, Pending> outstanding =
                new ConcurrentSkipListMap<>();
        Set<String> returnedIds = ConcurrentHashMap.newKeySet();
        CountDownLatch allConfirmed = new CountDownLatch(MESSAGE_COUNT);
        AtomicInteger acked = new AtomicInteger();
        AtomicInteger nacked = new AtomicInteger();

        try (Connection connection =
                     factory.newConnection("lab-publisher-confirms");
             Channel channel = connection.createChannel()) {

            channel.queueDeclare(queue, true, false, false, null);
            channel.confirmSelect();

            // Callback returning messages with no final route.
            channel.addReturnListener(returned -> {
                String id = returned.getProperties().getMessageId();
                returnedIds.add(id);
                System.out.println("RETURN eventId=" + id
                        + " reason=" + returned.getReplyText());
            });

            // Confirm callback may run on client's I/O thread.
            channel.addConfirmListener(
                (tag, multiple) -> complete(
                        outstanding, tag, multiple, true,
                        allConfirmed, acked, nacked),
                (tag, multiple) -> complete(
                        outstanding, tag, multiple, false,
                        allConfirmed, acked, nacked)
            );

            for (int i = 1; i <= MESSAGE_COUNT; i++) {
                String eventId = UUID.randomUUID().toString();
                String routingKey = (i == MESSAGE_COUNT)
                        ? queue + ".missing" : queue;

                String body = "event-" + i;
                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("text/plain")
                                .contentEncoding("UTF-8")
                                .deliveryMode(2)
                                .build();

                // Fetch seq and put PENDING BEFORE basicPublish.
                long seq = channel.getNextPublishSeqNo();
                outstanding.put(
                        seq, new Pending(eventId, System.nanoTime()));

                channel.basicPublish(
                        "", routingKey, true, properties,
                        body.getBytes(StandardCharsets.UTF_8));

                System.out.printf(
                        "SEND seq=%d id=%s key=%s pending=%d%n",
                        seq, eventId, routingKey, outstanding.size());
            }

            // Wait after sending the whole batch, NOT per publish.
            boolean finished =
                    allConfirmed.await(15, TimeUnit.SECONDS);

            if (!finished || !outstanding.isEmpty()) {
                System.err.println(
                        "UNKNOWN: outstanding=" + outstanding.size());
                for (Map.Entry<Long, Pending> entry :
                        outstanding.entrySet()) {
                    System.err.println(
                            "  seq=" + entry.getKey()
                            + " id=" + entry.getValue().eventId());
                }
                throw new IllegalStateException(
                        "Some messages did not receive publisher confirm");
            }

            System.out.printf(
                    "CONFIRMS: ACK=%d NACK=%d RETURN=%d%n",
                    acked.get(), nacked.get(), returnedIds.size());

            // No consumer: nine routed messages remain Ready
            // unless affected by other actions/TTL/overflow.
            int ready = channel.queueDeclarePassive(queue)
                    .getMessageCount();
            System.out.println("READY in " + queue + " = " + ready);

            if (nacked.get() != 0
                    || acked.get() != MESSAGE_COUNT
                    || returnedIds.size() != 1
                    || ready != MESSAGE_COUNT - 1) {
                throw new IllegalStateException(
                        "Unexpected result; inspect broker/topology");
            }

            System.out.println("PASS: All confirms tracked");
            System.out.println(
                    "Remaining lab queue: " + queue);
        }
    }

    private static void complete(
            ConcurrentNavigableMap<Long, Pending> outstanding,
            long deliveryTag,
            boolean multiple,
            boolean ack,
            CountDownLatch done,
            AtomicInteger acked,
            AtomicInteger nacked) {

        if (multiple) {
            // Snapshot only to iterate over keys to settle.
            List<Map.Entry<Long, Pending>> entries =
                    new ArrayList<>(
                            outstanding.headMap(
                                    deliveryTag, true).entrySet());

            for (Map.Entry<Long, Pending> entry : entries) {
                if (outstanding.remove(
                        entry.getKey(), entry.getValue())) {
                    settled(entry.getKey(), entry.getValue(),
                            ack, done, acked, nacked);
                }
            }
        } else {
            Pending pending = outstanding.remove(deliveryTag);
            if (pending != null) {
                settled(deliveryTag, pending,
                        ack, done, acked, nacked);
            }
        }
    }

    private static void settled(
            long seq,
            Pending pending,
            boolean ack,
            CountDownLatch done,
            AtomicInteger acked,
            AtomicInteger nacked) {

        if (ack) {
            acked.incrementAndGet();
        } else {
            nacked.incrementAndGet();
        }

        long durationNanos = System.nanoTime()
                - pending.startNanos();

        System.out.printf(
                "%s seq=%d id=%s latencyMs=%.2f%n",
                ack ? "ACK" : "NACK",
                seq,
                pending.eventId(),
                durationNanos / 1_000_000.0);

        done.countDown();
    }
}
```

**Why is this example right for asynchronous confirms?**

1. The publisher submits a **batch of 10 messages** before awaiting the latch; there is no `waitForConfirmsOrDie` after each message.
2. Sequence is fetched and the map updated **before** calling `basicPublish`.
3. Callbacks **make no RabbitMQ RPC calls, do not republish, and do not sleep**; they only update data structures, counters, and lab logs.
4. `ConcurrentSkipListMap` is safe as the publisher thread inserts entries and the callback thread removes them.
5. For `multiple=true`, the code settles **all entries ≤ `deliveryTag`**, using `remove(key, value)` to prevent double-settling under interleaved callbacks.
6. The final message uses a non-matching routing key on the **default exchange**; the broker can send `basic.return` and still confirm ACK. Thus the expected totals are **ACK=10, RETURN=1, READY=9**.
7. With no consumer, Ready counts are easy to observe. If another consumer or TTL/overflow policy is active, Ready may differ.

**Limitations of the lab code:** the map and latch live in RAM and are lost on process crash. If `basicPublish` throws mid-loop, some entries may sit in **UNKNOWN** state; the lab halts with an exception instead of silently marking success. Production needs pending linked to a durable outbox, channel shutdown handling, timeouts, and retries. The example also does not force NACKs; real NACKs depend on broker errors/conditions.

### 7.3. Sample output

```text
SEND seq=1 id=<uuid-1> key=lab.confirms.xxxxxxxx pending=1
SEND seq=2 id=<uuid-2> key=lab.confirms.xxxxxxxx pending=2
...
RETURN eventId=<uuid-10> reason=NO_ROUTE
ACK seq=1 id=<uuid-1> latencyMs=...
...
CONFIRMS: ACK=10 NACK=0 RETURN=1
READY in lab.confirms.xxxxxxxx = 9
PASS: All confirms tracked
```

`SEND` and `ACK` lines may interleave; pending counts on each line can rise and fall depending on callback speed. That is the hallmark of asynchronous execution, **not a bug**.

**Note:** the program creates a new durable queue on each run to avoid stale data. After observing, delete only your own lab-named queues via the Management UI; never purge other queues or delete Docker volumes on a shared broker.

### 7.4. What if you want to test NACK?

You can create a **dedicated classic queue** with a small `max-length` and `overflow=reject-publish`, run no consumer, and publish more messages than the limit. Once the queue rejects additional messages, the broker can emit corresponding publisher confirm **NACKs**. Configure the policy and verify it takes effect before testing; for messages fanned out to multiple queues, a NACK does not guarantee no queue received them. Never try to provoke NACKs by shutting down a production broker.

## 8. Bounded outstanding: never let the pending map grow without limit

If a publisher emits 20,000 messages/second while confirm latency spikes to several seconds, the outstanding count can grow huge.

By steady-state estimation:

\[
\text{Average outstanding} \approx
\text{Publish rate} \times \text{Confirm latency}
\]

For example, `4,000 msg/s × 0.25 s = 1,000 messages` pending on average. If latency climbs to 3 seconds, pending backlog can reach around **12,000 messages**; with 5 KiB payload retained in RAM per entry, bodies alone take ~58.6 MiB, before object/metadata overhead.

**This is a planning estimate**, not a strict queueing guarantee under all conditions. To stay safe, publishers must enforce a **max outstanding window** and have a way to pause/throttle incoming work when full.

### 8.1. Semaphore or bounded queue

One pattern inside a **dedicated publisher worker**:

```java
Semaphore permits = new Semaphore(1000);

// On the publishing thread, before obtaining a sequence:
boolean acquired = permits.tryAcquire(2, TimeUnit.SECONDS);
if (!acquired) {
    // Keep event in outbox, report "overloaded", or
    // throttle upstream; never silently drop the event.
    throw new IllegalStateException(
            "Publisher outstanding window exhausted");
}

// Only after acquiring successfully:
// seq = channel.getNextPublishSeqNo()
// outstanding.put(seq, event)
// channel.basicPublish(...)

// In the callback when entry is settled by ACK/NACK EXACTLY ONCE:
// permits.release();
```

This is a **mechanism outline**, not a complete class. Complete code must:

- Settle every entry **exactly once**; avoid double-releasing permits if callbacks fire multiple times or race with timeouts.
- Never discard or mark an event succeeded if the publish method throws and broker receipt is unknown.
- When channel/connection drops, retire old-generation pending entries per `UNKNOWN` policy and restore capacity for new workers while retaining outbox events.
- Never call `acquire()` or wait on I/O inside a callback thread; block only on appropriate intake/dispatch threads.
- Enforce an **outstanding byte** limit as well, not just entry count; 1 KiB and 1 MiB messages have very different costs.

### 8.2. Sizing the send window from metrics

Measure:

- Publish rate and confirm latency `p50/p95/p99`.
- Current pending count and oldest pending age.
- Thread/channel counts and body sizes.
- Memory headroom, disk alarms, and broker flow control.
- Ingress SLA/API requirements and outbox capacity to hold backlog in the DB.

Never treat `1000` from the example as a universal default for every workload. Raising the window can improve throughput under high RTT, yet raising it too far balloons RAM usage and the count of uncertain-outcome events upon disconnect.

### 8.3. Throttling upstream when the window is full

Options:

| Work source | Handling when window is full |
|---|---|
| DB outbox relay | Pause fetching new records, wait for pending to drain; do not mark outbox `SENT` |
| HTTP API with clear SLO | Persist request to DB/outbox before returning accepted; if unable to accept more, return controlled error/overload |
| Batch import | Pause batch; resume later from checkpoint |
| Best-effort telemetry | Allow metered sampling/dropping if permitted by product contract |
| Payment/order events | Never drop silently; retain durable source and alert on load |

Publisher confirms verify send handling, **not act as an automatic rate-limiting algorithm**.

## 9. Timeouts, connection loss, and automatic recovery

### 9.1. Two different kinds of timeouts

- **Application publish timeout:** no ACK/NACK observed for an event before an application-chosen deadline.
- **Connection/network/heartbeat timeout:** channel/connection closed or client detected link loss.

A publisher timeout **is not proof the broker definitely never persisted the message**. Mark the event undecided, retain the outbox record, and retry once recovery conditions are met.

### 9.2. Using monotonic time

Measure in-process latency with `System.nanoTime()`, never wall-clock time for elapsed intervals because wall clocks can jump. If persisting deadlines in a DB, use `Instant`/timestamps with operational rules, and never reuse `nanoTime` across restarts.

Example sweep logic **run by a monitor worker**:

```text
Each cycle:
  for each pending:
    if nowMonotonic - pending.startedAt > confirmationDeadline:
      state = UNKNOWN_OUTCOME
      log + metric + route to investigation/retry
      do not mark SENT
      do not assume the broker never received the message

  if overdue outstanding grows:
    throttle publishing / check connection / broker alarms
```

Resolve races between timeouts and late confirms via **atomic state transitions** (CAS, DB versioning, or compare-and-remove) so an event is neither marked ACKed nor retried endlessly. If a late confirm arrives for an old generation, handle it per designed state rules rather than mixing it into a new channel's sequences.

### 9.3. Connection/channel recovery

The RabbitMQ Java client offers **automatic connection/topology recovery** in many cases; it can restore connections, channels, listeners, and topology. Yet **it does not automatically guarantee unconfirmed publishes will be resent exactly once**.

```mermaid
sequenceDiagram
    participant APP as Publisher App
    participant OLD as Channel generation 1
    participant B as Broker
    participant NEW as Channel generation 2

    APP->>OLD: publish(seq=51, E51)
    APP->>OLD: publish(seq=52, E52)
    OLD->>B: Frames in transit
    B--xOLD: Connection fail
    Note over APP: E51/E52 UNKNOWN if unconfirmed
    APP->>NEW: Reconnect + confirmSelect
    Note over NEW: Sequences tracked under new generation
    APP->>NEW: Retry E51 with same eventId (if policy requires)
    NEW->>B: publish(new seq, E51)
```

**Never copy the `seq=51` map straight from the old channel to the new channel** and wait for the new channel to ACK seq 51. Sequences are channel-scoped; each generation needs its own map and fresh starting point.

Without an outbox or durable source, a process crash wipes the entire pending map. Never describe automatic recovery as an exactly-once solution.

### 9.4. Controlled application shutdown

For safer shutdown:

1. Stop accepting new publish work.
2. Wait for outstanding publishes to receive confirms within an operational deadline.
3. Ensure all remaining `PENDING/UNKNOWN` events are recorded in durable storage for restart recovery.
4. Ensure retry workers stop taking new work before closing connections.
5. Close channels/connections after handling pending state per policy.
6. After restart, recover from the outbox and retry unresolved events, accepting possible duplicates and relying on consumer idempotency.

Never call `pending.clear()` and pretend all messages succeeded just because the app is shutting down.

## 10. Spring AMQP: `CorrelationData` instead of manual sequence tracking

In Spring AMQP, `RabbitTemplate` and `CachingConnectionFactory` manage connections/channels. Applications usually do not call `getNextPublishSeqNo()` directly; instead they use **`CorrelationData`** to correlate confirm results with events.

### 10.1. Configuration

Example `application.yml` for Spring Boot with RabbitMQ AMQP 0.9.1:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Configure password via SPRING_RABBITMQ_PASSWORD
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    cache:
      channel:
        size: 25
```

- `publisher-confirm-type: correlated`: Spring tracks each publish by correlation ID.
- `publisher-returns: true` and `mandatory: true`: enables detecting messages with no final destination queue.
- `channel cache`: reduces churn; do not treat `size` as a hard cap on channels without an appropriate checkout timeout.
- Properties and starters must match your Spring Boot version; do not mix AMQP 1.0 starters with Spring Rabbit AMQP 0.9.1 APIs.

### 10.2. Tracking futures by `eventId`

The service snippet below illustrates **registering pending before sending** and handling results asynchronously. `CorrelationData.getFuture()` holds the `Confirm`; `getReturn()` holds the returned message if any and is populated by the framework before the future completes with ACK when callbacks are properly active.

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    // For LAB observation only;
    // production requires durable storage/outbox.
    private final Map<String, String> pending =
            new ConcurrentHashMap<>();

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String payload) {
        CorrelationData correlation = new CorrelationData(eventId);

        // Register completion before convertAndSend.
        pending.put(eventId, "PENDING_CONFIRM");

        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                pending.put(eventId, "UNKNOWN");
                System.err.println("UNKNOWN id=" + eventId);
                return;
            }

            if (!confirm.isAck()) {
                pending.put(eventId, "NACK");
                System.err.println("NACK id=" + eventId
                        + " reason=" + confirm.getReason());
                return;
            }

            if (correlation.getReturn() != null) {
                pending.put(eventId, "UNROUTABLE");
                System.err.println("RETURNED id=" + eventId
                        + " reason="
                        + correlation.getReturn().getReplyText());
                return;
            }

            pending.put(eventId, "ACKED");
            System.out.println("ACK id=" + eventId);
        });

        try {
            rabbitTemplate.convertAndSend(
                    "", "lab.orders.events", payload,
                    message -> {
                        message.getMessageProperties()
                                .setMessageId(eventId);
                        return message;
                    },
                    correlation);
        } catch (RuntimeException sendFailure) {
            // Cannot immediately assume "not sent":
            // record UNKNOWN, let retry/outbox handler decide.
            pending.put(eventId, "UNKNOWN");
            throw sendFailure;
        }
    }
}
```

**Important note about races in this example:** the future callback can complete very fast, while `convertAndSend` may throw at an uncertain stage. The demo stores status in a RAM map and **lacks an atomic state machine** to resolve races between send errors, confirms, and timeouts. In production, persist state via outbox/versioning/CAS and define evidence precedence when signals arrive concurrently.

To reduce reliance on global template callbacks, `CorrelationData.getFuture()` is convenient for per-event tracking. Spring also supports `RabbitTemplate.ConfirmCallback` and `ReturnsCallback`:

```java
template.setConfirmCallback((data, ack, cause) -> {
    // Handle ACK/NACK; data.getId() is the correlation ID.
});

template.setReturnsCallback(returned -> {
    // Handle no-route: returned.getReplyText(), routing key...
});
```

A `RabbitTemplate` supports **one callback of each kind**, so register centrally to prevent one service from overwriting another's callbacks. Never create a new template/connection per message just to "have separate callbacks."

### 10.3. Spring can attach returned messages before confirms

Per [Spring AMQP — Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html), when both returns and confirms are enabled, the returned message is attached to `CorrelationData` **before the future completes with ACK**, subject to the framework's callback guarantees/conditions. Thus the `confirm.isAck()` branch can also check `correlation.getReturn()` so unroutable events are not marked as business success.

**Never conclude `ACKED` means "reached the right business queue" when an alternate exchange exists**: the AE can route the message into a parking queue; from `mandatory`'s viewpoint, a queue received it so no return fires.

### 10.4. Bounded pending in Spring

Spring abstracts away channels/sequences, yet **does not automatically enforce all business outstanding limits**. An API can generate too many `CorrelationData`/futures or outbox jobs while the broker slows down.

Set quotas at the **producer job executor/outbox relay** layer, monitor `pending.count` and `pending.bytes`, and apply backoff when thresholds are crossed. Callbacks should only update state or enqueue outcome events onto a worker queue; avoid holding callback threads for heavy DB transactions or long network RPCs.

## 11. Transactional outbox and retry classification

For critical workloads, the pending map is only a **temporary index**; the outbox record is the **durable source of truth**.

Example logical table:

```text
outbox_events
  event_id         PRIMARY KEY
  aggregate_id
  event_type
  payload
  publish_status   NEW / IN_FLIGHT / CONFIRMED / UNKNOWN / FAILED
  attempt_count
  next_attempt_at
  last_failure
  created_at
  updated_at
```

Workflow:

```mermaid
flowchart LR
    API["Order API"] --> DB["DB transaction:<br/>order + outbox NEW"]
    DB --> RELAY["Outbox relay"]
    RELAY -->|"Publish bounded batch"| B{"RabbitMQ"}
    B -->|"ACK, valid route"| YES["Outbox CONFIRMED"]
    B -->|"NACK / timeout / lost channel"| WAIT["UNKNOWN/RETRY"]
    WAIT -->|"Backoff + same eventId"| RELAY
    B --> Q[("Queue")]
    Q --> C["Idempotent consumer"]
```

For each event:

1. Relay claims `NEW/RETRY` records via suitable lease/locking.
2. Checks the outstanding window before publishing.
3. Sends with a stable `eventId` and system correlation ID.
4. Confirm ACK + valid routing policy → marks `CONFIRMED`.
5. NACK/UNKNOWN → keeps record, sets `next_attempt_at` with backoff/jitter.
6. If a retry reaches the broker again, the consumer relies on **`(subscriber, eventId)`** or a business idempotency key to prevent duplicate side effects.

**Do not delete the outbox record as soon as `basicPublish` returns.** Nor should you regenerate a new `eventId` on each retry of the same logical event.

### 11.1. Choosing a retry policy

| Situation | Handling direction |
|---|---|
| Broker temporarily unavailable | Backoff + jitter, circuit breaker, avoid reconnect spam |
| Confirm NACK due to queue overflow `reject-publish` | Throttle down, keep outbox, inspect backlog and load sources |
| Returned `NO_ROUTE` | Check bindings/routing; do not tight-retry with same broken config |
| Non-existent exchange / permission denied | Topology/permission error; halt infinite retries, alert to fix config |
| Confirm timeout | Unknown; keep outbox and retry safely per deadline |
| Confirm ACKed, then consumer fails | Track on consumer/retry/DLQ side; do not assume publisher must resend |
| Fanout publish to multiple queues, one queue NACKs | Possible partial success; requires per-subscription idempotency |

### 11.2. Do not retry directly inside the Java confirm callback

RabbitMQ tutorials warn against republishing directly inside the Java client's confirm callback because callbacks usually run on an I/O thread; RPC/publish calls there can cause deadlocks/latency spikes.

A safer pattern:

```text
Confirm callback
    ↓
Record NACK, enqueue eventId (without secrets/large payloads)
    ↓
Retry coordinator / outbox worker
    ↓
Read durable payload, check retry schedule, backoff
    ↓
Dedicated publishing worker/channel
```

If the retry result queue is also bounded, handle the full-queue case or rely on DB outbox polling; never let failed events vanish due to an unchecked `offer()` returning `false`.

## 12. Common pitfalls when managing pending confirms

### 12.1. Registering in the map after `basicPublish`

```java
channel.basicPublish(...);
outstanding.put(channel.getNextPublishSeqNo(), event);
```

Wrong because the sequence may already have advanced and the confirm can arrive before the map is written.

**Right:** fetch the sequence and `put` **before** publishing on the same channel.

### 12.2. ACK `multiple=true` removing only one message

```java
outstanding.remove(ackTag);
```

Correct when `multiple=false`, **wrong when `multiple=true`**. For multiple, settle all outstanding sequences ≤ `ackTag`.

### 12.3. ACK `multiple=false` yet clearing all smaller sequences

This is the opposite mistake. If ACK 10 arrives with `multiple=false`, messages 5 and 6 may still be pending; settle only seq 10.

### 12.4. Using sequence numbers as system-wide identifiers

Two different channels can share the same sequence numbers; channel recovery starts a new generation. Use separate maps per channel/generation and use `eventId` as the business identity.

### 12.5. Unbounded outstanding messages

When the broker enters flow control or a disk alarm, the pending map can grow unchecked. Use a bounded window, track pending age, and bound both message count **and bytes**.

### 12.6. Confirm ACK erasing no-route evidence

A returned message can still receive a confirm ACK. Check return status before marking a publish as satisfying business requirements.

### 12.7. Assuming callbacks run on the publishing thread

Callbacks and the publisher thread can execute concurrently. Use thread-safe structures, keep callbacks short, and never share one `Channel` across multiple publishing threads.

### 12.8. Timeout → infinite retry on the same broken connection

Slow confirms due to queue disk/quorum should not trigger a retry storm. Check network, connection state, broker alarms, queues, and outbox scheduling before increasing concurrency.

### 12.9. Measuring only ACK counts, not oldest pending message

Even with a high ACK rate, a few events can remain pending unusually long. Track latency histograms, oldest pending age, timeout rates, and break down by publisher channel/workload.

### 12.10. Clearing the map on disconnect and marking all entries as definitely FAILED

When the connection drops, some messages may already have been persisted by the broker while ACKs failed to arrive. They are **UNKNOWN**; retain them in the outbox, retry safely, and deduplicate downstream.

## 13. Observability and alerting

An asynchronous publisher dashboard should include:

| Metric | Meaning and usage |
|---|---|
| `publisher_messages_attempted_total` | Total publish calls, not logical event count |
| `publisher_confirms_ack_total` | Publishes ACKed by broker |
| `publisher_confirms_nack_total` | Publishes NACKed |
| `publisher_returns_total` | Mandatory messages with no final destination |
| `publisher_outstanding_count` | Current pending unconfirmed publishes |
| `publisher_outstanding_bytes` | Size of data/references currently waiting |
| `publisher_confirm_latency_seconds` | Histogram of time from send to confirm |
| `publisher_oldest_outstanding_seconds` | Age of oldest pending entry |
| `publisher_confirm_timeouts_total` | Pending entries exceeding deadline |
| `publisher_channel_recoveries_total` | Reconnect/channel recovery frequency |
| `publisher_window_saturation_ratio` | Outstanding / max allowed |
| `outbox_events_pending_total` | Durable workload not yet confirmed published |
| `outbox_retry_total` | Retried events grouped by stable cause |

**Metric label warning:** never use `eventId`, `messageId`, or sequence numbers as labels due to high cardinality. Keep these IDs in protected logs/traces, not metric labels. Do not log full payloads containing personal information.

### 13.1. Monitoring the broker simultaneously

On RabbitMQ, observe at the same time:

- Connection/channel counts, connection flow/blocked state, heartbeats, shutdowns.
- Queue Ready/Unacked, publish rates, confirm rates, memory/disk alarms.
- Queue type, durability, quorum leader/replica health if applicable.
- Unroutable/returned rates and exchange/binding topology.
- Message retention age, pending dead-letter/retry counts, and consumer drain rate.

Sometimes pending confirms rise not because the publisher has a bug, but because the broker is flushing durably, disk I/O is slow, or a quorum queue cannot meet confirmation quorum.

### 13.2. Simple capacity formula

With a maximum window of `W` outstanding messages and average confirm latency of `L` seconds, throughput is roughly bounded by:

\[
\text{Window-bound throughput} \lesssim W / L
\]

For example, `W=500`, `L=0.2 s` → window-bound limit of about **2,500 messages/s** if nothing else bottlenecks. If p99 latency spikes, actual throughput and SLA attainment can suffer; window size cannot substitute for broker and consumer tuning.

### 13.3. Example alerts

**Illustrative** thresholds (measure your real workload):

- Warning: outstanding stays at 70% of window for several minutes.
- Critical: ≥95% of window, rising confirm timeouts, or oldest pending exceeds SLA.
- Incident: repeated connection recoveries, disk alarms, or spiking NACKs/returns.
- Recovery: outstanding drops steadily, old pending items clear, outbox backlog shrinks.

Do not take `queue Ready=0` as proof all messages were confirmed; consumers may be draining the queue very fast.

## 14. Hands-on exercises to verify asynchronous behavior

**Context:** an app publishes events in a batch size of 10, then scales load. The goal is to verify the outstanding map and distinguish outcomes, not to benchmark absolute throughput.

### Exercise A — Watch pending rise and fall

1. Start the lab RabbitMQ and run the Java program from Section 7.
2. Observe `SEND seq=... pending=...` interleaved with `ACK` lines.
3. Record the peak pending count during the run.
4. Confirm the entry count drops to 0 after all confirms arrive.
5. Check Management UI to see nine Ready messages in the queue, since one intentionally used a non-existent routing key.

**Expected result:** 10 publishes; 10 ACK confirms; 1 return; 9 Ready. If consumers or TTL/overflow policies exist, adjust lab conditions before concluding.

### Exercise B — Pure `multiple` algorithm test

Suppose the map holds:

```text
{1:E1, 2:E2, 3:E3, 4:E4, 5:E5, 6:E6}
```

Manually trace the state after this callback sequence:

```text
1. ACK(tag=3, multiple=false)
2. ACK(tag=4, multiple=true)
3. NACK(tag=6, multiple=true)
```

**Explanation:**

- Step 1: only E3 is confirmed; pending holds 1,2,4,5,6.
- Step 2: E1, E2, E4 are confirmed because all remaining pending seq ≤ 4; E3 was already settled so it is not processed again.
- Step 3: E5, E6 are NACKed; map is empty.
- Totals: ACK=4, NACK=2. Never count E3 twice.

If writing unit tests for `complete(...)`, construct a mock map, invoke the method, and assert final state and callback invocation counts.

### Exercise C — Timeout test

1. In an **isolated lab**, set an unrealistically short app confirmation deadline, e.g., 1 ms.
2. Send a batch and observe messages marked `UNKNOWN` due to the unrealistic deadline.
3. Still inspect the broker/queue because timed-out messages **may have been accepted**.
4. Explain why auto-retrying without idempotency creates duplicates.
5. Raise the deadline based on real latency data and compare timeout counts.

**Never** force disconnects on a production broker just to test.

### Exercise D — NACK test on a full queue

1. Create a dedicated classic queue with `x-max-length=3` (or equivalent policy) and `overflow=reject-publish`.
2. With no consumer running, send five messages with publisher confirms.
3. Observe initial ACKs and subsequent NACKs as the queue starts rejecting.
4. Check how many entries remain in the pending map after all confirms arrive.
5. Explain where a retrying publisher must store events upon NACK.

Exact results depend on topology and concurrency; never force retry calls inside the confirm callback.

### Exercise E — Distinguish confirm ACK and `basic.return`

1. Register both confirm listener and return listener, with `mandatory=true`.
2. Send to a real queue via the default exchange.
3. Send to a routing key with no queue.
4. Log return + confirm for each `eventId`.
5. Conclusion: return fires for no-route, yet the broker can ACK both publishes.

### Exercise F — Recovery test

1. In a dedicated test environment, send a large batch and inject a network fault/broker stop while entries are pending.
2. Reconcile pre-fault outstanding entries with publisher logs and outbox.
3. Verify old-channel sequences are not mixed with the new channel.
4. Retry the old `eventId`s per policy, then verify consumer idempotency on duplicates.
5. Document the scenario where an ACK was lost even though the broker persisted the message.

**Never** practice killing connections/volumes on shared brokers or production clusters without a service-protection plan.

## 15. Self-check questions

1. Why does `basicPublish` returning not prove the broker accepted the message?
2. When should `confirmSelect()` be called, and is it connection-scoped or channel-scoped?
3. Why must `getNextPublishSeqNo()` and pending registration happen before `basicPublish`?
4. On `ACK(tag=20, multiple=false)`, should you remove all pending entries with `seq ≤ 20`?
5. On `NACK(tag=20, multiple=true)`, how many pending entries must be settled?
6. Which thread runs Java confirm callbacks, and why should you not republish directly inside them?
7. A `mandatory=true` message receives `basic.return` and then confirm ACK. Should the publisher mark business status "entered destination queue"?
8. When the connection drops before an ACK arrives, can you be certain the message was lost?
9. Why must every publisher channel have its own pending map or channel-generation key?
10. What resource does a bounded outstanding window protect? What happens without a limit?
11. Can a publisher sequence number be used to ACK a consumer delivery?
12. What does Spring's `CorrelationData.getFuture()` solve without manual sequence tracking?
13. Why must `getReturn()` be inspected alongside confirm correlation?
14. Does a NACK from one full queue in fanout prove no other queue received the message?
15. When should an outbox event remain `UNKNOWN` rather than `FAILED`?
16. Why is consumer idempotency still required even with publisher confirms enabled?

## 16. Production checklist

- [ ] Confirms enabled on the **actual publisher channel**, not per message.
- [ ] Correlated `channel-generation + sequence → eventId` or Spring `CorrelationData`.
- [ ] Registered pending before publishing so fast ACKs are never missed.
- [ ] Handled both `multiple=false` and `multiple=true` for ACK/NACK.
- [ ] Did not assume confirmations always arrive in publish order.
- [ ] Confirm callbacks perform no blocking RPCs and do not republish on the callback thread.
- [ ] Bounded outstanding count and bytes, with explicit policy when window is full.
- [ ] Tracked p50/p95/p99 latency, current pending, oldest pending, and timeouts.
- [ ] Classified NACK, returns, timeouts, channel close, and reconnect separately.
- [ ] Never equated publisher ACK with consumer ACK or business completion.
- [ ] When mandatory is enabled, tested no-route and handled returns.
- [ ] When using an alternate exchange, monitored parking queue and did not treat "no return" as reaching the business queue.
- [ ] Critical messages backed by durable outbox/source; RAM pending map is only a cache.
- [ ] Retries keep `eventId` stable, with backoff/jitter and downstream idempotency.
- [ ] Channel recovery increments generation; old outstanding entries marked `UNKNOWN` properly.
- [ ] Alerts exist for broker flow control, disk/memory alarms, and quorum/queue health.
- [ ] Never log sensitive payloads or put `eventId` in high-cardinality metric labels.
- [ ] Graceful shutdown and controlled replay procedures exist without silently wiping pending items.

## 17. Summary and references

**Four points to remember:**

1. **Outstanding publisher confirms list publishes awaiting ACK/NACK**, not messages "guaranteed never to have reached the broker." For reliability, correlate `eventId`, channel, and sequence.
2. **`multiple=true` confirms/rejects all outstanding sequences ≤ `tag`** on the same channel; `multiple=false` affects only one sequence. Avoid double-settling or dropping entries.
3. **Async confirms deliver efficiency only alongside a bounded window, timeouts/recovery, and an outbox**. Omitting these risks data loss or memory exhaustion even with confirms enabled.
4. **Confirm ACK, `basic.return`, and consumer ACK reflect different milestones**. Broker confirmation alone never proves a message was processed exactly once by business logic.

Official technical documentation:

1. [RabbitMQ Tutorial #7 — Reliable Publishing with Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): `getNextPublishSeqNo`, outstanding map, single/multiple callbacks, async confirm strategies.
2. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): sequence/tag semantics, ordering, publisher-confirm ACK/NACK, and guarantee limits.
3. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): streaming confirms, channel recovery, mandatory returns, publisher flow control.
4. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel thread safety, callbacks, automatic recovery.
5. [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): lost connections, durability, and how apps must handle retries/idempotency.
6. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): publish confirmation, queue replication, and data safety.
7. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `reject-publish` overflow and publisher NACK.
8. [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, returns, and `CorrelationData.getFuture()`.
9. [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): channel cache and connection lifecycle.

A reliable publisher **does not just send messages**—it **knows which messages still await confirmation, handles every outcome accurately, and preserves the work source when outcomes are uncertain**. This foundation lets you design RabbitMQ systems resilient to network faults, broker restarts, full queues, and heavy loads without relying on false assumptions of publish success.

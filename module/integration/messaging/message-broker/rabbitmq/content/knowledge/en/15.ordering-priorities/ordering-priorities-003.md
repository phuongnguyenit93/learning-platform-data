# Multiple Producers, Multiple Channels, and Message Interleaving

**Chapter:** Ordering and Priorities  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — asynchronous messaging systems with RabbitMQ, exchanges, queues, bindings, routing, Java/Spring AMQP; relating to publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load control, security, and cluster operations.

Suppose an e-commerce system has two producers sending events to the same `orders.events` queue:

- **Producer A** sends `A1, A2, A3` sequentially.
- **Producer B** sends `B1, B2, B3` sequentially.

When the two producers use **two separate AMQP channels**, RabbitMQ may record a sequence like:

```text
A1, B1, B2, A2, A3, B3
```

Or:

```text
B1, A1, B2, A2, B3, A3
```

Both outcomes are valid as long as **A's own order** remains `A1 < A2 < A3` and **B's own order** remains `B1 < B2 < B3`. The broker has no obligation to order all messages globally according to when two application threads called `basicPublish` on different channels.

This is why assumptions such as "A published 2 ms before B so A is definitely ahead of B in the queue" or "RabbitMQ queues are FIFO so all producers are sorted by timestamp" often lead to design defects.

> **Core rule:** Under normal queue conditions, messages sent **sequentially on the same channel** are enqueued in publish order on each destination queue. Sequences sent from **multiple connections/channels** may be routed **concurrently and interleaved** by the broker. Queue FIFO is FIFO by **enqueue order**, not a global order fabricated from producer clocks.

This lesson focuses on **interleaving across producers/channels**, while distinguishing enqueue, delivery, business processing, consumer ACK, and publisher confirm orders. We then build verification methods and solutions when business requirements truly demand ordering.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the ordering guarantee when publishing sequentially on **one AMQP channel**.
2. Distinguish producer processes, Java threads, TCP connections, AMQP channels, and logical event streams.
3. Predict **valid interleavings** when two producers/channels publish to the same queue.
4. Explain why timestamps, log order, `basicPublish` return, or publisher confirms cannot be relied upon to establish global order.
5. Distinguish **publish, enqueue, delivery, business commit, ACK, and confirm** orders.
6. Avoid sharing a Java client `Channel` across multiple threads publishing concurrently, which causes protocol-level **frame interleaving**.
7. Write a Java lab using **two publisher channels** and one reader to verify per-producer order.
8. Understand the impact of `RabbitTemplate` channel caching and multiple threads in Spring AMQP.
9. Design **per-aggregate-key** ordering using business sequence/version, outbox, partition routing, and a single processing lane per shard.
10. Distinguish multi-producer interleaving from reordering caused by **priority, multiple consumers, requeue/redelivery, or publish retries**.
11. Write a test oracle that accepts arbitrary interleavings while catching order violations within a stream.
12. Choose among SAC queues, sharding, and streams when ordering or replayability is needed.

## 2. Background Model: Multiple Concepts of "Order"

A message passes through different milestones:

```mermaid
flowchart LR
    APP["Business event<br/>version/sequence"] --> CALL["Producer calls<br/>basicPublish"]
    CALL --> WIRE["Frames on<br/>one AMQP channel"]
    WIRE --> EX{"Exchange routing"}
    EX --> Q[("Queue enqueue order")]
    Q --> DEL["Consumer delivery"]
    DEL --> BIZ["Business commit"]
    BIZ --> ACK["Consumer ACK"]
    EX -.->|"Publisher confirms<br/>separate return path"| CONF["Publisher ACK/NACK"]
```

Different types of order have distinct meanings:

| Order Type | Definition | Should It Be Used as Business Order? |
|---|---|---|
| **Business sequence** | Monotonically increasing version for the same order/account/aggregate | **Yes**, if atomically allocated and verified |
| **Thread invocation** | When a Java thread calls `basicPublish` | Insufficient across multiple threads |
| **Channel publish order** | Order of publishes received by the broker on the same channel | Guaranteed per channel, does not form a global order |
| **Queue enqueue order** | Order in which messages are written into a specific queue | Normal queues serve FIFO by this order |
| **Delivery order** | Order in which the broker dispatches deliveries to consumer(s) | Can be affected by priority, redelivery, multiple consumers |
| **Processing/commit order** | Order in which business updates to DB/API complete | Depends on concurrency and retries |
| **Consumer ACK order** | Order in which ACKs reach the broker | Not necessarily commit order across multiple threads |
| **Publisher confirm order** | Order in which the broker ACKs/NACKs publishes | **May differ** from publish order; do not infer global order |

An "in-order" system must specify **which kind of order** and **within what scope**: per channel, per queue, per `orderId`, or system-wide.

### 2.1. Formulating the Problem as an Order Relation

Suppose producer A emits:

```text
A1 ≺ A2 ≺ A3
```

Producer B emits:

```text
B1 ≺ B2 ≺ B3
```

If the two producers are independent on two channels, the broker must preserve order **within each sequence** within the enqueue guarantee scope, with no natural constraint between `Ai` and `Bj`. A valid combined sequence is:

```text
A1, B1, A2, B2, B3, A3
```

A sequence **inconsistent** with the assumption "A sent A1,A2,A3 sequentially on the same channel with no retry/priority" is:

```text
A2, A1, B1, A3, B2, B3
```

This is not a rule that "A must always precede B"; it solely protects **relative order within each stream**.

## 3. What Does RabbitMQ Guarantee for One Channel?

According to [RabbitMQ — Queues, Message Ordering](https://www.rabbitmq.com/docs/queues):

> Messages published on **one channel** are enqueued in **publish order** in every queue to which they are routed.

Interpretation:

```mermaid
flowchart LR
    P["Publisher A"] --> C["Channel C1"]
    C -->|"publish A1 → A2 → A3"| X{"Exchange"}
    X --> Q1[("Queue Q1<br/>A1,A2,A3")]
    X --> Q2[("Queue Q2<br/>A1,A2,A3")]
```

If A publishes `A1, A2, A3` sequentially on C1 and all three route to Q1, RabbitMQ guarantees the corresponding enqueue order at Q1. If they also route to Q2, the relative order of C1's publishes is preserved at Q2.

**However, this does not mean:**

- `A1` always **finishes processing** before `A2` when there are multiple consumers/threads.
- Identical global order across **multiple queues** when other channels also publish concurrently.
- Requeued messages will be **observed by all consumers** in their original order.
- Publisher confirms must arrive in the exact publish order.
- A DB business transaction and a channel publish execute as a single atomic transaction.

### 3.1. "One Channel" Is Not "One Producer Process"

A single JVM can use:

```text
Connection X
 ├─ Channel C1 → Publisher Thread A
 ├─ Channel C2 → Publisher Thread B
 └─ Channel C3 → Publisher Thread C
```

All three channels share **one TCP connection** yet remain **three independent logical AMQP streams**, so messages can interleave when routed by the broker to the same queue.

Conversely, one publisher process can open multiple connections, or Spring's `RabbitTemplate` may borrow different channels from a cache. Being in "the same application" **does not** create a publish order guarantee.

### 3.2. When Does Per-Producer Ordering Also Disappear?

If producer A **sends concurrently** A1 and A2 on two channels, the "sequential single channel" rule no longer holds for A1/A2:

```text
Producer A
  Thread 1 → Channel C1 → A1
  Thread 2 → Channel C2 → A2

The queue may receive A2 before A1,
even if the application considers A1 an earlier event.
```

To deduce A's own order, you must prove A truly has a **sequential publish stream on the same channel** or has sequence/reordering logic at the business layer.

## 4. Interleaving Across Multiple Channels and Connections

### 4.1. Two Channels on the Same Connection

```mermaid
flowchart LR
    A["Producer A"] --> C1["Channel 1<br/>A1,A2,A3"]
    B["Producer B"] --> C2["Channel 2<br/>B1,B2,B3"]
    C1 --> X{"orders.events"}
    C2 --> X
    X --> Q[("orders.work<br/>A1,B1,B2,A2,A3,B3<br/>(one possibility)")]
```

RabbitMQ processes sequences on different channels **concurrently**. The queue ends up with an actual enqueue order, yet the application **cannot uniquely predict** how two sequences interleave based on function call order across threads.

### 4.2. Two Connections or Two Pods

```text
Pod A, connection 1, channel 1: A1 → A2 → A3
Pod B, connection 2, channel 1: B1 → B2 → B3

The queue may contain:
  B1, A1, A2, B2, B3, A3
```

Factors influencing arrival/routing timing include: network latency, OS scheduler, TCP buffers, connection distribution across nodes/proxies, serialization speed, flow control, broker CPU, and disk/quorum activity.

**No shared producer clock** is used by RabbitMQ by default to sort messages across multiple channels by business time.

### 4.3. Fanout to Multiple Queues

If one channel emits A1 then A2 and both enter Q1/Q2, the order **A1 before A2** is preserved on each queue under normal queue conditions.

When channel B also emits B1/B2 concurrently:

```text
Q1: A1, B1, A2, B2
Q2: B1, A1, B2, A2
```

This is an **illustration that should not be ruled out in application contracts**: never require two queues to exhibit the exact same "global interleaving" across channels when the protocol does not issue such a global order. What can be verified is the relative order of **A1 before A2** and **B1 before B2** inside each queue absent reordering policies.

Even if a real topology frequently yields identical interleavings across queues, never treat that as a valid contract across races, nodes, and versions.

### 4.4. Multiple Bindings Do Not Duplicate Messages in the Same Queue

If a publish matches multiple bindings leading to the same queue, RabbitMQ does not place multiple copies in **that same queue** merely due to multiple routing paths. Each destination queue receives one queued copy per matching publish.

If two messages with the same `eventId` appear in the same queue, check for **two publishes, retries, or replays** before concluding that bindings "duplicated" them.

## 5. Why Timestamps, Log Order, and Broker Sequences Are Insufficient

### 5.1. Producer Timestamps Are Not Broker Enqueue Order

Two pods can experience clock skew or different delays:

```text
Producer A logs:
  10:00:00.001 publish A1

Producer B logs:
  10:00:00.003 publish B1

Broker enqueue order may be:
  B1 before A1
```

Timestamps do not govern broker routing order, especially when network jitter, GC pauses, or retries occur.

Even if NTP clocks are reasonably synchronized, that does not establish **linearizable global publish ordering** across multiple channels.

### 5.2. `basicPublish` Returning Is Not a Broker Clock

`channel.basicPublish(...)` is a protocol send API. It does not wait for the broker to route/persist successfully by default.

```java
channelA.basicPublish(..., bodyA);
channelB.basicPublish(..., bodyB);
```

These two calls are on different channels; one call **returning before** the other does not prove the broker enqueued the corresponding messages in return order.

### 5.3. Publisher Confirms Have Per-Channel Sequence Numbers

`confirmSelect()` enables publisher confirms on an **individual channel**. `getNextPublishSeqNo()` yields the next sequence number on that channel.

```java
channelA.confirmSelect();
long seqA = channelA.getNextPublishSeqNo();

channelB.confirmSelect();
long seqB = channelB.getNextPublishSeqNo();

// seqA=1 and seqB=1 can completely coexist;
// they are not the same global message.
```

**Two channels can both emit `sequence=1`.** Publish sequence numbers do not establish cross-channel ordering.

Moreover, RabbitMQ can emit confirms asynchronously, batch ACKs with `multiple=true`, or emit them out of publish order because messages differ in persistence/routing paths. Never treat an earlier confirm callback as meaning "message was enqueued first."

### 5.4. Consumer Delivery Tags Are Also Per-Channel

A consumer receiving delivery tag 7 on channel C is completely unrelated to tag 7 on channel D. Delivery tags identify **a delivery** for ACK/NACK, not a global ordering key or business sequence.

**Summary:** to represent business order, you need a **business version/sequence** allocated by an authoritative source, not RabbitMQ publish sequences, delivery tags, or local timestamps.

## 6. A Classic Problem: Creating and Canceling an Order

Suppose a database updates an `orderId` in strict order:

```text
Version 1: OrderCreated
Version 2: OrderPaid
Version 3: OrderCancelled
```

Yet applications publish on three separate channels:

```mermaid
flowchart LR
    API["Order API<br/>v1 Created"] --> C1["Channel 1"]
    PAY["Payment service<br/>v2 Paid"] --> C2["Channel 2"]
    CANCEL["Cancellation worker<br/>v3 Cancelled"] --> C3["Channel 3"]
    C1 --> Q[("orders.events")]
    C2 --> Q
    C3 --> Q
```

A resulting enqueue order could be:

```text
OrderCancelled(v3), OrderCreated(v1), OrderPaid(v2)
```

RabbitMQ did not "sort incorrectly"; **business order** was emitted across independent channels with no transport-level ordering relationship.

If the consumer applies `OrderCancelled` before seeing `OrderCreated`, the outcome can be wrong unless the handler checks version/state.

### 6.1. What Must Happen at the Source

Do not treat "assigning a version" as attaching a number from a clock or a per-pod local counter. Allocate versions from a contention-controlled source:

- Update the aggregate in a **DB transaction** with locking/optimistic concurrency.
- Increment `aggregateVersion` atomically in that transaction.
- Write the event to a **transactional outbox** alongside order state in the DB transaction.
- Enforce a unique constraint on `(aggregateId, aggregateVersion)` or an equivalent contract.
- Ensure the relay respects per-key order when emitting events, or let the consumer buffer/check versions.

If two producers modify the same aggregate without coordination, no FIFO queue can "fix" the race.

### 6.2. "Using One Channel" Still Needs an Order Owner

If two threads try to borrow a locked channel:

```text
Thread A has event v1
Thread B has event v2

B acquires lock first → publishes v2
A acquires lock next  → publishes v1
```

A lock **prevents two publish calls from running concurrently on the channel**, but **does not** automatically ensure v1 is called before v2. The order of **entering the coordinator** must match business version before serialization.

## 7. Java Client: Do Not Share a Channel for Concurrent Publishing

The [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) advises against sharing a `Channel` among multiple publishing threads. An AMQP `basic.publish` can comprise a method frame, content header, and body frames; if multiple threads unsafely interleave frames of multiple messages onto a shared channel, the broker may detect invalid protocol framing and close the **connection**.

### 7.1. Dangerous Anti-Pattern

```java
// INCORRECT: shared channel across two publishing threads.
// Illustrates a design bug only.
Channel shared = connection.createChannel();

executor.submit(() -> shared.basicPublish(
        "", "orders.work", null, bytesA));
executor.submit(() -> shared.basicPublish(
        "", "orders.work", null, bytesB));
```

Not only is order indeterminate; **wire-level frame interleaving** can trigger protocol exceptions.

### 7.2. Approach 1: Dedicated Channel per Publisher Thread

```java
Channel channelA = connection.createChannel();
Channel channelB = connection.createChannel();

// Thread A owns channelA, Thread B owns channelB.
// Both channels have separate confirm tracking.
```

This is safer regarding Java client concurrency, yet **does not establish global ordering** between A and B. It works when messages across producers are independent or consumers enforce version checks.

### 7.3. Approach 2: One Publisher Dispatcher Owning a Channel

```mermaid
flowchart LR
    A["Producer A"] --> IN["Bounded ordered event queue"]
    B["Producer B"] --> IN
    IN --> OWNER["Single publisher dispatcher<br/>managing domain sequence"]
    OWNER --> CH["Single AMQP channel"]
    CH --> EX{"Exchange"}
    EX --> Q[("Queue")]
```

This establishes a **publish order determined at the dispatcher**. For it to match business order, the dispatcher must receive events in validated domain version order; a `BlockingQueue` is FIFO only by **when threads enqueue into the internal queue**, not necessarily business order.

### 7.4. Approach 3: Channel Pool

A channel pool (e.g., via Spring `CachingConnectionFactory`) reuses channels with **exclusive checkout** per operation. This avoids channel creation overhead and prevents simultaneous use of the same channel **when configured properly**.

However, if two threads borrow two different channels, messages can still interleave. Caching a single channel and serializing checkouts orders publishes by **channel checkout order**, still not defining business order when threads run nondeterministically.

## 8. Java Lab: Two Producers, Two Channels, One Queue

The lab will **not assert a fixed interleaving**. Instead, it verifies that **each producer's own sequence remains strictly ascending** when the queue receives messages in enqueue order.

### 8.1. Environment

Requires RabbitMQ AMQP 0-9-1 on `localhost:5672`, JDK 17+, and Java client. You can run a dedicated lab broker:

```bash
docker run -d --name rabbitmq-ordering-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

**Create only if ports are free and in an isolated lab environment.** If another broker is already running for other lessons, change host ports, use separate queues, and do not purge/delete others' data. The example username/password are for local lab use only.

Maven dependency:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

The dependency version is an example compatible with Java client 5.x; in real projects, verify broker/client versions and dependency policies.

### 8.2. Test Design

- Declare **one fresh durable queue**, with no priority, TTL, overflow, or other consumers.
- Give each producer **its own channel** on the same connection.
- Call `confirmSelect` on both channels before publishing.
- Start two Java tasks nearly simultaneously via `CountDownLatch`.
- A publishes `A|1 … A|20` **sequentially** on channel A.
- B publishes `B|1 … B|20` **sequentially** on channel B.
- Wait for confirmations on both sequences.
- **Only after both publishers finish**, a separate reader channel fetches all 40 messages via `basicGet(autoAck=false)`, records their order, and ACKs each delivery.
- For each producer, assert `seq` in its observed subsequence is **strictly ascending**; do not assert A arrives before B or a specific number of A↔B transitions.

### 8.3. Standalone Java Program

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class MultiplePublishersInterleavingLab {
    private static final int PER_PRODUCER = 20;
    private static final long CONFIRM_TIMEOUT_MS = 10_000;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String queue = "lab.ordering."
                + UUID.randomUUID().toString().substring(0, 8);

        try (Connection connection =
                     factory.newConnection("ordering-interleaving-lab");
             Channel admin = connection.createChannel();
             Channel producerA = connection.createChannel();
             Channel producerB = connection.createChannel();
             Channel reader = connection.createChannel()) {

            // Explicitly declare a classic queue without x-max-priority;
            // avoid depending on the lab broker's default queue type.
            Map<String, Object> queueArgs =
                    Map.of("x-queue-type", "classic");
            admin.queueDeclare(queue, true, false, false, queueArgs);

            // SEPARATE confirm mode on each channel.
            producerA.confirmSelect();
            producerB.confirmSelect();

            CountDownLatch ready = new CountDownLatch(2);
            CountDownLatch start = new CountDownLatch(1);
            ExecutorService pool = Executors.newFixedThreadPool(2);

            try {
                Future<?> a = pool.submit(() -> {
                    try {
                        publishSeries(
                                producerA, queue, "A", ready, start);
                    } catch (Exception error) {
                        throw new IllegalStateException(
                                "Producer A failed", error);
                    }
                });

                Future<?> b = pool.submit(() -> {
                    try {
                        publishSeries(
                                producerB, queue, "B", ready, start);
                    } catch (Exception error) {
                        throw new IllegalStateException(
                                "Producer B failed", error);
                    }
                });

                if (!ready.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Publishers did not become ready");
                }
                start.countDown();

                // Wait for both publishers to finish AND be confirmed.
                a.get(30, TimeUnit.SECONDS);
                b.get(30, TimeUnit.SECONDS);

            } finally {
                start.countDown(); // Prevent tasks from hanging on setup failure.
                pool.shutdownNow();
            }

            int total = PER_PRODUCER * 2;
            int queued = admin.queueDeclarePassive(queue)
                    .getMessageCount();

            if (queued != total) {
                throw new IllegalStateException(
                        "Expected " + total
                                + " Ready messages, got " + queued);
            }

            List<String> observedOrder = new ArrayList<>();
            Map<String, Integer> lastSequence = new HashMap<>();
            Map<String, Integer> perProducerCount = new HashMap<>();
            Set<String> idsSeen = new HashSet<>();

            for (int i = 0; i < total; i++) {
                GetResponse response = reader.basicGet(queue, false);

                if (response == null) {
                    throw new IllegalStateException(
                            "Queue unexpectedly empty at index " + i);
                }

                String body = new String(
                        response.getBody(), StandardCharsets.UTF_8);
                String[] parts = body.split("\\|", -1);

                if (parts.length != 2) {
                    throw new IllegalStateException(
                            "Invalid body: " + body);
                }

                String producer = parts[0];
                int sequence = Integer.parseInt(parts[1]);

                if (!producer.equals("A") && !producer.equals("B")) {
                    throw new IllegalStateException(
                            "Unknown producer: " + producer);
                }

                if (sequence < 1 || sequence > PER_PRODUCER) {
                    throw new IllegalStateException(
                            "Out-of-range sequence: " + body);
                }

                if (!body.equals(response.getProps().getMessageId())) {
                    throw new IllegalStateException(
                            "MessageId mismatch: " + body);
                }

                if (!idsSeen.add(body)) {
                    throw new IllegalStateException(
                            "Unexpected duplicate: " + body);
                }

                int previous = lastSequence.getOrDefault(producer, 0);
                if (sequence != previous + 1) {
                    throw new IllegalStateException(
                            "Broken per-producer sequence: "
                                    + producer + " previous=" + previous
                                    + " current=" + sequence);
                }

                lastSequence.put(producer, sequence);
                perProducerCount.merge(producer, 1, Integer::sum);
                observedOrder.add(body);

                // Single reader channel, manual ACK each message.
                reader.basicAck(
                        response.getEnvelope().getDeliveryTag(), false);
            }

            if (perProducerCount.getOrDefault("A", 0) != PER_PRODUCER
                    || perProducerCount.getOrDefault("B", 0)
                            != PER_PRODUCER) {
                throw new IllegalStateException(
                        "Missing messages for A or B");
            }

            // Reader-side RPC ensures broker already received ACK frames first.
            int finalReady = reader.queueDeclarePassive(queue)
                    .getMessageCount();
            if (finalReady != 0) {
                throw new IllegalStateException(
                        "Expected empty Ready queue after reading");
            }

            System.out.println("Queue: " + queue);
            System.out.println("Observed order: " + observedOrder);
            System.out.println(
                    "PASS: A1..A20 and B1..B20 each stay ordered.");
            System.out.println(
                    "No assertion about a global A/B interleaving.");

            // Durable queue remains after program exits.
            // Only delete the exact printed queue name after recording results.
        }
    }

    private static void publishSeries(
            Channel channel,
            String queue,
            String producer,
            CountDownLatch ready,
            CountDownLatch start) throws Exception {

        ready.countDown();
        if (!start.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Start signal timed out: " + producer);
        }

        for (int seq = 1; seq <= PER_PRODUCER; seq++) {
            String id = producer + "|" + seq;

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(id)
                            .contentType("text/plain")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2)
                            .build();

            channel.basicPublish(
                    "", queue, properties,
                    id.getBytes(StandardCharsets.UTF_8));

            // Small pause to increase interleaving chance
            // in the lab. Does NOT guarantee interleaving.
            if (seq % 4 == 0) {
                Thread.sleep(1);
            }
        }

        channel.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);
        // No consumer runs before both publishers finish.
    }
}
```

### 8.4. Why Does the Code Not Share One Channel?

Each publisher task owns a `Channel`:

```text
Thread A → channel producerA
Thread B → channel producerB
Main     → admin channel, reader channel
```

No two publisher threads call `basicPublish` on the same channel. Thus the lab verifies **true cross-channel interleaving**, rather than inducing a dangerous race in AMQP frame encoding.

### 8.5. Illustrative Output

```text
Observed order: [
  A|1, B|1, A|2, B|2, B|3,
  A|3, A|4, B|4, A|5, ...,
  B|20, A|20
]
PASS: A1..A20 and B1..B20 each stay ordered.
No assertion about a global A/B interleaving.
```

This is an **illustrative sequence**, not actually executed output or a mandatory sequence. Real output could be all A before all B, all B before all A, or heavily interleaved.

**What to observe:** filter the output for values starting with `A|` → always `1..20`; filter for `B|` → always `1..20` under lab conditions.

### 8.6. Reading the Test Scope Accurately

The lab **only** verifies:

- A fresh queue with no priority, TTL, requeue, or competing consumers.
- Each publisher sends sequentially on its own channel.
- All publishes are ACKed by the broker before the reader begins.
- The reader calls `basicGet` sequentially from one channel to capture an **enqueue order snapshot**.

The lab does **not** prove completion order with multiple consumers, does not prove cluster failover, and does not guarantee any specific interleaving pattern.

RabbitMQ docs on strict ordering advise preferring **push consumers** over `basic.get` in production ordering architectures. Here `basicGet` is merely an **inspection tool on a quiescent queue** after publishers finish, not a production consumer pattern.

### 8.7. What to Check If the Lab FAILS

- Was another consumer reading from the queue during the test?
- Were message priority, TTL, overflow, or dead-letter/requeue policies active?
- Was the queue the right type, and was the queue name completely fresh?
- Did a producer inadvertently send `A|3` before `A|2` on **its own channel**?
- Did code retry a sequence number with a new publish, creating a duplicate?
- Did someone open Management UI **Get messages** with ACK/requeue and alter the queue?
- Did one publisher fail while execution proceeded to the read step?
- Were **messageId** and body parsed consistently with the same schema?

Never rush to conclude "RabbitMQ broke FIFO" before ruling out test interference with the queue.

## 9. Extended Experiment: Three Producers and Multiple Queues

Change `PER_PRODUCER` to 10, add producer C on a third channel, and route via one fanout exchange into Q1 and Q2 (using fresh queues per run).

Oracle:

```text
Per queue:
  count(A)=10, observed A-sequence=[1..10]
  count(B)=10, observed B-sequence=[1..10]
  count(C)=10, observed C-sequence=[1..10]

Do NOT assert:
  Q1 interleaving == Q2 interleaving
  A1 must precede B1
  timestamp(A2) < timestamp(C1) => A2 enqueued before C1
```

Separate two concepts here:

1. **Fanout** creates one queued copy of a single publish per destination queue.
2. **Multiple producers** issue multiple independent publish attempts that can interleave.

Do not confuse multiple subscription copies with duplicate logical events caused by publisher retries.

## 10. Spring AMQP: Why `RabbitTemplate` Does Not Preserve Global Order Automatically

`RabbitTemplate` can be shared across a multithreaded application, yet it typically acquires AMQP channels from `CachingConnectionFactory`. Threads calling `convertAndSend` close together may be leased **different channels**.

The [Spring AMQP — AmqpTemplate, Strict Message Ordering in a Multi-Threaded Environment](https://docs.spring.io/spring-amqp/reference/amqp/template.html) documentation explicitly notes that when thread 1 and thread 2 publish concurrently, you cannot assume the same channel is used, so message arrival order at the queue cannot be assumed to match a desired business order.

### 10.1. One Template, Multiple Threads

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class TwoThreadPublisherExample {
    private final RabbitTemplate template;

    public TwoThreadPublisherExample(RabbitTemplate template) {
        this.template = template;
    }

    public void sendConcurrently() {
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            pool.submit(() ->
                    template.convertAndSend(
                            "orders.events", "order.created", "A1"));
            pool.submit(() ->
                    template.convertAndSend(
                            "orders.events", "order.created", "B1"));
        } finally {
            pool.shutdown();
        }

        // Example explaining the mechanism; does not await futures and
        // does not prove ordering/success in this method.
    }
}
```

Just because `A1` precedes `B1` in source code, do not conclude the broker enqueues A1 before B1; the two tasks are scheduled independently by the executor.

### 10.2. Scoped Operations Do Not Serialize Multiple Callers

`RabbitTemplate.invoke(...)` creates a scope using the same dedicated channel for operations within **a single calling thread**:

```java
template.invoke(ops -> {
    ops.convertAndSend("", "orders.work", "A1");
    ops.convertAndSend("", "orders.work", "A2");
    return null;
});
```

Two publishes inside **one scope/thread** are channel-ordered. However, if two threads **each have their own `invoke`**, do not assume they share the same channel or obtain global ordering.

### 10.3. Bounded Channel Cache Size 1 and Checkout Timeout

Spring docs mention configuring a **bounded channel cache of size 1** with `channelCheckoutTimeout` to serialize publishes through a single publishing channel when needed. However:

- This coordinates **checkout/channel usage**, without assigning domain versions.
- Two callers can still acquire the channel in a scheduling order that differs from business order.
- If consumers or other workflows share the same connection factory, use a **separate publisher connection factory** to avoid contention.
- A single channel can reduce throughput or become a bottleneck; measure under realistic load.
- Never design strict aggregate ordering purely via a cache setting while ignoring source-of-truth order.

### 10.4. Separating Outbox Relay and Channel Ownership

A better pattern when per-`orderId` order is genuinely needed:

```mermaid
flowchart LR
    API["Order services"] --> DB[("Business DB + Outbox<br/>aggregateVersion")]
    DB --> S["Ordered relay / sharder"]
    S --> SH1["Shard 1<br/>single publisher owner"]
    S --> SH2["Shard 2<br/>single publisher owner"]
    SH1 --> C1["Channel C1"]
    SH2 --> C2["Channel C2"]
    C1 --> Q1[("Queue shard.1")]
    C2 --> Q2[("Queue shard.2")]
    Q1 --> W1["Single Active Consumer"]
    Q2 --> W2["Single Active Consumer"]
```

If the same `orderId` always maps to one shard and the relay emits versions **in order** per aggregate, each shard can process sequentially while shards run concurrently.

**Note:** an outbox table with multiple relay instances using `SELECT ... FOR UPDATE SKIP LOCKED` without per-aggregate control can pick **v2 before v1** (e.g., while v1 is locked by another worker). "Outbox prevents data loss" **does not automatically guarantee ordering**. Claiming/partitioning by key, gap handling, and retries must be explicitly designed.

## 11. How to Build Reliable Business Ordering

Business order should be defined via **`aggregateId` + `aggregateVersion`**.

Example payload:

```json
{
  "eventId": "01J-EXAMPLE-E102",
  "aggregateType": "Order",
  "aggregateId": "O-1001",
  "aggregateVersion": 2,
  "eventType": "OrderPaid",
  "occurredAt": "2026-11-28T08:30:00Z",
  "producerId": "payment-service",
  "schemaVersion": 1
}
```

`occurredAt` is useful for auditing/tracing, yet **does not** replace `aggregateVersion` for ordering logic. `eventId` is for idempotency; `aggregateVersion` is for logical ordering.

### 11.1. Allocating Versions in a DB Transaction

Concept:

```sql
BEGIN;

UPDATE orders
SET version = version + 1,
    state = 'PAID'
WHERE order_id = 'O-1001'
  AND version = 1;

-- Verify updated row count = 1.
-- New aggregate version is 2.
-- Insert outbox event in the same transaction.

INSERT INTO outbox_events (
    event_id, aggregate_id, aggregate_version,
    event_type, payload, status
) VALUES (
    'E-102', 'O-1001', 2,
    'OrderPaid', '{"orderId":"O-1001"}', 'NEW'
);

COMMIT;
```

In production, enforce a unique constraint on `(aggregate_id, aggregate_version)` and check the updated row count. If update fails due to version mismatch, handle optimistic concurrency; **never publish event v2** if the DB update did not actually commit.

### 11.2. Consumers Verify Versions

Consumers can apply a state machine:

```text
Current committed version of Order O-1001 = 1

Incoming v2:
  v2 == current + 1 → process, commit version=2, ACK

Incoming v1:
  v1 <= current → duplicate/stale, ACK after verification

Incoming v4:
  v4 > current + 1 → GAP
  DO NOT apply v4 immediately; bounded wait/retry/quarantine/resync
```

A GAP will not heal itself if v2/v3 were **never published** or landed in another shard. Gap timeouts, alerts, bounded retention, and investigation/replay procedures are needed; never let a poison event block every event in a queue indefinitely.

### 11.3. Idempotency Is Still Needed Alongside Versioning

An already-processed event can be redelivered if an ACK is lost. Version checks skip older events, yet are not always sufficient for **external side effects** (emails, payment APIs).

Use a `(consumerName, eventId)` key and DB transaction scoped to the subscription; for external APIs, pass an idempotency key or use an outbox for outgoing commands.

### 11.4. Do Not Enforce Global Ordering When Per-Key Ordering Suffices

Maintaining a global sequence for the entire system creates major bottlenecks and coupling. Most domains only require:

- All events for the same `orderId` in version order.
- All transactions for the same `accountId` in sequence order.
- Events across different orders may interleave and process concurrently.

A **partition-by-key** design preserves local ordering while scaling throughput.

## 12. Partition-by-Key: Preserving Order While Scaling

### 12.1. Stable Routing by Key

You can choose:

```text
shardIndex = stableHash(aggregateId) mod N

orderId=O-1001 → shard.2
orderId=O-1002 → shard.0
orderId=O-1003 → shard.2
```

Then bind a direct exchange:

```text
orders.sharded exchange (direct)
  routingKey=shard.0 → orders.shard.0
  routingKey=shard.1 → orders.shard.1
  routingKey=shard.2 → orders.shard.2
```

Publishers choose the routing key via the same stable algorithm. Within each shard, use one publisher/ordered relay and sequential consumer processing or SAC per requirements.

In RabbitMQ 4.4, **`x-modulus-hash` is a built-in exchange type**: the broker hashes the routing key and selects one bound queue, maintaining stable mapping while topology bindings stay unchanged. It **differs** from the *Consistent Hash Exchange* which requires enabling a separate plugin. `x-modulus-hash` remaps many keys when shard count changes; thus migration still requires control. If hashing in application code, use a stable algorithm/mapping and test same-key routing. See [RabbitMQ — Modulus Hash Exchange](https://www.rabbitmq.com/docs/modulus-hash-exchange).

### 12.2. Changing Shard Count Is a Migration

If changing `N=3` to `N=5`, the same `aggregateId` may hash to a different shard. Old messages remaining in shard 2 could be processed **after** newer messages in shard 4, breaking local order.

You need a plan:

- Freeze/drain or mark routing versions per aggregate.
- Do not publish new messages to the new shard until prior shards have completed earlier work.
- Maintain version checks at consumers.
- Monitor pending/gaps per aggregate.
- Controlled rollback preventing one aggregate from being processed in two places concurrently.

### 12.3. How Does Single Active Consumer Help?

A queue with argument `x-single-active-consumer=true` lets multiple consumers register while keeping only one active at a time. When the active consumer disappears, the broker selects a suitable standby to continue.

```java
Map<String, Object> args = new HashMap<>();
args.put("x-single-active-consumer", true);

channel.queueDeclare(
        "orders.shard.0", true, false, false, args);
```

**SAC only controls the active consumer; it does not reorder publishes from multiple channels.** If the broker enqueued v3 before v2, SAC cannot know v2 belongs earlier without version logic.

To reduce other sources of reordering:

- Active consumer handler processes sequentially; avoid arbitrary async task fan-out.
- Consider `prefetch=1` when simplifying completion order.
- Control requeues, dead-lettering, retries, and gaps.
- On failover, Unacked deliveries can be redelivered; idempotency remains mandatory.

## 13. Enqueue, Delivery, and Commit Order Are Three Separate Layers

### 13.1. Enqueue FIFO Does Not Mean Two Consumers Commit FIFO

```mermaid
sequenceDiagram
    participant Q as FIFO Queue
    participant A as Consumer A
    participant B as Consumer B
    participant DB as DB

    Q->>A: Deliver M1
    Q->>B: Deliver M2
    B->>DB: Commit M2 (50 ms)
    DB-->>B: OK
    B-->>Q: ACK M2
    A->>DB: Commit M1 (2 s)
    DB-->>A: OK
    A-->>Q: ACK M1
```

The broker can dequeue M1 before M2, yet the DB commits M2 before M1. If global sequential business effects are required, multiple competing consumers on one queue are usually **unsuitable**.

### 13.2. Prefetch and Internal Buffering

`prefetch=10` means the broker can pre-deliver ten unacked deliveries to a consumer. It does **not** spawn ten business worker threads; nor does it ensure M1 commits before M2 if the handler offloads them to a parallel executor.

Do not confuse:

```text
Queue Ready order   = M1, M2, M3...
Consumer Unacked    = [M1,M2,M3]
Executor completion = M3, M1, M2
```

### 13.3. Requeue/Redelivery Can Change Observed Order

When a consumer calls `basicNack(..., requeue=true)`, `basicReject(..., requeue=true)`, or closes a channel with Unacked deliveries, RabbitMQ can redeliver. The order observed by **a specific consumer** may differ from the original publish order.

RabbitMQ tries to maintain queue order within its semantics, but with multiple consumers, ACK/requeue timing and redeliveries mean observed processing order is no longer strict FIFO.

**Do not try to explain reordering by claiming requeue always puts messages at the tail or always at the head of the queue.** Position can depend on queue type, version, situation, and interleaved deliveries; consult [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues).

### 13.4. Publish Retries Create New Publications

If publishing v1 receives no confirm and the producer retries v1 after publishing v2 on another channel:

```text
Attempt 1: publish v1 → broker stores it, ACK lost
Attempt 2: publish v2 → broker ACKs
Attempt 3: retry v1 → broker ACKs

Queue may contain v1, v2, v1 (duplicate logical event)
```

A RabbitMQ FIFO queue does not deduplicate by `eventId`. Consumers must handle idempotency/versioning.

## 14. Priority Is Another Source of Reordering

Because the chapter is titled **Ordering and Priorities**, separate "multi-channel interleaving" from "intentional priority reordering."

### 14.1. Message Priority Queue

A classic queue can be declared with `x-max-priority`, and messages carry a `priority` property. When messages wait in a priority queue, higher-priority messages can be delivered ahead of lower-priority ones, breaking strict FIFO.

Conceptual example:

```text
Publish order:
  Low(A1, priority=1)
  Low(A2, priority=1)
  High(B1, priority=9)

If waiting in a priority queue:
  Delivery may prioritize High(B1) before Low(A1), Low(A2).
```

**Do not use a priority queue if strict publish-order processing is required.** Also, priority queues incur overhead and vary in support by queue type/version; check exact RabbitMQ version and queue type before configuring.

### 14.2. Consumer Priority

Consumer priority via argument `x-priority` affects **which consumer the broker prefers to deliver to** when credit exists, rather than sorting messages by timestamp. It can also cause consumers to observe different delivery ratios and handlers to finish in different orders.

### 14.3. Quorum Queues and Priority

**Since RabbitMQ 4.3**, quorum queues support **32 message priority levels (0–31)** with strict priority, without declaring `x-max-priority` (that argument is for classic queues and ignored on quorum queues). Messages without a priority property are treated as level **4** on quorum queues, differing from the classic queue default of **0**; older quorum versions used a different priority distribution model. When a lesson focuses on cross-channel interleaving, use a **classic queue without `x-max-priority`** and omit message priorities to avoid mixing reordering causes. See [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority).

### 14.4. Table of Ordering Change Sources

| Source of Change | Layer Affected | Did the Broker "Violate FIFO"? |
|---|---|---|
| Multiple producer channels | Enqueue interleaving | **No**, guarantee is per-channel only |
| Producer thread scheduling | Actual send order | No, application did not define a global order |
| Message priority | Prioritized delivery order | No, intentional policy |
| Multiple competing consumers | Processing completion order | No, consumers run concurrently |
| Requeue/redelivery | Observed delivery order | No, new attempt/different timing |
| Publisher retry | Adds another queued copy of logical event | No, producer sent again |
| Async handler executor | Business commit order | No, application processes concurrently |
| Shard mapping changed | Per-aggregate order | **Migration design bug** if uncontrolled |
| Multi-worker outbox relay | Publish order across versions | **Coordination bug** if claimed out of sequence |

## 15. Publisher Confirms: Delivery Reliability Does Not Mean Preserving Business Order

Publisher confirms answer the question: **has the broker accepted responsibility for handling the publish?**

```java
channel.confirmSelect();

long seq1 = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, key, properties1, body1);

long seq2 = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, key, properties2, body2);
```

On that channel, `seq1 < seq2` if the two publishes run sequentially. However:

- Confirm callbacks may arrive asynchronously and **must not be relied upon for arrival order**.
- The broker can ACK multiple sequences at once with `multiple=true`.
- Sequences are channel-scoped; numbers from different channels cannot be compared.
- Confirm ACK does not prove consumer processing.
- With `mandatory=true`, an unroutable message may trigger `basic.return` and still receive a confirm ACK.
- A confirm timeout has outcome UNKNOWN; retries can create duplicates and alter the observed stream.

### 15.1. Want to Recover While Preserving Business Ordering?

If a relay sends `v1` and loses its confirm, **do not rush to send v2** for the same aggregate when policy requires strict publish order. You can:

1. Keep `v1` in PENDING/UNKNOWN state.
2. Retry in a controlled manner with the **same `eventId`**.
3. Mark v1 according to confirm and routing outcomes.
4. Then emit v2.
5. Consumers still validate version/idempotency because v1 might have been recorded by the broker before the retry.

**Trade-off:** a slow/broken event v1 can block subsequent versions of the same aggregate. Therefore use backoff, timeouts, triage, and per-key recovery; avoid letting one failing key block the **entire system** when partitioning is possible.

## 16. Test Oracle: What Must Be Asserted and What Must Not?

### 16.1. Ordering Verification Matrix

| ID | Scenario | Appropriate Assertion | Do Not Assert |
|---|---|---|---|
| **O-01** | One producer, one channel, no retry/priority | Observed A sequence strictly ascending | Broker timestamp equals client timestamp |
| **O-02** | Two producers, one channel each | A strictly ascending and B strictly ascending | Fixed global A/B interleaving |
| **O-03** | One producer using two channels | All eventIds present, routed right; consumer checks version | A1 precedes A2 without coordination |
| **O-04** | Two connections/pods | Per-channel subsequences stay ordered | Pod logging earlier always enqueues earlier |
| **O-05** | Fanout to multiple queues | Each queue preserves per-channel order | Queues share identical global interleaving |
| **O-06** | Two competing consumers | No eventIds lost; side effects idempotent | Global business commit FIFO |
| **O-07** | NACK/requeue/redelivery | Attempt count, eventual processing, idempotency | Unchanged delivery order |
| **O-08** | Message priority | Priority policy takes effect | Strict FIFO ignoring priority |
| **O-09** | Confirm ACK/NACK callbacks | Match publish sequence per channel and `multiple` | Confirm callbacks always arrive in publish order |
| **O-10** | Same `aggregateId`, versions v1..vn | Business effect follows versions with no skips/gaps | Producer clock defines order |
| **O-11** | Shard remapping/migration | An aggregate is not concurrently processed out of version order | New hash compatible with old hash by default |
| **O-12** | Publisher reconnect + retry | Stable `eventId` and idempotency | Zero duplicate queued copies |

### 16.2. Automated Oracle for the Java Lab

```text
Input:
  A emits 1..20 on channel A
  B emits 1..20 on channel B

Assert:
  totalCount = 40
  distinctIds = 40
  observed.filter(producer == A).sequence == [1..20]
  observed.filter(producer == B).sequence == [1..20]

Do NOT assert:
  observed[0] == A|1
  observed == [A|1,B|1,A|2,B|2,...]
  A/B switching count is a fixed number
```

The number of interleavings is a **nondeterministic** property of execution scheduling and the broker. A single run without interleaving also **does not prove** RabbitMQ lacks concurrent routing.

### 16.3. To Test Business Order, Use DB Snapshots

```text
eventId        aggregateId  version  finalAction
E1             O-1001       1        CREATED
E2             O-1001       2        PAID
E3             O-1001       3        CANCELLED

Expected state transition trace:
  0 → 1 → 2 → 3

Invalid transition:
  0 → 3 → 1 → 2

Duplicate version/eventId:
  no second business effect
```

This test must verify **state transition records**, not just "queue received messages in order." When handlers use batching/async, business commit order is what matters.

## 17. Observability When Messages Arrive Out of Expected Order

A reliable dashboard should separate:

| Field | Example | Meaning |
|---|---|---|
| `eventId` | E-102 | Logical event, deduplication |
| `aggregateId` | O-1001 | Domain key for ordering |
| `aggregateVersion` | 2 | Business order |
| `producerId` | payment-service-2 | Publish source |
| `producerLocalSeq` | 1024 | Order within one producer instance, not global |
| `channelIdentity/generation` | app-A/ch-3/g5 | Scope of publisher confirms/tracing |
| `publishAttemptId` | P-998 | Distinguishes retries |
| `publishConfirmOutcome` | ACK/NACK/UNKNOWN | Was the event confirmed by the broker? |
| `routingKey` | shard.2 | Verifies partition mapping |
| `queueName` | orders.shard.2 | Actual destination |
| `deliveryRedelivered` | true/false | Is this a redelivery? |
| `consumerName` | order-projector | Processing subscription |
| `appliedVersion` | 2 | Which version the DB committed |
| `sequenceGapCount` | 1 | Is a prior version missing? |

### 17.1. Suggested Metrics

- `messages_published_total` by producer (not by eventId).
- `publisher_confirms_ack_total`, `publisher_confirms_nack_total`.
- `publisher_confirm_latency_seconds`.
- `publisher_returns_total` for no-route.
- `consumer_redeliveries_total`.
- `business_sequence_gap_total`.
- `business_stale_event_ignored_total`.
- `idempotency_duplicate_suppressed_total`.
- `outbox_oldest_pending_age_seconds` by shard/consumer.
- `queue_messages_ready` and `queue_messages_unacknowledged`.
- `consumer_processing_latency_seconds`.
- `shard_rebalance_events_total` during migrations.

These are **suggested metric names** to instrument; do not claim the RabbitMQ exporter exposes these exact names out of the box.

**Do not use `eventId`/`orderId` as Prometheus labels** due to high cardinality. Use logs/traces with correlation IDs, sampling, and appropriate access control, avoiding logging sensitive payloads.

### 17.2. When Suspect Reordering Occurs, Check in Order

1. Does the event already have a clear business version?
2. Are two producers/channels emitting for the same aggregate?
3. Did publish retries / confirm timeouts create duplicates?
4. Are message priorities or consumer priorities configured?
5. Are multiple competing consumers or an async executor committing out of order?
6. Did NACK/requeue, crash, or auto-recovery occur?
7. Are there multiple shards whose hash mapping recently changed?
8. Is the outbox relay processing lower versions before higher versions?
9. Are you inspecting the right queue/vhost and consumer subscription?
10. Is the oracle comparing **enqueue order** or **DB commit order**?

"RabbitMQ reordered messages" should be concluded only after confirming the **actual guaranteed scope** was violated.

## 18. Practice Exercises

### Exercise A — List Valid Interleavings

Producer A sends A1,A2 and B sends B1,B2 on two separate channels. Among the following sequences, which are valid?

1. `A1,B1,A2,B2`.
2. `B1,B2,A1,A2`.
3. `A2,A1,B1,B2`.
4. `B1,A1,B2,A2`.
5. `B2,B1,A1,A2`.

**Answer:** (1), (2), and (4) conform to per-channel guarantees under lab conditions. (3) inverts A2/A1 and (5) inverts B2/B1, so they are invalid if A/B published sequentially on each channel with no retry/priority.

### Exercise B — Does One Connection Guarantee One Order?

A JVM has one RabbitMQ connection, yet three producer threads use three channels. Why can you not claim they have a global publishing order by thread start time?

**Hint:** AMQP multiplexes channels over one TCP connection; each channel has its own sequence and streams interleave. Call order across threads does not create a single-channel publishing order.

### Exercise C — Building an Oracle for the Java Lab

Run the lab in Section 8 three times. For each run:

1. Record the 40 message IDs in the order observed by the reader.
2. Filter A and B, verifying each subsequence is 1..20.
3. Count the number of A→B or B→A switches.
4. Record execution time and machine/broker version.
5. Explain why, even though switch counts vary, all runs can PASS.

### Exercise D — Testing Shared-Channel Bugs

An application hands one `Channel` to 20 producer threads and publishes concurrently. Name two risk categories:

1. RabbitMQ Java client framing/protocol.
2. Message ordering and publisher confirm correlation.

Propose two fixes: one channel per thread, or one dispatcher owning the channel; explain why neither guarantees **business order** without assigning domain versions.

### Exercise E — Publish Confirm Is Not a Timestamp

Two channels both have publish sequence 1 and both receive publisher confirm ACKs. Can you tell which message entered the queue first? Why does confirm ACK callback on channel B arriving before A not prove B enqueued before A?

### Exercise F — Out-of-Order Outbox

Order `O-42` has v1 and v2 in the outbox. Worker R1 claims v1 but processes slowly; worker R2 claims v2 and publishes early.

1. Can RabbitMQ enqueue v2 before v1?
2. Does using a single RabbitMQ FIFO queue fix this?
3. How should per-aggregate claiming/ordering be designed?
4. How does the consumer handle gap v2 when `currentVersion=0`?
5. If v1 fails to publish, what alerts/triage are needed?

### Exercise G — Sharding and Migration

Initially a hash routes `orderId` across three queues, each with one active consumer. The system scales to five queues. Describe the failure mode when v1 remains in the old shard while v2 enters the new shard. Propose a migration plan and version checks.

### Exercise H — Multiple Consumers and Prefetch

A queue enqueues M1,M2,M3. Two consumers A/B share the queue, each with `prefetch=1`; A takes 3 seconds for M1, B takes 50 ms for M2.

1. Is enqueue order changed?
2. Can commit order be M2 before M1?
3. Does `prefetch=1` guarantee global commit FIFO with two consumers?
4. If strict sequential processing is required, can SAC with a sequential handler be used, and what additional conditions are needed?

### Exercise I — Message Priority

A priority-enabled queue receives L1,L2,H1. If H1 has higher priority, how can delivery order differ from publish order? Which **intentional** mechanism does this belong to, and how does it differ from interleaving across multiple producer channels?

### Exercise J — Choosing an Architecture

| Requirement | Choice and Conditions |
|---|---|
| Independent logs/telemetry, order unimportant | Multiple producers/channels, idempotent consumers on retry |
| State updates for the same `orderId` must be sequential | Business versions + outbox ordering + sharding/SAC or consumer version gate |
| One topic needing multiple services to receive all events | Multiple queues/bindings; each subscription has its own ordering scope |
| Replay and immutable offsets required | Consider RabbitMQ Streams with offsets/partitioning strategy |
| Need to prioritize urgent messages | Queue/consumer priority with awareness of reordering |
| High throughput with local ordering | Partition-by-key, per-shard ordered relay, and per-shard sequential consumers |

## 19. Frequently Asked Questions

### 19.1. Does a FIFO queue mean all producers arrive in chronological order?

No. FIFO follows the order in which the queue enqueued messages. Multiple producers/channels can interleave based on when the broker routes and enqueues them.

### 19.2. What if two producers share one connection?

They may use two channels; in that case there is no global order. Sharing a connection does not merge two channels into a single publish stream.

### 19.3. What if both threads share one channel with a lock?

A lock avoids concurrent publishing on a channel, yet the order of **acquiring the lock** may not match business sequence. A coordinator guaranteeing order per event source is still needed.

### 19.4. Does an earlier publisher confirm ACK mean the message was enqueued first?

Do not assume that. ACK/NACKs are emitted asynchronously, may be batched, or may arrive out of publish order. Publish sequences are also **per-channel**.

### 19.5. Does a single consumer solve multi-producer ordering?

It reduces reordering **after dequeue**, yet **cannot reorder** messages already enqueued out of business version order from multiple channels.

### 19.6. Does SAC equal exactly-once?

No. When the active consumer dies, Unacked deliveries can redeliver. SAC does not remove the need for idempotency, retry policies, and version checks.

### 19.7. Does setting `prefetch=1` guarantee global order?

Not when there are multiple consumers/channels or multiple producers. It only caps Unacked deliveries **per consumer** within applicable settings.

### 19.8. If using a priority queue, is FIFO still preserved?

Message priority can alter delivery order. Do not assume strict FIFO on a priority queue without accounting for priority policies.

### 19.9. How can you tell real message reordering from a publisher retry?

Log `eventId` (logical event), `publishAttemptId`, `aggregateVersion`, channel identity/generation, redelivered flag, and DB applied version separately. Retries can create **an extra queued copy**, not merely swap positions of an existing message.

### 19.10. Should you sort solely by `occurredAt`?

Not for correctness requiring exact order. Timestamps suffer skew, granularity limits, and async delays; use controlled source-allocated versions/sequences.

### 19.11. Should you create a new channel per message to "increase guarantees"?

No. Opening channels costs round trips and resources; each new channel also gets its own publish-sequence scope. Keep channels relatively long-lived, with one owner/thread or a properly serialized pool.

### 19.12. When re-reading by offset is needed, is a RabbitMQ queue suitable?

Classic/quorum queues are optimized for work delivery and ACKs; RabbitMQ Streams are append-only logs with offsets suited for replay and log order. You still must design partition/producer ordering if multiple sources emit for the same business key; stream offset is **append order**, not automatic business causal order.

## 20. Implementation Checklist

- [ ] Clarified whether ordering is needed for **enqueued, delivered, or business committed**.
- [ ] Defined clear ordering scope: per channel, per queue, per aggregate, or global.
- [ ] Not assuming global order with multiple producer channels/connections.
- [ ] Not using timestamps/log order/`basicPublish` return as an ordering oracle.
- [ ] Each Java publisher channel has a clear owner, never shared for unsynchronized concurrent publishing.
- [ ] If sharing a channel with a lock, a domain sequence coordinator still exists.
- [ ] Publisher confirms handled per-channel sequence and `multiple` accurately, not treating confirm order as publish order.
- [ ] `mandatory=true`/returns and topology verified for target queues.
- [ ] Messages include retry-stable `eventId`, `aggregateId`, and appropriate `aggregateVersion`.
- [ ] Version allocated atomically with business transaction, not from local timestamps.
- [ ] Outbox relay emits versions in order per aggregate, or consumers enforce a gap/version gate.
- [ ] When sharding, same aggregate maps to a stable shard within a routing version.
- [ ] Changing shard count includes migration, preventing old/new shards from processing one aggregate out of order.
- [ ] When strict queue processing order is required, evaluated SAC/single consumer with sequential handler.
- [ ] Not assuming SAC fixes out-of-order business publishes from multiple channels.
- [ ] Prefetch, concurrency, async processing, and requeues accounted for in ordering guarantees.
- [ ] Message priority/consumer priority checked separately when analyzing reordering.
- [ ] Consumers are idempotent, handle stale/gap events, and never ACK failed business commits.
- [ ] Bounded retries, DLQ/triage in place; no infinite hot requeues of poison events.
- [ ] Metrics distinguish publisher attempts, queue copies, deliveries, and DB state transitions.
- [ ] Interleaving tests assert only **per-producer subsequences**, not a fixed global shuffle.
- [ ] Java lab uses an isolated queue, no other consumers, no TTL/priority/overflow.
- [ ] Never altering production queues/traffic to test ordering.
- [ ] Documented untested failure models: cluster failover, retries, sharding migration, external side effects.

## 21. Summary and References

**Six key conclusions:**

1. **RabbitMQ preserves publish order per AMQP channel** when enqueuing into destination queues under normal conditions. **Multiple channels/connections can interleave**; there is no automatic global publish order.
2. **Connection, channel, Java thread, and logical producer are not the same concept.** One JVM can open many channels; sharing one channel for concurrent publishing is an anti-pattern due to frame interleaving and publisher confirm hazards.
3. **Enqueue order differs from delivery, business commit, and publisher confirm order.** Multiple consumers, prefetch, priority, requeue/redelivery, and publish retries can make observed outcomes differ from initial order.
4. **Business ordering must be modeled explicitly** via `aggregateId + aggregateVersion` or equivalent, allocated in transactions, relayed per key, and version-checked at consumers.
5. **Sharding/SAC help scale while preserving local order**, yet they cannot repair business events already published out of order. Account for routing migrations and idempotency.
6. **Proper tests accept multiple valid interleavings**, while strictly validating each stream's order and business invariants. Never assert a fixed shuffle and blame RabbitMQ when scheduling varies.

Official version-specific references:

1. [RabbitMQ — Queues, Message Ordering](https://www.rabbitmq.com/docs/queues): per-channel enqueue ordering guarantee, multi-channel interleaving, priority/requeue, and preserving order.
2. [RabbitMQ — Broker Semantics](https://www.rabbitmq.com/docs/semantics): AMQP 0-9-1 message ordering guarantees and redelivery cases.
3. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel thread safety, concurrent publish frame interleaving, consumer dispatch order, and confirm correlation.
4. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): concurrent publisher contexts, flow control, and returns.
5. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirm sequences/`multiple`, confirm ordering, and consumer ACKs.
6. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): competing consumers, prefetch, redelivery, and Single Active Consumer.
7. [RabbitMQ — Priority Queues](https://www.rabbitmq.com/docs/priority): message priority and impact on FIFO.
8. [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): append-only log, offsets, replay, and trade-offs.
9. [RabbitMQ — Modulus Hash Exchange](https://www.rabbitmq.com/docs/modulus-hash-exchange): built-in `x-modulus-hash` exchange type, stable key-based routing, and mapping changes when shard count changes; distinct from the Consistent Hash Exchange plugin.
10. [RabbitMQ Tutorial #7 — Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): per-message/batch/async publish confirmation.
11. [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): channel caching, `RabbitTemplate.invoke`, and Strict Message Ordering in a Multi-Threaded Environment.
12. [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): channel cache, publisher connection factory, and resource management.

By distinguishing **per-channel ordering** from **interleaving across multiple producers**, you can leverage RabbitMQ to scale throughput without attributing a nonexistent global guarantee to the broker. For flows with business constraints, define versions at the source, maintain order per aggregate, and let consumers verify state—rather than relying on timestamps, callback order, or faith that a FIFO queue will sort all producers for you.

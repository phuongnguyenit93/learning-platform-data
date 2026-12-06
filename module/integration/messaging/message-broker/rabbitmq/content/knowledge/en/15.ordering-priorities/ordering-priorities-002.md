# Ordering Guarantees Within a Single RabbitMQ Channel and Queue

## 1. Lesson Objectives

Suppose the Order Service sequentially emits three events for the same order:

```text
orderId = ORD-1001
event 1: OrderCreated       (version=1)
event 2: PaymentAuthorized  (version=2)
event 3: OrderCompleted     (version=3)
```

The Billing Service needs to process version 1 before version 2 and version 3. If version 3 writes to the database before version 1 finishes, data can become corrupted even though RabbitMQ did not lose a single message.

We often hear "RabbitMQ is FIFO," yet we must ask further: **FIFO at which layer, for which publisher/channel/queue/consumer, and at the moment of enqueue, delivery, callback, or business commit?**

RabbitMQ preserves order under specific conditions. Specifically, **messages published in order on a single AMQP channel will be enqueued in that order in each queue to which they are routed**. However, that **does not automatically guarantee** that multiple consumers process or ACK them in order, or that the database observes side effects in version order.

This lesson belongs to the **Ordering and Priorities** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` (`SERVICE_NAME=INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`). The content supports designing asynchronous messaging systems with exchanges, queues, bindings, and routing using the RabbitMQ Java client or Spring AMQP, while combining publisher confirms, consumer acknowledgements, retries/dead-lettering, quorum queues, flow control, security, and cluster operations.

### Learning Outcomes

After this lesson, you will be able to:

1. State the exact **ordering guarantee conditions** for a single publisher channel → single exchange → single queue → single consumer channel.
2. Distinguish **publish**, **enqueue**, **initial delivery**, **callback dispatch**, **business completion**, **consumer ACK**, and **publisher confirm** ordering.
3. Explain why multiple publisher channels, competing consumers, prefetch, asynchronous processing, requeues, or priority queues can alter observed order.
4. Build a Java lab verifying one publisher channel with one queue/consumer, then intentionally induce out-of-order completion using two consumers.
5. Configure Spring AMQP with a sequentially executing listener, or use **Single Active Consumer (SAC)** when standby failover is needed.
6. Design per-`aggregateId`/per-`orderId` processing with `eventId`, `version`, and database transactions to prevent out-of-order application.
7. Ask the right questions when benchmarking, handling errors, retrying, failing over, and choosing between FIFO, priorities, and high throughput.

> Protocol scope: **RabbitMQ AMQP 0-9-1**. Ordering guarantees for stream offsets, AMQP 1.0, and other clients/frameworks may differ.

---

## 2. "Ordering" Has at Least Seven Layers

| Layer | Question | Key Takeaway |
| --- | --- | --- |
| **1. Business event order** | Which event occurred first in the domain? | Requires `aggregateVersion`, transactions, or an ordered source of truth; RabbitMQ does not infer this |
| **2. Publish call order** | In what order does the client call `basicPublish`? | One channel controlled by **one publish owner** defines the order |
| **3. Queue enqueue order** | In what order does the queue store messages? | RabbitMQ preserves publish order **from the same channel** in each destination queue |
| **4. Delivery order** | In what order does the broker issue deliveries? | FIFO normally, but multiple consumers, priorities, and redelivery have an effect |
| **5. Callback dispatch order** | In what order does the library invoke callbacks? | Java client preserves dispatch order on the **same channel**, not across channels |
| **6. Processing/commit order** | In what order does business logic write to the DB? | Depends on worker threads, I/O time, locking, and exceptions/retries |
| **7. Acknowledgement/confirm order** | In what order do ACKs/NACKs arrive? | Consumer ACKs happen upon completion; publisher confirms are an independent stream and may differ from publish order |

**Reading logs showing "published 1, 2, 3" is not enough to claim the database always writes "1, 2, 3."** A sound design must specify which layer requires ordering and how that requirement is carried over to the next layer.

### 2.1. Three Sequences That Often Differ

```text
Publish on one channel:
    v1 → v2 → v3

Enqueue in the same queue (normal FIFO):
    v1 → v2 → v3

Two consumers complete:
    v2 → v3 → v1     (possible if v1 takes longer to process)

Database commit:
    v2 → v3 → v1     (if there is no version check)
```

Thus the broker can be completely correct regarding enqueue/delivery while the system is still wrong on **business order**.

## 3. Core Guarantee: Publishing on One Channel, Enqueuing into One Queue

According to **RabbitMQ Queues — Message ordering**, when publishing from **one channel**, messages are enqueued in **publish order** in **each queue** to which the exchange routes them. When publishing from **multiple channels or connections**, sequences are routed concurrently and may **interleave**.

### 3.1. Illustrating a Single Publisher Channel

```mermaid
flowchart LR
    P["Order Service<br/>single publish owner"] --> CH["AMQP Channel P1"]
    CH -->|"publish v1, v2, v3"| X["orders.events<br/>topic exchange"]
    X -->|"binding orders.*"| Q["billing.orders.q<br/>v1 → v2 → v3"]
```

Conditions illustrated:

- All three messages are sent by the **same AMQP channel**.
- Publish calls occur sequentially: v1 before v2, v2 before v3.
- All three route to the **same queue**.
- The queue is a normal FIFO queue, **without message priority policies that change dispatch order**.
- No other flow actively inserts messages into the queue out of order.

**The subject of the guarantee is enqueue order from a single channel**, not the correctness of the `version` attached by the publisher in the payload. If code calls publish for v3 before v2, RabbitMQ will honor **v3 then v2** without sorting by version number.

### 3.2. Exchanges Only Perform Routing

An exchange routes using exchange type and bindings:

```text
Publisher channel P1:
  basicPublish("orders.events", "orders.created",  v1)
  basicPublish("orders.events", "orders.paid",     v2)
  basicPublish("orders.events", "orders.shipped",  v3)

If the same queue billing.orders.q binds all 3 routing keys:
  enqueue(v1), enqueue(v2), enqueue(v3)
```

If v2 **does not match a binding**, the Billing queue may receive only v1 and v3. You cannot conclude "RabbitMQ lost position 2": the routing contract did not deliver v2 to that queue.

If the exchange routes each event to **different queues**, there is no guarantee that consumers on those independent queues **complete** in a global order. Each queue has its own lifecycle, backlog, consumers, and retries.

### 3.3. The Default Exchange Is Not a Special Case for FIFO

The default exchange is a direct exchange with the empty name `""`. Each queue is automatically bound with a routing key equal to the **queue name**.

```java
channel.basicPublish(
    "",                 // default exchange
    "billing.orders.q", // queue name
    true,               // mandatory
    properties,
    body);
```

Publishing v1, v2, v3 sequentially on the same channel to this queue name still follows the queue's enqueue guarantee. Using the default exchange **does not add** guarantees for business processing or consumer ACKs.

## 4. The Hardest Publisher Condition: "Same Channel" Is Not Enough If Publishing Concurrently

### 4.1. Two Threads Sharing One Channel Is an Anti-Pattern

Example:

```java
// DO NOT execute concurrently from two threads
// on the same Channel without synchronization.
executor.submit(() -> channel.basicPublish(
        "orders.events", "orders.created", null, v1));

executor.submit(() -> channel.basicPublish(
        "orders.events", "orders.paid", null, v2));
```

Even with the same `Channel` object, the scheduler can let the thread publishing v2 run before v1. Moreover, the RabbitMQ Java client warns that **concurrent publishing on a shared channel can interleave frames**, causing protocol errors and impacting publisher confirms.

**Sharing a Channel object does not establish causal order.** A reliable design requires **a single sequential publish owner/thread**, or an internal ordered queue synchronizing all publish operations.

### 4.2. One Publish Owner per Channel

```mermaid
flowchart LR
    T1["API Thread A"] --> O["Ordered publisher inbox<br/>application-managed FIFO"]
    T2["API Thread B"] --> O
    T3["API Thread C"] --> O
    O --> OWN["Single publish owner<br/>sequential basicPublish"]
    OWN --> CH["Channel P1"]
    CH --> X["orders.events"]
    X --> Q["billing.orders.q"]
```

**Be careful:** If T1/T2/T3 write to the inbox concurrently, ordering must be determined **before enqueuing into the inbox**. You may need a database transaction sequence, per-aggregate outbox ID, or event log commit order. An inbox cannot deduce v1 precedes v2 solely from **when threads happen to run**.

### 4.3. Multiple Publisher Channels Preserve Local Order, Not Global Order

Example:

```text
Channel P1: A1 → A2 → A3
Channel P2: B1 → B2 → B3

Queue may enqueue:
  A1, B1, B2, A2, A3, B3

What is preserved:
  A1 before A2 before A3
  B1 before B2 before B3

Not promised:
  A2 before B2
  or a merged order by client timestamps.
```

Network speed, schedulers, producers on different nodes, and exchange processing can cause two sequences to interleave. **A single queue cannot resolve ordering across multiple independent publish sources.**

### 4.4. Do Not Use Clocks as the Sole Ordering Source

- `timestamp` in AMQP properties is metadata, not an instruction for RabbitMQ to sort.
- Two services may have clock skew or send late.
- Event versions from a DB or aggregate sequences carry clearer business meaning.
- `messageId` is for identification/deduplication, **not automatic ordering**.

To process per `orderId`, design an authoritative source that generates monotonically increasing `version`s within a **transaction**; then ensure the publish path for the **same orderId** does not invert order before the broker.

## 5. Queue Conditions: FIFO Is Enqueue/Dequeue, Not "Everything Is Always Ordered"

A RabbitMQ queue is an ordered collection of messages; absent reordering factors, the broker dispatches in **enqueue order**. However:

1. **Message priorities** can allow higher-priority messages to overtake older low-priority messages.
2. **Multiple active consumers** cause multiple deliveries to be processed concurrently; consumers observe different subsequences.
3. **Redelivery/requeue** can change the order observed by clients, especially when consumers ACK/NACK at different times.
4. **`Basic.get`** and competing consumer subscriptions can retrieve messages at different times.
5. **Queue TTL/max-length/dead-lettering** can cause an event to leave the queue without being processed like other events.

### 5.1. Guarantees Must Be Stated Conditionally

| Statement | Conclusion |
| --- | --- |
| "One channel publishes v1→v2→v3 to the same FIFO queue" | The **enqueue** order is v1→v2→v3 |
| "One consumer receives initial deliveries from a FIFO queue" | Deliveries are sent by the broker in enqueue order when no reordering factors apply |
| "Java client has multiple consumers on the same channel" | Callbacks on the **same channel** are dispatched in the order sent by the broker; completion is not guaranteed if delegated concurrently |
| "A queue has 10 competing consumers" | No single business completion sequence is guaranteed |
| "Queue has priorities" | Strict FIFO across priority levels is not required |
| "Message v1 is requeued" | Observed order can change in practice with multiple consumers/redelivery |
| "Broker ACKed publisher for v3" | Does not imply consumers finished v1/v2/v3 |
| "Consumer ACKed v3" | Does not imply the database safely committed v1/v2 |

### 5.2. Ordering Once Messages Leave the Queue

Suppose the queue contains:

```text
v1 → v2 → v3 → v4
```

The broker delivers v1 to consumer A and v2 to consumer B. At that point, both deliveries **have been taken out for delivery**; completion order depends on the application. The broker does not wait for A to commit v1 before delivering v2 to B if prefetch and active consumer count allow it.

This is why you must **design the consumer** for end-to-end ordering rather than relying solely on queue FIFO.

## 6. Outgoing Channel Scope: Callback Dispatch Does Not Equal Business Commit

The **RabbitMQ Java Client API Guide** states that deliveries sent by the server on **one channel** are dispatched by the Java client to handlers in the **exact order they arrive**. Deliveries on **different channels** can be dispatched concurrently.

### 6.1. Good Case: One Consumer, One Channel, Synchronous Processing

```mermaid
sequenceDiagram
    participant Q as billing.orders.q
    participant CH as Consumer Channel C1
    participant DB as Billing DB
    Q-->>CH: Deliver v1
    CH->>DB: Validate + commit v1
    DB-->>CH: OK
    CH->>Q: ACK v1
    Q-->>CH: Deliver v2
    CH->>DB: Validate + commit v2
    DB-->>CH: OK
    CH->>Q: ACK v2
    Q-->>CH: Deliver v3
    CH->>DB: Validate + commit v3
    DB-->>CH: OK
    CH->>Q: ACK v3
```

With `prefetch=1`, the broker issues only one unacked delivery to the consumer, thereby preventing v2 from being sent to the same consumer while v1 remains Unacked.

If the application processes **synchronously inline** and **ACKs only after transaction commit**, an easy-to-reason-about business sequence emerges. A long-running consumer callback lowers throughput compared to multiple consumers, but makes ordering easier to preserve.

### 6.2. Prefetch > 1: Dispatch Remains Ordered, Multiple Deliveries Unacked

```text
prefetch = 5
queue sends v1, v2, v3, v4, v5 to one consumer

Java client invokes callbacks on the same channel:
  callback(v1), callback(v2), callback(v3), callback(v4), callback(v5)
in delivery order.

If callbacks process synchronously inline:
  usually commits v1 then v2 then v3...,
  even though v2..v5 were pre-issued by the broker and held Unacked.

If callbacks merely submit to an executor:
  worker(v3) may commit before worker(v1).
```

**Prefetch=1 is a simple way to limit in-flight messages and ease ordering, but it is not a theorem that prefetch>1 always breaks order.** A consumer with sequential synchronous callbacks can still commit in dispatch order, provided there is no redelivery/failover or flow alteration.

### 6.3. An Async Executor Can Break Order Even with One Consumer

```java
// COUNTEREXAMPLE: callbacks are dispatched in order,
// but the worker pool completes depending on task duration.
ExecutorService pool = Executors.newFixedThreadPool(4);

channel.basicConsume(
        "billing.orders.q",
        false,
        (consumerTag, delivery) ->
                pool.submit(() -> processEvent(delivery.getBody())),
        consumerTag -> {});
```

The snippet above also **lacks ACK** and bounded backlog, so it serves solely to demonstrate the architectural flaw. Adding ACK inside the async worker still does not guarantee business completion order. To preserve order, you need **a single execution lane for the same business key**, or atomic version checks in the DB.

## 7. Multiple Consumers on One Queue: Delivery FIFO Is Not Completion FIFO

### 7.1. Competing Consumers

```mermaid
flowchart LR
    Q["billing.orders.q<br/>v1 → v2 → v3 → v4"] -->|"v1"| A["Consumer A<br/>slow DB 600ms"]
    Q -->|"v2"| B["Consumer B<br/>fast DB 20ms"]
    Q -->|"v3"| A
    Q -->|"v4"| B
    A -->|"commits v1 late"| DB["Billing DB"]
    B -->|"commits v2 early"| DB
```

This illustrates how **deliveries can be distributed**, not that the broker always splits strictly 1-to-1. Prefetch, consumer priorities, ACK speed, and active consumer count affect the outcome.

If A receives v1, B receives v2, and B commits immediately, the `orders_projection` table may see version 2 before version 1. RabbitMQ did not violate FIFO enqueue.

### 7.2. Does One Channel Hosting Multiple Consumers Solve It?

Registering multiple `basic.consume` subscriptions on the same channel should not be viewed as a way to guarantee business ordering:

- The Java client dispatches callbacks received on the same channel in the order **sent by the broker**.
- Consumer A's callback can block dispatching consumer B's callback on the same channel if processed inline for a long time.
- If callbacks quickly delegate to an executor, **completion order is still lost**.
- The broker also applies consumer credits, priorities, and requeues; the application has no global business-level guarantee.
- Keeping one consumer per channel is easier to reason about and avoids ACKing the wrong tag.

### 7.3. Two Independent Queues Have Even Less Global Order

For example, `billing.created.q` holds v1 and `billing.completed.q` holds v3. Two separate consumer groups can process v3 before v1. If per-`orderId` ordering is required, splitting queues by **event type** is insufficient; you need the same per-entity ordering lane/partition or version-aware processing.

## 8. ACK, NACK, Redelivery, and Observed Order Changes

### 8.1. Consumer ACK Is Not a Queue-Wide Ordering Checkpoint

In AMQP, each delivery has a `deliveryTag` belonging to the **receiving channel**. ACKing on that exact channel tells the broker the consumer does not need that delivery redelivered.

- `basicAck(tag, false)` ACKs a single delivery.
- `basicAck(tag, true)` ACKs all unconfirmed deliveries up to `tag`.
- `basicNack(tag, false, true)` rejects and requests requeue of one delivery.
- `basicNack(tag, false, false)` rejects without requeue; goes to DLX if appropriately configured on the queue, otherwise may be discarded.

**ACKing tag 12 does not prove domain version 12 was safely written.** A delivery tag is neither a version, an event ID, nor a publisher sequence.

### 8.2. Requeue Causes Clients to Re-Observe Messages

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant A as Consumer A
    participant B as Consumer B
    Q-->>A: v1
    Q-->>B: v2
    B->>B: DB commit v2
    B->>Q: ACK v2
    A->>Q: NACK v1, requeue=true
    Q-->>B: Redelivery v1
    B->>B: Reprocess v1
```

In business terms, completion is **v2 before v1**. The requeued delivery v1 may go to another consumer; the `redelivered` flag helps diagnostics but **is not an attempt count** and does not prove whether the prior business transaction committed or not.

### 8.3. Does RabbitMQ Preserve Requeue Position?

RabbitMQ attempts to keep messages in their original publication position or near the head of the queue when requeued, depending on concurrency and queue conditions. **Do not build logic assuming requeues always go to the tail or always go to the head across all versions/queue types.**

Crucially from an application perspective: with multiple consumers, even if the broker maintains an ordered queue structure, **deliveries observed by consumers can invert** because other consumers are receiving, ACKing/NACKing, and redelivering. For strict requirements, avoid indiscriminate requeues and verify behavior for the exact queue type/version.

### 8.4. Channel/Connection Closed with Unacked Messages

If a consumer receives v1, processes the DB successfully, and loses its connection before ACKing, the broker may return v1 for a new consumer to receive. This introduces two risks:

1. **Duplicate:** v1 may be processed twice.
2. **Ordering:** v2/v3 were already delivered or processed on another consumer, so v1 arrives again later.

The solution is **idempotency by `eventId`** and **transactional version checks**, not merely hoping on requeue.

### 8.5. Do Not Hot-Loop NACK to "Wait for an Earlier Message"

Suppose a consumer receives v3 while the database is still at version 1. If code repeatedly calls `basicNack(v3, true)`, v3 can be redelivered very rapidly, causing a requeue storm, burning CPU, and slowing down event v2.

For version gaps, use a **bounded defer / retry delay / parking queue** mechanism or store pending events per entity and process them once v2 commits, rather than an infinite hot loop.

## 9. Message Priorities and Consumer Priorities Can Alter Order

**Priorities** are a topic in this same chapter, distinct from FIFO requirements. Separate the two mechanisms:

### 9.1. Message Priority

Messages carry `priority` in AMQP properties; a queue can apply a priority policy to deliver newer high-priority messages ahead of older ones.

```text
Enqueue order:
  A(priority=0), B(priority=0), C(priority=5)

Priority delivery could be:
  C, A, B

This is priority behavior, not a FIFO bug.
```

**As of RabbitMQ 4.3+:**

- **Classic queue**: to enable priority queuing, declare `x-max-priority` when creating the queue. The supported range is 0–255, though docs advise choosing **few levels** (usually 2–4) to reduce overhead.
- **Quorum queue**: supports **strict message priorities** 0–31, **always enabled**; `x-max-priority` is not needed and applies only to classic queues. Quorum queues older than 4.3 had a different priority bucketing mechanism (normal/high), so strict rules must not be assumed for every release.
- Messages already prefetched/delivered to a consumer before a high-priority message appears **are not revoked by the broker just to re-prioritize**.

Therefore, when choosing strict ordering, **do not assign different message priority levels to the same event sequence needing FIFO**, especially when the queue type/quorum version enforces priorities.

### 9.2. Consumer Priority

Consumer priority selects **which consumer gets priority for receiving deliveries**, without reordering business versions. A high-priority consumer receives most messages while it still has prefetch credit.

```java
Map<String, Object> consumerArguments =
        Map.of("x-priority", 5);

channel.basicConsume(
        "billing.orders.q",
        false,
        "",
        false,
        false,
        consumerArguments,
        deliverCallback,
        cancelCallback);
```

The snippet illustrates the consumer priority **option** via the `basicConsume` overload; it is not a way to guarantee v1 is processed before v2. A prioritized consumer can still process v1 slowly while another consumer processes v2 early.

### 9.3. Summary Comparison

| Mechanism | What Is Prioritized? | Guarantees Domain Order? |
| --- | --- | --- |
| Normal FIFO queue | Enqueue/dequeue order | Only under suitable producer/consumer conditions |
| Message priority | High-priority messages | **No** if messages for the same entity have different priorities |
| Consumer priority | Consumer subscription receiving deliveries first | **No** |
| Single Active Consumer | Only one active consumer receives deliveries | Closer to sequential order, yet async/requeue/failover remain |
| Partition per entity | Assigns same entity to same ordering lane | Can achieve per-key ordering if each lane is sequential and publisher does not invert |

## 10. Single Active Consumer: One Consumer Receives, Others Wait

RabbitMQ supports **Single Active Consumer (SAC)** for queues. Multiple consumers can register for standby, but at any time the broker dispatches deliveries only to **one active consumer** on that queue.

### 10.1. Standby Failover Flow

```mermaid
flowchart LR
    Q["billing.orders.ordered.q<br/>x-single-active-consumer=true"] --> ACTIVE["Consumer A<br/>ACTIVE"]
    Q -. "standby, not receiving" .-> B["Consumer B<br/>STANDBY"]
    Q -. "standby, not receiving" .-> C["Consumer C<br/>STANDBY"]
    ACTIVE -->|"cancel/disconnect"| FAIL["Broker selects new active"]
    FAIL --> B
```

When A goes away, the broker can promote B to active per queue type rules and consumer priorities. This provides **failover** without requiring a single-instance deployment.

### 10.2. Declaring SAC at Queue Creation

In infrastructure or provisioning code, rather than consumer runtime users:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Map;

public final class OrderedQueueProvisioning {

    public static void declare(Channel adminChannel)
            throws IOException {

        adminChannel.queueDeclare(
            "billing.orders.ordered.q",
            true,   // durable
            false,  // exclusive
            false,  // autoDelete
            Map.of(
                "x-queue-type", "quorum",
                "x-single-active-consumer", true)
        );
    }
}
```

**Notes:**

- SAC is declared via a **queue argument**, **not toggled via user policy**.
- An existing queue with different arguments cannot be arbitrarily redeclared; `PRECONDITION_FAILED` may occur. Changes require controlled migration/cutover.
- On quorum queues, `exclusive consumer` is not a substitute for SAC; RabbitMQ does not support exclusive consume in the same way as classic queues.
- Verify queue type/version, consumer priority, and SAC activation conditions upon active failover.

### 10.3. SAC Is Not Enough If Business Code Still Runs Concurrently

```text
One active consumer receives:
  v1, v2, v3  (prefetch=10)

Listener delegates:
  worker-1 processes v1: 800ms
  worker-2 processes v2: 40ms
  worker-3 processes v3: 30ms

Commit order:
  v3 → v2 → v1
```

**SAC only restricts where the broker sends deliveries; it does not serialize post-callback processing.**

If the goal is in-order completion, you need a **sync listener (one execution lane)**, optionally `prefetch=1` to reduce nondeterminism, and properly designed retry/failover handling.

### 10.4. Failover Still Requires Idempotency

If A committed v1 but lost connection before ACK, B may receive v1 again upon becoming active. Deduplicate by `eventId`, and process v2 only when DB state is at the appropriate version.

Do not promise "SAC creates exactly-once delivery"; it selects one active consumer and better preserves delivery order, without replacing ACK protocols, transactions, or retries.

## 11. Publisher Confirms and Consumer Acknowledgements Have Their Own Order

### 11.1. Publisher Confirm Sequence Number Is Not Event Version

A publisher can enable:

```java
channel.confirmSelect();

long seq1 = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, key, true, props1, body1);

long seq2 = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, key, true, props2, body2);
```

`seq1` and `seq2` only identify **publish attempts on a channel in confirm mode**. They do not equate to `aggregateVersion=1/2` or `consumer deliveryTag`.

RabbitMQ confirms publishes by sequence, but **confirm callbacks are asynchronous** and ACK/NACKs sometimes arrive out of publish order. Do not use publisher ACK arrival order to construct domain ordering.

### 11.2. Confirm ACK Does Not Tell Whether Billing Processed the Message

```mermaid
sequenceDiagram
    participant P as Order Publisher
    participant R as RabbitMQ
    participant B as Billing Consumer
    P->>R: Publish v1
    P->>R: Publish v2
    R-->>P: Publisher confirms
    R-->>B: Deliver v1
    B->>B: Commit v1
    B->>R: Consumer ACK v1
    R-->>B: Deliver v2
    B->>B: Commit v2
    B->>R: Consumer ACK v2
```

Separate the outcomes:

- **Publisher confirm:** broker accepted the publish per broker/storage semantics.
- **Mandatory return:** publish did not route to a valid queue, yet may still receive confirm ACK.
- **Consumer ACK:** consumer reports having handled the delivery.
- **Business commit/version:** database persisted the actual business state.

If v2 is misrouted to another queue or the consumer ACKs before commit, confirms still cannot fix ordering.

## 12. Java Lab A: Verifying FIFO with One Publish Channel and One Consumer

The following lab intentionally **isolates its topology**, avoiding production queues. It:

1. Opens one connection, one publisher channel, and one consumer channel.
2. Declares a **server-named, exclusive, non-durable** queue on that connection.
3. Publishes `eventIndex=0..11` sequentially on the same channel to the queue via the **default exchange**.
4. Waits for publisher confirms, then registers **one consumer** with `prefetch=1`, `autoAck=false`.
5. Simulates work, records **business completion** order, and ACKs each delivery.
6. Compares the completion list with `[0..11]` and cleans up the lab queue.

### 12.1. Dependencies and Prerequisites

Java 17+ and RabbitMQ Java client 5.x; Maven example:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

Run local RabbitMQ on `localhost:5672`. Use a lab vhost/user with `configure` permission to declare temporary queues. Code using non-durable exchanges/queues must not be used to infer durability on broker crash.

### 12.2. Complete Source Code

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class SingleConsumerOrderingLab {
    private static final int COUNT = 12;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection =
                    factory.newConnection("ordering-single-lab");
             Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            String queue = publisher.queueDeclare(
                    "", false, true, false, null).getQueue();

            publisher.confirmSelect();

            for (int i = 0; i < COUNT; i++) {
                byte[] payload = Integer.toString(i)
                        .getBytes(StandardCharsets.UTF_8);

                // Default exchange routes by queue name.
                // One owner thread publishes sequentially on one channel.
                publisher.basicPublish(
                        "", queue, true, null, payload);
            }

            publisher.waitForConfirmsOrDie(10_000);

            List<Integer> completed =
                    new CopyOnWriteArrayList<>();
            CountDownLatch latch =
                    new CountDownLatch(COUNT);

            consumer.basicQos(1);

            String consumerTag = consumer.basicConsume(
                    queue,
                    false,
                    (tag, delivery) -> {
                        long deliveryTag =
                                delivery.getEnvelope().getDeliveryTag();
                        int index = Integer.parseInt(
                                new String(
                                    delivery.getBody(),
                                    StandardCharsets.UTF_8));

                        // Simulate synchronous inline processing.
                        try {
                            Thread.sleep(30);
                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                            consumer.basicNack(deliveryTag, false, true);
                            return;
                        }

                        // Production: DB commit must happen BEFORE ACK.
                        completed.add(index);
                        consumer.basicAck(deliveryTag, false);
                        latch.countDown();
                    },
                    tag -> System.out.println("Consumer cancelled: " + tag)
            );

            if (!latch.await(15, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Lab timed out before all ACKs");
            }

            List<Integer> expected =
                    new ArrayList<>();
            for (int i = 0; i < COUNT; i++) expected.add(i);

            System.out.println("Completed: " + completed);
            System.out.println("Expected:  " + expected);

            if (!expected.equals(completed)) {
                throw new AssertionError("Out-of-order completion!");
            }

            consumer.basicCancel(consumerTag);
            publisher.queueDelete(queue);
        }
    }
}
```

### 12.3. Expected Result

```text
Completed: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
Expected:  [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
```

**This is the expected result of the lab, not output actually executed in your environment.**

Why does it preserve order?

- Publishes are **sequential** on a single channel.
- All messages target the **same queue**.
- One consumer receives; there are no competing subscribers.
- `prefetch=1` blocks issuing a new delivery before the previous ACK.
- The callback processes **inline**, without delegating to a pool.
- No intentional NACK/requeue or priority queue is used in the lab.
- Business completion is recorded before ACK without database concurrency.

**Do not infer exactly-once from the lab:** On broker/connection crash or after DB commit before ACK, messages can be redelivered. Persistent messages/quorum/confirms, idempotency, and version checks must still be implemented for real business logic.

### 12.4. A Note on Sample Code

For simplicity, the callback simulates business work with `Thread.sleep`, without a database, retry policy, or shutdown manager. When replacing it with DB calls, keep transaction commit **before ACK**, and handle exceptions and lifecycle properly. Never catch an exception and ACK anyway when the DB rolled back.

## 13. Java Lab B: With Two Consumers, Commit Order Can Invert

The next lab uses a new queue with the same publisher channel. To demonstrate **out-of-order completion visibly**:

1. Publish 12 events in order `0..11`.
2. Register the **slow** consumer first; let it receive the first event and pause processing for 900 ms.
3. Register the **fast** consumer after slow has received the first event; fast processes subsequent events in 20 ms.
4. Observe **business completion** order, not just broker delivery order.

### 13.1. Complete Source Code

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class CompetingConsumersOrderingLab {
    private static final int COUNT = 12;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection =
                    factory.newConnection("ordering-competing-lab");
             Channel publisher = connection.createChannel();
             Channel slow = connection.createChannel();
             Channel fast = connection.createChannel()) {

            String queue = publisher.queueDeclare(
                    "", false, true, false, null).getQueue();

            publisher.confirmSelect();

            for (int i = 0; i < COUNT; i++) {
                publisher.basicPublish(
                        "", queue, true, null,
                        Integer.toString(i)
                                .getBytes(StandardCharsets.UTF_8));
            }
            publisher.waitForConfirmsOrDie(10_000);

            CountDownLatch slowReceivedFirst =
                    new CountDownLatch(1);
            CountDownLatch allAcked =
                    new CountDownLatch(COUNT);
            List<String> completion =
                    new CopyOnWriteArrayList<>();

            slow.basicQos(1);
            fast.basicQos(1);

            String slowTag = slow.basicConsume(
                    queue, false,
                    (tag, delivery) -> {
                        long deliveryTag =
                                delivery.getEnvelope().getDeliveryTag();
                        int value = Integer.parseInt(
                                new String(delivery.getBody(),
                                        StandardCharsets.UTF_8));

                        slowReceivedFirst.countDown();
                        try {
                            Thread.sleep(900);
                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                            slow.basicNack(deliveryTag, false, true);
                            return;
                        }

                        completion.add("slow:" + value);
                        slow.basicAck(deliveryTag, false);
                        allAcked.countDown();
                    },
                    tag -> System.out.println("slow cancelled"));

            if (!slowReceivedFirst.await(
                    5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Slow consumer didn't receive first delivery");
            }

            String fastTag = fast.basicConsume(
                    queue, false,
                    (tag, delivery) -> {
                        long deliveryTag =
                                delivery.getEnvelope().getDeliveryTag();
                        int value = Integer.parseInt(
                                new String(delivery.getBody(),
                                        StandardCharsets.UTF_8));

                        try {
                            Thread.sleep(20);
                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                            fast.basicNack(deliveryTag, false, true);
                            return;
                        }

                        completion.add("fast:" + value);
                        fast.basicAck(deliveryTag, false);
                        allAcked.countDown();
                    },
                    tag -> System.out.println("fast cancelled"));

            if (!allAcked.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Not all deliveries were ACKed");
            }

            System.out.println("Business completion:");
            for (String item : completion) {
                System.out.println("  " + item);
            }

            fast.basicCancel(fastTag);
            slow.basicCancel(slowTag);
            publisher.queueDelete(queue);
        }
    }
}
```

### 13.2. Possible Output

```text
Business completion:
  fast:1
  fast:2
  fast:3
  ...
  fast:11
  slow:0
```

**Illustrative output**, not a guarantee of exact timestamps. The point is that slow received index 0 first, yet fast can commit indices 1..11 before slow commits 0. RabbitMQ can still deliver in enqueue FIFO order.

### 13.3. Key Takeaways

- **Two receiving channels** execute callbacks independently; the Java client does not guarantee completion ordering across two channels.
- **`prefetch=1` per consumer** does not restore ordering if there are **multiple active consumers**.
- Publish and enqueue order **are preserved**, yet business completion can invert.
- If business logic requires version 1 before version 2, competing consumers on a single queue must be paired with version-aware state or avoid this concurrency model.
- The code does not test crashes/requeues; when failures occur, ordering requires an even clearer contract.

**Do not use a lab with exclusive/non-durable queues to test durability/quorums.** It only illustrates ordering boundaries.

## 14. Spring AMQP: One Synchronous Listener Is Not Enough Across Multiple Replicas

### 14.1. Configuring One Consumer in a Single Spring Container

```yaml
spring:
  rabbitmq:
    host: localhost
    listener:
      type: simple
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
        acknowledge-mode: auto
        default-requeue-rejected: false
```

Listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderedBillingListener {

    private final BillingTransactionService service;

    public OrderedBillingListener(BillingTransactionService service) {
        this.service = service;
    }

    @RabbitListener(queues = "billing.orders.ordered.q")
    public void receive(String json) {
        // Sync: service must commit DB before returning.
        service.processInOrderAndIdempotently(json);
        // Spring AUTO: container typically ACKs after successful return.
    }
}
```

**`BillingTransactionService` is an application dependency that must be implemented for real.** If a compilable class is needed, provide the interface/service in a real module; this snippet describes the contract without fake DB handling.

Points to distinguish:

- Spring `AcknowledgeMode.AUTO` **is not AMQP `autoAck=true`**: the container typically ACKs after the listener completes successfully.
- `prefetch=1` sets the limit of unacked deliveries on a single consumer.
- `concurrency=1`, `max-concurrency=1` limit the number of consumers in **this container**.
- **If the deployment runs 5 Spring pods with the same configuration on the same queue, the broker still sees around 5 competing consumer subscriptions.** To keep only one active consumer across the entire queue, coordinate replicas or enable SAC on the broker.
- If the listener calls `CompletableFuture.runAsync(...)` and returns, Spring may ACK **before business commit** unless a framework-supported async-return contract is used.

### 14.2. SAC for Multiple Replicas with One Active

With `x-single-active-consumer=true` on the queue, multiple Spring pods can register, while the broker delivers to one active subscription per SAC rules.

```text
billing.orders.ordered.q:
  pod-1: Consumer C1 → ACTIVE
  pod-2: Consumer C2 → WAITING
  pod-3: Consumer C3 → WAITING

pod-1 disconnects:
  broker promotes pod-2/pod-3 as the new active
```

**Test failover thoroughly**: Unacked messages from the old active consumer may be redelivered; the new app needs idempotency and version guards. If the old app continues side effects during a network partition after the broker switches active, rely on DB transactions/leases/fencing where critical processing is required.

### 14.3. SMLC and DMLC Have Different Threading Models

- **SMLC** uses dedicated listener threads for consumers and internal queues. Concurrency follows `concurrentConsumers`/`maxConcurrentConsumers`.
- **DMLC** invokes listeners on RabbitMQ Java client dispatch threads; concurrency is controlled by `consumersPerQueue`.
- SMLC `concurrency="1-4"` is a min/max range; DMLC uses a single integer for consumers per queue.
- **Do not infer business thread counts from prefetch** and do not assume DMLC has one dedicated OS thread per consumer.

When strict ordering is required, control the **actual active subscription count**, not just thread names or single-pod settings.

## 15. Ordering per Business Key: Often More Important Than System-Wide FIFO

Many systems do not need every event across all orders processed sequentially. Instead, they need:

```text
Order ORD-A:
  A.v1 → A.v2 → A.v3   (preserve order)

Order ORD-B:
  B.v1 → B.v2 → B.v3   (preserve order)

However:
  A.v2 and B.v2 can be processed concurrently.
```

**Ordering per `aggregateId`** provides far better throughput than serializing every event in the entire system.

### 15.1. Choosing the Right Key and Version

Suggested payload:

```json
{
  "eventId": "evt-a-v3",
  "aggregateId": "ORD-A",
  "aggregateVersion": 3,
  "eventType": "order.completed.v1",
  "occurredAt": "2026-11-28T03:00:00Z",
  "payload": {
    "status": "COMPLETED"
  }
}
```

Meaning:

- `eventId` stays **stable across retries** of the same event; used for deduplication.
- `aggregateId` identifies the group that must be processed sequentially.
- `aggregateVersion` provides causal ordering **owned by the business source**.
- `occurredAt` is useful for diagnostics, **not a replacement for version** due to clock skew.
- `eventType` selects versioned converters/validators/routing.

### 15.2. Partitioning Queues by Business Key

```mermaid
flowchart LR
    PUB["Order outbox publisher"] --> EX["orders.partitioned<br/>consistent hash/sharding"]
    EX -->|"hash(orderId) → shard 0"| Q0["orders.partition.0.q"]
    EX -->|"hash(orderId) → shard 1"| Q1["orders.partition.1.q"]
    EX -->|"hash(orderId) → shard 2"| Q2["orders.partition.2.q"]
    Q0 --> C0["One active consumer<br/>sequential processing"]
    Q1 --> C1["One active consumer<br/>sequential processing"]
    Q2 --> C2["One active consumer<br/>sequential processing"]
```

You can use a **consistent hash exchange plugin** or have the publisher compute a stable shard key and route via a direct exchange. Plugins and topology must be installed/provisioned per policy; never assume `x-consistent-hash` is available on every broker.

Simple producer-side hash example:

```java
// Illustrative; do not rely on arbitrary object hashCode()
// across different languages/rules among services.
int shard = Math.floorMod(orderId.hashCode(), 3);
String routingKey = "orders.shard." + shard;

channel.basicPublish(
        "orders.partitioned",
        routingKey,
        true,
        properties,
        payload);
```

To run, `orders.partitioned` must be bound to the three queues using those keys. In real systems, **the hash algorithm and shard count must remain stable during normal operation**. Changing 3 to 4 alters the shard of many `orderId`s, risking out-of-order processing if old queues have not drained.

**Crucial:** Partitioning only keeps events with the same key in one lane; it **does not automatically reorder** two publisher channels that emitted v2 before v1. Upstream still needs outbox sequencing / a single ordered publisher per key.

### 15.3. When Scaling Shard Count Is Needed

Migration plan:

1. Record current shard mappings and owners.
2. Pause or coordinate publishing for aggregates being moved.
3. Wait for old lanes to process up to a safe watermark.
4. Switch routing version to the new shard mapping.
5. Activate the new consumer lanes.
6. Reconcile `aggregateVersion` and missing events.
7. Maintain a rollback plan that does not create two active lanes for the same business key.

Arbitrarily changing live bindings while both lanes are consuming can send events for the same order to both old and new queues, breaking ordering.

## 16. Database Version Guard: The Last Line of Defense

Even a single queue + single channel + SAC needs protection against retries, duplicates, and failover. A useful invariant:

> For each `aggregateId`, the database accepts event version `v` only when the current state has completed version `v-1`. An already-processed event with the same `eventId` must be a no-op.

### 16.1. Transaction Algorithm

```text
BEGIN TRANSACTION

Read state/order projection and LOCK by aggregateId.

If eventId already exists in processed_events:
    COMMIT (no-op), consumer ACK.

If event.version <= lastAppliedVersion:
    Classify as duplicate/stale event;
    do not re-apply business side effects;
    record handling safely or alert per contract.

If event.version == lastAppliedVersion + 1:
    Validate state transition.
    Apply business changes.
    Update lastAppliedVersion = event.version.
    Insert processed_events(eventId).
    COMMIT, then consumer ACK.

If event.version > lastAppliedVersion + 1:
    ROLLBACK / bounded defer;
    DO NOT ACK as applied;
    do not hot-loop NACK-requeue infinitely.
```

**Domain-specific note:** Some aggregates emit multiple events with the same version or use sequences split by event type; adjust the invariant to match the source contract. Do not blindly copy the `v-1` formula if the source does not guarantee contiguous versions.

### 16.2. SQL Illustrating an Atomic Guard

Suppose a state table with `aggregate_id` and `last_version` initialized to 0:

```sql
-- Single transaction, paired with unique event_id handling in processed_events.
UPDATE order_projection
SET
    status = :next_status,
    last_version = :event_version
WHERE
    aggregate_id = :aggregate_id
    AND last_version = :event_version - 1;
```

- **1 row updated**: the next version is accepted; proceed to insert into `processed_events` and commit.
- **0 rows updated**: could be duplicate, stale event, gap, or missing aggregate; **do not assume retrying will fix it**—read state and classify.
- Within the same transaction, ensure external non-DB side effects do not execute twice (e.g., payment capture requires an idempotency key at the target API).
- With an appropriate DB, row locks/optimistic updates and unique constraints prevent two competing workers from overwriting versions.

### 16.3. Storing Events Awaiting a Gap

If v3 arrives before v2:

```text
DB lastVersion=1
Receive v3:
  durably store pending_event(orderId, version=3, eventId)
  and ACK message ONLY AFTER pending_event safely commits

Receive v2:
  commit v2 → lastVersion=2
  fetch pending v3 → commit v3 → lastVersion=3
```

This is a **durable inbox** design. If ACKing only after safely recording in the inbox, business work can occur later without holding deliveries Unacked indefinitely. You must have a reprocessing worker, TTL/retention, gap-age metrics, and alerts if v2 is truly missing. Never ACK a gapped event without a reliable storage/recovery path.

## 17. Load Control and Reliability Factors Related to Ordering

### 17.1. Prefetch and Throughput

| Configuration | Characteristics | Best Fit |
|---|---|---|
| 1 consumer, `prefetch=1`, synchronous | Simplest way to commit sequentially | Strict ordering needed, moderate throughput |
| 1 consumer, `prefetch=20`, synchronous | Multiple deliveries pre-fetched, yet commits remain sequential | Fewer round trips, still monitor RAM/recovery |
| 1 consumer, `prefetch=20`, async pool 20 | Completion can invert | Only if business keys are serialized or guarded |
| 10 consumers, `prefetch=1` | 10 deliveries can process concurrently | Does not preserve global commit order |
| SAC, `prefetch=1`, sync | One active and one unacked delivery | Ordering + failover, redeliveries still occur |
| Shards by orderId, one active/shard | Parallel across keys, sequential within key | Scaling per-aggregate ordered processing |

**Do not arbitrarily increase consumer count to clear a backlog** if the SLA requires global FIFO. Changing concurrency is a **semantic** decision, not merely a performance tweak.

### 17.2. Quorum Queues Do Not Fix Business Order Automatically

Quorum queues replicate state by majority for durability. They **do not turn two active consumers into a single execution lane**, do not validate side effects, and do not turn priority messages into FIFO.

RabbitMQ has a **delivery limit** for quorum queues: when a message is redelivered beyond the limit, it may be dead-lettered/discarded per configuration. This must be in the runbook because an older-version event can leave the main queue before newer-version events are processed.

### 17.3. Do Not ACK Early to Avoid Backlogs

If a consumer ACKs v1 before DB commit and then crashes, the broker considers v1 finished. Later v2 can arrive when v1 was never successfully recorded. This failure **cannot be fixed by single-channel FIFO alone**.

Instead:

- Commit DB/idempotency before consumer ACK.
- Retry with bounded backoff and a DLQ with an owner.
- If work is long-running, write to a durable inbox + ACK after inbox commit, then let a sequential workflow worker process.
- Monitor `lastAppliedVersion`, gap age, and pending counts per key.

### 17.4. Publisher Timeouts Can Also Create Duplicates

A publisher confirm timeout is **UNKNOWN**, not proof the broker never received the message. The outbox may retry v2 with the same `eventId`. Quorum replication helps broker durability, not business idempotency.

## 18. Failure Matrix: Asking Ordering Questions at Each Failure

| Failure | Ordering Impact | Control |
|---|---|---|
| One publisher thread blocks, another publishes v3 on another channel | v3 may enqueue before v2 | Per-key ordered outbox, single owner per key |
| Exchange fails to route v2 to queue | Consumer sees v1 then v3 | `mandatory` returns, binding verification |
| Competing consumers A/B, A processes v1 slowly | B commits v2 before v1 | SAC/single consumer or DB version guard |
| Callback delegates to executor pool | v3 commits earlier than v1 | Serialize per key, bounded pool + version guard |
| `basicNack(requeue=true)` on v1 | v1 may be re-observed after v2 | Retry design, idempotency/gap handling |
| Consumer crashes after committing v1 before ACK | Duplicate v1 redelivered | Unique eventId, no-op duplicate |
| Priority queue receives high-priority v3 | v3 delivered before low-priority v1 | Do not mix priorities in sequences needing strict order |
| SAC active consumer loses connection | Standby becomes active, Unacked may redeliver | Failover testing, fencing/idempotency |
| Quorum delivery limit reached | v1 may go to DLQ before v2 | DLQ alerts, block/repair gap |
| DB lock timeout processing v1 | v2 may be picked up in another pool | DB transaction/version check |
| Publisher confirmations arrive out of publish order | Corrupts outbox if relying on confirm order | Correlate by publishSeqNo/eventId |
| Changing shard count/routing hash while backlog exists | Same order's events in two queues | Drain + controlled watermark/cutover |
| Spring deploys 4 more replicas | From 1 to 5 competing consumers | SAC or a true single active lane |
| Consumer ACKs early | Earlier event may lose business effect | ACK after commit or after durable inbox commit |
| Queue TTL/overflow discards v2 | Gap v1→v3 appears | Retention, DLX, and business reconciliation |

## 19. Observing and Diagnosing Actual FIFO Behavior

### 19.1. Broker Metrics

```bash
# Check queues, consumer counts, and Ready/Unacked.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

# Inspect consumer subscriptions.
rabbitmqctl list_consumers -p /

# Inspect channels with consumer/Unacked counts.
rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged

# Inspect bindings.
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key
```

CLI fields depend on the RabbitMQ version. Check the help output for your deployed version. **No broker metric by itself proves the database committed events in version order 1→2→3** without instrumenting business state.

### 19.2. Application Metrics Confirm Business Ordering

Record these fields:

```text
eventId=evt-1001-v2
aggregateId=ORD-1001
aggregateVersion=2
publisherChannelGeneration=11
publishSeqNo=205
queue=billing.orders.ordered.q
consumerTag=billing-ordered-1
redelivered=false
lastAppliedVersionBefore=1
result=COMMITTED
lastAppliedVersionAfter=2
dbTransactionId=...
```

Do not log full sensitive payloads. Track:

- `ordering_gap_count`: events with version exceeding `lastVersion+1`.
- `ordering_gap_oldest_age`: age of the oldest open gap.
- `duplicate_event_count`: previously processed eventIds received again.
- `stale_version_count`: events with older versions.
- `out_of_order_completion_count`: commits with unexpected version numbers.
- `business_commit_latency_p95/p99`.
- `redelivery_rate`, `messages_unacknowledged`, `dlq_depth`.
- `active_consumer_count` and SAC active/standby status where available.
- `publisher_return_rate` and `publisher_confirm_unknown_count`.

These metric names are **suggested application instrumentation**, not exact out-of-the-box RabbitMQ exporter metric names.

### 19.3. Distinguish Delivery Logs from Commit Logs

If you see:

```text
12:00:00.010 Delivered v1
12:00:00.011 Delivered v2
12:00:00.050 Committed v2
12:00:00.700 Committed v1
```

the broker may have delivered in order, while the application **completed out of order**. Never use delivery logs to claim "processed in order"; measure **DB commits/event versions**.

## 20. Purposeful Testing

Do not just run a few hundred messages, see it "work" once, and stop. Key tests:

1. **Single channel/single consumer:** publish 0..N, verify the completion list is in order.
2. **Same channel/multiple consumers:** enable multiple subscriptions with varying delays, demonstrating completion order can invert.
3. **Two publisher channels:** emit A1,A2 and B1,B2 concurrently, verify **each local sequence** preserves enqueue order while **making no assumption on merged order**.
4. **Prefetch:** same consumer, test prefetch 1 and 20 with synchronous vs. async processing.
5. **NACK/requeue:** inject an exception on v1, observe redelivery and gaps.
6. **Connection loss:** commit v1 then block consumer ACK, reconnect, verify idempotency.
7. **Priority queue:** publish low A, high B before consuming, verify priority can change delivery order.
8. **SAC failover:** start two consumers, only one active; kill active, verify standby takes over without duplicate side effects.
9. **Outbox publisher failure:** kill publisher after DB commit before confirm, replay same event ID, verify consumer deduplication.
10. **Shard migration:** simulate changing routing mappings, demonstrating the need for drain/watermark.
11. **Gap event:** intentionally send v3 before v2; DB guard must reject/defer v3.
12. **Quorum delivery limit/DLQ:** cause v1 to fail repeatedly; verify the version gap triggers an alert and operators have a replay path.

**Do not fault-inject on production clusters.** Use a dedicated test vhost/broker, tracking topology and test windows.

## 21. Exercises and Answers

**Q1.** A publisher on one channel sends v1, v2, v3 sequentially with the same routing key to a FIFO queue. Is enqueue order guaranteed?

**A:** Yes, when published sequentially on the **same AMQP channel** and all three messages route to that queue.

**Q2.** Two publisher channels: P1 sends A1→A2, P2 sends B1→B2. Is the queue guaranteed to receive A1,A2,B1,B2?

**A:** No. The two sequences can interleave; only A1 before A2 and B1 before B2 are guaranteed locally per channel.

**Q3.** A FIFO queue has two consumers. C1 receives v1 taking 500 ms, C2 receives v2 taking 20 ms. Can the DB commit v2 first?

**A:** Yes. Enqueue/delivery FIFO does not imply business commit FIFO with multiple active consumers.

**Q4.** The same Java consumer/channel receives v1,v2,v3 and callbacks process inline synchronously, prefetch=10. Must commits invert?

**A:** No. The Java client dispatches in order on a channel; sequential inline processing can preserve completion order even with multiple Unacked deliveries. Prefetch 1 is simpler to reason about.

**Q5.** Does a single consumer with prefetch=1 eliminate all duplicates after a crash?

**A:** No. A crash after DB commit before ACK can redeliver v1. Deduplication by eventId is still required.

**Q6.** One consumer receives v1,v2,v3, but the callback calls `pool.submit` across three threads. Why can DB order invert?

**A:** Worker execution is not serialized in callback order; v3 can finish before v1.

**Q7.** SAC has three subscribers, one active. Are three business workers processing concurrently?

**A:** Do not assume so. SAC only delivers to one active consumer; that listener could still delegate to multiple workers, so additional concurrency constraints are needed.

**Q8.** Spring Boot sets `simple.concurrency=1`, and the app has 6 pods consuming the queue. Is there only one active consumer system-wide?

**A:** No. There can be 6 subscriptions; use SAC or run only one receiving replica if one active consumer is desired.

**Q9.** A quorum queue has strict priorities, and messages for the same order have priorities 1, 5, 2. Is version order guaranteed?

**A:** No; priority can make dispatch diverge from FIFO. RabbitMQ 4.3+ quorum queues enforce strict priorities 0–31.

**Q10.** Is the `redelivered=true` flag proof that the previous consumer already committed to the DB?

**A:** No. It only indicates the broker marked the delivery as possibly delivered earlier; eventId/idempotency and DB state are required.

**Q11.** A consumer receives v3 while `lastAppliedVersion=1`. Should it keep calling `basicNack(requeue=true)` until v2 appears?

**A:** No. That can cause a requeue loop. Use bounded delayed retry or a durable inbox waiting on the gap and alert on missing v2.

**Q12.** A queue is routed to from multiple exchanges. One producer uses exactly one channel. What is guaranteed?

**A:** From that producer channel, publishes reaching the same queue are enqueued in publish order. There is no total order guarantee across different publisher channels.

**Q13.** Publisher confirms are enabled and confirm for v3 arrives before v2. Is RabbitMQ enqueuing out of order?

**A:** Do not infer that. Publisher confirm timing differs from queue enqueue order; correlate sequence numbers rather than using ACK arrival order to check FIFO.

**Q14.** Why can `deliveryTag=3` not be used as `aggregateVersion=3`?

**A:** Delivery tags are channel-scoped and increment per received delivery, not domain versions; reconnects/new channels start a fresh tag namespace.

**Q15.** Do two queues split by type (`orders.created` and `orders.paid`) preserve order across the whole order?

**A:** No. Each queue has independent consumers/latency. The same ordering lane or a version guard is required.

**Q16.** When changing hashing from 3 shards to 4 shards, can the same `orderId` switch queues?

**A:** Yes. If the old queue has not drained, events for the same entity can be processed concurrently; a controlled watermark cutover plan is required.

**Q17.** Why is idempotency needed even with SAC and quorum queues?

**A:** Quorum protects queue replication and SAC selects one active consumer, yet lost ACKs/failover cause duplicate redeliveries; the database requires idempotency.

**Q18.** A consumer receives event version 7 while the DB is at version 5. How does a durable inbox help?

**A:** It safely stores v7, ACKs after committing to the inbox, waits for v6, and then applies v7 in order; monitoring/alerting for missing v6 is needed.

**Q19.** Message v1's TTL expires before a consumer receives it. V2 remains. Can v2 be validly processed under a version guard?

**A:** If the invariant requires v1 first, no. V1 must be located/restored or an explicit, audited transition-skip policy must be applied.

**Q20.** How do you choose between one global FIFO queue and 16 partition queues by `orderId`?

**A:** If strict total order across all events is required, use one ordered lane; if only per-order ordering is needed, partitioning increases inter-key parallelism while requiring stable routing and sequential per-lane processing.

**Q21.** Does checking `messages_ready=0` alone prove versions 1..N all committed in order?

**A:** No. Messages may be Unacked, in DLQ, expired by TTL, or ACKed early; reconcile against DB versions/business state.

**Q22.** Are consumer priority and message priority the same?

**A:** No. Consumer priority selects the preferred subscriber; message priority alters message selection for dispatch. Neither guarantees domain order on its own.

## 22. Safe Ordering Implementation Checklist

- **Explicitly documented the ordering type required:** system-wide total FIFO or per `aggregateId` only?
- **Identified the source of `aggregateVersion`** and the event-emitting transaction?
- **One publisher owner per ordering lane**, or another way to prevent out-of-order publishes across channels?
- **All events for the same key route to the right queue/lane**, with no missing bindings/gaps?
- **No unsynchronized concurrent publishing on a shared channel**?
- **Verified queue type and message priority behavior for the RabbitMQ version**?
- **Accurate count of active consumers**, across all pods/replicas?
- **SAC enabled when standby failover is needed**, declared at queue creation and failover-tested?
- **Listener processes synchronously or serializes per key**, without `runAsync` fire-and-forget ACKs?
- **Bounded prefetch**, set to 1 when simplifying delivery/ACK ordering?
- **ACK after DB commit**, with `eventId` idempotency and unique constraints?
- **Atomic DB version guard**, clearly handling duplicates/stale/gaps?
- **Delayed retry strategy**, avoiding infinite NACK requeue on gaps?
- **DLX/DLQ with an owner**, preventing old-version events from silently disappearing?
- **Tested channel/connection loss**, active consumer failover, and UNKNOWN publish confirms?
- **Checked publisher returns** if the contract requires every version to reach the same queue?
- **Watermark/drain plan before scaling shards**, preventing double active lanes?
- **Metrics for gaps/versions/commit order**, not just delivery order logs?
- **Reconciliation runbook across Order DB → Outbox → RabbitMQ → Billing DB** when events go missing?
- **Enforced permissions, secrets, TLS**, and avoided logging sensitive payloads just to debug ordering?

## 23. Summary

**Ordering guarantees within a single RabbitMQ channel and queue are conditional guarantees, not a promise that all business tasks complete in order.**

- **Publisher:** Sequential publishing on **one channel** to **the same queue** enqueues messages in that order. Multiple channels/connections can interleave.
- **Queue:** FIFO describes normal enqueue/dequeue; priorities and redeliveries can change observed order.
- **Consumer:** Java client preserves callback dispatch order on the same channel; **multiple active consumers or async business workers** can commit/ACK out of order.
- **Simple design:** one active consumer, synchronous callback, `prefetch=1`, ACK after business commit; use **SAC** if standby failover is needed.
- **Scalable design:** partition by stable business key, one ordered lane per shard, plus **`eventId`, `aggregateVersion`, version guards, and durable inbox/outbox**.
- **Reliability:** publisher confirms, mandatory returns, manual consumer acknowledgements, retry/DLX, quorum queues, idempotency, and cluster operations address distinct risks; no single mechanism creates exactly-once business ordering.

**The deciding question:** *Do you want the broker to deliver messages in order, or do you want the database to record business state in order?* The latter demands protection in the **application and database**, even when RabbitMQ does its part flawlessly.

### Official References

- [RabbitMQ — Queues: Message Ordering and Preserving Message Order](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Broker Semantics: Message Ordering](https://www.rabbitmq.com/docs/semantics)
- [RabbitMQ — Consumers: Concurrency and Single Active Consumer](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Negative Acknowledgements and Requeue](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Java Client API Guide: Thread Safety and Consumer Dispatch](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Publishers, Mandatory Returns and Routing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Asynchronous Consumer and Prefetch](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Choosing a Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html)

# Requeue, Redelivery, and Observed Order Changes in RabbitMQ

## 1. When FIFO Still Produces "B Processed Before A"

The Order Service emits two events in sequence:

~~~text
A = OrderCreated(orderId=O-1001, version=1)
B = OrderPaid(orderId=O-1001, version=2)
~~~

The publisher uses **one AMQP channel**, and the exchange routes A then B into queue `orders.events`. Consumer A receives A, hits a database error, and NACKs with `requeue=true`. Meanwhile consumer B already received and committed B. Only afterward is A redelivered.

~~~text
11:00:00.001  Publisher publishes A then B
11:00:00.010  Consumer-1 receives A (unacked)
11:00:00.011  Consumer-2 receives B (unacked)
11:00:00.020  Consumer-2 COMMITS B and ACKs
11:00:00.030  Consumer-1 NACKs A with requeue=true
11:00:00.050  Consumer-2 receives A again, redelivered=true
11:00:00.060  Consumer-2 COMMITS A and ACKs
~~~

RabbitMQ did not necessarily "violate FIFO." The queue may have enqueued in order A → B; **consumer commits** occurred in order B → A because of handler concurrency and requeue.

This lesson belongs to the **Ordering and Priorities** chapter of the module on building asynchronous messaging systems with RabbitMQ, covering exchanges, queues, bindings/routing, and Java Client/Spring AMQP practice. Concepts such as publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations also affect this scenario.

### Objectives

After studying this lesson, you can:

1. Distinguish **publish order, enqueue order, delivery order, and business commit order**.
2. Explain FIFO boundaries when using multiple publisher channels, competing consumers, and prefetch.
3. Predict the consequences of `basicAck`, `basicNack(requeue=true)`, `basicReject`, `basicRecover`, and closing a channel with unacked deliveries.
4. Distinguish broker redelivery from publisher republish and logical duplicates.
5. Interpret `redelivered` accurately, without using it as proof that an event was already processed.
6. Design retry/backoff/DLX strategies and control poison-message loops.
7. Understand the differences among classic queues, quorum queues, Single Active Consumer (SAC), and message priorities.
8. Write Java Client/Spring AMQP consumers demonstrating processing order and safeguards.
9. Preserve per-key ordering using version validation, partitioning, and idempotency.
10. Design labs to **observe** behavior rather than assuming RabbitMQ always redelivers in a fixed position.

> **Core rule:** Queue FIFO is not equivalent to *business effects exactly-once and in order*. Requeuing can create duplicate deliveries and change the order that the application observes or commits.

## 2. Four Orders That Must Be Kept Separate

| Layer | Who Decides? | Example | Limitation |
| --- | --- | --- | --- |
| **Publish order** | Calls on a publisher channel | `publish(A) → publish(B)` | Multiple channels have no global order |
| **Enqueue order** | Exchange/binding and queue | Queue stores A before B | Can interleave messages from multiple publisher channels |
| **Delivery order** | Queue and consumer scheduler | A sent to C1, B to C2 | Affected by competing consumers, priority, and redelivery |
| **Processing/commit order** | Handler, transaction, external API | B commits before A | Broker does not coordinate commit order outside RabbitMQ |

Important point: AMQP's **delivery tag** number is not a business sequence. Tags only increment per consumer channel for ACK/NACK; if a message is requeued and routed to another channel, it gets a delivery tag from the new channel.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as RabbitMQ Queue
    participant C1 as Consumer 1
    participant C2 as Consumer 2
    participant DB as Business Database
    P->>Q: Publish A (version 1)
    P->>Q: Publish B (version 2)
    Q-->>C1: Deliver A, redelivered=false
    Q-->>C2: Deliver B, redelivered=false
    C2->>DB: COMMIT B
    C2->>Q: ACK B
    C1->>Q: NACK A, requeue=true
    Q-->>C2: Deliver A again, redelivered=true
    C2->>DB: Check version, then apply/defer A
    C2->>Q: Settle A
~~~

The diagram shows **one possible execution schedule**, not a claim that the broker always delivers A to C2. Once B has committed, no choice of requeue position can "undo the commit order."

## 3. RabbitMQ's Default FIFO — Within What Scope Does It Hold?

According to the RabbitMQ Queues Guide:

- Messages published via **one publisher channel** are enqueued in publish order into every queue to which they are routed.
- When publishing concurrently from **multiple connections/channels**, independent sequences can interleave.
- RabbitMQ strives to provide FIFO at the dequeue/delivery level.
- Message priorities, multiple active consumers, and redeliveries affect the order observed by **each individual consumer**.

~~~text
One publisher channel:
  publish A -> publish B -> publish C

One non-priority queue:
  enqueue A -> B -> C

One consumer processing synchronously, prefetch=1, no errors:
  receive A -> commit A -> ACK A
  receive B -> commit B -> ACK B
  receive C -> commit C -> ACK C
~~~

Conversely, a single async consumer or two competing consumers are enough for **commit order to invert** even when RabbitMQ delivers FIFO.

### 3.1. One Event Routed to Multiple Queues Has No Shared Commit Order

A fanout/topic exchange can route the same A, B into both `billing.events` and `audit.events`. Each queue has its own consumers. Billing may commit B before A while Audit commits A before B. There is no shared transaction clock across all subscribers.

## 4. ACK/NACK and How They Change Message Lifecycle

| API | Meaning | Impact on Ordering |
| --- | --- | --- |
| `basicAck(tag,false)` | ACKs one delivery | Completes that delivery; no longer eligible for requeue |
| `basicAck(tag,true)` | ACKs all unacked deliveries with tag ≤ tag on the channel | Dangerous if the entire group has not committed yet |
| `basicNack(tag,false,true)` | NACKs one delivery and requests requeue | Message returns for delivery, may interleave with newer messages |
| `basicNack(tag,true,true)` | NACKs multiple unacked deliveries ≤ tag, requeue | Entire batch can redeliver, hard to reason about commit order |
| `basicNack(tag,false,false)` | NACKs without requeue | May dead-letter if DLX exists, or be dropped |
| `basicReject(tag,true)` | Rejects one delivery and requeues | Redelivery may be out of order; quorum counter differs from `basic.nack` in 4.3+ |
| `basicReject(tag,false)` | Rejects one delivery, no requeue | May dead-letter |
| `basicRecover(true)` | Asks broker to requeue unacked deliveries on channel | Triggers redelivery, alters observed order |
| Closing channel with unacked | Broker may requeue unacked deliveries | Another consumer receives and commits on a new schedule |

Example:

~~~java
channel.basicAck(deliveryTag, false);          // ACK one
channel.basicNack(deliveryTag, false, true);   // Requeue one
channel.basicNack(deliveryTag, false, false);  // NACK -> DLX if configured
channel.basicReject(deliveryTag, true);        // Reject + requeue
~~~

**Never ACK/NACK on a channel other than the one that received the delivery.** Delivery tag `17` on channel A does not identify a message on channel B.

### 4.1. `basicCancel` Does Not Settle Unacked Deliveries

`basicCancel(consumerTag)` stops incoming new deliveries without automatically ACKing/NACKing already-issued deliveries. If the handler is still running, it can ACK on the open channel. If the channel closes while unacked messages remain, the broker may requeue them. Graceful shutdown requires draining in-flight work, ACKing after commit, and honoring contract timeouts.

## 5. Requeue Position: Not Always "Back of the Queue"

RabbitMQ Broker Semantics states that since version 2.7.0, the broker maintains messages in publication order inside the queue structure, even across requeues or channel closes. The RabbitMQ Acknowledgements Guide also explains that requeued messages are placed back in their **original position if possible**, or **closer to the head of the queue** depending on concurrent deliveries/concurrency.

Therefore, both of the following claims are **incorrect**:

- "`basicNack(..., true)` always pushes the message to the tail of the queue."
- "`basicNack(..., true)` guarantees the message is delivered immediately on the very next callback in every environment."

### 5.1. Same Enqueue Order, Different Commit Order Example

~~~text
Queue before dispatch: [A, B, C]
Consumer 1 holds A (unacked)
Consumer 2 holds B, processes successfully, and ACKs
Consumer 1 NACKs A, requeue=true
Broker redelivers A, while B has already committed

Original enqueue order: A -> B
Observed commit order:  B -> A
~~~

Requeue position cannot undo a commit that already happened. If B requires A, business logic must check versions/predecessors instead of relying on queue position.

### 5.2. Hot Loop When A Repeatedly Fails

~~~text
A (initial delivery) -> NACK requeue=true
A (redelivery)       -> NACK requeue=true
A (redelivery)       -> NACK requeue=true
...
~~~

A poison message can spin very rapidly, wasting CPU/network and delaying B/C. Immediate requeue has **no built-in backoff**. Use bounded retries, delayed retries, or a DLQ.

## 6. `redelivered` Is Broker Delivery Metadata

Java Client:

~~~java
boolean redelivered =
    delivery.getEnvelope().isRedeliver();

long deliveryTag =
    delivery.getEnvelope().getDeliveryTag();

String eventId =
    delivery.getProperties().getMessageId();
~~~

`redelivered=true` means the broker marked this delivery as having been previously delivered and returned to the queue. It **does not prove the previous handler ran**: the connection may have dropped before the callback even received the message.

`redelivered=false` indicates the first delivery of **this broker message**, yet the publisher might have republished the same logical event after losing a confirm. The new publication's first delivery has `false` even if the business event was already processed.

| Value | Accurate Interpretation | False Inference |
| --- | --- | --- |
| `true` | This is a redelivery of the broker message | Event definitely committed |
| `false` | First delivery of the current broker message | Business event is definitely unique |

**Do not** use this flag to ACK and skip messages, as a deduplication key, or to count retry attempts. You need a business `eventId`, a durable inbox/state, and idempotency.

## 7. Prefetch Determines How Many Messages Can "Get Ahead"

~~~java
channel.basicQos(1);
channel.basicConsume(
    "orders.events",
    false, // manual ACK
    callback,
    cancelCallback
);
~~~

`basicQos(1)` caps unacked deliveries at one **per consumer** under standard RabbitMQ semantics. If the consumer processes synchronously and ACKs A before receiving B, it provides an easy basis for reasoning about order.

However, **`prefetch=1` does not guarantee global processing order with multiple active consumers**. C1 can hold A while C2 holds B; B can commit before A.

### 7.1. Prefetch Greater Than 1

With `prefetch=10`, a consumer can hold A..J unacked simultaneously. If the handler dispatches via a thread pool, B can complete before A even though the callback received A before B. The consumer process needs a serial executor or a transaction version guard if strict ordering is required.

Spring AMQP since version 2.0 uses a default prefetch of **250**. Spring documentation advises **setting it to 1** when strict ordering is needed, alongside reducing concurrency and avoiding async processing that breaks order.

| Prefetch | Benefit | Pitfall |
| --- | --- | --- |
| `1` | Easy to reason about, minimal unacked | Lowers throughput with slow I/O |
| `5–20` | Increases utilization | Requires managing concurrent work |
| `250` | Good throughput for suitable consumers | Can hold many bodies in RAM, reorders if async |
| `0` | Unlimited outstanding count under QoS | Risk of overloading client |

## 8. Two Competing Consumers: Received FIFO, Commits Can Invert

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Queue
    participant C1 as Consumer A
    participant C2 as Consumer B
    participant DB as Database
    P->>Q: Publish A, then B
    Q-->>C1: Deliver A (unacked)
    Q-->>C2: Deliver B (unacked)
    Note over C1: DB error / waiting
    C2->>DB: Commit B
    C2->>Q: basicAck(B)
    C1->>Q: basicNack(A, false, true)
    Q-->>C2: Redeliver A (or to C1)
    C2->>DB: Check version before committing A
    C2->>Q: Settle A
~~~

With competing consumers, the broker does not know that `version=2` can only apply after `version=1`. The application can:

- Allow only **one active consumer** on the queue with `prefetch=1`.
- Or partition by entity key, processing each partition sequentially.
- Or use database version/predecessor validation and defer events whose prerequisites are unmet.
- Or use streams/super streams if offsets, replay, and per-partition ordering are needed.

A log showing "RECEIVED B" before "RECEIVED A" does not prove the broker dispatched B before A: two hosts can have clock drift, async logging, and network latency.

## 9. Multiple Publisher Channels: No Global Total Order

Suppose two publishers both send to `orders.events`:

~~~text
Publisher channel P1: A1 -> A2 -> A3
Publisher channel P2: B1 -> B2 -> B3
~~~

Each channel has its own sequence, yet the streams can enqueue interleaved:

~~~text
Valid enqueue order:   A1, B1, B2, A2, A3, B3
Another enqueue order: B1, A1, A2, B2, B3, A3
~~~

Never use publisher confirm sequence numbers as **global order**: sequences belong to a single publisher channel. Publisher confirms also do not indicate whether consumers have committed an event.

When two services can modify the same `orderId`, you need a **shared sequence/version source** (such as a database version), a single writer, or per-key partitioning. "Same queue" does not resolve races across independent producers.

## 10. Connection Recovery Triggers Redelivery Even Without Calling NACK

With manual ACK:

~~~text
T0 Consumer A receives event E.
T1 A commits to database successfully.
T2 A sends ACK, but socket drops before broker receives it.
T3 Broker closes channel, requeues E because it remained unacked.
T4 Consumer B receives E with redelivered=true.
~~~

If consumer B executes the side effect a second time, business state can corrupt. Conversely, in another failure mode, A could crash **before even running the handler**; the broker still redelivers E with the flag set to true.

To prevent both loss and duplication:

- ACK after the business transaction commits.
- Maintain a transactional inbox / unique event ID or idempotent operation.
- Never ACK and drop a delivery merely because `redelivered=true`.
- Never use delivery tags as deduplication keys: tags are channel-scoped.
- Implement recovery/timeout policies and redelivery metrics.

### 10.1. Graceful Shutdown

`basicCancel(consumerTag)` does not automatically settle already-received deliveries. During shutdown:

1. Stop intake or cancel subscriptions.
2. Wait for in-flight handlers to finish within a deadline.
3. ACK those whose processing committed.
4. Any deliveries still unacked when the channel closes may return to the queue.
5. On restart, rely on inbox/idempotency to avoid double side effects.

Never enable auto-ACK merely to "clear Unacked fast": that can **lose** messages if the handler dies after the broker already considered the delivery settled.

## 11. Requeuing a Whole Batch with `multiple=true`

~~~java
channel.basicNack(
    deliveryTag,
    true,  // multiple: all unacked <= tag
    true   // requeue
);
~~~

If a consumer received A, B, C, D (consecutive tags on the same channel) without ACKing, calling this on D's tag can requeue **all four**. Other consumers may already have received E, F. Subsequent processing/commit order becomes very hard to reason about across A..F.

| Operation | Scope | Risk |
| --- | --- | --- |
| `basicNack(tag,false,true)` | One delivery | Hot requeue loop |
| `basicNack(tag,true,true)` | All unacked up to tag on channel | Requeues messages whose business work already completed without ACK |
| `basicAck(tag,true)` | All unacked up to tag | ACKs and drops unfinished work |
| `basicRecover(true)` | Channel's unacked deliveries | Causes a redelivery wave interleaving with other messages |

When processing asynchronously or per-message, use `multiple=false` unless the entire range is proven complete. A broker maintaining queue order cannot know which JVM threads are still mid-transaction.

## 12. Broker Requeue Differs from Republish and DLX/Retry Queues

### 12.1. Immediate Requeue in the Work Queue

~~~java
channel.basicNack(tag, false, true);
~~~

The broker returns the current message to the queue for redelivery. There is no default backoff; failing messages can redeliver immediately.

### 12.2. Routing Messages to a DLX

~~~java
channel.basicNack(tag, false, false);
~~~

When the queue has a DLX configured, the message can be dead-lettered to another exchange/queue. Without a DLX, the message may be dropped; clear topology and policies are needed before production.

~~~mermaid
flowchart LR
    PUB["Publisher"] --> W["Work queue"]
    W --> C["Consumer"]
    C -->|"NACK requeue=true"| W
    C -->|"NACK requeue=false"| DX["Dead-letter exchange"]
    DX --> R["Retry queue (TTL)"]
    R -->|"TTL -> dead-letter back"| W
~~~

When A (version 1) moves to a 30-second retry queue, B (version 2) still in the work queue can process right away. Thirty seconds later A returns. Thus **DLX retries do not preserve strict business event order**. Version checks or per-key pause/defer logic are required.

### 12.3. Application Republish Is a Brand-New Publication

If a consumer creates a new publish for A and ACKs the old one:

~~~text
Consume A -> basicPublish(A') -> ACK A
~~~

A' may have `redelivered=false` on its first delivery. A's publish outcome is unconfirmed unless using publisher confirms; ACKing A before confirming A' can lose the event. Republish-based retries must coordinate publisher confirms and outbox/idempotency or an appropriate durable handoff.

### 12.4. `x-death` Is Not Total Attempts

`x-death` records **dead-lettering** history (queue, reason, count, and metadata); it does not count every `basicNack(requeue=true)` and does not reflect how many times business work committed. `redelivered` is merely a boolean, not a retry counter.

## 13. Quorum Queues: Poison Messages and Version-Specific Delivery Limits

Quorum queues are durable replicated queues. They support redelivery and poison-message handling, yet **do not eliminate out-of-order commits** with competing consumers.

### 13.1. RabbitMQ 4.0–4.2

Since RabbitMQ **4.0**, quorum queues set a default `delivery-limit` of **20**. In 4.2 and earlier, the limit counted deliveries requeued via `basic.nack` under the semantics of those releases.

### 13.2. RabbitMQ 4.3 and Later

RabbitMQ **4.3** changed the accounting, separating:

| Counter/Header | Meaning |
| --- | --- |
| `x-acquired-count` | Times the message was assigned to a consumer by the broker; does not prove callback saw it |
| `x-delivery-count` | Delivery attempts considered failed per broker criteria |
| `delivery-limit` | Limit based on `delivery-count` in 4.3+ |

Key cases in RabbitMQ 4.3+:

| Operation | Increments acquired-count? | Increments delivery-count? |
| --- | :---: | :---: |
| AMQP 0-9-1 `basic.nack` | Yes | **No** |
| AMQP 0-9-1 `basic.reject` | Yes | **Yes** |
| Client crash/connection loss | Yes | **Yes** |
| Certain returns due to partitions/timeouts per broker semantics | Yes | No |

**Consequence:** If an app repeatedly calls `basicNack(tag,false,true)` relying solely on quorum `delivery-limit` to stop a poison loop, on RabbitMQ 4.3+ the message can **requeue forever** without hitting that limit. To make the broker count a failed delivery, consider `basicReject` per version semantics, or use application retry budgets, delayed retries, and a DLQ.

### 13.3. Never Use Counters as Business Versions

`x-delivery-count=0` does not mean the event is being processed for the first time system-wide. A publisher can re-emit a logical event as a new message; each message has independent broker counters. Use event IDs/inbox for deduplication and `aggregateVersion` for business ordering.

### 13.4. Quorum Queue Built-In Delayed Retry in 4.3+

RabbitMQ 4.3 includes built-in **delayed retry** configured via policy/queue arguments, e.g.:

~~~ini
# Policy-level configuration example, NOT rabbitmq.conf.
# delayed-retry-type = all
# delayed-retry-min  = 1000
# delayed-retry-max  = 30000
~~~

Delay formula per documentation:

\[
\text{delay} = \min(\text{min-delay}\times\text{delivery-count}, \text{max-delay})
\]

However, **`basic.nack` does not increment `delivery-count` in 4.3+**, so when choosing `delayed-retry-type=all/returned`, check how the broker computes actual delay; do not assume every NACK increases backoff per the formula.

Delayed retry helps prevent hot loops yet **does not ensure B waits for A**. It only governs when a message becomes ready for redelivery.

## 14. How Does Message Priority Interact with Requeue?

The **Ordering and Priorities** chapter must distinguish **business version** from **message priority**. Priority is a scheduling preference, **not causal ordering**.

### 14.1. Classic Priority Queue

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-max-priority", 4);
channel.queueDeclare(
    "lab.orders.priority",
    true, false, false, args
);
~~~

Requires `java.util.Map` and `java.util.HashMap` imports. The publisher can set:

~~~java
AMQP.BasicProperties props =
    new AMQP.BasicProperties.Builder()
        .priority(3)
        .deliveryMode(2)
        .build();
~~~

On classic queues, `x-max-priority` can only be set at queue declaration time and cannot be arbitrarily changed via policy on existing queues. RabbitMQ recommends **few levels (around 2–4)** since many levels consume CPU/RAM. Without priority support declared, normal classic queues do not perform priority scheduling. Messages without a priority are treated as level 0.

### 14.2. Quorum Priority in 4.3+

RabbitMQ **4.3+** supports **strict message priority** for quorum queues across **32 levels 0–31**, without needing `x-max-priority` (which is classic-only and ignored on quorum). Messages lacking a priority field are treated as level **4** on quorum queues, unlike classic's default 0. Prior to 4.3, quorum priority behavior used two proportional buckets (normal/high), **not strict 32-level priority**.

One notable exception per the RabbitMQ priority guide: **messages returned to a quorum queue via reject/nack/modify enter a returns queue in return order, not keeping their original priority scheduling**. Therefore strict priority cannot be relied upon to assert immutable redelivery order.

### 14.3. Priority Does Not "Preempt" Prefetched Deliveries

If a consumer already holds 10 low-priority messages unacked due to `prefetch=10`, a newly arrived high-priority message must still wait for consumer credit. The priority scheduler cannot revoke already-issued deliveries.

### 14.4. Do Not Use Priority to Force Version 1 Before Version 2

Setting `priority=9` on `OrderCreated(version=1)` and `priority=1` on `OrderPaid(version=2)` provides no absolute guarantee: prefetch, requeues, competing consumers, and retries can still cause B to commit before A. When dependency is a business invariant, use a version gate or per-key ordered processing.

## 15. Single Active Consumer (SAC) and Its Limits

RabbitMQ supports Single Active Consumer: a queue can have multiple registered consumers, yet **only one consumer receives deliveries at a time**; when the active consumer disappears, the broker promotes a standby consumer.

~~~java
Map<String, Object> args = Map.of(
    "x-single-active-consumer", true
);
channel.queueDeclare(
    "orders.strict",
    true, false, false, args
);
~~~

`x-single-active-consumer` is set at queue declaration. If a queue already exists with different arguments, redeclaring can trigger `PRECONDITION_FAILED`; plan a migration instead of deleting a queue with backlog.

### 15.1. Configuration to Reduce Reordering

- One active consumer on the queue.
- `prefetch=1` when serial processing is genuinely required.
- Synchronous business handler: commit then ACK, never offload asynchronously and return early.
- Avoid message priorities if pure FIFO is needed.
- Define requeue policies carefully to avoid loops or unexpected back-and-forth behavior.
- For quorum queues, inspect version-specific delivery limits and delayed retry; do not rely on them as absolute business ordering.

SAC reduces **competing consumer reordering**, yet does not solve multiple publisher channels, producer duplicates, retries through separate queues, or async in-app processing.

### 15.2. For High Volume: Partition by Entity Key

If one SAC queue limits throughput, shard by `orderId` into N queues, each with SAC/`prefetch=1`, ensuring **every event for the same order** always lands in the same partition. Consumers run concurrently across partitions and sequentially within each partition.

RabbitMQ has an `x-modulus-hash` exchange (built-in in 4.4 / plugin in earlier contexts) supporting key-based distribution; otherwise, publishers can compute a stable hash partition and route to fixed queues. Pay extra attention when scaling partition count: moving keys across partitions can break per-key ordering during migration.

## 16. Designing Retries Compatible with Ordering Requirements

| Failure Policy | Impact on Ordering | When to Use |
| --- | --- | --- |
| Immediate NACK `requeue=true` | Message can redeliver fast and interleave; poison loop risk | Ultra-short transient errors, bounded, measured |
| DLX to retry queue with TTL | B/C can advance past A while A waits | Systems accepting eventual order |
| Quorum delayed retry 4.3+ | Reduces hot retry churn, does not enforce per-key commit order | Managed quorum retry workloads |
| Hold A pending in worker and retry with delay | Can hold B of same key, yet consumes slots and needs timeouts | Per-key serial executor with bounded queues |
| Isolate failed event to parking-lot/DLQ | Lets main queue progress; key may miss a predecessor | Eventual consistency and reconciliation |
| Version-check + defer | B does not apply until A arrives/commits | When ordering is a business invariant |
| Partition by entity + SAC | Maintains serial handling per partition | High throughput across many keys, per-key order |
| Streams/super streams + offsets | Re-read/replay by log/partition | Systems needing history and intentional replay |

**No single choice fits all requirements.** For payments/ledgers, correctness outweighs keeping throughput high by running arbitrary later events first. For independent notifications, processing B before A may be acceptable if the UI handles newer versions cleanly.

## 17. Java Client Lab: Reproducing B Processed Before A

The lab uses two consumers on **two separate connections**, `prefetch=1`, and one durable queue with a **random name**. Goal: construct an easily observable execution schedule:

1. Publisher sends A then B and waits for publisher confirms.
2. Consumer A registers first, receives A, and **pauses**.
3. Consumer B registers afterward, receives B, simulates business commit, and ACKs.
4. Consumer A NACKs A only after learning B ACKed.
5. Broker redelivers A; the receiving consumer ACKs.
6. Verify B completed before A, even though publish order was A→B.

**This is an intentional experiment**, not a production template. It does not write to a real database; the `SIMULATED_COMMIT` line represents the business commit point in a real application.

### 17.1. Self-Contained Java Code

Requires Java 11+, `com.rabbitmq:amqp-client`, a lab RabbitMQ on `localhost:5672`, and user/password via `RABBITMQ_USER`/`RABBITMQ_PASSWORD`:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class RequeueObservedOrderLab {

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

        // Unique name per run to avoid colliding with real data queues.
        String queue = "lab.requeue.order."
            + UUID.randomUUID().toString().replace("-", "");

        CountDownLatch aReceived = new CountDownLatch(1);
        CountDownLatch bCommitted = new CountDownLatch(1);
        CountDownLatch aCommitted = new CountDownLatch(1);
        AtomicBoolean firstA = new AtomicBoolean(true);

        try (Connection publisherConn =
                 factory.newConnection("order-publisher");
             Connection connA =
                 factory.newConnection("order-consumer-a");
             Connection connB =
                 factory.newConnection("order-consumer-b");
             Channel publisher = publisherConn.createChannel();
             Channel consumerA = connA.createChannel();
             Channel consumerB = connB.createChannel()) {

            publisher.queueDeclare(
                queue, true, false, false, null);
            publisher.confirmSelect();

            publish(publisher, queue, "A");
            publish(publisher, queue, "B");
            publisher.waitForConfirmsOrDie(5_000L);

            // Two competing consumers with prefetch=1.
            consumerA.basicQos(1);
            consumerB.basicQos(1);

            String consumerTagA = consumerA.basicConsume(
                queue,
                false, // manual ACK
                (tag, delivery) -> {
                    String id = body(delivery.getBody());
                    long dTag = delivery.getEnvelope()
                        .getDeliveryTag();
                    boolean redelivered = delivery.getEnvelope()
                        .isRedeliver();

                    System.out.println(
                        "A receives=" + id
                        + " redelivered=" + redelivered);

                    if ("A".equals(id)
                            && firstA.compareAndSet(true, false)) {
                        aReceived.countDown();

                        try {
                            // B must finish before A is NACKed.
                            if (!bCommitted.await(
                                    10, TimeUnit.SECONDS)) {
                                System.err.println(
                                    "B was not completed in time");
                            }
                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                        }

                        consumerA.basicNack(dTag, false, true);
                        System.out.println(
                            "A was requeued after B commit");
                        return;
                    }

                    // Lab: simulate commit via log output.
                    System.out.println(
                        "SIMULATED_COMMIT " + id + " on A");
                    consumerA.basicAck(dTag, false);
                    if ("A".equals(id)) {
                        aCommitted.countDown();
                    } else if ("B".equals(id)) {
                        bCommitted.countDown();
                    }
                },
                tag -> System.err.println(
                    "Consumer A cancelled: " + tag)
            );

            // Register B only after A has actually received A.
            if (!aReceived.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Consumer A did not receive the first message");
            }

            String consumerTagB = consumerB.basicConsume(
                queue,
                false,
                (tag, delivery) -> {
                    String id = body(delivery.getBody());
                    long dTag = delivery.getEnvelope()
                        .getDeliveryTag();
                    boolean redelivered = delivery.getEnvelope()
                        .isRedeliver();

                    System.out.println(
                        "B receives=" + id
                        + " redelivered=" + redelivered);

                    System.out.println(
                        "SIMULATED_COMMIT " + id + " on B");
                    consumerB.basicAck(dTag, false);

                    if ("B".equals(id)) {
                        bCommitted.countDown();
                    } else if ("A".equals(id)) {
                        aCommitted.countDown();
                    }
                },
                tag -> System.err.println(
                    "Consumer B cancelled: " + tag)
            );

            if (!bCommitted.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "B did not finish");
            }
            if (!aCommitted.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "A was not redelivered and settled");
            }

            consumerA.basicCancel(consumerTagA);
            consumerB.basicCancel(consumerTagB);

            // Delete only the unique lab queue upon success.
            publisher.queueDelete(queue);
            System.out.println(
                "PASS: B committed before redelivered A");
        }
    }

    private static void publish(
            Channel channel, String queue, String id)
            throws Exception {

        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId("event-" + id)
                .deliveryMode(2)
                .contentType("text/plain")
                .build();

        channel.basicPublish(
            "", queue, true, props,
            id.getBytes(StandardCharsets.UTF_8)
        );
    }

    private static String body(byte[] bytes) {
        return new String(bytes, StandardCharsets.UTF_8);
    }
}
~~~

### 17.2. Why Is This Lab More Reliable Than Arbitrary `Thread.sleep`?

- The publisher already received confirms before consumers register: A and B are enqueued.
- A registers **first**, has `prefetch=1`, and its callback holds A unacked.
- The main thread waits on `aReceived` before registering B, ensuring B gets B.
- B ACKs and counts down `bCommitted`; A NACKs only after that latch releases.
- A's redelivery may go to A or B; both callbacks handle that case.
- The test asserts **B commits before A commits**, rather than predicting which consumer receives redelivered A.

### 17.3. Expected Log Output

~~~text
A receives=A redelivered=false
B receives=B redelivered=false
SIMULATED_COMMIT B on B
A was requeued after B commit
A receives=A redelivered=true
SIMULATED_COMMIT A on A
PASS: B committed before redelivered A
~~~

The redelivered A line might be received by consumer B instead of A. Log consumer name, event ID, and redelivered flag. If a timeout or environment error occurs, the program intentionally leaves the queue intact for inspection; `lab.requeue.order.*` names are unique per run.

### 17.4. Lab Limitations

- "COMMIT" is just a log line; production requires DB transactions/unique inbox.
- No DLX/bounded retry exists in the program. It NACKs A **once** via `AtomicBoolean`; it does not intentionally create a hot loop.
- Durable queue + persistent messages ease post-restart inspection, yet the lab does not test real broker fault tolerance.
- Never run against production brokers or vhosts with live data; delete only the unique queue the program created after both messages are ACKed.
- Exceptions after publish before confirm can yield UNKNOWN; this program confirms at batch end and stops if unconfirmed.
- Callback invocation and scheduling depend on the client executor/broker; timeouts prevent hanging forever. On failure, inspect logs and queues rather than asserting a single deterministic order.

## 18. Java Client: Making Business Processing Idempotent

The logging lab does not protect against duplicates. In a real consumer:

~~~java
long tag = delivery.getEnvelope().getDeliveryTag();
String eventId = delivery.getProperties().getMessageId();

try {
    // Another service uses a DB transaction with a unique inbox key:
    // INSERT processed_events(consumer, eventId)
    // + business UPDATE in the same transaction.
    processService.applyOnce("billing", eventId, delivery.getBody());
    channel.basicAck(tag, false);
} catch (BusinessVersionGapException gap) {
    // Event arrived early relative to its predecessor.
    // Queue MUST have a valid DLX/parking-lot to avoid dropping.
    channel.basicNack(tag, false, false);
} catch (TemporaryStorageException transientError) {
    // Bounded retry/backoff, never infinite NACK(true).
    retryCoordinator.schedule(eventId, transientError);
    channel.basicNack(tag, false, false);
}
~~~

This is a **skeleton inside a configured callback**: `processService`, `retryCoordinator`, and the exception types must be implemented by the application. For transient errors, **never** schedule solely into an in-memory queue and NACK the original; use a durable retry handoff (DLX or outbox with publisher confirms) to prevent data loss.

### 18.1. When A Lacks a Predecessor, Why Not ACK Immediately?

If A needs business state that does not exist yet and we ACK and drop it, the system loses work. If we immediately NACK `requeue=true`, it can spin in a hot loop. Choose **bounded defer/retry** or a state machine that persists the unready event and ACKs once durably stored per contract.

### 18.2. An ACK Exception Must Not Automatically Be "Fixed" by NACKing the Same Tag

If the DB committed and the app calls ACK just as the network drops, the broker may or may not have received the ACK. Never catch `IOException` on ACK and NACK the same delivery on a channel that may no longer be valid. Let recovery/redelivery and idempotency handle it; committed state in the database is the source of truth.

## 19. Spring AMQP: Configuring SAC, Prefetch, and Manual ACK

With Spring Boot and `spring-boot-starter-amqp`, a queue can enable SAC when declared:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderedQueueConfiguration {

    @Bean
    Queue orderedOrdersQueue() {
        return QueueBuilder.durable("lab.orders.strict")
            .withArgument("x-single-active-consumer", true)
            .build();
    }
}
~~~

Spring Boot listener container configuration:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: lab-password-change
    listener:
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
        acknowledge-mode: manual
~~~

These settings and password are **for lab use only**. Production uses a secret manager/environment variables, TLS where needed, and least-privilege permissions per vhost.

### 19.1. Listener Checking Event Version

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class OrderedOrdersListener {

    private final VersionedOrderProcessor processor;

    public OrderedOrdersListener(
            VersionedOrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        queues = "lab.orders.strict",
        concurrency = "1",
        ackMode = "MANUAL"
    )
    public void handle(Message message, Channel channel)
            throws IOException {

        MessageProperties props =
            message.getMessageProperties();
        long tag = props.getDeliveryTag();
        String eventId = props.getMessageId();
        boolean redelivered =
            Boolean.TRUE.equals(props.isRedelivered());

        System.out.println(
            "eventId=" + eventId
            + " redelivered=" + redelivered);

        try {
            // Processor runs DB transaction: version guard,
            // unique inbox, and atomic business update.
            processor.applyOrVerify(message.getBody(), eventId);
        } catch (OutOfSequenceException gap) {
            // Queue MUST have a valid DLX/parking-lot;
            // otherwise requeue=false may drop the message.
            channel.basicNack(tag, false, false);
            return;
        } catch (InvalidEventException bad) {
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK after processor has committed.
        channel.basicAck(tag, false);
    }
}
~~~

This is an **integration template**, not a standalone compilable class: `VersionedOrderProcessor`, `OutOfSequenceException`, and `InvalidEventException` are business components you must define. For transient DB errors outside these catches, let the container/error handler resolve them per the configured ACK mode, or catch and NACK per policy; in manual mode ensure **every delivery is eventually settled**.

### 19.2. Prepare a DLX Before Using `requeue=false`

The listener above uses `basicNack(..., false)` to route unready-version events to a **parking-lot/DLQ** when configured. If the queue has no DLX, messages can be dropped. In production:

- Create a **durable** DLX/destination queue and matching routing key.
- Monitor message backlog and age in the parking-lot queue.
- Define replay conditions once the predecessor has committed.
- Keep event ID/version intact during replay and preserve idempotency.
- Distinguish poison events from temporarily out-of-order events.
- Prevent retry queues from looping back to the main route too quickly and causing a hot loop.

### 19.3. Spring AUTO Differs from AMQP `autoAck`

Spring's `AcknowledgeMode.AUTO` normally ACKs when the listener method returns cleanly; AMQP `autoAck=true` treats the delivery as settled before the handler confirms. If the listener dispatches asynchronously to another thread and returns immediately, Spring AUTO can ACK too early unless a framework-supported async reply/ack mechanism is used.

### 19.4. Spring Default Requeue Policy

Spring listener containers default to `defaultRequeueRejected=true`. An exception from a listener can cause infinite requeuing if the failure persists. You can set `defaultRequeueRejected=false` or throw `AmqpRejectAndDontRequeueException` to route via DLX once topology is ready. `ImmediateRequeueAmqpException` requests requeue per framework semantics.

Only change the policy after verifying DLX/bounded retries: **`false` without a DLX can drop messages**. For ordering requirements, every retry has an observable impact on the sequence.

## 20. Version Gate: Preserving Business Order Even When Deliveries Arrive Out of Order

When messages belong to the same entity with sequential versions:

~~~text
OrderCreated:   orderId=O-1001, version=1
OrderPaid:      orderId=O-1001, version=2
OrderShipped:   orderId=O-1001, version=3
~~~

A consumer can compare `event.version` with `currentVersion` in the database:

| Condition | Conditional Meaning | Action |
| --- | --- | --- |
| `eventVersion = currentVersion + 1` | Valid next event | Apply in transaction, increment version |
| `eventVersion ≤ currentVersion` | Possible duplicate/stale | Verify event ID/inbox, skip per business rules |
| `eventVersion > currentVersion + 1` | Missing predecessor or out-of-order arrival | Defer/retry/parking-lot, **do not apply early** |
| No current state | Possible bootstrap/create event | Apply initialization rules, do not guess |

### 20.1. Suggested Schema

~~~sql
CREATE TABLE order_projection (
    order_id      VARCHAR(100) PRIMARY KEY,
    version       BIGINT NOT NULL,
    status        VARCHAR(40) NOT NULL
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

### 20.2. Transaction Logic (Pseudocode)

~~~text
BEGIN TRANSACTION
  CHECK eventId against processed_events (unique constraint)
  LOCK order_projection(orderId) FOR UPDATE

  IF event.version = current.version + 1:
      APPLY transition
      SET order_projection.version = event.version
      INSERT processed_events
      COMMIT
      ACK RabbitMQ

  ELSE IF eventId already committed:
      COMMIT/ROLLBACK read-only check
      ACK duplicate

  ELSE IF event.version > current.version + 1:
      ROLLBACK
      DEFER durably / route retry with backoff

  ELSE:
      ROLLBACK
      INVESTIGATE stale conflicting event
~~~

This is a conceptual model, not a runnable SQL script. Unique constraints and transaction isolation must protect against two consumers updating the same order concurrently. The `version+1` rule holds only if the producer guarantees **no skipped versions** for this subscriber; if the event stream is filtered, a subscriber-specific sequence contract is required.

### 20.3. Why Is a Business Version Better Than Delivery Order?

An event version 2 arriving before version 1 can be **temporarily refused** without corrupting state. It shifts responsibility from "hoping RabbitMQ never reorders deliveries" to a **verifiable database invariant**, resilient under producer retries, failovers, and multiple consumers.

## 21. Transactional Outbox and Inbox Under Publisher/Consumer Retries

Publisher confirms do not prevent a publisher from **republishing the same logical event** after a timeout. One event can exist as two independent broker messages, both with `redelivered=false` on first delivery.

~~~mermaid
sequenceDiagram
    participant P as Outbox dispatcher
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Inbox + business DB
    P->>Q: publish(evt-42), attempt=1
    Q-->>P: confirm ACK lost
    Q-->>C: delivery 1, redelivered=false
    C->>DB: COMMIT evt-42
    C->>Q: ACK
    P->>Q: retry publish(evt-42), attempt=2
    Q-->>C: delivery 2, redelivered=false
    C->>DB: Inbox detects duplicate evt-42
    C->>Q: ACK, no duplicate side effect
~~~

When events A/B also have version relationships, **idempotency and version ordering are two independent conditions**:

- **Idempotency**: an already-committed event ID does not repeat side effects.
- **Ordering**: an event missing its predecessor/version is not applied prematurely.

Transactional outbox prevents losing events between DB commit and broker publish; transactional inbox prevents duplicate processing after consumer redeliveries or producer republishes. Neither enforces business state order if the application omits version checks.

### 21.1. Scoping Data Locks Properly

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Audit and Billing can both legitimately receive `evt-42` from two queues; deduplicate per **consumer scope**, never using a global flag that causes other services to skip events.

### 21.2. External API Side Effects

If a consumer calls a payment gateway, sends an email, or writes to object storage, a unique inbox in the DB **does not atomically encompass** external side effects. You need API idempotency keys, operation statuses (`PENDING`/`SUCCEEDED`), reconciliation, and outbox/workers to recover after crashes.

## 22. Partitioning by Business Key for Both Parallelism and Order

A single queue + SAC/`prefetch=1` is easy to reason about, yet limits throughput when there are millions of independent `orderId`s. One solution is splitting across `N` queues:

~~~text
partition = stableHash(orderId) % N

orderId O-1001 -> orders.p3
orderId O-1002 -> orders.p7
orderId O-1003 -> orders.p3
~~~

Each queue/partition has a sequentially processing consumer (or SAC) and a version guard. Different orders run in parallel, while all events for **one `orderId`** always enter the same partition.

~~~mermaid
flowchart TB
    P["Publishers with stable orderId"] --> H["Hash / partition router"]
    H --> Q0["orders.p0<br/>SAC / prefetch=1"]
    H --> Q1["orders.p1<br/>SAC / prefetch=1"]
    H --> Q2["orders.p2<br/>SAC / prefetch=1"]
    Q0 --> C0["Serial worker 0"]
    Q1 --> C1["Serial worker 1"]
    Q2 --> C2["Serial worker 2"]
    C0 --> DB["Version-checked DB"]
    C1 --> DB
    C2 --> DB
~~~

### 22.1. Non-Negotiable Conditions

- Hash algorithm, encoding, and partition count must be **consistent** across producer instances.
- When increasing `N`, an entity may change partitions; migration/drain fencing is required to prevent two partitions from processing one key concurrently.
- If multiple publishers emit for one entity without sequence coordination, partitioning merely routes them to one queue—it **does not conjure original business order out of thin air**.
- If message A on a partition is requeued, B on the same partition may still be delivered depending on consumer mode/retries. Version gates remain the final defense.
- Over-partitioning adds substantial queue, connection/channel, and quorum replication overhead.
- When log/offset replay is required, evaluate RabbitMQ streams/super streams.

### 22.2. When to Use `x-modulus-hash`

RabbitMQ offers the `x-modulus-hash` exchange for routing-key-based distribution. Verify it is enabled and check operational policies before use; never assume every broker provides it. Without it, publishers can route to specific partition queues using a stable hash function and fixed topology.

## 23. Ordering and Message Priorities: When to Split Queues

A priority queue distinguishes urgent tasks, yet priority should not model causal dependencies.

| Design | Advantage | Pitfall with Requeue/Order |
| --- | --- | --- |
| One classic priority queue | Fewer queues, multiple priority levels | CPU/RAM overhead, affected by prefetch and requeue |
| One quorum priority queue 4.3+ | Strict priorities 0–31, replication | Low-priority starvation risk, returns exception |
| Multiple queues `high/medium/low` | Separate monitoring and worker capacity budgets | No global FIFO across queues |
| Non-priority SAC queue | Serial consumer and easy to reason about | Head-of-line blocking, limited throughput |
| Partition by entity key | Parallelism across entities, per-key order | Harder migration/resizing, needs version gate |

Example of splitting into three queues:

~~~text
orders.commands.urgent
orders.commands.normal
orders.commands.bulk
~~~

You can allocate dedicated worker budgets/capacity. However, an event in `urgent` has **no automatic business ordering** relative to an event in `normal` for the same order. Avoid scattering versions of a single aggregate across independent queues if business logic requires serial progression.

### 23.1. Priority Does Not Preempt Already-Issued Deliveries

In both classic and quorum queues, high consumer prefetch can deliver many low-priority messages before a high-priority message is published. The broker cannot reclaim those unacked deliveries to prioritize the new message. Tune prefetch appropriately for target latency and throughput.

## 24. Observability: Measure Both Broker Redelivery and Business Order

| Suggested Metric | Meaning | What to Investigate When Rising |
| --- | --- | --- |
| `consumer_redelivered_total` | Deliveries with `redelivered=true` | Crashes, NACK/requeue, shutdowns |
| `consumer_nack_requeue_total` | NACKs requesting requeue | Hot loops, downstream instability |
| `consumer_nack_dlq_total` | NACKs without requeue | Poison messages, retry policies |
| `consumer_business_gap_total` | `event.version` exceeds `expectedVersion` | Out-of-order arrivals, missing predecessors |
| `consumer_stale_event_total` | Events older than current version | Duplicates, backfills, reordering |
| `consumer_inbox_conflict_total` | Logical event already processed earlier | Publisher retries, redeliveries |
| `consumer_commit_latency_seconds` | Handler/database latency | Slow processing, lock races |
| `queue_ready` | Undelivered messages | Backlogs, head-of-line blocking |
| `queue_unacked` | Delivered messages awaiting ACK | Prefetch/concurrency and stuck handlers |
| `quorum_delivery_limit_total` | Messages exceeding policy limit if instrumented | Poison messages |
| `retry_queue_oldest_age_seconds` | Events waiting too long in retry | Persistent version gaps |
| `publisher_confirm_timeout_total` | Publisher lost/timed out confirm | Potential duplicate republishes |

These are **suggested metric names**, not claims that RabbitMQ exports all of them built in. Use appropriate exporters, structured logs, tracing, and application metrics.

### 24.1. What Should Structured Logs Contain?

~~~text
service=billing
queue=orders.events
consumerTag=amq.ctag-X
deliveryTag=84
redelivered=true
eventId=evt-42
orderId=O-1001
aggregateVersion=1
currentVersion=0
attemptSource=broker-requeue
decision=APPLIED
ackOutcome=SENT
~~~

`consumerTag`/`deliveryTag` are for runtime debugging only—**never** for business deduplication. Do not dump full payloads, PII, or tokens into bulk logs. On quorum queues, if `x-acquired-count`/`x-delivery-count` are present, log them as broker-side signals rather than DB commit counts.

### 24.2. Management UI/CLI

With the RabbitMQ Management Plugin at `http://localhost:15672`:

1. Open **Queues and Streams**; check queue type, `Ready`, `Unacked`, and consumer count.
2. Inspect delivery/redelivery/ack rates and whether multiple consumers share the queue.
3. Review queue arguments `x-single-active-consumer`, `x-max-priority` (classic), and `x-queue-type`/delivery-limit (quorum).
4. Inspect DLX/retry queues, TTL, and effective policies.
5. Search for event IDs in publisher/consumer application logs rather than relying solely on UI timestamps.
6. Cross-check priority values, prefetch, application concurrency, and version-gap metrics.

CLI on Docker Compose service `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues name consumers messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_consumers
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
~~~

Select the right vhost, permissions, and RabbitMQ version. Some field options vary across versions; run `rabbitmqctl ... --help` if needed.

## 25. Lab A: Requeue with a Single Consumer

Goal: observe `redelivered=true` and inspect how a message returns to the queue.

1. Create a **fresh lab queue** with no priority and no consumers.
2. Publish A, B, C on **one channel** and await publisher confirms.
3. Register **one consumer** with `basicQos(1)` and manual ACK.
4. On receiving A the first time, NACK `requeue=true` **once**.
5. Thereafter, ACK every delivery.
6. Log event ID, delivery tag, `redelivered`, receive order, and ACK.
7. Verify how many times A was delivered without asserting every version/scheduler returns A to the exact same position.
8. Clean up the lab queue once verified empty.

Example trace table:

| Turn | Event | Redelivered | Action |
| ---: | --- | --- | --- |
| 1 | A | `false` | NACK/requeue |
| 2 | A (may return early) | `true` | ACK |
| 3 | B | `false` | ACK |
| 4 | C | `false` | ACK |

This is a **typical schedule with one consumer and `prefetch=1`**, not a fixed-position contract after every requeue.

## 26. Lab B: Competing Consumers Invert Commit Order

Use `RequeueObservedOrderLab` from Section 17:

1. Start local RabbitMQ with a lab account.
2. Compile/run the Java Client lab.
3. Observe the publisher confirming A/B before consumers subscribe.
4. Consumer A receives A and waits; consumer B receives B and ACKs.
5. After B ACKs, A is NACKed/requeued.
6. Observe A redelivered with `redelivered=true` and ACKed.
7. Verify **B COMMITTED before A COMMITTED**, regardless of which consumer received the redelivery.
8. If the test times out, inspect the randomly named lab queue before cleaning up.

### 26.1. Recording Results

| Observation | Value |
| --- | --- |
| A enqueued before B | Yes, on one publisher channel |
| Did Consumer A receive A first? | … |
| When did Consumer B commit B? | … |
| When did Consumer A NACK A? | … |
| Who received A's redelivery? | … |
| `redelivered` flag on redelivery | … |
| Business commit order | … |

Never run fault injection on live business queues. The lab deletes **only the independent queue it created** once both messages are ACKed; never purge/delete production queues for testing.

## 27. Lab C: Comparing SAC and Prefetch

On an isolated lab queue:

1. Run two competing consumers, `prefetch=5`, intentionally slow handler A, fast handler B. Observe commit order.
2. Switch to one active consumer/SAC with `prefetch=1` and a synchronous handler. Observe sequential processing without errors.
3. NACK A once; observe redelivery and head-of-line impact.
4. Publish concurrently on two channels. Compare enqueue order and business versions; do not assume global order.
5. In Spring, explicitly set `concurrency: 1` and `prefetch: 1`, avoiding hidden async offloads.
6. If testing quorum queues, record the RabbitMQ version and delivery-limit policy.

Takeaway: SAC/`prefetch=1` **reduces sources of reordering**, yet version validation remains valuable across failover, duplicates, and multi-source publishing.

### 27.1. Lab D: Business Versioning and Missing Predecessors

1. Create a projection for `orderId=O-1001` with `currentVersion=0`.
2. Deliver B(version=2) to the handler before A(version=1).
3. The handler detects the gap and **does not apply B**, routing B to a durable parking-lot.
4. After A is processed, retry B.
5. Verify the DB advances from version 0 → 1 → 2, never committing version 2 before 1.
6. Republish A with the same `eventId`; the inbox blocks duplicates without decrementing version.
7. Monitor parking-lot queue and retention so B is not stranded indefinitely.

If the event workflow is a filtered subset of a larger event log, replace the `version+1` rule with a **corresponding sequence contract**; never assume every subscriber receives every event version.

## 28. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Check / Resolution |
| --- | --- | --- |
| B commits before A even though publisher sent A then B | Competing consumers / prefetch / slow A | Measure commit timestamps, ACKs, concurrency |
| A `redelivered=true` yet A is absent in DB | Previous delivery never committed | Process via inbox/version, do not skip |
| A `redelivered=false` yet already processed | Publisher retry created a new publication | Deduplicate by event ID |
| Poison message requeuing continuously | Infinite NACK `requeue=true` | Bounded retry, backoff, DLQ |
| One consumer sees B before A | Another consumer took/requeued A, priority, or multi-publisher | Queue consumers, publisher channels, redelivery |
| Spring listener infinitely requeues exceptions | `defaultRequeueRejected=true` | Check error handler, DLX, retry policy |
| `prefetch=1` yet commits still invert | Multiple active consumers / async handler | SAC, serial executor, transactions |
| SAC enabled yet B applies before A | A went to retry queue, multiple publisher channels, or business gap | Version gate, replay/retry design |
| Quorum 4.3 NACKs repeatedly without entering DLQ | `basic.nack` does not increment `delivery-count` | Application budget/delayed retry, or `basicReject` where appropriate |
| Event has `x-death` yet `redelivered=false` | DLX/republished to a new queue | Distinguish broker requeue from republish |
| High-priority message arrives late and waits | Low-priority messages already prefetched | Lower prefetch, split queues if needed |
| Classic priority queue with many levels spikes RAM/CPU | `x-max-priority` set too high | Reduce levels on a new queue, plan migration |
| Quorum strict priority starves low priority | Continuous high-priority stream | Split queues/worker budgets |
| ACK unknown delivery tag | ACKing on wrong channel or double ACK | ACK on right channel with right tag |
| Queue `PRECONDITION_FAILED` after adding SAC/priority | Redeclared arguments differ from existing queue | Plan migration, never delete backlog |

### 28.1. Investigation Runbook

1. Pinpoint a specific `eventId`/`aggregateId` and business version.
2. Locate publish attempts, publisher channel, and confirms.
3. Identify enqueue queue, exchange/bindings, and priority.
4. Check consumers, prefetch, SAC/concurrency, and whether handlers are async or sync.
5. Correlate delivery timestamps, delivery tags, `redelivered` flag, and ACK/NACKs.
6. Check DLX, retry delays, `x-death`, and quorum delivery counters.
7. Compare business DB versions/transactions with inbox records.
8. Fix the root cause, then replay using a stable event ID with idempotency.

## 29. Common Misconceptions

| Misconception | Explanation |
| --- | --- |
| "RabbitMQ FIFO means every consumer commits in publish order." | Queue FIFO does not equal business completion order |
| "Requeue always pushes to the back of the queue." | RabbitMQ tries to preserve original position / near head depending on concurrency |
| "Requeue always delivers the old message before any new ones." | Not guaranteed with multiple consumers, prefetch, and priorities |
| "`prefetch=1` guarantees system-wide order." | Only caps unacked per consumer; competing consumers still race |
| "NACK true waits a few seconds automatically." | No default backoff exists |
| "`redelivered=true` means the handler ran." | It might not have even reached the app previously |
| "`redelivered=false` means the event was never processed." | The publisher may have republished the same event |
| "Publisher confirms guarantee consumer order." | Confirms cover publish responsibility only |
| "DLX retry preserves business event position." | The event leaves the queue; B/C can advance first |
| "SAC eliminates all races." | Does not eliminate multiple publishers, duplicates, or business-version gaps |
| "Priority guarantees lower versions commit first." | Priority is scheduling, not an invariant |
| "Quorum `delivery-limit` always increments on `basic.nack`." | False since RabbitMQ 4.3 |
| "`x-death` is total consumer processing attempts." | It is dead-lettering history only |
| "Log timestamps alone prove RabbitMQ reordered the queue." | Clock drift, async logging, and thread concurrency |
| "Version ≤ currentVersion is always a duplicate." | Must check event ID and state-transition contracts |
| "ACKing right after submitting an async task is enough." | Can ACK before the task actually commits |
| "Requeuing a batch preserves commit order of the batch." | Multiple consumers can process on independent schedules |

## 30. Design and Testing Checklist

- [ ] Document publish/enqueue/delivery/commit order distinctions in system specs.
- [ ] All important business events have stable `eventId` and `aggregateId`.
- [ ] Where causal ordering is required, `aggregateVersion`/sequence is explicitly defined.
- [ ] Audited whether publishers use multiple channels/instances for the same entity.
- [ ] Never use delivery tag/consumer tag/`redelivered` flag as business keys.
- [ ] Manual ACK occurs only after DB commit/idempotent processing.
- [ ] Unique inbox constraint and retention cover the duplicate/replay window.
- [ ] Prefetch/concurrency tuned intentionally to ordering SLOs.
- [ ] Use SAC or per-key partitions when serial processing is needed.
- [ ] If using async handlers, enforce a serial executor/ACK coordination and clear lifecycle.
- [ ] Gap handling in place so versions are never applied prematurely.
- [ ] Bounded retry/backoff, parking-lot/DLQ, and reconciliation implemented.
- [ ] Never infinitely NACK `requeue=true` on poison messages.
- [ ] On quorum queues, verify delivery count semantics for the deployed RabbitMQ version.
- [ ] Account for RabbitMQ 4.3+ where `basic.nack` does not increment `delivery-count`.
- [ ] When using priorities, distinguish classic `x-max-priority` from quorum 4.3+ strict priorities.
- [ ] Do not expect priority to preempt already-prefetched deliveries.
- [ ] Monitor Ready/Unacked, redeliveries, NACKs, DLQ, version gaps, and inbox conflicts.
- [ ] Never run demos on production queues/virtual hosts.
- [ ] Lab-tested competing consumers, requeues, channel crashes, and late ACKs.
- [ ] Tested publisher retries, duplicate logical events, and out-of-order business versions.
- [ ] Migration/partition-resize plan prevents processing one aggregate in two places simultaneously.
- [ ] Rollback/observability ready when changing SAC/priority/retry policies.
- [ ] Avoid logging sensitive payloads, enforce least-privilege vhost permissions, and use TLS where needed.

## 31. Summary and References

**Requeue and redelivery are reliability mechanisms enabling RabbitMQ to re-issue deliveries not yet acknowledged by consumers**, yet they alter the schedule seen by consumers and can cause business commits to occur out of initial publish order.

Remember the core points:

1. Queues provide FIFO within specific boundaries; **processing/commit order** is a separate concern.
2. `basicNack(requeue=true)` is neither always append-to-tail nor a promise that the very next delivery is that same message.
3. Multiple consumers, prefetch, async handlers, priority, and failover increase out-of-order observation likelihood.
4. `redelivered` reflects broker delivery history only; it does not replace event IDs/inbox.
5. DLX/retry queues provide backoff yet do not automatically preserve business causality.
6. RabbitMQ 4.3 changed quorum poison handling: `basic.nack` does not count toward failed delivery count; retry designs must be version-aware.
7. SAC/`prefetch=1` or per-key partitioning aids serial processing, yet a **version guard** is the final safety net when business ordering truly matters.
8. Publisher confirms, manual ACKs, outbox, idempotency, and monitoring are separate layers that must work together so the system recovers from failures without losing consistency.

### Official References

- [RabbitMQ — Queues: Message Ordering](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Broker Semantics: Message Ordering Guarantees](https://www.rabbitmq.com/docs/semantics)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority)
- [RabbitMQ — Single Active Consumer](https://www.rabbitmq.com/docs/consumers#single-active-consumer)
- [RabbitMQ — Quorum Queues (Poison Message Handling, Delayed Retry)](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [Spring AMQP — Asynchronous Consumer and Prefetch](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Message Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)

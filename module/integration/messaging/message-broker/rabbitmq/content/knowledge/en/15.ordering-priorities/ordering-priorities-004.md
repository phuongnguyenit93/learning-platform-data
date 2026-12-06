# Multiple Consumers and Out-of-Order Completion vs. Delivery Order in RabbitMQ

## 1. Problem: Message A Arrives First, Yet Business Work B Finishes First

An order management system uses RabbitMQ:

```text
Publisher → exchange orders.events → queue orders.work.q
                                               ├── Consumer A
                                               └── Consumer B
```

The publisher sends two events in order:

```text
M1: OrderCreated(orderId=ORD-501)
M2: OrderPaid(orderId=ORD-501)
```

Suppose RabbitMQ **delivers M1 to consumer A first**, then **delivers M2 to consumer B**. Consumer A needs 3 seconds to validate data and write the transaction; B only needs 100 ms. In that case, **B may commit `OrderPaid` before A commits `OrderCreated`**. If the database assumes events are always processed in the order sent, foreign key errors, state overwrites, or invalid order state transitions can occur.

RabbitMQ did not necessarily violate queue ordering here. **The order in which the broker delivers messages differs from the order in which the application finishes processing them.** This is the core focus of this lesson in the **Ordering and Priorities** chapter of the RabbitMQ module, building on exchanges, queues, bindings, routing, Java Client/Spring AMQP, publisher confirms, consumer ACKs, retries, dead-lettering, quorum queues, and load control.

### Learning Objectives

After this lesson, you can:

1. Distinguish **publish**, **enqueue**, **deliver**, **processing start**, **business commit**, and **ACK** order.
2. Explain why multiple competing consumers, prefetch, and async processing can cause out-of-order completion.
3. Analyze the impact of redelivery, nack/requeue, retry/DLQ, priority, and consumer failover on ordering.
4. Run a Java Client example reproducing **M1 delivered first, M2 committed/ACKed first** and configure the corresponding Spring AMQP setup.
5. Design a **per-`orderId` ordering** strategy using sequential lanes, sharding, versioning, idempotency, and optimistic concurrency.
6. Know when global ordering is needed versus per-aggregate ordering, and how to test and monitor those requirements.

## 2. Six Types of Order That Must Not Be Treated as One

| Milestone | Where Is It Created? | What Is Observed | Can It Differ from Other Milestones? |
|---|---|---|---|
| **Business creation order** | Business transaction / publisher outbox | Which event was created first in the domain model | Yes; multiple services/transactions run concurrently |
| **Publish order** | Publisher / AMQP channel | Which `basic.publish` call was sent first | Yes; multiple channels/connections/publishers have no default global order |
| **Enqueue order** | Queue after exchange routing | Which message entered the queue first | Yes; network, multiple publishers, priorities, and queue semantics |
| **Delivery order** | Broker → consumers | Which delivery the broker sent first | Can be ordered yet does not mean that consumer finishes first |
| **Commit/completion order** | Worker, DB, external API | Which business side effect finishes first | **Can invert** relative to delivery order |
| **ACK order** | Consumers → broker | Which delivery's ACK was sent/received first | Can differ from commit order across multiple consumers/channels |

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant Q as Queue
    participant A as Consumer A (slow)
    participant B as Consumer B (fast)
    participant DB as Business DB
    P->>Q: Publish M1
    P->>Q: Publish M2
    Q->>A: Deliver M1 first
    Q->>B: Deliver M2 second
    A->>DB: Start transaction M1
    B->>DB: Transaction M2
    DB-->>B: COMMIT M2
    B-->>Q: ACK M2
    Note over A,B: M2 completed even though delivered second
    DB-->>A: COMMIT M1
    A-->>Q: ACK M1
```

**The diagram above is a valid execution when at least two consumers read from the queue.** The first message was delivered first, yet the broker does not wait for A's ACK before delivering to B if B still has credit.

### 2.1. Delivery Order Is Not Real-Time Business Order

For example, `PaymentAuthorized` might be created before `OrderCreated` due to clock skew across upstream systems or sending via different channels. RabbitMQ cannot deduce "business event A must precede B" from JSON timestamps. To guarantee causal order, the publisher must assign a reliable **business sequence/version** and consumers must verify it.

### 2.2. Message ID, Delivery Tag, and Version Are Three Different Things

```json
{
  "eventId": "evt-ORD-501-v2",
  "orderId": "ORD-501",
  "aggregateVersion": 2,
  "eventType": "OrderPaid"
}
```

- `eventId`: stable identifier of the **business event**, used for inbox/idempotency across redeliveries and publisher retries.
- `aggregateVersion`: order version number to detect **stale, next, or missing-step** events.
- `deliveryTag`: delivery sequence number **within one AMQP channel**, used to ACK/NACK on that channel; carries no business ordering across consumers.
- `publisherConfirmSeqNo`: publish sequence number on the sending channel, used to correlate publisher confirms; not an order version.

Never use `deliveryTag` to order events of the same order: A and B can be on two channels with identical tags, and redelivered messages get new tags.

## 3. When Does a RabbitMQ Queue Preserve Order?

### 3.1. FIFO Is a Conditional Property

A RabbitMQ queue typically delivers messages in queued order under suitable conditions. For example, **one sequential publisher on one channel**, a queue without message priorities, no requeues, and one consumer processing sequentially can preserve order from queue to handler.

However, do not state "RabbitMQ guarantees all events are **finished processing** in order" without conditions. Order from **entering the queue** to **delivering messages** is not equivalent to **DB commit** order.

Situations that break simple FIFO assumptions:

- **Multiple competing consumers** receiving different deliveries in parallel.
- One consumer receiving multiple messages via **prefetch**, then handing work to parallel threads.
- `basic.nack(..., requeue=true)`, channel/connection loss, and **redelivery**.
- Message priorities, TTL, delayed retries, or dead-letter/replay.
- Multiple publishers running on multiple connections/channels without business total order.
- Features like **single active consumer**, failover, stream offsets/replay, or version-specific queue type semantics.

When building systems with strict order requirements, define the **ordering scope and conditions**, rather than expecting a "FIFO queue" label to guarantee everything.

### 3.2. Two Competing Consumers on One Queue

In the competing consumers pattern, each normal message is delivered to **one consumer** at a time; this is not pub/sub where each consumer gets its own copy. If A and B subscribe to the same `orders.work.q`, they split the workload:

```mermaid
flowchart TD
    X["Direct/topic exchange"] -->|"binding and routing key"| Q[("orders.work.q")]
    Q -->|"Delivery 1"| A["Consumer A<br/>takes 3 seconds"]
    Q -->|"Delivery 2"| B["Consumer B<br/>takes 100 ms"]
    A --> DB[("Business DB")]
    B --> DB
    B -.->|"May COMMIT first"| A
```

The broker can deliver messages to any consumers able to receive. `prefetch` controls how many unacked deliveries each consumer may hold; **`prefetch=1` does not lock the entire queue** when multiple consumers exist. With two consumers, `prefetch=1` typically allows **two unacked deliveries**, one per consumer.

### 3.3. One Consumer Processing Asynchronously Can Still Invert Order

Suppose **only one** consumer subscribes to the queue, yet its callback hands work off to a thread pool:

```java
// ILLUSTRATES AN ANTI-PATTERN ONLY for events needing ordered processing.
executor.submit(() -> process(message1)); // takes 3 seconds
executor.submit(() -> process(message2)); // takes 0.1 seconds
```

Message2 can commit before message1 even though the callback received message1 first. If the handler ACKs right after `submit`, it also introduces **work loss risk** upon process crash. Wait until the transaction/side effect actually completes before ACKing, and serialize per key when ordering is required.

### 3.4. ACKs Are Independent per Channel

The RabbitMQ Java Client calls `basicAck(deliveryTag, false)` on the **channel that received the delivery**. Consumer A cannot take B's tag and ACK on channel A. ACK order across two channels does not establish a global business transaction order:

```text
Channel A: deliveryTag=1 (M1) → ACK after 3 seconds
Channel B: deliveryTag=1 (M2) → ACK after 0.1 seconds
```

Both deliveries having tag 1 is valid because tags are channel-scoped. `multiple=true` ACKs all unacked deliveries with tag ≤ specified **on the same channel**; never use it while earlier tasks remain unfinished.

## 4. How Does Prefetch Affect Observed Ordering?

### 4.1. Prefetch Is Unacked Delivery Count, Not Worker Count

```java
channel.basicQos(1);
channel.basicConsume("orders.work.q", false, handler, cancelHandler);
```

In standard RabbitMQ AMQP 0-9-1 configuration (`global=false`), `basicQos(1)` sets a limit of **one unacked delivery per consumer**. When one consumer holds M1 unacked, RabbitMQ will not send more to that consumer, **yet it can still deliver M2 to another consumer** that has credit.

| Setup | Potential Unacked Deliveries | Risk to Completion Order |
|---|---:|---|
| One consumer, prefetch=1, synchronous processing | Around 1 | Low for single-queue ordering, absent requeue/replay and with clean upstream order |
| Two consumers, each prefetch=1 | Around 2 | **Yes**, one message per consumer can finish out of order |
| Four consumers, each prefetch=10 | Around 40 | **Yes**, many deliveries held/concurrent across consumers |
| One consumer, prefetch=50, sequential handler | Up to 50 unacked | Completion can stay sequential **if handler is truly sequential and ACKs after commit** |
| One consumer, prefetch=50, async parallel handler | Up to 50 unacked | **Yes**, because tasks run/commit independently |
| Prefetch=0 (unlimited by count) | Unlimited by count | Easily buffers many deliveries; not an ordering tool |

When a Spring listener container raises `concurrency`, it can create **multiple RabbitMQ consumers**. Total active consumers equals **pods × effective concurrency**, not one merely because code has one `@RabbitListener`.

### 4.2. What Does `prefetch=1` Help With, and What Does It Not?

**Helpful:** a sequential consumer will not be issued the next delivery while the prior delivery is unacked, limiting out-of-order overlap **within that consumer**.

**Insufficient:** two consumers with `prefetch=1` can still receive M1 and M2 simultaneously; faster consumer B still finishes M2 first. Setting `prefetch=1` **does not create a single active consumer** and is not a distributed lock by `orderId`.

### 4.3. Raising Prefetch Does Not Automatically Add Concurrency or Preserve Order

If a handler takes 500 ms and runs sequentially, raising prefetch from 1 to 100 increases `messages_unacknowledged` and memory usage without adding 100 real processing threads. Conversely, if offloading tasks to an executor, expanding the pending window allows multiple events of the same order to run concurrently and finish in reverse order.

**Choose prefetch based on latency, memory, concurrency, and ordering requirements**, not solely peak throughput.

## 5. Redelivery, NACK, Retry, and Dead-Lettering Can Change Order

### 5.1. One Failed Delivery Does Not Preserve the Commit Chain

Suppose A receives M1 and hits a database error, while B receives M2 and commits successfully:

```mermaid
sequenceDiagram
    autonumber
    participant Q as Queue
    participant A as Consumer A
    participant B as Consumer B
    Q->>A: Deliver M1
    Q->>B: Deliver M2
    A-->>Q: basic.nack(M1, requeue=true)
    B->>B: COMMIT M2
    B-->>Q: ACK M2
    Q->>B: Redeliver M1
    B->>B: Reprocess M1 (if eligible)
    B-->>Q: ACK M1
```

RabbitMQ attempts to place a requeued message back at a position consistent with queue state; with concurrent deliveries, ACK/NACKs, and competing consumers, **there is no guarantee final processing order reverts to the original**. `redelivered=true` only indicates the message may have been delivered previously; it does not tell whether the prior transaction committed.

### 5.2. Delayed Retries Easily Let Newer Events Overtake Older Ones

A common real-world pattern:

```text
M1 (orderId=ORD-501, version=1)
    → DB error → routed to 30-second retry queue

M2 (orderId=ORD-501, version=2)
    → stays on main queue → another consumer processes immediately

30 seconds later M1 returns to main queue
```

If M2 strictly depends on state created by M1, routing retries to another queue **without per-key ordering/version guards** breaks ordering assumptions. Dead-letter exchanges and TTL-based retries only move/delay messages; they do not preserve order across the event sequence.

### 5.3. Quorum Queues Have a Delivery Limit, Not a Completion Order Guarantee

Quorum queues improve durability and node fault tolerance while majority holds. However:

- Competing consumers, ACK/NACK, and unacked deliveries still exist.
- Failover/connection loss can cause redelivery.
- Version-dependent delivery limit/poison-message policies can dead-letter or drop repeatedly failing messages.
- Quorum replication **does not span transactions with your business database** and does not force two consumers to commit in enqueue order.

An event sent to DLQ after repeated failures creates a **sequence gap**. Continuing to apply newer events without version checks can produce inconsistent business state.

### 5.4. Publisher Retries Also Cause Overlap

A publisher experiences a confirm timeout and resends the **same `eventId`**; the broker may have received both copies. Those two copies can occupy different positions in the queue. A stable message ID, transactional inbox, and business version let consumers distinguish **duplicates** from **subsequent events**, rather than relying on `redelivered` or delivery tags.

**Conclusion:** separate **ordering** from **idempotency**. In-order processing that repeats side effects is still wrong; deduplicating properly while letting version 2 write before version 1 is also wrong.

## 6. Priority and Single Active Consumer: Three Often-Confused Concepts

### 6.1. Message Priority Does Not Guarantee Completion Order

On a classic queue supporting priority, you can declare:

```java
channel.queueDeclare(
    "lab.priority.q", true, false, false,
    java.util.Map.of("x-max-priority", 5)
);
```

When publishing, set `BasicProperties.priority` within the configured limit:

```java
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
    .priority(5)
    .deliveryMode(2)
    .build();
```

Message priority affects which **waiting message** the broker selects to deliver next; it does not revoke a delivery already sent to a consumer, does not prioritize a database transaction, and does not force workers to commit by priority level. If business logic requires events in version order for the same `orderId`, giving `OrderPaid` higher priority than `OrderCreated` can even create a delivery order **violating business dependencies**.

Message priority capabilities and behavior on **quorum queues** vary by RabbitMQ version; do not copy classic `x-max-priority` examples onto every quorum queue unchanged. Check version-specific docs and test the queue type before adopting.

### 6.2. Consumer Priority Is Not Message Priority

`x-priority` in `basic.consume` prioritizes which **consumer** eligible to receive gets deliveries first:

```java
channel.basicConsume(
    "orders.work.q",
    false,
    java.util.Map.of("x-priority", 10),
    deliverCallback,
    cancelCallback
);
```

When the high-priority consumer is blocked by reaching prefetch, the broker can still deliver new messages to lower-priority consumers. Consumer priority never inspects `orderId`/version and never stops a fast consumer from **committing before** a slow consumer.

### 6.3. Single Active Consumer Serializes the **Delivery Path**, With Limits

RabbitMQ supports **Single Active Consumer (SAC)**: a queue has **only one active consumer** at a time, while other consumers wait for failover. Example queue declaration:

```java
channel.queueDeclare(
    "lab.sac.orders.q",
    true, false, false,
    java.util.Map.of("x-single-active-consumer", true)
);
```

Comparison:

| Model | Consumers Receiving Deliveries Simultaneously | Can Commit Out of Order? |
|---|---|---|
| Competing consumers, prefetch=1 per consumer | Multiple | **Yes**, one delivery per consumer |
| One consumer, prefetch=20, **parallel** executor processing | One | **Yes**, tasks complete out of delivery order |
| SAC, active consumer prefetch=20, parallel processing | One active | **Yes**, if handler allows parallel execution |
| SAC, active consumer prefetch=1, **sequential** process/commit/ACK | One active | Greatly reduces queue-level reordering, **still must handle errors/replay/upstream** |

SAC is not enabled by a regular `basicConsume` flag—it is a queue configuration, and failover behavior can differ across classic/quorum, versions, and outstanding delivery state. On quorum SAC in some versions, consumer priority can also influence active consumer selection. Do not infer from SAC that you have **business exactly-once** or causal order across multiple publishers.

### 6.4. Exclusive Consumer Differs from SAC

AMQP `exclusive` subscription is not equivalent to SAC: exclusive consumers block other consumers from subscribing per queue type semantics; SAC allows standby subscriptions for controlled failover. Especially with quorum queues, never assume all forms of exclusive consumption are supported or behave identically to classic queues.

### 6.5. Stream Offsets Are a Different Model

RabbitMQ streams use an append-only log model with retention and consumer offsets/replay. Records can be read by offset, yet **completing side effects outside the stream** can still invert order if the reader dispatches work concurrently. Recording/checkpointing offsets does not create an atomic transaction with the DB, so idempotency, version checks, and per-key coordination are similarly needed.

## 7. Java Lab: Proving M1 Delivered First Yet M2 Completes First

The lab below **intentionally enforces a deterministic delivery order** rather than leaving it to round-robin and thread timing:

1. Register **only the SLOW consumer** with `prefetch=1`.
2. Publish **M1**. SLOW receives it and **waits** for FAST to complete M2.
3. Only after SLOW confirms receiving M1, register FAST.
4. Publish **M2**. Because SLOW holds an unacked delivery, FAST has credit and receives M2.
5. FAST "simulates committing" M2, ACKs, and signals SLOW; SLOW then "simulates committing" M1 and ACKs.

**Expected observation:** completion log shows `FAST:M2` before `SLOW:M1`, even though publish/delivery order was M1 before M2. No production data is touched and no network fault injection is needed.

### 7.1. Lab Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant Q as RabbitMQ queue
    participant A as SLOW (prefetch=1)
    participant B as FAST (prefetch=1)
    P->>Q: Publish M1
    Q->>A: Deliver M1
    Note over A: Hold M1 Unacked and await latch
    Note over B: FAST registered after A received M1
    P->>Q: Publish M2
    Q->>B: Deliver M2
    B->>B: Simulated commit M2
    B-->>Q: ACK M2
    B-->>A: Signal M2 complete
    A->>A: Simulated commit M1
    A-->>Q: ACK M1
```

### 7.2. Java Client Code

Requirements: Java 17+, `com.rabbitmq:amqp-client` 5.x, and `RABBITMQ_URI` pointing to a lab RabbitMQ instance. The program creates a **randomly named temporary exchange/queue**, leaving production queues untouched. Each consumer has **its own connection/channel**; ACKs happen on the receiving channel.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class OutOfOrderCompletionLab {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }
        ConnectionFactory f = new ConnectionFactory();
        f.setUri(uri);
        f.setRequestedHeartbeat(30);

        String suffix = UUID.randomUUID().toString().substring(0, 8);
        String exchange = "lab.ordering.x." + suffix;
        String queue = "lab.ordering.q." + suffix;
        String key = "orders.test";

        CountDownLatch slowReceived = new CountDownLatch(1);
        CountDownLatch fastCompleted = new CountDownLatch(1);
        CountDownLatch bothCompleted = new CountDownLatch(2);
        ConcurrentLinkedQueue<String> completionOrder =
            new ConcurrentLinkedQueue<>();
        AtomicInteger returned = new AtomicInteger();

        try (Connection pubConn = f.newConnection("lab-order-pub");
             Connection slowConn = f.newConnection("lab-order-slow");
             Connection fastConn = f.newConnection("lab-order-fast");
             Channel publisher = pubConn.createChannel();
             Channel slow = slowConn.createChannel();
             Channel fast = fastConn.createChannel()) {

            // Non-durable, auto-delete: dedicated to this lab run.
            publisher.exchangeDeclare(
                exchange, BuiltinExchangeType.DIRECT,
                false, true, null
            );
            publisher.queueDeclare(queue, false, false, true, null);
            publisher.queueBind(queue, exchange, key);

            slow.basicQos(1);
            fast.basicQos(1);
            publisher.confirmSelect();
            publisher.addReturnListener(r -> returned.incrementAndGet());

            // Step 1: only SLOW subscribes right now.
            slow.basicConsume(
                queue, false,
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    String body = new String(
                        delivery.getBody(), StandardCharsets.UTF_8
                    );
                    slowReceived.countDown();
                    try {
                        // Hold M1 unacked to observe FAST processing M2.
                        if (!fastCompleted.await(15, TimeUnit.SECONDS)) {
                            slow.basicNack(tag, false, true);
                            return;
                        }
                        completionOrder.add("SLOW:" + body);
                        slow.basicAck(tag, false);
                        bothCompleted.countDown();
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        if (slow.isOpen()) {
                            slow.basicNack(tag, false, true);
                        }
                    }
                },
                consumerTag -> { }
            );

            // Step 2: publish M1, verify SLOW received it.
            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .contentType("text/plain")
                    .build();
            publisher.basicPublish(
                exchange, key, true, props,
                "M1".getBytes(StandardCharsets.UTF_8)
            );
            publisher.waitForConfirmsOrDie(5_000);
            if (!slowReceived.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("SLOW did not receive M1");
            }

            // Step 3: register FAST once SLOW has exhausted credit.
            fast.basicConsume(
                queue, false,
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    String body = new String(
                        delivery.getBody(), StandardCharsets.UTF_8
                    );
                    completionOrder.add("FAST:" + body);
                    fast.basicAck(tag, false);
                    fastCompleted.countDown();
                    bothCompleted.countDown();
                },
                consumerTag -> { }
            );

            // Step 4: publish M2, wait for both consumers to finish.
            publisher.basicPublish(
                exchange, key, true, props,
                "M2".getBytes(StandardCharsets.UTF_8)
            );
            publisher.waitForConfirmsOrDie(5_000);
            if (!bothCompleted.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Lab processing timed out");
            }
            if (returned.get() > 0) {
                throw new IllegalStateException("Unroutable publish occurred");
            }

            List<String> result = new ArrayList<>(completionOrder);
            System.out.println("Commit order (simulated): " + result);
            if (!result.equals(List.of("FAST:M2", "SLOW:M1"))) {
                throw new IllegalStateException(
                    "Did not observe expected lab order"
                );
            }
        }
    }
}
```

### 7.3. Why Does the Example Produce a Predictable Result?

- **M1 cannot go to FAST**: when M1 was published, FAST had not registered yet.
- **M1 is definitely held by SLOW before M2 is published**: the main thread awaits `slowReceived`.
- **SLOW cannot also receive M2**: `basicQos(1)` and manual ACK exhaust its credit while holding M1.
- **FAST receives M2**: when M2 arrives, only FAST can take another delivery in the lab; queue/exchange/key were declared upfront.
- **M2 records completion before M1**: `fastCompleted.countDown()` runs only after FAST's simulated processing and `basicAck`; SLOW waits for that signal.

The `autoDelete`/non-durable queue/exchange merely clean up lab topology once consumers and bindings close. **Never use this temporary topology style for business events requiring durability.**

When viewing `Commit order (simulated)`, remember this writes to an **in-memory list**, not a DB transaction. Production code must replace `completionOrder.add(...)` with transactional business logic, idempotency, and ACK after commit.

### 7.4. Why Do Publisher Confirms Not Enforce Completion Order?

The code calls `publisher.waitForConfirmsOrDie()` after each publish, meaning the broker confirmed M1 before the publisher sent M2. Yet FAST still completes M2 before SLOW finishes M1. **Publisher confirms only reflect broker publish handling**, not waiting for consumer ACKs or database commits.

This is concrete hands-on evidence that **publisher confirms + one queue + `prefetch=1` per consumer** do not produce "exactly-ordered business processing."

## 8. Spring AMQP: Listener Concurrency and Completion Order

Spring AMQP manages connections, channels, consumers, and acknowledgements inside a listener container. However, the framework does not automatically turn two parallel consumers into a per-business-key sequential processor.

### 8.1. Two Consumers, `prefetch=1`

A Spring Boot/Spring AMQP example assuming a `ConnectionFactory` and queue `lab.spring.ordering.q` already created in a lab vhost. The container factory spawns **two consumers**, each holding at most one unacked delivery per standard RabbitMQ semantics:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ParallelOrderingConfig {
    @Bean("twoConsumerFactory")
    public SimpleRabbitListenerContainerFactory twoConsumerFactory(
        ConnectionFactory connectionFactory
    ) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(1);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }
}
```

### 8.2. Handler with Different Latencies

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ParallelOrderingListener {
    @RabbitListener(
        queues = "lab.spring.ordering.q",
        containerFactory = "twoConsumerFactory"
    )
    public void receive(Message message) throws InterruptedException {
        String id = new String(
            message.getBody(), StandardCharsets.UTF_8
        );

        System.out.println("START " + id +
            " on " + Thread.currentThread().getName());

        // LAB ONLY: simulate M1 slower than M2.
        if ("M1".equals(id)) {
            Thread.sleep(2_000);
        } else {
            Thread.sleep(100);
        }

        // Real business logic: call transactional service, commit,
        // and verify idempotency/version before returning.
        System.out.println("FINISH " + id);
    }
}
```

With two consumers initialized, M1 can go to the first consumer and M2 to the second while the first is busy; `FINISH M2` can appear before `FINISH M1`. **This experiment is timing-dependent**; to reproduce deterministically, use the latch-based Java lab in Section 7.

Pitfalls to avoid:

- Spring's `AcknowledgeMode.AUTO` **typically ACKs after the listener returns normally**, unlike AMQP `autoAck=true` which does not wait for business processing.
- If the listener merely hands the task off to an in-memory executor and returns, Spring AUTO can ACK before the task completes: **unsafe** for critical data.
- `setPrefetchCount(1)` applies **per consumer**, not merging two consumers into one.
- In Spring Boot, one `@RabbitListener` with `concurrency=2` actually creates two competing consumers; across 3 pods that can be 6 total consumers.
- When a listener throws, requeue/retry depends on container/error handler configuration; design delayed retry and DLX/DLQ rather than letting exceptions create a hot loop.

### 8.3. Configuration via `application.yml`

If the project uses the **simple listener container** auto-configured by Spring Boot, you can set:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 2
        max-concurrency: 2
        prefetch: 1
        acknowledge-mode: auto
```

These values apply only to listeners/containers governed by that auto-configuration; **custom container factories** may define their own settings. Avoid assuming every listener shares a global limit without checking at runtime.

### 8.4. When Sequential Processing Is Mandatory

For a single queue and single instance, you can start with:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
```

Yet if **two pods** subscribe to the queue, there are still **two consumers** total. To maintain one active consumer across the entire queue, coordinate deployment or enable **Single Active Consumer** on a supported queue; the listener must still process/ACK sequentially and handle failover/redelivery.

**Do not confuse** Spring `@Order` on beans or in-JVM method execution order with the order in which RabbitMQ distributes deliveries across multiple consumers.

## 9. Designing by Scope: Global Ordering or Per-Aggregate Ordering?

Not all events need system-wide ordering. If orders `ORD-1` and `ORD-2` are independent, they can be processed concurrently and remain completely correct. Usually the true requirement is:

> For the **same `orderId`**, state changes must apply in valid `aggregateVersion` order; different order IDs may be processed concurrently.

### 9.1. Three Guarantee Levels

| Scope | Example | Applicable Design | Trade-Off |
|---|---|---|---|
| No ordering needed | Independent metrics, unrelated notifications | Competing consumers, tuned prefetch/concurrency, idempotency | Highest throughput |
| **Per-key/per-aggregate order** | `OrderCreated` → `OrderPaid` for same `orderId` | Stable key sharding, single active per shard, version guard | Adds routing and balancing complexity |
| **Global** total order | Single linearly dependent business sequence | Single ordered writer/queue/active serial consumer + failure handling | Bottleneck-prone, harder failover, limited throughput |

Strict total order across **multiple independent publishers** requires upstream to emit an **agreed order**; merely changing consumer counts will not conjure total order out of concurrent transactions.

### 9.2. One Queue, One Consumer: Simple but Hard to Scale

Simple design:

```text
Publisher (single ordered source)
  → one queue
  → one active consumer
  → prefetch=1
  → synchronous processing + DB commit + ACK
```

Pros: greatly reduces M2 finishing before M1 **when messages are enqueued in order**. Cons:

- One consumer is a bottleneck; independent order IDs queue behind one another.
- Slow/failing messages cause **head-of-line blocking**.
- Retry/requeue, publisher duplication, channel recovery, TTL/priority, and failover still need handling.
- If prior DB state already had an invalid version, a serial consumer does not repair the data.

### 9.3. One Queue per `orderId` Is Usually Impractical

Creating hundreds of thousands or millions of queues for individual `orderId`s inflates RabbitMQ metadata, connections, policies, monitoring, and operational overhead. When key cardinality is high, use a **finite number of shard queues** and hash the business key instead of provisioning a queue per order.

## 10. Sharding: Parallel Queues While Each `orderId` Maps to One Shard

Suppose you have 16 shard queues:

```text
orders.shard.00.q
orders.shard.01.q
...
orders.shard.15.q
```

The publisher computes a **deterministic routing key** from `orderId`:

```java
static String shardKey(String orderId, int shardCount) {
    int shard = Math.floorMod(orderId.hashCode(), shardCount);
    return "orders.shard." + shard;
}
```

With a direct exchange:

```text
Exchange: orders.shards.x (direct)
Routing key: orders.shard.0 → orders.shard.00.q
Routing key: orders.shard.1 → orders.shard.01.q
...
Routing key: orders.shard.15 → orders.shard.15.q
```

Note that **queue names** and **routing keys** do not have to be identical; bindings must pair them correctly. In this example, the routing key uses `0..15`, while queue names are zero-padded `00..15`.

```mermaid
flowchart TD
    P["Publisher / outbox dispatcher"] --> H["Hash(orderId) mod 16"]
    H --> X{"Direct exchange<br/>orders.shards.x"}
    X -->|"orders.shard.0"| Q0[("shard 00")]
    X -->|"orders.shard.1"| Q1[("shard 01")]
    X -->|"..."| QN[("shard 02..15")]
    Q0 --> C0["One active serial<br/>consumer for shard 00"]
    Q1 --> C1["One active serial<br/>consumer for shard 01"]
    QN --> CN["One active serial<br/>consumer per shard"]
```

### 10.1. Critical Conditions for Sharding to Protect Ordering

1. The same `orderId` always hashes to the **same shard** while active data is flowing.
2. Within each shard, do not allow events of the same key to commit concurrently without control: use one active serial consumer or a per-key scheduler with an explicit contract.
3. **Publishers must emit events in aggregate order**, not just attach the same routing key. Two parallel dispatcher workers can still publish version 2 before version 1 to the same shard.
4. Consumers must check `aggregateVersion` and idempotency; this is the safety net against lost ACKs, retries, or redrives.
5. When **changing the shard count**, modulo hashing alters mappings for many orders. Have a draining/migration/versioned-routing plan; never change `16` to `32` and expect old/new events to stay in one queue.

**Hash collisions between two order IDs do not misroute either order**, though they make them share one serial worker, affecting throughput. If one order is very hot, its shard becomes a bottleneck even while other shards sit idle.

### 10.2. Sharding Does Not Automatically Solve Retry Gaps

Version 1 goes to a delayed retry queue while version 2 stays in the main shard. If the consumer applies version 2 right away, sharing a shard did not prevent out-of-order execution. You need a business version guard and a **bounded wait/reconcile mechanism** for keys missing a version.

Options include:

- **Hold per-key** unready events durably and raise a gap alert.
- Block/pause the failing key within the serial scheduler while letting other keys proceed if architecture permits.
- Send the key into a reconciliation workflow that queries source state and replays in verified order.
- Use a transactional state machine that tolerates out-of-order arrival if domain semantics allow.

Never infinitely `basicNack(requeue=true)` version 2 while missing version 1: it can cause a hot retry loop, burning CPU and starving the missing version.

## 11. Enforcing Order with Transactions and Aggregate Versions

**True order** usually must be a **database and business invariant**, not just an assumption about message delivery schedules. When the same `orderId` has event versions 1, 2, 3, a consumer applies only version **`current + 1`** for projections requiring contiguous steps.

### 11.1. A Versioned State Machine

Suppose the database starts at:

```text
Order ORD-501: last_version=0, status=NEW

Event v1: status=CREATED
Event v2: status=PAID
Event v3: status=SHIPPED
```

When the consumer receives an event:

| `incomingVersion` | `lastVersion` in DB | Outcome to Evaluate |
|---:|---:|---|
| 1 | 0 | Exact next version → apply v1 |
| 2 | 1 | Exact next version → apply v2 |
| 3 | 1 | Missing v2 → **gap**, do not apply v3 immediately |
| 1 | 2 | Old/stale event → classify per business contract, do not overwrite version 2 |
| 2 | 2 | Duplicate or version conflict → verify event ID/payload |

### 11.2. Schema Guarding Both Duplicate Events and Out-of-Order Commits

```sql
CREATE TABLE order_projection (
    tenant_id    VARCHAR(64) NOT NULL,
    order_id     VARCHAR(64) NOT NULL,
    status       VARCHAR(32) NOT NULL,
    last_version BIGINT      NOT NULL,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id)
);

CREATE TABLE processed_order_events (
    tenant_id     VARCHAR(64) NOT NULL,
    consumer_name VARCHAR(64) NOT NULL,
    event_id      VARCHAR(128) NOT NULL,
    order_id      VARCHAR(64) NOT NULL,
    event_version BIGINT      NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, consumer_name, event_id)
);
```

Multi-tenant safety: `tenant_id` is part of both primary keys so orders in different tenants cannot overwrite one another. In real systems, also add an index/audit on `(tenant_id, consumer_name, order_id, event_version)` if one event per version is expected, or store a payload hash to detect conflicting `eventId` reuse.

### 11.3. Java / Spring JDBC Example: Optimistic Guard + Atomic Inbox

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class VersionedOrderProjector {
    private final JdbcTemplate jdbc;

    public record Event(
        String tenantId,
        String eventId,
        String orderId,
        long version,
        String newStatus
    ) { }

    public enum Outcome { APPLIED, DUPLICATE }

    public static final class VersionConflict
        extends RuntimeException {
        public VersionConflict(String message) {
            super(message);
        }
    }

    public VersionedOrderProjector(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Outcome apply(Event e) {
        if (e.version() < 1) {
            throw new IllegalArgumentException("Invalid version");
        }

        int inserted = jdbc.update(
            "INSERT INTO processed_order_events " +
            "(tenant_id,consumer_name,event_id,order_id,event_version) " +
            "VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING",
            e.tenantId(), "order-projection",
            e.eventId(), e.orderId(), e.version()
        );
        if (inserted == 0) {
            // Production: compare duplicate event ID against stored
            // order/version/payload hash to detect ID reuse.
            return Outcome.DUPLICATE;
        }

        int updated = jdbc.update(
            "UPDATE order_projection SET status=?, " +
            "last_version=?, updated_at=now() " +
            "WHERE tenant_id=? AND order_id=? AND last_version=?",
            e.newStatus(), e.version(), e.tenantId(),
            e.orderId(), e.version() - 1
        );
        if (updated != 1) {
            // RuntimeException rolls back the inbox INSERT too.
            // Never falsely ACK an unapplied event.
            throw new VersionConflict(
                "Missing/stale/conflicting version for " +
                e.orderId() + " incoming=" + e.version()
            );
        }
        // Transaction commits when Spring proxy method returns.
        return Outcome.APPLIED;
    }
}
```

The example assumes an `order_projection` row already exists at version 0; if the first event must **create** the projection, include a conditional bootstrap/insert step in the same transaction. Do not overlook initial state handling and tenant authorization just because a demo pre-seeded rows.

**Why is this safe with two concurrent consumers?** `UPDATE ... WHERE last_version=version-1` succeeds only if the DB state matches when the transaction runs; conflicting transactions on the same row wait and re-evaluate the condition. The inbox unique constraint protects `eventId`. When `UPDATE=0`, the entire transaction (including the new inbox row) rolls back, never deceiving the system that the event applied.

However, the statement **does not automatically recover missing versions**. The workflow must distinguish stale events from gaps; if M2 arrives before M1, M2 must be stored/deferred for retry after M1 finishes (or reconciled from source). Never let Spring default to **infinite, immediate** requeuing of M2.

### 11.4. Why Is `SELECT ... FOR UPDATE` Alone Not Enough?

Row locks ensure two transactions do not update the same row **simultaneously**, yet **do not determine which transaction acquires the lock first**. Consumer B can enter the database first even though message B was delivered second. If the handler simply "writes the new status" after locking, B can still produce the wrong order.

Row locking should be paired with **version expectations, invariants, and idempotency**. When upstream serial processing is needed, check dispatcher/publisher ordering as well, not just DB locking.

### 11.5. External Side Effects Outside the DB Need Extra Mechanisms

If each version sends an email or calls a payment provider, skipping a previously processed event in the inbox prevents duplicates **only for side effects controlled atomically inside the DB**. External HTTP APIs do not automatically roll back with your transaction:

- Pass a stable business operation ID as an idempotency key to the provider where supported.
- Record commands/outbox rows in the transaction, dispatch with load limits, and reconcile unknown outcomes.
- Never use a version guard as an excuse to skip emails/charges for an older version if those operations actually must run.

## 12. Preserving Order from the Source: Publishers and Transactional Outbox

### 12.1. Sharing a Queue Does Not Help If the Publisher Sends v2 Before v1

Suppose the application generates order events:

```text
DB transaction creates v1 → outbox row v1
DB transaction creates v2 → outbox row v2
```

If **two outbox dispatchers** run concurrently, dispatcher B can publish v2 before dispatcher A publishes v1. The broker can **enqueue in arrival order v2 then v1**, even though business logic needed v1 first.

```mermaid
sequenceDiagram
    autonumber
    participant DB as Outbox DB
    participant D1 as Dispatcher A
    participant D2 as Dispatcher B
    participant Q as RabbitMQ queue
    DB->>D1: Claim v1 (slow)
    DB->>D2: Claim v2 (fast)
    D2->>Q: Publish v2 first
    D1->>Q: Publish v1 second
    Note over Q: Broker does not auto-fix business sequence
```

To preserve per-aggregate order when publishing:

1. Generate **aggregate version** inside the DB transaction managing source state, e.g., incrementing version with locks/optimistic concurrency.
2. Insert the **outbox row in the same transaction** as the assigned version.
3. Ensure dispatchers process outbox records **for the same `orderId` sequentially by version**, while allowing different order IDs to dispatch concurrently.
4. Publish with the right shard key and keep `eventId` stable across retries.
5. Consumers still validate inbox + version, because failures/replays can still deliver messages unexpectedly.

### 12.2. Be Careful with `SKIP LOCKED`

A query like `SELECT ... FOR UPDATE SKIP LOCKED` lets multiple dispatchers claim rows **without blocking each other**, yet **by itself does not guarantee per-aggregate ordering**. If row v1 is locked by dispatcher A, dispatcher B can skip v1, claim v2, and send it first.

When ordering is mandatory, claim by **aggregate/key**, use an ordering-aware scheduler, or assign one consistent worker/partition per key; never rely solely on `ORDER BY created_at` across multiple workers. Row creation timestamps and transaction commit order from multiple producers must also be properly defined.

### 12.3. Outbox State on Publisher Confirm Timeout

If RabbitMQ already received v1 yet the publisher lost the confirm, the dispatcher may retry v1 while v2 is already queued. **Do not generate a new `eventId`** for v1 just to distinguish send attempts:

```text
eventId=evt-ORD-501-v1      (stable)
publishAttemptId=attempt-A (attempt 1)
publishAttemptId=attempt-B (retry)
```

Consumers deduplicate by `eventId` and process by `aggregateVersion`. A publisher confirm ACK only indicates the broker accepted responsibility per queue semantics, not whether consumers committed v1 or v2.

### 12.4. Separate Business Sequence from Timestamps

Do not use `createdAt` from different machines as a guaranteed total order when clocks skew, transactions commit out of creation order, or events traverse multiple pipelines. A **monotonically increasing per-aggregate sequence issued at the source of truth** is far more reliable for the `version = current + 1` check.

## 13. Choosing an Architecture by Business Type

### 13.1. When Is Strict Ordering Unnecessary?

Some updates can be designed to be **message-order independent**:

- Append each `eventId` as an independent history row with a unique key.
- Aggregate data using associative/commutative operations with proper duplicate handling.
- Update read models with **full-state snapshots + version**: keep only the newest snapshot without requiring every intermediate event, **if the domain contract permits**.
- Send independent notifications lacking causal dependencies; idempotency and rate limiting are still needed.

Example with a **full snapshot** of an order:

```sql
UPDATE order_read_model
SET status = :full_snapshot_status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version < :incoming_version;
```

In this model, v3 can supersede v1 without v2 **only when v3 holds all required state and does not skip mandatory side effects**. This SQL is an illustrative fragment with framework-bound named parameters, not standalone psql syntax.

Conversely, for events like `InventoryReserved(quantity=2)` followed by `InventoryReleased(quantity=2)` or accounting ledger entries, skipping an intermediate version corrupts balances. **Never use last-write-wins merely to mask ordering bugs** when the domain forbids it.

### 13.2. Comparing Options

| Requirement | Commonly Appropriate Design | Risks to Manage |
|---|---|---|
| Independent jobs | Multiple competing consumers; capacity-tuned prefetch/concurrency | Duplicates, retry loops, downstream overload |
| Ordering within **one `orderId`** | Fixed key sharding, one active serial consumer per shard, version guard | Hot keys, shard rebalancing, delayed retry gaps |
| Queue-wide ordering in a lab/small service | One active consumer, `prefetch=1`, sequential commit + ACK | Bottlenecks, failover/requeues, source emission order |
| High throughput with causal dependencies | Per-key schedulers, bounded per-key queues, DB version checks | Deadlocks/head-of-line blocking, state store/rebalance |
| Only **final state correctness** needed, no intermediate side effects | Versioned full snapshots / idempotent state updates | Data loss if intermediate events carry required semantics |
| Ordered financial transactions | Business operation IDs, ledger/state machine, ordered partitions, reconciliation | External APIs, compensation, auditing |

### 13.3. Limiting Thread Count Does Not Equal Business Guarantees

For example, `concurrency=1` **per pod** still creates two consumers if the deployment runs two pods. `prefetch=1` on a consumer only limits unacked messages **on that consumer**, without preventing another queue/shard/worker from processing events for the same `orderId`.

Even with SAC, an older event replayed by a publisher or a consumer crashing between commit and ACK can still redeliver. **Exactly-once effects** require idempotency and transactions, while **ordered effects** require versions/state machines; these are independent requirements and both are needed when domain dependencies exist.

### 13.4. Backpressure Without Trading Away Correctness for Throughput

If shard 3 runs hot, do not abandon sequential constraints by adding competing consumers to that shard without changing the invariant. Instead:

1. Reduce input rate or apply bounded outbox dispatchers/backpressure.
2. Split truly **independent** operations onto separate keys/pipelines.
3. Add shards using a safe migration plan for active keys.
4. Optimize transactions, apply order-preserving batching, or use full snapshots if business logic permits.
5. Monitor `oldest_message_age`/lag per shard and hot-key latency.

Resource alarms, broker flow control, and queue limits do not solve business ordering: they throttle load and protect memory/disk; commit order is still governed by concurrency and consumer/DB design.

## 14. Extended Practice: Testing Ordering Assumptions

### 14.1. Safe Lab Setup

Run only on a dedicated RabbitMQ **lab/vhost**; never purge or alter arguments on production queues. The Management UI is typically at `http://localhost:15672` if enabled; the AMQP Java Client uses listener `5672` or the environment's TLS listener.

Provide `RABBITMQ_URI` via environment variable/secret, never hardcode passwords in source:

```text
amqp://<user>:<encoded-password>@localhost:5672/%2F
```

`%2F` represents the default vhost `/`. Use the lab broker/vhost/credentials with permissions to declare exchanges/queues/bindings and publish/consume. **The Java program in Section 7 creates randomized topology** so it will not affect other resources.

### 14.2. Experiment A — Two Consumers, Inverted Completion Order

1. Run `OutOfOrderCompletionLab`.
2. Observe M1 published and confirmed received by SLOW **before** FAST subscribes.
3. Then M2 is published and received by FAST.
4. Check the line:

```text
Commit order (simulated): [FAST:M2, SLOW:M1]
```

5. Note why `prefetch=1` **per consumer** still permits two Unacked messages across the queue simultaneously.

**Explanation:** the broker delivered M1 then M2 in order, yet with two independent consumers, FAST completed M2 before SLOW completed M1. This demonstrates **inverted completion order**, not a RabbitMQ enqueue bug.

### 14.3. Experiment B — One Sequential Consumer

In the lab vhost, use a dedicated properly configured queue, **only one consumer**, `prefetch=1`, and synchronous handling/ACK. Publish M1 then M2 sequentially from one channel, ensuring no second consumer, requeues, or message priorities.

Observe that M2 is typically delivered only after M1 is ACKed, because the single consumer holding M1 has no remaining prefetch credit. Compare with Experiment A.

**Limitation:** this demonstrates order under **lab conditions**, not a universal guarantee if multiple publishers, redeliveries, priorities, or operator replays occur later.

### 14.4. Experiment C — One Consumer, Async Processing

Keep one consumer, let it receive multiple deliveries (`prefetch=10`), and dispatch two business tasks to an independent executor. M1 sleeps 2 seconds, M2 sleeps 100 ms; ACK only after each task truly finishes, following proper channel/ACK strategy.

**Expectation:** M2 can complete before M1 even with a single AMQP consumer. If code ACKs immediately after executor submission, you also introduce **work loss risk** alongside order inversion.

With the Java Client, never arbitrarily call `basicAck(tag,true)` when tasks on the same channel run concurrently: `multiple=true` can ACK earlier deliveries that have **not yet committed**. Use framework/client-supported ACK/channel patterns and maintain clear concurrency/thread safety.

### 14.5. Experiment D — Retries Introduce Version Gaps

On the lab queue/DB:

1. Send event `ORD-501,v1`; simulate a transient error and route it to a delayed retry workflow.
2. Send event `ORD-501,v2` to the main queue.
3. Observe v2 reaching a worker before v1 returns.
4. Run the version guard from Section 11: `UPDATE ... last_version=1` for v2 fails while the DB is still at version 0.
5. Move v2 to **durable, bounded** waiting/reconciliation without hot requeuing; once v1 applies, process v2.

**Expectation:** the version guard blocks out-of-order business commits. If code merely logged the event and ACKed v2, a necessary transition could be lost.

### 14.6. Experiment E — Two Publishers for the Same Aggregate

Two publishers/dispatchers emit events for `ORD-501` via **two channels**. Vary send timing so v2 reaches the broker before v1. Observe the queue receives them in **actual broker arrival order**, not presumed business version order.

**Expectation:** queues do not "sort by aggregateVersion" without special mechanisms. Upstream order requires an ordered outbox dispatcher or key-partitioned architecture plus a consumer version guard.

### 14.7. Experiment F — Single Active Consumer and Failover

Create a **fresh lab queue** with `x-single-active-consumer=true`, two subscribers, and `prefetch=1`. Observe only one active consumer receives messages at a time. Stop the active consumer while it holds an unacked delivery **in the isolated lab** and watch the standby take over.

**Expectation:** SAC prevents two consumers from concurrently receiving from the queue, yet channel/connection loss still causes redeliveries. If commit happened before a lost ACK, inbox/idempotency is still required; never claim SAC guarantees exactly-once.

### 14.8. Observation Log Template

| Experiment | Effective Consumers | What to Compare | Conclusion |
|---|---:|---|---|
| A | 2, prefetch=1 | Delivery M1→M2, completion M2→M1 | Multiple consumers do not guarantee completion order |
| B | 1, prefetch=1 | M1 completes then M2 | Sequential under controlled conditions |
| C | 1, prefetch=10, async worker tasks | Delivery order vs. thread completion | One consumer can still reorder via async execution |
| D | Consumer with delayed retry | Version gap and DB guard | Retries can let newer events overtake older ones |
| E | 2 publishers/channels | Publish/queue order vs. business version | Broker does not infer causal order from payload |
| F | SAC + standby | Active/failover/redelivery | SAC restricts active receivers, does not eliminate duplicates |

**Do not assert an exact split ratio** like 50/50 or a fixed commit schedule in tests without latches/coordination. Thread scheduling, network, and listener startup vary each run; asserting invariants and business versions is far more reliable.

## 15. Monitoring and Troubleshooting Ordering Issues

### 15.1. Broker Metrics Do Not Tell the Business Order Story

| Metric/Signal | Where Observed | What It Tells You | What It Does Not Prove |
|---|---|---|---|
| `messages_ready` | Queue | Messages awaiting delivery | Business commit order |
| `messages_unacknowledged` | Queue | Deliveries issued by broker awaiting ACK | Which events committed to DB |
| `consumer_count` | Queue | How many consumers are subscribed | How many active serial business processors exist |
| Deliver/ACK rates | RabbitMQ/app | Delivery and confirmation speed | ACKs occurred in ascending business version order |
| Redelivery/nack rate | RabbitMQ/app | Frequency of redeliveries/retries | Whether redelivery caused duplicate side effects |
| `prefetch_count` | Consumer/channel | Cap on unacked deliveries | Thread concurrency or processing order |
| DLQ depth/retry age | DLQ and app | Whether versions are awaiting retry/reconciliation | That newer versions can commit safely |
| Publisher confirm latency | Publisher | Broker publish acceptance speed | Consumer processed or ordered correctly |
| Queue age/shard lag | Broker/app | Which shard has backlog or hot keys | All aggregates making even progress |

RabbitMQ Management UI updates periodically, and `Ready=0` only indicates no Ready messages at that instant; consumers may hold Unacked deliveries or have ACKed while business data was written out of order.

### 15.2. Metrics Your Application Should Export

Suggested metrics:

```text
order_event_received_total{service, shard}
order_event_applied_total{service, shard}
order_event_duplicate_total{service, shard}
order_event_version_gap_total{service, shard}
order_event_stale_total{service, shard}
order_event_commit_latency_seconds{service, shard}
order_event_gap_age_seconds{service, shard}
outbox_oldest_pending_age_seconds{publisher, shard}
outbox_unknown_confirm_total{publisher, shard}
```

These names are **illustrative application-instrumented names**, not claims that RabbitMQ or Spring AMQP exports them automatically.

**Never put `eventId`/`orderId` as labels on every time series**: cardinality will explode. Put event ID, aggregate ID, incomingVersion, currentVersion, shard, correlation/trace ID, and outcome into access-controlled, retention-governed structured logs/traces. Mask/encrypt sensitive fields in multi-tenant setups.

### 15.3. Symptom-Based Diagnosis

| Symptom | What to Suspect | Action |
|---|---|---|
| M2 commits before M1 | Multiple consumers/async tasks, missing version guard | Inspect concurrency, prefetch, and DB versions |
| `prefetch=1` yet completion still inverts | Multiple consumers on the queue | Count total pods/consumers, not just per instance |
| Single consumer yet logs `FINISH M2` before M1 | Handler dispatches async | Inspect executor queues/tasks and ACK timing |
| Event version 3 arrives while DB is at version 1 | Version 2 delayed/retried/DLQed or upstream published out of order | Locate v2, isolate gap, do not blindly update v3 |
| Same event writes DB twice | Missing unique inbox key/transaction | Add idempotency and inspect retries/publisher duplicates |
| SAC switches active and redeliveries appear | Old consumer lost connection before ACK | Use inbox, graceful shutdown, and test failover |
| Changed shard count and `orderId` switched queues | Modulo hash changed | Roll out versioned routing/drain with a migration plan |
| Queue Ready low yet ordering SLA failing | Consumers keep ACKing while DB overwrites stale data | Monitor business versions/gaps, not just queue metrics |
| High-priority message processed ahead of older event | Message priority altering delivery choice | Review queue type, policy, and business requirements |
| `multiple=true` loses messages | ACKing a later tag confirmed earlier uncommitted deliveries | Use single-delivery ACK on the right channel and test concurrency |

### 15.4. Procedure for Investigating a Corrupted Order State

1. Identify the **business key** `tenantId + orderId` and its current DB state/version.
2. List `eventId`, `aggregateVersion`, and `eventType` emitted by the authoritative source; cross-check outbox rows.
3. Inspect **publish attempts**, confirm/return/UNKNOWN outcomes, shard routing key, and target queue.
4. Extract a timeline of `DELIVERED`, `HANDLER_STARTED`, `DB_COMMITTED`, and `ACKED` by event ID, accounting for cross-node clock skew; prioritize version and DB transaction order.
5. Check actual consumer counts, prefetch, async executors, retry queues, DLQ, and SAC/failover events.
6. Determine whether the bug came from a **missing event**, **duplicate event**, **stale event overwrite**, or **out-of-order external side effect**.
7. Isolate affected keys and reconcile/replay cleanly—never purge queues or force bulk ACKs just to "clear the backlog."

### 15.5. Security and Multi-Tenant Correctness

A routing key may encode a shard, yet it is **not an authorization mechanism**. If a producer accepts `tenantId` from an untrusted request body and publishes through a topic/direct exchange, a consumer could modify the wrong tenant's data even while ordering is "correct."

- Derive tenant identity from a verified auth context.
- Enforce vhost/permissions, TLS/secret managers, and least-privilege access.
- Include tenant in inbox/version keys if identifiers are unique only per tenant.
- When sharding, avoid placing unnecessary PII in routing keys or logs; hashing alone does not hide sensitive IDs if raw keys are logged alongside.
- Restrict DLQ replay permissions; operators could unexpectedly replay old events and trigger version conflicts.

## 16. Self-Check and Design Checklist

### 16.1. Scenario Questions

**Q1.** A queue has consumers A and B, each with `prefetch=1`. The broker delivers M1 to A, then M2 to B. A takes 2 seconds, B takes 100 ms. Can M2 commit before M1?

**A:** **Yes.** `prefetch=1` applies per consumer; it does not prevent two consumers from processing in parallel. Delivery order differs from completion order.

**Q2.** Only one AMQP consumer reads from the queue with `prefetch=20`, yet the callback passes messages to a 10-thread pool. Are commits guaranteed in delivery order?

**A:** **No.** Async tasks can complete out of order. To serialize, coordinate processing per key and ACK only after the task commits safely.

**Q3.** The publisher confirms M1 via publisher confirm ACK before sending M2. Does that force M1 to finish committing before M2?

**A:** **No.** Publisher confirm only reports broker acceptance per queue semantics, without waiting for consumers or DB commits.

**Q4.** Consumer B has `x-priority=10` and consumer A has `x-priority=0`. Does higher priority ensure M1 completes before M2?

**A:** **No.** Consumer priority prefers which available consumer receives deliveries, without governing business order or completion timing.

**Q5.** A classic priority queue holds v1 with priority 0 and v2 with priority 5. If both are Ready, can the broker deliver v2 before v1?

**A:** **Yes**, per the queue's message priority mechanism. That can conflict with version order; never use message priority on dependent event chains without a guard.

**Q6.** A queue enables Single Active Consumer, yet the active handler dispatches parallel tasks. Does SAC guarantee commit order?

**A:** **No.** SAC limits how many active consumers receive deliveries; it does not serialize background tasks inside the application.

**Q7.** v2 goes to a 30-second delayed retry while v3 continues on the main queue. Why does sharing a shard fail to guarantee correctness?

**A:** Retrying separates v2 from the main stream; v3 can arrive before v2 is applied. Version guards, durable gap storage, and reconciliation are needed.

**Q8.** Two outbox dispatchers run `ORDER BY created_at FOR UPDATE SKIP LOCKED`. Does that guarantee v1 publishes before v2 for the same order?

**A:** **No.** Dispatcher B can skip locked row v1 and publish v2. Per-key ordered dispatching and version guards are required.

**Q9.** An event with version 4 arrives while the DB is at version 2. What should the consumer do?

**A:** If the domain requires every version, do not commit v4; locate version 3, defer and reconcile within bounds. Avoid infinite hot requeuing and never skip v3 if it carries mandatory side effects.

**Q10.** v2 is redelivered after the DB already committed v2 because the earlier ACK was lost. Is a version guard alone enough to safely identify duplicates?

**A:** **Not necessarily.** You need `eventId`/inbox idempotency to verify the exact same event was processed; different payloads claiming the same version must be flagged as data conflicts.

**Q11.** Changing shard count from 8 to 16 immediately while an old backlog has not drained carries what risk?

**A:** The same `orderId` may route to a different queue while old events are still processing, causing parallel out-of-order execution. A migration/versioned routing/drain plan is required.

**Q12.** When M1 loses its ACK and the broker redelivers it after M2 committed, does proper enqueue order prevent double side effects?

**A:** No. Redeliveries can re-arrive regardless of prior business commits; inbox and business invariants are required rather than treating FIFO as deduplication.

### 16.2. Design Exercise

Design a system processing `InventoryReserved` and `InventoryReleased` by `sku + warehouseId` across 20,000 SKUs and 3 warehouses. Each warehouse must keep accurate inventory counts while multiple SKUs can be processed concurrently.

1. Choose the ordering key and sharding model (without creating one queue per SKU).
2. Choose event ID, aggregate version, and business operation ID fields.
3. Describe version allocation inside the event/outbox transaction.
4. Design consumer SQL with unique inbox + version guard, handling duplicates and gaps.
5. Explain how to retry a failed event without letting newer events of the **same key** silently jump ahead.
6. Design monitoring for hot shards, version gaps, DLQs, oldest message age, and tenant authorization.

**Hint:** use `warehouseId + sku` as the aggregate key, hash across a finite number of shards, use a single serial handler per key, unique inbox IDs, and version checks. For inventory updates, enforce invariants (non-negative stock, matching reservation ID), not merely updating `lastVersion`. When retrying a version, park/reconcile later events of the **same key**, while independent keys continue if the scheduler supports it.

### 16.3. Pre-Production Checklist

- [ ] Defined ordering scope: **system-wide, per queue, per `orderId`, or per side-effect type**.
- [ ] Not equating publish/enqueue/delivery order with business commit/ACK order.
- [ ] Measured actual **effective consumer count** across pods, listener concurrency, and prefetch.
- [ ] Not confusing consumer priority, message priority, and Single Active Consumer.
- [ ] Where serial processing is needed, handlers **do not** offload work to uncontrolled parallel executors.
- [ ] `aggregateVersion` is allocated by an authoritative source and stored with the outbox in a transaction.
- [ ] Outbox dispatchers cannot let v2 overtake v1 of the same aggregate due to claiming/parallel publishes.
- [ ] Transactional inbox or unique business operation keys prevent publisher duplicates and consumer redeliveries.
- [ ] Domain-appropriate DB version guard/conditional updates handle version gaps and stale events.
- [ ] Retry/DLX/DLQ have backoff, limits, retention, and controlled replay; no hot requeue loops.
- [ ] Shard routing is stable per key; changing shard counts has a migration/drain plan.
- [ ] ACKs occur after transactions/side effects complete or durable handoff; no uncontrolled `multiple=true`.
- [ ] Metrics track version gaps, out-of-order events, duplicates, shard lag, and business commit latency.
- [ ] Tested two consumers, one async consumer, delayed retries, multi-publisher, and failover in an **isolated lab**.
- [ ] Verified tenant authorization, sensitive data handling, credentials, and DLQ replay permissions.

## 17. References and Summary

Check exact semantics against your **deployed RabbitMQ/Spring AMQP version**:

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): ordering, consumers, queue properties, and redelivery notes.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): competing consumers, Single Active Consumer, and consumer lifecycle.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer unacked delivery limits.
- [RabbitMQ — Consumer Priorities](https://www.rabbitmq.com/docs/consumer-priority): `x-priority` and how the broker prioritizes consumers with credit.
- [RabbitMQ — Priority Queues](https://www.rabbitmq.com/docs/priority): message priority, queue types, and version constraints.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK mechanisms, NACK/requeue/redelivery, and publishes.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, SAC, delivery limits, and failover.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener concurrency, prefetch, and acknowledgement modes.

**Summary:** RabbitMQ can deliver M1 before M2 while **consumer B still completes M2 before consumer A completes M1**. Per-consumer `prefetch=1` does not guarantee queue-wide ordering; neither consumer priority, publisher confirms, quorum replication, nor Single Active Consumer with async handlers automatically guarantees business commit order.

To achieve correctness across multiple Java/Spring AMQP consumers, define the **business ordering scope**, allocate **versions at the source**, preserve **per-key ordered publishing**, choose **serial processing/sharding** where needed, and always enforce **idempotency + version invariants inside transactions**. Treat retries, dead-lettering, redeliveries, and failovers as normal operating events so the system **neither loses events nor applies them out of order**, rather than treating them as rare anomalies.

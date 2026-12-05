# How Requeue, Redelivery, Priority, and Retry Alter Ordering

> **Chapter:** Ordering and Concurrency  
> **Module:** SPRING_AMQP — integrating RabbitMQ with Spring AMQP via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; practicing message routing, delivery confirmations, retries, dead-lettering, transactions, and observability to build reliable asynchronous processing.
>
> **Focus:** Why can messages sent in A → B → C order succeed in B → C → A order? Distinguish *enqueue*, *delivery*, *processing start*, and *business completion*; then control the impact of `requeue`, `redelivery`, `priority`, and `retry`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the conditions under which RabbitMQ preserves order during publish, enqueue, and delivery dispatch, and the limits introduced by multiple channels, multiple consumers, prefetch, async work, and failures.
2. Explain the differences between `basic.reject(requeue=true)`, `basic.nack(..., requeue=true)`, redelivery after disconnect, and republishing to a retry queue.
3. Analyze why a priority queue allows higher-priority messages to overtake earlier messages, and why priority cannot reclaim deliveries already at a consumer.
4. Compare in-listener retries with delayed retries via exchanges/queues/DLXs and their impact on ordering.
5. Configure Spring AMQP to investigate order-altering scenarios; choose sensible `concurrency`, `prefetch`, single active consumer, retry limits, and DLQs.
6. Design ordered processing **per business entity** using `aggregateId`, `sequence/version`, idempotency, error handling, and reconciliation.

## 2. "Order" Has Multiple Meanings

Suppose a producer emits three events for the same order:

| Event | Content | Order Version |
|---|---|---:|
| A | `OrderCreated` | 1 |
| B | `OrderPaid` | 2 |
| C | `OrderShipped` | 3 |

The business logic needs to apply A, then B, then C. However, at least **five milestones** must be distinguished:

| Milestone | Meaning | Signals to Measure |
|---|---|---|
| **Publish order** | Order in which the producer sends publish commands over a channel | `eventId`, `aggregateId`, `sequence`, publish logs |
| **Enqueue order** | Order in which the broker places messages into each queue after routing | Queue entry order, producer/broker trace |
| **Delivery order** | Order in which the broker sends deliveries to consumers | Handler timestamp/sequence, consumer tag |
| **Processing start order** | Order in which the application begins processing | Structured log at handler entry |
| **Completion/commit order** | Order in which business effects finish and transactions commit | DB version, processing result, ack |

**Queue FIFO does not automatically mean FIFO completion at the database.** With two consumers, A may be delivered before B while B finishes faster. Even if the broker delivers in order, an application using thread pools, `CompletableFuture`, or unawaited coroutines can still invert output order.

### 2.1. RabbitMQ's Baseline FIFO Conditions

RabbitMQ normally enqueues messages published from **a single channel** in publish order into each routed queue. With **multiple channels/connections**, publish commands can interleave, so global order cannot be inferred solely from producer log timestamps.

On a standard queue, the broker dispatches initial deliveries in enqueue order. Factors such as **multiple consumers, redelivery, and priority** alter the order observed by the application. One message can be delivered first yet acked later; a queue does not force all side effects to finish in order.

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as FIFO Queue
    participant C1 as Consumer 1
    participant C2 as Consumer 2
    P->>Q: A (seq=1)
    P->>Q: B (seq=2)
    Q->>C1: Deliver A
    Q->>C2: Deliver B
    C2->>C2: B finishes fast
    C2-->>Q: ACK B
    C1->>C1: A finishes slow
    C1-->>Q: ACK A
    Note over C1,C2: Commit order can be B then A
```

In business design, always clarify whether you need **delivery order**, **side-effect execution order**, or **per-`aggregateId` order**. Enforcing a single total order across millions of unrelated events needlessly degrades throughput; many systems only need independent ordering per order or account.

## 3. How Does Requeue Alter Ordering?

`requeue` means the broker returns an unacked delivery to a state eligible for redelivery. There are three common cases:

- Consumer explicitly sends `basic.reject(deliveryTag, true)`.
- Consumer sends `basic.nack(deliveryTag, false, true)` (second argument is `multiple`, third argument is `requeue`).
- Consumer loses its channel/connection while holding unacked deliveries; the broker automatically returns those deliveries for redelivery.

### 3.1. "Requeue to Original Position If Possible" Is Not an Absolute FIFO Guarantee

RabbitMQ attempts to place a requeued message back into its **original position** when possible. When multiple consumers are consuming or acking concurrently, the old position may no longer exist; the message is placed closer to the head of the queue per the broker's algorithm. Therefore, you cannot rely on `requeue=true` to reproduce the exact initial enqueue order.

Illustrative example with two consumers and `prefetch=1`:

```text
Time           Consumer-1                Consumer-2
--------------------------------------------------------------
t0            receives A (seq=1)         receives B (seq=2)
t1            A fails, NACK requeue      B succeeds
t2            broker re-places A         ACK B
t3            A is redelivered           receives C (seq=3)
t4            A succeeds                 C may have committed earlier

Publish order:     A, B, C
Completion order:  B, A, C (or B, C, A; depends on timing)
```

This is a **possible timeline**, not an invariant sequence RabbitMQ always produces. What is certain is that once unacked deliveries, concurrent consumers, and requeues are involved, **business outcome cannot be inferred from publish order alone**.

### 3.2. Immediate Requeue Can Create a Hot Loop

If the database is experiencing an outage and all consumers immediately `nack(requeue=true)`, the broker can redeliver A instantaneously, whereupon A is nacked again. This tight loop wastes CPU, network bandwidth, and delivery capacity; rapid redeliveries also give downstream systems no time to recover.

```mermaid
flowchart LR
    Q[Work queue] --> C[Consumer]
    C -->|Transient error| N{requeue=true?}
    N -->|Yes| Q
    N -->|No, has DLX| DL[DLX / DLQ]
    N -->|No DLX| X[Discard]
```

Retry limits, backoff, and a path to a DLQ are mandatory parts of an error-handling policy. **Do not treat `requeue=true` as a delay mechanism**: it simply returns the message to the queue without scheduling a retry delay.

### 3.3. `basic.reject` and `basic.nack`

| AMQP Command | Effect | Ordering Risk |
|---|---|---|
| `basic.reject(tag, true)` | Requeue one delivery | Delivery can reappear and interleave with other messages. |
| `basic.reject(tag, false)` | Do not requeue; dead-letter if DLX exists | Keeps failed message out of the work queue immediately; if replayed later, processing occurs late. |
| `basic.nack(tag, false, true)` | Nack one delivery and requeue | Similar to reject with requeue, plus batch nack capability. |
| `basic.nack(tag, true, true)` | Batch nack unacked deliveries on the same channel up to `tag` | Multiple messages return at once, making processing order harder to predict. |
| `basic.ack(tag, false)` | Confirm delivery processed | Message no longer needs redelivery from this delivery; does not guarantee other consumers' side effects finish after it. |

For quorum queues, how the broker tracks `delivery-count`/`delivery-limit` also depends on settlement mode and broker version. Modern RabbitMQ, for instance, distinguishes single-delivery reject/nack from batch nack; **do not** assume a fixed rule like "every nack increments retry count" across every configuration. Check documentation for your exact version and test empirically.

## 4. Redelivery: A Second Delivery Differs from a Fresh Publish

**Redelivery** means the broker re-dispatches a message that was previously delivered but not successfully acked according to broker state. It can occur after `requeue=true`, consumer crash, channel close, or connection loss. The new delivery may go to **a different consumer**.

### 4.1. Useful Metadata

| Field | Source | How to Interpret |
|---|---|---|
| `MessageProperties.isRedelivered()` | Broker sends AMQP `redelivered`, mapped by Spring AMQP | `true` means the broker knows the message is being redelivered; **not** an attempt count. |
| `deliveryTag` | Broker on receiving channel | Identifies a delivery for ack/nack **within that channel**; unstable across redeliveries. |
| `messageId` | Producer/transport property | Can survive redelivery; **does not** replace business `eventId` unless producer guarantees uniqueness. |
| `eventId`, `aggregateId`, `sequence` | Business message contract | Used for idempotency, order control, and auditing. |
| `x-death` | Added by broker on dead-lettering | Dead-letter history per queue/reason; does not count direct requeues. |
| `x-delivery-count` | Quorum queues in supporting versions | Relates to failed delivery attempts per broker rules; differs from total application handler invocations. |

**Note:** `redelivered=false` does not prove "this business event was never processed"; a producer or replay job might publish **a new message** carrying the same `eventId`. Nor should `x-death.count` be treated as the Spring Retry attempt count, because multiple in-place retries can occur within **one** delivery without dead-lettering.

### 4.2. Example Logging to Observe Ordering

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderDeliveryObserver {

    @RabbitListener(
        queues = "orders.observer.q",
        containerFactory = "observerListenerContainerFactory"
    )
    public void onMessage(Message raw) {
        var p = raw.getMessageProperties();
        String body = new String(raw.getBody(), StandardCharsets.UTF_8);

        // Demo: replace with a structured logger in production.
        System.out.printf(
            "messageId=%s redelivered=%s tag=%d consumer=%s body=%s%n",
            p.getMessageId(),
            p.isRedelivered(),
            p.getDeliveryTag(),
            p.getConsumerTag(),
            body
        );
    }
}
```

This snippet is strictly for observation, assuming `orders.observer.q` and the observer factory are already declared. Do not dump full sensitive payloads into production logs; log `eventId`, `sequence`, consumer tag, processing outcome, and trace/correlation IDs. With a listener using the container's automatic acknowledgement mode, returning normally typically produces an ack per container policy.

### 4.3. When ACK Is Lost After DB Commit

```text
1. Consumer receives OrderPaid(eventId=E2, sequence=2).
2. Consumer commits DB successfully.
3. RabbitMQ connection drops before broker receives basic.ack.
4. Broker redelivers E2 (redelivered=true).
5. If consumer debits funds/points again, side effects duplicate.
```

The solution is an idempotent consumer keyed by `eventId`, explicit transactions, and business state checks. Retry/redelivery **does not guarantee exactly-once**; if side effects occur outside the database, the downstream target also needs idempotency keys or compensation.

## 5. Priority Changes Message Selection Order

With a priority queue, a message arriving later with higher priority can be delivered **before** lower-priority messages still waiting in the queue.

| Message | Enqueue Order | Priority | Possible Delivery Order When All Are Waiting |
|---|---:|---:|---:|
| A | 1 | 1 | 3 |
| B | 2 | 5 | 1 |
| C | 3 | 3 | 2 |

```mermaid
flowchart LR
    P[Producer A:1, B:5, C:3] --> Q[Priority queue]
    Q -->|B, then C, then A when backlog waits| R[Consumer]
```

This example assumes all three messages are already in the queue **before the consumer begins receiving**. If the queue is empty and the consumer receives A right away, B arriving later—even with higher priority—**cannot recall A while A is in progress**. Priority alters selection among **undelivered** messages; it never preempts an unacked delivery.

### 5.1. **Message** Priority vs. **Consumer** Priority

- **Message priority:** the `priority` property attached by the producer; the broker considers it when dispatching queued messages.
- **Consumer priority:** prioritizes which consumer gets work from the broker when multiple consumers subscribe to the same queue; it does not make one message higher priority than another.

Do not use consumer priority configuration as a solution for ordering events by `orderId`.

### 5.2. Classic Queues and Quorum Queues Have Different Rules

**Classic queues:** To enable priority, declare `x-max-priority` when creating the queue; e.g., `QueueBuilder.durable("orders.priority.q").maxPriority(5).build()`. RabbitMQ recommends a small number of levels (typically 1–5) because many levels consume extra CPU/memory. Messages without a priority default to level 0; priorities exceeding the max are capped to the queue's max.

**Quorum queues:** Priority support **depends on the RabbitMQ version**. Per current RabbitMQ documentation, starting in **RabbitMQ 4.3**, quorum queues support **strict message priorities 0–31** without needing `x-max-priority`; versions prior to 4.3 used different bucketing/dispatch rules, so classic queue behavior cannot be assumed across all quorum queues. Quorum requeue also has specific rules for returned messages; consult the docs for **the exact broker version you run**.

Changing `x-max-priority` on an existing classic queue is not a simple dynamic change via a Spring bean: queue arguments are fixed at creation time. Changing it requires planning a topology/data migration; never redeclare a queue with mismatched arguments while it holds messages.

### 5.3. Prefetch Affects Observed Priority

Suppose a consumer has `prefetch=100` and the broker has already pushed 100 low-priority messages into the unacked state. A high-priority message arriving afterwards **cannot cut ahead of the 100 deliveries already sent to the client**. Lowering prefetch gives the broker more opportunities to pick from the backlog when high-priority messages arrive, trading off throughput.

If business ordering is a strict invariant, avoid using priority on the same queue holding causally dependent events. If prioritizing independent work classes, consider splitting queues by SLA rather than mixing causally ordered events.

## 6. Retry: Three Mechanisms, Three Ordering Impacts

| Strategy | Where Does the Failed Message Sit While Waiting? | Can Later Messages Overtake It? | Risks |
|---|---|---|---|
| **In-listener retry** (Spring Retry interceptor/backoff) | Delivery stays with the consumer, unacked | For **one sequential consumer**: the same consumer has not pulled the next message yet, so overtaking is unlikely; multiple consumers still run in parallel | Holds resources, raises latency, crash triggers redelivery. |
| **Nack with requeue=true** | Returned to work queue, ready for redelivery | **Yes**, depending on consumers/prefetch and timing | Hot loop, order inversion, no backoff. |
| **Retry queue/TTL/DLX or broker delay** | Leaves work queue, waits for retry condition, then returns | **Yes, often intentionally**: B/C keep going while A waits | A can return after B/C, requiring dependency/sequence handling. |

### 6.1. In-Place Retry in Spring AMQP

In Spring AMQP, you can attach a `RetryOperationsInterceptor` to the listener container. With **stateless retry**, the same listener invocation is retried several times before the recoverer acts. For a synchronous listener, one consumer, `prefetch=1`, and no detached async work, A normally holds the consumer during retries before the listener moves on to B.

However, not every application fits stateless retry: when an external transaction must roll back between attempts, **stateful retry** may be needed; in that mode, the message can return to the broker and be redelivered, still altering order. Stateful retry also requires a reliable message identity key (`messageId` or `MessageKeyGenerator`).

**Distinguish attempt counts:** `maxRetries(2)` in the illustrative builder means **two additional retries** after the initial attempt under that retry mechanism, not "broker requeue twice." In-handler retries do not necessarily increment `x-death`, `redelivered`, or broker `delivery-count`.

### 6.2. Retry via a Delay Queue

Suppose A encounters a transient error and is sent to a 10-second TTL retry queue; the worker continues processing B then C. Once the TTL expires, the broker dead-letters A back to the work exchange/queue:

```mermaid
sequenceDiagram
    participant Q as Work queue
    participant C as Consumer
    participant R as Retry queue TTL 10s
    Q->>C: A(seq=1)
    C->>R: Publish A for retry, confirm publish before ack A
    Q->>C: B(seq=2)
    C-->>Q: ACK B
    Q->>C: C(seq=3)
    C-->>Q: ACK C
    Note over R: A's TTL expires
    R->>Q: DLX routes A back
    Q->>C: A(seq=1) redelivered via new path
```

Here, B and C **can finish before A** even with a single active consumer. Do not think of delayed retry as "pausing in place and waiting"; the message leaves the work queue and is later re-enqueued, becoming a fresh queue entry.

With the TTL/DLX model:

- Bindings must connect work/retry/dead-letter exchanges and their queues; a missing binding causes messages to miss their destination.
- Queue TTL is not a high-precision timer. With per-message TTL in a queue, an expired message may only be dropped when it reaches the head of the queue, risking head-of-line blocking. Separate queues per delay tier make control easier.
- Avoid an infinite `work → retry → work` cycle. Cap attempts and dead-letter/quarantine once the retry budget is exhausted.
- If the consumer **republishes** A to the retry exchange and then acks A on the work queue, it must verify publisher confirms and mandatory returns (on the publishing channel) **before acking the source**. Acking A before the publish is confirmed can lose A on disconnect. If publish succeeds but source ack fails, duplicates can still happen.
- Quorum queues in newer RabbitMQ versions also offer direct delayed retry mechanisms; check version docs before choosing TTL/DLX.

### 6.3. Republishing Is Not Broker Requeue

When an application reads A from a DLQ or retry staging queue and **publishes a new message** back to the work exchange, the broker treats it as a fresh enqueue. `redelivered` on the new delivery may be `false`, even though the business `eventId` belongs to A that failed earlier.

To measure total processing attempts across republishes, use custom metadata/audit fields such as `eventId`, `retry-attempt`, `replay-batch-id`, and `first-failed-at`. On modern RabbitMQ, do not arbitrarily overwrite broker-owned headers like `x-death` to fake history; the broker enforces its own rules on those headers.

## 7. Spring AMQP Hands-On: Topology, Producer, Consumer

The examples below target **Spring Boot 3.x + Spring AMQP 3.x + RabbitMQ AMQP 0.9.1** in Java. Classes can be placed in separate files within the same package. The goal is to observe order inversion, not to deploy a complete production application.

### 7.1. Declaring Work Queue, Retry Queue, and DLQ

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

final class FlowAmqp {
    static final String WORK_X = "orders.flow.x";
    static final String WORK_Q = "orders.flow.q";
    static final String WORK_KEY = "order.event";
    static final String RETRY_X = "orders.retry.x";
    static final String RETRY_Q = "orders.retry.10s.q";
    static final String RETRY_KEY = "order.retry";
    static final String DEAD_X = "orders.dead.x";
    static final String DEAD_Q = "orders.dead.q";
    static final String DEAD_KEY = "order.failed";
    private FlowAmqp() {}
}

@Configuration
class FlowTopology {
    @Bean
    Declarables flowBindings() {
        var workExchange = new DirectExchange(FlowAmqp.WORK_X, true, false);
        var retryExchange = new DirectExchange(FlowAmqp.RETRY_X, true, false);
        var deadExchange = new DirectExchange(FlowAmqp.DEAD_X, true, false);

        Queue workQueue = QueueBuilder.durable(FlowAmqp.WORK_Q)
            .singleActiveConsumer()
            .deadLetterExchange(FlowAmqp.DEAD_X)
            .deadLetterRoutingKey(FlowAmqp.DEAD_KEY)
            .build();

        Queue retryQueue = QueueBuilder.durable(FlowAmqp.RETRY_Q)
            .ttl(10_000)
            .deadLetterExchange(FlowAmqp.WORK_X)
            .deadLetterRoutingKey(FlowAmqp.WORK_KEY)
            .build();

        Queue deadQueue = QueueBuilder.durable(FlowAmqp.DEAD_Q).build();

        return new Declarables(
            workExchange, retryExchange, deadExchange,
            workQueue, retryQueue, deadQueue,
            BindingBuilder.bind(workQueue).to(workExchange)
                .with(FlowAmqp.WORK_KEY),
            BindingBuilder.bind(retryQueue).to(retryExchange)
                .with(FlowAmqp.RETRY_KEY),
            BindingBuilder.bind(deadQueue).to(deadExchange)
                .with(FlowAmqp.DEAD_KEY)
        );
    }
}
```

Boundaries:

- `x-single-active-consumer` ensures at most **one active consumer** receives deliveries from the work queue at a time, even with multiple consumers registered. It helps with ordering and failover, yet a retry queue can still bring A back behind B/C.
- `workQueue` has a DLX pointing to the DLQ, so messages rejected with `requeue=false` go to `orders.dead.q` if routing is wired. `retryQueue` has a TTL and a DLX back to the work exchange; **those are two separate paths**.
- The retry queue example declares topology only. Moving messages into the retry queue requires a **confirmed publisher/recoverer** or suitable broker feature; by default, rejecting on the work queue in this setup routes **to the DLQ**, not automatically to the retry queue.
- In production, consider RabbitMQ policies rather than hardcoding many `x-argument` settings on existing queues. Do not redeclare an existing queue with different arguments expecting the broker to update it automatically.

### 7.2. Producer Carrying aggregateId, sequence, and priority

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class OrderEventPublisher {
    private final RabbitTemplate rabbit;

    public OrderEventPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void send(
        String aggregateId,
        String eventId,
        long sequence,
        int priority,
        String body
    ) {
        rabbit.convertAndSend(
            FlowAmqp.WORK_X,
            FlowAmqp.WORK_KEY,
            body,
            message -> {
                var properties = message.getMessageProperties();
                properties.setMessageId(eventId);
                properties.setHeader("event-id", eventId);
                properties.setHeader("aggregate-id", aggregateId);
                properties.setHeader("sequence", sequence);
                properties.setPriority(priority);
                return message;
            }
        );
    }
}
```

In the **regular work queue** from Section 7.1, `priority` is merely metadata: the classic queue does not have `x-max-priority` enabled, so message prioritization does not occur. To test priority specifically on a **classic queue**, create a **new** queue:

```java
@Bean
org.springframework.amqp.core.Queue classicPriorityQueue() {
    return QueueBuilder.durable("orders.priority.demo.q")
        .maxPriority(5)  // x-max-priority, applies to classic queues
        .build();
}
```

Then bind this test queue to a suitable exchange and publish A(priority=1), B(priority=5), C(priority=3) with no consumer running; once the consumer starts, observe delivery by priority. When testing quorum queues, use the parameters and expectations for your exact RabbitMQ version; do not assume all quorum versions share identical priority semantics.

### 7.3. Container for Ordering Experiments

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class FlowListenerConfig {
    @Bean("orderedListenerContainerFactory")
    SimpleRabbitListenerContainerFactory orderedFactory(
        ConnectionFactory connectionFactory
    ) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

This is the **baseline** for observing an ordered flow: one consumer, one outstanding delivery, and no automatic requeue when the handler throws. If the business workload requires high throughput, scale via partitions/aggregates rather than raising concurrency on the same queue while still expecting global commit order.

### 7.4. Consumer Logging Order and Classifying Errors

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.support.AmqpRejectAndDontRequeueException;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {
    private final OrderedOrderService service;

    public OrderEventListener(OrderedOrderService service) {
        this.service = service;
    }

    @RabbitListener(
        queues = FlowAmqp.WORK_Q,
        containerFactory = "orderedListenerContainerFactory"
    )
    public void onMessage(Message raw) {
        var props = raw.getMessageProperties();
        String aggregateId = (String) props.getHeaders().get("aggregate-id");
        Object seqRaw = props.getHeaders().get("sequence");
        String eventId = (String) props.getHeaders().get("event-id");

        if (aggregateId == null || eventId == null ||
            !(seqRaw instanceof Number)) {
            throw new AmqpRejectAndDontRequeueException(
                "Missing event metadata"
            );
        }

        long sequence = ((Number) seqRaw).longValue();
        System.out.printf(
            "START aggregate=%s seq=%d redelivered=%s tag=%d%n",
            aggregateId, sequence,
            props.isRedelivered(), props.getDeliveryTag()
        );

        // Business service must validate version and idempotency in DB.
        service.apply(eventId, aggregateId, sequence, raw.getBody());

        System.out.printf(
            "DONE aggregate=%s seq=%d%n",
            aggregateId, sequence
        );
    }
}
```

`OrderedOrderService` is a business abstraction to implement per Section 9. The listener uses the container's default ack mode (AUTO): when the handler returns normally, the container acks; when an unhandled exception escapes, the container applies `defaultRequeueRejected(false)`. **Never catch an exception and return normally** if the message needs to be retried or dead-lettered.

With `prefetch=1` and one synchronous consumer, the happy-path experiment should show A → B → C. Switch to multiple active consumers on a queue **without single-active-consumer**, increase prefetch, or send A to a retry queue to observe alternative orderings.

## 8. Using Spring Retry to Handle Errors Before Moving to Another Delivery

Varying the container from Section 7: swap in a factory configured with a **synchronous** retry interceptor that retries up to 2 extra times inside the listener before rejecting to the DLQ once retries are exhausted:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class BoundedRetryListenerConfig {
    @Bean("boundedRetryListenerContainerFactory")
    SimpleRabbitListenerContainerFactory boundedRetryFactory(
        ConnectionFactory connectionFactory
    ) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        factory.setDefaultRequeueRejected(false);
        factory.setAdviceChain(
            RetryInterceptorBuilder.stateless()
                .maxRetries(2)
                .backOffOptions(500, 2.0, 2_000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build()
        );
        return factory;
    }
}
```

Attach this factory to `@RabbitListener` when running the corresponding experiment. Values `500 ms`, multiplier `2.0`, and max `2,000 ms` are illustrative. When retrying within the same listener invocation, A occupies the slot; a single consumer normally does not move on to B until A's retries conclude (either succeeding or invoking the recoverer). This trades throughput/latency to reduce the chance of B overtaking A **inside one synchronous consumer**.

**Transaction warning:** Stateless retry is straightforward when there is no external transaction to roll back. With a transaction manager or processing that must roll back via the broker between attempts, consult the **stateful retry** guide; that mode can redeliver and lose order. A retry interceptor does not automatically synchronize transactions between RabbitMQ and the database, nor does it prevent duplicate side effects. Specifically verify async/`suspend`/`CompletableFuture` listeners separately, because synchronous retry advice may not observe failures occurring after the handler returns.

### 8.1. Manually NACKing to Observe Impact: For Experiments Only

The snippet below demonstrates direct broker requeue. **This is an anti-pattern for persistent errors**, not a production configuration:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "orders.requeue.demo.q", ackMode = "MANUAL")
public void demoRequeue(Message raw, Channel channel) throws IOException {
    long tag = raw.getMessageProperties().getDeliveryTag();

    if (isTemporaryFailure(raw)) {
        channel.basicNack(tag, false, true); // requeue immediately, no delay
        return;
    }
    processIdempotently(raw);
    channel.basicAck(tag, false);
}
```

`isTemporaryFailure` and `processIdempotently` are illustrative helper methods you implement; the demo queue must be declared separately. With manual ack, if business processing throws before acking, the application must handle the delivery explicitly to avoid leaving unacked messages hanging until channel closure. In real applications, prefer bounded/backoff retries or routing messages to a DLQ/quarantine with a repair-and-replay workflow.

## 9. When Strict Per-Entity Ordering Is Mandatory

**Do not rely solely on queue position.** If events for `orderId=O-123` must be applied in versions 1, 2, 3, embed ordering rules into the business data:

```json
{
  "eventId": "evt-order-123-v2",
  "aggregateId": "O-123",
  "sequence": 2,
  "eventType": "OrderPaid",
  "occurredAt": "2026-11-26T02:00:00Z"
}
```

### 9.1. Three Minimum Rules

1. **Idempotency:** each `eventId` is applied at most once. If the broker redelivers or a replay tool republishes the same eventId, side effects are not repeated.
2. **Expected sequence:** apply a new event only when `sequence == currentVersion + 1`; older versions must be classified as duplicate/stale, and versions jumping ahead by more than one represent a **gap** to hold/reconcile.
3. **Atomic update:** update the version alongside business state changes inside **one database transaction** (or an equivalent consistency mechanism), preventing two consumers from passing the same version check concurrently.

SQL example assuming the state table already has a row for the aggregate:

```sql
CREATE TABLE order_projection (
    order_id VARCHAR(64) PRIMARY KEY,
    version BIGINT NOT NULL,
    state VARCHAR(32) NOT NULL
);

-- Example updating one event seq=:seq with optimistic concurrency.
UPDATE order_projection
SET version = :seq, state = :newState
WHERE order_id = :orderId
  AND version = (:seq - 1);
```

If affected rows equals 0, **never assume by default** that it means "already processed." Query the state inside a suitable transaction and distinguish:

- `currentVersion >= seq`: event may be duplicate/stale; verify `eventId` and current state before ignoring.
- `currentVersion < seq - 1`: a prior version is missing; **do not overwrite state with a later event**.
- Aggregate does not exist: entity-creation event may be missing, routing may be wrong, or business data is invalid; route to investigation.

Do not handle gaps by **blocking indefinitely** on a single consumer waiting for the old event, because the old event might sit **behind** the newer message or in a retry queue. Park prerequisite-missing messages in a stateful, deadline-tracked store so the rest of the stream can progress; when the missing version arrives, trigger controlled reprocessing.

### 9.2. Partitioning by aggregateId for Both Speed and Order

One queue/consumer for the whole system is simple to reason about but can become a bottleneck. Often you can partition by `aggregateId`:

```text
          orderId -> consistent partition
O-101  ----------------------------> queue-0 (SAC, prefetch=1)
O-102  ----------------------------> queue-1 (SAC, prefetch=1)
O-103  ----------------------------> queue-2 (SAC, prefetch=1)
O-104  ----------------------------> queue-0 (SAC, prefetch=1)
```

Events with the same `aggregateId` must route deterministically to the same partition. You can use producer-side routing or the **consistent-hash exchange plugin** if installed and configured properly; this is not a built-in default on every broker. Each partition uses one active consumer, and the service still validates `sequence` to handle redeliveries, delayed retries, and multi-source publishing.

Do not resize partition counts arbitrarily without a migration plan, because `aggregateId → partition` mappings can change, causing the same aggregate to be processed concurrently from two queues. Checkpoints/hand-offs may be needed during rebalancing.

### 9.3. If System-Wide Total Order Must Be Enforced

For requirements to audit/replay all events by an immutable offset, consider **append-only log/stream** technologies with offsets and consumer checkpoints; RabbitMQ Streams is an option within the RabbitMQ ecosystem. Standard queues with requeue/priority/retry are not designed for replaying an entire log in strict total order.

Even with streams, the application must still govern commit order if processing multiple offsets in parallel; offset order alone does not enforce side-effect order.

## 10. Recommended Experiments

Test on **dedicated** queues using payloads carrying `eventId`, `aggregateId`, `sequence`, logging `START`, `COMMIT`, `ACK`, and enough metadata to distinguish multiple deliveries of the same event.

| Experiment | Configuration / Action | Expected Observation |
|---|---|---|
| **A. Baseline FIFO** | One producer channel; one consumer; prefetch=1; no retry/priority | Starts/completes A → B → C when synchronous and error-free. |
| **B. Competing consumers** | Two active consumers on a queue without SAC; A is slow, B is fast | Broker may deliver A before B, yet B commits before A. |
| **C. Requeue** | A fails then `nack(requeue=true)`, B/C continue processing | A is redelivered; completion A → B → C cannot be assumed. |
| **D. Consumer crash** | A processes/commits DB, then channel closes before ack | A can redeliver; idempotency blocks duplicate side effects. |
| **E. Classic priority** | New queue `x-max-priority=5`, send A:1, B:5, C:3 before starting consumer | Can observe B → C → A; a message already sent to a consumer is not reclaimed. |
| **F. High prefetch** | One consumer prefetch=50; send low-priority backlog first, then high-priority message | High priority may wait behind already unacked deliveries. |
| **G. In-place retry** | One consumer prefetch=1; retry interceptor with backoff | A holds the slot during retry; B is not handled by this consumer until A finishes/recovers. |
| **H. TTL retry queue** | A goes to 10s retry, B/C continue; A returns | B/C can commit before A; A does not return to its original enqueue slot. |
| **I. Gap detection** | Send seq=3 before seq=2 for the same aggregate | DB rejects seq=3 while currentVersion=1; message is parked/investigated. |
| **J. Replay/duplicate** | Republish same eventId with a new messageId | Consumer skips duplicate effect; audit still records new delivery. |

### 10.1. Collecting Meaningful Results

Record at three places:

1. **Producer:** `eventId`, `aggregateId`, `sequence`, publish timestamp, and channel/connection if debugging.
2. **Consumer:** `eventId`, `deliveryTag`, `redelivered`, consumer tag, `startTime`, `commitTime`, `ackResult`.
3. **Database:** final version, `processed_events`/inbox marker, and all business side effects.

Compare three distinct orders: publish, handler start, and commit. Do not conclude "RabbitMQ ordered things wrong" just because logs from two threads interleaved or timestamps across unsynchronized hosts differed.

### 10.2. Case Study Exercise

A shipping event queue contains A(version=10), B(11), C(12). A hits an HTTP 503 and goes to a 30-second retry queue; B and C finish first. After 30 seconds A returns.

Answer:

1. Why is `singleActiveConsumer=true` on the work queue still **insufficient** to preserve completion order 10 → 11 → 12?
2. If the database already saved version 12, what happens when A version 10 returns? Should A's payload be applied over the newer state?
3. If business rules require every transition in order, how do you park B and C waiting for A without blocking the consumer indefinitely?
4. Would you use `eventId` or `deliveryTag` to deduplicate, and why?
5. If A committed successfully before the ack was lost and now redelivers, what must be checked before calling the external API again?

**Solution hint:** use version/expected sequence in the DB, inbox/deduplication, and a deadline-bounded parking/rehydration mechanism. For stale events, skip or reconcile per business contract; never overwrite newer state just because a message was just delivered.

## 11. Observability and Operations

| Metric / Log | Notable Signal | Action |
|---|---|---|
| `messages_ready`, `messages_unacknowledged` | Growing backlog or many held deliveries | Inspect prefetch, consumer count, downstream latency. |
| Redelivery rate / `redelivered` | Rising requeues, consumer crashes, or ack failures | Find recurring eventIds and root causes of retries. |
| Nack/reject rate | High handler failure rate | Review exception classes, retry budget, and DLQ. |
| Message age in retry/DLQ | Stuck messages, SLA breaches | Classify root causes and execute approved replay workflow. |
| Time-to-commit p95/p99 | Slow messages causing completion inversion | Bound concurrent I/O and optimize downstream. |
| Sequence gaps/stale events | Events arriving at unexpected versions | Trigger parking, timeout handling, and reconciliation. |
| Rejected duplicate events | Broker redelivery/replay or producer retry | Verify idempotency while preserving audit records. |
| Priority distribution and aging | Low-priority starvation | Rebalance priority levels, split queues, add aging controls. |

Exact metric names depend on RabbitMQ Management/Prometheus, Micrometer, and application instrumentation; do not assume the broker exposes every metric above verbatim. `eventId` has high cardinality, so place it in **structured logs/traces**, not metric labels. Consider cardinality for `aggregateId` as well.

When tuning `prefetch`/`concurrency` for throughput, measure **correctness** simultaneously via sequence gap rate, duplicate side effects, and business state integrity. A faster system that transitions order states out of order fails requirements.

## 12. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "RabbitMQ is FIFO, so the service always processes A before B." | Enqueue/delivery FIFO differs from completion order under concurrency, failures, or redelivery. |
| "`requeue=true` puts the message at the back of the queue." | RabbitMQ tries to restore the original position if possible, otherwise near the front; back-of-queue is never promised. |
| "`requeue=true` preserves original order." | In practice, concurrency and in-flight deliveries can alter order. |
| "`redelivered=false` means it was never processed by business logic." | Producers/replays can publish a new message carrying the same `eventId`. |
| "`x-death.count` is the total retry count." | It only counts broker dead-letter cycles; in-place retries and requeues are typically not represented that way. |
| "High priority cuts in immediately even while consumers are busy." | Priority selects among queued messages; it does not revoke unacked deliveries. |
| "Increasing `prefetch` only makes things faster." | Increases in-flight deliveries and weakens observable strict ordering and priority effectiveness. |
| "Single active consumer solves every out-of-order case." | Cannot preserve order across delayed retries, detached async code, or multiple publish sources. |
| "TTL retry preserves original order." | The message leaves the work queue, returns later, and can be overtaken by B/C. |
| "Just use message priority equal to business version." | Priority does not replace version/sequence checks and idempotency; higher versions can overtake lower ones. |
| "Simply never nacking achieves exactly-once." | Connections can drop before ack; transactions can commit while messages still redeliver. |

## 13. Key Takeaways and References

Order as seen by the producer, broker, and consumer are distinct concepts. **Requeue/redelivery** reintroduces unfinished deliveries, **priority** changes selection among queued messages, and **retry** either holds a consumer slot or routes events through another queue before returning. Together, these break the assumption that publish order always equals business completion order.

With Spring AMQP, start with `@RabbitListener` configured with explicit prefetch/concurrency, bounded retries, a DLQ, and delivery observability. Whenever events have causal relationships, use **`aggregateId` + `sequence` + idempotency + transactions**, combined with single active consumer/partitioning where needed. Treat queue ordering as broker assistance; **final ordering invariants must be enforced at the business layer**.

**Official References:**

- RabbitMQ — Queues, *Message Ordering*: https://www.rabbitmq.com/docs/queues
- RabbitMQ — Consumer Acknowledgements, Negative Acknowledgements, Requeue: https://www.rabbitmq.com/docs/confirms
- RabbitMQ — Priority Support in Queues: https://www.rabbitmq.com/docs/priority
- RabbitMQ — Quorum Queues (priority and delivery limit by version): https://www.rabbitmq.com/docs/quorum-queues
- RabbitMQ — Consumers, Single Active Consumer: https://www.rabbitmq.com/docs/consumers
- RabbitMQ — Time-To-Live and Expiration: https://www.rabbitmq.com/docs/ttl
- RabbitMQ — Dead Letter Exchanges: https://www.rabbitmq.com/docs/dlx
- Spring AMQP — Message Listener Container Configuration: https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html
- Spring AMQP — Resilience, Retry and Recoverers: https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html

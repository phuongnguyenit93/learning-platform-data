# Out-of-Order Processing When Scaling Consumers, Using Retries, or Enabling Priorities

> **Chapter:** Troubleshooting  
> **Technologies:** Spring AMQP, RabbitMQ, Spring Boot, `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, ACK/NACK, retries, and dead-lettering  
> **Focus:** Distinguish **publish -> enqueue -> delivery -> processing/commit** ordering; explain why raising concurrency, changing prefetch, requeueing/retrying, or enabling priorities causes users to observe out-of-order events. Build per-business-key ordering safeguards and a repeatable investigation workflow.

## 1. Scenario: `PAID` Event Processed Before `CREATED`

An ordering system emits three events for the same `orderId=O-42`:

| Expected order | Event | Order sequence | Meaning |
| ---: | --- | ---: | --- |
| 1 | `OrderCreated` | 1 | Creates the order record |
| 2 | `OrderPaid` | 2 | Marks payment complete |
| 3 | `OrderShipped` | 3 | Records shipment |

A publisher uses `RabbitTemplate` to send to direct exchange `orders.events`; a binding with routing key `order.state` routes all events into queue `orders.state`. Initially with one consumer, results always looked right. After scaling `@RabbitListener` from one to four consumers to clear a backlog, the app starts throwing `OrderPaid cannot find order` or final states get overwritten.

This **does not necessarily mean RabbitMQ broke FIFO**. The broker may have delivered in exact order while consumers processed and committed **at different speeds**:

```mermaid
sequenceDiagram
    participant P as RabbitTemplate producer
    participant Q as RabbitMQ queue
    participant C1 as Consumer A
    participant C2 as Consumer B
    participant DB as Business DB

    P->>Q: O-42 seq=1 CREATED
    P->>Q: O-42 seq=2 PAID
    Q->>C1: Deliver seq=1
    Q->>C2: Deliver seq=2
    C1->>C1: Slow DB / retry
    C2->>DB: Commit seq=2 first
    C1->>DB: Commit seq=1 later
    Note over DB: Commit order = 2 then 1
```

**The right diagnostic question:** which ordering invariant was violated, across which boundary, for the **entire queue** or only within **one business key**? Never blame "RabbitMQ scrambled messages" purely from log timestamps across two threads.

### Learning Objectives

After this lesson, you will be able to:

1. State the conditions required for RabbitMQ FIFO and distinguish **delivery order** from **completion/commit order**.
2. Explain how multiple publishers, competing consumers, prefetch, retries, requeues, DLXs, and priorities affect ordering.
3. Configure `SimpleRabbitListenerContainerFactory` and Single Active Consumer (SAC) for sequential flows.
4. Design **per-key ordering** using partitioned queues and database `sequence/version` guards.
5. Distinguish **message priority** from **consumer priority**, including differences across classic and quorum queues by RabbitMQ version.
6. Build deterministic reproduction tests, trace evidence logs, and a safe production remediation runbook for out-of-order incidents.

## 2. Four Kinds of "Order" That Must Never Be Equated

A RabbitMQ queue exhibits FIFO properties under specific conditions, yet applications observe four distinct points:

| Ordering layer | Observable data | What can alter it |
| --- | --- | --- |
| **Publish order** | Order of send calls / AMQP frames reaching the broker | Multiple publishers, multiple connections/channels, app thread scheduling, republishes |
| **Enqueue order** | Order messages enter **one specific queue** | Routing from multiple channels/connections; fanout across multiple queues creates no global total order |
| **Delivery order** | Order the broker dispatches deliveries to one or a group of consumers | Message priority, redelivery/requeue, multiple consumers, and protocols |
| **Processing/commit order** | Order handlers finish, DB commits, or external APIs apply side effects | DB latency, concurrency, async executors, retries/backoff, locks, and timeouts |

RabbitMQ defines a queue as an ordered collection of messages: when published on **one channel**, messages are enqueued in publish order per routed queue. Across **multiple channels or connections**, separate streams interleave. The broker provides no **system-wide total order** across all publishers, exchanges, queues, and transactions.

Even when a broker dequeues strictly FIFO, **a delivery reaching consumer A first** does not guarantee **A commits before consumer B**. This is the single most critical distinction when using `SimpleRabbitListenerContainerFactory.setConcurrentConsumers(...)` or scaling multiple replicas on one queue.

### 2.1. Determine What Level of Business Ordering Is Truly Needed

- **No ordering needed:** independent notifications, idempotent jobs. Scale consumers and retries/DLQs freely.
- **Per-entity/key ordering:** `OrderCreated -> OrderPaid` for the same `orderId`, while `O-42` and `O-43` can run in parallel. This is the most common requirement.
- **Strict queue-wide ordering:** every message must run sequentially. Easier to reason about, yet caps throughput and scalability.
- **Durable ordered audit/replay:** consider RabbitMQ Streams, offsets/partitions, and per-key sequential processing; classic/quorum queues are not immutable replay logs.

Never throttle an entire system down to one consumer simply because **some** events have causal dependencies. Partitioning by key usually achieves a far better balance.

## 3. Three Experiments Proving FIFO Delivery ≠ FIFO Commit

### 3.1. Experiment A: One Publish Channel, Two Consumers with Uneven Latency

```text
Enqueue:       M1 -> M2 -> M3 -> M4
Delivery:      C1:M1, C2:M2, C1:M3, C2:M4  (illustrative)
Finish/commit: C2:M2, C2:M4, C1:M1, C1:M3
```

Consumer A takes 500 ms for M1 while Consumer B takes 10 ms for M2. Even though the queue delivered M1 before M2, B's DB commits and logs appear first. Changing `concurrency=1` to `concurrency=4`, or scaling pods from 1 to 4, **drops any single-stream ordering guarantee**.

### 3.2. Experiment B: Retry/Requeue Causes an Older Message to Reappear Late

```text
Queue:       [M1, M2, M3]
Deliver:     M1 -> consumer A (fails)
             M2 -> consumer B (succeeds)
NACK/requeue M1 -> returned to queue per RabbitMQ mechanics
Process:     M2 completes before M1 retries
```

When a delivery hits `basic.nack(requeue=true)` or a consumer/channel drops with **unacked** deliveries, RabbitMQ requeues them. The broker tries to preserve original queue position when possible, yet under **concurrent deliveries and ACKs**, messages can land near the head or shift; **never rely on a rigid "always goes to tail" or "always stays at head" rule across all versions and queue types**.

If instead of direct requeue, the app routes M1 into a **TTL retry queue** that dead-letters back to the main queue, M2 and M3 process while M1 waits. From a business standpoint, M1 has been **overtaken** even though the retry flow worked as designed for throughput.

### 3.3. Experiment C: Message Priority Intentionally Breaks FIFO

```text
Queued waiting: [A priority=1, B priority=3, C priority=2]
Dispatch when consumer free: B -> C -> A
```

Priority queues are **built** to prioritize messages, naturally breaking FIFO across differing priorities. If A and B belong to **the same order** yet B carries higher priority, B overtakes A. Priority is not an ordering tool; it is an **alternative scheduling policy** that directly conflicts with causal ordering.

**Practical caveat:** if low-priority messages already entered a consumer's **prefetch/unacked** buffer before a high-priority message arrives, the broker cannot yank in-flight messages back to insert the new one. Thus priority also does not guarantee absolute completion times.

## 4. Scaling Consumers and Prefetch: Where to Check First

In Spring AMQP (AMQP 0-9-1), `SimpleMessageListenerContainer` can run multiple consumers. Key properties:

| Property | Meaning | Ordering impact |
| --- | --- | --- |
| `concurrentConsumers` | Initial consumers per container | Multiple consumers can finish out of delivery order |
| `maxConcurrentConsumers` | Dynamic consumer scaling ceiling on Simple container | Can scale consumers up during peak bursts without code changes |
| `prefetchCount` | **Unacked** deliveries the broker may pre-dispatch per consumer under current QoS | High prefetch pulls many messages out of ready before processing |
| `AcknowledgeMode.AUTO` | Container ACKs after listener returns normally (synchronous) | Does not enforce FIFO commits across multiple consumers |
| `AcknowledgeMode.MANUAL` | App calls ACK/NACK on the right delivery/channel | Controls ACK timing, yet easy to ACK early or out of order |
| `AcknowledgeMode.NONE` | Broker marks delivery settled immediately on dispatch | Risks losing jobs on worker crashes; never use to "fix ordering" |

Spring AMQP 2.0+ raised default listener prefetch from 1 to **250** for throughput, and the docs recommend **lowering to 1 for strict ordering**. However, `prefetch=1` **cannot** preserve order if the queue has multiple consumers or if business code hands off to a thread pool and returns immediately. Minimum prerequisites are **one active consumer per partition**, small prefetch, and synchronous processing/ACKing.

**Illustrative load math:** 4 consumers with prefetch 20 can hold up to ~80 unacked deliveries from the queue, even when the app isn't running 80 concurrent DB transactions. Prefetch bounds **in-flight deliveries**, not active threads or transactions.

### 4.1. Single Consumer, Prefetch 1 Configuration for Strict Sequential Queues

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderedListenerConfig {
    @Bean("orderedListenerFactory")
    SimpleRabbitListenerContainerFactory orderedListenerFactory(
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        // Failing messages never requeue forever: requires designed DLX and retry policy.
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

This snippet constrains only **one container in one instance**. Running **three pods** with `orderedListenerFactory` on the same queue still yields **three competing consumers**. To keep multiple standby instances with **one active consumer across the whole queue**, use Single Active Consumer or broker-level coordination.

### 4.2. Never Confuse Callback Order with Database Commit Order

If `@RabbitListener` offloads work to `@Async`/`Executor` and returns immediately under `AUTO` ACK, the container ACKs before the background task commits. That risks both data loss and out-of-order commits:

```java
@RabbitListener(queues = "orders.state")
public void unsafeHandler(String body) {
    // Never do this when ACK-after-commit and orderId ordering are required.
    executor.execute(() -> orderService.apply(body));
}
```

To scale concurrency safely, use partitioned queues, or persist into a **durable handoff** and ACK only after committing the handoff. For framework-supported async listener return types, verify lifecycle/ack mode per version; never assume the container tracks arbitrary background threads.

## 5. Single Active Consumer: One Active Worker, Multiple Standby Workers

RabbitMQ provides **Single Active Consumer (SAC)**: multiple consumers register on the same queue, yet **only one active consumer** receives deliveries at a time; if the active consumer disappears, the broker promotes a standby consumer. This works well for HA/rollouts while avoiding competing dispatch.

### 5.1. Declaring a SAC Queue in Spring AMQP

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderedQueueTopology {
    static final String EXCHANGE = "orders.events";
    static final String QUEUE = "orders.state.0";

    @Bean
    DirectExchange ordersEventsExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Queue orderedStateQueue() {
        return QueueBuilder.durable(QUEUE)
                .withArgument("x-single-active-consumer", true)
                .build();
    }

    @Bean
    Binding orderedStateBinding(DirectExchange ordersEventsExchange,
                                Queue orderedStateQueue) {
        return BindingBuilder.bind(orderedStateQueue)
                .to(ordersEventsExchange)
                .with("state.0");
    }
}
```

`x-single-active-consumer=true` must be set when **declaring the queue**. You cannot safely "enable it later" by redeclaring an existing queue with different arguments: RabbitMQ returns `PRECONDITION_FAILED`. Plan a new queue/consumer cutover/routing migration instead. SAC is not automatically enabled merely by setting `@RabbitListener(concurrency="1")` on each replica.

Listener using the factory from Section 4:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderedStateListener {
    private final OrderSequenceService service;

    public OrderedStateListener(OrderSequenceService service) {
        this.service = service;
    }

    @RabbitListener(id = "order-state-partition-0",
            queues = OrderedQueueTopology.QUEUE,
            containerFactory = "orderedListenerFactory")
    public void consume(String payload) {
        // Lab payload format: "O-42|2|PAID".
        String[] parts = payload.split("\\|", 3);
        if (parts.length != 3) {
            throw new IllegalArgumentException("Malformed order event");
        }
        service.applyInSequence(parts[0],
                Long.parseLong(parts[1]), parts[2]);
    }
}
```

`OrderSequenceService` is an application business service; see Section 9 for sequence guards. **Do not run** another listener concurrently on the same queue during strict ordering tests unless intentionally testing SAC standby/failover. This topology declares only partition `state.0`; multi-key production workloads need full partitioning as in Section 8.

### 5.2. What Does SAC Help With, and What Does It Not?

| SAC provides | SAC does **NOT** guarantee |
| --- | --- |
| Only one consumer receives queue deliveries at a time. | Global publish ordering across multiple channels/producers. |
| Standby consumer takes over when active cancels/disconnects. | Preventing redelivery if DB committed before ACK. |
| Easy one-consumer-per-queue invariant across multiple pods. | Protection against priorities, requeues, async handoffs, or business bugs. |
| Broker-managed failover. | Exactly-once business side effects. |

In some **quorum SAC** setups, a higher-priority consumer can be elected over the current active consumer. Handover still involves unacked deliveries and potential redelivery. Never combine consumer priority with SAC just to "boost message priority."

When very strict ordering is mandatory, inspect shutdown procedures: `basic.cancel` stops new dispatches without erasing already-delivered unacked messages; wait for handlers/ACKs or **close the channel** so RabbitMQ settles unacked items before a new consumer proceeds. RabbitMQ docs cover how to guard ordering across stop/cancel and failure events. Never assume SAC alone preserves strict order across **every crash/requeue**.

## 6. Retries and Requeues: Where Older Events Get Overtaken

Distinguish **in-JVM local retry**, **main-queue requeue**, **retry queue/DLX**, and **republish**:

| Mechanism | Path | Ordering impact |
| --- | --- | --- |
| Local retry with Spring Retry | Same delivery; handler retries before ACK/NACK | With **one synchronous consumer**, later messages wait; with multiple consumers, later ones still run ahead |
| `basic.nack(requeue=true)` | Returns delivery to RabbitMQ for redelivery | Can alter delivery/commit order and spin hot retry loops |
| Channel/connection close while unacked | Broker requeues unacked deliveries | Can reorder and cause duplicate business effects |
| `basic.reject(requeue=false)` / `AmqpRejectAndDontRequeueException` | No direct requeue; dead-letters if DLX exists | Later events keep advancing, breaking per-key continuity while earlier event waits unresolved |
| Retry queue + TTL + DLX | Parks temporarily in delay queue, returns to main queue | Newer events overtake older ones during the delay |
| Republish to another queue | Creates a new delivery with fresh routing | No guarantee of original position in source queue |
| Quorum queue delayed retry (RabbitMQ 4.3+) | Broker delays returned messages per policy/args | Stops hot loops, yet **does not** preserve per-key business order if newer events keep arriving |

For causally dependent workflows, deciding **whether newer events may overtake older ones or must block the partition** matters more than which retry style you pick.

### 6.1. Example Classified Error Handling in `@RabbitListener`

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.ImmediateRequeueAmqpException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "orders.state.0",
        containerFactory = "orderedListenerFactory")
public void applyState(String message) {
    try {
        orderService.apply(message);
    }
    catch (InvalidEventException bad) {
        // Valid only with DLX/quarantine and repair/reconciliation.
        throw new AmqpRejectAndDontRequeueException("Invalid order event", bad);
    }
    catch (TemporaryDatabaseException transientError) {
        // Illustrates requeue policy; never loop infinitely in production.
        throw new ImmediateRequeueAmqpException("Temporary DB outage",
                transientError);
    }
}
```

This is a **logic fragment**, not a complete Java class; `orderService`, `InvalidEventException`, and `TemporaryDatabaseException` belong to your app. Do not register this listener alongside `OrderedStateListener` on a live queue if testing sequentiality: they become competing handlers unless gated by SAC. `AmqpRejectAndDontRequeueException` prevents default requeues; `ImmediateRequeueAmqpException` forces requeue regardless of `defaultRequeueRejected`. Without a DLX, messages rejected with `requeue=false` can be dropped.

### 6.2. Container-Level Retries: Bounded Attempts and Backoff

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;

// Factory bean snippet when error policy requires bounded local retries.
var factory = new SimpleRabbitListenerContainerFactory();
factory.setConnectionFactory(connectionFactory);
factory.setConcurrentConsumers(1);
factory.setPrefetchCount(1);
factory.setAdviceChain(RetryInterceptorBuilder.stateless()
        .maxAttempts(3)
        .backOffOptions(500, 2.0, 2_000)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build());
```

`stateless()` keeps retries **inside the listener invocation** before rejecting, suited to retriable synchronous handlers. `maxAttempts(3)` counts total attempts (including the first) per Spring Retry semantics; timeout numbers are lab values. Once retries exhaust, `RejectAndDontRequeueRecoverer` rejects without direct requeue, so you **must** have a DLQ/quarantine and gap-handling workflow if subsequent events depend on this one.

Stateful retry, transactions, async handlers, and batching carry different semantics: **never swap stateless/stateful retry just "to keep order"** without checking message IDs, transaction boundaries, and broker redeliveries.

### 6.3. Requeue and Poison Messages on Quorum Queues: RabbitMQ 4.3 Differences

In RabbitMQ 4.0+, quorum queues default to `delivery-limit=20` to cap **failed** deliveries and dead-letter past the threshold. However, **RabbitMQ 4.3 changed counting**:

- Before 4.3, `basic.nack(requeue=true)` incremented the delivery-limit counter.
- From 4.3 onward, an **explicit `basic.nack` requeue** counts as a *returned delivery* and **does not increment `delivery-count`** toward the delivery limit; `basic.reject` marks a failure under the new rules.
- `x-delivery-count` and `x-acquired-count` separate failed attempts from consumer assignments; `x-acquired-count` increments even if the app never runs the handler.
- If relying on delivery limits to stop poison loops, **never use infinite `basic.nack(requeue=true)` on RabbitMQ 4.3** expecting the broker to auto-DLQ after 20 tries. Enforce explicit retry budgets or matching fail/reject/delayed-retry mechanisms.

RabbitMQ 4.3 also adds quorum delayed retries via `x-delayed-retry-type`, `x-delayed-retry-min`, and `x-delayed-retry-max` or policies. This is a **version- and queue-type-specific feature**, not universal across all queues. Backoff reduces load yet still lets newer events overtake events waiting for retry. Consult quorum queue docs for your **exact running broker version**, especially when upgrading from 4.2 to 4.3.

## 7. Message Priority Differs from Consumer Priority

Two features share the word "priority" yet operate at **two completely different layers**:

| | **Message priority** | **Consumer priority** |
| --- | --- | --- |
| Where is it set? | `MessageProperties.priority` on publish | `x-priority` in `basic.consume` / consumer arguments |
| What is prioritized? | A queued message waiting for dispatch | One consumer within a competing consumer group |
| Higher value | Message dispatches sooner | Consumer receives deliveries preferentially until blocked |
| FIFO impact | **Intentionally alters** order across priority levels | Does not reorder business messages; shifts target worker, affecting completion order |
| Best suited for | Urgent independent jobs | Preferring stronger/local workers or ordered standby failover |

### 7.1. Classic Priority Queues

On **classic queues**, declare `x-max-priority` at creation time. RabbitMQ supports multiple levels, though **fewer levels** (e.g., 2–4) are generally recommended to limit overhead:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

@Bean
Queue alertsPriorityQueue() {
    return QueueBuilder.durable("alerts.priority")
            .withArgument("x-max-priority", 4)
            .build(); // Example for classic queues.
}
```

Producer:

```java
// RabbitTemplate injected; exchange and binding already exist.
rabbitTemplate.convertAndSend("alerts.events", "alerts", "urgent-alert",
        message -> {
            message.getMessageProperties().setPriority(4);
            return message;
        });
```

`setPriority(4)` sets **message priority**, not consumer priority. If the queue was not declared/configured for message priorities, setting the property alone does nothing. Changing `x-max-priority` on an existing queue via redeclare triggers `PRECONDITION_FAILED`; plan a migration.

### 7.2. Quorum Message Priorities Across Versions

Do not apply classic `x-max-priority` rules to quorum queues:

| RabbitMQ | Quorum queue message priority | Consequence |
| --- | --- | --- |
| Before 4.0 | No 4.x-style message priority support | Do not design priority workflows around 4.x assumptions |
| **4.0–4.2** | Two classes **normal/high** with relative dispatch ratios, not 32 strict levels | Do not write tests assuming priority 9 strictly precedes priority 5 |
| **4.3+** | **32 strict levels 0–31**, `x-max-priority` ignored; unset priority defaults to **4** | Check level counts, prefetch, and returned-message behavior per 4.3+ docs |

On classic queues, unset priority is generally treated as **0**; on quorum 4.3+ it defaults to **4**. Migrating an app from classic to quorum changes relative ordering between prioritized and unprioritized messages. Even on quorum 4.3 with strict priorities, prefetched, retrying, or returned messages remain exceptions to design for.

### 7.3. Consumer Priority

RabbitMQ supports `x-priority` in **consumer arguments**; higher-priority consumers receive deliveries until blocked (e.g., by prefetch). If multiple consumers share the top priority, the broker round-robins across them.

```java
import java.util.Map;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;

// Inside bean config or setup; do not share with strict-ordering demo queue.
SimpleMessageListenerContainer container =
        new SimpleMessageListenerContainer(connectionFactory);
container.setQueueNames("batch.background");
container.setConsumerArguments(Map.of("x-priority", 10));
container.setPrefetchCount(10);
container.setConcurrentConsumers(1);
```

Consumer priority **never makes `seq=1` finish before `seq=2`** if different consumers pick them up with different processing speeds. Under SAC, consumer priority can also influence active consumer election/failover depending on queue type. Never substitute `x-priority` for `x-single-active-consumer`.

### 7.4. What If You Need Both Priority and Per-Order Ordering?

That is a **design conflict** if priority is applied within the same causal chain: letting an urgent `OrderPaid` jump ahead of `OrderCreated` breaks `Created before Paid`. Reasonable patterns:

- Separate an **urgent queue** for **business-independent** events rather than prioritizing within one entity's ordered sequence.
- Prioritize **partition/job selection** at a scheduler layer after entity prerequisites are satisfied, rather than per-event priorities inside one chain.
- Raise priority only **across independent entities** if another layer enforces per-entity sequence order.
- Enforce aging/fairness policies so low-priority messages do not starve indefinitely.

## 8. Scaling While Preserving Per-Key Order: Partitioned Queues

A single SAC queue has only one active consumer, capping throughput. When different orders are independent, route **by a stable key**:

```mermaid
flowchart LR
    P["Publish OrderEvents"] --> H["Partition by hash(orderId) % N"]
    H --> Q0["orders.state.0 - SAC"]
    H --> Q1["orders.state.1 - SAC"]
    H --> Q2["orders.state.2 - SAC"]
    Q0 --> C0["Active worker 0"]
    Q1 --> C1["Active worker 1"]
    Q2 --> C2["Active worker 2"]
```

If `O-42` always hashes to partition 0, all its events wait in the same sequential queue/consumer. Other entities run concurrently on partitions 1 and 2. This achieves **per-key ordering**, not global total order across orders.

### 8.1. Publisher Routing by Stable Hash

```java
import java.nio.charset.StandardCharsets;
import java.util.zip.CRC32;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class PartitionedOrderPublisher {
    private static final int PARTITIONS = 4;
    private final RabbitTemplate template;

    public PartitionedOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String orderId, String payload) {
        // Illustrative CRC32: all producers in the service must share the same algorithm.
        CRC32 crc = new CRC32();
        byte[] bytes = orderId.getBytes(StandardCharsets.UTF_8);
        crc.update(bytes, 0, bytes.length);
        int partition = (int) (crc.getValue() % PARTITIONS);
        template.convertAndSend("orders.events",
                "state." + partition, payload);
    }
}
```

Topology must declare **four queues `orders.state.0...3`** and four matching binding keys `state.0...3` on direct exchange `orders.events`. Each queue runs SAC or one active consumer with suitable prefetch. **Section 5 declared only partition 0** to focus on the API; production must declare every routed partition.

Notes:

1. `hash(orderId) % N` must use the **identical encoding, algorithm, version, and N** across all producers; ad-hoc `String.hashCode() % N` breaks across languages without a spec.
2. **Changing N moves keys across partitions.** Never change 4 -> 8 live while old queues still hold backlogs; use **drain/migrate/versioned routing** or per-key fencing.
3. One "hot" entity can saturate a partition; monitor skew, backlog, and throughput rather than splitting one entity across multiple queues.
4. Hash routing via **exchange plugins** (such as broker-supported consistent-hash/modulus-hash) is an alternative, provided you verify plugin/version support and avoid mid-flight key shifts when changing weights/partition counts.
5. Creating one queue per customer explodes broker resources and metric cardinality; fixed partition counts are far easier to operate.

### 8.2. Scaling Workers Differs from Scaling Ordering

With four partitioned SAC queues, multiple pods can subscribe to all four queues while the broker guarantees **one active consumer per queue**. Maximum parallel lanes equal **the partition count**, not the pod count. Adding pods beyond `PARTITIONS` only adds standby HA capacity unless routing partitions are increased.

Measure **throughput optimization** alongside:

- Partition count and key distribution skew.
- Handler p95/p99 latency by partition/operation.
- Per-queue backlog and oldest message age.
- DB lock contention, transaction retries, and impact if a poison message blocks one partition.

## 9. Business-Layer Defense: Sequence/Version Checks and Idempotency

SAC, `prefetch=1`, and partitioning **lower the probability** of out-of-order execution, yet **cannot prevent** out-of-order producer emits, post-error redeliveries, or external workflow races. Consumers must defend themselves using data:

- `eventId` to catch **duplicate deliveries**.
- `aggregateId`/`orderId` to identify **the causal chain**.
- Monotonically increasing **`sequence` per aggregate**, assigned in the same business transaction that writes the event/outbox.
- `lastAppliedSequence` persisted alongside aggregate state in the DB.

### 9.1. Processing Sequence on Arrival

```text
Incoming: (orderId=O-42, sequence=3)
DB lastAppliedSequence:
    == 2 : apply event 3 and save last=3 in the same transaction
    >= 3 : duplicate/stale event; skip if business policy allows
    <  2 : missing earlier event (gap); do NOT apply event 3 prematurely
```

Never test only `incoming > lastAppliedSequence`: if the DB sits at 1 and event 3 arrives before event 2, that check lets event 3 overwrite state. For **contiguous** streams, the safe condition is `incoming == last + 1`, unless the domain explicitly permits skipped steps.

### 9.2. Illustrative Business Logic

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderSequenceService {
    private final OrderStateRepository repository;

    public OrderSequenceService(OrderStateRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void applyInSequence(String orderId, long sequence,
                                String newState) {
        // findAndLockForUpdate uses row locking or optimistic versioning.
        OrderState row = repository.findAndLockForUpdate(orderId);
        long last = row.lastAppliedSequence();

        if (sequence <= last) {
            return; // Already applied or stale: check eventId/contract if needed.
        }
        if (sequence != last + 1) {
            throw new MissingPrerequisiteEventException(
                    "Gap for " + orderId + ": expected " + (last + 1)
                    + ", got " + sequence);
        }

        row.apply(newState, sequence);
        repository.save(row);
        // Transaction commits before listener AUTO ACK.
    }
}
```

`OrderStateRepository`, `OrderState`, and `MissingPrerequisiteEventException` are **illustrative domain types**, not Spring AMQP APIs. `@Transactional` requires proper bean proxies and transaction manager wiring. `findAndLockForUpdate` / optimistic CAS must prevent **two consumers from applying the same sequence concurrently**; otherwise both read `last=1` and write `sequence=2`, creating a race condition.

For the initial event, ensure an order/placeholder creation path runs transactionally. Distinguish clearly:

- **Duplicate with same `eventId`:** skip and ACK if already committed.
- **Stale sequence with different `eventId`:** potential producer bug or late event; alert or quarantine rather than silently treating as "success."
- **Gap `incoming > last + 1`:** never **ACK and drop** if prerequisites are mandatory; park in a **durable pending-events store** or pause the partition, investigate the missing event, and replay in order.

Never spin infinite `basic.nack(requeue=true)` on a gap when the missing event will never arrive on its own: that causes a hot loop blocking the partition. True ordering needs bounded waiting/repair and operational alerting, not tight loops.

### 9.3. Deduplication Does Not Equal Ordering

An inbox with unique constraint `(consumer_name, event_id)` stops the same event from mutating state twice. It does not prevent `sequence=3` from running before `sequence=2`. You need **both**:

```sql
CREATE TABLE consumed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

-- Example aggregate table tracking last_applied_sequence.
CREATE TABLE order_projection (
    order_id VARCHAR(128) PRIMARY KEY,
    last_applied_sequence BIGINT NOT NULL,
    state VARCHAR(40) NOT NULL
);
```

Within the same transaction that applies the event, insert the dedup marker and update the projection guarded by sequence. For external non-DB APIs (payments, emails), enforce downstream idempotency keys or saga/reconciliation workflows because DB rollbacks cannot undo committed HTTP calls.

## 10. Retry Paths Determine Whether Causal Order Survives

No single retry policy fits every queue. Choose based on **event dependency**:

| Workload type | Recommended strategy | Trade-off |
| --- | --- | --- |
| Independent notifications | Bounded local retry -> DLQ or delayed retry queue | Maximizes throughput; no ordering guarantee |
| Stateful event sequence per `orderId` | Keyed partitions + SAC + sequence guard | If an earlier event fails, that partition/key blocks |
| Brief DB blips recovering quickly | Bounded local retry inside handler | Preserves synchronous consumer order while holding slot longer |
| Prolonged outages (external IdP/DB down minutes) | Durable retry/pending + pause partition/flow control | Harder to build, yet avoids hot CPU loops and illegal overtaking |
| Independent priority jobs | Separate priority queue, low prefetch if needed | High priority intentionally overtakes low priority |
| Replayable event history | Streams with offsets/partitioning + version guards | Different storage model and consumer APIs from 0-9-1 queues |

**Diagnostic rule:** if business rules demand `seq=1` finishes before `seq=2`, sending `seq=1` to a DLX while letting `seq=2` ACK **changes the business contract**, rather than merely "fixing retries." That is acceptable only with explicit durable pending/compensation handling, documented and tested.

### 10.1. Head-of-Line Blocking Is an Intentional Trade-Off

A sequential consumer hitting a poison message blocks every event behind it if strict order is enforced. That is **head-of-line blocking**, not necessarily a framework bug. Decide explicitly:

1. Can operators repair/replay the poison event to unblock the lane?
2. Can **only the affected key** be quarantined instead of blocking the entire partition?
3. Can later events be durably parked and replayed once prerequisites arrive?
4. Past a deadline, does the business allow compensation/skipping or require paging operators?

Strong ordering and high throughput always involve trade-offs across partitioning, durable buffering, and DB sequence guards.

## 11. Production Diagnosis: Pinpoint Which Boundary Altered Order

Do not start by blindly slashing `concurrency` across every service. Gather evidence for **one specific key**:

```mermaid
flowchart TD
    A["Wrong order state / sequence gap detected"] --> B["Capture aggregateId + eventId + sequence"]
    B --> C{"Was publish order right?"}
    C -->|No| D["Check outbox / producer channels / sequence generator"]
    C -->|Yes| E{"Did enqueue/delivery involve retries or priority?"}
    E -->|Yes| F["Check nack/requeue, DLX, queue type, priority"]
    E -->|No| G["Check competing consumers, prefetch, executors"]
    F --> H["Compare commit order and DB version guards"]
    G --> H
    D --> H
    H --> I["Fix by key, retest, roll out with telemetry"]
```

### 11.1. Minimal Log Trail to Reconstruct Sequence

Emit **one record per major phase**, e.g.:

```text
2026-11-26T09:00:00Z publish  order=O-42 seq=1 event=E1 channel=pub-A
2026-11-26T09:00:01Z publish  order=O-42 seq=2 event=E2 channel=pub-A
2026-11-26T09:00:02Z receive  order=O-42 seq=1 event=E1 consumer=worker-A redelivered=false
2026-11-26T09:00:02Z receive  order=O-42 seq=2 event=E2 consumer=worker-B redelivered=false
2026-11-26T09:00:03Z commit   order=O-42 seq=2 event=E2 consumer=worker-B
2026-11-26T09:00:05Z commit   order=O-42 seq=1 event=E1 consumer=worker-A
```

Timestamps are **illustrative**. Real forensics require reliable trace context/clocks capturing:

- `eventId`, `aggregateId`, `sequence`, and schema version.
- Queue/exchange/routing key, producer instance, and publisher channel where tracked.
- Consumer tag/instance/listenerId; `redelivered`, `x-death`, `x-delivery-count`, and `x-acquired-count` if present.
- Event receipt/start, business commit, ACK/NACK, and retry/republish timestamps.
- Thread/concurrency/prefetch, active consumers, queue type (classic/quorum/stream), and **RabbitMQ version**.

**Never treat log timestamps from two different hosts as sole proof of publish/enqueue order**, because clock skew, buffering, and async logging scramble dashboard display order. Sequences generated inside transactional outboxes are far stronger business evidence.

### 11.2. Inspecting RabbitMQ Without Disrupting Queues

From Management UI or exporters, check **each relevant queue**:

| Metric | Useful interpretation |
| --- | --- |
| Consumer count / active SAC | Is there truly one active consumer or multiple competing consumers? |
| `messages_ready` | Backlog waiting for broker dispatch? |
| `messages_unacknowledged` | How many deliveries sit in prefetch/in-flight? |
| Deliver rate and redeliver rate | Did requeues/reconnects coincide with the out-of-order window? |
| Publish/confirm/return | Were there duplicate publishes or misrouted exchanges/bindings? |
| DLQ depth / `x-death` | Was an earlier event dead-lettered while a later event ran ahead? |
| Priority levels (if supported) | Did high-priority messages overtake low-priority ones? |
| Handler duration and DB lock waits | Did slow handlers cause out-of-order commits despite ordered delivery? |

Operator-only CLI commands (syntax/fields depend on broker version):

```bash
# Run on a RabbitMQ node in an authorized environment.
rabbitmq-diagnostics listeners
rabbitmqctl list_queues -p / name type consumers messages_ready messages_unacknowledged
rabbitmqctl list_consumers -p /
```

Never run `purge_queue`, `delete_queue`, or kill production connections just to reproduce ordering bugs. When payload inspection is required, use test/mirrored queues or event audit stores under PII controls; `rabbitmqadmin get` on production queues alters delivery state if ACK flags are misset.

### 11.3. Separating Three Log Symptom Groups

| Symptom | First causes to check |
| --- | --- |
| `receive(seq=1)` before `receive(seq=2)`, yet `commit(seq=2)` before `commit(seq=1)` | Multiple consumers, async handlers, DB contention, lock waits |
| `receive(seq=2)` before `receive(seq=1)` | Multiple publishers/channels, priorities, retry queues, differing enqueue/routes, missing log, or event 1 unpublished |
| `receive(seq=1)` appears twice with `redelivered=true` | Lost ACK, requeue, channel close, crash/recovery |
| Event 1 in DLQ, event 2 committed | Retry/DLQ bypassed prerequisite; missing sequence guard |
| Only breaks during peak load | Container auto-scaling concurrency, prefetch, priority queue backlogs, DB latency |
| Only breaks right after rollout | Old + new consumers competing, partition hash count changed, schema migration, or SAC failover |

## 12. Controlled Tests to Reproduce Ordering Failures

A proper test must separate **intentionally inducing disorder** from **enforcing sequence integrity**. Use real RabbitMQ (Testcontainers or isolated test broker) for ordering/requeues; mocked `RabbitTemplate` unit tests prove nothing about broker dispatch.

### 12.1. Case A — Two Consumers Reorder Commits

1. Create a non-priority test queue and one producer channel; publish `E1(seq=1)` then `E2(seq=2)` for the same order.
2. Run **two consumers**. Hold E1's handler with a latch before DB commit while letting E2's handler commit immediately.
3. Observe ordered `receive` yet reversed `commit`; adjust latches rather than `Thread.sleep(100)` for determinism.
4. Enable the sequence guard: E2 must detect a `gap` instead of overwriting state. Assert final business state commits only after E1 finishes and E2 replays cleanly.

### 12.2. Case B — SAC + Prefetch 1: Happy Path and Failover

1. Declare a test queue with `x-single-active-consumer=true` and no priority; run two pods/consumers.
2. Verify only one active consumer; publish `E1, E2, E3` on **one channel**, all sharing the same key.
3. With a synchronous listener and `prefetch=1`, assert DB applies sequences `1,2,3` on the **happy path**.
4. Block ACK or close the active consumer's channel after committing E1; wait for standby takeover and verify E1 redelivery + E2/E3 handling via idempotency + sequence guard.
5. Never conclude SAC alone prevents duplicates; assert **`lastAppliedSequence=3`** and one business effect per event.

### 12.3. Case C — Retries Let Newer Events Overtake Older Events

1. Force a simulated error on E1, routing it through a TTL/DLX retry queue or delayed retry setup.
2. Send E2 and E3 to the main queue. Confirm consumers receive E2/E3 while E1 awaits retry (if policy permits).
3. If business rules demand ordering, the sequence guard must hold E2/E3 in pending/gap state rather than committing them ahead of E1.
4. Once E1 succeeds on replay, replay pending E2/E3 in sequence and assert final state.

### 12.4. Case D — Priority Works Only While Messages Wait Queued

1. Create a fresh **classic priority queue** with `x-max-priority=4`. **Keep consumers stopped.**
2. Publish A (priority 1), B (priority 4), and C (priority 2) from the same publisher.
3. Start one consumer with `prefetch=1`; with all three queued, expect dispatch order **B, C, A** when no requeues occur.
4. Repeat with the consumer already running before messages arrive; A may deliver before B because A dispatches immediately. That is not a priority bug.
5. With **quorum** queues, verify exact broker version before setting expectations—especially 4.0–4.2 vs 4.3+.

### 12.5. Case E — Changing Partition Count Shifts Keys Across Queues

1. Publish a sequence for `O-42` under `N=4`, leaving E1 uncommitted.
2. Switch publisher config to `N=8` while the old queue still holds backlog.
3. Compute `partition(old)` vs `partition(new)`. If they differ, E2 can process ahead of E1 on the new queue.
4. Apply versioned routing/drain procedures to prevent crossing; test rollback and lingering backlogs.

### 12.6. Assertion Pattern for Asynchronous Tests

```java
// Snippet inside @SpringBootTest + RabbitMQ Testcontainers + test DB.
// orderRepository and publish/await fixtures are application-defined.
publishEvent("O-42", 1, "CREATED");
publishEvent("O-42", 2, "PAID");
publishEvent("O-42", 3, "SHIPPED");

await().atMost(java.time.Duration.ofSeconds(20))
        .untilAsserted(() ->
            assertThat(orderRepository.lastAppliedSequence("O-42"))
                    .isEqualTo(3L));

assertThat(orderRepository.committedSequences("O-42"))
        .containsExactly(1L, 2L, 3L);
assertThat(orderRepository.distinctEventEffectCount("O-42"))
        .isEqualTo(3L);
```

Repository methods are **illustrative test fixtures**, not Spring AMQP APIs. When querying an append-only audit table, `committedSequences` must reflect **actual transaction commit order**, not `ORDER BY sequence` (which hides out-of-order bugs). Checking `lastAppliedSequence=3` alone is also insufficient: buggy code could skip E2 and still write E3. Assert both **commit order** and **distinct side-effect count**.

## 13. Runbook When Production Already Lost Order

### Step 1 — Scope Impact Before Intervening

Identify queue, vhost, consumer group, time window, affected entity count, sequence gaps, and already-committed state. Separate dashboard/log anomalies from **corrupted DB state**. Preserve traces/logs, outboxes, `eventId`, `sequence`, and DLQs before retrying.

### Step 2 — Stop Further State Corruption

- If caused by parallel processing of **the same key**, reduce concurrency, enable/verify SAC, or pause affected partitions as rollout allows.
- If caused by retry queues letting later events overtake prerequisites, pause applying later events and **park them durably**; never purge the DLQ.
- If caused by priority conflicts, split independent urgent events to a separate queue or fix priority policies. Never edit arguments on live queues without a migration.
- If caused by a recent partition-count change, roll back routing cleanly and stop producers from straddling two partitions for one key.

### Step 3 — Reconcile and Repair State

Pull the source of truth for `sequence`/event contracts from outboxes/event audits; classify committed, duplicate, gap, stale, DLQ'd, and replayable events. Execute **idempotent** replays coordinated per entity. For external non-DB API side effects, add reconciliation steps to avoid unsafe duplicate payments or emails.

### Step 4 — Choose a Sustainable Architecture

| Constraint | Generally sensible choice |
| --- | --- |
| Independent, throughput-first | Competing consumers + bounded retries + DLQ + idempotency |
| Low traffic, strict global sequence | Single queue + SAC + small prefetch + sequence validation |
| Many independent entities, per-key order | Hash-partitioned queues + SAC per partition + sequence guards |
| Need urgent independent jobs | Dedicated priority queue or fast lane; never prioritize within one causal chain |
| Need replay, audit offsets, parallel partitions | RabbitMQ Streams / super streams + checkpoint/version guards |

### Step 5 — Test and Measure Before Scaling Consumers Back Up

Run Section 12 tests using **the exact same queue type and broker major/minor version as production**, covering failover, requeues, DLX, priorities, and partition migrations. Canary deploy, ramp consumers/partitions gradually, and watch `sequence_gap` errors, duplicate suppression, commit latency, redelivery rate, DLQs, and oldest message age.

## 14. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "RabbitMQ FIFO means the DB always commits FIFO." | Queue/delivery FIFO does not control handler latency or transaction completion order. |
| "`concurrency=1` per pod means one consumer system-wide." | Each pod registers its own consumer, creating competing consumers. |
| "`prefetch=1` guarantees ordering regardless of consumer count." | Prefetch limits unacked **per consumer**; multiple consumers still finish out of order. |
| "Requeue always puts messages back at the tail." | Queue position depends on queue state/concurrency; never rely on that assumption. |
| "A TTL retry queue preserves order while avoiding blocking." | Newer events overtake older events sitting in retry delay. |
| "`defaultRequeueRejected=false` fixes ordering." | It drops/dead-letters failing events, letting later events bypass prerequisites. |
| "Single Active Consumer = exactly-once." | SAC picks one active consumer; it does not make DB/ACK atomic or stop producer duplicates. |
| "High priority guarantees immediate execution." | Prefetched/running messages, busy consumers, and retries still delay high-priority work. |
| "`x-priority` on consumers equals `MessageProperties.priority`." | One prioritizes **consumers**, the other prioritizes **messages**. |
| "Quorum queues use `x-max-priority` like classic queues." | Quorum 4.3+ provides 32 levels 0–31 natively; `x-max-priority` is ignored. |
| "Quorum `basic.nack(requeue=true)` triggers delivery limit in 4.3." | From 4.3, explicit nack returns do not increment `delivery-count` toward the limit. |
| "Deduplicating by `eventId` guarantees ordered processing." | Dedup blocks duplicates, **not** sequence gaps or out-of-order arrivals. |
| "Changing partition count from 4 to 8 leaves old keys untouched." | Changing hash modulus moves many keys; drain/migrate cleanly. |
| "A later log line means the broker published it later." | Clock skew, thread scheduling, and log buffering make raw cross-host timestamps unreliable. |

## 15. Final Decision Checklist

Before declaring an ordering bug resolved, verify:

1. **Ordering definition:** does the system need total order, per-entity order, or merely stale-update protection?
2. **Sequence origin:** what generates `eventId`/`sequence`, is it in the same outbox transaction, and do all publishers follow one contract?
3. **Broker dispatch:** what are queue type, active consumer count, SAC, prefetch, publish channels, and priorities?
4. **Retries/requeues:** are `basic.nack`, `basic.reject`, channel closes, TTL/DLX, or quorum delayed retries letting later events bypass earlier ones?
5. **Version specifics:** classic/quorum, RabbitMQ 4.0–4.2 vs 4.3+; have priority and delivery-limit differences been tested?
6. **Consumer code:** any `@Async`/executors unawaited by the container, competing DB transactions, or wrong-channel/wrong-tag manual ACKs?
7. **Data protection:** are sequence guards **`next == last + 1`**, dedup, durable pending stores, and reconciliation implemented?
8. **Scaling:** are partition keys and hash versions stable? Does adding pods add standby HA or actual parallel partitions?
9. **Observability:** do logs trace publish/receive/commit/ACK/DLQ per aggregate, and do gap/duplicate/age metrics have alerts?
10. **Final proof:** did real-broker tests reproduce the original bug, assert **exact DB commit sequence**, and produce zero duplicate side effects?

**Conclusion:** When scaling consumers, RabbitMQ may still dequeue FIFO while **Spring AMQP listeners commit out of order** due to concurrent execution. Retries, requeues, and DLXs can cause older deliveries to return late; message priorities intentionally alter dispatch order, while consumer priorities only steer worker selection. To keep single-stream order, use **one active consumer/SAC, small prefetch, and synchronous processing**; to scale across many entities, **partition by stable keys and process sequentially per partition**. Either way, protect data with **event IDs, sequence/version guards, idempotency, outboxes, and gap-handling workflows**. Relying on broker FIFO alone is never enough to guarantee valid business state.

### References

- [RabbitMQ — Queues: Message Ordering](https://www.rabbitmq.com/docs/queues): FIFO, multiple publishers, redeliveries, and preserving order.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): competing consumers, Single Active Consumer, and failover.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer QoS and unacked limits.
- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority): classic/quorum message priorities and prefetch impact.
- [RabbitMQ — Consumer Priorities](https://www.rabbitmq.com/docs/consumer-priority): `x-priority` on `basic.consume`.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): strict 4.3+ priorities, delayed retries, `x-delivery-count`/`x-acquired-count`, and poison handling.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, channel closures, and delivery safety.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing, `x-death`, and retry queues.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `SimpleMessageListenerContainer`, concurrency, prefetch, and consumer priorities.
- [Spring AMQP — Resilience and Error Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, and recoverers.
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): container factories, ACKs, and error/retry lifecycles.

# Single Active Consumer for Sequential Consumption Requirements

In systems built with RabbitMQ and **Spring AMQP**, adding consumers usually increases throughput. However, when messages represent **mutations that must be applied in order**, parallel processing can produce wrong results: a newer state update finishes before an older one; two workers deduct inventory concurrently; or a failed operation is retried after subsequent operations have already run.

**Single Active Consumer (SAC)** is a RabbitMQ feature that allows multiple consumers to register on the same queue while **only one consumer is selected by the broker as active to receive deliveries** at any given time. The remaining consumers remain on standby to take over. When the active consumer disconnects or stops consuming, the broker selects another consumer to continue.

This lesson belongs to the **Ordering and Concurrency** chapter of the **SPRING_AMQP** module. We will use `RabbitTemplate`, `@RabbitListener`, exchange–queue–binding, ACK, retry, dead-lettering, and monitoring to understand when SAC helps, how to configure it, and what limits to keep in mind when guaranteeing the order of **business effects**, not merely message delivery order.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between **one active consumer**, **one registered consumer**, **concurrency=1**, and an **exclusive consumer**.
2. Configure a RabbitMQ queue with the `x-single-active-consumer=true` argument and connect to it via Spring AMQP.
3. Design a sequential listener with `prefetchCount=1`, `AcknowledgeMode.AUTO`, and business transactions completing before ACK.
4. Analyze failover, redelivery, lost ACKs, retries, and DLQs; identify when ordering can still change.
5. Recognize SAC's limits regarding multiple producers, asynchronous processing inside a listener, and multiple queues.
6. Combine SAC with `eventId`, `aggregateVersion`, and idempotency to protect state against duplicates or out-of-order arrivals.
7. Decide when to **partition queues by business key** to scale throughput while preserving per-group ordering.

## 2. Why Is Sequential Consumption Needed?

Suppose the Order service emits three events for the same order:

| Message | Business Order | Content |
| --- | ---: | --- |
| `E1` | 1 | `CREATED` |
| `E2` | 2 | `PAID` |
| `E3` | 3 | `SHIPPED` |

If these messages arrive at the same queue with three consumers processing concurrently, nothing forces the consumer handling `E1` to finish before the consumer handling `E2`. One database write may take 500 ms while another takes 10 ms. The final projection risks storing stale state.

~~~mermaid
sequenceDiagram
    participant Q as orders.events.queue
    participant C1 as Consumer A
    participant C2 as Consumer B
    participant DB as Order projection

    Q->>C1: E1 (CREATED)
    Q->>C2: E2 (PAID)
    Note over C1: Slow processing
    C2->>DB: Write PAID
    C1->>DB: Write CREATED
    Note over DB: Wrong result without version control
~~~

The goal may be:

- **Queue-wide processing order**: do not start processing the next message before the previous message finishes.
- **Per-aggregate/key order**: events for the same `orderId` must follow order, while different orders can run in parallel.
- **Result write order**: a newer version cannot be overwritten by an older version, even if deliveries duplicate or arrive skewed.

These three goals are **distinct**. SAC controls **the number of active consumers on a queue**. Paired with a synchronous listener and prefetch 1, it supports more predictable sequential processing. Yet to ensure final data correctness during failures, versioning, deduplication, and an error policy are still required.

## 3. How Does SAC Work?

When declaring a queue with the `x-single-active-consumer=true` argument, RabbitMQ maintains a mechanism selecting only one active consumer among all consumers registered on that queue.

~~~mermaid
flowchart LR
    P["RabbitTemplate / Producers"] --> X["orders.events.exchange"]
    X -->|"order.changed"| Q["orders.serial.queue<br/>x-single-active-consumer=true"]
    Q -->|"Delivery"| A["Application A<br/>ACTIVE"]
    Q -. "Waiting, no deliveries yet" .-> B["Application B<br/>STANDBY"]
    Q -. "Waiting, no deliveries yet" .-> C["Application C<br/>STANDBY"]
    A -. "Disconnect / cancel" .-> F["RabbitMQ selects another consumer"]
    F --> B
~~~

Typical flow:

1. Application A declares the queue and registers a listener.
2. Applications B and C also register listeners on **the same queue** in the same virtual host.
3. The broker selects A as active. B and C stay registered without receiving messages from that queue.
4. A processes a message and ACKs.
5. When A stops, the broker selects a surviving consumer to resume receiving deliveries.

SAC **does not mean** only one consumer can connect. Having multiple registered consumers while only one is active is precisely what provides **standby failover**. RabbitMQ makes this selection per queue, independent of service names, Kubernetes pod counts, or threads inside an application.

### 3.1. Comparing the Options

| Option | Primary Guarantee | When to Use |
| --- | --- | --- |
| `concurrency=1` in one instance | That instance uses one consumer; **does not cap** total consumers across multiple instances | Single-instance environments, or combined with SAC |
| SAC on the queue | Each queue has only one active consumer; others can wait on standby | Need standby replicas without parallel processing on the same queue |
| Exclusive consumer | Queue allows only one exclusive consumer; other consumers may be rejected on registration | When consumption rights must truly be locked without pre-registered standbys like SAC |
| Separate queue per partition/key-group | Enables multiple independent sequential streams | Need to scale throughput while preserving per-key ordering |
| Multiple normal consumers | Increases parallelism; completion order is unspecified | Independent messages with no sequential requirement |

**Setting `concurrency=1` alone is insufficient when running multiple replicas.** If both Application A and Application B run one consumer against a normal queue, the broker will deliver messages to both. SAC must be configured **on the queue**.

### 3.2. What SAC Actually Controls

SAC controls **broker delivery dispatch to consumers registered on a queue**. It does not directly control:

- The order in which different producers actually publish to the exchange/broker.
- The order of events across different queues.
- How many asynchronous tasks **one** listener spawns internally.
- Whether a message is redelivered after the active consumer dies, an ACK is lost, or a message is requeued.
- Side-effect write order in databases or HTTP services.
- Failed messages routed to a DLQ and replayed late.

Therefore, saying "SAC guarantees ordered processing in every scenario" is too strong. Always specify **which order**, **which entity/scope**, and **which failure assumptions**.

## 4. Declaring a Queue with `x-single-active-consumer`

RabbitMQ enables SAC via a queue argument:

~~~java
QueueBuilder.durable("orders.serial.queue")
        .withArgument("x-single-active-consumer", true)
        .build();
~~~

This argument must be present when **declaring the queue**. You cannot toggle SAC on an existing queue by changing consumer concurrency or adding a regular policy; RabbitMQ does not support configuring SAC via policies. Changing an existing queue requires an appropriate queue creation/migration plan.

### 4.1. Example Topology with Exchange, Binding, and Terminal DLQ

~~~java
package com.example.serial;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderedMessagingTopology {

    public static final String EXCHANGE = "orders.events.exchange";
    public static final String ROUTING_KEY = "order.changed";
    public static final String QUEUE = "orders.serial.queue";

    public static final String DLX = "orders.events.dlx";
    public static final String DLQ = "orders.serial.dlq";
    public static final String DEAD_KEY = "order.changed.failed";

    @Bean
    DirectExchange ordersEventsExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersSerialQueue() {
        return QueueBuilder.durable(QUEUE)
                .withArgument("x-single-active-consumer", true)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Binding ordersSerialBinding() {
        return BindingBuilder.bind(ordersSerialQueue())
                .to(ordersEventsExchange())
                .with(ROUTING_KEY);
    }

    @Bean
    DirectExchange ordersDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue ordersSerialDlq() {
        // Terminal DLQ: does not automatically route back to the main queue.
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ordersSerialDlqBinding() {
        return BindingBuilder.bind(ordersSerialDlq())
                .to(ordersDeadLetterExchange())
                .with(DEAD_KEY);
    }
}
~~~

In this example:

- Producers publish to `orders.events.exchange` with key `order.changed`.
- The binding routes messages into `orders.serial.queue`.
- Even though A/B/C all register, the broker delivers to only one active consumer at a time.
- When a consumer rejects a message with `requeue=false`, the DLX sends the message to `orders.serial.dlq` for investigation.

**A DLQ is an error path**, not a way to maintain absolute order: if event `E2` moves to the DLQ, `E3` can continue being processed. To ensure "never skip a version," the application needs a workflow to pause/flag the aggregate and recover the missing gap, rather than relying on SAC alone.

### 4.2. Using a Quorum Queue

SAC is also supported by RabbitMQ for **quorum queues**. When quorum queue replication/durability semantics are required, declare the queue with both arguments:

~~~java
@Bean
Queue ordersSerialQuorumQueue() {
    return QueueBuilder.durable("orders.serial.quorum.queue")
            .withArgument("x-queue-type", "quorum")
            .withArgument("x-single-active-consumer", true)
            .build();
}
~~~

This is an **alternative option**, not an extra bean to process the same stream alongside the classic queue example. If you choose a quorum queue, standardize the queue name and binding for that option. Queue type is an architectural/declaration decision; you cannot simply redeclare an existing classic queue as a quorum queue under the same name.

Choosing between classic and quorum queues also depends on RabbitMQ version, HA policies, storage, workload, and operations. **SAC does not replace durability and replication mechanisms.**

## 5. Configuring Spring AMQP for Sequential Processing

An SAC queue caps the number of **active** consumers; on the Spring AMQP side, design the listener for a **one-message-at-a-time** execution model. With Spring Boot using `spring-boot-starter-amqp`, you can configure `SimpleRabbitListenerContainerFactory` as follows.

### 5.1. Listener Factory: One Consumer per Instance, Prefetch Equal to 1

~~~java
package com.example.serial;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderedListenerConfiguration {

    @Bean
    Jackson2JsonMessageConverter jsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }

    @Bean
    SimpleRabbitListenerContainerFactory orderedListenerFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter jsonMessageConverter) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(jsonMessageConverter);

        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);

        return factory;
    }
}
~~~

Why choose these parameters?

| Setting | Benefit | Keep in Mind |
| --- | --- | --- |
| `concurrentConsumers=1`, `maxConcurrentConsumers=1` | One consumer per instance; easy to observe and avoids extra consumers | **SAC** is what limits across all replicas |
| `prefetchCount=1` | Broker normally sends only **one unacked delivery** to the active consumer at a time | Reduces pipelining and can lower throughput |
| `AcknowledgeMode.AUTO` | Container ACKs after listener returns normally; handles exceptions per config | Not RabbitMQ client's `autoAck=true` |
| `defaultRequeueRejected(false)` | Avoids infinite requeue loops on listener failure | Queue needs a DLX/DLQ and an appropriate error policy |

**Prefetch equal to 1 is the clearest choice when strict sequential processing is needed.** If prefetch is greater than 1, the broker can send multiple unacked messages to one consumer. A synchronous listener can still execute sequentially, but if application code spawns threads or ACKs out of order, overall certainty drops.

SAC is a **broker queue** feature; configuring `orderedListenerFactory` does not automatically activate SAC on a queue lacking `x-single-active-consumer`.

### 5.2. Event DTO and Consumer

Example event carrying an identifier and per-order version:

~~~java
package com.example.serial;

import java.util.UUID;

public record OrderChanged(
        UUID eventId,
        String orderId,
        long aggregateVersion,
        String status
) {}
~~~

The listener does not spawn a background task and return early; it waits for the service to complete:

~~~java
package com.example.serial;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderedOrderListener {

    private final OrderStateService orderStateService;

    public OrderedOrderListener(OrderStateService orderStateService) {
        this.orderStateService = orderStateService;
    }

    @RabbitListener(
            queues = OrderedMessagingTopology.QUEUE,
            containerFactory = "orderedListenerFactory")
    public void onOrderChanged(OrderChanged event) {
        // Service completes DB transaction before the listener returns.
        orderStateService.applyOnce(event);
    }
}
~~~

The contract of `OrderStateService.applyOnce()` must ensure:

1. The transaction persists the result successfully or throws an exception so the listener does not ACK it as success.
2. A previously processed `eventId` does not produce side effects a second time.
3. An older `aggregateVersion` never overwrites a newer version.
4. If versions must be **contiguous** and one version is missing, subsequent events are not silently applied.

For database state, you can use a processed-events table with a unique key (`consumer_name`, `event_id`) inside the same transaction as the target state table. If only the latest state matters, a conditional version update may suffice for certain domains; if **every state transition** must be recorded, handle version gaps explicitly.

### 5.3. Sending Events with `RabbitTemplate`

~~~java
package com.example.serial;

import java.util.UUID;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderChangedPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderChangedPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId, long version, String status) {
        var event = new OrderChanged(
                UUID.randomUUID(), orderId, version, status);

        rabbitTemplate.convertAndSend(
                OrderedMessagingTopology.EXCHANGE,
                OrderedMessagingTopology.ROUTING_KEY,
                event);
    }
}
~~~

This example illustrates the exchange/routing key; to send/receive matching JSON, `RabbitTemplate` must use a compatible JSON converter. In a Spring Boot app, a converter bean can be wired into the template via auto-configuration when configured properly; verify end-to-end with the consumer.

**Important:** `UUID.randomUUID()` above generates an ID for a **new event**. When retrying the publish of **the same event**, preserve the original `eventId`. In production systems that update the DB and publish events, write events to a **transactional outbox** and have a relay publish from durable storage. SAC does not close the event-loss window between DB commit and publish.

## 6. How Far Is Ordering Guaranteed?

A RabbitMQ queue stores and dispatches messages according to queue rules, yet **final side-effect order** depends on several boundaries.

### 6.1. Publish Order Does Not Equal Business Order

Suppose two producers emit events for the same `orderId`:

~~~text
Producer A writes version 7 → pauses before publish
Producer B writes version 8 → publishes first
Producer A resumes          → publishes version 7
RabbitMQ sees: version 8, then version 7
~~~

SAC cannot know that version 7 "should have arrived before" version 8. It simply consumes in the order delivered by the broker, subject to queue rules and failures.

Solution: assign **version/sequence** right where business data is written; ensure consistent publishing via an appropriate outbox/relay; and validate versions at the consumer. When strict per-aggregate order is required, solve both **write/publish order** and **processing order**.

### 6.2. A Single Consumer Can Still Process Concurrently Inside

Flawed design example:

~~~java
@RabbitListener(
        queues = OrderedMessagingTopology.QUEUE,
        containerFactory = "orderedListenerFactory")
public void onOrderChanged(OrderChanged event) {
    executorService.submit(() -> process(event));
    // Returns immediately => container may ACK before process completes.
}
~~~

Even though the queue uses SAC, tasks submitted to the thread pool can finish **out of order**. If `process` fails after the listener returns, the container may have already ACKed the message, losing the chance for redelivery.

When sequential execution is required, process **synchronously inside the listener** or use an async mechanism with an explicitly designed internal queue, ordering discipline, and ACK boundary. Never slap `@Async` onto the handler path just for throughput without checking the impact on ACKs.

### 6.3. Redelivery and Retry Can Alter Observed Order

An unacked message can be redelivered after a consumer dies. With `basicNack(requeue=true)` or retries via TTL/DLX, the position and timing of the returning message do not always behave like "returning to the exact original spot and blocking everything behind it." Meanwhile, moving a failed message to a DLQ allows subsequent messages to proceed.

Example:

~~~text
E1 (version 1): succeeds, ACK
E2 (version 2): fails, routed to DLQ
E3 (version 3): succeeds, ACK
E2: replayed after fix
~~~

If the business requires applying **every state transition in order**, that sequence is unacceptable even though SAC worked as designed.

### 6.4. Prefetch and ACK

With `prefetchCount=1`, while message `E2` remains unacked, the broker does not dispatch a new delivery to the same consumer within that credit limit. This curbs piling up multiple unprocessed deliveries simultaneously.

However:

- When a listener **finishes the DB write but the ACK has not reached the broker**, the consumer can die and the broker redelivers `E2`.
- When an event goes to the DLQ or gets ACKed after skipping, subsequent messages can be processed.
- With multiple queues, each queue has its own active consumer; they can easily run in parallel.
- Mutations triggered outside the queue (HTTP callbacks, scheduled jobs, other outbox relays) can still happen in another order.

SAC + prefetch 1 supports a **baseline sequential pipeline**, not a replacement for idempotency or version checking.

## 7. Failover: Active Transitions to Standby

Suppose Application A is active and Application B is on standby. A receives event `E42` and is updating the DB.

~~~mermaid
sequenceDiagram
    participant Q as RabbitMQ (SAC)
    participant A as Instance A (active)
    participant B as Instance B (standby)
    participant DB as Database

    Q->>A: Deliver E42
    A->>DB: COMMIT E42
    Note over A,Q: A loses connection before broker receives ACK
    Q-->>B: Elect B as active
    Q->>B: Redeliver E42
    B->>DB: Check eventId=E42
    DB-->>B: Already processed, skip side effect
    B-->>Q: ACK
~~~

There are two critical windows:

| When A Dies | Possible Outcome | What to Do |
| --- | --- | --- |
| Before DB commit, before ACK | Transaction rolls back; message can be redelivered to B | B reprocesses and commits |
| After DB commit, before broker receives ACK | Message can be redelivered even though the side effect succeeded | B detects duplicate via `eventId` and ACKs without repeating side effects |

When the active consumer can no longer continue, RabbitMQ transfers active status to another consumer. **Failover has latency**, depending on failure detection, topology, and queue type. Do not assume a fixed switchover time or zero interruption.

A newly active consumer does not automatically inherit in-memory state from the old consumer's heap. Everything needed for recovery (`eventId`, version, progress, transaction outcome) must live in durable storage or durable messages.

### 7.1. Idempotency in the Database

You can maintain a processed-events marker table:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE order_projection (
    order_id VARCHAR(64) PRIMARY KEY,
    version  BIGINT NOT NULL,
    status   VARCHAR(32) NOT NULL
);
~~~

Inside **a single database transaction**:

1. Attempt to insert `processed_events(consumerName, eventId)` guarded by the unique constraint.
2. If the event was already committed earlier, skip side effects and return normally.
3. Otherwise, validate version and update business state.
4. Commit both the marker and the outcome before the listener returns so the container ACKs.

This handles redeliveries far more safely than merely checking the `redelivered` header flag. The redelivered flag is not a stable unique key and cannot detect duplicates republished by a producer.

### 7.2. Handling Version Gaps

There are two classes of requirements:

- **Keep only latest state**: allow applying higher versions and ignore lower versions, e.g., a `status`/`lastVersion` projection.
- **Must process every step**: require `expectedVersion = currentVersion + 1` per aggregate. If version 7 arrives while at version 5, store/wait for version 6 or route the aggregate into recovery; do not blindly accept version 7.

Never use infinite retries to "wait for the missing version" without bounds and alerting: it can stall the entire SAC queue, starving unrelated aggregates behind it. Options include halting with alerts, buffering waiting events per aggregate, or moving to a key-partitioned architecture.

## 8. Retries, Dead-Lettering, and Blocking the Whole Queue

Because an SAC queue has one active consumer, an unhandled failing message can block processing for the whole queue.

For instance, if the listener keeps throwing exceptions with immediate requeue, the poison message spins back repeatedly and spikes CPU/logs. If the message goes to a DLQ, the stream resumes, yet **a business step was skipped**.

| Error Policy | Pros | Ordering Risks |
| --- | --- | --- |
| Immediate requeue (`requeue=true`) | Does not drop the message immediately | Rapid loops, resource burn, order changes on redelivery |
| Bounded in-listener retry | Keeps the event in place for a short retry budget | Cuts throughput on errors; does not survive prolonged outages |
| Retry via delay queue | Reduces load when downstream is failing | Message leaves main queue; later events can overtake it |
| Terminal DLQ | Isolates failed messages for investigation without retrying forever | Easily introduces gaps into the business event stream |
| Pause consumer and fix manually | Preserves exact boundary before the failing message when configured properly | Whole queue stalls; requires operational SLA and alerting |
| Split queues by aggregate/shard | One failing key does not block other keys | More queues, replica coordination, and routing complexity |

### 8.1. Illustrative Bounded Retry Configuration

~~~java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;

// Place inside orderedListenerFactory configuration before return:
factory.setAdviceChain(
        RetryInterceptorBuilder.stateless()
                .maxAttempts(3)
                .backOffOptions(500, 2.0, 2_000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build());
~~~

`maxAttempts(3)` includes the initial call plus two retries within the same listener cycle; afterward the recoverer instructs reject without requeue. The queue from Section 4 has a DLX to receive dead-lettered messages.

**This option applies when moving failed messages to a DLQ and moving on is acceptable.** If the business requires applying every consecutive version, you cannot treat this as an "absolute ordering" solution. You need a halt rule or a holding mechanism for waiting events of the same aggregate.

### 8.2. Why Manual ACK Alone Does Not Solve Ordering

`AcknowledgeMode.MANUAL` lets code invoke `basicAck` and `basicNack`. Yet placing ACK before DB commit can still lose business work, and ACK after commit can still redeliver if the ACK is lost. Manual ACK only shifts timing responsibility to application code.

With synchronous listeners and clearly scoped DB transactions, `AcknowledgeMode.AUTO` is generally less error-prone against forgotten ACKs. Pick MANUAL only when special control is needed and you have verified delivery tags, channel lifecycle, exception paths, and idempotency.

## 9. SAC and Throughput: When Should You Partition Queues?

SAC protects a sequential stream, yet creates **a single throughput ceiling** per queue. Adding 10 standby pods will not make one queue process 10x faster.

For example, if a consumer takes 20 ms on average per message, approximate capacity is:

\[
\mu \approx \frac{1}{0.020} = 50\ \text{messages/second}
\]

If producers send 80 messages/second on average, backlog grows by roughly 30 messages/second, or 1,800 messages/minute, under steady load without upstream throttling. SAC does not automatically slow producers down.

### 9.1. Partitioning by `orderId` to Preserve Per-Order Sequence

When orders are **independent**, you do not need to serialize all events across all orders together. A fixed set of queues can be used:

~~~text
orders.partition.0  (SAC)  ← orderId hashes to 0
orders.partition.1  (SAC)  ← orderId hashes to 1
orders.partition.2  (SAC)  ← orderId hashes to 2
orders.partition.3  (SAC)  ← orderId hashes to 3
~~~

All events for **the same `orderId`** must publish to **the same partition** following a proper upstream ordering rule. Each partition has its own active consumer; four partitions process in parallel, while each individual partition runs sequentially.

Example static partition computation at the producer:

~~~java
public final class OrderPartitionRouting {

    private static final int PARTITIONS = 4;

    private OrderPartitionRouting() {
    }

    public static String routingKey(String orderId) {
        int index = Math.floorMod(orderId.hashCode(), PARTITIONS);
        return "orders.partition." + index;
    }
}
~~~

In a real topology, you need a direct exchange with exact bindings from each routing key to its corresponding queue, with each queue declared `x-single-active-consumer=true`.

**Important constraints:**

- Do not change partition counts casually. Going from 4 to 8 can send new events for the same `orderId` to a different queue while old events remain, breaking order.
- Never use round-robin partition selection for the same aggregate if order must be preserved.
- Preserve publish order per aggregate; hashing only guarantees **same key goes to same queue**, and will not fix a producer sending version 8 before version 7.
- One partition holds many keys; one failing message can block other keys in the same partition, so a sound retry policy is still essential.
- Load can skew if one `orderId` is very "hot." Monitor queue depth and event age per partition.

### 9.2. Decision Criteria

| Scenario | Recommended Architecture |
| --- | --- |
| Low traffic, stream-wide ordering required | One SAC queue, one synchronous listener, prefetch 1 |
| Need standby replicas while processing sequentially | SAC on one queue + multiple standby instances |
| Many independent aggregates, high throughput needed | Multiple partition queues, SAC on each |
| Independent messages, no completion-order requirement | Standard consumer concurrency |
| Must process every consecutive version, zero gaps allowed | SAC or partitions + `expectedVersion` checks + gap-recovery workflow |
| Heavy DB or API call per message | Optimize batching/I/O, offload long workflows to jobs; monitor active consumer latency |

## 10. Operating and Observing SAC

With SAC, **registered** consumers can exceed **active** consumers. Never see three consumers on a queue and assume three consumers are splitting the load.

Metrics to monitor:

| Metric | Purpose |
| --- | --- |
| Active/standby consumers and role changes | Detect failovers or flapping active consumers |
| `messages_ready` | Backlog waiting for the active consumer |
| `messages_unacknowledged` | Deliveries handed out but not yet ACKed |
| Publish rate, delivery rate, ACK rate | Pinpoint where backlog forms or processing slows |
| Processing latency p50/p95/p99 | Estimate active consumer capacity |
| Consumer connection/channel churn | Detect unstable connections triggering active handoffs |
| Redelivery count/rate | Detect crashes, lost ACKs, requeues |
| DLQ size and oldest message age | Spot poison messages and skipped events |
| Deduplication hits, out-of-order versions | Measure duplicates and business ordering violations |
| End-to-end event age | Measure time from event creation to target DB commit |

A classic false alarm is **"many standbys registered, yet throughput stays low"**: that may simply be SAC working as designed, not a broker load-balancing bug. Inspect per-event latency, queue depth, and single-active-consumer capacity before partitioning.

When active ownership shifts to another replica, log fields such as `eventId`, `orderId`, `aggregateVersion`, consumer instance ID, queue, processing start/end timestamps, commit status, and redelivery info. Never use `deliveryTag` as a deduplication key because delivery tags are channel-scoped only.

## 11. Two-Instance Test Scenarios

To prove an SAC configuration works properly, test against a **real broker** with at least two instances or two consumers subscribed to the same queue. The tests below use the topology from Section 4 and listener from Section 5.

### Scenario A — Only One Instance Receives Deliveries

1. Start two instances A and B both subscribed to `orders.serial.queue`.
2. Publish `E1`, `E2`, `E3` sequentially with routing key `order.changed`.
3. Check logs or broker management UI to identify the active consumer.
4. Verify only the active consumer receives new deliveries under normal conditions.

**Expected:** no competing-consumer load splitting between A and B like on an ordinary queue.

### Scenario B — Failover When Active Stops

1. Keep A active and B on standby.
2. Intentionally stop A.
3. Publish another event `E4`.
4. Verify B is promoted to active and resumes receiving messages.

**Expected:** the queue recovers consumption without an operator spinning up a new consumer. Measure failover time; never assume it is zero.

### Scenario C — Crash After DB Commit, Before ACK

1. Let A process `E5` and commit to the DB.
2. Sever the connection or simulate redelivery before the broker confirms the ACK.
3. Let B pick up the event.
4. Verify the `eventId=E5` marker prevents duplicate writes.

**Expected:** delivery may repeat, but side effects are never applied twice.

### Scenario D — Listener Accidentally Processes Asynchronously

1. Test a variant of the listener that submits events to a thread pool and returns immediately, strictly in a test environment.
2. Emit events with varying processing durations.
3. Observe completion order and ACK timing.
4. Restore the synchronous listener.

**Expected:** observe why SAC cannot guarantee completion order once you introduce concurrency inside the handler.

### Scenario E — Failures and DLQ Create a Gap

1. Send versions 1, 2, and 3 for the same order.
2. Make version 2 fail past the retry budget.
3. Verify version 2 enters the DLQ and version 3 continues to be delivered.
4. Verify version guards or gap-waiting logic prevent the projection from entering a corrupt state.

**Expected:** make business gap-handling policy explicit instead of assuming SAC fixes ordering automatically.

### Scenario F — Multiple Producers Send Out of Order

1. Intentionally publish version 8 before version 7 from two producers.
2. Verify the consumer receives them in broker arrival order without auto-sorting by version.
3. Verify DB version/sequence enforcement.

**Expected:** distinguish queue arrival order from business event order.

### Scenario G — Load Exceeds One Active Consumer's Capacity

1. Raise publish rate above the listener's commit rate.
2. Track `messages_ready`, event age, CPU, and database latency.
3. Add standby replicas without adding queues.
4. Compare against partitioning queues by `orderId`.

**Expected:** prove standbys improve failover availability, not single-SAC-queue throughput.

### Scenario H — Redeclaring Queue with Different Arguments

1. In a test environment, create an SAC queue.
2. Attempt to redeclare **the same queue name** without `x-single-active-consumer` or with a different value.
3. Observe the mismatched-argument error (when the broker rejects redeclaration).
4. Restore consistent topology.

**Expected:** recognize that changing queue arguments is a migration task, not just editing a consumer annotation and restarting.

## 12. Common Misconceptions

| Misconception | Accurate Interpretation |
| --- | --- |
| "`concurrency=1` guarantees one consumer cluster-wide" | Each instance still spawns one consumer; SAC or another coordinator is needed queue-wide |
| "SAC always preserves business order" | It governs active delivery on one queue; publishing, versions, redelivery, and side effects still need control |
| "Two replicas double processing speed" | Standby replicas only wait for failover; throughput is still bound by one active consumer per queue |
| "Prefetch 100 is harmless with one consumer" | One active consumer can hold many unacked messages; weigh latency and recovery scope |
| "Consumer returning means the message finished" | False if the listener spawns async work and returns; ACK can precede side effects |
| "SAC prevents duplicate messages" | A crash after DB commit before ACK can trigger redelivery; idempotency is required |
| "Sending a failed message to DLQ preserves total order" | Later messages can be processed before the failed one is replayed |
| "SAC can be toggled via policy on an old queue" | SAC is a queue declaration argument; a migration plan is required |
| "A single SAC queue scales infinitely" | One active consumer caps throughput; partition when keys are independent |
| "Routing same orderId to the same partition guarantees order" | You still must control publish order and version checks at the write target |

## 13. Implementation Checklist

- [ ] Clarify whether the requirement is **queue-wide**, **per-aggregate**, or merely final-state update ordering.
- [ ] Declare queues with `x-single-active-consumer=true` up front; verify arguments on running queues.
- [ ] When running multiple replicas, verify only one consumer is **active** while others stay registered.
- [ ] Configure a synchronous listener and `prefetchCount=1` for a simple sequential pipeline.
- [ ] ACK only after processing/transactions succeed; distinguish Spring AUTO mode from broker auto-ack.
- [ ] Enforce stable `eventId` and durable deduplication; lost ACKs must not duplicate side effects.
- [ ] Enforce `aggregateVersion` or sequence guards if outputs must respect business order.
- [ ] Define failed-event handling: bounded retries, pausing, DLQ, and gap recovery.
- [ ] Verify DLX/DLQ, routing keys, and bindings; ensure replay does not create loops.
- [ ] Use publisher confirms/returns and an outbox on producers if losing events between DB commit and publish is unacceptable.
- [ ] Monitor queue depth, unacked count, active consumer, redeliveries, DLQ, processing latency, and event age.
- [ ] If higher throughput is needed, partition by a stable key and plan migrations before changing partition counts.
- [ ] Test failover at both points: **before commit** and **after commit but before ACK**.

## 14. Summary

RabbitMQ **Single Active Consumer** is a practical way to maintain **one active consumer per queue** while keeping standby consumers ready to take over if the current instance fails. In Spring AMQP, the setup typically pairs the `x-single-active-consumer=true` queue argument with a synchronous `@RabbitListener`, `prefetchCount=1`, post-processing ACKs, and a bounded error path.

However, **sequential consumption does not automatically produce exactly-once or strictly ordered business processing**. Producers can publish out of order, messages can redeliver after failover, events can enter the DLQ and replay late, or listeners can introduce internal parallelism. For critical data, preserve `eventId` and `aggregateVersion`, write idempotent consumers, define version-gap handling, and observe the entire pipeline.

When a single queue becomes a bottleneck, scale by **partitioning queues by business key** and enabling SAC per partition, rather than simply adding standby replicas on the same queue. This preserves ordering exactly where needed while retaining scalability, failover, and end-to-end reliability in **SPRING_AMQP** systems.

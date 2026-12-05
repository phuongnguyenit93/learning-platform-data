# Multiple Consumers, Prefetch, and Out-of-Order Processing Completion

In RabbitMQ, a queue can receive messages in `M1 → M2 → M3` order, yet a Spring AMQP application may **complete processing in `M2 → M3 → M1` order**. This situation easily occurs when multiple `@RabbitListener` instances compete for messages, each consumer takes a different amount of time, or a delivery fails and is redelivered.

For independent tasks such as generating thumbnails, sending notifications, or computing metrics across different users, out-of-order completion is usually acceptable. However, for a sequence of events belonging to **the same order**—`CREATED (v1)`, `PAID (v2)`, `CANCELLED (v3)`—out-of-order processing can overwrite newer state with older state, trigger wrong side effects, or leave inconsistent results.

This lesson belongs to the **Ordering and Concurrency** chapter of the `SPRING_AMQP` module. It combines `RabbitTemplate`, exchanges, queues, bindings, `@RabbitListener`, consumer acknowledgements, prefetch, retries, and dead-lettering to explain the limits of FIFO and how to design reliable asynchronous processing.

After this lesson, you will be able to:

- Distinguish **enqueue order**, **delivery dispatch order**, **processing start order**, **commit order**, and **ack order**.
- Explain why increasing consumer count or `prefetchCount` increases in-flight messages but **does not guarantee ordered completion**.
- Predict the impact of redelivery, retry, `basicAck`, and `basicNack` on an event stream.
- Configure Spring AMQP for either **high throughput** or **order preservation**, depending on requirements.
- Design **per-business-key** ordering using partitioning/sharding, sequence numbers, transactions, and idempotency.

## 1. Five Ordering Concepts to Separate

Before discussing configuration, specify concretely what "in order" refers to:

| Ordering Type | Question | Can Be Altered By |
| --- | --- | --- |
| **Publish/enqueue order** | In what order does the broker receive and enqueue messages? | Multiple publishers, connections/channels, routing, priority, queue policy |
| **Delivery order** | Which consumer receives which message, and when? | Multiple consumers, prefetch credits, requeue/redelivery |
| **Start order** | Which message does a listener begin processing first? | Thread scheduling, different consumers, async dispatch |
| **Commit/completion order** | Which database write or side effect finishes first? | I/O latency, locks, transactions, retries, thread scheduling |
| **Ack order** | Which delivery's acknowledgement reaches the broker first? | Commit timing, manual ack, network errors |

A queue normally prioritizes delivering messages in the order they were enqueued under standard conditions, yet **makes no global commitment that all consumers will commit in that order**. Nor is there any guarantee that two independent publishers will publish events for the same entity in business order just because each publisher called `RabbitTemplate.convertAndSend(...)` successfully.

When speaking of FIFO, always state the **scope**: one queue, a serialized publish stream, one active consumer, no returned deliveries, and synchronous listener processing. Changing any of those conditions can change the observed behavior.

### Running Example

An order `ORD-42` has three events:

| Event | Business Sequence | Target State | Illustrative Processing Time |
| --- | --- | --- | --- |
| `E1` | `version=1` | `CREATED` | 800 ms |
| `E2` | `version=2` | `PAID` | 80 ms |
| `E3` | `version=3` | `CANCELLED` | 120 ms |

Suppose the broker enqueued `E1, E2, E3` in order. If three consumers are waiting and all three receive messages close together, state may be updated in **`PAID → CANCELLED → CREATED`** order if the application writes `status` directly without checking the sequence. The final value `CREATED` is wrong, even though every message was acked successfully.

**Key insight:** this is a **business correctness bug**, not necessarily a RabbitMQ message loss error. Durable queues, persistent messages, and publisher confirms will not detect state overwritten out of order.

## 2. What Do Multiple Competing Consumers Do to One Queue?

In Spring AMQP, configuring concurrency greater than one causes the listener container to create multiple **competing consumers** reading from the same queue. The broker distributes deliveries based on which consumer has capacity and prefetch availability; it does not wait for one consumer to finish before handing the next message to another consumer.

```mermaid
flowchart LR
    P["RabbitTemplate<br/>E1 → E2 → E3"] --> X["orders.events"]
    X --> Q["orders.updates<br/>queue"]
    Q -->|"E1"| C1["Consumer A<br/>800 ms"]
    Q -->|"E2"| C2["Consumer B<br/>80 ms"]
    Q -->|"E3"| C3["Consumer C<br/>120 ms"]
    C2 -->|"Finishes first"| D["Order DB"]
    C3 -->|"Finishes second"| D
    C1 -->|"Finishes last"| D
```

**Illustrative timeline** (not a fixed dispatch rule):

| Time | Consumer A | Consumer B | Consumer C | Database Sees |
| --- | --- | --- | --- | --- |
| 0 ms | Receives `E1`, processing | Receives `E2`, processing | Receives `E3`, processing | Initial state |
| 80 ms | Still running | Commits `E2`, acks | Still running | `PAID` |
| 120 ms | Still running | Ready for another message | Commits `E3`, acks | `CANCELLED` |
| 800 ms | Commits `E1`, acks | — | — | `CREATED` if overwritten unguarded |

Conclusion from the example: **delivery order does not determine commit order when deliveries are processed concurrently**. This happens even when all three consumers operate properly and there are zero retries.

### 2.1. Delivery Tag Is Not a Global Sequence Number

RabbitMQ assigns incrementing `deliveryTag` values **within each AMQP channel**. Three consumers typically have separate channels, so `E1`, `E2`, and `E3` can all carry `deliveryTag=1` on three different channels.

`deliveryTag` is used to `basicAck`/`basicNack` a delivery on **the exact channel that received it**, not to compare ordering across consumers or serve as an order sequence. Taking a tag from channel A and acking it on channel B can cause the broker to close the channel because the tag is invalid there.

### 2.2. Consumer Count and Processing Thread Count

With `SimpleMessageListenerContainer`, `concurrentConsumers` sets the number of consumers running in parallel; `maxConcurrentConsumers` sets the ceiling if dynamic scaling is enabled. Set both to the same value for a fixed consumer count during testing.

With `DirectMessageListenerContainer`, the threading model and properties differ; do not mechanically apply every `SimpleMessageListenerContainer` property. The Java examples in this lesson use **`SimpleRabbitListenerContainerFactory`**.

## 3. Prefetch Is an Unacked Delivery Limit, Not an Ordering Mechanism

RabbitMQ supports QoS/prefetch to limit the number of **unacknowledged deliveries** the broker lets a consumer hold. In typical Spring AMQP usage, `prefetchCount=N` caps outstanding deliveries **per consumer**, which does not mean the container must process N messages concurrently.

Configuration example:

```text
concurrentConsumers = 3
prefetchCount       = 5

Outstanding deliveries can reach 3 × 5 = 15
(if consumers have enough delivered and unacked messages).
```

This is the maximum in-flight message count allowed by prefetch in the simple case, **not 15 processing threads**. With a synchronous listener and one processing thread per consumer, three consumers can actively process three messages simultaneously; the extra prefetched messages wait buffered on the client/consumer side.

| Configuration | What Changes | What **Cannot** Be Inferred |
| --- | --- | --- |
| 1 consumer, `prefetch=1` | One unacked delivery at a time | Does not guarantee two independent publishers emit in business order |
| 1 consumer, `prefetch=20` | Can hold up to 20 unacked deliveries | Does not automatically become 20 parallel executions if the listener is synchronous |
| 3 consumers, `prefetch=1` | At most ~3 unacked deliveries at the same time | **Does not preserve completion order** across the three consumers |
| 3 consumers, `prefetch=20` | Can have up to ~60 outstanding deliveries | Does not guarantee linear throughput scaling; larger redelivery blast radius on disconnect |

**Common misconception:** simply setting `prefetch=1` preserves queue-wide order. This is **false whenever multiple consumers exist**: three consumers with `prefetch=1` can still receive three different events and finish out of order.

Additionally, if the application actively offloads work to a thread pool or runs asynchronously and acks from separate execution paths, even a single logical consumer can lose completion order. When strict ordering is required, control **both consumer count and how the listener executes and times its ack**.

## 4. Configuring a Parallel Processing System with Spring AMQP

Suppose the producer publishes each order update to direct exchange `orders.events` with routing key `order.updated`. Queue `orders.updates` receives messages via binding. Let's configure three consumers and prefetch five.

### 4.1. Exchange, Queue, Binding, and Container Factory

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderUpdatesConfig {
    @Bean
    DirectExchange ordersEventsExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue ordersUpdatesQueue() {
        return QueueBuilder.durable("orders.updates").build();
    }

    @Bean
    Binding ordersUpdatesBinding(Queue ordersUpdatesQueue,
                                 DirectExchange ordersEventsExchange) {
        return BindingBuilder.bind(ordersUpdatesQueue)
                .to(ordersEventsExchange).with("order.updated");
    }

    @Bean("parallelOrderFactory")
    SimpleRabbitListenerContainerFactory parallelOrderFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(3);
        factory.setMaxConcurrentConsumers(3);
        factory.setPrefetchCount(5);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        return factory;
    }
}
```

This configuration targets **throughput**, using a durable queue and a direct exchange with a deterministic binding. It **does not maintain commit order for the same `orderId`**; business-layer mechanisms must be added if events have ordering dependencies.

With `AcknowledgeMode.AUTO`, the container manages acks and exception handling according to its configuration; `MANUAL` is used here to make post-commit ack responsibility explicit. Never invoke `basicAck` manually inside a listener managed by AUTO ack without an explicitly framework-supported reason.

### 4.2. Producer: Event ID and Sequence Must Come from Business Logic

Each update needs at least a stable event identifier and a sequence scoped to the order. For example, a simple payload `ORD-42|2|PAID`:

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class OrderUpdatesPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderUpdatesPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId, long version, String status) {
        String payload = orderId + "|" + version + "|" + status;
        rabbitTemplate.convertAndSend(
                "orders.events", "order.updated", payload,
                message -> {
                    message.getMessageProperties().setMessageId(
                            orderId + ":" + version);
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

In this example, `orderId + ":" + version` serves as an **event ID** only if the domain guarantees each version of an order corresponds to exactly one event. If multiple events can share a version, use a distinct event UUID/ID preserved across retries, while still carrying `orderId` and `version` separately for order control.

**The emitting source must assign versions correctly.** If multiple threads/publishers update the same order and increment local counters independently, duplicate or inverted versions can arise. Assign sequences via an aggregate/database transaction and record events using a **transactional outbox** in the same state-update transaction. Publisher confirms/returns tell you broker delivery status, but **do not automatically fix business order emitted incorrectly by multiple publishers**.

## 5. Listener: Proper Post-Commit ACK Still Does Not Preserve Order

A parallel listener commonly follows this pattern:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.stereotype.Component;

@Component
public class OrderUpdatesListener {
    private final OrderProjectionService service;

    public OrderUpdatesListener(OrderProjectionService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.updates",
            containerFactory = "parallelOrderFactory")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        try {
            String raw = new String(
                    message.getBody(), StandardCharsets.UTF_8);
            // Parse requires three parts: orderId|version|status.
            OrderUpdate event = OrderUpdate.parse(raw);

            // Separate Spring bean with database transaction and idempotency.
            service.applyInOrder(event);
            channel.basicAck(tag, false);   // ACK only after commit
        } catch (IllegalArgumentException ex) {
            channel.basicReject(tag, false); // Permanent bad data -> DLQ
        } catch (SequenceGapException ex) {
            // Illustrates retry signal. Production needs backoff and limits.
            channel.basicNack(tag, false, true);
        } catch (TransientDataAccessException ex) {
            channel.basicNack(tag, false, true);
        }
    }
}
```

`OrderUpdate`, `OrderProjectionService`, and `SequenceGapException` are application-implemented domain classes; the version-control logic is described in Section 8. In a real implementation, the parser must clearly classify invalid inputs, the service needs transactions/unique constraints, and the listener must handle exceptions outside the sample cases under a clear error policy.

Here, each message is acked only **after** `applyInOrder` finishes and the transaction commits. That prevents the broker from deleting the message before the database persists it, yet **does not guarantee ordering** if `applyInOrder` blindly executes `UPDATE orders SET status = :status` without matching the sequence.

### 5.1. Be Careful with `multiple=true`

`basicAck(tag, false)` acknowledges **one delivery**. In AMQP, `basicAck(tag, true)` acknowledges **all unacked deliveries with tags less than or equal to `tag` on the same channel**. It does not mean "ack messages with business version less than or equal to this version," and it cannot ack messages on another channel.

If asynchronous processing on **the same channel** allows delivery tag 12 to finish before tag 11, calling `basicAck(12, true)` will acknowledge tag 11 while it is still mid-flight. Conversely, `basicNack(12, true, true)` can requeue multiple pending deliveries. When acknowledging independently, use `multiple=false` and stick to the original channel.

**Never use delivery tags to establish business order.** Event versions must be issued by the producer/domain and remain stable across all redeliveries.

## 6. Redelivery Makes Ordering Harder

Even when a queue initially receives `E1 → E2 → E3` in order, a failed delivery can be returned to the queue:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C1 as Consumer A
    participant C2 as Consumer B
    B->>C1: E1 (version 1)
    B->>C2: E2 (version 2)
    C2-->>B: ACK E2 first
    Note over C1: E1 fails or connection drops
    C1-->>B: NACK/requeue E1 or channel closes
    B->>C2: Redelivery E1 (after E2)
    C2-->>B: ACK E1 after processing
```

With `requeue=true`, RabbitMQ tries to put the message back near its original position in the queue, but with multiple consumers and deliveries in flight, **exact placement and redelivery order are not guaranteed to match the initial stream**. An unacked message can also be redelivered by the broker when its channel/connection closes, even if the database already committed before the ack reached the broker.

| Scenario | Ordering Impact |
| --- | --- |
| `basicNack(tag, false, true)` | Delivery may return to the queue and be delivered after a higher-version message |
| Consumer dies before ack | All associated unacked deliveries are requeued; processing order can change |
| Retry queue using TTL + DLX | Message leaves the main stream and returns later than newer messages |
| DLQ and manual replay | Old events can reappear after newer versions have already been processed |
| Multiple independent publishers | Arrival order in the queue can diverge from business order from the start |
| Message priority / different routing paths | Dequeue order can differ from expected publish order |

**Distinguish redelivery from duplicate execution:** the `redelivered` flag shows the broker marked a message as previously delivered, **not** whether prior processing committed. The business layer must use event IDs and idempotent transactions to decide whether to apply side effects again.

## 7. When Is Out-of-Order Completion Acceptable?

Not every workload requires serializing every message.

| Workload | Order-Dependent? | Design Approach |
| --- | --- | --- |
| Sending independent emails to different recipients | Usually no | Multiple consumers, tuned prefetch, idempotency by notification ID |
| Generating thumbnails for independent images | Usually no | Parallel workers; ack after image is stored |
| Updating status of **the same** order | Yes | Single active consumer, partition by orderId, or version checks |
| Adding independent transaction counts to a counter | Possibly low dependency if addition is commutative | Atomic increment + dedup; check display/side-effect rules |
| Applying ledger/balance entries with limits and balance checks | Usually yes | Transaction/serialization by accountId and sequence |
| Syncing latest price snapshot | Newer snapshot may arrive before older one | Monotonic version, accept only newer version; define data contract clearly |

**Golden rule:** "events can be processed independently" must be proven from business semantics, not assumed merely because they arrive in separate messages. Two events updating the same aggregate typically require order coordination even if neither raises an exception individually.

## 8. Three Strategies for Preserving Order

### 8.1. Simple Approach: One Consumer, Prefetch One

For low workloads, a single queue with a single consumer processing **synchronously** and acking after commit is the easiest approach to reason about:

```java
@Bean("orderedOrderFactory")
SimpleRabbitListenerContainerFactory orderedOrderFactory(
        ConnectionFactory connectionFactory) {
    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setConcurrentConsumers(1);
    factory.setMaxConcurrentConsumers(1);
    factory.setPrefetchCount(1);
    factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
    return factory;
}
```

This is **a partial configuration method** placed in a `@Configuration` class with imports similar to Section 4. When running multiple application instances, each instance can still create one consumer for that queue; setting concurrency to one per instance **does not mean the whole cluster has only one consumer**.

To make the broker allow **only one active consumer at a time** even across multiple instances, declare the queue with the `x-single-active-consumer=true` argument **at creation time**:

```java
@Bean
Queue orderedOrdersQueue() {
    return QueueBuilder.durable("orders.ordered")
            .withArgument("x-single-active-consumer", true)
            .build();
}
```

This is **a separate queue** for the sequential mode example; do not reuse the existing `orders.updates` name if you want to change queue arguments at runtime. RabbitMQ does not allow arbitrary modification of immutable queue arguments on an already declared queue. In a complete setup, you need bindings and a listener targeting `orders.ordered`, using the single-consumer/prefetch-one factory above.

**Single Active Consumer (SAC)** allows standby consumers while the broker selects only one consumer to receive deliveries at a time. If the active consumer disconnects, the broker fails over to another consumer. SAC maintains a single sequential dispatch stream at the broker; it **does not turn multi-source publishes into a valid business sequence**, does not eliminate duplicates after failover, and does not protect against listeners spawning parallel tasks or acking too early.

With `prefetch=1`, a synchronous listener, one active consumer, and a source emitting events per key in order, the likelihood of processing deliveries in order increases substantially. The trade-off is that **one slow or failing message can block the entire queue**.

### 8.2. Increasing Throughput: Partitioning Queues by Business Key

When many orders must be processed concurrently while preserving order **within each order**, partition using a stable key:

```text
shard = stableHash(orderId) % 4

orders.events exchange
  routingKey=orders.shard.0 -> orders.shard.0 -> 1 active consumer
  routingKey=orders.shard.1 -> orders.shard.1 -> 1 active consumer
  routingKey=orders.shard.2 -> orders.shard.2 -> 1 active consumer
  routingKey=orders.shard.3 -> orders.shard.3 -> 1 active consumer

All events for the same orderId always enter the same shard.
Different orderIds can process concurrently on different shards.
```

You can use a direct exchange and declare four corresponding bindings. The producer picks the routing key from `orderId`. If you prefer not to maintain hashing/routing yourself, evaluate the consistent-hash exchange plugin or another platform-appropriate partitioning mechanism, verifying deployment support first.

**Design constraints:**

- The hash function must be **consistent across all producers**; do not rely on `String.hashCode()` paired with ad-hoc shard-count changes without a migration plan.
- Never scale shard counts by simply changing `%4` to `%8` while backlog exists: the same `orderId` can switch queues, letting newer versions overtake older ones still sitting in the previous shard. You need a drain/migration process and version routing.
- Each shard needs at most one **state-applying** stream at a time if relying on queue arrival order; SAC + synchronous processing can enforce this.
- **Same shard does not fix wrong upstream publish order.** Producers must assign sequences properly and publish via an outbox with per-aggregate ordering; retries/delays can still disrupt delivery order.
- A failure on one event can block a shard shared by many `orderId` values; choose shard granularity based on throughput, latency, and recovery needs.

### 8.3. Enforcing Order with Sequences and Database Transactions

Another option lets multiple consumers process concurrently while **protecting state in the database**. Each event carries `orderId`, `eventId`, and a sequential aggregate `version`. The database stores `last_applied_version`:

```text
If version == last_applied_version + 1:
    Apply state in transaction, record eventId, increment version.
If eventId was already processed:
    Skip side effects, acknowledge delivery.
If version > last_applied_version + 1:
    Gap detected -> hold/wait for preceding version.
If version <= last_applied_version but eventId is unknown:
    Conflict or stale event -> handle per data contract;
    do not blindly treat every case as a duplicate.
```

Suppose a projection row is initialized per `orderId` with `last_applied_version=0`. The following conditional update prevents overwriting with older versions:

```sql
UPDATE order_projection
SET status = :newStatus,
    last_applied_version = :version
WHERE order_id = :orderId
  AND last_applied_version = :version - 1;
```

If the statement affects **one row**, that version can be applied; update related tables and record `eventId` in **the same transaction**. If it affects **0 rows**, do not ack immediately as success—determine why: already processed, missing prior version, missing aggregate, or conflict. You can read the row with a lock (`SELECT ... FOR UPDATE`), use optimistic locking/unique constraints, and enforce event-specific rules.

A reliable event-processing design simultaneously needs:

1. **Idempotency:** a `processed_events(consumer_name, event_id)` table with a unique constraint; marker and state changes commit in a single transaction.
2. **Ordering:** `last_applied_version` or aggregate-specific version rules; never overwrite newer state with older events.
3. **Gap handling:** when v3 arrives before v2, keep v3 in a pending/inbox store to retry once v2 appears, or use delayed retry with backoff; **never ack and discard v3** if it is a required delta event.
4. **Conflict handling:** if two events with different IDs claim the same version, flag a conflict and investigate upstream; do not silently pick the last arrival.
5. **Recovery:** alert on prolonged gaps, locate missing events, replay from outbox/DLQ, and reconcile projections.

**One valid exception:** for **full-snapshot** events where only the latest state matters, you can intentionally apply `version > currentVersion` and ignore stale snapshots. For **delta/command** events like `Debit(100)` or `AddItem`, skipping intermediate versions loses business operations. State the data contract explicitly before picking a strategy.

## 9. Why Immediate Retry Makes Ordering Worse

In the Section 5 listener, upon seeing `SequenceGapException`, the example called `basicNack(tag, false, true)`. The broker can redeliver the message almost immediately before the missing prior version arrives, causing:

- **Hot loop:** v3 is requeued repeatedly, burning CPU/network, flooding logs, and starving the consumer from handling v2.
- **Head-of-line blocking:** if a shard has one consumer and prefetch one, the failing message blocks the entire shard; rapid retries monopolize processing.
- **Reordering risk:** if v3 moves to a TTL retry queue and returns later, v4/v5 may arrive ahead of it.
- **Duplicate risk:** if the service commits and the ack is lost, the broker redelivers; idempotency is needed even for non-gap retries.

Therefore, production should use **bounded delayed retries**, a **pending-events table** keyed by `orderId/version`, or a monitored dependency queue. Once v2 is applied, a worker can wake v3 from pending and apply it next. Set a reasonable timeout threshold to escalate if a version is permanently missing.

When using a DLQ, note that moving a message to dead-letter does not mean the business chain finished. If v2 enters the DLQ while v3/v4 wait on a gap, a repair-and-replay workflow is needed to restore the chain rather than automatically skipping the gap.

## 10. Ack, Transactions, and Idempotency with Multiple Consumers

Commit order and ack order are two different things. When `service.applyInOrder(...)` commits to the database and the process dies before calling `basicAck`, the broker can redeliver the same event to another consumer:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant A as Consumer A
    participant D as Database
    participant C as Consumer B
    B->>A: E2 (order=ORD-42, version=2)
    A->>D: Commit v2 + processed_events(E2)
    Note over A,B: A disconnects before ACK
    B->>C: Redeliver E2
    C->>D: Check eventId/version
    D-->>C: E2 already processed; skip re-applying
    C-->>B: basicAck (on C's channel)
```

Database `@Transactional` does not create an atomic transaction with RabbitMQ consumer acks. Combining **at-least-once delivery + idempotent transactions** is the standard way to avoid duplicate side effects. If the consumer also calls external APIs, local DB idempotency is not enough: use idempotency keys at the target API, an outbox, or state/reconciliation mechanisms.

Publisher confirms do not govern commit order either. They confirm the broker accepted the publish from `RabbitTemplate`, whereas completion order depends on consumers and the database. Do not treat confirm timestamps or `deliveryTag` as substitutes for business sequences.

## 11. Choosing Configuration Based on Needs: Throughput vs. Ordering

| Goal | Consumer/Prefetch | Business Mechanism | Trade-off |
| --- | --- | --- | --- |
| Process many **independent** tasks | Multiple consumers, measured prefetch | Idempotency, post-commit ack, retry/DLQ | Out-of-order completion |
| **Queue-wide** ordering under synchronous handling | SAC or single cluster-wide consumer; prefetch 1 | Ordered producer, post-commit ack, redelivery control | Low throughput; one slow message blocks the queue |
| Ordering **per orderId/accountId** with throughput | Partition into shards by key, one active consumer per shard | Sequence + event ID + outbox | Shard management and resharding complexity |
| Multiple consumers on one queue, still preserving valid state | Concurrency sized to DB capacity; tuned prefetch | Row locks/optimistic locking, version + pending inbox | Gap handling, lock contention, and complex retries |
| Only the latest snapshot matters | Concurrent processing allowed | Compare version, update only if newer | Unusable for deltas that must all be applied |

There is no universally optimal `prefetchCount`. Higher prefetch reduces broker round-trip wait time, but more outstanding deliveries mean more messages redelivered if a consumer dies. Lower prefetch limits outstanding scope but can reduce throughput when processing is very fast relative to network latency.

The deciding factor is not merely "fast vs. slow," but **the business invariant to preserve**: must every event be applied or only the final state, and must order hold globally or only per aggregate.

## 12. Experimental Verification: Observing Both Delivery and Completion Order

Set up a test RabbitMQ topology with `orders.events`, queue `orders.updates`, and three consumers from Section 4. Include event ID, order ID, and version in logs; watch `messages_ready`, `messages_unacknowledged`, consumer count, and redelivery count.

1. **Sequential baseline:** run one consumer, prefetch one, producer sends v1, v2, v3 sequentially. Have the listener process synchronously. Record start, commit, and ack order to establish a baseline.
2. **Three consumers with varied processing times:** run concurrency three, prefetch one; make v1 take 800 ms, v2 80 ms, v3 120 ms. Observe commits in `v2 → v3 → v1` order even though the broker received `v1 → v2 → v3`. With version checks, early events must wait or safely retry instead of overwriting state.
3. **Increase prefetch while keeping one consumer:** from 1 to 10. With a synchronous listener, verify that higher prefetch **does not automatically create 10 parallel executions**; unacked count can increase.
4. **Keep prefetch one with multiple consumers:** send three independent events with varying delays; verify `prefetch=1` does not guarantee completion order across consumers.
5. **Crash after commit before ack:** stop the consumer after writing state and event ID but before ack. Restart; verify the event redelivers and the idempotency table prevents applying state a second time.
6. **Version gap:** enqueue v3 before v2. Verify projection does not jump illegally; pending/retry applies v2 first and then v3, or raises an alert if v2 is overdue.
7. **Poison message and DLQ:** cause v2 to fail permanently. Verify v3 waits on the gap, the DLQ holds the event for investigation, and the system does not silently report the order complete.
8. **Single active consumer failover:** on a test SAC queue, stop the active consumer and observe the standby consumer take over deliveries. Verify redeliveries do not duplicate side effects and projection order stays intact.

### Essential Logging and Metrics

Log at minimum `eventId`, `aggregateId/orderId`, `version`, listener instance, consumer tag, delivery tag, `redelivered`, start timestamp, commit timestamp, ack/nack, and outcome. Delivery tags are useful only alongside **channel** identification, never as a global sequence.

Monitor:

- **RabbitMQ:** `messages_ready`, `messages_unacknowledged`, `consumer_count`, deliver/ack/redeliver rates, DLQ depth, queue health.
- **Spring listener:** active concurrency, p95/p99 processing latency, prefetch, exceptions/retries, connection drops.
- **Business:** rate of `version gap` events, gap wait duration, blocked duplicates, version conflicts, rollbacks, and aggregates in inconsistent states.
- **End-to-end latency:** time from outbox write to projection commit for each version, compared per aggregate.

If throughput rises while gaps/duplicates/rollbacks rise too, "optimizing" concurrency may be hurting correctness and recovery cost.

## 13. Common Design Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| "Queue is FIFO, so every listener processes in order" | Queue FIFO does not guarantee commit order across multiple consumers | Define ordering scope; use single consumer or sequence/partitioning |
| "`prefetch=1` is enough to preserve order" | Multiple consumers still process concurrently | Limit total active consumers or enforce version checks |
| "One consumer is always in order" | Async tasks, multiple producers, and requeues can break order | Process synchronously, size prefetch carefully, enforce clear producer contracts |
| "Larger delivery tag means newer business version" | Tags are valid only within one channel | Attach business `aggregateId` and `version` |
| "Acking the newest message acks the whole older chain" | `multiple=true` follows channel delivery tags, not business sequences | Ack individually or only ranges that truly succeeded |
| "Immediate retry is safe" | Causes hot loops, reordering, and blocks other events | Use backoff, delayed retry/pending table, limits, and DLQ |
| "Just discard old events" | For delta events, skipping an operation corrupts state | Distinguish snapshots vs. deltas and check for gaps |
| "A DB unique constraint on orderId stops all duplicates" | Duplicate events can trigger other side effects or carry different versions | Use unique event IDs, transactions, version checks, and external API idempotency |

## 14. Self-Check Questions

1. RabbitMQ enqueues `E1 → E2 → E3` and has three consumers. Why can `E2` commit before `E1` even though the broker dispatched in order?
2. With `concurrentConsumers=3` and `prefetchCount=5`: how many deliveries can be outstanding in the simple case? Does that mean 15 threads are processing concurrently?
3. Why does `prefetch=1` still fail to guarantee commit order when three competing consumers exist?
4. Can `deliveryTag` be used to compare events from two different channels? Why or why not?
5. A consumer commits v2 and loses its connection before ack; the broker redelivers v2. How do you ack safely without applying side effects a second time?
6. When v3 arrives before v2, how does correct behavior differ between snapshot events and delta events?
7. How does SAC differ from setting `concurrentConsumers=1` on each application instance?
8. Why can scaling shards from four to eight by directly changing `hash(key) % N` break per-key ordering?
9. If a previous version goes to the DLQ while a later version is waiting, why can't receiving a confirm/ack for the later version be considered business success?

## References

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue characteristics, ordering, requeue, and delivery conditions.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): competing consumers, Single Active Consumer, and behavior when consumers change.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): `basic.qos`, unacked delivery limits, and how RabbitMQ applies per-consumer prefetch.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, `basicAck`/`basicNack`, redelivery, and guarantee levels.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): failed message handling, dead-lettering, and impact on order.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): listener container concurrency configuration.
- [Spring AMQP — Listener Container Properties](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, acknowledge mode, and related properties.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener` and message handler methods.

# Multiple Producers, Multiple Channels, and Observed Real-World Ordering

RabbitMQ is often described as a system that places messages into a queue and delivers them in **FIFO** (*first in, first out*) order. That description is useful, yet insufficient to conclude that tasks in a **Spring AMQP** system will complete in the right business order. When there are **multiple producers, multiple channels, multiple consumers, retries, or asynchronous processing**, at least four distinct orders exist: event origination order, broker queue enqueue order, message delivery order, and application completion order.

In the **Ordering and Concurrency** chapter of the **SPRING_AMQP** module, this lesson analyzes ordering boundaries when an application uses `RabbitTemplate`, exchanges, queues, bindings, and `@RabbitListener`. From there, we will practice identifying ordering violations, instrumenting events verifiably, and choosing appropriate designs when order must be guaranteed **per order or account**.

## 1. Define "Order" Before Asking Whether RabbitMQ Guarantees It

Suppose order `O-42` emits three events:

~~~text
v1: OrderCreated
v2: OrderPaid
v3: OrderShipped
~~~

The business application expects `v1 → v2 → v3`. However, several different orders can be observed:

| Observation Point | Meaning | Who Decides? |
|---|---|---|
| **Business order** | State version, e.g., `v1, v2, v3` | Database, aggregate update logic, or event store |
| **Publish call order** | Moment the application invokes `convertAndSend` | Multiple producers/threads |
| **Channel order** | Sequence of publish commands sent over one AMQP channel | Client and protocol on that channel |
| **Queue enqueue order** | Order in which the broker places messages into a specific queue | Broker, routing, and concurrent publishing channels |
| **Delivery order** | Sequence in which the broker delivers messages to consumers | Queue, prefetch, consumer count, and redelivery |
| **Processing start order** | Listener or task begins processing each message | Container, thread pool, and application |
| **Completion/ACK order** | Business side effect finishes or ACK is sent | Processing duration, retries, transactions, and ACK policy |

**Enqueue order does not equal business completion order.** Seeing `OrderPaid` in logs before `OrderCreated` does not by itself prove the broker misordered messages: two log lines can come from two threads, two machines with skewed clocks, or one callback finishing faster.

To analyze accurately, attach `eventId`, `aggregateId`, and a **business sequence number `version`/`sequence`** to messages. Timestamps and delivery tags cannot replace a business sequence.

## 2. Single Producer and Single Channel: A Narrow Guarantee Scope

The simple case:

~~~mermaid
flowchart LR
    P["Producer P1"] --> C["AMQP channel C1"]
    C --> E["Direct exchange"]
    E --> Q["Queue Q"]
    Q --> L["Single synchronous consumer"]
    P -.->|"publish A then B then C"| C
~~~

When one publisher sends `A`, then `B`, then `C` **sequentially on the same channel** to the same queue, the broker normally enqueues the messages in that publish order. If the queue has one consumer processing **synchronously**, without priorities, requeues, redeliveries, or path-altering mechanisms, the listener normally processes `A → B → C`.

This is a **conditional guarantee**:

- The protocol preserves the order of publish commands on **the same AMQP channel**. It assigns no global order across independent channels.
- The exchange decides the **destination**; order is meaningful only within **the same queue**. Different queues have independent deliveries and consumers.
- A FIFO queue does not turn every consumer-side processing pattern sequential. Multiple consumers or async tasks can finish out of delivery order.
- Messages that are requeued, dead-lettered and routed back, or prioritized by a priority queue may not keep the position observed in the happy path.

Therefore, saying "RabbitMQ guarantees order" is only useful when specifying **on which channel, in which queue, at which enqueue/delivery boundary, and under which processing conditions**.

## 3. Multiple Producers and Multiple Channels: No Global Publish Order

Two services emit events into `orders.events.x`:

~~~mermaid
sequenceDiagram
    participant P1 as Producer P1
    participant C1 as Channel C1
    participant P2 as Producer P2
    participant C2 as Channel C2
    participant Q as orders.events.q
    P1->>C1: publish OrderCreated (v1)
    P2->>C2: publish OrderPaid (v2)
    Note over C1,C2: Independent network, scheduling, and connections
    C2->>Q: broker receives v2
    C1->>Q: broker receives v1
    Note over Q: Actual enqueue order: v2, v1
~~~

Even though `P1` invoked publish before `P2` according to application clocks, message `v2` can reach the broker before `v1`. Within a specific queue, RabbitMQ still establishes an observable enqueue order, but that order reflects only **the order the broker received/enqueued messages**, not the order of business updates across different producers.

Example possibilities:

| Publish Source | Order on Each Channel | Possible Enqueue Order in the Same Queue |
|---|---|---|
| `P1/C1` sends `A1 → A2`; `P2/C2` sends `B1 → B2` | Each channel keeps its own order | `A1, B1, A2, B2` or `B1, B2, A1, A2` or any valid interleaving |
| Two producers send `OrderCreated(v1)` and `OrderPaid(v2)` | No ordering relationship between the two channels | `v1, v2` **or** `v2, v1` |
| One publisher sends sequentially but calls use different channels | No longer the same command stream on one channel | Cannot infer enqueue order from method call order |
| One channel sends `A → B` to queue Q | `A` precedes `B` in the publish stream | Normally Q enqueues `A` before `B`, absent routing/queue exceptions |

### 3.1. Sharing One RabbitTemplate Can Still Use Multiple Channels

`RabbitTemplate` is a convenient component for publishing from multiple threads; under the hood, it acquires channels via `ConnectionFactory` and a channel cache when configured. **Sharing a single `RabbitTemplate` instance does not mean all threads in the application publish sequentially over a single channel.**

Do not treat the log order of two `rabbitTemplate.convertAndSend(...)` calls on two threads as proof of the order the broker receives messages. Nor should multiple threads directly share a `com.rabbitmq.client.Channel` without synchronization: a channel is not a safe publishing conduit for arbitrary concurrent calls.

If **one thread** needs to send two messages in order over a single channel, Spring AMQP supports scoped operations via `RabbitTemplate.invoke(...)`:

~~~java
// Illustrative example: publisher confirms are enabled on the connection factory.
rabbitTemplate.invoke(ops -> {
    ops.convertAndSend("orders.events.x", "orders.event", createdEvent);
    ops.convertAndSend("orders.events.x", "orders.event", paidEvent);
    ops.waitForConfirmsOrDie(10_000);
    return null;
});
~~~

Within that scope, operations use a channel dedicated to the `invoke` call, avoiding the chance that separate calls grab different channels. **A scoped channel does not turn separate publishers into a global queue**; if two processes both update the same order, ordering must still be organized at the business layer.

### 3.2. Publisher Confirms Are Not Message Delivery Sequence Numbers

Publisher confirms indicate that the broker accepted or NACKed a publish on a channel. Confirm callbacks may arrive after a delay; when multiple messages are in flight, **callback order or Future completion order cannot be used as business order or consumer processing order**.

Key points:

- Delivery tags used for **publisher confirms** are counted per channel, not as a global message ID.
- Delivery tags used for **consumer ACKs** are likewise meaningful only on the channel that received that delivery; tags from two channels cannot be compared to infer order.
- `CorrelationData` links a confirm back to the publish call that sent it. It does not establish that `v1` must be processed before `v2`.
- A publisher confirm does not prove the consumer ACKed, wrote to the DB, or finished business processing.
- For messages that might fail to route, add `mandatory` and publisher returns to verify routing; a confirm ACK alone is not enough.

If business ordering across producers is needed, there must be a single place that **assigns sequences and coordinates publishing** (for example, an aggregate row in a database paired with a transactional outbox). You cannot deduce this order merely by waiting on confirms from two different channels.

## 4. One Queue, Multiple Consumers: Completion Order Can Invert

RabbitMQ distributes messages from a queue across active consumers. With two consumers having different processing times:

~~~mermaid
sequenceDiagram
    participant Q as Queue Q
    participant C1 as Consumer C1
    participant C2 as Consumer C2
    participant DB as Database
    Q->>C1: deliver A (version 1)
    Q->>C2: deliver B (version 2)
    C1->>C1: processing A takes 500 ms
    C2->>DB: writes B after 20 ms
    C2-->>Q: ACK B
    C1->>DB: writes A after 500 ms
    C1-->>Q: ACK A
    Note over DB: Completion order: B then A
~~~

In this example, the broker delivered `A` before `B`, yet the database observed `B` before `A`. This is a normal consequence of concurrent processing, not a queue FIFO bug.

In Spring AMQP:

- `SimpleMessageListenerContainer` (**SMLC**) with `concurrentConsumers > 1` has multiple consumers receiving from the same queue.
- `DirectMessageListenerContainer` (**DMLC**) with `consumersPerQueue > 1` also has multiple consumers per queue.
- `@RabbitListener(concurrency = "2-4")` can allow the consumer count to scale up/down depending on the container/factory; exact behavior should be checked against the container type and Spring AMQP version.
- Even with **a single consumer**, a listener that offloads tasks to an executor or returns a `CompletableFuture`/`Mono` can allow tasks to finish out of order when multiple messages are awaiting ACK.

**Prefetch is not a sequencer.** `prefetch=1` limits how many unacked deliveries a single consumer can hold at once; it helps achieve sequential processing when paired with one consumer and ACK after completion. With **two consumers**, each consumer can still receive one message and process in parallel. Conversely, `prefetch > 1` does not automatically invert order if a single synchronous listener processes sequentially on one thread; the risk comes from actual concurrency, retries, and how the application coordinates completion.

## 5. Ordering After Requeue, Retry, Dead-Lettering, and Consumer Recovery

Failure paths can break the assumption that "the first message must finish before the next message is processed."

~~~text
Initial queue:       [A(v1), B(v2), C(v3)]
Consumer handles A:  fails
A is requeued:       actual position depends on queue/concurrency state
Other consumer:      may complete B or C before A
~~~

In RabbitMQ, upon requeue, the broker attempts to place the message close to its original position when possible; because other deliveries and ACKs happen concurrently, the message can return near the head of the queue and **need not preserve the originally observed order**. Furthermore:

| Mechanism | Potential Effect |
|---|---|
| `basicNack(..., requeue=true)` | Message returns to the queue, can be redelivered quickly, and interleaves with other messages |
| Consumer/channel dies with unacked messages | Unacked messages are redelivered; previous business side effects may already have occurred |
| DLX → retry queue with TTL → work queue | `A` waits in the retry queue while `B` and `C` keep being processed |
| Spring Retry running inside the listener | Can block the consumer and increase latency; outcome depends on retry policy |
| Producer re-emits an old event | Duplicate events can appear after a newer version event |
| Priority queue | Message priority can change delivery order relative to publish order |
| Multiple queues receiving copies via fanout/topic | Each queue has its own consumer speed, retries, and ACKs; outcomes differ across queues |

Note: the `redelivered` flag indicates signs that a delivery was redelivered, **not** an exact retry count. The `x-death` header records dead-letter history only and does not fully count direct requeues or in-listener retries.

### Special Case: Poison Message

If events for an order must be processed strictly in sequence, sending `A(v1)` straight to dead-letter while continuing to process `B(v2)` can corrupt downstream state. One of these strategies is required:

1. **Pause the aggregate's event stream** when a version is missing; store later events in durable storage or wait to recover the missing event.
2. **Design operations to tolerate out-of-order arrival** using version checks and convergent state, applying newer events only when semantics permit.
3. **Halt the entire shard/queue** when absolute ordering is required and reduced throughput is acceptable, combined with alerting and controlled recovery.

Do not choose repeated `basicNack(requeue=true)` as a "wait for the right order" mechanism: the message can be returned to the queue and redelivered too rapidly, wasting resources and leaving the error unresolved.

## 6. Real-World Observation Using eventId, aggregateId, and Sequence

A trace might look like this:

| eventId | aggregateId | version | Producer/Channel | Publish Call Time | Processing Start Time | Completion |
|---|---|---:|---|---|---|---|
| `e101` | `O-42` | 1 | `P1/C1` | 10:00:00.100 | 10:00:00.280 | 10:00:00.780 |
| `e102` | `O-42` | 2 | `P2/C2` | 10:00:00.120 | 10:00:00.230 | 10:00:00.250 |
| `e103` | `O-42` | 3 | `P1/C1` | 10:00:00.150 | 10:00:00.400 | 10:00:00.470 |

Versions increment in business order, yet the consumer **starts processing v2 before v1** and **completes v2 and v3 before v1**. Looking only at log order or ACK timestamps makes it easy to falsely conclude that events were generated out of order.

At a minimum, record these fields:

- `eventId`: unique identifier for the event, **preserved across retries/republishes** of the same event.
- `aggregateId`: the key for which business ordering is required, such as `orderId` or `accountId`.
- `version` / `sequence`: monotonically increasing number **per aggregate**, assigned at the authoritative ordering source.
- `producerInstance`, `publishAttempt`, `correlationId`: trace send attempts and publisher confirms.
- `consumerName`, `consumerInstance`, `receivedAt`, `processedAt`, `redelivered`: analyze receive and completion times.
- `messageId` and error code: support investigating duplicates, retries, and dead-letters.

Do not use a random UUID `messageId` or a timestamp header to **compare order**. Clocks on two machines can drift; a publisher-generated timestamp is not the broker's "enqueue timestamp." RabbitMQ does not provide a default global sequence across all channels/queues that an application can use to reconstruct business order.

## 7. Hands-On: Sending Events from Multiple Producers to the Same Queue

First declare the topology:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderEventTopology {
    @Bean
    DirectExchange orderEventsExchange() {
        return new DirectExchange("orders.events.x", true, false);
    }

    @Bean
    Queue orderEventsQueue() {
        return QueueBuilder.durable("orders.events.q").build();
    }

    @Bean
    Binding orderEventsBinding(
            @Qualifier("orderEventsQueue") Queue orderEventsQueue,
            @Qualifier("orderEventsExchange") DirectExchange orderEventsExchange) {
        return BindingBuilder.bind(orderEventsQueue)
                .to(orderEventsExchange)
                .with("orders.event");
    }
}
~~~

Define the versioned event:

~~~java
import java.util.UUID;

public record OrderEvent(
        UUID eventId,
        UUID orderId,
        long version,
        String eventType) {}
~~~

Producer sending events:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class OrderEventPublisher {
    private final RabbitTemplate template;

    public OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(OrderEvent event) {
        template.convertAndSend(
                "orders.events.x", "orders.event", event);
    }
}
~~~

`RabbitTemplate` requires an appropriate `MessageConverter` (such as a JSON converter) if sending `OrderEvent` directly; otherwise, serialize the payload using the application's configured mechanism. The code above demonstrates routing; it **does not promise publisher confirms and does not establish cross-producer ordering**. For confirmed publishing, configure correlated confirms, returns, and mandatory routing and handle ACKs/NACKs accordingly; to avoid losing events after DB commit, use a transactional outbox.

Try running two producers in two processes calling `publish` concurrently for different versions. When consumer logs print versions in arrival order, you may observe various interleavings. Do not conclude "it is invariant that every run will invert" because scheduling is non-deterministic; a single test run might happen to produce the same order every time.

## 8. When Aggregate Order Is Required: Partition + One Active Consumer per Shard

If every order must pass through one queue with one consumer, sequential processing is easy to maintain, but throughput is capped. In practice, ordering is usually needed only **within a single order**; two independent orders can be processed in parallel.

Strategy:

1. Assign a **monotonic version per `orderId`** in the database when updating the order. When multiple producers touch the same order, the database/transaction must decide versions 1, 2, 3...
2. Compute a shard from `orderId` and route all events for the same order to **one fixed shard queue**.
3. Process each shard queue sequentially with **one active consumer**, ACKing after business work completes. `x-single-active-consumer` can be used when running multiple instances.
4. Verify the version at the consumer; if a missing or duplicate version is encountered, handle it explicitly. If *version n+1* must wait for *version n*, have a hold/gate mechanism rather than relying solely on broker delivery order.

~~~mermaid
flowchart TB
    P["Multiple producers"] --> S{"hash(orderId) % 4"}
    S -->|0| Q0["orders.shard.0.q"]
    S -->|1| Q1["orders.shard.1.q"]
    S -->|2| Q2["orders.shard.2.q"]
    S -->|3| Q3["orders.shard.3.q"]
    Q0 --> C0["One active consumer"]
    Q1 --> C1["One active consumer"]
    Q2 --> C2["One active consumer"]
    Q3 --> C3["One active consumer"]
~~~

### 8.1. Routing with a Direct Exchange

Example using **four fixed shards**. An `orderId` is hashed to a shard index; all events for that order use the same routing key:

~~~java
public final class OrderShard {
    public static final int SHARD_COUNT = 4;

    private OrderShard() {}

    public static String routingKey(java.util.UUID orderId) {
        int index = Math.floorMod(orderId.hashCode(), SHARD_COUNT);
        return "orders.shard." + index;
    }
}
~~~

~~~java
rabbitTemplate.convertAndSend(
        "orders.sharded.x",
        OrderShard.routingKey(event.orderId()),
        event);
~~~

For this example to run, you must declare direct exchange `orders.sharded.x`, four durable queues `orders.shard.0.q` through `orders.shard.3.q`, and bindings for the corresponding routing keys. UUID `hashCode()` is deterministic across Java JVMs for the same UUID; however, **changing `SHARD_COUNT` changes the routing key of many aggregates**. Scaling the shard count requires a routing migration and pending-state transition procedure so old and new events for the same order are not split across two queues concurrently.

This is **application-level partitioning logic**, without assuming the broker has Kafka-style native partitions. A consistent-hash exchange can be used when the plugin is installed and its routing rules are acceptable, though it is not required for this example.

### 8.2. Only One Active Consumer per Queue

Declare one sample shard; the remaining shards are analogous:

~~~java
@Bean
Queue orderShardZero() {
    return QueueBuilder.durable("orders.shard.0.q")
            .withArgument("x-single-active-consumer", true)
            .deadLetterExchange("orders.ordering.dlx")
            .deadLetterRoutingKey("orders.shard.0.failed")
            .build();
}
~~~

This example also configures a DLX for failed messages. In production, you must also declare exchange `orders.ordering.dlx`, an isolation queue, and a binding with routing key `orders.shard.0.failed`; without a dead-letter destination, rejecting without requeue can drop messages. Isolating failed messages also **does not automatically block** subsequent version events, so an aggregate recovery policy is needed.

RabbitMQ **single active consumer (SAC)** selects only one active consumer per queue at a time, even when multiple instances subscribe; other consumers stay on standby for failover. One active consumer **is not enough** to guarantee ordered completion if the listener spawns async tasks or ACKs before business side effects are persisted.

For a synchronous listener, you can use this factory:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;

@Bean("orderedFactory")
SimpleRabbitListenerContainerFactory orderedFactory(
        ConnectionFactory connectionFactory) {

    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setConcurrentConsumers(1);
    factory.setMaxConcurrentConsumers(1);
    factory.setPrefetchCount(1);
    factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
    factory.setDefaultRequeueRejected(false);
    return factory;
}
~~~

~~~java
@RabbitListener(
        queues = "orders.shard.0.q",
        containerFactory = "orderedFactory")
public void consume(OrderEvent event) {
    orderProjectionService.applyInTransaction(event);
}
~~~

`OrderProjectionService.applyInTransaction` is a placeholder business method: it writes the state and processed event ID inside a database transaction and throws an exception if processing fails. Equivalent listeners can be declared for the other three queues. With `AUTO` ACK, the container ACKs after the method returns normally; if the method throws, rejection/requeue behavior depends on the configured error handler and DLX.

**Additional prerequisite:** always govern retries/dead-lettering so `v3` is not processed while `v2` has not yet been applied when strict business ordering is required. `defaultRequeueRejected(false)` illustrates error handling via reject/DLX, **not automatic business ordering**. In systems with hard ordering invariants, subsequent versions must be blocked, durably buffered, or the shard consumer paused until the missing event is recovered.

### 8.3. One Queue per Shard Solves Only Half the Problem

If `Producer P1` and `Producer P2` both emit events for `O-42` from **two different channels**, the broker can still receive `v2` before `v1` even though both events route to the same shard. SAC will **sequentially process whatever order is in the queue**, meaning it can still process `v2` before `v1`.

For ordering to hold, **both ends** must be addressed:

- **Publishing side:** assign sequences and coordinate publishing per aggregate. A transactional outbox written in the same database transaction prevents lost events; the relay must maintain per-aggregate order when publishing—for example, one thread/partition per key or strict in-sequence publishing with bounded in-flight messages.
- **Consuming side:** apply only valid next versions and deduplicate; if a version is ahead of expected, hold it in a durable waiting store or raise an alert according to policy.

An outbox with multiple relays using `FOR UPDATE SKIP LOCKED` **does not automatically preserve order** if two relays simultaneously send two versions of the same aggregate. If ordering is required, row claiming and dispatching must prevent two workers from overtaking each other on the same aggregate.

## 9. Preventing Duplicates and Detecting Missing Versions at the Consumer

Example consumer tracking processed versions:

~~~sql
CREATE TABLE order_projection (
    order_id UUID PRIMARY KEY,
    last_applied_version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE consumed_order_event (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    event_version BIGINT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Processing algorithm inside **a single database transaction**:

~~~text
lock projection(orderId) row with SELECT ... FOR UPDATE

if eventId already exists in consumed_order_event:
    treat as duplicate; do not apply side effects again

else if event.version == last_applied_version + 1:
    update projection according to event
    INSERT consumed_order_event(eventId, orderId, event.version)
    UPDATE last_applied_version = event.version
    commit; ACK

else if event.version <= last_applied_version:
    verify this is a valid duplicate/stale event
    record metric or alert; do not roll state backward

else:
    intermediate version missing
    place event into durable hold store / pause aggregate / alert
    do not mark the higher version as applied
~~~

Do not simply take `max(version)` and discard any lower-version event if the system requires **every event to be processed in full**. A "last-writer-wins state snapshot" update might tolerate skipping older events; a sequence of "debit balance, award points, send invoice" cannot drop intermediate versions without losing business effects.

If the `order_projection` row does not yet exist, insert a row with version 0 safely before locking (for instance `INSERT ... ON CONFLICT DO NOTHING` in PostgreSQL). Concurrent transactions must lock on **the same orderId** so two consumers cannot apply the same version concurrently. A unique constraint on `event_id` enforces idempotency; you can add unique `(order_id, event_version)` if the domain guarantees strictly one event per version.

When a version is missing, choose a clear recovery policy: replay from outbox/event store, wait for the delayed event within an allowed timeout window, or transition to manual intervention. Do not keep an AMQP delivery unacked indefinitely just to wait for a missing message, as that consumes prefetch capacity and complicates recovery on consumer crash; any waiting store should be durable, time-bounded, and operationally observable.

## 10. One Message Sent to Multiple Queues: No Cross-Service Completion Order

With a fanout exchange or a topic exchange with multiple bindings, the same event can reach inventory, billing, and notification queues:

~~~mermaid
flowchart LR
    E["orders.events.x"] --> Q1["inventory.q"]
    E --> Q2["billing.q"]
    E --> Q3["notification.q"]
    Q1 --> C1["Inventory consumer"]
    Q2 --> C2["Billing consumer"]
    Q3 --> C3["Notification consumer"]
~~~

One service may finish `OrderShipped` before another service finishes `OrderPaid`. **There is no "shared ACK" across three queues**, and one queue's consumer speed tells you nothing about another queue's order.

If business rules dictate "send shipping email only after billing confirms payment," the solution should be a **business-layer dependency**: billing publishes `PaymentSettled`, or a workflow/saga waits for prerequisites to be satisfied. Routing all events via fanout does not automatically synchronize services with one another.

## 11. Experiment Suite to Verify Ordering

Use test exchanges, queues, and listeners; log `eventId`, `aggregateId`, `version`, and timestamps clearly. To avoid clock-skew confusion, prioritize checking versions and committed events; timestamps are supporting data only.

| Experiment | Setup | What to Observe |
|---|---|---|
| One publisher, one channel | Send `A → B → C` to the same queue, one synchronous consumer | Enqueue/delivery order normally follows publish order |
| Two publishers, two channels | P1 sends v1, P2 sends v2 for the same `orderId` | Enqueue order may differ from producer log order |
| Two consumers | C1 processes slowly, C2 processes fast | Completion/ACK order can invert even when the queue dispatched in order |
| One consumer, prefetch=1 | Synchronous processing, ACK after DB commit | Never two unacked deliveries concurrently on that consumer |
| One consumer, async task | Listener submits task to executor and returns early | Completion or side effects can invert; early ACK is risky |
| Requeue first message | Make v1 fail and requeue | v2/v3 may be observed before v1 depending on concurrency/retry path |
| Retry via TTL + DLX | v1 leaves work queue for retry queue | v2 can keep processing while v1 is waiting |
| SAC + shard | Two instances subscribe to one `x-single-active-consumer` queue | Only one active consumer, the other on standby; publish order still needs checking |
| Two channels, publisher confirms | Send multiple messages concurrently and watch confirm callbacks | Confirms are neither business order nor consumer processing order |
| Consumer restart | Stop after DB commit but before ACK | Redelivery and duplicate handling via inbox/version |
| Fanout to three queues | Three services consuming at different speeds | Each queue has independent progress and completion order |
| Change shard count | Change `SHARD_COUNT` while old messages remain | Reveals risk of splitting an aggregate between old and new queues |

**Operational metrics to monitor:** `ready`/`unacked` per queue, consumer count, publisher confirms/returns, redelivery rate, retry/DLQ rate, publish-to-ACK latency, per-shard processing lag, duplicate event count, version gap count, and maximum age of events awaiting recovery.

## 12. False Assumptions to Avoid

| Assumption | Why It Is Wrong |
|---|---|
| "RabbitMQ is FIFO, so business logic always processes in order" | Queue FIFO does not govern multiple producers or completion across multiple consumers |
| "Sharing one `RabbitTemplate` means one channel" | Channels may be drawn from a pool/cache per call and thread |
| "Publisher confirm arriving first means the message was created first" | Confirms reflect broker publish acknowledgement on a channel, not a global sequence |
| "Larger delivery tag means newer event" | Delivery tags are scoped strictly to each channel |
| "`prefetch=1` is enough to preserve system-wide order" | Multiple consumers, multiple channels, and retries can still invert order |
| "Single active consumer guarantees producer order too" | SAC only restricts which consumer receives from a queue; it does not reorder v2/v1 |
| "TTL/DLX retry keeps the message's original position" | The message leaves the work queue and returns later, potentially behind newer messages |
| "Timestamps are enough to order events" | Clocks drift and publishing uses multiple paths; source-assigned version/sequence is required |
| "One queue for all orders is optimal" | A single sequential queue can become a bottleneck; partition by orderId instead |
| "Sharding and sending is sufficient" | When an aggregate has multiple producers, publish order still needs coordination; consumers must check versions |

## 13. Design Selection Principles

**When business ordering is unnecessary:** independent events with idempotent and convergent handling, such as metric updates or standalone notifications. Use multiple consumers, appropriate prefetch, and concurrency to maximize throughput; do not force everything into a single sequential stream.

**When ordering is needed only per key:** such as per `orderId` or `accountId`. Assign versions at the source, route the same key to the same shard, process each shard sequentially, and check versions and duplicates at the consumer. Shards can run in parallel with one another to preserve throughput.

**When absolute ordering across all events is required:** a single serializer or globally ordered log source plus a sequential consumer is needed. The cost is lower throughput and the risk that one failure stalls the entire stream. Before choosing this, prove the business genuinely requires a single total order across independent aggregates.

**Key takeaway:** RabbitMQ maintains conditional ordering relationships within a single channel and a single queue, but cannot infer business order when multiple producers, channels, consumers, and retries operate concurrently. With Spring AMQP, the safe approach is to **define order via source-assigned sequences, observe via eventId/aggregateId/version, coordinate publishing by key, and enforce idempotency and version checks at the consumer**. Scaling concurrency then becomes a controlled engineering decision rather than an assumption that a FIFO queue handles everything automatically.

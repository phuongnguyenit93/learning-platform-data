# Queue and Channel Ordering Guarantees Scope

## 1. FIFO is a Scoped Guarantee, Not Business Completion Order

In **Spring AMQP** with **RabbitMQ**, we commonly publish events using `RabbitTemplate`, route them through an exchange and binding to a queue, and process them with `@RabbitListener`. If an order produces three events:

```text
ORD-42, sequence=1, CREATED
ORD-42, sequence=2, PAID
ORD-42, sequence=3, SHIPPED
```

then processing `SHIPPED` before `PAID` can corrupt data. The question "Does RabbitMQ preserve order?" can only be answered accurately after specifying **the order of which stage**, **on which resource**, and **with how many producers/consumers**.

RabbitMQ queues typically exhibit **FIFO** (first in, first out) behavior. Specifically, messages **published sequentially on the same channel** are enqueued in publish order into each queue to which they are routed. The queue distributes initial deliveries in enqueue order. However, the broker does not automatically guarantee that **multiple business threads complete in that order**. Multiple publishing channels, competing consumers, requeues, priority queues, and parallel processing can all alter the observed order.

This lesson belongs to the **Ordering and Concurrency** chapter of the `SPRING_AMQP` module. We will connect the concepts of exchange, queue, binding, channel, `RabbitTemplate`, `@RabbitListener`, acknowledgement, retry, and dead-lettering to build **clearly scoped ordering guarantees**, then verify them with examples.

### Five Types of Ordering to Distinguish

| Ordering Type | Corresponding Question | Typical Scope |
| --- | --- | --- |
| Business origination order | Did `CREATED` actually happen before `PAID`? | One aggregate such as `orderId`; usually determined by database/version |
| Channel publish order | In what sequence did the broker receive `basic.publish` commands? | **One** AMQP publishing channel |
| Queue enqueue order | In what order were messages appended to **the same queue**? | Per queue, based on the order publishes arrive at the broker |
| Delivery order | In what order did the broker dispatch messages to consumers? | Per queue/consumer; affected by concurrency and redelivery |
| Business commit / ACK order | Which processing completed or was ACKed first? | Per worker, database, channel, and completion time |

A `deliveryTag=2` does not mean business event number 2, and a `publisherSequenceNumber=2` is not the order sequence either. These counters are **channel-scoped** and do not represent system-wide ordering.

## 2. Boundary One: Publish Order on a Single Channel

### 2.1. A Single Channel Sending Sequentially

Suppose a producer sends A, B, C sequentially on **the same channel** and all three route to `order.events.q`:

```mermaid
sequenceDiagram
    participant P as Publisher channel P1
    participant X as order.events.x
    participant Q as order.events.q
    P->>X: basic.publish A (seq=1)
    X->>Q: Enqueue A
    P->>X: basic.publish B (seq=2)
    X->>Q: Enqueue B
    P->>X: basic.publish C (seq=3)
    X->>Q: Enqueue C
    Note over Q: Enqueue order: A → B → C
```

This applies to **messages routed to the same queue**; it does not prove that messages have been durably persisted or that the consumer has successfully processed them. Publisher confirms and delivery status are separate layers of guarantees.

### 2.2. Multiple Channels Can Interleave

A service usually has multiple request threads. A regular `RabbitTemplate` borrows a channel from a cache on each send; **two sends from two threads do not necessarily use the same channel**. For example, an application logs "publish A" then "publish B", but those calls run on two different channels:

```text
Time             Channel P1               Channel P2          order.events.q
T1               Start publish A
T2                                        Start publish B
T3                                        B reaches broker     B
T4               A reaches broker                              B, A
```

There is no **global publish order** across two independent channels/connections. The broker establishes a concrete enqueue order per queue, but it may not match the event order across producer threads. Each channel has its own sequence; the same sequence number on two channels cannot be compared like a global clock.

**Consequence:** If `PAID` and `SHIPPED` are published concurrently from different transactions or instances, using the same exchange, routing key, and queue **does not automatically sort them into business order**.

### 2.3. Using `RabbitTemplate.invoke` to Keep a Single Channel Within a Scope

Spring AMQP provides `RabbitTemplate.invoke(...)` to execute multiple operations on a dedicated channel, within **the same thread**:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderedEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderedEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOrderLifecycle() {
        rabbitTemplate.invoke(operations -> {
            operations.convertAndSend(
                    "order.events.x", "order.event", "ORD-42|1|CREATED");
            operations.convertAndSend(
                    "order.events.x", "order.event", "ORD-42|2|PAID");
            operations.convertAndSend(
                    "order.events.x", "order.event", "ORD-42|3|SHIPPED");

            // Requires publisher confirms enabled on ConnectionFactory.
            operations.waitForConfirmsOrDie(10_000L);
            return null;
        });
    }
}
```

Inside the callback, the publish order of the three operations to a single queue is `1 → 2 → 3`, provided the exchange/binding routes them to that queue. `waitForConfirmsOrDie` waits for the broker to confirm the publishes on the invocation's channel; publisher confirms must be configured and exceptions handled. A publisher confirm **does not mean the consumer has processed the message**.

Example Spring Boot configuration for publisher confirms and detecting unroutable messages:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`mandatory` + publisher returns helps detect messages that do not reach any queue; a publisher confirm ACK alone can still appear for an unroutable publish. In a real system, you must inspect returned messages/correlations per publish or the corresponding callbacks, rather than treating `waitForConfirmsOrDie` alone as proof that every message reached the intended queue.

**Limitation:** `invoke(...)` only shares a channel **within a single invocation and the same thread**. Two invocations running concurrently can still use different channels. Nor does it place two independent database transactions into a single business order. For sequencing across multiple producers, you need **authoritative sequence assignment in the database**, serialization by business key, or an outbox/partitioning design.

## 3. Boundary Two: FIFO of a Single Queue

A queue receives messages with a well-defined enqueue order. For a standard queue, **initial deliveries** to a single consumer follow enqueue order. However, distinguish between two statements:

1. **Queue dequeues in FIFO**: RabbitMQ strives to distribute ready messages in queue order.
2. **Application finishes processing in FIFO**: only true when the consumer design actually processes sequentially and nothing alters the order.

### Exceptions and Variants to Watch Out For

| Scenario | What Can Change? |
| --- | --- |
| Multiple competing consumers on the same queue | Initial deliveries are distributed across different consumers; **completion** order is no longer guaranteed |
| `basicNack(requeue=true)` or channel closed with unacked messages | Messages are redelivered; observed delivery order may differ because other consumers have moved ahead |
| Queue with message priority (`x-max-priority`) | Higher-priority messages can overtake earlier arrivals; no longer simple FIFO |
| Dead-lettered and routed back | The message passes through an exchange and is enqueued into the target queue; this is **a new enqueue** on that path |
| TTL expires messages | Some messages may vanish or go to a DLX instead of being processed; a full sequence cannot be expected if they were dropped |
| Consumer dispatches tasks to an executor/thread pool | The broker may deliver in order, but business callbacks finish according to each task's execution time |
| Multiple destination queues for one message | Each queue has its own order; there is **no synchronized ACK/commit** across queues |

RabbitMQ has rules for placing requeued messages back so as to preserve publish order **when possible**. Therefore, you should not oversimplify by saying "NACK always puts the message at the back of the queue." What matters for business logic is that **redelivery does not provide an exactly-once or strict-ordering guarantee in a concurrent system**.

## 4. Boundary Three: Consuming Channel, Delivery Tag, and ACK

An AMQP channel is a logical path for exchanging frames between client and broker. It is not identical to a queue: one connection can have multiple channels; one queue can have multiple consumers/channels; and one channel can hold multiple `unacked` deliveries.

### Delivery Tag Is Channel Delivery Order, Not Event Sequence

When consumer acknowledgements are enabled, RabbitMQ assigns an incrementing **delivery tag** scoped to the **receiving channel**. For example:

```text
Channel C1: deliveryTag=1  → event ORD-42, sequence=1
Channel C2: deliveryTag=1  → event ORD-42, sequence=2
Channel C1: deliveryTag=2  → event ORD-42, sequence=3
```

Two `deliveryTag=1` values are completely valid because they are on two different channels. A consumer may only `basicAck`/`basicNack` using **the channel that received that delivery**; using the tag on a different channel can cause a channel error such as `PRECONDITION_FAILED` because the delivery tag does not exist on the target channel.

An ACKed delivery signals that the broker may remove it from the queue. Do not infer that **increasing ACK order equals increasing database commit order**. If a callback hands work off to another thread, business steps can finish in reverse order.

### Use Extra Caution with `multiple=true`

```java
channel.basicAck(tag, false); // ACKs only the delivery with this tag.
channel.basicAck(tag, true);  // ACKs all unacked deliveries with tag <= this tag
                              // on the same channel.
```

In concurrent processing with manual ACKs, if delivery tag 5 finishes before tag 4 and calls `basicAck(5, true)`, the broker may treat **tag 4 as completed even while its business logic is still running**. For independently processed tasks, usually choose `multiple=false` and ensure you never double-ACK a delivery.

Do not share a Rabbit Java Client `Channel` to publish/ACK arbitrarily from multiple threads without proper serialization. In Spring AMQP, let the listener container manage the channel and confirm based on processing outcome; if offloading tasks to an executor, consider having the listener return a `CompletableFuture` so the framework manages ACKs upon completion.

### Publisher Sequence and Delivery Tag Are Two Different Counters

| Counter | Who Generates It? | Scope | Purpose |
| --- | --- | --- | --- |
| Publisher confirm sequence | Publishing channel / client | One publishing channel | Correlate broker ACKs/NACKs with publishes |
| Consumer delivery tag | Broker | One consuming channel | Identify a delivery for consumer ACK/NACK |
| `orderVersion`/`eventSequence` | Application or database | One aggregate (or business partition) | Detect missing, duplicate, or out-of-order business events |

When you need `CREATED → PAID → SHIPPED` order, rely on a business-managed **`orderVersion`**, not on those two AMQP counters as substitutes.

## 5. Delivery Order Does Not Mean Completion Order with Multiple Consumers

Suppose `order.events.q` has two consumers `W1` and `W2`. The broker delivers `A(sequence=1)` to `W1` and `B(sequence=2)` to `W2`. `W1` takes 400 ms due to an API call, whereas `W2` finishes in 10 ms:

```mermaid
sequenceDiagram
    participant Q as order.events.q
    participant W1 as Consumer W1
    participant W2 as Consumer W2
    participant DB as Database
    Q->>W1: A (seq 1)
    Q->>W2: B (seq 2)
    W1->>W1: Slow processing (400 ms)
    W2->>DB: Commit B first
    W2-->>Q: ACK B
    W1->>DB: Commit A later
    W1-->>Q: ACK A
    Note over DB: Commit order: B → A
```

The broker may adhere to FIFO in **delivery dispatch order**, while the database records **B before A**. This can also happen when a single consumer receives multiple messages and dispatches them to a parallel thread pool.

### Spring AMQP `prefetch` and `concurrency`

- `concurrentConsumers=1` creates a single initial consumer in `SimpleRabbitListenerContainer`.
- `maxConcurrentConsumers=1` prevents the container from scaling up consumers under load.
- `prefetchCount=1` instructs the broker to keep at most one unacked delivery outstanding per consumer (absent other QoS/batching overrides).
- `AcknowledgeMode.AUTO` ACKs after the listener finishes processing and returns; if the listener simply calls `executor.submit(...)` and returns, the ACK may happen **before the background task completes**.

Since version 2.0, Spring AMQP raised the default prefetch to **250** to optimize throughput. Therefore, for strict ordering requirements, **do not assume prefetch is 1 by default**. You should also check `batchSize`, `messagesPerAck`, batch listeners, and async returns, as certain settings can change the number of outstanding deliveries or ACK timing unexpectedly.

| Configuration | Ability to Preserve Completion Order on One Queue | Trade-off |
| --- | --- | --- |
| 1 consumer, prefetch 1, synchronous handler | Easy to prove sequential processing under normal conditions | Throughput limited by a single handler |
| 1 consumer, prefetch 10, synchronous handler | Handler still runs sequentially if it does not spawn parallel tasks | More messages can be `unacked`; crash/requeue behavior is more complex |
| 4 consumers, prefetch 1 | Each consumer has one active delivery; **the queue as a whole processes in parallel** | Overall commit order is not guaranteed |
| 1 consumer, prefetch 10, handler dispatches to executor | Worker pool can finish out of order | Must manage Future/ACK and idempotency |
| Single Active Consumer (SAC), prefetch 1, synchronous handler | At most one active consumer and one outstanding delivery; good for in-queue order | Loses parallel processing **on that queue** |

`prefetch=1` **alone is not enough**: if there are four consumers, four messages can still be processed concurrently. Likewise, `concurrency=1` per instance **is not enough** if you deploy three instances all subscribing to the same queue.

## 6. Single Active Consumer Keeps One Consumer Active Across the Whole Queue

RabbitMQ supports **Single Active Consumer (SAC)** for classic queues and quorum queues. Multiple consumers can register, but the broker delivers messages to **only one active consumer at a time**; the remaining consumers wait on standby to take over if the active consumer is cancelled or disconnects.

SAC is enabled at **queue declaration time** using the `x-single-active-consumer=true` argument. Do not rely on adding a policy later to enable SAC on an existing queue. If an old queue already exists with different arguments, redeclaring it with mismatched arguments can fail with `PRECONDITION_FAILED`; plan queue creation/migration accordingly.

```mermaid
flowchart LR
    X["order.events.x"] -->|"order.event"| Q["order.events.q<br/>x-single-active-consumer=true"]
    Q -->|"Delivery"| A["App instance A<br/>ACTIVE consumer"]
    Q -.->|"Standby"| B["App instance B<br/>WAITING"]
    Q -.->|"Standby"| C["App instance C<br/>WAITING"]
    A -->|"Instance A disconnects"| F["Broker selects a live consumer to take over"]
    F -.-> B
    F -.-> C
```

**SAC is not a global business lock**: it only prevents the broker from dispatching new deliveries to multiple active consumers on the same queue. It does not automatically stop side effects still running inside an old consumer after a connection drop, does not guarantee publishers send in order, and does not eliminate duplicates/redeliveries. When the active consumer disconnects, unacked deliveries can be redelivered to the newly elected consumer.

### 6.1. Sample Topology: Work Queue with SAC and a Parking Queue

The Spring AMQP example below (suitable for Java 17+, Spring Boot 3.x) uses `DirectExchange`, `QueueBuilder`, and bindings:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderEventTopology {

    @Bean
    public Declarables orderedEventDeclarables() {
        DirectExchange workX =
                new DirectExchange("order.events.x", true, false);
        DirectExchange parkingX =
                new DirectExchange("order.parking.x", true, false);

        Queue workQ = QueueBuilder.durable("order.events.q")
                .withArgument("x-single-active-consumer", true)
                .deadLetterExchange("order.parking.x")
                .deadLetterRoutingKey("order.parking")
                .build();

        Queue parkingQ =
                QueueBuilder.durable("order.parking.q").build();

        return new Declarables(
                workX, parkingX, workQ, parkingQ,
                BindingBuilder.bind(workQ).to(workX).with("order.event"),
                BindingBuilder.bind(parkingQ).to(parkingX).with("order.parking")
        );
    }
}
```

`order.parking.q` is where messages that cannot be applied immediately are isolated—such as malformed events or detected sequence gaps. Moving a message to the parking queue preserves it for investigation, but **does not automatically restore ordering**: if seq 2 is moved out of the queue and seq 3 keeps running, business logic must block applying seq 3 until seq 2 is fixed. Section 7 adds version checking to solve this.

### 6.2. Configuring a Synchronous, Sequential Listener

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderedListenerConfiguration {

    @Bean("orderedListenerFactory")
    public SimpleRabbitListenerContainerFactory orderedListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        // Demo: unhandled exceptions route to DLX -> order.parking.q.
        // Production: classify transient errors for separate delayed retries.
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

Combining **SAC on the broker** with **one consumer per instance, prefetch 1, and a synchronous handler** drastically reduces concurrent processing on the same queue. Spring Boot can use this factory via `@RabbitListener(containerFactory = "orderedListenerFactory")`. If you use `@RabbitListener(concurrency = "...")`, remember that the annotation can override the factory's concurrency settings.

This policy prioritizes **ordering** over throughput. When a workload has thousands of independent `orderId` values, a single queue/consumer can become a bottleneck; later sections introduce partitioning by business key.

## 7. Example: Blocking Out-of-Order Events Directly in the Database

Place three messages `ORD-42|1|CREATED`, `ORD-42|2|PAID`, `ORD-42|3|SHIPPED` onto `order.events.q`. Even though SAC and prefetch 1 enforce sequential consumption, the consumer still needs **business version control** to guard against duplicates, gaps, and out-of-order sends from multiple publishers.

### 7.1. Storing State and Version per Order

This example uses PostgreSQL and `JdbcTemplate` (the application must have a datasource and Spring JDBC):

```sql
CREATE TABLE order_projection (
    order_id       VARCHAR(64) PRIMARY KEY,
    last_sequence  BIGINT NOT NULL DEFAULT 0,
    last_status    VARCHAR(32) NOT NULL DEFAULT 'NEW'
);
```

We define the convention that **each order's sequence starts at 1 and increments by exactly one**. `last_sequence` represents the latest event that has been applied **and committed**. If event 3 arrives while the database is still at version 1, the handler **must not write `SHIPPED`**.

### 7.2. Parsing the Payload and Applying Within a Database Transaction

```java
record OrderEvent(String orderId, long sequence, String status) {

    static OrderEvent parse(String payload) {
        String[] fields = payload.split("\\|", 3);
        if (fields.length != 3
                || fields[0].isBlank() || fields[2].isBlank()) {
            throw new IllegalArgumentException("Invalid order event");
        }
        long sequence = Long.parseLong(fields[1]);
        if (sequence <= 0) {
            throw new IllegalArgumentException("Sequence must be positive");
        }
        return new OrderEvent(fields[0], sequence, fields[2]);
    }
}
```

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {
    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyInOrder(OrderEvent event) {
        jdbc.update("""
                INSERT INTO order_projection
                    (order_id, last_sequence, last_status)
                VALUES (?, 0, 'NEW')
                ON CONFLICT (order_id) DO NOTHING
                """, event.orderId());

        // Lock row by orderId to protect against another worker taking a different path.
        Long last = jdbc.queryForObject("""
                SELECT last_sequence
                FROM order_projection
                WHERE order_id = ?
                FOR UPDATE
                """, Long.class, event.orderId());

        if (last == null) {
            throw new IllegalStateException("Projection row not found");
        }
        if (event.sequence() <= last) {
            // Old/duplicate event already committed: do not trigger side effects again.
            return;
        }
        if (event.sequence() != last + 1) {
            throw new SequenceGapException(
                    "Order " + event.orderId()
                    + ": expected " + (last + 1)
                    + ", received " + event.sequence());
        }

        jdbc.update("""
                UPDATE order_projection
                SET last_sequence = ?, last_status = ?
                WHERE order_id = ?
                """,
                event.sequence(), event.status(), event.orderId());
    }

    static class SequenceGapException extends RuntimeException {
        SequenceGapException(String message) {
            super(message);
        }
    }
}
```

`@Transactional` and `SELECT ... FOR UPDATE` protect reading + updating the version **inside the database**. They do not alter enqueue order on the broker; instead, they ensure the system **never commits a business step that skips a version**. An event with `sequence <= last` is treated as old/duplicate by this sample convention; in a real system, also store an `eventId` or payload hash to detect **two different payloads carrying the same sequence**, rather than silently ignoring conflicting data.

### 7.3. Listener ACKs Only After Service Commit

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderedOrderListener {
    private final OrderProjectionService service;

    public OrderedOrderListener(OrderProjectionService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "order.events.q",
            containerFactory = "orderedListenerFactory")
    public void receive(String payload) {
        OrderEvent event = OrderEvent.parse(payload);
        service.applyInOrder(event);
        // Service transaction has committed before the listener returns.
        // AUTO ACK is sent by the container after the method succeeds.
    }
}
```

If the DB transaction rolls back, the method throws an exception; the container handles the error according to its configuration and **does not ACK it as a success**. In the demo, `defaultRequeueRejected(false)` sends the failed message through the work queue's DLX to `order.parking.q`; in production, you should **classify** exceptions caused by invalid schema, sequence gaps, and transient DB errors, choosing delayed retry, parking, or pausing the listener per category.

Let's trace the cases:

| Event Received | Previous `last_sequence` | Action | Resulting State |
| --- | ---: | --- | ---: |
| `ORD-42|1|CREATED` | 0 | Apply and commit | 1 |
| `ORD-42|2|PAID` | 1 | Apply and commit | 2 |
| `ORD-42|2|PAID` (duplicate) | 2 | Skip side effect, listener ACKs | 2 |
| `ORD-42|4|SHIPPED` | 2 | Detect missing seq 3, throw gap exception | 2 |
| `ORD-42|3|PACKED` | 2 | Apply and commit | 3 |
| Replay `ORD-42|4|SHIPPED` | 3 | Apply and commit | 4 |

**Key point:** When seq 4 is sitting in the parking queue, do not unconditionally flush the entire DLQ back to the work queue. Only replay it after seq 3 has committed and with an order-controlled workflow, avoiding a loop between the work queue and DLQ.

### 7.4. Testing Publishing Events on One Channel

After configuring the topology and listener, call `OrderedEventPublisher.publishOrderLifecycle()` from Section 2.3. With the demo application, `order_projection` for `ORD-42` will show `last_sequence=3` and `last_status='SHIPPED'` once publishing and processing succeed.

To observe out-of-order behavior, intentionally publish `ORD-99|2|PAID` **before** `ORD-99|1|CREATED`. Version 2 goes to `order.parking.q` due to the gap; version 1 is processed afterwards. Controlled replay of version 2 completes the sequence. This scenario demonstrates that the broker cannot automatically fix business ordering that was already wrong at the publisher.

## 8. What Changes Order Even With a Single Consumer

### 8.1. Requeue and Redelivery

When a consumer receives A and loses its connection before ACKing, RabbitMQ can redeliver A. If other consumers have already received B or C, the **commit** order can easily become B → A → C. With a single active consumer, prefetch 1, and a synchronous handler, fewer messages are in flight, but **duplicates** can still occur when the DB commit succeeds yet the ACK never reaches the broker.

Do not use `basicNack(requeue=true)` as a timed wait mechanism: the broker can redeliver immediately, creating a **hot retry loop**. If you use a retry queue with TTL + dead-letter exchange, the message goes to the retry queue and is later **re-enqueued** into the work queue. While waiting, other messages for the same order may move ahead; to preserve business order, you must lock/gate by version or route the whole sequence into the same pause/hold flow.

### 8.2. DLX, TTL, and Priority

- **DLX** forwards messages to an exchange and can place them in another queue. Do not assume a message returning to the work queue keeps its original position.
- **TTL** causes a message to expire or be dead-lettered before processing. The order of remaining messages does not prove all versions were applied.
- **Priority queues** prioritize higher-priority messages; unsuitable when strict chronological queue-wide order is an invariant.
- **Multiple queues** receiving the same event process at independent speeds, so `shipping.q` can commit before `billing.q`; RabbitMQ does not provide a global atomic commit across those two queues.

### 8.3. Old Consumer Not Fully Stopped During Failover

SAC controls **delivery dispatch** on the broker, but a disconnected process may still be executing side effects (HTTP or database calls) unaware that it lost consumption ownership. Then the new process receives the requeued message and both may write data concurrently.

Therefore, for jobs at risk of duplicate writes or out-of-order execution, you need **idempotency, conditional locking/versioning, timeouts, and fencing tokens/leases when required** at the business layer. SAC does not replace database transactions or conditional updates.

## 9. Preserving Order per `orderId` While Maintaining Throughput

A single consumer for the entire queue can block all orders just because one order is slow. In many systems, the actual requirement is:

> Events for **the same order** must be processed in version order; different orders are allowed to run concurrently.

In that case, you can **partition by business key**. For example, split into four queues:

```text
order.events.shard.0.q
order.events.shard.1.q
order.events.shard.2.q
order.events.shard.3.q
```

The producer routes deterministically by `orderId`:

```java
int shard = Math.floorMod(orderId.hashCode(), 4);
String routingKey = "order.shard." + shard;

rabbitTemplate.convertAndSend(
        "order.shards.x", routingKey, eventPayload);
```

Each routing key must have a binding to its corresponding queue, and each queue can use **SAC + prefetch 1 + synchronous handler**. Orders landing on different shards run in parallel; all events for `ORD-42` go to **the same shard** as long as the hash rule and shard count do not change.

```mermaid
flowchart LR
    P["Publish by orderId"] --> H{"Hash(orderId) mod 4"}
    H -->|"0"| Q0["shard.0.q"]
    H -->|"1"| Q1["shard.1.q"]
    H -->|"2"| Q2["shard.2.q"]
    H -->|"3"| Q3["shard.3.q"]
    Q0 --> C0["Consumer 0"]
    Q1 --> C1["Consumer 1"]
    Q2 --> C2["Consumer 2"]
    Q3 --> C3["Consumer 3"]
```

However, **same shard does not mean same publishing channel**. If two producers push versions 3 and 4 concurrently into shard 1, enqueue order can still be 4 → 3. Thus you still need **sequencing and version checking** as in Section 7, or a mechanism that serializes publishing per aggregate (such as a keyed outbox relay).

Trade-offs when partitioning:

| Issue | Consequence | Mitigation |
| --- | --- | --- |
| One shard holds many "hot" orders | Orders in the same queue block each other | Choose an appropriate shard count and monitor load distribution |
| Scaling from 4 to 8 shards using `mod` | An `orderId` may switch queues while old messages remain | Controlled migration/dual routing, draining, and order management |
| Two publishers send the same order over two channels | Queue can receive inverted versions | Serialize at source or store/gate by version |
| Consumer failover | Redeliveries may occur | Idempotent handlers, data locking, and safe replay |
| One event is parked | Subsequent versions can still arrive on the same shard | Version checking and a hold/replay strategy for orders with gaps |

If you do not want to roll your own hashing, RabbitMQ offers exchange/partitioning mechanisms such as consistent-hash or modulus-hash depending on available plugins and broker version. Regardless of approach, **verify the routing rule** and ensure each business key remains bound to the same partition during transitions.

## 10. Do Not Confuse Ordering, Durability, and Exactly-Once

Ordering, reliability, and uniqueness are three distinct properties:

| Requirement | Related Mechanism | Limitation |
| --- | --- | --- |
| Send 1 → 2 → 3 on one channel | Sequential publish on the same channel; scoped operations when appropriate | Does not fix wrong business order; does not constrain other channels |
| Receive messages one by one from a FIFO queue | Single active consumer, prefetch 1, synchronous processing | Does not eliminate effects of redelivery, errors, or priority |
| Do not repeat committed side effects | Event ID, version, inbox/dedup inside DB transaction | ACKs can be lost; duplicates must be recognized |
| Do not apply seq 3 before seq 2 | Version check and transaction/locking | May need to hold/retry when a sequence is missing |
| Do not lose messages on crash | Durable queue, persistent messages, publisher confirms, controlled retry | Does not imply ordered or exactly-once processing |
| Same order reaches the same consumer/shard | Stable routing by `orderId` and SAC per shard | No global ordering across shards |

For example, if a handler commits to the DB and the process crashes **before ACKing**, the broker is entitled to redeliver. The message is delivered **twice** even though the queue preserved initial order. Checking `last_sequence` turns the second delivery into a **no-op** followed by an ACK.

When business logic both writes to the DB and emits a new event, remember that RabbitMQ ACK/publisher confirm **is not an atomic transaction with the database**. A transactional outbox and idempotent consumer are usually required for reliable cross-system results.

If the requirement is to read an event log with **immutable offsets**, multiple independent consumer groups, or large historical replay, evaluate **RabbitMQ Streams**. Streams have a different ordering/offset model from standard queues; do not carry over queue FIFO and ACK assumptions verbatim to streams.

## 11. Testing Ordering Scope with Experiments

Try this with `order.events.x`, `order.events.q`, `orderedListenerFactory`, and the `order_projection` table from earlier sections. When experimenting, log sufficient detail:

```text
eventId, orderId, businessSequence,
publisherInstance, publisherChannelId,
queue, consumerId, redelivered,
receiveTime, commitTime, ackTime
```

If `publisherChannelId` is not readily exposed in the current flow, log a producer-assigned correlation ID; do not treat it as a delivery tag. `receiveTime`/`commitTime` are for timing analysis; **never use timestamps from multiple machines as the source of absolute order** when clocks are unsynchronized and no business version exists.

### Reference Scenarios

| Scenario | Action | Expected Result |
| --- | --- | --- |
| 1. One channel, one consumer | Publish seq 1, 2, 3 inside `RabbitTemplate.invoke`, SAC + prefetch 1 | Without errors, commits in order 1 → 2 → 3 |
| 2. Two concurrent publishers | Publish seq 2 and seq 1 on two different channels | Queue may receive 2 before 1; version check prevents applying seq 2 |
| 3. Multiple consumers | Disable SAC on a separate test queue; run concurrency=2 with different handler delays | B can commit before A even though delivery A arrived first |
| 4. Varying prefetch | Test prefetch=1 then 10; keep concurrency=1 and synchronous handler | Handler still runs sequentially normally; outstanding unacked count can rise at prefetch=10 |
| 5. Crash before ACK | Commit DB then disconnect consumer before ACK | Message can be redelivered; version check skips duplicate |
| 6. Sequence gap | Send seq 3 when `last_sequence=1` | Does not commit seq 3; message enters parking per demo configuration |
| 7. DLQ replay | After committing seq 2, replay seq 3 from parking in a controlled way | Seq 3 applies successfully without removing the version guard |
| 8. Multiple shards | Two different `orderId` values route to two shards | Can process concurrently; no global ordering |

Observe on the RabbitMQ Management UI or via metrics: `messages_ready`, `messages_unacknowledged`, `deliver_get`, `ack`, `redeliver`, active consumer count, and per-shard backlog. Also monitor **sequence gaps**, skipped duplicates, parked event count, and processing latency by `orderId`. If gaps spike suddenly, inspect publishing flows, shard migration, and retry/DLX behavior before simply adding consumers.

## 12. Common Misconceptions

1. **"Queues are FIFO, so any two events finish processing in the exact order sent."** FIFO is scoped to the queue and enqueue/delivery; multiple consumers or async workers can invert completion order.
2. **"Using the same `RabbitTemplate` guarantees using the same channel."** The template uses channel caching; in multithreaded environments there is no guarantee consecutive sends share a channel.
3. **"`prefetch=1` is enough for queue-wide ordering."** If multiple consumers are active, each consumer can still process one message concurrently.
4. **"One consumer per pod means the whole system has only one consumer."** Multiple pods subscribing to one queue create multiple consumers. Consider SAC or an equivalent coordination mechanism.
5. **"`x-single-active-consumer=true` also reorders events from multiple publishers by version."** SAC only controls consumers, not publish order across channels.
6. **"NACK with `requeue=true` always puts the message at the end."** RabbitMQ tries to restore the original position when possible, and redelivery complicates observed order.
7. **"Increasing delivery tags represent order sequence."** Tags only increment within a consumer channel and carry no business meaning.
8. **"Publisher confirm ACK means the consumer committed to the DB."** Confirms are between publisher and broker; consumer ACK/DB commit are independent events.
9. **"If no messages are lost, duplicates cannot happen."** Unacked messages can be redelivered after a crash even if the DB already committed.
10. **"You can scale shards directly by changing `mod 4` to `mod 8`."** Changing shard count can send new events for the same `orderId` to a different queue while old events are still pending.

## 13. Self-Check Questions

1. Two producers publish to `order.events.x` on two different channels. Does the queue receiving event 2 before event 1 violate RabbitMQ's FIFO guarantee? Why or why not?
2. Why are `basic.publish` order on a single channel and `@RabbitListener` completion order not the same guarantee?
3. Are `deliveryTag=5` on channel A and `deliveryTag=5` on channel B related? What is the risk of `basicAck(tag, true)` under concurrent processing?
4. An application sets `concurrency=1`, yet three replicas are running. Is it guaranteed that only one consumer receives messages? Explain the role of SAC.
5. What does `prefetch=1` accomplish, and what does it fail to accomplish when four consumers share the same queue?
6. If version 4 is received when `last_sequence=2`, what should be done to avoid an invalid business state? Describe the parking, missing version 3 arrival, and replay workflow.
7. When a consumer commits to the DB but the ACK is lost, why do duplicates still appear? How are version/idempotency checks used?
8. Design eight shards partitioned by `orderId`: what rules are needed so the same order is not split across two queues during a deployment that changes routing?
9. Why are message priority, DLX, and TTL incompatible with the assumption "every message is processed strictly in origination order"?
10. When should you trade throughput for strict ordering, and when should you move from a single queue to multiple partitions by business key?

**Key takeaway:** RabbitMQ guarantees **publish order on a single channel** and FIFO **within each queue under defined conditions**. Parallel `@RabbitListener` execution, prefetch, requeues, dead-lettering, and multiple publishers can cause **business commit order** to diverge from enqueue order. To process a given `orderId` in order, combine stable routing, appropriate consumer count/SAC, low prefetch, `eventSequence`, and data-layer transactions/idempotency.

### Official References

- [RabbitMQ — Queues: Message Ordering](https://www.rabbitmq.com/docs/queues): FIFO, per-publishing-channel order, multiple consumers, and redelivery.
- [RabbitMQ — Consumers: Single Active Consumer](https://www.rabbitmq.com/docs/consumers): SAC mechanism, failover, and queue arguments.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): unacked delivery limits and prefetch scope.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK, redelivery, requeue, and publisher confirms.
- [Spring AMQP — AmqpTemplate: Scoped Operations and Strict Ordering](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate.invoke`, channel caching, and multithreaded publishing.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): default prefetch and recommendations when ordering is required.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `concurrentConsumers`, `maxConcurrentConsumers`, `prefetchCount`, `acknowledgeMode`.

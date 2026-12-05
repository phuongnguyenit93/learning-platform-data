# Scaling SMLC and DMLC Concurrency According to Their Mechanics

In Spring AMQP, increasing concurrency helps an application process multiple RabbitMQ messages simultaneously, yet the two common listener containers work via **two distinct mechanics**:

- **SimpleMessageListenerContainer (SMLC)** uses `concurrentConsumers`, `maxConcurrentConsumers`, and *active/idle* triggers to scale consumer count up or down.
- **DirectMessageListenerContainer (DMLC)** uses `consumersPerQueue` **per queue**; it has no automatic min/max scaling algorithm like SMLC. Actual execution threads also depend on the RabbitMQ Java client's executor.

Therefore, copying `concurrency="2-6"` from SMLC to DMLC, or raising `consumersPerQueue` without sizing thread pools and downstream capacity, can break configuration or miss expected throughput.

This lesson belongs to the **Ordering and Concurrency** chapter of the **SPRING_AMQP** module. We use `@RabbitListener`, `RabbitTemplate`, exchanges, queues, bindings, ACK/NACK, prefetch, and retries to increase parallelism **intentionally**, while protecting business ordering, data integrity, and operability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the message flow through **SMLC** and **DMLC**, and identify which thread invokes the listener.
2. Configure **fixed** or **auto-scaling** consumer counts for SMLC.
3. Configure `consumersPerQueue` accurately for DMLC and calculate consumer count when one container listens to multiple queues.
4. Understand the different meanings of `@RabbitListener(concurrency = "...")` depending on container type.
5. Analyze how concurrency interacts with `prefetchCount`, thread pools, connections/channels, ACKs, redeliveries, and downstream systems.
6. Recognize when parallel processing breaks `orderId` ordering and how to preserve per-business-key order.
7. Measure scaling effectiveness using queue depth, unacked count, consumer count, latency, and real business throughput.

## 2. Before Raising Numbers: Distinguish Consumer, Channel, Thread, and Instance

A **Consumer** is a subscription receiving messages from a queue over the RabbitMQ protocol, typically associated with a consumer tag and a channel. One Spring Boot instance can create multiple consumers on the same queue. One queue can also be consumed by multiple instances simultaneously.

A **Channel** is an AMQP communication path over a connection. ACK/NACK attaches to a delivery tag scoped to a **channel**; never use delivery tags as global identifiers.

A **Thread** is the execution thread running the listener. **One consumer does not always equal one dedicated thread**: this is the crucial difference between SMLC and DMLC.

An **Instance/pod** is an application JVM process. Actual consumer count on the broker depends on **both** concurrency per instance **and** replica count:

```text
Total consumers for the same queue
  ≈ number of instances × consumers per instance for that queue
```

This is the configured count assuming all instances are connected, excluding consumers from other services and exceptions such as **Single Active Consumer (SAC)**.

For example, three instances listening to `orders.work.q`, each creating four consumers: RabbitMQ can see **12 registered consumers**. That **does not mean** 12 messages finish simultaneously: it still depends on prefetch, CPU, I/O, thread pools, and downstream targets.

### Processing Flow Diagram

```mermaid
flowchart TB
    Q[RabbitMQ orders.work.q]

    subgraph S["SMLC"]
      SD["RabbitMQ client delivery thread"] --> SQ["SMLC internal queue"]
      SQ --> ST1["Consumer thread 1<br/>@RabbitListener"]
      SQ --> ST2["Consumer thread 2<br/>@RabbitListener"]
      SQ --> ST3["Consumer thread N<br/>@RabbitListener"]
    end

    subgraph D["DMLC"]
      DC1["RabbitMQ client dispatch thread<br/>@RabbitListener"] 
      DC2["RabbitMQ client dispatch thread<br/>@RabbitListener"]
      DC3["RabbitMQ client dispatch thread<br/>@RabbitListener"]
    end

    Q --> SD
    Q --> DC1
    Q --> DC2
    Q --> DC3
```

The diagram shows **two alternative options** listening to one queue. During practice, run SMLC and DMLC one after the other to compare; do not accidentally start both listeners on the same queue when benchmarking each option independently.

## 3. SMLC: Each Consumer Has Its Own Processing Thread

**`SimpleMessageListenerContainer`** receives deliveries via the RabbitMQ Java client, places them into an internal queue, and invokes `MessageListener` on a **dedicated consumer thread**. If the container listens to multiple queues, each SMLC consumer subscribes to those queues while using **one channel** for that consumer.

Controlling properties:

| SMLC Property | Meaning |
| --- | --- |
| `concurrentConsumers` | **Minimum/initial number of consumers** for the container; when no higher max is set, this is a fixed count. |
| `maxConcurrentConsumers` | **Upper bound** allowing SMLC to add consumers under load. |
| `concurrency="4"` | Shorthand for **4 fixed consumers**. |
| `concurrency="2-6"` | Shorthand for **minimum 2, maximum 6**, with scaling within that range. |
| `consecutiveActiveTrigger` | Consecutive receive cycles considered *active* before considering adding a consumer; default **10**. |
| `startConsumerMinInterval` | Minimum interval between starting consumers; default **10,000 ms**. |
| `consecutiveIdleTrigger` | Consecutive cycles receiving no messages before considering removing a consumer; default **10**. |
| `stopConsumerMinInterval` | Minimum interval between stopping consumers; default **60,000 ms**. |
| `receiveTimeout`, `batchSize` | Participate in defining *active/idle* windows in SMLC's algorithm, not thread count parameters. |

### 3.1 Fixed Count

If you always want four consumers per SMLC instance:

```java
factory.setConcurrentConsumers(4);
// Do not set a higher max: keeps a fixed 4-consumer configuration.
```

Or specify on the listener:

```java
@RabbitListener(
    queues = "orders.work.q",
    containerFactory = "smlcFactory",
    concurrency = "4"
)
public void onOrder(String payload) {
    // Each message is handled by one consumer.
}
```

The `4` applies to **that instance's container**. With three instances, total broker registrations approach 12. Concurrency on `@RabbitListener` **overrides** the corresponding concurrency setting on the factory for that specific listener.

### 3.2 Scaling With Load: Min–Max

```java
factory.setConcurrentConsumers(2);
factory.setMaxConcurrentConsumers(6);
```

Or:

```java
@RabbitListener(
    queues = "orders.work.q",
    containerFactory = "smlcFactory",
    concurrency = "2-6"
)
public void onOrder(String payload) {
    // SMLC can scale from 2 up to 6 consumers.
}
```

With this configuration, SMLC **starts with 2 consumers**, adding consumers one by one up to 6 when sustained load is observed. Under low load, it scales back down toward 2. It **does not** immediately spawn 6 consumers merely because the queue has a backlog.

If you need 6 parallel messages right at startup, configure **6 fixed consumers** while ensuring backend and CPU capacity can handle it. To save resources during off-peak hours, use a min/max range.

### 3.3 SMLC Scale-Up / Scale-Down Algorithm

By default:

1. When a consumer is deemed **active** for **10 consecutive cycles** and at least **10 seconds** have elapsed since the previous consumer start, SMLC can **add one consumer**, provided `maxConcurrentConsumers` has not been reached.
2. When a consumer is **idle** for **10 consecutive cycles**, at least **60 seconds** have elapsed since the last stop, and consumer count exceeds the minimum, SMLC can **stop one consumer**.
3. Active/idle cycles are influenced by `batchSize × receiveTimeout`. With `receiveTimeout=1,000 ms` and `batchSize=1`, one receive cycle is roughly one second, though scheduler, load, and delivery behavior can alter actual timing.
4. With multiple consumers, RabbitMQ distributes messages across consumers. Consequently, scaling down may require **the entire container to become lightly loaded**; a single temporarily quiet consumer does not immediately stop.

```mermaid
flowchart TD
    S["SMLC min=2, max=6"] --> A{"Consecutive active<br/>reached trigger?"}
    A -- "Yes" --> I{"Passed<br/>startMinInterval?"}
    I -- "Yes, below max" --> U["+1 consumer"]
    A -- "No" --> B{"Consecutive idle<br/>reached trigger?"}
    B -- "Yes" --> J{"Passed<br/>stopMinInterval?"}
    J -- "Yes, above min" --> D["-1 consumer"]
    U --> S
    D --> S
    I -- "Not yet" --> S
    J -- "Not yet" --> S
    B -- "No" --> S
```

**Read the units carefully:** `consecutiveActiveTrigger=10` means **10 receive cycles**, not "reaching 10 msg/s"; `startConsumerMinInterval=10000` is **milliseconds**, not request count.

Setting min intervals or triggers too low can cause the container to thrash—creating and destroying consumers rapidly on short bursts. Start with defaults and measure real traffic first.

### 3.4 Example Tuning SMLC Thresholds

```java
factory.setConcurrentConsumers(2);
factory.setMaxConcurrentConsumers(6);

factory.setConsecutiveActiveTrigger(10);
factory.setConsecutiveIdleTrigger(10);
factory.setStartConsumerMinInterval(10_000L);
factory.setStopConsumerMinInterval(60_000L);

factory.setReceiveTimeout(1_000L);
factory.setBatchSize(1);
```

These trigger and interval properties **belong solely to SMLC's scaling mechanism**. When `concurrentConsumers=maxConcurrentConsumers`, there is no room to auto-scale even if you tweak triggers.

## 4. DMLC: Consumers **Per Queue**, Client Thread Pool Executes

**`DirectMessageListenerContainer`** invokes the listener directly on the **RabbitMQ Java client's** dispatch thread, without passing messages through an internal queue and separate consumer thread like SMLC. That is why its concurrency model differs.

Primary setting:

```java
factory.setConsumersPerQueue(3);
```

- One queue: creates **3 consumers** for that queue.
- Two queues in the same container: creates **3 consumers per queue**, totaling **6 consumer/channel registrations**.
- Three queues: **9 consumer/channel registrations**, assuming all queues exist and the container is healthy.

**Do not use** `setConcurrentConsumers(...)`, `setMaxConcurrentConsumers(...)`, `consecutiveActiveTrigger`, or active/idle thresholds to control DMLC. Those properties do not apply to DMLC.

### 4.1 `@RabbitListener(concurrency)` on DMLC

With DMLC, the annotation accepts only **a single integer** and maps it to `consumersPerQueue`:

```java
@RabbitListener(
    queues = "orders.work.q",
    containerFactory = "dmlcFactory",
    concurrency = "3"
)
public void onOrder(String payload) {
    // DMLC creates 3 consumers for this queue.
}
```

This syntax is valid. Conversely:

```java
@RabbitListener(
    queues = "orders.work.q",
    containerFactory = "dmlcFactory",
    concurrency = "2-6" // INVALID for DMLC: does not accept min-max ranges
)
public void onOrder(String payload) { }
```

The `"2-6"` syntax belongs to **SMLC**. DMLC has no SMLC-style load-driven auto-scaling. DMLC does allow **changing `consumersPerQueue` at runtime**; the framework adjusts consumer count, though your application/automation must decide when to change it.

### 4.2 Client Thread Pool Is the Actual Limit

DMLC does not allocate a fixed dedicated thread per consumer. Listener execution threads come from the **RabbitMQ client executor** configured via the connection factory. Some default client configurations size the pool around `availableProcessors() * 2` threads per connection, though exact size depends on version, connection factory, and app config.

Setting `consumersPerQueue=20` while the executor allows only a few concurrent callbacks can cause:

- registered consumer count rises while processing throughput fails to scale proportionally;
- one slow listener forces other callbacks to wait for dispatch threads;
- latency and unacked counts climb even while dashboards show plenty of consumers.

When deploying DMLC with high concurrency, inspect the **`CachingConnectionFactory`/RabbitMQ client executor**, total DMLCs sharing the connection factory, and active running threads. `taskExecutor` configured directly on DMLC mainly serves consumer monitoring tasks and **does not replace the client's dispatch thread pool**.

> Never infer "DMLC 6 consumers means 6 dedicated threads" or "increasing DMLC's `taskExecutor` automatically provides 6 worker threads." Measure the RabbitMQ client executor as well.

### 4.3 Adding and Removing Queues at Runtime

DMLC generally updates queue sets more smoothly when dynamically adding/removing queues: consumers on unaffected queues do not have to be torn down and recreated as in SMLC. This can be a reason to choose DMLC when queue lists change frequently over time. However, that feature **does not mean** DMLC has active/idle auto-scaling.

## 5. Direct Comparison Table

| Characteristic | SMLC | DMLC |
| --- | --- | --- |
| Message delivery path | RabbitMQ client thread → internal queue → SMLC consumer thread. | Invokes listener directly on RabbitMQ client dispatch thread. |
| Primary parameter | `concurrentConsumers`. | `consumersPerQueue`. |
| Min/max load scaling | `maxConcurrentConsumers` with active/idle triggers. | No SMLC-style min/max algorithm. |
| `@RabbitListener(concurrency="4")` | 4 fixed consumers on the container. | 4 consumers **per queue**. |
| `@RabbitListener(concurrency="2-6")` | Yes: 2–6 scaling consumers. | No: invalid syntax for DMLC. |
| Listening to 2 queues, concurrency = 3 | 3 consumer threads, each subscribed to both queues; 1 channel per consumer. | 3 consumers per queue = 6 consumers/channels. |
| Listener thread | SMLC's task executor thread, typically one thread per consumer. | RabbitMQ Java client's dispatch executor thread. |
| Active/idle auto-scale | Yes, when max > min is configured. | No; `consumersPerQueue` can be adjusted programmatically. |
| `batchSize` / consumer-created batching | Yes, with matching ACK/transaction support. | No equivalent feature; `messagesPerAck` is a different setting. |
| Runtime queue add/remove | May trigger consumer restarts across the container. | Minimal disruption to consumers on remaining queues. |
| Prefer when | Load-based auto-scaling, batching, or a simple dedicated-thread model is needed. | Direct dispatch, dynamic queues, or explicit per-queue consumer control is needed. |

**Increasing concurrency does not create extra queues or shards.** Adding consumers on **the same queue** makes them compete for messages; the broker distributes messages across them and business completion order can change.

## 6. Complete Spring Boot Example Using Both Options

Suppose a producer sends orders to direct exchange `orders.events.x`, routing key `orders.created`, and queue `orders.work.q`. The example uses Java 17+ and Spring Boot with `spring-boot-starter-amqp`. Both SMLC and DMLC factory beans can coexist; however, **enable only one listener consuming that queue** when measuring each option.

### 6.1 Declaring Exchange, Queue, and Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopology {
    public static final String EXCHANGE = "orders.events.x";
    public static final String QUEUE = "orders.work.q";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    DirectExchange orderExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Queue orderQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding orderBinding(Queue orderQueue,
                         DirectExchange orderExchange) {
        return BindingBuilder.bind(orderQueue)
                .to(orderExchange)
                .with(ROUTING_KEY);
    }
}
```

The producer can publish messages individually:

```java
rabbitTemplate.convertAndSend(
    OrderTopology.EXCHANGE,
    OrderTopology.ROUTING_KEY,
    jsonPayload
);
```

**Identification:** payloads should carry stable `eventId` and `orderId` fields so listeners can log and handle redeliveries idempotently. Never use delivery tags as business IDs.

### 6.2 Creating Two Distinctly Named Factories

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderListenerFactories {

    @Bean
    SimpleRabbitListenerContainerFactory smlcFactory(
            ConnectionFactory connectionFactory) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(6);

        factory.setConsecutiveActiveTrigger(10);
        factory.setConsecutiveIdleTrigger(10);
        factory.setStartConsumerMinInterval(10_000L);
        factory.setStopConsumerMinInterval(60_000L);

        factory.setPrefetchCount(20);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }

    @Bean
    DirectRabbitListenerContainerFactory dmlcFactory(
            ConnectionFactory connectionFactory) {

        var factory = new DirectRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setConsumersPerQueue(3);
        factory.setPrefetchCount(20);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }
}
```

Both configurations address **the same goal of increasing parallelism**, using each container type's proper parameters.

- SMLC starts with **2 consumers** and can scale up to **6**.
- DMLC creates **3 consumers per queue** immediately at startup. It does not auto-scale to 6 via active triggers.
- `setPrefetchCount(20)` is **not** consumer count, nor does it execute the listener 20 times in parallel.
- `AcknowledgeMode.AUTO` means the container handles ACK/NACK based on listener outcome; it does not mean the message is processed exactly once at the business layer.

### 6.3 Listener for the SMLC Option

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderSmlcListener {
    private final OrderProcessor processor;

    public OrderSmlcListener(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        id = "orders-processing",
        queues = OrderTopology.QUEUE,
        containerFactory = "smlcFactory",
        concurrency = "2-6"
    )
    public void handle(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        String body = new String(
            message.getBody(), StandardCharsets.UTF_8);

        System.out.printf(
            "SMLC thread=%s eventId=%s%n",
            Thread.currentThread().getName(), eventId);

        processor.processIdempotently(body);
    }
}
```

`OrderProcessor` is a placeholder domain service; `processIdempotently(...)` must handle repeated deliveries safely. In real applications, read an ID from inside the payload if publishers do not guarantee a stable `messageId`.

### 6.4 Switching to DMLC: Swap Listener, Keep Business Logic

In an **alternative** run replacing SMLC, use the class below and **do not activate** `OrderSmlcListener` from Section 6.3. You can enforce this with Spring profiles/conditionals, or temporarily keep only one listener class in your practice project:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderDmlcListener {
    private final OrderProcessor processor;

    public OrderDmlcListener(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        id = "orders-processing",
        queues = OrderTopology.QUEUE,
        containerFactory = "dmlcFactory",
        concurrency = "3"
    )
    public void handle(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        String body = new String(
            message.getBody(), StandardCharsets.UTF_8);

        System.out.printf(
            "DMLC thread=%s eventId=%s%n",
            Thread.currentThread().getName(), eventId);

        processor.processIdempotently(body);
    }
}
```

**Note:** both sample classes reuse `id="orders-processing"` because they are **not enabled simultaneously**. Enabling both causes duplicate listener IDs and makes them compete for messages on the same queue, invalidating comparisons. In real applications, pick **one** container factory per listener.

### 6.5 Overriding Concurrency on the Annotation

If the factory sets `setConsumersPerQueue(3)` while the DMLC listener specifies `concurrency="5"`, that listener uses **5 consumers per queue**. Likewise, SMLC `concurrency="2-6"` overrides the factory's min/max settings.

`@RabbitListener(concurrency = "...")` was introduced in **Spring AMQP 2.0** and supports property placeholders or SpEL. For centralized configuration management, keep one primary source of truth so readers are not misled into thinking the factory setting always applies.

## 7. Two Queues: Why Do Concurrency Formulas Differ?

Suppose a single container subscribes to **two queues**:

```text
orders.new.q
orders.retry.q
```

With SMLC:

```text
concurrentConsumers = 3
    Consumer 1 -> subscribed to both orders.new.q and orders.retry.q
    Consumer 2 -> subscribed to both orders.new.q and orders.retry.q
    Consumer 3 -> subscribed to both orders.new.q and orders.retry.q

Roughly 3 consumer threads / 3 channels for the container,
each consumer listening to multiple queues.
```

With DMLC:

```text
consumersPerQueue = 3
    orders.new.q   -> Consumers A1, A2, A3 (3 channels)
    orders.retry.q -> Consumers B1, B2, B3 (3 channels)

Total 6 consumers/channels, sharing the RabbitMQ client thread pool.
```

Quick reference table:

| Queues per Container | SMLC `concurrency=3` | DMLC `consumersPerQueue=3` |
| ---: | ---: | ---: |
| 1 | 3 consumers/container | 3 consumers/container |
| 2 | 3 consumers/container, registered on both queues | 6 consumers/container |
| 4 | 3 consumers/container, registered on all four queues | 12 consumers/container |

Verify **consumer registration counts** per queue directly in the RabbitMQ Management UI/CLI, especially across multiple replicas or when a queue does not exist. Do not multiply queue count by SMLC's `concurrentConsumers` to estimate **dedicated threads**; conversely, multiply `consumersPerQueue × queue count` to understand DMLC's registered consumers.

## 8. Prefetch and Real Processing Limits

RabbitMQ uses `basic.qos`/prefetch to cap the number of **unacknowledged** deliveries a consumer holds. In RabbitMQ, prefetch normally applies **per consumer**.

Example:

```text
SMLC: 6 consumers × prefetch 20 = up to roughly 120 unacked deliveries.
DMLC: 2 queues × 3 consumers/queue × prefetch 20
    = up to roughly 120 unacked deliveries across both queues.
```

This is a **theoretical ceiling** under per-consumer prefetch, not a guaranteed number of messages currently in memory or active CPU tasks. Actual counts depend on broker activity and ACK speed.

**If prefetch is too high:**

- Consumers hold many unacked messages, increasing memory usage with large payloads.
- Under light load, distribution becomes uneven as one consumer grabs many deliveries ahead of others.
- On connection/channel drop, many unacked messages get redelivered, creating extra recovery work.
- Slow listeners or database bottlenecks remain limiting factors despite high consumer counts.

**If prefetch is too low:**

- Consumers frequently wait on broker round-trips, reducing throughput for very fast handlers.
- However, low prefetch bounds memory usage, improves fairness in some scenarios, and helps when strict ordering is required.

Never raise concurrency from 2 to 20 and prefetch from 20 to 500 simultaneously without measuring resources and latency; total unacked deliveries can explode. A sensible starting point for labs is `prefetchCount=10` or `20`, then measure throughput and unacked messages.

### Downstream Has a Concurrency Ceiling Too

Suppose an app has a **database pool of only 10 connections** yet configures SMLC with 20 consumers across three instances:

```text
3 instances × 20 consumers = up to 60 concurrent DB calls
each instance DB pool = 10 connections
=> 20 listeners/instance contend for 10 DB connections
```

Raising listener count **does not guarantee** higher transactions/second; it may simply increase connection-pool wait times. Inspect thread dumps, HikariCP pool metrics, lock contention, CPU, downstream HTTP limits, and p95/p99 latency.

## 9. Concurrency Directly Affects Completion Order

RabbitMQ strives to maintain FIFO message order **on a single queue** under defined conditions. Yet with **multiple competing consumers**, messages may be dispatched sequentially while **processing completes out of order**.

Suppose two consecutive events belong to the same order:

```text
E1: orderId=O-42, version=1, status CREATED
E2: orderId=O-42, version=2, status PAID
```

Scenario:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C1 as Consumer 1
    participant C2 as Consumer 2
    participant DB as Order DB
    Q->>C1: E1 (CREATED)
    Q->>C2: E2 (PAID)
    Note over C1: Slow processing / 600 ms API call
    C2->>DB: Write PAID (finishes first)
    C1->>DB: Write CREATED (finishes later)
    Note over DB: Risk of state regression if updates are naive
```

A FIFO queue **does not promise** FIFO business completion when listeners run concurrently. Retries/requeues, parallel publishers, and priorities can also alter observed order.

### 9.1 When Queue-Wide Strict Ordering Is Required

If strict sequential processing is required for **the entire queue**:

- Keep **one effective active consumer**, counting total consumers across all replicas.
- Consider `prefetchCount=1` if each message must be processed and ACKed before receiving the next.
- Use **Single Active Consumer (SAC)** when standby consumers are desired while keeping only one consumer active on the queue at a time.
- With retries/requeues, handle redelivery policy and ordering semantics carefully; configuring one consumer alone does not guarantee every failure case.

Example SAC queue declaration:

```java
@Bean
Queue orderedQueue() {
    return QueueBuilder.durable("orders.ordered.q")
            .singleActiveConsumer()
            .build();
}
```

SAC is a **RabbitMQ-managed queue feature**, not an SMLC/DMLC concurrency multiplier. With SAC enabled, even if a container registers multiple consumers, RabbitMQ elects only one **active** consumer at a time while others stay on standby. Raising `consumersPerQueue`/`concurrentConsumers` under SAC **does not cause the queue to process multiple messages concurrently across multiple active consumers**.

### 9.2 Preserving `orderId` Order While Increasing Throughput

Many systems do not need total order across **all orders**; they only need events of **the same `orderId`** processed in order. You can partition by key:

```mermaid
flowchart LR
    P[Producer] --> X["Route by orderId"]
    X --> Q1["Partition queue 0<br/>1 active consumer"]
    X --> Q2["Partition queue 1<br/>1 active consumer"]
    X --> Q3["Partition queue 2<br/>1 active consumer"]
    Q1 --> D[(Order DB)]
    Q2 --> D
    Q3 --> D
```

Idea: every event with `orderId=O-42` always goes to **the same partition queue**, while other order IDs process concurrently on other queues. You can use deterministic application routing or a hash-partitioning exchange (e.g., RabbitMQ's consistent-hash exchange plugin). Plan shard-count changes and rebalancing carefully so events for the same key do not route to two queues simultaneously during migration.

Even when partitioning, **database version/sequence guards** remain vital. Example:

```sql
UPDATE orders
SET status = :newStatus,
    version = :newVersion
WHERE order_id = :orderId
  AND version = :expectedPreviousVersion;
```

If `UPDATE` affects 0 rows, determine whether the event is a duplicate, late arrival, or missing a prior version; never blindly overwrite or ACK as business success. Version checks and idempotency complement routing order, especially during failovers and redeliveries.

## 10. Retries, ACKs, and Concurrent Consumers

When `@RabbitListener` throws an exception, the container handles reject/requeue according to `AcknowledgeMode`, error handlers, and retry config. Adding concurrency never fixes a broken message; if `defaultRequeueRejected=true`, repeated failures can trigger a **requeue loop** with multiple consumers fighting over the same message.

| Incident | With Higher Concurrency | Solution |
| --- | --- | --- |
| Message processed successfully but ACK lost | Can redeliver to another consumer; corrupts data if handler is not idempotent. | Use stable event IDs and unique constraint/inbox table. |
| Transient downstream failure | Multiple consumers retry simultaneously, hammering DB/API. | Backoff, bounded retries, DLX/DLQ, and circuit breakers. |
| Permanently malformed message | Consumers repeatedly pick it up and fail. | Classify permanent failures, reject without requeue, DLQ/quarantine. |
| Strict `orderId` ordering required | Consumers can finish newer events before older ones. | Partition by key or one active consumer; version checks. |
| DB connection pool exhausted | Extra consumers simply pile up waiting tasks. | Measure pool/locks/CPU; cap concurrency to downstream capacity. |

With `AcknowledgeMode.AUTO`, the container ACKs on normal listener return; exceptions trigger configured NACK/reject policy. With `AcknowledgeMode.MANUAL`, the application must ACK/NACK on the exact channel and delivery tag. Batch ACKing with `multiple=true` on a channel can confirm other unfinished deliveries; exercise extreme caution when using async callbacks.

**Never assume two consumers will each receive exactly 50% of messages.** Broker dispatch depends on consumer availability, prefetch, ACK timing, and other constraints; real distribution can skew.

## 11. Choosing SMLC or DMLC per Scenario

| Scenario | Usually Better Fit | Why? |
| --- | --- | --- |
| Single fixed queue, need scaling from 2 up to 8 under load | **SMLC** | Provides `concurrentConsumers`/`maxConcurrentConsumers` and active/idle triggers. |
| Single fixed queue, always want 5 consumers | **Both** | SMLC `concurrency="5"`; DMLC `consumersPerQueue=5`. |
| One container listening to multiple queues, want exact 2 consumers **per queue** | **DMLC** | `consumersPerQueue` applies per queue. |
| Need to group independent messages into consumer-created batches | **SMLC** | Supports `consumerBatchEnabled`, `batchSize`, and batch ACK/transactions. |
| Queue set changes frequently at runtime | **DMLC** | Adding/removing queues minimally impacts consumers on other queues. |
| Need dedicated listener threads with easy executor pool control | **SMLC** | Listeners run on SMLC's task executor threads. |
| Want direct dispatch avoiding an internal queue/thread hop | **DMLC** | Listeners run directly on client dispatch threads; size pool adequately. |
| Need strict single-queue ordering | **Do not scale active consumers** | Use one active consumer/SAC with appropriate ordering controls. |

Neither container is "universally faster." DMLC avoids an extra thread hop, yet when business logic is slow or thread pools are starved, that gain disappears. SMLC auto-scales cleanly, yet extra consumers still increase broker/downstream contention. Always benchmark with your real workload.

## 12. Measuring and Tuning Concurrency by Numbers

### 12.1 Metrics to Collect

| Metric | Interpretation |
| --- | --- |
| `messages_ready` / queue depth | Messages waiting for broker delivery. |
| `messages_unacknowledged` | Delivered but unacked messages; can grow due to prefetch or slow listeners. |
| Consumer count **per queue** | Verifies SMLC/DMLC registered the expected number of consumers. |
| Successfully processed messages/sec | Real business throughput, not just dispatch rate. |
| Listener processing time p50/p95/p99 | Did higher concurrency actually improve latency? |
| Redeliveries, retries, DLQ | Spot failures and duplicate-processing impact. |
| CPU, heap, thread count, channel count, client executor | Track the resource cost of concurrency. |
| DB pool active/waiting, lock waits, downstream HTTP 429/5xx | Check whether the bottleneck moved to the backend. |
| Entity/version event order | Detect out-of-order completions under parallelism. |

When operating SMLC, compare **current consumers** against minimum `concurrentConsumers` and maximum `maxConcurrentConsumers`. If already at max while the queue keeps growing, the system has hit a processing limit or downstream bottleneck. If SMLC fails to scale up despite a deep queue, verify the listener is actually active, triggers, min intervals, and executor capacity.

With DMLC, if RabbitMQ Management shows the expected `consumersPerQueue` yet throughput stays low, inspect the **RabbitMQ client dispatch executor**, listener processing time, prefetch, and downstream health before increasing consumer count further.

### 12.2 Controlled Tuning Procedure

1. Start with one consumer and `prefetchCount=10`; measure throughput, latency, and queue depth.
2. With SMLC, test `concurrency="2"` then `"2-6"`; watch consumer count scale over time instead of expecting 6 immediately.
3. With DMLC, test `consumersPerQueue=2` then `4` on **one queue**, confirming the RabbitMQ client executor has enough threads.
4. Apply load at a steady publish rate, keeping message count/workload type and replica count constant.
5. Compare **business-completed** throughput, unacked counts, p95 latency, and errors/duplicates; do not look only at dispatched message counts.
6. Increase concurrency incrementally; stop when the bottleneck shifts to DB/API or throughput plateaus.
7. Re-test under errors, redeliveries, and shutdowns to verify idempotency and ordering.

### 12.3 Multi-Replica Math

Suppose three pods each run an SMLC listener scaling from 2 to 6:

```text
Total consumers on orders.work.q:
  minimum ≈ 3 × 2 = 6
  maximum ≈ 3 × 6 = 18
```

If switched to DMLC with two queues, `consumersPerQueue=4`, three pods:

```text
Per pod: 2 queues × 4 consumers/queue = 8 consumers
Whole cluster: 3 pods × 8 = 24 registered consumers
Per queue: 3 pods × 4 = 12 registered consumers
```

These are configured totals assuming all queues/connections are up; actual numbers can differ during startup, recovery, or under SAC. Additionally, total threads must be evaluated separately, especially for DMLC.

## 13. Practice: Same Workload, Two Ways to Scale Concurrency

### Exercise A — Fixed Then Auto-Scaling SMLC

Set up queue `orders.work.q` and the publisher from Section 6. Have the listener simulate a controlled-duration I/O operation while logging `eventId`, thread name, and start/end timestamps.

- Run `concurrency="1"`, publish 100 messages, measure total completion time.
- Run `concurrency="4"` with **the same workload**, observe consumer count and parallel execution.
- Run `concurrency="2-6"`, publish continuously long enough to observe scaling up after the active trigger/min interval.
- Stop publishing while keeping the container alive to observe gradual scale-down back to 2 based on idle trigger and min interval.

**Question:** why does `2-6` start with only 2 consumers right at startup even when the queue already holds a backlog?

### Exercise B — DMLC Multiplies by Queue Count

Switch to the DMLC listener, running **one listener** for the queue:

- `consumersPerQueue=3` on `orders.work.q`: RabbitMQ Management should show 3 consumers from that instance.
- Add a second test queue to **the same DMLC container** and subscribe to both: expect 6 consumers/channels total on the instance, 3 per queue.
- Increase to `consumersPerQueue=5`, observe registered broker consumers and actual dispatch threads.

**Question:** why does increasing registered consumer count not guarantee a 1:1 increase in active listener execution threads?

### Exercise C — Out-of-Order Execution

Publish two consecutive events `orderId=O-42`, `version=1` and `version=2`. Inject a delay on version 1 while running multiple consumers. Observe version 2 completing before version 1. Then:

- Set **one active consumer** total and `prefetch=1` to compare.
- Or partition messages by `orderId` into stable shards with one active consumer per partition.
- Add database version checks so older events cannot overwrite newer state.

### Exercise D — Scaling Concurrency Against a Slow Backend

Limit a simulated DB pool and have the listener hold a DB connection briefly. Raise SMLC from 2 to 10 consumers. Measure throughput, pool wait times, and queue depth.

**Question:** at what point does throughput stop improving even as consumer count keeps climbing? That is the signal to fix downstream bottlenecks or reshape workload rather than adding more consumers.

### Exercise E — Redelivery and Idempotency

Let a message succeed in the DB but intentionally drop the ACK in a test environment, then observe redelivery to another consumer. Use `eventId` and a unique constraint/inbox table to prove business logic is not applied twice. Configure bounded retries and a DLQ for failing messages, avoiding hot requeues.

## 14. Common Configuration Mistakes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Setting `@RabbitListener(concurrency="2-6")` on DMLC | Syntax incompatible with container; listener fails to initialize. | DMLC takes a single integer, e.g., `"3"`. |
| Raising `maxConcurrentConsumers` while keeping min=max | No auto-scaling range. | On SMLC set min < max and verify triggers. |
| Expecting SMLC to jump from 2 to 8 right at startup | Starts with only two consumers initially. | Account for active triggers + start interval, or use a fixed count. |
| Using `setConcurrentConsumers` to control DMLC | Has no effect on DMLC mechanics. | Use `setConsumersPerQueue`/appropriate annotation. |
| DMLC on multiple queues sized like SMLC | Creates more channels/consumers than expected. | Multiply `consumersPerQueue × queue count × instances`. |
| Raising only DMLC `taskExecutor` expecting faster listeners | Client dispatch still starves for threads. | Check the executor on the RabbitMQ client connection factory. |
| Increasing consumers with a tiny DB pool | Threads block on DB; p95 latency rises. | Size and balance DB pool, speed up processing, or cap concurrency. |
| Setting very high prefetch alongside high concurrency | High unacked count, memory bloat, large redelivery bursts on error. | Tune prefetch to message size and ACK duration. |
| Letting multiple consumers run order-dependent events | State may be written out of version order. | One active consumer, key-based partitioning, version checks, and idempotency. |
| Running both SMLC and DMLC test listeners on the same queue | Both compete for messages, skewing benchmarks. | Activate only one option per test run. |
| Assuming per-instance `concurrency=2` is cluster-wide total | Multiple replicas produce more consumers than intended. | Multiply by pod/instance count and verify on the broker. |

## 15. Key Takeaways

- **SMLC** scales parallelism via `concurrentConsumers`; for auto-scaling, add `maxConcurrentConsumers` and active/idle triggers. `concurrency="2-6"` is SMLC syntax.
- **DMLC** scales via `consumersPerQueue`; `@RabbitListener(concurrency="3")` means **3 consumers per queue**. It does not auto-scale across min/max like SMLC.
- **SMLC uses dedicated consumer threads; DMLC runs listeners on RabbitMQ client dispatch threads.** Executor sizing therefore differs.
- **Prefetch × consumer count** governs in-flight unacked messages. Raising consumer count requires accounting for replica count, backend pools, and retry cost.
- **One queue with multiple active consumers does not guarantee FIFO business completion.** When per-entity ordering matters, use key-based partitioning, one active consumer per partition, and version checks/idempotency.
- **Measure business throughput, latency, and redeliveries** before concluding higher concurrency is better.

## References

- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): SMLC algorithm, active/idle thresholds, DMLC `consumersPerQueue`.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): message flow paths, SMLC/DMLC trade-offs, batching, and runtime queue changes.
- [Spring AMQP — Enable Listener Endpoint Annotations](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): factory setup and `@RabbitListener(concurrency)` per container type.
- [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html): differences between SMLC executors and DMLC client thread pools.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, ACK, recovery, concurrency, and properties supported per container.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer prefetch scope and unacked delivery limits.
- [RabbitMQ — Queues / Message Ordering](https://www.rabbitmq.com/docs/queues): FIFO, requeue, competing consumers, and order-preservation strategies.
- [RabbitMQ — Consumers / Single Active Consumer](https://www.rabbitmq.com/docs/consumers): SAC semantics when one active consumer and standby consumers are needed.

# Record Listeners, Batch Listeners, and Concurrency Levels

## Choosing How to Receive Records in Spring Kafka

Spring Kafka offers two main listener styles for `@KafkaListener`:

- **Record listeners** receive and process a single record per listener invocation. This fits cases where each event requires independent validation, error handling, and result tracking.
- **Batch listeners** receive multiple records in a single listener invocation, usually the records returned from one `poll()`. This fits workloads that can process in bulk, reduce service/database call overhead, or leverage bulk APIs.

The **concurrency** level determines how many child consumers/containers Spring Kafka creates for a listener. Each consumer joins the consumer group and is assigned partitions by Kafka. Thus, actual parallelism is bounded by the assigned partitions, downstream capacity, and how the application processes records.

Choosing listener type and concurrency directly impacts throughput, latency, ordering, memory, offset commits, and rebalances. In the KAFKA module, understanding these factors is essential to running Java/Spring Kafka reliably when traffic spikes or downstream systems degrade.

## 1. How Does a Record Listener Work?

### 1.1 One Listener Invocation per Record

With a record listener, Spring Kafka calls the method once for each record polled and dispatched by the consumer. The listener can receive the deserialized payload, key, headers, or the full `ConsumerRecord`.

```java
@KafkaListener(
    id = "orders-record-listener",
    topics = "orders",
    groupId = "order-workers",
    concurrency = "3"
)
public void onOrder(ConsumerRecord<String, OrderEvent> record) {
    OrderEvent event = record.value();
    orderService.process(event);

    log.info("Processed topic={}, partition={}, offset={}, key={}",
            record.topic(), record.partition(), record.offset(), record.key());
}
```

The method is invoked separately per record. The application can easily tie failures to a specific event and apply per-record validation and retries. On the flip side, if per-event work has high overhead—such as opening a database transaction or calling a remote API—the repeated cost per record can be high.

### 1.2 Receiving Payload or Metadata

If Kafka metadata is not needed, the listener can accept the payload directly:

```java
@KafkaListener(topics = "orders", groupId = "order-workers")
public void onOrder(OrderEvent event) {
    orderService.process(event);
}
```

When metadata such as topic, partition, offset, timestamp, or key is needed, accept `ConsumerRecord` or use Spring Kafka headers:

```java
@KafkaListener(topics = "orders", groupId = "order-workers")
public void onOrder(
        OrderEvent event,
        @Header(KafkaHeaders.RECEIVED_KEY) String key,
        @Header(KafkaHeaders.RECEIVED_PARTITION) int partition,
        @Header(KafkaHeaders.OFFSET) long offset) {

    orderService.process(event);
    log.info("key={}, partition={}, offset={}", key, partition, offset);
}
```

Verify header names and data types against the Spring Kafka version in use. `ConsumerRecord` is a clean choice when full metadata is needed without declaring many header parameters.

### 1.3 When Should You Use a Record Listener?

Record listeners are generally suitable when:

- Each event has independent business logic or can fail independently.
- Per-record retries, DLT, or error tracking are required.
- Fine-grained control over processing and offset commit timing is needed.
- Per-record work is lightweight and low latency matters more than bulk throughput.
- Sequential per-partition processing and simple error observability are desired.

Using a record listener does not mean Kafka fetches only one record at a time. The consumer still polls batches of records; Spring Kafka simply invokes the method individually for each record in the batch.

## 2. How Does a Batch Listener Work?

### 2.1 One Listener Invocation for Many Records

A batch listener receives a collection of records in a single call. The batch typically comes from the result of a consumer `poll()` and can contain records from multiple partitions owned by that consumer.

To use a batch listener, configure `ConcurrentKafkaListenerContainerFactory` with `setBatchListener(true)`:

```java
@Configuration
public class KafkaListenerConfiguration {

    @Bean
    ConcurrentKafkaListenerContainerFactory<String, OrderEvent> batchFactory(
            ConsumerFactory<String, OrderEvent> consumerFactory) {

        var factory = new ConcurrentKafkaListenerContainerFactory<String, OrderEvent>();
        factory.setConsumerFactory(consumerFactory);
        factory.setBatchListener(true);
        factory.setConcurrency(3);
        factory.getContainerProperties().setAckMode(ContainerProperties.AckMode.BATCH);
        return factory;
    }
}
```

The listener specifies this factory:

```java
@KafkaListener(
    topics = "orders",
    groupId = "order-batch-workers",
    containerFactory = "batchFactory"
)
public void onOrders(List<ConsumerRecord<String, OrderEvent>> records) {
    List<OrderEvent> events = records.stream()
            .map(ConsumerRecord::value)
            .toList();

    orderService.processBatch(events);
}
```

`setBatchListener(true)` switches the container to batch mode. A batch does not necessarily contain `max.poll.records` items; it can be smaller when traffic is light, fetches return partial data, or assigned partitions have fewer records.

### 2.2 Receiving Batch Metadata

Accepting `List<ConsumerRecord<K,V>>` gives access to each record's metadata. Accepting only `List<OrderEvent>` focuses on payloads but omits partition and offset details.

Batch listeners can also accept `ConsumerRecords<K,V>` when per-partition operations are needed. Regardless of parameter type, remember that a batch can span multiple partitions and carries no global ordering across partitions.

### 2.3 How Batching Reduces Overhead

Suppose each event must be written to a database. A record listener might run one insert statement per event. A batch listener can gather 100 events and call `batchInsert()` once, reducing round-trips and leveraging bulk inserts.

```java
@KafkaListener(
    topics = "orders",
    groupId = "order-batch-workers",
    containerFactory = "batchFactory"
)
public void onOrders(List<ConsumerRecord<String, OrderEvent>> records) {
    List<OrderEvent> events = records.stream()
            .map(ConsumerRecord::value)
            .toList();

    orderRepository.insertAll(events);
}
```

Batch listeners can increase throughput when downstream systems support bulk operations. If the service still processes each event sequentially in a loop, the gain may only come from reduced dispatch overhead and grouped transactions; benchmark before assuming batching is faster.

## 3. Comparing Record Listeners and Batch Listeners

| Criterion | Record listener | Batch listener |
|---|---|---|
| Method invocations | Once per record | Once per polled batch |
| Processing unit | Record | List/collection of records |
| Error handling | Easy to pinpoint the failing record | Must identify failing record/index or retry the batch |
| Bulk database/API | Must buffer records manually | Convenient to group and send in bulk |
| Latency | Processes each record immediately | May wait to assemble and process a batch |
| Application memory | Typically holds few records per call | Holds multiple payloads simultaneously |
| Offset commit | Can commit per record or per batch depending on AckMode | Typically commits after batch processing; `RECORD` is unsupported for batch listeners |
| Ordering | Naturally sequential per partition | Must preserve per-partition order when processing batches/parallelizing |
| Best suited for | Independent events, low latency, per-record errors | Bulk processing, high throughput, batch-capable downstream |

No single listener type is best for every topic. Choose based on latency targets, downstream bulk capabilities, record independence, and error-handling complexity.

## 4. Concurrency in Spring Kafka

### 4.1 Concurrency Creates Multiple Consumer Instances

Spring Kafka uses `ConcurrentMessageListenerContainer` to manage multiple child `KafkaMessageListenerContainer` instances. Each child container owns a Kafka consumer and runs the listener on its own consumer thread.

Example:

```java
factory.setConcurrency(3);
```

Spring creates up to three consumers for that listener. All consumers share the same `group.id`, so the Kafka group coordinator distributes partitions among them. Concurrency does not create extra partitions, nor does it allow a single partition to be read simultaneously by multiple consumers in the same group.

```mermaid
flowchart TB
    L[@KafkaListener: orders] --> C[ConcurrentMessageListenerContainer]
    C --> C1[Child container 1\nKafka consumer 1]
    C --> C2[Child container 2\nKafka consumer 2]
    C --> C3[Child container 3\nKafka consumer 3]
    C1 --> P1[Assigned partitions]
    C2 --> P2[Assigned partitions]
    C3 --> P3[Assigned partitions]
```

### 4.2 Partition Count Limits Parallelism

Suppose a topic has 6 partitions and the listener has concurrency 3. Kafka can assign roughly 2 partitions per consumer, depending on the assignor and any other topics the group subscribes to.

If concurrency is 8 while the topic only has 3 partitions, at most 3 consumers receive partitions for that topic; the remaining consumers sit idle. Raising concurrency past the partition count does not raise topic throughput.

| Partitions assigned to group | Concurrency | Maximum partition-level parallelism |
|---:|---:|---:|
| 3 | 1 | 1 consumer handles 3 partitions |
| 6 | 3 | Up to 3 consumers processing concurrently |
| 6 | 6 | Up to 6 consumers, usually one partition each |
| 3 | 8 | At most 3 consumers have work; the rest are idle |
| 12 | 4 | Up to 4 consumers, averaging roughly 3 partitions each |

Partition count should be calculated from total partitions assigned within the group, not just one topic's partitions if the listener subscribes to multiple topics.

### 4.3 Where to Configure Concurrency?

Concurrency can be set on the factory:

```java
factory.setConcurrency(4);
```

Or directly on the listener:

```java
@KafkaListener(
    topics = "orders",
    groupId = "order-workers",
    concurrency = "4"
)
public void onOrder(OrderEvent event) {
    orderService.process(event);
}
```

The annotation value overrides the factory's default concurrency for that endpoint. In Spring Boot, you can set default concurrency via `spring.kafka.listener.concurrency`; for listeners needing different values, use the `concurrency` attribute on `@KafkaListener` or a dedicated factory.

### 4.4 Concurrency with Explicit Assignment

When a listener uses `topics` or `topicPattern`, consumers join the group and the Kafka assignor distributes partitions. When using `topicPartitions`, the application specifies partitions explicitly; Spring Kafka distributes those partitions across child containers according to concurrency. If fewer partitions are specified than concurrency, active consumers are capped by the specified partitions.

Do not confuse listener concurrency with partition count. To increase parallelism, evaluate partition count, key distribution, consumer capacity, and downstream throughput together.

## 5. Concurrency, Ordering, and Partitions

### 5.1 Kafka Guarantees Order Within a Single Partition

Kafka guarantees record order within each partition. In a consumer group, a partition is assigned to at most one consumer member at a time. Hence, a record listener running sequentially on the consumer thread naturally preserves partition order.

There is no global ordering across partitions. When concurrency is greater than 1, partitions are processed concurrently and completion times across partitions vary.

### 5.2 A Batch May Contain Multiple Partitions

A batch can include records from multiple partitions. Do not assume the entire batch list is a globally ordered business sequence. If ordering matters per `orderId`, ensure the producer uses `orderId` as the key so events for the same order land in the same partition, then process sequentially per partition.

When processing a batch with a worker pool, do not dispatch records from the same partition in a way that lets a later record finish before an earlier one if business rules require ordering. You can group the batch by partition and process each group sequentially while running different partition groups in parallel.

### 5.3 Raising Concurrency Does Not Improve Ordering Guarantees

Higher concurrency processes more partitions simultaneously, but does not turn a topic into a globally ordered stream. If all events must be processed in one strict global order, you need a single partition or a dedicated sequencing/coordination mechanism; a single partition limits throughput.

## 6. Offset Commits and AckMode

The Spring Kafka listener container manages offset commits via `AckMode`. When using containers, you should generally let the container manage commits and disable the Kafka client's auto-commit.

### 6.1 Common AckModes

| AckMode | Behavior |
|---|---|
| `RECORD` | Commits after each record is successfully processed by the listener; for record listeners only |
| `BATCH` | Commits after all records returned by a poll are successfully processed |
| `TIME` | Commits once the configured time interval elapses under appropriate batch completion conditions |
| `COUNT` | Commits once the processed record threshold is reached |
| `COUNT_TIME` | Combines record count and time thresholds |
| `MANUAL` | Listener calls `acknowledge()`; container commits on the appropriate batch/interval cycle |
| `MANUAL_IMMEDIATE` | Commits immediately when acknowledged on the consumer thread; from other threads, behavior may be queued depending on context |

For batch listeners, `AckMode.RECORD` is unsupported because the method receives and processes a batch as a unit. Typically `BATCH` or manual acknowledgment is used as required.

### 6.2 Record Listener with Manual Acknowledgment

```java
@KafkaListener(topics = "orders", groupId = "order-workers")
public void onOrder(OrderEvent event, Acknowledgment acknowledgment) {
    orderService.process(event);
    acknowledgment.acknowledge();
}
```

This requires configuring the container with `AckMode.MANUAL` or `MANUAL_IMMEDIATE` and `enable.auto.commit=false`. Acknowledge only after business side effects complete. If you acknowledge before the database commits, the application can skip records after a restart even though data was never persisted.

### 6.3 Batch Listener with Manual Acknowledgment

```java
@KafkaListener(
    topics = "orders",
    groupId = "order-batch-workers",
    containerFactory = "batchFactory"
)
public void onOrders(
        List<ConsumerRecord<String, OrderEvent>> records,
        Acknowledgment acknowledgment) {

    List<OrderEvent> events = records.stream()
            .map(ConsumerRecord::value)
            .toList();

    orderService.processBatch(events);
    acknowledgment.acknowledge();
}
```

Here, acknowledgment confirms the batch after `processBatch()` succeeds. If a batch fails mid-way, do not acknowledge the whole batch; use batch error handling to identify the failing record or design idempotent processing so the batch can be retried.

### 6.4 Never Commit Past Unfinished Records

If the application processes records asynchronously, offset commits must reflect a contiguous sequence of completed records per partition. For example, if offset 12 is still in flight while offset 13 finishes, committing offset 14 can skip offset 12 on the next read. Use worker coordination and completion tracking to acknowledge only safe progress.

## 7. Error Handling for Record Listeners and Batch Listeners

### 7.1 Record Listener

For record listeners, `DefaultErrorHandler` handles exceptions per record. You can configure retry counts, backoff, and a recoverer to send records to a DLT after retries are exhausted.

```java
@Bean
DefaultErrorHandler recordErrorHandler(DeadLetterPublishingRecoverer recoverer) {
    FixedBackOff backOff = new FixedBackOff(1000L, 3L);
    return new DefaultErrorHandler(recoverer, backOff);
}
```

This example uses a fixed 1-second interval and up to 3 retries after the initial attempt. Classify non-retryable exceptions, bound total retry duration, and ensure DLT publishing succeeds before advancing offset progress.

### 7.2 Batch Listeners Must Identify the Failing Record

When one record in a batch fails, the application should pinpoint its index using `BatchListenerFailedException`. Spring Kafka can then handle records prior to the failing index and retry/recover the remainder per error handler configuration.

```java
@KafkaListener(
    topics = "orders",
    groupId = "order-batch-workers",
    containerFactory = "batchFactory"
)
public void onOrders(List<ConsumerRecord<String, OrderEvent>> records) {
    for (int i = 0; i < records.size(); i++) {
        try {
            orderService.process(records.get(i).value());
        } catch (Exception exception) {
            throw new BatchListenerFailedException(
                    "Cannot process order at batch index " + i,
                    exception,
                    i
            );
        }
    }
}
```

When the failing index is not identified, the container may have to retry the entire batch as fallback behavior. That causes already-succeeded records to run again; downstream must be idempotent.

### 7.3 Non-Blocking Retries and Batch Listeners

Spring Kafka `@RetryableTopic` supports non-blocking retries via retry topics for many record listener cases, but does not support batch listeners. If retry topics are required, use a record listener or design a pipeline that splits batches into records with explicit retry metadata.

When batch processing is required, use bounded blocking retries, a batch error handler, or explicitly forward failing records to retry/DLT topics in a workflow that keeps offsets and side effects consistent.

## 8. Tuning Batch Size and Poll Interval

### 8.1 `max.poll.records`

`max.poll.records` caps the maximum records returned by a single `poll()`. For batch listeners, it is one of the factors governing batch size. For record listeners, it still governs how many records the consumer fetches per poll, even though the listener method is called once per record.

Large batches can improve bulk efficiency, but also:

- Increase heap required to hold deserialized payloads.
- Increase execution time for a single listener invocation.
- Increase the time before the consumer's next `poll()`.
- Broaden the scope of records that may be reprocessed if a batch fails.

### 8.2 `max.poll.interval.ms`

If batch processing exceeds `max.poll.interval.ms`, the consumer may be considered stalled and trigger a group rebalance. Total processing time must account for blocking retries, database/API calls, and GC pauses.

Do not simply inflate `max.poll.interval.ms` to hide oversized batches. Measure p95/p99 processing time, lower `max.poll.records`, limit downstream concurrency, or move long retries to retry topics where appropriate.

### 8.3 Fetch Size and Memory

`fetch.max.bytes` and `max.partition.fetch.bytes` affect how much data the consumer fetches from brokers. Actual sizes also depend on record batches and partitions. When increasing batch sizes, monitor heap, GC pauses, and queue depth; do not set limits below valid producer batch sizes.

## 9. Spring Boot Configuration

Example configuration for a record listener with default concurrency of 3:

```yaml
spring:
  kafka:
    consumer:
      group-id: order-workers
      enable-auto-commit: false
      max-poll-records: 100
      properties:
        max.poll.interval.ms: 300000
    listener:
      type: single
      concurrency: 3
      ack-mode: record
```

To make the Spring Boot auto-configured factory a batch listener by default, change `spring.kafka.listener.type` to `batch` and choose an appropriate `ack-mode`. If an application uses both record and batch listeners, declare two separate `ConcurrentKafkaListenerContainerFactory` beans to avoid confusing global defaults.

When dedicated factories are needed, configure them explicitly in Java:

```java
@Bean
ConcurrentKafkaListenerContainerFactory<String, OrderEvent> recordFactory(
        ConsumerFactory<String, OrderEvent> consumerFactory) {
    var factory = new ConcurrentKafkaListenerContainerFactory<String, OrderEvent>();
    factory.setConsumerFactory(consumerFactory);
    factory.setConcurrency(3);
    factory.getContainerProperties().setAckMode(ContainerProperties.AckMode.RECORD);
    return factory;
}

@Bean
ConcurrentKafkaListenerContainerFactory<String, OrderEvent> batchFactory(
        ConsumerFactory<String, OrderEvent> consumerFactory) {
    var factory = new ConcurrentKafkaListenerContainerFactory<String, OrderEvent>();
    factory.setConsumerFactory(consumerFactory);
    factory.setBatchListener(true);
    factory.setConcurrency(3);
    factory.getContainerProperties().setAckMode(ContainerProperties.AckMode.BATCH);
    return factory;
}
```

If both listeners must read the entire topic independently, use separate group IDs. If they share a group ID, they split partitions so each partition belongs to only one consumer member at a time; make sure that is the intended design.

## 10. Choosing Concurrency by Workload

### 10.1 Calculate from Partitions First

Start with the partition count and expected consumer members. If a topic has 12 partitions, concurrency 3 creates up to 3 active consumers with about 4 partitions each; concurrency 12 can create 12 consumers with one partition each. Actual distribution depends on the assignor and group subscriptions.

### 10.2 Account for Downstream Capacity

If each listener queries a database, concurrency must match the connection pool and query capacity. For instance, if the database allocates only 20 connections to the service, do not spawn 100 listener threads querying the database simultaneously without separate throttling.

Set concurrency limits on dependencies, size connection pools appropriately, and use bounded worker queues. Higher Kafka concurrency will not make a database faster if the database is the bottleneck.

### 10.3 Measure Before Scaling Up

Monitor these metrics:

- Consumer lag per partition and lag drain/growth rate.
- Records consumed/second and processing latency p95/p99.
- Number of consumer members with assignments and partitions per member.
- Rebalance count/duration and heartbeat/poll interval errors.
- CPU, heap, GC pauses, thread count, and queue depth.
- Database connection pool usage, query latency, and lock waits.
- Retry rate, DLT rate, and deserialization errors.

Increase concurrency incrementally. If throughput plateaus while CPU, context switching, or downstream latency climbs, lower concurrency or optimize processing instead of scaling further.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking record listener means the consumer polls one record at a time | Misunderstands Kafka client batching | Distinguish poll batching from how Spring invokes the method |
| Enabling batch listener with wrong method parameter type | Conversion or listener invocation errors | Use `List<T>`, `List<ConsumerRecord<K,V>>`, or supported batch types |
| Setting concurrency greater than partition count | Idle consumers with no throughput gain | Size concurrency based on assigned partitions |
| Increasing concurrency past connection pool size | Database/API overload | Throttle downstream and worker concurrency |
| Oversized batches | Higher heap usage, longer processing, exceeded poll intervals | Lower `max.poll.records`, measure p99 |
| Using `AckMode.RECORD` with a batch listener | Unsupported configuration | Use `BATCH` or manual acknowledgment |
| Acknowledging before side effects complete | Risk of losing records after restart | Ack after processing succeeds |
| Uncontrolled parallel processing within the same partition | Out-of-order completion and over-committing offsets | Serialize per partition and track contiguous offsets |
| Batch fails without identifying index | Entire batch may be retried, creating duplicates | Throw `BatchListenerFailedException` with the appropriate index |
| Using `@RetryableTopic` on a batch listener | Incompatible with batch listeners | Use record listeners or appropriate blocking/batch retries |
| Sharing a group ID between two listeners that must read independently | Partitions are split instead of each receiving all events | Use separate group IDs per workload |

## 12. Production Checklist

- Choose record or batch listener based on latency, bulk capability, and error handling.
- Configure record/batch listener factories explicitly.
- Keep concurrency within partition needs and downstream capacity.
- Verify actual partition assignments once the group stabilizes.
- Match `max.poll.records` and `max.poll.interval.ms` to p99 processing time.
- Align `AckMode` with listener type; batch listeners must not use `RECORD`.
- Disable auto-commit when the container manages acknowledgments/commits.
- Complete side effects before acknowledging/committing offsets.
- Ensure batch error handlers identify failing records or support idempotent batch retries.
- Preserve ordering per partition/key; do not assume global ordering.
- Bound worker queues, database connections, and downstream concurrency.
- Provide dashboards tracking lag, processing latency, rebalances, heap, retries, and DLT.
- Test scaling concurrency up/down, mid-batch failures, slow downstream dependencies, and consumer restarts in staging.

## Conclusion

Record listeners invoke your method once per record and suit independent processing, low latency, and per-record error handling. Batch listeners pass multiple records from a single poll, suiting workloads where downstream supports bulk operations and batches can be handled as a unit. Concurrency creates multiple consumers in the same group, though assigned partitions and downstream capacity dictate actual useful parallelism.

When deploying Spring Kafka, align factories and AckMode with the listener type, bound `max.poll.records` by heap and processing duration, and choose concurrency based on partition counts and downstream capacity. Preserve ordering within each partition, handle batch failures deliberately, and commit offsets only after side effects succeed. Measure consumer lag, p99 latency, rebalances, and resource utilization before increasing concurrency to achieve steady throughput without overloading dependent systems.

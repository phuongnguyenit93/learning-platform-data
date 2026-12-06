# KafkaConsumer Lifecycle and Minimum Configuration

`KafkaConsumer` is the Java client used to read records from topics and participate in a consumer group. For the consumer to work properly, the application needs to create the client with appropriate configuration, subscribe to topics, call `poll()` continuously, process records, manage offsets, and close the consumer when stopping. These steps form the basic lifecycle of a consumer.

A consumer is stateful and participates in group coordination. It is not like an HTTP client that can be called once and forgotten: `poll()` both fetches records and helps the client maintain its progress in the group, receive assignments, and handle rebalances. Understanding this lifecycle is the foundation for deploying stable Java/Spring Kafka services.

## 1. Overall Lifecycle

An application using `KafkaConsumer` directly typically goes through the following phases:

1. Load configuration and create `KafkaConsumer`.
2. Call `subscribe()` to register one or more topics.
3. Call `poll()` to join the consumer group, receive partition assignments, and fetch records.
4. Process records in an order suitable for business logic.
5. Commit offsets according to the chosen policy.
6. Repeat `poll()` while the application remains active.
7. Stop accepting work, complete appropriate processing, and call `close()` to release resources.

```mermaid
flowchart TD
    A["Load configuration"] --> B["Create KafkaConsumer"]
    B --> C["subscribe(topics)"]
    C --> D["poll(timeout)"]
    D --> E["Receive partition assignment / records"]
    E --> F["Process records"]
    F --> G["Commit offset per policy"]
    G --> H{"Continue running?"}
    H -->|Yes| D
    H -->|No| I["close()"]
    I --> J["Release resources"]
```

`subscribe()` only registers the intent to receive data. Joining the group and receiving partitions typically occur during subsequent `poll()` calls. Therefore, after subscribing, the application must start polling so that the consumer enters the group and receives its assignment.

## 2. Minimum Configurations

For a consumer to read topics using a consumer group, the configuration usually needs:

| Configuration | Example | Meaning |
|---|---|---|
| `bootstrap.servers` | `localhost:9092` | List of brokers used for initial connection and fetching metadata |
| `group.id` | `order-service` | Consumer group identifier; consumers in the same group share partition assignments |
| `key.deserializer` | `StringDeserializer` | Converts key bytes into a Java type |
| `value.deserializer` | `StringDeserializer` | Converts value bytes into a Java type |
| `enable.auto.commit` | `false` | Disables automatic offset commits so the application explicitly commits after processing |
| `auto.offset.reset` | `earliest` | Chooses the starting position when the group does not yet have a valid committed offset |

Example creating `Properties` for a consumer reading strings:

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-service");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
```

`bootstrap.servers` can contain multiple brokers so the client has additional initial connection points. The client fetches metadata from the cluster and then connects to the leader brokers of the assigned partitions. The bootstrap list does not need to enumerate every broker in the cluster.

### Choosing `group.id`

`group.id` identifies the logical group the consumer joins. Consumers with the same `group.id` coordinate to divide topic partitions; a partition is assigned to at most one consumer in the same group at a time. Different groups can independently read the same topic, with each group maintaining its own offsets.

Example:

- `order-service` reads the `orders` topic to update order status.
- `analytics-service` reads the same topic to aggregate metrics.

The two applications use two different group IDs, so they do not split records between each other; each group has its own reading progress. If two instances of `order-service` are started with the same group ID, Kafka distributes the partitions between the two instances.

With `subscribe()`, `group.id` is usually required. If using `assign()` to manually assign partitions, the application may not use group coordination in the standard way; in that case, it must manage assignments and offsets appropriately on its own.

### Choosing `auto.offset.reset`

`auto.offset.reset` is only applied when the group does not yet have a valid committed offset for a partition, such as a new group or an old offset that has fallen outside the retained log range.

| Value | Behavior |
|---|---|
| `earliest` | Starts from the earliest readable offset |
| `latest` | Starts from the end of the log at the time a reset is needed |
| `none` | Throws an error if no valid committed offset can be found |

Setting `earliest` does not make a group that already has offsets automatically rewind to the beginning of the topic. To replay, actively reset offsets using administrative tools or use a new group ID following a controlled procedure.

## 3. Creating KafkaConsumer and Subscribing to Topics

After preparing the configuration, create the consumer and subscribe to topics:

```java
KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);
consumer.subscribe(List.of("orders"));
```

A consumer can subscribe to multiple topics:

```java
consumer.subscribe(List.of("orders", "payments"));
```

When using `subscribe()`, the group coordinator manages membership and partition assignment. When group members change, topic partitions change, or relevant metadata changes, Kafka may trigger a rebalance to redistribute partitions.

Another option is `assign()`:

```java
consumer.assign(List.of(new TopicPartition("orders", 0)));
```

`assign()` hands partitions directly to the application and does not use the group's automatic partition distribution mechanism the way `subscribe()` does. This is an option for special cases requiring direct control over assignment; the application must handle more responsibilities itself, such as consumer coordination, ownership, and offsets. Do not call `subscribe()` and `assign()` simultaneously to control the same consumer.

## 4. `poll()` Is the Center of the Consumer Lifecycle

`poll(Duration)` fetches available records and participates in consumer group coordination. A basic consumer loop:

```java
while (running) {
    ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, String> record : records) {
        processOrder(record.key(), record.value());
    }
}
```

If there are no records yet, `poll()` may return an empty record set after the timeout. The application still needs to keep polling to maintain consumer activity, participate in rebalances, and receive new data.

Do not replace `poll()` with a long `sleep()` loop. If the application does not poll for a duration exceeding `max.poll.interval.ms`, the group may consider the consumer to be making no progress and redistribute its partitions to other members. In that case, the old consumer may lose its assignment and need to reprocess according to the new group state.

Some configurations related to polling:

| Configuration | Role |
|---|---|
| `max.poll.records` | Maximum number of records returned in a single poll |
| `max.poll.interval.ms` | Maximum interval between polls before the consumer is considered not making progress |
| `session.timeout.ms` | Duration the group coordinator waits for a heartbeat before considering a member disconnected, in group mechanisms where this setting applies |
| `heartbeat.interval.ms` | Heartbeat frequency according to the corresponding group protocol configuration |

Modern Kafka clients may use a background heartbeat, but the application must still call poll at the right cadence to process data and maintain group progress. Heartbeats do not replace the requirement to poll regularly.

## 5. Processing Records and Committing Offsets

Each `ConsumerRecord` provides information such as topic, partition, offset, key, value, timestamp, and headers. The offset is the record's position within a partition, not a global sequence number across the topic.

When `enable.auto.commit=true`, the client automatically commits offsets periodically according to `auto.commit.interval.ms`. This approach is simple, but it may commit poll progress before the application completes side effects, depending on how batches are processed. If the service needs explicit control to save progress only after successful processing, it usually sets `enable.auto.commit=false` and commits manually.

Example of synchronous commit after processing the entire batch:

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-service");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("orders"));

    while (true) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> record : records) {
            processOrder(record.key(), record.value());
        }

        if (!records.isEmpty()) {
            consumer.commitSync();
        }
    }
}
```

This is a minimal loop; long-running applications need a stop condition and a shutdown mechanism as shown in the following section. If `processOrder()` throws an error before committing, the batch's offsets have not been committed by this code. When the consumer restarts, the records may be read again. Therefore, side effects should be idempotent, for example using an `eventId` or a unique business key to avoid duplicate writes to the database.

`commitSync()` commits processed offsets according to the consumer state at the time of the call and waits for the commit result. Do not commit before processing finishes if you want to avoid skipping records when the application fails. With parallel processing or partial batch success, do not blindly commit all offsets; track contiguously processed offsets per partition and commit only up to the safe position.

## 6. A Java Consumer Program with a Full Lifecycle

The example below illustrates creating a consumer, subscribing, polling, processing, committing after a batch, and shutting down safely upon receiving a shutdown signal. `wakeup()` is a special method that can be called from another thread to wake up a consumer currently inside `poll()`; the `close()` operation is still performed on the thread that owns the consumer.

```java
import java.time.Duration;
import java.util.List;
import java.util.Properties;
import java.util.concurrent.atomic.AtomicBoolean;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.errors.WakeupException;
import org.apache.kafka.common.serialization.StringDeserializer;

public class OrderConsumerApp {
    public static void main(String[] args) {
        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-service");
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
        props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

        AtomicBoolean running = new AtomicBoolean(true);

        try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
            Runtime.getRuntime().addShutdownHook(new Thread(() -> {
                running.set(false);
                consumer.wakeup();
            }, "consumer-shutdown"));

            consumer.subscribe(List.of("orders"));

            try {
                while (running.get()) {
                    ConsumerRecords<String, String> records =
                            consumer.poll(Duration.ofMillis(500));

                    for (ConsumerRecord<String, String> record : records) {
                        processOrder(record.key(), record.value());
                    }

                    if (!records.isEmpty()) {
                        consumer.commitSync();
                    }
                }
            } catch (WakeupException e) {
                if (running.get()) {
                    throw e;
                }
                // Wakeup triggered by shutdown hook to terminate the loop.
            }
        }
        // try-with-resources calls close() after the loop ends.
    }

    private static void processOrder(String orderId, String event) {
        System.out.printf("Processing order %s: %s%n", orderId, event);
    }
}
```

The example illustrates the basic lifecycle. Production applications need to replace `processOrder()` with business logic that includes error handling, logging, metrics, and idempotency. If one record in a batch fails, you should not commit the offsets of the entire batch as if every record succeeded; you must define a retry policy, quarantine the failed record, or stop processing so it can be re-read.

In the example, the shutdown hook only flips the flag and calls `wakeup()`. It does not call `close()` directly because `KafkaConsumer` is not thread-safe; `close()` is executed when the main thread exits the try-with-resources block.

## 7. KafkaConsumer Is Not Thread-Safe

`KafkaConsumer` is not designed for multiple threads to concurrently call methods such as `poll()`, `subscribe()`, `commitSync()`, or `close()`. The simple and safe model is one consumer owned by one thread; that thread performs all consumer operations.

If business processing needs to run in parallel, records can be handed off to a worker pool, but it must be strictly managed:

- Do not commit offsets past records that have not finished processing within the same partition.
- Pause partitions with `pause()` when the worker queue is full and resume with `resume()` when capacity becomes available.
- Preserve ordering by key/partition if business logic requires ordering.
- Keep calling `poll()` frequently enough so group coordination continues working.
- During a rebalance, do not allow an old worker and a new consumer to process the same partition concurrently without an ownership mechanism.

Another approach is running multiple consumer instances, each on its own thread using the same `group.id`. Kafka will distribute partitions among them. The number of consumers that can usefully process in parallel within one group is bounded by the number of assigned partitions.

## 8. Rebalance and Partition Management Listener

When a consumer group's membership or assignment changes, Kafka performs a rebalance. A consumer may receive new partitions or have old partitions revoked. During the handoff window, the application must finish safe processing and save the correct offsets before losing partition ownership.

A `ConsumerRebalanceListener` can be registered:

```java
consumer.subscribe(List.of("orders"), new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        // Complete processing known to be safe and commit appropriate offsets.
        consumer.commitSync();
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        // Initialize per-partition state or resources if needed.
    }
});
```

This is a simple example for synchronous processing on the same thread. In a parallel processing system, do not blindly commit all offsets in `onPartitionsRevoked()`; commit only contiguously processed successful offsets and ensure that workers for the revoked partitions have stopped or handed off safely.

Rebalances can occur when a new consumer joins, a consumer leaves the group, a consumer fails to poll on time, partition counts change, or certain metadata changes occur. Monitoring rebalance logs and batch processing times helps identify the cause of group churn.

## 9. Closing the Consumer and Graceful Shutdown

`close()` closes network connections, releases internal resources, and leaves the consumer group. A timeout can be specified:

```java
consumer.close(Duration.ofSeconds(10));
```

In a long-running Java application, stop accepting new work, wake up `poll` if needed, finish or terminate the current batch within a deadline, commit offsets safely, and then close the consumer. `close()` does not replace business-level offset commits; with manual commit, the application must explicitly decide which offsets have finished processing.

`wakeup()` is the standard way to request a thread blocked in `poll()` to exit early. Another thread may call `wakeup()`, while the remaining consumer operations should stay on the consumer-owning thread. When `poll()` throws `WakeupException`, check the shutdown flag: if the application is stopping, exit the loop; otherwise, handle it as an error to report.

If the consumer is managed by a Spring Kafka listener container, Spring coordinates the listener and consumer lifecycle. When the application stops, let the container stop according to Spring's lifecycle and configure an appropriate shutdown timeout; do not manually close the framework-created consumer inside a listener.

## 10. Additional Configurations for Production

Beyond the minimum configuration, consider additional properties based on the workload:

| Configuration | Purpose | Notes |
|---|---|---|
| `client.id` | Names the client for identification in logs/metrics | Should distinguish service and instance |
| `max.poll.records` | Limits the number of records returned by one poll | Larger batches require more processing time and memory |
| `max.poll.interval.ms` | Limits the time between polls | Must be long enough for batch processing while still detecting stuck consumers |
| `fetch.min.bytes` | Minimum amount of data desired for a fetch response | Increasing can improve throughput at the cost of latency |
| `fetch.max.wait.ms` | Time the broker waits to accumulate enough fetch data | Balances latency and throughput |
| `max.partition.fetch.bytes` | Limits fetched data per partition | Must be compatible with large record batch sizes |
| `session.timeout.ms` | Timeout to detect a disconnected member per the group protocol | Depends on the broker and group protocol used |
| `heartbeat.interval.ms` | Heartbeat cadence in the corresponding group protocol | Typically set smaller than session timeout per version recommendations |

Do not copy a production configuration set without load testing. Determine record sizes, partition counts, processing time per batch, throughput, and latency SLAs, then tune each configuration accordingly.

## 11. Configuring a Consumer with Spring Boot and Spring Kafka

In a Spring Boot application, consumer configuration is typically declared in `application.yml`; `ConcurrentKafkaListenerContainerFactory` or Spring Boot auto-configuration creates the listener container and manages the consumer.

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: order-service
      enable-auto-commit: false
      auto-offset-reset: earliest
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
    listener:
      ack-mode: record
```

Listener example:

```java
@Component
public class OrderListener {
    @KafkaListener(topics = "orders", groupId = "order-service")
    public void onMessage(ConsumerRecord<String, String> record) {
        processOrder(record.key(), record.value());
    }
}
```

With a listener container, Spring coordinates the poll loop, rebalance callbacks, commits according to the acknowledgement mode, and shutdown lifecycle. `ack-mode` must be chosen based on how processing works and container configuration; for instance, `record` is only suitable when the listener processes records synchronously and returns only after business logic completes. For asynchronous processing, configure acknowledgement and the container according to the API of the Spring Kafka version in use.

Do not mix manually creating a `KafkaConsumer` with a consumer managed by a listener container for the same processing flow. Choose a clear lifecycle model to avoid closing the consumer from the wrong thread or committing offsets outside the container.

## 12. Common Misconceptions

- **"Calling `subscribe()` means the consumer has started reading."** The consumer needs `poll()` to join the group, receive assignments, and fetch records.
- **"`auto.offset.reset=earliest` always reads from the beginning of the topic."** This setting only applies when there is no valid committed offset.
- **"Each consumer group can only read a topic once."** Different groups read independently and keep their own offsets.
- **"KafkaConsumer can be used from multiple threads."** The consumer is not thread-safe; only `wakeup()` is designed to be called from another thread in this model.
- **"`close()` automatically guarantees all records are processed and offsets are committed."** The application must manage processing and commits according to business semantics.
- **"Leader election always causes a consumer group rebalance."** A partition leader can change while the group assignment remains unchanged.
- **"Increasing `max.poll.records` always increases throughput."** Large batches can cause processing to exceed `max.poll.interval.ms`, increase memory usage, and trigger rebalances.
- **"A Spring listener needs to close KafkaConsumer itself."** The listener container owns the consumer and manages its lifecycle.

## 13. Implementation Checklist

- [ ] `bootstrap.servers`, `group.id`, and deserializers match the cluster/topic/payload.
- [ ] `auto.offset.reset` is chosen appropriately for new groups and scenarios where committed offsets are lost.
- [ ] `enable.auto.commit` is set according to the processing policy; manual commit is performed only after successful processing.
- [ ] `poll()` runs continuously and batch processing time fits within `max.poll.interval.ms`.
- [ ] One `KafkaConsumer` is controlled by only one thread; `wakeup()` is used for shutdown from another thread.
- [ ] Rebalance listener does not commit past contiguously processed offsets.
- [ ] Side effects are idempotent to tolerate record redelivery.
- [ ] `close(Duration)` is called during shutdown lifecycle with an appropriate deadline.
- [ ] Spring listener container is managed by the framework, without manually closing internal consumers.
- [ ] Metrics exist for consumer lag, poll interval, rebalances, commit failures, and processing latency.

The `KafkaConsumer` lifecycle revolves around `subscribe()`, `poll()`, processing records, committing offsets, and `close()`. Minimum configuration specifies brokers, group, deserializers, and the starting position when no offset exists. Combined with a well-paced poll loop, post-processing commits, single-thread consumer ownership, and controlled shutdown, Java/Spring Kafka applications gain a solid foundation for scaling into retries, rebalances, and parallel processing.

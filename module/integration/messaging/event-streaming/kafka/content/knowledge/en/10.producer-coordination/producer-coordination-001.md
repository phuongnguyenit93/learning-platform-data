# Record accumulator, sender thread, and batching mechanism

## Objectives

`KafkaProducer.send()` typically returns before the broker acknowledges the record. The Java producer receives the record from the application thread, serializes it and selects a partition, puts the record into a per-partition buffer, and then a sender thread groups batches into requests and sends them to the broker. Understanding this path helps explain why Kafka achieves high throughput, why `linger.ms` affects latency, and why a producer can block even though the send API is asynchronous.

This lesson dives into `RecordAccumulator`, `ProducerBatch`, `BufferPool`, the sender thread, and the batching mechanism of the Kafka Producer. After this lesson, you will be able to:

- Describe the path of a record from `send()` to the callback after broker acknowledgement.
- Distinguish between a per-partition batch and a per-broker ProduceRequest.
- Explain the roles of `batch.size`, `linger.ms`, `buffer.memory`, and `max.block.ms`.
- Understand backpressure when the buffer is full and how the sender thread frees memory.
- Configure batching, compression, idempotence, and retries according to throughput/latency/durability goals.
- Observe producer metrics to identify small batches, long queue times, buffer pressure, or slow broker/network performance.

## 1. The big picture of the producer

KafkaProducer is thread-safe; multiple application threads can share a single instance. Each producer has a background sender thread responsible for sending requests and handling responses. Batching happens on the client before data is sent to the broker.

```mermaid
flowchart LR
    A[Application threads] -->|send(record)| P[KafkaProducer]
    P --> S[Serialize + partition selection]
    S --> R[RecordAccumulator]
    R --> Q[Per-partition queues\nProducerBatch]
    Q -->|ready batches| T[Sender thread]
    T --> N[NetworkClient]
    N --> B[Kafka broker]
    B -->|ProduceResponse| N
    N --> T
    T --> C[Callbacks / Future completion]
```

A record goes through these main steps:

1. The application thread calls `producer.send(record, callback)`.
2. The producer runs interceptors, serializes key/value, and determines the partition.
3. The producer retrieves the required metadata and appends the record to the partition's batch in `RecordAccumulator`.
4. The sender thread checks which partitions are ready to send, groups batches by target broker, and builds a ProduceRequest.
5. `NetworkClient` sends the request asynchronously and receives the response from the broker.
6. The producer completes the Future and invokes the callback for each record in the batch; the batch buffer is freed or reused.

`send()` does not mean "the record has reached the broker". It usually only means the record has been accepted into the client's send pipeline. The application needs to track the callback/Future to know the send result.

## 2. Detailed path of `send()`

### 2.1. Validating and preparing the record

When `send()` is called, the producer performs some work on the calling thread:

- Checks that the producer is not closed and the record is valid.
- Runs producer interceptors if configured.
- Fetches topic/partition metadata; if metadata is not yet available, the producer may wait for a metadata update.
- Serializes key and value into byte arrays.
- Determines the partition via the partitioner or the partition specified in `ProducerRecord`.
- Checks the record/batch size against client limits.

Serialization and partitioning happen on the `send()` call path. A slow serializer or custom partitioner will slow down the application thread before the record is placed into the accumulator. `max.block.ms` does not bound the execution time inside an application-supplied serializer/partitioner.

### 2.2. Appending to RecordAccumulator

`RecordAccumulator` manages the buffers and batches waiting to be sent. Data is organized by topic-partition. When a record arrives:

1. The producer looks up the open batch deque of the target partition.
2. If the current batch has enough space, the record is appended to that batch.
3. If the batch is full or no suitable batch exists, the producer requests a buffer from `BufferPool` and creates a new `ProducerBatch`.
4. The new batch is placed into the partition's deque and waits for the sender thread to send it.

Records can only be placed in the same batch when they are routed to the same partition. Records for two different partitions are not mixed into the same `ProducerBatch`, even if they belong to the same topic.

### 2.3. Sender thread and NetworkClient

The sender thread runs in the background, waking up when new records arrive or when network responses need to be processed. It:

- Determines which batches are ready based on size, wait time, retry, or flush/close conditions.
- Groups batches by their corresponding leader broker.
- Creates a ProduceRequest that can contain multiple record batches, each belonging to a partition.
- Sends the request via `NetworkClient` without blocking application threads waiting for the socket response.
- Tracks in-flight requests, retries retriable errors, and processes acknowledgements.
- Completes callbacks/Futures and returns buffers to the pool when a batch finishes.

A ProduceRequest can contain batches from multiple partitions if those partitions have their leader on the same broker. However, a single batch does not contain records from multiple partitions. This is an important distinction between per-partition batching and per-broker request grouping.

## 3. RecordAccumulator and ProducerBatch

`RecordAccumulator` is the central buffer of the producer. Each topic-partition has its own batch queue. A `ProducerBatch` contains records of the same partition and is serialized into a record batch in the Kafka format.

For example, a producer is sending to three partitions:

```text
RecordAccumulator
  commerce.orders-0 -> [Batch A: 16 KB] -> [Batch B: open]
  commerce.orders-1 -> [Batch C: 12 KB]
  commerce.orders-2 -> [Batch D: open]
```

When the sender runs, if partition 0 and partition 1 share a leader on broker 1, the request to broker 1 can carry Batch A and Batch C. Batch D can be sent to another broker if partition 2 has its leader on that broker.

The accumulator allows the producer to group records before performing network I/O. Once a batch is sent and completed, the batch memory is returned to `BufferPool` so new records can reuse it.

### 3.1. BufferPool

`BufferPool` manages most of the producer memory dedicated to records waiting to be sent, up to the `buffer.memory` limit. The producer reuses buffers instead of allocating a new byte array for every record batch.

If the application sends faster than the broker receives and the sender frees buffers, batches will gradually occupy the buffer pool. When there is not enough memory for a new batch, the thread calling `send()` may have to wait for a buffer to be freed. The wait time is bounded by `max.block.ms`; if a buffer cannot be allocated within that time, the producer throws `BufferExhaustedException` (a subclass of `TimeoutException`).

`buffer.memory` is not a hard limit for the entire producer heap. The producer also uses memory for metadata, in-flight requests, compression, Java objects, serializers, and other internal structures.

## 4. Batching: batch.size and linger.ms

Batching reduces the number of requests and processing overhead on both client and broker. Kafka groups records by partition, then sends a batch when readiness conditions are met.

### 4.1. `batch.size`

`batch.size` sets the target/maximum size for a batch in bytes. The default value in Kafka Producer 4.1 is `16384` bytes (16 KiB).

- Small batches are sent easily before many records accumulate, increasing request count and overhead.
- Large batches have a chance to group more records, reducing the request rate and often improving the compression ratio.
- Large batches also hold more buffers for active partitions, which can increase memory pressure.
- This is the batching limit per partition, not the total size of the entire ProduceRequest.

`batch.size` should not be mistaken for a system-wide limit on single-message size. Record/batch size is also constrained by `max.request.size` on the producer and `max.message.bytes`/corresponding configs on the broker/topic. An oversized record cannot be resolved simply by increasing `batch.size`; limits on both sides must be checked.

### 4.2. How partitioning affects batching

With the default partitioner in Kafka 4.1:

- If a record has a key and no partition is specified, the producer chooses a partition based on the hash of the key.
- If a record has no key and no partition is specified, the producer uses sticky partitioning: sending to one partition for a period so batches on that partition have a chance to reach `batch.size`, then switching to another partition.
- If a partition is specified in `ProducerRecord`, the producer uses that partition if valid.

Sticky partitioning helps keyless records form batches more efficiently than per-record round-robin. If even distribution or custom rules are needed, a custom partitioner can be used, but its impact on batching and ordering must be evaluated.

### 4.3. `linger.ms`

`linger.ms` gives the producer a wait window so subsequent records have a chance to join the same batch. A batch is sent when:

- The batch reaches `batch.size` and can be sent immediately.
- The batch's linger time has expired.
- Flush/close or other readiness conditions require sending.

In Kafka 4.1, the default `linger.ms` is `5 ms`. The default before Kafka 4.0 was `0`; Kafka 4.0 changed the default to 5 ms because larger batches generally improve efficiency without significantly increasing overall latency in many workloads.

`linger.ms` is an additional wait cap for batching under normal conditions, not an end-to-end latency guarantee. Broker backpressure, queueing, retries, network, and acknowledgements can make completion time longer.

### 4.4. Per-partition batching

Effective batching depends on the number of records flowing into the same partition within a time window. For example:

- 10,000 records/sec concentrated into one partition usually fill batches quickly.
- 10,000 records/sec spread evenly across 100 partitions can create 100 streams of small batches, with each batch having to wait longer to fill.
- If keys are unevenly distributed, a hot partition has large batches while other partitions only have small batches.

Therefore, increasing the partition count can increase parallelism, but it also spreads traffic and makes average batches smaller if throughput does not increase proportionally. Measure `batch-size-avg` and `records-per-request-avg` after changing the partition count.

## 5. Sender thread: readiness conditions for sending

The sender does not necessarily send every batch as soon as a record is appended. It checks whether a batch is full, linger has expired, it is being retried, or a flush is needed. Then the sender groups sendable batches targeting the same broker.

```mermaid
flowchart TD
    A[Sender wakes up] --> B{Ready batches?}
    B -->|No| C[Wait for metadata, new record, or network event]
    C --> A
    B -->|Yes| D[Group batches by broker]
    D --> E[Check connection and in-flight limit]
    E --> F[Build ProduceRequest]
    F --> G[NetworkClient sends request]
    G --> H{Receive response?}
    H -->|Success| I[Complete callback/Future, return buffer]
    H -->|Retriable error| J[Queue batch for retry with backoff]
    H -->|Fatal error| K[Complete callback with exception]
    I --> A
    J --> A
    K --> A
```

The sender thread is a critical resource of a producer. Callbacks run on the producer's I/O thread in the normal processing path; a callback that does heavy work or blocks can impede response processing and sending subsequent requests. Callbacks should be short and avoid calling external services or long synchronous waits. If further processing is needed, offload the work to a separate executor.

A producer typically has one sender thread. Creating too many KafkaProducer instances increases the number of threads, connections, buffer pools, and in-flight requests. In most applications, reuse a thread-safe producer instead of creating/closing a producer per record.

## 6. Buffer pressure and backpressure

A producer can experience memory pressure when:

- Publish rate exceeds the broker's processing rate.
- The broker or network is slow, keeping in-flight requests alive longer.
- There are many active partitions and many batches held simultaneously in the buffer.
- Batch size is too large or linger is too long relative to throughput.
- The broker rejects writes due to low ISR, quotas, or transient errors, causing retries to hold batches longer.

When the buffer pool runs short of space, `send()` can block waiting for memory. This is intentional backpressure: the producer does not keep accepting records unboundedly and exhaust the heap.

### 6.1. `buffer.memory`

`buffer.memory` is the total buffer capacity the producer can use to hold records waiting to be sent. The default in Kafka 4.1 is `33554432` bytes (32 MiB).

Increasing this value can absorb larger bursts or more active partitions, but it does not make the broker process faster. If the bottleneck is the broker/network, a larger buffer only delays the moment the producer applies backpressure and increases the memory footprint.

### 6.2. `max.block.ms`

`max.block.ms` bounds how long APIs like `send()` and `partitionsFor()` can block when waiting for metadata or buffer space. The common default in Kafka 4.1 is 60 seconds. It does not include time spent inside user-supplied serializers/partitioners.

If `send()` throws `TimeoutException` before returning a Future, check:

- How many bytes remain in the buffer pool and how many threads are waiting.
- Whether the sender is congested due to the broker/network or in-flight requests.
- Whether metadata can be fetched; whether bootstrap servers and advertised listeners are correct.
- Whether the serializer/partitioner is unusually slow (this time is separate and not counted in `max.block.ms`).

### 6.3. How `delivery.timeout.ms` differs from `max.block.ms`

The two timeouts serve different roles:

| Configuration | Scope |
|---|---|
| `max.block.ms` | How long the application API call can block waiting for metadata or buffer before the record is enqueued |
| `delivery.timeout.ms` | Maximum time to report success/failure after `send()` returns; includes send wait, acknowledgement, and retries |
| `request.timeout.ms` | Time to wait for a response to a single request to the broker |

In Kafka 4.1, `delivery.timeout.ms` defaults to 120 seconds. Its value must be greater than or equal to `request.timeout.ms + linger.ms`. When designing timeouts, consider business processing time, retries, and application SLAs, not just network latency.

## 7. Compression and batching effectiveness

Kafka compresses at the record batch level. The more similar records a batch contains, the more effective compression usually is. Therefore, batching and compression are directly related:

- Small batches: lower latency in some workloads, but usually worse compression ratios.
- Large batches: better leverage of the compression dictionary/context, reducing bytes over the network and log storage size.
- Compression consumes CPU on the producer and broker; fast algorithms can reduce CPU usage, though the compression ratio may be lower.

Common options include `none`, `gzip`, `snappy`, `lz4`, and `zstd` (depending on version/client). For example:

```properties
compression.type=zstd
batch.size=32768
linger.ms=10
```

This is a starting point for benchmarking, not an optimal configuration for every workload. Compare CPU, network throughput, `compression-rate-avg`, batch size, and p95/p99 latency before deciding.

## 8. Retry, idempotence, and ordering

The sender thread manages in-flight requests and retries recoverable errors, such as leader transition errors or transient network errors. Retries improve send success rates, but duplicates and ordering must be controlled.

### 8.1. Idempotent producer

`enable.idempotence=true` allows the broker to identify producer retries via producer ID and sequence number, avoiding duplicate writes caused by retries within the producer session's guarantee scope. In modern Kafka clients, idempotence is enabled by default when no conflicting configuration is present; it is still good practice to declare it explicitly in important configurations so the intent is clear.

When idempotence is enabled, compatible configuration conditions are enforced by Kafka, including `acks=all`, `retries` greater than 0, and `max.in.flight.requests.per.connection` not exceeding the supported limit (5 in modern clients). Do not disable idempotence just to bypass a configuration error.

Idempotence protects against duplicates caused by retries in the producer protocol. It does not make downstream business operations idempotent and does not replace `eventId`/deduplication in consuming systems.

### 8.2. Ordering within a partition

Kafka guarantees record order by offset within a partition. If records for the same entity must maintain order, use a stable key so they are routed to the same partition. KafkaProducer also guarantees that callbacks for records sent to the same partition are invoked in send order.

When idempotence is enabled, the producer can maintain ordering across in-flight requests within client limits. If idempotence is disabled and multiple in-flight requests are allowed, retrying an older batch while a newer batch has already succeeded can reverse the observed order in some configurations. For workloads requiring strict ordering, enable idempotence and do not lower `max.in.flight.requests.per.connection` manually without understanding the throughput impact.

### 8.3. Delivery timeout and retries

Instead of merely setting `retries` very high, design `delivery.timeout.ms`, `request.timeout.ms`, and backoff according to your SLA. The producer can report an error before exhausting the retry count if the delivery deadline expires or the error is non-retriable.

If a callback receives an exception, the application should classify the error:

- Transient errors: consider business-layer retry with an idempotency key and backoff.
- Configuration/permission/schema errors: fix the root cause; continuous retrying will not help.
- Timeout with unknown outcome: the broker may have written the record while the acknowledgement did not reach the client; use an event ID and idempotent consumer design to handle resends.

## 9. Java Producer example

The example below creates a shared producer with batching, compression, and idempotence enabled. The bootstrap server configuration should point to the appropriate listener for the application environment.

```java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.serialization.StringSerializer;

import java.util.Properties;
import java.util.concurrent.Future;

public final class OrderPublisher implements AutoCloseable {
    private final KafkaProducer<String, String> producer;

    public OrderPublisher(String bootstrapServers) {
        Properties props = new Properties();
        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());

        props.put(ProducerConfig.ACKS_CONFIG, "all");
        props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
        props.put(ProducerConfig.BATCH_SIZE_CONFIG, 32 * 1024);
        props.put(ProducerConfig.LINGER_MS_CONFIG, 10);
        props.put(ProducerConfig.BUFFER_MEMORY_CONFIG, 64L * 1024 * 1024);
        props.put(ProducerConfig.COMPRESSION_TYPE_CONFIG, "zstd");
        props.put(ProducerConfig.DELIVERY_TIMEOUT_MS_CONFIG, 120_000);

        this.producer = new KafkaProducer<>(props);
    }

    public Future<RecordMetadata> publish(String orderId, String json) {
        ProducerRecord<String, String> record =
                new ProducerRecord<>("commerce.orders.events.v1", orderId, json);

        return producer.send(record, (metadata, exception) -> {
            if (exception != null) {
                // Log the error and forward it to the appropriate error-handling mechanism.
                System.err.println("Publish failed for order " + orderId + ": "
                        + exception.getMessage());
                return;
            }

            System.out.printf("topic=%s partition=%d offset=%d%n",
                    metadata.topic(), metadata.partition(), metadata.offset());
        });
    }

    @Override
    public void close() {
        producer.close();
    }
}
```

In this example, `orderId` is the key so events for the same order typically go to the same partition. The callback only logs a concise result; in a real application, use a logger and offload heavy work to an executor. Do not call `producer.close()` after every publish; the producer should be managed according to the application lifecycle.

### 9.1. Asynchronous and synchronous sending

`send()` returns a `Future<RecordMetadata>`. Calling `get()` immediately after each `send()` turns the send path synchronous and forfeits batching/concurrency benefits:

```java
// Do not use this pattern for high-throughput send paths:
RecordMetadata metadata = producer.send(record).get();
```

Instead, send multiple records consecutively and handle the callback/Future upon completion. Only use `get()` when the application genuinely needs to wait for the result at that point.

## 10. Spring Kafka configuration example

In Spring Boot, a similar producer can be configured in `application.yml`:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      acks: all
      batch-size: 32768
      buffer-memory: 67108864
      compression-type: zstd
      properties:
        enable.idempotence: true
        linger.ms: 10
        delivery.timeout.ms: 120000
        max.in.flight.requests.per.connection: 5
```

Spring Boot property names can vary across Spring Boot/Spring Kafka versions; check the configuration metadata of the dependency in use. The example does not set `retries`: modern Kafka clients default to retrying transient errors a very large number of times (`Integer.MAX_VALUE`), while `delivery.timeout.ms` is the practical total time limit. Usually there is no need to set `retries` manually; adjust the delivery timeout according to your SLA.

When using `KafkaTemplate`, sending still relies on the underlying KafkaProducer. Reuse the Spring-managed `KafkaTemplate`/producer factory; do not create a new producer on every service call.

## 11. Flush and close

`flush()` waits for all records sent prior to the flush call to complete. It is useful at boundaries where previous sends must be guaranteed to be processed, but it should not be called after every record because that breaks batching.

`close()` stops the producer, waits for in-flight requests/records up to the close timeout, and releases threads, connections, and buffers. Close the producer during application shutdown lifecycle. Do not omit closing the producer in CLI programs or short-lived jobs.

Do not call `flush()` inside a callback: KafkaProducer will throw a `KafkaException` because this operation can cause a deadlock on the I/O thread. Avoid calling `close()` or waiting synchronously in callbacks; keep callbacks short and offload heavy work to a separate executor.

## 12. Observing the producer and evaluating batching

KafkaProducer exposes metrics via JMX and the `producer.metrics()` API. Some useful metrics:

| Metric | Used to evaluate |
|---|---|
| `batch-size-avg`, `batch-size-max` | Average/maximum batch size; low values may indicate few records per partition or linger too short |
| `records-per-request-avg` | Average number of records per ProduceRequest |
| `compression-rate-avg` | Average batch compression ratio |
| `record-queue-time-avg`, `record-queue-time-max` | Time batches containing records spend in the producer queue before sending |
| `buffer-available-bytes` | Available buffer memory remaining |
| `bufferpool-wait-time-ns-total`, `bufferpool-wait-ratio` | Total time and ratio the producer had to wait for buffer memory |
| `waiting-threads` | Number of threads waiting on the buffer pool |
| `request-latency-avg`, `request-latency-max` | Request latency to the broker |
| `record-send-rate`, `record-retry-rate`, `record-error-rate` | Record send, retry, and error rates |

Metric names and JMX groups can vary by client version. Use the metric list of your exact Kafka client to configure dashboards.

### 12.1. Reading common signals

- Low `batch-size-avg` and low `records-per-request-avg`: check per-partition traffic, partition count, linger, and key distribution.
- Continuously decreasing `buffer-available-bytes` and increasing `waiting-threads`: the producer is experiencing backpressure; check the broker, network, retries, and publish rate.
- High `record-queue-time-avg` but low `request-latency-avg`: waiting time is mainly in queueing/batching or sender scheduling.
- Increasing `request-latency-avg` alongside retry rate: check broker load, network, ISR, and leader transition errors.
- Poor compression ratio: examine batch size, whether data has repetition, and the compression algorithm.

### 12.2. Benchmarking procedure

When tuning, change one configuration group at a time and measure on the same workload:

1. Keep record size, key distribution, partition count, and broker topology constant.
2. Record baseline throughput, p50/p95/p99 latency, batch size, records/request, CPU, and network.
3. Try changing `linger.ms` first to observe the latency/batch size trade-off.
4. Try increasing/decreasing `batch.size` within reasonable memory limits.
5. Compare `compression.type` against CPU/network.
6. Run burst loads to observe `buffer-available-bytes` and buffer wait time.
7. Verify that retries, error rate, and durability config still meet requirements.

Do not conclude a configuration is good based solely on average throughput. Examine p99 latency, queue time, buffer pressure, and error rate during both steady load and bursts.

## 13. Common issues

| Symptom | Common cause | Resolution |
|---|---|---|
| `send()` blocks for a long time | Metadata unavailable or buffer pool out of memory | Check bootstrap/metadata, `buffer.memory`, sender health, and broker/network |
| `TimeoutException` on append | Unable to allocate buffer within `max.block.ms` | Check `waiting-threads`, buffer availability, request latency, and publish rate |
| Batch size stays small | Few records per partition, many partitions, or low linger | Check key distribution, partition count, and try increasing `linger.ms` |
| Low throughput, high request rate | Small batches or many small requests | Measure batch metrics, tune batch size/linger, and check serialization |
| Producer memory grows | Large buffer, many partitions/batches, callbacks retaining objects, or many producer instances | Reuse the producer, check buffer pool and heap allocation |
| Slow callback handling | Callback blocks or performs heavy I/O on the sender thread | Offload heavy work to a separate executor |
| Retries continuously increase | Overloaded broker, flaky network, leader changes, or insufficient ISR | Check broker/network/ISR and delivery timeout; do not just increase retries |
| Record too large error | Exceeds `max.request.size` or broker/topic message limit | Reduce payload, split events, or align producer/broker/topic limits |

## 14. Labs and self-check questions

### Lab A — Observing batching

1. Create a topic `producer-batch-lab` with one partition.
2. Create a producer sending many records of roughly similar size.
3. Record `batch.size`, `linger.ms`, `records-per-request-avg`, and `batch-size-avg`.
4. Try `linger.ms=0`, then `linger.ms=10` and `linger.ms=30`.
5. Compare batch size, request rate, throughput, and p95 latency.
6. Repeat with a 12-partition topic and even key distribution to see the effect of per-partition batching.

### Lab B — Observing backpressure

1. Use a producer to generate load higher than the lab broker's capacity for a short period.
2. Lower `buffer.memory` to make buffer pressure easier to observe.
3. Monitor `buffer-available-bytes`, `waiting-threads`, `bufferpool-wait-ratio`, and `record-queue-time-avg`.
4. Stop the load and watch the sender drain batches and return buffers to the pool.
5. Explain why increasing the buffer only absorbs bursts and does not solve a long-term bottleneck.

### Self-check questions

1. What tasks does `KafkaProducer.send()` perform on the calling thread?
2. Why are records from two different partitions not placed in the same `ProducerBatch`?
3. How do the responsibilities of `RecordAccumulator` and `Sender` differ?
4. How do `batch.size` and `linger.ms` work together to decide when a batch is sent?
5. Why can increasing partition count make average batches smaller?
6. How are `buffer.memory` and `max.block.ms` related when the producer experiences backpressure?
7. At which stage does `max.block.ms` differ from `delivery.timeout.ms`?
8. Why can a callback doing heavy work slow down the producer?
9. At what level is compression performed, and why do larger batches usually compress better?
10. Which metrics help distinguish queue delay from request latency?

## Conclusion

The producer groups records by partition in `RecordAccumulator`; the sender thread takes ready batches, groups them by broker, and sends them via `NetworkClient`. `batch.size` controls batching size, `linger.ms` provides an opportunity to accumulate more records, and `buffer.memory` and `max.block.ms` control backpressure when the producer cannot send fast enough. Combining batching, compression, idempotence, and metric observation helps optimize throughput while maintaining required latency, ordering, and durability.

## References

- [Apache Kafka 4.1 — Producer configuration](https://kafka.apache.org/41/generated/producer_config.html)
- [Apache Kafka 4.1 — Producer API](https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html)
- [Apache Kafka 4.1 — Producer metrics](https://kafka.apache.org/41/operations/monitoring/)
- [Apache Kafka — Producer internals: RecordAccumulator](https://github.com/apache/kafka/blob/4.1.0/clients/src/main/java/org/apache/kafka/clients/producer/internals/RecordAccumulator.java)
- [Apache Kafka — Producer internals: Sender](https://github.com/apache/kafka/blob/4.1.0/clients/src/main/java/org/apache/kafka/clients/producer/internals/Sender.java)

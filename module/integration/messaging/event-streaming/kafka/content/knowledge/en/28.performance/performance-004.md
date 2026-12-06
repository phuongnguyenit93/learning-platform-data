# Optimizing Producer Batching, Compression, and Connection Count

Kafka write performance depends heavily on how producers group records into batches, compress batches, and reuse connections to brokers. Sending individual records in small uncompressed batches and creating a new producer per request can generate excessive network requests, increase CPU/socket overhead, and reduce throughput. Conversely, overly large batches, excessive `linger.ms`, or heavy compression can raise latency, memory pressure, and wait times.

The optimization goal is finding a balance among throughput, latency, CPU, network, and broker resources. Tuning must be measured against real payloads, partitions, key distributions, and durability requirements; no single producer configuration fits every workload.

## 1. Path of a Record Through KafkaProducer

When an application calls `producer.send(record)`, the Kafka producer does not immediately transmit each record as a separate request. The record is serialized, assigned a partition, and placed into that partition's buffer. The producer accumulates records into batches and sends them to the broker holding the partition leader.

```mermaid
flowchart TD
    A[Application calls send] --> B[Key/value serialization]
    B --> C[Partition selection]
    C --> D[RecordAccumulator per partition]
    D --> E{Batch full or linger expired?}
    E -->|No| D
    E -->|Yes| F[Sender / network thread]
    F --> G[Produce request to broker]
    G --> H[Broker partition leader]
    H --> I[Replication / acknowledgement]
    I --> J[Callback or Future completion]
```

Key steps:

1. Serializer converts key/value into bytes.
2. Partitioner selects the target topic-partition.
3. `RecordAccumulator` holds records in buffers and batches them per partition.
4. Sender thread picks ready batches and sends produce requests.
5. Broker leader processes records and replicates according to configuration.
6. Upon completion, the producer completes the callback/Future.

Crucially, batching happens per partition. A producer writing to many partitions maintains multiple accumulating batches independently. If each partition receives only sparse records, batches may remain underfilled even when total application traffic is fairly high.

## 2. Why Batching Improves Throughput

Every network request incurs fixed overhead: framing, syscalls, network round trips, request queuing, protocol handling, and callbacks. Sending 1,000 records in 1,000 requests usually incurs far more overhead than sending them in a few large batches.

Batching helps:

- Reduce produce request count for the same record volume.
- Reduce request and response handling cycles on brokers.
- Utilize network packets and compression more effectively.
- Increase records per request.
- Lower request-level serialization/protocol overhead.

Larger batches do not automatically mean faster record processing. The producer must wait for enough data or for linger expiration; the broker also has to process and replicate larger batches according to configuration. If low latency is the primary goal, smaller batches and lower linger may fit better despite lower peak throughput.

### Batching Per Partition

For example, a producer writing to an 8-partition topic:

```text
Producer
  ├── partition 0 accumulator -> batch A
  ├── partition 1 accumulator -> batch B
  ├── partition 2 accumulator -> batch C
  ├── partition 3 accumulator -> batch D
  ├── partition 4 accumulator -> batch E
  ├── partition 5 accumulator -> batch F
  ├── partition 6 accumulator -> batch G
  └── partition 7 accumulator -> batch H
```

If total throughput is 8,000 records/second distributed evenly across 8 partitions, each partition receives roughly 1,000 records/second. With small payloads and very low `linger.ms`, per-partition batches may contain only a few records. Increasing partition count without increasing throughput can actually shrink batches because data is spread across more accumulators.

This is one reason not to add partitions solely to "boost producer performance" without first measuring throughput, key skew, and batch fullness.

## 3. `batch.size`: Target Batch Size

`batch.size` is the target batch size in bytes per partition. Once a batch is full or cannot fit the next record, the producer can send that batch. A common default is 16 KiB across many Kafka client versions, though you should verify the exact version in use.

Example:

```properties
batch.size=65536
```

This sets a 64 KiB target batch per partition. With 1 KiB average records, a full batch can hold dozens of records, depending on record, header, and format overhead. With 20 KiB average records, a batch holds only a few records.

### When to Increase `batch.size`

Try increasing batch size when:

- `batch-size-avg` is significantly below the configured batch size.
- `records-per-request-avg` is low.
- Producer throughput is high but requests/second are excessive.
- Broker/request-handler CPU is consumed by request overhead.
- Payloads are relatively small and can pack into larger batches.

Increasing batch size may not help if `linger.ms` is too low, per-partition traffic is too sparse, the producer sends only a handful of records, or buffer memory is already the bottleneck.

### When Not to Increase

- The application requires very low latency.
- Payloads are already large so few records can share a batch.
- Many partitions have low per-partition traffic.
- Many concurrent batches raise producer memory usage.
- Brokers/network are already congested and larger batches just make requests/queues heavier.

`batch.size` is not the sole message size limit. Records/batches are also constrained by producer `max.request.size`, broker `message.max.bytes`, and topic `max.message.bytes`. Verify the full chain of limits when sending large records.

Nor is `batch.size` a hard limit causing larger individual records to be split or rejected automatically. The producer does not attempt to pack records larger than the target batch size with other records; the record still must satisfy producer/broker/topic request and message size limits.

## 4. `linger.ms`: Waiting for More Records to Batch

`linger.ms` specifies how long the producer may wait for additional records before sending an unfilled batch. The producer does not necessarily wait the full duration if the batch fills up or another send condition triggers.

Example:

```properties
linger.ms=5
```

The producer can wait up to roughly 5 ms to accumulate more records into a batch. If the batch fills earlier, it can be sent sooner. If no new records arrive, the batch is sent when linger expires.

### Impact of Linger

| Change | Typical Effect |
|---|---|
| Increase `linger.ms` | Batches fill more fully, request rate drops, compression often improves; enqueue-to-send latency rises |
| Decrease `linger.ms` | Records are sent earlier, lower latency; batches may be smaller and request rate higher |
| `linger.ms=0` | Does not actively wait to batch more records; batching can still occur under continuous arrivals or full batches |

Do not interpret `linger.ms=5` to mean every record is always delayed by exactly 5 ms. If a batch fills immediately, the producer can send early. If no new records arrive, an unfilled batch waits near the linger value.

### Choosing Linger by SLA

- Interactive APIs requiring low p99 latency: start with low linger and measure end-to-end.
- High-throughput event streaming tolerating a few extra ms: gradually test 2–10 ms and measure.
- Large batch ingestion: higher linger can be used when latency is not a primary constraint.

The default `linger.ms` has changed across Kafka client generations; newer clients changed the default compared to older releases. Configure it explicitly in production rather than relying on unverified defaults.

## 5. `buffer.memory`: Total Producer Buffer Pool

`buffer.memory` is the amount of memory the producer allocates for records waiting to be sent. It is shared across batches/partitions and recycled once batches complete.

Example:

```properties
buffer.memory=67108864
```

This equals 64 MiB. If the application sends faster than brokers accept, the buffer gradually fills. When no buffer remains for new records, `send()` can block up to `max.block.ms` waiting for buffer space or metadata.

Signs of buffer pressure:

- `bufferpool-wait-time` rises.
- `bufferpool-wait-ratio` rises.
- `waiting-threads` stays above 0.
- `send()` blocks for long periods or throws `TimeoutException` waiting for metadata/buffer.
- Heap/direct memory and queued batches rise.

Increasing `buffer.memory` can absorb short bursts, but it cannot fix a broker continuously accepting less than the producer's rate. If backlogs grow unbounded, a larger buffer merely delays failure and increases memory footprint.

### Distinguishing `buffer.memory` and `batch.size`

`batch.size` is the target size per batch/partition; `buffer.memory` is the producer's total buffer budget. For example, a 64 KiB batch and 64 MiB buffer does not mean only one batch or exactly 1,024 batches; overhead, partition count, in-flight batches, and buffer management affect the actual count.

## 6. Request Limits and Send Timeouts

Several related settings must be evaluated together:

| Config | Role | When to Pay Attention |
|---|---|---|
| `max.request.size` | Limits producer request size | Large records/batches or payloads with headers |
| `request.timeout.ms` | Wait time for broker response | High network/broker latency |
| `delivery.timeout.ms` | Max duration from `send()` until success/failure, including batching delay and retries | Prolonged retries or unresponsive brokers |
| `max.block.ms` | Limits how long APIs like `send()` block waiting for metadata or buffer allocation | Exhausted buffer or metadata unavailable |
| `retries` | Retry count in certain versions/configs; typically coordinated with delivery timeout now | Transient errors and ordering |

`delivery.timeout.ms` should be greater than or equal to `request.timeout.ms + linger.ms`. If configured smaller than this sum, the producer may reject the configuration or behave unexpectedly depending on client version.

`max.block.ms` is not how long the producer waits for the broker to acknowledge a sent record. It primarily bounds caller blocking time waiting for metadata/buffer inside `send()` and related APIs. Once `send()` returns a `Future`, delivery duration is governed by delivery timeout and retry/network behavior.

Producer `max.request.size` must be compatible with broker `message.max.bytes` and topic `max.message.bytes`. Compression can reduce wire size, but do not assume it permits sending records exceeding all uncompressed or broker limits.

## 7. Compression Operates at the Batch Level

The Kafka producer compresses record batches before sending. Compressing batches is more effective than compressing individual records because codecs can exploit repeating patterns across multiple records.

Common codecs:

| Codec | Characteristics | Trade-offs |
|---|---|---|
| `none` | No compression | Lower CPU, higher network/disk bytes |
| `gzip` | Typically good compression ratio | Higher CPU and compress/decompress time |
| `snappy` | Fast speed, moderate compression ratio | Ratio typically lower than gzip/zstd |
| `lz4` | High compress/decompress speed, low latency | Ratio depends on data, usually favors speed |
| `zstd` | Good compression ratio, configurable compression levels | CPU rises with compression level; benchmark per payload and hardware |

Example:

```properties
compression.type=zstd
```

Pick a codec based on the bottleneck:

- Network bandwidth is constrained: codecs with strong compression ratios can raise effective throughput.
- Producer/broker CPU is constrained: faster codecs or `none` may fit better.
- Consumer CPU is constrained: factor in decompression cost on the read side.
- Storage is constrained: compression reduces bytes stored on brokers when batches remain stored compressed.

### Larger Batches Improve Compression

A batch with many similar records typically compresses much better than many tiny batches. Thus `batch.size` and `linger.ms` indirectly influence compression ratio. Enabling zstd when each batch holds only one small record yields low benefit and unnecessary CPU overhead.

### Compression on the Broker

The producer picks the codec in the record batch. Brokers have a `compression.type` setting deciding whether to retain the producer's codec or recompress per policy. If brokers decompress and recompress, broker CPU increases. Check topic/broker configuration and avoid assuming the producer's codec is always preserved end-to-end.

## 8. Compression Ratio and Reading Metrics

The metric `compression-rate-avg` generally represents compressed size relative to uncompressed size; exact interpretation depends on metric/client version. Values below 1 typically indicate compressed batches are smaller than uncompressed data. Do not compare this metric across producers with different payloads or batch sizes without documenting conditions.

Measure compression across multiple dimensions:

- Uncompressed vs. compressed bytes.
- Per-batch compression ratio.
- Producer and broker CPU.
- Network bytes/sec.
- Disk bytes/sec and storage growth.
- Record-send rate and request rate.
- p95/p99 latency.

For instance, JSON with repeating fields like `customerId`, `eventType`, `timestamp`, and `status` often compresses well. Encrypted payloads, images, ciphertext, or random data may barely compress. Do not pick a codec solely from the compression percentage of one sample payload.

## 9. Producer Connection Count to Brokers

`KafkaProducer` maintains TCP connections to the brokers it must communicate with. Bootstrap servers are only the entry point for fetching metadata; afterward, the producer sends records directly to brokers holding leaders for target partitions.

A producer instance normally reuses connections to brokers rather than opening a new connection per record. Creating too many producer instances gives each instance its own buffer, sender thread, metadata cache, metrics, and connection lifecycle. Total sockets, threads, and memory grow with producer count.

Conceptual model:

```text
Application process
  ├── KafkaProducer A ── connections to broker 1, 2, 3
  ├── KafkaProducer B ── connections to broker 1, 2, 3
  └── KafkaProducer C ── connections to broker 1, 2, 3

Each producer maintains its own accumulator, sender/network resources, and metrics.
```

Actual connection counts depend on partition leader placement, required coordinators, metadata state, idle timeouts, retries, and client version. There is no fixed rule that "one producer always opens exactly one connection per broker," though producer count multiplied by reachable brokers is a useful initial estimate for forecasting sockets.

## 10. Reusing Producers Instead of Creating Per Request

`KafkaProducer` is thread-safe and designed to be shared across multiple application threads. For normal applications, instantiate the producer at the application lifecycle level (singleton/service-level) and reuse it.

Do not do this:

```java
// Do not create a producer per HTTP request or per record.
public void publish(OrderEvent event) {
    try (KafkaProducer<String, OrderEvent> producer =
                 new KafkaProducer<>(producerProperties)) {
        producer.send(new ProducerRecord<>("orders", event.id(), event));
    }
}
```

Every call creates new serializers, an accumulator, a sender thread, a metadata cache, metrics, and connections. Closing immediately after send can also force the caller to wait for completion, forfeiting asynchronous benefits.

Create and reuse:

```java
import java.time.Duration;
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;

public final class OrderPublisher implements AutoCloseable {
    private final KafkaProducer<String, OrderEvent> producer;

    public OrderPublisher(Properties properties) {
        this.producer = new KafkaProducer<>(properties);
    }

    public void publish(OrderEvent event) {
        ProducerRecord<String, OrderEvent> record =
                new ProducerRecord<>("orders", event.id(), event);

        producer.send(record, (metadata, exception) -> {
            if (exception != null) {
                // Log/record metrics with correlation ID; do not log sensitive payloads.
                handlePublishFailure(event.id(), exception);
            } else {
                recordPublishSuccess(
                        event.id(), metadata.partition(), metadata.offset());
            }
        });
    }

    @Override
    public void close() {
        producer.close(Duration.ofSeconds(30));
    }
}
```

This illustrative snippet requires application-defined `handlePublishFailure` and `recordPublishSuccess` methods. In production, initialize the publisher via dependency injection and close the producer on application shutdown.

In common client implementations, callbacks execute on the producer's I/O thread; keep callbacks short and avoid blocking on long database/network calls. If expensive post-processing is needed, offload it to a separate bounded executor.

### Should One Producer Serve the Entire Application?

One producer can serve multiple topics and threads if they share serializers/configuration and security identity. Separate producers may be warranted when:

- Security/principal configurations differ.
- Transactional IDs and transaction lifecycles need separation.
- Isolation/bulkheading is required between low-latency workloads and bulk ingestion.
- Codecs, batching, or durability policies differ significantly.
- One workload could cause buffer pressure affecting another.

Do not create separate producers solely because different service methods write to different topics. Topic/partition is specified on `ProducerRecord`; a producer is not bound to a single topic.

## 11. Producers Are Thread-Safe, but Transactions Have Distinct Scopes

`KafkaProducer` supports concurrent `send()` calls from multiple threads. However, a transaction is a stateful unit of work: `beginTransaction()`, sending records, `sendOffsetsToTransaction()` if applicable, then `commitTransaction()` or `abortTransaction()`.

Do not allow arbitrary threads to share one transactional producer and start/commit overlapping transactions. Transactional producers must be managed per transaction scope, typically via a framework or an appropriate producer instance/cache.

`transactional.id` also fences older producer instances when a new instance initializes with the same logical ID. Therefore, do not assign a static transactional ID to multiple independently running producers without a clear ownership strategy.

In Spring Kafka, `DefaultKafkaProducerFactory` manages producer lifecycles and caches/transactional producers according to configuration. Use `KafkaTemplate` and the transaction manager per your Spring Kafka version's documentation instead of instantiating producers inside each method.

## 12. How Partition Count Affects Batching and Connections

Every partition has its own accumulator/batch. Increasing partitions can:

- Increase parallelism and the number of leader brokers the producer must connect to.
- Increase open batches and metadata overhead.
- Split traffic into smaller batches if total throughput stays unchanged.
- Reduce compression ratio because batches hold fewer records.
- Increase broker connections if leaders spread across more brokers.

Conversely, too few partitions can turn some brokers/partitions into bottlenecks and limit parallelism. Choose partition count based on target throughput, key cardinality, ordering, consumer parallelism, and broker capacity; do not tune the producer in isolation.

### Key Skew

If a hot key accounts for most traffic, the partition holding that key can saturate while other partitions stay idle. Raising partition count does not automatically split one key across partitions because identical keys normally route to the same partition to preserve ordering. Intentional key sharding may be needed, at the cost of more complex merging and ordering.

## 13. Producer Settings Commonly Tuned Together

Example starting configuration for a relatively high-throughput workload with medium payloads that tolerates a few ms of batching delay:

```properties
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092
client.id=orders-api-producer

key.serializer=org.apache.kafka.common.serialization.StringSerializer
value.serializer=com.example.kafka.OrderEventSerializer

acks=all
enable.idempotence=true
max.in.flight.requests.per.connection=5

batch.size=65536
linger.ms=5
compression.type=zstd
buffer.memory=67108864

request.timeout.ms=30000
delivery.timeout.ms=120000
max.block.ms=60000
max.request.size=1048576
```

This is a starting point for benchmarking, not a universal optimal config. `OrderEventSerializer` is an application-provided serializer. Confirm broker/topic message sizes, replication, `min.insync.replicas`, network, and CPU before applying.

### Why Keep `acks=all` and Idempotence?

Batch/compression tuning should not lower durability just to boost records/second without evaluating risk. `acks=all` combined with `min.insync.replicas` enforces replication requirements; idempotence handles retries while limiting duplicates caused by producer retries within Kafka's guarantees.

`max.in.flight.requests.per.connection` is the number of requests allowed to await responses on a single connection. It is not the TCP connection count. With idempotence enabled, Kafka caps the maximum supported value to preserve ordering; 5 is commonly used with modern producers.

## 14. Spring Boot Configuration Example

Spring Boot maps certain producer properties to typed attributes while passing raw Kafka client properties via `spring.kafka.producer.properties`.

```yaml
spring:
  kafka:
    bootstrap-servers: kafka-1:9092,kafka-2:9092,kafka-3:9092
    producer:
      acks: all
      batch-size: 65536
      buffer-memory: 67108864
      compression-type: zstd
      properties:
        linger.ms: "5"
        enable.idempotence: "true"
        max.in.flight.requests.per.connection: "5"
        request.timeout.ms: "30000"
        delivery.timeout.ms: "120000"
        max.block.ms: "60000"
```

`batch-size`, `buffer-memory`, `compression-type`, and `acks` are mapped Spring Boot properties. Keys like `linger.ms` are Kafka client properties passed via the `properties` map; quote values as strings in YAML to prevent unintended type binding. Property names and availability may change between Spring Boot releases.

In a Spring application, inject a container-managed `KafkaTemplate`. Do not instantiate a new `KafkaProducer` on every controller/service call. When using transactions, configure a unique `transaction-id-prefix` per instance/deployment strategy and let Spring Kafka manage transaction lifecycles.

## 15. How `flush()` and `close()` Affect Batching

`flush()` forces the producer to transmit buffered records and blocks until prior requests complete. Calling `flush()` after every record destroys batching opportunities:

```java
producer.send(record);
producer.flush(); // Avoid calling after every record in high-throughput paths.
```

Instead, send asynchronously and flush only at explicit boundaries, such as controlled shutdown or before a specific synchronous barrier. `close(Duration)` closes the producer and waits for completion up to the supplied duration; on timeout, incomplete records may fail.

With Spring Kafka, let the container manage the lifecycle of the producer factory/template. Do not arbitrarily call flush on a shared producer after each `KafkaTemplate.send()`.

## 16. Producer Metrics to Monitor

Common producer metrics (names/formats may vary by Kafka client and exporter):

| Metric | Meaning | Signs to Watch |
|---|---|---|
| `record-send-rate` | Records sent per second | Actual throughput |
| `record-error-rate` | Record error rate | Retries, timeouts, authorization, or serialization failures |
| `request-rate` | Requests per second | Request overhead and batching efficiency |
| `records-per-request-avg` | Average records per request | Sustained low values may indicate small batches |
| `batch-size-avg` / `batch-size-max` | Batch size | Compare against `batch.size` |
| `compression-rate-avg` | Batch compression ratio | Evaluate codec/payload |
| `record-queue-time-avg` | Time records spend in accumulator before send | Effect of linger, buffer pressure, and sender throughput |
| `request-latency-avg` / `request-latency-max` | Broker request latency | Isolate network/broker latency |
| `bufferpool-wait-time` | Time waiting for buffer pool | Signs of buffer exhaustion or slow sending |
| `bufferpool-wait-ratio` | Ratio of time waiting for buffer | Sustained buffer pressure |
| `waiting-threads` | Threads waiting for buffer | Callers may be blocking |
| `connection-count` | Open broker connections | Detect abnormal producer instances/connections |
| `connection-creation-rate` | Rate of connection creation | Connection churn, reconnects, or broker instability |

Do not tune from a single metric. For instance, low `batch-size-avg` may result from low throughput or many partitions, not necessarily too small a `batch.size`. High `request-latency-avg` may stem from brokers/network, which cannot be fixed by increasing linger.

## 17. Diagnosing Common Symptoms

| Symptom | Possible Cause | Experiment to Try |
|---|---|---|
| Low `records-per-request-avg`, high request rate | Small batches, low linger, or scattered traffic | Increase linger/batch cautiously; inspect per-partition distribution |
| Low batch size and low producer throughput | Insufficient records to fill batches | Do not increase batch size; check upstream rate and latency SLA |
| Batch size near limit but high buffer wait | Many concurrent batches, brokers/network falling behind | Check broker throughput; size buffers only for short bursts |
| Compression ratio near 1 | Incompressible payload or small batches | Test other codecs and larger batches with real data |
| High producer CPU during compression | Heavy codec/compression level | Compare lz4/snappy/zstd or lower compression level if supported |
| High outbound network | No compression or poor compression ratio | Benchmark codecs; inspect batch fullness and payloads |
| High connection count | Creating many producers or connection churn | Reuse producers, check idle/reconnects, and lifecycle |
| `send()` blocks for long | Buffer exhausted or metadata unavailable | Check buffer wait, broker health, metadata, and `max.block.ms` |
| High p99 latency after raising linger | Batches waiting longer or slow downstream brokers | Lower linger, inspect queue time and request latency |
| One hot partition, others idle | Key skew or partitioner | Inspect key distribution and sharding design |

## 18. Process for Benchmarking Batching and Compression

A meaningful benchmark keeps conditions constant across runs:

1. Select representative payloads: JSON, Avro/Protobuf, small/large events, with/without headers.
2. Choose production-like key distribution: uniform, skewed, or null keys.
3. Use identical topic partition count, replication factor, and broker hardware.
4. Keep `acks`, idempotence, TLS/SASL, and consumer isolation unchanged.
5. Warm up producers and brokers before capturing measurements.
6. Run long enough to remove startup, cache, and short burst artifacts.
7. Measure records/sec, MiB/sec, p50/p95/p99 latency, requests/sec, batch size, compression ratio, CPU, network, and disk.
8. Change one config group at a time to identify cause.
9. Repeat multiple times and compare stable results rather than picking a single best run.

Starting test matrix:

| Run | `batch.size` | `linger.ms` | Compression | Goal |
|---|---:|---:|---|---|
| A | 16 KiB | 0 | none | Near-default baseline |
| B | 64 KiB | 5 | none | Effect of batching |
| C | 64 KiB | 5 | lz4 | Speed-oriented compression |
| D | 64 KiB | 5 | zstd | Balanced compression |
| E | 128 KiB | 10 | zstd | Test higher throughput and measure latency |

This is an example matrix only. If a workload has a 5 ms latency SLA, do not test 10 ms linger as a target setting; design the matrix around your real latency budget.

### Configuration Selection Criteria

- Meets peak throughput with reasonable headroom.
- p95/p99 latency stays within SLA.
- Producer/broker/consumer CPU does not saturate.
- Network and disk throughput retain reserve capacity.
- Buffer wait is near zero under normal conditions.
- Connection count stays stable and does not grow with request count.
- Durability or ordering requirements are not weakened for throughput without approval.

## 19. Tuning Producer Count and Connections

Practical workflow:

1. Measure the number of producer instances per process and across the application cluster.
2. Verify whether producers are created per request/message or reused.
3. Observe `connection-count`, `connection-creation-rate`, thread count, and memory.
4. Check leader distribution: whether producers must connect to all brokers or only a subset.
5. Consolidate producers sharing identical security/configuration where possible.
6. Separate producers only when transaction isolation, bulkheading, or distinct policies are required.
7. Close producers cleanly on lifecycle end and avoid continuous reconnects.

A process running 20 producer instances against a 6-broker cluster can open significantly more connections than one shared producer. Creating and closing a producer on every HTTP request can spike connection creation/close rates even if concurrent connections are moderate.

### Connection Idle Timeout

`connections.max.idle.ms` controls how long an idle connection remains open before the producer closes it. It does not cap total connections or producer lifetime. Setting it too low can cause constant connection teardown/setup; setting it too high keeps idle sockets open longer. Usually keep the appropriate default and adjust only when metrics prove connection churn or socket limits are an issue.

Settings like `reconnect.backoff.ms`, `reconnect.backoff.max.ms`, and `socket.connection.setup.timeout.ms` govern retries/connecting when brokers are unavailable. They do not substitute for producer reuse or connection pool sizing.

## 20. Producer Connections Are Not In-Flight Requests

A single TCP connection can carry multiple requests awaiting responses. `max.in.flight.requests.per.connection` controls unresolved requests per connection; it does not control socket count.

| Concept | Controls |
|---|---|
| Number of `KafkaProducer` instances | Number of accumulators, sender resources, metadata caches, and connection lifecycles |
| `connection-count` | Number of open connections to brokers |
| `max.in.flight.requests.per.connection` | Number of requests awaiting responses per connection |
| `batch.size` | Target batch size per partition |
| `linger.ms` | Wait time to accumulate additional records before sending an unfilled batch |
| `buffer.memory` | Total producer buffer budget |

Increasing `max.in.flight.requests.per.connection` can boost throughput when brokers handle concurrent requests well, but check retries/ordering and idempotence. Do not increase it to fix high connection counts.

## 21. Notes on Retries and Ordering

Producers can retry transient requests on network or broker errors. If ordering during retries is needed, enable idempotence and keep compatible settings. Modern producers usually enable idempotence by default, though configuring it explicitly is good practice when durability/duplicate behavior is required.

```properties
enable.idempotence=true
acks=all
max.in.flight.requests.per.connection=5
```

With idempotence enabled, the Kafka producer supports multiple in-flight requests within client-allowed limits while preserving per-partition record order during retries per idempotent semantics. With idempotence disabled, retrying with multiple in-flight requests can let a later batch succeed before a retried earlier batch, altering order.

Idempotence prevents duplicates from producer retries within supported session/producer protocol boundaries; it does not make downstream side effects exactly-once and does not remove duplicates if the application submits the same event twice.

## 22. Common Configuration Errors

| Error | Cause | Fix |
|---|---|---|
| `RecordTooLargeException` | Record/request exceeds `max.request.size` or broker/topic message limit | Check payload, serializers, compression, and broker/topic limits; avoid blindly raising limits |
| `TimeoutException` on send | Waiting for buffer/metadata exceeded `max.block.ms` | Check brokers, metadata, buffer wait, and throughput |
| Delivery timeout | Record not acknowledged before `delivery.timeout.ms` | Check request latency, retries, broker health, and timeout relationships |
| Compression codec error | Client/broker does not support codec or missing dependency | Verify Kafka client version and codec support |
| Underfilled batches | Low per-partition traffic or low linger | Measure batch metrics; tune linger/batch per SLA |
| Sharp memory growth | Many producer instances, many partitions, or oversized buffers | Reuse producers, reduce instances, and size buffers |
| Steadily rising broker connections | Producers constantly created/closed or reconnecting | Use singleton lifecycle, check network and idle timeouts |
| Ordering changed after retry | Idempotence disabled or incompatible in-flight/retry configs | Enable idempotence and use compatible settings |
| Spring app creates multiple producers | Improper factory/template lifecycle or unnecessary producer-per-thread setup | Use singleton bean and check producer factory cache/lifecycle |

## 23. Production Checklist

**Batching:**

- Choose `batch.size` based on payload and per-partition traffic.
- Choose `linger.ms` based on latency budget.
- Monitor batch size, records per request, and request rate.
- Evaluate partition count and key skew since batching happens per partition.
- Never call `flush()` after every record.

**Compression:**

- Benchmark `none`, `lz4`, `snappy`, `gzip`, and `zstd` with real payloads.
- Monitor compression ratio and CPU across producer/broker/consumer.
- Check broker/topic compression policies.
- Do not expect encrypted or random data to compress well.

**Buffers and timeouts:**

- Size `buffer.memory` for short bursts, not to mask sustained backlogs.
- Ensure `delivery.timeout.ms` is compatible with `request.timeout.ms + linger.ms`.
- Distinguish `max.block.ms` from delivery timeout.
- Check `max.request.size`, broker `message.max.bytes`, and topic `max.message.bytes`.

**Producer lifecycle and connections:**

- Reuse thread-safe `KafkaProducer` or Spring-managed `KafkaTemplate`.
- Do not create producers per HTTP request or per record.
- Separate producers only when security, transaction, or isolation differences require it.
- Monitor connection count/creation rate and close producers on shutdown.
- Do not confuse `max.in.flight.requests.per.connection` with TCP connection count.

**Reliability and benchmarking:**

- Keep `acks`, idempotence, and replication aligned with durability requirements.
- Verify ordering/retry semantics when changing in-flight configs.
- Benchmark with production-like payloads, key distributions, partition counts, and replication.
- Measure throughput, p95/p99 latency, CPU, network, disk, and buffer wait.
- Change one config group at a time, recording baselines and rollback values.

## 24. Key Takeaways

The Kafka producer groups records into per-partition batches before sending. `batch.size` is the target batch size; `linger.ms` provides extra time to collect records; `buffer.memory` is the total buffer budget. Raising batch size and linger usually improves throughput and request efficiency, though it can increase latency and memory. Compression runs per batch; `lz4` generally favors speed, `gzip` favors compression ratio, and `zstd` balances depending on level and CPU. Always benchmark with real payloads.

`KafkaProducer` is thread-safe and should be reused across the application lifecycle. Each producer maintains its own buffer, sender resources, metadata cache, and connections; creating producers per request inflates sockets/threads/memory and connection churn. One producer can write to multiple topics/partitions; separate instances only when security, transaction, or isolation requirements differ. `max.in.flight.requests.per.connection` bounds unresolved requests per connection, not socket count.

Tuning requires watching throughput, p95/p99 latency, batch fullness, compression ratio, buffer wait, connection count, CPU, network, and disk together. Preserve required durability, idempotence, and ordering rather than sacrificing them solely for higher records/second.

## References

- [Apache Kafka – Producer Configs](https://kafka.apache.org/documentation/#producerconfigs)
- [Apache Kafka – Producer API](https://kafka.apache.org/documentation/#producerapi)
- [Apache Kafka – Monitoring](https://kafka.apache.org/documentation/#monitoring)
- [Apache Kafka – Message Delivery Semantics](https://kafka.apache.org/documentation/#semantics)
- [Spring for Apache Kafka – Sending Messages](https://docs.spring.io/spring-kafka/reference/kafka/sending-messages.html)
- [Spring Boot – Kafka Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html#appendix.application-properties.integration)

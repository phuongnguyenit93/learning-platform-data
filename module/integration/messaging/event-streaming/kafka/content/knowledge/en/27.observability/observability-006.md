# Producer Metrics: Retries, Buffers, Batches, and Send Latency

## Observing the Producer from `send()` Call to Broker Acknowledgment

Kafka producers send records asynchronously. The application calls `send()`, the producer serializes the record, selects a partition, fetches metadata, allocates buffer space, accumulates records into a batch, sends the request to a broker, and waits for acknowledgment according to the `acks` configuration. On transient errors, the producer may retry before the callback completes.

A single latency number is not enough to evaluate a producer. Distinguish:

- **Send-call time:** synchronous execution duration of the `send()` call, including waiting for metadata or buffer space when needed.
- **Record queue time:** time a batch sits in the buffer waiting to be sent.
- **Request latency:** time a Produce request waits for a broker response.
- **Application send latency:** time from when the application begins sending until the final success/failure callback; this can include buffer wait, batching, request time, and retries.

By monitoring these layers properly, you can tell whether a producer is slow because the application is pushing data too fast, batches are underfilled, brokers/networks are responding slowly, or retries are rising.

## 1. Record Send Lifecycle and Where Latency Originates

### 1.1 Asynchronous Send Flow

```mermaid
flowchart TD
    A[Application calls send] --> B[Serialize key/value]
    B --> C[Resolve metadata and partition]
    C --> D[Allocate producer buffer]
    D --> E[Accumulate per-partition batch]
    E --> F{Batch full or linger expired?}
    F -->|No| E
    F -->|Yes| G[Send Produce request]
    G --> H{Broker response}
    H -->|Transient error| I[Retry within delivery deadline]
    I --> G
    H -->|Success or terminal error| J[Invoke callback]
```

`send()` usually returns quickly after the record is accepted into the producer buffer. However, it can block when metadata is needed or buffer memory is full; this blocking time is bounded by `max.block.ms`. Serialization and custom partitioners run on the caller's thread, so their errors can surface synchronously before any callback is registered.

The producer groups records by partition. When a batch reaches `batch.size` or `linger.ms` expires, the sender thread can dispatch the request. A single Produce request may contain batches for multiple partitions on the target broker. The broker responds per `acks`; on retryable errors, the record stays in the send lifecycle until it succeeds or hits the delivery deadline.

### 1.2 Four Latency Layers to Distinguish

| Time Layer | Meaning | Metric / Measurement |
|---|---|---|
| `send()` call | Time the application blocks before receiving the `Future` | Measure around the `send()` call |
| Waiting in producer | Time a batch waits in the buffer to be sent | `record-queue-time-avg/max` |
| Request to broker | Time waiting for the Produce response | `request-latency-avg/max` |
| Application end-to-end | From send start to final callback | Measure with application timestamps |

Do not mechanically add these metrics together to derive end-to-end latency. They have different sampling windows and measurement scopes; use them to locate which layer is slow.

## 2. Key Producer Metric Suite

Kafka Java producers expose metrics through Kafka Metrics and JMX; they can be accessed via `KafkaProducer.metrics()` or a custom `MetricsReporter`. Metric names below are producer metric names from Kafka 4.2. When exported via Prometheus/JMX exporter, series names may be normalized per exporter configuration.

### 2.1 Retries and Send Errors

| Metric | Scope | Meaning |
|---|---|---|
| `record-retry-rate` | Producer/topic | Average retried record sends per second |
| `record-retry-total` | Producer/topic | Total retried record sends |
| `record-error-rate` | Producer/topic | Average record sends ending in error per second |
| `record-error-total` | Producer/topic | Total record sends ending in error |
| `record-send-rate` | Producer/topic | Average records sent per second |
| `record-send-total` | Producer/topic | Total records sent |

Retries and errors are different signals. Rising retries with errors still at 0 can mean the producer is recovering from transient faults. Rising errors mean some records ultimately failed to send or failed prior to sending.

Track retries by `client-id` and `topic`. A producer sending to multiple topics might fail only on one topic/partition or one leader broker; aggregate metrics can mask localized issues.

### 2.2 Buffers and Memory Pressure

| Metric | Meaning |
|---|---|
| `buffer-total-bytes` | Total buffer capacity available to the producer |
| `buffer-available-bytes` | Buffer capacity currently unused or on the free list |
| `buffer-exhausted-rate` | Average sends rejected due to exhausted buffer per second |
| `buffer-exhausted-total` | Total sends rejected due to exhausted buffer |
| `waiting-threads` | Number of application threads blocked waiting for buffer memory |
| `bufferpool-wait-ratio` | Fraction of time appenders spend waiting for buffer allocation |
| `bufferpool-wait-time` | Time appenders spend waiting for buffer allocation per client metric |

`buffer.memory` is the buffer budget for records waiting to be sent, not a hard limit on the producer's entire heap. Compression, in-flight requests, and internal structures consume additional memory. The default in Kafka 4.2 is 32 MiB.

When the producer pushes records faster than brokers can receive them, available buffer drops. If the buffer runs out, threads calling `send()` may block up to `max.block.ms`; afterward, the producer throws an exception if buffer space still cannot be allocated.

### 2.3 Batches and Compression

| Metric | Meaning |
|---|---|
| `batch-size-avg` | Average batch size sent per partition per request |
| `batch-size-max` | Maximum batch size |
| `records-per-request-avg` | Average number of records per request |
| `batch-split-rate/total` | Average batches split per second / total splits |
| `compression-rate-avg` | Ratio of compressed batch size to uncompressed size |
| `record-size-avg/max` | Average/maximum record size |

Low `batch-size-avg` can stem from low traffic, many partitions with few records each, small `linger.ms`, or uneven traffic distribution. Do not conclude `batch.size` is too small from this metric alone.

`compression-rate-avg` is the compressed/uncompressed ratio; lower values generally indicate better compression efficiency. Compression applies per record batch, so fuller batches typically improve compression efficiency. Changing compression types involves trade-offs across CPU, throughput, network, and latency.

### 2.4 Request and Send Latency

| Metric | Meaning |
|---|---|
| `record-queue-time-avg/max` | Time batches wait in the producer send buffer |
| `request-latency-avg/max` | Time requests wait for responses |
| `requests-in-flight` | Number of requests currently awaiting responses |
| `request-rate/total` | Request rate / total requests |
| `request-size-avg/max` | Average/maximum request size |
| `produce-throttle-time-avg/max` | Time requests are throttled by brokers |
| `outgoing-byte-rate` | Outgoing byte rate per node |

`record-queue-time` reflects how long batches wait in the client buffer, not end-to-end callback time. `request-latency` reflects the request/response round-trip, excluding the full pre-send batch wait time.

If `request-latency` increases alongside `produce-throttle-time`, inspect quotas/throttling. If request latency rises while throttling remains low, inspect network, broker request queues, leader load, and replication acknowledgment.

## 3. Retries: Measuring Producer Self-Recovery

### 3.1 What Is a Retry?

Producers retry on recoverable transient errors, such as leadership changes mid-send, network timeouts, or temporary broker inability to process requests. Retries resend the affected records/batches. Non-retryable errors are returned directly to the application.

In Kafka 4.2, `retries` defaults to a very large value (`2147483647`). Documentation generally recommends keeping this default and controlling total wait time with `delivery.timeout.ms`, rather than setting a small manual retry count.

Rising `record-retry-rate` is not necessarily a critical fault if the producer still finishes sending within SLA. However, if retries rise together with `record-queue-time`, `request-latency`, buffer pressure, or callback latency, investigation is warranted.

### 3.2 Distinguishing Timeouts

| Configuration | What It Controls |
|---|---|
| `max.block.ms` | How long `send()` can block waiting for metadata or buffer memory |
| `request.timeout.ms` | How long to wait for a single request response |
| `delivery.timeout.ms` | Upper bound on total time a record is held before reporting success/failure, including queuing, ACK wait, and retries |
| `linger.ms` | Maximum time to wait for additional records to fill a batch before sending if not yet full |

`delivery.timeout.ms` must be greater than or equal to `request.timeout.ms + linger.ms`. The producer may fail earlier if it encounters a non-retryable error, exhausts retries, or a batch hits its own deadline.

Example configuration:

```properties
request.timeout.ms=30000
linger.ms=10
delivery.timeout.ms=120000
```

In this example, a 120-second delivery deadline gives ample headroom over request timeout plus linger. Production values should reflect SLA, network, brokers, and desired recovery time.

### 3.3 Retries and Idempotence

With `enable.idempotence=true`, the producer uses a producer ID and sequence numbers so the broker deduplicates records caused by retries within the same producer session. Idempotence is enabled by default in modern Kafka unless conflicting configurations are set.

Compatibility requirements include:

- `acks=all`.
- `retries` greater than 0.
- `max.in.flight.requests.per.connection` no greater than 5.

Idempotence protects retries at the Kafka producer protocol level; it does not make external database/API side effects exactly-once. If a callback returns an indeterminate error and the application re-submits the same business operation via a new `send()`, you need an event ID or idempotency key at the business layer.

When idempotence is disabled, retries are enabled, and `max.in.flight.requests.per.connection` is greater than 1, a later batch can be written before an earlier batch if the first batch retries. This can reorder records within a partition. If ordering matters, keep idempotence enabled with compatible settings.

### 3.4 Avoid Creating an Application-Level Retry Storm

Do not wrap every callback failure in an immediate, unbounded retry loop. The producer already performs internal retries; an outer retry loop can:

- Send duplicate business operations when the previous outcome is uncertain.
- Pile more load onto an already overloaded broker.
- Hold buffers and threads longer.
- Break ordering across records sharing a key.

If the application must retry after `delivery.timeout.ms` expires, use jittered backoff, bounded attempts, a stable event ID, and business-appropriate dead-lettering/reconciliation.

## 4. Buffers: Detecting Producer Backpressure

### 4.1 Why Do Buffers Fill Up?

The producer holds records in memory until batches are sent and buffer space is freed. If the ingestion rate exceeds the broker's receive/acknowledgment rate for a sustained period, queued records accumulate.

Common causes:

- Slow or disconnected brokers/network.
- Broker quota throttling.
- Overloaded partition leader or slow ISR acknowledgments.
- CPU-heavy compression or serialization.
- Application generating more records than the cluster's sustainable throughput.
- `buffer.memory` sized too small for legitimate bursts and wait times.

### 4.2 Identifying Buffer Pressure

```mermaid
flowchart TD
    A[buffer-available-bytes drops] --> B{waiting-threads or bufferpool-wait-ratio rising?}
    B -->|Yes| C[Producer waiting for buffer allocation]
    B -->|No| D[Keep observing; buffer may simply be in normal use]
    C --> E{request latency or throttle rising?}
    E -->|Yes| F[Investigate broker, network, quota, ISR]
    E -->|No| G[Check bursts, batching, CPU, serializer, and partition distribution]
    F --> H[Apply controlled ingress reduction or scale processing capacity]
    G --> H
```

Do not alert solely because `buffer-available-bytes` dips briefly. Normal high traffic naturally utilizes buffers. The concerning signal is persistently low available bytes paired with rising waiting threads, bufferpool wait, or buffer exhaustion.

### 4.3 Distinguishing `max.block.ms` and `delivery.timeout.ms`

`max.block.ms` can cause `send()` to throw an exception before a record enters the producer buffer if metadata or buffer memory cannot be acquired in time. `delivery.timeout.ms` bounds send time after `send()` returns, covering batch wait, requests, and retries.

If you only increase `delivery.timeout.ms` while buffers are exhausted, threads calling `send()` can still be blocked by `max.block.ms`. Monitor both and measure send-call time.

### 4.4 Mitigation Approaches

- Check broker throttling, request latency, broker request queues, and Produce errors.
- Check whether the producer sends to too many partitions or hits a hot partition.
- Optimize batching/compression to boost throughput if CPU and latency allow.
- Throttle input rates or use a bounded queue at the application layer.
- Increase `buffer.memory` only when sufficient heap/container memory exists and bursts are legitimate.
- Bound caller blocking times and handle exceptions explicitly.

Increasing buffer memory only extends burst absorption; it does not increase the cluster's sustainable throughput.

## 5. Batching and Linger: Balancing Throughput and Latency

### 5.1 `batch.size` and `linger.ms`

`batch.size` is the default per-partition batch size limit. The producer tries to group records for the same partition into fewer requests. If a batch is not full, the producer may wait up to `linger.ms` for more records; if the batch fills up earlier, it is sent immediately.

In Kafka 4.2, `linger.ms` defaults to 5 ms; the default changed from 0 to 5 ms starting in Kafka 4.0. The reason is that batching efficiency usually improves throughput without noticeably increasing—or even reducing—overall latency under appropriate load.

### 5.2 Reading Batch Metrics

- Low `batch-size-avg` and low `records-per-request-avg`: small batches or few records per request.
- `batch-size-avg` frequently near `batch.size`: batches regularly fill up; check throughput and batch splits.
- Rising `batch-split-rate`: batches are being split along the send path; check record sizes, request sizes, and configured limits.
- `compression-rate-avg` near 1: compression yields little reduction; payloads may be incompressible or batches too small.

Do not force batches to always be full. For low-traffic or latency-sensitive paths, small batches can be the right choice. The goal is meeting latency SLA, throughput, and broker/network cost simultaneously.

### 5.3 Tuning by Workload

| Workload | Initial Configuration Direction |
|---|---|
| Small events, high throughput | Larger batches and a few ms of linger to coalesce data |
| Interactive requests, latency-sensitive | Low linger; accept smaller batches |
| Large payloads | Check `max.request.size`, topic/broker limits, and batch splits |
| Highly compressible payloads | Benchmark `lz4` or `zstd` for CPU/network balance |
| Many partitions, sparse traffic | Measure per-partition batch size; increasing linger may help coalesce records |

Change one configuration group at a time and compare under the same traffic profile. Avoid changing `batch.size`, `linger.ms`, `buffer.memory`, and compression level simultaneously, as isolating which change caused the effect becomes difficult.

## 6. Measuring Send Latency at the Application Layer

### 6.1 Why Measure Callback Latency?

`request-latency-avg` measures only request/response time. Application owners care about the time from when the service decides to send an event until the producer reports the outcome. Measuring callback latency captures batch wait and retries as well.

Example with Java `KafkaProducer`:

```java
long startedAt = System.nanoTime();

try {
    producer.send(record, (metadata, exception) -> {
        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - startedAt
        );

        sendLatencyTimer.record(elapsedMs, TimeUnit.MILLISECONDS);

        if (exception != null) {
            sendFailureCounter.increment();
            log.warn("Kafka send failed after {} ms", elapsedMs, exception);
            return;
        }

        sendSuccessCounter.increment();
        // metadata contains topic, partition and offset on success.
    });
} catch (RuntimeException exception) {
    // Serialization, metadata or buffer acquisition can fail synchronously.
    sendCallFailureCounter.increment();
    throw exception;
}
```

`sendLatencyTimer`, counters, and logger are application instrumentation examples, not Kafka APIs. Callbacks execute on the producer's I/O thread; keep callbacks short and avoid slow I/O or blocking operations inside them. Because synchronous send errors may bypass the callback, keep a `try/catch` around `send()`.

### 6.2 Measuring `send()` Call Time Separately

To tell whether callers are blocking on metadata or buffers, time around the `send()` invocation itself:

```java
long callStarted = System.nanoTime();
Future<RecordMetadata> future = producer.send(record, callback);
long sendCallMs = TimeUnit.NANOSECONDS.toMillis(
        System.nanoTime() - callStarted
);
sendCallTimer.record(sendCallMs, TimeUnit.MILLISECONDS);
```

Do not call `future.get()` immediately after `send()` on standard request paths if asynchronous throughput is the goal; doing so turns sending into a synchronous wait. Use callbacks or future pipelines to handle results.

### 6.3 Reading Metrics Directly from the Producer

`KafkaProducer` exposes `metrics()` to access live metrics:

```java
producer.metrics().forEach((metricName, metric) -> {
    String name = metricName.name();
    if (Set.of(
            "record-retry-rate",
            "record-error-rate",
            "buffer-available-bytes",
            "waiting-threads",
            "batch-size-avg",
            "record-queue-time-avg",
            "request-latency-avg"
    ).contains(name)) {
        Object value = metric.metricValue();
        // Export value with metricName.tags() and metricName.group().
    }
});
```

This snippet illustrates reading metrics; do not log all metrics on every send. In production, prefer JMX or a custom `MetricsReporter` for periodic scraping and preserve `client-id` and `topic` tags where supported.

## 7. What Should a Producer Dashboard Contain?

### 7.1 Dashboard by `client-id`

An overview dashboard should include:

1. `record-send-rate` and `record-error-rate`.
2. `record-retry-rate`.
3. `record-queue-time-avg/max`.
4. `request-latency-avg/max`.
5. `buffer-available-bytes` and `buffer-total-bytes`.
6. `waiting-threads`, `bufferpool-wait-ratio`, `buffer-exhausted-rate`.
7. `batch-size-avg`, `records-per-request-avg`, `compression-rate-avg`.
8. `requests-in-flight` and `produce-throttle-time-avg/max`.
9. Application send-call latency and callback latency p50/p95/p99.

### 7.2 Dashboard by Topic

For topic metrics, compare:

- `record-send-rate` and `record-error-rate`.
- `record-retry-rate`.
- `byte-rate`.
- `compression-rate`.

If one topic experiences rising retries/errors while others remain normal, inspect that topic's leaders/brokers, ACLs, quotas, record sizes, and configs before changing the entire producer.

### 7.3 Correlate with Broker Metrics

Producer metrics only show the client's perspective. When latency/retries increase, cross-check broker metrics:

| Broker Metric | Used to Check |
|---|---|
| `FailedProduceRequestsPerSec` | Failed Produce requests on the broker |
| `TotalProduceRequestsPerSec` | Produce request volume |
| `RequestQueueTimeMs` | Time requests wait in broker queues |
| `LocalTimeMs` | Time the broker spends processing at the leader |
| `RemoteTimeMs` | Time waiting for processing/replication on remote replicas |
| `RequestChannel.RequestQueueSize` | Request queue depth |

If client request latency rises together with broker request queue/local/remote time, the issue likely involves the broker or replication. If brokers are healthy while buffer wait climbs, check the producer app, serialization, CPU, and bursts.

## 8. Diagnosing by Metric Combinations

| Pattern | Likelihood | What to Check |
|---|---|---|
| Retries up, errors near 0 | Producer retrying and self-recovering | Leader elections, network timeouts, broker availability |
| Retries and errors both up | Records failing to finish within delivery deadline | Broker/network, `delivery.timeout.ms`, quotas, ISR |
| Available buffer down, waiting threads up | Producer experiencing backpressure | Broker drain rate, throttling, request latency, ingress rate |
| Buffer exhausted up | Producer failing to allocate buffers | `buffer.memory`, `max.block.ms`, heap, and throughput |
| Record queue time up, request latency steady | Batches sitting long in client or sender thread slow | `linger.ms`, batch fill, sender CPU, per-partition traffic |
| Request latency and throttle both up | Broker throttling the producer | Client/user quotas, broker capacity |
| Request latency up, throttle low | Network or slow broker processing | Broker queues, leader load, ISR/replication, network |
| Low batch size, low records/request | Batches not coalescing many records | Per-partition traffic, key distribution, linger |
| Good batch size but high callback latency | Waiting on ACK/retries or send-call blocked | Request latency, retries, buffer wait, app timer |
| Record errors up while broker Produce errors flat | Error occurring client-side before/after request | Serialization, metadata, buffer, callback exceptions |

Combinations are diagnostic leads. A single metric is never enough to prove root cause; compare against baselines for the same time of day and load.

## 9. Starter Configuration for Benchmarking

Example Java properties for a workload balancing reliability and throughput:

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
        "kafka-1:9092,kafka-2:9092,kafka-3:9092");
props.put(ProducerConfig.CLIENT_ID_CONFIG, "orders-producer");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());

props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.MAX_IN_FLIGHT_REQUESTS_PER_CONNECTION, 5);
props.put(ProducerConfig.REQUEST_TIMEOUT_MS_CONFIG, 30_000);
props.put(ProducerConfig.DELIVERY_TIMEOUT_MS_CONFIG, 120_000);

props.put(ProducerConfig.BATCH_SIZE_CONFIG, 32 * 1024);
props.put(ProducerConfig.LINGER_MS_CONFIG, 5);
props.put(ProducerConfig.BUFFER_MEMORY_CONFIG, 64L * 1024 * 1024);
props.put(ProducerConfig.COMPRESSION_TYPE_CONFIG, "lz4");
```

This is a starting point for benchmarking, not a universal optimum. Do not set `retries` manually if using the modern default; `delivery.timeout.ms` is a better overall deadline for bounding retries.

Ensure `delivery.timeout.ms >= request.timeout.ms + linger.ms`. Measure p99 latency, buffer pressure, batch size, and broker throughput before and after tuning. If the producer uses transactions, evaluate transaction timeouts and transaction metrics separately.

## 10. Alerting and SLOs

Do not apply a rigid threshold like "retries over 1/s is an error" to every producer. Thresholds depend on throughput, SLA, topic type, and baseline.

Alert design suggestions:

- **Send failures:** `record-error-rate` greater than 0 persistently or breaching error budget.
- **Retry anomaly:** retry/send ratio spikes above baseline, especially when callback latency rises.
- **Buffer pressure:** available buffer stays low alongside rising waiting threads or bufferpool wait.
- **Buffer exhaustion:** `buffer-exhausted-rate` non-zero continuously; treat as actionable.
- **Latency SLO:** callback latency p95/p99 breaches SLA; break down via queue time and request latency.
- **Broker throttling:** `produce-throttle-time-max` increases and impacts send latency.
- **Batch regression:** batch size or records/request drops sharply after a deploy/config change.

Alerts should include an evaluation window, sustained duration, and severity level. For instance, a short retry spike during a leader election may self-heal; sustained buffer exhaustion or send failures warrant higher-priority alerting.

## 11. Producer Operations Checklist

- Give every producer a stable, traceable `client.id`.
- Collect producer metrics via JMX or a custom `MetricsReporter`.
- Monitor retries, errors, and send rates by client and topic.
- Monitor available buffer, waiting threads, wait ratio, and exhausted rate.
- Monitor batch size, records/request, batch splits, and compression.
- Separate record queue time, request latency, send-call time, and callback latency.
- Set `delivery.timeout.ms` per SLA and maintain its relationship with request timeout/linger.
- Enable idempotence with compatible `acks`, retries, and max in-flight settings.
- Never build unbounded outer retry loops; use backoff and idempotency keys.
- Check broker/network/quotas during buffer pressure before increasing buffer memory.
- Benchmark `batch.size`, `linger.ms`, and compression against realistic traffic.
- Correlate client metrics with broker Produce request metrics.
- Base alerts on baselines and SLOs rather than one threshold for all workloads.

## Conclusion

Producer observability must combine retries, buffers, batches, and latency. `record-retry-rate` reveals self-recovery; `buffer-available-bytes`, `waiting-threads`, and `bufferpool-wait-ratio` show buffer pressure; `batch-size-avg` and `records-per-request-avg` reflect batching efficiency; `record-queue-time` and `request-latency` separate client queuing from request/response round-trips.

Also measure send-call time and callback latency at the application layer to capture actual service experience. When issues arise, correlate `client-id`/topic metrics against broker request queues, Produce failures, throttling, and replication. Tune delivery deadlines, buffers, batch sizes, and linger based on SLAs and benchmarks, then verify on dashboards before rolling changes to production.

## References

- Apache Kafka 4.2 Monitoring: https://kafka.apache.org/42/operations/monitoring/
- Apache Kafka 4.2 Producer Configs: https://kafka.apache.org/42/configuration/producer-configs/
- KafkaProducer Java API 4.2: https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html
- Producer Metrics Java API 4.2: https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/producer/Producer.html

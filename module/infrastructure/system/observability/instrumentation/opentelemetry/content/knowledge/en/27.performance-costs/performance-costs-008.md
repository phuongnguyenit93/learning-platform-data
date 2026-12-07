# Batching, Compression, Queuing, and Retry Costs

## Learning Objectives

After completing this lesson, learners can:

- Explain how batching in the Java SDK and OpenTelemetry Collector reduces overhead.
- Distinguish between the batch processor and the exporter sending queue.
- Evaluate trade-offs between batch size, latency, memory, and throughput.
- Configure gzip compression for OTLP and estimate network savings against CPU cost.
- Describe retries, exponential backoff, jitter, and retry time limits.
- Size queue capacity from telemetry rate, batch size, and backend outage duration.
- Distinguish JVM queues, Collector queues, and persistent disk queues.
- Recognize duplicates, queue overflow, dropped data, and retry amplification.
- Plan benchmarks to select appropriate settings for Java/Spring Boot applications.

## 1. Why Optimize the Export Path?

A Java/Spring Boot application can generate many spans, metric data points, and log records every second. Exporting each record individually incurs the cost of many network requests, protocol encoding, scheduling, and backend processing.

Common mechanisms to cut costs and improve durability:

- **Batching:** grouping multiple telemetry records into a single export call.
- **Compression:** compressing payloads before network transmission.
- **Queuing:** buffering batches awaiting dispatch, decoupling telemetry generation speed from backend processing speed.
- **Retries:** resending after transient failures.

These mechanisms solve different problems. Batching reduces export request count; compression reduces transmitted bytes; queues absorb rate mismatches; retries recover from temporary errors. They also consume resources and can add latency.

~~~text
Java / Spring Boot
       |
       v
SDK batch processor / metric reader
       |
       | OTLP batch
       v
Collector receiver
       |
       v
memory_limiter -> batch processor
       |
       v
Exporter sending queue
       |
       +---- retry + backoff
       |
       v
Compression -> OTLP transport
       |
       v
Telemetry backend
~~~

The diagram shows conceptual layers. Actual compression placement depends on the exporter and transport; the queue holds requests waiting for the exporter, while batching builds data batches prior to dispatch.

## 2. What Is Batching?

Batching combines multiple telemetry records into one export request. For example, instead of sending 100 spans as 100 separate requests, the SDK or Collector can send them in a smaller number of batches.

Benefits:

- Fewer requests and less protocol overhead.
- Fewer scheduling cycles and syscalls for sending data.
- More efficient network connection usage.
- Payload sizes better suited for the backend.

Costs:

- The first record must wait for subsequent records or a flush timeout.
- Memory is needed to buffer data while batching.
- Large batches increase request size and retry processing cost.
- If a request is rejected, diagnosis can be harder because many records share the same batch.

Batching is not the same as queuing. The batch processor decides which records are grouped together; the sending queue manages how created batches wait for export.

## 3. Batching in the Java SDK

For traces, the OpenTelemetry Java SDK commonly uses `BatchSpanProcessor`. The processor accepts ended spans, places them into an internal queue, and exports in batches.

Key parameters:

| Parameter | Meaning | Impact |
|---|---|---|
| `maxQueueSize` | Maximum spans waiting in queue | Increases burst absorption but uses more heap |
| `maxExportBatchSize` | Maximum spans per export call | Larger batches reduce requests but enlarge payloads |
| `scheduleDelay` | Maximum interval between scheduled flushes | Smaller reduces latency; larger can form fuller batches |
| `exportTimeout` | Time limit for one export attempt | Too short causes timeouts; too long ties up workers |

Example Java Agent configuration via environment variables:

~~~bash
OTEL_BSP_MAX_QUEUE_SIZE=4096
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=30000
~~~

Time values in the example are in milliseconds. This is an illustrative configuration; check your Java Agent/SDK version and valid bounds for each property before deploying.

When the queue is full, `BatchSpanProcessor` cannot buffer indefinitely. New spans may be dropped according to processor behavior. Therefore, raising queue size only extends how long the system tolerates a slow exporter; it does not fix a backend that persistently processes slower than span generation.

## 4. Batching Metrics and Logs in Java

Each signal has its own export mechanism:

- Traces use `SpanProcessor`, typically `BatchSpanProcessor`.
- Metrics use `MetricReader`, typically `PeriodicMetricReader` with an export interval.
- Logs use `LogRecordProcessor`, which can use `BatchLogRecordProcessor`.

Metrics are typically aggregated in the SDK before export. `PeriodicMetricReader` collects and exports metric data periodically, so `OTEL_METRIC_EXPORT_INTERVAL` should not be treated as a span queue size.

For logs, the batch processor buffers log records awaiting export and has queue, batch size, schedule delay, and export timeout limits with similar purposes. Configuration property names depend on the Java SDK/agent version.

Do not apply one identical set of parameters across all three signals without measuring. Log bodies can be many times larger than spans; metric exports follow periodic cadences with data point counts very different from span counts.

## 5. Batch Processor in the Collector

The Collector provides a `batch` processor to group telemetry after receivers and preceding processors.

Example:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Field meanings:

- `timeout`: time to wait before flushing a batch even if the threshold is not met.
- `send_batch_size`: threshold of data points/records triggering batch dispatch.
- `send_batch_max_size`: upper bound on batch size; when set, batches are split so they do not exceed this limit.

`send_batch_size` is a flush trigger threshold, not a hard maximum. If you need a hard cap on batch size, set `send_batch_max_size` and verify semantics for your Collector version.

The batch processor does not automatically keep requests below backend byte limits. A few spans or log records with very large attributes/bodies can push a batch over byte limits even with low record counts. Measure actual payload sizes and enforce appropriate limits at the source or in processors.

## 6. SDK and Collector Batching Can Stack

An application can batch before sending to the Collector, and the Collector can batch again before sending to the backend.

~~~text
Span ended in JVM
        |
        v
BatchSpanProcessor
  queue + batch 512
        |
        v
OTLP request to Collector
        |
        v
Collector receiver
        |
        v
batch processor
  groups up to configured limits
        |
        v
Exporter queue
        |
        v
Backend
~~~

Two batching tiers can reduce overhead across two separate hops, yet they also add cumulative wait time and memory.

Large batch sizes do not always have to be configured in both the SDK and Collector. If the SDK already sends large batches, the Collector may only need to aggregate further across many upstream instances or when the backend prefers larger batches. Measure each hop before raising thresholds.

## 7. Trade-Off Between Batch Size and Latency

Small batches:

- Flush faster under low traffic.
- Use less memory per batch.
- Generate more requests and higher network/backend overhead.

Large batches:

- Reduce request counts for the same telemetry volume.
- Often improve throughput when the backend processes batches efficiently.
- Can increase collection wait latency, memory usage, payload size, and retry costs.

| Condition | Configuration usually worth trying first |
|---|---|
| Low traffic, fast telemetry visibility needed | Smaller batch and short timeout |
| High traffic, backend handles batches well | Medium/large batch and moderate timeout |
| Backend enforces request size caps | Cap `send_batch_max_size` and payload bytes |
| Log records with large bodies | Size batches by actual payload, trim unneeded bodies |
| Many apps sending to one gateway | Measure aggregate throughput and batch at gateway |

No single batch size is optimal for every signal and backend. Measure p50/p95 export latency, request rate, payload bytes, CPU, and memory when tuning each parameter.

## 8. How Does Compression Reduce Transmitted Bytes?

Compression shrinks payloads before transport transmission. OTLP supports gzip compression for compatible exporters and receivers.

Example Collector OTLP exporter configuration:

~~~yaml
exporters:
  otlp/backend:
    endpoint: backend.example:4317
    compression: gzip
    timeout: 10s
~~~

For the Java exporter, you can configure:

~~~bash
OTEL_EXPORTER_OTLP_COMPRESSION=gzip
~~~

Verify variable names and scope for your exporter. Separate settings may exist for traces, metrics, or logs if the application targets different endpoints.

Compression helps when payloads contain many repeated strings such as service names, attribute keys, route templates, statuses, and structured log messages. Payloads with high-entropy values or already compressed data compress less.

## 9. Compression Has a CPU Cost

Compression is not free. CPU must compress on the sender and decompress on the receiver. For small payloads or high-speed internal networks, CPU time can exceed the network time saved.

A simple model:

\[
S = \frac{B_{compressed}}{B_{raw}}
\]

Where:

- `B_raw` is payload bytes before compression.
- `B_compressed` is bytes after compression.
- `S` is the post-compression size ratio; smaller `S` means greater byte savings.

For example, a 10 MB raw payload compressed to 3 MB:

\[
S = \frac{3}{10} = 0.3
\]

Bytes drop by roughly 70%. However, actual results depend on telemetry structure, repetition, batch size, and algorithm.

When evaluating compression, measure:

- CPU time of the Collector and application.
- Bytes transmitted over the network.
- Export latency.
- Throughput in records/second.
- Compression ratio per signal.
- Backend CPU and latency during decompression.

If CPU is already the bottleneck, enabling gzip can lower throughput even while saving bandwidth.

## 10. Why Do Batching and Compression Interact?

Compression is usually more effective when payloads contain enough repeated data. Larger batches increase opportunities to find repeated patterns within the same payload and amortize per-request fixed overhead.

However, large batches also:

- Consume more RAM while assembling.
- Wait longer under low traffic.
- Produce larger payloads that take longer to compress.
- Require resending a larger request on retry when the prior outcome is uncertain.

Therefore, batch size and compression should not be tuned independently. Test combinations of batch size/timeout and compression to find the sweet spot.

## 11. Exporter Sending Queue vs. Batch Processor

The batch processor builds batches from telemetry. The exporter sending queue holds batches or export requests waiting for workers to send to the backend.

| Component | Function | Conceptual unit |
|---|---|---|
| Batch processor | Groups multiple records into one batch | Records/data points in batch |
| Sending queue | Holds requests waiting for exporter dispatch | Queue items; exact unit depends on exporter helper/version |
| Retry | Re-sends requests after transient failures | Attempts and wait intervals |
| Persistent storage | Preserves queue across restarts | Storage capacity |

Example:

~~~yaml
exporters:
  otlp/backend:
    endpoint: backend.example:4317
    sending_queue:
      enabled: true
      num_consumers: 8
      queue_size: 4000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      multiplier: 1.5
      max_interval: 30s
      max_elapsed_time: 300s
~~~

`queue_size` in exporter helper configuration typically limits queue items/requests, not necessarily span counts or bytes. Units and queue sizer options can change across versions. Verify your exporter's schema before deriving memory capacity from `queue_size`.

A queue with multiple consumers can raise throughput when the backend and network have capacity. If the backend is rate-limiting or overloaded, adding consumers can raise concurrency and trigger more errors.

## 12. Retries and Exponential Backoff

Retries recover from transient errors like connection resets, timeouts, HTTP 502/503/504, or gRPC `UNAVAILABLE`. Do not retry configuration, authentication, or invalid-payload errors indefinitely.

Exponential backoff progressively lengthens wait times:

\[
t_n = \min(t_{max}, t_0 \times m^n)
\]

Where `t0` is the initial wait, `m` is the multiplier, and `tmax` is the maximum interval cap.

Jitter adds randomness so multiple Collector instances do not retry in lockstep. The Collector exporter helper implements backoff per its version; not every version exposes a dedicated jitter field.

Retry example:

~~~yaml
retry_on_failure:
  enabled: true
  initial_interval: 1s
  multiplier: 1.5
  max_interval: 30s
  max_elapsed_time: 300s
~~~

`max_elapsed_time` bounds total retry duration. Once the retry budget expires, the batch may be dropped and the exporter records an error. Choose this duration based on target outage tolerance and queue capacity rather than setting it to infinity just to hide errors.

## 13. Retries Can Cause Duplicates

Suppose the Collector sends a batch to the backend. The backend receives and persists the data, but the response is lost on the return path. The Collector observes a timeout and retries the batch.

The backend may ingest the batch a second time. Thus, retries do not guarantee exactly-once delivery across the full export path.

~~~text
Collector                 Backend
    |                        |
    |------ batch A -------->|
    |                        | persists A
    |<--- lost response -----X
    |                        |
    |------ retry A -------->|
    |                        | may ingest A again
~~~

When evaluating duplicates:

- Never assume a timeout means the backend did not receive the data.
- Check whether the backend deduplicates by trace/span ID or another mechanism.
- Do not use exported event counts as exact business figures when retries/duplicates can occur.
- For business data, rely on an independent source of truth and application idempotency semantics.

## 14. JVM Queues and Memory Cost

`BatchSpanProcessor` holds spans in an internal JVM queue prior to export. This queue resides in the process heap.

Rough memory estimate:

\[
M \approx Q \times \bar{s}
\]

Where:

- `Q` is the maximum spans waiting in the queue.
- `s̄` is the average in-memory size of one span.

This is only a simple estimate. Object overhead, strings, attributes, events, and internal structures can make the heap footprint larger than the OTLP payload size.

Raising `OTEL_BSP_MAX_QUEUE_SIZE` helps absorb short outages, yet increases heap usage and GC pressure. If the queue fills repeatedly, fix export speed or trim telemetry instead of endlessly enlarging the queue.

JVM queues do not survive process crashes. When a container is killed or the JVM exits abruptly, unexported spans can be lost.

## 15. Collector Queues and Persistent Storage

Collector exporter sending queues can buffer requests in RAM or use a storage extension for greater durability.

Example:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlp/backend:
    endpoint: backend.example:4317
    sending_queue:
      enabled: true
      queue_size: 4000
      storage: file_storage
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  extensions: [file_storage]
~~~

This is a skeleton example; enable the storage extension in `service`, verify read/write permissions, and attach a persistent volume. Do not place the queue on an ephemeral filesystem if data is expected to survive Pod replacement.

Persistent queues improve restart recovery at a cost:

- Disk capacity and I/O.
- Queue read/write latency.
- Volume, permission, and lifecycle management.
- Risk of disk exhaustion or corruption.
- Protecting telemetry data stored on disk.

Persistent queues also do not guarantee exactly-once delivery. If the backend received a batch before the Collector recorded the response prior to a restart, the batch may be re-sent upon recovery.

## 16. Sizing Queue Capacity for Outages

Queue capacity should be sized from the gap between receive rate and export rate.

Let:

- `Rin` be the rate of data entering the queue.
- `Rout` be the rate of data successfully exported.
- `T` be the duration the backend is slow or down.

Backlog grows roughly as:

\[
B = \max(0, R_{in} - R_{out}) \times T
\]

For example, if the Collector receives 12 MB/minute of telemetry but exports only 4 MB/minute for 15 minutes:

\[
B = (12 - 4) \times 15 = 120\ MB
\]

The queue must hold at least this estimated backlog plus headroom for bursts and payload size fluctuations.

During a complete backend outage, `Rout` is roughly 0:

\[
B \approx R_{in} \times T
\]

If the backend recovers but exports only at the incoming rate, the backlog will not shrink. To drain the queue, export throughput must exceed incoming throughput.

### 16.1. From Bytes to Queue Items

If the queue counts requests/batches, estimate average batch size:

\[
Q \approx \frac{B}{\bar{b}}
\]

Where `b̄` is the average size of one queue item. For instance, a 120 MB backlog with 300 KB average batches corresponds to roughly 400 queue items.

Do not divide by the average size of one span to compute queue items if the queue actually holds export requests containing many spans. Measure request size after batching.

## 17. Backpressure and Queue Overflow

When downstream falls behind, the queue grows. Once full, the exporter cannot accept more requests. Depending on the pipeline and components, data may be pushed back upstream, dropped, or trigger enqueue failures.

~~~text
Receive rate > send rate
          |
          v
Queue grows
          |
          +---- space remains ---> keep accumulating
          |
          v
Queue full
          |
          +---- upstream receives errors/backpressure if supported
          |
          +---- enqueue failure / dropped telemetry
~~~

Backpressure helps upstream slow down when clients and transports handle errors properly. However, if applications keep generating telemetry faster than export capacity over long periods, any finite queue will eventually fill.

Monitor queue utilization, enqueue failures, receiver refused data, and dropped telemetry. Do not look only at exporter retry counts, as the queue may already be full before retries finish.

## 18. How Compression and Queues Interact

Compression typically happens as the exporter prepares to send a request, whereas the queue may store data in an internal representation before or during export depending on implementation.

Therefore, do not assume enabling gzip shrinks in-memory queue usage proportionally. `queue_size` may count request items rather than compressed bytes. Persistent storage also uses its own serialization format.

During capacity planning:

- Measure heap usage as the queue grows.
- Measure disk usage when using persistent queues.
- Measure wire bytes with gzip enabled.
- Measure encode/compress/decompress CPU.
- Measure end-to-end latency from receipt to export.

If the primary goal is lowering RAM, wire compression may not help much. If the goal is reducing bandwidth or byte-based ingest billing, gzip can help even when queue RAM stays nearly constant.

## 19. Optimizing per Signal

Traces, metrics, and logs differ in size, cadence, and semantics.

| Signal | Typical major cost drivers | Optimization direction |
|---|---|---|
| Traces | Span count, attributes, events, and sampling | Trim redundant attributes, targeted sampling, sensible batching |
| Metrics | Cardinality, data point counts, and export interval | Limit dimensions, avoid dynamic IDs, choose suitable intervals |
| Logs | Large bodies, stack traces, volume, and low severities | Structured logging, trim bodies, policy-driven sampling/retention |

Do not apply the exact same batch size or queue capacity to all signals if their needs differ. One log record with a stack trace can dwarf many spans; periodic metric exports can produce bursts of data points.

## 20. Benchmarking and Choosing Settings

To select batching, compression, queue, and retry settings, create a production-like workload:

1. Measure a baseline before changing settings.
2. Record records/second, payload bytes, CPU, memory, and export latency.
3. Test small, medium, and large batch sizes.
4. Test different flush timeouts.
5. Compare gzip on vs. off under the same workload.
6. Simulate a slow and an unavailable backend.
7. Observe peak queue occupancy, drain rate, and dropped data.
8. Restart the Collector while a persistent queue holds a backlog.
9. Compare records sent at the source with records received at the backend.
10. Pick settings that meet latency and loss SLOs within resource limits.

Metrics to measure:

- JVM CPU and heap.
- Collector CPU, memory, and disk I/O.
- OTLP request rate and payload bytes.
- Compression ratio.
- Export successes/failures and retry counts.
- Queue size, capacity, and enqueue failures.
- p50/p95/p99 export latency.
- Dropped/refused telemetry.
- Backend ingest rate and quota responses.

Change one parameter group at a time in a controlled manner to isolate what improved or regressed. Benchmarks should cover both low traffic and bursts; batch timeouts show their latency impact most clearly at low traffic.

## 21. Combined Configuration Example

The example below illustrates a Collector gateway receiving OTLP, applying `memory_limiter` and `batch`, and using an exporter queue, retries, and gzip:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048

exporters:
  otlp/backend:
    endpoint: backend.example:4317
    compression: gzip
    timeout: 10s
    sending_queue:
      enabled: true
      num_consumers: 8
      queue_size: 4000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      multiplier: 1.5
      max_interval: 30s
      max_elapsed_time: 300s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Values are starting points for testing, not universal production defaults. Verify component schemas for your Collector distribution/version, container resources, backend payload limits, throughput, and latency requirements. If queues must survive restarts, add a storage extension and persistent volume per your design.

## 22. Common Issues

| Symptom | Possible cause | Remediation |
|---|---|---|
| Too many export requests | Batch too small or timeout too short | Increase batch size carefully and measure latency |
| Telemetry arrives late | Large batch timeout or queue backlog | Lower timeout or raise export capacity |
| CPU spikes when gzip enabled | Compression CPU exceeds bandwidth savings | Measure compression ratio; try disabling or tuning |
| Queue fills despite retries enabled | Backend slow longer than retry budget/capacity | Resize queue and fix downstream throughput |
| Heap grows during backend outage | SDK/Collector in-memory queues filling up | Cap queues, use persistent storage properly, or trim telemetry |
| Collector restart loses backlog | Queue only in RAM | Use persistent queue with a durable volume |
| Backend receives duplicates | Timeout after backend persisted request | Understand at-least-once behavior and verify deduplication |
| Adding consumers spikes 429s | Backend enforces concurrency/rate limits | Reduce consumers and respect rate limits |
| Batch exceeds backend limits | Set `send_batch_size` without max/byte cap | Set `send_batch_max_size` and check payload limits |
| `queue_size` does not match expected capacity | Confused queue items with spans or bytes | Check queue sizer and measure request sizes |
| Metrics/logs have different latency than traces | Distinct reader/processor mechanisms and export intervals | Tune per signal |
| Data missing after shutdown | SDK did not flush or grace period too short | Configure shutdown timeout and lifecycle flush |

## 23. Cost Optimization Process

When ingest costs or export resources climb:

1. Identify the signal and service generating most of the volume.
2. Measure record counts, payload bytes, and cardinality.
3. Strip attributes, events, or log fields that do not serve operational questions.
4. Review sampling and metric dimensions.
5. Measure batch sizes and timeouts in the SDK/Collector.
6. Enable gzip if bandwidth or byte-based ingest is a bottleneck and CPU has headroom.
7. Size queues for target outages and backlog rates.
8. Bound retry budgets to avoid retaining batches too long.
9. Monitor queue drain when the backend recovers.
10. Verify dropped data, duplicates, and latency after every change.

Do not use huge queues to mask a chronically under-provisioned backend. Do not use gzip to fix cardinality or excessive record volume. Optimization must begin with what generates telemetry, then tune batching and transmission.

## 24. Guidelines for Java/Spring Boot

`BatchSpanProcessor` and the corresponding metric/log processors/readers let applications batch telemetry before sending. The Collector `batch` processor can batch further across traffic from multiple upstream instances. Exporter sending queues decouple the pipeline from backend speed, while retries recover from transient failures. Gzip shrinks wire bytes at the cost of CPU.

Choose batch size and timeout from latency and throughput needs; bound queues to available resources; size capacity from incoming rate, outgoing rate, and outage duration; use backoff with jitter and a retry budget. Monitor queues, retries, enqueue failures, compression ratios, and dropped telemetry. Benchmark normal load, bursts, and backend outages before promoting settings to production.

## References

- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Batch Processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/batchprocessor)
- [OpenTelemetry Collector Exporter Helper — Queues, retries and timeouts](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/exporterhelper/README.md)
- [OpenTelemetry Protocol — OTLP Specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry Java — Configuration](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Java — Exporters](https://opentelemetry.io/docs/languages/java/exporters/)

## Conclusion

Batching cuts request counts by grouping telemetry; compression trims wire bytes while spending CPU; queues absorb rate mismatches; retries recover from temporary failures at the risk of duplicates and longer backlogs. SDK queues, the Collector batch processor, and exporter sending queues each play distinct roles and cannot replace one another. Select batch sizes, timeouts, compression, queue capacities, and retry budgets from real measurements. Monitor CPU, memory, network, queues, and dropped data under both steady state and backend outages to balance cost, latency, and reliability.

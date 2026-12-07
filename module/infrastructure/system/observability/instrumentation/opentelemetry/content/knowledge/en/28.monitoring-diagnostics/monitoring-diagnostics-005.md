# Queues, Memory Usage, and Backpressure

Telemetry does not travel directly from the application to the backend in a single step. The Java SDK or Java agent may hold spans in a batch queue; the Collector continues holding data in receivers, processors, and exporter sending queues; and the backend has its own ingestion limits. When one layer processes slower than the layer ahead of it, queues grow. If a backlog persists, memory or disk can run out, exporters begin retrying, receivers refuse data, and telemetry can be dropped.

To diagnose accurately, distinguish three phenomena: **queue backlog** is data waiting to be processed; **memory pressure** is a process approaching its resource limit; **backpressure** is a signal or behavior causing upstream to slow down, wait, or receive errors because downstream cannot keep accepting data. They can appear together, yet they are not synonymous. A growing queue does not necessarily imply active backpressure; a memory limiter refusing data does not automatically cause upstream applications to shed load if clients do not retry properly.

## 1. Tracking Queues Across the Entire Telemetry Path

In a Java/Spring Boot application, data can traverse the following layers:

```mermaid
flowchart LR
    A[Business code / instrumentation] --> B[SDK BatchSpanProcessor queue]
    B --> C[OTLP exporter]
    C --> D[Collector receiver]
    D --> E[Processors]
    E --> F[Exporter sending queue]
    F --> G[Exporter workers / network]
    G --> H[Backend ingestion]
```

Each layer has different capacity, measurement units, and overflow behavior:

| Layer | Data Held | Common Unit / Capacity | Under Overload |
|---|---|---|---|
| Java SDK `BatchSpanProcessor` | Spans awaiting export | Number of spans in queue | New spans may be dropped when queue is full |
| SDK log/metric pipeline | Log records or metric aggregation state | Depends on SDK processor/reader | May drop, aggregate, or slow down depending on implementation |
| Collector receiver | Requests/batches being decoded and passed into pipeline | Message size, concurrent requests, memory | Refuses requests, returns errors, or faces memory pressure |
| Collector processors | Batches and active state | Memory, trace/record count, CPU | Slows down, refuses, drops, or increases latency depending on processor |
| Collector exporter `sending_queue` | Requests/batches awaiting send | Number of queued requests/batches | Enqueue fails or configured overflow behavior applies |
| Backend | Requests being ingested, indexed, or persisted | Quota, concurrency, ingest rate | Returns errors, throttles, or increases ingestion lag |

The `BatchSpanProcessor` queue and the Collector queue are not a shared queue. Increasing capacity at one layer may simply shift the backlog to the next layer. Measure each layer and find the first point where processing rate falls below arrival rate.

## 2. Distinguishing Backlog, Memory Pressure, and Backpressure

| Phenomenon | Signs | Meaning |
|---|---|---|
| Queue backlog | Rising queue size, high queue utilization, rising export latency | Data is waiting because consumer/exporter cannot keep up with producer |
| Memory pressure | Rising Heap/RSS, frequent GC, memory limiter refusals, container near OOM | Process lacks headroom to keep receiving and processing data |
| Backpressure | Receiver/exporter returns errors or blocks; upstream retries/slows sends; refused counters rise | Downstream layer is signaling upstream to slow down or stop sending more data |
| Data loss | Rising dropped/refused counters, queue overflow, SDK queue drops | Some telemetry is not forwarded |
| Backend lag | Increasing time from event to ingestion | Data may still be traversing queues/retries or being throttled by backend |

A Collector can have a large queue backlog while memory stays stable if the queue resides on disk. Conversely, memory can rise even when the exporter queue is not full because the receiver is decoding large payloads or processors hold state. A full queue also does not automatically create effective backpressure: if upstream ignores errors or does not retry, data will be lost.

## 3. When Do Queues Grow?

A backlog generally grows when arrival rate exceeds processing rate:

\[
\text{Backlog growth rate} = \text{Arrival rate} - \text{Service rate}
\]

If the result stays positive over time, the queue keeps growing. If service rate exceeds arrival rate, the queue shrinks. For example, if the Collector receives an average of 8,000 batches/minute while the exporter can only send 6,000 batches/minute, the backlog grows by roughly 2,000 batches/minute when measured in the same unit.

When the backend recovers, the queue drains only if the exporter has spare capacity:

\[
\text{Drain rate} = \text{Service rate} - \text{Arrival rate}
\]

If the system still receives telemetry at 6,000 batches/minute and the exporter sends 8,000 batches/minute, the backlog shrinks by only 2,000 batches/minute. Estimated drain time:

\[
\text{Drain time} \approx \frac{\text{Current backlog}}{\text{Drain rate}}
\]

These calculations must use the same units and time window. Batches vary in size, so batch count does not accurately reflect bytes or spans; monitor throughput in bytes and records as well when available.

## 4. Reading Queue Size and Queue Capacity Properly

Queue size shows how many items are waiting at measurement time. Queue capacity is the maximum limit. Utilization ratio:

\[
\text{Queue utilization} = \frac{\text{Queue size}}{\text{Queue capacity}} \times 100\%
\]

For example, a queue with 750 items out of a capacity of 1,000 has 75% utilization. However, 75% alone does not mean the system is about to lose data. Combine it with:

- How fast the queue is growing or shrinking.
- How many items are successfully sent per second.
- Average and high-percentile batch sizes.
- Age of the oldest item in the queue.
- Retry count and export latency.
- Available memory/disk headroom.
- Rate of enqueue failures and dropped data.

A queue at 90% utilization that is draining rapidly after backend recovery can be less risky than a queue at 40% that is climbing steadily. Alerts should consider both threshold and rate of change.

## 5. Queues in the Java SDK: BatchSpanProcessor

The Java SDK typically uses `BatchSpanProcessor` to collect spans and export asynchronously. The processor's queue resides in application memory. If the exporter is slow, the queue grows; upon reaching `maxQueueSize`, new spans may be dropped. Increasing the queue only lets you retain more spans temporarily, while increasing heap usage.

Example configuration via environment variables for Java SDK/autoconfigure:

```bash
OTEL_BSP_MAX_QUEUE_SIZE=4096
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=10000
```

Java builder example:

```java
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.trace.export.SpanExporter;
import java.time.Duration;

SpanExporter exporter = createOtlpExporter();

BatchSpanProcessor processor = BatchSpanProcessor.builder(exporter)
        .setMaxQueueSize(4096)
        .setMaxExportBatchSize(512)
        .setScheduleDelay(Duration.ofSeconds(5))
        .setExporterTimeout(Duration.ofSeconds(10))
        .build();
```

Values are illustrative only. Property names and builder APIs must be verified against your Java SDK/agent version. Larger queues increase memory requirements; overly large batches can produce large OTLP payloads and put extra pressure on receivers.

If SDK queue drops rise while the Collector receiver shows no refused data, the bottleneck may be in the application or exporter client before data reaches the Collector. Check export errors, timeouts, and connectivity from each service.

## 6. Collector memory_limiter and Soft Limits

The `memory_limiter` processor helps protect the Collector's memory budget. It checks memory usage periodically and refuses telemetry when thresholds are exceeded according to version semantics. Refusing data can push backpressure to the receiver/client if the protocol and upstream handle errors appropriately.

Example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1800
    spike_limit_mib: 300

  batch:
    timeout: 5s
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

Numbers must be sized to container memory limits and workload. `limit_mib` should leave headroom for the Go runtime, networking, exporters, and allocations outside what the processor measures. `spike_limit_mib` defines burst reserve per processor version; do not copy example values into production without measuring.

Place the memory limiter early in the pipeline so it detects memory pressure before resource-heavy processors retain more data. However, the memory limiter is not a hard container memory cap and does not replace Kubernetes memory limits. If the container limit is too low, the process can still be OOMKilled before the limiter has enough time to react.

## 7. Collector Exporter Sending Queue

The exporter helper can use `sending_queue` to hold requests/batches before sending to the backend. A bounded queue helps absorb short outages, while a retry policy handles transient errors.

Example:

```yaml
exporters:
  otlp:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      queue_size: 1000
      num_consumers: 10
    retry_on_failure:
      enabled: true
      initial_interval: 2s
      max_interval: 30s
      max_elapsed_time: 5m
```

`queue_size` typically represents the number of requests/batches in the queue, not bytes. A batch of 50 spans and a batch of 5,000 spans can each occupy one slot while consuming very different memory. `num_consumers` increases parallel sending workers; setting it too high can overload the backend or increase connections and memory.

Queue, retry, overflow fields, and configuration units vary by Collector version/exporter. Check the schema of your running binary. When using persistent storage, declare a storage extension and volume properly; RAM queues and persistent queues have different failure characteristics.

## 8. Batch Processor Is Not Queue Durability

The batch processor groups telemetry by size or timeout to reduce exporter calls. It does not replace `sending_queue` and does not provide persistence across restarts.

```yaml
processors:
  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048
```

`send_batch_size` is the threshold triggering batch dispatch; `send_batch_max_size` caps batch size if supported by your version. Large batches can increase peak memory and OTLP message size. Small batches can increase request count and network overhead.

When the backend is slow, the batch processor may keep producing batches while the exporter queue accumulates. To understand backlogs, monitor the exporter queue separately; do not use batch size as the sole indicator of queue health.

## 9. Retry and Backpressure in OTLP

OTLP exporters typically retry certain transient errors per protocol/SDK rules, such as unavailable or throttling errors. However, retrying requires data to remain in the queue and within the retry window. When the queue fills up, clients may receive errors from the Collector; whether the client retries depends on the SDK/exporter and returned status.

Backpressure can propagate along the chain:

```mermaid
sequenceDiagram
    participant A as Java SDK
    participant C as Collector
    participant Q as Exporter queue
    participant B as Backend
    A->>C: Export OTLP batch
    C->>Q: Enqueue batch
    Q->>B: Send batch
    B-->>Q: Unavailable / throttled
    Note over Q: Queue backlog grows
    Q-->>C: Retry or queue-full error
    C-->>A: OTLP response/error if receiver cannot accept
    Note over A: Retry/backoff or export failure per SDK policy
```

The diagram illustrates a general possibility, not that every exporter error immediately propagates back to the SDK. If the Collector already received and acknowledged a batch but subsequently fails to export it, the SDK may no longer have a copy to retry; the Collector's queue/retry bears responsibility. If the receiver refuses before accepting, the SDK can retry if the error is retryable. Identify the exact acknowledgement boundary in each configuration.

## 10. Setting Alerts on Queues and Memory

Alerts should combine utilization, growth rate, and evidence of data loss. Reference matrix:

| Signal | Early Warning | Critical Alert |
|---|---|---|
| Exporter queue utilization | Sustained high or rapidly rising | Near capacity accompanied by enqueue failures |
| Queue growth rate | Arrival rate exceeds service rate over sustained window | Backlog fails to drain after backend recovery |
| Collector memory | Approaching soft limit | OOM risk, sharply rising memory limiter refusals |
| Exporter send failures | Rising above baseline | Retries exhausted, rising dropped items |
| SDK span queue drops | Non-zero or unusually rising | Continuously rising across multiple instances |
| Backend ingestion latency | Rising over time | Backend throttling or unavailable |
| Disk queue | Rapidly increasing disk usage | Volume nearly full or storage errors |

Specific thresholds depend on SLOs and capacity. Avoid using one global threshold for all services. Alerting on queue capacity percentage, backlog persistence duration, and drop rate is usually more actionable than alerting on a single absolute value.

## 11. Internal Metrics to Observe

The Collector emits internal telemetry about receivers, processors, exporters, queues, and process runtime. Common metric names across Collector versions include:

| Common Metric Family / Name | What It Shows |
|---|---|
| `otelcol_exporter_queue_size` | Number of items waiting in the exporter queue |
| `otelcol_exporter_queue_capacity` | Capacity of the exporter queue |
| `otelcol_exporter_enqueue_failed_*` | Number of enqueue failures by signal/version |
| `otelcol_exporter_send_failed_*` | Number of export/send failures |
| `otelcol_receiver_accepted_*` | Volume of telemetry accepted by receiver |
| `otelcol_receiver_refused_*` | Volume of telemetry refused by receiver |
| `otelcol_processor_refused_*` | Volume of telemetry refused by processor |
| Process runtime metrics | Collector memory, CPU, GC, and goroutines |

Exact names, suffixes, labels, and deprecation status vary by Collector release. Verify metric names from the internal telemetry endpoint of your actual binary; do not copy dashboards from another version without checking. Monitor counters using `rate`/`increase` rather than looking only at cumulative totals.

For the Java SDK, observe export errors and SDK internal telemetry/metrics if provided by your version/runtime. Queue drops in `BatchSpanProcessor` may not appear under the same metric names as Collector exporter queues; inspect SDK/agent logs and diagnostics.

## 12. Diagnosing by Symptom

### Queue Growing, Memory Stable

Most likely the backend or exporter consumer is slower than ingestion. Check backend latency, retry counts, exporter worker concurrency, queue capacity, and network. If the queue resides on disk, memory can remain steady while disk utilization rises.

### Memory Growing, Queue Not Clearly Growing

Check large payloads at the receiver, batch size, processor state, tail sampling `num_traces`, transforms/regexes, concurrent requests, and Go runtime heap. Queue metrics do not reflect every object allocated in the process.

### Memory Limiter Refusals Rising

Check Collector memory limit, container memory limit, burst traffic, processor ordering, and check interval. Verify whether receivers/clients receive errors and retry. If refused counters rise while upstream does not slow down, tune retry/backoff or protect ingress.

### Exporter Queue Full and Send Failures Rising

Check backend health/quota, endpoint/TLS/auth, network latency, retry duration, and consumer count. Increase the queue only when memory/disk headroom exists and there is a defined outage window to absorb; simultaneously address the cause of low service rate.

### SDK Queue Drops Rising While Collector Queue Is Low

Check whether the application can reach the Collector, OTLP exporter timeouts, batch processor queue size, export errors, and shutdown flush. The bottleneck may lie upstream of the Collector.

## 13. Analyzing Queues via Drain Time

Suppose an exporter queue holds 60,000 pending requests. When the backend recovers, the exporter can send 5,000 requests/minute, while new ingestion still produces 2,000 requests/minute. The drain rate is 3,000 requests/minute, so estimated drain time is roughly 20 minutes.

If new ingestion rises to 4,500 requests/minute, the drain rate drops to only 500 requests/minute and clearing the backlog takes around 120 minutes. If arrival rate equals or exceeds service rate, the queue cannot drain even though the backend is healthy.

This shows recovery is not merely "the backend is green again." You need enough spare capacity to handle both new traffic and backlog draining. You can temporarily shed non-essential telemetry or scale exporters/Collectors or the backend, while avoiding scaling too aggressively and adding excessive connections and downstream load.

## 14. How Can Backpressure Affect Business Requests?

Telemetry is normally exported asynchronously so request threads do not block waiting on the backend. However, when the SDK queue fills up or the Collector repeatedly refuses requests, telemetry may be dropped. If an application uses a synchronous exporter or records telemetry synchronously, backend errors can increase business request latency.

Design principles:

- Never invoke OTLP exporters synchronously on business request paths.
- Use batch/asynchronous processors and bounded queues.
- Cap flush duration during shutdown.
- Ensure telemetry exporter errors do not fail business requests outside defined requirements.
- Avoid infinite retries in the SDK, as they can retain application resources and trigger retry storms.
- Monitor SDK drops to know when observability degrades.

For dedicated telemetry ingestion services, explicit backpressure may be acceptable to protect infrastructure. For business applications, you usually prioritize protecting requests and accept controlled telemetry dropping when the observability system is overloaded.

## 15. Shutdown, Restarts, and Persistent Queues

In-memory queues are lost if a process stops abruptly. The Java SDK should flush/shutdown providers according to application lifecycle within an allotted timeout; the Collector also needs a grace period to drain queues and close storage.

If data must survive Collector restarts, use a persistent sending queue with a storage extension and durable volume. You then must monitor both the disk queue and RAM. Persistent queues reduce data loss risk across process restarts, but they do not protect against disk/volume loss, full queues, or expired retention.

In Kubernetes, ensure volume lifecycles bind to the right Collector replica. Never let multiple Collector processes write to the same file storage directory unless the extension supports multi-writer access. During rollouts, drain pods cleanly and inspect queues before termination if SLOs require it.

## 16. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Watching memory only, ignoring queues | Missing growing backlogs on disk or in request queues | Monitor queue size/capacity, growth rate, and disk usage |
| Watching queue size only | Missing heavy vs. light batches or processor memory usage | Monitor payload bytes, memory, CPU, and service rate |
| Increasing queues indefinitely | Memory/disk exhaustion and slow recovery | Use bounded queues, capacity planning, and overflow policies |
| Setting `num_consumers` too high | Backend overwhelmed, excess connections and memory | Increase carefully within backend capacity |
| Setting `memory_limiter` too close to container limit | OOM occurs before the limiter reacts | Leave headroom and load-test memory profiles |
| Confusing batch size with queue capacity | Misjudging backlog capacity | Monitor batch processor and exporter queue separately |
| Assuming memory limiter automatically throttles upstream | Data gets refused/dropped when clients do not retry | Check OTLP responses and SDK retry behavior |
| Full queues with no alerts | Silent telemetry loss | Alert on enqueue failures, refusals, and drops |
| Backend recovers yet queue does not shrink | Arrival rate still equals/exceeds service rate | Compute drain rate and add spare capacity or reduce ingest |
| Using RAM queues only when restart durability is needed | Backlog lost on Collector restart | Use persistent storage/PVC or a broker as required |

## Operational Checklist

- [ ] Measure SDK queues, Collector receivers/processors, and exporter sending queues separately.
- [ ] Track queue size, capacity, utilization, growth rate, and drain rate.
- [ ] Measure batch/payload bytes to understand real memory cost.
- [ ] Monitor Collector memory, container limits, GC, and OOM events.
- [ ] Place `memory_limiter` early and leave headroom below the container limit.
- [ ] Configure bounded exporter queues, retry/backoff, and appropriate consumer counts.
- [ ] Distinguish enqueue failures, send failures, receiver refusals, and SDK queue drops.
- [ ] Verify OTLP retry/acknowledgement behavior when the receiver refuses data.
- [ ] Calculate drain time after outages and maintain spare capacity.
- [ ] Alert before queues or volumes reach capacity.
- [ ] Use persistent queues if durability across restarts is needed; manage PVCs properly.
- [ ] Load-test backend outages, full queues, memory pressure, and graceful shutdown.
- [ ] Ensure telemetry backpressure does not break business requests outside policy.

Queues show where data is waiting; memory metrics show whether the process still has enough resources; backpressure shows whether downstream is forcing upstream to slow down or refusing data. Monitoring these three signal groups alongside ingest and export rates lets you locate the exact bottleneck, estimate drain times, and decide whether to shed load, add capacity, or adjust queues and storage. With Java/Spring Boot and the OpenTelemetry Collector, bounded queues, memory headroom, controlled retries, and alerts on dropped/refused data form the foundation for keeping pipelines stable when the backend slows down or suffers an outage.

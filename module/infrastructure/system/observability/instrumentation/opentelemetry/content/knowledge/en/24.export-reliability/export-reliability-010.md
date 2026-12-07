# Interaction Between Batching, Queuing, Retries, and Shutdown Time

An OpenTelemetry telemetry export path has multiple buffering layers and multiple send timings. The Java Agent or OpenTelemetry SDK can batch spans inside the application process; the Collector further batches data via the `batch` processor; exporters maintain their own sending queues and retry mechanisms. When the Collector or backend slows down, these layers work together to absorb short disruptions. When the application or Collector stops, each layer must flush or persist its pending data in its own way.

Understanding the relationship between batching, queuing, retries, and shutdown helps avoid two misconceptions: enlarging queues does not make the backend process faster, and enabling retries does not guarantee every telemetry item is delivered exactly once. For Java/Spring Boot applications, design both the SDK and Collector sides, measure memory/disk limits, and allocate sufficient time for controlled shutdown.

## 1. Looking at the Full Export Path

A trace may pass through several layers before becoming queryable in the backend:

```mermaid
flowchart LR
    A[Spring Boot instrumentation] --> B[SDK BatchSpanProcessor]
    B --> C[Application OTLP exporter]
    C --> D[Collector OTLP receiver]
    D --> E[Collector batch processor]
    E --> F[Exporter sending queue]
    F --> G[Retry / backoff]
    G --> H[Telemetry backend]
```

Each layer solves a different problem:

| Layer | Role | Where data is typically held |
|---|---|---|
| SDK batch processor | Groups spans/logs before the application exporter sends | JVM memory |
| SDK metric reader | Collects metrics periodically and sends | SDK aggregation state and process memory |
| Collector `batch` processor | Groups received telemetry ahead of the exporter | Collector memory |
| Exporter sending queue | Holds requests/batches waiting for the exporter to send | Memory or storage extension depending on config |
| Retry | Resends on transient errors per policy | Request currently being processed/queued; retry duration bounded by config |
| Shutdown/flush | Pushes remaining pending data before the process exits | Depends on lifecycle and allocated grace time |

Not all signals use the same mechanism inside the SDK: traces normally use `BatchSpanProcessor`, logs can use `BatchLogRecordProcessor`, and metrics are normally collected via `PeriodicMetricReader`. In the Collector, the same exporter helper can provide sending queues/retries for multiple signals, though you must check the exact exporter component and version in use.

## 2. Distinguishing the Batch Processor and Exporter Sending Queue

The `batch` processor and sending queue do not replace each other.

- The `batch` processor groups spans, metric data points, or log records into batches based on thresholds and timeouts.
- The exporter sending queue holds export calls waiting to be processed by exporter consumers.
- Retries handle transient send errors after an exporter performs a send attempt.

```mermaid
flowchart TD
    A[Receiver accepts telemetry] --> B[Batch processor]
    B --> C[Batch completed]
    C --> D[Exporter sending queue]
    D --> E[Exporter consumer]
    E --> F{Backend response?}
    F -->|Success| G[Request completed]
    F -->|Transient error| H[Retry with backoff]
    H --> E
```

The batch processor optimizes how data is packaged. The sending queue coordinates outbound requests and decouples ingest speed from export speed for a window of time. Retries handle certain transient errors. None of these components increases the backend's processing capacity.

If `batch` builds oversized payloads, the queue holds larger requests and the exporter can hit message size limits. If batches are too small, the queue holds more requests, increasing overhead. Therefore, tune batch size alongside queue capacity, exporter concurrency, timeouts, and backend limits.

## 3. Two Batching Tiers in Java/Spring Boot Applications and the Collector

A Java application can batch spans before sending OTLP. The Collector can batch data again after receiving it. Two batching tiers add cumulative latency and consume memory in two separate processes.

For example, the Java Agent/SDK can configure the batch span processor via properties such as:

```bash
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_MAX_QUEUE_SIZE=2048
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_EXPORT_TIMEOUT=30000
```

These values are examples in milliseconds for Java SDK autoconfiguration timeouts/delays; verify property names and support for your deployed agent/SDK version. When the SDK queue is full, new spans can be dropped per processor behavior instead of blocking request threads indefinitely.

The Collector can continue batching data:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    send_batch_size: 512
    send_batch_max_size: 1024
    timeout: 1s
```

Here `send_batch_size` is the send trigger threshold, while `send_batch_max_size` caps the maximum items in a batch; these values are not byte limits. A span with many attributes/events/links or a large log body can still produce a huge payload.

When diagnosing slow telemetry, measure timing at each tier. Lowering the Collector's `batch.timeout` will not speed up data still sitting in the application's SDK queue; increasing `OTEL_BSP_SCHEDULE_DELAY` can delay traces before the Collector ever receives them.

## 4. Exporter Sending Queue in the Collector

Many Collector exporters use the exporter helper with `sending_queue` and `retry_on_failure` configurations. The sending queue lets the receiver/pipeline enqueue requests while exporter consumers send data to the backend.

Example OTLP exporter configuration:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 5000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s
```

This example illustrates exporter helper config. Exact structure, defaults, and `queue_size` units depend on the Collector version and exporter component. In many versions, queue size defaults to counting requests/batches; newer versions allow choosing a sizer such as requests, items, or bytes. Inspect your running binary's schema before applying.

`num_consumers` determines the number of concurrent sending workers. Increasing consumers can boost throughput if the backend and network can handle it, but also raises concurrent requests and backend load. Do not set a high value just to drain the queue faster when the backend is already the bottleneck.

## 5. Queue Capacity Is a Time Buffer, Not Processing Capacity

Queues absorb temporary mismatches between arrival rate and send rate. If the Collector receives 1,000 batches per second while the exporter sends only 700 batches per second, the queue grows by roughly 300 batches per second during that interval.

Simple estimate for time to fill the queue:

\[
T_{fill} \approx \frac{Q}{R_{in}-R_{out}}
\]

Where:

- `Q` is the number of free queue slots.
- `R_in` is the rate at which requests/batches enter the queue.
- `R_out` is the rate at which requests/batches are successfully processed.
- The formula only applies when `R_in > R_out` and both rates share the same units.

For example, with 6,000 free slots, an arrival rate of 1,000 batches/second, and an exit rate of 700 batches/second, the queue fills in roughly 20 seconds if the gap persists. Raising the queue to 60,000 slots extends absorption to roughly 200 seconds, but does not fix the backend's 300-batch/second capacity shortfall.

Larger queues also require more memory or disk space and can keep telemetry queued longer. Size based on target outage duration, data rate, batch size, and resource budget.

## 6. Backpressure When the Queue Is Full

When the queue fills up, behavior depends on the exporter helper configuration and Collector version. Some setups block enqueue calls to create backpressure; others refuse/drop requests. Check the `block_on_overflow` option if supported by your component/version and understand its impact on the receiver pipeline.

Both approaches have trade-offs:

- **Block on overflow:** pushes pressure back to earlier layers and can slow down receiver processing. This can curb arrival rate, but increases latency or causes upstream timeouts.
- **Do not block on overflow:** the pipeline keeps receiving faster, but new requests can be dropped once the queue is full.

Neither choice automatically guarantees zero data loss. For traces/metrics/logs, decide priority levels and overload behavior. If choosing to block, check whether the receiver propagates backpressure to clients or simply buffers more data in upstream memory.

Place `memory_limiter` early in the pipeline to protect the Collector. However, the memory limiter can refuse telemetry when thresholds are exceeded; it is a process-protection mechanism, not durable storage.

## 7. Retries and Exponential Backoff

Retries fit transient errors such as overloaded backends, connection resets, or temporarily unavailable services. The exporter helper can retry with progressively longer intervals, typically bounded by an upper cap and maximum retry duration.

```yaml
retry_on_failure:
  enabled: true
  initial_interval: 5s
  max_interval: 30s
  max_elapsed_time: 300s
```

Parameters:

- `initial_interval`: initial wait time before the first retry.
- `max_interval`: cap on wait time between retries.
- `max_elapsed_time`: maximum total retry duration for a request per exporter helper semantics; once expired, the request may be dropped.

This is an example configuration; retry behavior also depends on status codes, transport errors, exporter, and version. Do not assume every error is retried. Configuration errors like wrong endpoints, invalid TLS certificates, or rejected credentials usually require fixing the root cause rather than increasing retry duration.

## 8. Retries Can Create Duplicates

Suppose the Collector sends a batch to the backend. The backend receives and writes the data, yet the connection drops before the Collector receives the success response. The Collector cannot know for sure whether the backend committed. If it retries the same batch, the backend may receive the data again.

Therefore, retries do not create an exactly-once guarantee. Depending on protocol, backend, and ingest behavior, semantics may approximate at-least-once during retries, yet data can still be lost if retries expire or queues fail, and duplicates can occur if responses are lost.

Check the backend's idempotency/deduplication capabilities if duplicates pose a problem. For traces, trace/span IDs help identify duplicate records, though backends do not necessarily deduplicate the way an application might expect. For metrics, retry/aggregation semantics and temporality must be preserved; never re-add the same delta payload. For logs, event identity or timestamp/body can assist investigation, though they are not universal deduplication keys.

## 9. Persistent Queues and the File Storage Extension

An in-memory sending queue can lose data if the Collector process is killed or the node is lost. For exporters supporting persistent queues, a storage extension like `file_storage` can persist the queue to disk.

Example:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      storage: file_storage
      queue_size: 10000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

This example requires declaring and enabling the `file_storage` extension under `service.extensions`, and the exporter must support storage-backed sending queues. The path must sit on a writable volume with sufficient space. In Kubernetes, use a PersistentVolumeClaim if the queue must survive Pod replacement; `emptyDir` typically does not preserve data when a Pod is rescheduled onto another node or deleted.

A persistent queue lowers data-loss risk during Collector restarts or temporary backend outages, but is not an absolute guarantee. Data can still be lost if the disk fills or fails, the volume is deleted, the queue exceeds capacity, retries expire, or configuration does not flush/sync as expected. Verify durability semantics of your storage extension and exporter version.

## 10. Queue Persistence in Kubernetes

If the Collector runs as a Deployment, pod replacement normally creates a new Pod. For a persistent queue to survive replacement, the volume must have an appropriate lifecycle and reattach to the right Collector replica. A single PVC shared across multiple replicas is not safe by default; file storage usually requires a dedicated storage directory per instance unless component documentation explicitly specifies sharing support.

Common options:

| Storage | When Pod is replaced | Characteristics |
|---|---|---|
| Memory queue | Lost when process/Pod is lost | Simple, no durability across restarts |
| `emptyDir` | Can survive container restarts in same Pod; lost when Pod is deleted | Useful for some brief restarts, not persistent across reschedules |
| Dedicated PVC per replica | Can preserve data across Pod replacement if reattached and intact | Requires managing capacity, access mode, and identity |
| Shared filesystem | Depends on filesystem and storage extension support | Never assume multiple Collectors can share one queue directory |

Design StatefulSets/volume claims or per-replica volume attachments based on topology. Set disk requests/limits, monitor capacity, and check filesystem permissions. During rollouts, ensure a new Pod does not accidentally mount a queue directory still actively used by an old Pod.

## 11. Retry Window and Queue Capacity Must Be Designed Together

Queue capacity and `max_elapsed_time` jointly govern outage tolerance. If the retry window is long while the queue is small, the queue can fill before retries finish. If the queue is large while the retry window is short, requests can expire and be dropped despite spare storage space.

When sizing, estimate:

1. Rate of requests/batches entering the exporter.
2. Average and p95 size of each batch.
3. Outage duration to absorb.
4. Drain rate once the backend recovers.
5. Consumer count and backend capacity.
6. Memory/disk budget dedicated to the queue.
7. Exporter retry duration and timeouts.

If receiving 400 batches/second and aiming to absorb a 120-second outage, the simple minimum slot estimate is 48,000 batches, excluding bursts and safety margin. If each batch averages 256 KiB, logical data volume is roughly 12 GiB before storage/index/metadata overhead. Do not use these numbers directly as config; measure real payloads and check the `queue_size` unit of your running version.

After the backend recovers, the queue needs time to drain. If the backend only processes at the exact arrival rate of new data, the queue will not shrink. To clear the backlog, export capacity must exceed arrival rate for a period of time.

## 12. Shutdown of Java/Spring Boot Applications

When Spring Boot stops, the SDK needs an opportunity to flush span/log batches and metric readers/providers. For an SDK owned by the application, call `forceFlush()` and then `shutdown()` in a controlled lifecycle hook or bean destruction method. Do not close providers from individual services; a single component must own the lifecycle.

Conceptual example:

```java
@PreDestroy
public void stopTelemetry() {
    tracerProvider.forceFlush().join(10, TimeUnit.SECONDS);
    meterProvider.forceFlush().join(10, TimeUnit.SECONDS);
    loggerProvider.forceFlush().join(10, TimeUnit.SECONDS);

    tracerProvider.shutdown().join(10, TimeUnit.SECONDS);
    meterProvider.shutdown().join(10, TimeUnit.SECONDS);
    loggerProvider.shutdown().join(10, TimeUnit.SECONDS);
}
```

This example applies to applications that own their providers directly. If the Java Agent or Spring Boot starter manages the SDK, let that mechanism run its designed shutdown hook; do not close providers the application does not own. In production code, handle the result/timeout of `CompletableResultCode` and avoid blocking shutdown indefinitely.

With the Java Agent, verify the agent version and supported shutdown hook behavior. If the JVM is killed with `SIGKILL`, crashes, or runs out of grace time before hooks finish, data in the SDK memory queue can be lost.

## 13. Shutdown of the Collector

The Collector also needs shutdown time to finish in-flight requests, flush batches, and close exporters/storage. Upon receiving `SIGTERM`, shutdown behavior depends on the Collector version, components, and queue configuration. Persistent queues can preserve queued requests across restarts; memory queues lack that guarantee.

In Kubernetes, `terminationGracePeriodSeconds` defines how long a Pod is allowed to terminate after termination begins before kubelet forcibly kills containers. The value must cover:

- Load balancer/service stopping new traffic to the terminating Pod.
- Receiver stopping acceptance or draining active requests per supported mechanisms.
- Processors/exporters finishing in-flight batches.
- Exporter queue flushing what can be sent within the allotted time.
- File storage completing necessary teardown operations.

Pod configuration example:

```yaml
spec:
  terminationGracePeriodSeconds: 120
  containers:
    - name: collector
      image: otel/opentelemetry-collector-contrib:<pinned-version>
```

`<pinned-version>` is a placeholder; pin an image tag/digest compatible with your config and Operator. 120 seconds is only illustrative. Choose a grace period based on measured drain times, exporter timeouts, retry/queue behavior, and cluster rollout requirements.

Do not assume raising `terminationGracePeriodSeconds` automatically flushes the entire queue. It only gives the process extra time to stop; the Collector still needs proper shutdown handling and the backend must be able to accept data.

## 14. Coordinating Rollouts and Autoscaling

When rolling out a Collector Deployment, Kubernetes replaces Pods according to the rollout strategy. If a Pod is terminated before its queue drains or storage is properly retained, data can be lost. If scaling down multiple replicas at once, multiple queues may need to drain concurrently.

Principles:

- Use readiness probes to accept traffic only when the Collector is ready.
- Define how traffic routing stops before stopping the process.
- Allocate `terminationGracePeriodSeconds` matching drain time.
- Use persistent storage if queues must survive Pod replacement.
- Never attach a shared queue directory to multiple replicas unless the storage component supports it.
- Roll out incrementally and monitor backlog before/after each Pod replacement.
- Avoid aggressive scale-downs while the backend is slow and queues are large.
- Check PDBs and rollout strategies to balance availability with draining.

CPU-only autoscaling can react too late when the bottleneck is the backend or queues. Monitor queue occupancy, export latency, retries, and dropped data to scale capacity on a sound basis.

## 15. Delivery Semantics and Guarantee Limits

Do not describe the entire OpenTelemetry export path as exactly-once. Different layers can have different semantics:

| Mechanism | What it can support | Limitations |
|---|---|---|
| SDK batch queue | Groups spans/logs before export | Usually an in-memory queue; can drop when full or on process death |
| Collector batch processor | Groups data ahead of exporter | In-memory buffer; not a durable queue |
| Exporter sending queue | Absorbs rate mismatches and holds pending requests | Finite capacity; full queue can block/drop |
| Retry | Resends on transient failures | Bounded retries; can create duplicates if backend received data but ACK was lost |
| Persistent queue | Preserves queue across some restarts/outages | Depends on storage, disk, sync, capacity, and lifecycle |
| Graceful shutdown | Improves odds of flushing pending data | No guarantee on crashes, SIGKILL, timeouts, or unavailable backend |

Practical designs generally aim to minimize data loss for expected failures while accepting controlled duplicate possibilities. If the business requires durable transactional guarantees, never substitute a telemetry pipeline for a business message broker or event store.

## 16. Common Errors

| Symptom | Possible causes | Action |
|---|---|---|
| Queue grows continuously | Backend processes slower than arrival rate | Measure `R_in/R_out`, scale backend capacity, or trim unnecessary ingest |
| Queue full and data dropped | Small capacity, long outage, or slow exporter | Size queue, retry window, and storage together |
| Larger queue yet latency stays high | Large backlog or backend not draining fast enough | Measure queue age and throughput; add real processing capacity |
| Export requests fail continuously | Wrong endpoint, TLS, auth, or prolonged backend error | Fix root cause; do not just raise retries |
| Duplicate telemetry after retry | Backend received data but ACK was lost | Check idempotency/dedup and backend semantics |
| Data lost on Collector restart | Memory-only queue or non-durable volume | Configure persistent queue and proper volume lifecycle |
| PVC full | Long outage, undrained queue, or insufficient capacity | Alert on disk usage, set quotas, and define overflow policies |
| App stops but missing final spans | SDK did not flush or JVM killed before shutdown hook | Increase shutdown grace and check SDK lifecycle |
| Collector Pod receives SIGKILL | Drain exceeds termination grace period | Measure drain time and configure appropriate grace |
| Rollout loses backlog | Old Pod replaced before queue retained/drained | Persistent volume, rolling steps, and readiness/drain |
| Queue retains backlog long after recovery | Backend only processes at arrival rate | Provision excess throughput to drain backlog |

## 17. Testing Reliability with Fault Injection

Observing only when everything is healthy is not enough to assess reliability. Test foreseeable failures in staging:

1. Emit traces, metrics, and logs with queryable test markers/IDs.
2. Pause the backend briefly; confirm the queue grows and retries work.
3. Restore the backend; confirm the queue drains and data reaches the backend.
4. Extend an outage close to `max_elapsed_time`; confirm retry-expiry behavior and alerts.
5. Fill the queue in a controlled test; confirm block/drop behavior and receiver impact.
6. Restart the Collector while the queue has data; compare memory queue vs. persistent queue.
7. Restart a Pod with a PVC; confirm the volume reattaches to the proper replica and the queue is read back.
8. Send `SIGTERM` to the Java application; confirm SDK flush/shutdown finishes within the grace period.
9. Terminate the Collector Pod mid-export; confirm drain and storage behavior.
10. Simulate the backend receiving a request with a lost response if the test environment supports it; check for duplicates.
11. Measure queue occupancy, queue age, export latency, retries, drops, memory, and disk.

After each test, compare telemetry emitted by the application against what arrived at the Collector and what is queryable in the backend. Separate unexported data, dropped data, filtered/sampled data, and received data not yet ingested/indexed.

## 18. Monitoring Export Path Reliability

Monitor at minimum the following metric groups:

- Receiver accepted/refused and incoming telemetry rate.
- Exporter queue size/capacity and age of oldest queued item if available.
- Export successes/failures, request latency, retries, and timeouts per exporter.
- Items dropped by the SDK, processors, queue, or exporter.
- Collector memory/RSS, CPU, and disk usage.
- Persistent queue storage usage, read/write errors, and volume health.
- Drain time when the backend recovers or when a Pod terminates.
- Shutdown/flush timeouts and non-graceful rollout terminations.

Internal metric names and representations vary across Collector versions/distributions. Check the internal telemetry of your running binary and actual exporter component; do not copy metric names from another release without verification.

Set alerts for nearly-full queues, prolonged retries, nearly-full disks, rising export failures, and dropped telemetry. An empty backend dashboard is insufficient to tell whether the failure is in the SDK, Collector receiver, exporter queue, or backend ingest.

## 19. Design and Operations Process

A reliability implementation process can follow these steps:

1. **Measure load:** determine telemetry items/second, batch sizes, payload bytes, and bursts.
2. **Configure SDK:** choose appropriate batch queue/reader intervals and monitor app-side drops.
3. **Configure Collector batch:** balance `send_batch_size`, `send_batch_max_size`, and timeout.
4. **Configure sending queue:** choose capacity, consumers, and overflow behavior per exporter/version.
5. **Configure retries:** set backoff and `max_elapsed_time` to match outage objectives.
6. **Configure persistence:** choose a storage extension and volume if queues must survive restarts.
7. **Size resources:** calculate memory/disk from throughput, batch bytes, and outage duration.
8. **Design shutdown:** establish who owns the SDK lifecycle, flush timeouts, and Collector termination grace.
9. **Run fault tests:** backend outage, queue full, restarts, Pod replacement, and ACK loss.
10. **Monitor:** alert on queues, retries, export failures, drops, disk, memory, and drain time.
11. **Canary rollout:** deploy to a small cohort, compare loss/duplicates, and roll back if needed.

## 20. Production Checklist

- [ ] Distinguished SDK batch queue, Collector batch processor, and exporter sending queue.
- [ ] Batch size/timeout tuned for latency, throughput, and payload.
- [ ] Queue capacity sized by outage duration and rate mismatch.
- [ ] Queue size unit and config schema verified against Collector version.
- [ ] `num_consumers` aligned with backend capacity.
- [ ] Retries have backoff, duration limits, and alerts on exhaustion.
- [ ] Block/drop behavior on queue overflow understood.
- [ ] Persistent queue uses a storage extension and volume with an appropriate lifecycle.
- [ ] Disk capacity, permissions, monitoring, and failure behavior verified.
- [ ] Application flushes/shuts down the SDK via its proper lifecycle owner.
- [ ] Collector has termination grace sufficient for measured draining.
- [ ] Rollouts/autoscaling do not discard Pods holding backlog without preserving storage.
- [ ] Duplicate risk evaluated and no exactly-once claims made.
- [ ] Fault-tested backend outage, queue full, restarts, and shutdown.
- [ ] Dashboards/alerts in place for queues, retries, export failures, drops, memory, and disk.

## 21. Design Principles

The batch processor groups data to reduce overhead; the exporter sending queue absorbs temporary mismatches between arrival rate and send rate; retries handle transient errors with backoff and duration limits; persistent storage keeps queues across some restarts; graceful shutdown provides time to flush pending data. These are complementary mechanisms, not different names for the same queue.

Size batching, queues, consumers, retry windows, and storage based on throughput, payload size, outage duration, and backend capacity. Coordinate Java/Spring Boot SDK shutdown with Collector termination grace, verify Kubernetes volume lifecycles, and monitor every point where data can drop. Retries can create duplicates, queues have finite capacity, and persistent storage does not guarantee exactly-once; reliability must be verified through fault testing and real operational metrics.
# Backpressure and Refusal Behavior

Backpressure occurs when a component along the telemetry path processes data slower than data arrives. Instead of continuing to accept data until memory runs out, the system can slow down upstream, temporarily refuse batches, or buffer data into a bounded queue. How this is handled determines whether the application can retry, whether data is lost, and whether a Collector issue cascades back to the application.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications send traces, metrics, and logs via OTLP to the Collector. This lesson explains backpressure from the backend back to the receiver and SDK; distinguishes refusal, retry, partial success, and intentional drops; analyzes the sending queue, `block_on_overflow`, `memory_limiter`, the Java SDK queue, and limitations of Prometheus/filelog pull sources; and provides guidance on measuring capacity, detecting overload, testing, and selecting load-shedding policies.

## 1. What Is Backpressure?

Backpressure is a signal indicating that a consumer cannot accept data as fast as a producer is sending it. This signal can cause the producer to pause, slow down, or retry after a wait interval. In a telemetry pipeline, the consumer is typically a downstream exporter or processor; the producer is a receiver or upstream component.

Example path:

```mermaid
flowchart LR
    A[Java SDK / Agent] --> B[OTLP receiver]
    B --> C[Processors]
    C --> D[Exporter queue]
    D --> E[Backend]
    E -. slow / unavailable .-> D
    D -. queue full / refusal .-> C
    C -. error or blocked call .-> B
    B -. retryable response .-> A
```

When the backend slows down, the exporter sends batches slower than they arrive. The queue gradually fills. As the queue approaches or hits its limit, the exporter may refuse batches or block callers depending on configuration. If the error propagates back through the receiver and the protocol supports retries, the SDK can resend later. If the source does not retry, data can be lost.

Backpressure does not automatically guarantee zero data loss. It only creates an opportunity to throttle rates; the outcome still depends on queue capacity, retry policies, timeouts, protocols, and each component's storage capability.

## 2. Distinguishing Refusal, Retry, Drop, and Partial Success

These states have distinct meanings and must be monitored separately:

| State | Meaning | Data retention likelihood |
|---|---|---|
| Backpressure | Consumer signals upstream to slow down or wait | Can be preserved if upstream supports retry/buffering |
| Refusal | Consumer rejects the batch at that moment | Can be retried if the error is classified as transient |
| Retry | Resending a batch after a transient error or timeout | Can redeliver, but duplicates must be controlled |
| Intentional drop | Policy actively drops data, e.g., filters or sampling | Data dropped by design |
| Queue overflow drop | Queue is full and implementation/policy drops the batch | Data may be lost |
| Partial success | Some records accepted, remainder rejected | Client should not retry the whole request because accepted parts may duplicate |
| Permanent failure | Error unresolvable by retries, e.g., bad config/auth | Fix root cause; blind retries only increase load |

Do not lump all of these into a single "export error" metric. Distinguish temporarily refused data, intentionally dropped data, and data lost due to queues or timeouts.

## 3. Inflow Rate, Processing Rate, and Time to Fill the Queue

Let:

- \(\lambda\): rate of data entering the queue, in items/second, requests/second, or bytes/second.
- \(\mu\): rate at which consumers process and drain the queue, in the same units as \(\lambda\).
- \(Q\): remaining free capacity in the queue, in the same units.

If \(\lambda > \mu\), the backlog grows at roughly \(\lambda - \mu\). Time to fill the remaining queue capacity can be estimated as:

\[
T_{full} \approx \frac{Q}{\lambda - \mu}
\]

Example: the queue has room for 60,000 items, ingest is 8,000 items/s, and the exporter can only send 6,000 items/s. The backlog grows by 2,000 items/s, so the queue can fill in roughly 30 seconds if rates stay constant.

When the backend recovers, if the exporter processes at \(\mu > \lambda\), time to drain backlog \(B\) is roughly:

\[
T_{drain} \approx \frac{B}{\mu - \lambda}
\]

This is a simplified model. Batch size, payload size, retries, multiple consumers, bursts, and throttling alter rates. Use it for initial estimates, then measure actual queue behavior.

## 4. Where Does Backpressure Flow in the Collector?

A typical OTLP push path consists of:

1. Java SDK/agent creates and exports batches.
2. OTLP receiver accepts requests and forwards telemetry into the pipeline.
3. Processors transform, enrich, filter, or batch data.
4. Exporter queue holds batches awaiting send.
5. Exporter sends to the backend and handles retries.

When the backend refuses data, the exporter can retry. The queue holds backlog up to its limit. If the queue is full, the exporter helper may return an error to the consumer or block the call depending on configuration. Errors can propagate back to the receiver; the receiver maps them to a transport response so the client can decide whether to retry. Specific status mapping depends on the receiver, transport, and Collector version.

Backpressure can stop at any boundary:

- SDK queue fills before a request is sent.
- OTLP receiver refuses requests.
- Processor refuses data due to memory pressure or processing errors.
- Exporter queue is full.
- Exporter retries expire or hit a permanent error.

Locate the first point showing signs of refusals, enqueue failures, timeouts, or queue growth. Looking only at backend errors will not reveal where data was received and held.

## 5. Exporter Sending Queue and block_on_overflow

The exporter helper can use a sending queue to decouple batch arrival speed from backend send speed. The queue is bounded; when full, behavior depends on configuration and component/version.

Illustrative example:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      queue_size: 2000
      block_on_overflow: false
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s
```

Meaning:

- `queue_size` bounds queue capacity in the units/sizer used by that exporter helper version.
- `block_on_overflow: false` typically causes enqueue operations to return an error when the queue has no room, letting upstream know the batch was not accepted.
- `block_on_overflow: true` can block the caller until queue space becomes available, applying direct backpressure onto the upstream pipeline.
- `retry_on_failure` governs retries for errors classified as transient.

Verify supported fields in your deployed exporter helper/version. Not every custom exporter shares the same queue behavior or `queue_size` units.

### 5.1. Choosing Block vs. Reject

| Policy | Benefits | Risks |
|---|---|---|
| Reject when queue is full | Returns error quickly, avoids blocking callers for long | Relies on upstream retries; non-retrying sources can lose data |
| Block when queue is full | Propagates pressure back through the pipeline, avoids accepting batches without space | Can raise latency, hold goroutines/requests, and push pressure onto the receiver |
| Drop on overflow by policy | Keeps latency and resource usage bounded | Loses telemetry; requires explicit counting and alerting |

No option fits every topology. With OTLP push, rejecting can give the SDK a chance to retry if the transport status is classified as retryable. For pull sources or sources without retries, consider upstream buffering/queues or accept a monitored drop policy.

## 6. Retries and Backoff

Retries help when errors are transient, such as timeouts, connection resets, or backend overload statuses. Backoff stretches the interval between attempts to avoid thousands of clients retrying continuously.

Example:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s
```

Values are illustrative. Choose the retry window based on tolerable outage duration, queue capacity, and data-loss policy. If `max_elapsed_time` expires, batches not sent successfully may be removed from the retry path per component semantics.

### 6.1. Retries Do Not Fix Permanent Errors

Errors such as a wrong endpoint, misconfigured DNS, untrusted certificates, denied authentication, or invalid payloads rarely resolve by waiting. Repeated retries only add load and log noise. Classify errors:

- Retryable: timeouts, temporarily unavailable backend, rate limits, or recoverable network errors.
- Non-retryable: configuration errors, protocol mismatches, invalid authentication/authorization, or unsupported payloads.

Specific status codes and retry behavior depend on the OTLP transport, exporter, and version. For HTTP/gRPC, inspect the actual status and retry metadata; do not infer from generic error messages alone.

### 6.2. Backoff, Jitter, and Retry Storms

If many applications retry on a fixed schedule, they can simultaneously flood the backend right as it recovers. Exponential backoff and jitter spread retry attempts out. Bound retry duration and pending batches to prevent a retry storm from turning a short outage into a long one.

## 7. OTLP Responses: Retryable Errors and Partial Success

OTLP defines how clients and receivers exchange export results. Clients can retry certain transient errors according to protocol rules and implementation. Common examples include gRPC `UNAVAILABLE` or HTTP statuses such as `429`, `502`, `503`, `504`; follow the OTLP specification and your specific exporter version's behavior.

Partial success occurs when the receiver accepts part of the telemetry and reports the rejected record count in the response. Clients should not resend the entire request as a normal retry, because already-accepted records may be written twice. Monitor rejected counts and partial success error messages.

Points to remember:

- Retries are only appropriate when the response indicates the request was not successfully processed per transport semantics.
- Partial success is not the same as a completely failed request.
- If the response is ambiguous or the connection drops after the server received the data, retries can create duplicates.
- Exporter retries do not create an exactly-once guarantee.

## 8. The Java SDK Has Its Own Queue Before the Collector

The Java OpenTelemetry SDK typically uses `BatchSpanProcessor` to group spans asynchronously before calling the exporter. Thus, there are at least two distinct buffering layers:

1. The application's SDK queue, before OTLP requests are sent.
2. The Collector exporter's sending queue, after the receiver accepts data.

Java agent/SDK environment variable configurations typically include properties for queue size, export batch size, schedule delay, and export timeout. Property names and configurability depend on the SDK/agent version.

When the SDK queue is full, new spans can be dropped rather than blocking business requests, depending on the processor implementation. When the Collector refuses an OTLP request, the SDK exporter can retry per OTLP rules, yet the SDK queue remains bounded. Therefore, a queue in the Collector cannot protect spans already dropped before leaving the application.

### 8.1. Monitor Both Sides

Check:

- SDK exporter failures and timeouts.
- `BatchSpanProcessor` queue/drop behavior for your SDK version.
- OTLP receiver refused counts at the Collector.
- Collector exporter queue size/capacity and enqueue failures.
- Backend ingest rate and error rate.

If the Collector sees no requests while the application reports span drops, the bottleneck may be in the SDK queue or exporter ahead of the Collector. If the receiver accepts data while the exporter queue grows, the bottleneck lies downstream of the receiver.

## 9. `memory_limiter` and Backpressure from RAM Pressure

`memory_limiter` protects the Collector when memory approaches its threshold. Above the soft limit, the processor can temporarily refuse data to exert backpressure toward the receiver. This differs from a filter drop: the goal is temporary load relief, not dropping data by business policy.

Example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1400
    spike_limit_mib: 300

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Place `memory_limiter` early in every pipeline needing protection. The limit must sit low enough below the container memory limit to leave headroom for the runtime, network buffers, queues, and temporary allocations. When the processor refuses data, upstream can only preserve data if the receiver/client supports retries or buffering.

Do not raise memory limits past container capacity to hide refused data. When the process is OOMKilled, RAM queues and in-flight batches can be lost completely.

## 10. The Batch Processor Is Not a Durable Queue

The `batch` processor groups records by timeout or count to reduce export overhead. Data awaiting batching normally resides in memory. It does not automatically persist across restarts and does not replace the exporter sending queue.

```yaml
processors:
  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048
```

Large batches can improve network efficiency, but increase wait time and memory usage. When the downstream exporter is slow, batches can keep accumulating or be refused depending on pipeline and queue behavior. Monitor batch latency alongside queues, not just record counts.

## 11. Pull Receivers Do Not Propagate Backpressure Like OTLP Push

Not every receiver has a producer that can retry a refused request.

### 11.1. Prometheus Receiver

The Prometheus receiver actively scrapes endpoints. If the Collector or pipeline cannot keep up, a scrape may time out or fail. The Collector can try again on the next scrape cycle, but this does not share the same semantics as an SDK pushing back a specific OTLP request.

Cumulative counters/histograms can preserve cumulative totals across scrapes if the target stays running and the exporter/backend handles them properly. However, gauges only reflect values at scrape time; metrics from short-lived targets can disappear before the next scrape. Do not assume failed scrapes always recover completely.

### 11.2. Filelog Receiver

Filelog reads source files. When the downstream pipeline slows down, read speed can slow down depending on receiver/operator and storage behavior. Meanwhile, the application keeps writing files. Thus, file retention and rotation determine whether the Collector can catch up on the backlog after recovery.

If old files are deleted or rotated before the Collector reads them, data can be lost. Checkpoints store read offsets; they do not guarantee source log files still exist or that read batches were exported successfully.

### 11.3. Comparison

| Source | Ingestion model | Potential backpressure effect | Main risk |
|---|---|---|---|
| OTLP push | App sends requests | Returns error/blocks request; SDK can retry | SDK queue fills or retries expire |
| Prometheus scrape | Collector pulls on schedule | Scrape slows or fails; retries next cycle | Missing points between scrapes, short-lived targets vanish |
| Filelog | Collector reads files | Reader can slow down; backlog builds in source files | Files rotated/deleted before catch-up |

## 12. Queue Capacity and Units of Measurement

`queue_size` does not always share the same unit. Some exporter helpers support sizing by requests, items, or bytes; defaults and configurability depend on version. Before calculating capacity, confirm whether the queue counts requests, telemetry items, or bytes.

If the queue counts requests, two requests can have vastly different payload sizes. If it counts items, individual spans/logs/metric points still vary in size. Byte-based queues align better with storage sizing, but require component support.

Measure these quantities:

- Current queue size and capacity.
- Enqueue failures/refused batches.
- Number of exporter consumers and throughput per consumer.
- Average and peak batch size.
- Ingest rate and export rate.
- Time the queue spends full or nearly full.

Do not increase `queue_size` merely to delay alerts. If \(\lambda > \mu\) persists, a larger queue only delays saturation and increases required RAM/disk.

## 13. Distinguishing Exporter Queue, Retry Queue, and Persistent Queue

These terms are often conflated:

| Mechanism | Function | Survives restart? |
|---|---|---|
| In-RAM sending queue | Waits for exporter consumers to process batches | No |
| Exporter retry | Retries batches when sends hit transient errors | Not durable on its own; depends on queue retention and lifecycle |
| Persistent sending queue | Stores batches in a storage extension | Yes, if component/storage/version supports it and volume persists |
| SDK batch queue | Waits for exporter on the application side | Usually not durable across process restarts |
| Batch processor buffer | Groups records before the exporter | Usually not durable across restarts |

A persistent queue only protects batches already written to storage. It does not protect data still in the SDK, receiver, processors, or batch buffer prior to enqueueing.

## 14. Backpressure Can Propagate Upstream and Cause Cascades

If the Collector blocks or refuses requests, applications may retry. Many applications retrying simultaneously can overload the Collector and backend further. If applications are also blocked by synchronous exports, business latency can rise.

A common cascade sequence:

1. Backend slows down; exporter send latency increases.
2. Collector queue grows and nears capacity.
3. Exporter refuses or blocks enqueueing.
4. OTLP receiver slows responses or returns errors.
5. SDK retries and holds batches in its own queue.
6. Multiple apps retry together, creating a burst when the backend recovers.
7. CPU, memory, and network continue climbing.

Mitigate cascades with:

- Exponential backoff with jitter and a finite retry window.
- Bounded queue capacity with saturation monitoring.
- Scaling Collector/backend based on measured throughput.
- Intentional rate limiting or load shedding.
- Pre-designed sampling/filter policies, rather than ad-hoc changes mid-incident.
- Isolating telemetry traffic from the business request path where possible.

## 15. Intentional Load Shedding and Data Priority

Under prolonged overload, incoming data may need to be reduced. Load shedding is an intentional decision that should prioritize dropping lower-value data while keeping critical data.

Example policies to consider:

- Lower trace sampling rates for normal successful traffic.
- Keep higher sampling rates for errors or abnormal latency if the sampling architecture supports it.
- Drop high-frequency health-check spans if they do not serve monitoring goals.
- Reduce debug logs before dropping error/audit logs.
- Drop metric series with abnormal cardinality after identifying the source producing them.

Do not apply a broad filter to drop all spans/logs when a queue fills up. Filters are data-processing policies, not automatic backpressure mechanisms. Record exact drop counts, conditions, and active timeframes.

## 16. Monitoring Backpressure and Refusals

Monitor internal telemetry across the Collector, application, and backend. Metric names vary by version, but essential groups include:

| Metric/log group | Meaning |
|---|---|
| Receiver accepted/refused items | Data accepted or refused at the receiver |
| Processor refused/dropped items | Data refused or dropped by processors |
| Exporter queue size/capacity | Queue utilization and remaining headroom |
| Exporter enqueue failures | Batches that could not be enqueued |
| Exporter send failures/retries | Send errors and retry counts |
| Exporter send latency | Time taken to send to the backend |
| Memory limiter refusals | Refusals triggered by memory pressure |
| SDK export failures/dropped spans | Export health on the application side |
| Backend ingest/rejection rate | Actual acceptance capacity of the backend |

Some Collector versions expose metric names prefixed like `otelcol_receiver_refused_*`, `otelcol_processor_refused_*`, `otelcol_exporter_queue_size`, `otelcol_exporter_queue_capacity`, or `otelcol_exporter_enqueue_failed_*`. Verify metric names in your running version instead of hardcoding dashboards before checking scrape output.

### 16.1. Alerts Should Focus on Trends

Useful alerts include:

- Queue utilization exceeding a threshold over a sustained window.
- Queue growing continuously even while the backend is healthy.
- Enqueue failures or refused items remaining above zero.
- Exporter retries/send failures spiking sharply.
- Memory limiter refusing data frequently.
- SDK export failures or dropped spans increasing.
- Backend ingest lagging below total Collector ingest.

A brief spike may just be a normal burst. Combine thresholds, duration, and growth rate to avoid noisy alerts.

## 17. Example Collector Configuration with Backpressure Controls

```yaml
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
    limit_mib: 1400
    spike_limit_mib: 300
  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      queue_size: 2000
      block_on_overflow: false
    retry_on_failure:
      enabled: true
      initial_interval: 5s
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
```

This is an illustrative configuration. Verify `block_on_overflow`, queue sizing, retry settings, and other fields supported by your exporter helper/version. Choose `limit_mib` below the container memory limit with headroom. Queue configuration only delays saturation if backend throughput stays below ingest long term.

## 18. Investigation Process When the Collector Starts Refusing Data

1. Identify affected signals: traces, metrics, or logs.
2. Locate whether refusals occur at the SDK, receiver, processor, or exporter queue.
3. Check backend latency, error rate, rate limits, and network.
4. Compare ingest rate against export rate.
5. Inspect queue size/capacity and backlog trend.
6. Check CPU, memory, GC, memory limiter, and disk I/O.
7. Classify errors as retryable or permanent; fix endpoint/TLS/auth if needed.
8. Check SDK retries/backoff and application-side queues.
9. For Prometheus/filelog, check scrape failures, file backlog, rotation, and retention.
10. Choose action: restore backend, scale capacity, tune consumers/queues, or shed load intentionally.
11. Monitor queue drain after recovery; do not consider the incident resolved while the queue is still growing.
12. Reconcile backend data to identify gaps, duplicates, or partial success.

Do not repeatedly restart the Collector as a knee-jerk reaction. Restarts can wipe RAM queues, batch buffers, and sampling state, worsening backlog or data loss.

## 19. Testing Backpressure Before Production

Test in staging under representative load:

| Scenario | What to observe |
|---|---|
| Backend gradually slows | How export latency and queue grow |
| Backend returns rate limit | Whether client/exporter backs off properly |
| Brief backend outage | Whether retries and queue recover |
| Queue full | Whether block or refusal occurs as configured |
| Memory pressure | How `memory_limiter` refuses and upstream reacts |
| OTLP client retry | Whether batches retry and whether duplicates occur |
| Partial success | Client does not retry the whole partially-accepted request |
| Slow Prometheus target | Scrape failures and metric gaps |
| Filelog backlog | Whether receiver catches up before source files rotate/delete |
| Collector restart | Which queue/checkpoint states survive and which are lost |

In each test, record accepted/refused/dropped counts, queue utilization, retry rates, CPU/RAM/disk, and actual backend data. Use load limits and a recoverable environment; never deliberately fill production queues or disks.

## 20. Common Errors

| Symptom | Possible causes | Action |
|---|---|---|
| Queue grows continuously | Ingest rate exceeds exporter throughput | Restore/scale backend, add capacity, or shed load intentionally |
| Queue full with no retries seen | Client does not retry status or error classified permanent | Check OTLP responses/statuses and SDK exporter behavior |
| Application latency spikes when Collector slows | Blocking overflow policy or synchronous export | Check `block_on_overflow` and SDK processing model |
| Spans lost before reaching Collector | SDK batch queue full or exporter exhausted retries | Monitor app-side queue/drop/export failures |
| Receiver refusals rising | Memory limiter, downstream queue, or payload/protocol issue | Identify refusal source and fix bottleneck |
| Partial success loses some telemetry | Receiver rejected some records | Monitor rejected counts/error messages; do not retry whole batch |
| Prometheus has metric gaps | Scrape timeout or target disappeared between scrapes | Tune scrape interval/timeout and target availability |
| Filelog backlog lost after rotation | Source file deleted before Collector caught up | Increase retention, monitor backlog and checkpoints |
| Retry storm after backend recovery | Many clients retrying in sync | Use backoff/jitter and bound retries |
| Restart wipes queue | Queue resides only in RAM | Configure persistent queue if component supports it |

## 21. Process for Designing a Backpressure Policy

1. Identify data sources and retry/buffering capabilities of each receiver.
2. Measure ingest rate, export rate, bursts, and payload size.
3. Set bounded queue capacity in real units.
4. Choose block vs. reject on full queue based on latency and reliability requirements.
5. Configure retries/backoff for transient errors and finite timeouts.
6. Place `memory_limiter` early to protect the Collector.
7. Choose a persistent queue if survival across restarts is needed and supported by the exporter.
8. Design intentional load shedding separately, with clear conditions and counters.
9. Monitor SDK, receiver, processor, exporter, and backend to find the first refusal point.
10. Test backend outages, full queues, memory pressure, partial success, and recovery.
11. Define SLOs for telemetry loss, delay, and backlog drain.
12. Document operational actions when queues cross thresholds.

## 22. Key Takeaways

- Backpressure informs upstream that a consumer is overloaded; it does not by itself guarantee no telemetry is lost.
- Refusal, retry, partial success, and intentional drop are distinct states.
- When ingest rate exceeds export rate, queues grow; larger queues only delay saturation if the imbalance persists.
- `block_on_overflow` can block upstream; reject returns an error for upstream to handle/retry, depending on exporter helper/version.
- Retries/backoff suit transient errors; configuration/auth/TLS errors require fixing the root cause.
- OTLP partial success should not be retried like a completely failed request.
- The Java SDK has its own queue before the Collector; Collector queues cannot protect spans already dropped at the SDK.
- Prometheus pull and filelog do not share OTLP push backpressure semantics; manage scrape intervals, source retention, and rotation.
- `memory_limiter` refuses temporarily to protect RAM; it differs from filters that intentionally drop data.
- Batch buffers and RAM queues do not persist across restarts; persistent queues only hold batches already written to storage.
- Monitor queue size/capacity, refused/enqueue failures, retries, memory, and backend ingest to locate bottlenecks.
- Test overload and recovery in staging; do not repeatedly restart Collectors to clear growing queues.
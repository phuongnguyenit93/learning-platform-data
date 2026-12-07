# Behavior When the Backend Is Slow, Unavailable, or Rate-Limited

## Learning Objectives

After this lesson, learners can:

- Explain the impact of a slow backend, lost connectivity, and rate limits on the telemetry export path.
- Distinguish transient errors that can be retried from configuration or data errors that must be fixed.
- Design exponential backoff, jitter, timeouts, and retry duration limits.
- Configure sending queues, retries, and persistent storage in the OpenTelemetry Collector.
- Distinguish the Java SDK queue from the Collector's export queue.
- Calculate queue capacity based on ingest rate, send rate, and outage duration.
- Recognize backpressure, queue overflow, dropped data, and duplicate risks.
- Monitor exporters, queues, and receivers to detect degradation before data loss occurs.
- Test pipeline behavior when the backend is slow, disconnected, or returning 429.

## 1. What Problems Can the Export Path Encounter?

A Java/Spring Boot application generates traces, metrics, and logs and sends them via OTLP to the OpenTelemetry Collector or directly to a backend. The backend may respond slowly, become temporarily unreachable, rate-limit ingestion, or reject data due to configuration and access permissions.

These scenarios affect the export path differently:

| Scenario | Symptoms | Main risk |
|---|---|---|
| Slow backend | Prolonged export requests, timeouts, growing queue | Higher latency and memory usage |
| Backend temporarily down | Connection refused, unavailable, or gateway errors | Data waits for retries; queue can fill |
| Rate limit | HTTP 429 or equivalent quota error | Retrying too fast worsens overload |
| Backend overloaded | 502, 503, 504, or RESOURCE_EXHAUSTED | Retry storms and backlog |
| Misconfiguration | Wrong endpoint, TLS, credentials, or tenant | Retries will not resolve root cause |
| Invalid payload | Receiver rejects data | Data may be dropped; fix source or processor |

Reliability does not depend solely on the exporter. Data can sit in the SDK queue, be accepted by the Collector, wait in the sending queue, be retried, or be refused at each stage. Each queue has its own limits and lifecycle.

~~~text
Java / Spring Boot
  SDK batch queue
       |
       | OTLP export
       v
Collector receiver
       |
       v
Processors / batch
       |
       v
Collector exporter queue
       |
       | retry / backoff
       v
Backend
~~~

When the backend is slow, the goal is to keep the Collector stable, limit pressure on the backend, and preserve telemetry within defined resource limits. No finite queue can hold data forever if the data generation rate continuously exceeds the send rate.

## 2. Classifying Errors Before Retrying

Retries fit errors likely to resolve on their own after a short wait. Configuration, permission, or payload errors require fixing the root cause rather than resending repeatedly.

| Error group | Examples | Common handling |
|---|---|---|
| Transient | UNAVAILABLE, connection reset, HTTP 502/503/504 | Retry with backoff and limits |
| Overload or quota | HTTP 429, gRPC RESOURCE_EXHAUSTED | Slow down, respect Retry-After if present, retry with backoff |
| Timeout | DEADLINE_EXCEEDED, request timeout | Bounded retry; note delivery outcome may be ambiguous |
| Auth/permissions | HTTP 401/403, expired credentials | Fix credentials or permissions; do not hammer with retries |
| Endpoint config | Persistent DNS/host error, wrong path or port | Fix endpoint, DNS, or network configuration |
| Invalid payload | Bad schema or unsupported data | Fix instrumentation, SDK, or processor |
| Partial success | Receiver accepts part and reports rejected count | Record rejected portion; do not retry the entire batch |

Whether an error is retryable or permanent also depends on transport, exporter, and version. In OTLP, errors like HTTP 429/502/503/504 and gRPC UNAVAILABLE/DEADLINE_EXCEEDED/RESOURCE_EXHAUSTED are often considered retryable by protocol rules. Confirm the behavior of your exporter.

Do not assume every HTTP 5xx or network error can be recovered via infinite retries. For instance, a wrong endpoint will keep failing; an expired certificate persists until operations updates it; a malformed payload will keep getting rejected no matter how many times it is resent.

## 3. Exponential Backoff and Jitter

If clients retry immediately after every failure, many applications may resend simultaneously. Right as the backend recovers, a flood of requests adds load and keeps the backend overloaded. This is a retry storm.

Exponential backoff progressively increases wait time after each failed attempt. Jitter adds randomness so clients do not all retry at the exact same instant.

~~~text
First send attempt
      |
      +---- success ----> continue
      |
      v
Transient failure
      |
      v
Short wait + jitter
      |
      v
Retry
      |
      +---- success ----> continue
      |
      v
Failure again
      |
      v
Longer wait + jitter
      |
      v
Retry until success or retry budget exhausted
~~~

A basic backoff model:

\[
t_n = \min(t_{\max}, t_0 \times m^n)
\]

Where:

- `t0` is the initial wait interval.
- `m` is the multiplier greater than 1.
- `n` is the number of retries already performed.
- `tmax` is the maximum wait interval.

Jitter varies the actual wait time around the backoff value. The goal is to spread retry load, not create an identical fixed retry schedule across all instances.

### 3.1. Retry Limits

Retries must be bounded by duration or attempt count. If retries run forever, the queue can retain old requests too long, consume capacity, and prevent new data from being accepted.

Common parameters:

- `initial_interval`: wait before the first retry.
- `multiplier`: wait growth multiplier.
- `max_interval`: cap on wait time between retries.
- `max_elapsed_time`: total maximum duration dedicated to retries.

The Collector's exporter helper applies backoff with jitter per its implementation; not every version exposes a separate config field for jitter. When the retry budget expires, data can be dropped and the exporter records an error. Choose `max_elapsed_time` based on the outage duration the system should absorb and actual queue capacity.

### 3.2. Respecting Retry-After

Some backends or proxies return `Retry-After` when rate-limiting or under maintenance. This hints at how long the client should wait before retrying.

If the exporter and transport support it, honor `Retry-After` instead of sending on a faster schedule. Not every exporter handles this header identically; check the documentation and logs of your specific version.

## 4. Timeouts and Indeterminate Outcomes

Timeouts limit how long a single export call waits. If a timeout is too short, normal requests can be treated as failed and trigger unnecessary retries. If too long, workers are held longer, queues grow, and recovery drags out.

Set timeouts together with:

- Normal and peak backend latency.
- Network latency between Collector and backend.
- Batch size and payload size.
- Number of exporter consumers and concurrency level.
- Retry budget and queue capacity.

Timeouts have an important property: the client cannot always know for sure whether the backend processed the request. The backend may have received and written the data while the response was lost en route to the client. The client sees a timeout and retries; the backend may receive the same batch a second time.

Therefore, retries improve delivery during transient errors, but can create duplicates. OTLP does not provide universal exactly-once guarantees across all export paths.

## 5. Rate Limits and Slowing Down Sends

Backends can limit requests, bytes, or telemetry items over a time window. When limits are exceeded, the backend may return HTTP 429 or the corresponding gRPC quota error.

When hitting a rate limit:

1. Record the rate of 429 or `RESOURCE_EXHAUSTED` responses.
2. Check `Retry-After` if present.
3. Slow retry rates using backoff and jitter.
4. Inspect exporter consumer count and batching rate.
5. Identify whether quotas apply per tenant, token, project, or endpoint.
6. Reduce telemetry volume if sending beyond actual needs.
7. Coordinate quota or backend capacity increases when load is genuinely needed.

Increasing consumers or batch concurrency while the backend is rate-limiting can make matters worse. Increasing throughput only helps when the backend still has headroom and the bottleneck sits on the Collector side.

Do not use filters or sampling to hide a quota error without evaluating observability requirements. You can trim low-value telemetry, standardize attributes, curb cardinality, or tune trace sampling; ensure signals required for alerts and investigations remain intact.

## 6. Queues in the Java SDK and Collector

The export path usually has at least two places holding data:

| Location | Purpose | When full or unable to retain |
|---|---|---|
| SDK batch queue in JVM | Decouple span/log creation from export | New data may be dropped per processor policy |
| Collector sending queue | Decouple receiver/pipeline from backend speed | Data may be refused or lost when queue fills, depending on component and config |

### 6.1. Batch Queue in Java

The Java SDK uses `BatchSpanProcessor` to group spans and send in batches. The queue prevents business threads from exporting every span synchronously.

Example configuration via environment variables for the Java agent:

~~~bash
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_MAX_QUEUE_SIZE=2048
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_EXPORT_TIMEOUT=30000
~~~

The time values above use milliseconds. Verify exact names and configurability for your Java agent/SDK version. `BatchSpanProcessor` only manages spans; metrics and logs have separate reader/processor mechanisms.

The JVM queue typically lives in process memory. When the JVM is killed or the container replaced, unexported data can be lost. Growing the queue only extends outage tolerance and uses more heap; it does not provide durable storage.

### 6.2. Sending Queue in the Collector

The Collector exporter helper can use a sending queue to hold requests waiting to be sent to the backend. Workers in the queue perform exports and retries per configuration.

Example:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

processors:
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/backend:
    endpoint: backend.example:4317
    timeout: 10s
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 5000
      storage: file_storage
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      multiplier: 1.5
      max_interval: 30s
      max_elapsed_time: 300s

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
~~~

This is a skeleton config; confirm your exporter and Collector version support the corresponding queue/storage fields. The `file_storage` extension must be enabled in `service.extensions`, the directory must exist or be creatable, and the Collector process must have read/write permissions.

Queues are configured per exporter. If a pipeline sends to multiple exporters, each exporter can maintain its own queue and retry state. Do not assume one queue protects all destinations simultaneously.

### 6.3. In-Memory vs. Persistent Queues

An in-memory queue stores requests in RAM. It absorbs short load peaks, but loses pending data if the process stops abruptly or the node loses power.

A persistent queue uses a storage extension like `file_storage` to persist queue state on disk. It improves recovery across restarts, but requires managing:

- Durable volumes and disk space.
- Permissions for the Collector process.
- Disk I/O and write latency.
- Backup, encryption, and retention policies.
- Behavior when storage fills up or fails.

A persistent queue does not guarantee exactly-once delivery. If the backend already received a batch but the Collector did not record the response before restarting, the batch may be resent upon recovery.

## 7. Backpressure When Downstream Cannot Keep Up

Backpressure is how a system signals upstream to slow down or pause sending when downstream cannot process any more data.

In a telemetry pipeline, backpressure can appear when:

- `memory_limiter` refuses data because the Collector is near its memory limit.
- The exporter queue is full and cannot accept more requests.
- The receiver cannot process additional requests under current resource conditions.
- The backend returns overload errors and retries cause backlog to grow.

If the receiver can return errors to the client, the application-side SDK/exporter can retry and keep data in its own queue. Exact mechanics depend on the receiver, transport, and pipeline; not every export path propagates backpressure identically.

~~~text
App sends 100 batches/min
          |
          v
Collector can only send 60 batches/min
          |
          v
Backlog grows by 40 batches/min
          |
          +---- queue has space: continues accumulating
          |
          +---- queue full: refuses / drops per config
~~~

Backpressure can shift pressure back toward the application, but cannot eliminate resource limits. If the application keeps generating telemetry faster than the whole pipeline can process for a long period, queues will eventually fill up.

## 8. Estimating Queue Capacity

Queue size should be calculated from arrival rate, send rate, and the outage duration the system aims to absorb.

Let:

- `Rin` be the telemetry arrival rate entering the queue.
- `Rout` be the telemetry export rate leaving the queue.
- `T` be the duration the backend is slow or down.

When `Rin` exceeds `Rout`, backlog grows roughly as:

\[
B = (R_{in} - R_{out}) \times T
\]

For example, the Collector receives an average of 800 batches/minute while exporting only 500 batches/minute over 20 minutes:

\[
B = (800 - 500) \times 20 = 6000\ \text{batches}
\]

The queue needs to hold at least this backlog plus safety margin. If the queue counts requests/batches, do not confuse 6,000 batches with 6,000 spans. One batch can hold varying span counts and byte sizes.

When the backend stops completely, `Rout` is roughly 0:

\[
B \approx R_{in} \times T
\]

If the backend recovers but can only send at the exact arrival rate, the backlog does not shrink. To drain the queue, `Rout` must exceed `Rin` for a sustained period.

### 8.1. Estimating Time Until Queue Full

If a queue has capacity `C` and currently holds `B0`, with positive backlog growth rate `Rin - Rout`, approximate time until full is:

\[
T_{full} = \frac{C - B_0}{R_{in} - R_{out}}
\]

This estimate assumes relatively steady rates. In practice, batch sizes, bursts, retries, consumer counts, and quotas cause rates to fluctuate.

### 8.2. Queues by Request, Item, or Byte

Queues can be sized by request count, telemetry item count, or bytes depending on exporter helper and version. Know which unit is active:

- Request-based queues are easy to configure, though requests can vary wildly in size.
- Item-based queues align closer to span/datapoint/log record counts, though they still do not reflect exact payload size.
- Byte-based queues help control memory or storage footprint by data size, when supported by the component.

Do not pick `queue_size` from a sample number alone. Measure batch sizes and throughput under near-production conditions.

## 9. Batch Size, Consumer Count, and Throughput

The `batch` processor groups telemetry ahead of the exporter. Larger batches reduce network overhead and improve efficiency, but increase per-request memory, wait time, and retry payload size on failure.

Consumer count controls how many workers pull requests from the queue to send. Increasing consumers can improve throughput when the backend and network have spare capacity. If the backend is rate-limiting, adding consumers increases concurrent requests and can trigger more 429s.

When tuning:

1. Measure current throughput and export latency.
2. Check whether the backend limits by request rate, byte rate, or concurrency.
3. Tune batch size within the backend's payload limit.
4. Adjust consumer count incrementally.
5. Monitor queue utilization, retries, and dropped data.
6. Maintain sufficient CPU, memory, and network capacity for the Collector.

Do not raise batch size, queue capacity, and consumer count simultaneously without measuring impact. Multiple concurrent changes make it hard to isolate root causes if the pipeline destabilizes.

## 10. Partial Success Is Not a Whole-Batch Retry Error

An OTLP receiver can return partial success: the request was partially processed, and the response indicates how many spans, datapoints, or log records were rejected.

Partial success is a valid response, distinct from a transport failure or transient error of the entire request. The client should not retry the whole batch just because the rejected count is greater than 0, as accepted items may be sent twice.

If the receiver rejects part of the data:

- Record the rejected count per signal.
- Inspect error messages and receiver logs.
- Identify causes such as quotas, invalid data, or size limits.
- Fix the cause at the source or configuration.
- Do not assume the response identifies individual rejected item IDs.

Do not confuse partial success with HTTP 429 or gRPC `RESOURCE_EXHAUSTED`. Rate limits usually require slowing down and retrying per policy; partial success indicates part of the request was already processed.

## 11. When Should Telemetry Be Reduced?

If the backend is frequently slow or exceeding quotas, enlarging queues only postpones when they fill up. Re-evaluate the volume of telemetry produced and the value of each signal.

Load-reduction options:

- Lower trace sampling where business requirements allow.
- Retain error or high-latency traces via tail sampling if architecture requirements are met.
- Intentionally drop noisy spans such as high-frequency successful health checks.
- Trim high-cardinality attributes.
- Avoid repetitive logging inside loops or retries.
- Adjust metric dimensions and avoid dynamic IDs.
- Reduce batching or export frequency if the backend limits by request rate.
- Separate backends or tenants if one data group impacts others.

When reducing telemetry, identify which data is dropped and its impact on dashboards, alerts, SLOs, and incident investigations. Do not reduce sampling across all traces if full coverage of critical operations is required.

## 12. Monitoring Exporters and Queues

To spot a slow backend before queues fill, monitor these metric groups:

| Group | What to observe |
|---|---|
| Export attempts | Export request count and send rate |
| Export failures | Errors by transport, status, and exporter |
| Retries | Retry count, retry duration, and prolonged errors |
| Queue | Queue size, capacity, and utilization |
| Enqueue | Enqueue failure count or refused data |
| Latency | Export duration and queue wait time |
| Backend | 429, 5xx, RESOURCE_EXHAUSTED, quotas, and service latency |
| Collector resources | Memory, CPU, disk I/O, and file descriptors |

Collector internal metric names vary by version and distribution. Enable internal telemetry and check the actual names exposed by your exporter helper, queue, and receiver before building dashboards. Do not hardcode metric names from another version without verifying.

Useful alerts:

- Queue utilization above threshold for several minutes.
- Queue growing continuously even while the exporter is sending.
- Enqueue failures non-zero.
- Export failures or retry rates above baseline.
- Sudden spike in HTTP 429/`RESOURCE_EXHAUSTED`.
- No export successes over an interval while the receiver continues receiving data.
- Persistent storage nearly full.
- Collector memory approaching limit.

Pair alerts with duration and backlog trends. A few brief retries may not require paging; a continuously growing queue unable to drain is a clearer indicator of data-loss risk.

## 13. Shutdown and Recovery

When the application or Collector stops, telemetry may remain in the SDK queue, batch processor, or Collector sending queue.

For Java/Spring Boot:

- Give the SDK adequate time to flush on shutdown.
- Call shutdown/close cleanly in the lifecycle if the application manages the SDK directly.
- Set a termination grace period matching export duration.
- Avoid killing the process abruptly during normal deploys.
- Check export logs during shutdown.

For the Collector:

- Use a persistent queue if requests must survive restarts.
- Use durable volumes for `file_storage`.
- Allow enough time for queues/storage to finish shutdown tasks.
- Verify disk permissions and capacity.
- Test queue recovery in staging before production.

A successful flush only confirms the SDK completed its export step per its contract. It does not prove the backend durably stored all data. Persistent queues improve recovery, yet can still produce duplicates when response states are unknown.

## 14. Procedure for Handling a Slow or Unavailable Backend

When the exporter begins timing out or queues grow, proceed in order:

1. Determine whether the backend is slow, disconnected, or rate-limiting.
2. Classify errors as retryable vs. permanent per transport/exporter.
3. Check endpoint, DNS, TLS, credentials, and quotas.
4. Inspect latency, status codes, and `Retry-After` if present.
5. Check queue size, capacity, consumer count, and backlog growth rate.
6. Confirm retries use backoff, jitter, and a time limit.
7. If the queue is near full, evaluate shedding telemetry or safely adjusting capacity.
8. Do not increase concurrency while the backend is rate-limiting.
9. Check whether the receiver is returning backpressure or refused data upstream.
10. Once the backend recovers, confirm drain rate exceeds arrival rate so backlog shrinks.
11. Check for duplicate or dropped telemetry after the outage.
12. Record recovery duration and tune retry budgets/queues from real measurements.

## 15. Testing Reliability with Fault Injection

Do not test the export path only when the backend is always healthy. Run controlled failure tests in staging:

| Test | How to inject fault | Expected observations |
|---|---|---|
| Slow backend | Add latency or cap throughput | Export latency and queue grow in a controlled manner |
| Backend unavailable | Pause receiver or block connection | Retries with backoff, Collector does not restart pointlessly |
| Rate limit | Configure backend/proxy to return 429 | Client slows down and honors Retry-After if supported |
| Gateway error | Have proxy return 502/503/504 | Bounded retries and queue stays within capacity |
| Bad credentials | Use expired credentials in test env | Permanent error detected, no retry storm |
| Queue full | Lower capacity or keep backend down long enough | Enqueue failures/refused data observed |
| Collector restart | Restart with data waiting in persistent queue | Queue recovers per storage capabilities |
| Lost response | Cut connection after backend may have received request | Duplicate risk on retry identified |

Tests must verify both retained data and lost data. Counting successful send requests is not enough; compare source canaries or fixtures against queryable data in the backend.

## 16. Common Errors

| Symptom | Possible causes | Action |
|---|---|---|
| Queue grows without shrinking | Backend throughput lower than telemetry arrival rate | Increase backend capacity or shed telemetry intentionally |
| Retry storm after backend recovery | Backoff lacks jitter or many clients retry at once | Enable jitter and bound retries |
| Queue full despite retries enabled | Prolonged outage or undersized capacity | Recalculate queue from outage duration and throughput |
| Data lost on Collector restart | Using only an in-memory queue | Consider persistent queue and durable volume |
| Duplicate data after timeout | Backend received request but response was lost | Understand at-least-once limits and check backend deduplication |
| 429s rise when adding consumers | Backend limits concurrency or request rate | Reduce concurrency, honor Retry-After, and check quotas |
| Bad credentials trigger many retries | Permanent error treated as transient at some layer | Fix credentials and check exporter error classification |
| SDK drops spans when Collector is down | JVM batch queue fills or export fails to recover in time | Tune queues/timeouts within heap limits and monitor drops |
| Shutdown flush does not finish | Short grace period or slow backend | Adjust shutdown timeouts and queue strategy |
| Export succeeds yet backend lacks data | Partial success or downstream stage failed | Check rejected counts and every pipeline stage |

## 17. Principles for Designing a Reliable Export Path

A reliable configuration combines multiple layers:

- Timeouts long enough for normal latency, yet bounded.
- Retries only for recoverable errors.
- Exponential backoff and jitter to prevent retry storms.
- Honoring `Retry-After` when supported by transport and exporter.
- Queues with capacity sized for bursts and target outage durations.
- Persistent queues when requests must survive restarts and storage cost is acceptable.
- Backpressure so upstream knows downstream is overloaded when mechanisms allow.
- Sampling, filtering, and cardinality control to trim low-value telemetry.
- Monitoring for exporter failures, queues, enqueue failures, and backend status.
- Canaries and fault injection to verify the actual path.

Do not place exactly-once expectations on OTLP. Retries can cause duplicates when responses are lost; finite queues can fill up; persistent storage can fail; backends may accept requests without durable storage yet. Clearly define acceptable loss and duplicate bounds for your system.

## References

- [OpenTelemetry Protocol — OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector Exporter Helper — Queuing, retries and timeouts](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/exporterhelper/README.md)
- [OpenTelemetry Collector Contrib — File Storage Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/storage/filestorage)
- [OpenTelemetry Java — Configuration](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Java — Exporters](https://opentelemetry.io/docs/languages/java/exporters/)

## Conclusion

When the backend is slow, disconnected, or exceeding quotas, the export path needs error classification, retries with backoff and jitter, sensible timeouts, and bounded queues. The Java SDK queue protects telemetry generation; the Collector's sending queue decouples the pipeline from backend speed; persistent storage improves survival across restarts without guaranteeing exactly-once delivery. Size capacity from arrival rate, send rate, and outage duration; monitor queues, retries, enqueue failures, and backend status. When the backend rate-limits, slow down instead of raising concurrency; when the backend recovers, confirm the queue genuinely drains and inspect for loss or duplicate risks.
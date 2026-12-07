# Exponential Backoff Retries, Maximum Duration, and Drop Conditions

The telemetry export path can experience network errors, overloaded backends, Collector restarts, or expired credentials. OpenTelemetry needs a retry mechanism to survive transient errors, yet infinite retries can also hold data in the queue for too long, exhaust memory, and impact the application. Therefore, a reliable pipeline must clearly define which errors are retryable, the wait interval between attempts, the total retry duration, per-request timeouts, and when data is dropped.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, traces, metrics, and logs are generated from a Java/Spring Boot application, passed through the SDK or Java Agent, and typically sent to the OpenTelemetry Collector via OTLP. Reliability must be managed at both layers: the SDK's queue and the Collector's export queue. These two layers have different lifecycles, limits, and data loss modes.

## 1. Why Does an Exporter Need Retries?

Exporters send telemetry over the network and are subject to failures outside the application's control:

- The Collector is temporarily unreachable or restarting.
- The backend returns overload or rate-limit errors.
- TCP/gRPC connections are reset.
- DNS or service discovery is temporarily out of date.
- The network experiences a brief interruption.
- The backend needs extra time to process a batch.
- A gateway or proxy is temporarily unable to forward requests.

If an exporter immediately drops a batch on the first brief network hiccup, telemetry can be lost even if the backend was only disrupted for a few seconds. Retries allow resending the batch after a wait interval.

However, not every error can be resolved by retrying. Misconfigured endpoints, invalid payloads, or denied permissions usually require fixing the configuration or data. Continuously retrying those errors only wastes resources and delays finding the root cause.

## 2. Distinguishing Transient and Permanent Errors

A retry policy must classify errors by recoverability:

| Error group | Examples | Appropriate behavior |
|---|---|---|
| Transient network errors | Connection reset, endpoint temporarily unreachable | Retry with backoff |
| Backend overloaded | Resource exhausted, rate limit, service unavailable | Retry if the protocol/component classifies it as recoverable; respect server wait hints if present |
| Timeout | No response received within request deadline | Bounded retry if the request can be safely resent |
| Authentication/authorization errors | Invalid token, permission denied | Generally do not retry continuously; fix credentials or policy |
| Configuration errors | Wrong endpoint, TLS trust, protocol, or port | Do not retry indefinitely; fix configuration |
| Invalid payload | Wrong schema, encoding, or unsupported values | Drop or quarantine record/batch per policy and investigate |
| Partial success | Server accepted part, rejected part | Handle rejected portion per response; do not blindly resend the entire batch |

The exact error codes considered retryable depend on the protocol, exporter, and implementation version. With OTLP, exporters should follow the protocol's retry rules and any retry information provided by the server. Do not treat every HTTP or gRPC error as transient.

## 3. Exponential Backoff

If retries happen immediately and continuously, an overloaded backend receives even more requests and struggles harder to recover. Exponential backoff increases the wait time after each failed attempt.

Basic formula:

\[
d_n = \min(d_{max}, d_0 \times 2^n)
\]

Where:

- \(d_0\) is the initial wait interval.
- \(n\) is the number of retries already performed.
- \(d_{max}\) is the maximum wait interval.
- \(d_n\) is the wait time before the next retry.

Example with an initial wait of 1 second and a cap of 30 seconds:

| Retry attempt | Approximate wait |
|---:|---:|
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 | 16 seconds |
| 6 onward | Up to 30 seconds |

This is an illustrative example, not the default for all OpenTelemetry exporters. Actual settings depend on the SDK, Collector exporter, and component version.

## 4. Jitter Helps Prevent Synchronized Retries

If multiple Collectors or services lose connectivity at the same time and retry on the exact same schedule, they may all resend requests simultaneously as soon as the backend recovers. This creates a retry storm.

Jitter adds randomness to the wait interval. A common approach is choosing a random wait time between 0 and the current backoff:

\[
d'_n \sim U(0, d_n)
\]

Some implementations use different jitter formulas. The common goal is to spread retry attempts over time.

Jitter is especially useful when:

- Many replicas export to the same backend.
- A gateway or DNS endpoint has just recovered.
- The backend enforces time-based rate limits.
- A rollout restarts multiple Collectors close together.

Do not write a custom retry loop around an OTLP exporter if the SDK or Collector already provides retry mechanisms. Two stacked retry layers can multiply attempts and push total duration far beyond expectations.

## 5. Retry Budget and Maximum Duration

The retry budget defines how long a batch is kept for retry attempts. Once the budget is exhausted, the system must decide whether to drop the data, move it to quarantine, or report an error per policy.

Parameters to distinguish:

- Initial interval: wait before the first retry.
- Maximum interval: cap on time between two attempts.
- Maximum elapsed time: total retry time for one batch.
- Request timeout: max time waiting for a response on one export call.
- Queue residence time: total time a batch spends in the queue.
- Shutdown deadline: time a process is allowed to flush data on exit.

Maximum interval is not maximum elapsed time. An exporter may wait at most 30 seconds between attempts yet still retry for a total of 5 minutes, 1 hour, or longer depending on the budget.

Illustrative policy example:

~~~yaml
retry_on_failure:
  enabled: true
  initial_interval: 5s
  max_interval: 30s
  max_elapsed_time: 300s
~~~

In this example, the exporter starts waiting 5 seconds, ramps up to 30 seconds max, and stops retrying when total elapsed time exceeds 300 seconds. Verify the field names and semantics for your running Collector version.

Do not set an overly long retry budget just to reduce dropped counts. Queues can accumulate, consume memory/disk, and deliver stale data to the backend after it has lost operational value.

## 6. Timeout of a Single Export Call

Request timeout caps how long a single send call is allowed to wait. If the backend does not respond within the deadline, the exporter may treat the request as failed and apply retries if the error is retryable.

Distinguish timeouts across layers:

| Timeout | Scope |
|---|---|
| SDK exporter timeout | One send from SDK to Collector/backend |
| Collector exporter timeout | One send from Collector to backend |
| Network/proxy timeout | Limit enforced by load balancer, service mesh, or proxy |
| Queue retry budget | Total time a batch is kept for retries |
| Application request timeout | Business request processing time; should not be prolonged by telemetry |
| Shutdown grace period | Time the process has to flush and stop |

A single request timeout does not mean the batch is immediately dropped. The exporter can retry if retry budget remains. Conversely, a long retry budget does not mean each request can wait indefinitely.

Set timeouts to match backend and network latency. Too short a timeout causes spurious retries when the backend merely responds slowly; too long a timeout ties up workers and grows the queue rapidly.

## 7. SDK Queue and Collector Sending Queue Are Two Different Layers

Java applications typically use `BatchSpanProcessor` to group spans before calling the exporter. Metrics and logs have corresponding reader/processor mechanisms. Collector exporters can have their own sending queue before sending to the backend.

~~~mermaid
flowchart LR
    A["Application spans"] --> B["SDK batch queue"]
    B --> C["OTLP exporter"]
    C --> D["Collector receiver"]
    D --> E["Collector processors"]
    E --> F["Exporter sending queue"]
    F --> G["Backend"]
~~~

| Layer | What does the queue hold? | When full or process fails |
|---|---|---|
| SDK batch queue | Span/log/metric data waiting for exporter in app process | May drop when full; in-memory queue lost if process dies |
| Collector sending queue | Batches waiting for Collector exporter to send to backend | May drop when full; can use persistent storage if configured |
| Backend ingest queue | Data received by backend waiting to be processed/stored | Managed by backend |

Collector retries cannot recover data that was already dropped earlier in the SDK queue. Likewise, a successful SDK export to the Collector does not guarantee the backend has ultimately stored the data.

Monitor each layer to know where data is being lost.

## 8. Queue Limits in the Java SDK

`BatchSpanProcessor` typically has a bounded queue, batch size, and export schedule. When the producer generates spans faster than the exporter sends them, the queue grows. When the queue reaches its limit, new spans may be dropped per SDK behavior.

Java SDK settings are usually managed via builder methods or SDK/Java Agent configuration properties. Parameter groups to check include:

- Maximum queue size.
- Maximum export batch size.
- Schedule delay.
- Export timeout.
- Exporter endpoint and protocol.

Property names and defaults can change across SDK/agent versions. Read the documentation for your exact running version before setting values.

A large queue helps absorb short bursts, but does not fix a chronically slow backend. It also increases the application's memory footprint. Do not grow the queue to the point where it causes GC pressure or OOM in the JVM.

## 9. Collector Sending Queue and retry_on_failure

The Collector exporter helper supports configuring queues and retries for many exporters. Example:

~~~yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    timeout: 10s
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 5000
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
~~~

The example illustrates an in-memory queue and retry budget. Queue size is typically measured in requests/batches by default; some versions allow selecting a sizer by requests, items, or bytes. Check the sizer configuration and `queue_size` meaning for your deployed version.

`num_consumers` adjusts the number of workers pulling batches from the queue to export. Increasing workers can increase throughput, but also increases concurrent connections and backend load. Do not increase it just to drain the queue faster if the backend is rate-limiting.

## 10. Persistent Queue Helps Survive Restarts

An in-memory queue loses data when the Collector process stops abruptly or the Pod is deleted. The Collector can use a storage extension such as file-backed storage to keep the queue on a durable volume.

Illustrative example:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage
      queue_size: 5000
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
~~~

For a persistent queue to actually survive Pod restarts, the storage directory must reside on a suitable volume, such as a PersistentVolumeClaim. If the directory sits only on the container's ephemeral filesystem, data will still be lost when the Pod is replaced.

A persistent queue increases durability, but does not guarantee exactly-once delivery. If the Collector restarts after the backend received a batch but before the queue recorded the acknowledgement, the batch may be resent. The backend may see duplicate data.

Test volume capacity, filesystem permissions, I/O speed, disk-full behavior, and Collector upgrades. Do not share a single queue directory across multiple replicas unless the component/storage supports sharing that way.

## 11. Partial Success Is Not a Whole-Batch Failure

Some OTLP responses can report partial success: the server accepted part of the data and rejected the rest. This is different from the entire request failing.

If the exporter resends the entire batch after partial success, already-accepted records may appear as duplicates. Follow OTLP semantics and exporter implementation behavior: process the rejected record count, log diagnostics, and do not blindly retry the whole batch.

Partial success is also a signal to investigate. The backend may be rejecting records due to limits, schema, invalid data, or policy. Retrying the same payload without fixing the cause rarely helps.

## 12. Retries Can Create Duplicate Delivery

Retries improve delivery likelihood, but do not create an exactly-once guarantee on their own. The following can happen:

1. The Collector sends a batch to the backend.
2. The backend stores the batch successfully.
3. The response is lost on the network.
4. The Collector does not know the backend stored it.
5. Upon timeout, the Collector resends the batch.
6. The backend receives the same data a second time.

This is why delivery semantics tend toward at-least-once when retrying sent batches with unknown acknowledgements. Actual behavior also depends on the queue, exporter, backend, and error handling.

To reduce duplicate impact:

- Avoid multiple ingest paths sending the same signal to the same backend.
- Monitor retries and timeouts to identify windows when duplicates may occur.
- Use Trace ID and Span ID to help identify duplicate spans if the backend supports it.
- Do not generate new IDs for the same span on each retry.
- Check the backend's deduplication capabilities; do not assume every backend supports it.
- Keep pipelines idempotent where possible.

Do not delete data just because two records share the same timestamp or span name; multiple valid operations can have identical values.

## 13. When Should Data Be Dropped?

Retries cannot continue forever. A batch may be dropped when:

- The retry budget or maximum elapsed time has expired.
- The queue is full and policy does not allow blocking the producer.
- The memory limiter rejects data to protect the Collector.
- The payload is invalid or the server permanently rejects records.
- The persistent queue disk runs out of space or cannot be written.
- The process is OOMKilled or the node is lost before data is durably stored.
- Shutdown exhausts the grace period before flush completes.
- Sampling or filters intentionally drop telemetry by policy.
- The backend continues rate-limiting beyond the allowed retry duration.

Drops must be observable. If a pipeline drops data without metric/log alerts, operations teams may believe the backend is receiving everything when telemetry is actually being lost.

Distinguish intentional drops, such as sampling or filters, from drops caused by infrastructure failures. These two cases require different dashboards and alerts.

## 14. Backpressure and Choosing Between Block or Drop

When the exporter is slow, the queue grows. The system must decide whether the producer waits, data is dropped, or the queue writes to storage.

| Strategy | Advantages | Risks |
|---|---|---|
| Bounded queue + drop | Keeps business path from blocking indefinitely | Loses telemetry when queue is full |
| Block producer | Reduces rate of data entering queue | Can pull telemetry latency into requests or stall the app |
| Persistent queue | Survives restarts and outages within storage limits | Costs I/O, requires volume and capacity management |
| Sampling/filter | Reduces load intentionally | Loses observability detail per policy |

For business applications, telemetry export should not block request threads indefinitely. Queues need clear bounds and policies. If choosing to block, understand which component blocks, the maximum duration, and the impact on request latency.

## 15. Batch Size Affects Retries and Memory

Larger batches reduce export calls, but make each request consume more memory and mean larger amounts of data may have to be retried on error. Smaller batches reduce request size, but increase request counts and overhead.

Factors to consider:

- Average and maximum payload size.
- Backend request size limits.
- Network MTU and proxy limits.
- Backend ingest rate and latency.
- Queue capacity.
- Memory allocated to the SDK/Collector.
- Retry rate and records per batch.

The Collector's `batch` processor can use timeout and batch size to balance throughput with latency. Set `send_batch_size` and `send_batch_max_size` according to the component's exact semantics; one field may be a trigger threshold while the other is a hard limit. Verify against your running version's documentation.

## 16. Shutdown and Telemetry Flush

When the JVM or Collector stops, data may remain in the batch processor or queue. Allocate time for flush and shutdown according to the lifecycle.

In a Java application managing the SDK directly:

- Call `forceFlush` when pending data must be exported before a stop point.
- Close providers/exporters properly in the lifecycle on application shutdown.
- Do not invoke shutdown concurrently from multiple hooks.
- Bound the wait time so shutdown does not hang indefinitely.
- Check whether the framework or Java Agent already owns the lifecycle to avoid closing a provider you do not own.

In Kubernetes:

- Set an appropriate `terminationGracePeriodSeconds`.
- Check whether a `preStop` hook reduces traffic or triggers flush per architecture.
- Ensure the Collector receives `SIGTERM` and has time to shut down.
- Persistent queues must be mounted on durable storage.
- Do not assume force flush means the backend has durably stored all data.

If the process receives `kill -9`, the node is lost, or the volume fails, no shutdown hook can guarantee a flush. This is a limit that should be reflected in reliability design.

## 17. Collector Outages and Buffers at Each Tier

A topology may have queues at the SDK, agent Collector, and gateway Collector. Each tier absorbs outages within its own scope:

~~~mermaid
flowchart LR
    A["Application"] --> Q1["SDK batch queue"]
    Q1 --> C1["Node / sidecar Collector"]
    C1 --> Q2["Agent sending queue"]
    Q2 --> C2["Gateway Collector"]
    C2 --> Q3["Gateway sending queue"]
    Q3 --> B["Backend"]
~~~

For example:

- Backend outage: the gateway queue holds data within the retry budget.
- Gateway outage: the agent queue can hold batches waiting for the gateway to recover.
- Agent outage: the SDK queue in the application can absorb part of a short interruption.
- Application restart: the SDK in-memory queue may be lost; Collector queues that already received data can still survive.

Do not simply add all queues into one number. Each tier has its own ingestion rate, capacity, retry budget, and failure modes. A full downstream queue can propagate pressure upstream.

## 18. Estimating Queue Capacity

A rough byte-based estimate for a queue:

\[
Q_{bytes} \approx R_{bytes/sec} \times T_{outage}
\]

Where:

- \(R_{bytes/sec}\) is the incoming telemetry rate after batching/compression if known.
- \(T_{outage}\) is the outage duration you want to absorb.
- \(Q_{bytes}\) is the required queue capacity before overhead and safety margins.

For example, if a Collector receives an average of 2 MB/s and needs to tolerate a 10-minute outage:

\[
2 \times 600 = 1200\text{ MB}
\]

This is only a payload estimate. Add overhead for queue structures, metadata, serialization, storage format, burst traffic, and safety margin. If `queue_size` is counted in requests rather than bytes, estimate the corresponding batch count and batch size.

Do not pick an arbitrary queue size. Measure actual throughput and inspect queue utilization during outage tests.

## 19. Monitoring Retries, Queues, and Dropped Telemetry

Monitor every export tier to know whether the pipeline is recovering or silently dropping data.

Metric groups to watch:

| Group | Contents |
|---|---|
| Queue occupancy | Pending items/bytes and queue utilization ratio |
| Enqueue failure | Failed attempts to put batches into the queue |
| Export attempts | Send attempts, retries, and successful batches |
| Export failures | Timeouts, connection errors, auth failures, and backend rejections |
| Dropped telemetry | Dropped spans, metric points, or log records |
| Retry duration | Time batches spend retrying |
| Export latency | Time to send one batch |
| Storage | Persistent queue size, disk usage, and write errors |
| Shutdown | Flush duration, timeouts, and remaining data on stop |

Exact metric names depend on the Collector, exporter, and SDK version. Check your deployment's self-observability metrics; do not copy metric names from another version without verifying.

Create alerts for nearly-full queues, enqueue failures, prolonged retries, exporter failures, and dropped data. An alert based solely on backend ingest may detect an incident too late.

## 20. Example Policies for Traces, Metrics, and Logs

Not all signals need the same retry budget. Traces for request investigation may need retention across short outages; metrics may be aggregated periodically; logs have large payloads and different retention needs.

| Signal | Considerations |
|---|---|
| Traces | Keep error or high-latency traces per sampling policy; queue must not lose context during retries |
| Metrics | Avoid prolonged queueing that makes data stale; consider temporality and aggregation intervals |
| Logs | Large payloads, may contain sensitive data; need size limits, redaction, and retention |
| Security/audit telemetry | May have higher durability requirements; design dedicated storage and delivery guarantees |

If audit telemetry is a compliance or business requirement, do not rely solely on an in-memory OTLP exporter queue. Define durable storage requirements, data-loss checks, and separate reconciliation mechanisms.

## 21. Testing Retry and Drop Policies

Before production, simulate failures to confirm proper behavior:

1. Shut down the backend briefly and recover; confirm the exporter retries.
2. Make the backend respond slower than the request timeout; observe retry counts and latency.
3. Return rate-limit or service-unavailable responses; check backoff and adherence to retry hints if present.
4. Return authentication or invalid-payload errors; confirm no infinite retries.
5. Fill the queue; verify drop or block behavior per policy.
6. Restart the Collector while the queue holds data; confirm persistent queue recovery if configured.
7. Cut the network after the backend receives the request but before acknowledgement; check duplicate delivery.
8. Return partial success; confirm the entire batch is not blindly resent.
9. Send `SIGTERM` while the queue is non-empty; measure flush and shutdown duration.
10. Fill the test disk; verify alerts and behavior when the persistent queue cannot write.
11. Generate burst load to test the memory limiter and queue sizing.
12. Confirm dropped telemetry has observable metrics/logs.

Test in an isolated environment with non-sensitive data. Do not cause outages or fill disks on production Collectors just to test retries.

## 22. Troubleshooting

| Symptom | Possible causes | Action |
|---|---|---|
| Continuous retries without success | Wrong endpoint, TLS, or auth | Check configuration and response errors; distinguish permanent from transient |
| Queue grows endlessly | Backend slower than ingest rate | Scale backend/exporter, intentionally shed load, or increase capacity with measurement |
| Queue full and telemetry dropped | Long retry budget or outage exceeds queue capacity | Check outage duration, queue size, and persistent storage |
| CPU spike after outage | Many exporters retrying at once | Use backoff/jitter and limit workers |
| Duplicate data reaches backend | Response lost after backend accepted batch | Check retry semantics and deduplication |
| Logs report partial success | Server rejected some records | Investigate rejected data; do not blindly retry the whole batch |
| Data lost on Pod restart | Memory-only queue or ephemeral volume | Configure persistent storage and test recovery |
| Prolonged shutdown | Flush waiting on exporter or oversized queue | Set deadlines and tune queue/timeouts |
| SDK drops spans despite healthy Collector | SDK batch queue full or slow exporter | Check BSP queue, batching, and export timeout |
| Collector receives no batches from agent | Upstream queue full or gateway endpoint error | Monitor each hop in the pipeline |

## 23. Export Reliability Design Checklist

- [ ] Classify retryable and permanent failures.
- [ ] Use appropriate exponential backoff and jitter.
- [ ] Configure maximum interval and maximum elapsed time.
- [ ] Separate request timeout from retry budget.
- [ ] Configure and monitor SDK batch queue and Collector sending queue separately.
- [ ] Bound queues and define full-queue policy.
- [ ] Use persistent queues on durable volumes if survival across restarts is needed.
- [ ] Understand partial success and avoid blindly retrying the entire batch.
- [ ] Accept potential duplicate delivery when acknowledgements are ambiguous.
- [ ] Do not let telemetry export block business requests indefinitely.
- [ ] Ensure graceful shutdown has a proper deadline and lifecycle.
- [ ] Maintain dashboards for retries, queues, exporter failures, and dropped data.
- [ ] Test outages, rate limits, timeouts, auth failures, disk full, and restarts.
- [ ] Define which signals may be dropped and which require higher durability.

## 24. Conclusion

Retries help exporters overcome transient failures, but are only effective alongside backoff, jitter, request timeouts, and a retry budget. Queues absorb bursts and short outages; SDK queues typically reside in memory, whereas the Collector can use persistent storage if properly configured. No queue or retry mechanism provides exactly-once delivery for every backend.

Distinguish transient errors from configuration/payload errors, monitor each queue layer, and define clearly when data must be dropped. Testing partial success, duplicate delivery, full queues, and shutdown shows how the pipeline actually behaves under failure. For Java/Spring Boot applications, keep exporters asynchronous and queues bounded so telemetry reliability never degrades the business processing path.
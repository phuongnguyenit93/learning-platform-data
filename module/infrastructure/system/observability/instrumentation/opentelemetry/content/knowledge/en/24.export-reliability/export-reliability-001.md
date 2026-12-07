# Potential Data Loss Points from SDK to Backend

A span, metric data point, or log record created in a Java/Spring Boot application does not mean that data has already appeared in the backend. Telemetry travels through multiple layers: instrumentation, sampler, SDK processor/reader, exporter, network, Collector receiver, processor, queue, downstream exporter, and storage system. Any layer can intentionally drop data, reject data, hold data for too long, or lose data when resources are exhausted or a process terminates abruptly.

Export path reliability needs to be evaluated end-to-end. Retries only help with certain transient errors; queues can only absorb bursts within limits; batching can reduce overhead but increases the amount of pending data; a persistent queue can preserve data across some restarts, but depends on the filesystem and configuration. No single option guarantees that telemetry is delivered exactly once across all failures.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Export Reliability chapter. The content traces the points where traces, metrics, and logs can be lost from the SDK to the backend, distinguishes intentional drops from unintentional loss, explains queues/retries/backpressure/shutdown, and establishes how to verify resilience.

## 1. Looking at the Full Telemetry Path

A common architecture consists of an application instrumented with the OpenTelemetry Java agent or SDK, sending OTLP to the Collector, and then the Collector exporting to the backend:

~~~mermaid
flowchart LR
    A["Instrumentation"] --> B["Sampler"]
    B --> C["SDK processor / reader"]
    C --> D["SDK exporter"]
    D --> E["Network"]
    E --> F["Collector receiver"]
    F --> G["Collector processors"]
    G --> H["Sending queue"]
    H --> I["Collector exporter"]
    I --> J["Backend ingest"]
    J --> K["Storage / query"]
~~~

Data can be lost at each stage:

| Stage | Possible causes | Signs to monitor |
|---|---|---|
| Instrumentation | Uninstrumented library, lost Context | Missing span/log correlation |
| Sampler | Span/trace dropped by policy | No trace even though the request ran |
| SDK processor | Queue full, process killed | Dropped spans/log records |
| SDK exporter | Timeout, retry expiry, configuration error | Export failures |
| Network | DNS, TLS, reset, partition | Connection errors, timeout |
| Collector receiver | Wrong protocol, message too large, receiver overloaded | Refused/failed data |
| Collector processor | Filter, sampling, transform, or memory pressure | Records dropped or modified |
| Collector queue | Queue full, storage error, or disk full | Enqueue failures, queue saturation |
| Collector exporter | Retry timeout expired, backend throttle | Send failures |
| Backend ingest | Quota, validation, tenant, or schema rejection | Rejected data |
| Backend storage | Retention, indexing, or ingestion pipeline error | Data cannot be queried |

Not every case of missing telemetry is data loss. Data may be intentionally sampled/filtered, waiting in a queue, delayed due to retries, or already received but not yet visible in queries. Determine the state before drawing conclusions.

## 2. Distinguishing Intentional Drops, Data Loss, and Delayed Data

These three states have different operational meanings:

- **Intentional drop:** a sampler, filter, or policy drops data by design.
- **Unintentional loss:** data was created but lost due to queue overflow, process crash, retry expiry, or rejection by the receiver/backend.
- **Delayed delivery:** data is still in a queue or being retried and will arrive later if the system recovers in time.

There is also **duplicate delivery**: the client does not know whether the previous request was recorded by the backend, retries, and the backend receives the same telemetry multiple times. Duplicates are not loss, but they can skew statistics or increase cost.

| State | Example | How to verify |
|---|---|---|
| Sampling | Trace dropped by head sampler | Check sampler decision and sampling rate |
| Filter | Collector drops health-check spans | Check filter policy and drop counters |
| Loss | SDK queue full | Check SDK dropped/export failure |
| Delay | Collector exporter is retrying | Check queue depth and retry metrics |
| Duplicate | Retry after timeout when backend already received the batch | Compare Trace ID/Span ID or record identity |
| Not visible yet | Backend ingest/index/query lag | Check ingest status and indexing lag |

A system with proper sampling policies can still lose data at the export layer. Do not use sampling to mask a failing exporter; measure the counts created, sampled, sent, and dropped separately.

## 3. Data Loss Points Before the Exporter: Instrumentation and Context

Before discussing the network, confirm that telemetry is actually being created.

Common causes:

- The Java agent does not instrument the library or framework version in use.
- Manual instrumentation does not create spans for critical operations.
- Async tasks do not propagate OpenTelemetry Context.
- The log bridge/appender is not configured, so the logging framework does not enter the Logs pipeline.
- Metric instruments are not recorded or the MetricReader has not collected them.
- Exception paths skip the emit code or end spans with the wrong lifecycle.

For traces, lost Context can leave child spans unattached to the parent trace. For logs, records may still be emitted but lack Trace ID/Span ID. This is a correlation error, not necessarily an exporter error.

Verify the telemetry source using a request with a canary ID in a test environment. Confirm the span/log/metric appears at the SDK or Collector receiver before investigating the backend.

## 4. Sampling Is an Intentional Data Drop Point

The sampler decides which spans/traces are recorded and exported. Head sampling in the SDK typically makes the decision when a span starts; if the trace is dropped, that span's data may not be passed to the exporter.

Java SDK configuration example:

~~~java
SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSampler(
            Sampler.parentBased(
                Sampler.traceIdRatioBased(0.10)
            )
        )
        .addSpanProcessor(
            BatchSpanProcessor.builder(exporter).build()
        )
        .build();
~~~

The example selects roughly 10% of traces by ratio while respecting the parent's sampling decision. This is an illustrative example; the policy should be based on traffic, diagnostic goals, and backend budget.

### 4.1 Head Sampling and Tail Sampling

- Head sampling decides early at the SDK, reducing the number of spans that need to be stored and sent.
- Tail sampling decides after the Collector has received a trace's spans within a wait window, allowing it to keep error or slow traces by policy.

Tail sampling can only decide on the data the Collector actually receives. If some spans were lost on the way from the SDK to the Collector, the trace may be incomplete. When using multiple tail-sampling Collector instances, trace-aware routing is required so that spans with the same Trace ID reach the same decision point.

### 4.2 Do Not Confuse Sampling with Exporter Failure

Sampling reduces telemetry by policy; exporter failure reduces telemetry relative to what the sampler decided to keep. Both ratios must be observed separately.

Do not set the sampler to `always_off` or lower the sampling rate just to reduce queue pressure without recording the policy change. Doing so reduces diagnostic capability and masks the root cause.

## 5. SDK Processor and Queue in Java Applications

BatchSpanProcessor holds ended spans in a queue before sending them in batches. The queue is bounded; when the producer creates spans faster than the exporter sends them and the queue fills up, the SDK may drop new spans. The queue in the SDK is typically in process memory, not durable storage.

Configuration example:

~~~java
BatchSpanProcessor spanProcessor =
    BatchSpanProcessor.builder(otlpSpanExporter)
        .setMaxQueueSize(2048)
        .setMaxExportBatchSize(256)
        .setScheduleDelay(5, TimeUnit.SECONDS)
        .setExporterTimeout(10, TimeUnit.SECONDS)
        .build();
~~~

Commonly used parameters:

| Parameter | Meaning | Impact |
|---|---|---|
| Max queue size | Maximum number of spans waiting for export | Larger queues absorb bursts but use more heap |
| Max export batch size | Maximum number of spans in one batch | Larger batches reduce request count but increase payload |
| Schedule delay | Maximum wait before exporting a batch | Longer delays increase latency |
| Exporter timeout | Export time limit | Too short causes failures; too long holds resources |

Method names and units must match the OpenTelemetry Java SDK version. Logs have a separate BatchLogRecordProcessor; metrics typically use a periodic MetricReader. Do not assume that `OTEL_BSP_*` settings for traces apply to logs or metrics.

### 5.1 Queue Full

When the Collector or backend stops accepting data, the SDK exporter may fail and BatchSpanProcessor continues accumulating spans until the queue reaches its limit. At that point:

- New spans may be dropped.
- Heap may grow with queue size and payload.
- Export latency and failures increase.
- When the backend recovers, the queue may take time to drain.

Increasing the queue only helps absorb short interruptions. If the average telemetry creation rate remains higher than the export rate, the queue will keep filling up. You need to address throughput, sampling, payload size, or downstream capacity.

## 6. SDK-Side Exporter Retries and Timeouts

The exporter can encounter transient errors such as UNAVAILABLE, timeouts, or server throttling. OTLP defines retry behavior for retryable errors; the SDK implementation and configuration determine the details of backoff, retry window, and timeout. Not every error should be retried.

| Error | Common interpretation | Action |
|---|---|---|
| UNAVAILABLE | Receiver/backend temporarily unavailable | Retry with backoff |
| DEADLINE_EXCEEDED | Request exceeded deadline | Check latency, timeout, and capacity |
| RESOURCE_EXHAUSTED | Quota or message/resource limit | Distinguish rate limit from oversized message |
| UNAUTHENTICATED / PERMISSION_DENIED | Invalid credentials or permissions | Fix authentication/authorization |
| INVALID_ARGUMENT | Invalid payload or configuration | Fix data/configuration, do not retry indefinitely |
| DNS/TLS error | Endpoint or trust chain error | Fix network/certificate |

Retries can help overcome transient errors but do not provide an exactly-once guarantee. If the backend already received the batch but the response was lost on the network, the client may retry the same batch. The backend may see duplicates depending on semantics and deduplication capabilities.

### 6.1 Exponential Backoff and Retry Limits

Backoff increases the interval between retries, helping avoid a request storm right as the backend recovers. Retries need an appropriate time or attempt limit. If the retry window expires, the batch may be dropped and the SDK continues with new data.

Do not configure infinite retries if the queue is bounded. Keeping the queue occupied for too long can cause new telemetry to be dropped and prolong recovery.

### 6.2 Retries Cannot Fix Permanent Errors

Errors such as a wrong endpoint, untrusted certificate, expired token, oversized message, or invalid payload will continue to fail unless the underlying condition changes. Check status codes and error details before increasing retries.

## 7. Network and the Collector's OTLP Receiver

After the SDK exporter, data travels over the network to the OTLP receiver. Possible failure points:

- DNS cannot resolve the service name.
- Network policy or firewall blocks the port.
- The receiver binds to loopback instead of the interface accessed by the application.
- Mismatched gRPC/HTTP protocol or port.
- Expired TLS certificate, hostname mismatch, or missing CA.
- HTTP proxy/gateway limits request body size.
- gRPC receiver rejects oversized messages.
- Receiver overloaded or restarting.

Java agent example sending via gRPC:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_TIMEOUT=10000
~~~

OTLP/HTTP Protobuf typically uses port 4318 and the corresponding signal path. Verify the endpoint and protocol against the actual exporter in use.

### 7.1 Receiver Rejects Data

HTTP 413 or gRPC RESOURCE_EXHAUSTED can indicate a body or message size limit. HTTP 429 or RESOURCE_EXHAUSTED can also indicate throttling/quota. Check the response message, receiver logs, and configuration to distinguish them.

If the receiver rejects a request, the exporter may retry according to status and policy. Oversized payloads usually do not shrink on retry; you need to reduce the batch or payload, or adjust the limit in a controlled manner.

### 7.2 Receiver Acceptance Does Not Mean Backend Acceptance

A successful response from the Collector receiver only confirms that the request was accepted by the receiver at that hop. Data can still be dropped by a processor or fail at a downstream exporter. Monitor each stage and verify final delivery at the backend.

## 8. Processors Can Drop or Modify Data

After the receiver, processors can drop or transform telemetry:

- Filter processor drops spans/metrics/logs based on conditions.
- Tail sampling keeps or drops entire traces by policy.
- Transform processor can modify bodies/attributes or encounter OTTL errors.
- Attributes/redaction processor can remove fields.
- Memory limiter can apply backpressure or refuse data under high memory pressure.
- Routing can send records to another branch or the default branch.
- Connectors can convert signals and change record counts.

Distinguish expected transformations from data loss. For example, spanmetrics converts a set of spans into metric data points, so the output count does not equal the input span count. A filter dropping health checks is intentional; an incorrect filter expression may drop more than intended.

### 8.1 Error Mode and Unprocessed Data

If an OTTL statement fails, the error mode determines whether the processor continues, ignores the error, or propagates it. For sensitive data, ignoring errors may let unsanitized records proceed to the exporter. For telemetry requiring protection, a fail-closed design may be more appropriate, though it can also drop records when a rule fails.

Test both success paths and data type error paths. Monitor transform errors and verify output using fixtures.

## 9. Collector Exporter Queue and Retry

Collector exporters typically have a sending queue and `retry_on_failure`. The queue decouples receiver speed from backend speed; retries resend data on transient errors.

Illustrative configuration example:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 5000
      storage: file_storage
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

This configuration illustrates a persistent sending queue using `file_storage`. Fields and support levels depend on the exporter helper, Collector distribution, and version. Check the config reference for the exact component. Some exporters have different queue/retry implementations or do not support all options.

### 9.1 In-Memory Queue and Persistent Queue

| Queue type | Advantages | Risks/limits |
|---|---|---|
| In-memory | Simple, fast | Pending data lost when the process or container is killed |
| Persistent queue | Can recover data written to storage after restart | Depends on disk, filesystem, permissions, capacity, and write behavior |
| No queue | Low memory/storage overhead | Slow/failing backend can cause immediate export failure |

A persistent queue is not an infinite backup. Disk full, lost volume, corruption, wrong permissions, or misconfigured queue settings can still cause data loss. Verify that the volume persists across container replacement and is mounted at the right path.

### 9.2 Queue Size and Disk Budget

A larger queue increases the ability to absorb short outages, but must be sized based on throughput and expected outage duration. Rough estimate:

\[
	\text{Required capacity} \approx
	\text{incoming data rate} \times \text{outage duration}
\]

If measured in bytes/second, capacity is in bytes; if measured in requests/second, capacity is the number of requests. In practice, add headroom for bursts, variable payload sizes, and storage overhead.

Do not just increase `queue_size` without monitoring disk usage, queue utilization, and post-recovery drain time.

## 10. Backpressure: When Downstream Is Slower Than Upstream

Backpressure occurs when the incoming data rate exceeds the downstream layer's processing/export capacity. The queue grows until it reaches its limit. At that point, the system must refuse, drop, or slow down upstream depending on the mechanism.

~~~mermaid
flowchart TD
    A["SDK creates telemetry"] --> B["Collector receiver"]
    B --> C["Processor"]
    C --> D["Exporter queue"]
    D --> E{"Queue has space?"}
    E -->|Yes| F["Send to backend"]
    E -->|No| G["Retry / refuse / drop per mechanism"]
    F --> H["Queue drain"]
    G --> I["Monitor loss and backpressure"]
~~~

Some ways to reduce backpressure:

- Increase backend or Collector exporter capacity.
- Reduce unnecessary payload.
- Tune batch size and number of consumers.
- Choose sampling aligned with observability goals.
- Increase queue size if sufficient memory/disk is available and short outages are the cause.
- Scale the Collector in a way that preserves required routing/trace affinity.

Do not increase queue, batch, consumers, and retry window simultaneously without measuring. Those changes can cause sudden spikes in memory, disk, or backend load when the system recovers.

### 10.1 Queue Drain After an Outage

When the backend recovers, the Collector must send the backlog alongside new telemetry. If the drain rate is only slightly higher than the incoming rate, the queue will take a long time to return to normal. If increased too aggressively, the backend may become overloaded again.

Monitor:
- Queue utilization/depth.
- Enqueue failures.
- Export request duration and failures.
- Retry count.
- Collector memory/disk.
- Backend ingest latency and rejections.
- Time for the queue to return to normal levels.

## 11. Shutdown, Restart, and Flushing Pending Data

An application can exit while the SDK still has spans or log records in its batch queue. If the process is killed immediately, data in memory can be lost. The Collector can also be terminated while its exporter queue has not yet drained.

In the Java SDK, call `forceFlush()` or `shutdown()` according to the lifecycle to instruct processors/exporters to push pending data. Example:

~~~java
SdkTracerProvider tracerProvider = /* configured provider */;

// During controlled application shutdown:
tracerProvider.forceFlush().join(10, TimeUnit.SECONDS);
tracerProvider.shutdown().join(10, TimeUnit.SECONDS);
~~~

The specific API returning `CompletableResultCode` and timeout overloads may vary by version. In Spring Boot, manage the provider as a bean with a shutdown lifecycle; avoid creating multiple providers or closing the provider before in-flight requests finish.

### 11.1 Flush Is Not an Absolute Guarantee

Force flush is a request to flush managed processors/exporters; it cannot guarantee the backend has durably stored the data if:
- The network is disconnected.
- Export times out.
- The backend has received but not yet committed the data.
- The queue is full or the exporter already dropped the batch.
- The process receives `kill -9` before the flush completes.
- The orchestrator's shutdown deadline is shorter than the drain time.

Configure an appropriate termination grace period, stop accepting new requests, wait for in-flight requests, force flush/shutdown the SDK, and give the Collector enough time to drain its queue.

### 11.2 Kubernetes Termination

When a pod is terminated:
1. Readiness transitions to not-ready to reduce new traffic.
2. The application stops accepting new work.
3. In-flight requests complete or time out.
4. Flush/shutdown the telemetry SDK.
5. The Collector sidecar/agent needs enough time to flush its queue.
6. The container terminates before the termination grace period expires.

If the application and Collector run in separate containers, the shutdown order must be designed around the platform lifecycle. Do not assume the sidecar always outlives the app container or vice versa; test the behavior of your runtime/orchestrator.

## 12. At-Least-Once, Best-Effort, and Exactly-Once

In distributed telemetry systems, retries can create duplicates when the outcome of the previous send is unknown. Queues and persistence improve redelivery probability, but do not automatically create exactly-once semantics.

- **Best-effort:** prioritizes low overhead; data may be lost on errors or shutdown.
- **At-least-once tendency:** retries and durable queues attempt redelivery until success or policy expiry; duplicates may occur.
- **Exactly-once:** requires end-to-end deduplication/idempotency and transactional semantics; this is not provided by default by OTLP/Collector.

Do not interpret a successful response at the receiver as a commitment that the backend has durably persisted the data. Clearly define what each stage acknowledges and the limits of that acknowledgement.

### 12.1 Duplicates After Retry

A scenario:
1. The Collector sends a batch to the backend.
2. The backend writes the batch successfully.
3. The response is lost on the network.
4. The Collector does not know whether the backend committed and retries.
5. The backend may receive the batch a second time.

The backend may or may not deduplicate by record identity; this depends on the product and pipeline. When counting logs/metrics or calculating billing, know how the backend handles duplicates.

## 13. Reliability Differences Across Traces, Metrics, and Logs

The three signals have different characteristics and consequences of data loss.

| Signal | Key points | Consequences of loss |
|---|---|---|
| Traces | Sampling, span queue, trace affinity, partial traces | Loss of cross-service request visibility |
| Metrics | Collection interval, temporality, aggregation, cardinality | Missing data points or gaps in time series |
| Logs | Log bridge, batch processor, body size, severity/context | Missing events or loss of detailed error evidence |

### 13.1 Traces

A trace can be partially missing if some spans are dropped or routed to a different Collector. Tail sampling requires trace completeness; misrouting can cause inaccurate decisions. Check span counts per trace, dropped spans, and sampling policy.

### 13.2 Metrics

The Metrics SDK typically exports on a MetricReader interval. When an export fails, how data is retained or reflected in the next collection depends on the reader, exporter, and temporality. Do not assume every metric point is replayed like spans in BatchSpanProcessor.

Check:
- Collection/export interval.
- Export failures.
- Cumulative vs. delta temporality.
- Backend ingest gaps.
- Cardinality/series limits.
- Histogram aggregation and bucket consistency.

### 13.3 Logs

Logs can come from the OpenTelemetry Logs API or an SLF4J/Logback/Log4j bridge/appender. If the bridge is not configured, logs never enter the OTLP pipeline. BatchLogRecordProcessor has its own queue/lifecycle. Check dropped records, appender errors, body size, and shutdown flush.

## 14. Monitoring the Telemetry Export Path Itself

Reliability cannot be evaluated without observing the exporter and Collector. Monitor both business telemetry and the pipeline's own internal telemetry.

Useful indicators:
- Number of spans/log records/data points created or received.
- Number of spans/log records dropped at the SDK processor.
- Exporter success/failure count.
- Export duration and retry count.
- SDK/Collector queue utilization and enqueue failures.
- Collector receiver accepted/refused data.
- Collector processor errors/dropped records.
- Collector exporter send failures and queue depth.
- Collector memory, CPU, disk, and storage errors.
- Backend ingest/rejection/indexing lag.

Specific metric names may vary by SDK, Collector version, and exporter helper. Use the internal telemetry of your current deployment, and check the corresponding component documentation and dashboards.

### 14.1 Symptom- and Trend-Based Alerts

Useful alerts:
- Export failures increasing continuously.
- Queue utilization above threshold for a sustained period.
- Dropped spans/log records increasing.
- Collector refused data.
- Retry age or oldest queued item exceeding SLA.
- Backend rejections/429s increasing.
- Persistent queue disk nearly full.
- Telemetry volume dropping suddenly while request rate does not drop.

Do not alert only when the queue hits 100%. Early alerts on queue growth trends help you act before overflow occurs.

## 15. Testing Resilience

Reliability must be tested with fault injection in test/staging environments, not just on the happy path.

| Test | How to inject fault | Expected observations |
|---|---|---|
| Collector unavailable | Temporarily stop receiver | SDK retry/queue, dropped telemetry |
| Backend unavailable | Block downstream endpoint | Collector queue/retry and post-recovery drain |
| Network partition | Block connection between app and Collector | Export failures, queue saturation |
| Slow backend | Throttle receive rate | Backpressure and queue growth |
| Receiver size limit | Send batch larger than limit | RESOURCE_EXHAUSTED/413 and handling |
| Queue full | Generate load above throughput | Enqueue failure/drop metrics |
| Process restart | Restart Collector with memory/persistent queue | Data difference after restart |
| Abrupt termination | Kill process during export | Amount of data lost vs. graceful shutdown |
| Disk full | Exhaust persistent queue storage in test env | Storage error and exporter behavior |
| Invalid credentials | Revoke token or certificate | Authentication failure, retry behavior |

### 15.1 Measuring Loss with a Canary Sequence

Emit a canary sequence with unique IDs in tests, e.g., `otel-reliability-0001` through `otel-reliability-1000`. Record how many IDs were emitted, how many were received by the Collector, and how many were stored by the backend.

After each fault:
- Calculate missing IDs.
- Count duplicate IDs.
- Determine arrival delay.
- Compare results between memory queue and persistent queue.
- Record errors and queue metrics at the same timestamps.

Do not use real sensitive data for fault tests. Canaries should be identifiable synthetic records without tokens or personal information.

## 16. Designing Layered Reliability

A practical strategy places protection at multiple layers:

1. Instrumentation creates telemetry accurately and preserves Context.
2. Sampling policy is intentional and measured separately.
3. SDK batch queue is sized for short bursts.
4. Exporter timeout/retry fits transient errors.
5. Network/TLS is stable and endpoint is correct.
6. Collector receiver has appropriate capacity and message limits.
7. Processors do not drop outside of policy.
8. Collector exporter queue/retry is configured.
9. Persistent queue uses durable storage if restart recovery is required.
10. Backend has appropriate ingest capacity, quota, and retention.
11. Shutdown lifecycle allows flush and drain.
12. Internal telemetry/alerts detect queue growth and data loss.

No queue/retry configuration can replace controlling telemetry volume. If data is produced faster than processing capacity over a sustained period, the system will eventually have to throttle or drop.

## 17. Checklist for Evaluating an Export Path

### Application and SDK
- [ ] Instrumentation emits the right signals.
- [ ] Sampling policy is documented and measured separately.
- [ ] Batch processor/reader has appropriate queue and interval settings.
- [ ] Exporter endpoint, protocol, TLS, and credentials are correct.
- [ ] Retry/timeout behavior is understood for the SDK version.
- [ ] Dropped spans/log records are observed.
- [ ] Shutdown/forceFlush has enough time to complete.

### Collector
- [ ] Receiver accepted/refused data is monitored.
- [ ] Processor drops/filters/sampling follow policy.
- [ ] Batch/memory limiter does not cause unintended drops.
- [ ] Exporter queue and retry have clear limits.
- [ ] Persistent queue has volume, permissions, and disk alerts.
- [ ] Backend endpoint and credentials are valid.
- [ ] Post-outage queue drain is measured.

### Backend and End-to-End
- [ ] Ingest quota and rate limits are known.
- [ ] Rejected data and indexing lag are monitored.
- [ ] Duplicate semantics are understood.
- [ ] Retention is sufficient for operational goals.
- [ ] Fault injection verifies loss/delay/duplicates.
- [ ] Canary exists to measure missing data.
- [ ] Telemetry delivery SLA/SLO is defined.

Telemetry data can be lost before reaching the backend at the sampler, SDK queue, exporter, network, Collector receiver, processor, sending queue, or backend ingest. Retries and queues improve resilience but have limits; in-memory queues lose data when a process stops abruptly, persistent queues depend on storage, and retries can create duplicates when the outcome of the previous send is unknown. To evaluate reliability, measure each stage, distinguish intentional drops from loss and delay, and test graceful shutdown and fault injection with canaries to know exactly which data reaches the backend, which data is lost, and why.
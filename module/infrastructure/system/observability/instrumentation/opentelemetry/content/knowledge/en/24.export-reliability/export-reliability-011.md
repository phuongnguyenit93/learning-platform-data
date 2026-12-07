# Testing Recovery After Network Loss or Collector Restart

An OpenTelemetry pipeline has multiple data transmission boundaries: a Java/Spring Boot application sends telemetry to the Collector, and the Collector processes and forwards it to the backend. Network loss, backend overload, or Collector restarts can delay, lose, or duplicate data. To test recovery capability, you need to know where data resides, which queues have persistent state, how long retries last, and which component acknowledges receipt.

On the JVM side, `BatchSpanProcessor` and similar processors hold data in memory. The OTLP exporter can retry some transient errors, yet the SDK queue is not a durable queue across abrupt JVM stops. On the Collector side, the sending queue can use memory or a storage extension such as **file_storage**; when properly configured and backed by a volume, enqueued data can survive Collector restarts. A persistent queue does not protect data still inside the SDK, sitting in processor buffers, or not yet written to storage.

This lesson explains potential data-loss points, retries and queues at each hop, configuring a persistent sending queue, graceful shutdown, behavior during Collector restarts/scaling, differences across traces/metrics/logs, and a fault-injection procedure to verify data recovery after incidents.

## Map of Reliability Boundaries

~~~mermaid
flowchart LR
    A["Spring Boot JVM"] --> B["SDK batch / metric reader"]
    B --> C["OTLP exporter"]
    C --> D["Collector receiver"]
    D --> E["Processors / batch"]
    E --> F["Sending queue"]
    F --> G["Backend exporter"]
    G --> H["Telemetry backend"]
    F -. "persistent storage if configured" .-> I["Disk / PVC"]
~~~

Each hop has its own data retention mechanism and acknowledgement behavior:

| Stage | Common mechanism | On process stop or disconnect |
|---|---|---|
| Instrumentation → SDK processor | In-JVM queue or buffer | Lost if JVM crashes or is killed before flush |
| SDK → Collector | OTLP exporter, timeout, and retry | Retries are bounded; SDK queue remains finite and in memory |
| Collector receiver → processor | In-flight data and batch buffers | Buffers not yet sent to the exporter queue can be lost on Collector crash |
| Collector exporter queue | In-memory queue or persistent queue | In-memory queue is lost on process stop; persistent queue can recover from storage |
| Collector → backend | Retry/backoff, queue, and timeout | Can retry on transient backend errors; retry expiry or full queue can lose data |
| Backend ingest → storage | ACK and backend storage engine | Collector only knows what the endpoint returns; verify actual backend ingest |

No single retry setting guarantees all data is delivered exactly once. If the backend received a request but the response was lost on the network, the exporter may resend the request. Systems must accept possible duplicates and rely on trace/span identities, metric timestamps, or backend deduplication mechanisms when appropriate.

## Distinguishing Transient Errors and Non-Retryable Errors

Exporters generally retry errors considered transient, such as an unavailable or overloaded backend. Authentication errors, misconfigurations, or invalid payloads require fixing the root cause; continuous retries will not make an invalid request valid.

| Error | Examples | Action |
|---|---|---|
| Network unavailable | DNS error, connection refused, route lost | Retry with backoff; check DNS, network policies, and endpoint |
| Timeout | Slow backend response or packet loss | Check latency, batch size, timeout, and capacity |
| Backend temporarily down | HTTP 503, gRPC UNAVAILABLE | Retry within configured limits and monitor queue |
| Overload/rate limit | HTTP 429, gRPC RESOURCE_EXHAUSTED | Slow down, scale capacity, or adjust retry/backoff |
| Authentication | HTTP 401/403, UNAUTHENTICATED | Fix token, certificate, headers, or permissions |
| Invalid request | HTTP 400, INVALID_ARGUMENT | Fix schema, attributes, or version compatibility |
| Partial success | Response reports some records rejected | Check rejected count and reason; do not treat as a transport error to retry everything |

Retries can occur at both the SDK exporter and the Collector exporter. These two layers protect two different connections: JVM to Collector and Collector to backend. If the Collector keeps receiving data from the JVM while the backend loses connectivity, a persistent queue in the Collector can preserve enqueued data while the JVM continues sending normally.

## Queues on the Java/Spring Boot Side

For traces, `BatchSpanProcessor` groups spans into an in-memory queue and sends them in batches. Common limits to watch include:

- `maxQueueSize`: maximum pending spans.
- `maxExportBatchSize`: maximum spans in a single export.
- `scheduleDelay`: wait interval before a scheduled export.
- `exportTimeout`: maximum time waiting for one export.

OpenTelemetry Java Agent/SDK can configure `BatchSpanProcessor` values via environment variables or system properties, for example:

~~~bash
OTEL_BSP_MAX_QUEUE_SIZE=8192
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=1024
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=30000
OTEL_EXPORTER_OTLP_TIMEOUT=10000
~~~

Variable names and units must be verified against your Java Agent/SDK version. Example values merely show how to adjust queues and timeouts; enlarging the queue raises JVM memory usage and does not turn it into durable storage.

When the Collector is unreachable, the OTLP exporter retries retryable errors per exporter policy. If the outage drags on, `BatchSpanProcessor`'s queue can fill up and new spans may be dropped. Once the exporter returns a final failure, `BatchSpanProcessor` is not a persistent storage queue that retains that batch indefinitely. If the JVM is killed abruptly, all spans in the memory queue can be lost.

Metrics are usually exported periodically via `PeriodicMetricReader` or Micrometer's `MeterRegistry`/exporter. Do not assume metrics share the same queue and behavior as `BatchSpanProcessor`. When an export fails, inspect the specific reader/exporter, interval, timeout, temporality, and aggregation state. Logs use `BatchLogRecordProcessor` if the application routes log events into the OpenTelemetry Logs pipeline; log queues also have their own bounds.

In Spring Boot using Micrometer Tracing with the OTel bridge, identify whether the SDK/provider is managed by Spring Boot, the bridge, or the Java Agent. Never create a second SDK just to enlarge queues or flush; configure the component that actually owns the provider.

## Queues and Retries on the Collector Side

The Collector exporter helper can use a sending queue and retry policy. If only the default in-memory queue is enabled, it decouples arrival rate from send rate, but does not preserve data across process restarts.

To get a persistent queue, use a storage extension and attach it to the sending queue. Illustrative example with an OTLP/HTTP exporter:

~~~yaml
extensions:
  file_storage/queue:
    directory: /var/lib/otelcol/queue

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlphttp/backend:
    endpoint: https://telemetry.example.net
    sending_queue:
      enabled: true
      storage: file_storage/queue
      queue_size: 10000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  extensions: [file_storage/queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/backend]
~~~

This is a sample configuration to cross-check against your actual Collector distribution/version. `file_storage/queue` must be declared in `extensions` and enabled in `service.extensions`; `sending_queue.storage` references that exact extension ID. `queue_size` and queue options may have different semantics or units depending on the exporter helper version; check component docs before sizing capacity.

`max_elapsed_time` bounds how long the exporter keeps retrying a request. With a finite cap as shown, requests can be removed from the queue if the backend fails to recover within that window. Setting a very long or unlimited duration also carries risk: the queue can fill up, disk usage can hit its limit, and the Collector stops accepting new data. Choose the duration based on recovery objectives, disk capacity, and the backend's ability to handle backlog.

### Persistent Queues Need Durable Storage

`file_storage` writes the queue to a directory on the filesystem. For data to survive pod/container replacement:

- Mount the storage directory onto a persistent volume or disk outliving the container.
- Ensure the Collector has read/write permissions and spare capacity.
- Use a separate, stable path per Collector instance.
- Never allow multiple Collector processes to write into the same storage directory unless the component supports that model.
- Protect disks containing telemetry per encryption, access, and retention policies.
- Verify backup, restore, and Collector upgrade procedures against version guidance.

If storage sits on a container's ephemeral filesystem, the queue may survive a process restart within the same container, yet be lost when the container is recreated or moved to another node. A persistent queue also does not protect data prior to enqueueing, or if the disk fails, runs out of space, or cannot mount.

Capacity estimates should use actual serialized data rates, not just span counts. Rough calculation:

\[
\text{Disk needed} \approx \text{Bytes/second} \times \text{Outage duration} \times \text{Safety factor}
\]

For example, if an exporter outputs roughly 2 MB/second and needs to tolerate a 15-minute outage, raw payload is roughly 1.8 GB before overhead, metadata, compaction, and safety margin. Measure queue growth in staging to pick volume size and queue limits. When multiple signals or exporters have separate queues, sum capacity across all queues.

## Batch Processor and Pending Data Locations

The Collector's `batch` processor groups records before passing them to the exporter. A batch sitting in processor memory has not necessarily been written to the persistent sending queue yet. If the Collector crashes right then, the batch buffer can be lost. Therefore, distinguish:

1. Records accepted by the receiver.
2. Records sitting in processors or batch buffers.
3. Records accepted by the exporter queue.
4. Records written to persistent storage.
5. Backend returning an acknowledgement.

A persistent sending queue only improves durability from the moment a record is durably written into queue storage. It does not create an end-to-end transaction from JVM to backend. Reducing batch size can shrink data held in processor buffers, though overly small batches increase request counts and overhead. Pick batch timeout/size through real load testing.

## Recovery When Network Fails Between Application and Collector

When the JVM cannot reach the Collector:

- The SDK exporter retries transient errors within supported policies.
- `BatchSpanProcessor` keeps holding spans in its memory queue until full or pulled for export.
- The SDK queue is bounded; the application can lose telemetry on long outages or JVM stops.
- The Collector's persistent queue cannot help yet because records have not reached the Collector.

Measures:

- Place a Collector agent/sidecar close to the application to reduce network dependence between services and gateways.
- Keep timeouts and retries reasonable; avoid letting exporters retry so long they block shutdown.
- Size queues based on traffic, tolerable outage duration, and JVM heap.
- Monitor export failures, queue saturation, and dropped spans/logs.
- If longer outage tolerance is required, consider an agent tier with durable storage near the application, after evaluating its components and semantics.

Do not treat increasing `OTEL_BSP_MAX_QUEUE_SIZE` as a durability solution. That queue lives in heap; JVM crashes, OOM kills, or node power loss will still wipe unexported data.

## Recovery When the Collector Loses Connectivity to the Backend

When the Collector still receives OTLP but cannot reach the backend:

1. The receiver keeps accepting telemetry while Collector capacity remains.
2. Processors pass batches to the exporter.
3. The sending queue accumulates pending requests.
4. The exporter retries transient errors with backoff.
5. When the backend recovers, the exporter drains the backlog based on consumer speed and target capacity.

During backlog drain, outbound traffic can exceed normal new traffic. If the backend lacks capacity, the queue will keep growing or hit rate limits again. Monitor queue size, queue capacity, retries, and send latency; throttle speed or scale backend capacity if needed.

If the queue fills up, behavior can be blocking or rejecting enqueues depending on configuration and version. The receiver may then return errors to the application, triggering SDK retries and creating backpressure. Check `block_on_overflow`, queue sizing, and exporter helper docs for your running version; do not assume queues expand automatically.

Queue capacity is also not synonymous with free disk space. The queue can hit its request-count limit before the volume fills, or the volume can fill due to other files before the queue hits its cap. Monitor queue size, queue capacity, and free filesystem space together.

## Recovery After Collector Restart

There are three distinct cases:

| Scenario | What data can survive | What to verify |
|---|---|---|
| Normal Collector restart, in-memory queue | In-RAM queue is lost | Whether graceful shutdown flushed in-flight items |
| Collector restart with `file_storage` queue on durable disk | Requests written to persistent queue can be reloaded | Storage extension enabled, exact directory and volume intact |
| Pod recreated on another node, ephemeral filesystem | Queue on container filesystem can be lost | Whether storage has a durable PVC/disk that reattaches |

When the Collector receives `SIGTERM`, the runtime gets a chance to stop receivers, complete or flush in-flight data, and close components per lifecycle. Shutdown duration must be long enough for these actions. On `SIGKILL`, OOM kill, or node power loss, graceful flush has no guarantee.

A persistent queue can recover requests that were durably written. Records still in receivers, processor buffers, batch buffers, or in-flight requests not yet committed to the queue can be lost or resent depending on timing and retry mechanisms. Therefore, test both graceful restarts and abrupt crashes.

## Graceful Shutdown in Kubernetes and Spring Boot

Kubernetes sends a termination signal and waits for `terminationGracePeriodSeconds` before forcibly stopping containers. This window must cover:

- Application stopping new requests and finishing in-flight requests.
- SDK flushing span/log batches and closing providers per lifecycle.
- Collector stopping ingestion, processing pending work, and closing exporters.
- Sidecar/agent completing transmission if shutdown ordering is coordinated.

Pod wait-time configuration example:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
~~~

60 seconds is only an example; pick a value based on flush/export times and backlog size. If using Spring Boot graceful server shutdown:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

Graceful HTTP shutdown gives application requests time to finish. It does not prove all telemetry providers flushed successfully. For self-managed SDKs, call `forceFlush`/close in the lifecycle and await results within a timeout. With the Java Agent or auto-configuration, let the owning integration manage shutdown; avoid creating a second provider.

When using a sidecar Collector, check the stop order between application and sidecar. Stopping the application before the Collector stops accepting data gives the SDK a chance to flush. However, Kubernetes termination should not be treated as a strict ordering guarantee across multiple containers; design readiness, `preStop`, and grace periods around your actual deployment.

## Recovery Differences Across Traces, Metrics, and Logs

Signals behave differently when data is lost:

| Signal | Common buffer/aggregation | Risks during outage |
|---|---|---|
| Traces | Spans grouped in `BatchSpanProcessor`; sampling occurs before export | Spans dropped by sampling cannot recover; full queue or JVM crash loses unexported spans |
| Metrics | `MetricReader` collects aggregations on interval; data points have temporality | A failed export can lose a delta interval; a later cumulative point may still reflect the total if the stream continues and backend handles resets properly |
| Logs | `BatchLogRecordProcessor` or separate appender/bridge | Full log queue or disconnected OTel logging pipeline loses records; stdout/file pipelines have separate lifecycles |

For delta metrics, missing an export interval can lose the change over that interval without a replay mechanism. For cumulative metrics, a later point can carry the cumulative sum from `start time`, but only if the stream stayed alive and the backend handles start time/reset semantics properly. Do not assume metrics self-heal completely after outages.

Sampling also affects trace verification. Head sampling can drop spans before they reach the processor; tail sampling in the Collector requires enough spans of a trace within the decision window. When testing export reliability, distinguish unsampled data from data lost in transit.

## Retries, Duplicates, and Ingest Verification

Retries overcome transient errors, but do not create exactly-once delivery. Typical scenario:

1. Collector sends a batch to the backend.
2. Backend writes the data successfully.
3. Response is lost on the network.
4. Collector does not know the request was received and resends it.
5. Backend may receive duplicates without deduplication.

Therefore:

- Use Trace ID and Span ID to identify spans when reconciling.
- Inspect metric timestamps, Resources, and data point attributes to spot duplicate series/points.
- For logs, use timestamps, trace context, and event identities if supplied by the application.
- Do not treat HTTP 200 alone as proof every record was ingested; inspect partial success responses and rejected counts.
- Reconcile sent, received, rejected, and stored record counts at the backend.

Collector exporter retry policies typically use exponential backoff and a duration cap. If retries expire or a request is permanently rejected, data can be removed from the queue and should trigger an alert. Setting infinite retries does not replace capacity planning because queues and disks remain finite.

## Monitoring Reliability Metrics

Monitor both the JVM and the Collector to identify where data is being lost.

On the application side:

- Exporter failures and timeouts.
- Spans/logs dropped due to full queues if exposed by SDK metrics/logs.
- Heap usage and GC pauses.
- Span/log creation rate vs. export rate.
- Shutdown duration and flush results.

On the Collector side:

- Spans/metrics/log records received and exported.
- Exporter send failures, retries, and refused records.
- Sending queue size/capacity and enqueue failures.
- Batch processor activity and memory limiter refusals.
- Disk usage, file storage errors, and backlog drain time.
- Receiver refused data and exporter latency.

Collector internal telemetry metric names change across versions and components. Key metric families to look for include exporter queue size/capacity, enqueue failures, send failures, sent records, and receiver refused records. Verify actual names from the internal metrics endpoint of your exact Collector version instead of copying old dashboards.

Set alerts for nearly-full queues, continuously growing queues, nearly-full disks, prolonged exporter errors, receiver refusals, and backlogs not shrinking after backend recovery. A queue may behave normally during a short outage; a sustained upward trend is the signal requiring action.

## Recovery Testing Procedure

Execute in staging with a test backend and dedicated markers so production telemetry is unaffected:

1. **Baseline:** record span/metric/log emission rates, queue size, records reaching the backend, and export latency.
2. **Disconnect JVM → Collector:** block network for a defined duration; observe SDK retries, queue saturation, and dropped data.
3. **Restore connection:** reopen network; confirm the exporter resumes sending and the Collector receives new data.
4. **Disconnect Collector → backend:** keep the receiver running while blocking egress; observe the sending queue and retries.
5. **Restore backend:** reopen egress; confirm backlog drains and send speed does not overload the backend.
6. **Graceful restart:** send `SIGTERM`/restart Collector; confirm the persistent queue reopens and pending data continues sending.
7. **Crash test:** kill the process or delete a test pod to simulate abrupt termination; determine what data is lost at RAM/disk boundaries.
8. **Storage test:** verify the PVC stays attached after pod rescheduling; test nearly-full disk in an isolated environment.
9. **Retry exhaustion:** configure the backend to return 401/403 or payload errors; confirm errors trigger alerts without useless retry loops.
10. **Duplicate check:** compare markers and identities in the backend to spot resent requests.

For each test, record start/end timestamps, injected faults, queue size, emitted records, received records, and missing/duplicate records. Predefine acceptable data-loss thresholds and target recovery times.

Acceptance criteria should be specific per signal and per boundary. For example: persistent queue reloads after restart; backlog drops back to baseline after backend recovery; unique marker count in the backend falls within defined tolerance; no continuous queue or disk growth; alerts fire when retries/queues cross thresholds. If duplicates are accepted, document how the backend deduplicates or how queries filter copies.

## Runbook When Telemetry Gaps Are Detected

| Step | Action | Signs to look for |
|---|---|---|
| 1 | Identify missing signals and timeframe | Traces only, metrics only, logs only, or all three |
| 2 | Check JVM and Collector status | Restart count, OOM, readiness, termination reason |
| 3 | Check connectivity hop by hop | DNS, TCP/TLS, endpoints, auth, and proxies |
| 4 | Check SDK export | Retries/timeouts, queue full, dropped spans/logs |
| 5 | Check Collector receiver/processors | Refused records, memory limiter, batch buffers |
| 6 | Check exporter queue/storage | Queue backlog, disk usage, `file_storage` errors |
| 7 | Restore backend/network | Monitor retries and drain rate |
| 8 | Reconcile data | Record counts, trace identities, metric timestamps, log markers |
| 9 | Tune capacity | Queues, disk, backend ingest rate, and Collector count |
| 10 | Preserve evidence and update alerts | Outage duration, lost/duplicate data, and root cause |

Never delete the `file_storage` directory to "reset" the queue without identifying what data remains inside. Doing so can wipe unsent backlog. Before intervening, verify backend health, follow operational backup procedures, and coordinate with data owners.

## Design and Acceptance Checklist

- Identify boundaries where telemetry can be lost: SDK, network, Collector processors, exporter queue, and backend.
- Set appropriate timeouts/retries for the SDK exporter and Collector exporter.
- Understand queue bounds for `BatchSpanProcessor` and `BatchLogRecordProcessor`.
- Monitor metric reader intervals, temporality, and metric export behavior.
- Use a persistent sending queue when recovery across Collector restarts is required.
- Mount `file_storage` on a volume with sufficient lifecycle; do not rely on ephemeral container filesystems.
- Size queues by traffic volume, payload size, and target outage duration.
- Set intentional retry limits and alert when queues fill or retries expire.
- Ensure shutdown grace allows flushing; do not equate graceful HTTP shutdown with telemetry flush.
- Test traces, metrics, and logs separately; account for delta metrics and sampling.
- Accept duplicate potential when retrying after lost responses; check backend identity/dedup.
- Test network loss, backend 429/503, auth errors, graceful restarts, crashes, and disk pressure in staging.
- Reconcile sent/received/refused record counts and confirm backlog drains.

Reliable recovery requires multiple coordinated layers. The SDK queue absorbs short disruptions, yet sits in memory; retries resend on transient errors; a persistent sending queue lets the Collector preserve enqueued requests across restarts if storage is genuinely durable. None of these protect data at every boundary or guarantee exactly-once delivery. Only by testing the JVM → Collector leg, Collector → backend leg, graceful shutdown, storage, and per-signal ingest results separately will operations know how well the system recovers and where data can still be lost or duplicated.
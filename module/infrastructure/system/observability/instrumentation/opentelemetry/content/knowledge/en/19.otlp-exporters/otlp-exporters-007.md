# Timeouts, Retries, and Retryable Responses

Java/Spring Boot applications typically send traces, metrics, and logs over OTLP to the OpenTelemetry Collector. Exporting can encounter transient failures such as flaky networking, Collector restarts, overloaded backends, or slow responses. Without bounded wait times and proper retry handling, an application can lose telemetry, hold queues too long, or add latency to business request paths.

An OTLP exporter must distinguish transient, retryable errors from permanent errors that require fixing configuration or data. Retries should use backoff and time bounds; timeouts must fit export schedules; queues need bounds to control memory. You must also understand SDK exporter retry behavior separately from OpenTelemetry Collector retry behavior, as they operate at two different hops in the pipeline.

## Export flow and potential timeout points

A typical pipeline has multiple stages:

```mermaid
flowchart LR
    A[Application SDK] --> B[Processor / Reader]
    B --> C[OTLP Exporter]
    C --> D[Collector OTLP Receiver]
    D --> E[Collector Processor]
    E --> F[Collector Exporter]
    F --> G[Backend]
```

Timeouts can occur at different points:

- **SDK processor/reader:** limits how long it waits for the exporter to finish an export or flush.
- **OTLP exporter:** limits how long it waits for a response from the Collector receiver.
- **Collector exporter:** limits how long the Collector waits for the backend.
- **Shutdown:** limits how long the application or Collector allocates for flushing and closing resources.

A timeout at one layer does not automatically configure the timeout for the next layer. For example, the Java SDK's timeout when sending to the Collector does not replace the Collector's timeout when sending to the backend. Configure and monitor each hop to pinpoint where latency arises.

## OTLP exporter timeout in Java

The timeout caps how long an exporter waits for a single export call to finish. If response time exceeds the threshold, the export attempt can fail; unacknowledged data may not be forwarded by that call. Too short a timeout causes exports to fail even when the Collector is only briefly busy. Too long a timeout can tie up workers, queues, and resources when the Collector loses connectivity.

With the Java OTLP exporter, timeouts can be configured via the builder. Example for traces using OTLP/gRPC:

```java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;

OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(Duration.ofSeconds(10))
        .build();
```

When using OTLP/HTTP protobuf, select the HTTP exporter and the signal-appropriate endpoint:

```java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.trace.OtlpHttpSpanExporter;

OtlpHttpSpanExporter spanExporter = OtlpHttpSpanExporter.builder()
        .setEndpoint("http://otel-collector:4318/v1/traces")
        .setTimeout(Duration.ofSeconds(10))
        .build();
```

The `/v1/traces` path is the HTTP endpoint for traces. Metrics and logs use `/v1/metrics` and `/v1/logs` respectively when configuring signal-specific endpoints. With a shared base endpoint, how the SDK constructs per-signal paths depends on exporter configuration; check documentation for your version.

The 10-second timeout in the example is a common illustrative value for OTLP exporters. Choose based on network latency, batch size, Collector capacity, and application shutdown requirements, then validate under realistic load.

## Configuring timeouts with environment variables

When using the Java Agent or SDK autoconfiguration that reads OTLP environment variables, you can set a shared timeout across signals or override per signal:

```bash
export OTEL_EXPORTER_OTLP_TIMEOUT=10000
export OTEL_EXPORTER_OTLP_TRACES_TIMEOUT=8000
export OTEL_EXPORTER_OTLP_METRICS_TIMEOUT=10000
export OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=12000
```

Values are in milliseconds. Per-signal variables can override the shared value for the corresponding signal when supported by autoconfiguration. If the application constructs exporters manually via builders, the builder is where the timeout is set; do not assume environment variables will automatically override manually instantiated objects.

Do not mechanically set identical timeouts for all three signals. Traces are typically exported in span batches; metrics follow collection intervals; logs have their own batching. Batch sizes, frequencies, and processing needs can differ.

## Retries and transient failures

Retrying means resending an export request after a previous attempt failed due to a potentially recoverable cause. OTLP exporters follow OTLP retry rules: errors classified as transient can be retried with bounded exponential backoff. If the server supplies a wait hint such as `Retry-After` or the corresponding gRPC retry info, the client should honor it per the protocol.

Common recoverable scenarios include:

- Collector temporarily unavailable during restart or rollout.
- Brief network interruption or connection reset.
- Receiver/backend temporarily overloaded and returning a retryable response.
- Temporary rate limit asking the client to wait before resending.

Retries are not appropriate for every failure. If the payload is malformed, the endpoint is wrong, credentials are invalid, or the server permanently rejects the request, resending the same request will not fix the root cause. Fix the data or configuration instead of looping retries.

## Retryable HTTP and gRPC responses

OTLP can run over gRPC or HTTP/protobuf. Status classification rules depend on the protocol:

| Protocol | Examples of retryable responses | Meaning |
| --- | --- | --- |
| OTLP/HTTP | `429`, `502`, `503`, `504` | Rate limit, bad gateway, or service temporarily unavailable. |
| OTLP/gRPC | Transient statuses such as `UNAVAILABLE`; `RESOURCE_EXHAUSTED` when an appropriate retry hint is present. | Receiver cannot process yet or instructs the client to slow down/wait as indicated. |

These are common examples; the exporter must follow OTLP rules and specific retry metadata in the response. Do not write custom retry logic based blindly on every `5xx` code or every network exception while ignoring protocol rules.

Some responses should not be retried with the same payload:

| Response | Handling |
| --- | --- |
| HTTP `400` or invalid data | Check payload, schema, encoding, or exporter configuration. |
| HTTP `401` / `403` | Fix token, credentials, or access permissions. |
| Non-existent endpoint or protocol mismatch | Fix endpoint, port, and protocol. |
| Batch exceeding size limits | Reduce batch size or adjust receiver limits per policy. |
| Partial success | Read the rejected count; do not resend the entire batch as if no records were accepted. |

## Partial success is not a retryable error

OTLP can return a partial success response: the server accepted part of the data but rejected another part. The response may include the number of rejected spans, metric data points, or log records along with an explanatory message.

Partial success does not mean the entire request went unprocessed. If the client resends the whole batch, the already-accepted portion may be duplicated. Per OTLP rules, the client must not retry a partial success response like a normal transient error. Record the rejected count, read the response details, and investigate causes such as invalid data, size limits, or receiver configuration.

In operations, distinguish:

- **Export success:** the server confirmed request processing via a success response.
- **Partial success:** the server accepted part and reported the rejected part.
- **Retryable failure:** the request was not confirmed successful and the error is retryable per the protocol.
- **Permanent failure:** the request cannot succeed without changing the payload or configuration.

Do not lump all of these cases into a single "export failed" metric if diagnostics matter. Track export attempts, retry errors, partial rejections, and dropped records separately if your exporter/SDK exposes those metrics.

## Exponential backoff and retry limits

Resending continuously at a fixed interval can worsen Collector overload. Exponential backoff increases the wait interval between attempts; jitter adds randomness so multiple clients do not retry in lockstep.

```text
Attempt 1 failed
  -> short wait
Attempt 2 failed
  -> longer wait
Attempt 3 failed
  -> continue increasing up to cap
  -> stop when retry time budget expires
```

Retries must have bounded time and resource consumption. If the Collector stays down for a long period, the exporter cannot hold data in memory indefinitely. Once the retry budget expires, the batch can be treated as failed and data may be dropped at the SDK processor or queue. Thus, retries improve resilience against brief outages but do not replace durable storage.

Avoid wrapping every export call in an unbounded custom retry loop outside the SDK. That can multiply attempts across layers, prolong shutdown, and trigger retry storms. Rely on the exporter's built-in retry behavior; only add extra mechanisms when timeouts, idempotency, and total time bounds are well understood.

## Batch processor, queues, and backpressure

In the Java SDK, `BatchSpanProcessor`, `BatchLogRecordProcessor`, and `PeriodicMetricReader` decouple recording/collection from exporting. Bounded queues or batches absorb brief bursts, but if the sustained telemetry creation rate exceeds the export rate, queues will fill up.

Example `BatchSpanProcessor` configuration:

```java
import java.time.Duration;

import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

BatchSpanProcessor processor = BatchSpanProcessor.builder(spanExporter)
        .setScheduleDelay(Duration.ofSeconds(1))
        .setMaxQueueSize(4096)
        .setMaxExportBatchSize(512)
        .setExporterTimeout(Duration.ofSeconds(10))
        .build();
```

Parameters to balance:

- `maxQueueSize`: increases burst absorption at the cost of extra memory.
- `maxExportBatchSize`: larger batches reduce export calls but make export requests bigger.
- `scheduleDelay`: reduces latency via more frequent exports but increases send counts.
- `exporterTimeout`: caps each batch export; too short causes premature failures, too long ties up resources.

`setTimeout()` on the OTLP exporter caps network communication time with the receiver. `setExporterTimeout()` on `BatchSpanProcessor` caps how long the processor allocates to the batch export call. These are two distinct timeout layers; keep them consistent so the processor does not wait longer than the application's time budget and the exporter does not hold network requests too long.

When the queue is full, the SDK can drop new spans rather than blocking business threads indefinitely. Metrics and logs have their own processors/readers with separate queues, batches, or collection intervals. Do not assume raising queue size solves a backend that cannot keep up with load; if a throughput deficit persists, the queue will eventually fill up anyway.

## SDK retries and Collector retries are two separate layers

Applications typically export OTLP to a Collector. After receiving data, the Collector exports it onward to a backend. Each hop has its own queue, timeout, and retries:

```text
Java SDK
  ├── OTLP exporter retry -> Collector
  └── batch queue / processor

Collector
  ├── receiver
  ├── processors
  └── exporter queue + retry -> Backend
```

SDK retries only help deliver data from the application to the Collector. If the Collector has already received the data but the backend fails temporarily, retries must be configured on the Collector exporter. Do not assume SDK retries cover failures on the Collector-to-backend hop.

Example Collector exporter configuration with queue and retry:

```yaml
exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      queue_size: 1000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
```

This is an example for test environments; in production, configure proper TLS/authentication, verify which queue/retry options are supported by the exporter in your running Collector version, and consider a persistent queue if survival across restarts is needed. In-memory queues can lose data when the Collector stops unexpectedly.

Do not independently configure overly long retry durations on both the SDK and the Collector without considering the total time data can remain buffered. Multiple retry layers can stretch telemetry delivery delays and obscure which layer is responsible.

## Timeouts and retries per signal

Traces, metrics, and logs have different export cycles:

| Signal | Common mechanism | Considerations |
| --- | --- | --- |
| Traces | Ended spans are queued and exported by `BatchSpanProcessor`. | Queue can fill when request rate spikes or Collector slows down. |
| Metrics | `MetricReader` collects periodically and exports. | Timeout must fit the collection interval and data point volume. |
| Logs | `BatchLogRecordProcessor` batches log records and exports. | Log bursts can fill queues quickly; audit logs may need separate durable storage. |

Per-signal timeouts prevent one signal with different characteristics from forcing an unsuitable shared setting. Still, increasing a timeout does not make the backend faster; observe export latency and queue pressure to pick sensible values.

## Shutdown and force flush

When an application stops, processors may still have telemetry in their queues. Allocate time to flush and shut down the SDK gracefully. With a self-managed SDK, providers expose `forceFlush()` and `shutdown()`; with the Java Agent or a Spring Boot starter, let the component owning the SDK manage its lifecycle per its guidelines.

Principles:

1. Stop accepting new work before shutting down the telemetry pipeline.
2. Allow in-flight requests/jobs to finish within the graceful shutdown window.
3. Call flush/shutdown within the time budget granted to the process.
4. Ensure the container shutdown grace period exceeds the time needed for flushing while remaining within platform limits.
5. Never close the global provider from an application bean if the agent/starter owns that provider.

Flushing cannot recover data that was never recorded or was already dropped due to a full queue. It only helps finish exporting data currently remaining in the flushable pipeline.

## Designing safe retries

Several principles prevent retries from causing further trouble:

- Retry only errors defined by OTLP as transient/retryable.
- Honor retry hints or `Retry-After` when supplied by the protocol.
- Use exponential backoff with jitter and a bounded total duration.
- Do not retry malformed payloads, authentication errors, or partial success as an unreceived batch.
- Keep queues bounded and monitor dropped record counts.
- Avoid unbounded nested retries across SDK, application, proxy, and Collector.
- Watch for duplicates or data accepted after the client missed an acknowledgment.
- Never treat OTLP export as an exactly-once mechanism or a durable storage system.

Retries can improve telemetry delivery during brief glitches, but they do not provide an exactly-once guarantee. If a response is lost after the server accepted the data, the client cannot tell how far the server got. Downstream systems must tolerate potential duplicates or apply appropriate deduplication if business requirements demand it.

## Testing timeouts and retries

Test in staging or integration tests by simulating these scenarios:

1. Collector becomes briefly unavailable and then recovers.
2. Collector returns retryable responses or enforces rate limits.
3. Endpoint returns authentication errors or rejects invalid payloads to verify no futile retries occur.
4. Exporter hits timeouts due to a slow-responding receiver.
5. Collector accepts part of the data and returns partial success.
6. Telemetry generation rate exceeds export rate to observe queues/backpressure and dropped data.
7. Application shuts down while batches still hold data to verify flushing.

In each test, inspect exporter logs, SDK/Collector metrics, queue size, retry counts, failed batches, partial rejections, and shutdown duration. Test all three signals because traces, metrics, and logs have separate processors/readers and export cadences.

## Diagnosing common symptoms

| Symptom | Possible cause | Handling |
| --- | --- | --- |
| Repeated export timeouts | Timeout too short, Collector overloaded, or slow network. | Measure per-hop latency, adjust timeout, and scale receiver capacity. |
| Spike in retries | Collector/backend unavailable or rate-limited. | Inspect responses, honor retry hints, and reduce telemetry generation rate if needed. |
| Full queue and dropped spans/logs | Sustained export throughput lower than data creation rate. | Optimize batching, scale Collector/backend, trim unneeded data, and review queue sizing. |
| Repeated HTTP 401/403 | Invalid credentials or permissions. | Fix auth configuration; do not wait for retries to resolve it. |
| Partial success appears | Subset of records rejected. | Read rejected count/message, fix data or limits; do not resend whole batch. |
| Collector receives data but backend lacks it | Collector exporter or backend pipeline error. | Check retries/queues on the Collector, not only the SDK exporter. |
| Data lost on restart | Queue is memory-only or shutdown did not flush in time. | Use graceful shutdown and persistent queues where durability warrants it. |

## Configuration checklist for Java/Spring Boot

- Choose OTLP/gRPC or OTLP/HTTP matching your receiver and network.
- Configure endpoints, protocol, TLS, and authentication explicitly.
- Set shared or per-signal timeouts for traces, metrics, and logs according to load profiles.
- Use batch processors/readers with bounded queues and batch sizes.
- Understand OTLP retryable responses; do not retry permanent errors or partial success as transient errors.
- Use bounded retry/backoff and avoid uncontrolled custom retry loops.
- Configure separate retries/queues on the Collector for the backend hop.
- Monitor export latency, retries, queue pressure, rejected records, and dropped telemetry.
- Test Collector unavailability, rate limits, timeouts, partial success, and graceful shutdown.
- Do not treat retries as a guarantee of exactly-once or durable delivery.

Timeouts, retries, and retryable responses are three parts of a single reliability policy for OTLP export. For Java/Spring Boot, set sufficient timeouts, let the exporter handle transient protocol retries, keep queues bounded, and distinguish partial success from failures requiring retransmission. At the same time, configure separate retries on the Collector for the backend hop. This approach helps pipelines recover from short disruptions while keeping latency, memory, and the risk of lost or duplicated telemetry under control.

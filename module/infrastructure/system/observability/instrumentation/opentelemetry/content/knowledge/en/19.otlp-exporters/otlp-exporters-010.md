# Processing Single Spans or Batching Before Export

A Spring Boot application can produce hundreds or thousands of spans per second. If every ended span triggers a separate export call, the application sends many small requests to the Collector, increasing network overhead and processing cost. OpenTelemetry Java provides two common ways to process spans before sending: `SimpleSpanProcessor` forwards each ended span directly to the exporter; `BatchSpanProcessor` queues spans and sends them in batches.

The choice of processor affects export latency, memory usage, burst tolerance, and the risk of losing spans if queues fill up or the process terminates abruptly. For Java/Spring Boot services in production, batch processing is generally more suitable; simple processing is useful for tests or very low-volume workloads requiring immediate observation.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, spans describe cross-service operations. After a span ends and is accepted by a sampler, the `SpanProcessor` passes the data to a `SpanExporter`; the exporter encodes and sends OTLP to a Collector or backend. Distinguish SDK batching from the Collector's `batch` processor, as they operate at two different stages.

## 1. Processing flow of a span before export

A span is created, activated in context, records attributes/events, and finishes via `span.end()`. Only after ending is the complete span data handed to the `SpanProcessor`.

```mermaid
flowchart TD
    A[Start span] --> B[Record attributes and events]
    B --> C[End span]
    C --> D{Selected by sampler?}
    D -->|No| E[Do not export span]
    D -->|Yes| F[SpanProcessor]
    F --> G[SpanExporter]
    G --> H[OTLP request]
    H --> I[OpenTelemetry Collector]
```

The sampler decides whether a span/trace is recorded and exported. The `SpanProcessor` decides how selected data is passed to the exporter. The exporter handles sending data outward. `BatchSpanProcessor` cannot recover spans previously dropped by a sampler.

## 2. `SimpleSpanProcessor`: forwarding each span on completion

`SimpleSpanProcessor` invokes the exporter with one span each time a span ends. The processor does not maintain an SDK-level queue to group multiple spans into batches.

```java
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;

OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .addSpanProcessor(SimpleSpanProcessor.create(exporter))
        .build();
```

Each completed span triggers one export call from the processor. This is easy to reason about and convenient in small tests, but under high traffic it produces many small payload sends. Exact synchronous/asynchronous behavior also depends on the exporter; do not rely on `SimpleSpanProcessor` for backpressure or durable queueing.

Suitable when:

- Unit/integration tests need to verify spans are sent right after ending.
- Small tools with low traffic and very few spans.
- A minimal configuration is needed to illustrate the exporter lifecycle.

Do not pick it simply to make traces appear faster in the backend. `BatchSpanProcessor` typically has a short schedule delay and drastically cuts export calls under normal workloads.

## 3. `BatchSpanProcessor`: queueing spans and exporting in batches

`BatchSpanProcessor` receives ended spans, places them into a bounded queue, and uses a background worker to drain spans and export them in batches. A batch can be sent when it reaches the maximum batch size or when the schedule delay elapses.

```mermaid
flowchart LR
    A[Span ended] --> B[Bounded queue]
    C[Span ended] --> B
    D[Span ended] --> B
    B --> E[Batch worker]
    E --> F[Batch of SpanData]
    F --> G[OTLP SpanExporter]
    G --> H[Collector]
```

`BatchSpanProcessor` decouples request handling from most of the work of grouping and shipping telemetry. The queue is bounded to prevent unbounded memory growth. When the queue fills, the processor can drop new spans instead of blocking business threads indefinitely.

## 4. Configuring BatchSpanProcessor in the Java SDK

Example creating an OTLP gRPC exporter and batch processor:

```java
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

import java.util.concurrent.TimeUnit;

OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

BatchSpanProcessor batchProcessor = BatchSpanProcessor.builder(exporter)
        .setMaxQueueSize(4096)
        .setMaxExportBatchSize(512)
        .setScheduleDelay(5, TimeUnit.SECONDS)
        .setExporterTimeout(30, TimeUnit.SECONDS)
        .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .addSpanProcessor(batchProcessor)
        .build();
```

These numbers are sizing examples, not optimal settings for every workload. `maxExportBatchSize` must be less than or equal to `maxQueueSize`. Measure spans per second, average spans per trace, attribute/event sizes, and Collector ingest capacity before choosing limits.

When using the OpenTelemetry Java Agent, the agent already manages the SDK and processors. Do not create an extra `SdkTracerProvider` solely to attach a `BatchSpanProcessor` when the agent owns the global SDK; configure the agent's `OTEL_BSP_*` parameters instead.

## 5. Key batching parameters

| Parameter | Meaning | Effect of increasing |
|---|---|---|
| `maxQueueSize` | Maximum spans buffered in the queue | Absorbs longer bursts but uses more memory |
| `maxExportBatchSize` | Maximum spans per export call | Reduces send count but increases payload size and temporary memory |
| `scheduleDelay` | Worker interval for checking/sending batches | Higher values delay spans during low traffic |
| `exporterTimeout` | Max time the processor waits for an export call to finish | Higher values allow slower exports but can prolong shutdown/flush |

Three properties to balance:

- **Throughput:** larger batches generally reduce OTLP requests for the same span volume.
- **Freshness:** shorter schedule delays make spans appear sooner in the backend.
- **Memory:** larger queues and batches require more memory, especially when spans carry many attributes/events.

The queue is not durable storage. If the JVM is killed abruptly, spans still sitting unexported in the queue can be lost. To reduce data loss on restarts, use controlled shutdown and consider Collector/agent topology; `BatchSpanProcessor` itself does not provide a durable disk queue.

## 6. Configuring BatchSpanProcessor with the Java Agent

When using the OpenTelemetry Java Agent, the batch processor can be configured via environment variables:

```bash
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc

OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_MAX_QUEUE_SIZE=4096
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_EXPORT_TIMEOUT=30000
```

Time values for `OTEL_BSP_*` are specified in milliseconds. `OTEL_BSP_SCHEDULE_DELAY` controls wait time before a batch is sent; `OTEL_BSP_MAX_QUEUE_SIZE` caps the queue; `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` caps spans per batch; `OTEL_BSP_EXPORT_TIMEOUT` caps how long the processor waits on export.

Common defaults in the OpenTelemetry Java SDK are a 5,000 ms schedule delay, 2,048-span queue size, 512-span batch size, and 30,000 ms export timeout. Defaults can vary by version or distribution; check the documentation for the exact Java Agent you deploy.

Never set batch size larger than queue size. Setting schedule delay too short can make the agent send many small batches; setting it too long delays trace visibility. Tune according to freshness requirements and actual throughput.

## 7. BatchSpanProcessor and OTLP exporter are two distinct layers

`BatchSpanProcessor` groups `SpanData` before invoking `SpanExporter`. The OTLP exporter takes that collection of spans, serializes it into an OTLP request, and sends it over gRPC or HTTP/protobuf.

| Layer | Responsibility | Example configuration |
|---|---|---|
| Sampler | Selects spans/traces to record | `parentbased_traceidratio` |
| `SpanProcessor` | Processes spans after they end | `Simple` or `BatchSpanProcessor` |
| `SpanExporter` | Encodes and sends spans to endpoint | OTLP gRPC/HTTP exporter |
| Collector receiver | Receives OTLP requests | OTLP gRPC `4317`, HTTP `4318` |
| Collector processor | Processes telemetry after receipt | `batch`, `memory_limiter`, `tail_sampling` |
| Backend exporter | Ships telemetry to storage | OTLP or vendor backend exporter |

The Collector can batch data again after receiving OTLP. This reduces requests from the Collector to the backend, but it does not replace `BatchSpanProcessor` in the SDK. If an application sends spans one by one to the Collector, the Collector still has to handle many small requests before batching downstream.

## 8. The Collector batch processor is not the application's queue

Example Collector pipeline:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    send_batch_size: 512
    timeout: 5s

exporters:
  otlp:
    endpoint: traces-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

`send_batch_size` controls the batch send threshold on the Collector; `timeout` flushes batches when insufficient data arrives within the wait window. Some versions also support `send_batch_max_size` to cap maximum batch size. Check the schema for your Collector distribution.

SDK batching protects the path from application to Collector by grouping spans before the initial export. Collector batching protects the path from Collector to backend. Both can be enabled together because they protect two separate hops.

## 9. Full queues and backpressure

When the span creation rate exceeds the export rate for a sustained period, the queue grows. Once the queue reaches `maxQueueSize`, `BatchSpanProcessor` cannot hold additional spans and may drop new spans. This is a memory-protection mechanism, not a business request failure.

For example, an application generates 8,000 spans/second while the exporter can only ship 4,000 spans/second over a period. The difference accumulates in the queue. Once full, subsequent spans may be dropped until the exporter frees room.

Common causes:

- Slow or unavailable Collector/backend.
- High network latency or lost connectivity.
- Batch size too small, multiplying OTLP requests.
- Spans with large payloads from excessive attributes/events.
- Export timeout too low, causing frequent export failures.
- Application generating too many spans due to overly granular or duplicate instrumentation.

Never solve queue overflow merely by raising queue size indefinitely. First measure span generation rate, export rate, payload size, and error rates. Trim unneeded spans, remove large attributes, tune batch size, and scale Collector/backend capacity based on measurements.

## 10. Timeouts, retries, and export errors

Multiple timeouts exist:

- `OTEL_BSP_EXPORT_TIMEOUT`: caps how long `BatchSpanProcessor` waits for an exporter call to complete.
- `OTEL_EXPORTER_OTLP_TIMEOUT`: OTLP exporter timeout for requests sent to the endpoint.
- Network/proxy/load balancer timeouts: limits at intermediate hops.
- Collector exporter timeout: limit when the Collector sends to the backend.

Do not mechanically set every layer's timeout to the exact same value. Define an overall deadline and allow inner layers to finish within outer bounds appropriately. If the exporter timeout is below normal round-trip time, batches fail regularly; if too high, queues stay tied up during backend outages.

Exporters may implement internal retries/backoff depending on implementation and version. Collector exporters can also have `retry_on_failure` and sending queues. Do not assume every error is retried forever or data is always durably retained; read specific exporter and Collector configurations, and monitor export failures and dropped spans.

## 11. Controlled flushing and shutdown

`BatchSpanProcessor` may still have spans queued when an application stops. `forceFlush()` tells the processor/export pipeline to send pending data; `shutdown()` closes the processor/provider and releases resources.

With a self-managed SDK, invoke shutdown in the application lifecycle:

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import java.util.concurrent.TimeUnit;

public final class TelemetryLifecycle implements AutoCloseable {
    private final SdkTracerProvider tracerProvider;

    public TelemetryLifecycle(SdkTracerProvider tracerProvider) {
        this.tracerProvider = tracerProvider;
    }

    @Override
    public void close() {
        tracerProvider.forceFlush().join(10, TimeUnit.SECONDS);
        tracerProvider.shutdown().join(10, TimeUnit.SECONDS);
    }
}
```

This illustrates lifecycle handling; the application must manage timeouts and inspect shutdown outcomes per its SDK API version. With Spring Boot, register the provider/lifecycle as a bean with an appropriate destroy method to close when the `ApplicationContext` stops. Never close the provider per request.

The Java Agent typically registers a shutdown hook automatically to flush and close the SDK on normal JVM exit. However, `SIGKILL`, crashes, or container termination before the grace period ends can prevent queued data from being sent. Configure your platform's graceful shutdown period long enough for exporter flushing.

## 12. Sizing queues by traffic volume

An initial estimate can use:

\[
Q \approx R \times T
\]

Where:

- `Q` is the number of spans generated during the burst window to absorb.
- `R` is the span rate per second.
- `T` is the duration the exporter/backend may slow down that the queue must absorb.

For example, if an application produces 1,000 spans/second and needs to absorb a 3-second burst or export stall, a queue of around 3,000 spans is a reasonable starting point for testing. This is not final sizing because spans vary in byte size and the exporter may continue draining during that interval.

Memory estimation also depends on `SpanData` size, attributes, events, stack traces, and JVM object overhead. Measure heap when the queue is nearly full, add headroom, and check GC pauses. Do not use this formula to skip realistic benchmarking.

## 13. Choosing batch size and schedule delay

Larger batch sizes cut export calls but can produce oversized payloads, increasing encode/decode time and the risk of hitting proxy/Collector request limits. Smaller batch sizes push data faster in some workloads but increase network overhead.

Short schedule delays help when traces must appear quickly after a request completes. Longer delays allow grouping more spans per batch and improve throughput. Still, under low traffic, a small batch must wait until the schedule delay expires.

A tuning workflow:

1. Start from the SDK/Agent version defaults.
2. Measure spans/sec, export requests/sec, payload bytes, and export latency.
3. Observe queue occupancy and dropped spans.
4. Increase batch size if request overhead is high and the backend tolerates larger payloads.
5. Lower schedule delay if backend visibility latency fails requirements.
6. Increase queue size if brief bursts occur and heap has sufficient headroom.
7. Re-run representative load and confirm no significant GC or application latency degradation.

Do not optimize around a single number. Balance request latency, freshness, memory, and reliability.

## 14. Simple vs. Batch: comparing options

| Criterion | `SimpleSpanProcessor` | `BatchSpanProcessor` |
|---|---|---|
| Sending mode | One span per ended span notification | Multiple spans per batch |
| Processor queue | No batching queue | Bounded queue |
| Export overhead | Many small exports under high span volume | Fewer exports under sufficient workload |
| Batching delay | No processor batch delay | Waits for schedule delay or full batch |
| Burst tolerance | No processor queue to absorb bursts | Queue absorbs bursts within bounds |
| When queue is full | Processor queue not applicable | May drop new spans |
| Best fit | Tests, demos, very low traffic | Most production services |

With `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, `BatchSpanProcessor` is usually the right choice for Spring Boot applications handling significant request traffic. `SimpleSpanProcessor` is handy in tests or tiny programs needing minimal setup.

## 15. Monitoring exports and queues in production

Do not only check whether the Collector receives telemetry. Monitor both the SDK and the Collector:

- Spans created, sampled, and exported.
- Export count, spans per batch, and payload size.
- Export latency, timeouts, and connection errors.
- Queue occupancy or queue overflow alerts if instrumentation/runtime exposes those metrics.
- SDK warning logs for dropped spans.
- Collector receiver accepted/refused spans.
- Collector exporter send failures, queue size, and retry activity.
- Backend ingest rate and lag between span end and query availability.

Internal metric names and queue visibility depend on the Java SDK/Agent version. If the SDK does not directly expose queue occupancy, rely on supported logs/diagnostic signals and correlate with Collector metrics. Do not assume a fixed internal metric name across all releases.

## 16. Testing export scenarios

A thorough test suite should cover:

1. End one span and verify `SimpleSpanProcessor` invokes the exporter with one span.
2. End multiple spans consecutively and verify `BatchSpanProcessor` sends a multi-span collection.
3. Shorten schedule delay in tests to avoid long waits.
4. Simulate a slow exporter to observe queue growth.
5. Generate load exceeding queue capacity and verify drop behavior is recorded.
6. Call `forceFlush()` and verify queued spans are sent.
7. Call shutdown within the timeout budget and verify the exporter closes.
8. Temporarily disconnect and restore the Collector to check retries/timeouts and data loss.
9. Verify spans dropped by the sampler before the processor are not sent.
10. Verify SDK-to-Collector batching and Collector-to-backend batching operate as two independent layers.

In tests, you can use a custom/in-memory `SpanExporter` to capture exported span collections and assert counts, span names, parents, attributes, and statuses. You do not need to send telemetry to a production backend to test processor logic.

## 17. Common errors and resolutions

| Symptom | Possible cause | Resolution |
|---|---|---|
| Traces appear late | Long schedule delay or slow Collector/backend | Measure each hop; tune delay per freshness needs |
| Many tiny OTLP requests | Using `SimpleSpanProcessor` or batch size too low | Use `BatchSpanProcessor` and tune batch size |
| Spans lost as load rises | Queue full or exporter falling behind | Monitor drops, cut overhead, add bounded capacity |
| JVM heap growth | Queue too large or span payloads heavy with attributes/events | Trim payloads, check cardinality, and right-size queue |
| Flush fails on shutdown | Short grace period or overly long exporter timeout | Align shutdown budget and timeouts |
| Collector receives fewer spans than SDK creates | Head sampling drops spans or export/drop errors | Separate sampling from processor/exporter loss |
| Collector receives all spans but backend misses some | Collector exporter queue/retry or backend ingest failure | Check Collector pipelines and exporter metrics |
| Raising batch size causes export failures | Payload hits size limits or processing takes too long | Lower batch size and check receiver/proxy limits |

## 18. Configuration workflow for Java/Spring Boot

1. Identify whether the Java Agent or a self-managed SDK owns `TracerProvider`.
2. Choose an OTLP gRPC or HTTP/protobuf exporter and confirm the endpoint.
3. Use `BatchSpanProcessor` for production; use `SimpleSpanProcessor` for tests or suitable tiny workloads.
4. Set queue size, batch size, schedule delay, and exporter timeout from measured traffic.
5. Ensure batch size does not exceed queue size.
6. Inspect retries/timeouts on both the exporter and Collector, avoiding the assumption that SDK queues are durable.
7. Configure graceful shutdown and force flush for self-managed SDKs.
8. Monitor export latency, queue overflow, dropped spans, and Collector accepted/refused spans.
9. Test bursts, Collector outages, flushing, and shutdown.
10. Re-tune after measuring real payload sizes and throughput.

With `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, the `SpanProcessor` decides whether spans are shipped individually or in batches; the exporter handles OTLP transmission; the Collector can batch again on the backend hop. `BatchSpanProcessor` reduces export calls and absorbs bursts with a bounded queue, though the queue can fill up and is not durable storage. When batching, timeouts, shutdown, and drop monitoring are sized to real traffic, Java/Spring Boot applications can export traces efficiently while maintaining clear awareness of data-loss boundaries.

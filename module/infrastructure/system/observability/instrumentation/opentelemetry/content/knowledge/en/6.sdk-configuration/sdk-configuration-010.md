# Collection Intervals, Batching, and Export Timeouts

The OpenTelemetry SDK does not necessarily send every span, metric data point, or log record the moment the application creates it. The SDK typically buffers data, batches it, and exports periodically or when a batch reaches a threshold. This reduces network calls and processing overhead, while introducing a delay before data appears in the backend.

When integrating OpenTelemetry into a Java/Spring Boot application, understand three related but distinct configuration groups: **metric collection and export intervals**, **batching for traces and logs**, and **timeouts/queues when exporters send data**. Suitable values depend on traffic volume, acceptable observability latency, memory resources, and Collector ingestion capacity.

## Distinguishing Collection Interval, Export Interval, and Batching

Signals are not processed by the SDK on the same schedule:

- **Traces:** when a span ends, it is handed to `BatchSpanProcessor`. The processor can send a batch when enough spans accumulate or when the scheduled batch delay elapses.
- **Metrics:** instruments record measurements while the application runs. `MetricReader` collects and exports data periodically, such as every 30 seconds. This is the reader's export interval, not a business-method execution schedule or a Prometheus scrape interval.
- **Logs:** log records are forwarded to a log processor. `BatchLogRecordProcessor` batches records and exports them similarly to the batch span processor.

The Collector can also run its own `batch` processor. Thus, a span may be batched in the SDK before sending, and then batched again at the Collector before forwarding to the backend. These two batching layers serve different boundaries and should be configured deliberately.

```mermaid
flowchart LR
    A[Span ends] --> B[SDK queue]
    B --> C[BatchSpanProcessor]
    C --> D[OTLP Exporter]
    E[Metric instruments] --> F[Periodic MetricReader]
    F --> D
    G[Log records] --> H[BatchLogRecordProcessor]
    H --> D
    D --> I[Collector receiver]
    I --> J[Collector batch processor]
    J --> K[Backend]
```

## Batching for Traces

`BatchSpanProcessor` receives spans as they end and holds them in a queue. The processor exports when a trigger fires, typically one of two conditions:

- Queued span count reaches `maxExportBatchSize`.
- `scheduleDelay` has elapsed since the previous scheduled check/export.

Key parameters:

| Parameter | Meaning | Impact When Increased |
| --- | --- | --- |
| `scheduleDelay` | Maximum scheduled wait time before the processor sends a pending batch. | Can increase export latency; reduces export calls under low load. |
| `maxQueueSize` | Maximum number of spans held in the queue. | Absorbs larger traffic bursts at the cost of extra memory. |
| `maxExportBatchSize` | Maximum number of spans in a single export. | Increases request size and can reduce exporter calls. |
| `exporterTimeout` | Time limit for a single export attempt. | Increases wait time before an export is considered timed out. |

If the queue fills while the exporter cannot keep pace with span creation, new spans may be dropped. A larger queue only absorbs short spikes; it cannot fix persistently slow backends or networks. Monitor dropped span counts, export rates, memory, and Collector health.

Example `BatchSpanProcessor` configuration in the Java SDK:

```java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(Duration.ofSeconds(10))
        .build();

BatchSpanProcessor spanProcessor = BatchSpanProcessor.builder(spanExporter)
        .setScheduleDelay(Duration.ofSeconds(5))
        .setMaxQueueSize(2048)
        .setMaxExportBatchSize(512)
        .setExporterTimeout(Duration.ofSeconds(10))
        .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .addSpanProcessor(spanProcessor)
        .build();
```

Values in this example are starting points for testing, not optimal settings for every service. Verify the API of your OpenTelemetry Java SDK version during integration, and ensure `SdkTracerProvider` is closed properly on shutdown to flush remaining data.

## Metric Export Interval

Metrics are collected differently from traces. Counters, histograms, and other instruments record measurements continuously during runtime. `PeriodicMetricReader` triggers the SDK to collect and export metrics at the configured interval.

Two parameters commonly tuned:

- `exportIntervalMillis`: time interval between metric exports. Shorter intervals make fresh metrics visible sooner but increase send frequency and processing work.
- `exportTimeoutMillis`: time limit for a single metric export. If the Collector or network responds slower than this limit, the export may fail or be canceled per reader/exporter behavior.

Example metric reader configuration:

```java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(Duration.ofSeconds(10))
        .build();

PeriodicMetricReader metricReader = PeriodicMetricReader.builder(metricExporter)
        .setInterval(Duration.ofSeconds(30))
        .setTimeout(Duration.ofSeconds(10))
        .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
        .registerMetricReader(metricReader)
        .build();
```

In this example, metrics export every 30 seconds. If dashboards require faster updates, test shorter intervals while measuring CPU, network, and backend impact. In multi-instance systems, export ticks across instances are not aligned; do not interpret the export interval as a cluster-wide synchronized schedule.

The export interval is also not the resolution of individual updates. A counter can be incremented continuously in the application while being exported periodically in batches. Aggregated values, temporality, and backend visualization depend on the reader, exporter, and receiving system.

## Batching for Logs

If the application exports logs through the OpenTelemetry Logs SDK, `BatchLogRecordProcessor` can batch log records before sending. Its parameters mirror the batch span processor: schedule delay, queue size, batch size, and exporter timeout.

Environment variable names for the batch log processor in the OpenTelemetry SDK include:

| Environment Variable | Meaning |
| --- | --- |
| `OTEL_BLRP_SCHEDULE_DELAY` | Wait interval to accumulate logs before scheduled export, in milliseconds. |
| `OTEL_BLRP_MAX_QUEUE_SIZE` | Maximum log records in the queue. |
| `OTEL_BLRP_MAX_EXPORT_BATCH_SIZE` | Maximum log records in a single batch. |
| `OTEL_BLRP_EXPORT_TIMEOUT` | Maximum time for exporting one log batch, in milliseconds. |

Not every Java application uses the OTel Logs SDK directly. If logs flow through a Logback/Log4j appender, bridge, or agent instrumentation, identify the active processor and exporter before tuning these variables. Having a logs pipeline in the Collector does not automatically create a batch log processor inside the application.

## Timeouts Across Layers

Between the application and backend, multiple operations can block, and each timeout protects a different scope:

| Layer | Timeout Example | Scope |
| --- | --- | --- |
| SDK processor | `OTEL_BSP_EXPORT_TIMEOUT` or `OTEL_BLRP_EXPORT_TIMEOUT` | Bounds processing time for one span/log batch at the processor. |
| Metric reader | `OTEL_METRIC_EXPORT_TIMEOUT` | Bounds time for one metric export cycle. |
| OTLP exporter | `OTEL_EXPORTER_OTLP_TIMEOUT` or signal-specific timeout | Bounds export calls to the OTLP endpoint. |
| Collector exporter | Timeout in Collector exporter config | Bounds Collector sends to the backend. |
| Application | HTTP client or business request timeout | Bounds business request latency; does not replace telemetry timeouts. |

Avoid setting all timeouts to the same value out of habit. For instance, an application's HTTP request timeout may be shorter than the time allowed to flush telemetry batches on shutdown. Conversely, an export attempt must not block worker threads indefinitely if the Collector stops responding.

Common OTLP environment variables include:

- `OTEL_EXPORTER_OTLP_TIMEOUT`: shared timeout for OTLP exporters, in milliseconds.
- `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT`: traces-specific timeout if configured.
- `OTEL_EXPORTER_OTLP_METRICS_TIMEOUT`: metrics-specific timeout.
- `OTEL_EXPORTER_OTLP_LOGS_TIMEOUT`: logs-specific timeout.

When per-signal settings are present, check precedence rules for your exporter version. Avoid setting timeouts so short that batches fail frequently, or so long that queues pile up when the Collector is congested.

## Configuration via Environment Variables for Java/Spring Boot

When using the Java agent or SDK autoconfigure supporting standard variables, batching and metric intervals can be tuned without changing code:

```bash
export OTEL_SERVICE_NAME=order-service
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc

# Traces: batch processor
export OTEL_BSP_SCHEDULE_DELAY=5000
export OTEL_BSP_MAX_QUEUE_SIZE=2048
export OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
export OTEL_BSP_EXPORT_TIMEOUT=10000

# Metrics: periodic reader
export OTEL_METRIC_EXPORT_INTERVAL=30000
export OTEL_METRIC_EXPORT_TIMEOUT=10000

# Shared OTLP exporter timeout
export OTEL_EXPORTER_OTLP_TIMEOUT=10000

java -javaagent:/opt/opentelemetry-javaagent.jar -jar app.jar
```

Duration values in these variables are in milliseconds. `OTEL_BLRP_*` variables can be added when the application actually uses the batch log record processor. If building the SDK in code, configure builders directly as shown above or use autoconfiguration; avoid configuring the same parameter in multiple places without understanding precedence.

## Choosing Values Based on Load and Observability Goals

No single parameter set fits every service. Use these guidelines when starting to measure:

| Scenario | Tuning Direction | What to Observe |
| --- | --- | --- |
| Low-traffic service needing fast trace visibility | Lower `scheduleDelay` moderately; keep batches small. | Export latency and export frequency. |
| High-traffic service with stable backend | Increase batch size carefully; size queue to absorb bursts. | Request payload size, CPU, memory, and exporter throughput. |
| Collector frequently slow | Review network, queues, and Collector capacity before raising timeouts. | Export failures, queue saturation, and dropped spans/logs. |
| Metric dashboards need frequent updates | Lower metric export interval if backend handles the load. | Bandwidth, backend load, and metric freshness. |
| Resource-constrained environment | Keep queue/batch moderate and monitor heap. | Memory, GC activity, and dropped telemetry. |

Increasing the queue only delays data loss if sustained telemetry production exceeds export throughput. Increasing batch size can improve throughput at the cost of larger payloads and longer latency for pending batches. Decreasing intervals delivers fresher data at the cost of more exports. Change one parameter group at a time, run representative load, and compare before and after.

## How Does Sampling Affect Batching?

Sampling decides which traces are kept. With head sampling, the decision typically happens when the root span starts; dropped spans do not enter the batch processor like kept data. Thus, sampling reduces load on queues and exporters. However, overly low sampling rates risk missing rare error traces.

Tail sampling at the Collector runs after the SDK has already sent spans. This allows selecting traces by final outcome, yet it does not reduce the volume of spans the application sends to the Collector prior to the decision. If using tail sampling, ensure spans of the same trace route to the same processor and the Collector has enough memory/queues to buffer data during the wait window.

Do not use sampling as the sole fix for an overloaded exporter. First understand span creation rate, export success rate, queue capacity, and Collector throughput; then tune sampling to match observability goals.

## Flushing and Shutdown in Spring Boot

Batch processors may still hold items in their queues when the application stops. The SDK must flush and shut down cleanly within the lifecycle so remaining data is sent within allowed time limits.

When managing the SDK manually in Spring Boot, declare a bean with an appropriate `destroyMethod` or register a callback to close providers when the context stops. Example:

```java
@Bean(destroyMethod = "close")
OpenTelemetrySdk openTelemetrySdk() {
    // Initialize Resource, exporters, processors, and providers here.
    return configuredSdk;
}
```

Closing the SDK at shutdown lets providers flush pending data and release resources according to SDK mechanics. When using the Java agent, let the agent manage SDK lifecycle; do not create a second provider just to call flush manually. Never call flush after every request, as that defeats batching and adds latency to business requests.

Container or orchestrator graceful shutdown grace periods must be long enough for the application to finish shutdown hooks and flush data. If the process is killed immediately or the grace period expires, data left in queues may be lost. Factor in exporter timeouts and real flush duration when setting shutdown windows.

## Testing Batching and Timeouts in a Staging/Test Environment

You can use a Collector with a debug exporter to observe incoming batches. Send bursts of requests over a short window and observe batch timing and span counts. Next, test sparse requests to see the effect of schedule delay.

A controlled test workflow:

1. Configure Resource and OTLP endpoint; verify the Collector receives a single span.
2. Send a burst of consecutive requests; observe batches exported upon hitting batch size or schedule delay.
3. Change metric export interval; confirm metrics arrive on the configured cadence.
4. Generate load above ingestion capacity in test; monitor queues, export errors, and dropped items.
5. Temporarily stop or stall the Collector; observe retries, timeouts, and recovery once the Collector returns.
6. Stop the application via graceful shutdown; verify the final batch flushes within the allowed window.

Never intentionally overload a production backend to test queues. Use a test environment, bounded traffic, and non-sensitive data. When using the debug exporter, remember detailed output can include attributes or log contents; enable it only in appropriate environments.

## Operational Signals to Monitor

- **Queue utilization and dropped telemetry:** queues consistently near full or rising dropped span/log counts indicate the exporter/Collector cannot keep up.
- **Export failures and timeouts:** distinguish connection failures, auth failures, protocol errors, and slow-processing timeouts.
- **Export latency:** single export duration helps reveal backend or Collector slowdowns.
- **Batch size and export frequency:** overly small batches raise call overhead; overly large batches create heavy requests.
- **Metric freshness:** lag from measurement time to backend visibility indicates whether dashboard expectations are met.
- **Memory and garbage collection:** large queues and buffered batches add heap pressure to the application.

The telemetry SDK also emits self-telemetry about export operations depending on configuration and version. Combine exporter logs, internal SDK metrics, and Collector metrics to locate bottlenecks. Do not just check whether data shows up in the backend; monitor dropped telemetry and export latency too.

## Production Configuration Principles

1. Start from data-freshness requirements and real traffic, rather than blindly copying numbers from another environment.
2. Keep queues and batches within memory budgets; ensure `maxExportBatchSize` never exceeds queue capacity.
3. Set timeouts large enough for normal network and Collector response times, yet bounded to prevent indefinite waits.
4. Configure metric export interval based on dashboard freshness needs and backend capacity.
5. Monitor export failures, queue saturation, and dropped telemetry before raising queue sizes or timeouts.
6. Use purposeful sampling and know whether sampling runs in the SDK or Collector.
7. Close SDK/providers on lifecycle shutdown and allow sufficient graceful shutdown time for final flushes.
8. Test under representative load, adjust one parameter at a time, and document the verified configuration.

In Java/Spring Boot applications, batching reduces telemetry export overhead, the metric reader governs measurement freshness, and timeouts cap how long the SDK waits on exporters. Balancing these three configuration groups alongside queues, sampling, and Collector capacity preserves required observability data without placing uncontrolled pressure on the application or backend.

# SimpleLogRecordProcessor, BatchLogRecordProcessor, and Data Export

The OpenTelemetry Logs SDK receives `LogRecord` instances from the application, processes them through a log record processor, and sends them to an exporter. The two commonly used processors in Java are `SimpleLogRecordProcessor` and `BatchLogRecordProcessor`. Both forward log records to an exporter, but they differ in when records are sent, thread usage, batching capability, and behavior under load.

For Java/Spring Boot applications, processor choice directly affects logging latency, resource consumption, and the risk of losing logs when the exporter or Collector is slow. `SimpleLogRecordProcessor` is useful when testing or debugging a small number of logs. `BatchLogRecordProcessor` is usually better suited for production services because it batches multiple records before exporting, reducing send frequency and decoupling business threads from most export work.

## OpenTelemetry Logs Export Flow

A log record can be created directly via the OpenTelemetry Logs API or converted from an existing logging framework like SLF4J/Logback through a compatible appender/bridge. Once received by the SDK, the record flows through the processor and exporter:

```mermaid
flowchart LR
    A[Java Application] --> B[Logs API or Logback bridge]
    B --> C[LoggerProvider]
    C --> D[LogRecordProcessor]
    D --> E[OTLP LogRecordExporter]
    E --> F[OpenTelemetry Collector]
    F --> G[Logs backend]
```

Each component has a distinct responsibility:

- **Logger / Logs API:** creates log records with body, severity, attributes, timestamp, and current context.
- **LoggerProvider:** manages loggers, Resource, and processors.
- **LogRecordProcessor:** decides whether to send immediately or batch records.
- **LogRecordExporter:** sends log records out, typically over OTLP.
- **Collector:** receives, processes, filters, or routes logs to the backend.

A Collector with a logs pipeline does not generate application logs itself. The application still needs a log source and a compatible exporter to send records to the receiver.

## Creating a LogRecord with the OpenTelemetry Logs API

A `LogRecord` can carry body, severity, attributes, and trace context. The following example creates a log directly using the Java Logs API:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;

public class OrderAudit {
    private final Logger logger;

    public OrderAudit(Logger logger) {
        this.logger = logger;
    }

    public void recordCreated(String channel) {
        logger.logRecordBuilder()
                .setSeverity(Severity.INFO)
                .setSeverityText("INFO")
                .setBody("Order created")
                .setAttribute(AttributeKey.stringKey("order.channel"), channel)
                .emit();
    }
}
```

`Severity` is the structured severity level; `severityText` holds the display level string if needed. `body` contains the log content, while attributes provide queryable fields. When a log is created inside a current span, the SDK can attach trace context so the backend links the log to the trace, depending on integration and configuration.

In real applications, do not create a new `LoggerProvider` or exporter for every log. Create the provider at application scope, obtain loggers by instrumentation scope, and inject them into beans that emit logs.

## SimpleLogRecordProcessor

`SimpleLogRecordProcessor` forwards each log record to the exporter as soon as the record is emitted. This approach is simple, easy to observe during experimentation, and does not wait for a batch to fill or a batching schedule interval to expire.

Initialization example:

```java
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.SimpleLogRecordProcessor;

var exporter = OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://localhost:4317")
        .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
        .addLogRecordProcessor(SimpleLogRecordProcessor.create(exporter))
        .build();
```

Because the processor exports each record immediately upon receipt, the cost of calling the exporter can lie on the log-emitting execution path. If the exporter performs slow I/O or the Collector does not respond, logging can increase latency on the calling thread. Therefore, do not select `SimpleLogRecordProcessor` as the default configuration for services handling production traffic.

**Use when:** running integration tests with a few log records, debugging a small example, or directly observing exporter behavior in a test environment.

**Avoid when:** the application logs frequently, handles many concurrent requests, or requires bounded overhead on business threads.

## BatchLogRecordProcessor

`BatchLogRecordProcessor` holds log records in a bounded queue and sends multiple records in batches. The processor can export when the batch reaches its maximum size or when the scheduled wait interval expires. This reduces exporter calls and is usually suitable for continuously running Java/Spring Boot services.

Example configuring an OTLP/gRPC exporter and batch processor:

```java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;

var exporter = OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(Duration.ofSeconds(10))
        .build();

var processor = BatchLogRecordProcessor.builder(exporter)
        .setScheduleDelay(Duration.ofSeconds(1))
        .setMaxQueueSize(2048)
        .setMaxExportBatchSize(512)
        .setExporterTimeout(Duration.ofSeconds(10))
        .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
        .addLogRecordProcessor(processor)
        .build();
```

Values in the example are starting defaults for experimentation, not optimal settings for every workload. Tune them based on log generation rate, Collector capacity, memory limits, and acceptable latency.

## Comparing the Two Processors

| Criterion | SimpleLogRecordProcessor | BatchLogRecordProcessor |
| --- | --- | --- |
| Export timing | Each record is sent immediately when emitted. | Sent in batches when threshold is reached or schedule delay expires. |
| Export latency | Usually low under light load; can be dominated by exporter right on the logging path. | Adds batching delay but reduces number of exporter calls. |
| Business thread impact | May execute export on the log-calling path. | Most export work is handled via a background batch mechanism. |
| Memory | No large batch queue needed. | Uses a bounded queue to hold records awaiting export. |
| When exporter is slow | Can slow down log calls alongside the exporter. | Queue can build up; when full, new records may be dropped. |
| Suitable use cases | Tests, debugging, and small examples. | Continuously running services and real traffic. |

Do not treat batching as a guarantee against losing logs. The queue is bounded; if the sustained record generation rate exceeds export speed, the queue can fill up and records will be dropped. Batching reduces overhead during normal operation, but export errors, queue pressure, and shutdown still need monitoring.

## Tuning Queue, Batch Size, and Timeout

Key parameters of `BatchLogRecordProcessor`:

| Parameter | Meaning | When Increased |
| --- | --- | --- |
| `scheduleDelay` | Scheduled wait interval before exporting the current batch. | Improves batching at low traffic, but logs appear later. |
| `maxQueueSize` | Maximum number of log records held in the queue. | Absorbs bursts better, but uses more memory. |
| `maxExportBatchSize` | Maximum number of records in a single export. | Reduces request frequency, but produces larger requests. |
| `exporterTimeout` | Time limit for one batch export attempt. | Gives the exporter more time, but may hold resources longer when backend is slow. |

Common environment variables for the batch log processor:

| Variable | Meaning |
| --- | --- |
| `OTEL_BLRP_SCHEDULE_DELAY` | Scheduled batching delay, in milliseconds. |
| `OTEL_BLRP_MAX_QUEUE_SIZE` | Maximum number of log records in the queue. |
| `OTEL_BLRP_MAX_EXPORT_BATCH_SIZE` | Maximum number of records in a batch. |
| `OTEL_BLRP_EXPORT_TIMEOUT` | Batch export timeout, in milliseconds. |

Processor timeout and OTLP exporter timeout have different scopes. Processor timeout bounds batch processing time; exporter timeout bounds the network send call to the endpoint. When configuring via environment variables or SDK builders, verify precedence rules for the SDK version in use and avoid setting timeouts too short, which causes batches to fail repeatedly.

Example configuring via environment variables when running the Java agent or SDK autoconfiguration supporting standard properties:

```bash
export OTEL_LOGS_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_BLRP_SCHEDULE_DELAY=1000
export OTEL_BLRP_MAX_QUEUE_SIZE=2048
export OTEL_BLRP_MAX_EXPORT_BATCH_SIZE=512
export OTEL_BLRP_EXPORT_TIMEOUT=10000

java -javaagent:/opt/opentelemetry-javaagent.jar -jar app.jar
```

These variables only take effect when the integration in use reads them. If the application initializes the SDK manually via code, configure the builder or corresponding autoconfiguration; do not assume environment values automatically override custom configuration.

## Configuring the Logs SDK in Spring Boot

For applications managing the SDK themselves, create `SdkLoggerProvider` once and manage it as a Spring bean. Example:

```java
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;
import io.opentelemetry.sdk.resources.Resource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OTelLoggingConfiguration {

    @Bean(destroyMethod = "close")
    SdkLoggerProvider sdkLoggerProvider() {
        var exporter = OtlpGrpcLogRecordExporter.builder()
                .setEndpoint("http://otel-collector:4317")
                .build();
        var processor = BatchLogRecordProcessor.builder(exporter).build();
        return SdkLoggerProvider.builder()
                .setResource(Resource.getDefault().merge(Resource.create(
                        Attributes.of(
                                AttributeKey.stringKey("service.name"), "order-service",
                                AttributeKey.stringKey("service.namespace"), "commerce"))))
                .addLogRecordProcessor(processor)
                .build();
    }

    @Bean
    OpenTelemetry openTelemetry(SdkLoggerProvider loggerProvider) {
        return OpenTelemetrySdk.builder()
                .setLoggerProvider(loggerProvider)
                .build();
    }

    @Bean
    Logger orderLogger(OpenTelemetry openTelemetry) {
        return openTelemetry.getLogsBridge().get("com.example.orders", "1.0.0");
    }
}
```

`SdkLoggerProvider` owns the processor and exporter; `destroyMethod="close"` lets Spring close the provider when the application context stops. `OpenTelemetry` and `Logger` share that provider instead of creating a new SDK per service. If the application already uses the Java agent to manage the SDK, do not create an additional standalone provider just for logs; use the API/bridge and configuration supported by the agent.

In a complete application, the logger provider's Resource should match the Resource used for traces and metrics, especially `service.name`, `service.namespace`, `service.version`, and deployment environment. When creating a dedicated provider, ensure matching Resource and propagation settings so logs can be linked to the right service and trace.

## Exporting Logs from SLF4J/Logback

Many Spring Boot applications already use SLF4J with Logback. You can keep logging through the current facade/framework and use a compatible appender or bridge to forward log events to the OpenTelemetry Logs SDK. This enables incremental adoption without rewriting every `logger.info()` call in business code.

Distinguish two log creation paths:

- **Direct Logs API:** code calls `Logger.logRecordBuilder()` to create a LogRecord.
- **Logging framework bridge/appender:** Logback or a similar framework creates a log event, and the appender converts the event into a LogRecord.

Do not configure both paths to export the same record unintentionally, or the backend may receive duplicate logs. Check whether the bridge/appender shares the same LoggerProvider/processor/exporter or creates its own pipeline. Automatic log collection by the Java agent depends on agent version and enabled instrumentation; do not assume every Spring Boot setup automatically forwards all Logback events to OTLP.

When using a bridge, verify mappings between log levels and OTel severity, body, attributes, MDC, and trace context. Do not dump all MDC into attributes indiscriminately, as that can bloat record size, expose sensitive data, or create many high-cardinality fields.

## Configuring OpenTelemetry Collector to Receive Logs

The Collector needs an OTLP receiver and a `logs` pipeline. Example test configuration using the debug exporter:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

The application uses OTLP/gRPC to send to port `4317`; OTLP/HTTP uses the receiver on port `4318`. The debug exporter is suitable for local/testing to verify Resource, body, severity, and attributes. Do not use detailed debug output in production because logs can contain sensitive information. In real environments, replace it with an exporter to a backend configured with TLS, authentication, retries, and retention policies.

## Flushing and Shutdown to Reduce Log Loss

`BatchLogRecordProcessor` may still hold records in its queue when the application stops. If the process terminates abruptly, unexported records can be lost. With a self-managed SDK, close `SdkLoggerProvider` cleanly in the lifecycle so the processor flushes remaining data and releases the exporter.

In Spring Boot, manage the provider via bean lifecycle, such as `destroyMethod="close"` in the example above. Ensure the application/container graceful shutdown window is long enough for shutdown hooks to complete within allowed limits. Do not call flush after every log or every request, as that defeats batching and increases latency.

If using the Java agent, let the agent manage provider lifecycle. Do not close a global provider from an application bean if that provider is owned by the agent or another runtime.

## Verifying Data and Troubleshooting Errors

After the application sends logs, check the debug exporter or backend:

- Does the log record have the right body?
- Are severity and severity text mapped accurately?
- Does Resource have the expected `service.name` and environment?
- Do attributes have the right data types and contain no secrets?
- Are Trace ID/Span ID attached when the log is emitted inside a current span?
- Does the record appear once or repeat due to multiple appenders/processors?

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| No logs at Collector | Missing Logs SDK/provider, exporter disabled, or `logs` pipeline not declared. | Check log source, `OTEL_LOGS_EXPORTER`, endpoint, and Collector pipeline. |
| Logs appear late | Batch processor waiting for schedule delay or batch not yet full. | Check batch configuration and observe after export interval. |
| Logs dropped under high load | Queue full or exporter unable to keep up with log rate. | Monitor export/drop errors, tune queue/batch, and Collector capacity. |
| Logging slows down requests | Using Simple processor or bridge with heavy synchronous work. | Use batch processor and keep appender/callbacks lightweight. |
| Duplicate logs | Both Logs API and appender/bridge export the same event. | Pick one export path per log source. |
| Missing trace context | Log created outside a current span or bridge does not capture context/MDC. | Check context propagation and bridge correlation capability. |

## Choosing a Processor by Environment

| Environment | Recommended Choice | Goal |
| --- | --- | --- |
| Unit test | Simple processor or in-memory exporter | Inspect LogRecords and mappings directly. |
| Local debugging | Simple with small log volume or Batch with short intervals | Observe data quickly and verify pipeline. |
| Integration/staging | Batch processor with OTLP to Collector | Test batching, queue, timeout, and realistic export. |
| Production | Batch processor with measured, bounded queue/batch/timeout | Reduce overhead, control resources, and handle load steadily. |

The final choice should be based on log throughput, acceptable latency, Collector ingest capacity, and durability requirements. If logs represent mandatory audit data, do not rely solely on an in-memory SDK queue; use durable storage or a logging pipeline that meets those requirements.

## Implementation Guidelines

1. Use `SimpleLogRecordProcessor` for small tests/debugging; prefer `BatchLogRecordProcessor` for continuously running services.
2. Create `SdkLoggerProvider`, processor, and exporter once at application scope.
3. Configure Resource consistently with traces and metrics.
4. Pick a single export path for each log source to prevent duplicates.
5. Tune queue, batch size, schedule delay, and timeout according to real load.
6. Keep LogRecord body/attributes useful, consistently typed, and free of sensitive data.
7. Send over OTLP to the Collector to centralize processing and log routing.
8. Flush/shutdown the provider cleanly in lifecycle and monitor dropped records or failed exports.

`SimpleLogRecordProcessor` enables quick verification of the logging path but can place export overhead directly onto the emit operation. `BatchLogRecordProcessor` buffers records through a bounded queue to reduce overhead and is better suited for continuously operating Java/Spring Boot services. When properly combined with the Logs API or bridge, an OTLP exporter, and a Collector pipeline, the application can export logs with consistent Resource and trace context while controlling latency, memory, and data loss risk.

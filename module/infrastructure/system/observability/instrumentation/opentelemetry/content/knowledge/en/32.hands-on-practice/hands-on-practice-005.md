# Exporting Logs via a Log Bridge and Correlating with Traces

Within a Spring Boot request, traces show which services and dependencies the request traversed, while logs record detailed events observed by application code. When every log record carries the Trace ID and Span ID of the running operation, operators can jump from a trace to related logs and return from an error log directly to the span that produced it.

OpenTelemetry Java supports forwarding log events from logging frameworks into the OpenTelemetry Logs SDK through a log appender. With Logback, an appender converts log events into LogRecords and exports them via OTLP to the Collector. Another mechanism injects Trace ID/Span ID into MDC to print them to stdout or files; this approach only enriches log lines with context, while reading and exporting those logs is handled by a separate logging pipeline.

In the **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY** module, a Java/Spring Boot application collects traces, metrics, and logs with unified context and routes telemetry through the Collector. This hands-on lab builds the pipeline Logback → OpenTelemetry Logs SDK → OTLP → Collector, links log records to active spans, verifies the output, and contrasts direct export with enriching stdout/file logs.

## 1. Expected Outcomes

After this lab, learners can:

1. Configure a Logback appender to forward log events into the OpenTelemetry Logs SDK.
2. Export log records over OTLP to the OpenTelemetry Collector.
3. Share the same OpenTelemetry context for tracing and logging.
4. Confirm that log records carry accurate Trace ID, Span ID, and Resource identity.
5. Distinguish a log appender bridge from MDC correlation.
6. Verify context propagation when requests cross threads or async boundaries.
7. Avoid duplicate log export and avoid placing sensitive data in log attributes.

## 2. Lab Architecture

The primary flow uses an embedded OpenTelemetry SDK to clearly demonstrate provider and exporter ownership:

~~~mermaid
flowchart LR
    REQ[HTTP request] --> SPAN[Active OTel span]
    SPAN --> APP[Spring Boot code]
    APP --> SLF[SLF4J / Logback event]
    SLF --> BRIDGE[OpenTelemetry Logback appender]
    BRIDGE --> LOGSDK[OpenTelemetry Logs SDK]
    LOGSDK --> OTLP[OTLP HTTP exporter]
    OTLP --> COL[OpenTelemetry Collector]
    COL --> BACKEND[Logs backend]
    SPAN --> TRACE[OTLP trace exporter]
    TRACE --> COL
~~~

The Logback appender converts logging framework events into OpenTelemetry log records. The Logs SDK handles processing and exporting records; the appender does not replace LoggerProvider or the exporter itself. Traces and logs must share the same OpenTelemetry context so log events are attached to the active span.

A system may simultaneously write logs to console/file and export logs via OTLP. Both outputs serve different purposes: console/file supports runtime operations and collection by an agent or file receiver; the OTLP log pipeline sends structured records to a backend. If both are enabled, control them so the same log record is not ingested twice.

## 3. Distinguishing Three Commonly Confused Mechanisms

| Mechanism | What does it do? | Does it send logs via OTLP automatically? |
|---|---|---|
| Java Agent Logback MDC instrumentation | Adds `trace_id`, `span_id`, and `trace_flags` to logging event MDC | No |
| Logback MDC context appender/library | Enriches log event MDC with trace context from OpenTelemetry Context | No |
| Logback OpenTelemetry appender | Converts Logback events into OpenTelemetry LogRecords | Yes, when wired to Logs SDK and exporter |

MDC is context attached to a logging event for encoders or appenders to read. It is commonly used to print Trace ID/Span ID into text or JSON logs. MDC enrichment does not mean logs have been sent to the OpenTelemetry Collector.

The Logback OpenTelemetry appender is the actual log bridge: it converts events from Logback to the Logs API/SDK. To export via OTLP, the application must also configure LoggerProvider, LogRecordProcessor, and an OTLP log exporter.

In this lab, the primary flow uses the OpenTelemetry Logback appender. A later section covers MDC enrichment for organizations that prefer keeping stdout/file logs and collecting them with a file receiver.

## 4. Preparing Dependencies

Example Gradle configuration for an embedded SDK:

~~~kotlin
dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:OTEL_VERSION"))
    implementation("io.opentelemetry:opentelemetry-api")
    implementation("io.opentelemetry:opentelemetry-sdk")
    implementation("io.opentelemetry:opentelemetry-exporter-otlp")

    implementation(
        "io.opentelemetry.instrumentation:opentelemetry-logback-appender-1.0:OTEL_INSTRUMENTATION_VERSION"
    )
}
~~~

Replace `OTEL_VERSION` with the OpenTelemetry SDK/API version standardized by the project. Replace `OTEL_INSTRUMENTATION_VERSION` with the OpenTelemetry Java Instrumentation version compatible with your SDK and Logback versions. Instrumentation artifacts follow their own release line; do not assume the OpenTelemetry BOM automatically manages the appender version.

If the application uses Spring Boot dependency management, let Spring Boot manage Spring/Micrometer dependencies and use the OpenTelemetry BOM for the OpenTelemetry artifacts covered by the BOM. Inspect the dependency graph to ensure only one Logback runtime version exists and no unintended duplicate SDKs are pulled in.

If using the Java Agent to provide the OpenTelemetry runtime, choose the Agent-supported integration approach and avoid initializing a separate embedded SDK. Do not combine Agent log appender instrumentation with a manual Logback appender exporting the same log event unless deduplication is in place.

## 5. Configuring Logback to Keep Both Console and OpenTelemetry Output

Spring Boot defaults to Logback. Create or update `logback-spring.xml` under resources:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
    <appender name="CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>
                %d{yyyy-MM-dd'T'HH:mm:ss.SSS} %-5level [%thread] %logger{36} - %msg%n
            </pattern>
        </encoder>
    </appender>

    <appender name="OTEL"
              class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender"/>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
        <appender-ref ref="OTEL"/>
    </root>
</configuration>
~~~

`CONSOLE` continues writing logs to stdout for container runtimes or log agents to collect. The `OTEL` appender forwards log events to the OpenTelemetry Logs SDK once the OpenTelemetry instance is installed. The XML configuration creates the appender; the SDK installation step in the next section supplies the runtime required by the appender.

If you only want to export logs at WARN level and above, configure a level filter on the OTEL appender or logger in Logback. Align this policy with console/file output so logs do not mysteriously appear in only one place.

## 6. Initializing TracerProvider and LoggerProvider with a Shared Resource

Traces and logs must share the same Resource identity, such as `service.name` and `service.version`. Use one shared Resource so the backend recognizes both signals as coming from the same service.

Java example initializing the SDK and installing the Logback appender:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.exporter.otlp.http.logs.OtlpHttpLogRecordExporter;
import io.opentelemetry.exporter.otlp.http.trace.OtlpHttpSpanExporter;
import io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import java.util.concurrent.TimeUnit;

public final class TelemetryBootstrap {

    private TelemetryBootstrap() {}

    public static TelemetryRuntime install() {
        Resource resource = Resource.getDefault().merge(
                Resource.create(Attributes.of(
                        AttributeKey.stringKey("service.name"), "checkout-api",
                        AttributeKey.stringKey("service.version"), "1.0.0"
                )));

        OtlpHttpSpanExporter spanExporter =
                OtlpHttpSpanExporter.builder()
                        .setEndpoint("http://localhost:4318/v1/traces")
                        .build();

        OtlpHttpLogRecordExporter logExporter =
                OtlpHttpLogRecordExporter.builder()
                        .setEndpoint("http://localhost:4318/v1/logs")
                        .build();

        SdkTracerProvider tracerProvider =
                SdkTracerProvider.builder()
                        .setResource(resource)
                        .addSpanProcessor(
                                BatchSpanProcessor.builder(spanExporter).build())
                        .build();

        SdkLoggerProvider loggerProvider =
                SdkLoggerProvider.builder()
                        .setResource(resource)
                        .addLogRecordProcessor(
                                BatchLogRecordProcessor.builder(logExporter).build())
                        .build();

        OpenTelemetrySdk sdk = OpenTelemetrySdk.builder()
                .setTracerProvider(tracerProvider)
                .setLoggerProvider(loggerProvider)
                .build();

        OpenTelemetryAppender.install(sdk);
        return new TelemetryRuntime(sdk, tracerProvider, loggerProvider);
    }

    public static final class TelemetryRuntime implements AutoCloseable {
        private final OpenTelemetrySdk sdk;
        private final SdkTracerProvider tracerProvider;
        private final SdkLoggerProvider loggerProvider;

        private TelemetryRuntime(
                OpenTelemetrySdk sdk,
                SdkTracerProvider tracerProvider,
                SdkLoggerProvider loggerProvider) {
            this.sdk = sdk;
            this.tracerProvider = tracerProvider;
            this.loggerProvider = loggerProvider;
        }

        public OpenTelemetrySdk sdk() {
            return sdk;
        }

        @Override
        public void close() {
            loggerProvider.forceFlush().join(10, TimeUnit.SECONDS);
            tracerProvider.forceFlush().join(10, TimeUnit.SECONDS);
            loggerProvider.close();
            tracerProvider.close();
        }
    }
}
~~~

This is a skeleton example illustrating the components. `TelemetryRuntime` holds the SDK and both providers so the application can pass the SDK via dependency injection and flush/close the exact instances on shutdown. The `localhost:4318` endpoint assumes a Collector receiving OTLP/HTTP on the same host or container network. In Kubernetes or Docker Compose, use the appropriate service DNS instead of `localhost`.

If the application already has a `TracerProvider` and exporter, do not create a second `TracerProvider` solely to export logs. Add `LoggerProvider` to the same `OpenTelemetrySdk` and share the Resource. Each process should have one clear SDK configuration and one lifecycle owner.

## 7. Integrating the SDK into the Spring Boot Lifecycle

In a real application, initialize the SDK once during application bootstrap, before emitting logs that need to be exported. You can manage `TelemetryRuntime` as a Spring bean with a destroy method to flush and close providers when the application context stops.

Example providing `Tracer` to services:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TracingConfiguration {

    @Bean(destroyMethod = "close")
    TelemetryBootstrap.TelemetryRuntime telemetryRuntime() {
        return TelemetryBootstrap.install();
    }

    @Bean
    OpenTelemetry openTelemetry(TelemetryBootstrap.TelemetryRuntime telemetry) {
        return telemetry.sdk();
    }

    @Bean
    Tracer applicationTracer(OpenTelemetry openTelemetry) {
        return openTelemetry.getTracer("com.example.checkout");
    }
}
~~~

The `telemetryRuntime()` bean installs the SDK and Logback appender while Spring initializes the context; some bootstrap logs emitted earlier may go only to the console. Register the bootstrapped `OpenTelemetrySdk` instance as an `OpenTelemetry` bean. Do not create a new SDK inside individual beans or per request. Spring invokes `close()` when the context shuts down so batch processors have a chance to flush queued log records and spans.

If the application uses the Java Agent, let the Agent manage the SDK lifecycle. When a custom appender or bridge is required, use the integration mode supported by the Agent documentation and do not create an extra standalone provider. Check agent startup logs and instrumentation settings to verify whether Logback appender instrumentation is already enabled.

## 8. Emitting Logs Inside an Active Span

A log record is correlated with a trace only when a valid OpenTelemetry span context exists at the moment the log is emitted. HTTP server instrumentation can create server spans automatically; custom business spans can add business boundaries.

Example service emitting logs inside a business span:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
class PaymentService {

    private static final Logger log =
            LoggerFactory.getLogger(PaymentService.class);
    private final Tracer tracer;

    PaymentService(Tracer tracer) {
        this.tracer = tracer;
    }

    void authorize() {
        Span span = tracer.spanBuilder("payment.authorize")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            try {
                log.info("Starting payment authorization");
                // Call the payment provider here.
                log.info("Payment authorization completed");
            } catch (RuntimeException error) {
                span.recordException(error);
                span.setStatus(StatusCode.ERROR);
                log.error("Payment authorization failed", error);
                throw error;
            }
        } finally {
            span.end();
        }
    }
}
~~~

Do not include `paymentMethod`, card numbers, tokens, or personal data in log messages or attributes without policy approval. The example logs only business milestones; IDs can be handled via trace attributes under a separate policy if truly needed and authorized.

When logs are emitted inside a `Scope`, the Logback OpenTelemetry appender captures the current context and attaches Trace ID/Span ID to the LogRecord. Once the Scope is closed or when no valid span exists, logs are still exported, but without trace correlation fields. This is expected behavior for logs outside request context.

## 9. Configuring OTLP Receiver and Logs Pipeline in the Collector

The Collector must enable the OTLP HTTP receiver and declare a `logs` pipeline. Minimal configuration example:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s
    send_batch_size: 512

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
~~~

This fragment illustrates a Collector distribution with an OTLP receiver and debug exporter. In production, replace the debug exporter with a suitable logs backend exporter, configure TLS/authentication, and set memory limits according to actual resource constraints. The Collector requires a `logs` pipeline; enabling a receiver without wiring it into a pipeline will leave logs unprocessed.

If traces are also sent to the same Collector, declare a separate `traces` pipeline sharing the same receiver:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
~~~

Each pipeline handles one signal. The same receiver and processor components can be reused across multiple pipelines if supported by the Collector version's configuration; the `debug` exporter here is purely for lab observation.

## 10. Verifying Endpoints and the OTLP Path

With OTLP/HTTP, the log exporter sends log records to `/v1/logs` and the span exporter sends traces to `/v1/traces`. In the embedded SDK example, full endpoints are configured explicitly per exporter.

If using `OTEL_EXPORTER_OTLP_ENDPOINT` as a base endpoint, the SDK may append signal paths automatically depending on exporter configuration. If using `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT`, check the endpoint semantics of your SDK version to avoid duplicating `/v1/logs`. Do not mix base endpoints and signal-specific endpoints haphazardly.

Verify:

1. The Collector is listening for OTLP/HTTP on the expected address and port.
2. The application can reach the Collector from its network namespace.
3. Exporter and receiver protocols match, e.g., HTTP/protobuf.
4. The `logs` pipeline has a configured exporter.
5. No TLS, authentication, timeout, or refused telemetry errors occur.
6. The Collector can export logs to the target backend.

In Docker Compose, `localhost` inside the application container resolves to that container itself. Use the Collector's service name, such as `http://otel-collector:4318`, if both containers share a network.

## 11. Confirming Log Records Have Trace ID and Span ID

When the Logback appender receives an event inside an active span, the Logs SDK writes trace context into dedicated fields of the OpenTelemetry log data model. Trace ID and Span ID are not merely string attributes; they are correlation fields on the LogRecord.

In the backend, search for log records by:

- `service.name = checkout-api`.
- `Severity = INFO` or `ERROR`.
- Body containing the lab message.
- Trace ID matching the request's Trace ID.
- Span ID matching the active span when the log was emitted.

Open the trace by Trace ID and confirm the `payment.authorize` span covers the timestamps of the log events. If the log has a Trace ID but the trace is missing, check the trace exporter, sampling, retention, and backend routing. If the trace exists but the log lacks a Trace ID, inspect the appender, active context, and how the SDK receives events.

Do not assert a hardcoded Trace ID in tests because every request generates a new ID. Obtain the Trace ID from `SpanContext` in tests or from a response/trace fixture, then cross-check the log against that value.

## 12. MDC Option: Enriching Stdout or File Logs

If an organization prefers to continue using stdout/files and a log agent for collection, trace context can be added to MDC instead of exporting LogRecords directly via OTLP.

With the Java Agent, Logback MDC instrumentation can populate `trace_id`, `span_id`, and `trace_flags` keys on the logging event. Spring Boot can print those keys using:

~~~properties
logging.pattern.level=trace_id=%mdc{trace_id} span_id=%mdc{span_id} trace_flags=%mdc{trace_flags} %5p
~~~

When a request runs inside an active span, log lines appear like:

~~~text
2026-12-05T10:15:30.125 INFO trace_id=4bf92f3577b34da6a3ce929d0e0e4736 span_id=00f067aa0ba902b7 trace_flags=01 PaymentService - Payment authorization completed
~~~

Values in the example merely illustrate the format. When no valid span exists, MDC keys may be absent or empty. Do not fabricate fake Trace IDs to fill these fields.

With an embedded SDK without the Java Agent, you can use `opentelemetry-logback-mdc-1.0` from a compatible instrumentation release line:

~~~kotlin
implementation(
    "io.opentelemetry.instrumentation:opentelemetry-logback-mdc-1.0:OTEL_INSTRUMENTATION_VERSION"
)
~~~

This library provides an appender wrapper to add trace context to logging events:

~~~xml
<appender name="CONSOLE"
          class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
        <pattern>%d %-5level trace_id=%X{trace_id} span_id=%X{span_id} %msg%n</pattern>
    </encoder>
</appender>

<appender name="OTEL_CONTEXT"
          class="io.opentelemetry.instrumentation.logback.mdc.v1_0.OpenTelemetryAppender">
    <appender-ref ref="CONSOLE"/>
</appender>

<root level="INFO">
    <appender-ref ref="OTEL_CONTEXT"/>
</root>
~~~

This wrapper enriches logging events with trace context so encoders can read it; it does not forward logs to the OpenTelemetry Logs SDK. In this configuration, `root` references the wrapper, and the wrapper references the console appender. Do not reference both the wrapper and console directly from `root` unless you intend to log every event twice.

With the Java Agent, MDC instrumentation inserts values into the logging event's MDC copy; this does not necessarily mean `MDC.get("trace_id")` in application code will return a value. Read the keys through Logback patterns/encoders as shown, rather than relying on reading thread-local MDC from business code.

Do not confuse the MDC appender class in package `logback.mdc` with the Logback OpenTelemetry log appender class in package `logback.appender`, as the two components serve different purposes.

If using a JSON encoder, emit `trace_id`, `span_id`, and `trace_flags` as separate JSON fields rather than concatenating them into the message text. A Collector `filelog` receiver can parse the JSON and map `trace_id` and `span_id` into the dedicated Trace ID/Span ID fields of the OpenTelemetry LogRecord. If left merely as attributes, backends may not recognize automatic trace correlation.

## 13. Collecting Stdout/File Logs with the Collector

When choosing the stdout/file workflow, a log agent or Collector `filelog` receiver reads files/streams, parses JSON, and transforms data into OpenTelemetry log records. The pipeline must:

1. Read the correct file or container log stream.
2. Parse JSON or text patterns.
3. Map timestamp and severity.
4. Map service identity into Resource attributes.
5. Move `trace_id` and `span_id` into log record trace context fields.
6. Drop duplicate or unnecessary fields.
7. Export log records to the backend.

This flow differs from the Logback OTLP appender: in the stdout/file workflow, the logging framework writes to a stream and the Collector/agent reads it back. In the direct appender workflow, Logback passes events straight to the Logs SDK inside the JVM and the exporter sends OTLP.

Do not configure both a file receiver and a direct OTLP appender for the same output unless the backend handles deduplication. If both paths remain active during migration, tag each source/pipeline separately for comparison and disable one path once migration completes.

## 14. Trace Context Correlation Does Not Replace Context Propagation

A log appender only reads whatever context is active at the moment a log event is emitted. It does not automatically propagate context across HTTP requests, executors, `CompletableFuture`, Reactor, or message brokers.

Example of a task running on a thread pool without carrying context:

~~~java
executor.submit(() -> {
    log.info("Background task started");
});
~~~

If context is not propagated to the task, logs may lack Trace ID/Span ID even though the task originated from a traced request. Use instrumentation or the `Context` propagation API suited to your executor, reactive, or message boundary; do not rely on manual MDC copying to replace OpenTelemetry `Context`.

With async logging, check which thread invokes the appender. If Logback's `AsyncAppender` transfers the event to a worker thread before the bridge reads the current context, the context may no longer exist on the worker thread. Ensure context is captured at logging-event creation time or test the exact appender ordering in your real configuration.

## 15. Sampling and Log Correlation

Trace sampling and log export are two separate decisions:

- The Logback appender can export log records even when the trace is not retained by the sampler.
- A log record may contain a Trace ID/Span ID whose trace does not exist in the trace backend if the trace was head-sampled out.
- If logs are retained longer than traces, some log correlation links may point to traces past retention.
- If log sampling/filtering drops `ERROR` records, the trace may still exist while lacking diagnostic detail.

Define policies for logs and traces together. Typically, retain `ERROR`/`WARN` per policy, apply volume limits to `INFO`/`DEBUG`, and choose trace sampling based on investigation requirements. Never assume trace sampling automatically reduces log volume or that log filters alter trace sampling.

## 16. Testing the Appender with Test Logs

Once the application starts, trigger a request through the controller and `PaymentService`. Emit an `INFO` log inside an active span, then verify:

1. The console appender still prints logs as before.
2. The `OTEL` appender receives the same event.
3. The Collector debug exporter receives the log signal.
4. The log record has Resource `service.name = checkout-api`.
5. Log body, severity, and logger name match the emitted event.
6. Trace ID and Span ID match the span active when the log occurred.
7. The trace pipeline also receives the corresponding span.

You can also emit a log outside request context. That log is still exported, though it is not expected to have a Trace ID/Span ID. Tests must distinguish this case from an appender malfunction.

## 17. Testing with an In-Memory Log Exporter

In unit/component tests, you can verify the Logs SDK using `InMemoryLogRecordExporter` if the OpenTelemetry Java SDK version provides that testing exporter. Create an isolated `SdkLoggerProvider`, attach `SimpleLogRecordProcessor`, emit a log record, and inspect `LogRecordData` to assert body, severity, Resource, and trace context.

If testing the Logback bridge itself, configure the Logback appender in the test and install the `OpenTelemetry` instance into the appender. Tests that invoke `LogRecordBuilder` directly only verify the Logs SDK; they do not prove the Logback appender is wired properly.

With `BatchLogRecordProcessor`, call `forceFlush` and wait for completion before asserting. Do not use fixed sleeps, since export timing depends on batch scheduling and load.

An integration test against a test Collector instance is still required to validate OTLP HTTP payloads, networking, receiver pipelines, and exporter/backend routing. An in-memory exporter does not exercise those layers.

## 18. Avoiding Duplicate Log Exports

A log event can be exported multiple times if:

- Java Agent Logback appender instrumentation and a manually declared appender both forward to the Logs SDK.
- Two Logback appenders forward to two `LoggerProvider`s targeting the same endpoint.
- The application exports OTLP directly while a log agent reads stdout/files containing the same event.
- A logging bridge and an appender wrapper are nested or attached twice.

Check for log duplication using a unique marker message in a test environment. Emit exactly one event, then count the resulting `LogRecord`s in the Collector or backend. If two records appear, inspect the appender list, Agent instrumentation settings, and file receiver pipelines.

Do not disable all logging instrumentation to fix duplicates before identifying which export path produces the second record. Choose one primary path per source and signal.

## 19. Limiting Payloads and Protecting Data

Log events typically contain more data than spans. Capturing entire MDC maps, arguments, markers, stack traces, or message parameters can create large payloads and expose sensitive data.

Principles:

- Do not log passwords, access tokens, session cookies, or authorization headers.
- Do not record raw request/response bodies without a policy and redaction.
- Capture only required MDC keys.
- Limit message lengths and attribute counts.
- Do not add high-cardinality user IDs/request IDs to metric dimensions; log attributes must also be governed by retention and indexing policies.
- Use appropriate severity levels to avoid log storms in production.
- Ensure the log backend enforces access control and policy-compliant retention.

Trace ID/Span ID are correlation identifiers, not credentials. However, they can link multiple events across a user workflow, so appropriate access and retention policies still apply.

## 20. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Logs appear in console but not at Collector | OTEL appender did not install SDK or LoggerProvider/exporter unconfigured | Check `install()`, provider, processor, and endpoint |
| Collector receives traces but not logs | Missing `logs` pipeline or log exporter not sending OTLP | Check LoggerProvider, OTLP logs exporter, and Collector pipeline |
| Log has body but lacks Trace ID | Log emitted outside active span or context not propagated | Check `Span.current()`, `Scope`, and async boundaries |
| Trace ID in console but absent in OTLP log | Only MDC enrichment enabled, log appender not enabled | Add log bridge/exporter or use filelog pipeline with mapping |
| Log has Trace ID but trace is missing | Trace sampled out or past retention | Check sampler and trace backend retention |
| Log appears twice | Agent and appender/file receiver both exporting | Inspect appender refs and pipeline sources |
| Logs lost on shutdown | Batch queue unflushed or process exited too fast | Flush LoggerProvider and increase graceful shutdown window |
| Log records lack `service.name` | Resource not attached to LoggerProvider | Share the same Resource across tracer and logger providers |
| Async logs miss context | Context lost crossing executor/appender thread | Check context propagation and async appender ordering |
| Collector refuses logs | Queue/memory/backend overloaded or receiver not ready | Monitor refused counts, queues, and exporter errors |

## 21. Implementation Checklist

1. Choose either direct OTLP log appender or stdout/file + MDC enrichment; designate one primary flow.
2. Pin Logback appender/MDC bridge versions compatible with your SDK and Logback.
3. Configure LoggerProvider, LogRecordProcessor, and OTLP log exporter.
4. Share the Resource identity with TracerProvider.
5. Install the OpenTelemetry instance into the Logback appender before logs requiring export occur.
6. Ensure the Collector has an OTLP receiver and `logs` pipeline.
7. Emit logs inside an active span and verify Trace ID/Span ID on the LogRecord.
8. Test logs outside spans, async tasks, and error paths.
9. Flush/close providers during graceful shutdown.
10. Check for duplicate exports, payload size, redaction, and retention.

With **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, the log bridge creates a path from Logback events to the OpenTelemetry Logs SDK and OTLP. When a log event is emitted inside an active span, the bridge attaches Trace ID/Span ID to the log record so the backend correlates both signals. MDC enrichment is an alternative for keeping trace context in stdout/file logs; it only inserts correlation fields into log output and requires a Collector or log agent to collect them separately. Choosing the right mechanism, sharing the Resource, preserving OpenTelemetry Context, and verifying the `logs` pipeline enables cross-service request investigation with both traces and logs.

## References

- [OpenTelemetry Java instrumentation ecosystem](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry Logback appender](https://github.com/open-telemetry/opentelemetry-java-instrumentation/tree/main/instrumentation/logback/logback-appender-1.0/library)
- [OpenTelemetry Logback MDC instrumentation](https://github.com/open-telemetry/opentelemetry-java-instrumentation/tree/main/instrumentation/logback/logback-mdc-1.0/library)
- [OpenTelemetry Java Agent logger MDC instrumentation](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/docs/logger-mdc-instrumentation.md)

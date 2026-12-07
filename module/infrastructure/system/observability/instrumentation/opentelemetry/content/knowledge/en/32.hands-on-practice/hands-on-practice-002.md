# Manual SDK Initialization for a Standalone Java Application

The OpenTelemetry Java SDK can be initialized directly inside a Java application without the Java agent or a Spring Boot starter. The application manually creates the Resource, TracerProvider, MeterProvider, LoggerProvider, exporters, processors, readers, and propagators, and then injects the OpenTelemetry instance into business classes. This approach fits command-line tools, batch workers, schedulers, or small services that require explicit control over telemetry lifecycle.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, a Java/Spring Boot application collects traces, metrics, and logs with unified context and exports them via OTLP to the Collector. This hands-on lab builds a standalone Java program: declaring dependencies with the BOM, manually initializing the SDK, creating spans/counters/histograms/log records, propagating context, shutting down the SDK properly, and inspecting the data at the Collector.

## 1. Lab Objectives and Architecture

After completing this lab, you can:

- Distinguish the OpenTelemetry API from the SDK implementation.
- Create a Resource describing the service.
- Initialize TracerProvider, MeterProvider, and LoggerProvider.
- Configure OTLP exporters for traces, metrics, and logs.
- Register BatchSpanProcessor, PeriodicMetricReader, and BatchLogRecordProcessor.
- Configure W3C Trace Context and Baggage propagators.
- Record spans, counters, histograms, and log records within the same context.
- Flush/shutdown providers when the application exits.
- Verify that telemetry has arrived at the Collector.

Data flow:

```mermaid
flowchart TD
    A[Standalone Java main] --> B[OpenTelemetrySdk]
    B --> C[TracerProvider]
    B --> D[MeterProvider]
    B --> E[LoggerProvider]
    C --> F[BatchSpanProcessor]
    D --> G[PeriodicMetricReader]
    E --> H[BatchLogRecordProcessor]
    F --> I[OTLP gRPC exporters]
    G --> I
    H --> I
    I --> J[OpenTelemetry Collector]
    J --> K[Trace backend]
    J --> L[Metrics backend]
    J --> M[Logs backend]
    K --> N[Query / dashboard]
    L --> N
    M --> N
```

In this lab, the Java process initializes the SDK itself and sends all three signals over OTLP/gRPC to a Collector on localhost. No Java agent is needed. If later deployed on Spring Boot, the same bootstrap logic can be managed by a Spring bean and injected into services.

## 2. Prerequisites

Prepare:

- JDK 17 or higher for this example; if the project uses a different baseline, check the compatibility of the OpenTelemetry Java SDK and exporters.
- Maven 3.8+ or an equivalent build tool.
- OpenTelemetry Collector with an OTLP receiver and an exporter for lab inspection.
- OTLP gRPC port, illustrated here as the default `4317`, reachable from the Java process.
- An IDE or terminal to run the program.

Verify the actual runtime:

```bash
java -version
mvn -version
```

Do not rely on the IDE's JDK version as proof if the application runs under a different JDK in a terminal or container.

## 3. Creating the Maven Project and Managing Versions with BOM

Create a project with this structure:

```text
otel-standalone/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── otel/
                        └── StandaloneApp.java
```

Declare the OpenTelemetry BOM to keep the API, SDK, and exporters on the same release line:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>otel-standalone</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <otel.version>1.x.y</otel.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>io.opentelemetry</groupId>
                <artifactId>opentelemetry-bom</artifactId>
                <version>${otel.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-api</artifactId>
        </dependency>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-sdk</artifactId>
        </dependency>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-sdk-logs</artifactId>
        </dependency>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-exporter-otlp</artifactId>
        </dependency>
    </dependencies>
</project>
```

`1.x.y` is a placeholder. Replace both occurrences with an OpenTelemetry Java release selected and tested by the project; do not use a hypothetical version in an actual build. Using the same BOM prevents the API, SDK, logs SDK, and exporter from resolving to incompatible versions.

If the application only needs traces and metrics, the logs SDK and corresponding logs exporter can be omitted. This lab configures all three signals to demonstrate how they share the Resource and trace context.

Check dependency resolution after choosing a version:

```bash
mvn dependency:tree
```

Ensure no multiple OpenTelemetry release lines are pulled in transitively by another dependency. The Java agent, if used in another environment, is a separate artifact and is not automatically managed by this BOM.

## 4. Initializing a Shared Resource

The Resource describes the entity emitting telemetry. Resource attributes are attached to the telemetry of the corresponding provider, such as service name, service version, and environment.

Create the Resource before creating the providers:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "standalone-worker",
        AttributeKey.stringKey("service.version"), "1.0.0",
        AttributeKey.stringKey("deployment.environment.name"), "local"
    ))
);
```

In this example, `service.name` identifies the service in the backend. Use a stable name across runs of the same service; do not include process ID, request ID, or username in the service name. Service name, version, and environment can be read from environment variables or application configuration instead of being hard-coded.

A Resource is not a span attribute. A Resource describes the process or service emitting telemetry; span attributes describe a specific operation. Do not attach per-request changing data to the Resource.

## 5. Configuring OTLP Exporters

Each signal has its own exporter. For the local lab, use the OTLP/gRPC endpoint:

```text
http://localhost:4317
```

The corresponding Java exporters:

- `OtlpGrpcSpanExporter` for traces.
- `OtlpGrpcMetricExporter` for metrics.
- `OtlpGrpcLogRecordExporter` for logs.

Example:

```java
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;

String endpoint = System.getenv().getOrDefault(
    "OTEL_EXPORTER_OTLP_ENDPOINT",
    "http://localhost:4317"
);

OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint(endpoint)
    .build();

OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint(endpoint)
    .build();

OtlpGrpcLogRecordExporter logExporter = OtlpGrpcLogRecordExporter.builder()
    .setEndpoint(endpoint)
    .build();
```

This is a gRPC endpoint; do not append HTTP paths such as `/v1/traces`. If using OTLP/HTTP, select the appropriate HTTP exporter and HTTP receiver endpoint/port; do not merely change the port while keeping the gRPC exporter.

In production, configure TLS, authentication headers, timeouts, and proxies according to your environment. Do not disable certificate verification to work around connection errors. If traces, metrics, and logs require separate endpoints, configure each exporter individually rather than sharing a single endpoint variable.

## 6. Creating TracerProvider and BatchSpanProcessor

TracerProvider manages tracers, samplers, and span processors. BatchSpanProcessor batches ended spans and sends them through the exporter, avoiding direct network I/O on the request path.

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .setSampler(
        Sampler.parentBased(Sampler.traceIdRatioBased(1.0))
    )
    .addSpanProcessor(
        BatchSpanProcessor.builder(spanExporter).build()
    )
    .build();
```

The lab sampler uses a ratio of 1.0 to easily observe every trace in a small workload. Do not keep 100% of traces by default in production. Choose a sampling policy based on traffic volume, storage budget, investigation requirements, and parent trace decisions.

The parent-based sampler preserves the sampling decision of the parent context for child spans. This keeps downstream services consistent when trace context is propagated properly.

## 7. Creating MeterProvider and PeriodicMetricReader

MeterProvider manages instruments and aggregations. PeriodicMetricReader collects metrics on a schedule and calls the metric exporter.

```java
import java.time.Duration;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

PeriodicMetricReader metricReader = PeriodicMetricReader.builder(metricExporter)
    .setInterval(Duration.ofSeconds(15))
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(metricReader)
    .build();
```

A 15-second reader interval means SDK collection/export is scheduled at that interval; it does not guarantee dashboards refresh exactly every 15 seconds due to batching, export, network, and backend indexing delays. For Prometheus pull, the scrape interval is controlled by the scraper and follows a different model.

If you forget to call `registerMetricReader(metricReader)`, instruments can still be created and recorded in-process, but they will not be collected or exported by this reader.

## 8. Creating LoggerProvider and BatchLogRecordProcessor

The Logs SDK provides LoggerProvider and log record processors so applications can emit log records via the OpenTelemetry Logs API.

```java
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    .addLogRecordProcessor(
        BatchLogRecordProcessor.builder(logExporter).build()
    )
    .build();
```

If the application already uses Logback or Log4j2, you can choose a compatible logging bridge/appender to emit log records. Avoid sending the same event through both an OTLP appender and a stdout/filelog path unintentionally, as the backend may receive duplicates.

Do not log passwords, access tokens, cookies, raw request bodies, or personal information into log records. Log records and traces may be stored in different backends with varying retention periods; apply data minimization at the source.

## 9. Assembling Providers into OpenTelemetrySdk

After creating the providers, assemble them into a single SDK instance and configure propagators:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.sdk.OpenTelemetrySdk;

TextMapPropagator propagator = TextMapPropagator.composite(
    W3CTraceContextPropagator.getInstance(),
    W3CBaggagePropagator.getInstance()
);

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .setPropagators(ContextPropagators.create(propagator))
    .build();
```

In the lab, keep the SDK instance and inject `OpenTelemetry` into classes that need instrumentation. This makes dependencies explicit and simplifies testing. Only register a global instance when third-party libraries require `GlobalOpenTelemetry`; global registration should happen only once per process, and you should avoid mixing multiple SDK instances without clear ownership.

## 10. Creating Tracer, Meter, and Logger

Once the SDK is initialized, obtain API objects using a stable instrumentation scope name:

```java
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.logs.Logger;

Tracer tracer = openTelemetry.getTracer(
    "com.example.otel.standalone",
    "1.0.0"
);

Meter meter = openTelemetry.getMeter(
    "com.example.otel.standalone",
    "1.0.0"
);

Logger logger = openTelemetry.getLogsBridge().get(
    "com.example.otel.standalone",
    "1.0.0"
);
```

The instrumentation scope name is typically the package or library name creating the telemetry. The scope version describes the instrumentation version; it differs from the Resource's `service.version`.

## 11. Declaring Instruments Before Running Workload

Create counters and histograms once, then reuse them:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.DoubleHistogram;

AttributeKey<String> jobTypeKey = AttributeKey.stringKey("job.type");
AttributeKey<String> resultKey = AttributeKey.stringKey("job.result");

Attributes successAttributes = Attributes.of(
    jobTypeKey, "reconcile",
    resultKey, "success"
);

LongCounter jobsProcessed = meter.counterBuilder("jobs.processed")
    .setDescription("Number of processed jobs")
    .build();

DoubleHistogram jobDuration = meter.histogramBuilder("job.duration")
    .setDescription("Job processing duration")
    .setUnit("s")
    .build();
```

Attribute values should have low and stable cardinality. Do not use job ID, user ID, request ID, or trace ID as metric dimensions. If you need to correlate a metric measurement with a trace, record the measurement while the span is current and use exemplars if supported by the SDK and backend.

## 12. Executing an Operation with Traces, Metrics, and Logs

The example below creates a span, records a counter/histogram, and emits a log record within the same Scope. When the log record is created in the current context, the SDK can attach trace/span context so the backend correlates the log with the trace.

```java
import java.util.concurrent.ThreadLocalRandom;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;
import io.opentelemetry.api.logs.Severity;

void processJob() {
    long startedAt = System.nanoTime();
    Span span = tracer.spanBuilder("job.reconcile")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("job.type", "reconcile");
        try {
            // Replace with actual application business logic.
            performWork();

            jobsProcessed.add(1, successAttributes);
            logger.logRecordBuilder()
                .setSeverity(Severity.INFO)
                .setBody("Job reconciliation completed")
                .emit();
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Job processing failed");
            logger.logRecordBuilder()
                .setSeverity(Severity.ERROR)
                .setBody("Job reconciliation failed")
                .emit();
            throw error;
        } finally {
            double seconds = (System.nanoTime() - startedAt) / 1_000_000_000.0;
            jobDuration.record(
                seconds,
                Attributes.of(jobTypeKey, "reconcile")
            );
        }
    } finally {
        span.end();
    }
}

void performWork() {
    // Simulate a short piece of work in the lab.
    try {
        Thread.sleep(ThreadLocalRandom.current().nextInt(20, 80));
    } catch (InterruptedException error) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Job interrupted", error);
    }
}
```

This snippet is placed inside a class holding the `tracer`, `logger`, `jobsProcessed`, `jobDuration`, and `successAttributes` fields. The histogram is recorded in the inner `finally` block while the span is still current; the Scope is closed only afterward so the SDK can capture trace context for exemplars if filtering/aggregation supports it. The counter increments only when the job succeeds, while the histogram records duration for both success and failure.

Do not call network exporters directly on the span or request path. Batch processors and the metric reader handle sending data asynchronously according to SDK configuration.

## 13. Propagation: Testing Context Injection and Extraction

Propagators are configured in the SDK in step 9. For a custom HTTP client that is not auto-instrumented, inject context into headers before sending:

```java
Map<String, String> headers = new HashMap<>();
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();

TextMapSetter<Map<String, String>> setter =
    (carrier, key, value) -> carrier.put(key, value);

propagator.inject(Context.current(), headers, setter);
```

On the receiving side, extract headers and use the context as the parent when creating a span:

```java
TextMapGetter<Map<String, String>> getter = new TextMapGetter<>() {
    @Override
    public Iterable<String> keys(Map<String, String> carrier) {
        return carrier.keySet();
    }

    @Override
    public String get(Map<String, String> carrier, String key) {
        return carrier.get(key);
    }
};

Context parent = propagator.extract(Context.root(), headers, getter);
Span serverSpan = tracer.spanBuilder("remote.operation")
    .setParent(parent)
    .setSpanKind(SpanKind.SERVER)
    .startSpan();
```

This is an in-memory carrier example to test the propagator. HTTP header names are case-insensitive; for real transport, use an appropriate carrier/interceptor and check whether proxies forward headers. If the HTTP client/server is already auto-instrumented, do not add duplicate manual inject/extract logic.

## 14. Completing the Bootstrap Class and Shutdown

Providers, readers, and exporters hold threads and background resources. The application must shut them down when the process exits so pending batches are flushed according to SDK capabilities.

One way to organize this is to hold the providers inside a runtime object:

```java
public final class TelemetryRuntime implements AutoCloseable {
    private final SdkTracerProvider tracerProvider;
    private final SdkMeterProvider meterProvider;
    private final SdkLoggerProvider loggerProvider;
    private final OpenTelemetrySdk openTelemetry;

    public TelemetryRuntime(
            SdkTracerProvider tracerProvider,
            SdkMeterProvider meterProvider,
            SdkLoggerProvider loggerProvider,
            OpenTelemetrySdk openTelemetry) {
        this.tracerProvider = tracerProvider;
        this.meterProvider = meterProvider;
        this.loggerProvider = loggerProvider;
        this.openTelemetry = openTelemetry;
    }

    public OpenTelemetry getOpenTelemetry() {
        return openTelemetry;
    }

    @Override
    public void close() {
        loggerProvider.close();
        meterProvider.close();
        tracerProvider.close();
    }
}
```

In the example, each provider is closed explicitly so lifecycle ownership is clear. Check the API of the release in use and call shutdown/close according to the SDK contract. Do not close providers after each operation; providers live for the entire application lifecycle.

Register a shutdown hook:

```java
TelemetryRuntime telemetry = createTelemetryRuntime();
Runtime.getRuntime().addShutdownHook(
    new Thread(telemetry::close, "otel-shutdown")
);
```

If the application has its own shutdown coordinator, integrate with that lifecycle instead of creating multiple shutdown hooks. With Spring Boot, manage the runtime object as a singleton bean and close it when the ApplicationContext stops.

## 15. Configuring the Collector for the Local Lab

The Java process requires a Collector with an OTLP/gRPC receiver. Example minimal configuration using the debug exporter to observe data in the terminal:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      exporters: [debug]
    logs:
      receivers: [otlp]
      exporters: [debug]
```

This config is solely for the local lab and requires a Collector distribution with the OTLP receiver and debug exporter. Validate using the exact binary/version being run. The debug exporter may print sensitive attributes or log bodies; do not use `detailed` verbosity with production data.

Ensure the Collector is listening on port `4317` and the Java process can reach `localhost:4317`. If Java runs in a separate container, `localhost` points to the Java container itself; use the Collector's hostname or service name.

## 16. Writing the Main Class and Running the Lab

The main class executes in this order:

1. Create the Resource.
2. Create the three OTLP exporters.
3. Create TracerProvider, MeterProvider, and LoggerProvider.
4. Create OpenTelemetrySdk and propagators.
5. Obtain Tracer, Meter, and Logger.
6. Create instruments.
7. Run several operations.
8. Close providers before the process exits.

Main skeleton:

```java
public final class StandaloneApp {
    public static void main(String[] args) throws Exception {
        TelemetryRuntime telemetry = createTelemetryRuntime();
        Runtime.getRuntime().addShutdownHook(
            new Thread(telemetry::close, "otel-shutdown")
        );

        OpenTelemetry openTelemetry = telemetry.getOpenTelemetry();
        // Initialize business classes with openTelemetry and run workload.
        runJobs(openTelemetry);
    }
}
```

Organize the bootstrap snippets above into methods or factories in the same project. Then start the Collector first and run the application:

```bash
mvn compile exec:java -Dexec.mainClass="com.example.otel.StandaloneApp"
```

This command assumes the project configures the Maven Exec Plugin or the IDE environment has the corresponding main class configured. If the plugin is not declared, you can run the main class from your IDE or add a pinned plugin version.

## 17. Verifying the Three Signals at the Collector

When the application runs, the Collector debug output should show data for each signal:

| Signal | Indicators to look for | What to verify |
|---|---|---|
| Traces | Span `job.reconcile`, trace ID, span ID, Resource | Span has ended and BatchSpanProcessor has flushed |
| Metrics | `jobs.processed`, `job.duration` with datapoints | MetricReader is registered and collection interval elapsed |
| Logs | Log body `Job reconciliation completed` and INFO severity | LoggerProvider and BatchLogRecordProcessor were created |

Check that the Resource has `service.name=standalone-worker` and the expected instrumentation scope. For log correlation, confirm the log record was created while the span was current and the backend/Collector preserves trace context fields.

The periodic metric reader may require waiting across an export interval. When tests finish too quickly, let the workload run long enough or call flush/shutdown via the SDK API so pending data is processed.

## 18. Testing Failure Scenarios

After the happy path works, test each scenario:

| Test | Expected Result |
|---|---|
| Stop Collector before running app | Exporter logs errors/retries; business logic continues according to policy |
| Change endpoint to an unlistened port | No data arrives at Collector; exporter logs indicate transport failure |
| Unregister MetricReader | Counter/histogram are not exported by this reader |
| Omit calling `span.end()` | Span may not be exported by the processor |
| Set sampler to always-off | Trace is not exported per sampler; metrics/logs can still work |
| Throw RuntimeException in operation | Span has ERROR status and exception event; error log is emitted |
| Exit process immediately after recording | Risk of losing unflushed batches if shutdown is not executed properly |
| Create two independent providers | Telemetry may go to two export paths or one provider lacks a reader |

Change only one condition at a time to observe the affected boundary clearly. Do not trigger connection errors to test against a production Collector.

## 19. Common Initialization Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No traces | Span not ended, sampler drops trace, or span processor missing | Check lifecycle, sampler, and BatchSpanProcessor |
| No metrics | MetricReader not registered or a different provider used | Check MeterProvider ownership and reader |
| No logs | LoggerProvider/processor/exporter not configured | Check Logs SDK dependency and logs pipeline |
| Cannot connect to Collector | Wrong endpoint, port, protocol, or TLS | Verify gRPC 4317 and actual receiver |
| Class/method errors at runtime | API, SDK, and exporter version skew | Use BOM and inspect dependency tree |
| Delayed data arrival | Batch processor/periodic reader/indexing delay | Check interval, flush, and backend ingestion |
| Duplicate spans | Manual instrumentation duplicates auto-instrumentation | Choose one owner for each boundary |
| Log lacks trace context | Log emitted outside Scope or bridge misses current context | Emit log while span is current and check bridge |
| Metric has series but does not increment | Code never calls add/record or query uses wrong temporality | Check call site and query |
| Shutdown loses data | Provider stopped too early or not closed properly | Close providers along lifecycle and verify flush |

## 20. Moving Bootstrap into a Spring Boot Application

Although this lab uses a standalone Java main class, the same pattern applies to Spring Boot:

- Create a singleton bean managing the OpenTelemetry SDK/runtime.
- Create providers and exporters once when the ApplicationContext starts.
- Inject `OpenTelemetry`, `Tracer`, `Meter`, or `Logger` into services that need them.
- Manage shutdown with `@PreDestroy` or an appropriate lifecycle bean.
- Source endpoint, Resource, and sampling settings from application properties or environment variables.
- If a Java agent or starter already creates a provider, establish clear ownership before creating another provider manually.

Do not create the SDK inside controllers, request-scoped services, or on every job run. The SDK/provider is a process-level resource, not a request-level resource.

## 21. Lab Completion Checklist

- [ ] JDK runtime and Maven versions are verified.
- [ ] OpenTelemetry BOM is pinned to the chosen version.
- [ ] API, SDK, Logs SDK, and OTLP exporter dependencies resolve consistently.
- [ ] Resource includes service name, version, and environment.
- [ ] TracerProvider has a sampler and BatchSpanProcessor.
- [ ] MeterProvider has a PeriodicMetricReader and exporter.
- [ ] LoggerProvider has a BatchLogRecordProcessor and exporter.
- [ ] OpenTelemetrySdk combines all providers and W3C propagators.
- [ ] Tracer, Meter, and Logger are created once and reused.
- [ ] Operation records span, counter, histogram, and log record.
- [ ] Collector receives traces, metrics, and logs.
- [ ] Providers are closed along the application lifecycle.
- [ ] No secrets/PII or high-cardinality metric dimensions exist.
- [ ] Tested at least one exporter failure scenario and one sampling scenario.

## 22. Key Takeaways

- The API defines how applications generate telemetry; the SDK provides providers, processors, readers, and exporters.
- Initialize the Resource first to attach consistent service identity across all signals.
- TracerProvider requires a sampler and span processor; MeterProvider requires a metric reader; LoggerProvider requires a log record processor.
- Separate OTLP exporters for traces, metrics, and logs must be wired to their corresponding providers.
- PeriodicMetricReader exports periodically; do not expect metrics to appear immediately at the `record` call.
- Use W3C Trace Context/Baggage propagators to transmit context across protocols.
- Emit logs while a span is current to support trace/log correlation.
- Create instruments and providers once at process level and inject them into business code.
- Use the BOM to align API, SDK, Logs SDK, and exporter versions.
- Close providers at process shutdown to process pending data according to the SDK lifecycle.
- Verify all three signals end-to-end at the Collector; a successful trace does not prove that metrics and logs also work.

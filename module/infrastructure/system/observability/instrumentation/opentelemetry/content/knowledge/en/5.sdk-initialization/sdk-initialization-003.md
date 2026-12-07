# OpenTelemetry and OpenTelemetrySdk in Application Code

When integrating OpenTelemetry into a Java/Spring Boot application, two types frequently appear in source code: `OpenTelemetry` and `OpenTelemetrySdk`. They are closely related but serve distinct roles. `OpenTelemetry` is the API interface that business code uses to obtain a Tracer, Meter, Logger, and propagator. `OpenTelemetrySdk` is the SDK implementation that connects those APIs to samplers, processors, readers, and exporters to form an operational telemetry system.

Understanding this separation helps an application avoid duplicate SDK initialization, control resource lifecycles, and keep business code decoupled from backends. Within the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, this provides the foundation for Java/Spring Boot applications to collect traces, metrics, and logs with a unified resource, propagate context across services, and export telemetry through the OpenTelemetry Collector.

## 1. Two Types with Two Different Responsibilities

### 1.1 OpenTelemetry Is the API Application Code Depends On

`io.opentelemetry.api.OpenTelemetry` is the central interface of the OpenTelemetry Java API. From an `OpenTelemetry` instance, application code can retrieve APIs scoped by instrumentation:

- `getTracer(...)` returns a Tracer to create spans.
- `getMeter(...)` returns a Meter to create counters, histograms, and other metric instruments.
- `getLogsBridge(...)` or the corresponding logging integration provides a path to emit log records, depending on the API version.
- `getPropagators()` provides propagators to inject and extract context across communication boundaries.

Business code should depend on this interface or directly on sub-APIs like `Tracer` and `Meter`. It does not need to know whether spans are sent to Jaeger, Tempo, or another backend, nor whether the exporter uses OTLP/gRPC or OTLP/HTTP.

### 1.2 OpenTelemetrySdk Is the Configurable Implementation

`io.opentelemetry.sdk.OpenTelemetrySdk` is the implementation of the `OpenTelemetry` interface. It connects the APIs with concrete SDK components:

| Component | Responsibility |
|---|---|
| `SdkTracerProvider` | Creates and manages the tracing pipeline, sampler, and span processors |
| `SdkMeterProvider` | Manages metric instruments, aggregations, and metric readers |
| `SdkLoggerProvider` | Manages log record processors and log exporters |
| `Resource` | Attaches service identity, version, and environment to telemetry |
| `ContextPropagators` | Selects how trace context and baggage are propagated |
| Exporter | Sends data to the Collector or backend |

`OpenTelemetrySdk` is the assembly point that combines providers and propagators into a single object that can be injected into the application. Each provider handles its own signal; `OpenTelemetrySdk` exposes them through a unified API.

### 1.3 Relationship Between the API, SDK, and Export Path

```mermaid
flowchart TD
    A["Spring Boot business code"] --> B["OpenTelemetry<br/>API interface"]
    B --> C["OpenTelemetrySdk"]
    C --> D["SdkTracerProvider"]
    C --> E["SdkMeterProvider"]
    C --> F["SdkLoggerProvider"]
    C --> G["ContextPropagators"]
    D --> H["Sampler / SpanProcessor"]
    E --> I["MetricReader / Aggregation"]
    F --> J["LogRecordProcessor"]
    H --> K["OTLP Exporters"]
    I --> K
    J --> K
    K --> L["OpenTelemetry Collector"]
    L --> M["Storage Backend"]
```

The API describes how the application emits telemetry. The SDK determines how data is recorded, processed, and exported. The Collector receives, processes, and forwards data to backends. These three roles are not interchangeable.

## 2. When to Use OpenTelemetry and When to Build OpenTelemetrySdk?

Business code typically only needs the `OpenTelemetry` interface. Creating `OpenTelemetrySdk` belongs in the composition/configuration layer, usually running once at application startup.

| Scenario | Recommended Usage |
|---|---|
| Service needs to create spans or metrics | Inject `OpenTelemetry`, `Tracer`, or `Meter` |
| Application manages its own SDK | Create one `OpenTelemetrySdk` in the configuration layer |
| Application runs with the Java agent | Use the global instance initialized by the agent; do not build a second SDK |
| Unit tests need control over the exporter | Create a dedicated test SDK and inject it into the class under test |
| Library used across multiple applications | Accept the API from the host application; avoid creating an SDK or exporter |

A common misconception is that the SDK equates to automatic instrumentation. Manually initializing `OpenTelemetrySdk` provides the pipeline behind the API, but it does not automatically instrument HTTP, JDBC, or framework calls. Automatic instrumentation is usually handled by the Java agent or instrumentation libraries.

## 3. Preparing Dependencies and Versions

Applications that initialize their own SDK typically need the OpenTelemetry API, SDK, and OTLP exporter. Use the OpenTelemetry BOM to keep Java artifacts aligned to a compatible release line. The Maven example below uses a placeholder version property; replace it with the version chosen by your project.

```xml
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
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

If you need testing with an in-memory exporter, add `opentelemetry-sdk-testing` in test scope. For logs, use the Logs API/SDK and a logging bridge/appender compatible with your Java version. Avoid overriding individual exporter versions manually when the BOM already manages them.

The Java agent is a separate runtime deployment model. When using the agent, manage an agent version compatible with your instrumentation libraries and environment configuration; you do not need a separate SDK just to obtain a `Tracer` or `Meter`.

## 4. Initializing OpenTelemetrySdk in Java Code

A complete SDK configuration defines the resource, providers for the signals in use, exporters, sampling/processing, and propagators. The example below illustrates a process that manages its own SDK and sends telemetry over OTLP/gRPC to the Collector.

### 4.1 Creating a Shared Resource

The Resource describes the entity emitting telemetry. Signals from the same service should share the same service identity, such as `service.name`, `service.namespace`, `service.version`, and `deployment.environment.name`.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

Resource serviceResource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "orders-api",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "1.4.0",
        AttributeKey.stringKey("deployment.environment.name"), "staging"
    ))
);
```

`Resource.getDefault()` preserves default attributes that the SDK detects from the environment. Calling `merge(...)` adds the service identity. Choose a stable name for the service; do not use the Collector name or a sample module name instead of the application name.

### 4.2 Creating TracerProvider and Configuring the Span Pipeline

A tracing pipeline consists of a sampler and span processors. The sampler decides which spans are recorded; processors receive spans on start/end and coordinate exporting. For applications sending data to a Collector, a batch processor is usually preferable to sending each span synchronously.

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;

OtlpGrpcSpanExporter spanExporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(serviceResource)
    .setSampler(
        Sampler.parentBased(Sampler.traceIdRatioBased(0.10))
    )
    .addSpanProcessor(
        BatchSpanProcessor.builder(spanExporter).build()
    )
    .build();
```

This example uses 10% head sampling on root traces and honors the parent's sampling decision. This rate is illustrative only; actual policies should reflect traffic volume, cost, troubleshooting needs, and how services coordinate sampling. If using tail sampling at the Collector, ensure spans of the same trace are routed to the same processing pool.

### 4.3 Creating MeterProvider and Metric Reader

The Metrics SDK uses a metric reader to collect and export measurements periodically or according to the configured mechanism. Example using a periodic reader and OTLP/gRPC exporter:

```java
import java.time.Duration;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;

OtlpGrpcMetricExporter metricExporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

PeriodicMetricReader metricReader =
    PeriodicMetricReader.builder(metricExporter)
        .setInterval(Duration.ofSeconds(30))
        .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(serviceResource)
    .registerMetricReader(metricReader)
    .build();
```

The 30-second interval is illustrative. Shorter intervals surface new data faster but increase export frequency; longer intervals reduce export count at the expense of higher observation latency. Choose based on operational goals and backend capacity.

### 4.4 Creating LoggerProvider If Exporting Logs via OpenTelemetry

Logs have their own lifecycle and pipeline. If the application uses the OpenTelemetry Logs SDK directly, configure a log record processor and OTLP log exporter:

```java
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;

OtlpGrpcLogRecordExporter logExporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(serviceResource)
    .addLogRecordProcessor(
        BatchLogRecordProcessor.builder(logExporter).build()
    )
    .build();
```

Configuring `LoggerProvider` does not automatically turn every SLF4J/Logback log line into an OpenTelemetry log record. The application needs a compatible logging bridge, appender, or instrumentation to feed logs into the pipeline. If the system only uses traces and metrics initially, you can omit `LoggerProvider`; do not create an unused provider just to make the configuration look complete.

### 4.5 Assembling Providers into OpenTelemetrySdk

After creating the providers, combine them into one SDK object. The following example uses W3C Trace Context to propagate trace context across services:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.sdk.OpenTelemetrySdk;

OpenTelemetrySdk openTelemetrySdk = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .setPropagators(
        ContextPropagators.create(
            W3CTraceContextPropagator.getInstance()
        )
    )
    .build();

OpenTelemetry openTelemetry = openTelemetrySdk;
```

The `openTelemetry` variable uses the interface type to pass into services. The underlying object is still `OpenTelemetrySdk`, while business code only sees the API contract. If not using the Logs SDK, you can omit `setLoggerProvider(loggerProvider)`; the SDK will use the appropriate default provider for the configuration.

For a production application, providers and exporters must be constructed from the same resource and endpoint configuration. If providers intentionally or accidentally use different resources or endpoints, traces, metrics, and logs may appear to come from different services or enter different pipelines.

## 5. Using OpenTelemetrySdk in a Spring Boot Application

Spring Boot can manage the SDK as a singleton bean. Services receive the `OpenTelemetry` interface via constructor injection and obtain long-lived `Tracer`/`Meter` instances. The SDK bean must have a lifecycle tied to the application lifecycle so exporters flush and shut down cleanly.

### 5.1 Declaring the SDK Bean

The configuration example below assumes the resource and provider creation methods from earlier are encapsulated in a factory that returns a fully configured SDK.

```java
import io.opentelemetry.sdk.OpenTelemetrySdk;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TelemetryConfiguration {
    @Bean(destroyMethod = "close")
    public OpenTelemetrySdk openTelemetrySdk() {
        return OpenTelemetryFactory.create();
    }
}
```

Spring calls `close()` when the application context stops, allowing the SDK to shut down providers and exporters. Ensure the factory creates exactly one SDK per application context, rather than creating a new SDK on each request or per service.

A service can receive the interface directly:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final Tracer tracer;

    public OrderService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.orders");
    }
}
```

A bean of type `OpenTelemetrySdk` can be injected wherever the `OpenTelemetry` interface is expected because the SDK implements that interface. If you want an explicit API bean, expose an interface bean returning the same SDK instance; avoid creating an extra instance.

### 5.2 Using the Java Agent Instead of Manual SDK Initialization

When the Java agent already initializes the SDK and registers the global instance, the application should use that instance. You can create an adapter bean for injection:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.OpenTelemetry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AgentTelemetryConfiguration {
    @Bean
    public OpenTelemetry openTelemetry() {
        return GlobalOpenTelemetry.get();
    }
}
```

In this model, do not call `OpenTelemetrySdk.builder()` to create an independent SDK. The agent owns instrumentation configuration and SDK lifecycle. If you manually initialize another SDK while the agent is running, some libraries may emit telemetry to the global SDK while injected code emits to the separate SDK, splitting your data.

### 5.3 When to Register the Global Instance?

There are two ways to supply `OpenTelemetry` to application code:

- **Dependency injection:** pass the interface via constructor or Spring bean. This makes dependencies explicit and easy to test.
- **Global access:** call `GlobalOpenTelemetry.get()` to obtain the registered instance. This is convenient for libraries or code that cannot use injection, but introduces dependency on process-wide global state.

If managing your own SDK and genuinely needing global access, use `buildAndRegisterGlobal()` instead of `build()`. Global registration should happen only once in a process's lifetime. Attempting to register again can fail because the global instance is already set. In a Spring application, you can inject the SDK directly without global registration.

## 6. Lifecycle: Initialization, Flush, and Shutdown

The SDK manages exporters, processors, readers, and background resources. If the application exits without a proper shutdown, data remaining in batches or awaiting the final export cycle may not be sent.

A typical lifecycle sequence consists of:

1. Creating the Resource and providers at application startup.
2. Creating exporters, processors, and readers according to configuration.
3. Assembling providers into a single `OpenTelemetrySdk`.
4. Providing the API to services via dependency injection.
5. Calling shutdown/close when the application stops so providers flush pending data and release resources.

In Spring Boot, Spring can invoke `close()` via `@Bean(destroyMethod = "close")`. In a standalone Java application, call `openTelemetrySdk.close()` in a shutdown hook or an appropriate `finally` block. Do not call close after each request, as the SDK is shared across the entire process.

```java
OpenTelemetrySdk sdk = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setPropagators(propagators)
    .build();

Runtime.getRuntime().addShutdownHook(
    new Thread(sdk::close, "otel-shutdown")
);
```

If using `buildAndRegisterGlobal()`, shutting down the SDK does not mean you can replace the global instance with another SDK and keep running. Treat global registration as a once-per-application-lifetime operation.

## 7. Configuring Endpoints, Protocol, and Security

The OTLP exporters in the examples use gRPC and the Collector endpoint `http://otel-collector:4317`. The application and Collector must agree on protocol, address, and security:

- OTLP/gRPC typically uses port 4317.
- OTLP/HTTP typically uses port 4318 and the corresponding HTTP exporter.
- In production, configure TLS, authentication, and network access restrictions according to environment policy.
- Retry, timeout, queue, and batch settings must match traffic volume and resource limits.

You can use environment variables with the Java agent or configure exporters in code when managing the SDK yourself. Avoid configuring endpoints both in code and via environment variables without knowing which configuration source takes precedence. Keep endpoints, protocols, resources, and sampling in one controlled and reviewable place.

The Collector is an intermediate ingestion and processing point. An exporter sending telemetry to the Collector does not prove the backend has stored the data. Verify the Collector receiver, pipelines, exporters, backend, and UI queries step by step.

## 8. Testing and Verifying the SDK

Successfully instantiating an SDK object does not guarantee data reaches the Collector. Test three layers separately: business code generating telemetry, the SDK processing and exporting data, and the OTLP transport path in an integration environment.

### 8.1 Testing the API with an In-Memory SDK

In unit tests, build an isolated SDK with `InMemorySpanExporter` to inspect finished spans without depending on a real Collector or backend:

```java
InMemorySpanExporter exporter = InMemorySpanExporter.create();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(exporter))
    .build();

OpenTelemetrySdk sdk = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .build();

Tracer tracer = sdk.getTracer("com.example.orders");
Span span = tracer.spanBuilder("order.validate").startSpan();
span.end();

List<SpanData> spans = exporter.getFinishedSpanItems();
assertThat(spans).hasSize(1);
assertThat(spans.get(0).getName()).isEqualTo("order.validate");

sdk.close();
```

In-memory classes reside in the `opentelemetry-sdk-testing` test artifact. Tests should create an isolated SDK and inject it into the component under test rather than mutating a global instance shared across tests.

### 8.2 Testing Resource and Providers

Beyond spans, verify that the Resource contains the expected `service.name`, `service.version`, and environment. For metrics, use an in-memory metric reader or test exporter to inspect metric instruments, units, attributes, and measurements. For logs, verify that the log record processor/bridge actually receives log records when the logs pipeline is enabled.

### 8.3 Checking the Integration Path

In a test environment with a Collector, verify in order:

1. The application initializes the expected SDK or Java agent.
2. A test request produces the expected spans and metrics.
3. Exporters send to the right receiver and protocol.
4. The Collector confirms receiving and exporting the data.
5. The backend stores the data and makes it queryable.
6. The UI displays the right service, environment, and time range.

If unit tests pass but the Collector receives no data, check the endpoint, protocol, TLS, DNS, or network policy. If the Collector receives data but the UI is empty, inspect the Collector exporter, backend, and data source.

## 9. Common Mistakes When Using OpenTelemetry and OpenTelemetrySdk

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Code obtains a Tracer but produces no data | API is using a no-op provider or SDK is not configured | Check SDK providers and exporters |
| Global instance registered multiple times | Multiple components attempt global registration | Keep a single owner for SDK and global registration |
| Traces appear in two backends or data is split | Agent and self-created SDK coexist with separate exporters | Choose a single SDK owner and export path |
| Spans exist but lack Resource | Provider has no Resource attached or providers use different Resources | Use a unified Resource across providers |
| Metrics do not appear | MetricReader not registered or exporter inactive | Check reader, export interval, and endpoint |
| Logs do not appear | Only LoggerProvider exists without a bridge/appender | Configure the appropriate logging integration |
| Final data lost on shutdown | SDK not shut down or exporter fails to flush in time | Call close/shutdown via application lifecycle |
| Traces break across service boundaries | Inconsistent propagators or boundary instrumentation | Use W3C Trace Context and verify inject/extract |

Design principles to keep consistent:

- Each process should have one clear SDK owner.
- Business code depends on API interfaces, not specific exporters.
- The Resource must stay consistent across traces, metrics, and logs.
- Providers must be created once and closed when the application stops.
- Do not mix the agent and a self-initialized SDK without a clear coordination design.
- Sampling, batching, and metric reader intervals must align with traffic and operational requirements.
- Never place sensitive data into attributes, logs, or baggage.

## 10. Process for Choosing an Initialization Model in Java/Spring Boot

When starting integration, decide who is responsible for building the SDK and supplying the API to the application.

| Model | When Appropriate | How to Use |
|---|---|---|
| Java agent manages SDK | Want automatic instrumentation and centralized runtime configuration | Retrieve global OpenTelemetry and inject into services |
| Application manages its own SDK | Need code-level control over providers, exporters, sampling, and lifecycle | Build `OpenTelemetrySdk` once in configuration |
| Library using API only | Library used by applications with diverse operational setups | Accept `OpenTelemetry`/`Tracer`/`Meter` from the host application |

A clean option for Spring Boot is to place the SDK or global adapter in a single configuration class, inject `OpenTelemetry` into business components, and let Spring manage shutdown. When the Java agent is present, the agent initializes the SDK; when self-managed, the application creates a single `OpenTelemetrySdk` and ensures providers/exporters are closed properly.

Distinguishing the `OpenTelemetry` interface from the `OpenTelemetrySdk` implementation keeps application dependencies stable while allowing observability configuration to vary across environments. This enables traces, metrics, and logs in Java/Spring Boot to share a single service identity, propagate context across services, and export through the Collector under a controlled lifecycle.

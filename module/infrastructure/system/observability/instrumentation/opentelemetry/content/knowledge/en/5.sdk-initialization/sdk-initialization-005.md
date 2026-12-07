# Creating a Tracer or Meter by Instrumentation Scope

A Java/Spring Boot application can emit telemetry from multiple components: the Java Agent instruments HTTP and JDBC, business code creates spans for `order.create`, and an internal library increments a counter for created orders. To distinguish data emitted by each component, OpenTelemetry attaches an **instrumentation scope** to each `Tracer`, `Meter`, and `Logger`.

When initializing the SDK, the application configures the Resource and providers to identify the service, export telemetry, and manage lifecycles. Afterward, each instrumentation library obtains a `Tracer` or `Meter` with an appropriate scope name, version, and schema URL. The scope indicates which library created the telemetry; the Resource indicates which process or service is running.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, this structure gives traces, metrics, and logs clear provenance in a Java/Spring Boot application while avoiding creating new providers or scopes for each request.

## 1. Distinguishing SDK, Provider, Tracer/Meter, and Scope

Objects in OpenTelemetry hold distinct responsibilities:

| Component | Role | Example |
|---|---|---|
| `OpenTelemetry` | API entry point used in application code | Obtaining tracers, meters, and propagators |
| SDK | Provides the implementation to create, process, and export telemetry | `OpenTelemetrySdk` |
| Provider | Manages telemetry creation and related configuration | `SdkTracerProvider`, `SdkMeterProvider` |
| Tracer | Creates spans | Span `order.create` |
| Meter | Creates measurement instruments | Counter `app.orders.created` |
| Instrumentation scope | Identifies the library or component emitting telemetry | `com.example.orders.instrumentation`, version `2.4.0` |
| Resource | Identifies the entity emitting telemetry | `service.name=orders-api` |

A `Tracer` is not a trace. A Tracer is an instrumentation object used to create many spans. Likewise, a `Meter` is an object used to create instruments such as counters or histograms, not a specific metric value. The scope is bound to the instrumentation source that requested the Tracer or Meter.

A single library can emit multiple spans and metrics under the same scope. For instance, the `com.example.orders.instrumentation` library can create the `order.create` span, the `order.validate` span, and the `app.orders.created` counter. Those spans and metrics can share the same scope identity.

## 2. Choosing Scope Name, Version, and Schema URL

When obtaining a Tracer or Meter, specify the instrumentation library's details:

| Field | How to Choose | Example |
|---|---|---|
| Scope name | Name of the package, module, or library owning the instrumentation | `com.example.orders.instrumentation` |
| Scope version | Release version of the instrumentation library | `2.4.0` |
| Schema URL | URL of the semantic schema followed by the telemetry, if any | `schemaUrl` provided from the library's schema/configuration |

The scope name must be stable and must not contain per-request, user, tenant, thread, or instance data. Do not use `service.name` as the scope name because the two fields describe different entities. Do not use a span name like `order.create` as the scope name because a span name describes a single operation.

The scope version is the version of the instrumentation library. It does not default to `service.version`, the Java version, Spring Boot version, or OpenTelemetry SDK version. An `orders-api` process at version `1.4.0` may run a Java Agent on its own version alongside an internal instrumentation library at version `2.4.0`.

A Schema URL should only be supplied when the library actually adheres to a defined schema. This URL is not an arbitrary link to a documentation page; it identifies the schema describing the structure or meaning of attributes in the telemetry. If there is no specific schema, use the API overload that omits the schema URL.

## 3. Initializing the SDK and Providers

In a self-managed SDK model, a process typically initializes one shared set of providers. The basic sequence is:

1. Create a Resource describing the service.
2. Create exporters for traces and metrics.
3. Attach exporters to span processors and metric readers.
4. Create `SdkTracerProvider` and `SdkMeterProvider` sharing the same Resource.
5. Assemble `OpenTelemetrySdk` from the providers and configure propagators.
6. Supply the `OpenTelemetry` object to instrumentation libraries via dependency injection.

The example below uses OTLP/gRPC to send data to the Collector. API, SDK, and exporter dependencies should be aligned using a BOM or dependency management compatible with your chosen version.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class TelemetryRuntime {
    private final SdkTracerProvider tracerProvider;
    private final SdkMeterProvider meterProvider;
    private final OpenTelemetrySdk openTelemetry;

    public TelemetryRuntime(String collectorEndpoint) {
        AttributeKey<String> serviceName =
                AttributeKey.stringKey("service.name");
        AttributeKey<String> serviceVersion =
                AttributeKey.stringKey("service.version");
        AttributeKey<String> environment =
                AttributeKey.stringKey("deployment.environment.name");

        Attributes resourceAttributes = Attributes.builder()
                .put(serviceName, "orders-api")
                .put(serviceVersion, "1.4.0")
                .put(environment, "production")
                .build();

        Resource resource = Resource.getDefault()
                .merge(Resource.create(resourceAttributes));

        OtlpGrpcSpanExporter spanExporter =
                OtlpGrpcSpanExporter.builder()
                        .setEndpoint(collectorEndpoint)
                        .build();
        OtlpGrpcMetricExporter metricExporter =
                OtlpGrpcMetricExporter.builder()
                        .setEndpoint(collectorEndpoint)
                        .build();

        this.tracerProvider = SdkTracerProvider.builder()
                .setResource(resource)
                .addSpanProcessor(
                        BatchSpanProcessor.builder(spanExporter).build())
                .build();

        PeriodicMetricReader metricReader =
                PeriodicMetricReader.builder(metricExporter)
                        .setInterval(Duration.ofSeconds(30))
                        .build();

        this.meterProvider = SdkMeterProvider.builder()
                .setResource(resource)
                .registerMetricReader(metricReader)
                .build();

        this.openTelemetry = OpenTelemetrySdk.builder()
                .setTracerProvider(tracerProvider)
                .setMeterProvider(meterProvider)
                .setPropagators(ContextPropagators.create(
                        W3CTraceContextPropagator.getInstance()))
                .build();
    }

    public OpenTelemetry openTelemetry() {
        return openTelemetry;
    }

    public void shutdown() {
        tracerProvider.shutdown().join(10, TimeUnit.SECONDS);
        meterProvider.shutdown().join(10, TimeUnit.SECONDS);
    }
}
```

This is a minimal configuration example for traces and metrics. If the application needs baggage propagation, combine the corresponding propagator. If logs via the OpenTelemetry Logs API are needed, configure a log provider/exporter and a compatible logging bridge; creating `SdkTracerProvider` and `SdkMeterProvider` does not automatically forward SLF4J logs to OTLP.

The shared Resource helps telemetry from all providers identify the same service. `service.name`, `service.version`, and `deployment.environment.name` are Resource attributes, not scope attributes. Each instrumentation library still keeps its own scope when acquiring a Tracer or Meter.

## 4. Creating a Tracer by Instrumentation Scope

Once an `OpenTelemetry` instance is available, the library acquires a Tracer under its own name and version:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;

public final class OrderTracing {
    private static final String SCOPE_NAME =
            "com.example.orders.instrumentation";
    private static final String SCOPE_VERSION = "2.4.0";

    private final Tracer tracer;

    public OrderTracing(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
                SCOPE_NAME,
                SCOPE_VERSION);
    }

    public Tracer tracer() {
        return tracer;
    }
}
```

The API also offers an overload accepting a schema URL:

```java
Tracer tracer = openTelemetry.getTracer(
        "com.example.orders.instrumentation",
        "2.4.0",
        schemaUrl);
```

Meter provides an equivalent overload to attach a schema URL to the scope:

```java
Meter meter = openTelemetry.getMeter(
        "com.example.orders.instrumentation",
        "2.4.0",
        schemaUrl);
```

Only pass `schemaUrl` when you have identified the exact schema applying to the scope's data. If there is no schema URL, use the two-parameter overload. Do not invent a URL just to populate metadata.

After acquiring the Tracer, create spans for meaningful operations. Example:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.context.Scope;

public Order create(CreateOrderCommand command) {
    Span span = tracer.spanBuilder("order.create")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("app.order.channel", command.channel());
        return repository.save(Order.from(command));
    } finally {
        span.end();
    }
}
```

Because the span is created from the scope-qualified Tracer, instrumentation provenance metadata stays attached to the span. The span name is `order.create`; the scope name remains `com.example.orders.instrumentation`. `Scope` activates the current span during execution so child spans created by other instrumentation can inherit the context.

## 5. Creating a Meter by Instrumentation Scope

A Meter is obtained following the same rule. A library can create counters, histograms, or gauges and reuse those instruments throughout the application lifecycle.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private static final String SCOPE_NAME =
            "com.example.orders.instrumentation";
    private static final String SCOPE_VERSION = "2.4.0";

    private static final AttributeKey<String> CHANNEL =
            AttributeKey.stringKey("app.order.channel");

    private final LongCounter createdOrders;
    private final DoubleHistogram processingDuration;

    public OrderMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter(
                SCOPE_NAME,
                SCOPE_VERSION);

        this.createdOrders = meter.counterBuilder("app.orders.created")
                .setDescription("Number of successfully created orders")
                .setUnit("{order}")
                .build();

        this.processingDuration = meter
                .histogramBuilder("app.order.processing.duration")
                .setDescription("Duration of order creation processing")
                .setUnit("s")
                .build();
    }

    public void recordCreated(String channel) {
        createdOrders.add(1, Attributes.of(CHANNEL, channel));
    }

    public void recordDuration(double seconds, String channel) {
        processingDuration.record(
                seconds,
                Attributes.of(CHANNEL, channel));
    }
}
```

In this example, the Meter and Tracer share the same scope because both are owned by the orders instrumentation library. Instrument names like `app.orders.created` and `app.order.processing.duration` are metric names, independent of the scope name.

Do not put `order.id`, email, user ID, or arbitrary values into metric attributes because cardinality can grow rapidly. Choose dimensions with small value sets such as `channel=web|mobile` or `result=success|failure`. When identifying a specific request is required, controlled traces and logs are more appropriate than metrics.

## 6. Why Reuse Tracer and Meter?

A Tracer and a Meter represent an instrumentation scope. Create them once when initializing the library or Spring singleton bean, and reuse them across business calls.

Do not call `getTracer()` or `getMeter()` on every request just to allocate new objects. Doing so does not create a separate trace or metric in the intended way; it makes code harder to manage and can produce unnecessary scope identities if names or versions vary per request.

Instruments should also be created once:

- Counters are reused and incremented with `add()`.
- Histograms are reused and record measurements with `record()`.
- Observable instruments register callbacks at initialization rather than re-registering on every request.

Measurements and attributes are supplied at recording time. Scope identity does not change per measurement.

## 7. Integrating into Spring Boot with Dependency Injection

In Spring Boot, you can register `OpenTelemetry` or a telemetry configuration class as a singleton bean. Business services receive the Tracer or Meter via constructor injection.

Configuration skeleton example:

```java
import io.opentelemetry.api.OpenTelemetry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ObservabilityConfiguration {
    @Bean(destroyMethod = "shutdown")
    public TelemetryRuntime telemetryRuntime() {
        return new TelemetryRuntime(
                "http://otel-collector:4317");
    }

    @Bean
    public OpenTelemetry openTelemetry(TelemetryRuntime runtime) {
        return runtime.openTelemetry();
    }
}
```

In a complete application, manage calling `shutdown()` on `TelemetryRuntime` when the Spring context closes. Use lifecycle callbacks such as `@PreDestroy` or a bean `destroyMethod` to invoke shutdown and wait for providers to flush according to operational requirements. Do not instantiate a new SDK per service bean.

A business class can receive `OrderTracing` or `OrderMetrics` through its constructor. This keeps scope initialization centralized in the instrumentation library and prevents business code from creating providers or exporters directly.

## 8. When the Application Already Uses the OpenTelemetry Java Agent

If the JVM starts with the OpenTelemetry Java Agent, the agent typically already builds and registers the global OpenTelemetry SDK, configures providers and exporters, and installs automatic instrumentation. In that case, application code generally only needs the API and retrieves the instance provided by the agent:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.OpenTelemetry;

OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();
```

Then obtain a Tracer or Meter for your library's scope as shown earlier. Do not create a second SDK and register it over the global instance managed by the agent. Two independent SDKs can split telemetry across different pipelines, break context correlation, or export data twice.

You can combine the Java Agent with manual instrumentation: the agent produces HTTP, JDBC, or messaging spans; application code produces business spans. What matters is sharing the active context and avoiding duplicate spans for a boundary already instrumented by the agent.

If the application does not use the agent and manages its own SDK, designate one single initialization point, supply `OpenTelemetry` via dependency injection, and configure global access only when strictly needed. Avoid mixing multiple global registration mechanisms without clear conventions.

## 9. Resource and Scope Appearing Together in Telemetry

Suppose a process runs service `orders-api` version `1.4.0`. The Resource describes that service. Two instrumentation libraries operate inside the process:

| Data | Resource | Instrumentation Scope |
|---|---|---|
| HTTP server span | `service.name=orders-api` | Java Agent scope |
| JDBC client span | `service.name=orders-api` | JDBC instrumentation scope |
| Span `order.create` | `service.name=orders-api` | `com.example.orders.instrumentation` / `2.4.0` |
| Counter `app.orders.created` | `service.name=orders-api` | `com.example.orders.instrumentation` / `2.4.0` |

The Resource is shared across spans and metrics because they originate from the same service. Scopes differ to distinguish which component emitted the telemetry. If an instrumentation library is shared by multiple services, the scope name/version can stay identical across different Resources.

## 10. Lifecycle Management and Safe Telemetry Export

The SDK must be closed properly when the application stops so pending spans and periodic metrics have a chance to flush. When managing the SDK manually:

1. Use `BatchSpanProcessor` to export spans in batches instead of synchronously per request.
2. Use `PeriodicMetricReader` to export metrics on an appropriate interval.
3. At shutdown, call `shutdown()` on providers and handle the result within the allowed timeout.
4. Avoid shutting down providers after each request or recreating providers on new requests.
5. Monitor exporter errors and ensure the Collector endpoint, TLS, and authentication are properly configured.

Never write tokens, passwords, session cookies, or sensitive content into span attributes, metric attributes, or baggage. Because Resource and scope are shared metadata, keep them especially stable, compact, and free of user-specific data.

If the SDK builds its own exporters, make sure the endpoint and protocol match the Collector's receivers. OTLP/gRPC commonly uses port `4317`; OTLP/HTTP commonly uses port `4318`, though actual ports depend on deployment configuration.

## 11. Common Mistakes When Creating Tracers or Meters

| Mistake | Consequence | Fix |
|---|---|---|
| Using `service.name` as the scope name | Cannot distinguish which library produced telemetry | Use the instrumentation package/module name |
| Using service version as the scope version | Conflates application and instrumentation lifecycles | Track `service.version` on Resource, scope version per library |
| Creating a Tracer/Meter per request | Scopes and instruments become hard to control | Create once at singleton level and reuse |
| Each module picks arbitrary scope names | Hard to group and identify data sources | Standardize scope name/version conventions |
| Initializing a second SDK while Java Agent is enabled | Telemetry or context gets fragmented | Use the agent-supplied instance and only add manual instrumentation |
| Forgetting `span.end()` | Spans remain incomplete and data may be lost | Use `try/finally` or `try-with-resources` for `Scope` and end the span |
| Not shutting down providers | Trailing data may not be flushed | Call shutdown in an application lifecycle hook |
| High-cardinality metric attributes | Backend time-series count and cost spike | Pick small value sets; avoid unique IDs |
| Declaring an incorrect schema URL | Metadata misrepresents the semantic schema | Only declare a schema URL that actually applies |

## 12. Pre-Production Checklist

- SDK or Java Agent is chosen under one clear initialization model.
- Each process has centrally managed providers and a defined shutdown lifecycle.
- Resource accurately describes `service.name`, version, and environment.
- Tracers/Meters are created with a stable instrumentation library scope name and scope version.
- Schema URL is used only when a concrete schema applies.
- Tracers and Meters belonging to the same library use consistent scope identity.
- Instruments are created once and reused across requests.
- Manual spans handle context, error status, and proper ending.
- Metric attributes have bounded cardinality.
- OTLP exporter delivers data to the Collector and the Collector forwards to the backend.
- When using the Java Agent, manual code uses the agent-provided `OpenTelemetry` instance and avoids initializing a second SDK.

When `OpenTelemetry` and its providers are initialized once, each library can acquire a Tracer or Meter under its own scope identity. The Resource indicates which service emitted the data; the scope indicates which instrumentation component created it; span and metric attributes describe the specific operation or measurement. Properly separating these layers keeps telemetry in a Java/Spring Boot application consistent, easy to group, and easy to investigate.

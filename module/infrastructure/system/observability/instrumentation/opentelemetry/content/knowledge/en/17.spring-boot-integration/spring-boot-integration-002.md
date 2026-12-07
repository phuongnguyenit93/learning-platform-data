# Choosing an Appropriate SDK Initialization Mechanism for Your Application

Java/Spring Boot applications can integrate OpenTelemetry in several ways: loading the Java agent at JVM startup, using the Spring Boot starter/autoconfiguration, or configuring the OpenTelemetry SDK manually in the application. All three approaches can generate and export telemetry, but they differ in where the SDK is owned, instrumentation scope, level of control, and lifecycle management.

The most important decision is determining **which component is responsible for initializing and managing the SDK**. An application should have one primary mechanism that owns providers, samplers, readers/processors, and exporters. If the agent, starter, and manual configuration code all initialize overlapping pipelines, the application may produce duplicate spans or metrics, apply inconsistent configurations, and struggle to close the SDK cleanly.

## 1. Three Common Initialization Mechanisms

| Mechanism | Where is the SDK initialized? | Suitable when | Primary trade-off |
|---|---|---|---|
| OpenTelemetry Java agent | Outside the application, at JVM startup | You want to instrument many libraries/frameworks with minimal code changes | Depends on JVM startup options and the agent's supported instrumentation list |
| Spring Boot starter/autoconfiguration | Inside the Spring application context | You want configuration aligned with Spring dependencies and lifecycle, with explicit bean injection | Depends on starter capabilities and version compatibility |
| Manual SDK configuration | In bootstrap/configuration code owned by the application | You need deep control over providers, samplers, exporters, readers, and lifecycle | More configuration, upgrade, and operational responsibility |

```mermaid
flowchart TD
    A[Java / Spring Boot Application] --> B{SDK initialization mechanism}
    B --> C[Java agent]
    B --> D[Spring Boot starter]
    B --> E[Manual SDK]
    C --> F[OpenTelemetry API and instrumentation]
    D --> F
    E --> F
    F --> G[Traces / Metrics / Logs]
    G --> H[Exporters]
    H --> I[OpenTelemetry Collector]
```

The diagram illustrates the architectural choices. Within a single application, choose one primary mechanism to own the SDK and avoid registering competing providers.

## 2. First, Distinguish API, SDK, and Instrumentation

OpenTelemetry has three common layers:

- **API** defines the interfaces that application code or libraries call, such as `Tracer`, `Meter`, `Logger`, and `Context`.
- **SDK** provides the implementation capable of recording, aggregating, sampling, and processing telemetry.
- **Instrumentation** connects framework/library execution points to the API, such as automatically creating spans on HTTP requests or JDBC queries.

Shared Java libraries should generally depend only on the OpenTelemetry API. A library can create spans or record metrics, but it should not register a global SDK, choose a Collector, or initialize exporters on its own. The host application decides whether to use the agent, starter, or manual SDK.

The Java agent both provides the SDK and loads many instrumentation modules. The Spring Boot starter typically auto-configures the SDK and supported integrations within the starter's scope. With manual configuration, the application builds the SDK itself and explicitly adds needed instrumentation. Thus, simply adding `opentelemetry-api` as a dependency will not export telemetry by itself; the runtime still needs an SDK or corresponding implementation.

## 3. Choose the Java Agent for Broad Instrumentation with Minimal Code Changes

The Java agent is loaded via `-javaagent` before the Spring Boot application starts. The agent transforms bytecode of supported libraries, creating technical spans for HTTP server/client, JDBC, messaging, and other integration points depending on the version.

Example:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -jar checkout-service.jar
```

Or configured via environment variables:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_PROPAGATORS=tracecontext,baggage
```

The agent is a good fit when:

- The operations team can modify the JVM startup command or container image.
- You want to observe common libraries/frameworks without editing every call site.
- You need relatively uniform configuration across many applications.
- You want to trial or roll out telemetry before modifying business code.

The agent may not fit when the platform disallows JVM arguments, the application requires full bootstrap control inside the Spring context, or a library in use lacks compatible instrumentation. Check the support matrix for the exact agent version rather than assuming every HTTP client, JDBC driver, or broker is measured automatically.

### The agent can still be used with manual instrumentation

The application can use the OpenTelemetry API to add business spans while the agent creates technical spans. For instance, the agent measures HTTP/JDBC while application code creates the `orders.validate_credit_limit` span. Manual spans will use the SDK provided by the agent if the API is obtained from the global instance or wired properly to that runtime.

Do not add a Spring Boot starter or a second manual SDK just to obtain a tracer when the agent already owns the SDK. Only combine these mechanisms when documentation for the version in use explicitly describes the integration and overlapping instrumentations are controlled.

## 4. Choose Spring Boot Starter/Autoconfiguration for Spring-Native Integration

The Spring Boot starter fits when the team wants to declare OpenTelemetry as an application dependency, use externalized configuration, and integrate with the Spring application lifecycle. The starter/autoconfiguration can create providers, exporters, and supported integrations, then expose the necessary objects to beans in the Spring context.

The dependency is commonly declared using the OpenTelemetry Spring Boot starter artifact and version-managed with the corresponding BOM:

```xml
<dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-spring-boot-starter</artifactId>
    <version>${otel.instrumentation.version}</version>
</dependency>
```

Artifact names, versions, and supported Spring Boot ranges should be verified against the release in use. Use the BOM or dependency management recommended by the OpenTelemetry project to avoid mixing incompatible module versions.

With this approach, configuration can be supplied via the deployment environment without writing full bootstrap code:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

The application can inject `OpenTelemetry`, `Tracer`, or components provided by the starter via constructor. Example:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

@Service
public class OrderService {
    private final Tracer tracer;

    public OrderService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.acme.orders", "1.0.0");
    }

    public void validate(Order order) {
        Span span = tracer.spanBuilder("orders.validate").startSpan();
        try (Scope scope = span.makeCurrent()) {
            validateOrder(order);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private void validateOrder(Order order) {
        // Business validation.
    }
}
```

The snippet illustrates injecting `OpenTelemetry` provided by the application context. The imports `OpenTelemetry`, `Tracer`, `Span`, `Scope`, and `StatusCode` must come from the OpenTelemetry API. Exact injection options depend on the beans registered by the starter and the version in use.

The starter fits when:

- The application already uses Spring Boot and wants environment-based configuration management.
- You want to inject OpenTelemetry components via dependency injection.
- You want the SDK created and closed along with the Spring application lifecycle.
- You want instrumentation and dependencies visible in the build file.

Check the starter documentation to see which integrations are enabled automatically, which providers are created, and how to override configuration. Do not assume every feature of the Java agent exists in the starter; instrumentation scope can differ.

## 5. Choose Manual SDK When Fine-Grained Control Is Required

Configuring the SDK manually fits when the application has special requirements for samplers, Resource, propagators, processors, readers, exporters, or lifecycle. For example, an internal platform might need a custom exporter, multiple readers with distinct purposes, or a sampling policy driven by business rules.

With this approach, the application typically constructs components such as:

- `Resource` to describe service name, version, environment, and runtime.
- `SdkTracerProvider` with samplers and `SpanProcessor`s.
- `SdkMeterProvider` with `MetricReader`s and aggregations.
- `SdkLoggerProvider` with log processors if the application uses the Logs SDK.
- `ContextPropagators` to configure W3C Trace Context/Baggage or other supported formats.
- `OpenTelemetrySdk` to wire the providers together and expose the API.

Condensed example for the trace pipeline:

```java
Resource resource = Resource.getDefault().merge(
        Resource.create(Attributes.of(
                AttributeKey.stringKey("service.name"), "checkout-api")));

SpanExporter exporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .setResource(resource)
        .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.10)))
        .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
        .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
        .setTracerProvider(tracerProvider)
        .setPropagators(ContextPropagators.create(
                W3CTraceContextPropagator.getInstance()))
        .build();
```

This is an example for traces, not a complete configuration for all three signals. If metrics and logs are needed, the application must configure `SdkMeterProvider` and `SdkLoggerProvider` with their respective readers/processors/exporters. Providers must be closed according to the application lifecycle to flush pending data and release resources.

The manual SDK fits when:

- You need policies or SDK components not supported by the starter.
- You want exact control over providers, readers, processors, and exporters.
- You have specialized lifecycle requirements or a runtime that does not use Spring Boot autoconfiguration.
- The development team has the capacity to maintain configuration, upgrades, and pipeline testing.

In return, the application is responsible for avoiding multiple global registrations, initializing before instrumentation uses the API, closing providers on shutdown, and testing the exporter/Collector. Do not choose manual configuration merely to change a few properties that can already be set via environment variables.

## 6. If the Application Already Uses Actuator and Micrometer

Spring Boot Actuator and Micrometer often already provide health endpoints, metrics abstractions, and tracing integration. This is an important factor when choosing an OpenTelemetry integration approach, because the application may already emit telemetry through Micrometer rather than calling the OpenTelemetry API directly.

Distinguish the components:

| Component | Role |
|---|---|
| Spring Boot Actuator | Exposes health, info, and management/observability endpoints |
| Micrometer Metrics | API facade for recording and aggregating metrics in the Spring ecosystem |
| Micrometer OTLP registry | Exports metrics managed by Micrometer over OTLP |
| Micrometer Tracing bridge for OpenTelemetry | Connects Micrometer's tracing abstraction to OpenTelemetry |
| OpenTelemetry SDK | Native OpenTelemetry API/SDK and telemetry pipelines |

If the application already uses Micrometer extensively, you can continue using those abstractions and select an appropriate registry/bridge. If the application wants to use the OpenTelemetry Metrics API directly, define how metrics from Micrometer and OpenTelemetry are exported so you do not create two identical metric series.

For tracing, do not simultaneously enable multiple integrations that instrument the same request or client call without an explicit design. For example, the Java agent and the Micrometer Tracing bridge can create spans for the same boundary if both are configured with overlap. Determine which component creates server/client spans and verify actual traces.

Actuator by itself is not an OpenTelemetry SDK. Having `/actuator/health` or `/actuator/metrics` does not mean traces, metrics, and logs are being exported over OTLP. You must configure the corresponding registry, bridge, SDK, or agent.

## 7. Selection Matrix by Scenario

| Scenario | Option to consider first | Reason |
|---|---|---|
| Legacy app, hard to modify source code, can change JVM args | Java agent | Instruments many libraries without changing call sites |
| New Spring Boot app, wanting explicit dependencies and beans | Spring Boot starter | Integrates with Spring autoconfiguration and lifecycle |
| Deep customization of samplers/exporters/readers or lifecycle | Manual SDK | Direct control over providers and pipelines |
| Shared Java library | OpenTelemetry API | Library instruments without imposing an SDK on the host application |
| App heavily using Micrometer/Actuator | Micrometer bridge/registry or one clearly chosen integration | Leverages existing abstractions and avoids duplicate exports |
| Platform disallows `-javaagent` | Starter or manual SDK | SDK is created inside the application |

No single mechanism is best for every application. Evaluate JVM control, the scope of libraries to instrument, Spring lifecycle needs, pipeline customization requirements, and the team's operational capacity.

## 8. Use a Single SDK Owner and Avoid Duplicate Instrumentation

This is the most important principle when combining components:

1. Choose the agent, starter, or manual bootstrap code as the primary owner of the SDK.
2. Keep shared business libraries dependent only on the OpenTelemetry API.
3. Identify which automatic instrumentations are enabled by the chosen mechanism.
4. Only add manual instrumentation for business boundaries not yet measured.
5. Verify whether the Micrometer bridge, Java agent, or Spring integration creates spans/metrics for the same operation.
6. Ensure only one place is responsible for closing the providers it owns.

Certain hybrid configurations can be valid when intentional—for instance, the agent provides instrumentation while another integration only uses the API or a documented bridge. However, you should not create two independent `SdkTracerProvider`s or two global SDKs and expect them to automatically share context and sampling.

## 9. Common Configuration Needed Regardless of Mechanism

All three initialization approaches still need to align on core settings:

| Configuration group | Example | Purpose |
|---|---|---|
| Resource | `service.name`, `service.version`, `deployment.environment.name` | Identifies the telemetry source |
| OTLP exporter | Endpoint, protocol, TLS, authentication | Sends data to the Collector |
| Sampling | `parentbased_traceidratio`, ratio `0.10` | Controls the volume of recorded traces |
| Propagation | `tracecontext,baggage` | Connects traces and metadata across services |
| Metrics collection | Interval, temporality, aggregation | Controls collection cadence and export behavior |
| Logs | Severity, body, attributes, timestamp | Keeps logs structured and contextualized |

Example configuration using OpenTelemetry environment variable conventions:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.2,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_PROPAGATORS=tracecontext,baggage
```

Supported configuration names can differ among the Java agent, SDK autoconfigure, starter, and Micrometer integrations. Check the documentation for the exact version; do not assume every agent property is read by the starter or every Spring property is understood by the SDK.

## 10. Lifecycle and Shutdown Management

The SDK must be initialized before instrumentation retrieves tracers, meters, or loggers. With the Java agent, this happens during JVM startup. With the starter, the Spring application context manages beans and lifecycle per the integration. With the manual SDK, the application must manage provider creation order and close them upon stopping.

On shutdown:

- Stop accepting new work according to the application lifecycle.
- Allow in-flight requests or tasks to finish within the shutdown grace period.
- Call flush/shutdown or `close()` on providers owned by the application.
- Give exporters enough time to send pending data.
- Avoid closing the SDK on every request or closing the same provider multiple times across uncoordinated beans.

If the agent or starter already manages the SDK, do not manually close the global provider from an arbitrary bean. Use the lifecycle supported by that integration. If configuring manually, create a single bean or lifecycle owner to close the providers.

## 11. Testing the Chosen Mechanism

After integration, verify across each boundary:

1. **Bootstrap**: confirm the right agent/starter/manual configuration is active and there is only one primary SDK owner.
2. **Resource**: inspect `service.name`, version, and environment.
3. **Traces**: send an HTTP request, call downstream services, and query JDBC; verify span kind, parent, attributes, and propagation.
4. **Metrics**: record a Counter/Histogram and confirm the reader collects and the exporter sends the right temporality.
5. **Logs**: emit a log with severity, body, and trace/span correlation if configured.
6. **Collector**: confirm the receiver accepts OTLP and the pipeline forwards data to the backend.
7. **Shutdown**: perform a graceful shutdown and verify final data is flushed within pipeline capabilities.
8. **Duplicate check**: inspect traces and metrics to detect duplicate spans or metric series.

Unit tests can use the test SDK or an in-memory exporter; a production backend is not needed for every test. Separate integration tests verify the agent/starter, OTLP endpoint, and Collector in a production-like environment.

## 12. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Adding only `opentelemetry-api` and expecting data to be exported | No SDK/export pipeline to send telemetry | Choose the agent, starter, or manual SDK |
| Loading the agent alongside a starter that creates its own SDK | Overlapping providers or instrumentations | Pick one SDK owner; only combine with a supported configuration |
| Shared library registering a global SDK | Conflicts with the host application | Library depends only on the API and lets the application own the SDK |
| Creating the SDK too late after tracers were cached | Instrumentation may keep using a no-op implementation | Initialize before beans or static initializers obtain the API |
| Mixing incompatible OTel module versions | Classpath errors or incompatible behavior | Use an appropriate BOM/dependency management |
| Assuming Actuator means OTLP is already working | Health/metrics endpoints exist but the backend receives no telemetry | Check registry, bridge, SDK, and exporter |
| Micrometer and agent both instrumenting a request | Duplicate spans or metrics | Define ownership by signal and boundary |
| Failing to close a manual SDK | Final data may not flush, resources remain open | Manage provider lifecycle and shutdown grace period |
| Using agent properties for the starter without checking | Some properties are ignored | Cross-check documentation for the actual integration version |

## Selection Checklist

- [ ] Determine whether the application can add a JVM agent or needs the SDK in the Spring context.
- [ ] Compare the instrumentation scope of the agent and starter against actual libraries.
- [ ] Designate one primary component to own the SDK and lifecycle.
- [ ] Keep shared libraries at the API dependency level without initializing an SDK.
- [ ] If using Micrometer, define the bridge/registry and avoid duplicate exports.
- [ ] Manage OTel versions using a compatible BOM or dependency management.
- [ ] Configure Resource, OTLP endpoint, protocol, sampler, and propagators.
- [ ] Verify actual traces, metrics, and logs before broad rollout.
- [ ] Confirm there are no duplicate spans or metrics from multiple instrumentations.
- [ ] Verify flush/shutdown and provider ownership.

The Java agent fits when you need broad instrumentation and control JVM startup; the Spring Boot starter fits when you want the SDK and integrations tied to Spring dependencies and lifecycle; manual configuration fits when you need deep pipeline control. Whichever approach you choose, establish a single clear SDK owner, keep shared libraries on the API, and verify coordination with Micrometer. This approach helps Java/Spring Boot applications collect consistent traces, metrics, and logs without creating overlapping or hard-to-operate pipelines.

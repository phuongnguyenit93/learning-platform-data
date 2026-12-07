# Distinguishing Between Library Responsibilities and the SDK-Owning Application

In OpenTelemetry Java, libraries and applications have two distinct responsibilities. **A library creates instrumentation using the OpenTelemetry API** to describe the operations it performs. **The application owns and configures the OpenTelemetry SDK** to decide how telemetry is recorded, sampled, processed, and where it is exported.

This boundary allows the same library to operate across multiple applications with different observability configurations. A library does not open connections to a Collector on its own, does not choose a sampling policy on its own, and does not determine the Resource representing the service. The integrating application provides a configured OpenTelemetry instance and manages the lifecycle of the SDK.

## 1. Two Different Roles

A library might be a payment client, a data access library, or a business component reused across multiple applications. It understands its own internal operations, but usually does not know which environment the application is running in, which backend telemetry is sent to, or how much sampling is needed.

The application is where libraries are assembled and the process is operated. It knows the service name, deployment environment, Collector endpoint, security policies, sampling, and resource limits.

| Responsibility | Library | Application |
| --- | --- | --- |
| Create spans for its own operations | Yes, via API | Can create business spans wrapping multiple libraries |
| Set span names and attributes | Yes, for library operations | Yes, for application operations |
| Create Tracer/Meter from an OpenTelemetry instance | Yes | Yes |
| Initialize the SDK and providers | No | Yes |
| Choose exporters and Collector endpoint | No | Yes |
| Configure samplers and processors | No | Yes |
| Define the service/process Resource | No | Yes |
| Manage MetricReader and log pipeline | No | Yes |
| Register or replace global OpenTelemetry | No | Yes, if choosing the global model |
| Shut down the SDK and flush telemetry | No | Yes |

Core principle: the library describes what it does; the application decides how telemetry is operated.

## 2. Libraries Should Depend on the OpenTelemetry API

An instrumented Java library should depend on `opentelemetry-api`. The API provides abstractions such as:

- `OpenTelemetry`
- `Tracer` and `Span`
- `Meter` and metric instruments
- `Context` and `Baggage`
- `TextMapPropagator`
- Logs API when the version in use supports that need

Maven dependency example:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
</dependency>
```

Dependency versions should be managed consistently using the OpenTelemetry BOM or the project's dependency management mechanism. A library should not force applications to use a specific SDK/exporter version unless there is a clear compatibility reason.

Typically, a library does not need to declare the following production dependencies:

- `opentelemetry-sdk`
- `opentelemetry-exporter-otlp`
- An exporter for a specific backend
- SDK autoconfigure solely to self-initialize telemetry

Those dependencies belong to the application's composition/runtime layer. A specialized instrumentation library may have its own dependencies depending on deployment goals, but must still maintain a clear boundary between API instrumentation and application SDK configuration.

## 3. Why Should Libraries Not Self-Initialize the SDK?

If every library created its own SDK or provider, an application using multiple libraries could inadvertently end up with multiple independent telemetry pipelines.

Common consequences:

- Each SDK has a different Resource or service identity.
- Libraries use inconsistent samplers and processors.
- Each exporter opens its own queues, threads, and connections.
- The same operation may be exported multiple times.
- The application struggles to control endpoints, credentials, and shutdown.
- Unit tests and integration become unpredictable.

Example of a design to avoid in a library:

```java
// Do not do this in a reusable library.
SdkTracerProvider provider = SdkTracerProvider.builder()
    .addSpanProcessor(
        BatchSpanProcessor.builder(exporter).build()
    )
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(provider)
    .buildAndRegisterGlobal();
```

The code snippet above makes the library own the provider, processor, exporter, and global registration. A library should not decide these operational configurations on behalf of the application.

Instead, the library receives an already configured `OpenTelemetry` instance, or retrieves the global instance according to the conventions of the ecosystem it participates in.

## 4. The Application Owns the SDK and Pipelines

The application is responsible for creating and configuring the required providers:

- `SdkTracerProvider` for traces.
- `SdkMeterProvider` for metrics.
- `SdkLoggerProvider` for logs if the application uses the OpenTelemetry Logs SDK.
- SpanProcessor, MetricReader, and LogRecordProcessor.
- Exporter for OTLP or the chosen backend.
- Resource describing the service, version, instance, and environment.
- Sampler and propagators.
- Shutdown, flush, and error handling when the process terminates.

The application can use the Java Agent, Spring Boot integration, or a manually configured SDK. Regardless of the approach, there must be a clear ownership model so that libraries receive the same OpenTelemetry configuration.

## 5. Passing an OpenTelemetry Instance into a Library

A clear and testable approach is to inject `OpenTelemetry` into the library's constructor or factory. The library creates the Tracer/Meter once and retains those API objects.

Client library example:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class PaymentClient {
    private final Tracer tracer;
    private final PaymentTransport transport;

    public PaymentClient(
            OpenTelemetry openTelemetry,
            PaymentTransport transport) {
        this.tracer = openTelemetry.getTracer(
            "com.example.payment-client",
            "2.1.0"
        );
        this.transport = transport;
    }

    public PaymentResult authorize(PaymentCommand command) {
        Span span = tracer.spanBuilder("payment.authorize")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("payment.provider", command.provider());
            return transport.authorize(command);
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(
                io.opentelemetry.api.trace.StatusCode.ERROR
            );
            throw error;
        } finally {
            span.end();
        }
    }
}
```

This example illustrates a library creating a span for its own operation. In practice, if `PaymentTransport` uses an HTTP client already instrumented by the Java Agent, client instrumentation can create the technical span for the HTTP request. The `payment.authorize` span then wraps the broader business operation.

If the library is just a thin wrapper around an HTTP call that is already auto-instrumented, consider whether an extra span adds semantic meaning or merely duplicates the same operation.

## 6. Using GlobalOpenTelemetry When Appropriate

The OpenTelemetry API provides `GlobalOpenTelemetry.get()` so components can retrieve the global instance registered by the application.

Example:

```java
OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();

Tracer tracer = openTelemetry.getTracer(
    "com.example.legacy-library",
    "1.0.0"
);
```

This approach is useful for libraries integrating via global conventions or agent-managed instrumentation. However, it creates an implicit coupling to global state and makes testing or running multiple configurations in the same process harder.

For libraries developed by your team where you can design the API, constructor injection is usually clearer. A library must never call `GlobalOpenTelemetry.set(...)`, `buildAndRegisterGlobal()`, or replace the global instance owned by the application.

If using global access, the application must ensure the SDK is configured at the proper lifecycle stage before instrumented components run. Do not cache a private no-op instance and expect it to automatically turn into an SDK with an exporter.

## 7. Example Spring Boot Application Configuring the SDK

A Spring Boot application can initialize the SDK centrally and inject the same `OpenTelemetry` instance into libraries. The example below illustrates the responsibility of the application composition layer with a trace pipeline:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenTelemetryConfiguration {

    @Bean
    public OpenTelemetry openTelemetry() {
        Resource resource = Resource.getDefault().merge(
            Resource.create(
                Attributes.builder()
                    .put("service.name", "order-service")
                    .put("service.version", "1.4.0")
                    .build()
            )
        );

        OtlpGrpcSpanExporter exporter =
            OtlpGrpcSpanExporter.builder()
                .setEndpoint("http://otel-collector:4317")
                .build();

        SdkTracerProvider tracerProvider =
            SdkTracerProvider.builder()
                .setResource(resource)
                .setSampler(
                    Sampler.parentBased(
                        Sampler.traceIdRatioBased(0.10)
                    )
                )
                .addSpanProcessor(
                    BatchSpanProcessor.builder(exporter).build()
                )
                .build();

        return OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .setPropagators(
                ContextPropagators.create(
                    W3CTraceContextPropagator.getInstance()
                )
            )
            .build();
    }
}
```

This is a minimal trace pipeline configuration example; production requires lifecycle/shutdown handling, endpoint and TLS configuration from deployment settings, as well as meter/log providers if the application exports metrics/logs using the SDK. If the Java Agent or Spring Boot OpenTelemetry starter already creates and manages the SDK, do not create a second SDK following this pattern.

In a Spring Boot application, an `OpenTelemetry` bean can be provided to components using constructor injection. Exporter and sampler configuration should reside in application configuration, environment variables, or secret/config management rather than inside a reusable library.

## 8. Resource Belongs to the Application

A Resource describes the entity emitting telemetry. Common attributes:

- `service.name`
- `service.version`
- `service.instance.id`
- `deployment.environment.name`
- Appropriate runtime or container attributes

A library should not set `service.name` or environment on its own because it does not own the service identity. If a library creates its own Resource and attaches it to its provider, data may appear as an independent service that does not match the host application.

A library can use an instrumentation scope to identify itself. The Resource answers "which process/service emitted the telemetry?", whereas the instrumentation scope answers "which component/library emitted the instrumentation?".

## 9. Instrumentation Scope Identifies the Library

When creating a Tracer or Meter, a library should use a stable scope name, usually based on the package or module name, and can provide a version:

```java
Tracer tracer = openTelemetry.getTracer(
    "com.example.payment-client",
    "2.1.0"
);

Meter meter = openTelemetry.getMeter(
    "com.example.payment-client",
    "2.1.0"
);
```

The scope name is not the service name. Two different applications can both use `com.example.payment-client`, while their Resources remain different.

The scope version should represent the version of the library or instrumentation emitting telemetry. It does not necessarily equal the version of the running application.

## 10. Library API Works Even Without an SDK

If the application has not configured an SDK, the OpenTelemetry API can run in no-op mode. Calls to create spans or metrics will not break business logic simply because there is no exporter.

This is a key characteristic of an API-only dependency: the library does not force every application to enable telemetry. An application can use the library in unit tests, CLI tools, or processes that do not need telemetry export; when an SDK is integrated, the same instrumentation starts emitting data according to the application's configuration.

Do not use the presence of a span to control business logic. Sampling or a no-op implementation can make a span non-recording; business outcomes must never depend on whether telemetry is recorded.

## 11. Propagation Must Also Respect Ownership Boundaries

A library can create spans and use the current Context. If it implements a custom transport or protocol, it can use the propagator provided by the application via the OpenTelemetry instance to inject/extract trace context.

```java
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();

Context current = Context.current();

propagator.inject(
    current,
    requestHeaders,
    (carrier, key, value) -> carrier.put(key, value)
);
```

This example illustrates injecting into a map-based carrier. For HTTP clients/servers already instrumented by the Java Agent, the agent typically handles inject/extract. The library should not add headers again if the transport already has instrumentation, as this can cause duplicate or overwritten context.

Baggage and trace context must also comply with security policies. Never transmit tokens, session secrets, or sensitive data via baggage or telemetry headers.

## 12. Libraries Do Not Manage SDK Shutdown

A reusable library may be closed or instantiated multiple times during an application's lifecycle. The SDK is typically shared across the entire process and may serve multiple libraries.

Therefore, a library should not:

- Call `shutdown()` on a shared provider.
- Call `close()` on an OpenTelemetry SDK created by the application.
- Flush the application's exporter when a library object is closed.
- Create its own exporter threads or queues without an application-controlled lifecycle mechanism.

The application is responsible for flushing and shutting down when the process stops. If a library owns its own resources, it only manages its own resources; it must not close the shared SDK.

## 13. Integrating with Java Agent and Spring Boot Starter

There are two common ways for an application to own the SDK:

1. The Java Agent configures the SDK and auto-instrumentation before the application runs.
2. The Spring Boot starter or in-application SDK configuration creates the providers and exporters.

An API-only library can use an injected instance or the global instance registered by the agent/starter. Avoid initializing an additional independent SDK inside the library or in a secondary configuration.

When using both the Java Agent and a starter, clearly identify which component owns the SDK and which instrumentations are active. Overlapping configurations can create duplicate spans, multiple providers, or multiple exporters sending the same data.

If a library provides Spring Boot auto-configuration, it can register instrumentation beans or wire into the application-owned `OpenTelemetry` bean. A library's auto-configuration should not silently create exporters, set the global SDK, or alter the application's sampler unless that is its explicitly stated responsibility.

## 14. Testing Instrumentation Libraries

A library should test its instrumentation logic independently of a production backend. Some approaches:

- Unit test with the no-op OpenTelemetry API to confirm business logic does not depend on an SDK.
- Test with the SDK test dependency and `InMemorySpanExporter` to verify span name, kind, attributes, events, and parent.
- Verify that spans are ended on both success and exception paths.
- Verify that Context is restored after Scope closes.
- Verify that instrumentation does not create duplicate spans alongside auto-instrumentation in integration tests.
- Verify API/SDK version compatibility with the chosen BOM.

Test concept example:

```java
InMemorySpanExporter exporter = InMemorySpanExporter.create();

SdkTracerProvider provider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(exporter))
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(provider)
    .build();

PaymentClient client = new PaymentClient(openTelemetry, transport);
client.authorize(command);

List<SpanData> spans = exporter.getFinishedSpanItems();
// Assert span name, attributes, kind, and parent context.
```

This test snippet illustrates using the SDK/exporter in test scope. Never put `InMemorySpanExporter` or SDK test dependencies into the library's production dependencies.

## 15. Common Design Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Each library exports to a different endpoint | Library creates its own exporter/SDK | Let the application configure a shared exporter |
| Backend displays multiple fake services | Library sets its own Resource/service.name | Use the Resource owned by the application |
| Trace has no parent | Library ignores current Context or propagation is lost | Use the Context API and check transport instrumentation |
| Duplicate spans | Library instruments an operation already covered by an agent span | Choose a distinct instrumentation boundary |
| SDK shuts down when closing a client | Library closes the shared provider | Only the application manages SDK lifecycle |
| Tests depend on a real Collector | Library lacks a test exporter | Use an in-memory exporter in tests |
| No telemetry in test environment | API is running in no-op mode | Configure a test SDK when asserting telemetry |
| Multiple OpenTelemetry API/SDK versions | Dependency versions are not centrally managed | Use a BOM and inspect the dependency tree |

## 16. Ownership Boundary Checklist

- [ ] Library depends on the OpenTelemetry API to instrument.
- [ ] Library does not initialize the SDK or shared providers itself.
- [ ] Library does not choose exporters, endpoints, or credentials.
- [ ] Library does not set Resource/service identity itself.
- [ ] Library uses a stable instrumentation scope name/version.
- [ ] Tracer and Meter are created once and reused.
- [ ] Spans created by the library have clear lifecycle and Scope management.
- [ ] Current Context is preserved properly; no separate global state is created.
- [ ] Does not duplicate instrumentation already provided by Java Agent/framework.
- [ ] Application configures sampler, processor, reader, exporter, and propagators.
- [ ] Application owns SDK shutdown and flush.
- [ ] Tests use SDK/in-memory exporter in test scope.
- [ ] Dependency versions are managed consistently.
- [ ] Library's Spring Boot auto-configuration does not hijack the application's SDK.

A library and an application can both emit telemetry, but they must maintain a clear ownership boundary. The library uses the OpenTelemetry API to describe spans, metrics, and context for its own operations; the application configures the SDK, Resource, sampler, processors, readers, exporters, and lifecycle. This design enables multiple libraries to share a unified pipeline in Java/Spring Boot while allowing each application to decide how telemetry is collected and operated.

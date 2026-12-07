# GlobalOpenTelemetry, Dependency Injection, and SDK Ownership

A Java/Spring Boot application can produce telemetry from several components: the Java Agent instruments HTTP and JDBC, business libraries create manual spans, Micrometer records metrics, and the logging framework emits operational events. For all these components to share a single OpenTelemetry configuration, the application needs a clear initialization point and a consistent way to supply the observability API.

OpenTelemetry Java provides `GlobalOpenTelemetry` to access a shared OpenTelemetry object within the process/classloader scope. This is convenient for libraries or instrumentation that need a global API lookup without receiving parameters from the application. For application code, **dependency injection (DI)** usually makes telemetry dependencies explicit while clarifying who initializes and who closes the SDK.

SDK ownership is a critical architectural decision. One component must be responsible for building configuration, registering the SDK, supplying it to other components, and closing it when the application stops. If the Java Agent or Spring Boot autoconfiguration already manages the SDK, the application should use the provided instance. If the application configures its own SDK, the application's composition root must retain ownership of that lifecycle.

## 1. Distinguishing the API, SDK, and Global Instance

OpenTelemetry Java separates the API from the SDK:

- **OpenTelemetry API** provides the interfaces used by application code and libraries, such as `OpenTelemetry`, `Tracer`, `Meter`, and context APIs.
- **OpenTelemetry SDK** implements those APIs and manages providers, samplers, processors, readers, exporters, and the Resource.
- **GlobalOpenTelemetry** provides a static access point to a shared registered `OpenTelemetry` object.

Business code generally needs only the API. For instance, a service needs a `Tracer` to create spans, without needing to know whether spans go over OTLP/gRPC, which sampler is active, or where the Collector runs. Those decisions belong to SDK configuration in the application bootstrap layer.

```mermaid
flowchart TD
    A[Application composition root] --> B[OpenTelemetry SDK]
    B --> C[TracerProvider]
    B --> D[MeterProvider]
    B --> E[LoggerProvider if using OTel Logs]
    C --> F[Span processors / sampler]
    D --> G[Metric readers]
    E --> H[Log processors]
    F --> I[Exporters]
    G --> I
    H --> I
    B --> J[OpenTelemetry API]
    J --> K[Application services / libraries]
```

The diagram shows the application initializing the SDK once and then supplying the API to consuming components. Each signal has its own provider and pipeline, while sharing the Resource, propagators, and endpoint configuration.

## 2. What Is GlobalOpenTelemetry?

`GlobalOpenTelemetry` is a static registry in the OpenTelemetry API. When the SDK or an integration component registers a global instance, code can call:

```java
OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();
Tracer tracer = openTelemetry.getTracer("com.example.orders");
```

Instrumentation libraries can use this mechanism to obtain the API without forcing every call site to pass an `OpenTelemetry` object through constructors. The Java Agent can also expose its configured OpenTelemetry instance for instrumentation and application code to access.

If no real instance has been registered yet, the global API can return a no-op implementation. Calls to create spans or metrics still run without failing, but produce no exportable data. Therefore, initialization order matters: the SDK or agent must be ready before application components retrieve and cache a global reference.

### Registering the SDK Globally

When the application owns the SDK and genuinely needs the global API, it can register the SDK in the composition root:

```java
OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setPropagators(
        ContextPropagators.create(W3CTraceContextPropagator.getInstance()))
    .buildAndRegisterGlobal();
```

This is a condensed example; `tracerProvider` and `meterProvider` must be configured with the proper Resource, sampler, processor/reader, and exporters. A logger provider can be added if the application uses the OpenTelemetry Logs SDK and a library version supporting that API.

`buildAndRegisterGlobal()` both builds the SDK and registers it as the global instance. Global registration is designed as a one-time initialization. If an agent, starter, or another piece of code has already registered an instance, attempting to register again can fail or cause ownership conflicts. Do not use this as a way to hot-swap a running SDK.

### When to Call GlobalOpenTelemetry.get()

Avoid calling `GlobalOpenTelemetry.get()` inside static initializers of classes loaded very early unless you are certain the SDK is already registered. Some libraries might cache a no-op reference obtained before the agent or application configuration finishes initializing. The safer approach is to let the bootstrap layer determine when the SDK is created before starting components that depend on telemetry.

Do not let individual libraries register a global SDK on their own. Libraries should only use the API supplied by the application or access the global API per their integration contract. Selecting samplers, endpoints, exporters, Resource, and shutdown belongs to the application or platform operating the process.

## 3. Supplying Dependencies via Dependency Injection

Dependency injection makes the relationship between business components and OpenTelemetry explicit. Instead of calling a static global anywhere, a class receives `OpenTelemetry`, `Tracer`, `Meter`, or a small abstraction via its constructor. This makes the dependency visible in the class structure, easy to swap for test implementations, and centrally managed.

For example, a service receiving `Tracer` via constructor:

```java
public final class OrderService {
    private final Tracer tracer;

    public OrderService(Tracer tracer) {
        this.tracer = tracer;
    }

    public Order createOrder(OrderRequest request) {
        Span span = tracer.spanBuilder("order.create").startSpan();
        try (Scope scope = span.makeCurrent()) {
            return persistOrder(request);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
```

`OrderService` does not know whether the SDK was created by the Java Agent, a Spring Boot starter, or manual configuration. It depends only on `Tracer`. This makes business classes easy to test and avoids coupling to telemetry export details.

If a class needs to produce multiple telemetry signals, it can accept the corresponding APIs:

```java
public final class CheckoutTelemetry {
    private final Tracer tracer;
    private final LongCounter checkoutCounter;
    private final LongHistogram checkoutDuration;

    public CheckoutTelemetry(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.checkout");

        Meter meter = openTelemetry.getMeter("com.example.checkout");
        this.checkoutCounter = meter.counterBuilder("checkout.completed")
            .setDescription("Completed checkout operations")
            .build();
        this.checkoutDuration = meter.histogramBuilder("checkout.duration")
            .ofLongs()
            .setUnit("ms")
            .build();
    }
}
```

This snippet illustrates metrics and tracing APIs in the same object. In production code, choose instrument types, units, and semantic attributes matching your measurement goals; never record request identifiers as high-cardinality metric attributes.

### Passing OpenTelemetry vs. Passing Tracer/Meter?

Two options are common:

- Pass `OpenTelemetry` when a component needs to build multiple instrument types or retrieve tracers/meters by instrumentation scope name.
- Pass `Tracer`, `Meter`, or a narrow facade when a component needs only one specific capability.

Passing a narrow interface minimizes dependencies on business classes. Passing `OpenTelemetry` reduces dependency count and fits factories or components creating multiple instruments. Avoid passing `OpenTelemetrySdk` throughout business classes, as they do not need privileges to configure or close providers.

## 4. The Composition Root Owns the SDK

The composition root is the central place where application components are created and wired together. In a Spring Boot application, the Spring application context and `@Configuration` classes usually fulfill this role. In a plain Java application, it may be the `main` class, startup factory, or bootstrap module.

The composition root should be responsible for:

1. Selecting the SDK source: Java Agent, starter/autoconfiguration, or manual configuration.
2. Setting up the Resource, samplers, propagators, and trace/metric/log pipelines.
3. Building one shared `OpenTelemetry` instance for the application.
4. Providing `OpenTelemetry`, `Tracer`, or `Meter` to components via DI.
5. Closing or shutting down the SDK when the process stops, after application components finish emitting telemetry.

Business libraries should not instantiate their own `SdkTracerProvider`, `SdkMeterProvider`, or exporters per class. Doing so fragments configuration, causes inconsistent Resources, multiplies exporters, and makes shutdown hard to manage.

## 5. Configuring OpenTelemetry as a Bean in Spring Boot

If the application manages its own SDK, you can register an `OpenTelemetrySdk` or `OpenTelemetry` bean in the Spring context and inject it into other components. The example below illustrates the structure, assuming providers are constructed by an appropriate configuration factory:

```java
@Configuration
public class ObservabilityConfiguration {

    @Bean(destroyMethod = "close")
    public OpenTelemetrySdk openTelemetrySdk() {
        SdkTracerProvider tracerProvider = createTracerProvider();
        SdkMeterProvider meterProvider = createMeterProvider();

        return OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .setMeterProvider(meterProvider)
            .setPropagators(
                ContextPropagators.create(
                    W3CTraceContextPropagator.getInstance()))
            .build();
    }

    @Bean
    public Tracer orderTracer(OpenTelemetry openTelemetry) {
        return openTelemetry.getTracer("com.example.orders", "1.0.0");
    }
}
```

This is a configuration skeleton; `createTracerProvider()` and `createMeterProvider()` represent project-specific factories rather than built-in OpenTelemetry methods. Spring manages the bean and calls `close()` when the context closes if the SDK is created and owned by that bean. Ensure providers built in the factory belong to this SDK and are not closed by another bean.

If the application uses a starter or autoconfiguration that already provides an `OpenTelemetry` bean, inject that bean instead of declaring a new SDK. Avoid creating two competing beans of the same type or both letting a starter manage the SDK and registering a global SDK manually. Exact starter configuration depends on the version and integration chosen by the project.

## 6. SDK Ownership When Using the Java Agent

The OpenTelemetry Java Agent is a popular way to instrument applications without changing much source code. The agent initializes and manages the SDK and sets up instrumentations, Resource, samplers, propagators, and exporters from runtime configuration. In this model, the agent is the SDK owner.

The application can use the global API supplied by the agent or receive the API through framework integration. If using DI, application configuration can retrieve the OpenTelemetry instance registered by the agent and expose it as a dependency. Make sure not to construct a second SDK just to obtain a `Tracer` or add an exporter.

When the agent manages the SDK:

- Configure endpoints, protocols, Resource, and sampling via the agent's mechanisms.
- Call `GlobalOpenTelemetry.get()` after the agent initializes if the global API is needed.
- Do not call `buildAndRegisterGlobal()` to replace the agent's instance.
- Do not manually close providers or the global instance owned by the agent.
- If manual instrumentation is needed, obtain a `Tracer` from the existing instance and create supplementary spans.

If deep customization not supported by the agent is needed, review official extensions or configuration hooks before changing architecture. Two SDKs instrumenting the same library can create duplicate spans, disconnected traces, or double-exported telemetry.

## 7. SDK Ownership When Using Spring Boot Starter or Autoconfiguration

A starter or autoconfiguration module can create provider and exporter beans from application configuration. In that case, the Spring context manages the configured beans while the integration module wires the required components.

In this model, identify which bean is the primary `OpenTelemetry` source. Services should inject `OpenTelemetry` or narrow APIs supplied by configuration. Do not build a new `SdkTracerProvider` in every `@Configuration` class just to get a separate tracer; call `getTracer()` on the managed instance.

When modifying configuration, check bean initialization order and auto-configuration conditions. A custom bean might cause auto-configuration to back off or create two registries if conditions mismatch. Use the starter's documented extension points and verify that providers share the designed Resource.

## 8. Lifecycle, Flush, and Shutdown

The SDK contains components that buffer data temporarily, such as batch span processors or periodic metric readers. When the application stops, stop accepting new work, allow in-flight requests to finish, flush queued data, and shut down providers.

For a self-owned SDK, the owner calls `forceFlush()` when ensuring pending data is pushed and calls `close()`/`shutdown()` per the SDK version's API. `OpenTelemetrySdk.close()` shuts down the SDK components owned by that instance; if managing providers separately, understand ownership clearly so you neither double-close nor miss a provider.

An appropriate shutdown sequence is typically:

1. Stop accepting new requests or work.
2. Wait for in-flight requests and tasks to finish within allowed time bounds.
3. Flush traces, metrics, and logs if pipelines hold pending data.
4. Close the SDK/providers and release exporters, schedulers, or network resources.
5. Exit the process before the platform's termination grace period expires.

In Spring Boot, bean lifecycle and `destroyMethod` can handle closing the SDK. Never let individual service beans call shutdown, because services are only API consumers. If the Java Agent or a starter owns the SDK, let that component manage shutdown; the application should not close the global instance.

Flush does not guarantee absolute delivery. If the Collector or backend cannot receive data, timeouts and queue limits can still cause telemetry to be dropped. Choose appropriate shutdown timeouts and monitor export errors to understand real-world bounds.

## 9. Testing with the Global API and DI

Global state can cause tests to interfere with one another. One test registering a global SDK can cause another test to receive the wrong instance, or a test might cache a no-op API acquired before the SDK was set up. Therefore, unit tests should generally inject `Tracer`/`OpenTelemetry` into the class under test instead of relying on `GlobalOpenTelemetry`.

Common testing patterns:

- **Business unit tests:** pass a no-op API or test-appropriate implementation through the constructor; focus on verifying business outcomes.
- **Span creation tests:** use a test SDK/in-memory exporter or test exporter to assert span names, attributes, statuses, and parent-child relationships.
- **Spring context tests:** boot the application context and verify there is only one primary `OpenTelemetry` source and beans receive the same instance.
- **Integration tests:** ship telemetry to a test Collector or mock endpoint to verify Resource, propagation, and export.
- **Shutdown tests:** verify providers flush/close with the context lifecycle and no stray threads or exporters remain active.

If a test must register a global SDK, isolate it, control initialization order, and use a test-only reset mechanism if provided by the API version. Never reset the global instance in production applications. For most business code, DI remains preferable because tests can instantiate objects with isolated dependencies without altering global state.

## 10. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `GlobalOpenTelemetry.get()` too early | Component may cache a no-op API before the SDK is ready | Initialize SDK/agent before creating dependent components; prefer DI |
| Calling `buildAndRegisterGlobal()` in multiple places | Registration conflicts or competing SDK configurations | Only the composition root or chosen platform owns global registration |
| Java Agent and application both create an SDK | Duplicate spans, fragmented traces, or double-exported data | Choose one SDK owner and reuse its instance |
| Library creates its own exporters/providers | Scattered config, inconsistent Resource, difficult shutdown | Let the application configure the SDK; libraries accept the API via DI or global per contract |
| Passing `OpenTelemetrySdk` throughout business code | Classes couple to configuration details and can interfere with lifecycle | Pass `OpenTelemetry`, `Tracer`, `Meter`, or a narrow facade |
| Consumer closes the SDK itself | Other components lose telemetry or exporters close prematurely | Only the SDK owner shuts down the SDK |
| Tests mutate global state | Order-dependent tests and poor parallel execution | Use DI and isolated test SDKs; isolate tests requiring global state |
| Initializing the SDK per request | Resource waste, multiple pipelines, and loss of consistency | Initialize once for the application lifecycle |

Another issue is confusing DI with context propagation. Injecting the same `Tracer` into services does not automatically carry the active span across HTTP, message brokers, or thread pools. Propagation requires instrumentation to inject/extract metadata; asynchronous work requires explicit context propagation. DI supplies the API object, while context determines which span is active during an operation.

## 11. Choosing an Ownership Model for Java/Spring Boot Applications

Use the following mapping to choose the right model:

| Scenario | SDK Owner | How the Application Obtains the API |
|---|---|---|
| Running with OpenTelemetry Java Agent | Java Agent | Global API or integrated bean/facade |
| Using starter/autoconfiguration managing providers | Starter/application context per integration contract | Inject `OpenTelemetry`, `Tracer`, or `Meter` bean |
| Configuring SDK manually in Spring Boot | Configuration bean at composition root | Constructor injection |
| Plain Java application | Bootstrap/main module | Pass dependency when building the object graph |
| Library shared across multiple applications | Integrating application owns the SDK | Receive API from application; do not register global |

For a new Spring Boot service, DI is typically the cleanest option: configure OpenTelemetry in the application context, supply `Tracer` or `OpenTelemetry` to services, and let the context close the SDK when the application stops. When deploying with the Java Agent, the agent is the owner and the application simply uses the provided instance. The global API fits when compatibility is needed with libraries or instrumentation that cannot receive dependencies via constructor.

## 12. Procedure for Verifying SDK Ownership

Before moving configuration to production, verify the following:

1. Confirm whether the SDK is created by the Java Agent, starter/autoconfiguration, or application code.
2. Locate the single place registering `GlobalOpenTelemetry` if the system uses the global API.
3. Confirm services receive the same `OpenTelemetry` instance or sub-APIs built from the same providers.
4. Verify `Tracer`, `Meter`, and logger instrumentation scopes have stable names matching the telemetry-producing module.
5. Send a test request and verify spans, metrics, or logs reach the intended exporter/Collector.
6. Verify the Resource and propagators are configured on the same SDK used by all components.
7. Stop the application context or process and verify only the SDK owner performs flush/shutdown.
8. Run tests in parallel to detect reliance on global state or initialization order.

If telemetry is missing, check whether components are using a real SDK-backed API or a no-op instance, then inspect providers, samplers, processors/readers, and exporters. If telemetry appears twice, audit all SDK initialization points, Java Agent, starters, and exporter registries. If traces break across thread hops or service boundaries, inspect context propagation separately; changing how `Tracer` is injected will not fix propagation errors.

## 13. Design Principles

Each process should have a single clear owner for the SDK and its lifecycle. The application decides whether the SDK is built manually or managed by an agent/starter; business components receive required APIs via DI; shared libraries do not configure exporters or close the host application's SDK. Use `GlobalOpenTelemetry` only when a shared global entry point or library compatibility is required, and ensure registration happens before consumers capture references.

When ownership, initialization, and shutdown are centralized, configuration for Resource, samplers, propagators, and exporters remains consistent across the application. Business code stays focused on observable operations, while the bootstrap layer connects telemetry to the OpenTelemetry Collector for cross-service diagnostics.

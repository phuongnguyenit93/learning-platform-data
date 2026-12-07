# Initializing Once and Avoiding Multiple Competing SDKs in the Same Application

The OpenTelemetry SDK manages how an application creates, processes, and exports traces, metrics, and logs. In a Java/Spring Boot application, the SDK typically owns the providers, samplers, processors, readers, exporters, and shared Resource used by instrumentation components. If multiple components independently initialize an SDK or register a global instance, the application can suffer configuration conflicts, duplicated data, inconsistent context, or startup errors.

An application should have a single place responsible for initializing and managing the OpenTelemetry SDK lifecycle. Business libraries and instrumentation libraries use the OpenTelemetry API to acquire tracers, meters, or loggers from the provided instance. They should never instantiate their own SDK, exporters, or global providers.

## 1. Why Is a Single SDK Owner Needed?

A JVM process can contain many modules, frameworks, and libraries. For instance, a Spring Boot application might use HTTP clients, JDBC, Kafka, logging libraries, and domain modules—all capable of emitting telemetry.

If each module initializes its own SDK, the system can end up with multiple independent providers and pipelines:

- Each SDK may use a different Resource, splitting the same service across multiple identities.
- SDKs may use different samplers, making trace retention rates inconsistent.
- Each SDK may spin up its own exporters and batch processors, multiplying connections and outbound data volume.
- Components may obtain tracers from a global instance that differs from the SDK used by other modules.
- Multiple SDKs instrumenting the same library can generate duplicate spans.
- Multiple places registering a global instance can fail at startup or become class-loading-order dependent.

The core issue is **ownership and lifecycle**. One application-level component must decide which SDK is used, how it is configured, when it starts, and when it shuts down. Downstream libraries should depend solely on the API.

## 2. Distinguishing the API, SDK, and Global Instance

| Component | Responsibility | Where Ownership Belongs |
|---|---|---|
| OpenTelemetry API | Provides interfaces to obtain tracers, meters, loggers, and context | Application modules and libraries |
| OpenTelemetry SDK | Implements providers, samplers, processors, readers, and exporters | A single application-level initialization component |
| Global OpenTelemetry | Supplies a shared instance for code using the global API | One owner per process |
| Instrumentation agent or starter | Automatically instruments and may configure the SDK itself | Chosen as the single primary initialization mechanism |
| OpenTelemetry Collector | Receives, processes, and forwards telemetry after export | Observability infrastructure, independent of JVM SDK lifecycle |

The OpenTelemetry API can be used without libraries calling the SDK directly. This is an important boundary: HTTP or JDBC libraries need only the API to create spans; the application decides the concrete SDK and export destination.

The global instance is a shared access point within a JVM. When the application registers the global instance, components calling `GlobalOpenTelemetry.get()` obtain the same OpenTelemetry object. Global registration must happen once and before instrumentation starts emitting telemetry.

An application can still create tracers under different instrumentation scopes. That does not mean there are multiple SDKs. For example, a tracer for the `orders` module and a tracer for the `payments` module can come from the same OpenTelemetry instance while carrying distinct scope names.

## 3. Choosing One Primary Initialization Mechanism

In Java/Spring Boot, there are typically three deployment options. Choose one mechanism as the SDK owner per process:

| Deployment Approach | Who Initializes the SDK? | What Should the Application Do? |
|---|---|---|
| OpenTelemetry Java Agent | The Java agent initializes the SDK and configures automatic instrumentation | Configure via environment variables or system properties; do not register a global SDK again |
| Spring Boot OpenTelemetry starter or auto-configuration | The starter's auto-configuration mechanism | Use the configuration and beans provided by the starter; avoid adding a manual SDK |
| Manual SDK initialization | A single application-level configuration | Create providers, exporters, and processors, and register one global instance |

Both the Java Agent and a starter can auto-instrument libraries and manage the SDK. Enabling both simultaneously can instrument a library twice or cause multiple mechanisms to attempt configuring providers. Explicitly select either the agent or the starter as the primary mechanism, and enable supplementary integrations only after verifying there is no functional overlap.

If the application uses the Java Agent, do not construct a new `OpenTelemetrySdk` and call `buildAndRegisterGlobal()` in application code. If a starter already supplies the SDK, do not add another manual configuration that registers global. If choosing manual initialization, avoid enabling another auto-configuration mechanism that takes ownership of the SDK.

## 4. Initialization Order in an Application

The SDK must be ready before components begin emitting telemetry. A controllable initialization order is:

~~~mermaid
flowchart TD
    A["Read deployment configuration"] --> B["Build Resource"]
    B --> C["Create exporters"]
    C --> D["Create samplers, processors, and readers"]
    D --> E["Create TracerProvider, MeterProvider, LoggerProvider"]
    E --> F["Build OpenTelemetrySdk"]
    F --> G["Register global once"]
    G --> H["Initialize instrumentation and services"]
    H --> I["Application handles requests"]
    I --> J["Shut down when application stops"]
~~~

These steps depend on one another:

1. **Read configuration:** determine service name, version, environment, endpoint, protocol, sampling, and security settings.
2. **Build Resource:** attach service, process, and environment identification.
3. **Create exporters:** configure telemetry destinations such as an OTLP Collector.
4. **Create processing policies:** configure the trace sampler, span processor, metric reader, and log record processor.
5. **Create providers:** each signal has its own provider, all belonging to the same SDK instance.
6. **Build the SDK:** assemble providers and propagators into a single `OpenTelemetrySdk` object.
7. **Register global:** if global access is required, register once before instrumentation runs.
8. **Initialize services:** modules acquire tracers, meters, and loggers from the shared instance.
9. **Shutdown:** flush and close resources when the Spring context stops.

Never initialize the SDK inside a business service constructor, per request, inside a message listener, or in methods invoked repeatedly. Those locations can run many times and unexpectedly spawn new providers/exporters.

## 5. Manual SDK Initialization in Java

When an application chooses to manage its own SDK, it can create a tracer provider and register it into `OpenTelemetrySdk`. The example below illustrates configuring traces over OTLP/gRPC:

~~~java
Resource resource = Resource.getDefault().merge(
    Resource.create(
        Attributes.of(
            AttributeKey.stringKey("service.name"), "orders-service",
            AttributeKey.stringKey("service.version"), "2.4.1",
            AttributeKey.stringKey("deployment.environment.name"), "production"
        )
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

OpenTelemetrySdk openTelemetry =
    OpenTelemetrySdk.builder()
        .setTracerProvider(tracerProvider)
        .buildAndRegisterGlobal();
~~~

This is a minimal example focused on traces. To export metrics and logs, the application must also build a `MeterProvider` with an appropriate `MetricReader` and a `LoggerProvider` with a `LogRecordProcessor` and corresponding exporter, then attach them to the **exact same** `OpenTelemetrySdkBuilder` via `setMeterProvider(...)` and `setLoggerProvider(...)`.

Key considerations:

- `Resource.getDefault()` provides default attributes detected by the SDK; the application can merge additional service identity and deployment metadata.
- `Sampler.parentBased(...)` lets child spans honor the parent span's sampling decision; the `0.10` ratio here is illustrative and should be tuned to traffic and operational requirements.
- `BatchSpanProcessor` batches spans before exporting to reduce overhead. Do not create a separate processor per tracer.
- Exporters should be managed alongside providers. Do not create separate exporters in each service or per request.
- Endpoints, TLS, certificates, and authentication should come from appropriate deployment configuration. Never put tokens or private keys in source code.

After initialization, modules can use the shared instance:

~~~java
Tracer tracer = openTelemetry.getTracer(
    "com.example.orders",
    "2.4.1"
);

Meter meter = openTelemetry.getMeter(
    "com.example.orders",
    "2.4.1"
);
~~~

Each instrumentation scope can have its own name and version. These tracers and meters still come from one SDK and share the Resource and corresponding provider configurations.

## 6. Managing the SDK with the Spring Boot Lifecycle

In Spring Boot, manual SDK configuration should live in an application-level configuration class and be managed as a singleton bean. By default, Spring creates one singleton bean per `ApplicationContext`. Components inject `OpenTelemetry` or specific APIs rather than instantiating providers themselves.

Example bean structure when the application owns the SDK:

~~~java
@Configuration
public class OpenTelemetryConfiguration {

    @Bean(destroyMethod = "close")
    public OpenTelemetrySdk openTelemetrySdk() {
        // Create Resource, exporters, and providers exactly once.
        // Attach providers to a single OpenTelemetrySdkBuilder.
        // Register global here if the application needs global access.
        return createAndRegisterOpenTelemetrySdk();
    }
}
~~~

`createAndRegisterOpenTelemetrySdk()` represents application-level initialization logic. In real code, replace the placeholder with the SDK builder; never allow multiple `@Configuration` classes to register global simultaneously.

Components can obtain a tracer from the shared bean:

~~~java
@Component
public class OrderService {

    private final Tracer tracer;

    public OrderService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.orders"
        );
    }

    public void reserveOrder() {
        Span span = tracer.spanBuilder("order.reserve").startSpan();
        try (Scope scope = span.makeCurrent()) {
            // Execute business logic.
        } finally {
            span.end();
        }
    }
}
~~~

The example illustrates API dependency injection. In real applications, you can inject `OpenTelemetry` directly or expose a shared tracer bean derived from the SDK. Never invoke the SDK builder inside `OrderService`.

When the Spring context stops, the bean lifecycle invokes the SDK close method. The SDK and providers need an opportunity to flush queued data and release exporters. Never shut down the SDK after a single request or when a child component finishes.

If the Java Agent or a starter owns the SDK, use the instance supplied by that mechanism. Do not build a manual SDK bean just to inject into services.

## 7. Configuring with the Java Agent

When the Java Agent is the owner, most configuration can be supplied via environment variables. Example:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_RESOURCE_ATTRIBUTES=service.version=2.4.1,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

In this deployment model:

- The agent initializes the SDK and installs compatible instrumentations.
- `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES` configure the Resource.
- Endpoint and protocol determine where telemetry is sent.
- Sampler controls the ratio of traces recorded per policy.
- Application code can use the OpenTelemetry API to add custom business spans, obtaining the instance via the global API exposed by the agent.

Do not add manual global SDK registration code into an application running with the Agent. To adjust behavior, prefer agent configuration and check supported extensions for your version.

## 8. Does Creating Multiple Providers Mean Multiple SDKs?

No. The OpenTelemetry SDK has distinct providers for each signal:

- `TracerProvider` creates tracers and manages span processors.
- `MeterProvider` creates meters and manages metric readers.
- `LoggerProvider` creates loggers and manages log record processors.

A single `OpenTelemetrySdk` can hold all three providers—that is the normal architecture. Problems arise when multiple places build independent SDKs, register conflicting globals, or ship the same data through unintended duplicate pipelines.

Similarly, creating multiple tracers by instrumentation scope is normal:

~~~java
Tracer orderTracer =
    openTelemetry.getTracer("com.example.orders");

Tracer paymentTracer =
    openTelemetry.getTracer("com.example.payments");

Tracer inventoryTracer =
    openTelemetry.getTracer("com.example.inventory");
~~~

These tracers all use the same `OpenTelemetry` instance. Scopes distinguish instrumentation sources without spawning extra SDKs or exporters.

A library using the OpenTelemetry API should accept the API from the application or retrieve tracers through the API as documented by its integration model. Libraries should never call `OpenTelemetrySdk.builder()`, configure OTLP endpoints, or register global instances. Exporter and backend choices belong at the application or platform level.

## 9. Common Competing-SDK Scenarios

| Scenario | Potential Issue | Resolution |
|---|---|---|
| Java Agent and manual SDK both register global | Registration conflict or instrumentation using an unexpected instance | Choose either the Agent or manual SDK as owner |
| Spring Boot starter and custom SDK configuration both active | Duplicate providers, exporters, or competing beans | Use auto-configuration or manual config, never both owning the SDK |
| Agent and starter both instrument HTTP/JDBC | Duplicate spans or doubled telemetry records | Audit active instrumentations and disable duplicates via supported config |
| Each business service builds its own SDK | Inconsistent Resource, samplers, and exporters | Inject a single shared `OpenTelemetry` instance |
| SDK built on every request | High memory, connection, and CPU overhead; improper shutdown | Initialize once at the application level |
| Multiple exporters send one signal to the same backend | Duplicate data and higher ingestion costs | Designate one export pipeline or intentional routing |
| One provider shuts down while other services still run | Telemetry stops recording or exporting | Only the application-level owner manages shutdown |
| Tests register global SDK multiple times in one JVM | Order-dependent tests or global registration errors | Use non-global SDKs where possible; enforce clear lifecycle and isolation |

If span or metric counts jump unexpectedly after adding an agent or starter, check whether instrumentation was enabled twice. Compare span counts for a single test request, SDK startup logs, and exporter metrics at the Collector.

## 10. Timely Shutdown and Flush

Batch processors and exporters may still hold queued data when an application stops. If the process terminates abruptly, some telemetry may remain unsent.

The SDK owner should manage shutdown in step with the application lifecycle:

1. Stop accepting new work or initiate graceful shutdown.
2. Allow in-flight requests and tasks to complete within the platform's grace window.
3. Call SDK shutdown/close so processors and exporters flush pending data.
4. Wait for completion within a bounded timeout.
5. Let the process exit once telemetry resources are released or the timeout elapses.

Never call force flush at the end of every request. That adds latency and defeats batching benefits. Likewise, do not register separate shutdown hooks in every module; the Spring bean lifecycle or a single owner should close the SDK.

If the backend or Collector is unreachable at shutdown, flushing can still fail after timeout. Queues and retries reduce data loss in transient scenarios but do not guarantee durable storage. Set graceful shutdown periods appropriately relative to export times and platform policies.

## 11. Testing Single Initialization

A test plan should confirm both SDK uniqueness and actual telemetry delivery:

1. Boot the application with exactly one SDK ownership mechanism.
2. Inspect startup logs to confirm the agent, starter, or manual bean loaded properly.
3. Send a business request that creates a span.
4. Verify the span appears once with the right Resource, instrumentation scope, and trace context.
5. Check metrics and logs if those providers are enabled.
6. Verify the Collector receives the expected signals with no duplicates from double instrumentation.
7. Trigger graceful shutdown and confirm queued batch data flushes.
8. Restart the application to confirm a fresh instance Resource and lifecycle initialize cleanly.

In unit tests, inject an isolated test SDK without registering global. This lets tests control samplers, use an in-memory exporter, and inspect output without polluting global state for other tests. For integration tests needing global access, register once per test JVM and keep initialization/cleanup strictly ordered.

## 12. Pre-Production Checklist for the SDK

- [ ] A single primary mechanism is chosen: Java Agent, Spring Boot starter, or manual SDK.
- [ ] Exactly one application-level owner exists for the global `OpenTelemetry` instance.
- [ ] The SDK initializes before instrumentation and services begin using it.
- [ ] Resource and samplers are configured centrally.
- [ ] Trace, metric, and log providers belong to the same SDK instance.
- [ ] Exporters and processors are not duplicated across modules or requests.
- [ ] Business libraries depend solely on the OpenTelemetry API.
- [ ] Spring manages the SDK via a singleton bean and proper lifecycle when self-initialized.
- [ ] No overlapping instrumentation exists between the Agent, starter, and manual setup.
- [ ] Shutdown includes flushing with a bounded timeout.
- [ ] Tests verify spans are not duplicated and telemetry reaches the Collector once per configuration.

## 13. Conclusion

Initializing once gives a Java/Spring Boot application a consistent telemetry configuration and a manageable lifecycle. A single `OpenTelemetrySdk` can house `TracerProvider`, `MeterProvider`, and `LoggerProvider`; multiple tracers or meters across instrumentation scopes can still share that SDK.

The critical rule is to choose one SDK owner per process: the Java Agent, Spring Boot auto-configuration, or manual configuration. Other modules use the OpenTelemetry API and consume the shared instance. By initializing before instrumentation, centralizing Resource and exporter setup, and shutting down cleanly with the lifecycle, the application avoids conflicts, duplicate telemetry, and data loss at exit.

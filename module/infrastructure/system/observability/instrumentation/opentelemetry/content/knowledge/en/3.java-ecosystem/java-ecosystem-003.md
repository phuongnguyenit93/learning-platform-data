# Spring Boot starter and library-integration instrumentation

Spring Boot helps Java applications connect many libraries such as Spring MVC, WebFlux, HTTP clients, JDBC, Kafka, and Micrometer. When integrating OpenTelemetry, these libraries can automatically create spans and measurements at technical boundaries; business code adds context at important steps. The Spring Boot starter bundles SDK configuration and instrumentation into the application startup lifecycle, reducing manual configuration and keeping telemetry consistent across components.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, focusing on how to integrate OpenTelemetry with the Java/Spring Boot ecosystem to collect traces, metrics, and logs. The emphasis is on choosing an appropriate starter, understanding library instrumentation, connecting Micrometer Observation, adding business measurements, and verifying context throughout a request.

## 1. Why integrate at the library level?

A Spring Boot request typically passes through multiple components: the HTTP server receives the request, the controller calls a service, the service queries a database, calls another HTTP service, or sends a message to a broker. Creating only a single span in the controller leaves out most of the timing and dependency relationships in the trace. Writing custom instrumentation for every library makes observation code implementation-dependent and hard to maintain across upgrades.

Library-level instrumentation handles most repetitive work. When a library is supported, instrumentation can automatically:

- Create a server span for incoming requests and record route, method, and status according to appropriate semantic conventions.
- Create a client span for outbound HTTP calls while injecting trace context into headers.
- Create spans for database queries or messaging operations when the corresponding driver/client is supported.
- Attach error details, duration, and technical attributes known to the library.
- Correlate logs or measurements with the current context when the corresponding integration is configured.

Business code still needs to supply information that libraries cannot infer, such as `order.validate`, `payment.authorize`, or `inventory.reserve`. The goal is for traces to show both technical activity and the business journey, with meaningful names and attributes.

```mermaid
flowchart TD
    A[HTTP request] --> B[Spring MVC / WebFlux instrumentation]
    B --> C[Controller]
    C --> D[Business service span]
    D --> E[JDBC instrumentation]
    D --> F[HTTP client instrumentation]
    D --> G[Kafka instrumentation]
    E --> H[OpenTelemetry SDK]
    F --> H
    G --> H
    B --> H
    H --> I[OTLP Exporter]
    I --> J[OpenTelemetry Collector]
```

Automatic instrumentation produces data based on the hooks exposed by libraries. It does not understand full business semantics, nor can it automatically propagate context across every custom executor, thread pool, or message broker. Specific boundaries require manual instrumentation and verification with real traces.

## 2. Choosing how to integrate OpenTelemetry with Spring Boot

In Java applications, there are three common deployment approaches:

| Integration approach | How it works | When appropriate |
|---|---|---|
| OpenTelemetry Java agent | Attaches instrumentation at JVM startup; most configuration stays outside application code | Want fast instrumentation across many libraries with minimal source code changes |
| OpenTelemetry Spring Boot starter | Integrates auto-configuration and instrumentation into the Spring Boot lifecycle | Want to manage dependencies and configuration alongside the Spring Boot application |
| Manual OpenTelemetry SDK/API | Application creates providers, exporters, and instrumentation itself | Need fine-grained control or integration with unsupported libraries |

Avoid having multiple mechanisms instrument the same library unintentionally. For instance, the Java agent and starter might both create spans for an HTTP request; the result is duplicate spans in traces or data exported twice. Before adding dependencies, determine which component owns SDK initialization and which components produce instrumentation.

### 2.1. Adding the Spring Boot starter

OpenTelemetry provides a Spring Boot starter via the `opentelemetry-spring-boot-starter` artifact under the `io.opentelemetry.instrumentation` group. Manage the starter version and related instrumentations with the corresponding BOM to avoid mixing incompatible versions.

Example Maven dependency declaration:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry.instrumentation</groupId>
            <artifactId>opentelemetry-instrumentation-bom</artifactId>
            <version>${otel.instrumentation.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>io.opentelemetry.instrumentation</groupId>
        <artifactId>opentelemetry-spring-boot-starter</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <!-- Only needed when using @Observed via Spring AOP. -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-aop</artifactId>
    </dependency>
</dependencies>
```

`otel.instrumentation.version` is the version chosen in the project's dependency management. Check the starter's compatibility matrix against the versions of Spring Boot, Java, and libraries in use. Do not assume every starter version supports the same set of frameworks or the same configuration keys.

The starter can automatically configure the SDK, Resource, exporters, and compatible instrumentations on the classpath. Therefore, when using the starter, do not manually create extra `SdkTracerProvider`, `SdkMeterProvider`, or `SdkLoggerProvider` instances unless explicitly required and you understand how they connect to the active SDK.

### 2.2. Declaring exporter and Resource configuration

OpenTelemetry configuration can be set via environment variables or system properties. The example below uses OTLP/HTTP protobuf to send data to the Collector on port `4318`:

```properties
otel.service.name=order-api
otel.resource.attributes=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production

otel.exporter.otlp.endpoint=http://otel-collector:4318
otel.exporter.otlp.protocol=http/protobuf

otel.traces.exporter=otlp
otel.metrics.exporter=otlp
otel.logs.exporter=otlp
otel.propagators=tracecontext,baggage

otel.traces.sampler=parentbased_traceidratio
otel.traces.sampler.arg=0.10
```

These keys are common OpenTelemetry settings supported by SDK autoconfigure and the starter depending on version. If using OTLP/gRPC, configure protocol as `grpc` and typically point the endpoint to port `4317`. The endpoint, protocol, and receiver must match; sending gRPC to an HTTP receiver or vice versa causes export failures.

`service.name` should identify a stable logical service name. `service.version` and `deployment.environment.name` distinguish releases and environments. Do not use a pod ID or hostname as `service.name`, because replicas of the same service would be split into separate entities in the backend.

The `0.10` ratio is just an example. When choosing a sampler, account for traffic volume, storage capacity, and investigation needs. If the Collector uses tail sampling to retain error or slow traces, the head sampler in the application must forward enough traces for evaluation; the Collector cannot recover spans dropped before export.

## 3. Automatic instrumentation in the Spring ecosystem

The starter only instruments libraries that have an integration compatible with the running version and are present on the classpath. Adding the starter does not mean every Java library automatically generates telemetry.

### 3.1. Spring MVC and WebFlux

For Spring MVC applications, instrumentation can create a server span when a request enters DispatcherServlet. For WebFlux applications, instrumentation tracks requests across the reactive pipeline. These spans typically serve as the trace entry point in the current service.

Useful technical details include HTTP method, normalized route, status code, and error type. Use route templates like `/orders/{orderId}` rather than raw URLs containing IDs. Route templates help group data and avoid creating attributes with too many distinct values.

A simple controller can keep its business code unchanged:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(@RequestBody CreateOrderRequest request) {
        OrderResponse response = orderService.create(request);
        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
```

When appropriate Spring Web instrumentation is enabled, requests to the controller receive a server span without manually creating a span duplicating the HTTP span. Business code should create child spans for meaningful processing steps, such as order validation or inventory reservation.

### 3.2. HTTP clients

Spring applications may use `RestClient`, `RestTemplate`, or `WebClient`. Corresponding integrations can create client spans and inject `traceparent` into outbound requests. The receiving service extracts the context so its server span becomes a child span in the same trace.

Example request flow:

```text
Browser
  -> order-api: POST /orders
       -> inventory-api: GET /stock/{sku}
       -> payment-api: POST /payments
```

If all three services have working instrumentation and propagation, the backend can display one trace containing the `order-api` server span, the client span calling `inventory-api`, the server span in `inventory-api`, and the corresponding spans for `payment-api`. If each service starts a new trace, the trace splits and it becomes difficult to determine overall request latency.

Not every custom HTTP client is instrumented. For internal client wrappers or custom transports, check existing integrations; if none exist, add propagator inject/extract and create spans at the call boundary.

### 3.3. JDBC and data access

JDBC instrumentation can create spans for database operations, recording operation type and connection details at an appropriate level. This helps determine whether slow requests stem from application logic or database queries.

Points to note:

- Do not attach full SQL statements containing sensitive literals to spans.
- Do not put query parameter values or database credentials into telemetry attributes.
- Use standard operation names or attributes provided by instrumentation; avoid adding redundant attributes with duplicate meaning.
- For R2DBC or non-JDBC data access libraries, check for separate integrations; JDBC instrumentation does not automatically cover every driver.

### 3.4. Messaging and background tasks

For Kafka, JMS, or supported messaging clients, instrumentation can create spans when producers send messages and consumers process messages. Context must be injected into message headers/metadata and extracted on the consumer side.

Unlike HTTP request-response, messaging can involve long queue times and asynchronous processing. Determine the appropriate trace relationship: a consumer span may continue the producer's context or use span links when a message belongs to multiple traces or is processed in a batch. Do not hold a thread-local context across message wait times; context must travel with the message.

For scheduled jobs, executors, or `CompletableFuture`, ensure context is propagated across execution boundaries. Instrumentation libraries may support common executors, while custom thread pools or schedulers must be checked individually.

## 4. Integrating Micrometer Observation and measurements in Spring Boot

Spring Boot uses Micrometer to provide a unified observation layer for metrics and tracing. An `Observation` describes an operation; handlers can convert an observation into metrics, spans, or both depending on configuration. This is helpful when an application wants to use Spring-ecosystem APIs while feeding data into an OpenTelemetry platform.

Distinguish three components:

- **Micrometer Observation** describes an operation and its observation lifecycle in the application.
- **Micrometer Metrics** provides `MeterRegistry`, `Counter`, `Timer`, `Gauge`, and aggregated measurements.
- **Micrometer Tracing** provides abstractions for spans and traces; a corresponding bridge connects this abstraction to a tracing implementation such as OpenTelemetry.

Simply adding Spring Boot Actuator does not automatically route Micrometer metrics through the OpenTelemetry SDK's OTLP exporter. Choose the export path explicitly: an appropriate Micrometer registry, a compatible metrics bridge, or the OpenTelemetry metrics API. The `micrometer-tracing-bridge-otel` bridge connects Micrometer tracing to OpenTelemetry; by itself, it does not automatically forward every `MeterRegistry` to the SDK's OTLP exporter. Avoid exporting the same measurement through two pipelines unless there is a specific reason.

### 4.1. Recording duration with Timer

With `MeterRegistry`, `Timer` measures call counts and execution duration distribution. It is an appropriate choice for timed operations such as processing an order or calling a payment service.

```java
@Service
class OrderService {
    private final Timer processTimer;

    OrderService(MeterRegistry meterRegistry) {
        this.processTimer = Timer.builder("business.order.process.duration")
            .description("Order processing duration")
            .tag("channel", "web")
            .register(meterRegistry);
    }

    OrderResponse create(CreateOrderRequest request) {
        return processTimer.record(() -> doCreate(request));
    }

    private OrderResponse doCreate(CreateOrderRequest request) {
        // Perform validation and persist the order.
        return new OrderResponse("created");
    }
}
```

The `channel` tag has a small, controlled set of values. Do not use `orderId`, `customerId`, email, or full URLs as tags. Each tag combination creates a separate time series; rapidly growing cardinality increases memory usage, backend load, and query cost.

To export Micrometer metrics, you can use a backend-specific registry or a separately configured OTLP registry. If the goal is unifying metrics with the OpenTelemetry SDK, verify that the bridge/registry in use actually forwards Micrometer measurements to the intended SDK and exporter rather than creating an independent OTLP sending path.

### 4.2. Using Observation for business operations

Observation fits when an operation needs to produce both a span and a metric following Spring/Micrometer conventions. An observation can be created directly with `ObservationRegistry`:

```java
@Service
class InventoryService {
    private final ObservationRegistry observationRegistry;

    InventoryService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    Reservation reserve(String sku, int quantity) {
        return Observation.createNotStarted("inventory.reserve", observationRegistry)
            .lowCardinalityKeyValue("operation", "reserve")
            .observe(() -> doReserve(sku, quantity));
    }

    private Reservation doReserve(String sku, int quantity) {
        // Check inventory and create reservation.
        return new Reservation(sku, quantity);
    }
}
```

The observation starts and stops around the `observe` lambda, even if the operation throws an exception. Handlers registered with `ObservationRegistry` decide whether the observation becomes a metric, a span, or other data. To get OpenTelemetry traces, configure the corresponding tracing bridge in your Spring Boot stack and verify spans are produced in the backend.

`lowCardinalityKeyValue` is intended for dimensions with a finite number of values. Fields like SKU, user ID, or order ID typically have high cardinality; if needed for investigation, consider span/log attributes under appropriate data protection policies instead of adding them to metric tags.

### 4.3. Using the `@Observed` annotation

Micrometer provides the `@Observed` annotation to mark a method for observation. In an appropriate Spring configuration, register `ObservedAspect` so the annotation is applied via Spring AOP:

```java
@Configuration
class ObservationConfiguration {
    @Bean
    ObservedAspect observedAspect(ObservationRegistry registry) {
        return new ObservedAspect(registry);
    }
}

@Service
class PaymentObservationService {
    @Observed(name = "business.payment.authorize", contextualName = "authorize-payment")
    public PaymentResult authorize(PaymentCommand command) {
        return paymentGateway.authorize(command);
    }
}
```

The annotation only takes effect when the aspect/AOP and observation handlers are configured. With Spring AOP, internal calls within the same object (self-invocation) usually bypass the proxy and may not trigger the aspect. Check the actual call site when verifying behavior.

Do not annotate every method with `@Observed`. Select meaningful business boundaries; otherwise traces become cluttered with small spans, harder to read, and more expensive.

## 5. Adding business spans with the OpenTelemetry API

Automatic instrumentation knows technical details but does not understand business decisions. For example, JDBC knows a SQL query ran, but not whether it supports reserving stock or checking a credit limit. A manual span can express what is missing.

When the starter provides an `OpenTelemetry` bean in the Spring context, it can be injected to obtain a shared `Tracer`:

```java
@Service
class PaymentService {
    private final Tracer tracer;
    private final PaymentGateway paymentGateway;

    PaymentService(OpenTelemetry openTelemetry, PaymentGateway paymentGateway) {
        this.tracer = openTelemetry.getTracer("com.example.payment");
        this.paymentGateway = paymentGateway;
    }

    PaymentResult authorize(PaymentCommand command) {
        Span span = tracer.spanBuilder("payment.authorize").startSpan();
        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("payment.method", command.method());
            return paymentGateway.authorize(command);
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            span.end();
        }
    }
}
```

This snippet assumes the starter version in use provides an `OpenTelemetry` bean; if the application uses another initialization mechanism, inject the instance managing the SDK instead of creating a second provider. `makeCurrent()` places the span into the current context so inner instrumentations can create child spans. `Scope` must be closed and the span must be ended in `finally`.

Only include necessary attributes on spans. Do not record card numbers, payment security codes, access tokens, passwords, or payloads containing personal data. If a business entity needs to be referenced, use a controlled reference code and comply with the system's retention policy.

## 6. Logs correlated with traces

In Spring Boot applications, logging typically goes through SLF4J with Logback or Log4j. To correlate logs with traces, the system must integrate OpenTelemetry context with the logging framework or configure log correlation accordingly. When a log is created while a span is active, the record can carry `trace_id` and `span_id`.

There are two common collection models:

1. The application writes logs via the logging framework to stdout/stderr; the Collector or an agent collects logs from the runtime environment and forwards them to the backend.
2. The application uses a compatible bridge/appender to send log records directly into the OpenTelemetry Logs SDK and exports them over OTLP.

Choose the model matching the deployment platform. If the Collector already collects stdout while the application also exports the same logs through the SDK, the backend may receive duplicate records. Check the log pipeline before enabling multiple appenders or receivers.

Logs should include timestamp, severity, logger, message, and required attributes. Do not treat `trace_id` as a substitute for the message; correlation locates the trace, while the message explains the event. Filter secrets and sensitive data before data leaves the process.

## 7. Context propagation across execution boundaries

OpenTelemetry Context holds the active span and values attached to processing. For HTTP, W3C Trace Context typically transmits information via the `traceparent` header; Baggage carries permitted additional key-value pairs.

In Spring MVC, context usually follows the request thread. In WebFlux and Reactor, thread switching is normal; context must be passed through the corresponding context propagation mechanism. With `@Async`, executors, `CompletableFuture`, schedulers, or custom thread pools, verify whether instrumentation or context wrappers propagate context.

For messaging, producers inject context into message headers and consumers extract it before processing. When a consumer processes a batch of multiple messages, a simple parent-child model may not fully express the relationship; span links may be needed to link multiple source traces.

Do not put secrets or personally identifiable information into Baggage because it can propagate across multiple services and external systems. Only allow defined and controlled keys.

## 8. Verifying instrumentation in the application

After configuring the starter, do not rely solely on the application starting successfully. Send test requests and inspect results in the Collector/backend.

| Check | Expected result | Signs to investigate |
|---|---|---|
| HTTP server span | Span exists for incoming request with normalized route | Missing span: missing instrumentation or exporter not active |
| HTTP client span | Child span exists for outbound call and `traceparent` is injected | Broken trace: propagation or client integration inactive |
| Database span | Span exists for queries through supported driver | Missing span: driver or access method not instrumented |
| Business span/Observation | Span or observation exists for marked business step | Not appearing: check beans, aspects, proxies, and handlers |
| Metrics | Counters/timers exist with bounded dimensions | Time series growing rapidly: check tag cardinality |
| Log correlation | Logs have trace/span IDs when emitted inside a span | Missing IDs: check MDC/context bridge or log collection path |
| Shutdown | Buffered batches are flushed within wait timeout | Losing tail data at exit: check shutdown lifecycle |

A simple verification scenario:

1. Send an order creation request to `order-api`.
2. Confirm the trace contains the server span, business spans, and corresponding client/database spans.
3. Verify the trace ID is preserved when the request calls another service.
4. Verify the processing duration metric increments and tags only contain controlled values.
5. Trigger a test error to confirm the span carries error status and logs can correlate with the trace.
6. Gracefully stop the application and verify remaining batches are flushed.

## 9. Common integration errors

**Two server spans for the same request.** Possible causes are the Java agent and starter both instrumenting Spring Web, or a filter manually creating a span overlapping automatic instrumentation. Identify the source of each span and disable the duplicate integration.

**No spans from a library.** The library/driver may be unsupported, incompatible in version, excluded from the classpath, or have instrumentation disabled. Check the integration list for the exact starter version and test a simple request.

**Traces break during asynchronous execution.** Context is not propagated across executors, Reactor, or message headers. Inspect thread-hop points and integration context propagation settings.

**Duplicate metrics.** The same measurement may be exported by both a Micrometer registry and the OpenTelemetry SDK, or multiple registries/handlers may be registered. Determine how many export paths each instrument uses.

**Backend receives too many time series.** Usually caused by high-cardinality tags such as user ID, order ID, or dynamic URLs. Replace with finite value groups and move investigative details to controlled spans/logs.

**Logs lack trace IDs.** The logging framework is not wired to current context, logs are emitted on a thread without context, or logs are collected from stdout without correlation. Check MDC/context integration and when the log is emitted.

## 10. Production rollout workflow

When adopting OpenTelemetry in a Java/Spring Boot service, proceed in order:

1. Choose one SDK management mechanism: Spring Boot starter, Java agent, or manual configuration.
2. Lock compatible versions across Java, Spring Boot, the starter, and instrumentation dependencies.
3. Declare Resource and OTLP endpoint per deployment environment.
4. Enable instrumentation for libraries actually in use; avoid overlapping integrations.
5. Connect Micrometer Observation/Tracing if the application uses Spring's observation API.
6. Add business spans at important boundaries using meaningful names and attributes.
7. Control metric cardinality, sampling, log payloads, and Baggage.
8. Verify traces, metrics, logs, and propagation end-to-end through the Collector.
9. Check exporter errors, CPU/memory load, shutdown behavior, and data flushing before broad rollout.

When integrated properly, library instrumentation provides technical context across the request; Micrometer and OpenTelemetry APIs add business measurements and spans. Consistent Resources identify services, propagation connects processes, and the Collector receives and routes data to backends for diagnosis.

## 11. Key takeaways

- The Spring Boot starter helps configure SDK and instrumentation within the application lifecycle; instrumentation coverage depends on versions and classpath libraries.
- The Java agent, starter, and manual instrumentation must be coordinated to avoid duplicate spans and multiple SDKs in the same process.
- Spring MVC/WebFlux, HTTP clients, JDBC, and messaging can emit telemetry automatically when matching integrations are supported.
- Micrometer Observation describes operations; registries and tracing bridges decide where metrics and traces are routed.
- Use `Timer`, `Counter`, or `Observation` for business measurements; keep metric tags low-cardinality.
- Use the OpenTelemetry API to add spans at business boundaries that library instrumentation cannot understand.
- Context must be propagated across Reactor, executors, HTTP, and message headers so traces do not break.
- Verify log correlation, exporters, sampling, and shutdown with an end-to-end request before release.

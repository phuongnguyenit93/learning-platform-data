# Adding Business Spans via API When the Agent Manages the SDK

The OpenTelemetry Java agent can automatically instrument technical boundaries such as HTTP servers/clients, JDBC, messaging, and several common frameworks. However, the agent cannot automatically understand application-specific business steps, such as order validation, discount calculation, or credit limit decisions. The application can add these spans using the OpenTelemetry Tracing API while letting the agent continue to own the SDK, exporter, and telemetry lifecycle.

In module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, this approach enables traces to show both technical execution paths and business steps within Java/Spring Boot applications. This lesson covers required dependencies, retrieving the `OpenTelemetry` instance installed by the agent, integrating with Spring, creating business spans with proper parent/context, handling exceptions and async tasks, while avoiding initializing a second SDK or creating spans that duplicate auto-instrumentation.

## 1. Division of Responsibilities Between Java Agent and Application Code

When running with the OpenTelemetry Java agent, the agent is attached to the JVM using `-javaagent` before the application starts. The agent configures the SDK, Resource, sampler, propagators, processors, and exporters according to supported properties. It also instruments libraries for which the agent has matching integrations.

Application code can use the OpenTelemetry API to add business spans. The API creates spans through a `Tracer`; the agent-managed SDK receives spans, applies the sampler, and passes spans through processors/exporters.

```mermaid
flowchart TD
    A[JVM starts with -javaagent] --> B[OpenTelemetry Java agent]
    B --> C[Configure SDK, Resource, sampler, exporters]
    B --> D[Automatic instrumentation]
    C --> E[Global OpenTelemetry instance]
    E --> F[Application uses Tracing API]
    D --> G[HTTP / JDBC / messaging spans]
    F --> H[Business spans]
    G --> I[Same SDK pipeline]
    H --> I
    I --> J[OTLP exporter]
    J --> K[OpenTelemetry Collector]
```

Responsibilities should be clearly separated:

| Component | Responsibility |
|---|---|
| Java agent | Install and configure SDK, auto-instrument supported libraries |
| OpenTelemetry API in app | Create business spans, add attributes/events, and record errors |
| Agent-managed SDK | Sampling, ContextStorage, SpanProcessor, and configured Metric/Log pipelines |
| Agent-managed exporter | Send telemetry to Collector or backend as configured |

The application does not need to create its own `SdkTracerProvider`, `SdkMeterProvider`, exporter, or processor just to add business spans. Creating a second SDK can route data through a different pipeline, use a different Resource/sampler, or create two competing global instances.

## 2. Dependency: Using the OpenTelemetry API

To compile span-creation code, the application needs `opentelemetry-api`. The API version should be managed consistently with the deployed OpenTelemetry Java agent version.

Maven dependency example when using a BOM:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
</dependency>
```

With Gradle:

```kotlin
dependencies {
    implementation("io.opentelemetry:opentelemetry-api")
}
```

In the agent-owns-SDK model, the application typically needs only the API for manual instrumentation. Do not add `opentelemetry-sdk`, OTLP exporters, or construct an `SdkTracerProvider` just to create business spans. The agent already carries the necessary implementation and pipeline.

If using annotation instrumentation such as `@WithSpan`, add the compatible annotations artifact and confirm the agent has enabled the corresponding instrumentation. Annotations are an alternative for some methods; do not wrap the same method with both `@WithSpan` and a manual span if both represent the same operation.

## 3. Obtaining the OpenTelemetry Instance Provided by the Agent

The Java agent registers an `OpenTelemetry` instance into the API's global registry. Application code can retrieve that instance using `GlobalOpenTelemetry.get()`:

```java
OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();
Tracer tracer = openTelemetry.getTracer(
    "com.example.checkout",
    "2.8.0"
);
```

`GlobalOpenTelemetry.get()` returns the instance installed in the JVM. When the Java agent initializes properly, that instance connects to the agent-managed SDK and pipeline. Do not call `GlobalOpenTelemetry.set(...)` to replace the agent's instance.

The name `com.example.checkout` is the instrumentation scope name; `2.8.0` in the example is the version of the instrumentation module. It is distinct from `service.version` in the Resource, which describes the deployed service version.

### 3.1. Providing OpenTelemetry to Spring via Dependency Injection

You can register a facade bean referencing the global instance so services receive it via constructor injection:

```java
@Configuration
class OpenTelemetryApiConfiguration {
    @Bean
    OpenTelemetry openTelemetry() {
        return GlobalOpenTelemetry.get();
    }
}
```

Then inject `OpenTelemetry` into a service:

```java
@Service
class CheckoutService {
    private final Tracer tracer;

    CheckoutService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.checkout");
    }
}
```

This bean only provides an API facade; it does not create an SDK or exporter. Because the Java agent loads before the application's `main()` runs, the global instance is installed during agent initialization. If the application runs without an agent and without another registered SDK, the API operates in no-op mode and does not export spans.

### 3.2. Do Not Create a Second Global Instance

Avoid the following in the application when the agent already owns the SDK:

- Creating `OpenTelemetrySdk.builder()` and registering a separate provider for the same application.
- Calling `GlobalOpenTelemetry.set(...)` to replace the instance installed by the agent.
- Manually creating exporters and processors for the same signal solely to send business spans.
- Shutting down the global provider or SDK from an application-managed Spring bean.

The agent manages SDK lifecycle alongside the JVM lifecycle. The application creates spans via the API and ends spans; flushing/shutting down the pipeline belongs to the agent's management mechanism.

## 4. Choosing Proper Boundaries for Business Spans

The agent typically creates spans at technical boundaries. For example:

- HTTP server span for incoming controller requests.
- HTTP client span for requests calling other services.
- JDBC span for database queries.
- Messaging producer/consumer span for publishing and processing messages.

The application should add spans at meaningful business boundaries, such as `checkout.validate`, `order.calculate-total`, `inventory.reserve`, or `payment.authorize`.

```mermaid
flowchart TD
    A[HTTP SERVER span from agent] --> B[checkout.validate business span]
    B --> C[order.calculate-total business span]
    C --> D[HTTP CLIENT span from agent]
    D --> E[Inventory service]
    C --> F[JDBC span from agent]
    F --> G[Database]
```

A business span should help answer concrete questions: which step was slow, which step failed, what decision was made, or which dependency was called. Do not create spans for every tiny method or getter/setter; too many spans make traces hard to read and increase telemetry costs.

### 4.1. When Should a Business Span Be Added?

Create a business span when:

- A business step has a duration or outcome worth observing individually.
- Multiple phases inside a single request need to be distinguished.
- An operation invokes several dependencies and grouping the steps into a readable unit helps.
- An important internal task cannot be inferred from libraries by the agent.

Do not create manual spans to repeat HTTP, JDBC, or messaging spans already auto-created by the agent. If you need extra details on an existing technical span, consider adding attributes to the current span when appropriate and supported by the API/integration, rather than creating a second span for the same operation.

## 5. Creating Business Spans with the Tracing API

Obtain a `Tracer` once and reuse it. Create a span with `spanBuilder()`, set an appropriate kind, and start it with `startSpan()`:

```java
Span span = tracer.spanBuilder("checkout.validate")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    validateCheckout(command);
} finally {
    span.end();
}
```

When the method executes inside an agent-created HTTP server span, `SpanBuilder` defaults to using the current Context as the parent. Thus `checkout.validate` becomes a child span of the server span without passing the parent manually.

`startSpan()` creates the span without automatically making it current. `makeCurrent()` opens a Scope so child instrumentations and subsequent spans see the new span. `Scope.close()` restores the previous context; `span.end()` finishes the span and must be called exactly once along every execution path.

### 5.1. Stable Span Names

Span names describe the operation, not an individual invocation. Use `payment.authorize`, not `payment.authorize.order-93842`. Variable values should be considered as attributes if needed and permitted.

```java
Span span = tracer.spanBuilder("payment.authorize")
    .setAttribute("payment.method", command.method())
    .setAttribute("payment.provider", "gateway-a")
    .startSpan();
```

Do not put tokens, payment card data, emails, or payloads into span names/attributes. Prefer semantic conventions for HTTP, databases, and messaging; business spans should use clear namespaces and consistent names.

### 5.2. Span Kind

For internal business steps, `SpanKind.INTERNAL` is usually appropriate. HTTP client/server or producer/consumer spans are typically created by the agent and should retain their kinds per semantic conventions. Do not change all spans to `INTERNAL` or manually create client spans duplicating auto-instrumentation.

## 6. Spring Boot Example: Adding Spans to a Checkout Workflow

The following example creates a business span for checkout submission. HTTP server spans and database/client spans continue to be instrumented by the agent:

```java
@Service
class CheckoutService {
    private final Tracer tracer;
    private final InventoryClient inventoryClient;
    private final OrderRepository orderRepository;

    CheckoutService(
        OpenTelemetry openTelemetry,
        InventoryClient inventoryClient,
        OrderRepository orderRepository
    ) {
        this.tracer = openTelemetry.getTracer("com.example.checkout", "2.8.0");
        this.inventoryClient = inventoryClient;
        this.orderRepository = orderRepository;
    }

    Order submit(CheckoutCommand command) {
        Span span = tracer.spanBuilder("checkout.submit")
            .setSpanKind(SpanKind.INTERNAL)
            .setAttribute("checkout.channel", command.channel())
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            validate(command);
            inventoryClient.reserve(command.items());
            return orderRepository.save(Order.from(command));
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Checkout submission failed");
            throw error;
        } finally {
            span.end();
        }
    }

    private void validate(CheckoutCommand command) {
        // Validate business rules.
    }
}
```

In the trace, `checkout.submit` is a business span. The `inventoryClient` call can automatically produce an HTTP client span; the repository operation can produce a JDBC span. Those technical spans become children of the business span when Context is propagated properly.

If `command.channel()` is free-form data, normalize it to a finite set of values before putting it in an attribute. Do not add order IDs or customer IDs as metric attributes; if IDs are needed for trace investigation, evaluate data policy and retention first.

## 7. Handling Exceptions and Status

`recordException()` records an exception event; it does not automatically set the span status to `ERROR`. When the operation represented by the span fails, record both the exception and the status:

```java
try (Scope scope = span.makeCurrent()) {
    performBusinessOperation();
} catch (PaymentException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Payment operation failed");
    throw error;
} finally {
    span.end();
}
```

Evaluate status based on the final outcome of the operation. If a sub-step throws an exception that is successfully recovered from, you can record an event for investigation without necessarily marking the overall span as `ERROR`. For failures without an exception, set `ERROR` and record a safe explanatory event/attribute.

Do not record the same exception multiple times on the same span if the agent or library instrumentation already recorded it. For example, HTTP client instrumentation may record the error on the client span; the parent business span may only need the status reflecting the business operation.

## 8. Propagating Context Across Asynchronous Tasks

When a business operation switches to an executor or `CompletableFuture`, the current Context does not automatically follow across every thread. Capture the Context containing the business span and make it current inside the task:

```java
Span span = tracer.spanBuilder("report.generate")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

Context spanContext = span.storeInContext(Context.current());

CompletableFuture<Report> future;
try {
    future = CompletableFuture.supplyAsync(() -> {
        try (Scope scope = spanContext.makeCurrent()) {
            return reportService.generate();
        }
    }, executor);
} catch (RuntimeException submitError) {
    span.recordException(submitError);
    span.setStatus(StatusCode.ERROR, "Report task submission failed");
    span.end();
    throw submitError;
}

return future.whenComplete((report, error) -> {
    if (error != null) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "Report generation failed");
    }
    span.end();
});
```

The span is ended when the future completes, rather than immediately after submission. If using `Context.wrap(...)` or Spring's `TaskDecorator`, ensure the wrapper covers the exact executor actually running the task. With cancellation, a `CompletableFuture` can transition to canceled state before running code fully stops; choose the `span.end()` timing based on the semantics of the measured operation and avoid ending the span while actual work is still running.

With Reactor/WebFlux, use instrumentation or a Context bridge compatible with Reactor Context. Do not assume ThreadLocal automatically follows reactive pipelines when schedulers switch threads.

## 9. Combining with Annotation Instrumentation

Some applications use OpenTelemetry instrumentation annotations such as `@WithSpan` to create spans for methods. This can simplify clear operations, provided the agent has enabled annotation instrumentation and the annotations artifact is compatible.

Illustrative example:

```java
@WithSpan("pricing.calculate")
public Price calculate(@SpanAttribute("pricing.currency") String currency) {
    return pricingEngine.calculate(currency);
}
```

Annotations suit cases where a method is a meaningful operation and metadata to attach can be declared cleanly. Manual spans fit cases requiring lifecycle control, adding events, links, status handling, or complex async handling.

Do not use both `@WithSpan` and `tracer.spanBuilder(...)` simultaneously to create two spans for the same operation just because both are convenient. If a method already gets a span via an annotation, any manual span inside should represent a distinct child business step.

## 10. Sampling and Exporters Remain Agent-Managed

Business spans created via the API enter the SDK configured by the agent. They are subject to the active sampler. If the head sampler drops a trace, business spans will not be recorded/exported even though code called `startSpan()`.

Do not assume adding a business span bypasses sampling policy. If using tail sampling at the Collector to select traces by error or latency, the SDK must export the necessary spans to the Collector; the agent must be configured to align with that sampling strategy.

Configuration properties such as service name, OTLP endpoint, protocol, and sampler are typically set via environment variables or system properties supported by the Java agent. For example:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
```

Property names and support depend on the agent version. The application only adds spans via the API; do not configure a separate exporter inside service beans.

## 11. Avoiding Duplicate Spans with the Agent

The agent can create spans for frameworks and libraries. Before adding manual spans, inspect existing traces to see which boundaries are already instrumented.

| Situation | How to Handle |
|---|---|
| HTTP server span already created by agent | Add child business spans in controller/service if needed |
| HTTP client span already created by agent | Do not create a manual client span around the same request; add an operation-level business span if meaningful |
| JDBC span already created by agent | Do not wrap the same query in a second database span |
| Messaging producer/consumer span already created by agent | Use separate business spans for domain processing; do not repeat messaging spans |
| Method already uses `@WithSpan` | Do not add another manual span for the same operation |
| A method only calls a tiny helper | Do not create spans for each helper unless diagnostically valuable |

Duplicate spans typically have the same duration and operation, deepening the trace without adding new insight. If extra context is needed on the current span, add an attribute or event to that span where appropriate instead of creating unnecessary nested spans.

## 12. Security and Data Quality

Business spans can hold business data. Only add attributes truly needed for investigation while adhering to data policies:

- Do not put tokens, passwords, card numbers, or sensitive payloads into spans.
- Do not use user IDs or order IDs as span names.
- Keep span names stable so the backend can group the same operation.
- Use semantic conventions for standard attributes.
- Avoid high-cardinality attributes without a clear reason.
- Record status and exceptions matching the final outcome of the operation.
- End spans and close Scopes across all execution paths.

The Resource configured by the agent should be shared across traces, metrics, and logs. Business spans do not create a new Resource; they inherit the Resource of the managing SDK.

## 13. Verification When Running the Application

A practical verification process:

1. Confirm the JVM launches with the expected Java agent JAR and agent version.
2. Confirm `OTEL_SERVICE_NAME`, endpoint, protocol, and sampler are picked up by the agent.
3. Send a request to the service and locate the server span created by the agent.
4. Check that business spans appear under the server span with the proper parent.
5. Check that HTTP client/JDBC/messaging spans are still created by the agent as children of the appropriate business span.
6. Trigger an error request to verify exception events and status are recorded accurately.
7. Test an async task to verify trace ID and parent context propagate across the executor.
8. Verify there are no duplicate spans or two sets of Resources/providers.
9. Confirm the Collector/backend receives spans according to the sampling policy.

## 14. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Business span does not appear | Agent did not install global instance, API is in no-op mode, or sampler dropped trace | Check agent startup, API version, and sampling |
| Business span is a root span | Current Context does not contain server/parent span | Check HTTP instrumentation and `makeCurrent()` |
| Span is not sent to Collector | Wrong agent exporter/endpoint/protocol or trace sampled out | Check agent config and exporter logs |
| Two spans for the same HTTP/DB operation | Agent and manual code both instrument it | Remove duplicate manual span; keep business span at appropriate level |
| Business span Resource differs from automatic traces | Application created a second SDK/provider | Use agent's global instance; remove separate SDK |
| Async span disconnects | Context not captured/restored across executor | Use Context wrapper or compatible integration |
| Span ends too early | `end()` called right after submitting async task | End when operation actually completes |
| Duplicate exception events | Multiple layers record the same throwable | Choose the right span responsible for recording |

## 15. Implementation Workflow in Spring Boot

1. Install the OpenTelemetry Java agent at JVM startup and configure the agent as SDK owner.
2. Add a compatible `opentelemetry-api` version; do not add a separate SDK/exporter for the same pipeline.
3. Retrieve the instance via `GlobalOpenTelemetry.get()` and expose it to Spring via a bean if dependency injection is needed.
4. Create a `Tracer` once with a stable instrumentation scope name/version.
5. Select business operations with diagnostic value and create spans with stable names.
6. Use the current Context as parent; call `makeCurrent()` when child instrumentations need to see the new span.
7. Record attributes/events/status and exceptions appropriately; always close Scopes and end spans.
8. Capture/restore Context and keep spans open across the proper lifecycle for async tasks.
9. Avoid creating spans duplicating HTTP/JDBC/messaging instrumentation or `@WithSpan`.
10. Verify actual traces, Resource, sampling, and OTLP export at the Collector/backend.

## 16. Key Takeaways

- The Java agent owns the SDK, Resource, sampler, processors, and exporters; the application uses the API to add business spans.
- Use `opentelemetry-api` and `GlobalOpenTelemetry.get()` to obtain the instance installed by the agent.
- Do not create a second `SdkTracerProvider`, exporter, or global instance when the agent already manages the pipeline.
- Business spans should describe business boundaries that automatic instrumentation cannot understand.
- The current parent context allows business spans to become children of agent-created HTTP/server spans.
- `startSpan()` does not automatically make a span current; use `makeCurrent()` and close the Scope.
- Record exceptions/status based on the final operation result and call `end()` exactly once.
- Capture Context and keep spans open until async operations actually finish.
- Avoid repeating spans already created by the agent or `@WithSpan` for the same operation.
- Sampling and exporting remain governed by the agent's configuration; business spans do not have a separate pipeline.

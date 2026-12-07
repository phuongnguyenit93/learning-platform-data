# Business Spans with an Application-Provided Tracer

The OpenTelemetry Java Agent or Spring Boot integration can automatically create spans for HTTP server, HTTP client, JDBC, and messaging. Those spans show which technical components a request passes through. However, they do not always represent the business steps that engineering teams need to observe, such as order validation, promotion calculation, inventory reservation, or payment authorization.

An application can create **business spans** using an OpenTelemetry `Tracer` provided via dependency injection. `Tracer` is the API used to create spans; the application registers a `Tracer` bean from the configured `OpenTelemetry` instance and injects that bean into services that need instrumentation. This keeps business logic independent of exporter and Collector details while producing spans whose names, attributes, and boundaries accurately reflect domain operations.

This lesson covers providing a `Tracer` in Spring Boot, using `Tracer` in services, creating parent-child relationships, recording attributes/events/status, managing `Scope` and `Context`, and testing business spans.

## 1. When Are Business Spans Needed?

Automatic instrumentation typically observes library or framework boundaries. For example:

~~~text
HTTP server span
   |
   +-- Spring MVC / controller
          |
          +-- JDBC client span
          |
          +-- HTTP client span
~~~

These technical spans help pinpoint slow requests in a database or external dependency. Yet a business workflow may consist of multiple steps inside the same service:

~~~text
HTTP server span
   |
   +-- checkout.place-order
          |
          +-- checkout.validate
          |
          +-- inventory.reserve
          |
          +-- payment.authorize
          |
          +-- checkout.persist
~~~

Business spans add context for steps that carry domain meaning. When inspecting a trace, operators can see which step failed or consumed time instead of seeing only one coarse span around the controller.

### 1.1. Choosing span boundaries by work unit

A business span should represent an operation with:

- A stable name describing the action.
- An identifiable start and completion time.
- A set of attributes useful for diagnosis.
- An outcome that can succeed, fail, or complete with a business state.
- A bounded duration short enough to keep traces readable.

Examples of suitable names: `checkout.validate`, `inventory.reserve`, `payment.authorize`.

Do not name spans with dynamic values such as `checkout.order.839201` or URLs containing IDs. High-cardinality span names make querying and aggregation harder. An order ID, if genuinely required for investigation, should be considered as an attribute under a dedicated data policy; do not place personal data or secrets into spans.

### 1.2. Do not replace automatic instrumentation

If the Java Agent already creates spans for JDBC calls, there is no need to create another business span named `jdbc.query` just to repeat the same operation. Instead, wrap a domain action such as `checkout.calculate-total` or `inventory.reserve`.

A good trace combines both perspectives:

- Business spans show which business step the application is executing.
- Automatic spans show which library or dependency is being invoked inside that step.

Parent and child spans complement each other when each has a distinct boundary and meaning.

## 2. Providing Tracer via Spring Dependency Injection

`Tracer` belongs to the OpenTelemetry API. It does not send telemetry itself and does not manage exporters directly. `Tracer` is obtained from the `OpenTelemetry` instance configured by the application's SDK or integration.

In Spring Boot, you can register a `Tracer` bean from the existing `OpenTelemetry` bean:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TelemetryConfiguration {

    @Bean
    public Tracer checkoutTracer(OpenTelemetry openTelemetry) {
        return openTelemetry.getTracer(
            "com.example.checkout",
            "1.0.0"
        );
    }
}
~~~

The name `com.example.checkout` is the instrumentation scope of the checkout module; `1.0.0` is the instrumentation version. Choose a stable scope name; do not create a new scope per request or per order.

The `OpenTelemetry` bean must be supplied by the SDK configuration or Spring integration in use. Some starters auto-configure and expose this bean; in other setups, the application registers the bean from its configured SDK. How the bean is supplied depends on the specific version and integration.

### 2.1. Only one SDK pipeline owned by the application

If the application already uses the Spring Boot starter or Java Agent to manage the OpenTelemetry SDK, obtain `Tracer` from that corresponding `OpenTelemetry` instance. Do not create an additional `SdkTracerProvider` or `OpenTelemetrySdk` solely to inject into a service.

Two independent providers can produce two telemetry pipelines, two Resources, or two exporters. As a result, business spans may travel to a different backend than automatic HTTP spans, or fail to appear in the expected trace.

If the application manages the SDK itself, configure the provider, Resource, and exporter in one central place, create a single `OpenTelemetry` bean from that provider, and expose `Tracer` beans to the modules that need them.

### 2.2. Inject Tracer via constructor

Services receive `Tracer` through constructor injection:

~~~java
import io.opentelemetry.api.trace.Tracer;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    private final Tracer tracer;

    public CheckoutService(Tracer checkoutTracer) {
        this.tracer = checkoutTracer;
    }
}
~~~

Constructor injection makes dependencies explicit and easy to replace in tests. The service does not need to know whether `Tracer` comes from the Java Agent, Spring Boot starter, or an application-configured SDK.

Avoid scattering `GlobalOpenTelemetry.getTracer()` calls across services when the application already has dependency injection. Using a `Tracer` bean keeps instrumentation scopes consistent and clarifies component dependencies.

## 3. Creating Business Spans in Services

A business span starts with `tracer.spanBuilder(...)`, followed by `startSpan()`. So that child spans and logs within the processing block receive the right parent, make the span current with `makeCurrent()` inside a `Scope`.

Example:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    private final Tracer tracer;
    private final OrderRepository orderRepository;

    public CheckoutService(
        Tracer checkoutTracer,
        OrderRepository orderRepository
    ) {
        this.tracer = checkoutTracer;
        this.orderRepository = orderRepository;
    }

    public Order placeOrder(String channel, int itemCount) {
        Span span = tracer.spanBuilder("checkout.place-order")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("checkout.channel", channel);
            span.setAttribute("checkout.item_count", itemCount);

            validateOrder();
            Order order = orderRepository.save(createOrder());

            span.setAttribute("checkout.result", "success");
            return order;
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(
                StatusCode.ERROR,
                "Order placement failed"
            );
            throw error;
        } finally {
            span.end();
        }
    }
}
~~~

This is a structural example; `Order`, `OrderRepository`, `validateOrder()`, and `createOrder()` represent the application's domain code.

Key steps:

1. Build the span with a stable business name.
2. Select `SpanKind.INTERNAL` for operations internal to the service.
3. Make the span current within a `Scope`.
4. Record necessary attributes and events.
5. Record exceptions and status on error.
6. End the span in `finally` so every execution path closes the span.

### 3.1. SpanKind for business operations

`SpanKind.INTERNAL` is typically appropriate for internal service work such as data validation, pricing calculation, or policy enforcement. `SpanKind.SERVER` is for operations receiving external requests; `CLIENT` is for outbound calls to dependencies; `PRODUCER` and `CONSUMER` are for messaging flows per their semantics.

Do not assign `SERVER` to every business span. When HTTP instrumentation has already created the server span, internal business operations are typically `INTERNAL` child spans of that server span.

### 3.2. Why must makeCurrent() be called?

`startSpan()` creates a span but does not automatically make it current. `makeCurrent()` opens a `Scope` to attach the span to the current `Context` on the executing thread.

While the `Scope` is open:

- `Span.current()` returns the newly created business span.
- Newly created spans automatically pick up the current span as their parent by default.
- Logging integrations can read `Context` to attach trace ID and span ID to logs.
- APIs relying on the current `Context` receive the right trace context.

When the `Scope` closes, the previous `Context` is restored. A `Scope` must be closed in the same execution block and thread that opened it. Use try-with-resources to avoid forgetting to close the `Scope`.

### 3.3. Always end the span

Every span created by the application must be ended exactly once. Forgetting `span.end()` can prevent the span from completing and appearing as expected in the pipeline.

Place `span.end()` in `finally` to handle both success and exceptions. Do not end the span immediately after registering an asynchronous callback if work is still running; in that case, ownership of the span must be retained until the terminal callback or stage.

## 4. Creating Child Spans for Individual Business Steps

When a parent business span is current, a downstream service can create its own span using the same `Tracer` or a `Tracer` from another instrumentation scope. The new span inherits the current `Context` as its parent by default.

Example inventory reservation service:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {
    private final Tracer tracer;
    private final InventoryRepository inventoryRepository;

    public InventoryService(
        Tracer checkoutTracer,
        InventoryRepository inventoryRepository
    ) {
        this.tracer = checkoutTracer;
        this.inventoryRepository = inventoryRepository;
    }

    public Reservation reserve(String sku, int quantity) {
        Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("inventory.quantity", quantity);

            Reservation reservation =
                inventoryRepository.reserve(sku, quantity);

            span.setAttribute("inventory.result", "reserved");
            return reservation;
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Inventory reservation failed");
            throw error;
        } finally {
            span.end();
        }
    }
}
~~~

When `CheckoutService` invokes `InventoryService.reserve()` inside the `Scope` of `checkout.place-order`, the trace reflects the relationship:

~~~text
checkout.place-order
   |
   +-- inventory.reserve
~~~

If `inventory.reserve` calls JDBC, JDBC instrumentation can create a client span beneath it. Thus, the trace displays both the business step and technical dependencies.

### 4.1. Do not pass Tracer through every method

`Tracer` is a dependency of the component creating spans, not request data. Inject `Tracer` into the service or component that needs to create spans. Do not add a `Tracer` parameter to every business method or pass `Tracer` across layers just to forward it.

Trace context is managed separately through OpenTelemetry `Context`. The current span is inherited via `Scope` when methods run synchronously in the same execution context.

### 4.2. Default parent and setParent()

By default, `SpanBuilder` uses the current `Context` to determine the parent. Thus, if a parent business span has been made current, child spans created inside that scope connect to the trace automatically.

Only use `setParent(...)` when you intentionally need to specify a `Context` different from the current one—for instance, creating a span from an extracted context or a context captured for a callback. Do not set parents arbitrarily, as it can fragment traces or distort parent-child relationships.

## 5. Recording Useful Business Attributes

Attributes add data for filtering and analyzing spans. Choose attributes that help answer operational questions:

- Which channel did the operation belong to?
- What kind of outcome occurred?
- How many items were processed?
- Which business branch did the workflow take?
- Which policy version or processing method was applied?

Example:

~~~java
span.setAttribute("checkout.channel", "mobile");
span.setAttribute("checkout.item_count", 3);
span.setAttribute("checkout.result", "accepted");
~~~

### 5.1. Use namespaced attribute names

Name attributes by domain to avoid colliding with semantic conventions or attributes from other instrumentations. When OpenTelemetry already defines a matching semantic convention, prefer the standard name.

For example, `http.request.method`, `http.route`, and `server.address` belong to HTTP context; attributes like `checkout.channel` or `inventory.quantity` can serve as domain-specific attributes.

### 5.2. Control cardinality and sensitive data

Do not put all domain data into spans. Avoid recording:

- Access tokens, passwords, cookies, or authorization headers.
- Emails, phone numbers, addresses, or unnecessary personal data.
- Request/response bodies that may contain secrets.
- Dynamic IDs without an approved investigative need.
- Unbounded values that make querying difficult or raise storage costs.

High-cardinality attributes are not identical to metric labels, yet they still increase trace size and can hurt query performance. When referencing an entity is necessary, consider using an internal ID approved by data policy and restrict access to traces.

### 5.3. Set attributes before startSpan when samplers need them

Samplers make their decision when the span starts. If an attribute must participate in head sampling, set it on `SpanBuilder` before `startSpan()`:

~~~java
Span span = tracer.spanBuilder("checkout.place-order")
    .setAttribute("checkout.channel", channel)
    .startSpan();
~~~

Attributes added after the span starts remain helpful for querying and diagnosis, but they cannot alter a sampling decision already made.

## 6. Recording Events, Status, and Exceptions

Attributes describe characteristics of a span; events mark something happening at a point in time during the span's lifecycle.

Example:

~~~java
span.addEvent("checkout.validation.started");
span.addEvent("checkout.discount.applied");
span.addEvent("checkout.payment.confirmed");
~~~

Do not create an event for every loop iteration or every item when quantities are large. Pick significant milestones that help explain workflow state.

### 6.1. Setting status when an operation fails

OpenTelemetry span status has three main states:

- `UNSET`: default state, no explicit conclusion recorded.
- `OK`: operation confirmed successful.
- `ERROR`: operation encountered an error.

Normally, you do not need to set `OK` on every successful span; leave `UNSET` unless there is a business reason to mark it explicitly. When a genuine error occurs, set `ERROR` with a brief description containing no sensitive data.

~~~java
try {
    performPayment();
} catch (PaymentException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Payment authorization failed");
    throw error;
}
~~~

`recordException()` records the exception as an event with associated attributes. `setStatus(ERROR, ...)` indicates the span's outcome. The two calls serve different purposes and are commonly used together when an exception causes an operation to fail.

### 6.2. Distinguish technical errors from expected business outcomes

Not every unsuccessful result is a system error. For example, an order rejected for failing eligibility rules may be a valid business outcome. Depending on operation semantics, you can record `checkout.result=rejected` and an event describing the decision without setting span status `ERROR`.

Conversely, a database timeout or payment service connection failure is typically a technical error that warrants recording the exception and setting status `ERROR`. Choose status based on span semantics, not purely on whether a response is 2xx.

## 7. Combining Business Spans with Log Correlation

When a business span is made current, logging integrations can attach the current Trace ID and Span ID to logs. Thus, logs inside the `inventory.reserve` step can be looked up directly from the corresponding span.

~~~java
try (Scope scope = span.makeCurrent()) {
    logger.info("Reserving inventory for checkout");
    inventoryService.reserve(sku, quantity);
}
~~~

If the logging integration supports MDC or OpenTelemetry Logs, logs can carry trace context fields. There is no need to manually concatenate Trace IDs into every message when automatic correlation is configured.

Logs emitted outside the `Scope` may lack the business operation's Span ID. Therefore, keep the `Scope` open strictly across the synchronous execution represented by the span.

## 8. Context Propagation for Asynchronous Work

In synchronous flows, `Scope` keeps the span current across the block. With executors or callbacks running on different threads, the calling thread's `Context` does not automatically appear on the worker thread in every case.

If Spring/Java Agent integration already supports context propagation for the executor or framework in use, prefer that mechanism. Otherwise, capture `Context` at task submission and wrap the `Runnable`:

~~~java
import io.opentelemetry.context.Context;

public void scheduleInventoryCheck(Executor executor) {
    Context capturedContext = Context.current();

    executor.execute(capturedContext.wrap(() -> {
        Span span = tracer.spanBuilder("inventory.async-check")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            inventoryService.checkAvailability();
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Async inventory check failed");
            throw error;
        } finally {
            span.end();
        }
    }));
}
~~~

The captured `Context` carries the current parent span to the worker. When the worker creates a new span, that span becomes a child of the original business span. `Context.wrap()` restores the previous `Context` after the `Runnable` finishes.

Do not hold the calling thread's `Scope` open while waiting for the task. A `Scope` only covers execution on the thread that opened it; the callback or worker opens its own `Scope` from the propagated `Context`.

### 8.1. Asynchronous spans must end at the terminal callback

If a business operation returns a `Future` or registers a callback, do not end the span immediately after invoking the async API. The span must cover the actual work it represents and end when the terminal stage/callback completes, fails, times out, or is canceled per the task's contract.

Every terminal path must record the appropriate status and call `span.end()` exactly once. If timeout and callback can occur concurrently, coordinate them to avoid ending or writing status on an already-closed span.

## 9. Creating Spans in Spring MVC, WebFlux, and Message Consumers

### 9.1. Spring MVC

In Spring MVC, server instrumentation typically creates the server span when a request arrives. Controllers or services can inject `Tracer` and create `INTERNAL` business spans inside that server span.

Do not create a manual server span for the same HTTP request if instrumentation already does so. Use business spans for domain steps with distinct meaning.

### 9.2. Spring WebFlux

WebFlux runs on Reactor and can hop across multiple schedulers. Context propagation must be compatible with Reactor instrumentation and the integration version in use. Do not assume `ThreadLocal`/MDC always survives when a pipeline switches threads.

When creating business spans in reactive flows, use supported context propagation mechanisms and test span parents and log correlation across operators running on different schedulers.

### 9.3. Message consumers

For message consumers, instrumentation can extract trace context from message headers and create a consumer span. Business spans processing the message should be child spans of the consumer span when `Context` has been made current.

If a message lacks valid trace context, consumer instrumentation may start a new trace according to configuration. Do not invent a separate Trace ID for the business span if `Context` is already available from the message.

## 10. Testing Business Spans

Test both trace structure and recorded data, not merely that the business method returns a value.

In test environments, you can configure `SdkTracerProvider` with `InMemorySpanExporter` from the OpenTelemetry SDK testing artifact. Invoke the service, flush or shut down the provider as supported by the test setup, and inspect exported spans.

Points to verify:

- The span has a stable business name.
- `SpanKind` is `INTERNAL` for business operations.
- Parent Span ID is correct when called inside a server span or parent business span.
- Attributes and events hold expected values.
- Exceptions produce `ERROR` status and an exception event.
- The span always ends on both success and failure paths.
- `Context` is restored after the `Scope` closes.
- Async callbacks preserve Trace ID and parent-child relationships.

### 10.1. Testing parent-child relationships

An integration test can create a parent span, make it current, call the service with a business span, and assert:

~~~text
parent span
   |
   +-- checkout.place-order
          |
          +-- inventory.reserve
~~~

If spans share the same Trace ID but have an incorrect parent Span ID, inspect when `makeCurrent()`, `Scope`, and `Context` propagation happen. If the business span appears in a different trace, check whether the service uses the same `OpenTelemetry` instance as HTTP instrumentation.

### 10.2. Testing exceptions and cleanup

Write a test for the case where the repository throws an exception. Verify:

- The exception propagates per the service's contract.
- The span is ended.
- Status is `ERROR` when it is a technical failure.
- The `Scope` is closed and the previous `Context` is restored.
- Logs emitted after the service returns do not accidentally carry the Span ID of the ended span.

## 11. Common Mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Business span does not appear | `Tracer` comes from a provider without an appropriate exporter/reader | Use the `OpenTelemetry` instance managing the application's pipeline |
| Business span is in a separate trace | Separate provider created or parent `Context` lost | Share the same `OpenTelemetry` bean and inspect `Scope` |
| Child span becomes a root span | Parent span was not made current | Call `makeCurrent()` around the processing block |
| Log lacks business Span ID | Log emitted outside `Scope` or context not propagated across async | Inspect `Context` at logging time |
| Span stays open too long | Missing `span.end()` or ended on wrong async branch | Use `finally` or terminal callbacks |
| Duplicate span with JDBC/HTTP | Business span describes the same technical operation | Name by domain and keep boundaries distinct |
| Trace missing attributes | Attributes added to the wrong span or inconsistent naming | Check current span and attribute schema |
| Trace volume surges | Creating spans for every loop iteration or tiny operation | Pick business boundaries with diagnostic value |
| Successful span marked ERROR | Setting status from exceptions handled as valid business outcomes | Distinguish technical errors from domain outcomes |
| Async span has no parent | `Context` not propagated to worker | Use agent/framework propagation or `Context.wrap()` |

## 12. Principles for Designing Tracer Usage in Spring Boot

- Expose a `Tracer` bean from the `OpenTelemetry` instance used by the application.
- Inject `Tracer` via constructor into components that create business spans.
- Use stable, versioned instrumentation scopes.
- Name spans after domain actions, without dynamic IDs.
- Use `INTERNAL` for business operations running inside the service.
- Open `Scope` via try-with-resources to make the span current and restore `Context` automatically.
- Record useful attributes/events while avoiding sensitive data and unnecessary cardinality.
- Record exceptions and `ERROR` status for genuine technical failures.
- End spans on every execution path, including async terminal paths.
- Rely on automatic instrumentation for HTTP, JDBC, and messaging; avoid duplicate spans.
- Verify parent-child relationships and log correlation on real traces.
- Do not create a separate SDK/provider if an existing integration already owns the pipeline.

## 13. Implementation Checklist

- [ ] The application has one configured `OpenTelemetry` instance exposed through Spring.
- [ ] The `Tracer` bean is created via `OpenTelemetry.getTracer(scopeName, version)`.
- [ ] Services receive `Tracer` via constructor injection.
- [ ] Business spans have stable names and appropriate `SpanKind`.
- [ ] Spans are made current using `Scope` during processing.
- [ ] Child spans inherit parent `Context` properly.
- [ ] Attributes contain no secrets or unnecessary dynamic IDs.
- [ ] Events mark key business milestones.
- [ ] Exceptions and status accurately reflect operation outcomes.
- [ ] `span.end()` is called once on every completion path.
- [ ] `Context` is properly propagated across executors, callbacks, and reactive schedulers.
- [ ] No duplicate providers or spans overlap automatic instrumentation.
- [ ] Span names, attributes, status, and parent-child relationships are tested with a test exporter.
- [ ] Business spans appear alongside HTTP or message traces in the backend.

## Conclusion

In Spring Boot, an application can expose a `Tracer` bean from its configured `OpenTelemetry` instance and inject it into services that need business spans. Services use `Tracer` to describe domain steps, make spans current with `Scope`, record attributes/events, and mark errors before ending spans. When sharing the same `OpenTelemetry` instance as automatic instrumentation, propagating `Context` properly across async boundaries, and choosing clear business boundaries, traces combine the domain perspective with technical HTTP, database, and messaging spans.

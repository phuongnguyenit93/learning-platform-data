# Integrating Context with Logging, Tracing, and Framework Context Mechanisms

## Lesson Objectives

In a modern Java application, a single request may traverse controllers, services, repositories, asynchronous listeners, and external systems. Information such as **request ID**, **tenant ID**, **trace ID**, and **span ID** must appear in the right places so developers can read logs, inspect traces, and follow execution flows. However, each tool manages context through a different mechanism.

**`ScopedValue`** in Java 25 provides a way to pass read-only data from caller → callee within a bounded execution scope. To integrate it properly, distinguish among:

- **ScopedValue:** application-level context bound within a dynamic scope.
- **MDC (Mapped Diagnostic Context):** supplemental log metadata, typically attached to the current thread.
- **Tracing context:** trace/span context managed by Micrometer Tracing or OpenTelemetry.
- **Framework context:** dedicated mechanisms in Spring MVC, Spring Async, Reactor, Spring Security, or messaging.

The lesson **Integrating Context with Logging, Tracing, and Framework Context Mechanisms** belongs to the **ScopedValue Applications** chapter of module **JAVA_VERSION_JAVA25**. The content uses the `ScopedValue` API finalized under **JEP 506**; the examples do not require preview flags and do not use `StructuredTaskScope` as a stable production API.

After this lesson, you will be able to:

1. Design an immutable request context and bind it at the request-ingestion boundary.
2. Bridge the request ID from `ScopedValue` into SLF4J MDC while restoring nested MDC values properly.
3. Attach business attributes to the active span without fabricating trace IDs or replacing tracing instrumentation.
4. Coordinate `ScopedValue` with Spring's `ContextPropagatingTaskDecorator` to pass context across executors.
5. Distinguish `ScopedValue` from Reactor Context and Spring Security's security mechanisms.
6. Test context isolation, nested scopes, async execution, logging, and tracing.
7. Avoid leaking sensitive data and avoid relying on unguaranteed propagation mechanisms.

> **Version and Scope:** `ScopedValue` is a finalized API in Java 25. Spring examples use stable APIs from Spring Framework 6.1+ and Micrometer Context Propagation. Use a Spring Boot BOM compatible with your application version; do not pin mismatched standalone library versions just to run examples.

## 1. Why Integrate Multiple Context Mechanisms?

Suppose a `POST /orders` request with request ID `req-7f2a` flows through the following path:

~~~mermaid
flowchart TD
    HTTP["HTTP request<br/>requestId=req-7f2a"] --> FILTER["Request boundary<br/>bind ScopedValue"]
    FILTER --> CTRL["OrderController"]
    CTRL --> SERVICE["OrderService"]
    SERVICE --> REPO["OrderRepository"]
    SERVICE --> ASYNC["Async payment task"]
    ASYNC --> PAYMENT["PaymentHandler"]
    PAYMENT --> KAFKA["Kafka producer"]
    KAFKA --> REMOTE["Downstream service"]
    FILTER -. "request context" .-> LOG["Logs / MDC"]
    SERVICE -. "span attributes" .-> TRACE["Trace backend"]
    ASYNC -. "context propagation" .-> PAYMENT
~~~

When investigating an order, operations teams often need to:

- Find all log entries sharing the same request ID.
- Open the request's trace to inspect timings across spans.
- Determine whether an async task still belongs to the original request or runs independently.
- Correlate a message published to Kafka with the business action that produced it.
- Prevent a subsequent request on a worker thread from picking up the previous request's context.

No single API handles all of these. `ScopedValue` is not a logging framework, MDC is not distributed tracing, and trace context is not a business state store.

### 1.1. Choosing the Right Home for Each Type of Data

| Data | Appropriate Management Mechanism | Purpose |
|---|---|---|
| `requestId`, verified `tenantId`, processing locale | A record bound via `ScopedValue` | Supporting context across the application call chain |
| `traceId`, `spanId`, parent span | Micrometer Tracing / OpenTelemetry | Linking spans within an execution |
| Fields displayed in logs | SLF4J MDC | Adding key-value pairs to log events |
| Context inside reactive pipelines | Reactor Context | Carrying data per subscriber/pipeline |
| Authentication and authorization | Spring Security context and corresponding policies | Identity, authorities, and security decisions |
| Event ID and delivery status | Event payload/contract, publication registry, database | Deduplication and business reconciliation |

**Rule of thumb:** use `ScopedValue` only for information that deeper layers in the same execution flow need to read. Business data affecting method outcomes—such as `orderId`, `amount`, or `currency`—should still be passed as explicit parameters whenever part of the method contract.

## 2. Creating a Request Context with ScopedValue

An immutable record can hold correlation fields permitted in the application:

~~~java
package com.example.shop.context;

public record RequestContext(
        String requestId,
        String tenantId,
        String locale
) {}
~~~

A scope-management class keeps the key private:

~~~java
package com.example.shop.context;

import java.util.Objects;
import java.util.Optional;

public final class RequestContextScope {

    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    private RequestContextScope() {}

    public static void runWith(
            RequestContext context,
            Runnable action) {

        Objects.requireNonNull(context);
        Objects.requireNonNull(action);

        ScopedValue.where(CURRENT, context).run(action);
    }

    public static RequestContext current() {
        return CURRENT.get();
    }

    public static Optional<RequestContext> currentOptional() {
        return CURRENT.isBound()
                ? Optional.of(CURRENT.get())
                : Optional.empty();
    }

    public static Runnable wrap(Runnable task) {
        Objects.requireNonNull(task);

        if (!CURRENT.isBound()) {
            return task;
        }

        RequestContext captured = CURRENT.get();

        return () -> ScopedValue.where(CURRENT, captured).run(task);
    }
}
~~~

This class has three responsibilities:

- `runWith` binds the context while the callback executes and automatically restores the binding when the callback ends.
- `current` requires an active binding; if absent, `get()` throws `NoSuchElementException`.
- `wrap` captures the active context at task-wrapper creation time, then rebinds it on the thread executing the task.

`wrap` is an **application-defined explicit context-propagation** mechanism. It does not make `ScopedValue` inherit automatically across arbitrary threads or executors.

### 2.1. Binding at the Request Boundary

At the HTTP boundary, construct the context after validating inputs. The example below illustrates coordination:

~~~java
package com.example.shop.web;

import com.example.shop.context.RequestContext;
import com.example.shop.context.RequestContextScope;

import java.util.UUID;

public final class RequestEntryPoint {

    public void handle(String suppliedRequestId, String tenantId) {
        String requestId = isAcceptable(suppliedRequestId)
                ? suppliedRequestId
                : UUID.randomUUID().toString();

        RequestContext context =
                new RequestContext(requestId, tenantId, "vi-VN");

        RequestContextScope.runWith(context, () -> {
            // All synchronous calls below execute within this scope.
            orderControllerHandle();
        });
    }

    private boolean isAcceptable(String value) {
        return value != null
                && value.matches("[A-Za-z0-9._-]{1,80}");
    }

    private void orderControllerHandle() {
        // Call the application's controller/service.
    }
}
~~~

This is a plain Java example to clarify the boundary; adapters for Servlet Filter or WebFlux must honor the framework's exception and lifecycle contracts. Do not use this sample method verbatim as a complete Servlet Filter.

If a request ID comes from the client, limit its length and allowed characters—never log arbitrary strings. The request ID is solely for correlation; it **is not authentication proof** and must not substitute for tenant authorization.

### 2.2. Do Not Bind Context Too Early or Hold It Too Long

Create the binding once trusted data is available and close the scope when synchronous request processing finishes. Avoid:

- Binding context in a static initializer or holding a `Carrier` as global state.
- Constructing a tenant context from an unverified header.
- Using `ScopedValue` to store sessions or state mutating across requests.
- Keeping a scope open while awaiting a multi-minute background task.
- Putting access tokens, passwords, card details, or unnecessary personal data in the context.

For background tasks executing after the request ends, capture only the required fields into an immutable command/event and pass them per the task's contract.

## 3. Integrating with Logging via SLF4J MDC

**MDC** lets you attach key-value pairs to log events. With SLF4J, MDC delegates to the underlying logging backend (typically Logback or Log4j). MDC values are normally tied to the current thread; `ScopedValue` does not automatically synchronize with MDC.

### 3.1. Bridging from ScopedValue to MDC

Create a dedicated logging helper:

~~~java
package com.example.shop.logging;

import com.example.shop.context.RequestContext;
import com.example.shop.context.RequestContextScope;
import org.slf4j.MDC;

public final class RequestContextMdc {

    private static final String REQUEST_ID = "requestId";

    private RequestContextMdc() {}

    public static void run(Runnable action) {
        RequestContext context =
                RequestContextScope.currentOptional().orElse(null);

        if (context == null) {
            action.run();
            return;
        }

        String previous = MDC.get(REQUEST_ID);

        try {
            MDC.put(REQUEST_ID, context.requestId());
            action.run();
        } finally {
            if (previous == null) {
                MDC.remove(REQUEST_ID);
            } else {
                MDC.put(REQUEST_ID, previous);
            }
        }
    }
}
~~~

Usage at the boundary:

~~~java
RequestContextScope.runWith(context, () ->
        RequestContextMdc.run(() -> orderService.placeOrder(command)));
~~~

Logs emitted during the synchronous call chain will include `requestId` in MDC if the logging backend supports MDC.

**Why restore the previous value?** An outer scope's MDC entry may already exist. When running nested scopes, the helper must restore MDC to its exact prior value. Simply calling `MDC.remove` in `finally` could accidentally erase the caller's context.

SLF4J provides `MDC.putCloseable` to remove a key on close. However, that closeable **removes the key** rather than restoring a previous value for the same key. For nested scopes, saving and restoring the previous value as shown above expresses the behavior more cleanly.

### 3.2. Including MDC in the Log Format

A simple console configuration with Logback can use:

~~~yaml
logging:
  pattern:
    console: "%d{yyyy-MM-dd HH:mm:ss.SSS} %-5level [requestId=%X{requestId}] [traceId=%X{traceId:-}] [spanId=%X{spanId:-}] %logger{36} - %msg%n"
~~~

The `%X{...}` fields read MDC. `requestId` is populated by the helper above; `traceId` and `spanId` appear only if tracing integration has placed them into MDC. If both trace fields are blank, inspect the application's logging/tracing configuration rather than generating fake IDs to make logs look complete.

With Spring Boot and Micrometer Tracing, default configurations can populate correlation IDs in logs when tracing is enabled. If you have customized patterns or logging backends, verify actual output; do not assume all backends share identical MDC behavior.

### 3.3. Why MDC Does Not Replace ScopedValue

| Question | ScopedValue | MDC |
|---|---|---|
| Used to read context in code? | Yes, via key and `get()` | Can be read, but intended primarily for logging |
| Automatically restored on scope exit? | Yes | No; application/framework must clean up or restore |
| Default scope | Thread's dynamic scope | Logging backend context on the thread |
| Should hold structured business metadata? | Can use an appropriate record | No; MDC is primarily small strings for logs |
| Auto-propagates to executors? | Not to arbitrary executors | Not without a propagation mechanism |

Use `ScopedValue` as the source of application context and MDC as a **logging-specific projection**. Do not treat MDC as the primary context store and have business layers read directly from it.

## 4. Integrating with Distributed Tracing

Tracing answers the question: *which spans did an execution pass through, how long did each span take, and where did errors occur?* The tracing context is managed by Micrometer Tracing or OpenTelemetry; the application should use the respective API to attach business attributes to the active span.

### 4.1. Attaching Request ID to the Active Span with OpenTelemetry

Example using the OpenTelemetry API:

~~~java
package com.example.shop.tracing;

import com.example.shop.context.RequestContext;
import com.example.shop.context.RequestContextScope;
import io.opentelemetry.api.trace.Span;

public final class RequestTraceAttributes {

    private RequestTraceAttributes() {}

    public static void addRequestAttribute() {
        RequestContext context =
                RequestContextScope.currentOptional().orElse(null);

        if (context == null) {
            return;
        }

        Span span = Span.current();

        if (span.getSpanContext().isValid()) {
            span.setAttribute("app.request.id", context.requestId());
        }
    }
}
~~~

Call the helper once the request span has been created:

~~~java
RequestContextScope.runWith(context, () -> {
    RequestTraceAttributes.addRequestAttribute();
    orderService.placeOrder(command);
});
~~~

`Span.current()` retrieves the active span from the OpenTelemetry Context. If there is no valid span, the helper does not try to fabricate a new trace. Span creation, parent-child relationships, sampling, and export belong to tracing instrumentation and the SDK.

**Do not generate a trace ID using a UUID in `ScopedValue`.** Trace ID and span ID must be managed by the tracing system. `requestId` is an application ID for request lookup; it can appear as a span attribute, but it does not replace the trace ID.

### 4.2. Using Micrometer Tracing in Spring Boot Applications

If the application uses Micrometer Tracing, you can tag the active span via `Tracer`:

~~~java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

public final class MicrometerRequestTags {

    private final Tracer tracer;

    public MicrometerRequestTags(Tracer tracer) {
        this.tracer = tracer;
    }

    public void addRequestId(String requestId) {
        Span span = tracer.currentSpan();

        if (span != null) {
            span.tag("app.request.id", requestId);
        }
    }
}
~~~

Pick **the single tracing API matching your stack**. There is no need to create a manual span solely to record the request ID when instrumentation has already created a server span. If a span is needed for a distinct business operation, use the tracer API and close the span according to its lifecycle.

### 4.3. Keeping Trace Context and Application Context Separate

| Value | Example | Owner |
|---|---|---|
| `requestId` | `req-7f2a` | Application |
| `traceId` | Standard tracing trace string | Micrometer/OpenTelemetry |
| `spanId` | ID of a span in a trace | Micrometer/OpenTelemetry |
| `eventId` | Stable UUID of an event | Event contract |
| `correlationId` | ID grouping a long-running business flow | Application/integration contract |

One request may emit multiple events; an event may be retried after the original trace has completed. Therefore, **do not use `traceId` as `eventId`**, and do not expect every retry to share the same `traceId`. Link executions via `eventId`/`correlationId`, while each trace reflects one concrete execution.

## 5. Spring Framework: Propagating Context Across Async Executors

When moving from a request thread to an executor thread, active `ScopedValue` bindings do not automatically appear in the worker thread. MDC and several tracing contexts are also thread-local, so proper propagation is needed.

Spring Framework provides **`ContextPropagatingTaskDecorator`** as of Spring Framework 6.1. This decorator helps restore contexts registered via Micrometer Context Propagation, which is especially helpful for logging and observation contexts. However, it **does not automatically understand `ScopedValue`** just because the application runs on JDK 25.

Combine two steps:

1. Capture the current `RequestContext` and rebind it inside the task using `RequestContextScope.wrap`.
2. Use `ContextPropagatingTaskDecorator` to propagate other contexts that have registered accessors, such as observation/tracing/logging.

### 5.1. Composing a Decorator for Spring TaskExecutor

~~~java
package com.example.shop.configuration;

import com.example.shop.context.RequestContextScope;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskDecorator;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncConfiguration {

    @Bean
    TaskDecorator applicationContextTaskDecorator() {
        ContextPropagatingTaskDecorator micrometer =
                new ContextPropagatingTaskDecorator();

        return task -> micrometer.decorate(
                RequestContextScope.wrap(
                        () -> RequestContextMdc.run(task)));
    }

    @Bean(name = "applicationTaskExecutor")
    ThreadPoolTaskExecutor applicationTaskExecutor(
            TaskDecorator applicationContextTaskDecorator) {

        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("shop-async-");
        executor.setTaskDecorator(applicationContextTaskDecorator);
        return executor;
    }
}
~~~

In this example, `RequestContextScope.wrap(...)` is invoked when the task is submitted to the executor, while the caller's context is still active. The wrapper captures the current record; when the task runs on the worker, it rebinds the record and calls `RequestContextMdc.run(task)` to populate the worker's MDC with the request ID and restore the worker's previous MDC after completion. The outer Micrometer decorator restores other contexts with registered accessors.

Declaring the async task:

~~~java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class PaymentAsyncService {

    @Async("applicationTaskExecutor")
    public void capturePayment(String orderId) {
        // Can read RequestContextScope.current() if the task
        // was submitted while the caller was inside a valid scope.
        String requestId =
                RequestContextScope.current().requestId();

        // Call gateway and emit logs/tracing with context.
    }
}
~~~

This is an integration example. In real projects, verify the exact executor used by `@Async`; a decorator placed on an unused bean has no effect. For tasks submitted outside a request scope, the wrapper preserves the unbound behavior; worker code should handle missing context if that is a valid scenario.

### 5.2. Spring Boot Auto-Configured Executor

Spring Boot provides a property supporting context propagation for Boot's auto-configured `AsyncTaskExecutor`:

~~~yaml
spring:
  task:
    execution:
      propagate-context: true
~~~

This property enables framework/Micrometer context propagation according to the corresponding Spring Boot version. It does not replace the custom `ScopedValue` wrapper in the example above. If the application constructs its own executor, attach `ContextPropagatingTaskDecorator` to that actual executor.

### 5.3. Overhead and Limitations

Context snapshots and decorators incur capture/restore overhead. For tiny tasks or very high throughput, measure on real workloads and propagate only necessary contexts. Do not ship full MDC, baggage, or large request objects across to worker threads.

If a worker needs business data after the request finishes, designing an immutable command with explicit fields is usually easier to reason about than preserving the entire request context.

## 6. Reactor and Spring WebFlux: Use Reactor Context for Reactive Pipelines

In reactive applications, a `Mono`/`Flux` chain can switch threads multiple times. **Reactor Context** is the context mechanism tied to the subscriber/pipeline; never call `ScopedValue.get()` from an operator executing on another thread and expect the binding to be present.

If starting a reactive pipeline inside a `ScopedValue` scope, capture the record and write it explicitly into Reactor Context:

~~~java
import reactor.core.publisher.Mono;

public final class ReactiveOrderService {

    public static final Object REQUEST_CONTEXT_KEY =
            RequestContext.class;

    public Mono<String> handle(String orderId) {
        RequestContext captured = RequestContextScope.current();

        return Mono.deferContextual(view -> {
            RequestContext context =
                    view.get(REQUEST_CONTEXT_KEY);

            return Mono.just(
                    "request=" + context.requestId()
                    + ", order=" + orderId);
        }).contextWrite(context ->
                context.put(REQUEST_CONTEXT_KEY, captured));
    }
}
~~~

Here:

- `captured` is read while execution is still inside the `ScopedValue` scope.
- `contextWrite` stores the record in Reactor Context.
- `deferContextual` reads the context from the subscriber when the pipeline executes, rather than reading `ScopedValue` on a worker thread.

Spring Boot offers Reactor context-propagation configuration depending on version, such as `spring.reactor.context-propagation=auto`, to support contexts registered in the Micrometer ecosystem. That does not mean Reactor automatically inherits arbitrary `ScopedValue`s. When passing a `ScopedValue` value into a reactive pipeline, perform the capture/write step shown above.

**Do not arbitrarily push the entire Servlet request object into Reactor Context.** Pass only small, immutable, necessary values into the pipeline.

## 7. Spring Security and Sensitive Contexts

Request contexts often carry `tenantId`, but `tenantId` must not be treated as a security mechanism. The presence of a tenant ID in `ScopedValue` does not prove the caller is authorized to access that tenant.

For authentication and authorization:

- Let Spring Security manage `SecurityContext` using the framework's official mechanisms.
- For async security execution, use the propagation abstractions provided by Spring Security and verify the actual executor configuration.
- Never copy access tokens, credentials, or the full `Authentication` into MDC for logging.
- Never create a `ScopedValue<Authentication>` and treat it as a replacement for authorization checks.
- When placing a tenant ID in the application context, construct it only after identity and access rights have been verified.

**Separate the two responsibilities:** `ScopedValue` can carry verified metadata so code does not pass it through every layer; Spring Security remains the authority determining identity and permissions to perform actions.

## 8. Crossing HTTP or a Message Broker

`ScopedValue` manages bindings only within the JVM/thread and dynamic scope. It does not serialize context to other processes. When calling downstream services or sending Kafka messages, there are two separate data groups:

| Data to Transmit | Mechanism |
|---|---|
| Trace context | OpenTelemetry/Micrometer instrumentation injects/extracts propagation headers, typically W3C Trace Context |
| Application correlation | Headers or fields in the message/API contract, such as `correlationId` or `eventId` |
| ScopedValue object | Do not transmit directly; map to small fields in DTO/event if genuinely needed |
| Authentication | Protocol and security framework authentication mechanisms; never blindly copy from `ScopedValue` |

With OpenTelemetry, propagation is normally handled by instrumentation. When manual handling is required, use the standard Propagators API and header carriers rather than inventing custom `traceId` headers. Trace context crossing a trust boundary must be controlled; do not treat external baggage as trusted data.

### 8.1. Retrying After a Restart

An event emitted at 09:00 might be retried at 11:00 after a service restart. The original HTTP request's `ScopedValue` scope has long ended, and the original thread and trace are gone.

On retry:

- Reuse the **`eventId`** of the same event.
- Retain the correlation ID if the business workflow requires linking.
- Create a new trace/span for the new execution via tracing instrumentation.
- Do not attempt to resurrect an expired `ScopedValue` binding.
- Consumers must be idempotent by `eventId` or an appropriate business key.

This is why application context, event identity, and trace identity must be designed independently.

## 9. Integration Testing for Context

Testing a single `get()` call is not enough. Bugs commonly surface in nested scopes, executor reuse, exception paths, and reactive/messaging boundaries.

### 9.1. Verifying MDC Restoration

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.slf4j.MDC;

class RequestContextMdcTests {

    @Test
    void restoresPreviousMdcValue() {
        MDC.put("requestId", "outer");

        try {
            RequestContext context =
                    new RequestContext("inner", "tenant-a", "vi-VN");

            RequestContextScope.runWith(context, () ->
                    RequestContextMdc.run(() ->
                            assertEquals("inner", MDC.get("requestId"))));

            assertEquals("outer", MDC.get("requestId"));
        } finally {
            MDC.remove("requestId");
        }
    }
}
~~~

This test confirms that the helper does not wipe out an outer scope's context. In a real suite, also test the case where no prior MDC value existed.

### 9.2. Verifying the Task Wrapper on Another Thread

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class ScopedTaskPropagationTests {

    void propagatesCapturedRequestContext() throws Exception {
        var context = new RequestContext(
                "req-async", "tenant-a", "vi-VN");

        try (ExecutorService executor =
                     Executors.newSingleThreadExecutor()) {

            RequestContextScope.runWith(context, () -> {
                Runnable wrapped = RequestContextScope.wrap(() ->
                        assertEquals(
                                "req-async",
                                RequestContextScope.current().requestId()));

                Future<?> future = executor.submit(wrapped);

                try {
                    future.get();
                } catch (Exception ex) {
                    throw new RuntimeException(ex);
                }
            });
        }
    }
}
~~~

The example uses `ExecutorService` with modern Java try-with-resources. The wrapper is created **inside the scope**, capturing the context prior to submission. If created when unbound, the worker does not acquire a request context.

### 9.3. Required Test Matrix

| Code | Scenario | Expected Result |
|---|---|---|
| C1 | Logging inside the same request scope | MDC contains the correct request ID |
| C2 | Nested `ScopedValue` scope | MDC and binding restore outer values |
| C3 | Callback throws an exception | MDC is restored, `ScopedValue` becomes unbound properly |
| C4 | Task submitted inside scope via wrapper | Worker reads the captured context correctly |
| C5 | Task submitted without context | Worker does not receive the previous task's context |
| C6 | Single-thread executor handles two consecutive requests | No request ID leakage |
| C7 | Tracing instrumentation active | Active span is valid and carries permitted custom attribute |
| C8 | No active span | Code neither fabricates a fake trace nor throws unexpected errors |
| C9 | Reactor pipeline runs on a different scheduler | Context is read from Reactor Context regardless of thread |
| C10 | Downstream HTTP/Kafka call | Trace headers propagated by instrumentation; correlation ID follows contract |
| C11 | Event replayed after restart | Event ID remains stable; replay trace may be new |
| C12 | Request has invalid tenant ID | Boundary rejects or handles per policy before binding |

For propagation tests, verify on **actual execution threads**. Tests running on the calling thread do not prove an executor or reactive pipeline is configured properly.

## 10. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Logs show request ID in controller but lose it in async task | MDC is per-thread; task switched threads | Propagate MDC via Micrometer/Spring or re-bridge inside worker |
| `ScopedValue` cannot be read in worker | Executor does not auto-inherit bindings | Capture context and use a wrapper to rebind in task |
| Subsequent request shows stale request ID | MDC not properly restored/removed | Use `try/finally` and test executor reuse |
| Trace ID is blank while request ID is present | Tracing has not created a span or log pattern lacks MDC trace fields | Check instrumentation, sampler, exporter, and log pattern |
| Two traces exist for one retried event | Each processing attempt is a new execution | Link via `eventId`/`correlationId`, do not force identical `traceId` |
| `ContextPropagatingTaskDecorator` does not propagate `ScopedValue` | Decorator restores registered-accessor contexts; `ScopedValue` needs its own wrapper | Combine with `RequestContextScope.wrap` |
| Reactor operator cannot read `ScopedValue` | Pipeline switched threads and uses Reactor Context | Capture before entering pipeline, write into Reactor Context |
| MDC leaks tenant or token | Sensitive data placed into log context | Log only permitted IDs, mask/redact, and restrict access |
| Tracing context breaks across Kafka | Producer/consumer does not inject/extract propagation headers | Enable instrumentation and inspect actual headers |
| Using `ScopedValue` as security context | Confusing metadata with authentication/authorization | Keep Spring Security as the authority for security decisions |
| Mutable object in context shared across threads | Binding is stable, yet object remains mutable | Use immutable records or synchronize access |

### 10.1. Do Not Build an All-in-One "God Context"

A single record containing request ID, tenant, trace ID, span ID, access token, all HTTP headers, and the request object looks convenient, yet causes several issues:

- Data lifetimes become too long or hard to control.
- Sensitive data is passed where it is not needed.
- Modules become coupled to a bloated object.
- Trace ID/span ID duplicate the tracing system's responsibilities.
- Mutable request objects can be modified from multiple threads.

Keep `RequestContext` small, immutable, and restricted to application metadata that layers actually need to read. Logging, tracing, security, and messaging tools continue managing the contexts in their own domains.

## 11. Production Rollout Checklist

Before deploying this integration to production, verify:

- **Java version:** use JDK 25+; `ScopedValue` is a finalized API per JEP 506, no preview flags needed.
- **Boundary:** context is built after validation/authentication and bound inside a bounded scope.
- **Immutability:** record and context fields contain no uncontrolled mutable state.
- **Logging:** MDC contains only permitted fields; nested values are restored in `finally`.
- **Tracing:** trace/span IDs are owned by Micrometer/OpenTelemetry; request ID is only a correlation attribute.
- **Async:** actual executors have decorators; `ScopedValue` is captured/rebound separately; needed Micrometer accessors are registered.
- **Reactive:** Reactor Context is used for pipelines; do not read `ScopedValue` after a thread switch without an explicit binding.
- **Security:** Spring Security retains authentication/authorization responsibility; never log credentials.
- **Messaging:** trace propagation and correlation IDs have separate contracts; retries preserve `eventId`.
- **Testing:** tests cover exceptions, thread reuse, nested scopes, async, and missing context.
- **Performance:** measure snapshot/decorator overhead and context size on real workloads.
- **Operations:** logs/traces have appropriate retention, access control, and redaction.

## 12. Comprehensive Hands-On Exercise

Build a small application with a `POST /orders` endpoint and an asynchronous payment task:

1. At the request boundary, construct `RequestContext(requestId, tenantId, locale)` after validating inputs.
2. Bind the context with `RequestContextScope.runWith`.
3. Bridge the request ID into MDC so logs from controller/service/repository are searchable.
4. When an active span exists, attach `app.request.id` to the span using Micrometer or OpenTelemetry APIs.
5. Submit the payment task through a Spring `ThreadPoolTaskExecutor` configured with a decorator combining the `ScopedValue` wrapper and Micrometer context propagation.
6. If part of the flow uses Reactor, transfer the record into Reactor Context before the pipeline switches schedulers.
7. Publish an event to a broker with a stable `eventId`; let tracing instrumentation inject/extract W3C context.
8. Simulate a retry after the original request ends, then correlate `eventId`/`correlationId` with the new trace.
9. Write tests proving MDC is restored, workers never pick up the wrong context, and tokens/credentials are never logged.

**Acceptance deliverables:** context-flow diagram, `RequestContextScope` code, MDC helper, executor configuration, one span-attribute example, one Reactor Context example, test results C1–C12, and a sanitized trace/log sample. The learner must be able to explain which values are owned by `ScopedValue`, which are owned by the framework, and how they are linked.

## Official References

- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): finalized status of `ScopedValue` in Java 25 and the context-passing model.
- [Java SE 25 API — ScopedValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): per-thread bindings, dynamic scope, rebinding, and inheritance limits.
- [Spring Framework — ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html): decorator supporting restoration of logging/observation contexts across task executors.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): context propagation, async executors, and reactive pipelines.
- [Micrometer Context Propagation](https://docs.micrometer.io/context-propagation/reference/): `ThreadLocalAccessor`, `ContextAccessor`, `ContextRegistry`, and `ContextSnapshot`.
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/): tracing context and integration with Micrometer Observation.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): propagating trace context across processes and protocols.
- [OpenTelemetry Java API — Span](https://opentelemetry.io/docs/languages/java/api/): accessing the current span and adding attributes.
- [SLF4J — MDC API](https://www.slf4j.org/api/org/slf4j/MDC.html): `put`, `get`, `remove`, `putCloseable`, and thread-bound context.

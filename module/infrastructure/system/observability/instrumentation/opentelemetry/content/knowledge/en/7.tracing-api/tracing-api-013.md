# Span Ownership When Working with Automatic Instrumentation

When the OpenTelemetry Java agent or framework instrumentation is enabled, many spans are already created automatically at technical boundaries such as HTTP servers, HTTP clients, JDBC, and messaging. Application code can still add spans for business logic, but it must be clear which component **creates the span, enriches context, and ends the span**.

Span ownership is a design convention in applications: the component that creates a span is responsible for managing that span's lifecycle. The agent or instrumentation library manages spans it creates; business code manages spans that business code creates. Application code can enrich the current span with attributes or events, but it must not end a span managed by the agent.

Clear separation of responsibilities prevents duplicate spans, avoids ending spans prematurely, and keeps traces accurately reflecting cross-service request flows.

## 1. What does span ownership mean?

OpenTelemetry does not have a data field called "span owner" in the Span model. It is an engineering convention defining which component is responsible for a span's lifecycle.

A span has the following main stages:

1. Created via `startSpan()`.
2. Optionally activated in the current Context via `makeCurrent()`.
3. Enriched with attributes, events, or status as the operation runs.
4. Finished via `end()`.

The component that creates a span is typically the component that must call `end()`. If an instrumentation module creates an HTTP server span, that module manages ending the span when the request finishes. A controller or service invoked inside the request should not call `end()` on that HTTP server span.

Responsibility table:

| Component | Typical responsibility |
| --- | --- |
| Java agent or framework instrumentation | Creates and ends spans at the technical boundaries it instruments |
| Instrumentation library | Creates and ends spans for library operations |
| Business code | Creates and ends spans describing distinct business operations |
| Business code enriching current span | Adds appropriate attributes/events without owning the current span's lifecycle |
| OpenTelemetry SDK | Receives ended spans via processors and forwards them to exporters |

This convention does not stop application code from adding semantic detail. It defines who owns the lifecycle so multiple layers do not manipulate the same span concurrently.

## 2. The agent typically owns spans at technical boundaries

In Spring Boot applications, the Java agent can automatically instrument supported components:

| Boundary | Typical span creator | Example |
| --- | --- | --- |
| Inbound HTTP request | Servlet/Spring server instrumentation | `POST /orders` |
| HTTP client calling another service | HTTP client instrumentation | `POST payment-service` |
| JDBC query | JDBC instrumentation | `SELECT inventory` |
| Messaging producer/consumer | Messaging instrumentation | Sending or receiving a message |
| Business task | Application code if needed | `order.reserve-inventory` |

The agent usually creates the span before entering the controller or service and activates it as the current Context. When request processing finishes, instrumentation closes the Scope and ends the span according to its lifecycle.

Consequently, if the agent already creates a server span for `POST /orders`, avoid creating another manual span representing that exact HTTP request just to measure controller time. If you need to describe a business step inside the request, create a span with distinct semantics such as `order.validate` or `order.submit`.

## 3. Distinguishing the current span from application-owned spans

When executing inside an instrumented request, `Span.current()` normally returns the current span created by the agent or framework.

The application can add attributes to this span:

```java
import io.opentelemetry.api.trace.Span;

Span currentSpan = Span.current();

if (currentSpan.getSpanContext().isValid()) {
    currentSpan.setAttribute("order.channel", "mobile");
    currentSpan.addEvent("order.validation.started");
}
```

In this example, application code only enriches the current span. It neither creates a new span nor ends the span. The agent continues owning the server span's lifecycle.

Do not do the following on a current span managed by the agent:

```java
Span currentSpan = Span.current();
currentSpan.end(); // Never end a span owned by external instrumentation.
```

Calling `end()` prematurely can terminate the server span before the controller completes. Instrumentation running afterward may fail to record data as intended or produce a trace with inaccurate duration.

There is also no need to call `makeCurrent()` again on a span that is already current solely to add attributes. Context has already been established by instrumentation at the request boundary.

## 4. When should the application create its own spans?

The application should create a span when there is an operation with distinct observability value, clear start/end boundaries, and information that automatic technical spans do not express.

Examples in an order creation flow:

- Validating order rules.
- Reserving stock in inventory.
- Calculating shipping fees.
- Authorizing payment.
- Persisting the order.

The agent can create spans for HTTP, JDBC, and outbound HTTP calls. Business code can create a span for `order.reserve-inventory` wrapping the related technical operations.

```mermaid
flowchart TD
    A[HTTP server span - agent] --> B[order.submit - application]
    B --> C[order.reserve-inventory - application]
    C --> D[JDBC query span - agent]
    B --> E[payment.authorize - application]
    E --> F[HTTP client span - agent]
```

Business spans help answer "which step in the order workflow was slow or failed?". Technical spans help answer "which specific database or HTTP operation caused the problem?".

The two layers complement each other when each span represents a distinct operation.

## 5. Example: enriching an agent-created HTTP span

Suppose the Java agent already created a server span for requests reaching `OrderController`. The application wants to add attributes representing order type and sales channel.

```java
import io.opentelemetry.api.trace.Span;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    public OrderResult submit(CreateOrderCommand command) {
        Span serverSpan = Span.current();

        if (serverSpan.getSpanContext().isValid()) {
            serverSpan.setAttribute("order.type", command.type());
            serverSpan.setAttribute("order.channel", command.channel());
        }

        return process(command);
    }

    private OrderResult process(CreateOrderCommand command) {
        // Business processing.
        return OrderResult.accepted();
    }
}
```

Here, `OrderService` neither creates nor ends the server span. It only enriches the current span when the span is valid. When the request finishes, server instrumentation closes the span per the request lifecycle.

Only attach genuinely useful attributes. Do not include full payloads, access tokens, emails, or sensitive payment info on spans. For high-cardinality attributes like order ID, weigh diagnostic usefulness, data policies, and backend costs.

## 6. Example: application-owned business span

When a separate span is needed for stock reservation, the application creates the span, activates it, and ends it itself.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {
    private final Tracer tracer;
    private final InventoryRepository repository;

    public InventoryService(
            OpenTelemetry openTelemetry,
            InventoryRepository repository) {
        this.tracer = openTelemetry.getTracer(
            "com.example.inventory",
            "1.0.0"
        );
        this.repository = repository;
    }

    public Reservation reserve(String sku, int quantity) {
        Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("inventory.sku", sku);
            span.setAttribute("inventory.quantity", quantity);

            Reservation reservation = repository.reserve(sku, quantity);
            span.setAttribute("inventory.result", "success");
            return reservation;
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

In this example:

- The application creates the `inventory.reserve` span because it is an application-defined business span.
- `makeCurrent()` activates the span so inner operations can inherit Context.
- JDBC instrumentation can create a child span when `repository.reserve(...)` executes a query.
- Scope closes automatically when the try block ends.
- The application calls `span.end()` in `finally` because the application owns this span.

The example assumes `OpenTelemetry` is injected from the configured runtime. If the agent or starter manages the SDK, use that instance rather than creating an independent SDK.

## 7. Avoiding spans that duplicate automatic instrumentation

Duplicate spans happen when multiple layers instrument the same operation with the same meaning. For example, the Java agent already creates a span for the HTTP client, yet application code adds another span with nearly identical name and scope around that exact call.

Examples:

| Span created by agent | Manual span likely to duplicate | Better design |
| --- | --- | --- |
| HTTP server span | `controller.handle-request` span measuring the exact same request | Enrich the server span or create a distinct business span |
| HTTP client span | `http.call-payment` span merely repeating client call timing | Rely on automatic client span; create a business span wrapping the payment flow if needed |
| JDBC span | `database.query` span wrapping a single SQL statement | Rely on JDBC span; create a business span for a meaningful read/write step |
| Kafka producer span | Manual span wrapping only the send command | Rely on automatic producer span; create a span for event publishing business logic if scope differs |

Having two nested spans does not automatically mean duplication. A parent span can represent a broad business operation while a child span represents a technical operation. Duplication occurs when both describe the same unit of work without adding analytical value.

If you need to change how a library is instrumented, you can configure the Java agent to disable that specific instrumentation module. Do so only after verifying which spans overlap and checking the property names for your agent version. Never disable the entire agent just to suppress one integration.

## 8. Ownership and SpanKind

SpanKind describes the role of an operation in communication, not who owns the span.

| SpanKind | Typical meaning | Example |
| --- | --- | --- |
| `INTERNAL` | Internal operation inside a process | `order.validate` |
| `SERVER` | Receiving an external request | HTTP server |
| `CLIENT` | Calling an external system | HTTP client, database client |
| `PRODUCER` | Sending a message | Publishing a message to a broker |
| `CONSUMER` | Receiving or processing a message | Message listener |

An application-created span can still carry the SpanKind fitting its role. However, if the agent already instruments the HTTP client or producer, application code should not create another span of the same role just to repeat the operation. Let specialized instrumentation manage technical spans and use business spans for broader workflows.

## 9. Exceptions and span status per owner

The component owning a span is responsible for reflecting the outcome of the operation that span represents. If the application owns a business span and the operation fails, the application can record the exception and set error status before ending the span.

```java
Span span = tracer.spanBuilder("payment.authorize").startSpan();

try (Scope scope = span.makeCurrent()) {
    paymentGateway.authorize(payment);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

If a span is created by the agent, the agent typically handles recording errors at the boundary it instruments. Business code can add needed business details to the current span, while avoiding recording the same exception multiple times if instrumentation already recorded it.

Do not set `OK` status just because a sub-block finished. Span status must reflect the outcome of the entire operation the span represents. In OpenTelemetry's model, the default `UNSET` status is usually sufficient when no error needs to be indicated.

## 10. Scope and span ownership

`Scope` manages the current Context; it does not transfer span ownership. Opening a Scope for a span does not grant the caller opening that Scope permission to end the span.

For instance, application code can inspect the current span created by the agent and use it as parent context. When creating a child business span, the application owns only the child span:

```java
Span requestSpan = Span.current(); // Server span managed by the agent.

Span businessSpan = tracer.spanBuilder("order.validate").startSpan();

try (Scope scope = businessSpan.makeCurrent()) {
    validateOrder();
} finally {
    businessSpan.end();
}

// Do not call requestSpan.end(); the agent manages its lifecycle.
```

When the child span's Scope closes, the parent span's Context is restored. The agent continues handling the request and ends the server span when the request completes.

## 11. Ownership in asynchronous tasks

When offloading work to an executor or callback, separate two concerns:

- Which Context is propagated to the task?
- Which component creates and ends the span representing the task?

If the application creates a span for an asynchronous task, the application is responsible for that span's lifecycle. Context must be captured at the appropriate moment and passed to the worker thread.

```java
Span taskSpan = tracer.spanBuilder("inventory.async-check").startSpan();
Context taskContext = Context.current().with(taskSpan);

executor.execute(() -> {
    try (Scope scope = taskContext.makeCurrent()) {
        inventoryRepository.checkAvailability();
    } catch (RuntimeException error) {
        taskSpan.recordException(error);
        taskSpan.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        taskSpan.end();
    }
});
```

In this example, the application creates `taskSpan` and the Runnable is responsible for ending it after work completes. `taskContext.makeCurrent()` activates the captured Context on the worker; Scope closes before `taskSpan.end()` runs. In production code, also handle executor task rejection so a created span is never abandoned. For frameworks with existing instrumentation or context-propagation integration, use supported mechanisms to avoid redundant Context wrapping.

Do not end an agent-owned parent span while child tasks are still running if the parent span is expected to cover that work. If a task is independent or outlives the request, consider starting a separate trace or using a Span Link to represent the relationship instead of artificially extending the request span.

## 12. Who owns spans in Spring Boot?

In Spring Boot, define clear boundaries:

| Location | Typical ownership | Application code action |
| --- | --- | --- |
| Servlet/WebFlux server request | Agent/starter instrumentation | May enrich the current span |
| Controller | Usually inside server span | Do not create duplicate spans for the same HTTP request |
| Business service | Application code if business span is needed | Create, activate, and end its own span |
| Repository/JDBC | JDBC instrumentation | Do not duplicate spans for the same query |
| HTTP client | Client instrumentation | Do not duplicate technical spans |
| Message listener | Messaging instrumentation or framework integration | Enrich business details or create own span if boundary is uninstrumented |

If using the starter or a self-managed SDK instead of the Java agent, verify which instrumentations are actually enabled. Do not assume every request has an active server span. Check `Span.current().getSpanContext().isValid()` before adding attributes.

## 13. Signs of broken ownership

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| HTTP span ends before response finishes | Application code called `end()` on an agent-created span | End only spans created by application code |
| Two spans measure the same HTTP call | Agent and manual code both instrument the client call | Keep automatic client span; give business span a different scope |
| Business span lacks a parent | Span created outside request Context or Context lost | Create span in right Context; check propagation |
| Child span missing attributes | Attributes added to parent span or already-ended span | Identify target span and enrich within proper lifecycle |
| Trace has many tiny, low-value spans | Creating spans for every method or overly granular steps | Instrument only boundaries with diagnostic value |
| Failed span has duplicate exception records | Multiple layers recording the same exception | Assign a single owner for recording errors per span |
| Async span ends before task finishes | Lifecycle not tied to task execution time | End span inside worker after task completes |

When investigating, inspect span name, SpanKind, parent-child links, instrumentation scope, and attributes to determine whether a span was created by the agent, a library, or application code. Do not rely on span name alone since names can be customized.

## 14. Ownership design workflow before instrumenting

Before adding custom spans to a flow with the Java agent enabled:

1. Send a sample request and inspect the current trace.
2. List the automatic spans created for HTTP, database, messaging, and client calls.
3. Identify which business steps are not yet represented.
4. Pick meaningful business span boundaries and stable names.
5. Clearly document which component creates and ends each span.
6. Only enrich the current span with attributes when the data belongs to that exact operation.
7. Verify parent-child spans and Scopes across exceptions and asynchronous tasks.
8. Compare traces before and after to confirm no duplicate spans exist.

This workflow bases decisions on the application's actual traces and enabled instrumentation scope.

## 15. Span ownership checklist

- [ ] Every span has one component responsible for creating and ending it.
- [ ] Never call `end()` on a current span owned by the agent or framework.
- [ ] Enrich the current span with attributes/events without altering its lifecycle.
- [ ] Business spans represent distinct operations from automatic technical spans.
- [ ] Spans are activated via `makeCurrent()` within the proper processing region.
- [ ] Scopes are always closed via try-with-resources.
- [ ] Application-created spans are ended in `finally`.
- [ ] Exceptions are recorded by the right span owner, avoiding duplicates.
- [ ] Context propagates cleanly across executors and callbacks.
- [ ] Parent spans have lifecycles aligned with child work.
- [ ] SpanKind reflects operation role, not used to infer ownership.
- [ ] Traces after changes have no duplicate spans or prematurely ended spans.

In Java/Spring Boot applications, the Java agent and framework instrumentation should manage spans at the technical boundaries they support. Application code focuses on adding business semantics and owning the lifecycle of business spans it creates. When every span has a clear owner, traces preserve automatic technical detail while cleanly representing business workflows without duplication or skewed durations.

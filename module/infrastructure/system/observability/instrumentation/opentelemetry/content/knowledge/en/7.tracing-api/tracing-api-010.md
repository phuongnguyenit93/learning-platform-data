# recordException and Setting StatusCode

When an operation instrumented with OpenTelemetry fails, the span needs to show what happened. `recordException()` records an exception as an event on the span; `setStatus()` sets the span's overall status, typically `ERROR` when the operation does not complete as expected. These two operations complement each other with distinct meanings: an exception event supplies error details, while status helps backends filter and identify failed spans.

In Java/Spring Boot applications under the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, proper error recording helps connect logs, exceptions, and traces across services. This lesson covers the exception-recording lifecycle, the three `StatusCode` values, handling rethrown or recovered exceptions, failures without exceptions, and considerations around semantic conventions and sensitive data.

## 1. Exception events and span status answer two different questions

A span describes an operation in the system. When an operation fails, operators usually need to know:

- **What was the specific error?** An exception event can hold the exception type, message, and stack trace.
- **What outcome did the operation finish with?** Span status expresses the overall state of the operation.

`recordException()` writes an event named `exception` onto the span along with exception attributes following Semantic Conventions. This call neither ends the span nor sets its status to `ERROR` automatically.

`setStatus(StatusCode.ERROR, description)` marks the span as errored. Status does not contain the full stack trace or root cause; it is a high-level signal for querying and highlighting errored spans.

```mermaid
flowchart TD
    A[Operation starts] --> B[Span is recording]
    B --> C{Operation throws exception?}
    C -->|Yes| D[recordException throwable]
    D --> E[setStatus ERROR]
    C -->|No| F{Operation failed without exception?}
    F -->|Yes| E
    F -->|No| G[Keep status UNSET or set OK when needed]
    E --> H[End span]
    G --> H
    H --> I[SpanProcessor and exporter]
```

If you only call `recordException()`, the backend may show the exception event while the span status remains `UNSET`. If an operation fails without throwing an exception, you may need to set `ERROR` status and add an event/attribute describing the cause. For failures with exceptions, you should usually record both the event and the status.

## 2. The three StatusCode values

OpenTelemetry defines three values for span status:

| StatusCode | Meaning | Usage |
|---|---|---|
| `UNSET` | No explicit conclusion about status | Default value; appropriate when no error needs to be recorded |
| `OK` | Operation is explicitly confirmed successful | Set only when explicitly affirming success |
| `ERROR` | Operation failed | Set when the operation did not complete per expected semantics |

New spans normally start in `UNSET` status. You do not need to set `OK` on every successful span. Once a span has been set to `ERROR`, a subsequent `setStatus(OK)` call should not be used to clear the error state; `ERROR` status takes higher precedence. A status description is only meaningful when status is `ERROR`.

Do not equate every exception with a business failure. An exception might be caught and handled successfully inside the operation. Conversely, an operation may fail due to a return value, timeout, or business rejection without throwing an exception. Set status according to the final outcome of the operation represented by the span.

## 3. Using recordException in Java

`Span.recordException(Throwable)` records exception information on the current span. The Java SDK creates an exception event following OpenTelemetry conventions, typically including:

- `exception.type`: the class name of the exception.
- `exception.message`: the exception message if present.
- `exception.stacktrace`: the stack trace if recorded.

Example recording an exception and setting error status:

```java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try (Scope scope = span.makeCurrent()) {
    paymentGateway.authorize(command);
} catch (PaymentGatewayException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Payment authorization failed");
    throw error;
} finally {
    span.end();
}
```

In the example, the span is ended in `finally`, so it completes even when the gateway throws an exception. `Scope` is closed upon leaving the try-with-resources block, restoring the previous context. The exception is rethrown so the calling layer handles it along the application's error path.

`recordException()` is only effective while the span is recording and still open. If the sampler produces a non-recording span, the event may not be stored. Even when a span is non-recording, business operations must execute and the span must still be ended properly.

### 3.1. Recording errors at the right boundary

An exception can traverse multiple layers: repository, service, controller, and filter. If every layer calls `recordException()` for the same throwable, the trace will contain multiple exception events describing the same error. Pick the span representing the operation that actually failed and record the error at the boundary responsible for handling or reporting that error.

Automatic instrumentation for HTTP, databases, or messaging may already record exceptions. Before adding manual recording, check which span already contains the exception event and status. For errors already recorded properly by instrumentation, do not record a duplicate copy on the same span.

## 4. Recording an exception when handling succeeds

Not every exception causes the overall operation to fail. For instance, an application calls a cache and the cache fails; the service catches the exception, reads from the fallback database, and returns a successful result. You can record a fallback event for investigation, while the overall span status does not have to be `ERROR`.

```java
Span span = tracer.spanBuilder("catalog.load-product").startSpan();
try (Scope scope = span.makeCurrent()) {
    try {
        return cache.get(productId);
    } catch (CacheUnavailableException error) {
        span.recordException(error);
        span.addEvent("catalog.cache.fallback");
        return productRepository.findById(productId);
    }
} finally {
    span.end();
}
```

In this case, the exception signals an issue with the cache, yet the `catalog.load-product` operation still succeeds via fallback. If you need to distinguish the health of each step, create separate child spans for the cache and database operations. When the parent span represents an overall operation that succeeded, avoid setting `ERROR` just because a secondary step recovered.

If an exception is caught to convert into a normal business outcome, consider recording a meaningful event or attribute instead of always recording a stack trace. Record exceptions only when that detail helps diagnosis and is permitted for storage.

## 5. Operation fails without an exception

Some APIs return a failure result instead of throwing an exception. For example, an external system returns a declined response, or a timeout is represented by a status field in the response. If that outcome means the span's operation failed, set `ERROR` status even without a throwable:

```java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try (Scope scope = span.makeCurrent()) {
    PaymentResult result = paymentGateway.authorize(command);

    if (!result.approved()) {
        span.setStatus(StatusCode.ERROR, "Payment authorization was declined");
        span.addEvent("payment.authorization.declined");
        return result;
    }

    return result;
} finally {
    span.end();
}
```

Setting status must reflect the semantics of the span. A declined transaction may be a failure of the `payment.authorize` operation, yet still be a valid business outcome of an API request. Do not automatically turn every rejection or every HTTP 4xx code into an error for all spans. For HTTP, follow the mapping rules in Semantic Conventions for client/server span kinds and specific response semantics.

## 6. Handling errors in a Spring Boot service

In Spring Boot, you can inject the shared `OpenTelemetry` or `Tracer` into a service. Business spans should wrap the tracked operation and record exceptions where the service has enough context to determine the operation failed.

```java
@Service
class OrderService {
    private final Tracer tracer;
    private final PaymentGateway paymentGateway;

    OrderService(OpenTelemetry openTelemetry, PaymentGateway paymentGateway) {
        this.tracer = openTelemetry.getTracer("com.example.orders");
        this.paymentGateway = paymentGateway;
    }

    OrderResult submit(OrderCommand command) {
        Span span = tracer.spanBuilder("order.submit").startSpan();
        try (Scope scope = span.makeCurrent()) {
            OrderResult result = paymentGateway.submit(command);
            span.setAttribute("order.payment.outcome", result.outcome());
            return result;
        } catch (PaymentGatewayException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Order submission failed at payment gateway");
            throw error;
        } finally {
            span.end();
        }
    }
}
```

The constructor receives the SDK facade provided by the Spring starter or application configuration. Do not create a new `SdkTracerProvider` inside the service. If HTTP client instrumentation already creates a client span and records its own errors, the `order.submit` span here represents a higher-level business boundary; verify you avoid recording the same exception twice on the same span.

### 6.1. Exception handlers at the web layer

`@ControllerAdvice` or an exception handler can convert exceptions into HTTP responses. Distinguish server spans from business spans:

- A business span may already be marked `ERROR` where the operation failed.
- The server span reflects the HTTP handling outcome per HTTP semantic conventions.
- Translating an exception into a response does not automatically give all related spans the same status.

Do not record the exception again in the handler if it was already recorded on the same span. If the handler creates another distinct span, only record the error on that span if the operation it represents actually failed.

## 7. Exception events and sensitive data

Exception messages and stack traces can contain internal paths, SQL, resource names, input values, or credentials mistakenly placed in the message. Because exception events are exported with telemetry, treat them as data that may be stored and queried in the backend.

Safety principles:

1. Never include tokens, passwords, private keys, payment data, or personal information in exception messages.
2. Do not attach request bodies, response bodies, or entire commands as exception attributes.
3. Use short, stable status descriptions without user-supplied data.
4. Control access permissions and retention periods for telemetry containing exception stack traces.
5. If data masking is needed, process it at the source or through a controlled telemetry processing policy before export.

Do not replace every exception message with a generic string if doing so destroys diagnostic capability. Balance useful diagnostic detail with storable data; you can retain exception types and safe internal error codes while stripping sensitive payloads.

## 8. Relationship between exceptions, status, and logs

An exception event on a span and a log record are two different types of telemetry. Logs typically record messages aimed at operations or the application; exception events add exception details onto the span timeline. When logging integrations propagate OpenTelemetry context, logs can carry `trace_id` and `span_id` to trace back to the span.

There is no need to emit multiple logs with identical stack traces if the exception is already recorded on a span and logging at another layer adds no new information. Conversely, logs remain useful when notifying operators or recording handling decisions. Pick one place to record the full stack trace and use correlation to connect signals.

| Data | Role | Example |
|---|---|---|
| Exception event | Throwable details inside a span | `exception.type`, `exception.message`, stack trace |
| Span status | Overall result of the operation | `ERROR` |
| Log record | Operational message/event | "Payment gateway timeout; retry scheduled" |
| Business span event | Milestone on the timeline | `payment.retry.scheduled` |

## 9. Common errors

| Symptom | Possible cause | Fix |
|---|---|---|
| Exception event exists, but span shows no error | Only called `recordException()` without setting status | Also call `setStatus(StatusCode.ERROR, ...)` when the operation fails |
| Span has ERROR without an exception event | Failure represented by return value or timeout without throwable | Add an event/attribute explaining the cause if helpful |
| Exception appears multiple times | Multiple layers record the same throwable or instrumentation already recorded it | Choose the boundary responsible for recording |
| Span succeeded, yet status is ERROR | Secondary exception recovered, but status still set to error | Evaluate the final operation outcome; do not set ERROR for handled errors |
| Stack trace leaks sensitive data | Exception message or payload contains secrets/PII | Filter data at source and control backend access |
| Missing exception event | Span not recording, not exported, or already ended | Check sampler, `isRecording()`, processor, and recording timing |

## 10. Workflow for recording errors

When instrumenting an operation that can fail:

1. Identify the span representing the operation and create it before running work.
2. Make the span current in the execution scope if child instrumentation needs to inherit context.
3. If the operation throws an exception and fails, call `recordException(error)` and set `StatusCode.ERROR` with a brief description.
4. If the exception is recovered and the overall operation succeeds, record an appropriate event if useful; evaluate status based on the final result.
5. If the operation fails without an exception, set status `ERROR` and add a safe explanatory event/attribute.
6. Avoid duplicating exceptions already recorded by other instrumentation on the same span.
7. Close `Scope` and call `end()` on every execution branch.
8. Verify exception events, status, and log correlation in the backend using success, failure, and fallback test cases.

## 11. Key takeaways

- `recordException()` records an exception event; it does not automatically set span status to `ERROR` or end the span.
- `setStatus(StatusCode.ERROR, description)` marks the operation as failed; status does not replace exception details.
- `UNSET` is the default status; set `OK` only when explicitly affirming success.
- Evaluate status by the final outcome of the operation, not merely by whether a throwable occurred.
- Recovered exceptions can be recorded as events without marking the overall span as `ERROR`.
- Failures without exceptions may still require `ERROR` status and explanatory events.
- Record exceptions at the right boundary to avoid duplicate events with instrumentation and callers.
- Protect exception messages, stack traces, and status descriptions as telemetry data that may be retained long-term.

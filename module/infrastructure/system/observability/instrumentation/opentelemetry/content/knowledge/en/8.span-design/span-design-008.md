# Handled Exceptions, Fallback Operations, and End-to-End Outcomes

An order placement request may call a primary inventory service, retry on timeout, and then fall back to a backup warehouse. The first call may fail, yet the overall operation still succeeds thanks to the fallback path. Looking only at the outermost span's status can cause operators to miss recovered dependency errors. Marking the entire trace as errored as soon as the first call fails misrepresents the outcome the user actually received.

Span design must distinguish **individual attempt outcomes**, **business operation outcomes**, and **end-to-end request outcomes**. A failed call's span can carry status `ERROR`; the surrounding business span can end normally if fallback succeeds. If all options fail, the business span must express the final error. This structure preserves incident details in traces while accurately reflecting the real-world outcome.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, examples use Java/Spring Boot applications to model retries, fallbacks, and handled exceptions. The goal is producing traces clear enough for investigation without turning a successful recovery into a false end-to-end error or losing track of dependency failures.

## 1. Three Outcome Levels to Observe

When a request has multiple steps and recovery mechanisms, distinguish three levels:

| Level | Scope | Question to answer | Example |
|---|---|---|---|
| Attempt | One call to a dependency | Did this specific call succeed? | Primary warehouse call timed out |
| Business operation | A unit of work that may involve multiple attempts | Did the work complete per business rules? | Backup warehouse reserved stock successfully |
| End-to-end request | Full handling of the request | What result did the caller ultimately receive? | API returned order with stock reserved |

A trace can have the following structure:

```mermaid
flowchart TD
    A[HTTP server span: POST /orders] --> B[Business span: order.submit]
    B --> C[Attempt span: inventory.reserve primary]
    B --> D[Attempt span: inventory.reserve backup]
    B --> E[Business event: fallback succeeded]
```

In this case, the primary warehouse span records the timeout and ends with `ERROR`. The backup warehouse span records success. The `order.submit` span does not necessarily have `ERROR`, because the business operation completed. The server span reflects the final HTTP result according to HTTP server instrumentation.

## 2. Choosing Span Boundaries by Operational Meaning

A span should represent a unit of work that can be explained when reading a trace. With retries and fallbacks, there should be one span for the surrounding business operation and one child span for each dependency call.

- **Business span:** describes overall intent, such as `inventory.reserve` or `order.submit`. It answers whether the operation completed after all recovery strategies.
- **Attempt span:** describes one specific call to a dependency, such as `inventory.reserve` with attributes `app.inventory.provider=primary` or `backup`.
- **Event:** marks a milestone inside the business span such as `inventory.fallback.started`, `inventory.fallback.succeeded`, or `inventory.retry.exhausted`.
- **Automatic server/client span:** represents HTTP or dependency library boundaries already instrumented by the agent. Do not create a manual span duplicating the same call if the agent already creates an appropriate span.

Span names should be stable and low-cardinality. Do not put order IDs, user IDs, exception messages, or URLs with dynamic data into span names. Values distinguishing attempts should go into bounded-value attributes, such as `app.inventory.provider=primary|backup` and `retry.attempt=1|2|3`.

## 3. Recording Errors on the Failed Attempt Span

When a dependency call actually fails, the span describing that call should record the exception and `ERROR` status. This preserves technical evidence even when the business layer catches the exception and continues with a fallback.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public Reservation reserveAt(
        String provider,
        InventoryGateway gateway,
        Order order) {
    Span attempt = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.CLIENT)
            .startSpan();

    try (Scope scope = attempt.makeCurrent()) {
        attempt.setAttribute("app.inventory.provider", provider);
        Reservation reservation = gateway.reserve(order);
        attempt.setAttribute("app.dependency.outcome", "success");
        return reservation;
    } catch (InventoryUnavailableException exception) {
        attempt.recordException(exception);
        attempt.setStatus(StatusCode.ERROR);
        attempt.setAttribute("app.dependency.outcome", "failure");
        throw exception;
    } finally {
        attempt.end();
    }
}
```

This example assumes `InventoryGateway` throws `InventoryUnavailableException` when the inventory service cannot fulfill the request. In real applications, HTTP client instrumentation can create client spans automatically; only add a manual span if you need an attempt boundary or custom semantics not captured by the automatic span.

`recordException()` records an exception event on the span. `setStatus(StatusCode.ERROR)` indicates the call failed. Avoid recording full exception messages if they might contain request bodies, tokens, personal data, or sensitive business data. Standardized exception types and error codes are usually more useful than arbitrary text.

## 4. Business Span Wrapping Retries and Fallbacks

The business span should cover the entire recovery strategy. If the primary warehouse fails but the backup warehouse succeeds, the first attempt span still carries an error; the business span can finish without marking `ERROR`.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public Reservation reserveWithFallback(Order order) {
    Span operation = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = operation.makeCurrent()) {
        try {
            Reservation result = reserveAt("primary", primaryGateway, order);
            operation.setAttribute("app.operation.outcome", "success");
            return result;
        } catch (InventoryUnavailableException primaryFailure) {
            operation.setAttribute("app.inventory.fallback.used", true);
            operation.addEvent("inventory.primary.failed",
                    Attributes.of(AttributeKey.stringKey("error.type"),
                            primaryFailure.getClass().getName()));

            try {
                Reservation result = reserveAt("backup", backupGateway, order);
                operation.addEvent("inventory.fallback.succeeded");
                operation.setAttribute("app.operation.outcome", "success");
                return result;
            } catch (InventoryUnavailableException fallbackFailure) {
                operation.setStatus(StatusCode.ERROR);
                operation.setAttribute("app.operation.outcome", "failure");
                operation.addEvent("inventory.fallback.failed",
                        Attributes.of(AttributeKey.stringKey("error.type"),
                                fallbackFailure.getClass().getName()));
                throw fallbackFailure;
            }
        }
    } finally {
        operation.end();
    }
}
```

In this example:

- The `primary` attempt span records the exception and ends with `ERROR`.
- Events on the business span show that fallback was triggered.
- The `backup` attempt span records the outcome of the fallback call.
- If backup succeeds, the business span records outcome `success` and is not marked `ERROR` just because primary failed.
- If backup also fails, the business span sets status `ERROR` and records an event with the final error type; detailed exceptions were already recorded on the attempt spans.

It is unnecessary to call `setStatus(StatusCode.OK)` when fallback succeeds. The default status `UNSET` is normally appropriate for an operation with no final error. Use business attributes such as `app.operation.outcome` or events to express recovery state if separate querying is required.

## 5. When Is an Exception Considered an Error?

Not every exception carries the same meaning. Classify according to the outcome of the unit of work that the span describes:

| Scenario | Attempt span | Business span | Reason |
|---|---|---|---|
| Primary times out, backup succeeds | `ERROR` | Does not need `ERROR` | One dependency failed, but the operation recovered |
| First retry fails, subsequent retry succeeds | Failed attempt has `ERROR`; successful attempt is normal | Does not need `ERROR` | Final outcome succeeded |
| All attempts fail | Failed attempts have `ERROR` | `ERROR` | Failed to complete the operation |
| Business validation validly rejects | Depends on span semantics and protocol conventions | Usually not treated as a system error | Rejection may be an expected business outcome |
| Unhandled programming error | Relevant span records exception and `ERROR` | Surrounding span also `ERROR` if operation fails | No recovery path |
| Serving stale cache per policy | Cache miss/refresh attempt can record event or appropriate status | Can be success or degraded | Result is still delivered, though data quality differs |

An exception caught and converted into a valid business outcome does not necessarily make the outermost span `ERROR`. Conversely, if an exception prevents the operation represented by a span from completing, record the error status at that level. Do not set status merely based on entering a `catch` block; set it based on the semantic outcome of the span.

For HTTP server spans, follow HTTP semantic conventions and framework instrumentation. Do not infer an HTTP error status merely because an internal exception occurred: a request can return success after a fallback. Server instrumentation typically knows the final response status and applies the appropriate HTTP rules.

## 6. Designing Retries as Bounded Attempts

Retries should have clear maximum attempts, wait intervals, and retry conditions. Traces need to show which attempts occurred, why retries happened, and the final outcome.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public Result callWithRetry(Request request) {
    Span operation = tracer.spanBuilder("partner.call")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = operation.makeCurrent()) {
        for (int attemptNumber = 1; attemptNumber <= 3; attemptNumber++) {
            try {
                return callPartnerAttempt(request, attemptNumber);
            } catch (RetryablePartnerException exception) {
                operation.addEvent("partner.attempt.failed",
                        Attributes.of(
                                AttributeKey.longKey("retry.attempt"),
                                (long) attemptNumber));

                if (attemptNumber == 3) {
                    operation.setStatus(StatusCode.ERROR);
                    operation.addEvent("partner.retry.exhausted",
                            Attributes.of(
                                    AttributeKey.stringKey("error.type"),
                                    exception.getClass().getName()));
                    throw exception;
                }

                backoffBeforeRetry(attemptNumber);
            }
        }

        throw new IllegalStateException("Retry loop ended unexpectedly");
    } finally {
        operation.end();
    }
}
```

`callPartnerAttempt()` should create a child span per call if individual attempts need independent investigation. The parent span `partner.call` describes the entire retry sequence. Avoid recording only a single span wrapping three calls if you need to identify which attempt timed out or returned an error.

Attempt count is a small, bounded value and can be used as an attribute if needed. Do not put request IDs or exception messages into metric labels. With large or unbounded retry counts, traces can bloat and obscure the root cause; limit retries and consider recording only operationally meaningful attempts.

## 7. Recording Fallbacks and Degraded Outcomes

A fallback does not always return a result fully equivalent to the primary path. For instance, an application might return stale cached data when the database is temporarily unreachable. The request can complete per policy, yet the outcome is degraded.

In such cases, explicitly record:

- Whether fallback was triggered.
- The fallback type used, from a bounded set of values.
- The final outcome as `success`, `degraded`, or `failure` per internal convention.
- Whether data is stale or missing important fields, if that information is safe and helpful.

Example:

```java
operation.setAttribute("app.fallback.used", true);
operation.setAttribute("app.fallback.strategy", "stale-cache");
operation.setAttribute("app.operation.outcome", "degraded");
operation.addEvent("response.served_from_stale_cache");
```

If a degraded result is still an acceptable response under the API contract, you do not necessarily have to mark the span `ERROR`. Use status to indicate operation failure per span semantics, and attributes/events to express quality or the chosen execution path. If `degraded` equates to violating business requirements or failing to fulfill the request, mark the error on the span representing that outcome.

## 8. Naming Spans and Attributes for Retries/Fallbacks

A consistent convention aids querying and comparing recoveries:

| Information | Example | Usage |
|---|---|---|
| Span name | `inventory.reserve` | Keep stable between primary and backup |
| Provider | `app.inventory.provider=primary` | Distinguish call target using a small value set |
| Attempt | `retry.attempt=2` | Bounded attempt count |
| Fallback used | `app.inventory.fallback.used=true` | Indicates execution path switched |
| Outcome | `app.operation.outcome=success` | Final result of the operation |
| Error type | `error.type=TimeoutException` | Classify errors using a stable type name |
| Event | `inventory.fallback.succeeded` | Record key recovery milestone |

Prefer OpenTelemetry semantic conventions for technical attributes such as HTTP, RPC, database, and error. For custom attributes, use an application namespace such as `app.inventory.*`. Do not embed provider names or attempt numbers in span names when attributes can group the data; high-cardinality span names hinder aggregation.

## 9. Avoiding Duplicate Exceptions or Data Leaks

An exception can pass through multiple `catch` layers. If every layer records the same exception on parent spans, the trace gets cluttered with identical events and obscures where the failure originated.

Choose the span responsible for each actual failure:

- The attempt span records the dependency call's exception.
- The business span marks `ERROR` and records a summary event/error code if the entire operation fails. Only call `recordException()` on this span if the exception was not already recorded on any attempt span and the business span is responsible for recording it.
- The end-to-end span records an error only if the request actually failed under its semantics; server instrumentation can record response status and exceptions automatically.
- Layers that merely rethrow exceptions do not need to repeat `recordException()` if they add no new context.

Never record verbatim exception messages if they might contain SQL, full URLs, headers, tokens, personal data, or request bodies. Use exception types, standardized error codes, and low-cardinality attributes. Check both exception events and logs since the same data may be emitted across both signals.

## 10. Reading a Trace with a Fallback

Suppose a trace for `POST /orders` shows:

| Span | Duration | Status | Meaning |
|---|---:|---|---|
| `HTTP POST /orders` | 850 ms | Per HTTP response | Entire request |
| `order.submit` | 820 ms | `UNSET` | Operation completed |
| `inventory.reserve` provider=`primary` | 300 ms | `ERROR` | Primary call timed out |
| `inventory.reserve` provider=`backup` | 410 ms | `UNSET` | Backup call succeeded |

When reading the trace, do not conclude the request failed solely because a child span has `ERROR`. Inspect the business span, the subsequent attempt span, the fallback event, and the HTTP response. If `order.submit` completed successfully and the server returned a success response, this is a recovered request that experienced an issue in the primary dependency.

If both attempts had `ERROR`, the `order.submit` span must also reflect failure. If the server returns an error response, the server span reflects the HTTP outcome per the corresponding convention. The trace then provides enough information to separate the initial dependency failure, the recovery attempt, and the final root cause.

## 11. Supplementary Metrics for Recovery Rates

Traces help investigate individual requests; metrics show whether fallbacks are happening frequently. You can record aggregate metrics such as:

- `app.inventory.fallback.count`: number of times fallback was used.
- `app.inventory.attempt.duration`: duration of a single dependency call.
- `app.inventory.operation.duration`: duration of the full operation after retries/fallbacks.
- `app.inventory.operation.failures`: number of final operation failures.

Metrics need low-cardinality dimensions such as `provider`, `outcome`, or `environment`. Do not use order IDs, trace IDs, or exception messages as metric attributes. Ensure metrics counting final operations stay separate from attempt counts; merging the two distorts error rates and throughput.

If the backend supports exemplars, fallback or duration metrics can link to sample traces. When fallback rates spike, operators can open a representative trace to see primary timeouts, backup latency, and final outcomes.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Marking the business span `ERROR` immediately when primary fails | Trace looks like the request failed even though fallback succeeded | Mark the error on the attempt; evaluate parent span status from the final outcome |
| Recording only the outermost span | Cannot tell which dependency failed or how many retries happened | Create child spans for each meaningful attempt |
| Swallowing exceptions without recording anything | Loses evidence of recovered failures | Record exception/status on the attempt span and fallback event on the parent span |
| Recording the same exception at every layer | Trace has duplicate events | Assign responsibility per failure boundary |
| Span name containing IDs or exception messages | High cardinality and difficult grouping | Use stable names and bounded-value attributes |
| Unbounded retries | Trace bloats, requests hang, resources exhaust | Bound attempt count, timeouts, and backoff |
| Treating every exception as a business failure | Valid rejections or acceptable fallbacks get misclassified | Evaluate based on the unit of work's outcome |
| Recording full exception messages | May expose sensitive data | Record standardized error types/codes and filter data |

## 13. Pre-Release Verification Process

1. Pick a business flow with retries or fallbacks, such as reserving stock at a primary warehouse then falling back to backup.
2. Define the wrapping business span and attempt spans for each call.
3. Simulate primary failure with backup success; verify the primary attempt has `ERROR`, the fallback event appears, and the business span is not marked as a final error.
4. Simulate all attempts failing; verify the business span has status `ERROR` and a summary event/error code, while detailed exceptions are recorded on attempt spans.
5. Verify the HTTP response or message outcome reflects the request's actual result.
6. Verify span names are stable, attributes contain no sensitive data, and cardinality is controlled.
7. Cross-check metrics for fallback count, attempt count, and final operation failures.
8. Confirm the Java Agent does not create spans duplicating manual attempt spans.

With `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, this design lets traces reflect both incidents and resilience. Attempt spans capture individual dependency failures; business spans show whether the final operation completed; server or outermost spans reflect the request outcome. Separating these levels accurately enables operators to see that a request succeeded via fallback while still detecting a degrading dependency.

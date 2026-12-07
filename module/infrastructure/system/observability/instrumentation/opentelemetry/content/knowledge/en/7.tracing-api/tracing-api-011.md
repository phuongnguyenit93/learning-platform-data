# Ending Spans on Success or Failure Branches

In OpenTelemetry, a span describes an operation with a start time and an end time. After calling startSpan(), the application must end the span when the operation is considered complete, regardless of whether the operation returns successfully, throws an exception, or is cancelled. If you forget to call end(), span data may not be exported, durations will be inaccurate, or traces may appear as if an operation is still running.

In Java/Spring Boot applications, the safest and easiest-to-verify pattern is placing span.end() in a finally block. If the span was activated as the current Context, let Scope close before ending the span. When an operation fails, record the exception and set the appropriate error status before calling end(). This lesson covers the span lifecycle across success, failure, retry, and asynchronous branches, while distinguishing recordException(), setStatus(), and end().

## Basic lifecycle of a span

A manual span typically goes through these steps:

1. Create a SpanBuilder from a Tracer.
2. Call startSpan() to begin timing the operation.
3. If inner calls need to inherit Context, call makeCurrent() and hold Scope within the proper region.
4. Record attributes, events, or exceptions when relevant details are available.
5. Call end() when the operation actually finishes.

~~~mermaid
flowchart TD
    A["Create SpanBuilder"] --> B["startSpan()"]
    B --> C["makeCurrent() if needed"]
    C --> D["Execute operation"]
    D --> E{"Outcome"}
    E -->|"Success"| F["Close Scope"]
    E -->|"Failure"| G["recordException() and setStatus(ERROR)"]
    G --> F
    F --> H["span.end() in finally"]
    H --> I["Span complete"]
~~~

startSpan() and makeCurrent() have distinct roles. startSpan() creates the span and starts timing; it does not automatically place the span into the current Context. makeCurrent() activates the span in Context and returns a Scope to restore the previous Context when Scope closes. end() marks the span complete and finalizes the end timestamp.

Not every span needs makeCurrent(). If you only record an isolated event and no child calls need to inherit Context, you can create the span, execute the operation, and end the span. However, for business processing that typically calls databases, HTTP clients, or child spans, activating the span in a Scope lets underlying instrumentation connect the trace properly.

## Ending spans with finally

The basic example below guarantees the span ends whether the method returns normally or throws an exception:

~~~java
public OrderResult processOrder(Order order) throws Exception {
    Span span = tracer.spanBuilder("process-order").startSpan();

    try (Scope scope = span.makeCurrent()) {
        return orderService.process(order);
    } catch (Exception error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "Order processing failed");
        throw error;
    } finally {
        span.end();
    }
}
~~~

Java closes resources in try-with-resources before entering catch or finally. Therefore, Scope closes and the previous Context is restored before span.end() runs. If an exception occurs, catch records the error and rethrows it for the calling layer to handle; finally still executes.

Placing end() in finally avoids calling it in every individual return, catch, or if branch. If you call end() separately in success and error branches, a newly added branch later can easily forget to end the span or accidentally call end multiple times.

When a method has multiple exit points, the same rule holds:

~~~java
Span span = tracer.spanBuilder("validate-payment").startSpan();
try (Scope scope = span.makeCurrent()) {
    if (payment == null) {
        return ValidationResult.invalid("missing payment");
    }
    if (!payment.isSupported()) {
        return ValidationResult.invalid("unsupported payment");
    }
    return ValidationResult.valid();
} finally {
    span.end();
}
~~~

In this example, both return branches pass through finally. If an invalid result is an expected business outcome, you do not necessarily have to set span status to ERROR; distinguish valid business outcomes from technical errors that prevented the operation from completing.

## Distinguishing recordException(), setStatus(), and end()

These three operations complement rather than replace one another:

| API | Effect | What it does not do automatically |
|---|---|---|
| recordException(error) | Records an exception event on the span, usually with exception type, message, and stack trace per conventions | Does not automatically set span status to ERROR; does not end the span |
| setStatus(StatusCode.ERROR, description) | Marks the operation represented by the span as failed | Does not automatically record an exception event; does not end the span |
| end() | Marks the span complete and locks the end timestamp | Does not infer failure cause; does not automatically record exceptions |

Therefore, when an exception indicates a real failure of the operation, you usually need both recordException() and setStatus(ERROR), followed by ending the span in finally.

~~~java
try {
    chargeCard();
} catch (PaymentGatewayException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Payment gateway call failed");
    throw error;
} finally {
    span.end();
}
~~~

There is no need to call setStatus(StatusCode.OK) on every success branch. The default status UNSET is usually appropriate when no error needs to be marked. Set OK only when the application has a clear reason to affirm success under the span's contract. Once a span carries ERROR status, do not overwrite it with OK in an outer layer merely because the exception was caught.

recordException() typically writes detailed data into an event named exception. Keep in mind that exception messages and stack traces may contain sensitive data, internal paths, or request data. Apply appropriate filtering and data protection policies before exporting telemetry.

## Distinguishing technical errors from business outcomes

Not every unsuccessful branch from a user's perspective is an error on the span:

- A request rejected due to invalid input data can be an expected business outcome.
- A transaction declined by a limit rule can be represented by a business attribute or event, depending on your system's semantic conventions.
- Timeouts calling a payment gateway, database connection failures, or unexpected exceptions are typically technical failures of the operation and may require ERROR status.
- A failed attempt followed by a successful retry can leave the attempt span marked ERROR while the overall business span finishes successfully.

Setting status should be based on the semantics of the operation described by the span and the Semantic Conventions applicable to that span kind. Do not set ERROR solely because an HTTP value is outside 2xx if instrumentation or protocol conventions define a clearer rule; likewise, do not ignore a technical failure just because the application turned it into a handleable response.

## Handling exceptions without losing the original error

If the current layer only adds telemetry and rethrows the exception, use throw error to preserve the original error:

~~~java
Span span = tracer.spanBuilder("load-customer").startSpan();
try (Scope scope = span.makeCurrent()) {
    return customerRepository.load(customerId);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Customer lookup failed");
    throw error;
} finally {
    span.end();
}
~~~

Avoid catching an exception and only logging without propagating the error result to the caller if the method contract requires exceptions to propagate. If the application can recover, clearly express the recovered outcome. You can record an event for the failed attempt, while the span wrapping the overall operation should only carry ERROR if the overall operation genuinely failed.

For checked exceptions, declare appropriate throws clauses or translate to a domain exception per application rules. For JVM Errors, finally still executes in standard Java execution flow so the span is ended; avoid catching all Throwables solely to record telemetry if doing so alters the application's critical error-handling policy.

## Retries: attempt spans and overall spans

When an operation includes retries, distinguish the span wrapping the overall business operation from the spans of individual external call attempts. For example, a payment might retry when the gateway temporarily fails to respond:

~~~java
Span operation = tracer.spanBuilder("authorize-payment").startSpan();
try (Scope operationScope = operation.makeCurrent()) {
    for (int attempt = 1; attempt <= 3; attempt++) {
        Span attemptSpan = tracer.spanBuilder("payment-attempt").startSpan();
        try (Scope attemptScope = attemptSpan.makeCurrent()) {
            return paymentGateway.authorize();
        } catch (TransientGatewayException error) {
            attemptSpan.recordException(error);
            attemptSpan.setStatus(StatusCode.ERROR, "Payment attempt failed");
            if (attempt == 3) {
                operation.recordException(error);
                operation.setStatus(StatusCode.ERROR, "All payment attempts failed");
                throw error;
            }
        } catch (RuntimeException error) {
            operation.recordException(error);
            operation.setStatus(StatusCode.ERROR, "Payment operation failed");
            throw error;
        } finally {
            attemptSpan.end();
        }
    }
    throw new IllegalStateException("Unreachable retry state");
} finally {
    operation.end();
}
~~~

Each attempt span ends in finally, even when the attempt fails. The operation span only carries ERROR when attempts are exhausted and the payment operation actually fails. If a later attempt succeeds, the operation span finishes normally while earlier attempt spans still show the recovered errors.

In real applications, add backoff, retryable error classification, timeouts, and idempotency policies. Do not retry every exception, as that can create duplicate transactions or increase system load.

## Ending spans in asynchronous processing

With CompletionStage or CompletableFuture, the method initiating the task may return before the work completes. Calling end() immediately after receiving the future ends the span too early and fails to cover the actual execution duration.

Keep the span open until the completion callback finishes, while restoring Context inside the callback:

~~~java
public CompletionStage<PaymentResult> authorizeAsync() {
    Span span = tracer.spanBuilder("authorize-payment").startSpan();
    Context parentContext = Context.current();
    Context spanContext = span.storeInContext(parentContext);

    CompletionStage<PaymentResult> stage;
    try (Scope scope = span.makeCurrent()) {
        stage = paymentClient.authorizeAsync();
    } catch (RuntimeException | Error error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "Could not start payment request");
        span.end();
        throw error;
    }

    return stage.whenComplete((result, failure) -> {
        try (Scope scope = spanContext.makeCurrent()) {
            if (failure != null) {
                Throwable cause = failure instanceof CompletionException
                    && failure.getCause() != null
                    ? failure.getCause()
                    : failure;
                span.recordException(cause);
                span.setStatus(StatusCode.ERROR, "Payment request failed");
            }
        } finally {
            span.end();
        }
    });
}
~~~

This snippet illustrates a task returning a CompletionStage; imports and PaymentResult type depend on the application. The first Scope activates the span while initiating the async call so client instrumentation can capture Context. spanContext is retained so the callback reactivates the right Context when running on another thread. finally in the callback guarantees the span ends when the stage completes, whether the callback receives a result or an exception.

If authorizeAsync() throws a synchronous exception before returning a stage, the catch branch records the error and ends the span immediately. For a cancelled stage, the callback may receive CancellationException; decide status according to what cancellation means in business logic. An intentional caller-initiated cancellation may be an expected control outcome, whereas cancellation due to timeout or system error may be a failure needing ERROR status.

Do not keep Scope open while waiting for the future to complete. Scope is the Context activation window on the current thread; close it right after registering the callback, then reactivate Context inside the callback. This prevents Context leaks to other tasks in the thread pool.

## Ending nested spans in the right order

In a span tree, child spans normally end before their parent span because the child operation lies within the parent operation's execution time. Use try-with-resources for Scope and separate finally blocks for each span:

~~~java
Span parent = tracer.spanBuilder("create-order").startSpan();
try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("reserve-stock").startSpan();
    try (Scope childScope = child.makeCurrent()) {
        inventoryService.reserve();
    } catch (RuntimeException error) {
        child.recordException(error);
        child.setStatus(StatusCode.ERROR, "Stock reservation failed");
        throw error;
    } finally {
        child.end();
    }
} catch (RuntimeException error) {
    parent.recordException(error);
    parent.setStatus(StatusCode.ERROR, "Order creation failed");
    throw error;
} finally {
    parent.end();
}
~~~

If the child span fails and the exception propagates up, both child and parent end. The child records the failure on the reserve operation; the parent records the failure on the entire order creation operation. If the parent catches the error and recovers successfully, the parent may not need ERROR status, while the child keeps the failure record of the sub-operation.

## Do not end spans too early or too late

Common lifecycle mistakes include:

- Calling end() immediately after startSpan() before business work runs.
- Calling end() only on the success branch, forgetting exception or early-return branches.
- Calling end() in both catch and finally, making lifecycle harder to control.
- Closing Scope but forgetting end(), restoring Context while leaving the span unfinished.
- Calling end() before asynchronous callbacks complete.
- Keeping Scope open across waits or transferring it to another thread.
- Recording exceptions after the span has already ended.

A span should end at the boundary of the operation it describes. If a span represents the full request, end it when request handling finishes. If a span represents a single database call, end it right when the database call completes, rather than stretching it to the end of the request.

## Testing success and failure branches

A span lifecycle test should verify at least:

| Scenario | Expectation |
|---|---|
| Operation succeeds | Span has valid start/end times; no error exception event |
| Operation throws exception | Span still ends; exception event recorded; status is ERROR if error fails the operation |
| Multiple return branches | All branches pass through finally and span ends |
| Recovered error | Attempt span records error; overall span reflects final result |
| Future completes successfully | Span ends only after callback finishes |
| Future completes exceptionally | Span records cause and ends inside callback |
| Future cancelled | Span ends and status reflects application cancellation policy |
| Nested spans | Child span ends before parent span; Context restored in order |

You can use InMemorySpanExporter with the test SDK to retrieve SpanData and verify span name, start/end timestamps, status, events, and parent span ID. For exception tests, do not only assert that the exception is thrown; verify the span still appears in the exporter after end() and contains the expected event/status. For async tests, complete the future with both a result and an exception to confirm the callback always ends the span.

## Implementation checklist in Java/Spring Boot

- Every manual span that called startSpan() has a clear ending point.
- span.end() resides in finally or the corresponding completion callback.
- Scope is closed via try-with-resources and closes before the span ends.
- When a technical error fails an operation, recordException() is called and appropriate ERROR status is set.
- Do not mark every expected business outcome as ERROR.
- Do not mechanically set OK after an inner layer recorded ERROR.
- Attempt spans and overall spans accurately reflect retry outcomes.
- Asynchronous spans end only when work genuinely finishes or is cancelled.
- Async callbacks reactivate the appropriate Context and do not hold Scope across threads.
- Exception events do not expose sensitive data in messages or stack traces.
- Test success, exception, cancellation, retry, and early return branches.
- Do not create manual spans duplicating spans already automatically created by the Java Agent or Spring Boot instrumentation.

finally is a reliable end point for synchronous spans because it runs after both return and exception branches. For asynchronous tasks, the end point must be inside the callback signaling work completion. Use recordException() to capture the cause, setStatus(ERROR) to express operation failure, and end() to finalize the span lifecycle. When these three responsibilities are placed properly, traces reflect execution duration and outcomes far more accurately, even across multiple error paths, retries, or callbacks.

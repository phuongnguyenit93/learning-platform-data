# Retries: Distinguishing Logical Operations from Individual Attempts

When an application calls an external service, an operation may be executed multiple times due to timeouts, network errors, or transient responses. In traces, you must distinguish the **logical operation** requested by the user or business logic from **each individual attempt** actually sent out.

A logical operation is typically represented by one span encompassing the entire retry process. Each outbound call can have its own span, usually created automatically by HTTP client instrumentation. Individual attempts are child spans of the same logical span. This design reveals total business duration, attempt count, wait time between attempts, and which attempt succeeded or failed.

## 1. Why Distinguish Logical Operations from Attempts?

Suppose `order-service` needs to call `payment-service` to authorize a payment. The first call times out, the second receives a transient response, and the third succeeds.

From a business perspective, the system performed **one payment operation**. From a technical perspective, the application made **three calls**.

If you create only one span for the whole operation, operators know the total duration but struggle to identify which attempt failed. If you create only one span per call without a wrapping logical span, operators struggle to see that those attempts belong to the same business request.

Recommended model:

- Logical span: `payment.authorize`, spanning all retries and backoff.
- Attempt span: one span per actual service call, typically an HTTP client span created by the agent.
- Retry event: records retry decisions and wait times on the logical span when needed.

```mermaid
flowchart TD
    A[order.submit] --> B[payment.authorize - logical operation]
    B --> C[Attempt 1 - HTTP client span]
    B --> D[Attempt 2 - HTTP client span]
    B --> E[Attempt 3 - HTTP client span]
    B --> F[retry scheduled events and backoff]
```

The logical span answers "how long did the payment operation take in total?". Each attempt span answers "which call timed out or returned an error?". Retry events explain why the application kept trying and how long it waited.

## 2. Parent-Child Structure in Traces

A logical span typically has kind `INTERNAL` because it describes an internal application process. Actual HTTP calls are typically represented by spans of kind `CLIENT` created by HTTP client instrumentation.

```mermaid
flowchart TD
    A[HTTP server span: POST /orders] --> B[INTERNAL: payment.authorize]
    B --> C[CLIENT: POST payment - attempt 1]
    B --> D[CLIENT: POST payment - attempt 2]
    B --> E[CLIENT: POST payment - attempt 3]
```

Attempt spans are siblings sharing the logical span as their parent. Do not make attempt 2 a child of attempt 1, because the second attempt is not work executed inside the first call. They are separate executions of the same logical operation.

If the agent already automatically creates an HTTP client span for each call, those spans are the representation of each attempt. There is no need to create another manual span around the same call just to duplicate timing.

## 3. Logical Span Covers the Entire Retry Process

The logical span starts before the first attempt and ends only when:

- An attempt succeeds.
- The retry policy exhausts its allowed attempts.
- The overall deadline or timeout expires.
- The task is canceled or encounters a non-retryable error.

The logical span's duration includes the processing time of the attempts plus the backoff wait between them. This is the time the caller actually waits for the business result.

Summary attributes can be attached to the logical span:

| Illustrative attribute | Meaning |
| --- | --- |
| `app.retry.max_attempts` | Maximum attempts allowed by policy |
| `app.retry.attempt_count` | Actual number of attempts executed |
| `app.retry.outcome` | Final outcome, e.g. `success` or `exhausted` |
| `app.retry.policy` | Retry policy name if needed for analysis |
| `app.retry.reason` | Category of cause leading to last retry or failure outcome |

These are custom application attributes, not universal semantic convention names for every system. Use your own namespace and keep data types consistent.

Do not put attempt numbers into span names. Span names must stay stable so data can be grouped; attempt indices belong in attributes or events.

## 4. Spans for Each Attempt

Each actual call should have its own span when detailed timing and outcome visibility for that call is needed.

With an HTTP client instrumented by the OpenTelemetry Java agent, each call to the client method usually creates a client span. A retry loop calling the client multiple times will thus create multiple client spans under the active logical span.

An attempt span can provide:

- Start and end times of the call.
- Call target and HTTP method.
- Response status code if received.
- Connection error or timeout if the call failed.
- Resend count if instrumentation supports the corresponding semantic convention attribute.

For HTTP, semantic conventions define `http.request.resend_count` to describe how many times a request was resent when supported by instrumentation. Check your instrumentation version and schema. If you need business-level attempt numbering, add a custom attribute like `app.retry.attempt`; avoid overwriting standard attributes with different semantics.

## 5. Recording Backoff Intervals

Backoff is the wait interval between two attempts. This wait falls within the logical span's duration but outside the execution time of HTTP client spans.

Normally, there is no need to create a separate span for each short sleep. You can record an event on the logical span when deciding to retry:

```java
span.addEvent(
    "retry.scheduled",
    Attributes.of(
        AttributeKey.longKey("app.retry.next_attempt"), 2L,
        AttributeKey.longKey("app.retry.delay_ms"), 250L,
        AttributeKey.stringKey("app.retry.reason"), "timeout"
    )
);
```

The event shows the next attempt is number 2, the system plans to wait 250 ms, and the reason is a timeout. An event is not a new span and has no standalone duration.

Only create a span for backoff if the wait is an activity requiring separate measurement, involves substantial logic, or can be delayed by a scheduler/queue. If each retry waits only tens of milliseconds, an event is usually enough to explain the timeline.

## 6. Attempt Errors and the Logical Operation's Outcome

A failed attempt does not mean the logical operation ultimately failed. For instance, attempt 1 times out, but attempt 3 succeeds.

| Component | Outcome in example |
| --- | --- |
| Attempt 1 | Failed due to timeout |
| Attempt 2 | Failed due to transient error |
| Attempt 3 | Succeeded |
| Logical span | Succeeded after 3 attempts |

A failed attempt span should reflect the error of that specific call. If HTTP instrumentation manages the span, instrumentation typically records status and exceptions per its rules.

The logical span should be marked `ERROR` only when the overall logical operation fails, is canceled, or exceeds its deadline. If retries succeed, do not mark the logical span as errored just because an earlier attempt failed. You can record retry events to preserve the intermediate failure history.

When attempts are exhausted, the logical span can record the final exception and set status `ERROR`. There is no need to record the same exception multiple times on the logical span if attempt spans already hold full details.

## 7. Java Example: One Logical Operation Making Multiple HTTP Calls

The following example creates a logical span `payment.authorize`. Each call to `paymentClient.authorize(...)` goes through an agent-instrumented HTTP client, so client instrumentation creates attempt spans. Application code does not create extra manual spans per HTTP call.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

import java.time.Duration;

public class PaymentService {
    private final Tracer tracer;
    private final PaymentClient paymentClient;
    private final int maxAttempts;

    public PaymentService(
            Tracer tracer,
            PaymentClient paymentClient,
            int maxAttempts) {
        this.tracer = tracer;
        this.paymentClient = paymentClient;
        this.maxAttempts = maxAttempts;
    }

    public PaymentResult authorize(PaymentCommand command) {
        Span operation = tracer.spanBuilder("payment.authorize")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        int attempts = 0;

        try (Scope scope = operation.makeCurrent()) {
            operation.setAttribute("app.retry.max_attempts", maxAttempts);

            while (attempts < maxAttempts) {
                attempts++;

                try {
                    // HTTP client instrumentation creates a span for the actual call.
                    PaymentResult result = paymentClient.authorize(command);

                    operation.setAttribute("app.retry.attempt_count", attempts);
                    operation.setAttribute("app.retry.outcome", "success");
                    return result;
                } catch (TransientPaymentException error) {
                    if (attempts >= maxAttempts) {
                        operation.setAttribute("app.retry.attempt_count", attempts);
                        operation.setAttribute("app.retry.outcome", "exhausted");
                        operation.recordException(error);
                        operation.setStatus(StatusCode.ERROR);
                        throw error;
                    }

                    Duration delay = backoffFor(attempts);

                    operation.addEvent(
                        "retry.scheduled",
                        Attributes.of(
                            AttributeKey.longKey("app.retry.next_attempt"),
                            (long) attempts + 1,
                            AttributeKey.longKey("app.retry.delay_ms"),
                            delay.toMillis(),
                            AttributeKey.stringKey("app.retry.reason"),
                            "transient_failure"
                        )
                    );

                    try {
                        Thread.sleep(delay.toMillis());
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        operation.setAttribute("app.retry.attempt_count", attempts);
                        operation.setAttribute("app.retry.outcome", "interrupted");
                        operation.recordException(interrupted);
                        operation.setStatus(StatusCode.ERROR);
                        throw new IllegalStateException(
                            "Payment retry interrupted",
                            interrupted
                        );
                    }
                } catch (RuntimeException error) {
                    operation.setAttribute("app.retry.attempt_count", attempts);
                    operation.setAttribute("app.retry.outcome", "failed");
                    operation.recordException(error);
                    operation.setStatus(StatusCode.ERROR);
                    throw error;
                }
            }

            throw new IllegalStateException("No payment attempt was executed");
        } finally {
            operation.end();
        }
    }

    private Duration backoffFor(int attempt) {
        // Illustrative example; production should cap duration and add jitter.
        return Duration.ofMillis(100L * attempt);
    }
}
```

The example focuses on placing the logical span and retry events. In real applications:

- `maxAttempts` must be at least 1.
- `TransientPaymentException` is a business exception type (e.g., extending `RuntimeException`) representing only retryable errors.
- `backoffFor` should use capped exponential backoff with jitter.
- An overall deadline should be enforced so total retry time does not exceed what the caller accepts.
- If an executor or asynchronous client is used, ensure `Context` is properly propagated and the logical span only ends when the operation finishes.

The logical span stays active throughout the loop. Each time the HTTP client sends a request, it creates a child client span. When the HTTP call finishes, the client span closes; the logical span's `Context` is restored before backoff or the next attempt.

## 8. When Should You Create Attempt Spans Manually?

If the operation inside each attempt is not instrumented by the agent or a library, the application can create a dedicated span for the attempt. For example, an internal client calling a custom transport with no OpenTelemetry instrumentation.

```java
Span attemptSpan = tracer.spanBuilder("payment.authorize")
    .setSpanKind(SpanKind.CLIENT)
    .startSpan();

try (Scope attemptScope = attemptSpan.makeCurrent()) {
    attemptSpan.setAttribute("app.retry.attempt", attemptNumber);
    return customTransport.send(command);
} catch (RuntimeException error) {
    attemptSpan.recordException(error);
    attemptSpan.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    attemptSpan.end();
}
```

This span represents an outbound call to an external system, so use `CLIENT` when the semantics are genuinely a client operation. If the attempt is only an internal computation step, use `INTERNAL`.

Do not manually create an attempt span if the same operation already has an automatic client span. If you want to add attempt numbers to automatic spans, check instrumentation enrichment capabilities or add events/attributes to the logical span instead of creating a duplicate span.

## 9. Stable Span Names and Attributes

Span names should describe the operation, not the execution count:

| Recommended | Avoid |
| --- | --- |
| `payment.authorize` | `payment.authorize.attempt-1` |
| `POST payment-service` | `POST payment-service retry-3` |
| `inventory.reserve` | `inventory.reserve.order-12345` |

Attempt indices belong in attributes or events. Span names containing ordinal numbers or dynamic IDs increase the number of distinct names and hinder queries and dashboard grouping.

Some attributes to consider:

| Attribute | Where to attach | Notes |
| --- | --- | --- |
| `app.retry.attempt` | Manually created attempt span | Attempt index |
| `app.retry.attempt_count` | Logical span | Total attempts executed |
| `app.retry.max_attempts` | Logical span | Policy limit |
| `app.retry.outcome` | Logical span | Final outcome |
| `app.retry.delay_ms` | Retry event | Scheduled backoff interval |
| `http.request.resend_count` | HTTP client span | Use when instrumentation supports this semantic convention |

The `app.retry.*` attributes are custom examples. Only add what has diagnostic value; avoid putting payloads, tokens, payment details, or user identifiers into telemetry.

## 10. Retries and Sampling

Sampling may cause some traces not to be recorded or exported. With parent-based sampling, child spans generally follow the sampling decision of the parent logical span. This keeps the trace structure consistent.

If you need to analyze retries, configure sampling at the trace level so that when a trace is selected, the logical span and attempts can be viewed together. Avoid keeping isolated attempt spans without the logical span, as that makes it hard to tell they belong to the same business operation.

Under high load, tail sampling at the Collector can retain traces with final errors or high duration. However, the Collector must receive all spans of the same trace to decide; distributed architectures require consistent trace-based routing.

Sampling is no substitute for bounding retry counts. A retry storm can still overload downstream services even when only a fraction of traces are stored.

## 11. Operational Principles for Retries

Good span design should reflect the retry policy accurately. Several operational principles directly affect observability data:

- Retry only errors likely to be transient; authentication failures or invalid input should normally not be retried.
- Cap attempt counts and total deadlines.
- Use exponential backoff with jitter to avoid synchronized retries across instances.
- For non-idempotent operations, use idempotency keys or safeguards to prevent duplicate side effects.
- Record actual attempt counts and final outcomes.
- Distinguish per-attempt timeouts from the overall operation deadline.
- Avoid logging the same error at every layer if attempt spans already provide the needed details.

When retries are configured at multiple layers (such as HTTP client, service, and gateway), total calls can grow exponentially. Traces should help reveal nested retries by exposing multiple layers of spans and attributes. Designate a single primary retry layer per operation whenever possible.

## 12. Common Retry Span Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only spans per attempt, no logical span | Hard to see attempts belong to the same business action | Create a logical span wrapping the retry loop |
| Only one span for all retries | Cannot tell which outbound call failed | Use automatic client spans or separate attempt spans |
| Attempt 2 as child of attempt 1 | Trace relationship contradicts sequential retry flow | Make attempts sibling children of the logical span |
| Manual span duplicating HTTP client span | Trace has two spans describing the same request | Rely on agent-created spans |
| Marking logical span `ERROR` after intermediate failure despite successful retry | Trace misrepresents the business outcome | Only set `ERROR` when the final operation fails |
| Recording every error repeatedly on the logical span | Duplicate, noisy error data | Record details on attempts; record final outcome on logical span |
| Span names containing attempt numbers or request IDs | High-cardinality names, hard to aggregate | Use stable names and put attempt counts in attributes |
| Not recording backoff | Hard to explain why logical span exceeds sum of HTTP calls | Record retry events and delays |
| Infinite retries or no deadline | Logical span grows long and causes cascading load | Bound attempts, backoff, and deadlines |

## 13. Verifying Traces After Implementation

Use a test request that triggers at least one controlled retry. The expected trace should contain:

1. One server span for the incoming service request.
2. One logical span for the retried operation.
3. Multiple sibling client spans under the logical span if the HTTP client is instrumented.
4. Retry events on the logical span between attempts.
5. Final outcome accurately reflecting success or failure.
6. Logical span duration encompassing backoff intervals.

Additionally verify:

- Attempt spans have individual timings and statuses.
- Parent-child relationships are accurate.
- The logical span is not marked errored if the final retry succeeds.
- Actual attempt count does not exceed the configured limit.
- No duplicate spans exist for the same HTTP request.
- Attributes contain no sensitive data or uncontrolled cardinality.

## 14. Retry Span Design Checklist

- [ ] Create one logical span wrapping the entire retry operation.
- [ ] Place actual attempts as sibling child spans.
- [ ] Leverage HTTP client instrumentation for attempt spans when already present.
- [ ] Manually create attempt spans only for uninstrumented operations.
- [ ] Record retry decisions and backoff via events when needed.
- [ ] Keep span names stable without attempt numbers.
- [ ] Use attributes to record attempt counts and aggregate outcomes.
- [ ] Distinguish attempt errors from the final outcome of the logical operation.
- [ ] Set `ERROR` status on the logical span only when the final operation fails.
- [ ] Bound attempts, backoff, and deadlines.
- [ ] Ensure idempotency for operations with side effects.
- [ ] Check traces for duplicate spans or broken parent-child relationships.

By distinguishing logical operations from individual attempts, traces reveal both the overall request experience and the technical cause of each call. A logical span wraps the retry process, client spans describe each actual request, and retry events explain wait periods. This model enables Java/Spring Boot teams to accurately pinpoint transient errors, successful retries, exhausted retries, and where time was spent across each phase.

# Bounded Retries for Transient Errors

Tool calling may depend on multiple external services: databases, HTTP APIs, shipping systems, payment gateways, or model providers. These services occasionally suffer transient failures from flaky networks, overload, or rate limiting. Retries help recover when an error is likely to clear on its own, whereas unbounded retries can overload systems further, prolong requests, and duplicate write operations.

A safe retry policy must answer four questions: which errors may be retried, at most how many times, how long to wait between attempts, and whether the request still has enough time remaining. For tools that write data, you must also determine whether the operation can be safely repeated or requires an idempotency key.

## Learning Objectives

- Distinguish transient failures from business or configuration errors that must not be retried.
- Choose the right layer for retries: model provider, HTTP/database client, or the service invoked by the tool.
- Bound attempt counts, backoff durations, and total execution time.
- Use exponential backoff and jitter to reduce synchronized retry bursts.
- Respect `Retry-After` when upstream requests spacing.
- Combine retries with the overall request deadline.
- Protect write operations with idempotency keys and reconciliation mechanisms.
- Test retries, exhausted attempts, cancellation, and behavior under concurrent requests.

## What Problem Do Retries Solve?

A transient error may disappear if retried after a short pause. Examples:

- A TCP connection is reset while the target service is restarting.
- An API returns HTTP 503 due to brief overload.
- An API returns HTTP 429 asking the client to slow down.
- A query hits a temporary database connection failure.
- The model provider experiences a timeout or gateway error on a single call.

Conversely, retries cannot fix an invalid request or a rejected policy. If the model generates schema-invalid JSON, the user lacks permission to access a resource, or an order ID does not exist, retrying with the same input only adds load without changing the result.

Retries must be bounded. The goal is to improve completion rates when failures are genuinely transient, while keeping latency and system load within a predictable budget.

## Classify Errors Before Retrying

Do not decide to retry merely because an exception occurred. Map library or upstream errors into error categories understood by the application.

| Error type | Examples | Retry? | Reason |
|---|---|---:|---|
| Transient connection error | Connection reset, transient DNS failure, connection refused during restart | Conditional | May self-recover |
| Read timeout on service | Upstream responds slowly | Conditional | Retry only if deadline remains and operation is safe |
| HTTP 429 | Rate limit | Yes, per policy | Honor `Retry-After` and load limits |
| HTTP 502/503/504 | Gateway or service temporarily unavailable | Conditional | Usually transient |
| HTTP 400/422 | Invalid payload or parameters | No | Requires fixing data or schema |
| HTTP 401/403 | Unauthenticated or forbidden | No | Retrying does not grant permissions |
| HTTP 404 | Resource does not exist | Usually no | May be a valid business outcome |
| HTTP 409 | State or version conflict | Not by default | Must re-read state or resolve conflict |
| Business validation error | Negative quantity, disallowed state | No | Invalid input or rule |
| Configuration error | Wrong API key, wrong endpoint | No | Requires configuration fix |
| Serialization/schema error | Unable to parse response | Not by default | May be a contract error, not a network failure |

HTTP status codes are only an initial signal. Some APIs use 404 for resources not yet synchronized, or 409 for a scenario retryable after reading updated state. Follow the service's contract rather than applying a generic status code list mechanically.

Define meaningful exceptions in the application, such as `TransientShippingException`, `PermanentRequestException`, or `RateLimitException`. The retry layer should handle only permitted error categories rather than catching every `Exception`.

## Choose the Right Layer for Retries

In a Spring AI application, multiple layers can issue requests:

~~~mermaid
flowchart TD
    A[ChatClient / ToolCallingAdvisor] --> B[Model provider client]
    A --> C[ToolCallback]
    C --> D[Business service]
    D --> E[HTTP client / database client]
    B --> F[Model provider retry]
    E --> G[Dependency retry]
    D --> H[Business retry rules]
~~~

Each layer has a distinct responsibility:

- **Model provider client:** retries requests to the model according to the integration's configuration.
- **HTTP/database client:** handles connection or transient transport-level response failures.
- **Service invoked by the tool:** applies retries aware of business semantics, deadlines, and idempotency.
- **Tool-calling loop:** orchestrates the model and tools. Do not retry the entire conversation just because a dependency inside one tool hits a transient error.

For example, a `getShippingStatus` tool calls a shipping API. If the API resets the connection, retries should live in `ShippingService` or its client. When the service returns a result, the callback finishes once and the tool-calling loop proceeds normally.

If you retry the entire `ChatClient.call()`, the application may re-invoke the model, generate new tool calls, and re-execute operations that already succeeded earlier. That increases token cost and can cause duplicate side effects.

### Distinguishing Model Retries from Tool Retries

Model provider retry settings do not automatically apply to HTTP clients used by tools. Conversely, retries inside a tool service do not retry the model request.

Example OpenAI chat model configuration in Spring AI:

~~~yaml
spring:
  ai:
    openai:
      timeout: 8s
      max-retries: 1
~~~

These properties belong to the OpenAI integration; other providers have their own settings. `max-retries` specifies additional retry attempts as defined by the provider integration, so check the documentation for your version and calculate the total actual call count.

Do not stack retries at multiple layers without summing them. If the model client makes 2 attempts and the tool's HTTP client makes 3 attempts, a single request can produce more outbound calls than expected. Document the retry budget at each layer.

## Bound the Number of Attempts

A policy must cap the maximum number of attempts. In most configurations, `maxAttempts` should be understood as the total number of calls, including the initial attempt.

Examples:

| Configuration | Meaning |
|---|---|
| `maxAttempts = 1` | Call once only, no retries |
| `maxAttempts = 2` | One initial attempt and at most one retry |
| `maxAttempts = 3` | One initial attempt and at most two retries |

Do not confuse retry count with total attempt count. Property names vary across libraries: one library accepts `maxAttempts`, another accepts `maxRetries`. Verify the exact meaning before configuring.

For critical dependencies, start with a small attempt count, typically 2 or 3 total attempts. If the service still fails after the cap, stop and return a structured error for upper layers to handle.

## Exponential Backoff and Jitter

Immediate retries can hit an already overloaded service with another wave of simultaneous requests. Exponential backoff increases the wait interval after each failure.

Example with a 200 ms initial delay and multiplier 2:

| Next attempt | Backoff before jitter |
|---|---:|
| After attempt 1 | 200 ms |
| After attempt 2 | 400 ms |
| After attempt 3 | 800 ms |
| After attempt 4 | 1,600 ms |

Set an upper cap so backoff does not grow without bound. Jitter adds randomness so clients do not retry at the exact same instant. A common full-jitter formula:

`delay = random(0, min(maxDelay, initialDelay × 2^(attempt - 1)) )`

For example, with `initialDelay=200 ms` and `maxDelay=2 s`, the third retry waits a random duration from 0 to 800 ms, rather than every client waiting exactly 800 ms together.

Never sleep for a backoff longer than the remaining request time. If a request only has 300 ms left while the policy suggests waiting 800 ms, do not sleep and then call the dependency after the deadline has expired.

## Example Using Spring Retry

Spring Retry provides `RetryTemplate` to encapsulate attempt counts, retryable exception types, and backoff policies. The example below retries a transient failure from a shipping service:

~~~java
import org.springframework.retry.backoff.ExponentialRandomBackOffPolicy;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.support.RetryTemplate;

@Bean
RetryTemplate shippingRetryTemplate() {
    ExponentialRandomBackOffPolicy backOffPolicy =
            new ExponentialRandomBackOffPolicy();

    backOffPolicy.setInitialInterval(200L);
    backOffPolicy.setMultiplier(2.0);
    backOffPolicy.setMaxInterval(2_000L);

    SimpleRetryPolicy retryPolicy = new SimpleRetryPolicy(
            3,
            Map.of(TransientShippingException.class, true)
    );

    RetryTemplate template = new RetryTemplate();
    template.setBackOffPolicy(backOffPolicy);
    template.setRetryPolicy(retryPolicy);

    return template;
}
~~~

Using it in a service:

~~~java
@Service
public class ShippingService {

    private final ShippingGateway shippingGateway;
    private final RetryTemplate shippingRetryTemplate;

    public ShippingService(
            ShippingGateway shippingGateway,
            RetryTemplate shippingRetryTemplate) {
        this.shippingGateway = shippingGateway;
        this.shippingRetryTemplate = shippingRetryTemplate;
    }

    public ShippingSnapshot getStatus(String orderId) {
        return shippingRetryTemplate.execute(
                context -> shippingGateway.fetchStatus(orderId)
        );
    }
}
~~~

In this configuration:

- `SimpleRetryPolicy(3, ...)` allows at most three total attempts.
- Only `TransientShippingException` is retried.
- `ExponentialRandomBackOffPolicy` increases wait times exponentially with added randomness.
- If attempts are exhausted, the last exception is thrown to the caller.

Classify exceptions in `ShippingGateway` so only genuinely transient failures map to `TransientShippingException`. Do not wrap every error in this exception, or validation and authorization errors will also be retried.

Spring Retry requires its dependency in the project. If the application uses Resilience4j or an HTTP client's built-in retry mechanism, use that instead; avoid nesting multiple retry policies on top of each other without a combined budget.

## Combining Retries with an Overall Request Deadline

Retries must honor the request deadline. With each attempt, remaining time shrinks; backoff also consumes budget.

An appropriate workflow:

1. Check the deadline before starting an attempt.
2. Compute the effective timeout as the smaller of the dependency timeout and remaining request time.
3. Call the dependency with that timeout.
4. If the error is retryable and attempts remain, compute backoff.
5. Wait only if enough time remains for both the backoff and at least one useful attempt.
6. Before the next attempt, re-check the deadline.

Illustrative logic:

~~~text
for attempt from 1 to maxAttempts:
    if request deadline has expired:
        stop with REQUEST_DEADLINE_EXCEEDED

    timeout = min(toolTimeout, requestTimeRemaining)

    try:
        return callDependency(timeout)

    catch error:
        if error is not retryable or attempt == maxAttempts:
            rethrow error

        delay = exponentialBackoffWithJitter(attempt)

        if delay + minimumUsefulAttemptTime >= requestTimeRemaining:
            stop with the original error or deadline error

        wait(delay)
~~~

The `RetryTemplate` in the earlier example is not automatically aware of a request deadline. When using it in a strict-deadline flow, integrate budget checks on each attempt and backoff, or use a retry policy capable of checking remaining time. Do not check the deadline only before calling `RetryTemplate.execute()`, as internal retries and backoffs can exceed it.

Do not create a fresh deadline on each retry. All attempts of a tool and all tools within the same request must share the budget created by the application at the start of the request.

## Respecting Retry-After

Some services return HTTP 429 or 503 with a `Retry-After` header. The header can specify a delay in seconds or an HTTP date. When upstream provides a retry time, clients should honor it rather than retrying earlier.

Rules:

- Parse the header according to valid HTTP formats.
- Never wait past the request deadline.
- Enforce an application-defined maximum wait cap.
- If `Retry-After` exceeds the remaining time, stop and return a rate-limit/deadline error.
- Do not retry before the upstream-permitted time simply because local backoff is shorter.

Not every upstream includes this header. When absent, use the application's backoff policy. Track 429 counts and wait durations to tune rate limits or concurrency.

## Retry Only Safe-to-Repeat Operations

Retrying a read query is usually safer than retrying a write operation. If a client sends a payment creation request, the server might process it successfully while the response is lost. A client seeing a timeout and resending could create a second transaction.

Before retrying a write operation, establish idempotency:

- Generate a stable idempotency key for the same business intent.
- Send the same key across all attempts of the same operation.
- The server persists the key alongside the result and returns the stored result on duplicate requests.
- Never generate a new key on each retry.
- Persist operation state so outcomes can be reconciled when uncertain.

Example:

~~~java
public PaymentResult createPayment(
        CreatePaymentCommand command,
        String idempotencyKey) {

    return paymentGateway.createPayment(
            command,
            idempotencyKey
    );
}
~~~

The key must be generated at the application layer and kept stable for the same operation. Do not use a model-generated tool call ID alone as an idempotency key if each model retry can produce a different ID. Bind the key to the business request or a server-managed operation ID.

If upstream does not support idempotency, do not automatically retry a write operation after an ambiguous timeout. First query status using an operation reference or route the transaction into a reconciliation workflow.

## Handling Exhausted Retries

Once attempts are exhausted, the application must stop and return a handleable error. Do not continue retrying at another layer without deliberate design.

A safe error result may contain:

- A stable error code, e.g., `SHIPPING_PROVIDER_UNAVAILABLE`.
- The failed dependency or tool name.
- Whether retrying later is possible.
- A correlation ID for log lookup.
- Operation state if the outcome may be uncertain.

Do not include stack traces, secrets, internal URLs, or sensitive payloads in the tool result sent to the model. If you want the model to explain the error, return only sanitized information. Do not ask the model to keep invoking the tool repeatedly; technical retries must live in the service under bounded policies.

Distinguish outcomes:

| State | Meaning | Action |
|---|---|---|
| Retry succeeded | A subsequent attempt completed | Return normal result |
| Attempts exhausted | Transient error persisted | Return dependency unavailable error |
| Deadline expired | No time left for attempt/backoff | Stop request |
| Non-retryable error | Validation, permissions, configuration | Return error immediately |
| Uncertain write outcome | Server may have committed while response was lost | Reconcile using operation ID |

## Retries and Circuit Breakers

Retries handle brief faults by trying again. Circuit breakers protect the system when a dependency fails continuously by temporarily halting new requests for a cooldown period.

The two mechanisms solve different problems:

- Retries help a single request survive a transient glitch.
- Circuit breakers stop many requests from piling load onto a broken dependency.
- Rate limiters control outbound request rates.
- Bulkheads cap resources allocated to a dependency or tool group.

For critical dependencies, you can combine a circuit breaker and retries, but you must define decorator order. If retries sit inside the circuit breaker, the breaker may record the final outcome of the entire retry sequence. If the circuit breaker sits inside retries, each attempt may count as a separate call. Choose the ordering that matches your metrics and trip policies.

Do not use retries to mask a dependency experiencing a prolonged outage. When the circuit breaker opens, fail fast and let the application use an appropriate fallback.

## Testing Retry Policies

Tests should verify attempt counts, error types, and wait behavior. No real external service calls are required.

Recommended test cases:

- First attempt hits a transient error, second attempt succeeds.
- All attempts hit transient errors and stop cleanly at `maxAttempts`.
- Validation or authorization errors are never retried.
- HTTP 429 honors `Retry-After`.
- Backoff never exceeds the configured cap.
- Jitter produces varied delays within allowed bounds.
- When deadline expires before the next attempt, no further request is sent.
- Write-operation retries reuse the same idempotency key.
- Ambiguous timeout does not create duplicate transactions.
- Concurrent requests do not share mutable retry counters or state.

Example unit test for a service with a mock gateway:

~~~java
@Test
void shouldRetryTransientFailureAndThenSucceed() {
    AtomicInteger calls = new AtomicInteger();

    when(shippingGateway.fetchStatus("DH-1024"))
            .thenAnswer(invocation -> {
                if (calls.incrementAndGet() == 1) {
                    throw new TransientShippingException("temporary reset");
                }
                return expectedSnapshot;
            });

    ShippingSnapshot result = shippingService.getStatus("DH-1024");

    assertThat(result).isEqualTo(expectedSnapshot);
    assertThat(calls.get()).isEqualTo(2);
}
~~~

This test illustrates failing once and succeeding on the next call. For backoff tests, use a policy with a fake clock/sleeper or tiny configured durations to avoid slow, flaky tests. Avoid long `Thread.sleep()` calls in unit tests.

Another test verifying permanent errors are not retried:

~~~java
@Test
void shouldNotRetryValidationFailure() {
    when(shippingGateway.fetchStatus("DH-1024"))
            .thenThrow(new InvalidShippingRequestException("invalid order"));

    assertThatThrownBy(() -> shippingService.getStatus("DH-1024"))
            .isInstanceOf(InvalidShippingRequestException.class);

    verify(shippingGateway, times(1)).fetchStatus("DH-1024");
}
~~~

Beyond unit tests, add integration tests with a mock server to verify HTTP 429/503 mapping, `Retry-After` headers, timeouts, and actual transmission of the idempotency key.

## Observability and Operations

Record metrics to see whether retries aid recovery or merely add load:

- Retry count by tool and dependency.
- Average attempts and post-retry success rate.
- Exhausted retry count.
- Total backoff duration.
- HTTP 429/5xx and timeout counts.
- Requests halted due to deadline expiration.
- Write operations requiring reconciliation.
- Circuit breaker state, if used.

Logs should include request ID, tool name, dependency, attempt number, error type, and wait time. Do not log tokens, passwords, full customer payloads, or idempotency keys if keys can be used to access operations. Use a correlation ID to link attempts belonging to the same business operation.

If retry rates climb steadily, treat it as a signal to investigate capacity, rate limits, or connection health. Increasing retry counts is not a sustainable fix for an overloaded service.

## Common Pitfalls

- **Retrying every exception:** permission, validation, and configuration errors do not resolve on their own. Retry only exceptions classified as transient.
- **Retrying immediately:** causes retry storms. Use backoff and jitter.
- **Unbounded attempts:** requests can hang indefinitely and generate unbounded load. Set max attempts and deadlines.
- **Confusing `maxRetries` with `maxAttempts`:** actual call counts may exceed expectations. Document whether the initial attempt is counted.
- **Retrying the entire `ChatClient` due to a tool dependency error:** can re-invoke the model and re-execute already successful tools. Retry in the service closest to the dependency.
- **Stacking retries across layers without summing:** outbound requests multiply. Maintain one explicit retry budget.
- **Ignoring `Retry-After`:** client keeps firing requests early while upstream asks it to wait.
- **Retrying writes without idempotency:** can create duplicate transactions or records.
- **Omitting backoff from the deadline:** the next attempt starts after the user's wait window has already expired.
- **Using mutable singleton retry state:** concurrent requests interfere with one another. Use isolated context per execution.
- **Letting the model retry indefinitely:** technical retries must live in bounded backend policies.

## Pre-Release Checklist

- [ ] Classified transient vs. permanent errors per dependency contract.
- [ ] Retries apply only to permitted exceptions/status codes.
- [ ] `maxAttempts` is defined and clearly includes the initial attempt.
- [ ] Backoff grows exponentially with a cap and jitter.
- [ ] `Retry-After` is handled when supplied by upstream.
- [ ] Retries share the request deadline and stay within budget.
- [ ] Retries live at the right layer without needlessly repeating the entire conversation.
- [ ] Overlapping retry layers have their total attempts accounted for.
- [ ] Write operations have an idempotency key or reconciliation workflow.
- [ ] Exhausted-attempt errors are converted into safe results.
- [ ] Metrics and logs cover attempts, backoff, exhaustion, and deadlines.
- [ ] Tests cover transient errors, permanent errors, max attempts, deadlines, and idempotency.

## Design Takeaways

Retries are appropriate only for transient errors and safe-to-repeat operations. Classify errors first, bound total attempts, apply exponential backoff with jitter, and honor `Retry-After`. Every attempt and every wait consumes the request deadline.

Place retries close to the dependency in the service or client, separate model provider retries from tool retries, and avoid retrying an entire conversation because one tool failed. For write operations, use a stable idempotency key or reconcile before resending. Once retries are exhausted, stop cleanly, return a sanitized error, and record enough metadata to investigate.

## References

- [Spring Retry — Reference](https://github.com/spring-projects/spring-retry)
- [Spring AI — OpenAI Chat Configuration](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry)
- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker)
- [HTTP Semantics — Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after)
- [HTTP Semantics — 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4)

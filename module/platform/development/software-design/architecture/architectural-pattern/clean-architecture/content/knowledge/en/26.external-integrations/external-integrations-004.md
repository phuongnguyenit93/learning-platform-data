# Placing Timeouts, Retries, Circuit Breakers, and Rate Limits in Integration Mechanisms

## 1. Why do outbound integrations need protective mechanisms?

A learning application calls partner payment, email, and course catalog services. These services can become slow, go down temporarily, throttle requests, or return inconsistent errors. If every use case sets its own timeouts and retries ad hoc, the system easily creates cascading load, duplicate commands, and poor control during provider incidents.

The four mechanisms serve distinct purposes:

- **Timeout:** bounds how long to wait for an operation.
- **Retry:** tries again when a failure is recoverable and repetition is safe.
- **Circuit breaker:** temporarily halts calls to a dependency with a high failure rate to avoid overloading it further.
- **Rate limiter:** bounds the request rate to stay within the dependency's quota or capacity.

They are **integration mechanisms in the outer ring**. In Clean Architecture, the application depends on a port such as `PaymentGateway`; the adapter implements the port and applies timeouts/retries/circuit breakers/rate limiters when calling HTTP or an SDK.

After this lesson, you will be able to place each mechanism appropriately, configure them according to deadlines and quotas, avoid unsafe retries, and test behavior when dependencies are slow or down.

## 2. Placing mechanisms in the outbound adapter

The application declares the contract in business terminology:

~~~java
// application/PaymentGateway.java
package com.acme.enrollment.application;

import java.math.BigDecimal;
import java.util.UUID;

public interface PaymentGateway {
    PaymentResult authorize(AuthorizePayment command);
}

public record AuthorizePayment(
    UUID workflowId,
    BigDecimal amount,
    String currency,
    String idempotencyKey
) {}

public sealed interface PaymentResult {
    record Authorized(String authorizationId) implements PaymentResult {}
    record Declined(String reasonCode) implements PaymentResult {}
}
~~~

Public top-level types in this example belong in separate Java files (`PaymentGateway.java`, `AuthorizePayment.java`, `PaymentResult.java`). They are grouped in one block to show the related contract.

The application knows nothing about HTTP clients, retry libraries, or circuit breaker states. The adapter is responsible:

~~~text
RegisterEnrollment use case
  -> PaymentGateway port
  -> ResilientPaymentAdapter
      -> overall deadline
      -> retry policy
          -> rate limiter
          -> circuit breaker
          -> per-attempt timeout
          -> HTTP/SDK client
  -> Payment provider
~~~

This is a logical diagram; the exact decorator order must be chosen according to semantics (for example, whether rate limits count each HTTP attempt or each logical operation). Do not place `Retry`, `CircuitBreaker`, or `HttpResponse` into the domain model.

## 3. Timeout: bounding each attempt and the overall operation

A single timeout is usually insufficient:

| Timeout | Meaning |
| --- | --- |
| Connect timeout | Time to establish a connection |
| Response/read timeout | Time to wait for response data |
| Per-attempt timeout | Total time limit for a single call |
| Overall deadline | Limit for the entire operation, including retries and backoff |
| Pool-acquire timeout | Time to wait for a connection from the pool |

For example, suppose the overall deadline is 3 seconds. If each call waits 2 seconds and retries 2 more times, the operation can far exceed the deadline. Therefore each attempt must use the **remaining time**, not just a fixed timeout.

~~~text
overall deadline: 3,000 ms
attempt 1: 700 ms
backoff:   100 ms
attempt 2: 900 ms
backoff:   150 ms
attempt 3: at most the remaining time
past deadline: stop and return timeout/failure
~~~

The deadline should be propagated or computed across the whole operation. Never reset the full timeout budget when starting a retry.

### Timeouts do not guarantee the server stopped

A client timing out does not mean the provider did not process the request. The provider may have charged the card while the response was lost. Timing out on a command with side effects can create an **unknown outcome**; an idempotency key or operation lookup API is required before resending.

If the HTTP client supports cancellation, cancel the request when the deadline expires to free resources. Cancellation also does not prove the server rolled back side effects.

## 4. Retry only recoverable errors and safe operations

Classify based on both the error and side-effect state:

| Result | Auto-retry? | Notes |
| --- | --- | --- |
| Temporary DNS/network error before sending request | Possible | Respect deadline and retry budget |
| Connection reset | Conditional | Determine whether the request was sent/accepted |
| HTTP 429 | Conditional | Respect `Retry-After` and quota |
| HTTP 502/503/504 | Conditional | Retry only if the operation is safe |
| HTTP 400/401/403/404/422 | Usually no | Fix request/credential/permission; 401 has dedicated refresh flow |
| Business decline | No | Business outcome, not a transient error |
| Timeout after payment command | Do not blindly send a new command | Unknown outcome; query/retry with same idempotency key |
| Bug or invariant violation | No | Fix code bug |

An HTTP status alone is insufficient for classification. A provider may return 500 after committing side effects; understand the provider's contract.

**Idempotency** ensures multiple submissions of the same logical command have the same effect as one. For payments, generate the key once per workflow/operation and preserve it across every retry. Never generate a new key per attempt.

## 5. Exponential backoff, jitter, and retry budgets

Aggressive retries can overload a struggling provider further. A policy typically combines max attempts, overall deadline, exponential backoff, jitter, `Retry-After`, and a retry budget.

Full jitter:

\[
delay_n = random(0,\min(cap,base \times 2^n))
\]

For example, `base = 100 ms`, `cap = 2 s`. The first attempt picks randomly from 0–100 ms; subsequent attempts raise the ceiling without exceeding 2 seconds.

Pseudocode:

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        return callProvider(idempotentCommand);
    } catch (TransientFailure failure) {
        if (attempt == maxAttempts) throw failure;

        Duration delay = fullJitter(attempt, baseDelay, maxDelay);
        if (deadline.remaining().compareTo(delay) <= 0) {
            throw new DeadlineExceeded();
        }
        sleeper.sleep(delay);
    }
}
~~~

This is pseudocode: `deadline`, `sleeper`, `fullJitter`, and exception types must be supplied. Each retry must use a fresh connection/transaction attempt if the previous attempt failed at the transaction layer.

Do not retry `PermanentFailure` or `UnknownOutcome` under the same policy. For unknown outcomes, query status or retry with the same key according to the provider's contract.

## 6. Circuit breaker: stop calling a failing dependency

A circuit breaker typically has three states:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure threshold reached
    OPEN --> HALF_OPEN: wait duration elapsed
    HALF_OPEN --> CLOSED: probe calls succeed
    HALF_OPEN --> OPEN: probe call fails
~~~

- **CLOSED:** requests are allowed through; the breaker records outcomes.
- **OPEN:** fails fast without calling the provider, typically throwing `CallNotPermitted`.
- **HALF_OPEN:** allows only a limited number of probe calls to determine whether the dependency has recovered.

Common configuration: sliding window by request count or time duration; failure/slow-call threshold; minimum call count; OPEN wait duration; HALF_OPEN probe count.

Do not count every error as a provider failure. `PaymentDeclined`, client validation errors, or domain errors must not trip the breaker. Record only technical errors/slow calls belonging to the protected dependency.

A circuit breaker **does not fix errors itself and does not replace retries**. It prevents repeated calls while a dependency is unhealthy. Fallbacks are valid only when semantics are clear, such as cached stale catalog data; never fake `Authorized` when a payment provider is unresponsive.

## 7. Rate limiter: controlling request rate

A rate limiter protects provider quotas and outbound budgets. Common algorithms:

| Algorithm | Characteristics |
| --- | --- |
| Fixed window | Simple; allows bursts across window boundaries |
| Sliding window | Smoother distribution; requires more state |
| Token bucket | Bounds average rate while permitting bursts up to bucket capacity |
| Leaky bucket | Smooths outbound processing rate |

Token bucket example: refill 10 tokens/second, bucket holds up to 20 tokens. Each request takes one token; if empty, wait or reject per policy.

~~~text
capacity = 20 tokens
refill = 10 tokens/second

available tokens = 0
request arrives -> wait for token or reject
token available -> consume 1 -> send request
~~~

Scope quotas by provider account, tenant, API key, or endpoint. A process-local limiter will not protect a system-wide quota across 10 replicas; when quotas are global, use a shared/distributed limiter or partition the budget per replica.

### Handling HTTP 429

If a provider returns `429 Too Many Requests`:
- Read and obey `Retry-After` (delta seconds or standard HTTP date).
- Do not retry earlier than the provider allows.
- If the wait exceeds the overall deadline, return an appropriate error or enqueue the work.
- Update the local limiter if the contract/quota model supports it.

The client's rate limiter and the provider's quota responses are two complementary signals; coordinate them to avoid exceeding limits.

## 8. Bulkheads and connection pools are complementary mechanisms

A rate limiter bounds **rate**; a bulkhead bounds **concurrent executions**. Neither replaces the other.

For example, limit concurrent payment requests to at most 20 so one slow provider cannot exhaust threads/connections for the entire application. Use a semaphore or dedicated thread pool per dependency. When permits are exhausted, wait with a bound or fail fast.

Connection pools also need appropriate max connections, acquire timeouts, and idle/max lifetimes aligned with the provider; do not hold connections during backoff sleeps, and always close response bodies/streams properly.

Never increase pool size to mask high latency or provider rate limits; doing so can overwhelm the dependency.

## 9. Composing mechanisms under a unified budget

A logical operation can traverse this pipeline:

~~~text
PaymentGateway.authorize(command)
  -> establish overall deadline
  -> retry loop (only safe transient failures)
      -> check circuit breaker
      -> acquire rate-limit permit
      -> execute HTTP call with remaining per-attempt timeout
      -> record dependency outcome
  -> return result or classified failure
~~~

Why this order:

- Place the rate limiter inside the retry loop if **every HTTP attempt** counts against the quota.
- Check the breaker before waiting for a permit so quota is not spent on a request guaranteed to fail; limiter rejections must not be misrecorded as provider failures.
- The circuit breaker can count each attempt or one logical operation; choose explicitly so the failure threshold is meaningful.
- Per-attempt timeout sits close to the HTTP client; the overall deadline encompasses retries and backoff.
- Retries do not repeat `PaymentDeclined`.
- If the breaker is OPEN, do not loop retrying `CallNotPermitted`; return a transient failure or let a workflow queue retry later.

Decorator ordering affects behavior. A breaker wrapping retry usually counts one logical operation after retries finish; a breaker inside retry counts individual attempts. A rate limiter inside retry usually meters each attempt; outside retry meters one logical operation. Choose according to quota and failure-rate semantics; there is no single order right for every system.

## 10. Adapters implement the port and hide resilience libraries

An adapter may use a library like Resilience4j, while the application sees only `PaymentGateway`:

~~~java
public final class ResilientPaymentAdapter implements PaymentGateway {
    private final PaymentHttpClient client;
    private final OutboundCallPolicy callPolicy;

    public ResilientPaymentAdapter(
        PaymentHttpClient client,
        OutboundCallPolicy callPolicy
    ) {
        this.client = client;
        this.callPolicy = callPolicy;
    }

    @Override
    public PaymentResult authorize(AuthorizePayment command) {
        return callPolicy.execute(
            "payment-authorize",
            context -> client.authorize(command, context.attemptTimeout())
        );
    }
}
~~~

Supporting adapter contracts:

~~~java
public interface PaymentHttpClient {
    PaymentResult authorize(
        AuthorizePayment command,
        Duration attemptTimeout
    );
}

public interface OutboundCallPolicy {
    <T> T execute(
        String operation,
        java.util.function.Function<AttemptContext, T> action
    );
}

public record AttemptContext(Duration attemptTimeout) {}
~~~

`PaymentHttpClient` and `OutboundCallPolicy` are adapter/infrastructure abstractions. `OutboundCallPolicy` supplies the remaining timeout per attempt and executes retry/limiter/breaker policies as configured; it is not a domain service. Public Java types in this example belong in separate files according to Java source file conventions.

Illustrative configuration example:

~~~yaml
payment:
  connect-timeout: 300ms
  response-timeout: 900ms
  overall-deadline: 2500ms
  retry:
    max-attempts: 3
    base-delay: 100ms
    max-delay: 700ms
    jitter: full
    retryable: [connection-reset, 429, 502, 503, 504]
  circuit-breaker:
    window-size: 20
    minimum-calls: 10
    failure-rate-threshold: 50
    open-duration: 10s
    half-open-probes: 2
  rate-limit:
    permits-per-second: 10
    burst-capacity: 20
  bulkhead:
    max-concurrent-calls: 20
~~~

This is an illustrative configuration, not a universal default for every provider. Tune according to SLA, quota, latency distribution, retry safety, and overall deadline. The list of retryable statuses must match provider semantics; never retry 502/503/504 for non-idempotent operations.

## 11. Observability and operations

Track metrics per dependency/operation, avoiding high-cardinality labels like user ID:

- Request count, success/failure rate.
- Latency p50/p95/p99.
- Timeouts and connection pool waits.
- Retry attempts, retries exhausted, retry budget used.
- Circuit breaker state and open transitions.
- Rate-limit permits denied and provider 429s.
- Bulkhead rejected/waiting calls.
- Unknown outcomes and reconciliation backlog.

Logs/traces should include correlation ID and operation ID; never log API keys, sensitive payment data, or payloads containing PII. Alert when a breaker stays open for long periods, retries spike unexpectedly, or the reconciliation queue backs up.

Fallbacks must be measurable and identifiable in responses/telemetry. Never silently return stale data or fabricated results as if the provider just confirmed them.

## 12. Testing timeouts, retries, breakers, and limiters

Do not use long real sleeps or external network dependencies in unit tests. Inject clocks, schedulers, sleepers, and fake HTTP clients to control time and outcomes.

### Retry only transients and stop at the attempt limit

~~~java
@Test
void retriesTransientFailureThenSucceeds() {
    AtomicInteger calls = new AtomicInteger();
    PaymentHttpClient client = (command, timeout) -> {
        if (calls.incrementAndGet() < 3) {
            throw new TransientFailure();
        }
        return new PaymentResult.Authorized("auth-1");
    };

    var result = adapterWithRetry(client).authorize(commandWithStableKey());

    assertInstanceOf(PaymentResult.Authorized.class, result);
    assertEquals(3, calls.get());
}

@Test
void doesNotRetryPaymentDeclined() {
    AtomicInteger calls = new AtomicInteger();
    PaymentHttpClient client = (command, timeout) -> {
        calls.incrementAndGet();
        return new PaymentResult.Declined("INSUFFICIENT_FUNDS");
    };

    adapterWithRetry(client).authorize(commandWithStableKey());

    assertEquals(1, calls.get());
}
~~~

Helper methods are illustrative test fixtures. Also test: max attempts, overall deadline, `Retry-After`, stable idempotency key, and not retrying unknown outcomes with a new key.

### Circuit breaker

- After enough technical errors, the breaker transitions to OPEN.
- While OPEN, the fake provider client is not invoked.
- After wait duration, HALF_OPEN permits only the configured number of probes.
- Sufficient successful probes transition to CLOSED; a failed probe transitions back to OPEN.
- Business declines do not open the breaker.

Use a fake clock to test state transitions without waiting in real time.

### Rate limiter and timeout

- Bursts do not exceed bucket capacity.
- Refill over time occurs at the configured rate.
- Requests exceeding quota wait or reject according to policy.
- Provider 429 with `Retry-After` is not retried earlier than allowed.
- Requests exceeding the deadline time out; no new attempt is launched.
- A full bulkhead keeps concurrent calls within the limit.

### Integration tests

Use a mock HTTP server or provider sandbox to verify:
- Connect/read timeouts and cancellation.
- Mapping HTTP responses/headers into error contracts.
- Idempotency key preservation across retries.
- Proper handling of 429/`Retry-After`.
- Circuit breaker protects only the configured dependency.
- Response bodies/connections are released after timeouts/failures.

## 13. Anti-patterns and checklist

| Anti-pattern | Risk | Adjustment |
| --- | --- | --- |
| Very long or missing timeouts | Holds threads/connections indefinitely | Connect/read/per-attempt and overall deadline |
| Retrying every exception | Repeats business rejections and permanent errors | Error classification |
| Retrying payment with a new key | Double charging | Stable idempotency key |
| Retrying at every layer | Load amplification | Single retry owner and retry budget |
| Circuit breaker counts business decline as failure | Trips breaker erroneously | Count only dependency failures/slow calls |
| Process-local rate limiter for global quota | Multiple replicas exceed quota collectively | Shared limiter or partitioned quota |
| Using circuit breaker instead of rate limiter | Fails to enforce quota | Use the proper mechanism |
| Holding connections during backoff | Pool exhaustion | Release between attempts |
| Fallback fakes success | Masks failures and creates invalid data | Fallback with explicit semantics/telemetry |
| Retrying after unknown outcome as a new operation | Duplicate side effects | Query/reconcile or reuse same key |

Review checklist:
- Are connect/read/per-attempt/overall timeouts in place?
- Does the deadline cover retries and backoff?
- Can a timeout happen after side effects occur?
- Do retries apply only to transients and idempotent operations?
- Does the idempotency key stay stable across attempts?
- Are attempt limits, jitter, `Retry-After`, and a retry budget configured?
- Are retries multiplied across multiple layers?
- Does the circuit breaker ignore business rejections?
- Are half-open probes and recovery duration appropriate?
- Is the rate limit scoped per process, tenant, or provider account?
- Do bulkheads/pools bound concurrency?
- Are metrics/logs sufficient for diagnosis without exposing secrets?
- Do tests cover timeouts, retries, breakers, quotas, and integration mapping?

## 14. Summary

Timeouts bound wait times; retries recover from transient failures; circuit breakers stop calls to unhealthy dependencies; rate limiters control request rates. Bulkheads and connection pools bound concurrent resource usage.

In Clean Architecture, these mechanisms belong in **outbound adapters/infrastructure**. The application depends only on business ports such as `PaymentGateway`; the composition root chooses adapters and configures policies per provider. Retries must have limits, deadlines, and idempotency; timeouts must account for unknown outcomes; breakers count only dependency failures; limiters must match actual quota scope.

**Resilient integration is not about retrying aggressively. It is about knowing when to wait, when to stop, how to bound load, and how to preserve business semantics when a dependency fails.**

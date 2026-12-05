# Handling Rate Limits, Quota Exhaustion, and Temporary Service Outages

In the **SPRING_AI_CORE** module, Spring Boot applications typically call models through `ChatModel` or `ChatClient`. These calls depend on the provider's quota, rate limits, processing capacity, and network conditions. Even with a valid prompt and configuration, requests can still be rejected due to sending too fast, exhausting budget, provider overload, or temporary service unavailability.

Applications must distinguish these situations to choose the appropriate response. Rate limits can typically be retried after a delay; quota/billing exhaustion usually requires changing budget or configuration; temporary service errors may call for bounded retries or a circuit breaker. Treating all errors identically and retrying immediately can worsen overload, raise costs, and keep user requests waiting too long.

After this lesson, learners will be able to:

- Distinguish rate limits, quota exhaustion, billing limits, and provider outages.
- Identify common error codes such as `429`, `503`, `502`, `504`, and provider-specific codes.
- Parse `Retry-After` and apply backoff with jitter.
- Design bounded retries constrained by deadline and request type.
- Use rate limiters, concurrency limits, bulkheads, and circuit breakers to protect the application.
- Implement controlled fallbacks or provider switching.
- Classify errors in Spring AI services, observe them, and test limit scenarios.

## 1. Distinguishing Rate Limits, Quotas, and Service Outages

These terms often appear together but do not share the same resolution:

| Situation | Meaning | Typical Appropriate Action |
|---|---|---|
| Request rate limit | Sending too many requests within a time window. | Wait per provider guidance, throttle rate, or distribute load. |
| Token rate limit | Input/output token volume exceeds budget within a time window. | Reduce tokens/request, limit concurrency, or wait for the quota window to reset. |
| Concurrency limit | Too many requests running simultaneously. | Reduce parallel requests, use a bounded queue, or retry later. |
| Project/organization quota | The project or organization has exhausted its allocated period quota. | Check quota, project configuration, and request a quota increase if needed. |
| Billing exhaustion | Account ran out of credits, budget, or hit a billing cap. | Check billing and account configuration; immediate retries will not help. |
| Provider overload/outage | Provider service is overloaded or unavailable. | Backoff, circuit breaker, approved fallback, or report temporary disruption. |
| Network/gateway failure | Connection, DNS, TLS, proxy, or gateway failure. | Classify error, check infrastructure, and perform bounded retry if transient. |

Some providers return `429 Too Many Requests` for both rate limits and quota/billing limits. Consequently, checking only the `429` HTTP status is insufficient to decide whether to retry. You must read the error code, error type, or machine-readable fields defined by the provider's API contract. Do not rely on parsing free-form message strings as the sole decision basis.

## 2. Recognizing Common Error Codes

HTTP codes are the first signal; final details depend on the provider and endpoint:

| Code/Status | Common Meaning | Application Interpretation |
|---|---|---|
| `429` | Rate limit or quota-related rejection. | Determine whether it is a temporary limit or exhausted quota/billing. |
| `503` | Service unavailable or provider overload. | May retry later if the request is safe and deadline permits. |
| `502` | Gateway received an invalid response from upstream. | May be a temporary provider/proxy issue; record error source. |
| `504` | Gateway/provider timeout. | Request exceeded wait time; retrying must weigh cost and the possibility the provider still processed it. |
| `500` | Server-side internal error. | Do not assume every `500` is retryable; classify by error code and frequency. |
| `400` | Invalid payload, parameters, or model. | Fix request/configuration; do not retry the request as-is. |
| `401` / `403` | Invalid credentials, permissions, or project. | Check secrets, permissions, and configuration; do not retry with the same credentials. |
| `529` or custom code | Some providers use custom codes to report overload. | Map per provider documentation; do not treat as a universal standard code. |

HTTP statuses can be altered by proxies or gateways. Whenever possible, retain the status, provider error code, endpoint/model, and response ID; scrub credentials or sensitive payloads from logs.

## 3. Classifying Errors at the Provider Boundary

Spring AI/provider integration exceptions can vary across versions and starters. Do not let the entire domain service depend on each provider's specific exception set. Translate errors at the adapter layer into a stable internal error taxonomy:

```java
import java.time.Duration;

public enum AiFailureKind {
    RATE_LIMITED,
    QUOTA_EXHAUSTED,
    BILLING_LIMIT,
    PROVIDER_OVERLOADED,
    PROVIDER_UNAVAILABLE,
    PROVIDER_TIMEOUT,
    INVALID_REQUEST,
    AUTHENTICATION,
    PERMISSION,
    UNKNOWN
}

public record AiProviderFailure(
    AiFailureKind kind,
    Integer httpStatus,
    String providerCode,
    Duration retryAfter,
    boolean retryable
) {}
```

`AiProviderFailure` is an application-defined type. The adapter catches exceptions from `ChatClient` or the HTTP client, extracts status/headers/error codes if available, and maps them to `AiFailureKind`. Do not assume every Spring AI exception directly exposes the `Retry-After` header; you may need to read metadata from the cause, provider response, or underlying HTTP client layer.

A reference classification rule:

```java
AiProviderFailure classify(ProviderException exception) {
    // Pseudocode: use status and error code according to the specific provider API.
    if (exception.isQuotaExhausted()) {
        return failure(AiFailureKind.QUOTA_EXHAUSTED, false);
    }
    if (exception.isBillingLimit()) {
        return failure(AiFailureKind.BILLING_LIMIT, false);
    }
    if (exception.isRateLimited()) {
        return failure(AiFailureKind.RATE_LIMITED, true);
    }
    if (exception.isProviderOverloaded()) {
        return failure(AiFailureKind.PROVIDER_OVERLOADED, true);
    }
    return failure(AiFailureKind.UNKNOWN, false);
}
```

This is pseudocode illustrating classification, not a built-in Spring AI exception API. Methods like `isQuotaExhausted()` and `failure(...)` must be replaced by real adapter logic. If the error kind cannot be determined, handle it conservatively: do not retry continuously and record `UNKNOWN` for investigation.

## 4. Reading Retry-After

Some rate limit or overload responses include a `Retry-After` header. This header may specify a number of seconds to wait or an HTTP-date timestamp. When a provider supplies this hint, the application should prioritize respecting it instead of retrying immediately.

Example header value parser:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

public Duration parseRetryAfter(String value, Instant now) {
    if (value == null || value.isBlank()) {
        return null;
    }

    try {
        long seconds = Long.parseLong(value.trim());
        return Duration.ofSeconds(Math.max(0, seconds));
    }
    catch (NumberFormatException ignored) {
        try {
            Instant retryAt = ZonedDateTime.parse(
                value, DateTimeFormatter.RFC_1123_DATE_TIME
            ).toInstant();
            Duration delay = Duration.between(now, retryAt);
            return delay.isNegative() ? Duration.ZERO : delay;
        }
        catch (DateTimeParseException invalidDate) {
            return null;
        }
    }
}
```

If the header is missing or invalid, the application can fall back to internal backoff. If `Retry-After` exceeds the deadline or the maximum time a user can wait, do not keep the request open indefinitely; return a temporary error or move to background processing. Do not shorten a mandatory provider wait duration just to retry faster.

## 5. Backoff and Jitter to Avoid Thundering Herd Retries

Retrying immediately after `429` or `503` can cause multiple instances to resend requests at the exact same moment, creating a new traffic spike. Exponential backoff progressively increases the wait time between attempts:

\[
delay_n = \min(maxDelay, baseDelay \times 2^n)
\]

Jitter adds randomness to spread out retry timing. A common approach is full jitter:

\[
actualDelay_n \sim Uniform(0, delay_n)
\]

For example, with `baseDelay = 500 ms`, the backoff windows before capping are 500 ms, 1 second, 2 seconds, and 4 seconds. Full jitter picks a random duration within each window. Specific values must be based on your SLA, provider guidance, and application deadline.

Practical rules:

- Cap the number of retries, typically just a few attempts for synchronous requests.
- Apply jitter so instances do not retry in lockstep.
- Respect `Retry-After` when present.
- Do not retry after the deadline has expired.
- Do not retry request, authentication, permission, or fixed quota/billing errors.
- Record each attempt separately for accurate cost accounting and diagnostics.

## 6. Retry Only When the Request Is Suitable

A transient error does not automatically mean the request can be safely resent. Evaluate the impact of the previous attempt:

| Request/Scenario | Retry Policy |
|---|---|
| Chat call only generating a response, failed before receiving response | May perform bounded retry if deadline remains. Regeneration may produce different content and incur new cost. |
| Timeout after the provider may have processed | Uncertain whether the provider finished; consider request ID/idempotency if the API supports it. |
| Read-only tool | May retry if the read operation is safe, within load limits and deadline. |
| Data-writing or transactional tool | Retry only when the backend is idempotent and verifies transaction state. |
| Quota/billing exhausted | Do not auto-retry; requires changing quota, billing, or configuration. |
| Authentication/permission error | Do not retry with the same credentials or permissions. |
| Model returns policy-violating content | Do not retry to fish for a different response that evades policy. |

If `ChatClient` is configured with tool calling, a model call can trigger side effects in tool callbacks. Retrying the entire request risks invoking the tool again. Data-writing tools require idempotency keys, transactions, and backend state checks; do not rely on the model remembering the prior attempt.

## 7. Illustrating Bounded Retries at the Application Layer

Do not wrap every `ChatClient` exception in a broad retry loop. The orchestration layer should act on the classification result:

```java
import java.time.Duration;

public String answer(String question) {
    int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return chatClient.prompt()
                .user(question)
                .call()
                .content();
        }
        catch (RuntimeException exception) {
            AiProviderFailure failure = failureClassifier.classify(exception);

            if (!failure.retryable() || attempt == maxAttempts) {
                throw mapToApplicationException(failure, exception);
            }

            Duration delay = retryPolicy.nextDelay(attempt, failure.retryAfter());
            if (!deadline.canWait(delay)) {
                throw new AiTemporarilyUnavailableException();
            }

            retrySleeper.sleep(delay);
        }
    }

    throw new IllegalStateException("Unreachable");
}
```

This is an illustrative structure; `failureClassifier`, `retryPolicy`, `deadline`, `retrySleeper`, and the exceptions are application-defined components. In a synchronous service, `retrySleeper.sleep(...)` blocks the thread while waiting. Under high load, use a configured resilience library or switch to reactive/background job processing instead of building an unbounded sleep loop.

`maxAttempts = 3` means at most three total calls in this example, not three retries on top of the initial call. Standardize how attempts are counted in metrics and operations documentation.

## 8. Rate Limiters and Concurrency Limiters

Retries react after the provider has rejected a request. Rate limiters help the application proactively control throughput before sending requests externally.

Two distinct mechanisms:

- **Rate limiter:** caps the number of requests or volume of tokens allowed within a time window.
- **Concurrency limiter/bulkhead:** caps the number of requests executing concurrently.

For instance, a provider may allow a certain requests-per-minute and tokens-per-minute quota. If you only limit request count, a very long prompt can still breach the token quota. The application should estimate input tokens, set an output budget, and monitor actual usage to adjust.

Control levels to consider:

1. Per user or tenant so one consumer cannot exhaust shared quota.
2. Per feature so expensive workloads have a dedicated budget.
3. Per provider/model/project because each endpoint has separate quotas.
4. System-wide to protect connections, threads, memory, and total budget.

When running multiple instances, an in-memory limiter on each instance cannot enforce organization-wide quotas. A distributed coordinator or per-instance budget allocation is needed. Without a distributed system, you can conservatively partition quota per instance and accept lower utilization.

## 9. Circuit Breakers During Provider Outages

A circuit breaker temporarily stops sending requests to a dependency when the failure rate crosses a threshold, avoiding piling extra load onto a failing provider and preventing resource exhaustion in the application.

Common states:

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Error rate exceeds threshold
    Open --> HalfOpen: Wait time expires
    HalfOpen --> Closed: Probe succeeds
    HalfOpen --> Open: Probe continues to fail
```

| State | Behavior |
|---|---|
| Closed | Requests are allowed through; the circuit breaker records outcomes. |
| Open | Requests fail fast without calling the provider. |
| Half-open | Permits a limited number of probe requests to test whether the provider has recovered. |

A circuit breaker does not replace a retry or rate limiter. Retry handles a single attempt; a rate limiter governs throughput; a circuit breaker prevents repeatedly calling a dependency during prolonged failures. Tune the measurement window, minimum call count, failure rate threshold, and open duration based on real traffic. If configured too aggressively, the breaker may trip on a few isolated errors.

While the circuit is open, the application can return `503 Service Unavailable`, use a safe fallback, or fail over per policy. Never fabricate a successful answer when reliable data is unavailable.

## 10. Controlled Fallback and Provider Failover

Fallbacks can take several forms:

- Return a temporary message asking the user to try again later.
- Return valid cached content if the task permits stale data.
- Switch to a pre-configured and pre-evaluated backup model/provider.
- Enqueue the task for deferred processing.
- Degrade functionality, such as returning deterministic retrieval results instead of asking the model to synthesize.

Switching providers is not always safe. Before failing over, verify:

- Does the backup provider support the same required modalities, tool calling, structured output, and options?
- Are the prompt and output schema compatible?
- Is the data permitted to be sent to the backup provider/region?
- Does the backup have sufficient quota, and could failover trigger a new overload there?
- Can you record which actual provider/model processed the request?

Do not automatically route sensitive data to another provider unless data policy permits it. Do not fail over to a weaker model and silently return results that violate the business contract. If no fallback has sufficient capability, return a clear unavailable status.

## 11. Handling Quota and Billing Exhaustion

Exhausted quota differs from a temporary rate limit. A project may have depleted its daily/monthly budget, hit an allocated cap, or lack active billing. These cases generally cannot be resolved by waiting a few seconds and retrying.

The application should:

- Distinguish quota exhaustion from request rate limits using provider error codes.
- Include provider, project, model, and environment in operational alerts.
- Track usage and cost near real time if provided by the provider.
- Set internal budgets per tenant/feature and alert before hitting limits.
- Maintain a workflow for authorized administrators to adjust quota/billing.
- Prevent clients from continuously retrying fixed quota errors.

Do not expose internal billing details, sensitive project IDs, or provider account specifics in public API responses. Clients only need an error code such as `AI_QUOTA_EXHAUSTED` and an appropriate message; full operational details belong in controlled logs/alerts.

## 12. Mapping Errors to HTTP Responses

The API layer should expose stable error contracts without depending directly on individual provider error codes:

| Internal Error | Suggested HTTP Status | Suggested API Error Code |
|---|---:|---|
| Provider rate limit, cannot retry immediately | `503` or `429` per API contract | `AI_RATE_LIMITED` |
| Quota/billing exhausted | `503` or matching domain error code | `AI_QUOTA_EXHAUSTED` |
| Provider overload/unavailable | `503` | `AI_PROVIDER_UNAVAILABLE` |
| Provider timeout | `504` | `AI_PROVIDER_TIMEOUT` |
| Invalid request/model option | `400` or `422` | `AI_INVALID_REQUEST` |
| Invalid server credentials/permissions | `502`/`503` on dependent API | `AI_PROVIDER_CONFIGURATION_ERROR` |
| Circuit breaker open | `503` | `AI_TEMPORARILY_UNAVAILABLE` |

Choosing `429` versus `503` for rate limits depends on the public API semantics: `429` is typically used when the client exceeds the application's own quota; `503` may fit better when an upstream server dependency is throttling the application. If returning `Retry-After` to the client, only send a wait duration the application can genuinely honor.

Do not return raw provider response bodies, authentication headers, stack traces, or billing details. Use `ProblemDetail` or an error response DTO containing `code`, `message`, `requestId`, and `retryable` where appropriate.

## 13. Observability and Alerting

To detect issues before users report errors, monitor these metrics:

- Request counts by provider/model and endpoint.
- Rates of `429`, quota exhaustion, `5xx`, timeouts, and network errors.
- Retry rate, average attempts, and requests rejected by the circuit breaker.
- `Retry-After` wait durations, backoff durations, and total request latency.
- Input/output tokens, actual usage, and estimated cost.
- Requests rejected by internal rate limiters.
- Concurrency, queue depth, thread pools, and active connections.
- Success rate of backup providers and fallbacks.

Logs/traces should include correlation ID, provider/model, error kind, status, error code, attempt number, and response ID if available. Do not log API keys, Authorization headers, full prompts, or sensitive content. Metric tags need low cardinality; avoid using user ID, request ID, or prompt text as labels.

Configure alerts based on trends and impact, such as a rapidly rising `429` rate, a circuit breaker stuck open, low remaining quota, or budget overruns. Isolated errors do not necessarily warrant urgent pages; combine error rate, request volume, and sustained duration.

## 14. Testing Limit and Outage Scenarios

Test across the adapter, policy, and service layers:

| Scenario | What to Verify |
|---|---|
| `429` rate limit with `Retry-After` | Application waits the specified duration and does not retry early. |
| `429` due to quota/billing | Does not auto-retry; returns error code and fires operational alert. |
| `503` overload | Backoff includes jitter and attempt count is capped. |
| `502`/`504` | Classified as gateway/timeout error; does not trigger infinite retry loops. |
| `401`/`403` | Does not retry with same credentials; does not leak secrets. |
| Circuit breaker open | Requests fail fast; fallback/response follows policy. |
| Incompatible backup provider | Does not forward data or return contract-violating results. |
| Timeout after tool side effect | Idempotency prevents executing the action twice. |
| Multiple instances retrying together | Jitter and limiters prevent synchronized traffic spikes. |

Unit tests use mocked exceptions and controlled clocks/random generators to verify retry policies. Integration tests can use a mock HTTP server to return scripted statuses and headers. Call real providers only in dedicated tests using isolated credentials, capped quotas, and non-sensitive data.

## 15. Common Pitfalls

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Requests keep getting `429` despite retries | It is a quota/billing limit or retries happen too soon. | Read the error code and `Retry-After`; distinguish rate limits from quota exhaustion. |
| Multiple instances retry simultaneously | Fixed delay or missing jitter. | Use exponential backoff with jitter and distributed limiters. |
| Costs spike after an outage | Repeated retries or fallbacks calling extra models. | Cap attempts, set deadlines, and track every provider call. |
| Circuit breaker opens continuously | Threshold too sensitive or provider has prolonged outage. | Review the sliding window, minimum calls, and half-open behavior. |
| Quota exhausted yet API says "try again" | Failing to separate fixed quota from temporary rate limits. | Map specific error codes and route to quota management workflow. |
| Fallback returns wrong results | Backup model differs in capabilities or schema. | Verify compatibility and validate output just like the primary provider. |
| Retries cause duplicate tool actions | Missing idempotency or lack of transaction state checks. | Implement backend idempotency for tools with side effects. |
| Logs insufficient for investigation | Status, error code, attempt, and provider/model not recorded. | Add diagnostic metadata without logging secrets or sensitive content. |

## 16. Operations Checklist for Rate Limits and Provider Outages

- [ ] Adapter distinguishes request rate limits, token limits, concurrency limits, quota, and billing exhaustion.
- [ ] Status, provider error code, and response metadata are preserved for diagnostics.
- [ ] `Retry-After` is parsed when present and not arbitrarily shortened.
- [ ] Retries use backoff, jitter, max attempts, and an overall deadline.
- [ ] Request, authentication, permission, and fixed quota errors are not retried.
- [ ] Requests with tool side effects are protected by idempotency and state checks.
- [ ] Rate limiters and concurrency limiters are enforced at appropriate levels.
- [ ] Multi-instance quotas are coordinated or allocated in a controlled manner.
- [ ] Circuit breakers have appropriate thresholds, open durations, and half-open settings.
- [ ] Fallbacks/provider failovers are compatible in capabilities, schemas, and data policies.
- [ ] Quota/billing issues have dedicated alerts and remediation workflows.
- [ ] HTTP error responses are stable and do not leak sensitive provider details.
- [ ] Metrics/logs track status, attempts, usage, latency, and breaker state.
- [ ] Tests cover `429`, `503`, `Retry-After`, quota exhaustion, timeouts, and outages.

Rate limits, quota exhaustion, and provider outages require distinct strategies. When the adapter classifies errors accurately, the application honors `Retry-After`, retries within bounds, throttles concurrency, and applies controlled circuit breakers and fallbacks, a Spring AI system recovers more reliably without generating unexpected load or cost.

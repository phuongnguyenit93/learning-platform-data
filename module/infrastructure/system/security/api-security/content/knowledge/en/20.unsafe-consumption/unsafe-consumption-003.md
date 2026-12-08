# Timeout, Retry, and Circuit Breaker for Dependencies

An API rarely processes a request alone. A service may call a database, search engine, payment provider, identity service, object storage, or multiple other microservices. When a dependency becomes slow or stops responding, waiting requests can hold threads, connections, memory, and processing slots. If clients or upstream services continue retrying without limits, a localized failure can cascade into a system-wide outage.

Timeouts, retries, and circuit breakers are three coordinated mechanisms that bound that impact:

- **Timeout** limits how long an operation is allowed to wait.
- **Retry** re-attempts a transiently failed operation when retrying is safe and time/budget remains.
- **Circuit breaker** temporarily halts calls to a dependency showing signs of failure to avoid piling load onto an already degraded system.

In API Security, these mechanisms also protect against *resource exhaustion* and retry amplification. An endpoint with valid authentication can still exhaust resources if dependencies are called for too long, retries multiply across layers, or fallbacks perform unbounded extra work. Configurations must be based on the business flow, data criticality, and fault tolerance of each dependency.

## 1. Why Can One Slow Dependency Take Down an Entire API?

Suppose `GET /api/orders/{id}` calls Order Service, Inventory Service, and Pricing Service. If every request holds a thread for 10 seconds waiting on Pricing Service, concurrent in-flight requests rise rapidly. Thread pools or connection pools can be exhausted before the service can return a response.

A more dangerous scenario occurs when multiple layers retry simultaneously:

```mermaid
flowchart TD
    A[Client sends 1 request] --> B[API Gateway]
    B --> C[Order API]
    C --> D[Pricing Service]
    D --> E[Database]
    E -->|Slow / timeout| D
    D -->|Retries 3 times| E
    C -->|Retries 3 times| D
    B -->|Retries 2 times| C
    C --> F[Threads and connections held too long]
    F --> G[Pools exhausted, latency spikes]
    G --> H[Other valid requests also fail]
```

If each layer can perform multiple attempts, the total calls hitting the dependency grow as the product of attempts across layers. For instance, a gateway trying 2 times, a service trying 3 times, and an SDK trying 3 times can produce up to 18 calls for one logical request. This is *retry amplification*.

Common consequences:

- Threads, connection pools, or workers are held for too long.
- New requests queue up and inflate p95/p99 latency.
- Synchronized retries create new traffic bursts just as the dependency recovers.
- Per-request billed providers receive duplicate calls.
- The client times out while the server continues executing work and creating side effects.
- One tenant or expensive endpoint consumes capacity needed by other features.

Do not wait until a dependency fails completely before protecting the service. Timeouts, concurrency limits, and circuit breakers must be designed before an incident occurs.

## 2. Timeouts Must Be Configured Across Multiple Layers

An HTTP call does not have just a single wait duration. Depending on the client and protocol, timings can include:

| Timeout type | What it bounds | Example |
|---|---|---|
| Connection-pool acquire timeout | Time waiting to borrow an available connection | Wait at most 100 ms to acquire a connection from the pool |
| DNS timeout | Time to resolve a hostname | Do not wait indefinitely for DNS |
| Connect timeout | Time to establish a TCP connection | Connect to provider within at most 500 ms |
| TLS handshake timeout | Time to complete the TLS handshake | Avoid holding sockets when a handshake stalls |
| Response/read timeout | Time waiting for response data or between reads, depending on client | Wait for response headers/body up to policy limit |
| Request/operation timeout | Total time for a single API call | One dependency call must not exceed 2 seconds |
| End-to-end deadline | Total time budget from request start to completion | The API request must finish within 3 seconds |

Timeout names and semantics differ across HTTP clients. Read the documentation of your library to understand whether a timeout applies to the connection, individual reads, or the entire response. Setting a `read timeout` does not necessarily bound the total duration of a long streaming response.

### End-to-End Deadlines Matter More Than Individual Timeouts

Suppose an API has a 3-second deadline and must call three dependencies sequentially. If each dependency is allowed to wait 3 seconds, the total request can stretch to 9 seconds or more. Instead, each call must use only the remaining budget:

```text
Request deadline: 3,000 ms

Authentication + authorization: 100 ms
Inventory call:                 max 700 ms
Pricing call:                   max 900 ms
Order database work:            max 800 ms
Response/serialization margin:  500 ms
```

These numbers are illustrative. Before starting a dependency call, compute the time remaining until the deadline and pick the smaller of the dependency's policy timeout and the remaining budget. Never start a retry if there is not enough time left to execute it and return a result.

Deadlines should be propagated between services via a trusted mechanism. If using an internal header such as `X-Request-Deadline`, the gateway must strip any client-supplied value and generate/cap the deadline per system policy. Do not let clients send an arbitrarily far deadline to hold resources indefinitely.

## 3. Choosing Timeouts Based on SLOs and Dependency Characteristics

No single timeout fits every dependency. An internal cache service typically needs to respond faster than a report-generating provider. Timeouts must be grounded in actual latency, the endpoint's SLO, and failure behavior when the dependency is unavailable.

Consider:

- Dependency p50, p95, and p99 latency under normal and peak load.
- End-to-end SLO of the calling endpoint.
- Whether dependencies are called sequentially or in parallel.
- Operation cost and ability to cancel in-flight work.
- Connection pools, thread pools, and provider limits.
- Expected retry time and remaining budget for subsequent steps.
- Timeout semantics: could the request have already been processed remotely?

For example, if an endpoint's SLO is 2 seconds, you cannot configure a 5-second timeout for a required dependency and expect the endpoint to consistently meet its SLO. You may need to lower the timeout, process asynchronously, cache data appropriately, or redesign the workflow.

Timeouts that are too short cause false errors during brief slowdowns. Timeouts that are too long tie up resources and amplify outages. Measure, set thresholds, roll out with observability, and tune based on metrics.

## 4. A Timeout Does Not Mean the Remote Operation Stopped

When a caller times out, it only knows it did not receive a result within the deadline. The remote server may still continue processing. For write operations, this is especially critical.

Example:

1. Order API sends a request to create a payment.
2. Payment Provider receives it and creates the transaction.
3. The response is delayed on the network.
4. Order API times out and reports an error.
5. The client resends the payment creation request.

Without an idempotency key, the system can create two transactions even though the caller observed only one timeout.

Therefore:

- Use idempotency keys for creating transactions, dispatching jobs, issuing commands, or retryable side effects.
- Bind the key to the principal/tenant, operation, and request payload per contract.
- Persist idempotency results long enough to cover retries.
- On timeout of a non-idempotent operation, query status or reconcile before issuing a new command.
- Propagate cancellation to the dependency if the client library and protocol support it, but never assume cancellation always stops remote work.

A timeout bounds how long the caller waits; idempotency and business state control the outcome when the result is uncertain.

## 5. Retry Only Transient Errors and Safe Operations

Retries can improve reliability when failures are brief. However, retrying every exception or every status code increases load and can duplicate side effects.

| Error/outcome | Typical policy |
|---|---|
| Transient DNS error, connection reset, brief connect error | May retry within limits if deadline budget remains |
| Timeout | Retry only if operation is idempotent or uses an idempotency key with controlled state |
| HTTP `502`, `503`, `504` | May retry with backoff if dependency signals transient unavailability |
| HTTP `429` | Honor `Retry-After` within deadline and retry budget |
| HTTP `400`, `401`, `403`, `404`, `422` | Typically do not retry; fix request/permissions or handle via business logic |
| Validation/business rule failure | Do not retry blindly |
| Certificate/hostname verification failure | Do not retry to bypass TLS errors; resolve configuration or trust issue |
| Circuit open | Do not call dependency; return error/fallback per policy without rapid retrying |

Some providers define specific rules. For example, `404` may indicate eventual consistency in a specific API, or `409` may indicate an in-progress state. Retry only when the provider contract explicitly designates that error as transient and repeating the operation is safe.

Do not retry `401`/`403` by repeatedly refreshing credentials if permissions were actually revoked. Never disable TLS verification to "fix" connection errors.

## 6. Exponential Backoff and Jitter

Immediate retries cause all clients encountering an error to resend requests almost simultaneously, creating a burst just when the dependency is weakest.

Exponential backoff increases the wait time after each attempt:

```text
attempt 1: send immediately
attempt 2: wait ~100 ms
attempt 3: wait ~200 ms
attempt 4: wait ~400 ms
```

These values are examples only. Basic formula:

```text
delay(n) = min(maxDelay, baseDelay * multiplier^(n - 1))
```

Add *jitter* to spread out retries. One common approach is full jitter:

```text
actualDelay = random(0, delay(n))
```

Also bound:

- Maximum attempts, clearly specifying whether the initial call counts toward `maxAttempts`.
- Total retry time not exceeding the deadline.
- Overall retry budget for the service/dependency.
- Concurrent retry requests.
- Honoring `Retry-After` without exceeding the deadline or policy.

Do not retry if the wait duration plus the next attempt's timeout exceeds the remaining deadline. Never use unbounded backoff, as requests may hold resources for far too long.

## 7. Retry Amplification and Retry Budgets

Every layer must agree on who owns retries. If the SDK, service, gateway, and client each retry independently, total calls can grow exponentially.

Example across three layers, each allowing up to 3 attempts:

```text
Client -> Gateway -> Order API -> Provider

3 x 3 x 3 = up to 27 calls to the provider
```

Ways to reduce risk:

- Designate a single layer as the primary retry owner for each dependency call.
- Other layers retry only with clear justification and while respecting the overall retry budget.
- Never immediately retry requests that received `429`.
- Set retry limits per dependency and per tenant if a single tenant can dominate workload.
- Use metrics to observe the ratio of retries to original requests.

A retry budget can be defined as a ratio—for example, total retries must not exceed 10% of original requests in a window—or as retry tokens replenished over time. When the budget is exhausted, new requests stop retrying even if the error appears transient.

A retry budget is not a client rate limit. It limits the extra load the system itself generates when a dependency degrades.

## 8. How Does a Circuit Breaker Protect a Dependency?

A circuit breaker tracks the outcome of dependency calls and transitions states when error rates or slow-call rates exceed a threshold. When the circuit is open, new requests fail fast without hitting the dependency.

Three common states:

**CLOSED** — Allows requests through and records outcomes. If failures/slow calls cross the threshold, transitions to `OPEN`.

**OPEN** — Blocks calls to the dependency for a wait duration. After the wait elapses, transitions to `HALF_OPEN`.

**HALF_OPEN** — Permits a small number of probe requests to test recovery. If enough probes succeed, closes the circuit; if they fail, reopens it.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure/slow-call threshold reached
    OPEN --> HALF_OPEN: wait duration elapsed
    HALF_OPEN --> CLOSED: permitted probes succeed
    HALF_OPEN --> OPEN: probe fails or slow threshold reached
```

A circuit breaker does not fix the dependency and does not guarantee requests will succeed. It prevents the service from continuing to overload a failing dependency, giving the rest of the system a chance to remain operational.

## 9. Meaningful Circuit Breaker Configuration

Parameters to understand:

| Parameter | Meaning |
|---|---|
| Sliding window type/size | Measurement window by call count or time duration |
| Minimum number of calls | Minimum samples required before evaluating failure rate |
| Failure rate threshold | Error percentage that opens the circuit |
| Slow call duration threshold | Duration above which a call is considered slow |
| Slow call rate threshold | Percentage of slow calls that opens the circuit |
| Wait duration in open state | Blocking period before probing `HALF_OPEN` |
| Permitted calls in half-open | Number of probes allowed while testing recovery |
| Record/ignore exceptions | Classification of which errors count as failures vs. ignored |

For instance, for an internal dependency with ~300 ms p95 latency, you might start testing with a 1-second slow-call threshold, 50% failure threshold, 20-call window, and minimum 10 calls. This is only a starting point for benchmarking; never copy this configuration across all dependencies.

Exception classification is crucial. Validation errors or rejected callers are not dependency failures and must not trip the circuit. Conversely, timeouts, connection failures, and dependency server errors typically should count. Recording every exception as a failure can cause normal business errors to open the circuit falsely.

Circuit breakers are typically configured per dependency or operation. Avoid sharing a single circuit across unrelated services if an outage in one provider would halt calls to healthy dependencies.

## 10. Differences Between Circuit Breaker, Rate Limiter, and Bulkhead

These mechanisms solve different problems and usually need to be combined:

| Mechanism | What it limits | When it rejects |
|---|---|---|
| Timeout | Wait duration of an operation | When an operation exceeds its deadline/timeout |
| Retry | Number of re-attempts | When an error is retryable but attempts/budget are exhausted |
| Circuit breaker | Calls to a degraded dependency | When the circuit is `OPEN` |
| Rate limiter | Rate of incoming requests | When caller/tenant/global quota is exceeded |
| Bulkhead/concurrency limit | Number of concurrent operations | When slots/threads/connections for the dependency are full |
| Queue bound/backpressure | Number of queued tasks | When the queue reaches capacity |

A circuit breaker does not replace a bulkhead. While a circuit is `CLOSED`, a burst of concurrent requests can still hit the dependency at once and exhaust the connection pool. A bulkhead caps concurrent calls, while a circuit breaker reacts to error/slowness trends.

A rate limiter protects the service from excessive request volume even when dependencies are healthy. Timeouts bound how long each request holds resources. These layers must work together rather than relying on a single control.

## 11. Fallbacks Must Be Safe and Never Fail Open

When a circuit is `OPEN` or a dependency times out, the application may return an error or use a fallback. Fallbacks must preserve data correctness and security.

Acceptable options:

- Return the most recent cached data if business logic permits and tenant/permission checks still apply to the cache.
- Return a `PENDING` state for asynchronous tasks instead of pretending completion.
- Disable a non-essential secondary feature and clearly inform the caller.
- Enqueue work into a bounded queue if capacity remains and a processing deadline exists.
- Return `503 Service Unavailable` or `504 Gateway Timeout` according to root cause and API contract.

Never use fallbacks like:

- Allowing the request if the authorization service fails.
- Using a default database if tenant mapping cannot be read.
- Returning `PAID` if the payment provider times out just to preserve UX.
- Reading unbounded data from another source on a cache miss.
- Returning another tenant's data or dropping the tenant filter if a dependency fails.

Fallbacks must never bypass authentication, function/object authorization, tenant isolation, or validation. For sensitive data, failing closed is usually the right choice. If stale cache is used, the cache key must include tenant/security context, data must still be within freshness bounds, and access permissions must be verified before returning it.

## 12. HTTP Statuses and Communicating Dependency Errors

Responses should help clients understand whether they can retry or need to fix their request:

| Scenario | Common status | Notes |
|---|---|---|
| Invalid request | `400` or `422` | Do not auto-retry |
| Missing caller credentials | `401` | Re-authenticate per auth flow |
| Caller lacks permission | `403` | Do not retry to bypass authorization |
| Caller exceeded quota | `429` | May include `Retry-After` |
| Dependency temporarily unavailable / circuit `OPEN` | `503` | May include `Retry-After` if an estimate exists |
| Upstream did not respond within deadline | `504` | Gateway/service timed out waiting on upstream |
| Asynchronous business state in progress | `202` or contract-defined response | Used when work is accepted asynchronously |

Never return stack traces, internal hostnames, provider credentials, or topology details. Responses may include a stable error code like `DEPENDENCY_UNAVAILABLE` and a correlation ID. Internal logs record dependency name, timeout class, circuit state, and trace ID without logging tokens or sensitive payloads.

## 13. Resilience4j Configuration Example

The YAML below illustrates a dedicated policy for `pricingService`. Values must be benchmarked against actual SLOs and metrics:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      pricingService:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallDurationThreshold: 1s
        slowCallRateThreshold: 50
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 3
        automaticTransitionFromOpenToHalfOpenEnabled: true
        ignoreExceptions:
          - com.example.api.InvalidRequestException
          - com.example.api.AuthorizationDeniedException
  retry:
    instances:
      pricingService:
        maxAttempts: 3
        waitDuration: 100ms
        enableExponentialBackoff: true
        exponentialBackoffMultiplier: 2
        enableRandomizedWait: true
        randomizedWaitFactor: 0.5
        retryExceptions:
          - java.io.IOException
          - java.util.concurrent.TimeoutException
        ignoreExceptions:
          - com.example.api.InvalidRequestException
          - com.example.api.AuthorizationDeniedException
```

In Resilience4j, `maxAttempts` typically includes the initial call; `maxAttempts: 3` means at most one initial call and two retries. Verify library version and actual behavior before applying. The exception list above is illustrative; provider failures may be represented by other exceptions or require an HTTP status predicate.

Do not retry every `IOException` if that exception can represent a non-transient error. Classify errors accurately and retry only idempotent operations. Circuit breaker configuration must account for timeouts thrown by the HTTP client; if a timeout is swallowed into a success fallback before reaching the breaker, the circuit may fail to recognize errors accurately.

## 14. WebClient Example with Timeouts

With Spring WebFlux and Reactor Netty, you can configure connect timeouts, response timeouts, and publisher deadlines. Illustrative example:

```java
@Configuration
class PricingHttpClientConfiguration {

    @Bean
    WebClient pricingWebClient(WebClient.Builder builder) {
        HttpClient httpClient = HttpClient.create()
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
                .responseTimeout(Duration.ofSeconds(2));

        return builder
                .baseUrl("https://pricing.internal.example.test")
                .clientConnector(new ReactorClientHttpConnector(httpClient))
                .build();
    }
}
```

When calling:

```java
Mono<PricingResponse> getPrice(String sku, Duration remainingBudget) {
    Duration operationLimit = Duration.ofSeconds(2);
    Duration timeout = remainingBudget.compareTo(operationLimit) < 0
            ? remainingBudget
            : operationLimit;

    if (timeout.isZero() || timeout.isNegative()) {
        return Mono.error(new RequestDeadlineExceededException());
    }

    return pricingWebClient.get()
            .uri("/api/prices/{sku}", sku)
            .retrieve()
            .bodyToMono(PricingResponse.class)
            .timeout(timeout);
}
```

The example needs error mapping and retry/circuit breaker integration per application policy. `responseTimeout` in Reactor Netty bounds response waiting per client semantics; `Mono.timeout` bounds the publisher at the operation level. Verify behavior with streaming responses and cancellation. Never treat a publisher timeout as proof that the remote server stopped processing.

Do not set the base URL from client data. For fixed dependencies, configure destinations inside the service and enforce egress controls. If destinations are dynamic, dedicated SSRF protection must be applied.

## 15. Ordering Retry, Circuit Breaker, Timeout, and Bulkhead

Decorator ordering changes how many failures the circuit breaker records. For example:

- **CircuitBreaker inside Retry**: each attempt passes through the breaker; failed retries may count as multiple failures.
- **Retry inside CircuitBreaker**: the breaker observes the overall logical operation; only the final outcome may be recorded.

There is no single right order for every case. Choose based on measurement goals and test against the exact library version used. What matters is that timeouts cover both individual calls and the overall operation; retries do not exceed the deadline; the circuit breaker receives real error/slow-call signals; and the bulkhead limits concurrent calls.

A common conceptual order:

1. Check authentication, authorization, and quotas before calling the dependency.
2. Reserve a bulkhead/concurrency slot.
3. Execute each attempt with a timeout smaller than the remaining deadline.
4. Retry transient errors if the operation is safe and retry budget remains.
5. Let the circuit breaker decide whether new calls are permitted per policy.
6. Release the slot and record metrics/audits across all success, error, and cancellation paths.

In code, ensure semaphores/permits are released in `finally` or reactive termination hooks. Do not hold a slot while sleeping during backoff between retries unless your bulkhead design intentionally holds reservations. Holding slots while sleeping can exhaust concurrency with no active call in flight.

## 16. Never Let Retries or Fallbacks Bypass Security Policy

Every retry attempt must remain bound to the same principal, tenant, action, and object scope. Some failures may cause contexts to change or credentials to expire during retries.

Rules:

- Never retry using a broader service account just because the caller's credentials were rejected.
- Never omit tenant filters in fallback or cache-read paths.
- Never automatically expand scopes when refreshing tokens or service credentials fails.
- For asynchronous jobs, workers must authenticate workload identity and validate tenant/job scope before side effects.
- If permissions are revoked between attempts, subsequent attempts must obey the updated policy; do not retain stale permissions indefinitely in long-lived contexts.
- Never store raw tokens or credentials in retry contexts, queue metadata, or exceptions.

Retry is a reliability mechanism, not a privilege-recovery mechanism. Authorization failures must be handled as security decisions, not transient network errors.

## 17. Metrics and Alerting

To know whether policies are working, monitor per dependency and endpoint:

| Metric | Meaning |
|---|---|
| Request count and success/error rate | Dependency usage and error ratio |
| Timeout count by type | Connect, response, operation, or deadline timeouts |
| Retry attempts / original calls | Extra load ratio generated by retries |
| Retry budget exhausted | Requests no longer permitted to retry |
| Circuit state transitions | `CLOSED` → `OPEN` → `HALF_OPEN` → `CLOSED` transitions |
| Circuit rejected calls | Requests rejected because the circuit is `OPEN` |
| Slow-call rate | Share of calls exceeding the latency threshold |
| Bulkhead rejected / active permits | Contention and saturation levels |
| Connection pool pending/acquired | Pressure acquiring connections |
| Queue depth/oldest age | Work backlog and backpressure |
| Fallback count | Degree of reliance on degraded paths |
| Tenant-level usage | Detecting noisy neighbors and fairness allocation |

Metric labels should include dependency name, operation, and outcome. Avoid putting tokens, emails, user IDs, object IDs, or high-cardinality raw tenant identifiers into metric labels. If per-tenant analysis is required, use safe aggregation or controlled logs/audits.

Alert when timeouts rise, retry ratios exceed thresholds, circuits stay open, half-open probes repeatedly fail, pool pending counts climb, or fallbacks trigger too often. An open circuit is an operational signal, not necessarily a security flaw; correlate it with traffic, deployments, and provider status.

## 18. Testing Timeouts, Retries, and Circuit Breakers

Unit-testing policies is not enough. Integration tests are needed against simulated dependencies that can delay, fail, recover, and process side effects.

| Scenario | Expected outcome |
|---|---|
| Dependency responds within timeout | Request completes normally |
| DNS/connect slower than threshold | Call ends on timeout; pool/permit is released |
| Response slower than operation deadline | Request stops waiting; no retry starts if budget is exhausted |
| Dependency returns transient `503` | Bounded retry with backoff if operation is safe |
| Dependency returns `400` or `403` | No retry |
| Dependency returns `429` with `Retry-After` | Wait per policy and deadline; no immediate retry |
| POST times out after remote processing | Idempotency prevents duplicate side effects |
| Many concurrent requests fail | Retry jitter and budgets curb retry storms |
| Circuit crosses failure threshold | Transitions to `OPEN` and fails fast on new calls |
| Circuit in `HALF_OPEN` | Only configured probe count passes through |
| Dependency recovers | Circuit closes per success criteria |
| Bulkhead runs out of slots | Requests rejected safely; other threads/connections are not exhausted |
| Fallback is triggered | Tenant, permissions, and data freshness are preserved |
| Authorization service fails | Sensitive requests fail closed without calling business dependencies |
| Client cancels request | Work is cancelled where supported; permits are not held indefinitely |
| Multi-layer retries | Total calls do not exceed expected retry budget |

Use WireMock, MockWebServer, or equivalent test servers to control response delays, statuses, and connection closes. Use virtual clocks when testing backoff/circuit timings if supported by the library. For concurrency, run parallel requests to verify actual semaphores, pools, and state transitions.

Never run fault injection or stress tests against production providers without approval and impact bounds. Use sandboxes or mocked dependencies to verify timeouts, retry storms, and circuit recovery.

## 19. Rollout and Operating When a Circuit Opens

Roll out policies dependency-by-dependency instead of enabling one global configuration across the entire system:

1. Measure baseline latency/errors and connection pools before making changes.
2. Set initial timeouts from SLOs, then monitor for false-positive timeouts.
3. Enable retries for selected transient errors and idempotent operations; measure retry ratios.
4. Enable circuit breakers with sufficient minimum sample thresholds and observe state transitions.
5. Add bulkheads/concurrency limits if a dependency can still be overwhelmed.
6. Verify fallbacks, status codes, and alerts in staging.
7. Roll out gradually while keeping rollback configurations/feature flags ready.

When a circuit stays open for an extended period:

- Check dependency health, latency, and errors.
- Check connection pools, DNS, TLS, networking, and recent configuration changes.
- Check whether retry ratios are amplifying load.
- Do not repeatedly force the circuit closed while the dependency is still failing; doing so generates extra traffic.
- When the dependency recovers, allow `HALF_OPEN` probes to verify health before restoring full traffic.
- If manual intervention is necessary, log the reason and actor; never permanently disable breakers to mask errors.

## 20. Implementation Checklist

- [ ] Each dependency has its own timeout and the endpoint's end-to-end deadline is defined.
- [ ] Connection, DNS, TLS, response, and operation timeouts have clear semantics in the HTTP client.
- [ ] Deadlines are propagated with bounds; clients cannot request infinite time.
- [ ] Timeouts are not mistaken for stopped remote operations; writes use idempotency/reconciliation.
- [ ] Retries apply only to transient failures and safe operations.
- [ ] Backoff includes exponential delay, jitter, max attempts, and an overall retry budget.
- [ ] `Retry-After` is respected within policy/deadline limits.
- [ ] Authentication, authorization, validation, and TLS trust failures are never retried.
- [ ] Only one layer owns primary retries; retry amplification is prevented.
- [ ] Circuit breakers configure sliding windows, minimum calls, failure/slow thresholds, and `HALF_OPEN` probes.
- [ ] Business exceptions are excluded from failure counts; timeouts/dependency errors are classified properly.
- [ ] Bulkheads, connection pools, and queues have independent bounds.
- [ ] Fallbacks never fail open and never drop tenant filters or authorization.
- [ ] Retries and fallbacks preserve principal, tenant, and operation scope.
- [ ] Metrics, alerts, and dashboards cover timeouts, retries, circuits, pools, queues, and tenant usage.
- [ ] Tests cover delays, transient errors, retry storms, duplicate side effects, circuit recovery, and cancellation.
- [ ] Rollout, kill/rollback switches, and operational runbooks are clearly documented.

## Conclusion

Timeouts cap how long a dependency can hold resources; retries recover from transient failures within idempotency, deadline, and retry budget bounds; circuit breakers prevent requests from piling onto a degraded dependency. These mechanisms must pair with bulkheads, rate limits, and queue bounds to protect capacity. Fallbacks must preserve authentication, authorization, and tenant isolation. When policies are measured via latency, errors, retry ratios, circuit state, and pool saturation, services can degrade gracefully instead of letting one dependency bring down the entire API.

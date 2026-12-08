# Rate Limiters, Circuit Breakers, and Timeouts

APIs must protect both sides of a request: callers must not consume resources beyond allocated limits, and a slow or failing dependency must not bring down the entire service. A rate limiter controls the rate of requests or operations; a circuit breaker stops calling an unhealthy dependency; a timeout bounds how long an operation waits. These three mechanisms solve distinct problems and must work alongside authentication, authorization, quotas, retries, and observability.

In Spring APIs, rate limiting can be enforced at the API gateway or inside the service using token/bucket algorithms, Redis, or Resilience4j. Circuit breakers and timeouts are typically wrapped around dependency calls such as payment providers, database proxies, identity providers, or internal services. Proper configuration helps APIs fail gracefully, preserve resources for other callers, and avoid retry storms.

## 1. Distinguishing the Three Mechanisms

| Mechanism | What It Protects | Effect When Threshold Triggers | Example |
|---|---|---|---|
| Rate limiter | Traffic per caller, tenant, route, or dependency | Rejects new requests or delays them for a bounded period | 100 requests/minute per API client |
| Circuit breaker | Dependencies experiencing high error or slow-call rates | Temporarily halts calls to the dependency and transitions to controlled probing | Payment provider timing out repeatedly |
| Timeout | Time an operation is allowed to wait | Cancels or stops waiting for the result after a deadline | Upstream connect max 500 ms, total call max 2 seconds |

Rate limiters do not detect failing dependencies. Circuit breakers do not cap how many requests a single user can send to the API. Timeouts do not stop a caller from sending thousands of concurrent requests. Most systems require all three.

### 1.1. Inbound and Outbound Rate Limits

Inbound rate limits protect the API from callers sending too many requests. Outbound rate limits protect dependency or external-provider quotas. Both layers can coexist:

- Inbound: each user, client, or tenant can call `GET /orders` up to N times per window.
- Outbound: the service as a whole calls the payment provider within contractual quotas.
- Concurrency limit: caps simultaneously executing operations to prevent thread/connection pool exhaustion.

Do not use a single bucket for all three purposes. Caller quotas and provider quotas have different scopes, keys, and failure responses.

## 2. Rate Limiting in APIs

Rate limiting caps the number of requests or operations within a time interval. Goals include preventing brute-force attacks, protecting expensive endpoints, sharing capacity fairly across tenants, and honoring upstream quotas.

Endpoints should have policies tailored to their cost and risk:

| Endpoint Group | Dimensions to Consider | Reason |
|---|---|---|
| Login, OTP, password reset | Account reference, IP, device/client | Mitigate credential stuffing and OTP abuse |
| Standard read APIs | Principal, API client, tenant | Fair sharing and anti-scraping |
| Search/report/export | Principal, tenant, route, concurrency | High CPU/DB query costs |
| Payment/refund | Client, tenant, operation, and business quota | Financial protection and downstream limits |
| Webhook ingestion | Producer identity, tenant, event type | Flood prevention and queue bounds |
| Admin/security operations | Principal, action, target | Reduce brute-force or privilege abuse risk |

Rate limiting is a resource-protection control. Callers must still pass authentication and authorization before executing business logic. Never treat remaining quota as proof that a caller is authorized to access a resource.

## 3. Choosing a Rate-Limiting Algorithm

| Algorithm | How It Works | Pros | Cons |
|---|---|---|---|
| Fixed window counter | Counts requests per fixed time window | Simple, minimal state | Allows bursts across adjacent window boundaries |
| Sliding log | Stores timestamps of every request in a sliding window | Accurate over the window | Higher memory and storage operations |
| Sliding window counter | Combines counters from current and previous windows | Smoother approximation than fixed window | Requires weighted calculation and safe concurrency |
| Token bucket | Refills tokens steadily; each request consumes a token | Allows bounded bursts, models quotas well | Requires bucket state and atomic updates |
| Leaky bucket | Processes requests at a steady rate or bounded queue | Smooths out bursts | Can add latency; requires queue caps |

Token bucket typically fits APIs that allow short bursts while capping average throughput. For example, a bucket with capacity 60 tokens refilling at 1 token/second permits bursts up to 60 requests and roughly 60 requests/minute on average.

### 3.1. Fixed Windows Can Burst at Boundaries

Suppose the limit is 100 requests per minute. A caller sends 100 requests at 12:00:59 and another 100 at 12:01:00. Both batches may be accepted despite arriving one second apart. On expensive endpoints, this spike can overwhelm capacity.

Sliding windows or token buckets mitigate this issue. Choose the algorithm based on actual traffic risks rather than configuration simplicity alone.

### 3.2. Bucket Updates Must Be Atomic

If concurrent requests read a counter, see remaining quota, and increment independently, total requests can exceed the limit. Across multiple threads or instances, checking and consuming tokens must be atomic.

With Redis, use Lua scripts or appropriate atomic primitives to read, refill, and update the bucket in one operation. Never implement it as separate `GET`, Java calculation, and `SET` commands when multiple instances share keys.

## 4. Choosing Safe Rate-Limit Keys

Rate limiters are fair and bypass-resistant only when keys reflect the true principal or quota scope. A policy can combine dimensions:

```text
rl:{environment}:{route}:{principal-ref}
rl:{environment}:{route}:{tenant-ref}
rl:{environment}:{provider}:{operation}
```

Guidelines:

- Prefer authenticated user/client identities for per-caller quotas.
- Use verified tenant context, never an arbitrary `tenantId` from the request body.
- Trust `X-Forwarded-For` only from trusted proxies; never trust the first client-supplied IP.
- For API keys, use a keyed reference/hash rather than storing raw keys in Redis keys or logs.
- Avoid rate limiting solely by IP, because NAT aggregates legitimate users and attackers distribute across IPs.
- Use route templates instead of raw URLs with IDs to avoid creating unbounded buckets.
- Combine per-principal limits with global system limits on expensive endpoints.

For unauthenticated callers, edge IP or fingerprint limits can reduce pre-auth abuse. Once authenticated, enforce principal/client/tenant quotas. Never key off self-asserted client identity headers.

### 4.1. Avoiding Key Collisions and Unbounded Cardinality

Namespace keys with environment, service, route class, and relevant dimensions. Never concatenate unbounded raw input into keys. Normalize and bound lengths; use HMAC or keyed hashes for identifiers that require pseudonymization.

Never create separate buckets per path containing resource IDs if the policy is logically per-route. Attackers can exploit that to create millions of keys and exhaust Redis memory.

## 5. Responding When Rate Limits Are Exceeded

HTTP `429 Too Many Requests` is appropriate when callers exceed quotas. Include `Retry-After` so clients know when to retry:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 18
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limit-exceeded",
  "title": "Too many requests",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "retryAfterSeconds": 18
}
```

Never return internal quota keys, API keys, other users' IDs, or sensitive policy details. `Retry-After` should reflect when retries can succeed per the algorithm; clients should apply backoff and jitter rather than hammering continuously.

Rate limits from upstream dependencies may require a different response. If your service hits an upstream provider quota, the caller did not necessarily exceed their own quota; usually this is a dependency/service availability issue and may map to `503` per API contract.

## 6. Rate Limiters with Resilience4j in Spring Boot

Resilience4j provides an in-JVM `RateLimiter`. Its Spring Boot integration supports annotations and configuration. Add the starter matching your Spring Boot version—typically `resilience4j-spring-boot3` for Spring Boot 3—along with Actuator/Micrometer if metrics are needed.

Configuration example:

```yaml
resilience4j:
  ratelimiter:
    instances:
      catalogRead:
        limitForPeriod: 20
        limitRefreshPeriod: 1s
        timeoutDuration: 0
        registerHealthIndicator: true
```

Settings:

- `limitForPeriod`: permits granted per refresh period.
- `limitRefreshPeriod`: quota refresh interval.
- `timeoutDuration`: wait time for a permit; `0` fails immediately when exhausted.
- `registerHealthIndicator`: registers a health indicator when Actuator is configured accordingly.

Service example:

```java
@Service
public class CatalogService {

    @RateLimiter(name = "catalogRead", fallbackMethod = "rateLimited")
    public ProductView getProduct(String productId) {
        return catalogRepository.findViewById(productId)
                .orElseThrow(ProductNotFoundException::new);
    }

    private ProductView rateLimited(
            String productId,
            RequestNotPermitted exception) {
        throw new ApiRateLimitException("Catalog read limit exceeded");
    }
}
```

`RequestNotPermitted` is Resilience4j's `RateLimiter` exception. Controller advice can map `ApiRateLimitException` to `429` and `Retry-After`. Never expose stack traces or internal limiter details to callers.

### 6.1. Limitations of Local Rate Limiters

An in-JVM `RateLimiter` tracks state separately per instance. Across 5 pods each allowing 20 requests/second, total capacity reaches roughly 100 requests/second under even load balancing. That is not a cluster-wide quota.

Use local limiters to protect individual instances or as a fast defensive layer. Use gateways, Redis, or a distributed rate-limiting service when quotas must be shared across instances. Layers can be combined:

- Edge limits by IP and connection.
- Gateway/distributed limits by API client or tenant.
- Local limiters protecting per-instance CPU/thread pools.
- Dependency limiters matching provider quotas.

Never assume `@RateLimiter` creates a distributed quota automatically. Understand where state lives and how your implementation scales.

### 6.2. Annotation Scope and Spring Proxies

A single `catalogRead` instance in Resilience4j enforces one shared quota across all calls passing through that instance in one JVM. Annotations do not automatically partition buckets per user, API key, or tenant. If per-principal/per-tenant quotas are needed, extract the verified identity at the gateway/filter/service boundary and use a keyed limiter—typically gateway-level or Redis-backed with atomic operations.

Additionally, Spring annotations rely on proxies/AOP. A method in the same bean calling another method annotated with `@RateLimiter`, `@CircuitBreaker`, or `@TimeLimiter` can bypass the proxy so the aspect never runs. Place protected operations in separate beans or invoke via Spring proxies per framework patterns, and write integration tests to verify annotations actually execute.

## 7. Circuit Breakers and Their States

A circuit breaker tracks dependency call outcomes and pauses calls when failure rates or slow-call rates exceed thresholds. Resilience4j uses three primary states:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure/slow-call threshold reached
    OPEN --> HALF_OPEN: Wait duration elapsed
    HALF_OPEN --> CLOSED: Probe calls succeed
    HALF_OPEN --> OPEN: Probe calls fail
```

- **CLOSED:** requests flow to the dependency; the breaker records successes, failures, and slow calls.
- **OPEN:** requests fail fast with `CallNotPermittedException`, avoiding further load on the dependency.
- **HALF_OPEN:** only a limited number of probe calls are allowed to test whether the dependency has recovered.

A circuit breaker neither fixes the dependency nor cancels in-flight requests. Timeouts remain essential so hung calls finish within bounded time.

### 7.1. Configuring CircuitBreaker with Resilience4j

```yaml
resilience4j:
  circuitbreaker:
    instances:
      paymentProvider:
        slidingWindowType: TIME_BASED
        slidingWindowSize: 10
        minimumNumberOfCalls: 20
        failureRateThreshold: 50
        slowCallRateThreshold: 50
        slowCallDurationThreshold: 2s
        waitDurationInOpenState: 15s
        permittedNumberOfCallsInHalfOpenState: 5
        automaticTransitionFromOpenToHalfOpenEnabled: true
```

These values are only starting illustrations, not universal thresholds. Measure real latency, traffic volume, and SLOs before choosing window sizes, minimum call counts, and thresholds.

Key parameters:

- `slidingWindowType`: count-based or time-based window.
- `slidingWindowSize`: number of calls or seconds in the window.
- `minimumNumberOfCalls`: minimum calls before failure rate is evaluated.
- `failureRateThreshold`: percentage of failures that opens the circuit.
- `slowCallRateThreshold` and `slowCallDurationThreshold`: slow-call percentage and duration thresholds.
- `waitDurationInOpenState`: duration to stay OPEN before allowing probes.
- `permittedNumberOfCallsInHalfOpenState`: number of probe calls permitted.

If `minimumNumberOfCalls` is too low, a handful of early errors can trip the circuit prematurely. If too high, the breaker reacts slowly under low traffic. Tune based on traffic volume and dependency failure impact.

### 7.2. Choosing Which Exceptions Count as Failures

Not every error reflects an unhealthy dependency. For example:

- `400` caused by malformed caller payloads should usually not count as a dependency failure.
- `401` or `403` from upstream may indicate credential/configuration issues; monitor separately and decide intentionally whether to trip the breaker.
- `429` from upstream signals quota exhaustion; it may need separate limiting/backoff.
- `5xx`, connection errors, and timeouts are typically valid failures.
- Business rejections may be legitimate outcomes rather than availability failures.

Resilience4j lets you configure ignored vs. recorded exceptions. Define this classification explicitly; if every exception counts as a failure, bad client input can trip the circuit and block valid traffic.

## 8. Circuit Breakers in Spring Services

Annotation usage example:

```java
@Service
public class PaymentGateway {

    private final PaymentClient client;

    public PaymentGateway(PaymentClient client) {
        this.client = client;
    }

    @CircuitBreaker(name = "paymentProvider", fallbackMethod = "paymentFallback")
    public PaymentResult authorize(AuthorizePayment command) {
        return client.authorize(command);
    }

    private PaymentResult paymentFallback(
            AuthorizePayment command,
            Throwable cause) {
        if (cause instanceof CallNotPermittedException) {
            throw new PaymentDependencyUnavailableException("Payment provider circuit is open");
        }
        throw new PaymentDependencyUnavailableException("Payment provider is unavailable");
    }
}
```

The fallback in this example never fakes a successful payment. For payments, returning "success" without upstream confirmation causes financial discrepancies. Return a temporary error, move the operation into a controlled pending state, or apply reconciliation/idempotency.

Resilience4j fallback methods must match the original method's parameters plus the trailing exception parameter. In real applications, classify specific exceptions and avoid hiding root causes that require alerts. Never catch `Throwable` and return default data for every failure without analysis.

## 9. Layered Timeouts

Timeouts cap waiting duration, yet a single HTTP call spans multiple phases:

1. Acquiring a connection from the pool.
2. DNS lookup.
3. TCP connect.
4. TLS handshake.
5. Sending the request.
6. Waiting for response headers and body.
7. Parsing the response and processing in the service.

One overall timeout does not replace per-phase timeouts. If you only set a read timeout while the connection pool is exhausted, requests can still stall waiting before sending.

### 9.1. Designing a Timeout Budget

Timeouts must fit within the end-to-end latency budget of the request. Illustrative example:

| Layer | Budget |
|---|---:|
| Connect to upstream | 500 ms |
| Wait for upstream response | 1.5 s |
| Total dependency operation | 2.0 s |
| API processing and serialization | 2.5 s |
| Gateway timeout | 3.0 s |
| Client timeout | 3.5 s |

These numbers illustrate budget ordering only. Real totals must account for queueing, authentication, database work, retries, and response serialization. Dependency timeouts should be shorter than the API's overall deadline so the service still has time to return a controlled response.

Never set the exact same timeout across every layer. If the gateway disconnects before the backend finishes, the backend may keep executing and produce side effects even though the caller saw a timeout. Propagate deadlines/cancellation where supported and design operations for idempotency.

### 9.2. Distinguishing Timeout from Cancellation

A timeout may only stop the caller from waiting; it does not guarantee that thread work or upstream processing has stopped. Blocking JDBC calls or libraries ignoring interrupts can keep running after the request times out.

Verify cancellation propagation, connection release, and cleanup. For write operations, a client timeout does not prove the transaction rolled back; the outcome may be ambiguous. Use idempotency keys, operation status checks, or reconciliation so clients can query results safely.

## 10. Timeouts with WebClient/Reactor Netty

With `WebClient`, configure connect and response timeouts on Reactor Netty alongside Reactor's `timeout()` to bound overall publisher duration.

```java
@Configuration
public class HttpClientConfiguration {

    @Bean
    WebClient paymentWebClient() {
        HttpClient httpClient = HttpClient.create()
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
                .responseTimeout(Duration.ofMillis(1500));

        return WebClient.builder()
                .baseUrl("https://payments.example.test")
                .clientConnector(new ReactorClientHttpConnector(httpClient))
                .build();
    }
}
```

Bounding total operation time:

```java
public Mono<PaymentResponse> authorize(PaymentRequest request) {
    return paymentWebClient.post()
            .uri("/v1/authorizations")
            .bodyValue(request)
            .retrieve()
            .bodyToMono(PaymentResponse.class)
            .timeout(Duration.ofSeconds(2));
}
```

Reactor Netty's `responseTimeout` and Reactor's `timeout()` have different semantics: one limits network response/read wait at the client layer, while the other limits the overall publisher lifecycle. Consult documentation for your exact Reactor Netty version and test cancellation over real transport.

Never feed arbitrary URLs from request payloads into `WebClient`. Base URLs, TLS trust, and egress destinations must be configured/allowlisted to prevent SSRF. Timeouts do not mitigate SSRF; they only bound wait duration.

## 11. TimeLimiter for Asynchronous Operations

Resilience4j `TimeLimiter` fits `Future`/`CompletionStage` when bounding asynchronous waits. For Reactor `Mono`/`Flux`, use the `timeout()` operator or the corresponding reactive integration rather than mechanically applying annotations to every return type.

`CompletableFuture` example:

```java
@Service
public class RiskCheckService {

    @TimeLimiter(name = "riskCheck", fallbackMethod = "riskCheckTimeout")
    public CompletableFuture<RiskResult> checkAsync(RiskRequest request) {
        return CompletableFuture.supplyAsync(
                () -> riskClient.check(request), riskExecutor);
    }

    private CompletableFuture<RiskResult> riskCheckTimeout(
            RiskRequest request,
            TimeoutException exception) {
        return CompletableFuture.failedFuture(
                new RiskDependencyTimeoutException("Risk check timed out", exception));
    }
}
```

`cancelRunningFuture` can request cancellation of the `Future` on timeout, though actual interruption depends on whether the executor and task honor interrupts. Never assume a timeout automatically aborts underlying I/O or transactions.

## 12. Combining RateLimiter, CircuitBreaker, Timeout, and Retry

An outbound flow can compose controls in an intentional order:

```mermaid
flowchart TD
    A[API request] --> B[Authentication / Authorization]
    B --> C[Inbound rate limit]
    C --> D[Validation and business checks]
    D --> E[Dependency concurrency / outbound quota]
    E --> F[Circuit breaker]
    F --> G[Timeout-bound upstream call]
    G --> H[Classify result]
    H --> I[Response or controlled fallback]
```

Resilience4j decorator ordering alters behavior. For instance, retry inside circuit breaker lets the breaker observe one overall operation; circuit breaker inside retry records each individual attempt. Choose the ordering matching how you want failures measured, and do not rely on implicit annotation ordering without checking aspect configuration.

### 12.1. Retry Only When the Operation Is Safe

Retries help ride out transient errors, yet they also multiply load on dependencies. Retry only identified transient errors, cap attempts, use exponential backoff with jitter, and enforce retry budgets.

For write or payment requests:

- Retry only if the operation is idempotent or guarded by a server-verified idempotency key.
- Timeouts can happen after upstream has committed; never replay as though the first attempt definitely failed.
- Never retry validation, authentication, or authorization errors.
- Never keep retrying while the circuit breaker is OPEN.
- Honor upstream `Retry-After` headers when contracts require it.

Never configure unbounded retries. One inbound request can fan out into many outbound calls, pushing an overloaded dependency further down.

### 12.2. Bulkheads and Concurrency Limits

Rate limiters cap request rate, yet 10 requests/second can still exhaust resources if each request holds a connection for 30 seconds. Bulkheads/concurrency limits bound simultaneous in-flight operations or isolate thread/connection pools per dependency.

Combine them:

- Rate limit to cap arrival rates.
- Bulkhead to cap concurrent in-flight calls.
- Timeouts to free slow operations.
- Circuit breakers to stop calling unhealthy dependencies.

All controls should share a coherent budget so long queues or prolonged thread holds do not build up.

## 13. Safe Fallbacks

Fallbacks are appropriate only when degraded behavior is acceptable to the business. Examples:

| Use Case | Potentially Appropriate Fallback | What to Avoid |
|---|---|---|
| Catalog read | Latest cached data marked stale | Returning cross-tenant or dangerously expired data |
| Feature/config read | Authenticated, versioned config snapshot | Defaulting to open permissions or disabling security checks |
| Payment authorization | Return pending/unknown and reconcile | Faking success without confirmation |
| Permission/identity lookup | Fail closed or reject temporarily | Allowing requests because the auth service timed out |
| Audit/security events | Durable buffer or block operation per policy | Silently dropping mandatory audit records |
| Search/report | Limited degraded response or `503` | Returning partial results disguised as complete |

Fallbacks must never bypass authentication, authorization, tenant isolation, validation, or auditing. If a dependency decides access permissions and cannot be verified, fail closed by default unless an explicitly evaluated fallback policy exists.

## 14. Mapping Errors to HTTP Responses

| Cause | Suggested HTTP Response | Notes |
|---|---|---|
| Caller exceeded inbound rate limit | `429 Too Many Requests` | May include `Retry-After` |
| Dependency timeout | `504 Gateway Timeout` or `503` per contract | Never disclose hosts or stack traces |
| Circuit breaker OPEN | `503 Service Unavailable` | May return cautious retry guidance |
| Provider outbound quota hit | `503` or defined business error code | Do not blame the caller when the quota is service-wide |
| Bulkhead/concurrency limit | `503` or `429` per limit layer | Distinguish caller quota from service capacity |
| Validation failure | `400 Bad Request` or `422` per contract | Do not count as a dependency failure |
| Authentication/authorization failure | `401`/`403` | Never fall back to allowing access |

Never expose exception classes, upstream URLs, internal IPs, credentials, or sensitive circuit-state details to clients. Use stable error codes and correlation IDs for operator log lookup.

## 15. Combined Resilience4j Configuration

Example configuring multiple instances:

```yaml
resilience4j:
  ratelimiter:
    instances:
      catalogRead:
        limitForPeriod: 20
        limitRefreshPeriod: 1s
        timeoutDuration: 0

  circuitbreaker:
    instances:
      paymentProvider:
        slidingWindowType: TIME_BASED
        slidingWindowSize: 10
        minimumNumberOfCalls: 20
        failureRateThreshold: 50
        slowCallRateThreshold: 50
        slowCallDurationThreshold: 2s
        waitDurationInOpenState: 15s
        permittedNumberOfCallsInHalfOpenState: 5

  timelimiter:
    instances:
      riskCheck:
        timeoutDuration: 2s
        cancelRunningFuture: true
```

Name instances after dependencies or use cases so dashboards and logs stay clear. Never share one circuit breaker across dependencies with differing behaviors and SLOs. Never pick thresholds by guesswork; measure latency distributions, error rates, throughput, and capacity before tuning.

## 16. Observability: Metrics, Logs, and Traces

Resilience patterns are only useful when you can observe how they behave.

### 16.1. Metrics to Track

- Rate limiter: allowed/denied counts, available permits, wait times.
- Circuit breaker: state, failure rate, slow-call rate, buffered calls, not-permitted calls.
- Timeout: timeout count, duration, cancellation outcomes.
- Dependencies: p50/p95/p99 latency, error rates, connection pool saturation.
- Retries: attempts, exhausted retries, retry delays, final outcome.
- Bulkheads: concurrent calls, available permits, rejected calls.

Micrometer/Actuator can export Resilience4j metrics when dependencies and registries are configured properly. Protect Actuator endpoints; never expose sensitive health details, environments, or metrics to arbitrary callers.

### 16.2. Structured Logs

A rate-limit event might log:

```json
{
  "event": "api.rate_limit.denied",
  "route": "/api/reports/export",
  "policy": "export-per-tenant",
  "principal_ref": "usr_hmac_92ab",
  "tenant_ref": "tnt_hmac_14ef",
  "status": 429,
  "retry_after_seconds": 30,
  "request_id": "req_91b7"
}
```

Dependency event:

```json
{
  "event": "dependency.circuit_open",
  "dependency": "payment-provider",
  "failure_rate_percent": 62,
  "slow_call_rate_percent": 55,
  "state": "OPEN",
  "request_id": "req_5a01"
}
```

Never log access tokens, API keys, raw rate-limit keys, or sensitive payloads. Use route templates and pseudonymized references; avoid metric labels containing user IDs or resource IDs that create unbounded cardinality.

### 16.3. Useful Alerts

- Sudden spikes in `429` rates on login, OTP, payment, or export routes.
- Circuit breakers tripping repeatedly or failing to recover.
- Rising slow-call rates even while failure rates stay low.
- Timeouts rising alongside connection pool saturation.
- Retry attempts increasing while upstream errors climb.
- Rate-limit store unavailable and policy falling back to fail-open.
- Repeated half-open probe failures.

Base alerts on time windows and SLOs rather than paging on every brief circuit trip.

## 17. Testing Rate Limiters, Circuit Breakers, and Timeouts

Tests must cover boundary behavior, state transitions, and side effects. Use fake clocks/schedulers or short test timeouts rather than long, flaky `sleep` calls.

| Scenario | What to Verify |
|---|---|
| Request within quota | Processed normally |
| Request over quota | `429`, zero business side effects executed |
| Window expiry/token refill | Permits replenish per algorithm |
| Concurrent requests | Race conditions do not exceed quota |
| Multiple application instances | Distributed quota works if policy is system-wide |
| Redis/rate-limit store failure | Fail-open/closed behavior matches policy and alerts fire |
| Caller spoofs tenant header | Cannot create arbitrary per-tenant buckets or quotas |
| Dependency returns steady successes | Circuit remains CLOSED |
| Failure rate exceeds threshold | Circuit transitions to OPEN |
| Circuit OPEN | Calls fail fast without hitting upstream |
| OPEN wait duration elapses | Transitions to HALF_OPEN per configuration |
| Half-open probes succeed | Circuit returns to CLOSED |
| Half-open probes fail | Circuit returns to OPEN |
| Certain business 4xx errors | Do not trip breaker when configured as ignored |
| Upstream connect timeout | Request finishes within budget and frees resources |
| Upstream response timeout | Proper error mapping and tracing |
| Overall publisher timeout | Cancellation verified; never assume side effects rolled back |
| Retry after timeout | No duplicate side effects; idempotency verified |
| Payment/authentication fallback | Never fakes success or fails open on authorization |
| Actuator/metrics | Management endpoints and sensitive data remain protected |

Include integration tests with real Redis or Testcontainers for distributed quotas, `WebClient`/`MockWebServer` for timeouts, and concurrency tests for race conditions. Unit testing a single annotation does not prove policies hold across gateways, multiple pods, and real dependencies.

## 18. Implementation Checklist

- [ ] Rate limits are defined by route, method, principal/client/tenant, and business cost.
- [ ] Rate-limit keys derive from verified identity/tenant; arbitrary headers are never trusted.
- [ ] Algorithms match burst, quota, and distribution requirements.
- [ ] Counters/buckets update atomically across threads and instances.
- [ ] Inbound quotas, outbound provider quotas, and concurrency limits are kept distinct.
- [ ] `429` and `Retry-After` conform to contract; clients use backoff/jitter.
- [ ] Local Resilience4j limiters are understood not to enforce distributed quotas.
- [ ] Circuit breakers record only relevant failures; business 4xx errors are classified explicitly.
- [ ] Thresholds, minimum calls, slow-call policies, and `HALF_OPEN` probes fit traffic patterns.
- [ ] Every dependency call has appropriate connect, read, and overall timeouts.
- [ ] Dependency timeout budgets fit inside overall API deadlines.
- [ ] Cancellation and ambiguous post-timeout outcomes are handled safely.
- [ ] Retries are bounded, limited to transient errors, and paired with idempotency for writes.
- [ ] Fallbacks never bypass authorization, validation, tenant isolation, or auditing.
- [ ] Payments/authentication are never faked as successful when dependencies fail.
- [ ] Bulkheads/concurrency limits protect exhaustible dependencies.
- [ ] Metrics/logs/traces track state, latency, failures, retries, and rate-limit decisions.
- [ ] Actuator and dashboards are protected; raw secrets or keys are never logged.
- [ ] Tests cover concurrency, multi-instance behavior, Redis outages, breaker transitions, timeouts, and duplicate side effects.

## 19. Design Principles

Rate limiters govern traffic rates and quotas; circuit breakers halt calls to failing or slow dependencies; timeouts bound waiting duration. Apply rate limits by caller/tenant and route cost, wrap dependencies with circuit breakers, and enforce layered timeouts within an overall budget. Use distributed limiters when quotas must hold across instances; local limiters remain valuable for protecting individual processes.

Pair these controls with concurrency limits, bounded retries, and idempotency. Fallbacks must reflect real state—especially for payments, identity, and authorization. Observe behavior through metrics, logs, and traces, test both concurrency and dependency outages, and tune thresholds against production telemetry. **A resilient API does not only reject excessive traffic; it also stops waiting and stops adding load when a dependency can no longer respond.**

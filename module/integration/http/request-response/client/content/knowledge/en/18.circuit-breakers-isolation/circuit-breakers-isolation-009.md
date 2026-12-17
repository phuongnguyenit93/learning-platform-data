# Integrating Resilience4j with Synchronous or Reactive Clients

> **Chapter:** Circuit Breakers and Isolation  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service integration, from URIs, headers, methods, and responses to authentication, timeouts, retries, and connection management; practicing with JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and abnormal network testing.  
> **Scope:** Resilience4j with Java/Spring, synchronous HTTP clients such as `RestClient`/`RestTemplate`/`OpenFeign`, and reactive clients such as `WebClient`/Reactor. Examples target Spring Boot 3, Java 17+, and Resilience4j 2.x; cross-check project BOMs and APIs for other versions.

## 1. Context: One Slow Upstream Can Break Unrelated Features

Suppose `OrderService` uses an HTTP client to call `InventoryService`. One day, InventoryService slows down and frequently returns HTTP `503`. If OrderService keeps sending thousands of requests to it:

- Synchronous threads block waiting for HTTP responses.
- The HTTP connection pool fills up, forcing new calls to wait for leases.
- Retries push even more traffic toward an already overloaded upstream.
- CPU may remain low while p95/p99 latency and pending queues climb.
- Unrelated endpoints sharing workers/pools suffer collateral degradation.

Resilience4j provides **circuit breaking (`CircuitBreaker`)**, **concurrency isolation (`Bulkhead`)**, **conditional retries (`Retry`)**, **time bounding (`TimeLimiter`)**, and **rate limiting (`RateLimiter`)**. Each solves a **distinct** problem; sprinkling annotations everywhere does not automatically make a system safe.

```mermaid
flowchart LR
    U["Incoming requests"] --> A["Admission / deadline"]
    A --> R["Retry policy<br/>when permitted"]
    R --> B["Bulkhead<br/>cap concurrency"]
    B --> C["CircuitBreaker<br/>reject when OPEN"]
    C --> T["HTTP transport<br/>pool, TLS, proxy, timeout"]
    T --> S["Inventory API"]
    C -. "fail fast" .-> E["Domain error / fallback"]
    B -. "reject" .-> E
```

This diagram illustrates responsibilities, **not a fixed decorator order**. Exact ordering dictates failure counting, retry attempts, whether bulkhead permits stay held during backoff, and observed latency. Subsequent sections demonstrate and test each choice.

### Learning Objectives

Upon completing this lesson, you should be able to:

1. Explain the `CLOSED → OPEN → HALF_OPEN` state machine and failure/slow-call rates.
2. Distinguish CircuitBreaker, Bulkhead, Retry, RateLimiter, transport timeouts, and TimeLimiter.
3. Integrate Resilience4j using both **programmatic decorators** and **Spring AOP annotations**.
4. Protect synchronous HTTP clients without starving Servlet threads, HTTP pools, or Reactor event loops.
5. Apply `CircuitBreakerOperator` and `BulkheadOperator` with `WebClient` without breaking reactive subscriptions.
6. Design error classification, fallbacks, deadlines, retries, and idempotency per endpoint.
7. Test against a local HTTP server: opening breakers after failures, stopping traffic to origin, half-open probing, full bulkheads, retries, and cancellation.
8. Configure useful metrics/alerts without creating high-cardinality labels or leaking credentials.

## 2. Pick Tools by Problem—Not by Annotation Name

| Mechanism | Protects / caps | What it cannot do alone |
| --- | --- | --- |
| **CircuitBreaker** | Tracks failure/slow-call rates; temporarily rejects calls when downstream degrades | Does not cap concurrent calls while CLOSED |
| **Semaphore Bulkhead** | Caps concurrent calls to a downstream | Does not track error rates over time or trip open |
| **ThreadPoolBulkhead** | Dedicates a separate thread pool and queue for blocking/async tasks | Does not turn synchronous HTTP I/O non-blocking |
| **Retry** | Re-sends calls meeting transient/safety criteria | Does not make POSTs idempotent or bodies replayable |
| **TimeLimiter** | Caps wait duration on async/future/reactive calls per mechanism | Does not guarantee server-side work cancels |
| **RateLimiter** | Caps call frequency over time | Does not replace concurrency caps, pools, or timeouts |
| **HTTP timeout** | Bounds connect/read/response/call phases at transport | Does not manage multi-call workflows or retries |
| **Connection pool** | Bounds and reuses physical connections | Does not prevent retry storms or open circuits |

### 2.1. Symptoms That Look Similar Yet Have Different Causes

| Observation | Suspect | Priority |
| --- | --- | --- |
| Inventory returns repeated 503s | Downstream unavailable | CircuitBreaker + retry classifier |
| Inventory is healthy yet 2,000 calls hit at once | Excessive concurrency | Bulkhead / admission control |
| Response p99 climbs with zero HTTP errors | Slow calls pinning resources | Slow-call rate, timeouts, Bulkhead |
| Every call retries simultaneously | Retry amplification | Retry budget / backoff / jitter / rate limit |
| Clients wait on connection pool leases | Pool saturation / leaks | Pool metrics, lease timeout, response lifecycle |
| WebFlux event loop blocked by RestClient | Blocking on wrong thread | Offload or switch to reactive transport |
| POST timed out yet order was created | Outcome unknown | Idempotency key and reconciliation, **never blind retry** |

**Circuit breaking does not fix server bugs.** It shields callers and sheds load temporarily, giving downstreams breathing room to recover. When exact live data is mandatory, fail explicitly rather than faking data over a broken upstream.

## 3. CircuitBreaker State Machine

### 3.1. CLOSED: Admits Calls and Measures Outcomes

When `CLOSED`, CircuitBreaker lets requests pass. After each recorded call, it updates **sliding window** metrics:

- Failure rate: percentage of calls counted as failed.
- Slow-call rate: percentage of calls exceeding the slow duration threshold.
- Success/error events and durations per configuration.

Once `minimumNumberOfCalls` is reached, if failure or slow-call rates exceed thresholds, the breaker transitions to `OPEN`.

### 3.2. OPEN: Fail Fast

When `OPEN`, new requests are typically **rejected prior to invoking the HTTP client**, throwing `CallNotPermittedException`. This is a **local rejection**, not an origin HTTP `503`. Metrics and caller errors must keep the two sources distinct.

### 3.3. HALF_OPEN: Recovery Trials

After the configured wait period, the breaker transitions or becomes eligible to transition to `HALF_OPEN`, permitting a bounded number of probe calls (`permittedNumberOfCallsInHalfOpenState`).

- Probes succeed and stay fast within thresholds → returns to `CLOSED`.
- Probes fail or exceed slow thresholds → reopens to `OPEN`.
- Calls exceeding the half-open quota reject.

A slow upstream can pin half-open permits for a long time without timeouts; real HTTP transport timeouts and operation deadlines remain mandatory.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure/slow-call rate exceeds threshold
    OPEN --> HALF_OPEN: wait interval / manual transition
    HALF_OPEN --> CLOSED: probes sufficiently healthy
    HALF_OPEN --> OPEN: probes fail or exceed slow threshold
    CLOSED --> CLOSED: call and update metrics
    OPEN --> OPEN: new calls rejected
```

Beyond the three primary states, Resilience4j supports special states like `DISABLED`, `FORCED_OPEN`, and `METRICS_ONLY`. Use them only when understanding their impact on transitions, metric collection, and operational privileges; do not confuse them with `HALF_OPEN`.

### 3.4. Rolling-Window Thresholds, Not Lifetime Error Counts

Example configuration:

```text
slidingWindowType = COUNT_BASED
slidingWindowSize = 20
minimumNumberOfCalls = 10
failureRateThreshold = 50%
slowCallDurationThreshold = 2s
slowCallRateThreshold = 70%
waitDurationInOpenState = 30s
permittedNumberOfCallsInHalfOpenState = 3
```

With only three calls and all three failing, the breaker **does not necessarily OPEN** yet because minimum 10 has not been met. Once 10 calls arrive, 6 failures (60%) exceeds 50% and can trip OPEN. Across 20 calls where 15 take over 2 seconds, a 75% slow rate can also trip OPEN even if all returned HTTP 200.

**Slow counting is distinct from failure counting.** A call taking 3 seconds then returning 200 can count as a status success while still recording as a slow call. Track both metrics distinctly.

### 3.5. Count-Based vs. Time-Based Sliding Windows

| Type | Meaning | Best suited for |
| --- | --- | --- |
| `COUNT_BASED` | Evaluates the last N calls | Steady downstream traffic; easy to reason about |
| `TIME_BASED` | Evaluates calls over a recent time window | High traffic needing time-bound trend sensitivity |

`minimumNumberOfCalls` prevents opening on 1 error during sparse traffic. Setting it too high, however, prevents reacting on low-volume upstreams. Tiny windows oscillate; huge windows delay detection.

## 4. Exception Classification: Stop Counting Every 4xx as "Downstream Broken"

If a client sends a malformed body and receives HTTP 422, that is a caller/contract fault—not proof InventoryService is unhealthy. If a client hits HTTP 403 due to a missing OAuth scope, opening the CircuitBreaker merely hides a configuration/permission bug.

### 4.1. Guidelines by HTTP Status

| Outcome | CircuitBreaker failure? | Rationale |
| --- | --- | --- |
| Contract-valid 200, 201, 204 | Usually no | HTTP request succeeded |
| 202 Accepted | Usually no | Upstream accepted work; **job may not be finished yet** |
| 400, 405, 415, 422 | Usually ignore | Input, method, or media-type error |
| 401, 403 | Usually ignore | AuthN/AuthZ error, not general upstream health |
| 404 | Contract-dependent; usually ignore | May indicate absent resource |
| 409, 412 | Usually ignore | Conflict, ETag, precondition |
| 429 | Policy-dependent; usually RateLimiter/backoff | Downstream throttling load; not automatically an outage |
| 500, 502, 503, 504 | Usually record | Transient or sustained server/gateway failures |
| DNS/TCP/reset/response timeout | Usually record if upstream/network | Separate config, TLS, and local overload errors |
| TLS hostname mismatch/invalid cert | Do not treat as transient retry | Fix trust/config; evaluate circuit policy carefully |
| Local `BulkheadFullException` | Usually do not record in upstream circuit | Local admission rejection |
| `CallNotPermittedException` | Not an origin failure | Circuit already rejecting calls per policy |

### 4.2. Recording Failures vs. Ignoring Exceptions

Resilience4j supports configuring **predicates** or exception lists:

- `recordException`: selects failures incrementing the failure rate.
- `ignoreException`: skips errors that the breaker **must count as neither success nor failure**, per API precedence rules.

An exception excluded from `recordException` **is not automatically ignored**. When building health metrics, explicitly decide whether 4xx errors count as healthy responses or are excluded altogether. Never write ad-hoc predicates assuming excluded errors are automatically ignored.

The synchronous `RestClient` example below ignores HTTP 4xx and conditionally records HTTP 5xx and transport faults. Test breaker states directly against sample response sequences.

## 5. Programmatic Integration for Synchronous `RestClient`

### 5.1. Dependencies and Version Scope

With Spring Boot 3, projects typically use Resilience4j 2.x and matching artifacts:

```text
Spring RestClient:   spring-web
Resilience4j core:   resilience4j-circuitbreaker
                     resilience4j-bulkhead
                     resilience4j-retry
                     resilience4j-timelimiter (if needed)
Spring AOP integration:
                     resilience4j-spring-boot3
                     spring-boot-starter-aop
Reactive operators:  resilience4j-reactor
Metrics:             resilience4j-micrometer
```

These are **suggested module names**, not a mandate to include every artifact in every project. Use compatible dependency management/BOMs and verify exact artifact versions. `RestClient` arrived in Spring Framework 6.1; Spring Framework 6.0 projects can use `RestTemplate`/`WebClient` with matching APIs.

### 5.2. Configuring Breaker and Semaphore Bulkhead

```java
import java.time.Duration;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientResponseException;

CircuitBreakerConfig cbConfig = CircuitBreakerConfig.custom()
        .slidingWindowType(
                CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
        .slidingWindowSize(20)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .slowCallDurationThreshold(Duration.ofSeconds(2))
        .slowCallRateThreshold(70.0f)
        .waitDurationInOpenState(Duration.ofSeconds(30))
        .permittedNumberOfCallsInHalfOpenState(3)
        .ignoreException(error ->
                error instanceof RestClientResponseException ex
                && ex.getStatusCode().is4xxClientError())
        .recordException(error ->
                error instanceof ResourceAccessException
                || error instanceof RestClientResponseException ex
                && ex.getStatusCode().is5xxServerError())
        .build();

CircuitBreaker breaker = CircuitBreaker.of("inventory", cbConfig);

BulkheadConfig bulkheadConfig = BulkheadConfig.custom()
        .maxConcurrentCalls(8)
        .maxWaitDuration(Duration.ZERO)
        .build();

Bulkhead bulkhead = Bulkhead.of("inventory", bulkheadConfig);
```

Points to verify:

1. `ignoreException` excludes 4xx so caller mistakes do not signal an unhealthy upstream.
2. `recordException` counts HTTP 5xx and `ResourceAccessException` as failures. In production, separate **TLS config faults** or local errors nested inside transport exceptions rather than blanket-recording every statusless error.
3. `maxWaitDuration(Duration.ZERO)` fails fast when the bulkhead saturates rather than pinning servlet threads waiting for permits.
4. Thresholds 8/10/20/30s are **illustrative only**; tune to traffic, p95/p99, pools, SLAs, and upstream capacity.
5. Share breaker and bulkhead instances per downstream/operation—**never recreate per HTTP request**, which erases history and concurrency limits.

### 5.3. Wrapping a `RestClient` Call with Two Decorators

```java
import java.util.function.Supplier;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import org.springframework.web.client.RestClient;

public record InventoryItem(
        String sku, int available, String warehouse) {}

public final class InventoryGateway {
    private final RestClient http;
    private final CircuitBreaker breaker;
    private final Bulkhead bulkhead;

    public InventoryGateway(
            RestClient http, CircuitBreaker breaker, Bulkhead bulkhead) {
        this.http = http;
        this.breaker = breaker;
        this.bulkhead = bulkhead;
    }

    public InventoryItem getItem(String sku) {
        Supplier<InventoryItem> outbound = () ->
                http.get()
                        .uri("/v1/items/{sku}", sku)
                        .retrieve()
                        .body(InventoryItem.class);

        Supplier<InventoryItem> guarded =
                Bulkhead.decorateSupplier(
                        bulkhead,
                        CircuitBreaker.decorateSupplier(
                                breaker, outbound));

        InventoryItem result = guarded.get();
        if (result == null) {
            throw new IllegalStateException(
                    "Unexpected empty inventory response");
        }
        return result;
    }
}
```

The crux lies in the order:

```text
Caller
   -> Bulkhead.acquirePermission()
       -> CircuitBreaker.acquirePermission()
           -> RestClient HTTP call
       -> CircuitBreaker records outcome
   -> Bulkhead.releasePermission()
```

If Bulkhead rejects at 8 concurrent calls, the **inner CircuitBreaker is never invoked**, preventing local rejections from inflating InventoryService's failure rate. Conversely, placing the breaker outside the bulkhead can make `BulkheadFullException` record as a breaker failure unless explicitly ignored.

Another tradeoff: when CircuitBreaker is OPEN, callers still briefly acquire and release a bulkhead permit before rejecting. To fail fast before the bulkhead, swap the order and configure exception classification so the breaker **ignores local bulkhead rejections**. **No single order fits every system.**

### 5.4. Breakers Do Not Replace HTTP Timeouts

If `RestClient` stalls indefinitely on a socket read or pool lease, CircuitBreaker **does not abort the running request**. It records duration only when the call completes, unless client/timeout wrappers impose bounds.

Configure:

- Connect/read/response/pool-lease timeouts on `ClientHttpRequestFactory`/Apache HC5/JDK client.
- Overall business deadline covering queues, token refreshes, retries, and parsing.
- Bulkhead to bound simultaneous calls.
- CircuitBreaker to reject when downstream degrades.

An `OPEN` breaker stops new calls, yet cannot abort HTTP requests already sent beforehand.

## 6. Spring Boot 3: Registries, YAML Config, and AOP Annotations

Resilience4j's Spring Boot integration creates and manages named instances.

### 6.1. Illustrative `application.yml`

```yaml
resilience4j:
  circuitbreaker:
    instances:
      inventory:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallRateThreshold: 70
        slowCallDurationThreshold: 2s
        waitDurationInOpenState: 30s
        permittedNumberOfCallsInHalfOpenState: 3
        automaticTransitionFromOpenToHalfOpenEnabled: true
  bulkhead:
    instances:
      inventory:
        maxConcurrentCalls: 8
        maxWaitDuration: 0
  retry:
    instances:
      inventoryRead:
        maxAttempts: 2
        waitDuration: 250ms
  timelimiter:
    instances:
      inventoryAsync:
        timeoutDuration: 3s
        cancelRunningFuture: true
```

Here, `maxAttempts: 2` normally means **two total attempts**, unlike `Reactor.retry(2)` which means two retries after the first attempt. Never confuse the two APIs. `automaticTransitionFromOpenToHalfOpenEnabled` alters whether timers automatically flip state; when disabled, transitions still trigger upon incoming probe calls depending on implementation.

**This is not yet production-ready** because `retry` lacks an exception/status allowlist, bulkhead 8 is not yet balanced with pools/upstream, and timelimiter is not yet bound to an appropriate async execution path. Nor does `cancelRunningFuture` prove server-side jobs abort.

### 6.2. Annotations on a Bean Boundary Method

```java
import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import io.github.resilience4j.bulkhead.annotation.Bulkhead;
import io.github.resilience4j.bulkhead.annotation.Bulkhead.Type;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class InventoryService {
    private final RestClient api;

    public InventoryService(RestClient api) {
        this.api = api;
    }

    @Bulkhead(name = "inventory", type = Type.SEMAPHORE)
    @CircuitBreaker(name = "inventory",
            fallbackMethod = "inventoryUnavailable")
    public InventoryItem getItem(String sku) {
        return api.get()
                .uri("/v1/items/{sku}", sku)
                .retrieve()
                .body(InventoryItem.class);
    }

    private InventoryItem inventoryUnavailable(
            String sku, Throwable cause) {
        // Illustrates fallback signature only. Never fabricate stock!
        throw new InventoryUnavailableException(sku, cause);
    }
}
```

`InventoryUnavailableException` is an application-defined domain exception. Fallback signatures must match the protected method's parameters plus trailing exception per the annotation integration/version. **Fallbacks must never return `available = 999` or `available = 0` as fake data**, because an unhealthy upstream proves neither abundance nor depletion.

### 6.3. AOP Proxies Can Bypass on Self-Invocation Within the Same Bean

Anti-pattern:

```java
@Service
class InventoryApplicationService {
    public InventoryItem process(String sku) {
        return this.getItem(sku); // Self-invocation bypasses Spring AOP proxy.
    }

    @CircuitBreaker(name = "inventory")
    public InventoryItem getItem(String sku) {
        return httpCall(sku);
    }
}
```

With standard Spring AOP proxies, `this.getItem(...)` **bypasses the proxy**, leaving annotations inert. Extract the gateway into a separate Spring-injected bean or use programmatic decorators when explicit execution paths matter. Tests must verify the breaker opens and blocks requests, not merely check for annotations.

### 6.4. Multiple Annotations Do Not Execute in Source Line Order

`@CircuitBreaker`, `@Bulkhead`, `@Retry`, `@TimeLimiter`, and `@RateLimiter` run via Spring aspects with configurable precedence—**never inferred from annotation line order on a method**.

Confirm explicitly:

- Does the breaker observe **each attempt** or the **post-retry workflow**?
- Are bulkhead permits held **across backoff** or only per attempt?
- What does TimeLimiter wrap? Does it include pool/queue waits?
- Where does fallback sit—could it mask failures before the breaker records them?

When ordering matters, **programmatic composition** is easier to control and test. If using annotations, verify aspect order in your deployed version.

## 7. Synchronous OpenFeign / JDK HttpClient: Mechanisms Still Protect Blocking Calls

Resilience4j wraps **Java call behavior**, independent of which HTTP client executes inside:

```java
Supplier<InventoryItem> protectedFeign =
        Bulkhead.decorateSupplier(
                bulkhead,
                CircuitBreaker.decorateSupplier(
                        breaker,
                        () -> feignInventory.getItem("P-42")));

InventoryItem item = protectedFeign.get();
```

`feignInventory` is a configured Spring Cloud OpenFeign client. Feign calls remain synchronous: if upstream stalls 2 seconds, **the calling thread blocks 2 seconds** unless transport times out earlier. CircuitBreaker does not make it non-blocking.

### 7.1. What Happens When Called from a WebFlux Event Loop?

Anti-pattern:

```java
@GetMapping("/stock/{sku}")
Mono<InventoryItem> unsafe(@PathVariable String sku) {
    InventoryItem item = protectedFeignGateway.getItem(sku);
    return Mono.just(item);
}
```

When invoked on a Reactor Netty event loop, this **blocks the event loop**. Wrapping Feign in a breaker does not alter its execution model.

Temporary bridge:

```java
public Mono<InventoryItem> getItemReactiveBridge(String sku) {
    return Mono.fromCallable(() ->
                    protectedFeignGateway.getItem(sku))
            .subscribeOn(Schedulers.boundedElastic());
}
```

`boundedElastic` offloads blocking work, yet **still pins workers during network waits**. Bound worker/queue limits, bulkheads, and HTTP pools; cancelling the `Mono` may not immediately kill active Feign socket I/O. For true non-blocking workloads, use `WebClient`.

### 7.2. `ThreadPoolBulkhead` vs. Semaphore Bulkhead

| Type | Mechanism | Watch out for |
| --- | --- | --- |
| Semaphore `Bulkhead` | Acquires permit before call and releases after; usually runs on caller thread | Fits sync calls, or reactive operators if non-blocking permit checks are used |
| `ThreadPoolBulkhead` | Submits tasks to dedicated pool/queue, returning async result per API | Never use unbounded worker pools; needs queue cap, timeout, and shutdown |

`ThreadPoolBulkhead` isolates blocking HTTP calls off caller threads, though in MVC calling `join()`/`get()` still blocks the request thread; in WebFlux compose the async result cleanly without blocking event loops. Never conclude "`ThreadPoolBulkhead` made socket I/O reactive."

### 7.3. Avoid Uncontrolled Double Isolation

Placing `ThreadPoolBulkhead` outside `Mono.fromCallable(...).subscribeOn(boundedElastic())` creates **two scheduler/queue layers**. Acceptable only when deliberately designed; usually adds latency and complicates diagnostics. Pick one blocking-dispatch strategy and pair with a semaphore bulkhead if concurrency caps are needed.

## 8. Reactive `WebClient`: `transformDeferred` with Reactor Operators

Resilience4j provides a Reactor module integrating circuit breakers, bulkheads, and policies via Reactive Streams operators.

### 8.1. Key Dependencies and Imports

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
```

Never wrap `decorateSupplier` around `Mono.block()` inside WebFlux. Keep WebClient **publishers reactive** and place operators properly.

### 8.2. A Non-Blocking Reactive Gateway

```java
import java.time.Duration;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveInventoryGateway {
    private final WebClient api;
    private final CircuitBreaker breaker;
    private final Bulkhead bulkhead;

    public ReactiveInventoryGateway(
            WebClient api, CircuitBreaker breaker, Bulkhead bulkhead) {
        this.api = api;
        this.breaker = breaker;
        this.bulkhead = bulkhead;
    }

    public Mono<InventoryItem> getItem(String sku) {
        return Mono.defer(() -> api.get()
                .uri("/v1/items/{sku}", sku)
                .retrieve()
                .bodyToMono(InventoryItem.class))
                .timeout(Duration.ofSeconds(3))
                .transformDeferred(CircuitBreakerOperator.of(breaker))
                .transformDeferred(BulkheadOperator.of(bulkhead));
    }
}
```

Signal flow in this example:

```text
Subscriber
  -> BulkheadOperator (caps concurrent subscriptions)
     -> CircuitBreakerOperator (permission / records terminal outcome)
        -> Reactor timeout (emits TimeoutException if upstream stalls)
           -> WebClient HTTP exchange
```

Because `timeout` sits **inside** `CircuitBreakerOperator`, `onError(TimeoutException)` passes through the breaker and can record failure if configured. Placing `timeout` **outside `CircuitBreakerOperator`** lets downstream timeouts cancel the breaker's subscription instead of feeding errors through it, changing metrics. Always test against your exact Resilience4j/Reactor versions.

**Important:** `Mono.defer` builds requests at subscription time, yet does not replace Reactor Netty SSL/connection/response timeouts. Reactor timeouts cancel client subscriptions—**never proving the server did not execute side effects**.

### 8.3. A `Mono` Can Be Subscribed Multiple Times

```java
Mono<InventoryItem> pending = reactiveGateway.getItem("P-42");

// Two subscriptions on a cold Mono normally fire two HTTP GETs.
pending.subscribe(item -> use(item));
pending.subscribe(item -> use(item));
```

CircuitBreaker/Bulkhead permissions are also requested per subscription. For side-effecting POSTs, two subscriptions send two POSTs. Never call `subscribe()` in a service and return that same `Mono` to a WebFlux controller for the framework to subscribe again.

### 8.4. How Is an OPEN Circuit Represented in Reactive Chains?

When OPEN, `CircuitBreakerOperator` rejects subscriptions with `onError(CallNotPermittedException)` per Reactor contract. Callers see an **error signal**, not an upstream HTTP 503. If fallback policies return status 503 from **your own server API**, map that at the inbound boundary and distinguish local rejections from origin responses.

### 8.5. Full Bulkhead Differs from Upstream 429

When a semaphore bulkhead runs out of permits, `BulkheadOperator` emits `BulkheadFullException` **without sending an HTTP request**. That is **local overload**. HTTP `429` is an actual status returned by an upstream server/gateway. Never merge both into `origin_http_429`.

## 9. Order of Retry, CircuitBreaker, and Bulkhead Affects Metrics

Suppose GET retries on HTTP 503. Compare two layouts:

### 9.1. Breaker Inside Retry: Measures Each Attempt

```java
Mono<InventoryItem> result = Mono.defer(() ->
                api.get().uri("/v1/items/P-42")
                        .retrieve()
                        .bodyToMono(InventoryItem.class))
        .timeout(Duration.ofSeconds(2))
        .transformDeferred(CircuitBreakerOperator.of(breaker))
        .transformDeferred(BulkheadOperator.of(bulkhead))
        .retryWhen(reactor.util.retry.Retry.backoff(
                        1, Duration.ofMillis(250))
                .filter(error ->
                        error instanceof org.springframework.web.reactive
                                .function.client.WebClientResponseException ex
                        && ex.getStatusCode().value() == 503))
        .timeout(Duration.ofSeconds(5));
```

One outer subscription can spawn **two HTTP attempts** (one initial, one retry). Because CircuitBreaker/Bulkhead sit inside retry, they resubscribe per attempt, record two calls, and release permits between attempts. `Retry.backoff(1, ...)` means **one retry**, not one total attempt.

Benefit: Bulkhead releases permits while Reactor sleeps during backoff. Caveat: if the breaker transitions OPEN after attempt 1, attempt 2 fails with `CallNotPermittedException`; retry filters must **never retry** local rejections.

### 9.2. Breaker Outside Retry: Measures Logical Operation

```java
Mono<InventoryItem> result = Mono.defer(() -> api.get()
                .uri("/v1/items/P-42")
                .retrieve()
                .bodyToMono(InventoryItem.class))
        .retryWhen(reactor.util.retry.Retry.backoff(
                1, Duration.ofMillis(250))
                .filter(this::isTransientReadFailure))
        .transformDeferred(CircuitBreakerOperator.of(breaker));
```

Here the breaker observes **one operation** completing after retries, recording success even if attempt 1 returned 503 before attempt 2 succeeded with 200. It may also count slow calls if total duration including backoff exceeds thresholds. Without separate attempt metrics, rising origin failures can go unnoticed.

`this::isTransientReadFailure` is an application-defined predicate separating transient HTTP 429/503 and transport faults from 401/403/422 or unknown-outcome POSTs. This example illustrates **ordering**, omitting full retry budgets/deadlines.

### 9.3. Criteria for Choosing Order

| Question | Per-attempt breaker | Logical-operation breaker |
| --- | --- | --- |
| How many real failures hit origin? | Clearly reflects each attempt | Can mask early failures if retries succeed |
| How many callers ultimately failed? | Requires separate operation metric | Clearly reflects final outcomes |
| Does slow duration include backoff? | Usually no | Possibly yes |
| Breaker opens mid-retry | Can block subsequent attempts | Breaker already admitted current workflow |
| Need request-level HTTP metrics | Still need transport instrumentation | Still need transport instrumentation |

Production systems should measure **both layers**: HTTP attempts and logical operations. Never infer wire request counts solely from breaker metrics.

### 9.4. Retry and TimeLimiter Do Not Remove Idempotency Obligations

If a payment creation `WebClient` POST times out after server commit, `retryWhen` can resend the POST even though circuit and bulkhead work properly. CircuitBreaker knows only that the caller saw a failure; it does not know payment persisted.

For non-idempotent POST/PATCH:

- Require server-supported idempotency keys or status lookups/reconciliation.
- Keep the same key and payload across attempts of one operation.
- Verify request bodies are replayable; one-shot `InputStream`s cannot replay.
- Never retry `CallNotPermittedException` or `BulkheadFullException`.
- Stop when the overall deadline expires rather than resetting budgets per attempt.

## 10. TimeLimiter: Bounds Waiting Without Guaranteeing Remote Cancellation

### 10.1. Blocking Calls and TimeLimiter

A synchronous `RestClient`/Feign call running on a caller thread **does not magically become cancellable** by adding `@TimeLimiter`. TimeLimiter applies to **`CompletionStage`/`Future`** or supported reactive return types.

With `CompletableFuture`, timeouts end caller waiting/completion, yet an active blocking HTTP call on a worker **can continue pinning its thread/socket** if transport does not honor interrupts immediately. Configure real transport timeouts, queue caps, and shutdown policies.

### 10.2. Reactive Timeouts in `WebClient`

```java
Mono<InventoryItem> guarded = reactiveGateway.getItem("P-42")
        .timeout(Duration.ofSeconds(4));
```

`Mono.timeout` terminates the publisher with `TimeoutException` and cancels upstream subscriptions; it never guarantees upstream avoided side effects. When placed outside/after resilience operators, verify metrics: **cancellations do not automatically record as CircuitBreaker failures** if timeouts occur past the breaker.

### 10.3. Transport Timeouts, Reactive Timeouts, and Workflow Deadlines

| Level | Configuration example | Controls |
| --- | --- | --- |
| TCP connect | Reactor Netty/JDK/Apache HC5/OkHttp | Connection establishment wait per transport |
| HTTP response/read | Reactor Netty `responseTimeout`, Apache HC5 `responseTimeout`, OkHttp `readTimeout` | Response/data wait per semantics |
| Reactor publisher | `Mono.timeout(Duration)` | Mono signal wait per operator |
| Per-attempt cap | Timeout inside retry source | Each HTTP attempt |
| Total operation deadline | Timeout outside retries, or deadline context | Entire workflow covered |

With three retries each timing out after 3 seconds, total elapsed time exceeds 9 seconds due to backoffs, pooling, and queues. Always enforce an **overall deadline** whenever SLAs apply.

### 10.4. `Flux` Streaming Needs Different Policies Than `Mono`

For `Flux<EventDto>` over SSE/NDJSON, `timeout(Duration)` normally bounds **silence gaps between signals**, not total stream lifetime. A stream emitting events every few seconds can stay alive for hours. To cap maximum lifespan, add dedicated lifetime cancellation limits and verify connector resource release rather than blindly applying short timeouts that sever healthy long-lived streams.

## 11. Bulkhead: Isolation and Capacity Planning

### 11.1. One Downstream Should Not Consume Every Resource

Suppose:

```text
OrderService inbound concurrency = 300
Total HTTP pool = 100 connections
InventoryService max concurrent capacity = 20
PaymentService needs dedicated pool/thread headroom
```

If InventoryService slows down, 300 callers crowding into one shared pool can starve PaymentService requests. A dedicated bulkhead caps InventoryService (e.g., 12 concurrent calls) and fast-rejects excess requests.

### 11.2. Bulkhead, Pool, and RateLimiter Differ

| Component | Unit capped | Risk when confused |
| --- | --- | --- |
| Bulkhead | **Currently running** concurrent calls | Setting higher than upstream capacity causes overload |
| Connection pool | Connections leasable/reusable | Calls wait for leases despite free Bulkhead permits |
| RateLimiter | Calls per **time interval** | Bursts can simultaneously hold many connections |
| Scheduler/worker pool | Threads/tasks and queues | Blocking calls hold workers even before acquiring HTTP connections |

A bulkhead of 100 over a per-route pool of 10 lets up to 90 calls queue for pool leases. Conversely, a bulkhead of 8 over a pool of 100 leaves sockets idle while capping upstream concurrency at 8. What matters is matching resource budgets to measured throughput.

### 11.3. Estimating via Little's Law

Steady-state concurrency estimate:

\[
L \approx \lambda W
\]

Where:

- \(L\): average concurrent calls.
- \(\lambda\): accepted/completed call rate per second.
- \(W\): resource hold duration per call (seconds).

At 40 calls/second averaging 0.2 seconds latency → roughly 8 concurrent calls on average. Never size **solely from averages**: account for peaks, p95/p99, retries, long streams, and gaps between admitted vs. completed rates.

### 11.4. Never Wait Forever for Permits

Semaphore bulkheads with `maxWaitDuration(Duration.ZERO)` fail fast when full. A 30-second permit wait pins servlet threads and blows SLAs even when upstream eventually answers fast.

In reactive integrations, use non-blocking operators and check permit-wait semantics in your version; never call `Semaphore.acquire()` directly on Reactor event loops.

## 12. Fallback: Business Correctness Before "Always Return 200"

A fallback is a substitute result when downstream cannot fulfill the request. It **does not have to be a default object**.

### 12.1. Relatively Safe Fallbacks

Candidates to consider:

- Public content GETs: return **last-known-good cache** with TTL and explicit stale markers.
- Recommendations service: return empty list when contracts allow degraded UX.
- Search suggestions: return "temporarily unavailable" while keeping primary search working.
- Informational inventory read: return "unverified" rather than a fabricated number.

### 12.2. Dangerous Fallbacks

Never automatically return:

- `available = 999` when InventoryService fails.
- `paymentApproved = true` when PaymentService times out.
- `orderCreated = true` when order POST drops its response.
- Stale/expired tokens to bypass security checks.

Such values turn transient availability glitches into data corruption or financial errors.

### 12.3. Domain Results Expressing Unverified State

```java
sealed interface InventoryLookupResult
        permits InventoryAvailable, InventoryUnavailable {}

record InventoryAvailable(InventoryItem item)
        implements InventoryLookupResult {}

record InventoryUnavailable(
        String sku, String reasonCode)
        implements InventoryLookupResult {}
```

Instead of fabricating `InventoryItem` with `available=0`, the adapter returns `InventoryUnavailable("P-42", "DOWNSTREAM_OPEN")` where unknown state is acceptable. Operations requiring authoritative stock confirmation to reserve goods should **fail closed** per business rules.

### 12.4. Fallbacks Must Not Erase Incident Traces

When a breaker is OPEN, still emit:

- Local rejection metrics.
- Traces/spans recording circuit state and reason.
- Alerts per downstream and business impact.
- Logs sanitized of `Authorization`, `Cookie`, bodies, and PII.

If fallbacks always emit HTTP 200, availability dashboards stay "green" while business functionality breaks. Meter **degraded outcomes** separately from successes.

## 13. Error Classification: Principles for Resilience4j + HTTP

### 13.1. Three Events to Keep Distinct

1. **Origin HTTP error:** client received status 503; traffic crossed the network.
2. **Transport failure:** client received no complete response (DNS/TCP/TLS/reset/timeout).
3. **Local resilience rejection:** CircuitBreaker OPEN or Bulkhead full; **no new request reached origin**.

Mapping all three to `UpstreamUnavailableException` at a domain boundary can simplify callers, yet technical telemetry must preserve the exact source.

### 13.2. 401, 403, 407, and Auth Token Refresh

| Status | Origin | Handling |
| --- | --- | --- |
| 401 | Origin API | Inspect `WWW-Authenticate`; bounded refresh per principal |
| 403 | Origin API | Fix permissions/scopes; never retry blindly |
| 407 | Forward proxy | Proxy auth via `Proxy-Authenticate`; distinct from origin token |

If 401 triggers token refresh, bound attempts to avoid refresh storms. InventoryService's CircuitBreaker should never OPEN just because the client misconfigured its own credentials. Identity provider calls may warrant their own breaker/bulkhead with dedicated security boundaries.

### 13.3. Unknown Outcome After POST

A server may commit a transaction before a connection resets ahead of the response. CircuitBreaker records a failure since the caller got no result, yet **cannot know the business operation failed**.

```mermaid
sequenceDiagram
    participant C as OrderService + Breaker
    participant S as InventoryService
    C->>S: POST /reservations (idempotency key)
    S->>S: Commit reservation R-42
    Note over C,S: Connection resets before response
    S--xC: No 201 received
    Note over C: CircuitBreaker records transport error
    Note over S: Reservation R-42 still exists
```

If policy retries operations, require server-supported idempotency/deduplication or status lookup/reconciliation; reuse the exact same key and payload across attempts. Breakers, Bulkheads, and Retries **do not provide exactly-once semantics themselves**.

## 14. Spring Boot Annotations with Reactive Methods and Properly Typed Fallbacks

Reactive annotated method example:

```java
import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import io.github.resilience4j.bulkhead.annotation.Bulkhead;
import io.github.resilience4j.bulkhead.annotation.Bulkhead.Type;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public class ReactiveStockService {
    private final WebClient client;

    public ReactiveStockService(WebClient client) {
        this.client = client;
    }

    @CircuitBreaker(
            name = "inventory",
            fallbackMethod = "fallback")
    @Bulkhead(name = "inventory", type = Type.SEMAPHORE)
    public Mono<InventoryItem> lookup(String sku) {
        return client.get()
                .uri("/v1/items/{sku}", sku)
                .retrieve()
                .bodyToMono(InventoryItem.class);
    }

    private Mono<InventoryItem> fallback(
            String sku, Throwable cause) {
        return Mono.error(
                new InventoryUnavailableException(sku, cause));
    }
}
```

The `Mono<InventoryItem>` fallback signature matches the reactive method, emitting a meaningful error signal instead of fake data. Requires compatible `resilience4j-reactor` and Spring Boot integration. Self-invocation bypassing Spring AOP proxies leaves annotations inactive.

**Caution:** if fallbacks sit outside breakers/annotations or execute before aspects observe failures, metrics can diverge from expectations. Test consecutive 503s and count server requests to verify the circuit actually opens.

## 15. Metrics and Observing States

### 15.1. Essential Metrics

| Metric / event | Operational meaning |
| --- | --- |
| CircuitBreaker state: CLOSED/OPEN/HALF_OPEN | Whether circuit is admitting or blocking calls |
| Failure rate and slow-call rate | Degradation levels across windows |
| Calls: successful/failed/ignored | Outcomes recorded by the breaker |
| Not permitted calls | Calls blocked when breaker is OPEN |
| Bulkhead available/max permits | Remaining concurrent capacity |
| Bulkhead rejected calls | Local overload / capacity reached |
| HTTP attempts and statuses | Actual requests reaching origin, separate from logical ops |
| Retry attempts/backoff | Amplification risk and load inflation |
| Timeouts by phase | Pool lease/connect/read/response/workflow |
| Caller business outcomes | Completed, degraded, failed, outcome unknown |

Micrometer/Actuator exports Resilience4j metrics when compatible bindings exist, though meter names and tags depend on versions and config. Never build alerts around metric names unverified in your actual deployment.

### 15.2. Circuit Event Publisher

```java
breaker.getEventPublisher()
        .onStateTransition(event ->
                logger.info(
                        "circuit={} transition={}",
                        event.getCircuitBreakerName(),
                        event.getStateTransition()));
```

`logger` is an application-provided logger. Breaker names must stay **low-cardinality** like `inventoryRead` or `paymentWrite`; never generate dynamic names like `inventory-user-<id>` per user, arbitrary tenant, or query-bearing URI. If per-tenant isolation is needed, cap instance counts and manage lifecycles explicitly.

### 15.3. Should an OPEN Circuit Fail Kubernetes Liveness Probes?

Not by default. A degraded downstream does not mean **the current process itself is irreparably broken**. Tying liveness probes to OPEN breakers causes Kubernetes to continuously restart healthy processes, wiping breaker state and compounding retry storms.

Readiness probes may reflect critical serviceability per contract, yet should evaluate **overall ability to serve** rather than flipping DOWN whenever an auxiliary downstream opens its circuit. Separate "degraded dependency" alerts from "process liveness failure."

## 16. Synchronous Testing: OPEN Breaker Must Block New HTTP Calls

This test proves far more than mocking a Java interface: it builds a real `RestClient`, hits a local HTTP server, and counts requests.

### 16.1. JUnit + `MockWebServer`: Two Failures Open the Circuit

Example using OkHttp MockWebServer 4.x (`okhttp3.mockwebserver`—note OkHttp 5 test packages may differ), JUnit Jupiter, and Spring Framework 6.1+:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;

class SyncBreakerHttpTest {
    @Test
    void twoFailuresOpenCircuitAndThirdCallNeverReachesServer()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(503).setBody("down"));
        server.enqueue(new MockResponse()
                .setResponseCode(503).setBody("down"));
        // If breaker failed to open, this response would be served unexpectedly:
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"sku\":\"P-42\","
                        + "\"available\":10,\"warehouse\":\"HCM\"}"));
        server.start();

        try {
            CircuitBreakerConfig cfg = CircuitBreakerConfig.custom()
                    .slidingWindowSize(2)
                    .minimumNumberOfCalls(2)
                    .failureRateThreshold(50f)
                    .waitDurationInOpenState(Duration.ofMinutes(1))
                    .build();
            CircuitBreaker cb = CircuitBreaker.of(
                    "inventory-test", cfg);
            Bulkhead bh = Bulkhead.of(
                    "inventory-test",
                    BulkheadConfig.custom()
                            .maxConcurrentCalls(2)
                            .maxWaitDuration(Duration.ZERO)
                            .build());

            RestClient http = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            InventoryGateway gateway =
                    new InventoryGateway(http, cb, bh);

            assertThrows(RestClientResponseException.class,
                    () -> gateway.getItem("P-42"));
            assertThrows(RestClientResponseException.class,
                    () -> gateway.getItem("P-42"));
            assertEquals(2, server.getRequestCount());
            assertEquals(CircuitBreaker.State.OPEN, cb.getState());

            assertThrows(CallNotPermittedException.class,
                    () -> gateway.getItem("P-42"));
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

**Critical assertion:** after two 503s, the third call rejects **locally at the client**, while origin still saw only two requests. This test uses a tiny window/threshold for readability; production needs traffic-appropriate windows.

### 16.2. Half-Open Tests Must Cover Both Successful and Slow Probes

Test scenario:

1. Trip the breaker OPEN via recorded failures.
2. Advance to HALF_OPEN using a timer or test-only transition control.
3. Permit only the configured probe count; reject excess calls.
4. If probes succeed below the slow threshold, breaker transitions CLOSED.
5. If probes fail or exceed slow thresholds, breaker reopens OPEN.

Avoid brittle `Thread.sleep` waits right near timing boundaries that flake on CI. Use test transitions, virtual clocks/schedulers, or wide margins with thorough cleanup. **Test-only manual transitions** must never leak into production business logic.

### 16.3. Testing That 404 Does Not Count as Upstream Failure

With `RestClient` and custom 4xx `ignoreException`:

```text
Fixture:
  GET /items/missing -> 404
  GET /items/missing -> 404
  GET /items/P-42    -> 200

Assert:
  Callers get NotFound mapping per contract.
  CircuitBreaker does not OPEN from two 404s.
  Origin still receives the P-42 request afterward.
```

If 404 stems from a wrong base URL, do not retry, yet trigger dedicated config/contract-drift alerts rather than blindly classifying all 404s as "upstream unhealthy."

## 17. Testing Bulkheads with Controlled Concurrency

### 17.1. Semaphore Test: One Call Holds Permit, Second Rejects

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.bulkhead.BulkheadFullException;

class BulkheadConcurrencyTest {
    @Test
    void rejectsSecondConcurrentCall() throws Exception {
        Bulkhead bulkhead = Bulkhead.of(
                "inventory-one-slot",
                BulkheadConfig.custom()
                        .maxConcurrentCalls(1)
                        .maxWaitDuration(Duration.ZERO)
                        .build());

        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        Supplier<String> guarded = Bulkhead.decorateSupplier(
                bulkhead, () -> {
                    entered.countDown();
                    try {
                        if (!release.await(3, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                    "Test worker was not released");
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(e);
                    }
                    return "ok";
                });

        ExecutorService executor =
                Executors.newSingleThreadExecutor();
        try {
            Future<String> first = executor.submit(guarded::get);
            assertTrue(entered.await(2, TimeUnit.SECONDS));

            assertThrows(BulkheadFullException.class, guarded::get);
            // Local rejection is not an HTTP 429 from origin.

            release.countDown();
            assertEquals("ok", first.get(2, TimeUnit.SECONDS));
        } finally {
            release.countDown();
            executor.shutdownNow();
        }
    }
}
```

This proves **admission control** without measuring response times or breaker states, since no HTTP server is involved. Pair with `MockWebServer` tests to verify actual HTTP request counts under bulkhead saturation.

### 17.2. Tests Must Cover Cancellation and Permit Release

With reactive `WebClient`, verify:

- Call #1 subscribes and holds an SSE stream open.
- Call #2 fails with `BulkheadFullException` while the permit is held.
- Cancel subscription #1.
- Once cleanup finishes, call #3 is admitted.
- Zero leaked permits on upstream exceptions, timeouts, body decode errors, or downstream cancellation.

Verify your operator version releases permits properly on `cancel` and `onError`—do not test only happy-path `onComplete`.

## 18. Testing Reactor `WebClient`: Subscriptions and OPEN

`CircuitBreakerOperator` with `WebClient` and a mock HTTP server:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;

class ReactiveBreakerHttpTest {
    @Test
    void openCircuitPreventsThirdSubscriptionFromSendingHttp()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse().setResponseCode(503));
        server.enqueue(new MockResponse().setResponseCode(503));
        server.start();
        try {
            CircuitBreaker cb = CircuitBreaker.of(
                    "reactive-inventory-test",
                    CircuitBreakerConfig.custom()
                            .slidingWindowSize(2)
                            .minimumNumberOfCalls(2)
                            .failureRateThreshold(50f)
                            .waitDurationInOpenState(
                                    Duration.ofMinutes(1))
                            .build());

            WebClient web = WebClient.create(
                    server.url("/").toString());

            Mono<String> operation = Mono.defer(() ->
                            web.get().uri("/items/P-42")
                                    .retrieve()
                                    .bodyToMono(String.class))
                    .transformDeferred(CircuitBreakerOperator.of(cb));

            // Creating the Mono sends no network requests yet.
            assertEquals(0, server.getRequestCount());

            StepVerifier.create(operation)
                    .expectError(WebClientResponseException
                            .ServiceUnavailable.class)
                    .verify();
            StepVerifier.create(operation)
                    .expectError(WebClientResponseException
                            .ServiceUnavailable.class)
                    .verify();
            assertEquals(2, server.getRequestCount());

            StepVerifier.create(operation)
                    .expectError(CallNotPermittedException.class)
                    .verify();
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

**Why is `StepVerifier.verify` essential?** It subscribes, causing WebClient to execute the HTTP call. Merely assembling `Mono<String> operation` and asserting non-null proves nothing about request execution. Reactive suites should also test retries, bulkhead permits, and cancellation beyond this baseline case.

## 19. Fault-Injection Matrix: Which Test Proves What?

| Fixture / upstream behavior | CircuitBreaker | Bulkhead/TimeLimiter | Must verify |
| --- | --- | --- | --- |
| Fast 200 JSON | Records success | Releases permit | Correct DTO/headers |
| 204 empty body | Per contract; not auto-failed | Releases | Does not decode mandatory DTO if contract forbids |
| 404 Resource missing | Usually ignored | Releases | Domain NotFound; breaker stays closed |
| 401 token expired | Bounded auth follow-up | No refresh storm | 401 ≠ 403 ≠ 407 |
| 403 Forbidden | No blind retry | Releases | Scope/config fault detected |
| 429 Retry-After | Policy-dependent, usually rate-handled | RateLimiter/backoff | Never retries prior to server wait hint |
| Repeated 503 | OPEN after threshold calls | Releases on error | Later calls stay off the wire |
| 200 yet slower than threshold | Slow-call rate rises | Worker/permit held | Breaker can OPEN on slow calls |
| Pool lease timeout | Local/transport fault possible | Admission bounded | Avoid jumping to "origin broken" |
| Connect timeout | May record | Releases | Connect timeout and deadline enforced |
| Invalid TLS cert | No blind retry | Releases | Never disable verification; fix trust |
| Reset after POST commit | Caller sees failure | Releases | Unknown outcome, idempotency/reconciliation |
| Circuit OPEN | `CallNotPermittedException` | Usually skips HTTP | Origin request count unchanged |
| Bulkhead full | With proper order, breaker records nothing | `BulkheadFullException` | Origin request count unchanged |
| Cancel reactive subscription | Per operator semantics | Releases permit | No trailing HTTP calls emitted |
| Slow trickle body | May be slow on completion | Overall timeout | Read timeout alone misses trickle attacks |
| HALF_OPEN 3 probes | Admits only permitted probes | Inspects resources | Transitions cleanly to CLOSED/OPEN |
| Stale cache fallback | Circuit still sees failures | Does not mask business degradation | Clear staleness/TTL and provenance |

### 19.1. Count Actual HTTP Attempts, Not Just Java Method Calls

A Feign proxy or RestClient can retry internally, gateways can retry, and redirects/auth challenges trigger follow-ups. One `CircuitBreaker.executeSupplier` invocation does not always mean **one network attempt**.

Always measure:

1. Logical business operations.
2. Resilience4j protected invocations.
3. Actual HTTP attempts at connectors/proxies.
4. Response statuses and transport failures.
5. Final business outcomes.

This diagnoses "one user click produced six downstream requests" without falsely blaming the breaker.

## 20. Common Anti-Patterns

### 20.1. Creating a New CircuitBreaker per Call

```java
// Wrong: every call loses all prior error history.
public InventoryItem getItem(String sku) {
    CircuitBreaker cb = CircuitBreaker.ofDefaults(
            "inventory-" + java.util.UUID.randomUUID());
    return cb.executeSupplier(() -> httpGet(sku));
}
```

Share `CircuitBreaker` instances across a sensible downstream/operation boundary via registries/beans; avoid high-cardinality naming and unbounded memory growth.

### 20.2. Enabling Breakers Without HTTP Timeouts

If a call holds a connection for 5 minutes, the breaker waits until completion to record duration/failure—meanwhile exhausting pools and threads. Always set connect/read/response/call timeouts and overall deadlines.

### 20.3. Treating Local Circuit Rejections as Origin 503s

`CallNotPermittedException` occurs **before any HTTP call**. If mapped to `503` on your inbound API, emit `local_circuit_open`, never incrementing `origin_http_503` as if Inventory returned it.

### 20.4. Counting HTTP 400/401/403 as Upstream Outages

Doing so opens breakers because of caller typos or misconfigured tokens. Use proper ignore/record predicates and alert separately on authentication/contract faults.

### 20.5. Falling Back to `stock = 0` to Hide Errors

Downstream failure does not mean out of stock. Fake values lose sales or corrupt decisions. Return `UNAVAILABLE` or fail per business rules.

### 20.6. Retrying Every Exception Outside the Breaker

Retrying 400, 403, TLS faults, Circuit OPEN, and Bulkhead full overloads the system. Filter by status/cause/idempotency with a retry budget.

### 20.7. Placing Bulkheads Outside Long Backoffs

Holding bulkhead permits across a 30-second backoff wastes concurrency on sleeping tasks instead of active I/O. Cap **per attempt** and add a separate overall admission gate if needed.

### 20.8. Calling `block()` on WebFlux Event Loops

Never call `Mono.block()` or synchronous Feign/RestClient directly inside event-loop callbacks. Resilience4j never fixes blocking; offload blocking work or switch to reactive WebClient.

### 20.9. Treating `timeout()` as Server Rollback

A POST may commit even when callers receive `TimeoutException`. Rely on idempotency keys and reconciliation, never blind retries.

### 20.10. Tying Liveness Probes to Every Downstream Circuit

One failing upstream tripping a breaker OPEN can trigger crash-restart loops across healthy services. Separate liveness/readiness roles and track degraded state independently.

## 21. Guided Case Studies

### Case A — Two 503s Then 200, Yet Breaker Stays CLOSED?

CircuitBreaker has `minimumNumberOfCalls=10`, `slidingWindowSize=20`, and `failureRateThreshold=50%`. Only 3 calls arrived, with 2 returning 503.

**Guidance:** Minimum calls has not been reached, so despite the high interim ratio, the breaker stays CLOSED. Test thresholds with sufficient sample counts; size production configs to traffic rather than dropping minimum to 1 just to simplify tests.

### Case B — Downstream 200 Takes 6 Seconds with Zero Errors

Breaker has `slowCallDurationThreshold=2s`, `slowCallRateThreshold=60%`. Out of 10 calls, 8 return 200 after 4 seconds.

**Guidance:** Slow-call rate is 80%, enough to open the breaker once minimum calls are satisfied—no HTTP 5xx needed. Yet the breaker cannot abort an in-flight call; pair with HTTP/whole-call timeouts.

### Case C — 500 Requests, Bulkhead Max 8

RestClient uses semaphore bulkhead `maxConcurrentCalls=8`, `maxWaitDuration=0`, HTTP pool 50, upstream p95=1s.

**Guidance:** At most 8 calls pass the bulkhead concurrently. Excess calls reject locally—not as origin HTTP 429s. With small caps, measure business impact and evaluate queuing/admission policies rather than blindly raising the cap to 500.

### Case D — Circuit Trips Because Users Enter Nonexistent Product Codes

API returns 404 for unknown SKUs; CircuitBreaker records all exceptions and opens after repeated 404s.

**Guidance:** Classify 404 per domain contract—normally ignored in health failure rates or mapped to empty outcomes. Test that 404s do not open the breaker, while alerting separately on 404s from misconfigured routes.

### Case E — `@CircuitBreaker` Never Fires in Spring

A bean calls `this.fetch()`, where `fetch()` carries the annotation. Tests feed continuous 503s yet never see `CallNotPermittedException`.

**Guidance:** Self-invocation bypasses Spring AOP proxies. Move the decorated method to another injected bean or use programmatic decorators. Verify with HTTP mock request counts.

### Case F — `BulkheadFullException` Trips the Circuit OPEN

Decorators wrap CircuitBreaker outside Bulkhead. Local load fills the bulkhead, yet breaker failure rate climbs.

**Guidance:** The outer breaker observes `BulkheadFullException`. Move Bulkhead outside the breaker or add an ignore predicate, verifying metrics. Local overload does not mean origin is down.

### Case G — Retry + Circuit + Timeout Sends Four Requests

`retry(3)` sits outside the breaker, resubscribing to a cold WebClient `Mono`, sending four GETs to origin.

**Guidance:** `retry(3)` means three retries after the initial attempt (four total). Cap attempts, allowlist retryable statuses, set an overall deadline, and confirm whether breaker metrics track per-attempt or per-operation.

### Case H — Payment POST Commits Yet Times Out

CircuitBreaker records a failure. Retries create a duplicate payment using a fresh key per attempt.

**Guidance:** The breaker knows only that the caller received no success response; outcome is unknown. Mint one idempotency key per logical operation when server deduplication exists; otherwise reconcile via lookups.

### Case I — Inventory and Payment Share One Breaker

Inventory failures trip the shared breaker OPEN; healthy PaymentService calls start failing too.

**Guidance:** Separate circuits/bulkheads per downstream and operation/SLA domain without over-fragmenting per request/user. Keep resource boundaries and metrics low-cardinality.

### Case J — 2-Second TimeLimiter Yet Feign Pins Workers for 30 Seconds

An adapter returns an async future wrapping a blocking Feign call; TimeLimiter times out at 2 seconds while Feign's read timeout is 30 seconds.

**Guidance:** Interruption is not guaranteed to stop blocking socket I/O. Align Feign transport timeouts, bulkhead/queue caps, cancellation testing, and total time budgets. Never raise thread counts infinitely to hide pinned workers.

## 22. Checklist for Integrating Resilience4j into HTTP Clients

### Boundary Design

- [ ] Identified which downstream, operations, and SLAs Resilience4j protects.
- [ ] Shared `CircuitBreaker` instances via beans/registries, never per request.
- [ ] Separated circuits/bulkheads across distinct downstream failure domains.
- [ ] Sized count/time windows, min calls, and failure/slow thresholds to traffic.
- [ ] Defined `HALF_OPEN` probe policies, OPEN waits, and controlled operational overrides.
- [ ] Avoided mistaking CircuitBreaker for a rate limiter, thread pool, timeout, or retry loop.

### HTTP and Errors

- [ ] Classified 2xx, 401/403/404/409/412/429, 5xx, and transport faults per contract.
- [ ] Excluded non-health HTTP 4xx errors from blindly degrading upstream health scores.
- [ ] Separated local `CallNotPermittedException`/`BulkheadFullException` from origin HTTP statuses.
- [ ] Configured real transport TLS, proxies, connection pools, and connect/read/response timeouts.
- [ ] Blocked blind retries of unknown-outcome POST/PATCH without server idempotency/reconciliation.
- [ ] Ensured replayable bodies and stable idempotency keys whenever retries are enabled.
- [ ] Prevented uncoordinated multi-layer retries across app, gateway, and mesh.

### Synchronous and Reactive

- [ ] Protected blocking RestClient/OpenFeign/JDK calls via decorators or properly proxied Spring AOP.
- [ ] Kept all blocking calls off Reactor Netty event loops.
- [ ] Bounded workers, queues, and HTTP pools wherever blocking calls are offloaded.
- [ ] Used reactive `CircuitBreakerOperator`/`BulkheadOperator` on `WebClient`, keeping subscriptions lazy.
- [ ] Tested cancellation, timeouts, and bulkhead permit releases across `onError`/`cancel`/`onComplete`.
- [ ] Locked breaker/bulkhead/retry/time-limiter ordering and metered both per-attempt and per-operation.
- [ ] Avoided `Mono.block()` or duplicate `subscribe()` calls forcing execution.

### Fallbacks, Security, and Metrics

- [ ] Kept fallbacks business-safe, never fabricating stock or payment success.
- [ ] Enforced TTLs, provenance, and tenant/principal scoping on cache fallbacks.
- [ ] Excluded bearer tokens, cookies, refresh tokens, PII, and sensitive raw bodies from logs.
- [ ] Instrumented metrics separating circuit states, local rejections, origin statuses, retries, pools, and business outcomes.
- [ ] Kept circuit names low-cardinality; never instantiated per user ID.
- [ ] Decoupled process liveness probes from single-upstream OPEN circuits.

### Testing

- [ ] Tested repeated 503s opening the circuit and preventing subsequent traffic from reaching origin.
- [ ] Tested 404/401 not tripping circuits on caller errors when ignored by policy.
- [ ] Tested `HALF_OPEN` successful/failing/slow probes and probe caps.
- [ ] Tested full bulkheads, local rejections, concurrency, and permit release.
- [ ] Tested slow headers/bodies, TCP resets, proxy 407, and body streaming timeouts.
- [ ] Tested decorator/retry ordering, ensuring permits release during backoffs.
- [ ] Tested unknown POST outcomes, deduplication, and idempotency-key reuse.
- [ ] Verified p95/p99, breaker metrics, and downstream request counts prior to rollout.

**Conclusion:** Resilience4j enables HTTP clients to **detect degraded upstreams, fail fast when needed, and isolate concurrent execution** so faults stay contained. Yet CircuitBreaker, Bulkhead, Retry, and TimeLimiter each hold distinct responsibilities: breakers do not replace timeouts, bulkheads do not replace pools, retries do not create idempotency, and cancellations do not roll back server transactions. Sound integration relies on classifying status/transport/local errors, choosing decorator ordering deliberately, keeping blocking separated from reactive pipelines, guarding deadlines and side effects, and **testing actual HTTP request counts and circuit states under real network faults**.

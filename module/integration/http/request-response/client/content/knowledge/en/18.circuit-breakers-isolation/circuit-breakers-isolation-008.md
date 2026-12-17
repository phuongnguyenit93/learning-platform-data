# Controlled Recovery to Avoid Load Spikes When Services Return

## 1. Scenario: The Service Recovered—and Immediately Crashed Again

Suppose an ordering app runs 20 replicas of Order API, each calling Inventory API to check stock. During an outage, Inventory becomes unreachable for 40 seconds. Circuit breakers in Order transition to `OPEN`, rejecting new calls to relieve pressure. Eventually Inventory restarts and begins returning HTTP 200. Replicas' breakers enter `HALF_OPEN`, pass a few successful probes, and flip back to `CLOSED`.

Disaster can strike **right after the recovery signal**:

- Multiple replicas close their circuits simultaneously, letting massive traffic flood back too early.
- Queued stale tasks drain all at once; many already blew their deadlines yet still issue HTTP calls.
- Clients, gateways, and service meshes simultaneously retry previously failed requests.
- DNS caches, TCP/TLS connections, thread pools, and app caches all warm up at once.
- Newly restarted Inventory—with cold DB pools or caches—takes a sudden spike and starts returning 503s again.
- Breakers flip back to `OPEN`, trapping the system in an **open → probe → close → overload → open** cycle.

Many callers slamming into a newly available resource at once is a **thundering herd**. In HTTP integration, the challenge is not merely knowing whether the server returns 200; it is **bringing traffic back at a rate the server can survive**.

This lesson belongs to the **Circuit Breakers and Isolation** chapter of **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**. The module covers reliable HTTP client design—from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, error handling, observability, and abnormal network testing with JDK HttpClient, Spring RestClient/WebClient, and appropriate transports. Our specific focus here is **controlled recovery to avoid traffic surges when services come back online**.

After studying this lesson, you will be able to:

1. Explain why `HALF_OPEN → CLOSED` **does not automatically provide** gradual traffic ramp-up.
2. Distinguish limits across **request rate**, **concurrency**, **connection pools**, **queues**, and **overall deadlines**.
3. Design staged recovery policies: probing, partial traffic admission, observation, then gradual ramping.
4. Coordinate circuit breakers with bulkheads, rate limiters, exponential backoff, jitter, and `Retry-After`.
5. Handle stale queues, cache stampedes, multiple replicas, and side-effecting write operations.
6. Apply Resilience4j and Spring RestClient/WebClient in explicitly bounded implementations.
7. Test **actual HTTP attempts reaching upstream**, not merely breaker states or application HTTP responses.

> **Technical scope:** Java snippets use Java 17+, Spring Framework 6.x, Reactor, and Resilience4j 2.x across common APIs. Property/dependency/metric names and auto-configuration vary across releases; lock compatible Spring Boot/Spring Cloud BOMs and verify your actual implementation. Thresholds here are **illustrative numbers**, not default production settings.

## 2. How Do Thundering Herds Form?

```mermaid
flowchart LR
    A["Multiple clients/replicas\ndetect recovery simultaneously"] --> D["Wave of requests"]
    B["Retries/backoff\nwithout jitter"] --> D
    C["Queued backlog\nand expired cache TTLs"] --> D
    D --> E["Gateway / sidecar / pool"]
    E --> F["Newly recovered Inventory API"]
    F --> G{"Over capacity?"}
    G -->|Yes| H["Latency rises, 429/503/timeouts"]
    H --> I["Retries and breakers OPEN again"]
    I --> D
    G -->|No| J["Stabilize, gradually ramp traffic"]
```

A recovery wave typically combines **multiple simultaneous traffic sources**:

| Surge source | Example | Mitigation |
| --- | --- | --- |
| Synchronized breaker closures | Many JVMs finish `waitDurationInOpenState` together | Cap post-probe traffic; desynchronize retries |
| In-phase retries | 5,000 clients all sleep exactly 1 s | Jitter and overall retry budgets |
| Queue backlogs | Expired jobs still queued in executors | Check deadlines and discard expired tasks |
| Cache stampede | A key expires TTL and 1,000 requests fetch concurrently | Request coalescing/singleflight, TTL jitter, stale-if-allowed |
| Scale-out | 20 new pods warm HTTP connections simultaneously | Bounded warm-up, readiness checks, aggregate quotas |
| Synchronized polling | Every client polls at the top of the minute | Jitter polling intervals and honor `Retry-After` |
| Multi-hop retries | App x3, gateway x2, mesh x2 | One coordinated retry budget across layers |
| HTTP/2 multiplexing | One connection carries many streams | Bound streams/in-flight calls, not just socket counts |

**Increasing pool sizes is not herd protection.** If upstream handles at most a few hundred requests/second, enlarging pools from 50 to 500 just delivers failures faster.

## 3. Breaker Recovery Is Necessary, Not Sufficient

Circuit breakers typically have three states:

| State | Goal | Behavior on new calls |
| --- | --- | --- |
| `CLOSED` | Admit calls, measure error/slow rate over sliding window | Passes through unless blocked by another protection layer |
| `OPEN` | Cut load to failing dependency | Usually rejects before HTTP transport |
| `HALF_OPEN` | Probe recovery readiness | Grants permission to only a few calls |

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Sufficient error/slow samples exceed threshold
    OPEN --> HALF_OPEN: Wait elapsed + probe trigger met
    HALF_OPEN --> CLOSED: Probes satisfy health policy
    HALF_OPEN --> OPEN: Probes fail health policy
```

**Crucial insight:** in standard designs, once `HALF_OPEN` probes succeed and the breaker transitions `CLOSED`, it **can immediately admit 100% of traffic under CLOSED rules**. It does not automatically step traffic through 10%, 25%, and 50%. If you need **ramp-up**, you must design an additional admission/rate/concurrency control layer.

Furthermore:

- `OPEN → HALF_OPEN` transitions can be **lazy**, occurring only when a new request arrives rather than firing an automatic probe after N seconds.
- `permittedNumberOfCallsInHalfOpenState` caps **probe count** per policy, not total requests/second after returning `CLOSED`.
- Calls admitted while `CLOSED` **earlier** may still be running after the breaker opens.
- Breaker-blocked requests normally have no new upstream HTTP response; `CallNotPermittedException` is not a server `503`.
- Multiple replicas hold **independent breaker state**, uncoordinated across the cluster by default.

## 4. Separating Two Control Loops: Health Protection vs. Load Shaping

Model recovery as **two independent questions**:

1. **Should we try upstream at all?** Decided by the circuit breaker based on health/outcomes.
2. **If allowed, how much traffic may we send?** Decided by rate limiters, bulkheads, and queue admission.

```mermaid
flowchart TD
    A["Order request with valid deadline"] --> B["Admission controller"]
    B --> C{"RPS / concurrency / queue budget?"}
    C -->|No| D["Load shed or degrade"]
    C -->|Yes| E["Circuit breaker"]
    E --> F{"Breaker permission?"}
    F -->|OPEN or out of HALF_OPEN probes| G["DependencyUnavailable"]
    F -->|Allowed| H["HTTP client timeout + pool"]
    H --> I["Inventory API"]
    I --> J["Record latency/outcome"]
    J --> K["Adjust recovery limits"]
```

Decorator ordering varies and determines whether blocked breaker calls consume rate-limiter tokens. Make **chosen ordering explicit** in code and tests, measure quota consumption, and avoid relying blindly on framework defaults.

### 4.1. A Separate Recovery-Throttling State Machine

You can build an operational controller **outside the circuit breaker**:

```mermaid
stateDiagram-v2
    [*] --> DEGRADED
    DEGRADED --> PROBING: Breaker eligible for HALF_OPEN
    PROBING --> RAMPING: Probes succeed, circuit CLOSED
    PROBING --> DEGRADED: Probes fail, circuit OPEN
    RAMPING --> NORMAL: Latency + error + saturation meet targets
    RAMPING --> DEGRADED: Errors/saturation breach thresholds
    NORMAL --> DEGRADED: New incident
```

**`DEGRADED/PROBING/RAMPING/NORMAL` here are application/operational design states, not built-in Resilience4j states.** Never claim "Resilience4j has a `RAMPING` state." This controller may live in operational config, an API gateway policy, a service mesh, or an in-app concurrency controller.

## 5. Be Explicit About Capacity and Limit Units

Upstreams face multiple orthogonal bounds:

| Quantity | Unit | Meaning |
| --- | --- | --- |
| Request rate | requests/second | Requests starting or hitting backend per time window |
| Concurrent operations | simultaneous calls | Requests consuming resources concurrently |
| Connection pool | connections/route | Capacity for retaining and reusing TCP/TLS connections |
| HTTP/2 concurrent streams | streams/connection | Many requests sharing one connection |
| Pending queue | tasks | Requests awaiting permission to proceed |
| Queue wait time | ms | Time spent waiting before dispatch |
| Deadline | ms/seconds | Total remaining time for the logical operation |
| Retry attempts | attempts/operation | Requests/attempts spawned by one business intent |

**Never let one number stand for everything.** `maxConnections=20` does not enforce `20 RPS`, and a CLOSED breaker does not cap concurrency across 200 users.

### 5.1. Estimating In-Flight Load from Rate and Latency

In a steady-state system under stable conditions, Little's Law approximates:

\[
L \approx \lambda W
\]

Where `L` is average concurrent running operations, `λ` is throughput (operations/second), and `W` is average latency (seconds). If Inventory serves 100 req/s at 0.2 s average latency, roughly **20 requests run concurrently**. If latency climbs to 1.2 s at the same arrival rate, concurrency climbs toward **120 in-flight**, straining threads, sockets, and DB pools.

This is a **steady-state** approximation, not exact under queue saturation, retries, or fan-out. It demonstrates why capping RPS alone while ignoring concurrency/latency can still overload systems.

## 6. Defining "Recovered"

A single `200 OK` after an outage is encouraging, yet insufficient proof to unleash 100% traffic. Health policies should verify:

- **Availability:** 5xx, timeout, reset, and decode error rates.
- **Latency:** p50/p95/p99, slow-call rate, and pool wait time.
- **Saturation:** CPU, heap, threads, DB connections, pending queues, outbound pools.
- **Capacity:** actual throughput vs. upstream-published quotas.
- **Data validity:** valid response bodies/schemas, not merely HTTP headers.
- **Stability window:** sustained success over enough samples/duration, not one lucky probe.
- **Downstream dependencies:** Inventory's own DB/caches/queues are ready, not just its HTTP listener.

Illustrative progression:

| Stage | Entry condition | Traffic emission | Transition condition |
| --- | --- | --- | --- |
| **PROBING** | Breaker `HALF_OPEN` | Tiny real traffic with deadlines | Enough valid, fast probes |
| **RAMP 1** | Breaker `CLOSED` | 5–10% of target or small cap | Errors/latency/saturation stable |
| **RAMP 2** | RAMP 1 met targets | Stepwise bounded increase | Enough clean samples, no overload |
| **RAMP 3** | RAMP 2 met targets | Near target capacity | SLOs and quotas remain stable |
| **NORMAL** | Ready for full load | Normal rate/concurrency policies | On new faults, step load back down |

**Percentages above are illustrative only**, not fixed prescriptions. Across 20 replicas, "10% per pod" can still generate **massive aggregate RPS** if shared quotas are ignored; always size from upstream capacity and caller counts.

## 7. `HALF_OPEN` Probes Must Represent Real Traffic

Useful probes verify the **protected operation itself**. `GET /health` returning 200 while a database is down proves nothing about `GET /v1/stocks/{sku}` speed or correctness. Conversely, sending synthetic probes to `POST /reservations` risks real side effects.

Principles:

1. Enforce timeouts and overall deadlines on every probe; never hang `HALF_OPEN` slots indefinitely.
2. Cap concurrent probes and resulting physical connections.
3. Validate actual response bodies/schemas when required by API contracts.
4. Never send **write POSTs purely as health probes** unless the API explicitly provides a safe test/reconciliation mode.
5. If a `404` probe is a valid business outcome, classify it accurately; never treat it as an availability error merely because status != 200.
6. Keep retries out of probes so one "probe" does not fire five network attempts.
7. Across multiple zones/replicas, define clearly which caller probes which upstream.

### 7.1. Why Three Successful Probes Cannot Unlock Full Capacity

Suppose a backend handles 100 req/s, and three sequential probes run at 1 req/s. They prove **low-load viability**, not stability at 100 req/s. Therefore `HALF_OPEN` success should trigger **RAMPING**, not drop all traffic caps.

## 8. Ramp-Up Uses Both Rate Limits and Concurrency Limits

Two common controls:

- **Rate limit:** new requests allowed to start per unit time.
- **Concurrency limit / bulkhead:** active in-flight requests consuming resources.

Rate limits alone fail when latency spikes and in-flight calls accumulate. Concurrency limits alone allow ultra-fast responses to produce huge request rates breaching upstream quotas.

Illustrative policy table:

| Stage | Max new requests/s (cluster-wide) | Max concurrent HTTP ops (cluster-wide) |
| --- | ---: | ---: |
| PROBING | 3 | 3 |
| RAMP 1 | 20 | 6 |
| RAMP 2 | 40 | 12 |
| RAMP 3 | 70 | 18 |
| NORMAL | 100 | 25 |

These numbers assume **cluster-wide quotas** requiring cross-replica coordination, not isolated per-JVM `RateLimiter` instances sharing no state. With local limiters only, compute `effective cluster limit ≈ sum(local limits)`.

### 8.1. AIMD Principle for Signal-Driven Adaptation

An adaptive strategy is **additive increase, multiplicative decrease** (AIMD):

1. When stable across a sufficiently long observation window, **increase quota in small additive steps**.
2. When timeout/503 rates or latency/saturation spike, **cut quota by a larger multiplicative factor**.
3. Wait for stabilization before raising again; never adjust thresholds on every single request.

For example: 20 → 25 → 30 RPS while healthy; on overload drop 30 → 15 RPS. This is a control principle only—not a guarantee these exact numbers fit every Inventory API.

**Controllers need lower/upper bounds, hysteresis, observation windows, and fail-safes.** Noisy low-traffic metrics must never cause continuous quota oscillation.

## 9. Preventing Stale Queues from Delivering a "Second Punch"

After a 40-second outage, an executor might hold thousands of queued tasks. Closing the breaker and draining them FIFO wastes connections on expired tasks while fresh user requests wait behind them.

```mermaid
flowchart TD
    A["Queued backlog"] --> B{"Deadline still valid?"}
    B -->|No| C["Drop / time out; skip upstream"]
    B -->|Yes| D{"Operation still needed & safe to retry?"}
    D -->|No| E["Cancel / reconcile state"]
    D -->|Yes| F{"Rate/concurrency quota left?"}
    F -->|No| G["Fail fast or bounded wait"]
    F -->|Yes| H["Circuit breaker + HTTP"]
```

**Never hold unbounded queues "waiting for the server to recover."** Queues only accumulate debt, spike latency, and hide overload. Every entry should carry:

- Logical operation deadline/TTL.
- Operation type: GET, idempotent POST, or background job.
- Priority and appropriate quota to prevent starvation.
- Cancellation hook when callers abandon waiting.
- Attempt count and retry budget/plan.
- Reconciliation metadata for uncertain writes.

### 9.1. Drain Queues by Deadline, Not Enqueue Time Alone

Suppose request A waited 10 seconds with a 2-second deadline, while freshly arrived request B has 1.5 seconds left. Running A before B just for FIFO helps nobody; A **already expired** and should drop before touching HTTP. B can proceed if quota and priority allow.

No single queue policy fits all systems: batch jobs or obligated transactions require durable retries, idempotency, and state machines; **never silently drop an obligated transaction** merely because an HTTP caller stopped waiting.

## 10. Load Shedding: Better Early Rejection Than Wasted Sockets

When traffic exceeds recovery capacity, you can:

1. **Fail fast** with a structured `DependencyUnavailable` error.
2. Return HTTP `503` from your own app/gateway when appropriate, with a grounded `Retry-After`.
3. Return HTTP `429` if this genuinely enforces a caller rate limit/quota per API contract.
4. Serve degraded results for **non-critical** data labeled with freshness/source.
5. Enqueue batch work into a **bounded** queue backed by durable consumers and deadlines per contract.

**Returning `503` from Order API is an Order-generated response**, not proof Inventory returned `503`. Record origin and circuit/limiter state in telemetry. Never attribute upstream status codes to requests rejected locally prior to transport.

### 10.1. When Is `Retry-After` Appropriate?

`Retry-After` suggests how long a client should wait before retrying, commonly paired with `429` and `503`. **It is a policy hint**, not a guarantee the service will be healthy in exactly that many seconds. Clients must enforce upper caps, add reasonable jitter, and **never breach deadlines** waiting for the header.

## 11. Multi-Replica Reality: 10 RPS per Pod Can Mean 200 RPS Total

Suppose Inventory enforces a **100 req/s customer-wide quota**, and Order runs 20 pods. Setting a local limiter of `10 req/s` on **each** pod yields up to:

\[
20 \times 10 = 200\ \text{req/s}
\]

**Double** upstream's quota. Even with per-pod limiters, all 20 pods transitioning CLOSED simultaneously can create bursts.

Three coordination approaches:

| Approach | Pros | Cons |
| --- | --- | --- |
| Static per-replica split | Simple, zero external coordination | Must update on scaling; uneven traffic wastes quota |
| Distributed rate limiter/quota service | Tracks aggregate cluster quota closely | Extra cost, latency, and its own failure modes |
| Centralized gateway/service mesh quota | Sits near traffic aggregation point | Couples to gateway/mesh; requires careful retry/hop semantics |

**Regardless of approach, aggregate quotas must include every other caller** hitting the same Inventory, not just Order API. Cluster-wide limiters also require fallback rules when quota stores are unreachable: fail open or fail closed depending on operation risk.

### 11.1. Jitter Across Replicas

If all replicas share `waitDurationInOpenState=10s` and fire probes/retries together, load comes in waves. Spreading **retry/poll/warm-up timings** via jitter and capping per-upstream probes breaks synchronization. Avoid randomizing thresholds per replica to the point observability breaks; prefer jittering **retry timings or schedules** under controlled policies.

## 12. Resilience4j: Combining Circuit Breaker, Rate Limiter, and Bulkhead

Resilience4j provides separate components: `CircuitBreaker` guards by outcome, `RateLimiter` paces permissions over time, and `Bulkhead` bounds concurrent execution. Example configuring all three for an Inventory **read** client:

```java
import java.time.Duration;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.ratelimiter.RateLimiter;
import io.github.resilience4j.ratelimiter.RateLimiterConfig;

CircuitBreakerConfig breakerConfig =
        CircuitBreakerConfig.custom()
                .slidingWindowType(
                        CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
                .slidingWindowSize(20)
                .minimumNumberOfCalls(10)
                .failureRateThreshold(50.0f)
                .slowCallRateThreshold(60.0f)
                .slowCallDurationThreshold(Duration.ofMillis(800))
                .waitDurationInOpenState(Duration.ofSeconds(10))
                .permittedNumberOfCallsInHalfOpenState(3)
                .build();

CircuitBreaker breaker =
        CircuitBreaker.of("inventory-read", breakerConfig);

RateLimiterConfig rateConfig = RateLimiterConfig.custom()
        .limitForPeriod(10)
        .limitRefreshPeriod(Duration.ofSeconds(1))
        .timeoutDuration(Duration.ZERO)
        .build();
RateLimiter limiter =
        RateLimiter.of("inventory-recovery-rate", rateConfig);

BulkheadConfig bulkheadConfig = BulkheadConfig.custom()
        .maxConcurrentCalls(6)
        .maxWaitDuration(Duration.ZERO)
        .build();
Bulkhead bulkhead =
        Bulkhead.of("inventory-recovery-concurrency", bulkheadConfig);
```

In this example:

- Breaker waits for 10 samples before evaluating failure/slow thresholds.
- RateLimiter grants up to 10 permits per 1-second period **for that limiter instance**; it is not cluster-wide if each JVM creates its own instance.
- Bulkhead allows at most 6 concurrent calls through that instance.
- `timeoutDuration(Duration.ZERO)` and `maxWaitDuration(Duration.ZERO)` fail fast without holding threads during recovery. Policies may allow short waits if APIs accept bounded queues within remaining deadlines.

**Do not add the three numbers into "10 connections."** Each guards a distinct risk.

### 12.1. Composing Decorators Intentionally

Given an HTTP-calling `Supplier<Stock>`:

```java
import java.util.function.Supplier;

Supplier<Stock> rawHttp = () -> inventoryClient.getStock("SKU-42");

Supplier<Stock> withBreaker =
        CircuitBreaker.decorateSupplier(breaker, rawHttp);
Supplier<Stock> withRate =
        RateLimiter.decorateSupplier(limiter, withBreaker);
Supplier<Stock> controlled =
        Bulkhead.decorateSupplier(bulkhead, withRate);

Stock result = controlled.get();
```

`Stock` and `inventoryClient` are illustrative types/dependencies defined in subsequent sections. Execution flows: **bulkhead → rate limiter → breaker → HTTP**.

Key implications of this order:

1. A call may consume a **rate permit** even if the inner breaker immediately rejects it. That is an explicit policy tradeoff here, not an automatic bug.
2. Because limiter and bulkhead are **fail-fast**, neither pins threads waiting for permits; if switching to waits, include wait time in deadlines.
3. Moving the breaker outside the bulkhead causes `BulkheadFullException` to be recorded by the breaker as an upstream failure **unless excluded by policy**. Never blindly blame client resource contention on Inventory.
4. Adding a retry decorator **inside vs. outside the breaker** alters sample counts seen by the breaker.

**Never copy decorator orders without testing.** Write integration tests confirming error origins, actual attempts, permit consumption, and metrics under your project's setup.

## 13. Spring RestClient: Illustrating a Protected HTTP Operation

For synchronous services, `RestClient` can serve as transport. Timeouts must be configured on the request factory; breakers/rate limiters never enforce socket connect/read timeouts.

```java
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.function.Supplier;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

public record Stock(String sku, int available) {}

HttpClient jdkClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdkClient);
factory.setReadTimeout(Duration.ofSeconds(3));

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(factory)
        .build();

Supplier<Stock> httpCall = () ->
        restClient.get()
                .uri("/v1/stocks/{sku}", "SKU-42")
                .retrieve()
                .body(Stock.class);

Supplier<Stock> guarded =
        CircuitBreaker.decorateSupplier(breaker, httpCall);
Supplier<Stock> rateControlled =
        RateLimiter.decorateSupplier(limiter, guarded);
Supplier<Stock> isolated =
        Bulkhead.decorateSupplier(bulkhead, rateControlled);

Stock stock = isolated.get();
```

This snippet reuses `breaker`, `limiter`, and `bulkhead` from section 12; declarations show a **composition pattern**, not a complete standalone Java file with package/all imports. `example.com` is illustrative only.

When limiter rejects, callers get `RequestNotPermitted`; when bulkhead saturates, `BulkheadFullException`; when breaker is OPEN, `CallNotPermittedException`. None of these **are HTTP responses** from Inventory. Adapters should translate them into domain/application errors like `DependencyTemporarilyUnavailable` or `CapacityExceeded` while retaining cause codes for observability.

### 13.1. Limitations of This Example

- `limitForPeriod(10)` is not a cluster-wide distributed token bucket. Burst/refill behavior depends on the implementation's period scheduler.
- In-flight HTTP calls hold threads until transport timeout. Bulkhead caps affected threads, **without aborting active I/O itself**.
- HTTP `200` responses still require JSON body checks, SKU matching, and `available >= 0`. Malformed schemas are not business successes.
- `JdkClientHttpRequestFactory` lacks some pooling/TLS tuning knobs found in Apache 5; verify your request factory before tuning pools.
- Production apps need bean lifecycles and metrics, never instantiating breakers/clients per request.

## 14. WebClient: Protecting per Subscription Without Blocking Event Loops

With `WebClient`, HTTP exchanges start upon subscription. Use `resilience4j-reactor` to guard **each subscription**:

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import io.github.resilience4j.reactor.ratelimiter.operator.RateLimiterOperator;

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .build();

Mono<Stock> stockMono = Mono.defer(() ->
        webClient.get()
                .uri("/v1/stocks/{sku}", "SKU-42")
                .retrieve()
                .bodyToMono(Stock.class)
                .timeout(Duration.ofSeconds(2)))
        .transformDeferred(CircuitBreakerOperator.of(breaker))
        .transformDeferred(RateLimiterOperator.of(limiter));
```

`Stock` comes from section 13; `breaker` and `limiter` are managed, reused instances. Requires a compatible `resilience4j-reactor` dependency. `RateLimiterOperator` does not make a local limiter cluster-wide.

**Operator order matters:**

- Timeout sits **before `CircuitBreakerOperator`** so the breaker observes publisher timeout errors when they happen.
- Outer `RateLimiterOperator` evaluates rate permits before subscriptions reach the breaker. If the breaker is OPEN, rate permits may still be consumed per policy.
- Constructing an unsubscribed `Mono` neither issues network requests nor consumes pool resources.
- Never call `block()` on a WebFlux event loop waiting for recovery responses; that stalls event loops handling network I/O and timers.

To cap **reactive concurrency**, pair with appropriate bulkhead operators or limit source subscriptions/fan-out in adapters (`flatMap(fn, concurrency)`, pool/connector limits). Reactor backpressure **does not automatically enforce API RPS quotas**.

### 14.1. Never Self-Subscribe to "Drain Queues Fast"

Anti-pattern:

```java
// WRONG: fires independent requests, losing caller cancellation.
pendingSkus.forEach(sku ->
        webClient.get()
                .uri("/v1/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(Stock.class)
                .subscribe(this::saveToCache));
```

Each `subscribe()` launches an uncoordinated request, dropping caller cancellation/deadlines and scaling traffic linearly with SKU count. Replace with a bounded-concurrency pipeline enforcing retries, deadlines, and explicit error handling. Avoid calling `subscribe()` inside domain services when lifecycles should remain chained to the HTTP caller.

## 15. Exponential Backoff with Full Jitter

Even before breakers block or when Inventory returns `503`, **synchronized retries at fixed intervals** create herds.

Suppose 1,000 callers fail at 10:00:00.000. If all retry at 1 s, 2 s, and 4 s **without jitter**, traffic spikes in waves. With **full jitter**, retry times scatter across the backoff window.

```text
Attempt 1 fails at T0
  Base backoff: 200 ms
  Max backoff:  4,000 ms

retryIndex = 0: cap=200 ms, random wait in [0, 200] ms
retryIndex = 1: cap=400 ms, random wait in [0, 400] ms
retryIndex = 2: cap=800 ms, random wait in [0, 800] ms
retryIndex = 3: cap=1,600 ms, random wait in [0, 1,600] ms
retryIndex >= 5: cap <= 4,000 ms
```

Java illustration calculating the delay safely against overflow:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class BackoffPolicy {
    private BackoffPolicy() {}

    public static Duration fullJitter(
            int retryIndex, long baseMs, long maxMs) {
        if (retryIndex < 0 || baseMs <= 0
                || maxMs < baseMs || maxMs == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid backoff config");
        }

        long cap = baseMs;
        for (int i = 0; i < retryIndex && cap < maxMs; i++) {
            cap = cap > maxMs / 2
                    ? maxMs
                    : Math.min(maxMs, cap * 2);
        }
        long waitMs = ThreadLocalRandom.current()
                .nextLong(cap + 1);
        return Duration.ofMillis(waitMs);
    }
}
```

**Full jitter can yield 0 ms.** That is inherent to the distribution; if backends require at least 50 ms pause, enforce an explicit floor and re-test. This calculates **delays** only, not a retry loop. Never call `Thread.sleep(...)` on Reactor event loops; use `Retry.backoff(...)` with jitter in reactive code.

### 15.1. What Additional Bounds Does Backoff Need?

Jitter does not make requests idempotent or replace limits:

- Maximum attempts, e.g., 2 or 3 per contract.
- Maximum total elapsed time for the logical operation.
- Total retry budgets and circuit breaker permissions.
- Respecting `Retry-After`, quotas, and upstream overload signals.
- Never retrying business 400/401/403/404 errors.
- Never immediately retrying `CallNotPermittedException` inside OPEN circuits.
- Never retrying side-effecting POSTs without server-supported idempotency/reconciliation.

## 16. `Retry-After`: Parsing Units, Dates, and Deadlines Accurately

An HTTP response might contain:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
Content-Type: application/json

{"code":"TEMPORARY_OVERLOAD"}
```

`Retry-After: 3` means **3 seconds**, not 3 milliseconds. Values can also use **HTTP-date**; parsers must validate formats and compute remaining duration.

Helper snippet parsing and capping delays:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Optional<Duration> parse(
            String header, Clock clock, Duration maxDelay) {
        if (header == null || header.isBlank()
                || maxDelay.isNegative()) {
            return Optional.empty();
        }
        String raw = header.trim();
        try {
            if (raw.matches("[0-9]+")) {
                long seconds = Long.parseLong(raw);
                Duration value = Duration.ofSeconds(seconds);
                return Optional.of(value.compareTo(maxDelay) > 0
                        ? maxDelay : value);
            }
            var when = ZonedDateTime.parse(
                    raw, DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            Duration until = Duration.between(
                    clock.instant(), when);
            if (until.isNegative()) {
                until = Duration.ZERO;
            }
            return Optional.of(until.compareTo(maxDelay) > 0
                    ? maxDelay : until);
        } catch (RuntimeException invalidHeader) {
            return Optional.empty();
        }
    }
}
```

Time parsing here is condensed; production code must guard header length/formats, choose appropriate clocks, and define policies when upstream delays exceed SLAs. **Never trust arbitrary `Retry-After` headers to hold queues indefinitely.** If suggested delay exceeds remaining overall deadline, fail/complete the operation cleanly rather than issuing an expired request.

### 16.1. Can You Add Jitter After `Retry-After`?

Adding **non-negative jitter** avoids thousands of clients waking at the exact server-suggested instant, provided you:

1. Never retry **before** the minimum duration required by server/contract.
2. Never exceed max wait caps or caller deadlines.
3. Never block synchronous requests for minutes when fast responses are expected.
4. Count all attempts across gateways/meshes.

If `429` occurred because quota ran out, fix limiter/quota allocation rather than retrying at the same pace.

## 17. Cache Stampedes and Singleflight

Right when Inventory recovers, a cache entry like `stock:SKU-42` may expire. If 500 concurrent requests miss cache and fetch **the exact same value**, the system sends 500 HTTP calls where one fetch suffices.

**Request coalescing** (singleflight) collapses concurrent in-flight requests for the same key into one shared fetch within an application instance.

Cache-read example using `CompletableFuture`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;

public final class StockSingleflight {
    private final ConcurrentHashMap<String,
            CompletableFuture<Stock>> inFlight =
            new ConcurrentHashMap<>();

    private final Function<String,
            CompletableFuture<Stock>> fetcher;

    public StockSingleflight(
            Function<String, CompletableFuture<Stock>> fetcher) {
        this.fetcher = fetcher;
    }

    public CompletableFuture<Stock> fetch(String sku) {
        CompletableFuture<Stock> shared =
                inFlight.computeIfAbsent(
                        sku, key -> fetcher.apply(key));

        // remove(key, sameFuture) avoids removing a newer fetch.
        shared.whenComplete((value, error) ->
                inFlight.remove(sku, shared));

        // Dependent future: one waiter cancelling does not cancel
        // the shared future used by other callers.
        return shared.thenApply(Function.identity());
    }
}
```

The code safely avoids evicting a newer fetch: `remove(key, shared)` deletes only if the map still points to that exact future. Registering the callback **after `computeIfAbsent`** ensures cleanup even if `fetcher` returns an already-completed future.

**Mandatory guardrails:**

- This provides **per-JVM singleflight**, not deduplication across 20 replicas.
- Every underlying fetch needs timeouts/cancellation and bounded `inFlight` map size; stalled futures must never pin keys forever.
- **Never share results across users/tenants/permissions** unless cache keys fully include security scopes.
- Returning a dependent future lets individual waiters cancel without aborting the shared fetch; the shared fetch itself still needs an **independent deadline**.
- Never use this pattern for **order/payment POSTs** merely because payloads match; writes need idempotency keys and state machines, not request coalescing.

### 17.1. Singleflight Does Not Replace Caching

Singleflight merges only **concurrent overlapping** calls per key. Once the shared future finishes and clears from `inFlight`, subsequent requests fetch again. Long-term load reduction requires TTL/freshness-bounded caches. Never cache failed fetches as successes.

## 18. Stale-While-Revalidate: Reducing Load Without Lying

For **display-only** data, serving labeled stale snapshots while rate-limiting background revalidation smooths traffic spikes when caches expire together.

```mermaid
flowchart TD
    A["GET product summary"] --> B{"Cache fresh?"}
    B -->|Yes| C["Return verified fresh data"]
    B -->|No| D{"Cache stale within allowance?"}
    D -->|Yes| E["Return DEGRADED/STALE with timestamp"]
    E --> F["Async revalidate max 1 fetch/key"]
    D -->|No| G["Go through admission + circuit + HTTP"]
    F --> G
```

Safety rules:

| Data | Stale return allowed? | Rationale |
| --- | --- | --- |
| Auxiliary product title/description | Yes, if contract allows | Does not govern commits |
| Product recommendations | Yes, with `degraded/source` | Widget can degrade or refresh later |
| Indicative display price | Only with clear disclosures | Never use stale price at checkout |
| Stock quantity confirming orders | Usually no | Corrupts inventory truth |
| Payments / access permissions | Never fake success | Requires fresh authoritative verification |
| Audit/compliance data | Strict regulatory constraints | Never mark verified without checks |

**Never refresh `cachedAt` when re-reading stale entries.** Preserve origin timestamps, TTL/stale windows, and tenant scopes. Write to cache only from validated responses; never cache `401/503` as "no data."

## 19. Warm-Up: Bounded Connection, Cache, and Backend Initialization

After an outage, many layers start cold:

- DNS or service-discovery caches need refreshing.
- TCP/TLS connections must re-establish.
- HTTP/2 sessions and connection pools must stabilize.
- JVM JIT/serializers/codecs may still be cold.
- Inventory itself may be warming DB pools, schemas, caches, and hot indices.

**Controlled warm-up** means:

1. Sending only small, safe, deadline-bounded volumes of representative requests.
2. Staggering startup across replicas via jitter/rolling rollouts.
3. Never opening thousands of connections just to "pre-warm pools."
4. Never sending real-write POSTs as health probes.
5. Checking readiness of **critical downstream dependencies**, not just HTTP port listeners.
6. Never assuming a 200 warm-up GET proves backend peak capacity.
7. Keeping caps low and observing when warm-ups fail instead of retrying harder.

### 19.1. Connection Reuse Is Not the Only Goal

Opening bursts of TCP/TLS connections spikes handshake CPU right when systems are fragile. Over HTTP/2, one connection multiplexes many streams; socket counts do not equal concurrency. Inspect real transport metrics instead of running loops creating fresh `HttpClient`s to "warm up."

### 19.2. Readiness Differs from Traffic Ramp

A pod reporting **Ready** tells load balancers it can receive traffic—not that it can immediately absorb 100% peak load. Pair deployment strategies (rolling canaries, startup/readiness probes) with rate/concurrency ramps; never rely on a single readiness bit to tame thundering herds.

## 20. Choosing Signals to Ramp Up or Throttle Down

Recovery controllers should act on **sufficiently sampled observation windows**, never reacting to single responses:

| Signal | Healthy when | Reaction if unhealthy |
| --- | --- | --- |
| HTTP 5xx/transport error rate | Below defined SLO | Cut quota; inspect upstream/gateway errors |
| p95/p99 latency | Within SLA target | Reduce concurrency/rate; inspect saturation |
| Pool pending/lease waits | Not accumulating | Cut admissions; hunt leaks/slow bodies |
| Retry attempts per logical call | Not surging | Reduce retries, add jitter |
| Rate-limited `429` | Rare and handled cleanly | Lower outbound RPS, obey `Retry-After` |
| Upstream CPU/DB queues | Headroom visible in telemetry | Pause ramping; potentially step load back |
| `HALF_OPEN` probe outcomes | Sufficient accurate, fast samples | Revert to OPEN/degraded per policy |
| Business correctness | JSON/contracts trustworthy | Never treat "200 with wrong payload" as recovered |

Example policy: ramp 20 → 30 RPS **only after two consecutive windows** with adequate sample counts, p95 under 400 ms, failure rate under 1%, and flat pending queues; if 5xx exceeds 5% or p95 doubles, cut quota to 15 RPS. Thresholds are illustrative; **each project must define real SLOs and capacity**.

### 20.1. Hysteresis Prevents Oscillation

Using the exact same 2% threshold for both raising and lowering quotas causes thrashing whenever errors hover between 1.9% and 2.1%. Configure **downward triggers faster than upward triggers**, require multiple healthy windows before stepping up, and enforce cooldown intervals between changes.

Never auto-ramp based on a p95 computed from three requests; enforce a minimum sample floor. Without enough data, stay conservative and keep observing.

## 21. Distinguishing HTTP 429, 503, 504, and Local Rejections

| Event | Origin | Recovery implication |
| --- | --- | --- |
| Upstream `429 Too Many Requests` | Upstream or gateway quota | Lower request rate, inspect `Retry-After` |
| Upstream `503 Service Unavailable` | Service/gateway | Possible fault or overload; increase backoff |
| `504 Gateway Timeout` | Gateway waiting on upstream | Real HTTP response, not local client socket timeout |
| `CallNotPermittedException` | Client circuit breaker | Zero new HTTP attempts through protected call |
| `RequestNotPermitted` | Client rate limiter | Zero new attempts through limiter; does not prove upstream fault |
| `BulkheadFullException` | Client bulkhead | Client concurrency budget exhausted |
| DNS/TCP/TLS/read timeout | Respective HTTP transport/hop | No complete HTTP response if failed before headers |

Just because Order API returns `503` to users on local limiter rejection does not mean Inventory API returned `503`. Record `error.origin=CLIENT_LIMITER` vs. `UPSTREAM_HTTP` accurately so operators do not scale the wrong service.

**Do not trip breakers mechanically on `429`.** Quotas do not automatically imply Inventory is "broken." Separate rate-limiter/retry policies often fit better. Still, if upstream 429 indicates real saturation protection, reduce load; decide from contracts and signals.

## 22. Overall Deadlines: Never Drain Expired Requests

Suppose Order API has a **2-second** budget. A request waits 900 ms in the limiter, 400 ms in the bulkhead, and 500 ms on the network—1,800 ms already spent. Launching a fresh 2-second retry blows the SLA and wastes sockets.

A monotonic in-process `Deadline`:

```java
import java.time.Duration;

public final class Deadline {
    private final long startNanos;
    private final long budgetNanos;

    private Deadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        this.startNanos = System.nanoTime();
        this.budgetNanos = budget.toNanos();
    }

    public static Deadline after(Duration budget) {
        return new Deadline(budget);
    }

    public Duration remaining() {
        long elapsed = Math.max(
                0L, System.nanoTime() - startNanos);
        return Duration.ofNanos(
                Math.max(0L, budgetNanos - elapsed));
    }

    public boolean expired() {
        return remaining().isZero();
    }
}
```

This models **short relative deadlines** within one JVM; never send `System.nanoTime()` over HTTP because monotonic clocks are meaningless across hosts.

Before each attempt:

```java
Duration remaining = deadline.remaining();
if (remaining.compareTo(Duration.ofMillis(150)) < 0) {
    throw new IllegalStateException(
            "Insufficient budget for a new HTTP attempt");
}

// Cap request/transport timeout to remaining budget.
Duration attemptBudget = remaining.compareTo(
        Duration.ofMillis(600)) < 0
        ? remaining
        : Duration.ofMillis(600);
```

Operation-level deadlines must encompass **queues, admission, retry backoff, network I/O, body parsing, and downstream work**. HTTP request timeouts cover only a slice; with `WebClient.timeout(...)`, ensure the operator wraps the full lifecycle from true operation start.

## 23. Three-Layer Retries and Operation-Wide Budgets

```mermaid
flowchart LR
    A["1 logical Order operation"] --> B["Application retry x3"]
    B --> C["Gateway retry x2"]
    C --> D["Service mesh retry x2"]
    D --> E["Up to 12 upstream attempts"]
```

In worst-case multiplicative retries, **one operation** can emit 12 real backend attempts. Once the breaker closes, uncoordinated multi-layer retries can immediately exceed recovery quotas.

Rules:

- Every logical operation carries an **attempt budget and overall deadline**.
- Retry only recoverable faults and **safe methods/contracts**.
- `GET` retries more safely than transactional `POST`, yet still requires quota, cache, side-effect, and overall-deadline checks.
- Idempotency-key `POST`s are safe to retry only when upstream genuinely enforces key semantics.
- Never generate a fresh idempotency key for **each attempt** of the same transaction.
- When blocked by an `OPEN` breaker, never busy-loop retries.
- Track attempts across client, gateway, and mesh—not just Java method invocations.
- In Spring Cloud OpenFeign, default retryers differ from core Feign; inspect `Retryer` and live behavior.

### 23.1. Recovery May Require Disabling Retries Temporarily

Right when Inventory recovers, allowing **one attempt per logical GET** puts far less strain on total load than three attempts. Re-enable bounded retries once the backend stabilizes and quota headroom returns. This is an operational/architectural policy, not something circuit breakers do automatically.

## 24. Quantitative Example: Returning 20 Replicas After an Outage

Assumptions (computational model only):

| Parameter | Value |
| --- | ---: |
| Order API replicas | 20 |
| Verified steady-state Inventory capacity | 100 req/s |
| Queued stale requests after outage | 2,000 |
| Checkout HTTP request deadline | 2 seconds |
| `HALF_OPEN` breaker per replica | Max 2 probes |
| Average steady-state latency | 200 ms |
| Initial recovery cap | 20 RPS cluster-wide |

Even at **2 probes per replica**, 20 replicas entering `HALF_OPEN` simultaneously can emit **40 concurrent probes**. While below steady-state RPS, that burst can still overwhelm a freshly restarted backend if synchronized.

Illustrative rollout plan:

| Milestone | Goal | Cluster RPS | Max cluster in-flight | Hold/advance condition |
| --- | --- | ---: | ---: | --- |
| T0: incident | Protect Inventory | 0 via OPEN breaker | Old in-flight only | Safe task cleanup/cancellation |
| T1: probe | Check recovery | Tiny, capped probes | 3–6 | HTTP + body/schema valid |
| T2: ramp 1 | Low initial load | 20 | 6 | Errors/latency/pools stable |
| T3: ramp 2 | Step up after clean windows | 40 | 12 | Zero saturation |
| T4: ramp 3 | Step up further | 70 | 18 | SLOs continue passing |
| T5: normal | Verified capacity | 100 | 25 | Steady-state limits remain active |

20, 40, 70, and 100 RPS and concurrency caps illustrate pacing only, with no guarantee for real upstream capacities.

**Crucial arithmetic:** 2,000 queued requests with 2-second deadlines **cannot simply be drained over 100 seconds at 20 RPS** and claimed "processed." Most synchronous checkout calls already expired and should be rejected/cleaned up per contract; durable obligations belong in dedicated queues/outboxes with idempotency/reconciliation.

### 24.1. What If Every Pod Sets 20 RPS Locally?

`20 pods × 20 RPS/pod = 400 RPS`—four times the 100 RPS capacity. Hence the table specifies **cluster-wide** limits. Equal static splits would permit only `1 RPS/pod`, yet uneven traffic distribution across pods makes gateway quotas or distributed limiters much more flexible.

### 24.2. What If p95 Spikes Mid-Ramp?

Suppose at 40 RPS, p95 latency breaches threshold and backend pool pending rises. Do not advance to 70 RPS merely because HTTP 500s stay zero. Cut rate/concurrency, hold steady, inspect errors/latency, and pinpoint bottlenecks. If calls linger in-flight past deadlines, fix cancellation and body release before admitting more traffic.

## 25. Multi-Zone, Multi-Tenant, and Partial Recovery

In reality Inventory rarely fails or recovers uniformly. Examples:

- One availability zone loses connectivity while another runs normally.
- GET endpoints serve from cache while write POSTs stall on the database.
- One tenant holds a lower quota than others.
- One shard serving specific SKUs fails.
- One HTTP client routes through a different proxy than others.

Tie recovery signals to **protected failure domains and routes**. One global breaker across all AZs/endpoints blocks too broadly; one breaker **per SKU** explodes state and metric cardinality.

| Design | Benefit | Risk |
| --- | --- | --- |
| Breaker per dependency | Simple, easy to observe | One broken endpoint blocks healthy ones |
| Breaker per read/write operation | Matches differing semantics and fallbacks | More instances/config |
| Breaker per clearly bounded zone | Isolates zonal faults | Must control fallback routing and failover |
| Breaker per tenant | Isolates tenant quota/faults | ID/metric explosion with dynamic tenants |
| Centralized gateway rate limiting | Enforces cluster-wide aggregate limits | Gateway itself requires HA and observability |

**Never blindly shift all traffic from zone A to zone B** when A fails. Traffic shifting can trigger a thundering herd in zone B; verify spare capacity, data residency, token scopes, and consistency first.

### 25.1. Admission Fairness and Prioritization

If Order API shares one quota across checkout, inventory reports, and prefetch jobs, background jobs can swallow recovery capacity immediately. Use **tiered quotas**:

1. Prioritize valid, in-deadline, user-critical requests first.
2. Cap batch jobs, prefetching, or scheduled refreshes under separate limiters.
3. Reserve minimum quota for critical operations without bypassing auth/permissions.
4. Enforce fairness/anti-starvation so low-priority tasks do not hang forever.
5. Never borrow one tenant's quota to serve another unless policy explicitly allows it.

## 26. Building a Recovery Controller: Responsibilities and Pseudo-Code

A recovery controller adjusts rates/quotas from aggregated metrics. **Never adjust limiters on every individual HTTP response**; doing so causes oscillation and race conditions across instances.

Conceptual algorithm:

```text
State = PROBING
AllowedRate = MIN_RATE
AllowedConcurrency = MIN_CONCURRENCY

Each evaluation window W with sufficient samples:
    If breaker still OPEN:
        hold MIN_RATE; never bypass breaker
    If breaker HALF_OPEN:
        admit permitted probes only; do not drain backlog
    If breaker CLOSED and data healthy for K consecutive windows:
        AllowedRate = min(MAX_RATE, AllowedRate + STEP_RPS)
        AllowedConcurrency = min(MAX_INFLIGHT, AllowedConcurrency + STEP)
        State = RAMPING or NORMAL
    If timeout/5xx/p95/pool pending exceed thresholds:
        AllowedRate = max(MIN_RATE, floor(AllowedRate * 0.5))
        AllowedConcurrency = max(MIN_INFLIGHT,
                                 floor(AllowedConcurrency * 0.5))
        State = RAMPING or DEGRADED
    If insufficient samples:
        hold current limits, do not assume healthy

Every admission:
    Accept only calls with valid deadline and permission
    Circuit breaker then retains right to reject
    Never spawn retries exceeding total budget
```

This is **policy pseudo-code**, not a built-in Resilience4j API. To implement:

- Decide where `AllowedRate` lives: gateway, distributed limiter, or coordinated local config.
- Use locks/versions/leases or a single controller leader so replicas do not simultaneously multiply cluster increments.
- Sample over long enough windows to avoid reacting to tiny samples.
- Enforce min/max bounds, cooldowns, step sizes, and hysteresis.
- Handle missing controller/metrics safely: hold conservative bounds rather than defaulting to "full traffic."
- Audit every quota shift, reason, and actor/automation.
- Support role-restricted manual overrides/rollbacks rather than ad-hoc incident edits.

### 26.1. Step by Percentage or Absolute Increments?

Doubling 20 → 40 → 80 → 160 RPS can overshoot capacity dangerously near the ceiling. Stepping 20 → 30 → 40 RPS stabilizes safely yet recovers slower. Hybrid policies can **ramp faster at very low load and slower near quota**, or use bounded AIMD. Choose from load/latency/priority profiles—no single step curve fits all systems.

### 26.2. Do Blocked Calls Feed Upstream Health Metrics?

Calls rejected by rate limiters/bulkheads/breakers **never reached Inventory**, so never count them as Inventory HTTP 503s. Feeding local rejections into upstream failure rates locks circuits OPEN even after the server recovers. Meter **admission rejections**, **breaker rejections**, **transport/HTTP failures**, and **business outcomes** separately.

## 27. Fallbacks Must Preserve Business Truth

Recovery policies may serve degraded UX, yet fabricating data to "keep success rates up" is dangerous.

```java
// Domain result explicitly expressing three distinct states.
public sealed interface StockStatus
        permits StockStatus.Available,
                StockStatus.OutOfStock,
                StockStatus.Unavailable {

    record Available(int quantity) implements StockStatus {}
    record OutOfStock() implements StockStatus {}
    record Unavailable(String reason) implements StockStatus {}
}
```

When Inventory is `OPEN` or rate-limited:

- **Never** return `OutOfStock` simply because no response arrived.
- **Never** return `Available(999)` so OrderService proceeds with checkout.
- Return `Unavailable("recovery in progress")` or a structured error per contract.
- If using caches, serve only staleness-eligible entries clearly marked with `source`/`age`.
- Never mask `401/403` as fallback success; credential errors may require configuration fixes.

### 27.1. Fallbacks Must Not Bypass Limiters

A fallback calling another backup API still needs its own **quotas, deadlines, retry budgets, and bulkheads**. Calling the same Inventory directly (bypassing the breaker) defeats recovery. Blocking I/O or hitting congested distributed caches inside fallbacks can spark secondary cascading failures.

## 28. Write Transactions Require Idempotency and Reconciliation

Suppose `POST /v1/reservations` went out before Inventory failed. The server committed the reservation, yet the response dropped. Forty seconds later Inventory recovers while old retries sit waiting:

```mermaid
sequenceDiagram
    participant O as Order API
    participant G as HTTP gateway
    participant I as Inventory
    O->>G: POST reservation + Idempotency-Key
    G->>I: POST /v1/reservations
    I->>I: Commit reservation
    Note over G,I: Response lost
    G-->>O: Timeout / uncertain outcome
    Note over O: On recovery: NEVER mint a new key for blind retry
    O->>I: Query status by operation ID/key
    I-->>O: Created / absent / pending
```

A client timeout **never proves the server did not commit**. Design for:

1. Idempotency keys per **logical operation** when upstream enforces that contract.
2. Distinguishing `UNKNOWN/PENDING_RECONCILIATION` from `FAILED_NOT_COMMITTED`.
3. Status lookup APIs, events/webhooks, or outboxes for reconciliation.
4. Draining write recovery jobs by business obligation and durability, not mere FIFO.
5. Bounding retry/queue draining rates; never replay thousands of old POSTs simultaneously.
6. Never sending **synthetic write probes** to production endpoints for `HALF_OPEN` checks.

A circuit breaker tracks only **client-observed call health**. It never knows whether a business transaction actually committed.

## 29. Observability: Distinguishing True Recovery from Fallback-Only Green Dashboards

During recovery, Order API can keep returning HTTP 200 from caches/fallbacks while Inventory receives zero requests. Dashboards must expose **all three layers**:

1. **Demand:** logical operations from users/queues, deadlines, retry requests.
2. **Admission:** permits, rejections, queue waits, limiter/bulkhead/circuit states.
3. **Upstream execution:** actual HTTP requests to Inventory, statuses/bodies/errors, latency, saturation.

| Signal | Question to answer |
| --- | --- |
| Circuit state transitions | Is `CLOSED → OPEN → HALF_OPEN` flapping? |
| `HALF_OPEN` permitted/rejected calls | Are probes staying within quota? |
| Recovery stage/quota | Are we ramping at 20/40/70/100 RPS? |
| Rate limiter denied total | How many requests are blocked before transport? |
| Bulkhead available/rejected | Is concurrent execution saturated? |
| Queue depth and oldest age | Is stale/expired backlog accumulating? |
| Dropped-expired count | How many requests dropped due to exhausted deadlines? |
| HTTP 429/503/504 per upstream | Are upstream/gateways still overloaded? |
| Timeout/DNS/TLS/connect errors | Are network errors occurring before HTTP responses? |
| p95/p99 latency, body duration | Is latency degrading as throughput climbs? |
| Connection pool pending/leased | Are sockets congested or leaking? |
| Retry amplification ratio | How many attempts does each logical operation spawn? |
| Cache hit/stale/singleflight counts | Is coalescing actually curbing stampedes? |
| Fallback type/outcome | Are callers receiving degraded data? |

**Metric names in this table are logical concepts**, not promises every framework exports those exact strings. Micrometer/Observation, Resilience4j, Reactor Netty, API gateways, and Inventory metrics use differing conventions. Verify data sources, versions, and tags when building dashboards.

### 29.1. Safe Metric Labels

Use dependency names, route templates, operation classes, result types, and normalized phases. **Never put SKUs, user IDs, idempotency keys, request IDs, or raw URLs with sensitive queries in metric labels**; high cardinality overloads monitoring systems right during incidents.

### 29.2. Warning Against "CLOSED Yet Still Overloaded"

A `CLOSED` breaker is not enough to close an incident. Require **latency, error rates, saturation, backlogs, and fallback rates** to stabilize together over a sufficient window at target outbound throughput. Avoid alert storms when multiple pods flip states at slightly different times.

## 30. Testing the State Machine and `HALF_OPEN` Caps

Unit tests need no HTTP server to verify state-based permissions. Resilience4j 2.x + JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;

class RecoveryBreakerTest {

    @Test
    void healthyProbesCloseCircuit() {
        CircuitBreakerConfig config =
                CircuitBreakerConfig.custom()
                        .permittedNumberOfCallsInHalfOpenState(2)
                        .failureRateThreshold(50.0f)
                        .build();

        CircuitBreaker cb =
                CircuitBreaker.of("recovery-unit", config);
        cb.transitionToOpenState();
        cb.transitionToHalfOpenState(); // Controlled state in test.

        AtomicInteger calls = new AtomicInteger();
        Supplier<String> probe =
                CircuitBreaker.decorateSupplier(cb, () -> {
                    calls.incrementAndGet();
                    return "ok";
                });

        assertEquals("ok", probe.get());
        assertEquals("ok", probe.get());
        assertEquals(2, calls.get());
        assertEquals(CircuitBreaker.State.CLOSED,
                cb.getState());
    }
}
```

**This test verifies only the state machine**, not that 20 pods avoid traffic surges. Test limiters, bulkheads, and backend request counts separately. `transitionToHalfOpenState()` is for controlled tests only, never normal production bypasses.

### 30.1. Testing `HALF_OPEN` Quota While Probes Are In Flight

To verify a third probe rejects when only **two permits** exist:

1. Transition breaker to `HALF_OPEN` with `permittedNumberOfCallsInHalfOpenState = 2`.
2. Hold two probes running via `CountDownLatch` before returning.
3. Once both have started, invoke a third probe.
4. Assert `CallNotPermittedException` and verify supplier invocation count stays unchanged.
5. Release the latch so both probes succeed; verify `CLOSED`.

**Never use `Thread.sleep(...)` to guess two probes entered.** Latches/barriers keep CI deterministic regardless of CPU speed. Remember the third call rejects **while both slots remain occupied**, not after the first two probes already finished and closed the breaker.

## 31. Testing Ramp-Up, Rate Limiting, and Queue Draining

A controlled ramp test simulates **multiple request sources** and measures admission:

```text
Test fixture:
  20 caller/replica simulators
  1 fake Inventory tracking requestsReceived
  recovery stages: 5 -> 10 -> 20 total RPS
  concurrency caps: 2 -> 4 -> 8
  each logical request has a 2s deadline
  retries disabled or explicitly bounded in test

Step 1: PROBING
  Admit only configured HTTP probes, never drain backlog.

Step 2: RAMPING
  Submit 1,000 logical requests over a measured window.
  Assert:
    - Total RPS reaching backend stays within quota + burst allowance.
    - Concurrent active calls never exceed cap.
    - Expired tasks drop before hitting transport.

Step 3: overload
  Fake Inventory returns 503/slow responses briefly.
  Assert:
    - Rate/concurrency steps down per policy.
    - No unbounded immediate retry loops.

Step 4: recovery
  Return HTTP 200 + valid body, keeping p95 within threshold.
  Assert:
    - Rate steps up only after enough healthy windows.
    - Never jumps straight from PROBING to full rate.
```

**Important:** period-based limiters can permit **valid boundary bursts** across window edges; avoid asserting strict sliding-window bounds unless the implementation actually promises them. Define **measurement windows and burst allowances** upfront and assert against real semantics.

### 31.1. Testing Queue Deadlines

Using controlled clocks or test schedulers:

- Request A already past deadline on dequeue → backend counter stays flat.
- Request B still within budget → sent if permitted.
- Side-effecting Request C with uncertain outcome → routed to reconciliation rather than silently dropped like expired GETs.
- Caller cancels while waiting on quota → pending drops and zero HTTP requests emit post-cancel.

### 31.2. Testing Singleflight

Have 100 callers concurrently fetch `stock:SKU-42` via `StockSingleflight`:

- Underlying `fetcher` executes **once** while calls overlap.
- All 99 dependent futures receive the same valid result without 99 HTTP calls.
- Cancelling one waiter's dependent future leaves the shared fetch completing for remaining waiters.
- Once the shared fetch finishes, `inFlight` clears so later requests can refetch.
- On upstream failure/timeout, `inFlight` still cleans up rather than pinning entries forever.

Test across distinct SKUs and tenants to confirm security-scoped keys never leak data across callers.

## 32. Fault-Injection Matrix for the Recovery Phase

Testing recovery solely with "server returns 200 after 503" misses critical failure modes. Use real socket-backed HTTP test servers (MockWebServer, WireMock, or equivalents) and fault-controllable network environments.

| Scenario | Simulation | Must verify |
| --- | --- | --- |
| Breaker OPEN | Trigger threshold failures on same instance | New HTTP requests blocked; backend counter flat |
| HALF_OPEN probe cap | Hold two probes on latch | Excess probes reject; backlog stays held |
| Probe 200 with bad body | Malformed schema/wrong SKU | Never declared "fully recovered" on broken contract |
| Freshly restarted service | Fast 200s for 3 requests, then slow | Does not leap straight to full traffic |
| p95 latency climbs | Controlled random server delays | Controller halts/steps down ramp per window |
| HTTP 503 | Server returns `503` + `Retry-After` | Bounded retries; no synchronized storm |
| HTTP 429 | Simulated quota limit | Outbound RPS drops; retry hints respected |
| Gateway 504 | Proxy returns 504 | Distinguished from local read timeouts |
| DNS lookup failure | Fake resolver returns NXDOMAIN/timeout | Never faked as HTTP 500; no infinite retries |
| TCP connect drop | Network harness drops SYN | Connect timeout and resource cleanup |
| TLS handshake hang | Accepts TCP without completing TLS | Never disable TLS validation to pass tests |
| Pool exhaustion | Hold multiple HTTP/1.1 bodies open | Pending/acquire timeouts, accurate admission caps |
| HTTP/2 multiple streams | Multiplex over one TLS socket | Never assume one stream = one connection |
| Cache stampede | 100 callers on same key | Singleflight curbs fetch count |
| Multi-key cache misses | 100 distinct keys | Rate limiter still caps total upstream rate |
| 20 replicas probing together | Synchronized OPEN → HALF_OPEN | Cluster-level quota remains respected |
| In-phase retries | Backoff without vs. with jitter | Observe attempt spread over time |
| Queue with expired tasks | Preload 2,000 entries with 2s deadline | Zero expired GETs sent |
| Caller cancels during quota wait | Cancel subscription/future | Zero late HTTP attempts; pending cleaned up |
| POST commits then drops response | Server writes then resets socket | Outcome UNKNOWN, queried; zero duplicates |
| Single zone outage | Zone-partitioned router | Healthy zone not flooded beyond capacity |
| Controller metrics missing | Missing p95/error data for a window | Hold conservative safe quota, never assume HEALTHY |

**Never assert solely on Java caller exceptions.** Good tests inspect **how many requests the backend actually received**, connection pool state, post-retry attempt counts, and total latency after admission.

### 32.1. Why `MockRestServiceServer` Is Not Enough

Spring `MockRestServiceServer` excels at testing RestClient URIs, headers, bodies, HTTP statuses, and decoders. Yet it **never tests TCP/TLS, DNS, pool acquisition, or real network saturation**. For thundering-herd dynamics, use real servers/sockets or harnesses capable of measuring connection/request counts and overload behavior.

### 32.2. Layered Test Pipeline

A complete test suite combines:

1. **Unit:** ramp math, backlog expiry, `Retry-After` parsing, bounded backoff.
2. **Component:** breaker/limiter/bulkhead + adapters, states, and permissions.
3. **HTTP integration:** MockWebServer/WireMock, response codes, bodies, connection counts.
4. **Load/staging:** 20 pods recovering together, cluster quotas, real p95/p99.
5. **Chaos/fault injection:** network partitions, gateway retries, partial dependency recovery, pod rollouts.

Confidence in "controlled recovery" comes only when all layers verify together.

## 33. Operational Runbook When Services Return

An incident recovery runbook for Inventory coming back online might follow:

<escape>1.</escape> **Confirm root cause resolution.** Verify upstream health, DB/cache readiness, connections, and queues. Never trust a single 200 health endpoint alone.

<escape>2.</escape> **Keep protective caps active.** `HALF_OPEN` probes or low traffic caps, active rate limiters/bulkheads, and bounded connection pools.

<escape>3.</escape> **Sum load from all sources.** Count Order replicas, gateway retries, service meshes, cron jobs, batch workers, and other callers targeting Inventory.

<escape>4.</escape> **Purge expired work.** Cancel stale GET/UI work; keep obligated jobs in durable idempotent queues and reconcile uncertain POSTs.

<escape>5.</escape> **Restore minimal traffic.** Admit small bounded request streams with timeouts/overall deadlines, validating both status and body.

<escape>6.</escape> **Observe full windows.** Compare p95/p99, 429/503/504, timeouts, DB saturation, pool pending, and real backend RPS against SLOs.

<escape>7.</escape> **Ramp rate/concurrency gradually.** Advance only after consecutive clean windows; cut faster than you raise, honoring cooldowns.

<escape>8.</escape> **Re-enable secondary features last.** Prefetching, recommendations, and reporting/batch jobs return after critical transactions under isolated quotas.

<escape>9.</escape> **Verify no hidden degradation.** Inspect fallback counts, stale cache ages, and actual backend traffic—not just Order HTTP 200 rates.

<escape>10.</escape> **Close incident with evidence.** Record breaker closure times, ramp steps, attempt counts, p95/p99, backlog disposition, manual overrides, and reconciled transactions.

### 33.1. When to Roll Back a Ramp?

Cut quotas or revert to restricted mode when:

- Error/timeout rates climb across samples, especially `5xx` or TLS/connect faults.
- p95/p99 latency climbs with RPS showing zero headroom.
- Inventory DB connections, thread pools, queues, or memory saturate.
- Upstream keeps returning `429` at the current rate.
- Almost all traffic consists of retries rather than fresh user demand.
- **Data corruption/drift** appears: JSON contract mismatches or inconsistent writes.

Never keep quotas high just because "the breaker is CLOSED." The breaker may simply lack enough samples while latency and saturation already scream overload.

### 33.2. Never Disable Breakers/Limiters as a Quick Test

Turning off all limiters or forcing `CLOSED` "to see if the server is healthy" risks an immediate herd. Any manual override requires authorization, expiry bounds, audit trails, hard caps, and automatic reversion. When `FORCED_OPEN` protects an upstream, reopening runbooks must go through **probing and ramping**, never jumping straight to 100% load.

## 34. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Successful `HALF_OPEN` means unleash 100% traffic." | Probes prove only low-load viability; ramp up outside the breaker. |
| "`CLOSED` means the service handles any load." | `CLOSED` merely permits calls, guaranteeing zero capacity. |
| "A 10 RPS limiter per pod means 10 RPS cluster-wide." | N independent pods can emit roughly N × local limit. |
| "A 20-connection pool equals 20 RPS." | Pools bound sockets/reuse, not directly request rates. |
| "In HTTP/2, one request occupies one TCP connection." | Multiple streams multiplex over a single connection. |
| "Rate limits alone suffice; concurrency caps aren't needed." | Latency spikes still saturate in-flight capacity. |
| "Bulkheads alone suffice; rate limiters aren't needed." | Ultra-fast responses still blow RPS quotas. |
| "Adding threads helps upstream recover faster." | Adds load and connections a fragile backend cannot survive. |
| "Queued backlogs must always drain before new requests." | Expired tasks should cancel; durable jobs need dedicated policies. |
| "Every queued GET stays useful minutes later." | Check whether callers still wait, deadlines hold, and freshness suffices. |
| "Jitter automatically reduces total retry attempts." | Jitter spreads timing; max attempts/budgets still require explicit limits. |
| "Full jitter always sleeps at least base delay." | Full jitter can return 0; add an explicit floor if required. |
| "`Retry-After: 3` means 3 ms." | Delta-seconds are seconds; HTTP-date is also valid. |
| "Every `Retry-After` should be waited out then retried." | Check deadlines and attempt budgets; exit early when exceeded. |
| "Singleflight replaces caches across all pods." | This singleflight merges concurrent in-flight fetches inside one JVM only. |
| "One waiter cancelling should cancel the shared fetch." | Other waiters depend on it; isolate cancellation with independent deadlines. |
| "Stale cache works for every API." | Checkout prices, committed stock, permissions, and payments must never be faked. |
| "Upstream HTTP 429 proves upstream crashed." | Often reflects quota enforcement; apply throttling/retry policies. |
| "Breaker OPEN stops all traffic from gateways/meshes." | Other callers, replicas, and hops may keep sending traffic. |
| "200 from `/health` proves POSTs are ready." | POSTs touch DBs/transactions health endpoints may skip. |
| "POST timeout means nothing was written." | Server may have committed; use idempotency and reconciliation. |
| "Frontend 200s mean backend is fine." | Fallbacks/caches can hide outages; inspect actual upstream metrics. |
| "Zero backend requests means the breaker is OPEN." | Could be limiter, bulkhead, DNS, pool, or unsubscribed publisher; verify origin. |
| "Per-SKU metrics let us inspect every breaker." | Dynamic IDs explode metric and state cardinality. |

## 35. Production Readiness Checklist

1. **Dependency:** Known safe capacity, quotas, and failover/zone topology of upstream?
2. **Breaker:** `CLOSED/OPEN/HALF_OPEN` configured with proper sliding windows, min calls, and error classification?
3. **Probes:** `HALF_OPEN` capped, timed out, body-validated, and free of synthetic write POSTs?
4. **Ramp:** Operational/state controller ramping gradually rather than relying solely on `CLOSED`?
5. **Rate:** RPS caps accurate **cluster-wide** across N replicas, gateways, meshes, and other callers?
6. **Concurrency:** Bulkhead/in-flight caps aligned with p95 latency and thread/DB/pool capacity?
7. **Queues:** Depth/wait limits, deadline-based expiration drops, and clear prioritization?
8. **Timeouts:** DNS/connect/TLS/response timeouts and overall deadlines verified on transport?
9. **Retries:** Max attempts, exponential backoff + jitter, `Retry-After`, idempotency, and cross-hop coordination?
10. **Load shedding:** Explicit errors/statuses on exhaustion without faking upstream statuses?
11. **Caching:** TTL/stale rules, singleflight, tenant/permission-scoped keys, no pinned failed futures?
12. **Warm-up:** Jitter, connection reuse, readiness checks, no synthetic burst traffic?
13. **Security:** TLS verification intact, credentials never sent to untrusted failover hosts?
14. **Writes:** Idempotency keys, status lookups/reconciliation, duplicate prevention on lost responses?
15. **Observability:** Breaker state, quota stage, rate/concurrency, queues, HTTP attempts, fallbacks, caches, and p95/p99?
16. **Controller:** Minimum sample floors, hysteresis, cooldowns, bounds, safe defaults on missing metrics?
17. **Tests:** Ramp math, `HALF_OPEN` caps, network faults, multi-pod load, queue expiry, and backend request counts?
18. **Runbook:** Assigned owners, gated manual overrides, audit logs, and incident closure criteria?
19. **Resource cleanup:** Response bodies, buffers, connections, and workers freed on cancel/timeout/rejection?
20. **Business correctness:** Never equating `Unavailable` with `OutOfStock` or returning fake success receipts?

## 36. Self-Practice Case Study

**Prompt:** Inventory API enforces a 240 RPS cluster-wide cap. Order API runs 12 pods. During an outage, 800 GET requests pile up, each with a 3-second deadline. When the breaker enters `HALF_OPEN`, each pod permits 2 probes. Operations plans four recovery stages: 10%, 25%, 50%, and 100% capacity.

**Tasks:**

1. Compute the **cluster-wide** quota at each stage.
2. With even distribution, what is the average quota per pod? Why might local limits still fall short?
3. How many probes at most could hit upstream near-simultaneously if all 12 pods enter `HALF_OPEN` together?
4. Should all 800 GETs waiting 10 seconds be drained against a 3-second deadline?
5. At 50%, p95 climbs and 429s appear—raise or cut quota?
6. If a reservation POST committed prior to timeout, should you generate a fresh idempotency key to retry?

**Suggested answers:**

| Stage | Quota % | Cluster-wide quota | Even per-pod average |
| --- | ---: | ---: | ---: |
| RAMP 1 | 10% | 24 RPS | 2 RPS |
| RAMP 2 | 25% | 60 RPS | 5 RPS |
| RAMP 3 | 50% | 120 RPS | 10 RPS |
| NORMAL | 100% | 240 RPS | 20 RPS |

With 12 pods at 2 probes/pod, up to **24 near-simultaneous probes** can hit upstream; coordinate probes/quotas if a freshly restarted service cannot absorb that burst. Those 800 GETs waiting 10 seconds **already blew their 3-second deadlines**, so discard them instead of emitting expired traffic unless consumers still expect them. When `429` or rising p95 appears, **hold/cut quota**, investigate saturation, and obey retry hints. Uncertain POSTs require **status lookup/reconciliation reusing the original operation's idempotency key**, never minting a new key for blind retries.

## 37. Summary

**Controlled recovery does not end when a circuit breaker moves from `HALF_OPEN` to `CLOSED`.** Probes prove only that upstream handles small, controlled traffic; they **never prove** it can immediately survive normal traffic plus outage backlogs.

To avoid **thundering herds**, combine:

- **Circuit breakers** to detect degradation and probe with limited permissions.
- **Rate limiters and bulkheads** to keep aggregate RPS/concurrency below safe capacity.
- **Staged ramp-up** driven by latency, errors, saturation, and sufficient observation windows.
- **Exponential backoff with jitter**, `Retry-After` parsing, and operation-wide retry budgets.
- **Deadline-aware admission and queue draining**, dropping expired requests before transport.
- **Freshness-bounded caching and request coalescing** to curb cache stampedes safely.
- **Multi-replica quota coordination** accounting for gateways, meshes, jobs, and sibling callers.
- **Idempotency/reconciliation** for uncertain write transactions.
- **Observability and fault-injection tests** proving backends receive exact expected HTTP attempt counts.

Within **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, a reliable HTTP client knows both **when to stop calling** and **when, how much, and under what budget to resume calling**. Measured, bounded step-by-step recovery keeps services stable rather than turning the moment of recovery into the start of the next outage.

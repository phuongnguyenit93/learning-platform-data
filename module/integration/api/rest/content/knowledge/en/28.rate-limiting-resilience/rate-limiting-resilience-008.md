# Circuit breakers, bulkheads, and preventing cascading failures in REST APIs

## 1. The problem: one slow service brings down the whole system

Suppose `Order API` checks `Inventory API` before confirming an order. Normally Inventory responds in 80 ms. When Inventory's database overloads, calls begin taking 10–20 seconds; Order API keeps accepting requests, opening connections, holding threads, and retrying. Soon **Order API also runs out of threads, connection pools, or queues**, even though its own database is healthy. Endpoints that do not even touch Inventory suffer as well.

```mermaid
flowchart LR
    A[Client] --> O[Order API]
    O --> I[Inventory API]
    O --> P[Payment API]
    I --> D[(Slow Inventory DB)]
    D -. timeout / 5xx .-> I
    I -. errors and latency .-> O
    O -. holds threads, retries, queues .-> A
    O -. starves shared resources .-> P
```

A *cascading failure* occurs when one unavailable component exhausts the resources of otherwise healthy components. Two key techniques:

- **Circuit breaker**: stops sending new requests to a dependency showing severe failure signs, probing recovery in a controlled way.
- **Bulkhead**: isolates and limits **concurrent calls** or resource pools allocated to one dependency so it cannot consume the entire application's capacity.

They must pair with **timeouts/deadlines**, **budgeted retries**, **backpressure**, proper HTTP contracts, and semantically sound fallbacks. A circuit breaker does **not** replace connection pools; a bulkhead does **not** fix a broken upstream; neither invents valid data when a dependency is down.

This lesson belongs to the **Rate limiting and resilience** chapter of **INTEGRATION_API_REST**: designing APIs around resources/URIs, methods, HTTP status codes, and clear data contracts; practicing pagination, caching, idempotency, OpenAPI, authentication/authorization, error handling, and Java/Spring testing.

**Goals:** explain both patterns and how to avoid retry storms; choose per-dependency policies; implement Java/Spring with Resilience4j; design semantically accurate `503`, `429`, `Retry-After`, and fallbacks; and test open circuits, full bulkheads, timeouts, security, and recovery.

## 2. Failure chains and resource budgets

### 2.1. Why a single timeout is not enough?

Suppose every request has a 15-second read timeout. Throughout those 15 seconds, **each blocking call still ties up a servlet/worker thread**; if concurrency outpaces pool capacity, queues build up. Adding retries at the gateway, Order API, and HTTP client multiplies requests slamming Inventory right when it is weakest.

```text
Client  -> Gateway -> Order API -> Inventory
           retry       retry         errors/latency

One inbound request can trigger multiple attempts at each layer.
```

An HTTP timeout **does not prove** upstream failed to execute a side effect. For `POST` inventory reservations or payment captures, retries are safe only with an explicit idempotency contract and key-scoped outcome storage. Never try to fix overload by infinitely raising thread pools, max connections, or retry counts.

### 2.2. Setting policies per call path

| Control | Question answered | Does not solve |
| --- | --- | --- |
| **Deadline/timeout** | How long may one request wait at most? | Whether upstream actually stopped after timeout |
| **Circuit breaker** | Is the dependency healthy enough to send more calls? | Bounding concurrency of a slow-but-healthy dependency |
| **Bulkhead** | How many concurrent calls may enter this work? | Upstream error rates or overload |
| **Rate limit** | How many requests may a user/tenant/client send per window? | Isolating one downstream inside the service |
| **Retry budget** | When and at most how many times to retry? | Exactly-once execution of side effects |
| **Fallback** | Is there a *business-valid* substitute result? | Creating correctness without a trusted source |

For synchronous `Order → Inventory` calls, measure arrival rate, p95/p99 upstream latency, connection/thread counts, DB limits, and API SLOs. Average active requests approximate **Little's Law**: `inFlight ≈ requestRate × serviceTime`. If wait time rises severalfold, in-flight count rises proportionally unless bounded.

### 2.3. Resilience design must preserve REST contracts

`GET /api/inventory/sku-7` is a read. When upstream is unavailable, callers can receive `503 Service Unavailable` or contract-permitted cached data. For `POST /api/reservations`, returning `200` with a guessed stock count **cannot** substitute for a real reservation. If a command was durably accepted for deferred processing, `202 Accepted` + `Location` to an operation resource is a separate pattern; never return `202` merely because a circuit breaker is open.

## 3. Circuit breaker: a state machine blocking repeated failures

A circuit breaker observes completed calls passing through it and decides whether subsequent calls may proceed:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Enough samples and error/slow threshold tripped
    OPEN --> HALF_OPEN: Wait duration elapsed / probe allowed
    HALF_OPEN --> CLOSED: Probes meet success criteria
    HALF_OPEN --> OPEN: Probes fail
```

| State | Behavior | Meaning |
| --- | --- | --- |
| **CLOSED** | Lets calls through; records successes, errors, latency | Monitoring dependency health |
| **OPEN** | Fails fast; does **not** call upstream | Gives dependency time to recover; protects caller |
| **HALF_OPEN** | Allows only a small number of probe calls through | Determines whether to close again or stay open |

A breaker does not measure “all errors since the beginning of time.” It typically uses a count-based or time-based **sliding window**, combining `minimumNumberOfCalls`, a **failure rate** threshold, and optionally a **slow-call rate** threshold. Until enough samples accumulate, a few initial errors need not trip the breaker, avoiding overreaction to isolated anomalies.

Illustrative learning configuration: 40-call window, minimum 20 samples, 50% failure rate, 15-second wait in OPEN, 5 HALF_OPEN probes. These numbers are **not universal rules**: low-traffic dependencies may suit time-based windows better, while sensitive write APIs require inspecting error types and side effects.

### 3.1. Which errors should trip the breaker?

Do not count every HTTP `4xx` as “Inventory is broken.” For instance:

- `404 Not Found` for a nonexistent SKU and `400 Bad Request` for bad input are **business/client outcomes**, not dependency health failures.
- `401`/`403` may indicate integration credential/config issues; trigger urgent alerts, since waiting for breaker recovery **will not fix** broken tokens or scopes.
- Timeouts, connection resets, and many `5xx` responses signal an unhealthy dependency or network path.
- `429 Too Many Requests` can signal exhausted quota; breaker policy may treat it as overload to ease pressure, though per-tenant quotas must be distinguished from service-wide limits.
- `CallNotPermittedException` itself represents **a call blocked while OPEN**, not a new upstream error to add to failure statistics.

Classify errors by API contract rather than a naive status regex. Resilience4j's `ignoreException` means **neither success nor failure is recorded** in breaker metrics; you still must map an appropriate HTTP status for the caller.

### 3.2. Keep breaker scope reasonable

Typically maintain one circuit breaker **per upstream or operation group sharing a failure domain**, such as separating `inventory-read` from `payment-charge`. Sharing one breaker across all partners lets an Inventory outage halt Payments even when Payments is healthy. Spawning a breaker per request/user/ID fragments sample windows and grows breaker/metric counts without bound.

In-process breakers track **per-instance** state; replicas may open and close at slightly different times. That is not inherently a bug. When global traffic shedding is needed, enforce it at the gateway/load balancer or via an intentional coordinated policy rather than synchronizing every call's breaker state across the network.

## 4. Bulkhead: stopping one dependency from hogging all resources

The name comes from watertight ship compartments: one flooded compartment does not sink the whole ship. In APIs, a bulkhead partitions capacity so calls to an unhealthy dependency cannot exhaust threads, connections, or memory across the application.

### 4.1. Semaphore bulkhead

A **semaphore bulkhead** caps concurrently executing calls:

```text
Incoming 50 requests
       |
       v
  Inventory bulkhead: maxConcurrentCalls = 12
       |             \ 
       |              \--> excess calls: reject / bounded wait
       v
  <= 12 concurrent HTTP calls to Inventory
```

It creates no extra worker threads: with a blocking REST client, up to 12 calls still occupy caller threads while running. When slots fill, **fail fast** (`maxWaitDuration=0`) or wait boundedly. Long waits inflate tail latency; “queuing” does not magically prevent dropped requests.

### 4.2. Thread-pool bulkhead

A **thread-pool bulkhead** offloads blocking calls onto an isolated executor with bounded threads and queue, protecting other thread pools. The trade-off is context switching, queue latency, and memory overhead; it **does not turn blocking JDBC or HTTP into non-blocking I/O**. In Spring MVC, you still must understand request threads, async servlet/`CompletableFuture` behavior, and external task cancellation.

| Decision | Semaphore bulkhead | Thread-pool bulkhead |
| --- | --- | --- |
| Caps | Concurrent calls | Worker threads + queue |
| Execution | Usually on caller thread | On dedicated pool |
| Fits | Non-blocking clients or blocking calls with managed executors | Isolating blocking libraries from unrelated workloads |
| Risk | Callers block and exhaust servlet threads | Queue bloat, context propagation, thread overhead |

**Do not put all dependencies in a single bulkhead.** Separate `inventory`, `payments`, and `notification`, while preserving global guards for CPU/DB/sockets. If Payments is more critical than Notifications, allocate capacity and priority accordingly; one integration bulkhead will not stop unrelated failure cascades.

## 5. Coordinating timeouts, circuit breakers, bulkheads, and retries

### 5.1. Each control observes a different event

A synchronous call might proceed in this order:

```text
GET /api/orders/{id}
  |
  +-- Check authentication / tenant / resource permission
  |
  +-- Enough deadline left? ---- no --> return contractual error
  |
  +-- Bulkhead: slot free? ----- no --> fail fast (no upstream call)
        |
        +-- Circuit breaker: OPEN? -- yes --> fail fast (no upstream call)
              |
              +-- HTTP client with connect/read timeouts
                    |
                    +-- Inventory REST API
```

**Order matters.** If the circuit breaker wraps outside the bulkhead, `BulkheadFullException` could be counted as a dependency failure unless ignored; that is a **local capacity rejection**, not an Inventory failure. The Java example below deliberately wraps `Bulkhead` outside `CircuitBreaker`, so bulkhead rejections never enter breaker statistics. With annotations/AOP, aspect ordering can differ and must be verified against library version/configuration.

HTTP client timeouts must sit **inside** the call observed by the breaker. If only an outer gateway times out after the worker sent the request, the breaker may miss failures within the desired window. Resilience4j's `slowCallDurationThreshold` **records slow calls only after completion**; it does not abort stuck sockets on its own.

### 5.2. Never stack unbounded retries across layers

If a client retries twice and an intermediate service also retries, downstream receives multiplied calls for one user intent. Designate **one layer as retry owner**, enforce attempt caps and total deadlines, use exponential backoff + jitter, and track attempts instead of hiding retries inside libraries.

Retries should satisfy:

1. Retry only **transient, contract-approved** failures such as connection errors, `502/503/504`, or `429` per policy; never retry `400`, `401`, `403`, `409`, or `412` as network glitches.
2. Enforce timeouts and a shared budget; if little deadline remains, return instead of starting another attempt.
3. When the breaker is OPEN, **never loop retrying `CallNotPermittedException`**. Retrying there just burns local CPU and floods logs.
4. For side-effecting POSTs, preserve **the same idempotency key and payload** if contract allows replay; without guarantees, query operation/status instead of issuing a new command.
5. Respect `Retry-After` when meaningful, yet cap unreasonable values against your budget; servers must also guard against concurrent client retry storms.

**Timeout does not mean rollback.** If Order API times out calling `POST /reservations`, Inventory may already have committed. Circuit breakers protect availability, **not** exactly-once semantics. Transactional outboxes, idempotency records, and reconciliation address those separately.

## 6. Choosing semantically sound HTTP statuses and fallbacks

Circuit breakers and bulkheads are **internal controls**; responses must still accurately convey the outcome observed by the client.

| Situation | Suggested outcome | Note |
| --- | --- | --- |
| Caller exceeded its own request quota | `429 Too Many Requests` | `Retry-After` or rate-limit fields if policy uses them |
| Dependency unavailable / breaker OPEN | `503 Service Unavailable` | May include `Retry-After`; never expose internal hostnames |
| Dependency bulkhead full | `503 Service Unavailable` | **Capacity protection**; do not mislabel as user quota |
| Gateway actually timed out waiting on upstream | `504 Gateway Timeout` | Only when acting as gateway/proxy with matching semantics |
| Inventory reports SKU nonexistent | `404 Not Found` per public API | Do not count 404 as a failure-rate signal by default |
| Reservation conflict, stale ETag | `409 Conflict` / `412 Precondition Failed` | Do not retry like timeout; handle domain conflict |
| Operation durably accepted, still running | `202 Accepted` + `Location` | Never return 202 simply because breaker is OPEN |

Example when Inventory is unavailable and **no safe fallback exists**:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 2

{
  "type": "https://api.example.test/problems/dependency-unavailable",
  "title": "Temporarily unavailable",
  "status": 503,
  "code": "DEPENDENCY_UNAVAILABLE"
}
```

`Retry-After: 2` is only a **hint of when to retry**, not a guarantee the breaker will be CLOSED in two seconds. Never let clients retry infinitely based on a header. For responses tied to tenants or sensitive data, consider `Cache-Control: private, no-store` and safeguard related headers.

### 6.1. When is fallback permitted?

Fallback can make sense for **reference GET data**: returning cached stock **with TTL and timestamp** if clients tolerate staleness, the API contract documents potential staleness, and cache keys isolate tenants/permissions. It is **not** valid for confirming hard inventory holds, payment decisions, or permission checks.

Never write a fallback like:

```java
catch (Exception ignored) {
    return new InventoryView(sku, 9999); // Wrong: fabricates fake stock.
}
```

For `POST` charges, reservations, or order approvals, rather than faking success when upstream state is unknown, return an error or **create a durable operation resource** if supported. If returning partial data, the contract must define **partial/degraded** payloads explicitly; `206 Partial Content` is not a general status for “business returned half a JSON object” (206 is for HTTP range requests).

### 6.2. OpenAPI must also document overload conditions

```yaml
paths:
  /api/inventory/{sku}:
    get:
      parameters:
        - in: path
          name: sku
          required: true
          schema: { type: string }
      responses:
        '200':
          description: Inventory snapshot
        '404':
          description: SKU not found
        '429':
          description: Caller exceeded quota
        '503':
          description: Dependency temporarily unavailable
          headers:
            Retry-After:
              description: Seconds or HTTP-date hint, when available
              schema: { type: string }
```

This is an **illustrative OpenAPI fragment**; combine it with `openapi`, `info`, `components`, response content schemas, and real security schemes. Never expose `CircuitBreaker` as an HTTP status: clients depend on observable outcomes and contracts, not internal library names.

## 7. Java/Spring implementation with Resilience4j

Example uses **Java 17, Spring Boot 3.2+ / Spring Framework 6.1+, Spring MVC**, and **Resilience4j 2.x**. It calls Inventory via `RestClient`, with `CircuitBreaker` and `Bulkhead` registered as **per-dependency singleton beans**. Decorators are composed explicitly to make order unmistakable without AOP annotations.

Required dependencies include Spring Web MVC, Spring validation/test, `resilience4j-circuitbreaker`, and `resilience4j-bulkhead`; to use `@CircuitBreaker`/`@Bulkhead` annotations, add `resilience4j-spring-boot3`, Spring AOP, and corresponding configuration. Never mix explicit decorators and stacked annotations on the same call, which double-counts protections.

### 7.1. Configuring RestClient, breaker, and semaphore bulkhead

```java
package example.inventory;

import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;

@Configuration
class InventoryResilienceConfiguration {

    @Bean("inventoryRestClient")
    RestClient inventoryRestClient(RestClient.Builder builder,
            @Value("${clients.inventory.base-url}") String baseUrl) {
        HttpClient transport = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(700))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
        JdkClientHttpRequestFactory factory =
            new JdkClientHttpRequestFactory(transport);
        factory.setReadTimeout(Duration.ofMillis(1500));
        return builder.baseUrl(baseUrl)
            .requestFactory(factory).build();
    }

    @Bean("inventoryCircuitBreaker")
    CircuitBreaker inventoryCircuitBreaker() {
        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
            .slidingWindowType(CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
            .slidingWindowSize(40)
            .minimumNumberOfCalls(20)
            .failureRateThreshold(50f)
            .slowCallRateThreshold(80f)
            .slowCallDurationThreshold(Duration.ofSeconds(1))
            .waitDurationInOpenState(Duration.ofSeconds(15))
            .permittedNumberOfCallsInHalfOpenState(5)
            // Business 4xx does not open the breaker; 429 may signal overload.
            .ignoreException(t -> t instanceof RestClientResponseException ex
                && ex.getStatusCode().is4xxClientError()
                && ex.getStatusCode().value() != 429)
            .build();
        return CircuitBreaker.of("inventory-read", config);
    }

    @Bean("inventoryBulkhead")
    Bulkhead inventoryBulkhead() {
        return Bulkhead.of("inventory-read", BulkheadConfig.custom()
            .maxConcurrentCalls(12)
            .maxWaitDuration(Duration.ZERO)
            .build());
    }
}
```

Values like **700 ms, 1.5 s, 40 samples, 12 concurrent** only illustrate wiring; choose production values from latency measurements, traffic, upstream capacity, API budgets, and load tests. Request factory read timeout is not necessarily the **overall deadline** across all bytes and retries; enforce an end-to-end deadline for multi-step workflows.

`ignoreException` must be reviewed against **your exact contract**: e.g., `404` for missing SKU should not open the breaker, whereas Inventory `429` signals overload in this sample. A `401` from expired credentials does not mean “Inventory is dead,” yet still requires alerts and integration fixes rather than silent suppression. Exception types vary across HTTP client/factory versions; verify classification against a mock server.

### 7.2. Guarding an outbound call without recreating the breaker each time

```java
package example.inventory;

import java.util.function.Supplier;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.server.ResponseStatusException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.bulkhead.Bulkhead;

record InventoryView(String sku, int available) {}

@Service
class InventoryHttpGateway {
    private final RestClient client;

    InventoryHttpGateway(@Qualifier("inventoryRestClient") RestClient client) {
        this.client = client;
    }

    InventoryView fetch(String sku) {
        InventoryView view = client.get()
            .uri("/api/inventory/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve().body(InventoryView.class);
        if (view == null) throw new IllegalStateException(
            "Inventory response missing");
        return view;
    }
}

class InventoryDependencyException extends RuntimeException {
    InventoryDependencyException(Throwable cause) {
        super("Inventory dependency unavailable", cause);
    }
}

@Service
class ProtectedInventoryGateway {
    private final InventoryHttpGateway downstream;
    private final CircuitBreaker breaker;
    private final Bulkhead bulkhead;

    ProtectedInventoryGateway(InventoryHttpGateway downstream,
            @Qualifier("inventoryCircuitBreaker") CircuitBreaker breaker,
            @Qualifier("inventoryBulkhead") Bulkhead bulkhead) {
        this.downstream = downstream;
        this.breaker = breaker;
        this.bulkhead = bulkhead;
    }

    InventoryView get(String sku) {
        Supplier<InventoryView> call = () -> downstream.fetch(sku);
        Supplier<InventoryView> measured =
            CircuitBreaker.decorateSupplier(breaker, call);
        // Bulkhead runs before breaker: local rejects do not count as upstream failures.
        Supplier<InventoryView> guarded =
            Bulkhead.decorateSupplier(bulkhead, measured);
        try {
            return guarded.get();
        } catch (RestClientResponseException error) {
            if (error.getStatusCode().value() == 404) {
                throw new ResponseStatusException(HttpStatus.NOT_FOUND);
            }
            // Other upstream 4xx must not blindly become caller 401/403.
            throw new InventoryDependencyException(error);
        } catch (ResourceAccessException error) {
            throw new InventoryDependencyException(error);
        }
    }
}
```

**Why check `404` after the decorator?** The breaker saw the HTTP client exception and ignored 4xx per `ignoreException`; the application then translates missing SKU into public `404`. Never pass upstream `401/403` through as public `401/403` when it stems from **service-to-service credentials**: the caller may be legitimately authenticated while the service has an integration fault. Log safely, alert, and return a general dependency error.

`BulkheadFullException` and `CallNotPermittedException` are **left uncaught** here so they reach the HTTP error handler. Each call wraps a fresh `Supplier` around shared singleton breaker/bulkhead beans; **never call `CircuitBreaker.of(...)` inside `get`**, which loses history and stops the circuit from opening.

### 7.3. Translating internal failures into stable HTTP responses

```java
package example.inventory;

import io.github.resilience4j.bulkhead.BulkheadFullException;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class InventoryErrorAdvice {
    @ExceptionHandler({
        CallNotPermittedException.class,
        BulkheadFullException.class,
        InventoryDependencyException.class
    })
    ResponseEntity<ProblemDetail> dependencyUnavailable(Exception error) {
        ProblemDetail body =
            ProblemDetail.forStatus(HttpStatus.SERVICE_UNAVAILABLE);
        body.setTitle("Temporarily unavailable");
        body.setProperty("code", "DEPENDENCY_UNAVAILABLE");
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .header("Retry-After", "2")
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
```

As an API facade, a controller calls `ProtectedInventoryGateway.get(sku)` and returns `200`/`404`/`503` per contract. Never embed raw stack traces, internal hosts, secrets, or downstream tokens in `ProblemDetail`; dedicated telemetry can record PII-scrubbed root causes. `Retry-After` is a bounded hint and must not disclose exact internal breaker timings if policy forbids it.

**Security:** the controller still must authenticate and authorize callers before invoking the gateway. `InventoryHttpGateway` must use **properly scoped/audienced machine credentials or mTLS** per Inventory's policy; never blindly forward end-user access tokens to third-party hosts. Isolate circuits/pools by trust boundary and never use a shared multi-tenant fallback cache for sensitive data.

## 8. When using WebFlux or ThreadPoolBulkhead

WebFlux can integrate Resilience4j via the Reactor module (`resilience4j-reactor`). Guard reactive pipelines **at subscription time**, not just at `Mono` construction:

```java
import java.time.Duration;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import reactor.core.publisher.Mono;

Mono<InventoryView> getStock(String sku) {
    return webClient.get().uri("/api/inventory/{sku}", sku)
        .retrieve().bodyToMono(InventoryView.class)
        .timeout(Duration.ofSeconds(2))
        .transformDeferred(CircuitBreakerOperator.of(breaker))
        .transformDeferred(BulkheadOperator.of(bulkhead));
}
```

This is an **illustrative method** inside a service with injected `webClient`, `breaker`, and `bulkhead`. `BulkheadOperator` on the outside acquires a slot before the breaker; timeout sits inside the breaker so timeouts are recorded. **Never** call `.block()` on an event-loop thread to use a semaphore bulkhead, and never let an infinite `Flux` hold a slot forever when streaming needs per-stream monitoring. For streaming/SSE, design dedicated subscriber quotas and cleanup-on-cancel.

For blocking JDBC/HTTP libraries, `ThreadPoolBulkhead` isolates worker threads without eliminating blocking I/O. `TimeLimiter` wrapping `CompletableFuture` can time out the caller **without guaranteeing underlying work stopped**; backends still need connection timeouts, read timeouts, cancellation/transaction deadlines, and clean shutdowns. Never create a new pool per HTTP request.

## 9. Observability, security, and rollout controls

### 9.1. Metrics separating recovery from masked incidents

Monitor metrics scoped by **bounded-cardinality dependency/operation**:

| Observation | Actionable insight |
| --- | --- |
| `CLOSED → OPEN → HALF_OPEN` transitions | Investigate dependency health, recovery times, and flapping |
| `successful`/`failed`/`ignored`/`not permitted` calls | Separate upstream faults from policy errors and open circuits |
| Failure rate, slow-call rate, downstream latency | Tune window/thresholds, timeouts, and SLOs |
| Bulkhead available permits, rejected calls, wait duration | Evaluate concurrency, queuing, and prioritization needs |
| Connection pool active/idle/pending, thread counts | Catch queue and pool exhaustion |
| HTTP `429/503`, retry attempts, retry budget spent | Spot retry storms or miscalibrated throttling |
| Fallback served + data age/TTL | Prevent stale fallbacks from passing as live results |

Alert when breakers stay OPEN too long, oscillate rapidly, rejections spike, or dependency latency exceeds budgets; **do not alert solely on aggregate 5xx**, because an OPEN circuit reduces upstream errors at the expense of API availability. Dashboards should show accepted, shed, and fallback-served traffic alongside business impact.

Never place `userId`, raw `orderId`, full URLs, bearer tokens, or idempotency keys in metric labels; use dependency name, route template, status family, and bounded tenant tiers per policy. Security logs may capture protected event/trace IDs—never payment payloads or private credentials.

### 9.2. Separating load failures from caller abuse

**Rate limiting** bounds request frequency by identity/tenant/API key, whereas **bulkheads** cap concurrent work per dependency and **circuit breakers** react to dependency health. A single user flooding an endpoint can exhaust semaphore permits for everyone else while the breaker stays CLOSED. Enforce ingress rate limits, per-tenant quotas, auth/authz before expensive work, and fairness policies aligned to sensitivity.

For example, requests lacking `orders:read` must fail with `403` before calling Inventory. Never “fall back to cached data” to bypass object-level authorization when a policy service is unreachable. If permissions were revoked while stale responses remain cached, cache keys/TTLs/invalidation must continue respecting tenant and access rules.

### 9.3. Testing and rolling out threshold changes

Breaker and bulkhead thresholds are **tunable operational policies**, not set-and-forget constants. Observe live traffic, inject degradation (slow responses, timeouts, connection resets, 5xx, 429), measure tail latency, and roll out via canaries. At low traffic, a large `minimumNumberOfCalls` prevents opening in time; if overly sensitive, transient blips cause OPEN/CLOSED flapping.

Across multiple replicas, **each replica keeps independent breaker state**: dashboards can show instance A OPEN while B is CLOSED. Do not introduce global locks on every call just to unify state; decide whether coordinated ingress shedding is warranted based on the failure domain.

## 10. Testing circuit breaker and bulkhead behavior

### 10.1. An OPEN circuit must send no more HTTP requests

This is a **Java 17, JUnit 5, Spring Test, Resilience4j** integration-style test. `MockRestServiceServer` counts real requests emitted by `RestClient`; instantiate isolated breaker/bulkhead instances per test so state does not leak across tests. Uses `InventoryHttpGateway` and `ProtectedInventoryGateway` from Section 7.

```java
package example.inventory;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.test.web.client.ExpectedCount;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import io.github.resilience4j.circuitbreaker.*;
import io.github.resilience4j.bulkhead.*;

class InventoryResilienceTest {
    @Test
    void opensAfterFailuresAndSkipsThirdHttpCall() {
        RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://inventory.example.test");
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

        server.expect(ExpectedCount.times(2),
                requestTo("https://inventory.example.test/api/inventory/sku-7"))
            .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));

        CircuitBreaker breaker = CircuitBreaker.of("inventory-test",
            CircuitBreakerConfig.custom()
                .slidingWindowSize(2)
                .minimumNumberOfCalls(2)
                .failureRateThreshold(50f)
                .waitDurationInOpenState(Duration.ofMinutes(1))
                .build());
        Bulkhead bulkhead = Bulkhead.of("inventory-test",
            BulkheadConfig.custom().maxConcurrentCalls(2)
                .maxWaitDuration(Duration.ZERO).build());
        ProtectedInventoryGateway gateway = new ProtectedInventoryGateway(
            new InventoryHttpGateway(builder.build()), breaker, bulkhead);

        assertThrows(InventoryDependencyException.class,
            () -> gateway.get("sku-7"));
        assertThrows(InventoryDependencyException.class,
            () -> gateway.get("sku-7"));
        assertEquals(CircuitBreaker.State.OPEN, breaker.getState());
        assertThrows(CallNotPermittedException.class,
            () -> gateway.get("sku-7"));
        server.verify(); // Two HTTP calls, no third request.
    }
}
```

**Important caveat:** `MockRestServiceServer` verifies requests handed to Spring's request adapter; it does not test real TCP/TLS. This test also does not prove HALF_OPEN recovery: add a separate test with a **controlled clock or state transition**, feed enough successful HALF_OPEN probes, and assert return to CLOSED. Never use `Thread.sleep(15000)` in CI waiting for breaker timers.

### 10.2. Full semaphore bulkhead must reject without sending a second call

Unit test using `CountDownLatch` to hold the first call in its slot deterministically, avoiding sleeps and races:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.*;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;
import io.github.resilience4j.bulkhead.*;

class SemaphoreBulkheadTest {
    @Test
    void rejectsWhenOnePermitIsAlreadyInUse() throws Exception {
        Bulkhead bulkhead = Bulkhead.of("test",
            BulkheadConfig.custom().maxConcurrentCalls(1)
                .maxWaitDuration(Duration.ZERO).build());
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        Supplier<String> protectedCall = Bulkhead.decorateSupplier(
            bulkhead, () -> {
                entered.countDown();
                try {
                    if (!release.await(3, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Test deadline");
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(ex);
                }
                return "OK";
            });

        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            Future<String> first = worker.submit(protectedCall::get);
            assertTrue(entered.await(2, TimeUnit.SECONDS));
            assertThrows(BulkheadFullException.class, protectedCall::get);
            release.countDown();
            assertEquals("OK", first.get(2, TimeUnit.SECONDS));
        } finally {
            release.countDown();
            worker.shutdownNow();
        }
    }
}
```

This verifies semaphore bulkhead **permit count**, not a REST server. Combine with HTTP mock-server tests proving bulkhead-rejected calls never hit upstream. In production, verify executors and connection pools stay bounded without queuing thousands of threads waiting for permits.

### 10.3. Full-system test matrix

| Scenario | Must prove |
| --- | --- |
| Business 404/400 from Inventory | Does not open breaker on client errors; HTTP mapped accurately |
| Sustained 5xx/connect timeouts | Breaker opens per threshold/window; subsequent calls fail fast |
| OPEN → HALF_OPEN with limited probes | No sudden flood; successes recover, failures reopen |
| Bulkhead reaches `maxConcurrentCalls` | Excess calls rejected; outbound count stops growing |
| Gateway/client both have retries | Retry budget does not multiply; OPEN calls are not retried continuously |
| Reservation POST times out after server commit | Preserves idempotency key; never creates two reservations |
| Fallback cache with Tenant A's data | Tenant B never sees A's data; TTL/freshness clear |
| Token expires during dependency outage | Auth is not bypassed; bearer tokens are not logged |
| Rolling deploy / instance restart | Fresh breaker states initialize cleanly; alerts behave properly |
| Dependency recovers / health probes | Traffic ramps smoothly without an instant surge |

**Do not assert `status().isServiceUnavailable()` alone:** prove upstream **receives zero extra requests** while OPEN, no side effects duplicate after timeouts, and independent endpoints keep serving under load. Test HTTP over loopback/WireMock or integration environments with network fault injection to exercise real socket timeouts, which `MockRestServiceServer` alone cannot simulate.

## 11. Anti-patterns and alternative decisions

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Creating `CircuitBreaker` per request | Always fresh state; window never fills | Singleton registry/bean per failure domain |
| Sharing one breaker for Inventory and Payments | One broken upstream blocks healthy ones | Separate breakers/bulkheads by dependency and criticality |
| Counting 400/404 as dependency failures | Opens even while API works properly | Classify exceptions per contract |
| Bulkhead without timeout or unbounded queue | Requests pile in queues instead of failing fast | Bounded permits/queues and overall deadline |
| Breaker OPEN yet retries catch everything | Wasted local work and retry storms | Never retry `CallNotPermittedException` |
| Breaker configured without read timeout | Slow calls tie up permits/threads indefinitely | Enforce real timeouts/deadlines on HTTP client |
| Fallback returning `available=9999` or `success=true` | Fabricates false business data | Only use sourced, TTL-bounded, contractual fallbacks |
| Using `429` for all dependency errors | Blames caller unfairly | `503` for service unavailable; `429` for caller quota |
| Disabling auth when upstream fails | Data leaks or privilege escalation during incidents | Enforce auth/permissions before fallback/cache |
| Checking only HTTP status in tests | Misses upstream flooding or duplicate side effects | Count outbound calls, DB state, and metrics |

**Most important decision:** if an operation needs minutes and can outlive client disconnects, blocking HTTP requests with circuits/bulkheads are **not** the only option. Switch to `202 Accepted` + operation resources, durable queues, idempotency, and independent workers when business rules allow.

## 12. Exercise: isolating failures and protecting the Orders API

**Context:** Order API receives ~**100 requests/second** reading inventory. Inventory normally finishes in **100 ms**, but under DB contention processing jumps to **2 seconds**. Order API has 80 worker threads shared with payment endpoints. Clients send GETs and reservation-creating POSTs; both gateway and service currently auto-retry on timeouts.

**Tasks:**

1. Using `inFlight ≈ λ × W`, estimate normal concurrency vs. slow Inventory; explain why non-Inventory endpoints also degrade.
2. Propose a semaphore bulkhead for Inventory and a per-dependency circuit breaker. Specify CLOSED/OPEN/HALF_OPEN states, counted errors, and why `minimumNumberOfCalls` is necessary.
3. Choose timeouts, retry budgets, and HTTP responses for: caller over quota, Inventory timeout, breaker OPEN, nonexistent SKU, and reservation committed before client disconnect.
4. Outline tests proving sustained 5xx opens the breaker, OPEN sends zero outbound calls, bulkhead caps at N slots, and POST retries never create two reservations.
5. If falling back to cached inventory, state when `200` is allowed vs. when fail-closed is mandatory, noting authorization and tenant-data impacts.

**Solution hints:** at 100 req/s, 100 ms implies ~**10 in-flight calls** in steady state; at 2 seconds that becomes ~**200** if unbounded—exceeding the 80 workers. Size the bulkhead to measured downstream capacity (e.g., 12–16 initial slots for load testing), keep timeouts within API budgets, configure breaker windows/thresholds and bounded HALF_OPEN probes. Use `429` for caller quota, `503` for dependency unavailable, and `404` for truly missing SKUs; POST timeout **does not prove** reservation failure. Keep the same idempotency key/payload on POST and reconcile status or use operation resources. Only serve cached data when contracts allow staleness and auth/tenant checks pass—never to confirm hard stock reservations.

## 13. Conclusion and deployment checklist

Circuit breakers **cut calls to failing dependencies**, and bulkheads **keep one failure from consuming the entire system's capacity**. Together they still require real timeouts, retry budgets, boundary quotas, and business-valid fallbacks. When OPEN or bulkhead-full, return contractual HTTP responses—usually `503`—rather than faking success; protect side effects with idempotency and uncertain-outcome handling.

Pre-release checklist: define failure domains and owners; set client/DB/gateway timeouts; classify breaker exceptions cleanly; bound bulkheads/queues; emit meaningful `429/503` and `Retry-After`; ensure permissions and caches never leak across tenants; alert on OPEN/rejections; test zero outbound calls when failing fast; and run load/fault-injection tests verifying independent endpoints stay responsive.

### References

- [Resilience4j – CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker) and [Bulkhead](https://resilience4j.readme.io/docs/bulkhead): states, sliding windows, and concurrency limits.
- [Resilience4j – Retry](https://resilience4j.readme.io/docs/retry): conditional and budgeted retries.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) and [RFC 9457 – Problem Details](https://www.rfc-editor.org/rfc/rfc9457): HTTP statuses and error contracts.

# Per-Dependency Concurrency Isolation

Suppose an ordering application calls three external services: **Inventory** to check stock, **Pricing** to calculate prices, and **Payment** to collect funds. Normally each Inventory call takes 100–150 ms. When Inventory slows down to 3 seconds, hundreds of requests wait concurrently, threads/connections remain held much longer, retries generate additional traffic, and eventually both Pricing and Payment degrade—even though both are completely healthy.

One defensive approach is **per-dependency concurrency isolation**, commonly called a **bulkhead**. The idea: Inventory may consume only a bounded slice of resources; if Inventory slows down, requests exceeding the cap wait briefly or fail fast, **never consuming the capacity of the entire `OrderService`**.

This lesson belongs to the **Circuit Breakers and Isolation** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. We will design isolation policies suited for Java 21, Spring Framework 6.1, and Spring Boot 3.3, practicing with `RestClient`, `WebClient`, JDK HttpClient, and Resilience4j while connecting URIs, headers, timeouts, retries, connection pools, error handling, observability, and abnormal network testing.

**Key takeaway:** A bulkhead bounds **the amount of work permitted concurrently into a dependency**; it does not make an upstream faster, does not roll back transactions, and does not replace connection pools, circuit breakers, timeouts, or rate limiters.

## 1. Why Isolate by Dependency?

An `OrderService` may serve thousands of user requests and call multiple upstreams. When one upstream slows down, resources remain held longer:

```mermaid
flowchart TD
    U["Traffic to OrderService"] --> O["OrderService"]
    O --> I["Inventory API: suddenly slow"]
    O --> P["Pricing API: still healthy"]
    O --> M["Payment API: still healthy"]
    I --> Q["Many in-flight HTTP calls waiting"]
    Q --> T["Threads / connections / memory held"]
    T --> R["Shared resources exhausted"]
    R -.-> P
    R -.-> M
```

In an unbounded system, new requests keep pouring into Inventory even when it can no longer keep up. Consequences include:

- Growing *in-flight* request counts.
- Inventory connection pool hitting limits, increasing acquisition queues.
- Many servlet threads or virtual threads remaining blocked waiting for HTTP responses.
- Retries multiplying incoming load further.
- Memory holding contexts, request bodies, and pending tasks.
- Application CPU, logging, and tracing resources being consumed.
- Other APIs slowing down or timing out due to shared resource contention.

A bulkhead places an **admission boundary** before calls proceed to downstream.

```mermaid
flowchart LR
    O["OrderService"] --> I["Inventory bulkhead<br/>max 12 in-flight"]
    O --> P["Pricing bulkhead<br/>max 20 in-flight"]
    O --> M["Payment bulkhead<br/>max 8 in-flight"]
    I --> IA["Inventory API"]
    P --> PA["Pricing API"]
    M --> MA["Payment API"]
    X["Excess Inventory request"] -.->|"fast rejected"| I
```

Once Inventory reaches 12 concurrent requests, the 13th request **cannot take another Inventory slot**. Pricing and Payment continue using their separate quotas, subject only to remaining global resources like CPU/heap/network.

**Distinction:** Bulkheads *limit blast radius*, yet do not guarantee absolute isolation if all downstreams share a single executor, an undersized global connection manager, or a common database.

## 2. What Are "Concurrent Calls"?

**An in-flight call** is typically counted from the moment it is admitted into the protected boundary until its outcome completes, fails, or cancels per the chosen mechanism.

Example:

```text
Inventory bulkhead:
    maxConcurrentCalls = 3
    maxWaitDuration     = 0 ms

At T0: Request A granted permit ──┐
At T1: Request B granted permit ──┼── 3 calls in flight
At T2: Request C granted permit ──┘
At T3: Request D needs permit → REJECTED immediately
At T4: B finishes → releases permit
At T5: Request E can be accepted
```

A **permit** is permission to enter the downstream call boundary. It is not necessarily a TCP connection. If a request waits in a connection pool after acquiring a permit, it may still be occupying a bulkhead slot.

Concurrency limits typically enforce:

\[
C_{\text{inflight}} \le C_{\text{bulkhead}}
\]

within a single bulkhead instance, provided every relevant call actually routes through that same bulkhead.

### What Does a Bulkhead Control vs. Not Control?

| Scenario | Within bulkhead limit? | Note |
|---|---|---|
| Multiple concurrent Inventory GETs | Yes, if sharing the Inventory bulkhead | Counts in-flight operations |
| Requests to Pricing | Do not consume Inventory permits with separate bulkheads | Isolated per downstream |
| Idle TCP connections | Not an in-flight request | Pool may still retain sockets |
| Request waiting for HTTP response | Yes if bulkhead wraps the full exchange | Must hold permit until completion |
| Backoff pause between retry attempts | Depends on bulkhead vs. retry placement | Consider releasing permits during sleep |
| Already rejected requests | Never enter protected operation | Must not initiate an HTTP exchange |
| Total requests across all replicas | Not automatically capped cluster-wide | Each instance holds local counters |
| Requests per second | Not directly | That is rate limiting, not concurrency limiting |

If a request received headers while the application is still streaming the response body, decide **when the work truly finishes**. Releasing the permit upon receiving headers allows many long streams to coexist, bypassing resource protection.

## 3. Bulkhead vs. Circuit Breaker, Rate Limiter, and Connection Pool

These four mechanisms often sit side by side yet answer distinct questions.

| Mechanism | Primary question | Principle | When limit is reached |
|---|---|---|---|
| **Bulkhead** | How many operations can run simultaneously toward downstream? | Bounds permits or executor concurrency | Grants no slot; waits briefly or rejects |
| **Circuit breaker** | Should we pause calling a failing/slow downstream? | Tracks outcomes/rates and transitions CLOSED/OPEN/HALF_OPEN | OPEN: blocks calls per policy |
| **Rate limiter** | How many requests are allowed per unit time? | Token bucket, fixed/sliding window… | Waits or rejects when quota exhausted |
| **Connection pool** | How many HTTP connections are held/leased per route? | Reuses/leases physical connections | Requests wait for connections or hit acquire timeouts |
| **Timeout/deadline** | How long may work wait? | Bounds time per phase/operation | Expires, signals timeout/cancels per transport |
| **Retry** | Should a transient fault be retried? | Re-sends attempts conditionally | Can amplify load; requires a budget |

**Distinguishing examples:**

- Circuit breaker OPEN: policy can reject even when zero requests are running.
- Bulkhead full: new requests can reject even when downstream has returned zero HTTP errors.
- Rate limit exhausted: can reject even when `inflight=0`.
- Pool full: requests can stall in the connection acquisition queue even while bulkhead permits remain if limits are misordered or mis-sized.
- Timeout: bounds only duration, without preventing thousands of concurrent requests from starting before they time out.

A circuit breaker **is not a concurrency limiter**. In CLOSED state, it lets requests pass to measure outcomes; if traffic spikes 100x briefly, the circuit breaker enforces no fixed `maxConcurrentCalls`.

## 4. Isolate by Upstream, Not Merely by Endpoint

Suppose Inventory exposes:

- `GET /v1/stock?sku=...`: stock lookup.
- `POST /v1/reservations`: stock reservation.
- `GET /v1/warehouses`: warehouse catalog.

If all three endpoints share **one capacity-limited upstream resource**, giving each endpoint a 12-permit bulkhead can allow up to 36 concurrent calls, exceeding Inventory's capacity of 12.

Decide the **unit of isolation**:

| Grouping strategy | Example | When suitable |
|---|---|---|
| By downstream service | One `inventoryBulkhead` for all Inventory endpoints | Upstream shares capacity/quota |
| By operation group | `inventoryRead`, `inventoryWrite` | Reads/writes differ in workload and quota, while total capacity still needs caps |
| By tenant/quota tier | Additional cap at admission tier | Upstream enforces per-tenant quotas |
| By HTTP route/host | One limit per upstream route | Many endpoints share infrastructure |
| By resource kind | CPU-bound enrichment vs. HTTP I/O | Need to separate compute and network constraints |

A service may need both a **global bulkhead** and **per-operation bulkheads** at two levels to protect overall upstream quota while allocating internal priority. However, nesting multiple levels adds complexity, deadlock risk, and permit retention; enforce consistent acquire/release ordering, set timeouts on all queues, and test thoroughly.

**Never create a new bulkhead per request.** Each request would see counter=0, admitting everything and voiding isolation completely.

## 5. Choosing Limits via Throughput, Latency, and Upstream Capacity

An initial steady-state estimate uses Little's Law:

\[
L \approx \lambda W
\]

Where:

- \(L\) is the average number of concurrent in-progress items.
- \(\lambda\) is average throughput, in operations/second.
- \(W\) is how long one operation holds the resource, in seconds.

Suppose Inventory normally handles 80 requests/second and each takes 150 ms:

\[
L \approx 80 \times 0.15 = 12
\]

Thus average load requires roughly 12 concurrent operations. Setting the cap to 12 right at average demand can trigger rejections during bursts; choosing 16 or 20 can serve as a **hypothesis requiring load testing**, not a default answer.

If Inventory slows from 150 ms to 1 second, sustaining 80 rps would require roughly:

\[
L \approx 80 \times 1 = 80
\]

A bulkhead with `maxConcurrentCalls=16` will not admit 80 concurrent requests; excess requests are throttled, boundedly queued, or failed fast. That is the core goal of isolation: **preventing slow downstreams from growing in-flight work without bound**.

Still, maximum bulkhead throughput is rarely just \(C/W\), because workloads exhibit latency variance, bursts, rate limits, multiple I/O phases, and dependency capacity limits. Use the formula as an **estimate**, then measure p95/p99 latency, rejection rates, and SLAs.

### Limits Must Work Together

A production policy set considers:

1. **Downstream capacity** and partner-granted quotas.
2. **Client replica count:** bulkheads typically run **per instance**.
3. **Average, peak, and burst traffic**, not just average rps.
4. **p95/p99 response times** and permit hold durations.
5. **HTTP connection pool max per route / total**.
6. **Timeouts, retries, and workflow fan-out**.
7. **Business criticality:** Inventory reads and Payment writes may carry different SLAs.
8. **Valid degradation/fallback options** upon rejection.

With 10 replicas each permitting 20 concurrent calls, **the cluster can reach roughly 200 in-flight calls** if all replicas are busy. Bounding cluster-wide concurrency requires gateway/service coordination or a distributed design; **in-process bulkheads do not sync automatically across replicas**.

## 6. Semaphore Bulkhead: Bounding Concurrency Without Extra Threads

A **semaphore bulkhead** maintains a permit counter. Callers proceed after acquiring a permit and must release it when the protected operation completes.

```text
Inventory permits = 3

Request A: acquire ✓ → HTTP call → release
Request B: acquire ✓ → HTTP call → release
Request C: acquire ✓ → HTTP call → release
Request D: acquire ✗ → reject/short wait, NO request sent
```

Pros:

- Lower overhead than a dedicated thread pool when only admission limits are needed.
- Fits both blocking RestClient/JDK HttpClient and reactive WebClient (with appropriate operators).
- Explicit cap on concurrent calls.
- Supports fail-fast via zero wait duration.
- Prevents flooding busy connection pools with excess requests.

Cons and caveats:

- With **blocking callers**, requests still occupy caller threads while waiting on HTTP.
- With **blocking waits for the semaphore**, caller threads stay pinned; avoid long waits.
- Forgetting to release a permit on error or cancellation causes **slot leaks**.
- Semaphores do not handle response statuses, connection pooling, retries, or idempotency.

**A permit is not a TCP connection.** If a bulkhead permits 12 calls, the HTTP transport may use HTTP/2 multiplexing or an HTTP/1.1 pool with different bounds.

## 7. Thread-Pool Bulkhead: Adding Worker and Queue Limits

Another option is a **thread-pool bulkhead**, typically backed by a dedicated executor and bounded queue for a downstream. It provides two protective bounds:

1. Concurrent running worker threads.
2. Tasks permitted to wait in the queue for a worker.

```mermaid
flowchart LR
    A["Request to Inventory"] --> B{"Worker slot free?"}
    B -->|"Yes"| C["Inventory worker pool<br/>size 8"]
    B -->|"No"| D{"Queue space left?"}
    D -->|"Yes"| E["Queue max 16"]
    D -->|"No"| F["Reject early"]
    E --> C
    C --> G["Inventory HTTP client"]
    G --> H["Inventory API"]
```

With `worker=8` and `queue=16`, up to 8 tasks run while 16 wait in queue, yet **do not call 24 the in-flight HTTP call count**: only tasks actively executing HTTP calls touch transport; the 16 queued tasks may not have sent anything yet.

Pros:

- Isolates blocking work on a separate executor.
- Protects caller threads in certain architectures.
- Enforces explicit queue capacity limits.

Tradeoffs:

- Thread, context-switching, memory, and queueing latency overhead.
- Overly long queues mask errors.
- Task cancellation/timeouts may not abort blocking transport I/O.
- Requires context propagation for tracing, security, and request metadata.
- Adding an executor to a reactive pipeline can defeat non-blocking benefits if misused.

**Choose semaphores first** when the goal is simply capping concurrent HTTP calls, especially with reactive WebClient. Thread-pool bulkheads fit **blocking operations** needing strict worker isolation. This is an architectural choice, not a universal rule.

### Do Java 21 Virtual Threads Replace Bulkheads?

**No.** Virtual threads reduce JVM blocking I/O costs, yet create zero extra capacity on Inventory API, connection pools, or external quotas.

Launching 10,000 virtual threads against an upstream can still generate 10,000 in-flight/pending tasks, exhausting heap, sockets, proxies, and the server. Semaphore bulkheads remain valuable for capping **dependency concurrency**, even when every call runs on a virtual thread.

## 8. Java 21 Practice: Semaphore Protecting JDK HttpClient

A resilience-library-independent implementation can use `java.util.concurrent.Semaphore`.

```java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BoundedInventoryHttpClient {
    private final HttpClient client;
    private final Semaphore permits = new Semaphore(12, true);

    public BoundedInventoryHttpClient(HttpClient client) {
        this.client = client;
    }

    public HttpResponse<String> send(HttpRequest request)
            throws IOException, InterruptedException {

        // Do not wait forever when Inventory is busy.
        boolean acquired = permits.tryAcquire(
                50, TimeUnit.MILLISECONDS);

        if (!acquired) {
            throw new InventoryCapacityException(
                    "Inventory is at its concurrency limit");
        }

        try {
            return client.send(
                    request, HttpResponse.BodyHandlers.ofString());
        } finally {
            permits.release();
        }
    }

    public int availablePermits() {
        return permits.availablePermits();
    }
}

public final class InventoryCapacityException
        extends RuntimeException {
    public InventoryCapacityException(String message) {
        super(message);
    }
}
```

This snippet shows two separate Java classes intended for respective files; a normal Java source file cannot hold two `public` top-level classes as written above.

**Key points:**

- `Semaphore(12, true)` creates 12 permits with Java fairness mode; fairness does not guarantee strict latency equality or per-tenant allocation.
- `tryAcquire(50, MILLISECONDS)` is a **maximum 50 ms admission wait**, not a TCP connect timeout.
- `acquired=false` means the request **was never sent from this method**, because `client.send` was never entered.
- `finally` guarantees permit release whether `send` succeeds or throws.
- `BodyHandlers.ofString()` consumes the body to a string before `send` returns, fitting this permit scope.
- With `BodyHandlers.ofInputStream()` or streaming, **never release the permit immediately when `send` returns if the body is still being read**; hold the permit until the stream closes or body handling finishes.
- `HttpClient` must be created and reused at application scope; never create one per request.

### Catching `InterruptedException` at the Call Site

If a caller is interrupted while waiting for a permit or sending HTTP:

```java
try {
    HttpResponse<String> response =
            boundedInventoryHttpClient.send(request);
    // Parse and validate response per contract.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
            "Inventory call interrupted", ex);
}
```

If interrupted while waiting for a permit, execution stops without releasing a permit **because acquisition never succeeded**. Here, `finally` runs only after `tryAcquire` succeeded. If already acquired, `finally` releases the permit.

### Limitations of the Semaphore Example

- 12 permits limit **one `BoundedInventoryHttpClient` instance**.
- Creating 10 independent instances yields a combined limit of 120. Use singleton beans/proper ownership.
- The class provides no rate limiting, circuit breaking, retry budgets, or rich metrics.
- If an HTTP request was sent and timed out, the client cannot infer upstream did not process it—especially critical for `POST`.
- Callers must still validate `Content-Type`, HTTP status, and body rather than treating any response as success.

## 9. A Buggy Example: Releasing Permits Too Early in Async Calls

With JDK `sendAsync(...)`, never acquire a permit and release it right after creating the future:

```java
// WRONG: sendAsync returns before the HTTP exchange finishes.
if (permits.tryAcquire()) {
    try {
        return client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
    } finally {
        permits.release(); // Released too early!
    }
}
```

When `sendAsync` returns, the HTTP request may still be running. Releasing immediately lets hundreds more calls proceed despite the intended limit of 12.

A baseline pattern holds the permit until the future completes (successfully or exceptionally) and releases exactly once. However, **cancellation requires care**: JDK 21's `CompletableFuture.cancel(true)` attempts *best-effort* exchange cancellation; the future may become cancelled before underlying connections finish cleaning up. Never equate "future cancelled" with "all network I/O stopped instantly." Connection pools remain an independent transport limit.

For async code, use a bulkhead library supporting explicit completion/cancellation lifecycles or a thoroughly race-tested state-managing adapter, rather than mechanically porting sync `try/finally` patterns.

## 10. Resilience4j Bulkhead: Configuring Properly per Partner

**Resilience4j** offers semaphore-based `Bulkhead` and thread-pool-based `ThreadPoolBulkhead`. In Spring Boot 3.3, choose a Resilience4j 2.x release compatible with Java 21 and project dependencies; for auto-config/annotations, typically include the matching Spring Boot 3 module.

Gradle example with Spring Boot 3:

```groovy
dependencies {
    implementation "io.github.resilience4j:resilience4j-spring-boot3"

    // When using Reactor operators with WebClient:
    implementation "io.github.resilience4j:resilience4j-reactor"
}
```

Ensure explicit dependency management/versions compatible with Spring Boot 3.3. **Do not assume the Spring Boot BOM manages all Resilience4j versions automatically** without importing the appropriate BOM/versions. If only using core `Bulkhead` below, `resilience4j-bulkhead` suffices; the Spring starter is convenient for binding/Actuator/AOP.

### Separate Beans for Inventory and Payment

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DownstreamBulkheadConfig {

    @Bean("inventoryBulkhead")
    Bulkhead inventoryBulkhead() {
        BulkheadConfig config = BulkheadConfig.custom()
                .maxConcurrentCalls(12)
                .maxWaitDuration(Duration.ZERO)
                .build();

        return Bulkhead.of("inventory", config);
    }

    @Bean("paymentBulkhead")
    Bulkhead paymentBulkhead() {
        BulkheadConfig config = BulkheadConfig.custom()
                .maxConcurrentCalls(8)
                .maxWaitDuration(Duration.ZERO)
                .build();

        return Bulkhead.of("payment", config);
    }
}
```

Here:

- `maxConcurrentCalls` bounds concurrent permitted calls per bulkhead.
- `maxWaitDuration(Duration.ZERO)` configures **fail fast**: when permits run out, do not wait.
- Both bulkheads share the `Bulkhead` type yet are **distinct instances with separate limits**.
- Names `inventory`/`payment` identify policies and metrics, not DNS hostnames.
- Beans are created at startup and shared across all requests to their respective adapters.

**Never call `Bulkhead.of("inventory", ...)` inside every API call method.** Reusing the same string name while creating new instances does not share a semaphore. If using `BulkheadRegistry`, retrieve the shared instance by configured key/policy.

### YAML with Auto-Configuration

When integrating the Resilience4j Spring Boot module, configure as:

```yaml
resilience4j:
  bulkhead:
    instances:
      inventory:
        maxConcurrentCalls: 12
        maxWaitDuration: 0
      payment:
        maxConcurrentCalls: 8
        maxWaitDuration: 0
```

These keys belong to **Resilience4j Spring Boot integration**, not core Spring Boot or HTTP connection pool properties. Verify binding rules and `maxWaitDuration` units against your integration version; use explicit duration strings if supported. Pick **one primary configuration source**: if both manual beans and auto-config instances share a name, verify which instance adapters actually inject.

## 11. Spring RestClient: Using `Bulkhead.decorateSupplier`

With Spring Framework 6.1 `RestClient`, wrap blocking calls inside a Resilience4j semaphore bulkhead.

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadFullException;
import java.util.function.Supplier;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class InventoryGateway {

    private final RestClient client;
    private final Bulkhead inventoryBulkhead;

    public InventoryGateway(
            @Qualifier("inventoryRestClient") RestClient client,
            @Qualifier("inventoryBulkhead") Bulkhead inventoryBulkhead) {
        this.client = client;
        this.inventoryBulkhead = inventoryBulkhead;
    }

    public StockResponse getStock(String sku) {
        Supplier<StockResponse> remoteCall =
                Bulkhead.decorateSupplier(inventoryBulkhead,
                        () -> client.get()
                                .uri("/v1/stock?sku={sku}", sku)
                                .retrieve()
                                .body(StockResponse.class));

        try {
            StockResponse response = remoteCall.get();
            if (response == null || response.available() == null
                    || response.available() < 0
                    || !sku.equals(response.sku())) {
                throw new IllegalStateException(
                        "Inventory response violates contract");
            }
            return response;
        } catch (BulkheadFullException ex) {
            throw new InventoryOverloadedException(
                    "Inventory concurrency budget exhausted", ex);
        }
    }

    public record StockResponse(String sku, Integer available) {}
}
```

In this example, `InventoryOverloadedException` is an application-defined `RuntimeException` with a `(String, Throwable)` constructor. Crucially, do not lump `BulkheadFullException` into "Inventory HTTP 503," because when permits run out, **no HTTP exchange was initiated at the protected layer**.

The bulkhead here wraps network + body decoding. DTO validation sits outside the permit to decouple it from network limits; for small JSON payloads this is usually sensible. If validation or body consumption is expensive/slow, reconsider permit scope around the protected resource.

### Error Handling with Proper Taxonomy

| Event | Source | Should record |
|---|---|---|
| Bulkhead out of permits | Client/application itself | `LOCAL_BULKHEAD_REJECTED`, **no upstream HTTP status** |
| HTTP 503 | Upstream/gateway status | `UPSTREAM_HTTP_503` |
| Connect timeout | Transport failed to open connection in time | `CONNECT_TIMEOUT` |
| Pool acquire timeout | Waiting on connection manager | `POOL_ACQUIRE_TIMEOUT` |
| Response timeout | Waiting for upstream data | `RESPONSE_TIMEOUT` |
| Invalid JSON schema | Decoder/contract validation | `CONTRACT_ERROR` |
| Circuit breaker OPEN | Local resilience policy | `LOCAL_CIRCUIT_OPEN` |

At `OrderService`'s inbound API, the app **may choose** to map local overload to HTTP `503` or `429` for callers per contract, while documenting clearly that it is **OrderService's own status**, not Inventory's. If emitting `Retry-After`, base it on real wait policies; never invent a guaranteed recovery time.

### Special Note for RestTemplate/OpenFeign

RestTemplate and standard Spring Cloud OpenFeign are synchronous. Bulkheads apply around adapter methods similarly to RestClient. A Feign `RequestInterceptor` is not the place to hold concurrency permits across the full response lifecycle; acquiring in an interceptor and releasing upon return releases **before** HTTP I/O, rendering it useless. Wrap the full operation or request execution lifecycle via decorators/AOP.

## 12. Spring WebClient: Bulkhead Must Hold Permits Across Subscriptions

With WebClient, calling:

```java
Mono<StockResponse> result = client.get()
        .uri("/v1/stock?sku={sku}", sku)
        .retrieve()
        .bodyToMono(StockResponse.class);
```

normally only constructs a **cold publisher**; the HTTP exchange begins upon subscription.

Acquiring a permit when **creating the Mono** and releasing immediately does nothing to limit network concurrency. Permits must be managed **across the subscription lifecycle**.

Resilience4j provides `resilience4j-reactor` and its operator:

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public class ReactiveInventoryGateway {
    private final WebClient client;
    private final Bulkhead bulkhead;

    public ReactiveInventoryGateway(
            @Qualifier("inventoryWebClient") WebClient client,
            @Qualifier("inventoryBulkhead") Bulkhead bulkhead) {
        this.client = client;
        this.bulkhead = bulkhead;
    }

    public Mono<Stock> getStock(String sku) {
        return Mono.defer(() -> client.get()
                .uri("/v1/stock?sku={sku}", sku)
                .retrieve()
                .bodyToMono(Stock.class))
                .transformDeferred(BulkheadOperator.of(bulkhead));
    }

    public record Stock(String sku, Integer available) {}
}
```

Meaning:

1. `Mono.defer(...)` creates a fresh HTTP publisher per subscription, isolating each exchange setup.
2. `transformDeferred(BulkheadOperator.of(bulkhead))` applies the operator at **subscription time** rather than pipeline assembly time.
3. When permits are exhausted, the publisher terminates with an error signal carrying `BulkheadFullException` **without sending a request**.
4. The operator releases permits on completion, error, or cancellation per Reactor/Resilience4j semantics.
5. Subscription cancellation does not mean physical sockets close instantaneously. Transport resource cleanup can be asynchronous; connection pools and transport limits still need separate configuration.

**Important:** On reactive event loops, avoid **blocking waits for semaphores**. `maxWaitDuration=0` fits non-blocking fail-fast behavior; if queuing is needed, use bounded reactive admission/queuing rather than pinning event-loop threads on semaphore waits.

### One Publisher Can Be Subscribed Multiple Times

A standard WebClient `Mono` is cold. Two independent subscriptions create **two HTTP requests**, each acquiring a permit. For payment `POST`s, subscribing twice without idempotency creates duplicate side effects.

Bulkheads bound concurrent subscriptions but **do not deduplicate transactions**.

## 13. Ordering Properly: Bulkhead, Retry, and Timeout

The order of resilience operators **alters how long permits are held**.

### 13.1. Bulkhead per Retry Attempt

```java
Mono<Stock> result = fetchStock()
        .transformDeferred(BulkheadOperator.of(inventoryBulkhead))
        .retryWhen(retryForTransientGet)
        .timeout(totalDeadline);
```

`fetchStock()` is an HTTP GET `Mono`; `retryForTransientGet` is a separately built retry policy (with classifier, jitter, and caps), and `totalDeadline` is the operation's `Duration`.

In this layout:

- Each attempt passes through the bulkhead.
- Upon a failed attempt, the permit releases before backoff.
- During backoff sleep, the operation **holds no permit**.
- Subsequent attempts must re-acquire permits and can be rejected if downstream is saturated.
- `timeout(totalDeadline)` on the outside bounds the entire retry/backoff chain.

**Never immediately retry `BulkheadFullException`**, as doing so turns a fail-fast policy into a busy retry/queue loop burning CPU and waiting.

### 13.2. Bulkhead Wrapping the Entire Retry Chain

```java
Mono<Stock> result = fetchStock()
        .retryWhen(retryForTransientGet)
        .transformDeferred(BulkheadOperator.of(inventoryBulkhead))
        .timeout(totalDeadline);
```

Here, a single permit stays held throughout **all retries and backoffs**. This can help cap total active workflows, yet often **wastes concurrency slots** while sleeping during backoff before the next attempt.

No single order fits all cases. Decide explicitly whether you are protecting **concurrent HTTP attempts** or **concurrent business operations**. If both need protection, use two bulkheads at separate boundaries with clear ownership.

### 13.3. Timeout Before or After Bulkhead?

When overall timeout sits outside the bulkhead, expiration sends a cancellation signal upstream; Reactor's bulkhead operator can release the permit on termination/cancel. Even then, transport may still be cleaning up resources. Conversely, putting timeouts **only** inside individual requests without an overall deadline lets retry chains exceed SLAs.

Therefore, ensure at least:

- Connect/acquire/response timeouts at HTTP transport.
- Per-attempt timeout if required by contract.
- Overall business deadline.
- Bounded retry attempts and jitter.
- Bounded per-downstream concurrency admission.
- Cancellation/interrupt awareness stopping unnecessary retries.

## 14. `MaxConcurrentCalls` Does Not Replace HTTP Connection Pools

In classic Apache HttpClient 5, `PoolingHttpClientConnectionManager` exposes:

- `maxConnTotal`: total connection cap.
- `maxConnPerRoute`: cap per HTTP route.
- `leased`: connections currently in use.
- `available`: idle connections in pool.
- `pending`: requests waiting for a connection lease.

Meanwhile, a bulkhead tracks **running protected operations**. Identical numerical limits do not mean identical measurements.

Example:

```text
Inventory bulkhead:           maxConcurrentCalls=12
Apache pool per route:        maxConnPerRoute=20
At measurement time:
    bulkhead in-flight        12
    Apache leased             10
    Apache available           4
    Apache pending             2
```

Some bulkhead-admitted requests may still be waiting on pool lease, or metrics may be sampled at slightly different moments. Over HTTP/2, one physical connection can multiplex many concurrent streams, requiring even greater care when comparing `in-flight operations` with `active connections`.

### When Bulkhead > Pool Capacity

Suppose a bulkhead allows 100 calls while the pool allows only 10 HTTP/1.1 connections per route:

- 10 calls actively use connections.
- 90 calls wait on connection leases.
- The bulkhead considers all 100 accepted/in-flight.
- Further requests hit bulkhead rejections.
- Many calls waiting on the pool may hit acquisition timeouts.

While not necessarily wrong if bounded queuing is intentional, this easily causes **double queuing** and inflates tail latency. Start with bulkhead/admission limits matched to upstream capacity and pool limits, then measure under load.

### When a Global Pool Is Shared

A dedicated Inventory bulkhead cannot prevent Inventory from consuming all `maxConnTotal` of a connection manager **shared** with Pricing if per-route/total limits are unbalanced. You may need:

- Per-route pool limits.
- Dedicated pools/providers when strong isolation is required.
- Dedicated bulkheads per downstream.
- Global resource budgets (threads, file descriptors, memory).

**Do not create separate pools solely because you created separate bulkheads.** Separate pools increase connection overhead and event-loop/resource usage. Decide based on isolation, quotas, TLS/credentials, and load measurements.

## 15. Bulkhead Is Not a Rate Limiter

Suppose Inventory allows at most 100 requests/second while each takes 20 ms. A bulkhead capping 12 concurrent calls can still sustain very high average throughput (hundreds of rps) because slots free rapidly.

Conversely, a 100 rps rate limiter might admit 100 requests in a tight burst (depending on algorithm), piling up concurrent in-flight calls.

| Requirement | Mechanism to choose |
|---|---|
| No more than 12 running calls | Bulkhead |
| No more than 100 requests/second | Rate limiter |
| Both limits | Combine rate limiter + bulkhead |
| Stop calling persistently failing upstream | Circuit breaker |
| Never hold a request over 2 seconds | Timeout/deadline |

**Multiple replicas:** each pod/instance may run local rate limiters/bulkheads, yet if upstream quotas apply per account/cluster, enforce a cluster-wide quota layer or coordination scheme. Never conclude the entire system obeys quota just because each instance obeys its local limit.

## 16. Combining Circuit Breakers with Bulkheads

Circuit breakers and bulkheads complement each other:

- **Bulkheads** keep concurrency within configured bounds.
- **Circuit breakers** learn from failure/slow-call rates and fail fast when downstream degrades.

Example:

```mermaid
flowchart TD
    A["OrderService needs to call Inventory"] --> B{"Circuit breaker OPEN?"}
    B -->|"Yes"| C["Reject: circuit open"]
    B -->|"No"| D{"Bulkhead permit free?"}
    D -->|"No"| E["Reject: local capacity"]
    D -->|"Yes"| F["HTTP attempt"]
    F --> G{"HTTP/transport outcome"}
    G -->|"Complete/error"| H["Release permit"]
    H --> I["Circuit breaker updates outcome per policy"]
```

This is a conceptual diagram, **not imposing exact AOP operator ordering across all frameworks**. Actual decorator ordering must be verified because it determines which exceptions reach the circuit breaker and which metrics count as failures.

### Should `BulkheadFullException` Count as a Circuit Breaker Error?

Normally, **you do not want local bulkhead rejections treated as evidence that downstream returned HTTP errors**. If a circuit breaker counts every `BulkheadFullException` as an upstream failure, it can OPEN merely because the client set a low concurrency limit or saw a traffic burst.

Configure `record`/`ignore` exception predicates to distinguish:

- HTTP `503` or slow responses: signals about upstream.
- `BulkheadFullException`: local admission signal.
- `CallNotPermittedException`: circuit currently OPEN.
- HTTP `400`/schema errors: typically request/contract faults, not necessarily upstream outages.
- Local user cancellations: not upstream failures by default.

**Important:** a full bulkhead and an OPEN circuit breaker can happen together. Observability and classification must preserve their distinction so the right remediation is chosen.

## 17. Fail Fast or Wait in a Queue?

There are two primary policies when a bulkhead is full:

1. **Fail fast:** grant no permit, return error immediately.
2. **Wait bounded:** wait briefly for a permit, then reject if still full.

Never wait indefinitely. Longer waits:

- Consume more threads/request contexts or queue memory.
- Eat further into the business deadline.
- Inflate tail latency.
- Risk requests expiring **before ever being sent**.

**Decision examples:**

| Context | Approach |
|---|---|
| Low-SLA interactive API | Fail fast or very short wait, bounded by deadline |
| Background batch with durable queue | Queue work at workflow tier rather than waiting forever for permits |
| Payment POST recorded as business intent | Do not conflate HTTP fail-fast with transaction state; manage durable state |
| Reactive WebClient on event loop | Fail-fast/non-blocking admission; avoid blocking semaphore waits |
| Reading caches/non-critical data | Conditional fallback may be appropriate |
| Strictly quota-limited downstream | Pair rate limiter with concurrency cap |

### Where Should Local Rejections Go?

At the gateway tier, `BulkheadFullException` can map to `DependencyCapacityException` or `InventoryTemporarilyUnavailable`. At the controller, the application selects the status returned to **its own callers**—such as `503` for temporary unavailability or `429` per admission/rate contracts.

Never log "Inventory returned HTTP 503" when **no request ever went to Inventory**.

Without a valid fallback, return a diagnostic-friendly error instead of fabricating success values like `stock.available=0`. "Insufficient capacity to check stock" **does not equal** "out of stock."

## 18. Effect of Cancellation and Timeouts on Permits

When callers cancel HTTP requests, bulkheads must never leak permits forever.

### Synchronous

With Java `Semaphore` or Resilience4j `Bulkhead.decorateSupplier` wrapping a synchronous call, `finally`/decorators release permits when the method returns or throws. However, if an I/O thread stalls and the transport does not honor interrupts, **the method has not returned yet** and the permit stays held until actual timeouts take effect.

Independent transport timeouts remain essential.

### Reactive

With Resilience4j `BulkheadOperator`, release hooks into subscription lifecycles across complete/error/cancel. Still, cancellation from `Mono.timeout` can fire before underlying sockets/connections finish closing; **never treat available permits as proof all HTTP resources are freed**.

### Asynchronous `CompletableFuture`

When wrapping `sendAsync` manually so completion or cancellation callbacks release permits, verify:

- Which Future owns the underlying HTTP exchange?
- Does cancelling the composite future propagate to child requests?
- Could callbacks race concurrently and release twice?
- Did HTTP transport actually abort, or only best-effort cancel?
- Were streaming response bodies closed?

Prefer resource-aware operators/decorators where available, and test concurrency and cancellation thoroughly before deploying custom async bulkheads.

## 19. Fallback: Graceful Degradation Without Corrupting Business Truth

Bulkhead rejections often raise the question: "If Inventory is overloaded, can we return a default value?"

Distinguish **business-safe fallbacks** from **masking errors**:

| Operation | Acceptable fallback? | Condition |
|---|---|---|
| Read product recommendations | Stale cache labeled stale | Business permits displaying older data |
| Read reference prices | Cache with TTL and timestamp | Never use stale price at checkout if contract forbids |
| Check stock before ordering | Usually never return 0 or fake counts | Return "temporarily unverifiable" |
| Verify token/permissions | Never grant access by default | Fail closed per security policy |
| Create payment | Never return "fake success" | Durable operation + idempotency/reconciliation |
| Auxiliary log writes | Can offload to bounded queue | Must not lose mandatory/compliance records |

Fallbacks must be explicit in the API contract: `status=STALE` or `availability=UNKNOWN` differs from `availability=ZERO`. Without a safe fallback, transparent fail-fast beats false success.

## 20. Observing Bulkheads per Dependency

Sound policies need metrics both during normal operation and when downstreams slow down.

Resilience4j `Bulkhead` exposes metric snapshots such as:

```java
import io.github.resilience4j.bulkhead.Bulkhead;

public final class InventoryBulkheadMetrics {
    public static void print(Bulkhead bulkhead) {
        Bulkhead.Metrics metrics = bulkhead.getMetrics();

        int max = metrics.getMaxAllowedConcurrentCalls();
        int available = metrics.getAvailableConcurrentCalls();
        int inFlightEstimate = max - available;

        System.out.printf(
                "bulkhead=%s max=%d available=%d inFlight=%d%n",
                bulkhead.getName(), max, available,
                inFlightEstimate);
    }
}
```

This is an observational snapshot. `max - available` is **permits currently issued** at sampling time, not necessarily identical to active TCP connections or HTTP requests arriving at the server. Asynchronous metric scraping can also read shifting values.

Recommended metrics:

| Metric/attribute | Example | What to understand |
|---|---|---|
| `bulkhead.max_concurrent_calls` | 12 | Configured policy limit |
| `bulkhead.available_permits` | 2 | Remaining admission headroom |
| `bulkhead.calls_in_flight` | 10 | Admitted calls |
| `bulkhead.rejected.count` | 45/min | Local rejections count |
| `bulkhead.wait.duration` | p95=20ms | Meaningful only if waiting is permitted |
| `http.client.duration` | p95/p99 | HTTP attempt latency |
| `pool.leased/available/pending` | Per route | Connection pool pressure |
| `circuit.state` | CLOSED/OPEN/HALF_OPEN | Circuit condition |
| `retry.attempts` | 1,2,3 | Retry amplification |
| `downstream.service` | inventory | Dependency distinction |
| `failure.kind` | BULKHEAD_REJECTED / CONNECT / RESPONSE | Error taxonomy |

Metric names in the table are **illustrative**. Actual metric names depend on Resilience4j/Micrometer/Actuator/registries and versions; check your application's metrics endpoint instead of assuming Prometheus emits these exact strings.

### Prevent Label Cardinality Explosions

Tag by downstream name and controlled operation type. Avoid putting raw URIs containing SKUs/order IDs, tokens, high-cardinality tenant IDs, or bodies into metrics. Use URI templates like `/v1/stock?sku={sku}` and low-cardinality dimensions.

### Signals Worth Alerting On

- Bulkhead rejections rising over consecutive windows.
- Available permits pinned at 0 alongside rising p95/p99 HTTP latency.
- Pool pending growing despite bulkhead caps: check route sizing or whether permit scope covers lease wait time.
- Retry attempts rising alongside rejected counts: retry policy may be amplifying load.
- Inventory rejections rising while Payment latency stays flat: isolation is working as intended.
- Payment latency rising too: an un-isolated shared bottleneck exists such as CPU/DB/network/connection manager.

**The goal is not keeping rejection counts at zero by raising permits infinitely.** Controlled rejections can be the exact healthy behavior keeping the rest of the system alive.

## 21. Unit Testing: Enforcing Concurrency Limits and Permit Releases

Bulkhead tests must force calls to **genuinely overlap concurrently**, not run sequentially.

JUnit 5 example for Resilience4j semaphore bulkhead:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.bulkhead.BulkheadFullException;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class InventoryBulkheadTest {

    @Test
    void rejectsSecondCallWhileFirstHoldsPermit()
            throws Exception {
        Bulkhead bulkhead = Bulkhead.of(
                "inventory-test",
                BulkheadConfig.custom()
                        .maxConcurrentCalls(1)
                        .maxWaitDuration(Duration.ZERO)
                        .build());

        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        Future<?> first = null;
        try {
            first = executor.submit(
                    Bulkhead.decorateRunnable(bulkhead, () -> {
                        entered.countDown();
                        try {
                            if (!release.await(3, TimeUnit.SECONDS)) {
                                throw new IllegalStateException(
                                        "Test latch timeout");
                            }
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                            throw new IllegalStateException(ex);
                        }
                    }));

            assertTrue(entered.await(2, TimeUnit.SECONDS));
            assertEquals(0, bulkhead.getMetrics()
                    .getAvailableConcurrentCalls());

            assertThrows(BulkheadFullException.class,
                    () -> Bulkhead.decorateRunnable(
                            bulkhead, () -> {}).run());

        } finally {
            release.countDown();
            if (first != null) {
                first.get(4, TimeUnit.SECONDS);
            }
            executor.shutdownNow();
        }

        assertEquals(1, bulkhead.getMetrics()
                .getAvailableConcurrentCalls());
    }
}
```

This test uses latches instead of timing-sensitive `Thread.sleep()`. Always clean up across all branches. In real tests, wrap `executor.shutdownNow()` in nested `finally` or separate cleanup so it executes **even if `first.get(...)` throws**; this sample highlights the core pattern of holding a permit and rejecting a second caller.

**Key assertions:** the second call never runs the protected body, no permits leak, and subsequent calls succeed once work completes.

### Adding a Test When Operations Throw

```java
assertThrows(IllegalStateException.class,
        () -> Bulkhead.decorateRunnable(
                bulkhead,
                () -> { throw new IllegalStateException("boom"); })
                .run());

assertEquals(1,
        bulkhead.getMetrics().getAvailableConcurrentCalls());
```

This verifies permit release on exceptional completion. For reactive pipelines, also test `CANCEL` termination.

## 22. Testing Reactive Cancellation with `StepVerifier`

A Reactor test can confirm a bulkhead does not leak permits upon cancellation:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveBulkheadTest {
    @Test
    void releasesPermitWhenSubscriptionCancelled() {
        Bulkhead bulkhead = Bulkhead.of(
                "reactive-inventory",
                BulkheadConfig.custom()
                        .maxConcurrentCalls(1)
                        .maxWaitDuration(Duration.ZERO)
                        .build());

        Mono<String> never = Mono.<String>never()
                .transformDeferred(BulkheadOperator.of(bulkhead));

        StepVerifier.create(never)
                .then(() -> assertEquals(0, bulkhead.getMetrics()
                        .getAvailableConcurrentCalls()))
                .thenCancel()
                .verify();

        assertEquals(1, bulkhead.getMetrics()
                .getAvailableConcurrentCalls());
    }
}
```

This tests the **Reactor operator lifecycle**, not whether Netty sockets stopped transferring bytes. To verify network cleanup, pair WebClient with an HTTP mock server, measuring request counts, connection provider stats, and body-stream cancellation. Where cleanup is asynchronous, await conditions with bounded test timeouts rather than asserting at fixed millisecond sleeps.

### Reactor Retry Tests Must Count Subscriptions/Attempts

When a bulkhead sits **inside** a retry operator, each retry requests a fresh permit. Use `AtomicInteger` on a mock publisher or HTTP mock server to count subscriptions and verify:

1. Transient GET failures followed by success make only the allowed number of attempts.
2. When the bulkhead is full, rejected attempts generate zero HTTP requests.
3. If the caller cancels during backoff, no subsequent attempt fires.
4. Backoff happens with permits already released per policy.
5. Total deadline is respected rather than reset on each retry.

## 23. Integration Testing with HTTP Mock Servers and Network Faults

Semaphore unit tests do not verify how RestClient/WebClient handle pools, TLS, or timeouts. Add socket-backed HTTP mock servers (WireMock, MockWebServer, or suitable test servers) and fault injection.

| Scenario | Setup | Must prove |
|---|---|---|
| Inventory slow, Pricing healthy | Two mock servers; Inventory stalls responses | Inventory is bounded, Pricing keeps progressing |
| Max concurrent=1 | A holds response, B calls same gateway | B rejected before reaching mock |
| Repeated HTTP `503` | Mock returns 503 repeatedly | Circuit/retry policies behave cleanly without opening unboundedly |
| Fail-fast bulkhead | No permits left | No upstream HTTP status; local rejection |
| Short max wait | B waits briefly then times out | Does not breach business deadline or hang caller |
| Small pool max per-route | Multiple connections leased | Distinguish bulkhead rejection from pool acquisition timeout |
| TCP connect stall | Fault injection during connect phase | Connect timeout classified distinctly |
| Server accepts then withholds headers | Mock stalls response | Response timeout, not misclassified as connect timeout |
| HTTP gateway returns 504 | Mock returns complete HTTP 504 | Real HTTP status recorded |
| Invalid JSON schema | Mock `200` with corrupt payload | Contract error; permit released |
| Large stream body | Hold open/incomplete response stream | Permit stays held per lifecycle, cleaned up on cancel |
| Reactive cancellation | Subscriber disposes mid-body | No permit leak, connection resources recover |
| Retry storm | Many concurrent GET 503s | Capped concurrency/attempts, backoff jitter |
| POST lost response | Mock records payment then drops socket | No blind retry creating duplicate transactions |
| Multiple replicas | Load test across multiple app instances | **Per-instance** limits observed, no false global cap assumed |
| Shutdown with in-flight calls | Stop app while requests pending | Graceful shutdown and resource cleanup |

**Never sleep inside a handler after accepting a connection and call it a connect timeout test.** That tests response timeouts. Connect stalls require real proxy/network fault injection. Similarly, never treat `BulkheadFullException` as a server 503: under fail-fast, the mock server never received that request.

### Test Isolation Explicitly, Not Just Rejection Counts

A high-value test keeps **Inventory continuously slow**, then invokes Pricing/Payment under their own SLAs:

```text
T0: 12 Inventory calls hold permits and slow HTTP responses
T1: Inventory call #13 → local bulkhead rejection
T2: Pricing GET → fast 200 response
T3: Payment operation → still progresses per its own policy
T4: Release Inventory responses
T5: New Inventory calls are admitted again
```

If Pricing/Payment stall as well, the test exposed an un-isolated **shared resource**: exhausted shared executors, undersized global pools, CPU saturation, unbalanced shared connection providers, or shared DB bottlenecks.

## 24. Cancellation, Retries, and Idempotency in Payments

Payment APIs differ from stock reads because they carry side effects. A local bulkhead rejection before sending HTTP **is not a server-side transaction failure**; it is a **call never permitted to start** from this adapter.

However, if Payment passes the bulkhead, sends the request, and loses the response:

```mermaid
sequenceDiagram
    participant O as OrderService
    participant B as Payment Bulkhead
    participant P as Payment API
    O->>B: Request permit
    B-->>O: Grant permit
    O->>P: POST /payments + Idempotency-Key
    P->>P: May persist transaction
    Note over O,P: Response lost or timed out
    O->>B: Release permit when local operation ends
    Note over O: Remote outcome remains UNKNOWN
    O->>P: Reconcile status by operation key
    P-->>O: Actual status
```

**Releasing a permit does not prove Payment failed or rolled back.** Bulkheads govern concurrency only, not distributed transaction correctness.

Regarding retries:

- Do not automatically retry `BulkheadFullException` when local capacity is exhausted.
- Never retry side-effecting POSTs with a brand-new idempotency key.
- When upstream supports idempotency, keep **the same key for the same business intent** per contract.
- Each retry attempt may acquire a fresh permit; release permits during backoff sleeps if guarding in-flight HTTP attempts.
- Compute retry budgets and deadlines across the **entire operation**, not per attempt.
- When Payment outcome is unknown, reconcile via status queries, webhooks, or durable workflows.

This prevents bulkheads from "protecting performance" while uncoordinated retries corrupt business state.

## 25. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| One shared bulkhead across all upstreams | Slow Inventory exhausts Payment permits | Split by downstream/capacity domain |
| Creating a new bulkhead per request | Each request gets fresh permits, zero real limit | Use shared singleton bean/registry |
| Treating bulkhead as a circuit breaker | Fails to block failing calls below concurrency cap | Pair both appropriately |
| Treating bulkhead as a rate limiter | Fast calls still breach rps quotas | Add proper rate limiter |
| Treating bulkhead as a connection pool | Blind to idle/pending/leased socket states | Monitor both pool and bulkhead |
| `maxConcurrentCalls` far exceeding pool size | Many calls wait on lease, spiking tail latency | Align limits and measure |
| Infinite `maxWaitDuration` | Pins requests/threads/heap indefinitely | Fail fast or bounded wait |
| Blocking semaphore waits on Reactor event loop | Stalls non-blocking I/O | Reactor-aware operator/fail-fast |
| Releasing permit right after `sendAsync` | Unbounded HTTP requests stay in flight | Release on completion/lifecycle |
| Not releasing permits on exceptions | Permits leak; bulkhead permanently full | `finally`/standard decorators |
| Releasing permits on response headers while streaming | Exceeds streaming concurrency cap | Hold permit until body completes/closes |
| Immediately retrying bulkhead rejections | Triggers local retry storms | Bounded backoff/budget or fail-fast |
| Reporting rejections as upstream HTTP 503 | Corrupts taxonomy and alerting | Track local overload separately |
| Breaker counting local rejections as upstream faults | Circuit opens due to internal limits | Configure exception classifiers |
| Returning `stock = 0` when bulkhead is full | Turns missing capacity into "out of stock" | Return unknown/unavailable per contract |
| Failing open on auth/permission checks | Security vulnerability | Fail closed protecting auth |
| Assuming local bulkheads cap cluster concurrency | N replicas multiply calls | Cluster capacity planning/quotas |
| Closing pools to cancel one request | Breaks unrelated in-flight requests | Cancel by request handle, manage pool lifecycle |
| Unit-testing semaphores only | Misses pool/TLS/timeout/response leaks | Integration tests with mock servers |
| Raising permits to silence all rejections | Shifts overload onto upstream | Size by SLA/capacity and watch reject rates |

## 26. Per-Partner Implementation Checklist

Use this checklist when designing an HTTP adapter:

- [ ] Identified **downstream/capacity domains** to isolate (Inventory, Pricing, Payment...).
- [ ] Confirmed upstream concurrency/quotas or load-tested to estimate capacity.
- [ ] Created bulkheads **once** per application context, never per request.
- [ ] Separated policies per dependency while auditing remaining shared global resources.
- [ ] Decided between semaphore and thread-pool bulkheads with clear rationale.
- [ ] Bounded permit/queue wait durations, avoiding unbounded waits.
- [ ] Configured connect, pool acquire, response timeouts, and overall business deadlines independently.
- [ ] Clarified permit scope through full HTTP response body consumption, avoiding early release.
- [ ] For WebClient, tied permits to **subscription lifecycles**, not Mono creation.
- [ ] For async JDK HttpClient, ensured callbacks/cancellations cannot miss or double-release permits.
- [ ] Ensured retries do not unintentionally hold permits across backoffs or turn local rejections into storms.
- [ ] Configured circuit breakers not to mistake local rejections for upstream failures.
- [ ] Preserved idempotency/reconciliation for side-effecting POSTs.
- [ ] Mapped local overload transparently to domain/API errors without faking successful responses.
- [ ] Instrumented available/in-flight/rejected metrics alongside HTTP latency/pool stats.
- [ ] Tested overlapping concurrency, exceptions, timeouts, cancellations, and shutdown.
- [ ] Verified behavior across scaled replicas against total upstream limits.

## 27. Self-Check Questions

1. Why can a slow Inventory API slow down Pricing/Payment even when both services are healthy?
2. How does a bulkhead differ from a circuit breaker, rate limiter, and connection pool?
3. Does `maxConcurrentCalls=12` count 12 TCP connections or 12 protected operations?
4. Why is an idle connection not a bulkhead in-flight call?
5. Should bulkheads be scoped per endpoint or per downstream service when endpoints share a quota?
6. Why does calling `Bulkhead.of("inventory")` inside every request break isolation?
7. How is Little's Law used to estimate average concurrency?
8. With 10 replicas each set to `maxConcurrentCalls=20`, what is the potential cluster concurrency?
9. Why does raising `maxConcurrentCalls` not necessarily raise throughput for an already overloaded upstream?
10. How do semaphore bulkheads differ from thread-pool bulkheads in overhead and queueing?
11. Do Java 21 virtual threads eliminate the need for bulkheads?
12. Why is `tryAcquire(50ms)` not a TCP connect timeout?
13. When `Semaphore.tryAcquire` returns false, should `release()` be called?
14. Why does `finally` in blocking code prevent permit leaks?
15. With streaming bodies, when is the right moment to release a permit?
16. Why does releasing right after `sendAsync` violate concurrency caps?
17. What does Resilience4j `Bulkhead.decorateSupplier` provide for RestClient?
18. When does `BulkheadFullException` occur, and does it mean upstream returned an HTTP status?
19. Why must a bulkhead on a cold WebClient Mono attach at subscription time rather than Mono creation?
20. Which terminal signals must `BulkheadOperator` handle in Reactor?
21. If a bulkhead sits inside retries, are permits held during backoff?
22. If a bulkhead wraps retries, what changes about concurrency scope?
23. Why is immediately retrying bulkhead rejections usually bad practice?
24. How does HTTP/2 multiplexing change the relationship between concurrent requests and physical connections?
25. If bulkhead max=100 while Apache pool max per route=10, what happens?
26. Why does a 100 rps rate limiter not guarantee at most 12 concurrent calls?
27. Should a circuit breaker count every `BulkheadFullException` as an upstream error?
28. Should an application return `available=0` when Inventory cannot be reached due to local overload?
29. Why does releasing a Payment permit not prove the payment rolled back?
30. What advantage do latch-based tests have over `Thread.sleep()`?
31. Which test proves Inventory is isolated while Pricing keeps responding?
32. Why test WebClient cancellation and resource cleanup against an HTTP mock server?
33. If bulkhead metrics show free permits while pool pending is high, what should you inspect?
34. Which metrics distinguish local rejections, HTTP errors, and transport timeouts?
35. When are cluster-wide limits needed instead of per-instance bulkheads alone?

## 28. Technology References

- **Resilience4j Bulkhead**: [Official documentation](https://resilience4j.readme.io/docs/bulkhead) on semaphore bulkheads, thread-pool bulkheads, and limits.
- **Resilience4j Spring Boot 3**: [Spring Boot integration](https://resilience4j.readme.io/docs/getting-started-3), covering modules and per-instance configuration.
- **Resilience4j Reactor**: documentation/reference on `BulkheadOperator` in `resilience4j-reactor`; check versions and packages when using.
- **Java SE 21**: [`Semaphore`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html) and [`HttpClient`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html).
- **Spring Framework 6.1**: [REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) (RestClient/WebClient), HTTP request factories, and reactive connectors.
- **Apache HttpClient 5**: Javadoc for `PoolingHttpClientConnectionManager` and `PoolStats` to distinguish leased/available/pending from bulkhead permits.
- **Project Reactor**: `Mono`/`Flux`, `transformDeferred`, `timeout`, `retryWhen`, cancellation, and `StepVerifier`.

In real deployments, verify project-managed dependency versions and test over real transports; latest upstream library docs may differ slightly from Spring Boot 3.3 APIs.

**Remember:** **Per-dependency concurrency isolation** bounds the number of *in-flight* operations each downstream may consume from an application. Use semaphore or thread-pool bulkheads scoped per capacity domain, share singleton instances, and hold permits for the true duration of the work. Bulkheads differ from circuit breakers, rate limiters, connection pools, and timeouts; reliable systems combine them thoughtfully without stacking unbounded queues or retries. Protect blocking RestClient calls via decorators, protect WebClient via **subscription lifecycles** and cancellation handling, and never release permits early on async JDK HttpClient futures. Monitor rejections, in-flight counts, latency, and pool pressure, enforce deadlines and idempotency, and test under network faults so a slow Inventory never takes down Pricing, Payment, or all of `OrderService`.

# Limiting Blocking and Avoiding Direct Use on the Event Loop

> **Chapter:** Spring Cloud OpenFeign  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service integrations: URIs, headers, methods and responses, authentication, timeouts, retries, connection management, observability, and abnormal network testing.  
> **Audience:** Java/Spring developers using `@FeignClient` in Spring MVC applications or applications involving Reactor, Spring WebFlux, and Reactor Netty.

## 1. Problem: HTTP Request Sent, Yet the Event Loop Stops Serving

A WebFlux service calls an inventory lookup API using Spring Cloud OpenFeign:

```java
@GetMapping("/api/items/{sku}")
public Mono<InventoryItem> item(@PathVariable String sku) {
    InventoryItem result = inventoryFeign.getItem(sku);
    return Mono.just(result);
}
```

On the surface, the controller returns `Mono<InventoryItem>`, so it looks reactive. Yet **calling `inventoryFeign.getItem(sku)` remains synchronous and blocking**. If the controller method executes on a Reactor Netty event-loop thread, that thread can be held until Feign finishes receiving the response or times out. Meanwhile, every other connection served by that event loop stalls.

Suppose upstream p95 latency is 800 ms under concurrent load. An event-loop thread blocked for 800 ms cannot process I/O events for other sockets assigned to it. If multiple event loops block simultaneously, latency spikes, cascading timeouts occur, and throughput collapses even while CPU utilization remains low.

**Principle:** `Mono` in the **return type** does not make a synchronous network API non-blocking. You must distinguish the **execution model of the underlying transport** from **the thread on which the call executes**.

```mermaid
flowchart TD
    A["HTTP request enters WebFlux"] --> B["Reactor Netty event-loop"]
    B --> C{"Code calls Feign directly?"}
    C -- "Yes" --> D["Feign synchronous HTTP call<br/>blocks thread until response/timeout"]
    D --> E["Event-loop cannot process<br/>other I/O while waiting"]
    C -- "No: controlled offload" --> F["boundedElastic / dedicated executor"]
    F --> G["Feign blocking call<br/>on worker thread"]
    B --> H["Event-loop continues serving I/O"]
    G --> I["Emit result / error into Mono"]
    H --> I
```

After this lesson, you will:

1. Understand how **Spring Cloud OpenFeign** executes requests synchronously and why `@FeignClient` is not a reactive client.
2. Distinguish event-loop threads, Spring MVC request threads, worker pools, and virtual threads.
3. Spot mistakes when combining Feign with `Mono.just`, `Mono.defer`, `map`, or manual `subscribe()`.
4. Know when to wrap Feign with `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` and understand its limits.
5. Configure connect/read timeouts, concurrency/bulkheads, retries, and idempotency properly.
6. Test thread placement, HTTP request counts, subscription timing, and slow/reset faults against a local server.
7. Decide when to keep OpenFeign versus migrating to `WebClient` or Spring HTTP Interface with `WebClientAdapter`.

## 2. Spring Cloud OpenFeign Is a Blocking Client

Spring Cloud OpenFeign builds on the **Feign declarative HTTP client**: developers declare Java interfaces with mappings, and the framework generates proxies to execute HTTP calls. Example:

```java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;

@FeignClient(
        name = "inventory",
        url = "${clients.inventory.url}")
public interface InventoryFeignClient {

    @GetMapping("/v1/items/{sku}")
    InventoryItem getItem(@PathVariable("sku") String sku);

    @PostMapping("/v1/reservations")
    ReservationReceipt reserve(
            @RequestBody ReservationRequest request,
            @RequestHeader("Idempotency-Key") String key);
}
```

When executing:

```java
InventoryItem item = inventoryFeign.getItem("P-42");
```

…the **current thread** waits while Feign builds the request, executes synchronous transport, reads/decodes the response, and returns `InventoryItem` (or throws an exception). Even if the underlying transport uses Apache HttpClient 5, OkHttp, or the default client, this Spring Cloud OpenFeign call **remains synchronous at the caller boundary**.

### 2.1. Three Commonly Confused Concepts

| Term | What It Means | Do Not Confuse With |
| --- | --- | --- |
| **Declarative** | Declaring contracts via Java interfaces and annotations | Automatically asynchronous |
| **Blocking** | Calling thread waits until I/O/response completes | Always CPU-bound or always slow |
| **Reactive/non-blocking** | Publishers and transports share event loops without holding one thread per I/O wait | Automatic retries/idempotency or needing no resource caps |

**Spring Cloud OpenFeign in standard usage does not become a reactive client merely by returning `Mono<T>` or `Flux<T>`.** Do not edit the interface to:

```java
// DO NOT assume this automatically turns Spring Cloud OpenFeign reactive:
// @GetMapping("/v1/items/{sku}")
// Mono<InventoryItem> getItem(@PathVariable String sku);
```

Support and actual behavior depend on integrations/encoders/decoders and versions; for genuine reactive execution, **choose a reactive transport and adapter**, such as `WebClient` or HTTP Interface with `WebClientAdapter`. Never assume a reactive return type will be interpreted by Feign proxies under a Publisher contract.

### 2.2. Journey of a Feign Call

```mermaid
sequenceDiagram
    participant R as Request thread / Worker
    participant F as @FeignClient proxy
    participant C as Feign Client + Encoder/Decoder
    participant P as Forward proxy / LB
    participant S as Upstream API
    R->>F: getItem("P-42")
    F->>C: Build request + interceptors
    C->>P: HTTP request (synchronous)
    P->>S: Forward request
    Note over R,C: Caller thread awaits outcome
    S-->>P: 200 JSON / 404 / timeout...
    P-->>C: HTTP response
    C->>C: Decode body / ErrorDecoder
    C-->>F: DTO or exception
    F-->>R: Method return / throw
```

The lifecycle may also include connection pooling, proxy auth, retries, circuit breakers, and observability depending on configuration. Yet **none of those removes the fact that the caller thread waits** on a synchronous API.

## 3. What Is an Event Loop, and Why Must It Never Block?

In an HTTP server backed by Reactor Netty, a small pool of event-loop threads handles many network channels. An event-loop thread normally:

- Polls and dispatches I/O events.
- Coordinates non-blocking reads and writes.
- Runs short reactive pipeline callbacks executing on that thread.
- Immediately returns to handle events for other connections.

This scales because the event loop **does not dedicate a thread to wait on each socket**. If a callback starts a synchronous Feign call waiting 5 seconds, the event loop stalls and every connection sharing that thread suffers delays.

### 3.1. Distinguishing Four Thread Models

| Thread/Model | Typical Workload | Is Blocking Feign Appropriate? |
| --- | --- | --- |
| **Spring MVC servlet request thread** | Each synchronous request uses a thread/container execution model | Yes, with bounded concurrency, timeouts, and resources; blocking fits the model |
| **Reactor Netty event-loop thread** | Multiplexes many sockets concurrently | **Never** call blocking Feign directly |
| **`boundedElastic` or dedicated worker** | Isolates blocking tasks off the event loop | Conditionally yes, with bounded threads/queues, timeouts, cancellation, and load limits |
| **Virtual thread (Java 21+, if enabled)** | Makes blocking code scale across more tasks in many cases | Reduces thread cost, **does not make Feign non-blocking**, and must not run directly on event loops |

In Spring MVC, threads waiting on upstream are not inherently a design bug; the system needs proper thread pool sizing, rate limits, and timeouts. In WebFlux, the critical fault is **blocking on the event loop**. Reactive apps can still integrate blocking libraries when isolated onto a controlled scheduler.

### 3.2. Thread Names Aid Diagnosis, Not Security Policies

Under Reactor Netty, thread names often look like `reactor-http-nio-*`, while `boundedElastic` workers look like `boundedElastic-*`. Use these as diagnostic clues, **never as security checks or business routing conditions**. Exact names and execution strategies vary across runtimes and framework versions.

An annotated WebFlux controller may also dispatch onto different executors depending on return types and framework configuration. Therefore, rather than claiming **every controller method always runs on the event loop**, verify actual execution threads and **explicitly enforce an offload boundary** whenever calling synchronous Feign.

### 3.3. Symptoms of Event-Loop Starvation

Common indicators:

- p95/p99 latency across **multiple unrelated endpoints** rises together whenever one downstream slows down.
- CPU remains low while queued requests and client timeouts climb.
- Thread dumps show threads performing network reads / blocking I/O inside Feign directly within WebFlux handlers.
- Client connection pools are not full, yet the server stops keeping up with socket I/O.
- Reactor/BlockHound reports blocking calls on non-blocking threads, if configured.

**Distinguish root causes:** connection-pool lease exhaustion, worker-pool saturation, and event-loop blocking are three separate issues. They can coincide, requiring metrics and thread dumps to isolate.

## 4. Anti-Patterns That Break Non-Blocking Execution

### 4.1. Calling Feign Before Constructing Mono

```java
// ANTI-PATTERN in WebFlux paths:
public Mono<InventoryItem> find(String sku) {
    InventoryItem item = inventoryFeign.getItem(sku);
    return Mono.just(item);
}
```

`inventoryFeign.getItem(sku)` executes **eagerly when the method is called**, before anyone subscribes to `Mono`. `Mono.just(...)` only wraps an **already-computed value**. If invoked on the event loop, the event loop blocks during the Feign call.

### 4.2. Using Mono.defer Without Switching Schedulers

```java
// Lazy, yet can still BLOCK the subscriber thread:
public Mono<InventoryItem> find(String sku) {
    return Mono.defer(() ->
            Mono.just(inventoryFeign.getItem(sku)));
}
```

`Mono.defer` postpones running the supplier until **subscription time**, yet the supplier still runs on the subscribing thread unless scheduled elsewhere. When WebFlux subscribes on an event loop, Feign **still blocks the event loop**.

### 4.3. Calling Blocking Feign Inside map

```java
// ANTI-PATTERN when upstream Mono emits on the event loop:
return Mono.just(sku)
        .map(inventoryFeign::getItem);
```

`map` is a synchronous operator executing on whichever thread upstream emits on; it does not offload blocking calls onto a worker.

### 4.4. Placing publishOn After the Blocking Call

```java
// Wrong order: Feign already ran inside map before publishOn.
return Mono.just(sku)
        .map(inventoryFeign::getItem)
        .publishOn(Schedulers.boundedElastic());
```

`publishOn` shifts execution for operators **downstream of it**, never fixing an upstream blocking `map`. Placing `publishOn` *before* `map` moves `map` to a worker, though for a dedicated blocking task, `Mono.fromCallable(...).subscribeOn(...)` is more direct, clearer to review, and easier to test.

### 4.5. Subscribing Manually Inside Services

```java
// ANTI-PATTERN:
public Mono<InventoryItem> find(String sku) {
    Mono<InventoryItem> pending = blockingFeignAsMono(sku);
    pending.subscribe(); // Fires a detached HTTP call.
    return pending;      // WebFlux subscribes again -> a second HTTP call.
}
```

With cold publishers, two subscriptions trigger **two Feign calls**. For a reservation POST, that can create **two reservations**, not merely wasted sockets.

## 5. Correct Wrapping Pattern with Mono.fromCallable and boundedElastic

When using WebFlux without yet being able to migrate to a reactive HTTP client, a pragmatic bridge wraps the synchronous Feign call in `Mono.fromCallable` on a blocking-safe scheduler:

```java
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Service
public final class InventoryGateway {
    private final InventoryFeignClient feign;

    public InventoryGateway(InventoryFeignClient feign) {
        this.feign = feign;
    }

    public Mono<InventoryItem> getItem(String sku) {
        return Mono.fromCallable(() -> feign.getItem(sku))
                .subscribeOn(Schedulers.boundedElastic());
    }
}
```

When the controller returns `gateway.getItem(sku)`, Reactor defers execution until subscription and invokes the callable on a `boundedElastic` worker. Event-loop threads continue multiplexing non-blocking I/O instead of blocking on Feign responses.

### 5.1. Why Is This Only a Transitional Bridge?

`Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())`:

- **Does:** move blocking work off the event loop.
- **Does:** surface outcomes/exceptions as `Mono` signals composable within pipelines.
- **Does:** preserve existing Feign code/contracts during incremental migration.
- **Does not:** make Feign's underlying socket I/O non-blocking.
- **Does not:** prevent worker threads from blocking on network I/O.
- **Does not:** enforce concurrent-call caps, safe retries, or total deadlines automatically.
- **Does not:** guarantee cancelling the subscription immediately aborts an active blocking HTTP call.
- **Does not:** automatically propagate every `ThreadLocal`/MDC/security context across thread switches.

It is viable when **load-bounded and observable**, not a full substitute for a reactive HTTP client under massive I/O concurrency.

### 5.2. WebFlux Controllers Return the Publisher Without Subscribing

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public final class InventoryController {
    private final InventoryGateway gateway;

    public InventoryController(InventoryGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/api/items/{sku}")
    public Mono<InventoryItem> item(@PathVariable String sku) {
        return gateway.getItem(sku);
    }
}
```

Spring WebFlux subscribes to the publisher as part of response handling. Do not call `block()`, `subscribe()`, or spawn unmanaged `CompletableFuture`s.

### 5.3. Why fromCallable Beats Mono.just

| Pattern | When Feign Executes | Safe on Event Loop? |
| --- | --- | --- |
| `Mono.just(feign.getItem(sku))` | **Immediately** when the Java argument evaluates | No |
| `Mono.defer(() -> Mono.just(feign.getItem(sku)))` | On subscribe, on default subscribing thread | Insufficient |
| `Mono.fromCallable(() -> feign.getItem(sku))` | On subscribe, on default subscribing thread | Insufficient |
| `Mono.fromCallable(...).subscribeOn(boundedElastic())` | On subscribe, on a blocking worker | **Viable**, with load bounds/timeouts |
| `webClient.get(...).retrieve().bodyToMono(...)` | Network I/O on subscribe via reactive connector | Fits non-blocking model if pipeline stays non-blocking |

Even the right pattern can duplicate POSTs if **subscribed twice** or paired with unguarded `retry`.

## 6. Configuring Feign Client and Timeouts Before Offloading

Never let a blocking call wait indefinitely just because it moved off the event loop. Held worker threads are finite resources too.

### 6.1. Declaring the Feign Client

```java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(
        name = "inventory",
        url = "${clients.inventory.url}")
public interface InventoryFeignClient {

    @GetMapping("/v1/items/{sku}")
    InventoryItem getItem(@PathVariable("sku") String sku);
}
```

In the Spring Boot app, enable Feign client registration per configuration:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(clients = InventoryFeignClient.class)
public class InventoryConsumerApplication {
}
```

In Maven/Gradle, include the Spring Cloud OpenFeign starter using a **Spring Cloud BOM compatible with your Spring Boot line**. Never mix arbitrary versions of Feign core, Spring Cloud, and Boot, as integration, transport, and annotation resolution vary across release trains.

### 6.2. Configuring Per-Client Connect/Read Timeouts

Typical configuration format for Spring Cloud OpenFeign 4.x:

```yaml
clients:
  inventory:
    url: https://inventory.example.test

spring:
  cloud:
    openfeign:
      client:
        config:
          inventory:
            connectTimeout: 2000
            readTimeout: 5000
```

These illustrative values are in **milliseconds** in Feign config. Verify property names, units, and override precedence in your **exact Spring Cloud version**. Two timeouts never establish a **total deadline** across multi-step flows involving token refreshes, retries, and backoff.

### 6.3. Distinguishing Timeout Types

| Limit Type | What It Bounds | Example Operational Failure |
| --- | --- | --- |
| **Connect timeout** | Opening new connection to origin/proxy per transport | Slow/unreachable TCP connect |
| **Read timeout** | Waiting for data while reading response per transport | Origin stalls headers or body |
| **Connection pool lease timeout** | Waiting for pool to supply a connection when using a pooling transport | Pool exhausted by load or leaked responses |
| **Bulkhead queue timeout** | Waiting for entry into a concurrency-capped Feign group | Workload exceeds permitted concurrency |
| **Reactor timeout** | Publisher-level deadline via operator | Caller stops waiting while Feign worker may continue running |
| **Business deadline** | Entire multi-step business operation | Token refresh + GET + POST + polling exceeds SLA |

With Apache HttpClient 5 or OkHttp, connection/pool timeout property locations differ. Never assume `readTimeout=5000` guarantees the entire workflow stops in 5 seconds.

## 7. A Scheduler Is Neither a Connection Pool Nor a Rate Limiter

`Schedulers.boundedElastic()` provides a worker pool suited to isolating blocking work, yet it does not enforce SLA-level downstream call quotas. One shared scheduler can serve **diverse blocking tasks**, allowing one slow upstream to tie up workers and starve unrelated work.

### 7.1. Three Independent Limits

```text
Inbound WebFlux requests
      |
      v
Bulkhead / concurrency gate  ---> overload: reject / bounded queue
      |
      v
boundedElastic or dedicated scheduler ---> bounded worker threads
      |
      v
Feign HTTP transport ---> bounded total / per-route connection pool
      |
      v
Origin API ---> capacity + rate limit + SLA
```

| Component | What It Bounds | Does Not Substitute For |
| --- | --- | --- |
| Bulkhead/semaphore | Concurrent Feign operations admitted | Duration of a single request |
| `boundedElastic` scheduler | Threads/queued tasks per scheduler config | HTTP connection pool or upstream quota |
| Connection pool | Physical sockets/connections leased/reused | Total logical requests when retries occur |
| Rate limiter | Call frequency over time | Requests concurrently pinning sockets |
| Timeouts/deadlines | Wait/execution duration | Idempotency on retries |

**Simply dumping every blocking call onto `boundedElastic` without caps** trades event-loop starvation for **growing worker queues, thread pressure, and saturated pools**.

### 7.2. Bounding Concurrency When Fetching Multiple Items

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Flux<InventoryItem> getMany(java.util.List<String> skus) {
    return Flux.fromIterable(skus)
            .flatMap(sku ->
                    Mono.fromCallable(() -> feign.getItem(sku))
                            .subscribeOn(Schedulers.boundedElastic()),
                    8); // At most 8 concurrent inner subscriptions in this pipeline.
}
```

`flatMap(..., 8)` caps concurrency **within this single pipeline**, not service-wide: 100 concurrent controller requests spawn many such pipelines. To enforce a global cap per upstream, use a shared bulkhead or global concurrency limiter.

If output order must match `skus`, `flatMap` does not preserve order; evaluate `concatMap` or `flatMapSequential` against latency requirements.

### 7.3. Never Block on a Semaphore on the Event Loop

Anti-pattern:

```java
// DO NOT call semaphore.acquire() on the event loop:
// permits.acquire();          // can block
// return gateway.getItem(sku);
```

When guarding Feign with a semaphore, keep blocking acquisitions inside the offloaded worker, or use a non-blocking bulkhead/rate limiter from your resilience library. Enforce bounded queues and **fail-fast rejection** under overload instead of unbounded queueing.

## 8. Isolating a Dedicated Scheduler for an Extra-Slow Downstream

When APIs have vastly different SLAs, sharing one scheduler across all blocking calls causes **noisy-neighbor** contention. An adapter can dedicate a resource-capped scheduler:

```java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

@Component
public final class IsolatedInventoryAdapter {
    private final InventoryFeignClient feign;
    private final Scheduler workers =
            Schedulers.newBoundedElastic(
                    12, 200, "inventory-blocking");

    public IsolatedInventoryAdapter(InventoryFeignClient feign) {
        this.feign = feign;
    }

    public Mono<InventoryItem> find(String sku) {
        return Mono.fromCallable(() -> feign.getItem(sku))
                .subscribeOn(workers);
    }

    @PreDestroy
    public void shutdown() {
        workers.dispose();
    }
}
```

This example sets at most 12 backing threads and a bounded task queue per scheduler API. Numbers `200` and `12` are illustrative only, **not default recommendations**. Reactor's internal worker/queue mechanics can be nuanced; do not compute total queue capacity by naive multiplication—verify exact semantics and metrics on your active Reactor version.

When a scheduler saturates, tasks reject with an exception. Classify this as **local overload**, never fabricating an upstream HTTP 503 when no HTTP response arrived. During shutdown, stop accepting work, drain gracefully, and dispose the scheduler under clear ownership; never instantiate a new scheduler per HTTP request.

**Cost tradeoff:** creating a dedicated scheduler per downstream increases overall thread and queue memory overhead. Isolate only where measurable contention justifies the resource budget.

## 9. Retries with Feign and Reactor: Counting Attempts Across Layers

Spring Cloud OpenFeign, Feign core, Spring Retry/Resilience4j, Reactor, gateways, and service meshes can each have retry logic. **Never assume an error retries at most once in a single layer.**

### 9.1. Verify Spring Cloud OpenFeign Defaults Explicitly

In standard Spring Cloud OpenFeign lines, the framework provides `Retryer.NEVER_RETRY` by default to override Feign core's built-in retries. **Never infer from Feign core that your Spring Cloud app retries I/O automatically.** If custom `Retryer`s, circuit breakers, or wrappers exist, inspect beans/configs and measure actual attempt counts.

A request can be resent due to:

- Custom Feign `Retryer` or transport/gateway.
- Resilience4j/Spring Retry wrapping the method.
- Reactor `retryWhen` **resubscribing** to `Mono.fromCallable(...)`.
- API gateway or service mesh retries.
- Auth challenges/redirects issuing follow-up calls per client/transport.

### 9.2. Reactor Retries Re-Invoke Feign Calls

```java
Mono<InventoryItem> call = Mono.fromCallable(
        () -> feign.getItem("P-42"))
        .subscribeOn(Schedulers.boundedElastic())
        .retry(2);
```

`retry(2)` can trigger **three Feign method invocations**: one initial attempt plus two retries. It does not "re-read cached data"; each resubscription re-executes the callable.

Never put unfiltered `retry(2)` in production: it will retry HTTP `400`/`401`/`403`, schema failures, and unsafe POSTs.

### 9.3. Bounded Retries for GET and Transient Statuses

```java
import feign.FeignException;
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.util.retry.Retry;

public Mono<InventoryItem> lookupWithLimitedRetry(String sku) {
    return Mono.fromCallable(() -> feign.getItem(sku))
            .subscribeOn(Schedulers.boundedElastic())
            .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                    .filter(error -> {
                        if (error instanceof FeignException e) {
                            return e.status() == 429 || e.status() == 503;
                        }
                        return false;
                    }))
            .timeout(Duration.ofSeconds(8));
}
```

**Limitations of this snippet:** it ignores `Retry-After`, does not separate large-body/transport resets, ignores gateway-level attempts, and omits circuit breakers/rate limiters. `Mono.timeout` does not guarantee immediate cancellation of a Feign I/O call already running on a worker; configure **real timeouts on the Feign transport** and keep retries inside the total deadline.

### 9.4. POST and Unknown Outcomes

Suppose `inventoryFeign.reserve(...)` sends a POST:

```http
POST /v1/reservations HTTP/1.1
Content-Type: application/json
Idempotency-Key: operation-42

{"sku":"P-42","quantity":2}
```

Origin creates the reservation, then TCP resets before the response returns. The client throws an exception, **leaving it unknown whether the reservation exists**. If `retryWhen` or a custom `Retryer` retries using a **new idempotency key**, the server can create a second reservation.

Principles:

1. The server must **actually support** `Idempotency-Key` with explicit retention and conflict rules.
2. One logical operation keeps the **same key** across attempts; never generate a fresh key per retry.
3. Retry only when allowed by contract, within attempt caps and deadlines.
4. For unknown outcomes, prefer checking operation/reservation status or reconciling.
5. Never treat Reactor's `timeout()` error as proof the server did not process the request.

## 10. Cancellation: Cancelling Mono May Not Stop the Feign Call Immediately

`Mono.fromCallable(...).subscribeOn(...)` can be cancelled when a caller disconnects, `timeout` fires, or a subscriber calls `dispose()`. However, a Feign call blocked inside synchronous network I/O may not stop the instant the reactive subscription cancels.

```mermaid
sequenceDiagram
    participant C as Caller
    participant M as Mono / Reactor
    participant W as Blocking worker
    participant U as Upstream
    C->>M: Subscribe
    M->>W: Schedule feign.getItem()
    W->>U: GET /v1/items/P-42
    Note over W,U: Worker awaits upstream
    C->>M: Cancel / timeout
    M-->>C: Complete/error publisher to caller
    Note over W,U: Feign I/O may keep running<br/>until transport timeout / abort
    U-->>W: Late response / socket reset
```

Some scheduler/transport combinations react to thread interruption, yet **never build business safety guarantees assuming an interrupt instantaneously aborts remote operations**. Ensure:

- Real connect/read timeouts on Feign/transport.
- Total business deadlines and clear cancellation policies.
- Bounded connection pools with proper resource release.
- Separation of late responses from business outcome state.
- Load tests covering resets, slow bodies, and mid-flight cancellations.

### 10.1. Cancellation Is Not Rollback

Once a server accepts a POST, cancelling a Reactor callback cannot roll back server state. Use cancellation endpoints, idempotency, or sagas/reconciliation per contract. **Never treat reactive cancellation as a distributed transaction boundary.**

## 11. Authentication, Headers, and Context Across Thread Switches

OpenFeign commonly uses `RequestInterceptor` to attach bearer tokens, correlation IDs, or custom headers. When calling from WebFlux, avoid blindly reading `ThreadLocal` state because execution switches onto `boundedElastic` workers.

### 11.1. The ThreadLocal / MDC Problem

```java
// Anti-pattern when running on a worker without context propagation:
RequestInterceptor interceptor = template -> {
    String token = SecurityContextHolder.getContext()
            .getAuthentication().getCredentials().toString();
    template.header("Authorization", "Bearer " + token);
};
```

This assumes `SecurityContextHolder` on the worker matches the reactive request, and risks null pointers or leaking non-bearer credentials. Never log tokens or blindly forward `Authentication.getCredentials()` across the wire.

In WebFlux, the security principal typically lives in **Reactor Context**, not a `ThreadLocal` carried onto every worker. Tracing and MDC likewise require context propagation configured for your tooling and version.

### 11.2. Passing Required Context via Explicit Parameters

A clear gateway pattern resolves the token in the reactive pipeline and passes it as a Feign parameter:

```java
@FeignClient(name = "inventory", url = "${clients.inventory.url}")
interface InventoryFeignClient {
    @GetMapping("/v1/items/{sku}")
    InventoryItem getItem(
            @PathVariable("sku") String sku,
            @RequestHeader("Authorization") String authorization,
            @RequestHeader("X-Correlation-ID") String correlationId);
}
```

Illustrative reactive gateway:

```java
public Mono<InventoryItem> getItem(
        String sku, Mono<String> accessToken, String correlationId) {
    return accessToken.flatMap(token ->
            Mono.fromCallable(() -> feign.getItem(
                            sku, "Bearer " + token, correlationId))
                    .subscribeOn(Schedulers.boundedElastic()));
}
```

This assumes `accessToken` is a safe reactive source scoped to the right principal and audience. Never pass user A's token for user B, store a static `Authorization` header on a shared Feign client, or send credentials to untrusted dynamic hosts.

### 11.3. Separating Token Refresh from Recursive Feign Callbacks

If an access token expires and upstream returns 401, never invoke a refresh endpoint in a way that triggers **infinite Feign interceptor recursion**. When refresh-and-retry is implemented:

- Cap maximum refreshes and follow-ups per logical call.
- If the refreshed token equals the prior token or fails with 401 again, stop.
- Synchronize refreshes per principal to avoid refresh storms.
- Enforce timeouts/cooldowns on the identity provider and distinguish 401/403/407.
- Never let a `RequestInterceptor` read a `ThreadLocal` emptied by offloading.

**407** indicates proxy authentication, which cannot be resolved by swapping the origin's bearer token. Configure proxy credentials on the transport, separate from API `Authorization`.

## 12. FeignException and Transport Errors Are Not One Error Type

Feign typically throws `FeignException` (or subtypes) for error HTTP statuses under default decoding; transport and retryable exceptions need further classification. If a custom `ErrorDecoder` is configured, **actual exception types will differ**.

| Situation | HTTP Response Received? | Handling Approach |
| --- | --- | --- |
| `404 Not Found` | Yes | Map to `ItemNotFound` if contract specifies |
| `401 Unauthorized` | Yes | Inspect token/challenge; bounded refresh |
| `403 Forbidden` | Yes | Verify permissions/tenant/scope |
| `409`/`412` | Yes | Domain conflict/precondition |
| `429 Too Many Requests` | Yes | Rate-limit; optionally parse `Retry-After` |
| `503 Service Unavailable` | Yes | Conditional retry if deadline and idempotency allow |
| DNS/TCP connect error | No origin HTTP response | Classify as transport; never fake 500 |
| TLS handshake/certificate failure | No origin HTTP response | Fix trust/policy; never disable verification |
| Body reset mid-stream | Headers may or may not have arrived | Never return partial DTO; close/exhaust resources |
| Timeout after POST | Side effects unknown | **Outcome unknown**; idempotency/reconcile |

### 12.1. An Adapter Mapping HTTP and Transport Errors

```java
import feign.FeignException;
import feign.RetryableException;

public InventoryItem load(String sku) {
    try {
        return feign.getItem(sku);
    } catch (FeignException.NotFound ex) {
        throw new InventoryNotFoundException(sku, ex);
    } catch (FeignException e) {
        throw new InventoryUpstreamHttpException(
                e.status(), exSafeMessage(e), e);
    } catch (RuntimeException e) {
        // Other transport failures depend on client, custom decoder,
        // circuit breaker, and version. Never turn into HTTP 500.
        throw new InventoryTransportException(e);
    }
}
```

`InventoryNotFoundException`, `InventoryUpstreamHttpException`, `InventoryTransportException`, and `exSafeMessage(...)` are **application-defined**, not Spring Cloud classes. In production, avoid catching every `RuntimeException` as "transport" if it might be a Java bug (`NullPointerException`, `IllegalArgumentException`). Narrow catches to specific transport/decoder exceptions while preserving root causes for operations.

**Classification note:** `RetryableException` represents potentially retryable failures, spanning I/O or status cases; inspect the exception hierarchy and `status()`. Custom `ErrorDecoder`s can map 404/429/503 straight to domain types inside Feign.

### 12.2. Never Swallow Errors Inside Mono

Anti-pattern:

```java
// AVOID:
return Mono.fromCallable(() -> feign.getItem(sku))
        .subscribeOn(Schedulers.boundedElastic())
        .onErrorResume(error -> Mono.empty());
```

This turns timeouts, 401, 403, 503, and broken JSON into "item absent." Callers cannot detect outages and may persist corrupted business decisions. Use `onErrorResume` only conditionally—for instance, mapping 404 to `Optional.empty()` per explicit contract—while preserving error metrics.

## 13. Do Not Ignore Response Entities and Connection Managers

Even when offloaded, a Feign call uses real **HTTP connections**. Pool/connection-manager config and body lifecycle dictate whether sockets can be reused.

### 13.1. Swapping Transport Leaves Blocking Semantics Intact

| Underlying HTTP Client | Settings to Configure | What Does Not Change |
| --- | --- | --- |
| Default client | Connections/timeouts/proxies per implementation | Feign caller still blocks |
| Apache HttpClient 5 | Total/per-route pools, connect/read/lease timeouts, TTL, idle eviction, manager lifecycle | Feign proxy methods remain synchronous |
| OkHttp | `ConnectionPool`, dispatcher, connect/read/write/call timeouts, response body lifecycle | Synchronous Feign calls still wait |
| Custom Transport/LoadBalancer | Routing, retries, SSL, cancellation, metrics | No automatic backpressure/reactive contract |

Never assume "using OkHttp makes Feign non-blocking": OkHttp offers a separate async API, whereas **standard Spring Cloud OpenFeign invokes transport synchronously per Feign method signature**.

### 13.2. Enlarging the Pool Does Not Fix Event-Loop Blocking

Suppose a connection pool has 100 connections while a WebFlux event loop calls Feign directly and stalls 2 seconds. Raising `maxConnTotal` from 100 to 500 will not unblock the event loop; the bottleneck is **thread placement**, not pool size. Conversely, offloading all calls to `boundedElastic` against a 2-connections/route pool stalls workers waiting on **connection leases**. Configure both properly.

### 13.3. Streaming and Large Bodies

A Feign method returning `byte[]` for a multi-GB file can exhaust heap even on a worker thread. When streaming is necessary:

- Choose response types/decoders supporting safe streaming in your Feign version.
- Ensure response/body streams are **closed** under clear scope ownership.
- Enforce byte limits, time budgets, disk quotas, and error cleanup for temp files.
- Never return a stream backed by a closed response to a caller to read later.
- Avoid letting slow downloads monopolize workers and connections; isolate concurrency for large transfers.

For genuine non-blocking streaming with backpressure, prefer `WebClient` with suitable codecs/connectors rather than wrapping Feign in `Mono`.

## 14. Context Propagation and Observability

In a traced system, a request traverses:

```text
Inbound WebFlux request (traceparent)
  -> Reactor Context / Security context
  -> boundedElastic worker
  -> Feign RequestInterceptor
  -> X-Correlation-ID / W3C traceparent
  -> proxy/gateway
  -> inventory service
```

Without context propagation across thread switches, logs drop trace IDs or Feign interceptors fail to read principals. **Never work around this with a globally shared `ThreadLocal`**, as that mixes users and tenants.

### 14.1. Signals to Record

| Metric/Event | Meaning |
| --- | --- |
| `http.client.requests` per downstream/route template | Total requests, statuses, latency |
| Feign invocation count | Calls to Java proxy methods |
| Underlying HTTP attempts | Includes retries/redirects/auth challenges |
| Worker scheduler active/queued/rejected | Spots offload saturation |
| Pool leased/available/pending | Spots connection contention |
| Feign connect/read timeout count | Distinguishes network faults from overload |
| Circuit breaker/bulkhead rejections | Spots local overload |
| Retry attempts / logical operation | Detects retry amplification |
| Final business outcome | Separates 202 response from completed job |

Never put access tokens, refresh tokens, cookies, PII-bearing raw URLs, or per-request correlation IDs into **metric labels**. Never enable full Feign logging carelessly in production: headers and bodies may carry credentials or sensitive data.

### 14.2. Observing Where Feign Executes

In test/staging environments, redacted debug logging can help:

```java
String thread = Thread.currentThread().getName();
log.debug("inventory client invocation on threadCategory={}",
        thread.startsWith("boundedElastic") ? "blocking-worker"
                : "other");
```

Avoid basing production logic on thread names. Where permitted, inspect stack traces during upstream slowdowns: seeing `Feign client → socket read → reactor eventloop` warrants immediate investigation.

## 15. Testing Proper Thread Offload Without Just Mocking Mono

To prove a WebFlux caller does not block event loops with Feign, tests must **count requests on a real HTTP server** and observe the thread **before Feign executes**. `Mockito.when(feign.getItem(...)).thenReturn(...)` proves nothing about network blocking, timeouts, or HTTP mapping.

### 15.1. Unit Testing Reactor Thread Placement

This JUnit + Reactor test needs no HTTP server; it tests the **scheduler bridge**:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class BlockingBridgeThreadTest {

    @Test
    void callableRunsOnWorkerInsteadOfTestThread() {
        Thread caller = Thread.currentThread();
        AtomicReference<Thread> ranOn = new AtomicReference<>();

        Mono<String> call = Mono.fromCallable(() -> {
                    ranOn.set(Thread.currentThread());
                    return "ok";
                })
                .subscribeOn(Schedulers.boundedElastic());

        assertNull(ranOn.get()); // Not subscribed -> has not run.
        StepVerifier.create(call)
                .expectNext("ok")
                .expectComplete()
                .verify(Duration.ofSeconds(3));

        assertNotNull(ranOn.get());
        assertNotEquals(caller, ranOn.get());
    }
}
```

**What this test proves:** the callable executes lazily upon subscription and runs off the test thread. **What it does not prove:** that a real servlet/WebFlux event loop stays unblocked, or that Feign hits the right URL, pool, TLS, or timeouts. Add HTTP-layer and load integration tests for those.

### 15.2. Contract Test Against a Local HTTP Server

A Spring Cloud Feign integration test should:

1. Boot a Spring context with `@EnableFeignClients(clients = InventoryFeignClient.class)`.
2. Inject `clients.inventory.url` via `@DynamicPropertySource` pointing to a loopback HTTP server started before the context.
3. Have the server record **method, raw path/query, `Authorization`/correlation headers, and request count**.
4. Intentionally delay 200–500 ms to simulate slow upstreams.
5. Invoke Feign through `Mono.fromCallable(...).subscribeOn(boundedElastic())` and verify via `StepVerifier`.
6. Assert 0 server requests before subscription, 1 after subscription, and 2 across two subscriptions.
7. Confirm the callable executed on a worker, not an event-loop thread.
8. Set timeouts on both the Feign client and test assertions to prevent hung CI jobs.

This Java 17+ example pairs a loopback HTTP server with a Spring Boot test. `InventoryFeignClient` and its DTO come from earlier examples; Spring Boot test configuration uses standard annotations:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.cloud.openfeign.EnableFeignClients;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

@SpringBootTest(
        classes = FeignWireTest.FeignTestConfig.class,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class FeignWireTest {
    private static final AtomicInteger CALLS = new AtomicInteger();
    private static final HttpServer SERVER = startServer();

    static HttpServer startServer() {
        try {
            HttpServer server = HttpServer.create(
                    new InetSocketAddress("127.0.0.1", 0), 0);
            server.createContext("/v1/items/P-42", exchange -> {
                CALLS.incrementAndGet();
                byte[] payload =
                        "{\"sku\":\"P-42\",\"available\":12}"
                        .getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders()
                        .set("Content-Type", "application/json");
                exchange.sendResponseHeaders(200, payload.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(payload);
                }
            });
            server.start();
            return server;
        } catch (IOException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("clients.inventory.url", () ->
                "http://127.0.0.1:" + SERVER.getAddress().getPort());
        registry.add(
                "spring.cloud.openfeign.client.config.inventory.connectTimeout",
                () -> "1000");
        registry.add(
                "spring.cloud.openfeign.client.config.inventory.readTimeout",
                () -> "2000");
    }

    @TestConfiguration
    @EnableAutoConfiguration
    @EnableFeignClients(clients = InventoryFeignClient.class)
    static class FeignTestConfig {}

    @Autowired
    InventoryFeignClient feign;

    @Test
    void defersFeignCallUntilSubscription() {
        Mono<InventoryItem> call =
                Mono.fromCallable(() -> feign.getItem("P-42"))
                        .subscribeOn(Schedulers.boundedElastic());

        assertEquals(0, CALLS.get());
        StepVerifier.create(call)
                .assertNext(item ->
                        assertEquals("P-42", item.sku()))
                .verifyComplete();
        assertEquals(1, CALLS.get());
    }

    @AfterAll
    static void stopServer() {
        SERVER.stop(0);
    }
}
```

Example assumed DTO:

```java
// Place record in an appropriate Java file.
public record InventoryItem(String sku, int available) {}
```

**Test limitations:** requires a compatible Spring Cloud BOM/auto-configuration; `@SpringBootTest` may require extra beans depending on active starters. Plaintext loopback tests do not verify TLS, forward proxies, or production auth. Keep CI tests isolated so `CALLS` is not shared across concurrent tests in the same JVM; never share static servers/counters across tests haphazardly.

### 15.3. Testing HTTP Errors and Transport Exceptions

A test server should expose endpoints for:

```text
/ok             -> 200 application/json
/not-found      -> 404 application/problem+json
/rate-limited   -> 429 Retry-After: 2
/unavailable    -> 503 application/problem+json
/slow-header    -> wait past readTimeout before sending headers
/slow-body      -> send a few bytes, then pause
/reset          -> close socket mid-request/response
/accepted       -> 202 with operation ID
```

Verify `FeignException.status()` on HTTP responses, classify connect/read timeouts separately from HTTP 500, and complete within reasonable test deadlines. When using a custom `ErrorDecoder`, test that exact exception mapping.

## 16. Load Testing: Successful Offload Does Not Guarantee Sufficient Capacity

Suppose upstream p95 = 2 seconds, the adapter receives 500 concurrent requests, and 20 worker slots exist. Even with all Feign calls offloaded, at most 20 calls await upstream concurrently; the rest **queue, reject, or time out** per policy. With a 10-connection per-route pool, actual concurrent wire calls are lower still.

### 16.1. Bottleneck Investigation Example

```text
Inbound concurrency              500
Worker active                      20
Worker queued                     200
Pool max per route                 10
Pool leased                        10
Pool pending                       10
Upstream p95                        2s
HTTP client read timeout            5s
Global request deadline             8s
```

Questions to investigate:

1. Which threads await Feign: event loop, `boundedElastic`, or dedicated workers?
2. Is the worker queue growing? Are rejections or pre-call delays occurring?
3. Are pool leased/pending slots saturated? Workers waiting on pool leases stay occupied too.
4. Is upstream enforcing rate/concurrency limits or emitting 429/503?
5. Are retries amplifying attempts and consuming more workers/connections?
6. When load subsides, do workers and pools drain back to idle with zero leaked responses/streams?

**Raising the worker cap to 500 rarely fixes the root issue.** It can shove 500 concurrent calls at an upstream sized for 20, worsening timeouts and retry storms.

### 16.2. Three Layers of Load Protection

- **Admission control:** bounded rejections/queues before allocating workers.
- **Connection budget:** per-route and total pool sizes aligned with downstream capacity.
- **Deadline + retry budget:** stop requests from queueing, timing out, and retrying beyond caller tolerance.

Enable bulkheads/rate limiters only with well-defined caller error mappings: local rejections should map to a dedicated service error rather than falsely claiming upstream returned 503 when no request was sent.

## 17. Keep Feign, Offload, or Move to WebClient?

No single choice fits every system:

| Situation | Fitting Approach | Rationale |
| --- | --- | --- |
| Pure blocking Spring MVC, moderate traffic | **Keep OpenFeign**, tune timeouts/pools/resilience | Matches programming model; no need for reactive without cause |
| WebFlux with few legacy Feign calls, migration deferred | **Controlled offload** via `boundedElastic`/dedicated worker | Keeps event loop unblocked with minimal churn |
| WebFlux with thousands of concurrent outbound I/O calls | **Evaluate `WebClient`** | Non-blocking transport/backpressure avoids dedicating one worker per waiting call |
| Want declarative interfaces with reactive execution | **Spring HTTP Interface + `WebClientAdapter`** | Keeps interface contract with a true reactive transport |
| Need typed generated client from OpenAPI | **Evaluate codegen with matching library option** | Judge by spec quality, serializer, transport, and lifecycle |
| Java 21 virtual threads deployed carefully | **Benchmark blocking/virtual-thread model** | Can trim thread costs in some workloads, yet network budgets still apply |

### 17.1. Same Intent, Two Execution Models

**Synchronous OpenFeign:**

```java
InventoryItem item = feign.getItem("P-42");
// Caller thread waits.
```

**Reactive WebClient:**

```java
Mono<InventoryItem> item = webClient.get()
        .uri("/v1/items/{sku}", "P-42")
        .retrieve()
        .bodyToMono(InventoryItem.class);
// Request starts when publisher is subscribed.
```

Calling `item.block()` on an event loop destroys the non-blocking advantage. Putting blocking I/O inside a `WebClient` filter/interceptor still stalls the event loop. **The right API is only half the story; the right scheduler and entire pipeline determine the true execution model.**

### 17.2. Migration Is More Than Swapping @FeignClient for @GetExchange

Verify:

- Error types: `FeignException`, `WebClientResponseException`, and domain exceptions.
- URI encoding, queries/paths/headers, and content negotiation.
- Authentication and context propagation.
- Connect/read/response/workflow timeouts, connection pooling, TLS, and proxies.
- Retries, circuit breakers, fallbacks, attempt counts, and idempotency.
- Response streaming, body size caps, and resource cleanup.
- Tracing/metrics/redaction and fault-injection tests.
- Cold `Mono` semantics: two subscriptions can send two requests.

Swapping annotations blindly can silently drop semantics business logic depended on—especially 202 Accepted, 204 No Content, 401 token refreshes, 429/503 retries, and post-POST resets.

### 17.3. Virtual Threads Are No Exception to the Event-Loop Rule

Java virtual threads let many blocking tasks consume fewer platform threads where suitable. However:

1. Feign still presents a synchronous API; apps still need concurrent-request and pool limits.
2. Never call Feign directly on a Reactor event loop merely because virtual threads exist elsewhere in the runtime.
3. Certain libraries/`synchronized`/native/blocking calls can pin carrier threads or hit limits; profile before rolling out.
4. Timeouts, idempotency, and cancellation semantics do not become automatic.

Evaluate based on **measured execution paths** rather than concluding "enabling Loom means WebFlux no longer worries about blocking."

## 18. Case Studies and Guided Answers

### Case A — Mono.just Spikes Latency Across WebFlux

Controller:

```java
@GetMapping("/api/stock/{sku}")
Mono<InventoryItem> stock(@PathVariable String sku) {
    return Mono.just(feign.getItem(sku));
}
```

Inventory upstream takes 1–3 seconds to respond. Under load, even the health endpoint slows down.

**Question:** Why didn't `Mono` help? What is the least disruptive fix?

**Guidance:** Feign executed eagerly when evaluating the argument to `Mono.just`; on an event loop, it blocked the thread while waiting. Wrap with `Mono.fromCallable(() -> feign.getItem(sku)).subscribeOn(Schedulers.boundedElastic())`, set Feign read/connect timeouts, cap concurrency, and test threads and request counts.

### Case B — Switching to Mono.defer Still Fails

```java
return Mono.defer(() ->
        Mono.just(feign.getItem(sku)));
```

**Question:** The code is lazy now—why does it still stall?

**Guidance:** `defer` postpones work until subscription without changing the execution thread. Subscribing on the event loop runs the supplier there. Offload using `subscribeOn` with `boundedElastic` or switch to a reactive transport.

### Case C — Worker Pool Fills Up, Event Loop Unblocked

After offloading, event loops stay healthy, yet the scheduler queue grows and calls breach deadlines. The Feign per-route pool has 5 connections, and upstream p95 is 2 seconds.

**Guidance:** Offloading fixed **where blocking occurs**, not **capacity**. Measure active/queued workers, leased/pending pool slots, upstream latency, and retries. Add a bulkhead/rate limiter, tune the pool only if downstream can bear it, and enforce bounded rejections/deadlines.

### Case D — Reservation POST Fires Twice

`Mono.fromCallable(() -> feign.reserve(request, key)).retry(1)` runs, and the server creates the reservation before losing the response. The second attempt sends a different key because an interceptor generated a fresh key.

**Guidance:** Retries resubscribe to the Feign call, issuing another POST. Generate **one key per logical operation** before the pipeline, keep it constant across attempts, and retry only when the provider guarantees idempotency; if outcomes remain unknown, query status or reconcile.

### Case E — Authorization Disappears on boundedElastic

A `RequestInterceptor` reads security context from a `ThreadLocal`; after moving to `boundedElastic`, `Authorization` goes out empty and the API returns 401.

**Guidance:** Never rely on unpropagated `ThreadLocal`s. Extract the principal/token from the reactive security context and pass it explicitly into the gateway, or configure and test explicit context propagation. Never set a shared global token.

### Case F — timeout() Fires Yet Server Still Commits

Reactor `timeout(Duration.ofSeconds(1))` triggers while a Feign POST awaits response; 2 seconds later the server records the order.

**Guidance:** Reactor timeout/cancellation stops caller waiting without guaranteeing the server aborts the HTTP transaction. Add real Feign transport timeouts and idempotency/reconciliation; never blindly retry POSTs after timeout.

### Case G — Enabling HTTP/2 or OkHttp on Feign Hoping to Eliminate Blocking

A team swaps Feign's default client for OkHttp while still calling `feign.getItem(sku)` directly inside a WebFlux handler.

**Guidance:** Transport swaps can improve connection reuse, TLS, or multiplexing per config, yet synchronous Feign methods still block callers. You must offload or adopt a truly reactive API.

### Case H — "BlockHound Reported Nothing" Means Zero Blocking

BlockHound is not installed, or tests never hit the Feign-backed endpoints. The team concludes WebFlux is purely non-blocking.

**Guidance:** Absence of warnings does not prove absence of blocking. Exercise real call paths, verify thread placement, inspect thread dumps and latency under intentionally delayed upstreams, enable BlockHound where runtime-compatible, and run HTTP-level integration tests.

## 19. Safe Spring Cloud OpenFeign Deployment Checklist

### Architecture and Execution Model

- [ ] Confirmed `@FeignClient` is a synchronous API; never treat interfaces/annotations as reactive.
- [ ] Distinguished WebFlux event loops from MVC request threads and blocking workers.
- [ ] Never call Feign directly in callbacks/controllers running on event loops.
- [ ] Avoided `Mono.just(feign.call())`, un-offloaded `Mono.defer`, and `map(feign::call)` on wrong schedulers.
- [ ] For bridge patterns, used `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` or a dedicated bounded scheduler.
- [ ] Never call `block()` on event loops; WebFlux controllers return `Mono` for the framework to subscribe.
- [ ] Never call `subscribe()` and also return the same publisher causing duplicate HTTP calls.
- [ ] Defined worker thread counts, queue caps, and overload/rejection policies.

### HTTP Reliability

- [ ] Aligned Spring Cloud BOM with Spring Boot/JDK and configured Feign per the exact release train.
- [ ] Set connect/read timeouts, separate pool lease timeouts, and workflow deadlines.
- [ ] Configured appropriate connection pooling without creating clients/pools per request.
- [ ] Configured TLS, proxies, and proxy 407 auth on transport; never disabled hostname verification.
- [ ] Avoided relying on `Mono.timeout` as a guaranteed abort for active Feign network calls.
- [ ] Configured bulkheads, per-upstream concurrency/rate limits, and bounded queues.
- [ ] Checked `Retryer.NEVER_RETRY` default for your Spring Cloud version and any custom `Retryer`s.
- [ ] Never used blanket `retry(2)`; separated 401/403, 429/503, transport, and JSON errors.
- [ ] Never retried side-effecting POSTs without idempotency/reconciliation; preserved operation keys across attempts.
- [ ] Distinguished HTTP errors from network failures and unknown outcomes.
- [ ] Bounded memory and released streams/connections cleanly on large bodies/streams.

### Security and Observability

- [ ] Propagated tokens, tenant, correlation, and trace contexts accurately across thread switches.
- [ ] Never read principals from unpropagated `ThreadLocal`s.
- [ ] Never stored one user's token on a shared multi-user Feign client.
- [ ] Never logged `Authorization`, `Cookie`, `Proxy-Authorization`, refresh tokens, or sensitive bodies.
- [ ] Measured event-loop latency, worker active/queued/rejected, pool leased/pending, timeouts, and retry counts.
- [ ] Kept raw URLs/tokens/user IDs out of high-cardinality metric labels.

### Testing and Migration

- [ ] Unit tests verify callables are lazy and run on worker threads rather than test/event-loop threads.
- [ ] HTTP integration tests run through real Spring Cloud Feign proxies; mocking Java interfaces is insufficient.
- [ ] Tested slow headers/bodies, resets, 404/401/429/503, timeouts, proxies, TLS, and pool saturation.
- [ ] Verified two subscriptions can issue two Feign calls; never blindly retry POSTs.
- [ ] Contract tests cover raw URIs, headers, statuses, encodings, and DTOs.
- [ ] Evaluated `WebClient`/HTTP Interface `WebClientAdapter` and migration plans when true non-blocking I/O is needed.

**Conclusion:** Spring Cloud OpenFeign provides concise HTTP client declarations well suited to synchronous Spring apps, yet **standard Feign calls remain blocking**. In WebFlux systems, wrapping values in `Mono` does not eliminate blocking; **keep Feign off event loops**, or offload cleanly using bounded schedulers and resource limits. Production reliability demands aligning threads, timeouts, pools, bulkheads, auth, retries/idempotency, cancellation, and real network wire testing.

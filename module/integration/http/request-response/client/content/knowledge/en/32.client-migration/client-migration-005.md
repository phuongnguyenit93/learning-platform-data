# Choosing WebClient for Reactive Needs and Managing Blocking Transitions

> **Chapter:** Client Migration  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service integration, from URI, headers, methods, and responses to authentication, timeouts, retries, and connection management. Practicing JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and testing abnormal network conditions.  
> **Scope:** Deciding when to choose Spring `WebClient` for genuine asynchronous/non-blocking and reactive composition needs; organizing migrations from blocking HTTP clients such as `RestTemplate`, Apache HttpClient Classic, or JDK synchronous `send`; managing the boundary between reactive and blocking code in running applications. Examples reference Java 17+, Spring Framework 6.x, Spring Boot 3.x, Reactor, and Reactor Netty. Specific APIs and configurations must be checked against actual versions.

## 1. Opening Scenario: Switching to WebClient Didn't Make the System Faster

A Spring MVC service uses `RestTemplate` to call three partners. Under rising load, worker thread counts spike and many requests wait on network responses. The engineering team swaps `RestTemplate` for `WebClient`, yet keeps the imperative controller:

```java
OrderDto order = webClient.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderDto.class)
        .block();
```

The application still blocks the worker thread waiting for the result. If `block()` is called inside a Reactor event-loop, it can throw an error or stall the event-loop. If called on a servlet thread, `WebClient` does not magically turn the overall request lifecycle into non-blocking.

Another migration switches the controller to WebFlux yet still calls blocking JDBC/JPA directly inside the reactive chain:

```java
return webClient.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderDto.class)
        .map(order -> jpaRepository.save(toEntity(order)));
```

If that callback executes on an event-loop, the JDBC call can block the event-loop and affect many connections. **Changing the HTTP library does not create a reactive architecture.** `WebClient`'s value comes from composing asynchronous I/O and controlling concurrency, backpressure, and cancellation inside a suitable processing pipeline.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish blocking, asynchronous, and non-blocking I/O; understand what `WebClient` provides.
2. Choose among `RestClient`, `WebClient`, JDK HttpClient, Apache HC5, and virtual threads by workload and architecture.
3. Determine when reactive benefits justify the added complexity.
4. Migrate individual endpoints/clients behind an adapter/facade while keeping contracts stable.
5. Isolate legacy blocking code from the Reactor event-loop.
6. Manage timeouts, cancellation, retries, context, transactions, and error mapping during migration.
7. Design tests/metrics to compare before-and-after behavior.
8. Roll out and roll back incrementally without creating duplicate side effects or losing data.

## 2. Distinguishing Blocking, Async, and Non-Blocking

### 2.1. Blocking I/O

A blocking call typically holds a thread while waiting on the network:

```java
OrderDto order = restTemplate.getForObject(
        "/v1/orders/{id}", OrderDto.class, id);
// The current thread only continues after the response is processed.
```

Simple model:

```text
request arrives
  -> worker thread assigned
  -> send HTTP
  -> thread waits for socket/response
  -> decode response
  -> continue business logic
  -> release worker
```

Blocking is not inherently bad. With moderate traffic, straightforward operations, and sufficient thread capacity, it is readable, easy to debug, integrates naturally with JDBC/JPA, and often has lower operational cost.

### 2.2. Asynchronous I/O

An asynchronous API lets you start an operation and receive the result later via callback or future:

```java
CompletableFuture<HttpResponse<String>> future =
        jdkHttpClient.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

future.thenApply(HttpResponse::body)
        .thenAccept(this::process);
```

Asynchronous does not automatically mean all downstream code is non-blocking. Callbacks may run on an executor and perform blocking DB calls; calling `future.get()`/`join()` right after `sendAsync` still blocks the caller.

### 2.3. Non-Blocking I/O

Non-blocking I/O does not park an application thread waiting on each socket operation; an event loop or runtime manages many connections and signals when data arrives. Reactive Streams adds a protocol to signal data, errors, completion, and demand.

```text
subscriber requests data
  -> transport performs I/O asynchronously
  -> response chunks arrive
  -> downstream consumes with demand
  -> request more when ready
```

A reactive pipeline can be non-blocking at the network layer yet blocking inside callbacks. Therefore, inspect the **entire chain**, not just the class name `WebClient`.

### 2.4. Comparison Table

| Model | Thread While Waiting on Network | Composition | Best Fit |
| --- | --- | --- | --- |
| `RestClient`/`RestTemplate` | Typically blocks caller | Imperative | Spring MVC/JDBC apps, straightforward integrations |
| JDK HttpClient `send` | Blocks caller | Imperative | Pure Java, synchronous workflows |
| JDK HttpClient `sendAsync` | Caller need not block | `CompletableFuture` | Async Java APIs not needing Reactor |
| `WebClient` + Reactor Netty | Non-blocking transport by default in common setups | `Mono`/`Flux` | Reactive composition, high-concurrency I/O |
| `WebClient` + blocking calls in chain | Non-blocking transport, callbacks may block | Reactive wrapper | **Wrong if blocking runs on event-loop** |
| Virtual threads + blocking client | Virtual thread parks on blocking I/O | Imperative | High-concurrency blocking tasks with simple code |

`WebClient` can use connectors other than Reactor Netty; "`WebClient`" is a Spring API, while I/O behavior depends on the configured connector. JDK HttpClient also has its own async implementation; not every async API requires Reactor.

## 3. Deciding Whether to Choose WebClient

### 3.1. Choose WebClient When Reactive Benefits Are Clear

`WebClient` is typically appropriate when:

- The application already uses Spring WebFlux/Reactor end-to-end.
- Multiple outbound calls must be composed concurrently with bounded concurrency.
- Responses require streaming/chunk processing rather than full aggregation.
- Backpressure/cancellation needs to propagate across stages.
- Many concurrent I/O waits exist and platform thread-per-request is a measured bottleneck.
- APIs return `Mono`/`Flux` fitting reactive services/controllers/repositories.
- The team has operational capability for Reactor: context propagation, debugging, metrics, and threading model.

### 3.2. Choose RestClient When the Application Remains Imperative

Spring `RestClient` (Spring Framework 6.1+) is a synchronous fluent HTTP client. It is usually the natural choice for Spring MVC applications using JDBC/JPA and imperative service methods. `RestClient` can use various request factories like JDK HttpClient or Apache HC5 depending on configuration.

You do not need to move to `WebClient` merely because `RestTemplate` is in maintenance mode in Spring's roadmap. `RestTemplate` still exists and continues working in legacy apps; when building new imperative clients on Spring Framework 6.1+, `RestClient` is the synchronous fluent API introduced for that purpose. Check the documentation for your exact Spring version rather than assuming `RestTemplate` was deleted or every old API is deprecated.

### 3.3. Choose JDK HttpClient When Minimizing Framework Coupling

JDK HttpClient fits:

- Java services/libraries without Spring dependencies.
- `send`/`sendAsync` with `CompletableFuture`.
- Direct control over `BodyHandlers`, HTTP/2, executors, and TLS via JDK APIs.
- Integrations with moderate operations or async composition without Reactor.

If you call `sendAsync` and immediately `join()`, callers gain no async benefit.

### 3.4. Consider Virtual Threads Before Going Fully Reactive

On Java 21+, virtual threads can let you keep readable imperative blocking code under high I/O-wait workloads. They do not make JDBC pools, provider quotas, or HTTP connections infinite, do not reduce CPU work, and do not replace admission control. If the main goal is reducing platform-thread pressure in an MVC app, benchmark virtual threads with `RestClient`/an appropriate HTTP client before committing to a broad reactive migration.

### 3.5. Decision Matrix

| Question | If the Answer Is "Yes" | Preferred Direction |
| --- | --- | --- |
| Does the service already use WebFlux and reactive repositories? | Genuine end-to-end reactive | `WebClient` |
| Must large data stream in chunks with backpressure? | Reactive consumer exists | `WebClient` |
| Do multiple outbound I/O calls need async compose/cancel? | Async pipeline is required | `WebClient` or JDK async |
| MVC/JPA app, minimal fan-out, simplicity valued? | Imperative fits well | `RestClient` |
| Want pure Java and `CompletableFuture`? | Reactor not needed | JDK HttpClient |
| Mostly I/O waits, Java 21+, imperative code is an advantage? | Virtual threads may fit | Benchmark virtual threads + blocking client |
| Just want "fewer threads" while downstream stays blocking JDBC? | Not end-to-end reactive | Evaluate virtual threads or isolate blocking |

### 3.6. One Crucial Decision Question

Ask: **If we turn the HTTP call into a `Mono`/`Flux`, can the next stage continue asynchronously/non-blocking?**

- If yes: `WebClient` can lower thread occupancy and improve composition.
- If no, because the very next step calls blocking JDBC/JPA or a legacy SDK, gains may be small; isolate the blocking step or keep an imperative client.
- If you must return a synchronous object to the caller immediately, using `WebClient` followed by `block()` adds complexity without freeing the waiting thread.

### 3.7. Do Not Decide Based on Hello-World Benchmarks

Benchmarking a tiny GET over loopback does not represent production. Compare with real traffic mix, TLS/proxies, response sizes, JSON decoding, DB persistence, retries, concurrency, CPU/memory limits, and provider quotas. Choose based on SLOs and real operational cost.

## 4. What WebClient Is and Is Not

### 4.1. Spring API, Underlying Connector

`WebClient` is Spring WebFlux's fluent reactive HTTP client. Request/response bodies can be represented as `Mono<T>`/`Flux<T>`; actual I/O is handled by a `ClientHttpConnector`. Connectors may include Reactor Netty, Jetty, or other Spring-supported options per version.

```java
WebClient client = WebClient.builder()
        .baseUrl("https://inventory.partner.example")
        .build();

Mono<ItemDto> item = client.get()
        .uri("/v1/items/{id}", "item-42")
        .retrieve()
        .bodyToMono(ItemDto.class);
```

This snippet only builds a **description** of a reactive request; the HTTP call normally starts when the publisher is subscribed to (for instance, a WebFlux controller returns the publisher to the runtime, or a test uses `StepVerifier`). Creating a `Mono` does not mean the request was sent.

### 4.2. Cold Publishers and Per-Subscription Execution

`WebClient` publishers are typically cold: each subscription can trigger a new HTTP exchange. Consider:

```java
Mono<ItemDto> result = client.get()
        .uri("/v1/items/42")
        .retrieve()
        .bodyToMono(ItemDto.class);

result.subscribe(this::cache);
return result;
```

This can trigger **two HTTP requests** because there are two subscriptions. To reuse a result within one pipeline, compose the publisher once; use caching/replay semantics only intentionally with clear lifecycle understanding. Never manually subscribe inside a service and simultaneously return the publisher to the framework.

### 4.3. WebClient Does Not Automatically Make Every Stage Non-Blocking

The following still block:

- JDBC/JPA.
- Filesystem calls.
- Legacy SDKs.
- `block()`/`blockFirst()`/`blockLast()`.
- `Future.get()`/`join()`.
- Synchronous locks/waits or unbounded CPU-heavy loops.

Reactive code must control schedulers and resource boundaries. Dropping `WebClient` into one method does not make controllers/repositories reactive if surrounding layers block.

### 4.4. WebClient Does Not Automatically Solve Capacity

You still need:

- HTTP connection/stream limits.
- Bulkheads and rate limiting.
- Bounded queues.
- Deadlines/timeouts.
- Retry budgets/circuit breakers.
- Response body size limits.
- Observability and cancellation.

Non-blocking I/O allows managing more in-flight I/O with fewer threads on suitable workloads; it does not speed up remote services or raise partner quotas.

## 5. End-to-End Reactive Architecture

### 5.1. Typical Flow

```mermaid
flowchart LR
    A["WebFlux controller"] --> B["Reactive application service"]
    B --> C["WebClient"]
    C --> D["Remote API"]
    B --> E["Reactive repository"]
    E --> F["Reactive database driver"]
    B --> G["Mono/Flux response"]
```

In this model, I/O boundaries return reactive publishers coordinated by the runtime. CPU-bound transforms still require bounds; blocking tasks must be offloaded.

### 5.2. Controller Returning `Mono` Instead of Blocking

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    Mono<OrderView> get(@PathVariable String id) {
        return service.findOrder(id);
    }
}
```

Spring WebFlux subscribes to and consumes the publisher within the request lifecycle. Never call `subscribe()` manually inside a controller; return the publisher so the framework manages completion, errors, and cancellation.

### 5.3. Composing Outbound Calls and Reactive Repositories

```java
public Mono<OrderView> findOrder(String id) {
    return orderRepository.findById(id)
            .flatMap(order ->
                    inventoryClient.findItem(order.itemId())
                            .map(item -> toView(order, item)));
}
```

This assumes `orderRepository` is a reactive repository (e.g., R2DBC) and `inventoryClient` returns `Mono<ItemDto>`. If the repository is actually JPA, this is no longer a non-blocking pipeline; you must isolate JPA or keep the service imperative.

## 6. Boundaries Between Reactive and Blocking Code

### 6.1. What Must Never Run on the Reactor Event-Loop

Never run directly on the event-loop:

- Synchronous JDBC/JPA calls.
- Blocking legacy SOAP/HTTP SDKs.
- `Files.readAllBytes` or slow filesystem I/O.
- `Thread.sleep`, `Future.get`, `CompletableFuture.join`.
- Long locks/waits or unbounded CPU-heavy loops.
- Synchronous calls to message brokers/databases.

Event-loops serve many connections; a single 500 ms blocking callback stalls many concurrent requests. Thread names like `reactor-http-nio-*` are a signal to inspect stack traces, not the sole evidence of a bottleneck.

### 6.2. Isolating Blocking Calls With a Bounded Scheduler

Example using a dedicated scheduler for a legacy repository:

```java
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

Scheduler legacyDbScheduler =
        Schedulers.newBoundedElastic(
                16,       // max threads
                500,      // queued tasks cap per backing thread
                "legacy-db");

Mono<OrderEntity> findBlocking(String id) {
    return Mono.fromCallable(() ->
                    jpaRepository.findById(id)
                            .orElseThrow())
            .subscribeOn(legacyDbScheduler);
}
```

Values `16`/`500` are illustrative and must be sized for the JDBC pool, query time, memory, and workload. Queue capacity semantics in this API depend on the Reactor version; verify exact overloads and settings. On application shutdown, dispose the scheduler:

```java
@PreDestroy
void stopSchedulers() {
    legacyDbScheduler.dispose();
}
```

In Spring, managing schedulers via bean lifecycle is preferable to arbitrary static fields. Place `subscribeOn` close to the blocking source so the source runs on the intended scheduler. Do not wrap the entire reactive pipeline in `boundedElastic`; isolate only the blocking boundary.

### 6.3. `boundedElastic` Is Not a Dumping Ground for Everything

`Schedulers.boundedElastic()` is a general option for isolating occasional blocking operations in Reactor, yet it has capacity/queue limits and version-dependent behavior. Dumping all traffic onto the shared scheduler can grow queues and worsen tail latency. Use dedicated schedulers for critical workloads needing isolation, with concurrency/queue caps and metrics.

### 6.4. Do Not Turn CPU-Heavy Work Into "Blocking I/O"

A heavy CPU calculation does not become non-blocking just by wrapping it in `Mono.fromCallable`. To offload CPU work, pick an appropriate scheduler (typically bounded parallelism) and bound concurrency; never treat `boundedElastic` as an unbounded thread pool.

### 6.5. Servlet Thread Boundary: When Is Blocking Acceptable?

An imperative Spring MVC controller may call `WebClient` and then `.block()` on a servlet worker. That does not necessarily block an event-loop, yet the caller still ties up a servlet thread waiting for the result. If the goal is holding fewer servlet threads, either return publishers via WebFlux or keep the imperative stack and benchmark virtual threads/`RestClient`.

Never call `block()` on a WebFlux event-loop. If an API must return a synchronous object, use `RestClient`/an imperative abstraction at that boundary instead of creating a reactive publisher only to block on every method.

## 7. Transactions and Thread-Bound State During Migration

### 7.1. Imperative Transactions Do Not Cross Reactive Thread Switches

Spring's imperative transaction management typically binds transaction resources to the current thread. Reactive transaction management uses Reactor Context and a reactive transaction manager. Never assume an `@Transactional` JPA method covers an asynchronous chain merely because the code resides in the same method.

Anti-pattern:

```java
@Transactional
public Mono<OrderView> reserve(String id) {
    return webClient.post()
            .uri("/v1/reservations")
            .retrieve()
            .bodyToMono(Reservation.class)
            .map(this::saveWithJpa);
}
```

The transaction interceptor may open and close the transaction around returning the publisher, while the publisher actually executes later. Exact behavior depends on proxies/transaction managers; never assume imperative transactions span reactive subscriptions.

### 7.2. Keep JPA Transactions Inside the Blocking Boundary

```java
Mono<OrderView> saveWithJpa(Reservation reservation) {
    return Mono.fromCallable(() ->
                    transactionTemplate.execute(status -> {
                        OrderEntity entity =
                                jpaRepository.findById(
                                        reservation.orderId())
                                .orElseThrow();
                        entity.markReserved(reservation.id());
                        return toView(jpaRepository.save(entity));
                    }))
            .subscribeOn(legacyDbScheduler);
}
```

`TransactionTemplate` runs the transaction synchronously on the thread executing the callable. This illustrates a boundary; keep transactions short and never span network waits. If you need atomicity across a remote reservation and DB update, design a saga/outbox/idempotency/reconciliation workflow rather than holding a local DB transaction open across HTTP.

### 7.3. Reactive Transactions Require a Reactive Resource Manager

With R2DBC:

```java
return transactionalOperator.transactional(
        orderRepository.findById(id)
                .flatMap(order ->
                        inventoryClient.reserve(order)
                                .flatMap(receipt ->
                                        orderRepository.save(
                                                order.withReceipt(receipt)))));
```

This only illustrates composing a reactive repository with a reactive transaction operator; holding a transaction across a network wait extends duration, holds DB connections longer, and introduces distributed consistency issues. Avoid placing outbound HTTP calls inside long reactive DB transactions if the workflow can split into intent → remote action → finalize.

### 7.4. `ThreadLocal`, MDC, `SecurityContext`, and Tracing

Blocking code often relies on `ThreadLocal`/MDC/`SecurityContextHolder`. Reactive pipelines switch threads across operators; never assume `ThreadLocal` carries over automatically.

- Use Reactor Context for reactive request-scoped metadata.
- Use Spring Security's reactive context integration in WebFlux.
- Enable Micrometer Context Propagation/Observation per Spring Boot version when bridging to `ThreadLocal` APIs.
- Verify tracing context propagates across outbound `WebClient` and blocking schedulers.
- Never store access tokens, PII, or large payloads in MDC/Context.

Test correlation IDs, security principals, and tenant context across scheduler switches; cross-request context leaks are correctness and security bugs.

## 8. Adapters to Prevent Reactive Types from Spreading Across the Codebase

### 8.1. Keep Business Ports Stable

If the current service is imperative, define the interface in business terms:

```java
public interface InventoryGateway {
    Reservation reserve(ReserveCommand command);
    InventoryItem findItem(String itemId);
}
```

Blocking implementation using `RestClient`:

```java
public final class RestInventoryGateway
        implements InventoryGateway {
    private final RestClient client;

    public RestInventoryGateway(RestClient client) {
        this.client = client;
    }

    @Override
    public InventoryItem findItem(String itemId) {
        return client.get()
                .uri("/v1/items/{id}", itemId)
                .retrieve()
                .body(InventoryItem.class);
    }

    @Override
    public Reservation reserve(ReserveCommand command) {
        return client.post()
                .uri("/v1/reservations")
                .body(command)
                .retrieve()
                .body(Reservation.class);
    }
}
```

Reactive implementations should have a separate reactive port when callers are genuinely reactive:

```java
public interface ReactiveInventoryGateway {
    Mono<InventoryItem> findItem(String itemId);
    Mono<Reservation> reserve(ReserveCommand command);
}
```

Do not build a generic interface returning `Object` or raw `Publisher` to hide semantic differences. Blocking and reactive contracts differ in cancellation, error timing, and transaction boundaries; explicit interface names and types help callers choose properly.

### 8.2. Do Not Implement a Blocking Interface via `.block()` Everywhere

An adapter:

```java
public final class BlockingFacade {
    private final ReactiveInventoryGateway reactive;

    public InventoryItem findItem(String id) {
        return reactive.findItem(id).block();
    }
}
```

may be acceptable at an **imperative boundary** on a servlet/platform/virtual thread with an explicit timeout/deadline when the caller is not an event-loop; yet it still blocks. Never expose this facade inside a reactive service or call it from an event-loop.

### 8.3. Choose One Clear Boundary Model

**Model A — imperative service:**

```text
MVC Controller
  -> InventoryGateway (blocking)
      -> RestClient / blocking SDK
  -> JPA transaction
```

**Model B — reactive service:**

```text
WebFlux Controller
  -> ReactiveInventoryGateway (Mono/Flux)
      -> WebClient
  -> R2DBC / reactive dependencies
```

**Model C — bounded hybrid:**

```text
WebFlux Controller
  -> Reactive service
      -> WebClient (non-blocking)
      -> bounded scheduler -> legacy JPA/SDK
```

Model C can help during migration, yet requires separate metrics for blocking scheduler queues, thread capacity, and transaction duration. If most of the workload still blocks, consider keeping the MVC/imperative stack instead of maintaining a complex hybrid.

### 8.4. Facades Must Not Swallow Cancellation

If a reactive caller cancels, the `WebClient` pipeline can cancel the network exchange; however, a blocking JDBC call already running on a worker may not stop right away. Adapters must define cancellation semantics, query timeouts, and cleanup. Never claim end-to-end cancellation simply because the return type is `Mono`.

## 9. Phased Migration

### 9.1. Strangler Migration

```mermaid
flowchart TD
    A["Business service"] --> B["Inventory port"]
    B --> C{"Implementation selected"}
    C --> D["Existing blocking client"]
    C --> E["New WebClient adapter"]
    D --> F["Partner API"]
    E --> F
    G["Metrics / contract tests"] --> B
    H["Feature flag / traffic routing"] --> C
```

Keep one business port and swap implementations per endpoint/traffic class. Do not replace an entire module at once without baselines, test coverage, and a rollback path.

### 9.2. Phase 0 — Inventory the Current State

List:

- Client/library and version.
- Endpoints, methods, request/response sizes.
- Call rates, concurrency, p95/p99, errors/timeouts/retries.
- Auth, TLS, proxy, cookie, and redirect policies.
- Connection pools, executors, timeouts.
- Body handling: aggregate, stream, multipart.
- Callers: MVC, batch, scheduler, event consumer, WebFlux.
- Downstream dependencies: JPA/JDBC, R2DBC, blocking SDKs.

Capture implicit behaviors of interceptors, error handlers, and connectors. Do not just grep for `RestTemplate`; wrappers can hide the real transport.

### 9.3. Phase 1 — Lock Goals and Decisions

Example goal:

```text
Current:
  1,000 concurrent requests
  1,000 servlet worker threads near saturation
  70% time waiting for inventory HTTP response

Target:
  reduce platform thread occupancy
  preserve p99 and business correctness
  bounded outbound concurrency
  no increase in provider 429/503
```

This is an example target, not a promise `WebClient` will achieve it. If the real bottleneck is DB locks, provider quotas, or CPU decoding, changing the HTTP API will not solve it.

### 9.4. Phase 2 — Build Centrally Configured Clients

Create one `WebClient` bean per provider/service alias with:

- Fixed base URL and safe URI construction.
- Service-specific TLS/trust, proxy, and authentication.
- Lifecycle-managed connection provider/pool.
- Connect/response/deadline settings.
- Codec max memory and response body size policy.
- Observation/metrics/tracing.
- Explicit redirect/retry policies.

Never build a new `WebClient` per request. If traffic classes need isolation, create separate clients with explicit resource budgets.

### 9.5. Phase 3 — Migrate a Read-Only Endpoint First

Start with an idempotent GET with small responses and a stable contract. Compare:

- URI, headers, auth/cookies.
- Status/error mapping.
- JSON/null/empty semantics.
- Timeouts/cancellation.
- Retry/redirect behavior.
- Metrics/trace spans.

Do not start with complex payments, uploads, or streaming POSTs before side-effect tests are ready.

### 9.6. Phase 4 — Migrate Writes Under Control

For POST/PUT:

- Stable idempotency key per logical operation.
- Request body repeatability/streaming semantics.
- Response parsing and `UNKNOWN`-outcome handling.
- Never blindly retry on timeout after sending the body.
- Reconciliation/status lookup if supported by the provider.

Keep before/after side-effect semantics identical; an HTTP 200 on the new client does not prove the business result matches the old client.

### 9.7. Phase 5 — Migrate Callers

Switch controller/service layers to reactive only when downstream dependencies can be handled appropriately. If callers remain imperative, keep a blocking gateway and `RestClient`. If `WebClient` is considered inside an MVC app, assess whether any real gain remains if servlet threads still block.

### 9.8. Phase 6 — Traffic-Based Rollout

Use feature flags/route config to shift traffic per traffic class or instance subset. Never dual-send write requests to two clients to compare results, as that creates duplicate side effects. Shadowing applies only to read-only/idempotent requests approved by the provider, with sensitive data stripped and extra load capped.

### 9.9. Phase 7 — Remove the Legacy Path After Stabilization

Delete the old implementation only after:

- 100% of traffic has shifted.
- Metrics/error semantics are stable.
- The rollback window has closed.
- Zero hidden callers remain.
- Operational runbooks are updated.
- Contract/security/performance tests pass.

Keeping the old adapter long-term can also make sense if some callers are imperative and others reactive; avoid forcing a single abstraction to serve both while hiding blocking behavior.

## 10. Controlled WebClient Configuration

### 10.1. Reusing WebClient

```java
@Configuration
class InventoryHttpConfiguration {
    @Bean
    WebClient inventoryWebClient(WebClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.partner.example")
                .defaultHeader("Accept", "application/json")
                .build();
    }
}
```

In Spring Boot, injecting the auto-configured builder retains customizers/Observation per version. Calling `WebClient.builder()` directly can skip customizers, codecs, observations, or connector setup expected by the app. Never assume every builder behaves identically; inspect the actual bean.

### 10.2. Connector and Connection Pool

With Reactor Netty, you can configure `ConnectionProvider`/`HttpClient`:

```java
import java.time.Duration;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider pool = ConnectionProvider.builder("inventory")
        .maxConnections(64)
        .pendingAcquireMaxCount(128)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .maxIdleTime(Duration.ofSeconds(30))
        .build();

HttpClient netty = HttpClient.create(pool)
        .followRedirect(false)
        .responseTimeout(Duration.ofSeconds(3));

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.partner.example")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
```

This illustrates the Reactor Netty API; overloads and defaults depend on the Reactor Netty version. `maxConnections` does not equal max concurrent HTTP/2 streams; pending acquire is a queue that must be bounded. Size capacity across total replicas, provider quotas, and bulkheads. On application shutdown, dispose the connection provider if Spring does not manage its lifecycle automatically.

### 10.3. Do Not Tune the Pool Based Solely on Thread Counts

Pool size need not equal event-loop count or servlet thread count. Size based on remote latency, provider quotas, response body lifetime, HTTP/2 multiplexing, and replica count. An oversized pool can send too many concurrent calls and overload the upstream.

### 10.4. Codecs and Body Limits

`WebClient` codec configuration:

```java
WebClient smallJsonClient = WebClient.builder()
        .codecs(codecs -> codecs.defaultCodecs()
                .maxInMemorySize(512 * 1024))
        .build();
```

`maxInMemorySize` bounds certain codec aggregation paths, not a universal hard cap on all network or decoded bytes. If migration alters auto-decompression or body handlers, test encoded/decoded size budgets and streaming resource cleanup.

### 10.5. Redirects and Auth

Set redirect policy explicitly on the connector. For authenticated partner APIs, typically start with redirects disabled and allow only documented destinations. Do not assume the Spring `WebClient` facade strips all custom auth headers on redirect. Tokens, cookies, tenant headers, and custom API keys must be scoped by destination.

## 11. Error Mapping When Migrating from RestTemplate to WebClient

### 11.1. Differences Between Exception Models

`RestTemplate`/`RestClient` throw exceptions on the synchronous call path; `WebClient` returns a publisher and errors surface upon subscription. Therefore:

- A `try/catch` around `Mono` creation will not catch errors occurring at subscription time.
- `retrieve()` maps 4xx/5xx to a `WebClient` response exception by default per Spring behavior.
- `onStatus` maps response statuses to domain errors.
- Transport errors (DNS, connect, TLS, timeouts) are distinct from HTTP statuses.
- Cancellation is not necessarily an error signal.

### 11.2. Mapping Statuses to Domain Exceptions

```java
Mono<InventoryItem> findItem(String id) {
    return webClient.get()
            .uri("/v1/items/{id}", id)
            .retrieve()
            .onStatus(status -> status.value() == 404,
                    response -> Mono.error(
                            new ItemNotFoundException(id)))
            .onStatus(status -> status.is5xxServerError(),
                    response -> response.createException()
                            .map(InventoryUnavailableException::new))
            .bodyToMono(InventoryItem.class);
}
```

This example shows status-based mapping; production must bound error-body size, avoid logging raw bodies, distinguish 429/503/504, and avoid mapping all 5xx to the same retryable error when contracts differ.

### 11.3. `exchangeToMono` When Status/Body Control Is Needed

```java
Mono<InventoryItem> findItem(String id) {
    return webClient.get()
            .uri("/v1/items/{id}", id)
            .exchangeToMono(response -> {
                if (response.statusCode().is2xxSuccessful()) {
                    return response.bodyToMono(InventoryItem.class);
                }
                if (response.statusCode().value() == 404) {
                    return response.releaseBody()
                            .then(Mono.error(
                                    new ItemNotFoundException(id)));
                }
                return response.createException()
                        .flatMap(Mono::error);
            });
}
```

This code shows status branches; error bodies still need proper size budgets/contracts. `exchangeToMono` manages body release according to the returned publisher's lifecycle in Spring's API; if consuming raw `DataBuffer`/streams directly, ownership responsibilities differ. Never leak `ClientResponse` outside the callback to consume its body after the callback completes.

### 11.4. Transport Errors Have No HTTP Status

Examples:

| Failure | HTTP Status Present? | Suggested Mapping |
| --- | --- | --- |
| DNS resolution | No | `DependencyConnectFailure` |
| TCP connect refused/timeout | No | `DependencyConnectFailure` |
| TLS certificate/handshake | No | `DependencyTlsFailure` |
| Pool acquire timeout | No | `LocalCapacityFailure` |
| Response timeout | Headers may not have arrived | `DependencyTimeout` |
| HTTP 429/503 | Yes | `RateLimited`/`DependencyUnavailable` |
| JSON decode error | Possibly 2xx | `DependencyContractFailure` |
| Body size limit | Possibly 2xx | `DependencyResponseTooLarge` |
| Cancel | Not necessarily | Propagate cancellation |

Never turn a local pool acquire timeout into "provider returned 503." Accurate status and error origin keep metrics, retries, and incident runbooks sound.

### 11.5. Never Catch Errors at Publisher Construction Time

Anti-pattern:

```java
try {
    return webClient.get().uri("/v1/items/42")
            .retrieve().bodyToMono(InventoryItem.class);
} catch (RuntimeException ex) {
    return Mono.error(new InventoryUnavailableException(ex));
}
```

Most transport/decoding errors happen after subscription and bypass this `try/catch`. Use `onErrorMap`/`onErrorResume` for specific error types in the pipeline, or handle them in a controller/global reactive exception handler. Never catch all `Throwable`s and turn them into an empty response.

### 11.6. Preserving Null/Empty Semantics

Blocking clients may return `null` on 204/no body depending on the API; reactive clients represent absence with `Mono.empty()` or response status semantics. `Mono<Void>` completion also differs from an empty DTO. Migration must specify:

- Is 204 a success?
- Is 404 an empty result or domain not-found?
- Is an empty body on 200 valid?
- How does JSON `null` differ from a missing body?
- Is an empty `Flux` an empty collection or not-found?

Write contract tests for these cases; do not let migration change business behavior silently.

## 12. Timeouts, Deadlines, and Cancellation

### 12.1. A Single Timeout Does Not Cover Every Stage

Specify clearly:

- Queue/admission wait.
- Connection pool acquire.
- TCP connect/TLS.
- Response headers.
- Body idle/read.
- Decode/processing.
- Overall business deadline.

Timeouts across connectors have varying semantics; do not call `responseTimeout` a total request deadline if it only measures waiting for responses or read inactivity per implementation.

### 12.2. Reactor Timeout on a `Mono`

```java
Mono<ItemDto> item = webClient.get()
        .uri("/v1/items/{id}", id)
        .retrieve()
        .bodyToMono(ItemDto.class)
        .timeout(Duration.ofSeconds(3));
```

This is a timeout at the reactive publisher boundary. On a `Mono`, `timeout` generally bounds total duration until a terminal signal; on a `Flux`, `timeout(Duration)` by default usually bounds gaps between signals rather than necessarily the entire stream duration. If an absolute stream deadline is needed, build and test an explicit deadline.

### 12.3. A Timeout Does Not Prove the Remote Did Not Process It

Client cancellation/timeout after sending a POST body can occur after the provider committed the side effect. Migration must not switch to unconditional auto-retries. Keep idempotency keys, operation IDs, status lookups, and reconciliation per contract.

### 12.4. Cancellation Propagates to Transport

When a caller cancels a subscription:

- `WebClient` can cancel the underlying exchange per connector semantics.
- Response bodies/`DataBuffer`s must be released.
- Pool/stream capacity must be returned.
- Blocking tasks already running may not halt immediately.
- The remote server may still process a received request.

Test cancellation at the wire level; do not only assert the Reactor subscriber received a cancel signal.

### 12.5. Do Not Use `block(Duration)` as the Overall Business Workflow Deadline

`block(Duration)` caps how long the caller waits at the boundary, yet underlying operation/cancellation/resource semantics must be verified. With retries, fan-out, or DB writes, the full business operation can run longer. Pass the remaining deadline through stages rather than resetting a full timeout on each call.

## 13. Concurrency, Fan-Out, and Backpressure

### 13.1. Parallel Calls Are Not Free

Suppose an order must call 10 partner endpoints:

```java
Mono<List<ItemDto>> items = Flux.fromIterable(itemIds)
        .flatMap(this::findItem)
        .collectList();
```

`flatMap` can subscribe to many inner publishers concurrently. Default overloads and semantics vary by operator; do not assume default concurrency is safe for the provider. Set an explicit bound:

```java
Mono<List<ItemDto>> items = Flux.fromIterable(itemIds)
        .flatMap(this::findItem, 8)
        .collectList();
```

Concurrency `8` is illustrative. Also enforce max item count, deadlines, and cancellation. `collectList()` still accumulates all results on the heap; if the list can grow large, process as a stream/batch.

### 13.2. `flatMap`, `concatMap`, and `flatMapSequential`

| Operator | Behavior | When to Use |
| --- | --- | --- |
| `flatMap` | Inner publishers may run concurrently; emits in completion order | Independent calls, ordering not needed |
| `concatMap` | Subscribes to inner publishers sequentially | Ordering/serializing side effects needed |
| `flatMapSequential` | Runs concurrently yet emits in source order | Want parallel work while preserving output order |

Preserving output order does not serialize remote side effects. For writes, idempotency and provider ordering semantics remain necessary.

### 13.3. Backpressure Only Works If Downstream Respects Demand

Reactive Streams propagates demand upstream from downstream; operators like `onBackpressureBuffer` introduce queues. Unbounded buffers turn backpressure into memory growth. If downstream writes to a blocking DB, the event-loop can stall. If downstream is too slow, streams hold HTTP connections longer.

### 13.4. Bounding In-Flight Operations

Beyond `flatMap(concurrency)`, you may need:

- Bulkhead permits per provider/traffic class.
- Shared rate limiters per API key/quota.
- Max active downloads/uploads.
- Bounded queues with explicit rejection/deferral.
- Overall deadlines.

`flatMap(concurrency)` bounds concurrency within one subscription, not **global concurrency** across hundreds of incoming requests. Use shared bulkheads/rate limiters for provider-wide caps.

### 13.5. Little's Law for Initial Concurrency Estimates

In a steady-state system:

\[
L = \lambda W
\]

If a provider handles 200 calls/s with a mean service time of 100 ms:

\[
L = 200 \times 0.1 = 20
\]

Roughly 20 in-flight requests on average. This is not max pool sizing; account for headroom, tail latency, bursts, retries, per-pod replicas, and provider limits. Use load tests to determine caps.

### 13.6. Streaming and Downstream Demand

A `Flux<DataBuffer>` can cut aggregate heap if consumers write/parse chunk by chunk. However, if consumers are slow, connections/streams stay open longer; if code calls `collectList()` or buffers unboundedly, the memory benefit disappears. Monitor active stream counts, bytes/s, buffer queues, and body completion.

## 14. Retries, Redirects, and Idempotency During Migration

### 14.1. Do Not Add Retries Just Because Reactive Has `retryWhen`

A retry operator resubscribes upstream; with `WebClient` cold publishers, that normally sends a new HTTP request. If the method is POST and the provider processed the first attempt, retrying creates duplicate side effects.

### 14.2. Conditional Retries

Retry only when:

- The failure class is retryable per contract (e.g., connect error/503).
- The method/operation is idempotent or the provider enforces an idempotency key.
- Remaining deadline and retry budget remain.
- Exponential backoff + jitter or `Retry-After` is applied.
- Local policy/security errors, invalid payloads, and 403s are excluded.

### 14.3. Bounded Retry Example for GET

```java
import java.time.Duration;
import reactor.util.retry.Retry;

Mono<ItemDto> findItem(String id) {
    return webClient.get()
            .uri("/v1/items/{id}", id)
            .retrieve()
            .bodyToMono(ItemDto.class)
            .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                    .maxBackoff(Duration.ofSeconds(1))
                    .jitter(0.5)
                    .filter(this::isRetryable));
}
```

This is an illustrative example for an idempotent GET. `isRetryable` must exclude auth/codec/size/contract/security errors; retries must also obey quotas and global budgets. `Retry.backoff(2, ...)` means up to two retries after the initial attempt per the Reactor Retry API, not two total attempts.

### 14.4. Redirects Are Not Retries

A redirect follows a `Location` response; a retry resends an operation after a retryable error/response. Migration must check both:

- Redirect auto-follow disabled/enabled and credential stripping.
- 301/302/303/307/308 method/body semantics.
- Retry attempts and total deadlines.
- Request body repeatability.
- Cross-origin authorization/token audience.

Never wrap a retry operator around an auto-following client without understanding actual network hops.

### 14.5. POST With Idempotency Key

```java
Mono<Reservation> reserve(ReserveCommand command, String key) {
    return webClient.post()
            .uri("/v1/reservations")
            .header("Idempotency-Key", key)
            .bodyValue(command)
            .retrieve()
            .bodyToMono(Reservation.class);
}
```

The key must represent one stable logical operation across retries/restarts; never generate a fresh key per subscription. If the publisher could be subscribed to twice, the same body/key may send two requests; enforce single subscription or explicit idempotency contracts.

### 14.6. Avoid Multi-Layer Retries Simultaneously

If `WebClient` retries 3 times, the gateway retries 2 times, and the caller retries 3 times, worst-case network attempts multiply. Document retry ownership, total budgets, and attempts per logical operation; only one layer should own primary retries, or budgets must coordinate.

## 15. Request/Response Body Semantics During Migration

### 15.1. Aggregation vs. Streaming

`RestClient` can return synchronous DTOs/`byte[]`; `WebClient` can return a `Mono` DTO or `Flux` stream. During migration, verify:

- Where is the response body aggregated?
- Are decoded size limits enforced?
- Are charset/`Content-Encoding`/`Content-Type` handled identically?
- Are error bodies consumed/released?
- Who owns streaming response lifetimes?
- Does cancellation close the stream and return pool capacity?

### 15.2. Do Not Turn a Response Into a `Flux` Only to Aggregate It

Anti-pattern:

```java
Mono<List<ItemDto>> all = webClient.get()
        .uri("/v1/items")
        .retrieve()
        .bodyToFlux(ItemDto.class)
        .collectList();
```

This still holds every item in memory. When an endpoint returns a large JSON array, streaming depends on codec/format and token boundaries; a JSON array can be decoded into streamed elements with the right codec, yet total record count/bytes still need a cap. Pagination or NDJSON generally offers clearer boundaries.

### 15.3. Request Body Repeatability

`bodyValue(dto)` usually serializes from the object when the request is built/subscribed; body publishers differ in replayability semantics. For `InputStream`, file streams, or custom `BodyInserter`s, verify whether they can be re-read on retries/redirects. Never assume reactive bodies are always replayable.

### 15.4. Multipart and Uploads

`WebClient` multipart can use `BodyInserters.fromMultipartData(...)`, yet file parts should stream from lifecycle-managed resources. Bound per-file/total bytes, upload concurrency, and temp disk space. Never load huge files into `byte[]` just to use the reactive API.

### 15.5. Error Bodies and `DataBuffer`

When using `onStatus`/`exchangeToMono`, error responses also require bounded parsing. Never read unbounded error bodies or abandon bodies without releasing per the API contract. When handling raw `DataBuffer`s directly, reference-counted buffers must be released properly.

## 16. Authentication, Headers, and Context

### 16.1. Token Providers Can Be Imperative

If token retrieval uses a blocking SDK/secret store, never call it directly on the event-loop. Isolate it on a bounded scheduler or use a reactive token provider; cache/refresh must use single-flight coordination and exact audience/scope.

### 16.2. Do Not Blindly Copy Incoming `Authorization`

An inbound user token is not automatically an outbound partner token. Use token exchange/client credentials per service policy. Redirects must never forward tokens to new hosts; custom filters should verify approved service aliases/origins.

### 16.3. Per-Request Headers

`WebClient` offers `defaultHeader` for truly static, safe headers. Headers varying by tenant/user/request belong in the request builder/filter with explicit scoping; never share mutable global headers across concurrent requests. Never put PII/tokens into a shared client's default headers.

### 16.4. Reactor Context Replaces `ThreadLocal` Assumptions

```java
Mono<OrderView> pipeline =
        Mono.deferContextual(context -> {
            String correlationId =
                    context.getOrDefault("correlationId", "unknown");
            return inventoryClient.findItem("item-42")
                    .map(item -> enrich(item, correlationId));
        });

return pipeline.contextWrite(context ->
        context.put("correlationId", correlationId));
```

This illustrates context propagation within a reactive pipeline. Reactor Context is bound to a subscription, not a global map; never store shared mutable per-request state inside it. Bridging context to `ThreadLocal`-based logging/security libraries requires appropriate integration/configuration.

### 16.5. Cookies and Tenant Isolation

A cookie jar is a stateful resource. If `WebClient` uses a cookie handler/shared connector, verify scope/domain/path/secure attributes and partition by principal/tenant if required by business rules. For service-to-service bearer auth, cookies are often unnecessary. Migration must not silently alter cookie persistence semantics.

### 16.6. Tracing and Observation

Use Spring Observation/Micrometer instrumentation compatible with the Spring Boot builder/connector. Verify trace propagation across `WebClient` and blocking schedulers; do not create duplicate manual spans. Keep metric tags low-cardinality—never use full URLs, user IDs, tokens, or order IDs.

## 17. Configuration Parity: Preserving Before/After Behavior

### 17.1. Mapping Table

| Concern | Legacy Blocking Client | New `WebClient` | Evidence |
| --- | --- | --- | --- |
| Base URL/URI templates | `RestTemplate` URI builder | `uri(...)` builder | Contract test for encoded query/path |
| Headers/defaults | Interceptor | default headers/filter | Wire assertions |
| Authentication | Authenticator/interceptor | `ExchangeFilterFunction`/token provider | Audience/challenge tests |
| TLS/trust | Request factory/SSL context | Connector SSL config | TLS/mTLS tests |
| Proxy | JVM/client proxy config | Connector proxy config | Proxy fixture |
| Redirect | Client-specific defaults | Connector `followRedirect` policy | A/B redirect tests |
| Connect timeout | Request factory | Reactor Netty/JDK connector | Delayed connect test |
| Response timeout | Blocking client config | Connector/operator deadline | Slow header/body tests |
| Error mapping | `ResponseErrorHandler`/exceptions | `onStatus`/`exchangeToMono` | 4xx/5xx contract tests |
| Body limits | Message converters/body handlers | Codecs/stream counters | Large body tests |
| Retry | Interceptor/service policy | `retryWhen`/resilience layer | Attempts/idempotency tests |
| Pool | Connection manager | `ConnectionProvider`/connector | Pending/acquire metrics |
| Metrics/tracing | Interceptors/Observation | Observation/connector | Trace/metrics parity |

### 17.2. URI Encoding Can Differ

Path variables/query parameters may encode differently across `RestTemplate`/`RestClient`/`WebClient` URI builders. Test:

- Spaces, plus signs, slashes, percent-encoded values.
- Unicode/IDNs.
- Repeated query params.
- Empty/null values.
- Reserved characters.
- Base URL path prefixes.

Never concatenate strings into URLs; use URI builders and wire-level contract tests.

### 17.3. Default Headers and Content Negotiation

Check `Accept`, `Content-Type`, `Accept-Encoding`, `User-Agent`, and correlation/tracing headers. The old client might have added `gzip` automatically while the new `WebClient` connector behaves differently. Altered content negotiation can cause servers to return larger payloads or different media types.

### 17.4. Connection Pool Semantics

Legacy pools and Reactor Netty pools differ in max, per-route, idle, and leased definitions. In particular, HTTP/2 streams differ from socket connections. Do not copy `maxConnections` numbers verbatim; benchmark and calculate across the fleet.

### 17.5. TLS/Proxy Parity

Do not copy only the truststore path. Verify hostname verification, client certificate aliases, SNI, proxy `CONNECT`, trust chains, TLS protocols/ciphers, and certificate rotation. Test on the exact connector; `WebClient` does not automatically pick up every JVM global property the way legacy request factories did across all configurations.

## 18. Testing: Proving Two Implementations Are Equivalent

### 18.1. Contract Tests at the Business Port

When maintaining both blocking and reactive implementations, run the same contract scenarios for:

- URL/path/query encoding.
- Headers/authentication.
- 2xx, 204, 400, 401, 403, 404, 429, 5xx.
- Empty bodies, JSON `null`, malformed JSON, wrong `Content-Type`.
- Timeouts, DNS/connect/TLS errors.
- Redirect statuses and credential behavior.
- Body sizes/streams/cancellation.
- Retry counts/idempotency semantics.

Contract tests must not assert only the DTO happy path; migrations easily break error mappings, null semantics, and request headers.

### 18.2. `MockWebServer` With Real `WebClient`

Example using `MockWebServer` 4.x and Reactor Netty:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class InventoryWebClientTest {
    @Test
    void sendsExpectedRequestAndDecodesResponse()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"id\":\"item-42\",\"available\":true}"));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            Mono<InventoryItem> result = client.get()
                    .uri("/v1/items/{id}", "item-42")
                    .header("X-Client", "inventory-adapter")
                    .retrieve()
                    .bodyToMono(InventoryItem.class);

            StepVerifier.create(result)
                    .assertNext(item -> {
                        assertEquals("item-42", item.id());
                        assertTrue(item.available());
                    })
                    .verifyComplete();

            RecordedRequest request =
                    server.takeRequest(1, java.util.concurrent.TimeUnit.SECONDS);
            assertNotNull(request);
            assertEquals("GET", request.getMethod());
            assertEquals("/v1/items/item-42", request.getPath());
            assertEquals("inventory-adapter",
                    request.getHeader("X-Client"));
        }
    }
}
```

This is a connector-level test; dependencies must match `MockWebServer` and Spring/Reactor versions. For custom production connectors/TLS/proxies/pools, configure the matching fixture; testing the default builder does not verify a custom production connector.

### 18.3. Testing Zero Requests Before Subscription

```java
Mono<InventoryItem> publisher = client.get()
        .uri("/v1/items/42")
        .retrieve()
        .bodyToMono(InventoryItem.class);

assertEquals(0, server.getRequestCount());

StepVerifier.create(publisher)
        .expectNextCount(1)
        .verifyComplete();

assertEquals(1, server.getRequestCount());
```

This test exposes cold publishers and prevents extra subscriptions. Never call `subscribe()` in a service just to "kick off the request" while also returning the publisher.

### 18.4. Testing Error Mapping

Enqueue 404/429/503/500:

- 404 maps to domain not-found.
- 429 honors `Retry-After` and never retries earlier than allowed.
- 503 retries only if allowed by operation/policy.
- 500 oversized body is bounded rather than aggregated infinitely.
- Malformed 200 JSON is a contract error, not empty success.

Assert `server.getRequestCount()` to catch unintended retries or duplicate subscriptions.

### 18.5. Testing Cancellation and Response Body Lifecycle

Mock server returns a slow body; subscribe and then cancel. Verify:

- Downstream observes cancellation.
- Active streams/in-flight metrics return to baseline.
- `DataBuffer`s are released.
- No background processing or duplicate requests continue unintentionally.
- A subsequent small request uses the client/pool normally.

Do not assert socket count equals 0, as keep-alive idle connections may legitimately stay in the pool.

### 18.6. Testing Blocking Isolation

Insert a fake blocking dependency waiting on a controlled latch. Verify:

- It runs on the designated scheduler/thread pool.
- It does not run on `reactor-http-nio-*` event-loops.
- Scheduler active/queue/rejection limits are bounded.
- When the scheduler is full, behavior explicitly rejects/fails/defers rather than spawning unbounded threads.

### 18.7. Testing Transaction Boundaries

Verify JPA transactions stay open only inside the callable/imperative service boundary and never hold connections/row locks while `WebClient` awaits remote calls. For R2DBC, inspect transaction lifecycles and connection hold times; avoid slow outbound HTTP inside long reactive DB transactions.

### 18.8. A/B Load Tests

Compare old and new clients under identical:

- Arrival rate/concurrency model.
- Payload distribution.
- TLS/proxy/provider endpoint.
- CPU/memory/container limits.
- Response latency distribution.
- Retry/redirect/error rates.
- DB and other dependencies.

Compare metrics: business goodput, p50/p95/p99, platform threads, CPU, heap/GC, direct memory, pool pending, provider 429/503s, and attempts per operation. Never declare `WebClient` the winner solely because thread count dropped.

## 19. Observability for Migration

### 19.1. Measuring Logical Operations and HTTP Attempts Separately

```text
integration.operation.duration
integration.http.client.attempt.duration
integration.http.client.attempts
integration.http.client.retry.count
integration.http.client.cancelled
integration.http.client.pool.pending
integration.blocking.scheduler.active
integration.blocking.scheduler.queued
integration.blocking.scheduler.rejected
```

These are suggested metric names, not necessarily out-of-the-box meters. Keep tags low-cardinality: provider alias, operation class, method, status class, outcome, and client implementation. Never tag raw URLs, order IDs, user IDs, or tokens.

### 19.2. Thread Model Dashboard

Monitor:

- Servlet worker active/max/queue if MVC.
- Reactor Netty event-loop threads/lag.
- Bounded scheduler active/queued/rejected.
- Virtual thread count/parking when on Java 21+.
- CPU throttling and GC pauses.
- HTTP connection pool active/idle/pending.

Some event-loop metrics are unavailable across certain versions/connectors; when absent, use JFR/thread dumps and suitable custom instrumentation.

### 19.3. Trace Propagation

Each outbound HTTP attempt should emit a client span with peer/service alias, method, URI template, status/error class, and timing. On retries, each attempt must be visible; do not wrap all attempts in a single fake span if per-attempt visibility is needed. Redact sensitive headers/queries/bodies.

### 19.4. Error Origin

Distinguish:

- Local bulkhead/queue rejection.
- Local connection pool acquire timeout.
- DNS/connect/TLS failure.
- Upstream HTTP 4xx/5xx.
- Codec/deserialize/body size failure.
- Cancellation/client deadline.
- Business validation/persistence failure.

Never lump everything into "provider unavailable"; if migration shifts error classes, existing dashboards and alerts break.

### 19.5. Comparing Old/New Traffic

Tag internal metrics with implementation (`rest-client`/`web-client`). Never send the same side-effecting request to both implementations to compare. For read-only traffic, shadow requests need provider approval and rate caps to avoid doubling load.

## 20. Rollout, Rollback, and Data Correctness

### 20.1. Canary per Operation

Start with one read-only endpoint:

```text
week 0: baseline old client
canary 1%: compare response/error/latency
canary 5%: inspect pool/thread/CPU/GC
canary 25%: verify provider quota and p99
canary 50%: verify fleet capacity
100%: only after rollback window and SLO stable
```

Percentages and intervals depend on risk/traffic. For partner sandboxes or internal services, ramp can move faster; for tight partner quotas, use smaller canaries. Account for combined load across old + new clients.

### 20.2. Rollback Must Be a Tested Configuration Switch

A feature flag can select the implementation for the business port. Check beforehand:

- Can the flag toggle safely while operations are in flight?
- Are the old pool/client kept alive during the rollback window?
- Are there duplicate scheduled jobs or listeners?
- Are idempotency keys/checkpoints shared consistently?
- Do both clients enforce the same config/TLS/auth policies?

Never delete the old implementation before the rollback window closes.

### 20.3. Never Dual-Write to Compare

Sending the same POST to both `RestClient` and `WebClient` can create two reservations/payments. Shadow only reads/idempotent operations permitted by the provider; for writes, use test sandboxes or synthetic contract tests.

### 20.4. Checkpoints and Partial Results

If a reactive pipeline processes 1000 records and cancels after record 600, persist clear checkpoints/reconciliation. Never assume publisher cancellation means "zero records processed." Side effects emitted before cancellation may have committed.

### 20.5. Operational Readiness

Before 100% rollout:

- Runbooks for event-loop blocking and scheduler saturation.
- Dashboards for HTTP pools, event-loops, blocking schedulers, and logical latency.
- Alerts for cancellations/timeouts/retry amplification.
- Debugging procedures for Reactor stack traces and context.
- Owners fluent in reactive semantics and cancellation.
- Capacity model accounting for both old and new implementations during overlap.

## 21. Anti-Patterns When Migrating from Blocking to WebClient

### 21.1. Replacing `RestTemplate` With `WebClient` and Calling `block()` Everywhere

**Problem:** Keeps threads waiting as before while adding reactive complexity.  
**Fix:** Use `RestClient` for imperative apps, or migrate end-to-end when beneficial.

### 21.2. Calling `block()` on the Event-Loop

**Problem:** Blocks the event-loop, slowing down many requests together.  
**Fix:** Compose publishers; if blocking is required, offload to a bounded scheduler or use an imperative boundary.

### 21.3. Calling JPA Directly Inside `map`

**Problem:** Blocking JDBC runs on the event-loop.  
**Fix:** Isolate on a bounded scheduler or keep the service imperative.

### 21.4. Calling `subscribe()` Manually and Returning the Same Publisher

**Problem:** Two subscriptions can fire two HTTP requests.  
**Fix:** Compose one pipeline and let the framework subscribe.

### 21.5. Using `collectList()` on Unbounded Streams

**Problem:** Aggregates all data on the heap.  
**Fix:** Streaming consumers, pagination, and total size/record caps.

### 21.6. Using Unbounded `flatMap` for Fan-Out

**Problem:** Excessive in-flight requests trigger provider 429/503s.  
**Fix:** Per-subscription concurrency plus global bulkheads/rate limiters.

### 21.7. Treating `boundedElastic` as Infinite

**Problem:** Queue/thread capacity is still finite; overload just shifts into the scheduler.  
**Fix:** Dedicated bounded scheduler, queue/reject metrics, and admission control.

### 21.8. Holding a JPA Transaction Around a Reactive Publisher

**Problem:** Thread-bound imperative transactions do not follow subscriptions.  
**Fix:** `TransactionTemplate` inside the blocking boundary or a reactive transaction manager with reactive resources.

### 21.9. Using `ThreadLocal` for Per-Request Context

**Problem:** Thread switches lose context or leak across requests.  
**Fix:** Reactor Context and context propagation integrations.

### 21.10. Retrying Every Error

**Problem:** Retries codec/4xx/POST side effects and amplifies load.  
**Fix:** Filter retryable errors, enforce idempotency, backoff, jitter, and deadlines.

### 21.11. Not Testing Bodies/Cancellation

**Problem:** Response streams stay open and pooled `DataBuffer`s leak.  
**Fix:** Wire-level cancellation/slow-body tests and pool metrics.

### 21.12. Not Comparing Error Semantics

**Problem:** 404/204/empty/malformed JSON quietly turn into empty success.  
**Fix:** Contract tests and domain error mapping.

### 21.13. Creating a New `WebClient` per Request

**Problem:** Unstable pool/client lifecycle and lost connection reuse.  
**Fix:** Reuse singleton client beans per provider/traffic class.

### 21.14. Raising `maxConnections` to "Leverage Non-Blocking"

**Problem:** Overloads the provider, burns quotas, and worsens tail latency.  
**Fix:** Fleet-wide capacity planning, bulkheads, and load tests.

### 21.15. Treating `WebClient` as a Drop-In Replacement for All `RestTemplate` Features

**Problem:** Redirect/auth/cookie/proxy/URI encoding/codec defaults can differ.  
**Fix:** Configuration parity matrix and integration tests on the real connector.

### 21.16. Using `onErrorResume` to Return Empty Objects for All Errors

**Problem:** Masks outages/contract failures, causing jobs to report false completion.  
**Fix:** Map typed errors and propagate domain failures appropriately.

### 21.17. Measuring Only HTTP Attempts, Ignoring Logical Operations

**Problem:** Retries make success counts look fine while business goodput is low.  
**Fix:** Measure operation success/failure, attempts, and reconciliation.

### 21.18. Dual-Sending POSTs in Canary

**Problem:** Duplicate side effects.  
**Fix:** Canary one implementation per request; shadow reads under strict control.

### 21.19. Having No Rollback Path

**Problem:** If event-loops/schedulers/pools misbehave, no safe return to the old client exists.  
**Fix:** Feature flags, keep the old adapter during the rollback window, and test the switch.

### 21.20. Picking Reactive Only Because It Is "Newer"

**Problem:** Raises cognitive/operational cost without fixing the real bottleneck.  
**Fix:** Choose based on workload, architecture, SLOs, team skills, and measured benefit.

## 22. Case Study Exercises With Solutions

### A — MVC/JPA App Calling One Partner per Request

A team wants to swap `RestClient` for `WebClient` because they heard non-blocking is faster.

**Answer:** First measure servlet thread occupancy, outbound latency, concurrency, and CPU. If the request must block anyway to call JPA, `RestClient` is likely simpler; consider Java 21 virtual threads if thread pressure is an issue. `WebClient` makes more sense when the request path can return a publisher and downstream dependencies are also async.

### B — WebFlux Controller With Blocking JPA

A controller returns `Mono`, calling a JPA repository inside `map`.

**Answer:** Move JPA into a dedicated bounded scheduler/imperative service boundary, or migrate to reactive persistence where appropriate. Monitor scheduler queues and the JDBC pool; never run blocking code on the event-loop.

### C — `block()` Throws on `reactor-http-nio`

A developer calls `WebClient` from a WebFlux service and then blocks.

**Answer:** Compose publishers via `flatMap`/`map` and return `Mono`/`Flux` to the framework. If calling a blocking API is unavoidable, isolate the source on a bounded scheduler; never block the event-loop.

### D — `WebClient` Fires Two POSTs

Code calls `subscribe()` for logging, then returns the same `Mono` from the controller.

**Answer:** Two subscriptions can send two HTTP requests. Move logging into `doOnNext`/`doOnError`/`doFinally` as appropriate and let the framework subscribe once; enforce idempotency as an additional safeguard.

### E — Low CPU, `boundedElastic` Queue Growing

JPA calls are offloaded, yet the pool has 8 workers and queries take 3 seconds.

**Answer:** The blocking scheduler is bottlenecked, likely by DB/queries/connection pool. Check Hikari pending counts, queries/locks, and scheduler queues; do not just add scheduler threads since DB capacity remains finite.

### F — HTTP Pool Pending Rises After Switching to `WebClient`

Code uses `collectList()` and downstream processing is slow.

**Answer:** Bodies/streams may hold connections open longer, or too many requests are in flight. Measure body completion, active streams, and pending acquires; stream/paginate and bound concurrency.

### G — `WebClient` Migration Reduces Threads Yet Increases p99

Event-loop CPU is low, yet a callback runs blocking file I/O.

**Answer:** Thread count is insufficient for measuring performance. Use JFR/thread dumps/event-loop lag; offload blocking I/O to a bounded scheduler, and measure goodput and tail latency.

### H — 401 Refresh Fires Multiple Times

A token filter is registered globally and every retry subscription invokes the refresh provider.

**Answer:** Implement single-flight token refresh per audience/client registration, bound retries, and avoid per-subscription refresh storms; inspect wire requests and token scopes.

### I — 404 Used to Return Null, Now Throws Exception

Old `RestTemplate` had a custom error handler; new `WebClient` uses `retrieve` defaults.

**Answer:** Lock down the domain contract: whether 404 means not-found, empty result, or error. Implement `onStatus` mapping and contract tests; never let null/empty/error behavior drift silently.

### J — 204 Causes `bodyToMono` DTO to Emit Empty

Business code calls `block()` and dereferences null.

**Answer:** An empty `Mono` returns null at a blocking boundary; reactive paths need `switchIfEmpty`/`defaultIfEmpty` or explicit no-content semantics. Never fabricate an empty DTO to mask an invalid 204.

### K — POST Timeout Followed by Retry Creates Duplicate Reservations

Migration changed the timeout yet kept auto-retry enabled.

**Answer:** A timeout does not prove the provider didn't commit. Use a stable idempotency key, status lookup/reconciliation, and retry only per contract.

### L — 1000-Item Fan-Out Using `flatMap`

One subscription fires a thousand concurrent requests.

**Answer:** Set per-subscription concurrency, a global bulkhead/rate limiter, max item count, and a deadline; evaluate provider-wide quotas across the entire fleet.

### M — MVC Service Uses `WebClient` Then Blocks

The team expected fewer servlet worker threads, yet workers stay maxed out.

**Answer:** `block()` still holds the servlet thread. Either keep `RestClient`/an imperative design or migrate the endpoint/controller end-to-end to WebFlux; compare virtual threads if reducing platform-thread cost is the goal.

### N — Correlation ID Context Lost After Scheduler Switch

MDC was only set in a `ThreadLocal` in the controller.

**Answer:** Use Reactor Context, Spring/Micrometer context propagation, and MDC bridging per integration. Test trace/correlation across `WebClient` and blocking schedulers; never use static mutable `ThreadLocal`s.

### O — JPA Transaction Fails to Cover Reactive Request

An `@Transactional` method returns `Mono` and DB writes happen upon later subscription.

**Answer:** Imperative transactions can close as soon as the method returns the publisher. Use `TransactionTemplate` inside the blocking callable or a reactive transaction manager with reactive resources; never hold DB transactions open across HTTP waits.

### P — Canary Sends the Same POST via Both Clients

The team wants to compare `RestClient`/`WebClient` responses by calling both.

**Answer:** This can create duplicate side effects. Shadow reads only when approved by the provider and within quota; run writes on a single implementation per logical operation and use sandboxes/contract tests.

### Q — URI Query Differs After Migration

Values containing spaces, plus signs, and slashes encode differently.

**Answer:** Use URI builders and wire-level contract tests for reserved characters, repeated params, Unicode, and base paths; never concatenate URL strings.

### R — Large 500 Response Body Triggers OOM

The `WebClient` error handler reads the full body to build an exception.

**Answer:** Bound error body previews/codec limits, never log raw bodies, classify by status, and ensure response bodies are cleaned up.

### S — Cross-Origin Redirect Leaks API Key

The new connector auto-follows redirects and a custom filter attaches the key to all requests.

**Answer:** Explicit redirect policy, exact origin allowlists, credential-scoped clients/filters, and A/B `MockWebServer` tests; never forward custom secrets blindly.

### T — Virtual Threads vs. `WebClient`

An MVC/JPA app has 5,000 concurrent I/O waits while business logic is blocking.

**Answer:** Benchmark virtual threads + `RestClient` against WebFlux/`WebClient` end-to-end; measure platform/virtual thread behavior, DB pools, HTTP pools, memory, p99, and team operational cost. Never decide from thread counts alone.

### U — Migration Passes Unit Tests Yet Fails Production TLS

Mock server tests used plain HTTP loopback; production uses mTLS/proxies.

**Answer:** Add HTTPS test CA/mTLS/proxy `CONNECT` tests verifying hostname/SNI/cert selection/trust chains; never use `TrustAll` to pass tests.

### V — Reactor Retry Triples Request Counts

The old client retried once at the service layer; the new one retries twice in `WebClient` while the caller still retries.

**Answer:** Map retry ownership, compute worst-case attempts, designate one primary retry layer or coordinated budgets, and measure attempts per logical operation.

### W — Unbounded Blocking Scheduler Queue

A slow legacy SDK leaves thousands of tasks queued in `boundedElastic`/custom pool.

**Answer:** Bounded queues/rejection, admission control, timeouts, and durable deferral. Never queue unboundedly; expose queue age/rejected metrics.

### X — Reactive Pipeline Cancelled After Remote Write

The caller disconnects, yet the provider already received the POST.

**Answer:** Cancellation does not roll back remote side effects. Persist operation intent/idempotency keys before calling, and reconcile state after cancellation/timeouts; never assume cancel means "not done."

### Y — Choosing `WebClient` Solely to Stream Files

An MVC service downloads files and writes straight to disk.

**Answer:** `WebClient` streaming fits if downstream processes reactive/backpressure. However, JDK HttpClient/OkHttp/`RestClient` response streams can also stream; choose the API that makes file quotas, cancellation, deadlines, and team ownership clearest, not just the "reactive" label.

### Z — Team Cannot Read Reactor Stack Traces

Incidents become harder to debug after migration.

**Answer:** Invest in training, checkpoint/log correlation, Reactor debugging tools when needed, JFR/thread dump runbooks, per-stage metrics, and clear ownership. Operational complexity is part of the engineering decision.

## 23. Pre-WebClient Selection Checklist

### Reactive Need

- [ ] Workload/concurrency evidence shows blocking thread occupancy is a bottleneck?
- [ ] Multiple outbound I/O calls or streaming/backpressure/cancellation require composition?
- [ ] Callers can return/compose `Mono`/`Flux` rather than immediately blocking?
- [ ] Downstream dependencies have reactive APIs or a blocking isolation plan?
- [ ] Team can debug Reactor, schedulers, context, and cancellation?
- [ ] Compared against `RestClient`/JDK async/virtual threads?

### Blocking Boundaries

- [ ] Zero JDBC/JPA/legacy SDK blocking on the event-loop.
- [ ] Blocking work isolated onto bounded schedulers/executors.
- [ ] Scheduler queue/rejection/active threads have metrics and caps.
- [ ] Imperative transactions stay inside proper thread boundaries.
- [ ] `ThreadLocal`/MDC/`SecurityContext` propagate safely.
- [ ] Zero `block()` calls on Reactor event-loops.

### HTTP Reliability

- [ ] Reuse `WebClient`/connectors/pools per service/traffic class.
- [ ] Connection/stream limits and provider-wide bulkheads sized.
- [ ] Timeouts/deadlines span pool, connect, headers, body, and retries.
- [ ] Redirect/auth/cookie/TLS/proxy behaviors explicit.
- [ ] Retry budgets/idempotency/body repeatability verified.
- [ ] Codec/decoded body limits and streaming cleanup accurate.
- [ ] Error/empty/204/404 semantics match the legacy client.

### Migration

- [ ] Inventoried all callers, endpoints, and implicit interceptors/configs.
- [ ] Business ports/adapters in place without leaking reactive types unnecessarily.
- [ ] Config parity matrix completed.
- [ ] Started with a read-only/low-risk endpoint.
- [ ] Contract tests run against the actual connector.
- [ ] Load tests compare goodput/p95/p99/CPU/memory/pool/provider quotas.
- [ ] Canary/feature flags and rollback path tested.
- [ ] No dual-sending of side-effecting writes.
- [ ] Legacy implementation deleted only after rollback window closes.

## 24. Selection and Migration Flowchart

```mermaid
flowchart TD
    A["Need an outbound HTTP client"] --> B{"Application already reactive end-to-end?"}
    B -- "Yes" --> C["Use WebClient with connector/pool policy"]
    B -- "No" --> D{"Need async composition, streaming or cancellation?"}
    D -- "No" --> E["Use RestClient / blocking client"]
    D -- "Yes" --> F{"Can downstream stay non-blocking?"}
    F -- "Yes" --> C
    F -- "No" --> G{"Can blocking boundary be isolated safely?"}
    G -- "Yes" --> H["Hybrid WebClient + bounded scheduler"]
    G -- "No" --> I["Keep imperative flow; consider virtual threads / JDK async"]
    C --> J["Parity + contract tests"]
    H --> J
    E --> J
    I --> J
    J --> K["Canary one low-risk operation"]
    K --> L{"SLO and correctness stable?"}
    L -- "No" --> M["Rollback and investigate"]
    L -- "Yes" --> N["Expand rollout by traffic class"]
    N --> O["Remove old path after rollback window"]
```

This flowchart is a decision aid, not a rigid rule. A hybrid app can make sense when the blocking boundary is small and controlled; if most of the pipeline still blocks, an imperative stack is generally easier to operate.

### 24.1. Code Review Questions

1. **Is `WebClient` subscribed to exactly once per logical operation?**
2. **Does any blocking call execute on a Reactor event-loop?**
3. **Who owns timeouts, retries, redirects, body lifecycle, and cancellation?**
4. **Do imperative transactions or `ThreadLocal` contexts cross thread switches improperly?**
5. **Do URI, headers, status, null/empty, auth, TLS, and pool behaviors match the legacy client?**
6. **Can canary/rollback switch implementations without duplicating side effects?**
7. **Is there SLO/goodput improvement evidence justifying the added complexity?**

## 25. Conclusion

**Choosing `WebClient` for reactive needs and managing blocking transitions** is an architectural decision, not merely swapping HTTP library names. `WebClient` fits when the application genuinely uses reactive composition, needs high-concurrency outbound I/O or streaming/backpressure/cancellation, and dependencies can stay non-blocking. For imperative Spring MVC/JDBC/JPA apps, `RestClient` or a blocking client remains the simpler choice; Java 21 virtual threads are also worth benchmarking when reducing platform-thread pressure while keeping imperative code.

During migration, keep business ports stable and transition endpoint by endpoint using the strangler pattern. Define clear blocking boundaries; never run JDBC/JPA, file I/O, `Future.get()`, or `block()` on a Reactor event-loop. When legacy blocking code must stay, isolate it on bounded schedulers/executors with queue/concurrency limits, keep transactions on the right thread, and test cancellation and context propagation.

`WebClient` does not replace HTTP reliability fundamentals: pool/stream capacity, deadlines, size limits, redirects/auth/TLS, retries/idempotency, and observability must remain explicit. Verify implementations via contract tests and load tests on the real connector; roll out via canary/feature flags without dual-sending writes, and keep a rollback path until behavior stabilizes.

**Final Principle:** Choose the model that fits the entire call path. If reactive flows cleanly through controller, service, HTTP, and persistence, `WebClient` delivers real value. If the pipeline still blocks at most steps, keep an imperative design or isolate blocking strictly. Migration succeeds only when business correctness, goodput, tail latency, and operability are preserved or improved.

# Avoiding Event Loop Blocking When Calling Blocking Libraries

> **Module:** `INTEGRATION_API_REST` — learn to design REST APIs around resources, URIs, HTTP methods/statuses, and explicit data contracts; practice pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring.  
> **Chapter:** Spring WebFlux.  
> **Focus:** Identifying **blocking** operations inside Reactor chains, protecting the Netty event loop with **non-blocking** components or properly isolating blocking calls, controlling load, transactions, security, and testing.

## 1. Problem: One JDBC Call Slows Down Many Concurrent Requests

A REST API looks up an order:

```http
GET /api/orders/ord-901 HTTP/1.1
Authorization: Bearer <token>
Accept: application/json
```

The server responds successfully:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"ord-901","status":"PAID"}
```

Imagine a Spring WebFlux endpoint still calling synchronous Spring Data JPA:

```java
@GetMapping("/api/orders/{id}")
Mono<OrderView> get(@PathVariable String id) {
    // Wrong: findById is a blocking JDBC/JPA query.
    OrderEntity entity = jpaRepository.findById(id)
            .orElseThrow(OrderNotFoundException::new);
    return Mono.just(OrderView.from(entity));
}
```

The `findById` call executes **immediately when the controller method runs**, before the `Mono` is even created. If the handler executes on the Netty event loop, that thread waits on the database. While waiting, it **cannot serve other socket events** assigned to the same loop.

Under higher traffic, the typical result is **cascading latency, timeouts, and falling throughput** even while CPU remains underutilized. Having `Mono` on an endpoint does not automatically make JDBC non-blocking.

**Objective:** spot which lines are blocking, offload **only the blocking segment** onto an appropriate scheduler if the library cannot yet be replaced, enforce concurrency bounds, and prove via tests that HTTP requests do not stall the event loop.

After this lesson, you will be able to:

1. Distinguish the event loop, reactive publishers, and actual blocking operations.
2. Avoid mistakes such as `Mono.just(blockingCall())`, `.block()`, `Thread.sleep()`, or direct JDBC/JPA/sync HTTP on the event loop.
3. Use `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` in a controlled manner.
4. Know when to migrate to `WebClient`, R2DBC, or genuine reactive drivers.
5. Preserve `@Transactional` boundaries, authorization, and Reactor Context across scheduler switches.
6. Design timeouts, bulkheads, rate limits, HTTP statuses, metrics, and blocking/concurrency tests.

## 2. Event Loops, Publishers, and Threads in WebFlux

With **Reactor Netty**, event-loop threads (`reactor-http-nio-*`) multiplex I/O across many connections. Every callback must yield quickly; an 800 ms JDBC wait can stall the loop serving other sockets.

```mermaid
flowchart LR
    C["HTTP clients"] --> L["Netty event loop"]
    L --> P["Reactor pipeline"]
    P --> N["WebClient/R2DBC<br/>Non-blocking I/O"]
    P --> B["boundedElastic<br/>Blocking calls"]
    B --> J["JDBC / sync SDK"]
    N --> L
```

`Mono`/`Flux` **do not automatically ensure** that every library in the pipeline is non-blocking.

| Work Being Performed | Suitable for the Event Loop? |
|---|---|
| Short `map`/`filter` computations without waiting | Usually yes |
| `WebClient` or reactive R2DBC driver | Yes, depending on connector/driver |
| JDBC/JPA, `RestTemplate`, sync SDKs | **No**, blocks threads |
| `Thread.sleep`, `Future.get`, `Mono.block` | **No** |
| Synchronous file I/O or large image processing | Avoid; use async APIs / dedicated workers |
| CPU-heavy hashing/parsing | Use a bounded CPU worker/job pool |

**Backpressure** coordinates signals/demand—it does not convert JDBC into non-blocking I/O. `Schedulers.parallel()` fits bounded CPU-bound work, **not** blocking I/O waits.

### 2.1. Lazy Does Not Mean Switching Threads

```java
// Wrong: Java evaluates the argument eagerly; DB runs before building Mono.
Mono<OrderView> wrong = Mono.just(blockingDao.load(id));

// Lazy: calls DB only on subscribe, yet may still run on the event loop.
Mono<OrderView> lazy = Mono.fromCallable(
        () -> blockingDao.load(id));
```

A lazy Publisher determines **when** execution happens, not **which thread** runs it. In Reactor, `map`/`doOnNext` callbacks normally run on the upstream signaling thread; assign a scheduler explicitly at the **exact blocking segment**, rather than assuming callbacks automatically switch threads.

## 3. Identifying Blocking Signs in WebFlux

Common culprits: `JpaRepository`/JDBC, `RestTemplate`/sync HTTP SDKs, `Files.readAllBytes`, `Future.get`/`CompletableFuture.join`, `Mono.block`, `Thread.sleep`; CPU-heavy parsing/encryption can also monopolize the event loop for too long.

A **broken** example despite returning a publisher:

```java
@GetMapping("/api/orders/{id}/shipping")
Mono<ShippingView> shipping(@PathVariable String id) {
    return orderR2dbc.findByPublicId(id)
        .map(order -> restTemplate.getForObject(
            "/shipping/" + order.shipmentId(), ShippingView.class));
}
```

`map` runs on the thread emitting the upstream signal; if that is the event loop, `RestTemplate` blocks it. Similar traps:

| Expression | Why Is It Dangerous? |
|---|---|
| `Mono.just(jpaRepo.findById(id))` | Invokes JDBC before building the publisher |
| `Mono.defer(() -> Mono.just(syncCall()))` | Lazy, yet may still run on the event loop |
| `doOnNext(x -> syncAudit.write(x))` | Blocking side effect inside a callback |
| `.block()` or `Future.get()` in controller | Ties up a request thread; often forbidden by Reactor |
| `parallel().runOn(Schedulers.parallel())` for JDBC | CPU scheduler is wrong for blocking I/O |
| `subscribe()` inside a handler | Detaches side effects/errors/cancellation from HTTP lifecycle |

Libraries that expose an "async" interface but internally spawn a thread to perform blocking work must be evaluated individually; never infer non-blocking behavior solely from method signatures.

## 4. Isolating Blocking Calls: `fromCallable` + `boundedElastic`

When synchronous libraries cannot be replaced immediately:

```java
Mono<OrderView> result =
    Mono.fromCallable(() -> blockingOrderReader.findVisible(tenant, id))
        .subscribeOn(Schedulers.boundedElastic());
```

`fromCallable` **defers** invocation until subscription and turns thrown exceptions into `onError`; `subscribeOn` schedules the source on `boundedElastic`, which is suited for blocking I/O. Merely using `Mono.just(blockingCall())` or `defer` **does not solve** thread usage. `boundedElastic` has thread/queue bounds—it is not magic that makes JDBC non-blocking.

### 4.1. WebFlux Controller Using Legacy JPA

```java
import org.springframework.http.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final BlockingOrderReader reader;
    OrderController(BlockingOrderReader reader) { this.reader = reader; }

    @GetMapping("/{id}")
    Mono<ResponseEntity<OrderView>> get(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {

        String tenant = jwt.getClaimAsString("tenant_id");
        return Mono.fromCallable(() -> reader.findVisible(tenant, id))
            .subscribeOn(Schedulers.boundedElastic())
            .map(view -> ResponseEntity.ok()
                .cacheControl(CacheControl.noStore()).body(view));
    }
}
```

Assumes Spring Security has verified the JWT; the service must still enforce tenant/resource authorization and check for missing claims. Never pass JPA entities to HTTP converters.

### 4.2. Wrapping the JPA Transaction at the Right Thread Boundary

```java
@Service
class BlockingOrderReader {
    private final JpaOrderRepository repository;
    BlockingOrderReader(JpaOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderView findVisible(String tenant, String id) {
        OrderEntity entity = repository
            .findByTenantIdAndPublicId(tenant, id)
            .orElseThrow(OrderNotFoundException::new);
        return new OrderView(entity.getPublicId(),
                             entity.getStatus().name());
    }
}
```

The repository, DTO, and exception types represent project types. Imperative/JPA `@Transactional` is typically **thread-bound**, so call a **synchronous method on a Spring-proxied bean** inside `Callable` and map to DTOs inside the transaction. Do not place `@Transactional` on a method returning `Mono` expecting a JPA transaction to wrap later subscription work, and never pass lazy entities across threads. R2DBC requires a reactive transaction manager and its own boundaries.

### 4.3. `subscribeOn`, `publishOn`, and Blocking Steps in the Middle

`subscribeOn` affects the upstream source/subscription; `publishOn` switches the scheduler for downstream signals **after the operator's position**.

```java
// Right: synchronous IO segment is inside an offloaded inner publisher.
return reactiveOrderRepository.findByPublicId(id)
    .flatMap(order ->
        Mono.fromCallable(
                () -> legacyShippingClient.lookup(order.shipmentId()))
            .subscribeOn(Schedulers.boundedElastic()));
```

Placing `publishOn(boundedElastic)` **after an already-blocking `map`** cannot fix the preceding `map`. Conversely, moving an entire non-blocking pipeline onto `boundedElastic` unnecessarily increases context switching.

### 4.4. Empty Results, Timeouts, and Cancellation

`Mono.fromCallable` produces **empty completion** if the `Callable` returns `null`; explicitly convert "not found" into 404:

```java
return Mono.fromCallable(() -> jpaReader.findOptional(tenant, id))
    .subscribeOn(Schedulers.boundedElastic())
    .flatMap(Mono::justOrEmpty)
    .switchIfEmpty(Mono.error(new OrderNotFoundException()));
```

Cancelling the publisher on timeout **does not guarantee immediate interruption** of an in-flight synchronous JDBC/socket call. You need real driver/query/read timeouts, idempotency, and handling for indeterminate outcomes. Never treat `cancel()` as proof that a database transaction rolled back.

## 5. Prefer Not Offloading When Non-Blocking Drivers Exist

Offloading is a **compatibility bridge**, not the sole architectural destination. When the full I/O path has appropriate reactive drivers, use publishers directly:

```java
// Spring Data R2DBC repository using a genuine reactive driver.
interface ReactiveOrderRepository
        extends ReactiveCrudRepository<OrderRow, Long> {
    Mono<OrderRow> findByTenantIdAndPublicId(
            String tenantId, String publicId);
}

@GetMapping("/api/orders/{id}")
Mono<OrderView> get(@PathVariable String id,
                    @AuthenticationPrincipal Jwt jwt) {
    String tenant = jwt.getClaimAsString("tenant_id");
    return reactiveRepository
            .findByTenantIdAndPublicId(tenant, id)
            .switchIfEmpty(Mono.error(new OrderNotFoundException()))
            .map(OrderView::from);
}
```

R2DBC is not "reactive JPA" in the full sense: its repository/transaction model and mapping capabilities differ from JPA, without Hibernate's persistence context, lazy loading, or first-level cache. Migrations must evaluate transactions, drivers, connection pools, query semantics, and consistency.

### 5.1. Calling External HTTP APIs with `WebClient`

```java
Mono<ShippingView> shipping = webClient.get()
        .uri("/shipments/{id}", shipmentId)
        .retrieve()
        .bodyToMono(ShippingView.class)
        .timeout(Duration.ofSeconds(2));
```

`WebClient` with a reactive connector handles I/O without blocking the event loop. Never write `.block()` to unwrap `ShippingView` before returning from a controller. Design explicit error mapping for 404, 429, 5xx, and connection failures; never reflect raw upstream errors or expose internal endpoints to clients.

If an external SDK **only offers a sync API** and cannot yet be replaced, use `fromCallable + boundedElastic` and measure under load. If the SDK provides a genuine async/`Publisher` API, prefer that over wrapping sync calls.

### 5.2. CPU-Bound Work vs. Blocking I/O

Hashing large files, compressing images, or long computations do not "wait on I/O" yet still keep threads busy. `Schedulers.parallel()` suits short, bounded, partitioned CPU-bound tasks—not blocking JDBC/network calls. Very heavy CPU tasks need dedicated worker pools/job queues and resource limits rather than blindly offloading everything to `parallel`.

## 6. Load Control: `boundedElastic` Is Not Infinite

Suppose the JDBC pool has only 12 connections. If 300 requests are offloaded concurrently, the event loop is no longer blocked, yet 300 tasks still contend for 12 connections. Tasks queue up, consume memory, time out, and inflate tail latency.

Limits must work together across layers:

| Layer | Example Limit | What Happens on Overload? |
|---|---|---|
| HTTP ingress | Request rate and connection count | 429/503 per policy |
| Worker scheduler | Bounded threads/queue | Delays or rejects tasks |
| Blocking dependency | JDBC pool, HTTP connection pool | Waits for connection, times out |
| Domain operation | Operations per tenant/order | Prevents one tenant from starving the system |
| Response | Client/gateway deadline | Results returned past the deadline are useless |

### 6.1. Bounding Concurrency Where Needed

```java
Flux<OrderView> views = Flux.fromIterable(orderIds)
    .flatMap(id ->
        Mono.fromCallable(() -> jpaReader.findVisible(tenant, id))
            .subscribeOn(Schedulers.boundedElastic()),
        8  // At most 8 active inner publishers.
    );
```

`8` is only an **example**—choose it based on JDBC pool size, instance count, latency, and workload. In `flatMap`, `concurrency` bounds active inner publishers per operator, not system-wide rate. If each request runs 8 DB queries and 100 requests arrive concurrently, total work can still overwhelm the pool.

For service-wide bulkheads, use a bounded semaphore/queue with clear timeout/cancellation semantics or a proven resilience library. Avoid hand-rolled semaphores that leak permits if the publisher cancels before the `Callable` runs.

### 6.2. Deadlines, Timeouts, and Retries

```java
return Mono.fromCallable(
            () -> blockingOrderReader.findVisible(tenant, id))
    .subscribeOn(Schedulers.boundedElastic())
    .timeout(Duration.ofSeconds(2))
    .onErrorMap(TimeoutException.class,
            ex -> new DependencyTimeoutException());
```

`timeout` limits **how long the reactive pipeline waits**; it does not always abort a stuck synchronous JDBC/socket call. Combine it with:

- JDBC driver/query timeouts and connection pool acquisition timeouts.
- HTTP SDK connect/read/response timeouts.
- Request deadlines at the gateway and client.
- Concurrency/queue limits (bulkheads), plus metrics/alerts on saturation.
- Retries with **backoff + jitter + attempt caps**, strictly for **retry-safe** operations.

Never blindly retry order/charge `POST`s without an idempotency key, business uniqueness constraint, or reconciliation mechanism. `Mono.retryWhen(...)` can re-execute the blocking call and repeat side effects.

### 6.3. Choosing HTTP Statuses When Dependencies Are Slow

| Situation | Handling Approach |
|---|---|
| Resource absent for tenant | 404 per policy |
| DB/backend temporarily unavailable | 503 Service Unavailable when semantically accurate |
| Upstream exceeded application deadline | 503 or 504 depending on gateway/contract role |
| Caller exceeded quota/rate limit | 429 Too Many Requests |
| Definite DB unique/idempotency conflict | 409 Conflict; do not conflate with timeout |
| Unknown whether write committed | Do not blindly restart; use idempotency/reconciliation |

Return errors at the right layer per policy; do not turn every `TimeoutException` into `404` or `400`. `Retry-After` can be helpful on 429/503 when backed by real state, though it is not a completion guarantee.

## 7. Security Context, ThreadLocal, and Tenant Permissions

A subtle pitfall when offloading: synchronous code relying on `SecurityContextHolder.getContext()` or MDC `ThreadLocal` from the request thread. In WebFlux, **the security context lives in Reactor Context** and is not automatically copied safely like a `ThreadLocal` across scheduler switches.

**Best practices:**

1. Authenticate via `SecurityWebFilterChain` and JWT/resource-server configuration.
2. Extract identity at the HTTP boundary via `@AuthenticationPrincipal Jwt` or `ReactiveSecurityContextHolder`.
3. Pass **validated immutable values** (tenant ID, subject, required scopes) to the blocking service.
4. Have the service enforce resource authorization; never trust an object ID as belonging to a tenant just because the client sent it.
5. If MDC/tracing is needed across schedulers, configure context propagation for your Reactor/Micrometer version and test it; never build authorization logic on incidental `ThreadLocal` state.

Example reading the principal from Reactor Context instead of `SecurityContextHolder`:

```java
Mono<OrderView> findOrder(String id) {
    return ReactiveSecurityContextHolder.getContext()
        .map(ctx -> (JwtAuthenticationToken) ctx.getAuthentication())
        .map(auth -> auth.getToken().getClaimAsString("tenant_id"))
        .flatMap(tenant ->
            Mono.fromCallable(() -> blockingOrderReader.findVisible(tenant, id))
                .subscribeOn(Schedulers.boundedElastic()));
}
```

This snippet assumes the authentication is actually a `JwtAuthenticationToken`; in apps supporting multiple auth schemes, perform a type check rather than blind casting. Never accept a client-supplied `tenant_id` header to bypass tenant verification.

### 7.1. Security Failures Occur in the Reactive Web Filter Chain

In WebFlux, components such as `SecurityWebFilterChain`, `ServerAuthenticationEntryPoint`, and `ServerAccessDeniedHandler` handle many 401/403 responses before controllers run. They differ from Servlet's `SecurityFilterChain`/`AuthenticationEntryPoint`.

A `@RestControllerAdvice` in WebFlux is not guaranteed to intercept all errors from security `WebFilter`s. If the API uses Problem Details, configure error handling in both the web framework and the security chain while preserving the `WWW-Authenticate` challenge for Bearer auth.

Never grant a dedicated scheduler pool overly broad DB privileges just because WebFlux is reactive. Security and authorization do not relax across thread switches.

## 8. Errors, HTTP Statuses, and When Responses Commit

Errors inside `Mono` propagate as `onError`; WebFlux can map them to Problem Details **if the response has not committed yet**.

```java
@RestControllerAdvice
class OrderErrorAdvice {
    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> notFound(OrderNotFoundException ex) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND, "Order not found.");
        problem.setType(URI.create(
                "https://api.example.com/problems/order-not-found"));

        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .cacheControl(CacheControl.noStore())
                .body(problem);
    }
}
```

Sample response:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.com/problems/order-not-found",
 "title":"Not Found","status":404,
 "detail":"Order not found."}
```

For `Flux` streaming, if response headers/body have already started flushing when an error occurs, the server **cannot retroactively switch status 200 to 500** as if nothing were sent. Design an error-event protocol, stream termination, metrics, and client reconnect/resume behavior. Avoid returning `Flux<...>` for long blocking tasks without a genuine streaming contract.

### 8.1. Never "Subscribe Fire-and-Forget" in a Controller

```java
// BAD: request may return 202/200 before side effects are known,
// loses cancellation, and hides errors from HTTP.
@PostMapping("/api/orders")
Mono<Void> create(@RequestBody CreateOrder body) {
    Mono.fromRunnable(() -> legacyWriter.create(body))
        .subscribeOn(Schedulers.boundedElastic())
        .subscribe();
    return Mono.empty();
}
```

If an asynchronous API is required, persist a **job resource** or outbox durably and return `202 Accepted + Location` only once the work is safely recorded. Never use `subscribe()` as an unmanaged task queue.

## 9. Proper Boundaries of a REST Endpoint Using Legacy Libraries

```text
HTTP request
  → WebFlux controller (authenticate, extract tenant)
  → Mono.fromCallable(() -> transactionalBlockingService.loadAndMapDTO())
  → subscribeOn(boundedElastic)
  → Mono<OrderView> / onError
  → WebFlux HTTP 200 JSON or 404 Problem Details
```

Only the synchronous portion is offloaded without holding a Netty thread waiting for results. The service returns `OrderView` **after the transaction ends**, never an entity with lazy relations:

```java
// Wrong: DTO mapping touches a lazy relationship outside the transaction.
return Mono.fromCallable(() -> jpaRepository.findById(id))
    .subscribeOn(Schedulers.boundedElastic())
    .map(found -> found.orElseThrow().getItems().size());
```

HTTP contracts still matter: GET needs 200/404 and tenant scoping; POST retries need idempotency; PATCH needs concurrency control (`If-Match`/ETag if specified by the contract); personal data should use `no-store`/`private`. Schedulers do not replace authorization, transactions, or REST API semantics.

## 10. Testing Blocking Behavior, HTTP, and Concurrent Load

Asserting HTTP 200 alone **does not prove** the Netty event loop is unblocked. Combine `WebTestClient`, `StepVerifier`, `BlockHound` where compatible, and latency measurements under load.

### 10.1. `WebTestClient`: HTTP Contract and Tenant Isolation

```java
@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class OrderApiTest {
    @Autowired WebTestClient client;

    @Test
    void orderReturns200Json() {
        client.get().uri("/api/orders/ord-901")
            .headers(h -> h.setBearerAuth(validTestToken()))
            .exchange()
            .expectStatus().isOk()
            .expectHeader().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON)
            .expectBody().jsonPath("$.id").isEqualTo("ord-901");
    }

    @Test
    void tenantCannotReadOtherOrders() {
        client.get().uri("/api/orders/ord-901")
            .headers(h -> h.setBearerAuth(otherTenantToken()))
            .exchange()
            .expectStatus().is4xxClientError();
    }
}
```

`validTestToken`/`otherTenantToken`, fixtures, imports, and security config belong to the project; **this sample is unexecuted**. Real tests should assert exact 403/404 per policy rather than broad `4xx`.

### 10.2. `StepVerifier`: Verifying the Scheduler

```java
@Test
void callableRunsOnBoundedElastic() {
    Mono<String> source = Mono.fromCallable(
            () -> Thread.currentThread().getName())
        .subscribeOn(Schedulers.boundedElastic());

    StepVerifier.create(source)
        .expectNextMatches(name -> name.contains("boundedElastic"))
        .verifyComplete();
}
```

Thread-name assertions work only with default Reactor schedulers; custom schedulers or virtual threads require different checks. This test **does not detect all hidden blocking I/O** in an application.

### 10.3. `BlockHound`: Detecting Certain Blocking Calls

```java
@BeforeAll
static void installBlockHound() {
    BlockHound.install(); // Requires compatible test dependency/JVM.
}

@Test
void sleepOnNonBlockingThreadIsDetected() {
    Mono<String> bad = Mono.just("x")
        .publishOn(Schedulers.parallel())
        .map(value -> {
            try {
                Thread.sleep(10); // Intentionally wrong to test the tool.
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(ex);
            }
            return value;
        });
    StepVerifier.create(bad)
        .expectError(BlockingOperationError.class)
        .verify();
}
```

`BlockHound` requires compatible JDK instrumentation/versions and **does not catch every** blocking SDK/JDBC call. Do not treat a passing run as proof that the system never blocks.

### 10.4. Integration/Load Tests

Hold several controlled slow simulated JDBC calls while calling a lightweight endpoint over real HTTP: measure p95/p99 latency and event-loop delay, comparing with and without offloading. Never use `Thread.sleep` inside handlers just to eyeball measurements.

| Scenario | What to Verify |
|---|---|
| 20–100 GETs with slow JDBC | Health endpoint remains responsive |
| JDBC pool / `boundedElastic` saturation | Bounded queue/bulkhead, clear timeouts/rejections |
| Dependency timeout, client cancel | Do not assume blocking I/O stopped or side effects rolled back |
| Wrong tenant / missing JWT | Accurate 401/403/404, no data leak |
| JPA lazy field + DTO mapping | No entity access outside transaction |
| POST retries | No duplicated effects |
| Stream error after commit | Client handles stream termination without expecting status change |
| `WebClient`/R2DBC | No unnecessary offloading |

Monitor `reactor-http-nio` lag, `boundedElastic` workers/queues, active/pending JDBC pool connections, connection timeouts, and HTTP latency. Never conclude an API is healthy merely because CPU is low or JSON response tests pass.

## 11. Anti-Patterns and Replacements

| Anti-Pattern | Fix |
|---|---|
| `Mono.just(syncCall())`; `defer` without scheduler | `fromCallable` + `subscribeOn(boundedElastic)` |
| `map`/`doOnNext` calling sync I/O | Use `WebClient`/reactive driver or offload in an inner publisher |
| `.block()` in controller | Compose publishers with `flatMap`/`zip` |
| JDBC on `Schedulers.parallel()` | `boundedElastic` for blocking I/O; `parallel` for bounded CPU work |
| Offloading then returning a lazy JPA entity | Synchronous transactional service + DTO mapping |
| Uncontrolled POST retries after timeout | Idempotency key, unique business ID, reconciliation |
| `Mono.timeout` = I/O has stopped | Driver/client timeouts and cancellation policy |
| Reading tenant from `ThreadLocal` after scheduler switch | Reactor Context / verified principal |
| Fire-and-forget `subscribe()` in controller | Return publisher or durable job resource/outbox |
| `BlockHound` reports nothing -> assume done | Measure event-loop delay, DB pools, queues, and load tests |

## 12. Practice Exercises

### A — Fix a Controller Using JPA

```java
@GetMapping("/api/products/{id}")
Mono<ProductView> get(@PathVariable String id) {
    ProductEntity p = jpaRepo.findById(id).orElseThrow();
    return Mono.just(ProductView.from(p));
}
```

Rewrite it to return `Mono<ResponseEntity<ProductView>>`, using a `@Transactional(readOnly=true)` service and `fromCallable + boundedElastic`; preserve tenant auth, 404 Problem Details, and safe DTOs.

### B — Choose the Right Mechanism

Classify a `WebClient` call, a synchronous 300 MB PDF-reading SDK, CPU-heavy payload hashing, and a JPA query into **direct reactive**, **boundedElastic**, **bounded parallel**, or **job queue**. Justify thread and memory costs.

### C — Overload and Timeouts

A DB pool has 10 connections, each query takes 1 second, and the API receives 100 requests/second. Design concurrency limits, queue/rejection rules, JDBC timeouts, HTTP deadlines, and a 429/503 policy; test a lightweight endpoint while 20 JDBC tasks are waiting.

### D — Transactions, Security, and Tests

Explain why `@Transactional` on a method returning `Mono` does not wrap JPA I/O, and why `SecurityContextHolder` `ThreadLocal` breaks after offloading. Write a `WebTestClient` tenant-isolation test, a `BlockHound` test for `Thread.sleep` on `parallel()`, and a load test proving the event loop does not stall.

## 13. Pre-Production Checklist

- [ ] Identified all blocking libraries: JDBC/JPA, `RestTemplate`, sync SDKs, file I/O, `Thread.sleep`, `Future.get`.
- [ ] No `Mono.block()` or manual `subscribe()` in request handlers.
- [ ] Sync libraries isolated using lazy `fromCallable`/`fromRunnable` and `subscribeOn(boundedElastic)`.
- [ ] Preferred `WebClient`, R2DBC, or genuine reactive drivers where appropriate.
- [ ] No JDBC placed on `Schedulers.parallel()` or the Netty event loop.
- [ ] Entire JPA transaction and DTO mapping wrapped in a Spring-proxied blocking service method; no lazy entities returned.
- [ ] Security identity extracted from principal/Reactor Context; tenant and permissions checked in the service.
- [ ] Load limits enforced on schedulers, DB pools, HTTP connections, per-tenant quotas, and bulkheads.
- [ ] Reactive timeouts paired with real DB/SDK timeouts; cancellation never mistaken for rollback.
- [ ] Write retries protected by idempotency/reconciliation so side effects do not repeat.
- [ ] HTTP statuses/error bodies match policy; 401/403 preserve security challenges.
- [ ] No streaming errors handled after commit as if status codes could still be changed.
- [ ] Tests include `WebTestClient`, `StepVerifier`, `BlockHound` where compatible, and load/concurrency tests.
- [ ] Metrics track p95/p99 latency, event-loop delay, `boundedElastic` queue, and DB pools.

## 14. Key Takeaways

**An event loop stays efficient only when every step on it is brief and never holds a thread waiting on synchronous I/O.** A method returning `Mono` or `Flux` **does not guarantee** non-blocking behavior if it invokes JDBC/JPA, sync HTTP SDKs, or `.block()` on the loop. The best solution is a genuine reactive API; when legacy libraries cannot yet be replaced, isolate the exact blocking segment with **`Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())`**.

Thread isolation is only **one part** of correctness: you also need concurrency/queue bounds, dependency timeouts, thread-aligned JPA transactions, tenant authorization via Reactor Context/principal, idempotency on retries, and load-test evidence. Good WebFlux design means **preserving standard REST HTTP contracts and security while shielding the event loop from unnecessary waits**.

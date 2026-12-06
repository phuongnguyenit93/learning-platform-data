# Reactive Streams, Mono, Flux, and Subscription Lifecycle

## 1. Why Does a REST API Need to Understand Subscription?

```http
GET /api/orders/{id}
Accept: application/json

GET /api/orders/{id}/events
Accept: text/event-stream
```

Spring WebFlux can return **`Mono<OrderView>`** when reading a single resource or **`Flux<ProgressEvent>`** when emitting multiple events. The difference is not merely the Java type: **Reactive Streams** defines how a source and a consumer coordinate through **subscription, demand, terminal signals, and cancellation**.

Four pitfalls to avoid: manual `subscribe()` causing the HTTP response to complete before the business operation; `block()` stalling the event loop; two subscriptions repeating side effects; and backpressure not replacing request/stream limits.

This lesson belongs to the **Spring WebFlux** chapter, module **INTEGRATION_API_REST**, connecting Reactive Streams with resources, HTTP statuses, data, security, and Java/Spring testing. Objectives: explain the protocol, distinguish Mono/Flux and cold/hot publishers, control demand/cancellation, compose operators, protect resources by tenant, and test with StepVerifier/WebTestClient.

## 2. Reactive Streams: Publisher, Subscriber, and Subscription

| Interface | Responsibility |
|---|---|
| `Publisher<T>` | Source emitting data to a subscriber |
| `Subscriber<T>` | Receives `onSubscribe/onNext/onError/onComplete` |
| `Subscription` | `request(n)` increases demand; `cancel()` stops emissions |
| `Processor<T,R>` | Combines Subscriber and Publisher; rarely written manually in WebFlux |

```mermaid
sequenceDiagram
  participant S as Subscriber
  participant P as Publisher
  S->>P: subscribe
  P-->>S: onSubscribe(subscription)
  S->>P: request(2)
  P-->>S: onNext(A)
  P-->>S: onNext(B)
  S->>P: request(1)
  P-->>S: onNext(C)
  P-->>S: onComplete
```

Within a subscription: `onSubscribe` arrives before data; `onNext` never exceeds demand; items are **non-null**; `onError` or `onComplete` terminates the stream, after which no more data is emitted. Calling `request(n)` with `n <= 0` violates the protocol—it is not a way to pause. `Long.MAX_VALUE` represents unbounded demand.

`cancel()` asks the source to stop emitting and release resources, but **does not mean an immediate transaction rollback**; signals may already be in flight. Backpressure bounds data **within a single subscription**, unlike **HTTP rate limiting** (requests/second) and **pagination** (result pages).

## 3. Mono and Flux: Element Count, Empty, and Error

| Reactor Type | Item Count | REST Use Case |
|---|---|---|
| `Mono<T>` | 0 or 1 | GET a single order, POST result |
| `Flux<T>` | 0 to many | Lists, SSE, export streams |

```java
Mono<String> one = Mono.just("o-123"); // 1 -> complete
Mono<String> none = Mono.empty();      // complete with no item
Flux<Integer> many = Flux.range(1, 3); // 1, 2, 3 -> complete
```

Both can terminate with `onError` or remain open indefinitely. **Mono does not guarantee a value is always present**, Flux is not infinite by default, and `onNext(null)` is invalid. For a REST GET of a single resource, `Mono.empty()` from a repository should normally be translated into HTTP **404** at the controller/service boundary, rather than silently returning an empty 200 response.

## 4. Assembly Is Not Execution: Laziness and Re-Subscription

```java
AtomicInteger calls = new AtomicInteger();
Mono<Integer> source = Mono.fromSupplier(calls::incrementAndGet);
// Assembly only: calls == 0
source.subscribe(System.out::println); // 1
source.subscribe(System.out::println); // 2
```

Most Reactor sources are **lazy**; each subscription can re-trigger the source and its **side effects**. `Mono.just(expensiveCall())` evaluates the method immediately when constructing the Mono; use `fromSupplier/fromCallable/defer` when deferral is needed.

```java
Mono<OrderView> lazyFind(UUID id) {
    return Mono.defer(() -> repository.findById(id)
        .map(mapper::toView));
}
```

In WebFlux, the framework **subscribes to the publisher returned by the handler** to write the HTTP response. `block()` also subscribes and waits; calling it again may re-create or re-run the source. Do not use Reactor to fake idempotency: creating resources or charging payments still requires **duplicate-request protection at the domain/persistence layer**.

## 5. Demand and Backpressure with BaseSubscriber

`subscribe(value -> ...)` is convenient for small examples but usually requests large/unbounded demand. To **observe `request(n)`**, use `BaseSubscriber`:

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux.range(1, 3)
    .doOnRequest(n -> System.out.println("Demand: " + n))
    .subscribe(new BaseSubscriber<Integer>() {
        @Override
        protected void hookOnSubscribe(Subscription s) {
            request(1);
        }

        @Override
        protected void hookOnNext(Integer value) {
            System.out.println("Received: " + value);
            request(1);
        }

        @Override
        protected void hookOnComplete() {
            System.out.println("Done");
        }
    });
```

The subscriber asks for one element at a time. With a synchronous source like `Flux.range`, emission can happen directly inside the `request` call; do not infer from this example that a background thread is always involved.

**Demand can be altered by operators:** `buffer(10)` may request items upstream in buffer-sized batches; `flatMap` typically uses prefetch/concurrency. Do not assume that a subscriber calling `request(1)` causes every upstream stage to hold at most 1 item. Reactor supports backpressure **within boundaries where sources/operators can cooperate**; it cannot force an external system that pushes uncontrollably to stop producing.

### Bounding Backlogs

In a hot stream, a producer may emit faster than the consumer can process. You must explicitly choose a policy: **bounded buffer**, drop, latest, overflow error, or throttling the source. Each choice trades off data completeness vs. latency. `onBackpressureBuffer` should not be used indiscriminately with unbounded capacity due to RAM growth risks; `onBackpressureDrop` is inappropriate for financial events that must all be processed.

## 6. Cold vs. Hot Publishers

**Cold**: the source typically restarts for each subscriber; **hot**: events may be emitted independently of when a subscriber arrives.

```java
Flux<Integer> cold = Flux.defer(() -> {
    System.out.println("New subscription");
    return Flux.range(1, 3);
});
cold.subscribe(System.out::println);
cold.subscribe(System.out::println);
```

A `Sinks.Many` or shared event-broker source can be hot: late subscribers **do not automatically receive past events**. If replay or buffering is needed, you must define retention, overflow, and cancellation rules.

Do not infer cold vs. hot merely from the `Mono/Flux` type; operators such as `share`, `cache`, or `replay` change this behavior. **Caching data per user/tenant** requires proper scoping and TTLs to prevent leaking responses across subscribers.

## 7. Subscription Lifecycle, Dispose, and Cancellation

Calling `subscribe()` in a standalone application returns a `Disposable`; `dispose()` requests cancellation. In a WebFlux controller, **the runtime owns the HTTP subscription**—do not subscribe manually.

```java
Disposable handle = Flux.interval(Duration.ofSeconds(1))
    .doOnSubscribe(s -> System.out.println("Subscribe"))
    .doOnRequest(n -> System.out.println("Demand: " + n))
    .doOnCancel(() -> System.out.println("Cancel"))
    .doFinally(s -> System.out.println("Finally: " + s))
    .subscribe(System.out::println);
handle.dispose(); // illustrates when a standalone client loses interest
```

`doOnError` **only observes** errors—it does not recover; `doFinally` receives `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`, aiding metrics and cleanup. Closing an SSE connection can cancel upstream, though propagation depends on the source/runtime; **cancel does not mean DB rollback or cancelling an already enqueued job**. Side effects that must continue after the client leaves the page need their own independent lifetime.

## 8. WebFlux HTTP Lifecycle

```mermaid
sequenceDiagram
  participant C as Client
  participant W as WebFlux
  participant H as Handler
  participant R as Reactive IO
  C->>W: GET /api/orders/{id}
  W->>H: Call handler
  H-->>W: Mono<OrderView>
  W->>R: Subscribe/demand
  R-->>W: onNext + onComplete
  W-->>C: 200 JSON
```

**Wrong:** fire-and-forget inside a handler:

```java
@PostMapping("/api/orders")
Mono<Void> wrong(@RequestBody CreateOrderInput input) {
    repository.save(mapToEntity(input)).subscribe();
    return Mono.empty(); // may complete before DB commit
}
```

**Right:** return the Publisher so HTTP receives completion or errors:

```java
@PostMapping("/api/orders")
Mono<OrderView> better(@RequestBody CreateOrderInput input) {
    return repository.save(mapToEntity(input))
        .map(mapper::toView);
}
```

The `better` example only demonstrates composition; production also requires `201 + Location`, validation, and auth/idempotency. WebFlux can run on Netty or a compatible Servlet container; **blocking JDBC does not become non-blocking** just by wrapping it in a Mono.

## 9. Map, flatMap, concatMap, and Other Operators

| Operator | Meaning / Pitfall |
|---|---|
| `map` | Synchronous transformation, **no blocking/network** |
| `flatMap` | Flattens inner publishers; concurrency can change ordering |
| `concatMap` | Preserves order and processes inner publishers sequentially |
| `flatMapSequential` | Concurrent execution but emits in order; uses buffering |
| `filter` | Selects items, **does not replace authorization** |
| `zip` | Combines results; an empty source can prevent emission |
| `collectList` | Collects the entire Flux; risks high RAM usage |
| `take(n)` | Takes a bounded number of items, typically cancels the rest |

```java
Flux<OrderView> views = Flux.fromIterable(orderIds)
    .flatMap(id -> orderService.findVisible(tenantId, id), 8);
```

`8` caps concurrent inner publishers **within the operator**, not total HTTP requests across the server. If order matching `orderIds` matters, use `concatMap` or bounded `flatMapSequential`. To call an API returning `Mono`, use `flatMap(id -> reactiveClient.fetch(id))`, not `map(id -> reactiveClient.fetch(id).block())` on the event loop.

## 10. Schedulers Do Not Make I/O Non-Blocking

`subscribeOn` affects the subscription/upstream context; `publishOn` switches context for downstream operators. `Schedulers.parallel()` suits short CPU work; `Schedulers.boundedElastic()` helps isolate **a limited set of blocking calls** until libraries are replaced.

```java
Mono<Customer> fromLegacy(String id) {
    return Mono.fromCallable(() -> legacyRepository.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

This **does not turn JDBC into reactive I/O** and does not create unbounded threads. You must monitor queues, pools, and timeouts; for reactive DB access, consider R2DBC and reactive transactions. Do not use `Thread.sleep` in operators to wait: prefer `Mono.delay`/`timeout`/retry policies. Do not expect imperative `@Transactional` to behave like a reactive transaction across thread switches.

## 11. onError Is Terminal, Not an Item

```java
Mono<OrderView> view = orderService.findVisible(tenantId, orderId)
    .switchIfEmpty(Mono.error(
        new ResponseStatusException(HttpStatus.NOT_FOUND)))
    .timeout(Duration.ofSeconds(3))
    .doOnError(metrics::recordFailure);
```

`switchIfEmpty` handles **absence of items**; `onErrorMap` transforms error types; `onErrorResume` emits a fallback; `timeout` enforces a deadline; `retryWhen` **resubscribes** and may therefore repeat side effects. `doOnError` only observes—it does not swallow the error.

Do not use `onErrorResume(e -> Mono.empty())` to turn DB errors into 404. Bounded retries for `GET` on network/503 errors can make sense, but **do not blindly retry POST**, 400, 403, or conflicts. Cancellation **differs** from `onError` and `onComplete`; observe `doFinally(CANCEL)`, clean up upstream resources, and do not assume transaction rollback.

## 12. WebFlux REST Controller: Mono for a Single Resource

Java 17+/Spring WebFlux example combining DTOs, a reactive service, and Spring Security. This is an **intentional snippet**, not a standalone compilable project; it assumes `OrderService` exposes reactive methods and Spring Security has authenticated the JWT:

```java
import java.net.URI;
import java.util.List;
import java.util.UUID;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import reactor.core.publisher.Mono;

record OrderLineInput(@NotBlank String sku, @Min(1) int quantity) {}
record CreateOrderInput(
    @NotEmpty List<@Valid OrderLineInput> items
) {}
record OrderView(UUID id, String status) {}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping(path = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    Mono<OrderView> get(
            @PathVariable UUID id,
            @AuthenticationPrincipal Jwt jwt) {

        String tenant = jwt.getClaimAsString("tenant_id");
        return orders.findVisible(tenant, id)
            .switchIfEmpty(Mono.error(
                new ResponseStatusException(HttpStatus.NOT_FOUND)));
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    Mono<ResponseEntity<OrderView>> create(
            @Valid @RequestBody CreateOrderInput input,
            @RequestHeader("Idempotency-Key") String key,
            @AuthenticationPrincipal Jwt jwt) {

        String tenant = jwt.getClaimAsString("tenant_id");
        return orders.createAuthorizedIdempotently(tenant, key, input)
            .map(view -> ResponseEntity
                .created(URI.create("/api/orders/" + view.id()))
                .body(view));
    }
}
```

Here:
- `Mono<OrderView>` for `GET` carries at most one resource; `switchIfEmpty` leads to 404.
- `POST` **returns** `Mono<ResponseEntity<OrderView>>` so Spring subscribes, waits for success, and then sends `201 + Location`; there is no `subscribe()` inside the handler.
- `@Valid` validates the request body in the WebFlux flow; if using `Mono<CreateOrderInput>` as the parameter, verify differences in **deferred body validation** and error handling.
- `tenant_id` is extracted from a **valid, verified JWT**, though production must also validate required claims, permissions/scopes, and tenant mapping per policy. `orders.findVisible` must enforce tenant isolation inside the query, not merely compare IDs in the controller.
- `OrderService` needs real reactive I/O, domain transactions, and idempotency key storage; annotations alone do not guarantee those properties.

Avoid placing domain logic or DB writes inside `doOnNext` because this hook can run again on retry/resubscribe and is not a reliable transaction boundary.

## 13. Flux and HTTP: A JSON Array Is Not SSE

Resource list example:

```java
@GetMapping(path = "/api/orders", produces = MediaType.APPLICATION_JSON_VALUE)
Flux<OrderView> list(@AuthenticationPrincipal Jwt jwt) {
    return orders.findAllVisible(jwt.getClaimAsString("tenant_id"));
}
```

Clients can receive a JSON array. **Do not assume every `onNext` is flushed immediately over the network** when the media type is `application/json`: the codec may need to format a complete JSON structure, buffer, or choose a write strategy based on the media type. Returning a `Flux` response body does not automatically mean "real-time events".

For progress notifications, use **Server-Sent Events**:

```java
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.http.MediaType;
import reactor.core.publisher.Flux;

@GetMapping(
    path = "/api/orders/{id}/events",
    produces = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<ServerSentEvent<ProgressView>> events(
        @PathVariable UUID id,
        @AuthenticationPrincipal Jwt jwt) {

    String tenant = jwt.getClaimAsString("tenant_id");
    return eventService.authorizedEvents(tenant, id)
        .map(progress -> ServerSentEvent.<ProgressView>builder(progress)
            .id(Long.toString(progress.sequence()))
            .event("progress")
            .build());
}
```

HTTP example:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

id: 41
event: progress
data: {"state":"RUNNING","percent":70}

id: 42
event: progress
data: {"state":"SUCCEEDED","percent":100}
```

The `events` code is an **illustrative fragment** placed inside a controller with `eventService`, `ProgressView`, and required imports. In production, you need a reconnect/`Last-Event-ID` policy, heartbeats, retention/replay, timeouts, limits against opening too many streams, and **authorization on each event source**. Cancellation when a client closes SSE should release the source; if business-critical events must not be lost, use a queue/event store with appropriate delivery semantics rather than treating SSE as durable storage.

## 14. WebClient Is a Reactive HTTP Client

```java
Mono<OrderView> loadOrder(UUID id) {
    return webClient.get()
        .uri("/api/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderView.class)
        .timeout(Duration.ofSeconds(3));
}
```

A request typically executes when the Publisher is **subscribed**. `retrieve()` converts HTTP 4xx/5xx into error signals by default; it **does not retry automatically**. A cold Publisher with two subscriptions may send two HTTP requests.

Handle 404/401/403, 429/503 + `Retry-After`, and network timeouts with explicit policies, and enforce a **retry budget/deadline**. Avoid `block()` inside WebFlux handlers; `bodyToFlux` fits genuinely streaming sources, whereas `bodyToMono(List.class)` can buffer the entire response and lose memory bounds.

## 15. Reactor Context, Authentication, and Authorization

A reactive pipeline can switch threads; **ThreadLocal principal/MDC values are not guaranteed to survive** across `publishOn` or async boundaries.

```java
Mono<String> sample = Mono.deferContextual(ctx ->
    Mono.just(ctx.getOrDefault("correlationId", "missing")));

sample.contextWrite(Context.of("correlationId", "demo-123"))
    .subscribe(System.out::println);
```

`Context` is metadata tied to a **subscription**, not an independent authentication source. Reactive Spring Security uses `ReactiveSecurityContextHolder` with `SecurityWebFilterChain`; trust only verified identity/tenant claims. Never trust a self-asserted `X-Tenant-ID` header as ownership.

- Every GET/SSE stream requires object-level authorization in the service/repository.
- Do not share `cache()/Sinks` across tenants without proper partitioning/filtering.
- Limit active streams/user in addition to request rate limits; backpressure does not replace quotas.
- When permissions are revoked mid-stream, define a policy for re-checking, reconnecting, or TTL.
- CORS/CSRF do not replace authentication/authorization, especially with cookie auth.
- Do not log tokens, PII, or sensitive bodies, and do not put user IDs into high-cardinality metrics.

## 16. Buffers and Memory: Reactive Does Not Prevent Overload Automatically

- `collectList()` on an infinite stream never completes and can exhaust RAM.
- `buffer/window` and operator prefetch alter demand and must have size limits.
- `flatMap` needs a concurrency cap; `Flux.interval` can fail with overflow if demand is lacking.
- Hot sources that do not respect backpressure must have bounded buffer/drop/latest/error policies.
- Never **drop** financial events that require guaranteed processing; use durable queues and acknowledgements.
- Do not call `subscribe()` inside `map/doOnNext` to trigger secondary I/O; use `flatMap` so errors and cancellation propagate.
- Slow clients still consume HTTP connections and write buffers, requiring timeouts and quotas.

For large collections, **pagination/cursors** usually provide a clearer contract than returning a Flux of hundreds of thousands of elements. SSE/progress updates and incremental exports are cases where streaming shines.

## 17. Testing Reactive Streams with StepVerifier

`StepVerifier` in `reactor-test` lets you verify **signals and demand**, not only final values:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(Flux.just(1, 2, 3), 0)
    .thenRequest(1)
    .expectNext(1)
    .thenRequest(2)
    .expectNext(2, 3)
    .verifyComplete();
```

This test verifies that the Flux emits nothing when initial demand is 0, then fulfills the exact requested amounts. For custom sources/operators, add cancellation assertions to verify cleanup.

### Testing Time with Virtual Schedulers

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofSeconds(1)).take(2))
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(2))
    .expectNext(0L, 1L)
    .verifyComplete();
```

`withVirtualTime` avoids waiting two real seconds; **a Publisher with time-based operators must be created inside the supplier** so the virtual scheduler is used properly. Do not use `Thread.sleep`, which creates flaky tests.

### Testing Cancellation

```java
AtomicBoolean cancelled = new AtomicBoolean();

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1))
            .doOnCancel(() -> cancelled.set(true)))
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(0L)
    .thenCancel()
    .verify();

assertTrue(cancelled.get());
```

This is a test fragment requiring imports for `AtomicBoolean`, `assertTrue`, and the Reactor Test library. It verifies that a source observes cancellation; **it does not prove that a DB transaction or external HTTP request rolled back**.

## 18. WebTestClient: Testing HTTP, Security, and Streaming

`StepVerifier` tests a Publisher chain; `WebTestClient` tests **REST behavior over an HTTP/WebFlux exchange**, including status, headers, and body:

```java
webTestClient.get()
    .uri("/api/orders/{id}", id)
    .headers(h -> h.setBearerAuth(testToken))
    .exchange()
    .expectStatus().isOk()
    .expectHeader().contentTypeCompatibleWith("application/json")
    .expectBody()
    .jsonPath("$.id").isEqualTo(id.toString());
```

This is a test snippet: `webTestClient` is configured against a real application context/server, and `testToken` is a fixture token with appropriate claims/permissions; for security tests, supported mock JWT configurations can be used. **Never use real tokens in documentation or test logs.**

Minimum matrix:

| Scenario | Expectation |
|---|---|
| GET resource belonging to valid tenant | 200 JSON matching schema |
| GET resource of another tenant | 403/404 per contract, no body leak |
| GET without token | 401 per security config |
| GET non-existent ID | 404, not turned into a contract-breaking empty `Mono.empty -> 200` |
| Valid POST | 201 + `Location`, **one** logical create |
| Invalid POST input | 400/422 per contract, no side effects |
| WebClient hits 503/network timeout | Enforced deadline, retries only on appropriate errors |
| Multi-event SSE | Proper `text/event-stream` and event data/order per policy |
| Client cancels SSE | Source unsubscribed/cleaned up properly |
| Two subscriptions to one source | Side effects repeated or deduplicated as designed |
| Oversized payload / fast hot publisher | Bounded memory/concurrency, explicit overflow policy |
| Mid-stream error | Terminal error, no further `onNext` from that subscription |

To test SSE, bind `WebTestClient` to an appropriate running server/handler and consume the stream boundedly via `take(n)`/`StepVerifier` or cancellation. **Do not call `collectList()` on an infinite stream** in integration tests. When verifying TCP disconnects or proxy behavior, use real integration tests rather than only testing an in-memory Publisher.

## 19. Observing Subscriptions Properly

Measure HTTP RPS, **active subscriptions/streams**, buffers/overflows, downstream latency, completions/errors/cancellations, and stream counts per tenant. `doFinally` can distinguish `ON_COMPLETE`/`ON_ERROR`/`CANCEL`, but **cancel does not mean the job completed**. Once SSE headers have been sent, an error may terminate the stream rather than returning a fresh HTTP 500.

Avoid using tokens, full order IDs, or PII in high-cardinality metric labels; Reactor Context helps carry correlation metadata, but does not automatically mask logs.

## 20. Anti-Patterns and Fixes

| Anti-Pattern | Fix |
|---|---|
| `subscribe()` in controller | **Return** the composed Publisher |
| `block()` on event loop | Reactive I/O or `boundedElastic` for a blocking bridge |
| `Mono.just(blockingCall())` | Move into `fromCallable` + appropriate scheduler |
| Swallowing all errors via `onErrorResume(Mono.empty())` | Map 404 specifically; preserve 5xx errors |
| Arbitrarily retrying POST with `retryWhen` | Idempotency + deadline/budget |
| `collectList` on an unbounded stream | Bounded consumption/streaming |
| Unbounded/unordered `flatMap` | Concurrency cap, `concatMap` when order matters |
| Backpressure replacing rate limiting | HTTP request quotas + active stream limits |
| Hot sink shared across all tenants | Authorize + partition/filter |
| Treating cancel as rollback | Domain transaction/cancellation semantics |
| ThreadLocal principal in pipeline | Reactive Spring Security + Context |
| Treating JSON array `Flux` as SSE | `text/event-stream` per contract |
| Not testing errors/cancellation | StepVerifier/WebTestClient integration tests |

## 21. Exercise: Streaming Report Export Progress

An application has `POST /api/report-jobs` and `GET /api/report-jobs/{id}/events`. The worker runs for several minutes; the user may close the SSE stream.

1. Diagram the signals `subscribe -> request(n) -> onNext -> complete/error/cancel`.
2. Why does submission use `Mono<ResponseEntity<JobView>>` while progress uses `Flux<ServerSentEvent<ProgressView>>`?
3. Write a controller that **returns a Publisher** without manual `subscribe/block`; secure it with JWT and job owner/tenant checks.
4. Choose cold/hot for the event source, heartbeats, `Last-Event-ID`, and replay/retention on reconnect.
5. Set a bounded overflow policy and limit streams/tenant; do not drop events that must be processed.
6. Write StepVerifier tests for demand, terminal/error signals, cancellation, and virtual time.
7. Write WebTestClient tests for 401, cross-tenant 404, SSE media type, and client disconnect.
8. Explain **whether cancelling SSE cancels the job** and what happens if a DB-writing publisher is subscribed twice.

**Hint:** A POST that only accepts a job should return `202 + Location` once the job is durably stored; SSE has a separate lifetime from the worker. If replay is not supported, clients must read the status resource after reconnecting. Do not rely on HTTP cancellation as a business rollback mechanism.

## 22. WebFlux Endpoint Release Checklist

- [ ] `Mono` for 0..1, `Flux` for 0..N; lazy subscription/terminal signals understood.
- [ ] No manual `subscribe` in handlers and no `block` on the event loop.
- [ ] No null emissions; `request(n)`/cancel/backpressure respected.
- [ ] Cold/hot, replay, and re-subscription side effects explicitly contracted.
- [ ] Bounded buffers/concurrency plus separate HTTP rate/stream quotas.
- [ ] Errors, empty results, and timeouts mapped to proper status codes/Problem Details.
- [ ] Cancellation releases resources; cancel is not treated as rollback.
- [ ] DTOs/validation, 201/202/404/5xx, `Location`, and SSE content types are accurate.
- [ ] Reactive Spring Security + tenant authorization genuinely enforced.
- [ ] Reactor Context holds no secrets and does not trust self-asserted tenants.
- [ ] StepVerifier tests demand, errors, cancellation, and virtual time.
- [ ] WebTestClient tests auth, HTTP errors, SSE, and disconnects.
- [ ] Proxy timeouts, reconnect/heartbeats, and metrics/PII safeguards verified.

## 23. Conclusion

**Reactive Streams is a contract about signals and demand**, not merely the syntax of "returning Mono/Flux". A `Publisher` emits when subscribed and given demand according to the source's rules; `Mono` carries 0–1 items, `Flux` carries 0–N items; `onComplete`, `onError`, or cancellation marks how the observed lifecycle ends. Choices around cold/hot, backpressure, retries, and scheduling determine correctness and operational cost.

With **Spring WebFlux**, **return the pipeline for the framework to subscribe**, do not detach work via `subscribe()`, and do not accidentally block the event loop. Combine resource/tenant authorization, HTTP statuses/headers, SSE contracts, and load limits; test both **Reactor signals with StepVerifier** and **HTTP behavior with WebTestClient**. This approach preserves asynchronous efficiency without compromising the security or reliability of your REST API.

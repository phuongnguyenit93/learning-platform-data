# Verifying Completion, Errors, Cancellation, and Timeouts

## 1. Why Must Tests Cover the Full Reactive Stream Lifecycle?

In a Spring WebFlux application, an API can return `Mono<OrderView>` or `Flux<OrderEvent>`. An assertion checking only the first element is not enough: a stream may emit extra unexpected data, never complete, terminate with an error after emitting several items, or keep holding resources even after the client stops reading. When calling a database, Kafka, or external HTTP services, these cases can keep connections open too long, leave transactions unfinished, or let retry work keep running after the test has finished.

In the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, learners design integration tests to verify real interactions across **API, service, database, messaging, and external dependencies**. This lesson belongs to the **WebFlux and Reactive** chapter and uses **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** to build stable test suites in CI. Its direct focus is **verifying completion, errors, cancellation, and timeouts** at reactive boundaries.

After this lesson, you will be able to:

- Precisely distinguish `onComplete`, `onError`, `cancel()`, and `timeout`; identify which signals flow downstream and which propagate upstream.
- Write `StepVerifier` assertions for values, ordering, successful completion, errors, and subscription cancellation.
- Use virtual time when testing scheduler-based operators **without real I/O**.
- Test Spring WebFlux with `WebTestClient`, distinguishing application-context binding from an HTTP server on a real port.
- Handle `WebClient` 4xx/5xx HTTP errors, connection failures, read timeouts, and cancellation according to contract.
- Verify reactive database transactions with PostgreSQL/R2DBC Testcontainers and observe committed state.
- Avoid hung tests, missed events, connection leaks, and fixture leaks under parallel CI runs.

**Core principle:** testing a reactive publisher must explicitly state **which values appear, how it terminates, how long it takes, and what tasks/resources remain after completion or cancellation**.

## 2. The Reactive Streams Model: Signals and Control

A `Publisher` emits data to a `Subscriber` through a `Subscription`. In Reactor, `Mono<T>` represents a source of **0 or 1 element**; `Flux<T>` represents **0 to many elements**. The subscriber requests items via `request(n)` and can cancel via `cancel()`.

Key signals:

| Event | Direction | Meaning | Property |
| --- | --- | --- | --- |
| `onSubscribe(subscription)` | Publisher → subscriber | Interaction starts | Subscriber receives `request/cancel` control |
| `request(n)` | Subscriber → upstream | Requests up to $n$ elements at this step | Backpressure mechanism |
| `onNext(value)` | Publisher → subscriber | Emits one element | Must not occur after a terminal signal |
| `onComplete()` | Publisher → subscriber | Successful completion | Terminal signal; no further `onNext` |
| `onError(throwable)` | Publisher → subscriber | Error termination | Terminal signal; replaces `onComplete` |
| `cancel()` | Subscriber → upstream | Subscriber no longer wants data | **Not** a downstream `onComplete` or `onError` |

```mermaid
sequenceDiagram
    participant S as Subscriber / StepVerifier
    participant P as Reactor Publisher
    P->>S: onSubscribe(subscription)
    S->>P: request(1)
    P->>S: onNext(order)
    alt Success
        P->>S: onComplete()
    else Error
        P->>S: onError(cause)
    else Client stops
        S->>P: cancel()
        Note over S,P: No mandatory downstream terminal signal
    end
```

**A valid subscription never emits both `onComplete` and `onError`.** From the subscriber's view, they are mutually exclusive terminations. Cancellation is an upstream action from the consumer; it is not an error that the server "returns" like HTTP 500.

### 2.1. Terminal Signals vs. Cleanup Callbacks

Reactor provides observation hooks:

- `doOnComplete(...)`: invoked on `Flux` when upstream completes normally.
- `doOnSuccess(...)`: used on `Mono` on success; for `Mono.empty()`, the success argument is `null`.
- `doOnError(...)`: observes an error without turning the error into success.
- `doOnCancel(...)`: observes cancellation; does not mean all side effects were rolled back.
- `doFinally(signalType -> ...)`: observes termination via `ON_COMPLETE`, `ON_ERROR`, or `CANCEL` **at the position where the hook sits in the operator chain**.

`doFinally` is convenient for releasing resources or recording telemetry, yet when cleanup is asynchronous or can fail, prefer resource-management constructs with explicit contracts such as `usingWhen` to handle completion, errors, and cancellation rather than launching fire-and-forget async tasks inside a hook.

### 2.2. Timeout Is Not a Native Reactive Streams Signal

`timeout(Duration)` is an **operator**: when no signal arrives within the deadline monitored by the operator, it typically **cancels upstream** and emits `onError(TimeoutException)` downstream. Thus the same timeout can produce:

```text
Upstream sees: cancel
Downstream sees: onError(TimeoutException)
```

If a fallback is configured (e.g., `timeout(duration, fallbackPublisher)`), downstream can receive fallback data followed by `onComplete` instead of `onError`. Tests must verify the **application's specific policy** rather than assuming every timeout produces HTTP 504.

## 3. Cold Publishers, Subscriptions, and Deferred Execution

Many Reactor publishers are **cold**: work may not run when you merely assemble the pipeline. It is triggered when a subscriber subscribes. This causes many broken tests:

```java
Mono<Order> saved = orderRepository.save(order);
// Without a subscription, the reactive DB call may not have executed yet.

StepVerifier.create(saved)
    .assertNext(value ->
        assertThat(value.getExternalId()).isEqualTo(order.getExternalId()))
    .verifyComplete();
```

This test both creates a subscriber and verifies `onNext` and `onComplete`. Simply calling `save()` and asserting database changes is insufficient in a real R2DBC system.

`Flux`/`Mono` also have **hot** or multicasting sources (e.g., `Sinks.Many`, `share()`). With hot sources, events can be emitted before a subscriber attaches, causing a test that subscribes too late to miss them.

| Source type | Common trait | Implication for tests |
| --- | --- | --- |
| Cold `Mono.fromCallable(...)` | Executes per subscription per operator | Subscribe via `StepVerifier` to trigger |
| Cold R2DBC DB query | Query runs on subscribe | Each subscription can issue another DB call |
| `Flux.interval(...)` | Emits via scheduler after subscription | Can use virtual time if built inside supplier |
| Hot shared publisher | Can emit before test subscribes | Coordinate subscribe/readiness before acting |
| Kafka listener / HTTP SSE | Lifecycle extends beyond test subscriber | Requires readiness, correlation IDs, and scoped cleanup |

**Trap:** a test subscribing twice to the same cold `Mono` with side effects can trigger order creation or HTTP calls **twice**. To assert the same result without re-executing, redesign the fixture or use intentional caching; never add `cache()` to production code just for test convenience.

## 4. `StepVerifier`: Verifying Intentional Completion

`StepVerifier` from `reactor-test` is the core tool for checking signal sequences. Full example of a single-value `Mono`:

```java
@Test
void givenExistingOrder_whenLoading_thenEmitsOneValueAndCompletes() {
    Mono<OrderView> result =
        Mono.just(new OrderView("order-1", "PENDING"));

    StepVerifier.create(result)
        .assertNext(order -> {
            assertThat(order.orderId()).isEqualTo("order-1");
            assertThat(order.status()).isEqualTo("PENDING");
        })
        .expectComplete()
        .verify(Duration.ofSeconds(3));
}
```

Assume `OrderView` is a sample Java record. If no item arrives, values mismatch, extra items appear, or the publisher errors instead of completing, `StepVerifier` must fail. `verify(Duration)` bounds test duration instead of letting a CI job wait forever.

### 4.1. `Mono.empty()` Is Success Without an Item

```java
@Test
void givenUnknownId_whenFinding_thenCompletesWithoutValue() {
    Mono<OrderView> result = Mono.empty();

    StepVerifier.create(result)
        .expectComplete()
        .verify(Duration.ofSeconds(3));
}
```

`Mono.empty()` is not the same as `Mono.error(new NotFoundException(...))`. If the service contract says "unknown ID = empty" and the controller maps that to HTTP 404, test the service separately with `verifyComplete()` and the controller with `WebTestClient` asserting 404. Do not blur both boundaries into one assertion and ignore the distinction.

### 4.2. Multi-Element `Flux` and Deterministic Ordering

```java
@Test
void givenTwoEvents_whenReadingHistory_thenEmitsBothAndCompletes() {
    Flux<String> events = Flux.just("CREATED", "CONFIRMED");

    StepVerifier.create(events)
        .expectNext("CREATED")
        .expectNext("CONFIRMED")
        .expectComplete()
        .verify(Duration.ofSeconds(3));
}
```

If a source can emit out of order (for instance, `flatMap` over concurrent I/O), do not assert an assumed order. When ordering is part of the contract, use operators or designs that guarantee order and keep strict assertions. When ordering is **not** part of the contract, consider `recordWith`, `expectNextMatches`, or appropriate set-based checks.

### 4.3. `Flux.empty` vs. `Flux.never`

```java
StepVerifier.create(Flux.<String>empty())
    .verifyComplete();
```

`Flux.empty()` finishes immediately. By contrast, `Flux.never()` **emits no `onNext`, `onError`, or `onComplete`**: calling `verifyComplete()` on it without a timeout can hang. To verify a stream emits nothing for a period, use a timeout or virtual time and **actively cancel**.

## 5. Verifying Errors: Errors Must Terminate the Stream Per Contract

In Reactor, an error is a terminal `onError` signal, not an "error value" mixed into `onNext` unless the domain explicitly defines a wrapper. An error signal can occur before or after several items.

### 5.1. Error Before the First Value

```java
@Test
void givenDuplicateExternalId_whenSaving_thenFailsWithConflict() {
    Mono<OrderView> result =
        Mono.error(new DuplicateOrderException("externalId exists"));

    StepVerifier.create(result)
        .expectErrorMatches(error ->
            error instanceof DuplicateOrderException
                && error.getMessage().contains("externalId"))
        .verify(Duration.ofSeconds(3));
}
```

This is a signal test for a domain example; to prove a real PostgreSQL unique constraint, use Testcontainers and a real R2DBC repository, creating a duplicate fixture in explicit transactions. A self-constructed `Mono.error(...)` test does not prove database behavior.

### 5.2. Error After Partial Data

```java
@Test
void givenStreamFailsAfterOneEvent_thenSubscriberSeesPartialDataAndError() {
    Flux<String> result = Flux.concat(
        Flux.just("CREATED"),
        Flux.error(new IllegalStateException("stream unavailable"))
    );

    StepVerifier.create(result)
        .expectNext("CREATED")
        .expectErrorMatches(error ->
            error instanceof IllegalStateException
                && error.getMessage().contains("unavailable"))
        .verify(Duration.ofSeconds(3));
}
```

This matters especially for **Server-Sent Events (SSE)**: HTTP headers and status may already have been sent before the publisher fails. Once a response is partially committed, the server cannot arbitrarily switch the HTTP status to 500 and emit a standard JSON error body. Define a contract for mid-stream failures: closing the stream, emitting a structured error event, or supporting reconnect/replay.

### 5.3. `onErrorResume` Can Cause False-Positive Passes

```java
Mono<OrderView> result = repository.findById(orderId)
    .onErrorResume(error -> Mono.empty());
```

This turns **every repository error** into `Mono.empty()`, making data corruption, timeouts, or DB outages look like "not found". Under strict business contracts, fall back only on intentional error types:

```java
Mono<OrderView> result = repository.findById(orderId)
    .onErrorResume(
        InventoryTemporarilyUnavailable.class,
        error -> cachedOrderView(orderId)
    );
```

`cachedOrderView` is only an illustrative helper, and whether fallback is valid depends on the API. Tests must prove **which errors trigger fallback and which still propagate as errors**, avoiding blanket `onErrorReturn` or `onErrorComplete` that hide infrastructure failures.

### 5.4. A Java Exception Differs from a 4xx/5xx HTTP Response

`WebClient.retrieve()` typically maps HTTP 4xx/5xx to `WebClientResponseException` unless custom status handling is configured. If you use `exchangeToMono`, response status and body mapping must be implemented explicitly. Connection refused, DNS failures, and TLS handshake failures have no valid HTTP response; they usually surface through exceptions such as `WebClientRequestException`.

**Tests must verify server HTTP status, client error signals, and business state**, rather than equating all three.

## 6. Cancellation: The Subscriber Stops, the Publisher Does Not "Succeed"

Cancellation happens when a client closes an SSE connection, navigates away, aborts an in-flight HTTP request, or an operator like `take(n)` collects enough items. `cancel()` travels downstream to upstream, not as an `onComplete` sent upstream.

### 6.1. Verifying Cancellation with `StepVerifier`

```java
@Test
void givenContinuousEvents_whenClientCancels_thenUpstreamIsCancelled() {
    AtomicBoolean cancelled = new AtomicBoolean(false);

    StepVerifier.withVirtualTime(() ->
            Flux.interval(Duration.ofSeconds(1))
                .doOnCancel(() -> cancelled.set(true))
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(2))
        .expectNext(0L, 1L)
        .thenCancel()
        .verify();

    assertThat(cancelled).isTrue();
}
```

What this test proves: when `StepVerifier` cancels, the publisher's `doOnCancel` hook observes that signal. It **does not yet prove** an HTTP server in another process saw a TCP disconnect or a database query stopped. To prove propagation across HTTP, run a real-network integration test and observe the server side.

### 6.2. Be Careful with `doFinally` and Hook Placement

```java
AtomicReference<SignalType> finalSignal = new AtomicReference<>();

Flux<Long> stream = Flux.interval(Duration.ofMillis(100))
    .doFinally(finalSignal::set);

StepVerifier.create(stream)
    .expectNext(0L)
    .thenCancel()
    .verify(Duration.ofSeconds(5));

assertThat(finalSignal).hasValue(SignalType.CANCEL);
```

This pattern shows `doFinally` observing `CANCEL`. For publishers or operators running on other schedulers, cleanup callbacks and assertions on observed variables can race: use proper synchronization signals or bounded Awaitility rather than a flaky immediate read. `doOnTerminate` does not replace `doFinally` for cancellation because termination callbacks exclude cancel.

### 6.3. What Does `take(n)` Do?

```java
Flux<Long> limited = Flux.interval(Duration.ofMillis(100))
    .take(3);

StepVerifier.create(limited)
    .expectNext(0L, 1L, 2L)
    .verifyComplete();
```

To the subscriber, `take(3)` emits `onComplete` after three items; toward an infinite upstream, it **cancels upstream** to stop receiving more. Thus the same workflow can observe **downstream complete** and **upstream cancel** depending on hook placement. Tests must not treat those two terms as synonymous or contradictory.

### 6.4. Cancellation Does Not Revert Committed Side Effects

A client canceling after the server committed an order in PostgreSQL **does not automatically undo the committed transaction**. Cancellation may release subscriptions/connections or attempt to interrupt incomplete work, yet external side effects like a published Kafka event, an HTTP call to Inventory, or a committed transaction may still stand.

For order-creation APIs, use idempotency keys and reconciliation so clients can retry safely after timeouts or cancellations. Do not write `clientCancels_thenDatabaseMustBeEmpty` unless that is truly the contract and the architecture ensures the transaction has not committed at cancellation time.

## 7. Timeouts in Reactor: Distinct Policies

The word "timeout" spans multiple layers:

| Type | Where applied | Symptom | Can use virtual time? |
| --- | --- | --- | --- |
| `Mono.timeout(Duration)` or `Flux.timeout(...)` | Reactor operator | Upstream canceled; downstream gets `TimeoutException` if no fallback | Yes, with virtualized scheduler |
| `StepVerifier.verify(Duration)` | Test wait limit | Test fails if verification did not finish | Does not replace app timeout operator |
| TCP connect timeout | HTTP client socket connect | Connection not established in time | No: needs real networking |
| HTTP response/read timeout | HTTP client/transport | Socket open but no data in time | No: needs real I/O/scheduler |
| Gateway/server request timeout | Proxy/gateway/web server | Error HTTP response or connection closed per policy | Needs real HTTP test |
| Workflow deadline | Async flow across Kafka/DB | Order remains `PENDING` past SLA | Use polling/clock tests per contract |

Do not test read timeouts merely by calling `Mono.never().timeout(...)`; that is an **operator test**, not proof that WebClient/Netty enforces socket read timeouts.

### 7.1. Timeout Operator Emitting an Error

```java
@Test
void givenNeverCompletingPublisher_whenTimedOut_thenEmitsTimeoutError() {
    Mono<String> result = Mono.<String>never()
        .timeout(Duration.ofSeconds(5));

    StepVerifier.withVirtualTime(() ->
            Mono.<String>never()
                .timeout(Duration.ofSeconds(5))
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(5))
        .expectError(TimeoutException.class)
        .verify();
}
```

The leading `result` variable illustrates the production pipeline shape; the `Supplier` inside `withVirtualTime` **reconstructs the publisher and operator** so the scheduler is controlled by virtual time. In real tests, construct only the pipeline being verified instead of building an unused one.

### 7.2. Timeout with Fallback

```java
@Test
void givenSlowDependency_whenTimedOut_thenReturnsCachedFallback() {
    Mono<String> result = Mono.<String>never()
        .timeout(
            Duration.ofSeconds(3),
            Mono.just("CACHED")
        );

    StepVerifier.withVirtualTime(() ->
            Mono.<String>never()
                .timeout(Duration.ofSeconds(3), Mono.just("CACHED"))
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(3))
        .expectNext("CACHED")
        .verifyComplete();
}
```

With fallback, downstream success does not mean the real dependency succeeded. If fallback permits cached data, tests should also check freshness, status/response markers, and stale-data policy. If timeouts must not fall back, tests must demand an error signal and ensure no wrong `CONFIRMED` order is created.

### 7.3. Inter-Element Timeouts

`Flux.timeout(Duration)` does not apply solely to the first element: it can enforce a deadline waiting for **each subsequent signal**, depending on overload/operator form. A stream emitting `CREATED` and then going silent too long can emit `onError(TimeoutException)`. For an SSE stream designed to have long quiet periods, align timeouts with heartbeat/application contracts rather than accidentally cutting healthy streams.

## 8. `VirtualTimeScheduler`: Speeding Up Operator Tests Without Simulating Sockets

`StepVerifier.withVirtualTime(...)` uses virtual scheduling for Reactor operators created **inside the supplier** that use the replaced scheduler. Thus `delayElements(Duration.ofHours(1))` can be tested for timing logic without waiting a real hour.

```java
@Test
void givenDelayedEvent_whenVirtualTimeAdvances_thenEmitsAndCompletes() {
    StepVerifier.withVirtualTime(() ->
            Mono.just("READY")
                .delayElement(Duration.ofMinutes(10))
        )
        .expectSubscription()
        .expectNoEvent(Duration.ofMinutes(9))
        .thenAwait(Duration.ofMinutes(1))
        .expectNext("READY")
        .verifyComplete();
}
```

**Detail:** `expectSubscription()` precedes `expectNoEvent`, because the subscription signal also counts as an event in the expectation sequence. Building the publisher before calling `withVirtualTime` can bind operators to the real scheduler too early, defeating virtual time.

Virtual time **cannot control** JDBC/R2DBC sockets, Netty HTTP responses, Docker startup, Kafka brokers, OS DNS, or custom schedulers outside Reactor's virtual-time mechanism. For integration tests, prefer sensible short timeouts and bounded readiness/polling; reserve virtual time for pure reactive logic or code injecting a controllable `Clock`/`Scheduler`.

### 8.1. Avoid Mixing Virtual Time with Blocking

Do not call `Thread.sleep(...)` inside a virtual-time pipeline expecting time to be accelerated. Never call `block()` on a Reactor Netty event-loop thread; blocking can throw errors or stall the event loop. When integrating blocking libraries like JDBC/JPA, design appropriate adapters/schedulers and understand transaction boundaries; `subscribeOn(boundedElastic())` does not turn JPA into R2DBC or guarantee reactive transaction context propagation.

### 8.2. Bounding Test Duration

Some `StepVerifier` calls use `verify(Duration)`; shortcuts like `verifyComplete()` may rely on a configured default timeout depending on the `reactor-test` version, or can be written as `expectComplete().verify(Duration)`. In CI suites, prefer bounded timeouts rather than letting a `Flux.never()` hang forever.

## 9. Backpressure, `request(n)`, and Bounding Received Items

Reactive Streams lets subscribers actively request how many items to emit. When testing long streams or slow consumers, distinguish **no demand** from **hung publisher**.

```java
@Test
void givenTenItems_whenRequestingTwo_thenOnlyTwoAreRequiredBeforeCancel() {
    Flux<Integer> source = Flux.range(1, 10);

    StepVerifier.create(
            source,
            StepVerifierOptions.create().initialRequest(0)
        )
        .expectSubscription()
        .thenRequest(2)
        .expectNext(1, 2)
        .thenCancel()
        .verify(Duration.ofSeconds(3));
}
```

`initialRequest(0)` lets the test control demand; `thenRequest(2)` asks for two items and `thenCancel` stops. This verifies the exact signal sequence at the test subscriber. In real pipelines with `publishOn`, `flatMap`, or prefetching, upstream demand can differ from 2 due to operator buffering, so do not assume "DB read only 2 rows" without instrumentation proving it.

### 9.1. `take`, `limitRate`, and Backpressure Are Not Cleanup

`take(2)` bounds downstream items; `limitRate` shapes how requests propagate; cancellation asks upstream to stop. These operators help regulate load, yet **do not guarantee** blocking tasks were canceled, transactions rolled back, or Kafka messages were processed. If a subscriber cancels after two events, check resources and side effects at the specific boundary.

### 9.2. When `Flux` Is an Unbounded Stream

Streaming APIs include SSE, price updates, and progress events. A test must not call `collectList()` on an unbounded `Flux` or `blockLast()` when no terminal signal exists. Instead:

- Read only the $N$ events required for verification.
- Use `StepVerifier.expectNextMatches(...)` with expected values.
- Actively `thenCancel()` and verify resources close per contract.
- Set a timeout so CI does not hang if events stop arriving.

## 10. WebFlux Controllers: How Complete/Error Become HTTP

Suppose an application has a reactive controller:

```java
@RestController
@RequestMapping("/orders")
final class OrderController {

    private final ReactiveOrderService orders;

    OrderController(ReactiveOrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    Mono<OrderView> findOne(@PathVariable UUID id) {
        return orders.findById(id)
            .switchIfEmpty(Mono.error(
                new ResponseStatusException(
                    HttpStatus.NOT_FOUND,
                    "Order not found"
                )
            ));
    }

    @PostMapping
    Mono<ResponseEntity<CreateOrderResponse>> create(
            @Valid @RequestBody Mono<CreateOrderRequest> request) {
        return request
            .flatMap(orders::create)
            .map(created ->
                ResponseEntity.accepted().body(
                    new CreateOrderResponse(created.orderId())
                )
            );
    }
}
```

Domain classes and `ReactiveOrderService` are illustrative APIs. Note `@RequestBody Mono<CreateOrderRequest>` binds via WebFlux mechanics while `flatMap` handles the async result. If `@Valid` is misconfigured for the framework version, DTO validation may not trigger as expected; tests should send invalid payloads and assert real HTTP 400 responses.

### 10.1. `Mono.empty` Can Map to Empty HTTP 200 Unless Handled

If a controller simply writes `return orders.findById(id)` and the service emits `Mono.empty()`, the response will not automatically become HTTP 404 across all handler styles. The snippet explicitly uses `switchIfEmpty(Mono.error(new ResponseStatusException(...)))` to enforce **unknown ID = 404**.

Distinguish three boundaries:

| Service outcome | Controller handling | HTTP expectation |
| --- | --- | --- |
| `Mono.just(order)` then complete | Serialize `OrderView` | 200 + JSON |
| `Mono.empty()` | `switchIfEmpty` to Not Found | 404 |
| `Mono.error(DomainException)` | Exception handler per contract | Appropriate 4xx or 5xx |
| Slow/infinite publisher | Timeout/fallback per policy | May be 503/504 or dropped connection; depends on response commit timing |

HTTP status is not a one-to-one mirror of a Reactor signal. `onError` in `WebClient` when **reading HTTP 503** differs from `onError` in a server publisher **serving an HTTP response** to an external client.

## 11. `@WebFluxTest` and `WebTestClient`: Slice Without Opening a Real Port

`@WebFluxTest` is a Spring Boot test slice for WebFlux controller/handler components; it uses `WebTestClient` to test routing, validation, JSON, and error mapping in a **mock application context** without listening on a TCP port.

```java
@WebFluxTest(controllers = OrderController.class)
class OrderControllerWebFluxTest {

    @Autowired WebTestClient webTestClient;

    @MockitoBean ReactiveOrderService orders;

    @Test
    void givenUnknownOrder_whenGetting_thenReturns404() {
        UUID id = UUID.randomUUID();

        when(orders.findById(id)).thenReturn(Mono.empty());

        webTestClient.get()
            .uri("/orders/{id}", id)
            .exchange()
            .expectStatus().isNotFound();
    }
}
```

`@MockitoBean` is supported in newer Spring Framework versions; older Spring Boot projects may use `@MockBean`. Pick the annotation matching your build. When a controller test mocks `ReactiveOrderService`, the test **does not prove** R2DBC, Kafka, or network sockets work.

### 11.1. `WebTestClient` Has Two Binding Modes with Very Different Meanings

| Setup | Real HTTP socket? | What is tested |
| --- | --- | --- |
| `WebTestClient.bindToController(controller)` | No | Isolated controller via mock request |
| `WebTestClient.bindToApplicationContext(context)` | No | WebFlux stack inside context, no server listener |
| `@WebFluxTest` + `WebTestClient` | Usually no | WebFlux slice with test bindings |
| `WebTestClient.bindToServer().baseUrl(url)` | **Yes** | Real HTTP client against running server |
| `@SpringBootTest(RANDOM_PORT)` + server-bound client | **Yes** | Embedded server, HTTP stack, and real Spring context |

A test calling `webTestClient.exchange()` **does not automatically prove** a real socket is used: check how the client is bound. If DNS, TCP, TLS, or connection pooling is in scope, use `bindToServer()` or equivalent.

### 11.2. Testing WebFlux Errors with `WebTestClient`

```java
@Test
void givenInvalidBody_whenPosting_thenReturns400() {
    webTestClient.post()
        .uri("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(Map.of("sku", "BOOK-1", "quantity", 0))
        .exchange()
        .expectStatus().isBadRequest();
}
```

This assumes the DTO has Bean Validation constraints requiring positive quantity and mandatory fields. Do not check status alone when the contract defines an error body: add `expectHeader().contentTypeCompatibleWith(...)` and `expectBody().jsonPath(...)` matching the real error schema. Verify no DB write occurs if persistence is within test scope.

## 12. `WebTestClient` Connecting to a Real HTTP Server

To verify a Spring Boot WebFlux server listening on a real port, use `@SpringBootTest` with `RANDOM_PORT` and bind the client to the assigned port:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("integration")
class OrderReactiveHttpIT {

    @LocalServerPort
    int port;

    WebTestClient http;

    @BeforeEach
    void connectToRealServer() {
        http = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .responseTimeout(Duration.ofSeconds(10))
            .build();
    }

    @Test
    void givenMissingOrder_whenGettingViaHttp_thenReturns404() {
        http.get()
            .uri("/orders/{id}", UUID.randomUUID())
            .exchange()
            .expectStatus().isNotFound();
    }
}
```

`@LocalServerPort` is meaningful when an embedded server is running. `localhost` works here because JUnit and the embedded server share the same host JVM; if the app runs in another Docker container or on a remote Docker runtime, obtain an endpoint reachable from where the client executes.

**Web stack note:** if both `spring-boot-starter-web` and `spring-boot-starter-webflux` are present, Spring Boot normally defaults to the MVC servlet application type. Do not call a test a WebFlux server test merely because it uses `WebTestClient`; verify production genuinely runs the reactive stack and keep the corresponding web application type. You can configure the web application type explicitly in an integration test, but do not alter the architecture under test just to make assertions pass.

### 12.1. `WebTestClient` Uses a Synchronous-Style Test API

`WebTestClient` offers fluent test assertions such as `exchange().expectStatus().isOk()`. The test API call typically **waits for a response** to run assertions, which does not mean internal application execution became blocking. For unbounded SSE/streaming responses, extract the response body `Flux` to subscribe, consume, and cancel properly rather than waiting for the entire body to complete.

### 12.2. Distinguishing `WebTestClient` Response Timeout

`responseTimeout(Duration)` is a client-side wait timeout in tests, not proof of `Mono.timeout` or server timeout policy. If a request times out before receiving a response, the test may have no HTTP status to assert. To test server timeout policy, verify the **HTTP status/body or error signal** the server returns per contract.

## 13. Testing SSE: Receiving Data, Canceling, and Verifying Server Cleanup

SSE is a classic case of a long-running `Flux`:

```java
@GetMapping(
    value = "/orders/events",
    produces = MediaType.TEXT_EVENT_STREAM_VALUE
)
Flux<ServerSentEvent<String>> events() {
    return Flux.interval(Duration.ofMillis(100))
        .map(sequence ->
            ServerSentEvent.<String>builder()
                .event("order-progress")
                .data("event-" + sequence)
                .build()
        )
        .doFinally(signalType ->
            streamLifecycle.recordTermination(signalType)
        );
}
```

`streamLifecycle` is an illustrative dependency/recorder for observing server-side lifecycle; wire an appropriately scoped bean in real code. Testing against a real server:

```java
@Test
void givenOpenSseStream_whenClientConsumesTwoEvents_thenCancels() {
    FluxExchangeResult<ServerSentEvent<String>> response =
        http.get()
            .uri("/orders/events")
            .accept(MediaType.TEXT_EVENT_STREAM)
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
                .contentTypeCompatibleWith(MediaType.TEXT_EVENT_STREAM)
            .returnResult(
                new ParameterizedTypeReference<ServerSentEvent<String>>() {}
            );

    StepVerifier.create(response.getResponseBody())
        .assertNext(event ->
            assertThat(event.data()).isEqualTo("event-0"))
        .assertNext(event ->
            assertThat(event.data()).isEqualTo("event-1"))
        .thenCancel()
        .verify(Duration.ofSeconds(5));
}
```

Methods and types like `FluxExchangeResult`, `ServerSentEvent`, and `ParameterizedTypeReference` belong to the WebFlux/`WebTestClient` stack; adjust event serialization/decoding and emission cadence to the real API.

**Crucial:** `StepVerifier.thenCancel()` initially proves only that **the HTTP client's response body subscription was canceled**. To conclude **the server observed the disconnect and cleaned up**, inspect an observable server-side signal such as `doFinally(CANCEL)`, active subscription metrics, or closed underlying resources. Because TCP disconnect and cancel propagation can have latency, use Awaitility or bounded synchronization to verify server-side termination; do not immediately assert an in-JVM variable assuming synchronous propagation on every platform.

### 13.1. Testing Errors After SSE Begins Streaming

Once a `Flux` has emitted SSE events and HTTP headers are committed, a subsequent error may close the connection or be represented as a **dedicated error event** if defined by the protocol contract. Do not expect the HTTP status to flip retroactively from 200 to 500 after the client already received 200 headers.

Contract options:

1. Close the stream; the client reconnects with `Last-Event-ID` or a resume token if supported.
2. Emit an SSE event of type `error` before ending (this is **data**, not a client-layer `onError`).
3. For errors before headers commit, return a standard HTTP error response.

Tests must state which option applies: stream error, HTTP error status, and SSE `error` event are three distinct things.

## 14. Outbound `WebClient`: Error Responses, Request Errors, and Timeouts

Suppose `OrderService` calls Inventory via `WebClient`. The adapter must handle HTTP 503, malformed JSON, timeouts, retries, and cancellation properly.

```java
final class InventoryClient {
    private final WebClient client;

    InventoryClient(WebClient.Builder builder, String baseUrl) {
        client = builder.baseUrl(baseUrl).build();
    }

    Mono<Reservation> reserve(ReservationRequest request) {
        return client.post()
            .uri("/reservations")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(request)
            .retrieve()
            .onStatus(
                status -> status.value() == 503,
                response -> Mono.just(
                    new InventoryTemporarilyUnavailable("Inventory 503")
                )
            )
            .bodyToMono(Reservation.class)
            .timeout(Duration.ofSeconds(2));
    }
}
```

`InventoryTemporarilyUnavailable` is an illustrative domain exception (typically extending `RuntimeException`); DTOs, requests, and imports must exist in the project. `timeout(2s)` is a **Reactor operator timeout** on the result; to test Reactor Netty TCP connect/read timeouts, configure the `HttpClient`/connector per production policy.

### 14.1. Using a Real-Socket HTTP Stub for Integration Tests

To test `WebClient`'s real HTTP requests and responses, start WireMock/MockWebServer on a dynamic port (optionally via Testcontainers), point `InventoryClient` to `http://<host>:<mapped-port>`, configure a 503 response, and verify with `StepVerifier`:

```java
@Test
void givenInventory503_whenReserving_thenEmitsRetryableError() {
    inventoryStubReturns503ForReservations();

    Mono<Reservation> result = inventoryClient.reserve(
        new ReservationRequest("order-1", "BOOK-1", 2)
    );

    StepVerifier.create(result)
        .expectError(InventoryTemporarilyUnavailable.class)
        .verify(Duration.ofSeconds(5));

    verifyInventoryStubReceivedReservation("order-1");
}
```

Both illustrative helpers should be backed by the HTTP stub's request journal. This test proves HTTP 503 maps to the domain exception and an actual request reached the stub. Do not assume a Kafka consumer retried or PostgreSQL rolled back unless the test actually runs and verifies them.

### 14.2. Status 503 vs. Connection Refused

| Condition | Does an HTTP response exist? | Typical reactive error | Meaning |
| --- | --- | --- | --- |
| Inventory returns 503 | Yes | `WebClientResponseException` or domain error from `onStatus` | Server received request and returned status |
| Inventory returns malformed JSON | Yes, possibly 200 | Decoding/serialization exception | Response body contract mismatch |
| DNS fails to resolve | No | `WebClientRequestException` with DNS cause | Never reached HTTP handler |
| TCP connection refused | No | `WebClientRequestException` with connect cause | No matching listener |
| TLS handshake fails | No valid HTTP response | SSL/TLS cause | Trust chain, hostname, protocol, or client cert |
| Response read timeout | No complete response yet | Transport timeout or `TimeoutException` if operator timeout | Distinguish client vs. operator layer |
| Client cancels request | Request may already be sent | Upstream `cancel`, not necessarily downstream `onError` | Side effects may still exist |

**Warning:** exact exception classes and cause chains vary across `WebClient` connectors, Reactor Netty, and library versions. Avoid asserting full stack traces or raw messages. Map classified failures to stable domain exceptions, and in integration tests check enough of the cause to confirm the fault happened at the intended layer.

### 14.3. `onErrorResume` and Retry Policy

Code such as:

```java
return client.reserve(request)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(200))
            .filter(InventoryTemporarilyUnavailable.class::isInstance)
    );
```

retries only errors matched by the filter. Tests should verify:

- Stub returns 503 then 200: assert success and expected HTTP request count per policy.
- Stub always returns 503: assert terminal error and no false order confirmation.
- Stub returns 400 validation: assert **no retry** when 400 is non-transient.
- Request times out after Inventory reserved stock: assert the idempotency key stays identical across retries.
- Client cancels mid-backoff: assert no unexpected extra HTTP requests per cancellation policy.

Never use unbounded `retry()`, which can hang CI and cause duplicate side effects. When an error may have happened after the provider processed the request, retrying is safe only with idempotency or reconciliation.

## 15. Reactive Transactions and PostgreSQL Testcontainers

In Spring WebFlux with reactive database access, a common stack uses **R2DBC** with `R2dbcTransactionManager` and `TransactionalOperator`. A standard JDBC/Hibernate datasource does not turn non-blocking merely because a controller returns `Mono`.

### 15.1. Wiring PostgreSQL Testcontainers to R2DBC

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ReactiveOrderDatabaseIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void r2dbcProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.r2dbc.url",
            () -> "r2dbc:postgresql://" + POSTGRES.getHost()
                + ":" + POSTGRES.getMappedPort(5432)
                + "/" + POSTGRES.getDatabaseName()
        );
        registry.add("spring.r2dbc.username", POSTGRES::getUsername);
        registry.add("spring.r2dbc.password", POSTGRES::getPassword);
    }
}
```

This uses a JDBC-capable `PostgreSQLContainer` to run real PostgreSQL while registering an **R2DBC** URL for the reactive connection factory. `POSTGRES.getJdbcUrl()` has the form `jdbc:postgresql://...`; **never** pass the JDBC URL directly into `spring.r2dbc.url`. Include the R2DBC PostgreSQL driver, Spring Data R2DBC, schema/migration setup, and compatible dependency versions.

Flyway/Liquibase may require a separate JDBC connection for migrations; do not assume setting the R2DBC URL triggers migrations automatically. To test production migrations, configure an accurate migration datasource/connection and verify the schema on a clean database.

### 15.2. `TransactionalOperator` and Reactor Context

```java
Mono<Order> createOrder(CreateOrder command) {
    Order pending = Order.pending(
        command.externalOrderId(),
        command.sku(),
        command.quantity()
    );

    return orders.save(pending)
        .flatMap(saved ->
            outbox.save(OutboxEvent.created(saved))
                .thenReturn(saved)
        )
        .as(transactionalOperator::transactional);
}
```

`orders`, `outbox`, and `transactionalOperator` are illustrative collaborators: they must share a compatible reactive transaction manager and connection factory so the transaction spans both DB operations. Reactive transaction context is carried through **Reactor Context**, rather than purely relying on Java `ThreadLocal` as in many traditional imperative transactions.

Atomicity test:

```java
@Test
void givenOutboxWriteFailure_whenCreatingOrder_thenNoOrderIsCommitted() {
    String externalId = "it-" + UUID.randomUUID();
    arrangeOutboxWriteFailsFor(externalId);

    StepVerifier.create(
            orderService.createOrder(
                new CreateOrder(externalId, "BOOK-1", 2)
            )
        )
        .expectErrorMatches(error ->
            error instanceof OutboxWriteFailedException)
        .verify(Duration.ofSeconds(10));

    StepVerifier.create(
            orders.findByExternalOrderId(externalId)
        )
        .verifyComplete();
}
```

`arrangeOutboxWriteFailsFor` is a hypothetical helper that must trigger an **error inside a DB operation within the same transaction**, such as an intentional constraint violation on outbox, rather than a fake service that skips persistence. The verification query must run **after** the failing publisher/transaction finishes rolling back, on an independent subscription. This integration test requires real PostgreSQL and the real schema.

### 15.3. Cancellation and Reactive Transactions

When a subscriber cancels while a reactive transaction is active, Spring's transaction infrastructure may trigger rollback as part of cancellation semantics, yet do not guess the outcome from a `doOnCancel` boolean. Verify:

1. Had the transaction started/committed yet?
2. At which point in the pipeline did cancellation occur?
3. Was the resource/connection returned to the pool?
4. Does the final row still exist in PostgreSQL?
5. Did an HTTP call or Kafka publish create non-rollbackable side effects?

Notably, if the pipeline committed before downstream canceled, cancellation does not "undo" the commit. If an outbound HTTP request already reached Inventory, provider state can also persist after cancellation. Real workflows therefore require idempotency keys and reconciliation.

## 16. Resource Management Across Complete, Error, and Cancel

Reactive applications can hold database connections, file streams, subscriptions, HTTP response bodies, or handles requiring closure. A common leak occurs when cleanup runs only on the success path.

| Outcome | Risk if cleanup is missed | How to observe |
| --- | --- | --- |
| Complete | Connection/file handle left open after success | Active resources return to baseline |
| Error | Exception skips `finally`/cleanup chain | Resources released across all exception types |
| Cancel | Client closes stream while upstream keeps resource | `doFinally(CANCEL)`, pool metrics / cleanup signals |
| Timeout | Operator cancels upstream while downstream sees error | Observe both upstream cancel and downstream error |

### 16.1. `usingWhen` for Async Cleanup

For resources with asynchronous close operations, Reactor provides `usingWhen`:

```java
Flux<OrderEvent> events = Flux.usingWhen(
    openEventStreamResource(),
    resource -> resource.readEvents(),
    resource -> resource.closeAsync(),
    (resource, error) -> resource.closeAsync(),
    resource -> resource.closeAsync()
);
```

`openEventStreamResource`, `readEvents`, and `closeAsync` are illustrative APIs (assumed to return suitable `Publisher` types). The three cleanup functions handle **complete, error, and cancel** per the `usingWhen` contract. Real code may need rollback on error/cancel and commit on complete rather than calling the same `closeAsync`.

Do not implement manual resource management around `ConnectionFactory` when Spring's R2DBC transaction manager already owns connection lifecycles; the example illustrates the operator for application-managed async resources.

### 16.2. Verifying Cleanup via State Rather Than Arbitrary Waits

Suppose an adapter maintains an `AtomicInteger activeSubscriptions` counter or meter. Increment on subscribe, decrement when `doFinally` or terminal cleanup completes. Test success, error, and cancel/timeout paths and verify the count returns to baseline.

When cleanup runs asynchronously after termination, do not assert after a fixed `Thread.sleep`. Use Awaitility or a bounded completion `Publisher`/latch exposed by the resource itself. Never let a test hang if resource cleanup fails.

## 17. Reactor Context, Thread Hops, and Tracing

Reactive flows can hop across threads and schedulers. Security principals, transactions, correlation IDs, or trace contexts cannot be assumed to live in a Java `ThreadLocal` end-to-end.

```java
Mono<String> pipeline = Mono.deferContextual(context -> {
    String correlationId = context.get("correlationId");
    return Mono.just("handled:" + correlationId);
}).contextWrite(Context.of("correlationId", "it-123"));

StepVerifier.create(pipeline)
    .expectNext("handled:it-123")
    .verifyComplete();
```

This is a pure Reactor Context example. In Spring Security WebFlux, authentication context and trace propagation have dedicated APIs; do not conclude `Context.of("correlationId", ...)` proves end-to-end security or tracing. In HTTP integration tests, send correlation headers over the socket and verify logs/responses/side effects per policy to prove cross-boundary propagation.

**Never rely on `ThreadLocal` alone in a reactive pipeline to carry transactions or correlation** across `publishOn`, `subscribeOn`, and async callbacks. Conversely, never assume context automatically crosses a Kafka broker: event headers/payloads must carry metadata explicitly per contract.

## 18. End-to-End Integration Scenario: WebFlux → PostgreSQL → Kafka → Inventory

Returning to the Order flow:

1. Client sends `POST /orders` to a real Spring WebFlux server.
2. Service uses R2DBC to write `orders` and `outbox_events` in one reactive transaction.
3. Publisher emits `order.created` to Kafka.
4. Consumer processes the event and calls Inventory via `WebClient`.
5. When Inventory accepts, the service updates order status to `CONFIRMED`.

```mermaid
flowchart LR
    CLIENT["WebTestClient over real HTTP"] --> API["WebFlux Order API"]
    API --> R2["Reactive OrderService"]
    R2 --> DB[("PostgreSQL R2DBC")]
    DB --> OUT["Outbox publisher"]
    OUT --> K[("Kafka Testcontainer")]
    K --> CON["Consumer"]
    CON --> WC["WebClient"]
    WC --> INV["Inventory WireMock"]
    CON --> DB
```

**Reactiveness does not automatically span every boundary.** WebFlux/`WebClient` use Reactor publishers and R2DBC is a reactive DB API, yet a Kafka consumer built with Spring Kafka's `@KafkaListener` may be imperative; Reactor Kafka is an alternative if used by the project. Tests must account for each component's threading and transaction model instead of assuming `Mono` wraps Kafka and remote HTTP in one transaction.

### 18.1. Structuring a Multi-Level Test Suite

| Level | Setup | What it tests | What remains unproven |
| --- | --- | --- | --- |
| Reactor operator test | `StepVerifier`, pure publishers | Complete/error/cancel/timeout signals | HTTP socket, DB/Kafka |
| `@WebFluxTest` | Controller + mocked service | Mapping, validation, HTTP error shape | TCP server, R2DBC |
| `WebClient` adapter IT | Real-port HTTP stub + `WebClient` | HTTP status/body/timeout mapping | Order transaction |
| R2DBC persistence IT | PostgreSQL Testcontainers | Queries, constraints, transactions | Kafka delivery |
| Reactive HTTP IT | `RANDOM_PORT`, R2DBC/PostgreSQL | HTTP → service → committed state | Consumer if disabled |
| Full-flow IT | HTTP + R2DBC + Kafka + Inventory stub | End-to-end final state, retries, idempotency | Real production provider when stubbed |

Organizing tests by boundary simplifies failure diagnosis. If a WebFlux HTTP test fails on JSON validation, there is no need to start Kafka; if the full Kafka flow fails, lower-level `WebClient` and PostgreSQL tests isolate the fault quickly.

### 18.2. Waiting for Final State When HTTP Returns 202

Suppose the API returns `202 Accepted` upon accepting the order while the consumer reserves inventory asynchronously. Testing over real HTTP:

```java
@Test
void givenInventoryAccepts_whenPosting_thenEventuallyConfirmsOrder() {
    String externalId = "it-" + UUID.randomUUID();
    arrangeInventoryReturnsReserved(externalId);

    CreateOrderResponse created = http.post()
        .uri("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new CreateOrderRequest(
            externalId, "BOOK-1", 2
        ))
        .exchange()
        .expectStatus().isAccepted()
        .expectBody(CreateOrderResponse.class)
        .returnResult()
        .getResponseBody();

    assertThat(created).isNotNull();

    await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
            http.get()
                .uri("/orders/{id}", created.orderId())
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.status")
                .isEqualTo("CONFIRMED")
        );
}
```

`http` is a `WebTestClient` bound to a **real server socket**; `arrangeInventoryReturnsReserved` and DTOs are illustrative project helpers. To qualify as a full-flow test, wire real PostgreSQL/Kafka Testcontainers, Inventory HTTP stub, **real** publisher/consumer, migrations, and readiness checks. `Awaitility` awaits an observable business outcome instead of using a fixed `Thread.sleep`.

**Two distinct milestones:** HTTP 202 does not prove Kafka received or processed the event; and `getResponseBody()` returning an order ID does not prove the DB committed if the contract allows deferred persistence. When atomicity matters, inspect committed DB state and cross-check outbox/events.

### 18.3. Retries and Cancellation with an Idempotency Key

If a request to Inventory times out **after the server already reserved stock**, a client retry can send the same operation again. Tests must check:

- Identical `externalOrderId`/`idempotencyKey` across every attempt of **one operation**.
- Two attempts do not create two business reservations.
- Timeouts can cancel upstream while the external provider still processed the request.
- Under Kafka redelivery, the consumer neither overwrites valid state incorrectly nor creates duplicate side effects.
- Client errors/cancellations do not roll back HTTP requests already received by providers or already-published events.

Never use `StepVerifier.thenCancel()` alone to claim a distributed system rolled back a transaction across Kafka and HTTP. Distributed contracts require idempotency, outboxes, and reconcilable state.

## 19. Fixtures and Isolation in Reactive Tests

Reactive tests are susceptible to publishers still running after a JUnit method finishes. Even if the database is reset, a lingering retry pipeline or SSE subscription can keep sending requests.

| Resource | Fixture to create | Residual state risk | Isolation |
| --- | --- | --- | --- |
| R2DBC PostgreSQL | Order, outbox, unique keys, schema | Committed rows, active transactions/connections | Unique IDs, separate schema/DB, or owner-scoped cleanup |
| Kafka | Topic, group, event payload | Stale messages, offsets, retry/DLQ state | Scoped topic/group/event ID and readiness |
| WireMock | 200/503/delay stubs, scenario state | Stub mappings, request journal, scenario phase | Per-test server or scoped resets |
| `WebClient` | Connection pool, timeout config | In-flight requests, pooled sockets | Proper client/context lifecycle |
| SSE/event stream | Subscriptions, heartbeats, replay cursor | Live subscribers, buffers, active resources | Cancel and observe termination |
| Scheduler/retry | Backoff, retry counts, pending tasks | Tasks running after teardown | Clock/scheduler tests or wait for quiescence |
| Reactor Context | Correlation ID, security context | Unpropagated metadata | Explicit context/headers per boundary |

### 19.1. Generate Data Per Test, Never Global `ORDER-001`

```java
String externalId = "it-order-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
String operationKey = "reserve:" + externalId;
```

In integration tests using a real database or broker, each test should own unique business keys to query only its own results. Never `TRUNCATE` shared tables in `@AfterEach` during parallel execution, and never reset a global WireMock server while other tests share it.

### 19.2. Clean Up After Streams Have Actually Terminated

A safe sequence is typically:

1. Create fixtures and resources with clear ownership.
2. Subscribe/execute the request and await signals or final outcomes per contract.
3. If canceling, send `cancel` and observe upstream cleanup within scope.
4. Ensure no background worker/consumer is still mutating the test's data.
5. Delete only rows/keys/topics/stub state owned by the test, or tear down a disposable database/container.

A `StepVerifier` test finishing does not guarantee fire-and-forget tasks launched by the app have finished. Hunt down `subscribe()` calls inside services that fail to return the publisher to callers: they detach lifecycle from the request, obscuring rollback, cancellation, and errors.

### 19.3. Do Not Rely on `@Transactional` on JUnit Test Methods

Reactive transactions use Reactor Context and require subscription execution; Spring TestContext's test-managed transactions behave differently and do not span HTTP requests over sockets or consumer threads. If a `@SpringBootTest(RANDOM_PORT)` POST commits an order, rolling back the test method does not undo that commit.

Assert committed state via an independent query/subscription after the response/workflow completes, then clean up committed data per scope. Never read an entity cached from an earlier subscription as proof of final state.

## 20. Test Matrix for Completion, Errors, Cancellation, and Timeouts

| Code | Scenario | Tool/fixture | PASS must prove |
| --- | --- | --- | --- |
| `REACT01` | `Mono.just(order)` | `StepVerifier` | One value, then completion |
| `REACT02` | `Mono.empty()` | `StepVerifier` | No value, completion |
| `REACT03` | Multi-event `Flux` | `StepVerifier` | Exact values/order if contracted, completion |
| `REACT04` | Publisher emits error | `StepVerifier` | `onError` of right type, no `onComplete` |
| `REACT05` | `Flux` emits then errors | `StepVerifier` | Partial values followed by error |
| `REACT06` | Cancel infinite stream | Virtual time + `StepVerifier` | Subscription canceled, upstream sees cancel |
| `REACT07` | `take(n)` on infinite upstream | `StepVerifier` + hook | Downstream completes; upstream stops/cancels |
| `REACT08` | `Mono.never().timeout` | Virtual time | Downstream `TimeoutException`; upstream canceled |
| `REACT09` | Timeout with fallback | Virtual time + probe | Fallback subscribed and completed per policy |
| `REACT10` | Request only $n=2$ | `StepVerifier` initial request | Does not request beyond test scope; cancels |
| `WEB01` | WebFlux unknown ID | `@WebFluxTest` | Empty service → HTTP 404 |
| `WEB02` | JSON validation failure | `@WebFluxTest` | HTTP 400, error contract, service not called |
| `WEB03` | Server on real port | `@SpringBootTest(RANDOM_PORT)` | `WebTestClient.bindToServer` over TCP |
| `WEB04` | SSE receives 2 events then cancels | Real HTTP server, `WebTestClient` | Client cancels, server eventually cleans up |
| `WEB05` | SSE fails after initial data | HTTP SSE + fault | Stream ends per contract, committed status unchanged |
| `HTTP01` | Inventory HTTP 503 | WireMock + `WebClient` | Domain error/status mapped accurately |
| `HTTP02` | Inventory returns invalid JSON | WireMock | Decode error, no false success |
| `HTTP03` | Inventory read timeout | Stub delay + client timeout | Correct error type, does not hang CI |
| `HTTP04` | Cancel in-flight HTTP call | Client + request journal | Subscription stops, side effects reconciled |
| `DB01` | Order/outbox succeeds | R2DBC PostgreSQL | Both committed per contract |
| `DB02` | Outbox save fails | R2DBC + `TransactionalOperator` | No half-committed transaction |
| `DB03` | Cancel mid-transaction | Controlled publisher + PostgreSQL | Committed state and connection cleanup verified |
| `FLOW01` | POST 202 then Inventory succeeds | HTTP + DB + Kafka + stub | Order eventually `CONFIRMED` |
| `FLOW02` | Inventory 503 then retry succeeds | HTTP + DB + Kafka + stub | Attempt count/final state accurate, no duplicates |
| `CI01` | Repeated/reordered suite runs | Testcontainers + isolated fixture IDs | No dependence on leftover state |

Each row is **one test idea with an appropriate setup**, not a demand that every test boot the entire system. Pure Reactor tests run fast and isolated; full-flow distributed tests require more resources and time while proving wider boundaries.

## 21. Diagnosing Failed Reactive Tests by Signal

```mermaid
flowchart TD
    A["Reactive test fails or hangs"] --> B{"Was it subscribed?"}
    B -->|No| C["Check cold publisher, deferred execution"]
    B -->|Yes| D{"What was the last signal?"}
    D -->|onComplete| E["Check item count/values and side effects"]
    D -->|onError| F["Check exception/cause and operator mapping"]
    D -->|cancel| G["Check who canceled and upstream cleanup"]
    D -->|Not terminal| H["Check demand, scheduler, timeouts, readiness"]
    E --> I["Verify DB/Kafka/HTTP contract"]
    F --> I
    G --> I
    H --> I
```

### Situation A: Test Hangs at `verifyComplete`

Possible causes:

- Test subscribed to `Flux.never()` or an infinite SSE stream.
- `Flux` is waiting on a signal that never arrives because DB/Kafka/HTTP is not ready.
- Publisher has zero demand and emits nothing; `StepVerifier` used `initialRequest=0` without calling `thenRequest`.
- A blocking call on the Netty event loop caused deadlock or starvation.

Action: verify whether the pipeline actually terminates, check demand/schedulers, and set a bounded `verify(Duration)`; for infinite streams, inspect a few events and cancel. Never "fix" hangs with unlimited timeouts.

### Situation B: Timeouts in Slow CI That Pass Locally

Distinguish **`StepVerifier` test timeout**, **Reactor operator timeout**, **HTTP response/read timeout**, **database connection timeout**, and **workflow deadline**. Inspect logs/causes, where callbacks fired, and readiness checks. Do not mask a wrong Docker mapped port by tweaking business-layer timeout operators.

With virtual time, confirm publishers/operators are built inside the supplier and no real I/O or custom scheduler pins the test to wall-clock time.

### Situation C: `WebTestClient` Sees 200 Yet Consumer Has Not Processed

HTTP 200/202 may reflect only the synchronous API phase. For Kafka/Inventory, await final business state in the DB/GET endpoint and check publisher/consumer group assignment. Once a response stream starts, status 200 does not guarantee later events will succeed.

### Situation D: Client Cancels Yet Server Still Persists the Order

This can be valid if the commit happened before cancellation or work already reached a provider. Analyze transaction boundaries and idempotency; inspect server cleanup and DB state. Do not assume the request went unprocessed merely because the client saw no HTTP response.

### Situation E: `WebClient` Receives `WebClientRequestException` Instead of 503

HTTP 503 requires the server to **return an HTTP status**. If the client cannot connect, DNS/TLS fails, or the socket resets, there is no 503 response. Check WireMock readiness, effective URL, mapped port, proxies, TLS, and whether fault injection produced the intended fault.

### Situation F: `Flux` Completes Yet Active Subscriptions Have Not Returned to 0

`doFinally` or async cleanup can execute at a different instant from downstream assertions. Use observable completion signals/metrics and bounded waits. If resources never return to baseline, verify cleanup callbacks handle complete, error, and cancel, and check for internal fire-and-forget `subscribe()` calls.

### Situation G: Reactive Transaction Reported Rollback Yet DB Still Has a Row

Check whether the row was committed by **another transaction**, how `TransactionalOperator` was created, whether `block()` or imperative JDBC snuck into the pipeline, and whether the publisher was composed into the transaction rather than subscribed separately. If the row committed before cancellation, later rollback cannot undo it. Never reuse a database containing prior test state without unique IDs.

### Situation H: `StepVerifier` Error Match Fails on Wrong Exception Type

Errors may be transformed by `onErrorMap`, `onErrorResume`, `retryWhen`, or Spring HTTP adapters. Define the test boundary clearly: for services, assert domain errors; for `WebClient` transport, inspect status/cause and mapping; for HTTP controllers, assert HTTP status and error body. Avoid brittle assertions on full exception stack traces that change across versions.

## 22. Practice Exercises Across Three Levels

### 22.1. Level A — Pure Reactive Signals

Create publishers and write `StepVerifier` tests for each case:

1. `Mono.just("READY")` emits one item then completes.
2. `Mono.empty()` completes without emitting an item.
3. `Flux.concat(Flux.just("CREATED"), Flux.error(...))` emits one item then errors.
4. `Flux.interval(...)` emits three items then the subscriber cancels; verify `doFinally(CANCEL)` upstream.
5. `Mono.never().timeout(5s)` using virtual time without waiting five real seconds.
6. `Mono.never().timeout(5s, Mono.just("FALLBACK"))` emits fallback then completes.

Explain **how downstream and upstream signals differ** when `timeout` or `take(n)` cancels upstream.

### 22.2. Level B — Real WebFlux HTTP and Inventory HTTP Stub

Using `@SpringBootTest(RANDOM_PORT)` with a running WebFlux server and `WebTestClient.bindToServer()`:

- GET existing order: 200 + JSON with exact fields.
- GET missing ID: 404 after controller maps `Mono.empty()` to Not Found.
- POST invalid request: 400 with no row created.
- Inventory HTTP stub returns 503: `WebClient` emits the right domain error and retries per policy.
- Inventory delay exceeds timeout: timeout error neither hangs the test nor confirms the order.
- SSE `/orders/events`: receive two events, cancel, observe bounded server-side cleanup.

Do not merely run `StepVerifier` over a mocked publisher and call it an HTTP socket test. To test transport, requests must hit a real server.

### 22.3. Level C — PostgreSQL R2DBC, Kafka, and Side Effects

Start PostgreSQL and Kafka with Testcontainers, and Inventory with an HTTP stub:

1. Use dynamic R2DBC URLs and run real schema/migrations.
2. POST order via WebFlux server; verify HTTP 202 and committed order/outbox rows.
3. Kafka publisher/consumer handles the event; Inventory returns reserved.
4. Poll GET/DB to verify final `CONFIRMED` status.
5. Force outbox insert failure: neither order nor outbox half-commits.
6. Trigger Inventory timeout after the stub recorded the request: retry with the same operation key; assert only one business reservation if supported by contract.
7. Cancel a stream or in-flight request, verify resource cleanup, and distinguish committed state before vs. after cancellation.
8. Run repeatedly and in shuffled order to uncover leftover state across cases.

### 22.4. Self-Check Questions

1. Which signals distinguish `Mono.empty()` from `Mono.never()`?
2. Why is `cancel()` not a downstream `onError` or `onComplete`?
3. When `timeout(Duration)` expires, what do upstream and downstream typically observe?
4. Why can creating `Flux.interval(...)` before `withVirtualTime` keep a test from using the virtual clock?
5. Does a `WebTestClient` bound to `ApplicationContext` prove the HTTP TCP listener works?
6. How do you verify both client SSE cancellation and that **the server actually observed cancellation**?
7. At which boundary do `WebClientResponseException` and `WebClientRequestException` differ?
8. Why does `@Transactional` on the test thread not automatically roll back a committed HTTP request?
9. Why does a `POST` timeout not prove Inventory failed to reserve stock?
10. When should you use `StepVerifier` instead of Awaitility to await results? When do you need both?
11. Why can `Flux.take(3)` produce downstream completion and upstream cancellation?
12. How does an R2DBC URL for a PostgreSQL Testcontainer differ from a JDBC URL?

## 23. Pre-Merge Checklist for Reactive Tests

- [ ] Test explicitly defines expected `onNext` count, `onComplete` vs. `onError` termination, or active cancellation.
- [ ] `Mono.empty` is not confused with `Mono.never` or domain Not Found.
- [ ] `StepVerifier` has a reasonable deadline and never waits indefinitely.
- [ ] `onError` tests do not use overly broad `onErrorResume` that swallows infrastructure failures.
- [ ] Virtual-time tests construct publishers/operators inside the supplier; no real I/O has its timing "faked".
- [ ] Cancellation is verified upstream when cleanup is in scope, not just via `thenCancel`.
- [ ] Operator timeouts are distinguished from TCP connect/read timeouts and workflow deadlines.
- [ ] Backpressure tests control `request(n)` per contract without mechanically equating downstream demand to I/O calls.
- [ ] `@WebFluxTest` claims only WebFlux slice scope; real HTTP tests use server sockets and matching client bindings.
- [ ] Spring Boot web application type is reactive whenever the test claims to verify WebFlux runtime.
- [ ] SSE streams are read boundedly and canceled rather than collected or `blockLast`ed infinitely.
- [ ] `WebClient` error mapping distinguishes HTTP 4xx/5xx from DNS/TCP/TLS faults.
- [ ] Retries are bounded, filtered to retryable errors, and carry stable idempotency keys.
- [ ] PostgreSQL R2DBC uses the right URL/driver/transaction manager; migrations and schema are verified.
- [ ] Tests read committed DB state via an independent subscription/transaction after the workflow.
- [ ] Tests do not rely on JUnit method rollback to clean up commits from HTTP servers or Kafka workers.
- [ ] Cleanup covers complete/error/cancel, leaving zero stray resources or in-flight tasks after teardown.
- [ ] Kafka topics/groups, WireMock scenarios, order IDs, and retry state are scoped and isolated.
- [ ] CI uses dynamic ports/Testcontainers and cannot accidentally hit production or staging.
- [ ] Failure logs include sanitized error type, signal location, correlation ID, HTTP status, event ID, and resource state.
- [ ] Test names match exact boundaries: publisher unit test, HTTP/`WebClient` IT, or full-flow integration IT.

## 24. Summary

In Reactor and Spring WebFlux, **completion, error, cancellation, and timeout are not four variants of the same outcome**. `onComplete` and `onError` are mutually exclusive downstream terminal signals; `cancel` is an upstream request from the subscriber; `timeout` is a policy that can cancel upstream and surface downstream as an error or fallback. `StepVerifier` with virtual time verifies pure reactive signals and schedulers accurately, while `WebTestClient`, `WebClient`, PostgreSQL R2DBC Testcontainers, and HTTP stubs test real network, transaction, and persistence boundaries. When asynchronous workflows span multiple subscriptions, a trustworthy test must also prove **final side effects, idempotency, resource cleanup, and repeatability in CI**.

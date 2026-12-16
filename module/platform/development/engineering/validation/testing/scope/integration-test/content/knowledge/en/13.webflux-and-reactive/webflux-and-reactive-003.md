# Using StepVerifier to Verify Signals and Asynchronous Results

A reactive test can pass even when the flow never ran properly. For example, `assertThat(service.createOrder(request)).isNotNull()` only proves the method returned a `Mono`; it does **not** prove a repository wrote data, an HTTP call was sent, or an event reached a broker. In Reactor, many publishers are *cold*: work is described ahead of time and starts only when a subscriber subscribes.

`StepVerifier` from the **Reactor Test** library lets a JUnit test act as a controlled subscriber: subscribing to the publisher, requesting data, asserting each `onNext`, `onError`, `onComplete`, signal timing, and even subscription cancellation behavior. This aligns much closer with the Reactive Streams contract than merely checking whether a `Mono`/`Flux` object exists.

This lesson belongs to the **WebFlux and Reactive** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module focuses on integration testing real interactions across API, service, database, messaging, and external dependencies, combining JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI runs. Here, `StepVerifier` is the **publisher verification tool**, while `WebTestClient`, R2DBC, brokers, and containers are the layers added when the test scope extends beyond in-JVM pipelines.

## 1. Shifting Perspective: A Reactive Publisher Is a Sequence of Signals

Under the Reactive Streams contract, a subscriber observes a signal sequence like this:

```text
onSubscribe(subscription)
    |
    +-- subscriber.request(n)
    |       |
    |       +-- onNext(item 1)
    |       +-- onNext(item 2)
    |       +-- ...
    |
    +-- onComplete()     // successful completion
    or
    +-- onError(error)   // error termination
```

For a valid subscription, `onNext` occurs zero or more times (bounded by demand), followed by **at most one terminal signal**: `onComplete` or `onError`. No valid `onNext` may follow a terminal signal. `cancel()` is a control signal from the subscriber to stop receiving/processing, **not** `onComplete`.

| Publisher type | Common behavior | What to verify |
|---|---|---|
| Value-emitting `Mono<T>` | `onNext(T) → onComplete` | Correct value and stream completion |
| `Mono.empty()` | `onComplete` with no `onNext` | No item, yet **completed** |
| `Mono.error(e)` | `onError(e)` | Expected error type and content |
| Finite `Flux<T>` | 0..N `onNext` then `onComplete` | Count, order, payload, completion |
| `Flux.never()` | Emits neither items nor terminal signal | Verify no signal within a finite window, then cancel |
| Long SSE/stream | Continuously emits `onNext` | Receive required items, then `cancel` |
| Publisher backed by DB/broker | Signals tied to async I/O | Signals **and** side effects at the target boundary |

### 1.1. Timeline of a `Mono` and a `Flux`

```mermaid
sequenceDiagram
    participant J as JUnit / StepVerifier
    participant P as Mono or Flux
    J->>P: subscribe()
    P-->>J: onSubscribe()
    J->>P: request(n)
    P-->>J: onNext(order-1)
    opt Flux with multiple items
        P-->>J: onNext(order-2)
    end
    alt Success
        P-->>J: onComplete()
    else Error
        P-->>J: onError(exception)
    end
```

Reading this timeline separates three bug categories:

1. **Wrong data:** items arrive, but fields or ordering are wrong.
2. **Wrong terminal signal:** stream emits data then errors, or never terminates.
3. **Wrong coordination:** producer ignores demand, stalls abnormally, or leaks resources after cancellation.

A proper test must assert the signals **required by the contract**, not just a convenient single value.

## 2. Why `block()` or `collectList()` Alone Is Insufficient

A common example:

```java
Mono<Order> result = orderService.find(orderId);

assertThat(result).isNotNull(); // Only checks that the publisher object exists.
```

This is barely a business assertion. A `Mono` can be lazily constructed and emit `onError` only upon subscription.

Another approach:

```java
Order order = orderService.find(orderId).block();

assertThat(order.getStatus()).isEqualTo("CREATED");
```

`block()` activates a subscriber and can be useful **in synchronous tests** in some cases. However, it:

- Does not directly express the expected `onNext`/`onComplete` sequence.
- Struggles to express demand/backpressure, cancellation, and intermediate signal stages.
- Can hang the test if the publisher never completes and no timeout is set.
- Must not be called on a non-blocking event-loop thread.
- Can hide defects when code checks a value while ignoring terminal/cancel semantics.

`StepVerifier` lets you write expectations sequentially and explicitly. It does not make a flow "integration" automatically: `StepVerifier.create(Mono.just("ok"))` only tests an in-memory publisher. When the goal is API → service → database, wire the appropriate real dependencies.

## 3. Setting Up Dependencies and Test Runner

In a Java project using Reactor/Spring WebFlux, `StepVerifier` comes from `reactor-test` and should live strictly on the **test classpath**.

Gradle Kotlin DSL example with compatible Spring Boot dependency management:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")

    // When testing a real reactive database:
    // implementation("org.springframework.boot:spring-boot-starter-data-r2dbc")
    // runtimeOnly("org.postgresql:r2dbc-postgresql")
    // testImplementation("org.testcontainers:junit-jupiter")
    // testImplementation("org.testcontainers:postgresql")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Versions of Spring Boot, Reactor Core, Reactor Test, R2DBC drivers, and Testcontainers must **align with the project's BOM/versions**. Do not mix APIs from different major versions. For example, Testcontainers 1.x artifacts differ from some 2.x releases; verify the exact coordinates in your build.

Common imports:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import java.time.Duration;
```

A `StepVerifier` test does not need `@SpringBootTest` when testing pure operators. Only boot Spring TestContext when dependency injection, client setup, database, or messaging are part of the test objective.

## 4. Core Syntax: `create → expect → verify`

Example verifying a `Mono` returning one order:

```java
@Test
void emitsOneOrderAndCompletes() {
    Mono<String> source = Mono.just("order-101");

    StepVerifier.create(source)
        .expectNext("order-101")
        .verifyComplete();
}
```

This asserts:

- One item with value `"order-101"`.
- The publisher terminates with `onComplete`.
- No unexpected extra items arrive before the terminal signal.

`verifyComplete()` is a convenient shorthand for expecting completion and calling `verify()`. If the publisher emits `onError` or extra items, the test fails.

With `Flux`:

```java
@Test
void emitsItemsInOrderAndCompletes() {
    Flux<String> source =
        Flux.just("CREATED", "PAID", "SHIPPED");

    StepVerifier.create(source)
        .expectNext("CREATED", "PAID", "SHIPPED")
        .verifyComplete();
}
```

**Ordering matters**: Reactive Streams does not mandate identical business ordering for every pipeline; exact order depends on the source and operators. If the API promises event ordering, assert the exact order. If not, use an assertion matching the contract, such as collecting a **bounded** result set and checking contents without imposing order.

### 4.1. Empty Completion Differs from Hanging

```java
@Test
void emptyMonoCompletesWithoutValue() {
    StepVerifier.create(Mono.empty())
        .verifyComplete();
}
```

By contrast:

```java
@Test
void neverPublisherDoesNotComplete() {
    StepVerifier.create(Flux.never())
        .expectSubscription()
        .expectNoEvent(Duration.ofMillis(100))
        .thenCancel()
        .verify(Duration.ofSeconds(2));
}
```

In the second example, `expectNoEvent` verifies **no signal within a given duration**, and then the test **actively cancels**. It does not prove the publisher will "never" emit in infinite future time. `expectNoEvent` also counts `onSubscribe` as an event, so place `expectSubscription()` beforehand if you want to wait silently after subscribing.

## 5. Key Expectation Operations

| API | Meaning | When to use |
|---|---|---|
| `expectSubscription()` | Expect subscription before items | Demand/coordination tests and before `expectNoEvent` |
| `expectNext(value)` | Next item must equal given value | Exact value checks |
| `expectNext(v1, v2)` | Items must appear in exact order | Event sequences/ordering |
| `expectNextCount(n)` | Expect exactly $n$ items next without checking content | Intermediate cardinality checks |
| `expectNextMatches(predicate)` | Next item satisfies predicate | Checking IDs, fields, or conditions |
| `assertNext(consumer)` | Run assertions directly on item | Using AssertJ across multiple fields |
| `consumeNextWith(consumer)` | Consume item and run verification callback | Similar; choose per version/style |
| `expectComplete()` | Expect successful termination | Paired with `verify()` or `verify(Duration)` |
| `expectError(type)` | Expect terminal error of given class | Error contracts |
| `expectErrorMatches(predicate)` | Expect error matching predicate | Checking codes/messages/causes |
| `thenRequest(n)` | Increase demand after prior expectations | Testing backpressure |
| `thenAwait(duration)` | Wait per verifier's scheduler/time mechanism | Delays or virtual time |
| `expectNoEvent(duration)` | No signals within the specified window | Silence/debounce or liveness |
| `thenCancel()` | Cancel subscription | Infinite streams, SSE, resource release |
| `verify(...)` | Start and finish verification | Bounding test duration |

Some APIs require a specific step type in the fluent chain; if the IDE reports `verifyComplete` is missing after an operator, check the chain type and Reactor version.

### 5.1. `assertNext` Makes Field Assertions Clearer

Suppose `OrderResponse` is a record:

```java
record OrderResponse(
    String id,
    String customerId,
    int quantity,
    String status
) {}

@Test
void checksOrderFields() {
    Mono<OrderResponse> source = Mono.just(
        new OrderResponse("o-1", "c-1", 2, "CREATED")
    );

    StepVerifier.create(source)
        .assertNext(order -> {
            assertThat(order.id()).isEqualTo("o-1");
            assertThat(order.customerId()).isEqualTo("c-1");
            assertThat(order.quantity()).isEqualTo(2);
            assertThat(order.status()).isEqualTo("CREATED");
        })
        .verifyComplete();
}
```

This tests a publisher's data. If `source` comes from a real repository, the assertion has far higher integration value; with `Mono.just(...)`, it only verifies in-memory behavior.

### 5.2. Do Not Use Only `expectNextCount(1)` When Business Content Matters

A test like:

```java
StepVerifier.create(orderService.find(orderId))
    .expectNextCount(1)
    .verifyComplete();
```

proves only that the publisher emitted one item and completed. It can pass even while returning the **wrong order**. When checking tenant isolation, status, quantity, or ID, use `assertNext` or `expectNextMatches` to verify the exact fields.

### 5.3. Do Not Abuse `collectList()` on Infinite Streams

`collectList()` completes only when upstream completes. Used on an SSE or broker subscription with no natural end, the test will never receive the list to assert on. For infinite streams, verify the first several items and cancel:

```java
StepVerifier.create(Flux.interval(Duration.ofMillis(50)))
    .expectNext(0L, 1L, 2L)
    .thenCancel()
    .verify(Duration.ofSeconds(3));
```

However, real intervals depend on machine scheduling/timing; to test time-based operators quickly and deterministically, use `withVirtualTime` in the dedicated section below.

## 6. Verifying Terminal Errors: An Error Is a Signal, Not Just a Java Exception

When a `Mono` returns `Mono.error(...)`, **creating** the publisher does not throw an exception immediately:

```java
Mono<String> source =
    Mono.error(new IllegalArgumentException("invalid customer"));

StepVerifier.create(source)
    .expectErrorMatches(error ->
        error instanceof IllegalArgumentException
            && error.getMessage().contains("invalid customer")
    )
    .verify(Duration.ofSeconds(2));
```

A common mistake:

```java
// Wrong target if the error is only emitted on subscribe:
assertThatThrownBy(() -> service.find("invalid"))
    .isInstanceOf(IllegalArgumentException.class);
```

If the service emits `Mono.error(...)` upon subscription, calling `service.find` **does not throw synchronously**. `StepVerifier` is required to observe the terminal error.

### 6.1. Check Error Type Without Pinning Internal Messages Unnecessarily

```java
@Test
void mapsMissingOrderToDomainError() {
    Mono<OrderResponse> source =
        Mono.error(new OrderNotFoundException("o-missing"));

    StepVerifier.create(source)
        .expectError(OrderNotFoundException.class)
        .verify(Duration.ofSeconds(2));
}
```

This assumes `OrderNotFoundException` is an application domain class. For public API contracts, error codes/HTTP statuses often matter more than `getMessage()`; use `WebTestClient` to verify HTTP responses when the goal is verifying WebFlux exception mapping.

### 6.2. `onErrorResume` Can Create False-Positive Passes

Consider the pipeline:

```java
Mono<OrderResponse> source = repository.findById(orderId)
    .map(mapper::toResponse)
    .onErrorResume(error -> Mono.empty());
```

A test calling only `verifyComplete()` can pass even when the database genuinely fails, because the error was turned into an empty completion. To catch this:

- If the contract requires returning an order, assert `expectNextMatches(...)` before `verifyComplete()`.
- If errors must propagate, assert `onError`.
- If the app intentionally falls back, check both the fallback value and any contracted side effects/logs/metrics.
- Never use `onErrorResume(e -> Mono.empty())` to "fix flakiness" when the error represents a real risk to detect.

**Key takeaway:** terminal signal checks must accompany the **cardinality and payload** expected by the business contract.

## 7. Testing Time-Based Asynchrony Without Sleeping

A publisher may emit an item after a delay:

```java
@Test
void waitsForDelayedValue() {
    Mono<String> delayed =
        Mono.just("READY")
            .delayElement(Duration.ofMillis(120));

    StepVerifier.create(delayed)
        .expectNext("READY")
        .verifyComplete();
}
```

This test waits on the real scheduler; with precise delays or long durations, it becomes slow and sensitive to CI load. `Thread.sleep` before subscribing also solves nothing: with a *cold publisher*, the work has not even started yet.

### 7.1. How `expectNoEvent` Differs from `thenAwait`

- `expectNoEvent(Duration)` asserts **no signal occurs** during that interval.
- `thenAwait(Duration)` advances virtual/wait time without asserting upstream remained silent throughout; use it when signals are expected after a waiting period.
- `expectSubscription()` should precede `expectNoEvent` so the subscription signal is not treated as an unexpected event.

Example:

```java
@Test
void valueShouldNotAppearTooEarly() {
    Mono<String> source =
        Mono.delay(Duration.ofMillis(250))
            .map(ignored -> "READY");

    StepVerifier.create(source)
        .expectSubscription()
        .expectNoEvent(Duration.ofMillis(80))
        .expectNext("READY")
        .verifyComplete();
}
```

This is a **wall-clock timing** test and risks slowness/jitter under heavy CI load. For pure retry/backoff/debounce logic, virtual time is better. When measuring real infrastructure latency, pick generous thresholds grounded in SLOs and telemetry rather than tight margins that flake.

### 7.2. Verification Timeouts: Preventing Hung CI Jobs

Example:

```java
StepVerifier.create(repository.findById(orderId))
    .assertNext(order -> assertThat(order.id()).isEqualTo(orderId))
    .expectComplete()
    .verify(Duration.ofSeconds(5));
```

`verify(Duration)` bounds verification time and fails if exceeded. Do not assume every convenience overload uses a project-standard timeout. You can configure a default `StepVerifier` timeout where appropriate, though critical tests should explicitly state finite timeouts.

Avoid overly tight timeouts tuned only to fast local laptops; CI may need extra headroom for container startup, connection pools, and thread scheduling. Excessively long timeouts also slow down debugging when a dependency hangs. Pick bounds based on the boundary and real measurements.

## 8. Virtual Time: Fast, Reproducible Tests for Time Operators

Reactor Test provides `StepVerifier.withVirtualTime(...)`. It replaces eligible pipeline schedulers with a virtual scheduler within the test scope, letting you simulate minutes or hours of delay without actually waiting.

Example with `Flux.interval` emitting once per hour:

```java
@Test
void verifiesThreeHourlyTicksWithoutWaitingThreeHours() {
    StepVerifier.withVirtualTime(() ->
            Flux.interval(Duration.ofHours(1))
                .take(3)
        )
        .expectSubscription()
        .thenAwait(Duration.ofHours(3))
        .expectNext(0L, 1L, 2L)
        .verifyComplete();
}
```

**Mandatory rule:** pass a **supplier `() -> publisher`** so the publisher and operators acquire the scheduler **after the virtual scheduler has been installed**. Creating `Flux.interval(...)` outside and passing the object in can capture the real scheduler, causing the test not to behave as expected.

### 8.1. Virtual Time Model

```mermaid
sequenceDiagram
    participant J as StepVerifier
    participant VT as VirtualTimeScheduler
    participant F as Flux.interval
    J->>VT: Install virtual scheduler
    J->>F: Supplier creates Flux
    J->>F: subscribe + request
    J->>VT: thenAwait(3 hours)
    VT-->>F: Tick 1 hour
    F-->>J: onNext(0)
    VT-->>F: Tick 2 hours
    F-->>J: onNext(1)
    VT-->>F: Tick 3 hours
    F-->>J: onNext(2), onComplete
    J-->>J: PASS
```

### 8.2. Combining `expectNoEvent` with Virtual Time

```java
@Test
void verifiesDelayedEmissionBoundary() {
    StepVerifier.withVirtualTime(() ->
            Mono.delay(Duration.ofMinutes(10))
                .map(ignored -> "AVAILABLE")
        )
        .expectSubscription()
        .expectNoEvent(Duration.ofMinutes(9))
        .thenAwait(Duration.ofMinutes(1))
        .expectNext("AVAILABLE")
        .verifyComplete();
}
```

Do not assume exact tie-breaking at a precise timestamp boundary if a scheduler or operator has specific ordering behavior; for complex deadline verification, design clear time margins and avoid relying on task ordering at identical timestamps unless required by contract.

### 8.3. Why Virtual Time Does Not Replace Integration Tests with Real I/O

`withVirtualTime` is ideal for `delay`, `timeout`, `interval`, `retryWhen`, or logic using schedulers **controlled by Reactor's virtual scheduler**. It **does not** accelerate:

- PostgreSQL queries over the network.
- Real Kafka producers and consumers.
- HTTP requests to another server.
- Docker/container startup.
- `Thread.sleep` or timers not backed by a virtualized scheduler.
- Operations reading wall-clock time outside the virtual scheduler.

Mixing virtual time with real I/O under the assumption that the database will reply "instantly in virtual time" can cause the test to hang or behave unpredictably. Separate **operator timing tests** from **real connectivity tests**, and use finite real timeouts for integration tests.

## 9. Testing Retries and Backoff with `StepVerifier`

Suppose a service calls a dependency that fails transiently twice before succeeding. We want to confirm the retry policy neither gives up too early nor retries forever.

Example testing **operator-level behavior**, without real HTTP/database calls:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import reactor.util.retry.Retry;

@Test
void retriesTwiceThenSucceeds() {
    AtomicInteger attempts = new AtomicInteger();

    StepVerifier.withVirtualTime(() ->
            Mono.defer(() -> {
                int attempt = attempts.incrementAndGet();
                if (attempt < 3) {
                    return Mono.<String>error(
                        new IllegalStateException("temporary")
                    );
                }
                return Mono.just("OK");
            })
            .retryWhen(
                Retry.backoff(2, Duration.ofSeconds(1))
                    .jitter(0d)
            )
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(5))
        .expectNext("OK")
        .verifyComplete();

    assertThat(attempts.get()).isEqualTo(3);
}
```

Explanation:

- `Mono.defer` re-creates the action on each subscription/retry.
- `Retry.backoff(2, ...)` allows up to two retries after the initial subscription, per the illustrative configuration.
- `jitter(0d)` makes the backoff schedule deterministic for operator testing.
- `thenAwait` advances virtual time enough for all retries to finish.
- `attempts.get() == 3` proves it neither skipped retries nor over-retried.

**Limitation:** this does not prove the HTTP client sent three requests or that a real payment provider honors retry headers/idempotency properly. To verify the HTTP boundary, use a real `WebClient` with an HTTP stub and assert the received request count; `StepVerifier` checks the client pipeline signals.

### 9.1. Testing Exhausted Retries

```java
@Test
void exhaustedRetriesBecomeTerminalError() {
    StepVerifier.withVirtualTime(() ->
            Mono.<String>error(
                new IllegalStateException("dependency unavailable")
            )
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(100))
                    .jitter(0d)
            )
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(1))
        .expectError()
        .verify();
}
```

Here the test intentionally asserts only that a terminal error occurred. In real projects, assert the exception type and message/wrapping per contract. Some Reactor retry operators wrap the original exception upon exhaustion; do not assume the terminal exception is the exact original object.

## 10. Backpressure: Controlling How Many Items a Subscriber Requests

A major advantage of `StepVerifier` over `block()` is controlling **demand**.

Example setting initial request to 0:

```java
@Test
void emitsOnlyAfterDemand() {
    StepVerifier.create(Flux.range(1, 3), 0)
        .expectSubscription()
        .thenRequest(1)
        .expectNext(1)
        .thenRequest(2)
        .expectNext(2, 3)
        .verifyComplete();
}
```

- `StepVerifier.create(publisher, 0)` requests zero items initially.
- `thenRequest(1)` sends demand for one item.
- `thenRequest(2)` allows the next two items.
- The test verifies order and completion after receiving all three items.

This verifies **demand mechanics** for an in-JVM pipeline. It does not mean network-bound HTTP consumers or brokers coordinate demand one-to-one with upstream messages; buffering, prefetching, and external protocols introduce their own boundaries.

### 10.1. Backpressure and Prefetch

Operators such as `flatMap`, `publishOn`, or network-backed sources may request upstream data eagerly for buffering. When testing complex pipelines, understand prefetching and where demand is observed. A downstream `thenRequest(1)` does not guarantee **upstream I/O** performs only one fetch.

If the goal is preventing unbounded memory growth, add real load, metrics, or backpressure tests; `StepVerifier` verifies signal and demand semantics but does not measure heap or RSS directly.

### 10.2. Cancellation and Resource Cleanup

For long or continuous streams:

```java
@Test
void cancelsUnboundedStreamAfterTwoItems() {
    StepVerifier.create(Flux.interval(Duration.ofMillis(40)))
        .expectNext(0L, 1L)
        .thenCancel()
        .verify(Duration.ofSeconds(3));
}
```

`thenCancel()` simulates the subscriber canceling the subscription. If the publisher holds connections or listeners, a separate test may be needed to verify real cleanup: after cancellation, does the server stop sending, is the connection released, and does the listener leave the group? Passing `thenCancel` **does not by itself prove** external off-JVM resources were reclaimed.

## 11. Verifying Publisher Paths with `PublisherProbe`

A pipeline with a fallback often needs to verify not just *the returned value*, but also **which publisher branch was actually subscribed**.

Cache-miss example:

```java
import reactor.test.publisher.PublisherProbe;

@Test
void subscribesFallbackWhenPrimaryIsEmpty() {
    PublisherProbe<String> fallback =
        PublisherProbe.of(Mono.just("loaded-from-db"));

    Mono<String> result =
        Mono.<String>empty()
            .switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
        .expectNext("loaded-from-db")
        .verifyComplete();

    fallback.assertWasSubscribed();
    fallback.assertWasRequested();
    fallback.assertWasNotCancelled();
}
```

`PublisherProbe` verifies subscribe, request, and cancel interactions on the chosen branch. However, the example above **does not connect to a real database**; if the fallback is a PostgreSQL adapter, a separate integration test is required to verify the query and data.

**A common trap:** calling `switchIfEmpty(expensiveCall())` where `expensiveCall()` executes side effects eagerly when invoked. If the operation should only run when the fallback is subscribed, verify laziness with `Mono.defer(...)` or an appropriate supplier rather than assuming every argument expression is lazy.

## 12. Using `TestPublisher` to Drive Events into a Pipeline

`TestPublisher` is a test-controlled publisher; it is useful when an operator under test must handle a source emitting signals at controlled moments.

```java
import reactor.test.publisher.TestPublisher;

@Test
void transformsEventsAsTheyArrive() {
    TestPublisher<String> source = TestPublisher.create();

    Flux<String> result =
        source.flux()
            .map(String::toUpperCase);

    StepVerifier.create(result)
        .then(() -> source.next("created"))
        .expectNext("CREATED")
        .then(() -> source.next("paid"))
        .expectNext("PAID")
        .then(() -> source.complete())
        .verifyComplete();
}
```

This tests signal processing as data arrives incrementally, unlike `Flux.just(...)` which emits immediately.

### 12.1. When to Use `TestPublisher`

| Goal | Is `TestPublisher` suitable? | Replacement when real integration is needed |
|---|---|---|
| Testing map/filter/merge emission handling | Yes | No broker needed |
| Testing error paths when upstream emits `onError` | Yes | HTTP stub/broker if failure is network-level |
| Testing cancel/demand semantics | Yes, with proper setup | Real broker/server for cleanup/offsets |
| Testing Kafka serializers/schemas/consumer groups | Insufficient | Testcontainers broker |
| Testing R2DBC driver/SQL/migrations | Insufficient | Real PostgreSQL + R2DBC driver |

`TestPublisher` also offers variants that emit protocol-violating signals to test defensive code; use those only when **testing an operator/adapter meant to handle misbehaving publishers**. In business integration tests, simulate Reactive Streams–compliant sources instead of generating invalid signals that do not reflect production.

## 13. Testing WebFlux Controllers with `WebTestClient` and `StepVerifier`

`WebTestClient` is the HTTP client test tool for WebFlux; it can bind to a controller/application context **without a socket** or connect to a running server. It is suited to verifying:

- Routing, HTTP methods/paths/queries/headers.
- JSON binding/validation and error responses.
- HTTP status, headers, and content type.
- Reactive response bodies, including `Flux` streaming.

`StepVerifier` can be used **after `WebTestClient`** to inspect signals from the response body publisher, especially for SSE or streaming.

### 13.1. Example of a Streaming Event Controller

Suppose we have:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
class OrderEventController {

    private final Flux<OrderEvent> events;

    OrderEventController(Flux<OrderEvent> events) {
        this.events = events;
    }

    @GetMapping(
        path = "/api/events",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    Flux<OrderEvent> stream() {
        return events;
    }
}

record OrderEvent(String orderId, String status) {}
```

In a real application, the publisher might come from an event broker, sink, or service. For illustration, we inject a `Flux` with predefined data:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class OrderEventWebFluxTest {

    @Test
    void streamsEventsThroughReactiveHttpMapping() {
        Flux<OrderEvent> events = Flux.just(
            new OrderEvent("o-1", "CREATED"),
            new OrderEvent("o-1", "PAID")
        );

        WebTestClient client = WebTestClient
            .bindToController(new OrderEventController(events))
            .build();

        Flux<OrderEvent> body = client.get()
            .uri("/api/events")
            .accept(MediaType.TEXT_EVENT_STREAM)
            .exchange()
            .expectStatus().isOk()
            .returnResult(OrderEvent.class)
            .getResponseBody();

        StepVerifier.create(body)
            .assertNext(event -> {
                assertThat(event.orderId()).isEqualTo("o-1");
                assertThat(event.status()).isEqualTo("CREATED");
            })
            .assertNext(event ->
                assertThat(event.status()).isEqualTo("PAID")
            )
            .verifyComplete();
    }
}
```

In this test, `WebTestClient.bindToController(...)` uses a simulated HTTP layer with no real network server. It exercises routing and message conversion, yet **does not** prove Kafka, the database, or TCP sockets work.

### 13.2. Testing an Unbounded SSE Stream

For long-lived publishers, `verifyComplete()` cannot be called if the API is designed to stream indefinitely. Check several items and cancel:

```java
StepVerifier.create(streamingResponseBody)
    .expectNextMatches(event -> event.status().equals("CREATED"))
    .expectNextMatches(event -> event.status().equals("PAID"))
    .thenCancel()
    .verify(Duration.ofSeconds(10));
```

When testing a real running server fed by a broker, beware of races: **subscribe before publishing events** or use a replay/cursor strategy supported by the contract. Publishing before subscribing can drop events on a hot stream; `StepVerifier` does not retroactively buffer signals emitted beforehand.

### 13.3. Checking a Finite Response Body: `WebTestClient` or `StepVerifier`?

| Scope | Verification approach to consider |
|---|---|
| Single JSON object, HTTP 200, specific fields | `WebTestClient.expectBody(OrderResponse.class)` or JSONPath |
| Finite JSON array response | `WebTestClient` body assertion or return `Flux` then `StepVerifier` |
| SSE/NDJSON streaming | `WebTestClient` `returnResult(...)` + `StepVerifier` |
| Backpressure, cancellation, terminal signals | `StepVerifier` |
| Request reaching controllers/filters | `WebTestClient` with appropriate binding or real server |
| HTTP TLS/proxy/ingress | Deployment/network tests; in-memory bound `WebTestClient` is insufficient |

Do not construct a full streaming test just to assert ordinary JSON fields. Use the simplest approach that still proves the boundary you need to protect.

## 14. Testing a Real Reactive Service with R2DBC and PostgreSQL Testcontainers

When the goal is verifying a reactive service actually persists and reads data, do not stop at `Mono.just(...)`. Use Spring Data R2DBC and PostgreSQL Testcontainers to test real driver queries and transactions.

**R2DBC differs from JDBC/JPA:** R2DBC exposes non-blocking APIs and has no `EntityManager` or JPA persistence context. JPA's `flush/clear` rules **do not apply directly** to Spring Data R2DBC. Reactive transactions bind to Reactor Context and the subscriber rather than only imperative thread-local transactions.

Suppose the project has an `OrderEntity` with fields `id`, `externalRef`, `status`, and a repository:

```java
import java.util.UUID;
import org.springframework.data.repository.reactive.ReactiveCrudRepository;

interface OrderRepository
        extends ReactiveCrudRepository<OrderEntity, UUID> {

    Mono<OrderEntity> findByExternalRef(String externalRef);
}
```

### 14.1. Required Dependencies

In a Spring Boot project with managed versions:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-r2dbc")
    runtimeOnly("org.postgresql:r2dbc-postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")
    testImplementation("org.testcontainers:junit-jupiter")

    // Illustrative module per Testcontainers Java 1.x:
    testImplementation("org.testcontainers:postgresql")

    // When migrations use JDBC Flyway, also configure the JDBC driver
    // and migration datasource per project conventions.
}
```

**Migration note:** having an R2DBC connection does not mean Flyway/JDBC migrations automatically get a compatible connection factory. If the project uses Flyway or Liquibase with PostgreSQL, configure schema setup via JDBC or the project's migration setup. The test is only valid when the real schema is created before repositories execute.

### 14.2. Configuring the R2DBC URL with Testcontainers Mapped Port

Do not pass `postgres.getJdbcUrl()` to `spring.r2dbc.url`, because JDBC URLs start with `jdbc:postgresql://...` whereas R2DBC uses `r2dbc:postgresql://...`.

Example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import reactor.test.StepVerifier;

import java.time.Duration;
import java.util.UUID;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class OrderRepositoryR2dbcIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void r2dbcConnection(DynamicPropertyRegistry registry) {
        registry.add("spring.r2dbc.url", () ->
            "r2dbc:postgresql://" + postgres.getHost() + ":"
                + postgres.getMappedPort(5432) + "/"
                + postgres.getDatabaseName()
        );
        registry.add("spring.r2dbc.username", postgres::getUsername);
        registry.add("spring.r2dbc.password", postgres::getPassword);
    }

    @Autowired
    OrderRepository orders;

    @Test
    void savesAndFindsOrderThroughRealPostgres() {
        String ref = "it-" + UUID.randomUUID();
        OrderEntity entity =
            new OrderEntity(UUID.randomUUID(), ref, "CREATED");

        Mono<OrderEntity> operation = orders.save(entity)
            .flatMap(saved ->
                orders.findByExternalRef(ref)
            );

        StepVerifier.create(operation)
            .assertNext(reloaded -> {
                assertThat(reloaded.getExternalRef()).isEqualTo(ref);
                assertThat(reloaded.getStatus()).isEqualTo("CREATED");
            })
            .expectComplete()
            .verify(Duration.ofSeconds(10));
    }
}
```

This is an **illustrative skeleton**, not a standalone runnable class without `OrderEntity`, schema, repository, imports, R2DBC driver, and a container runtime. `OrderEntity` must have proper Spring Data R2DBC mapping and ID generation; this example pre-generates a UUID to avoid relying on database ID generation. If the application uses custom pooling or connection options, supply them per real configuration.

**What this test proves:** a real subscription invoked the R2DBC driver, persisted a record, and queried it back from PostgreSQL. It does **not** prove:

- WebFlux HTTP routing or serialization.
- That an event was sent to Kafka.
- That a multi-statement reactive transaction committed atomically.
- Safe data cleanup when multiple workers run concurrently.

With a shared database, clean up by `ref`/ID or provision separate resources; never `TRUNCATE` a database in use by other workers. A repository test can call `deleteById` after assertions, preferably placed in a lifecycle hook so cleanup runs even on failure, or use a dedicated test database.

### 14.3. Verifying Committed State in a Reactive Transaction

If a reactive service uses `@Transactional` with an appropriate `ReactiveTransactionManager`, the reactive method's transaction is managed during **subscription and publisher completion**. Avoid inferring "committed" just because the method **returned a `Mono` object**.

A sound test:

```java
@Test
void observesCommittedResultAfterServiceCompletes() {
    String ref = "it-" + UUID.randomUUID();

    Mono<OrderEntity> workflow =
        service.createOrder(ref)
            .then(orders.findByExternalRef(ref));

    StepVerifier.create(workflow)
        .assertNext(order ->
            assertThat(order.getExternalRef()).isEqualTo(ref)
        )
        .verifyComplete();
}
```

This assumes `service.createOrder(ref)` returns a publisher with a clear transaction boundary, invoked through a Spring-managed proxy, that **commits before transitioning to completion** via the reactive transaction manager. `then(...)` subscribes to the next query after the create publisher finishes; depending on design, it does not automatically start a new database transaction if upstream/controller still holds a transaction context. To verify an independent commit, confirm how the transaction opens/closes and read via an appropriate subscription/connection; you can separate the invoke and query phases or use `TransactionalOperator` per contract.

**Important:** `@Transactional` on an imperative-style test method is not a reliable way to wrap or roll back asynchronous Reactor execution. Reactive transactions rely on Reactor Context and subscription, so verify service transaction boundaries explicitly and use isolated fixtures/cleanup.

## 15. Testing Errors and Rollback in a Reactive Transaction

A scenario worth testing:

1. Create an order.
2. Write an outbox event in the same reactive transaction.
3. If writing the outbox fails, roll back the order.
4. If both succeed, commit.
5. A publisher/broker processes the event after commit per architecture.

Diagram:

```mermaid
sequenceDiagram
    participant T as StepVerifier
    participant S as Reactive OrderService
    participant TX as ReactiveTransactionManager
    participant DB as PostgreSQL
    T->>S: subscribe(createOrder)
    S->>TX: Begin transaction
    S->>DB: INSERT order
    S->>DB: INSERT outbox
    alt Outbox write fails
        DB-->>S: onError
        TX->>DB: ROLLBACK
        S-->>T: onError
    else Success
        TX->>DB: COMMIT
        S-->>T: onNext(Order), onComplete
    end
```

For error paths, tests must assert **both the terminal error and the absence of committed state**. `expectError()` alone is insufficient: the service could have committed the order before failing on the outbox write.

Test sketch:

```java
String ref = "it-" + UUID.randomUUID();

StepVerifier.create(service.createOrderWithFailingOutbox(ref))
    .expectErrorMatches(error ->
        error instanceof OutboxWriteException
    )
    .verify(Duration.ofSeconds(10));

StepVerifier.create(orders.findByExternalRef(ref))
    .verifyComplete(); // No committed row, if rollback contract holds.
```

This is guiding pseudocode; a real test must trigger the outbox failure in a controlled manner and verify the transaction manager, migrations, and schema. `verifyComplete()` on the second query works if the repository returns `Mono.empty()` when absent. Read state over a connection/transaction **no longer inside the failed transaction**, and use a unique `ref` to avoid colliding with data from another worker.

### 15.1. How `onErrorResume` Can Break Rollback Semantics

Suppose inside the transaction:

```java
orders.save(order)
    .then(outbox.save(event))
    .onErrorResume(error -> Mono.just(fallbackEvent));
```

If an operator swallows the error before the transaction manager observes the terminal signal, the transaction may be treated as having completed successfully depending on how the service is structured. That **can break rollback expectations**. Never assume an `onErrorResume` is harmless: verify whether it sits inside or outside the transaction boundary, whether the fallback alters business semantics, and which errors may be absorbed.

## 16. Connecting `StepVerifier` to a Real Reactive HTTP Client

When the goal is verifying `WebClient` calling an external HTTP service, keep the real client HTTP stack and run a dynamic-port HTTP stub. Then use `StepVerifier` on the `Mono` returned by the client.

Conceptual example:

```java
Mono<PaymentResponse> response = paymentClient.charge(request);

StepVerifier.create(response)
    .assertNext(payment -> {
        assertThat(payment.status()).isEqualTo("APPROVED");
        assertThat(payment.id()).isNotBlank();
    })
    .verifyComplete();
```

However, to count as an HTTP-boundary integration test, you must:

- Start an HTTP stub (WireMock/MockWebServer or equivalent).
- Inject its dynamic base URL into the application's `WebClient` configuration.
- Stub status codes, headers, and JSON bodies per scenario.
- Verify request count, body, and idempotency headers on the stub side.
- Test timeouts, connection failures, 429/503 responses, invalid JSON, and controlled retries when required by contract.

Testing `Mono.just(new PaymentResponse(...))` with `StepVerifier` tests neither HTTP serialization nor the network. Over a real network, use **finite verify timeouts**; never use virtual time to pretend the network returned data.

## 17. Testing Messaging: Producers, Brokers, and Asynchronous Consumers

Reactive code can integrate with Kafka/RabbitMQ via reactive clients or bridge callback APIs into a `Flux`. When testing against a real broker, distinguish at least three milestones:

| Milestone | What happened | Assertion |
|---|---|---|
| Publisher emits request/event | Producer pipeline was subscribed | `StepVerifier` checks source publisher |
| Broker accepts message | Send succeeded per client/broker ack API | Verify ack/metadata provided by publisher |
| Consumer finishes processing | Downstream business side effect reaches final state | Query repository/observable by event ID and await |

Example event-consumption case:

```java
UUID eventId = UUID.randomUUID();
String ref = "it-" + UUID.randomUUID();

// Real publish via the broker client:
StepVerifier.create(eventProducer.publish(eventId, ref))
    .verifyComplete();

// Wait for async side effect via bounded reactive polling:
StepVerifier.create(
    Mono.defer(() -> reservations.existsByEventId(eventId))
        .repeatWhenEmpty(repeats ->
            repeats.delayElements(Duration.ofMillis(100))
        )
        .filter(Boolean::booleanValue)
        .timeout(Duration.ofSeconds(10))
)
.expectNext(true)
.verifyComplete();
```

This snippet illustrates the idea, yet **requires careful attention to `Mono<Boolean>` semantics**: `existsByEventId` normally emits `false`, not `Mono.empty()`. To repeat until `true`, you must **filter `false` into empty before repeating**. Placing `repeatWhenEmpty` before `filter` means it will not repeat when receiving `false`. This is a noteworthy antipattern; below is a better version:

```java
Mono<Boolean> reservationAppears =
    Mono.defer(() -> reservations.existsByEventId(eventId))
        .filter(Boolean::booleanValue)
        .repeatWhenEmpty(repeats ->
            repeats.delayElements(Duration.ofMillis(100))
        )
        .timeout(Duration.ofSeconds(10));

StepVerifier.create(reservationAppears)
    .expectNext(true)
    .verifyComplete();
```

Here, each `false` check is filtered to empty; `repeatWhenEmpty` re-subscribes to poll until `true`, while `timeout` bounds the total wait time. On Reactor versions or overloads that differ from this example, you can use `Flux.interval(...).concatMap(tick -> reservations.existsByEventId(eventId)).filter(Boolean::booleanValue).next().timeout(...)`, verifying semantics and resource limits in your project.

**Important:** `StepVerifier` is just a subscriber. Real broker tests need Testcontainers/CI runtime, serializers/deserializers, real topics/queues, and real consumers, along with `eventId`/`correlationId` isolation policies. If a test publishes and immediately queries once, sees `false`, and fails, that may be a **test timing race**, not an application bug.

### 17.1. Testing Duplicate Delivery with the Exact Same Event ID

A duplicate-delivery test must send the **same logical event** twice. Generating a new event ID each time does not test consumer idempotency.

```java
UUID eventId = UUID.randomUUID();

StepVerifier.create(eventProducer.publish(eventId, ref))
    .verifyComplete();

StepVerifier.create(eventProducer.publish(eventId, ref))
    .verifyComplete();

// Verify downstream has only one reservation for this eventId.
```

Across different tests or workers, event IDs must be distinct. Within the duplicate case itself, intentionally reuse the same event ID.

## 18. `StepVerifier` Cases Prone to False Positives

| Antipattern | Why it is wrong | Remediation |
|---|---|---|
| `assertThat(mono).isNotNull()` | Never subscribed, never checked signals | Subscribe with `StepVerifier` and assert terminal/data |
| Only `verifyComplete()` when data is required | `Mono.empty()` still passes | `expectNextMatches`/`assertNext` before terminal |
| Only `expectNextCount(1)` | Does not verify the right order/tenant | Assert IDs and key fields |
| `block()` without timeout | Can hang CI | `StepVerifier` with finite timeout |
| `Thread.sleep` before subscribing | Cold publisher has not run yet | Subscribe/verify at the right time |
| `expectNoEvent` before `expectSubscription` | `onSubscribe` counts as an event | Expect subscription first |
| Passing a pre-built publisher to `withVirtualTime` | Scheduler may already be captured | Construct publisher inside a lazy supplier |
| Virtual time for real HTTP/DB | Network does not run on a virtual clock | Real timeouts, Testcontainers/real stubs |
| `thenCancel` then claiming upstream completed | Cancel differs from `onComplete` | Assert cancellation only; test cleanup separately |
| Asserting publisher method without checking server/broker | Does not prove real I/O | `WebTestClient`/broker + side-effect assertions |
| Treating `Mono.error` as synchronously thrown | Error emits only on subscribe | `expectError...` |
| Tests hiding errors via `onErrorResume` | Can complete empty | Assert cardinality, error/fallback contract |
| Fixed test data shared across workers | Workers can read/delete each other's rows | Independent fixture IDs and correlation keys |
| Polling `existsById` once right after publish | Consumer has not processed yet | Bounded polling after publish milestone |
| `collectList()` on unbounded stream | Never emits list | `take(n)`/cancel or streaming `StepVerifier` |
| Testing reactive transactions with imperative `@Transactional` | Transaction may not cover async ops | Test service transactions via Reactor Context |
| Skipping cleanup after committing test | Pollutes shared database/broker | Owner-scoped cleanup or isolated resources |

## 19. Timeout and Diagnostics Strategy in CI

A reactive test without a timeout can hang indefinitely if upstream never completes. A test overly strict on millisecond bounds can fail on busy runners even when business logic is right.

Layer your time bounds:

| Test type | Time-control strategy | Guidance |
|---|---|---|
| Synchronous pure operators | Fast verification, short timeout | No database/network needed |
| Pure retry/delay/backoff | `withVirtualTime` | Independent of wall clock |
| Reactive HTTP with stub | Finite timeout tuned to runner | Record request journal and error state |
| R2DBC PostgreSQL Testcontainers | Finite query/test timeout | Wait for container readiness before testing |
| Async broker/consumer | Poll final state by correlation ID with overall timeout | Do not use fixed sleeps |
| Long-lived SSE/stream | Receive $n$ items, `thenCancel` | Verify cancellation/resource cleanup if in contract |

### 19.1. Clear Failure Reporting with Descriptions

`StepVerifier` supports descriptions on steps or entire scenarios in compatible versions. Example:

```java
import reactor.test.StepVerifierOptions;

StepVerifier.create(
        service.find(orderId),
        StepVerifierOptions.create()
            .scenarioName("find order by ID")
    )
    .expectNextMatches(order -> order.id().equals(orderId))
    .as("order ID matches request")
    .verifyComplete();
```

This makes CI logs pinpoint which step failed. Never dump full request bodies containing tokens, PII, or sensitive data into assertion descriptions.

### 19.2. When Stack Traces Alone Are Not Enough

An error like `StepVerifier timed out` only indicates the publisher did not emit the expected signal in time. Collect additional diagnostics:

- `orderId`, `eventId`, or `correlationId` of the invocation.
- Spring WebFlux and adapter traces/logs (without leaking secrets).
- PostgreSQL container logs, migration status, and connection pool state.
- Broker topic/group, offsets, and publisher acknowledgments when using messaging.
- Retry counts and whether `onErrorResume` masked terminal errors.
- Whether subscription occurred and whether backpressure demand or cancel was signaled.
- Whether another consumer in the same worker/topic consumed the message.
- If using virtual time, whether the publisher was constructed inside the supplier.

Do not just raise timeouts before diagnosing whether delay stems from CI load, deadlocks, backpressure, missing subscriptions, or logic bugs.

## 20. Practice: Three Testing Levels for One Order

**Context:** a WebFlux application receives `POST /api/orders`, calls reactive `OrderService`, persists `orders` via R2DBC/PostgreSQL, and emits `OrderCreated` over a broker. The team wants strong protection with fast CI feedback.

### Level A — Operator/Service Unit Test

For `OrderService.validate(input)` returning `Mono<ValidatedOrder>`:

- `quantity = 0` emits `onError(IllegalArgumentException)`.
- Valid request emits one `ValidatedOrder` then `onComplete`.
- Cover all three signal types: value, empty, error.
- Use `StepVerifier` to verify signals.
- For retry/backoff logic, use `withVirtualTime` and count attempts.

### Level B — WebFlux Routing and Binding

Use `WebTestClient` bound to the controller or `@WebFluxTest` per project setup:

- `POST /api/orders` with valid JSON returns 201 and the expected DTO.
- JSON missing `quantity` or with bad types returns errors matching the API contract.
- Invalid `Content-Type`/`Accept` headers are handled per route.
- When responses are `Flux` streams, use `returnResult(...).getResponseBody()` with `StepVerifier`.
- Do not claim PostgreSQL was tested if repositories are mocked.

### Level C — API → PostgreSQL → Broker

Use `@SpringBootTest`, R2DBC PostgreSQL Testcontainers, and a real broker when needed:

- Send requests via `WebTestClient` bound to the appropriate server/context.
- Assert HTTP response and key fields.
- Query committed data via reactive repositories using `StepVerifier`.
- Publish/consume real events with unique `eventId` and await final state.
- Clean up by test ID or use isolated database/broker namespaces.
- Never use virtual time to simulate network calls or real transactions.

| Level | Boundary | Primary tools | What remains unproven |
|---|---|---|---|
| A | Reactor operators/business rules | `StepVerifier`, `TestPublisher`, virtual time | Real HTTP, SQL, broker |
| B | HTTP routing/binding/response | `WebTestClient` + `StepVerifier` for streams | Database and messaging if mocked |
| C | WebFlux → R2DBC → broker | `WebTestClient`, `StepVerifier`, Testcontainers | Production TLS/ingress/network when running embedded stack |

### 20.1. Suggested Test Matrix

| Code | Scenario | Expected signal / side effect |
|---|---|---|
| R01 | `Mono.just(order)` | One `onNext` with matching order, then `onComplete` |
| R02 | `Mono.empty()` | `onComplete` with no items |
| R03 | `Mono.error(domainError)` | `onError` of expected type |
| R04 | `Flux` with three events | Three `onNext` in order, then `onComplete` |
| R05 | Infinite stream | Two items, then `cancel` |
| R06 | 10-minute virtual delay | No event before deadline; emits right when clock advances |
| R07 | Retry twice then succeed | `onNext("OK")`, 3 attempts, complete |
| R08 | Retries exhausted | Terminal error, does not hang |
| R09 | Backpressure requests 0→1→2 | Does not emit beyond requested demand |
| R10 | Valid JSON POST | HTTP 201, correct body/headers |
| R11 | Malformed JSON | HTTP 4xx per contract; service does not write to DB |
| R12 | R2DBC save/query | Row read back by unique `ref` |
| R13 | Reactive transaction fails on outbox | Error and zero committed order/outbox rows |
| R14 | Broker consumer receives event | Final reservation matches `eventId` |
| R15 | Duplicate event | Single side effect per contract |
| R16 | Two CI workers run same test | No collisions on `ref`, key, or event/consumer state |

### 20.2. Self-Check Questions

1. Why does `assertThat(mono).isNotNull()` fail to prove an HTTP request or SQL statement ran?
2. Can `onComplete` and `onError` both occur within a single valid subscription?
3. Why should `expectNoEvent` come after `expectSubscription`?
4. Does `thenCancel` prove the publisher completed successfully?
5. Why does `Mono.empty()` still pass `verifyComplete()`?
6. When should you use `assertNext` instead of `expectNextCount(1)`?
7. What goes wrong if you create `Flux.interval` outside the virtual-time supplier?
8. Why should `withVirtualTime` not be used to "speed up" PostgreSQL Testcontainers?
9. How does an R2DBC reactive transaction differ from JPA persistence context/flush?
10. If HTTP publish completes before the consumer writes a reservation, what assertion is needed?
11. Why does a `false` result from `existsById` fail to trigger `repeatWhenEmpty` unless filtered to empty first?
12. When multiple workers share a topic, does `StepVerifier` automatically isolate each test's events?

## 21. Pre-CI Checklist for `StepVerifier` Tests

- [ ] Test uses `StepVerifier.create(...)` to **subscribe** to the publisher under test.
- [ ] Asserts items, ordering, and count per contract rather than just verifying a publisher object exists.
- [ ] Distinguishes `Mono.empty`, terminal errors, and publishers that never complete.
- [ ] Liveness-sensitive tests all specify finite timeouts.
- [ ] Handles the subscription event appropriately when using `expectNoEvent`.
- [ ] Specifies when `thenCancel` replaces `verifyComplete` on infinite streams.
- [ ] Uses virtual time only with virtualizable publishers/schedulers, constructing the publisher inside the supplier.
- [ ] Verifies retry/backoff attempt counts, final state, and error paths.
- [ ] Understands prefetch/buffering boundaries when testing demand without over-generalizing to I/O.
- [ ] For WebFlux HTTP tests, configures `WebTestClient` binding/server properly and asserts status/body.
- [ ] For R2DBC tests, uses a real driver, database/schema, and real subscription rather than returning `Mono.just`.
- [ ] Verifies reactive transaction config and commit/rollback points via data read outside the transaction.
- [ ] Observes message consumers via final state keyed by event/correlation ID.
- [ ] Uses isolated test data per invocation/worker, reusing IDs intentionally for retries.
- [ ] Avoids `block()` or `Thread.sleep` on event-loop threads, and avoids fixed sleeps to await async work.
- [ ] Avoids swallowing errors via `onErrorResume` without asserting fallback behavior.
- [ ] Cleans up containers, connection pools, and brokers by ownership/lifecycle.
- [ ] Captures logs/tracing sufficient to distinguish timeouts, missing subscriptions, backpressure, and network failures.
- [ ] Tiers fast operator tests separately from heavy infrastructure integration tests in CI.
- [ ] Test names and descriptions state exact verified boundaries without overclaiming.

## Conclusion

`StepVerifier` turns a reactive publisher into a **verifiable signal scenario**: subscribing, inspecting `onNext`, catching `onError` or `onComplete`, regulating demand, simulating time, and canceling subscriptions. It closes the gaps left by merely checking `Mono`/`Flux` objects or blocking synchronously with `block()`, yet **does not manufacture evidence about real infrastructure**.

With WebFlux, pair it with `WebTestClient` to verify HTTP contracts; with R2DBC, use PostgreSQL Testcontainers and reactive queries to verify real data; with messaging, verify publisher acknowledgments and final consumer state by event ID. When real subscriptions execute, transactions/commits are properly scoped, fixtures are isolated, and timeouts are bounded, asynchronous tests become reliable and far less flaky in parallel CI.

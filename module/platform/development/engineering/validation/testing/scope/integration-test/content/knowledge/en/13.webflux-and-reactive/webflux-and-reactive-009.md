# Verifying Streaming with Time and Item-Count Bounds

## 1. Goal: Proving Both Stream Content **and** Bounds

In the **WebFlux and Reactive** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, the goal goes beyond checking whether an endpoint returns HTTP `200`; it is designing integration tests for real interactions across APIs, services, databases, messaging, and external dependencies. In Spring WebFlux, results often take the form `Mono<T>` or `Flux<T>`, and many endpoints stream data **over time** instead of completing immediately like a typical JSON payload.

Imagine `GET /api/orders/{id}/events` continuously emitting order status updates as Server-Sent Events (SSE):

```text
event: order-update
id: order-42:1
data: {"sequence":1,"status":"ACCEPTED"}

event: order-update
id: order-42:2
data: {"sequence":2,"status":"PROCESSING"}

event: order-update
id: order-42:3
data: {"sequence":3,"status":"READY"}
```

A test asserting only `200 OK` proves only that the HTTP handshake succeeded. It does not prove:

- At least one event arrives within the allotted time budget.
- Item payloads, order, and IDs are accurate.
- A finite stream **completes** after $N$ items or an infinite stream **cancels** cleanly after $N$ items.
- No more than the allowed number of items are emitted within a time window.
- Absence of data, timeouts, and errors obey the contract.
- Slow consumers do not cause memory exhaustion, data loss, or indefinitely held resources.

This lesson focuses on defining **temporal bounds**, **cardinality bounds**, and **termination/cancellation conditions**, then verifying them with Reactor `StepVerifier`, `WebTestClient`, and integration tests using real dependencies. Pay special attention to distinguishing what is proven inside the JVM from what is proven across the network and broker/database.

## 2. Identifying the Exact Stream Type Under Test

Three common stream shapes have distinct contracts:

| Publisher shape | Example | Expected termination | What must be tested |
| --- | --- | --- | --- |
| `Mono<T>` | Fetch one order by ID | At most one item, then complete or error | Value/empty/error and response deadline. |
| Finite `Flux<T>` | List 20 stored events | 0 to $N$ items, then complete or error | Item count, ordering, payload, completion, and deadline. |
| Long-lived / open-ended `Flux<T>` | Status-update SSE, message subscription | Usually does not self-complete during test | Receive required items, cancel subscription, release resources. |

**Do not call `verifyComplete()` on a stream designed to run indefinitely.** Waiting for completion can hang the test until a timeout triggers or the environment tears down the stream for non-contract reasons.

Conversely, an API promising **exactly $N$ items and then closing** must not be tested by taking $N$ items and calling `thenCancel()`: that masks bugs that emit extra items or never emit a terminal signal.

### 2.1. Two Bounds That Do Not Substitute for Each Other

- **Cardinality bounds:** "receive exactly 5 events", "receive at least 3 events", "at most 10 events within 1 second".
- **Temporal bounds:** "first event arrives within 2 seconds", "first 5 events arrive within 8 seconds", "fail if silent for 3 seconds".

Tests must state which bound they assert. `take(3)` truncates a stream to 3 items yet **does not verify** upstream lacked a fourth item; `verify(Duration.ofSeconds(5))` bounds test wait time yet **does not verify** total event count without matching `expectNext...` steps.

## 3. Reactor Signal Model and Tester Responsibilities

A Reactive Streams–compliant publisher uses these primary signals:

```mermaid
flowchart TD
    A["Subscriber subscribes"] --> B["onSubscribe(subscription)"]
    B --> C["request(n): grant demand"]
    C --> D{"Publisher"}
    D -->|data available| E["onNext(value)"]
    E --> C
    D -->|success| F["onComplete()"]
    D -->|error| G["onError(error)"]
    C -->|stop receiving| H["cancel()"]
    E -->|stop consuming| H
```

Within a single subscription, `onComplete` and `onError` are mutually exclusive terminal signals. Afterward, the subscriber must receive no further `onNext` from that subscription. `cancel()` requests stopping consumption, not a terminal event like `onComplete`; its effect on sockets, broker consumers, or resource cleanup depends on connectors and propagation latency.

**A core reactive principle:** compliant publishers emit `onNext` only within the **demand** requested by the subscriber. However, internal prefetch/buffer depths inside operators can differ from the demand observed downstream. Testing that a subscriber requests 3 items **does not prove** upstream fetched only 3 records from the database or broker.

### 3.1. Distinguishing Emitted, Consumed, and Processed Counts

Suppose:

```text
Kafka Broker ──► reactive adapter ──► buffer ──► WebFlux SSE ──► HTTP client
  10 events         8 events         6 events      3 events       3 events
```

These numbers illustrate that **every boundary has its own measurement**. An HTTP test receiving 3 events proves 3 events reached the HTTP test subscriber; it does not prove Kafka fetched only 3 records, no backlog remains buffered, or downstream business logic committed exactly 3 side effects.

To verify broker or DB behavior, assert directly at **those boundaries**.

## 4. `StepVerifier`: Expressing Signal Contracts Without Fixed Sleeps

`StepVerifier` from `reactor-test` subscribes to a publisher and checks signal order. Common APIs:

| API | Condition verified |
| --- | --- |
| `expectNext(value)` | Next item equals expected value. |
| `expectNextMatches(predicate)` | Next item satisfies predicate. |
| `expectNextCount(n)` | Receives exactly $n$ items at this position without inspecting content. |
| `expectComplete()` | Stream emits terminal completion after preceding expectations. |
| `expectError(...)` | Stream terminates with matching error. |
| `thenRequest(n)` | Subscriber issues additional demand at this point. |
| `expectNoEvent(duration)` | No signals occur during the given window; note subscription itself counts as an event in the verifier. |
| `thenAwait(duration)` | Advances time without asserting the window remained completely silent. |
| `thenCancel()` | Subscriber cancels subscription as final step; fits infinite streams. |
| `verify(timeout)` | Completes verification within max duration; fails with timeout otherwise. |

### 4.1. Exactly Three Items **and** Completion

With a finite `Flux`:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<String> events = Flux.just(
        "ACCEPTED", "PROCESSING", "READY"
);

StepVerifier.create(events)
        .expectNext("ACCEPTED", "PROCESSING", "READY")
        .expectComplete()
        .verify(Duration.ofSeconds(2));
```

The test fails if:

- Items have wrong values or wrong order.
- The stream errors before emitting all items.
- The stream emits an extra item before completing.
- The stream fails to complete within the 2-second deadline.

When only counting is needed:

```java
StepVerifier.create(events)
        .expectNextCount(3)
        .expectComplete()
        .verify(Duration.ofSeconds(2));
```

The second snippet checks cardinality and terminal state, **not content**. Never leave it as the sole test when event keys, sequences, payloads, or contract schemas matter.

### 4.2. Receiving Three Items of an Infinite Stream, Then Actively Canceling

```java
Flux<Long> ticks = Flux.interval(Duration.ofMillis(100));

StepVerifier.create(ticks)
        .expectNext(0L, 1L, 2L)
        .thenCancel()
        .verify(Duration.ofSeconds(5));
```

Here `Flux.interval` would continue indefinitely if uncanceled. The test verifies **the first three ticks** and then cancels. The valid conclusion is "the subscriber received the first three events in order within 5 seconds and requested cancel". Do not conclude "the publisher only ever emits three events", because the stream was canceled after the third event.

### 4.3. Bounding Total Test Execution Time

A common mistake:

```java
// Can wait a very long time if the stream never completes:
StepVerifier.create(infiniteFlux)
        .expectNextCount(3)
        .verifyComplete();
```

It waits for completion on an infinite stream. Instead:

```java
StepVerifier.create(infiniteFlux)
        .expectNextCount(3)
        .thenCancel()
        .verify(Duration.ofSeconds(8));
```

If 3 items fail to arrive within 8 seconds, the test fails at the deadline. Note this deadline belongs to **`StepVerifier`**; it does not enforce a server or broker deadline.

### 4.4. First-Event Deadline vs. Whole-Stream Deadline

Suppose the contract says "the first event arrives within 1 second, and all 3 events arrive within 5 seconds." To test this directly in a unit/reactive component test:

```java
Flux<OrderEvent> source = orderEventService.stream(id);

StepVerifier.create(
        source.timeout(Duration.ofSeconds(1))
)
        .expectNextMatches(e -> e.sequence() == 0L)
        .expectNextMatches(e -> e.sequence() == 1L)
        .expectNextMatches(e -> e.sequence() == 2L)
        .thenCancel()
        .verify(Duration.ofSeconds(5));
```

**Watch out:** Reactor's `timeout(Duration)` overload typically applies an **inter-signal timeout between consecutive `onNext` signals**, including waiting for the first event—not only the first event. If the contract constrains only the first event and allows larger gaps afterward, write operators/tests matching that contract (e.g., separate first-item timeout or split test cases). The snippet above expresses "no idle gap exceeding 1 second" and all three events within 5 seconds.

In network HTTP integration tests, schedulers, serialization, and CI runners add real latency. Set thresholds per SLO/contract with realistic headroom so tests do not flake falsely.

## 5. Testing "No Events" and "At Most $N$ Events"

These two requirements are frequently misunderstood:

1. **"No events for 500 ms"** asserts over an **observation interval**.
2. **"At most 3 events in 1 second"** asserts both **count** and **measurement window**.

### 5.1. `expectNoEvent` Must Follow `expectSubscription`

`StepVerifier` treats the subscription signal as an event during verification. To assert silence during an initial window:

```java
StepVerifier.create(
        Flux.just("late")
            .delayElements(Duration.ofSeconds(2))
)
        .expectSubscription()
        .expectNoEvent(Duration.ofMillis(500))
        .expectNext("late")
        .expectComplete()
        .verify(Duration.ofSeconds(4));
```

Because this uses a real scheduler, it waits in real time. Avoid calling `expectNoEvent(...)` first without `expectSubscription()`; the test can fail immediately on `onSubscribe` rather than early data.

### 5.2. Bounded Windows Must Close and Observe Cleanly

To verify "at most 3 events in one second", window the stream, collect items in that window, and assert the count. Illustrative pattern for a **wall-clock measurement** away from racy boundaries:

```java
Flux<OrderEvent> events = orderEventService.stream(id);

List<OrderEvent> observed = events
        .take(Duration.ofSeconds(1))
        .collectList()
        .block(Duration.ofSeconds(3));

assertThat(observed).isNotNull();
assertThat(observed.size()).isLessThanOrEqualTo(3);
```

`take(Duration)` bounds the stream to a time window and cancels upstream when the window closes; `block` here is strictly for the **test harness**, never for WebFlux handlers. If anything stalls, `block(Duration)` caps the wait.

**Limitation:** scheduler jitter, subscribe/network latency, and events landing near the 1-second boundary can skew measurements. For production policies, define when the measurement window starts and acceptable tolerances. For **exact logical-time counts**, component tests with virtual time work better. For true throughput/rate limits under load, use dedicated performance tests instead of expecting a simple CI functional test to act as a precision meter.

### 5.3. `take(N)` Does Not Prove Upstream Lacks an $(N+1)$-th Element

```java
Flux<Integer> source = Flux.range(1, 1000);

StepVerifier.create(source.take(3))
        .expectNext(1, 2, 3)
        .expectComplete()
        .verify(Duration.ofSeconds(1));
```

This test passes even though `source` has 1,000 items. It proves only that **the `take(3)`-bounded view** emits three items and completes. If the API contract is "the backend never returns more than three records", test the **original publisher** completing after three items, or assert pagination/limit behavior at the DB/adapter boundary. Never accidentally truncate streams in tests and hide over-emission bugs.

## 6. Virtual Time: Fast, Less-Flaky Timer Testing

When publishers use Reactor timers or delays, `StepVerifier.withVirtualTime(...)` drives virtual time instead of sleeping in real time. This excels for pure reactive logic such as retry delays, idle timeouts, and intervals:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofSeconds(1)).take(3)
)
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(3))
        .expectNext(0L, 1L, 2L)
        .expectComplete()
        .verify(Duration.ofSeconds(2));
```

Three seconds of **logical time** advance instantly on the virtual scheduler; the `verify(2 seconds)` timeout still bounds real-world test duration. This verifies the sequence `0, 1, 2` and completion after three ticks on the virtual-time-controlled scheduler.

### 6.1. Why Must the Publisher Be Created **Inside the Supplier**?

```java
// Likely wrong: publisher/timer is assembled outside the virtual scheduler scope.
Flux<Long> createdTooEarly =
        Flux.interval(Duration.ofSeconds(1));

StepVerifier.withVirtualTime(() -> createdTooEarly.take(3))
        // ...
        ;
```

Operators that allocate or capture a scheduler may already have bound to the real scheduler before virtual time is installed. Creating the publisher **inside the `() -> ...` lambda** lets Reactor virtual time intercept scheduler factories properly.

If a source explicitly captures a non-virtualized scheduler or uses system clocks/`Thread.sleep`/real networking, virtual time **cannot** accelerate it.

### 6.2. Testing Timeouts with Virtual Time

Suppose a stream emits only after 5 seconds, yet the contract forbids silence over 2 seconds:

```java
StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofSeconds(5))
                .timeout(Duration.ofSeconds(2))
)
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(2))
        .expectError(java.util.concurrent.TimeoutException.class)
        .verify(Duration.ofSeconds(2));
```

The test verifies the timeout fires at the expected logical moment. If the app uses `onErrorResume` to turn timeouts into fallback events, assert the **contracted fallback** rather than assuming `expectError`.

### 6.3. Virtual Time Does Not Replace Real Integration

Never use virtual time to claim you proved:

- Socket/TLS/HTTP streaming over real networks.
- Kafka consumer message delivery within target CI latency.
- R2DBC queries executing in real PostgreSQL.
- TCP timeouts or DNS failures of downstream services.

Virtual time verifies **controlled timer/scheduler logic**. Integration tests with real dependencies still need real deadlines, logs, health/readiness checks, and assertions at interaction boundaries.

Because virtual schedulers can affect shared scheduler factories during a test, avoid running global-scheduler virtual-time tests concurrently with other tests unless isolated; never leave custom scheduler overrides active globally after a test finishes.

## 7. Backpressure: Requesting Items Does Not Equal Processing Items

Reactive Streams uses `request(n)` for subscribers to signal demand. `StepVerifier` can verify basic backpressure behavior with `initialRequest = 0`:

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

List<Long> requests = new CopyOnWriteArrayList<>();

Flux<Integer> source = Flux.range(1, 5)
        .doOnRequest(requests::add);

StepVerifier.create(source, 0)
        .expectSubscription()
        .thenRequest(2)
        .expectNext(1, 2)
        .thenRequest(3)
        .expectNext(3, 4, 5)
        .expectComplete()
        .verify(Duration.ofSeconds(2));

assertThat(requests).containsExactly(2L, 3L);
```

Assumes AssertJ `assertThat` is imported. With `Flux.range` and `doOnRequest` directly on the source as shown, requests of 2 and 3 are cleanly observed. Once `publishOn`, `flatMap`, `limitRate`, or prefetching operators sit in between, upstream demand can **differ** from downstream requests; never extrapolate this illustrative test into a universal assumption for every pipeline.

### 7.1. Comparing `request(n)`, `take(n)`, and `buffer(n)`

| Operation | Primary effect | What it does not guarantee |
| --- | --- | --- |
| `request(n)` | Subscriber grants permission for up to $n$ more items per demand protocol | Does not stop upstream prefetching; does not force completion. |
| `take(n)` | Caps items in the view, completes and cancels source after $n$ | Does not prove the original source had only $n$ events. |
| `buffer(n)` | Groups items into lists of size $n$ (final list may be smaller) | Does not make an infinite stream finite; can raise memory use and alter upstream demand. |
| `limitRate(...)` | Replenishes demand in batches across a pipeline segment | Does not replace performance tests or end-to-end queue bounds. |
| `timeout(d)` | Emits error if no signal arrives within $d$ | Does not guarantee accurate event processing or automatic cleanup of external dependencies. |

For hot sources or sources that ignore backpressure, a slow subscriber can trigger drops, buffering, overflow errors, or other operator/connector behaviors. Document the **overload strategy** (buffer size, drop policy, error behavior, replay rules) and write dedicated tests for that policy.

### 7.2. Testing Subscription Cancellation and Cleanup

Long-lived publishers must have a strategy to close resources when clients cancel:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

AtomicBoolean cancelled = new AtomicBoolean(false);

StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofSeconds(1))
                .doOnCancel(() -> cancelled.set(true))
)
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(2))
        .expectNext(0L, 1L)
        .thenCancel()
        .verify(Duration.ofSeconds(2));

assertThat(cancelled).isTrue();
```

This tests an **in-JVM Reactor publisher**, proving the cancel callback ran on the test publisher. It does not prove TCP sockets closed immediately, Kafka offsets committed, or consumer groups released all resources. With real connectors, add instrumentation/logs and assertions at the external boundary.

## 8. Testing SSE via WebFlux `WebTestClient`

`WebTestClient` supports reactive HTTP testing. Distinguish two modes:

- **Bound to application/controller/context:** processes requests inside the test process without opening real sockets.
- **Bound to server via base URL:** sends real HTTP over the network to a live server, ideal for testing transport, SSE framing, and local server runtime together.

In this chapter, the example below uses **real HTTP on a random port** to test an SSE stream; because it runs locally, it still does not test production ingress, proxies, or TLS.

### 8.1. Illustrative SSE Controller

Assumes Java 17+, Spring WebFlux, and Reactor:

```java
import java.time.Duration;
import java.util.UUID;

import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;

record OrderSignal(long sequence, String status) {}

@RestController
@RequestMapping("/api/orders")
class OrderStreamController {

    @GetMapping(
        path = "/{id}/events",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    Flux<ServerSentEvent<OrderSignal>> events(
            @PathVariable UUID id) {

        return Flux.interval(Duration.ofMillis(100))
                .map(seq -> ServerSentEvent
                        .<OrderSignal>builder()
                        .id(id + ":" + seq)
                        .event("order-update")
                        .data(new OrderSignal(seq, "PENDING"))
                        .build());
    }
}
```

This is a **timer-simulated SSE source**, not a real stream from PostgreSQL or Kafka; it clarifies HTTP SSE framing and subscriptions. Because the source has no natural end, tests must read a bounded count and cancel. In production, read status from reactive services/brokers with clear IDs/correlation and enforce authorization checks on the order ID.

### 8.2. Real-Socket Test: First Three Events Within Deadline

```java
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.test.web.reactive.server.FluxExchangeResult;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderSseHttpIT {

    @LocalServerPort int port;

    @Test
    void receivesThreeEventsAndCancelsWithinDeadline() {
        UUID id = UUID.randomUUID();

        WebTestClient client = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .responseTimeout(Duration.ofSeconds(8))
                .build();

        FluxExchangeResult<ServerSentEvent<OrderSignal>> result =
                client.get()
                        .uri("/api/orders/{id}/events", id)
                        .accept(MediaType.TEXT_EVENT_STREAM)
                        .exchange()
                        .expectStatus().isOk()
                        .expectHeader().contentTypeCompatibleWith(
                                MediaType.TEXT_EVENT_STREAM)
                        .returnResult(
                                new ParameterizedTypeReference<
                                        ServerSentEvent<OrderSignal>>() {}
                        );

        Flux<ServerSentEvent<OrderSignal>> body =
                result.getResponseBody();

        StepVerifier.create(body)
                .assertNext(e -> {
                    assertThat(e.id()).isEqualTo(id + ":0");
                    assertThat(e.event()).isEqualTo("order-update");
                    assertThat(e.data().sequence()).isZero();
                })
                .assertNext(e -> {
                    assertThat(e.id()).isEqualTo(id + ":1");
                    assertThat(e.data().sequence()).isEqualTo(1);
                })
                .assertNext(e -> {
                    assertThat(e.id()).isEqualTo(id + ":2");
                    assertThat(e.data().sequence()).isEqualTo(2);
                })
                .thenCancel()
                .verify(Duration.ofSeconds(8));
    }
}
```

This assumes the app boots as a **Spring WebFlux server**, scans `OrderStreamController`, Jackson deserializes `OrderSignal`, and the project includes `spring-boot-starter-webflux`, `spring-boot-starter-test`, `reactor-test`, and a compatible HTTP client. If both Spring MVC and WebFlux are on the classpath, verify the configured **web application type**; never assume the reactive stack runs just because `Flux` is used.

Using `WebTestClient.bindToServer()` avoids relying on whether a particular Spring Boot version auto-binds a client for random ports. `responseTimeout` bounds the client waiting for the initial response per connector behavior; **the total deadline to receive three items** is enforced by `StepVerifier.verify(Duration)`. Those two timeouts are distinct.

**Evidence obtained:** the local HTTP server returns SSE status/content type; the client decodes three events with accurate IDs and sequences within the test budget, then cancels the body subscription. **Not yet proven:** that events come from a real DB/broker, survive network faults, or that the server frees resources immediately upon client cancel.

### 8.3. Why Avoid `expectBodyList(...)` on Infinite SSE?

`expectBodyList` or `collectList` tries to consume until stream completion. On an endless endpoint, tests hang, exhaust memory, or hit timeouts without reporting diagnostics about the first three events. Use `returnResult(...).getResponseBody()` to inspect the `Flux` and call `thenCancel()` once sufficient evidence is collected.

For **NDJSON** (`application/x-ndjson`) endpoints, each element decodes via `bodyToFlux`/`returnResult(Dto.class)`. NDJSON and SSE use different framing: SSE carries `event`, `id`, and `data` fields; never run NDJSON assertions and claim SSE framing was verified.

## 9. Testing Time and Item-Count Contracts at the API Level

Streaming requirements should translate into executable contracts:

| Contract | Appropriate test | Valid conclusion |
| --- | --- | --- |
| "API returns exactly 10 events then closes" | Receive 10 events, `expectComplete()`, `verify(timeout)` | Exact count and expected completion within deadline. |
| "SSE streams continuously; first 3 events within 5s" | `expectNext...` × 3, `thenCancel()`, `verify(5s)` | First three events arrived accurately; client canceled. |
| "Nothing emitted in first 200 ms" | `expectSubscription().expectNoEvent(200ms)` | Silence within observation window. |
| "Idle over 2s triggers timeout error" | `timeout(2s)` + virtual time/unit or real integration test | Idle-timeout rule holds at tested layer. |
| "Throttled to at most 100 events/s" | Count events in fixed window with tolerance or proper instrumentation | Rate cap at measurement boundary; does not prove upstream throughput. |
| "Consumer pulls in batches of 2 + 3" | `StepVerifier.create(..., 0).thenRequest...` | Demand and signals verified on pipeline; insufficient for whole broker. |
| "When client disconnects, resources close" | Cancel test + `onCancel`/dispose instrumentation or connector metrics | Closure at instrumented boundary; does not prove every resource auto-frees. |

### 9.1. Total Deadline vs. Per-Event Deadline

Consider a stream emitting events at 0.1s, 0.2s, and 4.9s:

- **"First 3 events within 5s"** passes.
- **"Gap between consecutive events $\le 1$ second"** fails.
- **"First event within 200 ms"** passes.

Hence `verify(Duration.ofSeconds(5))` across three events **does not** prove idle gaps are bounded by 1 second. To enforce inter-event gaps, apply an operator timeout or write per-interval checks using `expectNoEvent` or timers.

### 9.2. Tests Must Not "Prettify" Upstream Speed

Putting `take(3)` **inside the service** to make data look finite can mask an infinite-stream bug. If the API contract genuinely states "emit at most 3 updates then close", `take(3)` is **part of the implementation contract**, and tests must verify the endpoint completes and releases source subscriptions; if the contract is an infinite SSE stream, never force the endpoint to complete just for test convenience.

Place observation bounds **on the test client side** when safely testing long-lived streams, and note explicitly that this does not prove total source cardinality.

## 10. Real Databases and Messaging in Reactive Integration Tests

The timer-based HTTP example in Section 8 touched no real dependencies. In an integration testing module, add tests proving WebFlux integrates cleanly with PostgreSQL, Kafka/Redis, or external services.

### 10.1. R2DBC Differs from JDBC: Connection and Transaction Differences

In Spring WebFlux + R2DBC PostgreSQL, queries can return `Flux<OrderRow>`. That is a reactive publisher; tests must **subscribe** to execute the query.

```java
Mono<Long> count = databaseClient
        .sql("select count(*) as total from orders where customer_id = :id")
        .bind("id", customerId)
        .map((row, metadata) ->
                ((Number) row.get("total")).longValue()
        )
        .one();

StepVerifier.create(count)
        .expectNext(3L)
        .expectComplete()
        .verify(Duration.ofSeconds(5));
```

This uses `DatabaseClient` with an illustrative table/query. When using `.block()` in a test harness to read results, bound it with a timeout and **never** call blocking APIs on a WebFlux event-loop thread. R2DBC transactions require `ReactiveTransactionManager`, with transaction context carried in Reactor `Context` rather than thread-local JDBC transactions.

### 10.2. Wiring PostgreSQL Testcontainers Properly to R2DBC

`PostgreSQLContainer<?>` exposes JDBC URLs for traditional JDBC tests. For R2DBC applications, construct the corresponding `r2dbc:postgresql://...` URL:

```java
@Container
static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

@DynamicPropertySource
static void reactiveDatabase(DynamicPropertyRegistry registry) {
    registry.add("spring.r2dbc.url", () ->
            "r2dbc:postgresql://"
            + postgres.getHost() + ":"
            + postgres.getMappedPort(5432) + "/"
            + postgres.getDatabaseName());
    registry.add("spring.r2dbc.username", postgres::getUsername);
    registry.add("spring.r2dbc.password", postgres::getPassword);
}
```

Assumes `@Testcontainers`, `@Container`, compatible R2DBC PostgreSQL driver, Testcontainers JUnit/PostgreSQL, and Docker. `@DynamicPropertySource` must sit on the test class/supporting base; the URL must use the host and mapped port provided by Testcontainers. If using Flyway or Liquibase over JDBC for migrations, configure a separate **JDBC migration path** per your Spring Boot version; `spring.r2dbc.url` does not run migrations automatically.

Never swap PostgreSQL for an in-memory fake when testing reactive SQL, unique constraints, transaction isolation, or real pagination queries. Conversely, tests checking only `Flux` `map`, `filter`, and `timeout` should normally use virtual time and synthetic sources for speed.

### 10.3. Broker Streams and Message Redelivery

When SSE reflects events from Kafka or another broker:

```mermaid
flowchart LR
    P["Producer"] --> K[("Kafka broker")]
    K --> C["Reactive consumer/adapter"]
    C --> R["Flux<OrderEvent>"]
    R --> W["WebFlux SSE"]
    W --> H["HTTP client / StepVerifier"]
    C --> D[("Projection DB")]
```

Distinguish multiple pieces of evidence:

1. **Publisher/broker test:** message with expected key, payload, schema, and event ID was accepted by the broker.
2. **Consumer test:** adapter parses messages, honors retry/idempotency, and handles offsets/acks accurately.
3. **SSE HTTP test:** client receives expected events/frames with proper timeout and cancel behavior.
4. **State integration test:** projection/database reflects committed business effects.

Receiving three SSE events does not prove the broker delivered only three records. `take(3)` or canceling the body stops the HTTP subscription, while consumer offset commits and connection closure depend on the connector. For Kafka, verify consumer groups, unique event IDs, startup partition assignment, retries/rebalances, and redelivery where appropriate.

### 10.4. Subscription Timing: Hot Streams Can Miss Events

`Flux.interval` is a cold publisher in our snippet, whereas streams built on `Sinks.Many`, `share()`, or live feeds can be hot. Events emitted **before the test subscribes** can be lost without a replay buffer.

When an integration test wires a producer and consumer:

- Ensure the consumer/subscription is ready before triggering events.
- Use unique correlation IDs and dedicated test consumer groups or isolated topics/data.
- If replay is required, test replay per contract rather than assuming hot streams retain everything.
- Never rely on `Thread.sleep` as the sole way to "wait for consumer readiness"; wait on observable conditions, assignments, or readiness probes.

## 11. Handling Streaming Errors Without Swapping Evidence

From a test's perspective, a stream can end in three ways: **complete**, **error**, or **subscriber cancel**. HTTP streaming adds client disconnects and transport faults.

| Situation | What to test | What not to conclude |
| --- | --- | --- |
| Service returns `Flux.error` | Error type/HTTP mapping before body starts; signal/connection behavior after streaming starts | Do not assume HTTP status can change after headers committed. |
| Prolonged silence | Business/client timeout per contract | Upstream may not be dead; simply no valid events occurred. |
| Reactive DB query fails | Reactor error + SQL/driver logs, transaction rollback | Do not assume HTTP requests always return the same status if body already started streaming. |
| Client cancels | Publisher observes cancel; resources stop per connector | Does not prove broker acked or all server resources freed instantly. |
| Kafka redelivery | Consumer avoids duplicate projection writes per event ID | Do not claim end-to-end exactly-once without supporting design and proof. |
| Server keeps emitting to slow client | Backpressure/drop/buffer/overflow per policy | Do not assume "reactive" guarantees bounded memory automatically. |

### 11.1. Once the Response Starts, Status Codes May Be Unchangeable

With SSE, the server may already have sent HTTP `200 OK` and several events. If the fourth event fails, in many cases **headers cannot be rewritten to `500`** after commit. The client may observe an aborted/errored stream rather than a fresh HTTP `500` response.

Therefore, never write tests expecting every error inside a streaming `Flux` to become HTTP `500`. Separate:

- Errors **before response commit**: can map to HTTP status/error bodies via framework handlers.
- Errors **after partial streaming**: test terminal behavior, protocol/transport signals, and logs per contract.

### 11.2. Retries Can Duplicate Events

`retryWhen(...)` can resubscribe to the source after an error. If the source reads from a cursor without clear idempotency/replay semantics, pre-error events can reappear. Tests can send stable `eventId` values, inject a source error, and observe:

```text
Source first subscription: E1, E2, ERROR
Source second subscription: E1, E2, E3, COMPLETE

Consumer sees: E1, E2, E1, E2, E3
```

This sequence is **illustrative**. If UIs or projections forbid duplicate events, deduplicate by event ID at the appropriate boundary. Never treat `retryWhen` as "guaranteed once-only delivery".

## 12. How to Reduce Timing Flakiness in CI

### 12.1. Apply Timeouts to the Right Target

- `StepVerifier.verify(Duration)`: prevents tests from hanging forever.
- Reactor `timeout(Duration)`: enforces or tests **inter-signal idle timeouts** on a publisher.
- `WebTestClient.responseTimeout(Duration)`: bounds client/connector wait for HTTP response, without replacing the total deadline to receive $N$ events.
- Socket/connect/read timeouts: configured at the HTTP client/transport when verifying real network behavior.
- Broker/R2DBC timeouts: owned by clients/drivers; can fail the `Flux` before `StepVerifier`'s deadline.

Document in tests and CI reports **which timeout expired**. A bare `TimeoutException` does not tell you whether the stream lacked events, the Kafka consumer lacked assignment, or the network failed to connect.

### 12.2. Avoid Overly Tight Timelines

A 100 ms `Flux.interval` on CI can deliver events at 105, 140, or 260 ms due to OS scheduling and shared runner load. A contract asserting "first event within exactly 100 ms" is brittle. Use realistic thresholds with headroom, measure per-event latency when SLOs are in scope, and separate performance tests from functional tests.

**Never** call `Thread.sleep(1000)` and assert list size as your primary synchronization mechanism: if the scheduler runs slowly, assertions fail prematurely; if fast, tests waste time. Use `StepVerifier`, Awaitility, or observable conditions with finite timeouts.

### 12.3. Resource Isolation and Cleanup

- Assign unique `orderId`, `eventId`, and correlation IDs per test.
- Never share global `Sinks.Many`/hot sources across test classes without resetting/isolating them.
- With Testcontainers, manage PostgreSQL/Redis/Kafka migrations and data cleanly.
- Open-ended streams must cancel/dispose in tests so connections and threads do not leak past assertions.
- Verify `StepVerifier.thenCancel()` works as designed, and for real dependencies verify resources close or release per policy.
- Never rely on an HTTP connection/body from an earlier test staying open.

## 13. Diagnostic Workflow When a Streaming Test Fails

| Symptom | First question | Evidence source |
| --- | --- | --- |
| Test hangs without finishing | Is the stream designed to be infinite? Are `thenCancel`/`expectComplete` right? | `StepVerifier` script, signal timeline. |
| Never receives first event | Was subscription ready? Did a hot source emit early? Was demand granted? | Subscribe/request logs, consumer assignment, correlation ID. |
| Receives fewer than $N$ events before deadline | Is the stream slow, filtered, dropped, or backpressured? | Per-event timestamps, `doOnNext`/`doOnRequest`, server logs. |
| Events out of order or wrong IDs | Does the source guarantee ordering? Are merges, parallelism, or retries involved? | Event IDs, keys/partitions, `flatMap`/`concatMap`, broker metadata. |
| `expectComplete` test fails | Is the stream infinite or waiting on more input? | Finite/infinite contract, terminal logs. |
| Resources keep running after cancel | Does the connector propagate cancel? Does the worker have cleanup hooks? | `doFinally`, connection metrics, consumer lifecycle. |
| Virtual-time test fails to advance | Was the publisher built outside the supplier, using a non-virtualized scheduler, or blocking? | How `Flux` was constructed, scheduler/test harness. |
| HTTP status passes yet event body fails | Headers already committed before codec/stream error | `WebTestClient` result, body error, server/codec logs. |
| CI fails only when running multiple tests | Shared sink/topic/IDs, context caching, global schedulers, port conflicts | Test IDs, Docker logs, isolation strategy. |
| Database returns missing data | Did the query subscribe/commit? Reading the right datasource? | R2DBC queries, transaction state, Testcontainers/migration logs. |

### 13.1. Recording Reproducible Failure Evidence

A streaming failure report should capture:

```text
Test:           OrderSseHttpIT.receivesThreeEventsAndCancelsWithinDeadline
Application:    commit / build version
Transport:      WebTestClient bindToServer; Spring WebFlux RANDOM_PORT
Endpoint:       GET /api/orders/{id}/events (id safely redacted/synthetic)
Expected:       First 3 events in order within 8 seconds, then cancel
Observed:       2 events; third event did not arrive before deadline
Environment:    Java/Spring/Reactor versions, CI runner, profile
Dependencies:   PostgreSQL/Kafka image versions if actually used by test
Evidence:       timestamps, event IDs, server logs, StepVerifier failure,
                consumer readiness, resource metrics
```

This is an **illustrative report**, not output from an actual CI run. Never log bearer tokens, passwords, secret-bearing connection strings, PII, or sensitive payloads into uncontrolled logs or artifacts.

When failures stem from **container startup**, fix Docker/Testcontainers readiness first; when HTTP connects yet emits no events, inspect publisher/subscriber timelines; when events arrive yet projections fail, investigate consumers and DB transactions. Never treat raising `verify(timeout)` as a universal fix.

## 14. Scenario Exercises

### Scenario A — Test Waiting for Completion on an Infinite SSE Stream

```java
StepVerifier.create(sseFlux)
        .expectNextCount(3)
        .verifyComplete();
```

**Question:** why does the test not terminate?

**Hint:** the SSE contract has no terminal completion. After receiving three events, the test keeps waiting for `onComplete`. If only the first three events matter, use `thenCancel().verify(Duration.ofSeconds(...))`; if the real endpoint promised to complete after three events, keep `expectComplete` and fix the implementation bug.

### Scenario B — `take(5)` Passing Even When Upstream Emits 200 Events

```java
StepVerifier.create(repository.stream().take(5))
        .expectNextCount(5)
        .verifyComplete();
```

**Question:** has this proven the repository returns at most 5 records?

**Hint:** no. The test itself truncated the output at five elements. If the repository contract guarantees at most five records, test the original publisher completing on time or verify real pagination/`LIMIT` queries in the database.

### Scenario C — Silence During the First 200 ms

```java
StepVerifier.create(delayedFlux)
        .expectNoEvent(Duration.ofMillis(200))
        .thenCancel()
        .verify();
```

**Question:** why might the verifier fail immediately?

**Hint:** `onSubscribe` also counts as an event. Place `expectSubscription()` before `expectNoEvent`; for Reactor-scheduler delays, prefer virtual time to avoid sleeping and verify clean windows.

### Scenario D — WebFlux Test Passes Yet Real HTTP SSE Fails

`StepVerifier` on the service `Flux` passes, yet `WebTestClient` over a random port fails to parse `event`/`data`.

**Hint:** service tests verify only Reactor signals, not content types or SSE framing/codecs. Use `WebTestClient.bindToServer()`, `Accept: text/event-stream`, and `returnResult(ParameterizedTypeReference<ServerSentEvent<...>>)` to verify real HTTP responses.

### Scenario E — Kafka Event Sent Before Subscriber Readiness

A test triggers the producer first, waits 100 ms, and then subscribes to a hot `Flux`. In CI it occasionally misses the event and times out.

**Hint:** distinguish hot vs. cold semantics and subscription/consumer assignment points. Wait for readiness via observable signals, use unique event IDs, and test replay if promised by the system; never use fixed sleeps to "estimate" subscriber readiness.

### Scenario F — SSE Canceled Yet Kafka Consumer Still Holds Connection

The HTTP client called `thenCancel()`, yet server metrics show the broker consumer was never released.

**Hint:** distinguish canceling the HTTP body from the broker adapter's lifecycle. If an adapter shares one consumer across many subscribers, keeping the connection open may be intentional; if each subscriber owns a dedicated resource, inspect `doFinally`/`usingWhen`/dispose/cancellation propagation and test resource state with instrumentation instead of asserting callbacks on a fake `Flux`.

### Capstone Exercise

Design three separate tests for an order SSE API:

1. **Reactor component test:** use `withVirtualTime` to verify 3 updates spaced 1 logical second apart then complete, or cancel if the stream has no terminal signal. Verify payload, sequence, and deadline.
2. **Real HTTP streaming test:** use `@SpringBootTest(RANDOM_PORT)` and `WebTestClient.bindToServer()` to receive three SSE events within 8 seconds, checking ID/payload/content type, then cancel.
3. **Real-dependency integration test:** use PostgreSQL R2DBC or Kafka Testcontainers per application design; seed fixtures with unique event IDs, verify HTTP events reflect real data, and test cleanup/cancel/redelivery at observable boundaries.

For each test, write out **Given – When – Then**, finite vs. infinite publisher, initial demand, time limits, complete/cancel conditions, which data sources are real, and what **cannot** yet be concluded from a green result.

## 15. Pre-CI Checklist for Streaming Tests

- [ ] Distinguishes `Mono`, finite `Flux`, and `Flux` with no natural terminal signal.
- [ ] Explicitly specifies **exact**, **at least**, or **at most** item counts within a window.
- [ ] Separates first-event deadline, idle-gap deadline, and total deadline without conflating them.
- [ ] Infinite streams use `thenCancel` and explicit cleanup rather than waiting infinitely on `verifyComplete`.
- [ ] Finite streams assert terminal signals after the exact item count without masking extra items via `take(n)` in tests.
- [ ] Asserts payload content, ID/sequence, and ordering when contracted, rather than `expectNextCount` alone.
- [ ] Places `expectNoEvent` after `expectSubscription` when checking initial silence.
- [ ] Pure Reactor timer tests use virtual time properly, creating publishers inside the supplier.
- [ ] Never misrepresents virtual time as proof of real HTTP/DB/Kafka latency.
- [ ] Backpressure tests distinguish downstream demand from upstream prefetching/buffering.
- [ ] SSE HTTP tests check proper content type/framing with `WebTestClient` and consume body `Flux` boundedly.
- [ ] R2DBC/Kafka integration tests run real containers, proper migrations/fixtures, and isolated event IDs.
- [ ] Data, hot sources, consumer groups, and long-lived resources are isolated or cleaned up on cancellation.
- [ ] CI enforces finite timeouts, timestamped logs, and never leaks secrets.
- [ ] Test conclusions stay strictly within **observed boundaries**, never equating `200 OK` with an entire healthy event flow.

## Conclusion

Verifying streaming in WebFlux goes beyond checking whether a publisher emits data. A trustworthy test specifies **how many items**, **within what time**, **in what order**, and **where it terminates or cancels**. `StepVerifier` checks Reactor signals, demand, and terminal states; `withVirtualTime` exercises timer/timeout logic independently of wall clocks; `WebTestClient` against a real HTTP server tests SSE framing and local transport; and PostgreSQL R2DBC/Kafka Testcontainers supply real persistence and messaging evidence. Understanding each test type's limits, bounding deadlines, avoiding fixed sleeps, and isolating test data and consumers make integration test suites more stable in CI without mistaking a handful of received events for a fully verified system.

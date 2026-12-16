# Distinguishing Subscription from When Side Effects Actually Occur

> **Chapter:** WebFlux and Reactive  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — designing integration tests to verify real interactions across API, service, database, messaging, and external dependencies. The lesson connects JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable test suites in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **assembly** (constructing a publisher), **subscription** (registering a consumer), **execution** (running I/O and side effects), **terminal signals**, and **commit**.
2. Explain why a method returning `Mono`/`Flux` may **not yet have written to the database, called HTTP, or published to Kafka**, and why certain side effects can still happen **before** subscription.
3. Use `Mono.defer`, `Mono.fromSupplier`, `flatMap`, `then`, and `doOn...` hooks for their proper purposes; avoid calling `subscribe()` inside business services or controllers to "trigger" detached work.
4. Write `StepVerifier` tests verifying values, errors, completion, and cancellation without equating an invoked hook with committed data.
5. Write WebFlux integration tests with `WebTestClient`, PostgreSQL/R2DBC, and Testcontainers, then query **actual persisted state** by business key.
6. Analyze retries, double subscriptions, cancellation, timeouts, backpressure, and reactive transactions in scenarios with non-idempotent side effects.
7. Organize fixtures, deadlines, idempotency, and cleanup so reactive integration tests do not flake in CI.

## 1. The Central Question: "Method Called" or "Side Effect Executed"?

Suppose a Spring WebFlux application receives an order-creation request:

```text
POST /orders
  -> OrderHandler/OrderController
  -> OrderService
  -> R2DBC OrderRepository
  -> PostgreSQL
  -> Outbox (for relay to Kafka)
```

The repository exposes:

```java
Mono<Order> save(Order order);
```

When the service runs:

```java
Mono<Order> pending = orderRepository.save(order);
```

the variable `pending` is only an object describing the processing flow. With a typical **cold/lazy** reactive repository, you **cannot conclude** that an `INSERT` was sent to PostgreSQL. For data to be written, a subscriber must consume the publisher; only then do I/O, transactions, commits, and observable state changes proceed.

However, saying "every reactive side effect waits for subscription" is also **false**. Java evaluates expressions eagerly at method-call time; a function can perform I/O or increment a counter **while constructing the publisher** if the author placed that action outside a lazy source.

Therefore, answer **two separate questions**:

- **When is the publisher constructed?** Assembly can contain eager Java code.
- **When does a specific side effect execute, and how far did it succeed?** It could happen at assembly, on subscribe, on signal delivery, on database commit, or later in an async consumer.

Do not collapse these five milestones into a single phrase like "reactive ran".

## 2. From Assembly to Commit: Five Milestones

### 2.1. A Typical Timeline

```mermaid
sequenceDiagram
    participant T as JUnit / WebTestClient
    participant P as Constructed Mono
    participant S as Subscriber
    participant DB as PostgreSQL / R2DBC
    participant C as HTTP Client
    T->>P: Call service.createOrder(request)
    Note over P: Assembly: build pipeline
    T->>S: subscribe() or StepVerifier.verify()
    S->>P: Request signals and data
    P->>DB: Execute SQL per publisher
    DB-->>P: INSERT/UPDATE result
    P->>DB: COMMIT transaction (if any)
    DB-->>P: Commit succeeded
    P-->>S: onNext(OrderResponse), onComplete
    S-->>C: HTTP response per contract
```

The diagram shows an **intentional design** where database operations and commit are **composed into the publisher itself**. An implementation using hidden `subscribe()`, queues, or hot publishers can follow a different order. In particular, an HTTP `202 Accepted` can be returned **before** an async worker commits or a Kafka consumer updates a read model.

### 2.2. Signals vs. Evidence Comparison Table

| Milestone | What is certain | What is **not** yet proven |
| --- | --- | --- |
| **Assembly** | Code created/obtained a publisher | That subscription, SQL queries, or HTTP requests ran |
| **`onSubscribe`** | A subscriber attached and received a `Subscription` | That side effects finished or transactions committed |
| **`onNext`** | A value was emitted | That all related side effects committed, unless pipeline guarantees it |
| **`onComplete`** | Publisher finished normally | That `subscribe()`-detached side effects finished or Kafka consumers received events |
| **`onError`** | Stream terminated with an error | That zero side effects occurred before the error |
| **`cancel`** | Downstream requested cancellation and upstream may stop | That remote transactions/processes definitely rolled back |
| **Confirmed DB COMMIT** | Database transaction committed | That external payment or Kafka downstream shares the same atomicity |
| **Converged read model** | Projection holds expected state at observation time | That all future retries, duplicates, or races are eliminated |

A `"subscribed"` log marks the start of the consumption lifecycle; it does **not** replace database assertions.

## 3. Cold, Hot, and Eagerly Evaluated Publishers

### 3.1. Cold Publishers — Each Subscription Can Re-trigger the Source

A typical cold source creates an execution sequence **per subscriber**:

```java
AtomicInteger executions = new AtomicInteger();

Mono<String> createOncePerSubscription = Mono.defer(() -> {
    executions.incrementAndGet();
    return Mono.just("CREATED");
});

assertThat(executions.get()).isZero(); // Assembly only.

StepVerifier.create(createOncePerSubscription)
        .expectNext("CREATED")
        .verifyComplete();

assertThat(executions.get()).isEqualTo(1);

StepVerifier.create(createOncePerSubscription)
        .expectNext("CREATED")
        .verifyComplete();

assertThat(executions.get()).isEqualTo(2); // Second subscription.
```

The snippet above is **illustrative JUnit method code** with Reactor Test, AssertJ, `AtomicInteger`, and `Mono` imported. `StepVerifier.verifyComplete()` performs the subscription. Merely declaring the publisher variable does not increment the counter.

If the inner source performs an `INSERT`, `HTTP POST`, or Kafka event send, subscribing twice can execute the side effect twice. Design **idempotency** rather than implicitly trusting a publisher to "run once".

### 3.2. Side Effects at Assembly: Java Still Evaluates Eagerly

Counterexample:

```java
String result = remoteClient.chargeSynchronously(request); // ALREADY called!
Mono<String> publisher = Mono.just(result);                // Merely wraps value.
```

Even if nobody subscribes to `publisher`, `chargeSynchronously` has already executed. This compact version behaves identically:

```java
Mono<String> publisher =
        Mono.just(remoteClient.chargeSynchronously(request));
```

To defer a synchronous call until subscription:

```java
Mono<String> publisher =
        Mono.fromSupplier(() -> remoteClient.chargeSynchronously(request));
```

**Warning:** `fromSupplier` makes the operation **lazy**, not **non-blocking**. If the method makes a synchronous HTTP/JDBC call, it still blocks whichever thread runs the subscription. In WebFlux, never block the Netty event loop; prefer real `WebClient`/R2DBC. If integrating a blocking API is unavoidable, offload it to a suitable scheduler (such as `Schedulers.boundedElastic()`) and manage concurrency and timeouts.

### 3.3. `Mono.defer` for Publishers Built Only When Needed

When a method already returns a `Mono`, `Mono.defer` can defer invoking the publisher-building method itself:

```java
Mono<Receipt> operation = Mono.defer(() ->
        paymentClient.authorize(request)); // authorize returns Mono<Receipt>.
```

This helps if `authorize(...)` performs extra work when creating the publisher, or if conditions/values must be re-evaluated for each subscription.

However, a standard cold reactive method without assembly-time side effects is already lazy and **does not need extra `defer` wrapping**. Do not wrap everything in `Mono.defer` as cargo cult; pinpoint **which code must execute at subscribe time**.

### 3.4. Hot Publishers and Subscriber-Independent Sources

Not every `Flux` is cold. Hot sources such as shared event streams, `Sinks.Many`, or already-connected/shared pipelines can emit signals **independently of a new subscriber**. Late subscribers can miss events or receive replayed data depending on replay configuration.

`share()`, `publish().refCount(...)`, and `cache()` have distinct sharing and caching semantics. Never assume "a second subscribe definitely re-runs I/O" if the publisher is cached, shared, or hot.

**Testing rule:** determine whether the source is cold or hot, who owns its lifecycle, and whether a new subscriber re-triggers side effects or receives cached values.

## 4. Understanding Reactor Hooks by Real Signals

Hooks help observe a pipeline, yet must not be used to infer atomicity:

| Hook | Timing | Proof of DB commit? |
| --- | --- | --- |
| `doOnSubscribe` | Subscriber registers | **No** |
| `doOnRequest` | Downstream requests item count | **No** |
| `doOnNext` | An `onNext` passes through the hook | **No**, unless an extra contract guarantees it |
| `Mono`'s `doOnSuccess` | `Mono` succeeds with a value or empty (value can be `null`) | **No** by default |
| `doOnError` | An error passes through the hook | **No**; prior writes may already exist |
| `doOnCancel` | Cancellation signal received | **No**; remote I/O may not cancel in time |
| `doFinally` | Chain ends via complete/error/cancel | Reflects terminal signal type, not all dependency states |

Example to observe execution order:

```java
Mono<String> operation = Mono.defer(() -> {
    log.info("A: source factory invoked");
    return Mono.just("ok");
})
.doOnSubscribe(s -> log.info("B: subscribed"))
.doOnNext(value -> log.info("C: emitted {}", value))
.doOnSuccess(value -> log.info("D: Mono success"))
.doFinally(signal -> log.info("E: finished with {}", signal));
```

Building `operation` runs none of the hooks. Upon subscription, callbacks fire along the signal path. **The exact log order between hooks depends on operator placement**, since each hook sits at a specific point in the chain rather than acting as a global clock.

### 4.1. Business Side Effects Must Be Composed

Serious mistake:

```java
return orderRepository.save(order)
        .doOnNext(saved -> {
            kafkaPublisher.publish(saved).subscribe(); // Fire-and-forget!
        })
        .map(this::toResponse);
```

When `publish(...)` returns `Mono<Void>` and calls `.subscribe()` itself:

- Publication runs on a **separate subscription** and may still be unfinished when the API returns success.
- Publishing errors may never reach the request's downstream.
- There is no atomicity between the database transaction and Kafka.
- A `StepVerifier` test on the outer `Mono` can pass even when Kafka fails.

If business logic requires awaiting publish completion (though still not guaranteeing cross-system atomicity), compose it:

```java
return orderRepository.save(order)
        .flatMap(saved ->
                kafkaPublisher.publish(saved)
                        .thenReturn(saved))
        .map(this::toResponse);
```

When **atomicity between order state and intent to publish an event** is required, a transactional outbox is usually more appropriate: save `orders` and `outbox_events` in the same DB transaction, and let a separate relay publish to Kafka with downstream idempotency/deduplication.

### 4.2. `then` Drops the Value, Not Upstream Side Effects

Example:

```java
Mono<Order> result = repository.save(order)
        .then(Mono.defer(() -> repository.findById(order.id())));
```

`then(...)` **waits for upstream to complete** before subscribing to the next publisher, while **ignoring the value** emitted upstream. It does not skip upstream execution. If `save` errors, the pipeline does not proceed to `findById` normally either.

In production code, choose `flatMap`, `then`, `thenReturn`, and `zip` according to ordering and dependency semantics. For example, `zip` fits only when combining sources whose empty/completion semantics are well understood; do not use it to drive mandatory side effects if one source might complete empty and cancel the others.

## 5. Subscription Is Not Equivalent to a Successful HTTP Request

Spring WebFlux allows controllers/handlers to return `Mono<ResponseEntity<...>>`. The framework drives subscription according to the request/response lifecycle. Controllers should not call `subscribe()` themselves:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    Mono<ResponseEntity<OrderResponse>> create(
            @RequestBody Mono<CreateOrderRequest> requestBody) {
        return requestBody
                .flatMap(orderService::create)
                .map(result -> ResponseEntity
                        .created(URI.create("/orders/" + result.orderId()))
                        .body(result));
    }
}
```

**Assumptions:** `CreateOrderRequest`/`OrderResponse` are application DTOs/records; `orderService.create(...)` returns a publisher containing the result after all required synchronous steps complete. These components must be implemented in the project; the code illustrates the WebFlux controller layer.

### 5.1. Antipattern: Calling `subscribe()` and Returning 201

```java
@PostMapping("/unsafe")
Mono<ResponseEntity<Void>> createWrong(
        @RequestBody CreateOrderRequest request) {
    orderService.create(request).subscribe(); // Loses error/lifecycle control!
    return Mono.just(ResponseEntity.status(201).build());
}
```

Before the database finishes writing, the controller can emit 201. If the request cancels, the detached task can keep running. If the DB fails, the outer API may fail to reflect that error.

The right form **returns the composed publisher**, letting WebFlux manage subscription and error propagation:

```java
@PostMapping("/safe")
Mono<ResponseEntity<OrderResponse>> createSafely(
        @RequestBody CreateOrderRequest request) {
    return orderService.create(request)
            .map(saved -> ResponseEntity
                    .status(201)
                    .body(saved));
}
```

When a workflow is genuinely asynchronous and the API intentionally only accepts work, it may return `202 Accepted` with a tracking ID **after the intent has been durably persisted per contract** (e.g., queue/outbox). Never use an in-memory fire-and-forget subscription and treat it as durable.

### 5.2. What Does `WebTestClient.exchange()` Do?

In a test:

```java
webTestClient.post()
        .uri("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(request)
        .exchange()
        .expectStatus().isCreated();
```

`exchange()` genuinely initiates the HTTP interaction with the client/test server (or mock request pipeline if `WebTestClient` is bound in-process). It does not merely construct an unsubscribed `Mono`. Yet receiving 201 **does not automatically verify** every downstream step finished. Know whether the response is produced **after** mandatory transactions/side effects or before fire-and-forget tasks.

**Distinguishing binding modes:**

| `WebTestClient` binding | Real HTTP socket? | What it can prove |
| --- | --- | --- |
| `bindToController(...)` / WebFlux `bindToApplicationContext(...)` | No | Routing, codecs, in-JVM handlers/filters, and wired real beans |
| `bindToServer().baseUrl(...)` or auto-configured with `RANDOM_PORT` | Yes | HTTP client ↔ live server and real beans/dependencies per setup |

Seeing the identifier `WebTestClient` alone does not tell you an HTTP socket was used.

## 6. When Do Reactive I/O and Transactions Actually Happen?

### 6.1. R2DBC Differs from Synchronous JDBC

- `JdbcTemplate` and traditional JPA are blocking APIs; a direct call typically runs I/O during that call.
- Spring R2DBC `DatabaseClient` and reactive repositories return `Mono`/`Flux` describing the SQL statement. The SQL executes when the subscription reaches the driver operation.
- A subscribed publisher does not mean the transaction committed; distinguish **SQL sent**, **driver acknowledged operation**, **transaction committed**, and **downstream received completion signal**.

In Spring WebFlux, using R2DBC on reactive database paths avoids blocking the event loop. If a service uses blocking JDBC, manage schedulers carefully or revisit the architecture; slapping a `Mono` return type onto a JDBC method does not make it non-blocking.

### 6.2. Reactive Transactions Use Reactor Context

Spring supports reactive transactions when a compatible `ReactiveTransactionManager` and resource exist, such as `R2dbcTransactionManager`. Transactions propagate via **Reactor Context**, not the `ThreadLocal` model of imperative JDBC transactions.

Conceptual example creating an order and outbox row in the same transaction:

```java
Mono<OrderResponse> create(CreateOrderRequest request) {
    return Mono.defer(() -> {
        Order newOrder = Order.from(request);

        return orderRepository.save(newOrder)
                .flatMap(saved ->
                        outboxRepository.save(
                                OutboxEvent.orderCreated(saved))
                            .thenReturn(saved));
    })
    .as(transactionalOperator::transactional)
    .map(saved -> new OrderResponse(
            saved.id(), saved.requestId(), "CREATED"));
}
```

**Pattern assumptions:** `orderRepository` and `outboxRepository` genuinely use **the same R2DBC connection/transaction manager**; `transactionalOperator` is a valid `TransactionalOperator` bean; schema and DTOs exist. This method illustrates structure only and omits full class/import/application details.

**What must hold true:**

1. `Mono.defer` prevents building the order eagerly when per-subscription construction is required.
2. `flatMap` and `thenReturn` keep the outbox save inside the same pipeline without opening a second subscription.
3. `TransactionalOperator` wraps **the section containing both operations** so they share one reactive transaction.
4. If either operation fails and the manager rolls back, tests must not observe partial data.
5. Transaction commit must finish before the transactional chain signals completion as designed; do not infer atomicity across Kafka or external payment providers outside the DB.

A committed outbox row **does not** mean Kafka has received it: the relay and consumer are the next asynchronous boundary.

### 6.3. `@Transactional` Is Not Magic for External Side Effects

`@Transactional` on a reactive method applies when Spring AOP intercepts the method and reactive transaction configuration is correct, yet:

- Side effects executed **outside the publisher** or in a detached subscription are not automatically enrolled in the transaction.
- External HTTP providers and Kafka do not share JDBC/R2DBC transactions without an explicitly designed coordination mechanism.
- Canceled subscriptions, retries, timeouts, and request lifecycles must be tested against driver and transaction manager semantics; never assume every cancellation rolls back a sent payment.

In integration tests sending HTTP over `RANDOM_PORT`, `@Transactional` on the **JUnit test method** does not roll back data committed by the server. Perform explicit cleanup or provision an isolated test database/schema.

## 7. Unit Testing *Timing*: `StepVerifier` Asserts More Than Values

### 7.1. Verifying No Execution at Assembly Time

```java
@Test
void deferredSideEffectStartsOnSubscription() {
    AtomicInteger calls = new AtomicInteger();

    Mono<String> work = Mono.defer(() -> {
        calls.incrementAndGet();
        return Mono.just("ok");
    });

    assertThat(calls.get()).isZero();

    StepVerifier.create(work)
            .expectNext("ok")
            .verifyComplete();

    assertThat(calls.get()).isEqualTo(1);
}
```

This distinguishes **publisher creation time** from **when `StepVerifier` subscribes**. However, this is only an **in-memory** side effect; it does not replace DB/HTTP/Kafka integration tests.

### 7.2. Testing Completion and Errors

```java
@Test
void failingPublisherTerminatesWithError() {
    Mono<String> work = Mono.error(
            new IllegalStateException("database unavailable"));

    StepVerifier.create(work)
            .expectErrorMatches(error ->
                    error instanceof IllegalStateException
                    && error.getMessage().contains("database unavailable"))
            .verify();
}
```

`expectErrorMatches` checks the error type and exception properties. In production-like integration tests, avoid pinning verbatim driver error messages unless part of the API contract; assert stable HTTP statuses or domain errors instead.

### 7.3. Testing Cancellation Without Inferring "Zero Side Effects"

```java
@Test
void cancellationSignalsDoFinally() {
    AtomicReference<SignalType> termination = new AtomicReference<>();

    Flux<Long> source = Flux.<Long>never()
            .doFinally(termination::set);

    StepVerifier.create(source)
            .expectSubscription()
            .thenCancel()
            .verify();

    assertThat(termination.get()).isEqualTo(SignalType.CANCEL);
}
```

This proves **the cancellation signal reached this stream** and the hook observed `CANCEL`. It does not prove a committed SQL statement or an outbound HTTP request to a provider was reverted. Under real asynchronous I/O, cancellation can race with commit/call completion.

### 7.4. Testing with Virtual Time When Appropriate

`StepVerifier.withVirtualTime(...)` tests scheduler/time-based operators (`delay`, `interval`, `timeout`) without sleeping in real wall-clock time:

```java
StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofMinutes(5)))
    .expectSubscription()
    .thenAwait(Duration.ofMinutes(5))
    .expectNext(0L)
    .verifyComplete();
```

Virtual time works with compatible schedulers/operators **when the publisher is constructed inside the supplier**. It **does not** make real PostgreSQL, Kafka, networks, or payment providers run on virtual time. Integration tests with real I/O still require real deadlines and live resources.

## 8. Integration Test Example: WebFlux + PostgreSQL R2DBC Testcontainers

### 8.1. Illustrative Contract and Environment

Suppose a Spring Boot WebFlux application provides:

- `POST /orders` accepting `requestId` (string UUID), `sku`, and `quantity`.
- Controller returning `Mono<ResponseEntity<OrderResponse>>`, **without** calling `subscribe()` itself.
- Service using R2DBC to insert into `orders(request_id UUID, sku VARCHAR, quantity INTEGER, status VARCHAR)`.
- For valid inputs, the transactional write completes before returning `201` with `requestId` and `status=CREATED`.
- Database backed by a fresh PostgreSQL Testcontainer; schema is migrated/initialized via an application-managed mechanism **before tests run**.
- No outbox relay/Kafka runs within this example's scope. If present, control background workers and clean up additional tables.

**Sample dependencies:** Spring Boot WebFlux support, Spring Data R2DBC, PostgreSQL R2DBC driver, Spring Boot Testcontainers integration, JUnit Jupiter, Reactor Test. A JDBC/Flyway or Liquibase setup may need separate configuration for schema migrations depending on the project. Never rely on `spring.jpa.hibernate.ddl-auto` as schema initialization for R2DBC.

### 8.2. Checking HTTP Response Then Reading the Real DB

```java
import java.time.Duration;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ReactiveOrderHttpIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired WebTestClient web;
    @Autowired DatabaseClient database;

    @Test
    void httpSuccessMatchesACommittedDatabaseRow() {
        UUID requestId = UUID.randomUUID();
        String sku = "SKU-" + UUID.randomUUID();

        try {
            web.post()
                .uri("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(Map.of(
                        "requestId", requestId.toString(),
                        "sku", sku,
                        "quantity", 2))
                .exchange()
                .expectStatus().isCreated()
                .expectHeader().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON)
                .expectBody()
                .jsonPath("$.requestId")
                    .isEqualTo(requestId.toString())
                .jsonPath("$.status")
                    .isEqualTo("CREATED");

            // This is a SEPARATE subscription: inspect actual DB state.
            StepVerifier.create(database.sql("""
                    SELECT COUNT(*) AS total
                    FROM orders
                    WHERE request_id = :requestId
                      AND sku = :sku
                      AND quantity = 2
                      AND status = 'CREATED'
                    """)
                    .bind("requestId", requestId)
                    .bind("sku", sku)
                    .map((row, metadata) ->
                            row.get("total", Long.class))
                    .one())
                .expectNext(1L)
                .verifyComplete();
        } finally {
            // Block ONLY on the JUnit control thread, NEVER on the event loop.
            database.sql("""
                    DELETE FROM orders WHERE request_id = :requestId
                    """)
                .bind("requestId", requestId)
                .fetch().rowsUpdated()
                .block(Duration.ofSeconds(5));
        }
    }
}
```

**Limitations of this sample:**

- This is **sample code for a hypothetical contract/schema**, not a drop-in class runnable in any repository. Ensure DTOs, handlers, migrations, transactions, permissions, and drivers match.
- `@ServiceConnection` depends on supported Spring Boot, container, and driver versions (e.g., Spring Boot 3.1+ with `R2dbcConnectionDetails` support). If R2DBC details are not auto-supplied, register `spring.r2dbc.*` via `@DynamicPropertySource` and verify runtime URL/port. Avoid mixing two ambiguous overlapping configuration sources.
- When running Flyway against the same PostgreSQL instance, Flyway typically uses a separate JDBC datasource/driver; ensure JDBC migrations and R2DBC repositories target the **same database and schema**.
- `@AutoConfigureWebTestClient` with `RANDOM_PORT` must be configured so the client talks to the **live HTTP server**, not a mock controller.
- `StepVerifier` here does not create the order; it subscribes to **a brand-new query** to verify persisted data. Thus HTTP assertions and DB assertions represent **two independent pieces of evidence**.
- Cleanup using `block(Duration)` is **only for test-driver code**, never inside controllers or services on the Reactor event loop. If outbox/FK tables exist, clean up related tables according to ownership.
- If the API returns `202` or inserts asynchronously after responding, an immediate `expectNext(1L)` is invalid; use bounded polling/await and specify the expected final state.

### 8.3. Why `StepVerifier.create(service.create(req))` Alone Is Not Enough

A test calling the service directly and calling `verifyComplete` proves the service publisher runs and returns the expected value. It **does not** verify HTTP binding, codecs, filters/security, response status/headers, or server sockets. Conversely, an HTTP response test can pass while detached background side effects keep running. Test at the exact boundary needed:

| Target | Entry point | Minimum evidence |
| --- | --- | --- |
| Reactor operator / source chain | `StepVerifier` on `Mono`/`Flux` | Correct `onNext`/`onError`/`onComplete`/`cancel` |
| Service ↔ R2DBC transaction | `StepVerifier` on service + real PostgreSQL | Publisher completes and DB state/constraints hold |
| WebFlux HTTP contract | `WebTestClient` on mock context or server | Status, headers, body, codecs/security |
| HTTP → DB after commit | Live `WebTestClient` + real R2DBC DB | Valid response and committed row |
| HTTP → outbox → Kafka → consumer | HTTP + real DB/broker/consumer | Outbox, publication, and converged downstream state |

## 9. Retries and Resubscription: "Trying Again" Can Repeat Side Effects

### 9.1. `retry` Usually Resubscribes to the Source

```java
Mono<Order> create = orderService.create(request)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100)));
```

If the source is cold, an error can cause `retryWhen` to **resubscribe**, re-executing the source. If the first attempt executed a side effect before failing to receive an acknowledgment, retrying risks:

- Creating a duplicate order if no unique/idempotency constraint exists.
- Charging a payment a second time.
- Publishing duplicate Kafka events.
- Partially re-running SQL inserts/outbox writes.

**Do not confuse "resubscribe" with "all prior operations definitely rolled back".** An error can occur after an operation outside the DB already succeeded.

### 9.2. Preventing Duplicates via Business Contracts

For an Order API:

- Clients send a unique `Idempotency-Key` or `requestId` per business intent.
- The database enforces a matching unique constraint.
- The service distinguishes replaying the same payload from reusing a key with a different payload.
- Kafka consumers use the event ID for idempotent processing when the broker redelivers.
- Payment requests pass the provider's idempotency key when supported.

A useful integration test covers:

```text
POST with requestId attempt 1 -> HTTP succeeds or times out on client
POST with requestId attempt 2 -> result matches replay contract
DB order rows for requestId   -> exactly 1
Outbox rows for business event -> zero duplicate effects
```

Do not trust `Mono.cache()` to solve idempotency across requests, pods, or processes: caching a single publisher object **does not** maintain uniqueness across restarts, multiple instances, or new requests.

## 10. Cancellation, Timeouts, and Irreversible Side Effects

### 10.1. Why Client Disconnect Does Not Mean Rollback

In WebFlux, a client can abort a request or a timeout operator can emit cancellation. Upstream **may** receive the cancel signal and stop processing, yet:

- A committed SQL transaction cannot be "uncommitted" just because the client disconnected.
- An HTTP call to a payment provider may already have been processed before the socket closed.
- A Kafka event may already have been acknowledged by the broker.
- Side effects inside detached worker/background subscriptions do not necessarily stop with the request.

Hence, a test asserting only `doFinally(CANCEL)` is **insufficient** to prove no data was written.

### 10.2. Controlled Cancellation Testing

For a test flow with a controlled fake dependency, you can trigger cancellation and observe hooks as in Section 7.3. To test real HTTP cancellation, build a dedicated design:

1. A dependency whose delay can be controlled deterministically.
2. Test sends the request, then cancels the client connection/subscription at an observable moment.
3. Log events, timestamps, and correlation IDs at boundaries.
4. Await running tasks reaching a final state within a deadline.
5. Query the DB, provider stub, and broker to verify outcomes match the **agreed business policy**, e.g., "may complete despite disconnect" or "must roll back before commit".

Do not use a fixed `Thread.sleep` and guess cancellation happened before commit; that is a classic source of CI flakiness.

### 10.3. `timeout` Does Not Replace Test Deadlines

`publisher.timeout(Duration.ofSeconds(2))` can emit a timeout error and cancel upstream per Reactor semantics, yet cannot guarantee canceling remote committed I/O. Define client timeouts and test deadlines, and specify behavior when outcomes are uncertain (`UNKNOWN`, reconciliation, idempotent retries).

## 11. Side Effects at Different Points in an Asynchronous Journey

```mermaid
flowchart LR
    A["WebTestClient / client"] --> B["WebFlux handler"]
    B --> C["Reactive OrderService"]
    C --> D[("R2DBC PostgreSQL")]
    C --> O["Write outbox in DB"]
    O --> D
    D --> E["Relay polling/CDC"]
    E --> F["Kafka broker"]
    F --> G["Consumer"]
    G --> H[("Read model")]
    B --> I["HTTP 201 / 202"]
    D --> J["DB commit assertion"]
    H --> K["Eventually-consistent assertion"]
```

In a system using a transactional outbox:

| Boundary | When the side effect is actually confirmed | How to test |
| --- | --- | --- |
| Reactive service publisher | After subscription and source operators run | `StepVerifier` for values/signals/errors |
| Writing `orders` + `outbox_events` | When the R2DBC transaction commits | Query real database after completion |
| HTTP response | When client receives status/headers/body | `WebTestClient.exchange()` and assertions |
| Kafka publication | When broker acknowledges publish per API/acks | Producer/relay integration test |
| Consumer projection | When read model reflects processed changes | Poll downstream with deadline |

**Causal links requiring verification:** "DB has outbox row" does not mean "Kafka received it"; "Kafka received it" does not mean "consumer updated the projection". All three are distinct observation points in integration testing.

### 11.1. Proper Asynchronous Polling

```java
// Illustrative on the test driver thread; query should tolerate missing rows.
await().atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            Long rows = database.sql("""
                    SELECT COUNT(*) AS total
                    FROM order_read_model
                    WHERE request_id = :requestId
                      AND status = 'CREATED'
                    """)
                .bind("requestId", requestId)
                .map((row, metadata) ->
                        row.get("total", Long.class))
                .one()
                .block(Duration.ofSeconds(2));

            assertThat(rows).isEqualTo(1L);
        });
```

**Assumptions:** Awaitility is imported, `DatabaseClient` and the read-model table exist, and the code runs on the test thread rather than the WebFlux event loop. Do not copy this blocking pattern into production handlers. If queries might fail due to schema or connection errors, classify those failures instead of endlessly raising deadlines.

Purely reactive polling approaches can also be used where appropriate; what matters is a **bounded deadline + condition over real state**, not merely "waited a few seconds".

## 12. Common Traps

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Calling `service.create(req)` without subscribing | Cold publisher never executes the flow | Use `StepVerifier`, an HTTP request, or a real subscriber |
| Assuming all code inside a `Mono`-returning method is lazy | Java can run side effects at assembly time | Use `defer`/`fromSupplier` where needed; isolate eager code |
| `Mono.just(blockingCall())` | Blocking call runs immediately, even without subscription | Use reactive client or `defer` + appropriate scheduler |
| `doOnSubscribe` = DB write succeeded | Only reflects subscription start | Query DB after commit |
| `doOnNext` calls Kafka then `.subscribe()` | Fire-and-forget; errors are excluded from result | Compose with `flatMap`/`then` or transactional outbox |
| `StepVerifier.create(publisher)` without `verify` | Never executes verification or subscription | Call a terminal verification method |
| Subscribing twice to the same cold publisher | Can execute side effects twice | Idempotency/constraints; design tests explicitly per subscription |
| Reckless `retryWhen` on writes | Resubscription can create duplicates | Idempotency keys, error classification, retry policy |
| Using `Mono.cache()` instead of DB uniqueness | Cache does not span processes or restarts | Unique constraints and replay contracts |
| Calling `block()` on the WebFlux event loop | Blocks threads, hurts throughput, or throws | Compose reactively; block only on test thread when needed |
| `@Transactional` on JUnit to roll back HTTP requests | Server transactions are independent of test thread | Explicit cleanup or isolated DB |
| Treating HTTP 202 as worker committed | Accepted may mean merely queued | Tracking + polling final state |
| Treating `doFinally(CANCEL)` as provider rollback | Cancellation can arrive after side effects | Observe actual provider/DB state |
| `Thread.sleep` to await projections | Flaky in CI | Bounded await/polling |
| Sharing keys/topics across tests | Data or events collide | UUIDs/namespaces and scoped cleanup |

## 13. Organizing JUnit, Spring TestContext, and CI

### 13.1. Illustrative Dependencies with Gradle

Gradle Kotlin DSL example for a reactive app using R2DBC and PostgreSQL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-data-r2dbc")
    runtimeOnly("org.postgresql:r2dbc-postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Versions must be aligned via the Spring Boot BOM or project compatibility configuration. Migration config and JDBC drivers for Flyway/Liquibase are separate responsibilities; adding the R2DBC driver alone does not guarantee the `orders` table exists.

### 13.2. Isolating Resources

- **Database:** Testcontainers provides real PostgreSQL. Containers may be shared across test classes, while fixtures must never be shared haphazardly; generate unique `requestId`/SKU values.
- **Spring context:** Cached by configuration. If a `static @Container` has class scope and stops when the class finishes, `@DirtiesContext(AFTER_CLASS)` can prevent reusing a context pointing to a stopped DB at the cost of startup time.
- **Messaging:** Namespace topics, consumer groups, and event IDs appropriately; other subscribers can observe messages out of phase.
- **Cleanup:** After live HTTP server tests, do not expect JUnit transactions to roll back server-committed rows. Clean up by business key or isolated schema, including outbox rows if present.
- **Readiness:** Wait for DB migrations, broker topics/consumers, and the HTTP server before acting. Wait for data convergence by condition, never blindly.
- **Secrets:** Never print connection passwords, access tokens, or personal data when tests fail.

### 13.3. Reading Test Reports Accurately

When `StepVerifier` passes, you can conclude the publisher emitted the expected signals **for the subscription the test created**. When a live `WebTestClient` test passes, you have evidence of HTTP request/response behavior. Only when DB queries and broker/consumer assertions pass do you have evidence for those side effects.

Never merge these levels into "The reactive test passed, so all side effects finished."

## 14. Exercise: Spot the Fire-and-Forget Bug in an Enrollment API

**Context:** `POST /enrollments` is built with WebFlux and R2DBC. When a student enrolls in a course, the app must save the enrollment and an `EnrollmentCreated` outbox row in the same transaction, then return `201 Created`. A relay sends the event to Kafka, and a consumer updates the read model asynchronously.

Initial code:

```java
Mono<EnrollmentResponse> enroll(EnrollmentRequest request) {
    Mono<Enrollment> stored = enrollmentRepository.save(
            Enrollment.from(request));

    stored.subscribe(); // Starts a detached side effect!

    return Mono.just(new EnrollmentResponse(
            request.requestId(), "ENROLLED"));
}
```

### Tasks

1. Identify when the repository call, subscription, and response emission can occur.
2. Explain why this method can return success even if SQL has not committed or failed.
3. Rewrite the logic to save enrollment and outbox inside **one reactive transaction**.
4. Build a `StepVerifier` test proving assembly alone does not persist data with a cold publisher.
5. Build a `WebTestClient` integration test returning 201 and querying PostgreSQL after commit.
6. Build a retry/replay scenario with the same request ID verifying zero duplicate enrollments or outbox rows.
7. Explain why a successful DB commit still **does not** prove the Kafka consumer updated the read model.

### Sample Solution

```java
Mono<EnrollmentResponse> enroll(EnrollmentRequest request) {
    return Mono.defer(() ->
            enrollmentRepository.save(Enrollment.from(request))
                    .flatMap(saved ->
                            outboxRepository.save(
                                    OutboxEvent.enrollmentCreated(saved))
                                .thenReturn(saved))
        )
        .as(transactionalOperator::transactional)
        .map(saved -> new EnrollmentResponse(
                saved.requestId(), "ENROLLED"));
}
```

This assumes both repositories share the same R2DBC transaction manager. For idempotency, enforce appropriate constraints (e.g., unique `request_id`) and logic returning the prior result on replay per contract, rather than wrapping the source in `cache()`.

### Evidence Matrix

| Scenario | Action | What must be asserted |
| --- | --- | --- |
| Assembly only | Call `enroll(req)` and hold the `Mono` without subscribing | No new enrollment/outbox row (via independent DB query) |
| Single subscription | `StepVerifier.verifyComplete()` or live HTTP request | Enrollment + outbox committed properly |
| Replay same key | Resend request per contract | No duplicate side effects |
| Outbox insert fails | Trigger constraint/error during outbox write | No enrollment remains after rollback when transaction is valid |
| Client cancel/timeout | Cancel subscription before/near I/O | Observe final DB state per policy; do not infer from cancel signal |
| Relay sends to Kafka | Run real relay + broker | Event with right key/payload reaches broker |
| Consumer processes | Receive event in real consumer | Read model converges and tolerates duplicates per policy |

### Self-Assessment Questions

1. **Does `Mono<Order> pending = repository.save(order)` guarantee an `INSERT` ran?** No; with standard cold/lazy reactive repositories, no subscription has executed yet.
2. **Do all side effects wait for subscription?** No; Java code placed outside lazy suppliers runs at assembly, and hot sources can run independently of subscribers.
3. **Does `doOnSubscribe` prove commit?** No; it only observes subscription start.
4. **Does `StepVerifier.verifyComplete()` always prove a Kafka consumer finished?** No, unless those steps were actually composed into the publisher and asserted explicitly.
5. **Why can `retryWhen` create duplicates?** Because it can resubscribe to a cold source, re-running side effects.
6. **Why avoid calling `subscribe()` inside a controller?** Because work becomes detached from error propagation and request lifecycle; responses can be sent before side effects finish.
7. **Should `block()` be used in a WebFlux handler?** No, because it can block event-loop threads; bounded blocking on a JUnit test thread can be acceptable where appropriate.
8. **For HTTP 202, when must you wait for DB/projections?** Whenever the test claims to verify the workflow's final state; 202 alone only states the request was accepted.

## 15. Checklist for Verifying Side-Effect Timing

- [ ] I distinguish which code runs at **assembly** vs. only on **subscription**.
- [ ] I know whether the publisher is cold, hot, shared, or cached, and never assume a second subscribe behaves identically to the first.
- [ ] Mandatory operations are composed via `flatMap`/`then`, with no fire-and-forget `subscribe()`.
- [ ] `StepVerifier` calls a terminal `verify` method; assertions cover `onNext`/`onError`/`onComplete`/`cancel` as targeted.
- [ ] I do not treat `doOnSubscribe`/`doOnNext` as proof of database commit.
- [ ] With R2DBC, reactive transactions span all required operations using the same transaction manager/resource.
- [ ] No blocking JDBC/HTTP runs directly on the Reactor event loop.
- [ ] Retries/replays have idempotency keys and matching unique constraints/deduplication.
- [ ] Timeouts and cancellations are verified via final dependency state rather than cancel hooks alone.
- [ ] `WebTestClient` is bound appropriately to a mock context or live server for the boundary under test.
- [ ] `201`/`202` responses are interpreted accurately regarding whether work completed or was merely accepted.
- [ ] HTTP → DB tests include post-commit SQL/R2DBC assertions rather than checking only the JSON response.
- [ ] Outbox → Kafka → consumer tests include separate assertions for publication and projection.
- [ ] Databases/schemas are migrated and fixtures use per-test business IDs.
- [ ] Cleanup does not rely on JUnit HTTP test rollback and never deletes shared resources.
- [ ] CI uses bounded readiness/await conditions rather than fixed sleeps or infinite waits.
- [ ] Tokens and credentials are never leaked in logs or responses on test failure.

## Key Takeaways

In WebFlux, **creating a publisher does not mean running the task**, **subscribing does not mean side effects have finished**, and **publisher completion does not guarantee fire-and-forget work also completed**. At the same time, not everything is lazy: Java code can trigger side effects at assembly, and hot publishers have independent lifecycles. Good tests specify which subscription triggered the work, which transaction committed, and which boundary was observed. Combining `StepVerifier`, `WebTestClient`, Spring TestContext, R2DBC/PostgreSQL Testcontainers, idempotency, and bounded polling proves both **timing and outcomes** of side effects reliably in CI.

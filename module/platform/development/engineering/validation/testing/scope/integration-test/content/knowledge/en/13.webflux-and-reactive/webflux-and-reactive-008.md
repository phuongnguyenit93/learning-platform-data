# Identifying Problematic Blocking Operations in Reactive Pipelines

> **Chapter:** WebFlux and Reactive  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Context:** Designing integration tests to verify real interactions across API, service, database, messaging, and external dependencies. Practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable CI test suites.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **non-blocking I/O** model and the role of **event-loop threads** in Spring WebFlux/Reactor Netty; distinguish *blocking* from asynchronous operations or long CPU computations.
2. Identify code prone to stalls: **block()**, **Thread.sleep()**, **Future.get()**, JDBC/JPA, synchronous HTTP clients, file I/O, lock waits, and CPU-heavy work running on the event loop.
3. Analyze common mistakes involving **Mono.just(...)**, **Mono.fromCallable(...)**, **defer(...)**, **publishOn(...)**, **subscribeOn(...)**, and **Schedulers.boundedElastic()**.
4. Use **StepVerifier**, WebTestClient, logs/metrics, and **BlockHound** (where runtime-supported) to gather evidence of blocking, while understanding each technique's limits.
5. Design **HTTP → WebFlux → service → PostgreSQL R2DBC** integration tests with **Spring TestContext** and **Testcontainers**, distinguishing business correctness from proof of non-blocking event loops.
6. Pick safe fixes, design fixtures/transactions, handle messaging, and bring tests into CI without false positives from fluctuating runtimes.

## 1. What Is Blocking in a Reactive Pipeline?

In reactive programming, a **Publisher** such as **Mono** or **Flux** represents a sequence of signals emitted later: data (**onNext**), completion (**onComplete**), or error (**onError**). WebFlux adopts a **non-blocking I/O** execution model: a relatively small pool of threads serves many connections when tasks waiting on I/O do not hold onto threads.

**Blocking** occurs when a thread must *wait synchronously* for a condition or result instead of yielding control to handle other work. Examples:

- A thread calls **Thread.sleep(1000)** and cannot process other requests during the pause.
- A thread calls **Future.get()** or **CountDownLatch.await()**, pausing until a task finishes.
- A thread calls JDBC **queryForObject(...)**, waiting for network/database results within the call.
- A thread calls a synchronous HTTP client awaiting a remote response.
- A thread waits on a lock or synchronous file I/O.

**Blocking does not mean "an operation takes a long time".** For instance, **Mono.delay(Duration.ofSeconds(1))** waits one second **without pinning a thread for that second**; it schedules a delayed signal and releases control. By contrast, **Thread.sleep(1000)** holds the thread idle.

A heavy CPU computation may **use no blocking APIs** yet still monopolize an event-loop thread, adding latency to other requests. Separate these two problem classes:

| Phenomenon | Examples | Effect on the event loop |
|---|---|---|
| **Blocking wait** | sleep, JDBC, sync HTTP, `Future.get` | Thread is held idle waiting on I/O or a condition |
| **Long CPU-bound work** | Compression, encryption, or large loops | Thread computes continuously instead of returning to I/O |
| **Non-blocking wait** | R2DBC publishers, WebClient, `Mono.delay` | Thread is normally released while awaiting signals |
| **Backpressure / slow downstream** | Fast publisher, slow consumer | Requires flow control and monitoring queues/buffers |

Code using **Mono/Flux** is not automatically non-blocking. A reactive API can wrap a synchronous call internally; inspect **what actually runs**, on which thread, and when.

## 2. Why Is Blocking Especially Harmful in WebFlux?

In applications running **Reactor Netty**, event-loop threads handle network I/O and pipeline callbacks. They are not designed to be held for long tasks such as synchronous JDBC queries or blocking HTTP clients.

~~~mermaid
flowchart TD
    R1[Request A] --> E[Netty event-loop thread]
    R2[Request B] --> E
    R3[Request C] --> E
    E --> C[Reactive handler]
    C --> Q{Downstream work?}
    Q -->|Non-blocking| N[Register I/O, release thread]
    N --> E
    Q -->|Blocking JDBC/sleep| B[Hold thread waiting]
    B -. Other requests must wait .-> R2
    B -. Latency climbs .-> R3
~~~

An operation that looks harmless with one request can trigger **event-loop starvation** under concurrency:

1. Request A enters an event-loop thread.
2. The handler invokes a blocking client or **block()** to wait for a result.
3. While waiting, that thread cannot serve other callbacks or requests.
4. Once several event-loop threads are occupied, latency spikes, timeouts appear, and throughput drops.
5. Client retries overload the system further even before the database or broker actually fails.

Symptoms include **sharp p95/p99 latency spikes**, request timeouts while CPU remains modest, logs showing event-loop threads waiting on I/O or locks, sluggish health endpoints, and tests passing in isolation yet failing under concurrent load.

**Note:** Reactor actively guards some of its own blocking methods—for example, calling **Mono.block()** on a thread marked **NonBlocking** throws **IllegalStateException**. However, external blocking APIs like JDBC or sleep do not necessarily throw the same error. Thus, **seeing no IllegalStateException** does not prove a pipeline is safe.

## 3. Identifying Blocking Operations by Reading Source Code

### 3.1. Red Flags Checklist

| Code pattern | Why dangerous on the event loop | Replacement or investigation path |
|---|---|---|
| **Mono.block() / Flux.blockFirst() / blockLast()** | Synchronously waits for publisher completion/value | Compose with `map`/`flatMap`, return `Mono`/`Flux` to framework |
| **Thread.sleep(...)** | Holds the thread during the delay | **Mono.delay(...)**, **delayElement(...)** for async delays |
| **Future.get() / CompletableFuture.join()** | Synchronously waits for async task completion | Use async callbacks/bridges; never call `join` on event loop |
| **JdbcTemplate / JPA EntityManager** | JDBC/JPA typically uses blocking I/O | R2DBC for end-to-end reactive, or controlled offloading boundary |
| **RestTemplate / HttpURLConnection** | Synchronous HTTP request holds thread | Reactive **WebClient**, or offload blocking client when migration is deferred |
| **Files.readAllBytes / InputStream.read** | Synchronous file I/O can block threads | Async APIs, streaming, or offloading to an appropriate scheduler |
| **CountDownLatch.await / Semaphore.acquire / synchronized locks** | Can block threads awaiting resources/locks | Async coordination, reduced contention, shifted execution context |
| **ThreadLocal-based state bridges** | Can drop context across thread hops even if non-blocking | Reactor Context and proper context propagation |
| **Large JSON/XML serialization or heavy crypto** | Not blocking I/O, yet stalls the event loop | Profile CPU, chunk or offload deliberately |
| **Manual .subscribe() in controllers** | Non-blocking itself, yet detaches HTTP lifecycle and error propagation | Return publisher using composition/`flatMap` |

This list is a **starting point for review**, not an assertion that every call is always fatal. A low-volume, tightly bounded blocking call **on a dedicated worker thread** may be acceptable when integrating legacy systems; the hazard is running it **on the event loop** or saturating entire schedulers and connection pools.

### 3.2. Antipattern 1: Wrapping Blocking JDBC in `Mono.just(...)`

~~~java
@GetMapping("/v1/stock/{sku}")
Mono<StockView> stock(@PathVariable String sku) {
    Integer available = jdbcTemplate.queryForObject(
        "select available from stock where sku = ?",
        Integer.class,
        sku
    );
    return Mono.just(new StockView(sku, available));
}
~~~

**What is wrong?** **jdbcTemplate.queryForObject(...)** runs **synchronously when the controller method is invoked**. Only after the query returns is **Mono.just(...)** created; `Mono` here does not make the I/O non-blocking.

Even the compact form:

~~~java
return Mono.just(legacyJdbcLookup(sku));
~~~

suffers the exact same flaw: Java evaluates the argument **legacyJdbcLookup(sku)** before creating the `Mono`.

### 3.3. Antipattern 2: Assuming `fromCallable` Automatically Runs on Another Thread

~~~java
@GetMapping("/v1/stock/{sku}")
Mono<StockView> stock(@PathVariable String sku) {
    return Mono.fromCallable(() -> legacyJdbcLookup(sku));
}
~~~

This **defers** the call until subscription, yet **does not move it to another scheduler**. If subscription occurs on an event-loop thread without scheduler switching, the JDBC call still blocks the event loop.

**Mono.defer(...)** defers publisher creation until subscription. It likewise **does not offload** I/O automatically. Laziness and non-blocking execution are **two distinct concepts**.

### 3.4. Antipattern 3: Calling `block()` on a `Mono` to Extract an Object

~~~java
@GetMapping("/v1/stock/{sku}")
StockView stock(@PathVariable String sku) {
    return reactiveStockRepository.findBySku(sku).block();
}
~~~

**block()** forces the thread to wait for the result. On Reactor threads marked **NonBlocking**, Reactor's blocking calls throw immediately:

~~~text
IllegalStateException:
block()/blockFirst()/blockLast() are blocking,
which is not supported in thread ...
~~~

Do not "fix" this by renaming threads, swallowing the exception, or calling **block()** elsewhere in the same event-loop pipeline. The proper reactive pattern is:

~~~java
@GetMapping("/v1/stock/{sku}")
Mono<ResponseEntity<StockView>> stock(
        @PathVariable String sku) {
    return reactiveStockRepository.findBySku(sku)
        .map(ResponseEntity::ok)
        .defaultIfEmpty(ResponseEntity.notFound().build());
}
~~~

The controller **returns the Publisher** so WebFlux manages subscription, backpressure, and error propagation. Never call **subscribe()** manually just to "kick off" a query.

### 3.5. Antipattern 4: Sleeping Inside a Retry Loop

~~~java
// Do not run on the event loop.
for (int attempt = 0; attempt < 3; attempt++) {
    if (tryOnce()) {
        return Mono.just("OK");
    }
    Thread.sleep(500);
}
~~~

Besides omitting checked exception handling for `Thread.sleep`, this snippet illustrates an architectural flaw. Reactive code uses **retryWhen(Retry.backoff(...))** for retryable errors or **delayElement/Mono.delay** for async delays, configured with **retry limits**, error filters, and idempotency policies.

~~~java
return inventoryWebClient.get()
    .uri("/v1/stock/{sku}", sku)
    .retrieve()
    .bodyToMono(StockView.class)
    .retryWhen(
        reactor.util.retry.Retry.backoff(
            2, Duration.ofMillis(200)
        ).filter(this::isTransientFailure)
    );
~~~

This is a **pattern for transient errors**, assuming `inventoryWebClient`, `isTransientFailure`, and `Duration` imports exist. **Do not retry** all 4xx errors, and never auto-retry non-idempotent commands. In tests, assert actual call counts and side effects rather than only checking the final response.

## 4. Hidden Blocking Faults That Are Hard to Spot

### 4.1. Synchronous HTTP Client Hidden Inside a Service

~~~java
@Service
class PricingService {
    private final RestTemplate restTemplate;

    Mono<Price> getPrice(String sku) {
        return Mono.fromSupplier(() ->
            restTemplate.getForObject(
                "/v1/prices/{sku}", Price.class, sku
            )
        );
    }
}
~~~

Although the method returns **Mono<Price>**, `RestTemplate` remains a **synchronous HTTP client**. **fromSupplier(...)** defers execution without making it non-blocking. Architectural remediation switches to **WebClient**:

~~~java
Mono<Price> getPrice(String sku) {
    return webClient.get()
        .uri("/v1/prices/{sku}", sku)
        .retrieve()
        .bodyToMono(Price.class);
}
~~~

This is merely the client call; **WebClient** still needs proper timeouts, HTTP error mapping, connection pools, and retry configuration. "Reactive" does not mean immune to timeouts or network faults.

### 4.2. Repository Returning `Mono` Backed by JDBC

An adapter wrapping **JpaRepository.findById(...)** inside **Mono.fromCallable(...)** does not convert JPA into R2DBC. If true end-to-end non-blocking behavior is required, evaluate **Spring Data R2DBC** or a genuine reactive driver. If migration cannot happen immediately, isolate the blocking boundary on an appropriate scheduler and document the trade-off.

### 4.3. Blocking Inside Serialization, Security Filters, and Logging

Blocking risks extend beyond controllers and services. An authentication **WebFilter** calling a synchronous user lookup, a heavy synchronous log appender, an interceptor checking tokens via JDBC, or a custom codec doing I/O can all hold event-loop threads.

When auditing code, do not grep only for **.block()** in controllers. Trace the **full call graph** across WebFlux handlers, filters, gateways, exception handlers, and legacy libraries.

### 4.4. Blocking vs. CPU-Bound Work Need Different Solutions

**Schedulers.boundedElastic()** is meant for offloading blocking I/O tasks, not as an "infinite thread dumping ground" for all work.

CPU-heavy encryption may call for workload partitioning, algorithmic optimization, or a CPU-oriented scheduler (**Schedulers.parallel()** where appropriate). Blocking JDBC calls require a bounded scheduler paired with bounded connection pools. **Switching schedulers does not make slow work faster** and can merely shift the bottleneck from the event loop to another queue.

## 5. Fixing the Right Boundary with Reactor Schedulers

### 5.1. Transitional Offloading When a Blocking API Is Unavoidable

When **legacy JDBC** or a synchronous HTTP client cannot be replaced immediately, Reactor can **offload** the blocking portion onto a scheduler designed for waiting tasks:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

class LegacyStockAdapter {
    private final BlockingStockGateway legacy;

    LegacyStockAdapter(BlockingStockGateway legacy) {
        this.legacy = legacy;
    }

    Mono<StockView> find(String sku) {
        return Mono.fromCallable(() -> legacy.find(sku))
            .subscribeOn(Schedulers.boundedElastic());
    }
}
~~~

Key points:

1. **fromCallable** defers the blocking call until subscription.
2. **subscribeOn(boundedElastic)** runs subscription and source execution on a scheduler suited for blocking work.
3. **Mono** still represents one result or error; exceptions from the callable become **onError** signals.
4. **boundedElastic** caps worker threads and queued tasks rather than growing infinitely. Under overload, queueing delays or task rejections can still occur.
5. Connection pools, driver timeouts, and cancellation still need configuration. Offloading keeps **event-loop threads free during waits**, without turning JDBC into asynchronous I/O.

If **legacy.find** can return `null`, **Mono.fromCallable** completes empty per Reactor semantics; standardize how missing resources are represented (empty vs. error) across the app. Never use **Mono.just(null)**, which rejects nulls.

### 5.2. `subscribeOn` and `publishOn` Do Not Have the Same Effect

**subscribeOn** affects **the source and upstream subscription path**. **publishOn** switches the thread/scheduler handling **downstream** operators from its placement onward. Thus these two pipelines behave differently:

~~~java
// Right direction for a blocking source:
return Mono.fromCallable(() -> legacy.find(sku))
    .subscribeOn(Schedulers.boundedElastic())
    .map(this::toResponse);

// Insufficient: publishOn sits AFTER the blocking source.
// The source may already have run on the event-loop thread before downstream switches.
return Mono.fromCallable(() -> legacy.find(sku))
    .publishOn(Schedulers.boundedElastic())
    .map(this::toResponse);
~~~

**publishOn** fits when shifting a downstream segment onto another scheduler, yet it **never acts retroactively** to move an upstream blocking source. Inspect **operator placement**, subscription flow, and call-graph context rather than merely checking whether a scheduler name appears somewhere.

### 5.3. Place Schedulers at the Blocking Boundary, Not Everywhere

A service calling multiple sources:

~~~java
Mono<Customer> customer = customerWebClient.get()
    .uri("/v1/customers/{id}", customerId)
    .retrieve()
    .bodyToMono(Customer.class);

Mono<LegacyRisk> risk = Mono.fromCallable(
        () -> legacyRiskEngine.evaluate(customerId))
    .subscribeOn(Schedulers.boundedElastic());

return Mono.zip(customer, risk)
    .map(tuple -> buildDecision(tuple.getT1(), tuple.getT2()));
~~~

This snippet offloads only **legacyRiskEngine.evaluate(...)**; `WebClient` already uses non-blocking I/O and usually should not be pushed onto `boundedElastic`. Assumes all variables, types, and methods are defined.

Avoid scattering **subscribeOn(...)** across controller, service, and repository layers. One explicit offloading boundary with observable concurrency limits is far easier to maintain.

### 5.4. Timeout and Cancellation Do Not Guarantee Stopping Blocking JDBC

~~~java
return Mono.fromCallable(() -> legacy.find(sku))
    .subscribeOn(Schedulers.boundedElastic())
    .timeout(Duration.ofSeconds(2));
~~~

The **timeout** operator emits an error after two seconds if no signal arrived. Yet if the underlying blocking JDBC call is stuck on network I/O or uses a driver ignoring interrupts/cancels, **a reactive timeout does not guarantee freeing the thread or connection immediately**.

Real remediation combines:

- Driver/client connect timeouts, statement/query timeouts, and socket/read timeouts.
- Properly sized connection pools and acquisition wait limits.
- Concurrency caps to prevent unbounded queues.
- Retries restricted to transient errors alongside idempotency.
- Observability over queue depth, active workers, pool utilization, and query latency.

For read APIs, timeouts are relatively easy to handle. For reservation or payment commands, **a timeout does not mean the remote action did not happen**; idempotency keys and state reconciliation are mandatory.

### 5.5. When to Migrate Fully to Reactive Drivers

Long-term replacements:

| Task | Blocking driver/client | Reactive path |
|---|---|---|
| Query PostgreSQL | JDBC, `JpaRepository` | Spring Data **R2DBC**, R2DBC `DatabaseClient` |
| Call HTTP service | `RestTemplate` or sync client | **WebClient** |
| Event messaging | Blocking client publisher/consumer | Async/reactive API supported by client/framework |
| Read large files | Synchronous `InputStream` | Streaming/async I/O or controlled offloaded tasks |
| Delays and retries | `Thread.sleep` in loops | `Mono.delay`, `retryWhen`/backoff |

R2DBC provides non-blocking database access, yet is **not a 1:1 drop-in replacement for JPA**: lazy ORM loading, entity relationships, transaction models, and driver features differ. Migrating stacks requires redesigning mappings, queries, and transactions, and testing against real PostgreSQL.

## 6. Detecting Blocking via Logs, Metrics, and Thread Dumps

### 6.1. Spotting Stack Traces

If WebFlux logs:

~~~text
IllegalStateException:
block()/blockFirst()/blockLast() are blocking,
which is not supported in thread reactor-http-nio-...
~~~

that is a clear signal that a Reactor blocking API ran on a forbidden thread. Exact thread names vary across runtimes, schedulers, and configs, so never hard-code assertions to a single prefix.

Even without exceptions, inspect:

- **Thread dumps** during slowdowns: where are event-loop threads parked? Are JDBC, `socketRead`, `Thread.sleep`, `park`, locks, or file I/O present?
- **Per-endpoint latency** and timeout rates, especially p95/p99 under rising concurrency.
- **In-flight request counts**, Netty event-loop backlog, scheduler metrics, and connection pool saturation.
- **BlockHound** or compatible instrumentation flagging notable blocking calls.
- **Distributed traces** splitting time across controller, database, `WebClient`, broker, and queues.

Never use a single timing measurement in CI to "prove non-blocking"; CI runners vary widely in CPU, network, and startup overhead. Latency numbers become meaningful when paired with thread dumps, profiles, instrumentation, and well-defined workload bounds.

### 6.2. Symptom-to-Cause Table

| Symptom | Possible cause | Verification step |
|---|---|---|
| 1 request succeeds; 100 concurrent requests time out | Event-loop starvation, pool saturation, or slow downstream | Bounded concurrency test, thread dumps, pool/scheduler metrics |
| Low CPU yet slow responses | Threads blocked on JDBC, HTTP, locks, file I/O | Stack traces/trace timelines, connection pool metrics |
| Very high CPU, event loops never idle | CPU-intensive work, tight loops, heavy codecs | CPU profiler, thread stacks, hot methods |
| `Mono.block()` throws `IllegalStateException` | Blocking Reactor API called on `NonBlocking` thread | Locate `block()` and fix publisher composition |
| Raised `boundedElastic` yet still slow | Blocking I/O still slow; queue/pool bottleneck | JDBC pool, query execution, scheduler bounds |
| `WebTestClient` passes yet production lags | Web slice mocked service, bypassing legacy blocking dependency | Full integration tests and concurrent profiling |
| R2DBC queries fast yet Kafka consumer lags | Consumer or callback contains blocking or CPU-heavy work | Inspect consumer threads, lag, handlers, and DB writes |

One symptom can have multiple causes. Timeouts can stem from an undersized database connection pool even when the event loop is unblocked. Conclude **event-loop blocking** only with evidence tying call site, thread, and execution mechanics together.

## 7. Unit/Reactor Tests: Catching Semantic Bugs Without Wall-Clock Coupling

### 7.1. Using `StepVerifier` to Verify Reactive Signals

Suppose a service has:

~~~java
Mono<StockView> find(String sku) {
    return reactiveRepository.findBySku(sku);
}
~~~

Test:

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.mockito.Mockito.when;

@Test
void findsStockWithoutForcingBlockingRead() {
    when(reactiveRepository.findBySku("SKU-1"))
        .thenReturn(Mono.just(new StockView("SKU-1", 3)));

    StepVerifier.create(service.find("SKU-1"))
        .expectNext(new StockView("SKU-1", 3))
        .verifyComplete();
}
~~~

Assumes **StockView is a record**, and `service` and `reactiveRepository` are declared. This proves values and completion are handled properly, **not that no blocking exists inside the service** if it calls JDBC or sleeps before returning the publisher. Proving non-blocking requires inspecting the call path and instrumentation.

### 7.2. Virtual Time for Reactive Delays

Do not call **Thread.sleep(5000)** to test a **Mono.delay**. For operators using compatible schedulers:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void delayPublishesAfterVirtualFiveSeconds() {
    StepVerifier.withVirtualTime(
            () -> Mono.delay(Duration.ofSeconds(5))
                .thenReturn("READY")
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(5))
        .expectNext("READY")
        .verifyComplete();
}
~~~

**Note:** the publisher is created **inside the `withVirtualTime` supplier**, ensuring operators receive the virtual scheduler at assembly. This verifies **operator timing semantics**, not real network/DB latency. Virtual time cannot make **Thread.sleep** or a blocking JDBC query "advance" without real elapsed time.

### 7.3. Never Call `block()` in Production Code Just to Make Tests Pass

In a **JUnit test method** running on a normal test thread, calling **Mono.block(Duration)** can be acceptable when needed to read results at the **test boundary**. That differs completely from calling `block()` inside a WebFlux controller, reactive service, or event-loop operator.

Still prefer **StepVerifier** to assert **onNext / onError / onComplete** and cancellation. For HTTP integration tests, use **WebTestClient** to verify contracts. If a test must call `block()` for fixture setup, specify an explicit timeout and never copy that pattern into production reactive pipelines.

## 8. BlockHound: A Tool for Detecting Blocking on Reactive Paths

**BlockHound** instruments the JVM to detect **certain blocking calls** executed on threads marked non-blocking. It is especially helpful when source code avoids **Mono.block()** directly yet accidentally invokes **Thread.sleep**, blocking JDBC, or other waiting APIs inside a pipeline.

### 8.1. Illustrative Test Example

~~~java
import java.time.Duration;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import reactor.blockhound.BlockHound;
import reactor.blockhound.BlockingOperationError;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class BlockingDetectionTest {

    @BeforeAll
    static void install() {
        // Install instrumentation once in the test JVM.
        BlockHound.install();
    }

    @Test
    void sleepingOnReactiveSchedulerIsDetected() {
        Mono<String> badPipeline =
            Mono.delay(Duration.ofMillis(1))
                .map(tick -> {
                    try {
                        Thread.sleep(50); // Intentionally wrong for demo.
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(ex);
                    }
                    return "done";
                });

        StepVerifier.create(badPipeline)
            .expectError(BlockingOperationError.class)
            .verify(Duration.ofSeconds(5));
    }
}
~~~

**Important preconditions:**

- BlockHound requires **compatibility with your JDK, Reactor version, instrumentation mechanism, and JVM flags**. Certain JDKs or agent configurations require extra JVM flags or may be unsupported by a given BlockHound release.
- **BlockHound.install()** applies process-wide instrumentation, so isolate it in **a dedicated test suite or dedicated test JVM** with deterministic settings. Do not call `install()` repeatedly in every method or assume it can be uninstalled between tests.
- It only detects instrumented calls running on recognized `NonBlocking` threads. It is not a mathematical proof that **every I/O operation is non-blocking**.
- The demo intentionally sleeps on the scheduler used by `Mono.delay`. If instrumentation is unsupported in your environment, the test may fail due to setup rather than production code.

In CI, run **blocking-detection tests** in a separate job with matching JDK/flags while keeping regular component integration tests clean. Pin the BlockHound version explicitly and re-verify compatibility on JDK upgrades.

### 8.2. BlockHound False Positives and Limits

Some libraries intentionally perform brief waits off event loops or have internal behaviors needing evaluation. Before allow-listing a call site, verify:

1. Which thread executes the call?
2. Can that operation cause starvation under concurrent load?
3. Why can it not be fixed or offloaded?
4. Is the allow-list entry narrowly scoped by class/method and documented?

Never disable detection globally over an "annoying" stack trace. Nor should a passing BlockHound run be mistaken for proof of throughput, transactions, or idempotency.

## 9. `WebTestClient` Catches Contract Bugs, Not Automatically Event-Loop Safety

**@WebFluxTest** with a mocked service verifies routing, JSON, validation, advice, and HTTP statuses. It runs no real repository or JDBC. A web slice test can return **200** rapidly even while production services run blocking JDBC on the event loop.

~~~java
@WebFluxTest(controllers = StockController.class)
class StockControllerSliceTest {

    @Autowired WebTestClient client;
    @MockitoBean StockService service;

    @Test
    void stockResponseHasExpectedBody() {
        when(service.find("SKU-1"))
            .thenReturn(Mono.just(new StockView("SKU-1", 3)));

        client.get()
            .uri("/v1/stock/SKU-1")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.sku").isEqualTo("SKU-1")
            .jsonPath("$.available").isEqualTo(3);
    }
}
~~~

This is an **illustrative pattern**, assuming `StockController`, `StockService`, `StockView`, and imports exist. It gives strong evidence for the **HTTP contract**, without proving the real service is non-blocking. Detecting service-level blocking requires testing the real service with instrumentation, full Spring + real dependencies, or targeted profiling.

### Evidence Type Comparison

| Testing approach | What you can conclude | What you must not conclude |
|---|---|---|
| JUnit direct method calls with mocked dependencies | Unit logic and publisher composition | That Netty event loops are unblocked |
| `StepVerifier` + virtual time | Simulated operator signals and timing | That real DB/network calls are fast or non-blocking |
| `@WebFluxTest` + `WebTestClient` | HTTP routing/binding/validation in the slice | That services/JDBC/Kafka outside slice are sound |
| BlockHound on reactive paths | Certain blocking calls appeared on non-blocking threads | That the system has zero bottlenecks |
| `@SpringBootTest` + R2DBC Testcontainers | Real HTTP/service/DB interaction in test environment | That production holds up under arbitrary load/latency |
| Load/concurrency tests + profiler/metrics | Performance characteristics under specific workload | That all future workloads meet SLA |

## 10. Integration Test with WebFlux, R2DBC, and PostgreSQL Testcontainers

### 10.1. Scenario Objective

Suppose Inventory Service exposes **GET /v1/stock/{sku}**. We want to:

- Boot Spring Boot WebFlux and real PostgreSQL in the test environment.
- Have the repository use **R2DBC** to query the database via publishers instead of wrapping blocking JDBC.
- Use **WebTestClient** to send HTTP requests to the live server on a random port.
- Seed and clean up uniquely identified fixtures via **DatabaseClient**.
- Assert the API returns accurate stock when a row exists and **404** when absent.
- Avoid **block()** inside production controllers and repositories.

This is a **functional integration test of HTTP → WebFlux → R2DBC → PostgreSQL**, not proof of non-blocking performance under arbitrary workloads. Uncovering hidden blocking in filters/libraries or measuring concurrency still requires instrumentation and measurements from earlier sections.

~~~mermaid
flowchart LR
    J[JUnit 5 + WebTestClient] --> H[WebFlux HTTP server]
    H --> C[StockController]
    C --> R[ReactiveStockRepository]
    R --> D[DatabaseClient R2DBC]
    D --> PG[(PostgreSQL Testcontainers)]
    J -. Seed + readback + cleanup .-> D
~~~

### 10.2. Minimal Business Schema

Suppose application migrations created:

~~~sql
CREATE TABLE stock (
    sku VARCHAR(120) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);
~~~

If using Flyway/Liquibase, **migrations usually require a JDBC connection** even though runtime repositories use R2DBC. Configure a JDBC datasource/driver for migrations pointing to the same PostgreSQL test container; never assume **spring.r2dbc.url** automatically configures every migration tool.

### 10.3. Reactive Repository

~~~java
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.stereotype.Repository;
import reactor.core.publisher.Mono;

record StockView(String sku, Integer available) {}

@Repository
class ReactiveStockRepository {
    private final DatabaseClient database;

    ReactiveStockRepository(DatabaseClient database) {
        this.database = database;
    }

    Mono<StockView> findBySku(String sku) {
        return database.sql("""
                SELECT sku, available
                FROM stock
                WHERE sku = :sku
                """)
            .bind("sku", sku)
            .map((row, metadata) -> new StockView(
                row.get("sku", String.class),
                row.get("available", Integer.class)
            ))
            .one();
    }
}
~~~

Unlike JDBC, **DatabaseClient** uses an R2DBC connection factory and returns a **Publisher** for the query. Calling **.one()** does not execute the query synchronously and requires no **block()**; the framework subscribes while handling the HTTP response.

### 10.4. Reactive Controller

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/v1/stock")
class StockController {
    private final ReactiveStockRepository repository;

    StockController(ReactiveStockRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{sku}")
    Mono<ResponseEntity<StockView>> find(@PathVariable String sku) {
        return repository.findBySku(sku)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
~~~

The controller never blocks a thread to obtain **StockView**; it returns **Mono<ResponseEntity<StockView>>**. When the repository emits **Mono.empty()** for a missing row, **defaultIfEmpty** translates it into 404 per our illustrative contract.

### 10.5. Integrating Spring TestContext and Testcontainers

This example uses **JUnit Jupiter**, **Spring Boot 3.x**, **PostgreSQL Testcontainers Java 1.x**, the R2DBC PostgreSQL driver, and WebFlux. For other major versions, check module coordinates and APIs. Assumes the application contains the controller/repository above plus compatible migrations and R2DBC config.

~~~java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive
    .AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import reactor.test.StepVerifier;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@AutoConfigureWebTestClient
class StockReactivePostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.r2dbc.url",
            () -> "r2dbc:postgresql://"
                + postgres.getHost() + ":"
                + postgres.getMappedPort(5432) + "/"
                + postgres.getDatabaseName()
        );
        registry.add(
            "spring.r2dbc.username",
            postgres::getUsername
        );
        registry.add(
            "spring.r2dbc.password",
            postgres::getPassword
        );

        // If using JDBC-based Flyway/Liquibase, also supply a JDBC
        // datasource to the same container and ensure the driver is present.
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired WebTestClient http;
    @Autowired DatabaseClient database;

    private final String sku =
        "SKU-R2DBC-" + UUID.randomUUID();

    @BeforeEach
    void seed() {
        StepVerifier.create(
            database.sql("""
                    INSERT INTO stock(sku, available)
                    VALUES (:sku, :available)
                    """)
                .bind("sku", sku)
                .bind("available", 3)
                .fetch()
                .rowsUpdated()
        )
        .expectNext(1L)
        .verifyComplete();
    }

    @AfterEach
    void clean() {
        StepVerifier.create(
            database.sql("DELETE FROM stock WHERE sku = :sku")
                .bind("sku", sku)
                .fetch()
                .rowsUpdated()
                .then()
        ).verifyComplete();
    }

    @Test
    void apiReadsStockFromRealPostgres() {
        http.get()
            .uri("/v1/stock/{sku}", sku)
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.sku").isEqualTo(sku)
            .jsonPath("$.available").isEqualTo(3);
    }

    @Test
    void unknownSkuIs404() {
        String unknown = "SKU-ABSENT-" + UUID.randomUUID();

        http.get()
            .uri("/v1/stock/{sku}", unknown)
            .exchange()
            .expectStatus().isNotFound();
    }
}
~~~

**Configuration note:** to run this example, the project needs **spring-boot-starter-webflux**, **spring-boot-starter-data-r2dbc**, the **r2dbc-postgresql** driver, **spring-boot-starter-test**, **reactor-test**, Testcontainers JUnit/PostgreSQL, and the Spring Boot application/migrations. If Spring Boot auto-configures JDBC-based Flyway, include the JDBC driver and appropriate migration config. All dependencies must match compatible versions; do not infer an exact dependency graph from the test snippet alone.

### 10.6. Interpreting Results Within Scope

Why is this an integration test?

- **WebTestClient** calls a real Spring Boot server on **RANDOM_PORT** configured for WebFlux.
- The controller, repository, and **R2DBC driver** are real—no mocked repositories.
- **PostgreSQL Testcontainers** executes real SQL and schema.
- **Fixtures** are seeded over a real connection and cleaned up with real queries.
- HTTP responses are verified once real queries emit results.

Yet these two tests **do not prove** zero blocking exists in filters or third-party libraries; nor do they **measure** system behavior under 500 concurrent requests. Pair them with static review, BlockHound where compatible, and concurrency/observability testing.

### 10.7. Never Wait with Blocking APIs in Reactive Production Code

In JUnit **@BeforeEach/@AfterEach**, using **StepVerifier** to subscribe and await fixture completion **in the test harness** is acceptable. That is a test boundary managed outside the HTTP event loop.

If production code similarly wrote:

~~~java
// Do not use in reactive controllers or services:
database.sql("...")
    .fetch()
    .rowsUpdated()
    .block();
~~~

it would introduce a blocking bridge with completely different consequences. When analyzing blocking, always distinguish **waits in the JUnit test harness** from **waits inside the request-processing pipeline**.

## 11. Transactions and Data Consistency in Reactive Pipelines

### 11.1. A Reactive Transaction Is Part of the Publisher

With **R2DBC** and reactive transactions, transaction state normally binds to the **Reactor Context** and corresponding subscription, rather than relying solely on traditional thread-local JDBC transactions.

Transaction operator example:

~~~java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

class ReservationService {
    private final TransactionalOperator tx;
    private final ReactiveStockRepository stock;
    private final ReactiveReservationRepository reservations;

    Mono<Void> reserve(String orderId, String sku, int quantity) {
        return stock.decreaseIfAvailable(sku, quantity)
            .flatMap(updated -> {
                if (updated == 0) {
                    return Mono.error(
                        new IllegalStateException("OUT_OF_STOCK")
                    );
                }
                return reservations.insert(orderId, sku, quantity);
            })
            .as(tx::transactional)
            .then();
    }
}
~~~

This is an architectural illustration; **decreaseIfAvailable(...)**, **insert(...)**, repository implementations, and `TransactionalOperator` configuration must exist. What matters is that **the R2DBC operations live in the same publisher managed by the operator**, sharing the appropriate connection/transaction context.

Never assume a JDBC call wrapped in **subscribeOn(boundedElastic)** automatically joins an **R2DBC reactive transaction**. The two database connections and transaction mechanisms differ; atomic writes require choosing a transaction boundary supported by a single compatible driver/manager.

### 11.2. `@Transactional` in JUnit Does Not Auto-Rollback the HTTP Server

When a test calls **WebTestClient** against an app running on **RANDOM_PORT**, the server processes requests on a different thread/context than the JUnit method. A transaction managed by the JUnit test does not roll back commits executed by the server.

When testing real stock reservation:

~~~text
Given:
  stock.available = 3
  no reservation for orderId-IT

When:
  POST reserve 2 units over real WebFlux HTTP

Then:
  HTTP 201
  stock.available = 1
  exactly one committed reservation
~~~

Use uniquely identified fixtures and explicit cleanup, or provision a per-run database/schema. If using transaction rollback inside the same test JVM for fixture cleanup, verify whether it actually wraps the HTTP/consumer work under test.

### 11.3. Never Use Blocking to "Keep" a Transaction Alive

An antipattern:

~~~java
@Transactional
public Mono<Void> reserve(...) {
    // Blocking JDBC/JPA call, followed by .block() on another Mono.
    // The annotation does not turn JDBC into a reactive transaction.
}
~~~

The fix is not slapping **@Transactional** on top and assuming every thread/scheduler shares one connection. Verify the transaction manager, driver, context propagation, and publisher scope. For workflows spanning **database + Kafka**, an R2DBC transaction also provides no cross-broker atomicity; use transactional outbox or eventual-consistency designs.

## 12. Messaging and Blocking Inside Kafka Consumers

A consumer receiving **reservation.requested** and updating Inventory can suffer blocking if the handler:

- Calls **block()** on a `Publisher` to wait on the DB.
- Calls **JdbcTemplate** or a synchronous HTTP client directly on the message-handling thread.
- Uses **Thread.sleep** for retries.
- Performs slow synchronous logging/auditing I/O.

This raises **consumer lag**, slows message processing, and can trigger redelivery or rebalances depending on client configuration. Not every Kafka consumer thread is a Reactor `NonBlocking` thread, yet long blocking waits still starve throughput and threaten processing timeouts.

### 12.1. Distinguishing Sync Callbacks from Reactive Composition

Suppose a listener receives an event and calls:

~~~java
// Wrong for callbacks requiring non-blocking execution:
void onEvent(ReservationRequested event) {
    inventoryService.reserve(event).block();
}
~~~

If the listener/callback runs on a non-blocking reactive runtime, **block()** can throw or cause starvation. In classic Spring-managed Kafka listeners, **block()** might not throw `IllegalStateException` yet still pins the listener thread and drives up lag.

If the framework supports Publisher/async acknowledgment handling, use the API provided by **the Kafka integration library/framework itself**, honoring ack/offset commit, retry, and DLQ rules. **Never** replace **block()** with:

~~~java
inventoryService.reserve(event).subscribe();
~~~

and immediately acknowledge the message without tracking completion: that can commit the offset **before the DB write succeeds**, breaking processing guarantees.

### 12.2. Messaging Integration Tests Need Consumer-Side Evidence

A scenario worth testing:

~~~gherkin
Scenario: Replaying an event does not create two reservations
  Given Inventory stock has available = 3
  And no reservation exists for orderId = ORD-IT
  And inbox has not recorded eventId = EVT-IT
  When event EVT-IT is published twice through real Kafka
  Then the consumer processed or skipped both messages
  And Inventory has exactly one reservation
  And available is 1
~~~

Tests should run real Kafka broker, consumer, and DB in scope (e.g., Testcontainers). Use **Awaitility** or bounded polling to verify final state, plus a signal confirming both messages were processed/skipped before asserting idempotency.

**Never infer "the consumer is non-blocking"** merely because the reservation eventually appears. Observe message lag, processing latency, thread dumps/scheduler metrics, or instrumentation when evaluating starvation.

### 12.3. Offloading and Acknowledgment Are Separate Decisions

If a consumer must call a legacy blocking API on a dedicated worker, ensure all of the following:

1. Offloading keeps critical I/O-handling threads free during waits.
2. Concurrency/queue limits and backpressure are enforced.
3. Offsets are acked/committed per policy only after processing succeeds.
4. Retries do not duplicate side effects; `eventId`/inbox/deduplication works properly.
5. Failures/timeouts route to retry/DLQ or observable error states instead of being swallowed.

Switching schedulers without reviewing acknowledgment semantics can introduce data loss even when latency looks better.

## 13. Designing Tests to Catch Starvation Without Flakiness

### 13.1. Separate Three Kinds of Checks

| Check | Purpose | Outcome criteria |
|---|---|---|
| **Correctness test** | Correct HTTP and business state | Responses, DB/Kafka data, side-effect counts |
| **Blocking detection test** | Catch blocking APIs on forbidden threads | BlockHound/stack traces or instrumentation identifying exact call sites |
| **Concurrency/performance experiment** | Observe throughput and latency under rising load | Metrics, thread dumps, pool usage, p95/p99 in controlled environments |

Never collapse everything into a JUnit assertion like "20 requests must finish within 200 ms on CI." Results depend on shared CPU, image pulls, context startup, migrations, GC, schedulers, and network jitter. Tight timing assertions both flake and fail to pinpoint where blocking occurred.

### 13.2. Recommended Design for a Useful Concurrency Test

Suppose **GET /v1/stock/{sku}** reads PostgreSQL via R2DBC. A concurrency test should:

1. Prepare migrated schema and seeded stock **before** sending requests.
2. Use a client with bounded concurrency, e.g., 20–50 requests as an **illustrative workload**, not a universal SLA number.
3. Send requests across target SKUs with per-request correlation IDs.
4. Wait for **all requests** to finish within a finite timeout; assert valid responses/bodies and zero dropped responses.
5. Collect latency distributions, event-loop thread states, R2DBC pool metrics, and DB query times.
6. Compare against an intentionally wrapped blocking JDBC path in an isolated test environment if demonstrating starvation, **never deploying the broken code to production**.

Do not blast heavy queries, hit a bottleneck, and immediately blame WebFlux; the bottleneck could be the database connection pool or CI CPU. Correlate metrics to distinguish causes.

### 13.3. Fixed Sleep vs. Condition-Based Polling

For async consumers:

~~~java
// Unreliable: sleep a fixed interval and guess the event was processed.
Thread.sleep(3000);
assertEquals(1, repository.countByOrderId(orderId));
~~~

Better pattern:

~~~java
import java.time.Duration;
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        assertEquals(1, repository.countByOrderId(orderId));
    });
~~~

Here **Awaitility** runs on the **JUnit test thread** waiting for a business condition—never put **Thread.sleep** onto a production event loop. Assumes `repository` and `orderId` are declared; proving idempotency also requires a signal confirming all messages were processed rather than stopping as soon as one row appears.

### 13.4. Do Not Hard-Assert Thread Names as "Proof"

Example:

~~~java
assertTrue(
    Thread.currentThread().getName().startsWith("reactor-http-nio")
);
~~~

This assertion **does not verify** non-blocking execution. Thread names change across servers, framework versions, scheduler configurations, and virtual threads. A callback on `"parallel-1"` can still invoke blocking JDBC; conversely, a callable on `boundedElastic` can be intentional offloading.

To verify scheduler boundaries, inspect **Scheduler/NonBlocking markers** in dedicated tests paired with **call-site instrumentation**, not string checks on thread names.

### 13.5. Failure Injection Beats Arbitrary Timeouts

Simulate a slow downstream in an adapter test—such as a slow HTTP stub—to verify:

- `WebClient` applies timeouts and error mapping accurately.
- The API does not hold event-loop threads in a synchronous call.
- Retries are bounded and skip 4xx or non-idempotent commands.
- Command timeouts do not falsely assume the operation never committed.
- Unrelated concurrent requests still respond smoothly under the chosen load.

A **slow HTTP stub** gives deterministic latency control to test timeout/error semantics without proving production partners behave identically. For real dependencies, add integration/system tests as needed.

## 14. Spring TestContext, Testcontainers, and Differing Lifecycles

### 14.1. Context Cache and Container Lifecycles

Spring TestContext reuses **ApplicationContext** across test classes with matching configuration. If each class declares a per-class PostgreSQL container that stops when the class ends, cached contexts can retain R2DBC connection details pointing to a dead container.

When **connection refused** appears after an earlier class finishes, do not immediately blame "WebFlux blocking". Check:

- Which connection URL is the Spring context using?
- At what scope is the container started and stopped?
- Was the context cached from a previous test class?
- Do dynamic properties differentiate contexts sufficiently?
- Were fixtures/migrations initialized on the right container/database?

The fix is **aligning context and container lifecycles** or refreshing contexts purposefully when needed—never slap **@DirtiesContext** onto every test to hide inconsistent state management.

### 14.2. Business-Meaningful Fixtures and Safe Cleanup

For the stock GET test, the minimal fixture is one row:

~~~sql
INSERT INTO stock(sku, available)
VALUES ('SKU-IT-UNIQUE', 3);
~~~

However, **SKU-IT-UNIQUE** is only an illustrative label; real tests should generate unique per-run IDs to avoid lock contention. For reservation/transaction tests:

- Seed `available` stock and confirm no reservation exists for `orderId`.
- Passing tests verify both the **reservation row** and final **available** count.
- Failing tests verify **no partial effects remain**.
- Retry/replay tests reuse the **same business key/`eventId`** per contract instead of generating fresh keys on retry.
- Cleanup deletes strictly test-owned rows in FK order, and only after related consumers have finished.

**One container does not equal a clean fixture after every test method.** The database inside a container retains rows until tests roll back, delete, reset schemas, or tear down the container.

### 14.3. `@DirtiesContext` Does Not Fix Blocking

If a WebFlux controller calls **Mono.block()** on an event loop, restarting the Spring context does not make that call site non-blocking. **@DirtiesContext** merely evicts the `ApplicationContext` from cache. When the root cause is **sync JDBC/HTTP** inside a service, fix the boundary or switch clients/drivers instead of refreshing contexts.

## 15. Common Antipatterns and Replacements

| Antipattern | Why it causes problems | Appropriate remedy |
|---|---|---|
| **Mono.just(jdbcCall())** | JDBC executes synchronously before creating `Mono` | Switch to R2DBC, or `fromCallable` + `subscribeOn(boundedElastic)` |
| **Mono.fromCallable(jdbcCall) with no scheduler** | Lazy yet still runs on subscriber thread | Offload blocking source onto an appropriate scheduler |
| **Mono.fromCallable(...).publishOn(boundedElastic)** | `publishOn` sits after source; does not offload upstream source | Use `subscribeOn` for blocking sources |
| **Mono.block() inside controllers** | Holds threads or is forbidden on `NonBlocking` threads | Return `Mono`/`Flux`; compose via `map`/`flatMap`/`zip` |
| **Thread.sleep in retry loops** | Pins threads, lacks proper backpressure/cancellation | `retryWhen`/backoff for retryable faults with deadlines |
| **Future.join() inside map** | Blocks thread waiting for async task | Use async bridges and `flatMap` |
| **Manual subscribe() then returning 200 immediately** | HTTP/ack can finish before DB/message side effects | Return publisher so framework manages completion/errors |
| **Dumping everything onto boundedElastic** | Can saturate queues/pools and mask design bugs | Offload selectively, bound concurrency, monitor pools/latency |
| **Reactive timeout instead of JDBC timeout** | Canceling subscription may not stop network call | Configure driver, socket/query timeouts, idempotency |
| **Only `@WebFluxTest` with mocked service** | Skips real dependencies so legacy blocking goes unseen | Add service/full integration tests, BlockHound/observability |
| **Green BlockHound means fast** | Tool catches only certain blocking calls | Measure real workloads, queues, CPU, connection pools |
| **Hard 100 ms assertion on CI runners** | Flaky under shared resource noise | Test functional contracts; measure performance in controlled environments |
| **`block()` to seed DB right inside event loop** | Mixes test harness and production code | Seed in JUnit; production returns publishers |
| **Adding `@Transactional` to combine R2DBC/JDBC/Kafka** | Different transaction managers and brokers span different boundaries | Design real transaction/consistency boundaries, outbox/idempotency |
| **Acking Kafka right after `subscribe()`** | Risks losing messages when async work fails | Integrate completion/ack properly with the framework |

## 16. Step-by-Step Blocking Investigation Workflow

1. **Identify which request or consumer is slow**, the workload, and the endpoint. Separate cold startup and migrations from steady-state traffic.
2. **Trace the call graph** from HTTP handler/`WebFilter`/consumer through services, repositories, HTTP clients, security, codecs, and external dependencies.
3. **Spot blocking APIs**: `block()`, `sleep`, JDBC/JPA, `RestTemplate`, `Future.join`/`get`, file I/O, lock waits.
4. **Identify the scheduler at each call site**: is the source running on an event loop, blocking worker, or elsewhere? Rely on stacks/metrics, not thread names alone.
5. **Build scoped reproducers**: web slice for contracts, `StepVerifier` for publishers, BlockHound for blocking calls where compatible, full integration with real dependencies as needed.
6. **Apply the fix at the right boundary**: non-blocking `WebClient`/R2DBC, or `fromCallable` + `subscribeOn(boundedElastic)` when legacy blocking is unavoidable.
7. **Re-verify transactions and side effects** after shifting async boundaries; preserve error propagation, completion, Kafka acks, and idempotency.
8. **Bound resources and add observability**: timeouts, concurrency limits, pool sizes, queue depths, metrics/tracing.
9. **Re-run repeatedly with isolated fixtures**, then run controlled concurrency/performance experiments; never use random sleeps as "verification".
10. **State grounded conclusions**: "BlockHound detected no `Thread.sleep` along the tested path" differs from "the system is proven free of all blocking calls."

## 17. Practice Exercises

### Exercise A — Identify and Fix Blocking

Given the service:

~~~java
Mono<OrderView> findOrder(String id) {
    OrderEntity entity = jpaRepository.findById(id)
        .orElseThrow();
    return Mono.just(toView(entity));
}
~~~

Answer:

1. Which call actually blocks and **when** does it execute?
2. Why is replacing **Mono.just** with **Mono.fromCallable** without a scheduler still insufficient?
3. Write a transitional fix using **subscribeOn(Schedulers.boundedElastic())**.
4. For end-to-end reactive execution, which driver/repository should replace JPA?
5. With PostgreSQL Testcontainers, which assertions verify data correctness and which tools help detect blocking?

**Hint:** never conclude non-blocking merely from a `Mono` return type.

### Exercise B — Comparing `subscribeOn` and `publishOn`

Given two pipelines:

~~~java
Mono.fromCallable(() -> legacyHttpClient.get("SKU-1"))
    .publishOn(Schedulers.boundedElastic())
    .map(this::convert);

Mono.fromCallable(() -> legacyHttpClient.get("SKU-1"))
    .subscribeOn(Schedulers.boundedElastic())
    .map(this::convert);
~~~

Identify which pipeline executes the **blocking source** on the appropriate worker and why **publishOn** placed after the callable is insufficient. State limitations around connection timeouts, queue saturation, and cancellation in this transitional fix.

### Exercise C — Designing a Test for Reactive HTTP and Real Data

An application exposes **GET /v1/stock/{sku}** backed by PostgreSQL over R2DBC. Describe:

- How to start PostgreSQL Testcontainers and supply dynamic **spring.r2dbc.url**.
- Schema and fixture with a unique SKU and `available=3`.
- Test **200** for existing SKU and **404** for missing SKU.
- Cleanup when assertions fail.
- Why **WebTestClient passing** is not enough to prove no blocking exists.
- Additional evidence: BlockHound where compatible, thread dumps/metrics, concurrency workloads.

**Acceptance criteria:** do not write SQL fixtures inside a web slice and claim a real DB ran; include R2DBC/DB in the test scope.

### Exercise D — A Kafka Consumer That Is Both Slow and Duplicate-Prone

A consumer invokes:

~~~java
void onEvent(PaymentCompleted event) {
    paymentService.apply(event).subscribe();
    acknowledge();
}
~~~

Analyze:

1. Why can the callback acknowledge before the database write finishes?
2. If changed to **block()**, what issues can arise on listener or reactive threads?
3. Why does switching to **boundedElastic** alone not solve ack/consistency?
4. Design a test running real Kafka + database, publishing duplicate events, and awaiting evidence that both messages finished processing.
5. Which `eventId`, inbox/dedup marker, and business state prove no double side effect occurred?

### Exercise E — Investigating High Latency with Low CPU

An API performs well for 1 request yet **p99 spikes sharply** at 100 concurrent requests; CPU is low, the R2DBC connection pool is not saturated, and thread dumps show event-loop threads waiting on HTTP responses from a synchronous client.

Tasks:

1. Point to the evidence supporting **event-loop starvation**.
2. Propose a fix using `WebClient`.
3. Propose an interim mitigation if the client cannot be replaced immediately.
4. Propose a correctness test and a separate concurrency/performance experiment.
5. Explain why increasing event-loop thread counts or raising timeouts does not fix the root cause.

## 18. Code Review and CI Checklist

- [ ] Every WebFlux controller returns **Mono/Flux** instead of calling **block()/blockFirst()/blockLast()** to extract values.
- [ ] Audited callbacks in `WebFilter`, security, codecs, services, repositories, and consumers—not only controllers.
- [ ] No **Thread.sleep**, **Future.get/join**, or blocking I/O on event-loop threads.
- [ ] Does not mistake **Mono.just(blockingCall())**, **fromCallable**, or **defer** for automatic non-blocking offloading.
- [ ] Where blocking clients/drivers are unavoidable, **fromCallable + subscribeOn(boundedElastic)** sits at the exact boundary.
- [ ] Never places **publishOn** after a blocking source expecting it to offload that source.
- [ ] Worker/queue/concurrency limits and metrics exist when using `boundedElastic`.
- [ ] Reactive timeouts pair with driver/client timeouts; team understands cancellation does not guarantee stopping network blocking.
- [ ] Never calls manual **subscribe()** in controllers ignoring completion/errors; never acks Kafka before processing completes.
- [ ] Reactive transactions use compatible drivers, managers, and Reactor Context rather than assuming JDBC/JPA joins.
- [ ] Tests use **StepVerifier** for publisher semantics and virtual time where suitable, avoiding fixed sleeps.
- [ ] If using BlockHound, instrumentation/versions/JDK flags are managed in a controlled job/test JVM.
- [ ] `WebTestClient` tests HTTP contracts rather than serving as performance proof.
- [ ] Integration tests use R2DBC/PostgreSQL Testcontainers for real persistence with accurate migrations and connection URLs.
- [ ] Fixtures are isolated with deliberate setup/cleanup, never relying on leftover container state.
- [ ] Spring TestContext caching aligns with Testcontainers lifecycles; `@DirtiesContext` is not used to mask blocking.
- [ ] Messaging tests use a real broker/consumer where needed, bounded timeouts, and verified ack/error/idempotency behavior.
- [ ] Load/concurrency tests use defined workloads and metrics instead of brittle millisecond thresholds on shared CI runners.
- [ ] On incidents, collect thread dumps, traces, R2DBC/JDBC pool metrics, scheduler metrics, and correlation-keyed logs.
- [ ] Test reports state **exact achieved evidence** and limits regarding dependencies, threads, and environments.

**Takeaway:** returning **Mono/Flux** describes a reactive interface; **it does not guarantee the underlying code is non-blocking**. Trace I/O sources, schedulers, and subscription timing, catch places pinning event-loop threads, and fix them at the right boundary: prefer non-blocking **WebClient/R2DBC**, or offload legacy blocking carefully onto **controlled boundedElastic**. Combine signal checks via **StepVerifier**, real HTTP and PostgreSQL verification via **JUnit/Spring TestContext/Testcontainers**, blocking instrumentation, and concurrency observation so CI suites validate business correctness without masking operational risks.

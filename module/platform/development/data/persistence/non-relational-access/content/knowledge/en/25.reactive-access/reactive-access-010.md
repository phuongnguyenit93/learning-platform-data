# Testing Errors, Cancellation, and Completion in Streaming Data Processing

## 1. A Pipeline Returning the Right Data Is Not Necessarily Correct

A Java application uses reactive APIs to read MongoDB, Redis Streams, Neo4j, or adapt Cassandra data into a `Flux<T>` stream. Unit tests checking only the first three records often miss far more critical failures:

- The datastore fails after emitting 20 records: does the system **emit `onError`** or silently report success?
- A client cancels an HTTP request while scanning thousands of records: is the subscription **canceled** and are resources closed?
- The source finishes normally: does the pipeline emit **`onComplete` strictly once** and flush/checkpoint at the right time?
- A query times out after a write command was sent: does the application distinguish an **unknown commit outcome** from "not written"?
- Does a retry reopen a cursor from the start, inflating write counts or duplicating events?
- The consumer asks for only 1 record: does the adapter honor **backpressure/demand** or build an unbounded queue?
- A reactive transaction is canceled: does it close the session and roll back/abort per contract, or leave external side effects running?

Without testing **terminal signals**, **cancel paths**, **resource lifecycles**, and **side effects**, pipelines pass "happy path" tests yet leak connections, duplicate writes, and return truncated data during production failures.

The lesson **"Testing Errors, Cancellation, and Completion in Streaming Data Processing"** belongs to the **Asynchronous and Reactive** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module scope covers Java accessing document, key–value, wide-column, and graph NoSQL stores—MongoDB, Redis, Cassandra, Neo4j—while evaluating consistency, transactions, scaling, queries, and error handling. This lesson focuses on **proving behavior via tests** rather than merely wiring operators so code runs.

Learning objectives:

1. Read Reactive Streams sequences accurately: `onSubscribe`, `request(n)`, `onNext`, `onError`, `onComplete`, `cancel`.
2. Write tests verifying **success, errors, timeouts, cancellation, retries, and cleanup** with Reactor `StepVerifier`.
3. Use **virtual time** to verify timeouts/backoff without real-time waiting.
4. Use `TestPublisher` and `PublisherProbe` to drive and observe sources/fallbacks.
5. Test **backpressure**, memory bounds, and concurrency when querying many records.
6. Distinguish subscription cancellation from database rollback, and read errors from indeterminate write commit outcomes.
7. Test real data streams across MongoDB, Redis, Neo4j, and async Cassandra adapters per each driver's capabilities.
8. Design integration/fault-injection tests and pre-production correctness checklists.

## 2. Reactive Streams Semantics: Which Signals Are Terminal?

A `Publisher<T>` describes a data source; a `Subscriber<T>` receives a subscription and requests items via `request(n)`.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe
    P-->>S: onSubscribe(subscription)
    S->>P: request(2)
    P-->>S: onNext(item1)
    P-->>S: onNext(item2)
    S->>P: request(1)
    P-->>S: onNext(item3)
    P-->>S: onComplete()
```

Core rules:

- `onSubscribe` supplies a valid `Subscription` before `onNext`.
- `request(n)` with `n > 0` expresses downstream demand; a demand-compliant publisher never arbitrarily exceeds a subscriber's requested count.
- `onNext` emits a value; in Reactor, `null` cannot be emitted as a valid item.
- `onComplete` signals the source **finished successfully** and emits no further items.
- `onError(Throwable)` signals a **terminal failure** and cannot be followed by `onNext`/`onComplete` on the same subscription.
- `Subscription.cancel()` is a signal **from subscriber to upstream** asking to stop emissions—**not** a symmetric `onCancel` terminal event alongside `onError`/`onComplete` on the subscriber.

### 2.1. Three Terminations with Different Meanings

| Scenario | What Subscriber Sees | What Must Be Tested |
| --- | --- | --- |
| Normal completion | `onComplete` | All items emitted, success cleanup |
| Failure | `onError` | Never reports complete, error classification, error cleanup |
| Cancellation | `cancel()` from downstream | Upstream receives cancel / cancel cleanup; never assume completion |

With Reactor, `doFinally(SignalType)` observes `ON_COMPLETE`, `ON_ERROR`, or `CANCEL` as the chain terminates through that operator. Yet cancellation remains **best effort** for async work already dispatched to a database or network.

### 2.2. Do Not Treat `onComplete` as Proof Every Database Write Committed

In a read-only `Flux`, `onComplete` normally means the data source ended successfully per contract. In a multi-item write workflow, completion proves only that publishers finished per contract; if `onErrorContinue`, swallowed errors, or external side effects were present, records may still be missing or outcomes partial.

To guarantee transactional batches: enforce real transaction boundaries, commit acknowledgments, verify counters/responses, and implement idempotency/reconciliation.

### 2.3. Unbounded Streams May Never Emit `onComplete`

Redis Streams, change streams, and continuous subscriptions run indefinitely. Such a `Flux` may never complete in normal operation. For long-lived streams, **cancel, timeout, stop/shutdown, checkpoints, and cleanup** are the operational endings to verify.

Never write an integration test calling `verifyComplete()` on an intentionally never-ending source and hang forever.

## 3. Reactor `Mono`, `Flux`, and Subscription Lifecycle

- `Mono<T>` emits at most one item then completes, completes empty, or errors.
- `Flux<T>` emits 0..N items and may complete, error, or run long-term.
- Most publishers from `ReactiveMongoTemplate`, `ReactiveRedisTemplate`, and Reactor operators are **cold**: work starts upon subscription (with hot/shared exceptions).
- Each **subscribe** to a cold publisher can re-execute I/O or database commands.
- `block()`, `blockFirst()`, and `blockLast()` typically subscribe and block the thread; misuse can stall event loops or re-run I/O.

Example:

```java
Mono<Long> count = reactiveMongoTemplate
    .count(query, ProductDocument.class);

// No subscriber yet: normally no query sent.
count.subscribe(System.out::println);

// Subscribing again can send the query again.
count.subscribe(System.out::println);
```

### 3.1. Cold Does Not Mean Safe Write Replay

```java
Mono<UpdateResult> update = reactiveMongoTemplate.updateFirst(
    query, updateDefinition, ProductDocument.class
);

update.subscribe();
update.subscribe();
```

Two subscriptions can execute **two updates**. If the mutation is `$inc` or writes a new timestamp, effects repeat. Never design write APIs assuming "`Mono` holds at most one item so it updates only once system-wide."

### 3.2. Subscription Context and Threads Differ

A subscription can run on the current thread, event loop, or a scheduler. `publishOn` and `subscribeOn` shift execution locations per Reactor rules; they **never automatically** turn blocking JDBC/driver calls into non-blocking I/O.

Never run `Thread.sleep`, blocking filesystem I/O, or `client.syncOperation()` directly on the Netty event loop. When forced to bridge a blocking API, isolate onto `Schedulers.boundedElastic()`, cap concurrency, and treat it explicitly as blocking work.

## 4. What Actually Needs Testing in a NoSQL Pipeline?

Example pipeline:

```java
Flux<ProductView> stream =
    repository.findAllByTenantId(tenantId)
        .map(this::toView)
        .timeout(Duration.ofSeconds(5))
        .doFinally(this::recordTermination);
```

Do not test only:

```text
Expected: ProductView[1], ProductView[2]
```

Also verify:

| Aspect | What Must Be Proven |
| --- | --- |
| Data | Mapping, ordering, proper tenant filtering |
| Empty | Zero rows completes cleanly, distinct from error |
| Error | Proper exception/error class, not swallowed |
| Completion | Expected item count, no duplicate terminals |
| Cancellation | Upstream receives cancel, resources cleaned up |
| Backpressure | Bounded demand, no unintended unbounded requests |
| Timeout | Expired deadlines error/cancel upstream per contract |
| Retry | Retries only eligible errors, bounded attempts, no double effects |
| Side effects | Idempotent when publisher re-subscribes |
| Context | Trace/tenant/auth preserved across scheduler hops |
| Transaction | Commit/rollback/close at exact boundaries |
| Cursor/stream | No ack/checkpoint before downstream durable success |
| Observability | Separates COMPLETE/ERROR/CANCEL; never treats cancel as error |

### 4.1. Pick Test Types by Purpose

A unit test over `Flux.just` proves an operator chain, not that a MongoDB cursor is killed on the server upon cancel. A real MongoDB integration test proves connection/cursor behavior, not that HTTP cancellation propagates through proxies.

Combine:

1. **Operator unit tests** using Reactor Test.
2. **Adapter/contract tests** with fake publishers and probes.
3. **Integration tests** against real datastores and network/connection faults.
4. **End-to-end tests** verifying HTTP disconnects, message redeliveries, and side effects.

## 5. `StepVerifier`: Describing Expected Signal Sequences

To test Reactor, include `io.projectreactor:reactor-test` in test scope (version normally managed by Spring Boot's BOM).

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class FluxContractTest {

    @Test
    void completesAfterThreeValues() {
        Flux<String> ids = Flux.just("P-101", "P-102", "P-103");

        StepVerifier.create(ids)
            .expectNext("P-101", "P-102", "P-103")
            .verifyComplete();
    }

    @Test
    void emptyMonoCompletesWithoutValue() {
        StepVerifier.create(
                reactor.core.publisher.Mono.<String>empty()
            )
            .verifyComplete();
    }

    @Test
    void errorIsNotSuccessfulCompletion() {
        Flux<String> failed = Flux.concat(
            Flux.just("P-101"),
            Flux.error(new IllegalStateException("fetch failed"))
        );

        StepVerifier.create(failed)
            .expectNext("P-101")
            .expectErrorMatches(error ->
                error instanceof IllegalStateException &&
                error.getMessage().equals("fetch failed")
            )
            .verify();
    }
}
```

These tests verify exact semantics:

- Never `onComplete` after `onError`.
- A stream can emit valid data **before** emitting an error.
- `Mono.empty()` completes normally, not as an exception.

### 5.1. When to Use `assertNext` vs `expectNextMatches`

```java
StepVerifier.create(productService.findProducts("tenant-A"))
    .assertNext(product -> {
        assertEquals("tenant-A", product.tenantId());
        assertTrue(product.priceMinor() >= 0);
    })
    .expectNextMatches(product ->
        product.productId().startsWith("P-")
    )
    .verifyComplete();
```

`ProductView` here is an application-defined DTO. Use `assertNext` for multi-field assertions, and `expectNextMatches` for concise predicates.

### 5.2. Always Include a Terminal Expectation

```java
StepVerifier.create(source)
    .expectNextCount(5)
    .verifyComplete();
```

This asserts strictly 5 items followed by completion. If a 6th item appears, the test fails; if the source hangs without completing, the test waits up to its timeout.

Never call `expectNextCount(5).verify()` without a terminal/cancel expectation: the scenario is incomplete and may miss bugs.

### 5.3. Always Set Verification Timeouts on Untrusted Sources

```java
StepVerifier.create(source)
    .expectNextCount(3)
    .expectComplete()
    .verify(Duration.ofSeconds(3));
```

The test timeout should fit CI stability without letting tests hang indefinitely if a driver/server stalls. Tests using virtual time do not rely on long wall-clock waits.

## 6. Testing Cancellation with `thenCancel()`

An infinite stream:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void subscriberCanCancelInfiniteSource() {
    Flux<Long> events = Flux.interval(Duration.ofMillis(10));

    StepVerifier.create(events)
        .expectNext(0L, 1L, 2L)
        .thenCancel()
        .verify(Duration.ofSeconds(3));
}
```

`thenCancel()` makes the subscriber cancel after receiving expected items. Do not expect `verifyComplete()` because `Flux.interval` never completes on its own.

### 6.1. Verify Upstream Actually Received Cancel

```java
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Flux;

@Test
void cancellationIsPropagatedUpstream() {
    AtomicBoolean cancelled = new AtomicBoolean();

    Flux<Long> source = Flux.<Long>never()
        .doOnCancel(() -> cancelled.set(true));

    StepVerifier.create(source)
        .thenCancel()
        .verify();

    assertTrue(cancelled.get());
}
```

`Flux.never()` emits neither items nor terminal signals; `thenCancel` explicitly ends the test.

### 6.2. Cancel Does Not Mean Undoing Dispatched I/O

When an HTTP client disconnects, Reactor can cancel reactive Mongo queries, release cursors, or stop reading records per driver capabilities. For a write request already received by the server, **cancel is not proof of rollback**.

```text
T0: Java subscribes to write publisher
T1: Driver sends write command to database
T2: Client cancels HTTP request
T3: Server commits write operation
T4: Java no longer has a subscriber to receive ACK
```

Applications must use `operationId`/idempotency/reconciliation whenever mutations cannot be blindly replayed.

## 7. Observing `doOnCancel`, `doOnComplete`, and `doFinally`

`doOnCancel` observes cancellations; `doOnComplete` observes successful `Flux` completions; `doOnError` observes errors; `doFinally` runs at subscription end with `SignalType`.

```java
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

@Test
void distinguishesThreeTerminationPaths() {
    AtomicReference<SignalType> completed = new AtomicReference<>();
    AtomicReference<SignalType> failed = new AtomicReference<>();
    AtomicReference<SignalType> cancelled = new AtomicReference<>();

    StepVerifier.create(
        Flux.just(1, 2)
            .doFinally(completed::set)
    )
        .expectNext(1, 2)
        .verifyComplete();

    StepVerifier.create(
        Flux.<Integer>error(new IllegalArgumentException("bad"))
            .doFinally(failed::set)
    )
        .expectError(IllegalArgumentException.class)
        .verify();

    StepVerifier.create(
        Flux.<Integer>never()
            .doFinally(cancelled::set)
    )
        .thenCancel()
        .verify();

    assertEquals(SignalType.ON_COMPLETE, completed.get());
    assertEquals(SignalType.ON_ERROR, failed.get());
    assertEquals(SignalType.CANCEL, cancelled.get());
}
```

When `doFinally` sits downstream, its callback can run right after the terminal signal reaches `StepVerifier`; to avoid **outer test assertion races**, synchronize via `then(...)`, `PublisherProbe`, or bounded polling when needed. The snippet illustrates the three outcomes where `doFinally` runs during termination/cancellation. Production tests should avoid relying on uncontrolled scheduling.

### 7.1. `doOnTerminate` Does Not Replace `doFinally`

`doOnTerminate` observes completion/error terminations and lacks full cancellation semantics. If metrics instrument only `doOnTerminate`, HTTP disconnects may go unrecorded.

`doFinally` receives `SignalType.CANCEL` and fits recording duration/cleanup counters by outcome.

### 7.2. Difference Between Error and Cancel at the API

An HTTP client closing a connection causes the server to cancel the subscription, rather than emitting an `onError` business exception. If the app logs every cancel as "database failed," alerts become noisy. Distinguish user disconnects, deadlines, shutdowns, and upstream errors by context.

### 7.3. `doOnError` Is Not Error Recovery

```java
source.doOnError(error -> metrics.incrementFailure());
```

This is an **observational side effect**; it does not consume the exception. Errors keep flowing downstream. To recover, use `onErrorResume` or an explicit recovery operator and document semantics.

## 8. Testing `request(n)` and Backpressure

In Reactive Streams, subscribers govern consumption demand. `StepVerifier.create(publisher, 0)` starts with **zero items requested**.

```java
@Test
void emitsOnlyWhenRequested() {
    Flux<Integer> source = Flux.range(1, 5);

    StepVerifier.create(source, 0)
        .expectSubscription()
        .thenRequest(1)
        .expectNext(1)
        .thenRequest(2)
        .expectNext(2, 3)
        .thenRequest(2)
        .expectNext(4, 5)
        .verifyComplete();
}
```

This tests demand logic at the publisher boundary; it does not prove a real-world driver holds strictly N rows in network buffers. Drivers perform **fetches/batches/prefetching** even when downstream initially requests 1 item.

### 8.1. Backpressure Does Not Automatically Bound Every Buffer

`flatMap` has concurrency and prefetch; `publishOn` has queues; drivers have server-side cursors/buffers/round trips. A non-demand-respecting hot producer can trigger drops/buffering/overflow per adapter/operator policy.

Tests should measure:

- Requested demand.
- In-flight source requests.
- Queue depth / buffer counts.
- Memory growth under load.
- Total processed results with a slow downstream.
- Behavior when cancel/timeout hits mid-batch.

### 8.2. `limitRate` and `concatMap` Do Not Replace Storage Correctness

`limitRate(32)` shapes upstream Reactor demand; `concatMap` serializes inner publishers by emission. Both help manage load, **neither** guarantees transactions or idempotency on writes.

### 8.3. `flatMap` Can Reorder Items

```java
Flux<String> processed =
    source.flatMap(id -> asyncRead(id), 8);
```

This caps concurrency at 8, yet results can arrive out of input order. When business requires ordering by partition or source revision, use `concatMap` or `flatMapSequential` appropriately and still test **ordering across retries/processes**. A logical stream may be partitioned across a broker; single-JVM Reactor ordering does not provide global ordering across regions.

## 9. Testing Mid-Stream Errors: Partial Values + Terminal Error

A stream can emit 2 items and error on the third:

```java
import java.io.IOException;

@Test
void errorAfterPartialReadsIsVisible() {
    Flux<String> source = Flux.concat(
        Flux.just("A", "B"),
        Flux.error(new IOException("network broken"))
    );

    StepVerifier.create(source)
        .expectNext("A", "B")
        .expectErrorMatches(error ->
            error instanceof IOException &&
            error.getMessage().contains("network")
        )
        .verify();
}
```

Key insight: once the subscriber received `A` and `B`, **those two values cannot be recalled** just because `onError` follows. If downstream wrote A/B to Redis or sent emails, a stream-end error does not roll back earlier side effects.

### 9.1. Export Streams Need an `INCOMPLETE` Status

If a 1-million-record export job fails after record 900,000, never report `COMPLETED` simply because 900,000 values emitted. Report `PARTIAL`/`FAILED` and retain checkpoints to retry/resume per source cursor/CDC semantics.

### 9.2. Never Default to `onErrorResume(Mono.empty())` for All Errors

```java
// Anti-pattern: network errors disguised as "no result."
Mono<Product> product = repository.findById(id)
    .onErrorResume(error -> Mono.empty());
```

Here timeouts, denied access, and codec bugs all become `Mono.empty()`. The API can return 404 while the database is down. Fall back only when **policy permits a specific error class**, and never turn unknown write commits into "not written."

## 10. `onErrorResume`, `onErrorMap`, `onErrorReturn`: Intentional Recovery

| Operator | Effect | Misuse Risk |
| --- | --- | --- |
| `onErrorMap` | Translate exception type | Loses root cause if `cause` omitted |
| `onErrorResume` | Replace error with fallback publisher | Can mask missing data or serious outages |
| `onErrorReturn` | Emit fallback value and complete | Turns failure into fake "valid" result |
| `doOnError` | Observe, metrics/logs | Does not recover |
| `retryWhen` | Re-subscribe per policy | Repeats I/O/writes; can amplify failures |
| `onErrorComplete` | Turn error into completion | Dangerous for exports/audits |
| `onErrorContinue` | Skip certain operator errors per specific semantics | Hard to reason downstream; easily drops records |

### 10.1. Categorizing Adapter Errors

Example:

```java
public sealed interface DataAccessFailure
        permits ReadUnavailable, InvalidRequest, UncertainWrite {}

public record ReadUnavailable(Throwable cause)
        implements DataAccessFailure {}

public record InvalidRequest(String reason)
        implements DataAccessFailure {}

public record UncertainWrite(String operationId, Throwable cause)
        implements DataAccessFailure {}
```

A sealed domain failure interface works cleanly inside `Result<T, Failure>`, though it is **not directly** a `Throwable` for `onError`. For Reactor error signals, extend `RuntimeException` and preserve `cause` and idempotency metadata.

### 10.2. Test Mapping by Exception Class, Not Log Message Matching

```java
@Test
void validationErrorIsNotRetriedOrHidden() {
    Mono<String> source = Mono.error(
        new IllegalArgumentException("invalid identifier")
    );

    StepVerifier.create(
        source.onErrorMap(
            IllegalArgumentException.class,
            error -> new DomainValidationException(
                "INVALID_ID", error
            )
        )
    )
        .expectErrorMatches(error ->
            error instanceof DomainValidationException &&
            error.getCause() instanceof IllegalArgumentException
        )
        .verify();
}
```

`DomainValidationException` is a project-defined exception. Error mapping should keep causes and stable error codes rather than fragile message strings that change across driver versions or locales.

## 11. Testing Cancellation: Side Effects After Cancel Do Not Vanish Automatically

A subscription canceled after receiving 2 records:

```mermaid
sequenceDiagram
    participant HTTP as HTTP client
    participant API as Reactive API
    participant DB as NoSQL Driver
    HTTP->>API: GET /events/stream
    API->>DB: Subscribe/read cursor
    DB-->>API: event1, event2
    API-->>HTTP: event1, event2
    HTTP--xAPI: Disconnect
    API->>DB: Cancel subscription
    Note over DB: Driver attempts to stop fetch/close cursor
    Note over API: No normal onComplete
```

On **read-only** streams, cancel frees cursors/connections/resources. On **write** streams, cancel asks only to stop further work; dispatched or committed writes need dedicated verification.

### 11.1. `take(n)` Cancels Upstream While Completing Downstream

```java
Flux<Integer> firstTwo = Flux.range(1, 100).take(2);

StepVerifier.create(firstTwo)
    .expectNext(1, 2)
    .verifyComplete();
```

Downstream sees `onComplete` after 2 items, yet `take(2)` **cancels upstream** to stop the longer source. Hence source-layer metrics and API-layer metrics record different outcomes:

- Inner source: cancel.
- Outer publisher after `take`: complete.

There is no contradiction; test `doFinally` at the exact pipeline position you want to measure.

### 11.2. Stopping Fetches Differs from Closing Every Resource

Drivers may buffer/prefetch ahead, clean up asynchronously, or retain shared connection pools. Cancel does not mean sockets close immediately; keeping **connection pools alive** is normal. Tests should assert leases release and active cursors do not leak, rather than asserting TCP socket counts drop to zero.

## 12. `StepVerifier.withVirtualTime`: Testing Timeouts and Backoff Without Real Waiting

A pipeline delaying 30 seconds slows tests and flakes under real clocks:

```java
Mono<Long> delayed = Mono.delay(Duration.ofSeconds(30));
```

Reactor Test supports **virtual time**: substituting a test-controlled virtual clock for time schedulers.

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void virtualTimeAdvancesWithoutWaitingThirtySeconds() {
    StepVerifier.withVirtualTime(
            () -> Mono.delay(Duration.ofSeconds(30))
        )
        .expectSubscription()
        .expectNoEvent(Duration.ofSeconds(29))
        .thenAwait(Duration.ofSeconds(1))
        .expectNext(0L)
        .verifyComplete();
}
```

### 12.1. Why Must the Publisher Be Built Inside the Lambda?

`withVirtualTime` installs the virtual scheduler **before** calling the supplier. If a publisher or time-based operator was already constructed or captured a real scheduler outside the lambda, the virtual clock cannot control it.

```java
// ERROR-PRONE if delay/scheduler is captured before virtual time installs:
Mono<Long> source = Mono.delay(Duration.ofSeconds(30));
StepVerifier.withVirtualTime(() -> source);

// BETTER: construct time-based publishers lazily inside the supplier:
StepVerifier.withVirtualTime(
    () -> Mono.delay(Duration.ofSeconds(30))
);
```

### 12.2. Virtual Time Does Not Fast-Forward Real Databases

It controls `delay`, `timeout`, `retryWhen(Retry.backoff(...))`, and scheduling operators using compatible Reactor Schedulers. It **never speeds up** a MongoDB server, Redis network socket, or external embedding API running on wall-clock time.

To test database timeouts deterministically, use controllable fake publishers or adapter fault injection; real integration tests use real timeouts with dedicated deadlines and resource cleanup.

### 12.3. Avoid Test Deadlocks from Unadvanced Virtual Clocks

```java
StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofSeconds(1)).take(3)
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 2L)
    .verifyComplete();
```

If a test places `expectNext` before `thenAwait` when items emit only after 3 virtual seconds, the verifier waits without advancing the clock. That is an expectation ordering bug, not a Reactor bug.

## 13. Testing Timeouts: Is It an Error or an Implicit Cancel?

The `timeout` operator emits `TimeoutException` when the source misses the deadline and **cancels the upstream subscription** when timing out or switching to fallback.

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void timeoutCancelsUnresponsiveSource() {
    AtomicBoolean cancelled = new AtomicBoolean();

    StepVerifier.withVirtualTime(() -> {
        Mono<String> never = Mono.<String>never()
            .doOnCancel(() -> cancelled.set(true));

        return never.timeout(Duration.ofSeconds(10));
    })
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(10))
        .expectError(TimeoutException.class)
        .verify();

    assertTrue(cancelled.get());
}
```

**Observe both sides**:

- Downstream: `onError(TimeoutException)`.
- Upstream: receives `cancel` as the timeout operator abandons the old source.

Never conclude the database rolled back merely because the upstream subscription canceled.

### 13.1. Does `timeout` Reset per Signal or Enforce a Total Deadline?

On `Flux`, the `Duration` timeout overload measures idle gaps between signals, not automatically a **global deadline across all pages/jobs**. A stream emitting an item every 9 seconds never hits a 10-second idle timeout and can run forever.

If business requires a 30-second total export deadline, enforce it at the boundary using elapsed time, absolute deadlines, cancellation tokens, or supervisor logic. Never confuse **idle timeout** with **end-to-end deadline**.

### 13.2. HTTP Timeout Is Not Storage Command Timeout

You may have:

```text
Client HTTP timeout = 5s
Reactor service timeout = 4s
Driver socket timeout = 10s
Server operation timeout = 30s
```

If the app cancels at 4s yet the server commits the write at 7s, client-side outcome is unknown. Use idempotency/reconciliation on retries instead of treating timeouts as proof a command did not run.

## 14. Testing Retries: Count Subscriptions, Not Only Successful Items

`retryWhen` re-subscribes upstream on qualifying errors, so a cold source can re-run all I/O.

```java
import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;
import reactor.test.StepVerifier;

@Test
void retriesTwiceThenSucceedsUsingVirtualTime() {
    AtomicInteger subscriptions = new AtomicInteger();

    StepVerifier.withVirtualTime(() -> {
        Mono<String> flaky = Mono.defer(() -> {
            int attempt = subscriptions.incrementAndGet();
            if (attempt < 3) {
                return Mono.error(
                    new IOException("temporary failure")
                );
            }
            return Mono.just("ready");
        });

        return flaky.retryWhen(
            Retry.fixedDelay(2, Duration.ofSeconds(5))
                .filter(IOException.class::isInstance)
        );
    })
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(10))
        .expectNext("ready")
        .verifyComplete();

    assertEquals(3, subscriptions.get());
}
```

Two **retries** after the initial attempt equals up to three total subscriptions when exhausted. Never write "max retries=3" mistakenly thinking that means three total attempts.

### 14.1. Testing Non-Retryable Errors

```java
@Test
void validationFailureIsNotRetried() {
    AtomicInteger attempts = new AtomicInteger();

    Mono<String> source = Mono.defer(() -> {
        attempts.incrementAndGet();
        return Mono.error(
            new IllegalArgumentException("bad id")
        );
    });

    StepVerifier.create(
        source.retryWhen(
            Retry.max(5).filter(
                java.io.IOException.class::isInstance
            )
        )
    )
        .expectError(IllegalArgumentException.class)
        .verify();

    assertEquals(1, attempts.get());
}
```

Never retry validation, permission, schema mapping, or duplicate-key/conditional conflict errors as if they were network glitches.

### 14.2. Test Retry Exhaustion Explicitly

A source always failing under `Retry.max(2)` emits a Reactor-version-dependent "retries exhausted" wrapper exception. When the original cause must surface, configure `onRetryExhaustedThrow` or inspect the root cause; avoid tests hardcoding exact wrapper messages that change across releases.

### 14.3. Read Retries Differ from Write Retries

An idempotent `findById` read can retry on transient connection failures within consistency/deadline bounds. Redis `INCR`, MongoDB `$inc`, Cassandra counter updates, and Neo4j `CREATE` carry business side effects and must never blindly retry when ACKs can be lost.

**Retry tests must verify final storage state and `operationId`**, not merely that a `Mono` eventually emitted the right value.

## 15. Errors After Partial Emissions: Retries Can Replay Already-Read Items

A stream:

```java
Flux<String> source = Flux.concat(
    Flux.just("A", "B"),
    Flux.error(new IOException("connection lost"))
);
```

With `source.retry(1)`, a subscriber can see:

```text
A, B, A, B, onError
```

Because retry re-subscribes **from the start**, unaware downstream already processed A and B. This matters whenever reading many records or reopening cursors.

### 15.1. Example Test for Duplicate Emissions

```java
@Test
void retryingPartialFluxReplaysItsPrefix() {
    Flux<String> source = Flux.concat(
        Flux.just("A", "B"),
        Flux.error(new IOException("broken"))
    );

    StepVerifier.create(source.retry(1))
        .expectNext("A", "B", "A", "B")
        .expectError(IOException.class)
        .verify();
}
```

### 15.2. Never Use `distinct()` as a General Cure

`distinct()` retains all seen keys in memory for the entire stream; over millions of records it grows memory unboundedly. Nor does it undo side effects already committed to external sinks before replay.

To resume exports safely:

- Persist **cursors/checkpoints** matching source semantics.
- Make consumers idempotent by business key + revision.
- Persist checkpoints **after** durable sink acknowledgments.
- Reconcile when the source lacks stable snapshots.
- Configure max in-flight/backpressure limits.

### 15.3. Multi-Item Streams Are Not a Single Transaction

A `Flux` of 1 million writes connected via `concatMap` is not transactional. If item 900,001 fails, the prior 900,000 completed writes do not roll back automatically.

## 16. `TestPublisher`: Controlling When Items, Errors, and Completions Emit

`TestPublisher<T>` (from `reactor-test`) creates controllable test sources emitting `next`, `error`, and `complete` on demand.

```java
import reactor.test.publisher.TestPublisher;
import reactor.test.StepVerifier;
import reactor.core.publisher.Flux;

@Test
void handlesLateErrorAfterTwoItems() {
    TestPublisher<String> publisher = TestPublisher.create();
    Flux<String> source = publisher.flux();

    StepVerifier.create(source)
        .then(() -> publisher.next("E-1"))
        .expectNext("E-1")
        .then(() -> publisher.next("E-2"))
        .expectNext("E-2")
        .then(() -> publisher.error(
            new IllegalStateException("driver failed")
        ))
        .expectError(IllegalStateException.class)
        .verify();
}
```

This deterministically tests **signal sequences** without starting Redis or MongoDB; backend fault-injection tests remain separately required.

### 16.1. Test Normal Completion Too

```java
@Test
void handlesNormalCompletion() {
    TestPublisher<String> publisher = TestPublisher.create();

    StepVerifier.create(publisher.flux())
        .then(() -> publisher.next("A", "B"))
        .expectNext("A", "B")
        .then(publisher::complete)
        .verifyComplete();
}
```

### 16.2. `TestPublisher.createNoncompliant` Is for Deliberate Protocol Violations

Tests can create noncompliant publishers, e.g., emitting past demand or `null`. Never use a noncompliant publisher as an ordinary fake driver and blame production operators when handed contract-violating streams.

When deliberately testing resilience against broken Reactive Streams upstreams, document the exact violation type and expectation.

### 16.3. Hot Events Before Subscription May Be Missed

Never emit test events before `StepVerifier` subscribes and expect a non-replaying `TestPublisher` to deliver them. Use `then(...)` so subscription happens before emission.

## 17. `PublisherProbe`: Proving Fallback or Cleanup Branches Were Subscribed

`PublisherProbe` observes subscription, request, and cancel events without manually wiring multiple `AtomicBoolean`s.

```java
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.test.publisher.PublisherProbe;

@Test
void usesFallbackWhenPrimaryIsEmpty() {
    PublisherProbe<String> fallback =
        PublisherProbe.of(Mono.just("cache-miss-fallback"));

    Mono<String> result = Mono.<String>empty()
        .switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
        .expectNext("cache-miss-fallback")
        .verifyComplete();

    fallback.assertWasSubscribed();
    fallback.assertWasRequested();
    fallback.assertWasNotCancelled();
}
```

### 17.1. Distinguish Empty from Error

`switchIfEmpty` runs only when upstream **completes empty**, never rescuing errors. When primary emits `onError`, fallback is not subscribed unless `onErrorResume` handles it.

```java
@Test
void doesNotTreatFailureAsCacheMiss() {
    PublisherProbe<String> fallback =
        PublisherProbe.of(Mono.just("fake value"));

    Mono<String> result = Mono.<String>error(
        new IllegalStateException("database down")
    ).switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
        .expectError(IllegalStateException.class)
        .verify();

    fallback.assertWasNotSubscribed();
}
```

When MongoDB is the source of truth and Redis is a cache, never turn a MongoDB timeout into a cache miss serving stale fallback if the API demands fresh authoritative data without a degradation policy.

### 17.2. Probes Can Verify Cancellation Branches

`PublisherProbe.of(Flux.never())` with `probe.flux()` and `StepVerifier.thenCancel` can verify `assertWasCancelled()`. When operators like `take(n)` sit in the pipeline, place the probe on the exact side you intend to observe.

## 18. `Flux.usingWhen` and `Mono.usingWhen`: Async Resource Lifecycles

A query stream may hold:

- MongoDB client sessions / driver cursors.
- Neo4j reactive sessions / transactions.
- Redis stream subscriptions / connection leases.
- File/socket handles.
- Temporary staging resources.
- Spring transaction resources.

When cleanup is **async** (returning a `Publisher`), `try-with-resources` around **creating** the `Flux` runs too early: the publisher runs only at subscribe time.

`usingWhen` ties resource lifetime to subscription:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class CursorLease {
    final AtomicBoolean closed = new AtomicBoolean();

    Mono<Void> closeAsync() {
        return Mono.fromRunnable(
            () -> closed.set(true)
        );
    }
}

Flux<String> withManagedLease(CursorLease lease) {
    return Flux.usingWhen(
        Mono.just(lease),                // resource supplier
        cursor -> Flux.just("A", "B"),   // work publisher
        CursorLease::closeAsync          // async complete cleanup
    );
}
```

### 18.1. Three Distinct Cleanup Paths

Full overload:

```java
Flux.usingWhen(
    resourcePublisher,
    resource -> queryPublisher(resource),
    resource -> closeAfterComplete(resource),
    (resource, error) -> closeAfterError(resource, error),
    resource -> closeAfterCancel(resource)
);
```

This is **pseudocode** since project functions supply resources/queries/cleanup, yet the semantics are clear:

- `asyncComplete`: cleanup when work completes.
- `asyncError`: cleanup when work fails.
- `asyncCancel`: cleanup when downstream cancels.

Never wire only success cleanup and forget cancel/error paths on complex resources. Short overloads reuse one cleanup across paths per contract; for transactions, keep commit, abort, and cancel distinct.

### 18.2. Testing Cleanup on Completion

```java
@Test
void closesLeaseAfterSuccessfulFlux() {
    CursorLease lease = new CursorLease();

    StepVerifier.create(withManagedLease(lease))
        .expectNext("A", "B")
        .verifyComplete();

    assertTrue(lease.closed.get());
}
```

In `usingWhen`, async cleanup completion is part of the lifecycle; if cleanup errors, terminal behavior shifts, so test cleanup failures too.

### 18.3. Testing Cleanup on Cancel

```java
@Test
void closesLeaseOnCancel() {
    CursorLease lease = new CursorLease();

    Flux<String> stream = Flux.usingWhen(
        Mono.just(lease),
        cursor -> Flux.<String>never(),
        CursorLease::closeAsync,
        (cursor, error) -> cursor.closeAsync(),
        CursorLease::closeAsync
    );

    StepVerifier.create(stream)
        .thenCancel()
        .verify();

    assertTrue(lease.closed.get());
}
```

If cleanup runs asynchronously on another thread/scheduler, assertions may need synchronization or bounded awaits rather than assuming synchronous timing. The goal is proving the **cleanup path was subscribed and completed**, not merely creating an unsubscribed `Mono`.

### 18.4. For Transactions, Cleanup Is Not Always Just `close()`

Transactions need rules:

- Work completes successfully → commit.
- Work errors → rollback/abort.
- Downstream cancels → abort/close per supported contract.
- Commit/rollback error → classify outcome; never swallow.
- Session close → release lease; never treat as proof a business write did not commit.

Never reuse the same `closeAsync` across all three branches when commit and abort differ.

## 19. Testing Cleanup Failures: Never Mask the Root Cause

A resource query emits `IOException("read failed")`, and closing also fails. Under `usingWhen`, Reactor applies version-specific exception propagation rules and may attach suppressed/cause exceptions.

Tests must:

1. Preserve the root failure wherever possible.
2. Separate read failures from resource-release failures.
3. Ensure telemetry never treats a cleanup failure as completed source work.
4. Never swallow `abort`/`commit` failures and report API success.
5. Measure resource leaks when cleanup fails.

Example domain outcome:

```java
public enum StreamOutcome {
    COMPLETED,
    ERRORED,
    CANCELLED,
    UNKNOWN_COMMIT
}
```

`UNKNOWN_COMMIT` is an application-level business state for writes lacking final acknowledgment—**not a fourth Reactive Streams signal**. Represent it via exceptions, result records, or operation-status APIs.

## 20. Using `doOnDiscard` When Operators Drop Resource-Backed Items

Some pipelines carry releasable objects (such as Netty `ByteBuf` or resource-backed payloads). `filter`, `take`, and prefetch/cancel can **discard** items. Reactor offers `doOnDiscard(Class, Consumer)` to clean up discarded elements where supported.

```java
Flux<BufferHolder> filtered = source
    .filter(holder -> holder.isRelevant())
    .doOnDiscard(
        BufferHolder.class,
        BufferHolder::release
    );
```

`BufferHolder` is a project type with `release()`. Never treat `doOnDiscard` as a general rollback or close mechanism: verify operator support and ensure cleanup functions are safe/idempotent.

### 20.1. Never Double-Release

An object might be both discarded and processed downstream depending on reference counting/implementation. For reference-counted resources, enforce clear ownership so only the owner releases. Test leaks with real adapters and environments rather than counter mocks alone.

### 20.2. Ordinary Data Objects Need No Discard Cleanup

`String`s, immutable DTOs, and normal domain records need no `doOnDiscard` to "free memory"; the GC handles them. This operator targets items holding **off-heap or closeable resources**.

## 21. When a Producer Outpaces the Consumer: Test Bounded Concurrency

Suppose each event triggers a MongoDB write:

```java
Flux<Void> writes = events.flatMap(
    event -> writeOne(event),
    8 // concurrency cap
);
```

`flatMap` runs inner subscriptions up to the configured concurrency limit, yet total memory still depends on prefetch, event sizes, driver buffers, and source behavior.

### 21.1. Testing In-Flight Write Counts

Conceptual test with a fake async writer:

```text
Given: 100 events
When: flatMap(writeOne, concurrency=4)
And: each writeOne completes only when triggered by the test

Assert:
  active writes <= 4
  when one write finishes, the next event begins
  cancel stops upstream requests and frees pending resources
```

Unit tests can use `Sinks.One<Void>` per write and `AtomicInteger` to stay deterministic. Avoid `Thread.sleep` timing checks when publishers can be driven directly.

### 21.2. `flatMap` Does Not Preserve Order

When writes for the **same aggregate ID** must stay in source revision order, use key-partitioned serial processing, or controlled `concatMap`/`groupBy` (remembering `groupBy` risks unbounded groups/queues on unbounded keys). Without sink revision guards, parallelizing lets rev42 arrive after rev43 and regress data.

### 21.3. Backpressure Does Not Prevent Hot Keys

A single database key taking thousands of writes/second stays a hot key even if Java caps `concurrency=8`. Use appropriate data modeling, sharding, CAS, or serialization, and measure p99 and retry budgets.

## 22. Context Propagation: Traces, Tenants, and Reactive Transaction Contexts

In reactive code, never assume a `ThreadLocal` holding tenant, trace ID, or transaction context stays valid across scheduler/thread shifts.

Reactor attaches `Context` per **subscription**, and Spring integrates security/transaction contexts accordingly.

```java
import reactor.core.publisher.Mono;

Mono<String> currentTenant = Mono.deferContextual(ctx ->
    Mono.just(ctx.get("tenantId"))
);

StepVerifier.create(
    currentTenant.contextWrite(ctx ->
        ctx.put("tenantId", "tenant-A")
    )
)
    .expectNext("tenant-A")
    .verifyComplete();
```

### 22.1. Never Store Tenants in Mutable Global Fields

```java
// Anti-pattern:
static String currentTenant;
```

Two concurrent subscribers overwrite each other and leak cross-tenant data. Derive identity/tenant from trusted request principals/reactive security contexts and pass explicitly into query filters.

### 22.2. `Context` Does Not Turn Pipelines into Transactions

`Context` carries subscription metadata; it **does not commit or roll back databases**. Reactive transactions require `ReactiveTransactionManager`/`TransactionalOperator` or driver transaction boundaries.

### 22.3. Testing Tenant Propagation Across Operators

```java
@Test
void keepsTenantAcrossReactiveOperators() {
    Mono<String> route = Mono.deferContextual(ctx ->
        Mono.just(ctx.get("tenantId"))
    ).flatMap(tenant ->
        Mono.just("route:" + tenant)
    );

    StepVerifier.create(
        route.contextWrite(c -> c.put("tenantId", "tenant-A"))
    )
        .expectNext("route:tenant-A")
        .verifyComplete();
}
```

Adding `publishOn` tests catches code wrongly relying on `ThreadLocal`, though context propagation must always be verified against your actual Reactor/Spring release.

## 23. Spring Data MongoDB Reactive: Testing Cursors, Errors, and Cancellation

Spring Data MongoDB offers `ReactiveMongoTemplate` and reactive repositories. Typical read flow:

```java
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import reactor.core.publisher.Flux;

public final class MongoProductReader {
    private final ReactiveMongoTemplate template;

    public MongoProductReader(ReactiveMongoTemplate template) {
        this.template = template;
    }

    public Flux<ProductDocument> byTenant(String tenantId) {
        Query query = Query.query(
            Criteria.where("tenantId").is(tenantId)
        );

        return template.find(
            query,
            ProductDocument.class
        );
    }
}
```

`ProductDocument` is a project entity. Contract tests must verify the tenant filter enters the actual query and Tenant B's records never leak to Tenant A.

### 23.1. Testing Errors After Some Documents Emitted

A fake Mongo adapter might return:

```java
Flux<ProductDocument> fake = Flux.concat(
    Flux.just(doc1, doc2),
    Flux.error(new TransientMongoReadException("cursor lost"))
);
```

`TransientMongoReadException` is a fake test exception, not a claim of an official MongoDB driver class name. Verify:

- `doc1` and `doc2` emitted properly.
- `onError` is preserved without false completion.
- Page 3 is not checkpointed before downstream succeeds.
- If retried, source revision/keyset cursors prevent duplicating side effects.

### 23.2. Testing Real Query Cancellation in Integration Tests

Running a MongoDB replica set in a test environment:

1. Seed enough documents to span multiple batches/cursor fetches.
2. Create a `Flux` via `ReactiveMongoTemplate.find` with an explicit filter/query.
3. Subscribe, request a few items, and cancel.
4. Inspect driver command monitoring, session/cursor lifecycles, and active cursor counts per driver version.
5. Verify no query/cursor stays open **beyond a reasonable cleanup window**.
6. Measure memory and connection pools without expecting every socket to close since pools remain pooled.

Avoid assuming "client cancel kills server queries in strictly 1 ms." Database/network cancellation is asynchronous with bounded delays.

### 23.3. Reactive MongoDB Cursors Are Not Store-Wide Snapshots

A `Flux` can iterate batches while concurrent writes occur. Depending on read concern and query strategy, concurrent mutations affect results; cursors/Reactive Streams do not automatically provide database-wide transactional snapshots.

When snapshot consistency is needed, configure MongoDB sessions/read concerns/transactions matching your deployment and keep transaction lifetimes bounded. Never use Reactor `cache()` or `collectList()` as source snapshot guarantees.

## 24. Reactive MongoDB Transactions: Complete, Error, and Cancel Differ

A reactive MongoDB transaction uses `ReactiveMongoTransactionManager` and Spring's `TransactionalOperator` when properly configured.

Conceptual example:

```java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

public Mono<OrderResult> createOrder(
    OrderCommand cmd,
    TransactionalOperator txOperator
) {
    Mono<OrderResult> work = orderRepository
        .save(toOrderDocument(cmd))
        .flatMap(saved ->
            auditRepository.save(toAudit(saved))
                .thenReturn(toResult(saved))
        );

    return txOperator.transactional(work);
}
```

`OrderResult`, repositories, and mappers are project dependencies. Both writes chain **sequentially** via `flatMap` after the first `Mono` emits, unlike concurrent execution. Actual transactional support depends on `ReactiveMongoTransactionManager`, replica-set/sharded topology, and proper context configuration.

### 24.1. Never Use Concurrent `flatMap` for Multiple Statements in One Mongo Transaction

Spring Data MongoDB documentation notes the driver requires **operations inside a transaction to be serialized**. Running a `Flux` of 100 mutations via:

```java
events.flatMap(event -> writeInSameTransaction(event), 16)
```

can trigger client-session/transaction races. When sharing a Mongo transaction, use `concatMap` or sequential composition matching the contract, bounding write counts to transaction resource budgets.

```java
events.concatMap(event ->
    mongoTemplate.insert(toAudit(event))
);
```

This shows the operator only; wrap the **entire** flow in `TransactionalOperator` or the exact transaction scope, as `concatMap` itself creates no transaction.

### 24.2. Testing Rollback on Error Against a Real Database

```text
1. Start a MongoDB replica set test environment
2. Inside one reactive transaction:
   - insert Order ORD-701
   - insert Audit with a deliberately conflicting unique key
3. Expect onError (domain or duplicate key)
4. Query outside the transaction:
   - Order ORD-701 must not exist
   - Duplicate Audit must not exist
5. Verify session/resource cleanup
```

Never mock `TransactionalOperator` alone and claim storage rollback; verify final state in a replica set.

### 24.3. Testing Cancellation Inside a Transaction

```text
Given: transaction work publisher starts a write
When: downstream cancels before the transaction commits
Then: transaction manager/driver follows configured
      cancellation cleanup/abort semantics
And: no application code claims the write committed
But: if commit was sent before cancellation,
     client may observe an UNKNOWN outcome
```

Inject faults before RUN, after RUN, before COMMIT, and after COMMIT before ACK. Canceling before subscription even begins **proves nothing** about outcomes for already-sent commands.

### 24.4. `@Transactional` Requires a Reactive Transaction Manager

`@Transactional` on a `Mono`-returning method works via Spring's reactive transaction mechanism only when a matching reactive manager is registered; never treat synchronous `PlatformTransactionManager` or thread-local transaction contexts as covering reactive chains.

In particular, **a MongoDB transaction never covers Redis, Cassandra, or Neo4j** even when joined in one `flatMap`.

## 25. MongoDB Change Streams: Canceling the Stream Is Not an Event-Processing ACK

MongoDB change streams emit change events with resume tokens on suitable deployments. An application might wire:

```text
MongoDB source -> change stream -> Flux -> projection updater -> vector index
```

If the subscription cancels after reading event E yet before persisting the projection/checkpoint ACK, the application may reprocess E on restart. That is **at-least-once workflow processing**, not a bug.

### 25.1. Wrong Checkpointing Causes Data Loss

Anti-pattern:

```text
Read event E42
Save resumeToken(E42)
Write projection(E42)  <-- fails
Restart after E42
E42 is skipped
```

Right approach:

```text
Read E42
Apply projection with operationId/revision
Wait for durable acknowledgment
Persist resumeToken(E42)
```

If the projection succeeds while checkpointing fails, retry replays E42; the sink must be idempotent.

### 25.2. Testing Insert/Update/Delete/Redelivery

- Start the change stream from a known token.
- Insert a document and assert the event.
- Update the document and check `sourceRevision`.
- Delete the document and verify tombstone propagation.
- Drop connection/cancel before checkpointing.
- Restart from the last durable resume token.
- Confirm zero lost events, no resurrected deleted documents, and no stale revision regressions.

### 25.3. Stream Retention Can Break Resumption

Resume tokens depend on oplog/change-stream retention and server behavior. If a job stays down too long, the token may expire. Test runbooks must handle **rebuild/reconciliation** instead of blindly restarting from "now" and claiming full coverage.

## 26. Reactive Redis: Cache Operations and Streams Have Different Failure Models

Redis may serve as cache, rate limiter, counter, or Redis Streams. Java reactive APIs come from:

- Spring Data Redis `ReactiveRedisTemplate`.
- Lettuce async/reactive APIs.
- Controlled bridges from Java `CompletionStage`/publishers.

### 26.1. Cache `GET`: Empty Differs from Unavailable

```java
Mono<String> cached = reactiveRedisTemplate.opsForValue()
    .get("product:P-101");
```

When a key is absent, matching APIs emit an empty publisher. When Redis is down or times out, downstream must see an error per contract, **not silently assume a cache miss**.

Test matrix:

| Redis Result | Application Expectation |
| --- | --- |
| Key has value | Returns value |
| Key absent | `Mono.empty()` / proper fallback |
| Socket timeout | Permitted error/fallback and metrics |
| Codec decode error | Data corruption/adapter error |
| Request cancel | Upstream/context cleanup |
| Concurrent `SET`/`DEL` | Never assume atomic reads with writers in another store |

### 26.2. Reactive Redis `INCR` Must Not Blindly Retry

```text
INCR rate:user-701
Server increments counter
Client times out before ACK
Application retries INCR
Counter increments twice
```

Wrapping `INCR` in `Mono` does not make it idempotent. When an event ID must be counted strictly once, design dedup keys, Lua scripts, or transactional commands per Redis semantics, with retention windows and bounded retries.

### 26.3. Redis Streams: `READ` Does Not Mean Processed

A consumer group typically runs:

```mermaid
sequenceDiagram
    participant R as Redis Stream
    participant C as Java Reactive Consumer
    participant D as Downstream DB
    R-->>C: XREADGROUP message E42
    C->>D: Apply E42
    D-->>C: Durable success
    C->>R: XACK E42
```

`XACK` should run **after** the downstream side effect is durable, unless business specifies otherwise. If canceled after receiving E42 yet before processing, the message remains in the pending entries list for recovery claiming/retrying per Redis Streams contracts.

### 26.4. Testing Cancellation and Pending Messages

```text
Given Redis stream and group containing E42
When consumer receives E42 and stalls before sink commit
And subscription is canceled / pod stops
Then E42 must not be marked acknowledged
When recovery consumer claims pending E42
Then E42 is processed idempotently and acknowledged
```

Tests checking only `Flux.doFinally(CANCEL)` without inspecting Redis pending/ACK state fail to prove the workflow.

### 26.5. Redis Pub/Sub Is Not Durable Like Redis Streams

Pub/Sub normally carries fire-and-forget semantics for online subscribers, not a replayable event log. A reactive Pub/Sub `Flux` canceled during downtime loses messages while unsubscribed, lacking consumer-group recovery.

Never build guaranteed delivery over `subscribe(channel)` and claim zero loss for mandatory messages.

## 27. Neo4j Java Driver Reactive: Transaction Callbacks Can Re-Emit Values

Modern Neo4j Java Drivers split into two reactive packages:

- `org.neo4j.driver.reactivestreams` uses `org.reactivestreams.Publisher`, integrating directly with Reactor.
- `org.neo4j.driver.reactive` uses Java `Flow.Publisher`.

Never mix the two publisher types directly into `Flux.from(...)` without a proper adapter. Check your **driver version**; older APIs like `RxSession` were changed or removed in newer generations.

### 27.1. Reactive Streams Example and Session Cleanup

Following modern Neo4j Java Driver API conventions:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.reactivestreams.ReactiveSession;
import org.neo4j.driver.reactivestreams.ReactiveResult;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<String> followedProducts(
    Driver driver,
    String userId
) {
    return Flux.usingWhen(
        Mono.fromSupplier(() ->
            driver.session(
                ReactiveSession.class,
                SessionConfig.forDatabase("neo4j")
            )
        ),
        session -> Flux.from(
            session.executeRead(tx ->
                Mono.fromDirect(tx.run(
                    """
                    MATCH (u:User {userId: $id})-[:FOLLOWS]->(p:Product)
                    RETURN p.productId AS id
                    """,
                    java.util.Map.of("id", userId)
                )).flatMapMany(ReactiveResult::records)
            )
        ).map(record -> record.get("id").asString()),
        ReactiveSession::close
    );
}
```

**Important:** this is an API/typing skeleton demonstrating session lifecycle. Neo4j reactive transactions vary in overloads and return types across versions; verify converting `executeRead(... Publisher<T>)` to Reactor `Mono`/`Flux` by building against your exact dependency. Here you may simplify by having the transaction callback return `Flux<Record>` and calling `Flux.from(session.executeRead(...))` per driver contract; never let a lazy `ReactiveResult` escape transaction scope.

### 27.2. Managed Retries Can Re-Emit Previously Streamed Records

Neo4j Java Driver documentation notes that when a managed reactive transaction retries its callback, the resulting publisher may re-emit **values already emitted prior to failure**. Example:

```text
Attempt #1:
  onNext(A), onNext(B), transient failure

Attempt #2:
  onNext(A), onNext(B), onNext(C), onComplete

Subscriber may observe:
  A, B, A, B, C, complete
```

This is vital for export/projection pipelines. Never assume transaction-callback retries emit only post-commit without duplicate values. Test per driver/engine and make downstream sinks deduplicated/idempotent if emissions drive side effects.

### 27.3. Testing Neo4j Read Queries + Cancellation

- Use an appropriate test cluster/instance.
- Open a reactive session, run `executeRead`, and produce plenty of records.
- Request a subset, then cancel.
- Verify session cleanup and active transaction/connection counts.
- Never retain `ReactiveResult` after closing the transaction/session.
- Never share one session across concurrent transactions.
- Verify read routing/bookmarks in clusters requiring causal reads.

### 27.4. Testing Neo4j Writes + Error/`UNKNOWN`

`executeWrite` can retry transient errors. Callbacks must never publish to Kafka or send emails outside Neo4j non-idempotently. If the connection drops before commit ACK, the client cannot know the outcome; use `operationId`/constraints/ledgers and reconciliation.

## 28. Cassandra: Async APIs Are Not Automatically Reactive Streams

Cassandra Java Driver 4.x primarily exposes sync/async APIs, such as `CqlSession.executeAsync(BoundStatement)` returning `CompletionStage<AsyncResultSet>`. Wrapping it in `Mono` does not automatically make it a demand-aware Reactive Streams publisher.

Bridge example for one async query:

```java
import reactor.core.publisher.Mono;

public Mono<AsyncResultSet> readPage(
    CqlSession session,
    BoundStatement statement
) {
    return Mono.defer(() ->
        Mono.fromCompletionStage(
            session.executeAsync(statement)
        )
    );
}
```

Here `AsyncResultSet`, `BoundStatement`, and `CqlSession` come from `com.datastax.oss.driver.api.core...` in Java Driver 4.x. Use `Mono.defer` so each subscription intentionally creates a new async call, with explicit retry/resubscription policies.

### 28.1. `CompletionStage` to `Mono` Has No Server-Side Backpressure

A `Mono` returns **one page/response**. The driver may already have dispatched the request and received a page per paging/fetch configuration regardless of downstream progress. To read multiple pages demand-awarely, build a page-by-page `Flux` adapter capping in-flight fetches and calling `fetchNextPage()` only when needed.

### 28.2. Never Call `fetchNextPage` Unboundedly and `collectList`

```java
// Anti-pattern pseudocode:
while (hasMore) {
    pages.add(fetchNextPageAsync());
}
return Flux.fromIterable(pages).flatMap(Mono::fromFuture);
```

This spikes concurrent requests and memory. Chain page fetches sequentially or boundedly, processing rows before requesting the next page when downstream/sink is ready.

### 28.3. Testing Paging Cancellation

```text
Given a Cassandra query with 100 pages
And the adapter fetches one page at a time

When subscriber requests 10 rows then cancels:
  - adapter must not eagerly fetch all 100 pages
  - no new fetchNextPage after cancellation
  - existing in-flight fetch may still complete
  - session/pool remains healthy and reusable
```

Never assert "the server definitely rolled back the SELECT" since `SELECT` is not an SQL write transaction; cancellation bounds load and client resources.

### 28.4. Cassandra Write Results Do Not Share Mongo Transaction Semantics

Ordinary CQL `UPDATE`s have upsert semantics, LWTs use `[applied]` and consistency levels, and async writes can time out after mutations applied. Reactor bridges must preserve `APPLIED / NOT_APPLIED / UNKNOWN` outcomes rather than collapsing exceptional completions into `Mono.empty()`.

## 29. Per-Store Error Classification: Test One Common Contract with Store-Specific Evidence

| Store / Operation | Evidenced Error | Unknown Case | Approach |
| --- | --- | --- | --- |
| MongoDB read | Codec/validation/permission error | Network read timeout | Never fake `NotFound` |
| MongoDB `$inc` | Duplicate key can be clear | ACK lost after update | `operationId`/transaction/outbox |
| Redis `GET` | Absent key vs Redis error | Read socket timeout | Budgeted read retry |
| Redis `INCR` | Script returns valid value | ACK lost after increment | Dedup/atomic script by ID |
| Redis Streams | Pending/ACK state | Processed yet `XACK` lost | Idempotent consumer |
| Cassandra LWT | `[applied]=false` | CAS commit ACK lost | Ledger/read reconciliation |
| Cassandra counter | Invalid statement | Lost ACK after counter increment | Never blindly retry |
| Neo4j read | Invalid/forbidden Cypher | Connection/routing timeout | Suitable managed retry |
| Neo4j write | Evidenced constraint conflict | Commit ACK lost | Business key/`operationId` |
| Search/vector index writes | Version/schema rejection | Upsert ACK lost | Idempotent point IDs / revision fences |

No universal `onErrorResume -> retry 3 times` fits every driver. Source metadata, idempotency, and business invariants drive policy.

### 29.1. Does the Exception Adapter Preserve Source Context?

```text
Input: driver timeout after send
Output: UncertainWrite(operationId, sourceCause)

Must never become:
  -> NotFound
  -> Applied=false as if certain
  -> Success despite missing ACK
```

### 29.2. Error Classifiers Must Be Verified per Driver Version

Neo4j exposes error codes/GQL statuses, MongoDB exposes labels/driver exceptions, Redis Lettuce exposes timeout/connection errors, and Cassandra exposes timeout/unavailable exception types. Never match fragile error message strings; test against the real driver version and re-verify on upgrades.

## 30. Testing Write Streams: Cancel, Retry, and `operationId`

A workflow writing events to MongoDB:

```java
Flux<WriteReceipt> results = events.concatMap(
    event -> writeIdempotently(event)
);
```

`writeIdempotently` must ensure a stable `operationId` and storage-appropriate semantics. `concatMap` preserves order inside one subscription, yet does not solve exactly-once across pods or crashes.

### 30.1. Four Scenarios to Test Separately

1. **Cancel before subscribe:** zero database commands issued.
2. **Cancel after send yet before ACK:** possibly `UNKNOWN`, must reconcile.
3. **Error after ACK yet before checkpoint:** retry duplicates the event; sink must not double-apply.
4. **Error before send:** safe to retry given proof of no effect and remaining budget.

### 30.2. Testing Post-Commit Fault Injection

```text
Client sends op-701
Database applies write op-701
Proxy drops response
Publisher emits timeout
Application checks operation ledger
Application returns ALREADY_APPLIED/APPLIED upon evidence
Final business state reflects strictly one intent
```

Never mock `Mono.error(...)` from the very start and consider it sufficient, as that never tests whether the server committed.

### 30.3. Idempotency and Cold Publishers

`Mono.defer(() -> write(opId))` re-runs the write on retry/resubscribe. That is intentional when the command is idempotent; otherwise it causes double-writes. Never hide `UUID.randomUUID()` **inside** a defer/retry callback when the ID represents one stable business intent.

## 31. Subscription Sharing, Hot Publishers, and `cache()`/`share()`

A test may run a publisher **twice** to prove cold subscriptions issue two I/Os. With `cache()`, `share()`, or `publish().refCount()`, semantics change:

- `cache()` replays prior data/terminal signals, retaining them in memory per configuration.
- `share()` turns the source hot/shared per operator semantics and subscription timing.
- `refCount` connects/disconnects upstream based on subscriber count.
- Canceling one subscriber on a hot/shared source **does not necessarily cancel** upstream while other subscribers remain.

### 31.1. Never Use `cache()` as Write Idempotency

```java
Mono<Receipt> writeMono = createOrder().cache();
```

Within one JVM and the same `Mono` object, `cache` shares/replays the result, yet:

- Pod restarts wipe the cache.
- Other instances do not share the cache.
- Network timeouts/unknown commits remain unresolved.
- Cached errors can replay depending on operator semantics.
- No durable operation ledger exists.

Reactor `cache` is a performance/sharing tool, **not an exactly-once distributed transaction**.

### 31.2. Testing Cancellation with Two Subscribers

```text
Subscriber A subscribes
Subscriber B subscribes
A cancels
B remains active

Expected:
  A stops receiving
  shared upstream stays alive for B
  resource cleanup runs when sharing policy releases it
```

Never write a test asserting "A canceling must close the singleton Mongo driver" and treat B staying connected as a driver leak.

## 32. Testing WebFlux/SSE: Client Disconnect Differs from Complete

An HTTP endpoint may return:

```java
@GetMapping(
    path = "/events",
    produces = MediaType.TEXT_EVENT_STREAM_VALUE
)
public Flux<ServerSentEvent<EventView>> events(
    Authentication authentication
) {
    String tenantId = verifiedTenant(authentication);

    return eventService.tail(tenantId)
        .map(event ->
            ServerSentEvent.<EventView>builder()
                .id(event.eventId())
                .data(event)
                .build()
        );
}
```

`EventView`, `eventService`, and `verifiedTenant` belong to the application. Test:

- HTTP streaming emits accurate event IDs and tenant-scoped events.
- Response stays open long-term without expecting `onComplete`.
- Client disconnects propagate cancellation to the subscription per WebFlux/server contract.
- Redis/Mongo/Neo4j connections never leak.
- Event ID/resume semantics match the source; never blindly use the last SSE event ID as a database checkpoint without clear mapping.
- When storage errors after several SSE events, the connection closes/errors cleanly so clients retry per protocol.
- Never ACK messages merely for serializing SSE events if business requires client receipt/processing; SSE delivery is not a durable delivery guarantee.

### 32.1. HTTP-Layer Tests Do Not Replace Unit `StepVerifier`

`WebTestClient` tests reactive WebFlux endpoints and streams. For real network disconnects, an integration test can open an HTTP connection, read N events, and close it to observe upstream cancellation. Verify proxy/load-balancer behavior rather than calling `thenCancel` in a unit test and claiming all HTTP infrastructure propagates cancel.

### 32.2. HTTP Timeout + Retry Can Spawn Two Subscriptions

If a browser/gateway retries an SSE `GET`, the source receives a fresh subscription. If the endpoint triggers a write side effect inside `doOnSubscribe`, it runs twice. SSE endpoints should separate read subscriptions from command intents, never turning a `GET` retry into a non-idempotent mutation.

## 33. Testing Architecture: Four Layers of Evidence

Use distinct strategies per tier:

| Tier | Environment | What Can Be Concluded |
| --- | --- | --- |
| **Operator unit** | `Flux.just/error/never`, fake services, `StepVerifier` | Java signal/order/timeout/retry logic |
| **Adapter contract** | `TestPublisher`, `PublisherProbe`, fake driver publishers, local resource counters | Proper request/cancel/cleanup on adapter boundary |
| **Database integration** | Real MongoDB/Redis/Neo4j/Cassandra in test env | Transaction/cursor/ACK/driver behavior and final stored state |
| **End-to-end/chaos** | WebFlux HTTP, proxy/network faults, app restarts, multi-instance | Cancel propagation, unknown commits, redelivery, checkpoints, replay |

The danger lies in using a first-tier test to claim fourth-tier correctness.

### 33.1. Testcontainers or Equivalent Environments

As project capacity permits, run:

- A MongoDB replica set for transactions and change streams.
- Redis configured for Streams and consumer groups.
- A Neo4j instance or test cluster for read routing/failover tests.
- A Cassandra node/cluster for paging, LWT, and consistency tests.
- A test network proxy (such as Toxiproxy) to drop/delay responses at precise points.
- A real HTTP consumer/WebFlux client to execute disconnects.

Not every test must run on every commit. Split into fast unit suites, nightly integration suites, and chaos/staging suites; however, **properties requiring storage evidence** must never be declared verified using mocks alone.

### 33.2. Single-Container Docker Tests Do Not Simulate Every Production Failure

A single-node MongoDB container proves neither leader election nor transaction failover; standalone Redis does not simulate Sentinel/Cluster; single-instance Neo4j does not prove routing; single-node Cassandra does not prove multi-replica consistency.

Define tests by **topology**, not just database engine name.

### 33.3. Tests Need Cleanup and Isolation

- Dedicated keyspaces/databases/test tenants.
- Unique IDs per test.
- Never share mutable state across parallel tests unintentionally.
- Clear/clean data after each test.
- Close clients/drivers/resources at fixture teardown.
- Never run destructive fault injection on production.

## 34. Signals and Lifecycle Test Matrix

| ID | Scenario | Expected Signals | Additional Evidence |
| --- | --- | --- | --- |
| S01 | 3 items then success | `onNext×3 → onComplete` | Count=3 |
| S02 | Empty `Mono` | `onComplete` | Never mistake errors for NotFound |
| S03 | Immediate error | `onError` | Never completes |
| S04 | 2 items then error | `onNext×2 → onError` | Do not checkpoint as complete |
| S05 | Never-ending source | No natural terminal | Explicit cancellation |
| S06 | Client cancels before item | Upstream `cancel` | Resource released |
| S07 | Client cancels after N items | Upstream `cancel` | No excessive prefetching |
| S08 | `take(N)` on infinite source | Downstream completes | Upstream cancels |
| S09 | Idle timeout | Downstream error, upstream cancel | Deadline classification |
| S10 | Transient read retry | Bounded re-subscriptions | Attempts and duplicates measured |
| S11 | Validation error | Error, zero retries | Attempts=1 |
| S12 | Retry exhaustion | Error after budget | No infinite retry loop |
| S13 | Backpressure request 1/2 | Emits strictly per demand | No unbounded buffer |
| S14 | Hot source too fast | Drop/buffer/error per policy | No silent data loss |
| S15 | Resource success cleanup | Completes after cleanup | Resource closed |
| S16 | Resource error cleanup | Error + error cleanup path | Root cause preserved |
| S17 | Resource cancel cleanup | Cancel + async cleanup | Leak=0 within timeout |
| S18 | Cleanup itself fails | Clear error/telemetry | Never fakes success |
| S19 | Two subscribers on cold write | Two subscriptions | Idempotency keeps data valid |
| S20 | One subscriber cancels shared source | B keeps receiving | Correct ownership |
| S21 | Auth context across scheduler switch | Tenants stay isolated | Cross-tenant test |
| S22 | HTTP disconnect | Server cancels subscription | Driver cleanup measured |
| S23 | Driver server commits then ACK lost | `UNKNOWN` | Ledger/reconciliation |
| S24 | CDC redelivery | Duplicate event | Idempotent sink |
| S25 | Export fails after partial page | Error/partial | Checkpoint does not advance early |
| S26 | Shutdown mid-transaction | Cancel/abort per policy | No fake commit reported |

### 34.1. A Passing `verifyComplete` Test Is Not Enough

If `onErrorResume(e -> Flux.empty())` hides every error, `verifyComplete()` still passes. Tests must inject each failure mode and assert **the exact contract**: which errors must never recover, which fallbacks are permitted, and which metrics increment.

### 34.2. Test Durations and Test-Level Timeouts

A test calling `verifyComplete` on an infinite stream can hang forever. Use `verify(Duration.ofSeconds(N))`, `StepVerifier.setDefaultTimeout(...)` in the test harness, or test-framework timeouts sized stably for CI.

Avoid ultra-short timeouts that flake, as well as disabling all deadlines.

## 35. Fault Injection: Inject Failures at the Right I/O Phase

A fake that always throws before reaching the database simulates only one phase. To validate correctness under side effects, distinguish:

```mermaid
flowchart TD
    START["Java creates Publisher"] --> SUB["Subscribed"]
    SUB --> SEND["Request sent to DB"]
    SEND --> APPLY["Server applies mutation"]
    APPLY --> COMMIT["Server commit/ack decision"]
    COMMIT --> DELIVER["Response delivered"]
    DELIVER --> PROCESS["Downstream processes result"]
    PROCESS --> CHECK["Checkpoint/ACK persisted"]
    SUB -. "Fault A" .-> FA["Before send"]
    APPLY -. "Fault B" .-> FB["After apply / before ack"]
    COMMIT -. "Fault C" .-> FC["After commit / lost response"]
    PROCESS -. "Fault D" .-> FD["After downstream success / before checkpoint"]
```

### 35.1. Fault A: Before Send

If proof confirms the request never left the client, retrying is safer—provided the classifier genuinely knows the failure point. A generic timeout does not prove failure at Fault A.

### 35.2. Fault B/C: Mutation May Already Have Committed

If the network drops before response, the client sees an error/cancel. Tests must verify:

- `operationId` stays identical on retries.
- No new mutation with a random business ID is dispatched.
- A ledger/conditional-state query determines `ALREADY_APPLIED`.
- The API never returns "definitely rolled back" just because an ACK went missing.

### 35.3. Fault D: Downstream Processed Yet Checkpoint Unsaved

Job crashes after sink commit before checkpointing. On restart, the event replays; an idempotent consumer prevents a second effect.

No `StepVerifier` test alone can eliminate all duplicates, since checkpoints live in another store across process crashes. Use stateful integration/chaos tests.

### 35.4. Dropping Requests Differs from Dropping Responses

If a proxy **drops the request before the server**, the write never applied. If a proxy **drops the response after server commit**, the write applied. Both can raise identical client exceptions. Tests injecting only one miss the other failure mode.

## 36. Testing Without `Thread.sleep`

Reactive tests calling `Thread.sleep(1000)` and checking a boolean pass on fast laptops and flake on CI.

Better tools:

- `StepVerifier.withVirtualTime` for timer operators.
- `TestPublisher` to emit items/errors/completions explicitly.
- `PublisherProbe` to assert subscriptions/requests/cancellations.
- `Sinks.One`/`Sinks.Many` for deliberate completion control.
- `CountDownLatch` / `CompletableFuture` with deadlines to synchronize non-Reactor callbacks.
- Testcontainers/Toxiproxy or fault proxies for network faults.
- Awaitility/bounded polling when observing asynchronous server-side cleanup.
- Clock injection for business expirations/deadlines.

### 36.1. Example Explicitly Completing an Async Task

```java
import reactor.core.publisher.Mono;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

@Test
void waitsForDurableSinkBeforeEmittingReceipt() {
    Sinks.One<String> sinkAcknowledgment = Sinks.one();

    Mono<String> receipt = sinkAcknowledgment.asMono()
        .map(result -> "processed:" + result);

    StepVerifier.create(receipt)
        .expectSubscription()
        .then(() ->
            sinkAcknowledgment.tryEmitValue("E-701")
        )
        .expectNext("processed:E-701")
        .verifyComplete();
}
```

This proves the pipeline awaits the simulated acknowledgment. **It does not prove the acknowledgment is durable**, because `Sinks.One` is purely an in-memory signal; test real sink durability via integration tests.

### 36.2. Never Mix Virtual Schedulers with Real Network Tests

If operators run on Reactor virtual time while drivers run real network I/O, the verifier can advance virtual clocks past deadlines before the server finishes. Keep virtual-time unit tests and real-time integration tests separate rather than forcing external I/O under virtual time.

## 37. Capstone Lab: Streaming Order Events to Read Models

Suppose:

```text
Source of truth: MongoDB Orders
Event transport: Redis Streams / durable outbox
Read model: Neo4j order graph or Cassandra events_by_account
HTTP: Spring WebFlux SSE status updates
Business operation ID: orderEventId
```

Worker flow:

```mermaid
flowchart LR
    S[("Orders + outbox")] --> E["Event receiver"]
    E --> V["Validate ID/version"]
    V --> W["Idempotent write projection"]
    W --> C["Durable checkpoint / ACK"]
    C --> N["Optional notify UI"]
```

### 37.1. Test 1: Happy Path

- Emit E1, E2, E3.
- Source completes if bounded batch.
- Projection contains E1, E2, E3 at exact versions.
- Checkpoint at E3.
- `StepVerifier` observes expected outcomes and completion.
- Zero lingering active cursors or session leases.

### 37.2. Test 2: Failure After E2

- Source emits E1, E2; E3 triggers an I/O error.
- Downstream does not report whole-batch success.
- Checkpoint advances at most to the last durably applied event.
- Restart processes E3 without double-applying E1/E2.

### 37.3. Test 3: Cancel Between E2 and ACK

- E2 is received yet downstream write has not ACKed.
- HTTP/worker cancels.
- Do not auto-`XACK`/checkpoint E2.
- Recovery consumer claims pending E2.
- Replays E2 with the same `operationId`.
- Final read model reflects strictly one logical effect.

### 37.4. Test 4: Projection Response Dropped

- Store commits E2.
- ACK drops; Reactor receives an error.
- Adapter returns `UNKNOWN` or emits an error carrying `operationId` metadata.
- Worker reconciles state/ledger.
- Never repeats a non-idempotent command.

### 37.5. Test 5: Out-of-Order Source Emissions

```text
E3 revision=43 arrives before E2 revision=42
```

Use revision guards / per-aggregate serialization so E2 never overwrites E3. `concatMap` preserves only **arrival order on one subscription**, without fixing transport ordering or multi-pod races.

### 37.6. Test 6: SSE Client Disconnect

- Browser receives E1, E2.
- Browser closes connection.
- SSE subscription cleans up.
- Durable worker processing source events **keeps running if decoupled** rather than depending on the browser subscriber.
- No business loss just because a UI client stopped listening.

This is a critical architectural rule: **never run a durable business pipeline solely on an HTTP/SSE subscriber** if its survival must not depend on the client.

## 38. Observability and Metrics for the Three Endings

Applications should distinguish three subscription outcomes plus a special business outcome for writes:

| Metric / Event | Meaning |
|---|---|
| `stream_started_total` | Subscription count |
| `stream_completed_total` | Normal completions |
| `stream_failed_total` | Terminal failures by category |
| `stream_cancelled_total` | Client/downstream cancellations |
| `stream_duration_seconds` | Duration per subscription |
| `stream_requested_total` | Downstream demand |
| `stream_in_flight` | Active fetch/write requests |
| `stream_queue_depth` | Current buffer/queue occupancy |
| `resource_cleanup_failure_total` | Close/abort errors |
| `retry_attempts_total` | Retries per source/operation |
| `write_unknown_total` | Unverified write outcomes |
| `event_redelivery_total` | Redelivered messages |
| `checkpoint_lag` | Source offset vs durable sink offset |
| `driver_cursor_active` | Active cursor/session leases per driver |
| `tenant_access_denied_total` | Unauthorized requests/cursors |

### 38.1. `doFinally` Placement Determines Metrics

```java
Flux<T> source = underlying
    .doFinally(signal -> sourceMetrics.record(signal));

Flux<T> response = source.take(10)
    .doFinally(signal -> apiMetrics.record(signal));
```

In `take(10)`, the API completes while `underlying` gets canceled. Never merge both metrics and conclude "the driver errored" just from seeing cancel.

### 38.2. Never Put Per-User IDs into Metric Labels

User IDs, operation IDs, document keys, and Redis stream IDs have high cardinality and sensitive exposure. Put them in access-controlled structured logs/traces; aggregate metrics by operation type, store, outcome/error class, and tenant tier.

### 38.3. Metrics Do Not Replace Correctness Tests

A zero error rate does not prove zero data loss if `onErrorContinue` silently drops failing items. Track reconciliation metrics and business invariants, such as source event count vs distinct processed IDs, orphan records, and duplicate side effects.

## 39. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Testing only `expectNext` without terminal | Unknown completion/error/hang | `verifyComplete`/`expectError`/`thenCancel` |
| Using `verifyComplete` on infinite stream | Test hangs | Assert N items then `thenCancel` |
| `Thread.sleep` awaiting retries | CI flakes / slow suites | Virtual time / `TestPublisher` |
| Creating timed publisher before virtual-time supplier | Real scheduler captured | Construct publisher inside lambda |
| Treating timeout as rollback | Double-writes on retry | `operationId`/`UNKNOWN`/reconcile |
| `onErrorResume(e -> empty())` on all errors | Timeouts faked as `NotFound` | Filter by error class and policy |
| Unconditional retry on `$inc`/`INCR`/counters | Double effects | Idempotency protocol |
| Unintended resubscription on cold write | Mutation re-runs | Separate command intent / contract-backed caching |
| Retrying `Flux` after partial emissions | Duplicate `onNext` | Cursors/checkpoints/idempotent consumers |
| Parallel `flatMap` inside Mongo tx | Client session races | Serialize transaction operations |
| Inner `subscribe()` returning empty | Detaches tx/context/cleanup | Return composed publisher |
| `block()` on event loop | Thread starvation/deadlocks | Reactive composition or `boundedElastic` for blocking |
| `collectList()` on millions of rows | OOM | Bounded batches/backpressure |
| `doOnComplete` for all cleanup | Leaks on error/cancel | `usingWhen`/`doFinally` properly |
| Closing resource right after building `Flux` | Closed before subscribe | `defer`/`usingWhen` |
| Assuming cancel closes singleton pool | Breaks other requests | Release leases/sessions, keep pool alive |
| Thinking `doOnError` recovers | Error still propagates | Explicit recovery operator |
| `onErrorContinue` to "keep going" | Silent record loss | Quarantine/explicit batch outcomes |
| Fake error only before write send | Misses lost ACK | Post-commit fault injection |
| `XACK` Redis Stream before sink commit | Message loss on crash | Durable sink first, then `XACK` |
| Using Redis Pub/Sub as durable log | Events lost offline | Redis Streams/outbox per contract |
| Claiming bridged Cassandra `CompletionStage` is demand-aware | Over-fetching pages | Fetch pages strictly per demand/budget |
| Mixing Java `Flow.Publisher` and Reactive Streams | Type/API mismatch | Adapter/proper driver namespace |
| Retrying Neo4j callback with external side effects | Duplicate emails/Kafka events | Outbox/idempotent dispatch |
| Implicit `ThreadLocal` tenant | Cross-tenant leak | Reactor `Context`/auth principal |
| HTTP subscriber owning durable worker | User disconnect kills business work | Independent worker/durable queue |

## 40. Practice Exercises

### A. Distinguish `complete`, `error`, and `cancel`

Write three `Flux`es:

1. `Flux.just("A", "B")`.
2. `Flux.concat(Flux.just("A"), Flux.error(...))`.
3. `Flux.never()`.

Use `StepVerifier` to verify each termination while recording `SignalType` in `doFinally`.

**Hint:** Complete/Error are downstream terminals; Cancel is a command sent upstream by the subscriber.

### B. Verify Backpressure Starting from `request(0)`

Write `Flux.range(1, 5)` and `StepVerifier.create(source, 0)`, sequentially requesting 1, 2, and 2 items. Prove no item emits before demand.

**Hint:** `thenRequest` and `expectNext`.

### C. Test Two Retries Using Virtual Time

Create a `Mono.defer` throwing `IOException` twice and returning `"ready"` on attempt 3; use `Retry.fixedDelay` of 5 seconds and virtual time.

**Hint:** The test should count 3 subscriptions without waiting 10 real seconds. Never retry `IllegalArgumentException`.

### D. Stream Emitting Partial Data Before Error

A `Flux` emits A, B then `IOException`. Wrap in `retry(1)` and record what the subscriber sees.

**Hint:** A and B can replay; design an idempotent sink/offset strategy instead of unbounded `distinct`.

### E. Verify Cursor Cleanup

Write a fake `CursorLease` with `closeAsync`; build `Flux.usingWhen` and test complete, error, and cancel.

**Hint:** Every path must release the resource; test cleanup failures separately.

### F. Redis Streams Message Received Yet Unacknowledged (`XACK`)

When a subscriber cancels mid-projection-write, E42 sits in pending. Design consumer recovery and an integration test.

**Hint:** Never `XACK` before durable sink ACK; use `E42` as an idempotency key.

### G. Concurrent Operations in a MongoDB Transaction

A service uses `events.flatMap(writeMongo, 16)` inside one client-session transaction, causing races.

**Hint:** Serialize operations inside the same transaction; test on a Mongo replica set and verify commit/rollback.

### H. Neo4j Managed Reactive Retry Replaying Records

First attempt emits A, B then hits a transient error; second attempt emits A, B, C. Design an export sink that avoids double-counting.

**Hint:** Never assume callback retries are invisible to downstream values; use source IDs/revisions.

### I. Async Cassandra Paging and Cancellation

An adapter automatically calls `fetchNextPage` before the subscriber needs more. With 1 million rows, the subscriber takes only 10.

**Hint:** Assert `fetchPage` request counts, in-flight bounds, and stop-on-cancel—not merely that 10 rows matched.

### J. Post-Commit Timeout

MongoDB `$inc` or Redis `INCR` committed yet the client timed out. Which domain state fits and how do you avoid double effects?

**Hint:** `UNKNOWN`, `operationId`, ledger/protocol idempotency; never return `NotApplied`.

### K. SSE Disconnect

A user closes the browser while receiving events. The UI stream cancels yet the durable projector must not stop.

**Hint:** Decouple durable workers from HTTP client subscriptions and test over real networking.

### L. Tenant Context Across Schedulers

Two users from `tenant-A` and `tenant-B` call the API concurrently; code uses a mutable static `ThreadLocal`/field.

**Hint:** Use auth principals + Reactor `Context`, pass tenant into storage queries, and run cross-tenant tests.

### M. Graceful Consumer Shutdown

A worker receives `SIGTERM` with 30 messages in flight.

**Hint:** Stop accepting new work, drain within a bounded deadline, checkpoint committed items, release sessions/connections, and redeliver unfinished work idempotently.

### N. Cleanup Failure Masking Processing Failure

A `Flux` fails on a network error and closing the resource also fails. The API reports only "close failed."

**Hint:** Preserve root cause/suppressed errors per policy and emit metrics for both work failures and cleanup failures.

## 41. Reactive NoSQL Test Review Checklist

### 41.1. Signals and Backpressure

- [ ] Do tests assert explicit terminal or cancel expectations?
- [ ] Is empty completion tested distinctly from error?
- [ ] Are errors emitted after partial items tested?
- [ ] Is cancellation tested both before the first item and after N items?
- [ ] Does `take(n)` testing separate upstream cancel from downstream complete?
- [ ] Are `request(n)`, low demand, and actual prefetch tested?
- [ ] Are concurrency, page/batch sizes, and queues bounded?
- [ ] Is `collectList` avoided on unbounded datasets?
- [ ] Is ordering explicitly controlled when using `flatMap`/`concatMap`?

### 41.2. Test Tools and Timing

- [ ] Is `StepVerifier` used for operator contracts?
- [ ] Is `withVirtualTime` used for timeout/retry timers?
- [ ] Are timed publishers constructed **inside the supplier**?
- [ ] Is `TestPublisher` used for controlled error/completion injection?
- [ ] Is `PublisherProbe` used when asserting fallback/cancel paths?
- [ ] Are bounded timeouts set on tests that do not complete naturally?
- [ ] Are `Thread.sleep` and timing flakes eliminated?
- [ ] Are hot/shared publishers tested with multiple subscribers?

### 41.3. Errors, Timeouts, Retries, and Side Effects

- [ ] Are invalid input, permissions, timeouts, and unknown commits properly classified?
- [ ] Are causes and `operationId` preserved in error mapping?
- [ ] Are unconditional empty fallbacks avoided on source errors?
- [ ] Are retries bounded with backoff/jitter/deadlines and one retry owner?
- [ ] Are retry exhaustion and non-retryable errors tested?
- [ ] Are subscription/attempt counts verified rather than just eventual success?
- [ ] Are `$inc`/`INCR`/counters and creates protected by idempotency?
- [ ] Is fault injection tested **after commit yet before ACK**?
- [ ] Are partial emissions replayed after retries tested?
- [ ] Do checkpoints/ACKs advance strictly after durable side effects?
- [ ] Is `UNKNOWN` reconciled after cancel/timeout?

### 41.4. Cleanup, Transactions, and Store-Specific Behavior

- [ ] Are resources/sessions opened on subscribe and closed on complete/error/cancel?
- [ ] Are async cleanup failures tested?
- [ ] Are per-request leases closed without closing shared driver pools?
- [ ] Do MongoDB transactions have the right manager and serialized operations?
- [ ] Are MongoDB change-stream resume tokens checkpointed safely?
- [ ] Do Redis Streams tests cover pending entries, `XACK`, and redelivery?
- [ ] Is Redis Pub/Sub never promised replay or durability?
- [ ] Do Neo4j reactive namespaces/APIs match the driver version?
- [ ] Are Neo4j managed retry record/callback replays accounted for?
- [ ] Is async Cassandra paging never mistaken for native backpressure?
- [ ] Are reactive transactions never mistaken for cross-NoSQL distributed transactions?
- [ ] Are real HTTP disconnects tested for cancel propagation?
- [ ] Are shutdown, restart, lease expiry, and database failover tested?

### 41.5. Security, Observability, and Operations

- [ ] Are tenants/auth derived from trusted principals/contexts?
- [ ] Are mutable global `ThreadLocal`/fields avoided for tenants?
- [ ] Do queries/filters enforce tenant scope across every page and retry?
- [ ] Do metrics distinguish `COMPLETED`, `ERRORED`, and `CANCELLED`?
- [ ] Are in-flight ops, requested demand, cleanup failures, and redeliveries metered?
- [ ] Are PII and `operationId`s excluded from metric labels?
- [ ] Are deleted/revoked records mid-stream tested?
- [ ] Are tests run on realistic topologies with network/replica failures?
- [ ] Do reports distinguish unit proofs from storage-verified proofs?

## 42. Key Takeaways and References

**Key takeaways:**

- **`onComplete`, `onError`, and `cancel` mean different things.** `cancel` is not a symmetric downstream terminal signal like the other two.
- **Data emitted before an error cannot be recalled.** Retries/resubscriptions can replay a stream prefix and duplicate side effects.
- **`StepVerifier` tests signals, demand, and cancellation**, `TestPublisher` drives controlled events, `PublisherProbe` inspects subscription branches, and virtual time tests timers without waiting.
- **Reactor `timeout` normally cancels upstream**, yet **cancel does not prove the database rolled back** a dispatched write.
- **Resource lifecycles must bind to subscription**, commonly via `usingWhen` for async resource/transaction cleanup.
- **Backpressure is a downstream demand contract**; it does not automatically bound all driver prefetch, network buffers, or hot producers.
- **Retries must match command idempotency**; a small `Mono` does not guarantee a write executes once.
- **Reactive MongoDB transactions need a transaction manager and serialized operations**, Redis Streams need `XACK` after durable work, Neo4j managed reactive retries can replay records, and async Cassandra bridges need paging/backpressure adapters.
- **Checkpoints/resume tokens must never precede durable sink ACKs**; on retries, deduplicate business effects via `operationId`s/revisions.
- **Reactive transactions are not distributed transactions across MongoDB, Redis, Cassandra, and Neo4j.**
- **Never equate passing `StepVerifier` unit tests with production safety.** Run topology-accurate integration and chaos tests—especially post-commit faults, cancellations, and consumer restarts.

**References:**

- [Project Reactor — Reference: Testing with StepVerifier, virtual time, TestPublisher, and PublisherProbe](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Project Reactor — Reference: Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html)
- [Project Reactor — Reference: Programmatically creating a sequence / cancellation](https://projectreactor.io/docs/core/release/reference/coreFeatures/programmatically-creating-sequence.html)
- [Project Reactor — Reference: Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html)
- [Project Reactor — Flux API: usingWhen, doFinally](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html)
- [Spring Data MongoDB — Sessions and Transactions (Reactive)](https://docs.spring.io/spring-data/mongodb/reference/mongodb/client-session-transactions.html)
- [Spring Data MongoDB — ReactiveMongoTemplate](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-api.html)
- [Spring Data Redis — Reactive Redis Support](https://docs.spring.io/spring-data/redis/reference/redis/reactive.html)
- [Spring Data Redis — Redis Streams](https://docs.spring.io/spring-data/redis/reference/redis/redis-streams.html)
- [Neo4j Java Driver — Reactive Streams](https://neo4j.com/docs/java-manual/current/reactive/)
- [Neo4j Java Driver — ReactiveSession API](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/reactivestreams/ReactiveSession.html)
- [Apache Cassandra Java Driver 4.x — Async API and paging](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/)
- [Reactive Streams JVM Specification](https://www.reactive-streams.org/)

For Java APIs whose overloads or packages vary across versions, verify code snippets against the **exact dependency BOM, driver, and database version deployed**. Running actual unit/integration tests, verifying transaction semantics, and performing thorough Content QA belong to subsequent verification phases and must not be inferred complete merely from authoring Knowledge content.

# Testing CompletableFuture and Reactive Streams with StepVerifier in Spring Data Cassandra

In applications using **Spring Data Cassandra**, data can be accessed synchronously via `CassandraRepository`/`CassandraTemplate`, asynchronously via the Java Driver, or reactively via `ReactiveCassandraRepository`/`ReactiveCassandraTemplate`. During testing, each return model requires its own observation technique:

- `CompletionStage`/`CompletableFuture`: verify **when the task completes**, the received value, and causes of exceptional completion.
- Reactor `Mono`/`Flux`: use **`StepVerifier`** to verify the sequence of `onNext`, `onError`, and `onComplete` signals, as well as demand (`request`), cancellation (`cancel`), and timing.
- With real Cassandra: add integration tests for partition keys, entity mapping, CQL, consistency levels, and paging; mocks alone cannot prove these properties.

The goal is to build **repeatable** tests that do not rely on `Thread.sleep()` or unpredictable network timing, while never masking database errors as empty results.

## 1. Distinguishing APIs and Result Types

| Entry Point | Typical Return Type | Appropriate Testing Approach |
| --- | --- | --- |
| `CassandraTemplate.selectOneById(...)` | Entity or `null`, synchronous | JUnit assertions; integration test when verifying CQL/mapping. |
| Java Driver `CqlSession.executeAsync(...)` | `CompletionStage<AsyncResultSet>` | Manually controlled `CompletableFuture` in unit tests; bounded blocking inside **test code**. |
| `ReactiveCassandraRepository.findById(...)` | `Mono<Entity>` | `StepVerifier` verifying value, completion, emptiness, or error. |
| Multi-row reactive query | `Flux<Entity>` | `StepVerifier` verifying order, element count, `request`, cancellation, and completion. |

**`CompletionStage` is not synonymous with `CompletableFuture`.** Java Driver 4.x generally exposes the `CompletionStage` interface; when you need blocking test helpers, call `toCompletableFuture()`. Meanwhile, `Mono` and `Flux` are `Publisher`s: queries normally execute only upon subscription. Avoid calling `block()`/`blockLast()` to test reactive chains when `StepVerifier` can be used.

### Sample Data Model

An API reading order state by `order_id` should have a table shaped around that exact query:

~~~sql
CREATE TABLE IF NOT EXISTS orders_by_id (
    order_id uuid PRIMARY KEY,
    state text
);

SELECT state
FROM orders_by_id
WHERE order_id = ?;
~~~

`order_id` is the partition key itself, so key lookups target the exact replica set instead of scanning the entire table. This example fetches at most one row; multi-row queries and paging are tested separately. In real applications, keyspace, replication factor, and consistency level must match the environment.

## 2. Testing Java Driver `CompletableFuture`

### 2.1. Unit Under Test

`CqlSession.executeAsync` returns a `CompletionStage<AsyncResultSet>`. The service below transforms that response into `CompletionStage<Optional<String>>`:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

final class AsyncOrderGateway {
    private final CqlSession session;

    AsyncOrderGateway(CqlSession session) {
        this.session = session;
    }

    CompletionStage<Optional<String>> findState(UUID orderId) {
        SimpleStatement query = SimpleStatement.builder(
                "SELECT state FROM orders_by_id WHERE order_id = ?")
            .addPositionalValue(orderId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setIdempotent(true) // Read-only query can be safely retried.
            .build();

        return session.executeAsync(query)
            .thenApply(result -> Optional.ofNullable(result.one())
                .map(row -> row.getString("state")));
    }
}
~~~

`AsyncResultSet.one()` reads the first row of the **current page**; this is valid because `order_id` is the primary key so the query returns at most one row. When testing APIs returning multiple rows, **do not use `one()` as proof all data was read**; process `currentPage()` and `fetchNextPage()` or the corresponding reactive stream.

### 2.2. Controlling Completion Timing Without Sleeping

In unit tests, create an incomplete `CompletableFuture`, let the gateway invoke `executeAsync`, and control exactly when the simulated server reply arrives. Example using JUnit 5 and Mockito:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.Statement;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class AsyncOrderGatewayTest {
    @Mock CqlSession session;
    @Mock AsyncResultSet resultSet;
    @Mock Row row;

    @Test
    void completesAfterDriverReturnsData() throws Exception {
        CompletableFuture<AsyncResultSet> driverReply =
            new CompletableFuture<>();
        when(session.executeAsync(any(Statement.class)))
            .thenReturn(driverReply);
        when(resultSet.one()).thenReturn(row);
        when(row.getString("state")).thenReturn("PAID");

        CompletionStage<Optional<String>> stage =
            new AsyncOrderGateway(session).findState(UUID.randomUUID());

        assertFalse(stage.toCompletableFuture().isDone());

        driverReply.complete(resultSet);

        assertEquals(Optional.of("PAID"),
            stage.toCompletableFuture().get(1, TimeUnit.SECONDS));
        verify(session).executeAsync(any(Statement.class));
    }

    @Test
    void noRowIsACompletedEmptyResult() throws Exception {
        when(session.executeAsync(any(Statement.class)))
            .thenReturn(CompletableFuture.completedFuture(resultSet));
        when(resultSet.one()).thenReturn(null);

        CompletionStage<Optional<String>> stage =
            new AsyncOrderGateway(session).findState(UUID.randomUUID());

        assertEquals(Optional.empty(),
            stage.toCompletableFuture().get(1, TimeUnit.SECONDS));
    }

    @Test
    void databaseFailureCompletesExceptionally() {
        CompletableFuture<AsyncResultSet> driverReply =
            new CompletableFuture<>();
        when(session.executeAsync(any(Statement.class)))
            .thenReturn(driverReply);
        RuntimeException databaseError =
            new IllegalStateException("simulated Cassandra error");

        CompletionStage<Optional<String>> stage =
            new AsyncOrderGateway(session).findState(UUID.randomUUID());
        driverReply.completeExceptionally(databaseError);

        CompletionException thrown = assertThrows(
            CompletionException.class,
            () -> stage.toCompletableFuture().join());
        assertSame(databaseError, thrown.getCause());
    }
}
~~~

**What is proven:** before completing `driverReply`, the stage is pending; afterward, it completes with the right data, completes empty when no row exists, or completes exceptionally with the original cause. This needs neither a running Cassandra instance nor `Thread.sleep()`.

`join()` in the failure test is called **after** `completeExceptionally()`, so it does not hang. For futures with unknown completion times, use `get(timeout, unit)` or JUnit timeout mechanisms in tests; unbounded `get()` and `join()` calls can hang a test suite indefinitely.

### 2.3. Scenarios to Add

| Scenario | How to Trigger in Tests | Expectation |
| --- | --- | --- |
| Success | `complete(resultSet)` | Stage emits value without throwing. |
| Not found | `resultSet.one() == null` | `Optional.empty()`; distinct from data-access failure. |
| `Unavailable`/`ReadTimeout` | `completeExceptionally(cassandraError)` | Preserves exact error type/cause; does not turn into an empty result. |
| Write hits `WriteTimeout` | Exceptional completion on write gateway | Do not conclude the write definitely failed or blindly retry non-idempotent operations. |
| Concurrent requests | Create a separate future per request | Results do not mix across `order_id`s; in-flight requests are bounded. |
| Client cancellation | Cancel returned future or stage | Verify application-level cancellation contract; **do not assume** Cassandra server cancelled the CQL. |

Notes when testing `CompletionStage`:

- `thenApply` only transforms results; `exceptionally`, `handle`, and `whenComplete` have different semantics. An `exceptionally(error -> Optional.empty())` can **hide Cassandra errors** and make the API report "not found."
- `get()` wraps failures in `ExecutionException`; `join()` typically wraps them in `CompletionException`. Assertions should inspect `getCause()`.
- Do not assert that callbacks run on a specific thread unless an explicit `Executor` is supplied. `thenApply` can execute on whichever thread completes the future.
- Calling `cancel(true)` on a `CompletableFuture` does not guarantee the Java Driver or coordinator aborts an in-flight CQL operation.

## 3. Testing Spring Data Cassandra Reactive Chains with `StepVerifier`

### 3.1. Entity, Repository, and Service

The following example illustrates `ReactiveCassandraRepository` reading by primary key and mapping to `Mono<String>`. A successful query returning no row must produce a different business outcome from a Cassandra access error.

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;
import reactor.core.publisher.Mono;

@Table("orders_by_id")
class OrderById {
    @PrimaryKey("order_id")
    private UUID orderId;
    private String state;

    protected OrderById() {}

    OrderById(UUID orderId, String state) {
        this.orderId = orderId;
        this.state = state;
    }

    String getState() {
        return state;
    }
}

interface OrderRepository
        extends ReactiveCassandraRepository<OrderById, UUID> {
}

class OrderNotFoundException extends RuntimeException {
    OrderNotFoundException(UUID id) {
        super("Order not found: " + id);
    }
}

final class ReactiveOrderService {
    private final OrderRepository repository;

    ReactiveOrderService(OrderRepository repository) {
        this.repository = repository;
    }

    Mono<String> state(UUID id) {
        return repository.findById(id)
            .map(OrderById::getState)
            .switchIfEmpty(Mono.error(new OrderNotFoundException(id)));
    }
}
~~~

When the repository emits `onError` (e.g., server read timeout), `switchIfEmpty` does **not** run: the error propagates downstream. This is the fundamental difference between `Mono.empty()` (read succeeded, no row found) and `Mono.error(...)` (no trustworthy result).

### 3.2. Three Core `StepVerifier` Tests

Add the `reactor-test` dependency in `test` scope alongside JUnit 5 and Mockito. `StepVerifier` lets you declare expected signal protocols without calling `block()`.

~~~java
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReactiveOrderServiceTest {
    @Mock OrderRepository repository;
    @InjectMocks ReactiveOrderService service;
    private final UUID id = UUID.fromString(
        "e55e66bd-7d0d-48e6-8730-ce97c6b91110");

    @Test
    void emitsStateThenCompletes() {
        when(repository.findById(id))
            .thenReturn(Mono.just(new OrderById(id, "PAID")));

        StepVerifier.create(service.state(id))
            .expectNext("PAID")
            .expectComplete()
            .verify(Duration.ofSeconds(2));
    }

    @Test
    void emptyRowBecomesDomainNotFound() {
        when(repository.findById(id)).thenReturn(Mono.empty());

        StepVerifier.create(service.state(id))
            .expectError(OrderNotFoundException.class)
            .verify(Duration.ofSeconds(2));
    }

    @Test
    void propagatesDatabaseError() {
        RuntimeException databaseError =
            new IllegalStateException("simulated read timeout");
        when(repository.findById(id))
            .thenReturn(Mono.error(databaseError));

        StepVerifier.create(service.state(id))
            .expectErrorMatches(error -> error == databaseError)
            .verify(Duration.ofSeconds(2));
    }
}
~~~

What the tests above verify:

1. **`onNext("PAID")` then `onComplete`** when the row is read and mapped cleanly.
2. **`onError(OrderNotFoundException)`** when the repository emits `onComplete` without `onNext`.
3. **`onError(databaseError)`**, preserving the original cause, when Cassandra/the repository fails.

`verify(Duration.ofSeconds(2))` is the **test's verification wait limit**, not a CQL timeout or driver timeout. Avoid forcing a single fixed duration across all environments: pure mock tests can wait briefly, whereas integration tests with real Cassandra need a more realistic, explicit budget.

### 3.3. `Flux`, Element Ordering, and Backpressure

`StepVerifier.create(publisher, initialRequest)` allows controlling `request(n)`. This is useful when a service processes a multi-row stream:

~~~java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<String> states = Flux.just("NEW", "PAID", "SHIPPED");

StepVerifier.create(states, 0)
    .expectSubscription()
    .thenRequest(1)
    .expectNext("NEW")
    .thenRequest(2)
    .expectNext("PAID", "SHIPPED")
    .expectComplete()
    .verify(Duration.ofSeconds(2));
~~~

The test verifies the **Reactive Streams contract of the tested publisher**: emitting items only up to subscriber demand, in the specified order, and then completing. With a `Flux` returned by a mocked repository such as `Flux.just(...)`, this test **does not prove Cassandra actually fetches pages matching `request` counts**. The driver may prefetch, buffer, and choose its own fetch size; use integration tests and driver metrics/observations to verify real behavior.

For queries reading multiple rows, also test subscription cancellation:

~~~java
StepVerifier.create(Flux.just("NEW", "PAID", "SHIPPED"), 0)
    .thenRequest(1)
    .expectNext("NEW")
    .thenCancel()
    .verify(Duration.ofSeconds(2));
~~~

`thenCancel()` proves the subscriber cancels the stream per scenario; it is not enough to conclude that every in-flight CQL query on replicas stops instantaneously.

### 3.4. Testing Timeout Operators with Virtual Time

Waiting several real seconds makes tests slow and flaky. For **time controlled by Reactor schedulers**, use `StepVerifier.withVirtualTime`:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(
        () -> Mono.delay(Duration.ofSeconds(30))
            .map(tick -> "PAID")
            .timeout(Duration.ofSeconds(5)))
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(5))
    .expectError(TimeoutException.class)
    .verify(Duration.ofSeconds(2));
~~~

Place **publisher creation inside the lambda** passed to `withVirtualTime` so Reactor swaps the scheduler before operators capture it. `thenAwait` advances virtual time without `Thread.sleep`.

**Limitation:** `withVirtualTime` only controls operators using Reactor's virtual scheduler. It **does not simulate or speed up** TCP timeouts, Cassandra server timeouts, Java Driver timeouts, real I/O, or `CompletableFuture.orTimeout(...)`. If a test must verify `driver.request.timeout`, you need an integration environment capable of introducing real latency/errors or controlling a dedicated application abstraction.

## 4. Bridging `CompletableFuture` to `Mono` Properly

An application may receive a `CompletionStage` from the Java Driver or another SDK and adapt it to a `Mono`. To avoid firing CQL before a subscriber attaches, pass a **supplier** to `Mono.fromCompletionStage(...)`:

~~~java
import java.util.UUID;
import reactor.core.publisher.Mono;

final class AsyncToReactiveOrderService {
    private final AsyncOrderGateway gateway;

    AsyncToReactiveOrderService(AsyncOrderGateway gateway) {
        this.gateway = gateway;
    }

    Mono<String> findState(UUID id) {
        return Mono.fromCompletionStage(() -> gateway.findState(id))
            .flatMap(value -> Mono.justOrEmpty(value));
    }
}
~~~

`gateway.findState(id)` inside the supplier runs on subscription. `Optional.empty()` becomes `Mono.empty()`, and exceptional completion becomes `onError`. Each subscription can trigger a new request; if results should be shared across subscribers, add explicit caching/memoization.

Example testing the conversion using a test-controlled future:

~~~java
import java.time.Duration;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

CompletableFuture<Optional<String>> future = new CompletableFuture<>();
Mono<String> mono = Mono.fromCompletionStage(() -> future)
    .flatMap(optional -> Mono.justOrEmpty(optional));

StepVerifier.create(mono)
    .then(() -> future.complete(Optional.of("PAID")))
    .expectNext("PAID")
    .expectComplete()
    .verify(Duration.ofSeconds(2));
~~~

This snippet proves **Reactor signals** are emitted once the future completes. When simulating errors, replace `future.complete(...)` with `future.completeExceptionally(cause)` and verify `expectErrorMatches(...)`; avoid `onErrorResume(error -> Mono.empty())` when missing data and infrastructure failure carry distinct meanings.

## 5. Testing Subscription Timing, Fallbacks, and Side Effects

A reactive chain is a processing blueprint. Calling a repository method may occur when building the `Mono`, whereas actual data reading typically happens upon subscription. For code with side effects, use `Mono.defer` to force **operation initialization** at subscription time:

~~~java
Mono<String> deferred = Mono.defer(
    () -> repository.findById(id).map(OrderById::getState));
~~~

To check whether a chain subscribes to a secondary publisher, use `PublisherProbe` from `reactor-test`:

~~~java
import reactor.core.publisher.Mono;
import reactor.test.publisher.PublisherProbe;
import reactor.test.StepVerifier;

PublisherProbe<String> fallback =
    PublisherProbe.of(Mono.just("CACHED"));
Mono<String> result =
    Mono.<String>empty().switchIfEmpty(fallback.mono());

StepVerifier.create(result)
    .expectNext("CACHED")
    .verifyComplete();
fallback.assertWasSubscribed();
fallback.assertWasRequested();
fallback.assertWasNotCancelled();
~~~

In Cassandra applications, fallbacks need an explicit business contract. `switchIfEmpty` fits when a query **succeeds with zero rows**, whereas fallbacks behind `onErrorResume` must explicitly decide whether stale cached data is acceptable during a database error. Tests should ensure `ReadTimeout`, `Unavailable`, or `Overloaded` are never silently treated as "no data."

## 6. Integration Testing with Real Cassandra

Mocking `CqlSession` or `ReactiveCassandraRepository` tests conversion and error logic **at the application layer**. It does not prove the table exists, CQL is valid, fields map properly, partition keys distribute well, or consistency levels behave as expected.

For integration tests, run an isolated test Cassandra instance—such as a container managed by **Testcontainers Cassandra**—configure connection details for Spring Boot/Spring Data, and create the keyspace and schema before running. Example minimal schema in a **single-node** environment:

~~~sql
CREATE KEYSPACE IF NOT EXISTS training
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS training.orders_by_id (
    order_id uuid PRIMARY KEY,
    state text
);
~~~

Assuming the Spring test already wires `OrderRepository` to keyspace `training` and the table has been created, you can write:

~~~java
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class OrderRepositoryIntegrationTest {
    @Autowired OrderRepository repository;

    @Test
    void writesAndReadsTheSamePrimaryKey() {
        UUID id = UUID.randomUUID();

        StepVerifier.create(
                repository.save(new OrderById(id, "PAID"))
                    .then(repository.findById(id)))
            .assertNext(order -> assertEquals("PAID", order.getState()))
            .expectComplete()
            .verify(Duration.ofSeconds(15));
    }
}
~~~

This is the **body of an integration test**, requiring container/connection configuration and schema initialization in a real project; it does not start Cassandra on its own. `then(repository.findById(id))` preserves write-then-read ordering inside a single subscription. In multi-replica environments, watch consistency levels, stale-read possibilities, and network fault impacts; passing on a single RF = 1 node **does not prove** fault tolerance or quorum at RF = 3.

### Invariants to Verify for Multi-Page Queries

With query-driven partition tables—such as `orders_by_customer` keyed by `customer_id`—multi-row queries should scope to one partition. When testing paging, insert more rows than the fetch size and verify:

1. **No missing or duplicate rows** across a completed page traversal on test data not concurrently mutated.
2. **Valid ordering** when the table has clustering columns and the query requires a specific order; never assume global order across partitions.
3. **Distinguish end-of-page from end-of-stream**: a page may have fewer rows than fetch size; determine stream completion only via driver paging info or `Flux` terminal signals.
4. **Mid-stream page errors** emit `onError`; never treat the stream as normally completed or swallow unfetched rows.
5. **Early cancellation** does not trigger unwanted business side effects; assert only the cancellation guarantees actually provided by the driver.

If you need to verify `LOCAL_QUORUM` when a replica disconnects, you must use a multi-node cluster with matching RF, controlled fault injection, and CL-aware assertions. A single-node container fits only schema, serialization, CQL, entity mapping, and basic read/write checks.

## 7. Practical Test Matrix

| Test Layer | Scenario | What to Assert |
| --- | --- | --- |
| Unit / future | Incomplete future | Gateway does not emit a result before the reply completes. |
| Unit / future | `completeExceptionally(...)` | Exception propagates with root cause preserved for classification. |
| Unit / reactive | `Mono.just(entity)` | Emits `onNext` followed by `onComplete`. |
| Unit / reactive | `Mono.empty()` | Not-found branch runs, not confused with error. |
| Unit / reactive | `Mono.error(cause)` | `onError` is preserved; never converted into empty result. |
| Unit / Flux | `request(1)` then `request(2)` | Signal ordering and counts match demand. |
| Unit / scheduler | `timeout` with virtual time | Emits `TimeoutException` without waiting on wall-clock time. |
| Integration | Write then read by primary key | CQL, schema, mapping, and key query genuinely work. |
| Integration | Multiple pages, failure on later page | No missing/duplicate data under test setup; later-page errors are not masked. |
| Cluster / fault injection | Replica failure, timeout, or overload | Observe timeouts/consistency/retries under real Cassandra mechanics. |

### Common Pitfalls When Writing Tests

- **Using `Thread.sleep(...)` to "wait long enough"**: makes tests depend on machine speed and go flaky. Control `CompletableFuture` explicitly or use virtual time for Reactor operators.
- **Calling `StepVerifier.create(...)` without `verify...()`**: the scenario is only declared, never actually executed or verified.
- **Calling only `expectNext(...)` without checking terminal signals**: can miss trailing errors or hanging streams; verify `expectComplete()` or `expectError(...)`.
- **Swallowing `onError` into `Mono.empty()`**: causes read timeouts to be misinterpreted as nonexistent orders.
- **Calling mock tests "CQL tests"**: mocks only verify stubbed service signals, never Cassandra protocol or execution.
- **Testing `Flux.just(...)` and claiming Cassandra paging/backpressure works**: a fake publisher proves nothing about fetch sizes, prefetching, or real round trips.
- **Retrying writes after `WriteTimeout` and claiming "executed once"**: Cassandra may have committed the write despite client timeout; design idempotency and reconciliation.
- **Querying without partition keys in performance tests**: produces results unrepresentative of real workloads; avoid `ALLOW FILTERING` to compensate for broken data models.

## 8. Summary

Asynchronous testing with Spring Data Cassandra requires understanding **two semantic layers**. `CompletableFuture` models completion state of a Java Driver operation; `StepVerifier` models the signal protocol of `Mono`/`Flux`. Unit tests should directly drive futures and publishers to assert ordering, payloads, errors, timeouts, and cancellation without relying on network timing. Integration tests with real Cassandra add evidence for CQL, entity mapping, partition keys, and paging. When tests involve consistency, replicas, or network failures, build an appropriate cluster and control fault conditions explicitly.

### References

- [Spring Data Cassandra — Reference Documentation](https://docs.spring.io/spring-data/cassandra/reference/).
- [Project Reactor — Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html).
- [Project Reactor — reactor-test Javadoc](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html).
- [Apache Cassandra Java Driver — Asynchronous API](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/async/).
- [Testcontainers — Cassandra Module](https://java.testcontainers.org/modules/databases/cassandra/).

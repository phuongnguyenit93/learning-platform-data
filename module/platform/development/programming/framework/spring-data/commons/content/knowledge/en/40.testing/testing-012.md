# Testing Reactive/Coroutine Code with Completion or Cancellation Conditions

## 1. Test Outcomes Must Check More Than Received Data

In the **Testing** chapter of the **SPRING_DATA_COMMONS** module, a reactive or coroutine repository call is only considered verified when the test properly observes its execution lifecycle.

Receiving an entity is not enough to conclude the entire stream completed. Sending a cancel signal is not enough to conclude the database rolled back or the connection returned to the pool. A `suspend` function returning `null` also carries a different meaning from coroutine cancellation.

Distinguish three primary outcomes:

| Outcome | Reactive | Coroutine/Flow | Verification question |
| --- | --- | --- | --- |
| Normal completion | `onComplete`, possibly preceded by data | Function returns or `collect` finishes normally | Did all required data and steps finish completely? |
| Failure | `onError` | Exception propagated | Is it the right error type, and what is the data state afterward? |
| Cancellation | Subscriber cancels subscription | Job is cancelled or consumer stops upstream early | At which checkpoint was it cancelled, and how are cleanup and remaining data handled? |

An empty stream that completes normally is not an error. A stream that emits several elements and then fails is not a full success. Cancellation is a lifecycle control request, not a “not found” value.

Under the Reactive Streams contract, `cancel()` asks the publisher to stop sending data and clean up; items may still be in flight fulfilling previously granted demand. Do not assume all external resources stopped at the exact instant `cancel()` was called. [Subscription API](https://www.reactive-streams.org/reactive-streams-1.0.4-javadoc/org/reactivestreams/Subscription.html).

## 2. Write the Termination Condition Before Writing the Test

A good specification needs at least three parts:

~~~text
Observation start checkpoint
    -> condition to allow completion or send cancellation
    -> required evidence afterward
~~~

Examples:

- The query must emit three sorted records and then complete.
- Querying a nonexistent ID must complete empty, without turning mapping errors into empty results.
- The consumer receives the first record and cancels; the test-controlled source must receive cancellation.
- The transaction writes one record, pauses at an uncommitted checkpoint, and is cancelled; after rollback, that record no longer exists.
- A coroutine awaiting a reactive source is cancelled; the adapter must propagate cancellation to the subscription and local cleanup must finish.

Never write “wait a bit then cancel” when a deterministic synchronization point can be constructed. Differences in machine speed, network, and drivers can make the test cancel before work starts or after it has already finished.

### 2.1. Layers of Evidence

| Layer | Observable evidence | What it does not prove on its own |
| --- | --- | --- |
| Operator/adapter | Do values, errors, and cancellations take the right path? | How the real database processed them |
| Repository integration | Mapping, queries, and completion/error on a real store | Whether every service boundary or side effect is right |
| Transaction integration | Commit/rollback and data state after termination | Whether side effects outside transactional resources were reverted |
| Resources | Cursors/connections are reused or released per contract | Whether all production topologies and loads behave identically |

These layers reinforce one another. A `Flux.just` source constructed in a test is useful for testing operators, but does not replace a real query when the goal is drivers, cursors, or rollback.

## 3. `StepVerifier`: Verify Complete Termination Signals

Reactor provides `StepVerifier` in `reactor-test` to describe expected events. You must call `verify` or a verifying terminal method; simply constructing the builder does not run the test. Always supply a finite timeout for verification. [Reactor testing](https://projectreactor.io/docs/core/release/reference/testing.html).

The initial examples test controlled publishers, not repository integration tests yet.

### 3.1. Completion with Data

~~~java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class PublisherCompletionTest {

    @Test
    void emitsExpectedValuesAndCompletes() {
        Flux<String> source = Flux.just("A100", "B100");

        StepVerifier.create(source)
            .expectNext("A100", "B100")
            .expectComplete()
            .verify(Duration.ofSeconds(5));
    }
}
~~~

If you only assert a single `onNext` and end the test, an error arriving after the data can be missed. `expectComplete` specifies that no unexpected items or errors remain in this stream's contract.

### 3.2. Empty Completion

~~~java
StepVerifier.create(Flux.<String>empty())
    .expectComplete()
    .verify(Duration.ofSeconds(5));
~~~

This is valid when the contract allows zero records. With a repository, use a fixture guaranteed not to match to verify this path; do not merely mock an empty source and conclude the query is right.

### 3.3. Emit Data Then Fail

~~~java
Flux<String> source = Flux.just("A100")
    .concatWith(Flux.error(
        new IllegalStateException("mapping rejected")
    ));

StepVerifier.create(source)
    .expectNext("A100")
    .expectErrorMatches(error ->
        error instanceof IllegalStateException
            && error.getMessage().equals("mapping rejected")
    )
    .verify(Duration.ofSeconds(5));
~~~

An error is the stream's terminal signal. A fallback such as `onErrorResume` can replace the error path with another sequence; tests must verify the intended fallback contract rather than accidentally hiding failures. [Reactor error handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html).

Never put `onErrorResume(error -> Flux.empty())` into a test just to make it complete. Doing so turns connection errors or materialization bugs into “not found” results.

## 4. Cancel a Publisher at a Deterministic Point

A source that emits one element and then waits indefinitely demonstrates the cancellation path without depending on timer races:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

AtomicBoolean cancelled = new AtomicBoolean(false);

Flux<String> source = Flux.just("A100")
    .concatWith(Flux.<String>never())
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(source, 0)
    .thenRequest(1)
    .expectNext("A100")
    .thenCancel()
    .verify(Duration.ofSeconds(5));

assertTrue(cancelled.get());
~~~

The cancellation point here is right after receiving `A100`. The `never` tail keeps the source uncompleted, so the test does not race against natural completion.

The evidence gained is that the local publisher's cancel callback executed. It does not yet prove the server query stopped, the cursor closed, or the transaction rolled back.

### 4.1. Demand and Processed Element Count Are Not the Same Quantity

Initializing the verifier with demand `0` and calling `thenRequest` observes the data-request contract at the boundary under test. However, prefetching operators, buffering, and drivers can make upstream work differ from the count received by the final consumer.

Therefore, with a real repository:

- You can verify the consumer receives the right subset and stops.
- You can verify resources are released via an appropriate observation mechanism.
- Do not assume “receiving one item” means the database only read one row.
- Do not use backpressure as a substitute for query limits if the goal is reducing queried data volume.

### 4.2. `take` Creates Two Different Perspectives

An operator limiting item count can cause downstream to complete normally while upstream is cancelled. Tests must state clearly which side is being observed.

For example, the client receiving one item and seeing completion does not prove an upstream transactional publisher was consumed in full. This matters especially when stream results live inside a transaction boundary.

## 5. Virtual Time and Timeouts Are Two Different Tools

For Reactor time operators, you can test using virtual time:

~~~java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(
        () -> Mono.delay(Duration.ofHours(1))
    )
    .expectSubscription()
    .expectNoEvent(Duration.ofMinutes(59))
    .thenAwait(Duration.ofMinutes(1))
    .expectNext(0L)
    .expectComplete()
    .verify(Duration.ofSeconds(5));
~~~

Constructing the time-based publisher inside the supplier lets operators use the virtual-time scenario's scheduler. This example tests timers; it does not speed up PostgreSQL, MongoDB, or network I/O.

Distinguish clearly:

| Tool | Purpose |
| --- | --- |
| Virtual time | Controls time for code/operators using the test scheduler |
| Business timeout | Part of application behavior when waiting too long |
| Verifier/test runner timeout | Maximum time a test is allowed to hang |
| Synchronization point | Confirms work reached the exact point before cancelling |

Using `verify(Duration)` so tests do not hang indefinitely does not mean the application produced a business timeout error. Conversely, inserting `timeout` into the publisher alters the exact sequence under test.

## 6. Integration Fixture: R2DBC Repository on PostgreSQL

The next example chooses a store supporting reactive access and corresponding transactions: **Spring Data R2DBC with PostgreSQL**. Do not apply the conclusions of this example to all Spring Data repositories.

The Java code uses Java 17+, Spring Boot 3.5, Reactor, JUnit Jupiter, `reactor-test`, the PostgreSQL R2DBC driver, `spring-boot-testcontainers`, and `PostgreSQLContainer` from Testcontainers 1.x APIs with compatible dependency management. For other versions, verify packages and APIs.

Public types are assumed to sit in separate files when deployed. The test application needs a root Spring Boot configuration and appropriate package scanning.

### 6.1. Model and Repository

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Column;
import org.springframework.data.relational.core.mapping.Table;

@Table("stream_entry")
public record StreamEntry(
    @Id Long id,
    @Column("batch_key") String batchKey,
    String payload
) {
}
~~~

~~~java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface StreamEntryRepository
        extends ReactiveCrudRepository<StreamEntry, Long> {

    Flux<StreamEntry> findByBatchKeyOrderByIdAsc(String batchKey);

    Mono<Long> countByBatchKey(String batchKey);
}
~~~

Each scenario uses a unique `batchKey` so it does not depend on record counts from other tests. This is fixture namespacing, not a substitute for an overall database cleanup strategy.

### 6.2. Container, Schema, and Transaction Operator

~~~java
import java.nio.charset.StandardCharsets;

import io.r2dbc.spi.ConnectionFactory;

import org.springframework.boot.autoconfigure.r2dbc.R2dbcConnectionDetails;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.r2dbc.connection.init.ConnectionFactoryInitializer;
import org.springframework.r2dbc.connection.init.ResourceDatabasePopulator;
import org.springframework.transaction.ReactiveTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;

import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class ReactiveLifecycleFixture {

    @Bean
    @ServiceConnection(type = R2dbcConnectionDetails.class)
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("lifecycle_test")
            .withUsername("lifecycle_test")
            .withPassword("lifecycle_test");
    }

    @Bean
    ConnectionFactoryInitializer fixtureSchema(
            ConnectionFactory connectionFactory) {

        String ddl = """
            CREATE TABLE IF NOT EXISTS stream_entry (
                id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                batch_key VARCHAR(80) NOT NULL,
                payload VARCHAR(200) NOT NULL
            );
            """;

        ConnectionFactoryInitializer initializer =
            new ConnectionFactoryInitializer();
        initializer.setConnectionFactory(connectionFactory);
        initializer.setDatabasePopulator(
            new ResourceDatabasePopulator(
                new ByteArrayResource(
                    ddl.getBytes(StandardCharsets.UTF_8)
                )
            )
        );
        return initializer;
    }

    @Bean
    TransactionalOperator lifecycleBoundary(
            ReactiveTransactionManager transactionManager) {
        return TransactionalOperator.create(transactionManager);
    }
}
~~~

The schema is built from an in-memory resource for a learning fixture. This is not a migration verification for a concrete application. Keep a single primary schema-creation mechanism in tests, and run this initialization only against an isolated test backend.

Spring Boot can manage the container as a bean and provide connection details for supported connection types. In the configuration above, connection details are scoped to R2DBC; the database container does not automatically supply an R2DBC driver to the application. [Spring Boot Testcontainers integration](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html).

The image is an illustrative choice. Pick a version/digest matching the environment under test; do not assume a single-node container replicates every production characteristic.

## 7. Reactive Transactions: Wait for Rollback Before Checking Data

With `TransactionalOperator`, cancellation affects the transaction outcome. Since Spring Framework 5.3, this mechanism handles cancel signals by rolling back. Consequently, operators stopping early downstream can prevent the upstream transaction from committing even though downstream received all the data it wanted. [Cancel signals in programmatic transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html).

This does not mean every reactive operation on every store automatically rolls back when cancelled. The example requires:

- An appropriate reactive transaction manager.
- Repository and manager sharing the same `ConnectionFactory` resource.
- Operations executing within the same reactive transaction boundary.
- Cancellation occurring before the transaction ends.
- Error/cancellation handling policies not swallowing the contract under test.

### 7.1. Two Separate Observation Checkpoints

For testing cancellation after a write:

~~~text
Written inside transaction but not yet committed
    -> send cancel
    -> receive notification that transaction rolled back
    -> new query confirms record no longer exists
~~~

Do not substitute `thenCancel().verify()` returning for the “transaction rolled back” checkpoint. After cancellation, cleanup may continue asynchronously.

In a test fixture, you can register reactive transaction synchronization to observe completion status. Use `org.springframework.transaction.reactive.TransactionSynchronizationManager`, bound to the subscriber context, rather than the thread-bound imperative manager. [Reactive TransactionSynchronizationManager API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/reactive/TransactionSynchronizationManager.html).

The `afterCompletion` callback supplies commit/rollback status. It serves to observe the transaction and does not on its own prove all pool release steps or out-of-transaction work finished. [Reactive TransactionSynchronization API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/reactive/TransactionSynchronization.html).

### 7.2. Testing Commit, Error, and Cancellation on the Same Fixture

The following class uses the models and configuration from the previous section. Do not place an imperative test transaction wrapper around this class:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.r2dbc.DataR2dbcTest;
import org.springframework.context.annotation.Import;
import org.springframework.transaction.reactive.TransactionSynchronization;
import org.springframework.transaction.reactive.TransactionSynchronizationManager;
import org.springframework.transaction.reactive.TransactionalOperator;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@DataR2dbcTest
@Import(ReactiveLifecycleFixture.class)
class StreamEntryLifecycleTest {

    @Autowired
    StreamEntryRepository entries;

    @Autowired
    TransactionalOperator lifecycleBoundary;

    @Test
    void completeCommitsBothWrites() throws Exception {
        String batch = UUID.randomUUID().toString();
        CompletableFuture<Integer> finished = new CompletableFuture<>();

        Mono<Void> work = lifecycleBoundary.execute(status ->
            observeCompletion(finished)
                .then(entries.save(
                    new StreamEntry(null, batch, "first")
                ))
                .then(entries.save(
                    new StreamEntry(null, batch, "second")
                ))
                .then()
        ).then();

        StepVerifier.create(work)
            .expectComplete()
            .verify(Duration.ofSeconds(10));

        assertEquals(
            TransactionSynchronization.STATUS_COMMITTED,
            finished.get(5, TimeUnit.SECONDS).intValue()
        );
        assertCount(batch, 2L);

        StepVerifier.create(
                entries.findByBatchKeyOrderByIdAsc(batch)
                    .map(StreamEntry::payload)
            )
            .expectNext("first", "second")
            .expectComplete()
            .verify(Duration.ofSeconds(5));
    }

    @Test
    void errorRollsBackCompletedWrite() throws Exception {
        String batch = UUID.randomUUID().toString();
        CompletableFuture<Integer> finished = new CompletableFuture<>();

        Mono<Void> work = lifecycleBoundary.execute(status ->
            observeCompletion(finished)
                .then(entries.save(
                    new StreamEntry(null, batch, "before-error")
                ))
                .then(Mono.<Void>error(
                    new IllegalStateException("rejected")
                ))
        ).then();

        StepVerifier.create(work)
            .expectErrorMatches(error ->
                error instanceof IllegalStateException
                    && "rejected".equals(error.getMessage())
            )
            .verify(Duration.ofSeconds(10));

        assertEquals(
            TransactionSynchronization.STATUS_ROLLED_BACK,
            finished.get(5, TimeUnit.SECONDS).intValue()
        );
        assertCount(batch, 0L);
    }

    @Test
    void cancelAfterWriteRollsBackBeforePostcondition()
            throws Exception {

        String batch = UUID.randomUUID().toString();
        CountDownLatch writeReached = new CountDownLatch(1);
        CompletableFuture<Integer> finished = new CompletableFuture<>();

        Mono<Void> work = lifecycleBoundary.execute(status ->
            observeCompletion(finished)
                .then(entries.save(
                    new StreamEntry(null, batch, "before-cancel")
                ))
                .then(Mono.fromRunnable(writeReached::countDown))
                .then(Mono.<Void>never())
        ).then();

        StepVerifier.create(work)
            .then(() -> awaitWrite(writeReached))
            .thenCancel()
            .verify(Duration.ofSeconds(10));

        assertEquals(
            TransactionSynchronization.STATUS_ROLLED_BACK,
            finished.get(5, TimeUnit.SECONDS).intValue()
        );
        assertCount(batch, 0L);
    }

    private Mono<Void> observeCompletion(
            CompletableFuture<Integer> finished) {

        return TransactionSynchronizationManager
            .forCurrentTransaction()
            .doOnNext(manager -> manager.registerSynchronization(
                new TransactionSynchronization() {
                    @Override
                    public Mono<Void> afterCompletion(int status) {
                        finished.complete(status);
                        return Mono.empty();
                    }
                }
            ))
            .then();
    }

    private void awaitWrite(CountDownLatch reached) {
        try {
            assertTrue(
                reached.await(5, TimeUnit.SECONDS),
                "Did not reach write checkpoint before cancellation"
            );
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new AssertionError(error);
        }
    }

    private void assertCount(String batch, long expected) {
        StepVerifier.create(entries.countByBatchKey(batch))
            .expectNext(expected)
            .expectComplete()
            .verify(Duration.ofSeconds(5));
    }
}
~~~

The latch/future waits here belong to the **test harness**, are time-bounded, and run from the test side. Never move these blocking waits into the event loop or reactive application code.

### 7.3. Why Does the Cancellation Test Not Race Against Commit?

After `save` completes inside the transaction, `writeReached` is signaled. Next, `Mono.never` holds the unit of work unable to complete normally. The verifier sends `cancel` only after confirming the write checkpoint.

If an error happens before that checkpoint, the wait fails rather than letting the test cancel prematurely and falsely conclude rollback worked. If the transaction fails to report rollback, the completion future fails to satisfy the assertion.

The count check query is a new subscription after the transaction status has been confirmed. It does not read uncommitted data from the transaction being cancelled.

This suite proves three behaviors within the configured PostgreSQL/R2DBC scope:

1. Normal completion leads to commit and both records can be read back.
2. An error after the first write leads to rollback.
3. Cancelling at the suspension point after the first write leads to rollback.

It does not simulate a slow SQL statement actively running in the server. If the goal is the driver sending a SQL cancel request or closing an active reading cursor, write a scenario with specialized signals at the driver/server layer.

### 7.4. Do Not Generalize from Transaction Status to All Resources

The `afterCompletion` callback establishes the transaction outcome. To prove connections return to the pool, add evidence such as acquiring new connections in an appropriately bounded pool or reliable pool metrics.

A single new query succeeding on a large pool does not rule out another connection leaking. A `cancelled = true` flag assertion is even less sufficient to check the pool.

When observing cursors, subscriptions, or external database resources, define separate cleanup checkpoints for each resource. Never use a single flag for different kinds of cleanup.

## 8. Coroutine Repositories: Test Values, Emptiness, and Errors per Contract

In modules supporting coroutines, repositories can extend `CoroutineCrudRepository`; single-value methods use `suspend`, while multi-item queries can return `Flow`. Coroutine repositories rely on appropriate reactive infrastructure and do not turn blocking stores into non-blocking ones solely via the `suspend` keyword. [Coroutines in Spring Data Commons](https://docs.spring.io/spring-data/commons/reference/kotlin/coroutines.html).

Consider distinct cases:

| API | Normal completion | Additional cases to verify |
| --- | --- | --- |
| `suspend fun findById(id): T?` | Entity or `null` per contract | Mapping errors and cancellation must not become `null` |
| `suspend fun save(entity): T` | Returns resulting entity | ID/version of immutable entities and write errors |
| `fun findBy...(...): Flow<T>` | Collects all data then finishes | Errors after partial data or consumer cancellation |
| Service function calling multiple `suspend` operations | Completes required steps | Are transaction context and child jobs preserved properly? |

If using both reactive and coroutine repositories in a real example, configure discovery intentionally for each variant. The coroutine snippets below focus on lifecycle testing without requiring registering an overlapping repository against the Java fixture.

### 8.1. Adapters Must Not Swallow Errors or Cancellation

`awaitSingleOrNull` returns `null` when a `Mono` completes empty, propagates `Mono` errors, and cancels the subscription when the awaiting coroutine is cancelled. [awaitSingleOrNull API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-reactor/kotlinx.coroutines.reactor/await-single-or-null.html).

Therefore, a proper test must distinguish:

~~~text
Mono.empty() -> null
Mono.error(...) -> exception
Job cancelled while awaiting -> cancellation
~~~

Never write `catch (Exception)` and return `null` for all three. If code must catch a specific business exception group, let cancellation propagate along its normal path, such as:

~~~kotlin
try {
    performRepositoryWork()
} catch (cancelled: kotlinx.coroutines.CancellationException) {
    throw cancelled
} catch (business: ReservationRejectedException) {
    handleRejection(business)
}
~~~

This is an illustrative error-handling structure; `performRepositoryWork`, exception types, and handlers must be defined per business logic. It does not mean every other exception should be swallowed either.

## 9. Testing `Flow` Completion, Error, and Cancellation

The following Kotlin examples use compatible versions of JUnit Jupiter, `kotlin-test`, `kotlinx-coroutines-core`, and `kotlinx-coroutines-test`. These test controlled `Flow` sources, not a database yet.

### 9.1. Completion and Error After Data

~~~kotlin
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.time.Duration.Companion.seconds

class FlowResultTest {

    @Test
    fun collectsAllValuesBeforeReturning() = runTest(
        timeout = 10.seconds
    ) {
        val result = flowOf("A100", "B100").toList()

        assertEquals(listOf("A100", "B100"), result)
    }

    @Test
    fun partialDataDoesNotHideFailure() = runTest(
        timeout = 10.seconds
    ) {
        val observed = mutableListOf<String>()

        val error = assertFailsWith<IllegalStateException> {
            flow {
                emit("A100")
                throw IllegalStateException("mapping rejected")
            }.collect { observed += it }
        }

        assertEquals(listOf("A100"), observed)
        assertEquals("mapping rejected", error.message)
    }
}
~~~

`toList` is only suitable for streams expected to be finite and acceptably sized. Calling it on an infinite stream will never complete.

Having processed the first record does not make a subsequent error disappear. If the application produces per-item side effects, tests must also check whether side effects prior to the error need rollback or are accepted as partial processing.

### 9.2. Cancel a `Job` After the Source Reaches an Await Point

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue
import kotlin.time.Duration.Companion.seconds

class FlowCancellationTest {

    @Test
    fun cancelWaitsForLocalFinallyToFinish() = runTest(
        timeout = 10.seconds
    ) {
        val reachedWait = CompletableDeferred<Unit>()
        val cleaned = CompletableDeferred<Unit>()
        val observed = mutableListOf<String>()
        var cancellationSeen = false

        val source = flow {
            try {
                emit("A100")
                reachedWait.complete(Unit)
                awaitCancellation()
            } catch (cancelled: CancellationException) {
                cancellationSeen = true
                throw cancelled
            } finally {
                cleaned.complete(Unit)
            }
        }

        val consumer = launch {
            source.collect { observed += it }
        }

        reachedWait.await()
        consumer.cancelAndJoin()

        assertTrue(consumer.isCancelled)
        assertTrue(cancellationSeen)
        assertTrue(cleaned.isCompleted)
        assertEquals(listOf("A100"), observed)
    }
}
~~~

`cancelAndJoin` sends cancellation and waits for the cancelled `Job` to finish. It prevents assertions from racing ahead of the local coroutine's `finally` block. [cancelAndJoin API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/cancel-and-join.html).

`reachedWait` fixes the cancellation checkpoint after an item was collected. Cleanup in the example simply completes a deferred without performing I/O or needing an extra `suspend` call.

If `finally` genuinely needs to invoke suspending cleanup when the `Job` is already cancelled, design an appropriately scoped and bounded cleanup block, such as a small `NonCancellable` section when necessary. Never wrap entire business workflows in `NonCancellable` and render cancellation tests ineffective.

The `Job` finishing also does not prove an external driver completed all asynchronous cleanup. With a real repository, you still need store/resource evidence as shown in the transaction section.

### 9.3. Consumer `take(1)` Completes Normally While Stopping Upstream

~~~kotlin
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.take
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class FlowTakeTest {

    @Test
    fun takesOneAndStopsOriginalFlow() = runTest {
        var reachedSecondValue = false
        var cleaned = false

        val source = flow {
            try {
                emit("A100")
                reachedSecondValue = true
                emit("B100")
            } finally {
                cleaned = true
            }
        }

        val result = source.take(1).toList()

        assertEquals(listOf("A100"), result)
        assertFalse(reachedSecondValue)
        assertTrue(cleaned)
    }
}
~~~

`take(1)` stops the underlying flow after the first element while collecting the subset returns normally. This illustrates the difference between consumer outcomes and upstream lifecycle; do not test it assuming an outer `Job` always ends up in the cancelled state. [Flow.take API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/take.html).

When upstream holds a transaction boundary, check the actual semantics of the adapter and transaction API. Do not assume collecting part of the results commits the corresponding subset of data.

## 10. Testing the Bridge from Coroutine to Reactive Subscription

An adapter test verifies that cancellation does not stop at the `Job` but propagates down to the reactive source:

~~~kotlin
import java.util.concurrent.atomic.AtomicBoolean

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.launch
import kotlinx.coroutines.reactor.awaitSingleOrNull
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Test
import reactor.core.publisher.Mono
import kotlin.test.assertTrue
import kotlin.time.Duration.Companion.seconds

class CoroutineReactorCancellationTest {

    @Test
    fun cancellingAwaitCancelsSubscription() = runTest(
        timeout = 10.seconds
    ) {
        val subscribed = CompletableDeferred<Unit>()
        val sourceCancelled = AtomicBoolean(false)

        val source = Mono.never<String>()
            .doOnSubscribe { subscribed.complete(Unit) }
            .doOnCancel { sourceCancelled.set(true) }

        val task = launch {
            source.awaitSingleOrNull()
        }

        subscribed.await()
        task.cancelAndJoin()

        assertTrue(task.isCancelled)
        assertTrue(sourceCancelled.get())
    }
}
~~~

This adapter requires `kotlinx-coroutines-reactor`. `Mono.never` is chosen to ensure the task is still waiting when the test sends cancellation.

The test proves the adapter cancelled the controlled source's subscription. If replacing the source with a real repository, add a way to know the query reached the desired point and observe cleanup of the appropriate resource type.

Never use a flag at the start of a repository method as proof the server query started. It may only mark when the publisher was constructed or the method was invoked.

### 10.1. Include Empty and Error Cases in the Same Adapter Contract

With a nullable-allowing adapter, you can verify separately:

~~~kotlin
import kotlinx.coroutines.reactor.awaitSingleOrNull
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Test
import reactor.core.publisher.Mono
import kotlin.test.assertFailsWith
import kotlin.test.assertNull

class CoroutineReactorResultTest {

    @Test
    fun emptyCompletesWithNullButErrorStillThrows() = runTest {
        assertNull(Mono.empty<String>().awaitSingleOrNull())

        assertFailsWith<IllegalArgumentException> {
            Mono.error<String>(
                IllegalArgumentException("invalid fixture")
            ).awaitSingleOrNull()
        }
    }
}
~~~

Do not pick a nullable adapter solely to avoid checking “not found.” Return types must reflect the application contract: no entity, error, and cancellation are three distinct states.

## 11. `runTest`, Virtual Time, and Real I/O

`runTest` supplies a coroutine test scope, test scheduler, and test timeout. Delays using a compatible scheduler can be skipped via virtual time; delays or I/O on other dispatchers do not automatically follow that scheduler. [runTest API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/run-test.html).

A pure timeout test can look like:

~~~kotlin
import kotlinx.coroutines.TimeoutCancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.withTimeout
import org.junit.jupiter.api.Test
import kotlin.test.assertFailsWith

class CoroutineTimeoutTest {

    @Test
    fun timesOutWorkThatUsesTestScheduler() = runTest {
        assertFailsWith<TimeoutCancellationException> {
            withTimeout(100) {
                delay(1_000)
            }
        }
    }
}
~~~

This tests coroutine timeouts on code using the test scheduler. It does not simulate PostgreSQL executing a query for 1,000 ms.

`withTimeout` cancels the block with `TimeoutCancellationException` upon expiry; cancellation still requires cooperative code to be handled. Blocking code does not magically become cancellable just by sitting inside this block. [withTimeout API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/with-timeout.html).

With a real database:

- Use synchronization points or driver/server observability to determine progress.
- Keep test timeouts finite to catch hangs.
- Do not advance virtual time and conclude the database finished executing.
- Never replace operation completion with a fixed series of delays.
- Verify cleanup checkpoints separately if coroutine cancellation triggers asynchronous cleanup outside the `Job`.

### 11.1. Preserve Structured Concurrency in Code Under Test

If a service creates an unattached scope or uses `GlobalScope` to write data, cancelling the caller may fail to cancel the detached work. Tests must observe the `Job` that actually owns the operation.

If the application intentionally runs a background task outliving the request, establish a dedicated operational contract for it. Never treat a background task as rolled back merely because the request coroutine was cancelled.

A test that finishes while a background task is still writing data can also pollute the next test's fixture. Own the task lifecycle, wait for termination when appropriate, and clean up resources deliberately.

## 12. Do Not Equate Cancellation with Reverting All Side Effects

The following table shows conclusions to avoid:

| Observation | Valid conclusion | What needs extra evidence |
| --- | --- | --- |
| Consumer received one entity | Part of the data reached the consumer | Stream completion, transaction commit |
| `doOnCancel` ran | A local cancellation path was triggered | Driver/server stopped work, resources closed |
| `Job` is in cancelled state | The `Job` ended due to cancellation | External query rolled back |
| `Flow`'s `finally` ran | The local `finally` block executed | All I/O cleanup completed |
| `afterCompletion` reported rollback | The observed transaction rolled back | Pool/cursors and out-of-transaction side effects |
| Post-cancel query finds existing data | Data is visible after the observation point | Which transaction wrote it and when it committed |

If an autocommit write succeeded before cancellation, later cancellation does not automatically delete that record. If a transaction already committed prior to the cancellation checkpoint, a late cancel request does not rewind the commit.

Side effects such as sending emails, making HTTP calls, or writing to another store are not automatically reverted by an R2DBC transaction rollback either. Tests must tie postconditions to each concrete resource.

For read streams, the goal may be closing the cursor and returning the connection rather than rolling back data. For write streams, add postconditions covering atomicity and handling of partially completed work.

### 12.1. Cancelling at Different Stages Yields Different Evidence

| Cancellation checkpoint | Scenario verified |
| --- | --- |
| Before subscribe/collect | Primarily checks unstarted or unconsumed behavior |
| After subscription but before data operation | Cancellation during resource acquisition/enlistment |
| While awaiting data | Cooperation between adapter, driver, and cleanup |
| After partial data | Early consumer stop and amount of work performed |
| After a write but before commit | Rollback of the open unit of work |
| After completion/commit | Late cancellation and ensuring nothing remains to cancel |

Do not use a single “cancel immediately after subscribe” scenario as proof for all stages.

## 13. Pagination, Projections, and Bounded Queries

Spring Data abstractions must be tested together with termination conditions:

- With a sorted query, verify data order and then confirm completion.
- With projections, check each required field; materialization errors may surface only when items are actually read.
- With bounded or paginated queries, verify the exact return contract supported by the reactive/coroutine module.
- If the application executes separate data and count queries, check completion/error for both required operations.
- Do not assume every reactive module supports a `Page` return type identical to blocking repositories.

Using `take` after an unbounded query does not prove the backend applied an equivalent limit. If the goal is reducing query work, use the store's limit/pagination capability and inspect the actual query.

For an intentionally infinite stream, success criteria may be receiving a set of events and then cancelling and cleaning up. In that case, `expectComplete` or `toList` on the full stream is the wrong condition.

For an intentionally finite stream, cancelling after a few items skips errors in the remaining items. Maintain separate full-consumption tests and early-stop tests if the application uses both paths.

## 14. Test Matrix by Store Capability

| Stack | API observation tool | Store evidence to supplement |
| --- | --- | --- |
| Reactive R2DBC | `StepVerifier` or coroutine adapters | Transaction manager, post-commit/rollback data, connections |
| Reactive MongoDB | `StepVerifier`/`Flow` per supported API | Sessions, transaction topology, and cursors per configuration |
| Coroutine repository on supported module | `runTest`, `collect`, `Job` lifecycle | Cancellation and cleanup capability of underlying reactive/driver path |
| Blocking repository called from coroutine | `suspend`/outer `Job` outcome | Cooperation/interruption capability of the real blocking operation |

Tests must use the right backend for the goal. If testing transaction semantics, mock repositories alone are normally insufficient. If testing a pure error-mapping operator, starting a database may add no needed evidence.

Beyond result assertions, fixtures must be isolated:

1. Use dedicated keys or namespaces for each scenario.
2. Wait for required cleanup before reusing resources.
3. Never wipe shared data while another test is still executing.
4. Do not assume imperative test transactions wrap reactive pipelines.
5. Shut down containers, pools, and tasks according to the test suite lifecycle.

The examples in this lesson have not been executed against a specific project environment. When adopting them in a project, complete dependencies, module configuration, and backend prerequisites for your actual versions and execute the corresponding scenarios.

## 15. Diagnosing Hanging or Flaky Tests

| Symptom | Possibility to investigate | Checkpoints |
| --- | --- | --- |
| Test passes yet no SQL ran | Publisher never subscribed or `Flow` never collected | Placement of `verify`/terminal operator |
| Receives data then test hangs | Stream never completes or contains a `never` source | Finite/infinite contract and terminal expectation |
| Cancellation test sometimes commits | Cancellation checkpoint raced with completion | Pre-commit gate, transaction completion callback |
| Count after cancel is sometimes 0, sometimes 1 | Read before rollback finished or an out-of-transaction write | Postcondition timing and actual resources |
| `Job` cancelled yet DB still works | Driver/adapter did not stop or work escaped scope | Subscription, task owner, server state |
| Adding sleep makes test fail less often | Missing synchronization point | Real progress and completion signals |
| Virtual time does not speed up I/O tests | Work does not use the test scheduler | Driver, dispatcher, and wall-clock time |
| Next test cannot acquire a connection | Cleanup unfinished or resource leaked | Pool, transaction completion, and context lifecycle |
| Data error treated as empty result | Overly broad fallback/catch | Error type and cancellation handling path |

When diagnosing, log clearly named events such as “subscription created,” “write completed in transaction,” “cancel sent,” and “rollback completed.” Do not collapse them into a single “done” log.

If using retries, each subscription can generate extra work. Verify execution counts and whether repetition is acceptable, especially when operations have side effects. Never add retries to mask a cancellation test missing a synchronization point.

## 16. Knowledge Self-Check

1. Why does receiving all expected items not necessarily prove a publisher completed normally?
2. How does cancelling a subscription differ from receiving `onError` in a test contract?
3. Why is `thenCancel().verify()` returning not enough to immediately read rollback postconditions?
4. How does a suspension point after the first write help cancellation tests avoid racing with commit?
5. What does the `afterCompletion` callback prove, and what does it still fail to prove about the pool?
6. Why can `Flow.take(1)` return normally even though upstream stopped early?
7. Which assertion ordering issue does `cancelAndJoin` solve in local coroutine tests?
8. Why must `awaitSingleOrNull` distinguish empty, error, and cancellation?
9. Do `runTest` or `StepVerifier` virtual time control real database time?
10. Is a completed autocommit write reverted if the caller is cancelled afterward?

Testing reactive/coroutine lifecycles requires explicitly defining the start time, completion or cancellation condition, cleanup checkpoint, and data postconditions. When those checkpoints are observed separately, Spring Data repository abstractions can be evaluated accurately against the capabilities of the module and store in use.

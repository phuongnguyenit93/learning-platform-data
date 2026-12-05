# Backpressure, Cancellation, and Resource Management

## 1. The Problem: A Data Stream Faster Than Its Consumer

A catalog export job reads products through a reactive repository and writes each product to another destination. The database may supply data faster than the write destination can absorb it. A user might also stop the job after reading only part of the catalog.

Three issues must be solved together:

1. Regulating how many elements are requested and held in the stream.
2. Propagating cancellation signals when the consumer no longer needs data.
3. Ending the lifecycle of cursors, connections, and related resources, even when not all data is read.

This lesson belongs to the **Reactive Repositories** chapter of the **SPRING_DATA_COMMONS** module. The focus is on using repository abstractions with Reactor and Reactive Streams. How the driver fetches data, closes cursors, or returns connections to the pool still depends on the actual module and driver.

A method returning `Flux<Product>` does not by itself prove that the application bounds memory, optimizes the query, or always releases resources properly. You must examine the entire pipeline from data source to consumer.

## 2. Backpressure Is Demand Regulation

Reactive Streams uses `Subscription.request(n)` for the receiver to signal demand for additional elements. Demand is cumulative; a compliant publisher must not emit `onNext` beyond the requested demand. `Long.MAX_VALUE` may be interpreted as effectively unbounded demand. [Reactive Streams JVM Specification](https://github.com/reactive-streams/reactive-streams-jvm/blob/v1.0.4/README.md).

Visualize a simple subscription:

```text
Subscriber                    Publisher
    |----- request(2) ----------->|
    |<---- product A -------------|
    |<---- product B -------------|
    |                             |
    |----- request(1) ----------->|
    |<---- product C -------------|
```

`request(2)` expresses element count, not two bytes, two seconds, or two connections. A small product and a product carrying lots of data can both still count as one element at that stream stage.

Distinguish between these goals:

| Goal | Mechanism to Examine |
| --- | --- |
| Regulating requested element count | Demand and operators in the pipeline |
| Limiting record count of a query | Store filters, limits, or pagination |
| Limiting concurrently running tasks | Operator concurrency and target system capacity |
| Limiting requests per second | Time-based throttling policy at an appropriate layer |
| Limiting memory | Buffer counts, element sizes, and collection steps |

Backpressure does not turn a full-table scan into an indexed query. Nor does it automatically split a query into business pages.

## 3. Demand Can Change Across Each Operator

Demand at the final subscriber does not necessarily travel unchanged to the driver. Operators can batch elements, prefetch, or subscribe to multiple inner publishers; for example, demand for two buffers of size ten must be understood differently from demand for two entities. [Reactor: Backpressure and Reshaping Requests](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html).

Observe each stage of the chain:

```text
Repository -> operator buffer or queue -> inner processing -> subscriber
     ^                    ^                      ^
     |                    |                      |
  demand A             demand B               demand C
```

These demands can differ while the pipeline still complies with the protocol. Thus, the final subscriber processing only one element at a time does not prove upstream holds only one element.

### 3.1. limitRate Shapes Requests, Not Total Results

`limitRate` splits large demand into smaller requests upstream. The variant with `lowTide=0` requests in batches of `highTide`; it does not limit the total number of source elements. [Reactor: Request Reshaping Operators](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html).

```java
Flux<Product> products = repository.findAll()
        .limitRate(32, 0);
```

The number 32 in the example is a value chosen to observe behavior, not an optimal setting for every database. Nor does it mean reading only 32 products and stopping.

### 3.2. Concurrency and Prefetch Must Be Chosen per Processing Step

Suppose `writer.write(product)` returns a `Mono<Void>` that completes once the write target has processed the product:

```java
Mono<Void> sequential = repository.findAll()
        .limitRate(32, 0)
        .concatMap(writer::write, 1)
        .then();
```

This pattern chains writes in order rather than manually subscribing per element. The prefetch parameter of the composition step and the request limit toward the repository are two separate choices.

If switching to concurrent processing, also evaluate the number of in-flight tasks, result ordering, connection pools, and write-target limits. Do not pick concurrency solely from the number of products to export.

## 4. Usage Patterns That Can Accumulate Data

A reactive pipeline can still retain large amounts of data if the application explicitly asks to collect or sort all results.

| Usage | What to Evaluate |
| --- | --- |
| `collectList()` on a large source | List grows with the number of elements read |
| In-pipeline sorting | May need to retain data to determine order |
| Queues across asynchronous steps | Prefetch, queued element count, and element size |
| Buffering for a slower downstream | Maximum capacity and policy when full |
| Unbounded subscriber demand | Do preceding operators maintain reasonable bounds? |

Do not add `onBackpressureBuffer()` as a default fix for every slow-destination situation. If the source already honors demand, understand why the pipeline still needs a buffer and what bounds that buffer has.

For business data, drop policies must also make sense. Dropping an inventory update or an accounting voucher line is not the same as dropping a status display sample that can be superseded by a newer value.

Similarly, `take(20)` in the pipeline does not prove the database only scans or sends 20 records. R2DBC distinguishes flow control from query result limits; `fetchSize` is also a hint that a driver may choose not to apply. [R2DBC: Performance Hints](https://r2dbc.io/spec/1.0.0.RELEASE/spec/html/#statements.performance).

## 5. Cancellation Differs from Completion and Error

A subscriber can cancel a subscription when it no longer needs data. According to Reactive Streams, cancellation propagation can have latency; do not assume calling cancel synchronously halts all remote work. [Reactive Streams: Cancellation Rules](https://github.com/reactive-streams/reactive-streams-jvm/blob/v1.0.4/README.md).

Three outcomes must be distinguished in operations:

| Situation | Observed Meaning |
| --- | --- |
| Completion | Source finished successfully per that stream segment's contract |
| Error | Stream segment terminated with an error |
| Cancellation | Consumer requested stopping the subscription |

Do not rely on `onComplete` as the sole condition for releasing resources. A cancelled read may never pass through the source's completion branch.

### 5.1. Cancelling at the Subscription Management Boundary

In a background process that manages its own subscription, Reactor can return a `Disposable` for the caller to hold and cancel:

```java
reactor.core.Disposable handle = service.readProducts()
        .subscribe(
                product -> System.out.println(product.id()),
                error -> System.err.println(error.getMessage()));

// When the orchestrating process determines results are no longer needed:
handle.dispose();
```

This is an example at a boundary with an explicit subscription owner. For a framework-managed reactive request, typically return the publisher to the framework so cancellation propagates through the same chain.

Do not create an internal subscription inside a service just to run background work and return `Mono.empty()` outside. In that case, cancelling the returned publisher no longer represents the detached task.

### 5.2. Operators Can Proactively Cancel Upstream

Example taking part of a catalog:

```java
Flux<Product> preview = service.readProducts().take(10);
```

The receiver of `preview` sees completion after enough elements, while the source upstream of `take` receives cancellation. Therefore, specify exact observation hook placement when reading complete or cancel logs.

Do not infer business causes solely from cancellation: a user might have stopped, an operator might have received enough data, or another step might no longer need the source.

## 6. Repository Example: Keeping Read and Write Streams in One Pipeline

The examples use Java 17, Reactor, and compatible Spring Data R2DBC. Each public type resides in its own Java file in package `example.streaming`; snippets omit the package line. The application needs matching driver, database, schema, and repository scanning configuration.

### 6.1. Entity and Repository

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Column;
import org.springframework.data.relational.core.mapping.Table;

@Table("products")
public record Product(
        @Id Long id,
        String name,
        @Column("price_in_cents") long priceInCents) {
}
```

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import org.springframework.data.repository.reactive.ReactiveSortingRepository;

public interface ProductRepository
        extends ReactiveCrudRepository<Product, Long>,
                ReactiveSortingRepository<Product, Long> {
}
```

The illustrative model assumes a table with columns `id`, `name`, and `price_in_cents` of compatible types and non-null read data. Mapping for another store must be designed separately.

### 6.2. Write Target Contract

```java
import reactor.core.publisher.Mono;

public interface ProductWriter {

    Mono<Void> write(Product product);
}
```

`write` must return a publisher representing the actual work. If an implementation spawns a detached background task and returns completion immediately, the service's composition step can no longer await that work.

### 6.3. Service Without Self-Subscribing

```java
import org.springframework.data.domain.Sort;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class ProductExportService {

    private static final System.Logger LOGGER =
            System.getLogger(ProductExportService.class.getName());

    private final ProductRepository repository;
    private final ProductWriter writer;

    public ProductExportService(
            ProductRepository repository,
            ProductWriter writer) {
        this.repository = repository;
        this.writer = writer;
    }

    public Flux<Product> readProducts() {
        return repository.findAll(Sort.by("id"))
                .doOnRequest(amount -> LOGGER.log(
                        System.Logger.Level.DEBUG,
                        "Demand at repository boundary: {0}", amount))
                .doOnCancel(() -> LOGGER.log(
                        System.Logger.Level.DEBUG,
                        "Received cancellation request for read source"))
                .limitRate(32, 0);
    }

    public Mono<Void> export() {
        return Mono.defer(() -> {
            long startedAt = System.nanoTime();

            return readProducts()
                    .concatMap(writer::write, 1)
                    .then()
                    .doFinally(signal -> LOGGER.log(
                            System.Logger.Level.DEBUG,
                            "Export finished: signal={0}, elapsedNanos={1}",
                            signal, System.nanoTime() - startedAt));
        });
    }
}
```

The service accepts a repository and writer provided by the application. It returns publishers so the orchestrator can observe errors, completion, and propagate cancellation.

`doOnRequest` here only observes demand at the exact boundary where the hook is placed. It does not count network round-trips or database rows scanned.

`doFinally` measures the lifecycle of the export run. That log does not confirm that all lower-level resources have finished closing asynchronously.

## 7. doFinally Observes Termination; It Does Not Replace All Cleanup

`doFinally` receives the signal type when the stream completes, errors, or is cancelled. It suits brief side effects such as recording metrics or finishing timing measurements. [Reactor: Using Resources and Finally](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html#_using_resources_and_the_finally_block).

Avoid two common mistakes:

1. Using only `doOnComplete` and forgetting errors and cancellation.
2. Calling an asynchronous close API inside the hook without composing the closing publisher into the resource lifecycle.

An incorrect R2DBC connection management example, assuming `connection` is in scope:

```java
Flux<Product> rows = readRows(connection)
        .doFinally(signal -> connection.close());
```

`Connection.close()` returns a publisher. Discarding that publisher does not indicate that the close operation was executed and awaited to completion.

Calling `subscribe()` manually for the close inside the hook also detaches cleanup into a separate lifecycle. When asynchronous work must be bound to completion, error, and cancellation, use an appropriate resource management mechanism such as `usingWhen`.

Operator placement also affects what you observe. A hook before `take` can see cancel while a hook after it sees complete; do not treat those two logs as contradictory.

## 8. Managing Resources According to Ownership

Before writing close logic, determine who opened the resource and who is responsible for releasing it.

| Resource | Owner to Consider |
| --- | --- |
| Connection of a configured repository or template | Spring infrastructure and corresponding driver |
| Connection acquired directly by lower-level code for dedicated use | The code scope directly owning the connection |
| Connection bound to a transaction | Transaction manager and framework resource-access mechanism |
| Subscriber created directly by the application | Component holding the subscription handle |
| Shared scheduler or client | Bean or application lifecycle, not assumed to be one request |

Do not grab a framework connection and close it manually per entity as if it were a private connection. With Spring R2DBC, `ConnectionFactoryUtils` supports connections bound to the subscriber context; Spring clients use corresponding mechanisms to participate in transactions. [Spring Framework: Controlling Database Connections](https://docs.spring.io/spring-framework/reference/data-access/r2dbc.html#r2dbc-connections).

Similarly, cancelling one subscription is not a reason to close the entire `ConnectionFactory`, pool, or client shared across other requests.

With connection pools, ending usage of a connection may return it to the pool rather than closing the physical socket immediately. When investigating leaks, monitor borrowed resource counts and how the pool manages lifecycles, not merely open socket counts.

A slow reading stream can also hold a connection for a long time even without accumulating many entities. Backpressure helps regulate data flow, yet does not automatically solve a task holding a resource too long.

## 9. usingWhen for Asynchronously Closed Resources

`Flux.usingWhen` binds a per-subscription acquired resource to the publisher using it and to asynchronous cleanup branches. The full variant lets you specify complete, error, and cancel handlers; steps still needing the open resource must remain inside the resource-usage scope. [Flux.usingWhen API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html#usingWhen-org.reactivestreams.Publisher-java.util.function.Function-java.util.function.Function-java.util.function.BiFunction-java.util.function.Function-).

The following example intentionally uses the R2DBC SPI directly to illustrate **dedicated connection ownership**, not how `ProductRepository` closes connections manually. It is not presented as an operation participating in a Spring-managed transaction.

```java
import io.r2dbc.spi.Connection;
import io.r2dbc.spi.ConnectionFactory;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class DirectProductReader {

    private final ConnectionFactory connectionFactory;

    public DirectProductReader(ConnectionFactory connectionFactory) {
        this.connectionFactory = connectionFactory;
    }

    public Flux<Product> readAll() {
        return Flux.usingWhen(
                Mono.defer(() -> Mono.from(connectionFactory.create())),
                this::readRows,
                this::close,
                (connection, failure) -> close(connection),
                this::close);
    }

    private Flux<Product> readRows(Connection connection) {
        String sql = "SELECT id, name, price_in_cents "
                + "FROM products ORDER BY id";

        return Flux.from(connection.createStatement(sql).execute())
                .concatMap(result -> result.map((row, metadata) ->
                        new Product(
                                row.get("id", Long.class),
                                row.get("name", String.class),
                                row.get("price_in_cents", Long.class))));
    }

    private Mono<Void> close(Connection connection) {
        return Mono.from(connection.close());
    }
}
```

The example assumes the driver returns numeric columns as `Long` compatible with the chosen schema. Row values are extracted inside the mapper and converted into `Product`; do not retain the row object to read after the result lifecycle.

R2DBC requires closing connections to release associated resources; `close()` provides a publisher describing that process. [R2DBC: Closing Connections](https://r2dbc.io/spec/1.0.0.RELEASE/spec/html/#connections.close).

All three cleanup branches in the sample simply close the connection because the example only reads data and manages no separate transaction. If the resource also involves commit or rollback semantics, design the branches according to the corresponding transaction contract; do not copy simple closing into a transaction implementation.

Cleanup can also fail. In operations, distinguish read errors, cancellation errors, and release errors; do not treat merely invoking a cleanup function as proof that closing completed successfully.

## 10. Timeouts, Cancellation, and Write Outcomes

Reactor-layer timeouts, database statement execution limits, and connection-acquisition wait times are distinct policies.

For example:

```java
Flux<Product> guarded = service.readProducts()
        .timeout(java.time.Duration.ofSeconds(5));
```

With `Flux.timeout(Duration)`, the wait interval applies to the first signal and subsequent elements; it is not simply an overall deadline for the entire read job. When selecting timeouts, state explicitly which stage of the pipeline you are bounding. [Flux.timeout API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html#timeout-java.time.Duration-).

If a subscriber stops waiting after a write operation, do not automatically conclude the database wrote nothing. Work may already have been sent or partial effects may have occurred before the cancel signal arrived.

For Spring's `TransactionalOperator`, the documentation notes that cancellation triggers rollback since Spring Framework 5.3 and cautions that operators such as `take`, `next`, or `timeout` can emit cancellation. For a multi-element stream's transaction to commit, full consumption of the transactional publisher's output must be considered. [Spring Framework: Cancel Signals](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html#tx-prog-operator-cancel).

That does not mean all writes outside a transaction are undone. Before retrying a cancelled or timed-out task, know:

- Which operations may already have produced side effects.
- Whether a transaction actually enclosed that pipeline.
- How commit or rollback outcomes were observed.
- Whether the command is safe to re-run or needs an identifier to prevent duplicate execution.

In particular, do not append `take(1)` onto a multi-element transactional publisher just to grab one value and assume the rest of the work will commit.

## 11. Resources Inside Discarded Elements and Memory Bounds

Besides connections, some pipelines use objects with special lifecycles such as reference-counted buffers or off-heap data. With such types, elements prefetched and then discarded on cancellation may require dedicated cleanup hooks. Reactor provides hooks such as `doOnDiscard` for supported cases and operators. [Reactor: Objects That Need Cleanup](https://projectreactor.io/docs/core/release/reference/advancedFeatures/cleanup.html).

Do not apply a blanket release call to ordinary Java entities. `Product` in this lesson is ordinary data; connection ownership and ownership of a specialized buffer are two separate matters.

When a pipeline carries data needing manual release, clarify who owns each element after every step and whether hooks can run multiple times. A cleanup plan must fit the data type to avoid both resource leaks and double frees.

For capacity, estimate across the whole path:

```text
Memory currently retained
+ data already fetched or buffered by the driver
+ operator queues
+ data in currently running processing tasks
+ result collections explicitly gathered by the application
```

This is a component inventory, not a formula guaranteeing exact byte counts. Entity size, mapping, and driver behavior determine actual memory usage.

## 12. Testing Demand, Cancellation, and Cleanup

`StepVerifier` lets you specify demand and the signals to observe when a publisher executes. Test examples should include time limits and distinguish when the subscriber cancelled from when cleanup actually finished. [Reactor: Testing](https://projectreactor.io/docs/core/release/reference/testing.html).

The snippets below are practice guides, not project test run reports. They use JUnit Jupiter and `reactor-test`; build or driver configurations are omitted.

### 12.1. Requesting Partial Data Then Cancelling

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertTrue;

public class DemandAndCancelTest {

    @Test
    void requestsOnlyTheObservedPartThenCancels() {
        AtomicBoolean cancelled = new AtomicBoolean();
        Flux<Integer> source = Flux.range(1, 100)
                .doOnCancel(() -> cancelled.set(true));

        StepVerifier.create(source, 0)
                .thenRequest(2)
                .expectNext(1, 2)
                .thenRequest(1)
                .expectNext(3)
                .thenCancel()
                .verify(Duration.ofSeconds(5));

        assertTrue(cancelled.get());
    }
}
```

The source in the test is a synchronous `Flux` for observing the protocol, not a database. The test does not prove a real driver fetches strictly three rows over the network.

### 12.2. Separately Observing That Cleanup Ran

An example simulating a resource and a release branch with its own completion signal:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

public class ResourceCancellationTest {

    @Test
    void releasesAnAcquiredResourceAfterCancellation() {
        AtomicInteger releases = new AtomicInteger();
        Sinks.Empty<Void> released = Sinks.empty();

        Function<String, Mono<Void>> cleanup = resource ->
                Mono.fromRunnable(() -> {
                    releases.incrementAndGet();
                    released.tryEmitEmpty();
                });

        Flux<Integer> scoped = Flux.usingWhen(
                Mono.just("demo-resource"),
                resource -> Flux.range(1, 100),
                cleanup,
                (resource, failure) -> cleanup.apply(resource),
                cleanup);

        StepVerifier.create(scoped, 0)
                .thenRequest(2)
                .expectNext(1, 2)
                .thenCancel()
                .verify(Duration.ofSeconds(5));

        StepVerifier.create(released.asMono())
                .expectComplete()
                .verify(Duration.ofSeconds(5));

        assertEquals(1, releases.get());
    }
}
```

This simulates the release mechanism, not a real connection-close test. With real asynchronous cleanup, observe completion signals or appropriate metrics rather than concluding completion immediately after calling cancel.

### 12.3. Integration Checks with Store and Pool

| Scenario | Evidence to Look For |
| --- | --- |
| Read all results | Stream completes and borrowed resources return to expected levels |
| Take partial slice then cancel | Cancellation reaches the source and resources are eventually released |
| Mapping or writer signals error | Connections or child tasks are not held indefinitely |
| Very slow consumer | Queues, in-flight tasks, and connection hold times remain bounded as chosen |
| Timeout before first element | Distinguish pool wait, query wait, and connection errors |
| Cleanup fails or lags | Dedicated observability exists for diagnosis |
| Cancel inside a transaction | Verify rollback behavior per actual configuration |
| Multiple subscriptions | Each run has proper resource scope without mixing private connections |

## 13. Applied Exercise

Build a job reading a catalog via `ProductRepository`, writing with a `ProductWriter` having controllable latency, and returning the publisher to an orchestrating component.

Run three passes: read to completion, stop partway through the data, and have the writer signal an error. For each pass, record demand at a chosen boundary, active task counts, terminal signals, and resource release.

Then explain:

1. Why `limitRate(32, 0)` is not equivalent to a query returning only 32 products?
2. Why completion after `take` can coincide with cancellation at the source?
3. Why you should not rely solely on `doOnComplete` to manage connections?
4. When does the application own closing resources versus when does the framework own it?
5. Why a timeout on a write operation is insufficient by itself to decide retrying will not cause duplicate effects?

A clear design identifies demand at every stage, the path of cancellation, and resource ownership. Those three aspects enable reactive repositories to coordinate properly with drivers and consumer layers when data is large, receivers are slow, or tasks are stopped mid-flight.
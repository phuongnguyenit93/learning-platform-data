# Backpressure, Fetch Size, and Consuming Large Result Sets

Reactive Spring Data Neo4j (SDN) returns results as Reactive Streams publishers, typically used via Project Reactor with **Flux** and **Mono**. This delivery model lets an application consume results according to subscriber demand instead of forcing the entire graph into memory. However, a reactive pipeline only truly controls the volume of data in flight when backpressure is preserved end-to-end from the subscriber, through operators, down to the Neo4j Java Driver.

Three concepts must be distinguished: **backpressure**, **fetch size**, and **result size**. Backpressure controls how many elements downstream is currently requesting. In the `Session`/`AsyncSession` APIs, fetch size governs how many records the driver asks the server to send in one batch. Result size is the total number of records the Cypher query can return. Adjusting one setting does not automatically constrain the other two.

This lesson covers how to safely read a large `Flux`, how demand is regulated in the reactive driver and how it differs from imperative/async fetch size, how to avoid operators that accumulate data, and how to manage transactions and connection resources throughout the subscription lifecycle.

## Reactive Streams and Backpressure

In Reactive Streams, a subscriber does not merely receive data. The subscriber can request the number of elements it is ready to process via **Subscription.request(n)**. The publisher emits data according to the received demand, within the publisher's contract bounds.

For example, a subscriber requesting one element at a time:

~~~text
Subscriber
   |
   | request(1)
   v
Reactor pipeline
   |
   | demand propagates upstream
   v
Reactive Neo4j Driver
   |
   | demand throttles record pulling from server
   v
Neo4j
~~~

If downstream processes slowly, backpressure slows down fetching additional data from upstream. This reduces the number of records queued in buffers. If an operator or subscriber issues unbounded demand and buffers all results itself, this benefit can be lost.

In reactive SDN, repositories typically return `Flux` for multiple results and `Mono` for at most one result:

~~~java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface PersonRepository
        extends ReactiveNeo4jRepository<Person, String> {

    Flux<Person> findByActiveTrue();

    Mono<Person> findOneByEmployeeCode(String employeeCode);
}
~~~

`Flux` can emit multiple `Person` entities according to subscriber demand. `Mono` represents at most one result. Using `Flux` does not mean all results are held in RAM; how downstream consumes the stream determines whether streaming behavior is preserved.

## Reading Large Result Sets via ReactiveNeo4jClient

`ReactiveNeo4jClient` lets you write Cypher and map each record to a DTO. For example, reading employee codes and names in a deterministic order:

~~~java
public record PersonSummary(
    String employeeCode,
    String fullName
) {
}
~~~

~~~java
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import org.springframework.stereotype.Repository;
import reactor.core.publisher.Flux;

@Repository
public class PersonStreamReader {

    private final ReactiveNeo4jClient client;

    public PersonStreamReader(ReactiveNeo4jClient client) {
        this.client = client;
    }

    public Flux<PersonSummary> streamActivePeople() {
        return client.query("""
                MATCH (p:Person)
                WHERE p.active = true
                RETURN p.employeeCode AS employeeCode,
                       p.fullName AS fullName
                ORDER BY p.employeeCode
                """)
            .fetchAs(PersonSummary.class)
            .mappedBy((typeSystem, record) -> new PersonSummary(
                record.get("employeeCode").asString(),
                record.get("fullName").asString()
            ))
            .all();
    }
}
~~~

The `all()` method returns `Flux<PersonSummary>`. Records are mapped as the subscriber consumes the publisher. Returning a DTO instead of an entity graph can reduce the amount of data transferred and mapped when the view only needs a few properties.

Keep `RETURN` narrow enough for the use case. `RETURN p` can trigger mapping the entity along with relationships according to query and mapping scope; if only two fields are needed, returning just those two fields reduces record size and conversion overhead.

## Backpressure on the Reactor Side

A backpressure-aware `Flux` lets operators throttle upstream demand. **limitRate(n)** splits downstream requests into smaller requests before forwarding them upstream:

~~~java
public Flux<PersonSummary> streamInControlledBatches() {
    return personStreamReader.streamActivePeople()
        .limitRate(128);
}
~~~

`limitRate(128)` regulates the request cadence Reactor sends upstream. It does not change the total number of records Cypher can return, nor is it equivalent to `LIMIT 128` in Cypher. If you only want at most 128 people, use `LIMIT` in the query.

Limits can be applied at multiple layers:

- `WHERE` reduces the number of matching nodes.
- `RETURN` selects only the required columns.
- `LIMIT` caps the total number of rows for a query.
- Backpressure regulates the rate and count of elements requested by downstream.
- Fetch size configures records per batch for `Session`/`AsyncSession`; reactive sessions use subscription demand.

Each layer solves a different problem. A query returning millions of rows can still be consumed as a stream, yet it still processes a large total volume of data and holds database resources for the required duration.

### Processing Elements One by One Without Blocking Threads

Each element can be transformed into an asynchronous operation using `concatMap` or `flatMap`:

~~~java
public Flux<ProcessedPerson> processPeople() {
    return personStreamReader.streamActivePeople()
        .concatMap(person ->
            enrichmentService.enrich(person)
        );
}
~~~

`concatMap` processes each inner publisher sequentially and preserves emission order. This is appropriate when downstream processing must limit in-flight work or depends on ordering.

If operations are independent and can run concurrently, `flatMap` lets you cap concurrency and prefetch:

~~~java
public Flux<ProcessedPerson> processPeopleConcurrently() {
    return personStreamReader.streamActivePeople()
        .flatMap(
            person -> enrichmentService.enrich(person),
            8,
            1
        );
}
~~~

Here concurrency is 8 active inner publishers and prefetch is 1 element per inner publisher. Choose these values based on latency and the resources each task consumes. Raising concurrency too high can increase concurrent requests, buffering, and load on the database or downstream services.

`publishOn` can also introduce queues between schedulers. When using operators with a prefetch parameter, choose a sensible size instead of increasing buffers unnecessarily:

~~~java
import reactor.core.scheduler.Schedulers;

public Flux<PersonSummary> processOnCpuScheduler() {
    return personStreamReader.streamActivePeople()
        .publishOn(Schedulers.parallel(), 64)
        .map(this::calculateSummary);
}
~~~

Only switch schedulers when there is a CPU-bound or work-isolation reason. Do not use `Schedulers.boundedElastic()` to hide blocking operations inside a reactive database pipeline; replace blocking operations with reactive APIs or isolate them intentionally.

## Fetch Size and the Reactive Driver's Pull Mechanism

In the imperative and async APIs of the Neo4j Java Driver, **fetch size** is the number of records requested per batch. It can be configured globally with **Config.Builder.withFetchSize(...)** or overridden per session with **SessionConfig.Builder.withFetchSize(...)**. These options apply to **Session** and **AsyncSession**.

With **Reactive Session**, batch sizing is driven by subscription demand. Therefore, do not treat **Config.Builder.withFetchSize(...)** as the fetch-batch knob for **ReactiveNeo4jClient**. In an SDN reactive pipeline, the subscriber and Reactor operators determine how much demand propagates upstream; the driver uses that demand to regulate pulling records from Neo4j.

This yields three distinct concepts to keep separate:

| Concept | Scope | Effect |
|---|---|---|
| **Subscription demand** | Reactive Streams | Number of elements downstream is currently requesting |
| **limitRate/prefetch** | Reactor pipeline | How requests propagated upstream are chunked and capped |
| **Driver fetch size** | Imperative or async Session/AsyncSession | Records per batch for those APIs; does not configure batching for Reactive Session |

None of these three concepts caps the total number of rows Cypher returns. If a query produces 500,000 rows, a reactive pipeline can still emit all 500,000 rows across multiple requests. Use **LIMIT** or filter predicates when you need to cap the total result count.

### Config.Builder.withFetchSize for Session and AsyncSession

The configuration snippet below illustrates fetch size for a `Driver` used with the imperative or async API:

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Config;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

Config config = Config.builder()
    .withFetchSize(512)
    .build();

Driver driver = GraphDatabase.driver(
    "neo4j://localhost:7687",
    AuthTokens.basic("neo4j", "password"),
    config
);
~~~

This is a standalone `Driver` configuration example for **Session** and **AsyncSession**. The value 512 does not tune Reactive Session batching. In a Spring Boot application that already auto-configures `Driver`, do not create a second `Driver` just to change settings for one use case. If an application uses both imperative/async and reactive APIs, understand the scope of fetch size before modifying shared configuration.

Do not copy example passwords into source code. Use external secrets/configuration and authentication mechanisms appropriate for the deployment environment.

### Tuning Demand and Operator Prefetch via Measurement

In a reactive pipeline, tune request sizes through backpressure-aware operators rather than relying on Driver fetch size. A record might contain just a few scalars or many nodes, relationships, and properties; thus, the same numeric demand can correspond to very different byte volumes.

When tuning:

1. Start with a simple pipeline and keep the query and test dataset constant.
2. Apply moderate **limitRate** or operator prefetch values.
3. Measure time to first record, throughput, and completion time.
4. Monitor heap memory, active connections, and connection hold duration.
5. Experiment with different demand, prefetch, and concurrency levels.
6. Repeat with multiple concurrent subscribers and representative record sizes.

Running many concurrent streams increases total buffering. You can approximate in-flight data from the number of active subscriptions, elements prefetched at each operator, and average record size. This is only an estimation model: the driver, protocol, and pipeline can retain data in various internal structures.

## Operators That Can Accumulate Data

A reactive pipeline can become memory-heavy if an operator must hold many or all elements before emitting results.

### collectList and collectMap

`collectList()` consumes the entire `Flux` and constructs a `List` containing every element:

~~~java
Mono<List<PersonSummary>> allPeople =
    personStreamReader.streamActivePeople()
        .collectList();
~~~

For small result sets, this is convenient. For hundreds of thousands or millions of records, the list can occupy substantial heap and trigger an `OutOfMemoryError`. `collectMap()` similarly buffers entries by key until upstream completes.

If downstream can handle records one at a time, keep the return type as `Flux<T>` and process elements incrementally. If the business requirement truly needs full aggregation, bound the input size or move aggregation into the database.

### sort and Unbounded Buffers

Operations that sort an entire `Flux` generally must collect all data before emitting in order. Do not sort a huge result set in memory if Neo4j can sort it with `ORDER BY`:

~~~cypher
MATCH (p:Person)
WHERE p.active = true
RETURN p.employeeCode AS employeeCode,
       p.fullName AS fullName
ORDER BY p.employeeCode;
~~~

An unbounded `onBackpressureBuffer()` can retain large numbers of elements when upstream produces faster than downstream consumes. With backpressure-capable sources like the reactive driver, prefer proper demand propagation. If buffering is necessary, set an explicit bound and define overflow behavior; never use an unbounded buffer to mask a slow downstream.

Do not use `onBackpressureDrop()` or `onBackpressureLatest()` on business query results if every record must be processed. Those operators can discard older records or replace unprocessed records with newer ones.

### publishOn, flatMap, and Prefetch

Asynchronous operators can maintain internal queues. A pipeline using `flatMap` with high concurrency and large prefetch can keep many inner publishers and pending elements alive simultaneously.

Lower concurrency, reduce prefetch, or use `concatMap` when concurrent work must be constrained. Do not raise these parameters just to boost a single benchmark's throughput; also verify heap stability and connection pool health under realistic load.

## Combining LIMIT, Pagination, and Streaming

Streaming does not replace every form of pagination. Choose a strategy based on how clients consume data:

| Need | Strategy |
|---|---|
| UI displaying a small page | Cypher `SKIP`/`LIMIT` or an appropriate pagination API |
| Streaming large data exports | `Flux` streaming with backpressure |
| Sequential per-record processing | `concatMap` or `limitRate` |
| Bounded parallel processing | `flatMap` with chosen concurrency/prefetch |
| Scanning very large, continuously updated data | Keyset/cursor pagination on a stable key |
| Only statistics or aggregates needed | Perform `count`, `collect`, or aggregation in Cypher where appropriate |

Example fetching a bounded page:

~~~java
public Flux<PersonSummary> findPage(long skip, long limit) {
    return client.query("""
            MATCH (p:Person)
            WHERE p.active = true
            RETURN p.employeeCode AS employeeCode,
                   p.fullName AS fullName
            ORDER BY p.employeeCode
            SKIP $skip
            LIMIT $limit
            """)
        .bind(skip).to("skip")
        .bind(limit).to("limit")
        .fetchAs(PersonSummary.class)
        .mappedBy((typeSystem, record) -> new PersonSummary(
            record.get("employeeCode").asString(),
            record.get("fullName").asString()
        ))
        .all();
}
~~~

This is a finite `Flux` bounded in Cypher by `LIMIT`. For deep pages, large offsets can become costly; consider keyset pagination based on `employeeCode` if business ordering permits.

For data exports, you do not need `collectList()` to assemble a large file or payload in memory. You can write element-by-element to a streaming-capable sink or process in bounded chunks. The sink must support backpressure or use a bounded buffer strategy so write speed never grows memory unboundedly.

## Transactions and Subscription Lifecycle

Reactive transactions are attached to the Reactor Context rather than relying on thread-locals like typical imperative management. Therefore, do not manually subscribe inside a service and return another publisher; doing so detaches the actual subscription from the pipeline managed by the transaction manager.

You can use `TransactionalOperator` to wrap a publisher:

~~~java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Flux;

public Flux<PersonSummary> streamInTransaction(
        TransactionalOperator transactionalOperator) {

    return personStreamReader.streamActivePeople()
        .as(transactionalOperator::transactional);
}
~~~

`TransactionalOperator` must be created from Neo4j's `ReactiveTransactionManager`. Database operations inside the publisher must use the same transaction manager and remain within the same Reactor Context.

A very long stream inside a single transaction can hold a connection and transaction open for a long time. This reduces connections available for other requests, extends transaction state retention, and can put pressure on the pool. For long-running export jobs, consider splitting into pages or chunks with short transactions rather than keeping a single long-lived transaction open.

When a subscriber cancels a subscription, the upstream publisher receives a cancel signal. The driver can stop pulling further records and release resources as the result/transaction closes along its lifecycle. Do not swallow cancellation or offload queries onto unmanaged manual subscriptions; let the pipeline complete or cancel cleanly.

Do not call `block()`, `blockFirst()`, or `blockLast()` on a WebFlux application's event-loop thread. These calls block the thread and break the benefits of the reactive model. Return publishers to the WebFlux framework or compose them into the caller's pipeline.

## Testing Backpressure and Cancellation

You can use Reactor Test's `StepVerifier` to verify that a publisher does not emit data before the subscriber requests it:

~~~java
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

@Test
void emitsOnlyWhenDemandArrives() {
    StepVerifier.create(personStreamReader.streamActivePeople(), 0)
        .thenRequest(1)
        .expectNextCount(1)
        .thenRequest(2)
        .expectNextCount(2)
        .thenCancel()
        .verify();
}
~~~

The test creates a subscriber with initial demand 0, then requests one element and two more elements. Finally, the subscriber cancels. This tests pipeline demand behavior at the Reactor level; to verify driver and database integration, run the same test against a Neo4j test instance or Testcontainers with fixtures containing at least three matching people.

Additional scenarios to test:

- Slow downstream while the query has many records.
- Cancelling the subscription after a few elements and confirming resources are released.
- Multiple concurrent subscriptions with varying demand, prefetch, and concurrency.
- Records containing more properties or relationships than typical cases.
- Pipelines with `publishOn` or `flatMap` with bounded prefetch/concurrency.
- Checking heap usage and connection pool metrics in a representative load test.

You can observe requests and stream lifecycle during development:

~~~java
return personStreamReader.streamActivePeople()
    .doOnRequest(n -> log.debug("Requested {} records", n))
    .doFinally(signal -> log.debug("Stream finished with {}", signal));
~~~

Do not log full record payloads for large data streams. Logging request counts, timings, completion/cancellation status, and query identifiers is sufficient for diagnostics without inflating I/O or exposing data.

## Common Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Assuming `Flux` always keeps memory low | Downstream operators can still collect all results | Inspect each operator and keep the pipeline streaming |
| Confusing fetch size with `LIMIT` | Query still returns an unbounded total number of records | Use Cypher `LIMIT` when capping total row count |
| Setting fetch size too high for `Session`/`AsyncSession` | Increases buffered data per batch in those APIs | Measure under realistic load; for reactive sessions tune demand and operator prefetch |
| Calling `collectList()` on millions of records | List consumes large heap or causes OOM | Process element-by-element or in bounded chunks |
| Using Reactor `sort()` on a large stream | Must hold many or all results before emitting | Push `ORDER BY` into Cypher |
| Using unbounded buffers | Memory grows when downstream is slow | Preserve backpressure or set bounded buffers |
| Excessive `flatMap` concurrency/prefetch | Many concurrent tasks and pending elements | Cap concurrency and prefetch |
| Calling `block()` on the WebFlux event loop | Blocks request-processing threads | Return `Mono`/`Flux` and compose pipelines |
| Calling `subscribe()` inside a service | Loses control over errors, cancellation, and transaction context | Return publishers to callers |
| Holding one transaction for a very long export | Holds connections and transaction state open | Split into chunks or pages with short transactions |
| Cancelling streams without lifecycle management | Can hold resources longer than necessary | Let the driver and transaction manager handle cancel/cleanup via publishers |

## Hands-On Exercises

With `PersonRepository` and the `Person` entity, complete the following:

1. Write a reactive repository method returning `Flux<Person>` for active employees.
2. Write a `ReactiveNeo4jClient` query returning only `employeeCode` and `fullName` mapped to a DTO.
3. Add `limitRate(128)` and observe upstream requests.
4. Use `concatMap` to process each `Person` sequentially.
5. Use `flatMap` with concurrency 8 and prefetch 1; compare with the sequential pipeline.
6. Use **Config.Builder.withFetchSize(...)** in a `Session`/`AsyncSession` example and verify that this setting does not govern `ReactiveSession`.
7. For a reactive query, compare demand levels via **limitRate** against **LIMIT** in Cypher while holding the dataset constant and varying each setting independently.
8. Try `collectList()` on a large dataset and compare memory usage with a per-record streaming pipeline.
9. Use `StepVerifier` to request elements incrementally, then cancel and verify the publisher terminates.
10. Wrap the publisher with `TransactionalOperator` and observe transaction/connection hold time during a long-running stream.
11. Design a bounded-chunk export flow to avoid holding the full result set in heap.
12. Write an integration/load test with multiple concurrent subscribers to select appropriate demand, operator prefetch, and concurrency settings.

When consuming large results from reactive Spring Data Neo4j, maintain controlled demand from subscriber to driver, tune **limitRate**, prefetch, and concurrency based on record size and concurrent load, and avoid operators that buffer the entire dataset in memory. Driver fetch size configured via `Config.Builder` applies to `Session`/`AsyncSession`; `ReactiveSession` regulates batching via subscription demand. Use `LIMIT` or cursors when bounding result sets, keep transaction durations reasonable, and let cancellation propagate through the pipeline to release resources.

Official references:

- [Spring Data Neo4j - Neo4jClient and ReactiveNeo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Neo4j Java Driver - Reactive programming](https://neo4j.com/docs/java-manual/current/reactive/)
- [Neo4j Java Driver API - Config.ConfigBuilder](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Config.ConfigBuilder.html)
- [Neo4j Java Driver API - SessionConfig.Builder](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/SessionConfig.Builder.html)
- [Project Reactor - Backpressure and request](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html)

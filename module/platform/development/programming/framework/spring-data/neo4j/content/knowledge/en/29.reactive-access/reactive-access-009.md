# Choosing Sequential or Bounded-Concurrency Processing for Write Operations

When writing multiple entities with reactive Spring Data Neo4j (SDN), how publishers are composed determines how many operations execute concurrently and the order in which results are emitted. `concatMap` processes operations one at a time, fitting cases where ordering matters or multiple changes target the same aggregate. `flatMap` lets multiple operations run concurrently; pass an explicit concurrency limit to control the number of in-flight requests to Neo4j.

Choosing the right operator also depends on transaction boundaries. A `concatMap` flow inside a single reactive transaction can keep sequential operations within one commit/rollback unit. Conversely, concurrent processing of independent records generally fits better when each record has its own transaction. Do not raise concurrency mechanically when multiple commands mutate the same node or relationship.

## 1. Reactive Writes Return Publishers

Reactive repositories use `Mono<T>` for single results and `Flux<T>` for streams of results. For example:

~~~java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface PersonRepository
        extends ReactiveNeo4jRepository<Person, Long> {
}
~~~

The `save` method returns a `Mono<Person>`. The write command only executes when the publisher is subscribed to; creating the publisher does not mean the data has already been saved.

~~~java
Mono<Person> saved = personRepository.save(person);
~~~

In a reactive pipeline, return the publisher to the caller or compose it into a larger pipeline. Do not call `subscribe()` manually inside a service just to launch the write, because that detaches the operation from the caller's error handling, backpressure, and transaction context lifecycle.

## 2. `concatMap`: Processing Each Operation in Order

`concatMap` subscribes to inner publishers in source element order and waits for the current inner publisher to complete before processing the next element. Consequently, at most one write operation from this chain runs at a time.

~~~java
import reactor.core.publisher.Flux;

public Flux<Person> saveSequentially(Flux<Person> incoming) {
    return incoming.concatMap(personRepository::save);
}
~~~

If the source emits `A`, `B`, `C`, the processing order is:

~~~text
save(A) completes -> save(B) completes -> save(C) completes
~~~

Characteristics of `concatMap`:

- Preserves processing order matching the source.
- Does not run inner publishers concurrently.
- Bounds active write operations in the chain to one.
- Fits when a later operation depends on the result or state created by an earlier operation.

For example, if every command updates the same `Account` node, serializing avoids having two commands in the same stream contend on updating that entity's version.

## 3. Placing `concatMap` Inside a Reactive Transaction

When a batch requires atomicity, you can place the transaction at the service level and use `concatMap` to process each element in the same pipeline:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Flux;

@Service
public class PersonImportService {

    private final PersonRepository people;

    public PersonImportService(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public Flux<Person> saveBatchInOrder(Flux<Person> incoming) {
        return incoming.concatMap(people::save);
    }
}
~~~

With reactive transaction management, the transaction is attached to the Reactor context and remains active while the publisher is subscribed, executing, and completing. SDN operations in the pipeline can participate in the same transaction. If an operation emits an error that propagates outward, the transaction can roll back the entire batch.

Keep batches reasonably bounded. A very long or unending stream inside a single transaction holds the transaction and resources open for a long time, increases contention, and makes rollbacks costly. You can split the source into finite batches, each forming an independent transaction unit.

Do not call `block()` or `subscribe()` inside a reactive transactional method. Doing so can cause work to run outside the pipeline or lose the transaction context.

## 4. `flatMap`: Allowing Multiple Operations to Run Concurrently

`flatMap` subscribes to multiple inner publishers before prior ones finish. This is an appropriate choice when records are independent and execution order does not need to be preserved:

~~~java
public Flux<Person> saveConcurrently(
        Flux<Person> incoming,
        int concurrency) {

    return incoming.flatMap(personRepository::save, concurrency);
}
~~~

The `concurrency` parameter caps how many inner publishers are subscribed to simultaneously. For example, `concurrency = 4` allows at most four save operations from this pipeline to be active at once.

Results may be emitted in completion order rather than input element order. If `save(C)` finishes before `save(A)`, result `C` may be emitted before `A`.

Do not use an unbounded `flatMap(mapper)` by default without assessing load. The overload accepting a concurrency argument bounds concurrent operations and reduces the risk of queuing excessive requests, transactions, or pending work in the driver.

## 5. Bounding Concurrency via Application Configuration

Concurrency should be a server-controlled configuration setting rather than accepting an arbitrary number from clients:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class PersonBatchService {

    private final PersonRepository people;
    private final int writeConcurrency;

    public PersonBatchService(
            PersonRepository people,
            @Value("${app.neo4j.write-concurrency:4}") int writeConcurrency) {
        this.people = people;
        this.writeConcurrency = writeConcurrency;
    }

    public Flux<Person> saveIndependent(Flux<Person> incoming) {
        return incoming.flatMap(people::save, writeConcurrency);
    }
}
~~~

Example configuration:

~~~yaml
app:
  neo4j:
    write-concurrency: 4
~~~

The value `4` is only an illustrative starting point. Suitable concurrency depends on connection pool size, Neo4j capacity, Cypher complexity, network latency, and data contention. Measure response times, active transactions, queue depth, and error rates before tuning.

Validate configuration at application startup to avoid zero or negative values:

~~~java
if (writeConcurrency < 1 || writeConcurrency > 16) {
    throw new IllegalArgumentException(
        "write-concurrency must be between 1 and 16"
    );
}
~~~

The upper bound `16` in the example is an application policy, not a fixed Neo4j or Reactor limit.

## 6. `flatMapSequential`: Emitting Results in Order While Running Concurrently

`flatMapSequential` subscribes to inner publishers concurrently like `flatMap`, while preserving result emission order matching the source element order:

~~~java
public Flux<Person> saveConcurrentlyInSourceOrder(
        Flux<Person> incoming,
        int concurrency) {

    return incoming.flatMapSequential(
        personRepository::save,
        concurrency
    );
}
~~~

Key distinctions:

| Operator | Inner Publisher Execution | Result Emission Order |
|---|---|---|
| `concatMap` | Sequential, one inner publisher at a time | Source order |
| `flatMap` | Concurrent up to concurrency limit | Completion order |
| `flatMapSequential` | Concurrent up to concurrency limit | Source order |

`flatMapSequential` does not serialize writes. Operations can still run concurrently and contend when updating the same data. Only use it when downstream requires source-ordered output while inner operations are independent and safe to execute in parallel.

## 7. Choosing Transaction Boundaries for Concurrent Writes

An important point is that `flatMap` does not automatically create a separate transaction per element. Transactions depend on how the publisher is invoked and the context it receives:

- If the entire pipeline sits inside a reactive `@Transactional` method, inner operations may join that active transaction.
- If each operation goes through a bean with a reactive `@Transactional` method and no outer transaction exists, each subscription can open its own transaction.
- If an outer transaction exists with `REQUIRED` propagation, the inner method normally joins that transaction rather than starting an independent one.

For independent records requiring concurrency, you can isolate a single write into a separate bean:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Component
public class PersonWriteUnit {

    private final PersonRepository people;

    public PersonWriteUnit(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public Mono<Person> saveOne(Person person) {
        return people.save(person);
    }
}
~~~

The orchestrator does not open a transaction wrapping the entire batch:

~~~java
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class ConcurrentPersonImportService {

    private final PersonWriteUnit writeUnit;

    public ConcurrentPersonImportService(PersonWriteUnit writeUnit) {
        this.writeUnit = writeUnit;
    }

    public Flux<Person> importIndependent(
            Flux<Person> incoming,
            int concurrency) {

        return incoming.flatMap(writeUnit::saveOne, concurrency);
    }
}
~~~

`PersonWriteUnit` is a distinct bean, so calls pass through the Spring proxy. With no outer transaction, each subscribed `saveOne` publisher can open its own transaction. Do not annotate `importIndependent` with `@Transactional` if the goal is per-record transactions; if an outer transaction is present, default `REQUIRED` propagation can cause all writes to join that shared transaction.

With this approach, records can commit independently. If one record fails, other already-committed records may remain in the database. This is not an all-or-nothing batch.

## 8. When to Share a Transaction vs. Use Separate Transactions?

| Business Requirement | Appropriate Structure | Consequence |
|---|---|---|
| Multiple changes must succeed or roll back together | Single reactive transaction, using `concatMap` | Atomic within the transaction scope |
| Independent nodes, partial commits acceptable | One transaction per write, using bounded `flatMap` | Potentially higher throughput; batch may partially complete |
| Multiple commands modify the same aggregate | Serialize by aggregate/key | Reduces contention and version conflicts |
| Must emit results in source order while writing independently | `flatMapSequential` with bounded concurrency | Output order preserved, execution remains concurrent |
| Very large dataset requiring batch commits | Split into finite batches and process batch-by-batch | Caps transaction lifetime and size |

Do not use one massive transaction merely to achieve atomicity across millions of records. Identify the true business unit that must commit together and break up the rest.

## 9. Avoiding Concurrent Updates to the Same Entity

Bounding concurrency does not automatically ensure safety when two elements reference the same node. If two publishers concurrently load an entity with `@Version`, modify it, and save, one operation can succeed while the other fails with `OptimisticLockingFailureException`.

For example, two commands updating the same `Person`:

~~~java
commands.flatMap(command -> personService.apply(command), 4);
~~~

If commands can share a `personKey`, they may execute concurrently against the same aggregate. Consider:

- Using `concatMap` if global stream command order must be preserved.
- Grouping commands by aggregate key and processing sequentially within each group, while allowing independent groups to run in parallel.
- Designing idempotent operations or using optimistic locking with an explicit conflict-handling policy.
- Defining constraints in Neo4j to protect data invariants that concurrent requests could violate.

A key-based pattern can be expressed as follows:

~~~java
commands
    .groupBy(PersonCommand::personKey)
    .flatMap(group -> group.concatMap(personService::apply), 4);
~~~

Commands for the same `personKey` are processed sequentially within that group; up to four groups can be processed concurrently. For sources with very high or unbounded key cardinality, consider group lifecycle and memory overhead of `groupBy`; do not use this pattern without controlling cardinality.

## 10. Backpressure and Load on Neo4j

Reactive Streams includes backpressure so downstream regulates how many elements upstream emits. However, backpressure does not replace resource limits at every layer:

- `flatMap` with high concurrency can still create many simultaneous transactions.
- The driver connection pool has its own limits; operations may wait for a connection.
- Heavy Cypher queries can overload Neo4j even when publisher concurrency is modest.
- A fast upstream can build up queues if the pipeline holds many pending elements.

Tune concurrency based on real measurements. Monitor latency, throughput, timeout errors, active connections, and server load. Raising concurrency can improve throughput up to a threshold; beyond that point, contention and queuing can increase latency.

If you need to write a large number of nodes following the same pattern, evaluate a single Cypher query accepting a list of maps and using `UNWIND` for batched writes. Batched queries reduce round trips, though batch size and transaction duration still need to be bounded.

## 11. Error Handling in Write Pipelines

By default, an error emitted from an inner publisher terminates the `flatMap` pipeline and cancels remaining in-flight publishers. With separate transactions, some other operations may already have committed before the error propagates. Thus, batch outcomes can represent partial success.

If business logic requires continuing with remaining elements and collecting per-record errors, convert errors into outcome values within the inner publisher scope:

~~~java
public Flux<WriteOutcome> writeAndCollectOutcomes(
        Flux<Person> incoming,
        int concurrency) {

    return incoming.flatMap(person ->
        writeUnit.saveOne(person)
            .map(saved -> WriteOutcome.success(person.getPersonKey()))
            .onErrorResume(error ->
                reactor.core.publisher.Mono.just(
                    WriteOutcome.failure(person.getPersonKey(), error.getMessage())
                )
            ),
        concurrency
    );
}
~~~

`WriteOutcome` is an application-defined result DTO. This converts per-element failures into data for downstream aggregation. Only use this when the business process allows partial success and you have identified which errors are safe to continue past. Do not swallow every exception; configuration errors, authentication failures, or severe system errors may require halting the entire pipeline.

Do not use `onErrorContinue` as a blanket way to ignore errors across all writes. Handle errors on the specific inner publisher so you know exactly which record failed and preserve transaction semantics.

## 12. Common Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Using unbounded `flatMap` for large batches | Too many concurrent transactions and requests | Pass configured bounded concurrency |
| Using `flatMap` while expecting source order | Results may emit in completion order | Use `concatMap` or `flatMapSequential` when output order matters |
| Assuming `flatMapSequential` executes sequentially | Inner publishers still run concurrently | Use `concatMap` when writes must be serialized |
| Putting `flatMap` inside a shared transaction while expecting per-record commits | Operations may join the same transaction | Place transaction boundaries on a separate writer bean with no outer transaction |
| Using `flatMap` for multiple commands mutating one aggregate | Increases optimistic locking conflicts or race conditions | Serialize by aggregate key or design conflict handling |
| Using one transaction for an unbounded stream | Holds transactions and resources too long | Split streams into finite batches |
| Calling `subscribe()` or `block()` inside services | Breaks backpressure, error propagation, and transaction context | Return `Mono`/`Flux` and compose pipelines |
| Assuming a batch with per-record transactions is all-or-nothing | Earlier records may commit before another fails | Choose a single shared transaction or accept partial success |
| Swallowing errors so the pipeline continues | Loses failed record info and system errors | Map errors into structured outcomes and continue only per policy |

## 13. Operator Selection Workflow

1. Determine whether operations are data-independent or modify the same aggregate.
2. Determine whether processing order, output order, or both must be preserved.
3. If sequential execution and a shared transaction are needed, use `concatMap` inside a bounded reactive transaction.
4. If operations are independent and can commit separately, use `flatMap` with configured and measured concurrency.
5. If only result emission order matters while independent operations run concurrently, consider `flatMapSequential`.
6. Place transaction boundaries carefully; do not let an outer transaction accidentally pull independent writes into one shared transaction.
7. Define an error policy: full rollback, fail-fast on first error, or per-record outcome reporting.
8. Test under load, optimistic locking conflicts, partial failures, and pipeline cancellation.

## 14. Self-Check

1. How does `concatMap` differ from `flatMap` in how it subscribes to inner publishers?
2. Why should `flatMap` take a concurrency parameter when writing to Neo4j?
3. Which order does `flatMapSequential` preserve, and does it serialize write operations?
4. When does a reactive transaction wrap an entire pipeline?
5. Why does each independent write need its own transaction boundary when using bounded concurrency?
6. What can happen when multiple publishers concurrently update an entity with `@Version`?
7. Why can a batch using per-record transactions succeed only partially?
8. When should you use `groupBy(...).concatMap(...)`?

Choose `concatMap` when writes must be serialized and ordered; choose `flatMap` with bounded concurrency when independent operations can run in separate transactions; use `flatMapSequential` when only output emission order needs to be preserved during concurrent execution. The final choice must align with the aggregate being updated, transaction boundaries, and business partial-failure policies.

# RxJava3CrudRepository and RxJava3SortingRepository by Supporting Module

## 1. Goals and Scope

In the **Reactive Repositories** chapter of the **Spring Data Commons** module, this lesson explains how to declare repositories using RxJava 3 for CRUD and sorting data.

After this lesson, you should be able to:

- Combine `RxJava3CrudRepository` and `RxJava3SortingRepository` properly.
- Read the contracts of `Single`, `Maybe`, `Flowable`, and `Completable`.
- Choose a module that supports the corresponding reactive repositories.
- Compose read, modify, and save operations without detaching the subscription.
- Distinguish between sorting, result limiting, and pagination.
- Test values, empty cases, and error signals.

The primary example uses reactive MongoDB. The Cassandra comparison shows that a common abstraction does not eliminate the query limitations of each data store.

## 2. Commons Defines the Contract; Modules Provide the Implementation

The two interfaces belong to this package:

~~~java
import org.springframework.data.repository.reactive.RxJava3CrudRepository;
import org.springframework.data.repository.reactive.RxJava3SortingRepository;
~~~

They belong to Spring Data Commons, but Commons does not create database connections or implement queries for every store on its own.

You can visualize the layers as:

~~~text
Application repository using RxJava 3 types
    -> repository factory of the supporting reactive module
    -> mapping and query execution of the module
    -> driver, connection, and database
~~~

Merely compiling an interface only proves that the Java types are valid. To use it at runtime, you also need the right module, driver, repository infrastructure, and connection configuration.

A library having a reactive API does not automatically mean it provides every kind of reactive repository. Always read the documentation of the module and version in use.

### 2.1. Two Published Supporting Module Examples

| Module | Documented Support | Limitations to Keep Clear |
| --- | --- | --- |
| Spring Data MongoDB reactive | Repositories use RxJava 3 interfaces and convert wrappers via reactive infrastructure | Requires the MongoDB Reactive Streams driver; queries and indexes follow MongoDB |
| Spring Data Cassandra reactive | Repositories can use RxJava 3 interfaces | Queries, ordering, and pagination follow the Cassandra data model |

The MongoDB documentation lists the two RxJava 3 interfaces and describes wrapper conversion behind the repository. See [Spring Data MongoDB: Repositories](https://docs.spring.io/spring-data/mongodb/reference/mongodb/repositories/repositories.html).

The Cassandra documentation also lists them under reactive repositories. See [Spring Data Cassandra: Reactive Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html#cassandra.reactive.repositories).

Do not infer from the table that an arbitrary sorting query has the same execution capability on both stores.

### 2.2. Wrapping Blocking Calls Does Not Change the Driver

The following example only wraps a synchronous call:

~~~java
Single.fromCallable(() -> blockingRepository.findById(id));
~~~

It does not turn `blockingRepository` into an RxJava 3 repository provided by a reactive module. Even if executed on another scheduler, the underlying database call can still occupy a thread waiting on I/O.

Distinguish between changing return types or switching threads versus using a data access path designed by the module to be reactive.

## 3. CRUD and Sorting Must Be Combined Explicitly

A repository with both capability groups:

~~~java
public interface CustomerRepository
        extends RxJava3CrudRepository<Customer, String>,
                RxJava3SortingRepository<Customer, String> {
}
~~~

Starting with Spring Data 3.0, sorting repositories no longer automatically extend the corresponding CRUD repository. Therefore, extending only `RxJava3SortingRepository` does not automatically provide `save`, `findById`, or `deleteById`.

See [Spring Data Commons: Defining Repository Interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html).

If you want to reuse this combination across multiple repositories, you can declare a base interface:

~~~java
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.reactive.RxJava3CrudRepository;
import org.springframework.data.repository.reactive.RxJava3SortingRepository;

@NoRepositoryBean
public interface RxCrudAndSortRepository<T, ID>
        extends RxJava3CrudRepository<T, ID>,
                RxJava3SortingRepository<T, ID> {
}
~~~

Then concrete repositories extend this base interface. `@NoRepositoryBean` indicates that this is an intermediate interface, not yet a repository for a specific domain type.

Do not also extend synchronous `CrudRepository` in the same interface just to obtain CRUD: methods with the same name and parameters may have incompatible return types.

## 4. Reading RxJava 3 Types Accurately

Imports used in this lesson:

~~~java
import io.reactivex.rxjava3.core.Completable;
import io.reactivex.rxjava3.core.Flowable;
import io.reactivex.rxjava3.core.Maybe;
import io.reactivex.rxjava3.core.Single;
~~~

These use a different package from RxJava 2. You need an RxJava 3 dependency compatible with the Spring Data version in use, typically identified by the coordinate `io.reactivex.rxjava3:rxjava`.

| Type | Success Result Contract | Suitable Examples |
| --- | --- | --- |
| `Single<T>` | Exactly one value | Saved entity, count, existence check |
| `Maybe<T>` | One value or empty completion | Find by ID that may not be found |
| `Flowable<T>` | Zero to many elements, supports backpressure | Multiple entities |
| `Completable` | Completion without a data value | Delete operations |

Each type can also terminate with an error. Do not use a `null` value to simulate an empty result in RxJava streams.

With `Maybe`, a not-found lookup takes the empty completion branch. With `Single`, the success contract requires a value. Thus, the return type choice dictates how callers must handle the result.

For custom queries, a single-element return type does not turn a non-unique condition into a unique one. If a query yields multiple results when the contract allows at most one, handle it according to the error and module rules.

## 5. CRUD Signatures to Know

Representative methods of `RxJava3CrudRepository<T, ID>`:

| Method | Return Type |
| --- | --- |
| `save(S entity)`, where `S extends T` | `Single<S>` |
| `saveAll(Iterable<S> entities)` | `Flowable<S>` |
| `saveAll(Flowable<S> entityStream)` | `Flowable<S>` |
| `findById(ID id)` | `Maybe<T>` |
| `findById(Single<ID> id)` | `Maybe<T>` |
| `existsById(ID id)` | `Single<Boolean>` |
| `findAll()`, `findAllById(...)` | `Flowable<T>` |
| `count()` | `Single<Long>` |
| `deleteById(ID id)`, `delete(T entity)` | `Completable` |

Use the entity returned from `save` for the next step; the save path may return an updated instance different from the input object.

`findAllById` may return fewer elements than the number of input IDs if some IDs do not exist, and does not guarantee preserving the order of the supplied IDs.

`Completable` from `deleteById` does not carry the count of deleted records. Missing IDs may be ignored according to the method contract.

See [RxJava3CrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/reactive/RxJava3CrudRepository.html).

Reactive parameter types must also be read according to the exact overload. For example, `saveAll` in the table accepts `Flowable`; not every RxJava wrapper can be passed directly into that parameter.

## 6. MongoDB Example: Model, Repository, and Infrastructure

### 6.1. Minimal Model

The example uses an immutable record with an application-assigned ID:

~~~java
package com.example.rxcustomers;

import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("rx_customers")
public record Customer(
        @Id String id,
        String displayName,
        boolean active) {

    public Customer {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(displayName, "displayName");

        if (id.isBlank() || displayName.isBlank()) {
            throw new IllegalArgumentException(
                    "id and displayName must not be blank");
        }
    }

    public Customer renameTo(String nextName) {
        return new Customer(id, nextName, active);
    }
}
~~~

The public types in the example reside in separate Java files when placed in a project. The example assumes Java 17 or higher and a Spring Data version supporting record mapping accordingly.

### 6.2. Repository with CRUD, Sorting, and Derived Query

~~~java
package com.example.rxcustomers;

import io.reactivex.rxjava3.core.Flowable;

import org.springframework.data.domain.Sort;
import org.springframework.data.repository.reactive.RxJava3CrudRepository;
import org.springframework.data.repository.reactive.RxJava3SortingRepository;

public interface CustomerRepository
        extends RxJava3CrudRepository<Customer, String>,
                RxJava3SortingRepository<Customer, String> {

    Flowable<Customer> findByActive(
            boolean active,
            Sort sort);
}
~~~

The derived query here uses MongoDB repository capabilities. Commons provides the shared abstraction, while the module parses and executes the query according to the store.

### 6.3. Explicit Reactive MongoDB Configuration

The application requires the reactive MongoDB module dependency, the MongoDB Reactive Streams driver, and compatible RxJava 3. Minimal configuration:

~~~java
package com.example.rxcustomers;

import com.mongodb.reactivestreams.client.MongoClient;
import com.mongodb.reactivestreams.client.MongoClients;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import org.springframework.data.mongodb.repository.config.EnableReactiveMongoRepositories;

@Configuration
@EnableReactiveMongoRepositories(
        basePackageClasses = CustomerRepository.class)
public class MongoRxConfiguration {

    @Bean(destroyMethod = "close")
    public MongoClient mongoClient() {
        return MongoClients.create(
                "mongodb://localhost:27017");
    }

    @Bean
    public ReactiveMongoTemplate reactiveMongoTemplate(
            MongoClient mongoClient) {

        return new ReactiveMongoTemplate(
                mongoClient,
                "rx_repository_demo");
    }
}
~~~

Note the `MongoClient` import from the `com.mongodb.reactivestreams.client` package. A synchronous client with a similar class name cannot replace this reactive infrastructure.

The configuration uses a local demonstration database. If the project already has auto-configuration or its own client configuration, integrate according to the project structure rather than creating duplicate beans.

When multiple Spring Data modules are present, use explicit mapping and scan scopes so repositories are bound to the right factory.

## 7. Composing Read, Modify, and Save Operations

### 7.1. Turning the Not-Found Branch into a Business Error

An application exception:

~~~java
package com.example.rxcustomers;

public class CustomerNotFoundException
        extends RuntimeException {

    public CustomerNotFoundException(String id) {
        super("Customer not found: " + id);
    }
}
~~~

The service returns the reactive chain to the caller:

~~~java
package com.example.rxcustomers;

import io.reactivex.rxjava3.core.Completable;
import io.reactivex.rxjava3.core.Flowable;
import io.reactivex.rxjava3.core.Single;

import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Single<Customer> requireById(String id) {
        return Single.defer(() ->
                repository.findById(id)
                        .switchIfEmpty(Single.error(
                                new CustomerNotFoundException(id))));
    }

    public Single<Customer> rename(
            String id,
            String nextName) {

        return requireById(id)
                .flatMap(customer ->
                        repository.save(
                                customer.renameTo(nextName)));
    }

    public Completable removeIfPresent(String id) {
        return repository.deleteById(id);
    }

    public Flowable<Customer> activeCustomers() {
        Sort sort = Sort.by(
                Sort.Order.asc("displayName"),
                Sort.Order.asc("id"));

        return repository.findByActive(true, sort);
    }
}
~~~

`requireById` intentionally shifts the contract from "zero or one customer" to "one customer or error". You do not need to change the repository's `findById` signature from `Maybe` to `Single`.

`Single.defer` defers creating the inner source until subscription time. If calling the repository inside throws due to invalid arguments, the error is also routed into that source's execution.

`rename` constructs a new `Customer` and chains the save publisher using `flatMap`. The caller receives the saved result rather than a locally constructed object assumed to be the result.

### 7.2. Do Not Detach Subscriptions Inside Services

An approach that breaks linkage:

~~~java
repository.save(customer).subscribe();
return Single.just(customer);
~~~

These two lines create a separate subscription for the save operation and immediately return an unrelated source. The caller may receive the object before saving finishes; save errors also cease to belong to the returned source.

The appropriate composition in this situation:

~~~java
return repository.save(customer);
~~~

When you need to read and then save, use a `flatMap` chain as in the service above. The final subscription belongs to the execution boundary chosen by the application.

### 7.3. Read-Modify-Write Is Not Inherently Atomic

The rename example performs one read and one save. You cannot conclude the overall operation is atomic or prevents two requests from overwriting each other merely because they sit in one RxJava chain.

If optimistic locking, transactions, or conditional updates are required, design them according to the store's capabilities. Imperative-style transaction annotations also do not automatically cover all work that runs later upon subscription.

## 8. Sorting Does Not Mean Pagination

`RxJava3SortingRepository` provides:

~~~java
Flowable<T> findAll(Sort sort);
~~~

`sort` may be `Sort.unsorted()` but must not be `null`. See [RxJava3SortingRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/reactive/RxJava3SortingRepository.html).

Example inside a component with `CustomerRepository repository` injected:

~~~java
Sort sort = Sort.by(
        Sort.Order.asc("displayName"),
        Sort.Order.asc("id"));

Flowable<Customer> ordered =
        repository.findAll(sort);
~~~

Names in `Sort` are property names of the model mapped by the module. In the MongoDB example, the `id` property maps to the document identifier.

Adding `id` as a secondary criterion provides deterministic ordering among customers with the same name, assuming data and collation rules do not change. That alone does not create an immutable snapshot if data continues to be modified between reads.

### 8.1. findAll(Pageable) Is Not Built Into This Sorting Interface

Do not assume `Page<Customer>` or a `findAll(Pageable)` method exists simply by extending `RxJava3SortingRepository`.

If you need to limit the number of results, design the query according to the module's capabilities. An example statically limited query method you can declare in the MongoDB repository above:

~~~java
Flowable<Customer>
findTop20ByActiveTrueOrderByDisplayNameAscIdAsc();
~~~

This is a query method for the MongoDB example, not a method provided automatically by every sorting repository.

### 8.2. Which Layer Do take and sorted Operate In?

~~~java
repository.findAll(sort).take(20);
~~~

`take(20)` limits the number of elements passing downstream and can cancel upstream once satisfied. Do not infer from this that the database query was rewritten into an optimal limit of 20.

Similarly, `Flowable.sorted(comparator)` sorts on the stream-processing side, unlike asking the store to execute `Sort`. With large sources, collecting data to sort in the application can increase memory usage and latency.

If you need both a total element count and a page of data, additional query/count design and consistency rules are generally needed. Two separate reads can differ while data is changing.

## 9. Saving Multiple Elements, Backpressure, and Memory

You can pass a finite collection or a `Flowable` source:

~~~java
Flowable<Customer> saved = repository.saveAll(
        Flowable.fromIterable(customers));
~~~

The `customers` variable here is a collection of `Customer` without nulls. The returned source emits the saved entities.

Do not assume `saveAll` always produces a single bulk command at the database. Implementation, callbacks, and optimization capabilities belong to the module.

Similarly, saving multiple elements does not automatically share a single transaction. If one element fails, you need to know which operations occurred and which application policy applies.

Backpressure on `Flowable` lets downstream express element demand. It does not by itself prove that the query is cheap, that the database avoids sorting large datasets, or that the application will not buffer all results.

For example:

~~~java
Single<java.util.List<Customer>> all =
        repository.findAll().toList();
~~~

This requests gathering all results into a `List`. It defeats element-by-element streaming if the dataset is very large.

When you need to process each save sequentially in order at the application layer, you can choose:

~~~java
Flowable<Customer> savedInSequence =
        input.concatMapSingle(repository::save);
~~~

`input` is a `Flowable<Customer>`. This composition serializes the inner save sources within that stream; it does not add transactions or business guarantees across different requests.

## 10. Subscriptions, Errors, and Library Conversions

### 10.1. Creating a Chain Does Not Confirm Completion

~~~java
Single<Customer> operation =
        repository.save(customer);
~~~

With a reactive repository path, the caller holds a source ready to be executed. Merely keeping the `operation` variable and discarding it is not proof that data was saved.

Do not treat all RxJava types as cold sources with identical behavior. Caches, hot sources, or application-created sources can have different lifecycles. Understand the specific source and subscription count.

Re-subscribing to a chain that writes data or using `retry` can re-execute the task. Doing so must align with idempotency and side effects.

### 10.2. Do Not Unintentionally Turn Technical Errors into Empty Results

An example to weigh carefully:

~~~java
repository.findById(id)
        .onErrorComplete();
~~~

If every error is converted into empty completion, a connection failure can look identical to a nonexistent customer.

Only convert errors into fallbacks when the application contract genuinely permits it. Preserve the distinction between "no data", "invalid data", and "operation failed to execute".

In addition to stream error signals, an API can validate arguments eagerly when called. Do not assume every Java exception only surfaces after subscription.

### 10.3. Converting to Reactor at Boundaries When Needed

If another layer uses Reactor, you can bridge via Reactive Streams without blocking:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<Customer> one = Mono.from(
        repository.findById(id).toFlowable());

Flux<Customer> many = Flux.from(
        repository.findAll());
~~~

`Flowable` is a Reactive Streams publisher. `Single`, `Maybe`, and `Completable` have their own RxJava contracts; do not pass them directly into every API expecting a `Publisher` and assume it will compile.

For example, converting `Maybe` to `Flowable` before passing to `Mono.from` preserves the zero-or-one result semantics.

Avoid scattering conversions back and forth throughout business logic. Establish clear boundaries for the RxJava layer and the Reactor layer.

`blockingGet` or `blockingAwait` causes the caller to wait in a blocking manner. Do not insert them into reactive services merely to extract values for synchronous-style code.

## 11. Module-Specific Limits Still Apply

### 11.1. MongoDB

In the example, sorting and derived queries execute according to MongoDB mapping. Consider indexes, query cost, and name collation rules.

If the same application uses both blocking and reactive clients, configure the proper infrastructure for each access path. A repository using RxJava does not make another blocking operation inside a callback non-blocking.

### 11.2. Cassandra

The Cassandra documentation includes support for RxJava 3 interfaces, but that does not turn Cassandra into a store supporting arbitrary offsets and ordering on every column.

Query design must follow partition keys, clustering columns, and CQL capabilities. A `Sort` that is valid in Java types may be invalid for a specific schema or query condition.

Cassandra accesses pages based on the store's paging capabilities; do not copy offset-based `PageRequest` assumptions directly from another store. The Cassandra repository documentation explains the limits of classic limit/offset paging.

### 11.3. Capability-Based Selection Checklist

Before choosing a repository, answer:

1. Do the module and version in use document support for RxJava 3 repositories?
2. Which reactive infrastructure creates the repository bean and which driver is used?
3. Which store is the model mapped to?
4. Are the needed queries supported by the module?
5. Do sorting, limits, and pagination fit the schema and indexes?
6. Are there transaction or concurrency control requirements beyond the CRUD contract?

You do not need to add every reactive module to the project. Only configure the access path serving the chosen data store.

## 12. Testing Signals and Save Results

The examples below use JUnit Jupiter and the RxJava test consumer, where `repository` is a real repository in a MongoDB test environment. The snippets belong inside a test class configured to inject the repository.

### 12.1. Non-Existent ID Completes Empty

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

@Test
void missingIdCompletesWithoutValue() {
    String id = "missing-" + UUID.randomUUID();

    repository.findById(id)
            .test()
            .awaitDone(5, TimeUnit.SECONDS)
            .assertResult();
}
~~~

The random ID must belong to test data controlled by the test. `assertResult()` with no expected elements expresses the successful empty completion branch.

### 12.2. Save and Read Back with the Same ID

~~~java
@Test
void savesAndReadsCustomer() {
    String id = "customer-" + UUID.randomUUID();
    Customer customer =
            new Customer(id, "An", true);

    repository.save(customer)
            .flatMap(saved ->
                    repository.findById(saved.id())
                            .switchIfEmpty(Single.error(
                                    new AssertionError(
                                            "Saved customer not found"))))
            .test()
            .awaitDone(5, TimeUnit.SECONDS)
            .assertValue(actual ->
                    actual.id().equals(id)
                            && actual.displayName().equals("An")
                            && actual.active())
            .assertComplete()
            .assertNoErrors();
}
~~~

The test uses the saved instance to obtain the ID for readback. The five-second timeout is merely an illustrative value for a test environment; choose a limit appropriate for real infrastructure.

These operations write to test data, so the test suite needs its own isolation and fixture cleanup mechanism.

### 12.3. Additional Scenarios to Cover

| Scenario | What to Verify |
| --- | --- |
| Extending sorting only | Do not assume CRUD comes from that interface |
| `findById` not found | Empty `Maybe`, not confused with connection error |
| Service requires customer | Empty branch becomes the chosen business error |
| Duplicate names | Sorting has a deterministic secondary criterion as required |
| `findAllById` with missing IDs | Do not assume full count or input order |
| Error in save chain | Caller receives the error through the returned source |
| Query exceeding store limits | Tested against the module, not just Java compilation |
| Concurrent read-modify-write flow | Version or transaction policy satisfies requirements |

Mocking repositories is useful for service logic, but does not prove that the repository factory accepts RxJava 3, that the driver works, or that queries run properly against the database.

## 13. Common Pitfalls

| Symptom | Cause to Check |
| --- | --- |
| Interface exists but bean creation fails | Missing supporting module, wrong scanner, missing driver, or missing connection config |
| `save` method is missing | Only extending `RxJava3SortingRepository` |
| Type mismatch for `Single` or `Maybe` | Importing a different RxJava generation or wrongly changing return contracts |
| Data not saved yet but service returns success | Subscribing internally and returning an unlinked source |
| Data missing yet expecting a value | Unhandled empty `Maybe` branch |
| Interface lacks `findAll(Pageable)` | Confusing the sorting fragment with a synchronous paging repository |
| High memory usage when reading data | Gathering all items with `toList` or sorting on the application side |
| Sort rejected by database | Query conditions, properties, or schema do not support it |
| Task executes multiple times | Multiple subscriptions or retry on a chain with side effects |
| Reactive stream still blocks threads | `blockingGet`, blocking driver calls, or synchronous tasks inside callbacks |

Start troubleshooting from the module and return types, then inspect the subscription point and I/O execution path. Simply renaming interfaces or adding schedulers will not fix mismatches across these layers.

## 14. Practice Exercise

Implement on reactive MongoDB or another module with verified support:

1. Declare a model with an ID and queryable fields.
2. Create a repository extending both RxJava 3 interfaces.
3. Save an entity and use the save result to read it back.
4. Test the non-existent ID case with `Maybe`.
5. Write a rename service with a read, transform, and save chain.
6. Query multiple entities with sorting and a secondary tie-breaker.
7. Distinguish a store-limited query from `take` on the stream.
8. Document the query capabilities and limits of the chosen module.

The practice exercise is complete when you can explain **why the module can instantiate the repository**, **what result each RxJava type expresses**, **who subscribes**, and **which layer performs sorting**, while reading back the saved data through that same repository.
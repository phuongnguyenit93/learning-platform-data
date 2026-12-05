# ReactiveCrudRepository and ReactiveSortingRepository

## 1. Two Needs: Data Operations and Ordered Reads

A product management service needs to create products, find by ID, change prices, delete, and list products in ascending price order. The application uses a store that supports reactive access and wants to chain data operations within the same processing pipeline, rather than waiting for results via blocking calls.

Spring Data Commons provides two abstractions that must be distinguished:

- `ReactiveCrudRepository<T, ID>` for CRUD operations with Reactor return types.
- `ReactiveSortingRepository<T, ID>` for reading entities with a `Sort`.

This lesson belongs to the **Reactive Repositories** chapter of the **SPRING_DATA_COMMONS** module. The focus is on the contract of the two interfaces, how to combine them, and how to properly use asynchronous results. Mapping, drivers, query capabilities, and transactions still need to be configured according to the actual storage module.

After this lesson, you should be able to declare a repository with both CRUD and sorting, correctly interpret `Mono`/`Flux` semantics, compose operations using operators, and explain why sorting does not automatically provide pagination or atomicity across multiple writes.

## 2. Relationship Between the Two Interfaces

Starting with Spring Data 3.0, sorting repositories no longer extend the corresponding CRUD repository. When you need both sets of functionality, extend both interfaces. [Spring Data Commons: Defining Repository Interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html).

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import org.springframework.data.repository.reactive.ReactiveSortingRepository;

public interface ProductRepository
        extends ReactiveCrudRepository<Product, String>,
                ReactiveSortingRepository<Product, String> {
}
```

`Product` is the entity type and `String` is the ID type in this design. Both interfaces describe the same domain type; do not use different ID types across the two inheritance branches.

The combined capabilities can be visualized as follows:

```text
Repository<Product, String>
  ├── ReactiveCrudRepository
  │     save, findById, findAll, count, delete...
  └── ReactiveSortingRepository
        findAll(Sort)

ProductRepository combines both capability groups
```

If you only extend `ReactiveSortingRepository`, do not assume `save` or `deleteById` will be available. Conversely, the CRUD group does not automatically add a `findAll(Sort)` overload just because it already has `findAll()`.

When an application has a shared generic base repository, distinguish it from concrete repositories for which the framework must create beans. Only introduce an intermediate abstraction layer when there is a genuine need for reuse; this lesson uses a concrete interface to keep the path of each operation clear.

## 3. Mono and Flux Express Cardinality and Terminal Signals

`Mono<T>` represents at most one value; the stream can complete without a value or signal an error. `Mono<Void>` represents work that emits no payload and is observed through its completion or error signal. [Reactor: Mono](https://projectreactor.io/docs/core/release/reference/coreFeatures/mono.html).

`Flux<T>` can emit from zero to many elements and then terminate successfully or with an error. [Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html).

| Return Type | How to Read It in a Repository |
| --- | --- |
| `Mono<Product>` | At most one product; may not be found |
| `Flux<Product>` | Possibly many products; may have zero elements |
| `Mono<Boolean>` | One true/false check result when the operation succeeds |
| `Mono<Long>` | One count result when the operation succeeds |
| `Mono<Void>` | Observe completion or error; do not expect a `Void` object |

For a product lookup request, three distinct situations must be kept clear:

```text
Product present   -> onNext(product), then onComplete
No product        -> onComplete, without onNext
Query failed      -> onError(error)
```

Do not turn every connection error into an empty stream merely so callers receive the same data type. In product management business logic, an ID not found and an unreachable database are two outcomes with different meanings.

Also do not pass `null` into a stream to represent missing data. Use an empty stream or an explicit result contract at the application layer.

## 4. Operations of ReactiveCrudRepository

The CRUD contract provides operations using Reactor types and includes overloads accepting `Publisher`. The table below condenses the signatures to focus on usage. [ReactiveCrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/reactive/ReactiveCrudRepository.html).

| Need | Representative Method | Result |
| --- | --- | --- |
| Save one entity | `save(entity)` | `Mono<S>` |
| Save multiple entities | `saveAll(Iterable<S>)`, `saveAll(Publisher<S>)` | `Flux<S>` |
| Find one entity by ID | `findById(id)` | `Mono<T>` |
| Check existence | `existsById(id)` | `Mono<Boolean>` |
| Read all | `findAll()` | `Flux<T>` |
| Read by multiple IDs | `findAllById(ids)` | `Flux<T>` |
| Count | `count()` | `Mono<Long>` |
| Delete by ID | `deleteById(id)` | `Mono<Void>` |
| Delete one entity | `delete(entity)` | `Mono<Void>` |
| Delete supplied entities | `deleteAll(entities)` | `Mono<Void>` |

The generic `S extends T` in save operations preserves the type of the entity passed in. For an illustrative application with a single `Product` type, the result is commonly used as `Mono<Product>` or `Flux<Product>`.

The save result is the entity that should be used for subsequent operations. The returned entity may contain an ID, version, or values populated by the infrastructure; with immutable types, do not continue relying on the input instance as if it had mutated in place.

Multi-entity operations do not by themselves determine how the store optimizes batching, the number of driver calls, or transaction boundaries. Those decisions must be verified in the module being used.

## 5. What Does ReactiveSortingRepository Add?

The sorting contract provides `Flux<T> findAll(Sort sort)`. The parameter must not be null; you can pass `Sort.unsorted()` if no order is required. This interface is a fragment commonly combined with CRUD. [ReactiveSortingRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/reactive/ReactiveSortingRepository.html).

Example reading products by price and then by ID:

```java
Sort sort = Sort.by(
        Sort.Order.asc("priceInCents"),
        Sort.Order.asc("id"));

Flux<Product> ordered = repository.findAll(sort);
```

Property names in `Sort` are the property names of the model mapped by the module. When customizing fields or columns, let the module's mapping resolve the storage representation and inspect the actual query if troubleshooting is needed.

In this design, ID serves as a tie-breaker so two products with the same price still have a deterministic order. Choosing a secondary key is an application query requirement; do not assume the database automatically returns a stable order when sorting only by a duplicated value.

Distinguish between two ways of expressing sorting:

```java
// Ask the repository to execute the query with sorting information.
Flux<Product> fromRepository = repository.findAll(sort);

// Sort elements already emitted in the Reactor pipeline.
Flux<Product> inPipeline = repository.findAll()
        .sort(java.util.Comparator.comparingLong(Product::priceInCents));
```

The two lines are not equivalent execution plans. With large datasets, check where sorting happens, index usability, and how much data passes through the application; do not compare only the `Flux<Product>` return type.

## 6. Self-Contained Example: Product and Reactive Service

The example uses Java 17, a Spring Data generation where sorting is separated from CRUD, and a compatible version of Spring Data MongoDB reactive. Each public type resides in its own Java file under the same `example.products` package; the snippets omit the package declaration.

Running the example requires database configuration, repository scanning, and the MongoDB Reactive Streams driver. MongoDB has its own reactive driver infrastructure and configuration; you cannot simply swap an interface in a blocking configuration and assume the connection has changed. [Spring Data MongoDB: Repositories](https://docs.spring.io/spring-data/mongodb/reference/mongodb/repositories/repositories.html).

### 6.1. Immutable Entity

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("products")
public record Product(
        @Id String id,
        String name,
        long priceInCents,
        @Version Long version) {

    public Product {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name is required");
        }
        if (priceInCents < 0) {
            throw new IllegalArgumentException("priceInCents must be non-negative");
        }
    }

    public static Product draft(String name, long priceInCents) {
        return new Product(null, name, priceInCents, null);
    }

    public Product withPrice(long nextPriceInCents) {
        return new Product(id, name, nextPriceInCents, version);
    }
}
```

This lesson uses an integer in the smallest currency unit to illustrate prices. Full monetary rules such as currency types, rounding, or conversion are outside the repository scope of this example.

`draft` does not assign an ID or version itself. `withPrice` preserves existing values so the updated copy still represents the exact product and version that were read.

### 6.2. Repository Combining CRUD and Sorting

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import org.springframework.data.repository.reactive.ReactiveSortingRepository;

public interface ProductRepository
        extends ReactiveCrudRepository<Product, String>,
                ReactiveSortingRepository<Product, String> {
}
```

You do not need to write implementations manually for each CRUD method in the example. The appropriate reactive module creates the repository according to the application's mapping and configuration.

### 6.3. Application-Layer Not-Found Error

```java
public class ProductNotFoundException extends RuntimeException {

    public ProductNotFoundException(String productId) {
        super("Product not found: " + productId);
    }
}
```

This is a service policy: an operation requiring a mandatory product converts a not-found result into a dedicated error. Queries that merely check existence or perform optional lookups may keep a different contract.

### 6.4. Composing Operations Within the Same Publisher

```java
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Mono<Product> create(String name, long priceInCents) {
        return Mono.defer(() ->
                repository.save(Product.draft(name, priceInCents)));
    }

    public Mono<Product> required(String productId) {
        return Mono.defer(() -> {
            if (productId == null || productId.isBlank()) {
                return Mono.error(new IllegalArgumentException(
                        "productId is required"));
            }

            return repository.findById(productId)
                    .switchIfEmpty(Mono.error(
                            new ProductNotFoundException(productId)));
        });
    }

    public Mono<Product> changePrice(String productId, long nextPriceInCents) {
        return required(productId)
                .flatMap(product -> repository.save(
                        product.withPrice(nextPriceInCents)));
    }

    public Flux<Product> sortedByPrice() {
        Sort sort = Sort.by(
                Sort.Order.asc("priceInCents"),
                Sort.Order.asc("id"));
        return repository.findAll(sort);
    }

    public Mono<Void> deleteRequired(String productId) {
        return required(productId).flatMap(repository::delete);
    }
}
```

`Mono.defer` moves constructing the operation to subscription time. In `create`, it also keeps input validation errors from the factory inside the reactive error stream rather than building the entity eagerly when calling the service.

`changePrice` uses `flatMap` because `save` returns a publisher that needs to be flattened into the stream. `deleteRequired` observes existence at read time before deleting; this read/delete pair does not by itself create concurrency or transaction guarantees for the entire business operation.

## 7. Assembly, Subscription, and Avoiding Unintended Stream Detachment

A variable of type `Mono<Product>` holds a work description and signal contract, not an already-fetched product. Subscribing triggers the stream; the integrating system or test can handle the subscription on behalf of the service. [Reactor: Creating and Subscribing](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html).

The following example only builds the pipeline:

```java
Mono<Product> creation = service.create("Keyboard", 250000);
```

Do not conclude the product has been saved just because the `creation` variable exists. In a reactive processing layer, you typically return the publisher to the caller or managing framework instead of calling subscribe deep inside the service.

An incorrect composition:

```java
public Mono<Product> changePriceIncorrectly(String id, long price) {
    required(id).subscribe(product ->
            repository.save(product.withPrice(price)).subscribe());
    return Mono.empty();
}
```

The returned method no longer represents the inner write task. The caller may observe empty completion without seeing the result or error of the save.

The `flatMap` approach in `ProductService` keeps finding, creating the updated copy, and saving within a single result contract. Do not replace it with `map` if the lambda returns `Mono<Product>` and ends up producing `Mono<Mono<Product>>`.

With cold publishers like the `create` pattern using `defer`, multiple subscriptions can execute multiple creations. When you need to retry or share results, design write semantics and repeatability explicitly; do not assume two subscribers will share the same save execution.

## 8. Empty Streams, Errors, and Completion-Only Operations

### 8.1. switchIfEmpty Is for Missing Values

In `required`, `switchIfEmpty` turns the absence of a product into `ProductNotFoundException`. It is not a mechanism for turning driver errors into not-found errors.

If you want to map technical errors to application errors, select the specific error types to handle and preserve the necessary cause. Avoid an overly broad `onErrorResume` returning `Mono.empty()` that causes connection errors, version conflicts, and not-found cases to look identical.

### 8.2. Mono<Void> Must Be Chained by Completion

A delete operation does not emit an entity to the next lambda. If you need to count after deletion completes successfully, you can chain:

```java
Mono<Long> remaining = service.deleteRequired(productId)
        .then(repository.count());
```

`then` waits for the preceding part to finish successfully and then switches to the next publisher. It does not mean the deletion and count happened in the same snapshot or transaction. [Mono API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html).

Do not use `switchIfEmpty` on a successful `Mono<Void>` to infer that the deleted record did not exist. This type inherently has no payload to distinguish cases that way.

### 8.3. Optimistic Locking and Concurrent Updates

When an entity has a version and the store supports it, a save or delete operation can signal `OptimisticLockingFailureException` via `onError` if the version does not match. [ReactiveCrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/reactive/ReactiveCrudRepository.html).

For example, if two requests read the same product and then update the price: the second request should recognize the conflict instead of clearing the version to overwrite. When retrying, it may be necessary to read the fresh state and re-evaluate the command; replaying a copy with the stale version will not resolve the root cause of the error.

## 9. Input Publishers and Multiple Entities

Overloads accepting a publisher do not mean every method consumes multiple values in the same way. For instance, `findById(Publisher<ID>)` uses the first ID value, whereas `findAllById(Publisher<ID>)` looks up by multiple IDs. [ReactiveCrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/reactive/ReactiveCrudRepository.html).

```java
Mono<Product> one = repository.findById(
        reactor.core.publisher.Flux.just("p-1", "p-2"));

Flux<Product> many = repository.findAllById(
        reactor.core.publisher.Flux.just("p-1", "p-2"));
```

Read the method name and contract before choosing an overload. For multi-ID queries, do not pair results with input IDs by position without guarantees on ordering and missing IDs.

Similarly, you can pass multiple drafts into `saveAll`:

```java
Flux<Product> saved = repository.saveAll(
        reactor.core.publisher.Flux.just(
                Product.draft("Mouse", 180000),
                Product.draft("Keyboard", 250000)));
```

The result is a stream of saved products. Do not infer that the entire operation is an atomic transaction or a single bulk command solely from the name `saveAll`.

If a task requires all changes to commit or roll back together, you must choose the appropriate transaction mechanism for the store and ensure the pipeline participates in the proper reactive context. The shared CRUD contract does not replace that configuration.

## 10. Sorting, Pagination, and Backpressure Are Three Different Decisions

`findAll(Sort)` describes ordering; it does not automatically add `findAll(Pageable)` or `Mono<Page<T>>` to the two interfaces in this lesson. If you need pagination, you must choose the module's query capabilities or build an explicit result contract yourself.

For example, Spring Data R2DBC allows query methods to accept `Pageable` to push offset and sorting into the query. This is a capability of the module-supported query path, not a built-in method on `ReactiveSortingRepository`. [Spring Data R2DBC: Query Methods](https://docs.spring.io/spring-data/relational/reference/r2dbc/query-methods.html).

Distinguish between:

| Approach | What It Expresses |
| --- | --- |
| `repository.findAll(sort)` | Requests ordering of repository results |
| `flux.take(20)` | Takes at most a set number of elements in the pipeline and stops downstream per the operator |
| Store-supported limit/offset query | Limits the data slice according to the query plan |
| `collectList()` | Collects elements into an in-memory list in the application |
| Separate count query | Fetches a count, not automatically synchronized with the list read |

Do not treat `take(20)` as proof that the database only reads 20 records or uses the intended query plan. Buffering, prefetching, the driver, and how the store executes queries still need to be considered.

Backpressure regulates data demand in the Reactive Streams flow; it does not replace indexes, filters, or query plans. Calling `collectList()` on an unbounded dataset can also cause the application to hold too much data even though the source returns `Flux`.

If you need both a total count and a page of results, also account for what happens when data changes between the two queries. Combining two publishers does not automatically create a consistent database snapshot.

## 11. Testing Examples with Reactive Signals

`StepVerifier` from `reactor-test` helps describe expected elements, completion, and errors; the `verify` step performs the subscription and checks the scenario. [Reactor: Testing](https://projectreactor.io/docs/core/release/reference/testing.html).

The snippets below are practice examples, not reports of runs executed on a project. They assume a real repository and service are supplied by a configured test environment; build or database configurations are not included.

### 11.1. Testing the Not-Found Case

In a test store guaranteed not to contain the ID `missing-product`:

```java
import java.time.Duration;
import reactor.test.StepVerifier;

StepVerifier.create(service.required("missing-product"))
        .expectError(ProductNotFoundException.class)
        .verify(Duration.ofSeconds(5));
```

This test observes the error when the publisher is executed. Simply calling `required(...)` and asserting the object is non-null does not test the not-found contract.

### 11.2. Testing Sorting After Saving Sample Data

The following snippet requires the test collection to be initially empty and dedicated to this scenario. It saves three prices and then queries in ascending order:

```java
import java.time.Duration;
import java.util.List;
import org.springframework.data.domain.Sort;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Mono<List<Long>> prices = repository.saveAll(List.of(
                Product.draft("Sample C", 2500),
                Product.draft("Sample A", 1200),
                Product.draft("Sample B", 1800)))
        .thenMany(repository.findAll(Sort.by("priceInCents", "id")))
        .map(Product::priceInCents)
        .collectList();

StepVerifier.create(prices)
        .expectNext(List.of(1200L, 1800L, 2500L))
        .expectComplete()
        .verify(Duration.ofSeconds(5));
```

Here `collectList()` is scoped to three known records to verify the result, not an unbounded read pattern for production.

Additional scenarios worth practicing include invalid prices, updates preserving ID and version, delete operations completing with no payload, two products with equal prices, and version conflicts between two read/write cycles.

## 12. Decisions to Keep Consistent

Before applying these two interfaces to an application, answer these questions:

1. Do the store and driver in use genuinely support reactive repositories?
2. Does the repository need CRUD, sorting, or both, and have enough interfaces been declared?
3. Does each method return at most one value, multiple values, or completion only?
4. Is missing data kept as an empty stream or converted into a business error?
5. Which layer performs the subscription, and are write results returned within the same pipeline?
6. Is ordering requested at the repository or after data has entered the application?
7. Are data limits and transactions designed according to the store's capabilities?

Wrapping a blocking JPA or JDBC call in `Mono` does not automatically turn the driver reactive. Interface names and return types must be backed by real infrastructure rather than merely changing signature appearances.

When explaining a piece of code using `ReactiveCrudRepository` and `ReactiveSortingRepository`, be sure to identify the capabilities of the interfaces, result cardinality, execution timing, and where sorting occurs. That forms the foundation for further learning about derived queries, pagination, and store-specific reactive features.
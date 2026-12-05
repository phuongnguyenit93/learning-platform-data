# Reactive Streams, Publisher, Mono, and Flux

## Goals and Scope

Spring Data reactive repositories represent data access results as publishers instead of immediately returning entities, collections, or count values. To use this abstraction properly, you need to understand the Reactive Streams protocol and the two common Project Reactor types: `Mono<T>` and `Flux<T>`.

Spring Data Commons provides contracts such as `ReactiveCrudRepository`. The corresponding store module and driver determine how data access is actually performed. A `Mono` return type does not by itself prove that the entire execution path is non-blocking.

After this lesson, you should be able to distinguish between:

- `Publisher`, `Subscriber`, and `Subscription` in the Reactive Streams protocol.
- Empty, single-element, multi-element, and error results.
- Building a pipeline versus executing a pipeline via subscription.
- Signal-level backpressure versus query limits, pagination, and resource limits.
- Composing repository operations versus calling `subscribe()` or `block()` directly.

The concrete repository examples in this lesson use Spring Data R2DBC. Reactor concepts apply more broadly, but mapping, queries, transactions, and repository features must match each store.

## 1. From Return Values to Signal Sequences

With a synchronous API, the caller typically waits for the operation to complete to receive the result:

```java
Product product = repository.findById(id);
```

The snippet above only illustrates a synchronous call style, not the standard signature of `CrudRepository.findById`, which returns `Optional<T>`.

With a reactive API:

```java
Mono<Product> result = repository.findById(id);
```

`result` is not a `Product`. It is a publisher describing how to provide the result when executed according to the protocol.

A single query can produce these signals:

```text
Found:
    onNext(product) -> onComplete

Not found:
    onComplete

Query error:
    onError(exception)
```

For a multi-result query:

```text
onNext(product1)
    -> onNext(product2)
    -> ...
    -> onComplete
```

A sequence can also emit a few elements and then error, or it can be an unbounded source. Not every publisher is guaranteed to complete.

The key shift is that the caller must handle **data, absence, errors, and completion timing**, rather than only working with a ready Java value.

## 2. Reactive Streams Defines the Exchange Protocol

Reactive Streams is a specification for transferring elements between components with demand-based flow control. In the Reactor and Spring Data ecosystem, the core interfaces typically belong to the `org.reactivestreams` package.

| Interface | Role |
|---|---|
| `Publisher<T>` | Source providing a sequence of signals |
| `Subscriber<T>` | Receiver of elements and terminal signals |
| `Subscription` | Channel for the receiver to request more elements or cancel |
| `Processor<T, R>` | Both an input subscriber and an output publisher |

The core signatures can be visualized as follows:

```java
interface Publisher<T> {
    void subscribe(Subscriber<? super T> subscriber);
}

interface Subscriber<T> {
    void onSubscribe(Subscription subscription);
    void onNext(T item);
    void onError(Throwable error);
    void onComplete();
}

interface Subscription {
    void request(long n);
    void cancel();
}
```

This is an excerpt to explain the protocol. When writing applications, import the real interfaces instead of redefining them yourself.

A typical interaction sequence:

```text
Subscriber                         Publisher
    |                                  |
    |--------- subscribe ------------->|
    |<-------- onSubscribe ------------|
    |                                  |
    |--------- request(2) ------------>|
    |<-------- onNext(A) --------------|
    |<-------- onNext(B) --------------|
    |                                  |
    |--------- request(1) ------------>|
    |<-------- onNext(C) --------------|
    |<-------- onComplete -------------|
```

Several important rules:

- `onSubscribe` provides the subscription before data signals.
- The publisher must not emit more `onNext` signals than the remaining requested demand.
- `request(n)` uses a positive number; requests are accumulated according to the protocol rules.
- `onError` and `onComplete` are mutually exclusive terminal signals.
- After a terminal signal, the sequence stops emitting data.
- A completion or error signal does not need to wait for a new element request.
- `cancel()` requests stopping; you should not expect `onComplete` to always follow afterward.

Reactive Streams specifies the protocol; it does not by itself provide a database driver, a connection pool, or a transaction manager. Nor is it a promise that an arbitrary publisher contains no blocking code.

Java also has similar interfaces under `java.util.concurrent.Flow`. They are different types from `org.reactivestreams`; do not mix imports just because the method names match.

## 3. Backpressure: The Receiver Regulates Demand

Backpressure allows a subscriber to signal how many more elements it is ready to receive, instead of letting the source push unboundedly into the receiver's memory.

Conceptual example:

```text
Slow receiver
    -> requests only a small amount
    -> source honors remaining demand and does not over-emit
    -> receiver finishes processing, then requests more
```

Demand can be observed with an illustrative subscriber:

```java
import org.reactivestreams.Subscription;

import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux.range(1, 5).subscribe(new BaseSubscriber<Integer>() {

    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(1);
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println(value);
        request(1);
    }
});
```

The snippet above uses an in-memory numeric source to illustrate the protocol; it does not demonstrate the data-reading behavior of a driver. In a WebFlux application, the framework typically manages the subscription at the HTTP boundary, so you do not need to write manual subscribers in services.

### Backpressure Is Not Query Limiting

Small demand does not guarantee that the database performs only that exact amount of work. The driver may use batching, prefetching, or buffering; the database also has its own query execution cost.

Distinguish between:

| Mechanism | Question Addressed |
|---|---|
| `request(n)` | How many more elements is downstream ready to receive? |
| `limitRate(...)` | How is demand split into upstream batches? |
| Query limit | At most how many results should the store return for the query? |
| Pagination | Which slice of a result set should be fetched in a deterministic order? |
| Concurrency limit | How many sub-tasks are executed concurrently? |
| Connection pool | How many connections are used per configuration? |

`take(10)` does not automatically become a SQL `LIMIT 10` clause. It limits elements received at the pipeline level and can lead to upstream cancellation, but how much work was already performed still depends on the source.

Likewise, buffering is not always the solution when a source is faster than a receiver. Unbounded buffers can turn the problem into memory pressure.

## 4. Publisher Is the Contract; Mono and Flux Are Reactor Types

`Publisher<T>` only describes subscribability. Project Reactor provides a rich API for creating and combining publishers.

| Type | Number of Data Elements | Normal Completion |
|---|---|---|
| `Mono<T>` | Zero or one | After zero or one `onNext` |
| `Flux<T>` | Zero to many, possibly unbounded | When the source ends |
| `Mono<Void>` | No data value | Only indicates successful completion |

Both `Mono` and `Flux` can terminate with an error. Cardinality does not describe whether a query succeeds or fails.

Simple sources:

```java
Mono<String> one = Mono.just("Spring Data");
Mono<String> none = Mono.empty();
Mono<String> failed = Mono.error(
        new IllegalStateException("Data source is unavailable")
);

Flux<Integer> many = Flux.just(1, 2, 3);
Flux<Integer> noItems = Flux.empty();
```

Reactor does not emit `null` as a valid data element.

```java
String nullableName = null;

Mono<String> name = Mono.justOrEmpty(nullableName);
```

In this example, `name` completes empty. Do not use `Mono.just(null)`, do not return `null` instead of a `Mono`, and do not have a `map` function return `null` to represent not found.

### Mono<Void> Has No onNext

A delete operation can return `Mono<Void>`:

```java
Mono<Void> deletion = repository.deleteById(id);
```

It indicates whether the operation completed or errored, without providing a `Boolean`, the deleted entity, or the number of affected rows.

Because there are no elements, `doOnNext` is not the place to observe success of a `Mono<Void>`. If you need a next step upon completion, use a composition operator such as `then(...)` or `thenReturn(...)`.

Do not infer from completion that an entity necessarily existed before deletion. Semantics when no data matches must be checked against the API and store contract.

## 5. Building a Pipeline Differs from Executing a Pipeline

Reactive data access publishers are typically designed to defer the execution path until subscription time.

```java
Mono<Product> pending = repository.findById(10L);
```

Merely holding the `pending` variable does not mean the application has received the product. Subsequent operators build a processing description:

```java
Mono<String> productName = repository.findById(10L)
        .map(Product::name);
```

Only the final consumer subscribes to execute the pipeline. In WebFlux, the controller can return the publisher to the framework. In Reactor tests, `StepVerifier` can act as the subscriber.

### Not Everything Placed Next to Mono Is Deferred

Java still evaluates arguments before calling a method:

```java
Mono<Product> wrong = Mono.just(blockingDao.findById(id));
```

The call `blockingDao.findById(id)` already ran before `Mono.just` was created. Changing the variable type to `Mono<Product>` does not change that fact.

Similarly:

```java
Mono<UUID> captured = Mono.just(UUID.randomUUID());
Mono<UUID> generatedPerSubscription =
        Mono.fromSupplier(UUID::randomUUID);
```

`captured` holds the UUID generated when constructing the source. The second source invokes the supplier when subscribed.

If you need to defer creating the publisher itself:

```java
Mono<Product> deferred = Mono.defer(
        () -> repository.findById(id)
);
```

`defer` is useful when the source must be created based on context or state at subscription time. There is no need to mechanically wrap every repository call in `defer`.

## 6. Cold, Hot, and Subscribing Multiple Times

Many data query publishers are cold: each subscription can start its own execution of the source.

```java
Mono<Product> query = repository.findById(10L);
```

If this pipeline is subscribed to twice, do not assume the second subscription reuses the result from the first. It may execute another query.

This is especially important for write operations:

```text
A save-data publisher
    -> first subscription: performs a write
    -> second subscription: may perform the write path again
```

A hot source can emit data along a shared lifecycle, without waiting for each subscriber to start over from the beginning. Operators such as sharing or caching also alter subscription behavior.

Therefore:

- Do not treat every `Publisher` as an identical cold query.
- Do not add `cache()` merely to avoid repeated queries without defining expiration and acceptable staleness.
- Do not subscribe yourself inside a service and then also return the same publisher to the controller.
- Do not treat retry as "retrying a value"; retry can re-subscribe and repeat side effects.

A publisher is a description of a signal source, not a variable already holding the final result.

## 7. The ReactiveCrudRepository Contract in Spring Data Commons

Commonly used interface:

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
```

Some basic result shapes:

| Operation | Typical Result Type | Meaning |
|---|---|---|
| `findById(id)` | `Mono<T>` | Zero or one entity |
| `findAll()` | `Flux<T>` | Sequence of entities |
| `save(entity)` | `Mono<S>` | Entity after save operation |
| `saveAll(...)` | `Flux<S>` | Entities after saving |
| `count()` | `Mono<Long>` | One count value when query completes |
| `existsById(id)` | `Mono<Boolean>` | One value representing check result |
| `deleteById(id)` | `Mono<Void>` | Completion or error signal |

A `Mono<Boolean>` emitting `false` differs from `Mono.empty()`: the first has one data value, while the second has no value.

An empty `Flux<T>` also differs from a query error. "No matching records" is normally a valid result; losing the database connection is an error.

Common contracts do not determine all capabilities of a store. You must verify separately:

- Whether the driver and module support reactive repositories.
- Supported derived query syntax, query annotations, and projection types.
- Sorting, result limiting, and pagination capabilities.
- Mapping, conversion, optimistic locking, and transactions.

Spring Data JPA uses synchronous JPA/JDBC and does not become a non-blocking repository merely by changing signatures to `Mono` or `Flux`. R2DBC and the reactive MongoDB module are integration options with corresponding reactive infrastructure.

## 8. R2DBC Example: Entity, Repository, and DTO

The example uses a `product` table. The database needs an appropriate schema and ID generation strategy; a record definition does not create the table automatically.

```java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;

@Table("product")
public record Product(
        @Id Long id,
        String name,
        BigDecimal price,
        boolean active
) {
}
```

Repository:

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;

import reactor.core.publisher.Flux;

public interface ProductRepository
        extends ReactiveCrudRepository<Product, Long> {

    Flux<Product> findByActiveTrue();
}
```

The derived query here expresses a condition on the `active` property. The ability to parse the method name and translate it into a query belongs to the R2DBC module.

DTO:

```java
import java.math.BigDecimal;

public record ProductView(
        Long id,
        String name,
        BigDecimal price
) {

    public static ProductView from(Product product) {
        return new ProductView(
                product.id(),
                product.name(),
                product.price()
        );
    }
}
```

Each public type is understood as a separate source unit. The application also needs the appropriate dependencies, connection factory, and repository configuration for R2DBC; Commons alone does not provide a database connection.

If switching to reactive MongoDB, MongoDB document mapping and configuration are required. The concepts of `Mono` and `Flux` still apply, but the mapping annotations in this example do not automatically translate into MongoDB mapping.

## 9. map, flatMap, and flatMapMany

### 9.1. map Transforms One Value into Another

```java
Mono<ProductView> view = repository.findById(id)
        .map(ProductView::from);
```

The function in `map` receives a `Product` and returns a `ProductView`. It is suited for fast, non-blocking value transformations.

If the source is empty, the transformation function is not called. If the source errors, the error is propagated unless handled appropriately.

### 9.2. flatMap Chains an Operation Returning a Publisher

Suppose you need to read a product and then save a new price:

```java
Mono<Product> updated = repository.findById(id)
        .flatMap(existing -> repository.save(
                new Product(
                        existing.id(),
                        existing.name(),
                        newPrice,
                        existing.active()
                )
        ));
```

The function passed to `flatMap` returns a `Mono<Product>`. The operator flattens and integrates that operation into the same pipeline.

If you use `map` for the same function:

```java
Mono<Mono<Product>> nested = repository.findById(id)
        .map(existing -> repository.save(
                new Product(
                        existing.id(),
                        existing.name(),
                        newPrice,
                        existing.active()
                )
        ));
```

the result is a nested publisher. Emitting an inner `Mono` does not mean the inner save operation has been composed and executed as intended.

A read-then-save path also needs a concurrency and transaction policy if business rules require it. `flatMap` composes signals; it does not automatically create locks or prevent lost updates.

### 9.3. flatMapMany Transitions from One Value to Many Values

If a `Mono<Customer>` needs to lead to a query returning multiple orders, the appropriate result is `Flux<Order>`:

```java
Flux<Order> orders = customerRepository.findById(customerId)
        .flatMapMany(customer ->
                orderRepository.findByCustomerId(customer.id()));
```

This snippet only illustrates the composition shape, assuming the repositories and domain types are already defined.

With a `Flux`, `flatMap` can combine multiple inner publishers concurrently and interleave results. If sequential processing in source order is required, `concatMap` is an option to understand. Do not assume `flatMap` preserves completion order.

The concurrency limit of `flatMap` must also fit the store's resources. Non-blocking does not mean you can issue an unlimited number of concurrent queries.

## 10. Services Return Complete Pipelines

The following example combines reading, not-found handling, and updating:

```java
import java.math.BigDecimal;
import java.util.NoSuchElementException;

import org.springframework.stereotype.Service;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Mono<ProductView> find(long id) {
        return repository.findById(id)
                .switchIfEmpty(Mono.error(
                        new NoSuchElementException(
                                "Product not found: " + id
                        )
                ))
                .map(ProductView::from);
    }

    public Flux<ProductView> findActive() {
        return repository.findByActiveTrue()
                .map(ProductView::from);
    }

    public Mono<ProductView> changePrice(
            long id,
            BigDecimal newPrice
    ) {
        if (newPrice == null || newPrice.signum() < 0) {
            return Mono.error(new IllegalArgumentException(
                    "Price must be non-negative"
            ));
        }

        return repository.findById(id)
                .switchIfEmpty(Mono.error(
                        new NoSuchElementException(
                                "Product not found: " + id
                        )
                ))
                .flatMap(existing -> repository.save(
                        new Product(
                                existing.id(),
                                existing.name(),
                                newPrice,
                                existing.active()
                        )
                ))
                .map(ProductView::from);
    }
}
```

The service does not call `subscribe()` itself. The caller receives a pipeline containing the main operation, errors, and result.

If using WebFlux, the controller can return the publisher:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/products")
public class ProductController {

    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @GetMapping("/active")
    public Flux<ProductView> active() {
        return service.findActive();
    }
}
```

The framework manages the subscription to handle the response. How business errors map to HTTP status codes must be designed at the web layer; exception types in the service do not by themselves define a complete HTTP contract.

When saving an immutable entity such as a record, use the entity emitted by `save`. The store may return a new instance containing the newly assigned ID or metadata; do not assume the input instance was mutated in place.

## 11. Distinguishing Empty, Error, and Value-less Completion

These three states serve different purposes:

| State | Example | Typical Handling |
|---|---|---|
| No value found | `findById` completes empty | `switchIfEmpty`, `defaultIfEmpty`, or keep empty |
| Error | Driver emits `onError` | Propagate error, map error, or recover intentionally |
| Success without data | `Mono<Void>` completes | `then`, `thenReturn`, or simply wait for completion |

### 11.1. switchIfEmpty Does Not Handle All Errors

```java
repository.findById(id)
        .switchIfEmpty(Mono.error(
                new NoSuchElementException("Product not found")
        ));
```

The snippet above turns an empty result into a business error. It does not turn a connection error into "not found".

Avoid overly broad fallbacks such as:

```java
repository.findById(id)
        .onErrorResume(error -> Mono.empty());
```

if doing so masks all database errors as no-data results. Only recover from error types that the business rules genuinely allow.

### 11.2. then Chains on the Completion Signal

```java
Mono<String> result = repository.deleteById(id)
        .thenReturn("Deletion operation completed");
```

`thenReturn` emits the string after upstream completes successfully. If upstream errors, the error is still propagated.

It also ignores upstream data if any. Therefore, do not use `thenReturn` when you need the saved entity value after saving; use `map` on the result of `save`.

### 11.3. zip Requires Elements from Data Sources

When combining two `Mono` instances with `zip`, each source must supply an element to produce the combined result. If one source completes empty, there are not enough values to invoke the combinator function.

This easily causes confusion when using `Mono<Void>` with `zip`: successful completion does not mean emitting a `Void` value.

If the goal is to wait for operations to complete without combining data, choose an operator with appropriate completion semantics rather than trying to zip nonexistent elements.

### 11.4. Observation Operators Do Not Alter Source Semantics

`doOnNext` and `doOnError` are typically used for observation, not as replacements for `map`, `flatMap`, or an error recovery mechanism.

For `Mono`, `doOnSuccess` can also receive `null` when the source completes empty. This is an observation callback parameter value, not a `null` element emitted via `onNext`.

## 12. Non-Blocking, Schedulers, and Legacy Code

Reactive does not mean every operation gets a new thread. A non-blocking driver can resume work when I/O signals arrive, rather than holding a thread waiting for the result of each request.

However, if you call JDBC, JPA, or a blocking library directly inside an operator:

```java
source.map(value -> blockingClient.call(value));
```

the thread running the operator is still blocked during that call.

### 12.1. block() Is a Synchronous Boundary

`block()` subscribes and waits for the result on the calling thread. If placed in a reactive service or event loop, it breaks non-blocking coordination and may be rejected on threads where blocking is disallowed.

Do not use `block()` to "extract an entity out of a Mono" and continue processing inside a reactive endpoint. Compose with operators instead.

A synchronous application or command-line tool may choose an intentional waiting boundary. That should be distinguished from arbitrary blocking inside a server pipeline.

### 12.2. Wrapping Blocking Code When Temporary Integration Is Needed

When you need to call a blocking legacy API, a common bridge pattern is:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Product> legacyResult = Mono
        .fromCallable(() -> blockingDao.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
```

The example assumes the DAO returns `Product` or `null`; `fromCallable` completes empty if the callable returns `null`.

The two parts have distinct responsibilities:

- `fromCallable` defers calling the DAO until subscription.
- `subscribeOn` schedules execution of that source on a scheduler suitable for blocking work.

The bridge still occupies a thread while the DAO waits. It does not turn JDBC into a non-blocking driver, does not remove connection limits, and does not make JPA a `ReactiveCrudRepository`.

Adding `publishOn` after a blocking call that already executed during pipeline construction cannot turn back time to move that call onto another thread.

## 13. subscribe(), retry, and Transactions Must Have Clear Boundaries

### 13.1. Do Not Detach Subscriptions Inside Services

An error-prone approach:

```java
public Mono<Void> delete(long id) {
    repository.deleteById(id).subscribe();
    return Mono.empty();
}
```

The returned publisher no longer represents the delete operation. The caller might observe completion before deletion finishes; errors, cancellation, and transaction context are also no longer coordinated as a single chain.

The approach suited for a reactive service:

```java
public Mono<Void> delete(long id) {
    return repository.deleteById(id);
}
```

The application still needs a final subscribe boundary, but that boundary should belong to the lifecycle-controlling component such as the framework, a task runner, or a test harness.

### 13.2. retry Re-Executes the Source

`retry` typically works by re-subscribing when the source errors. For a read query, that can be a new query execution. For a write operation or external service call, it can be a new execution of side effects.

Only retry according to appropriate error types, limits, and idempotency policies. Reactive does not by itself guarantee exactly-once write execution.

### 13.3. Reactive Transactions Depend on Appropriate Infrastructure

Having `Mono` or `Flux` does not automatically create a transaction. Reactive transactions require a transaction manager and integration mechanism suited to the store.

With Spring's reactive transaction infrastructure, the transaction context follows the reactive execution context and should not be understood as a synchronous transaction tied only to the method-calling thread.

Creating a manual subscription mid-pipeline can detach the operation from the context the application intends to use. Changing schedulers is also not a mechanism that converts a synchronous JPA transaction into an R2DBC transaction.

## 14. Streaming Does Not Replace Pagination and Sorting

A `Flux<Product>` describes a sequence of products. It does not automatically carry metadata such as total element count, page number, or total pages.

Separate design is required when an API needs:

- Limiting the number of results.
- A deterministic order.
- Offset or cursor.
- Total element count.
- A consistency policy between the data query and count query.

If the store supports `Pageable` or `Sort` parameters for a reactive query form, use them according to the module's contract. Do not copy every synchronous repository signature and assume `Page`, `Slice`, and publishers compose identically.

`collectList()` can turn a `Flux<Product>` into a `Mono<List<Product>>`, but it collects all elements until the source completes. That:

- Consumes memory proportional to the result size.
- Delays delivering the final list until collection finishes.
- Never yields a complete list for a source that never terminates.
- Does not produce pagination metadata.

If you only need the total record count, a repository count query may be more appropriate than loading all entities and counting them in the application.

## 15. Testing Pipelines and Troubleshooting

Reactor Test provides `StepVerifier` to subscribe and verify signals in tests.

Example without a database:

```java
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.create(
        Mono.just("Spring").map(String::length)
)
        .expectNext(6)
        .verifyComplete();
```

Testing an empty result:

```java
StepVerifier.create(Mono.<String>empty())
        .verifyComplete();
```

Testing demand on a simple source:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(Flux.range(1, 3), 0)
        .thenRequest(2)
        .expectNext(1, 2)
        .thenRequest(1)
        .expectNext(3)
        .verifyComplete();
```

The examples above verify Reactor signals; they do not prove mapping or non-blocking driver capability.

With a real repository, you need to set up data and an appropriate application context to additionally test:

| Scenario | What to Observe |
|---|---|
| Find existing ID | One entity then completion |
| Find non-existent ID | Empty completion per query contract |
| Query with no results | Empty `Flux`, not treated as an error |
| Store emits error | Error is propagated and mapped intentionally |
| Save entity with store-assigned ID | Use the exact entity emitted by `save` |
| Operation returning `Mono<Void>` | Verify completion, do not expect an element |
| Multi-step transaction | Commit/rollback per configured reactive infrastructure |

Common symptoms during troubleshooting:

| Symptom | Question to Check |
|---|---|
| Query does not appear to run | Was the publisher subscribed to, or was it discarded? |
| Query runs twice | Are there multiple subscriptions, a retry, or a reused cold source? |
| Never enters `map` | Did the source complete empty or error earlier? |
| Save does not run after read | Was `map` used creating a nested publisher instead of `flatMap`? |
| `Mono<Void>` does not run `doOnNext` | Is completion being confused with a data element? |
| Memory grows when returning many results | Is there `collectList`, buffering, or inappropriate concurrency? |
| Server is slow despite using `Mono` | Is there a blocking operation or a constrained connection pool? |
| Database error turns into "no data" | Is an overly broad fallback swallowing errors? |
| Pagination metadata is missing | Is `Flux` expected to carry page metadata on its own? |

## 16. Practice Exercise

Using a store that supports reactive repositories, build functionality to read and update product prices:

1. Declare a repository returning `Mono` for a single result and `Flux` for multiple results.
2. Build a pipeline that reads a product and converts it to a DTO using `map`.
3. Handle a non-existent ID with a clear policy.
4. Chain the read and save operations using `flatMap`.
5. Return the publisher from the service up to the execution boundary without subscribing in the middle.
6. Test empty results, populated results, errors, and completion of `Mono<Void>`.
7. Observe the query count when a source is subscribed to multiple times.
8. Explain why limiting demand does not automatically replace pagination, and why wrapping JPA in `Mono` does not create non-blocking data access.

The key takeaway to be able to explain is: **Reactive Streams specifies how signals and demand are exchanged; Publisher is the source contract; Mono and Flux represent cardinality and provide operators; Spring Data matches those contracts with each store's actual capabilities**.
# Mono, Flux, and Corresponding Reactive Types

A method returning `Mono<PurchaseOrder>` does not immediately return an order. It returns a publisher that may provide zero or one order, and then complete successfully or signal an error. A method returning `Flux<PurchaseOrder>` describes a sequence that can have multiple orders. Confusing these types with already-available values easily leads to leaving queries unexecuted, mishandling empty cases, or detaching data operations from the business flow.

In the **Query Result Types** chapter of **SPRING_DATA_COMMONS**, this lesson focuses on result cardinality contracts, reactive signals, query composition, and support limits per storage module. Corresponding types in RxJava and Kotlin are compared semantically and must not be treated as arbitrarily interchangeable names across every repository.

## 1. Reactive Is a Contract About Signals, Not Just a Wrapper

Reactor provides `Mono` and `Flux`, both participating in the Reactive Streams model. Conceptually, a subscriber receives a subscription, requests data, and can observe:

```text
Successful Mono<T> with value:
    onNext(value) -> onComplete

Successful but empty Mono<T>:
    onComplete

Successful Flux<T>:
    onNext(a) -> onNext(b) -> ... -> onComplete

On error:
    ... -> onError(error)
```

A publisher does not emit both `onComplete` and then `onError` as two terminal results of the same subscription. If a subscription is cancelled, the subscriber should not expect to receive a completion signal as in a normal successful run.

| Reactor type | Number of values it can emit | Successful completion | Error termination |
| --- | --- | --- | --- |
| `Mono<T>` | `0` or `1` | May emit one value, or complete empty | `onError` |
| `Flux<T>` | `0` to many values | Completes after a finite sequence; some sources may stay open long-term | `onError`, possibly after several values have been emitted |
| `Mono<Void>` | No data values | Expresses completion only | `onError` |

For a typical repository query, `Flux` usually represents a finite result set. The `Flux` type itself does not promise the source is always finite, always cold, or always accesses the database using a specific algorithm.

Reactive Streams does not use `onNext(null)` to express "not found". An entity having nullable fields is a different mapping concern from emitting a null element inside a publisher.

## 2. Commons and Reactor Do Not Provide Reactive Drivers for Every Store

Spring Data Commons provides reactive repository abstractions, such as `ReactiveCrudRepository`, and metadata for integration modules to handle methods. Reactor provides publisher types and composition operators. The storage module together with the driver is what determines how data is actually accessed.

Distinguish:

```text
Reactive repository interface
          |
          v
Spring Data module with reactive support
          |
          v
Reactive driver / client of the data store
          |
          v
Query execution and result mapping
```

The main examples in this lesson use **Spring Data R2DBC** with an appropriate database and mapping. Similar signatures may exist in other reactive modules, yet keywords, return types, and transactions must be confirmed separately.

Do not change a `JpaRepository` to return `Mono` and assume JPA becomes non-blocking. A blocking call remains blocking if executed inside a `Mono` without an appropriate execution strategy.

Even a bridge like the following merely wraps a blocking operation:

```java
Mono<PurchaseOrder> result = Mono.fromCallable(
        () -> blockingRepository.findById(id).orElseThrow());
```

`fromCallable` can defer invocation, but it does not change the driver or automatically shift work onto an appropriate thread. When blocking code must be integrated, that is a decision about execution boundaries, resources, and transactions; it is not equivalent to using a native reactive repository.

## 3. Model and Repository Used in Examples

Suppose `PurchaseOrder` has the following Java properties:

| Property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Order identifier |
| `tenantId` | `String` | Organization scope |
| `externalCode` | `String` | Code from external system |
| `status` | `OrderStatus` | Business status |
| `createdAt` | `Instant` | Creation timestamp |

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

Assume the entity, accessors, and R2DBC configuration are properly set up. Mapping details are omitted to focus on result types.

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface PurchaseOrderRepository
        extends ReactiveCrudRepository<PurchaseOrder, Long> {

    Mono<PurchaseOrder> findByTenantIdAndExternalCode(
            String tenantId,
            String externalCode);

    Flux<PurchaseOrder> findByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
            String tenantId,
            OrderStatus status);

    Mono<Long> countByTenantIdAndStatus(
            String tenantId,
            OrderStatus status);

    Mono<Boolean> existsByTenantIdAndExternalCode(
            String tenantId,
            String externalCode);
}
```

The repository also inherits base operations such as `findById`, `save`, `count`, `existsById`, and `deleteById` under the corresponding reactive contract. Having Reactor types on the interface does not replace the requirement to configure the right module, client, and mapping.

## 4. `Mono<T>`: Zero or One Result

### 4.1. Not Found Is Expressed by Empty Completion

```java
Mono<PurchaseOrder> order = repository.findById(id);
```

Under `ReactiveCrudRepository`'s find-by-id contract, if no entity exists, the publisher completes without emitting an element. It does not need to emit `null`, nor does it automatically emit a "not found" business exception.

If the application layer treats not-found as an error, express that policy:

```java
Mono<PurchaseOrder> requiredOrder = repository.findById(id)
        .switchIfEmpty(Mono.error(
                new IllegalStateException("Order not found")));
```

This converts a valid empty result at the repository layer into an error according to the application contract. It does not turn every database error into "not found".

### 4.2. `Mono` Does Not Mean the Query Picks the First Row Automatically

Consider:

```java
Mono<PurchaseOrder> findByTenantIdAndExternalCode(
        String tenantId, String externalCode);
```

The signature expects at most one result. In the example module's single-result query mechanism, if data matches multiple entities, it can emit a result-size error rather than picking an arbitrary row.

If the pair of tenant and external code must be unique, enforce appropriate data constraints in the store. `Mono` does not create uniqueness on its own.

If the requirement is genuinely to pick the latest order among many, express the limit and ordering in the query, for example where supported by the module:

```java
Mono<PurchaseOrder> findFirstByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
        String tenantId, OrderStatus status);
```

Do not replace a query requiring uniqueness with a first-element selection just to mask duplicate data.

### 4.3. Empty, `false`, and Zero Are Three Different Cases

| Publisher | Meaning on success |
| --- | --- |
| Empty `Mono<PurchaseOrder>` | No entity to emit |
| `Mono<Boolean>` emitting `false` | A value answering the existence question exists, and that value is false |
| `Mono<Long>` emitting `0L` | A count result exists, and the count is zero matching rows |
| Completed `Mono<Void>` | Operation completed with no data value |

For instance, `existsById` still emits a boolean value when the answer is false. `switchIfEmpty` does not run just because the boolean value is false.

Similarly, `count()` returning zero is not an empty publisher. Do not use "whether an element was emitted" in place of reading the count value.

## 5. `Flux<T>`: Multiple Results and Ordering

```java
Flux<PurchaseOrder> orders = repository
        .findByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
                tenantId, OrderStatus.PAID);
```

If no matching entities exist, `Flux` completes without emitting elements. If multiple entities exist, the caller processes the sequence of elements without being forced to collect everything into a list up front.

The `Flux` type itself does not create business ordering. In the example, ordering comes from `OrderByCreatedAtAscIdAsc`. Without an explicit sort, do not assume the first element is the latest or has the smallest id.

Cardinality-changing operators must be understood accurately:

| Operator | Result type | Meaning |
| --- | --- | --- |
| `flux.next()` | `Mono<T>` | Takes the first element if present; does not prove the source had only one element |
| `flux.singleOrEmpty()` | `Mono<T>` | Accepts zero or one element; errors if more than one |
| `flux.collectList()` | `Mono<List<T>>` | Collects elements and emits one list when the source completes |
| `flux.hasElements()` | `Mono<Boolean>` | Answers whether any element exists |

If you only need to check existence, a module-supported `existsBy...` usually expresses repository intent more clearly than loading entities just to call `hasElements()`.

If you only need a count, an appropriate `countBy...` lets the store execute the count instead of the application receiving every entity and counting them on the client side.

## 6. `Mono<List<T>>` Differs from `Flux<T>`

Both types can deliver similar data to the caller yet have different emission contracts:

```text
Flux<T>:
    first T -> second T -> ... -> complete

Mono<List<T>>:
    wait until collected -> emit one List<T> -> complete
```

Application-layer conversion example:

```java
Mono<List<PurchaseOrder>> listResult = repository
        .findByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
                tenantId, OrderStatus.PAID)
        .collectList();
```

If the source completes with no entities, `collectList()` emits an empty list. Because a list value is still emitted, it is not an empty `Mono`.

Consequences of `collectList()`:

- Emits the list only after the source completes successfully.
- Must hold all collected elements in memory.
- Unsuitable for collecting an unbounded source or an excessively large dataset without proper limits.

Do not infer from Reactor's ability to produce `Mono<List<T>>` that every derived repository method supports that signature directly. A nested list inside a wrapper is a query shape that must be confirmed by the module; the example here creates it via an operator at the application layer.

## 7. `Mono<Void>`: Completion Without Data

Base operations such as `deleteById` return a `Mono<Void>`:

```java
Mono<Void> deletion = repository.deleteById(id);
```

This publisher does not emit a `Void` or `null` element to signal success. Success is expressed by completion; failure is expressed by `onError`.

Because there is no `onNext`, the `map` below will never produce a success message:

```java
// No element for the map lambda to process.
Mono<String> message = repository.deleteById(id)
        .map(ignored -> "Deletion completed");
```

If a value is needed after the operation completes:

```java
Mono<String> message = repository.deleteById(id)
        .thenReturn("Deletion request completed");
```

The message reflects completion according to the operation's contract; it does not prove a matching row existed beforehand or report how many rows were deleted.

Two other pitfalls to avoid:

- `switchIfEmpty(...)` after a `Mono<Void>` can run even when the operation succeeded, because success still emits no value.
- `Mono.zip(...)` requires values from its sources to construct a tuple; do not pass a `Mono<Void>` source as a normal result value expecting the tuple to always be emitted.

If operations must be sequenced, use completion-based operators like `then(...)`. If you only need to wait for multiple sources to complete without collecting values, Reactor has appropriate operators like `Mono.when(...)`; they do not enforce business ordering among the sources on their own.

## 8. Publishers Often Defer Execution, Yet the Return Type Alone Is Not Proof

Many reactive repository operations create publishers with lazy/cold behavior: data work is triggered upon subscription rather than completing right on the Java call line.

```java
Mono<PurchaseOrder> pending = repository.findById(id);
```

The line above is not yet proof that the query was sent and results were read. However, do not conclude every error waits until subscription: query metadata errors can occur during repository initialization; some argument validations can fail immediately upon invocation.

Distinguish:

```text
Repository initialization and method resolution
                     |
Invoke method to obtain publisher
                     |
Subscription
                     |
Access store, read, and convert results
                     |
Complete or error
```

`Mono` or `Flux` states the signal shape; it does not guarantee every publisher is cold, that every subscription shares a result, or that an operation always runs only once.

### 8.1. Two Subscriptions Can Mean Two Executions

With a cold source, subscribing again can re-run the query. If the source is a write operation, the data side effect may also execute again depending on the implementation and specific state.

Operators like `retry` can resubscribe after an error. Therefore, retrying a write operation must account for idempotency and the possibility that the prior attempt already affected data before an error was observed. Reactive types do not create an "exactly-once" guarantee for every operation.

### 8.2. Keep Publishers Within a Managed Flow

The following pattern detaches the save operation from the result the caller receives:

```java
repository.save(order).subscribe();
return Mono.just("OK");
```

The caller can receive `OK` before saving completes, and errors from the manual subscription no longer flow through the same return chain.

Contracts tied to save outcomes should be chained directly:

```java
return repository.save(order)
        .map(saved -> "OK");
```

In a typical WebFlux application, the handler layer returns the publisher so the framework manages subscription at the appropriate boundary. Service/repository layers should compose and return publishers rather than sprinkling manual `subscribe()` calls.

`block()` is also a synchronous waiting boundary, not an operator that makes a query "more reactive". Placing it inside a non-blocking processing pipeline can forfeit the model's benefits and violate the threading requirements of the active thread.

## 9. Composing Queries with `map`, `flatMap`, and `then`

### 9.1. `map` for Synchronous Single-Value Transformation

```java
Mono<Long> orderId = repository.findById(id)
        .map(PurchaseOrder::getId);
```

If no entity is found, the lambda is not called and the result remains empty. If the mapping can yield no value, do not return null from the lambda as a way to represent empty; use a publisher composition approach matching that contract.

### 9.2. `flatMap` When the Next Step Returns a Publisher

Suppose `prepareUpdatedOrder(...)` is a synchronous business function producing the modified entity:

```java
Mono<PurchaseOrder> updated = repository.findById(id)
        .switchIfEmpty(Mono.error(
                new IllegalStateException("Order not found")))
        .flatMap(order -> repository.save(prepareUpdatedOrder(order)));
```

Using `map` for a lambda returning `repository.save(...)` produces a publisher nested inside a publisher, rather than flattening the save operation into the desired chain.

With multiple elements, `flatMap` can process multiple inner publishers concurrently and cause emission order to differ from source order. If business logic requires sequential processing, `concatMap` or another suitable strategy may be needed. Switching operators does not automatically give the store more connections or resources.

### 9.3. `then` Cares About Completion, Discarding Previous Values

```java
Mono<PurchaseOrder> secondResult = repository.save(firstOrder)
        .then(repository.save(secondOrder));
```

The flow waits for the first step to complete, then proceeds to the next step and returns the result of the next step. The entity value from the first save is not carried downstream as the final result.

If the next step needs the id or data from the first saved entity, use `flatMap` to preserve the data dependency instead of `then` while trying to read an external variable.

Two sequential saves chained together do not automatically form an atomic transaction. Atomicity requires corresponding reactive transaction infrastructure and boundaries.

## 10. Backpressure Is Not an SQL Result Limit

Reactive Streams allows subscribers to express demand for data. Backpressure helps coordinate pace between components supporting that mechanism, yet it does not mean:

- Every single-element request corresponds to exactly one network read.
- The driver performs no prefetching or buffering.
- The database avoids scanning or sorting many rows.
- A `Flux` automatically limits the total number of matching entities.

Example:

```java
Flux<PurchaseOrder> preview = repository
        .findByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
                tenantId, OrderStatus.PAID)
        .take(10);
```

`take(10)` limits how many elements the downstream chain receives and can cancel the upstream afterward. Do not treat it as a guarantee that every module added an exact `LIMIT 10` to the query or that the driver never read extra data.

If the limit requirement belongs to the query, express it via `First`/`Top`, `Pageable`, `Limit`, or a store-supported mechanism. Support for each approach must still be checked per module.

Similarly, `flux.sort(...)` may need to buffer data to sort before emitting results. If you want the store to sort, use the query's sort mechanism instead of assuming stream operators are pushed down to the database.

## 11. Reactive Transactions Require Proper Infrastructure and Scope

Operations composed in one publisher do not share a single transaction by default. With a store supporting reactive transactions, you can use an appropriate reactive transaction manager and a boundary such as `TransactionalOperator`.

Illustrative example, assuming `transactionalOperator` is configured for the same data source:

```java
Mono<PurchaseOrder> work = repository.save(firstOrder)
        .then(repository.save(secondOrder));

Mono<PurchaseOrder> transactionalWork = work
        .as(transactionalOperator::transactional);
```

This is a scope-structuring example, not a complete application configuration. Do not assume the same snippet creates a cross-datastore transaction or covers external services.

Reactive transactions are tied to the reactive context and subscription lifecycle via infrastructure mechanisms. Do not mechanically apply imperative transaction assumptions based on a single pinned thread.

If a step manually calls `subscribe()` to run another flow, that step can escape the managed composition scope. If an error is converted into successful completion by a recovery operator, transaction behavior must also be evaluated according to the signals the transaction scope actually observes.

## 12. Handling Errors Differs from Handling Empty Results

A query can end in three meaningfully distinct ways:

```text
Data exists
No data exists, yet the query succeeded
Query failed
```

For example, connection loss, invalid SQL, or data conversion errors belong to the failure group. Do not turn all of them into "not found":

```java
// Erases the distinction between infrastructure failure and no-entity result.
Mono<PurchaseOrder> hiddenFailure = repository.findById(id)
        .onErrorResume(error -> Mono.empty());
```

Only recover from error types for which business logic has an explicit policy. `switchIfEmpty` handles valueless completion; `onErrorResume` handles error signals. They are not interchangeable merely because both can switch to another publisher.

A `try/catch` wrapping only the method call that obtains a publisher will not catch errors emitted later upon subscription. Reactive errors must flow through the chain and be observed at an appropriate consumption boundary.

With `Flux`, some entities may already have been emitted before the source signals an error. If the application layer has already triggered external side effects for those entities, the final error does not automatically undo every side effect that already occurred. Design handling according to real transaction contracts and idempotency.

## 13. Corresponding Reactive Types in Other Ecosystems

The following types can play similar roles yet are not wholly identical:

| Need | Reactor | Typical RxJava 3 | Typical Kotlin coroutines |
| --- | --- | --- | --- |
| Zero or one value | `Mono<T>` | `Maybe<T>` | `suspend` function returning `T?` |
| Exactly one value on success | `Mono<T>` needing extra contract to handle empty | `Single<T>` | `suspend` function returning non-null type with corresponding contract |
| Multiple values | `Flux<T>` | `Flowable<T>`; `Observable<T>` has different backpressure mechanics | `Flow<T>` |
| Completion or error only | `Mono<Void>` | `Completable` | `suspend` function returning `Unit` |

`Single` differs from `Maybe`: not found cannot be expressed as a zero-element success under `Single`'s contract. `Mono` itself still allows empty, so do not treat `Mono<T>` as always equivalent to `Single<T>`.

`Flowable` implements Reactive Streams backpressure; `Observable` does not share that same backpressure contract. `Flow` operates under Kotlin's coroutine model with suspension and cancellation semantics, rather than being merely another name for `Flux`.

Spring Data Commons provides abstractions such as `RxJava3CrudRepository` and `CoroutineCrudRepository`. The existence of a common interface does not guarantee every store, version, or derived query supports all corresponding types completely.

Example Kotlin signatures on a module confirmed to support coroutine repositories:

```kotlin
import kotlinx.coroutines.flow.Flow
import org.springframework.data.repository.kotlin.CoroutineCrudRepository

interface PurchaseOrderRepository : CoroutineCrudRepository<PurchaseOrder, Long> {

    suspend fun findByTenantIdAndExternalCode(
        tenantId: String,
        externalCode: String
    ): PurchaseOrder?

    fun findByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
        tenantId: String,
        status: OrderStatus
    ): Flow<PurchaseOrder>
}
```

This is an alternative to a Java interface using Reactor, not extra declarations to mix arbitrarily on the same repository. When switching type systems, preserve contracts for emptiness, errors, cardinality, cancellation, and module support.

## 14. Paging, Projections, and Metadata Still Depend on the Store

A `Flux<PurchaseOrder>` does not automatically supply total counts or page counts. A `Pageable` parameter, if supported, can affect the query yet does not turn a publisher of entities into a `Page` with full metadata.

Likewise, do not assume a reactive repository accepts every combination:

```text
Mono<Page<T>>
Mono<Slice<T>>
Mono<Window<T>>
```

Verify each signature by module and query type. If the application needs content alongside totals, it may need to coordinate a data-fetching flow and a separate count query; when doing so, account for both cost and consistency between the two result sources.

Projections also require proper mapping. Returning `Flux<OrderSummary>` does not automatically fix a query selecting the wrong fields or missing aliases. Cases where a projection has incompatible null values can fail during conversion or result access, depending on the module's mechanism.

Reactive auditing, if supported by the module, also requires dedicated configuration for context and metadata. It does not automatically add tenant filters, guarantee uniqueness, or fix a query's cardinality contract.

## 15. Verifying Contracts via Actual Signals

A test that merely calls a method and asserts the publisher is non-null does not prove the query ran. There must be a subscription observing values, completion, or errors.

Example with Reactor Test's `StepVerifier`, assuming test fixtures and store setup are prepared:

```java
// Nonexistent code: one false value then complete.
StepVerifier.create(repository.existsByTenantIdAndExternalCode(
        "tenant-a", "missing-code"))
    .expectNext(false)
    .verifyComplete();

// No entity for id: completes without emitting elements.
StepVerifier.create(repository.findById(missingId))
    .verifyComplete();

// Count matching no rows: emits zero, not an empty Mono.
StepVerifier.create(repository.countByTenantIdAndStatus(
        "empty-tenant", OrderStatus.PAID))
    .expectNext(0L)
    .verifyComplete();
```

These examples require importing `reactor.test.StepVerifier` and the corresponding test dependency. They illustrate contract verification, not the configuration of a complete test application.

Additional meaningful cases:

- Single entity exists: `Mono` emits that exact entity and completes.
- Multiple entities on a single-result query: verify the module's error behavior or data constraints.
- Multi-result `Flux`: verify filter scope and ordering, not just element counts.
- `Mono<Void>`: verify completion, then check data side effects in an appropriate scope.
- Store error: emitted as an error, not unintentionally converted into an empty result.
- Cancellation or retry if the application relies on them: verify critical side effects according to the stack's actual capabilities.

A test checking only the happy path with data is insufficient to distinguish empty, `false`, zero, and valueless completion contracts.

## 16. Practice Exercises

### Exercise 1: Choosing the Return Type

Choose a starting type for these requirements on a module confirmed to support Reactor:

1. Find an order by identifier, which may not exist.
2. Fetch multiple `PAID` orders in chronological order.
3. Count `PAID` orders for a tenant.
4. Check whether an external code has appeared yet.
5. Delete by identifier and only need to know when the operation completes.

**Hint:** `Mono<PurchaseOrder>`, `Flux<PurchaseOrder>`, `Mono<Long>`, `Mono<Boolean>`, and `Mono<Void>`, respectively, with the corresponding query source or base method supported by the module.

### Exercise 2: Why Doesn't `map` Run After Delete?

A service writes:

```java
return repository.deleteById(id)
        .map(ignored -> "done");
```

**Analysis:** The source is `Mono<Void>`, which on success emits no value for `map`. If a message must be emitted after completion, use `thenReturn("done")`. Do not use the lambda not running to conclude the delete operation did not execute.

### Exercise 3: Why Didn't the Test Catch a Connection Error?

The test only creates `repository.findById(id)` and exits.

**Analysis:** The publisher may never have been subscribed to, so the data-access path never executed. You must consume and verify signals. That does not rule out another metadata error being caught early during repository creation.

### Exercise 4: `Flux` and an Empty List

A query with no matching entities is transformed via `collectList()`.

**Analysis:** The source `Flux` completes with zero elements, whereas the result is a `Mono` that emits an empty list and then completes. `switchIfEmpty` after `collectList()` will not detect an empty list, because the list itself is still an emitted value.

### Exercise 5: Distinguishing First Element from Uniqueness Verification

The caller uses `flux.next()` to avoid an error when a query expected to be unique returns multiple entities.

**Analysis:** That operator changed the contract to picking the first element. It does not prove data is unique and can mask a business bug. Choose the requirement clearly: take the first with proper sort/limit, or verify cardinality and enforce uniqueness.

## 17. Key Takeaways

- `Mono` expresses zero or one value, `Flux` expresses multiple values, and `Mono<Void>` expresses only completion or error.
- Empty, `false`, zero, an empty list, and valueless completion are distinct contracts.
- Reactive repositories require an appropriate module and driver; wrapping blocking JPA in a publisher does not create non-blocking access.
- Keep operations within a managed publisher chain, choose `map`, `flatMap`, and `then` appropriately, and distinguish empty results from error signals.
- Backpressure is not an SQL limit, publishers do not guarantee single execution, and transactions require corresponding reactive infrastructure.
- RxJava, coroutines, projections, and pagination wrappers must be verified against each module's actual capabilities, not merely inferred from return type similarity.

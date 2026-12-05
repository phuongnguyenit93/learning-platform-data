# Publisher Parameters and Empty Result Types

## Goals and Scope

In Spring Data reactive repositories, `Publisher` does not only appear in return types. Several methods also accept a publisher as a parameter to supply IDs or entities when the pipeline executes.

For example:

```java
Mono<Product> product = repository.findById(idPublisher);
```

This call raises two independent questions:

1. How many values does the repository take from the input publisher?
2. What does the resulting publisher represent when there is no data?

You cannot answer merely by seeing the word `Publisher` or `Mono`. You must read each method's contract and distinguish between **input emitting no elements**, **query finding nothing**, **a `false` value**, **completion without a value**, and **errors**.

This lesson focuses on the overloads of `ReactiveCrudRepository` in Spring Data Commons. Mapping examples use R2DBC; derived queries and advanced capabilities still depend on the store module.

## 1. There Are Two Publishers in One Call

A method that accepts a publisher and returns a publisher has two sides:

```text
Input Publisher<ID>
    -> supplies IDs according to the method contract
    -> repository executes the operation against the store
    -> Result Publisher emits data, completes, or errors
```

For example:

```java
Publisher<Long> idSource = Mono.just(10L);

Mono<Product> result = repository.findById(idSource);
```

`idSource` supplies the ID. `result` supplies the product or the terminal signal of the operation. They are not the same data stream and do not share the same cardinality merely because both are publishers.

Applications typically return `result` to the caller or framework. You do not need to subscribe to `idSource` manually to extract the ID beforehand, nor call `block()` and pass the extracted ID into the repository.

With data access deferred until subscription, the high-level pipeline is:

```text
Consumer subscribes to the result
    -> repository subscribes to the parameter source
    -> receives the required parameter
    -> executes store access
    -> delivers the result to the consumer
```

Exact subscription, buffering, and execution details belong to the implementation. A `Publisher` parameter type does not guarantee that each input element corresponds to a separate query.

## 2. Publisher Is a Protocol, Not an In-Memory Collection

In this lesson, `Publisher` is:

```java
import org.reactivestreams.Publisher;
```

A publisher can:

- Emit zero elements and complete.
- Emit one element.
- Emit many elements.
- Emit an error.
- Never complete.
- Behave differently when subscribed to again.

Therefore, a `Publisher<Long>` is not inherently a single ID, nor is it inherently a finite list of IDs already sitting in memory.

The following states are different:

```java
Publisher<Long> oneId = Mono.just(10L);
Publisher<Long> noId = Mono.empty();
Publisher<Long> severalIds = Flux.just(10L, 20L, 30L);
Publisher<Long> failedId = Mono.error(
        new IllegalStateException("Cannot resolve the identifier")
);
```

The input publisher must be a valid object. Do not pass `null` in place of an empty publisher.

Reactor also does not emit `null` elements:

```java
Long nullableId = null;

Mono<Long> idSource = Mono.justOrEmpty(nullableId);
```

Here `idSource` completes empty. It differs from `Mono.just(null)`, which is not a valid way to construct an element.

## 3. Each Overload Has Its Own Consumption Rules

Important forms on `ReactiveCrudRepository<T, ID>` include:

| Method | Publisher Parameter | How Input Is Interpreted | Result |
|---|---|---|---|
| `findById(Publisher<ID>)` | ID source | Uses the first emitted ID | `Mono<T>` |
| `existsById(Publisher<ID>)` | ID source | Uses the first emitted ID | `Mono<Boolean>` |
| `deleteById(Publisher<ID>)` | ID source | Uses the first emitted ID | `Mono<Void>` |
| `findAllById(Publisher<ID>)` | Source of IDs | Finds entities matching the supplied IDs | `Flux<T>` |
| `saveAll(Publisher<S>)` | Entity source | Saves entities from the source per contract | `Flux<S>` |
| `deleteAll(Publisher<? extends T>)` | Entity source | Deletes entities from the source per contract | `Mono<Void>` |

The three `...ById` methods in the first three rows do not mean "execute for every ID the source might emit".

Nor should you infer that every overload accepting `Iterable` has a matching overload accepting `Publisher`. For example, do not assume `deleteAllById(Publisher<ID>)` exists in the Commons contract merely because `findAllById` has a publisher form.

When extending repositories or writing custom query methods, supported signatures and publisher binding must be verified per store module. A publisher parameter does not automatically turn into a SQL `IN` clause, nor does it automatically require running one query per value.

## 4. findById(Publisher) Only Uses the First ID

For example:

```java
Publisher<Long> ids = Flux.just(10L, 20L, 30L);

Mono<Product> result = repository.findById(ids);
```

The meaning is to look up by the first ID, not to look up three products and pick one of them.

An easy case to misunderstand:

```text
ID source: 404, 10

ID 404 does not exist.
ID 10 exists.
```

`findById(ids)` is not an algorithm that "tries each ID until a product is found". When the first ID is `404`, not finding a product does not cause the method to automatically move on to ID `10`.

If the goal is to look up multiple IDs, use the appropriate method:

```java
Flux<Product> products = repository.findAllById(ids);
```

If the genuine goal is to try sequentially and take the first found product, express that explicitly via composition:

```java
Mono<Product> firstExisting = Flux.from(ids)
        .concatMap(repository::findById)
        .next();
```

Here, the source is mapped to per-ID lookups; `next()` selects the first resulting element. This is a different algorithm from the `findById(Publisher)` overload, with its own cost and cancellation characteristics.

Do not attach a mandatory side effect to later elements of an ID source and pass that source to a method that only needs one ID. The source may be cancelled once it supplies the needed value.

## 5. Mono.from Picks the First Element, Without Enforcing Exactly One Element

A common composition pattern:

```java
Mono<Product> result = Mono.from(idSource)
        .flatMap(repository::findById);
```

`Mono.from(...)` adapts a source to zero or one element by taking the first element. It does not verify that the original source contained strictly one element.

If the business contract requires the source to contain strictly one ID, model that requirement explicitly:

```java
Mono<Long> exactlyOneId = Flux.from(idSource)
        .singleOrEmpty()
        .switchIfEmpty(Mono.error(
                new IllegalArgumentException(
                        "Exactly one identifier is required"
                )
        ));
```

In this pattern:

- No ID: converted into a missing-input error.
- One ID and the source completes: accepted.
- More than one ID: cardinality error from `singleOrEmpty`.

Checking that there is strictly one element requires observing enough of the source to confirm. A source that emits one ID and never completes can cause the check to keep waiting. A parameter source for an "exact single ID" requirement must have an appropriate lifecycle.

If the API only promises to use the first ID, do not add a cardinality check that contradicts that contract. What matters is naming and documenting the policy accurately.

## 6. Empty Input Differs from Not-Found Output

Consider two situations:

```text
A. The ID source completes without emitting any ID.
B. The ID source emits 10, but the store has no product 10.
```

Both can result in a pipeline completing with no product, yet the business reasons differ.

| Situation | Question to Resolve |
|---|---|
| No ID | Is the request missing required input? |
| Has ID but no entity | Should not-found be reported or an empty result preserved? |
| ID source errors | How should parameter-retrieval errors be propagated or mapped? |
| Store errors | Should infrastructure errors be retried or mapped? |

A pattern handling both levels clearly:

```java
Mono<Product> result = Mono.from(idSource)
        .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Identifier is required")
        ))
        .flatMap(id -> repository.findById(id)
                .switchIfEmpty(Mono.error(
                        new NoSuchElementException(
                                "Product not found: " + id
                        )
                )));
```

The first `switchIfEmpty` applies to the ID source. The second `switchIfEmpty` applies to the lookup result for an already-present ID.

Placing only one fallback at the very end of the entire pipeline can cause the application to lose the distinction between "no ID" and "no record".

`switchIfEmpty` only reacts to completion without elements. It does not catch errors; errors from the ID source or database still propagate unless handled by a dedicated error operator.

## 7. Mono<Boolean>: false Is a Value, Not an Empty Result

When an existence check actually runs, the value `false` means a negative check result:

```text
onNext(false) -> onComplete
```

This differs from:

```text
onComplete
```

The `Mono<Boolean>` type still permits zero elements in terms of cardinality. In particular, do not assume that passing an empty ID source automatically has the same meaning as checking a non-existent ID.

You can see the difference through pipeline composition:

```java
Mono<Boolean> exists = Mono.from(idSource)
        .flatMap(repository::existsById);
```

If `idSource` is empty, `flatMap` receives no ID to invoke the check. This pipeline completes empty rather than emitting `false` automatically.

For the repository's direct overload, check the contract and behavior of the module in use when the parameter source is empty. A stable design at the application layer is to choose the policy before calling the store.

### Policy 1: Missing ID Is an Error

```java
Mono<Boolean> exists = Mono.from(idSource)
        .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Identifier is required")
        ))
        .flatMap(repository::existsById);
```

### Policy 2: Missing ID Defaults to false

```java
Mono<Boolean> existsOrFalse = Mono.from(idSource)
        .flatMap(repository::existsById)
        .defaultIfEmpty(false);
```

This is a business decision of the pipeline, not a rule that every empty publisher must turn into `false`.

If the source emits an error, `defaultIfEmpty(false)` does not swallow that error. A fallback like `onErrorReturn(false)` means something else and can mask an unreachable database as "does not exist".

## 8. Mono<Void> Represents Completion, Not a Missing Entity

A delete operation typically returns:

```java
Mono<Void> deletion = repository.deleteById(id);
```

Upon normal completion, it emits no value via `onNext`. The absence of elements is itself the success shape of the operation, not proof of "not found to delete".

| Handling | Actual Behavior with `Mono<Void>` |
|---|---|
| `map(value -> true)` | No element to invoke the function |
| `doOnNext(...)` | Not called on normal value-less completion |
| `thenReturn(true)` | Emits `true` after successful completion |
| `hasElement()` | No data element to report presence |
| `switchIfEmpty(fallback)` | Fallback is selected when the source completes normally without a value |

### 8.1. Do Not Use switchIfEmpty After Delete to Infer Not Found

An error-prone approach:

```java
repository.deleteById(id)
        .switchIfEmpty(Mono.error(
                new NoSuchElementException("Product not found")
        ));
```

A successful deletion is still a `Mono<Void>` with no elements. Therefore, the fallback can turn successful completion itself into an error.

Similarly, the following also misses the target:

```java
repository.findById(id)
        .flatMap(repository::delete)
        .switchIfEmpty(Mono.error(
                new NoSuchElementException("Product not found")
        ));
```

After `flatMap(repository::delete)`, the entity data has already been replaced by the completion of the delete operation. Absence of elements at that point cannot distinguish whether an entity was found beforehand.

Handle emptiness before transitioning to the `Mono<Void>`-returning operation:

```java
Mono<Void> deletion = repository.findById(id)
        .switchIfEmpty(Mono.error(
                new NoSuchElementException("Product not found")
        ))
        .flatMap(repository::delete);
```

This read-then-delete path checks existence at read time. It does not by itself guarantee the deleted row count under concurrent operations; that requirement needs consistency mechanisms or an API with an affected-row-count contract suited to the store.

### 8.2. thenReturn Only Confirms Completion per the Operation Contract

```java
Mono<String> response = repository.deleteById(id)
        .thenReturn("Deletion operation completed");
```

The chain only emits the message after normal completion. It does not by itself prove that a row existed or that exactly one row was deleted.

Do not use `defaultIfEmpty(null)` to fabricate data for `Mono<Void>`. Reactor does not treat `null` as a valid signal element.

## 9. Empty Sources with Multi-Element Methods

With finite sources containing zero elements:

```java
Publisher<Long> noIds = Flux.empty();
Publisher<Product> noProducts = Flux.empty();
```

Distinguish each overload clearly:

| Call | Input Meaning |
|---|---|
| `findAllById(noIds)` | Supplies no IDs to find |
| `saveAll(noProducts)` | Supplies no entities to save |
| `deleteAll(noProducts)` | Supplies no entities to delete |
| `deleteAll()` | Requests deleting everything per the zero-arg method contract |

Passing an empty entity publisher to `deleteAll(Publisher)` is not equivalent to calling `deleteAll()`. Choosing the right overload is part of the contract, not a syntactic detail.

Results should typically be interpreted by shape:

- A multi-read with no entities returned is a `Flux` that completes empty.
- A save over an empty source emits no saved entities.
- A delete over an empty entity source completes with no result value.
- An error from the input source remains distinct from empty completion.

Do not use `switchIfEmpty(repository.findAll())` just to "nicely handle" an empty ID list if that accidentally turns a request with no IDs into a full-table query. Only add a scope-expanding fallback when business rules genuinely require it.

A source that emits several entities and then errors is also not the same as an empty source. Some write operations may already have run before the error. Rollback requires appropriate transactions, not merely a publisher parameter type.

## 10. Finding Multiple IDs Does Not Guarantee One Result per ID

`findAllById` returns the entities found. Do not assume:

- Every input ID exists.
- The number of resulting entities equals the number of input IDs.
- Results preserve input order.
- Duplicate IDs produce an identical count of duplicate entity emissions.
- The implementation runs an independent query per ID.

The store may group or buffer IDs to execute the query. An input publisher does not by itself guarantee streaming partial processing of an infinite ID source. An implementation that needs to collect finite input may wait for the source to complete before the corresponding query step.

If an API needs a per-ID result in exact order, represent it explicitly. For example:

```java
import java.util.Optional;

public record ProductLookup(
        Long requestedId,
        Optional<Product> product
) {
}
```

Pipeline:

```java
Flux<ProductLookup> lookups = Flux.from(idSource)
        .concatMap(id -> repository.findById(id)
                .map(product -> new ProductLookup(
                        id,
                        Optional.of(product)
                ))
                .defaultIfEmpty(new ProductLookup(
                        id,
                        Optional.empty()
                )));
```

Each ID processed here produces a `ProductLookup`: found or not found. `Optional.empty()` is data inside the wrapper, not a `null` element.

This pattern can issue more queries than `findAllById`. It fits when requiring a per-ID result matters more than a batched query strategy. Choosing `concatMap` expresses sequential processing in source order; do not use `flatMap` and assume completion order is preserved.

You do not need to wrap every repository result in `Mono<Optional<T>>`. The wrapper is only useful when the application wants absence to become data carrying additional context.

## 11. Deleting by an ID Stream Must Be Expressed Explicitly

If you want to delete every ID in a source, do not pass a whole `Flux<ID>` to an overload that only uses the first ID.

One composition you can use:

```java
Mono<Void> deleteAllRequested = Flux.from(idSource)
        .concatMap(repository::deleteById)
        .then();
```

Here:

1. Each ID creates a `deleteById(ID)` operation.
2. `concatMap` sequences operations in source order.
3. `then()` reduces the entire chain to a final completion.

The result does not provide the deleted row count. When one step errors, the pipeline also does not automatically guarantee that earlier steps are rolled back.

If the entire stream requires a transaction, use a reactive transaction mechanism compatible with the store. If you need the performance of a single delete command over a set of IDs, a store-specific query or API with an explicit result contract may be needed.

For derived queries with scalar parameters, composition should also be explicit. Suppose the repository supports:

```java
Flux<Product> findByCategory(String category);
```

A source supplying a single category can be chained like this:

```java
Flux<Product> products = Mono.from(categorySource)
        .flatMapMany(repository::findByCategory);
```

An empty category source causes this pipeline to skip calling the query. If you want to process multiple categories, explicitly describe iterating and combining results rather than assuming the method does so automatically when changing a parameter to a publisher.

## 12. R2DBC Example: Service Explicitly Choosing Empty Policies

Mapping example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;

@Table("product")
public record Product(
        @Id Long id,
        String name,
        String category
) {
}
```

Repository:

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;

public interface ProductRepository
        extends ReactiveCrudRepository<Product, Long> {
}
```

Each public type is a separate source unit. The application requires an appropriate schema, connection factory, and R2DBC configuration. Commons provides the repository contract, not a database connection itself.

Service:

```java
import java.util.NoSuchElementException;

import org.reactivestreams.Publisher;
import org.springframework.stereotype.Service;

import reactor.core.publisher.Mono;

@Service
public class ProductLookupService {

    private final ProductRepository repository;

    public ProductLookupService(ProductRepository repository) {
        this.repository = repository;
    }

    public Mono<Product> findRequired(Publisher<Long> idSource) {
        return requireFirstId(idSource)
                .flatMap(id -> repository.findById(id)
                        .switchIfEmpty(Mono.error(
                                new NoSuchElementException(
                                        "Product not found: " + id
                                )
                        )));
    }

    public Mono<Boolean> existsForRequiredId(
            Publisher<Long> idSource
    ) {
        return requireFirstId(idSource)
                .flatMap(repository::existsById);
    }

    public Mono<Void> deleteRequired(Publisher<Long> idSource) {
        return findRequired(idSource)
                .flatMap(repository::delete);
    }

    private Mono<Long> requireFirstId(
            Publisher<Long> idSource
    ) {
        if (idSource == null) {
            return Mono.error(new IllegalArgumentException(
                    "Identifier publisher must not be null"
            ));
        }

        return Mono.from(idSource)
                .switchIfEmpty(Mono.error(
                        new IllegalArgumentException(
                                "Identifier is required"
                        )
                ));
    }
}
```

The service's policy is:

| Situation | Outcome |
|---|---|
| Publisher parameter is `null` | Input error |
| Valid publisher emits no ID | Missing-ID error |
| Publisher emits multiple IDs | Uses first ID as named by helper |
| Has ID but no product on required read | Not-found error |
| Checking a non-existent ID | `false` value from existence check |
| Deleting after finding | `Mono<Void>` completion or error |

The service returns the pipeline to the caller without subscribing itself to split work into a separate stream. Mapping errors into HTTP responses or task results belongs to the application's boundary layer.

The example does not yet add a transaction or locking policy for the read-then-delete step. If business rules require consistency across steps, add it using the store's capabilities.

## 13. Operator Position Determines the Meaning of Empty

An emptiness-handling operator only sees the pipeline segment preceding it.

| Position | What Empty Can Mean |
|---|---|
| After ID source | No parameter received |
| After `findById` | No matching entity |
| After `filter` | Data existed but was filtered out by predicate |
| After `flatMap` to `Mono<Void>` | Operation completed without a value |
| After `then()` | Previous data was intentionally discarded |

For example:

```java
repository.findById(id)
        .filter(product -> "BOOK".equals(product.category()))
        .switchIfEmpty(Mono.error(
                new NoSuchElementException("No matching product")
        ));
```

The fallback does not only mean the ID does not exist. It can also be chosen because the product exists but its category does not match.

If the two situations require different errors, handle the lookup result first and then apply the separate business check.

### zip and Empty Sources

`zip` needs elements from all sources to build the combined result. One source completing empty leaves insufficient data to build a tuple; nor should you rely on `zip` to guarantee all side effects are subscribed and executed when a source can be empty.

In particular, `Mono<Void>` does not supply a `Void` value to zip. If the goal is to chain a step after an operation completes, use `then`. If the goal is to coordinate completion across multiple sources, choose an operator with suitable completion semantics.

### collectList Turns Empty into a Collection Value

```java
Mono<List<Product>> list = repository.findAllById(idSource)
        .collectList();
```

If upstream completes with no entities, the result is an empty list emitted as a value. Therefore, `switchIfEmpty` placed after `collectList()` is not triggered to detect a zero-length list.

If you need a dedicated policy for an empty list, inspect the list contents. Also remember that `collectList()` buffers data in memory and waits for upstream to complete.

## 14. Error, Cancellation, and Resubscription Are Not Empty

### 14.1. Error Is Not Empty Completion

```java
Mono<Product> result = repository.findById(id)
        .switchIfEmpty(Mono.error(
                new NoSuchElementException("Product not found")
        ));
```

Database errors do not enter the `switchIfEmpty` fallback. This behavior should be preserved unless you want "not found" to mask an infrastructure failure.

An overly broad `onErrorResume(error -> Mono.empty())` can turn a genuine error into empty, which a downstream fallback then misinterprets as the wrong cause.

### 14.2. Cancellation Is Not Successful Completion

When a consumer cancels a subscription, the source may stop supplying IDs or results. Do not assume cancellation equals `onComplete`, nor assume all database operations were undone.

For methods using the first ID, do not place mandatory logic on the remainder of the ID source. Once the needed ID is obtained, the source is no longer expected to be drained.

### 14.3. Resubscription May Re-Read Parameters and Re-Run Operations

If the parameter source is cold, a new subscription can generate new IDs or data. If the resulting publisher is subscribed to multiple times or retried, both parameter retrieval and store access may execute again.

For write operations, that can cause repeated side effects. Do not treat a parameter having type `Mono` as proof that the value was captured once and reused forever.

Hot sources may also emit before the repository subscribes, depending on source characteristics. Choose a parameter source with a clear per-request lifecycle rather than using an arbitrary shared event stream as an ID variable.

## 15. Verifying Signals with Focused Scenarios

Reactor Test can verify foundational semantics without a database.

### 15.1. Selecting the First ID

```java
StepVerifier.create(
        Mono.from(Flux.just(10L, 20L))
)
        .expectNext(10L)
        .verifyComplete();
```

This tests the semantics of `Mono.from`; it does not replace integration testing of repository overloads.

### 15.2. false Is Data

```java
StepVerifier.create(
        Mono.just(false).defaultIfEmpty(true)
)
        .expectNext(false)
        .verifyComplete();
```

The fallback does not run because the source already emitted an element, even though that element has the value `false`.

### 15.3. Mono<Void> Completes Empty

```java
StepVerifier.create(
        Mono.<Void>empty()
                .switchIfEmpty(Mono.error(
                        new IllegalStateException(
                                "Fallback was selected"
                        )
                ))
)
        .expectError(IllegalStateException.class)
        .verify();
```

This example explains why you should not place `switchIfEmpty` after a `Mono<Void>` delete operation to infer not found.

When using the examples above, import:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
```

With a real repository, you also need to test against the store module and explicitly prepared data:

| Scenario | What to Verify |
|---|---|
| Publisher emits an existing ID | Corresponding entity is returned |
| Publisher emits a non-existent ID | Result has no entity per query contract |
| Publisher emits multiple IDs to `findById` | Does not turn into a query for all IDs |
| First ID does not exist, second ID exists | Does not keep trying until an entity is found |
| Empty ID publisher | Service input policy is applied |
| `findAllById` with missing IDs | Do not assume result count equals ID count |
| `deleteAll(Publisher)` receives empty source | Not confused with zero-arg `deleteAll()` |
| ID source errors | Error is not interpreted as a missing parameter |
| Delete operation completes | Do not wait for a `Void` element |
| Write stream errors mid-way | Transaction and retry policies match design |

Do not mock a single `Mono` value and conclude the module handles all overloads identically. Integration tests must verify the actual repository path.

## 16. Diagnosing Common Errors

| Symptom | Cause to Examine |
|---|---|
| Passing multiple IDs but only one ID processed | Using an overload that takes only the first element |
| First ID finds nothing even though later IDs exist | Confusing `findById(Publisher)` with a find-first-existing algorithm |
| `Mono<Boolean>` does not invoke `map` | ID source or upstream segment completed empty |
| Successful delete reports not found | Placed `switchIfEmpty` after `Mono<Void>` |
| Not receiving `true` from `map` after delete | No data element to map |
| Multi-ID query returns fewer results | Some IDs do not exist; no guarantee of one result per ID |
| Query receiving empty list reads the whole table | Fallback broadened scope beyond original intent |
| `switchIfEmpty` does not run after `collectList` | Empty list is still a single result element |
| Fails only when source does not complete | Operator or implementation requires completion to process full input |
| Infrastructure error reported as not found | Overly broad error handling converted error into empty |
| Behavior changes when switching stores | Over-generalized binding or buffering behavior of one module |

## 17. Practice Exercise

Using a reactive repository supported by your chosen store:

1. Create three ID sources: single-element, multi-element, and empty.
2. Compare `findById(Publisher)` with `findAllById(Publisher)`.
3. Explicitly choose a policy for whether a missing ID is an error or a valid result.
4. Distinguish missing ID from having an ID with no matching entity.
5. Write an existence check without confusing `false` with empty.
6. Write a delete operation requiring the entity to exist, placing emptiness handling before the delete step.
7. Test an empty entity source with `deleteAll(Publisher)` and explain why it differs from the zero-argument method.
8. If one result per ID is required, design a wrapper carrying both the requested ID and the lookup status.

The key takeaway to be able to explain is: **the method contract dictates how the input Publisher is consumed; operator position dictates the meaning of empty; Mono<Void> uses completion as its success outcome, whereas false remains a data value**. Query, transaction, and stream execution capabilities must be applied accurately according to the store module.
# suspend, Flow, and Converting from Mono or Flux

## Objectives and Scope

In Spring Data, a data access feature can be expressed using Reactor or Kotlin coroutines when the store module has suitable infrastructure:

- Reactor uses `Mono<T>` and `Flux<T>`.
- Coroutines use `suspend` functions for a single result or completion.
- `Flow<T>` represents a sequence of results collected through coroutine mechanisms.

Converting between these forms must preserve the semantics of result count, absence, errors, and execution lifecycle. Replacing `Mono<T>` with `T` without considering empty results can alter the business contract.

This lesson helps you:

1. Choose `suspend fun ...: T`, `T?`, `Unit`, or `Flow<T>` based on actual outcomes.
2. Use adapters instead of `block()` and manual subscriptions.
3. Distinguish signal adaptation from changing I/O characteristics.
4. Keep cancellation, context, and transactions clear when bridging Reactor and coroutines.
5. Apply those patterns to a repository of a supported store.

The concrete example uses R2DBC. Commons provides the shared abstractions, while drivers, mapping, and transactions must be configured per store module. Do not infer that a synchronous JPA repository becomes non-blocking merely by being called from a suspend function.

## 1. Choose the Result Type Before Choosing an Adapter

Start with the business question: how many values must an operation return, and is "not found" acceptable?

| Result Contract | Reactor Form | Suitable Coroutine Form |
|---|---|---|
| Exactly one required value | `Mono<T>` with an error policy if empty | `suspend fun ...: T` |
| Zero or one value | `Mono<T>` | `suspend fun ...: T?` |
| Completion, no returned data | `Mono<Void>` | `suspend fun ...: Unit` |
| Zero to many values | `Flux<T>` | `fun ...: Flow<T>` |
| A fully gathered collection | `Mono<List<T>>` | `suspend fun ...: List<T>` |

These rows express contracts, not mechanical type renaming.

For example:

```kotlin
suspend fun findProduct(id: Long): Product?
suspend fun requireProduct(id: Long): Product
suspend fun deleteProduct(id: Long)
fun findActiveProducts(): Flow<Product>
```

`findProduct` permits no result. `requireProduct` requires an error-reporting policy when data is missing. `deleteProduct` completes or throws an error without providing a deleted row count. A `Flow` can complete without emitting any elements.

Also distinguish:

- `false` is a `Boolean` value.
- An empty list is a `List<T>` value.
- `null` is a value permitted by type `T?`.
- An empty flow emits no elements.
- Exceptions represent errors and should not be arbitrarily turned into not-found.

## 2. suspend Suspends the Coroutine at Suitable Suspension Points

A suspend function can be written in sequential order:

```kotlin
suspend fun loadView(id: Long): ProductView {
    val product = requireProduct(id)
    return ProductView(
        id = requireNotNull(product.id),
        name = product.name
    )
}
```

Callers see a sequential logical flow. When internal operations support suspension, the coroutine can suspend while waiting for results without holding a thread just for I/O waiting.

Understand the limits accurately:

- A suspend function runs in the caller's coroutine context.
- Calling a suspend function does not automatically spawn background work.
- Two consecutive suspend calls still execute sequentially unless concurrency is explicitly introduced.
- There is no guarantee a coroutine always resumes on the exact same physical thread.
- Blocking code inside still blocks whichever thread executes it.

The following example still calls a synchronous JPA API:

```kotlin
suspend fun findWithJpa(id: Long): Customer? =
    jpaRepository.findByIdOrNull(id)
```

The `suspend` keyword does not change how JDBC or JPA waits on the database. If blocking code must be integrated, a separate execution boundary and resource policy are required, compatible with the transaction in use.

## 3. Flow Represents a Sequence to Be Collected

A flow is consumed with a terminal operation such as `collect` or `toList`:

```kotlin
import kotlinx.coroutines.flow.collect

suspend fun inspectProducts(products: Flow<Product>) {
    products.collect { product ->
        println(product.name)
    }
}
```

The example only illustrates sequence consumption. A web service typically returns the flow to an appropriate boundary layer rather than printing or gathering all data itself.

For a typical cold source:

```text
Create Flow
    -> describes processing steps

Collect Flow
    -> executes source
    -> receives each element
    -> completes, errors, or gets cancelled
```

Flows also have shared or hot source variants. Do not assume every flow restarts from the beginning with the same data for each collector.

A convenience is that transforms in operators like `map` can call suspend functions:

```kotlin
val views: Flow<ProductView> = products.map { product ->
    buildView(product)
}
```

The example assumes `buildView` can be a suspend function. In a simple flow, elements are processed sequentially; parallel execution does not happen automatically just because the transform can suspend.

## 4. Adapter Libraries and Imports

Commonly used imports:

```kotlin
import kotlinx.coroutines.reactive.asFlow
import kotlinx.coroutines.reactor.asFlux
import kotlinx.coroutines.reactor.awaitSingle
import kotlinx.coroutines.reactor.awaitSingleOrNull
import kotlinx.coroutines.reactor.mono
```

Roles:

| API | Conversion |
|---|---|
| `Mono<T>.awaitSingle()` | Awaits a Mono's required single result inside a coroutine |
| `Mono<T>.awaitSingleOrNull()` | Awaits a result or receives null when the Mono is empty |
| `Publisher<T>.asFlow()` | Converts a Reactive Streams source into a Flow |
| `Flow<T>.asFlux()` | Converts a Flow into a Flux |
| `mono { ... }` | Wraps suspending work into a Mono |

`asFlow` here belongs to the Reactive Streams adapter, whereas `asFlux`, `mono`, and the Mono awaiting extensions belong to Reactor integration.

The application needs the corresponding coroutine and adapter libraries, typically involving `kotlinx-coroutines-core`, `kotlinx-coroutines-reactive`, and `kotlinx-coroutines-reactor`. Versions must be compatible with the Spring, Reactor, and Kotlin versions in use.

Same-named imports from other libraries may have different receivers or contracts. Read the type of the object being converted rather than relying solely on IDE-suggested function names.

Adapters bridge two execution models. They do not add a connection factory, alter mapping, or supply store features that are not supported.

## 5. Converting Mono to a Single Suspend Result

### 5.1. Use awaitSingle When a Value Is Required

```kotlin
import kotlinx.coroutines.reactor.awaitSingle

suspend fun requireProduct(id: Long): Product =
    reactiveProducts.findById(id).awaitSingle()
```

The function receives a product if the Mono emits a value. If the Mono completes empty, `awaitSingle` reports a missing-element error rather than fabricating a `Product` or returning null.

If business logic needs a more descriptive exception, handle emptiness explicitly:

```kotlin
import java.util.NoSuchElementException

import kotlinx.coroutines.reactor.awaitSingleOrNull

suspend fun requireProduct(id: Long): Product =
    reactiveProducts.findById(id).awaitSingleOrNull()
        ?: throw NoSuchElementException(
            "Product not found: $id"
        )
```

These two examples are alternative implementations for the same need. Choose the one fitting the application's error contract.

### 5.2. Use awaitSingleOrNull When Absence Is Acceptable

```kotlin
suspend fun findProduct(id: Long): Product? =
    reactiveProducts.findById(id).awaitSingleOrNull()
```

Rules:

| Mono Signal | Result in Suspend Function |
|---|---|
| Emits product then completes | Returns product |
| Completes empty | Returns null |
| Emits error | Throws corresponding exception |
| Not yet finished | Coroutine keeps awaiting unless cancelled or governed by another policy |

`awaitSingleOrNull` does not turn connection errors into null. This is an important distinction between data not found and failed data access.

Do not catch all exceptions and return null just to keep a nullable return type. That breaks the error contract.

### 5.3. Do Not Use block in Coroutine Services

An error-prone approach:

```kotlin
suspend fun findProduct(id: Long): Product? =
    reactiveProducts.findById(id).block()
```

`block()` blocks the calling thread while waiting. It fails to leverage suspension and may be disallowed on event-loop threads.

The `await...` adapters integrate waiting with coroutines and support cancellation according to the library's mechanisms.

## 6. Converting Mono<Void> to Unit

A reactive delete operation typically emits no data:

```kotlin
fun deleteById(id: Long): Mono<Void>
```

How to write the corresponding suspend function:

```kotlin
import kotlinx.coroutines.reactor.awaitSingleOrNull

suspend fun deleteProduct(id: Long) {
    reactiveProducts.deleteById(id).awaitSingleOrNull()
}
```

The function with a block body above returns `Unit`. If the operation emits an error, it is thrown; if it completes normally, the function finishes.

Do not use `awaitSingle()` on a `Mono<Void>` that completes without an element. Having no element is the success shape of this operation.

Nor should you assume completion proves an entity previously existed. `Mono<Void>` provides neither the deleted entity nor an affected row count.

If you need to report an error when not found:

```kotlin
suspend fun deleteRequiredProduct(id: Long) {
    val product = reactiveProducts.findById(id)
        .awaitSingleOrNull()
        ?: throw NoSuchElementException(
            "Product not found: $id"
        )

    reactiveProducts.delete(product).awaitSingleOrNull()
}
```

The example checks existence at read time. Consistency between read and delete, especially under concurrency, requires appropriate store mechanisms or transactions.

## 7. Converting Flux to Flow

Convert directly when continuing to process a sequence:

```kotlin
import kotlinx.coroutines.reactive.asFlow

fun activeProducts(): Flow<Product> =
    reactiveProducts.findByActiveTrue().asFlow()
```

The adapter subscribes to the Reactive Streams source when the flow is collected. Values, errors, and completion signals are bridged into the collection lifecycle.

You can chain coroutine operators:

```kotlin
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.reactive.asFlow

fun activeViews(): Flow<ProductView> =
    reactiveProducts.findByActiveTrue()
        .asFlow()
        .map { product ->
            ProductView(
                id = requireNotNull(product.id),
                name = product.name
            )
        }
```

There is no need to gather all products into a list just to adapt an API from Reactor to coroutines.

### 7.1. When a List Is Truly Needed

Both approaches below materialize the entire result set:

```kotlin
val products: List<Product> =
    reactiveProducts.findAll()
        .collectList()
        .awaitSingle()
```

```kotlin
import kotlinx.coroutines.flow.toList

val products: List<Product> =
    reactiveProducts.findAll()
        .asFlow()
        .toList()
```

They suit finite sets of controlled size. They consume memory proportional to the result and wait for the source to complete.

A non-completing source will never yield a final list. Converting `Flux` to `Flow` and calling `toList` does not solve that issue.

### 7.2. Taking the First Element Differs from Requiring Exactly One

If business logic only wants the first element:

```kotlin
val first: Product? = reactiveProducts.findAll()
    .next()
    .awaitSingleOrNull()
```

`next()` picks the first element without verifying the entire source contains only one element.

If the contract requires the source to contain exactly one element, use an operator that checks cardinality accordingly. Do not use "take first" to mask a query that ought to return a unique result.

## 8. Converting Flow or Suspend Work Back to Reactor

A boundary layer may need to return Reactor types to Java callers or existing reactive APIs.

### 8.1. Flow to Flux

```kotlin
import kotlinx.coroutines.reactor.asFlux

fun activeAsFlux(): Flux<ProductView> =
    productService.activeViews().asFlux()
```

The Flux subscriber controls the consumption lifecycle. With a cold flow, a new subscription may trigger a new collection. The adapter does not automatically cache results.

### 8.2. Suspend Work to Mono

```kotlin
import kotlinx.coroutines.reactor.mono

fun findAsMono(id: Long): Mono<ProductView> =
    mono {
        productService.find(id)
    }
```

The example assumes `productService.find` is a suspend function returning `ProductView?`.

The `mono` builder creates a source so the coroutine work runs when subscribed. A null result in the builder's contract is represented by an empty completing Mono; it is not emitted as a null element.

Errors in the suspend work are represented as Mono error signals. When the subscription is cancelled, the associated coroutine work is cancelled as supported by the adapter.

Do not use:

```kotlin
fun findAsMono(id: Long): Mono<ProductView> =
    Mono.just(
        runBlocking {
            productService.requireView(id)
        }
    )
```

Java evaluates arguments before calling `Mono.just`; `runBlocking` here blocks the caller while constructing the publisher.

A proper builder keeps execution inside the subscription's lifecycle rather than running it eagerly during API construction.

## 9. Flow Can Contain Null, Reactor Cannot Emit Null

Kotlin allows declaring:

```kotlin
val names: Flow<String?>
```

Reactor does not accept `null` as an `onNext` element. Therefore, before converting a nullable flow to a Flux, decide how to represent absence.

If nulls do not need to be retained:

```kotlin
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.reactor.asFlux

val nonNullNames: Flux<String> =
    names.filterNotNull().asFlux()
```

This option drops null elements. It changes the element count and is only suitable when that is the intended policy.

If one result per request is needed, use a non-null wrapper:

```kotlin
data class ProductLookup(
    val requestedId: Long,
    val product: Product?
)
```

A `ProductLookup` is always a valid object to emit. The not-found state lives inside its nullable property.

Do not cast or use `!!` solely to bypass type differences between the two models. Preserve clear absence semantics.

## 10. Complete Example Across Access and Service Layers

The example below uses R2DBC with an immutable model. Each type is understood as an appropriate source unit in the application.

### 10.1. Model and Reactive Repository

```kotlin
import java.math.BigDecimal

import org.springframework.data.annotation.Id
import org.springframework.data.relational.core.mapping.Table

@Table("product")
data class Product(
    @field:Id
    val id: Long? = null,
    val name: String,
    val price: BigDecimal,
    val active: Boolean = true
)
```

```kotlin
import org.springframework.data.repository.reactive.ReactiveCrudRepository

import reactor.core.publisher.Flux

interface ReactiveProductRepository :
    ReactiveCrudRepository<Product, Long> {

    fun findByActiveTrue(): Flux<Product>
}
```

The schema must match the mapping, where the ID assignment strategy aligns with creating new objects with `id = null`. Connection factory and repository configuration belong to the R2DBC module.

### 10.2. Coroutine Service Using an Existing Reactive Repository

```kotlin
import java.math.BigDecimal
import java.util.NoSuchElementException

import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.reactive.asFlow
import kotlinx.coroutines.reactor.awaitSingle
import kotlinx.coroutines.reactor.awaitSingleOrNull

import org.springframework.stereotype.Service

data class ProductView(
    val id: Long,
    val name: String
)

@Service
class ProductService(
    private val products: ReactiveProductRepository
) {

    suspend fun find(id: Long): ProductView? =
        products.findById(id)
            .awaitSingleOrNull()
            ?.let { toView(it) }

    suspend fun requireView(id: Long): ProductView =
        find(id)
            ?: throw NoSuchElementException(
                "Product not found: $id"
            )

    suspend fun create(
        name: String,
        price: BigDecimal
    ): ProductView {
        require(name.isNotBlank()) {
            "Name is required"
        }

        require(price.signum() >= 0) {
            "Price must be non-negative"
        }

        val draft = Product(
            name = name,
            price = price
        )

        val saved = products.save(draft).awaitSingle()
        return toView(saved)
    }

    fun activeViews(): Flow<ProductView> =
        products.findByActiveTrue()
            .asFlow()
            .map { product -> toView(product) }

    suspend fun delete(id: Long) {
        products.deleteById(id).awaitSingleOrNull()
    }

    private fun toView(product: Product): ProductView =
        ProductView(
            id = requireNotNull(product.id) {
                "A persisted product must have an identifier"
            },
            name = product.name
        )
}
```

Important contracts:

- `find` allows null when not found.
- `requireView` converts null into an intentional business error.
- `create` requires an entity from the save operation and uses the emitted instance.
- `activeViews` keeps results as a stream; the service does not eagerly collect everything.
- `delete` uses completion and does not demand an element from `Mono<Void>`.
- There is no `block`, `runBlocking`, or manual subscription inside the service.

The example illustrates result conversion. It does not yet establish a transaction for a multi-operation use case; that requirement needs corresponding infrastructure.

### 10.3. WebFlux Boundary Layer Can Use suspend and Flow

```kotlin
import kotlinx.coroutines.flow.Flow

import org.springframework.http.ResponseEntity
import org.springframework.web.bind.annotation.GetMapping
import org.springframework.web.bind.annotation.PathVariable
import org.springframework.web.bind.annotation.RequestMapping
import org.springframework.web.bind.annotation.RestController

@RestController
@RequestMapping("/products")
class ProductController(
    private val service: ProductService
) {

    @GetMapping("/{id}")
    suspend fun find(
        @PathVariable id: Long
    ): ResponseEntity<ProductView> {
        val product = service.find(id)
            ?: return ResponseEntity.notFound()
                .build<ProductView>()

        return ResponseEntity.ok(product)
    }

    @GetMapping("/active")
    fun active(): Flow<ProductView> =
        service.activeViews()
}
```

The example assumes WebFlux and coroutine integration are configured. The framework manages the response-handling lifecycle; the controller does not need to launch a background coroutine to run the repository.

HTTP formatting and stream serialization also depend on web configuration. Returning a flow does not itself define a specific streaming protocol for every client.

## 11. Use CoroutineCrudRepository When Wanting a Direct Coroutine API

If the store module supports it, you can declare a coroutine repository instead of adapting each Reactor operation manually:

```kotlin
import kotlinx.coroutines.flow.Flow

import org.springframework.data.repository.kotlin.CoroutineCrudRepository

interface CoroutineProductRepository :
    CoroutineCrudRepository<Product, Long> {

    fun findByActiveTrue(): Flow<Product>
}
```

The service then uses it directly:

```kotlin
suspend fun findProduct(id: Long): Product? =
    coroutineProducts.findById(id)

fun activeProducts(): Flow<Product> =
    coroutineProducts.findByActiveTrue()

suspend fun deleteProduct(id: Long) {
    coroutineProducts.deleteById(id)
}
```

These snippets assume `coroutineProducts` is injected with the right type. This is an alternative to the reactive-repository-based service example, not a requirement to create two repositories for the same use case.

Do not call `awaitSingle` on a value already returned directly by a coroutine repository. Adapters are only needed where changing models.

`CoroutineCrudRepository` belongs to Commons, but generating its implementation requires the store module's reactive/coroutine infrastructure. The interface existing on the classpath does not prove every store can create that repository.

## 12. Combining Multiple Operations Without Creating Nested Publishers

With Flow, transforms can suspend, allowing awaiting another query at each step.

An error-prone approach:

```kotlin
val nested: Flow<Mono<Product>> = ids.map { id ->
    reactiveProducts.findById(id)
}
```

The result is a flow emitting `Mono` objects. It does not compose query execution to emit products.

If the policy is to skip nonexistent IDs:

```kotlin
import kotlinx.coroutines.flow.mapNotNull
import kotlinx.coroutines.reactor.awaitSingleOrNull

val foundProducts: Flow<Product> = ids.mapNotNull { id ->
    reactiveProducts.findById(id).awaitSingleOrNull()
}
```

If missing any product must be an error, use a required-value policy instead of `mapNotNull`.

Evaluate cost: this pattern can issue one query per ID. If the module has an API to fetch by a collection of IDs, that can be more efficient; switching to coroutines does not eliminate the N-query issue.

### Sequential Order and Concurrency

In the simple flow above, each step awaits its query before moving to the next. Achieving concurrency requires operators or coroutine structures that express it.

When adding concurrency, determine:

- Maximum number of in-flight tasks.
- Whether result order must be preserved.
- Connection pool capacity.
- Whether operations share a transaction or resource that does not support concurrent operations.

Do not assume `async` or merge operators can run every database operation safely in parallel.

## 13. Backpressure, Buffering, and Query Limits

Reactive Streams coordinates demand via `request(n)`. Standard Flow coordinates emission and processing through suspension. Adapters bridge those mechanisms and may use buffering.

If the collector processes slowly, upstream is not thereby permitted to push unbounded data into application memory. However, actual prefetch, buffer size, and read strategies also depend on the adapter and driver.

Different operations carry different meanings:

| Operation | Meaning |
|---|---|
| `buffer(...)` on Flow | Adjusts buffering and producer/consumer coordination |
| `take(n)` | Limits the number of elements further consumed |
| `toList()` | Gathers all results before returning a list |
| Bounded query | Reduces the result scope handled by the store per query |
| Pagination or cursor | Selects a portion of the result set per API contract |

`take(10)` after `asFlow()` does not automatically rewrite a SQL query into `LIMIT 10`. The driver or database may have already done some work before cancellation propagates.

Similarly, `Flow<Product>` does not automatically carry total row or page counts. Such metadata must be constructed according to repository and store capabilities.

Do not add large buffers just to hide a slow consumer. Doing so can turn processing pressure into memory pressure.

## 14. Errors, Cancellation, and Context During Conversion

### 14.1. Error Timing Depends on Execution Timing

With `await...`, errors from Mono are thrown at the suspension point.

With `Flux.asFlow()`, source errors are observed during collection. Merely constructing a Flow variable does not read all data and check every error.

If the application catches errors to return fallback results, distinguish infrastructure errors from not-found. Do not convert all errors into an empty flow or null.

### 14.2. Cancellation Is Bridged Through Adapters

Mono-awaiting adapters support cancelling the subscription when the awaiting coroutine is cancelled. When collection of a publisher-backed flow stops, the adapter likewise propagates termination to the source per its protocol.

This keeps work within the caller's lifecycle. It is not a guarantee that side effects already executed in the database or external systems are undone.

Avoid overly broad `try/catch` or `runCatching` blocks that turn `CancellationException` into success data. Flow operators have their own error-handling rules; preserve cancellation transparency instead of swallowing every exception.

### 14.3. Context Requires Appropriate Infrastructure

Reactor Context and coroutine context have integration mechanisms in their respective libraries. A flow using proper adapters can carry required context within the integration's capabilities.

However, do not assume every ThreadLocal value, MDC entry, or synchronous transaction automatically follows a coroutine across every dispatcher switch.

Clearly determine:

- Which context supplies identity or metadata.
- Which parts pass through context-aware adapters.
- Which transaction manager governs the operations.
- Whether any work is detached from the caller's coroutine/subscription.

Do not use `GlobalScope.launch` to run repository work and return as completed. Such lifecycle detachment can lose coordination of errors, cancellation, and transactions.

## 15. Transactions and Re-Execution

Converting `Mono` to a suspend function does not automatically open a new transaction. Converting `Flux` to `Flow` likewise does not automatically make multiple operations atomic.

With R2DBC, an appropriate transaction manager and reactive/coroutine integration are required. When using Spring transaction mechanisms, all managed work must stay within an execution scope supported by that mechanism.

Do not assume a `@Transactional` used for synchronous JPA retains identical semantics after swapping the implementation to a reactive store or moving work across dispatchers.

### Multiple Collections or Subscriptions Can Re-Execute Work

Consider a cold flow containing a save operation:

```kotlin
fun createLater(
    name: String,
    price: BigDecimal
): Flow<Product> = flow {
    val saved = reactiveProducts.save(
        Product(name = name, price = price)
    ).awaitSingle()

    emit(saved)
}
```

Each collection can execute another save. The pattern above only illustrates re-execution, not a default choice for a product creation API.

For a creation operation returning one result, a direct suspend function usually expresses the lifecycle more clearly. If a deferred source with side effects is intentionally created, document the collection and retry policy.

Likewise, `mono { create(...) }` may re-execute work on each new subscription. Adapters do not provide caching, idempotency, or exactly-once guarantees.

## 16. Testing Conversion Contracts

Small tests can verify cardinality and data without a database:

```kotlin
import kotlin.test.assertEquals
import kotlin.test.assertNull

import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.reactive.asFlow
import kotlinx.coroutines.reactor.awaitSingle
import kotlinx.coroutines.reactor.awaitSingleOrNull
import kotlinx.coroutines.test.runTest

import reactor.core.publisher.Flux
import reactor.core.publisher.Mono

fun verifyAdapters() = runTest {
    val required = Mono.just("Spring Data").awaitSingle()
    assertEquals("Spring Data", required)

    val missing = Mono.empty<String>().awaitSingleOrNull()
    assertNull(missing)

    val values = Flux.just(1, 2, 3)
        .asFlow()
        .toList()

    assertEquals(listOf(1, 2, 3), values)
}
```

This is an example of testing adapters with simple sources. `runTest` does not automatically control every Reactor scheduler or database I/O with a single test clock.

With real repositories, also test:

| Scenario | What to Observe |
|---|---|
| ID exists | `awaitSingleOrNull` returns entity |
| ID does not exist | Nullable function returns null; required function follows error policy |
| Store emits error | Exception is preserved or intentionally mapped |
| Delete completes with no value | Suspend function returns Unit without demanding an element |
| Flux has no records | Flow completes without emitting elements |
| Flux emits multiple records | Flow delivers all values per source contract |
| Re-collect a cold source | Query count reflects execution count |
| Cancel awaiting coroutine | Related subscription/work is cancelled per integration |
| Multi-step transaction | Commit/rollback follows configured infrastructure |

Mocking a repository returning Mono is insufficient to prove a non-blocking driver, mapping, or transaction integration. Those parts must be verified at the store integration level.

## 17. Quick Diagnosis and Practice Exercise

| Symptom | What to Check |
|---|---|
| Delete succeeds yet function reports missing element | Was `awaitSingle` used on `Mono<Void>`? |
| Not found turns into unexpected exception | Should the contract be `T?` instead of using `awaitSingle`? |
| No query runs when creating Flow | Has the Flow been collected yet? |
| Query or write executes twice | Are there multiple subscriptions/collections or retries? |
| Result is `Flow<Mono<T>>` | Were nested publishers created instead of awaiting/combining operations? |
| Server blocks despite using suspend | Are `block`, `runBlocking`, or blocking APIs called inside? |
| Nullable Flow incompatible with Flux | Was null representation chosen via filtering or a wrapper? |
| Memory spikes when converting Flux to coroutines | Are `toList`, large buffers, or excessive concurrency used? |
| Database error treated as not found | Is an overly broad catch returning null or an empty source? |
| Context differs after switching models | Were adapters, transaction manager, and dispatcher switches checked? |

Practice exercise with a store supporting reactive repositories:

1. Write a suspend function for optional lookup using `awaitSingleOrNull`.
2. Write a required-result function with an explicit error policy.
3. Write a delete operation returning Unit from a `Mono<Void>`.
4. Return a Flow from a Flux query and map each element to a DTO.
5. Create a boundary layer returning Mono/Flux from a coroutine service using `mono` and `asFlux`.
6. Compare returning a Flow with gathering everything into a List.
7. Test empty results, errors, and multiple collections.
8. Explain how cancellation and transactions cross the chosen boundary.

The takeaway you should be able to explain is: **suspend represents awaiting a result in a coroutine; Flow represents a sequence to be collected; adapters bridge Reactor signals with those models; cardinality, nullability, and work lifecycles must still conform to repository contracts and store capabilities**.
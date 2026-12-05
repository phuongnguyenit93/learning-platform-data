# CoroutineCrudRepository and CoroutineSortingRepository

## 1. Objectives and Scope

In the **Kotlin and Coroutines** chapter of the **Spring Data Commons** module, this lesson guides declaring repositories in the Kotlin coroutine style for CRUD and data sorting.

After this lesson, you should be able to:

- Combine CRUD and sorting interfaces properly.
- Choose between `suspend` functions, nullable values, and `Flow`.
- Call repositories from services without using `runBlocking` to await I/O.
- Collect a Flow at the right time and understand the impact of re-collection.
- Keep the store's query capabilities, transactions, and concurrency control clear.
- Verify data after saving, not-found cases, and Flow results.

The main example uses R2DBC to persist books. Repository abstractions belong to Commons; connection management, mapping, and query execution belong to the storage module.

## 2. Requirements for Coroutine Repositories to Work

Imports to recognize:

~~~kotlin
import org.springframework.data.repository.kotlin.CoroutineCrudRepository
import org.springframework.data.repository.kotlin.CoroutineSortingRepository
~~~

Coroutine repositories are built on the reactive repository infrastructure of a supporting module. Adding an interface to the classpath does not automatically turn every driver or synchronous repository into a non-blocking access path.

Required components:

- A reactive module and driver suitable for the chosen store.
- Mapping infrastructure, repository scanning, and connections.
- Kotlin along with compatible coroutine libraries.
- Bridges such as `kotlinx-coroutines-core`, `kotlinx-coroutines-reactive`, and `kotlinx-coroutines-reactor` per integration requirements.

Commons documentation also notes that coroutine repositories are recognized when extending `CoroutineCrudRepository`. The examples in this lesson keep this interface in the inheritance hierarchy.

See [Spring Data Commons: Coroutines](https://docs.spring.io/spring-data/commons/reference/kotlin/coroutines.html).

The R2DBC example needs an R2DBC driver, not merely a JDBC datasource. If a blocking JDBC call is placed inside a `suspend` function, that keyword does not change the driver's I/O mechanism.

## 3. Explicitly Combining CRUD and Sorting

A repository with both sets of capabilities:

~~~kotlin
interface BookRepository :
    CoroutineCrudRepository<Book, Long>,
    CoroutineSortingRepository<Book, Long>
~~~

`Book` is the domain type; `Long` is the ID type used in queries.

Since Spring Data 3.0, sorting repositories no longer automatically extend the corresponding CRUD repository. Therefore, extending only `CoroutineSortingRepository` does not provide `save`, `findById`, or `deleteById`.

See [Spring Data Commons: Defining Repository Interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html).

When multiple repositories share this combination, you can create a base interface:

~~~kotlin
import org.springframework.data.repository.NoRepositoryBean
import org.springframework.data.repository.kotlin.CoroutineCrudRepository
import org.springframework.data.repository.kotlin.CoroutineSortingRepository

@NoRepositoryBean
interface CoroutineCrudAndSortRepository<T : Any, ID : Any> :
    CoroutineCrudRepository<T, ID>,
    CoroutineSortingRepository<T, ID>
~~~

Then concrete repositories extend this base:

~~~kotlin
interface BookRepository :
    CoroutineCrudAndSortRepository<Book, Long>
~~~

Choose only one way to declare `BookRepository`. `@NoRepositoryBean` is for base interfaces with generic parameters, preventing the creation of a repository bean without a concrete domain type.

Do not mix synchronous `CrudRepository` into the same interface just to get CRUD methods. That combination can introduce same-named methods with incompatible execution contracts and return types.

## 4. What Do suspend, Nullable, and Flow Express?

### 4.1. suspend Awaits a Single Result Without Manual Subscription

~~~kotlin
suspend fun load(id: Long): Book?
~~~

The caller must be in a context that permits calling suspending functions. The function can suspend while awaiting the result without holding a thread blocked, provided the underlying I/O path supports it.

`suspend` does not spawn a thread by itself, does not run things in parallel automatically, and does not guarantee the function body is completely non-blocking. Any blocking work called inside must still be identified and handled by the application design.

### 4.2. Nullable Expresses the No-Data Branch

`findById` returns `T?`. With `BookRepository`, the caller receives `Book?`:

~~~kotlin
val book: Book? = books.findById(id)
~~~

Not found can be a valid `null` result. A connection failure, by contrast, is an exception; do not collapse the two situations into one.

### 4.3. Flow Expresses Multiple Results

~~~kotlin
fun activeBooks(): Flow<Book>
~~~

The function can return a `Flow` immediately, while data is fetched when the caller interacts with the `Flow`, typically via a terminal operator like `collect` or `toList`.

With this shape, there is no need to add `suspend` just to return a `Flow`. The caller still needs a coroutine when invoking a suspending terminal operator.

A semantic comparison table:

| Reactive | Coroutine Equivalent for Results |
| --- | --- |
| `Mono<T>` that may be empty | `suspend fun ...: T?` |
| `Mono<T>` requiring a value | `suspend fun ...: T` |
| `Mono<Void>` | `suspend fun ...: Unit` |
| `Flux<T>` | `fun ...: Flow<T>` |

This table is a guide to reading contracts, not an instruction to mechanically rename every method. Repository signatures and module capabilities still determine actual usage.

## 5. CRUD Methods to Know

Representative signatures of `CoroutineCrudRepository<T, ID>`:

| Method | Result and Execution |
| --- | --- |
| `suspend fun <S : T> save(entity: S): T` | One saved entity |
| `fun <S : T> saveAll(entities: Iterable<S>): Flow<S>` | Stream of saved entities |
| `fun <S : T> saveAll(entityStream: Flow<S>): Flow<S>` | Accepts a Flow source to save |
| `suspend fun findById(id: ID): T?` | Entity or null |
| `suspend fun existsById(id: ID): Boolean` | Exists or not |
| `fun findAll(): Flow<T>` | Stream of entities |
| `fun findAllById(ids: Iterable<ID>): Flow<T>` | Matching entities |
| `suspend fun count(): Long` | Count |
| `suspend fun deleteById(id: ID)` | Completes without returning data |
| `suspend fun delete(entity: T)` | Deletes entity per store contract |

See [CoroutineCrudRepository, 3.5.x branch](https://github.com/spring-projects/spring-data-commons/blob/3.5.x/src/main/kotlin/org/springframework/data/repository/kotlin/CoroutineCrudRepository.kt).

An easily missed detail is that `save` returns `T`, while `saveAll` preserves element type `S` in the Flow. Do not copy generic assumptions from another CRUD interface.

Always use the result returned from `save` for subsequent steps. The store may return an instance populated with a new ID, version, or metadata.

Other overloads should be checked against the version in use. In particular:

- `findAllById` does not promise to preserve input ID order and may omit nonexistent IDs.
- `deleteById` does not return a deleted row count; a missing ID is not automatically an error.
- Optimistic locking errors depend on whether the model and store apply a corresponding version.

## 6. R2DBC Example: Model and Repository

### 6.1. Immutable Model

~~~kotlin
package com.example.coroutinebooks

import org.springframework.data.annotation.Id
import org.springframework.data.annotation.Version
import org.springframework.data.relational.core.mapping.Table

@Table("books")
data class Book(
    @field:Id
    val id: Long? = null,
    val sku: String,
    val title: String,
    val active: Boolean = true,
    @field:Version
    val version: Long? = null
)
~~~

A nullable `id` represents a new entity not yet assigned an ID by the database. This differs from the repository's ID type: lookup calls by ID still use `Long`.

`version` enables optimistic locking in a properly configured R2DBC save path. When using `copy` to edit the title, keep the current `id` and `version`.

### 6.2. Illustrative Schema

For PostgreSQL, a matching schema might be:

~~~sql
CREATE TABLE books (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    active BOOLEAN NOT NULL,
    version BIGINT
);
~~~

This is SQL for the PostgreSQL example, not a schema usable verbatim on every database. The application still needs its own schema creation mechanism and R2DBC configuration.

The unique constraint on `sku` lives in the database to enforce uniqueness even when concurrent requests create books simultaneously.

### 6.3. Concrete Repository

~~~kotlin
package com.example.coroutinebooks

import kotlinx.coroutines.flow.Flow
import org.springframework.data.domain.Sort
import org.springframework.data.repository.kotlin.CoroutineCrudRepository
import org.springframework.data.repository.kotlin.CoroutineSortingRepository

interface BookRepository :
    CoroutineCrudRepository<Book, Long>,
    CoroutineSortingRepository<Book, Long> {

    suspend fun findBySku(sku: String): Book?

    fun findByActive(
        active: Boolean,
        sort: Sort
    ): Flow<Book>
}
~~~

`findBySku` uses a nullable return for the not-found case. The schema keeps `sku` unique, matching the expectation of at most one result.

`findByActive` is a derived query accepting `Sort` in the R2DBC example. No manual implementation is needed when the query method is supported by the module.

The application requires a `ConnectionFactory`, entity template, and repository scanning. The documentation [Spring Data Relational: Coroutines](https://docs.spring.io/spring-data/relational/reference/kotlin/coroutines.html) describes coroutine integration on reactive infrastructure.

## 7. Service Calling the Repository Sequentially

~~~kotlin
package com.example.coroutinebooks

import kotlinx.coroutines.flow.Flow
import org.springframework.data.domain.Sort
import org.springframework.stereotype.Service

class BookNotFound(id: Long) :
    RuntimeException("Book not found: $id")

@Service
class BookService(
    private val books: BookRepository
) {

    suspend fun create(
        sku: String,
        title: String
    ): Book {
        val normalizedSku = sku.trim()
        val normalizedTitle = title.trim()

        require(normalizedSku.isNotEmpty()) {
            "sku must not be blank"
        }
        require(normalizedTitle.isNotEmpty()) {
            "title must not be blank"
        }

        return books.save(
            Book(
                sku = normalizedSku,
                title = normalizedTitle
            )
        )
    }

    suspend fun requireBook(id: Long): Book =
        books.findById(id) ?: throw BookNotFound(id)

    suspend fun rename(
        id: Long,
        nextTitle: String
    ): Book {
        val normalizedTitle = nextTitle.trim()
        require(normalizedTitle.isNotEmpty()) {
            "title must not be blank"
        }

        val current = requireBook(id)

        return books.save(
            current.copy(title = normalizedTitle)
        )
    }

    fun activeBooks(): Flow<Book> =
        books.findByActive(
            true,
            Sort.by(
                Sort.Order.asc("title"),
                Sort.Order.asc("id")
            )
        )

    suspend fun removeIfPresent(id: Long) {
        books.deleteById(id)
    }
}
~~~

The `suspend` calls in `rename` are written sequentially: read first, then copy and save. No `subscribe`, `block`, or separate `launch` is needed for each operation.

The caller receives the entity after saving, including the updated version if the store applies versioning. Do not immediately return the unsaved `copy`.

`requireBook` turns a valid null branch at the repository layer into a service business error. Do not use `!!` to generate a semantically poor error.

There is no need to check `existsBySku` before every insert as a replacement for a unique constraint. Two requests could still both observe "does not exist"; the database constraint is what enforces the rule in the example.

## 8. Flow Performs Work Only When Collected from That Source

### 8.1. Returning a Flow Does Not Mean Data Has Been Fetched

Inside a suspending function:

~~~kotlin
val stream = service.activeBooks()
~~~

This line receives a `Flow`. To consume the data:

~~~kotlin
import kotlinx.coroutines.flow.collect

stream.collect { book ->
    println(book.title)
}
~~~

Or, for a suitably bounded result set:

~~~kotlin
import kotlinx.coroutines.flow.toList

val result: List<Book> = stream.toList()
~~~

`toList` holds all collected elements in memory. Do not use it unconditionally for very large datasets or unbounded sources.

Flow supports backpressure coordination via suspension. However, database cost, buffering, and in-app accumulation must still be evaluated.

See [Kotlin: Flow API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-flow/).

### 8.2. save and saveAll Have Different Execution Shapes

~~~kotlin
val saved: Book = books.save(newBook)
~~~

This is a suspending call yielding the saved result. No collection is needed for the `Book` result.

Meanwhile:

~~~kotlin
val savedStream: Flow<Book> =
    books.saveAll(newBooks)
~~~

The caller receives a `Flow`. To await all operations from this source:

~~~kotlin
savedStream.collect { savedBook ->
    println(savedBook.id)
}
~~~

Even if individual results do not need processing, a terminal operator is still required to execute and await completion according to its contract.

### 8.3. Re-Collecting Can Re-Execute Work

With a typical cold repository source, re-collecting can re-execute the query or write operation. Do not treat a `Flow` variable as an already-fetched `List`.

In particular, re-collecting a `saveAll` source containing new entities without IDs may cause another write pass or unique constraint error, depending on data and store.

The `Flow` type itself does not guarantee every source is cold. `SharedFlow`, `StateFlow`, or shared sources have different lifecycles. Understand the specific source in use.

### 8.4. map Can Call Suspend Functions

An option for processing an existing set of candidates:

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.asFlow
import kotlinx.coroutines.flow.map

val savedInSequence: Flow<Book> =
    candidates.asFlow()
        .map { book ->
            books.save(book)
        }
~~~

`candidates` is a finite collection of `Book`s. Flow's `map` lambda allows calling suspending functions, so there is no need to convert to a chain of `Mono`s just to save each element.

This is an alternative to another multi-item save path, not an extra step to run after `saveAll`. Composed sequentially this way, it does not establish a single shared transaction across the entire batch.

## 9. CoroutineSortingRepository Provides Sorting, Not Page

The primary contract is:

~~~kotlin
fun findAll(sort: Sort): Flow<T>
~~~

See [CoroutineSortingRepository, 3.5.x branch](https://github.com/spring-projects/spring-data-commons/blob/3.5.x/src/main/kotlin/org/springframework/data/repository/kotlin/CoroutineSortingRepository.kt).

Example:

~~~kotlin
val ordered: Flow<Book> = books.findAll(
    Sort.by(
        Sort.Order.asc("title"),
        Sort.Order.asc("id")
    )
)
~~~

Use the model's property names for `Sort`. The store is responsible for mapping and executing the sort.

The secondary `id` criterion distinguishes books with identical titles. It does not turn changing data into a fixed snapshot across multiple requests.

### 9.1. Distinguishing Store-Level Sorting from Post-Read Sorting

~~~kotlin
val sortedInMemory =
    books.findAll()
        .toList()
        .sortedBy { it.title }
~~~

This snippet reads and gathers all data first, then sorts in the application. It differs in execution location and cost from `books.findAll(sort)`.

### 9.2. take Is Not a Database Query Limit Contract

~~~kotlin
import kotlinx.coroutines.flow.take

val firstTwenty =
    books.findAll(sort).take(20)
~~~

`take` limits downstream collected elements and can cancel upstream once satisfied. Do not assume the database query was definitely rewritten into an optimal limit.

When bounded queries or pagination are required, use query methods or APIs supported by the module and version in use.

### 9.3. No Built-In findAll(Pageable) on the Sorting Interface

Extending only `CoroutineSortingRepository` does not automatically provide a `Page<Book>`, total page count, or a `findAll(Pageable)` overload.

To return page data and total counts, design how data, counts, and consistency rules are retrieved. Two separate reads can observe different states if data is concurrently changing.

## 10. Coroutines Do Not Automatically Create Business Transactions

Two consecutive `save` calls can be two separate operations without an appropriate transaction.

With R2DBC and a `TransactionalOperator` created from the proper reactive transaction manager, you can use the `executeAndAwait` extension:

~~~kotlin
import org.springframework.transaction.reactive.TransactionalOperator
import org.springframework.transaction.reactive.executeAndAwait

class BookBatchService(
    private val books: BookRepository,
    private val operator: TransactionalOperator
) {

    suspend fun deactivateBoth(
        firstId: Long,
        secondId: Long
    ) {
        require(firstId != secondId)

        operator.executeAndAwait {
            val first = books.findById(firstId)
                ?: throw BookNotFound(firstId)
            val second = books.findById(secondId)
                ?: throw BookNotFound(secondId)

            books.save(first.copy(active = false))
            books.save(second.copy(active = false))
            Unit
        }
    }
}
~~~

The example must be used as a component injected with the proper repository and operator. To manage the same R2DBC transaction, the manager and both operations must share the same underlying resource infrastructure.

Do not catch exceptions and return success inside the block if the policy requires rollback. Also test against a real database to prove both changes commit or roll back together.

Spring provides transaction extensions for suspending functions and Flow. See [Spring Framework: Coroutines and Transactions](https://docs.spring.io/spring-framework/reference/languages/kotlin/coroutines.html#coroutines.transactions).

Transactions do not replace optimistic locking or isolation rules. Nor do they automatically span an HTTP call or another store.

If choosing declarative `@Transactional` instead of the operator, verify proxy infrastructure, transaction manager, coroutine support, and Kotlin's open-class/method configuration rules. Do not assume an annotation on any object automatically takes effect.

## 11. Keeping Coroutine Lifecycles and Errors Clear

### 11.1. Do Not Use runBlocking to Bridge Suspend Services

A coroutine service should call suspending repositories directly. `runBlocking` holds a thread waiting for completion and is not a bridge to insert between `suspend` functions.

Similarly, `Dispatchers.IO` is not a default requirement for a repository already using a reactive driver. Changing dispatchers also does not change the nature of a blocking driver.

### 11.2. Do Not Unintentionally Detach Write Work from the Caller

If a service uses a global scope to `launch` a save and immediately returns, the caller may fail to await the save result or receive errors properly.

Keep work within the request lifecycle or an appropriately application-managed scope. If parallelization is needed, determine resources, concurrency limits, and how the caller awaits the tasks.

Writing two sequential `suspend` calls does not make them run concurrently. Conversely, spawning extra coroutines does not automatically make multiple database commands on the same connection valid.

### 11.3. Do Not Turn Every Exception into Null

An error-hiding pattern to watch out for:

~~~kotlin
suspend fun findQuietly(id: Long): Book? =
    runCatching {
        books.findById(id)
    }.getOrNull()
~~~

Connection errors or cancellation can appear as "book not found." Convert errors only by explicit type and contract.

When writing a broad catch inside a coroutine, preserve cancellation semantics rather than swallowing `CancellationException` and treating the task as succeeded.

### 11.4. Flow Collection Must Happen in the Necessary Scope

A transaction or security context can depend on the execution context. Do not spin up a detached scope to collect a Flow and assume it preserves the entire caller context.

In particular, a function that constructs a Flow and returns does not mean the Flow's work was already executed during that function call.

## 12. Testing Repositories with runTest and Readback

Testing examples use `kotlinx-coroutines-test` with appropriate Kotlin and JUnit assertion libraries. `runTest` provides a coroutine test environment; it does not turn real database I/O into virtual time.

See [Kotlin: runTest API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/run-test.html).

The following snippet belongs in a test class configured to inject a real `BookRepository` against a test database:

~~~kotlin
import java.util.UUID
import kotlinx.coroutines.test.runTest
import kotlin.test.assertEquals
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import org.junit.jupiter.api.Test

@Test
fun savesReadsAndDeletesBook() = runTest {
    val saved = books.save(
        Book(
            sku = "test-" + UUID.randomUUID(),
            title = "Coroutine repositories"
        )
    )
    val id = assertNotNull(saved.id)

    try {
        val reloaded = assertNotNull(
            books.findById(id)
        )

        assertEquals(saved.sku, reloaded.sku)
        assertEquals(
            "Coroutine repositories",
            reloaded.title
        )
    } finally {
        books.deleteById(id)
    }

    assertNull(books.findById(id))
}
~~~

The test verifies the saved result has an ID, re-reading yields accurate data, and the deleted ID takes the null branch. It does not rely on the input object to conclude the save succeeded.

A test verifying a Flow must actually collect the source:

~~~kotlin
import kotlinx.coroutines.flow.toList

val actual = books.findByActive(
    true,
    Sort.by(
        Sort.Order.asc("title"),
        Sort.Order.asc("id")
    )
).toList()
~~~

To assert exact lists, use isolated fixtures and test data scopes; do not rely on all books in a shared database.

Scenarios to test per application requirements:

| Scenario | What to Verify |
| --- | --- |
| Nonexistent ID | `findById` returns null |
| Saving a new entity | Use returned instance to obtain ID/version |
| Existing SKU | Unique constraint produces appropriate error |
| Creating Flow without collecting | Do not treat as a completed operation |
| Collecting a write Flow multiple times | Understand and control re-execution impact |
| Duplicate titles | Sort includes secondary tiebreaker criterion |
| Stale version | Optimistic locking is enforced by the store |
| Later write in transaction fails | Earlier write does not retain changes from failed transaction |
| Coroutine cancelled | Caller and resources respond per contract |

Mocking a repository is helpful for service null/error logic, but does not prove the factory recognized the coroutine repository or that queries execute properly against the store.

## 13. Common Errors and Practice Exercise

| Symptom | What to Check |
| --- | --- |
| Repository bean cannot be created | Supporting module, coroutine dependencies, scanner, and inheritance hierarchy |
| Missing `save` method | Only extended sorting interface |
| Calling `save` from regular function fails to compile | Not inside a `suspend` function or suitable coroutine |
| `saveAll` does not persist expected data | Whether the Flow source was collected and awaited to completion |
| Confusing null errors | Caller used `!!` instead of handling not-found branch |
| High memory usage | Gathering all items via `toList` or sorting after reading everything |
| Service returns before write finishes | Task detached via scope or unawaited launch |
| Database error treated as missing data | Overly broad catch or `getOrNull` hiding errors |
| No `Page` or total pages | Confusing sorting repository with full pagination API |
| Two writes but only one rolls back | Missing shared transaction or mismatched resource |

Practice building a complete book repository:

1. Create a model with an ID and a unique business key.
2. Declare a repository with both CRUD and sorting.
3. Write `suspend` functions to create, require-by-ID, and rename.
4. Return a `Flow` for a sorted multi-row query.
5. Verify the difference between constructing a `Flow` and collecting it.
6. Re-read data after saving using the returned ID.
7. Test a transaction for a unit of work containing multiple writes.
8. Explain the capabilities and limitations of the chosen store.

The practice exercise is successful when you can distinguish **suspending functions returning results**, **Flows awaiting collection**, **nullable branches**, **store-level sorting**, and **transaction boundaries**, while using readback to prove data was actually persisted.
# Extension Functions and Typed Generic Mapping

## 1. Problem: Concise APIs with Clear Type Contracts

A Kotlin application reads products through Spring Data and returns `ProductView`. The development team wants to reduce repetition around handling `Optional`, passing `Class<T>`, and writing entity-to-DTO conversion loops. At the same time, results must keep concrete types like `Page<ProductView>` or `Flow<ProductView>` instead of collapsing to `Any` and casting at the end.

This lesson belongs to the **Kotlin and Coroutines** chapter of the **SPRING_DATA_COMMONS** module. The focus is on using extension functions to express typed repository and data utilities, combined with abstractions such as CRUD, projections, and pagination. Store-specific APIs are noted explicitly in each example.

Three tasks must be distinguished from the start:

| Task | Example | Primary Mechanism |
| --- | --- | --- |
| Add a convenient call style | `repository.findByIdOrNull(id)` | Kotlin extension |
| Convert data between two types | `Product` to `ProductView` | Mapping function that actually constructs the result |
| Supply type info to an API needing it at runtime | `find<Product>(query)` | Extension using reified type or type token |

Concise generic syntax does not automatically perform all three. Read the implementation or API contract to know whether data is queried, mapped, or only type-checked.

## 2. Extension Functions Add Call Syntax Without Modifying the Original Class

Kotlin lets you declare functions with a receiver so they can be called using member-like syntax. Extensions do not actually add members to the class or interface; extension resolution is based on the static receiver type at compile time. If a matching member with the same name and signature exists, the member wins. [Kotlin: Extensions](https://kotlinlang.org/docs/extensions.html).

Example of an application-written extension:

```kotlin
fun Product.toView(): ProductView = ProductView(
    name = name,
    priceInCents = priceInCents
)
```

`Product` before the dot is the receiver type. Inside the function, public properties of the product can be read just like writing `this.name`.

Given a variable of type `Product`, the call:

```kotlin
val view: ProductView = product.toView()
```

is checked by the compiler against the signature `Product -> ProductView`. This is a concrete data transformation function, not a cast.

In a Spring Data application, also distinguish extensions from query methods. Naming an extension `findSomething` does not make the repository proxy generate a query for it. An extension only executes the code written in it and can delegate to a supported repository method.

When you need functionality belonging to a repository fragment, custom implementation, or a service with its own dependencies, design it as the appropriate abstraction. Do not use extensions as a place to hide a set of global services or hard-to-track shared state.

## 3. Built-In Commons Extension: findByIdOrNull

Spring Data provides Kotlin utilities via extensions, which must be imported to use. Some extensions use `reified` to work with types on the JVM more conveniently. [Spring Data Commons: Kotlin Extensions](https://docs.spring.io/spring-data/commons/reference/kotlin/extensions.html).

With a synchronous repository, you can import `findByIdOrNull`:

```kotlin
import org.springframework.data.repository.CrudRepository
import org.springframework.data.repository.findByIdOrNull

interface ProductRepository : CrudRepository<Product, String>

fun findOptionalProduct(
    repository: ProductRepository,
    productId: String
): Product? = repository.findByIdOrNull(productId)
```

This extension converts the `Optional<T>` result of `CrudRepository.findById` into `T?`; if not found, it returns null. It still invokes the underlying repository operation without changing the data access mechanism. [CrudRepositoryExtensions source](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/kotlin/org/springframework/data/repository/CrudRepositoryExtensions.kt).

In this example, `ProductRepository` is the synchronous variant. `findByIdOrNull` does not turn calling a blocking repository into a non-blocking coroutine call merely because it is more idiomatic in Kotlin.

Do not use `!!` to strip the question mark before deciding on a not-found policy. Kotlin distinguishes nullable and non-nullable types; callers must handle absent values with an appropriate contract. [Kotlin: Null Safety](https://kotlinlang.org/docs/null-safety.html).

## 4. Shared Model for the Examples

The code snippets use Kotlin/JVM and compatible versions of Spring Data, Kotlin, and coroutines. Illustrative declarations can be placed in package `example.kotlinmapping`; imports appear at the top of the file containing the respective snippet. This lesson does not include build or database connection setup.

The entity below uses MongoDB mapping to provide a concrete store example:

```kotlin
import org.springframework.data.annotation.Id
import org.springframework.data.mongodb.core.mapping.Document

@Document("products")
data class Product(
    @Id val id: String? = null,
    val name: String,
    val category: String,
    val priceInCents: Long
)

data class ProductView(
    val name: String,
    val priceInCents: Long
)

fun Product.toView(): ProductView = ProductView(
    name = name,
    priceInCents = priceInCents
)
```

`ProductView` picks only the values needed for display. It is not a subclass of `Product`, so a new object must be instantiated during conversion.

The `toView` snippets in this lesson show the same declaration; define it only once in a hands-on program. Likewise, the synchronous, projection, and coroutine repository versions in later sections are learning variants, not a requirement to enable every variant simultaneously in the same configuration.

A typed mapping can express choices such as renaming properties, computing values, or omitting fields not meant to be returned. Those choices belong to the application's data design; generics do not infer business rules solely from two class names.

## 5. Generic Extensions for Results and Not-Found Policies

### 5.1. Preserving Entity Type and ID Type

A policy requiring an entity to exist can be wrapped in a generic extension:

```kotlin
import org.springframework.data.repository.CrudRepository
import org.springframework.data.repository.findByIdOrNull

fun <T : Any, ID : Any> CrudRepository<T, ID>.requireById(id: ID): T =
    findByIdOrNull(id)
        ?: throw NoSuchElementException("Entity not found with id=$id")
```

With `ProductRepository : CrudRepository<Product, String>`, the compiler knows:

```kotlin
val product: Product = repository.requireById("product-42")
val view: ProductView = product.toView()
```

Types `T` and `ID` are inferred from the receiver. No `Class<Product>` parameter is needed because this code does not require runtime type info about `T`; it only uses the existing repository contract.

The bounds `T : Any` and `ID : Any` keep the type arguments non-nullable at this boundary. That does not mean every property inside the entity is non-null: `Product.id` in the example is still `String?`.

This extension chooses to throw `NoSuchElementException` when data is missing. That is an illustrative application policy; in a real API, a dedicated domain error or optional result may be used. Do not use the same helper to disguise connection or mapping errors as not-found errors.

### 5.2. Conversion Functions Preserving Both Source and Target Types

When you only need to map a collection, the built-in `map` function is usually enough:

```kotlin
val products: List<Product> = listOf(
    Product("p-1", "Mouse", "tools", 180000),
    Product("p-2", "Keyboard", "tools", 250000)
)

val views: List<ProductView> = products.map(Product::toView)
```

If the project wants a dedicated name expressing intent, a generic helper can be built:

```kotlin
fun <S : Any, R : Any> Iterable<S>.mapViews(
    transform: (S) -> R
): List<R> = map { source -> transform(source) }
```

Call site:

```kotlin
val views: List<ProductView> = products.mapViews(Product::toView)
```

`S` is the input element type and `R` is the type returned by the lambda. The function does not need `reified` because it does not use `S::class`, `R::class`, or runtime checks on type parameters.

Create wrappers only when they unify contracts or usage patterns in the project. A new name that merely renames `map` without adding meaning can make code harder to recognize than the standard API.

## 6. Mapping a Page Without Dropping Pagination Metadata

`Page<T>` has a `map` method returning a `Page<U>` with converted content. This is the dedicated contract for mapping elements within a page. [Page.map API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Page.html).

A typed helper:

```kotlin
import org.springframework.data.domain.Page

fun <S : Any, R : Any> Page<S>.mapViews(
    transform: (S) -> R
): Page<R> = map { source -> transform(source) }
```

Example using a page already loaded from the query layer:

```kotlin
val productPage: Page<Product> = loadedPage
val viewPage: Page<ProductView> = productPage.mapViews(Product::toView)
```

Choosing `Page<S>` as the receiver lets this overload preserve the `Page<R>` result shape. When the receiver is a regular collection, the helper in section 5 returns `List<R>`. The receiver type determines which contract is invoked.

Do not replace page mapping by extracting only `content` if callers still need metadata:

```kotlin
// Result is just a list, without the Page contract.
val contentOnly: List<ProductView> = productPage.content.map(Product::toView)
```

Nor should you take one page's element count and treat it as the total count across the entire result set. For instance, a page with two products does not mean the query matched only two products.

The helper pattern above neither filters out elements nor alters the query. If you must both filter and return accurate totals, redesign filtering at the query layer or define different metadata with accurate semantics; do not keep the old total count while silently changing result criteria.

More importantly, mapping `Product -> ProductView` after obtaining a page does not automatically become a database projection. The fetched entity may contain more data than the DTO. To optimize the queried data, evaluate the store's projection capabilities.

## 7. Using Reified When an API Needs the Type at Runtime

With a regular type parameter, you cannot arbitrarily use `T::class` inside the function body. Kotlin allows `reified` type parameters on inline functions so the concrete type at the call site can be used for operations like obtaining a class or checking types. [Kotlin: Reified Type Parameters](https://kotlinlang.org/docs/inline-functions.html#reified-type-parameters).

An illustrative type-token helper:

```kotlin
inline fun <reified T : Any> javaType(): Class<T> = T::class.java

val productType: Class<Product> = javaType<Product>()
```

Here there is a genuine need for the runtime class, so `reified` serves a specific contract. It is not a prerequisite for every generic function to be type-safe.

### 7.1. Built-In MongoDB Extension Example

Spring Data MongoDB provides a `find<T>` extension that uses `T::class.java` to call the class-accepting API. [MongoOperationsExtensions source](https://github.com/spring-projects/spring-data-mongodb/blob/main/spring-data-mongodb/src/main/kotlin/org/springframework/data/mongodb/core/MongoOperationsExtensions.kt).

```kotlin
import org.springframework.data.mongodb.core.MongoOperations
import org.springframework.data.mongodb.core.find
import org.springframework.data.mongodb.core.query.Criteria
import org.springframework.data.mongodb.core.query.Query

fun findToolProducts(operations: MongoOperations): List<Product> {
    val query = Query.query(Criteria.where("category").`is`("tools"))
    return operations.find<Product>(query)
}
```

The `Product` type at the call site selects the mapping target type. Reading documents and instantiating entities are still handled by `MongoOperations` and the mapping infrastructure; the extension does not replace entity converters or constructors.

This is the synchronous MongoDB API. Shorter call syntax does not make it reactive or coroutine-based. With other APIs, use the proper receiver and that API's extensions.

If you remove the extension import, a call that looked like a member call may no longer resolve as intended. When the IDE reports an unresolved function or overload mismatch, check imports and receiver types before adding casts.

### 7.2. Property References Are Another Kind of Utility

MongoDB also provides query extensions using Kotlin property references, letting you express properties through the model rather than typing string names alone. This capability belongs to the MongoDB module; not every store offers the same DSL. [Spring Data MongoDB: Kotlin Extensions](https://docs.spring.io/spring-data/mongodb/reference/kotlin/extensions.html).

Distinguish language-level type support from whether the store supports the operators, storage types, or optimized queries. The compiler knowing a property exists does not prove the database has an index or appropriate converter for every condition.

## 8. Dynamic Projections Differ from Post-Query DTO Mapping

Dynamic projections let you choose the result type when invoking a query method, typically via a `Class<R>` parameter. DTO instantiation and query optimization capabilities must be verified against the specific module. [Spring Data Commons: Dynamic Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projections.dynamic).

A repository variant for the projection example:

```kotlin
import org.springframework.data.repository.CrudRepository

interface ProjectingProductRepository : CrudRepository<Product, String> {

    fun <R : Any> findByCategory(category: String, type: Class<R>): List<R>
}
```

You can write a short extension to pass the type parameter as a class:

```kotlin
inline fun <reified R : Any> ProjectingProductRepository.findViewsByCategory(
    category: String
): List<R> = findByCategory(category, R::class.java)
```

Call site:

```kotlin
val views: List<ProductView> =
    repository.findViewsByCategory<ProductView>("tools")
```

This extension does not generate a query for the name `findViewsByCategory`. The actual declared query method is `findByCategory(category, type)`; the extension only supplies the type argument and forwards the call.

Place the two paths side by side:

```text
Path A:
query returns Product -> Product.toView() function -> ProductView

Path B:
query requested to return projection type -> store mapping -> ProductView
```

In this pattern, both paths can return a DTO with `name` and `priceInCents` fields, yet they do not automatically share the same data-reading plan. When using DTO projections, property names and constructors must match the module's capabilities.

`<R : Any>` does not prove every Kotlin class can act as a projection. A syntactically valid call with a target type can still fail at runtime if the store cannot construct that type.

## 9. Limitations of Generics and Type Erasure

On the JVM, generic type checks happen primarily at compile time; type argument information of a generic instance is erased under type erasure rules. `reified` does not turn every nested generic check into full element-level verification. [Kotlin: Type Erasure](https://kotlinlang.org/docs/generics.html#type-erasure).

Example to avoid:

```kotlin
@Suppress("UNCHECKED_CAST")
fun <R> Any.pretendToBe(): R = this as R
```

This is not a mapping function. It does not instantiate `ProductView`, validate data rules, or guarantee an inner collection contains elements of the right type.

For payloads such as `List<ProductView>`, obtaining only the raw `List` class does not fully describe the element type for a mapping API. If an API needs nested generic type info, use the type descriptor kind supported by that API—such as an appropriate `Type` or `KType`—instead of trying to force a single `Class` to hold everything.

Not every API accepts such descriptors. Before writing a reified wrapper, check whether the receiver actually expects `Class<T>`, a type descriptor, a converter, or a transformation function `(S) -> R`.

Some limits remain even when code is generic:

| What the Compiler Can Check in the Example | What Still Requires Dedicated Design or Verification |
| --- | --- |
| Lambda takes `Product` and returns `ProductView` | Whether computed values match business rules |
| Repository uses `String` IDs | Whether the ID belongs to the right tenant or data scope |
| DTO has non-nullable properties | Whether legacy data and mapping supply all values |
| Call site passes `ProductView` as target type | Whether the store supports that constructor and projection |
| Result declared as `Flow<ProductView>` | Whether the flow is collected and errors are handled properly |

## 10. Typed Mapping with Coroutines and Flow

### 10.1. Coroutine Repositories Have Their Own Contract

Spring Data coroutine repositories rely on reactive infrastructure to expose a coroutine API. The documentation distinguishes `suspend` methods for single results from `Flow` for multiple results, and requires repositories to extend `CoroutineCrudRepository` to be recognized under this mechanism. [Spring Data Commons: Coroutines](https://docs.spring.io/spring-data/commons/reference/kotlin/coroutines.html).

A separate repository variant:

```kotlin
import org.springframework.data.repository.kotlin.CoroutineCrudRepository

interface CoroutineProductRepository : CoroutineCrudRepository<Product, String>
```

Running this variant requires a coroutine-supporting module, a reactive driver, and compatible Kotlin coroutine libraries. Do not attach it to a synchronous repository and assume internal operations automatically become non-blocking.

### 10.2. Extension Requiring a Single Result

```kotlin
import org.springframework.data.repository.kotlin.CoroutineCrudRepository

suspend fun <T : Any, ID : Any> CoroutineCrudRepository<T, ID>.requireById(
    id: ID
): T = findById(id)
    ?: throw NoSuchElementException("Entity not found with id=$id")
```

This function is `suspend` because it invokes the corresponding repository API. It preserves the entity and ID types from the receiver, requiring no `reified` parameter to return `T`.

### 10.3. Flow Mapping Preserves Types Without Eager Collection

The `Flow.map` operator accepts a suspending transform function and produces a flow of mapped results. [kotlinx.coroutines: Flow.map](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/map.html).

An illustrative helper:

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

fun <S : Any, R : Any> Flow<S>.mapViews(
    transform: suspend (S) -> R
): Flow<R> = map { source -> transform(source) }
```

Service using the declarations above:

```kotlin
import kotlinx.coroutines.flow.Flow

class CoroutineProductReadService(
    private val repository: CoroutineProductRepository
) {

    suspend fun getView(productId: String): ProductView =
        repository.requireById(productId).toView()

    fun listViews(): Flow<ProductView> =
        repository.findAll().mapViews { product -> product.toView() }
}
```

`listViews` builds a stream description rather than gathering all products into a `List` inside the service. Callers collect the flow in an appropriate coroutine.

A `suspend` lambda can call other suspending operations, but not every mapping should perform I/O. For DTOs merely extracting fields, keep the transformation simple; if each product triggers an extra query, evaluate query count and lifecycle rather than hiding that cost behind the name `mapViews`.

Do not add `runBlocking`, `GlobalScope.launch`, or eager flow collection into a helper solely to expose a desired return type externally. When orchestration, cancellation, or transactions are needed, keep them in an application flow with clear ownership.

## 11. Designing Readable and Testable Extensions

A useful extension should have a sufficiently specific receiver, accurate return type, and behavior predictable from its name.

| Design | How to Read the Contract |
| --- | --- |
| `Product.toView(): ProductView` | Converts an entity according to specific rules |
| `CrudRepository<T, ID>.requireById(ID): T` | Synchronous lookup with a required-data policy |
| `Page<S>.mapViews((S) -> R): Page<R>` | Transforms the content type of a page |
| `Flow<S>.mapViews(suspend (S) -> R): Flow<R>` | Creates a flow mapping elements |
| Reified wrapper for query taking `Class<R>` | Supplies runtime type to the underlying API |

Avoid an `Any` receiver if the functionality only makes sense for `Product`. Avoid returning `Any` when the compiler can preserve `ProductView`. Also avoid naming an extension identically to a member expecting to override that member's behavior.

When an import makes a call ambiguous, use an import alias at the call site to distinguish extensions from different packages. However, clear names at declaration sites are usually easier to maintain than letting multiple similar helpers compete for the same name.

Place policies at the right layer: DTO conversion helpers do not issue extra queries, lookup helpers do not launch background tasks, and reified wrappers do not assume a new transaction.

## 12. Testing Examples with Typed Data

The snippets below are practice examples using Kotlin and JUnit Jupiter, not test reports from a project run. No database is needed to test pure conversions or metadata of a prebuilt `PageImpl`.

### 12.1. Checking DTO Content and Page Metadata

```kotlin
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test
import org.springframework.data.domain.Page
import org.springframework.data.domain.PageImpl
import org.springframework.data.domain.PageRequest

class ProductViewMappingTest {

    @Test
    fun `maps content while preserving page metadata`() {
        val source: Page<Product> = PageImpl(
            listOf(
                Product("p-3", "Mouse", "tools", 180000),
                Product("p-4", "Keyboard", "tools", 250000)
            ),
            PageRequest.of(1, 2),
            7L
        )

        val mapped: Page<ProductView> = source.mapViews(Product::toView)

        assertEquals(
            listOf(
                ProductView("Mouse", 180000),
                ProductView("Keyboard", 250000)
            ),
            mapped.content
        )
        assertEquals(1, mapped.number)
        assertEquals(2, mapped.size)
        assertEquals(7L, mapped.totalElements)
        assertEquals(4, mapped.totalPages)
    }
}
```

### 12.2. Checking That Flow Converts Only When Collected

Example using `runTest` from a compatible coroutine test library:

```kotlin
import kotlinx.coroutines.flow.asFlow
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test

class ProductFlowMappingTest {

    @Test
    fun `maps flow values when collected`() = runTest {
        var mappedCount = 0
        val source = listOf(
            Product("p-1", "Mouse", "tools", 180000)
        ).asFlow()

        val views = source.mapViews { product ->
            mappedCount += 1
            product.toView()
        }

        assertEquals(0, mappedCount)
        assertEquals(listOf(ProductView("Mouse", 180000)), views.toList())
        assertEquals(1, mappedCount)
    }
}
```

The source in the test is an in-memory flow. It verifies the example's mapping behavior, not that coroutine repository or driver configuration is correct.

For store integration, separately verify not-found cases, mapping from persisted data, DTO projections, proper extension imports, and target-type handling in the module in use.

## 13. Practice Exercise

Create `ProductView` and a pure `Product.toView()` extension. Then apply the same conversion to `List<Product>`, `Page<Product>`, and `Flow<Product>` while preserving each container type.

Explain the following questions:

1. Why does a helper taking `(S) -> R` not need `reified` if it does not use runtime type information?
2. Why does `findByIdOrNull` not automatically turn a synchronous repository into a coroutine one?
3. Why does mapping content and returning a `List` differ from returning `Page<ProductView>`?
4. Why does a projection wrapper accepting `ProductView` not guarantee every runtime mapping is valid?
5. Why can casting an `Any` to `List<ProductView>` not replace a mapping function?

When reading an extension in Spring Data Kotlin code, identify the receiver, the return type, where data is transformed, and which underlying API actually performs I/O. Those four points keep concise syntax aligned with clear type contracts and module boundaries.
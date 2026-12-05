# Scope of Using Kotlin Alongside the Java Model in Spring Data

## Objectives and Scope

Spring Data is built on the JVM and abstractions such as repositories, mapping metadata, query methods, projections, and auditing. Kotlin can use those abstractions alongside Java within a single application.

A project can keep its entities and repositories in Java, write services or DTOs in Kotlin, and then migrate other parts as needed. Using Kotlin can also pave the way for coroutines, but language choice and data access model choice are two separate decisions.

This lesson helps you determine:

- Which parts can be written in Kotlin in a Spring Data project currently using Java.
- How to read nullability contracts across the Java–Kotlin boundary.
- Mapping conditions for Kotlin classes and the limitations of each store.
- When to use synchronous repositories, reactive repositories, or coroutine repositories.
- How to introduce Kotlin into a project incrementally while keeping data contracts clear.

The JPA and R2DBC examples are two separate implementation choices. You do not need to enable both to use Kotlin. The examples also assume that the dependency, compiler, and database configurations for each choice are properly set up.

## 1. Separating Three Decisions Before Choosing an Implementation

When designing a data access layer, consider three axes:

| Decision Axis | Examples | What It Governs |
|---|---|---|
| Source language | Java, Kotlin | Syntax, nullability, type characteristics, and declarations |
| Store module and mapping | JPA, MongoDB, JDBC, R2DBC | How objects are persisted, queried, and lifecycle-managed |
| Execution model | Synchronous, reactive, coroutine on appropriate infrastructure | How results are awaited, errors are propagated, and execution flow is managed |

A Kotlin service calling a `JpaRepository` still uses the synchronous JPA access path. A coroutine repository based on R2DBC uses a different driver and transaction infrastructure.

You can introduce Kotlin at the service layer without changing the store. You can also keep Java entities and write Kotlin repository interfaces. These decisions do not force the entire application to switch to coroutines.

Clearly identify the goal of the change:

- Want code to express nullability and DTOs more clearly.
- Want to reduce boilerplate when building value models.
- Want to use more idiomatic Kotlin APIs.
- Want to design a non-blocking access path with coroutines.

Each goal has a different configuration and verification scope.

## 2. Which Layers Can Kotlin Participate In?

| Component | How Kotlin Is Used Alongside Java | What Must Remain Clear |
|---|---|---|
| DTOs and value models | Declare Kotlin classes or data classes | Null contracts, serialization, and validation |
| Application services | Call Java repositories and entities | Blocking behavior, transactions, and Java APIs called |
| Repository interfaces | Extend Spring Data interfaces | Return types, query derivation, and store capabilities |
| Domain models | Kotlin classes mapped by the store | Constructors, properties, annotations, and immutability |
| Projections | Kotlin interfaces or DTOs when supported by the store | Selected properties, constructors, and mapping behavior |
| Custom repositories | Write implementations in Kotlin | Discovery conventions and interface contracts |
| Coroutine repositories | Use `suspend`, `Flow` with a suitable module | Reactive infrastructure and coroutine integration |

Kotlin does not replace derived query rules. A method named `findByEmail` is still parsed according to the model's properties and the store's capabilities.

Similarly, a Kotlin DTO type does not automatically become a projection optimized by every module. Column selection, document fields, or DTO instantiation still depend on the store implementation.

`Sort`, `Pageable`, `Example`, and common metadata can be used from Kotlin when the corresponding API supports them. Their applicability still depends on the repository type and module in use.

## 3. Keeping Java Entities and Repositories, Writing Kotlin Services

This is a small-scope way to start: keep the Java persistence model intact and let Kotlin consume the existing APIs.

### 3.1. Java Entity with JPA Mapping

```java
import java.util.Objects;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String displayName;

    protected Customer() {
    }

    public Customer(String displayName) {
        this.displayName = Objects.requireNonNull(
                displayName,
                "displayName"
        );
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void rename(String displayName) {
        this.displayName = Objects.requireNonNull(
                displayName,
                "displayName"
        );
    }
}
```

Java repository:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
```

The two public types are understood as separate source units. JPA configuration and schema remain necessary parts of the application.

### 3.2. Kotlin DTO and Service

```kotlin
data class CustomerView(
    val id: Long,
    val displayName: String
)
```

Kotlin can access Java getters using property syntax, such as `customer.id` and `customer.displayName`.

```kotlin
import java.util.NoSuchElementException

import org.springframework.data.repository.findByIdOrNull
import org.springframework.stereotype.Service
import org.springframework.transaction.annotation.Transactional

@Service
class CustomerService(
    private val customers: CustomerRepository
) {

    @Transactional(readOnly = true)
    fun find(id: Long): CustomerView? {
        val customer = customers.findByIdOrNull(id)
            ?: return null

        return toView(customer)
    }

    @Transactional
    fun rename(id: Long, newName: String): CustomerView {
        require(newName.isNotBlank()) {
            "Display name is required"
        }

        val customer = customers.findByIdOrNull(id)
            ?: throw NoSuchElementException(
                "Customer not found: $id"
            )

        customer.rename(newName)

        val saved = customers.save(customer)
        return toView(saved)
    }

    private fun toView(customer: Customer): CustomerView =
        CustomerView(
            id = requireNotNull(customer.id) {
                "A persisted customer must have an identifier"
            },
            displayName = customer.displayName
        )
}
```

Notable points:

- `findByIdOrNull` is a Spring Data extension that converts the `Optional` result of a synchronous repository into a nullable value in Kotlin.
- `CustomerView?` explicitly represents the possibility of not being found.
- `rename` chooses an error-reporting policy when the customer does not exist.
- The service still calls JPA synchronously; the executing thread can still block waiting on the database.
- Checking for a blank name is an application rule. Kotlin's `String` only excludes null at the type-contract level, not blank strings.
- The service uses the return value from `save`; this is good practice when a save operation may return a different instance.

The example assumes the Kotlin configuration for Spring allows creating the necessary proxy for the service. That configuration is discussed in a later section.

## 4. Understanding Kotlin Extensions Before Changing Repositories

Extensions allow writing more idiomatic Kotlin calls while still using the existing repository contract.

For example:

```kotlin
import org.springframework.data.repository.findByIdOrNull

val customer: Customer? = customers.findByIdOrNull(id)
```

Conceptually, the extension converts:

```text
Optional<Customer>
    -> Customer or null
```

It does not automatically:

- Convert a blocking query into a non-blocking one.
- Add a new query to the repository.
- Add transactions beyond the existing configuration.
- Change the not-found semantics of the store.
- Create a Kotlin entity in place of a Java entity.

Extensions require the right import and the dependency containing that extension. Do not create a new method with the same meaning just because the IDE does not automatically suggest the import.

Kotlin also has module-specific extensions, sometimes leveraging reified generics to avoid passing `Class`. Distinguish between Commons extensions and store-specific extensions; syntactic convenience does not extend capabilities that the implementation does not yet support.

## 5. Writing a Kotlin Repository Interface on a Java Domain

You can declare a repository in Kotlin while the domain type remains Java.

An alternative example:

```kotlin
import org.springframework.data.repository.CrudRepository

interface KotlinCustomerRepository :
    CrudRepository<Customer, Long> {

    fun findByDisplayName(displayName: String): Customer?

    fun findAllByDisplayNameStartingWith(
        prefix: String
    ): List<Customer>
}
```

A single-result query requires appropriate data and constraints. If multiple customers share the same name, `findByDisplayName` does not have a contract to "arbitrarily pick one"; choose a multi-result return type or a unique business key when that is the actual requirement.

Key points to understand:

- The `:` symbol in Kotlin denotes interface inheritance.
- Signatures inherited from Java retain their corresponding Java contracts.
- `findById` from `CrudRepository` still returns `Optional<Customer>`.
- You cannot simply override `findById` to return `Customer?` and treat it as the same signature with a compatible return type.
- You can use `findByIdOrNull` at the call site to write more natural nullable code.

The Kotlin repository here is an illustrative variant. When introducing it into an application, organize interfaces, component scanning, and injection clearly; there is no need to create an extra repository for the same domain just to switch languages.

With custom fragments or repository base interfaces, Kotlin must still follow Spring Data conventions and metadata. A Kotlin class name alone does not make it an implementation used by the repository factory.

## 6. Nullability at the Java–Kotlin Boundary

Kotlin makes a distinction at the type level:

```kotlin
val requiredName: String
val optionalName: String?
```

For Java code, how much information the Kotlin compiler sees depends on nullability annotations and available metadata. A Java API lacking this information may be seen as a platform type.

Platform types allow flexible interop with Java, but can also defer null errors to runtime. Do not assume every Java getter called with property syntax is a verified non-null contract.

### 6.1. Intentional Repository Contracts

| Declaration / Type Seen from Kotlin | Intended Design Meaning |
|---|---|
| `Customer?` | Not found can be represented by null |
| `Customer` | Caller expects a value; missing results must be handled per contract |
| `Optional<Customer>` | Absence is wrapped in a Java wrapper |
| `List<Customer>` | No results are typically represented by an empty list |
| `Flow<Customer>` | No results may be a flow completing without emitting elements |
| `Boolean` | `false` is a valid value, not equivalent to missing a value |

With supported Kotlin repository nullability checking infrastructure, a query returning no result that declares a non-null return type may raise an error instead of returning null, such as via `EmptyResultDataAccessException`.

Do not declare non-null just to avoid writing a not-found branch. Choose the right business contract.

### 6.2. Nullability Does Not Replace Schema or Validation

The following constraints live at different layers:

```text
Kotlin String
    -> type contract in Kotlin code

Business validation
    -> string must have content or match a format

Mapping and schema
    -> how it is stored, whether the column allows NULL

Existing data
    -> actual values currently in the store
```

A non-null Kotlin property does not automatically fix old rows containing invalid data. If the store returns null for a non-null constructor parameter, materialization can fail.

Also align compiler configuration for reading nullability annotations from Java according to the Spring and Kotlin versions in use. Do not mechanically copy a compiler option from another project without checking whether it matches your dependencies' metadata.

## 7. Kotlin Domain Models and Spring Data Materialization

Beyond services and repositories, Kotlin can represent domain models with primary constructors and immutable properties.

Example for Spring Data R2DBC relational mapping:

```kotlin
import org.springframework.data.annotation.Id
import org.springframework.data.relational.core.mapping.Table

@Table("customer_profile")
data class CustomerProfile(
    @field:Id
    val id: Long? = null,
    val email: String,
    val displayName: String
)
```

Choices in the example:

- `Long?` for ID because a new object has not yet been assigned an ID by the store.
- `val` so application code does not reassign properties after creation.
- Primary constructor to express the data required when creating the object.
- Use-site target `@field:Id` to explicitly attach the annotation to the backing field.

This is relational mapping for the R2DBC option, not a JPA entity. JPA uses its own ID annotation and JPA entity rules.

### 7.1. Constructors Are Part of the Persistence Contract

Spring Data has mechanisms for instantiating objects from store data, including support for Kotlin models in supported modules.

If a class has multiple constructors or factories involved in creating persistent objects, organize the object-creation path clearly. `@PersistenceCreator` can be used to designate the creator in mapping mechanisms that support this annotation.

Do not add the annotation just to mask a conflicting constructor model. The chosen constructor must accept all necessary data and have parameter names/info suitable for mapping to work.

`@PersistenceCreator` also does not replace JPA's entity constructor requirements.

### 7.2. Kotlin Default Values Differ from Database Defaults

Spring Data supports using Kotlin default parameters during materialization where supported. When data does not supply a value or a value is treated as absent under the supported mechanism, the constructor can use the default.

Conceptual example:

```kotlin
data class Preferences(
    val locale: String = "vi"
)
```

This default is behavior when instantiating a Kotlin object. It does not automatically create `DEFAULT 'vi'` in the database and should not be used to mask a required field that is missing data.

Distinguish between:

- Default values when application code instantiates an object.
- Default values when mapping reads data.
- Default values applied by the database on insert.
- Migration rules for legacy data.

### 7.3. Using the Returned Result After Save

An immutable model may require a new instance to carry the ID or metadata assigned by the store.

With a suitable repository:

```kotlin
val draft = CustomerProfile(
    email = "an@example.test",
    displayName = "An Nguyen"
)

val saved = profiles.save(draft)
val persistedId = requireNotNull(saved.id)
```

This snippet is placed inside a suspend function when `profiles` is a coroutine repository in a later section.

Do not assume that `draft.id` mutates after save. `val` properties and data classes must be understood together with how the store performs mapping and returns results.

`val` also does not make the entire object graph immutable. A property `val items: MutableList<...>` still has mutable contents.

## 8. Specific Considerations When Using Kotlin with JPA

JPA has different requirements and mechanisms from the constructor mapping of R2DBC or MongoDB. When migrating a JPA entity to Kotlin, consider:

- A no-argument constructor suitable for JPA.
- Conditions for the provider to create proxies or perform its supporting mechanisms.
- Kotlin classes and members being final by default.
- How mapping accesses fields/properties.
- IDs, versions, and attributes managed by the persistence infrastructure.
- Behavior of `equals`, `hashCode`, and `toString`.

Data classes generate methods based on properties in the primary constructor. For JPA entities, including lazy associations or IDs that change after persist in those methods can produce unintended behavior.

For example:

- `toString` may access an association the application did not intend to load.
- `equals` and `hashCode` may depend on attributes that are not yet stable.
- Finality may not align with the proxy strategy in use.

Therefore, do not use data classes as a default template for every JPA entity. DTOs and value objects usually have different needs from entities with a persistence lifecycle.

A practical choice is to keep JPA entities in Java initially, use Kotlin for services and DTOs, and then migrate entities once the mapping strategy is agreed upon.

Compiler plugins or configurations for JPA can help satisfy constructor and class requirements. Thoroughly verify no-arg needs and provider proxy capabilities rather than just adding a plugin and assuming all Kotlin entities are valid.

## 9. Kotlin Configuration to Consider by Component Used

Commonly involved components:

| Component | Role |
|---|---|
| Kotlin compiler for JVM | Compiles Kotlin code to interoperate with Java/JVM |
| Kotlin standard library | Core Kotlin types and APIs |
| `kotlin-reflect` | Supports reading structure, constructors, and Kotlin info when needed by the framework |
| Kotlin configuration/plugin for Spring | Supports Spring classes that need to be open for proxies |
| Configuration/plugin for JPA if using JPA | Supports entity-specific requirements |
| Jackson module for Kotlin if using JSON | Supports Kotlin serialization/deserialization per web configuration |
| Coroutines library if using coroutines | Provides `suspend` runtime, `Flow`, and required adapters |

Not every component serves the same purpose. The Jackson module serves JSON; it is not a database mapping mechanism. The coroutines library does not replace the store driver.

Kotlin classes are final by default. If a Spring service needs class-based proxies for transactions or other features, appropriate configuration must be in place, such as the Kotlin Spring plugin or explicit open declarations.

In mixed Java–Kotlin projects, also configure compatible compilation order/source sets and JVM targets. Java and Kotlin compilers must be able to see the types they reference.

Let the application's dependency management handle compatible versions rather than picking Spring Data, Kotlin, and coroutine library versions independently without checking compatibility.

## 10. Coroutines as an Optional Execution Model

Coroutines allow writing asynchronous flows with sequential syntax. A `suspend` function can suspend the coroutine while awaiting results through a suitable API.

However, the `suspend` keyword itself does not change how a library performs I/O.

```kotlin
suspend fun loadWithJpa(id: Long): Customer? =
    jpaRepository.findByIdOrNull(id)
```

If the underlying repository is synchronous JPA, the call can still block the thread while waiting for the database. Putting it inside a suspend function does not create a non-blocking driver.

With coroutine repositories built on supported reactive infrastructure, typical usage is:

| Reactive Form | Typical Coroutine Equivalent | Meaning |
|---|---|---|
| `Mono<T>` with required result | `suspend fun ...: T` | A single value or error |
| `Mono<T>` allowing no result | `suspend fun ...: T?` | Value or null |
| `Flux<T>` | `fun ...: Flow<T>` | Asynchronous sequence of multiple values |
| `Mono<Void>` | `suspend fun ...: Unit` | Completion or error |

The return type must reflect the actual contract. Choosing `T` vs. `T?` determines how not-found is represented.

`Flow` is a Kotlin coroutines abstraction; it is neither `java.util.stream.Stream` nor directly the same interface as Reactive Streams `Publisher`. Adapters can bridge the models when appropriate dependencies are present.

Coroutines do not force every call to spawn a new thread. Non-blocking behavior also depends on the underlying I/O path and how the application composes work.

## 11. CoroutineCrudRepository and R2DBC Example

Commons interface:

```kotlin
import org.springframework.data.repository.kotlin.CoroutineCrudRepository
```

Repository for `CustomerProfile`:

```kotlin
import kotlinx.coroutines.flow.Flow

import org.springframework.data.repository.kotlin.CoroutineCrudRepository

interface ProfileRepository :
    CoroutineCrudRepository<CustomerProfile, Long> {

    suspend fun findByEmail(
        email: String
    ): CustomerProfile?

    fun findAllByDisplayNameStartingWith(
        prefix: String
    ): Flow<CustomerProfile>
}
```

The example assumes the R2DBC module and required coroutine/adapter libraries are configured, and query derivation is supported by the module.

Declaring this interface does not automatically add coroutine repository capabilities to a store without corresponding integration. With JPA, do not infer that replacing `JpaRepository` with `CoroutineCrudRepository` is an equivalent conversion.

A service:

```kotlin
import java.util.NoSuchElementException

import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

import org.springframework.stereotype.Service

data class ProfileView(
    val id: Long,
    val displayName: String
)

@Service
class ProfileService(
    private val profiles: ProfileRepository
) {

    suspend fun create(
        email: String,
        displayName: String
    ): CustomerProfile {
        require(email.isNotBlank())
        require(displayName.isNotBlank())

        val draft = CustomerProfile(
            email = email,
            displayName = displayName
        )

        return profiles.save(draft)
    }

    suspend fun requireProfile(id: Long): CustomerProfile =
        profiles.findById(id)
            ?: throw NoSuchElementException(
                "Profile not found: $id"
            )

    fun search(prefix: String): Flow<ProfileView> =
        profiles.findAllByDisplayNameStartingWith(prefix)
            .map { profile ->
                ProfileView(
                    id = requireNotNull(profile.id),
                    displayName = profile.displayName
                )
            }
}
```

Points to read accurately:

- `create` and `requireProfile` must be called from an appropriate coroutine context.
- `findById` of a coroutine repository allows null when the object does not exist according to its contract.
- `search` returns a flow and does not collect all data eagerly in the service.
- In a typical cold/deferred repository flow path, collection triggers the underlying source work.
- The data class is persisted through R2DBC mechanisms, not through a JPA persistence context.

The example does not establish a transaction across multiple operations. If business logic requires atomicity across steps, transaction infrastructure and store-supported coroutine integration must be added.

## 12. Keeping Boundaries Clear Between Java, Reactor, and Coroutines

A project may have synchronous, Reactor, and coroutine APIs together. Choose clear conversion boundaries.

### 12.1. Java Calling Regular Kotlin

Java can use many Kotlin classes and methods via JVM bytecode. For APIs aimed at Java callers, consider:

- Constructors and default parameters.
- Property/getter invocation.
- Collection types and nullability.
- Whether overloads or convenient factories are needed.
- JVM interoperability annotations when genuinely needed.

Do not assume Kotlin default parameters automatically generate every overload Java callers want.

### 12.2. Java Calling Suspend Requires an Appropriate Contract

Suspend functions have a JVM representation involving a continuation. Java callers cannot use them like a synchronous method returning `CustomerProfile`.

If an API needs to be convenient from Java, design a boundary layer that preserves an appropriate Java contract, such as a reactive API or a synchronous facade with a clearly defined waiting boundary.

Do not add `runBlocking` to every method just to hide the difference. Doing so changes execution characteristics and can block threads of a reactive server.

### 12.3. Converting Mono to Suspend via Adapters

With an existing reactive repository, you can use coroutine adapters instead of `block()`:

```kotlin
import kotlinx.coroutines.reactor.awaitSingleOrNull

suspend fun findProfile(id: Long): CustomerProfile? =
    reactiveProfiles.findById(id).awaitSingleOrNull()
```

The example assumes `reactiveProfiles` is a reactive repository returning `Mono<CustomerProfile>`.

`awaitSingleOrNull` is appropriate when the source may complete empty. `awaitSingle` suits a contract requiring an element and will not treat an empty source as a valid value.

In particular, `Mono<Void>` emits no data element. Do not await a required element from it just to confirm the operation succeeded.

Adapters preserve integration with coroutine mechanisms as supported by the library. They do not turn a source containing blocking code into non-blocking I/O.

## 13. Transactions, Context, and Cancellation

When introducing coroutines into a Spring Data application, consider the execution path's context.

### 13.1. Transactions Must Match the Model

Synchronous transactions typically bind to thread context per the corresponding infrastructure. Reactive transactions use pipeline context mechanisms and require an appropriate transaction manager.

A Kotlin function with `@Transactional` is not enough to conclude that any combination of JPA, coroutines, and dispatcher switching preserves the same semantics.

Verify:

- Which transaction manager is actually selected.
- Which execution models the store module supports.
- Whether all operations requiring atomicity lie within the managed boundary.
- Whether suspension and context switching are properly supported by the infrastructure in use.

`withContext(Dispatchers.IO)` can place blocking code onto a suitable dispatcher, but still consumes a thread while waiting. Nor should it be treated as a way to automatically transfer a ThreadLocal transaction from another thread.

### 13.2. Keeping Work Within the Caller's Lifecycle

Do not spawn `GlobalScope.launch` to perform repository operations and return results as completed work. Detached work can outlive the request lifecycle and intended transaction boundary.

With flows, do not collect in the service and then return the same source for the framework to collect again if the application intends single execution. A cold source may re-execute when collected again.

### 13.3. Propagating Cancellation Properly

Coroutines have a cancellation mechanism. Do not catch all exceptions and turn them into null if doing so swallows `CancellationException`.

Turning errors into "not found" also breaks the repository contract. Distinguish between:

- Empty data result.
- Store access error.
- Business error.
- Work cancellation request.

Cancellation is also not automatic proof that all database operations rolled back; that depends on the transaction and driver capabilities.

## 14. Choosing the Scope for Introducing Kotlin

You can proceed in steps with observable results:

| Step | Change | What to Verify |
|---|---|---|
| 1 | Add Kotlin DTOs or value objects | Java can call when needed; JSON and validation are correct |
| 2 | Write a Kotlin service calling a Java repository | Nullability, exceptions, and transactions remain clear |
| 3 | Write a Kotlin repository interface | Query methods and return types match contracts |
| 4 | Migrate a suitable domain model | Constructors, IDs, mapping, and data round-trips are correct |
| 5 | Add a targeted coroutine path | Store, driver, adapters, and transactions align |
| 6 | Expand based on evidence | Avoid creating two hard-to-distinguish execution models for the same use case |

When choosing the first entity to migrate, evaluate mapping complexity, associations, and lifecycle. An independent DTO or simple constructor-based model has fewer constraints than a JPA entity with many lazy associations and inheritance.

Coroutine scope should be decided from the actual processing path. If the entire application uses synchronous JPA and the goal is simply more readable services, regular Kotlin can meet that need without changing the I/O model.

## 15. Common Misconceptions

| Misconception | Accurate Assessment |
|---|---|
| Using Kotlin requires converting all Java entities | Kotlin can be introduced layer by layer |
| `suspend` makes every repository non-blocking | Requires supporting I/O infrastructure and module |
| Data classes are always suitable entities | Must evaluate constructors, equality, lifecycle, and proxies |
| `val` makes an object and all its parts immutable | Nested objects or collections can still be mutated |
| `String` guarantees the database contains no nulls | Schema and actual data must still be consistent |
| `findById` inherited from Java automatically returns `T?` | The `Optional` contract remains; extensions adapt the call style |
| Default parameters are equivalent to column defaults | These are mechanisms at different layers |
| Having the Jackson Kotlin module is enough for database mapping | JSON and persistence are two separate mechanisms |
| Having the coroutines library means every store supports coroutine repositories | Capabilities depend on the module and implementation |
| Switching dispatchers automatically preserves JPA transactions | Context and transactions must be designed appropriately |
| `Flow` automatically carries total pages and record counts | Pagination metadata must be built with supported APIs |
| Kotlin DTO queries are always optimized identically | Projection and mapping capabilities depend on the store |

## 16. Verifying Before Expanding Scope

For a new Kotlin piece, verify key contracts:

- Java and Kotlin compile together, and callers see the right constructors and methods.
- Repositories are still discovered and bound to the right module.
- Queries returning found, not found, and multiple results match declared return types.
- Entities or documents round-trip accurately when saved and read back.
- Store-managed IDs and versions are obtained from the save result.
- Service transaction proxies work as configured.
- DTO JSON retains the expected field names and null policies if a web layer exists.
- With coroutines, nullable results, empty flows, errors, and cancellation are handled cleanly.

Mocking a repository is insufficient to prove constructor mapping or store transaction integration. When changing domain models or execution models, perform integration verification matching those changes.

This lesson focuses on the scope of language adoption; the verifications above help distinguish what retains the old contract from what genuinely changes data access behavior.

## 17. Practice Exercise

Choose a feature currently using a Java repository:

1. Keep the existing entity and repository.
2. Write a Kotlin DTO and a Kotlin service that calls that repository.
3. Use `findByIdOrNull` and explicitly choose a policy for not-found cases.
4. Explain which platform types remain in the Java API and how to control them.
5. Propose a suitable Kotlin domain model, specifying the store and constructor/mapping requirements.
6. If you want to use coroutines, identify the necessary reactive module, driver, and adapters.
7. Compare the semantics of `Customer?`, `Optional<Customer>`, `Mono<Customer>`, and `Flow<Customer>`.
8. Define transaction boundaries before changing the execution model.

The outcome you should be able to explain is: **Kotlin adds type expressiveness and APIs on the JVM; Spring Data retains its shared abstractions; mapping and execution models remain governed by the store choice and corresponding infrastructure**.
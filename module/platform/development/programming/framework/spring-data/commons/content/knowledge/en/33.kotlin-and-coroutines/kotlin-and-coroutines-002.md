# Kotlin Nullability and Reflective Metadata

In Kotlin, `Member` and `Member?` are two distinct contracts. This distinction directly affects repositories: missing data can be a valid result represented by `null`, or a violation of a commitment to return an entity. However, when Kotlin code compiles to the JVM, that entire contract cannot be recovered solely from the `Class<?>` seen by Java reflection.

Within the **Kotlin and Coroutines** section of **Spring Data Commons**, this lesson explains how nullability is represented by Kotlin metadata, the role of `kotlin-reflect`, and how that information participates in repository contracts and mapping. The goal is to use shared abstractions properly while respecting each store module's capabilities, without equating Kotlin types with database constraints.

## 1. Nullability Is a Value Contract, Not a Data State

Kotlin clearly distinguishes a type that accepts `null` from one that does not:

```kotlin
val requiredName: String = "Linh"
val optionalName: String? = null
```

In fully type-checked Kotlin code:

- You cannot assign `null` directly to `String`.
- You can assign `null` to `String?`.
- Accessing members of a nullable value requires handling the absent branch.

For example:

```kotlin
fun displayName(nickname: String?): String =
    nickname?.takeIf { it.isNotBlank() } ?: "Unnamed"
```

However, these rules do not by themselves prove that:

- The database column has `NOT NULL`.
- Legacy data contains no null values.
- A query always finds a record.
- A Java caller never passes `null`.
- A mapper or projection always provides the right field.

Kotlin types describe the program's contract. Schema, queries, and mapping must satisfy that contract through their own mechanisms.

## 2. What Does the JVM See After Kotlin Compiles?

### 2.1. Plain Reference Types Do Not Carry Enough Information

Two Kotlin methods can return the same JVM class despite different nullability:

```kotlin
fun requiredEmail(): String = "linh@example.test"

fun optionalEmail(): String? = null
```

At the level of standard Java reflection, `getReturnType()` for both sees `java.lang.String`. Inspecting the return class alone does not indicate that the second method allows `null`.

For certain value types, boxing can create differences, such as non-nullable `Long` and `Long?` potentially using different JVM representations. Still, inferring nullability from primitives or wrappers is insufficient to replace language metadata across all types, generics, constructors, and methods.

### 2.2. Kotlin Metadata Stores Language Information

The Kotlin compiler writes metadata into classes via the `kotlin.Metadata` annotation. Metadata describes Kotlin concepts that JVM signatures do not fully express, including the information needed to understand nullability and logical signatures of Kotlin declarations.

The compiler may also emit nullability annotations for tooling and Java interop. Do not assume all such annotations can be read via `getAnnotations()` at runtime: annotation targets and retention policies vary by type.

Key points to remember:

```text
JVM Class
    indicates the runtime type on the JVM

Kotlin Metadata
    helps recover Kotlin language contracts and structure

Kotlin Reflection
    provides APIs to read that information at the Kotlin level
```

`@Metadata` is not a persistence annotation. It does not specify table names, collection names, or primary key columns.

### 2.3. Role of kotlin-reflect

Spring Data uses Kotlin support to understand characteristics of Kotlin declarations, including nullability constraints in repositories. `kotlin-reflect` must be present on the appropriate classpath to fully support reading the reflective metadata required by the corresponding Kotlin features.

Components have distinct responsibilities:

| Component | Role |
|---|---|
| Kotlin compiler | Compile-time type checking and bytecode/metadata generation |
| `kotlin-stdlib` | Core Kotlin runtime library |
| `kotlin-reflect` | Reflection APIs and support at the Kotlin declaration level |
| Spring Data Commons | Shared repository contracts and metadata-recognition infrastructure |
| Spring Data Module | Query execution, mapping, and store-specific persistence behavior |

Having only `kotlin-stdlib` does not mean all reflection features are ready. When packaging an application, preserve the required dependencies and metadata, rather than merely ensuring Kotlin source compiles.

Kotlin and Spring libraries must belong to the application's compatible version set. Do not resolve reflection errors by adding an arbitrary `kotlin-reflect` version far removed from the Kotlin version in use.

## 3. How Does Nullability Change Repository Contracts?

Consider a single-value query repository:

```kotlin
import org.springframework.data.repository.Repository

interface MemberRepository : Repository<Member, Long> {

    fun findByEmail(email: String): Member

    fun findByNickname(nickname: String): Member?

    fun findAllByActive(active: Boolean): List<Member>
}
```

`Member` is a domain type mapped according to the actual module. The methods above assume the module supports the corresponding derived queries. For single-value queries, the data model and uniqueness constraints must also align if the business expects at most one result.

When repository infrastructure supports Kotlin nullability checking and is properly configured, contracts are read as follows:

| Declaration | No Record Found | Meaning |
|---|---|---|
| `findByEmail(...): Member` | Violates the result commitment; standard query methods may throw `EmptyResultDataAccessException` | Caller does not receive `null` as a normal result |
| `findByNickname(...): Member?` | Returns `null` | Absence is an outcome permitted by the contract |
| `findAllByActive(...): List<Member>` | Returns an empty list | No need for a nullable List just to represent zero elements |

Receiving multiple records for a single-value method is a separate issue. Changing `Member` to `Member?` does not allow a query to match multiple records; nullability describes possible absence, not cardinality as a collection.

### 3.1. A Nullable Return Does Not Make Parameters Nullable

In the method:

```kotlin
fun findByNickname(nickname: String): Member?
```

The result allows `null`, but the `nickname` parameter remains non-null. Kotlin callers cannot pass `null` directly. If a call from Java or reflection violates the contract, repository nullability-checking infrastructure may reject it with `IllegalArgumentException` instead of treating it as a valid filter.

If you want a parameter to accept `null`, declare it explicitly:

```kotlin
fun findByNickname(nickname: String?): Member?
```

Then you must still determine what a `null` parameter means for the query and module. In some query types it may be interpreted as matching fields whose value is null; do not assume `null` means ignoring the search condition.

### 3.2. Requiring a Result Should Stem from Business Logic

Do not declare a non-null return just to avoid writing a check branch. If not finding a record is a normal situation—such as looking up an account by an optional code—`Member?` usually reflects the contract more accurately.

Conversely, when a service enforces an existence rule, handle it explicitly:

```kotlin
fun requireMemberByNickname(nickname: String): Member =
    repository.findByNickname(nickname)
        ?: throw MemberNotFoundException(nickname)
```

The example assumes the application has `MemberNotFoundException` and an appropriate `repository` variable. This exception conveys business meaning rather than letting a `!!` operator produce a contextless null error.

## 4. Reading Metadata with Kotlin Reflection

Kotlin reflection lets you inspect nullability at the Kotlin type level:

```kotlin
import kotlin.reflect.full.memberFunctions

val requiredQuery = MemberRepository::class.memberFunctions
    .single { it.name == "findByEmail" }

val optionalQuery = MemberRepository::class.memberFunctions
    .single { it.name == "findByNickname" }

println(requiredQuery.returnType.isMarkedNullable) // false
println(optionalQuery.returnType.isMarkedNullable) // true
```

The example uses a repository without overloaded method names. In general tooling, distinguish methods by full signature, not name alone.

This differs from inspecting only the return class via Java reflection. `KType` represents additional language information, and `isMarkedNullable` indicates whether that type is marked nullable.

### 4.1. Outer Nullability and Element Nullability Are Two Layers

```kotlin
data class ResultShapes(
    val first: List<Member>,
    val second: List<Member?>,
    val third: List<Member>?
)
```

The three properties have different meanings:

| Type | Can Collection Be Null? | Can Elements Be Null? |
|---|---|---|
| `List<Member>` | No | No |
| `List<Member?>` | No | Yes |
| `List<Member>?` | Yes | No per element declaration |

You can inspect both metadata layers:

```kotlin
import kotlin.reflect.full.memberProperties

val property = ResultShapes::class.memberProperties
    .single { it.name == "second" }

println(property.returnType.isMarkedNullable) // false
println(property.returnType.arguments.single().type?.isMarkedNullable) // true
```

Being able to express a type in Kotlin does not mean every such return type is supported by a query engine with the same conversion. Repositories returning regular entities should use non-nullable collections and let an empty collection represent no results.

### 4.2. isMarkedNullable Is Not a Universal Validation Algorithm

With unconstrained type parameters, star projections, or types coming from Java, information may require further interpretation. For example, an unconstrained `T` has a default upper bound that allows null even though it is not written directly as `T?`.

A type like `List<*>` also provides no concrete type argument for tooling to automatically infer element nullability. When reading `KTypeProjection`, `type` can be absent.

Therefore, do not build a custom persistence checker solely on the rule "`isMarkedNullable == false` means null is impossible in every case." Frameworks must account for metadata, generics, and specific API contracts.

The reflection examples in this lesson are for observing the mechanism. Normal business code should use existing repository/mapping infrastructure rather than re-reflecting entire signatures on every query.

## 5. Constructor Metadata: Nullable Differs from Having a Default Value

A Kotlin domain type may declare:

```kotlin
import org.springframework.data.annotation.Id

data class Member(
    @field:Id val id: Long? = null,
    val email: String,
    val nickname: String? = null,
    val active: Boolean = true
)
```

There are two independent dimensions here:

- `Long?` or `String?` allows a null value.
- `= null` or `= true` supplies a default value when an argument is omitted under Kotlin mechanisms.

You can inspect the constructor:

```kotlin
import kotlin.reflect.full.primaryConstructor

val constructor = Member::class.primaryConstructor
    ?: error("No primary constructor")

constructor.parameters.forEach { parameter ->
    println(
        "${parameter.name}: " +
            "nullable=${parameter.type.isMarkedNullable}, " +
            "optional=${parameter.isOptional}"
    )
}
```

Semantic output:

| Parameter | Nullable | Has Default Argument |
|---|---|---|
| `id` | Yes | Yes |
| `email` | No | No |
| `nickname` | Yes | Yes |
| `active` | No | Yes |

A parameter's `isOptional` reflects whether the argument can be omitted in a call supporting defaulting; it does not mean the property accepts `null`, nor is it `java.util.Optional`.

## 6. What Happens When Mapping Encounters Missing or Null Data?

### 6.1. Required Parameter Without a Default

If the data store supplies null for `email: String` while the mapper needs to construct `Member` via the constructor above, the data fails the contract. Materialization can fail with a mapping/entity instantiation error rather than producing a valid `Member` containing a null email.

This is a **record content or mapping error**, distinct from the case where a query finds no records:

```text
No row found:
    examine the repository's result contract.

Row found but email is null:
    examine the ability to construct a valid domain object.
```

Declaring a `Member?` return type does not fix a row with `email = null`. The `?` allows the absence of a result object; it does not allow properties inside the object to violate their types.

### 6.2. Parameter with a Default

Spring Data supports Kotlin constructor defaulting in corresponding mapping paths. When a parameter has a default value, the infrastructure may omit the argument if the source provides no value or returns null, letting Kotlin apply the default.

For example:

```kotlin
data class LegacyProfile(
    val displayName: String = "Unnamed"
)
```

In a mapping path supporting that mechanism, data missing `displayName` or returning null may result in the default value instead of a null error. This does not mean Kotlin code can directly call `LegacyProfile(null)`; that call remains invalid under source typing.

Verify the behavior of the actual module and mapper, especially when business rules distinguish:

- Field does not exist.
- Field exists with a null value.
- Field has an empty string.
- Field has an application-generated default value.

Do not use defaults to accidentally mask corrupted data. If email is strictly required, defaulting `email = ""` may simply convert a mapping error into a harder-to-detect business bug.

### 6.3. Not Every Module Constructs Entities the Same Way

Constructor-based mappers, JPA providers, custom converters, and document-reading drivers can have different requirements. Do not treat Commons' Kotlin object mapping capability as a guarantee that every module bypasses its own constructor rules or specific requirements.

When choosing an immutable/data class model, cross-check the actual module regarding constructor selection, property updates, auto-generated IDs, and how instances are returned after saving.

## 7. Persistence Annotations and Kotlin Use-Site Targets

Kotlin has concepts of property, field, getter, and constructor parameter. An annotation that appears placed "on a property" in source code may end up at a specific location after compilation.

For example:

```kotlin
@field:Id
val id: Long? = null
```

`@field:` explicitly states the annotation applies to the backing field. With other APIs, `@get:` or `@param:` may be needed depending on the targets supported by the annotation and framework.

There is no single use-site target that works for every annotation:

- Field-based mapping needs to recognize annotations on the field.
- Accessor-based mapping may inspect the getter.
- Validation on a constructor parameter can differ from validation on a field.
- Kotlin reflection reading property annotations does not necessarily see annotations placed only on the Java field.

Thus, when an annotation goes unrecognized, check both where the annotation is placed and how the framework reads it. Nullability metadata does not fix a misplaced ID annotation.

Similarly, Bean Validation's `@NotNull` or `@NotBlank` has a different responsibility from Kotlin types. They are not automatically enforced on every repository operation unless the application has suitable validation mechanisms enabled. Schema constraints must also be designed separately.

## 8. Java Interop and Platform Types

Kotlin can receive values from Java where nullability information is not fully expressed. IDEs often display platform types using notation like `String!`; this is a tooling description, not a type you write directly in Kotlin code.

Example of a Java API without an explicit nullability contract:

```java
public interface LegacyDirectory {
    String findEmail(String externalId);
}
```

The Kotlin side should decide how to handle values the API may actually return:

```kotlin
val email: String? = legacyDirectory.findEmail(externalId)

val requiredEmail = email
    ?: throw IllegalStateException("Directory did not provide an email")
```

If the Java API has nullability annotations understood by the compiler/infrastructure, Kotlin can receive a stricter contract. However, this does not replace the requirement that the Java API honors that contract at runtime.

Data sources via reflection, Java, serializers, or converters can enter the program outside pure Kotlin static checks. Therefore, "we use Kotlin so null errors are impossible" is an overly broad claim.

Do not use `!!` as a default way to handle these boundaries. Determine whether null is a valid outcome, an integration error, or invalid data, and convert it into meaningful behavior.

## 9. Java's Optional Does Not Automatically Become Kotlin Nullable

A repository extending a Java API may still use Java wrappers. For example, `CrudRepository.findById` has a contract returning `Optional<T>`; Kotlin does not automatically turn all such calls into `T?` just because the caller is written in Kotlin.

You can use Spring Data's Kotlin extension where appropriate:

```kotlin
import org.springframework.data.repository.CrudRepository
import org.springframework.data.repository.findByIdOrNull

interface MemberCrudRepository : CrudRepository<Member, Long>

fun findMember(repository: MemberCrudRepository, id: Long): Member? =
    repository.findByIdOrNull(id)
```

This extension represents absence in a familiar Kotlin style for that API. It does not change the query into another repository kind and does not fix null data inside an entity.

For Kotlin query methods you declare yourself, pick one clear absence convention. Avoid stacking layers like `Optional<Member>?` unless business logic truly needs to distinguish each layer.

## 10. Coroutines: Logical Signatures Differ from JVM Signatures

### 10.1. suspend Does Not Eliminate Nullability

A coroutine repository may declare:

```kotlin
import kotlinx.coroutines.flow.Flow
import org.springframework.data.repository.kotlin.CoroutineCrudRepository

interface CoroutineMemberRepository
    : CoroutineCrudRepository<Member, Long> {

    suspend fun findByEmail(email: String): Member?

    fun findAllByActive(active: Boolean): Flow<Member>
}
```

The module must support coroutine repositories and corresponding data access infrastructure. Simply adding `suspend` does not generate an implementation and does not turn JDBC/JPA into non-blocking I/O.

Contracts still retain clear layers:

- `suspend fun ...: Member?` allows the call to complete with null.
- `Flow<Member>` with no elements is an empty flow, not null.
- `Flow<Member?>` allows null elements at the Kotlin type level; that differs from an empty flow and also depends on what the repository API supports returning.

For non-null suspend methods, the application must have appropriate behavior when the source yields no result, rather than expecting the compiler to conjure an entity. When the convention needs to be explicit at the service level, receive a nullable result from the repository and convert it to a business exception using the Elvis operator.

### 10.2. Java Reflection Does Not See the Intact Source Signature

A suspend function is transformed by the compiler into a JVM form with a continuation parameter and a return type serving the coroutine protocol. Looking at `Method.getReturnType()` alone may show `Object`, not the domain type declared in Kotlin.

Simplified conceptual view:

```text
Kotlin source:
    suspend fun findByEmail(email: String): Member?

JVM representation:
    method with added Continuation and return type per coroutine mechanism
```

Kotlin metadata together with coroutine-aware infrastructure enables the framework to recognize the logical signature. Consequently, a custom tool relying purely on Java return types can misinterpret both cardinality and nullability of suspend methods.

### 10.3. Inner Nullability Does Not Mean Publishers Can Emit Null

When bridging to Reactor or Reactive Streams, respect their contracts. A `Mono<Member>` can complete empty, but cannot emit `null` as a valid element. When adapted to a nullable suspend call, empty completion can be represented as null through the appropriate conversion mechanism.

This differs from `Flow`, where Kotlin's type system can permit null elements if declared as `Flow<Member?>`. Do not directly assume every wrapper and bridge represents absence in the same way.

## 11. Nullability in Projections and DTOs

A Kotlin projection can describe optional fields:

```kotlin
interface MemberSummary {
    val email: String
    val nickname: String?
}
```

If the actual query can return null for `nickname`, the nullable declaration reflects that. If `email` comes from an outer join or nullable expression, the non-null declaration should be reviewed or the query must guarantee valid values.

Metadata does not automatically convert an outer join into an inner join or supply default values for every projection. Aliases, DTO constructors, and value types returned by the driver must match the module's projection mechanism.

Commonly confused situations:

| Situation | Accurate Understanding |
|---|---|
| Query returns no rows | Examine cardinality and nullability on the repository return type |
| Row exists but a column is null | Examine nullability of the property/constructor/projection |
| Projection omits a field | Do not assume that field always has a value when constructing a full entity |
| Join causes linked-side fields to be absent | The DTO/projection contract must reflect that possibility |
| Empty string instead of null | No longer purely a nullability issue; requires business validation |

A read-only projection should also not be treated as a full aggregate for updates. If it lacks version or creation metadata, building an update entity from a projection can lose persistence information even when the remaining properties are non-nullable.

## 12. A Nullable ID Does Not Mean the Entity Is Always Invalid

In the `Member` example, `id: Long? = null` can represent the phase before the data store assigns an ID. After saving, callers should use the returned entity:

```kotlin
val draft = Member(email = "linh@example.test")
val saved = repository.save(draft)
val savedId = requireNotNull(saved.id) {
    "Saved entity succeeded but has no ID per expected contract"
}
```

This snippet assumes `repository` is an imperative `MemberCrudRepository` and the module uses a matching ID generation strategy. It is not an example of calling a coroutine repository outside a coroutine.

A nullable `id` is a modeling choice for a specific lifecycle, not a reason to make every business property nullable. If using application-assigned IDs, another design may fit better.

Similarly, a nullable version may signify an unsaved state per the module's strategy. Do not arbitrarily change version to non-null with default `0` just to remove `?`; that change can affect new-entity detection and optimistic locking.

Nullability should therefore be assigned according to each property's semantics, not to make code look uniform.

## 13. When Metadata Goes Unrecognized

Runtime issues can appear even when source code is valid:

| Symptom | Cause to Investigate | Resolution |
|---|---|---|
| Framework does not fully understand Kotlin signatures | Missing reflection support or incompatible dependencies | Check Kotlin runtime/reflection set and framework versions |
| Inspection only sees JVM classes | Tooling uses only basic Java reflection | Use Kotlin-aware infrastructure instead of inferring from classes |
| Works in development but packaged build fails | Dependencies or metadata stripped during packaging/shrinking | Verify deployment artifact retains required information |
| ID field not recognized | Annotation on wrong use-site target for mapping | Cross-check whether module reads field, getter, or parameter |
| Non-null entity still fails on read | Row has null, missing field, or wrong converter | Check data and chosen constructor |
| Null unexpectedly replaced by default | Mapping path applies Kotlin defaulting | Explicitly define missing/null/default policy |
| Suspend function seen as returning Object | Tooling only reads transformed JVM signature | Use corresponding metadata/coroutine support |

Adding `kotlin-reflect` cannot recreate metadata already stripped by packaging tools. Conversely, keeping metadata without suitable reading infrastructure may still fail to support all required features.

When diagnosing, separate three questions: does metadata still exist, can the infrastructure read it, and does actual data satisfy the contract? These are three distinct causes and should not all be "fixed" by making every type nullable.

## 14. Self-Check Exercises

### Scenario 1: Single-Value Query Finds No Member

A Kotlin query method returns `Member`, repository nullability checking is fully active, and the query finds no matching record.

**Analysis:** an absent result does not satisfy the non-null return. For standard single-value query methods, expect an error such as `EmptyResultDataAccessException`, not a `Member` with empty fields. If absence is normal, consider a `Member?` contract.

### Scenario 2: Nullable Return but Email Column Is Null

The repository returns `Member?`. The query finds a row with `email = null`, while the constructor requires `email: String` with no default.

**Analysis:** the `?` on the return type does not permit inner properties to violate the constructor. Mapping can still fail. Fix the data, mapping, or model according to business rules.

### Scenario 3: Constructor Has a Default for Display Name

A mapper supporting Kotlin defaulting reads a record missing the display name, while the constructor has `displayName: String = "Unnamed"`.

**Analysis:** the mapper can omit the argument so Kotlin uses the default. Confirm whether the application wants that handling for both missing and null values on the mapping path in use.

### Scenario 4: Reflection Tool Sees Object for a Suspend Function

A repository inspection tool uses `Method.getReturnType()` and concludes the suspend function lacks a domain type.

**Analysis:** the tool is inspecting the JVM signature used for coroutines. Read the logical Kotlin signature via metadata- and coroutine-aware infrastructure rather than altering the repository just to make basic Java reflection see the desired type.

### Scenario 5: Empty List Converted to Null

A multi-result query returns `List<Member>`, but an adapter layer converts an empty List into null to represent "no data."

**Analysis:** the adapter breaks the collection contract. Zero elements is already represented by an empty List; do not add a second nullability layer for the same meaning.

Kotlin nullability clarifies repository and domain contracts when language metadata is preserved and read properly by the framework. Reflective metadata bridges Kotlin source code with how Spring Data executes on the JVM; schema, mapping, and actual data must still be designed to fulfill that contract.
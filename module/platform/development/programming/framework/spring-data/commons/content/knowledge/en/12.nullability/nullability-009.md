# Interacting with Kotlin and Testing Missing Data

In Kotlin, `Customer` and `Customer?` are two different contracts. Yet a Spring Data application also encounters multiple forms of “missing data”: no matching entity, entity exists with a null property, zero elements in a result set, or an unprovided input. Collapsing all of them into a single `null` branch makes it easy for applications to apply wrong business logic and for tests to pass even when queries do not return the right data.

This lesson belongs to the **Null and nullability** chapter of **SPRING_DATA_COMMONS**. The goal is to read Kotlin/Java repository contracts accurately, identify the responsibilities of compiler and runtime, and design test data that distinguishes each situation. Primary synchronous examples use JPA; reactive and coroutine sections are separated according to module capabilities.

## 1. “Missing Data” Has Multiple Layers

| Situation | Possible manifestation | Meaning |
| --- | --- | --- |
| No entity matches predicate | `null`, `Optional.empty()`, or error per single-result contract | Query ran but found no entity |
| Entity has an unset optional property | Entity exists, property equals null | Must not be equated with no entity |
| Zero elements in multi-result query | Empty collection or publisher/flow completing with no elements | A valid query result |
| Caller passes null to parameter | Accepted or rejected depending on contract | An input concern; says nothing about store data yet |
| Store fails to supply value for required property | Possible mapping/object instantiation error | Not a normal “entity not found” case |
| Store or query fails | Exception or error signal | Should not silently turn into missing data |

For example, `customer == null` differs from `customer.nickname == null`. A test for an unset nickname must prove the customer actually exists before checking the nickname.

## 2. Kotlin Expresses Contracts in Signatures

Basic result shapes:

```kotlin
fun findCustomer(...): Customer?          // Zero or one entity
fun requireCustomer(...): Customer       // Expects a non-null entity
fun findCustomers(...): List<Customer>   // A non-null list
```

In terms of Kotlin types:

| Type | Can the container/value itself be null? | Can elements be null? |
| --- | --- | --- |
| `Customer` | No | Not applicable |
| `Customer?` | Yes | Not applicable |
| `List<Customer>` | No | No per type contract |
| `List<Customer?>` | No | Yes |
| `List<Customer>?` | Yes | No per type contract |

When using repositories to query multiple entities, `List<Customer>` with an empty list is usually a clearer contract than using a nullable list to represent “no rows”. Do not infer from Kotlin's ability to express a generic type that every Spring Data module directly supports that signature.

### What Does the Compiler Protect?

For parameter `email: String`, a normal Kotlin call passing `null` directly is invalid at the type level. For a `Customer?` value, callers must check, use a safe call, Elvis, or another suitable handler before using it as `Customer`.

However, Kotlin still interacts with Java, reflection, proxies, and external data. The compiler does not execute queries, create database constraints, or prove mapping always supplies valid data.

`!!` only requests a runtime non-null check. It does not fix repository contracts or fabricate a missing entity.

## 3. How Does Spring Data Read Kotlin Nullability?

Kotlin encodes nullability in declaration metadata, not solely via a single Java annotation. Spring Data infrastructure can read Kotlin metadata to determine repository parameter and return contracts.

For the relevant Kotlin introspection mechanisms to work properly, compatible supporting dependencies are needed, among which `kotlin-reflect` is an essential component for reading Kotlin nullability at runtime. Do not look solely at Kotlin source compiling cleanly and conclude the repository proxy has full information to enforce contracts.

You can picture two complementary layers:

```text
Kotlin compiler
    Type checks at calls visible to the compiler
             |
             v
Repository proxy and Kotlin metadata
    Enforces contract at the infrastructure-managed boundary
             |
             v
Store module
    Executes the actual query and data mapping
```

A single-result method declared non-null can throw `EmptyResultDataAccessException` when no entity is found under a properly configured repository mechanism. A method returning a nullable type can return null instead of raising that missing-result error.

Do not treat this as a recursive validator for every field and every object across the entire application. An ordinary Kotlin function, a mock, or a directly instantiated object does not prove behavior of the real repository proxy.

## 4. Illustrative Model and Repository

Assume entity `Customer` has appropriate JPA mapping and constructors:

| Property | Kotlin type | Meaning |
| --- | --- | --- |
| `id` | `Long?` across entity lifecycle | Unassigned before saving when using auto-generated identifiers |
| `tenantId` | `String` | Organization scope |
| `email` | `String` | Email address |
| `nickname` | `String?` | Nickname that may not be set yet |

Assume the tenant-and-email pair is designed to be unique per business rules and corresponding schema. In fixture-creation snippets, the entity can be constructed with named arguments `tenantId`, `email`, and `nickname`; full mapping details are omitted.

**Spring Data JPA** example:

```kotlin
import org.springframework.data.jpa.repository.JpaRepository

interface CustomerRepository : JpaRepository<Customer, Long> {

    fun findNullableByTenantIdAndEmail(
        tenantId: String,
        email: String
    ): Customer?

    fun getRequiredByTenantIdAndEmail(
        tenantId: String,
        email: String
    ): Customer

    fun findAllByTenantId(tenantId: String): List<Customer>

    fun findByTenantIdAndNickname(
        tenantId: String,
        nickname: String?
    ): List<Customer>
}
```

The words `Nullable` and `Required` before `By` help express and distinguish method names; actual nullability comes from return types and metadata, not from a parser treating those two words as a mandatory policy.

Do not use the word `get` to assume every repository method in every module must always return an entity. The illustrative method is a custom query method with a non-null return contract, not a universal rule for every base operation starting with `get`.

### 4.1. When There Is No Customer

```kotlin
val optionalCustomer: Customer? = repository.findNullableByTenantIdAndEmail(
    "tenant-a", "missing@example.test"
)
```

The result can be null. If calling `getRequiredByTenantIdAndEmail` with the same nonexistent data, expect the missing-result error path per the non-null contract rather than coding callers as if they always receive a valid entity.

### 4.2. When the Customer Exists, Yet Nickname Is Missing

```kotlin
val customer = repository.findNullableByTenantIdAndEmail(tenantId, email)
    ?: throw CustomerNotFoundException()

val label = customer.nickname ?: "No nickname set"
```

Assume the application defines the business exception:

```kotlin
class CustomerNotFoundException : RuntimeException("Customer not found")
```

The two Elvis operators have distinct responsibilities: the first handles a missing entity, and the second handles an optional property on an existing entity.

Writing `repository.findNullableByTenantIdAndEmail(...)?.nickname ?: "Not set"` directly may be valid for a specific display requirement, yet it collapses two cases. If the business distinguishes customer not found from missing nickname, that pattern loses necessary information.

## 5. Calling Java Repositories from Kotlin

### 5.1. Platform Types Require Careful Reading

A Java API lacking clear nullability metadata can be represented by Kotlin as a platform type, often shown by IDEs with a `!` suffix. That notation is not a type you write directly in Kotlin source.

Platform types add flexibility when consuming Java APIs, yet leave a risk: a value used by callers as non-null can still be null at runtime.

Read the Java API contract, annotations, and how queries represent missing results rather than relying solely on a Kotlin assignment compiling.

### 5.2. Annotations and Configuration Depend on Version Line

With Spring Data 3.x using `org.springframework.lang.NonNullApi`, `NonNull`, and `Nullable`, JSR-305 metadata helps Kotlin understand Java APIs better. Compiler flags such as `-Xjsr305=strict` affect how strictly this contract is enforced.

Do not apply one nullability configuration across every major version or annotation system without checking the project's version. Directly written Kotlin signatures and nullability of imported Java APIs are two information sources that must be examined separately.

### 5.3. Java CRUD Methods Can Return Optional

A JPA repository inheriting Java APIs still has `findById` returning `Optional<Customer>`. When calling from Kotlin, you can use the appropriate extension for synchronous CRUD repositories:

```kotlin
import org.springframework.data.repository.findByIdOrNull

val customer: Customer? = repository.findByIdOrNull(id)
```

The extension expresses the result as a Kotlin nullable type; it does not alter the query, create uniqueness constraints, or make a null id a valid input.

Do not apply this extension as a general contract for reactive or coroutine repositories. Those abstractions have different APIs and execution lifecycles.

## 6. Nullable Parameters Do Not Mean Automatically Skipping Filters

In the example repository:

```kotlin
fun findByTenantIdAndNickname(
    tenantId: String,
    nickname: String?
): List<Customer>
```

Kotlin permits passing null to `nickname`. That only answers “is null allowed for this parameter at the API boundary?”.

With the JPA equality derived query in this example, a null nickname can be interpreted as `nickname IS NULL`, still combined with the given tenant. It does not mean fetch all customers while skipping the nickname condition.

Therefore, write separate tests:

- `nickname = null`: fetches customers with no nickname under the chosen query semantics.
- `nickname = "An"`: fetches customers having that value.
- Wanting not to apply a nickname filter: requires a separate method or a query-building mechanism expressing that distinct intent.

Null semantics of declared SQL, document queries, Query by Example, or another API can differ. The `String?` type does not unify those mechanisms automatically.

## 7. Missing Data at the Mapping Layer Is Not Missing Entity

### 7.1. Required Property Encounters Null Data

If the store returns null for a property required to be non-null by the model and constructor, object materialization can fail. The specific exception depends on the module, mapping, and instantiation path.

Do not treat an object instantiation failure as a “customer not found” result by catching all exceptions and returning null. The entity may exist while the data or projection fails the contract.

### 7.2. Default Values Are Not Data Migrations

```kotlin
data class CustomerSummary(
    val displayName: String = "Unnamed"
)
```

Default values matter when Kotlin or a supporting instantiation mechanism chooses to use default arguments. Do not assume every JPA provider, projection, or document mapper uses them to repair null values or missing fields.

Some modules have specific rules for handling constructor defaults. Verify those rules and test the actual mapping in use, rather than inferring from a direct constructor call.

### 7.3. lateinit and Auto-Generated Ids Must Be Read According to Lifecycle

A `lateinit` field may be uninitialized and throw when accessed; that is not the same issue as a query finding no entity. Similarly, a new entity with `id: Long? = null` can be in a valid state before being saved and assigned an identifier.

Do not turn every property nullable just to silence mapping errors. Nor should you add `!!` to every access to create the appearance of non-nullness. Decide which domain states allow missing values and which must be constrained explicitly.

With JPA/Kotlin, requirements around constructors, open/final classes/proxies, and supporting plugins where needed are separate mapping configurations. Errors caused by failing to instantiate an entity must not be misdiagnosed as query-method nullability bugs.

## 8. Test Matrix for Missing Data

A test suite should include data sufficient to distinguish contracts:

| Fixture or input | Query / behavior | What to verify |
| --- | --- | --- |
| Customer exists for tenant/email | Nullable-returning query and non-null-returning query | Both return the matching customer |
| No matching customer | Query returning `Customer?` | Receives null |
| No matching customer | Query returning `Customer` | Throws missing-result error per repository infrastructure |
| Entity exists, nickname is null | Query by email | Entity exists and property equals null |
| No entity in tenant | Query returning `List<Customer>` | Receives empty list |
| Nullable nickname permitted | JPA derived equality query | Selects only entities with null nickname in the right tenant |
| Null email from Java caller | Non-null Kotlin `String` parameter | Rejected per configured runtime contract/infrastructure |
| Same email in a different tenant | Query by tenant/email | Does not leak entity outside scope |
| Multiple rows for single-result query, if schema permits | Single or optional return | Does not silently treat an arbitrary row as unique |
| Store/query failure | Error path | Does not accidentally become null or an empty list |

If the schema already enforces a unique constraint on tenant/email, do not try creating duplicate data assuming it will save successfully just to test cardinality. In that case, test the write constraint at the right layer; multi-result testing applies only to predicates where the schema permits multiple matching entities.

## 9. Example JPA Integration Test in Kotlin

This section illustrates a **Spring Boot 3.x, Spring Data JPA 3.x, and JUnit 5** setup, together with `kotlin.test`. If your project uses a different version line or module, imports and test bootstrapping must match that stack.

Assume the test already has the `Customer` entity, repository in a scanned package, a suitable test database, Kotlin introspection support, and isolated fixtures. Constructors/accessors follow the model above. The snippet illustrates contracts and omits full project configuration.

```kotlin
import jakarta.persistence.EntityManager
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue
import org.junit.jupiter.api.Test
import org.springframework.beans.factory.annotation.Autowired
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest
import org.springframework.dao.EmptyResultDataAccessException

@DataJpaTest
class CustomerRepositoryMissingDataTest @Autowired constructor(
    private val repository: CustomerRepository,
    private val entityManager: EntityManager
) {

    @Test
    fun `nullable result is null when no customer matches`() {
        val result = repository.findNullableByTenantIdAndEmail(
            "missing-tenant", "missing@example.test"
        )

        assertNull(result)
    }

    @Test
    fun `required result fails when no customer matches`() {
        assertFailsWith<EmptyResultDataAccessException> {
            repository.getRequiredByTenantIdAndEmail(
                "missing-tenant", "missing@example.test"
            )
        }
    }

    @Test
    fun `existing customer can have a null nickname`() {
        val saved = repository.saveAndFlush(
            Customer(
                tenantId = "tenant-a",
                email = "present@example.test",
                nickname = null
            )
        )
        val expectedId = assertNotNull(saved.id)
        entityManager.clear()

        val result = assertNotNull(
            repository.findNullableByTenantIdAndEmail(
                "tenant-a", "present@example.test"
            )
        )

        assertEquals(expectedId, result.id)
        assertNull(result.nickname)
    }

    @Test
    fun `multi result query returns an empty list`() {
        val result = repository.findAllByTenantId("missing-tenant")

        assertTrue(result.isEmpty())
    }
}
```

In the null-property test, `saveAndFlush` pushes changes through flush, then clears the persistence context before reading back. This tests the real read/mapping path rather than observing the object the test just created and still holds in context.

Do not treat `clear` as a blanket rule for every test or every store. It has a specific purpose in this JPA check after data has been flushed.

### An Assertion That Easily Produces False Passes

```kotlin
assertNull(result?.nickname)
```

If `result` is null due to a broken query or missing fixture, the expression still evaluates to null and the assertion passes. Therefore, the test must establish that the entity exists first:

```kotlin
val customer = assertNotNull(result)
assertNull(customer.nickname)
```

This is the difference between testing “no entity” and testing “entity with a missing property”.

## 10. Testing Null Input from a Java Boundary

Kotlin forbids directly passing null into a non-null `String` parameter in normal calls. However, a repository can be called from Java or a boundary outside the Kotlin compiler's control.

Do not write a Kotlin test like the following to prove the repository rejects null:

```kotlin
// Error may occur right at the cast, before the repository is called.
val invalid = null as String
```

Such a test does not exercise repository infrastructure. Likewise, `null!!` only proves a Kotlin expression throws before the call.

You can test through a Java caller in the same test context. Example Java test snippet, assuming `repository` is a real bean with Kotlin nullability support enabled:

```java
assertThrows(IllegalArgumentException.class, () ->
    repository.findNullableByTenantIdAndEmail("tenant-a", null)
);
```

The goal is a real call passing through the repository proxy. If the test uses reflection, exceptions may be wrapped; inspect the root cause rather than confusing a reflection wrapper with the repository contract.

Do not check only the exception name: also ensure no intermediate call or cast threw before the repository was reached.

## 11. Separating Contract, Mapping, and Business Tests

Three test groups answer different questions:

| Group | Example | Evidence provided |
| --- | --- | --- |
| Repository contract | Missing entity returns null on nullable return, throws on required return | Repository infrastructure enforces result contracts properly |
| Mapping / store | Reading back a null nickname after flush/clear | Stored data and object materialization match the mapping |
| Service business logic | Missing customer translates into a specific business error | Application policy is correct |

A mock returning null is helpful to test service branches, yet it does not prove Spring Data returns null or throws in a real query. Conversely, a repository test does not prove controllers translate errors into the response required by product specs.

For tenant-scoped conditions, include fixtures with the same email in another tenant to ensure missing data in the target tenant is not satisfied by an out-of-scope entity.

When a project uses Query by Example, projections, or fragments, test the exact query path used. For example, null-ignoring rules in an ExampleMatcher setup do not automatically carry over to equality derived queries.

## 12. Coroutines and Reactive: Emptiness Must Be Observed Properly

### 12.1. Coroutine Repositories

If a module supports coroutine repositories, one shape can be:

```kotlin
import kotlinx.coroutines.flow.Flow
import org.springframework.data.repository.kotlin.CoroutineCrudRepository

interface CoroutineCustomerRepository : CoroutineCrudRepository<Customer, Long> {

    suspend fun findByTenantIdAndEmail(
        tenantId: String,
        email: String
    ): Customer?

    fun findAllByTenantId(tenantId: String): Flow<Customer>
}
```

This is a repository for a module with corresponding support, not a way to turn synchronous JPA non-blocking by adding `suspend` or `Flow`.

A suspend function returning nullable must be invoked inside an appropriate coroutine test environment and asserted on its actual value. A `Flow` with zero elements must be collected to confirm no items and completion per contract; merely creating the Flow object does not prove the query ran.

### 12.2. Reactor from Kotlin

If using a Reactor module, distinguish:

```text
Mono<Customer> completes with no element
Mono<Boolean> emits false
Mono<Long> emits 0
Mono<Void> completes
```

They do not mean the same thing. A non-null publisher can still be empty; annotations or Kotlin types on the publisher itself do not force it to emit an entity.

Tests must subscribe and observe values/signals, such as with suitable Reactor test utilities. Do not wrap only the line creating the publisher in a `try/catch` and conclude all errors have been checked.

### 12.3. Do Not Equate Two Execution Lifecycles

Nullable returns on synchronous repositories, results from suspend functions, and empty signals from publishers can all express missing entities, yet how they are triggered and verified differs.

Nor should you add `!!`, `block()`, or a detached subscription as a blanket fix for all missing data. Preserve the contract of the stack in use and the application's execution boundary.

## 13. Empty Data Is Not an Infrastructure or Query Error

A policy like the following easily hides failures:

```kotlin
fun findCustomer(tenantId: String, email: String): Customer? =
    try {
        repository.findNullableByTenantIdAndEmail(tenantId, email)
    } catch (exception: Exception) {
        null
    }
```

Connection loss, invalid queries, conversion failures, and mapping violations can all be turned into null. Callers assume no customer exists when the system failed to execute the search successfully.

Handle missing entities through the chosen nullable/optional contract. Only translate errors where the domain has an explicit policy, preserving the distinction between “no data” and “unable to read data”.

Likewise, do not turn every collection error into `emptyList()` or every flow error into an empty source to make tests pass. A connection-loss test must verify the error path the application actually intends to preserve.

## 14. Common Mistakes When Testing Kotlin Nullability

| Symptom | Possible cause | Adjustment |
| --- | --- | --- |
| Null nickname test passes even when fixture is not found | Using `result?.nickname` in a single assertion | Assert entity exists first |
| “Repository rejects null” test never reached repository | Using `null as String` or `!!` before the call | Test through a Java caller or proper real boundary |
| Valid Kotlin source, yet runtime contract differs from expectation | Missing introspection support, proxy, or proper config | Check dependencies, metadata, and call path |
| Not found, yet expected exception does not appear | Nullable signature or calling another wrapper API | Read exact return type and implementation/query source |
| Null parameter returns customers without a nickname | JPA equality used an IS NULL condition | Do not treat nullable as skipping the predicate |
| Mapping fails, yet service returns null | Catching all exceptions as missing data | Preserve error paths and separate mapping tests |
| Test inspects only the newly saved object | Persistence context still holds initial state | When verifying round-trip, flush and re-read appropriately |
| Reactive test does not observe results | Did not subscribe or collect | Consume using the stack's testing utilities |
| New entity with null id treated as broken | Confusing stages before and after store assigns id | Document lifecycle clearly and check after appropriate save step |

## 15. Analysis Exercises

### Exercise 1: Two Different Kinds of Null

A test writes:

```kotlin
val result = repository.findNullableByTenantIdAndEmail(tenantId, email)
assertNull(result?.nickname)
```

The actual requirement is to prove the customer exists without a nickname.

**Analysis:** The current assertion passes even when no customer exists. Call `assertNotNull(result)` before asserting the property, and verify the entity's identifier or email to ensure the right fixture was loaded.

### Exercise 2: Changing Return Type

A method changes from `Customer?` to `Customer`, yet callers still use `if (result == null)` to handle missing entities.

**Analysis:** The new contract no longer uses null to express missing data. With a properly configured checking repository, an error can occur before callers ever receive `result`. Decide clearly between a nullable return and a required return, then update tests and service policies accordingly.

### Exercise 3: Does Null Nickname Fetch All Customers?

A JPA derived query accepts `nickname: String?`; the author passes null to ask for no nickname filtering.

**Analysis:** In the equality example, null can become `IS NULL`. You need a method without nickname filtering or an optional-predicate mechanism expressing the true intent. Tests should include both customers with and without nicknames to catch the mistake.

### Exercise 4: Testing the Constructor Does Not Prove Mapping

A test creates `CustomerSummary()` with a default display name and concludes missing data in the store will always be replaced with that default.

**Analysis:** The test only proves direct constructor invocation. Test actual mapping with missing or null fields according to your store, projection, and module constructor rules.

### Exercise 5: What Do Mocks and Integration Tests Verify?

A service test configures a mock to return null and asserts `CustomerNotFoundException` is thrown.

**Analysis:** That is good evidence for the service policy on that branch, yet it does not prove nullable queries or Kotlin metadata are handled properly by Spring Data. Add a real repository test if the application depends on that runtime contract.

## 16. Key Takeaways

- Kotlin nullable types help declare missing values, while the compiler, repository proxy, and mapping/store hold distinct responsibilities.
- No entity, null field, empty collection, empty publisher, and query failure are separate cases needing separate fixtures and assertions.
- During Java interop, inspect nullability metadata, wrappers like Optional, and version-specific settings; platform types are not non-null guarantees.
- Tests for null input must actually cross the boundary under test, not fail early from a cast or `!!` inside the test itself.
- To test a missing field, prove the entity exists first; to test reactive/coroutines, observe actual execution paths.
- Query capabilities, null parameters, projections, auditing, and transactions remain module-dependent; Kotlin types do not automatically unify every store.
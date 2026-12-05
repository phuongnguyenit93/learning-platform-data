# Null Constraints on Parameters and Return Types

A repository call may receive `null`, find no record, return an empty collection, or return an object whose property is `null`. These are distinct situations. Collapsing them into a single notion of “no data” makes method signatures ambiguous.

In the **Null and nullability** chapter of the `SPRING_DATA_COMMONS` module, this lesson explains how to declare and apply null constraints at the repository boundary: which values are valid as input, which results are valid as output, when to use `Optional`, and why annotations do not automatically dictate each store's query semantics.

## 1. Nullability Is Part of the Method Contract

Consider the Java signature:

```java
Customer findByEmail(String email);
```

Looking only at ordinary Java reference types, you cannot yet answer with certainty:

- Is the caller allowed to pass `null` for `email`?
- If there is no data, does the method return `null` or throw an exception?
- When a result is returned, is `Customer` itself guaranteed to be non-`null`?

Nullability supplies those answers. It is distinct from whether the query is valid, whether data is unique, or whether the database allows storing null values.

| Situation | The right question to ask |
| --- | --- |
| Argument `email` is `null` | Does the input contract permit it? |
| Query finds no record | How does the output contract represent absence? |
| Returns `Customer` with `customer.getEmail() == null` | Does the email property have its own contract? |
| Query returns `List<Customer>` with zero elements | Is an empty collection a valid result? |
| An element in the collection is `null` | Does the element contract allow null? |
| Email column in the store is NULL or missing | How do the store's query and mapping interpret it? |

One constraint placed on a method does not automatically replace all the other contracts.

## 2. Identify the Annotation Model Before Reading Examples

Different Spring generations may use different null-safety annotation models. Do not mix imports simply because the annotations share the name `Nullable`.

This lesson uses two clear scopes:

| Scope | Illustrative annotations | Usage in this lesson |
| --- | --- | --- |
| Familiar Spring model in Spring Data 3.x | `org.springframework.lang.NonNullApi`, `Nullable` | Concrete repository and runtime validation examples |
| JSpecify model in supporting stacks | `org.jspecify.annotations.NullMarked`, `Nullable` | Distinguishing nullability of references and generic elements |

Conclusions about runtime validation in the Spring examples apply to configurations supporting that model. When a project uses a different model, verify recognition by the exact versions of Spring Data, Spring Framework, and analysis tools.

Annotations describe a contract; the degree of enforcement also depends on tooling and infrastructure. Swapping an import from Spring to JSpecify is not proof that all runtime behavior remains unchanged automatically.

## 3. Setting a Non-Null Package Default Under the Spring Model

With the Spring model above, a package can declare a non-null default with the following `package-info.java` content:

```java
@NonNullApi
package com.example.customer;

import org.springframework.lang.NonNullApi;
```

This is a configuration snippet for illustration, not an extra file created for the lesson.

This default applies to parameters and return values within the package scope governed by the annotation. A position marked `@Nullable` permits the corresponding exception.

### 3.1. Subpackages Must Be Considered Separately

`com.example.customer` and `com.example.customer.query` are distinct Java packages. Do not assume an annotation on a parent package applies recursively to every subpackage.

When a repository lives in a subpackage, verify the default on that exact package according to the annotation model in use.

### 3.2. Non-Null Default Does Not Mean Data Always Exists

A single result declared non-null states that the method must not complete normally by returning `null`.

If a query yields no data, the infrastructure may have to report a contract violation instead of returning `null`. A non-null default does not create an extra record, fabricate an empty entity, or automatically pick a different result.

## 4. One Repository with Four Distinct Contracts

Assume a `Customer` domain type with properties `id`, `email`, and `active`. For methods returning at most one entity by email, assume data and conditions ensure appropriate cardinality; nullability does not substitute for uniqueness.

Repository in a package already annotated with `@NonNullApi`:

```java
package com.example.customer;

import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.Repository;
import org.springframework.lang.Nullable;

interface CustomerRepository extends Repository<Customer, Long> {

    Customer getByEmail(String email);

    @Nullable
    Customer findNullableByEmail(@Nullable String email);

    Optional<Customer> findOptionalByEmail(String email);

    List<Customer> findByActiveTrue();
}
```

The example assumes the store module supports the corresponding derived queries and return types. Descriptive words like `Nullable` and `Optional` in the subject help readers tell methods apart; it is the annotations, return types, and configuration that declare the nullability contract—those words do not themselves become null-safety keywords.

### 4.1. getByEmail: Required Input, Required Result

```java
Customer getByEmail(String email);
```

With the package default enabled:

- `email` must not be `null`.
- The method result must not be `null`.

In the corresponding Spring Data runtime validation model, passing `null` can be rejected with `IllegalArgumentException`; finding no result for a required single query can lead to `EmptyResultDataAccessException`.

These exceptions express two distinct errors: an invalid argument and an absent result violating the contract. Do not catch them together and interpret all of them as “the database has no data”.

### 4.2. findNullableByEmail: Permitting Null at Two Independent Positions

```java
@Nullable
Customer findNullableByEmail(@Nullable String email);
```

The two annotations have two separate meanings:

| Position | Meaning |
| --- | --- |
| On the method | The return value may be `null` |
| On the parameter | Callers are permitted to pass `null` for that parameter under the nullability contract |

If you only want a nullable result while keeping the parameter required, annotate only the return position. If you only want a nullable parameter while keeping the result required, do not mark the return nullable.

Permitting a `null` input does not mean the query must ignore the email condition. Condition semantics are analyzed in a later section.

### 4.3. findOptionalByEmail: Non-Null Wrapper for a Potentially Absent Result

```java
Optional<Customer> findOptionalByEmail(String email);
```

`email` remains required. The `Optional` wrapper represents a result that may or may not exist:

```text
Matching result exists   -> Optional containing Customer
No result                -> Optional.empty()
Null email argument      -> invalid input under this contract
```

`Optional.empty()` is not a way to legitimize an invalid argument. A method returning `Optional` can still reject `null` on input.

### 4.4. findByActiveTrue: Empty Differs from Null

```java
List<Customer> findByActiveTrue();
```

Under the Spring Data repository collection result contract, having no elements is represented by an empty collection rather than returning `null`.

Callers can process the list as a normal collection without adding a branch just to distinguish “no list” from “a list with no elements”. This does not automatically guarantee that every property of each entity is non-`null`.

## 5. Behavior Matrix at the Repository Boundary

The following table applies to the example repository under the Spring model with runtime validation enabled; assuming queries run normally without result-count errors:

| Call / scenario | Expected behavior |
| --- | --- |
| `getByEmail(null)` | Rejects the null argument per the non-null contract |
| `getByEmail(email)` with no record | Reports an absent result violating the non-null contract |
| `findNullableByEmail(null)` | Passes parameter null constraints; query determines semantics |
| `findNullableByEmail(email)` with no record | May return `null` |
| `findOptionalByEmail(null)` | Argument is still rejected |
| `findOptionalByEmail(email)` with no record | `Optional.empty()` |
| `findByActiveTrue()` with no record | Empty collection |

If a query returns multiple rows for a method accepting only one result, that is a separate cardinality issue. `@Nullable` and `Optional` do not tell the framework to pick the first row automatically.

If runtime validation is disabled or unsupported, do not assume the presence of an annotation alone guarantees every call is intercepted at the proxy. Preconditions checked by implementations themselves remain another layer of contract that must be upheld.

## 6. Allowing Null on a Parameter Does Not Decide Query Meaning

A nullable annotation states that `null` is accepted at that position. It does not automatically choose among the following meanings:

```text
Find records with null email
Skip the email condition altogether
Find no records
Use a default value
```

You must design the query semantics separately and make them explicit to callers.

### 6.1. JPA Derived Query with Equality Condition

An example specific to Spring Data JPA, still using the Spring annotation model:

```java
List<Customer> findByEmail(@Nullable String email);
```

With a simple JPA equality derived query, passing `null` can be interpreted as a condition checking that the email property is null, rather than binding as an ordinary value equality comparison.

Therefore, if three customers have no email, the query can return three results. Using a collection in the example helps express that count; changing it to a single nullable result does not magically make the data unique.

This is a query rule of the JPA module in the stated scenario, not a universal consequence of `@Nullable` across all stores and operators.

### 6.2. Declared Query with Equals Does Not Automatically Become IS NULL

JPA example:

```java
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.lang.Nullable;

@Query("select c from Customer c where c.email = :email")
List<Customer> findDeclaredByEmail(
    @Param("email") @Nullable String email
);
```

This method lives in a `Customer` JPA repository. Under standard JPQL/SQL semantics, binding null into an `=` comparison is not equivalent to an `IS NULL` condition to find all rows with a null email.

Do not take derived query behavior as proof that a declared query with `= :email` is rewritten in the same way.

### 6.3. If Null Means Skip the Filter, Express It in the Query

An explicit way to express this in JPQL:

```java
@Query("""
    select c from Customer c
    where (:email is null or c.email = :email)
    """)
List<Customer> searchWithOptionalEmail(
    @Param("email") @Nullable String email
);
```

Here, the expression `:email is null or ...` itself defines that null causes the email condition to stop restricting results. The annotation permits callers to pass that value; it does not generate the expression for them.

This is an example of semantics, not a claim that a query with many optional `OR` conditions is the right performance choice for every dataset. Dynamic criteria APIs or custom repository fragments may be more suitable depending on the store and complexity.

### 6.4. Each Data Store Type Has Its Own Rules

A document store may distinguish missing fields from fields with a null value differently from SQL columns. Query by Example also has its own matcher and null-property handling rules within its supported scope.

Do not assume that marking a parameter nullable makes every store treat “missing field”, “null field”, and “skip criterion” identically. Those concepts belong to the query/mapping contract and must be determined separately.

## 7. CRUD Preconditions and Control Parameters Must Still Be Preserved

Nullability annotations do not erase preconditions already declared by the API.

### 7.1. findById Takes a Valid Identifier, Not Null to Represent Absence

With `CrudRepository<Customer, Long>`:

```java
repository.findById(101L);  // valid identifier, entity may not exist
repository.findById(null); // violates the precondition of the CRUD contract
```

`findById` returns `Optional` to represent failing to find an entity for a valid identifier. It does not accept null as a way of asking for `Optional.empty()`.

Standard CRUD methods declare identifiers as non-null, and implementations may verify this themselves. Do not redeclare a method with `@Nullable` on the parameter and assume that makes `findById(null)` a valid operation.

### 7.2. An Input Container and Its Elements Have Separate Contracts

APIs such as `findAllById` require the input iterable to be non-null and not contain null identifiers. Distinguish:

```text
Null Iterable
Empty Iterable
Iterable containing null elements
Iterable containing only valid identifiers
```

These are four distinct states. A non-null annotation on the container parameter does not itself prove every element inside has been checked, yet the API's specific precondition must still be obeyed.

For custom methods taking a collection, declare both whether an empty set and null elements are accepted. Do not leave callers inferring that from an annotation on the collection reference.

### 7.3. Use Control Substitute Values Already Provided by the API

For repository APIs requiring a non-null `Pageable` or `Sort`, use the appropriate value when no pagination/sorting is requested:

```java
Pageable.unpaged();
Sort.unsorted();
```

These values express intent within the Commons contract. Passing null is not a general substitute for “no pagination” or “no sorting”, even if a specific implementation fragment happens not to reject it immediately.

## 8. Null on Results, Properties, and Scalars Must Be Separated

### 8.1. A Non-Null Entity Can Still Contain Nullable Properties

A method returning non-null `Customer` only guarantees the result reference under the method contract. It does not mean every getter on the entity returns a non-null value.

For example:

```java
Customer customer = repository.getByEmail("an@example.test");
```

The `customer` result and individual values like `customer.getDisplayName()` must be evaluated under separate contracts if the model has a `displayName` property.

Do not use the non-null default of the repository's package to infer the nullability of every property in a different entity package.

### 8.2. Projections Declare Separate Accessor Contracts

A projection can express a property permitted to be missing:

```java
interface CustomerEmailView {
    Long getId();

    @Nullable
    String getEmail();
}
```

If the store and projection mechanism support the corresponding wrapper, another option is an accessor returning `Optional<String>`.

Keep in mind: a present projection and an absent value inside the projection are two distinct states. An annotation on an accessor is also not a guarantee that the runtime infrastructure will automatically traverse and deeply check every property of every returned object.

### 8.3. A Nullable Scalar Is Not the Same as Zero Count

A count query can return `0` when there is no data. An aggregate query such as SUM or MAX can return null when there are no matching input values, depending on the store's query semantics.

Therefore, a primitive like `long` fits when the query guarantees returning a valid numeric value; it cannot represent a null result. For scalars that may be missing, choose a boxed type, `Optional`, or a default value explicitly defined in both business logic and query.

An `Optional<String>` result selecting one nullable property may not distinguish “no row” from “row exists, property is null”. If you need that distinction, return a structure carrying additional row information, such as a DTO containing the identifier alongside that property.

### 8.4. Do Not Return Null Instead of Optional or an Empty Collection

In application code written around repositories, preserve the chosen contract:

```java
Optional<Customer> lookup(String email) {
    return repository.findOptionalByEmail(email);
}
```

Do not replace the absent case with `return null` in a method declared to return `Optional`. Likewise, an adapter or custom fragment must maintain a consistent collection contract rather than forcing callers to handle an undeclared null state.

The runtime may have wrapping or conversion mechanisms, but that is no reason to write an implementation that intentionally violates its public contract and hope it gets fixed automatically.

## 9. Generic Nullability and Limits of Deep Checking

Traditional declaration-site Spring annotations must be distinguished from JSpecify type-use annotations. A constraint on a reference does not automatically express all constraints inside a generic type.

Within a JSpecify scope marked `@NullMarked`, you can distinguish:

| Illustrative type | Type contract meaning |
| --- | --- |
| `List<String>` | Non-null list with non-null String elements |
| `@Nullable List<String>` | List reference may be null; elements if present remain non-null |
| `List<@Nullable String>` | Non-null list; elements may be null |

This table illustrates type-use meaning in a Java API. It does not encourage declaring repository queries that return nullable lists, because repository collection contracts normally use empty collections.

Example JSpecify package scope:

```java
@org.jspecify.annotations.NullMarked
package com.example.customer;
```

If `@Nullable` is used in this section's generic examples, the corresponding import is `org.jspecify.annotations.Nullable`, different from the Spring import used in earlier sections.

The types in the table help checkers understand intent. They do not generate a runtime loop checking every element. Runtime validation at a method boundary may check only parameter references and result references; the depth of checking must be determined by the actual tooling and implementation.

When migrating annotation models, review package defaults, imports, generic type-use sites, and runtime support. Do not swap annotations by name while ignoring semantic changes.

## 10. Distinguishing Enforcement Layers

| Layer | Responsibility | What it does not guarantee by itself |
| --- | --- | --- |
| Static analysis / IDE tools | Detect paths that could pass null into non-null positions | Blocking all null data from appearing at runtime |
| Repository runtime validation | Check nullability contracts recognized by the infrastructure | Deeply validating every property and element |
| API implementation | Check specific preconditions, such as non-null ID | Generating all checks solely from Java signatures |
| Method validation with Bean Validation | Validate constraints when configured and invoked via the right mechanism | Running automatically on every call just because `@NotNull` is present |
| Actual store mapping and constraints | Protect validity of persisted data | Checking all search parameters at the repository boundary |

`jakarta.validation.constraints.NotNull` and null-safety annotations like Spring `@Nullable` serve different mechanisms. Method validation requires the proper infrastructure, configuration, and invocation path; do not treat `@NotNull` as an alternate way of writing Spring Data's package default.

Similarly, mapping metadata such as `@Column(nullable = false)` does not prove the current database already has that exact constraint, nor does it replace declaring the null contract of repository parameters.

A clear API coordinates the necessary layers without assigning one annotation the responsibility of every layer.

## 11. Inheritance Contracts and Runtime Call Paths

### 11.1. Redeclaring a Method Does Not Rewrite the Base Contract

When extending a repository or a business interface, keep nullability compatible with the declared contract.

By substitution principles:

- An implementation should not force callers to obey stricter input constraints than the base contract callers are allowed to rely on.
- A result already promised non-null should not be silently relaxed to nullable by an implementation.

Null-safety tools may warn on incompatible declarations. A sub-interface's package default is not a license to alter CRUD preconditions or an already-published interface contract.

For `findById`, the non-null ID precondition must still be preserved. For a custom query allowing null email, keep that meaning consistent if passed through multiple interfaces and adapters.

### 11.2. Annotations and Routing Through the Right Infrastructure Are Two Different Things

Repository runtime validation is tied to how the repository infrastructure intercepts calls. Calling through a managed repository proxy and calling a self-instantiated implementation object directly are not equivalent situations.

Similarly, method validation using another proxy mechanism has its own application path. If an expected check does not run, inspect configuration, the target object invoked, and the call path rather than only looking at annotations in source code.

### 11.3. Do Not Turn Contract Errors into Normal Empty Results

Do not catch every `IllegalArgumentException` and return `Optional.empty()` to callers. That can make invalid input look like a valid query with no data.

Nor should you catch every query failure and return an empty collection. Timeouts, mapping errors, and cardinality violations are not alternate representations of “no results”.

Clear null contracts help preserve the differences between situations instead of collapsing everything to an empty value.

## 12. Designing Service Boundaries Consistent with Repositories

The service layer typically decides whether having no result is a normal situation or a business error.

Example service method snippet:

```java
Customer requireCustomerByEmail(String email) {
    if (email == null) {
        throw new IllegalArgumentException("email must have a value");
    }

    return repository.findOptionalByEmail(email)
        .orElseThrow(() -> new java.util.NoSuchElementException(
            "Customer not found by email"
        ));
}
```

This snippet assumes `repository` is a dependency of the service and has the method declared earlier. The service separates two decisions:

```text
Null input     -> reject input
Valid input but no data -> handle absence per business logic
```

An application may use a custom domain exception instead of `NoSuchElementException`. What matters is making the decision point and result semantics explicit, rather than letting an arbitrary return type choice dictate behavior.

### 12.1. When Absence Is Normal, Keep the Appropriate Wrapper

A lookup feature can declare `Optional<Customer>` or translate to another application result capable of expressing not found.

A listing feature typically uses an empty collection. Do not add `Optional<List<Customer>>` just to re-express the same zero-element list state unless the domain has an extra distinct state to differentiate.

### 12.2. Non-Null Does Not Mean Business-Valid Data

The strings `""` and `"   "` differ from `null`. A non-null annotation does not automatically validate email format, non-blank strings, or length limits.

If such requirements exist, use validation or appropriate business logic. Nullability is only one part of the input contract and does not replace all other constraints.

Likewise, a non-null ID does not prove the entity exists; a non-null collection does not prove it has elements.

## 13. Kotlin and Reactive: Different Representations, Same Contract Questions

### 13.1. Kotlin Expresses Nullability in the Type System

Example of Kotlin type meaning:

```kotlin
fun findByEmail(email: String): Customer?
```

A non-null parameter and a nullable result are two independent choices. Changing the parameter to `String?` is what allows null under that position's Kotlin contract.

The Kotlin compiler helps catch many errors on Kotlin callers, while Java interop and runtime metadata recognition still depend on annotations, dependencies, and stack version. In Spring Data configurations that use Kotlin reflection for nullability checks, the corresponding reflection support must be present; do not treat source-level types as proof that every Java call path is checked at runtime.

### 13.2. Reactive Represents Absence with a Completion Signal Without Elements

In Reactor-based APIs, a single query may return `Mono<Customer>`. Not finding data is normally represented by `Mono.empty()` per the query contract, not by returning a null `Mono` reference or emitting a null value.

A multi-element stream can complete without emitting any elements. That differs from a null repository parameter and differs from an emitted object having nullable properties.

Reactive wrappers must be supported by the module; do not infer from synchronous `Optional` examples that all validation and error emission happen at the same point in a reactive pipeline.

## 14. Practical Scenarios for Contract Verification

With the Spring model from earlier sections, place the repository in the properly annotated package with data that distinguishes these scenarios:

| Scenario | What to verify |
| --- | --- |
| Calling a method with a non-null parameter using null | Rejected per the active enforcement mechanism |
| Single query returning non-null with no record | Reports required-result violation; does not fabricate an empty entity |
| Single query returning nullable with no record | Returns null per the contract |
| Query returning Optional with no record | Empty wrapper, not a null wrapper reference |
| Collection query with no record | Empty collection |
| Nullable parameter receiving null in a JPA equality derived query | Queries using null semantics supported by JPA query creation |
| Nullable parameter receiving null in a `= :email` query | Does not automatically behave like a derived query |
| Nullable parameter receiving null in an optional `OR` query | Filter-skipping behavior comes from the written query expression |
| Single query encountering multiple rows | Cardinality error is not hidden by `@Nullable` or `Optional` |
| `findById(null)` | Still violates the CRUD precondition |
| Non-null entity result with nullable property | Distinguishes result reference constraints from property constraints |

These are practical design scenarios, not results of a test suite executed within this article. When implementing them, identify the corresponding module, annotation version, data, proxy mechanism, and validation configuration.

A test that only calls methods with matching data does not sufficiently verify nullability. You must exercise null inputs, absent results, and cardinality violations, as these three cases traverse different contract branches.

For generic elements, do not assume the runtime performs deep validation just because a checker can describe `List<@Nullable String>` or `List<String>`. If content validation is required, specify the concrete enforcement mechanism.

## 15. Diagnosing Unexpected Behavior

| Symptom | What to check |
| --- | --- |
| Passing null is not blocked as expected | Version support for annotations, exact package default, and proxy call path |
| Query has no data and throws an exception instead of returning null | Whether return is declared non-null and runtime validation is enabled |
| Method returning Optional still rejects null input | Parameter contract is independent of result-absence contract |
| Marked Nullable yet query does not skip filter | Annotations do not define condition semantics |
| Collection is present, but getter on element returns null | Element/property contract differs from container contract |
| Null ID still fails despite redeclaring method as nullable | CRUD preconditions are not overridden by arbitrary annotations |
| Same-named annotation behaves differently | Check exact import and annotation model |
| Moving packages loses the default | Each package must be inspected for its own annotation scope |

When reading an exception, identify whether the failure occurred during parameter checking, query execution, result checking, or mapping. Do not rely solely on seeing the word “null” in a message to conclude everything is one kind of error.

If using a new annotation model or migrating from an old one, verify both static tool recognition and runtime support. The two mechanisms complement each other but are not identical.

## 16. Check Your Understanding

1. Does a method returning `Optional<Customer>` automatically allow null parameters?
2. How does `@Nullable` on a parameter differ from `@Nullable` on a return value?
3. Why does an empty collection differ from a null collection reference?
4. In the JPA example, why can an equality derived query and a declared `= :email` query handle null differently?
5. Why is `findById(null)` not a normal search with no results?
6. Does a non-null `Customer` guarantee that every property is non-null?
7. How does `@Nullable List<String>` differ from `List<@Nullable String>` in the corresponding JSpecify scope?
8. Which layers do null-safety annotations, Bean Validation, and actual store constraints check?

For each repository method, declare **valid input values**, **how absent results are represented**, and **query semantics when null is accepted** separately. Then choose the annotations and checking mechanisms actually supported by your stack so callers can rely on a consistent contract across each data store type.
# @NonNullApi, @NonNull, and @Nullable in Spring Data 3.x

A Java method returning `Customer` does not specify what happens when a query yields no result: return `null`, throw an error, or require the caller to use another wrapper. Similarly, a `String email` parameter does not indicate whether `email` is allowed to be `null`. In Spring Data 3.x, Spring's nullability annotations help declare that contract so analysis tools and the repository infrastructure understand it clearly.

This lesson belongs to the **Null and nullability** chapter of **SPRING_DATA_COMMONS**, focusing on `org.springframework.lang.NonNullApi`, `NonNull`, and `Nullable` in the 3.x version line. You must distinguish the Java contract, repository proxy checks, store query semantics, and data constraints; they are related but do not replace one another.

## 1. Version Scope and Annotation Package

The three annotations in this lesson are imported from:

```java
import org.springframework.lang.NonNullApi;
import org.springframework.lang.NonNull;
import org.springframework.lang.Nullable;
```

This is Spring's annotation set used to describe nullability in the context of Spring Data 3.x. The examples do not mix annotations from another nullness system or assume guidance from a different major version applies unchanged to 3.x.

These annotations carry JSR-305-based metadata so many tools can understand their nullability semantics. That does not mean the Java compiler itself automatically turns every call passing `null` into a compilation error.

When reading a project, identify the full package imports. Two annotations sharing the short name `Nullable` are not necessarily treated identically by the tooling or infrastructure in use.

## 2. Role of Each Annotation

| Annotation | Usage location in this lesson | Primary meaning |
| --- | --- | --- |
| `@NonNullApi` | Package, typically via `package-info.java` | Sets a non-null default for return values and parameters of methods in the package |
| `@NonNull` | Specific method or parameter | Declares a position must not be null |
| `@Nullable` | Specific method or parameter | Permits null at the marked position, overriding a non-null default |

Example reading a signature:

```java
@Nullable
Customer findCustomer(String email);
```

`@Nullable` placed on the method describes the **return value**. It does not automatically allow `email` to be null. Parameter nullability is a separate decision based on annotations on the parameter and the package default.

Conversely:

```java
Customer findCustomer(@Nullable String email);
```

Only the `email` parameter is marked to permit null. The return value must still be read according to the method's and package's own contract.

### Default Scope Does Not Cover Everything Inside an Object

`@NonNullApi` sets defaults for methods and parameters. It does not automatically set defaults for every entity field. Spring provides separate annotations such as `@NonNullFields` for a different default purpose; that is not an automatic side effect of `@NonNullApi`.

A non-null returned entity can still contain a null property if the mapping and property contract allow it. Null checking on the return value does not automatically check the entire entity graph.

## 3. Setting Defaults with package-info.java

Suppose a repository resides in package `com.example.customer.repository`. You can declare the default:

```java
@org.springframework.lang.NonNullApi
package com.example.customer.repository;
```

This is the content of `package-info.java` in that exact package. An illustrative source layout:

```text
com/example/customer/repository/
    package-info.java
    CustomerRepository.java
```

When this default is in effect:

- Method parameters without a `@Nullable` exception are treated as non-null.
- Return values without a `@Nullable` exception are treated as non-null.
- Wrappers such as `Optional` or collections must still be understood according to the repository's own result contract.

### Subpackages Do Not Automatically Inherit the Default

`com.example.customer.repository.internal` is a different Java package from `com.example.customer.repository`. Do not assume `package-info.java` in a parent package covers every subpackage like a directory tree.

If you move a repository to another package and forget to configure the corresponding default, the effective contract can change even though the method signatures stay nearly identical.

Annotations on a service package also do not automatically set defaults for a repository package. Always check the exact package where the repository interface is declared.

## 4. A Repository Illustrating the Full Set of Contracts

Assume domain `Customer` has the following properties:

| Java property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Identifier |
| `tenantId` | `String` | Organization scope |
| `email` | `String` | Customer email |
| `nickname` | `String` | Nickname that may not have been provided yet |

The query examples below use **Spring Data JPA 3.x**, with the entity and infrastructure properly mapped/configured. The repository is in a package annotated with `@NonNullApi` as shown above:

```java
package com.example.customer.repository;

import java.util.List;
import java.util.Optional;
import org.springframework.data.repository.Repository;
import org.springframework.lang.NonNull;
import org.springframework.lang.Nullable;

public interface CustomerRepository extends Repository<Customer, Long> {

    Customer getByTenantIdAndEmail(String tenantId, String email);

    @Nullable
    Customer findNullableByTenantIdAndEmail(String tenantId, String email);

    Optional<Customer> findOptionalByTenantIdAndEmail(
            String tenantId, String email);

    List<Customer> findByTenantIdAndNickname(
            String tenantId, @Nullable String nickname);

    @NonNull
    Customer getExplicitByTenantIdAndEmail(
            @NonNull String tenantId, @NonNull String email);
}
```

`Nullable`, `Optional`, and `Explicit` before `By` are subject descriptors in these illustrative names; they are not filter conditions. All of the email lookup methods query by `tenantId` and `email` when derived from their names.

Distinct names allow comparing contracts without creating methods with duplicate signatures differing only in annotations or return type.

### 4.1. Returning a Required Entity

```java
Customer getByTenantIdAndEmail(String tenantId, String email);
```

In a package with a non-null default, both parameters must be non-null and the return value must also be non-null.

If a query method subjected to proxy nullability checking finishes with a single result containing no entity, Spring Data 3.x may throw `EmptyResultDataAccessException` instead of returning null for that non-null contract.

It is the nullability contract itself that matters. The word `get` in a method name is not a universal mechanism that turns every method into “must have data”. This example is a custom derived query, not a base JPA method with different semantics.

### 4.2. Permitting a Nullable Return Value

```java
@Nullable
Customer findNullableByTenantIdAndEmail(String tenantId, String email);
```

This method can return null when no entity exists. However, both parameters remain non-null due to the package default.

Callers must handle the result:

```java
Customer customer = repository.findNullableByTenantIdAndEmail(
        tenantId, email);

if (customer == null) {
    // Not-found branch per the application contract.
}
```

Do not immediately call `customer.getId()` without confirming the result exists. `@Nullable` clarifies the responsibility to handle null; it does not execute the business branch on the caller's behalf.

### 4.3. Expressing Missing Data with Optional

```java
Optional<Customer> findOptionalByTenantIdAndEmail(
        String tenantId, String email);
```

The return value is a non-null wrapper. Absence of an entity is expressed with `Optional.empty()`, consistent with the wrapper's non-null contract.

```java
Customer customer = repository
        .findOptionalByTenantIdAndEmail(tenantId, email)
        .orElseThrow(() -> new IllegalStateException("Customer not found"));
```

The exception thrown by `orElseThrow` here is an application-layer policy. It differs from an error caused by the proxy receiving a null result in violation of its contract.

### 4.4. Allowing a Single Parameter to Be Null

```java
List<Customer> findByTenantIdAndNickname(
        String tenantId, @Nullable String nickname);
```

`tenantId` remains required non-null. `nickname` is permitted to be null at the method boundary. The list result still follows the repository collection contract: when no entities match, an empty list is returned without needing null to represent missing data.

### 4.5. Explicit @NonNull in a Package Already Having a Default

```java
@NonNull
Customer getExplicitByTenantIdAndEmail(
        @NonNull String tenantId, @NonNull String email);
```

Within this package, explicit annotations restate the package default. They can help communicate intent at a specific API boundary, though they are not mandatory everywhere if the team has standardized on the package default.

`@NonNull` still carries contract meaning for supporting tools even when used individually. However, do not treat a single annotation as a switch that enables runtime checks for arbitrary methods across the application. For Spring Data 3.x query methods, the consistent checking configuration described here is enabling the default via `@NonNullApi` in the repository package.

## 5. What Is Checked at Runtime?

When Spring Data 3.x repository infrastructure applies configured nullability checks, the boundary works like this:

```text
Caller invokes repository proxy
             |
             v
Validate parameters against nullability contract
             |
             v
Execute corresponding method / query
             |
             v
Validate return value against nullability contract
             |
             v
Return result or report violation
```

Typical cases:

| Case | Expected outcome within repository checking scope |
| --- | --- |
| Passing null to a non-null parameter | May be rejected with `IllegalArgumentException` |
| Single-result query returns null under a non-null contract | May throw `EmptyResultDataAccessException` |
| Single-result query has `@Nullable` and finds nothing | Permitted to return null |
| Query returns `Optional` and finds nothing | Returns empty wrapper per query contract |
| Query returns list and finds nothing | Returns empty list per query contract |

Outer exceptions may be wrapped by another calling layer. When diagnosing, inspect the root cause and confirm whether the call actually went through the repository proxy.

### 5.1. Not an Application-Wide Runtime Checker

Putting `@NonNull` on an arbitrary Java method does not generate null-check code inside the method body. An instance created directly with `new`, a plain utility method, or a service without a corresponding validation mechanism will not be checked automatically by the repository proxy.

Even when an annotation is visible at runtime, an active component must read and enforce the contract. An annotation is not an `if` statement on its own.

### 5.2. Not Enabling the Default Does Not Mean Every Method Accepts Null

Many base CRUD methods already have their own contracts and checks—for example, `findById` requires a non-null id. Modules, providers, or implementations may also reject null independently of the annotations in this lesson.

Therefore, you cannot omit `@NonNullApi` and conclude every repository parameter is valid when null. The absence of an annotation default does not erase existing implementation contracts.

## 6. Annotations Do Not Decide Query Meaning for Null

`@Nullable` states that a null value is permitted at that Java position. It does not define what condition null turns into in the query.

For example, in **Spring Data JPA 3.x**, with a simple equality derived query:

```java
List<Customer> findByTenantIdAndNickname(
        String tenantId, @Nullable String nickname);
```

When the caller passes `nickname = null`, JPA query derivation can generate a null-property check corresponding semantically to:

```text
tenantId = passed tenantId
AND nickname IS NULL
```

Do not read `@Nullable` as “skip the nickname condition when null”. A query finding customers without a nickname differs from a query returning all customers regardless of nickname.

If the requirement is an optional filter, implement that semantics explicitly—such as with a declared query, Query by Example, Specification, or a query-building API supported by the module. There is no automatic, uniform null-skipping mechanism produced solely by this annotation.

Similarly, a declared JPQL/SQL string with a null placeholder can have different semantics from an equality derived query. Signature nullability does not rewrite arbitrary query expressions and does not resolve null-handling rules specific to SQL, documents, or search engines.

## 7. Container Nullability Differs from Inner Nullability

### 7.1. Optional

With `Optional<Customer>`, distinguish:

```text
Non-null wrapper, containing Customer
Non-null wrapper, empty
Null wrapper
```

The first two cases are normal usage. Repository design should avoid adding `@Nullable` onto a wrapper just to express “no entity”, since the wrapper already has a mechanism to express that.

`Optional` also does not guarantee uniqueness: if a query expects at most one result and the data has multiple matching rows, it can fail under the module's result-size contract.

### 7.2. Collection

```java
List<Customer> findByTenantId(String tenantId);
```

Under Spring Data's collection query contract, no matching entities yields an empty collection. The non-null default on the return value refers to the collection itself.

It does not prove that every property in every `Customer` is non-null. Nor does it turn a method annotation into a recursive check over every element of a collection produced by custom code.

The `org.springframework.lang.NonNull` and `Nullable` annotations in the 3.x scope of this lesson are not a complete type-use annotation set for arbitrarily annotating every generic position such as deeply nested elements. Distinguish an annotation on a method returning `List<Customer>` from a detailed nullness contract on every type argument.

### 7.3. Reactive Publisher

If a reactive module supports the signature:

```java
Mono<Customer> findByTenantIdAndEmail(String tenantId, String email);
```

a non-null `Mono` can still complete without emitting a `Customer`. Annotations on the return value do not turn an empty publisher into a “not found” error.

Reactor does not emit `onNext(null)` by contract; that is a characteristic of the reactive API, not an effect of `@NonNullApi` on an un-emitted element.

Do not infer reactive JPA capabilities from the `Mono` type. This example applies only to reactive modules that support the corresponding signature.

### 7.4. Primitives and Business-Empty Values

A `long` value cannot be null, yet it can equal `0`. A `boolean` can be false. A non-null `String` can still be empty or contain only whitespace.

Those values do not violate a “non-null” contract just because business rules reject them. Separate validation is required for rules like “greater than 0”, “valid email”, or “non-blank string”.

## 8. Distinguishing from Bean Validation and Database Constraints

| Mechanism | Target described / checked | What it does not replace on its own |
| --- | --- | --- |
| `org.springframework.lang.NonNullApi` / `NonNull` / `Nullable` | Java API nullability contract and metadata for tools/infrastructure that understand it | Full object validation, store constraints |
| Bean Validation, e.g. `jakarta.validation.constraints.NotNull` | Constraints when an appropriate validation mechanism is activated | Package-wide nullability defaults for all repository methods |
| Database `NOT NULL` constraint | Data permitted to be stored at the database layer | Return-value contract when a query finds no row |
| Mapping such as `@Column(nullable = false)` in JPA | Mapping metadata and potential schema generation participation depending on configuration | Guaranteeing the deployed schema has the constraint or that all Java calls are validated |

`@NonNullApi` does not generate a migration adding `NOT NULL`. Nor does it turn a query with no results into a fake entity to satisfy a constraint.

Conversely, an `email NOT NULL` column does not guarantee a lookup by email always finds a row to return. Null in a column value and null due to a missing entity are two different issues.

If an input DTO needs `@NotBlank`, validation must still be enabled properly at the application boundary. Do not use `@NonNull` as a default substitute for all business constraints.

## 9. Effects on Java Tools and Kotlin

### 9.1. Java Analysis Tools

IDEs or nullness analyzers that understand JSR-305 metadata can warn when passing a potentially null value into a non-null parameter, or when dereferencing an unchecked `@Nullable` result.

Strictness depends on the tool and build configuration. Project guidelines should not claim “Java will refuse to compile” if the project merely added annotations without configuring a corresponding analyzer.

Repository runtime checking and static analysis complement each other:

- Static analysis helps catch problematic calls before running.
- Repository checking helps catch violations at boundaries managed by the infrastructure.
- Neither proves every deep value inside an entity is valid in business terms.

### 9.2. Kotlin Calling Java APIs

Kotlin can use the nullability metadata of Spring annotations to understand Java signatures accurately instead of treating them only as uncertain platform types.

Within the JSR-305 annotation system considered here, compiler options such as `-Xjsr305=strict` affect how Kotlin treats those declarations. Align configuration across the project's Kotlin/Spring Data 3.x stack rather than assuming annotations always carry the same error/warning severity in every build.

Kotlin also has its own nullability and metadata for repositories written in Kotlin. That is an additional contract source; do not infer all Kotlin behavior solely from Java annotation placement in these examples.

When upgrading Spring major versions or changing annotation systems, re-evaluate imports, analysis tools, and compiler settings for the target version. This lesson stays within the 3.x scope and does not treat swapping imports as an automatic behavior upgrade.

## 10. Inheritance and Repository Extensions Must Preserve Contracts

Repositories commonly extend CRUD interfaces, add query methods, or use custom fragments. These extension paths do not turn annotations into a mechanism for arbitrarily changing semantics.

### 10.1. Do Not Relax Annotations to Contradict the Base Implementation

For example, a base method requires a non-null id. Redeclaring it with `@Nullable` does not make the implementation automatically support a null id if it already rejects that value.

Read the inherited method contract together with the implementation/module, rather than assuming a sub-interface annotation always overrides all runtime behavior.

### 10.2. Do Not Accidentally Tighten Requirements on Callers of a Parent Interface

If a parent API permits null on a parameter, a sub-interface or implementation should not silently require non-null while advertising itself as the same usage contract. Callers coded against the parent API can break.

Likewise, if a parent API promises a non-null return value, an implementation returning null breaks that promise. These rules are API design responsibilities, not merely ways to silence an IDE warning.

### 10.3. Do Not Assume All Method Annotations Are Automatically Inherited

How tools or frameworks combine annotations across interfaces, overrides, and packages depends on the actual mechanism. When changing packages, overriding methods, or adding fragments, keep the contract explicit and verify proxy call paths rather than assuming annotations are always copied automatically.

## 11. Common Mistakes

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Passing null still compiles in Java | Annotations do not trigger a standard Java compiler error by themselves | Check analysis tools and build configuration |
| Repository returns null even though a result was intended to be required | Missing default on the exact package or not going through the expected check mechanism | Check `package-info.java`, imports, and call path |
| Subpackage behaves differently from parent package | Package defaults do not automatically cover subpackages | Configure the exact package containing the repository |
| Marked return `@Nullable`, yet null argument still fails | Return and parameter are two separate positions | Check annotations on each parameter and the package default |
| Null parameter treated as “skip filter” | Confusing nullability with predicate semantics | Check derived query or store query string |
| Non-null entity still has null fields | Checking covers only container/entity at method boundary | Check mapping, property contracts, and data |
| Non-null Mono emits no entity | Confusing publisher with inner value | Handle empty signal per reactive contract |
| `@NonNull` does not catch blank strings | Contract only addresses null | Use appropriate business validation |
| Database has `NOT NULL`, yet query still finds no entity | Column constraint does not create matching rows | Handle missing results via explicit return contract |

## 12. Verifying Contracts During Integration

There is no need to write a mechanical test for every single annotation. Valuable tests are those that distinguish behaviors callers rely on.

For the example repository in a package with `@NonNullApi`, you can prepare:

| Case | Behavior to confirm |
| --- | --- |
| Exactly one customer for tenant/email | All three single-result forms return the matching customer |
| No customer, required non-null return | Call through proxy throws missing-result error per contract |
| No customer, `@Nullable` return | Receives null |
| No customer, `Optional` return | Receives `Optional.empty()` |
| Passing null to non-null tenant or email | Rejected by repository checking mechanism |
| Passing null to `@Nullable` nickname | Passes parameter check; query uses the chosen store semantics |
| No collection results | Receives an empty collection |
| Repository in a subpackage | Default configured properly on that package if needed |

If testing a query that can match multiple entities, add a dedicated case for cardinality. `@Nullable` does not mean “allowed to return multiple entities and pick one”; `Optional` does not resolve duplicate data either.

If using a mock repository to test a service, the mock can verify service policy, but it does not prove the nullability interceptor or store query semantics. To verify those mechanisms, go through the real infrastructure in integration tests.

## 13. Analysis Exercises

### Exercise 1: Reading Annotations by Position

In a package with `@NonNullApi`, does the following method permit passing a null email?

```java
@Nullable
Customer findNullableByTenantIdAndEmail(String tenantId, String email);
```

**Analysis:** No. The annotation on the method permits a null return; both parameters still follow the non-null default. If you truly want a parameter to accept null, declare the exception on that parameter itself and define the corresponding query semantics.

### Exercise 2: Why Does Optional.empty Not Violate NonNullApi?

A method returning `Optional<Customer>` finds no entity.

**Analysis:** The `Optional` wrapper itself still exists and is non-null. The missing entity lives in the wrapper's empty state, not in a null wrapper value.

### Exercise 3: Moving Packages Changes the Contract

A repository is moved from `com.example.customer.repository` to `com.example.customer.repository.internal`, while `package-info.java` remains only in the old package.

**Analysis:** A subpackage is a separate package and does not automatically inherit the default. Configure and verify the contract in the new package. Do not use directory path similarity to infer Java annotation scope.

### Exercise 4: What Does a Null Nickname Mean?

With the JPA equality derived query in this lesson, a caller passes null for the `@Nullable` nickname parameter expecting to receive all customers in the tenant.

**Analysis:** The annotation only permits null at the Java boundary. In the JPA equality case described, the condition can become `nickname IS NULL`, yielding customers without a nickname. To skip the filter, implement explicit optional-filter semantics.

### Exercise 5: Do Annotations Replace Migrations?

A team adds `@NonNullApi` to the repository package and assumes existing rows in the email column can no longer be null.

**Analysis:** Annotations do not modify the schema or legacy data, nor do they set field defaults on entities. Review mappings, migrations, constraints, and data cleanup processes according to actual requirements.

## 14. Key Takeaways

- Within the Spring Data 3.x scope of this lesson, use `org.springframework.lang.NonNullApi`, `NonNull`, and `Nullable` accurately.
- `@NonNullApi` sets a package-level default for returns and parameters; `@Nullable` creates an exception at a specific position, while `@NonNull` states an explicit requirement.
- Subpackages do not automatically inherit defaults, and return annotations do not automatically apply to parameters or to all fields/generics inside the result.
- Repository proxy checks, static analysis tools, business validation, and database constraints are distinct layers.
- Empty Optional, empty collection, empty publisher, and null entity have distinct contracts; do not lump them together under a single “nullable” label.
- Permitting null on a parameter does not mean skipping the predicate; query semantics still depend on the module and query type in use.
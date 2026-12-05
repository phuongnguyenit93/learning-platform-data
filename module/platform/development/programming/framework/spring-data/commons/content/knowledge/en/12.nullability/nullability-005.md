# JSpecify with `@NullMarked`, `@Nullable`, and `@NullUnmarked` from Supported Version Lines

## Lesson Objectives

A repository returning `Account`, `Optional<Account>`, or `List<Account>` needs a clear contract about null. JSpecify provides annotations to describe the nullability of Java types, helping tools and callers understand where null is possible without guessing from method names.

After this lesson, you will be able to:

- Identify the appropriate Spring version line before applying a JSpecify contract.
- Use `@NullMarked` to establish a non-null default scope.
- Use `@Nullable` in the right positions, including on type arguments.
- Use `@NullUnmarked` to create an unspecified-nullability boundary for legacy code.
- Distinguish type contracts, static checks, runtime checks, and store data constraints.

This lesson is scoped to Spring Data Commons. The repository examples require a supporting store module and mapping; nullability annotations do not replace configuring JPA, MongoDB, or another store.

## 1. Start from a Supported Version Line

Spring Framework 7 and Spring Data 4 are the milestones that adopt JSpecify to describe nullability in their respective Spring ecosystem APIs. In older lines, you typically encounter contracts based on Spring's annotations such as `org.springframework.lang.NonNullApi` and `org.springframework.lang.Nullable`.

Separate three questions:

| Question | Why does it matter? |
| --- | --- |
| Does the project have the JSpecify dependency? | Source code must resolve the imported annotations |
| Do the Framework, Data Commons, and store module lines support it? | Determines how Spring APIs and infrastructure interpret metadata |
| Do the relevant analysis tools or compilers understand JSpecify? | Determines which warnings and static checks you actually receive |

Adding an annotation JAR to an older project does not automatically upgrade the API contract of all of Spring or how repository proxies handle null. Conversely, a project on a newer line still needs proper tooling configuration if you want nullability checks during development.

The annotations in this lesson come from the package:

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;
import org.jspecify.annotations.NullUnmarked;
```

The dependency containing them has coordinates `org.jspecify:jspecify`. Choose the version matching your project's compatible dependency set and dependency management mechanism; do not upgrade a single Spring component in isolation just to obtain a new annotation.

### This Is Not a Simple Import Rename

`@NullMarked` expresses a default for reference types within its scope, including deeper type positions such as type arguments. Spring's older `@NonNullApi` focuses on default contracts for parameters and return values; field nullability has a separate mechanism.

Therefore, migrating from older annotations to JSpecify requires reviewing fields, generics, and legacy boundaries rather than renaming annotations across the codebase and assuming the contract remains identical.

## 2. Three Annotations, Three Roles

| Annotation | Primary role |
| --- | --- |
| `@NullMarked` | Establishes a scope where ordinary reference types default to non-null |
| `@Nullable` | Marks a specific type position as permitting null |
| `@NullUnmarked` | Removes the null-marked default within a scope so unspecified positions have unknown nullability |

Within a null-marked scope, simple declarations like the following express a non-null contract:

```java
String displayName;

Account loadAccount(String tenantId, String loginName);
```

If a position may be null, state it explicitly:

```java
@Nullable String recoveryEmail;

@Nullable Account findAccount(String tenantId, String loginName);
```

These examples illustrate type contracts. A field required to be non-null still needs proper initialization via constructors or an appropriate mechanism; annotations do not automatically create field values.

For type variables, wildcards, and advanced generic constructs, nullability also depends on declarations and type bounds. Do not mechanically apply the rule “every token without `@Nullable` is guaranteed non-null” to every generic expression.

## 3. Establishing Defaults with `@NullMarked`

### 3.1. Applying to a Package

Illustrative `package-info.java` content:

```java
@NullMarked
package example.account;

import org.jspecify.annotations.NullMarked;
```

Once a package is marked, declarations within that scope use the null-marked default, except where exceptions are explicitly stated.

Example interface in package `example.account`:

```java
interface AccountLookup {

    Account requireAccount(String tenantId, String loginName);
}
```

In these ordinary reference positions:

- `tenantId` is not permitted to be null per the contract.
- `loginName` is not permitted to be null per the contract.
- The return value is not permitted to be null per the contract.

That does not say whether the strings are allowed to be empty, whether the account exists, or whether the input is authorized to access the tenant. Those rules require separate validation and business logic.

### 3.2. A Subpackage Is a Separate Scope

Marking `example.account` does not automatically mark `example.account.internal`. Sharing a name prefix does not propagate a parent package's annotation down to every subpackage.

If you organize across multiple packages, deliberately decide the nullability scope for each package. This is easy to overlook when migrating a large module to a non-null default.

### 3.3. You Can Start with a Single Type

When you cannot yet mark an entire package, you can apply it on a single type:

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
interface RecoveryEmailPolicy {

    boolean accepts(String tenantId, @Nullable String recoveryEmail);
}
```

`tenantId` has a non-null contract, while `recoveryEmail` is allowed to be null. This lets you bring explicit contracts to part of an API without pulling all legacy code into the same default immediately.

An annotation on a type also does not automatically alter the contracts of external dependencies merely because that type calls them.

## 4. `@Nullable` Applies to Specific Type Positions

JSpecify's `@Nullable` is a type-use annotation. It can describe a return value, parameter, field, or an applicable type argument.

### 4.1. Nullable Result

```java
@Nullable Account findAccount(String tenantId, String loginName);
```

The contract permits returning null when no account exists. Callers must check before dereferencing.

```java
@Nullable Account account = lookup.findAccount(tenantId, loginName);

if (account == null) {
    return "Account not found";
}

return account.getLoginName();
```

This example assumes `Account` has a getter and the branch above sits inside a string-returning method. A tool that understands JSpecify can use the null check to know `account` has a value in the remaining branch.

### 4.2. Nullable Parameter

```java
void updateRecoveryEmail(
        String tenantId,
        Long accountId,
        @Nullable String recoveryEmail);
```

The annotation permits passing null in the email position. The API must still document what null means: delete the email, leave it unchanged, or another meaning. The annotation only describes the ability to accept null; it does not choose update semantics automatically.

### 4.3. Do Not Confuse Primitives with Wrappers

A primitive like `long` has no null value. If a missing-value state is valid, you need a reference type or an appropriate state model, such as `@Nullable Long`.

At the same time, allowing a null value does not determine whether it is valid in the domain. A nullable identifier in a creation-request DTO may make sense, whereas an identifier passed to `findById` must still obey that API's non-null contract.

## 5. Generics: Container Nullability Differs from Element Nullability

Within a `@NullMarked` scope, the following declarations differ:

| Declared type | Can container be null? | Can element be null? |
| --- | --- | --- |
| `List<Account>` | No | No |
| `@Nullable List<Account>` | Yes | No |
| `List<@Nullable Account>` | No | Yes |
| `@Nullable List<@Nullable Account>` | Yes | Yes |

Example:

```java
import java.util.List;

import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
interface AccountBatchGateway {

    List<Account> existingAccounts();

    @Nullable List<Account> cachedAccounts();

    List<@Nullable Account> lookupByInputOrder(List<Long> accountIds);
}
```

In the `lookupByInputOrder` example, the API assumes a null element can represent an unfound position in the input list. This is a custom contract of the illustrative gateway, not a promise that Spring Data repositories automatically support positional batch queries using null elements.

If elements can be null, a loop iterating over the container must still handle each element:

```java
for (@Nullable Account account : gateway.lookupByInputOrder(ids)) {
    if (account != null) {
        process(account);
    }
}
```

Having a non-null container only guarantees you can begin iterating. It does not automatically make using each nullable element safe.

This is a practical difference when moving from annotations focused solely on top-level return values to fully describing nullability inside generics.

## 6. Applying to Spring Data Commons Repositories

Assume `example.account` is marked `@NullMarked` and the domain has `tenantId`, `loginName`, `recoveryEmail`, and `enabled`:

```java
import java.util.List;
import java.util.Optional;

import org.jspecify.annotations.Nullable;
import org.springframework.data.repository.CrudRepository;

interface AccountRepository extends CrudRepository<Account, Long> {

    Optional<Account> findByTenantIdAndLoginName(
            String tenantId, String loginName);

    @Nullable
    Account findAccountByTenantIdAndLoginName(
            String tenantId, String loginName);

    List<Account> findByTenantIdAndEnabledTrue(String tenantId);

    List<Account> findByTenantIdAndRecoveryEmail(
            String tenantId, @Nullable String recoveryEmail);
}
```

The two login lookup methods illustrate two different absence contracts. In an application, you typically pick one consistent contract for the same need rather than keeping both variants just to vary the representation.

The methods above require store support. Their nullability meanings are:

| Method | Notable contract |
| --- | --- |
| Returns `Optional<Account>` | Non-null container; absent account represented by `Optional.empty()` |
| Returns `@Nullable Account` | Permitted to return null when no account exists |
| Returns `List<Account>` | Both container and elements described as non-null in the marked scope |
| Parameter `@Nullable String recoveryEmail` | Permits null argument at the type-contract level; query semantics still depend on the store |

### 6.1. `@Nullable` Does Not Automatically Drop Predicates

Permitting a null email parameter does not mean the email condition is automatically dropped when null. For example, a derived equality query in JPA can turn a null argument into an `IS NULL` condition.

In a document store, a null condition can relate to both fields with null values and missing fields. Declared queries have their own rules regarding comparisons and null binding.

If you want “no filter”, express that choice via query design, criteria with explicit states, or a dynamic query API supported by the store. JSpecify is not a dynamic query generation mechanism.

### 6.2. `@Nullable` Does Not Force a Repository to Return Null

Marking a type nullable permits the null state in the contract; it does not require implementations to produce null.

In particular, query methods returning collections follow the standard Spring Data contract of representing no results with an empty collection. Marking the container nullable does not automatically turn empty lists into null and usually makes the API harder to use without an added business reason.

### 6.3. Annotations Do Not Replace Cardinality

`Optional<Account>` and `@Nullable Account` are both single-result contracts. If a query matches multiple accounts, nullable annotations do not let the framework automatically pick one object.

Similarly, a non-null default does not create a unique constraint on `loginName`. Align tenant conditions, normalization rules, and backend uniqueness enforcement.

## 7. Optional in a Null-Marked Scope

Within a marked scope:

```java
Optional<Account> findAccount(String tenantId, String loginName);
```

the desired contract is:

```text
A non-null Optional exists
├── empty: no account
└── present: contains a non-null Account
```

Writing:

```java
@Nullable Optional<Account> findAccount(
        String tenantId, String loginName);
```

adds a null container state alongside empty. Only use that shape when there is a clearly explained special contract; for normal repository lookups, it adds an extra check branch without improving expressiveness.

`Optional` cannot hold a null value as a present element. Therefore, do not use a nullable type argument trying to express “Optional is present, but its interior is null”. If you need to distinguish multiple business states, choose a different result model.

In addition, the inner `Account` can still have nullable properties such as `recoveryEmail`. Optional only describes the account's presence; it does not automatically promote every field to non-null.

## 8. `@NullUnmarked`: Unspecified Nullability Boundary

Suppose a package already uses `@NullMarked`, while a legacy adapter has not yet been thoroughly reviewed:

```java
import org.jspecify.annotations.NullUnmarked;
import org.jspecify.annotations.Nullable;

@NullUnmarked
interface LegacyAccountGateway {

    Account load(String externalKey);

    @Nullable Account findDocumentedMissing(String externalKey);
}
```

Within the unmarked scope:

- Positions without explicit nullability, such as the return value of `load` and the `externalKey` parameter, have unspecified nullability.
- `@Nullable` on the return value of `findDocumentedMissing` remains an explicit nullable declaration.

### 8.1. Unmarked Does Not Mean Everything Is Nullable

`@NullUnmarked` removes the marked region's default. It does not turn every parameter, field, and result into `@Nullable`.

An important distinction:

| State | What you know |
| --- | --- |
| Non-null | Contract forbids null |
| Nullable | Contract permits null |
| Unspecified in an unmarked region | Not enough contract information to conclude nullable or non-null |

Tools may have specific policies when handling data from unspecified code. Do not treat the absence of warnings at a legacy boundary as proof that values are guaranteed non-null.

### 8.2. Keep the Scope Small and Purposeful

`@NullUnmarked` is helpful during gradual migration, but blanketing a large package just to silence warnings discards much of the type information you are trying to establish.

A cleaner organization is:

1. Isolate legacy interactions behind a small boundary.
2. Clarify potentially missing results using appropriate annotations or wrappers.
3. Validate and convert values at the adapter.
4. Keep internal APIs under the marked contract that application code can rely on.

Do not place `@NullMarked` and `@NullUnmarked` in the same spot expecting the two annotations to reconcile themselves. Choose scopes and defaults deliberately.

## 9. Static Analysis and Runtime Checking Are Two Different Mechanisms

JSpecify describes nullability. Annotations do not automatically insert `Objects.requireNonNull` calls at every call site, do not create a validator on their own, and do not automatically fix null values already sitting in data.

You can picture the layers like this:

```mermaid
flowchart TD
    A[JSpecify contract on types] --> B[Static analysis tool understands contract]
    A --> C[Runtime infrastructure may read metadata if supported]
    B --> D[Detects passing null or unsafe dereference]
    C --> E[Checks at infrastructure points that enforce the contract]
    F[Business validation and store constraints] --> G[Protect actual values and data]
```

### 9.1. At Development Time

A tool that supports JSpecify can detect:

- Passing null to a non-null parameter.
- Returning null from a method with a non-null contract.
- Using a nullable result directly without checking.
- Putting a nullable element into a collection declared to hold non-null elements.

These issues are not automatically rejected by `javac` simply because annotations are present. Appropriate tooling, configuration, and strictness levels are required. For Kotlin callers, how JSpecify contracts enter the type system also depends on the project's compiler and supporting configuration.

### 9.2. At Runtime

Spring Data provides nullability checking mechanisms on repository execution paths in version lines with corresponding support. Verify exact JSpecify annotation reading and input/output checking for your version before relying on it as a runtime guarantee.

Even when a repository proxy checks a contract, that does not mean every ordinary Java method, every internal call, or every nested generic element is automatically traversed and deeply validated.

When a runtime mechanism enforces a required non-null result contract, having no data can lead to errors such as `EmptyResultDataAccessException`; violating inputs can be rejected along the corresponding execution path. That is behavior of the execution infrastructure, not an exception thrown by the JSpecify annotation itself.

### 9.3. Things That Still Need Separate Protection

- Blank-string, length, and format validation.
- Rules like “null means delete” or “do not filter”.
- `NOT NULL` constraints, document schemas, and unique indexes.
- Initialization of entities, DTOs, and values crossing unannotated boundaries.
- Transaction and data-access resource lifecycles.

A Java API with a non-null contract does not automatically make a database column `NOT NULL`. Conversely, a `NOT NULL` column does not automatically annotate every Java method properly.

## 10. Contract Inheritance and Implementations

If an interface already allows nullable values, implementations must handle valid calls according to the interface. Do not silently narrow the input to required non-null and expect callers to “just know”.

Example:

```java
@NullMarked
interface RecoveryEmailUpdater {

    void update(Long accountId, @Nullable String recoveryEmail);
}
```

An implementation may decide null deletes the email if that is the API contract. It must handle that case; removing annotations or changing the marked scope does not make null calls arriving through the interface disappear.

Similarly, a method declared to return non-null must not be implemented to return nullable and ask callers to check when the signature promised otherwise.

Tools supporting JSpecify help catch many override violations. When implementing a library interface, examine the base contract and how tooling interprets it rather than relying solely on the implementation package's default annotations.

## 11. Migrating a Repository Package Step by Step

A migration workflow can be carried out at a small scope:

1. Identify a compatible Framework, Data Commons, and store module set with the required JSpecify support.
2. Identify the project's analysis tools and nullability checking level.
3. Categorize methods returning single results: required, nullable, or Optional.
4. Identify parameters genuinely allowed to be null along with their query semantics.
5. Review fields, generics, collections, and uncontracted API boundaries.
6. Apply `@NullMarked` to the prepared type or package.
7. Mark `@Nullable` at necessary positions; use `@NullUnmarked` sparingly for unconverted parts.
8. Verify data scenarios and calls capable of distinguishing the old contract from the new one.

This is content guidance for designing a migration, not a requirement to edit every package at once.

### Examples to Consider When Removing Legacy Annotations

If previously only methods were governed by `@NonNullApi`, a nullable `recoveryEmail` field lacking an explicit annotation may be missed when moving to the broader default.

A `List<Account>` that previously did not describe element nullability must also be reviewed: can real data ever contain null elements? If so, should the data source be fixed, or should an intentional `List<@Nullable Account>` contract be kept?

Do not add `@Nullable` everywhere just to silence warnings. Choose the state that matches the domain and reflect it in the implementation.

## 12. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| Adding the JSpecify dependency blocks all nulls | Requires compatible tools and enforcing infrastructure; annotations describe contracts |
| `@NullMarked` automatically applies to all subpackages | Each package is a separate scope |
| `@NullUnmarked` means everything is nullable | It removes the default, leaving unspecified positions |
| `@Nullable List<Account>` permits null elements | That annotation applies to the container; nullable elements go on the type argument |
| Having `Optional<Account>` means all Account fields are non-null | Optional only describes the presence of the account |
| A `@Nullable` parameter automatically drops the query condition | Null semantics depend on the query and store |
| A non-null default creates database constraints | Schema/indexes and Java contracts are two separate layers |
| Switching old imports to new ones always preserves the contract | Scope and deep type expressiveness can change |
| No warnings in legacy code means it is safe | Tooling may lack information or not be configured to check |

## 13. Self-Check Exercises

### Exercise 1: Package Scope

Package `example.account` has `package-info.java` using `@NullMarked`. Does an interface in `example.account.export` automatically receive the same default?

**Answer hint:** No. A subpackage is a separate package; decide its nullability scope explicitly instead of relying on sharing a name prefix.

### Exercise 2: Container and Elements

In a marked region, how does `@Nullable List<Account>` differ from `List<@Nullable Account>`?

**Answer hint:** The first allows a null container while Account elements have a non-null contract. The second requires a non-null container while permitting individual elements to be null.

### Exercise 3: Nullable Optional

Should you use `@Nullable Optional<Account>` for a normal repository lookup just because the account might not exist?

**Answer hint:** Usually no. `Optional.empty()` already expresses no account; a nullable container adds an awkward state with no new business meaning.

### Exercise 4: Unmarked and Nullable

A method without `@Nullable` sits inside a `@NullUnmarked` type. Can you conclude the result is guaranteed non-null?

**Answer hint:** No. Unannotated positions have unspecified nullability. Clarify the contract or handle it at the integration boundary.

### Exercise 5: Runtime Checks

An ordinary Java method sits in a marked package, yet its implementation returns null. Does the annotation alone guarantee throwing an error right at the call?

**Answer hint:** No. You need static checking tools or a runtime mechanism actually enforcing the contract along that call path. JSpecify does not inject check code into arbitrary methods.

### Exercise 6: Null in Query Conditions

A repository parameter is marked `@Nullable`. If a caller passes null, can you assume the query skips that condition?

**Answer hint:** No. The annotation permits null in the type contract. The store and query type decide query semantics; optional filters must be designed explicitly.

## Key Takeaways

- Adopt JSpecify together with supporting version lines and tools, not merely by adding an import.
- `@NullMarked` sets the default, `@Nullable` marks positions that can be null, and `@NullUnmarked` creates an area without a nullability default.
- Container types and element types have separate contracts; generics are a key part of migration.
- Type contracts, repository proxy behavior, validation, and store constraints must be treated as separate layers of protection.
- Choose Optional, nullable, or required results based on business needs, then align annotations, implementations, and callers with that choice.
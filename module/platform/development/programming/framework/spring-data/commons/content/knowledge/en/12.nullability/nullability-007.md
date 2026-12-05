# Compile-Time Checking, IDE Support, and Runtime Checking

A method declaring “does not accept null” or “does not return null” is only helpful when readers know where that contract is checked. In Java and Spring Data, the compiler, IDE, repository proxy, Bean Validation, and database are distinct mechanisms.

A nullability annotation may be understood by an IDE while not yet checked by the build. A build may analyze nullability, yet calls via reflection can still pass null at runtime. A repository proxy may validate a method's parameters and return value, yet it does not automatically validate every property nested deep inside objects.

Within Spring Data Commons, the goal is to design clear null contracts for repositories and then identify which tool enforces each part of the contract. Specific capabilities still depend on the Spring Data version, annotation system, language, and store module.

After this lesson, you should be able to:

- Distinguish Java compilation errors, diagnostics from a nullness checker, and IDE warnings.
- Correctly read the meaning of nullable/non-null on parameters, results, and collection elements.
- Explain the runtime checking scope of a repository proxy.
- Distinguish nullability annotations, Bean Validation, and database constraints.
- Design how missing results are handled using nullable values, `Optional`, or empty collections.
- Keep contracts consistent across Java, Kotlin, IDE, and CI.

## 1. Three Checking Layers Answer Three Questions

| Layer | Core question | When detected | Limitations |
|---|---|---|---|
| Build-time analysis | Does source code use potentially null values in violation of contracts? | Before running, if a compatible tool is enabled | Depends on annotations, checker, and configuration |
| IDE support | Which locations should be flagged while coding? | While editing or running inspections | Does not prove CI will reject that code |
| Runtime checking | Do actual calls/results violate an enforced constraint? | While the program runs | Only checks where a validation/guard mechanism exists |

The three layers complement one another. They do not automatically replace each other and do not default to the same strictness level.

### 1.1. The Standard Java Compiler Has No Non-Null Reference Types

The following Java snippet compiles with the standard compiler:

```java
String email = null;
System.out.println(email.length());
```

The error occurs when invoking the method on null, not because Java rejected the assignment.

An annotation such as `@Nullable` does not make the Java compiler change its type system. To fail the build, you need an analysis tool that understands the annotations and is properly integrated.

Distinguish between:

- “The compiler cannot compile due to invalid Java syntax/types.”
- “A checker integrated into the build reports a nullness error.”
- “The IDE shows a warning, while the build still succeeds.”

General warning flags such as `-Xlint` or treating warnings as errors do not create a full nullness analysis system by themselves. The tool must be able to detect that class of issue first.

### 1.2. No Warnings Is Not Proof of Safety

The IDE might not recognize the annotation set, a package might lack a nullness default, or the code being analyzed might lie outside the inspection scope.

Similarly, a passing build may simply mean the checker is not enabled, not that every null path has been proven safe.

## 2. Identify Exactly Which Part Is Permitted to Be Null

Consider the contract:

```java
List<Customer> findByEmail(String email);
```

Without an identified annotation/default system, looking at this Java signature alone does not fully answer:

- Is `email` permitted to be null?
- Can the `List` object itself be null?
- Can an element in the list be null?
- Can `Customer.email` be null?

These are four separate questions.

### 2.1. The Outer Result Differs from the Data Inside

| Contract form | Question expressed |
|---|---|
| Nullable `Customer` | There may be no customer object |
| Non-null `Optional<Customer>` | Always has a wrapper; wrapper may be empty |
| Non-null `List<Customer>` | Always has a result container |
| Non-null list with nullable elements | List exists, but individual elements may be null |
| Non-null `Customer` | Object exists; does not conclude all its properties are non-null |

In repositories supporting the corresponding collection types, no results is normally represented by an empty collection, not a null container. That contract does not automatically state that every projection or every property on elements has data.

`Optional.empty()` also differs from `null`. Returning null instead of an `Optional` violates the wrapper's intent. `Optional.of(null)` throws an error; `Optional.ofNullable(value)` converts a potentially null value into an empty wrapper.

### 2.2. Nullable Does Not Mean Skipping the Query Condition

A parameter allowed to be null only indicates callers may pass null under the method contract. It does not define that the query will skip that filter.

For example, a derived equality comparison in JPA may have rules treating null as a null-check condition. Other stores, operators, or declared queries may behave differently.

If the business rule is “when email is omitted, do not filter by email”, design that logic explicitly using query APIs or separate methods. A nullable annotation does not automatically create optional-filter logic.

## 3. Similar Annotation Names Do Not Mean the Same Mechanism

Always read full imports:

| System / mechanism | Example | Primary role |
|---|---|---|
| JSpecify | `org.jspecify.annotations.NullMarked`, `Nullable` | Describes type nullness and default scopes for tools to consume |
| Spring annotations | `org.springframework.lang.NonNullApi`, `NonNull`, `Nullable` | Nullability contract under Spring's annotation system in versions using that mechanism |
| Bean Validation | `jakarta.validation.constraints.NotNull` | Constraint checked by a validation engine when validation is triggered |
| Java guard | `Objects.requireNonNull(...)` | Direct check when the line executes |
| Database constraint | `NOT NULL` | Database rejects null values where the constraint applies |

A project must pick an annotation system matching its library versions and tools. Do not mix multiple annotations with the same short name just to make IDE warnings disappear.

This lesson presents JSpecify and Spring's annotation mechanism separately to show the boundary. Do not assume both systems activate the same runtime behavior across all versions.

### 3.1. Annotations Are Metadata, Not Check Statements

Merely having an annotation on the classpath or retained at runtime does not make it throw exceptions on its own. A compiler/checker, IDE, or framework must read and enforce that metadata.

For example, `@NullMarked` does not automatically insert `Objects.requireNonNull` into every method. Nor does `@NotNull` automatically run a validation engine on every object instantiated with `new`.

## 4. JSpecify: Expressing Contracts for Analysis Tools to Understand

A scope can be marked non-null by default with `@NullMarked`. Example of a `package-info.java` file in a project using JSpecify:

```java
@org.jspecify.annotations.NullMarked
package example.customer.api;
```

This snippet illustrates package configuration content in a project, not a request to create an extra file for the lesson.

Within the same marked scope:

```java
package example.customer.api;

import java.util.List;
import java.util.Optional;

import org.jspecify.annotations.Nullable;

public interface CustomerLookup {

    Customer requireByEmail(String email);

    @Nullable
    Customer findByEmail(String email);

    Optional<Customer> findOptionalByEmail(String email);

    List<Customer> findActive();

    List<@Nullable Customer> findPossiblyMissingEntries();
}
```

Contract intent:

- `String email` is a non-null input in this scope.
- `requireByEmail` promises a non-null `Customer` value.
- `findByEmail` permits a null result.
- `findOptionalByEmail` returns a non-null wrapper that may be empty.
- `List<Customer>` describes a non-null list and elements under the type contract in the marked scope.
- `List<@Nullable Customer>` permits null elements, while the list itself remains non-null.

This interface illustrates type contracts; not every method name here is expected to auto-generate a query. Real repositories require signatures and mechanisms supported by the module.

### 4.1. Type-Use Distinguishes Containers from Elements

With an appropriate type-use annotation:

```java
@Nullable List<Customer> maybeList;
List<@Nullable Customer> listWithNullableElements;
```

The two declarations are not equivalent:

- The first allows the list itself to be null.
- The second allows elements to be null.

Fine-grained analysis capability depends on the tool. Do not copy this generic syntax with an annotation lacking the `TYPE_USE` target, such as one only permitted on methods, parameters, or fields.

### 4.2. Checker Diagnostics Are Not Standard javac Behavior

Suppose callers and related types are analyzed by a contract-aware tool:

```java
Customer customer = lookup.findByEmail(email);
customer.getEmail();
```

Because `findByEmail` may return null, the tool can report an unsafe dereference. Whether that is a warning or an error depends on tool configuration.

An explicit handling pattern:

```java
Customer customer = lookup.findByEmail(email);

if (customer == null) {
    return;
}

String foundEmail = customer.getEmail();
```

Checking `customer` does not prove `foundEmail` is non-null. You still need to inspect the contract of `getEmail()`.

Do not infer that every framework reads JSpecify for runtime checks. Verify actual version support before relying on the framework for that.

## 5. Repository Runtime Mechanism with Spring Annotations

This section illustrates the `org.springframework.lang` annotation system in Spring Data projects supporting the corresponding runtime checking mechanism. Verify your actual version before adopting this configuration verbatim; do not assume every annotation system has the same effect.

### 5.1. Declaring Defaults in the Exact Package

Example `package-info.java` content:

```java
@org.springframework.lang.NonNullApi
package example.customer.repository;
```

In this system, the default mainly applies to method parameters and return values. It does not automatically declare every field of every entity non-null, nor is it equivalent to type-use annotations on individual generic elements.

A subpackage is a separate package. Putting the annotation on `example.customer` does not automatically give `example.customer.repository` the same default under Java's package annotation rules.

### 5.2. A Repository with Different Absence Representations

Assume `Customer` has an `email` property, the module supports the corresponding queries, and email is treated as unique per business requirements:

```java
package example.customer.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.Repository;
import org.springframework.lang.Nullable;

public interface CustomerRepository
        extends Repository<Customer, Long> {

    Customer getByEmail(String email);

    @Nullable
    Customer findCustomerByEmail(String email);

    Optional<Customer> findOptionalByEmail(String email);

    List<Customer> findByActiveTrue();

    List<Customer> findAllByEmail(@Nullable String email);
}
```

These declarations share the same domain yet have different contracts:

| Method | Input | Expected result / behavior in a supporting configuration |
|---|---|---|
| `getByEmail` | Non-null email | Must have a non-null result; no result violates the contract |
| `findCustomerByEmail` | Non-null email | Permitted to return null when there is no result |
| `findOptionalByEmail` | Non-null email | Non-null `Optional` wrapper; may be empty |
| `findByActiveTrue` | No parameters | Non-null collection, may be empty |
| `findAllByEmail` | Nullable email | How null is handled in the query depends on module/operators |

The annotation on the return of `findCustomerByEmail` does not make the email parameter nullable. The annotation on the parameter of `findAllByEmail` likewise does not make the result list nullable.

### 5.3. What Does Runtime Detect?

With an active repository proxy and nullability checking mechanism:

- Passing null to a parameter declared non-null may be rejected with `IllegalArgumentException`.
- A single-result query with no data where the method promises non-null may result in `EmptyResultDataAccessException`.
- A single result permitted to be nullable may return null.
- An `Optional` wrapper may represent missing data with `Optional.empty()`.
- A supported collection may represent no results with an empty collection.

These behaviors are not injected by the Java compiler. The repository infrastructure reads the contract and checks at the call/result boundary.

Do not use this example to conclude that every method in a custom-written service is also checked by Spring like a repository.

### 5.4. No Result Differs from Multiple Results

`Optional<Customer>` does not mean “pick any customer if multiple exist”. If a single-result query returns too many records, the module's cardinality error may be raised, typically an incorrect-result-size exception.

Nullability answers whether absence of a value is allowed. It does not replace uniqueness, result limits, or data design.

### 5.5. Runtime Does Not Traverse the Entire Object Graph

A check confirming the return value is non-null does not prove:

- `customer.getEmail()` is non-null.
- Every element in a list is valid.
- A projection has all data fields populated.
- Lazy associations are accessible after the transaction ends.
- Data satisfies format, range, or authorization rules.

Design each constraint and corresponding checking mechanism separately. Do not assign `@NonNullApi` the role of a full-domain validator.

## 6. The Proxy Boundary Matters for Runtime Checking

Nullability contracts can be read by static tools in many places, whereas runtime checking occurs only where the framework/guard actually runs.

```text
Caller
  → repository proxy supporting validation
      → validate inputs per contract
      → execute query
      → process return type
      → validate result per contract
  → caller receives value or exception
```

A mock object, a directly instantiated implementation, or a helper method does not automatically possess all behavior of a repository proxy.

To verify Spring Data runtime behavior, invoke the repository created by the corresponding infrastructure. A mock configured to return null only tests how callers handle null; it does not prove the real repository has validation enabled.

### 6.1. Runtime Errors Are Not Always NullPointerException

Distinguish:

| Error source | Typical exception / behavior |
|---|---|
| Dereferencing null in Java | `NullPointerException` |
| Guard `Objects.requireNonNull` | `NullPointerException` at the guard |
| Repository rejecting null passed to non-null input | `IllegalArgumentException` in supporting configurations |
| Query failing to satisfy non-null result | `EmptyResultDataAccessException` in corresponding mechanisms |
| Bean Validation detecting a constraint violation | Violation or exception from the active validation mechanism |
| Database rejecting null | Data constraint error, which may be translated by the module into a data access exception |

An exception raised early at a boundary is often easier to diagnose than waiting for a distant dereference, provided you know which mechanism produced the exception.

## 7. Explicit Guards, Bean Validation, and the Database

### 7.1. Explicit Guards Check Immediately at Execution

```java
import java.util.Objects;

public Customer loadRequired(String email) {
    Objects.requireNonNull(email, "email must not be null");

    return repository.getByEmail(email);
}
```

This guard works whenever the line runs, regardless of whether a repository proxy understands a specific nullability annotation.

It still does not check for an empty email, email format, record existence, or every result field.

Some analysis tools treat `requireNonNull` as narrowing information after the check. That is a tool capability alongside Java's actual runtime behavior.

### 7.2. Bean Validation Must Be Triggered

Example DTO using the Jakarta Validation namespace:

```java
import jakarta.validation.constraints.NotNull;

public record RegisterCustomerRequest(
    @NotNull String email
) {
}
```

Simply calling:

```java
RegisterCustomerRequest request =
    new RegisterCustomerRequest(null);
```

does not automatically cause the constructor to run Bean Validation. The record can still be constructed unless another guard or validation mechanism runs at the boundary.

With a configured `Validator` and compatible provider:

```java
var violations = validator.validate(request);
```

the validation engine evaluates the relevant constraints.

Frameworks can trigger validation on requests or method invocations when configured appropriately, such as via `@Valid`/`@Validated`. This does not mean every repository method automatically runs full Bean Validation.

`@NotNull` only states non-null. Empty or whitespace-only strings require another constraint if the domain forbids them, such as `@NotBlank` with a supporting validation engine.

### 7.3. The Database Protects Stored Data

A `NOT NULL` constraint in the schema can reject storing null in a column. It does not make the Java compiler reject `repository.findByEmail(null)`.

Similarly, mapping metadata such as `@Column(nullable = false)` in JPA is not a general nullness annotation for the IDE. Its schema or persistence-checking effect still depends on the provider, configuration, and actual schema.

A data error may appear only at flush or commit time. Do not take the absence of an error during `save` as proof that all database constraints have already been checked.

### 7.4. Each Layer Protects One Contract

```text
Static checker:
  does source code misuse nullable values?

Repository runtime:
  do calls/results violate supported contracts?

Bean Validation:
  do objects or parameters satisfy enabled constraints?

Database:
  does written data satisfy the actual schema?
```

Using these layers deliberately ensures errors are caught at the appropriate boundary instead of waiting for another layer to compensate.

## 8. IDE Support: Fast, Helpful, but Must Align with the Build

An IDE can:

- Show warnings when passing null into a non-null parameter.
- Warn on dereferencing a nullable result.
- Suggest null checks or using `Optional`.
- Track some control-flow branches to know a value has been checked.
- Read annotations from dependency APIs if the annotation system is supported.

However, IDE warnings depend on IDE version, inspection profiles, and how the project is imported.

### 8.1. Three Configurations That Easily Drift

| Configuration | Observable result | What to fix |
|---|---|---|
| IDE understands annotations, CI has no checker | Editor warns, yet build succeeds | Add or explicitly define build checking policy |
| CI has checker, IDE is not aligned | Errors appear only during build | Configure IDE to understand the same contract for early feedback |
| Two tools understand two different annotation systems | Missing or conflicting warnings | Standardize annotation system and analyzed scope |

Do not resolve every discrepancy by turning off inspections. First inspect which annotations are being read and which build configuration actually runs.

### 8.2. IDE Quick-Fixes Must Be Reviewed

If the IDE suggests adding `@Nullable` or `@NotNull`, check the full import. An annotation may satisfy the IDE while the runtime framework does not interpret it as desired.

Do not look only at short names in source code and conclude the project's contract is consistent.

### 8.3. Unknown Nullness Is Not Non-Null

A dependency API lacking nullability metadata may be treated by tools as unspecified. Depending on the checker and strictness, code calling that API may see fewer warnings.

Do not mistake tool silence for a new non-null contract. If needed, define the contract at an adapter layer and validate data at the boundary, or use metadata-augmentation mechanisms supported by your project's tooling.

## 9. Setting Up Checks in the Build and CI

The goal is for the team to know exactly what kinds of errors fail the build.

### 9.1. Clarify Four Decisions

1. **Annotation system:** which contract public APIs and internal code use.
2. **Tooling:** which checker understands that annotation system, and on which version.
3. **Scope:** which sources, tests, generated code, and dependencies are analyzed.
4. **Diagnostic severity:** which nullness issues are warnings and which fail the build.

No single annotation dependency replaces these four decisions.

### 9.2. Align Defaults Before Adding Many Local Annotations

If a package already has an appropriate non-null default, nullable exceptions should be declared explicitly. If a package has no default, do not assume unannotated Java types carry the same meaning.

Watch out for:

- Subpackages having separate configuration.
- Public interfaces used by callers in other modules.
- Dependencies using a different annotation system.
- Generated code not yet accurately expressing contracts.
- Suppressions or exclusion rules hiding code regions that ought to be checked.

Only enable defaults when the contract is genuinely accurate. Marking an entire package non-null while letting implementations return null is misdocumentation, not increased safety.

### 9.3. Verify with an Intentional Violation

In a project needing proof that the checker is active, use a small fixture containing a known violation, such as dereferencing a nullable result. The expected outcome must be stated explicitly: warning or build failure.

Do not leave intentionally uncompilable code in regular source/test trees expecting runtime tests to run. Such verifications require an appropriate compile-test mechanism or isolated fixture.

This verifies tool configuration. It differs from integration tests verifying whether a repository proxy rejects a real call.

### 9.4. Suppressions Need a Reason at the Exact Boundary

A suppression may be needed when a checker cannot express an invariant that has already been verified. It must not replace a missing contract or missing guard.

Before silencing a warning, ask yourself:

- Which code ensures the value is non-null?
- Does that guarantee still hold when the API is called from another module?
- Can it be restated with an explicit check or clearer contract?
- Would refactoring easily invalidate this assumption?

Do not apply project-wide suppressions to get a green build without understanding the warning.

## 10. Kotlin: Nullable Types Enable Stronger Compiler Checks

Kotlin can express nullability directly in the type system:

```kotlin
interface KotlinCustomerRepository : Repository<Customer, Long> {
    fun findByEmail(email: String): Customer?

    fun getByEmail(email: String): Customer
}
```

This example assumes the domain, repository scanning, and module support these methods.

Meaning:

- Both `email: String` parameters disallow null in Kotlin types.
- `findByEmail` permits having no customer.
- `getByEmail` promises a customer under the result contract.

Callers must handle the nullable result:

```kotlin
val customer: Customer? = repository.findByEmail(email)
val id = customer?.id
```

Calling `customer.id` directly on a nullable variable is rejected by the compiler without proper non-null proof.

### 10.1. Java Interop Still Has Unspecified Regions

When calling a Java API lacking nullability metadata understood by the compiler, Kotlin may see a platform type. Notation like `Customer!` is how tools describe a platform type in diagnostics, not syntax you declare in Kotlin source.

How Java annotations are handled can depend on the annotation system, compiler version, and configuration mode. Do not assume every annotation named `Nullable` yields the same Kotlin type.

The `!!` operator turns a non-null assumption into an assertion that can fail at runtime. It does not make nullable data genuinely safe.

### 10.2. Runtime Requires the Framework to Read Kotlin Contracts

The Kotlin compiler protects calls it analyzes, yet the framework must also read Kotlin metadata to check contracts at runtime within the capabilities of the version in use.

Spring Data setups relying on Kotlin reflection require a compatible `kotlin-reflect` dependency. Check your project version's requirements rather than assuming repository runtime validation works merely because Kotlin source compiled.

Calls from Java, reflection, or frameworks may cross boundaries not fully covered by Kotlin source checking.

## 11. Verifying Each Layer with Dedicated Scenarios

| Scenario | Layer verified | What to observe |
|---|---|---|
| Source dereferences a result declared nullable | Checker / IDE | Diagnostic matches configured severity |
| Passing null to a non-null repository parameter across a dynamic boundary | Repository runtime | Call rejected if corresponding mechanism is enabled |
| No record for a required non-null result | Runtime and result contract | Exception per module's nullability/cardinality mechanism |
| No record for a nullable result | Repository | Null value permitted |
| No record for `Optional` | Repository | Empty wrapper per supported type |
| No elements for a collection query | Repository | Empty collection, not a null container |
| DTO violating `@NotNull` passed through a validator | Bean Validation | Constraint violation reported |
| Writing null to a column with an active constraint | Database / persistence | Fails when constraint is enforced |

A test that only checks `Optional.empty()` does not confirm the IDE understands annotations. A passing compile-test likewise does not confirm the database has a `NOT NULL` column.

### 11.1. Boundary Data Must Match the Contract Being Tested

Distinguish:

- No record.
- Record exists, but one property is null.
- Multiple records in a single-result query.
- Empty result collection.
- Container or element violating the contract.
- Null value permitted on input with specific query semantics.

These cases are easily lumped together as “null tests”, even though they exercise different mechanisms.

### 11.2. Do Not Infer Runtime Checking from a Mock

If a mock is configured to return `null` for a non-null method, that outcome only reflects mock behavior. It does not prove the real repository returns null the same way.

To verify framework guards/proxies, use the corresponding infrastructure. To verify how a service reacts to abnormal data, mocks can still be useful. Name those two goals separately.

## 12. Diagnosing Mismatches Between Checking Layers

| Symptom | Cause to inspect | Direction to resolve |
|---|---|---|
| Annotations present, yet javac still accepts unsafe code | Metadata added without a checker | Identify analysis tool and build configuration |
| IDE warns, yet CI is green | Inspections do not match build | Align policy or document the limitation |
| CI fails while IDE stays silent | IDE does not understand the same system/config | Update project import and inspection configuration |
| Package marked non-null, yet repository behaves unexpectedly | Annotation on wrong package or wrong system | Check actual package declaration, imports, and version support |
| `@Nullable` on return, yet null input is rejected | Return and parameter are two separate positions | Declare exceptions explicitly at each position |
| Non-null List, yet reading elements fails | Container contract does not check object graph | Inspect elements, projections, and inner properties |
| No record causes exception | Method promises a non-null result | Pick nullable or `Optional` if absence is valid |
| `@NotNull` present, yet object still holds null | Validation was not triggered | Inspect validator or guard boundary |
| Database fails after calling save | Constraint may be enforced at flush/commit | Check when persistence actually writes data |
| Kotlin still hits null at runtime | Java interop, `!!` assertions, or metadata not fully understood | Identify boundary and runtime mechanism |

### 12.1. Read the Failure Location Before Adding Annotations

If an error happens at `customer.getEmail().trim()`, identify which object is null:

- `customer` is null because no record existed.
- `getEmail()` returned null even though the customer existed.
- An adapter layer converted the result to null.
- The contract was not enforced at the boundary being used.

Adding a non-null annotation to `getEmail()` when real data still contains null only makes the metadata inaccurate. Fix the data or update the contract and implementation.

### 12.2. Do Not Apply One Policy to All Missing-Data Cases

A search query finding no results is usually normal. A query serving an invariant “record must exist” may treat missing data as an error.

Two methods may query the same table yet require different return contracts. Choosing contracts per use case helps callers handle absence properly rather than relying on an accidental `NullPointerException`.

## 13. Designing a Read Flow with Clear Contracts

Suppose an API looks up a customer by email. Decide each boundary:

| Boundary | Decision to clarify |
|---|---|
| Request | Is email required, optional, or allowed to be blank? |
| Service | Is null input rejected by guard/validation or permitted by business rules? |
| Repository | Is missing customer represented by null, `Optional.empty()`, or an exception? |
| Domain | When a customer exists, are email and required properties guaranteed populated? |
| DTO | Which fields can be null in public responses? |
| Caller | Where must the missing-data case be handled? |

An often clear choice is using `Optional<Customer>` when looking up a customer that may not exist, letting the service decide what absence means.

However, that choice alone does not resolve:

- Null input.
- Two customers matching the same email.
- A customer whose email property is null.
- Whether the checker understands the annotation system.
- Other business constraints.

If the service receives `Optional.empty()`, it can translate that into a “not found” response per the application contract. If a customer exists yet lacks a field required by a DTO, that is a different issue from “no customer”.

Do not turn every case into null to simplify signatures. That discards information callers need to distinguish states.

### 13.1. When Migrating Annotation Systems

A project may need to move from an older annotation system to one matching newer library versions. Do not simply search-and-replace imports.

Review:

- Where defaults are placed—package, type, or another scope.
- Whether annotations apply at declaration sites or type-use sites.
- Whether generic element nullness changes meaning.
- How checkers and IDEs recognize the new contract.
- Whether the runtime framework still checks the same constraints.
- How Java/Kotlin modules see public API contracts.

The goal is preserving intended API semantics. Code still compiling does not prove runtime validation and tool warnings stayed the same.

## 14. Practice Exercises

### Exercise 1: Annotated Yet Build Succeeds

A method is marked nullable. A caller dereferences the result immediately. The IDE warns, yet the Java build succeeds. Is this a contradiction?

**Solution hint:** No. The IDE may run its own inspections while the build has no checker integrated or treats diagnostics only as warnings. Annotations do not force javac to enforce a non-null type system.

### Exercise 2: Choosing How to Represent No Results

In a Spring repository configuration supporting runtime nullability, compare:

```java
Customer getByEmail(String email);

@Nullable
Customer findCustomerByEmail(String email);

Optional<Customer> findOptionalByEmail(String email);
```

Assume a non-null default is declared on the right package. What differs when no record exists?

**Solution hint:** The first method fails its required-result contract and may result in `EmptyResultDataAccessException`. The second is permitted to return null. The third uses an empty wrapper per the supported contract. All three must still handle queries returning too many records.

### Exercise 3: Lists and Elements

In a JSpecify scope marked non-null, how do these two types differ?

```java
@Nullable List<Customer> first;
List<@Nullable Customer> second;
```

**Solution hint:** `first` allows a null container. `second` keeps the container non-null while permitting null elements. Tooling must understand type-use and the corresponding default; do not assume runtime will traverse the list to check elements automatically.

### Exercise 4: Constraints on a Record

A record has component `@NotNull String email`. Calling the constructor directly with null—is it guaranteed to throw a validation error?

**Solution hint:** No. Bean Validation requires a validation engine triggered at a boundary or invoked explicitly. The constructor rejects null on its own only if another check actually runs, such as a guard inside the constructor.

### Exercise 5: Subpackages

A default annotation is placed on `example.customer`. The repository resides in `example.customer.repository`. Should you assume the repository inherits the same default?

**Solution hint:** No. A subpackage is a separate package. Place or verify the default on the exact scope used by your annotation system and framework, then verify the configuration.

### Exercise 6: Nullable Parameter and Optional Filters

A method takes a nullable email. A caller passes null expecting the query to skip the email condition. Does the nullable contract guarantee that?

**Solution hint:** No. It only permits null input. Query semantics depend on the module and operators; if an optional filter is needed, design that condition explicitly.

### Exercise 7: Kotlin and Runtime

The Kotlin compiler already rejects null calls in Kotlin source. Can all runtime checks at the public API boundary be removed?

**Solution hint:** Do not make that assumption. Java interop, reflection, frameworks, or external data can bypass checked source paths. Identify which boundaries genuinely need runtime validation and whether the infrastructure reads Kotlin contracts.

## 15. Things to Remember

- The standard Java compiler, nullness checkers, and IDE inspections are different mechanisms.
- Annotations describe contracts; a tool or framework must read them to produce diagnostics or checks.
- JSpecify, Spring annotations, and Bean Validation cannot be swapped solely by short name.
- Repository runtime only enforces constraints supported by the corresponding version, annotation system, and proxy.
- A non-null container differs from non-null elements; a non-null object differs from all properties having data.
- `Optional.empty()`, empty collections, nullable results, and required results are distinct contracts.
- Permitting null input does not automatically mean the query skips the condition.
- Verify build, IDE, repository runtime, validation, and database separately to know what each layer protects.
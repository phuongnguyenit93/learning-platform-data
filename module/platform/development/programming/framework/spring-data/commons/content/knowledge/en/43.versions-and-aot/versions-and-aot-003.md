# Comparing 3.x Nullability with JSpecify in 4.x

## 1. A Version Upgrade Is an Opportunity to Re-Verify Null Contracts

In the **Versions and AOT** chapter of the **SPRING_DATA_COMMONS** module, moving from the 3.x line to 4.x is not just swapping the import of an annotation named `Nullable`.

What must be preserved is the contract:

- Which arguments are allowed to be null?
- When there is no result, does it return null, `Optional.empty`, an empty collection, or throw an error?
- Can a non-null collection contain null elements?
- Does array nullability apply to the array itself or to each element?
- Does Kotlin see a nullable type, a non-null type, or a platform type?
- Which checks happen at the compiler/tooling level, at the repository proxy, and at the database?

Spring Data 3.x typically expresses repository nullability using `org.springframework.lang` annotations based on JSR-305 mechanisms. Spring Framework 7 and Spring Data 4 shift focus to JSpecify; Spring's legacy null-safety annotations are deprecated as of Framework 7. [Spring Framework null-safety guide](https://docs.spring.io/spring-framework/reference/core/null-safety.html).

This lesson compares 3.x conventions with the JSpecify approach in 4.x. When discussing runtime implementation, always check the exact version in question; do not assume every 3.x release or every 4.x release shares identical details.

## 2. Three Layers That Must Be Distinguished

| Layer | Examples | Who Enforces It? |
| --- | --- | --- |
| API nullness contract | Non-null parameter, list elements may be null | Readers, IDE, Kotlin compiler, or nullness checker |
| Repository invocation checks | Rejecting null arguments, rejecting null results on required APIs | Proxy/validator infrastructure when applied |
| Data constraints | NOT NULL columns, document validators, entity invariants | The corresponding store, mapping, or business code |

A JSpecify annotation does not automatically insert null checks into every Java method. Nor does a `NOT NULL` column automatically tell Kotlin the exact return type of a Java API.

AOT is yet another axis: processing application configuration early does not replace nullness contracts or data validation.

~~~mermaid
flowchart TD
    A["Declare nullness contract"] --> B["Tooling or compiler analyzes"]
    A --> C["Repository infrastructure reads metadata if supported"]
    B --> D["Detect incompatible call sites or implementations"]
    C --> E["Validate at runtime within actual scope"]
    F["Store schema and data"] --> G["Check mapping and data constraints"]
    E --> H["Verified application behavior"]
    G --> H
~~~

## 3. Common Conventions in Spring Data 3.x

### 3.1. NonNullApi as the Default for Parameters and Return Values

Example contents of a `package-info.java` in 3.x code:

~~~java
@org.springframework.lang.NonNullApi
package example.accounts;
~~~

`@NonNullApi` defines a non-null default for parameters and return values in the package. It is not a default annotation for all generic type-uses or all fields. [Spring Framework 6.2 NonNullApi](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/lang/NonNullApi.html).

If `@NonNullFields` is used, that is a separate declaration for fields in the package. Do not merge the two annotations into a single meaning simply because both names start with `NonNull`. [NonNullFields API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/lang/NonNullFields.html).

### 3.2. Spring's Nullable Is a Declaration Annotation

Example 3.x repository in a package that already has `NonNullApi`:

~~~java
package example.accounts;

import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.Repository;
import org.springframework.lang.Nullable;

public interface AccountRepository extends Repository<Account, Long> {

    Account getByUsername(String username);

    @Nullable
    Account findByEmail(@Nullable String email);

    Optional<Account> findOptionalByUsername(String username);

    List<Account> findByEnabledTrue();
}
~~~

`Account` is an application domain type with properties `username`, `email`, and `enabled`, mapped according to the store module in use. Public types/snippets in this lesson should be placed in appropriate files when added to a project.

Here:

- `getByUsername` expresses a required result and a non-null argument by default.
- `findByEmail` declares that both a null `email` argument and a null result are permitted.
- `findOptionalByUsername` uses an empty `Optional` to represent the absence of a result.
- `findByEnabledTrue` uses an empty collection when there are no elements.

Spring `@Nullable` targets methods, parameters, and fields; it does not provide the same type-use semantics as JSpecify. [Spring Framework 6.2 Nullable](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/lang/Nullable.html).

### 3.3. Missing Results and Required Results

With an appropriate non-null repository configuration, the 3.5 documentation states that queries returning a required entity throw an error when no result is found; nullable queries return null; `Optional` queries return `Optional.empty`. Collections/wrappers/streams supported by the infrastructure use empty representations instead of null. [Spring Data Commons 3.5 null handling](https://docs.spring.io/spring-data/commons/reference/3.5/repositories/null-handling.html).

Parameter nullability only states whether the API accepts a null value. It does not state whether the query ignores the predicate, searches for a null field, or converts null into a default value. Those semantics must be verified per specific module/query.

For example, "a null email means skip the filter" is a separate business decision. Do not place `@Nullable` on a parameter and assume query derivation automatically has that exact meaning.

## 4. Declaration Style in Spring Data 4.x with JSpecify

### 4.1. NullMarked Sets the Default for a Scope

Example `package-info.java` for a reconciled repository package:

~~~java
@NullMarked
package example.accounts;

import org.jspecify.annotations.NullMarked;
~~~

`@NullMarked` establishes a null-marked context; normal type usages within the scope are understood not to include null unless declared otherwise. It can be applied at scopes specified by JSpecify such as packages or types. [NullMarked API](https://jspecify.dev/docs/api/org/jspecify/annotations/NullMarked.html).

Important: Java packages are not an inheritance tree of scopes by name. Placing `@NullMarked` on `example.accounts` does not automatically mark `example.accounts.internal`. Inspect each package individually or choose another appropriate scope. [JSpecify user guide on scopes](https://jspecify.dev/docs/user-guide/).

### 4.2. Nullable Applies to Type Usage

Corresponding repository in the 4.x line:

~~~java
package example.accounts;

import java.util.List;
import java.util.Optional;

import org.jspecify.annotations.Nullable;
import org.springframework.data.repository.Repository;

public interface AccountRepository extends Repository<Account, Long> {

    Account getByUsername(String username);

    @Nullable Account findByEmail(@Nullable String email);

    Optional<Account> findOptionalByUsername(String username);

    List<Account> findByEnabledTrue();
}
~~~

This is the replacement version for the earlier 3.x interface, not an interface registered alongside it under the same name.

The difference lies in `org.jspecify.annotations.Nullable` and JSpecify's default scoping. This annotation targets `TYPE_USE`: it marks that a specific type usage may include null. [JSpecify Nullable API](https://jspecify.dev/docs/api/org/jspecify/annotations/Nullable.html).

Spring Data 4 describes JSpecify as the way to express repository nullability alongside Framework 7's integration direction. [Null handling in the Spring Data 4 line](https://docs.spring.io/spring-data/commons/reference/repositories/null-handling.html).

### 4.3. Comparison Table

| Goal | Familiar Approach in 3.x | JSpecify Approach in 4.x |
| --- | --- | --- |
| Default for parameters/returns | NonNullApi at package level | NullMarked at an appropriate scope |
| Nullable declaration | Spring Nullable on declarations | JSpecify Nullable on type usages |
| Explicit non-null declaration | Spring NonNull | JSpecify NonNull when needed |
| Default for fields | Separate NonNullFields | Field type usage inside a null-marked context |
| Generic element nullability | Not fully expressible with legacy Spring annotations | Can be placed on type arguments |
| Distinguishing array vs. element | Declaration annotations lack the same precision | Place type-use annotation in the right position |
| Unclassified areas | Typically code without defaults/annotations | Null-unmarked context, optionally declared with NullUnmarked |

This table compares meaning rather than serving as a safe find-and-replace checklist. In particular, a new `@NullMarked` can make the contracts of fields and type arguments clearer and stricter than the older `NonNullApi` scope.

### 4.4. No Need to Write NonNull Everywhere

Inside a `NullMarked` scope, a normal concrete type like `String` is already non-null by default. Adding `@NonNull` to every parameter and return value usually creates noise.

`@NonNull` still plays a role in certain cases such as explicit declarations in unmarked scopes or advanced type-variable scenarios. [JSpecify NonNull API](https://jspecify.dev/docs/api/org/jspecify/annotations/NonNull.html).

Do not assume every type variable `T` is interpreted identically to a concrete type like `String`; generics require examining upper bounds and type arguments.

## 5. Collections: Container and Elements Are Two Contracts

Within a `NullMarked` scope, the following signatures differ:

~~~java
import java.util.List;
import org.jspecify.annotations.Nullable;

List<Account> requiredAccounts();

@Nullable List<Account> optionalListReference();

List<@Nullable Account> accountsWithPossibleNullEntries();

@Nullable List<@Nullable Account> nullableListWithNullableEntries();
~~~

These are general Java API examples for reading type-use annotations, not a recommendation for repository queries to return null collections.

| Signature | Can the List be null? | Can elements be null? |
| --- | --- | --- |
| List<Account> | No | No |
| @Nullable List<Account> | Yes | No |
| List<@Nullable Account> | No | Yes |
| @Nullable List<@Nullable Account> | Yes | Yes |

Three data states must also be clearly separated:

~~~text
null                   -> no collection reference
[]                     -> collection present, no elements
[null]                 -> contains one element whose value is null
~~~

They are not equivalent. Replacing null with an empty list may be right for a repository API under its published contract, but should not be applied blindly to every DTO or business case.

During migration, a 3.x signature like `List<Account>` under `NonNullApi` did not automatically convey the same element nullness information as that signature inside a JSpecify null-marked context. Inspect actual implementations and data before declaring elements non-null.

### 5.1. A Non-Null Wrapper Can Still Represent Absence of a Result

A non-null `Optional<Account>` does not mean an `Account` is always present. It can still be `Optional.empty`.

Do not add `@Nullable Optional<Account>` to represent not-found if the contract already uses `Optional.empty`. Doing so creates an extra absence state that callers have to handle.

Similarly, a non-null `Mono` can complete empty. Do not change it into a null publisher reference just because the query matches no entity.

With Reactor, a nullable annotation on a type argument does not alter the rule that signals never emit null values. Keep absence representations aligned with reactive APIs rather than treating JSpecify as a mechanism to pass null through every wrapper.

## 6. Arrays and Varargs: Changing Imports Can Change the Contract

### 6.1. Nearly Identical Syntax with Different Meaning

In 3.x code using Spring `Nullable`:

~~~java
import org.springframework.lang.Nullable;

public interface LegacyAliases {

    @Nullable
    String[] aliases();
}
~~~

The annotation on the return declaration expresses that the array reference may be null. When migrating to JSpecify, do not merely swap the import and keep the same placement without checking.

In a `NullMarked` scope, the following signature using JSpecify:

~~~java
import org.jspecify.annotations.Nullable;

public interface Aliases {

    @Nullable String[] aliases();
}
~~~

instead marks the **`String` elements** nullable; the array itself is non-null by default.

If you need a nullable array reference with non-null elements:

~~~java
String @Nullable [] aliases();
~~~

If both the array and its elements may be null:

~~~java
@Nullable String @Nullable [] aliases();
~~~

This difference comes from `TYPE_USE`, not a database change. Spring's migration guide also notes that annotation placement on arrays/varargs must be adjusted to preserve intent. [Migrating Spring null-safety annotations](https://docs.spring.io/spring-framework/reference/core/null-safety.html#migrating-from-spring-null-safety-annotations).

### 6.2. Array Reading Table in NullMarked

| Return Type Signature | Can the array be null? | Can elements be null? |
| --- | --- | --- |
| String[] | No | No |
| String @Nullable [] | Yes | No |
| @Nullable String[] | No | Yes |
| @Nullable String @Nullable [] | Yes | Yes |

If the 3.x contract did not describe element nullness, choosing one of the new signatures is also a contract-completion decision. Do not declare elements non-null merely because there was no element annotation previously.

Fixtures should distinguish:

~~~text
null
new String[0]
new String[] { "Lan" }
new String[] { null }
~~~

Each shape is a distinct data case to verify against the chosen contract.

### 6.3. Varargs Have the Same Two Nullness Dimensions

Inside a `NullMarked` scope:

~~~java
void acceptNullableElements(@Nullable String... aliases);

void acceptNullableArray(String @Nullable ... aliases);
~~~

The first method allows null elements but not a null varargs array reference. The second allows a null array reference while regular elements are non-null.

When implementing, handle the states permitted by the API properly. An annotation permitting null does not automatically generate null-handling code inside the method body.

## 7. Generics: Examine Type Arguments and Upper Bounds

### 7.1. Do Not Equate List<T> with List<String>

With a concrete type like `String` inside `NullMarked`, the default meaning is usually easy to read. With `T`, you must examine whether `T` can be substituted with a nullable type.

A default generic class in a null-marked context:

~~~java
import org.jspecify.annotations.NullMarked;

@NullMarked
public final class RequiredBox<T> {

    private final T value;

    public RequiredBox(T value) {
        this.value = value;
    }

    public T value() {
        return value;
    }
}
~~~

The implicit upper bound of `T` is `Object`; in this context, that bound does not include null. If the design needs to accept nullable type arguments, an appropriate bound must be declared.

~~~java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
public final class Box<T extends @Nullable Object> {

    private final T value;

    public Box(T value) {
        this.value = value;
    }

    public T value() {
        return value;
    }
}
~~~

In `Box`:

- `Box<String>` binds to a non-null `String` value.
- `Box<@Nullable String>` permits a `String` value or null.
- `T` follows the nullness of the type argument; not every `T` automatically becomes permanently nullable or non-null.

That is why you should not add `@Nullable` to every `T` just to "fix" generic warnings. Preserve the relationship between inputs, fields, and results. [Type variable cases in the NullMarked API](https://jspecify.dev/docs/api/org/jspecify/annotations/NullMarked.html).

### 7.2. Generic Base Repositories Can Expose New Contracts

Suppose an application has a generic base repository or fragment. When upgrading to a more strictly annotated 4.x API, the compiler or checker may uncover:

- Extension type parameters that are broader than the new bound.
- Implementations returning nullable values where the interface requires non-null.
- Mappers allowing null even though the resulting collection declares non-null elements.
- A method accepting an arbitrary `T` yet assigning null to `T` contrary to design.

How to fix this depends on the extension's semantics. It may require constraining bounds or expressing nullable type arguments in the right places; do not use raw types and casts merely to silence diagnostics.

JSpecify defines specific semantics for type variables and nullness projections. If a library has complex generic APIs, consult the specification instead of extrapolating rules from a `String` example. [JSpecify nullness specification](https://jspecify.dev/docs/spec/).

## 8. Overrides Must Preserve the Interface Contract

Annotations on a parent method should not be assumed to appear automatically on every overriding declaration under every metadata reader.

JSpecify API example:

~~~java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
public interface NameFormatter {
    String normalize(@Nullable String raw);
}
~~~

An implementation preserving the same contract:

~~~java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
public final class DefaultNameFormatter implements NameFormatter {

    @Override
    public String normalize(@Nullable String raw) {
        return raw == null ? "" : raw.trim();
    }
}
~~~

If the implementation omits `@Nullable` on parameter `raw` within a `NullMarked` scope, that declaration no longer expresses acceptance of null like the parent API.

By substitution principles:

- Do not narrow the set of arguments an implementation accepts relative to the parent contract.
- Do not widen a return value to nullable if callers of the parent API are promised non-null.
- If you only intend to override the implementation while keeping API nullness unchanged, repeat the necessary nullable declarations.
- An intentional contract change must be evaluated as an API change, not just a style edit.

For repository fragments, custom base repositories, or converters, inspect both interfaces and implementations. Looking only at the public repository declaration can miss an implementation returning null.

## 9. Kotlin: The Same Java API Can Become Better Defined

### 9.1. Platform Types Are Not Explicit Nullable Contracts

Kotlin can view a Java reference lacking nullness information as a platform type, commonly shown by IDEs using the `T!` notation.

Once nullness information is understood, Java APIs translate into corresponding Kotlin non-null or nullable types. The fact that a Kotlin snippet previously compiled does not prove the earlier Java API was always null-safe.

Java example in a `NullMarked` scope:

~~~java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
public interface DisplayNameLookup {

    String requiredName();

    @Nullable String optionalName();
}
~~~

A Kotlin caller can handle it:

~~~kotlin
fun describe(lookup: DisplayNameLookup): String {
    val required: String = lookup.requiredName()
    val optional: String? = lookup.optionalName()

    return required + " / " + (optional ?: "(not set)")
}
~~~

If a caller invokes `lookup.optionalName().length` without checking, diagnostics can appear at compile time instead of waiting for a runtime `NullPointerException`. This is a more clearly visible contract, not necessarily Java code newly producing nulls.

### 9.2. JSR-305 and JSpecify Have Different Diagnostic Mechanisms

In 3.x projects, Kotlin configuration often included an option for handling JSR-305, such as:

~~~text
-Xjsr305=strict
~~~

When APIs move to JSpecify, do not assume that option controls JSpecify as well.

Kotlin has its own option:

~~~text
-Xjspecify-annotations=strict
~~~

The `strict`, `warn`, and `ignore` levels must be understood according to the actual compiler. Current Kotlin documentation describes `strict` as the default for JSpecify; do not apply conclusions about current compiler defaults to an older unverified toolchain. [Kotlin Java interop and JSpecify](https://kotlinlang.org/docs/java-interop.html#jspecify-support).

Switching everything to `ignore` may make a migration compile faster, but it also hides contracts that need attention. If a softer level is used temporarily, track what remains unchecked and maintain a plan to finish it.

### 9.3. Generic Overrides in Kotlin Must Also Consider Bounds

When implementing a Java generic API, Kotlin needs to preserve the non-null/nullable constraints published by the API's type parameters.

Do not turn every `T` into `T?` or insert `!!` everywhere just to eliminate errors. Determine:

- Which default scope the Java declaration has.
- Whether the type argument permits null.
- Whether bounds on the interface and implementation are compatible.
- Whether a nullable result requires changing the contract or handling absence.

A `!!` may simply shift the failure from compile time to runtime without addressing the source of null data.

## 10. Repository Runtime Checks Differ from Static Nullness Analysis

### 10.1. JSpecify Does Not Automatically Instrument Every Method

JSpecify defines annotations and semantics. For a Java build to reject violations, a properly configured checker/tooling is required. IDE diagnostics and build errors are also two different levels of enforcement.

Plain `javac` does not automatically convert every non-null declaration into null checks at the start of a method. Hand-written methods must still honor the contracts they publish.

On the Spring Data side, repository infrastructure can read metadata and add appropriate invocation checks. That is framework behavior, not an intrinsic effect of JSpecify annotations on arbitrary objects.

### 10.2. The Validator Is Not a Deep Validator of the Entire Object Graph

In the 4.0.0 implementation, `NullnessMethodInvocationValidator` checks invocation arguments and return values according to resolved nullness. That mechanism is not a recursive traversal of every field, list element, or future publisher payload. [NullnessMethodInvocationValidator 4.0.0](https://github.com/spring-projects/spring-data-commons/blob/4.0.0/src/main/java/org/springframework/data/util/NullnessMethodInvocationValidator.java).

Therefore:

| Observation | Insufficient to Conclude |
| --- | --- |
| Repository returns a non-null List | Every element and inner field is valid |
| Repository returns a non-null Optional | The Optional always holds a value |
| Method returns a non-null Mono | The query already ran or the publisher will emit an entity |
| Domain object is non-null | All required properties in the store are valid |
| Static checker reports no errors | There are no unannotated boundaries or legacy data violating the contract |

To validate payloads, mapping, and source data, tests are needed at the appropriate layer.

### 10.3. JSpecify Scope Does Not Equal Proxy Validator Activation Condition

JSpecify defines `NullMarked` at multiple scopes. The condition a Spring Data version uses to attach a validator to a repository proxy is an integration detail that must be verified separately.

Implementing `package-info` in the repository package follows the guide and is an explicit declaration for both tools and infrastructure. If you only annotate a class/method elsewhere, do not assume every corresponding runtime validation path is enabled identically.

`RepositoryFactorySupport` 4.0.0 decides whether to add the validator based on nullness infrastructure support. Tests must go through the repository proxy if you want to prove that mechanism operates. [RepositoryFactorySupport 4.0.0](https://github.com/spring-projects/spring-data-commons/blob/4.0.0/src/main/java/org/springframework/data/repository/core/support/RepositoryFactorySupport.java).

### 10.4. 3.x Releases Are Not a Single Immutable Implementation Block

The 3.5 line changed the organization of validator classes compared to earlier lines. When writing extensions that touch infrastructure APIs or expect a specific exception, check the actual version.

Do not reason that "because a class named `NullnessMethodInvocationValidator` exists, all 4.x JSpecify semantics are already present." The validator code in 3.5.0 and 4.0.0 uses detection mechanisms that are not completely identical. [Validator 3.5.0](https://github.com/spring-projects/spring-data-commons/blob/3.5.0/src/main/java/org/springframework/data/util/NullnessMethodInvocationValidator.java).

Using JSpecify in application APIs, compiler annotation reading, and framework runtime enforcement are three things that must be verified separately during a staged migration.

## 11. NullUnmarked Supports Gradual Migration, Not "Everything Is Nullable"

If a legacy area cannot be fully reconciled yet, JSpecify provides `NullUnmarked` to revert to unspecified nullness for unannotated type usages in that scope.

~~~java
import org.jspecify.annotations.NullUnmarked;

@NullUnmarked
public interface LegacyNameSource {
    String findRaw(String key);
}
~~~

The signature above neither promises the result is always non-null nor explicitly publishes a nullable contract like `@Nullable String`. It represents an area lacking nullness information, not a declaration that everything should be treated as annotated `@Nullable`.

`NullMarked` and `NullUnmarked` apply according to the innermost enclosing scope. They support incremental migration, yet unfinished areas must be tracked rather than scattering `NullUnmarked` everywhere to avoid diagnostics. [NullUnmarked API](https://jspecify.dev/docs/api/org/jspecify/annotations/NullUnmarked.html).

### 11.1. Place a Clear Boundary Before New APIs

Example of an application adapter deliberately redefining the result:

~~~java
import java.util.Objects;

import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
public final class NameReader {

    private final LegacyNameSource source;

    public NameReader(LegacyNameSource source) {
        this.source = Objects.requireNonNull(source);
    }

    public @Nullable String findName(String key) {
        String raw = source.findRaw(key);

        if (raw == null || raw.isBlank()) {
            return null;
        }

        return raw;
    }
}
~~~

The new API states clearly:

- `key` is a non-null input by contract.
- The result may be null.
- Blank strings are converted into absence by an adapter decision.

That is application logic, not an automatic behavior of `NullMarked`. Turning blank into null must also match business requirements; do not apply it to all data merely for migration convenience.

### 11.2. Do Not Mix Annotations by Short Name Alone

During gradual migration, packages may use two different annotation systems. Know which system each import belongs to.

Two imports both named `Nullable` in one compilation unit can create ambiguity. Even if the code compiles, a leftover legacy import can cause annotation placement to be interpreted differently from the new intent.

Do not place both Spring `Nullable` and JSpecify `Nullable` on the same declaration "just to be sure every tool understands." Choose a contract intentionally and inspect the actual toolchain of that package.

## 12. Data Contracts Must Be Reconciled Separately

### 12.1. Java Nullable, Kotlin Nullable, and Schema Are Three Perspectives

Suppose legacy data has a null `displayName`. A new Java/Kotlin model declaring `displayName` non-null can expose a failure during materialization, even if callers never pass null into the repository.

Ask:

1. Is that null valid in the business domain or invalid data?
2. Does the current schema permit null?
3. Does the query select the right fields/aliases?
4. Which converter or constructor creates the object?
5. Does the new contract require nullable, data migration, or rejecting the data?

Adding JSpecify `Nullable` does not alter the schema. Adding a `NOT NULL` column does not automatically update the API signatures callers read.

If mapping annotations are used to generate DDL in one environment, you still need to confirm the actual schema in environments using separate migrations. Java API nullness does not substitute for proof that data was migrated.

### 12.2. ID, Version, and Auditing Have Lifecycles

In Spring Data, some metadata may not have a value yet at a given stage of an entity's lifecycle:

| Property | Question to Verify |
| --- | --- |
| Store-generated ID | Is it null before save, and from which instance is the value read after save? |
| Version | How does the module detect new entity state? |
| Created/modified date | When do callbacks/auditing populate the value? |
| Auditor | Can there be cases where no actor is identifiable? |
| Newly added legacy field | Can old data missing the field be read validly? |

Do not change a nullable `Long` to primitive `long` with default `0` just to suppress nullable warnings. Doing so can alter persistence state or business semantics.

With immutable models, the return value of `save` may be the instance needed to read the assigned ID/version. An unchanged field on the input object does not by itself prove the new nullability is wrong.

Contracts must reflect the states the application genuinely permits. You can separate an input data type from a post-save snapshot type if that yields a clearer design than one type trying to represent every stage.

### 12.3. Projections and DTOs Must Also Reflect the Data Source

A projection reading a nullable field does not become safe merely because the repository method has a non-null outer result.

If a query fails to select enough columns, adding `Nullable` to the DTO can mask a query bug instead of representing valid data. Distinguish:

~~~text
Field selected and its actual value is null
    differs from
Field not provided by the query
    differs from
Incorrect converter or alias mapping
~~~

Each case has a different fix.

## 13. Dependencies and Tools Must Read the Same Contract

JSpecify is published under the artifact `org.jspecify:jspecify`; documentation uses annotation version 1.0.0 as an example. When a project uses dependency management, align with the managed combination instead of upgrading a single framework component on its own.

The JSpecify guide recommends not hiding annotations from consumers and keeping annotations available at runtime. For libraries exposing APIs, the consumer classpath is just as important as the internal compilation classpath. [Using JSpecify annotations](https://jspecify.dev/docs/using/).

Identify:

| Component | What You Need to Know |
| --- | --- |
| Java compiler/checker | Does it perform nullness analysis, and over what scope? |
| IDE | Does it read JSpecify the same way as the build? |
| Kotlin compiler | Version and diagnostic level for JSR-305/JSpecify |
| Spring Data/Framework | Does runtime read metadata and activate the appropriate validator? |
| Library artifact | Are annotations and default scopes preserved and visible to consumers? |
| Native/AOT artifact | Have required checks and mappings been verified? |

A clean Java build while the IDE still warns may simply mean the build has not enabled a checker. A Kotlin consumer failing after a library upgrade may be reading a more accurate contract than before.

If custom code reads annotations via reflection, remember type-use annotations may need to be read from `AnnotatedType` rather than only from declaration annotations. Do not write a scanner that only looks for an annotation named `Nullable` on methods and assume it fully supports JSpecify generics and arrays.

## 14. A Verifiable Migration Process

### Step 1: Lock Down the Two Version Combinations to Compare

Record the actual Spring Data, Framework, Boot if applicable, JDK, Kotlin, and nullness checker versions.

For an application or library supporting multiple release lines, distinguish:

- Which source code must compile with the 3.x combination.
- Which source code/artifacts target the 4.x combination.
- Which Java/Kotlin consumers need verification.
- Which backends and mapping paths fall within the test scope.

Do not infer dependencies from folder names or documentation for another version.

### Step 2: Write Down the Contract Before Changing Annotations

For each important API, determine:

~~~text
Parameter: required or nullable?
Outer return: required, nullable, or wrapper?
Element/type argument: can it be null?
Array/container: can the reference be null?
Absence: empty, null, or exception?
Data boundary: where could null values originate?
~~~

This is information for evaluating changes, without needing to invent new runtime metadata in the application.

### Step 3: Choose NullMarked Scopes Deliberately

Start with packages or APIs that can be reconciled clearly. Check subpackages separately, generated code, implementations, and legacy areas.

If using `NullUnmarked` temporarily, limit its scope and clearly identify what lacks a contract. Do not flip the entire codebase to a stricter default and then add broad suppressions just to pass the build.

### Step 4: Migrate Declarations and Type-Use Positions by Meaning

Verify separately:

- Scalar parameters/returns.
- Fields.
- Collection outer and elements.
- Array/varargs outer and elements.
- Generic upper bounds.
- Interfaces and method overrides.

Arrays are where simply swapping imports easily changes semantics. Generics are where intuitive edits easily break type relationships.

### Step 5: Update Implementations and Callers

Necessary changes may include:

- Handling nullable results at callers.
- Using the right `Optional`/empty representation for the API.
- Preserving null cases in overriding implementations.
- Fixing converters or queries that do not supply complete data.
- Normalizing or migrating data when invariants genuinely require it.
- Adjusting generic bounds to match the contract instead of using raw types to bypass checks.

Do not invent a fake default value just to turn null into a valid object. For example, generating a creation timestamp on read does not preserve auditing history.

### Step 6: Run Different Verification Layers

| Layer | What Is Verified |
| --- | --- |
| Java static analysis | Implementations and call sites obey annotations |
| Kotlin consumer compilation | Nullable/non-null/generics are interpreted properly |
| Unit tests | Null/absence handling logic in helpers/adapters |
| Repository integration | Proxies, queries, wrappers, and mapping per store |
| Data migration tests | Legacy data transitions cleanly to the new contract |
| AOT/native tests when in scope | Optimized artifacts retain required behavior |

Passing one layer does not replace another. These steps describe migration work when applied to a project; they are not a report that the illustrative snippets in this lesson were executed.

## 15. Nullability Test Matrix for Repositories and Consumers

A useful test suite should reflect the chosen contracts:

| Scenario | Expectation to Verify |
| --- | --- |
| Non-null parameter receives valid value | Query takes the expected path |
| Nullable parameter receives null | Contract accepts it and query has expected semantics |
| Non-null parameter passed null from Java boundary | Runtime rejects at the right layer when validator applies |
| Query with no result, nullable return | Returns null per contract |
| Query with no result, Optional return | Returns Optional.empty |
| Query with no result, required return | Throws error per verified configuration/version |
| Collection with no elements | Returns empty collection per repository API |
| Collection containing null elements | Accepted or rejected at the designated layer |
| Null array vs. array with null elements | Two type-use contracts are not confused |
| Fragment/converter overrides | Parameter and return contracts are preserved |
| Kotlin consumer using nullable result | Compiler requires appropriate handling |
| Legacy data with null/missing fields | Mapping and migration policy behave properly |

### 15.1. Compile Tests and Runtime Tests Construct Inputs Differently

A negative compile test that intentionally passes nullable to a non-null parameter will not belong to the same source set expected to build cleanly.

Similarly, a runtime test intending to pass null from a Java boundary into a repository must be structured so static checks do not block that negative fixture before the test runs.

Do not disable the checker across the entire project just to create one negative test. Use a test fixture or boundary designed for that purpose while still checking production policies within their proper scope.

### 15.2. Do Not Assert Only a Generic Exception Type

An assertion checking "some `RuntimeException`" can pass due to a connection or mapping error rather than a nullability violation.

Identify:

- Which invocation under test actually goes through the proxy.
- Which input/fixture condition produces null.
- Whether the error comes from the validator, converter, constructor, or store.
- Whether absent results are represented appropriately.

If code catches a specific Spring Data exception, verify against the exact version and execution path instead of assuming from a shared validator class. A subclass or module can determine the final error type the caller receives.

## 16. AOT and Native: Same Contract, One More Environment to Verify

Spring AOT analyzes the application context at build time and shifts part of discovery/decision logic ahead of runtime. It does not prove all input values and store data will comply with nullness annotations. [Spring AOT overview](https://docs.spring.io/spring-framework/reference/core/aot.html).

Therefore:

- Successful AOT processing does not replace static nullness analysis.
- Successful static analysis does not replace mapping tests on the native artifact.
- JSpecify annotations do not automatically generate runtime hints for arbitrary custom reflection.
- A library supporting normal JVM execution does not automatically carry full behavioral proof on native image.

If the application falls within AOT/native scope, re-run key null/absence scenarios on the corresponding artifact: required parameters, nullable results, `Optional.empty`, empty collections, DTOs with nullable fields, and custom converters.

If only the native artifact fails, identify what metadata or reflective access is actually needed before changing null contracts. Do not add `Nullable` to every field to mask an AOT configuration error.

## 17. Common Migration Mistakes

| Symptom | Cause to Examine | Resolution |
| --- | --- | --- |
| Array changes meaning after swapping import | Nullable shifted from declaration to type-use | Place annotation at the right array level |
| Subpackage still has platform types | Defaults do not propagate by package name | Check subpackage scope |
| New override triggers warnings | Parameter/return contract no longer matches | Preserve parent API nullness |
| List is non-null but caller fails on elements | Outer and element nullness were conflated | Reconcile type arguments and data |
| Generic extension fails to compile | Extension bounds conflict with API | Fix bounds according to semantics |
| Kotlin needs nullable handling after upgrade | Nullness info is read more accurately | Fix call sites or fix incorrect contracts |
| Java build reports no clear violations | Build has not enabled a checker | Verify tooling rather than inferring from javac |
| NullUnmarked treated as Nullable | Unspecified interpreted as explicitly nullable | Complete contracts per scope |
| Runtime still receives invalid payloads | Validator only checks certain boundaries | Check mapping and data contents |
| Tests pass yet legacy data cannot be read | Fixtures lack legacy null/missing values | Add migration/mapping scenarios |

Deprecating legacy annotations does not mean all old code immediately disappears or all legacy metadata is ignored by the framework. It defines the new API direction; migration must still rely on semantics and the specific version combination.

## 18. Self-Check Questions

1. How does `NonNullApi` differ from `NullMarked` in information scope?
2. Why is changing the `Nullable` import insufficient to preserve an array contract?
3. How does `List<@Nullable Account>` differ from `@Nullable List<Account>`?
4. Does `NullUnmarked` mean every parameter and return value is explicitly nullable?
5. Why must a generic `T` be read alongside its upper bound?
6. When overriding a nullable parameter, what problem can omitting the annotation under `NullMarked` cause?
7. Does the JSR-305 compiler option automatically control Kotlin's JSpecify diagnostics?
8. What does a repository returning a non-null collection fail to prove about individual elements?
9. Why does JSpecify not replace `NOT NULL` schemas or legacy data testing?
10. When should ID/version/auditing be nullable by lifecycle instead of adding a fake default?
11. What does successful AOT processing fail to prove about nullability?
12. Which layers of evidence are needed to conclude that a 3.x-to-4.x migration preserves contracts?

Reconciling nullability during a version transition requires preserving API and data meaning while leveraging JSpecify's precision at type-use positions. Clear scopes, contract-compliant implementations, verified Kotlin consumers, and tests through real repositories/stores prevent a migration that only swaps annotations on the surface.

# Package Scope, Type Use, and Annotation Inheritance

A nullability annotation is meaningful only when you know which annotation set it belongs to, which position it applies to, and which default scope is active. The same short name `@Nullable` can behave differently if imported from different libraries.

In the **Null and nullability** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), this lesson explains three topics: package scope, annotations on each type usage, and contracts during inheritance or overriding. The goal is to read repository, projection, and adapter signatures accurately while keeping null contracts clear during refactoring.

## 1. Identify the Annotation Set Before Reading Meaning

There are two common declaration styles across Spring generations:

| Declaration style | Representative annotations | Key characteristics to remember |
| --- | --- | --- |
| JSpecify | `org.jspecify.annotations.NullMarked`, `Nullable`, `NonNull`, `NullUnmarked` | Provides scope annotations and type-use annotations, able to express type components. |
| Earlier Spring nullability | `org.springframework.lang.NonNullApi`, `NonNullFields`, `Nullable`, `NonNull` | Package defaults for API/fields and declaration-level annotations; lacks the same generic-element expressiveness as JSpecify. |

Spring Framework 7 and Spring Data 4 adopt JSpecify in the newer nullability declaration approach; the older `org.springframework.lang` annotation set is directed toward replacement by JSpecify. For projects on other versions, apply the approach supported by that version. See [Spring Data Commons — Null Handling](https://docs.spring.io/spring-data/commons/reference/repositories/null-handling.html).

The type-use examples in this lesson use the import:

```java
import org.jspecify.annotations.Nullable;
```

Do not replace it with `org.springframework.lang.Nullable` and assume generic and array syntax still carry the same meaning.

This lesson does not require every project to change versions. When reading a codebase, start with the existing imports and nullability configuration.

## 2. Package Annotations Apply to the Exact Declared Package

With JSpecify, you can set a default in `package-info.java`:

```java
@NullMarked
package com.example.ticket.repository;

import org.jspecify.annotations.NullMarked;
```

This declaration applies a default to type usages within the `com.example.ticket.repository` package scope, unless a closer declaration changes the scope.

It does not automatically cover every package sharing a name prefix.

Assuming no other default annotations exist on the module, type, or method:

| Package of an interface | Covered by the snippet's default? |
| --- | --- |
| `com.example.ticket.repository` | Yes. |
| `com.example.ticket.repository.internal` | No. |
| `com.example.ticket.repository.custom` | No. |
| `com.example.ticket.service` | No. |

In Java, parent/child-like package naming relationships do not create annotation inheritance. If you want a subpackage to share the same default, declare the appropriate scope for that subpackage or use another enclosing scope supported by your tooling.

Package rules and `@NullMarked` scopes are explained in the [JSpecify Nullness User Guide](https://jspecify.dev/docs/user-guide/).

### Moving a File Can Change the Contract While the Signature Looks Identical

Consider:

```java
Ticket lookup(String externalRef);
```

In a null-marked package, for this concrete type, the default signature states that both the input and return value are non-null.

If the interface is moved to an unmarked package with no other scope annotation, that exact line of code no longer provides the same default. Nullness can become unspecified.

Therefore, package refactoring is not merely updating import names. Inspect `package-info.java`, type/method annotations, and the guarantees callers rely on.

## 3. Closer Scopes and NullUnmarked

JSpecify allows declaring scopes on types or methods in addition to packages. Among enclosing scopes, the nearest `NullMarked` or `NullUnmarked` declaration determines the default context.

Example of a Java interface acting as a gateway, rather than a list of query methods for framework name derivation:

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.NullUnmarked;
import org.jspecify.annotations.Nullable;

@NullMarked
public interface TicketGateway {

    Ticket require(String externalRef);

    @Nullable Ticket lookup(String externalRef);

    @NullUnmarked
    Ticket legacyLookup(String externalRef);
}
```

How to read it:

| Method | externalRef parameter | Return value |
| --- | --- | --- |
| `require` | Non-null by the type's default. | Non-null by the type's default. |
| `lookup` | Non-null by the type's default. | May be null due to explicit annotation. |
| `legacyLookup` | Unspecified by JSpecify defaults on this method. | Unspecified by JSpecify defaults on this method. |

`@NullUnmarked` does not mean “everything is declared nullable”. It returns the scope to unspecified nullness for positions lacking explicit information.

This distinction helps when adopting legacy code incrementally: an unknown contract differs from a promise that callers are allowed to pass null.

There is also no need to place `@NonNull` on every concrete type already covered by a non-null default. Use explicit annotations when they clarify a necessary case, rather than repeating the default on every line.

Details on nearest enclosing scopes are described in the [JSpecify NullMarked declaration](https://github.com/jspecify/jspecify/blob/main/src/main/java/org/jspecify/annotations/NullMarked.java).

## 4. Type Use: Nullable on Container Differs from Nullable on Element

Type-use annotations attach to a specific use of a type. With generics, one signature has multiple type positions that must be read independently.

In a `@NullMarked` context, consider these forms used as return types, parameters, or fields:

| Type form | List reference | Ticket element in List |
| --- | --- | --- |
| `List<Ticket>` | Non-null. | Non-null. |
| `@Nullable List<Ticket>` | May be null. | Non-null. |
| `List<@Nullable Ticket>` | Non-null. | May contain null elements. |
| `@Nullable List<@Nullable Ticket>` | May be null. | May contain null elements. |

Example interface serving data imported from an external source:

```java
import java.util.List;

import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
interface ImportedTicketSource {

    List<Ticket> readValidated();

    @Nullable List<Ticket> readOptionalBatch();

    List<@Nullable Ticket> readBatchWithMissingSlots();
}
```

The three methods have three contracts:

- `readValidated`: a List is present and each element is a non-null Ticket.
- `readOptionalBatch`: the batch itself may be absent.
- `readBatchWithMissingSlots`: the batch exists, but some slots may be null.

Callers of `readBatchWithMissingSlots` do not need to check whether the List is null per the contract, yet they must handle null when reading individual elements.

An annotation placed on List does not automatically penetrate every type inside List. Conversely, an annotation on Ticket inside `<...>` does not make the List itself nullable.

### Applying to Query Methods

A query returning `List<Ticket>` does not need to change to `List<@Nullable Ticket>` just because no records might match. Having no records is normally represented by an empty List, not a List containing null elements.

If a custom adapter genuinely has a notion of “empty slots”, document that separate contract like the import-source example. Do not accidentally carry that meaning into query collections.

## 5. Arrays and Qualified Type Names Require Attention to Annotation Position

### Null on the Array vs. Null on the Element

In a null-marked context:

| Type form | Can the array be null? | Can an element be null? |
| --- | --- | --- |
| `Ticket[]` | No. | No. |
| `@Nullable Ticket[]` | No. | Yes. |
| `Ticket @Nullable []` | Yes. | No. |
| `@Nullable Ticket @Nullable []` | Yes. | Yes. |

This can be expressed in signatures:

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
interface ImportedTicketArrays {

    @Nullable Ticket[] nullableElements();

    Ticket @Nullable [] nullableArray();

    @Nullable Ticket @Nullable [] nullableArrayAndElements();
}
```

On the first line, `@Nullable` stands before `Ticket`, so it applies to the element type. On the second line, the annotation stands before the array brackets, so it applies to the array reference.

Therefore, reading `@Nullable Ticket[]` as “a nullable array” misreads the contract in this example.

### Fully Qualified Type Names

With a fully qualified type name, the type-use annotation for the type must appear after the final dot:

```java
java.util.@Nullable List<Ticket> legacyRead();
```

Similarly, for a nested type, the placement form is:

```text
Outer.@Nullable Inner
```

The key point is that the annotation must attach to the type you want to describe, not accidentally to the package name or outer enclosing type.

Generic, array, and fully qualified type syntax is illustrated in [Spring Framework — Null-safety](https://docs.spring.io/spring-framework/reference/core/null-safety.html).

The examples in this lesson place annotations in signatures or type positions recognized by JSpecify. Do not assume every position where Java syntax allows an annotation—such as the base type of a local variable or a cast—carries identical JSpecify semantics.

## 6. Type Variables Must Be Read Through Bounds and Type Arguments

With custom generics, you cannot always simplify the rule to “every T in null-marked code is guaranteed non-null”.

Example:

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
interface ValueBox<T extends @Nullable Object> {

    T get();
}
```

The bound permits type arguments with nullable nullness. The return type `T` retains the nullness information from the type argument supplied.

Two usages carry different meanings:

```text
ValueBox<Ticket>
ValueBox<@Nullable Ticket>
```

In the second form, the retrieved value may be null. The interface having `@NullMarked` does not erase the nullable information of the type argument.

This is **parametric nullness**: nullness information follows the type substituted into the type variable. When designing base repositories or generic wrappers, inspect bounds, type arguments, and explicit annotations rather than looking solely at package annotations.

Rules for type variables and type components are defined in the [JSpecify Nullness Specification](https://jspecify.dev/docs/spec/).

## 7. Inheriting Contracts Does Not Mean Copying Annotations

Distinguish three things:

1. A class or interface declared inside a null-marked scope.
2. A type inheriting members from another type.
3. A new method overriding or redeclaring a previous method.

An inner nested class can lie within the lexical scope of its enclosing class. A subclass in a separate file does not automatically lie within the lexical scope of its parent class merely because of the `extends` keyword.

If a method is not redeclared, the inherited member still has its original declaration from which to read the contract. When overriding, the new declaration must express the proper contract via annotations and defaults at the new location.

### Example: Preserving a Nullable Contract When Overriding

Suppose a gateway declares that not finding a ticket may return null:

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
interface TicketLookup {

    @Nullable Ticket find(String externalRef);
}
```

An adapter using an Optional-returning repository:

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class TicketLookupAdapter implements TicketLookup {

    private final TicketRepository repository;

    TicketLookupAdapter(TicketRepository repository) {
        this.repository = repository;
    }

    @Override
    public @Nullable Ticket find(String externalRef) {
        return repository.findByExternalRef(externalRef)
            .orElse(null);
    }
}
```

The `@Nullable` annotation is restated on the return type of the overriding method. If omitted inside the null-marked class, the new declaration receives a non-null default for Ticket, even though the body can still return null.

That is an inconsistency to detect and fix, not something annotations on the interface will copy over to rescue.

Spring advises preserving JSpecify annotations on overriding methods when you want to maintain the same nullability semantics. Whether override relationships are inferred or checked also depends on the analysis tools in use.

### Java's Inherited Does Not Solve This

`java.lang.annotation.Inherited` is a meta-annotation for looking up class annotations via superclasses. It does not copy parameter or return-type annotations onto overriding methods, and it does not propagate annotations from interfaces to implementing classes.

See [Java API — Inherited](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/Inherited.html).

Do not treat the word “inheritance” in API design as proof that annotation metadata appears intact on every new declaration.

## 8. When Overriding, Preserve Contract Substitutability

Callers using the parent interface must be able to continue using child implementations according to the published contract.

For the same base data type:

| Contract on base method | Change on overriding method | Substitutability assessment |
| --- | --- | --- |
| Parameter accepts null. | New parameter rejects null. | Narrows input; can break the contract. |
| Parameter requires non-null. | Implementation also handles null. | Widens input; can remain compatible. |
| Result guaranteed non-null. | New result may be null. | Weakens promise to callers. |
| Result may be null. | Implementation always returns non-null. | Strengthens promise; can remain compatible. |

This is a contract assessment, not a statement that standard Java compilation rejects all nullability mismatches.

For example, if an interface permits:

```java
List<Ticket> search(@Nullable String query);
```

an implementation must not blindly dereference `query` as guaranteed non-null. A valid caller under the interface has the right to pass null.

Conversely, if an interface promises a non-null List return, an implementation must not return null when there are no results; an empty List preserves that contract.

Explicit annotations, analysis tools, and behavioral verification must align. Compiling cleanly as an override does not prove it preserves the null contract.

## 9. A Repository with an Explicit Null Contract

The following example uses JSpecify with a Spring Data version that supports it:

```java
package com.example.ticket.repository;

import java.util.List;
import java.util.Optional;

import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;
import org.springframework.data.repository.CrudRepository;

@NullMarked
public interface TicketRepository extends CrudRepository<Ticket, Long> {

    Optional<Ticket> findByExternalRef(String externalRef);

    @Nullable Ticket findTicketByExternalRef(String externalRef);

    List<Ticket> findByStatus(TicketStatus status);
}
```

Assume `Ticket` is mapped, has `externalRef` and `status`, and single-result queries satisfy cardinality expectations.

How to read it:

- Concrete String and TicketStatus parameters default to non-null.
- `findByExternalRef` returns a non-null Optional; not found is expressed by Optional empty.
- `findTicketByExternalRef` permits the return value to be null.
- `findByStatus` returns a non-null List, with non-null Ticket element type per the JSpecify declaration.

The two lookup-by-externalRef methods use distinct names to illustrate two contract forms. You cannot declare two methods in Java differing only by return type with the same name and parameter list.

Annotations on results do not alter query conditions. `@Nullable` on a parameter likewise does not mean “skip the condition when receiving null”; query meaning still belongs to the module and query definition.

### Projections and Getter Types

For a projection supported by the module, you can express a missing property on a getter:

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
interface TicketSummary {

    Long getId();

    @Nullable String getAssigneeName();
}
```

This is a getter contract permitted to return null. It does not create mappings automatically, does not guarantee every store supports the same projection mechanism, and does not make every other field on the object nullable.

## 10. If a Project Uses the Earlier Spring Annotation Set

With the `org.springframework.lang` model, a package may declare:

```java
@NonNullApi
package com.example.ticket.repository;

import org.springframework.lang.NonNullApi;
```

`@NonNullApi` sets defaults for API parameters and return values. It is not automatically a non-null default for fields; `@NonNullFields` is a separate annotation for that purpose.

Example method with this annotation set:

```java
import org.springframework.lang.Nullable;

@Nullable
Ticket findTicketByExternalRef(String externalRef);
```

In this older declaration style, the annotation describes the method's return value. Do not take `List<@Nullable Ticket>` syntax from a JSpecify example while keeping `import org.springframework.lang.Nullable`: the older annotation set does not provide the same type-use capability for generic arguments.

These limitations are noted in [Spring Framework 6.2 — Null-safety](https://docs.spring.io/spring-framework/reference/6.2/core/null-safety.html).

When switching annotation sets, re-read the contract at every position:

- Does the default currently apply to APIs or also fields?
- Does an annotation before an array refer to the array or its elements?
- Were generic arguments previously described explicitly?
- Do overriding methods need annotations restated?
- Do tooling and runtime infrastructure recognize the new annotation set?

Do not treat changing imports as a text replacement that always preserves semantics.

## 11. Separating Java Contracts, Runtime Checks, and Storage Constraints

The following three layers can work together, yet do not replace one another:

| Layer | Role |
| --- | --- |
| Nullability annotations | Describe types and contracts for readers, tooling, and supporting frameworks. |
| Static or runtime checks | Detect certain contract violations according to configuration and tool scope. |
| Store mapping / constraints | Govern how data can be stored or queried. |

`@NullMarked` does not generate a NOT NULL migration. `@Nullable` does not alter a schema to allow null.

Likewise, runtime retention of an annotation only makes metadata readable at runtime; it does not inject a null check into every Java method.

Spring Data provides nullability checking mechanisms for query methods in supported configurations. Do not infer from that that every custom fragment, projection getter, or nested collection element is recursively checked the same way.

Analysis tools also vary in their support for generics, arrays, and overrides. Identify the tool in use together with its configuration mode, rather than treating the absence of warnings as sole proof.

## 12. Checking Contracts When Moving Packages or Redeclaring Methods

Suppose an interface is moved from package `repository` to `repository.custom`. A sensible order to audit the contract is:

1. Identify the annotation set and framework version the project uses.
2. Identify the default in the new package without inferring from package name prefixes.
3. Inspect closer annotations on types or methods.
4. Read each type-use position: container, element, array, generic bound.
5. When redeclaring/overriding, compare against the original contract.
6. Verify implementations return the published absence representation.
7. Separate what tools can check from behavior that must be verified against a real repository.

Common pitfalls:

| Change | Consequence to consider |
| --- | --- |
| Moving interface to an unmarked subpackage | The null-marked default from the old package does not follow automatically. |
| Omitting Nullable on override inside a null-marked scope | Can inadvertently advertise a non-null result while the method body still returns null. |
| Switching Nullable import to another set | Can change valid positions or type-use semantics. |
| Marking only List nullable | Does not express nullable elements. |
| Marking only elements nullable | Does not permit a null List reference. |
| Adding NullUnmarked to an adapter | Switches default to unspecified; does not prove legacy code is safe. |

## 13. Practice Reading Exact Positions

Assume the following signatures live in a `@NullMarked` interface using JSpecify:

| Short signature | Contract to read |
| --- | --- |
| `List<Ticket> read()` | Non-null List, non-null Ticket elements. |
| `@Nullable List<Ticket> read()` | List may be null, elements non-null when List is present. |
| `List<@Nullable Ticket> read()` | Non-null List, may contain null elements. |
| `@Nullable Ticket[] read()` | Non-null array, may contain null elements. |
| `Ticket @Nullable [] read()` | Array may be null, elements non-null when array is present. |
| `Optional<Ticket> find(String ref)` | Non-null Optional; concrete ref non-null by default. |

Continue with two scenarios:

**Scenario A:** The interface is in `com.example.ticket.repository.custom`, while only `com.example.ticket.repository` has a package annotation.

You must not assign the other package's default to this interface. Check whether annotations exist on this exact package, the type, the method, or another enclosing scope.

**Scenario B:** The base method returns `@Nullable Ticket`; the new implementation lives inside a null-marked class and still uses `orElse(null)`.

If you want to keep the original contract, restate `@Nullable` on the override's return type. If you want to declare non-null, change the implementation and ensure that change is compatible with the use case, rather than merely deleting the annotation.

For each signature, identify three facts explicitly: the active default scope, the exact type position to which the annotation attaches, and the base contract to preserve under inheritance.
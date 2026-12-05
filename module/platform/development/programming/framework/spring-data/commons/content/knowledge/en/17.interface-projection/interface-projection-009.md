# Why changing a base CRUD method's return type does not automatically create a projection

## 1. Two questions that must be answered separately

An interface projection describes a data read view. For example, instead of fetching the entire `Customer`, the application wants to receive only `firstName` and `lastName`.

However, writing the projection name as the return type is not enough to turn every repository method into a projection query. Two distinct issues must be checked:

1. **Does Java allow that signature?** When inheriting a method, the return type must obey override and generics rules.
2. **Which execution path will Spring Data take for the method?** A base CRUD method can still be routed to the CRUD implementation instead of being handled as a projection-producing query method.

The core rule in Spring Data Commons is: **redeclaring a base method with a different return type does not automatically turn it into a projection query method**. Base methods are handled under the domain type's CRUD contract. To obtain a projection, you need an explicitly defined query path or conversion step.

Some modules allow using a query annotation to route a matching declaration through the query execution path. That is a module-specific capability to verify, not an automatic consequence of changing the return type.

## 2. Data model used in this lesson

Suppose the `Customer` domain type is mapped to the datastore:

| Property | Example type | Role |
| --- | --- | --- |
| `id` | `Long` | Customer identifier |
| `firstName` | `String` | Given name |
| `lastName` | `String` | Family name |
| `email` | `String` | Contact address |
| `status` | `String` | Status |

Name-reading projection:

```java
public interface CustomerName {
    String getFirstName();
    String getLastName();
}
```

In these examples, `Customer` does not implement `CustomerName`. This interface is a dedicated read result type created by the appropriate projection mechanism.

Even if an entity has two getters with the same names, it does not automatically implement a Java interface simply because the methods look alike. Java does not treat two types as compatible based solely on having the same set of getters.

The repository examples assume the module and version in use support the described query forms. Domain mapping, repository configuration, and dependencies must match your actual datastore.

## 3. Base CRUD methods have their own contract

Given a repository:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {
}
```

The base methods operate on the `Customer` domain type and `Long` identifier type.

| Base method | Result shape or effect |
| --- | --- |
| `findById(Long id)` | `Optional<Customer>` |
| `findAll()` | `Iterable<Customer>` per the `CrudRepository` contract |
| `save(S entity)` with `S extends Customer` | Saves and returns the entity per the method contract |
| `existsById(Long id)` | Returns existence status |
| `count()` | Returns count |
| `deleteById(Long id)` | Executes deletion |

The concrete implementation is provided by the module, such as the repository implementation for JPA or a document store. Declaring a projection interface in the application does not alter that CRUD implementation.

In particular, `save`, `deleteById`, `count`, or `existsById` do not become operations that read selected projection fields merely by changing return types on the interface.

## 4. First case: Java forbids overriding the return type

The following is not a valid way to declare a projection:

```java
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface IncorrectCustomerRepository
        extends CrudRepository<Customer, Long> {

    // Does not compile: return type is incompatible with parent method.
    Optional<CustomerName> findById(Long id);
}
```

The inherited method returns `Optional<Customer>`, whereas the new declaration returns `Optional<CustomerName>`. These two generic types lack the subtype relationship required for an override.

Even if a domain type actually implemented `CustomerName`, `Optional<Customer>` would still not become a subtype of `Optional<CustomerName>`. Generics such as `Optional` are not covariant in their element type's subtype relationship.

The same rule applies when trying to change `findAll()` to a projection collection:

```java
// Also not a valid override of Iterable<Customer> findAll().
List<CustomerName> findAll();
```

`List<CustomerName>` is not a subtype of `Iterable<Customer>`. Spring Data annotations cannot make a signature that violates Java rules valid.

### 4.1. Narrowing the outer collection can be valid, yet elements remain entities

In Java, a return type can be narrowed if it remains compatible:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {

    @Override
    List<Customer> findAll();
}
```

`List<Customer>` is a subtype of `Iterable<Customer>`. Collection implementation and adaptation must still fit the module in use, but the key point is that **each element is still a `Customer`**.

Changing the outer collection wrapper does not create an interface projection. Collection shape and per-element shape are two separate parts of the result contract.

## 5. Second case: compiles, yet still matches base CRUD

One might try avoiding the Java conflict by extending only the `Repository` marker interface:

```java
import java.util.Optional;

import org.springframework.data.repository.Repository;

public interface MisleadingCustomerReads
        extends Repository<Customer, Long> {

    Optional<CustomerName> findById(Long id);
}
```

Because `Repository` does not directly declare `findById`, the compiler has no override check against `Optional<Customer>`. That does not mean Spring Data will automatically treat this method as a new derived projection query.

Spring Data supports selectively declaring methods from base repository interfaces. When you declare a method matching a base contract such as `findById`, the infrastructure can route the call to the corresponding CRUD implementation. A different return type does not by itself alter that execution path.

If the CRUD path returns `Customer`, writing the generic `Optional<CustomerName>` does not turn the inner object into a `CustomerName` proxy.

Example where the problem can surface:

```java
CustomerName name = repository.findById(42L)
        .orElseThrow(() -> new IllegalStateException("Customer not found"));
```

If the actual inner object is a `Customer` that does not implement `CustomerName`, using it as `CustomerName` can throw `ClassCastException`. Exact error detection details depend on the module, metadata checks, and implementation; never rely on a case compiling or starting up as proof that such a signature is a valid projection.

### 5.1. Why can `Optional` delay when the error surfaces?

At runtime, the outer wrapper is still just an `Optional`. Generics do not inject an entity-to-projection conversion step inside `Optional`.

Operations that only check `isPresent()` may not need to extract the element as `CustomerName`, so no type mismatch surfaces yet. Only when retrieving the element and invoking accessors via the projection type can the incompatibility appear.

That explains why checking "the method returned a non-empty `Optional`" is insufficient to verify a projection.

## 6. Return type does not re-route the execution path

You can visualize two different paths:

```text
Method matching base CRUD
    → module's CRUD implementation
    → result per the base method's entity contract

Query method supporting projections
    → parse or execute query
    → process query result according to the declared projection type
```

On the query path, the return type is key input for the projection mechanism. However, that information does not automatically switch every base method over to the query path.

Java also forbids overloading two methods solely by return type. Two declarations with the same name and parameter list do not become two distinct APIs simply because one returns `Customer` and the other returns `CustomerName`.

Distinguish three things:

- **Type declaration:** what the author says callers will receive.
- **Method routing:** which implementation or query actually runs.
- **Result conversion:** whether a projection is actually created or the source object is returned as-is.

A reliable signature requires all three to align.

## 7. Standard approach: create a separately named query method

Instead of changing the return type of `findById`, keep the CRUD method true to its contract and add a separate query method:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {

    Optional<CustomerName> findProjectedById(Long id);

    List<CustomerName>
    findProjectedByStatusOrderByLastNameAscFirstNameAscIdAsc(String status);
}
```

Here:

- `findById(Long)` inherited from `CrudRepository` continues returning `Optional<Customer>`.
- `findProjectedById(Long)` is a separate method, not a redeclaration of the CRUD method of the same name.
- `findProjectedByStatus...` is a multi-result read query filtered by status.

In derived query naming rules, descriptive text between `find` and `By`, such as `Projected`, creates a distinct method name. **The word `Projected` is not a special annotation or switch that turns projections on.** The projection shape comes from the return type and supported query mechanism.

Example usage:

```java
Optional<Customer> entity = repository.findById(42L);
Optional<CustomerName> view = repository.findProjectedById(42L);
```

The two methods express two distinct read intents. This also makes calling code clearer: places needing an entity use the entity contract, while places needing a read view use the projection query.

### 7.1. The query name must still match domain properties

`findProjectedById` parses the `Id` condition against the domain model. In this example, the identifier property is genuinely named `id`, so this name fits.

If the identifier property were named `customerId`, a query method might need a name like:

```java
Optional<CustomerName> findProjectedByCustomerId(Long customerId);
```

Do not just rename the method and skip checking the property path. The new name must be a valid query for the module in use.

## 8. Reserved CRUD names vs. a property named `id`

The base repository's `findById` means finding by the identifier determined by domain metadata. That meaning does not necessarily coincide with searching a regular property named `id`.

Suppose a model has:

- Property `pk` as the identifier per the module's mapping.
- Property `id` as a separate business value.

Then you must distinguish:

| Method | Intended meaning |
| --- | --- |
| `findById(value)` per base contract | Finds by the `pk` identifier |
| `findProjectedById(value)` per derived query | Finds by the domain property named `id` |
| `findProjectedByPk(value)` per derived query | Finds by the `pk` property |

This table assumes the module supports the corresponding derived queries. It shows why renaming to avoid a base method must be accompanied by checking predicate semantics.

If the model has a composite identifier or nested property paths, identify the exact domain structure and parameter types rather than guessing from the familiar `findById` name.

## 9. Extend only `Repository` when you want a small read interface

If a component only needs a projection query, you can declare a narrow interface:

```java
import java.util.Optional;

import org.springframework.data.repository.Repository;

public interface CustomerNameReads
        extends Repository<Customer, Long> {

    Optional<CustomerName> findProjectedById(Long id);
}
```

This avoids exposing full CRUD methods on that interface. Still, what prevents ambiguity here is the properly named dedicated query method, not merely having `Repository` as the parent interface.

Extending only `Repository` and still redeclaring `findById` with a different return type runs into the same base-method routing issue analyzed earlier.

Similarly, do not treat `@RepositoryDefinition` or equivalent metadata declarations as a mechanism that automatically turns base methods into projections. Inspect the domain contract, declared methods, and module execution path together.

## 10. Exception to verify: module query annotations

Some modules allow a query annotation to route a matching declaration as a query method instead of going through the base CRUD path. In that case, projections can operate under that query mechanism.

This is a module-specific capability. Spring Data Commons does not provide a single universal query annotation with one query language across all datastores.

### 10.1. Spring Data JPA-specific example

Suppose `Customer` is a JPA entity named `Customer`, with a `Long` identifier on property `id`, and the project supports interface projections from the corresponding query:

```java
import java.util.Optional;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface CustomerExplicitReads
        extends Repository<Customer, Long> {

    @Query("select c.firstName as firstName, "
         + "c.lastName as lastName "
         + "from Customer c where c.id = :id")
    Optional<CustomerName> findById(@Param("id") Long id);
}
```

In this example, the decisive factor is the `org.springframework.data.jpa.repository.Query` annotation and JPA's query execution path, not that `Optional` contains another interface name.

The aliases `firstName` and `lastName` define the result shape required for the projection's accessors. Query, aliases, and mapping must still be verified in your version.

### 10.2. Annotations do not override Java rules

If that same signature were placed in an interface extending `CrudRepository<Customer, Long>`, the conflict between `Optional<Customer>` and `Optional<CustomerName>` would remain a compiler error.

`@Query` does not make incompatible generic types a valid override. The example uses the `Repository` marker so it does not directly inherit a Java-conflicting return type declaration.

### 10.3. Do not copy this example verbatim to another module

A document store may have its own `Query` annotation, a different query language, and different mapping mechanics. Another module might not support overriding base method routing in the same way.

Before relying on this exception, confirm:

1. The annotation belongs to the right module.
2. Your version supports the declared method case.
3. The query actually produces the projection shape.
4. The declaration remains valid under Java rules.

In normal design, a dedicated query name like `findProjectedById` remains easier to read and less prone to confusing CRUD with projection queries.

## 11. Alternative: keep CRUD and convert explicitly to a DTO

Not every "return only names" requirement demands a projection query. You can read the entity via CRUD and convert to a dedicated DTO:

```java
public final class CustomerNameDto {

    private final String firstName;
    private final String lastName;

    public CustomerNameDto(String firstName, String lastName) {
        this.firstName = firstName;
        this.lastName = lastName;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getLastName() {
        return lastName;
    }
}
```

In a service holding the CRUD repository:

```java
public Optional<CustomerNameDto> readName(Long id) {
    return repository.findById(id)
            .map(customer -> new CustomerNameDto(
                    customer.getFirstName(),
                    customer.getLastName()));
}
```

This is a genuine conversion: instantiating a DTO from the entity's data. It differs from casting `Customer` to `CustomerName`.

However, the CRUD query still ran under the entity-fetching contract. A DTO with only two fields does not prove the database read only two columns. If your goal is reducing data fetched from storage, use a projection-supporting query path and verify actual impact.

When DTO mapping needs to access lazy associations, you must still ensure an appropriate data-access scope. A DTO shape does not extend transactions or sessions on its own.

### 11.1. Creating a proxy manually is also a separate step

If you use `ProjectionFactory` to wrap an already-loaded entity in an interface projection, that is an explicit application-layer operation. It does not turn the preceding `findById` call into a query that fetched only the projection fields.

Distinguish "the object returned to the caller has a projection shape" from "the query executed as a projection query." Both can coexist, but they are not synonymous.

## 12. Dynamic projections also need an appropriate query method

When a module supports dynamic projections, you can declare a dedicated method:

```java
import java.util.Optional;

import org.springframework.data.repository.Repository;

public interface CustomerFlexibleReads
        extends Repository<Customer, Long> {

    <R> Optional<R> findProjectedById(Long id, Class<R> projectionType);
}
```

Usage:

```java
Optional<CustomerName> name =
        repository.findProjectedById(42L, CustomerName.class);

Optional<Customer> customer =
        repository.findProjectedById(42L, Customer.class);
```

This method has its own name and parameter list, and declares the projection type parameter per the supported mechanism. It does not merely tweak generics on the base `findById(Long)` method.

Do not arbitrarily turn a method generic and assume the framework will infer the result type from the caller's assignment target. Dynamic projection is an explicit contract, not an automatic byproduct of Java type erasure or type inference.

## 13. Approaches that do not perform conversion

### 13.1. Casting

```java
// Only a type cast; does not create a projection.
CustomerName name = (CustomerName) customer;
```

If `Customer` does not implement `CustomerName`, the cast fails. If the entity actually implements that interface, the assignment may succeed, yet the object remains the entity—with no guarantee the query was optimized as a projection.

### 13.2. Using raw types or suppressing generic warnings

Raw `Optional`, raw `List`, or `@SuppressWarnings("unchecked")` only silence compiler checks or warnings. They do not insert an element-mapping step.

A collection holding `Customer` does not become a collection of `CustomerName` proxies merely by assigning it through a different generic type.

### 13.3. Swapping the outer CRUD interface

Switching between CRUD interfaces with different collection return types does not automatically create projections. Check the repository's domain type and the element type handled by the base methods.

Likewise, changing `Iterable<Customer>` to `List<Customer>` does not turn `Customer` into a narrow few-field view.

### 13.4. Adding a default method to the projection

A default method can compute values from accessors of a properly created projection. It does not control whether a base method selects an entity or a projection.

If the CRUD path already returned a `Customer` incompatible with `CustomerName`, adding `getDisplayName()` to `CustomerName` does not fix the result source mismatch.

## 14. Comparing options

| Option | Outcome to understand | Automatically creates a projection query? |
| --- | --- | --- |
| Keep `CrudRepository`'s `findById` | Reads entity per base contract | No |
| Change to an incompatible return type while extending CRUD | Violates Java override rules | No; may fail to compile |
| Redeclare `findById` on `Repository` marker with projection return type | May still route to base implementation | Not from return type alone |
| Add `findProjectedById` returning interface projection | Dedicated query method if module supports it | Uses projection mechanism on the query path |
| Use an appropriate query annotation on a valid declaration | Explicit query per module | Possible, depending on support and mapping |
| Call CRUD then build DTO | Entity is loaded, then converted in application | Does not alter the executed query |
| Use dynamic projection per contract | Dedicated query picking result type at call site | Possible, per module support |
| Write a custom implementation or fragment | Behavior defined by implementation | Must be implemented explicitly |

This table separates the goal of "caller receives the right object type" from the goal of "changing what data the query fetches." Any solution should be evaluated against its actual goal, not just its signature shape.

## 15. How to verify in a real project

Verify in order from the Java contract down to data-access behavior:

1. Identify the repository's domain type and ID type.
2. List methods inherited from base interfaces.
3. Check whether the method under review matches a base method.
4. Verify the return type complies with override and generic rules.
5. Determine the execution path: base CRUD, derived query, explicit query, or custom implementation.
6. Invoke the method with real data and call the result's accessors.
7. Test both missing-record cases and non-unique cases if the query expects a single result.
8. Inspect actual queries if the goal involves field counts or data-read volume.

Notable cases:

| Case | What to guard against |
| --- | --- |
| CRUD `findById` with existing record | Receive the proper entity per contract |
| `findProjectedById` query with existing record | Projection accessors work and return accurate values |
| No matching record | Receive empty `Optional` per contract |
| Similar property names or wrong aliases | Detect mapping mismatches |
| Model whose identifier is not named `id` | New query targets the intended property |
| Module-specific query annotation | Annotation and query path are genuinely supported by the module |
| Entity converted to DTO | DTO is right, without drawing false conclusions about query shape |
| Results returned in collection or `Optional` | Inspect elements, not just wrapper presence or size |

Do not rely on internal generated proxy class names to confirm contracts. What matters is that callers can use the declared public type, get accurate data, and queries take the intended path.

An in-memory example creating a projection from a `Map` can test the interface's accessors, but it does not prove a real repository's `findById` method is routed as a projection query.

## 16. Common errors and diagnostic direction

| Symptom | Possible cause | Where to check |
| --- | --- | --- |
| Compile-time return type error | Incompatible generic override | Compare signature with `CrudRepository` after substituting domain type |
| `Repository` marker compiles, but using result throws `ClassCastException` | Base method returned entity instead of projection | Check method name and routing path |
| `Optional` has data, but calling accessor fails | Checked only the wrapper, not the element | Extract element and exercise projection contract |
| New query method reports missing property | Rename missed actual domain property | Check clause after `By` and identifier metadata |
| Adding query annotation still fails to compile | Annotations cannot override Java rules | Resolve signature conflict before framework behavior |
| Annotation copied from another module fails | Wrong annotation or query language | Confirm which module owns the query engine |
| DTO has two fields, yet query still loads entity | DTO conversion after CRUD | Distinguish application mapping from query projection |
| Entity implements interface so type error disappears | Type-compatible, yet not a query projection | Check optimization goals and actual queries |

## 17. Self-assessment scenarios

### A. Changing `Optional` in an interface extending CRUD

A repository extends `CrudRepository<Customer, Long>` and declares `Optional<CustomerName> findById(Long id)`.

Explain why the compiler rejects this declaration before Spring Data even runs. Relate this to generic type invariance of `Optional`.

### B. Extending only the `Repository` marker

A team drops `CrudRepository`, keeps `findById` returning `CustomerName`, and assumes they avoided the base method.

Distinguish avoiding a Java compiler conflict from Spring Data's selective base-method matching mechanism. Propose a separately named query method.

### C. Data has both `pk` and `id`

Metadata designates `pk` as the identifier, while `id` is a business code. The team renames `findById` to `findProjectedById`.

Explain why the search condition's meaning may have changed. Choose the right query name if the intent is still searching by the `pk` identifier.

### D. Using a `Query` annotation

A JPA team wants to keep the name `findById` and use an explicit query returning an interface projection.

List the Java, annotation, query, and mapping conditions that must be met. Explain why this example cannot be treated as a universal rule across all Spring Data modules.

### E. Casting after reading an entity

A service fetches `Customer` via CRUD and casts it to `CustomerName` because both types have the same getters.

Explain why casting does not create a projection proxy. Propose an explicit conversion and state its limitation regarding data already read from the database.

### F. Checking only that `Optional` is non-empty

A test calls a method declared to return `Optional<CustomerName>` and only asserts that `isPresent()` returns true.

Point out why this test does not prove the element satisfies the projection contract. Identify the public behaviors that should also be tested.

## 18. Practical rule to apply

Keep base CRUD methods aligned with the domain type's contract. When you need an interface projection, create a dedicated query method with a valid name and property path, or use an explicit query mechanism confirmed to be supported by your module.

If you choose to read entities and convert them in the service, describe that accurately as application-layer mapping. A return type is only meaningful when it aligns with Java rules, Spring Data's execution routing, and the actual runtime object returned to callers.

# Reserved Methods Such as findById Always Target the Identifier

If an entity has a primary key named `pk` and a regular property named `id`, which property does `repository.findById(value)` search by? For reserved methods in Spring Data's CRUD contract, the answer is **the entity's identifier**, namely `pk` in that model.

The easy trap is that a derived query such as `findCustomerById(value)` can instead query the regular property `id`. Both methods contain the substring `ById`, yet they belong to two different mechanisms.

In the **Method Name Derivation** chapter of module `SPRING_DATA_COMMONS`, this lesson explains the boundary between reserved CRUD methods and queries derived from method names. The goal is to pick the right method when reading, checking existence, or deleting by identifier, while avoiding accidentally querying a business property that happens to be named `id`.

## 1. Identifier Is a Metadata Concept, Not a Fixed Field Name

An entity's identifier is determined by the store module's metadata and mapping rules. A field named `id` is commonly used as the identifier, yet that name is not a requirement of every model.

**Spring Data JPA**-specific example:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
class Customer {

    @Id
    @Column(name = "customer_pk")
    private Long pk;

    @Column(name = "business_id")
    private Long id;

    private boolean active;

    protected Customer() {
    }

    Customer(Long pk, Long id, boolean active) {
        this.pk = pk;
        this.id = id;
        this.active = active;
    }

    public Long getPk() {
        return pk;
    }

    public Long getId() {
        return id;
    }

    public boolean isActive() {
        return active;
    }
}
```

In this model:

| Component | Role |
| --- | --- |
| `pk` | JPA identifier because it is annotated with `@Id` |
| `id` | Regular business property |
| `customer_pk` | Column name storing `pk` |
| `business_id` | Column name storing `id` |

This is an illustrative model with application-assigned primary keys; it is not yet a complete JPA configuration. Having both properties share type `Long` is intentional: passing the wrong value still compiles.

`jakarta.persistence.Id` in the example belongs to JPA. Other modules may use Spring Data annotations or their own conventions; determine the identifier according to the specific store managing the repository.

## 2. findById Is a Reserved Method When Matching the Base Repository Contract

Declaration:

```java
import org.springframework.data.repository.CrudRepository;

interface CustomerRepository extends CrudRepository<Customer, Long> {
}
```

The `CrudRepository<T, ID>` contract already provides a method of the form:

```java
Optional<T> findById(ID id);
```

In `CustomerRepository`, `T` is `Customer`, and `ID` is `Long`. The argument to `findById` is the identifier value, regardless of whether the identifier property in the model is named `pk`, `customerId`, or something else.

With the entity from the previous section:

```java
repository.findById(101L);
```

means find the `Customer` whose **identifier `pk` equals `101L`**. It does not switch to searching the business property `id` merely because the method name contains `ById`.

### 2.1. Why Isn't Normal Name Derivation Applied?

You can picture two handling branches:

```mermaid
flowchart TD
    A["Method on repository"] --> B{"Matches a reserved CRUD method?"}
    B -->|Yes| C["Route to base repository implementation"]
    C --> D["Execute contract by entity identifier"]
    B -->|No| E["Check fragment, default method, or query branch"]
    E --> F["If derived query: parse name and property path"]
```

The diagram shows the difference in responsibility, not a complete specification of every internal method classification step.

`findById` under the CRUD contract is normally handled by the module's base implementation. The infrastructure does not need to assume the word `Id` must be a regular property name in order to build a derived query for that method.

### 2.2. Scope of the Word "Always" in the Title

This rule refers to **reserved methods matching the base repository contract in standard configuration**. It does not turn every Java method named `findById` in a service, helper, or hand-written object into a Spring Data CRUD operation.

If you explicitly replace the base implementation or supply custom logic for the method, verify the actual execution path. Similarly, do not assume every overload sharing the same name with different parameters is classified the same way as the standard CRUD method.

The contract's meaning remains access by identifier. A business field named `id` does not alter that meaning on its own.

## 3. Data Example Clarifying the Difference

Suppose the initial data contains only two customers:

| Customer | `pk` — identifier | `id` — business property | `active` |
| --- | --- | --- | --- |
| A | `101` | `9001` | `false` |
| B | `202` | `101` | `true` |

The value `101` appears in two different roles: as A's identifier and as B's business `id`.

With the CRUD repository:

```java
Optional<Customer> result = repository.findById(101L);
```

the expected result is **A**.

If the author passes `9001L` because they are holding A's business value:

```java
Optional<Customer> result = repository.findById(9001L);
```

the result is `Optional.empty()` in this dataset, because no entity has `pk = 9001`.

Variable names do not change that:

```java
Long businessId = 101L;
repository.findById(businessId);
```

The call above still queries by identifier. The variable name `businessId` merely shows the programmer's intent; it does not reroute the repository.

## 4. How to Query a Regular Property Also Named id

You can insert descriptive text between the prefix and `By`, creating a query method distinct from the reserved method:

```java
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

interface CustomerRepository extends CrudRepository<Customer, Long> {

    Optional<Customer> findCustomerById(Long businessId);

    Optional<Customer> findByPk(Long pk);
}
```

In `findCustomerById`:

```text
findCustomerBy | Id
      │          │
      │          └── predicate on property id
      └───────────── subject with descriptive text Customer
```

`Customer` here is descriptive text in the derived query's subject. It does not require a property named `customer`, nor does it change the repository's declared domain type.

With the dataset from the previous section:

| Method | Typical Mechanism | Targeted Property | Result When Passing `101L` |
| --- | --- | --- | --- |
| `findById` | Reserved CRUD contract | Identifier `pk` | A |
| `findCustomerById` | Derived query | Property `id` | B |
| `findByPk` | Derived query | Property `pk` | A |

`findByPk` in the example also queries the same property value as the identifier, yet it expresses the query via the property name `pk`. Do not assume these two methods necessarily share identical internal implementations, persistence context usage, or number of store round trips.

### 4.1. Optional Must Fit the Data

`Optional<Customer>` represents at most one result. If the business property `id` can duplicate across multiple entities, choose a contract such as:

```java
List<Customer> findCustomerById(Long businessId);
```

This is an alternative declaration replacing the `Optional`-returning method; do not declare two methods differing only in return type in the same interface.

If `Optional` is used while the actual query returns multiple results, a result-size error can occur. Spring Data does not automatically treat a regular property as unique simply because it is named `id`.

### 4.2. You Do Not Need an id Property for findById to Work

If you remove the business property `id` from the entity and keep only `@Id Long pk`, the CRUD method `findById` still handles access by identifier.

Conversely, the derived query `findCustomerById` requires the `id` property it describes. When that property does not exist, query resolution can fail; there is no rule automatically translating `Id` in arbitrary derived queries into `pk`.

## 5. Reserved Methods Related to Identifiers

The following methods belong to the shared CRUD contract. The table describes synchronous forms on `CrudRepository`; other APIs may use different wrapper or collection types.

| Method | What the Argument Means | Primary Contract |
| --- | --- | --- |
| `findById(ID)` | One identifier | Find entity by identifier |
| `existsById(ID)` | One identifier | Check whether an entity exists with that identifier |
| `findAllById(Iterable<ID>)` | Identifiers | Find entities having the supplied identifiers |
| `deleteById(ID)` | One identifier | Delete entity by identifier |
| `deleteAllById(Iterable<? extends ID>)` | Identifiers | Delete by the supplied identifiers |

In the `Customer` model, all arguments in the table are values of **`pk`**, not the business property `id`.

### 5.1. existsById Does Not Check Business Codes

With dataset A and B:

```java
repository.existsById(101L);   // true: A has pk = 101
repository.existsById(9001L);  // false: no pk = 9001
```

To check the business property, declare a derived query when supported by the store:

```java
boolean existsCustomerById(Long businessId);
```

Then `existsCustomerById(9001L)` checks property `id` and finds A.

### 5.2. findAllById Is Not Finding Every Entity Whose id Property Is in a List

Example:

```java
Iterable<Customer> result = repository.findAllById(
    List.of(101L, 202L, 999L)
);
```

The input elements are identifiers. With the stated data, A and B are found; no entity matches `999`, so there is no mandatory placeholder result for that identifier.

Do not rely on returned order to pair each element with the input list: the CRUD contract does not guarantee identical order. Nor assume the returned element count always equals the number of supplied identifiers.

If you need to query the business property with the `In` operator, you can use a method like:

```java
List<Customer> findCustomerByIdIn(Collection<Long> businessIds);
```

This is a separate derived query; it requires store support and proper property metadata. It does not change the semantics of the inherited `findAllById`.

### 5.3. deleteById and deleteAllById Require the Right Kind of Value

With the initial data, `deleteById(101L)` targets A. It does not target B even though B has business property `id = 101`.

A derived delete method like this can be used in supporting modules:

```java
long deleteCustomerById(Long businessId);
```

This method expresses a condition on property `id`, so `deleteCustomerById(101L)` targets B in that dataset.

The two delete examples must be considered independently on the initial data. Return types, deletion execution, callbacks, transactions, and optimization capabilities vary by API and store; do not infer that a derived delete equals a bulk delete solely from the method name.

## 6. Having Id in the Name Does Not Make a Method Reserved

What decides is whether the method matches a reserved contract or is processed as another query method. Do not apply the identifier rule simply by spotting the substring `Id` in the name.

Suppose you additionally declare:

```java
Optional<Customer> findByIdAndActiveTrue(Long businessId);

Optional<Customer> findCustomerByPkAndActiveTrue(Long pk);
```

With the model where `pk` is the identifier and `id` is a regular property:

| Method | Condition per Derived Query |
| --- | --- |
| `findByIdAndActiveTrue` | Property `id` equals argument and `active = true` |
| `findCustomerByPkAndActiveTrue` | Property `pk` equals argument and `active = true` |

`findByIdAndActiveTrue` is a different method from the CRUD method `findById`. It does not automatically inherit the "Id means identifier" rule and tack on an `active` condition.

With data A and B:

```text
findById(101)                         -> A
findByIdAndActiveTrue(101)            -> B
findCustomerByPkAndActiveTrue(101)    -> no result
```

If an entity only has `pk` and no `id` property, a derived query on `IdAndActiveTrue` can fail because property `id` cannot be found. It does not automatically switch to `pk`.

Similarly, `findByIdIn(...)`, `findByIdIsNotNull(...)`, or a method adding sorting are declarations that must be classified by their full name and signature. Do not treat them all as variants of the reserved method simply because they begin with `findById`.

### 6.1. Misleading Names Should Be Clarified

If the intent is to search by primary key plus active status, `findCustomerByPkAndActiveTrue` reflects the actual model. If the intent is to search by a business code, a property name like `customerNumber` can be clearer than `id`:

```java
Optional<Customer> findByCustomerNumber(Long customerNumber);
```

Renaming a property is a model change requiring updates to mappings and usages. You do not need to rename it just for CRUD methods to work; this is a choice to help readers distinguish the two concepts.

## 7. Exposing Only Selected Methods Still Preserves Reserved Semantics

You do not have to extend the full `CrudRepository` to expose a method matching a base contract.

Read-only repository example:

```java
import java.util.Optional;

import org.springframework.data.repository.Repository;

interface CustomerLookupRepository extends Repository<Customer, Long> {

    Optional<Customer> findById(Long identifier);

    Optional<Customer> findCustomerById(Long businessId);
}
```

`Repository` is a marker interface that does not declare `findById` itself. However, Spring Data provides selective exposure of CRUD methods by declaring signatures matching contracts supported by the base repository.

In that standard configuration:

- `findById` is wired to the base implementation's lookup-by-identifier operation.
- `findCustomerById` is a separate query method, which can be derived against property `id`.

Therefore, the argument "this interface does not extend CrudRepository, so findById must derive against field id" is incorrect.

### 7.1. Preserve Exact Signatures Instead of Relying on Name Alone

Do not arbitrarily alter argument types or return types assuming the method remains the corresponding CRUD method. Matching also involves repository metadata, generic types, and the store module.

If extending `CrudRepository<Customer, Long>`, changing the return type of `findById(Long)` to an incompatible type can even be rejected by Java at compile time. Renaming the parameter variable from `id` to `pk` does not create a different method.

To query a business property, the clear approach is using a separate query method rather than relying on overloads to dodge reserved rules.

## 8. Role of the ID Type and Composite Identifiers

With:

```java
CrudRepository<Customer, Long>
```

`Long` describes the identifier value type accepted by the repository contract. This generic type must align with the entity's identifier metadata.

It does not mean "any `Long` property in `Customer` is an identifier." In the initial example, `pk` and `id` are both `Long`, yet only `pk` is mapped as the JPA identifier.

### 8.1. Different Data Types Help Catch Some Mistakes

If the identifier is `Long` while the business code is `String`, passing the business code directly into `findById` can be caught at the Java type level. When both share the same type, that mistake slips past the compiler more easily.

Whether types match or differ, keep variable names and service contracts explicit. Converting a business code string into `Long` does not turn it into a primary key value.

### 8.2. Composite Identifiers Remain One Identifier Value in the Contract

In a JPA variant using a composite identifier, suppose the entity has `@EmbeddedId CustomerKey pk`. The repository might carry the type:

```java
CrudRepository<Customer, CustomerKey>
```

Then `findById` accepts a `CustomerKey` representing the composite identifier, not a regular property named `id`, and not an arbitrary single component of the key.

This is a model variant, not a second declaration for the same `Customer` entity that used `Long` in earlier sections. How composite identifiers are defined, compared, and mapped must follow the store; do not assume every module supports composite identifiers the same way JPA does.

If you need to filter on one component of the key, that is a separate query requirement. Use the model's exact property name and path along with the corresponding module's query capabilities.

## 9. Shared Semantics Are Not Identical to Execution Across All Stores

Spring Data Commons provides repository contracts. Store modules add metadata, implementations, and data access mechanisms.

| What Can Be Concluded from the Reserved Contract | What Cannot Be Concluded from Method Name Alone |
| --- | --- |
| Argument is the entity identifier | Specific column or storage field name |
| `findById` searches by identifier | Always emits a fresh SQL statement |
| `existsById` checks by identifier | Always uses the same algorithm as `findById` |
| `deleteById` takes an identifier | Always executes a direct bulk statement |
| `findAllById` takes a set of identifiers | Returns exact input order or equal element count |

In JPA, the lookup-by-identifier implementation can interact with the persistence context and provider mechanisms. Thus, not seeing a new SQL query does not prove `findById` did not run.

In other stores, the identifier may map to a different structure. Identifier semantics must still be read from the exact module's metadata, not inferred from field names or JPA examples.

### 9.1. Reactive APIs Have Different Result Shapes

The corresponding reactive contract might return `Mono<Customer>` instead of `Optional<Customer>`, and when the operation actually runs also depends on subscription and reactive infrastructure.

What is preserved is the reserved method's lookup-by-identifier meaning. Do not copy return types verbatim or carry execution-timing assumptions from synchronous repositories over to reactive repositories.

### 9.2. Store-Specific APIs Must Be Examined Individually

A module may provide methods to access by key or create references under different names. They do not automatically become part of Commons' reserved method list just because their name contains `Id`.

When encountering a method outside the contract studied here, read the contract of the interface actually declaring it in your version. Do not infer data-loading behavior, missing-entity handling, or transaction management by name comparison.

## 10. Explicit Customization and Scope of Standard Rules

The examples in this lesson assume reserved methods are handled by the standard repository implementation. In a system with customizations, identify the actual route before drawing conclusions.

Situations to recognize include:

| Situation | What Must Be Determined |
| --- | --- |
| Custom fragment or custom base implementation | Is the method supplied by a custom implementation? |
| Query annotation on a redeclared method | Does the module route that method to the annotation-based query branch? |
| Default method with a body on the interface | Which operation does the method body delegate to? |
| A service class defining its own method named `findById` | What logic did that class write? |

Some modules allow a query annotation to make a redeclared method go through the query branch. That is an explicit per-module configuration, different from assuming the word `Id` in a standard CRUD method defaults to deriving against a regular property.

If you want to query by business code, using a separate clearly named method keeps the contract easier to read than placing different logic behind a familiar CRUD name.

### 10.1. Query Lookup Strategy Does Not Change Identifier Metadata

Choosing a strategy that uses declared queries or derives queries from names does not turn an `id` property into the primary key, nor change the standard contract of CRUD methods handled by the base implementation.

For instance, configuring a requirement for declared queries does not mean every inherited CRUD method needs a new query annotation. Distinguish methods routed through query lookup from methods already supplied by the base implementation.

### 10.2. Projections Do Not Automatically Change the Search Target

A projection changes the returned data shape within supported limits, not a mechanism to switch an argument from identifier to business property.

If you explicitly declare a query method for a projection, examine the full name, annotations, and routing of that method itself. Do not use a return-type change to deduce the search target of a reserved CRUD method.

## 11. Reading Code and Diagnosing an Unexpected Result

Suppose a screen sends the value `101` and the team expects B, yet `findById(101L)` returns A.

### Step 1: Identify the repository and store

Read the repository type used by the call: domain type, `ID` type, base interfaces, and configured customizations. Identical method names in two repositories do not guarantee the two models share the same identifier.

### Step 2: Identify the identifier property

Check the metadata and annotations of the exact store. In the JPA example, `@Id` sits on `pk`, so `101` is interpreted as A's primary key.

Do not use column name `business_id` or variable name `customerId` in the service as a substitute for this step.

### Step 3: Identify which kind of value the call intended

Write down the incoming data explicitly:

```text
Identifier value:        Customer.pk
Business value:          Customer.id
```

If the controller accepts a business code while the service calls the repository using the identifier contract, the bug lies in how those two contracts are bridged, not necessarily in the parser.

### Step 4: Check whether the method is reserved or another query

Compare `findById` against `findCustomerById` and `findByIdAndActiveTrue`. Do not abbreviate longer names as "also findById" when reading logs or reviewing code.

If fragments, query annotations, or custom base classes exist, determine which branch executes instead of mechanically applying the default example.

### Step 5: Test with data that distinguishes the two ID kinds

Use a value appearing in the primary key of one entity and in the business property of another entity, like data A and B. If both values are always identical in test data, misusing the contract is easily hidden.

### Step 6: Separate identifier issues from execution issues

If the method already targets the right identifier yet still returns nothing, move on to inspect store resources, transactions, filters, or existing data. Do not move identifier annotations merely to make a call passing the wrong business code return data.

When reading stack traces, base implementation frames like `SimpleJpaRepository` and query execution paths provide different landmarks. Internal names and structures depend on the version; they help locate the route without replacing the public contract.

## 12. Practice Scenarios for Identifying the Right Contract

Reuse table A and B. Each row below is an independent scenario starting from initial data; do not execute delete rows sequentially and compare reads against altered state.

| Call | What to Verify |
| --- | --- |
| `findById(101L)` | Returns A by `pk` |
| `findCustomerById(101L)` | Returns B by business property `id` |
| `findByPk(101L)` | Queries by property `pk`, returns A |
| `existsById(9001L)` | `false` because no `pk = 9001` |
| `existsCustomerById(9001L)` | `true` because A has property `id = 9001` |
| `findByIdAndActiveTrue(101L)` | Returns B by `id` and active condition |
| `findCustomerByPkAndActiveTrue(101L)` | No result because A is not active |
| `findAllById(List.of(101L, 202L))` | Contains A and B, no guaranteed order |
| `deleteById(101L)` | Targets A by identifier |
| `deleteCustomerById(101L)` | Targets B by business property, if the store supports this method |

These are practice design scenarios, not results of a test suite executed in this lesson. When implementing, configure the store, data, transactions, and corresponding illustrative methods.

If testing a single-result query, establish the uniqueness of the business property in the data. A duplicate `id` value across multiple records turns `Optional` into a different contract from `List`.

## 13. Misconceptions to Correct

| Common Misconception | Accurate Understanding |
| --- | --- |
| The entity has field `id`, so `findById` definitely queries that field | Reserved CRUD methods target the identifier defined by metadata |
| Primary key is named `pk`, so `findById` must be rewritten | CRUD contract does not require the identifier property to be named `id` |
| `findById` and `findCustomerById` only differ for readability | One is reserved; the other can derive on a regular property |
| Every name starting with `findById` targets the primary key | Examine the full method; extra predicates can form a regular derived query |
| `existsById` validates any code named ID in the business domain | It checks the entity identifier value |
| `findAllById` is an `In` query on regular property `id` | It accepts identifiers per the CRUD contract |
| Renaming the argument variable to `businessId` changes query meaning | Variable names do not change the contract of the called method |
| Sharing type `Long` means both ID kinds are interchangeable | Same Java type does not unify two distinct data concepts |
| Not extending `CrudRepository` means a method cannot be selective CRUD | Base-matching signatures can be exposed via `Repository` |
| `findById` must always generate a fresh SQL statement | Access mechanics and caching belong to implementation/store/provider |

## 14. Self-Check Questions

1. An entity has `@Id Long pk` and `Long id`: which property does `findById(10L)` target?
2. Which property must exist for `findCustomerById(10L)` if it is handled as a derived query?
3. Why does `findByIdAndActiveTrue` not automatically carry the primary-key meaning of the CRUD method `findById`?
4. Does `findAllById` accept a list of business codes or entity identifiers?
5. Is it necessary to keep a field named `id` for reserved methods to work?
6. Why should test data have distinct values for primary key and business code?
7. What else must be checked when a query annotation or custom fragment exists on a redeclared method?

When reading a repository call, determine first whether it uses **the access-by-identifier contract** or **a query on a specifically named property**. Only then match the passed value against entity metadata. Making this distinction is especially helpful when a model has multiple kinds of codes, when expanding repositories, and when moving between stores with different identifier management.

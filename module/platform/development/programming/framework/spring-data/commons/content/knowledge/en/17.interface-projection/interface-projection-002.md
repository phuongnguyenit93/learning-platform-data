# Closed projections and property-matching accessors

## 1. A closed projection describes a defined set of properties

A customer list screen may only need an identifier, full name, and active status. If the repository returns the entire entity, the caller receives a broader model than that screen requires.

An interface projection provides a dedicated return type for the data to be read:

```java
public interface CustomerListItem {

    Long getId();

    String getFirstName();

    String getLastName();

    boolean isActive();
}
```

When every input accessor of the interface matches a property of the target aggregate, it is a **closed projection**. The set of properties that must be supplied to the projection can be determined in advance. This is the basis for a store module to potentially optimize the query. See [Spring Data Commons — Closed Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projections.interfaces.closed).

In this example, the input set is:

```text
id
firstName
lastName
active
```

The word "closed" refers to the set of input data determinable from the projection. It does not claim that every property of the entity must appear in the interface.

This lesson focuses on declaring accessors and using projections in repositories. Specific mapping examples use JPA; other store modules must be checked against their own capabilities.

## 2. How do accessors match properties?

### 2.1. Property names are the critical contract

With standard JavaBeans accessor style, method names are interpreted as property names:

| Accessor | Requested property | Evaluation when domain has `firstName`, `lastName`, `active` |
|---|---|---|
| `String getFirstName()` | `firstName` | Matches |
| `String getLastName()` | `lastName` | Matches |
| `boolean isActive()` | `active` | Matches the example's boolean |
| `String getFirstname()` | `firstname` | Differs from `firstName` |
| `String getFirst_name()` | `first_name` | Not the `firstName` property |
| `String getDisplayName()` | `displayName` | Requires this property or an explicitly declared computation |
| `String firstName()` | Does not follow the example's getter pattern | Do not use in place of JavaBeans accessors in this pattern |

Linguistically similar names do not produce automatic mapping. `firstName`, `firstname`, and `givenName` are different names.

When naming properties with acronyms, check JavaBeans rules. For example, `Introspector.decapitalize("URL")` keeps `URL`, whereas `FirstName` becomes `firstName`. To minimize surprises, keep property and accessor casing consistent. See [Java Introspector — decapitalize](https://docs.oracle.com/en/java/javase/17/docs/api/java.desktop/java/beans/Introspector.html#decapitalize(java.lang.String)).

### 2.2. Column names differ from domain property names

Suppose the entity has a JPA mapping:

```java
@Column(name = "first_name")
private String firstName;
```

The projection still declares:

```java
String getFirstName();
```

Here there are three names across three layers:

| Layer | Name in example |
|---|---|
| Domain property | `firstName` |
| Projection accessor | `getFirstName()` |
| Database column | `first_name` |

Mapping annotations on the entity allow the persistence layer to translate the property to the column name. There is no need to rename the getter to `getFirst_name()` to chase the database schema.

With MongoDB or stores whose stored field names differ from Java property names, the principle of distinguishing the two naming layers still holds. How mapping is declared and the level of projection support belong to the respective store module.

### 2.3. Return types should reflect the data

If a property is `String firstName`, the accessor `String getFirstName()` is the direct choice. Do not declare `int getFirstName()` and rely on an incidental conversion to treat a person's name as a number.

Types do not have to be strictly identical in every case: the framework supports mechanisms such as nullable wrappers and nested projections. However, each case must have a valid conversion contract; a matching name alone does not guarantee every return type works.

For nullable values, avoid primitives unless there is a clear null-handling rule. In the main example, `active` is a `boolean` with no null state, so `isActive()` fits.

## 3. Example from entity to repository

### 3.1. Minimal entity used in the JPA example

The declarations below are presented as standalone Java types. Assume they live in a package configured for entity and repository scanning in the application.

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "first_name")
    private String firstName;

    @Column(name = "last_name")
    private String lastName;

    private String email;

    private boolean active;

    protected Customer() {
    }

    public Long getId() {
        return id;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getLastName() {
        return lastName;
    }

    public String getEmail() {
        return email;
    }

    public boolean isActive() {
        return active;
    }
}
```

The entity has an `email` property, but the `CustomerListItem` projection does not request it. This is intentional for a type designed for the list screen.

In the example, `Customer` does not implement `CustomerListItem`. The projection sits outside the entity's type hierarchy. Returning an interface that the entity already implements does not carry the same meaning as requesting a dedicated projection; the Commons documentation notes that supertype return types may return the fully materialized entity.

### 3.2. Repository using the projection type

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.Repository;

public interface CustomerRepository extends Repository<Customer, Long> {

    List<CustomerListItem>
    findByActiveOrderByLastNameAscFirstNameAscIdAsc(boolean active);

    Optional<CustomerListItem> findProjectedById(Long id);
}
```

The first method has two independent parts:

- `findByActive...` and the `OrderBy...` clause describe the query criteria and ordering.
- `CustomerListItem` describes the shape of each returned element.

The second method uses a dedicated query name `findProjectedById`. When a repository inherits CRUD methods, do not change the return type of a base method expecting it to automatically become a projection query. Commons has a specific note regarding overriding base repository methods; whether annotations can turn them into custom queries also depends on the store. See [Interface-based Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projections.interfaces).

`Repository<Customer, Long>` still declares the domain type as `Customer`. Do not change the domain type to `CustomerListItem` just because a query returns a projection.

### 3.3. Reading the results

```java
List<CustomerListItem> items =
        repository.findByActiveOrderByLastNameAscFirstNameAscIdAsc(true);

for (CustomerListItem item : items) {
    System.out.println(
            item.getId() + ": "
            + item.getLastName() + " "
            + item.getFirstName());
}
```

Suppose the data contains:

| id | firstName | lastName | email | active |
|---|---|---|---|---|
| 11 | An | Nguyễn | an@example.test | true |
| 12 | Bình | Trần | binh@example.test | false |
| 13 | Chi | Lê | chi@example.test | true |

The result contains only customers 11 and 13 because of the `active = true` criterion. The exact string collation order is determined by the database's collation rules; the `id` tie-breaker distinguishes rows when name keys are equal.

On each element, the caller can read the declared accessors. This API shape does not expose `getEmail()`.

## 4. Proxy and projection input data

An interface does not need a hand-written `CustomerListItemImpl` class for the standard projection path. The framework creates a proxy at runtime and handles accessor calls backed by the result data.

You can visualize the contract conceptually:

```text
Customer has mapped properties
             |
             v
Query fetches data based on return type and store capability
             |
             v
Proxy implements CustomerListItem
             |
             +-- getId()        -> id
             +-- getFirstName() -> firstName
             +-- getLastName()  -> lastName
             +-- isActive()     -> active
```

Do not infer from this diagram that every store loads a complete entity before wrapping it in a proxy. For example, Spring Data JPA often uses a `Tuple` result to back interface proxies. Actual data retrieval depends on the query type and provider. See [Spring Data JPA — Using Projections with JPA](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html#projections.jpa).

For repository authors, the consistent rule to uphold is that every accessor must have an explicit value source. An interface is not a place where the framework guesses alternative names, infers formulas, or synthesizes missing properties.

### 4.1. A wrong accessor does not automatically become a computation

For example:

```java
public interface BrokenCustomerView {

    String getFirstName();

    String getFullName();
}
```

If `Customer` does not have a `fullName` property, the framework does not automatically concatenate `firstName` and `lastName`.

This is an improperly mapped contract. Writing an extra getter should not be mistaken for declaring a valid open projection. Errors may occur during query creation, result processing, or accessor invocation depending on the execution path; do not rely on a single exception type to detect every case.

### 4.2. Metadata does not replace query verification

The `ProjectionInformation` API describes input properties and indicates whether supplying them is sufficient for the proxy to function. See [ProjectionInformation](https://docs.spring.io/spring-data/relational/reference/data-commons/api/java/org/springframework/data/projection/ProjectionInformation.html).

Projection metadata needs to be checked alongside domain metadata and query results. Looking at an interface's getter list alone does not verify that the database, aliases, or source objects actually provide those exact values.

## 5. Adding computed behavior while keeping inputs explicit

### 5.1. Default methods based on existing accessors

You can build a display label from already declared values:

```java
public interface CustomerNameView {

    String getFirstName();

    String getLastName();

    default String getDisplayName() {
        String first = getFirstName() == null ? "" : getFirstName();
        String last = getLastName() == null ? "" : getLastName();

        return (last + " " + first).trim();
    }
}
```

`getDisplayName()` has a Java method body and uses only the two input accessors. It does not require adding a persisted `displayName` property.

With this approach, the data set needed to compute the label remains `firstName` and `lastName`. Putting the last name before the first name is an example display choice, not a universal rule for all users.

### 5.2. Distinguishing from `@Value`

If you use `@Value` with SpEL to read the target or invoke beans, that is an open projection mechanism. The framework cannot apply the same closed-property-set optimization as before, because the expression may access additional data. The documentation also presents default methods as an option for computations relying solely on declared accessors. See [JPA — Open Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html#projections.interfaces.open).

For simply combining two name fields, a default method keeps data dependencies easy to trace. Computations involving queries, side effects, or complex business context should be organized elsewhere in the application.

## 6. Nulls and nullable wrappers

If a property can be null, a projection can use `Optional` on the getter:

```java
import java.util.Optional;

public interface CustomerContactView {

    Long getId();

    Optional<String> getEmail();
}
```

The underlying property read is still `email`; there is no need to change the entity to `Optional<String> email` just to expose this return type. When the backing value is present, the wrapper holds it; when the backing value is null, the wrapper is empty. See [Commons — Nullable Wrappers](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projections.interfaces.nullable-wrappers).

Distinguish between the two levels of emptiness:

```java
Optional<CustomerContactView> customer =
        repository.findContactById(id);
```

Assuming the repository declares the query method `findContactById` returning that exact type:

| Scenario | Representation |
|---|---|
| Customer not found | Outer `Optional<CustomerContactView>` is empty |
| Customer found, email is null | Projection is present, `getEmail()` is empty |
| Customer found, email has a value | Both projection and email have values |

These are two distinct pieces of information. A customer having no email is not the same as the customer not existing.

A nullable wrapper should also never be used to mask a misspelled getter. If `getEmai()` asks for a nonexistent `emai` property, fix the mapping instead of interpreting a missing value as "the customer has not entered an email."

## 7. Nested accessors and aliases: two boundaries to watch

### 7.1. Nesting projections according to property structure

Suppose we extend the model with `Customer.address`, where `Address` has a `city` property. This extends beyond the minimal entity in section 3.

An appropriate read shape is:

```java
public interface CustomerLocationView {

    String getFirstName();

    AddressView getAddress();

    interface AddressView {
        String getCity();
    }
}
```

Each level matches the property at that level:

```text
CustomerLocationView.getAddress() -> Customer.address
AddressView.getCity()            -> Address.city
```

Do not switch to `getAddressCity()` unless the domain has an `addressCity` property or the query explicitly provides a mapped output. Property-path traversal rules in derived query names do not mean any concatenated getter name automatically resolves along the same query path.

If `address` can be null, the caller must handle the absence of the nested object. Also, a small nested interface does not guarantee that related data is loaded correspondingly lightly.

### 7.2. Declared queries need matching output names

With explicitly declared queries, you also need to track the names of returned fields. For a JPA-specific example, you can select and alias fields explicitly:

```java
import java.util.List;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

// Method placed in CustomerRepository.
@Query("""
        select c.id as id,
               c.firstName as firstName,
               c.lastName as lastName,
               c.active as active
        from Customer c
        where c.active = :active
        order by c.lastName, c.firstName, c.id
        """)
List<CustomerListItem> findListItems(
        @Param("active") boolean active);
```

The example uses a Java text block and JPQL. `c.firstName` is the entity property; `firstName` after `as` is the output alias used to match the accessor.

With native SQL, you must also check how the database and driver handle aliases, along with type conversion support in your current version. Physical column names do not automatically satisfy every mapping requirement of an interface.

Changing an alias for a different output name belongs to explicit query design; it does not alter domain property definitions in standard derived projections.

## 8. Closed projections create optimization opportunities, verify with the store

When the input property set is known, the store can restrict the data fetched. For the list example, the intended query shape can be illustrated as follows:

```sql
-- Illustration of reading the full entity:
select id, first_name, last_name, email, active
from customers
where active = ?;

-- Illustration of CustomerListItem's property set:
select id, first_name, last_name, active
from customers
where active = ?;
```

This is illustrative target SQL, not an executed query log and not a guarantee of the exact columns every provider will always select.

Consider the full query path:

| Case | What to evaluate |
|---|---|
| Derived query with simple properties | Does the store limit fields/columns to the projection? |
| Explicitly declared query | Are the `select` clause and aliases aligned? |
| Nested projection | Does it introduce joins, load additional objects, or trigger extra queries? |
| Unmapped property for querying | Can metadata and the store express how to read it? |
| Returning a supertype implemented by the entity | Are you receiving the full entity instead of a dedicated projection? |
| Upgrading versions or switching stores | Does the fetch behavior still hold under initial assumptions? |

The JPA documentation notes that projections limit selection on top-level properties; nested properties causing joins may select the entire joined property. Therefore, inspect both the SQL and related data when evaluating nested projections. See [JPA 3.5 — Derived Queries and Projections](https://docs.spring.io/spring-data/data-jpa/reference/3.5/repositories/projections.html#projections.jpa.queries).

Beyond reducing data read, projections align the return shape with caller needs. Still, they do not replace tenant isolation, authorization, or data-protection rules at the query and service layers.

## 9. Practice scenarios when adopting in a project

The scenarios below help verify that a projection genuinely matches properties, rather than merely looking plausible in source code.

| Scenario | What to observe |
|---|---|
| Query active customers | Each element returns the right `id`, `firstName`, `lastName`, `active` |
| Change getter to `getFirstname()` | Detect property name mismatch; do not treat as equivalent |
| Column is `first_name`, property is `firstName` | Getter still uses the Java property name |
| No results in list query | Receive an empty list per the repository contract |
| Single query by ID not found | Outer `Optional` is empty |
| Null email on an existing customer | Getter's `Optional` is empty |
| Default method building a label | Depends only on declared accessors and handles null properly |
| JPQL query with aliases | Each accessor reads the right value from its matching output alias |
| Add nested projection | Check null values, joins, and query count |
| Observe store queries | Verify fetched data matches optimization expectations |

Concrete outcomes must be verified in the target application. The fact that Java compiles an interface does not confirm runtime mapping, fetch volume, or alias correctness.

When renaming a domain property, treat projections as part of the contract that must be updated alongside repositories and declared queries. A leftover old getter can break a read flow even when the entity itself was refactored cleanly.

## 10. Criteria for a clear closed projection

A well-designed closed projection starts from a specific read need and a short mapping table between accessors and domain properties. Getters have consistent names, appropriate return types, and clear null semantics.

In our examples, `CustomerListItem` requests four properties for listing; `CustomerContactView` requests contact info; `CustomerNameView` builds a label from two name properties. Each type has its own read scope, making the repository state clearly what data the caller needs.

During implementation, verify three things: where each accessor gets its value, which exact dataset the query returns, and whether the store optimizes for that property set. This forms the basis for purposeful use of interface projections in Spring Data Commons.

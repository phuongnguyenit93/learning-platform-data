# Distinguishing Projection Result Types from Types in the Entity Hierarchy

## Lesson objectives

Two interfaces with the same getters do not necessarily mean the same thing to Spring Data. If an entity already implements an interface, returning results as that interface type may simply be viewing the entity through a narrower Java contract. An independent projection, by contrast, describes a result shape that the repository needs to supply.

After this lesson, you will be able to:

- Distinguish the domain type, domain supertypes, and projection result types.
- Spot the trap where an entity implements an interface intended for use as a projection.
- Use DTOs or interface projections outside the entity's inheritance hierarchy.
- Pick the right `Class<T>` when using dynamic projections.
- Avoid confusing Java type casting, data mapping, and query optimization.

This lesson belongs to the **DTOs and Dynamic Projections** chapter of the **SPRING_DATA_COMMONS** module. Commons provides the repository abstraction and return-type metadata. Projection instantiation, field selection, and constructor mapping capabilities must still be evaluated per storage module, such as JPA or MongoDB.

## 1. Three type categories to keep separate

Suppose a repository manages the `Customer` aggregate.

| Concept | Example | Role |
| --- | --- | --- |
| Domain type | `Customer` | The aggregate type managed by the repository |
| Type in the domain hierarchy | `CustomerBase`, `NameContract` implemented by Customer | A representation of the "Customer is-a type" relationship |
| Independent projection result type | `CustomerNamesView`, `CustomerNameDto` | A read contract or data object created for query results |

The deciding factor is not whether the name ends with `View`, `Dto`, or `Projection`. You must inspect the actual type relationship and how the query constructs the result.

Spring Data documentation clearly distinguishes a projection type outside the entity's type hierarchy from a superclass or interface that the entity already implements. Returning a supertype or interface already implemented by the entity returns an entity materialized by the store's mechanism rather than automatically creating a partial projection. See [type hierarchy rules in Spring Data Commons](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html).

## 2. Same getters, different type relationships

### 2.1. Interface as a domain contract

```java
public interface NameContract {

    String getGivenName();

    String getFamilyName();
}
```

Suppose `Customer` already implements this contract:

```text
Customer extends CustomerBase implements NameContract
```

The domain has these properties:

```text
Customer
├── id: Long
├── tenantId: String
├── givenName: String
├── familyName: String
└── internalNotes: String
```

The example assumes `Customer` is validly mapped in the module in use, with corresponding getters. `CustomerBase` is a Java superclass of Customer; whether that superclass has persistence mapping is a separate application decision.

A Customer object can be assigned directly to a NameContract variable:

```java
Customer customer = loadCustomer();
NameContract names = customer;
```

Here `loadCustomer()` represents an application call that fetches an entity, not a built-in Spring Data API.

The assignment creates no new data object, does not strip `internalNotes` from the object, and does not execute a query selecting fewer fields.

### 2.2. Independent interface projection

Declare another interface:

```java
public interface CustomerNamesView {

    String getGivenName();

    String getFamilyName();
}
```

In this example, `Customer` **does not implement CustomerNamesView**.

Although both interfaces declare the same getters, a Customer object does not automatically become a CustomerNamesView. Java uses explicit `extends`/`implements` declarations and does not treat two types as equivalent merely because they share matching method signatures.

When a query method returns CustomerNamesView and the module supports it, Spring Data can generate a projection proxy for that interface.

### 2.3. Independent DTO

With Java 17, you can declare:

```java
public record CustomerNameDto(
        String givenName,
        String familyName) {
}
```

CustomerNameDto does not inherit from Customer and is not an entity subtype. It is a separate data object constructed via its constructor or a mapping mechanism supported by the module.

A record has `givenName()` and `familyName()` accessors. Do not confuse them with the `getGivenName()` and `getFamilyName()` getters of an interface projection.

## 3. Type relationship diagram

```mermaid
classDiagram
    class CustomerBase {
        <<abstract>>
    }
    class NameContract {
        <<interface>>
        getGivenName()
        getFamilyName()
    }
    class Customer
    class CustomerNamesView {
        <<interface>>
        getGivenName()
        getFamilyName()
    }
    class CustomerNameDto {
        <<record>>
        givenName
        familyName
    }

    Customer --|> CustomerBase
    Customer ..|> NameContract
    Customer ..> CustomerNamesView : projection query
    Customer ..> CustomerNameDto : result mapping
```

The inheritance/implementation arrows indicate that Customer is a CustomerBase and a NameContract.

The two dependency lines to CustomerNamesView and CustomerNameDto only depict that queries can produce results in those types. They do not declare that Customer inherits from or implements those two result types.

This is the distinction between **domain type relationships** and **read-result instantiation mechanisms**.

## 4. Returning an entity via an interface does not create a projection

Repository example with two separate methods:

```java
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

public interface CustomerReadRepository
        extends Repository<Customer, Long> {

    List<NameContract>
    findContractsByTenantIdOrderByIdAsc(
            String tenantId,
            Pageable pageable);

    List<CustomerNamesView>
    findViewsByTenantIdOrderByIdAsc(
            String tenantId,
            Pageable pageable);
}
```

`Contracts` and `Views` are descriptive parts in the query method names. Both queries filter by tenant and order by id, yet their returned element types carry different meanings.

| Method | Relationship to Customer | Meaning in the example |
| --- | --- | --- |
| Returns `NameContract` | Customer implements the interface | Receives the entity typed as its contract |
| Returns `CustomerNamesView` | Customer does not implement the interface | Requests an independent interface projection |

Do not conclude that the first query only fetches the two name properties just because NameContract exposes only two getters.

### 4.1. A narrower variable type does not make the object smaller

In the Java snippet:

```java
NameContract names = customer;
```

the compiler only lets callers use NameContract's members through the `names` variable. The underlying object is still the Customer entity or an entity instance created by the provider per its mapping.

If an earlier call already loaded the entity, changing the variable type to an interface does not undo the loading, mapping, or entity-management cost that already occurred.

### 4.2. Materializing an entity does not mean eagerly loading all relationships

In JPA, receiving an entity under its entity contract does not mean every lazy relationship or lazily fetched attribute has been loaded immediately.

The takeaway here is that **the result is entity-natured**, not a promise that a single query loaded the entire object graph.

The fetch plan, provider, transaction, and mapping still determine which data is available at usage time.

## 5. Independent projections enable a different result mechanism

With CustomerNamesView outside Customer's inheritance hierarchy:

```java
List<CustomerNamesView> rows =
        repository.findViewsByTenantIdOrderByIdAsc(
                tenantId,
                PageRequest.of(0, 20));

for (CustomerNamesView row : rows) {
    System.out.println(row.getGivenName());
    System.out.println(row.getFamilyName());
}
```

The call uses `PageRequest` from `org.springframework.data.domain`.

Accessors matching domain properties let the module know the projection's input data. However:

- Optimization of the select/field list depends on the module and query form.
- A projection proxy is not an entity merely because its getters resemble entity getters.
- A projection does not automatically carry Customer's update methods or persistence contract.
- Results may be built from a tuple, map, or suitable source depending on the module.

In JPA, the documentation describes using tuples to construct interface projections and specific rules for DTO constructor queries. See [projections with Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html).

### 5.1. A DTO must be constructed, not merely cast

An explicit mapping snippet:

```java
CustomerNameDto dto = new CustomerNameDto(
        customer.getGivenName(),
        customer.getFamilyName());
```

creates a new data object.

Conversely:

```java
// Wrong: casting does not convert an entity into a DTO.
CustomerNameDto dto = CustomerNameDto.class.cast(customer);
```

does not copy or transform data; because Customer is not a CustomerNameDto, the cast fails.

There are two distinct paths to obtain a DTO:

```text
Query returns entity
    → application calls DTO constructor

Supported query returns DTO directly
    → store/module maps data into constructor
```

The first path is useful when the entity is already needed for the unit of work. The second path can fit when only read data is required. Creating a DTO after loading an entity does not retroactively optimize the query.

## 6. Dynamic projections do not alter inheritance rules

A query method can let callers choose the result type:

```java
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

public interface CustomerDynamicRepository
        extends Repository<Customer, Long> {

    <T> List<T> findByTenantIdOrderByIdAsc(
            String tenantId,
            Class<T> type,
            Pageable pageable);
}
```

Assuming the module and query form support the options below:

```java
Pageable page = PageRequest.of(0, 20);

List<Customer> entities =
        repository.findByTenantIdOrderByIdAsc(
                tenantId, Customer.class, page);

List<NameContract> contracts =
        repository.findByTenantIdOrderByIdAsc(
                tenantId, NameContract.class, page);

List<CustomerNamesView> views =
        repository.findByTenantIdOrderByIdAsc(
                tenantId, CustomerNamesView.class, page);

List<CustomerNameDto> dtos =
        repository.findByTenantIdOrderByIdAsc(
                tenantId, CustomerNameDto.class, page);
```

The `<T> ... Class<T>` signature binds the result type to the type token at the call site. It does not mean every arbitrary class is a successfully mappable choice.

| Type token | What to understand |
| --- | --- |
| `Customer.class` | Requests an entity/domain result |
| `NameContract.class` | Interface implemented by Customer; does not become a partial projection |
| `CustomerNamesView.class` | Independent interface projection in the example |
| `CustomerNameDto.class` | Independent DTO; requires a supported constructor/mapping |

Switching type tokens does not turn an interface already inside Customer's type hierarchy into an independent projection.

### 6.1. Do not constrain projections to entity subtypes

The following signature allows T only within the Customer branch:

```java
<T extends Customer> List<T> findByTenantId(
        String tenantId,
        Class<T> type);
```

CustomerNameDto does not extend Customer, so it cannot be passed as T under this signature.

If the goal is to allow selecting both entities and independent DTOs, a bound like `T extends Customer` already excludes the DTO at the Java level. Do not make DTOs inherit from entities just to bypass that generic bound.

### 6.2. Class<T> is not an arbitrary entity transformer

Passing a class without a matching constructor, unmappable properties, or lacking module support can still fail.

Dynamic projections choose the result contract. They do not solve arbitrary conversions, subtype filtering, or object-graph assembly for callers.

## 7. Sharing a common super-interface does not put a projection in the entity hierarchy

Consider a projection extending the name contract:

```java
public interface CustomerNamesProjection extends NameContract {
}
```

Customer implements NameContract, yet **does not implement CustomerNamesProjection**.

The relationship is:

```text
                NameContract
                 /         \
          Customer       CustomerNamesProjection
```

Two branches sharing a parent contract does not make Customer a CustomerNamesProjection.

Checking in Java:

```java
boolean contractAcceptsCustomer =
        NameContract.class.isAssignableFrom(Customer.class);

boolean projectionAcceptsCustomer =
        CustomerNamesProjection.class.isAssignableFrom(Customer.class);

System.out.println(contractAcceptsCustomer);   // true
System.out.println(projectionAcceptsCustomer); // false
```

With appropriate accessors and a supported query, CustomerNamesProjection can still serve as an independent interface projection for Customer.

The question to ask is "Can Customer be used directly as this result type?", not "Do the two types share any common ancestor?". Using the common-ancestor criterion, nearly every Java class is related through Object.

### 7.1. The trap of making the entity implement the projection

Suppose initially:

```text
Customer does not implement CustomerNamesView
```

The development team might add:

```text
Customer implements CustomerNamesView
```

to reuse the same interface in more places.

This change makes Customer a valid instance of CustomerNamesView. The query method signature may still compile unchanged, yet the result type now sits inside the entity's implementation hierarchy.

Do not keep assuming the repository must still build an independent partial projection as before.

If NameContract is a domain contract meant to be shared, you can have the domain implement NameContract and let a separate child projection extend NameContract, provided the domain does not implement that child projection itself.

### 7.2. A DTO can also share a contract intentionally

A DTO can implement NameContract via adapter getters:

```java
public record CustomerNameDto(
        String givenName,
        String familyName) implements NameContract {

    @Override
    public String getGivenName() {
        return givenName;
    }

    @Override
    public String getFamilyName() {
        return familyName;
    }
}
```

This is an alternative version of the record introduced earlier, not a second declaration with the same name in the same project.

The DTO and Customer both implement NameContract, yet the DTO does not extend Customer. Sharing a read contract does not imply sharing entity nature or persistence identity.

Whether the DTO constructor is used directly by queries still depends on the module's projection mapping.

## 8. An entity subtype is not a narrow-field DTO

Suppose:

```text
PremiumCustomer extends Customer
```

and PremiumCustomer is a validly mapped subtype under the application's store.

PremiumCustomer represents a kind of Customer in the domain or persistence model. It is not merely a way to pick a few fields for display.

| Need | Appropriate representation |
| --- | --- |
| Read names of all customers | Projection/DTO with the name properties |
| Read customers of type Premium | Query or repository for the subtype per store mapping |
| Return a shared Customer contract | Supertype or interface implemented by the entity |
| Add fields to response data | DTO or projection with matching data and mapping |

### 8.1. Do not create a DTO by extending the entity

A misleading design example:

```java
// Not suitable for expressing an independent read DTO.
class CustomerSummaryDto extends Customer {
}
```

Having Dto in the name does not alter Java's type relationship: this is still a subtype of Customer.

Depending on the module, constructor, mapping, and query style, that type may be rejected or handled differently from an independent class-based projection. Do not treat this as a way to ask Spring Data to fetch a small set of fields.

A more suitable DTO typically holds the values to read via a constructor, without extending the entity to reuse properties or bypass a generic bound.

### 8.2. Selecting a subtype does not automatically add subtype filtering

Do not pass `PremiumCustomer.class` to a dynamic projection and assume the query will:

- Convert every Customer into a PremiumCustomer.
- Automatically add all required discriminator predicates.
- Drop non-subtype Customers by the same rule across every store.

If you need to read entity subtypes, design queries/repositories around the inheritance mapping supported by the store. A projection type token is not a universal subtype-filtering API.

## 9. Optional, List, and Page do not change element nature

Wrappers describe cardinality or result metadata:

| Return type | What to inspect inside |
| --- | --- |
| `Optional<Customer>` | Entity or no result |
| `Optional<NameContract>` | In the example, the entity through an implemented interface |
| `List<CustomerNamesView>` | Independent projection elements when supported |
| `Page<CustomerNameDto>` | DTOs along with pagination metadata |
| `List<CustomerBase>` | Entity through a superclass if the query/module allows |

Do not conclude a result is a projection just because it sits inside a List or Optional.

### 9.1. Generic collections do not perform projection

Java does not permit direct assignment:

```java
// Invalid even though Customer implements NameContract:
List<NameContract> contracts = customers;
```

when `customers` has type `List<Customer>`.

You can create a collection holding compatible references:

```java
import java.util.ArrayList;
import java.util.List;

List<NameContract> contracts = new ArrayList<>(customers);
```

Yet this is just a new list holding the existing Customer objects. No new DTO or field-selecting query was created.

If both lists have elements and are unmodified:

```java
boolean sameObject =
        contracts.get(0) == customers.get(0); // true
```

This illustrates how "changing the view type" differs from "building a projection result".

## 10. Do not change a base method's return type to force a projection

A repository extending CrudRepository already provides:

```java
Optional<Customer> findById(Long id);
```

Do not redeclare it like this:

```java
// Invalid example of inherited return type:
interface BrokenCustomerRepository
        extends CrudRepository<Customer, Long> {

    Optional<CustomerNamesView> findById(Long id);
}
```

Optional<CustomerNamesView> is not a compatible return type for Optional<Customer>. Generic wrappers do not have the covariance sought here.

Beyond compilation issues, repository base methods carry their own contracts. Do not treat changing the result type name on a base method as a general way to enable projections.

A dedicated query method expresses intent much more clearly:

```java
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {

    Optional<CustomerNamesView> findProjectedById(Long id);
}
```

`Projected` is a descriptive prefix before `By`; the condition still uses the id property. Inherited `findById` keeps its entity contract, while `findProjectedById` is a dedicated query method for projections when the module supports it.

If the feature needs a tenant predicate, use a dedicated query such as `findProjectedByTenantIdAndId(...)` with the corresponding full parameter list.

Some modules offer declared query mechanisms for special cases, yet you must follow the module documentation; do not generalize that any base method can be arbitrarily switched to a DTO.

## 11. Java assignability is an analysis tool, not a complete projection recognizer

`Class.isAssignableFrom` helps inspect the direction of type relationships:

```java
NameContract.class.isAssignableFrom(Customer.class);      // true
CustomerBase.class.isAssignableFrom(Customer.class);      // true
CustomerNamesView.class.isAssignableFrom(Customer.class); // false
CustomerNameDto.class.isAssignableFrom(Customer.class);   // false
```

You can read `A.class.isAssignableFrom(B.class)` as: whether a reference of type B can be assigned to a variable of type A without a narrowing cast, in these reference-type examples.

Check direction matters. If PremiumCustomer extends Customer:

```java
Customer.class.isAssignableFrom(PremiumCustomer.class); // true
PremiumCustomer.class.isAssignableFrom(Customer.class); // false
```

See [Java's Class.isAssignableFrom contract](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html#isAssignableFrom(java.lang.Class)).

### 11.1. A false result is not enough to call a type a DTO projection

A type outside assignability from Customer could be:

- A valid interface projection.
- A valid constructor DTO projection.
- A scalar or aggregate query result type.
- An entity subtype in the reverse relationship direction.
- An unrelated class unsupported by query mapping.

Therefore, do not write a simplistic rule like "not assignable means it is definitely a valid projection".

Spring Data has return-type metadata such as `ReturnedType`, representing the domain type, returned type, and data required to build the result. These concepts help the infrastructure distinguish query requirements rather than relying purely on class names. See [ReturnedType API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/ReturnedType.html).

### 11.2. Runtime proxies can make getClass() misleading

JPA entities can be represented by provider proxies. Interface projections can also be proxies created by the projection infrastructure.

Therefore:

- A runtime class name containing Proxy is not enough to classify it.
- `getClass() == Customer.class` is not a general check for every entity instance.
- A projection proxy does not automatically carry Customer's persistence identity.
- You must consider type relationships, query signatures, mapping, and the data shape returned by the query.

Runtime inspection is helpful during diagnostics, yet it does not replace understanding the result contract.

## 12. Implications for persistence, performance, and API responses

### 12.1. Persistence

With JPA inside an appropriate persistence context scope, an entity can be managed and participate in dirty checking per configuration. Returning an entity typed as NameContract does not turn it into a detached DTO.

A DTO holding only string values like CustomerNameDto does not become a managed Customer merely because it has matching property names.

Do not overgeneralize that conclusion to mean every DTO is completely independent of entities: another DTO might hold an entity reference inside. Check the actual data types retained.

### 12.2. Performance

Returning an entity through a supertype does not create a requirement to select fewer fields.

An independent projection can provide the basis for a module to optimize queries, yet it still depends on:

- Whether the projection is closed or open.
- Derived query vs. explicitly declared query.
- Whether constructors/aliases match.
- Nested relationships and fetch plans.
- Capabilities of the store and provider.

Thus, there are two separate questions:

1. Is this an entity result or a projection result?
2. Which data does the specific query fetch and how much work does it cost?

Answering the first question does not automatically answer the whole second question.

### 12.3. API responses

A Java variable type is not a guaranteed contract for JSON fields. A serializer may inspect runtime types or other application configurations.

If an API should expose only names, an explicit response DTO expresses that contract. Do not rely solely on assigning Customer to NameContract as proof that all other properties definitely disappear from the response.

Selecting data in the query and selecting fields in the API are two related yet distinct decisions.

## 13. Practice: classifying types before writing queries

For each result type you intend to use, walk through these steps in order:

1. Identify the repository's actual domain type.
2. Check whether the domain extends or implements the result type.
3. Check whether the result type is an entity subtype.
4. If it is an independent interface, verify accessors against data provided by the query.
5. If it is an independent DTO, verify constructors and the module's mapping rules.
6. If using dynamic projections, ensure the type token matches T and is supported.
7. Observe the actual query and results for the feature being built.

Useful scenarios:

| Scenario | What to verify |
| --- | --- |
| Customer implements NameContract | Returning NameContract should not be assumed to be a partial projection |
| Customer does not implement CustomerNamesView | Query creates the expected interface projection |
| CustomerNamesProjection extends NameContract | Shared parent does not make Customer implement the child projection |
| CustomerNameDto has matching constructor | DTO is instantiated properly when supported by module |
| Adding `implements projection` to the entity | Whether assumptions about result classification changed |
| Using a superclass of Customer | Results still follow the entity contract if supported by the query |
| Using PremiumCustomer | Subtype mapping and predicates are explicitly defined |
| Using Optional or Page | Inspect the nature of the element type, not just the wrapper |
| Changing select or alias | Whether projection/DTO still has sufficient data and matching types |

These are practice guidelines, not integration tests executed within this lesson.

## 14. Self-check questions

### Question 1: Entity implements an interface with two getters

Customer implements NameContract with two name getters. Is a query returning NameContract guaranteed to fetch only the two name fields?

**Answer:** No. That interface lies inside the entity's implementation hierarchy; the result may be the entity under its contract type. Getter count does not create a partial projection requirement.

### Question 2: Two interfaces with identical method signatures

NameContract and CustomerNamesView have the same getters, yet Customer only implements NameContract. Can they be used interchangeably as the same Java type?

**Answer:** No. Java requires declared type relationships. Identical method shapes do not make Customer automatically implement CustomerNamesView.

### Question 3: Child projection of a domain contract

Customer implements NameContract. CustomerNamesProjection extends NameContract, while Customer does not implement CustomerNamesProjection. Must the child projection become an entity result?

**Answer:** No. Customer is not a CustomerNamesProjection. The child interface can still be an independent projection when accessors and queries are supported.

### Question 4: Using a DTO that extends Customer

Does naming a subclass CustomerSummaryDto make it an independent class-based projection?

**Answer:** No. It remains a subtype of Customer. You need an independent DTO with a matching constructor/mapping if you want to describe a separate read result.

### Question 5: Dynamic projection with an entity-implemented interface

A query has `<T> List<T> ... Class<T>`. Does passing NameContract.class turn that interface into a projection outside the entity type hierarchy?

**Answer:** No. Dynamic projections do not change `extends`/`implements` relationships between types.

### Question 6: Copying a list to an interface type

Does creating `new ArrayList<NameContract>(customers)` materialize new DTOs?

**Answer:** No. It creates a new collection holding references to the existing Customer instances.

### Question 7: Casting an entity to a record

Can a cast turn Customer into a CustomerNameDto containing names?

**Answer:** No. A cast checks runtime type relationships; it does not perform data mapping. You need a constructor, mapper, or supported DTO query.

### Question 8: Are independent types always supported by queries?

Does a class outside Customer's inheritance hierarchy automatically become a valid projection when passed to Class<T>?

**Answer:** No. It must also satisfy constructor/accessor contracts, source data, query form, and module capabilities.

## Key takeaways

- A superclass or interface already implemented by an entity provides a view of the entity through a Java contract.
- An independent projection represents a read-result contract outside that direct inheritance relationship.
- Identical getters, matching field names, or a shared parent interface are not enough to equate two types.
- DTOs do not need—and usually should not—inherit from entities to be used as query results.
- Dynamic projections select the result type without altering type relationships or mappings.
- Wrappers like List, Optional, and Page do not change the entity/projection nature of elements.
- Classifying the result type and verifying the data fetched by the query are two separate steps.
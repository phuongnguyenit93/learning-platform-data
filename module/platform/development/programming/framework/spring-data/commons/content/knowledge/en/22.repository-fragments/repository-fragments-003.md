# Composing Multiple Fragments into One Repository

Repository fragments allow extending a repository with groups of behavior that have their own contracts and implementations. A single repository can simultaneously provide CRUD, custom search, statistics, and other capabilities without cramming all extension code into one giant class.

In Spring Data Commons, this mechanism is built around composition: the repository declares the fragment interfaces, and Spring Data composes the matching implementations into the repository proxy. Composing multiple fragments produces one repository object with multiple capabilities; it does not create a chain that automatically runs every implementation.

## 1. Goals and scope

After this lesson, you will be able to:

- Split repository extensions into multiple contracts with clear responsibilities.
- Declare a repository that extends multiple fragment interfaces.
- Name and organize implementations so Spring Data discovers them properly.
- Distinguish fragments, the repository proxy, and the module's CRUD implementation.
- Explain how methods with overlapping signatures are resolved.
- Design where to coordinate multiple operations and set appropriate transaction boundaries.

The composition mechanism belongs to Commons. Data access APIs such as EntityManager, templates, or a specific store's client belong to the corresponding module and storage technology.

The hands-on examples in this lesson use JPA to provide a concrete implementation. The JPQL statements and persistence annotations in the examples are not universal requirements for all Spring Data fragments.

## 2. Structure of a repository composed from multiple parts

Suppose the customer repository needs three capability groups:

| Capability group | Providing component |
| --- | --- |
| Basic CRUD | The module's repository implementation |
| Find active customers by country | Fragment CustomerSearch |
| Count inactive customers by country | Fragment CustomerStatistics |

The composed repository:

```java
public interface CustomerRepository
        extends CrudRepository<Customer, Long>,
                CustomerSearch,
                CustomerStatistics {
}
```

Two relationships must be distinguished:

- Java sees CustomerRepository inheriting the entire method contract.
- Spring Data needs the corresponding fragment implementations to execute the custom parts.

Declaring only the interfaces does not automatically generate custom execution logic. Conversely, merely creating an implementation class without composing its fragment interface into the repository does not make those methods part of that repository's API either.

### 2.1. One proxy, multiple call forwarding targets

You can picture it as:

```text
Caller
      |
      v
CustomerRepository proxy
      |
      +-- save / findById / delete ... --> module's base repository
      |
      +-- findActiveInCountry(...) ---> CustomerSearchImpl
      |
      +-- countInactiveInCountry(...) -> CustomerStatisticsImpl
```

This is a conceptual diagram of responsibilities. You do not need to assume the proxy has an application-written superclass containing all the methods.

When `findActiveInCountry` is called, Spring Data routes the call to the implementation providing that method. It does not automatically go on to call `countInactiveInCountry`.

## 3. Designing two fragment contracts

A fragment should represent one capability with a clear name and behavior.

### 3.1. Search contract

```java
package com.example.customer;

import java.util.List;

public interface CustomerSearch {

    List<Customer> findActiveInCountry(String country);
}
```

### 3.2. Statistics contract

```java
package com.example.customer;

public interface CustomerStatistics {

    long countInactiveInCountry(String country);
}
```

The two methods serve two distinct questions:

- Which customers are active?
- How many customers are inactive?

There is no need for the statistics implementation to load the list of customers and then count them. Each fragment can choose the data access approach that fits its contract.

Nor does CustomerStatistics need to extend CustomerSearch just because both access Customer. Inheritance relationships should reflect genuine contract needs, not merely domain overlap.

## 4. Laying out interfaces and implementations

With the default implementation postfix Impl, the illustrative structure is:

```text
com.example.customer
  Customer.java
  CustomerRepository.java
  CustomerSearch.java
  CustomerSearchImpl.java
  CustomerStatistics.java
  CustomerStatisticsImpl.java
  CustomerReportService.java
```

Naming relationship to note:

```text
CustomerSearch       -> CustomerSearchImpl
CustomerStatistics   -> CustomerStatisticsImpl
```

The implementation name is tied to the fragment interface name. Not every customization has to live inside a single CustomerRepositoryImpl class.

Organizing around multiple fragment interfaces supports reuse and clean separation of responsibilities. You should not treat the single repository-named custom implementation model as the default place to lump all capabilities together.

### 4.1. Implementation discovery conditions

The example assumes:

- Repository scanning covers the illustrative package.
- Implementations reside within the scope checked by the module's fragment discovery mechanism.
- The implementation postfix is the default value Impl.
- There are no ambiguous implementation candidates caused by duplicate names or conflicting bean configuration.

If a project has changed the postfix via the module's repository configuration, implementation names must match that configuration. Do not infer the postfix from another project.

A fragment implementation is an object managed by Spring during repository creation, so appropriate dependencies can be injected into it. Under the default discovery convention, you do not need to add a stereotype annotation just for a class with the Impl postfix to be recognized as a fragment.

If registering beans manually or dealing with multiple candidates, you must also check bean naming rules and how the module wires fragments. The basic example intentionally uses one unambiguous candidate per contract.

## 5. Illustrative implementation with JPA

This section assumes the application has configured Spring Data JPA, a persistence provider, EntityManagerFactory, and appropriate repository scanning.

The example uses the jakarta.persistence namespace. For a JPA stack using a different namespace, you must use the compatible API set from the same module; do not mix two persistence type systems.

### 5.1. Minimal domain

```java
package com.example.customer;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class Customer {

    @Id
    private Long id;

    private String country;

    private boolean active;

    protected Customer() {
    }

    public Long getId() {
        return id;
    }

    public String getCountry() {
        return country;
    }

    public boolean isActive() {
        return active;
    }
}
```

This is a minimal model for the queries in this lesson. Annotations are placed on fields, so the example uses JPA field access. Data creation, ID generation, and write behaviors should be added according to the application's model.

### 5.2. Search fragment implementation

```java
package com.example.customer;

import java.util.List;
import java.util.Objects;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.springframework.transaction.annotation.Transactional;

public class CustomerSearchImpl implements CustomerSearch {

    @PersistenceContext
    private EntityManager entityManager;

    @Override
    @Transactional(readOnly = true)
    public List<Customer> findActiveInCountry(String country) {
        Objects.requireNonNull(country, "country");

        return entityManager.createQuery(
            "select c from Customer c "
                + "where c.country = :country "
                + "and c.active = true "
                + "order by c.id",
            Customer.class
        )
        .setParameter("country", country)
        .getResultList();
    }
}
```

This fragment only executes a list query. Sorting by ID gives the example a deterministic order; that is a query decision, not an automatic side effect of composition.

The parameter is passed via setParameter. The name country in JPQL refers to the entity property, not an assumption about the table column name.

### 5.3. Statistics fragment implementation

```java
package com.example.customer;

import java.util.Objects;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.springframework.transaction.annotation.Transactional;

public class CustomerStatisticsImpl
        implements CustomerStatistics {

    @PersistenceContext
    private EntityManager entityManager;

    @Override
    @Transactional(readOnly = true)
    public long countInactiveInCountry(String country) {
        Objects.requireNonNull(country, "country");

        return entityManager.createQuery(
            "select count(c) from Customer c "
                + "where c.country = :country "
                + "and c.active = false",
            Long.class
        )
        .setParameter("country", country)
        .getSingleResult();
    }
}
```

The statistics fragment asks for a count directly instead of loading Customers and computing the list size.

Just because both implementations use EntityManager does not mean they need to inherit from each other. EntityManager is injected according to the application's JPA configuration. If there are multiple persistence units, you must configure selection of the right unit and corresponding transaction manager.

## 6. Composing both fragments into the main repository

```java
package com.example.customer;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long>,
                CustomerSearch,
                CustomerStatistics {
}
```

This repository simultaneously provides:

```text
Methods from CrudRepository
Methods from CustomerSearch
Methods from CustomerStatistics
```

A caller only needs a dependency on CustomerRepository:

```java
List<Customer> active =
    customerRepository.findActiveInCountry("VN");

long inactiveCount =
    customerRepository.countInactiveInCountry("VN");
```

The caller does not need to instantiate CustomerSearchImpl or CustomerStatisticsImpl itself. If you manually instantiate these classes with `new`, the objects will not automatically receive an injected EntityManager or Spring's required management mechanisms.

Adding a third fragment can be done by adding the corresponding contract and implementation, then extending that interface in the repository. You do not need to modify the module's CRUD implementation every time a capability is added.

## 7. Coordinating fragments in a service

Composition makes the methods appear together on the repository, but calling multiple methods as part of a business scenario still needs to be written explicitly.

### 7.1. Report result type

```java
package com.example.customer;

import java.util.List;

public record CountryCustomerReport(
    String country,
    List<Customer> activeCustomers,
    long inactiveCount
) {
}
```

The example uses Java 17+ record syntax. It can be replaced with a regular DTO class.

### 7.2. Coordinating service

```java
package com.example.customer;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerReportService {

    private final CustomerRepository customers;

    public CustomerReportService(
            CustomerRepository customers) {
        this.customers = customers;
    }

    @Transactional(readOnly = true)
    public CountryCustomerReport report(String country) {
        if (country == null || country.isBlank()) {
            throw new IllegalArgumentException(
                "Country must not be blank"
            );
        }

        List<Customer> active =
            customers.findActiveInCountry(country);

        long inactive =
            customers.countInactiveInCountry(country);

        return new CountryCustomerReport(
            country,
            active,
            inactive
        );
    }
}
```

The service takes one repository yet uses two capabilities. This is the right place to express coordination, rather than creating circular dependencies between the two fragment implementations.

### 7.3. One transaction is not automatically one snapshot

When JPA transaction configuration is properly set up and calls go through the required proxy, the service's transaction can encompass both reads.

However:

- Fragment composition does not automatically create a shared transaction across multiple calls.
- Two calls may still execute as two separate queries.
- Whether both see the same snapshot depends on the isolation level and the data store.
- The readOnly attribute does not automatically provide every consistency guarantee or forbid every modification across all providers.

Transaction annotations on individual implementations express requirements when called standalone, whereas coordinated operations need boundaries aligned with the business requirement.

If there are multiple transaction managers or multiple data sources, you must specify clearly which manager governs the operation. Simply calling through the same repository interface does not create a distributed transaction.

## 8. Logical results on sample data

Assume the following data:

| id | country | active |
| --- | --- | --- |
| 1 | VN | true |
| 2 | VN | false |
| 3 | VN | true |
| 4 | TH | false |

Expected results:

| Call | Result |
| --- | --- |
| findActiveInCountry("VN") | List of IDs 1 and 3 in ascending order |
| countInactiveInCountry("VN") | 1 |
| findActiveInCountry("JP") | Empty list |
| countInactiveInCountry("JP") | 0 |
| report("VN") | Report containing list of IDs 1, 3 and inactive count equal to 1 |

The report call executes two operations explicitly written in the service. Calling the search method does not automatically trigger the statistics fragment.

The example assumes a stable dataset at the moment of verification. With large datasets, the search contract should consider limits or pagination; composition does not automatically add pagination to a method returning List.

## 9. When two fragments share the same method signature

### 9.1. Overlapping contracts can be valid in Java

Consider an independent example with two fragments:

```java
interface PrimaryLabel {
    String label();
}

interface SecondaryLabel {
    String label();
}
```

A repository composing them:

```java
interface CustomerLabelRepository
        extends Repository<Customer, Long>,
                PrimaryLabel,
                SecondaryLabel {
}
```

Here Repository is `org.springframework.data.repository.Repository`. Assume both fragments have properly discovered implementations that both provide label.

In the composition mechanism, the order in which fragments are declared plays a role in resolving cases where multiple implementations provide the same signature. With the illustrated structure, PrimaryLabel comes first, so its implementation takes precedence for calls to label.

Changing the order can change which implementation is chosen without changing any method name. Therefore, interface order is no longer merely stylistic when overlapping signatures exist.

### 9.2. This is implementation selection, not sequential execution

Calling label once does not automatically run PrimaryLabelImpl followed by SecondaryLabelImpl. It is routed to the winning implementation according to composition rules.

If business logic needs to combine two results, give the methods distinct names or write an explicit coordinating method. Do not rely on position in the extends list to represent a pipeline.

### 9.3. Java must still accept the contract first

Spring Data's mechanism cannot fix every inheritance conflict:

- Two methods with incompatible return types can prevent the interface from compiling.
- Default method conflicts must be resolved according to Java's rules.
- Overloads with different parameter lists are distinct methods.
- Signatures after generic resolution must also be checked carefully.

Only after the Java contract is valid does it make sense to consider which implementation Spring Data routes the call to.

Prefer designs that avoid unintentional name/signature collisions. If you intentionally rely on precedence to replace behavior, document the intent and keep appropriate verification in place.

## 10. Overlapping with a base repository method

A custom fragment can provide a method whose signature matches base repository behavior. In composition, the custom implementation takes precedence to replace the corresponding base repository method.

For example, a custom contract can declare the exact generic signature of save:

```java
interface CustomerSaveCustomization {

    <S extends Customer> S save(S entity);
}
```

If you compose this fragment alongside CrudRepository and provide a matching implementation, that is a decision to replace save behavior, not merely adding a new method name.

Pay special attention to:

- Preserving the exact signature and contract callers expect.
- Defining transactions along with actual data saving behavior.
- Not calling back to customerRepository.save from inside the implementation replacing save expecting it to forward to the original; the call may route back to the fragment itself.
- Not assuming the base repository will automatically run afterward once the custom method finishes.

If you need to change base behavior across a whole group of repositories, a custom base repository is an alternative design option. You should not turn local overrides into a system-wide mechanism merely via unmanaged overlapping signatures.

## 11. Reusing designed fragments

Another repository for the same domain can cherry-pick the capabilities it needs:

```java
package com.example.customer;

import org.springframework.data.repository.Repository;

public interface CustomerReadRepository
        extends Repository<Customer, Long>,
                CustomerSearch,
                CustomerStatistics {
}
```

CustomerReadRepository only exposes the capabilities of the two fragments in the example, whereas the earlier CustomerRepository also exposed CRUD.

This is contract and implementation reuse via composition. The two repository interfaces do not thereby become the same repository bean.

Nor should you assume each repository gets its own separate fragment instance. An implementation bean can be shared depending on the application's configuration and wiring mechanism.

Therefore, avoid storing per-call data in fragment fields:

```text
Do not store the current country in a field for later queries.
Do not store the result list from a previous request.
Use method parameters and local variables for per-call data.
```

Managed dependencies such as EntityManager in the example have a lifecycle controlled by the infrastructure; they are not a place to store per-user search state.

### 11.1. Reuse does not automatically make an implementation store-independent

A fragment using EntityManager and JPQL still depends on JPA. Composing that same interface into a repository for another store type does not automatically convert JPQL into commands suitable for the new store.

You can keep a similar business contract, but you will need a different implementation selected and configured appropriately for the module.

Similarly, if designing a generic fragment, the application must properly resolve the domain type, mapping, and dependencies used by the implementation. A type parameter T does not automatically make concrete query statements generic.

## 12. Avoiding circular dependencies involving fragments

A design that easily causes confusion is:

```text
CustomerSearchImpl needs CustomerRepository
CustomerRepository needs to wire CustomerSearchImpl
```

Depending on initialization and proxying, that design can cause a circular dependency or send calls back into the very method being processed.

If two fragments need to share part of a calculation or data access logic, consider extracting a shared dependency:

```text
CustomerSearchImpl --------+
                          +--> shared helper or access component
CustomerStatisticsImpl ---+
```

If multiple behaviors need to be coordinated into one workflow, a service like CustomerReportService is a clear place for it.

Do not use injecting the composite repository into the fragment itself as a default way to reach the base implementation. You must understand the exact call-forwarding path before designing delegation.

## 13. When should you use multiple fragments?

| Need | Suitable starting point |
| --- | --- |
| A simple query clearly expressed by method name | Module's derived query |
| A standalone custom query that can be declared directly | Module's appropriate query annotation mechanism |
| A group of custom queries with a shared responsibility | One fragment |
| Multiple independent capability groups to compose into a repository | Multiple fragments |
| Coordinating multiple repositories or services into a business flow | Service |
| Changing base behavior across many repositories | Appropriate custom base repository mechanism |

The two JPA queries in this lesson are kept simple to illustrate composition. A real application could express them with derived queries without needing custom implementations.

The value of fragments becomes clearer when there is custom logic, specialized data store APIs, or a reusable group of behaviors. There is no need to create a new fragment for every individual method if those methods share the same responsibility.

## 14. Diagnosing when a repository is not composed properly

| Symptom | What to check |
| --- | --- |
| Repository lacks the custom method at compile time | Does the repository interface extend the fragment interface |
| Spring tries to parse the custom method as a derived query | Was the fragment implementation discovered and wired properly |
| Error reporting property not found from a custom method name | Check discovery before concluding the query name is wrong |
| Implementation is not picked up | Class name, postfix, package, and repository scanning configuration |
| Multiple implementation candidates exist | Bean naming rules and explicit implementation registration |
| EntityManager is null in a manually constructed object | Is the implementation being instantiated with `new` outside Spring |
| Calling a method runs a different implementation than expected | Overlapping signatures and fragment order |
| Recursive calls or circular dependency | Does the fragment call back into the repository containing it |
| Two operations do not share a transaction | Service boundaries, transaction manager, and proxy traversal |
| Works on one module but fails on another | Does the implementation depend on a specific store's API or mapping |

There are two separate layers to verify:

1. **Wiring:** the repository has the right fragments and routes calls to the right implementations.
2. **Data access:** the implementation has valid queries, mappings, transactions, and dependencies.

An error in a JPQL statement does not mean composition is broken. Conversely, a correct query implementation still will not make the repository work if the implementation has not been discovered.

## 15. Points to review when changing structure

When adding or rearranging fragments:

- Check whether method names and signatures collide with other fragments or the base repository.
- If there is an overlap, determine clearly which implementation is selected and why.
- Keep related responsibilities in one fragment so contracts stay easy to understand.
- Place multi-operation coordination logic where execution order and transactions are explicit.
- Verify implementation discovery according to the module's configuration.
- Determine the actual reuse scope of each implementation.

These points help evaluate composition changes. Properties such as query correctness, relationship loading, and performance still need to be verified against the actual data store.

## 16. Self-check exercises

1. What must CustomerRepository declare to have both the search and statistics methods in this lesson?
2. Does creating CustomerSearchImpl without composing CustomerSearch into the repository automatically add the method to the repository API?
3. Does calling findActiveInCountry automatically call countInactiveInCountry afterward?
4. Why is the name CustomerSearchImpl tied to CustomerSearch instead of forcing all code into CustomerRepositoryImpl?
5. If two custom fragments both provide a valid matching signature, what factor must be examined to know which implementation takes precedence?
6. Why does a service calling two fragments need to define its own transaction boundary?
7. Can this exact JPQL implementation be used as-is across every Spring Data module?
8. If a custom method is parsed as a derived query, what should you check first?

Suggested answers:

1. Extend both CustomerSearch and CustomerStatistics, while ensuring the corresponding implementations are discovered.
2. No. The repository API must compose the fragment contract.
3. No. Each call is routed to the implementation of that specific method.
4. Because the fragment model ties implementations to individual capability contracts, making it easy to compose multiple independent parts.
5. The order of custom fragments in composition, along with the associated precedence rules.
6. Composition only combines capabilities; it does not automatically group multiple calls into a single transaction unit.
7. No. JPQL and EntityManager are JPA-specific dependencies.
8. Check the implementation name, postfix, discovery scope, and fragment composition.

The guiding principle is to split contracts by capability, provide corresponding implementations, and compose them via the repository interface. Business sequencing, transactions, and data store capabilities must be designed explicitly alongside the composition mechanism.
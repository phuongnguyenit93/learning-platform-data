# Declaring a Fragment Interface and Implementation Class

## 1. What problem do repository fragments solve?

A repository typically needs several kinds of behavior:

- Built-in operations such as `save`, `findById`, and `deleteById`.
- Queries derived from method names.
- A group of methods that require custom implementation logic.

In Spring Data Commons, **repository fragments** let you declare and compose custom groups of behavior into a repository. The basic model consists of:

1. A fragment interface that defines the contract.
2. An implementation class that fulfills that contract.
3. A repository interface that extends the fragment.

Naming example:

~~~text
CustomerSearchFragment
        ↑ implements
CustomerSearchFragmentImpl

CustomerRepository
        extends CustomerSearchFragment
        and the store's repository interface
~~~

Callers only need to work with `CustomerRepository`. The repository proxy created by Spring Data routes calls to the appropriate implementation.

The goal of this lesson is to declare this structure correctly, understand how Spring Data locates implementations, and recognize common configuration errors. The examples use Spring Data JPA for data access; the fragment mechanism belongs to the common abstraction, while query APIs inside the implementation remain store-specific.

## 2. Distinguishing the three roles

| Component | Question it answers | Example |
| --- | --- | --- |
| Fragment interface | Which methods belong to this custom behavior group? | `CustomerSearchFragment` |
| Fragment implementation class | How are those methods executed? | `CustomerSearchFragmentImpl` |
| Repository interface | What combined capabilities does the repository provide? | `CustomerRepository` |

### 2.1. An interface is a contract, not an implementation

~~~java
public interface CustomerSearchFragment {

    List<Customer> searchActiveInCountry(
            String country,
            int maximumResults);
}
~~~

The signature above does not tell Spring Data how to execute the query. The logic lives in the corresponding implementation class.

You should not add a custom method to a repository and assume Spring will automatically guess the implementation. If a method is not provided by a fragment, the base repository, or a valid query mechanism, repository initialization can fail.

### 2.2. The repository does not implement all methods itself

~~~java
public interface CustomerRepository
        extends JpaRepository<Customer, Long>,
                CustomerSearchFragment {
}
~~~

This is still an interface. Spring Data creates a proxy and composes the implementations; you do not have to create a class and rewrite all CRUD methods of `JpaRepository` yourself.

The fragment class only implements `CustomerSearchFragment`, not `CustomerRepository` as a whole:

~~~java
public class CustomerSearchFragmentImpl
        implements CustomerSearchFragment {
    // Only implements the fragment behavior.
}
~~~

The snippet above only illustrates the structure. The complete class later in this lesson will include the method body.

## 3. Naming conventions and package layout

With the default `Impl` postfix, the implementation name is built from the **fragment interface name**:

~~~text
CustomerSearchFragment + Impl
= CustomerSearchFragmentImpl
~~~

A simple layout:

~~~text
com.example.customer
├── Customer.java
├── CustomerSearchFragment.java
├── CustomerSearchFragmentImpl.java
├── CustomerRepository.java
└── CustomerSearchService.java
~~~

Placing the repository, fragment, and implementation in the same package as shown above makes discovery easy to observe. That package must fall within the repository configuration scope of the Spring Data module in use.

### 3.1. Class name follows the fragment

| Fragment interface | Configured postfix | Corresponding implementation name |
| --- | --- | --- |
| `CustomerSearchFragment` | `Impl` | `CustomerSearchFragmentImpl` |
| `CustomerSearchFragment` | `Custom` | `CustomerSearchFragmentCustom` |
| `CustomerStatistics` | `Impl` | `CustomerStatisticsImpl` |

In the fragment model covered in this lesson, do not arbitrarily rename the implementation to `CustomerRepositoryImpl` when the interface being implemented is `CustomerSearchFragment`. Naming based on the repository is a different convention; it does not replace the explicit fragment declaration used here.

### 3.2. The postfix is configurable, but must stay consistent

Some store annotations that enable repositories provide a `repositoryImplementationPostfix` attribute. For example, JPA allows configuring that attribute on `@EnableJpaRepositories`.

If you change the postfix to `Custom`, the example's implementation must be named accordingly. Do not keep `CustomerSearchFragmentImpl` and expect a configuration looking for the `Custom` postfix to infer it automatically.

This exercise keeps the default `Impl` postfix to focus on the structure. There is no need to add postfix customization configuration just to use an ordinary fragment.

### 3.3. A fragment interface does not need to be a standalone repository

`CustomerSearchFragment` here is an ordinary Java interface. It does not extend `Repository` and does not need to become a Spring Data repository bean on its own.

`@NoRepositoryBean` is used for intermediate interfaces within the repository hierarchy that should not be instantiated independently. You do not need to add that annotation merely because an interface is used as a fragment.

## 4. Complete example: searching active customers by country

Suppose the business requirements are:

- A country code is required.
- Only return customers with `active = true`.
- Maximum results from `1` to `100`.
- Sort by name and then by ID as a tie-breaker for identical names.
- Return an empty list if there are no results.

The example assumes the application already has JPA configuration, a data source, and appropriate entity/repository scanning scope. Each Java block below corresponds to a file in the `com.example.customer` package.

### 4.1. Customer entity

~~~java
package com.example.customer;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String displayName;

    @Column(nullable = false)
    private String country;

    @Column(nullable = false)
    private Boolean active;

    public Customer() {
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getCountry() {
        return country;
    }

    public void setCountry(String country) {
        this.country = country;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
~~~

The example convention stores countries using uppercase codes such as `VN`. Required properties should be set appropriately by the application when writing data.

The JPA annotations are details of the adapter being demonstrated, not a universal requirement across all Spring Data stores.

### 4.2. Declaring the fragment interface

~~~java
package com.example.customer;

import java.util.List;

public interface CustomerSearchFragment {

    List<Customer> searchActiveInCountry(
            String country,
            int maximumResults);
}
~~~

The interface expresses a clearly named group of behaviors. It does not contain `EntityManager` and does not force callers to know JPQL strings.

A contract returning `List<Customer>` means this is a list limited in element count. It does not provide a total count, offset, or page metadata. If callers need true pagination, you must design a signature and implementation that fulfill that requirement.

### 4.3. Writing the implementation class

~~~java
package com.example.customer;

import java.util.List;
import java.util.Locale;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.transaction.annotation.Transactional;

public class CustomerSearchFragmentImpl
        implements CustomerSearchFragment {

    @PersistenceContext
    private EntityManager entityManager;

    @Override
    @Transactional(readOnly = true)
    public List<Customer> searchActiveInCountry(
            String country,
            int maximumResults) {

        if (country == null || country.trim().isEmpty()) {
            throw new IllegalArgumentException(
                    "Country code must be provided");
        }

        if (maximumResults < 1 || maximumResults > 100) {
            throw new IllegalArgumentException(
                    "Maximum results must be between 1 and 100");
        }

        String countryCode =
                country.trim().toUpperCase(Locale.ROOT);

        return entityManager.createQuery(
                "select c from Customer c " +
                "where c.country = :country " +
                "and c.active = true " +
                "order by c.displayName asc, c.id asc",
                Customer.class)
                .setParameter("country", countryCode)
                .setMaxResults(maximumResults)
                .getResultList();
    }
}
~~~

Points to observe:

- The class is named `CustomerSearchFragmentImpl` and implements the right interface.
- `@Override` lets the compiler verify that the signature matches the contract.
- `@PersistenceContext` asks Spring's JPA infrastructure to inject an `EntityManager` reference.
- The query conditions reside in the implementation rather than being generated from the method name.
- The country value is passed via a query parameter.
- `setMaxResults` limits the data returned from the query.
- `getResultList` returns an empty list if no matching records exist.

Normalizing the country code on input does not automatically fix stored data that deviates from the convention. String ordering also depends on the data store's collation rules; the example only states sorting by name with ID as a tie-breaker.

### 4.4. Composing the fragment into the repository

~~~java
package com.example.customer;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long>,
                CustomerSearchFragment {

    List<Customer> findByCountry(String country);
}
~~~

This repository has three sources of behavior:

| Method | Implementation source |
| --- | --- |
| `save`, `findById`, and other CRUD methods | JPA base repository |
| `findByCountry` | Method-name query derivation mechanism |
| `searchActiveInCountry` | `CustomerSearchFragmentImpl` |

There is no need to redeclare `searchActiveInCountry` in `CustomerRepository` because it is already inherited from the fragment.

If you only write a properly named class but forget `extends CustomerSearchFragment` on the repository, the repository does not expose that method through its contract.

### 4.5. Calling through the repository from a service

~~~java
package com.example.customer;

import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class CustomerSearchService {

    private final CustomerRepository repository;

    public CustomerSearchService(CustomerRepository repository) {
        this.repository = repository;
    }

    public List<Customer> search(
            String country,
            int maximumResults) {

        return repository.searchActiveInCountry(
                country,
                maximumResults);
    }
}
~~~

The service uses constructor injection and depends only on the repository interface. Callers do not need to look up or instantiate `CustomerSearchFragmentImpl` themselves.

Do not call `new CustomerSearchFragmentImpl()` outside Spring and immediately invoke the method in the example: that manually created instance has not had `EntityManager` injected and does not pass through the required proxy/transaction infrastructure.

## 5. How does Spring Data compose the implementations?

Conceptually, repository creation proceeds as follows:

1. The repository infrastructure detects `CustomerRepository` within the configured scope.
2. It identifies the interfaces extended by the repository, including `CustomerSearchFragment`.
3. It searches for an implementation matching the fragment and the postfix convention.
4. The implementation is integrated into the repository's composition.
5. The proxy routes each method call to the corresponding handler.

~~~mermaid
flowchart TD
    C["Service calls CustomerRepository"] --> P["Repository proxy"]
    P --> B["Base repository: CRUD"]
    P --> Q["Derived query from method name"]
    P --> F["CustomerSearchFragmentImpl"]
    F --> E["EntityManager in the JPA example"]
~~~

This is a diagram of responsibilities, not a list of internal classes that callers need to create themselves.

### 5.1. extends determines the repository contract

If the repository does not extend `CustomerSearchFragment`, a variable of type `CustomerRepository` will not have the fragment method in the contract being studied.

~~~java
// Missing the fragment extension:
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
~~~

The trimmed snippet above is an example of a declaration error relative to the requirement. Placing a `CustomerSearchFragmentImpl` class in the same project does not automatically add the method to the repository interface.

The fix is to add `CustomerSearchFragment` to the list of extended interfaces, as shown in the complete version.

### 5.2. implements determines the implementation contract

The implementation class must implement the exact interface:

~~~java
public class CustomerSearchFragmentImpl
        implements CustomerSearchFragment {
    // Method body with matching signature.
}
~~~

When writing a real implementation, `@Override` helps catch mistakes such as:

- Misspelling the method name.
- Changing parameter types.
- Missing a parameter.
- Returning an incompatible type.

Having a similarly named method in a class is not a substitute for properly implementing the contract.

### 5.3. Right name and right package are two distinct requirements

The name `CustomerSearchFragmentImpl` may be right, but if the class sits outside the implementation discovery scope, the repository infrastructure may still fail to find it.

Conversely, a class located in a scanned package whose name does not follow the configured convention will not automatically be composed into the right fragment either.

In the example, placing the types in the same package and using the default postfix reduces variables when getting started.

### 5.4. Stereotype annotations do not create fragment relationships on their own

In the convention-based discovery path of the example, you do not need to add `@Repository` to the implementation class just to prove it is a fragment. Spring Data uses interface, implementation, and configuration metadata to build the composition.

An arbitrary class annotated with `@Component` or `@Repository` does not automatically become the implementation for every repository that happens to have a matching method.

If you need to register or wire an implementation explicitly, you must follow the mechanism supported by the module, including identifying the appropriate bean. Do not use multiple implementations for the same contract without clearly specifying how one is selected.

## 6. Dependency injection and implementation state

### 6.1. Let Spring manage the lifecycle

A fragment may need dependencies such as:

- A store access API.
- A condition normalization component.
- A bean that provides time.
- A collaborator dedicated to read/write logic.

Regular bean dependencies can be passed via the constructor. In the JPA example, `EntityManager` is injected with `@PersistenceContext` to use the application's persistence infrastructure properly.

If there are multiple persistence units, you need to configure selection of the appropriate persistence unit. Discovering a fragment does not automatically decide which business data source to use.

### 6.2. Do not store request inputs in fields

Do not structure the implementation like this:

~~~java
// Do not use fields to hold per-call state:
// private String currentCountry;
// private int currentMaximumResults;
~~~

An implementation instance can typically be shared across many calls. Writing per-request input into fields allows concurrent calls to interfere with one another.

In the complete example:

- `countryCode` is a local variable.
- `maximumResults` is a parameter.
- The query object is created and used inside the method.
- Fields only hold infrastructure-injected dependencies.

An `EntityManager` reference injected according to Spring/JPA's management model does not mean you should also store an active query or a per-user entity in a fragment field.

### 6.3. Do not create circular dependencies by calling back into the fragment method itself

Do not inject `CustomerRepository` itself into `CustomerSearchFragmentImpl` just so the implementation can call `repository.searchActiveInCountry(...)`.

That design can create a circular dependency or route the call right back into the same method currently being handled. A fragment should carry out its logic through appropriate dependencies rather than calling back in a loop into the very contract it implements.

If multiple classes need to share an algorithm, extract that algorithm into a collaborator with clear responsibilities. If multiple repositories need orchestration, an application-layer service is usually a more appropriate place.

## 7. Transactions in the example belong to the JPA scope

The implementation method has:

~~~java
@Transactional(readOnly = true)
public List<Customer> searchActiveInCountry(
        String country,
        int maximumResults) {
    // Query logic.
}
~~~

This annotation expresses the transaction choice for the read method in the JPA example. The transaction infrastructure must be properly configured for the annotation to take effect.

Do not deduce that every custom method automatically inherits all transaction settings of every CRUD method merely because the repository extends `JpaRepository`.

Points to distinguish:

- A fragment is a way to compose behavior into a repository.
- A transaction is an execution and resource management mechanism.
- `readOnly` does not automatically create a stable snapshot for every read.
- A JPA transaction does not automatically span an additional store.

If the implementation uses another store, the data access API and transaction mechanism must match that store. Keeping a similar interface does not make the implementation persistence-independent.

## 8. How far can an interface be shared?

### 8.1. Separating the contract does not automatically grant portability

`CustomerSearchFragment` does not reference `EntityManager`, so its contract does not directly depend on JPA APIs. However, it still returns `Customer`, which is the JPA entity in the example.

If you want the same read contract across multiple stores with different models, you must revisit the input and output types, such as using dedicated DTOs. Each adapter then provides an appropriate implementation.

Do not simply swap the `EntityManager` import for another API and assume all queries and transactions retain the exact same semantics.

### 8.2. Reuse fragments when responsibilities genuinely match

A fragment can be useful when multiple repositories need a group of behaviors with a clear contract. However, a concrete implementation hardcoding `Customer` does not automatically become a generic implementation for every entity.

Requirements such as determining the domain type at runtime, repository metadata, or shared operations across multiple entity types require a dedicated design. Do not add a `<T>` type parameter merely to disguise logic that is actually fixed to one model.

At the initial declaration step, prefer a small fragment with a clear name and an implementation that faithfully fulfills its contract.

### 8.3. Keep method groups cohesive

A search fragment can contain read methods around the same theme. It should not simultaneously hold every miscellaneous operation that has nowhere else to go.

| Need | Usually appropriate organization |
| --- | --- |
| Simple queries clearly expressed by method names | Use the repository's query mechanism |
| Group of custom operations tied to accessing a domain/store | Fragment |
| Orchestrating multiple repositories in a business workflow | Service |
| Changing foundational behavior across a wider set of repositories | Consider the appropriate base repository mechanism |
| Automatically updating created/modified metadata | Corresponding auditing and lifecycle mechanisms |

The table is a guide to responsibilities, not a mandate to create a fragment for every long method.

## 9. Methods with overlapping signatures must be designed intentionally

A repository can compose multiple fragments. When fragments or the base repository involve the same signature, composition order and precedence rules become important.

For an introductory lesson, choosing a specialized method like `searchActiveInCountry` avoids accidentally colliding with CRUD methods.

If you want to customize a built-in method such as `save`:

- Clearly define the contract's signature and generics.
- Understand the module's fragment composition rules and base implementation.
- Ensure required behaviors such as transactions and write semantics remain appropriate.
- Verify which method actually receives the call.

Merely having a method named `save` in a class does not prove you have successfully replaced the repository's behavior.

If multiple fragments accidentally expose the same method, clarify responsibilities or refactor the design before relying on declaration order to resolve ambiguity.

## 10. Observing expected behavior

Assume stable data during the example call:

| id | displayName | country | active |
| --- | --- | --- | --- |
| 11 | An | VN | true |
| 12 | An | VN | true |
| 13 | Binh | VN | true |
| 14 | Chi | VN | false |
| 15 | David | US | true |

Call:

~~~java
List<Customer> customers =
        repository.searchActiveInCountry(" vn ", 2);
~~~

According to the contract and implementation:

1. Input is normalized to `VN`.
2. Customers with `active = false` are excluded.
3. Customers belonging to `US` are excluded.
4. Matching customers are sorted by name and ID.
5. The limit of `2` is applied.

On the sample data with the corresponding string ordering, the result is customers with IDs `11` and `12`.

| Scenario | Defined behavior |
| --- | --- |
| Country `" vn "`, limit `2` | Normalizes input, returns at most two matching customers |
| Country `"US"`, limit `10` | Returns customer ID `15` on the sample dataset |
| Country with no matching data | Returns an empty list |
| `null` or whitespace-only country | `IllegalArgumentException` |
| Limit `0` or greater than `100` | `IllegalArgumentException` |
| Two people with the same name | Tie-broken by ascending ID |
| More matching people than the limit | Returns at most the requested count |

Do not treat `customers.size()` as the total number of matching customers in the store: the list has been capped. If you need totals and pages, design a method with an appropriate contract.

The results in the table illustrate expected behavior, not a claim of having executed the application or queried a specific database.

## 11. Identifying errors by symptom

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Cannot call the method on the repository variable | Repository does not yet extend the fragment interface | The repository's `extends` list |
| Implementation class fails to compile | Signature does not match the interface | Method name, parameters, return type, and `@Override` |
| Repository initialization fails mentioning method name parsing | Custom behavior was not composed; method is treated as a derived query | Naming, package, and fragment relationship |
| Implementation has the right name but is not used | Outside discovery scope or mismatched configured postfix | Package location and `repositoryImplementationPostfix` |
| Multiple implementation candidates exist | Multiple matching classes or beans without clear selection | Module-specific discovery/wiring rules |
| `EntityManager` is `null` when called | Instance manually created outside container or missing injection setup | Bean lifecycle and persistence configuration |
| Circular dependency or repeated self-invocation | Fragment calls back into the repository/method it implements | Dependency direction and collaborators |
| Inputs across requests interfere with each other | Per-call state stored in fields | Move request data to local variables |
| Changing stores breaks the implementation | Query logic depends on the old store's API | Separate contracts and use appropriate adapters |
| Need page metadata but only receive List | Contract only limits the number of elements | Redesign a paginated method |

When troubleshooting, start from the three relationships: **repository extends fragment**, **implementation implements fragment**, **implementation is discovered according to configuration**. Only then inspect the query logic inside.

## 12. How to read a complete fragment declaration

With the existing example, it can be summarized briefly as:

~~~text
CustomerSearchFragment
    declares the searchActiveInCountry behavior

CustomerSearchFragmentImpl
    executes that behavior using EntityManager

CustomerRepository
    extends the fragment and JpaRepository

CustomerSearchService
    calls through CustomerRepository
~~~

The fragment interface holds the contract, the implementation holds the custom logic, and the repository proxy composes that behavior with built-in capabilities. Using the right naming, placing files in the right package scope, and letting Spring manage dependencies are the foundational steps for a fragment to work properly.

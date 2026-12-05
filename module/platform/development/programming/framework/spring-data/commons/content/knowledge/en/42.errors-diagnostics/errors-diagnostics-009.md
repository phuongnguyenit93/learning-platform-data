# Fragment not loaded, wrong Impl name, or duplicate method

A custom method with a complete implementation can still fail to be invoked when called through a repository. The cause usually lies in one of three links: the repository does not extend the fragment interface, the infrastructure did not locate the right implementation, or another implementation is claiming the same method signature.

In the **Errors and diagnostics** chapter of the **SPRING_DATA_COMMONS** module, this lesson covers how to trace repository composition from fragments, fix naming conventions, and distinguish discovery errors from dispatch errors. The shared extension mechanism must coordinate properly with CRUD, derived queries, metadata, and the actual storage module; a class with an `Impl` suffix does not automatically become every kind of custom repository.

## 1. A repository is a composition, not just a single implementation class

A repository can combine:

- The store's base implementation for CRUD methods.
- Additional capabilities provided by the module, such as supported query executors.
- One or more custom application fragments.
- Query methods and invocation handling by the repository infrastructure.

Model to observe:

```text
CustomerRepository proxy
    |
    +-- Store CRUD
    |
    +-- CustomerSearch -> CustomerSearchImpl
    |
    +-- Another fragment if declared
    |
    +-- Corresponding query method execution mechanism
```

For a custom method to be invoked properly, all of these must hold simultaneously:

1. The method contract belongs to a fragment interface extended by the repository.
2. An implementation fulfills that exact contract.
3. The implementation is discovered or registered by a mechanism recognized by the repository.
4. No unintended dispatch conflict exists.

The [Spring Data Commons custom repository implementations](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html) documentation describes this composition model and fragment mechanism.

## 2. A valid fragment structure for reference

This illustration uses Spring Data JPA. The `Customer` domain has a `UUID` ID, name, and tenant ID. Entity mapping, JPA configuration, and connection details are assumed to exist.

Input and output types:

```java
package com.example.customer.persistence;

public record CustomerSearchCriteria(long tenantId, String name) {
}
```

```java
package com.example.customer.readmodel;

import java.util.UUID;

public record CustomerCard(UUID id, String name) {
}
```

### 2.1. Fragment interface

```java
package com.example.customer.persistence;

import com.example.customer.readmodel.CustomerCard;

import java.util.List;

public interface CustomerSearch {

    List<CustomerCard> searchByCriteria(CustomerSearchCriteria criteria);
}
```

This fragment does not need to extend `CrudRepository` itself. It simply describes the custom capability that the repository will compose.

### 2.2. Implementation using the default suffix

```java
package com.example.customer.persistence.custom;

import com.example.customer.persistence.CustomerSearch;
import com.example.customer.persistence.CustomerSearchCriteria;
import com.example.customer.readmodel.CustomerCard;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

public class CustomerSearchImpl implements CustomerSearch {

    @PersistenceContext
    private EntityManager entityManager;

    @Override
    @Transactional(readOnly = true)
    public List<CustomerCard> searchByCriteria(
            CustomerSearchCriteria criteria) {
        if (criteria == null || criteria.tenantId() <= 0
                || criteria.name() == null || criteria.name().isBlank()) {
            throw new IllegalArgumentException("Invalid search criteria");
        }

        return entityManager.createQuery("""
                select new com.example.customer.readmodel.CustomerCard(
                    c.id, c.name)
                from Customer c
                where c.tenantId = :tenantId
                  and c.name = :name
                order by c.id
                """, CustomerCard.class)
                .setParameter("tenantId", criteria.tenantId())
                .setParameter("name", criteria.name().strip())
                .getResultList();
    }
}
```

JPQL uses the entity name `Customer` and the attributes assumed above. The example uses a suitably configured JPA persistence context and transaction manager. If the application has multiple persistence units or managers, specify the right resources rather than assuming every fragment shares one source.

### 2.3. Repository extending the fragment

```java
package com.example.customer.persistence;

import com.example.customer.domain.Customer;
import org.springframework.data.repository.CrudRepository;

import java.util.UUID;

public interface CustomerRepository
        extends CrudRepository<Customer, UUID>, CustomerSearch {
}
```

The links to cross-check are the pair **CustomerSearch → CustomerSearchImpl**, together with the relationship `CustomerRepository extends CustomerSearch`. Simply creating the implementation class while forgetting the final inheritance link will not compose the custom capability into the repository.

## 3. Naming convention: base it on the fragment, do not guess from the final repository

With the default `Impl` postfix:

| Fragment interface | Implementation by convention |
| --- | --- |
| `CustomerSearch` | `CustomerSearchImpl` |
| `CustomerArchive` | `CustomerArchiveImpl` |
| `CustomerStatistics` | `CustomerStatisticsImpl` |

Do not assume `CustomerRepositoryImpl` is the implementation name for all fragments of `CustomerRepository`.

Spring Data previously had a single-custom-implementation convention based on the final repository name plus postfix. Current documentation treats that single-custom implementation naming style as a legacy approach discouraged for new designs, favoring the fragment model instead. Because compatibility mechanisms remain, a class named under the old convention can still be picked up unintentionally.

Therefore, when migrating from the old structure to fragments:

- Identify which implementation each custom interface needs.
- Check whether a class named after the final repository plus postfix still exists and is still discovered.
- Do not just rename one file and leave both the old and new implementations participating unexpectedly.

This is a composition rule, not a requirement that every implementation in a project must share one fixed name.

### 3.1. The postfix might have been changed

JPA configuration example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(
        basePackages = "com.example.customer.persistence",
        repositoryImplementationPostfix = "Custom")
public class CustomerRepositoryConfiguration {
}
```

When this configuration manages the repository, the conventional name for fragment `CustomerSearch` will use the `Custom` postfix, i.e. `CustomerSearchCustom`.

If the class is still `CustomerSearchImpl`, check the active registration setup instead of continuing to assume the `Impl` suffix is always the active default. This annotation illustrates only the repository configuration part; it is not a complete JPA configuration.

Options for postfix, scan scope, and repository base class are separate items in the [EnableJpaRepositories API](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/config/EnableJpaRepositories.html). For other modules, use the corresponding configuration mechanism.

## 4. Right name, but wrong package or classpath

The repository infrastructure has a discovery scope for fragment implementations. A class sitting in an arbitrary package on the classpath is not guaranteed to be composed into every repository automatically.

With the illustrative structure:

```text
com.example.customer.persistence
    CustomerRepository
    CustomerSearch
    CustomerSearchCriteria

com.example.customer.persistence.custom
    CustomerSearchImpl
```

the implementation sits within an appropriate namespace underneath where the repository is found. When moving the class to a module or package outside that scope, re-evaluate how it is registered.

### 4.1. Component scan and fragment discovery are two different questions

An implementation bean existing in the `ApplicationContext` does not prove that the repository proxy wired that bean for the custom method.

Nor should you assume an implementation without `@Component` will definitely not be found: the repository infrastructure has mechanisms to discover and register implementations by convention, then process dependency injection as an appropriate bean.

Adding `@Repository` or `@Component` may help a specific bean design, but it does not automatically fix a wrong fragment name, missing inheritance link, or wrong postfix.

### 4.2. When the class lives in an external library

If the fragment implementation is packaged inside an archive under a different namespace, local convention scanning may miss it. Use the fragment contribution or registration mechanism supported by the Spring Data version in use.

Current documentation describes registering fragments via library metadata. This is an option for separately distributed extensions; it is not a reason to widen component scan across the entire classpath to solve every case.

Before switching mechanisms, verify that the artifact containing the implementation is actually present at runtime and that test configurations use the same registration mechanism.

## 5. Implementation is present, but the method does not match

### 5.1. Use `implements` and `@Override` to catch signature mismatches

The fragment requires:

```java
List<CustomerCard> searchByCriteria(CustomerSearchCriteria criteria);
```

A method with the same name taking `String` or a `Criteria` class from another package is not the same contract. Parameter types and return-type relationships must be Java-compatible.

Declaring `implements CustomerSearch` along with `@Override` on the method lets the compiler catch many mistakes early. If `implements` is omitted and a similar-looking method happens to be written, a reader can easily misassume the infrastructure will wire it as intended.

### 5.2. Overloading is not overriding

The following two methods are two distinct overloads:

```java
List<CustomerCard> searchByCriteria(CustomerSearchCriteria criteria);
List<CustomerCard> searchByCriteria(String text);
```

Having the `String` overload on the implementation is not enough to serve a call taking `CustomerSearchCriteria`. When setting breakpoints, select the exact signature being invoked.

### 5.3. Generics and erasure must preserve a consistent contract

A generic fragment can declare:

```java
public interface GuardedSave<T> {

    <S extends T> S save(S entity);
}
```

If the goal is to intercept the corresponding CRUD signature, the implementation must fulfill a compatible contract. Do not arbitrarily change it to `Object save(Object)` or a similar method and rely on casts to treat it as properly overridden.

Some generic or return-type conflicts are rejected by Java at compile time; those are not Spring Data runtime errors. Clearly distinguish compiler errors from valid methods dispatched to a different implementation.

## 6. When a custom method is misinterpreted as a query method

A common symptom is a query creation error or a missing-property error referencing the custom method's name.

For example, `searchByCriteria(CustomerSearchCriteria)` is designed for the implementation to build a query itself. If the infrastructure fails to pick up the corresponding custom implementation, it may route the method through query processing under the store's lookup configuration. Because `Customer` has no `criteria` property, the observed error can look like a derived query error.

Do not assume the fix is adding a `criteria` property to the entity or renaming the method to a very long derived query chain. First ask which kind of method this is:

```text
Method was meant as a derived query?
    -> Check property names, operators, and store support.

Method was meant as a custom fragment?
    -> Check fragment interface, implementation, name, and discovery.
```

Exception types, failure timing, and exact messages depend on the version, store, and bootstrap mode. Do not expect every missing-fragment case to produce the exact same error line.

If the repository initializes lazily, the application may start up while the error appears only when calling the method. Checking only that the context started is not enough to prove the fragment is usable.

## 7. Bean names and multiple implementations with the same name

Two `CustomerSearchImpl` classes can exist in two different packages. The infrastructure must resolve candidates using discovery rules and bean names, not by the folder ordering a developer sees.

When multiple candidates exist, record explicitly:

- Fully qualified class name of each implementation.
- Registered bean name or conventionally generated name.
- Active postfix.
- Which repository configuration manages the repository.
- Which bean composition ultimately references.

Do not add `@Primary` and assume fragment discovery rules are fixed. Standard container dependency selection and repository infrastructure wiring of implementations are related but distinct mechanisms.

Similarly, `@Qualifier` on a service selecting a repository bean does not change the internal implementation inside that repository proxy.

### 7.1. Manual wiring with a matching name

When an explicit bean declaration is needed, you can use the conventional name recognized by the configuration. With the example's `Impl` postfix:

```java
import com.example.customer.persistence.custom.CustomerSearchImpl;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CustomerSearchWiring {

    @Bean("customerSearchImpl")
    CustomerSearch customerSearchFragment() {
        return new CustomerSearchImpl();
    }
}
```

This configuration assumes `CustomerSearch` is imported or in the same package and persistence annotation processing is enabled. The returned object is a Spring-managed bean, so the implementation's `@PersistenceContext` field is handled by JPA infrastructure.

This is a deliberate wiring option so the infrastructure references the corresponding bean, not a requirement to always declare an extra bean alongside every auto-discovered implementation. If the postfix changes, the bean name and matching mechanism must be aligned as well.

Do not instantiate the implementation with `new` inside a service and treat that call as equivalent to calling through the repository: you then take a different execution path and may bypass required injection or advice.

## 8. Duplicate methods: calling the wrong one without throwing an error

Suppose two fragments share the same signature:

```java
public interface LiveCustomerSearch {
    List<CustomerCard> searchByCriteria(CustomerSearchCriteria criteria);
}

public interface ArchivedCustomerSearch {
    List<CustomerCard> searchByCriteria(CustomerSearchCriteria criteria);
}
```

The repository combines both:

```java
public interface CustomerRepository
        extends CrudRepository<Customer, UUID>,
                LiveCustomerSearch,
                ArchivedCustomerSearch {
}
```

Assume both implementations are registered properly. Under Spring Data's fragment model, custom implementations are composed in declaration order; this order resolves conflicts when multiple fragments contribute the same method signature. Consequently, the method can route to the higher-precedence implementation without throwing a "duplicate method" runtime error.

What needs fixing is not just getting the context to start. You must clarify whether business logic intends to query live customers or archived customers.

### 8.1. Ways to reduce ambiguity

If the two behaviors genuinely differ, use methods that express different meanings, such as:

```java
searchLiveByCriteria(criteria)
searchArchivedByCriteria(criteria)
```

If only one capability is desired, remove the unnecessary fragment from the composition. If precedence order is intentional, make it explicit in the design and add tests confirming the dispatch path.

Do not treat accidentally swapping interface order as a sustainable fix without explaining why that behavior was chosen.

### 8.2. Do not confuse with Java conflicts

Two interfaces with same-named methods having different parameters can form valid overloads. Two methods with incompatible return types or conflicting `default` methods may be rejected by Java right at the extending interface declaration.

Runtime fragment ordering cannot fix a Java declaration that does not compile. Resolve type contracts first, then analyze repository implementation precedence.

## 9. Custom fragments can take precedence over base CRUD

A custom implementation can claim a method with the same signature as the base implementation or a repository aspect. Spring Data documentation notes that custom fragments have higher precedence than those base components.

Example of a repository intentionally using a `GuardedSave` fragment:

```java
public interface CustomerRepository
        extends CrudRepository<Customer, UUID>, GuardedSave<Customer> {
}
```

If `GuardedSaveImpl` is composed properly and provides the matching `save`, calling `repository.save(customer)` can route through the custom behavior. This is a powerful extension capability, so intent must be clear.

### 9.1. Avoid calling back into the same repository proxy to perform the same method

If the custom `save` implementation calls `customerRepository.save(entity)` back on the same proxy carrying that fragment, the call can loop back into the custom `save` again, creating infinite recursion or wiring circular dependencies.

Choose a persistence access approach appropriate to the module, or place the check in a service if it is a simple business requirement. Do not copy a generic persist/merge snippet and assume every store shares the same new-entity detection, versioning, and auditing mechanisms.

### 9.2. Separate fragments differ from a custom base class

Fragments add behavior to repositories that explicitly extend those interfaces. A custom base repository class is a different mechanism, typically used when changing base behavior across a group of repositories via factory configuration.

Naming a class `MyRepositoryImpl` does not make it the base class for every repository. If you truly need to replace the base class, use module configuration and constructors compatible with the store's infrastructure.

## 10. Verify by calling through the real repository

### 10.1. Existence of the implementation bean is not enough

A test that merely fetches `CustomerSearchImpl` from the container proves the bean exists. It does not prove `CustomerRepository.searchByCriteria` dispatches to that bean.

Call through the repository the application will actually use. With the JPA example, prepare a fixture:

```text
Customer A: tenant 42, name Lan
Customer B: tenant 7, name Lan
Customer C: tenant 42, name Mai
```

After saving and syncing the fixture per test design, the call:

```java
List<CustomerCard> result = repository.searchByCriteria(
        new CustomerSearchCriteria(42L, "  Lan  "));
```

must return only A's card according to the custom logic in the example. You can compare A's ID and the name `Lan`, while verifying neither B nor C is present.

This is an integration test of the call path through the repository, not a direct call to a detached implementation.

### 10.2. Observe at the expected implementation

During investigation, use breakpoints, targeted logging, or an appropriate invocation-observation tool to confirm which implementation and signature were actually called.

Do not draw conclusions from proxy class names. Nor should you mock the entire repository to return expected results and treat that as proving fragment discovery.

### 10.3. Check both bootstrap failures and first-use failures

If using lazy bootstrap, invoke the method in a test to trigger actual initialization. With multiple fragments sharing a signature, write cases that distinguish the two behaviors; checking only for a non-null result can miss the wrong implementation taking precedence.

When overriding CRUD, also test new entities, updates, versioning, and store-related metadata. One custom method test passing does not prove every base method still preserves its contract.

## 11. Ordered diagnostic workflow

| Step | What to verify |
| --- | --- |
| 1. Target repository | Exact bean and interface the application calls |
| 2. Fragment contract | Repository actually extends the fragment containing the method |
| 3. Signature | Implementation uses the exact interface, parameters, and return type |
| 4. Name | Class name derives from the fragment plus active postfix |
| 5. Discovery | Package and runtime artifact lie within the proper registration mechanism |
| 6. Wiring | Dependencies injected, bean names and candidates unambiguous |
| 7. Composition | No legacy implementation or other fragment claims the method unexpectedly |
| 8. Dispatch | Invoke through the real repository and observe the expected implementation |
| 9. Store behavior | Query, transaction, and mapping inside the implementation fit the module |

Common symptoms can be read as follows:

```text
Custom method is parsed as a derived query
    -> Check fragment composition first.

Implementation bean exists, yet breakpoint is never hit
    -> Check composition, signature, and another higher-precedence method.

Context starts, yet first invocation fails
    -> Check lazy bootstrap and query or fragment creation cause.

After changing package or postfix, custom method stops working
    -> Check discovery and active naming convention.

After adding a fragment, CRUD or an existing method changes behavior
    -> Check duplicate signatures and precedence order.
```

A properly loaded fragment must have a clear contract, a properly identified implementation, and a call path verifiable through the repository proxy. When those three links are separated, fixing an `Impl` name, scan scope, or duplicate method targets the actual cause rather than changing entities, queries, or wiring at random.

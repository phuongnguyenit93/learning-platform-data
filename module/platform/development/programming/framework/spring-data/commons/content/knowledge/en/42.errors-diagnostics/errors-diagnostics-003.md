# Base repository missing @NoRepositoryBean

## Goals and scope

When multiple repositories share common methods, applications often create a base interface with generic type parameters. That interface describes the reusable contract, while child repositories bind to concrete domain types.

If the base repository is detected as an independent repository, the framework may attempt to create a bean for an interface that does not yet have a concrete domain type. This is a common cause of initialization failures involving generics or types unmanaged by the store.

Spring Data Commons provides `@NoRepositoryBean` to express that a repository interface is not a target for creating an independent repository bean.

After this lesson, you will be able to:

- Identify base interfaces that need the annotation.
- Understand why omitting the annotation can prevent an application from starting.
- Distinguish this error from incorrect generics, wrong entity mapping, or query methods missing implementations.
- Fix the right interface and keep child repositories working.
- Design regression tests that confirm actual repository scanning and creation.

JPA examples illustrate store-specific symptoms. Commons provides the annotation and repository abstraction; exact error messages still depend on the module, configuration, and version.

## 1. Distinguish a base interface from a concrete repository

Consider two roles:

```text
BaseRepository<T, ID>
    |
    +-- CustomerRepository
    |       T = Customer
    |       ID = Long
    |
    +-- ProductRepository
            T = Product
            ID = Long
```

`BaseRepository` is only a shared contract. It does not specify whether `T` is `Customer` or `Product`.

`CustomerRepository` is a concrete repository, from which the framework can determine the domain type and ID type to create the appropriate implementation.

| Interface | Role | Should a standalone repository bean be created? |
|---|---|---|
| BaseRepository<T, ID> | Generic base contract | No |
| CustomerRepository | Access Customer | Yes |
| ProductRepository | Access Product | Yes |

Names like `BaseRepository`, `CommonRepository`, or `GenericRepository` do not automatically make an interface a base layer excluded from bean creation.

Being generic is also not a clear enough declaration that the interface is not meant to be used standalone.

## 2. Minimal error example

Unannotated base repository:

```java
package example.customer.persistence;

import org.springframework.data.repository.CrudRepository;

public interface BaseRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

Concrete repository:

```java
package example.customer.persistence;

import java.util.Optional;

public interface CustomerRepository
        extends BaseRepository<Customer, Long> {

    Optional<Customer> findByEmail(String email);
}
```

Suppose both interfaces fall within the repository scan scope and the application uses JPA.

The framework may detect `BaseRepository` as a separate candidate. During repository creation for this candidate, the domain type is not yet bound to a concrete entity.

An illustrative symptom might be:

```text
BeanCreationException: error creating repository bean 'baseRepository'
Caused by: IllegalArgumentException:
Not a managed type: class java.lang.Object
```

This is an illustrative message format, not a stack trace run in this lesson. In another configuration, you might encounter an error saying the domain type cannot be resolved or another related initialization failure.

What deserves attention is the repository bean name and domain type the framework is processing. If the failing bean is `BaseRepository` and the domain type is `Object` or an unresolved generic, inspect the base interface first.

Do not rush to add `Object` to the entity list or try to map `Object` to a table just to make the message disappear.

## 3. The proper fix

Mark the base repository with the Commons annotation:

```java
package example.customer.persistence;

import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

Keep the concrete repository with full generics:

```java
package example.customer.persistence;

import java.util.Optional;

public interface CustomerRepository
        extends BaseRepository<Customer, Long> {

    Optional<Customer> findByEmail(String email);
}
```

Meaning:

```text
BaseRepository:
    remains a superinterface of CustomerRepository
    is not a target for creating a separate repository bean

CustomerRepository:
    scanned according to configuration
    domain type is Customer
    ID type is Long
    a store-appropriate repository implementation is created
```

The annotation does not remove the CRUD contract inherited by child repositories. Nor does it exclude child repositories from bean creation.

Do not place `@NoRepositoryBean` on `CustomerRepository` if the application needs to inject that repository itself. Doing so may prevent the required bean from being created.

## 4. What does this annotation control?

`@NoRepositoryBean` is used in repository discovery and creation to identify interfaces that do not need a separate repository bean created.

It is not:

- An entity declaration annotation.
- A mechanism to select a transaction manager.
- A mechanism to auto-generate implementations for arbitrary custom methods.
- An authorization mechanism.
- A way to make a repository read-only.
- A way to exclude a domain type from store mapping.
- A general annotation to disable arbitrary Spring beans.

Distinguish it from several other annotations:

| Annotation or mechanism | Distinct responsibility |
|---|---|
| NoRepositoryBean | Marks a repository interface as not being a target for separate repository bean creation |
| Repository | Spring stereotype; does not replace NoRepositoryBean on a base repository layer |
| Entity in JPA | Marks a domain type participating in JPA mapping |
| Document in document stores | Provides mapping for the corresponding module |
| Transactional | Describes transaction boundaries and attributes for the configured infrastructure |
| NoRepositoryBean on a real repository | Can cause a bean needed by the application to go missing |

Adding `@Repository` to `BaseRepository` does not solve the issue of it being treated as a standalone repository.

Repository interfaces are also typically registered by Spring Data via repository scanning, not because every concrete interface needs a stereotype added.

## 5. Why can the error differ across projects?

For the error to occur, the base interface must actually lie on the repository discovery or creation path.

Contributing factors include:

- Package scan scope.
- Present Spring Data modules.
- How a module determines which store a candidate belongs to.
- Generic hierarchy.
- Domain mapping.
- Repository initialization timing.
- Custom filters or registration configurations.

In a multi-store project, a module might not accept the base interface as its candidate, or might log a message that the store could not be identified. In that case, the error may surface differently or the interface may be skipped inadvertently.

Not seeing an error in one configuration does not prove the base interface was declared properly. When scan scope or the classpath changes, a previously skipped candidate may start getting processed.

Conversely, not every `Not a managed type` message is caused by a missing `NoRepositoryBean`. If the failing bean is `CustomerRepository` with domain `Customer`, investigate `Customer` mapping and store configuration.

## 6. Read the error chain by repository and domain type

An error at the service layer may only be a consequence:

```text
Service could not be created
    |
Cannot inject CustomerRepository
    |
A repository factory initialization failed
    |
Invalid domain type or mapping
```

Outer exceptions like `UnsatisfiedDependencyException` or `BeanCreationException` do not describe the full cause.

Diagnostic workflow:

1. Identify the first repository bean that failed.
2. Read the cause related to metadata, domain type, or query creation.
3. Check whether the candidate is a base interface or a concrete repository.
4. Check how generics are bound on that interface.
5. Check annotations on scanned base interfaces.
6. If the domain is already concrete, check mapping and store module.
7. Confirm which packages the scan configuration covers.

Guidance table:

| Symptom | Hypothesis to check |
|---|---|
| Failing bean is baseRepository, domain Object | Generic base interface is being created standalone |
| Failing bean is customerRepository, domain Customer | Mapping or store configuration for Customer |
| Missing CustomerRepository bean after fixing | Was the concrete repository annotated with NoRepositoryBean or excluded from scan? |
| Query creation error for a new method on base | Method lacks an implementation or is not a valid derived query |
| Multiple beans match BaseRepository type | Child repositories are all assignable to the base type |
| Module cannot identify store | Repository/mapping and multi-store boundaries are unclear |

Recording the repository, domain, and failing phase is usually more useful than copying only the last exception line while stripping away context.

## 7. Multiple inheritance levels need clear role expression

An application may have multiple intermediate interfaces:

```java
import java.util.NoSuchElementException;

import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

```java
import java.util.NoSuchElementException;

import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface RequiredRepository<T, ID>
        extends BaseRepository<T, ID> {

    default T requireById(ID id) {
        return findById(id)
                .orElseThrow(() ->
                        new NoSuchElementException(
                                "Entity not found"));
    }
}
```

```java
public interface CustomerRepository
        extends RequiredRepository<Customer, Long> {
}
```

In this example, both base layers are not used standalone, so both are clearly marked.

Do not assume an annotation on one superinterface automatically removes the need to inspect every other scanned base interface. In particular, the fact that `CrudRepository` or `JpaRepository` is already a framework abstraction does not make every custom interface extending it an intended excluded base layer.

The `default` method in `RequiredRepository` already has an implementation body and invokes the inherited `findById` contract.

However, the annotation does not automatically add a transaction to the default method, does not decide which HTTP status that exception maps to, and does not alter application-wide not-found policies.

If business logic requires a specific exception, define that contract deliberately.

## 8. Child repository generics must still be right

Declaration to avoid:

```java
@SuppressWarnings("rawtypes")
public interface CustomerRepository
        extends BaseRepository {
}
```

`BaseRepository` has `NoRepositoryBean`, yet the child repository still uses a raw type. The annotation cannot infer `Customer` and `Long` from the interface name.

Proper way:

```java
public interface CustomerRepository
        extends BaseRepository<Customer, Long> {
}
```

Points to verify:

- Is the final domain type bound to a concrete class?
- Does the ID type fit the storage model?
- Is there an intermediate generic layer losing type information?
- Was an identically named class accidentally imported from another package?

An ID type mismatch does not always produce the same message or appear at startup. It may surface during binding, conversion, or method execution.

Do not use `NoRepositoryBean` to mask an incorrect generic declaration on a concrete repository.

## 9. Distinguish from entities not managed by the store

The JPA example requires the domain to be properly registered in the persistence unit.

Minimal entity for the examples:

```java
package example.customer.persistence;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_record")
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String email;

    protected Customer() {
    }

    public Customer(String email) {
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
```

The application also requires appropriate schema, datasource, mapping scan, and transaction infrastructure. `NoRepositoryBean` does not provide those configurations.

If the error says `Customer` is not a managed type, check:

- Does `Customer` have the proper module annotation?
- Does the entity belong to the persistence unit used by the repository?
- Are there multiple `EntityManagerFactory` beans and is the repository wired to the wrong one?
- Was an API model confused with a persistence entity?
- Is entity scan configuration missing?

In a multi-store project, sharing a class name or the `Repository` abstraction does not mean every module can manage that domain.

Do not put `NoRepositoryBean` on `CustomerRepository` to "fix" a mapping error. That only makes the repository disappear while leaving the mapping cause unaddressed.

## 10. It does not auto-generate implementations for custom methods

Consider the following base repository:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseRepository<T, ID>
        extends CrudRepository<T, ID> {

    void softDelete(ID id);
}
```

`NoRepositoryBean` prevents `BaseRepository` from being created standalone. However, `CustomerRepository` extending it still inherits the `softDelete` method.

The framework needs to know how that method is executed:

- Does the base implementation support it?
- Is there a corresponding repository fragment?
- Is it a `default` method?
- Is there a valid module-specific declared query?
- Can it be parsed as a derived query?

Without a suitable execution path, the concrete repository can still fail initialization, such as when the framework attempts to build a query from a method that makes no sense in the domain model.

That is a separate issue from the base repository being scanned standalone.

Possible design directions include:

| Need | Mechanism to consider |
|---|---|
| Combine existing repository methods with brief logic | `default` method when appropriate |
| Custom behavior for a group of repositories | Repository fragment |
| Change the base implementation per module | Custom repository base class and corresponding factory configuration |
| Query supported by the store | Derived query or valid declared query |

Do not merely add `NoRepositoryBean` and assume a new method will automatically gain behavior.

Nor should you name a method after a business action and ignore how it routes to a fragment or parser. When a query creation error occurs, check which method the framework is actually treating as a query method.

## 11. Selective-method base repository

Sometimes you want to expose only a subset of read APIs:

```java
import java.util.Optional;

import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

@NoRepositoryBean
public interface ReadOnlyRepository<T, ID>
        extends Repository<T, ID> {

    Optional<T> findById(ID id);

    Iterable<T> findAll();
}
```

Concrete repository:

```java
public interface CustomerReadRepository
        extends ReadOnlyRepository<Customer, Long> {
}
```

The signatures above correspond to familiar read operations. The store module must support executing them under the repository contract.

The name `ReadOnlyRepository` describes how the application selects its public API. It does not automatically make the database read-only, configure `readOnly` transactions, or replace authorization.

`NoRepositoryBean` in the example only controls that `ReadOnlyRepository` is not created standalone.

If the application has both `CustomerReadRepository` and `CustomerRepository`, those are two concrete repositories that need clear configuration. Do not combine every illustrative option in this lesson into one application if they are unnecessary.

## 12. Injecting the base type can lead to multiple beans

After fixing properly, the application may have:

```text
CustomerRepository extends BaseRepository<Customer, Long>
ProductRepository extends BaseRepository<Product, Long>
```

The child repository beans are all assignable to the `BaseRepository` superinterface at the type-system level.

Therefore, an overly broad injection can cause ambiguity:

```java
public GenericService(BaseRepository<?, ?> repository) {
    // Multiple concrete repository candidates may exist.
}
```

Do not infer that `NoRepositoryBean` means `getBeansOfType(BaseRepository.class)` is always empty. Beans of child repositories can still be instances assignable to that type.

In a service using `Customer`, it is usually better to depend on the concrete contract:

```java
public CustomerService(CustomerRepository customers) {
    this.customers = customers;
}
```

If a design genuinely needs to collect or choose among multiple repositories, provide an explicit selection mechanism. Do not mark concrete repositories with `NoRepositoryBean` just to reduce injection candidates.

## 13. Store-neutral base repository vs. store-specific base repository

A base interface can use Commons abstractions:

```java
@NoRepositoryBean
public interface BaseRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

Or use a module-specific abstraction:

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface JpaBaseRepository<T, ID>
        extends JpaRepository<T, ID> {
}
```

`JpaBaseRepository` clearly expresses a dependency on JPA. Do not use it as a base for MongoDB or R2DBC repositories just because those stores also have CRUD operations.

For multi-module projects:

- Keep repository scan scopes clear.
- Connect each repository group to the right store infrastructure.
- Mark base interfaces that must not be created standalone.
- Ensure concrete repositories have sufficiently clear domain and store signals.
- Do not use annotations to mask a situation where one repository is mishandled by multiple configuration groups.

`NoRepositoryBean` addresses the role of a base interface. It is not a multi-store coordination or cross-system data synchronization mechanism.

## 14. Why narrowing the scan alone may not be enough?

If `BaseRepository` is moved outside the scan scope, the standalone bean creation error may disappear. That can be part of a sensible package organization, yet you should still express the base interface's role via the annotation.

Otherwise, a later scan expansion can bring the error back.

Be careful with overly broad filters. A filter assignable to `BaseRepository` can exclude both `CustomerRepository` and `ProductRepository` because both extend `BaseRepository`.

What needs to be achieved is:

```text
Exclude only the base interface from standalone bean creation targets.
Keep the concrete repositories that need to be used.
```

Do not use a sweeping scan change to make an error vanish without checking which repositories were lost.

If the project uses a custom factory or repository registration mechanism, inspect that exact registration path. Do not assume all manual registrations handle annotations identically to standard scan configuration.

## 15. Regression testing with a real context and repository

A test that only mocks `CustomerRepository` does not run repository scanning and therefore cannot reliably catch a missing `NoRepositoryBean` error.

Regression tests should verify:

1. A context with real repository configuration initializes successfully.
2. The concrete repository is created.
3. The domain and query methods work against a test store.
4. The base interface does not become a separate repository bean.

Example using Spring Boot, JPA, JUnit Jupiter, and AssertJ:

```java
import jakarta.persistence.EntityManager;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@ActiveProfiles("repository-test")
@Transactional
class CustomerRepositoryBootstrapTest {

    @Autowired
    ApplicationContext context;

    @Autowired
    CustomerRepository customers;

    @Autowired
    EntityManager entityManager;

    @Test
    void concreteRepositoryIsCreatedAndCanQuery() {
        Customer saved = customers.save(
                new Customer("repository-test@example.invalid"));

        entityManager.flush();
        entityManager.clear();

        assertThat(saved.getId()).isNotNull();

        assertThat(customers.findByEmail(
                "repository-test@example.invalid"))
                .hasValueSatisfying(customer ->
                        assertThat(customer.getId())
                                .isEqualTo(saved.getId()));

        assertThat(context.getBean(CustomerRepository.class))
                .isSameAs(customers);
    }

    @Test
    void genericBaseHasNoStandaloneBean() {
        assertThat(context.containsBean("baseRepository"))
                .isFalse();
    }
}
```

Example assumptions:

- The `repository-test` profile uses an isolated test database.
- `Customer` and the repository are scanned properly.
- The fixture email does not yet exist under the test's data isolation mechanism.
- The default bean name of `BaseRepository`, if created, is `baseRepository`.
- No unrelated application bean shares the same name.

If the project uses a custom bean name generator, assertions on names must reflect that configuration. Do not copy an assumed bean name blindly across every project.

The query test confirms the child repository still works after excluding the base interface from bean creation targets. The negative assertion on the base bean complements context checks rather than replacing them.

Do not assert that no beans assignable to `BaseRepository` exist: valid child repositories can belong to that set.

### Testing error scenarios in an isolated fixture

If you need to demonstrate before-and-after regression behavior, create two isolated test configurations:

- One configuration that detects an unmarked base interface.
- One configuration with the marked base interface and a valid domain.

Do not place the failing fixture inside the shared scan scope of other tests, because it can cause every context to fail.

Error assertions should focus on the candidate and relevant cause. Do not rely on an entire stack trace or a single provider message when the goal is to verify the role of the base interface.

## 16. Common incorrect fixes

| Approach | Why it fails to solve the real problem |
|---|---|
| Putting Entity on Object or a generic type | Does not turn a base contract into a valid concrete domain |
| Putting NoRepositoryBean on a repository that needs injection | Can cause the real bean to go missing |
| Adding Repository on the base interface | Does not declare that the base must not be created standalone |
| Using raw types on the child repository | Loses domain and ID information |
| Excluding all subtypes of BaseRepository from scan | Can exclude concrete repositories too |
| Switching to lazy so the application starts | May only defer the error until first use |
| Removing the failing query method without understanding routing | May drop functionality without fixing repository structure |
| Testing only with mocks | Does not run the real factory and scan |
| Expecting NoRepositoryBean to implement softDelete | The annotation does not provide custom implementations |
| Changing entity scan config even though the failing bean is the generic base | Likely targets the wrong cause |

The fix should match the evidence: if a base interface is being created standalone, annotate that exact interface; if a concrete domain is unmanaged, fix mapping; if a custom method lacks an implementation, fix the method execution path.

## 17. Real-world incident troubleshooting workflow

You can follow this order:

1. Identify when the error occurs: context refresh, repository initialization, or first use.
2. Find the first repository candidate that failed.
3. Read the domain type and method involved in the cause chain.
4. Sketch the repository hierarchy briefly.
5. Identify which interfaces exist only to reuse contracts.
6. Check `NoRepositoryBean` on those interfaces.
7. Confirm concrete repositories retain full generics.
8. Inspect mapping and custom methods separately if errors remain.
9. Initialize a test context with real store configuration.
10. Confirm the required repository still has a bean and can execute queries.

If a bootstrap or scan change makes the error disappear, still verify that the repository is actually created and usable. "No longer seeing the error" is not enough if the feature was accidentally dropped from configuration.

## 18. Practice exercise

In a test project with a configured store:

1. Create `BaseRepository<T, ID>` extending `CrudRepository`.
2. Create two concrete repositories bound to two domain types.
3. Identify which interface needs `NoRepositoryBean`.
4. Observe the candidate and cause when the base interface is unmarked in a failure-reproduction config.
5. Add the annotation in the right place and verify both child repositories still work.
6. Create an intermediate generic layer and explicitly express its base role.
7. Try a raw type declaration in an isolated fixture and distinguish the generic error.
8. Add a custom method without an implementation and distinguish the query creation error.
9. Write a context test together with a save and read operation on the concrete repository.
10. Explain why child repository beans are still assignable to the base interface type.

Failure-reproduction steps must be isolated from the configuration used for normal operation. The goal is to understand the repository creation path, not merely memorize an annotation.

## 19. Things to master

`NoRepositoryBean` expresses that a repository interface is not a target for creating an independent repository bean. It is an essential declaration for generic base layers used to share contracts.

The annotation preserves child repository inheritance, but does not fix wrong generics, broken entity mapping, custom methods missing implementations, or unclear multi-store configuration.

When diagnosing, start from the repository candidate and domain type actually causing the error. After fixing, verify both that the base interface has no standalone bean and that concrete repositories still work against the configured store.

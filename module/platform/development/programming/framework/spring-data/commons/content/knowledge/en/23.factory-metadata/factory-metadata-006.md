# Replacing the Base Repository Class Through Store Configuration

## Objectives and Scope

In the **Factory and Metadata** chapter of **SPRING_DATA_COMMONS**, this lesson explains how to replace the base implementation class that a repository factory uses to create repositories for a specific store.

Spring Data Commons provides shared abstractions such as repository metadata, repository factories, and the mechanism for composing implementation parts into a repository proxy. A store module, such as Spring Data JPA or Spring Data MongoDB, supplies the base implementation class, how entity information is determined, and required dependencies.

After this lesson, you will be able to:

- Distinguish between the repository interface, base class, and repository proxy.
- Declare a shared contract using `@NoRepositoryBean`.
- Configure `repositoryBaseClass` within a store's repository scope.
- Write constructors compatible with that store's factory.
- Recognize when to use a base class, fragment, or custom factory.
- Verify whether changes actually take effect on created repositories.

The main example uses JPA to clarify the mechanics. The MongoDB section shows how the same Commons idea requires a different implementation when changing stores.

## 1. Three Easily Confused Components

Suppose an application has a repository:

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
```

The object injected into a service is typically a **repository proxy** created by Spring Data, not merely an instance of the interface or a class you declared manually.

| Component | Role | JPA Example |
| --- | --- | --- |
| Repository interface | Declares the contract used by the application | `CustomerRepository` |
| Base repository class | Provides the backing implementation for operations delegated to it | `SimpleJpaRepository` |
| Repository factory | Reads metadata, creates target, and builds proxy | `JpaRepositoryFactory` |
| Factory bean | Integrates repository creation into the Spring container | `JpaRepositoryFactoryBean` |
| Repository proxy | Runtime entry point combining target, query execution, and extensions | Bean injected as `CustomerRepository` |

A repository can consist of multiple parts: base class, custom fragments, query methods, and interceptors such as transactions or exception translation.

Therefore, replacing the base class does not mean every repository call goes through a corresponding method in the new class. For example, a derived query can be handled by query infrastructure rather than a CRUD method on the base class.

## 2. When Do You Need to Replace the Base Class?

Use a custom base class when you need shared implementation behavior across multiple repositories within the same configuration scope.

Suitable examples:

- Adding a `getRequired(id)` operation with a consistent error convention.
- Standardizing a repeated data operation across multiple repositories.
- Changing a specific CRUD operation once you clearly understand the store's contract.
- Sharing an implementation piece that needs store APIs and entity metadata.

Not every shared utility requires replacing the base class.

| Need | Mechanism to Consider First |
| --- | --- |
| Combine existing methods on an interface | Default method on the interface |
| A business group specific to only a few repositories | Repository fragment |
| A data algorithm applied broadly across repositories of the same store | Custom base class |
| Change how the factory picks targets or builds repositories | Custom factory or factory bean |
| Set creator, created timestamp, modifier | Store auditing infrastructure |
| Declare query conditions by name or annotation | Query method |

For example, adding auditing solely by overriding `save` usually misses other write paths. Auditing should be designed around the lifecycle or callback mechanisms provided by the store.

## 3. Shared Repository Contract

Suppose an application wants all JPA repositories in a group to provide:

```java
T getRequired(ID id);
```

Expected behavior:

- Entity with that ID exists: return the entity.
- Entity does not exist: throw an exception per convention.
- Invalid ID: preserve the validation of the underlying `findById` call.

Declare an intermediate interface:

```java
package example.customer.persistence;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface RequiredJpaRepository<T, ID>
        extends JpaRepository<T, ID> {

    T getRequired(ID id);
}
```

### Why Is `@NoRepositoryBean` Needed?

`RequiredJpaRepository` is an intermediate contract not yet bound to a concrete entity and ID type. `@NoRepositoryBean` tells the repository infrastructure not to create a standalone repository bean for this interface.

That annotation does not:

- Select an implementation class.
- Register `repositoryBaseClass`.
- Automatically supply the body of `getRequired`.
- Prevent concrete sub-interfaces from becoming repository beans.

Concrete repositories still need to be scanned and created under the proper configuration.

### Why Not Just Add the Method to the Interface?

Without a recognized implementation, the infrastructure may attempt to treat the method as a query method and fail during query parsing or validation, depending on the store and bootstrap mode.

Therefore, declaring the contract and configuring the implementation are two separate steps; both must be completed.

## 4. Writing the Base Class for JPA

The custom class extends JPA's base class:

```java
package example.customer.persistence;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityNotFoundException;

import org.springframework.data.jpa.repository.support.JpaEntityInformation;
import org.springframework.data.jpa.repository.support.SimpleJpaRepository;
import org.springframework.transaction.annotation.Transactional;

public class RequiredJpaRepositoryImpl<T, ID>
        extends SimpleJpaRepository<T, ID>
        implements RequiredJpaRepository<T, ID> {

    public RequiredJpaRepositoryImpl(
            JpaEntityInformation<T, ?> entityInformation,
            EntityManager entityManager) {

        super(entityInformation, entityManager);
    }

    @Override
    @Transactional(readOnly = true)
    public T getRequired(ID id) {
        return findById(id).orElseThrow(() ->
                new EntityNotFoundException(
                        "Entity not found with id=" + id));
    }
}
```

The example uses the `jakarta.persistence` namespace, fitting Spring Data JPA lines using Jakarta Persistence. Projects on older lines using `javax.persistence` must use dependencies and imports consistent with that line.

### Meaning of the Constructor

The JPA factory needs to instantiate the target repository based on the domain type the repository manages. The two arguments here are:

- `JpaEntityInformation<T, ?>`: entity metadata resolved by the JPA factory.
- `EntityManager`: the JPA object used by the factory for that repository group.

The constructor forwards both arguments to `SimpleJpaRepository`, preserving built-in CRUD operations and how they use entity information.

Do not replace this constructor with one taking only a business service and expect the factory to auto-discover beans to pass in. Target repository instantiation follows the arguments provided by the store factory; it is not free-form constructor injection like a normal component.

Keeping a clear, store-compatible constructor avoids initialization failures from missing a matching constructor.

### Why Use `findById`?

`findById` accurately reflects the contract of checking whether the entity exists and returning it if present. Do not substitute `getReferenceById` when you want missing-entity errors detected immediately in this operation: a JPA reference may defer data access and when non-existence is detected.

`getRequired` also does not create a pessimistic lock or guarantee the entity still exists after the method returns. Locking and consistency requirements must be designed separately.

### Transaction of the New Method

The `getRequired` method carries `@Transactional(readOnly = true)` because it is a new read method on the implementation class. JPA repository infrastructure can recognize transaction metadata on the implementation.

If an outer service has already opened a transaction, default propagation typically makes the method join that transaction. `readOnly = true` is not a security mechanism forbidding all writes and does not automatically make returned entities immutable.

Inside the class, calling `findById` is not a new pass through the repository proxy. Therefore, do not rely on self-invocation to trigger another interceptor separately; place transaction boundaries on the public operation that needs protection.

## 5. Selecting the Base Class via Store Configuration

Configure JPA repositories belonging to the application's package:

```java
package example.customer.config;

import example.customer.persistence.CustomerRepository;
import example.customer.persistence.RequiredJpaRepositoryImpl;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(
        basePackageClasses = CustomerRepository.class,
        repositoryBaseClass = RequiredJpaRepositoryImpl.class
)
public class CustomerRepositoryConfiguration {
}
```

`basePackageClasses` uses the package of the specified class or interface as the scan root. In the example, that is the package containing `CustomerRepository` and its subpackages.

`repositoryBaseClass` instructs the factory to use the specified class as the base implementation class for repositories under this configuration.

Concrete repository declaration:

```java
package example.customer.persistence;

public interface CustomerRepository
        extends RequiredJpaRepository<Customer, Long> {
}
```

Assuming `Customer` is a validly mapped entity and the persistence unit is configured, a service can call:

```java
package example.customer.application;

import example.customer.persistence.Customer;
import example.customer.persistence.CustomerRepository;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {

    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    @Transactional(readOnly = true)
    public Customer loadRequired(Long id) {
        return customers.getRequired(id);
    }
}
```

There is no need to add `@Repository` to `RequiredJpaRepositoryImpl` to turn it into a normal bean. The repository factory creates the target for each concrete repository per configuration.

The `Impl` suffix in the example does not by itself make this class the base class. `repositoryBaseClass = RequiredJpaRepositoryImpl.class` is what determines that role.

### Contract and Configuration Must Go Together

Two questions must be answered independently:

1. Which methods does calling code see through the repository interface?
2. Which class does the factory use to supply the backing implementation?

If you only configure the base class while the concrete interface still only extends `JpaRepository`, calling code using that interface will not see `getRequired`.

Conversely, if the interface extends `RequiredJpaRepository` while configuration still uses the default base class, the new method may not be found as an implemented operation.

## 6. Flow From Metadata to Target Repository

The initialization process can be pictured in the following diagram. This is a conceptual diagram, not a guarantee of internal method call order across all versions.

```mermaid
flowchart TD
    A["CustomerRepository extends RequiredJpaRepository"] --> B["Read metadata: domain Customer, ID Long"]
    C["EnableJpaRepositories"] --> D["repositoryBaseClass: RequiredJpaRepositoryImpl"]
    B --> E["JPA factory"]
    D --> E
    E --> F["Create JpaEntityInformation for Customer"]
    F --> G["Invoke constructor with metadata and EntityManager"]
    G --> H["Target RequiredJpaRepositoryImpl"]
    H --> I["Repository proxy"]
    J["Query methods and fragments if present"] --> I
    I --> K["CustomerService calls getRequired"]
```

At the Commons layer, `RepositoryMetadata` describes the repository such as domain type and ID type; `RepositoryInformation` adds info about the factory-analyzed repository, including base class and related methods.

At the store layer, general metadata alone is not enough to execute data operations. For example, JPA also needs entity information and `EntityManager`; MongoDB needs MongoDB entity information and corresponding operations.

`RepositoryFactorySupport` provides the capability to set the repository base class, while the store factory is responsible for using that choice to instantiate an appropriate target. Store annotation configuration is the standard way to pass that choice from the application down to the factory.

You do not need to reflectively scan all repositories manually or build a custom registry just to pass the domain type to the base class. The factory already holds that metadata while building the repository.

## 7. Application Scope and Multiple Repository Groups

`repositoryBaseClass` is tied to a repository configuration, not automatically a global setting for every store in the application.

Example:

| Group | Scan Scope | Base Class |
| --- | --- | --- |
| Customer JPA | `example.customer.persistence` | `RequiredJpaRepositoryImpl` |
| Billing JPA | `example.billing.persistence` | Default class or dedicated class |
| Catalog MongoDB | `example.catalog.persistence` | MongoDB base class |

When splitting into multiple groups:

- Separate scan scopes cleanly to avoid registering the same repository multiple times.
- With multiple JPA persistence units, pair each configuration with the right `entityManagerFactoryRef` and `transactionManagerRef`.
- Verify whether a concrete repository's package belongs to the intended configuration.
- When using Spring Boot, distinguish clearly between repository groups managed by explicit configuration and groups relying on auto-configuration.
- When multiple store modules exist, use store-specific repository contracts and clear scan configurations to prevent misclassification.

A shared base class must also remain generic. Do not hard-code entity name `Customer`, table `customers`, or assume all IDs are `Long` inside `RequiredJpaRepositoryImpl<T, ID>`.

## 8. Comparing With MongoDB

The same idea can be implemented for imperative MongoDB, though you do not reuse `SimpleJpaRepository`.

### Contract and Implementation

```java
package example.catalog.persistence;

import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface RequiredMongoRepository<T, ID>
        extends MongoRepository<T, ID> {

    T getRequired(ID id);
}
```

```java
package example.catalog.persistence;

import java.util.NoSuchElementException;

import org.springframework.data.mongodb.core.MongoOperations;
import org.springframework.data.mongodb.repository.query.MongoEntityInformation;
import org.springframework.data.mongodb.repository.support.SimpleMongoRepository;

public class RequiredMongoRepositoryImpl<T, ID>
        extends SimpleMongoRepository<T, ID>
        implements RequiredMongoRepository<T, ID> {

    public RequiredMongoRepositoryImpl(
            MongoEntityInformation<T, ID> entityInformation,
            MongoOperations mongoOperations) {

        super(entityInformation, mongoOperations);
    }

    @Override
    public T getRequired(ID id) {
        return findById(id).orElseThrow(() ->
                new NoSuchElementException(
                        "Document not found with id=" + id));
    }
}
```

Registering with MongoDB configuration:

```java
package example.catalog.config;

import example.catalog.persistence.ProductRepository;
import example.catalog.persistence.RequiredMongoRepositoryImpl;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@Configuration
@EnableMongoRepositories(
        basePackageClasses = ProductRepository.class,
        repositoryBaseClass = RequiredMongoRepositoryImpl.class
)
public class CatalogRepositoryConfiguration {
}
```

A concrete repository could be:

```java
package example.catalog.persistence;

public interface ProductRepository
        extends RequiredMongoRepository<Product, String> {
}
```

The example assumes `Product` is mapped and `MongoOperations` exists in the application context.

### What Is Shared and What Must Change

| Aspect | JPA | Imperative MongoDB |
| --- | --- | --- |
| Commons concept | Factory selects base class when creating repository | Similar |
| Configuration annotation | `@EnableJpaRepositories` | `@EnableMongoRepositories` |
| Base class in example | `SimpleJpaRepository` | `SimpleMongoRepository` |
| Entity metadata used in constructor | `JpaEntityInformation` | `MongoEntityInformation` |
| Store access object | `EntityManager` | `MongoOperations` |
| Transactions | Depends on JPA infrastructure and transaction manager | Depends on MongoDB config, deployment, and transaction support |

Do not copy transaction annotations from the JPA example onto MongoDB and assume the same guarantees hold. Changing the base class does not automatically configure a transaction manager or transactional capability for the store.

Similarly, an imperative base class returning `T` is not a reactive base class. Reactive repositories need corresponding implementations, constructors, return types, and error handling—such as asynchronous results rather than blocking threads to get `T`.

For other stores, check the API of the exact module and version: annotation names, base class customization support, default classes, constructors, and target creation mechanisms may differ.

## 9. Replacing the Base Class Is Not Replacing the Entire Factory

Two attributes have similar names but different scopes:

| Configuration | What Changes? | When to Use? |
| --- | --- | --- |
| `repositoryBaseClass` | Selects the base implementation class for the target repository | Need to add or customize shared behavior in the base class |
| `repositoryFactoryBeanClass` | Selects the factory bean integrating with Spring to provide the repository factory | Need deep customization of the repository creation process |

For a method like `getRequired`, customizing the factory bean is usually broader than necessary.

A dedicated factory can make sense if you must alter how targets are selected or how metadata is processed under a policy that base class configuration cannot express. In that case, you need to understand the store's extension points and accept added maintenance cost across version upgrades.

Do not pass a factory bean class to `repositoryBaseClass`. The two attributes accept classes with different roles.

## 10. If You Want to Override Built-In CRUD Operations

You can override an operation provided by the base class, such as `save`, provided you keep the exact generic signature:

```java
@Override
@Transactional
public <S extends T> S save(S entity) {
    // Shared check or handling if it truly belongs to the save operation.
    return super.save(entity);
}
```

This snippet is an optional extension placed in the JPA base class above, with import `org.springframework.transaction.annotation.Transactional`.

Points to consider:

- `<S extends T> S` preserves argument and return type subtypes.
- The returned result must be the result of the save operation; do not blindly return the input argument because JPA merge cases can return a different instance.
- Logic must work for every entity within the configuration scope.
- Do not assume overriding `save` intercepts every write path such as bulk queries, store templates, native APIs, or operations from another application.
- A custom fragment with a matching method may take precedence over the base implementation in repository composition.

If a business requirement states "never physically delete," overriding a single `delete` variant is not enough. You must audit the entire contract, all delete variants, and other data-access paths; the base class alone does not enforce a system-wide constraint.

If the need is to control a business workflow, a service is usually a clearer place to put operation boundaries, transactions, and validation rules.

## 11. Common Misconceptions

### "Replacing the Base Class Makes Every Derived Query Go Through `findAll`"

Incorrect. Derived queries have their own query execution path. For example, `findByStatus` does not necessarily call `findAll` on the base class.

Therefore, overriding `findAll` to add a tenant or soft-delete filter does not guarantee every query receives that filter.

### "Registering the Base Class as a Bean Is Enough"

A standalone bean of the implementation class does not change the repository factory's selection. You must configure the store's proper extension point.

### "Having `@NoRepositoryBean` Makes New Methods Run Automatically"

The annotation only excludes the intermediate interface from standalone repository bean creation. It does not generate an implementation or select a base class.

### "A JPA Base Class Works for Every Commons Repository"

Commons unifies many abstractions, but it does not unify all data-access mechanisms. Entity managers, templates, transactions, and mappings remain store-dependent.

### "Once the Base Class Is Replaced, Projections, Pagination, and QBE Change Automatically"

Not automatically. Those capabilities depend on the repository contract, query execution, and store support. Simply adding `getRequired` while keeping inherited implementations leaves other operations using their respective mechanisms.

When overriding an operation returning `Page`, `Slice`, or using `Sort`, preserve exact result semantics and required query cost. Choosing a custom base class does not exempt you from those requirements.

## 12. Verifying in a Real Project

The goal of verification is to prove configuration builds the repository properly and the new method is actually invoked through the repository proxy.

| Scenario | What to Observe |
| --- | --- |
| Application context startup | No constructor or query-creation errors for `getRequired` |
| Calling `getRequired` with existing ID | Returns the expected entity/document |
| Calling `getRequired` with missing ID | Throws exception per chosen contract |
| Representative CRUD operations | Continue to exhibit store-appropriate behavior |
| Two repositories in the same group | Both can use the shared contract |
| Repository outside the group | Only changes if its configuration also selects the base class |
| Repository with overlapping fragment method | Runtime behavior matches intended composition |
| Multiple persistence units or multiple stores | Repositories use the right configuration and data resources |

In a JPA integration test, save sample entities, call the repository through the injected interface, and test both present and missing IDs. Use a test slice or application context with the real repository configuration; calling `new RequiredJpaRepositoryImpl<>(...)` directly will not prove scanning and proxy creation work.

If using lazy or deferred bootstrap mode, invoke methods to force repository initialization; seeing the initial context start alone does not prove all repositories built successfully.

Do not check using:

```java
customers instanceof RequiredJpaRepositoryImpl
```

The result may not reflect the real target because the bean is a proxy. Prefer testing behavior through the contract; if deep diagnostics are needed, use target-inspection tools or appropriate metadata in the test environment.

## 13. Symptom-Based Troubleshooting

| Symptom | Cause to Check | Resolution Direction |
| --- | --- | --- |
| Query creation error for `getRequired` | Custom base class not applied, or signature mismatch | Check scan configuration, interface, and implementation |
| Error finding matching constructor | Constructor does not match arguments supplied by store factory | Use the right metadata and store access object types |
| Service fails to compile when calling new method | Concrete repository does not extend shared contract | Update concrete repository interface |
| Same repository registered multiple times | Overlapping scan configurations | Separate packages or narrow scan scopes |
| New repository still uses default behavior | Outside customized configuration or another implementation selected | Check registration scope and fragments |
| Unmanaged entity error | Mapping or persistence unit does not match domain type | Fix entity/persistence unit configuration |
| Unexpected transaction behavior | Outer transaction, transaction manager, or mismatched tx metadata | Check call boundaries and transaction configuration |
| Works in JPA but fails when switching stores | Carried over JPA-specific constructors or APIs | Write dedicated implementation and config for target store |

Do not work around these errors by casting the repository proxy to the base class and calling it directly. That bypasses the repository contract and couples application code to proxy mechanics.

## 14. Practice Exercise

Build two repositories `CustomerRepository` and `OrderRepository` both using `RequiredJpaRepository`.

1. Write the intermediate interface and annotate it with `@NoRepositoryBean`.
2. Write the base class extending `SimpleJpaRepository` with the matching constructor.
3. Configure `repositoryBaseClass` for the right package.
4. Save sample data and call `getRequired` through each repository.
5. Verify the missing-ID case.
6. Place another repository in a different configuration group to confirm application scope.
7. Explain why `findByStatus` does not necessarily go through an overridden `findAll`.

Follow-up question: if only `OrderRepository` needs a set of specialized business queries, should that go into the shared base class or a fragment? Choose based on reuse scope, implementation dependencies, and contract stability.

## 15. Key Takeaways

- The intermediate interface defines the contract; `repositoryBaseClass` selects the backing implementation.
- The repository factory creates targets from metadata and store access resources.
- The base class constructor must be compatible with the store's target creation process.
- `@NoRepositoryBean` excludes the intermediate interface from bean creation; it does not register an implementation.
- Change scope follows repository configuration and scan scope.
- Base class, fragments, query methods, and proxy jointly produce repository behavior.
- A JPA implementation does not become usable for MongoDB or reactive repositories simply by being in the Spring Data ecosystem.
- Verifying through the injected repository catches contract, configuration, and initialization errors simultaneously.

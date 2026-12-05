# RepositoryFactorySupport and Store-Provided Implementation Classes

## 1. Position of the Factory in Spring Data Commons

In the **Factory and Metadata** chapter of the **SPRING_DATA_COMMONS** module, this lesson explains how Spring Data turns a repository interface into an object capable of receiving actual calls. The focus is `RepositoryFactorySupport`: the shared abstraction for creating repositories, combining metadata, backing implementation objects, fragments, and query-handling mechanics.

Spring Data Commons provides the shared vocabulary such as `Repository`, CRUD, pagination, sorting, and metadata. However, writing an entity with JPA, reading a document from MongoDB, or invoking a reactive API requires different components. Therefore, Commons orchestrates the repository creation process, while each store module supplies the appropriate implementation.

After this lesson, you should be able to distinguish:

- The repository interface used by business code.
- The factory that creates the repository proxy.
- The backing implementation class that performs built-in operations.
- Query implementations that handle query methods.
- Metadata describing the repository and entity.
- The factory bean that integrates the process into the Spring container.

Key point to keep throughout: **repository interface, repository proxy, and backing implementation class are three different components**.

## 2. The Problem: One Interface, Multiple Implementation Sources

Consider a repository using Spring Data JPA:

```java
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long> {

    List<Customer> findByEmail(String email);
}
```

The application does not write a class named `CustomerRepositoryImpl` to implement this entire interface. Yet the repository still handles both `save(customer)` and `findByEmail(email)`.

The two calls have different execution sources:

| Call | Typical Execution Source |
| --- | --- |
| `save(customer)` | Method on the JPA base class, typically `SimpleJpaRepository` |
| `findByEmail(email)` | Query resolved by Spring Data JPA's query infrastructure |
| Method belonging to a custom fragment | Configured fragment implementation object |
| Interface default method | Default method body via the proxy's appropriate invocation mechanism |

The factory creates a proxy to present these capabilities under a single interface. There is no need for a single target object manually implementing every method of `CustomerRepository`.

From here, you can avoid two false inferences:

1. Having `findByEmail` in the interface does not mean `SimpleJpaRepository` must have a Java method of the same name.
2. All repositories using Commons does not mean every store supports the same query keywords, projection types, transactions, or auditing mechanisms.

## 3. Components and Responsibility Boundaries

### 3.1. RepositoryFactorySupport

`org.springframework.data.repository.core.support.RepositoryFactorySupport` is the abstract base class for repository factories.

Its main role is to orchestrate repository creation:

- Read interface structure and produce required metadata.
- Determine the backing implementation class via extensions provided by the store.
- Combine the backing object with repository fragments.
- Set up the proxy implementing the repository interface.
- Wire into query resolution mechanics and associated interceptors.
- Provide extension points for infrastructure customization.

This is a class for framework development and store integration. In typical applications, you rarely need to instantiate or extend it directly.

`RepositoryFactorySupport` does not inherently know how to call `EntityManager`, convert MongoDB documents, or interpret all query languages across storage engines.

### 3.2. Store-Specific Factory

The concrete factory connects the general pipeline to a specific storage technology.

| Component | JPA Example | MongoDB Example |
| --- | --- | --- |
| Factory creating repositories | `JpaRepositoryFactory` | `MongoRepositoryFactory` |
| Typical default backing implementation class | `SimpleJpaRepository` | `SimpleMongoRepository` |
| Store access object | `EntityManager` | `MongoOperations` |
| Query implementation | Handles queries per JPA capabilities | Handles queries per MongoDB capabilities |

The table illustrates synchronous repository paths. Reactive repositories have factories, base classes, and return types aligned with reactive infrastructure; do not take a synchronous configuration and merely swap return types to `Mono` or `Flux`.

A concrete factory can decide:

- Which information is used to identify entities and IDs.
- Which base class to select.
- Which dependencies instantiate the backing object.
- How queries are created from method names, declared queries, or custom mechanisms.
- Which store-specific validations and customizations to apply.

### 3.3. Repository Proxy

The proxy is the final object the application typically receives via dependency injection. It implements the declared interface and dispatches calls to the corresponding execution target.

Consequently, the following check is not a reliable way to conclude whether a repository uses `SimpleJpaRepository`:

```java
boolean isSimpleRepository =
        repository instanceof SimpleJpaRepository;
```

The object the application receives may be an interface proxy. Inside the proxy structure reside the backing object and dispatch components.

### 3.4. Backing Implementation Class

The base class is where many built-in repository operations reside, such as finding by ID, saving, or deleting entities, depending on the store API.

For example, `SimpleJpaRepository` works with `EntityManager` and JPA entity information. `SimpleMongoRepository` works with MongoDB operations abstractions and corresponding entity information.

The base class is not the entirety of the repository runtime. Query methods, fragments, default methods, and advice layers also participate in handling calls.

## 4. Distinguishing RepositoryFactoryBeanSupport and RepositoryFactorySupport

The names are similar, but the two components operate at two different layers.

| Component | Question It Solves |
| --- | --- |
| `RepositoryFactoryBeanSupport` | How to integrate the repository into the Spring container's lifecycle and configuration? |
| `RepositoryFactorySupport` | How to build a repository proxy from the interface, metadata, and implementation parts? |
| Store-specific factory bean | How to receive the dependencies and configuration needed for that store? |
| Store-specific factory | How to assemble a repository that works with that store? |

With Spring Data JPA, the typical pair is `JpaRepositoryFactoryBean` and `JpaRepositoryFactory`.

Overall flow:

```mermaid
flowchart TD
    A["Scan repository interface"] --> B["Store factory bean"]
    B --> C["Store-specific factory"]
    C --> D["Common pipeline in RepositoryFactorySupport"]
    D --> E["Metadata and repository composition"]
    E --> F["Repository proxy"]
    F --> G["Bean injected into application"]
```

This is a responsibility diagram, not an exact list of every internal call or initialization order across all versions.

`repositoryBaseClass` and `repositoryFactoryBeanClass` configurations also solve two different needs:

- `repositoryBaseClass`: replaces the class implementing base behavior for a group of repositories.
- `repositoryFactoryBeanClass`: replaces the factory integration point with Spring, typically when needing to construct a factory with custom infrastructure behavior.

There is no need to replace the factory bean just to add a business function to one repository.

## 5. How Is Metadata Used?

### 5.1. RepositoryMetadata: What Does the Repository Declare?

`RepositoryMetadata` describes the repository interface structure, specifically the domain type, ID type, and repository interface.

With:

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
```

Metadata reflects:

| Property | Value |
| --- | --- |
| Repository interface | `CustomerRepository` |
| Domain type | `Customer` |
| ID type | `Long` |

Example reading metadata with Commons APIs:

```java
import org.springframework.data.repository.core.RepositoryMetadata;
import org.springframework.data.repository.core.support.AbstractRepositoryMetadata;

RepositoryMetadata metadata =
        AbstractRepositoryMetadata.getMetadata(CustomerRepository.class);

Class<?> domainType = metadata.getDomainType();
Class<?> idType = metadata.getIdType();
Class<?> repositoryType = metadata.getRepositoryInterface();
```

This is information about the repository's Java contract. From this metadata alone, you cannot conclude whether a table exists in the database or a property is indexed.

### 5.2. RepositoryInformation: How Will the Repository Be Implemented?

`RepositoryInformation` extends the metadata view with information relating to the repository's base class and methods.

It helps infrastructure distinguish methods belonging to the base implementation, custom implementations, or the query method set. Classification matters because each group needs a different execution path.

Do not classify queries manually using rules such as "if the name starts with `find`, it is a derived query." A method may be implemented by a fragment, recognized as a base method, or carry a declared query under the store's mechanism.

### 5.3. EntityInformation: How Is the Entity Identified?

`EntityInformation<T, ID>` provides a view of a concrete entity, including how to read its ID and determine newness according to the active strategy.

It differs from repository metadata:

- `RepositoryMetadata` describes the repository interface.
- `EntityInformation` describes how infrastructure works with the entity.
- Store mapping metadata describes how the entity relates to the storage model.

In JPA, the factory uses JPA-appropriate entity information; in MongoDB, the factory uses information suited to MongoDB mapping.

Do not oversimplify the rule to "if ID is non-null, the entity definitely already exists." Detecting new entities can also involve version, `Persistable`, or custom detection strategies. That is one reason Commons defines the abstraction and each store provides its concrete implementation.

## 6. Key Extension Points of the Factory

When reading the source code of a concrete factory, the following three extension points help locate responsibilities.

### 6.1. getEntityInformation(...)

The factory supplies `EntityInformation` for the domain type.

Questions to ask when reading this part:

- How is the ID read?
- Which strategy determines new entity state?
- Does this information come from a mapping context, metamodel, or which store abstraction?

This is not the place that automatically enables auditing. Auditing also requires configuration, metadata, and corresponding callbacks or listeners.

### 6.2. getRepositoryBaseClass(...)

The factory determines the backing implementation class appropriate for the repository metadata.

A store may have multiple implementation branches depending on enabled capabilities. Therefore, do not assume every factory has only one base class for all cases.

If a repository does not support a desired operation, inspect the interface contract and store capabilities before attempting to swap the base class.

### 6.3. getTargetRepository(...)

The factory instantiates the target object with required dependencies, such as entity information and store access objects.

Choosing the base class and instantiating the base object are two separate concerns:

1. Selecting which class satisfies the contract.
2. Creating a valid instance of that class.

A custom base class may have valid inheritance yet still fail to instantiate if its constructors do not match how the factory creates instances.

### 6.4. Query Lookup and Other Customization Points

The factory also wires `QueryLookupStrategy`, handles composition, and allows proxy interception through appropriate extension points.

Exact usage, overloads, and callback order depend on the Spring Data version. When implementing infrastructure customizations, verify the APIs of the exact version your project uses; the names in this lesson identify responsibilities rather than substituting for detailed API contracts.

## 7. From Interface to Proxy: Overall Flow

You can visualize repository creation through these steps:

1. Infrastructure identifies which store configuration owns the repository interface.
2. The factory receives the interface along with discovered or supplied fragments.
3. The factory builds repository metadata.
4. The factory determines the base class and implementation information.
5. The store instantiates the backing object with data-access dependencies.
6. Infrastructure builds repository composition and query mechanisms.
7. The proxy is configured to implement the interface along with necessary advice.
8. The proxy becomes the repository object used by the application.

This is a learning model for reading architecture. Some steps may interleave or be deferred depending on bootstrap configuration, how repositories are initialized, and version.

Once created, invocations follow a high-level pattern:

```mermaid
flowchart LR
    A["Business code"] --> B["Repository proxy"]
    B --> C["Default method"]
    B --> D["Custom fragment"]
    B --> E["Base class method"]
    B --> F["Query implementation"]
    D --> G["Dependencies used by fragment"]
    E --> H["Store access API"]
    F --> H
```

The diagram shows execution sources. It does not prescribe a fixed interceptor order across all versions.

Cross-cutting concerns like transactions, exception translation, or method invocation info may be added by integration infrastructure. Do not assume a repository created manually with a factory has all behaviors of a bean managed through Spring configuration.

## 8. Example: Using the JPA Factory Directly to See the Boundary

The following example illustrates creating a proxy from a simple interface:

```java
import java.util.List;
import java.util.Optional;
import org.springframework.data.repository.Repository;

public interface CustomerLookupRepository
        extends Repository<Customer, Long> {

    Optional<Customer> findById(Long id);

    List<Customer> findByEmail(String email);
}
```

In a context where a valid `EntityManager` already exists:

```java
import jakarta.persistence.EntityManager;
import org.springframework.data.jpa.repository.support.JpaRepositoryFactory;
import org.springframework.data.repository.core.support.RepositoryFactorySupport;

public class RepositoryCreationExample {

    public CustomerLookupRepository create(EntityManager entityManager) {
        RepositoryFactorySupport factory =
                new JpaRepositoryFactory(entityManager);

        return factory.getRepository(CustomerLookupRepository.class);
    }
}
```

Assume `Customer` is a JPA entity with a `Long` ID and a validly mapped `email` property.

The example shows:

- The `factory` variable has the Commons abstraction type.
- The actual factory object belongs to Spring Data JPA.
- The result has the repository interface type.
- `findById` connects to the corresponding backing capability.
- `findByEmail` is handled by JPA's query infrastructure.

This interface only exposes two read operations. That the JPA base class has additional operations does not automatically expose them in the interface's API.

This is an example for observing the mechanism. In a Spring application, the normal approach remains letting repository configuration create the bean and inject it. Creating a factory manually does not automatically replace transaction configuration, lifecycle, or every proxy post-processor that Spring infrastructure sets up for repository beans.

The code uses the `jakarta.persistence` namespace, suitable for Spring Data JPA lines using Jakarta Persistence. Projects using older API lines must adjust per actual dependencies.

## 9. Example: Purposefully Extending the JPA Base Class

Suppose multiple JPA repositories in a package all need a `getRequired(id)` method: fetch the entity or throw an exception if not found.

This is a shared behavior change for a group of repositories, so a custom base class can be used.

### 9.1. Base Interface

Each public type in the examples below is placed in its corresponding Java file. The same `com.example.customer` package is used for the example.

```java
package com.example.customer;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface RequiredRepository<T, ID>
        extends JpaRepository<T, ID> {

    T getRequired(ID id);
}
```

`@NoRepositoryBean` indicates this is a base interface, not a concrete repository for which infrastructure should create a bean directly.

### 9.2. Backing Implementation Class

```java
package com.example.customer;

import jakarta.persistence.EntityManager;
import org.springframework.data.jpa.repository.support.JpaEntityInformation;
import org.springframework.data.jpa.repository.support.SimpleJpaRepository;
import org.springframework.transaction.annotation.Transactional;

public class RequiredJpaRepository<T, ID>
        extends SimpleJpaRepository<T, ID>
        implements RequiredRepository<T, ID> {

    public RequiredJpaRepository(
            JpaEntityInformation<T, ?> entityInformation,
            EntityManager entityManager) {

        super(entityInformation, entityManager);
    }

    @Override
    @Transactional(readOnly = true)
    public T getRequired(ID id) {
        return findById(id).orElseThrow(
                () -> new IllegalArgumentException(
                        "Entity not found with id: " + id));
    }
}
```

The constructor accepts the two components the JPA factory uses to instantiate the base class in this configuration: entity metadata and `EntityManager`.

Real-world applications may use a custom exception type fitting the service contract. `IllegalArgumentException` here keeps the example focused on factory mechanics.

### 9.3. Domain and Concrete Repository

```java
package com.example.customer;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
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

```java
package com.example.customer;

import java.util.List;

public interface CustomerRepository
        extends RequiredRepository<Customer, Long> {

    List<Customer> findByEmail(String email);
}
```

### 9.4. Selecting the Base Class in Repository Configuration

```java
package com.example.customer;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(
        basePackageClasses = CustomerRepository.class,
        repositoryBaseClass = RequiredJpaRepository.class)
public class CustomerRepositoryConfiguration {
}
```

The example assumes the persistence unit already manages `Customer`, with an appropriate `EntityManagerFactory` and transaction manager. `@EnableJpaRepositories` sets up repository creation; it does not complete all JPA configuration on its own.

When the repository bean is created:

| Method | Handling Source |
| --- | --- |
| `getRequired(id)` | `RequiredJpaRepository` |
| `save(customer)` | Inherited behavior from `SimpleJpaRepository` |
| `findByEmail(email)` | JPA query infrastructure |

Merely declaring `getRequired` on the interface without wiring the corresponding implementation is insufficient. Infrastructure may attempt to interpret the unrecognized method as a query and report an error.

This custom base class is JPA-specific. It depends on `EntityManager` and `SimpleJpaRepository`, so it cannot be used as-is as a base class for MongoDB or a reactive repository.

## 10. Choosing the Right Extension Level

Factories are a powerful extension point, though usually not the first choice for business logic.

| Need | Common Appropriate Approach |
| --- | --- |
| Combine existing operations into a simple utility | Default method or service |
| Add business queries to a few repositories | Repository fragment |
| Replace base behavior across many repositories in a scope | Custom repository base class |
| Change how repositories are created or configured at infrastructure level | Custom factory, possibly with a factory bean |
| Provide a Spring Data module for a new store | Specialized store factory and infrastructure |

For example, finding customers via an external search API can live in a separate fragment. That need does not by itself require extending `RepositoryFactorySupport`.

Conversely, if you are building a new store module, you need to wire metadata, queries, base classes, and store access dependencies into the full repository creation pipeline; that is the natural scope of a factory.

When a fragment and base class have overlapping methods, Spring Data's composition and precedence rules affect dispatch. Design clear contracts and test the exact method invoked rather than guessing from implementation class names.

## 11. Connection to Other Commons Abstractions

### CRUD

CRUD interfaces expose a set of operations and return types. The store supplies implementations for supported operations.

Do not take a shared abstraction as a promise that all stores share identical performance, batching capabilities, transactions, or entity-saving semantics.

### Pagination and Sorting

`Pageable`, `Page`, `Slice`, and `Sort` standardize invocation contracts. The factory connects the repository to queries and base classes capable of using those abstractions.

Pagination capabilities, total-count computation, property-based sorting support, and query cost depend on the store and query type. Extending a paging interface does not prove an arbitrary method already has a valid implementation.

### Derived Queries and Projections

Commons provides components to parse method structure, result info, and projections. The store still decides how to turn that request into an actual query.

Do not assume the same method name or projection expression behaves identically across stores. Before moving a repository to another store, verify supported keywords, return types, and projection limits.

### Query by Example

Types such as `Example` and `ExampleMatcher` provide a vocabulary for describing search examples. For a repository to execute them, it needs the matching executor contract and store support.

A factory does not automatically turn a store lacking support into one with full Query by Example.

### Auditing

Abstractions for creator, creation time, or modifier support a shared auditing model. Enabling and updating auditing data require configuration plus callbacks or listeners appropriate for the store.

Customizing a factory or base class does not mean auditing is enabled. Distinguish repository creation from entity write and conversion lifecycles.

## 12. Diagnosing Common Issues

### 12.1. Custom Method Interpreted as a Query

**Symptom:** errors related to property names or query creation, when you thought you wrote an implementation.

**Possibilities to check:**

- The fragment interface and implementation are not properly connected.
- The custom base class is not selected in repository configuration.
- The implementation method signature does not match the contract.
- The repository is being scanned by a different configuration than intended.

**Resolution direction:** determine whether this method should belong to the base class, a fragment, or a query; then verify the corresponding registration path.

### 12.2. Cannot Instantiate Custom Base Class

**Symptom:** repository bean creation error, typically involving constructors or dependencies.

**Possibilities to check:**

- Constructor does not match how the store's factory instantiates the base class.
- The base class uses dependencies from a different store.
- `repositoryBaseClass` configuration does not point to the intended class.

Do not fix by arbitrarily adding a no-arg constructor. The backing object still needs valid dependencies to perform data operations.

### 12.3. Cannot Determine Domain or ID Type

**Symptom:** metadata error or error initializing a repository using unresolved generic types.

**Possibilities to check:**

- Base interface is missing `@NoRepositoryBean`.
- Concrete repository has not bound explicit domain and ID types.
- Repository contract is declared in a way infrastructure cannot infer needed info.

**Resolution direction:** inspect the interface for which a bean is being created and its own generic inheritance chain.

### 12.4. Repository Bound to an Unintended Store

**Symptom:** repository is ignored, store cannot be determined, or mismatched query/mapping errors occur in an application with multiple Spring Data modules.

**Possibilities to check:**

- Repository scan scopes for each store.
- Store-specific repository interfaces and domain annotations.
- Separate configuration for each persistence infrastructure.

`RepositoryFactorySupport` does not automatically guess every intent of a multi-store application. Choosing which module manages a repository is the responsibility of configuration and registration infrastructure before the proxy is used.

### 12.5. Manually Created Repository Behaves Differently From Injected Bean

**Symptom:** transactions, advice, or dependencies behave differently than expected.

**Possibilities to check:** whether the direct factory creation example bypasses configurations provided by the factory bean, repository configuration, or Spring container.

**Resolution direction:** prioritize comparing infrastructure configuration and instance creation, rather than comparing only the repository interface.

## 13. Testing a Base Class or Factory Change

When actually deploying a customization in a project, test against external contracts:

| Scenario | What to Verify |
| --- | --- |
| Context startup | Repository is created with expected configuration |
| Base CRUD calls | Basic read/write behavior remains accurate |
| New method calls | Dispatched to custom implementation |
| Derived query calls | Query infrastructure still works |
| Non-existent entity | Result or exception matches contract |
| Fragment with overlapping method | Dispatches as designed |
| Transactions or auditing involved | Actual effects match store configuration |

For the `getRequired` example, useful scenarios include:

1. Save a customer, get its ID, call `getRequired`, and receive the exact entity.
2. Call `getRequired` with a non-existent ID and receive the specified exception.
3. Call `findByEmail` to verify the custom base class did not break derived queries.
4. Initialize the repository via the exact same configuration mechanism the application uses.

Testing with an actually configured repository bean catches wiring bugs that calling `new RequiredJpaRepository<>(...)` directly might miss.

This lesson presents test scenarios to apply in your project; the code snippets are illustrative examples, not the output of an integration test run.

## 14. Knowledge Self-Check

**Why can't RepositoryFactorySupport be instantiated directly?**

Because it is an abstract class orchestrating the general pipeline; the store must supply entity info, the backing object, and required integration components.

**Why doesn't findByEmail need to exist in SimpleJpaRepository?**

Because it can be recognized as a query method and handled by the query infrastructure behind the proxy.

**Does RepositoryMetadata replace store mapping metadata?**

No. Repository metadata describes the repository contract; mapping metadata describes the entity and storage model at the store layer.

**When should you use a custom base class?**

When you need to add or adjust shared backing behavior for a group of repositories and that base class is compatible with the store's factory.

**Does switching from JPA to MongoDB preserve a custom base class as-is?**

A class depending on `EntityManager` and `SimpleJpaRepository` must be redesigned for the new store. Business interfaces may be partially reused if the contract and actual query capabilities still align.

**What are the brief roles of the three main layers?**

The factory bean integrates with the Spring container; the factory builds and composes implementation parts; the repository proxy receives application calls and dispatches them to the corresponding executor.

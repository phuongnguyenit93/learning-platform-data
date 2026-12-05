# Relationship Between Commons, Spring Framework, Spring Boot, and Store Modules

## Lesson Objectives

After this lesson, you will be able to explain the role of Spring Data Commons in the Spring ecosystem, distinguish shared infrastructure from store-specific implementations, and trace a repository call from the application down to the database.

The scope of the **SPRING_DATA_COMMONS** module covers Spring Data's shared abstractions: repositories, CRUD, queries derived from method names, pagination, sorting, projections, and auditing. These abstractions unify how data-access needs are expressed. However, actual execution still depends on the store module and the capabilities of the specific data store.

One guiding question runs throughout this lesson: when you write a repository interface and your application can query data, which component actually performs each piece of work?

## 1. Four components, four responsibilities

Spring Framework, Spring Boot, Spring Data Commons, and store modules work together. They are not four names for the same library.

| Component | Primary Responsibility | Example |
| --- | --- | --- |
| Spring Framework | Provides the application foundation: IoC container, dependency injection, resources, events, transaction infrastructure, and extension mechanisms | Managing service beans, applying transaction interceptors |
| Spring Boot | Supports application startup and configuration via starters, dependency management, and auto-configuration | Configuring JPA infrastructure when dependencies, properties, and related conditions match |
| Spring Data Commons | Provides shared contracts and infrastructure for Spring Data projects | `Repository`, `CrudRepository`, `Pageable`, repository metadata, repository proxy creation infrastructure |
| Store module | Implements or integrates the abstractions with a specific storage technology | Spring Data JPA, Spring Data MongoDB, Spring Data JDBC, Spring Data Redis |

In this context, **store** means the type of data store or access technology supported by a Spring Data module. With Spring Data JPA, the module integrates through JPA; it still requires a JPA provider to perform the underlying work.

Three distinctions to keep in mind:

- Spring Framework provides the runtime foundation for the application; Spring Data adds the data-access programming model.
- Spring Data Commons provides shared concepts; store modules know how to apply them to a specific technology.
- Spring Boot helps assemble and configure the components; actual data-access logic is still executed by the configured libraries.

An application can use Spring Data without Spring Boot. Conversely, an application using Spring Boot does not necessarily need Spring Data.

## 2. Viewing the relationships through two diagrams

### 2.1. Responsibility relationships

```text
Spring Boot
  └─ Helps select dependencies and auto-configure when conditions are met
       ├─ Spring Framework beans and infrastructure
       └─ Store module, e.g. Spring Data JPA or MongoDB
            ├─ Reuses Commons abstractions and infrastructure
            └─ Integrates a specific data-access technology
```

This diagram depicts responsibilities, not a single linear dependency chain. Spring Framework is also used directly by both Commons and store modules. In a real application, the relationships form a graph.

Boot is not a mandatory layer that every repository call must pass through at runtime. Once the context has initialized, services invoke the repository beans created in the context.

### 2.2. Path of a data-access call

```text
Application service
        |
        v
Repository proxy
        |
        +--> CRUD method --> Store repository implementation
        |
        +--> Query method --> Store query infrastructure
        |
        +--> Extension method --> Application-supplied fragment
                                           |
                                           v
                        Corresponding data-access API
                                           |
                                           v
                                   Data store
```

With JPA, the access branch can pass through `EntityManager`, the JPA provider, and the JDBC driver. With MongoDB, the corresponding branch goes through MongoDB infrastructure and the MongoDB driver. Using the same repository proxy pattern does not make the two execution paths identical.

## 3. What does Spring Framework contribute?

### 3.1. Container and dependency injection

For a repository to be injected into a service, it must become a bean in the Spring application context. Spring Framework provides the container that manages beans and dependencies among them.

```java
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }
}
```

This snippet assumes `CustomerRepository` has been registered by appropriate repository configuration. Constructor injection belongs to Spring Framework's mechanism; generating an implementation for the repository interface additionally requires Spring Data infrastructure.

Merely marking an interface as an application component is not enough to produce a working repository implementation. A store module, repository configuration, and the corresponding data-access infrastructure are required.

### 3.2. Transactions and behavior-application mechanisms

Spring Framework provides transaction management abstractions and related interceptors. Store modules integrate with that mechanism and may establish default behavior for repository methods.

Whether a transaction behaves as expected also depends on:

- The actual transaction manager configured.
- The storage technology and driver in use.
- How methods are invoked and transaction boundaries.
- Deployment conditions, such as the storage system's transactional capabilities.

Seeing `@Transactional` is not enough to conclude that every store shares the same isolation level, rollback semantics, or multi-object transactions. The annotation expresses a requirement; infrastructure and the data store determine how it is fulfilled.

### 3.3. Spring Framework can access data without Spring Data

Spring Framework includes tools such as `JdbcTemplate` for applications to perform data access directly. Spring Data adds a different programming model, notably the repository abstraction and store-specific integrations.

Therefore, "using Spring to access a database" is not enough to conclude that an application uses Spring Data Commons or repository interfaces.

## 4. Where does Spring Data Commons fit?

### 4.1. Commons provides a shared language

The following types appear across many store modules:

| Group | Examples | Shared Meaning |
| --- | --- | --- |
| Repository and CRUD | `Repository<T, ID>`, `CrudRepository<T, ID>` | Expresses entity type, identifier type, and data-operation contracts |
| Pagination, sorting | `Pageable`, `PageRequest`, `Page<T>`, `Slice<T>`, `Sort` | Describes pagination or slice requests, results, and ordering |
| Query by Example | `Example<T>`, `ExampleMatcher` | Describes a probe object and matching rules |
| Auditing | `@CreatedDate`, `@LastModifiedDate`, `AuditorAware<T>` | Expresses timestamp and modifying-principal metadata |
| Metadata and repository extension | `RepositoryMetadata`, `@NoRepositoryBean` | Supports identifying types, contracts, and repository structure |

These are foundational contracts and components. A type residing in Commons does not mean every store fully supports every way of using that type.

For instance, `ExampleMatcher` can express matching intent, yet translating that intent into a query, which property types are supported, and query limitations belong to the store module.

### 4.2. Commons also provides infrastructure

Commons is not just a set of interfaces. It also provides shared components to:

- Analyze domain type and identifier type information of a repository.
- Support creating repository proxies.
- Compose repository implementation fragments.
- Parse query method-name structures and property paths.
- Support projections, mapping metadata, and auditing.

For example, a method name `findByStatusOrderByCreatedAtDesc` can be parsed into a condition on the `status` property and an ordering request on `createdAt`. Shared parsing components save each store module from rebuilding those steps from scratch.

However, Commons does not itself decide the final SQL statement, document query, or data-store command. The store module combines the parsed structure with its mapping and querying mechanisms.

### 4.3. Commons alone is not enough for a real repository

Adding only the `spring-data-commons` dependency may allow code to compile with types like `Pageable` or `Repository`. By itself, that does not provide:

- A connection to a database.
- Mapping specific to JPA or MongoDB.
- A repository implementation for a store.
- Configuration to enable and scan corresponding repositories.

To invoke a repository to read or write data, the application must have appropriate integration components in the remaining layers.

## 5. Store modules turn contracts into concrete operations

### 5.1. Example with Spring Data JPA

Suppose an application manages customers in a relational database:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class Customer {

    @Id
    private Long id;

    private String email;
    private String status;

    protected Customer() {
    }

    public Customer(Long id, String email, String status) {
        this.id = id;
        this.email = email;
        this.status = status;
    }
}
```

The repository on the JPA branch:

```java
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long> {

    Optional<Customer> findByEmail(String email);
}
```

Here multiple parts collaborate:

| Detail in example | Participating component |
| --- | --- |
| `@Entity`, `jakarta.persistence.Id` | JPA API, not Commons annotations |
| `JpaRepository` | Spring Data JPA, extending the shared repository model |
| Domain type `Customer`, ID type `Long` | Metadata used by repository infrastructure |
| Analyzing the meaning of `findByEmail` | Shared query infrastructure collaborating with Spring Data JPA |
| Querying based on JPA mapping | Spring Data JPA and JPA provider |
| Sending operations to the relational database | JPA provider and JDBC driver |

For base CRUD methods, Spring Data JPA typically uses the `SimpleJpaRepository` implementation. Query methods declared by the application are handled through the repository's query execution mechanism; do not picture each query method automatically becoming a new Java method inside `SimpleJpaRepository`.

The JPA provider—such as Hibernate when chosen in the application—handles ORM responsibilities like entity state management and SQL generation according to configuration. Commons does not handle those responsibilities.

### 5.2. Corresponding example with Spring Data MongoDB

A model stored in MongoDB might use:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("customers")
public class CustomerDocument {

    @Id
    private String id;

    private String email;

    public CustomerDocument() {
    }

    public CustomerDocument(String id, String email) {
        this.id = id;
        this.email = email;
    }
}
```

The corresponding repository:

```java
import java.util.Optional;

import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerDocumentRepository
        extends MongoRepository<CustomerDocument, String> {

    Optional<CustomerDocument> findByEmail(String email);
}
```

The query method name matches the JPA example. However, Spring Data MongoDB uses document mapping and MongoDB's querying mechanism. It does not use `EntityManager` or turn document models into JPA entities.

The JPA and MongoDB examples illustrate two separate configurations. If both are used in one application, each store's repository scope and infrastructure must be configured distinctly.

### 5.3. One shared API does not guarantee identical semantics

`save` is a classic example. The shared contract lets the application express saving an object, yet the execution mechanism depends on the store.

With JPA, the operation involves entity state, determining whether the object is new or existing, and the persistence context. With MongoDB, saving relies on document mapping, identifiers, and the module's new-object detection strategy.

Therefore, do not infer from the name `save` that every store:

- Executes the exact same write command.
- Sends changes to the data store at the exact same moment.
- Shares the same dirty-checking mechanism.
- Has the same rules for updating individual fields versus the entire object.
- Provides identical transactional guarantees.

When the contract specifies returning the saved object, use the returned value rather than assuming the input instance is always the resulting instance.

## 6. How does Spring Boot participate?

### 6.1. Starters aggregate dependencies

A JPA application using Boot typically declares the starter:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>

    <dependency>
        <groupId>com.h2database</groupId>
        <artifactId>h2</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

This configuration assumes the project already uses the Spring Boot parent or imports the corresponding dependency management, with standard Java build setup. H2 is an embedded database choice for the example; applications using another DBMS need the corresponding driver and configuration.

The starter brings related dependencies onto the classpath according to the set curated by Boot. In a typical JPA setup, the application receives Spring Data JPA, Commons, and ORM/JDBC support components transitively.

The starter is not a repository implementation and does not replace the store module. The `spring-boot-starter-data-jpa` artifact belongs to Spring Boot; the `spring-data-jpa` artifact belongs to Spring Data JPA.

### 6.2. Auto-configuration wires beans conditionally

Boot inspects the classpath, configuration properties, and existing beans to decide which auto-configurations to apply.

For a matching JPA application, configuration components collaborate to prepare:

1. A `DataSource` or use an existing data source.
2. `EntityManagerFactory` infrastructure.
3. An appropriate transaction manager.
4. Configuration to detect and register JPA repositories.

Auto-configuration does not mean "everything always appears magically." A missing driver, wrong connection properties, repositories outside the scan scope, or unmet configuration conditions can all prevent the application from initializing what you expect.

Many auto-configurations back off when the user declares a matching bean, though you must check each configuration's exact conditions. Do not treat it as a blanket rule that declaring any bean causes Boot to disable all data configuration.

### 6.3. Dependency management keeps versions compatible

Spring Data Commons and store modules must be compatible with one another and with the Spring platform in use. Boot dependency management manages a coordinated set of versions.

Practical guidelines:

- When using Boot, prefer the versions selected by Boot's dependency management.
- Do not independently bump Commons alone just to gain a new interface or API.
- If a version change is necessary, evaluate the entire Spring Data release train, store module, Spring Framework, and related Java platform.
- When not using Boot, you can use the Spring Data BOM to manage Spring Data modules; compatibility with Spring Framework and remaining dependencies must still be verified.

A newer version of Commons does not mean the current store module can safely run with that version. Source code may compile in some situations while the application still fails with API linkage errors at runtime.

### 6.4. Spring Data works without Boot

In manual configuration, an application can declare `@EnableJpaRepositories` or `@EnableMongoRepositories` while supplying the corresponding data-access infrastructure.

With JPA, adding `@EnableJpaRepositories` alone is not enough: you must prepare `EntityManagerFactory`, a transaction manager, and related dependencies/configuration. Boot reduces this wiring work when conditions match.

Working independently of Boot demonstrates that the repository abstraction belongs to Spring Data. Boot is a configuration and developer-experience layer on top.

## 7. Tracing a query end to end

Consider the following call in a configured JPA application:

```java
customers.findByEmail("mai@example.com");
```

### Initialization phase

1. The Spring application context begins creating beans.
2. Boot, if used and conditions match, helps configure JPA infrastructure and repository registration.
3. Spring Data infrastructure discovers `CustomerRepository` and determines the domain type and ID type.
4. Spring Data JPA's factory collaborates with Commons infrastructure to create the repository proxy and configure method handling.
5. The repository bean is injected into `CustomerService`.

This is a conceptual flow. Exact initialization timing depends on configuration, including repository bootstrap mode and application bean initialization.

### Execution phase

1. The service calls `findByEmail` on the repository bean.
2. The proxy dispatches the call to the appropriate query execution mechanism.
3. For a standard derived query, parsing infrastructure identifies the `email` property; Spring Data JPA connects that request with JPA mapping and querying mechanisms.
4. The JPA provider and JDBC driver execute the database access.
5. The result is adapted to the `Optional<Customer>` return type.

If the method uses a declared query or a custom fragment, the dispatch path may differ. Looking like a derived query name does not mean every method always takes the same strategy.

The `Optional<Customer>` return type expresses an expectation of at most one result. It does not create a unique constraint on the email column. If business rules require unique emails, design appropriate data constraints; multiple records returned for a single-result query can cause an error.

At the moment the service calls the repository, Boot does not re-parse method names to generate queries. The setup and registration assisted by Boot prepared the conditions for Spring Data components to operate.

## 8. Shared parts and per-store limits

### 8.1. Pagination and sorting

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable request = PageRequest.of(
        0,
        20,
        Sort.by("email").ascending()
);
```

`request` expresses the first page, size 20, and ascending order by the `email` property. It does not contain SQL or a complete MongoDB query.

The store module decides how to apply that request. The cost of obtaining total element counts when using `Page`, support for a sort style, and property-name mapping depend on the specific module and query.

A `Pageable` that is valid Java also does not guarantee the query has a suitable index or good performance.

### 8.2. Projections and Query by Example

Commons provides foundational components for projections and Query by Example. Each store decides the level of support, how properties are read, and how execution occurs.

The same projection interface does not guarantee two stores read only the exact same set of fields at the wire level. The same `ExampleMatcher` also does not guarantee support for every matching operator across every data store.

When switching stores, inspect the actual queries and returned data in addition to checking whether the code compiles.

### 8.3. Auditing and metadata

Annotations such as `@CreatedDate` express shared auditing metadata. For values to be populated on save, the application must also enable auditing and integrate per store, such as through appropriate callback or listener mechanisms.

In JPA, auditing configuration has requirements tied to entity listeners; MongoDB uses its own integration. Merely declaring annotations or adding a starter is not enough to conclude auditing is active.

Metadata also has multiple layers: Commons provides abstractions to describe repositories and objects; store modules add details such as collections, JPA mappings, or type converters. A shared abstraction does not replace all storage-technology-specific metadata.

### 8.4. Blocking and reactive

Returning `Mono` or `Flux` belongs to the reactive model; certain reactive abstractions are shared across the Spring Data ecosystem. The store module must still provide a genuine reactive access path.

Wrapping a synchronous JPA call in `Mono` does not automatically turn JPA or the JDBC driver into non-blocking I/O. Reactive capability must be evaluated across the repository, store module, and driver together.

## 9. When an application has multiple store modules

Suppose an application uses both Spring Data JPA and Spring Data MongoDB. Infrastructure must determine which repository belongs to which store.

If an interface only extends `CrudRepository`, that information alone may be ambiguous in a multi-store setup. Spring Data uses identification mechanisms based on signals such as store-specific repository interfaces and annotations on domain types; package organization and scan boundaries remain crucial.

A controllable organization pattern:

```text
com.example.customer.jpa
  CustomerEntity
  CustomerJpaRepository

com.example.customer.mongo
  CustomerDocument
  CustomerMongoRepository
```

Then configure explicitly:

- JPA repositories fall within the JPA scan scope and bind to appropriate JPA infrastructure.
- MongoDB repositories fall within the MongoDB scan scope and bind to appropriate MongoDB infrastructure.
- Domain types have mappings consistent with the store used by their repository.

Avoid placing store-identifying annotations from multiple stores simultaneously on the same domain type solely to reuse a class without explicitly designing repository binding. When multiple modules exist, ambiguity can prevent a repository from being assigned to the right store or created at all.

Commons allows sharing contracts across modules, but it does not automatically choose a default database for every repository.

## 10. Extending repositories at the right layer of responsibility

Applications can place shared contracts on top of Commons:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface ApplicationRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

`@NoRepositoryBean` indicates that this intermediate interface is not a candidate to instantiate as a standalone repository bean. Concrete repositories extending it still need to be bound to an appropriate store.

A shared interface unifies the application's contract. It does not automatically supply a cross-store implementation for new operations.

For example, if you add a custom method `archiveById`, you must design how it executes: a fragment, a store-specific base implementation, or a supported query approach. Merely declaring a business-named method does not guarantee it will execute properly.

If an implementation uses `EntityManager`, that implementation belongs to the JPA branch of the design. An implementation using `MongoTemplate` belongs to the MongoDB branch. Do not embed one store's assumptions into a shared contract and assume they apply across all other stores.

## 11. Identifying errors by responsible component

| Symptom | Component to inspect first | Reason |
| --- | --- | --- |
| Repository injection fails due to missing bean | Repository registration, scan scope, Boot configuration conditions | The interface may not have been processed by repository infrastructure |
| Cannot connect to the database | Connection configuration, driver, store infrastructure | Commons does not provide standalone connectivity |
| Derived query name references non-existent property | Repository signature and domain metadata | Query parsing requires valid property paths |
| Incorrect entity or document mapping | Store annotations, converters, and mapping | Repository contracts do not fix mapping automatically |
| `@CreatedDate` present but value stays null on save | Auditing configuration and per-store integration | Annotations need supporting infrastructure to populate values |
| Errors such as `NoSuchMethodError` after bumping a single dependency | Version-set compatibility | Commons and the store module may have mismatched APIs |
| Shared code shows different transaction behavior | Transaction manager and data-store capabilities | Shared abstractions do not standardize store guarantees |

This table helps pick a starting point for investigation. It does not replace stack traces, error messages, and inspecting the specific application's configuration.

## 12. Self-check on understanding

**Question 1: Can you just add Commons and declare a `CrudRepository` to persist to any database?**

No. You need a store module, data-access dependencies, and corresponding repository configuration. Commons provides shared contracts and infrastructure, not every storage engine.

**Question 2: If you do not use Boot, do repositories still work?**

Yes, provided the application manually configures the Spring context, store module, and supporting infrastructure. Boot reduces the configuration effort.

**Question 3: If both a JPA repository and a MongoDB repository have `findByEmail`, do they run the same kind of query?**

No. They may share the expression syntax and part of the parsing infrastructure, but store-specific query generation and execution differ.

**Question 4: When an application needs `Pageable`, should you manually pick the newest Commons version independently of Boot?**

You should not do so by default. Use a compatible dependency set; Boot's dependency management is the starting point when using Boot.

**Question 5: Is a Commons auditing annotation sufficient to automatically record creation timestamps in every store?**

No. Auditing must be enabled and configured per store. You must also verify that actual write operations pass through a mechanism that triggers auditing.

## 13. Key takeaways

Spring Framework provides the foundation managing the application and infrastructure mechanisms. Spring Data Commons supplies shared contracts and components for data access. Store modules bring those contracts to a specific storage technology. Spring Boot helps select dependencies and wire configuration conditionally.

Whenever you read a Spring Data API, determine three things: what requirement the API expresses, which module implements that requirement, and what guarantees the data store provides. This analytical habit helps you use repositories, CRUD, derived queries, pagination, projections, and auditing within their supported bounds while extending repositories without mixing assumptions across stores.

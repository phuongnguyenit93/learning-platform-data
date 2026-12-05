# The Role of Commons in the Spring Data Ecosystem

## Lesson Objectives

Spring Data comprises many modules serving different storage technologies. Spring Data JPA works with the JPA model, Spring Data MongoDB works with MongoDB, and other modules integrate their respective types of data stores. **Spring Data Commons is the shared foundation that gives these modules a consistent set of abstractions and repository mechanisms.**

Within the scope of the SPRING_DATA_COMMONS module, this lesson explains why this shared layer is needed, what it provides, and what remains the responsibility of each storage module. After this lesson, you will be able to:

- Position Commons accurately relative to Spring Framework, Spring Boot, and specific Spring Data modules.
- Identify common abstractions: Repository, CRUD, derived queries, pagination, sorting, projections, and auditing.
- Trace how a repository call flows from a Java contract to a specific data-access mechanism.
- Evaluate which knowledge can be reused when changing data stores and what must be re-examined.

## 1. Why does Spring Data need Commons?

Suppose an e-commerce system has two parts:

- Order data stored in a relational database and accessed using Spring Data JPA.
- Flexible-schema customer profiles stored in MongoDB and accessed using Spring Data MongoDB.

Although the storage technologies differ, developers still commonly need similar operations: finding an object by identifier, saving an object, retrieving a result set matching conditions, sorting, and dividing results into pages.

If each module defined its own APIs for all these needs, learners would have to adapt to many similar-looking yet distinct naming systems and models. Modules would also have to maintain significant duplicated infrastructure.

Commons addresses the shared parts with reusable contracts and components. For example, `Repository<T, ID>` describes which domain type and identifier type a repository manages; `Pageable` describes a pagination request; `Sort` describes result ordering. Storage modules use those components to deliver a familiar programming experience.

However, consistency at the API level does not make databases identical. A query via JPA is still shaped by JPA, the provider, and the relational database; a MongoDB query is still shaped by the document model, driver, and MongoDB's querying capabilities.

> Commons allows sharing how data-access needs are expressed. The storage module is responsible for implementing those needs on a specific technology.

## 2. Where Commons sits in the ecosystem

### 2.1. Distinguishing common components

| Component | Primary Role | Example of what it does not decide on its own |
| --- | --- | --- |
| Spring Framework | Provides foundational capabilities such as the container, dependency injection, AOP, and transaction abstractions. | Does not automatically create mapping and querying for every data store. |
| Spring Data Commons | Provides shared abstractions and infrastructure of the Spring Data family. | Does not choose a database, driver, or query language on its own. |
| Specific Spring Data module | Integrates repositories, mapping, and querying with a particular storage technology. | Does not make every data store support the exact same feature set. |
| Provider or driver | Executes data access according to the chosen technology. | Does not replace the entire repository contract at the application layer. |
| Spring Boot | Supports auto-configuration and dependency management when the application uses Boot. | Does not turn Commons into a standalone data-access engine. |

For instance, `spring-data-commons` is the foundational library; `spring-data-jpa` and `spring-data-mongodb` are modules that build upon that foundation. An application can use Spring Data without Spring Boot, though when using Boot, starters and auto-configuration usually make integration more convenient.

### 2.2. A responsibility diagram

~~~mermaid
flowchart TD
    A["Application business code"] --> B["Application repository interface"]
    B --> C["Proxy and repository mechanism"]
    C --> D["Spring Data module for the data store"]
    D --> E["Provider or driver"]
    E --> F["Data store"]
    G["Spring Data Commons: contracts, metadata, and shared infrastructure"] -.-> B
    G -.-> C
    G -.-> D
~~~

The diagram illustrates responsibility relationships, not a list of classes guaranteed to appear on every single call. A custom repository method, a query derived from a method name, and a CRUD operation may follow different execution branches.

The key point to recognize is that Commons supplies the foundation used by many modules; it does not sit at the end of the flow to directly execute every query on every database.

## 3. Which groups of abstractions does Commons provide?

### 3.1. Repository contracts and basic data operations

A repository typically declares two type parameters:

~~~java
Repository<Customer, Long>
~~~

In this declaration:

- `Customer` is the domain type managed by the repository.
- `Long` is the identifier type.
- These two parameters do not state whether the object is stored in a table, a document, or another structure.

Important interfaces in Commons include:

| Interface | Meaning |
| --- | --- |
| `Repository<T, ID>` | Foundational marker contract, allowing infrastructure to identify the repository's domain type and identifier type. |
| `CrudRepository<T, ID>` | Provides the contract for common create, read, update, and delete operations. |
| `ListCrudRepository<T, ID>` | A CRUD variant returning `List` on the corresponding multi-element operations. |
| `PagingAndSortingRepository<T, ID>` | Provides query operations accepting pagination or sorting requests. |
| `ReactiveCrudRepository<T, ID>` | Provides a reactive CRUD contract for modules that support it. |

`Repository` by itself does not pre-declare all CRUD methods. When designing a repository, the application chooses the appropriate contracts or selectively declares the methods it needs.

Nor should you assume that an interface containing "PagingAndSorting" always extends CRUD. With an interface hierarchy that separates these capabilities, a repository needing both declares inheritance from both. The exact inheritance relationship must match the version line your project uses.

The presence of an interface in the Commons library does not mean every storage module offers all of those repository forms. For example, using a reactive repository requires a module and data-access mechanism that support reactive execution; merely changing the interface of a JPA repository does not create a reactive data-access stream.

### 3.2. Pagination and sorting

Commons provides a shared language to express query requests:

- `Sort`: the properties to sort by and ascending or descending direction.
- `Pageable`: a request specifying page number, page size, and sorting.
- `PageRequest`: a way to construct a `Pageable` object.
- `Page<T>`: the result of one page, accompanied by total element count and total page count information.
- `Slice<T>`: a portion of results, accompanied by information on whether a next slice may exist, without requiring total element counts like `Page`.

Example:

~~~java
Pageable request = PageRequest.of(
    0,
    20,
    Sort.by("name").ascending()
        .and(Sort.by("id").ascending())
);
~~~

This request describes the first page, up to 20 elements, sorted by `name` then `id`. Page indices in `PageRequest` start at 0.

Commons defines how the request and result shape are expressed. The storage module decides how to translate that request into concrete operations. Not every data store supports all pagination strategies or incurs the same cost when skipping many records.

To obtain the total element count for `Page`, the system may need an additional count query; in certain situations, the total can be inferred without executing a separate count query. `Slice` fits when the UI only needs to know whether more results remain. Switching to `Slice` does not by itself eliminate the cost of reaching deep offsets in a dataset.

Adding a tie-breaker property such as `id` to the sort order reduces ambiguity when multiple objects share the same name. Even so, data changes between page fetches can still cause results to shift; `Pageable` does not create a consistent snapshot across multiple requests.

### 3.3. Infrastructure for derived queries

A method like the following expresses the intent to find active customers whose name starts with a prefix:

~~~java
Page<Customer> findByActiveTrueAndNameStartingWith(
    String prefix,
    Pageable pageable
);
~~~

Commons provides shared components to parse method names, recognize condition structures, and process related metadata. The storage module uses that structure to generate a query suited to its technology.

The boundary of responsibility has two parts:

1. Being able to parse a method name according to common rules.
2. Being able to execute the corresponding condition on a specific data store.

These two are not always simultaneously true. Supported keywords, data types, and operators must be verified against the storage module in use.

Names such as `name` or `active` in a derived query normally reference properties of the domain model. Which column or storage field name that property maps to belongs to the specific module's mapping mechanism.

### 3.4. Projections

Projections let you express the shape of data the caller wants to receive, for example:

~~~java
interface CustomerNameView {
    String getName();
}
~~~

A repository of a module supporting the corresponding projection can declare:

~~~java
List<CustomerNameView> findByActiveTrue();
~~~

Commons provides shared infrastructure to describe and instantiate certain projection forms. The storage module decides how to integrate projections with data querying.

Do not conclude that using a projection guarantees the data store reads only a single field. The ability to narrow queried data depends on the projection type, how it is declared, the query, and the storage module. A projection is a contract for the received data; data-access efficiency must be evaluated in context.

### 3.5. Query by Example

Query by Example expresses a query using a sample object and matching rules:

~~~java
Customer probe = new Customer("An", true);

ExampleMatcher matcher = ExampleMatcher.matching()
    .withIgnorePaths("id", "active")
    .withMatcher(
        "name",
        ExampleMatcher.GenericPropertyMatchers.startsWith()
    );

Example<Customer> example = Example.of(probe, matcher);
~~~

This example uses the `Customer` declared in the practice section below. Here, `active` is intentionally ignored so the query matches only on name; if a primitive property such as `boolean` were kept, its value could become part of the condition even when the author only cared about the name.

Commons provides types such as `Example`, `ExampleMatcher`, and the `QueryByExampleExecutor` contract. To execute it, the repository must be supported by the storage module and expose the corresponding Query by Example capability.

Query by Example is convenient for certain property-based filters. It is not a general-purpose query language for arbitrary combinations of conditions, joins, or database computations.

### 3.6. Auditing

Annotations such as `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy` help express metadata about when and by whom an object was created or modified.

Commons provides shared auditing components, including contracts such as `AuditorAware` to supply the current actor. The storage module needs to integrate and enable auditing through its appropriate mechanism.

Merely adding annotations does not guarantee auditing metadata is updated on every write path. For instance, a direct update statement in the database might bypass object-level auditing. Auditing also does not automatically replace version history, a complete change log, or security policies.

### 3.7. Metadata and repository extensibility

To build a repository, the infrastructure must know information such as:

- The domain type and identifier type.
- The repository methods to handle.
- The properties existing on the domain model.
- Custom implementation parts to compose into the repository.

Commons provides abstractions for repository metadata, persistent entities, persistent properties, and factory mechanisms that support repository creation. Storage modules add their own mapping and execution rules.

A common extension approach is repository fragments: the application declares a separate behavior interface, provides an implementation, and composes it into the repository. Commons provides infrastructure to stitch behavior fragments together; the implementation itself can still use `EntityManager`, `MongoTemplate`, or an API suited to the data store.

This is why the repository model can scale without forcing every business operation to be represented by a very long method name.

## 4. Tracing a concrete JPA repository

The example below uses JPA to clarify the boundary between shared parts and store-specific parts. The code snippets illustrate an application with Spring Data JPA, a JPA provider, and a database already configured; they do not represent a complete project configuration.

### 4.1. Domain object

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    private boolean active;

    protected Customer() {
    }

    public Customer(String name, boolean active) {
        this.name = name;
        this.active = active;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public boolean isActive() {
        return active;
    }
}
~~~

`Customer` is the example domain object. The `@Entity`, `@Id`, and `@GeneratedValue` annotations here are imported from JPA, not from Commons. They express mapping and identity according to the JPA model.

Commons can provide repository contracts using `Customer` without requiring every domain object to carry `@Entity`.

### 4.2. Repository interface

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long>,
                PagingAndSortingRepository<Customer, Long> {

    Page<Customer> findByActiveTrueAndNameStartingWith(
        String prefix,
        Pageable pageable
    );
}
~~~

This example explicitly selects two capabilities: CRUD and pagination/sorting. The interfaces and `Page`, `Pageable` types in this snippet belong to Spring Data's shared abstractions.

Even though the interface does not extend `JpaRepository`, the application can still register it as a JPA repository through the appropriate JPA repository configuration. Responsibility for creating and executing a repository is not determined solely by the interface's name in the application; it is also tied to the module and configuration managing that repository.

In real-world JPA applications, `JpaRepository` is a common choice when JPA-specific operations are also needed. That interface lives in Spring Data JPA and builds on the shared abstractions.

### 4.3. Call from the business layer

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class CustomerLookupService {

    private final CustomerRepository repository;

    public CustomerLookupService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Page<Customer> findActiveCustomers(String prefix) {
        Pageable request = PageRequest.of(
            0,
            20,
            Sort.by("name").ascending()
                .and(Sort.by("id").ascending())
        );

        return repository.findByActiveTrueAndNameStartingWith(
            prefix,
            request
        );
    }
}
~~~

Assuming the repository is properly registered, the processing flow can be understood as follows:

1. Spring manages a repository proxy and injects it into the service.
2. The proxy intercepts the method call and routes it to the appropriate handler, such as a query derived from the method name.
3. Shared infrastructure and the JPA module use the method name, parameters, return type, and mapping to prepare the query.
4. The JPA module works with `EntityManager`; the JPA provider performs the database interaction.
5. The result is returned according to the `Page<Customer>` contract.

Commons participates through its contracts and infrastructure components. Commons does not itself translate all queries of all modules into SQL.

### 4.4. Setting realistic expectations for `save`

With the same repository above, the application can call:

~~~java
Customer saved = repository.save(new Customer("An", true));
~~~

The name `save` is part of the shared contract. It does not guarantee that every module uses the same command, the same new-entity detection mechanism, or the same timing for flushing changes to the data store.

With JPA, behavior also involves entity state, the persistence context, and transactions. With another data store, the saving mechanism may differ. Callers should use the object returned by `save` when they need the post-save state, rather than assuming the returned object is always the exact same instance as the input.

## 5. What can be reused when changing data stores?

Suppose a team migrates a feature from JPA to MongoDB. Learners can continue applying knowledge about repositories, pagination parameters, sorting, and result representations. However, the migration still requires addressing mapping, queries, and storage characteristics.

| Topic | Knowledge that can be reused | Parts that must be re-evaluated |
| --- | --- | --- |
| `Repository<T, ID>` | How domain and identifier types are expressed in repository contracts. | Identifier type, generation, and representation in the new store. |
| CRUD | General business intent of saving, finding, and deleting. | New-object detection, updates, conflict handling, and consistency level. |
| Derived queries | How to read method names by properties and conditions. | Supported keywords, mapping, and actual query semantics. |
| `Pageable` and `Sort` | How to pass pagination and sorting requests. | Execution capability, indexes, pagination cost, and result stability. |
| Projections | How to describe the subset of data to receive. | Supported projection types and level of query optimization. |
| Query by Example | How to construct probe objects and matchers. | Matching operators, data types, and limitations of the target module. |
| Auditing | Meaning of metadata about actor and timestamps. | How to enable it and which write paths actually go through auditing. |
| Repository fragments | How to split and compose custom behavior. | Data-access APIs used inside the implementation. |

For example, keeping the `findByActiveTrueAndNameStartingWith` method may preserve query intent at the application layer. That alone does not prove you can keep the same domain class, ID type, indexing strategy, transactions, and every query behavior unchanged.

**Reusability lies primarily in the programming model and shared contracts; behavioral equivalence must be verified for each storage technology.**

## 6. Commons in applications using multiple storage modules

An application can use multiple Spring Data modules simultaneously. In that case, the system needs to determine which repository belongs to which module.

If every repository only extends generic interfaces, inheritance signals alone may not be distinct enough to classify them. Infrastructure may need to rely additionally on module-specific interfaces, mapping annotations on domain classes, and repository configuration scopes.

Useful design decisions include:

- Placing each technology's repositories in clear package scopes.
- Configuring repository scanning boundaries so each module manages its own set of repositories.
- Using mapping appropriate for each data store.
- Understanding the implications if a single domain type carries mapping markers from multiple modules.

Commons provides the foundation to identify and construct repositories, but it does not guess the intended data store when application configuration is ambiguous.

Sharing abstractions also does not mean sharing a persistence context or having a built-in atomic transaction across all data stores. Cross-technology transactions must be designed and configured according to the actual capabilities of the components involved.

## 7. Dependencies: why adding Commons alone is usually not enough

In a Spring Boot application using JPA, the starting point is normally the corresponding starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
</dependency>
~~~

The starter brings in the dependencies needed for JPA integration, in which Commons appears through Spring Data's dependency graph. The application still needs a driver and database configuration suited to its runtime environment.

If you only add `spring-data-commons`, code can reference `Repository`, `Pageable`, or `Sort`, but that does not provide a repository implementation capable of accessing any database. The integration module, configuration, and required connection components are still missing.

When using Spring Boot, let Boot's compatible dependency management control versions across the Spring Data suite, unless the project intentionally overrides them after evaluation. Manually mixing incompatible versions of Commons and a storage module can cause failures even when source code uses familiar interface names.

If not using Boot, the project must organize compatible dependencies and configuration itself; Commons' foundational role remains the same.

## 8. Classifying issues by layer of responsibility

Understanding the role of Commons helps narrow down root causes instead of blaming everything on "the repository."

| Situation | First area to inspect |
| --- | --- |
| Repository interface exists, but bean cannot be injected. | Storage module, repository enablement mechanism, scan scope, and application configuration. |
| Method name references a non-existent property. | Domain model, property path, and method parsing rules. |
| Method uses an operator not supported by the data store. | Query capabilities of the specific module and data store. |
| Fetching `Page` is slow on large datasets. | Data query, count query if any, indexes, pagination approach, and whether total counts are truly needed. |
| Auditing metadata is not updated. | Module auditing configuration and whether the write path passes through the auditing mechanism. |
| `save` has not produced visible changes elsewhere. | Transactions, write/flush timing, object state, and data store consistency level. |
| Multiple modules detect the same repository. | Extended interfaces, domain mapping, and each module's configuration scope. |

This table is a diagnostic guide. To pinpoint the actual bug, you still need to read error messages and inspect the specific application's configuration.

## 9. Misconceptions to avoid

### "Commons is a shared database for Spring Data"

Commons is a foundational library, not a database management system, driver, or storage engine.

### "Writing an interface means it works with every data store"

An interface expresses a contract. For a repository to work, an appropriate module and valid configuration are required; declared methods must also fall within supported capabilities or have custom implementations.

### "Identical method names mean identical behavior and performance"

Data stores differ in models, operators, indexes, and execution mechanisms. Method-name similarity does not guarantee equivalent semantics or cost in every case.

### "Using shared abstractions removes the need to understand the underlying technology"

Abstractions reduce boilerplate and provide a consistent programming model. Decisions about mapping, transactions, queries, indexes, and performance still require knowledge of the storage technology.

### "Commons guarantees every repository has full CRUD, paging, and reactive support"

Capabilities are represented by distinct contracts. A repository must select the appropriate contracts, and the storage module must actually support them.

## 10. Practice exercise

A team builds a customer search screen with these requirements:

- Filter active customers by name prefix.
- Display 20 customers at a time.
- Sort by name, using ID as a secondary tie-breaker.
- Potentially implement the feature using JPA or a module supporting MongoDB.

Classify the following decisions before choosing a technology:

| Decision | Which part does it belong to? |
| --- | --- |
| Using `Pageable` to pass page size and sort order. | Shared abstraction from Commons. |
| Using `Page` when total result count is needed or considering `Slice` when only checking if more data exists. | Shared result contract, aligned with UI requirements. |
| Choosing table-and-relationship mapping versus document mapping. | Storage model and specific module. |
| Determining whether the query is supported and which indexes are needed. | Execution capabilities of the module and data store. |
| Implementing a repository fragment for specialized search logic. | Shared extension mechanism; data-access code depends on the technology. |
| Enabling creator and last-modified timestamp metadata. | Shared auditing infrastructure combined with the chosen module's integration mechanism. |
| Deciding consistency guarantees under concurrent writes and reads. | Transaction design and storage system characteristics. |

A sound approach is to start from the business contract, use shared abstractions to express requirements, and then verify the target module's capabilities before finalizing the implementation. Whenever you look at a Spring Data API, always identify both the shared contract and the component responsible for executing it against the data store.

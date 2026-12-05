# What Is Spring Data Commons and Why Do Spring Data Modules Need It?

When using Spring Data JPA to access a relational database or Spring Data MongoDB to work with documents, you often encounter familiar names such as `Repository`, `CrudRepository`, `Pageable`, and `Sort`. These APIs belong to a shared foundation: **Spring Data Commons**.

Spring Data Commons provides shared abstractions and infrastructure for the Spring Data ecosystem. Store-specific modules build on that foundation to provide repositories and data-access features tailored to their underlying technology.

This lesson belongs to the **Overview** chapter of the **SPRING_DATA_COMMONS** module. After this lesson, you should be able to explain what problem Commons solves, distinguish it from a store-specific module, and identify the responsibility of each layer when a repository is invoked.

## 1. The problem: multiple data stores, many repetitive programming needs

Suppose an e-commerce system stores orders in a relational database and a search catalog in a document store. The storage model, query language, and transactional capabilities of the two systems differ. Even so, application code commonly shares similar needs:

- Declaring a domain object and its identifier type.
- Saving, finding by identifier, checking existence, and deleting data.
- Expressing queries from model property names.
- Passing pagination and sorting requests.
- Retrieving only part of the data via projections.
- Recording who created or modified an item and when.
- Reusing certain repository behaviors or ways of reading metadata.

If each module built all of these mechanisms independently, the ecosystem would end up with many similar-looking yet incompatible APIs. Learners would have to relearn how to describe pages, declare repositories, and represent results whenever they switched technologies. The Spring Data engineering team would also have to maintain duplicated infrastructure across modules.

Commons extracts the concepts that can be shared into a common foundation. Each module remains responsible for translating those concepts into actual operations for its data store.

> Commons unifies how data-access needs are expressed. The ability to fulfill those needs still depends on the module and data store being used.

## 2. Where does Spring Data Commons fit in the ecosystem?

It is important to distinguish three concepts:

| Concept | Role | Example |
| --- | --- | --- |
| Spring Data | Umbrella family of projects providing data-access approaches across technologies | Spring Data JPA, Spring Data MongoDB |
| Spring Data Commons | Library containing shared abstractions and infrastructure | Repository, pagination, sorting, metadata |
| Store-specific module | Integrates the abstractions with a specific technology | JPA repository uses JPA; MongoDB repository uses MongoDB |

The typical artifact for Commons is `org.springframework.data:spring-data-commons`. It is a Java library; by itself, it is neither a database server nor an in-memory data store.

Commons does not provide drivers to connect to every database. Nor does it implement JPA itself, replace a JPA provider such as Hibernate, or translate every query into SQL on its own.

In a JPA application, you can visualize the layers of responsibility as follows:

```mermaid
flowchart TD
    A["Business code"] --> B["Application repository interface"]
    B --> C["Proxy and repository infrastructure"]
    D["Spring Data Commons: contract, metadata, query parsing"] -.-> C
    E["Spring Data JPA: JPA integration and repository execution"] -.-> C
    C --> F["JPA provider and driver"]
    F --> G["Relational database"]
```

This is a conceptual responsibility diagram. Commons and the store-specific module collaborate within the same infrastructure; you should not assume that every call passes through two independent services in a fixed sequence.

With MongoDB, the JPA integration layer is replaced by Spring Data MongoDB and the corresponding MongoDB access technology. The repository, pagination, and sorting concepts may still feel familiar, but the mapping and execution behavior change.

## 3. Which components typically come from Commons?

| Component | Meaning | Limitation to remember |
| --- | --- | --- |
| `Repository<T, ID>` | Marker interface describing the domain type and identifier type | This interface itself declares no CRUD methods |
| `CrudRepository<T, ID>` | Contract for common CRUD operations | How saving, deleting, and state management work is decided by the specific module |
| `PagingAndSortingRepository<T, ID>` | Contract accepting pagination and sorting requests | Do not assume every version extends CRUD |
| `Pageable`, `PageRequest`, `Sort` | Describe page requests and result ordering | Do not contain SQL, indexes, or execution plans |
| `Page<T>`, `Slice<T>` | Represent results as a page or a slice of data | They provide different levels of information |
| Derived query infrastructure | Parses method names into condition structures | Supported keywords and execution capabilities depend on the module |
| Projection infrastructure | Supports describing views containing only part of the data | Query optimization capability depends on the projection form and module |
| `Example<T>`, `ExampleMatcher` | Describe queries using an example object | Not every query condition can be expressed this way |
| Auditing infrastructure | Describes creator, modifier, and timestamp information | Must be enabled and integrated with the module's persistence lifecycle |
| Mapping and repository metadata | Reads and describes domain types, properties, and repository structure | Actual mapping rules still have store-specific parts |

Modern API lines also include variants such as `ListCrudRepository` to return `List` on certain methods. Check the interface you actually extend when you need a specific contract, rather than inferring the entire behavior solely from the repository name.

Most developers start with the public abstractions. Infrastructure components such as the repository factory, metadata, and query-name parsing become more important when extending or diagnosing behavior.

## 4. Example: a familiar repository contract

Suppose the application has a `Product` domain object with these properties:

| Property | Java Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Product identifier |
| `name` | `String` | Product name |
| `price` | `BigDecimal` | Selling price |
| `active` | `boolean` | Whether the product is currently listed for sale |

The following example illustrates a repository **contract**. It assumes `Product` already has valid mapping and the application has configured a Spring Data module that supports this query. Simply adding Commons and declaring the interface is not enough to run the application.

```java
import java.math.BigDecimal;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository extends CrudRepository<Product, Long> {

    Page<Product> findByActiveTrueAndPriceLessThanEqual(
        BigDecimal maxPrice,
        Pageable pageable
    );
}
```

This interface expresses two groups of behavior:

1. `CrudRepository<Product, Long>` provides the CRUD contract for `Product`, such as `save`, `findById`, and `deleteById`.
2. The application-declared method expresses a condition filtering active products whose price does not exceed a limit and returning paged results.

The method name can be read as:

| Name segment | Intended meaning |
| --- | --- |
| `findBy` | Begins the query condition section |
| `ActiveTrue` | Property `active` is true |
| `And` | Combines two conditions with logical AND |
| `PriceLessThanEqual` | Property `price` is less than or equal to the price parameter |

Commons provides the infrastructure to parse that structure. The specific module checks whether the condition is supported and builds the corresponding query. There is no generic SQL string embedded inside this interface.

In a business method with `productRepository` injected, the call might look like:

```java
import java.math.BigDecimal;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

// This code resides inside a business method body.
Pageable request = PageRequest.of(
    0,
    20,
    Sort.by("price").ascending()
        .and(Sort.by("id").ascending())
);

Page<Product> result = productRepository
    .findByActiveTrueAndPriceLessThanEqual(
        new BigDecimal("500000"),
        request
    );
```

Here:

- Page number `0` denotes the first page by `PageRequest` convention.
- The page size is 20 elements.
- Results are sorted ascending by price, then by identifier.
- `price` and `id` are Java model property names in this contract; do not replace them with database column names on your own.
- The additional sort key helps establish a deterministic order when multiple products share the same price. It does not create a consistent snapshot if data changes between page fetches.

The API passes the pagination request to the module; index quality, query cost, and consistency guarantees remain concerns to handle at the storage layer.

## 5. Who actually executes repository methods?

A common question is: "I only wrote an interface, so who writes the implementation?"

In a properly configured Spring Data application, the repository infrastructure creates an implementation/proxy object and registers it as a bean. The proxy knows how to route calls to the appropriate implementation.

In the JPA example, the process can be understood in these steps:

1. **Repository discovery:** the module's configuration scans for and identifies interfaces within its managed scope.
2. **Metadata reading:** determines the domain type `Product`, identifier type `Long`, methods, and related mapping information.
3. **Method classification:** distinguishes CRUD methods, query methods, default methods, and custom behaviors.
4. **Execution path preparation:** uses the appropriate CRUD implementation, query creation mechanism, or repository fragment.
5. **Execution on the data store:** the module delegates the operation to the underlying data-access technology.
6. **Result adaptation:** returns the result shape declared by the contract, such as `Optional<Product>` or `Page<Product>`.

When a method is parsed and validated can depend on repository initialization configuration. You should not rely on the assumption that every error must surface at the exact same startup moment.

Commons contributes the shared mechanisms in this pipeline. The JPA, MongoDB, or other module supplies the factory, concrete execution, and store-specific integration. **Commons on its own cannot produce a repository capable of saving data to any store.**

## 6. Why do Spring Data modules need a shared foundation?

### 6.1. Reducing infrastructure that must be rebuilt

Inspecting a repository interface, managing metadata, recognizing query methods, or representing a page of data are tasks that can be shared to a large extent.

Extracting them into Commons lets individual modules focus on what is tied to their storage technology: mapping, query generation, execution, data conversion, and lifecycle integration.

This does not mean every module uses every feature in Commons. A module can only expose the parts that fit its model and capabilities.

### 6.2. Building reusable knowledge

Once you understand `Pageable`, you do not have to learn an entirely new page representation just because you switch from one Spring Data module to another that supports pagination.

Similarly, understanding generics `<T, ID>`, derived queries, projections, and repository fragments helps you read across projects faster. The additional knowledge you need to learn is how those abstractions apply to a specific data store.

### 6.3. Enabling improvements at the shared layer

A shared mechanism maintained in Commons can serve many modules. This promotes API consistency and reduces the need for each module to solve the same problem again.

Modules still need mutually compatible versions. A shared API does not make mixing arbitrary Spring Data versions safe.

### 6.4. Providing structured extension points

Applications can organize base repositories, add behavior via fragments, or customize infrastructure at a deeper level. These extension mechanisms rely on a shared repository and metadata model rather than having to be redesigned from scratch when adding a new module.

The primary benefit is reusing structure and contracts where appropriate. Reusing a concrete implementation still requires considering the data-access technology that the implementation depends on.

## 7. A shared API does not erase differences between data stores

Compare two repository directions:

```java
import org.springframework.data.jpa.repository.JpaRepository;

// Product here is an entity already mapped for JPA.
public interface JpaProductRepository
        extends JpaRepository<Product, Long> {
}
```

```java
import org.springframework.data.mongodb.repository.MongoRepository;

// ProductDocument here is mapped for MongoDB,
// with a String identifier type in this example.
public interface MongoProductRepository
        extends MongoRepository<ProductDocument, String> {
}
```

These snippets illustrate two separate integration directions; they do not require a single domain object to use both mapping models simultaneously.

Both repositories may provide familiar operations, but you need to examine the following differences:

| Aspect | What Commons unifies | What must be evaluated per module and data store |
| --- | --- | --- |
| Domain and identifier types | Generic repository representation | ID mapping, ID generation, and new-entity detection |
| CRUD | Common method names and contracts | Saving, updating, state management, and atomicity |
| Derived queries | Method-name parsing structure | Supported keywords, translation, and query limits |
| Pagination, sorting | Parameter types and result shapes | Count cost, offsets, indexes, and operational limits |
| Projections | How data views are declared | Field retrieval, conversion, and returned-data optimization |
| Mapping | Infrastructure for describing models and properties | Annotations, relationships, nested documents, type conversion |
| Transactions | No single guarantee from `Repository` alone | Transaction manager, configuration, and transaction scope |
| Concurrency | Not solved automatically by a shared contract | Locking, versioning, and actual consistency guarantees |

For example, a `save` operation in JPA is tied to the entity lifecycle and persistence context. Saving a document in MongoDB follows a different mechanism. Having the same method name is not enough to infer the number of statements, when data is flushed, or how related objects are handled.

Therefore, replacing `JpaRepository` with `MongoRepository` is not a complete database migration strategy. You still need to review your data model, queries, constraints, transactions, and performance.

## 8. Preview of the abstractions covered in this module

### 8.1. Repository, CRUD, and repository extension

`Repository<T, ID>` is the starting point for describing a repository. `CrudRepository<T, ID>` adds CRUD contracts. Store-specific interfaces such as `JpaRepository` add or combine capabilities suited to that module.

Do not assume every interface with "repository" in its name provides every operation. For instance, in modern API lines, pagination/sorting contracts and CRUD contracts may need to be extended separately if you use the generic interfaces directly.

When creating an intermediate interface shared across multiple repositories, `@NoRepositoryBean` indicates that the infrastructure should not instantiate a repository bean directly from that base interface:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

This is only an example of organizing contracts. When adding custom methods, you still need a valid execution path: a supported derived query, an appropriate query declaration, a default method, or a corresponding implementation/fragment. Simply adding a method signature does not make the system automatically understand arbitrary business logic.

### 8.2. Derived queries

Derived queries use method naming conventions to describe conditions. They fit well when conditions are straightforward and the method name remains readable.

Method names depend on domain properties. Renaming a property can invalidate a query even if the Java method still compiles. When a query involves many logical branches or store-specific features, consider another query mechanism provided by the module.

### 8.3. Pagination and sorting

`Pageable` describes a page request. `Sort` describes ordering. `Page<T>` typically serves UIs that need total element counts and total page counts; obtaining these totals can require a count query depending on execution and optimizations.

`Slice<T>` fits when you only need the current slice's data and whether a next slice exists. Do not assume switching to `Slice` solves every performance issue; data retrieval and indexing still need evaluation.

### 8.4. Projections

Projections represent a data view—for example, a product list containing only names and prices. This allows contracts to reflect the application's read needs.

Some projection forms and modules can optimize which data is queried. However, looking at a projection return type alone is not enough to conclude that the data store always reads only those few fields or avoids loading other objects.

### 8.5. Query by Example

Query by Example expresses conditions from an example object, typically combining `Example` and `ExampleMatcher`. It can fit search forms with many optional fields.

You must control how `null` values, ignored properties, and default values are handled. A primitive field such as `boolean` has no `null` state; its default value can unintentionally participate in conditions if not handled properly.

QBE does not replace every complex query. Support level, matching operators, and execution behavior must be checked in the module you use.

### 8.6. Auditing and metadata

Auditing focuses on details such as creation/modification timestamps and the acting principal. Commons provides abstractions such as `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, `@LastModifiedBy`, and `AuditorAware`.

Annotations only express intent. For data to be populated, the application must enable auditing for the module, have appropriate lifecycle integration, and supply a source to resolve the current user if actor tracking is needed. Auditing also does not automatically maintain a complete history of every object version.

Metadata helps the infrastructure understand which domain type a repository manages, what its identifier is, and how properties are organized. Metadata APIs are particularly useful when writing tooling or extending the framework; ordinary business code usually only needs the repository contract.

## 9. What does an application need besides Commons?

An application storing data typically needs the following components:

1. **An appropriate module:** such as Spring Data JPA or Spring Data MongoDB.
2. **Underlying data-access technology:** the corresponding JPA provider, driver, or client.
3. **Connection configuration:** address, credentials, and required options.
4. **Model mapping:** appropriate for the storage technology.
5. **Repository configuration:** enabling and scoping repositories to the right module.
6. **Additional configurations when using corresponding features:** such as transactions or auditing.

In a Spring Boot application, the starter for a storage technology typically pulls in Commons as a transitive dependency and provides auto-configuration when conditions are met. This explains why you can use Commons classes without declaring the dependency directly.

If you use dependency management or a BOM, let that mechanism manage compatible version sets. Manually forcing a separate Commons version requires justification and compatibility checks with the other modules.

When multiple repository modules are present together, keep packages, repository types, and mappings clearly organized so it is unambiguous which repository belongs to which module. An interface extending only generic `CrudRepository` may not give the infrastructure enough information to distinguish modules in all multi-module scenarios.

## 10. Misconceptions to avoid

| Misconception | Accurate understanding |
| --- | --- |
| "Commons is a shared database." | Commons provides an abstraction and infrastructure library. Data resides in the store chosen by the application. |
| "To have `CrudRepository`, you only need to add Commons." | A specific module and proper configuration are needed to get an executable repository. |
| "`Repository` already has all CRUD methods." | `Repository` is a marker interface; choose a contract that declares the methods you want. |
| "Any method name can be turned into a query." | Names must match valid properties, structure, and capabilities supported by the module. |
| "A shared API means identical semantics and performance." | Mapping, transactions, queries, and execution costs still differ by data store. |
| "`Page` is just a `List` with a page number." | `Page` also supplies total counts; obtaining those totals can incur extra cost. |
| "Using projections always guarantees querying fewer columns." | Optimization depends on the projection type and executing module. |
| "Adding auditing annotations makes everything run automatically." | Proper auditing configuration and integration are required; an actor provider is needed if tracking principals. |
| "Commons turns synchronous repositories into reactive ones." | Reactive repositories have separate contracts and integration requirements; they do not emerge automatically from a synchronous interface. |

## 11. Self-check scenario

A development team creates the following interface and only adds the `spring-data-commons` dependency:

```java
import org.springframework.data.repository.CrudRepository;

public interface OrderRepository
        extends CrudRepository<Order, Long> {
}
```

The team expects Spring to automatically know how to save `Order` to a database.

**What is missing?**

The contract describes the domain type and desired operations, but it does not specify an actual data-access mechanism. The team needs to choose a module, configure the data store, map `Order`, and enable the appropriate repository infrastructure. Regular component scanning does not replace those steps.

Next, the team wants to migrate from a relational database to MongoDB and keep all behavior unchanged because "both are Spring Data."

**What can be reused and what must be reviewed?**

Knowledge of repositories, identifiers, pagination, sorting, and many query conventions can be reused. Application contracts that are sufficiently independent may also remain suitable. However, the team must review mapping, identifier types, data structure, supported query conditions, transactions, and performance requirements before claiming equivalent behavior.

You have mastered this lesson when you can answer three questions:

1. **What does Commons provide?** Shared abstractions and infrastructure across Spring Data modules.
2. **Who turns a contract into storage operations?** The store-specific module working with Commons infrastructure and the underlying data-access technology.
3. **Why learn both Commons and the module in use?** Commons explains the common model; the specific module determines capabilities, mapping rules, and actual runtime behavior.

## 12. Key takeaways

Spring Data Commons is the foundation that lets Spring Data modules share a repository model along with abstractions such as CRUD, derived queries, pagination, sorting, projections, QBE, and auditing. It reduces duplicated infrastructure and builds knowledge applicable across technologies.

Whenever you use a shared API, always distinguish **what the contract is requesting** from **how the module and data store execute that request**. Making this distinction is the basis for extending repositories properly, inspecting metadata when needed, and applying each data store's capabilities accurately.

# The Role of RepositoryFactorySupport and Store-Specific Factories

## Lesson Objectives

When a service injects a repository interface, the injected object is typically a proxy created by the Spring Data infrastructure. That proxy can route a CRUD call to the base implementation, route a query method to the query mechanism, or invoke a custom fragment composed into the repository.

Spring Data Commons provides `RepositoryFactorySupport` as the shared foundation for this process. Store-specific factories, such as `JpaRepositoryFactory` and `MongoRepositoryFactory`, add knowledge of mapping, repository implementations, and query execution for each storage technology.

This lesson belongs to the **Proxies and Components** chapter of the SPRING_DATA_COMMONS module. After this lesson, you will be able to:

- Place RepositoryFactorySupport accurately within the repository creation lifecycle.
- Distinguish repository creation factories from FactoryBean and store resource factories.
- Trace call groups from the interface through the proxy to the executing component.
- Explain what is shared by Commons and what is specific to JPA or MongoDB.
- Choose the right extension point instead of writing a custom factory for every customization need.

## 1. From an Interface to a Callable Object

Suppose the application has:

~~~java
public interface BookRepository
        extends CrudRepository<Book, Long> {
}
~~~

Java only knows this as an interface with inherited contracts. The declaration itself contains no implementation of save or findById.

In a properly configured Spring Data application, the repository infrastructure will:

1. Read the interface metadata.
2. Combine the repository configuration with the storage module's infrastructure.
3. Prepare the base implementation, query methods, and required extensions.
4. Create a proxy implementing the interface used by callers.
5. Provide that object via a repository bean in the container.

There is no need to generate a separate Java implementation file in the application source code to implement each CRUD method.

However, "not writing an implementation yourself" does not mean there is no implementation. Behind the proxy are executable objects provided by the module, and possibly additional implementations written by the application.

## 2. Where Does RepositoryFactorySupport Fit?

The class `org.springframework.data.repository.core.support.RepositoryFactorySupport` belongs to Spring Data Commons. It is the abstract foundation for repository creation factories.

You can picture it as:

~~~mermaid
flowchart TD
    A["Repository interface and configuration"] --> B["Store-specific factory"]
    C["Commons RepositoryFactorySupport"] -.-> B
    B --> D["Metadata and repository components"]
    D --> E["Proxy implementing the interface"]
    E --> F["Base implementation"]
    E --> G["RepositoryQuery"]
    E --> H["Custom fragment"]
    E --> I["Interface default method"]
~~~

A store-specific factory uses the common machinery of RepositoryFactorySupport and supplies decisions tied to the storage technology.

Examples:

| Factory | Module | Related execution infrastructure |
| --- | --- | --- |
| JpaRepositoryFactory | Spring Data JPA | EntityManager and JPA mapping. |
| MongoRepositoryFactory | Spring Data MongoDB | MongoOperations/MongoTemplate and MongoDB mapping. |

RepositoryFactorySupport is not a datasource, a driver, or an engine that automatically translates every query into SQL. It orchestrates building the repository and its call-handling components.

## 3. Distinguishing Similarly Named Components

| Component | Role |
| --- | --- |
| RepositoryFactorySupport | Shared foundation for factories to build repository proxies and coordinate repository components. |
| JpaRepositoryFactory | Concrete factory that creates repositories using the JPA mechanism. |
| MongoRepositoryFactory | Concrete factory that creates repositories using the MongoDB mechanism. |
| RepositoryFactoryBeanSupport | Infrastructure integrating a repository factory with Spring's bean lifecycle. |
| JpaRepositoryFactoryBean or MongoRepositoryFactoryBean | Module FactoryBean that receives configuration and required infrastructure to provide a repository bean. |
| EntityManagerFactory | JPA resource factory providing EntityManager instances for a persistence unit. |
| MongoDatabaseFactory | Infrastructure providing the database and supporting MongoDB resources/sessions. |

These differences directly affect configuration:

- Choosing a different EntityManagerFactory changes the persistence infrastructure for JPA repositories.
- Choosing a different repository factory bean changes how the infrastructure creates repositories.
- The two changes are neither equivalent nor interchangeable.

In a typical configuration, JpaRepositoryFactoryBean acts as the bridge to create and configure JpaRepositoryFactory. Similarly, MongoRepositoryFactoryBean integrates MongoRepositoryFactory with the module's dependencies.

Applications typically interact with the repository interface. Factories and FactoryBeans are infrastructure components, not objects that a business service should instantiate on every query.

## 4. Shared Responsibilities of RepositoryFactorySupport

### 4.1. Reading Repository Metadata

The factory needs to know which domain type the interface manages, what ID type it uses, and what methods it declares.

Metadata can come from the Repository inheritance hierarchy or from appropriate declarations such as @RepositoryDefinition.

Two commonly encountered abstractions:

| Metadata | General contents |
| --- | --- |
| RepositoryMetadata | Repository interface information, domain type, ID type, and related characteristics. |
| RepositoryInformation | Extended information used for method analysis, the base implementation, and repository handling. |

For example, with BookRepository managing Book and Long, metadata helps the infrastructure place methods in the proper domain context. Metadata does not itself decide whether Book is a table or a document; the module and mapping supply that.

### 4.2. Coordinating Base Implementation and Composition

A repository can consist of:

- A base implementation provided by the module.
- Custom fragments.
- Query methods requiring a query execution mechanism.
- Default methods that already have Java bodies.

RepositoryFactorySupport provides the infrastructure to coordinate these parts, rather than requiring every module to rebuild the entire composition model.

Abstractions such as RepositoryComposition and repository fragments represent behavioral pieces composed into the repository. Finding and registering custom implementations in an application also involves repository configuration and bean creation.

Do not treat the shared factory as a full-package scanner that guesses every implementation class on its own.

### 4.3. Creating the Proxy and Interception Infrastructure

The proxy is the object callers see through the repository interface. It can be outfitted with interceptors or advice for related behavior groups.

For instance, the infrastructure may include components for query handling, executing methods in the composition, invoking default methods, and additional processing registered by the module or configuration.

You do not need to memorize a fixed interceptor order to use a repository. Internal order and details can vary across versions, modules, and applied customizations.

What matters is that the proxy coordinates the call, while the final behavior is supplied by the appropriate component.

### 4.4. Supporting Extension Points

The shared factory exposes extension points for modules or configurations to participate in building the repository.

Key concepts to recognize include:

- Choosing the repository base class.
- Creating or obtaining the base implementation instance.
- Providing the query lookup strategy.
- Adding post-processing after proxy configuration or observing query creation.
- Combining provided fragments.

Specific protected APIs and hooks must be checked against the exact Spring Data version in use when actually writing an extension. Understanding their responsibilities is more useful than copying a subclass verbatim based on an internal signature from another version line.

## 5. What Do Store-Specific Factories Add?

### 5.1. Base Implementation

For typical JPA repositories, the base implementation is usually `SimpleJpaRepository`. For typical imperative MongoDB repositories, the base implementation is usually `SimpleMongoRepository`.

They are not the same implementation under two different names.

| Aspect | JPA | MongoDB |
| --- | --- | --- |
| Domain object | Entity according to JPA mapping. | Document according to MongoDB mapping. |
| Execution API | EntityManager. | MongoOperations/MongoTemplate. |
| Common base CRUD implementation | SimpleJpaRepository. | SimpleMongoRepository. |
| Query representation and execution | Per JPA and provider mechanisms. | Per MongoDB query mechanisms and driver. |

The module's factory selects and builds the implementation matching the repository metadata and provided infrastructure.

### 5.2. Entity and Identifier Information

A module needs to know how to read IDs, detect new objects, and use mapping metadata.

For example, the JPA factory uses entity information appropriate for JPA. The MongoDB factory uses domain information per MongoDB mapping.

Commons has abstractions that support this, but it does not enforce a single new-entity detection rule across every module.

Therefore, two repositories both exposing save do not guarantee the same underlying persist, merge, or document update mechanism.

### 5.3. Creating Store-Appropriate Queries

The module provides the strategy to turn a query method into an executable query object.

Commons can parse the method-name structure and model parameters, return types, or shared metadata. However, translating criteria into a query for a specific technology is the module's responsibility.

A parseable method name does not prove the store supports every operator or every combination of conditions.

### 5.4. Binding to the Right Infrastructure

JpaRepositoryFactory requires an appropriate EntityManager. MongoRepositoryFactory requires an appropriate MongoOperations.

A factory of the right module receiving infrastructure from the wrong source can still produce a repository that accesses unintended data, or fail when mapping and data source do not match.

The factory does not re-select a datasource or database per method name on each call.

## 6. Lifecycle in a Typically Configured Spring Application

Repository creation can be broken down into stages:

~~~text
Module Boot configuration or Enable annotation
    -> discover candidate repository interfaces
    -> register appropriate bean definition / factory bean
    -> supply infrastructure and configuration to the module factory
    -> read repository metadata
    -> prepare composition, base implementation, and queries
    -> create repository proxy
    -> inject bean into consumer components
~~~

This is a conceptual model, not an exhaustive trace for every version.

### 6.1. Scanning Is Not the Factory's Only Job

Repository scanning identifies candidates and registration configuration. The factory receives that information to build the corresponding repository.

If an interface lies outside the scan scope, do not look for the error solely inside RepositoryFactorySupport. The process may never have reached creating a factory for that interface.

Likewise, @NoRepositoryBean is used to exclude base interfaces from repository bean creation during normal discovery. It does not choose a store implementation on behalf of the factory.

### 6.2. Creation Time Can Be Deferred

Lazy initialization or a module's bootstrap mode can defer parts of repository creation or verification until later.

As a result:

- Not every query error is guaranteed to appear at the same startup moment.
- Having a proxy object injected does not guarantee every query path has been exercised.
- When the repository is used for the first time, deferred checks can still surface errors.

Preparing a query and executing the query to read or write data are also two distinct phases.

## 7. Example of a Repository with Four Behavior Groups

This section uses JPA to illustrate the call paths. It assumes the application already has the JPA module, datasource, mapping, and an appropriate repository scan scope.

### 7.1. Domain Book

File `domain/Book.java`:

~~~java
package com.example.library.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "library_book")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String title;

    private boolean available;

    protected Book() {
    }

    public Book(String title, boolean available) {
        this.title = title;
        this.available = available;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public boolean isAvailable() {
        return available;
    }
}
~~~

### 7.2. Application Fragment

File `repository/BookTextOperations.java`:

~~~java
package com.example.library.repository;

public interface BookTextOperations {

    String normalizeTitle(String value);
}
~~~

File `repository/BookTextOperationsImpl.java`:

~~~java
package com.example.library.repository;

public class BookTextOperationsImpl
        implements BookTextOperations {

    @Override
    public String normalizeTitle(String value) {
        if (value == null) {
            throw new IllegalArgumentException(
                "Title must not be null"
            );
        }

        return value.trim();
    }
}
~~~

The implementation provides concrete Java behavior. The factory does not infer a title normalization algorithm from the method name.

A class name with the Impl suffix is the default convention commonly used to discover fragment implementations. The implementation must be placed within the appropriate discovery scope and follow the convention selected by the project's configuration.

### 7.3. Repository Interface

File `repository/BookRepository.java`:

~~~java
package com.example.library.repository;

import com.example.library.domain.Book;
import java.util.List;
import java.util.Optional;
import org.springframework.data.repository.CrudRepository;

public interface BookRepository
        extends CrudRepository<Book, Long>,
                BookTextOperations {

    List<Book> findByAvailableTrueOrderByTitleAsc();

    default Optional<Book> findAvailableById(Long id) {
        return findById(id).filter(Book::isAvailable);
    }
}
~~~

The four call groups can be read as follows:

| Method | Behavior source |
| --- | --- |
| save, findById, and inherited CRUD methods | JPA base implementation in a typical configuration. |
| findByAvailableTrueOrderByTitleAsc | Query method created and executed by the JPA mechanism. |
| normalizeTitle | BookTextOperationsImpl fragment implementation. |
| findAvailableById | Default method with a Java body on the interface. |

This table is a classification of responsibilities, not a hardcoded if/else chain inside the proxy.

The default method contains Java logic and delegates to findById. The infrastructure does not need to derive a query from the name of that already-implemented default method.

A properly composed custom fragment can also supply behavior for methods matching the base contract under composition rules. If you intend to override behavior, you must preserve the exact signature and understand the impact on the repository contract, rather than just adding a similarly named method.

### 7.4. Observing from the Caller Side

~~~java
Book saved = repository.save(
    new Book("Spring Data Commons", true)
);

List<Book> availableBooks =
    repository.findByAvailableTrueOrderByTitleAsc();

String normalized =
    repository.normalizeTitle("   Spring Data Commons   ");

Optional<Book> availableBook =
    repository.findAvailableById(saved.getId());
~~~

The caller uses one interface, yet the four calls do not necessarily enter the same final implementation object.

That is why a repository should be understood as a proxy coordinating multiple components, rather than a single CRUD class that already contains every query and every application behavior.

## 8. QueryLookupStrategy and RepositoryQuery

### 8.1. From Method to Executable Query

A query method must be linked to a concrete execution mechanism. The module's factory provides the appropriate query lookup strategy to resolve that method.

The result is a form of `RepositoryQuery` or the corresponding query component in the module's infrastructure.

You can picture it as:

~~~text
Repository method and metadata
    -> query lookup or creation strategy
    -> module query object
    -> receives arguments when the method is called
    -> executes via the store's data access API
~~~

In JPA, execution goes through EntityManager and the provider. In MongoDB, it goes through MongoOperations and the corresponding driver.

### 8.2. Common Strategy Intents

| Strategy | Intent |
| --- | --- |
| CREATE | Create a query from method information per the module's capabilities. |
| USE_DECLARED_QUERY | Use a declared query; missing a matching query can cause resolution to fail. |
| CREATE_IF_NOT_FOUND | Look for a declared query first; if none exists, try creating one from the method. |

These keys belong to the shared model, while support levels and default settings must be checked per module. Do not assume every module implements every option identically.

Changing the strategy does not make a nonexistent domain property valid and does not turn an unsupported store operator into an executable query.

### 8.3. A Custom Method Without an Implementation May Be Mistaken for a Query

If BookTextOperationsImpl is not found or not provided to the composition, normalizeTitle has no behavior of its own.

The infrastructure may attempt to resolve the unimplemented method along the query path and raise a property-name or query-creation error.

In that case, the root cause may lie in fragment registration rather than query parsing itself.

Trace the question: is this method designed as a query, a default method, a base method, or a custom implementation? Then check whether the component providing the behavior is present in the configuration.

## 9. A Repository Proxy Is Not Identical to the Base Implementation

A BookRepository bean is not guaranteed to be an instance that can be cast directly to SimpleJpaRepository.

The proxy is typically seen through the repository interface. Internally it holds a target or composition along with other processing components.

Therefore:

- Inject and use BookRepository in services.
- Do not depend on the proxy class name generated at runtime.
- Do not infer which store a query uses from the proxy's class name.
- Do not cast to the base implementation to invoke a method not exposed in the API.

If the application needs additional behavior, place that behavior into the contract and use the appropriate extension mechanism.

The proxy also does not automatically give every method the same transaction, the same data-loading level, or the same performance guarantees. Those characteristics also depend on configuration, module, and executing components.

## 10. Creating a Factory Directly Differs from Using a Managed Repository Bean

To see the repository creation API, consider a minimal read interface:

~~~java
import com.example.library.domain.Book;
import java.util.Optional;
import org.springframework.data.repository.Repository;

public interface BookReadRepository
        extends Repository<Book, Long> {

    Optional<Book> findById(Long id);
}
~~~

Assuming an appropriately configured and lifecycle-managed EntityManager is available, an illustrative API snippet is:

~~~java
JpaRepositoryFactory factory =
    new JpaRepositoryFactory(entityManager);

BookReadRepository repository =
    factory.getRepository(BookReadRepository.class);
~~~

JpaRepositoryFactory is imported from `org.springframework.data.jpa.repository.support`. The example only illustrates that a factory can create a proxy from an interface; it is not the full configuration of an application.

Differences to understand when creating directly:

- You do not automatically get full scanning and bean registration as with module configuration.
- You must supply infrastructure and manage lifecycles properly.
- If the interface has fragments, you must provide an appropriate composition; having an Impl class on the classpath does not automatically guarantee a direct factory will register it.
- Proxy post-processors, transaction advice, or exception translation set up through FactoryBean and standard configuration are not identical by default.
- You must clearly understand which configurations you bypassed or took over supplying yourself.

In particular, a created proxy does not by itself guarantee that write calls have the required transaction. In a typical Spring Data JPA setup, FactoryBean infrastructure and transaction configuration participate in providing that behavior.

Business applications should generally receive configured repository beans rather than creating a new factory in each service method. Direct creation fits infrastructure or integration scenarios where the author explicitly controls the full context.

## 11. Choosing an Extension Point Based on Requirements

| Requirement | Extension point to evaluate |
| --- | --- |
| Combine a few existing read operations with simple Java logic. | Default method or service. |
| Add a group of custom behaviors to a repository. | Repository fragment. |
| Replace base behavior for a group of repositories of the same module. | Module-appropriate base implementation. |
| Change how proxies/queries are created, configured, or coordinated at the infrastructure level. | Compatible custom factory / factory bean. |

A custom factory is not a required step just to write a special query. A fragment can use EntityManager, a template, or an appropriate API without replacing the entire repository creation mechanism.

Conversely, if you genuinely replace the factory, you must uphold the contracts:

- Correct domain and ID metadata.
- Compatible base implementation.
- Module-appropriate query lookup strategy.
- Properly provided composition and custom implementations.
- Transaction infrastructure and required proxy processing remain integrated.
- Compatible dependencies and extension APIs for the project version.

Commons allows reusing the repository construction structure, yet a JPA factory does not become a MongoDB factory simply because both extend the shared foundation.

## 12. Things RepositoryFactorySupport Does Not Guarantee on Its Own

### 12.1. Does Not Auto-Configure All Connections

The factory needs the appropriate store infrastructure supplied to it. It does not guess URLs, credentials, or databases from the repository name.

### 12.2. Does Not Auto-Create Schemas and Indexes for Every Store

Creating a proxy does not mean tables, collections, or query indexes have been created. Those tasks have their own mapping, migration, and configuration mechanisms.

### 12.3. Does Not Make Every Query Portable

A method may be expressible in the shared model yet still use operators, return types, or features that another module does not support.

### 12.4. Does Not Replace the Transaction Manager

The transaction manager manages resources and transaction boundaries. The repository factory builds repositories and coordinates behavior. The two roles are related, not identical.

### 12.5. Does Not Automatically Enable All Auditing or Projections

The factory uses configured mechanisms to handle repositories. Specific features still require support and integration from the module, mapping, and application configuration.

A working CRUD repository does not by itself prove every form of projection or auditing is properly configured.

## 13. Diagnosing Errors by the Right Stage

| Symptom | Stage or component to inspect |
| --- | --- |
| No repository bean available to inject. | Scanning, registration configuration, module conditions prior to repository creation. |
| Unable to determine domain or ID. | Interface metadata and repository declaration. |
| Domain is not a store-managed type. | Mapping, entity scope, and infrastructure passed to the factory. |
| Query references a nonexistent property. | Query method, query lookup strategy, and domain metadata. |
| Custom method is reported as an invalid query. | Whether fragment implementation and composition are registered. |
| Casting proxy to implementation fails. | Application code mistakenly depending on target class instead of interface. |
| Proxy is created but write operations lack a transaction. | Repository creation method, post-processors, and transaction configuration. |
| Customizing factory causes API linkage errors. | Dependency versions, hook signatures, and module contracts. |

Do not start by replacing RepositoryFactorySupport or writing a new factory for every error.

Determine which step the call reached: registration, metadata, proxy creation, method resolution, or data access execution. Each step provides evidence for a different category of root causes.

## 14. Practice Exercises

### Exercise 1: Classify Calls

For BookRepository in this lesson, classify:

1. findById.
2. findByAvailableTrueOrderByTitleAsc.
3. normalizeTitle.
4. findAvailableById.

Point out the shared factory contribution and the component providing the final behavior for each method.

### Exercise 2: Distinguish Factory from Resource

Explain why the following three objects do not replace one another:

- JpaRepositoryFactoryBean.
- JpaRepositoryFactory.
- EntityManagerFactory.

Identify which object integrates with the bean lifecycle, which creates the repository, and which provides persistence resources.

### Exercise 3: Investigate a Missing Fragment

A repository declares normalizeTitle, yet startup fails while resolving a query with a related name.

Check implementation conventions, discovery packages, and composition before changing the query name or replacing the factory. Explain why having the fragment interface alone is not enough to generate behavior.

### Exercise 4: Evaluate Direct Creation

A service creates a JpaRepositoryFactory itself and calls getRepository on every request.

Identify the responsibilities the service is taking on: EntityManager, lifecycle, fragments, and proxy processing. Propose receiving a managed repository bean if the service has no special infrastructure needs.

RepositoryFactorySupport enables Spring Data modules to share how a repository with metadata, composition, and a proxy is built. Store-specific factories complete that model with mapping, base implementations, and queries for a concrete technology. Understanding both parts explains how an interface can work while maintaining a clear boundary between shared contracts and individual data-store capabilities.

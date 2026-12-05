# Repositories for Looking Up a Repository by Domain Type

In the **Factory and Metadata** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), a common need is finding a repository when you only know the domain class, such as `Book.class`. A metadata inventory component or a dynamically configured dispatcher may know this class without knowing the corresponding repository interface in advance.

This lesson uses `org.springframework.data.repository.support.Repositories` to address that need. The focus is on looking up repositories and reading metadata inside the Spring container; query, pagination, sorting, projection, Query by Example, and auditing capabilities still depend on the specific repository contract and storage module.

## 1. Objectives and Use Cases

After this lesson, you will be able to:

- Construct a `Repositories` instance from a Spring application context.
- Distinguish a domain-class lookup key from a repository-interface lookup key.
- Explicitly handle cases where no repository exists.
- Retrieve a repository as an object, verify its type, and invoke the right contract.
- Read metadata to build a repository catalog without querying data.
- Recognize limitations when a domain class has multiple repositories or when an application uses multiple data store types.

For example, a library system has:

```text
Book.class      -> BookRepository
Author.class    -> AuthorRepository
Loan.class      -> LoanRepository
```

An internal admin screen wants to list domain types, ID types, and repository interfaces. Writing separate logic per type would require updating the inventory whenever a repository is added. A metadata-driven component can perform this uniformly.

Conversely, a business service working only with books should normally receive `BookRepository` directly via constructor injection. When the dependency is known at compile time, direct injection makes the contract clearer to the IDE, compiler, and readers.

## 2. Distinguishing Three Easily Confused Objects

| Component | Role | Example |
|---|---|---|
| Domain class | Object type managed by the repository | `Book.class` |
| Repository interface | Data-access contract declared by the application | `BookRepository.class` |
| Repository bean | Spring-created and managed object, usually a proxy | Bean implementing `BookRepository` |

With an interface such as:

```java
public interface BookRepository extends CrudRepository<Book, Long> {
}
```

`Book` is the domain type, `Long` is the ID type, and `BookRepository` is the repository interface.

The following two lookups answer different questions:

```java
// Already know the interface to retrieve.
BookRepository direct =
        applicationContext.getBean(BookRepository.class);

// Only know the managed domain type.
Optional<Object> discovered =
        repositories.getRepositoryFor(Book.class);
```

Do not pass `BookRepository.class` into `getRepositoryFor` expecting it to act like `ApplicationContext.getBean`. The key of this method is the domain type.

## 3. Where Does Repositories Get Its Information?

`Repositories` wraps access to Spring-registered repositories and their metadata. It accepts a `ListableBeanFactory`; `ApplicationContext` also satisfies this contract. This is not a call that dynamically creates a repository from an arbitrary Java class. See the [official Repositories API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/support/Repositories.html).

Conceptual flow:

```mermaid
flowchart LR
    A["Storage module repository configuration"] --> B["Repository factories and metadata in Spring"]
    B --> C["Repositories"]
    D["Book.class"] --> C
    C --> E["Registered BookRepository bean"]
    C --> F["RepositoryInformation"]
```

The storage module's repository factory is responsible for creating repositories and providing information. `Repositories` uses existing information for lookups. Therefore:

- Merely declaring a domain class does not cause a repository for that class to appear.
- An interface outside repository scanning scope may not have a bean.
- Manually creating a mock or a Java bean implementing the interface does not ensure it is recognized as a Spring Data factory-managed repository.
- Repositories added dynamically after `Repositories` has initialized require separate lifecycle consideration; do not assume this acts as a live tracker auto-updating for every container change.

In this lesson, repositories are assumed to be configured under Spring's standard startup lifecycle. Details on collecting factory information and storing mappings can be checked in the [Repositories 3.5.x source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/repository/support/Repositories.java).

## 4. Preparing a Concrete Example

The example below uses Spring Data JPA to provide a concrete persistence model. `Repositories` still belongs to Spring Data Commons. JPA annotations and how `Book` is persisted are specific to the JPA module.

Assume the application already has Spring Data JPA, a datasource, and valid repository scanning. Each `public` class or interface in the example is placed in its corresponding Java file under package `example.catalog`.

### 4.1. Domain Type and Repository

```java
package example.catalog;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class Book {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    protected Book() {
    }

    public Book(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

```java
package example.catalog;

import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface BookRepository extends CrudRepository<Book, Long> {

    List<Book> findByTitleContainingIgnoreCase(String title);
}
```

The title search method illustrates a derived query in the JPA example. `Repositories` only helps locate the right bean; it does not parse method names in place of Spring Data JPA's query engine.

### 4.2. Declaring Repositories as a Bean

```java
package example.catalog;

import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.repository.support.Repositories;

@Configuration(proxyBeanMethods = false)
public class RepositoryLookupConfiguration {

    @Bean
    Repositories repositories(ApplicationContext applicationContext) {
        return new Repositories(applicationContext);
    }
}
```

Create this bean once in an appropriate configuration, then inject it into components needing lookup. There is no need to recreate `Repositories` on every request just to look up the same repository.

Nor should you place initialization of this registry on an initialization path where a repository or repository fragment itself depends back on the registry. When encountering circular dependencies, fix the lifecycle design rather than using dynamic lookup to hide dependencies.

## 5. APIs to Distinguish

Commonly used methods can be grouped by purpose:

| Need | Call | Result or Point to Note |
|---|---|---|
| Check if a repository exists for domain type | `hasRepositoryFor(Book.class)` | `boolean` |
| Get bean by domain type | `getRepositoryFor(Book.class)` | `Optional<Object>` |
| Get metadata by domain type | `getRepositoryInformationFor(Book.class)` | `Optional<RepositoryInformation>` |
| Get metadata by interface | `getRepositoryInformation(BookRepository.class)` | `Optional<RepositoryInformation>` |
| Get entity identification info | `getEntityInformationFor(Book.class)` | `EntityInformation<T, ID>` |
| Get mapping model | `getPersistentEntity(Book.class)` | `PersistentEntity<?, ?>`; must handle absent mapping metadata |
| Iterate registered types | `for (Class<?> type : repositories)` | Elements are domain types, not beans |

Naming rule to remember: metadata methods with the `For` suffix accept the domain type; `getRepositoryInformation` accepts the repository interface. Contract details are documented in [Repositories Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/support/Repositories.html).

Do not assume the exact same missing-data handling rule for every method. An API returning `Optional` lets you branch directly; other metadata APIs have their own contracts. Before reading deeper, confirm the domain type actually has a repository.

## 6. Looking Up and Handling Not-Found Cases

### 6.1. When Absence Is Normal

An inventory component can skip unmanaged types:

```java
repositories.getRepositoryFor(Book.class)
        .ifPresent(repository -> {
            System.out.println(
                    "Found bean: "
                    + repository.getClass().getName());
        });
```

The bean's class name in the example above is useful only for diagnostics. The bean may be a proxy, so do not use this implementation class name as a stable identifier in configuration.

You can use `hasRepositoryFor` when you only need a yes/no answer:

```java
boolean supported = repositories.hasRepositoryFor(Book.class);
```

If the goal is retrieving the bean, calling `getRepositoryFor` and handling the `Optional` usually suffices without checking twice.

### 6.2. When Missing Repository Is a Configuration Error

A helper class can centralize error reporting and type checking:

```java
package example.catalog;

import java.util.Objects;
import org.springframework.data.repository.support.Repositories;
import org.springframework.stereotype.Component;

@Component
public class RepositoryLookup {

    private final Repositories repositories;

    public RepositoryLookup(Repositories repositories) {
        this.repositories = repositories;
    }

    public <R> R require(
            Class<?> domainType,
            Class<R> expectedRepositoryType) {

        Objects.requireNonNull(domainType, "domainType");
        Objects.requireNonNull(
                expectedRepositoryType, "expectedRepositoryType");

        Object bean = repositories.getRepositoryFor(domainType)
                .orElseThrow(() -> new IllegalArgumentException(
                        "No repository found for "
                        + domainType.getName()));

        if (!expectedRepositoryType.isInstance(bean)) {
            throw new IllegalStateException(
                    "Repository for " + domainType.getName()
                    + " does not implement "
                    + expectedRepositoryType.getName());
        }

        return expectedRepositoryType.cast(bean);
    }
}
```

`Class.isInstance` checks whether the object implements the expected contract, even when the object is a proxy. `Class.cast` performs a checked cast.

This class still does not prove a compile-time relationship between the two parameters. A caller could mistakenly pass `Book.class` and `AuthorRepository.class`; runtime checking surfaces the error clearly.

### 6.3. Invoking a Known Method

```java
package example.catalog;

import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class BookSearchService {

    private final RepositoryLookup lookup;

    public BookSearchService(RepositoryLookup lookup) {
        this.lookup = lookup;
    }

    public List<Book> search(String phrase) {
        BookRepository repository =
                lookup.require(Book.class, BookRepository.class);

        return repository.findByTitleContainingIgnoreCase(phrase);
    }
}
```

This snippet illustrates the path from domain type to bean to derived query. In a service dealing solely with `Book` as in the example, injecting `BookRepository` directly is usually cleaner. The value of the lookup helper emerges when the domain type is genuinely chosen at runtime, such as an inventory task receiving a list of types from internal configuration.

## 7. Using Metadata to Build a Repository Catalog

Not every dynamic component needs to invoke CRUD. A configuration inspector only needs to know:

- Which domain class the repository manages.
- What the ID type is.
- What the repository's public interface is.
- Whether metadata identifies the repository as using the reactive model.

This information is provided through the [RepositoryMetadata](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/RepositoryMetadata.html) contract, which `RepositoryInformation` extends.

Java 17 example:

```java
package example.catalog;

public record RepositoryDescription(
        String domainType,
        String idType,
        String repositoryInterface,
        boolean reactive) {
}
```

```java
package example.catalog;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import org.springframework.data.repository.support.Repositories;
import org.springframework.stereotype.Component;

@Component
public class RepositoryCatalog {

    private final Repositories repositories;

    public RepositoryCatalog(Repositories repositories) {
        this.repositories = repositories;
    }

    public List<RepositoryDescription> describe() {
        List<RepositoryDescription> result = new ArrayList<>();

        for (Class<?> registeredType : repositories) {
            repositories.getRepositoryInformationFor(registeredType)
                    .ifPresent(info -> result.add(
                            new RepositoryDescription(
                                    info.getDomainType().getName(),
                                    info.getIdType().getName(),
                                    info.getRepositoryInterface().getName(),
                                    info.isReactiveRepository())));
        }

        return result.stream()
                .distinct()
                .sorted(Comparator.comparing(
                        RepositoryDescription::domainType)
                        .thenComparing(
                                RepositoryDescription::repositoryInterface))
                .toList();
    }
}
```

In the example having only `BookRepository`, a meaningful output row is:

```text
domainType          = example.catalog.Book
idType              = java.lang.Long
repositoryInterface = example.catalog.BookRepository
reactive            = false
```

The data above describes repository configuration, not a list of book records.

Sorting keeps output stable for display or comparison. `distinct()` removes exact duplicate rows if multiple lookup keys map to the same description. Do not treat internal iteration order as business ordering.

This catalog is also not a list of every repository bean in every situation. The registry routes by domain type, so multiple repositories competing for the same key may not appear as independent rows.

## 8. Choosing the Right Metadata Type

The following three names are related but answer different questions:

| Metadata | Appropriate Question |
|---|---|
| `RepositoryInformation` | Which interface does the repository have, which domain/ID does it manage, and how is it structured? |
| `EntityInformation<T, ID>` | How is an entity's ID extracted, what is the ID type, and is the entity considered new? |
| `PersistentEntity<?, ?>` | Which properties and traits does the entity's mapping model have? |

Example looking up repository metadata in both directions:

```java
repositories.getRepositoryInformationFor(Book.class)
        .ifPresent(info -> {
            System.out.println(info.getRepositoryInterface().getName());
            System.out.println(info.getIdType().getName());
        });

repositories.getRepositoryInformation(BookRepository.class)
        .ifPresent(info -> {
            System.out.println(info.getDomainType().getName());
        });
```

With mapping metadata, proceed only after finding the repository and still check the result:

```java
repositories.getRepositoryInformationFor(Book.class)
        .ifPresent(info -> {
            var persistentEntity =
                    repositories.getPersistentEntity(Book.class);

            if (persistentEntity == null) {
                System.out.println("This store does not provide mapping metadata");
                return;
            }

            System.out.println(persistentEntity.getType().getName());
        });
```

A module that does not supply a corresponding mapping subsystem may not return a `PersistentEntity`. Distinguish that from having no repository; see `getPersistentEntity`'s contract in [Repositories API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/support/Repositories.html).

When calling `getEntityInformationFor`, the generic type parameters chosen by the caller do not self-verify domain and ID types. For generic code, read domain/ID from metadata first; avoid asserting all repositories use `Long` or relying on an unchecked cast.

## 9. Finding a Repository Does Not Fully Determine Operational Capabilities

The result of `getRepositoryFor` is `Object` because repositories do not share a single operational contract. A repository may:

- Extend only the `Repository` marker interface and declare a few selective methods.
- Provide synchronous CRUD.
- Provide a reactive API.
- Support paging or sorting via the appropriate interface.
- Add application-specific fragments.

Hence, the snippet below makes two assumptions to avoid:

```java
// Example that should not be used as a generic mechanism.
CrudRepository<Book, Long> repository =
        (CrudRepository<Book, Long>)
                repositories.getRepositoryFor(Book.class).orElseThrow();
```

It assumes both that the bean implements `CrudRepository` and that the type pair is `Book, Long`. Because generics are erased at runtime, the cast does not fully verify those assumptions.

### 9.1. CRUD, Paging, and Sorting

If you need to call `findAll(Pageable)`, there must first be a contract actually providing that method. Recognizing a bean as a repository does not automatically add paging methods to it.

Similarly, obtaining the ID type from metadata does not mean an input string has already been validly converted to an ID. Input conversion and validation remain the caller's responsibility.

### 9.2. Query by Example and Projections

Looking up a repository does not automatically make the bean implement `QueryByExampleExecutor`. To use Query by Example, you need the corresponding contract and storage module support.

Projections also follow query signatures and module capabilities. Do not infer you can request any arbitrary dynamic projection just because you have `RepositoryInformation`.

### 9.3. Reactive and Auditing

A reactive bean does not become a synchronous repository after being looked up. Do not cast it to `CrudRepository` or manually insert blocking calls into the pipeline just to share a single call path.

Auditing depends on module configuration and callback/listener mechanisms. `Repositories` does not automatically enable auditing on entities.

### 9.4. When You Need a Generic Invocation Layer

Spring Data Commons also provides `RepositoryInvokerFactory` and `RepositoryInvoker` for abstracting calls to certain repository operations. `RepositoryInvokerFactory.getInvokerFor(domainType)` obtains an invoker by domain type; see [RepositoryInvokerFactory API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/support/RepositoryInvokerFactory.html).

This is an extension direction when building dynamic infrastructure. You still must verify supported operations, return types, ID conversion, and access policies. Do not treat an invoker as a universal adapter turning every reactive API, custom query, and data store into a single CRUD contract.

## 10. Multiple Repositories for the Same Domain Type

Suppose an application has:

```text
Book.class -> BookReadRepository
Book.class -> BookAdminRepository
```

The following call does not carry enough information to express which of the two contracts you intend to choose:

```java
repositories.getRepositoryFor(Book.class);
```

It accepts no qualifier, bean name, store kind, or business role name. Therefore, do not use it as a mechanism to select repositories by user permission or read/write role.

In the [Repositories 3.5.x implementation](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/repository/support/Repositories.java), the map retains one choice per type key; a primary bean can replace an existing choice when the registry reads bean definitions. Do not rely on scan order to express business intent.

Design appropriately by need:

| Need | Resolution Direction |
|---|---|
| Always use a specific interface | Inject that interface directly |
| Multiple beans with the same contract | Choose explicitly via bean configuration or qualifier |
| Need a default choice per domain | Configure primary repository explicitly and verify with the active version |
| Need selection by domain and store kind | Build a custom registry keyed by both pieces of info |
| Need selection by business role | Use a dispatcher or strategy with explicit naming and contract |

For instance, if the same Java type is used for both JPA and MongoDB, `Book.class` alone cannot indicate which store the caller wants. Even before lookup, assigning repositories to modules and scan scopes must be configured clearly. `Repositories` does not resolve multi-module configuration on your behalf.

## 11. Domain Types, Proxies, and Inheritance

In practice, an entity may appear as a proxy or subclass. `Repositories` handles user classes and type mappings within its lookup mechanism; details can be checked in the [Repositories 3.5.x source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/repository/support/Repositories.java).

For your own application APIs, passing the known domain type like `Book.class` makes intent clearer than calling `entity.getClass()` and assuming it is always the declared domain class.

Do not write custom proxy-stripping rules by manipulating class name strings. Nor should you use a projection interface or DTO as a key in place of an entity without properly configured mapping.

If multiple superclasses could match a subclass, define a clear routing contract in your application design. Do not rely on internal iteration details to pick repositories for business workflows.

## 12. Diagnosing Common Errors

| Symptom | Cause to Examine | Approach |
|---|---|---|
| `getRepositoryFor(Book.class)` returns empty | No repository for that type, wrong scan scope, or bean invisible to context | Verify repository configuration and the passed context |
| Passing `BookRepository.class` yields not found | Using repository interface as domain key | Pass `Book.class` to `getRepositoryFor` |
| Entity exists but no repository found | Confusing entity mapping with repository registration | Declare and configure the required repository |
| Found bean does not implement expected interface | Multiple repositories for same domain or wrong parameter pair passed | Pick explicit contract and verify type before calling |
| Casting to CRUD fails | Repository does not expose that CRUD contract | Use the proper interface or appropriate invoker |
| No mapping metadata available | Module does not supply a mapping subsystem | Handle missing metadata after checking repository presence |
| Inventory list misses expected repository | Domain mapping holds only one choice or bean unrecognized | Distinguish domain-keyed inventory from full bean inventory |
| Error converting string to ID | Actual ID type differs from assumption or invalid input value | Read ID type and convert in a controlled manner |
| Replacing repository post-startup leaves lookup stale | Design assumes registry auto-updates | Redesign lifecycle or dynamic registry mechanism |

Routing errors should report both the domain type name and expected interface. Such messages help distinguish configuration bugs from query errors or database connection failures.

## 13. Practice Exercise

Perform this in a configured JPA application using the classes from the example above.

1. Start the application and retrieve the `Repositories` bean from the context.
2. Check `hasRepositoryFor(Book.class)`; expected result is `true` when the repository is registered properly.
3. Look up `getRepositoryFor(Book.class)`, then verify the bean via `BookRepository.class.isInstance(bean)`.
4. Call `RepositoryCatalog.describe()` and confirm domain is `Book`, ID is `Long`, and interface is `BookRepository`.
5. Create a DTO without a repository, such as `BookSearchRequest`, and look it up by that class. Expected result is `Optional.empty()`; this is not a database error.
6. Save a few books in test data, call `BookSearchService.search("spring")`, and compare results with the declared derived query.
7. Separate two observations: finding the repository tests routing; the query returning right data tests repository and storage module behavior.
8. If testing multiple repositories for `Book`, do so in a test configuration and specify the selection policy explicitly. Compare domain lookup results with injecting each interface directly.

Examples and expected outcomes in this lesson are practice guides; they do not claim a specific application has been built or tested.

To self-evaluate your design, be able to explain three decisions: why the component needs dynamic domain lookup, how it chooses a repository when multiple exist, and how it verifies the operational contract before calling.

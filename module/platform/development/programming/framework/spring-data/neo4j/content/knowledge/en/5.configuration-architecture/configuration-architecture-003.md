# Enabling @EnableNeo4jRepositories and Limiting Scanned Packages

Spring Data Neo4j creates repository beans from interfaces that extend `Neo4jRepository` or corresponding Spring Data repository types. For Spring to find the right interfaces and generate proxies for them, the application needs a repository registration mechanism. In Spring Boot, auto-configuration usually handles this starting from the application's root package. When you need explicit control over the scope, use `@EnableNeo4jRepositories` and specify the packages containing Neo4j repositories.

This lesson belongs to the **SPRING_DATA_NEO4J** module and focuses on the configuration architecture of the graph data layer: node entities, relationships, repositories, and Cypher queries. Examples throughout use `Person`, `Movie`, and `ACTED_IN`; the configuration ensures Spring registers the right repositories working with these nodes while avoiding accidentally scanning repositories belonging to other persistence stores.

## 1. How Are Repositories Discovered and Registered as Beans?

A Spring Data repository is typically an interface. For example:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface MovieRepository extends Neo4jRepository<Movie, Long> {
}
```

The application does not need to write an implementation class for `MovieRepository`. When the repository infrastructure is enabled, Spring Data scans the configured packages, identifies matching interfaces, creates a repository factory, and registers a proxy as a bean. When a service injects `MovieRepository`, Spring provides that proxy; method calls are routed to SDN's repository execution engine.

```mermaid
flowchart TD
    A[Spring application context] --> B[Repository scanning]
    B --> C[Discover Neo4j repository interfaces]
    C --> D[Neo4j repository factory]
    D --> E[Register repository proxy beans]
    E --> F[Service injects repository]
    F --> G[Execute queries when application calls methods]
    G --> H[Neo4j database]
```

Scanning occurs during application context initialization. It searches for interfaces on the classpath and creates beans; it does not traverse all nodes or relationships in the database. Data queries only execute when the application calls a repository or corresponding data access API.

`@EnableNeo4jRepositories` resides in the `org.springframework.data.neo4j.repository.config` package. This annotation enables Neo4j repository registration and allows configuring the scanned package scope along with several repository infrastructure options.

## 2. When Is @EnableNeo4jRepositories Needed?

In a standard Spring Boot application, if Spring Data Neo4j is on the classpath and Neo4j connection properties are valid, auto-configuration typically registers repositories in packages within the application's auto-configuration scope. The default scope usually starts from the package containing the `@SpringBootApplication` class and scans downward into subpackages.

Example structure:

```text
com.example.catalog
├── CatalogApplication.java       (@SpringBootApplication)
├── domain
│   ├── Movie.java
│   └── Person.java
├── service
│   └── MovieService.java
└── repository
    ├── MovieRepository.java
    └── PersonRepository.java
```

With this structure, repositories under the root package `com.example.catalog` are already within the default scan scope. You do not need to add `@EnableNeo4jRepositories` just to repeat the default configuration.

The annotation becomes useful when:

- Repositories live outside the root package that Spring Boot uses for repository discovery.
- The project organizes repositories by module or bounded context and wants to explicitly declare which packages are managed.
- The application uses multiple Spring Data modules, such as Neo4j and JPA, and needs to separate repository packages per store.
- A custom persistence configuration needs exact control over which repositories belong to Neo4j.

When declaring `@EnableNeo4jRepositories` yourself, define a clear scan scope and avoid having multiple configurations scan the same set of interfaces. In a Boot application, verify how auto-configuration and explicit configuration interact so each repository is registered only once.

## 3. Configuring with basePackages

The `basePackages` attribute accepts Java package names to scan. You can pass one package or multiple packages:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@Configuration
@EnableNeo4jRepositories(basePackages = {
    "com.example.catalog.graph.repository",
    "com.example.identity.graph.repository"
})
public class Neo4jRepositoryConfiguration {
}
```

The values are dot-separated Java package names—not filesystem paths, without `.java` extensions, and not class names. For example, `com.example.catalog.graph.repository` corresponds to a package declared as:

```java
package com.example.catalog.graph.repository;
```

Spring scans the specified package and all of its subpackages. Therefore, if you specify `com.example.catalog.graph.repository`, interfaces in `com.example.catalog.graph.repository.movie` are also included in the scan scope.

### 3.1. basePackages and value

`value` is an alias for `basePackages`, so the following two forms serve the same purpose:

```java
@EnableNeo4jRepositories("com.example.catalog.graph.repository")
```

```java
@EnableNeo4jRepositories(
    basePackages = "com.example.catalog.graph.repository"
)
```

Prefer `basePackages` for readability because the attribute name clearly expresses its intent. There is no need to specify both `value` and `basePackages` for the same purpose.

### 3.2. Multiple Packages and Overly Broad Scopes

You can pass multiple packages as an array:

```java
@EnableNeo4jRepositories(basePackages = {
    "com.example.catalog.graph.repository",
    "com.example.people.graph.repository"
})
```

Avoid specifying an overly broad root package such as `com.example` if repositories for multiple stores exist underneath it. Otherwise, the Neo4j repository scanner may encounter interfaces outside the intended scope; in projects with multiple Spring Data modules, store-to-repository assignment can become hard to control. Specify concrete Neo4j repository packages instead.

## 4. Refactor-Safe Configuration with basePackageClasses

`basePackageClasses` lets you specify one or more marker classes. Spring uses the packages containing those classes as the packages to scan. This avoids hardcoding package names as strings, so renaming packages in an IDE or refactoring source code is less likely to silently break configuration.

Create an empty interface as a package marker in the same package as the repositories:

```java
package com.example.catalog.graph.repository;

/** Marker type: this package contains Neo4j repositories. */
public interface CatalogGraphRepositoryPackage {
}
```

Then reference the marker in the configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@Configuration
@EnableNeo4jRepositories(basePackageClasses = {
    CatalogGraphRepositoryPackage.class,
    PeopleGraphRepositoryPackage.class
})
public class Neo4jRepositoryConfiguration {
}
```

Each marker must live in the package you want to scan. The marker is not a repository and does not extend `Neo4jRepository`; it only identifies the package at compile time. You could use an actual repository interface as the anchor, but a dedicated marker communicates configuration intent more clearly and does not depend on whether a specific repository's name changes.

If there is only a single package, you can place the configuration class directly in that package and use `@EnableNeo4jRepositories` without passing `basePackages` or `basePackageClasses`. When no package is specified, Spring uses the package of the annotated configuration class.

## 5. Complete Example with MovieRepository and PersonRepository

Suppose the project has the following structure:

```text
com.example.catalog
├── CatalogApplication.java
├── graph
│   ├── domain
│   │   ├── Movie.java
│   │   └── Person.java
│   └── repository
│       ├── CatalogGraphRepositoryPackage.java
│       ├── MovieRepository.java
│       └── PersonRepository.java
└── service
    └── MovieCatalogService.java
```

Repository for movies:

```java
package com.example.catalog.graph.repository;

import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

import com.example.catalog.graph.domain.Movie;

public interface MovieRepository extends Neo4jRepository<Movie, Long> {

    Optional<Movie> findByTitleAndReleased(String title, Integer released);
}
```

Repository for people:

```java
package com.example.catalog.graph.repository;

import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

import com.example.catalog.graph.domain.Person;

public interface PersonRepository extends Neo4jRepository<Person, Long> {

    Optional<Person> findByName(String name);
}
```

Marker type:

```java
package com.example.catalog.graph.repository;

public interface CatalogGraphRepositoryPackage {
}
```

Repository configuration:

```java
package com.example.catalog.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

import com.example.catalog.graph.repository.CatalogGraphRepositoryPackage;

@Configuration
@EnableNeo4jRepositories(basePackageClasses = CatalogGraphRepositoryPackage.class)
public class Neo4jRepositoryConfiguration {
}
```

Services can inject the registered repositories:

```java
package com.example.catalog.service;

import org.springframework.stereotype.Service;

import com.example.catalog.graph.repository.MovieRepository;
import com.example.catalog.graph.repository.PersonRepository;

@Service
public class MovieCatalogService {

    private final MovieRepository movieRepository;
    private final PersonRepository personRepository;

    public MovieCatalogService(
            MovieRepository movieRepository,
            PersonRepository personRepository) {
        this.movieRepository = movieRepository;
        this.personRepository = personRepository;
    }
}
```

The `Neo4jRepositoryConfiguration` class must also be discovered by Spring—for instance, by residing under the root package of `@SpringBootApplication` or being explicitly imported. `@EnableNeo4jRepositories` registers repository interfaces; it does not replace `@ComponentScan` for discovering regular services or configuration classes.

## 6. Key Scanning Options to Know

Beyond base packages, `@EnableNeo4jRepositories` provides attributes to fine-tune repository discovery. Use them only when you have a specific requirement:

| Attribute | Purpose |
|---|---|
| `basePackages` / `value` | Specify packages by string name |
| `basePackageClasses` | Specify packages via marker classes |
| `includeFilters` | Add filter criteria for interfaces considered during scanning |
| `excludeFilters` | Exclude specific types from the scan scope |
| `considerNestedRepositories` | Allow scanning repository interfaces nested inside other types; disabled by default |
| `repositoryImplementationPostfix` | Specify the suffix used to locate custom repository implementations |
| `queryLookupStrategy` | Choose how Spring Data resolves repository queries |
| `transactionManagerRef` | Specify the transaction manager bean for repositories when distinguishing multiple managers |

The filter attributes use Spring Framework filter types. They are useful in specialized setups, but for typical applications, restricting packages with `basePackages` or `basePackageClasses` is easier to read and less surprising.

Repository interfaces nested inside another class are not considered by default. Prefer top-level repositories so the structure stays easy to navigate and you avoid enabling `considerNestedRepositories`. If you have a shared base interface for multiple repositories, annotate the base interface with `@NoRepositoryBean` so Spring Data does not try to create a repository bean directly from an interface that is not a concrete repository:

```java
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.neo4j.repository.Neo4jRepository;

@NoRepositoryBean
public interface BaseGraphRepository<T, ID> extends Neo4jRepository<T, ID> {
    // Shared methods for concrete repositories.
}
```

`@NoRepositoryBean` comes from Spring Data Commons. Concrete interfaces such as `MovieRepository extends BaseGraphRepository<Movie, Long>` are still discovered and turned into beans.

## 7. Separating Neo4j and JPA Scopes in Multi-Store Applications

An application may use Neo4j for graph data and PostgreSQL/MySQL for relational data. In such cases, organize packages by store:

```text
com.example
├── graph
│   ├── domain
│   └── repository
│       ├── MovieGraphRepository.java
│       └── PersonGraphRepository.java
├── relational
│   ├── entity
│   └── repository
│       ├── AccountJpaRepository.java
│       └── AuditJpaRepository.java
└── config
    ├── Neo4jRepositoryConfiguration.java
    └── JpaRepositoryConfiguration.java
```

Each configuration enables repositories for its respective store:

```java
@Configuration
@EnableNeo4jRepositories(
    basePackages = "com.example.graph.repository"
)
public class Neo4jRepositoryConfiguration {
}
```

```java
@Configuration
@EnableJpaRepositories(
    basePackages = "com.example.relational.repository"
)
public class JpaRepositoryConfiguration {
}
```

The two annotations have separate packages and repository factories. Keeping packages separate avoids configuring a single scanner over all of `com.example` and having to infer which repositories belong to Neo4j versus JPA. With multiple transaction managers, configure the appropriate manager reference in each place and verify that service transactions target the right store.

## 8. Verifying Repository Scanning at Startup

When a service cannot inject a repository, check in order:

1. **Check declared packages.** Packages in `basePackages` must match actual Java packages, with exact casing and without filesystem paths.
2. **Check marker placement.** With `basePackageClasses`, the package containing the marker must be the package you intend to scan.
3. **Check interface types.** Repositories must extend `Neo4jRepository` or a compatible Spring Data abstraction; shared base interfaces require `@NoRepositoryBean`.
4. **Check whether the configuration is loaded.** The configuration class bearing `@EnableNeo4jRepositories` must be covered by component scanning or explicitly imported.
5. **Check multiple scanners.** Confirm that Neo4j and JPA configurations are not unintentionally scanning the same repository area.
6. **Inspect startup logs.** Enable appropriate logging for the repository configuration package when needed to see how many repositories were discovered and why an interface was skipped.
7. **Verify connection configuration separately.** Finding a repository bean does not prove that Neo4j connectivity works; verify the driver, URI, authentication, and transactions when executing data operations.

Common symptoms and causes:

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `NoSuchBeanDefinitionException` when injecting a repository | Package is outside the scan scope or the configuration class is not loaded | Check `basePackages`, markers, and component scanning |
| Repository does not appear in startup logs | Interface is outside the package or is not a valid repository | Check package, inheritance hierarchy, and `@NoRepositoryBean` |
| Duplicate or conflicting repository bean error | Multiple configurations register the same interface | Narrow package scopes and assign a single owner configuration |
| JPA repository appears in Neo4j configuration scope | Package is shared across multiple stores | Separate packages and configure separate scanners |
| Repository bean exists but queries fail | Connection, transaction, or Cypher error at runtime | Troubleshoot Neo4j configuration and runtime errors separately |

## 9. Practice Exercises

1. Create `MovieRepository` and `PersonRepository` in the `com.example.catalog.graph.repository` package.
2. Create the `CatalogGraphRepositoryPackage` marker in the same package and configure `basePackageClasses`.
3. Move both repositories into a subpackage `com.example.catalog.graph.repository.catalog`; verify that the parent package still scans subpackages.
4. Place a JPA repository in `com.example.catalog.relational.repository`, then configure `@EnableJpaRepositories` with its own package.
5. Create a base interface `BaseGraphRepository` annotated with `@NoRepositoryBean`; verify that Spring only creates beans for concrete repositories.
6. Intentionally place a repository outside the scanned package, observe the injection failure, and then fix the configuration.

Upon completion, you should be able to explain when repository scanning happens, which packages are scanned, why marker classes make configuration safer, and how to isolate Neo4j repositories from repositories of other stores. This provides the foundation for organizing Spring Data Neo4j configuration cleanly as an application grows into multiple modules and business domains.

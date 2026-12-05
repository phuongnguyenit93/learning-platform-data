# Package Scanning and Repository Interface Detection

Declaring an interface that extends `Repository` or `CrudRepository` only describes a contract. For the application to have a repository bean that can be injected and used, the Spring Data infrastructure must also **locate the interface, identify the correct managing module, and register the components that create the implementation**.

A common mistake is writing a repository correctly but placing it outside the scanning scope. Another mistake is widening component scanning and assuming that entities and repositories will automatically be scanned under the same scope.

This lesson belongs to the **Repository Activation** chapter of the **SPRING_DATA_COMMONS** module. We will explore which packages are scanned, which interfaces are detected, and how to determine whether an error belongs to the scanning phase or to other integration steps.

## 1. What Does Repository Scanning Do?

Repository scanning is the process of finding repository declarations within configured packages on the classpath.

The infrastructure needs to determine:

1. Which interfaces fall within the search scope.
2. Which interfaces satisfy the repository detection rules.
3. Which interfaces are only base contracts to be ignored.
4. Which store module is responsible for handling them.
5. Which bean definitions and factory components need to be registered.

You can visualize this by responsibility:

```mermaid
flowchart TD
    A["Repository activation configuration"]
    B["Package scope on the classpath"]
    C["Candidate repository interfaces"]
    D["Metadata, filters, and managing module"]
    E["Register repository bean creation infrastructure"]
    F["Repository can be injected and executed"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
```

The diagram does not mean every step always completes at the exact same moment. Bean initialization and bootstrap modes can cause errors to surface at different times.

Scanning does not mean generating implementation source code into the project directory. The infrastructure typically provides proxies and execution components at runtime.

## 2. Commons Provides the Foundation; Specific Modules Activate Integration

Spring Data Commons provides the `Repository` marker, metadata, and many shared infrastructure components. However, creating a repository that accesses a data store still requires the corresponding module.

| Environment | Typical activation mechanism |
| --- | --- |
| Spring Data JPA | `@EnableJpaRepositories` or appropriate auto-configuration |
| Spring Data MongoDB | `@EnableMongoRepositories` or appropriate auto-configuration |
| Other Spring Data modules | Configuration mechanism supported by that module |

There is no basis to assume that any single generic annotation will automatically select every type of data store solely from an interface name.

For example, JPA requires entity mapping, a JPA provider, and connection infrastructure. Scanning the right package does not replace these prerequisites.

This lesson uses **Spring Boot 3.x, Spring Data JPA, and Jakarta Persistence** in its examples to provide concrete configurations. The Spring Boot imports in the examples belong to the 3.x line; when applying them to a project, use the compatible version set of your own project.

## 3. Three Scanning Scopes to Distinguish

| Mechanism | Primary target found | Examples |
| --- | --- | --- |
| Component scan | Regular Spring components | Services, controllers, configurations, appropriately annotated classes |
| Repository scan | Repository interfaces for infrastructure bean creation | `ProductRepository extends CrudRepository<...>` |
| Entity scan in a JPA environment | Types included in the persistence model | `Product` annotated with `@Entity` |

The three scopes can be conveniently configured from the same root package, but they are not a single mechanism.

The following assumptions are all unfounded:

- “Because the service was injected, repositories in another package must already have been scanned.”
- “Because the repository was found, the corresponding entity must belong to the persistence unit.”
- “Widening `@ComponentScan` is enough to fix all repository errors.”
- “`@EnableJpaRepositories` also scans all services and connection configurations.”

When encountering an error, identify the exact type of object that was not detected before changing any configuration.

## 4. How Is an Interface Detected?

### 4.1. Extending a Repository Marker

Example:

```java
import org.springframework.data.repository.Repository;

public interface ProductRepository
        extends Repository<Product, Long> {
}
```

Or extending through a pre-built interface:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long> {
}
```

Detection can traverse the interface hierarchy, rather than only looking at a single direct `extends Repository` line.

A name ending in `Repository` is not a sufficient condition. A plain interface like the following does not participate in the repository model solely because of its name:

```java
public interface ProductRepository {
}
```

### 4.2. Declaring with @RepositoryDefinition

Another way to describe a repository is:

```java
import java.util.Optional;

import org.springframework.data.repository.RepositoryDefinition;

@RepositoryDefinition(
    domainClass = Product.class,
    idClass = Long.class
)
public interface ProductLookup {

    Optional<Product> findById(Long id);
}
```

The interface still needs to reside within a scope discovered by the appropriate repository mechanism.

`@RepositoryDefinition` is not `org.springframework.stereotype.Repository`. Putting the `@Repository` stereotype annotation on an arbitrary interface does not make regular component scanning generate implementations for abstract methods.

### 4.3. Detection Does Not Guarantee Executability

An interface may pass detection rules and still fail because:

- The domain type or ID type cannot be resolved.
- The module cannot determine which data store the interface belongs to.
- The entity is not mapped.
- A query method is invalid.
- A required fragment is not wired.
- Connection or transaction infrastructure is incomplete.

Package scanning answers the question “did we search the right region and find candidates?”. Subsequent steps must still make the contract executable.

## 5. Convenient Package Structure with Spring Boot

A simple layout places the application class in the parent package:

```text
example.catalog
  CatalogApplication

example.catalog.domain
  Product

example.catalog.repository
  ProductRepository

example.catalog.service
  CatalogService
```

The application class:

```java
package example.catalog;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CatalogApplication {

    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}
```

With the JPA starter and appropriate auto-configuration conditions, the application class's package serves as a convenient root for default infrastructure to discover repositories and entities in subpackages.

In this layout, you typically do not need to add `@EnableJpaRepositories` or `@EntityScan` just to repeat an already suitable scope.

However, having a `@SpringBootApplication` annotation does not prove that every auto-configuration is applied. Dependencies, exclusion settings, properties, and application-declared beans can all affect activation conditions.

Do not place the application class in the default package. Use an explicitly named package so that the discovery scope is intentional and easy to control.

## 6. Entity and Repository Example for Observing Detection

Minimal entity:

```java
package example.catalog.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    protected Product() {
    }

    public Product(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Repository:

```java
package example.catalog.repository;

import java.util.List;

import example.catalog.domain.Product;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long> {

    List<Product> findByName(String name);
}
```

You do not need to place `@Repository` on this interface for the repository infrastructure to create a bean under proper configuration.

The `findByName` method will be parsed against the `name` property of `Product`. If the property name is misspelled, that error belongs to query creation/validation, even though the interface itself was found successfully.

This helps separate two failure categories: failing to detect the repository vs. detecting it but failing to initialize its behavior properly.

## 7. When You Need to Specify Packages with @EnableJpaRepositories

If you want to enable JPA repositories explicitly, you can use:

```java
package example.catalog.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(
    basePackages = "example.catalog.repository"
)
public class CatalogRepositoryConfiguration {
}
```

`basePackages` takes Java package names, not source directory paths:

```text
Correct: example.catalog.repository

Not:
src/main/java/example/catalog/repository
```

The search scope normally includes the specified package and its subpackages.

### 7.1. Defaults Without Arguments Depend on the Configuration Location

When using `@EnableJpaRepositories` without specifying base packages, the default root is the package of the configuration class carrying the annotation.

Therefore, if the configuration class resides in:

```text
example.catalog.config
```

while the repository resides in:

```text
example.catalog.repository
```

the two packages are siblings. Scanning from `example.catalog.config` does not automatically include `example.catalog.repository`.

This is why an activation annotation can be present yet fail to find any repositories.

### 7.2. The Configuration Must Also Be Loaded

A class annotated with `@Configuration` does not automatically take effect if it is not loaded into the application context via component scanning, import, or an appropriate registration mechanism.

If the application class sits outside the configuration's scope, the configuration must be brought into the context explicitly. Do not inspect only the annotation attributes; also verify whether the configuration class is actually being used.

### 7.3. Do Not Add Multiple Overlapping Configurations as a Workaround

Two configurations scanning overlapping scopes may both attempt to register the same repository. When that happens, you may encounter duplicate registration errors or hard-to-trace configuration behavior.

Choose one clear mechanism for each repository region: rely on the appropriate default or configure explicitly according to actual needs.

## 8. basePackageClasses: Using a Type as a Package Anchor

Instead of package name strings, you can reference a type located in the package to be scanned:

```java
package example.catalog.config;

import example.catalog.repository.ProductRepository;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(
    basePackageClasses = ProductRepository.class
)
public class CatalogRepositoryConfiguration {
}
```

Key point: `basePackageClasses` selects the **package of the referenced type**, rather than registering only that single type. Other repositories in the corresponding package region can also be discovered.

The advantage is that package renames via refactoring tools are tracked more reliably than hand-typed strings.

You can also create a behaviorless marker type inside the package to serve as an anchor:

```java
package example.catalog.repository;

public interface CatalogRepositoryPackage {
}
```

This package marker does not need to extend `Repository`. It only serves to reference the package in configuration, not as a data repository needing a bean.

The two kinds of “markers” serve different purposes:

| Type | What it marks |
| --- | --- |
| `Repository<Product, Long>` | Repository contract and domain type information |
| `CatalogRepositoryPackage` in the example | Package location for configuration reference |

## 9. Example with Repositories and Entities Outside the Application Package

Suppose the structure is:

```text
example.launcher
  LauncherApplication

example.catalog.config
  CatalogPersistenceConfiguration

example.catalog.domain
  Product

example.catalog.repository
  ProductRepository
```

The package `example.catalog` is not a subpackage of `example.launcher`. Explicit configuration clarifies both entities and repositories.

```java
package example.catalog.config;

import example.catalog.domain.Product;
import example.catalog.repository.ProductRepository;

import org.springframework.boot.autoconfigure.domain.EntityScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EntityScan(basePackageClasses = Product.class)
@EnableJpaRepositories(
    basePackageClasses = ProductRepository.class
)
public class CatalogPersistenceConfiguration {
}
```

The application class imports the configuration:

```java
package example.launcher;

import example.catalog.config.CatalogPersistenceConfiguration;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Import;

@SpringBootApplication
@Import(CatalogPersistenceConfiguration.class)
public class LauncherApplication {

    public static void main(String[] args) {
        SpringApplication.run(LauncherApplication.class, args);
    }
}
```

The default-layout and out-of-package-layout examples are alternative setups for learning scanning scopes; they do not require running two application classes at the same time.

In this approach:

- `@Import` ensures the persistence configuration is included in the context.
- `@EnableJpaRepositories` specifies the repository region.
- `@EntityScan` specifies the entity region in the illustrated Spring Boot environment.
- Datasource configuration and JPA infrastructure must still be present.

### Why Is scanBasePackages Alone Not Enough?

For example:

```java
@SpringBootApplication(scanBasePackages = "example")
```

This attribute customizes component scanning. It does not mean it simultaneously changes all entity and repository scopes to the same string.

When persistence types live outside the root package used by auto-configuration, the corresponding scopes must be handled explicitly. In the example above, importing a configuration along with entity/repository scanning expresses that intent concretely.

## 10. Base Interfaces That Must Be Excluded from Bean Creation

Example of an intermediate contract:

```java
package example.catalog.repository;

import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

Concrete repository:

```java
package example.catalog.repository;

import example.catalog.domain.Product;

public interface ProductRepository
        extends BaseRepository<Product, Long> {
}
```

`BaseRepository` has not fixed a concrete domain type yet. It serves for contract inheritance, not as a concrete repository that needs a bean created.

`@NoRepositoryBean` instructs the infrastructure to skip creating a repository bean directly for that interface. It does not disable child repositories that have fixed concrete domain types.

Do not place this annotation on `ProductRepository` if you want that concrete interface itself to have a bean created.

Conversely, if a concrete repository is not found, do not add or remove the annotation on the base interface without checking logs and metadata. The real issue may be package scope or an unloaded configuration.

## 11. Classpath, Filters, and Nested Interfaces

### 11.1. Scanning Happens on the Classpath, Not Just Current Source

An interface can reside in a JAR dependency. To be discovered:

- The JAR must be present on the appropriate classpath.
- The interface's package must lie within the repository scan region.
- The interface must satisfy the detection rules and have a managing module.

Simply adding a library containing repositories does not guarantee the application will automatically scan all of that library's packages.

If the library provides a configuration class to import, the application should follow the library's integration contract. If the application manages the scope itself, it can use a type in the dependency as a package anchor.

### 11.2. Include and Exclude Filters

Some repository activation annotations support filters to restrict candidates. In JPA, you can use the corresponding options on `@EnableJpaRepositories`.

When configuring filters, keep in mind:

- An interface in the right package can still be excluded.
- Filters do not automatically supply mapping or implementation.
- Filters should not be used to mask two modules competing over the same repository region.
- Do not treat a filter as a way to turn any arbitrary class or interface into a valid repository.

For small projects, clear package boundaries are usually easier to understand than a complex set of filters.

### 11.3. Nested Repository Interfaces

An interface declared inside another class may not be considered as a standalone repository under default configuration.

If you intend to use nested types, check your module's capabilities and options; for instance, JPA provides the `considerNestedRepositories` option. For introductory examples, placing repositories at top-level makes scopes and bean names easier to follow.

## 12. When Multiple Spring Data Modules Are Present

An application may use both JPA and MongoDB. In that case, it is not enough just to find the interface—Spring Data must also know which module manages it.

Identification signals can involve:

- Module-specific interfaces being extended.
- Mapping annotations on the domain type.
- Repository scopes configured per module.

`CrudRepository` is a common contract. Extending it does not by itself state whether a repository belongs to JPA or MongoDB.

However, one should not conclude that every generic repository is wrong when multiple modules are present. Domain metadata and configuration scopes can supply the necessary information; what must be avoided is ambiguity.

An illustrative structure:

```text
example.orders.jpa
  OrderJpaRepository

example.search.mongo
  ProductSearchRepository
```

Each module is configured for its appropriate region. When technology intent should be explicit, interfaces like `JpaRepository` or `MongoRepository` are also meaningful signals.

If the same domain type carries multiple kinds of mapping annotations and multiple scanning mechanisms overlap, repository assignment can become ambiguous. Resolve this with clear design and configuration rather than merely adding stereotype annotations.

With multiple persistence units or datasources in JPA, you also need to wire the repository region to the corresponding `EntityManagerFactory` and transaction manager. Finding the interface does not automatically select the right connection in every setup.

## 13. Verifying a Minimal Example Without Confusing Levels of Success

To observe this yourself, you can use a version-managed Spring Boot 3.x project with these dependencies:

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

This is a dependencies snippet inside a project with an appropriate parent/BOM, not a standalone POM.

Temporary H2 configuration for comparison:

```yaml
spring:
  datasource:
    url: jdbc:h2:mem:repository_scan
    username: sa
    password: ""
  jpa:
    hibernate:
      ddl-auto: create-drop
```

`create-drop` is used for this in-memory practice database: the schema is created at startup and dropped when the environment shuts down. It does not replace schema management for data that needs to persist long-term.

Inside a configuration class loaded into the context, you can add a verification bean:

```java
import example.catalog.repository.ProductRepository;

import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;

@Bean
ApplicationRunner verifyProductRepository(
        ProductRepository products) {
    return args -> {
        System.out.println(
            "Current product count: " + products.count()
        );

        System.out.println(
            "Probe search results count: "
                + products.findByName("probe").size()
        );
    };
}
```

The snippet above sits inside the body of a configuration class, not as a standalone Java file.

With a fresh schema and no other data loaded, the expected output is two zeros. These observations have different meanings:

| Observation | What can be inferred |
| --- | --- |
| Repository configuration processed | The activation mechanism was loaded |
| Log reports repositories found | Candidates exist within the corresponding scope |
| `ProductRepository` can be injected | A matching bean can now be provided |
| `count()` succeeds | The CRUD execution path and underlying data infrastructure for that call work |
| `findByName` succeeds | The specific query method can execute in the current environment |

Do not use the repository count in the logs alone to claim that all queries have been verified successfully. Lazy initialization configurations can cause certain errors to surface later.

This code and expected output are provided for learner practice; this article does not claim that the application has already been executed.

## 14. Diagnosing Errors by Stage

| Symptom | Question to check first |
| --- | --- |
| No repositories found | Is the activation annotation in effect, and are the base packages right? |
| No bean available to inject | Was the interface excluded, outside scan scope, or annotated with `@NoRepositoryBean`? |
| Managing module cannot be determined | Are multiple modules present with ambiguous metadata/packages? |
| Entity is not managed | Is the entity properly mapped and within the persistence scope? |
| Property error in query method | The interface was detected, but does the property name match the model? |
| Connection error when using repository | Are datasource/client configurations and dependencies appropriate? |
| Duplicate bean registration | Are there overlapping scan regions or default bean name collisions? |
| Dependency contains a repository but it is not seen | Is the JAR on the classpath and its package within the scan scope? |

Two repositories with the same simple name in two different packages can also lead to bean name collisions under default naming conventions. Different Java packages do not automatically guarantee distinct bean names.

When reading logs, look for the root error and the stage where it occurred. Do not handle every error by expanding scanning to the entire namespace, as doing so can pull in unintended repositories.

## 15. Self-Check Scenarios

### Scenario A: configuration in config package, repository in repository package

The configuration class uses `@EnableJpaRepositories` with no arguments. The two packages are siblings.

**Explanation:** the annotation's default root is the package of the configuration class. You need to specify the right base package or reorganize the configuration placement intentionally.

### Scenario B: scanBasePackages was added, but the entity is still unmanaged

**Explanation:** component scan and entity scope are not the same configuration. Check entity scanning or the persistence unit while keeping the repository scope clear.

### Scenario C: the interface is found, but findByNmae fails

**Explanation:** this is a query method error caused by the property name not matching `name`, not evidence that package scanning did not run.

### Scenario D: a library containing ProductRepository is already in dependencies

The application resides in another package and does not import the library's configuration.

**Explanation:** having a class on the classpath is not enough for it to fall within the scan scope. You must configure the repository and entity regions, or load the appropriate configuration from the library.

### Scenario E: generic base is skipped, yet the concrete repository still gets a bean

**Explanation:** this is the intended use of `@NoRepositoryBean`: skipping the base interface while allowing concrete interfaces with fixed domain types to be processed.

## 16. Key Takeaways

Package scanning is the step that locates and classifies repository interfaces so the infrastructure can register appropriate implementations. It requires a clear scope, valid detection rules, and a store module capable of managing the interface.

Distinguish between **component scan, repository scan, and entity scan**. After a repository is found, you must still verify mapping, queries, connections, and transactions according to the module's actual capabilities. Separating these concerns helps fix the real root cause rather than adding annotations or expanding scan scopes blindly.

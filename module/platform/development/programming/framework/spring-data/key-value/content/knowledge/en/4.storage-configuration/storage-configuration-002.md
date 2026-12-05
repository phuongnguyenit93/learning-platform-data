# Scoping Repository Scanning with basePackages and basePackageClasses

`@EnableMapRepositories` instructs Spring Data KeyValue to search for repository interfaces in the specified packages and register corresponding beans in the Spring `ApplicationContext`. The two attributes `basePackages` and `basePackageClasses` allow you to restrict the search scope. Configuring the right scope ensures that the application initializes only the repositories belonging to the required modules, avoids scanning unintended packages, and makes boundaries between parts of the application clearer.

`basePackages` accepts package names as strings. `basePackageClasses` accepts anchor classes and uses the package containing each class. Both can specify multiple packages. If neither attribute is declared, Spring Data uses the package of the configuration class annotated with `@EnableMapRepositories` as the starting point for scanning.

## 1. What Does `@EnableMapRepositories` Do?

Spring Data KeyValue provides the repository abstraction so that the business layer can work with entities through interfaces such as `CrudRepository`. For Map repositories, the application enables the repository registration mechanism with `@EnableMapRepositories`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
public class MapRepositoryConfiguration {
}
```

When Spring processes this configuration, Spring Data's repository registrar scans the specified packages, identifies eligible repository interfaces, and registers bean factories to create implementations for them. For example, the following interface can be registered as a repository bean:

```java
import org.springframework.data.repository.CrudRepository;

public interface SessionRepository extends CrudRepository<Session, String> {
}
```

The application can then inject the repository into a service:

```java
import org.springframework.stereotype.Service;

@Service
public class SessionService {

    private final SessionRepository sessions;

    public SessionService(SessionRepository sessions) {
        this.sessions = sessions;
    }
}
```

The scan scope is the package scope where Spring Data looks for repository interfaces. It is not the list of entity packages, nor is it the package list for Spring component scanning to find all `@Component` beans. Entities are mapped according to KeyValue metadata and configuration; services, controllers, and regular components continue to be handled by their corresponding component scan mechanism.

## 2. How Package Scoping Works

A root package included in the configuration covers that package and all of its subpackages. For example, when configuring `com.example.store`, Spring Data can find repositories in:

```text
com.example.store
├── session
│   └── repository
│       └── SessionRepository.java
├── catalog
│   └── repository
│       └── ProductRepository.java
└── audit
    └── repository
        └── AuditRepository.java
```

Therefore, setting too high a root package such as `com.example` may cause Spring Data to scan repositories belonging to other modules beneath it. Setting too narrow a package, such as `com.example.store.session.repository` when catalog repositories are also needed, will cause interfaces in other packages not to be registered.

Choose root packages that reflect the repository boundaries the application wants to enable. If an application has multiple storage modules, clearly identify which repositories belong to the Map adapter and which belong to other Spring Data modules. Each repository mechanism should scan only the package slice it owns.

## 3. Using `basePackages` to Declare Package Names

`basePackages` takes a string array containing fully qualified package names. This approach is straightforward when packages are well established in the project structure:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = {
        "com.example.store.session.repository",
        "com.example.store.catalog.repository"
})
public class MapRepositoryConfiguration {
}
```

Spring Data searches for repositories in the two listed packages and their subpackages. `SessionRepository` and `ProductRepository` are discovered if they reside in those areas; `AuditRepository`, which is outside the scope, will not be registered by this configuration.

You can use `basePackages` when:

- Packages are fixed by architectural convention and package names are easy to read.
- The configuration needs to explicitly list packages across multiple separate modules.
- You want to inspect the scan scope directly from the annotation without creating marker classes.

The drawback of string-based declarations is that package names are only checked when the application performs scanning. If a package is renamed without updating the configuration string, repositories may not be discovered. Neither the IDE nor the compiler can guarantee the validity of a package name stored as a string.

## 4. Using `basePackageClasses` to Declare Anchor Classes

`basePackageClasses` takes an array of `Class<?>`. Spring Data takes the package containing each class as a root package to scan. In practice, it is good to create small marker types with no business behavior in the exact repository package:

```text
com.example.store.session.repository
├── SessionRepository.java
└── SessionRepositoryPackage.java

com.example.store.catalog.repository
├── ProductRepository.java
└── CatalogRepositoryPackage.java
```

A marker type can be an empty interface:

```java
package com.example.store.session.repository;

/** Marker for the package containing session repositories. */
public interface SessionRepositoryPackage {
}
```

```java
package com.example.store.catalog.repository;

/** Marker for the package containing catalog repositories. */
public interface CatalogRepositoryPackage {
}
```

The configuration using those classes:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

import com.example.store.catalog.repository.CatalogRepositoryPackage;
import com.example.store.session.repository.SessionRepositoryPackage;

@Configuration
@EnableMapRepositories(basePackageClasses = {
        SessionRepositoryPackage.class,
        CatalogRepositoryPackage.class
})
public class MapRepositoryConfiguration {
}
```

Spring Data retrieves the packages of `SessionRepositoryPackage` and `CatalogRepositoryPackage`, then scans those two packages and their subpackages. The marker name does not need to follow a special Spring Data interface; what matters is that the class resides in the target package and can be referenced from the configuration.

The advantage of this approach is that the compiler verifies the referenced classes. When a package is renamed in an IDE with refactoring support, imports and class references are typically updated together. Marker types also document the package's intent with a meaningful name, rather than leaving package strings scattered in configuration.

## 5. Comparing the Two Attributes

| Criterion | `basePackages` | `basePackageClasses` |
| --- | --- | --- |
| Value passed | Package names as `String` | Anchor class or interface |
| How package is resolved | Full name written directly | Package containing the class is used |
| Compile-time checking | Cannot validate package strings | Compiler validates referenced classes |
| Package rename refactoring | Configuration strings must be updated | IDE usually updates imports and class references |
| Suitable when | Packages are simple, names are stable, and direct configuration is preferred | Type-safe configuration and explicit module boundaries are desired |

Both attributes can appear together in the same configuration. In that case, both the packages specified as strings and the packages containing the anchor classes are included in the scan scope. However, in a typical configuration, choose one consistent style so readers can easily tell where scanned packages come from. There is no need to declare the same package using both approaches simultaneously.

## 6. What Happens If No Package Is Specified?

When both `basePackages` and `basePackageClasses` are left empty by default, Spring Data uses the package of the configuration class annotated with `@EnableMapRepositories` as the root package.

For example, if the configuration is located at:

```text
com.example.application.config.MapRepositoryConfiguration
```

then the default package to scan is `com.example.application.config` and its subpackages. A repository located in `com.example.application.repository` is not a subpackage of `config`, so it may not be discovered.

This is a common cause when an application starts up but repository injection fails with a bean-not-found error. The configuration class may be discovered normally by Spring component scanning, while the repositories lie outside the scan scope of `@EnableMapRepositories`.

If you want to rely on the default, place the configuration class in a root package that contains the repository packages. If the project layout does not fit that pattern, declare `basePackages` or `basePackageClasses` explicitly.

## 7. Example of Module-Based Package Organization

Suppose an application manages login sessions and a product catalog using Map repositories:

```text
com.example.shop
├── ShopApplication.java
├── session
│   ├── domain
│   │   └── Session.java
│   └── repository
│       ├── SessionRepository.java
│       └── SessionRepositoryPackage.java
├── catalog
│   ├── domain
│   │   └── Product.java
│   └── repository
│       ├── ProductRepository.java
│       └── CatalogRepositoryPackage.java
└── infrastructure
    └── keyvalue
        └── MapRepositoryConfiguration.java
```

The configuration in the `infrastructure.keyvalue` package can use the marker types from the two modules:

```java
package com.example.shop.infrastructure.keyvalue;

import com.example.shop.catalog.repository.CatalogRepositoryPackage;
import com.example.shop.session.repository.SessionRepositoryPackage;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = {
        SessionRepositoryPackage.class,
        CatalogRepositoryPackage.class
})
public class MapRepositoryConfiguration {
}
```

This configuration keeps repository registration responsibility in the infrastructure layer, while each business module owns its repository interfaces and package marker. When adding a new module, the team only needs to decide whether that module belongs in the Map repositories scope and add the corresponding marker.

If the project has a single common root package containing only Map repositories, one marker in that package can be used to reduce the number of anchor classes. Conversely, if repositories reside across multiple separate bounded contexts, multiple markers make the permitted scan packages explicit.

## 8. Distinguishing Repository Scan from Component Scan

`@SpringBootApplication` typically enables component scanning for regular beans such as `@Service`, `@Component`, `@Controller`, and configuration classes. That mechanism does not replace configuring the repository infrastructure for Map repositories.

| Mechanism | Searches For | Primary Result |
| --- | --- | --- |
| `@ComponentScan` or component scan from `@SpringBootApplication` | Classes with component stereotypes and matching configuration beans | Registers application beans such as services, controllers, and components. |
| `@EnableMapRepositories` | Repository interfaces within the configured package scope | Registers repository beans through the repository factory. |

Therefore, when a service is injected properly but `SessionRepository` is not found, check the `@EnableMapRepositories` configuration and the interface's package. Broadening `@ComponentScan` will not necessarily fix a repository scan issue.

## 9. Common Configuration Errors and How to Check

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` when injecting a repository | The package containing the repository is outside the scan scope | Check the declared packages and add the appropriate root package. |
| Repository in module A is created, but module B has no bean | Only module A's package was declared | Add module B's package to `basePackages` or module B's marker to `basePackageClasses`. |
| Unintended repositories are registered | The chosen root package is too broad | Narrow the scope to the required repository packages. |
| Renaming a package causes a repository to disappear | Strings in `basePackages` were not updated | Use `basePackageClasses` or update the package strings. |
| A repository may be registered by multiple configurations | Configurations scan overlapping packages | Consolidate the scope into a single configuration or ensure scan regions do not overlap. |
| Configuration fails to find repositories even though the configuration class is loaded | Confusing component scan with repository scan | Verify that `@EnableMapRepositories` is processed and the repository package is within scope. |

You can verify repository beans in a Spring context test:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

import com.example.shop.catalog.repository.ProductRepository;
import com.example.shop.session.repository.SessionRepository;

@SpringBootTest
class MapRepositoryScanTest {

    @Autowired
    ApplicationContext context;

    @Test
    void registersRepositoriesFromConfiguredPackages() {
        assertThat(context.getBean(SessionRepository.class)).isNotNull();
        assertThat(context.getBean(ProductRepository.class)).isNotNull();
    }
}
```

The example assumes the test configuration has `@EnableMapRepositories` enabled and both interfaces are located in the specified packages. If the test context fails to start, read the root cause in the error chain; an injection failure is often just the final consequence of an unregistered repository or an incomplete adapter configuration.

In addition to checking that the bean exists, try a simple operation on the repository to confirm the bean was created with the expected KeyValue infrastructure. The presence of the bean only confirms scanning and registration; it does not prove that all query methods or backend semantics behave as required.

## 10. Rules for Choosing Scan Scope

- Specify packages containing repositories; there is no need to include entity or service packages unless they also contain repository interfaces.
- Choose root packages broad enough to include the required repositories and narrow enough not to scan into other modules.
- Prefer `basePackageClasses` when you want type-safe package references and refactoring support.
- Use `basePackages` when configuring explicit, stable package names as strings is appropriate.
- When multiple packages are needed, declare them in the same annotation instead of creating multiple configurations with overlapping scopes.
- If both attributes are omitted, carefully check the package of the configuration class because it serves as the default scan root.
- Distinguish repository scanning from component scanning to pinpoint the true cause when a bean is missing.

`basePackages` and `basePackageClasses` only determine where Spring Data searches for repositories. They do not change keyspaces, IDs, entity mapping, or data durability. Once a repository is registered, storage behavior continues to be governed by `KeyValueTemplate`, the adapter, and the configured backend.

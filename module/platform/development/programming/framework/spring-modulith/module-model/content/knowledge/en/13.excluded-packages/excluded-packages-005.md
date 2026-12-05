# Excluding a Database Package from the Model

In a Spring Boot application, not every package represents a business capability that needs to be managed by Spring Modulith as an application module. Some packages only contain shared infrastructure, such as database connection configuration, migrations, schema initialization tools, or operational adapters. Including all of these classes in the module model can clutter the dependency graph and make it harder for the team to focus on business boundaries.

Spring Modulith allows excluding specific Java types or entire packages from module verification using the `ApplicationModules.of(…)` overload that accepts an additional ArchUnit predicate. For a database package, we can use `JavaClass.Predicates.resideInAPackage(…)` to specify the exact classes to ignore.

The important thing is understanding the scope accurately: exclusion applies only to Spring Modulith's module inspection. It does not delete classes from the application, disable Spring component scanning, or exclude entities or repositories from Spring Data's initialization mechanism.

## 1. Why Exclude a Database Package?

Suppose a retail application has the root package `com.acme.shop`:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       └── StockRepository.java
├── customer
│   └── CustomerManagement.java
└── database
    ├── DatabaseConfiguration.java
    ├── MigrationRunner.java
    ├── SchemaInspector.java
    └── internal
        └── ConnectionDiagnostics.java
```

Under default module detection, direct subpackages of `com.acme.shop` can be recognized as application modules. In that case, `database` may show up as a module alongside `order`, `inventory`, and `customer`, even though it only contains shared infrastructure.

The team may want the module model to focus on business capabilities and ignore `database` during architectural verification. For example, `DatabaseConfiguration` creates a `DataSource`, `MigrationRunner` manages schemas, and `SchemaInspector` supports operations. These classes do not necessarily form an application module with its own business API.

Another reason is that the database package may contain legacy code with technical dependencies that the team does not yet want to bring into module verification scope. Exclusion helps adopt Spring Modulith incrementally, though it should be treated as an intentional boundary on inspection scope.

## 2. Using the `ApplicationModules.of(…)` Overload with a Predicate

Spring Modulith provides an overload accepting the application class and an ArchUnit `DescribedPredicate` to specify types to ignore:

```java
ApplicationModules.of(ShopApplication.class, ignoredPredicate);
```

For a database package, use `JavaClass.Predicates.resideInAPackage(…)`:

```java
package com.acme.shop;

import com.tngtech.archunit.core.domain.JavaClass;
import org.springframework.modulith.core.ApplicationModules;

class ModuleInspection {

    ApplicationModules modules = ApplicationModules.of(
            ShopApplication.class,
            JavaClass.Predicates.resideInAPackage("com.acme.shop.database..")
    );
}
```

The predicate passed as the second parameter is the condition that identifies classes/packages to ignore. In the example, all classes belonging to `com.acme.shop.database` and its subpackages will not participate in application module inspection.

You can call `verify()` directly on the filtered model:

```java
ApplicationModules.of(
        ShopApplication.class,
        JavaClass.Predicates.resideInAPackage("com.acme.shop.database..")
).verify();
```

This is an API on `ApplicationModules`, not a configuration property like `spring.modulith.excluded-packages` and not an `@ExcludedPackage` annotation. The predicate is passed when building each module model. Therefore, tests or documentation tasks that want to share the same inspection scope need to create `ApplicationModules` using the same predicate.

## 3. Distinguishing Exact Packages and All Subpackages

`resideInAPackage(…)` uses ArchUnit's package matcher syntax. Two common patterns have different scopes:

| Package identifier | Matched scope |
| --- | --- |
| `com.acme.shop.database` | Only classes located directly in the `com.acme.shop.database` package |
| `com.acme.shop.database..` | Classes in `com.acme.shop.database` and all subpackages such as `database.config`, `database.migration`, or `database.internal.jdbc` |

For example, if the structure has:

```text
com.acme.shop.database
├── DatabaseConfiguration.java
├── config
│   └── DataSourceConfiguration.java
├── migration
│   └── MigrationRunner.java
└── internal
    └── ConnectionDiagnostics.java
```

The predicate `resideInAPackage("com.acme.shop.database")` matches only `DatabaseConfiguration`. Classes in `config`, `migration`, and `internal` remain outside the match scope.

The predicate `resideInAPackage("com.acme.shop.database..")` matches both the `database` package and all subpackages. This is usually the right choice if the goal is to ignore the entire database infrastructure area.

ArchUnit also supports the `..database..` pattern to match packages containing a `database` segment at various positions in the package name. However, such a broad pattern can ignore unrelated packages. Prefer a full package name starting from the application root when you only want to exclude one specific area.

## 4. Excluding Multiple Packages at Once

If the application has multiple infrastructure groups outside the module model scope, you can use `resideInAnyPackage(…)`:

```java
ApplicationModules modules = ApplicationModules.of(
        ShopApplication.class,
        JavaClass.Predicates.resideInAnyPackage(
                "com.acme.shop.database..",
                "com.acme.shop.migration..",
                "com.acme.shop.operations.."
        )
);

modules.verify();
```

This predicate ignores classes belonging to any of the listed package identifiers. Keep the list short and explain the reason for each excluded area. If a package no longer needs to be skipped after refactoring, remove it from the predicate to bring the code back into verification scope.

Do not use a broad pattern like `com.acme.shop..` because it will match nearly the entire application and defeat the purpose of module inspection. Exclusions should be narrow enough to cover only classes genuinely outside the boundaries the team wants to check.

## 5. Adding Exclusions to Architecture Tests

A JUnit test can construct the module model with a predicate and then run verification:

```java
package com.acme.shop;

import com.tngtech.archunit.core.domain.JavaClass;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesBusinessModulesIgnoringDatabaseInfrastructure() {
        ApplicationModules.of(
                ShopApplication.class,
                JavaClass.Predicates.resideInAPackage(
                        "com.acme.shop.database.."
                )
        ).verify();
    }
}
```

When running the test, Spring Modulith checks the remaining modules in the built module model. Classes matched by the predicate are not included in the application module inspection scope.

If multiple tests or tools need to share the configuration, you can create a factory method in test support to avoid declaring different predicates in different places:

```java
package com.acme.shop;

import com.tngtech.archunit.core.domain.JavaClass;
import org.springframework.modulith.core.ApplicationModules;

final class ModuleModels {

    private ModuleModels() {}

    static ApplicationModules businessModules() {
        return ApplicationModules.of(
                ShopApplication.class,
                JavaClass.Predicates.resideInAPackage(
                        "com.acme.shop.database.."
                )
        );
    }
}
```

Tests can call `ModuleModels.businessModules().verify()`. This factory keeps architecture tests, module documentation, and related checks using the same inspection scope. If the application needs the full model including the database module for another purpose, create a separate factory with the appropriate predicate instead of mistakenly reusing the excluded model.

## 6. Exclusion Does Not Replace Spring Component Scanning

This is a very easy point to confuse. The predicate in `ApplicationModules.of(…)` only affects how Spring Modulith analyzes code to build the module model. It does not adjust how Spring Boot discovers and registers beans.

For example, the following class can still have a bean created by Spring if it lies within component scan scope and satisfies the application configuration:

```java
package com.acme.shop.database;

import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class DatabaseConfiguration {
    // Declare DataSource, transaction manager, or JDBC infrastructure.
}
```

Excluding `com.acme.shop.database..` from `ApplicationModules` does not make `DatabaseConfiguration` disappear from the Spring ApplicationContext. Spring Boot still performs component scanning according to its own configuration.

Similarly, exclusion does not:

- Delete classes from source code or bytecode.
- Remove classes from the runtime classpath.
- Disable `@EntityScan`, JPA repository scanning, or Spring Data repository registration.
- Prevent Flyway or Liquibase from running migrations.
- Disable `DataSource`, transaction manager, or JDBC configuration.

If the goal is to prevent Spring from creating a bean or prevent JPA from detecting an entity, use the corresponding scanning/registration configuration mechanism. Do not use a Spring Modulith predicate to solve that runtime concern.

## 7. Exclusion Reduces the Inspected Architectural Scope

Excluding a database package means the team accepts not checking types within that scope as part of the module model. This can be appropriate for migration runners or standalone operational tools, but it can also hide a dependency that needs to be managed.

For example, if `order` directly depends on `DatabaseConfiguration` or a shared JDBC access class in the excluded package, module verification may no longer fully model the relationship with that infrastructure piece. In that case, the team loses an architectural signal indicating that a business module depends on database details.

Therefore, before excluding, distinguish between two cases:

| Case | Approach |
| --- | --- |
| Package contains only shared infrastructure, is not a capability, and does not need to be checked as an application module | Can be excluded with a narrow predicate |
| Package contains repositories/adapters belonging to a capability such as `order` or `inventory` | Keep inside the owning module, typically in that module's `internal` subpackage |
| Database package provides a business API with clear consumers | Consider modeling it as a module or an appropriate Named Interface instead of excluding |
| Only want to ignore one specific legacy class | Use a predicate matching only that class instead of skipping the entire package |

In a modular monolith, repositories usually belong to the module owning the data or capability. For example, `OrderRepository` should live in `order.internal` if it serves only the order domain. Putting all repositories into a global database package and excluding that package can obscure ownership and hide dependencies between business logic and persistence.

## 8. Choosing a Sufficiently Narrow and Explainable Predicate

An exclusion predicate should be able to answer three questions:

1. Which packages or types are ignored?
2. Why are they outside the module verification scope?
3. When will the team reconsider bringing them back into the module model?

For example, you can name the predicate to express intent:

```java
import com.tngtech.archunit.base.DescribedPredicate;
import com.tngtech.archunit.core.domain.JavaClass;

private static final DescribedPredicate<JavaClass> IGNORED_DATABASE_INFRASTRUCTURE =
        JavaClass.Predicates.resideInAPackage("com.acme.shop.database..");
```

Then use:

```java
ApplicationModules modules = ApplicationModules.of(
        ShopApplication.class,
        IGNORED_DATABASE_INFRASTRUCTURE
);
```

Naming the predicate helps reviewers understand that this is an infrastructure area intentionally omitted from inspection. You can document the reason next to the declaration or in the test's architecture documentation. Avoid adding overlapping patterns without clarity on which classes they ignore.

If you need to verify matcher scope, check ArchUnit's `PackageMatcher` examples: `*` matches a single package segment, while `..` matches zero or more segments. Understanding patterns accurately is important because a misplaced dot or wildcard can make an exclusion too narrow or too broad.

## 9. Common Misconceptions

| Claim | Accurate understanding |
| --- | --- |
| You can configure `spring.modulith.excluded-packages` to ignore the database | The documented API is the `ApplicationModules.of(…, ignoredPredicate)` overload; not a general package-exclusion property |
| `resideInAPackage("com.acme.shop.database")` includes all subpackages | That pattern matches only the stated package; append `..` to include subpackages |
| Excluding a package from the module model disables Spring beans in that package | The predicate only affects module inspection; Spring Boot component scanning still runs according to its own configuration |
| Exclusion removes code from the application | Classes remain in source code, bytecode, and the runtime classpath |
| Excluding the database always improves architecture | It can hide dependencies from business modules to infrastructure; only exclude what truly sits outside the module scope to verify |
| Every repository should move to a shared database package | Repositories usually belong to the module owning the data; a shared package can blur ownership |
| Ignoring a package means it no longer needs testing | Persistence, migration, and integration tests are still required by the application; only module inspection skips analyzing that package |

## 10. Key Takeaways

To exclude a database package from the Spring Modulith module model, create `ApplicationModules` using the overload accepting a predicate:

```java
ApplicationModules.of(
        ShopApplication.class,
        JavaClass.Predicates.resideInAPackage("com.acme.shop.database..")
).verify();
```

The `com.acme.shop.database` pattern matches only the main package; `com.acme.shop.database..` matches that package and all subpackages. Use `resideInAnyPackage(…)` when multiple intentional areas need to be excluded.

Exclusion only narrows Spring Modulith's architectural analysis scope. It does not disable component scanning, JPA repository scanning, migrations, or runtime beans. Use a narrow predicate, document the reason clearly, and carefully consider which dependencies might be hidden. If a repository or adapter belongs to a business capability, keeping it inside the owning module usually keeps boundaries clearer than placing everything into a global database package.

## References

- [Spring Modulith Reference 2.2 — Fundamentals: Excluding Packages](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [ArchUnit API — `JavaClass.Predicates`](https://javadoc.io/doc/com.tngtech.archunit/archunit/latest/com/tngtech/archunit/core/domain/JavaClass.Predicates.html)
- [ArchUnit User Guide — Package Identifiers](https://www.archunit.org/userguide/html/000_Index.html)

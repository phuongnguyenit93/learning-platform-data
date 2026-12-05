# JavaClass.Predicates.resideInAPackage

This lesson belongs to the **Excluding packages** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith helps model application modules in a Spring Boot application, define API boundaries, and verify dependencies between packages. In some codebases, not every class within the application's scan scope belongs to the module model that the team wants to verify.

`JavaClass.Predicates.resideInAPackage` provides a way to describe packages to ignore when building the model with `ApplicationModules`. As a result, the team can exclude an infrastructure package, auto-generated code, or code outside the architectural scope being verified.

## 1. Why Exclude a Package?

Suppose a retail application has the following package layout:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   └── internal
├── inventory
│   ├── StockAvailability.java
│   └── internal
└── db
    ├── DatabaseConfiguration.java
    ├── MigrationSupport.java
    └── internal
~~~

The `order` and `inventory` packages are business capabilities that the team wants to model as application modules. The `db` package contains shared infrastructure components, rather than a business capability that the team wants to include in module verification in this example.

When analyzing the application structure, it may be necessary to ignore the `db` package so the model focuses on the business modules. Spring Modulith supports passing a predicate to an `ApplicationModules.of(…)` overload to specify the types to ignore.

## 2. What Does JavaClass.Predicates.resideInAPackage Do?

`JavaClass.Predicates.resideInAPackage(String)` creates a predicate that checks a Java type's package against an ArchUnit package matcher expression.

Spring Modulith accepts that predicate as the second parameter of `ApplicationModules.of`:

~~~java
import com.tngtech.archunit.core.domain.JavaClass;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(
    ShopApplication.class,
    JavaClass.Predicates.resideInAPackage("com.acme.shop.db..")
);

modules.verify();
~~~

In the example:

- `ShopApplication.class` identifies the application and the root package used to build the model.
- `JavaClass.Predicates.resideInAPackage("com.acme.shop.db..")` describes classes residing in the `com.acme.shop.db` package and its subpackages.
- The predicate passed to `ApplicationModules.of` is the condition that identifies types to omit from module verification.
- `verify()` performs architectural verification on the model created after applying the exclusion condition.

The key point: the predicate returns `true` for the classes to be excluded. It is not a list of classes to keep.

## 3. Distinguishing Exact Packages and Subpackages

The expression passed to `resideInAPackage` follows ArchUnit's matcher syntax, similar to how packages are expressed in AspectJ. Double dots `..` have a special meaning: they represent any sequence of packages, potentially spanning multiple levels.

| Expression | Matching scope | Example |
|---|---|---|
| `com.acme.shop.db` | Only the exact package `com.acme.shop.db`. | `com.acme.shop.db.DatabaseConfiguration` |
| `com.acme.shop.db..` | The `db` package and all subpackages. | `com.acme.shop.db.internal.ConnectionFactory` |
| `..db..` | Packages with a `db` segment at any position and the subpackages beneath them. | `com.acme.shop.db`, `com.acme.shop.shared.db.internal` |
| `..generated..` | Packages with a `generated` segment at any position. | `com.acme.shop.generated`, `com.acme.shop.order.generated.dto` |

If the goal is to ignore the entire `db` package, including subpackages, use:

~~~java
JavaClass.Predicates.resideInAPackage("com.acme.shop.db..")
~~~

If you only use `com.acme.shop.db`, classes in `com.acme.shop.db.internal` are not covered by that expression. This is a common reason why a team thinks they have excluded an entire package tree yet some types still appear in the model.

The `*` token can represent a character sequence within a package name; `..` represents a sequence of packages. For complex patterns, check ArchUnit's `PackageMatcher` rules before using them broadly.

## 4. Excluding a Package from ApplicationModules

Complete example with the retail application:

~~~java
package com.acme.shop.architecture;

import com.acme.shop.ShopApplication;
import com.tngtech.archunit.core.domain.JavaClass;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesBusinessModules() {
        ApplicationModules.of(
            ShopApplication.class,
            JavaClass.Predicates.resideInAPackage("com.acme.shop.db..")
        ).verify();
    }
}
~~~

The test above asks Spring Modulith to build the application model, ignore classes residing in the `com.acme.shop.db` package tree, and then verify the remaining module structure.

This approach is useful when the excluded package truly lies outside the architectural scope to verify, such as a shared infrastructure support area that the team does not yet treat as an application module.

## 5. Excluding Multiple Packages

If you need to ignore multiple package areas, ArchUnit provides `JavaClass.Predicates.resideInAnyPackage(String...)`. This predicate can be passed to the same `ApplicationModules.of` overload:

~~~java
import com.tngtech.archunit.core.domain.JavaClass;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(
    ShopApplication.class,
    JavaClass.Predicates.resideInAnyPackage(
        "com.acme.shop.db..",
        "com.acme.shop.generated..",
        "com.acme.shop.legacybridge.."
    )
);

modules.verify();
~~~

In the example, three package areas are ignored:

- `db`: storage support components and database configuration.
- `generated`: auto-generated code.
- `legacybridge`: a legacy integration area not yet within the current module verification scope.

Only add a package to the exclusion list when there is a clear reason. If `legacybridge` actually contains business capabilities that need verification, excluding it will prevent dependencies in that area from being reflected in the model.

## 6. Kotlin Can Use This Predicate Too

Spring Modulith provides the equivalent call for Kotlin. Because `ApplicationModules` accepts a Java `Class`, use `Application::class.java` to pass the Kotlin class reference:

~~~kotlin
import com.tngtech.archunit.core.domain.JavaClass
import org.springframework.modulith.core.ApplicationModules

ApplicationModules.of(
    Application::class.java,
    JavaClass.Predicates.resideInAPackage("com.acme.shop.db..")
).verify()
~~~

The predicate still has the same meaning: identifying classes in the specified package to skip during module verification. The only difference is the syntax for referencing the application class in Kotlin.

## 7. Excluding a Package Does Not Change the Running Application

It is important to understand the scope of this mechanism accurately:

- It filters types out of the application module verification model built by `ApplicationModules`.
- It does not delete source code or class files from the project.
- It does not change Spring Boot component scanning.
- It does not prevent Spring from creating beans or prevent the application from calling classes in that package at runtime.
- It does not automatically create new modules, expose APIs, or fix dependencies between modules.

For example, excluding `com.acme.shop.db..` from the model does not mean Spring Boot stops scanning `DatabaseConfiguration`. If that class is configured to register a bean, the application can still instantiate the bean as before. Exclusion only affects the module structure analysis performed by Spring Modulith.

Likewise, this is not a security or package isolation mechanism. Classes in the excluded package still exist and can be referenced by other code under standard Java/Spring rules.

## 8. When Should and Shouldn't You Exclude?

| Situation | Recommendation |
|---|---|
| Package contains auto-generated code or infrastructure adapters outside the module scope to verify. | Can be excluded if that scope is clearly defined. |
| Package contains libraries or legacy bridges that the team does not yet manage as business modules. | Can be temporarily excluded while documenting the reason and scope. |
| Package contains services, repositories, or entities of a capability in the application. | Should not be excluded just to make verification pass. |
| Package has cross-dependencies that need to be detected and resolved. | Keep in the model so Spring Modulith checks them. |
| Package contains business source code whose boundaries the team wants to protect long-term. | Keep in the model and fix the structure/API rather than ignoring it. |

If a business package is excluded, the team loses the ability to use the Spring Modulith model to detect violations involving types in that area. A passing check in that case can create a false sense of security.

## 9. Distinguishing Exclusion from Other Configuration Mechanisms

Do not confuse package exclusion with the following mechanisms:

| Mechanism | Purpose |
|---|---|
| `JavaClass.Predicates.resideInAPackage` | Ignores types matching a package pattern when building the ApplicationModules model. |
| `ApplicationModuleDetectionStrategy` | Determines which packages are selected as module base packages. |
| `@NamedInterface` | Exposes a subpackage as a named API of a module. |
| `@ApplicationModule(allowedDependencies = ...)` | Declares the allowed dependencies of a module. |
| `@ApplicationModule(type = OPEN)` | Relaxes encapsulation rules for a module's internal types. |

If you want to change which modules are detected, look at the module detection strategy. If you want another module to access a subpackage, use a named interface. If you want to omit a code area from inspection, use an exclusion predicate.

## 10. Process for Selecting and Verifying Packages to Exclude

1. **Define the verification goal.** Clearly state which capabilities the ApplicationModules model needs to include.
2. **Classify out-of-scope packages.** Identify which packages only contain infrastructure, generated, or bridge code that the team does not want to check at this stage.
3. **Choose the package expression.** Use the exact package name if ignoring only a single package; add `..` if the subpackage tree also needs to be included.
4. **Pass the predicate to ApplicationModules.of.** Place the filter where the model used for verification is constructed.
5. **Inspect the excluded scope.** Ensure you do not accidentally ignore packages containing business logic that needs protection.
6. **Run verify.** Review the remaining violations and address them according to module boundaries.
7. **Review over time.** As the codebase becomes modularized, consider removing temporary exclusions to bring those areas back into the verification model.

Exclusion configuration should be placed in the architecture test or a shared helper so the team clearly understands which predicate applies to which model. Avoid creating multiple different filter configurations without documenting their purpose.

## 11. Example of Checking Matcher Scope

Suppose there are the following types:

~~~text
com.acme.shop.db.DatabaseConfiguration
com.acme.shop.db.internal.ConnectionFactory
com.acme.shop.order.OrderManagement
com.acme.shop.generated.OrderMapper
~~~

If using `resideInAPackage("com.acme.shop.db")`, only types in the exact `com.acme.shop.db` package are matched.

If using `resideInAPackage("com.acme.shop.db..")`, both `DatabaseConfiguration` and `ConnectionFactory` are matched. `OrderManagement` and `OrderMapper` are not excluded by this expression.

If auto-generated code also needs to be excluded, you can use `resideInAnyPackage("com.acme.shop.db..", "com.acme.shop.generated..")`. Types in both package trees are then ignored from the inspection model.

This example shows that choosing the right pattern is just as important as choosing the right package. A missing `..` can leave part of the subpackages still participating in inspection.

## Key Takeaways

`JavaClass.Predicates.resideInAPackage` creates a predicate based on an ArchUnit package pattern. When passed to `ApplicationModules.of(Application.class, predicate)`, classes matching the predicate are omitted from application module structure verification.

Use `com.example.db` to match the exact package, and `com.example.db..` to match the package and its subpackages. Only exclude areas that genuinely lie outside the verification scope, because ignored types will not be used by the Spring Modulith model to detect architectural violations.

## References

- [Spring Modulith — Fundamentals: Excluding Packages](https://docs.spring.io/spring-modulith/reference/fundamentals.html#fundamentals.application-modules.excluding-packages)
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [ArchUnit — JavaClass.Predicates](https://www.javadoc.io/doc/com.tngtech.archunit/archunit/latest/com/tngtech/archunit/core/domain/JavaClass.Predicates.html)
- [ArchUnit — PackageMatcher](https://www.javadoc.io/doc/com.tngtech.archunit/archunit/latest/com/tngtech/archunit/core/domain/PackageMatcher.html)

# Inspecting the Model Before and After Exclusion

When Spring Modulith analyzes an application, `ApplicationModules` builds an in-memory model from the packages and types it can read. In some projects, there are technical classes or packages that should not participate in that architectural verification, such as auto-generated code, legacy adapters, or integration code outside the module scope being checked.

Spring Modulith lets you pass a predicate to `ApplicationModules.of(...)` to exclude matching types or packages from verification. To understand the impact of exclusion, build two models from the same application root: the complete model before exclusion and the model with the predicate applied. Then compare the modules, types, and verification results.

## 1. Initial Model Before Exclusion

Suppose the application has the following structure:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java
│   └── internal
│       └── ProductRepository.java
└── orders
    ├── OrderManagement.java
    ├── internal
    │   └── OrderService.java
    └── generated
        ├── GeneratedOrderMapper.java
        └── GeneratedOrderMapperImpl.java
```

In this example, `catalog` and `orders` are application modules. The `orders.generated` package contains auto-generated code. These classes may be created by a mapping tool or a build process, so the team may not want them participating in business architecture dependency checks.

Create the standard model:

```java
package com.example.shop;

import org.springframework.modulith.core.ApplicationModules;

ApplicationModules completeModel =
        ApplicationModules.of(ShopApplication.class);

completeModel.forEach(System.out::println);
```

`ApplicationModules.of(ShopApplication.class)` uses the package of `ShopApplication` as the starting point for analysis. The built model reflects the package arrangement and the types included for analysis on the classpath.

`forEach(System.out::println)` prints each application module along with details such as its logical name, base package, and recognized Spring beans. This is a useful snapshot for understanding the baseline state before adding any exclusion rules.

## 2. Passing a Predicate to Exclude a Package

The `ApplicationModules.of(...)` overload accepts two parameters:

```java
ApplicationModules.of(
        Class<?> modulithType,
        DescribedPredicate<? super JavaClass> ignored)
```

The second parameter is a predicate describing which `JavaClass` instances to ignore during application module inspection. ArchUnit provides built-in predicates in `JavaClass.Predicates`.

For example, exclude the `com.example.shop.orders.generated` package and all of its subpackages:

```java
package com.example.shop;

import com.tngtech.archunit.core.domain.JavaClass;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules filteredModel = ApplicationModules.of(
        ShopApplication.class,
        JavaClass.Predicates.resideInAPackage(
                "com.example.shop.orders.generated.."));

filteredModel.forEach(System.out::println);
```

The `resideInAPackage(...)` predicate selects classes residing in packages matching the provided pattern. The `..` suffix includes both the stated package and its subpackages.

## 3. Comparing the Model Before and After Exclusion

We should keep both models to observe the predicate's effect. For example:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.example.shop.orders.OrderManagement;
import com.example.shop.orders.generated.GeneratedOrderMapper;
import com.tngtech.archunit.core.domain.JavaClass;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ExcludedPackagesTests {

    @Test
    void comparesModelsBeforeAndAfterExclusion() {
        ApplicationModules before =
                ApplicationModules.of(ShopApplication.class);

        ApplicationModules after = ApplicationModules.of(
                ShopApplication.class,
                JavaClass.Predicates.resideInAPackage(
                        "com.example.shop.orders.generated.."));

        System.out.println("=== Model before exclusion ===");
        before.forEach(System.out::println);

        System.out.println("=== Model after exclusion ===");
        after.forEach(System.out::println);

        assertTrue(before.contains(GeneratedOrderMapper.class));
        assertFalse(after.contains(GeneratedOrderMapper.class));
        assertTrue(after.contains(OrderManagement.class));

        after.verify();
    }
}
```

Expected results:

- The `before` model contains `GeneratedOrderMapper` because no exclusion predicate has been applied yet.
- The `after` model does not contain that type in its analysis scope.
- `OrderManagement` remains in the model after exclusion because it does not match the predicate.
- `after.verify()` checks architectural rules against the filtered model.

`ApplicationModules.contains(Class<?>)` is the direct way to confirm whether a type is included in the model. It is more reliable than just reading console output when you want stable test assertions.

## 4. Exclusion Affects Inspection, Not the Package Tree

The predicate passed to `ApplicationModules.of(...)` applies only to the analysis model built by that call. It does not delete Java files, move packages, alter imports in source code, or remove beans from the Spring `ApplicationContext` when the application runs.

For example, if `GeneratedOrderMapper` is still registered by Spring via `@Component` or created through a `@Bean` configuration, excluding it from application module inspection does not stop Spring from creating that bean. Exclusion also does not replace component scan configuration, dependency injection, or Gradle/Maven packaging mechanisms.

Therefore, interpret results within their proper scope:

| Action | Impact |
|---|---|
| `ApplicationModules.of(ShopApplication.class)` | Analyzes the application module model with eligible types on the classpath |
| `ApplicationModules.of(ShopApplication.class, ignored)` | Builds a model with types matching the predicate skipped during inspection |
| Deleting or moving Java files | Changes source code and may change the actual package arrangement |
| Changing component scan or bean configuration | Changes which beans Spring registers at runtime |

This is why exclusion is appropriate for technical or legacy code outside a specific verification scope, but is not a substitute for reorganizing modules when business boundaries are wrong.

## 5. Choosing the Right PackageMatcher Scope

The string passed to `resideInAPackage(...)` uses ArchUnit's matcher syntax. The following patterns have different scopes:

| Pattern | Matching scope |
|---|---|
| `com.example.shop.orders.generated` | Classes residing directly in the `generated` package |
| `com.example.shop.orders.generated..` | Classes in `generated` and all of its subpackages |
| `..generated..` | Packages with a `generated` segment at matching positions in the package name |

For example, with the structure:

```text
com.example.shop.orders.generated
com.example.shop.orders.generated.mapper
com.example.shop.orders.internal
com.example.shop.catalog.generated
```

The pattern `com.example.shop.orders.generated` matches only the `orders.generated` package. The pattern `com.example.shop.orders.generated..` matches both `orders.generated` and `orders.generated.mapper`; it does not match `orders.internal` or `catalog.generated`.

If the goal is to exclude all auto-generated code across multiple modules, a broad matcher like `..generated..` may fit. However, check the scope carefully to avoid accidentally excluding business-meaningful classes that happen to sit in a package with the same name.

## 6. Excluding a Shared Package or Out-of-Scope Adapter

Another scenario is an application with a shared technical package that the team does not yet want to include in module verification:

```text
com.example.shop
├── ShopApplication.java
├── catalog
├── orders
└── infrastructure
    ├── database
    └── messaging
```

If you want to exclude all of `infrastructure` from this check, you can use:

```java
ApplicationModules modules = ApplicationModules.of(
        ShopApplication.class,
        JavaClass.Predicates.resideInAPackage(
                "com.example.shop.infrastructure.."));

modules.verify();
```

Think carefully before excluding a package that has many dependencies. If `orders` depends on adapters or types inside `infrastructure`, removing them from inspection can prevent those relationships from appearing in verification results. This may be fine when the package lies outside a clearly defined verification scope, but it will mask issues if the goal is to guard the entire application architecture.

In many cases, a more sustainable solution is to identify the module owning the adapter, expose necessary contracts via an appropriate API, or create a dedicated module for infrastructure. Only use exclusion when the team clearly understands the rationale and accepts the unverified scope.

## 7. Comparing Verification Results

After inspecting the model before and after exclusion, run verification on the model that matches your goal.

If you want to know the complete state of the application, verify the model without exclusion:

```java
ApplicationModules completeModel =
        ApplicationModules.of(ShopApplication.class);

completeModel.verify();
```

If the selected package truly lies outside the architectural scope to verify, you can verify the excluded model:

```java
ApplicationModules focusedModel = ApplicationModules.of(
        ShopApplication.class,
        JavaClass.Predicates.resideInAPackage(
                "com.example.shop.orders.generated.."));

focusedModel.verify();
```

The two verifications answer two different questions. The complete model shows whether all analyzed types comply with module rules. The filtered model shows whether the remaining code after ignoring the specified types complies with the rules.

If verification only succeeds after exclusion, record the excluded packages and the rationale. Do not treat that result as proof that the entire application is free of violations, because the ignored types were not checked in that run.

## 8. Common Errors When Using Exclusions

| Symptom | Possible cause | Solution |
|---|---|---|
| Type still appears after exclusion | Matcher matches a different parent or child package than expected | Check the full package name and append `..` if subpackages must be included |
| Exclusion removes too many types | Used a broad matcher like `..generated..` or `..infra..` | Narrow the matcher to the module's full package name |
| Module still appears after excluding a subpackage | The module has other types that were not excluded | This may be expected; check `contains()` with specific types |
| Verification passes after exclusion, yet the app still has suspicious dependencies | Excluded types no longer participate in checks | Review the full model and identify dependencies that need refactoring |
| Assuming beans have been removed from the Spring context | Confused ArchUnit/Spring Modulith exclusion with runtime configuration | Inspect component scan and bean configuration separately |

## 9. Practical Workflow

When you need to exclude a package from application module inspection, follow this sequence:

1. Build `ApplicationModules` without exclusions and print the full model as a baseline.
2. Identify the exact package or type that should not participate in this verification.
3. Build a second model using the `ApplicationModules.of(Class, ignoredPredicate)` overload.
4. Print the model after exclusion and use `contains(Class<?>)` to confirm the target type was excluded.
5. Check another critical type to ensure it remains in the model and the matcher is not overly broad.
6. Call `verify()` on the filtered model and interpret the result strictly within the exclusion scope.
7. Document the reason for exclusion; review periodically so the package can be brought back into verification once legacy or auto-generated code is handled.

Exclusion is a tool for refining analysis scope, not a way to alter application structure. By always comparing the model before and after, the team can clearly see which types are no longer checked, confirm the remaining code still respects boundaries, and avoid mistaking a narrowly scoped verification for a full modular monolith check.

References: [Spring Modulith – Excluding Packages](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.excluding-packages), [ApplicationModules Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html), [ArchUnit PackageMatcher](https://www.archunit.org/userguide/html/000_Index.html#_package_matcher).

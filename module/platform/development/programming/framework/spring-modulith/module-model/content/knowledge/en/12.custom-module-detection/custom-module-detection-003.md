# Selecting Modules by Package Naming Convention

When an application's package structure does not match the default detection strategy, you can select application modules yourself according to a consistent package naming convention. Spring Modulith provides `ApplicationModuleDetectionStrategy` to accept the application's root package and return the packages to be treated as modules. A custom strategy can filter direct subpackages by a prefix, suffix, or naming pattern agreed upon by the team.

For example, the team establishes a convention that all business modules have package names starting with `module_`: `com.acme.shop.module_catalog`, `com.acme.shop.module_order`. Utility packages such as `configuration`, `bootstrap`, or `support` do not match the convention and are not selected as modules. The rule is encapsulated in a strategy and configured with `spring.modulith.detection-strategy`.

After this lesson, you will be able to:

- Design a package naming convention to distinguish business modules from infrastructure packages.
- Write an `ApplicationModuleDetectionStrategy` that filters packages by prefix, suffix, or naming pattern.
- Register a custom strategy using its fully qualified class name.
- Inspect the detected list of modules and handle packages that do not match the convention.

## 1. Defining the package naming convention before writing the strategy

Custom detection only works well when the package naming convention is clear, consistent, and programmatically verifiable. For example, an application has root package `com.acme.shop` organized as follows:

```text
com.acme.shop
├── module_catalog
│   ├── CatalogService.java
│   └── internal
│       └── ProductRepository.java
├── module_order
│   ├── OrderService.java
│   └── internal
│       └── OrderRepository.java
├── module_customer
│   └── CustomerService.java
├── configuration
│   └── WebConfiguration.java
└── bootstrap
    └── StartupConfiguration.java
```

The team agrees on the following rules:

1. Only direct subpackages of `com.acme.shop` are considered as modules.
2. Module package names must start with `module_`.
3. The part after the prefix uses only lowercase letters, digits, and underscores; the first character must be a letter.
4. Packages that do not start with `module_` are support, configuration, or bootstrap packages and are not selected as modules.
5. Deeper subpackages, such as `module_catalog.internal`, belong to their parent module; they must not be scanned recursively to create new modules.

The selected package name is also the basis Spring Modulith uses to determine the logical name. In the example above, the modules are named `module_catalog`, `module_order`, and `module_customer`. When declaring dependencies, you must use these exact logical names.

A good convention should avoid cases where a package name matches the pattern by coincidence. If the team already uses `module_` for utility packages or generated code, pick a different prefix reserved exclusively for business modules.

## 2. Writing a strategy that filters by prefix and naming pattern

Create a class implementing `ApplicationModuleDetectionStrategy`. The `getModuleBasePackages` method receives the root `JavaPackage` and returns a stream of packages selected as modules.

```java
package com.acme.shop;

import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class ShopModuleDetectionStrategy implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getDirectSubPackages().stream()
                .filter(pkg -> pkg.getLocalName()
                        .matches("module_[a-z][a-z0-9_]*"));
    }
}
```

The `matches` condition checks the entire subpackage name:

- `module_catalog` matches the pattern.
- `module_order` matches the pattern.
- `module_customer_v2` matches the pattern.
- `configuration` does not match because it lacks the prefix.
- `module_Catalog` does not match because it contains an uppercase letter.
- `module_2catalog` does not match because the first character after the prefix is a digit.

`getDirectSubPackages()` restricts selection to one level directly beneath the root package. This is crucial: if you scan all subpackages recursively, an `internal` or `persistence` package inside a module could mistakenly be split out into an independent module.

If the convention only requires checking a prefix, it can be written more concisely:

```java
return rootPackage.getDirectSubPackages().stream()
        .filter(pkg -> pkg.getLocalName().startsWith("module_"));
```

The regex-based version is stricter when you also want to constrain the part of the name after the prefix. Choose a level of validation that fits your actual convention; avoid creating patterns more complex than necessary.

## 3. Filtering by suffix or an allowlist of names

You do not have to use the `module_` prefix. If the project already follows a `_module` suffix convention, the strategy can filter like this:

```java
return rootPackage.getDirectSubPackages().stream()
        .filter(pkg -> pkg.getLocalName().matches("[a-z][a-z0-9_]*_module"));
```

In that case, `catalog_module` and `order_module` are selected. The module's logical name will include this suffix, so dependency declarations must also use the corresponding name.

Some projects have a small number of modules whose list is managed centrally. You can use a package-name allowlist:

```java
import java.util.Set;

private static final Set<String> MODULE_PACKAGES = Set.of(
        "catalog",
        "order",
        "customer"
);

@Override
public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
    return rootPackage.getDirectSubPackages().stream()
            .filter(pkg -> MODULE_PACKAGES.contains(pkg.getLocalName()));
}
```

With this approach, a new package will not automatically become a module until it is added to the list. This is a good fit when you want to review every new module, though the list must be updated alongside package structure changes.

Do not combine multiple unrelated naming conventions in the same strategy without a clear reason. A single simple rule helps developers predict the outcome and reduces the risk of infrastructure packages accidentally becoming modules.

## 4. Registering the custom strategy

Place the strategy class in the appropriate source set, then configure its fully qualified class name. If the strategy is only used when running architecture checks, you can put the class in `src/test/java` and the property in `src/test/resources/application.properties`:

```properties
spring.modulith.detection-strategy=com.acme.shop.ShopModuleDetectionStrategy
```

If the application needs to use that strategy at runtime, place the class in `src/main/java` and the property in `src/main/resources/application.properties`. The strategy class must be present on the classpath wherever Spring Modulith builds the model.

In YAML, the equivalent configuration is:

```yaml
spring:
  modulith:
    detection-strategy: com.acme.shop.ShopModuleDetectionStrategy
```

The property takes the fully qualified class name, including package and class name, not a bean name or short class name. The implementation should have a no-argument constructor so the framework can instantiate the strategy through the configuration mechanism.

## 5. Verifying detection results

After registering the strategy, build the model from the main Spring Boot application class:

```java
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionInspection {

    void inspect() {
        var modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
        modules.verify();
    }
}
```

Compare the output against your chosen convention:

| Package | Expected result | Reason |
|---|---|---|
| `com.acme.shop.module_catalog` | Detected | Direct subpackage, matches prefix and naming pattern |
| `com.acme.shop.module_order` | Detected | Direct subpackage, matches prefix and naming pattern |
| `com.acme.shop.configuration` | Ignored | Does not match the `module_` prefix |
| `com.acme.shop.module_catalog.internal` | Not a separate module | Deeper subpackage of the `module_catalog` module |

`verify()` checks architectural rules across the detected modules. It does not prove on its own that every intended business package was selected. Therefore, in addition to `verify()`, inspect the list of modules and compare it against your expected module list.

A test can invoke the strategy through the `ApplicationModules` model:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void detectsModulesUsingPackageConvention() {
        var modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
        modules.verify();
    }
}
```

Once the set of modules is stable, keep the expected module list in a test or dedicated check so you catch renamed module packages or packages accidentally excluded by the pattern.

## 6. Common pitfalls when selecting by package name

| Symptom | Cause | Resolution |
|---|---|---|
| Module does not appear | Package name does not match prefix, suffix, or regex | Check `getLocalName()` and the naming pattern |
| `internal` package becomes a module | Strategy scans subpackages recursively | Inspect only `getDirectSubPackages()` of the root |
| Configuration package is recognized as a module | Pattern is too broad | Use a dedicated prefix or an allowlist |
| New module is missed | Allowlist was not updated | Update the allowlist together with package and test changes |
| Dependency declaration cannot find module | Using a short name different from the logical name derived from the package | Use the exact module name displayed by Spring Modulith |
| Tests detect correctly but runtime detects differently | Strategy or property only exists in the test source set | Place the implementation and configuration in the source set matching where they are used |

In particular, the package name is part of the architectural contract when using convention-based detection. Renaming `module_catalog` to `catalog` can make the module disappear from the model, while also invalidating `allowedDependencies` strings pointing to the old name. Treat renaming a module package as an architectural change and update related dependencies in the same change.

## 7. Key Takeaways

Custom detection by package naming convention lets a team govern modules with an automatable rule. The strategy takes the root package and filters direct subpackages using a prefix, suffix, regex, or allowlist. Choose a naming convention dedicated to business modules, avoid recursive subpackage scanning, and verify the actual module list after configuration. Logical names derived from package names are reused in `allowedDependencies`, so renaming a package is also an architectural contract change that must be reviewed.

## References

- [Spring Modulith Fundamentals – Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.detection)
- [ApplicationModuleDetectionStrategy API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [JavaPackage API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/JavaPackage.html)

# Testing a Strategy with a Representative Package Tree

An `ApplicationModuleDetectionStrategy` is only useful when it accurately identifies the packages representing modules in the real application structure. Therefore, tests need to check included packages, excluded packages, and nested packages inside modules. Simply asserting a non-empty result will miss cases where a strategy accidentally turns `shared`, `configuration`, or `internal` into standalone modules.

Spring Modulith invokes `getModuleBasePackages(JavaPackage rootPackage)` with the application's root package. The strategy returns a `Stream<JavaPackage>` containing the root packages to be treated as application modules. You can test the algorithm against a small package tree built from fixtures in test sources, and then also verify the result through `ApplicationModules` to confirm how Spring Modulith uses the strategy.

## 1. Defining the package tree to test

Suppose an e-commerce application has the root package `com.acme.shop`. Business modules reside in direct subpackages and are marked with a custom annotation `@DomainModule`:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── package-info.java       // @DomainModule
│   ├── Order.java
│   ├── api
│   │   └── OrderApi.java
│   └── internal
│       └── OrderRepository.java
├── catalog
│   ├── package-info.java       // @DomainModule
│   ├── Product.java
│   └── api
│       └── CatalogApi.java
├── shared
│   └── Money.java
├── bootstrap
│   └── WebConfiguration.java
└── architecture
    └── DomainModulesDetectionStrategyTests.java
```

In this structure, `orders` and `catalog` are modules. The `api` and `internal` packages reside inside their respective modules. `shared`, `bootstrap`, and `architecture` are supporting packages, not business modules.

| Package | Expected result | Reason |
|---|---|---|
| `com.acme.shop.orders` | Selected | Annotated with `@DomainModule` |
| `com.acme.shop.catalog` | Selected | Annotated with `@DomainModule` |
| `com.acme.shop.shared` | Excluded | Missing annotation |
| `com.acme.shop.bootstrap` | Excluded | Missing annotation |
| `com.acme.shop.orders.internal` | Not selected separately | Nested package inside the `orders` module |

The convention in this example is to examine only direct subpackages of the root package. This convention prevents internal packages like `orders.internal` from being split into unintended modules. If the architecture allows nested modules, design and test a dedicated tree-traversal rule.

## 2. Marking module packages in the fixture

Create an annotation specifically for the module detection convention:

```java
package com.acme.shop.architecture;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.PACKAGE)
@Retention(RetentionPolicy.RUNTIME)
public @interface DomainModule {
}
```

Place the annotation on the `package-info.java` of each module package:

```java
@com.acme.shop.architecture.DomainModule
package com.acme.shop.orders;
```

```java
@com.acme.shop.architecture.DomainModule
package com.acme.shop.catalog;
```

Do not place the annotation on `shared`, `bootstrap`, or subpackages such as `orders.internal`. When compiled, package annotations are stored in `package-info.class`; the package tree analyzed by Spring Modulith can read this metadata.

## 3. Implementing the strategy according to the convention

`JavaPackage` in Spring Modulith's API is the type representing a package and its associated package structure. Use `getDirectSubPackages()` to retrieve only direct subpackages, then check for the annotation on each package:

```java
package com.acme.shop.architecture;

import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class DomainModulesDetectionStrategy
        implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getDirectSubPackages().stream()
                .filter(candidate -> candidate
                        .getAnnotation(DomainModule.class)
                        .isPresent());
    }
}
```

The strategy returns package objects provided by Spring Modulith, not package names as `String`s. The result is also always a valid stream. If no subpackages carry the annotation, the stream is empty.

To change the convention, you can filter by package name, a marker class, or other metadata. Each rule should be clearly represented in the fixture. For example, if you select packages by the name `domain`, include both valid packages and similarly named invalid packages to catch string-filtering bugs.

## 4. Testing directly against the package tree

Starting with Spring Modulith 1.4, `ApplicationModules.getRootPackages()` provides the analyzed root packages. You can obtain this package tree and invoke the strategy directly to test the algorithm without constructing `JavaPackage` instances manually:

```java
package com.acme.shop.architecture;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.JavaPackage;
import com.acme.shop.ShopApplication;

class DomainModulesDetectionStrategyTests {

    private final DomainModulesDetectionStrategy strategy =
            new DomainModulesDetectionStrategy();

    @Test
    void detectsOnlyDirectPackagesMarkedAsModules() {
        JavaPackage rootPackage = ApplicationModules
                .of(ShopApplication.class)
                .getRootPackages()
                .get(0);

        List<String> detectedPackages = strategy
                .getModuleBasePackages(rootPackage)
                .map(JavaPackage::getName)
                .sorted()
                .collect(Collectors.toList());

        assertThat(detectedPackages).containsExactly(
                "com.acme.shop.catalog",
                "com.acme.shop.orders");
    }
}
```

Place the actual `ShopApplication` class in the `com.acme.shop` root package of the application. If the test example lives in a separate project, replace this class with the real application class or a fixture class placed in the right root package. The `package-info.java` fixtures and classes in subpackages must be compiled and present on the test classpath.

The assertion uses a sorted list of package names for deterministic results. Do not rely on the iteration order of a package collection, because iteration order is not part of the module detection rule.

### Testing the no-modules case

Create another fixture root package, such as `com.acme.empty`, containing only unmarked subpackages:

```text
com.acme.empty
├── EmptyApplication.java
├── shared
│   └── Clock.java
└── configuration
    └── Settings.java
```

With this fixture, invoke the strategy on the root package and collect the result into a list. The assertion should confirm that the list is empty. This case guards the rule that the strategy does not infer every subpackage as a module when markers are absent.

## 5. Verifying the result through `ApplicationModules`

Direct testing confirms the package filtering algorithm. Add an integration test to ensure the strategy is properly registered and Spring Modulith actually builds modules from the expected packages:

```java
@Test
void applicationModulesUsesTheConfiguredDetectionStrategy() {
    ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

    List<String> detectedPackages = modules.stream()
            .map(module -> module.getBasePackage().getName())
            .sorted()
            .collect(Collectors.toList());

    assertThat(detectedPackages).containsExactly(
            "com.acme.shop.catalog",
            "com.acme.shop.orders");
}
```

This test requires the strategy to be registered in the test runtime. In current Spring Modulith versions, you can configure the class name via the `spring.modulith.detection-strategy` property:

```properties
spring.modulith.detection-strategy=com.acme.shop.architecture.DomainModulesDetectionStrategy
```

Place the property in the configuration source used by your project's version of Spring Modulith. For older versions, the 1.1 documentation instructed registering the implementation in `META-INF/spring.factories` under the key `org.springframework.modulith.core.ApplicationModuleDetectionStrategy`. Match the exact version managed by your application's dependency management.

After confirming that modules are constructed accurately, you can call `modules.verify()` in a separate architecture test to check inter-module dependency rules. Package detection tests and dependency tests answer two different questions: the strategy defines module boundaries, while `verify()` checks whether the code respects those boundaries.

## 6. Cases to include in the test suite

| Case | What to verify |
|---|---|
| Two module packages with markers | Both appear exactly once in the result |
| Supporting packages without markers | Do not appear in the result |
| Subpackages `api` or `internal` | Do not become standalone modules |
| Root package with no annotated subpackages | Strategy returns an empty stream |
| Adding a new module package with marker | New package is detected without editing a name list in the strategy |
| Adding a new package without marker | Result remains unchanged |
| `package-info` excluded from analysis | Tests must detect that marker metadata is no longer read |

Several common mistakes to watch out for:

- Using all subpackages in the tree instead of direct subpackages, causing `api` or `internal` to be detected as modules.
- Checking only the module count, allowing an unintended package to replace a valid one without failing the test.
- Relying on the iteration order of a `Set` or collection when comparing results.
- Annotating a package while an import filter excludes `package-info.class`, causing markers to vanish from the package tree.
- Calling the strategy directly without testing registration configuration; a working algorithm might still not be picked up by Spring Modulith when running architecture tests.

When a representative package tree covers valid cases, excluded cases, and nested packages, the test suite will protect the module detection convention against future package structure changes.

## References

- [Spring Modulith – Fundamentals: Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [ApplicationModuleDetectionStrategy API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [JavaPackage API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/JavaPackage.html)

# Selecting Modules by Custom Annotation

Spring Modulith provides built-in ways to detect application modules: by default, it selects direct subpackages of the package containing the Spring Boot application class; the `explicitly-annotated` strategy selects packages annotated with `@ApplicationModule` or jMolecules `@Module`. However, a project may already have its own convention, such as marking capabilities with `@BusinessModule`, `@BoundedContext`, or `@FeatureArea`.

In that case, you can define a package-level annotation yourself and implement `ApplicationModuleDetectionStrategy` to select packages carrying that annotation. This keeps the module model aligned with your organization's architectural conventions, while Spring Modulith continues to provide dependency verification, API boundaries, and module documentation.

## 1. When do you need a custom annotation?

Suppose an e-commerce application organizes its code by namespace:

```text
com.acme.shop
├── ShopApplication.java
├── business
│   ├── order
│   ├── inventory
│   └── customer
├── integration
│   ├── payment
│   └── shipping
└── support
    └── monitoring
```

The team wants the `business.order`, `business.inventory`, `business.customer`, `integration.payment`, and `integration.shipping` packages to become application modules. The `business` and `integration` packages are merely namespaces for grouping code, while `support.monitoring` is not a capability that needs to be managed as a module.

You could use `@ApplicationModule` on each package along with the `explicitly-annotated` strategy. However, if the organization already has a standardized annotation to mark a bounded context or capability, creating a dedicated marker can keep the architecture consistent with existing conventions.

A custom annotation is appropriate when:

- Multiple projects across the organization already use the same marker for a module or bounded context.
- You want to distinguish module packages from packages used solely as grouping namespaces.
- You want the annotation to carry additional organization-specific metadata, such as a domain code or owning team.
- The module selection rule cannot be expressed cleanly via direct subpackages or built-in markers.

If `@ApplicationModule` or jMolecules `@Module` already meets your needs, prefer the built-in strategy. A custom annotation brings along a strategy and configuration that must be maintained.

## 2. Defining a package-marking annotation

First, create the custom annotation. Because the target is marking packages, use `ElementType.PACKAGE`:

```java
package com.acme.shop.architecture;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PACKAGE)
public @interface BusinessModule {
}
```

Three important metadata pieces:

- `@Target(ElementType.PACKAGE)` restricts the annotation to package declarations. That prevents accidentally applying it to a class or method.
- `@Retention(RetentionPolicy.RUNTIME)` retains the annotation in package metadata at runtime, which is convenient for analysis tools and reflection.
- `@Documented` ensures the marker appears in package Javadoc.

This annotation is simply an application-defined marker. By itself, it does not make Spring Modulith recognize a package as a module. Package selection will be performed by `ApplicationModuleDetectionStrategy` in the next step.

## 3. Placing the marker in `package-info.java`

Java has no syntax to attach an annotation directly to a directory. Package annotations are declared in the `package-info.java` file of the corresponding package.

For example, marking the `order` module:

`src/main/java/com/acme/shop/business/order/package-info.java`

```java
@com.acme.shop.architecture.BusinessModule
package com.acme.shop.business.order;
```

Marking the `inventory` module:

`src/main/java/com/acme/shop/business/inventory/package-info.java`

```java
@com.acme.shop.architecture.BusinessModule
package com.acme.shop.business.inventory;
```

And `customer`:

```java
@com.acme.shop.architecture.BusinessModule
package com.acme.shop.business.customer;
```

The `integration.payment` and `integration.shipping` packages are marked in the same way. Do not mark `com.acme.shop.business` or `com.acme.shop.integration` if they are only namespaces and not actual modules.

A package without the marker remains a regular Java package. It can sit inside a parent module or outside the modules the team wants to govern. Therefore, place the marker on the exact root package of each capability.

## 4. Writing `ApplicationModuleDetectionStrategy`

`ApplicationModuleDetectionStrategy` defines the `getModuleBasePackages(JavaPackage rootPackage)` method. Spring Modulith calls this method with the root package derived from the Spring Boot application class. The strategy must return a `Stream<JavaPackage>` containing the packages that will become application module root packages.

You can use `JavaPackage.getSubPackagesAnnotatedWith(…)` to find all subpackages carrying the custom annotation:

```java
package com.acme.shop.architecture;

import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class BusinessModuleDetectionStrategy
        implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getSubPackagesAnnotatedWith(BusinessModule.class);
    }
}
```

The `getSubPackagesAnnotatedWith(BusinessModule.class)` method returns subpackages that declare the `@BusinessModule` marker. It searches within packages beneath the root package, so nested packages can also be detected if they are annotated.

The strategy does not need to manually iterate over every class or parse package names as strings. `JavaPackage` already provides an abstraction for the package tree and an API for finding annotated packages.

Make sure the strategy always returns a valid stream. If no packages are found, return an empty stream; never return `null`:

```java
return Stream.empty();
```

In the main example, `rootPackage.getSubPackagesAnnotatedWith(BusinessModule.class)` naturally returns an empty stream if no matching packages exist.

## 5. Registering the strategy via Spring Modulith configuration

Declare the strategy class in `application.yml`:

```yaml
spring:
  modulith:
    detection-strategy: com.acme.shop.architecture.BusinessModuleDetectionStrategy
```

Or in `application.properties`:

```properties
spring.modulith.detection-strategy=com.acme.shop.architecture.BusinessModuleDetectionStrategy
```

The property value is the fully qualified class name of the implementation. Spring Modulith uses this strategy when building the application module model.

If the custom strategy is only used for architecture verification or generating documentation in tests, you can place the class and corresponding configuration in the test source set and test configuration. If the application uses Spring Modulith runtime components such as `ApplicationModuleInitializer`, Actuator, or observability features based on the module model, the strategy must be on the runtime classpath; in that case, declare `spring-modulith-core` as a compile-time dependency according to the guide for your version.

In current Spring Modulith versions, registering the strategy via the `spring.modulith.detection-strategy` property is the officially documented approach. Older guides used `META-INF/spring.factories`; avoid copying that older registration mechanism into new projects if your current version supports the property above.

## 6. The module model after applying a custom marker

With the annotated package tree, the strategy selects the following module roots:

```text
com.acme.shop
├── ShopApplication.java
├── architecture
│   ├── BusinessModule.java
│   └── BusinessModuleDetectionStrategy.java
├── business
│   ├── order                 @BusinessModule
│   ├── inventory             @BusinessModule
│   └── customer              @BusinessModule
├── integration
│   ├── payment               @BusinessModule
│   └── shipping              @BusinessModule
└── support
    └── monitoring            no marker
```

The module model contains five modules: `business.order`, `business.inventory`, `business.customer`, `integration.payment`, and `integration.shipping`. The `business`, `integration`, and `support` packages are not selected merely because they are direct subpackages of the application root; the custom strategy only returns packages carrying the marker.

The logical name of each module is inferred by Spring Modulith from its package location in the module arrangement. In the example above, the `@BusinessModule` marker only decides which packages are selected; it does not set the module name or generate a `displayName`.

## 7. Combining a custom marker with `@ApplicationModule` metadata

A custom marker and `@ApplicationModule` can serve two distinct roles:

- `@BusinessModule` determines which package is selected as a module root.
- `@ApplicationModule` supplies Spring Modulith metadata such as `displayName`, `allowedDependencies`, or `type`.

For example, the `order` package carries both annotations:

```java
@com.acme.shop.architecture.BusinessModule
@org.springframework.modulith.ApplicationModule(
    displayName = "Order management",
    allowedDependencies = {
        "business.inventory",
        "business.customer"
    }
)
package com.acme.shop.business.order;
```

The custom strategy only looks for `@BusinessModule`, yet Spring Modulith can still read the `@ApplicationModule` metadata on the selected package. Thus, a custom marker does not force the team to rebuild architectural attributes that the framework already provides.

Confirm the actual module names in the module model before writing `allowedDependencies`, especially when packages sit deeper under namespaces like `business.order`. Do not assume the logical module name always matches the last segment if the application uses custom naming or module source configurations.

## 8. A custom marker does not replace Named Interfaces

`@BusinessModule` selects which package is a module root. It does not automatically expose a module's subpackages as APIs, nor does it determine which packages are Named Interfaces.

For example, the `order` module can still have the following structure:

```text
business.order
├── OrderManagement.java       default API package
├── events
│   ├── package-info.java      @NamedInterface("events")
│   └── OrderPlaced.java
└── internal
    └── OrderRepository.java  internal implementation
```

The `events` package still needs `@NamedInterface("events")` if other modules are allowed to use events there. The `internal` package remains an internal implementation. Selecting modules via a custom marker does not alter Spring Modulith's default encapsulation rules.

Similarly, the marker does not automatically configure Spring component scanning, JPA entity scanning, repository scanning, or application component configuration. It only participates in module detection within the module model. If module packages lie outside Spring Boot's component scan scope, the team must still configure scanning separately.

## 9. Verifying detected modules

After registering the strategy, build the module model and print the modules to confirm:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionTests {

    @Test
    void printsDetectedModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
        modules.forEach(System.out::println);
    }

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Inspect the output to verify:

- Every package carrying `@BusinessModule` becomes a module root.
- Unmarked packages are not mistakenly selected as modules.
- Annotated nested packages appear as nested modules as intended.
- `@ApplicationModule` metadata such as `displayName` and `allowedDependencies` are applied properly.
- Dependencies and package boundaries conform to declared rules.

`verify()` validates the structure of the detected module model. It does not know which list of modules the team intended to have. Therefore, add a completeness test comparing the expected set of module roots against the actual modules:

```java
package com.acme.shop;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ExpectedModulesTests {

    @Test
    void detectsAllBusinessModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        Set<String> expected = Set.of(
                "com.acme.shop.business.order",
                "com.acme.shop.business.inventory",
                "com.acme.shop.business.customer",
                "com.acme.shop.integration.payment",
                "com.acme.shop.integration.shipping"
        );

        Set<String> actual = modules.stream()
                .map(module -> module.getBasePackage().getName())
                .collect(Collectors.toSet());

        assertEquals(expected, actual);
    }
}
```

This test catches both packages where the marker was forgotten and packages marked unnecessarily. Combining a completeness test with `verify()` protects two distinct requirements: detecting the right list of modules and verifying the dependencies/boundaries of those modules.

## 10. Limitations and alternatives

A custom annotation brings flexibility, but it also creates an extra convention the team must maintain. Before adopting it broadly, weigh these options:

| Need | Suitable approach |
| --- | --- |
| Modules are direct subpackages of the application root | Default `direct-sub-packages` detection |
| Want to mark modules with `@ApplicationModule` or jMolecules `@Module` | `explicitly-annotated` |
| Want to select packages with an organization-specific annotation | Custom `ApplicationModuleDetectionStrategy` and marker annotation |
| Want to customize Named Interface detection by a custom convention | Override `detectNamedInterfaces(…)` in the strategy |
| Want to contribute modules from another root package or independent source | See `ApplicationModuleSourceFactory` and `@Modulithic(additionalPackages = …)` |

If a custom marker only differs in name without providing valuable rules or metadata, using the built-in `@ApplicationModule` is simpler. A custom strategy should focus on a clear, stable module selection rule backed by tests.

## 11. Common pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No modules are detected | Marker is not attached or strategy searches for the wrong annotation | Check `package-info.java`, `@Target(PACKAGE)`, and the marker class passed to `getSubPackagesAnnotatedWith()` |
| Annotation exists in source but is not found | `package-info.java` was not compiled or retention/metadata is unsuitable | Check compiled package metadata and use an appropriate retention such as `RUNTIME` |
| Namespace package is mistakenly selected | Strategy uses direct subpackages instead of filtering by marker | Return only the stream of annotated packages |
| Module is missing in tests but present at runtime | Tests do not load the strategy property or use a different classpath | Align `spring.modulith.detection-strategy` and source sets |
| `@ApplicationModule` metadata does not appear | Custom marker only selects the package, while package metadata was not declared properly | Place `@ApplicationModule` in the appropriate `package-info.java` or supported metadata type |
| Consumer is not allowed to use an event | Confusing a module marker with a Named Interface | Expose the event package with `@NamedInterface` and declare appropriate dependencies |
| Component is not created as a Spring bean | Confusing module detection with component scanning | Separately check Spring Boot's component scan base packages |

## 12. Key Takeaways

To select application modules by a custom annotation, create a package-level marker annotation, attach the marker to each module's `package-info.java`, and implement `ApplicationModuleDetectionStrategy` to return the annotated packages. `JavaPackage.getSubPackagesAnnotatedWith()` helps locate those packages without manually scanning names or classes.

Register the strategy via `spring.modulith.detection-strategy` pointing to the fully qualified class name. A custom marker only decides which packages become module roots; `@ApplicationModule` can still supply metadata, `@NamedInterface` still exposes subpackage APIs, and Spring component scanning remains a separate mechanism. Finally, inspect the module model and maintain a test comparing expected module roots to ensure no modules are missed or added unexpectedly as package conventions evolve.

## References

- [Spring Modulith 2.2 — Fundamentals: Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `ApplicationModuleDetectionStrategy`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Spring Modulith API — `JavaPackage`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/JavaPackage.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)

# Modules Disappearing After Changing the Detection Strategy

After changing `spring.modulith.detection-strategy`, some application modules may disappear from `ApplicationModules` output, even though the Java classes are still in the source code and Spring Boot can still create beans from them. This is usually a sign that the new strategy looks for modules using a different package or annotation convention than the one the current codebase follows.

Spring Modulith does not treat every package with classes as a module. The strategy identifies module base packages starting from the application's root package. When you change the strategy, the set of selected packages can change; therefore, inspect the root package, package depth, annotations, and strategy configuration before concluding that a module has been removed.

## 1. Understand the default strategy before changing it

The default root package is the package containing the Spring Boot application class, usually the class annotated with `@SpringBootApplication`. With the default strategy, each direct subpackage of the root is treated as an application module.

Example:

```text
com.acme.shop                 ← package of ShopApplication
├── ShopApplication.java
├── orders                     ← orders module
│   ├── OrderManagement.java
│   └── internal
├── catalog                    ← catalog module
│   └── ProductManagement.java
└── customers                  ← customers module
    └── CustomerManagement.java
```

The default model recognizes `orders`, `catalog`, and `customers`. Subpackages such as `orders.internal` do not automatically become top-level modules. If you want to split a subpackage into a nested application module, annotate that package with `@ApplicationModule` according to nested module rules.

You can explicitly write the default strategy in `application.properties`:

```properties
spring.modulith.detection-strategy=direct-subpackages
```

Omitting this property also uses the default behavior. `direct-subpackages` selects direct subpackages of the root package; it does not scan every deeply nested package and turn all of them into modules.

## 2. Switching to explicitly-annotated can make modules disappear

The `explicitly-annotated` strategy selects only packages explicitly marked with Spring Modulith `@ApplicationModule` or jMolecules `@Module`.

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

Suppose the application previously had modules detected by package location:

```text
com.acme.shop
├── ShopApplication.java
├── orders
├── catalog
└── customers
```

If no package has been annotated yet, after enabling `explicitly-annotated`, `orders`, `catalog`, and `customers` may no longer appear in the module model. The strategy does not infer annotations from package names or from the fact that a package contains `@Service`.

To keep those modules, add `@ApplicationModule` to the root package of each module. In Java, the clearest way is using `package-info.java`:

```java
// src/main/java/com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.orders;
```

```java
// src/main/java/com/acme/shop/catalog/package-info.java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.catalog;
```

```java
// src/main/java/com/acme/shop/customers/package-info.java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.customers;
```

With jMolecules, you can use `@Module` instead of `@ApplicationModule` if jMolecules dependencies and metadata are properly configured. Only add the annotation to packages that are genuinely module base packages; do not mark every `internal`, `api`, `persistence`, or `web` package as an independent module.

## 3. Place the annotation on the right root package

A common mistake is placing `@ApplicationModule` on a subpackage instead of the module's root package. For example:

```text
com.acme.shop
└── orders
    ├── OrderManagement.java
    ├── internal
    │   ├── package-info.java  ← annotation placed here by mistake
    │   └── OrderRepository.java
    └── api
        └── OrderLookup.java
```

If `package-info.java` annotates `com.acme.shop.orders.internal`, the strategy may recognize `internal` as a separate module, while the root package `orders` remains unselected. Move the annotation back to `com.acme.shop.orders` if `orders` is the actual capability module.

Distinguish the purpose of each annotation:

| Annotation | Purpose |
|---|---|
| `@ApplicationModule` | Marks a package as an application module and declares module metadata |
| jMolecules `@Module` | Marks a module in the jMolecules model; recognized by the `explicitly-annotated` strategy |
| `@NamedInterface` | Exposes a package/type as an API part of an existing module; does not replace a module marker |
| `@PackageInfo` | Provides a metadata type replacing `package-info.java` in languages like Kotlin; by itself it is not a module marker |

An `api` package with only `@NamedInterface` does not automatically become an application module. It is an API package belonging to its parent module. Likewise, a package with `@PackageInfo` that does not carry `@ApplicationModule` or `@Module` will not be selected by the `explicitly-annotated` strategy solely because of `@PackageInfo`.

## 4. Check the root package of the application class

Spring Modulith starts module detection from the package containing the Spring Boot application class. If the main class is moved from `com.acme.shop` down to `com.acme.shop.bootstrap`, the root package changes too:

```text
com.acme.shop
├── bootstrap
│   └── ShopApplication.java  ← new root
├── orders
├── catalog
└── customers
```

With the `direct-subpackages` strategy, the new root is `com.acme.shop.bootstrap`. The `orders`, `catalog`, and `customers` modules are sibling packages, not subpackages of the new root, so they are no longer detected from that root.

Prefer placing the application class in the common package above the modules:

```text
com.acme.shop                 ← ShopApplication.java
├── orders
├── catalog
├── customers
└── bootstrap                 ← startup configuration if needed
```

If the main class cannot be moved, you can use `@Modulithic(additionalPackages = ...)` to declare additional roots:

```java
package com.acme.shop.bootstrap;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@SpringBootApplication
@Modulithic(additionalPackages = "com.acme.shop")
public class ShopApplication {
}
```

`additionalPackages` declares extra root packages for Spring Modulith to run the detection strategy on. The added package acts as a root to scan; under `direct-subpackages`, direct subpackages of the new root become modules. Check the output to ensure the `bootstrap` package does not accidentally become an unintended module.

## 5. Modules located outside the root package

If a capability resides in another namespace, such as `com.acme.fulfillment.shipping`, the default root `com.acme.shop` does not cover that package.

```text
com.acme.shop
├── ShopApplication.java
├── orders
└── catalog

com.acme.fulfillment
└── shipping
```

Add `com.acme.fulfillment` as an additional root:

```java
@SpringBootApplication
@org.springframework.modulith.Modulithic(
        additionalPackages = "com.acme.fulfillment"
)
public class ShopApplication {
}
```

The configured strategy will then be applied to the additional root. With `direct-subpackages`, `shipping` is recognized as a child module of `com.acme.fulfillment`. If using `explicitly-annotated`, the `shipping` package must also carry `@ApplicationModule` or `@Module`.

`additionalPackages` only adjusts module discovery. It does not automatically expand Spring component scan, JPA entity scan, or repository scan. If beans or entities lie outside the respective scan scope, configure those scan mechanisms separately.

## 6. Check whether a custom detection strategy returns the right packages

When neither built-in strategy fits, you can implement `ApplicationModuleDetectionStrategy`. This interface receives the root package and returns a `Stream<JavaPackage>` containing the module base packages to recognize.

For example, an application uses a custom marker `@BusinessModule` on module root packages:

```java
package com.acme.shop.architecture;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.PACKAGE)
@Retention(RetentionPolicy.RUNTIME)
public @interface BusinessModule {
}
```

Annotate the module package:

```java
@com.acme.shop.architecture.BusinessModule
package com.acme.shop.orders;
```

The strategy filters direct subpackages carrying the marker:

```java
package com.acme.shop.architecture;

import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class BusinessModuleDetectionStrategy
        implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getDirectSubPackages().stream()
                .filter(candidate -> candidate
                        .getAnnotation(BusinessModule.class)
                        .isPresent());
    }
}
```

Register the strategy class by its fully qualified name:

```properties
spring.modulith.detection-strategy=com.acme.shop.architecture.BusinessModuleDetectionStrategy
```

The example above assumes modules reside as direct subpackages of the root. If the real structure is `com.acme.shop.modules.orders`, a strategy that only inspects direct subpackages will see `modules` and will not descend to `orders`. In that case, adjust the package traversal logic to return the right module base packages for the actual structure.

A custom strategy easily drops modules when:

- The predicate filters by the wrong name or wrong package.
- The marker annotation is not placed on the root package.
- The strategy only traverses direct subpackages while modules sit deeper.
- The method returns an empty stream because the marker is not found.
- The strategy returns a parent or child package that is not the module base package.

Do not rely solely on the strategy class instantiating without errors. Print the list of packages it selects or inspect the `ApplicationModules` result after the strategy is applied.

## 7. Register the strategy in the right place

In current Spring Modulith versions, `spring.modulith.detection-strategy` accepts:

| Value | Meaning |
|---|---|
| Unset | Uses the default `direct-subpackages` strategy |
| `direct-subpackages` | Selects direct subpackages of each root package |
| `explicitly-annotated` | Selects only packages annotated with `@ApplicationModule` or jMolecules `@Module` |
| Fully qualified class name | Uses that custom `ApplicationModuleDetectionStrategy` |

If the strategy is used only for architecture tests and documentation generation, place the custom class and its registration in test sources per Spring Modulith guidance. If runtime components such as `ApplicationModuleInitializer`, Actuator, or observability support are used, `spring-modulith-core` is needed on the compile-time classpath and the strategy must be supplied in code packaged for runtime.

When investigating old configurations, check `application.properties`, `application.yml`, active profiles, and test configurations. A profile file may override the expected value. The legacy strategy registration mechanism via `META-INF/spring.properties` is deprecated; migrate to the `spring.modulith.detection-strategy` property.

## 8. Inspect the module model before calling verify()

Before reading errors from `verify()`, print the modules Spring Modulith actually detects:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.forEach(System.out::println);
```

The output displays each module's logical name, base package, and recognized Spring beans. You can extract the list of base packages to compare against expectations:

```java
import java.util.stream.Collectors;

var detectedPackages = modules.stream()
        .map(module -> module.getBasePackage().getName())
        .sorted()
        .collect(Collectors.toList());

detectedPackages.forEach(System.out::println);
```

If `orders` does not appear in the list, the problem lies in discovery or root/package layout. If `orders` appears yet `verify()` fails, that is a different issue: a dependency cycle, internal package access, or `allowedDependencies`. Do not use `verify()` as the first step to guess whether a module was detected.

In architecture tests, you can lock in the expected module list with assertions:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionTests {

    @Test
    void detectsAllExpectedModules() {
        var modules = ApplicationModules.of(ShopApplication.class);

        var packages = modules.stream()
                .map(module -> module.getBasePackage().getName())
                .collect(Collectors.toSet());

        assertThat(packages).contains(
                "com.acme.shop.orders",
                "com.acme.shop.catalog",
                "com.acme.shop.customers");
    }
}
```

This assertion catches a strategy change dropping modules right during test discovery, before dependency checks or architectural documentation produce confusing results.

## 9. Distinguish module discovery from Spring component scanning

A package can be scanned by Spring Boot to create beans without being recognized by Spring Modulith as an application module. Conversely, a module can appear in the module model while beans inside it do not have component scan or persistence scan configured properly.

| Mechanism | Question answered |
|---|---|
| Spring Modulith detection strategy | Which packages are application module base packages? |
| Spring component scan | Which classes are registered as Spring beans? |
| JPA entity scan | Which entities are recognized by the persistence provider? |
| Repository scan | Which repository interfaces are registered? |

Therefore, when a module disappears from `ApplicationModules`, check the strategy and root package. If the module still appears but beans are not instantiated, check component scan, bean conditions, and the corresponding Spring configuration.

## 10. Quick diagnostic table

| Symptom | Possible cause | Resolution |
|---|---|---|
| All modules disappear after enabling `explicitly-annotated` | Packages are not annotated yet | Add `@ApplicationModule` or `@Module` to each module base package |
| Only some modules disappear | Certain packages lack the annotation or have it in the wrong place | Inspect `package-info.java` for each module |
| Only an `internal` package remains as a module | Annotation was placed on a subpackage instead of the root package | Move the marker back to the root capability/module package |
| Modules disappear after moving `ShopApplication` | The new root package is no longer a parent of the modules | Place the main class in a common root or configure `additionalPackages` |
| Module in another namespace does not appear | External root has not been added | Use `@Modulithic(additionalPackages = ...)` or `ApplicationModuleSourceFactory` when appropriate |
| Custom strategy returns no modules | Wrong predicate, annotation not read, or wrong traversal depth | Print candidate packages and check `getModuleBasePackages()` |
| Module appears at the wrong level | Strategy returns a parent/child package that is not the desired base package | Adjust the package selection algorithm |
| Module model is right but beans are missing | Component scan or bean configuration does not cover the package | Check Spring component scan separately |
| Tests and runtime see different modules | Properties, profiles, or custom strategy differ between tests and runtime | Synchronize configuration and strategy class placement |

## 11. Recovery workflow after changing strategy

1. **Record the current strategy:** inspect `spring.modulith.detection-strategy` in shared configuration and active profiles.
2. **Identify the root package:** check the package of the `@SpringBootApplication` class and any additional roots in `@Modulithic`.
3. **List expected modules:** specify which root packages must appear in `ApplicationModules`.
4. **Match strategy rules:** if using `direct-subpackages`, confirm modules are direct subpackages; if using `explicitly-annotated`, confirm annotations sit on the right root packages.
5. **Inspect custom strategy:** verify predicate, traversal depth, markers, and returned stream.
6. **Print the module model:** use `ApplicationModules.of(...).forEach(System.out::println)` to observe actual results.
7. **Add discovery assertions:** lock in the expected base packages in an architecture test.
8. **Run verification:** only after modules are detected properly, call `verify()` to check dependencies and API boundaries.
9. **Align runtime and tests:** ensure the same strategy and root packages are used wherever documentation generation, architecture tests, and runtime components execute.

If the goal is merely to change module naming or control API access, you do not necessarily need to change the detection strategy. Keep `direct-subpackages` if the package layout already fits; use `explicitly-annotated` when you want explicit control over which packages count as modules; only use a custom strategy when the two built-in rules cannot accommodate the actual structure.

## 12. Checklist before concluding a module has disappeared

- [ ] Identified the exact package of the `@SpringBootApplication` class.
- [ ] Checked `additionalPackages` if modules reside outside the default root.
- [ ] Recorded the effective `spring.modulith.detection-strategy` value after profiles are applied.
- [ ] If using `explicitly-annotated`, every expected module has `@ApplicationModule` or `@Module` at its root package.
- [ ] `@NamedInterface` or `@PackageInfo` is not mistaken for a module marker.
- [ ] If using a custom strategy, `getModuleBasePackages()` returns the right `JavaPackage` instances at the right depth.
- [ ] The custom strategy and its configuration exist in the appropriate test/runtime source sets.
- [ ] Printed `ApplicationModules` and compared base packages against the expected list.
- [ ] Distinguished module discovery from component/entity/repository scanning.
- [ ] Ran `verify()` only after confirming the module model was built properly.

Modules disappearing after changing the detection strategy are usually a consequence of the new strategy no longer selecting packages under the previous convention. By checking the root package, annotations, package depth, custom strategy, and active configuration in turn, you can pinpoint exactly where a module was excluded and restore the module model without arbitrarily widening boundaries.

## References

- [Spring Modulith – Fundamentals: Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Appendix B: Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [ApplicationModuleDetectionStrategy API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [JavaPackage API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/JavaPackage.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)

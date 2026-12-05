# `@ApplicationModule` to explicitly annotate packages

Spring Modulith needs to know which packages represent an application module before it can build the module model and verify dependencies. By default, the framework treats direct sub-packages of the package containing the Spring Boot application class as modules. For codebases with a package structure that does not follow that convention, you can choose the explicit detection strategy: only packages annotated with `@ApplicationModule` or jMolecules' `@Module` annotation are considered modules.

In Java, the direct way to annotate a package is by declaring the annotation in that package's `package-info.java` file. When combined with the `spring.modulith.detection-strategy=explicitly-annotated` configuration, this marker becomes the signal for Spring Modulith to select the package as the root of an application module.

A key distinction is that `@ApplicationModule` both carries module metadata (such as module type and allowed dependencies) and can serve as a marker for explicit detection. Simply adding the annotation without enabling the explicit strategy does not mean the default detection behavior has been replaced.

## 1. Two ways to detect modules

Suppose the main application class resides in the `com.acme.shop` package:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

With the default `direct-sub-packages` strategy, Spring Modulith treats direct sub-packages of `com.acme.shop` as modules:

```text
com.acme.shop
├── ShopApplication.java
├── order             -> application module
│   └── internal
├── inventory         -> application module
│   └── internal
└── customer          -> application module
    └── internal
```

This is a convenient choice when all modules sit directly under the application package. However, some projects organize packages by namespace or functional groups:

```text
com.acme.shop
├── ShopApplication.java
├── business
│   ├── order
│   ├── inventory
│   └── customer
├── integration
│   ├── shipping
│   └── payment
└── support
    └── monitoring
```

If you keep the default strategy, direct sub-packages such as `business`, `integration`, and `support` may become top-level modules. That may not reflect the capabilities the team wants to manage.

Explicit detection allows you to annotate the packages that are actually modules, for example `business.order`, `business.inventory`, `business.customer`, `integration.shipping`, and `integration.payment`. Grouping packages like `business` or `integration` do not need to become application modules if they only serve as namespaces.

## 2. Annotating packages with `package-info.java`

In Java, package annotations are declared in a `package-info.java` file placed directly inside the corresponding package. For example, to mark `com.acme.shop.business.order` as an application module, create the file:

`src/main/java/com/acme/shop/business/order/package-info.java`

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.business.order;
```

Similarly, annotate the `inventory` module:

`src/main/java/com/acme/shop/business/inventory/package-info.java`

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.business.inventory;
```

When using the explicit strategy, the annotation is the signal for the framework to recognize the package as a module root. Annotating the package also keeps module metadata right next to the code it describes, rather than having to maintain a list of package names elsewhere.

Do not place `package-info.java` in the parent package if the intent is to mark sub-packages. For example, `business/package-info.java` marks the `com.acme.shop.business` package; it does not automatically mark all sub-packages `order`, `inventory`, and `customer` as independent modules.

## 3. Enabling the `explicitly-annotated` strategy

After annotating the module packages, configure the detection strategy in Spring Boot configuration:

```yaml
spring:
  modulith:
    detection-strategy: explicitly-annotated
```

Or using properties format:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

When this strategy is used, Spring Modulith only selects packages explicitly marked with `@ApplicationModule` or jMolecules' `@Module` annotation as module base packages. Unannotated direct sub-packages do not automatically become modules as they do in the default strategy.

For example, with the package tree:

```text
com.acme.shop
├── ShopApplication.java
├── business
│   ├── order
│   │   └── package-info.java       // @ApplicationModule
│   ├── inventory
│   │   └── package-info.java       // @ApplicationModule
│   └── customer
│       └── package-info.java       // @ApplicationModule
└── integration
    ├── shipping
    │   └── package-info.java       // @ApplicationModule
    └── payment
        └── package-info.java       // @ApplicationModule
```

The module model is built from the five annotated packages. `business` and `integration` are merely namespaces in this example and do not automatically become modules just because they are direct sub-packages of the application root.

## 4. `@ApplicationModule` also declares module metadata

The annotation does more than mark a package. It also lets you declare architectural metadata right at the module's root package. For example, `order` can declare a display name and a list of allowed dependencies:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Order management",
    allowedDependencies = {
        "inventory",
        "customer"
    }
)
package com.acme.shop.business.order;
```

When using explicit detection, this package is detected as a module thanks to the annotation; `displayName` and `allowedDependencies` provide additional information for the module model and verification process.

In nested package configurations, the module names used in `allowedDependencies` must match the module names detected by Spring Modulith. Inspect the actual module model after enabling explicit detection rather than inferring names from directory names.

## 5. Annotating nested modules

Spring Modulith supports nested application modules. This feature is useful when a large capability has sub-parts independent enough to require their own boundary.

For example, the `inventory` module has stock management and a reservation feature group that needs to be separated:

```text
com.acme.shop
└── inventory
    ├── package-info.java             // inventory module
    ├── InventoryManagement.java
    └── reservation
        ├── package-info.java         // nested reservation module
        ├── ReservationManagement.java
        └── internal
            └── ReservationRepository.java
```

Annotate the parent package:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.inventory;
```

Annotate the nested package:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.inventory.reservation;
```

When using explicit detection, explicitly annotate the packages intended to be modules, including both the parent module and nested modules if both need to exist as units in the module model. Nested modules help manage the internal structure of a large capability while preserving the parent-child relationship in the model.

Do not split out a nested module just because a package has many classes. Create a separate boundary when that part has sufficiently clear responsibilities, APIs, and dependencies to be managed independently.

## 6. How does `@ApplicationModule` differ from `@Modulithic`?

These two annotations appear at two different levels:

| Annotation | Common placement | Role |
| --- | --- | --- |
| `@Modulithic` | Application class or root configuration class | Declares a Modulith application and application-wide settings, such as `systemName` or `additionalPackages` |
| `@ApplicationModule` | `package-info.java` of the module package | Marks a module and declares module metadata such as `displayName`, `type`, or `allowedDependencies` |

`@Modulithic` does not replace the `@ApplicationModule` marker when the active strategy is `explicitly-annotated`. It can help configure additional root packages, but the explicit strategy still needs to know which packages within the scan scope are modules via the corresponding module annotation.

## 7. Explicit detection and custom detection strategies

Explicit detection is suitable when the team wants to annotate each module in source code. If the organizational rules are more complex—for example, modules are determined by a naming convention or reside across multiple root packages—Spring Modulith also provides `ApplicationModuleDetectionStrategy` for customization.

The strategy interface receives the root package and returns the packages considered module base packages:

```java
package com.acme.shop;

import java.util.stream.Stream;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

class CustomModuleDetectionStrategy implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        // Select module base packages according to the application's convention.
        return rootPackage.getDirectSubPackages().stream()
                .filter(pkg -> pkg.getName().endsWith(".module"));
    }
}
```

Register the strategy class using the `spring.modulith.detection-strategy` property with the fully qualified class name. For example:

```properties
spring.modulith.detection-strategy=com.acme.shop.CustomModuleDetectionStrategy
```

The code snippet above only illustrates the implementation structure; the package filtering rule must match the application's real naming convention. If a custom strategy is only used in tests for verification or documentation generation, register it in the test context. If Spring Modulith runtime components also need to use that strategy, ensure the corresponding configuration and runtime dependencies are present.

Do not create a custom strategy when `explicitly-annotated` already meets your needs. A custom strategy adds infrastructure code that must be maintained and tested.

## 8. Verifying detected modules

After configuring explicit detection and adding package annotations, create an `ApplicationModules` model to observe the results:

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

Check two separate things:

- **Detection:** Are the intended packages recognized as modules? Were any packages accidentally missed or redundantly annotated?
- **Verification:** Do the detected modules adhere to API access rules, `allowedDependencies`, and dependency cycles?

If a module does not appear, check whether the annotation is on the right package, whether `package-info.java` declares the correct package name, and whether the `spring.modulith.detection-strategy` configuration is loaded in the test context.

If modules appear but verification fails, read the violation to identify the dependency or package boundary that needs fixing. Do not change the detection strategy just to make verification errors disappear; these two stages answer two different questions.

## 9. Common configuration errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| No modules are detected under the explicit strategy | Module packages have not been annotated yet | Add `@ApplicationModule` or `@Module` to packages intended to be modules |
| Grouping packages like `business` are unexpectedly detected as modules | The application is still using the default `direct-sub-packages` strategy | Configure `spring.modulith.detection-strategy=explicitly-annotated` if you want to select modules by annotation |
| Annotation has no effect | `package-info.java` declares the wrong package name or is in the wrong source directory | Cross-check the package declaration against the source path and the package to be annotated |
| Parent module exists but nested module does not appear | The sub-package has not been annotated or discovery configuration is unsuitable | Annotate the nested package with `@ApplicationModule` and inspect the module model |
| Tests and runtime detect different modules | Tests and runtime load different detection configurations | Synchronize properties and strategy registration across the environments where they are used |
| Verification reports new dependencies after switching to explicit detection | New module boundaries expose relationships previously grouped inside a namespace package | Review ownership, APIs, and `allowedDependencies` of the new modules |

## 10. When should you use explicit detection?

| Application structure | Suitable strategy |
| --- | --- |
| Modules sit directly under the application package | Default `direct-sub-packages` is usually simplest |
| Modules sit deep under namespace packages such as `business.order` | `explicitly-annotated` helps mark the exact module packages |
| Nested modules exist inside a large capability | Annotate nested packages with `@ApplicationModule`; choose a detection strategy suited to the entire module model |
| Modules span multiple root packages or follow custom naming rules | Consider `additionalPackages`, `ApplicationModuleSourceFactory`, or a custom `ApplicationModuleDetectionStrategy` depending on scope |

Explicit detection is useful when the package structure does not express modules via direct sub-package placement. It also makes module boundaries visible right in the source code. In return, the team must maintain markers for all intended modules and ensure environments use the same detection configuration.

## 11. Takeaways

`@ApplicationModule` can be used as a marker for Spring Modulith to recognize a package as an application module. In Java, place the annotation in `package-info.java` of the package you want to mark. To only pick up annotated packages, configure `spring.modulith.detection-strategy=explicitly-annotated`; this strategy recognizes packages with `@ApplicationModule` or jMolecules' `@Module` annotation.

Distinguish between the default `direct-sub-packages` strategy and explicit detection: the default selects direct sub-packages of the application root, whereas the explicit strategy requires a marker. `@ApplicationModule` can simultaneously declare module metadata such as `allowedDependencies`, `displayName`, and `type`. After annotating, instantiate `ApplicationModules` to confirm modules are detected and run `verify()` to check boundaries. Choose explicit detection when it reflects the application's real package structure and helps the team control module ownership more clearly.

## References

- [Spring Modulith Reference — Fundamentals: Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `ApplicationModuleDetectionStrategy`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)

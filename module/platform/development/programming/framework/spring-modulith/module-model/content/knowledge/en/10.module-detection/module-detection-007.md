# Empty Modules and Packages Containing Only Technical Classes

Spring Modulith detects application modules primarily based on the application's package structure. Under the default strategy, every direct sub-package of the package containing the `@SpringBootApplication` class is treated as a module package. The framework does not automatically know that `orders` is a business capability while `config`, `mapper`, or `persistence` are merely technical packages. Consequently, a top-level package containing only configuration or helper classes can still be recognized as a module.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, it is important to place package boundaries in alignment with business responsibilities, then use `ApplicationModules` to inspect the discovered model. An empty folder in the IDE does not automatically become a module; Spring Modulith operates on the package structure and types found on the classpath. Conversely, even a single technical class in a direct sub-package is enough to make that package a module candidate under the default strategy.

## 1. The Default Detection Rule

The package containing the main application class is the root package. For example:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

With the structure above, Spring Modulith defaults to treating direct sub-packages of `com.acme.shop` as application modules:

```text
com.acme.shop                         // root package
├── ShopApplication.java
├── orders                            // module
├── inventory                         // module
└── customers                         // module
```

This is a structural rule, not a semantic analysis of package names. If `orders` holds order business logic, it is a sensible module. If `config` only holds Spring configuration, it still sits at the same level and can be detected as another module.

Deeper packages belong to their parent module by default:

```text
com.acme.shop
├── ShopApplication.java
└── orders                            // orders module
    ├── OrderManagement.java
    ├── application
    ├── domain
    ├── persistence
    ├── config
    └── internal
```

`orders.persistence`, `orders.config`, and `orders.internal` are packages inside the `orders` module; they do not automatically become sibling modules. Since Spring Modulith 1.3, a sub-package can become a nested application module if explicitly declared with `@ApplicationModule`. Without a nested module declaration, sub-packages remain part of the parent module.

## 2. Empty Folders vs. Packages with Metadata

A newly created `reports/` folder in the IDE containing no source types, `package-info.java`, or compiled metadata does not produce a visible Java package in the classpath model. Spring Modulith does not scan empty directories on disk to generate application modules automatically.

When a package has compiled sources or metadata, the situation changes:

- A class in `com.acme.shop.reports` makes the package one with types on the classpath. Under the default strategy, this direct sub-package is treated as a module, even if the sole class is just a technical helper.
- `package-info.java` can carry annotations and be compiled into `package-info.class`. `@ApplicationModule` declares module metadata; `@NamedInterface` marks a package as an exposed API of an existing module, not as a replacement for `@ApplicationModule` under the `explicitly-annotated` detection strategy.
- Under the `explicitly-annotated` strategy, a package annotated with `@ApplicationModule` or jMolecules `@Module` can be selected as a module base package, even if the package contains no ordinary service or domain classes.

Therefore, distinguish a package with nothing on the classpath from a module that has metadata without business code yet. The first case does not create a module just because a folder exists. The second case can be detected because the package is represented by classes or metadata.

## 3. Packages Containing Only Technical Classes Can Still Become Modules

Suppose the application has the structure:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   └── OrderService.java
├── inventory
│   └── InventoryService.java
├── config
│   └── WebConfiguration.java
├── mapper
│   └── OrderMapper.java
└── persistence
    └── JpaConfiguration.java
```

Under the default strategy, `config`, `mapper`, and `persistence` are also modules because they are direct sub-packages of the root package. Spring Modulith does not require a package to contain domain services, aggregates, or Spring beans to be recognized. Based solely on package structure, these technical packages are already candidate modules.

That can lead to an architectural model that does not reflect the business domain:

- Module reports display `config`, `mapper`, and `persistence` as functional units on par with `orders` and `inventory`.
- Business code may be considered dependent on separate technical modules, creating extra relationships to manage.
- `allowedDependencies` rules may have to declare technical dependencies that are really just internal details of a business capability.
- Module integration tests or architecture documentation may reflect technical package groupings instead of business capabilities.
- Modifying a mapper or persistence configuration can feel like modifying an independent module, even though the actual responsibility belongs to `orders` or `inventory`.

A package name does not determine architectural responsibility. Its position in the package tree is what matters to the default detection strategy.

## 4. Moving Technical Classes Inside Business Modules

If `OrderMapper` serves only orders, place it inside the `orders` module:

```text
com.acme.shop
├── ShopApplication.java
├── orders                            // orders module
│   ├── OrderManagement.java          // default API
│   ├── application
│   │   └── PlaceOrderService.java
│   ├── persistence
│   │   └── OrderRepository.java
│   ├── mapper
│   │   └── OrderMapper.java
│   └── config
│       └── OrderConfiguration.java
└── inventory                         // inventory module
    ├── InventoryOperations.java
    └── internal
        └── InventoryRepository.java
```

Now `orders.persistence`, `orders.mapper`, and `orders.config` belong to the `orders` module. They can collaborate internally per the module's design without creating extra top-level modules.

Practical rules:

- Technical classes serving a single business capability should reside in the module owning that capability.
- Repositories, entities, mappers, configurations, exceptions, and internal helpers should sit in appropriate sub-packages such as `internal`, `persistence`, `mapping`, or `config` inside the module.
- Only create a `shared` or `integration` module when it genuinely has a clear independent responsibility, contract, and lifecycle.
- Do not lump all technical classes of the entire system into one top-level package just because they share a technical category; doing so typically separates a business capability from its components.

## 5. When Does a Separate Technical Module Make Sense?

Not every technical package needs to be folded into a business module. A separate technical module can make sense if it provides a shared capability with a clear contract consumed by multiple modules.

For example, `identity` can be an independent business/technical module if it owns authentication, authorization, and identity policies. `messaging` can be a separate module if it manages message delivery with its own API and retry rules. `shared-kernel` can exist if the team clearly defines stable shared types and bounds their scope.

Ask yourself:

1. Does this package have an independently describable responsibility or capability?
2. Does it have an API that consumers genuinely need?
3. Does it own distinct rules, data, or an independent change lifecycle?
4. Can consumers depend on a stable contract rather than implementation helpers?
5. Does keeping it as a separate module make boundaries clearer?

If the answer is mainly "this is where mappers/configs/repositories go," that package is likely just an implementation part of another business module.

## 6. Inspecting Which Modules Spring Modulith Actually Detects

Do not guess from folder names. Build the model from the application class and list the identifiers along with base packages:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.stream()
    .map(module -> module.getIdentifier() + " -> "
        + module.getBasePackage().getName())
    .sorted()
    .forEach(System.out::println);
```

If the output contains entries like:

```text
config -> com.acme.shop.config
inventory -> com.acme.shop.inventory
mapper -> com.acme.shop.mapper
orders -> com.acme.shop.orders
```

then `config` and `mapper` have been modeled as modules. This is a signal to review the package arrangement: are those packages independent capabilities or merely technical classes belonging to another module?

You can check which module a specific package belongs to:

```java
var owner = modules.getModuleForPackage("com.acme.shop.orders.persistence")
    .orElseThrow();

System.out.println(owner.getIdentifier()); // orders
```

`getModuleForPackage()` is helpful when a deep package needs to be confirmed as an internal package of a particular module. After adjusting the structure, call `verify()` to re-check dependencies:

```java
modules.verify();
```

## 7. Choosing an Appropriate Detection Strategy

Spring Modulith offers three main approaches to determining module base packages.

### Default Strategy: Direct Sub-packages

This is the default choice. Every direct sub-package of the application package is treated as a module base package. This approach is simple and works well when the team organizes top-level packages by business capability.

There is no need to declare annotations on each module. Therefore, if a project has many technical packages at the top level, consider moving them into their owning modules or choosing a more explicit detection strategy.

### Detecting Only Annotated Packages

If you want to choose modules manually, configure:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

Then annotate module packages with `@ApplicationModule` in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.orders;
```

A technical package like `com.acme.shop.config` will not become a module merely because it is a direct sub-package, as long as it is not annotated with `@ApplicationModule` or jMolecules `@Module`.

This strategy makes detection intent more explicit, though the team must maintain annotations for every module. Annotated packages also need to be evaluated for responsibility; annotating every technical package does not make them good business modules.

### Creating a Custom `ApplicationModuleDetectionStrategy`

When project rules are more complex, you can write a custom strategy. For example, keeping direct sub-packages while excluding technical packages named `config`, `mapper`, and `persistence`:

```java
package com.acme.shop.architecture;

import java.util.Set;
import java.util.stream.Stream;

import com.tngtech.archunit.core.domain.JavaPackage;
import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;

public class BusinessModuleDetectionStrategy
        implements ApplicationModuleDetectionStrategy {

    private static final Set<String> TECHNICAL_PACKAGES =
        Set.of("config", "mapper", "persistence");

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage basePackage) {
        return ApplicationModuleDetectionStrategy.directSubPackage()
            .getModuleBasePackages(basePackage)
            .filter(candidate -> !TECHNICAL_PACKAGES.contains(
                candidate.getRelativeName()
            ));
    }
}
```

Register the class in `application.properties`:

```properties
spring.modulith.detection-strategy=com.acme.shop.architecture.BusinessModuleDetectionStrategy
```

This is only an example by package name. In a real project, you might use an allowlist of business capabilities or check metadata instead of a blacklist. A blacklist can miss new technical packages if the team forgets to update it; an allowlist may require updates whenever adding a module. Choose a rule the team can maintain and test.

## 8. Is Excluding Packages from Inspection a Good Fix?

`ApplicationModules.of(...)` has an overload accepting a predicate to exclude classes or packages from inspection. Example from Spring Modulith documentation:

```java
import com.tngtech.archunit.core.domain.JavaClass;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(
    ShopApplication.class,
    JavaClass.Predicates.resideInAPackage("com.acme.shop.db..")
);
```

The package matcher `com.acme.shop.db..` matches the `db` package and its sub-packages. This mechanism is suitable when code lies outside the architectural scope the team wants to verify, such as adapters or code managed as a separate library.

Do not use exclusion to hide a business package or internal technical dependencies of the application. When excluding classes from inspection, the team also loses the ability to detect certain dependencies originating from those classes. If a package is merely placed at the wrong level, moving it into its owning module or adjusting the detection strategy usually expresses architectural intent better.

## 9. Checklist for Handling Empty or Technical Modules

When `ApplicationModules` displays a module with no clear business content, check in order:

1. Identify the base package and its position relative to the application root package.
2. List the types in that package and classify them as domain, application, infrastructure, configuration, or helper.
3. If the package only holds technical classes serving one capability, move them into a sub-package of the owning business module.
4. If the technical module has an independent responsibility and API, keep it as a module and intentionally expose its contract.
5. If annotation-based control is needed, consider `explicitly-annotated`.
6. If a custom detection convention is used, implement `ApplicationModuleDetectionStrategy` and test that strategy.
7. Re-list `ApplicationModules` to confirm the new model reflects the intended boundaries.
8. Run `ApplicationModules.verify()` to check dependencies after reorganizing packages.

## 10. Common Misconceptions

- **"Only packages with business services are detected."** The default strategy relies on direct sub-packages, without classifying classes by business meaning.
- **"Empty folders in the IDE automatically create modules."** Folders without types or package metadata on the classpath are insufficient to create a module in the model.
- **"A package with only `@Configuration` is not a module."** If it is a direct sub-package, it can still be detected by default.
- **"Every sub-package is a module."** Only direct sub-packages of the root package are modules under the default strategy; deeper packages belong to the parent module unless declared as nested modules.
- **"Renaming `config` to `infrastructure` will fix it."** If it remains directly beneath the root package, the new package can still be detected as a module.
- **"Using `explicitly-annotated` is enough for good boundaries."** Annotations determine which packages are modules; the team must still choose modules based on coherent responsibilities and contracts.
- **"Excluding packages is always safe."** Exclusion narrows the inspected code scope and can hide dependencies that need to be managed.

## Conclusion

A business-empty module or a package containing only technical classes is usually a sign to review package organization. By default, Spring Modulith recognizes direct sub-packages of the root package as modules without evaluating whether they contain business capabilities. Place technical classes inside their owning modules, keep a separate technical module only when it has an independent responsibility and API, or use `explicitly-annotated`/a custom `ApplicationModuleDetectionStrategy` when project structure demands different detection rules. Always inspect the actual model with `ApplicationModules` before relying on it for architectural verification.

## References

- [Spring Modulith — Fundamentals: Simple and Advanced Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — ApplicationModuleDetectionStrategy API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [ArchUnit — JavaPackage API](https://www.javadoc.io/doc/com.tngtech.archunit/archunit/latest/com/tngtech/archunit/core/domain/JavaPackage.html)

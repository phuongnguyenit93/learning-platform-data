# Migrating from default detection to explicit detection

By default, Spring Modulith detects application modules by treating direct sub-packages of the package containing the `@SpringBootApplication` class as modules. This works well when top-level packages are already organized by business capabilities. When an application has many technical packages at the same level, or when the team wants exact control over which packages are modules, you can switch to the `explicitly-annotated` strategy.

With the explicit strategy, Spring Modulith only selects packages annotated with `@ApplicationModule` or jMolecules' `@Module` annotation as module base packages. The migration must be planned carefully: inventory the current model, annotate all desired modules, enable the new strategy, and then re-verify modules, dependencies, and module tests. If an annotation is missed, a package that used to be a module can disappear from the architectural model.

Within **SPRING_MODULITH_MODULE_MODEL**, explicit detection helps the team clearly define business boundaries and public APIs in a Spring Boot application. This strategy controls how Spring Modulith recognizes modules; it does not replace Spring Boot's component scanning and does not automatically alter how the application instantiates beans.

## 1. Differences between default detection and explicit detection

Suppose the application has the root package `com.acme.shop`:

```text
com.acme.shop
├── ShopApplication.java
├── orders
├── inventory
├── customers
├── config
├── mapper
└── persistence
```

With the default strategy, all direct sub-packages are treated as module base packages if they are present on the analyzed classpath. Consequently, `orders`, `inventory`, `customers`, as well as `config`, `mapper`, and `persistence` can all be detected as modules. Spring Modulith does not classify a package based on whether it contains business logic or only technical classes.

With `explicitly-annotated`, a package only becomes a module if it is annotated with `@ApplicationModule` or jMolecules' `@Module`. If the team annotates only `orders`, `inventory`, and `customers`, the `config`, `mapper`, and `persistence` packages are no longer separate modules. Those classes can still be scanned and used by Spring Boot; they simply no longer form independent application module boundaries in the Modulith model.

| Characteristic | Default detection | Explicit detection |
|---|---|---|
| Module selection | Direct sub-packages of the application root | Packages with `@ApplicationModule` or jMolecules' `@Module` |
| Annotation required on each module | No | Yes |
| Technical packages at direct level | Can become modules | Do not become modules unless annotated |
| Boundary control | Relies heavily on package arrangement | Module intent is declared directly |
| Maintenance effort | Fewer declarations | Must maintain annotations when adding or changing modules |

## 2. Inventory the current model before migrating

Do not enable the new strategy before knowing which modules default detection currently produces. Build the model from the application class and list identifiers along with base packages:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.stream()
    .map(module -> module.getIdentifier() + " -> "
        + module.getBasePackage().getName())
    .sorted()
    .forEach(System.out::println);
```

Example output:

```text
config -> com.acme.shop.config
customers -> com.acme.shop.customers
inventory -> com.acme.shop.inventory
mapper -> com.acme.shop.mapper
orders -> com.acme.shop.orders
persistence -> com.acme.shop.persistence
```

From this list, categorize each package:

- **Business modules to keep:** `orders`, `inventory`, `customers`.
- **Technical packages belonging to a module:** `mapper`, `persistence`, or `config` if they only serve a specific capability.
- **Truly shared modules:** a package like `identity`, `messaging`, or `audit` may remain a separate module if it owns an independent responsibility and API.

Record which modules are used by consumers, which dependencies are declared, and which tests bootstrap by module name. This list serves as the baseline to compare against after migrating.

## 3. Annotating each module with @ApplicationModule

With explicit detection, place `@ApplicationModule` in `package-info.java` of each module package. For example, `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.orders;
```

`inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.inventory;
```

`customers/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.customers;
```

`@ApplicationModule` marks the package as a module base package. You can add metadata directly on the annotation when needed, such as an identifier or dependency rules:

```java
@org.springframework.modulith.ApplicationModule(
    id = "orders",
    displayName = "Order Management",
    allowedDependencies = "inventory::api"
)
package com.acme.shop.orders;
```

There is no need to declare `id` if the default module name is already suitable. Only add metadata that is genuinely needed, and ensure `allowedDependencies` values reference the exact identifiers and named interfaces of target modules.

You can use jMolecules' `@Module` instead of `@ApplicationModule` as the explicit detection marker if the project already uses that annotation. In a new project, or when you only need Spring Modulith's detection capabilities, `@ApplicationModule` is usually the more direct and straightforward choice.

Note that `@NamedInterface` does not replace `@ApplicationModule` under this strategy. `@NamedInterface` marks an API package inside an already identified module; it is not an annotation for selecting a module base package for explicit detection.

## 4. Moving technical packages out of the module list

Suppose `mapper` and `persistence` only serve orders. Instead of marking them as modules, place the classes inside the owning module:

```text
com.acme.shop
├── ShopApplication.java
├── orders                              // @ApplicationModule
│   ├── package-info.java
│   ├── OrderManagement.java
│   ├── mapper
│   │   └── OrderMapper.java
│   ├── persistence
│   │   └── OrderRepository.java
│   └── internal
│       └── OrderPolicy.java
├── inventory                           // @ApplicationModule
│   ├── package-info.java
│   ├── api
│   │   ├── package-info.java
│   │   └── InventoryOperations.java
│   └── internal
│       └── InventoryRepository.java
└── customers                           // @ApplicationModule
    ├── package-info.java
    └── CustomerManagement.java
```

The `orders.mapper` and `orders.persistence` packages lack `@ApplicationModule`, so they belong to the `orders` module instead of becoming separate modules. This keeps the model aligned with business capabilities and keeps technical implementations inside their owning module.

Do not delete or move packages just to shorten the module list. If `messaging` truly has its own contracts, retry policies, and lifecycle, it may deserve to be an annotated module. The decision should be based on ownership and responsibility, not package names alone.

## 5. Enabling explicitly-annotated

Once you have annotated the modules to keep, configure the detection strategy in `application.properties`:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

Or in `application.yml`:

```yaml
spring:
  modulith:
    detection-strategy: explicitly-annotated
```

When building `ApplicationModules` from the application class, Spring Modulith uses this strategy to determine module base packages. Ensure the configuration is active in the exact profile and environment used to run architectural tests.

If the project previously had a custom `ApplicationModuleDetectionStrategy` configured, review it and decide explicitly whether to replace it with `explicitly-annotated` or continue using the custom strategy. Do not assume two strategies are automatically combined.

## 6. Checking packages that are no longer modules

After enabling explicit detection, re-run the module listing code:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.stream()
    .map(module -> module.getIdentifier() + " -> "
        + module.getBasePackage().getName())
    .sorted()
    .forEach(System.out::println);
```

Expected output might look like:

```text
customers -> com.acme.shop.customers
inventory -> com.acme.shop.inventory
orders -> com.acme.shop.orders
```

If `config`, `mapper`, or `persistence` no longer appear, that means they are no longer independent modules under the explicit model. The classes inside still belong to the application; Spring Boot's component scanning still operates according to its own scan scope configuration.

Verify whether technical packages are placed inside an owning module. An unannotated package can be treated as part of an appropriate parent module, but if it sits outside all module base packages, it may not be managed as a module. Do not let an important business package disappear from the model simply due to a missing annotation.

## 7. Reviewing dependencies and module tests

Changing the module list can change the meaning of dependencies. For example, if `mapper` was previously a module and `orders` declared a dependency on it, once `mapper` becomes an internal package of `orders`, that dependency is no longer relevant and needs to be removed or redesigned.

Check the following locations:

| Location | What to verify |
|---|---|
| `@ApplicationModule(allowedDependencies = ...)` | Only references modules and named interfaces that still exist |
| `ApplicationModules.getModuleByName(...)` | Module names remain valid after changing detection |
| `ApplicationModuleTest(module = ...)` | Module tests target modules that are detected |
| `ApplicationModuleTest(extraIncludes = ...)` | Modules added to the test slice still exist and are needed |
| `@Modulithic(sharedModules = ...)` | The shared modules list does not contain packages removed from the model |
| Architecture tests and reports | Expectations for module counts, names, and packages are updated |

For example, if `orders` only uses the `api` interface of `inventory`, keep the dependency:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.acme.shop.orders;
```

And annotate the named interface in the `inventory/api` package:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
```

Explicit detection only changes how module base packages are found. API and dependency rules still need to be designed, declared, and verified as before.

## 8. Verifying with ApplicationModules.verify()

After updating annotations and configuration, run the architecture verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` helps catch invalid dependencies and dependency cycles under the new model. However, the test is only meaningful when it runs with the same detection configuration the application uses. If tests run in a different profile or construct the model with different configuration, results may not reflect the intended runtime structure.

It is good practice to add tests confirming that key modules are detected:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionTests {

    @Test
    void detectsBusinessModulesExplicitly() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("inventory")).isPresent();
        assertThat(modules.getModuleByName("customers")).isPresent();
        assertThat(modules.getModuleByName("mapper")).isEmpty();
    }
}
```

This test guards both sides: business modules must be present and technical packages must no longer be independent modules. Adjust assertions to match your project's actual structure.

## 9. Risks of incomplete migration

### Missing annotations

If you forget to annotate `inventory`, that module no longer appears in the explicit model. Dependencies on `inventory::api`, `getModuleByName("inventory")` lookups, or module tests may fail.

### Annotating too many packages

If the team adds `@ApplicationModule` to every technical package, the module list remains fragmented. Explicit detection grants explicit choice, but it does not automatically determine the right business boundaries.

### Confusing Named Interfaces with module markers

Annotating `inventory.api` with `@NamedInterface("api")` only exposes the API package of the `inventory` module; it does not replace `@ApplicationModule` on the `inventory` root package when using `explicitly-annotated`.

### Forgetting test or profile configuration

The application might use explicit detection at runtime while tests build the model with different configuration. Check property sources, profiles, and how `ApplicationModules` is constructed in tests.

### Assuming component scanning changes with the detection strategy

Spring Modulith's detection strategy only determines which packages are application modules. `@SpringBootApplication` and Spring Boot's component scanning still follow the root package or separate scan configurations. A class can still be instantiated as a Spring bean even if its containing package is not an independent module.

## 10. Recommended migration workflow

You can carry out the migration in the following steps:

1. **Capture a baseline.** Use `ApplicationModules` to list module identifiers and base packages under the default strategy.
2. **Classify packages.** Identify business modules, genuinely shared modules, and technical packages serving only another module.
3. **Adjust packages if needed.** Move mappers, persistence, config, and helpers into their owning module when they are implementation details.
4. **Annotate modules to keep.** Create `package-info.java` and add `@ApplicationModule` to each desired module base package; check nested modules if the project uses them.
5. **Enable explicit detection.** Set `spring.modulith.detection-strategy=explicitly-annotated` in the configuration used by both the application and tests.
6. **Compare the module list.** Confirm business modules still appear and expected technical packages have dropped out of the module list.
7. **Update dependencies and tests.** Fix `allowedDependencies`, module lookups, module tests, shared modules, and related assertions.
8. **Run verification.** Execute `ApplicationModules.verify()` and module integration tests.
9. **Document the convention.** Guide the team to add `@ApplicationModule` when creating new modules so packages are not omitted from the model.

In large systems, you can work region by region on a separate refactoring branch. However, before enabling explicit detection in the main configuration, ensure all intended modules are annotated; otherwise, the model will be incomplete.

## 11. Post-migration checklist

- [ ] Every intended business module has `@ApplicationModule` or jMolecules' `@Module`.
- [ ] Technical packages are no longer unintentionally detected as separate modules.
- [ ] `@NamedInterface` is only used to expose APIs inside already detected modules.
- [ ] `allowedDependencies` only references modules and named interfaces that still exist.
- [ ] Calls to `getModuleByName()` use the right identifiers.
- [ ] `ApplicationModuleTest`, `extraIncludes`, and `sharedModules` have been reviewed.
- [ ] Runtime and tests use the same intended detection strategy.
- [ ] `ApplicationModules.verify()` passes.
- [ ] Tests exist confirming required modules and packages that should not be modules.
- [ ] The workflow for creating new modules mentions the required annotation.

## Conclusion

Migrating to `explicitly-annotated` shifts module selection from the direct sub-package convention to deliberate declaration via `@ApplicationModule` or jMolecules' `@Module`. Before enabling the new strategy, inventory the default model, separate business modules from technical packages, and annotate all modules to retain. After switching, re-verify the module list, dependencies, module tests, and runtime configuration; use `ApplicationModules.verify()` alongside module detection tests to ensure the new model accurately reflects the intended architecture. Explicit detection makes intent clearer, though boundary quality still depends on how the team assigns responsibilities and APIs to each module.

## References

- [Spring Modulith — Fundamentals: Application Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — ApplicationModuleDetectionStrategy API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)

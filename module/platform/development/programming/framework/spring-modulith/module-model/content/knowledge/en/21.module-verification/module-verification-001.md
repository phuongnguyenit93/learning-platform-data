# What Does `ApplicationModules.verify()` Check?

Spring Modulith provides `ApplicationModules.verify()` to check the architectural rules of application modules in a Spring Boot application. This method analyzes the module model detected from packages and Java type references, then checks whether any dependencies violate module boundaries.

The core checks focus on three groups: dependency cycles between modules, access to another module's internal packages, and dependencies not listed in the `allowedDependencies` whitelist when a module declares one. As a result, the development team can turn decisions about business boundaries, public APIs, and dependency directions into automated checks in the test suite.

In `SPRING_MODULITH_MODULE_MODEL`, `ApplicationModules.verify()` is the step that verifies the structure of a modular monolith. It checks the static architectural model of the application; Spring context tests and business tests are still required to confirm runtime behavior.

## 1. `ApplicationModules` Builds the Model Before Verifying

`ApplicationModules` represents the model of application modules detected in an application. You typically create the model from the Spring Boot main application class:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

The `ShopApplication` class provides the starting point for Spring Modulith to determine the root package and analyze the packages belonging to the application. The configured detection strategy determines which packages are recognized as application modules, for example `direct-sub-packages` or `explicitly-annotated`.

After creating the model, you can inspect the list of modules:

```java
modules.forEach(System.out::println);
```

Then invoke:

```java
modules.verify();
```

`verify()` checks the rules against the constructed model. Therefore, the result depends on the root package, the analyzed classpath, the detection strategy, package metadata, and any exclusion options used when creating `ApplicationModules`.

## 2. Three Main Rule Groups

With a standard module configuration, `ApplicationModules.verify()` checks the following key architectural concerns:

| Check group | Question verified | Violation example |
|---|---|---|
| Acyclic dependencies | Do the modules form a dependency cycle? | `order → inventory → catalog → order` |
| Module encapsulation | Does a module access an unexposed internal package of another module? | `order` imports `inventory.internal.InventoryRepository` while `inventory` is closed |
| Allowed dependencies | Is a direct dependency in the declared `allowedDependencies`? | `order` only allows `inventory` but directly references `payment` |

These groups complement one another. A dependency might not form a cycle yet still access an internal package. A dependency might go through a public API yet still be outside the consumer's whitelist. `verify()` helps detect each kind of violation on the same model.

## 3. Checking Dependency Cycles Between Modules

The dependency graph between application modules is a directed graph. If code in module `A` references a type in module `B`, we represent the edge `A → B`.

An acyclic graph allows following dependencies without returning to the starting module. For example:

```mermaid
flowchart LR
    Order["order"] --> Inventory["inventory"]
    Inventory --> Catalog["catalog"]
    Order --> Payment["payment"]
```

This graph has no path returning to the starting module, so it does not form a dependency cycle.

Conversely:

```mermaid
flowchart LR
    Order["order"] --> Inventory["inventory"]
    Inventory --> Catalog["catalog"]
    Catalog --> Order
```

The chain `order → inventory → catalog → order` is a cycle. A cycle can involve two modules or span multiple modules. `verify()` inspects the module graph and fails if it detects a dependency cycle.

A cycle here is a relationship between application modules, not necessarily a circular dependency between two Spring beans. For example, a DTO type in `catalog` referencing a type in `order` can also create an architectural edge, even if no services inject each other.

## 4. Checking Access to Internal Packages

An application module is closed by default. The module's root package is the default API package; unexposed sub-packages belong to the internal part.

For example, the `inventory` module:

```text
com.example.shop.inventory
├── InventoryAvailability.java
└── internal
    ├── DefaultInventoryAvailability.java
    └── InventoryRepository.java
```

The `order` module should reference `InventoryAvailability` in the root package. If it directly imports `InventoryRepository` from `inventory.internal`, `verify()` will detect internal package access when `inventory` is closed and that package has not been exposed.

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.internal.InventoryRepository;

class PlaceOrderService {

    private final InventoryRepository repository;

    PlaceOrderService(InventoryRepository repository) {
        this.repository = repository;
    }
}
```

The `InventoryRepository` class may be declared `public`, and the Java compiler will still allow the import. However, Java visibility does not replace Spring Modulith encapsulation. A `public` type in an internal package still does not automatically become part of the module's public API.

This rule applies to every unexposed sub-package, not only packages named `internal`. Packages such as `persistence`, `repository`, `application`, or `adapter` are also internal if they sit under a closed module without exposure metadata.

## 5. Named Interfaces Count as Exposed APIs

If a module needs to share a sub-package, it can expose that package using `@NamedInterface`.

The provider `inventory` annotates the `spi` package:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

The shared type resides in this package:

```java
package com.example.shop.inventory.spi;

public interface StockReservation {

    boolean reserve(String sku, int quantity);
}
```

A consumer module can reference that named interface. If using a whitelist, declare:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.order;
```

Once the provider has exposed `spi`, dependencies on types belonging to this named interface are not treated as internal package access. Other unexposed sub-packages remain protected.

`@NamedInterface` does not create a new application module. It opens a named API surface inside the provider module.

## 6. Checking `allowedDependencies`

A module can declare a whitelist to restrict which modules or named interfaces it is allowed to depend on directly. The whitelist is placed on the consumer side in `@ApplicationModule`.

For example, `order` is only allowed to use the root package API of `inventory` and the `processing` named interface of `payment`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory",
        "payment::processing"
    }
)
package com.example.shop.order;
```

If code in `order` creates a direct dependency on `catalog`, that dependency is not in the whitelist and will be reported as a violation by the check.

Some commonly used syntaxes:

| Value | Allowed scope |
|---|---|
| `"inventory"` | Root package API of module `inventory` |
| `"inventory::spi"` | Named interface `spi` of `inventory` |
| `"inventory::*"` | All named interfaces of `inventory`, excluding the root package API |
| `"inventory::**"` | Root package API and all named interfaces of `inventory` |

If a module does not declare `allowedDependencies`, this attribute does not create an explicit whitelist to restrict dependencies. Other rules such as encapsulation and dependency cycles are still checked.

## 7. Transitive Dependencies Are Not Direct Dependencies

Consider the graph:

```mermaid
flowchart LR
    Order["order"] --> Inventory["inventory"]
    Inventory --> Catalog["catalog"]
    Catalog --> Pricing["pricing"]
```

If `order` only directly references `inventory`, then `catalog` and `pricing` are transitive dependencies through intermediate modules. The whitelist of `order` does not need to list `catalog` and `pricing` merely because they appear in an indirect path.

If `order` code starts directly referencing types in `catalog`, the graph gains a new edge `order → catalog`. The new dependency must be evaluated against `order`'s whitelist and architectural intent.

This ensures `allowedDependencies` reflects the direct relationships a module actually uses. It is not a list of every module reachable from the current module.

## 8. Writing Architectural Tests with `ApplicationModules.verify()`

Typically, `verify()` is called in a JUnit test so that every run of the test suite checks module boundaries:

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

If the model violates one or more rules, the `verify()` call fails the test and reports the detected architectural violations. Inspect the error message to identify the source module, target module, and the type or package causing the dependency.

You can place this test in the application's test source set. Because this is a code model check, it normally does not need to start the full Spring `ApplicationContext`.

### Organizing Shared Test Helpers

If multiple tests need the same model, you can create a helper:

```java
final class ModuleArchitecture {

    private ModuleArchitecture() {
    }

    static ApplicationModules modules() {
        return ApplicationModules.of(ShopApplication.class);
    }
}
```

The test still calls:

```java
@Test
void verifiesModuleStructure() {
    ModuleArchitecture.modules().verify();
}
```

Use the same root application class and the same intentional detection/exclusion configuration. If tests accidentally analyze different root packages or classpath scopes, they may verify different models.

## 9. Reading and Handling Verification Failures

When `verify()` fails, do not rush to add `OPEN`, widen the whitelist, or exclude packages. First, identify the type of violation.

| Symptom | Question to check | Common resolution |
|---|---|---|
| Dependency cycle | Which path loops back to the starting module? | Remove the back edge, move the contract to the proper owning module, or use an appropriate event |
| Access to internal package | Which sub-package of the provider is the consumer referencing? | Switch to the root API package or expose the right package with `@NamedInterface` |
| Dependency not allowed | Which module outside the whitelist does the consumer directly depend on? | Check whether the dependency is intentional; if so, declare the permitted module/interface |
| Named interface mismatch | Has the provider annotated the right package and interface name? | Check `package-info.java`, the `@NamedInterface` name, and the module identifier |

When multiple errors appear, fix them according to the architectural root cause. A single change can eliminate multiple violations at once, but it can also reveal another dependency previously masked by the first error.

## 10. What `verify()` Does Not Check

`ApplicationModules.verify()` is a static architectural check at the application module level. It does not replace all other types of tests.

| Aspect | Does `ApplicationModules.verify()` confirm it? | Appropriate check |
|---|---:|---|
| Dependency cycles between application modules | Yes | `ApplicationModules.verify()` |
| Unauthorized access to internal packages | Yes | `ApplicationModules.verify()` |
| Dependencies outside the declared whitelist | Yes | `ApplicationModules.verify()` |
| Spring beans are component-scanned and registered successfully | No | Spring context test |
| Constructor injection finds a matching bean at runtime | No | `@SpringBootTest` or context test |
| Business rules produce the correct result | No | Unit test or business integration test |
| Repositories access the database properly | No | Persistence/integration test |
| HTTP endpoints work properly | No | Web integration test |
| Maven/Gradle library dependencies resolve properly | No | Build tool and dependency checks |

For example, `verify()` may accept a valid architectural dependency on the `InventoryAvailability` interface, yet the Spring context can still fail to start if no bean implements that interface. Conversely, Spring can inject a bean successfully even when a consumer module imports a disallowed internal package; a context test does not replace module verification.

## 11. Model Scope Affects the Results

`verify()` only checks the modules and Java types present in the constructed `ApplicationModules` model. Therefore, you need to configure the analysis scope accurately:

- **Root application class:** choose the right application class to determine the root package.
- **Detection strategy:** use a strategy matching how packages are organized, such as `direct-sub-packages` or `explicitly-annotated`.
- **Package metadata:** ensure `@ApplicationModule` and `@NamedInterface` are declared on the proper packages and compiled.
- **Classpath:** the classes to verify must be present in the analyzed classpath scope.
- **Ignored predicate:** if a predicate excluding classes/packages is passed to `ApplicationModules.of(...)`, matching types do not participate in inspection.

If a package is not detected as a module or a type is excluded from inspection, `verify()` cannot guarantee relationships within that scope. Therefore, do not treat a passing test as proof that every source file in the repository has been verified; confirm that the model covers the exact part of the application you intend to protect.

## 12. Distinguishing Verification from Other Mechanisms

Several annotations and tools have similar names or purposes but solve different problems:

| Mechanism | Role |
|---|---|
| `ApplicationModules.of(...).verify()` | Verifies structure and dependencies between application modules |
| `@ApplicationModule` | Declares module metadata, module type, and allowed dependencies |
| `@NamedInterface` | Exposes a sub-package as a named API group |
| `@SpringBootTest` | Initializes a Spring context to test bean wiring and runtime configuration |
| ArchUnit rules | Defines custom architectural rules beyond the built-in module rules |

`ApplicationModules.verify()` is built on Spring Modulith's architectural analysis and ArchUnit. If a project needs custom rules, you can add dedicated ArchUnit tests; do not assume `verify()` automatically understands internal team conventions that have not been modeled.

## 13. Combined Architecture Test Example

A test suite can place module verification alongside other tests:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void applicationModulesRespectTheirBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

After the architectural test, the team can add a context test for integration flows across modules:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ApplicationContextTests {

    @Test
    void applicationContextStarts() {
        // The context must be created successfully before the test runs.
    }
}
```

These two tests have different goals: the first verifies module relationships; the second verifies that the application can start with the current bean configuration. Business tests are still needed to verify actual processing outcomes.

## 14. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| `verify()` only checks dependency cycles | It also checks internal package access and disallowed dependencies when a whitelist is declared. |
| Compiling code means module boundaries are valid | The Java compiler does not enforce Spring Modulith encapsulation rules. |
| A `public` class in a sub-package is always public API | An unexposed sub-package remains internal to a closed module. |
| Having `allowedDependencies` allows importing any package of the provider | Whitelisting and API exposure are two separate conditions. |
| Transitive dependencies must be listed in the whitelist | The whitelist focuses on direct dependencies of the consumer module. |
| `verify()` starts the Spring context | It is an architectural model check; use a context test to verify bean wiring. |
| A passing verify test proves business logic is correct | Unit tests and integration tests are needed for business behavior. |
| `verify()` checks every source file in the repository | It only checks the constructed model and classpath scope; detection/exclusions affect that scope. |
| Changing a module to `OPEN` fixes every error | Open changes encapsulation; it does not fix dependency cycles or all whitelist violations. |

## 15. Checklist for Introducing `ApplicationModules.verify()` into a Project

- [ ] Choose the right application class as the root for the model.
- [ ] Confirm the detection strategy recognizes the application modules properly.
- [ ] Check package metadata of modules and named interfaces.
- [ ] Review ignored predicates if any classes/packages are excluded.
- [ ] Create a JUnit test calling `ApplicationModules.of(...).verify()`.
- [ ] Confirm there are no dependency cycles between modules.
- [ ] Confirm modules do not access unexposed internal packages of providers.
- [ ] Confirm direct dependencies comply with `allowedDependencies` when declared.
- [ ] Fix architectural root causes instead of relaxing rules just to make tests pass.
- [ ] Add Spring context tests to verify bean registration and injection.
- [ ] Add unit/integration tests for business behavior and persistence as needed.
- [ ] Run verification over the full module scope in CI.

## 16. Conclusion

`ApplicationModules.verify()` enforces the core architectural rules of the application module model: dependencies between modules do not form cycles, modules do not access unexposed internal packages of other modules, and direct dependencies comply with `allowedDependencies` when a whitelist is declared.

For reliable results, build the model from the right root application class, use an appropriate detection strategy, and ensure package metadata and classpath cover the code that needs checking. Include `verify()` in your test suite to safeguard module boundaries across changes. At the same time, use Spring context tests and business tests to verify bean wiring, runtime configuration, and application behavior—things static architectural verification cannot replace.

## References

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — `ApplicationModules` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — `ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)

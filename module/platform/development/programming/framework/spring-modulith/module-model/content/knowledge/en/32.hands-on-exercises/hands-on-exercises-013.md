# Testing the Model After Renaming a Package

Renaming an application module's package is a source-code refactoring operation, yet it can also alter the module model detected by Spring Modulith. After moving a package, you must verify that the module is still discovered under the expected root, its logical identifier remains unchanged, its named interfaces remain exposed, and the dependency graph is still valid.

In this hands-on exercise, you will move the order module from `com.acme.shop.order` to `com.acme.shop.orders`. Because the module already has an explicit logical identifier `order-management`, consumers continue referencing `order-management::events`. You will write architecture tests using `ApplicationModules` to verify the module model after refactoring.

After completing this exercise, you will be able to:

- Move a module package and update package declarations and imports.
- Keep logical identifiers stable during a package rename.
- Verify module detection and the new base package.
- Look up modules by identifier and by type.
- Verify named interfaces and `allowedDependencies` via `verify()`.
- Diagnose errors caused by stale package metadata or broken dependency references.
- Keep architecture tests in your test suite to safeguard future refactorings.

## 1. Practice Scenario

The shop application has three modules:

| Module | Responsibility | Inter-module contract |
|---|---|---|
| `catalog` | Manage products | `catalog::api` |
| `order` / `orders` | Create orders and publish order events | `order-management::events` |
| `inventory` | Track stock and reserve items | Consumes events from `order-management::events` |

The development team wants to rename package `com.acme.shop.order` to `com.acme.shop.orders` to align plural naming conventions with the other modules. The module already carries the explicit identifier `order-management`.

Before refactoring:

~~~text
com.acme.shop
├── ShopApplication.java
├── catalog
│   └── api
├── order
│   ├── package-info.java
│   ├── OrderService.java
│   └── events
│       ├── package-info.java
│       └── OrderPlaced.java
└── inventory
    ├── package-info.java
    └── InventoryListener.java
~~~

After refactoring:

~~~text
com.acme.shop
├── ShopApplication.java
├── catalog
│   └── api
├── orders
│   ├── package-info.java
│   ├── OrderService.java
│   └── events
│       ├── package-info.java
│       └── OrderPlaced.java
└── inventory
    ├── package-info.java
    └── InventoryListener.java
~~~

The package changes from `com.acme.shop.order` to `com.acme.shop.orders`. The logical identifier stays `order-management`, the named interface stays `events`, and the inventory module continues to use `order-management::events`.

Code-level dependency graph:

~~~mermaid
flowchart LR
    inventory["inventory"] -->|"order-management::events"| orders["orders"]
    orders -->|"catalog::api"| catalog["catalog"]
~~~

This graph is acyclic. `inventory` depends on the event type owned by `orders`; `orders` depends on the product API exposed by `catalog`.

## 2. Preparing Test Dependencies

This example uses Maven. Import the Spring Modulith BOM and declare the core and test starters:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>2.2.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-core</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Specifically:

- `spring-modulith-starter-core` provides the module model and structure analysis APIs.
- `spring-modulith-starter-test` provides module testing utilities if extending the exercise to `@ApplicationModuleTest`.
- `spring-boot-starter-test` provides JUnit and AssertJ for architecture tests.

If your project already manages the BOM in a parent POM or build convention, keep the existing configuration and simply ensure all Modulith dependencies share the same version train.

## 3. Confirming the Application Root

The Spring Boot application class sits in root package `com.acme.shop`:

~~~java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

Under the default `direct-subpackages` detection strategy, Spring Modulith discovers the direct subpackages `catalog`, `order` or `orders`, and `inventory` as modules. When moving the package, keep it beneath this root so detection scope does not change.

If you simultaneously move a module to a different root package, revisit `@Modulithic(additionalPackages = ...)`, the detection strategy, and the class passed to `ApplicationModules.of(...)`. This exercise only renames a module's package within the same application root.

## 4. Recording Metadata Before Moving

Assume the old `com.acme.shop.order` package already declared a stable identifier:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "order-management"
)
package com.acme.shop.order;
~~~

Named interface containing the event:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
~~~

The inventory module references the event contract:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "order-management::events"
)
package com.acme.shop.inventory;
~~~

The orders module uses catalog's public API:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "order-management",
        allowedDependencies = "catalog::api"
)
package com.acme.shop.order;
~~~

Catalog's API package is exposed via a named interface:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.catalog.api;
~~~

Minimal contract consumed by orders:

~~~java
package com.acme.shop.catalog.api;

import java.util.Optional;

public interface ProductCatalog {

    Optional<String> findById(String productId);
}
~~~

Record the pre-refactoring values:

| Attribute | Before refactoring |
|---|---|
| Base package | `com.acme.shop.order` |
| Identifier | `order-management` |
| Named interface | `events` |
| Consumer | `inventory` |
| Dependency reference | `order-management::events` |

If a module does not yet have an explicit `id`, decide on a stable identifier before moving the package. If it relies on the default identifier, a package rename can change the module's name and force consumers to update dependency references. Adding `id` is a metadata decision; it does not move source files by itself.

## 5. Moving the Package and Updating Metadata

Move the entire contents of the module from:

~~~text
src/main/java/com/acme/shop/order/
~~~

to:

~~~text
src/main/java/com/acme/shop/orders/
~~~

Including:

- The module's `package-info.java`.
- `OrderService.java` and any types in the root package.
- The `events` subpackage along with its named interface `package-info.java`.
- Any other subpackages belonging to the module.

After moving, update the module's package declaration:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "order-management",
        allowedDependencies = "catalog::api"
)
package com.acme.shop.orders;
~~~

Update the named interface:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

Keep inventory's package metadata unchanged:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "order-management::events"
)
package com.acme.shop.inventory;
~~~

No change to the dependency reference is needed because inventory uses the logical identifier `order-management`, not the package name `com.acme.shop.order`. Since the event class's package name changed, Java imports in consumers still have to be updated.

## 6. Updating Types and Imports After Moving

The `OrderPlaced` event resides in the new package:

~~~java
package com.acme.shop.orders.events;

public record OrderPlaced(
        String orderId,
        String productId,
        int quantity
) {
}
~~~

The orders service uses catalog's public API:

~~~java
package com.acme.shop.orders;

import com.acme.shop.catalog.api.ProductCatalog;
import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;

public class OrderService {

    private final ProductCatalog catalog;
    private final ApplicationEventPublisher events;

    public OrderService(
            ProductCatalog catalog,
            ApplicationEventPublisher events
    ) {
        this.catalog = catalog;
        this.events = events;
    }

    public void placeOrder(String productId, int quantity) {
        catalog.findById(productId)
                .orElseThrow();

        events.publishEvent(
                new OrderPlaced("order-100", productId, quantity)
        );
    }
}
~~~

The listener in inventory must import the event from the new package:

~~~java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class InventoryListener {

    @EventListener
    void on(OrderPlaced event) {
        // Update inventory reservation.
    }
}
~~~

Old imports pointing to `com.acme.shop.order...` must be updated to `com.acme.shop.orders...`. IDE refactoring can update imports automatically, but double-check `package-info.java`, test sources, configuration classes, and any fully qualified type references.

## 7. Writing Architecture Tests for the Refactored Module Model

Create `src/test/java/com/acme/shop/architecture/ModuleModelAfterPackageChangeTests.java`:

~~~java
package com.acme.shop.architecture;

import com.acme.shop.ShopApplication;
import com.acme.shop.orders.OrderService;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

import static org.assertj.core.api.Assertions.assertThat;

class ModuleModelAfterPackageChangeTests {

    @Test
    void detectsModulesAfterOrderPackageRename() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("catalog")).isPresent();
        assertThat(modules.getModuleByName("order-management")).isPresent();
        assertThat(modules.getModuleByName("inventory")).isPresent();
    }

    @Test
    void keepsOrderIdentifierAndUsesNewBasePackage() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule orders = modules
                .getModuleByName("order-management")
                .orElseThrow();

        assertThat(orders.getIdentifier().toString())
                .isEqualTo("order-management");
        assertThat(orders.getBasePackage().getName())
                .isEqualTo("com.acme.shop.orders");
    }

    @Test
    void assignsOrderServiceToTheRenamedModule() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule module = modules
                .getModuleByType(OrderService.class)
                .orElseThrow();

        assertThat(module.getIdentifier().toString())
                .isEqualTo("order-management");
        assertThat(module.getBasePackage().getName())
                .isEqualTo("com.acme.shop.orders");
    }

    @Test
    void verifiesTheDependencyGraphAndPackageBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

The tests verify four aspects:

1. `catalog`, `order-management`, and `inventory` are all discovered.
2. The identifier of orders remains intact, while its base package reflects the new package.
3. The `OrderService` type is assigned to the right module after moving.
4. `verify()` validates the dependency graph, package visibility, and `allowedDependencies`.

`ApplicationModules` analyzes bytecode and package structure without booting a full Spring ApplicationContext. Consequently, these architecture tests run quickly and are well-suited for locking down the module model in CI.

## 8. Reading the Module Model Output

You can temporarily add an inspection snippet in a test or helper method to print the module model:

~~~java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
~~~

After refactoring, the orders module should display:

| Attribute | Expected value |
|---|---|
| Logical identifier | `order-management` |
| Base package | `com.acme.shop.orders` |
| Named interface | `events` |
| Event consumer | `inventory` |
| Outgoing dependency | `catalog::api` |

The inventory module should depend on `order-management::events`. If the output still displays the old base package `com.acme.shop.order`, check `package-info.java`, package declarations, and source paths. If the new module does not appear, check that the module remains beneath the application root and has compiled types on the classpath.

## 9. Verifying Dependency References After Package Rename

After renaming the package, the expected dependency graph is:

~~~mermaid
flowchart LR
    inventory["inventory"] -->|"order-management::events"| orders["orders"]
    orders -->|"catalog::api"| catalog["catalog"]
~~~

Confirm:

| Consumer | Provider | Referenced type | Allowlist |
|---|---|---|---|
| orders | catalog | `ProductCatalog` | `catalog::api` |
| inventory | orders | `OrderPlaced` | `order-management::events` |

Do not use the new package path as the module identifier in `allowedDependencies`. The package path and identifier can differ when a module declares an explicit `id`.

`verify()` detects when:

- A consumer imports a type from an unexposed internal package.
- A consumer uses a named interface not permitted by its allowlist.
- A dependency reference does not match the provider's identifier.
- A package move accidentally introduces a dependency cycle.

## 10. Introducing a Violation to Confirm Tests Catch It

An architecture test is only valuable if it catches unintended boundary changes. Perform the following negative experiment:

1. Create an implementation type with `public` visibility in `com.acme.shop.catalog.internal` so consumers can compile when attempting a direct import.
2. Have `OrderService` import that type directly.
3. Run the architecture test.
4. Read the error reported by `modules.verify()`.
5. Remove the violating import and switch `OrderService` back to `ProductCatalog` in `catalog::api`.
6. Re-run the architecture test and confirm it passes.

Example of a disallowed import:

~~~java
import com.acme.shop.catalog.internal.JpaProductCatalog;
~~~

Orders needs only the `ProductCatalog` contract. Accessing the `JpaProductCatalog` implementation couples the orders module to catalog's internal details. This is precisely the kind of error module verification is meant to prevent.

Do not add a dependency to the allowlist just to make the test green. Determine whether the consumer genuinely needs a new contract or is wrongly accessing an implementation.

## 11. Distinguishing Compile Errors from Module Verification Errors

After a package rename, two error categories should be kept distinct:

| Error category | Example | Resolution |
|---|---|---|
| Compile/refactor | Import `com.acme.shop.order.OrderService` still remains | Update package declarations and Java/Kotlin imports |
| Module detection | `getModuleByName("order-management")` returns empty | Check root package, detection strategy, and `@ApplicationModule` |
| Identifier | Looking up `orders` when module uses id `order-management` | Use the true logical identifier |
| Visibility | Consumer imports `catalog.internal` | Switch to named interface `catalog::api` |
| Allowed dependency | Inventory uses event but allowlist misses `order-management::events` | Update metadata according to the approved contract |
| Dependency cycle | Package move reveals a reverse reference | Review dependency direction and contracts |

Compile tests confirm code references are still valid. Architecture tests confirm the module model and boundaries remain intact. Both steps complement each other.

## 12. When Moving a Package Changes the Module Identifier

If a module did not previously declare an `id`, its default identifier is typically derived from its package name relative to the root package. For instance, package `com.acme.shop.order` might produce identifier `order`. After moving to `com.acme.shop.orders`, the default identifier might become `orders`.

In that situation, there are two options:

- Accept the new identifier and update all dependency references, lookups, shared module configurations, and tests.
- Declare an explicit `id` to preserve logical identity, then update the package path and imports.

Example preserving the identifier:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "order-management",
        allowedDependencies = "catalog::api"
)
package com.acme.shop.orders;
~~~

Consumers continue referencing:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "order-management::events"
)
package com.acme.shop.inventory;
~~~

If you decide to change the identifier, treat it as a contract change affecting consumers. Make a controlled change that updates provider, consumers, and tests together.

## 13. Extension Exercises

Once the baseline tests pass, try the following scenarios:

1. **Rename a subpackage further:** move `com.acme.shop.orders.events` to `com.acme.shop.orders.integration.events`, update the named interface, and check named interface discovery.
2. **Enable fully qualified module names:** configure `useFullyQualifiedModuleNames = true`, observe the default identifiers, and adjust test lookups accordingly.
3. **Remove the explicit id:** delete `id = "order-management"`, observe the identifier changing with the package, then decide whether to keep the default name or restore the id.
4. **Rename the named interface:** rename `events` to `integration-events`, update consumer references, and check verification.
5. **Move tests to the new package:** move orders tests to `src/test/java/com/acme/shop/orders`, update imports, and re-run module tests.
6. **Introduce an intentional dependency cycle:** add a reference from catalog back to orders, observe the cycle error, then remove the reverse edge.
7. **Move the module to another root:** use `additionalPackages` or an appropriate detection strategy, then verify root packages and module identifiers.

## 14. Completion Criteria

- [ ] The module package has moved from `com.acme.shop.order` to `com.acme.shop.orders`.
- [ ] `package-info.java` has been moved and declares the new package.
- [ ] The logical identifier `order-management` is preserved.
- [ ] The named interface `events` is still detected.
- [ ] Imports in inventory point to `com.acme.shop.orders.events.OrderPlaced`.
- [ ] The orders module still depends on `catalog::api`.
- [ ] The inventory module still depends on `order-management::events`.
- [ ] `getModuleByName("order-management")` finds the module.
- [ ] `getModuleByType(OrderService.class)` returns the right module.
- [ ] The base package is confirmed as `com.acme.shop.orders`.
- [ ] `ApplicationModules.verify()` completes without violations.
- [ ] Architecture tests remain in test sources to guard future refactorings.

## 15. Common Issues and Troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| Module not found after move | `package-info.java` not moved or wrong package declaration | Place metadata in the new root package and check source paths |
| Identifier changed unexpectedly | Module lacks an explicit `id` | Declare a stable id or update consumers to the new identifier |
| Tests look up module by old name | Tests not updated to the new identifier | Use the current logical identifier |
| Inventory fails to compile | Event import still points to old package | Update import to `com.acme.shop.orders.events` |
| `verify()` reports invalid named interface | `@NamedInterface` not moved or interface name changed | Check `package-info.java` of the events package |
| `verify()` reports disallowed dependency | `allowedDependencies` does not match provider id/interface | Use `order-management::events` |
| Module orders not detected | New package lies outside root or detection strategy | Check `ShopApplication` and module detection |
| Dependency cycle appears | Refactoring exposed a reverse reference between two modules | Choose a single dependency direction and expose an appropriate contract |
| Architecture test passes but app fails to start | Package scanning or runtime configuration not updated | Check Spring component scan, persistence scan, and runtime config |

## 16. Key Takeaways

Package refactoring can alter the module model and therefore must be verified with architecture tests. After moving a package, confirm that the module is detected under its new base package, its identifier remains accurate, named interfaces are preserved, and the dependency graph has no violations. `ApplicationModules.getModuleByName()` checks logical identifiers; `getModuleByType()` checks which module owns a type; `getBasePackage()` verifies the new package; and `verify()` enforces dependency and visibility rules. Keep these assertions in CI so future package moves never silently alter architectural boundaries.

## References

- [Spring Modulith – Fundamentals and Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API – `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API – `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith API – `@ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)

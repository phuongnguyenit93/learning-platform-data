# `allowedDependencies` in the Annotation

Spring Modulith allows each application module to explicitly declare which modules or named interfaces it is allowed to depend on. The `allowedDependencies` attribute of `@ApplicationModule` creates this whitelist. Once a module declares a whitelist, direct references in source code must stay within the allowed scope; `ApplicationModules.verify()` will detect non-conforming dependencies.

`allowedDependencies` is declared on the consuming module (consumer), usually in the `package-info.java` of its root package. Values can be a provider module's identifier, an identifier with a named interface name using the `module::interface` syntax, or a wildcard to allow multiple named interfaces. This configuration controls dependencies at the architectural level; it does not automatically register Spring beans and does not automatically expose internal packages of the provider module.

In `SPRING_MODULITH_MODULE_MODEL`, this attribute helps make clear which module is allowed to use which contract, keeps dependencies intentional, and supports modular monolith architecture verification.

## 1. What Problem Does `allowedDependencies` Solve?

Suppose an e-commerce application has the modules `order`, `inventory`, `payment`, `catalog`, and `customer`. Without explicit rules, code in `order` can gradually reference many different modules. Over time, this module may end up knowing too much about storage, pricing, customers, and payment processing.

A whitelist helps document accepted relationships. For example, the `order` module only needs to use the APIs of `inventory` and `payment`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory", "payment" }
)
package com.example.shop.order;
```

The declaration above means code belonging to the `order` module is allowed to have direct dependencies on the `inventory` and `payment` modules, within the API surfaces published by those providers. If `order` directly references `catalog` or `customer`, that dependency is not in the whitelist and will be reported as a violation by architecture verification.

A whitelist answers the question: **which modules or API groups is the current module allowed to depend on directly?** It is not a list of all modules present in the application, nor is it a list of beans that Spring will inject.

## 2. Placing the Annotation on the Consuming Module

`@ApplicationModule` is usually placed in `package-info.java` of the module's root package. For example, `order` is the consumer, so its whitelist is placed at:

```text
src/main/java/com/example/shop/order/package-info.java
```

Contents:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory", "payment" }
)
package com.example.shop.order;
```

The providing modules `inventory` and `payment` do not need to declare that `order` is allowed to use them. Permissions are declared on the consumer side, which is responsible for the dependencies it creates.

If the `payment` module also needs its own whitelist, it can have its own `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "customer"
)
package com.example.shop.payment;
```

Each module manages its own dependency list. The whitelist of `order` does not automatically apply to `payment` and vice versa.

## 3. Dependency Values Use Module Identifiers

Elements in `allowedDependencies` reference the logical identifier of an application module, not an implementation class name and not necessarily the full package name.

With the structure:

```text
com.example.shop
├── inventory
├── order
└── payment
```

The default identifiers are `inventory`, `order`, and `payment`, respectively. Therefore, the consumer can declare:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

If a provider has an explicit identifier via `@ApplicationModule(id = "stock")`, the consumer must use that identifier:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "stock"
)
package com.example.shop.order;
```

The full package name `com.example.shop.inventory` does not substitute for the `inventory` identifier in the whitelist. Always check the providing module's identifier when configuring dependencies, especially after renaming packages or setting an explicit `id`.

## 4. Allowing Dependencies on the Root Package API

A simple value such as `inventory` allows the consumer to depend on the root package API of the `inventory` module.

For example, the provider publishes an interface in its root package:

```java
package com.example.shop.inventory;

public interface InventoryAvailability {

    boolean hasAvailableStock(String sku, int quantity);
}
```

The consumer declares:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

Then `order` code can reference the `InventoryAvailability` contract:

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.InventoryAvailability;

class PlaceOrderService {

    private final InventoryAvailability inventory;

    PlaceOrderService(InventoryAvailability inventory) {
        this.inventory = inventory;
    }
}
```

`order` depends on the published API of `inventory`, without needing to import the provider's internal implementation or repository.

## 5. Allowing Dependencies on a Named Interface

A module can expose a sub-package as a named interface using `@NamedInterface`. When a consumer only needs that API group, it can restrict its whitelist using the `module::named-interface` syntax.

For example, the provider `inventory` has a `spi` package:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

Inside that package is the contract:

```java
package com.example.shop.inventory.spi;

public interface StockReservation {

    boolean reserve(String sku, int quantity);
}
```

The consumer `order` declares:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.order;
```

The value `inventory::spi` consists of two parts:

- `inventory`: identifier of the providing module.
- `spi`: name of the named interface exposed in that module.

With this whitelist, `order` is allowed to reference types belonging to the `spi` named interface. Other internal packages of `inventory` are still not automatically opened just because `order` declared a dependency on `inventory::spi`.

## 6. Combining the Root Package API and a Named Interface

If the consumer needs both the root package API and a named interface, declare both:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory",
        "inventory::spi"
    }
)
package com.example.shop.order;
```

In that case, `order` is allowed to reference the root package API and the `spi` named interface of `inventory`.

Do not assume that declaring `inventory` alone implicitly opens every exposed sub-package. If the consumer needs a specific named interface, express that exact scope in the whitelist. Explicit declarations help reviewers see which API groups a module actually uses.

## 7. Wildcards `*` and `**`

When a consumer needs multiple named interfaces from the same provider, Spring Modulith supports wildcards after the `::` delimiter.

### `module::*` — All Named Interfaces

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::*"
)
package com.example.shop.order;
```

`inventory::*` allows the consumer to depend on all declared named interfaces of the `inventory` module. This wildcard does not include the root package API.

For example, if `inventory` exposes `spi`, `reporting`, and `events`, the consumer can reference those API groups without listing each name individually.

### `module::**` — Root Package API and All Named Interfaces

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::**"
)
package com.example.shop.order;
```

`inventory::**` includes the root package API along with all exposed named interfaces of the `inventory` module.

### Scope Comparison Table

| Value | Root Package API | Named Interface |
|---|---:|---:|
| `"inventory"` | Yes | No |
| `"inventory::spi"` | No | Only `spi` |
| `"inventory::*"` | No | All named interfaces |
| `{ "inventory", "inventory::*" }` | Yes | All named interfaces |
| `"inventory::**"` | Yes | All named interfaces |

`*` and `**` do not mean allowing every module in the application. They only broaden the API scope of the module whose identifier precedes `::`.

## 8. Declaring Multiple Dependencies

`allowedDependencies` is a string array, so you can list multiple modules and named interfaces with different scopes:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory",
        "payment::processing",
        "customer::api",
        "catalog::*"
    }
)
package com.example.shop.order;
```

In this example:

- `order` is allowed to use the root package API of `inventory`.
- `order` is only allowed to use the `processing` named interface of `payment`.
- `order` is only allowed to use the `api` named interface of `customer`.
- `order` is allowed to use all named interfaces of `catalog`, excluding the root package.

If both the root package and named interfaces of `catalog` are needed, replace `catalog::*` with `catalog::**`.

When the list grows long, group entries by responsibility and keep interface names meaningful. An overly broad whitelist reduces the ability to detect unnecessary coupling.

## 9. `allowedDependencies` Applies Only to Direct Dependencies

The whitelist describes the direct dependencies that the consuming module is allowed to establish. It does not require listing every module reachable through intermediate modules.

Suppose the graph is:

```mermaid
flowchart LR
    Order["order"] --> Inventory["inventory"]
    Inventory --> Catalog["catalog"]
    Catalog --> Pricing["pricing"]
```

If `order` only references the API of `inventory`, the whitelist of `order` may only need:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

`catalog` and `pricing` are transitive dependencies through `inventory`; they do not need to be added to `order`'s whitelist simply because they appear further downstream in the graph.

If `order` code starts directly importing a type from `catalog`, a direct edge `order → catalog` is introduced. That new dependency must be evaluated against architectural intent and `order`'s whitelist.

A transitive dependency also does not implicitly grant permission for a direct import. If `order` needs to use `catalog`'s API, declare an intentional direct dependency and use `catalog`'s published API package.

## 10. Omitting the Whitelist and an Empty List

`allowedDependencies` is an optional attribute. When no whitelist is declared, Spring Modulith does not apply an explicit dependency restriction from this attribute; other module rules such as encapsulation and dependency cycle checks remain in effect.

Leaving the attribute at its default or declaring an empty array `allowedDependencies = {}` does not create a whitelist that forbids all dependencies. An empty array is the annotation's default value and means no explicit dependency restriction is set via this attribute.

This means:

- Omitting `allowedDependencies` does not mean the module is forbidden from depending on any module.
- A whitelist only enforces restrictions when the team actively declares the allowed dependencies.
- Leaving the whitelist empty does not automatically turn another module's internal packages into an API.
- `allowedDependencies` does not replace checks for dependency cycles or module encapsulation.

If the goal is strict dependency management, declare a specific whitelist and verify it with `ApplicationModules.verify()`. Do not rely on omitting the attribute to express that a module has no dependencies.

## 11. A Whitelist Does Not Replace API Exposure

This is the most important point when using `allowedDependencies`: **being allowed to depend on a module does not mean being allowed to access every package of that module**.

Suppose the `inventory` module has the structure:

```text
com.example.shop.inventory
├── InventoryAvailability.java
├── spi
│   ├── package-info.java       // @NamedInterface("spi")
│   └── StockReservation.java
└── internal
    └── InventoryRepository.java
```

The `order` module declares:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

This declaration allows dependencies on the root package API of `inventory`. It does not automatically expose `inventory.internal`, nor does it automatically grant permission to use the `spi` named interface under this specific whitelist.

To use `StockReservation`, the consumer needs to declare `inventory::spi` and the provider must expose the `spi` package using `@NamedInterface`. To access all packages of an open module, the `ApplicationModule.Type.OPEN` configuration must be understood separately; do not treat a whitelist as a substitute for the provider's exposure decision.

Both layers of control must be viewed together:

1. **The provider decides which packages are exposed:** root package, named interface, or all packages in an open module.
2. **The consumer decides which dependencies are allowed:** `allowedDependencies` on the consuming module.

## 12. `allowedDependencies` Does Not Create Spring Bean Dependencies

The declaration:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

does not make Spring automatically find or inject a bean from the `inventory` module. It only describes an architectural rule for the `order` module.

For bean dependencies to work, the provider still has to register the bean via a stereotype or `@Bean`, and the consumer must declare constructor injection or an appropriate injection point:

```java
@Service
class PlaceOrderService {

    private final InventoryAvailability inventory;

    PlaceOrderService(InventoryAvailability inventory) {
        this.inventory = inventory;
    }
}
```

The Spring IoC container handles bean registration and dependency injection. Spring Modulith checks whether source code respects module boundaries. The two mechanisms complement each other but do not replace each other.

## 13. Verifying the Whitelist with `ApplicationModules.verify()`

Include architectural verification in the test suite:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesAllowedModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

For example, if `order` only allows `inventory` but its code directly imports `com.example.shop.catalog.ProductCatalog`, `verify()` will detect that the `order → catalog` dependency is not in the whitelist.

If `order` imports `inventory.internal.InventoryRepository`, verification can report an encapsulation violation even when `inventory` is already in `allowedDependencies`, because the internal package has not been exposed by the provider.

When a test fails, read the error with two separate questions:

1. **Is the dependency allowed?** Check the identifier or named interface in `allowedDependencies`.
2. **Does the referenced type belong to an exposed API?** Check the root package, `@NamedInterface`, or `OPEN` module type.

Do not broaden the whitelist or switch a module to open merely to make a test pass if the actual dependency is not part of the design intent.

## 14. Whitelist Design Workflow

When adding or adjusting `allowedDependencies`, follow this sequence:

1. **Identify the consumer.** Locate the module containing the source code creating the dependency.
2. **Identify the provider.** Locate the module owning the referenced type or contract.
3. **Choose the API surface to use.** Root package API or a specific named interface?
4. **Write the exact identifier.** Use the logical identifier, not an implementation class name or full package name.
5. **Declare the smallest scope.** Choose `module`, `module::interface`, `module::*`, or `module::**` according to actual need.
6. **Check direct dependencies.** Do not add a module just because it lies on a transitive dependency path.
7. **Run `ApplicationModules.verify()`.** Confirm that dependencies and encapsulation conform.
8. **Review when APIs change.** When a provider adds a named interface or changes its identifier, re-evaluate the consumer's whitelist.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `allowedDependencies` is declared on the providing module | It is declared on the consuming module, where dependencies are created. |
| Values are full package names | Values reference module identifiers, such as `inventory`. |
| `inventory` allows all sub-packages | It allows dependencies on the root package API; sub-packages must be exposed separately or the provider must be open. |
| `inventory::spi` creates a named interface | The provider must declare the named interface with `@NamedInterface`; the consumer only references that name. |
| `inventory::*` includes the root package API | `*` only includes named interfaces; `**` includes the root package as well. |
| Transitive dependencies must be listed | The whitelist focuses on direct dependencies of the module. |
| Omitting the whitelist means forbidding all dependencies | Omitting it means no explicit whitelist is applied from this attribute. |
| The whitelist automatically registers Spring beans | Beans still need to be registered and injected by Spring. |
| The whitelist grants access to internal packages | The provider still has to expose packages; the whitelist does not replace encapsulation. |

## 16. Checklist for Using `allowedDependencies`

- [ ] Identify the consumer module that needs a whitelist declared.
- [ ] Place `@ApplicationModule` in `package-info.java` of the consumer's root package.
- [ ] Use the provider's module identifier.
- [ ] Use `module` when the root package API is needed.
- [ ] Use `module::named-interface` when only a single named interface is needed.
- [ ] Use `module::*` when all named interfaces are needed without the root package.
- [ ] Use `module::**` when both the root package and all named interfaces are needed.
- [ ] List multiple dependencies in the array when multiple distinct scopes are required.
- [ ] Declare only direct dependencies that the consumer actually uses.
- [ ] Confirm that the provider has exposed the required packages.
- [ ] Do not confuse the whitelist with bean registration or component scanning.
- [ ] Run `ApplicationModules.verify()` to verify dependencies and encapsulation.

## 17. Conclusion

`allowedDependencies` on `@ApplicationModule` enables a consuming module to declare a whitelist of modules or named interfaces it is allowed to depend on directly. Values can be a module identifier, `module::named-interface`, or the wildcards `module::*` or `module::**`. `*` covers named interfaces; `**` includes both the root package API and all named interfaces.

The whitelist should be placed at the consumer's root package and reference the provider's exact identifier. It does not list transitive dependencies, does not create dependencies automatically, does not register beans, and does not open internal packages. The provider still decides which APIs are exposed; the consumer decides which dependencies are allowed. Combining these two decisions with `ApplicationModules.verify()` helps keep the module graph clear and prevents unintended coupling.

## References

- [Spring Modulith — Fundamentals: Explicit Application Module Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — `@ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — `@NamedInterface` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)

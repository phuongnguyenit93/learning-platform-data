# To what extent do open modules allow internal access?

By default, Spring Modulith keeps sub-packages of an application module internal. Other modules may only reference the base package and any named interfaces that the module explicitly exposes. When you mark a module as **open**, you relax that boundary: the packages belonging to the module are treated as API, and other modules can reference types in sub-packages, including packages commonly named `internal`.

An open module is therefore a broad choice. It is useful when integrating with a legacy module, migrating architecture incrementally, or when sub-packages are genuinely designed to be shared. If you only need to expose a specific package, named interfaces usually keep boundaries clearer.

In `SPRING_MODULITH_MODULE_MODEL`, accurately understanding the access level of an open module helps define the public API, control dependencies between packages, and avoid confusing Spring Modulith's architectural rules with Java access modifiers or Spring's component scanning mechanism.

## 1. Modules are closed by default

By default convention, an application module is closed. Types in the base package form the default API; sub-packages are considered internal unless exposed via `@NamedInterface` or modeled under a different module structure.

For example, the `inventory` module:

```text
com.example.shop.inventory
├── InventoryManagement.java
├── spi
│   ├── package-info.java       // @NamedInterface("spi")
│   └── StockAvailability.java
└── internal
    ├── InventoryManagementImpl.java
    └── InventoryRepository.java
```

In a closed module:

- Other modules can reference `InventoryManagement` in the base package.
- Other modules can reference `StockAvailability` in the `spi` package if the named interface `spi` is exposed and the corresponding dependency is allowed.
- Other modules must not reference `InventoryManagementImpl` or `InventoryRepository` in the `internal` package.

This rule lets the module retain the freedom to change its implementation. For example, `inventory` can swap its repository, introduce caching, or change the stock availability calculation algorithm without forcing consuming modules to update.

## 2. Marking a module as open

You declare the module type in the base package's `package-info.java` using `@ApplicationModule(type = ApplicationModule.Type.OPEN)`:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.example.shop.inventory;
```

The metadata file is located at:

```text
src/main/java/com/example/shop/inventory/package-info.java
```

When the `inventory` module is marked `OPEN`, Spring Modulith treats all packages belonging to that module as the exposed API surface. Other modules can reference types in the base package and sub-packages such as `internal`, `persistence`, `application`, or `domain`.

For example, another module can import an implementation type from a sub-package:

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.internal.InventoryRepository;
import org.springframework.stereotype.Service;

@Service
class OrderStockCoordinator {

    private final InventoryRepository inventoryRepository;

    OrderStockCoordinator(InventoryRepository inventoryRepository) {
        this.inventoryRepository = inventoryRepository;
    }
}
```

This example is only valid regarding module boundaries when `inventory` is open. In addition, `InventoryRepository` must still have appropriate Java visibility (typically `public`) so that code in another package can import and use it. Open modules do not change class or method modifiers.

## 3. Access scope opened by an open module

An open module relaxes Spring Modulith's package-level encapsulation. That scope covers all packages belonging to the module, not just a single selected sub-package.

| Component of `inventory` module | Closed module | Open module |
|---|---|---|
| Base package `com.example.shop.inventory` | Exposed by default API convention | Exposed |
| Sub-package annotated with `@NamedInterface` | Exposed as named interface | Exposed |
| Unexposed sub-package | Internal | Exposed |
| `internal` package | Internal | Exposed |
| `persistence` package | Internal | Exposed |

The difference can be visualized as follows:

```mermaid
flowchart TB
    subgraph Closed["Module CLOSED"]
        direction TB
        CAPI["Base package API"]
        CNamed["Exposed named interface"]
        CInternal["internal / persistence"]
        CAPI --> CInternal
    end
    subgraph Open["Module OPEN"]
        direction TB
        OAPI["Base package"]
        OInternal["internal / persistence"]
        ODomain["domain / application"]
        OAPI --- OInternal
        OAPI --- ODomain
    end
```

In a closed module, consuming modules must go through the base package API or named interfaces. In an open module, internal packages are also part of the exposed surface. Consequently, consuming modules can depend directly on more details of the providing module.

## 4. Open does not bypass Java access rules

Spring Modulith checks module boundaries at the architectural level. Java still checks access permissions at the language level. Both layers of rules apply simultaneously.

For example:

```java
package com.example.shop.inventory.internal;

public class InventoryRepository {
    // Methods can be called from other packages.
}
```

Because the `inventory` module is open, Spring Modulith allows other modules to depend on this type. The `public` modifier allows Java code in other packages to use the type.

If the class is declared package-private:

```java
package com.example.shop.inventory.internal;

class InventoryRepository {
}
```

Spring Modulith may regard this package as API because the module is open, but Java code outside the package still cannot import a package-private class. An open module does not turn a package-private class into `public`, does not bypass `private`, and does not grant access to members disallowed by Java.

## 5. Dependency whitelists must still be respected

Open modules determine the package scope that a providing module exposes. `allowedDependencies` on the consuming module determines which modules it is allowed to depend on when the project uses a whitelist.

For example, the `inventory` module is open:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.example.shop.inventory;
```

The `order` module allows depending on `inventory`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

In this case, `order` can reference public types in packages belonging to `inventory`, including `inventory.internal`, because the provider is open and the consumer has allowed the dependency to the `inventory` module.

If `order` does not allow a dependency on `inventory` in its whitelist, marking `inventory` as open does not automatically add `inventory` to the list of modules `order` is allowed to depend on. Open modules do not create dependencies, do not reverse dependency directions, and do not disable the consuming module's `allowedDependencies` rules.

## 6. How does an open module differ from a Named Interface?

Named interfaces and open modules can both allow other modules to use sub-packages, yet their exposure scope is very different.

| Criterion | Named Interface | Open module |
|---|---|---|
| Declaration | `@NamedInterface("spi")` on the package to expose | `@ApplicationModule(type = Type.OPEN)` on the module's base package |
| Scope | One or a few selected packages | All packages belonging to the module |
| Encapsulation | Other packages remain internal | No internal package boundaries remain within that module |
| Dependency | Can be restricted with `module::named-interface` | Consuming module depends on the open module; all packages of the module are exposed |
| Suitable use case | Sharing a specific contract or API group | Legacy modules or modules intentionally exposing all packages |

For example, if you only want to expose `inventory.spi`, annotate that package:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

The consuming module can restrict its dependency:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.order;
```

If `inventory` is turned into open, other modules can access `inventory.spi`, `inventory.internal`, `inventory.persistence`, and any other packages belonging to the module. Therefore, only choose open when that broad exposure scope is an intentional design choice.

## 7. Open modules are not the same as component scan

Spring's component scan finds configuration classes and stereotypes to register beans in the `ApplicationContext`. Spring Modulith's open modules define which packages are considered API and can be referenced by other modules.

The two mechanisms do not replace each other:

- Marking a module `OPEN` does not automatically register classes in the module as Spring beans.
- Scanning packages with `@ComponentScan` does not make a module open and does not change Spring Modulith's encapsulation rules.
- A class in an internal package may be discovered by Spring as a bean yet still be considered internal when the module is closed.
- A public class in a package of an open module can be referenced by other modules architecturally, but to be injected as a Spring bean it still must be registered in the context.

For example, a `@Service` in `inventory.internal` may be registered by component scan. If `inventory` is closed, other modules are still not permitted to reference that implementation type under module rules. If `inventory` is open, module boundaries allow referencing that type, while bean injection depends on how Spring registers it.

## 8. When should you use an open module?

Open modules can make sense in several situations:

1. **Integrating legacy modules:** a legacy module has many packages already used by other modules. Marking it open can help bring that module into the Modulith model before gradually extracting APIs.
2. **Incremental migration:** the development team wants to adopt Spring Modulith first, then step by step consolidate shared contracts into the base package or named interfaces.
3. **Modules intentionally exposing multiple packages:** several sub-packages are stable APIs designed for other modules to use.
4. **Preserving compatibility during refactoring:** temporarily opening a module while consumers are being migrated to the official API.

Open modules are usually inappropriate when:

- The module has repositories, entities, adapters, and implementations that change frequently.
- Only one sub-package needs to be shared.
- The architectural goal is to strictly control dependency direction and hide implementation details.
- Consuming modules are depending on many internal classes without a stable contract.

## 9. Risks of opening an entire module

When a module is open, consuming modules may start depending on details that were previously kept private. That introduces several risks:

- **Increased coupling:** consumers depend directly on internal repositories, entities, or services.
- **Harder refactoring:** changing package structure or implementation can force many other modules to update.
- **Unclear contracts:** it is no longer easy to tell which packages are designed for sharing and which are purely for implementation.
- **Dependency sprawl:** other modules can start using new packages added to the open module without changing any exposure configuration.
- **Weakened architectural control:** internal access violations are no longer detected because the module has actively opened those packages.

For example, if `order` calls `inventory.internal.InventoryRepository` directly, and later `inventory` switches from JPA to another storage system, `order` must change as well. If `order` calls `InventoryAvailability` in the API package, the `inventory` module can replace its repository without affecting consumers.

## 10. Transitioning an open module back to closed

A useful strategy is to use open as a transitional step, then narrow the API. The process can be carried out as follows:

1. **List packages currently used externally.** Use dependency verification results and find imports from consuming modules.
2. **Classify contracts.** Determine which types are truly business APIs and which are purely implementation details.
3. **Move contracts to proper locations.** Move main APIs into the base package or group secondary APIs into named interfaces.
4. **Update consumers.** Replace imports pointing to repositories or implementations with the exposed interfaces.
5. **Restrict dependencies.** Declare `allowedDependencies` according to the modules or named interfaces that consumers actually need.
6. **Close the module.** Remove `type = ApplicationModule.Type.OPEN` or explicitly declare `CLOSED`.
7. **Run architecture verification and application tests.** Confirm no module is accessing internal packages without permission.

Example of explicitly switching back to closed:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.example.shop.inventory;
```

`CLOSED` is also the default behavior, so you can omit the `type` attribute or remove `@ApplicationModule` entirely if the module needs no other metadata. Explicit declaration can be helpful to document the architectural decision during the transition period.

## 11. Verifying access levels with `ApplicationModules.verify()`

Spring Modulith can verify dependencies and package boundaries using `ApplicationModules.verify()`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

With a closed module, references from other modules to unexposed sub-packages violate encapsulation rules. If the provider is marked open, references to sub-packages belonging to that module are accepted regarding module boundaries, provided other dependency rules are also satisfied.

When switching from open to closed, this test helps detect consumers still depending on internal packages. Use the list of violations to migrate each consumer to the exposed API, then re-run verification.

## 12. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Open only opens a package named `internal` | Open exposes all packages belonging to the module, not just a package named `internal`. |
| Open modules make every class `public` | Java access permissions still apply; package-private classes still cannot be imported from other packages. |
| Open modules automatically create Spring beans | Beans still need to be component-scanned or declared with `@Bean`. |
| Open modules allow depending on any module | It only opens packages of that specific module; whitelists on consuming modules still apply. |
| Named interface and open module are equivalent | Named interfaces expose selected packages; open exposes all packages belonging to the module. |
| Just marking open fixes all verify errors | Other rules such as disallowed dependencies or circular dependencies still need to be checked. |
| Open is the recommended default state | Closed modules preserve encapsulation better; only open with clear intent. |

## 13. Checklist for deciding to open a module

- [ ] Determine whether the module truly needs to expose all sub-packages.
- [ ] Check whether one or a few named interfaces can meet the requirement.
- [ ] If choosing open, declare `@ApplicationModule(type = ApplicationModule.Type.OPEN)` in `package-info.java` of the base package.
- [ ] Confirm consuming modules are permitted to depend on the open module in the whitelist if the project uses `allowedDependencies`.
- [ ] Verify that types referenced by consumers have appropriate Java modifiers.
- [ ] Do not confuse module openness with component scan or the Java module system.
- [ ] Assess the impact when internal packages are treated as API.
- [ ] Have a plan to narrow the API if open is only a transitional solution.
- [ ] Run `ApplicationModules.verify()` and related tests.

## 14. Conclusion

Spring Modulith's open modules allow other modules to access all packages belonging to the module, including sub-packages normally kept internal such as `internal` or `persistence`. It expands the API surface at the package architecture level, but does not change Java access modifiers, does not automatically register Spring beans, and does not disable dependency whitelists on consuming modules.

Use open when all packages of a module are genuinely designed to be shared or when you need a controlled transitional step for a legacy module. If only part of a module needs to be shared, use `@NamedInterface`. Combine this choice with `allowedDependencies` and `ApplicationModules.verify()` to maintain dependency direction and keep business boundaries manageable.

## References

- [Spring Modulith — Fundamentals: Application Modules and Module Types](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — `ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)

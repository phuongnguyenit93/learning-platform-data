# When to use `@ApplicationModule(type = Type.OPEN)`?

By default, Spring Modulith treats an application module as a **closed module**: the module exposes its API in its base package and keeps sub-packages as internal implementation details. Other modules are not allowed to directly reference types in those internal packages. In a legacy codebase where multiple sub-packages are already used across modules, encapsulating everything immediately may require extensive changes.

In such migration scenarios, you can mark a module as **open** using `@ApplicationModule(type = Type.OPEN)`. This configuration relaxes internal access rules to support a gradual transition toward a clearer module structure.

## 1. How does a closed module protect boundaries?

Suppose an application has two modules, `inventory` and `orders`:

```text
com.example.shop
├── ShopApplication.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       └── StockRepository.java
└── orders
    └── OrderService.java
```

By the default convention of a closed module:

- `com.example.shop.inventory` is the API package of the `inventory` module.
- `com.example.shop.inventory.internal` is an internal package.
- The `orders` module can use public types in the API package, but must not depend on `StockRepository` in `internal`.

For example, the following code creates a reference to an internal implementation:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.StockRepository;

class OrderService {

    private final StockRepository stockRepository;

    OrderService(StockRepository stockRepository) {
        this.stockRepository = stockRepository;
    }
}
```

If `StockRepository` is accessible from another package, the Java compiler can compile this reference. However, Spring Modulith treats it as an architectural boundary violation when running `ApplicationModules.verify()` because `orders` is accessing an internal sub-package of `inventory`.

## 2. How does an open module change access rules?

You can declare `inventory` as open in the module's `package-info.java` file:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.example.shop.inventory;
```

When a module is in the `OPEN` state, Spring Modulith changes verification behavior as follows:

- Access from other modules to internal types of the open module is generally allowed.
- Types in sub-packages are also included in the module's **unnamed interface**, except for types or packages explicitly assigned to another named interface.
- Open modules are excluded from the cycle detection algorithm across modules.

In the example above, `StockRepository` can be referenced by other modules without being rejected by `inventory`'s internal encapsulation rules. This allows a legacy application to keep working while the team migrates cross-module calls to the public API.

## 3. Open does not mean Java automatically opens access

`Type.OPEN` changes Spring Modulith's model and verification rules. It does not alter Java visibility, does not turn a package-private class into `public`, does not automatically register beans, and does not replace dependency injection configuration.

For example, if `StockRepository` is a package-private class in `com.example.shop.inventory.internal`, code in `com.example.shop.orders` still cannot import that class. To be accessed from another package, a type must still have the appropriate Java visibility, typically `public`.

Similarly, the fact that a type is considered part of an open module's unnamed interface does not automatically create a Spring bean. Beans still need to be registered via Spring mechanisms such as `@Component`, `@Repository`, or `@Bean` if dependency injection is required.

## 4. Open modules do not disable all dependency rules

An open module relaxes access rules for its own internal packages. It does not mean every module in the application is allowed to depend on one another.

For example, `orders` can still declare the list of modules it is allowed to depend on:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

The `allowedDependencies` list continues to control which target modules `orders` is permitted to use. If `orders` is not permitted to depend on `inventory`, marking `inventory` as `OPEN` does not automatically add `inventory` to `orders`'s allow-list.

If a module uses named interfaces, declare dependencies with the exact module and interface names that the code needs to access. An open module places types not assigned to a specific named interface into its unnamed interface; types already assigned to a named interface still belong to their respective interface group.

## 5. The cost of opening a module

`Type.OPEN` is convenient for legacy codebases, but it reduces boundary protection:

| Aspect | Closed module | Open module |
|---|---|---|
| Types in base package | Default API | Default API |
| Types in sub-packages | Internal by default | Included in unnamed interface, except types/packages assigned to a named interface |
| Other modules accessing internal types | Rejected during architecture verification | Generally allowed |
| Module cycle detection | Checked | Open modules are excluded from the cycle detection algorithm |
| Level of boundary protection | Clearer and stricter | Looser, relying heavily on team conventions |

In particular, because open modules do not participate in the cycle detection algorithm, opening a module can mask circular dependencies that you would want to detect in a modular monolith architecture. Therefore, you should not mark every module as `OPEN` just to make `verify()` stop reporting errors.

## 6. When should you use Type.OPEN?

Open modules are best suited when bringing an existing system into Spring Modulith step by step. Some practical signs include:

- Multiple modules directly call types in each other's sub-packages.
- Creating a public API or named interfaces for all types currently in use would require a large refactoring effort.
- The team wants to start verifying module structure right away, then gradually narrow down what is exposed.

For new modules or modules that already have clear boundaries, keep the default `CLOSED` type. Expose the necessary contracts in the base package or with `@NamedInterface`, and keep implementations inside internal sub-packages.

## 7. Roadmap to transition from OPEN back to CLOSED

`OPEN` can be treated as a transitional step in a modularization plan:

1. **Start with open modules:** mark legacy modules with `@ApplicationModule(type = Type.OPEN)` so the rest of the application can be modeled and verified.
2. **Find cross-module accesses:** review which sub-package types are being used by other modules.
3. **Design appropriate APIs:** move the required contracts to the base package or group them into named interfaces using `@NamedInterface`.
4. **Migrate callers:** update dependent modules to use the exposed API instead of internal implementations.
5. **Close the module:** remove `Type.OPEN` or set it back to `Type.CLOSED`, then run `ApplicationModules.of(ShopApplication.class).verify()` to detect any remaining internal references.

For example, if `orders` needs to check stock, instead of accessing `inventory.internal.StockRepository`, the `inventory` module can expose `StockAvailability` in its base package. `orders` only depends on that contract; the repository and stock persistence remain inside `inventory.internal`.

```java
package com.example.shop.inventory;

public interface StockAvailability {

    boolean isAvailable(String sku, int quantity);
}
```

Once calling modules have switched to the public contract, `inventory` can return to the closed state and Spring Modulith will resume protecting its internal packages.

## 8. Verifying module structure

After each migration step, run the architecture test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

While a module remains `OPEN`, verification allows internal access according to open module rules and excludes that module from the cycle detection algorithm. Once the module is switched back to `CLOSED`, references from other modules to internal sub-packages will be detected. This gives the team a clear criterion to know when a module is ready to be closed.

Reference: [Open Application Modules in Spring Modulith Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.advanced.open) and [Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html).

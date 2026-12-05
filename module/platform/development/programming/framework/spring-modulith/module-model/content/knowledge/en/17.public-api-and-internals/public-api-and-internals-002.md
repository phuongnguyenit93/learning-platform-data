# Internal Subpackages Are Blocked in Closed Modules

In Spring Modulith, an application module is closed by default. The module's root package is the API package that other modules can use; subpackages belong to the internal implementation unless explicitly exposed with a named interface. As a result, a `public` class located in `inventory.internal` is still blocked when the `order` module references it directly.

This is Spring Modulith's architecture-level encapsulation rule. It complements Java access control: Java determines whether code can compile and access a type, whereas Spring Modulith checks whether a module is depending on the proper exposed API surface.

In `SPRING_MODULITH_MODULE_MODEL`, this boundary allows a module to retain the freedom to change repositories, implementation services, and internal package layouts without forcing consumers to depend on those details. This lesson explains the closed module rule, how to recognize internal subpackage access errors, and how to fix them using a public API or a named interface.

## 1. The API and Internal Package Rule

Suppose the application has the root package `com.example.shop` and the `inventory` module:

```text
com.example.shop
├── ShopApplication.java
├── inventory
│   ├── InventoryAvailability.java
│   └── internal
│       ├── DefaultInventoryAvailability.java
│       └── InventoryRepository.java
└── order
    └── internal
        └── PlaceOrderService.java
```

According to Spring Modulith's default module convention:

- `com.example.shop.inventory` is the root package of the `inventory` module, forming its default API package.
- `com.example.shop.inventory.internal` is a subpackage, belonging to the internal part of the `inventory` module.
- `com.example.shop.order` is the default API package of the `order` module.
- `com.example.shop.order.internal` is the internal part of the `order` module.

The `order` module can use types exposed in the `inventory` root package. It must not directly reference types in `inventory.internal` when `inventory` is closed and that package has not been exposed.

The rule applies by package position, regardless of the subpackage name. `internal`, `persistence`, `repository`, `application`, or `adapter` are all internal packages if they sit beneath the module root package and have not been explicitly exposed.

## 2. Closed Is the Default State

An application module has the `CLOSED` type by default. You can rely on Spring Modulith's default or declare it explicitly in the root package's `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.example.shop.inventory;
```

The declaration above is placed at:

```text
src/main/java/com/example/shop/inventory/package-info.java
```

For a closed module, other modules may only reference the root API package and any named interfaces that the module actively exposes. All remaining subpackages are kept internal.

You do not need to create `package-info.java` just to repeat the default `CLOSED` value if the module has no other metadata. An explicit declaration is useful when you want to document the encapsulation decision or combine it with `allowedDependencies`.

## 3. Example of Blocked Internal Subpackage Access

Suppose `inventory` has an implementation repository declared `public`:

```java
package com.example.shop.inventory.internal;

public class InventoryRepository {

    public int availableQuantity(String sku) {
        // Query inventory data.
        return 10;
    }
}
```

The `order` module imports the repository directly:

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.internal.InventoryRepository;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final InventoryRepository repository;

    PlaceOrderService(InventoryRepository repository) {
        this.repository = repository;
    }

    boolean canPlace(String sku, int quantity) {
        return repository.availableQuantity(sku) >= quantity;
    }
}
```

Java can compile this snippet because `InventoryRepository` and its method are `public`. However, the type reference from `order` to `inventory.internal` violates the encapsulation of the `inventory` module.

When running the architecture verification:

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

Spring Modulith detects the dependency on an internal package and reports an architecture error. The exact message may vary by version, but the root cause is that the consuming module accessed an unexposed package.

If the internal class were package-private instead of `public`, Java would reject compilation before architecture verification even runs. In the example above, using a `public` class makes it clear that passing Java visibility checks does not mean complying with module boundaries.

## 4. Why `public` Does Not Mean Module Public API

Java visibility and Spring Modulith encapsulation are two separate layers of rules.

| Question | Java visibility | Spring Modulith module boundary |
|---|---|---|
| Scope of control | Class, constructor, field, method, and package | Reference relationships between application modules |
| What does `public` mean? | Allows code in other packages to access according to Java rules | Does not automatically expose a subpackage as a module API |
| What does package-private mean? | Only code in the same package can access it | Does not change whether a package belongs to the module's API or internals |
| Verified by what? | Java compiler | `ApplicationModules.verify()` and architecture checks |

A `public` class in `inventory.internal` can be imported in Java, yet Spring Modulith still treats it as an internal detail of `inventory`. Conversely, a type in the root package belongs to the module's API surface, yet if that type is package-private, Java code in other packages still cannot access it.

Therefore, when designing a public API, you must choose both the right package and the appropriate Java modifier. Do not put `public` on every internal class thinking that doing so exposes an API.

## 5. Fixing with a Public API in the Root Package

If `order` only needs the ability to check available stock quantity, the `inventory` module should expose a contract representing that capability instead of exposing the repository.

API interface in the `inventory` root package:

```java
package com.example.shop.inventory;

public interface InventoryAvailability {

    boolean hasAvailableStock(String sku, int quantity);
}
```

The implementation resides in the internal package:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.stereotype.Service;

@Service
class DefaultInventoryAvailability implements InventoryAvailability {

    private final InventoryRepository repository;

    DefaultInventoryAvailability(InventoryRepository repository) {
        this.repository = repository;
    }

    @Override
    public boolean hasAvailableStock(String sku, int quantity) {
        return repository.availableQuantity(sku) >= quantity;
    }
}
```

The `order` module depends only on the API:

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final InventoryAvailability inventory;

    PlaceOrderService(InventoryAvailability inventory) {
        this.inventory = inventory;
    }

    boolean canPlace(String sku, int quantity) {
        return inventory.hasAvailableStock(sku, quantity);
    }
}
```

Spring can inject the `DefaultInventoryAvailability` bean into the constructor via the `InventoryAvailability` interface type. The `order` module does not need to know which package the implementation lives in, how the repository is constructed, or what storage technology holds the data.

This is a key benefit of encapsulation: the providing module controls the contract, while consumers depend only on a stable business capability.

## 6. `allowedDependencies` Does Not Open Internal Packages

`allowedDependencies` specifies which modules or named interfaces a consumer is allowed to depend on. This attribute does not turn a provider's internal package into an API.

For example, the `order` module declares:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

This declaration allows `order` to depend on the `inventory` module within the scope of that module's exposed API. It does not allow arbitrarily importing `inventory.internal.InventoryRepository`.

Two questions must be answered separately:

1. **Dependencies on which modules are allowed?** Check the consuming module's `allowedDependencies`.
2. **Which packages of the providing module are exposed?** Check the root package, `@NamedInterface`, and the module type (`CLOSED` or `OPEN`).

A dependency may be listed in the whitelist and still violate encapsulation if the consumer accesses an unexposed subpackage.

## 7. When a Subpackage Must Be Shared, Use a Named Interface

Sometimes another module genuinely needs a group of types in a subpackage. In that case, you can expose that exact package with `@NamedInterface` rather than opening the entire module.

For example, the `inventory` module has an `spi` package:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

The contract exposed in that package:

```java
package com.example.shop.inventory.spi;

public interface StockReservation {

    boolean reserve(String sku, int quantity);
}
```

The `order` module declares a dependency on the specific named interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.order;
```

At this point, `order` is allowed to reference types belonging to `inventory.spi`. Other subpackages such as `inventory.internal` remain blocked because the `inventory` module stays closed.

If `order` needs both the root API package and the `spi` named interface, declare both scopes:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory", "inventory::spi" }
)
package com.example.shop.order;
```

Expose only the contract group that needs to be shared. Do not mark `internal` as a named interface just to make verification errors disappear.

## 8. Comparing Closed, Named Interface, and Open Modules

These three options produce different access scopes:

| Organization approach | Root package | Selected subpackages | Remaining subpackages |
|---|---|---|---|
| Default Closed | Exposed | None, unless a named interface is declared | Internal |
| Closed + Named Interface | Exposed | Exposed by name | Internal |
| Open module | Exposed | Exposed | Exposed |

An open module is declared on the root package:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.example.shop.legacyinventory;
```

When a module is open, every package belonging to the module falls within the exposed surface according to the Spring Modulith model. This removes the distinction of internal packages for consuming modules. It should only be chosen when all packages are genuinely designed to be shared or during an intentional transition period.

If only one subpackage is needed, a named interface keeps the exposed surface smaller and easier to manage.

## 9. A Package Named `internal` Is Not the Only Factor

Spring Modulith does not require internal packages to be named `internal`. The closed rule applies to any subpackages of a module that have not been exposed, regardless of their name.

For example, all of the following packages are internal by position if they lack exposure metadata:

```text
com.example.shop.inventory
├── InventoryAvailability.java
├── application
├── domain
├── persistence
├── repository
└── adapter
```

If another module references `com.example.shop.inventory.persistence.JpaInventoryRepository`, that dependency violates encapsulation just like referencing `inventory.internal.JpaInventoryRepository`.

Package names help humans understand code organization intent. Architectural rules are determined by package position and exposure metadata, not solely by the word `internal`.

## 10. How to Read Encapsulation Errors

When `ApplicationModules.verify()` reports that a module accesses an internal package, trace the following information:

1. **Consumer:** which module contains the class importing or referencing the reported type?
2. **Provider:** which module does the referenced type belong to?
3. **Target type's package:** is the type in the root package or a subpackage?
4. **Exposure metadata:** is the subpackage annotated with `@NamedInterface`, or is the provider an open module?
5. **Whitelist:** does the consumer declare the appropriate dependency in `allowedDependencies`?
6. **Business intent:** does the consumer genuinely need that type, or only a capability that can be provided through the root API?

For example, if the error indicates that `order` accesses `InventoryRepository` in `inventory.internal`, the usual resolution is to replace the dependency with `InventoryAvailability` in the root package. If the repository is genuinely a shared integration contract, design a dedicated named interface with appropriate API types rather than exposing the implementation repository.

## 11. Automated Module Boundary Verification

Include `ApplicationModules.verify()` in the test suite to check modules across the entire application:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleEncapsulation() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When a closed module is referenced via an unexposed subpackage, the architecture test fails. After moving the consumer to the root API package or a named interface, re-run the test to confirm the dependency complies.

This architecture check differs from a Spring context test:

- `ApplicationModules.verify()` checks cross-module references, encapsulation, and dependency rules.
- `@SpringBootTest` or context tests confirm that beans are registered, dependency injection works, and the application can start.

An internal implementation bean can still be component-scanned and injected through a public interface. That does not require the consumer to import the implementation class.

## 12. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| A `public` class can be freely used by other modules | Java allows accessing the type, but Spring Modulith still blocks references to internal subpackages of a closed module. |
| Only packages named `internal` are blocked | Any unexposed subpackage is internal according to the model, including `persistence`, `domain`, or `repository`. |
| Adding a module to `allowedDependencies` opens all of its packages | The whitelist allows depending on the module; encapsulation still restricts which packages can be referenced. |
| `@NamedInterface` creates a new module | It exposes a subpackage as an API group belonging to the current module. |
| Renaming the `internal` package to `api` automatically makes it public | Appropriate exposure metadata is required; renaming a folder does not change module boundaries. |
| Component scan registering a bean means other modules are allowed to import that class | Bean registration and module encapsulation are two separate mechanisms. |
| Using an Open module is always the right fix | Open exposes all packages; if only one API group is needed, Named Interface keeps the scope narrower. |

## 13. Checklist for Keeping Internal Subpackages Closed

- [ ] Identify the root package and subpackages of each module.
- [ ] Keep modules in the `CLOSED` state unless there is a clear architectural reason to open them.
- [ ] Place contracts needed by consumers in the root package or an appropriate named interface.
- [ ] Keep repositories, adapters, and implementations in internal subpackages.
- [ ] Do not treat the `public` modifier as a way to expose a module API.
- [ ] Declare `allowedDependencies` on the consumer when a whitelist is needed.
- [ ] When exposing a subpackage, use `@NamedInterface` and the `module::interface` dependency syntax.
- [ ] Do not use `OPEN` just to silence an internal access error.
- [ ] Run `ApplicationModules.verify()` in architecture tests.
- [ ] Run context tests to confirm implementation beans are injected through the API.

## 14. Conclusion

In Spring Modulith, internal subpackages of a closed module are blocked when another module directly references types inside them, even if those types are declared `public`. This rule is based on package boundaries and module exposure metadata, complementing Java visibility. The name `internal` is merely a readable convention; every unexposed subpackage belongs to the module's internals.

When a consumer needs a business capability, place a stable contract in the root package and keep implementations and repositories inside the owning module. If a subpackage must be shared, expose that exact package with `@NamedInterface` and declare the corresponding dependency. `allowedDependencies` controls which modules a consumer may depend on, while `ApplicationModules.verify()` helps catch unauthorized internal access. As a result, a module can change its implementation without leaking internal details to other modules.

## References

- [Spring Modulith — Fundamentals: Application Modules and Module Structure](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — `@ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — `@NamedInterface` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)

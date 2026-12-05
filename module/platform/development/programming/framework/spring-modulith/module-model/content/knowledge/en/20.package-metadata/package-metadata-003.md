# `@NamedInterface` on Package Metadata

In Spring Modulith, the base package of an application module is its default API package. Subpackages are typically kept internal so the module can change its implementation without affecting consumers. When you need to expose a subpackage as part of a named API, you can attach `@NamedInterface` to the package's metadata using a `package-info.java` file.

A named interface creates an API surface that can be referenced explicitly. For example, the `inventory` module can expose the `spi` package under the name `spi`; the `order` module then only needs to depend on `inventory::spi`. This lets you expose just the contracts that need to be shared while keeping other packages like `internal` or `persistence` closed.

In `SPRING_MODULITH_MODULE_MODEL`, `@NamedInterface` is a key tool for defining public APIs and controlling dependencies between modules in a modular monolith.

## 1. Why Are Named Interfaces Needed?

Suppose the `inventory` module has this structure:

```text
com.example.shop.inventory
├── InventoryAvailability.java
├── spi
│   ├── package-info.java
│   └── StockReservation.java
├── reporting
│   ├── package-info.java
│   └── InventoryReport.java
└── internal
    ├── InventoryRepository.java
    └── DefaultInventoryAvailability.java
```

The `inventory` module might want to expose two groups of contracts:

- `spi`: types used for cross-module integration or external adapters.
- `reporting`: query or data types used for reporting.

Classes in `internal` remain implementation details. Without a named interface, other modules cannot directly reference those subpackages when the provider is a closed module.

`@NamedInterface` addresses selective exposure: the provider module decides which packages count as additional APIs, and consuming modules can reference those exact named interfaces in their dependency rules.

## 2. What Is a Named Interface?

A named interface is a group of Java types exposed by an application module under a logical name. This group typically corresponds to a subpackage and is declared using `@NamedInterface`.

An application module can have:

1. **Base package API:** types placed directly in the module's base package.
2. **Named interface:** a subpackage exposed under its own name.
3. **Internal packages:** other subpackages that are not exposed.

For example:

```text
inventory module
├── base package API
├── spi             // named interface: spi
├── reporting       // named interface: reporting
└── internal        // internal package
```

A named interface still belongs to the `inventory` module; it does not create a new application module. The name `spi` is the interface name used in dependency metadata, while the full package remains `com.example.shop.inventory.spi`.

## 3. Declaring `@NamedInterface` in `package-info.java`

In Java, the common way to expose an entire subpackage is to create `package-info.java` in that package and place `@NamedInterface` before the package declaration.

For example, the file:

```text
src/main/java/com/example/shop/inventory/spi/package-info.java
```

Contents:

```java
/**
 * SPI contracts exposed by the inventory module.
 */
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

The annotation has the name `spi`, so the `com.example.shop.inventory.spi` package is exposed as the `spi` named interface of the `inventory` module.

Another package can expose the name `reporting`:

```java
/**
 * Contracts for inventory queries and reporting.
 */
@org.springframework.modulith.NamedInterface("reporting")
package com.example.shop.inventory.reporting;
```

Each file must declare the exact package corresponding to its directory. `package-info.java` must reside in a compiled source set, and the package metadata must be present on the classpath analyzed by Spring Modulith.

## 4. Complete Provider Structure

Example of the `inventory` module exposing its base package API and two named interfaces:

```text
src/main/java/com/example/shop/inventory
├── InventoryAvailability.java
├── package-info.java
├── spi
│   ├── package-info.java       // @NamedInterface("spi")
│   └── StockReservation.java
├── reporting
│   ├── package-info.java       // @NamedInterface("reporting")
│   └── InventoryReport.java
└── internal
    ├── InventoryRepository.java
    └── DefaultInventoryAvailability.java
```

The base package can carry its own module metadata:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory Management"
)
package com.example.shop.inventory;
```

The `spi` and `reporting` packages are exposed via their own annotations in each package. The `internal` package has no `@NamedInterface`, so it remains an internal package of the `inventory` module.

Note the annotation placement:

- `@ApplicationModule` is placed on the module base package.
- `@NamedInterface` is placed on the subpackage to expose.

Do not place `@NamedInterface` on the base package intending to turn the entire module into a named interface. The base package is already the module's default API package.

## 5. Using a Named Interface in `allowedDependencies`

Once the provider exposes a named interface, a consumer can reference it using the syntax:

```text
module-identifier::named-interface-name
```

For example, the `order` module only needs the `StockReservation` contract from `inventory.spi`. Set the whitelist in `order`'s `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.order;
```

The two parts of the value:

- `inventory`: identifier of the providing application module.
- `spi`: name declared in `@NamedInterface("spi")`.

Code in `order` can import the contract:

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.spi.StockReservation;

class PlaceOrderService {

    private final StockReservation reservation;

    PlaceOrderService(StockReservation reservation) {
        this.reservation = reservation;
    }
}
```

The consumer depends on the exposed contract without needing to know how `inventory`'s repositories or implementations are organized.

## 6. Distinguishing Module Identifier and Named Interface Name

In `inventory::spi`, `inventory` and `spi` play different roles:

| Component | Where It Comes From | Example |
|---|---|---|
| Module identifier | Logical name of the application module, by default inferred from the base package or set via `id` | `inventory` |
| Named interface name | Value of `@NamedInterface` on the exposed package | `spi` |
| Fully qualified package | Package declaration in Java | `com.example.shop.inventory.spi` |

Do not use the full package name instead of the `inventory::spi` syntax in `allowedDependencies`. If the module has an explicit identifier, the part before `::` must use that identifier.

For example, if the provider has package `com.example.shop.stock` but declares `@ApplicationModule(id = "inventory")`, consumers still reference `inventory::spi` if the provider's named interface is named `spi`.

## 7. Base Package API and Named Interfaces Are Two Separate Scopes

Declaring a dependency on a plain module identifier allows using the base package API. A dependency on a named interface allows using the subpackage exposed with the corresponding name.

For example:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory",
        "inventory::spi"
    }
)
package com.example.shop.order;
```

In the configuration above, `order` is permitted to use:

- The API in the `com.example.shop.inventory` base package.
- Types belonging to `inventory`'s `spi` named interface.

If only `inventory::spi` is declared, the consumer is restricted to that named interface. If only `inventory` is declared, the consumer is permitted to depend on the base package API according to the configured whitelist. Other internal packages such as `inventory.internal` remain unexposed.

## 8. Wildcards with Named Interfaces

When a provider has multiple named interfaces and a consumer needs to use all of them, you can use the `*` wildcard:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::*"
)
package com.example.shop.order;
```

`inventory::*` permits all named interfaces exposed by the `inventory` module, but does not include the base package API.

If the consumer needs both the base package and all named interfaces, use `**`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::**"
)
package com.example.shop.order;
```

Comparison table:

| Declaration | Base Package API | Named Interface |
|---|---:|---:|
| `inventory` | Yes | No |
| `inventory::spi` | No | Only `spi` |
| `inventory::*` | No | All named interfaces |
| `inventory::**` | Yes | All named interfaces |

Wildcards only expand scope within the module specified before `::`. They do not grant permission to depend on every module in the application and do not expose unexposed internal packages.

## 9. One Named Interface Can Be Used by Multiple Consumers

A named interface is a contract published by a provider. Multiple consumers can depend on the same named interface if business needs align.

For example:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.order;
```

And:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.warehouseintegration;
```

Both `order` and `warehouseintegration` are allowed to reference the contract in `inventory.spi`. The provider still owns the interface and can change internal implementations as long as compatibility with the exposed contract is preserved.

Having multiple consumers share a named interface does not mean the provider must expose every type in the module. Only types belonging to the exposed package are part of that API surface.

## 10. Named Interfaces Do Not Create New Application Modules

A package annotated with `@NamedInterface` still belongs to the parent application module. For example:

```text
com.example.shop.inventory
├── InventoryAvailability.java
├── spi                         // @NamedInterface("spi")
│   └── StockReservation.java
└── internal
    └── InventoryRepository.java
```

`inventory.spi` is an API group of the `inventory` module, not an independent `spi` module. It has no separate dependency graph and does not replace the parent module's identifier.

If you want a subpackage to become a nested application module, you must use the corresponding module detection mechanism and module annotation. Do not confuse `@NamedInterface` with `@ApplicationModule`.

## 11. Named Interfaces vs. Open Modules

Named interfaces selectively expose subpackages; an Open module opens all packages belonging to the module according to Spring Modulith rules.

| Criterion | Closed + Named Interface | Open module |
|---|---|---|
| Base package API | Exposed | Exposed |
| Selected subpackages | Exposed by name | Exposed |
| Unselected subpackages | Remain internal | Also exposed |
| Exposure scope | Restricted | Broad across the whole module |
| How to declare | `@NamedInterface("spi")` on subpackage | `@ApplicationModule(type = Type.OPEN)` on base package |

Open module example:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.example.shop.legacyinventory;
```

Only use an Open module when all packages of the provider are truly designed for consumer use or during an intentional migration phase. If you only need to share `spi`, a Named Interface maintains better encapsulation.

## 12. Named Interfaces Do Not Change Java Visibility

`@NamedInterface` is architectural metadata, not a replacement for Java access modifiers. If a consumer in another package needs to import an interface, that interface must still have the appropriate visibility, typically `public`.

For example:

```java
package com.example.shop.inventory.spi;

public interface StockReservation {

    boolean reserve(String sku, int quantity);
}
```

Package annotation:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

The two conditions complement each other:

- Java visibility allows consumer code to access the type at the language level.
- Spring Modulith metadata allows that type to be used across module boundaries.

A `public` class in an unexposed package can still be blocked by `ApplicationModules.verify()`. Conversely, an exposed package does not turn a package-private class into `public`.

## 13. Common Mistakes When Declaring Package Metadata

| Mistake | Cause and Resolution |
|---|---|
| Placing `@NamedInterface` in the module base package | Place the annotation on the subpackage to expose; the base package is already the default API. |
| File declares the wrong package | Ensure `package ...;` matches the directory path exactly. |
| Using the wrong name in `allowedDependencies` | The part before `::` must be the module identifier; the part after must match the name in `@NamedInterface`. |
| Consumer imports an unexposed subpackage | Add `@NamedInterface` on the provider if it is an API meant to be exposed, or move the consumer to the base package API. |
| Thinking the annotation registers Spring beans | `@NamedInterface` only describes module APIs; beans still need stereotypes or `@Bean`. |
| Thinking `public` automatically exposes a package | Java visibility does not replace module metadata. |
| Package metadata is not recognized | Check whether `package-info.java` is compiled and present on the analyzed classpath. |
| Using `@NamedInterface` to create a nested module | A named interface is an API group belonging to a parent module; nested modules require module annotations and appropriate detection. |

## 14. Verifying Named Interfaces with `ApplicationModules.verify()`

After declaring package metadata and consumer dependencies, include architecture verification in your test suite:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesNamedInterfaceDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If a consumer declares `inventory::spi` while the provider has not exposed the `spi` named interface, or if the consumer references a package not belonging to that named interface, the architecture check will report the corresponding error.

When the test fails, verify in order:

1. Does the provider have `package-info.java` in the right subpackage?
2. Does the annotation have the exact name `@NamedInterface("spi")`?
3. Does the consumer use the right module identifier?
4. Does the name after `::` match the named interface name?
5. Does the referenced type actually reside in the exposed package?
6. Does the Java type have suitable visibility for the consumer to use?

`verify()` checks module boundaries and dependencies. It does not replace a Spring context test to confirm that beans are registered and injected successfully.

## 15. Process for Exposing a Subpackage

When you need to share a subpackage from a provider module, follow these steps:

1. **Identify the contracts to share.** Only select types consumers actually need.
2. **Choose the right package.** Group contracts with the same purpose into a clear subpackage.
3. **Create package metadata.** Add `package-info.java` to the exact package.
4. **Mark with `@NamedInterface`.** Use a short, stable, meaningful name such as `spi` or `reporting`.
5. **Ensure Java visibility.** Types that consumers need to import must have appropriate modifiers.
6. **Declare the dependency on the consumer.** Use `provider::interface` in `allowedDependencies` when the module enforces a whitelist.
7. **Keep implementations internal.** Do not put repositories or adapters into a named interface unless they are contracts meant to be shared.
8. **Verify architecture.** Run `ApplicationModules.verify()` to confirm packages and dependencies are modeled correctly.
9. **Verify runtime when needed.** Use Spring context tests to confirm beans providing the contracts are registered and injected successfully.

## 16. Checklist for Using `@NamedInterface`

- [ ] Identify the provider module and the subpackage to expose.
- [ ] Keep the base package API for the module's primary contracts.
- [ ] Create `package-info.java` in the subpackage to expose.
- [ ] Place `@NamedInterface("...")` before the package declaration.
- [ ] Ensure the package metadata file is compiled and on the classpath.
- [ ] Name the named interface concisely, stably, and reflectively of the API's purpose.
- [ ] Keep `internal`, `persistence`, and other implementation packages closed.
- [ ] Ensure shared types have appropriate Java visibility.
- [ ] Declare `provider::interface` on the consumer if using `allowedDependencies`.
- [ ] Do not confuse a named interface with a nested application module or an Open module.
- [ ] Run `ApplicationModules.verify()` to check dependencies and encapsulation.

## 17. Conclusion

`@NamedInterface` on package metadata allows a module to expose a subpackage as a named API group. In Java, the annotation is typically placed in `package-info.java` of the package to expose. Consumers reference that API group via the `module-identifier::named-interface` syntax in `allowedDependencies` when a whitelist is applied.

A named interface still belongs to the provider module, does not create a new application module, and does not alter Java visibility or bean registration. It allows selective exposure of part of an API while unmarked packages remain internal to a closed module. Choose packages and interface names according to the contracts that actually need to be shared, declare dependencies on the consumer side, and use `ApplicationModules.verify()` to protect the designed boundaries.

## References

- [Spring Modulith — Fundamentals: Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — `@NamedInterface` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Spring Modulith — `@ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)

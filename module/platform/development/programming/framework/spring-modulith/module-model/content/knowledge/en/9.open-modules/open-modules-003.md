# Unnamed named interface in open modules

When an application module is declared with type `OPEN`, Spring Modulith creates an implicit **unnamed named interface** for that module. This implicit interface contains the types in the base package and all sub-packages of the module, including packages commonly named `internal`. Types that have been explicitly assigned to a dedicated named interface are separated from this implicit interface.

The name may sound contradictory: an interface called a *named interface* yet *unnamed*. In the Spring Modulith model, "named interface" is the general term for a group of types treated as a module's API; "unnamed" means that group has no custom name assigned by the developer. When declaring dependencies, a consuming module references this group by the single module name, such as `inventory`, without the `::interfaceName` part.

After this lesson, you will be able to:

- Explain how an unnamed named interface is created in an open module.
- Distinguish types belonging to the implicit interface from types assigned to an explicit named interface.
- Read and write `allowedDependencies` to reference the appropriate part of an open module's API.
- Understand the limitations and suitable use cases of open modules.

## 1. How does an open module create the implicit interface?

In a `CLOSED` module, Spring Modulith treats the base package as the API by default. Sub-packages are considered internal unless the package or types within it are exposed via `@NamedInterface`.

With an `OPEN` module, type grouping changes: Spring Modulith places all types in the base package and sub-packages into the unnamed named interface. Therefore, classes located in `internal`, `persistence`, `service`, or other sub-packages also belong to the implicit interface if they have not been assigned to an explicit named interface.

For example, the `inventory` module has the structure:

```text
com.acme.shop.inventory
├── InventoryManagement.java
├── internal
│   ├── StockRepository.java
│   └── DefaultInventoryService.java
├── model
│   └── StockItem.java
└── spi
    ├── package-info.java
    └── StockReservation.java
```

If `inventory` is an open module and `spi` is annotated with `@NamedInterface("spi")`, the type groups are modeled as follows:

| Package | Where Spring Modulith places types | Can be referenced via |
|---|---|---|
| `inventory` | Unnamed named interface | `inventory` |
| `inventory.internal` | Unnamed named interface | `inventory` |
| `inventory.model` | Unnamed named interface | `inventory` |
| `inventory.spi` | Explicit named interface `spi` | `inventory::spi` |

Thus, sub-packages without a separate annotation are grouped into the open module's implicit interface. Packages or types annotated with `@NamedInterface` belong to their corresponding named interface instead of the unnamed interface.

```mermaid
flowchart TD
    subgraph inventory["Open module: inventory"]
        unnamed["Unnamed named interface"]
        root["Base package"]
        internal["inventory.internal"]
        model["inventory.model"]
        spi["Named interface: spi"]
        root --> unnamed
        internal --> unnamed
        model --> unnamed
        spi -->|"Explicitly assigned"| named["Separated from unnamed interface"]
    end
```

## 2. Declaring an `OPEN` module

Place the `@ApplicationModule` annotation in `package-info.java` of the module's base package:

```java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.inventory;
```

`type = OPEN` instructs Spring Modulith to apply open module semantics when building the model and verifying dependencies. No separate annotation is needed to create the unnamed interface; this interface is implicitly created by Spring Modulith from the module's types.

Do not confuse this implicit interface with writing `@NamedInterface` without passing a name. For an annotation placed on a package, omitting the name makes Spring Modulith use the local package name as the default name. An open module's unnamed interface is a part of the model generated automatically from types not assigned to an explicit named interface.

Types in sub-packages without `@NamedInterface` will belong to the unnamed interface. For example, `StockRepository` in `inventory.internal` is grouped into this interface even though the package is named `internal`.

Note that placing a type into the unnamed interface is a rule of Spring Modulith's architectural model. It does not change Java access modifiers. A package-private top-level class still cannot be directly imported by code in another package. Types that need to be used by other modules must have appropriate Java visibility, typically `public`.

## 3. Separating part of the API into an explicit named interface

An open module does not force every type to reside in the same implicit interface. You can still create named interfaces for contract groups that need their own name.

In `src/main/java/com/acme/shop/inventory/spi/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
```

Example contract in this package:

```java
package com.acme.shop.inventory.spi;

public interface StockReservation {

    ReservationResult reserve(String sku, int quantity);
}
```

When analyzing the open module, Spring Modulith places the types in `inventory.spi` into the `spi` named interface. These types are no longer counted in the unnamed named interface. Other sub-packages not assigned to a named interface remain in the implicit interface.

You can annotate a specific type instead of an entire package when you need to group contracts by type. The `@NamedInterface` annotation supports both package and type targets. For a directly annotated type, place the annotation on the public type and use the desired interface name:

```java
package com.acme.shop.inventory;

@org.springframework.modulith.NamedInterface("spi")
public interface StockReservation {

    ReservationResult reserve(String sku, int quantity);
}
```

When the annotation is placed on a type, only that type and related types are included in the named interface by Spring Modulith according to the propagation rules of the version in use. Annotating a package with `package-info.java` is usually more readable when an entire package serves as a contract.

## 4. Referencing the unnamed interface in `allowedDependencies`

When a consuming module declares a dependency on an open module using the single module name, such as `inventory`, Spring Modulith interprets that as a dependency on the target module's unnamed named interface.

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory"
)
package com.acme.shop.checkout;
```

With this configuration, `checkout` is allowed to reference types belonging to `inventory`'s unnamed interface. Because `inventory` is an open module, this group also includes types in sub-packages not assigned to an explicit named interface, such as `inventory.internal` and `inventory.model`.

If `checkout` needs to use the `spi` named interface, declare that interface separately:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {
                "inventory",
                "inventory::spi"
        }
)
package com.acme.shop.checkout;
```

The two entries allow two different groups of types: `inventory` references the unnamed interface, while `inventory::spi` references the `spi` named interface.

Spring Modulith also supports wildcards in dependency identifiers:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::**"
)
package com.acme.shop.checkout;
```

`inventory::**` allows depending on every exposed part of the module's API, including the unnamed interface and explicit named interfaces. Meanwhile, `inventory::*` selects only explicit named interfaces and excludes the base package/unnamed interface.

| Declaration | Exposed part of `inventory` API allowed |
|---|---|
| `inventory` | Unnamed interface |
| `inventory::spi` | Named interface `spi` |
| `inventory::*` | All explicit named interfaces |
| `inventory::**` | Unnamed interface and all explicit named interfaces |

Allowlist rules on the consuming module remain in effect. The fact that the target module is `OPEN` does not automatically bypass `allowedDependencies` declared on the calling module. The open module determines which types belong to its own interfaces; the calling module's allowlist determines which interfaces it is allowed to use.

## 5. Verifying the interface model

You can use `ApplicationModules` to inspect the discovered module model and `verify()` to check dependencies:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        var modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
        modules.verify();
    }
}
```

When reading the output, locate the `inventory` module, its module type as `OPEN`, and which types belong to the unnamed interface or the `spi` named interface. Then compare them against the interfaces declared in `checkout`'s `allowedDependencies`.

Several scenarios to test:

1. Let `checkout` declare `allowedDependencies = "inventory"`, then reference a `public` type in `inventory.internal`. The dependency belongs to the unnamed interface and is accepted by this allowlist.
2. Annotate the `inventory.spi` package with `@NamedInterface("spi")`, then declare only `allowedDependencies = "inventory"`. A dependency on `StockReservation` belongs to `inventory::spi` and is not covered by the `inventory` entry.
3. Add `inventory::spi` to the allowlist and verify the dependency on `StockReservation` is accepted.
4. Try `inventory::*` and `inventory::**` to observe the difference between all explicit named interfaces and the entire exposed API.

`verify()` checks the module model and declared dependency relationships. Keep this test in your architecture test suite so package or allowlist changes are detected during development.

## 6. When should you use an open module?

Open modules are primarily useful when introducing Spring Modulith into a legacy codebase. The application may already have many sub-packages used directly by other modules. Opening a module lets the team apply architecture verification first, then gradually extract stable contracts into API packages and named interfaces.

In an already well-modularized application, an open module is often a sign that package boundaries are not tight enough yet. When every sub-package is placed into the unnamed interface, other modules can depend on implementation details. This increases the blast radius of changes that can affect consuming modules.

A migration path can consist of:

1. Declare the module `OPEN` to begin verifying a legacy application.
2. Inventory the types in the unnamed interface currently used by other modules.
3. Select stable business contracts and move them into the API package or named interfaces.
4. Update `allowedDependencies` so consuming modules only reference the required contracts.
5. Switch the module back to `CLOSED` once internal dependencies have been eliminated or addressed.

When a module is `OPEN`, Spring Modulith does not include that module in the dependency cycle detection algorithm. Therefore, open modules also do not fully contribute to detecting dependency cycles the way `CLOSED` modules do. This is another reason to treat `OPEN` as a transitional step rather than a long-term default state for business modules.

## 7. Key takeaways

The unnamed named interface is an implicit interface without a custom name. In an open module, Spring Modulith places types in the base package and all sub-packages into this interface, except for types explicitly assigned to an explicit named interface. Consuming modules reference the implicit interface by the single module name, such as `inventory`, and reference a named interface using the syntax `inventory::spi`. `inventory::**` covers the entire exposed API. Use open modules primarily for migrating legacy codebases, then gradually narrow contracts to restore clear module boundaries.

## References

- [Spring Modulith Fundamentals – Open Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.advanced.open)
- [Spring Modulith Fundamentals – Named Interfaces and Explicit Application Module Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.named-interfaces)
- [ApplicationModule.Type API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.Type.html)
- [NamedInterface API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/NamedInterface.html)

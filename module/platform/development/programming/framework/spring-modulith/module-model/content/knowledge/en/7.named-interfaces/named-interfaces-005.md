# Allowing Other Modules to Access Exposed Packages

Under Spring Modulith's default conventions, the root package of an application module is the API package that other modules are allowed to reference. Sub-packages such as `internal`, `spi`, or `reporting` are treated as internal unless the module explicitly exposes them. When you need to share a sub-package with other modules, you can mark that package with `@NamedInterface` to create a **named interface**.

A named interface lets a module expose an additional API slice with a clear name and purpose. Consuming modules can declare a dependency on that exact named interface using the `module::named-interface` syntax in `allowedDependencies`. This allows the development team to control which packages are accessible and avoid opening up the module's entire internal implementation.

In `SPRING_MODULITH_MODULE_MODEL`, named interfaces are a key mechanism for defining public APIs and managing dependencies between packages. This lesson focuses on how to expose a package, how other modules declare access permissions, and how to verify those boundaries.

## 1. Why expose a package?

Suppose the `order` module has the following structure:

```text
com.example.shop.order
├── OrderManagement.java
├── spi
│   ├── OrderLookup.java
│   └── package-info.java
└── internal
    ├── OrderManagementImpl.java
    └── OrderRepository.java
```

By default convention:

- `com.example.shop.order` is the root API package. Other modules can reference `OrderManagement`.
- `com.example.shop.order.internal` is an internal package. Other modules must not reference `OrderManagementImpl` or `OrderRepository`.
- `com.example.shop.order.spi` is also an internal package until explicitly exposed.

Suppose the `billing` module needs to use `OrderLookup` in `order.spi`. If it simply imports this class without the package being exposed, Spring Modulith treats that as accessing an internal package and reports a violation during architecture verification.

A named interface solves this by exposing `order.spi` as a named contract, such as `spi`. The `billing` module can use that contract without accessing `order.internal`.

## 2. Marking a package with `@NamedInterface`

To expose the `com.example.shop.order.spi` package, create or update the `package-info.java` file directly in that package:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.order.spi;
```

The annotation assigns the name `spi` to the package. Types inside the marked package belong to the `spi` named interface of the `order` module.

For example, the exposed contract:

```java
package com.example.shop.order.spi;

public interface OrderLookup {

    boolean exists(String orderId);
}
```

Other modules can reference `OrderLookup` because the `order.spi` package has been exposed. The name `spi` describes the role of the contract group: Service Provider Interface, meaning an interface intended for integration or extension.

You can choose other names depending on the purpose, such as `reporting`, `integration`, or `events`. The name should clearly convey the API group the package provides. Each package to expose must be marked intentionally; merely naming a folder `api` or `spi` does not automatically turn the package into a public interface.

## 3. Declaring dependencies from the consuming module

Once `order.spi` is exposed, the `billing` module can declare a dependency on that named interface in its module `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::spi"
)
package com.example.shop.billing;
```

The `order::spi` syntax consists of two parts:

- `order`: logical name of the providing application module.
- `spi`: name of the named interface exposed inside that module.

With this declaration, code inside the `billing` module is permitted to reference types in `order.spi`. For example:

```java
package com.example.shop.billing.internal;

import com.example.shop.order.spi.OrderLookup;
import org.springframework.stereotype.Service;

@Service
class BillingService {

    private final OrderLookup orderLookup;

    BillingService(OrderLookup orderLookup) {
        this.orderLookup = orderLookup;
    }

    boolean canCreateInvoice(String orderId) {
        return orderLookup.exists(orderId);
    }
}
```

`billing` depends on the `OrderLookup` contract, not on repositories or internal implementation classes of `order`. The `order` module can change how it looks up orders without forcing `billing` to know about storage details.

`@NamedInterface` only exposes the package in the module model. This annotation does not create Spring beans, configure component scanning, or inject implementations on its own. If an exposed type is a Spring bean, the owning module must still register the bean using stereotype annotations or `@Bean` as usual.

## 4. Understanding the scope of `allowedDependencies`

When a module declares `allowedDependencies`, that list defines the modules or named interfaces it is permitted to reference. Therefore, choose the exact API scope that the consumer genuinely needs.

| Declaration | Permitted scope from the `order` module |
|---|---|
| `"order::spi"` | Only the `spi` named interface; does not permit the root API package `order` |
| `"order"` | The root API package of the `order` module |
| `{ "order", "order::spi" }` | The root API package and the `spi` named interface |
| `"order::*"` | All explicitly declared named interfaces; excludes the root API package |
| `"order::**"` | The root API package and all explicitly declared named interfaces |

For example, if `billing` needs both `OrderManagement` in the root package and `OrderLookup` in `order.spi`, you can declare:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "order", "order::spi" }
)
package com.example.shop.billing;
```

Or if you genuinely want to allow access to all exposed APIs of `order`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::**"
)
package com.example.shop.billing;
```

`*` and `**` have different scopes: `*` covers only named interfaces; `**` covers both the root package and all named interfaces. Use the narrowest scope that satisfies the consuming module's needs to keep dependency contracts easy to understand.

If a module does not declare an explicit `allowedDependencies` list, default rules allow accessing the root API package and exposed named interfaces of referenced modules. Once you declare an allowlist, list all the packages or named interfaces that are actually needed.

## 5. A module can expose multiple packages

A module can publish multiple API groups with different purposes. For example:

```text
com.example.shop.order
├── OrderManagement.java
├── spi
│   ├── package-info.java       // @NamedInterface("spi")
│   └── OrderLookup.java
├── reporting
│   ├── package-info.java       // @NamedInterface("reporting")
│   └── OrderReportView.java
└── internal
    ├── OrderManagementImpl.java
    └── OrderRepository.java
```

The metadata files can be declared as follows:

`order/spi/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.order.spi;
```

`order/reporting/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("reporting")
package com.example.shop.order.reporting;
```

Then a consuming module can depend on just one API group:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::reporting"
)
package com.example.shop.analytics;
```

The `analytics` module is permitted to use types in `order.reporting`. Another module might only be permitted to use `order::spi`. These API groups are managed independently, ensuring each consuming module receives only the access it needs.

## 6. Named interfaces do not turn packages into new modules

A named interface still belongs to the application module that owns that package. For example, `com.example.shop.order.spi` remains part of the `order` module; the name `spi` is merely the label of an exposed API group.

This differs from a nested application module:

| Named interface | Nested application module |
|---|---|
| Exposes a sub-package as an API group of the parent module | Creates a separate module boundary inside the parent module structure via the supported mechanism |
| Uses `@NamedInterface("spi")` | Uses `@ApplicationModule` on a sub-package according to the nested module rules of that version |
| Dependency references `order::spi` | Dependency references the module by its logical module identifier |
| Does not create an independent module | Modeled as a nested module |

If a package only needs to share a few interfaces or DTOs, a named interface is usually the right choice. If a package has its own business responsibilities, dependency rules, and lifecycle, evaluate whether it should become a nested module.

## 7. Keeping internals encapsulated

After exposing `order.spi`, the other packages of the `order` module remain hidden by convention:

```text
com.example.shop.order
├── OrderManagement.java       // default API
├── spi                        // exposed named interface
│   ├── package-info.java
│   └── OrderLookup.java
└── internal                   // still internal
    ├── OrderManagementImpl.java
    └── OrderRepository.java
```

The `billing` module is allowed to import `OrderLookup` if it has declared `order::spi`. It is not allowed to import `OrderRepository` or `OrderManagementImpl` merely because those classes have the `public` modifier.

Do not mark an entire `internal` package as a named interface as a quick fix for access errors. Doing so exposes implementation details that other modules do not need to know about. Put only the contracts that need to be shared into a dedicated API package, and keep repositories and implementations inside the owning module.

## 8. Verifying named interfaces and dependencies

Spring Modulith can verify module relationships using `ApplicationModules.verify()`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class NamedInterfaceTests {

    @Test
    void verifiesNamedInterfaceDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

With the example structure, verification accepts `billing` using `OrderLookup` when `order.spi` is exposed and `billing` declares the `order::spi` dependency. If `billing` is only permitted to use `order::spi` yet references `OrderManagement` in the root package, verification reports a disallowed dependency.

When verification fails, check:

1. Is the package containing the type referenced by the consuming module marked with `@NamedInterface`?
2. Does the name in `@NamedInterface` match the part after `::` in `allowedDependencies`?
3. Is the logical module name before `::` accurate?
4. Did the consuming module also declare the root API package if it needs the default API?
5. Is the referenced type genuinely a contract that should be exposed, or should it remain internal?

You can also inspect the module model using:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
```

The output helps inspect modules, base packages, and exposed components. Combine inspection with `verify()` to catch both misconfigured exposures and inappropriate dependencies.

## 9. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Simply creating a package named `spi` exposes it | The package must be marked with `@NamedInterface` or the equivalent declaration mechanism. |
| `@NamedInterface` creates a new application module | A named interface is only an exposed API group inside the module owning the package. |
| `allowedDependencies = "order::spi"` grants access to all APIs of `order` | This declaration only permits the `spi` named interface, excluding the root API package. |
| `order::*` and `order::**` are identical | `*` includes only named interfaces; `**` includes both the root package and named interfaces. |
| Exposing a package automatically registers Spring beans | `@NamedInterface` describes architectural boundaries; beans still need to be configured separately in Spring. |
| `public` classes in internal packages can be imported freely | Java permits the import, but Spring Modulith can still detect a module boundary violation. |
| Exposing the whole `internal` package is a valid way to fix verify errors | Only contracts that truly need sharing should be exposed; keep implementations and repositories internal. |

## 10. Package exposure checklist

- [ ] Identify which sub-package genuinely needs to be used by other modules.
- [ ] Create `package-info.java` inside the package to expose.
- [ ] Mark the package with `@NamedInterface("interface-name")`.
- [ ] Place the interfaces, DTOs, or contracts to share inside that package.
- [ ] Keep repositories and implementations in internal packages.
- [ ] In the consuming module, declare `allowedDependencies = "module::named-interface"` when using an allowlist.
- [ ] Add a dependency on the root API package if the consuming module also needs the default API.
- [ ] Choose `*` or `**` only when broader access scope is genuinely necessary.
- [ ] Run `ApplicationModules.verify()` to check boundaries.
- [ ] Inspect the model to confirm the named interface is recognized as expected.

## 11. Conclusion

`@NamedInterface` lets an application module expose an additional sub-package as a named API group. Other modules reference that API group using the `module::named-interface` syntax in `allowedDependencies`. This extends the API surface incrementally while keeping other internal packages encapsulated.

When exposing a package, select the right contracts to share, place metadata in `package-info.java`, declare dependencies explicitly on the consuming side, and verify with `ApplicationModules.verify()`. Named interfaces help modules collaborate through stable contracts without depending on each other's implementation details.

## References

- [Spring Modulith — Fundamentals: Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith 1.2 — Fundamentals: Named Interfaces](https://docs.spring.io/spring-modulith/reference/1.2/fundamentals.html)
- [Spring Modulith — `NamedInterface` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/NamedInterface.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)

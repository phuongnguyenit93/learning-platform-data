# Wildcard `*` for Named Interfaces

Spring Modulith allows an application module to explicitly declare which modules it is allowed to depend on using `@ApplicationModule(allowedDependencies = ...)`. When a module needs to use multiple API groups exposed by the same other module, you can use the `*` wildcard in the named interface part to allow access to all declared named interfaces of that module.

This syntax avoids listing every named interface individually when the consuming module genuinely needs all exposed API groups. However, `*` only covers named interfaces; it does not include the root package of the providing module. If the root package is also needed, you can add the module name or use the `**` wildcard.

In `SPRING_MODULITH_MODULE_MODEL`, understanding the exact scope of wildcards helps design clear dependencies, limit access permissions, and verify modular monolith architecture with `ApplicationModules.verify()`.

## 1. What Is a Named Interface?

By default, an application module's root package is the API package that other modules are allowed to reference. Sub-packages such as `spi`, `reporting`, or `integration` remain internal until the module exposes them with `@NamedInterface`.

For example, the `order` module has this structure:

```text
com.example.shop.order
├── OrderManagement.java
├── spi
│   ├── package-info.java
│   └── OrderLookup.java
├── reporting
│   ├── package-info.java
│   └── OrderReport.java
└── internal
    ├── OrderManagementImpl.java
    └── OrderRepository.java
```

The two packages `spi` and `reporting` are exposed separately via metadata placed in `package-info.java`.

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

The `order` module now has three distinguishable API surfaces:

- The root package `com.example.shop.order`, containing `OrderManagement`.
- The named interface `spi`, containing `OrderLookup`.
- The named interface `reporting`, containing `OrderReport`.

The `internal` package remains internal. Exposing `spi` and `reporting` does not make this package an API.

## 2. Declaring a Specific Named Interface

If the `billing` module only needs to use `OrderLookup`, declare a dependency on that exact named interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: spi"
)
package com.example.shop.billing;
```

The part before `::` is the logical name of the providing module (`order`); the part after `::` is the named interface name (`spi`). When declared as above, the `billing` module is allowed to reference types in `order.spi`.

For example:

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

If `billing` only declares `order :: spi`, it is not allowed to reference `OrderManagement` in the root package or `OrderReport` in `order.reporting` under this allowlist.

## 3. Using the `*` Wildcard for All Named Interfaces

When a consuming module needs to use many or all named interfaces of the same module, instead of listing each name, use `*`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: *"
)
package com.example.shop.billing;
```

`order :: *` means the `billing` module is allowed to depend on all named interfaces explicitly declared in the `order` module. With the example above, access includes:

- `order::spi`
- `order::reporting`
- Any other named interfaces declared in `order` in the future.

The wildcard keeps configuration concise when a consuming module needs all API groups exposed by a providing module. When the `order` module adds a new named interface, `billing` is also allowed to reference that new named interface without adding its name to the dependency list.

### `*` Does Not Include the Root Package

An important point to remember is that `*` applies only to named interfaces. It does not grant access to the root package of the providing module.

With this configuration:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: *"
)
package com.example.shop.billing;
```

`billing` is allowed to use `OrderLookup` and `OrderReport`, but is not allowed to use `OrderManagement` in the root package `com.example.shop.order`.

If a module needs both the root package and all named interfaces, there are two ways to declare it:

**Option 1: List the root package and the named interfaces wildcard.**

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "order", "order :: *" }
)
package com.example.shop.billing;
```

**Option 2: Use the double wildcard `**`.**

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: **"
)
package com.example.shop.billing;
```

`order :: **` includes the root package and all exposed named interfaces of the `order` module.

## 4. Comparing `module`, `module :: *`, and `module :: **`

| Declaration | Root Package | All Named Interfaces | Meaning |
|---|---:|---:|---|
| `"order"` | Yes | No | Allows only the root package API |
| `"order :: spi"` | No | No | Allows only the `spi` named interface |
| `"order :: *"` | No | Yes | Allows all named interfaces, excluding the root package |
| `{ "order", "order :: *" }` | Yes | Yes | Allows the root package and all named interfaces |
| `"order :: **"` | Yes | Yes | Equivalent to the row directly above |

The two wildcards have different scopes:

- `*`: every explicitly declared named interface of the specified module.
- `**`: the root package together with every explicitly declared named interface of the specified module.

The wildcard comes after the module name. Therefore, `order :: *` does not mean allowing dependencies on all modules in the application; it only expands the named interface scope of the `order` module.

`allowedDependencies` is an optional configuration. If this attribute is omitted, the module does not enforce an explicit dependency allowlist and still follows Spring Modulith's API/encapsulation rules. If an empty array is declared, the module is not allowed to depend on any other module. Once the allowlist is enabled, values like `order :: *` specify the exact allowed module and interface scope.

## 5. Using Wildcards in a Multi-Dependency List

A module can depend on multiple modules and use different scopes for each. For example, `billing` needs all named interfaces of `order`, but only the root API of `customer`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "order :: *",
        "customer"
    }
)
package com.example.shop.billing;
```

If `billing` also needs `order`'s root API, you can add `"order"` or change it to `"order :: **"`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "order :: **",
        "customer"
    }
)
package com.example.shop.billing;
```

The allowlist declaration should reflect the actual needs of the consuming module. Do not use `**` just to avoid verification errors if the module only needs a single specific named interface.

## 6. Wildcards Are Applied on the Consuming Module Side

`allowedDependencies` is declared on the module creating the dependency, i.e., the consuming module. For example:

```text
billing module
    |
    | allowedDependencies = "order :: *"
    v
order module
    ├── base package API
    ├── named interface: spi
    ├── named interface: reporting
    └── internal package
```

In this diagram, `billing` decides that it is allowed to reference all named interfaces of `order`. The `order` module remains responsible for deciding which packages are exposed with `@NamedInterface`.

Both sides work together:

1. **Providing module:** marks exposed packages with `@NamedInterface`.
2. **Consuming module:** declares the dependency scope in `allowedDependencies`.
3. **Spring Modulith:** checks actual references against exposed APIs and the dependency allowlist.

If the provider has not declared a named interface, a wildcard cannot turn an internal package into an API on its own.

## 7. What Happens When the Providing Module Adds a Named Interface?

Suppose `order` initially has two named interfaces `spi` and `reporting`. The `billing` module declares `order :: *`, so it is allowed to use both.

Later, `order` adds the `integration` package:

```text
com.example.shop.order
├── spi
├── reporting
├── integration
│   ├── package-info.java
│   └── ExternalOrderGateway.java
└── internal
```

The `integration` package only becomes a named interface if marked:

```java
@org.springframework.modulith.NamedInterface("integration")
package com.example.shop.order.integration;
```

Once exposed, `billing` with `order :: *` is also allowed to reference `ExternalOrderGateway`. This is an important characteristic to consider when using wildcards: the allowed scope automatically expands when the provider adds a named interface.

If you need tight control over which contracts `billing` uses, list each named interface individually instead of using a wildcard. Then a new named interface will not automatically be added to `billing`'s allowlist.

## 8. Distinguishing Wildcards from Opening an Entire Module

The `*` wildcard does not open internal packages. It only covers named interfaces explicitly exposed by the provider. Packages like `order.internal` remain outside the allowed access scope.

| Structure of `order` | Allowed by `order :: *`? |
|---|---|
| `com.example.shop.order.OrderManagement` | No |
| `com.example.shop.order.spi.OrderLookup` with `@NamedInterface("spi")` | Yes |
| `com.example.shop.order.reporting.OrderReport` with `@NamedInterface("reporting")` | Yes |
| `com.example.shop.order.internal.OrderRepository` | No |
| Unexposed sub-package | No |

Do not confuse `order :: *` with an `OPEN` module type. An open module allows broader access to internal types according to Spring Modulith rules. The `*` wildcard preserves encapsulation and only allows exposed API groups.

## 9. Verifying Wildcards with `ApplicationModules.verify()`

You can verify all dependencies of the application with an architecture test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesAllowedNamedInterfaceDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

With the `order :: *` configuration, the test allows the consuming module to reference types belonging to `order`'s declared named interfaces. Access to internal packages such as `order.internal` is still rejected.

If the test fails, check:

1. Is the provider package marked with `@NamedInterface`?
2. Is the module name before `::` the right logical name?
3. Is the wildcard placed after `::`, e.g., `order :: *`?
4. Is the referenced type located in an exposed named interface or an internal package?
5. Does the module need the root package API while only `order :: *` is declared?

If the module needs the root package, add `"order"` or use `"order :: **"`. If it only needs part of the API, declare specific named interfaces to avoid unnecessarily broadening the scope.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `order :: *` allows every module in the application | It only allows all named interfaces of the `order` module. |
| `*` includes the root package of `order` | `*` does not include the root package; also add `order` or use `order :: **`. |
| `*` exposes unmarked internal packages | The provider must still expose the package with `@NamedInterface`. |
| The wildcard is declared on the providing module | `allowedDependencies` is declared on the consuming module. |
| Using `*` is equivalent to opening the module | `*` only covers named interfaces; an open module has broader internal access scope. |
| Adding a new named interface does not affect modules using a wildcard | A module using `*` is automatically allowed to reference newly exposed named interfaces from that provider. |

## 11. Checklist for Using the `*` Wildcard

- [ ] Identify the providing module that the current module needs to depend on.
- [ ] Verify that the provider's sub-packages are marked with `@NamedInterface`.
- [ ] Place `allowedDependencies` on the consuming module's root package.
- [ ] Use the `module :: *` syntax to allow all named interfaces of that module.
- [ ] Remember that `*` does not include the root package API.
- [ ] Add `module` or use `module :: **` if the root API is also needed.
- [ ] Avoid wildcards if the module only needs one or two specific named interfaces.
- [ ] Evaluate the impact when the provider exposes a new named interface.
- [ ] Keep `internal` packages encapsulated.
- [ ] Run `ApplicationModules.verify()` to check actual dependencies.

## 12. Conclusion

The `*` wildcard in `allowedDependencies` allows a module to depend on all explicitly exposed named interfaces of another module. The `order :: *` syntax covers only `order`'s named interfaces, excludes the root API package, and does not open internal packages.

If both the root package and all named interfaces are needed, use `order :: **` or combine `order` with `order :: *`. Choose the scope according to actual business needs, keep in mind that wildcards automatically expand when the provider exposes a new named interface, and use `ApplicationModules.verify()` to ensure actual dependencies adhere to designed boundaries.

## References

- [Spring Modulith — Fundamentals: Explicit Application Module Dependencies and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith 1.2 — Fundamentals](https://docs.spring.io/spring-modulith/reference/1.2/fundamentals.html)
- [Spring Modulith — `@ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)

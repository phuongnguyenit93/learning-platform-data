# `@ApplicationModule(allowedDependencies = …)` Is a Dependency Contract

In a modular monolith, each application module should clearly know which modules and which of their APIs it is allowed to use. Without setting limits, code can gradually depend on more modules than necessary. A small change in one module can then easily ripple into other modules, while the dependency graph becomes increasingly difficult to control.

Spring Modulith provides the `allowedDependencies` attribute on the `@ApplicationModule` annotation to express a dependency allowlist. This declaration states explicitly which modules or Named Interfaces the current module is allowed to depend on directly. When running architecture verification with `ApplicationModules.verify()`, Spring Modulith checks actual dependencies against the allowed list.

`allowedDependencies` is a verifiable architectural contract. It does not create calls between two modules by itself, does not add beans or event listeners, and does not change how Java compiles imports. It defines the boundaries that code structure must follow.

## 1. Dependencies Are Detected from Code, Allowlists Are Declared at the Module

Suppose an application has the root package `com.acme.shop` and three modules:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── package-info.java
│   ├── OrderManagement.java
│   └── internal
│       └── OrderService.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       └── InventoryService.java
└── customer
    ├── api
    │   ├── package-info.java
    │   └── CustomerLookup.java
    └── internal
        └── CustomerRepository.java
```

Under default module detection, `order`, `inventory`, and `customer` are application modules. A dependency can be created when `order` references an API type of `inventory`, injects a bean provided by `inventory`, or registers a listener for an event published by `inventory`.

For example, the `order` module calls the `inventory` API:

```java
package com.acme.shop.inventory;

public interface InventoryManagement {

    boolean hasAvailableStock(Sku sku, int quantity);
}
```

```java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final InventoryManagement inventory;

    OrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }
}
```

From this reference, the architecture model records a dependency in the direction `order -> inventory`. Dependencies are inferred from the code and the module contracts that Spring Modulith recognizes. You do not need to add a dependency declaration line to create that relationship.

`allowedDependencies` places a limit on such relationships. For example, the `order` module is only allowed to depend on `inventory`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.order;
```

The annotation is placed in `package-info.java` of the module's root package. During verification, any direct dependency from `order` to another module that is not in the allowlist will be flagged as a violation.

## 2. `allowedDependencies` Is an Allowlist, Not a List of Automatically Added Modules

There are two things to distinguish:

- **Actual dependencies:** created by relationships between types, Spring components, event listeners, or contracts recognized by Spring Modulith in the code.
- **Allowed dependencies:** listed in `allowedDependencies` of the consuming module.

For example:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory", "customer" }
)
package com.acme.shop.order;
```

This declaration states that `order` is allowed to depend directly on `inventory` and `customer`. It does not cause `order` to automatically call those two modules. If the code does not use them, listing them remains just an allowed boundary, not a generated dependency.

Conversely, if `order` actually depends on `shipping` while the allowlist does not include `shipping`, architecture verification will report a violation. This is how the allowlist helps the team detect a new dependency appearing outside the agreed design.

When `allowedDependencies` is not declared, the module has no explicit allowlist restricting which modules it is allowed to use. Other Spring Modulith architectural rules, such as not accessing internal packages and not creating dependency cycles, can still be verified. When you want strict control over which modules may be used, declare an explicit list.

## 3. Allowing Dependencies on Specific Named Interfaces

Sometimes a module does not need the entire published API of another module. It only needs a small contract, such as an event or SPI. Spring Modulith lets you specify a Named Interface with the syntax:

```text
<module-name> :: <named-interface>
```

Suppose the `customer` module exposes the `api` package:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.customer.api;
```

This package contains the contract that other modules are allowed to use:

```java
package com.acme.shop.customer.api;

public interface CustomerLookup {

    CustomerSummary findById(CustomerId customerId);
}
```

The `order` module only needs to look up customer information via `CustomerLookup`. You can restrict the dependency to the `api` Named Interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "customer :: api"
)
package com.acme.shop.order;
```

This declaration makes it clear that `order` depends on the `customer :: api` contract. It does not grant access to `customer.internal` or other internal packages.

If a module needs both the root package and a Named Interface of the same or another module, you can list each allowed dependency according to actual needs:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory",
        "customer :: api"
    }
)
package com.acme.shop.order;
```

In this example, `inventory` is a dependency on the default API package of the `inventory` module; `customer :: api` is a dependency on the `api` Named Interface of the `customer` module.

## 4. Internal Packages Remain Internal

`allowedDependencies` is not a way to open every package of another module. A closed module by default exposes its API through its root package and declared Named Interfaces. Sub-packages that are not exposed remain internal implementation details.

For example, `order` may be allowed to depend on `inventory`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.order;
```

Code like the following still violates the boundary if `OrderService` imports an internal repository:

```java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.internal.StockRepository;
```

The module allowlist does not turn `inventory.internal` into a public API. If the `order` module needs an inventory business operation, expose an abstraction in the root package. If a separate contract in a sub-package is needed, consider a Named Interface with a clear purpose.

This point matters because Java may allow importing a `public` class from another package. Successful compilation does not prove that the import conforms to the architecture. Spring Modulith checks package boundaries at the architectural level to detect this kind of access.

## 5. Direct Dependencies vs. Transitive Dependencies

The allowlist describes the dependencies that the current module is allowed to have directly. Permission to use one module does not automatically propagate through other modules.

Suppose:

```text
order -> inventory -> catalog
```

If `order` is allowed to depend on `inventory`, that does not mean `order` is allowed to directly import `catalog`'s API. If `order` needs to use `catalog`, that direct dependency must be explicitly designed and allowed.

You should not rely on another module already using a dependency to treat that dependency as an indirect API of your module. Identify the module that owns the contract and declare a direct dependency on the corresponding module or Named Interface.

This rule ensures the dependency graph accurately reflects actual relationships. It also prevents a module from becoming dependent on implementation details or architectural choices of an intermediate module.

## 6. Combining Allowlists with Event Listener Dependencies

Dependencies are not only created by bean calls. A module can depend on a Named Interface solely to receive application events.

For example, `order` publishes events in the `order.events` package:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
```

The `shipping` module listens for the `OrderPlaced` event:

```java
package com.acme.shop.shipping;

import com.acme.shop.order.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingOrderEvents {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Prepare delivery according to the order ID.
    }
}
```

Allowlist declaration for `shipping`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: events"
)
package com.acme.shop.shipping;
```

The dependency is recorded in the direction `shipping -> order :: events`. The `shipping` module is allowed to use this event contract. The `order` module does not need to list `shipping` just because there is a listener consuming the event; the dependency relationship originates from the module consuming the contract.

If later `shipping` also starts injecting the `OrderManagement` bean from `order`'s root package, you need to review and add permission for the corresponding API package. Allowlisting the `events` Named Interface does not automatically allow all other APIs of `order`.

## 7. Verifying the Contract with `ApplicationModules.verify()`

Declaring an allowlist is only valuable when the team regularly runs architecture verification. `ApplicationModules.verify()` builds the module model and checks actual dependencies against the declared rules.

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesAllowedModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If `order` has a dependency on a module not included in `allowedDependencies`, the test will fail and report a violation. Verification also detects other architectural issues that `verify()` supports, such as cycles between modules or access to internal packages.

You should run this test in the test suite and CI. That way, a new import or new listener cannot accidentally expand the dependency graph without review.

Note that `verify()` is a static architecture check on the compiled code model. It does not block the Java compiler, is not a runtime security mechanism, and does not replace design reviews. If you do not run verification, the annotation remains in source code, but violations may go undetected in the build process.

## 8. How to Design a Maintainable Allowlist

When adding `allowedDependencies`, follow this sequence:

1. **Identify module responsibilities:** clearly state what business domain the current module owns.
2. **List actual dependencies:** find injected beans, imported types, and registered event listeners.
3. **Select required APIs:** prefer the root package if it is the primary API; choose a Named Interface if only a specialized contract is needed.
4. **Declare the minimal allowlist:** only list modules and Named Interfaces that the module actually needs.
5. **Run `ApplicationModules.verify()`:** resolve violations before merging changes.
6. **Include verification in CI:** ensure future changes continue to adhere to the contract.

When a new dependency makes the test fail, do not rush to add the module name to the allowlist just to make the test pass. First determine why the dependency appeared, whether the consuming module truly needs that contract, and whether the current API has the right scope. If the dependency is justified, updating the allowlist is an architectural decision that should be reflected in the code change.

## 9. Common Misconceptions

| Statement | Accurate Understanding |
| --- | --- |
| `allowedDependencies` creates a dependency between two modules. | Dependencies are detected from code and contracts; the annotation only specifies which dependencies are allowed. |
| Not declaring an allowlist means the module cannot depend on any module. | When omitted, there is no explicit allowlist; other architectural rules are still checked. |
| Allowing the `inventory` module means you can import all of its packages. | Internal packages remain protected; other modules may only use exposed APIs. |
| Allowing `customer :: api` also allows the entire `customer` module. | The declaration only grants permission to depend on the specified Named Interface. |
| Transitive dependencies are automatically inherited. | Each module must declare the direct dependencies it actually uses. |
| The annotation causes the Java compiler to reject invalid imports. | You must run `ApplicationModules.verify()` to enforce architectural boundaries. |
| Adding every module to the allowlist reduces errors. | An overly broad allowlist defeats the purpose of control and allows coupling to grow unnoticed. |

## 10. Takeaways

`@ApplicationModule(allowedDependencies = …)` is a contract describing which modules or Named Interfaces an application module is allowed to depend on directly. Spring Modulith detects dependencies from code structure, bean wiring, and event listeners; the allowlist is used to verify that those relationships stay within the agreed boundaries.

Use the module name when you need to depend on the default API package, use the `module :: interface` syntax when you only need a Named Interface, and keep internal packages outside the contract. Direct dependencies must be declared explicitly; permission to depend does not propagate automatically through intermediate modules. Finally, run `ApplicationModules.verify()` in CI so the architectural contract continues to be enforced as code evolves.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API — `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)

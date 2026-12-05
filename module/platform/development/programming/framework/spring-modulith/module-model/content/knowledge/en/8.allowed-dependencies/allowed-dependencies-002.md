# Dependencies on Modules by Identifier

In Spring Modulith, `@ApplicationModule(allowedDependencies = ...)` allows declaring the modules that an application module is allowed to depend on. Each value can be the identifier of the target module, usually derived from the module package name. For example, if the `order` module is allowed to use the API of the `inventory` module, declare `allowedDependencies = "inventory"` in `order`'s metadata.

Identifiers keep dependency rules concise and readable. They clearly express the target module in the architectural policy while allowing Spring Modulith to verify actual references between modules. Keep in mind that declaring an allowed dependency only creates a control rule; it does not add a dependency to source code, does not configure Gradle/Maven, and does not create business calls.

## 1. How Are Module Identifiers Determined?

Spring Modulith discovers application modules from the application base package. By default convention, each direct sub-package is a module. For example:

```text
com.acme.shop                         # application base package
├── ShopApplication.java
├── order                             # module identifier: order
├── inventory                         # module identifier: inventory
└── customer                          # module identifier: customer
```

With this structure:

| Module base package | Default identifier |
|---|---|
| `com.acme.shop.order` | `order` |
| `com.acme.shop.inventory` | `inventory` |
| `com.acme.shop.customer` | `customer` |

The identifier is the module name used in the architectural model and in `allowedDependencies` declarations. It differs from `displayName`, which is a human-friendly name for reports and readers. For example, the `inventory` module can set `displayName = "Inventory Management"`, while the identifier used in rules remains `inventory`.

You can declare module metadata in `package-info.java` at the module base package. For example:

```java
@org.springframework.modulith.ApplicationModule(
        displayName = "Inventory Management"
)
package com.acme.shop.inventory;
```

## 2. Declaring Allowed Module Dependencies

Suppose the `order` module needs to use stock-checking capabilities from the `inventory` module. Place the rule on the consuming module, namely the `order` module:

```java
@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management",
        allowedDependencies = "inventory"
)
package com.acme.shop.order;
```

`allowedDependencies = "inventory"` states that the `order` module is allowed to depend on the module with identifier `inventory`. The annotation is placed in `package-info.java` of `order`, so the rule describes the target modules that `order` can use.

If a module is allowed to depend on multiple modules, declare multiple identifiers in the `allowedDependencies` array:

```java
@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management",
        allowedDependencies = { "inventory", "customer" }
)
package com.acme.shop.order;
```

In this example, `order` is allowed to depend on both `inventory` and `customer`. A single-value syntax such as `allowedDependencies = "inventory"` is shorthand for a single-element annotation array.

## 3. Understanding the Direction of the Rule

`allowedDependencies` is declared on the module creating the dependency. Therefore, the annotation in `order` controls outgoing dependencies from `order` to the listed target modules.

```mermaid
flowchart LR
    Order["order<br/>allowedDependencies"] --> Inventory["inventory"]
    Order --> Customer["customer"]
    Inventory -. "Does not imply reverse direction" .-> Order
```

For example, `order` being allowed to depend on `inventory` does not mean `inventory` is automatically allowed to depend on `order`. If the `inventory` module needs to use `order`'s API, the `inventory` module itself must have the appropriate rule in its metadata.

This keeps dependency policies described per module and in the exact direction of the relationship. When reading `package-info.java`, check which package the annotation belongs to before interpreting the list of identifiers.

## 4. An Identifier Is Not a Compile Dependency

Declaring `allowedDependencies` does not create a type reference on its own. To have a compile dependency, the calling module's source code must still use a type or API from the target module.

For example, the `inventory` module exposes an API in its module base package:

```java
package com.acme.shop.inventory;

public interface StockAvailability {

    boolean isAvailable(String sku, int quantity);
}
```

The `order` module uses that API:

```java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final StockAvailability stockAvailability;

    public OrderPlacementService(StockAvailability stockAvailability) {
        this.stockAvailability = stockAvailability;
    }

    public void placeOrder(String sku, int quantity) {
        if (!stockAvailability.isAvailable(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock in inventory");
        }
        // Continue processing the order.
    }
}
```

Here, there is a compile dependency from `order` to the `StockAvailability` type belonging to the `inventory` module. The metadata `allowedDependencies = "inventory"` permits that module relationship under the architectural policy.

If you only declare `allowedDependencies = "inventory"` without any type in `order` referencing `inventory`, you have only established a permission. No actual dependency has arisen from the source code yet.

## 5. Identifier Differs from displayName and Full Package Name

When working with metadata, distinguish the following values:

| Value | Example | Purpose |
|---|---|---|
| Module identifier | `inventory` | Identifies the module in the model and dependency declarations |
| Module base package | `com.acme.shop.inventory` | Root package containing the module |
| Display name | `Inventory Management` | Display name for human readers |
| Named interface identifier | `spi` | Identifies an exposed API group within a module |

Do not use `displayName` in `allowedDependencies` when the rule expects a module identifier. For example, even if a module has `displayName = "Inventory Management"`, its identifier is still `inventory`.

If you want to restrict a dependency to a specific named interface, Spring Modulith supports the syntax `moduleIdentifier :: interfaceIdentifier`, such as `inventory :: spi`. This is how you reference a named API, distinct from a dependency on a module by plain identifier in this lesson.

## 6. Verifying allowedDependencies with ApplicationModules

Spring Modulith provides `ApplicationModules.verify()` to check the model and dependency rules. Create an architecture test:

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

If the `order` module has a reference to a type belonging to the `inventory` module and `inventory` is in `allowedDependencies`, the rule permits that dependency. If `order`'s code references another module not in the allowed list, `verify()` can report a violation.

Read the error message to identify the source module, target module, and the type causing the dependency. Then check whether:

1. Does the source module truly need to collaborate with the target module from a business perspective?
2. Does the identifier in `allowedDependencies` match the discovered module name?
3. Is the consuming module referencing an appropriate public API or named interface?
4. Is the dependency going in the wrong direction or creating a cycle between modules?

`verify()` checks architectural rules provided by the module model. It does not replace Spring tests to confirm beans are registered and injected successfully, nor does it decide by itself whether a dependency makes business sense.

## 7. Common Mistakes

**Using displayName instead of identifier.** If a module has `displayName = "Inventory Management"`, use `inventory` in `allowedDependencies`, as this is the module identifier.

**Declaring on the wrong module.** If `order` needs to depend on `inventory`, place the rule in `order`'s `package-info.java`. Putting `allowedDependencies = "order"` in `inventory` describes the reverse dependency direction.

**Assuming an allowlist creates a dependency.** The allowed list only specifies which target modules are permitted to be used. Source code still has to reference the API to form a compile dependency.

**Adding every module to the list.** An overly broad list diminishes the value of the architectural rule. Only list modules that the source module actually needs to use.

**Confusing identifier with named interface.** `inventory` references the module; `inventory :: spi` references the `spi` named interface exposed by that module.

## 8. Hands-On Exercise

With the `com.acme.shop` application having three modules `order`, `inventory`, and `customer`, perform the following:

1. Determine the module identifiers from the module base packages.
2. Put `@ApplicationModule(displayName = "Inventory Management")` in `inventory/package-info.java`.
3. Put `@ApplicationModule(displayName = "Order Management", allowedDependencies = "inventory")` in `order/package-info.java`.
4. Add the `StockAvailability` API to the `inventory` module base package.
5. Inject `StockAvailability` into `OrderPlacementService` in the `order` module.
6. Expand `allowedDependencies` so `order` is allowed to depend on both `inventory` and `customer`.
7. Try creating a reference from `order` to the `customer` module before the `customer` identifier is allowed; run `ApplicationModules.verify()` and observe the violation.
8. Fix the identifier list and re-run the test.
9. Explain why the declaration in `order` does not automatically allow `inventory` to depend in the reverse direction.

After the exercise, answer for yourself: where is the module identifier derived from, why is `displayName` not used as a dependency identifier, and how does `allowedDependencies` differ from a compile dependency?

## 9. Takeaways

- `allowedDependencies` declares the target modules that the current module is allowed to depend on.
- The default module identifier is usually derived from the module package name directly under the application base package.
- Place the rule in `package-info.java` of the source module—the module making the dependency.
- `allowedDependencies = "inventory"` allows the current module to depend on the module with identifier `inventory`.
- `allowedDependencies` is only an allow policy; it does not create a compile dependency or Gradle/Maven configuration.
- `displayName` is a display name, different from the identifier used in rules.
- Use `ApplicationModules.verify()` to check whether actual dependencies comply with the allowed list.

When using module identifiers properly, you can express dependency policies per module, keep relationships between application modules clear, and verify them automatically during development.

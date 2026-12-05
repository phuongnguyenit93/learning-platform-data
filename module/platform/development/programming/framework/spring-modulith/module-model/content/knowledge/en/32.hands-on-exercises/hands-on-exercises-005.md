# Declaring `allowedDependencies` Using Identifiers

In Spring Modulith, `allowedDependencies` describes which application modules a module is allowed to depend on. This list uses logical module identifiers, not class names or `displayName`. If only the default API of the target module is needed, declare the module's identifier. If a specific Named Interface is needed, combine the identifier with the interface name using the `::` separator.

This hands-on exercise builds three modules: `orders`, `inventory`, and `billing`. The `billing` module needs to use the read API of `orders` and the default API of `inventory`. You will assign a logical identifier to `orders`, declare the allowlist on `billing`, verify the identifier using the Java API, and run module verification to confirm valid dependencies.

## 1. Practice Objectives

After this exercise, you will be able to:

- Distinguish package name, logical module identifier, and display name.
- Declare a custom identifier using `@ApplicationModule(id = …)`.
- Declare `allowedDependencies` using module identifiers.
- Restrict a dependency to a Named Interface with the `moduleIdentifier::interfaceName` syntax.
- Use `ApplicationModuleIdentifier.of(…)` and `ApplicationModule.getIdentifier()` to inspect identifiers in code.
- Use `ApplicationModules.verify()` to detect dependencies outside the allowlist.
- Explain the meaning of the default identifier, fully-qualified module names, and `*`/`**` wildcards.

## 2. Context and Initial Structure

Build a sales application with the following structure:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── package-info.java
│   ├── OrderManagement.java
│   └── api
│       ├── package-info.java
│       └── OrderSummary.java
├── inventory
│   ├── InventoryManagement.java
│   └── Sku.java
└── billing
    ├── package-info.java
    └── BillingService.java
```

Module responsibilities:

| Module | Responsibility | Contract used by `billing` |
| --- | --- | --- |
| `order` | Manage orders | Named Interface `api` |
| `inventory` | Check inventory levels | Default API in root package |
| `billing` | Calculate charges and issue invoices | Consumer of the two modules above |

The goal is to allow `billing` to access only `order::api` and the root package of `inventory`. `billing` must not access other modules or internal packages of `order`.

## 3. Distinguishing the Three Types of Names

Before declaring the allowlist, understand these three concepts:

| Concept | Example | Purpose |
| --- | --- | --- |
| Package name | `com.acme.shop.order` | Package address in source code |
| Logical module identifier | `orders` | Module identifier in the module model and in `allowedDependencies` |
| Display name | `Order Management` | Human-friendly name used for display or documentation generation |

By default, the logical identifier is typically derived from the local module package name. For package `com.acme.shop.order`, the default identifier is `order`. You can set an explicit identifier via the `id` attribute of `@ApplicationModule`.

In this exercise, the `order` module will have the identifier `orders`, distinct from the package name `order` and the display name `Order Management`.

## 4. Setting a Logical Identifier for the Provider Module

Create `src/main/java/com/acme/shop/order/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "orders",
    displayName = "Order Management"
)
package com.acme.shop.order;
```

`id` sets the module's logical identifier to `orders`. `displayName` is for display only, not a value to put in `allowedDependencies`.

Module identifiers must not contain `::`, as Spring Modulith uses that sequence to separate the module identifier from the Named Interface. For example, `id = "orders::api"` is invalid. The Named Interface name must be declared separately in the next step.

If `id` is omitted, the module keeps its default identifier `order`. Consumers must then use `order` in their allowlist. Do not infer `orders` merely because the display name or business term is plural.

## 5. Exposing the Named Interface Needed by the Consumer

The `order` module has a default API in its root package. To also expose the `order.api` package, create `src/main/java/com/acme/shop/order/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.order.api;
```

Create the public DTO `OrderSummary`:

```java
package com.acme.shop.order.api;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderSummary(
        UUID orderId,
        BigDecimal total
) {
}
```

The `com.acme.shop.order.api` package is now exposed as a Named Interface named `api`. Other modules can depend on the `orders::api` contract without gaining access to `order.internal`.

For comparison, the default API of the `order` module remains in the root package `com.acme.shop.order`:

```java
package com.acme.shop.order;

import com.acme.shop.order.api.OrderSummary;

public interface OrderManagement {

    OrderSummary findSummary(java.util.UUID orderId);
}
```

In a complete example, if `OrderManagement` returns `OrderSummary` from a subpackage, expose the API according to your intended organization. This exercise focuses on the Named Interface `api`, so the consumer imports the DTO from that package.

## 6. Preparing the API of `inventory`

The `inventory` module provides its default API in the root package:

```java
package com.acme.shop.inventory;

public record Sku(String value) {
}
```

```java
package com.acme.shop.inventory;

public interface InventoryManagement {

    boolean isAvailable(Sku sku, int quantity);
}
```

You do not need to create a Named Interface for the root package. An application module's root package is already its default API.

## 7. Declaring `allowedDependencies` on the Consuming Module

Create `src/main/java/com/acme/shop/billing/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "orders::api",
        "inventory"
    }
)
package com.acme.shop.billing;
```

Breaking down each entry in the list:

- `orders` is the logical identifier of the `order` module, set in step 4.
- `api` is the Named Interface name exposed in step 5.
- `orders::api` permits dependencies only on the `api` Named Interface of the `orders` module.
- `inventory` permits dependencies on the default API in the root package of the `inventory` module.

`allowedDependencies` is a `String[]`. Java allows passing a single string directly when there is only one entry, or using an array when there are multiple dependencies. If `billing` only needs the inventory API, you could declare:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.billing;
```

The allowlist is declared on the consuming module. Placing `allowedDependencies` on `order` restricts what `order` may depend on; it does not grant `billing` permission to use `order`.

## 8. Using the Permitted APIs

Create a service in `billing` that references only the two declared contracts:

```java
package com.acme.shop.billing;

import com.acme.shop.inventory.InventoryManagement;
import com.acme.shop.inventory.Sku;
import com.acme.shop.order.api.OrderSummary;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
class BillingService {

    private final InventoryManagement inventory;

    BillingService(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    boolean canBill(Sku sku, int quantity) {
        return inventory.isAvailable(sku, quantity);
    }

    void createInvoice(OrderSummary order) {
        // Create invoice from order's read contract.
    }
}
```

`BillingService` references `InventoryManagement` in `inventory`'s default API and `OrderSummary` in `orders`'s `api` Named Interface. As long as the code uses only these two areas, the dependencies match the allowlist.

If `billing` imports `com.acme.shop.order.internal.OrderRepository`, module verification will still report an internal access error. Allowing `orders::api` does not open all subpackages of `order`.

## 9. Verifying Identifiers with `ApplicationModuleIdentifier`

In Java code, `ApplicationModuleIdentifier` is the value object representing an application module's logical identifier. You can construct the expected identifier with `ApplicationModuleIdentifier.of(…)` and compare it against the identifier in the module model.

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModuleIdentifier;
import org.springframework.modulith.core.ApplicationModules;

class ModuleIdentifierTests {

    @Test
    void exposesExpectedLogicalModuleIdentifier() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule orders = modules.getModuleByName("orders")
                .orElseThrow();

        ApplicationModuleIdentifier expected =
                ApplicationModuleIdentifier.of("orders");

        assertThat(orders.getIdentifier()).isEqualTo(expected);
    }
}
```

`ApplicationModuleIdentifier.of("orders")` takes a non-empty identifier that does not contain `::`. It does not accept `"orders::api"`, because `::api` is a Named Interface qualifier rather than part of the module's identifier.

Important distinction: the `@ApplicationModule(allowedDependencies = …)` annotation takes `String[]`, not `ApplicationModuleIdentifier[]` directly. The `ApplicationModuleIdentifier` value object is used when working with the module model in the Java API; strings in the annotation still follow the identifier syntax defined by Spring Modulith.

## 10. Inspecting How the Allowlist Resolves to Dependencies

You can read the allowed dependencies from the module model to inspect target modules and Named Interfaces:

```java
package com.acme.shop;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.NamedInterface;

class AllowedDependencyInspection {

    void inspect() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule billing = modules.getModuleByName("billing")
                .orElseThrow();

        billing.getAllowedDependencies(modules).stream().forEach(dependency -> {
            String moduleId = dependency.getTargetModule()
                    .getIdentifier().toString();

            NamedInterface namedInterface = dependency.getTargetNamedInterface();
            String interfaceName = namedInterface == null
                    ? "(base API)"
                    : namedInterface.getName();

            System.out.printf("%s -> %s%n", moduleId, interfaceName);
        });
    }
}
```

The expected output has two corresponding entries:

```text
orders -> api
inventory -> (base API)
```

`getAllowedDependencies(modules)` returns the explicitly declared dependencies along with any dependencies added via shared modules. This is the module's allowlist, not the list of actual dependencies currently used in code. To inspect actual relationships, check `getDirectDependencies(modules)` or the module arrangement output.

## 11. Running Module Verification

Create an architecture test:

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

When code in `billing` references only `orders::api` and `inventory`, verification must accept those dependencies. If code references a module outside the allowlist, the test reports an architectural violation.

`verify()` checks module rules, including dependency cycles, internal package accesses, and dependencies exceeding the allowlist when a module declares `allowedDependencies`. It does not merely check annotation syntax; it cross-checks actual code dependencies against the allowed list.

## 12. Negative Experiment: Creating an Out-of-Allowlist Dependency

To confirm the allowlist is actively enforced, create a `customer` module:

```java
package com.acme.shop.customer;

public interface CustomerManagement {

    String findEmail(java.util.UUID customerId);
}
```

Temporarily inject `CustomerManagement` into `BillingService`:

```java
private final CustomerManagement customers;

BillingService(
        InventoryManagement inventory,
        CustomerManagement customers) {
    this.inventory = inventory;
    this.customers = customers;
}
```

Keep the allowlist unchanged:

```java
@ApplicationModule(allowedDependencies = {
    "orders::api",
    "inventory"
})
package com.acme.shop.billing;
```

Re-run `ApplicationModules.verify()`. The expected result is that verification reports the dependency from `billing` to `customer` as disallowed, because `customer` is not in `billing`'s allowlist.

Then choose one of two options:

1. If `billing` genuinely needs to call the `customer` API, add `customer` to `allowedDependencies`.
2. If `billing` should not depend directly on `customer`, remove the reference and redesign the integration flow accordingly.

After experimenting, remove the experimental reference or update the allowlist according to your exercise's architectural decision.

## 13. Distinguishing Module Identifiers from Named Interface Identifiers

A dependency string can have one or two parts:

| Identifier expression | Meaning |
| --- | --- |
| `inventory` | Default API of the module with identifier `inventory` |
| `orders::api` | Named Interface `api` of the `orders` module |
| `orders::*` | All explicitly declared Named Interfaces of `orders`, excluding the root package API |
| `orders::**` | Both the root package API and all Named Interfaces of `orders` |

`orders::*` is useful when a consumer needs multiple Named Interfaces without needing the default API. `orders::**` permits the entire API exposed by the `orders` module. Use a specific identifier when only one contract is needed to keep the allowlist minimal and easy to review.

Do not use class names like `OrderManagement`, bean names, database table names, or `displayName` in `allowedDependencies`. The value before `::` must be a module identifier; the value after `::` must be an exposed Named Interface name.

## 14. When to Use Fully-Qualified Module Names

By default, a module identifier is usually the local name of the module package. If an application has multiple root packages or multiple modules sharing the same local name, you can configure `@Modulithic(useFullyQualifiedModuleNames = true)` on the application class:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(useFullyQualifiedModuleNames = true)
@SpringBootApplication
public class ShopApplication {
}
```

In this mode, a module's default identifier is based on its fully-qualified package name rather than its local module name. For example, a dependency on package `com.acme.shop.order` can be written as:

```java
@ApplicationModule(
    allowedDependencies = "com.acme.shop.order::api"
)
package com.acme.shop.billing;
```

Only enable this mode when you need to distinguish modules across multiple root packages or avoid name collisions. Once enabled, inspect actual identifiers via `ApplicationModule.getIdentifier()` and update all allowlists, shared module declarations, and related documentation consistently.

If you have set an explicit `id` for a module, verify the actual identifier in the module model rather than guessing from the package name. The identifier returned by the model is the value to use in the allowlist.

## 15. Edge Cases to Understand

### Omitting `allowedDependencies`

If a module does not declare an allowlist, Spring Modulith imposes no explicit dependency restriction on that module. The module must still obey other rules such as not accessing internal packages of closed modules and not creating dependency cycles.

### Declaring an Empty Array

```java
@ApplicationModule(allowedDependencies = {})
package com.acme.shop.billing;
```

An empty array means the module's explicit allowlist permits no dependencies on other modules. Shared modules declared at the application level are still counted by Spring Modulith as permitted dependencies. This differs from omitting the attribute and leaving the default, which imposes no explicit allowlist restriction.

### Shared Modules

Modules declared via `@Modulithic(sharedModules = …)` or `@Modulith(sharedModules = …)` are also counted as permitted dependencies. When inspecting `getAllowedDependencies(modules)`, you will see modules permitted through shared module declarations as well.

### Permitted Dependencies Do Not Make Internal Packages Public API

An allowlist selects which modules or Named Interfaces are permitted for use. It does not open internal packages. Even if `billing` is permitted to depend on `orders::api`, referencing `orders.internal.OrderRepository` remains invalid.

## 16. Self-Check Exercises

Make the following changes and note the expected result before running verification:

1. Change `id = "orders"` to `id = "order-management"`. Which strings must you update in `allowedDependencies` and the identifier test?
2. Change `allowedDependencies = { "orders::api", "inventory" }` to only `"orders::api"`. Which reference in `BillingService` becomes a disallowed dependency?
3. Replace `orders::api` with `orders::*`. Is `billing` allowed to access the root package API of `orders`?
4. Replace `orders::*` with `orders::**`. How does the permitted API scope change?
5. Remove the `allowedDependencies` attribute. Which architectural rules does verification still check?
6. Declare `allowedDependencies = {}`. Which dependencies of `billing` will be rejected?

Base your answers on the actual module identifiers and Named Interfaces in the module model, not on display names or guesses from package names.

## 17. Completion Criteria

You have completed this exercise when all conditions are met:

- [ ] The `order` module has logical identifier `orders`.
- [ ] Package `order.api` is exposed via a Named Interface named `api`.
- [ ] The `billing` module declares an allowlist containing `orders::api` and `inventory`.
- [ ] `ApplicationModuleIdentifier.of("orders")` equals the identifier obtained from `orders.getIdentifier()`.
- [ ] You can read target modules and Named Interfaces from `billing.getAllowedDependencies(modules)`.
- [ ] `ApplicationModules.verify()` passes with valid dependencies.
- [ ] Adding an unpermitted reference to `customer` causes verification to fail.
- [ ] After reverting the experiment, the module model once again complies with the chosen allowlist.

## 18. Key Takeaways

`allowedDependencies` is a `String[]` list declared on the consuming module. Each entry uses a logical module identifier; to restrict to a Named Interface, use the `moduleIdentifier::interfaceName` format. `@ApplicationModule(id = "…")` sets an explicit identifier, while `displayName` is purely for display. Identifiers must not contain `::` since it is the delimiter reserved for Named Interfaces.

In the Java API, `ApplicationModuleIdentifier.of("orders")` creates a value object to compare with `ApplicationModule.getIdentifier()`. This object does not replace strings in annotations. Verify identifiers from the module model, declare allowlists on the consumer side, ensure Named Interfaces are exposed, and run `ApplicationModules.verify()` to protect the dependency graph.

## References

- [Spring Modulith 2.2 — Fundamentals: Explicit Application Module Dependencies and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `ApplicationModule` annotation](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith API — `ApplicationModuleIdentifier`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleIdentifier.html)
- [Spring Modulith API — `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith 2.2 — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)

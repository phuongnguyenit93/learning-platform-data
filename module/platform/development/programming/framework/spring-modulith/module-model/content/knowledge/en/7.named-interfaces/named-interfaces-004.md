# Naming Named Interfaces by Capability

This lesson belongs to the **Named Interfaces** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith helps define business boundaries, public APIs, and dependencies between packages in a Spring Boot application. When an application module needs to expose part of its API located in a sub-package, a named interface lets you give that contract surface a clear name.

A named interface name should describe the **capability that the package provides to other modules**. This naming style helps consumers understand which capability they depend on, while helping the team restrict dependencies by business meaning rather than by internal technical structure.

## 1. Named interfaces name the exposed API surface

By default convention, an application module's root package is the module's default API. Sub-packages belong to the internal implementation unless intentionally exposed.

Spring Modulith supports the `@NamedInterface` annotation to expose a sub-package under a specific name. For example, the `inventory` module can expose stock availability checks in a package:

~~~text
com.acme.shop.inventory
├── InventoryApplicationService.java
├── availability
│   ├── package-info.java
│   └── StockAvailability.java
└── internal
    ├── persistence
    └── reservation
~~~

The `package-info.java` file of the `availability` package:

~~~java
@org.springframework.modulith.NamedInterface("availability")
package com.acme.shop.inventory.availability;
~~~

The exposed contract type:

~~~java
package com.acme.shop.inventory.availability;

public interface StockAvailability {

    boolean hasAvailableStock(String productCode, int quantity);
}
~~~

The named interface is named `availability`. Other modules can depend on the contract in this package by that name. Other internal packages of `inventory` remain hidden according to module conventions.

## 2. Why should the name reflect a capability?

A named interface name is part of the architectural language. When a module declares a dependency, that name appears in the configuration and tells readers which capability the module uses.

For example, the `inventory` module can provide several capabilities:

- `availability`: looking up stock availability.
- `reservation`: reserving a quantity of stock for an order.
- `replenishment`: providing information or contracts related to inventory replenishment.

These names speak to the business responsibilities that consumers need. Readers can understand the intent of the dependency without needing to know which controllers, services, or adapters the package contains.

By contrast, names like `service`, `repository`, `controller`, `impl`, or `internal-api` typically describe implementation mechanisms. They do not indicate what capability the consumer needs and can change when the team reorganizes technical layers.

A named interface should answer the question: **"Which capability of this module are other modules allowed to use?"**

## 3. Distinguishing module name, package name, and named interface name

These three concepts play different roles:

| Concept | Example | Meaning |
|---|---|---|
| Module name | `inventory` | Identifier of the application module discovered from the application's packages. |
| Package name | `com.acme.shop.inventory.availability` | Java location containing the types belonging to the `availability` contract. |
| Named interface name | `availability` | Purposeful API name exposed by the `inventory` module. |

In dependency declarations, Spring Modulith uses the `module::named-interface` format. For example, `inventory::availability` means the consuming module is allowed to depend on the `availability` named interface of the `inventory` module.

The named interface name declared in `@NamedInterface` must match the referenced name. The Java package name and the named interface name refer to the same area of code, but they are not interchangeable concepts.

## 4. Complete example: `order` depends only on the `availability` capability

Suppose the `order` module needs to know whether there is enough stock to accept an order. The `inventory` module exposes the `availability` capability.

On the `inventory` side, the package is marked:

~~~java
@org.springframework.modulith.NamedInterface("availability")
package com.acme.shop.inventory.availability;
~~~

Contract:

~~~java
package com.acme.shop.inventory.availability;

public interface StockAvailability {

    boolean hasAvailableStock(String productCode, int quantity);
}
~~~

The implementation can reside in an internal package of `inventory`:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.availability.StockAvailability;
import org.springframework.stereotype.Component;

@Component
class DefaultStockAvailability implements StockAvailability {

    @Override
    public boolean hasAvailableStock(String productCode, int quantity) {
        // Look up stock and apply inventory's reservation rules.
        return true;
    }
}
~~~

The `order` module uses the public contract:

~~~java
package com.acme.shop.order.internal.application;

import com.acme.shop.inventory.availability.StockAvailability;

class PlaceOrderHandler {

    private final StockAvailability stockAvailability;

    PlaceOrderHandler(StockAvailability stockAvailability) {
        this.stockAvailability = stockAvailability;
    }

    boolean canPlace(String productCode, int quantity) {
        return stockAvailability.hasAvailableStock(productCode, quantity);
    }
}
~~~

The `order` module declares allowed dependencies in the `package-info.java` of its root package:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"inventory::availability"}
)
package com.acme.shop.order;
~~~

This configuration expresses the intent that `order` is allowed to use the `availability` named interface of `inventory`. `order` does not need to depend on repositories, entities, or internal algorithms for checking stock.

This example illustrates contracts and architectural boundaries. Bean registration, component scanning configuration, and transaction handling should match your actual application structure.

## 5. Choose names by capability, not by implementation class

A capability can be implemented across multiple classes or multiple technical layers. A named interface name should remain stable across those implementation changes.

| Names to consider | Names to avoid | Reason |
|---|---|---|
| `availability` | `stock-service` | A capability name describes what the consumer needs; a service name describes a class kind. |
| `reservation` | `reservation-impl` | A stock reservation contract can have multiple implementations. |
| `pricing` | `pricing-repository` | A pricing capability is not synonymous with data access. |
| `customer-profile` | `customer-dto` | A capability carries more business meaning than a data transfer format. |
| `fulfillment` | `fulfillment-controller` | A business contract should not depend on HTTP transport. |

Specific names should reflect the language the team uses to describe the domain. The table above is only an example; a capability may need a different name if the application's domain terminology differs.

Avoid overly generic names like `api`, `common`, or `shared` when the module is actually exposing a concrete capability. Generic names blur the meaning of dependencies and make it harder for reviewers to assess which part a module is using.

## 6. A module can expose multiple named interfaces

An application module can provide multiple independent capabilities to different consuming modules. In that case, you can assign separate packages and names:

~~~text
com.acme.shop.inventory
├── availability
│   ├── package-info.java
│   └── StockAvailability.java
├── reservation
│   ├── package-info.java
│   └── StockReservation.java
└── internal
    ├── persistence
    └── policy
~~~

Declaring the `availability` package:

~~~java
@org.springframework.modulith.NamedInterface("availability")
package com.acme.shop.inventory.availability;
~~~

Declaring the `reservation` package:

~~~java
@org.springframework.modulith.NamedInterface("reservation")
package com.acme.shop.inventory.reservation;
~~~

A module that only needs to check stock availability can be permitted to depend on `inventory::availability`. An order-processing module might need both capabilities if the business flow requires them:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory::availability",
        "inventory::reservation"
    }
)
package com.acme.shop.order;
~~~

Splitting named interfaces should be based on contracts with distinct usage purposes. There is no need to create a named interface for every single class or small sub-package if they belong to the same capability and do not need separate dependency restrictions.

## 7. Keep names stable enough to support change

Named interface names are referenced in dependency configurations, so renaming one can affect consuming modules. Before choosing a name, consider:

- **Is the semantics stable?** The name should remain accurate when the module changes frameworks, adapters, or storage mechanisms.
- **Is the scope clear enough?** A name like `availability` should clarify which kind of availability is meant if the domain has several closely related concepts.
- **Can consumers understand it?** The name should feel familiar in the domain language and be easy to explain during reviews.
- **Is it exposing too broadly?** A single named interface should not lump unrelated capabilities together just because they happen to live in the same package.
- **Does it collide with another meaning?** If the same term is understood differently in different places, clarify the context or pick a more specific name.

If a rename is necessary, update the annotation and the related dependency declarations in the same controlled change. For incompatible API changes, consider a migration path so consuming modules do not break.

## 8. Verifying names and dependencies with Spring Modulith

After marking named interfaces and declaring `allowedDependencies`, you can verify the application model:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Architecture tests help detect dependencies that violate modeled boundaries, such as the `order` module accessing an internal package of `inventory` or using an unpermitted named interface.

When the check fails, inspect both sides:

1. Is the providing package properly marked with `@NamedInterface`?
2. Does the name in the annotation match the name referenced in `allowedDependencies`?
3. Does the module name in the declaration match the discovered module?
4. Does the consuming module genuinely need that capability?
5. Is the imported type in an exposed package or in an internal package?

`verify()` checks the architectural rules expressed by the model. It does not judge on its own whether a name fits the domain language or whether a capability is partitioned sensibly. That part must be evaluated by the team during design and code review.

## 9. Naming workflow during design

You can follow this sequence:

1. **Identify the provider.** Find the application module that owns the business behavior or data.
2. **Identify consumer needs.** Describe the action or information that another module genuinely needs.
3. **Group contracts by capability.** Place types serving the same purpose into an appropriate sub-package.
4. **Pick a short, domain-meaningful name.** Prefer names like `availability`, `reservation`, or `pricing` over `service`, `repository`, or `impl`.
5. **Mark the package.** Declare `@NamedInterface("capability-name")` in `package-info.java`.
6. **Restrict dependencies.** Use `allowedDependencies` with the `module::named-interface` format when you want to declare the exact permitted capability.
7. **Verify and review.** Run `ApplicationModules.verify()` and review the name from both the provider's and consumer's perspectives.

If a named interface contains too many unrelated types, split it according to true capabilities. If several named interfaces are almost always used together and do not need separate access control, revisit whether they belong in the same contract.

## Key takeaways

A named interface name should express the **business capability that the module exposes**. Names like `availability`, `reservation`, or `pricing` help readers understand the meaning of a dependency; names like `service`, `repository`, or `impl` only describe technical details and easily go stale when implementations change.

Combining `@NamedInterface` with `allowedDependencies` helps the providing module expose the right contract slice and lets the consuming module explicitly state the capability it requires. Choose names from the domain language, keep scopes small and stable, and verify dependencies with `ApplicationModules.verify()`.

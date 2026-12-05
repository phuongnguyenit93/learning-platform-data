# Dependencies on a Named Interface Using module :: interface

This lesson belongs to the **Allowed dependencies** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith helps model business boundaries, public APIs, and dependencies between packages in a Spring Boot application. When a module only needs to use part of the public API exposed by another module, the `module::interface` syntax lets you declare a dependency on that exact named interface.

This syntax clarifies two things: which module provides the contract and which part of the API the consuming module is allowed to depend on. As a result, teams can keep internal packages closed and limit the dependency surface by capability.

## 1. Meaning of the module :: interface Syntax

A declaration like:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::availability"
)
package com.acme.shop.order;
~~~

can be read as: the **order** module is allowed to depend on the **availability** named interface exposed by the **inventory** module.

The two parts of the string have distinct meanings:

- **module** is the name of the application module providing the API, usually derived from the module package.
- **interface** is the name of the named interface declared with `@NamedInterface` in the providing package.

The `::` separator joins the module name with the named interface name. In configuration code, write it without spaces: `inventory::availability`.

This is an architectural-model reference name, not a Java class name and not a fully qualified package name. For example, `inventory::availability` is not `com.acme.shop.inventory.availability`; it is the module identifier plus the named interface identifier.

## 2. The Providing Module Must Expose the Named Interface

Suppose the application has root package `com.acme.shop` and an `inventory` module:

~~~text
com.acme.shop
├── ShopApplication.java
├── inventory
│   ├── availability
│   │   ├── package-info.java
│   │   └── StockAvailability.java
│   └── internal
│       └── persistence
└── order
    └── internal
        └── application
~~~

In the `com.acme.shop.inventory.availability` package, declare the named interface using `package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("availability")
package com.acme.shop.inventory.availability;
~~~

Then place the types belonging to the availability contract in that package:

~~~java
package com.acme.shop.inventory.availability;

public interface StockAvailability {

    boolean hasAvailableStock(String productCode, int quantity);
}
~~~

The `@NamedInterface("availability")` annotation names the exposed package. The value `availability` is the part after `::` in the dependency declaration.

Internal implementation types can live in another package, such as `com.acme.shop.inventory.internal`. The `order` module only needs to use the `StockAvailability` contract; it does not need to import inventory's internal repositories, entities, or adapters.

If the package has not been marked with a named interface, do not assume that simply writing the string `inventory::availability` in configuration automatically turns that package into an API. The provider side must declare the name and the consumer side must reference the exact exposed name.

## 3. The Consuming Module Declares Allowed Dependencies

On the consuming module side, place `@ApplicationModule` in `package-info.java` of that module's root package.

For example, the `order` module is allowed to use `inventory`'s availability:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::availability"
)
package com.acme.shop.order;
~~~

In its use-case implementation, `order` imports the public contract:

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

Pay attention to the placement of the two declarations:

- `@NamedInterface("availability")` is located in the providing module's package: `com.acme.shop.inventory.availability`.
- `@ApplicationModule(allowedDependencies = ...)` is located in the consuming module's root package: `com.acme.shop.order`.

Placing annotations in the right locations gives the model enough information to determine exposed APIs and allowed dependencies. The string `inventory::availability` must match the actual module name and named interface name.

## 4. Distinguishing Module Dependencies from Named Interface Dependencies

A module can provide a default API in its root package and one or more named interfaces in sub-packages. The declaration should reflect the exact API scope that the consuming module needs.

| Declaration | Meaning |
|---|---|
| `inventory` | Declares a dependency on the `inventory` module by module name. |
| `inventory::availability` | Declares a dependency on the `availability` named interface of `inventory`. |
| `inventory::reservation` | Declares a dependency on the `reservation` named interface of `inventory`. |

By using the `module::interface` syntax, teams can specify the exact capability being used. For example, if `order` needs to check stock, it depends on `inventory::availability`; if a use case needs to hold stock, it may also need `inventory::reservation`.

Do not confuse the named interface name with a class name. If the `availability` package contains multiple contracts such as `StockAvailability` and `AvailableQuantity`, they still belong to the `availability` named interface. The interface name identifies an exposed API group, not individual types.

## 5. Declaring Multiple Allowed Named Interfaces

A module may need multiple capabilities from the same providing module or from different modules. In that case, use an array in the `allowedDependencies` attribute.

For example, `order` needs to check and reserve stock from `inventory`, while also needing customer information:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory::availability",
        "inventory::reservation",
        "customer"
    }
)
package com.acme.shop.order;
~~~

In this example:

- `inventory::availability` allows `order` to depend on the `availability` named interface.
- `inventory::reservation` allows `order` to depend on the `reservation` named interface.
- `customer` declares a dependency on the `customer` module by module name.

Only list the dependencies that the module actually needs. A short and intentional list helps reviewers understand how capabilities collaborate while preventing the module from pulling in unrelated APIs.

When only one dependency is needed, Java allows writing a single string directly, such as `allowedDependencies = "inventory::availability"`. When multiple dependencies are needed, use the array syntax shown above.

## 6. Example of Two Named Interfaces in the Same Module

The `inventory` module can expose two different capabilities:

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

The `availability` package:

~~~java
@org.springframework.modulith.NamedInterface("availability")
package com.acme.shop.inventory.availability;
~~~

The `reservation` package:

~~~java
@org.springframework.modulith.NamedInterface("reservation")
package com.acme.shop.inventory.reservation;
~~~

The `reservation` contract:

~~~java
package com.acme.shop.inventory.reservation;

import java.util.UUID;

public interface StockReservation {

    UUID reserve(String productCode, int quantity);
}
~~~

The `order` module can declare a dependency only on `availability` if it only needs to check supply availability:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::availability"
)
package com.acme.shop.order;
~~~

If later the order-placement use case needs to reserve stock, the team must evaluate the business requirement and update the dependency list:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory::availability",
        "inventory::reservation"
    }
)
package com.acme.shop.order;
~~~

Adding a dependency is an intentional architectural change. Examine what behavior the `order` module truly needs and whether `reservation` is the appropriate capability to expose.

## 7. What Happens When Declared Incorrectly?

Some common errors:

| Error | Possible Cause | How to Check |
|---|---|---|
| Module not found in dependency | The module name does not match a discovered module. | Compare the module name against actual module packages. |
| Named interface not found | The value in the string does not match the name in `@NamedInterface`. | Check the annotation in `package-info.java`. |
| Dependency still reported as a violation | The module is importing an internal package or another API outside the declared scope. | Check the package of the imported type and the `allowedDependencies` list. |
| Package name used instead of interface name | Confusing the Java package identifier with the named interface identifier. | Use `module::interface` form, where `interface` is the annotation value. |
| Declared in the wrong package | The `@ApplicationModule` annotation is not in the consuming module's root package. | Place `package-info.java` at the root package of the consumer module. |

For example, if `inventory` marks `availability` while `order` declares `inventory::stock`, the two names do not match. Fix one side so they agree on the chosen capability name.

If `order` declares `inventory::availability` but imports `com.acme.shop.inventory.internal.persistence.StockRepository`, the actual dependency goes beyond the exposed API. Move the requirement to the `availability` contract or another suitable capability.

## 8. Verifying with ApplicationModules.verify()

After declaring named interfaces and allowed dependencies, you can verify the application model in a test:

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

Include this check in the regular test suite and CI. When a new import causes the `order` module to depend on an internal package of `inventory` or on an unpermitted named interface, architecture verification can catch the deviation.

When `verify()` fails, read the message to identify the consumer module, provider module, and the offending type/package. Then check:

1. Has the provider module declared the named interface properly?
2. Does the interface name in the annotation match the part after `::`?
3. Is the module name in the dependency accurate?
4. Has the consumer module declared the dependency in its root package?
5. Is the type being used located in an exposed package?

`verify()` checks the architectural rules represented by the model. It does not decide by itself which capability should be exposed or whether a dependency makes business sense. Teams still need to review the meaning and scope of each contract.

## 9. Workflow for Declaring a Dependency on a Named Interface

You can follow this sequence when a module needs to use a capability from another module:

1. **Identify the providing module.** Find the module that owns the needed behavior or business data.
2. **Choose the capability to expose.** Identify a group of contracts with stable meaning that fits the consumer's exact need.
3. **Create a package for the contract.** Group related types into a sub-package of the providing module.
4. **Name the named interface.** Choose a capability-based name, such as `availability` or `reservation`.
5. **Declare `@NamedInterface`.** Place the annotation in `package-info.java` of the providing package.
6. **Declare `allowedDependencies`.** In the consuming module's root package, reference it in the form `module::interface`.
7. **Use the right API.** Import types from the exposed package and avoid referencing internal packages.
8. **Run architecture verification.** Use `ApplicationModules.verify()` to detect rule-violating dependencies.

When a capability changes its name or package, update the annotation and related dependencies as a controlled change. The named interface name is part of the architectural contract, so agree on it before multiple modules depend on it.

## Takeaways

The `module::interface` syntax specifies a dependency from a consuming module to a named interface of a providing module. The part before `::` is the application module name; the part after is the name value in `@NamedInterface`. The provider exposes the package with the annotation, while the consumer declares the dependency in `@ApplicationModule(allowedDependencies = ...)` in its own root package.

Choose interface names based on business capabilities, reference the exact name, and only allow the dependencies that are truly needed. Combining this declaration with `ApplicationModules.verify()` keeps API boundaries clear and dependencies under control across modules in a Spring Boot application.

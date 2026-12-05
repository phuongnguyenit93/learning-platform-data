# API Package and How Other Modules Are Allowed Access

In Spring Modulith, each Application Module has a public interface (API) for other modules to use and an internal implementation to keep business details encapsulated. The default rule is package-based: **the module's root package is the API package; subpackages are internal**. When you need to expose an additional group of types in a subpackage, you declare a Named Interface using **@NamedInterface**.

This lesson explains how to identify the API package, how a module consumes another module's API, how to restrict dependencies with **allowedDependencies**, and how to verify those boundaries.

## 1. Default API package of a module

Under the default structure, Spring Modulith treats the package containing the Spring Boot application class as the root package. Each direct subpackage of the root package is treated as an Application Module.

For example, the application has the root package **com.acme.shop** and two modules **orders** and **inventory**:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   ├── CreateOrder.java
│   ├── OrderId.java
│   └── internal
│       └── JpaOrderRepository.java
└── inventory
    └── InventoryReservationService.java
~~~

In this structure:

- **com.acme.shop.orders** is the root package (base package) of the **orders** module. Public types placed directly in this package form the module's default API.
- **com.acme.shop.orders.internal** is a subpackage. Spring Modulith treats this as the internal implementation of **orders**.
- **com.acme.shop.inventory** is the root package of the **inventory** module.

If a module has subpackages, only the root package is open to other modules by default. Placing a class in a subpackage does not make that class part of the API, even when the class is declared **public**.

| Location | Default role | Can other modules reference it? |
|---|---|---|
| **orders** | API package | Yes, for Java-accessible types |
| **orders.internal** | Internal implementation | No |
| **orders.persistence** | Internal implementation | No |
| **orders.spi** | Internal until declared as a Named Interface | No |

### Why isn't the public keyword enough?

Java controls access at the language level. A **public** class in **orders.internal** can be imported by **inventory**'s source code and compile successfully. However, that does not mean the class belongs to the **orders** module's API.

Spring Modulith enforces an additional architectural rule: other modules may only reference exposed API packages. Therefore, a reference to **orders.internal.JpaOrderRepository** may pass Java compilation but will be detected when running module structure verification.

This allows a module to keep classes public for use by other packages within the same module, while still protecting them from dependencies by other modules.

## 2. How do other modules use the API?

A module consumes an API by referencing types exposed in the providing module's root package. For Spring beans, the typical usage is constructor injection.

For example, the **orders** module exposes a business contract:

~~~java
package com.acme.shop.orders;

public interface OrderManagement {

    OrderId placeOrder(CreateOrder command);
}
~~~

The types **OrderId** and **CreateOrder** also reside in the **com.acme.shop.orders** package and are exposed as part of the contract. Each public type is placed in its own Java file:

~~~java
package com.acme.shop.orders;

public record OrderId(String value) {}
~~~

~~~java
package com.acme.shop.orders;

public record CreateOrder(String customerId) {}
~~~

The **orders** module can place the implementation class in an internal subpackage:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderManagement;
import com.acme.shop.orders.OrderId;
import com.acme.shop.orders.CreateOrder;
import org.springframework.stereotype.Service;

@Service
public class DefaultOrderManagement implements OrderManagement {

    @Override
    public OrderId placeOrder(CreateOrder command) {
        // Abbreviated example: a real application executes business logic and persists the order.
        return new OrderId("demo");
    }
}
~~~

The **inventory** module only needs to know the **OrderManagement** contract:

~~~java
package com.acme.shop.inventory;

import com.acme.shop.orders.OrderManagement;
import org.springframework.stereotype.Service;

@Service
public class InventoryReservationService {

    private final OrderManagement orderManagement;

    public InventoryReservationService(OrderManagement orderManagement) {
        this.orderManagement = orderManagement;
    }
}
~~~

Spring Dependency Injection locates the bean implementing **OrderManagement** when instantiating **InventoryReservationService**. The **inventory** module does not need to know where **DefaultOrderManagement** is located, which repository it uses, or how it persists data. Those details are owned by **orders**.

An Application Module can also publish application events as part of its provided interface. When another module only needs to react to a business event, the publishing module can expose the event type in its API package; the receiving module registers a listener for that event type. This approach helps reduce direct dependencies on the publishing module's services. Cross-module event types must still reside in an exposed package.

## 3. Exposing additional packages with a Named Interface

Sometimes the root package is not sufficient for organizing public contracts. For example, the **orders** module may want to provide a group of types for integration without putting them into the root package. You can mark that subpackage with **@NamedInterface**.

Create **package-info.java** in **com.acme.shop.orders.spi**:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.orders.spi;
~~~

After this declaration, **com.acme.shop.orders.spi** becomes a Named Interface named **spi**. Types in that package can be referenced by other modules as an exposed contract.

For example, the **orders** module places an order status view type in this package:

~~~java
package com.acme.shop.orders.spi;

import java.util.UUID;

public record OrderStatusView(UUID orderId, String status) {}
~~~

The **inventory** module can import **OrderStatusView** if its dependencies allow the **spi** Named Interface:

~~~java
import com.acme.shop.orders.spi.OrderStatusView;
~~~

A Named Interface still belongs to the **orders** module; it does not create a new Application Module. It simply exposes an additional named API region, helping distinguish the contracts the module provides. Names such as **spi**, **integration**, or **events** can be used depending on the meaning of the contract.

In Java, the declaration is typically placed in **package-info.java** of the package to be exposed. Kotlin does not have **package-info.java**; Spring Modulith supports an equivalent declaration using **@PackageInfo** and a metadata class in the package.

## 4. Restricting allowed module dependencies with allowedDependencies

By default, a module can reference the exposed APIs of other modules. If you want to explicitly declare which modules are allowed as dependencies, place **@ApplicationModule(allowedDependencies = ...)** on the root package of the **consuming module**.

For example, **inventory** is only allowed to use the default API of **orders**. Create or update **package-info.java** in **com.acme.shop.inventory**:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.acme.shop.inventory;
~~~

The name **orders** is the default logical name of the module with base package **com.acme.shop.orders**. With this configuration, **inventory** is allowed to reference the root API package of **orders**; it cannot arbitrarily access internal packages or unpermitted Named Interfaces.

When you want to allow only a Named Interface, use the **module :: interface** syntax:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: spi"
)
package com.acme.shop.inventory;
~~~

Common declaration forms:

| Value | Allowed scope |
|---|---|
| **"orders"** | Root API package of **orders** |
| **"orders :: spi"** | The Named Interface named **spi** of **orders** |
| **"orders :: &#42;"** | All declared Named Interfaces of **orders**, excluding the root API package |
| **"orders :: &#42;&#42;"** | Root API package and all declared Named Interfaces of **orders** |
| **{ "orders", "orders :: spi" }** | Root API package and specifically the **spi** Named Interface |

If a module needs both the default API and the **spi** Named Interface, you can declare:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "orders", "orders :: spi" }
)
package com.acme.shop.inventory;
~~~

The key point is that **allowedDependencies** describes the dependency permissions of the consuming module. This declaration does not turn an internal package of the providing module into an API. It only selects which modules and public interfaces the consuming module is allowed to use.

## 5. Verifying boundaries with ApplicationModules.verify()

Package conventions help describe intent, while architectural verification detects when source code drifts away from that intent. Spring Modulith provides **ApplicationModules** to analyze the application structure and **verify()** to check constraints.

You can create an architecture test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

When the test runs, Spring Modulith checks key issues:

1. There are no dependency cycles between Application Modules.
2. Modules do not reference types belonging to internal packages of other modules.
3. If a module declares **allowedDependencies**, its actual dependencies must be within the allowed list.

If a violation is detected, **verify()** throws an exception so the test fails. As a result, architectural rules become part of the test lifecycle and can be run automatically in CI.

## 6. Common design mistakes

**Placing an API in a subpackage but forgetting to declare a Named Interface.** A type such as **orders.api.OrderManagement** still belongs to an internal package by default. Add **@NamedInterface** to that package or move the contract to the root package if it is the module's primary API.

**Letting other modules call repositories or implementation classes directly.** Importing a public class from **orders.internal** creates a dependency on implementation details. Expose a business contract in the API package and let the owning module fulfill that contract itself.

**Declaring allowedDependencies only on the providing module.** This list needs to be placed on the consuming module because it describes what that module is allowed to depend on.

**Using a Named Interface for every package.** Every Named Interface increases the API surface that the module must maintain. Only expose contracts that genuinely need to be used externally; the remaining packages should stay internal.

**Opening the entire module to bypass violations.** Spring Modulith supports Open Application Modules, which is often useful when migrating a legacy system. However, this approach allows broad access to internal types and weakens module boundaries. For new or cleanly partitioned modules, prefer explicit API packages and Named Interfaces.

## 7. Adoption workflow

When a module needs to use functionality from another module, follow these steps:

1. Identify the module that owns the business capability and its root package.
2. Check whether the required contract is already in the API package.
3. If the contract resides in a subpackage, decide whether to expose it with **@NamedInterface** or move the contract to the API package.
4. Declare **allowedDependencies** in the root package of the consuming module if the project explicitly manages dependencies.
5. Run **ApplicationModules.of(ShopApplication.class).verify()** to confirm there are no internal references, unlisted dependencies, or module cycles.

Good boundaries allow the providing module to change its implementation without forcing consuming modules to change as well. The API package and Named Interfaces are the contract that the module commits to maintaining; the remaining packages are space for the module to organize its source code freely.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): Application Modules, API package, Named Interfaces, and **allowedDependencies**.
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): rules and how to run verification with **ApplicationModules.verify()**.

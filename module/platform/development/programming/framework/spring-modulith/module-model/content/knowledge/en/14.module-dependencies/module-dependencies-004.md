# Dependencies from Spring Bean Injection

In a Spring Boot application, modules often collaborate with each other through Spring beans. A bean in the `orders` module may need to call a service in the `inventory` module to check product quantities before creating an order. The dependency injection point expresses that relationship right in the source code: the `orders` module needs a type provided by `inventory`.

Spring Modulith analyzes dependencies between classes to build the module model. Therefore, types referenced in constructors, fields, setters, or `@Bean` method parameters can give rise to dependency relationships between two modules. Dependency injection is a common way to express this relationship in a Spring application; it does not by itself turn an internal package into a public API.

## 1. Example of two modules collaborating via a Spring bean

Suppose the application has the following package structure:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── package-info.java
│   └── OrderService.java
└── inventory
    ├── Inventory.java
    └── internal
        └── InventoryService.java
```

The `inventory` module exposes a contract in its root package:

```java
package com.acme.shop.inventory;

public interface Inventory {

    boolean isAvailable(String productId, int quantity);
}
```

The implementation is placed in an internal package:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.Inventory;
import org.springframework.stereotype.Service;

@Service
public class InventoryService implements Inventory {

    @Override
    public boolean isAvailable(String productId, int quantity) {
        // Read stock quantity from the storage system.
        return true;
    }
}
```

The `orders` module injects the `Inventory` interface via its constructor:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.Inventory;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final Inventory inventory;

    public OrderService(Inventory inventory) {
        this.inventory = inventory;
    }

    public boolean canPlaceOrder(String productId, int quantity) {
        return inventory.isAvailable(productId, quantity);
    }
}
```

The dependency relationship goes from the module using the service to the module providing the contract:

```mermaid
flowchart LR
    orders[orders] -->|injects Inventory| inventory[inventory]
```

At runtime, Spring looks up a bean implementing `Inventory` to pass into `OrderService`'s constructor. In the architectural model, `orders` depends on the type `com.acme.shop.inventory.Inventory`. Because this type belongs to `inventory`'s public root package, the consuming module only needs to know the contract without referencing the internal `InventoryService`.

This example assumes the application performs component scanning from the root package `com.acme.shop`, so Spring discovers `InventoryService`. If component scan configuration does not cover the package containing the implementation, Spring may fail to find the bean at startup; that is a runtime DI configuration issue, distinct from determining dependencies in the module model.

## 2. Declaring allowed dependencies

If you want to restrict which modules `orders` is allowed to depend on, declare the rule in the module's `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.orders;
```

`allowedDependencies = "inventory"` permits the `orders` module to depend on the `inventory` module. When `OrderService` references the `Inventory` interface, that relationship is in the allow-list. Once `orders` declares `allowedDependencies`, a dependency on another module not in the list is treated as a violation during architectural verification.

This declaration only governs which target modules are allowed as dependencies. It does not open all internal packages of `inventory` to other modules. Public API rules and allowed dependency rules are still checked separately.

## 3. Why you should inject public interfaces

Look at the following way of writing it:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.internal.InventoryService;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final InventoryService inventory;

    public OrderService(InventoryService inventory) {
        this.inventory = inventory;
    }
}
```

`InventoryService` may be declared `public` according to Java access rules, yet it still resides in the `inventory.internal` package. Injecting this type directly makes `orders` depend on an implementation detail of `inventory` and crosses the module boundary. `ApplicationModules.verify()` can report an internal package access violation.

The fix is to inject `Inventory`, the interface exposed in the root package. This allows `inventory` to change its implementation class, database access approach, or caching mechanism without forcing `orders` to know those details.

If the contract is exposed through a Named Interface located in a subpackage, the consuming module must depend on that exact named interface. For example, the allow-list can use `inventory::spi` when the `inventory.spi` package has been exposed under the name `spi`.

## 4. Forms of Spring bean injection and dependencies

Spring supports multiple ways of injecting dependencies. From a modular design perspective, what matters is which module's type is being referenced at the integration point.

| Form | Example | Meaning for dependencies |
|---|---|---|
| Constructor injection | `OrderService(Inventory inventory)` | Explicitly expresses the required dependency in the constructor |
| Setter injection | `setInventory(Inventory inventory)` | Expresses the dependency via a setter parameter |
| Field injection | `@Autowired Inventory inventory` | Field references a type belonging to another module |
| `@Bean` method parameter | `orderFacade(Inventory inventory)` | Configuration bean requires a bean of type `Inventory` |

Example of declaring a bean via a `@Bean` method:

This is an alternative registration approach to `@Service` on `OrderService` in the earlier example. If using this configuration, remove `@Service` from the `OrderService` class to avoid registering two beans of the same type.

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.Inventory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderConfiguration {

    @Bean
    OrderService orderService(Inventory inventory) {
        return new OrderService(inventory);
    }
}
```

The configuration method requires a bean of type `Inventory`, so the dependency relationship between `orders` and `inventory` still exists. Switching from constructor injection to a `@Bean` declaration does not remove the dependency between the two modules.

Constructor injection is usually easier to read and test because required dependencies are expressed directly on the constructor, and fields can be kept `final`. Whichever form you use, prefer referencing the providing module's public API.

## 5. Verifying dependencies with ApplicationModules

Create an architecture test to verify module relationships:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks the module model detected by Spring Modulith, including inter-module dependencies, API access permissions, and dependency cycles. When a violation occurs, the test fails and provides information to identify the type or package causing the invalid relationship.

Keep this test in CI so that changes to constructors, fields, or `@Bean` configurations do not silently introduce unintended dependencies. An architecture test also helps catch cases where one module begins referencing another module's internal package.

Note that `ApplicationModules.verify()` checks dependency structure from source code and the class model. It does not replace booting the Spring `ApplicationContext` to confirm that all beans are instantiated successfully. An architecture test can pass while the application still hits runtime errors such as missing beans, multiple unresolvable beans, or improper component scan configuration. For critical business flows, add integration tests that start the context and exercise the behavior being verified.

## 6. Cases prone to unintended dependencies

**Injecting an internal implementation.** If a bean constructor in `orders` accepts `InventoryService` instead of `Inventory`, the dependency goes straight into the implementation package. Move the injection point back to the public interface.

**Referencing types in configuration.** A `@Configuration` class in `orders` can create a dependency on `inventory` through a `@Bean` method parameter type. Place configuration in the appropriate module and keep referenced contracts in the public API.

**Mutual injection between two modules.** If `orders` injects a bean from `inventory` and `inventory` injects a bean from `orders`, the module graph forms a cycle. Constructor injection can also prevent Spring from instantiating the beans in that cycle. Review business ownership, extract a shared contract to an appropriate location, or consider event-based communication when suited to processing requirements.

**Using `@Qualifier` to select a bean.** `@Qualifier` and `@Primary` help Spring choose an implementation when multiple beans share the same type. They do not remove the architectural dependency on the module owning the referenced type, nor do they grant access to internal packages.

## 7. Workflow for designing dependencies via bean injection

When a module needs to use a service from another module, follow this sequence:

1. Identify the module owning the business capability and the contract the consuming module needs to use.
2. Place the contract in the public root package or an appropriate Named Interface of the providing module.
3. Create the bean implementing the contract in an internal implementation package.
4. Inject the contract via constructor or declare the dependency via a `@Bean` method.
5. If the source module has an allow-list, add the exact module name or Named Interface to `allowedDependencies`.
6. Run `ApplicationModules.verify()` to check boundaries and the dependency graph.
7. Run integration tests to confirm Spring can resolve the bean and the business flow works.

## 8. Self-check exercise

Given two modules `orders` and `inventory`, evaluate the following cases:

| Case | Expected result | Explanation |
|---|---|---|
| `OrderService` constructor accepts `inventory.Inventory` and `orders` allows `inventory` | Valid | Dependency goes through the public API and is in the allow-list |
| `OrderService` constructor accepts `inventory.internal.InventoryService` | Boundary violation | Consuming module references an internal package |
| `OrderConfiguration` has a `@Bean` method accepting an `Inventory` parameter | Has dependency on `inventory` | Configuration parameter type still expresses an inter-module relationship |
| `orders` and `inventory` inject beans from each other | Dependency cycle | The two modules depend on each other |
| Using `@Qualifier` to select an `Inventory` bean | Dependency still exists | Qualifier selects a bean; it does not alter boundaries |

Try changing the constructor type from `Inventory` to `InventoryService`, then re-run the architecture test to observe the difference. Afterward, restore the public interface and run an integration test to confirm Spring can inject the implementation bean. Through this exercise, you should be able to distinguish module-level dependencies, runtime bean resolution, and API access permissions of the providing module.

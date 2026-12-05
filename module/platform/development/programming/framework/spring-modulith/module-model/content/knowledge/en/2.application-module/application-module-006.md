# Spring Beans Exposed by a Module

In a Spring Boot application following a modular monolith architecture, each application module can expose Spring beans for other modules to use. Spring manages the lifecycle and dependency injection of beans in the application context, while Spring Modulith helps identify which module is using which types and verifies whether that usage goes through the exposed API.

The key point is that a bean can be created and injected successfully by Spring from a technical standpoint yet still create an invalid architectural dependency. Therefore, when providing a bean to other modules, expose a stable API type in the module base package or a named interface, and keep the implementation class in an internal package.

## 1. Spring beans and application modules

A Spring bean is an object managed by the Spring IoC container. Beans are commonly registered using annotations such as `@Component`, `@Service`, `@Repository`, or via `@Bean` methods in a `@Configuration` class. Beans can receive dependencies via constructor, setter, or field injection.

Spring Modulith groups the application's packages into application modules. By default convention:

- The root package containing the application class is the application base package.
- Each direct sub-package of the root package forms an application module.
- The module base package is the module's default public API.
- Sub-packages of a module belong to the same module but are treated as internal implementation, unless exposed via a named interface.

For example, the application has the following structure:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   └── internal
│       └── OrderPlacementService.java
└── inventory
    ├── StockAvailability.java
    └── internal
        └── StockAvailabilityService.java
```

Here, `order` and `inventory` are two modules. `com.acme.shop.inventory.StockAvailability` lies in the module base package so it can serve as a public contract. `StockAvailabilityService` lies in the `internal` package, and is therefore an implementation detail of the `inventory` module.

## 2. Exposing a bean via a public API type

Suppose the `inventory` module provides the ability to check stock quantity so the `order` module can verify availability before confirming an order. Define the contract in the module base package:

```java
package com.acme.shop.inventory;

public interface StockAvailability {

    boolean isAvailable(String sku, int quantity);
}
```

The `inventory` module implements the contract with a Spring bean in an internal package:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
public class StockAvailabilityService implements StockAvailability {

    @Override
    public boolean isAvailable(String sku, int quantity) {
        // Query inventory and check actual quantity.
        return true;
    }
}
```

The `order` module depends only on the public interface:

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

Spring locates a bean of the matching type to inject into the constructor. The actual bean is `StockAvailabilityService`, but the `order` module only knows about `StockAvailability`. As a result, the `inventory` module can change how it queries stock or replace the implementation class without forcing the `order` module to depend on internal details.

This is the preferred organization when a module wants to provide a synchronous service to another module: the contract expresses the business capability, while the implementation is responsible for executing that capability.

## 3. Internal beans do not automatically become APIs

Spring Boot typically performs component scanning from the `@SpringBootApplication` class's package down into sub-packages. Consequently, beans declared in `inventory.internal` can still be discovered and registered in the application context. Spring Modulith does not create a separate Spring application context per module, nor does it automatically block every injection of an internal bean.

For example, if `OrderPlacementService` depends directly on `StockAvailabilityService`, the application might still start because Spring finds the bean:

```java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.internal.StockAvailabilityService;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final StockAvailabilityService stockAvailabilityService;

    public OrderPlacementService(
            StockAvailabilityService stockAvailabilityService) {
        this.stockAvailabilityService = stockAvailabilityService;
    }
}
```

However, this is a direct dependency from the `order` module into an internal package of the `inventory` module. Such a dependency violates module boundaries under Spring Modulith's default convention. It also couples the calling module to a concrete implementation of the called module.

Distinguish between these two questions:

| Question | Answering Component |
|---|---|
| Is the bean created and injected in Spring? | Spring IoC container, component scanning, and bean configuration |
| Is the module allowed to depend on that bean type? | Spring Modulith's module model and architectural rules |

Successful Spring injection does not substitute for architectural verification. Have other modules reference exposed API types and use architectural tests to catch dependencies reaching into internal packages.

## 4. Exposing beans through a named interface

Sometimes a module needs to group an API in a sub-package instead of placing all public types in the module base package. You can expose that package using `@NamedInterface`.

For example, the `inventory` module provides a group of SPI contracts in the `inventory.spi` package. Declare the named interface in `package-info.java`:

```java
@org.springframework.modulith.NamedInterface("stock")
package com.acme.shop.inventory.spi;
```

Place the contract type in this package:

```java
package com.acme.shop.inventory.spi;

public interface StockReservation {

    void reserve(String sku, int quantity);
}
```

A Spring bean in the `inventory` module can implement that contract, while the consuming module injects via the `StockReservation` type. The `inventory.spi` package still belongs to the `inventory` module; the named interface simply exposes a named portion of the API for other modules to use intentionally.

When using named interfaces, keep their names and scope stable. Place only types that need to be shared in the exposed package. Repositories, entities, or helpers serving only internal needs should remain in internal packages to avoid unnecessary API expansion.

## 5. Verifying dependencies between modules

Spring Modulith provides `ApplicationModules` to discover the module structure and verify dependency rules. An architectural test can be written as follows:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In the example above, the `order` module references `StockAvailability` in `inventory`'s API, so the dependency goes through an exposed package. If the injection point is changed to `StockAvailabilityService` in `inventory.internal`, the model can detect the access to an internal type and report a violation when running `verify()`.

When verification fails, read the message to identify the calling module, the target module, and the referenced type. Then:

1. Determine whether that type is meant to be a contract provided by the target module.
2. If so, move the contract into the module base package or an appropriate named interface.
3. Update the implementation bean to implement the public contract.
4. Change the calling module's constructor injection to the public type.
5. Re-run the architectural test to confirm the dependency goes through the API.

`ApplicationModules.verify()` focuses on checking the model and architectural rules. It does not replace the Spring tests needed to verify that beans are actually registered, injectable, and functioning properly within the application context.

## 6. Key considerations when designing bean APIs

- **Use constructor injection.** A service's dependencies are made explicit via its constructor, making them easy to read, test, and identify across modules.
- **Expose business contracts.** An interface like `StockAvailability` describes a capability the module provides. Avoid exposing repositories or data-access classes unless they are genuinely intended integration contracts.
- **Keep implementations in internal packages.** `@Service`, `@Repository`, and helper classes serving only the implementation should live in module sub-packages.
- **Pay attention to `@Bean` return types.** If registering beans via `@Bean` methods, design the type referenced by other modules to be a public API type. Configuration classes and bean creation details can be kept in internal packages.
- **Distinguish APIs from bean selection.** `@Qualifier` and `@Primary` help Spring select a bean when multiple candidates exist; they do not expose an internal package as an API and do not replace module rules.
- **Restrict dependencies intentionally.** If a module should only use certain other modules, you can declare dependency rules using Spring Modulith's `allowedDependencies` mechanism and verify with `verify()`.

## 7. Hands-on exercise

Build the two modules `order` and `inventory` in the `com.acme.shop` application.

1. Create the `StockAvailability` interface in `com.acme.shop.inventory`.
2. Create `StockAvailabilityService` annotated with `@Service` in `com.acme.shop.inventory.internal` and implement the interface above.
3. Create `OrderPlacementService` in `com.acme.shop.order.internal`; inject `StockAvailability` via constructor.
4. Run `ApplicationModules.of(ShopApplication.class).verify()` and observe the dependency model.
5. Try changing the dependency type in `OrderPlacementService` to `StockAvailabilityService`. Re-run the test to observe the violation caused by accessing an internal package.
6. Restore the dependency back to `StockAvailability` and confirm the architectural test passes.
7. If a group of contracts needs to be exposed in a sub-package, create a named interface, move the interface into that package, and try using it from the calling module.

After completing it, explain to yourself why Spring can inject an internal bean yet Spring Modulith can still report an invalid dependency.

## 8. Key takeaways

- Spring manages beans and dependency injection in the application context; Spring Modulith models boundaries and dependencies between application modules.
- A module provides beans to other modules through public API types in the module base package or named interfaces.
- Implementation classes can reside in internal packages and be managed by Spring, while consuming modules depend only on public interfaces.
- Injecting a type from an internal package directly may work from Spring's perspective yet violates module architectural rules.
- Use `ApplicationModules.of(ShopApplication.class).verify()` to verify dependencies, alongside appropriate Spring tests to confirm beans are registered and work properly.

Designing clear bean APIs helps modules communicate through stable business contracts, preserve the freedom to change internal implementations, and maintain a verifiable modular monolith structure.

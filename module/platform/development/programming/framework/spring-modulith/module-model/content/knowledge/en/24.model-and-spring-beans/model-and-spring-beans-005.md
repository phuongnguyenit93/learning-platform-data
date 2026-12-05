# Direct Injection into Another Module

In a Spring Boot application divided into multiple application modules, one module may need to invoke business logic provided by another module. The familiar approach is injecting a Spring bean via constructor. Spring handles bean creation and wiring; Spring Modulith models dependency relationships between modules and checks whether the injected type belongs to an API provided by the module.

For example, the `shipping` module needs to know whether an item has sufficient stock before creating a shipment order. The `inventory` module can provide a bean that performs that operation. The key point is that the calling module depends only on the public contract of `inventory`, while the implementation remains inside its owning module.

## 1. Spring Beans and Module Boundaries

Spring Modulith identifies modules based on the application's package structure. Suppose the application has root package `com.example` and two modules:

```text
com.example
├── Application.java
├── inventory
│   ├── InventoryOperations.java
│   └── internal
│       └── InventoryService.java
└── shipping
    └── ShippingService.java
```

In the default structure:

- `com.example.inventory` is the root package of the `inventory` module. Types placed directly in this package belong to the module's default public API.
- `com.example.inventory.internal` is a sub-package. This package is treated as internal and does not automatically become an API for other modules.
- `com.example.shipping` is the root package of the `shipping` module.

Spring component scanning can still discover `@Service` in the `internal` package and register the bean in the ApplicationContext. The fact that a bean exists in the ApplicationContext does not mean every module is allowed to depend directly on that bean's implementation type. Module boundaries are checked separately by Spring Modulith's architectural model.

## 2. Injecting via a Public API Type

The `inventory` module declares a public contract in its root package:

```java
package com.example.inventory;

public interface InventoryOperations {

    boolean isAvailable(String sku, int quantity);
}
```

The implementation is placed in the internal package:

```java
package com.example.inventory.internal;

import com.example.inventory.InventoryOperations;
import org.springframework.stereotype.Service;

@Service
public class InventoryService implements InventoryOperations {

    @Override
    public boolean isAvailable(String sku, int quantity) {
        // Look up inventory stock and apply inventory module rules.
        return true;
    }
}
```

The example uses `return true` to focus on bean wiring. In a real application, this method needs to read inventory data and apply the `inventory` module's business rules.

The `shipping` module injects the public interface via constructor:

```java
package com.example.shipping;

import com.example.inventory.InventoryOperations;
import org.springframework.stereotype.Service;

@Service
public class ShippingService {

    private final InventoryOperations inventory;

    public ShippingService(InventoryOperations inventory) {
        this.inventory = inventory;
    }

    public void prepareShipment(String sku, int quantity) {
        if (!inventory.isAvailable(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock in inventory");
        }

        // Continue the shipment preparation workflow of the shipping module.
    }
}
```

Spring finds the bean implementing `InventoryOperations` and passes that bean into `ShippingService`. The `shipping` module only knows the public interface; it does not need to import or know how `InventoryService` is implemented.

Constructor injection makes a bean's required dependencies explicit, makes the class easier to test, and avoids hidden dependencies via field injection. The interface also creates a stability point so the `inventory` module can change how it accesses data without forcing the `shipping` module to change, as long as the public contract remains intact.

## 3. Declaring Allowed Module Dependencies

If you want to restrict which modules `shipping` is allowed to use, declare `allowedDependencies` in the module's `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory"
)
package com.example.shipping;
```

The value `inventory` is the target module's name. This rule allows `shipping` to depend on the `inventory` module; it does not open all internal packages of `inventory` into public APIs. Access must still respect package boundaries and the named interfaces published by the target module.

If a module does not declare `allowedDependencies`, Spring Modulith still checks structural rules such as circular dependencies and internal API access. `allowedDependencies` adds an explicit restriction list for dependencies between modules.

## 4. Exposing APIs via Named Interfaces

It is not necessary to place all API types in the module's root package. When you want to organize the API into a dedicated package, you can mark that package with `@NamedInterface`.

For example, move the contract to `com.example.inventory.api` and create `package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.example.inventory.api;
```

The interface is declared in this package:

```java
package com.example.inventory.api;

public interface InventoryOperations {

    boolean isAvailable(String sku, int quantity);
}
```

Other modules can import types from this named interface. If you want to restrict `shipping` to depend only on the `api` named interface of `inventory`, declare:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::api"
)
package com.example.shipping;
```

The `inventory::api` syntax specifies the exact module and named interface allowed for use. When organizing the API this way, the implementation should still reside in an internal package, such as `com.example.inventory.internal`, and implement the `com.example.inventory.api.InventoryOperations` interface.

## 5. What Happens If You Inject the Internal Implementation Directly?

Suppose `ShippingService` imports `com.example.inventory.internal.InventoryService` and declares a constructor accepting `InventoryService`. If the implementation class is declared `public`, Java may allow that reference, and Spring may find the corresponding bean. However, the `shipping` module now depends directly on a type belonging to an internal package of `inventory`.

Spring Modulith considers this a violation of module encapsulation. Calling `ApplicationModules.verify()` can detect the dependency on the internal package during architectural verification, even though the ApplicationContext can instantiate the beans. Therefore, a runnable application does not necessarily comply with module boundaries.

Switch the injected type to the public API or a named interface. If the business logic genuinely needs a new capability, the owning module should add a method to the appropriate public contract. Avoid exposing repositories, internal entities, or implementation services in the API solely for convenient access by another module.

## 6. Verifying Dependency Relationships

You can create an architectural test to verify the module model:

```java
package com.example;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void moduleDependenciesRespectTheirBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

When running the test, Spring Modulith analyzes the modules and reports an error if it detects invalid dependencies, such as a module accessing another module's internal package or violating the `allowedDependencies` list.

In this example, the test also verifies the dependency created by the type reference in `ShippingService`'s constructor. If `InventoryOperations` is replaced with `InventoryService`, architectural verification will detect that the `shipping` module is using an internal implementation.

## 7. When Should You Use Direct Injection?

Direct injection is appropriate when a module needs a synchronous result to continue processing, such as `shipping` needing to check stock immediately before preparing a shipment. A public contract makes the call's intent clear and lets Spring manage bean lifecycles.

If a module only needs to announce that an event has occurred and does not need a synchronous call to receive a result, you can consider Spring application events. For example, `inventory` publishes an event when stock levels change and another module registers to handle it. This communication style reduces direct coupling between publisher and listener, though it has different processing semantics and data consistency characteristics than a synchronous bean call.

| Need | Suitable communication approach |
|---|---|
| Need an immediate result to decide the next step | Inject bean via public API |
| Want to organize APIs in a dedicated package | Inject types belonging to a named interface |
| Only need to announce an event for other modules to handle independently | Publish an application event |
| Want to directly call another module's internal service or repository | Redesign the owning module's public API |

## 8. Hands-On Exercise

1. Create two modules `inventory` and `shipping` under the application's root package.
2. Place `InventoryOperations` in the root package of `inventory`, and `InventoryService` in the `inventory.internal` package.
3. Inject `InventoryOperations` into `ShippingService` via constructor and invoke it in a business operation.
4. Declare `allowedDependencies = "inventory"` for the `shipping` module.
5. Run the `ApplicationModules.of(Application.class).verify()` test to confirm the structure is valid.
6. Try referencing `InventoryService` directly from `shipping`, observe the architectural violation, and restore the dependency through the public interface.
7. Move the interface to the `inventory.api` package, annotate the package with `@NamedInterface("api")`, and restrict the dependency with `inventory::api`.

After completing the exercise, you should be able to explain why Spring can inject a bean yet Spring Modulith can still reject that dependency architecturally. This is the core point when combining Spring dependency injection with modular monolith boundaries.

## References

- [Application Modules – Spring Modulith Reference](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Verification of Application Module Structure – Spring Modulith Reference](https://docs.spring.io/spring-modulith/reference/verification.html)
- [ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [NamedInterface API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)

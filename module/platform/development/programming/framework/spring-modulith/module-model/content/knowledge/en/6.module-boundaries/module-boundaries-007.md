# Distinguishing Compile Dependencies from Business Dependencies

When designing a modular monolith with Spring Modulith, you need to distinguish between dependencies created in source code and the collaboration needs between business capabilities. A compile dependency describes a type or code in one module referencing another module. A business dependency describes one module needing a capability, data, or outcome provided by another business area.

The two relationships are often related, yet not identical. A business requirement can be implemented cleanly via a source-code dependency on a public API, or poorly implemented as a direct dependency on an internal class. Conversely, a compile dependency might merely be a technical utility and represent no meaningful business relationship. Spring Modulith helps analyze and verify the dependency structure in source code, while business meaning must be determined by the development team.

## 1. What is a compile dependency?

A compile dependency is a relationship formed when one component's source code uses types or code elements defined in another component. In Java, common cases include:

- Declaring a field or constructor parameter using a type from another module.
- Calling a method or accessing a member of a type belonging to another module.
- Extending a class or implementing an interface from another module.
- Using a type in a return type, parameter, generic, annotation, or API signature.

For example, `OrderPlacementService` directly references `InventoryService`:

```java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.internal.InventoryService;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final InventoryService inventoryService;

    public OrderPlacementService(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    public void placeOrder(String sku, int quantity) {
        inventoryService.reserve(sku, quantity);
    }
}
```

Code in the `order` module needs to know the `InventoryService` type to compile. This is a compile dependency from `order` to a type in the `inventory` module. The fact that dependency injection happens at runtime does not erase the type relationship present in the source code.

In this lesson, compile dependency refers to type reference relationships in the analyzed source code. This concept is not synonymous with Gradle or Maven dependency declarations between subprojects/artifacts. An application can have a single build module yet still contain multiple application modules based on packages and Spring Modulith conventions.

## 2. What is a business dependency?

A business dependency arises when one business capability needs to use a capability or information owned by another capability. It describes why two business areas need to collaborate.

Example in an e-commerce system:

- `order` needs to check and reserve stock before confirming an order.
- `inventory` owns stock management and reservation business logic.
- Therefore, `order` has a business dependency on `inventory`'s stock reservation capability.

This relationship can be depicted at the capability level:

```mermaid
flowchart LR
    Order["Order capability"] -->|"Needs stock reservation"| Inventory["Inventory capability"]
```

Business dependency answers the question: *Why does this module need to collaborate with that module?* Compile dependency answers the question: *Which type in that module is the source code referencing?*

If `order` directly calls `InventoryService`, the compile dependency points at an implementation. The actual business need is only to use the stock reservation capability. The two relationships have been tightly coupled in a way that exposes implementation details.

## 3. When compile dependencies and business dependencies align

A good design expresses business needs through a public contract. The `inventory` module exposes an interface in its module base package:

```java
package com.acme.shop.inventory;

public interface StockReservation {

    void reserve(String sku, int quantity);
}
```

The implementation resides in an internal package of the `inventory` module:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.StockReservation;
import org.springframework.stereotype.Service;

@Service
public class StockReservationService implements StockReservation {

    @Override
    public void reserve(String sku, int quantity) {
        // Check and update reservable quantity.
    }
}
```

The `order` module depends on the contract:

```java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.StockReservation;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final StockReservation stockReservation;

    public OrderPlacementService(StockReservation stockReservation) {
        this.stockReservation = stockReservation;
    }

    public void placeOrder(String sku, int quantity) {
        stockReservation.reserve(sku, quantity);
        // Continue processing the order.
    }
}
```

Here there is a compile dependency from `order` to `StockReservation`, as well as a business dependency from ordering to inventory's stock reservation capability. Both relationships are connected via a public API. The `order` module does not need to know `StockReservationService`, repositories, or how stock is stored.

This is the desired alignment: the compile dependency represents the exact contract needed for business logic, while the implementation stays inside the module owning that capability.

## 4. Compile dependencies misaligned with business boundaries

Revisit the example of depending directly on `InventoryService` in the `inventory.internal` package. The business need is stock reservation, yet the compile dependency forces `order` to know about a concrete implementation class.

This leads to several consequences:

1. The `order` module depends on details subject to change inside the `inventory` module.
2. Changes to constructors, class names, or internal packages can impact the calling module.
3. Readers of the code struggle to separate business contracts from implementation mechanisms.
4. Spring Modulith can detect that the `order` module is accessing an internal package of `inventory`.

Shift the dependency target to the public `StockReservation` interface. If a module needs to expose multiple contract groups, place the interface in a named interface and declare that dependency explicitly.

## 5. Compile dependencies are not always business dependencies

Not every reference between types represents a business relationship. For instance, multiple modules may use a technical annotation, a utility type, or a shared library. A compile dependency exists, but it does not necessarily mean one module needs the business capability of another module.

Conversely, if a module uses a technical utility placed in the root package of another business module, Spring Modulith may see a module dependency even if the original intent was simply reusing a helper. This is a sign to review ownership placement for the shared type and package boundaries.

Several common scenarios:

| Scenario | Compile dependency | Business dependency |
|---|---|---|
| `order` calls `inventory`'s `StockReservation` API | Yes, to a public interface | Yes, needs stock reservation capability |
| `order` calls internal `InventoryRepository` directly | Yes, to an internal implementation | Possibly a business need, but the chosen contract is inappropriate |
| `order` uses a common string-formatting helper | May exist | Usually no business relationship between two modules |
| A module receives events via messaging infrastructure without directly referencing the publisher's implementation | May have a dependency on the event contract or no direct type dependency depending on integration style | Yes, the receiving module needs to react to the business event |

The event example must be understood accurately: if the event type is declared in an API package of the publishing module and the receiving module imports that type, a compile dependency on the event contract still exists. Events reduce direct synchronous service call dependencies; they do not automatically eliminate every compile dependency.

## 6. Which relationships does Spring Modulith see?

Spring Modulith discovers application modules from packages and analyzes type references to build the dependency model. It can verify rules such as whether a module accesses another module's internal packages, or whether a dependency is within the allowed list.

For example, the `order` module can declare that it is only allowed to depend on the `inventory` module in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management",
        allowedDependencies = "inventory"
)
package com.acme.shop.order;
```

If `inventory` exposes a named interface `spi`, the consuming module can declare a more specific dependency:

```java
@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management",
        allowedDependencies = "inventory :: spi"
)
package com.acme.shop.order;
```

Then, referenced types must reside in the module base package or exposed named interface matching the declared rule. Implementations in internal packages do not become APIs merely because the Java type is `public` or Spring can instantiate a bean for it.

## 7. Verifying compile dependencies with ApplicationModules.verify()

You can create an architectural test to check module rules:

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

Try two variants of `OrderPlacementService`:

1. Inject `InventoryService` from `inventory.internal` and call the implementation directly.
2. Inject `StockReservation` from the module base package or an exposed named interface.

Run `verify()` to see how the model detects internal access and enforces dependency rules. Error messages identify the source module, target module, and the type/package causing the violation.

Remember that `verify()` checks the dependency structure that Spring Modulith can analyze. It cannot conclude on its own whether a dependency makes business sense. For example, allowing `order` to depend on `inventory` does not prove every type in `inventory` should appear in `order`'s contracts.

## 8. Identifying and addressing both kinds of dependencies

When reviewing a relationship between two modules, follow these steps:

1. **Identify the business need.** What capability, data, or result does the calling module need from the target module?
2. **Find the actual compile dependency.** Inspect imports, constructor injection, method signatures, or calls creating the source-code relationship.
3. **Compare the two relationships.** Does the referenced type properly represent the business contract, or is it just an implementation/utility?
4. **Place the contract in the right spot.** Expose the contract in the module base package or an appropriate named interface.
5. **Restrict allowed modules.** Use `allowedDependencies` to express architectural policy.
6. **Verify automatically.** Run `ApplicationModules.verify()` and add business tests for collaborative behavior.

Architectural tests and business tests serve different roles. Architectural tests confirm code respects declared boundaries; business tests confirm collaborative flows produce the right results, such as an order only being confirmed after stock is successfully reserved.

## 9. Hands-on exercise

Build two modules `order` and `inventory` in the `com.acme.shop` application.

1. Describe the business dependency: ordering needs inventory's stock reservation capability.
2. Write `OrderPlacementService` depending directly on `InventoryService` in `inventory.internal`.
3. Point out which constructor and method call create the compile dependency.
4. Create the `StockReservation` interface in the `inventory` module base package and move the implementation into the `inventory.internal` package.
5. Change `OrderPlacementService`'s constructor to accept `StockReservation`.
6. Declare `allowedDependencies = "inventory"` for the `order` module and run `ApplicationModules.verify()`.
7. Try moving the contract into the `spi` named interface and updating the rule to `inventory :: spi`.
8. Write a business test confirming an order does not proceed if stock reservation fails.
9. Compare compile dependencies before and after switching to the public API; explain why the business dependency still exists.

After the exercise, answer: what does a compile dependency tell you about source code, what does a business dependency tell you about responsibilities, and why should both dependency types be examined together?

## 10. Key Takeaways

- A compile dependency is a type or source-code reference relationship between components; Spring Modulith can analyze these relationships to build the module model.
- A business dependency describes the need for one business capability to use the capability or result of another capability.
- A business dependency can be expressed via a compile dependency on a public API; direct dependencies on internal implementations should be avoided.
- A technical compile dependency is not necessarily a business dependency; evaluate the meaning and ownership of shared types.
- Event integration can reduce direct synchronous service call dependencies, though a compile dependency on the event contract still exists if both modules share the event type.
- `allowedDependencies` and named interfaces describe permitted boundaries; `ApplicationModules.verify()` checks those rules.
- Architectural tests do not replace business tests and do not decide on their own whether a dependency is sound from a domain perspective.

When you clearly distinguish compile dependencies from business dependencies, you can design APIs that accurately reflect collaboration needs, keep implementations inside owning modules, and use Spring Modulith to verify modular monolith structure.

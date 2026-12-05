# Why Flat Packages Make Boundaries Hard to See

A Spring Boot application can compile and run fine even when hundreds of classes reside in a single package or are split by technical layers such as `controller`, `service`, and `repository`. This arrangement makes it easy to find a familiar type of class, yet it usually does not reveal which business capability owns that class, which APIs are allowed to be used externally, and which implementation parts should stay hidden.

This is a question of architectural boundaries. Spring Modulith identifies application modules from the package structure and verifies the dependency relationships between them. Therefore, how packages are organized directly affects whether the module model accurately reflects the business domain. For a modular monolith, organizing by business capability generally makes boundaries easier to see than organizing the entire application by technical layer.

## 1. Flat packages obscure business ownership

Imagine a sales application with `order`, `inventory`, and `customer` capabilities. When all classes live in the same package, the structure might look like this:

```text
com.acme.shop
├── ShopApplication.java
├── OrderController.java
├── OrderService.java
├── OrderRepository.java
├── InventoryController.java
├── InventoryService.java
├── StockRepository.java
├── CustomerController.java
├── CustomerService.java
└── CustomerRepository.java
```

Looking at the class names, a reader can guess part of their responsibilities, but the package does not clearly represent the three business groups. When order-creation rules need to change, developers have to trace class names and call sites to find all related components. When evaluating a dependency, the structure also does not tell whether `OrderService` is using a published API of `inventory` or directly accessing its persistence details.

Flat packages often lead to several consequences:

- **Hard to determine ownership:** which business capability owns a class has to be inferred from its name, contents, or project history.
- **APIs easily expand unintentionally:** business classes and implementation classes sit side by side, blurring the line between contract and internal detail.
- **Dependencies are difficult to control:** code in one capability can call any other class without a package structure to signal a warning.
- **Changes are hard to isolate:** a business change often entails edits across many scattered locations.

The problem is not whether there are few or many packages. The problem is that the structure does not show what each business capability owns and what it allows the rest of the application to use.

## 2. Splitting packages by technical layer can still make boundaries hard to see

A common organizational step is moving classes into packages by technical role:

```text
com.acme.shop
├── ShopApplication.java
├── controller
│   ├── OrderController.java
│   ├── InventoryController.java
│   └── CustomerController.java
├── service
│   ├── OrderService.java
│   ├── InventoryService.java
│   └── CustomerService.java
└── repository
    ├── OrderRepository.java
    ├── StockRepository.java
    └── CustomerRepository.java
```

This structure makes it easy to find a controller, service, or repository. However, the code for each business capability is split across multiple packages. To fully understand `order`, a reader must piece together `OrderController` from `controller`, `OrderService` from `service`, and `OrderRepository` from `repository`.

This also has a specific implication for how Spring Modulith discovers modules by default. Each direct sub-package of the package containing the application class is an application module candidate. With the structure above, `controller`, `service`, and `repository` may be recognized as separate modules. They are technical groupings, not the business capabilities the application needs to model.

In that case, the dependency graph risks reflecting relationships between technical layers rather than relationships between capabilities. For example, `controller` needs to call `service`, and `service` needs to use `repository`; these modules become dependency units cutting across every business area. The boundaries of `order`, `inventory`, and `customer` remain unexpressed.

Splitting packages by layer can fit some small applications or other code organization conventions. However, if the goal is to govern boundaries through Spring Modulith application modules, module-level packages should represent the functional slices the team wants to encapsulate.

## 3. Spring Modulith uses the package structure to identify modules

Suppose the launcher class resides in the `com.acme.shop` package:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Under the default detection rules, direct sub-packages beneath the application package are treated as application modules. Deeper packages belong to the parent module according to the package structure, unless the application declares a nested module structure.

For example, if you have `com.acme.shop.order`, `com.acme.shop.inventory`, and `com.acme.shop.customer`, Spring Modulith can identify three corresponding modules. `com.acme.shop.order.internal` is a sub-package of the `order` module; it does not automatically become a peer module alongside `order`.

This explains why the package structure is more than just a way of placing files. It is the input Spring Modulith uses to build the module model, determine the default API package, and analyze dependencies.

If all classes sit directly in `com.acme.shop`, there are no per-capability sub-packages to form default module boundaries. If the sub-packages are technical layers, the framework sees those technical packages as module-level units. In both cases, the structure fails to express the capabilities the team wants to encapsulate.

## 4. Organizing by business capability (package by feature)

In a modular monolith, a generally clearer way to organize is to place all components of a capability in the same module:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   ├── OrderId.java
│   ├── PlaceOrder.java
│   └── internal
│       ├── OrderController.java
│       ├── PlaceOrderService.java
│       └── OrderRepository.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       ├── InventoryController.java
│       ├── InventoryService.java
│       └── StockRepository.java
└── customer
    ├── CustomerManagement.java
    └── internal
        ├── CustomerController.java
        ├── CustomerService.java
        └── CustomerRepository.java
```

Now, every component related to `order` resides within the `order` module scope, regardless of whether it acts as a controller, service, or repository. A reader can start from the `order` package to understand the order placement capability rather than searching across technical layers of the entire application.

In a closed-by-default module, the root package such as `com.acme.shop.order` is the API package. Types exposed here are entry points that other modules may use. Sub-packages such as `order.internal` hold the internal implementation. If a sub-package needs to be exposed intentionally, a Named Interface can be declared.

Example API of `order`:

```java
package com.acme.shop.order;

public interface OrderManagement {

    OrderId placeOrder(PlaceOrder command);
}
```

Implementation in the internal package:

```java
package com.acme.shop.order.internal;

import com.acme.shop.order.OrderId;
import com.acme.shop.order.OrderManagement;
import com.acme.shop.order.PlaceOrder;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService implements OrderManagement {

    private final OrderRepository orders;

    PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public OrderId placeOrder(PlaceOrder command) {
        // Execute the order creation and persistence workflow.
        return OrderId.newId();
    }
}
```

The example omits domain details to highlight the placement of the contract and the implementation. `OrderManagement` is the API that other modules can depend on; `PlaceOrderService` and `OrderRepository` belong to the internals of `order`.

## 5. Clearer boundaries help control APIs and dependencies

When each module represents a business capability, architectural rules can be expressed in code.

Another module can call the public API:

```java
import com.acme.shop.order.OrderManagement;
```

It should not import internal details:

```java
// Violates the boundary of the closed-by-default module.
import com.acme.shop.order.internal.OrderRepository;
```

Java may still allow importing a `public` class in a sub-package. Therefore, the compiler is not enough to enforce all boundary rules. Spring Modulith provides architectural checks to detect when another module accesses an internal package.

Note that a sub-package is also a separate Java package. Java's package-private visibility applies only within the exact package and does not automatically extend to sub-packages such as `order.internal`. Consequently, an internal class may need to be declared `public` so that components in other packages within the same module can use it. `public` here serves Java language accessibility; Spring Modulith can still inspect and prevent external modules from depending on that internal package.

If `shipping` needs to use an event published by `order` in the `order.events` package, declare that package as a Named Interface:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
```

Then, the `shipping` module can restrict its dependency to that interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: events"
)
package com.acme.shop.shipping;
```

This declaration makes the integration contract explicit. `shipping` can use the published event without accessing `order`'s internal repositories or services.

## 6. Package structure makes the dependency graph easier to read

One of Spring Modulith's values is the ability to analyze dependencies between modules. When packages reflect capabilities, the dependency graph usually aligns more closely with how the team understands the business domain.

For example:

```text
order -------> inventory
  |
  +----------> customer

shipping ----> order :: events
```

The diagram illustrates dependency contracts at a conceptual level. `order` can call the APIs of `inventory` and `customer` during the order creation flow. `shipping` receives events from the `order :: events` Named Interface to prepare shipment. These modules do not need to know each other's internal repositories.

When packages are split by technical layer, the graph can look like `controller -> service -> repository`. That view is useful for understanding the technical call flow, but it does not show which business module depends on which. It also tends to create high-level modules that every business capability has to pass through.

Capability-based boundaries help the team ask more concrete questions:

- Which API from `inventory` does `order` actually need?
- Does `shipping` need to call `order` directly, or only receive `OrderPlaced`?
- Is any module depending back on `order` and creating a cycle in the graph?
- Does a change in `customer` leak internal details to `order`?

These questions help control coupling and prevent the modular monolith structure from degrading over time.

## 7. Verifying boundaries with ApplicationModules

After organizing packages by capability, add architecture verification to your tests:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks the architectural rules supported by the model, including dependency cycles and accesses to another module's internal packages. If the application declares `allowedDependencies`, dependencies are also checked against the allowed list.

This check is most valuable when run regularly in the test suite or CI. When someone adds an import from `order.internal` into `shipping`, the test can catch the violation immediately during development.

Changing package structure does not automatically make a design good. If a team puts unrelated classes into the same `order` package, or exposes every sub-package as a Named Interface, boundaries will still be hard to maintain. `verify()` enforces the technical rules, while choosing capabilities and API contracts still requires intentional architectural decisions.

## 8. Moving from flat packages to package by feature

You do not need to move all code in one go. You can reorganize one business capability at a time:

1. **Pick one capability:** start with an area that has clear responsibilities such as `order` or `inventory`.
2. **Gather related code:** move the capability's controllers, services, repositories, and domain types into the corresponding module package.
3. **Define the API:** place the contracts that other modules actually need into the module's root package.
4. **Encapsulate the implementation:** move internal details into a sub-package such as `internal`.
5. **Expose additional contracts when needed:** use a Named Interface for events or SPIs with specific consumers.
6. **Fix dependency points:** replace imports to internal classes with appropriate API calls or event-based communication.
7. **Add architecture checks:** run `ApplicationModules.verify()` to preserve boundaries after refactoring.

After each capability, review the package tree and dependency graph again. This incremental approach helps uncover classes serving multiple business areas or poorly defined APIs early.

## 9. Common misconceptions

| Claim | Accurate understanding |
| --- | --- |
| Fewer packages make code simpler. | Too few packages can obscure ownership and API boundaries as the application grows. |
| Splitting into `controller`, `service`, `repository` already makes a modular monolith. | That is organizing by technical layer; module-level packages should reflect capabilities if you want to model business modules. |
| Every sub-package is always an application module. | By default, direct sub-packages of the application root are modules; deeper packages usually belong to the parent module. |
| Putting a class in an `internal` package makes the compiler forbid other modules from accessing it. | Java may still allow accessing `public` classes; you need Spring Modulith's rules and architectural verification. |
| Every sub-package must be internal. | A sub-package can be exposed using a Named Interface when it is a necessary contract. |
| Renaming packages alone guarantees good boundaries. | Ownership, public APIs, and allowed dependencies still need to be defined; the structure is merely the foundation for expressing those decisions. |

## 10. Takeaways

Flat packages make boundaries hard to see because classes from multiple business capabilities sit in the same scope or are divided by technical layers. Readers find it difficult to tell which module owns a class, which part is API, and which part is only internal implementation. In Spring Modulith, this also affects how the framework recognizes application modules from the direct sub-packages of the application package.

Organizing by feature places related components of `order`, `inventory`, or `customer` into each module. The root package expresses the default API, sub-packages contain internal implementations, and Named Interfaces expose intentional additional contracts. Combining that structure with `ApplicationModules.verify()` gives a modular monolith boundaries that are easy to read, verify, and maintain.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)

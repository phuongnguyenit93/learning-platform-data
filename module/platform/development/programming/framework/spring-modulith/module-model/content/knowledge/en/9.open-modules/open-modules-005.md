# Open modules are useful when migrating legacy applications

This lesson belongs to the **Open modules** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith helps define business boundaries, public APIs, and dependencies between packages in a Spring Boot application. When bringing a legacy application into a module model, immediately closing every internal package can expose a large number of cross-package dependencies that need to be addressed all at once.

An **open module** is a useful transitional option: the module is still recognized by Spring Modulith as an application module, yet allows other modules to depend on types inside its internal packages. This lets the team start modeling the existing architecture, then incrementally move dependencies onto public APIs and close the module when ready.

## 1. Common problems in legacy applications

A long-lived Spring Boot application often has classes organized by technical layers or called across packages:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderService.java
│   ├── OrderRepository.java
│   ├── OrderEntity.java
│   └── OrderMapper.java
├── inventory
│   ├── InventoryService.java
│   ├── StockRepository.java
│   └── StockEntity.java
└── shipping
    ├── ShippingService.java
    └── ShippingRepository.java
~~~

Over time, the `shipping` module may directly import `OrderEntity` or `OrderRepository`; `inventory` may call an internal service of `order`; many classes become shared without clear contracts.

If Spring Modulith's closed module rules are enforced immediately, accesses to another module's internal packages become architectural violations. In a large codebase, the number of such violations can be huge. Fixing everything in one pass is both costly and increases the risk of altering business behavior.

Open modules help the team start from the current state, register the modules, and continue refactoring in manageable steps.

## 2. What is an open module?

By default convention, an application module has its public API in the base package and keeps sub-packages internal. Other modules should only depend on types provided through the default API or named interfaces.

A module declared as **OPEN** allows other modules to access even types located in its internal sub-packages. In other words, the module expands the surface that can be depended on to stay compatible with the existing codebase structure.

You can mark a module with `@ApplicationModule` in the base package's `package-info.java` file:

~~~java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.order;
~~~

Or write it with an import for readability:

~~~java
import org.springframework.modulith.ApplicationModule;

@ApplicationModule(type = ApplicationModule.Type.OPEN)
package com.acme.shop.order;
~~~

With that in place, other modules can depend on types in sub-packages of `com.acme.shop.order`, including packages commonly treated as internal such as `order.persistence` or `order.internal`.

An open module is still an application module in the Spring Modulith model. Opening a module relaxes the API encapsulation rules of that specific module; it does not turn the package into an independent service and does not invalidate the module structure.

## 3. What do open modules solve during migration?

Suppose the `shipping` module currently accesses `order`'s entity directly:

~~~java
package com.acme.shop.shipping;

import com.acme.shop.order.internal.OrderEntity;
import com.acme.shop.order.internal.OrderRepository;

class ShippingService {

    private final OrderRepository orders;

    ShippingService(OrderRepository orders) {
        this.orders = orders;
    }

    OrderEntity loadOrder(String orderId) {
        return orders.findById(orderId);
    }
}
~~~

If `order` is closed by default, `shipping` depending on `order`'s internal package violates module boundaries. In the early stages of migration, the team can mark `order` as `OPEN` so the architecture model accepts those existing dependencies:

~~~java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.order;
~~~

This approach offers several benefits:

- **Start from the current state:** the team can bring existing packages into the module model without having to fix all cross-package imports right away.
- **Establish an architectural baseline:** application modules are recognized and clearly named while the team surveys dependencies.
- **Migrate capability by capability:** you can pick a single group of use cases or one module to clean up first, instead of making sweeping changes across the entire application.
- **Reduce bulk change risk:** each refactoring pass can focus on a single contract and a specific group of consumers.
- **Retain verification capability:** the team can keep using the Spring Modulith model to detect other architectural issues during the transition.

An open module is a transitional support mechanism. If kept in the `OPEN` state forever, the team can still have a module structure, but misses out on the full benefits of protecting the public API.

## 4. OPEN does not mean dropping all architectural rules

It is important to understand the scope of an open module:

| Rule or characteristic | When the module is marked OPEN |
|---|---|
| Module recognized from package | Still recognized as an application module. |
| Other modules accessing internal sub-packages | Allowed due to the module's OPEN nature. |
| Module has a default API | Still has a base package and public contracts. |
| Named interface | Can still be used to describe specific contracts, though OPEN widens the module's internal boundary. |
| Circular dependencies between modules | OPEN is not a fix for dependency cycles; dependency direction must be addressed separately. |
| Process or security boundaries | OPEN does not create runtime isolation or security boundaries. |

An open module relaxes encapsulation rules for consumers. It does not mean every dependency relationship is good, does not mean modules should mutually depend on each other, and is not a mechanism to skip capability design.

If an open module is forming a dependency cycle with another module, the team still needs to review responsibilities and coordination direction. If a module has a business-wise unreasonable dependency, marking it `OPEN` does not make that dependency right.

## 5. Step-by-step migration from open module to closed module

A practical strategy is to start with an `OPEN` module, observe existing dependencies, and gradually shrink the API surface in use.

### Step 1: Identify root and module packages

Choose the application root package and identify direct sub-packages that represent capabilities. For example:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
├── inventory
├── shipping
└── customer
~~~

Ensure modules have explainable names and responsibilities. If current packages do not yet reflect capabilities, record that as part of the refactoring plan.

### Step 2: Mark legacy modules as OPEN

For a module with many internal dependencies currently used from outside, declare:

~~~java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.order;
~~~

The goal is to let the architecture model accept current accesses into the `order` module's sub-packages during the migration phase.

You do not have to open all modules. Only mark `OPEN` for modules with a practical compatibility need. New modules or modules that already have clean boundaries can continue using the default closed convention.

### Step 3: Collect dependencies crossing into internals

Use architecture verification and import searches to identify which modules are using `order`'s internal packages. Classify dependencies by need:

- The consumer needs to invoke a business behavior.
- The consumer only needs result data.
- The consumer is accessing a repository or entity to read/write data.
- The consumer is depending on a technical detail that is likely to change.

Each category requires a different treatment. For instance, behavioral calls should become an API/use case; data needs may call for a DTO or query contract; direct repository access usually requires revisiting data ownership.

### Step 4: Create public APIs based on actual needs

Suppose `shipping` only needs the order ID and shipping status. Instead of importing internal entities and repositories, `order` can expose a small contract:

~~~java
package com.acme.shop.order;

public interface OrderShippingDetails {

    ShippingOrder findForShipping(String orderId);

    record ShippingOrder(String orderId, String status) {
    }
}
~~~

The `shipping` module uses the contract:

~~~java
package com.acme.shop.shipping;

import com.acme.shop.order.OrderShippingDetails;

class ShippingService {

    private final OrderShippingDetails orders;

    ShippingService(OrderShippingDetails orders) {
        this.orders = orders;
    }

    void prepareShipment(String orderId) {
        var order = orders.findForShipping(orderId);
        // Plan shipment from the exposed data.
    }
}
~~~

The implementation of `OrderShippingDetails` can still use internal repositories and entities. The consumer only knows the contract owned by `order`.

### Step 5: Migrate consumers to the public API

Proceed one consumer at a time:

1. Identify the internal types the consumer is importing.
2. Identify the behavior or data the consumer actually needs.
3. Design a small, stable public contract in the provider module.
4. Update the consumer to use the contract.
5. Run relevant tests and re-verify dependencies.
6. Remove direct imports to internal packages once no longer needed.

Keeping changes small makes it easier to pinpoint causes if behavior shifts. Avoid creating a giant API just to wrap every existing entity or repository; the API should reflect consumer needs.

### Step 6: Close the module when ready

Once consumers no longer depend on internal packages, remove the `OPEN` configuration so the module returns to the default closed convention:

~~~java
package com.acme.shop.order;
~~~

If the module needs to intentionally expose an additional sub-package, mark that package with `@NamedInterface` and declare the specific dependency on the consumer module. For example, `order` can expose a named interface `shipping`:

~~~java
@org.springframework.modulith.NamedInterface("shipping")
package com.acme.shop.order.shipping;
~~~

The `shipping` module can restrict its dependency:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"order::shipping"}
)
package com.acme.shop.shipping;
~~~

After closing the module, run architecture verification to confirm no consumer accesses internal packages outside the exposed contracts.

## 6. Using architecture verification throughout migration

You can place Spring Modulith verification in your test suite:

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

While a module is still `OPEN`, verification still helps the team detect other architectural issues controlled by the model, such as dependency cycles. Once the module is closed, accesses to that module's internal packages become violations to resolve.

A useful migration loop:

~~~text
Bring legacy module into the model
             |
             v
         Mark OPEN
             |
             v
  Observe current dependencies
             |
             v
   Create APIs based on needs
             |
             v
 Migrate consumers to API one by one
             |
             v
   No internal accesses left?
          /       \
        No        Yes
         |         |
         v         v
     Continue   Close module
    refactoring      |
                     v
             Run verify() in CI
~~~

The key point is that architecture verification needs to run repeatedly during the transition. If run only once at the end, the team may discover many violations at once and struggle to trace which change introduced them.

## 7. Risks of keeping a module OPEN for too long

Open modules can be helpful during transition, but there are costs to manage:

- **Wide dependency surface:** consumers can keep importing internal types, making the module hard to change.
- **Dependence on implementation details:** entities, repositories, or adapters can become implicit contracts that other modules rely on.
- **Unclear ownership:** multiple modules may end up manipulating data or rules that a single module ought to control.
- **Delayed migration:** without a goal to close the module, the transitional state can become permanent.
- **Higher refactoring cost:** every new consumer using internals increases the number of places to update when closing the module.

To avoid these issues, document the reason for opening the module, the list of dependency groups to resolve, the closing target, and the owner. You do not need the same deadline for every module; complexity and consumer count will determine the right roadmap.

## 8. When should you avoid using open modules?

You should not choose `OPEN` just to make architecture tests pass without investigating the root cause. Before opening a module, ask yourself:

- Is the module being detected from an inappropriate package?
- Are consumers accidentally accessing internal packages due to a missing API?
- Can a small named interface be created for the needed capability?
- Do cross-dependencies indicate unclear business boundaries or dependency cycles?
- Does the module already have sound boundaries and can it keep the default closed convention?

If a new module has a clear API, keep it closed from the start. If only a subset of contracts needs sharing, named interfaces usually express intent more accurately than opening the entire module.

## Key takeaways

An open module allows other modules to access types in internal sub-packages of an application module. It is a useful tool when bringing a legacy codebase into the Spring Modulith model without being able to resolve all cross-dependencies immediately.

Use `OPEN` as a purposeful transitional state: identify modules, observe dependencies, design APIs around consumer needs, migrate each dependency onto public contracts, then close the module and re-verify. Once migration finishes, closed modules with clear APIs protect ownership and independent evolvability for each capability.

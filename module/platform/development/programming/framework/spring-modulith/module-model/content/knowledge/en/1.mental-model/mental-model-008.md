# When Should a Package Become a Module?

A package should become a module when it represents a business capability with clear responsibilities, can manage its internal implementation independently, and has a sufficiently stable contract for other parts of the application to use. That boundary should help the team understand who owns which rules, which data, and which dependencies are permitted to exist.

In Spring Modulith, a module is an architectural boundary inside a Spring Boot application. The application can still be deployed as a single unit, while the source code is divided into business modules with clear APIs and dependency rules. Therefore, the decision to create a module should not be based solely on the number of classes or package length. Base it on business responsibility, cohesion, and how parts of the system need to collaborate.

## 1. Packages and Modules Are Two Different Concepts

A package is Java's code organization mechanism. It helps name, group classes, and partially control accessibility. Creating a new package by itself does not create a meaningful architectural boundary.

A module is an architectural unit that has:

- **Its own responsibility:** addresses a related set of business concerns.
- **Ownership:** takes responsibility for rules and data within its scope.
- **Public interface:** exposes the operations or data types that other modules are permitted to use.
- **Internal implementation:** keeps frequently changing details inside.
- **Intentional dependencies:** knows which modules are permitted to call which modules.

A module usually consists of a root package and subpackages. Not every subpackage is an independent module. For instance, `order.internal` may simply be where the internal implementation of the `order` module is organized.

The key point is that a module boundary must express a design decision. If renaming or moving a package does not alter how the system divides responsibilities, that package may just be serving as file organization.

## 2. How Spring Modulith Identifies Modules

By default convention, Spring Modulith treats direct subpackages of the application's root package as application modules. For example:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   ├── OrderPlaced.java
│   └── internal
│       ├── OrderRepository.java
│       └── OrderService.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       ├── StockRepository.java
│       └── StockReservationService.java
└── payment
    ├── PaymentManagement.java
    └── internal
        └── PaymentService.java
```

In this structure, `order`, `inventory`, and `payment` are three modules. The `internal` package is a subpackage belonging to its corresponding module; it does not automatically become a new business module.

By default, a module's root package is where the API is exposed. Subpackages are considered internal unless a subpackage is explicitly declared as a named interface. This creates an easy-to-understand convention:

- Other modules can use public types and operations in `com.acme.shop.order`.
- Other modules should not depend on `com.acme.shop.order.internal`.
- If an interface in a subpackage needs to be exposed, declare it intentionally with a named interface.

You can mark a module and restrict the modules it is permitted to depend on using `@ApplicationModule` in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.order;
```

The example above expresses that the `order` module is allowed to depend on the `inventory` module. The module name in configuration must match the module package name recognized by Spring Modulith.

If you want to expose a named interface in a subpackage, you can declare `@NamedInterface`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
```

Then another module can declare a specific dependency on `inventory`'s `spi` interface, for example `inventory::spi`. Named interfaces should be used when there is a genuine need to expose part of an API outside the root package; do not mark every subpackage as public.

## 3. Six Signs That a Package Should Become a Module

### 3.1. The Package Represents a Business Capability with a Clear Name

Try describing the package in a sentence starting with “is responsible for.” If you can say the package is responsible for placing orders, managing inventory, processing payments, or managing shipping, that is a good signal.

A business capability typically encompasses several related behaviors. For example, the `order` module might be responsible for:

- Receiving order creation requests.
- Validating order state and order rules.
- Calculating order-level totals according to policies within its scope.
- Managing the order lifecycle.
- Publishing events when an order transitions to a meaningful state.

Conversely, `utils`, `common`, or `helpers` packages usually do not describe a business capability. They easily become a dumping ground for things without a clear home. Such a package should only be promoted to a module when it has a stable responsibility, a clear scope, and its own contract; a generic name is not enough to justify it.

### 3.2. Internal Components Have High Cohesion

Classes belong in the same module when they frequently collaborate to complete the same business workflow or jointly uphold a group of rules.

For example, `OrderService`, `OrderRepository`, `OrderPolicy`, and `OrderState` can belong to the same module if they jointly execute and protect the order lifecycle. They tend to change together when ordering rules change.

Observe both dimensions:

- **Internal cohesion:** do the components inside the package serve a single responsibility together?
- **External coupling:** does the package have to know too many details of other packages in order to work?

A good module typically has high internal cohesion and a moderate number of external dependencies. If classes inside a package rarely work together, belong to different workflows, and change for different reasons, the package may be lumping multiple responsibilities together.

### 3.3. The Module Can Own Its Rules and Data

A boundary becomes meaningful when you can point to which module holds authority over a set of rules and data.

For example:

| Scope | What the module can own | What should other modules request? |
| --- | --- | --- |
| Order | Order state, state transition rules, order line item information | Create order, cancel order, or query exposed information |
| Inventory | Available quantity, stock reservation and release rules | Request stock reservation or stock release |
| Payment | Transactions, payment results, refund rules | Initiate payment or request refund |

The module owning data should control how that data is modified. Other modules should not bypass the API to call repositories directly, update entities, or rely on internal database tables of the owning module.

If two functional groups always have to read and write the same data directly to complete a workflow, revisit the boundary. They may genuinely belong to the same module, or the contract between them may need redesigning. Splitting packages while data ownership remains shared creates only a nominal boundary.

### 3.4. A Small, Understandable Public API Can Be Defined

A module needs to provide a way to be used without forcing the calling module to understand its internal structure. A good API expresses business intent, for example:

```java
package com.acme.shop.inventory;

public interface InventoryManagement {

    ReservationResult reserve(ReserveStockCommand command);

    void release(ReleaseStockCommand command);
}
```

The `order` module only needs to know it can request reserving or releasing stock. It does not need to know which repository the `inventory` module uses, how data is persisted, or how internal services are split.

APIs should be designed around consumer needs and domain language. Avoid exposing repositories, persistence entities, implementation classes, or a slew of getters merely because they exist. When internal details are placed in the API, even a small internal change can force many other modules to change alongside it.

If you cannot yet identify which operations the outside needs to call, which data types are needed, and which rules the module will protect, the package may not yet have a clear enough boundary to become a module.

### 3.5. Dependencies Can Be Expressed with a Clear Direction

A relatively independent module can still depend on another module. What must be avoided is circular dependencies and reaching across internal implementation parts.

For example, the order placement flow might ask the inventory module to reserve stock:

```text
order ───────► inventory
   │
   └─────────► publishes OrderPlaced
                    │
                    ▼
                  payment
```

In a proper design, `order` calls `inventory`'s public API when it needs a reservation result immediately within the flow. The `payment` module can listen to the `OrderPlaced` event if initiating payment is a reaction to a business event and does not need to sit inside `order`'s synchronous call.

Be alert to these warning signs:

- `order` calls `inventory.internal.StockRepository`.
- `inventory` calls back into an internal service of `order`.
- Two modules need to import each other's internal entities.
- A small change in one module forces several other modules to change at the same time.

Those signs indicate that contracts or dependency directions are not well-designed. If a circular dependency is needed for the system to work, review the responsibilities of both modules before adding exceptions.

### 3.6. Boundaries Give Changes and Tests a Clearer Scope

A module has value when developers can change a business rule with minimal impact on the rest of the system. They can test the module's behavior through its public API while testing internal rules without having to boot or understand the entire application.

Look at change history or real development scenarios:

- Which classes are commonly modified together?
- When inventory rules change, do ordering and payment code also need changes?
- Can the module's rules be tested using its own data and API?
- Can one person or one team understand and take responsibility for the module without grasping all details of other modules?

If a package boundary narrows the scope of change and clarifies responsibility, promoting it to a module yields practical value. If splitting only adds more back-and-forth calls, more intermediate DTOs, and more coordination steps without reducing dependencies, revisit the decision.

## 4. When Should You Not Split a Package into a Module Yet?

Not every package needs to become a module. A package should usually remain an internal package in one or more of the following situations:

1. **Purely technical grouping:** the package groups shared controllers, mappers, validators, or configurations without owning a distinct business capability.
2. **Too small with no independent responsibility:** the package merely wraps one class or forwards calls elsewhere, creating no new contract or ownership.
3. **Two functional groups always change together:** they jointly protect a single workflow and lack a stable business boundary for splitting.
4. **Data ownership cannot be determined:** multiple packages directly modify the same data set and no single party holds final responsibility.
5. **Excessive cross-dependencies:** each side needs to call many internal details of the other to finish a task.
6. **The API only exposes implementation details:** consumers must know repositories, entities, or internal service structures to work with it.

In particular, do not split an application into horizontal modules by technical layers such as `controller`, `service`, and `repository`. That division causes a single business change to cut across multiple technical modules, while no module fully owns the business behavior.

For example, the following structure usually does not yield good business modules:

```text
com.acme.shop
├── controller
├── service
├── repository
└── entity
```

A structure organized by business capability is usually easier to understand:

```text
com.acme.shop
├── order
│   ├── OrderManagement.java
│   └── internal
├── inventory
│   ├── InventoryManagement.java
│   └── internal
└── payment
    ├── PaymentManagement.java
    └── internal
```

In the second structure, each module can organize its own controllers, services, repositories, and entities within its scope as needed.

## 5. Boundary Decision Example: Order and Inventory

Suppose a sales application initially has an `order` package containing both order processing and stock quantities. As the system grows, the team notices that stock reservation rules have their own lifecycle: an item can be temporarily reserved, expire from reservation, be released, or be confirmed for shipment. These rules are used by multiple workflows, not just order creation.

This is a solid basis to consider splitting `inventory` into its own module:

- **Distinct responsibilities:** `order` manages the order lifecycle; `inventory` manages available stock and reservations.
- **Separate rules:** reservation expiration and availability belong to `inventory`; cancellation or confirmation conditions belong to `order`.
- **Meaningful API:** `order` asks `inventory` to reserve stock via a business command.
- **Owned data:** only `inventory` modifies reservation status and available quantity.
- **One-way dependency:** `order` uses `inventory`'s API; `inventory` does not need to access `order`'s internal structure.

A simple flow might be:

1. A customer submits an order creation request.
2. The `order` module validates order data and creation rules.
3. The `order` module calls `inventory`'s public API to request stock reservation.
4. If reservation succeeds, the `order` module saves the order and publishes the `OrderPlaced` event.
5. The `payment` module receives the event and starts the payment workflow according to its policies.

If the reservation step needs to return a result immediately to decide whether to create the order, a synchronous API call makes sense. If payment only needs to react after the order is created, an event can reduce direct coupling. Do not turn every inter-module call into an event; choose the mechanism based on requirements for results, execution ordering, and business consistency.

If splitting `inventory` causes both sides to continuously call back into each other, jointly edit the same entity, or require sharing internal transactions in a way that cannot be expressed as a clear contract, re-evaluate the boundary. The split may be premature, or the business workflow may need to be redesigned.

## 6. Practical Workflow for Deciding and Creating a Module

You can apply the following steps to a growing package:

### Step 1: Describe the Responsibility in Business Language

Write a short sentence describing what the package is responsible for. Use concrete business verbs and nouns. If you can only describe it using technical layer terms like “handles service logic” or “persists repositories,” rediscover the business capability the classes are serving.

### Step 2: Group Components with the Same Reasons to Change

Look at use cases, rules, data, and change history. Components that jointly fulfill a responsibility and protect related rules should be placed together. Do not group classes merely because they share suffixes like `Service` or `Repository`.

### Step 3: Identify Owned Data and Rules

Explicitly note which module is permitted to create, update, and validate data. Other modules need to use exposed APIs or events to request behavior. If ownership cannot be identified, do not lock down the boundary yet.

### Step 4: Design the API Before Exposing Implementation

List the operations that other modules truly need. Create commands, results, or events that express business intent. Keep repositories, persistence entities, and implementations in internal packages if outsiders have no legitimate reason to use them.

### Step 5: Draw the Dependency Direction

Draw arrows from calling modules to consumed modules. Check whether cycles exist and whether every dependency goes through public APIs. For additional interfaces in subpackages, consider named interfaces and explicitly declare which modules are permitted to depend on them.

### Step 6: Let Spring Modulith Verify the Structure

You can add an architectural test to detect circular dependencies or unauthorized access to internal packages:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The `verify()` method checks the module structure Spring Modulith discovers according to the application's configuration and conventions. This test should run with the automated test suite so future changes do not accidentally introduce improper dependencies. It supports checking architectural boundaries; it cannot by itself decide whether two functional groups genuinely belong to the same business capability.

### Step 7: Re-evaluate Through Real Changes

After splitting, observe subsequent changes. If a change in one module frequently forces edits to internal details of another module, revisit the API and ownership. Module boundaries can be adjusted as understanding of the domain and system operation improves.

## 7. Checklist Before Promoting a Package to a Module

Before deciding, answer the following questions:

| Question | Sign of a Good Boundary |
| --- | --- |
| Which business capability does the package represent? | Can be described as a concrete, understandable responsibility |
| Are internal components cohesive? | Jointly serve a group of use cases or rules |
| Which data and rules does the module own? | Can clearly identify the party responsible for changes |
| Which API does the outside need? | Small, business-oriented contract without leaking implementation details |
| In which direction do dependencies flow? | Clear direction, no need to access internal packages |
| Can it be tested independently at a reasonable level? | Behavior can be verified via the module's API and rules |
| Does the split reduce the scope of changes? | Changes tend to stay localized with less ripple effect |

Every module does not need to have the same size or number of classes. A module can be small if it represents an independent capability with a clear contract. A module can also be large if its internal components remain cohesive and change together. What matters is a meaningful boundary that helps manage dependencies.

## 8. Conclusion

Promote a package to a module when that package can own a business capability, protect its rules and data, provide a clear API, and maintain directed dependencies. A good boundary allows internals to change with minimal impact on the rest of the application.

With Spring Modulith, that boundary can be expressed via module packages, root-package APIs, internal packages, named interfaces when genuinely needed, and dependency rules verified with `ApplicationModules.verify()`. Start from business responsibility and ownership; package structure is how you express that architectural decision in source code.

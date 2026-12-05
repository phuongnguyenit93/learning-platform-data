# Reading a Module as a Unit of Business Responsibility

In Spring Modulith, an **application module** is a part of the application organized around a meaningful business responsibility. A module groups the behaviors, rules, and data needed to fulfill that responsibility, while defining the contract that the rest of the application is allowed to use.

For example, a retail system might have `catalog`, `ordering`, `inventory`, `payment`, and `notification` modules. Each module handles a distinct capability: product management, order processing, inventory management, payment processing, and sending notifications. This division lets us read the application structure in business language, understand who owns which decisions, and predict where changes are needed when a new requirement arrives.

## 1. A module answers the question "what is this part responsible for?"

A module is not merely a folder containing related classes. It is a boundary that groups parts that frequently change together because they serve the same business goal. When reading a module, we need to identify:

- The business capabilities the module provides.
- The business rules and decisions the module owns.
- The data for which the module is responsible for maintaining correctness.
- The contracts the module exposes for other parts to use.
- The modules it needs to coordinate with to complete its work.

For example, `ordering` owns the order lifecycle: creating, confirming, canceling, and tracking status. It may need product information from `catalog`, but it should not directly manage inventory quantities or payment gateway connection details. Those decisions belong to `inventory` and `payment`.

A module can contain many classes, sub-packages, services, and data types. It can also handle multiple use cases as long as they belong to one coherent business responsibility. Therefore, "one module, one responsibility" does not mean "one module, one class", "one module, one database table", or "one module, one API endpoint".

## 2. Identifying modules from the application structure

Spring Modulith builds the application module model based on the application's packages. With default discovery, direct sub-packages of the application's root package are treated as application modules.

Suppose the startup class resides in `com.acme.shop`; the structure can be organized as follows:

```text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── CatalogManagement.java
│   └── internal
│       ├── ProductRepository.java
│       └── ProductCatalogService.java
├── ordering
│   ├── OrderManagement.java
│   ├── OrderPlaced.java
│   └── internal
│       ├── OrderRepository.java
│       └── OrderService.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       └── StockReservationService.java
├── payment
│   └── internal
│       └── PaymentService.java
└── notification
    └── internal
        └── NotificationService.java
```

Here, `catalog`, `ordering`, `inventory`, `payment`, and `notification` are five modules. Sub-packages such as `ordering.internal` are where the implementation details of the corresponding module are placed.

By default convention, the module's root package is the exposed part. Sub-packages are considered internal unless a sub-package is explicitly opened as a named interface. Consequently, a class located in `ordering.internal` does not become an API just because it is declared `public` in Java.

This helps readers distinguish two questions:

- **Business structure:** which module does this class belong to?
- **Architectural contract:** are other modules allowed to use this class or not?

Packages indicate location and ownership; Spring Modulith's module model helps express and verify usage boundaries.

## 3. Reading responsibilities through business ownership

To understand a module, look for the decisions that module is responsible for. In a retail system, a responsibility map can be drawn as follows:

| Module | Owned Responsibilities | Things It Should Not Own |
|---|---|---|
| `catalog` | Product information, SKUs, descriptions, and commercial product status | Order lifecycle, reserved stock quantities, payment status |
| `ordering` | Creating, confirming, and canceling orders, and order status | Calculating physical stock, calling payment gateways directly, sending emails |
| `inventory` | Sellable quantities, stock inflows/outflows, and stock reservation | Order state transition rules, email contents |
| `payment` | Payment requests, transaction results, and payment status | Deciding whether an order is shipped or canceled |
| `notification` | Notification templates, delivery channels, and sending status | Business decisions regarding orders, inventory, or payments |

These boundaries help determine where rules belong. For instance, the rule "do not allow canceling a shipped order" belongs to `ordering`, because it governs the order lifecycle. The rule "do not reserve more than sellable quantity" belongs to `inventory`, because this module owns inventory data and decisions.

Another module can ask the owning module to perform an operation or retrieve information via a public contract. However, it should not read database tables directly, call internal repositories, or directly mutate state owned by the other module. If multiple modules update the same business data, ownership becomes ambiguous and rules are easily enforced inconsistently.

### A module is not synonymous with a database table or aggregate

A module can contain multiple aggregates or multiple tables serving a single capability. Conversely, a business process can span multiple modules. For example, placing an order can coordinate `ordering`, `inventory`, and `payment`, yet that does not mean the modules must be merged into one large module.

What needs to be preserved is clear ownership: `ordering` decides order state; `inventory` decides reservation state; `payment` decides transaction state. The overall process coordinates those decisions through defined contracts.

## 4. Modules have APIs for other parts to use

A module must expose enough functionality for other modules to coordinate without knowing implementation details. For example, `ordering` can expose an API:

```java
package com.acme.shop.ordering;

public interface OrderManagement {

    OrderId placeOrder(PlaceOrderCommand command);

    OrderDetails findOrder(OrderId orderId);
}
```

`OrderManagement` expresses the capabilities provided by the `ordering` module. The implementation can reside in `ordering.internal`, which contains services, repositories, and supporting classes.

```text
ordering
├── OrderManagement.java       // Public API
├── OrderId.java               // Contract data type
├── PlaceOrderCommand.java     // Public request
├── OrderDetails.java          // Public result
└── internal
    ├── OrderService.java      // Business orchestration
    ├── OrderRepository.java   // Data access
    └── OrderEntity.java       // Persistence model
```

The public API should reflect business language and the operations genuinely needed. Do not expose repositories or entities just for the convenience of other modules. When the owning module changes how it stores data, a stable business contract helps minimize the impact on calling modules.

If a module needs to provide an additional group of interfaces from a sub-package, Spring Modulith supports named interfaces. This is a way to intentionally expose part of a module while keeping the remaining sub-packages internal.

## 5. Dependencies reflect how responsibilities collaborate

When one module uses the API of another module, the dependency needs a clear business rationale. For example, `ordering` may query `catalog` for product information when creating an order. `inventory` may receive order creation information to reserve stock. `notification` may react when a business action completes to send a notification.

The diagram below illustrates one possible organization; it does not prescribe that every retail system must have these exact modules or relationships.

```mermaid
flowchart LR
    C[catalog] --> O[ordering]
    O -->|publishes OrderPlaced| I[inventory]
    O -->|requests payment| P[payment]
    O -->|status updates| N[notification]
    I -->|reservation result| O
    P -->|transaction result| O
```

A business diagram may depict coordination flows in both directions. When translating them into source code dependencies, examine which data types and APIs are referenced. For example, a listener in `inventory` referencing an event type exposed by `ordering` still creates a source code dependency on that contract.

A well-designed module has just enough dependencies to fulfill its responsibilities. If it has to access many other modules for almost every operation, responsibilities may have been split improperly, or part of the business logic may be in the wrong place.

### Avoid splitting modules by technical layer

A structure like the following typically fails to express business ownership clearly:

```text
com.acme.shop
├── controller
├── service
├── repository
└── entity
```

In this split, order, product, and payment features are scattered across all packages. When modifying one use case, a developer has to traverse many shared layers; layers also easily develop cross-dependencies on one another.

In a modular monolith, group by business capability first, then organize technical layers inside each module:

```text
com.acme.shop
├── ordering
│   ├── OrderManagement.java
│   └── internal
│       ├── web
│       ├── application
│       └── persistence
├── catalog
│   ├── CatalogManagement.java
│   └── internal
│       ├── web
│       ├── application
│       └── persistence
└── payment
    └── internal
        ├── application
        └── persistence
```

The sub-package names are only examples of internal organization. The core point is that all behavior and data belonging to one business responsibility can be found within the same module.

## 6. When should modules be split or merged?

Module boundaries are a design decision that can be adjusted as domain understanding grows. Do not split a module merely because a package has many classes, nor merge them merely to reduce package count.

**Signs to split:**

- A module owns two groups of business rules that are loosely related and frequently change independently.
- A part of a module has its own data, lifecycle, and API, and many other features need to use it.
- Every change to one capability tends to require edits across unrelated parts of the same module.
- A contract can be defined between the two parts without exposing implementation details.

**Signs to merge:**

- Two modules always have to change together to implement a single business rule.
- The boundary between them makes no sense to domain experts.
- They constantly call back and forth or need access to each other's internal data to complete one operation.
- The contract between them is merely an artificial pass-through layer that creates no clear ownership.

Before splitting, define the new responsibility, owned data, API to expose, and dependency direction. Before merging, check whether the two parts truly serve one capability or are only coupled because the current design is suboptimal.

## 7. Describing a module with a responsibility card

When starting to design or review a module, you can record the following information. This record helps the team align on understanding before debating specific packages or classes.

| Item | Question to Answer | Example for `ordering` |
|---|---|---|
| Purpose | What capability does the module exist to provide? | Managing the order lifecycle |
| Owned Decisions | Which business rules belong to the module? | When is an order created, confirmed, or canceled? |
| Owned Data | Which state is the module responsible for maintaining? | Orders, order lines, and order status |
| Public API | Which operations or information does the module provide? | Placing orders and looking up orders |
| Published Contracts | Which business outcomes does the module announce? | An order has been created or canceled |
| Dependencies | Which capabilities does the module need to collaborate with? | Catalog, inventory, and payment |
| Internal Parts | Which details must remain internal? | Repositories, entities, and implementation services |

There is no need to write a lengthy document for every module. It only needs to be clear enough for readers to know what the module is responsible for, where the source of decisions lies, and how other parts are permitted to collaborate.

## 8. Verifying the module model with Spring Modulith

Spring Modulith provides `ApplicationModules` to build the module model from the application's startup class. We can iterate over the detected modules and verify boundaries:

```java
import com.acme.shop.ShopApplication;
import org.springframework.modulith.core.ApplicationModules;

class ModuleModelInspection {

    void inspect() {
        var modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
        modules.verify();
    }
}
```

`ApplicationModules.of(...)` builds the model from the application's root package. Iterating over the model lets you observe the modules that Spring Modulith recognizes; `verify()` checks structural and dependency rules against that model, such as internal package access or dependency cycles between modules.

Dependency restrictions can be declared on a module's `package-info.java`. For example, if `ordering` is only allowed to depend directly on `catalog`, the rule can be expressed as follows:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog"
)
package com.acme.shop.ordering;
```

This declaration clarifies accepted relationships in the module model. When source code introduces a dependency outside the allowed list, architectural verification can detect the issue for the team to review.

Verifying the module model cannot determine on its own whether business boundaries are correct. A package structure can easily pass technical checks while still dividing responsibilities poorly. Therefore, combine automated checks with reviewing whether module names, owned data, business rules, and public contracts accurately reflect how the business operates.

## 9. Checklist for reading a module in the codebase

When opening a new Spring Modulith module or reviewing an existing one, ask yourself:

1. Does the module name express an understandable business capability?
2. Which decisions and rules is the module responsible for?
3. Which data is the source of truth owned by this module?
4. Does the public API accurately express the capabilities the module provides?
5. Which classes are internal details, and are any other modules accessing them?
6. Do dependencies have a clear business rationale and sensible direction?
7. Is the module mixing responsibilities that typically change independently?
8. Does `ApplicationModules.verify()` validate the defined dependency rules?

When reading an application through these questions, we can view the system as a collection of collaborating business capabilities. Each module owns a clear slice of work and data; other modules coordinate through public contracts. That is the foundation for keeping a modular monolith understandable and verifiable as the number of features grows.

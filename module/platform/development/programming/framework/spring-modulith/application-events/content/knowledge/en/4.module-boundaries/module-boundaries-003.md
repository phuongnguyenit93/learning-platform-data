# Allowed Dependencies in Spring Modulith

## 1. What problem do allowed dependencies solve?

In a Spring Boot application running as a **modular monolith**, business modules are still compiled and run within the same application. If a class in the `inventory` module imports `orders.internal.OrderRepository`, Java may compile successfully when that class is `public`; however, the inventory module now knows internal persistence details of the orders module. Changing the repository at that point can trigger unnecessary changes in inventory.

**Allowed dependencies** are rules that specify **which modules or which exposed APIs of other modules the current module is permitted to depend on**. Spring Modulith provides the `@ApplicationModule(allowedDependencies = ...)` attribute along with architectural verification to protect this boundary.

Consider an e-commerce system containing:

- `orders`: creates orders, manages order status, and publishes the `OrderPlaced` event.
- `inventory`: reserves stock, releases stock, and maintains stock levels.
- `billing`: creates payment requests and manages payment collection status.

After an order is created, both inventory and billing can react to `OrderPlaced`. The `orders` module does not need to import `InventoryService` or `BillingService` if the other two modules register listeners for the exposed event contract. What needs to be constrained is which **source code** each module is allowed to use from other modules.

Within the scope of `SPRING_MODULITH_APPLICATION_EVENTS`, allowed dependencies reduce coupling and protect business boundaries. Publishers, listeners, post-commit processing, the Event Publication Registry, retries, testing, and event delivery observability are the subsequent mechanisms that ensure inter-module communication works correctly and reliably.

> Allowed dependencies govern **the application's dependency architecture**. They are not runtime security authorization, nor do they turn packages into microservices or isolate databases.

## 2. Distinguishing Java packages, module APIs, and allowed dependencies

Spring Modulith typically detects **application modules** from direct sub-packages under the Spring Boot application's root package. For example:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── Orders.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal
│       ├── OrderService.java
│       └── OrderRepository.java
├── inventory
│   ├── package-info.java
│   └── internal
│       └── OrderPlacedListener.java
└── billing
    └── internal
        └── BillingService.java
```

The three application modules are `orders`, `inventory`, and `billing`. The `orders.events` and `orders.internal` packages belong to the `orders` module; they are not separate modules.

If a type in `inventory` references a type in `orders`—for example via an import, constructor, parameter, or field—there is a **dependency from inventory to orders**. Whether that dependency is valid must be evaluated through multiple rule layers:

| Control layer | Question | Example |
| --- | --- | --- |
| Java visibility | Can the type be referenced under Java rules? | A `public` class can be imported from another package |
| Application module API | Is the type part of the API exposed by the owning module? | `orders.Orders` is exposed; `orders.internal.OrderRepository` is internal |
| Allowed dependency | Is the consuming module permitted to reference that API of the providing module? | `inventory` is only allowed to use `orders::events` |

A `public` class is not automatically part of the Spring Modulith API when it lives inside an internal sub-package. Conversely, merely adding `orders` to the allowed list does not turn `orders.internal` into part of the API.

## 3. How to write allowedDependencies

Spring Modulith uses the `org.springframework.modulith.ApplicationModule` annotation to declare metadata for an application module. The `allowedDependencies` attribute restricts dependencies **outgoing from the declaring module**. Typically the annotation is placed in `package-info.java` in the root package of the consuming module.

### 3.1. Restricting by module name

For example, `inventory` is permitted to use the API of `catalog`:

```java
// inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.example.shop.inventory;
```

The value `catalog` is the **application module** name in the model, not a class name or display name. This rule permits dependencies on the APIs exposed by `catalog`, while disallowing direct access to internal types of `catalog`.

### 3.2. Restricting to a named interface

If `orders` exposes a contract group named `events`, `inventory` can allow only that group:

```java
// inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.inventory;
```

In `orders::events`:

- `orders` is the providing module name.
- `events` is the **named interface** name exposed by that module.
- The `::` separator splits the module name and interface name. This is an architectural identifier, **not Java package syntax**.

The rule is placed on `inventory` because **inventory is the side creating the dependency**. Putting the same annotation on `orders` would constrain outgoing dependencies from `orders`, not grant reverse access to the inventory module.

### 3.3. Multiple allowed dependencies

An array can be declared when a module requires multiple contracts:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "orders::events",
        "catalog"
    }
)
package com.example.shop.inventory;
```

Here, inventory is permitted to reference the exposed event group of `orders` and the exposed API of `catalog`. General rules on module internals and dependency cycles continue to be checked.

### 3.4. Omitting vs. forbidding everything

By default, if a module **does not declare** `allowedDependencies`, Spring Modulith does not restrict target modules via this allowlist. Access to internal APIs and cyclic dependencies are still verified under general architectural rules.

Do not use `allowedDependencies = {}` expecting it to forbid all dependencies on other modules: an empty array corresponds to **not enforcing restrictions through this list**. To keep a module completely independent, design boundaries appropriately and add extra verification rules if required by project policy.

## 4. Creating a named interface to expose events

Under default module detection, types directly in the root package `orders` belong to the module API, whereas types in `orders.events` are internal unless explicitly exposed. Therefore, if `inventory` needs to import `OrderPlaced` from `orders.events`, first declare a named interface:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

Define the event contract:

```java
// orders/events/OrderPlaced.java
package com.example.shop.orders.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

The `@NamedInterface("events")` annotation exposes the types in this package as a named interface called `events`. `orders::events` then becomes a dependency target that the inventory module can declare via `allowedDependencies`.

This separates the regions of the orders module:

| Type | Role | `inventory` with `orders::events` |
| --- | --- | --- |
| `orders.events.OrderPlaced` | Event contract inside named interface `events` | Can be referenced |
| `orders.Orders` | Public API in root package `orders` | Not included in the allowed named interface |
| `orders.internal.OrderService` | Business implementation | Must not be referenced |
| `orders.internal.OrderRepository` | Persistence detail | Must not be referenced |

```mermaid
flowchart LR
    I["inventory"] -->|"Allowed: orders::events"| E["orders.events / OrderPlaced"]
    I -.->|"Outside allowed list"| A["orders / Orders API"]
    I -.->|"Forbidden internal access"| R["orders.internal / OrderRepository"]
```

**Note:** `@NamedInterface` only defines architectural API scope. It does not register event listeners, configure event dispatch mechanisms, or guarantee post-commit event delivery.

## 5. Application example: listening to events with valid boundaries

Suppose the `orders` module has a service that creates an order and publishes `OrderPlaced` via `ApplicationEventPublisher`:

```java
// Method snippet in orders.internal.OrderService
@Transactional
public void placeOrder(UUID orderId) {
    // Internal repository has persisted the order within this transaction.
    events.publishEvent(new OrderPlaced(orderId));
}
```

Here `events` is an `ApplicationEventPublisher` injected into the service, and `OrderPlaced` is a record in `orders.events`. The snippet focuses on the ordering of data persistence and event publishing; a production application must include a real repository and input validation rules.

The `inventory` module declares `allowedDependencies = "orders::events"` as in Section 3.2, and defines a listener:

```java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Inventory runs its own business logic with event.orderId().
        // Do not access internal repositories or services of orders.
    }
}
```

The static dependency in this code is **`inventory → orders::events`** because the listener imports the `OrderPlaced` type. The `orders` module does not need to import inventory's `OrderPlacedListener`. Even though Spring delivers the event to the listener at runtime, that creates no source code dependency from `orders` to `inventory`.

`@ApplicationModuleListener` supports listeners with **post-commit, asynchronous, and isolated-transaction** execution semantics when the transaction environment is configured properly. By contrast, `ApplicationEventPublisher.publishEvent(...)` itself does not guarantee all listeners run after commit; a regular `@EventListener` is invoked synchronously by default. Allowed dependencies do not control these transaction or execution scheduling mechanisms.

### 5.1. Invalid case: importing an internal class

```java
package com.example.shop.inventory.internal;

import com.example.shop.orders.internal.OrderRepository;

class InventoryCoordinator {
    private final OrderRepository orders; // Violates module API

    InventoryCoordinator(OrderRepository orders) {
        this.orders = orders;
    }
}
```

Suppose `OrderRepository` is a `public` class so Java permits the import. The dependency is still invalid because the repository resides in `orders.internal`, not in the API exposed by the orders module. Even changing `allowedDependencies` to `"orders"` **does not legalize** accessing an internal class.

### 5.2. Invalid case: using a public API outside the allowed list

```java
package com.example.shop.inventory.internal;

import com.example.shop.orders.Orders;

class InventoryCoordinator {
    private final Orders orders; // Outside allowedDependencies

    InventoryCoordinator(Orders orders) {
        this.orders = orders;
    }
}
```

Suppose `Orders` is an interface residing directly in the root `orders` package, meaning it belongs to the module's public API. When `inventory` only declares `orders::events`, depending on `Orders` is still **disallowed** because it falls outside the specified named interface scope.

This is the distinction between **a class that is exposed** and **a class that a consuming module is permitted to reference**.

## 6. Using ApplicationModules.verify() for verification

Declaring restrictions should go hand in hand with automated architectural tests. Spring Modulith provides `ApplicationModules` to construct the module model and `verify()` to check dependency rules.

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifyModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

With `inventory` configured to allow only `orders::events`:

| Dependency originating from `inventory` | Expected outcome |
| --- | --- |
| Imports `orders.events.OrderPlaced` with `events` exposed | Valid |
| Imports `orders.internal.OrderRepository` | Internal API violation |
| Imports `orders.Orders` | Outside allowed API group |
| Imports `billing.internal.BillingService` | Internal API violation and outside allowed list |
| Uses `java.util.UUID` | Not a dependency between two application modules |

When `verify()` detects a violation, inspect the source module, target module, referenced type, and declared restriction. Fix the module responsibility or exposed API properly. Do not resolve it by adding every module to `allowedDependencies` just to make the test turn green.

**Important distinction:** The Java compiler can accept a `public` import that is architecturally invalid. Checking dependencies is the job of the Spring Modulith test, so the test should run regularly in CI. `verify()` does not test business logic, transactions, or guarantee that listeners execute successfully.

## 7. Allowed dependencies do not resolve dependency cycles

Suppose `orders` calls an API of `inventory` to check stock, while `inventory` imports the `OrderPlaced` event from `orders::events`. The two dependency directions can form a cycle:

```mermaid
flowchart LR
    O["orders"] -->|"Calls inventory API"| I["inventory"]
    I -->|"Uses orders::events"| O
```

Even when both sides declare each other as allowed dependencies, a **module dependency cycle** remains an architectural problem to solve; allowed dependencies must not be treated as an exemption from cycle checks.

Several design options can be considered depending on business requirements:

1. Keep the dependency unidirectional when only one side genuinely needs to use the other's API.
2. Publish a business event so the receiver reacts independently, if the workflow allows post-commit processing and eventual consistency.
3. Extract a stable contract into a module with clear ownership if multiple modules need to share knowledge, avoiding arbitrary shared packages.
4. Place orchestration in the module that truly owns the workflow if steps must exchange results synchronously.

Choosing between a synchronous API and an event must consider when the business decision is made. If the user can only confirm an order after knowing stock is available, design the confirmation mechanism appropriately; a post-commit listener cannot roll back an already-committed transaction.

## 8. Placing allowed dependencies in the reliable event delivery picture

Allowed dependencies enable `inventory` to receive `OrderPlaced` via a public contract, yet they **do not guarantee** stock reservation work always completes. For example, `orders` has committed the order-creation transaction while the inventory listener fails with a database connection error.

For eligible transactional event listeners, Spring Modulith provides the **Event Publication Registry** to track publications when the application integrates an appropriate storage mechanism. The registry makes it possible to identify incomplete publications as the foundation for a reprocessing policy. Automatic retry mechanisms, republication schedules, and monitoring depend on the Spring Modulith version and specific operational configuration; do not assume merely adding `@ApplicationModuleListener` is enough.

Listeners need to be **idempotent**: if the `OrderPlaced(orderId)` event is processed again, stock reservation must not happen twice. You can use `orderId` as a business key, a unique constraint, or a table recording processed events. Metrics to observe include pending publication counts, post-commit processing latency, retry counts, and failure rates.

Three verification groups complement each other:

- **Architectural:** `ApplicationModules.verify()` verifies boundaries and `allowedDependencies` lists.
- **Behavioral:** tests publishers, listeners, and business data after receiving events.
- **Reliability:** tests rollbacks, listener failures, publication tracking, reprocessing, and deduplication.

## 9. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Once `allowedDependencies` is declared, the compiler forbids wrong imports." | Architectural tests must be run to detect violating dependencies |
| "`orders::events` is a folder path." | It is the `module::namedInterface` syntax |
| "Adding `orders` allows accessing all `orders.internal` classes." | Only exposed APIs of the module are valid |
| "`allowedDependencies = {}` means no dependencies on anyone are allowed." | An empty array imposes no allowlist restrictions across modules |
| "The publisher must depend on every listener module." | The publisher only emits events; consumers import the event contract |
| "Allowed dependencies automatically provide post-commit retries." | Retries and publication management are separate operational mechanisms |

## 10. Practical checklist

When adding communication between two application modules:

1. Clearly identify **which module uses the API** of which module, in the direction `consuming module → providing module`.
2. Pick the right contract granularity: root API if direct business calls are needed; a narrow named interface if only an event group or specific API slice is needed.
3. Expose valid contracts via root package placement or `@NamedInterface`. Place internal implementations and repositories in separate sub-packages.
4. Declare `@ApplicationModule(allowedDependencies = ...)` in `package-info.java` of the **consuming module**, using exact module and named interface names.
5. Run `ApplicationModules.verify()` and resolve invalid dependencies, internal imports, or dependency cycles.
6. When using application events, test transactions, post-commit timing, listener failures, retries, and idempotency according to system requirements.

**Exercise:** The `inventory` module declares `allowedDependencies = "orders::events"`. Predict whether `verify()` will accept or reject these four imports: `orders.events.OrderPlaced`, `orders.Orders`, `orders.internal.OrderRepository`, and `java.time.Instant`. Explain using two independent questions: *is the type exposed as a module API?* and *is the consuming module allowed to depend on that API?*

**Takeaway:** `allowedDependencies` turns the decision "which contracts of other modules is this module allowed to know" into a verifiable architectural rule. It protects boundaries for loosely coupled communication using application events; post-commit semantics, the Event Publication Registry, retries, testing, and observability must still be engineered to make event processing reliable.

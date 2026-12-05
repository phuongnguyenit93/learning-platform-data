# Which Module Publishes an ApplicationEvent?

## 1. Direct Answer

In a Spring Modulith application, **the module that publishes an event is the module containing the business code that actually calls `ApplicationEventPublisher.publishEvent(...)`**. To identify that module, locate the `publishEvent` call site and match the caller class's package against the module boundaries detected by Spring Modulith.

A common source of confusion is that there are **three independent roles**:

| Role | How to identify | Example |
| --- | --- | --- |
| **Publishing module (publisher)** | The module containing the component that calls `publishEvent(...)` | `order` publishes `OrderCompleted` |
| **Event-type owning module** | The module containing the class/record that defines the event payload | `order` exposes `order.events.OrderCompleted` |
| **Receiving module (subscriber/listener)** | The module containing an `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener` method | `inventory` handles `OrderCompleted` |

These three roles can reside in different modules. **Neither the event class name nor `ApplicationEvent.getSource()` is reliable proof of which module published the event**. `getSource()` only reflects the object passed when constructing an `ApplicationEvent`; it is not metadata automatically attached by Spring Modulith to indicate the source module.

Within the **SPRING_MODULITH_VERIFICATION_TESTING** module, this question is the first step toward verifying architectural boundaries, inter-module dependency rules, and event flows, and then integrating those tests into CI quality gates.

### Practical Objectives

After this lesson, you can:

1. Identify the module that publishes an application event by reading the code and package structure.
2. Distinguish between **publishing an event**, **defining an event type**, and **listening to an event**.
3. Design an event API so modules communicate without directly depending on each other's internal services.
4. Use `ApplicationModules.verify()` and `@ApplicationModuleTest` to verify both architectural boundaries and event-publishing behavior.
5. Recognize key considerations when testing events involving transactions, databases, and asynchronous listeners.

## 2. Does Spring ApplicationEventPublisher Belong to a Module?

`ApplicationEventPublisher` is a **Spring Framework** mechanism provided by Spring through the application context. A service in any module can inject the publisher and call `publishEvent(Object)`. Therefore:

- There is no default "central module" that owns every application event just because Spring manages the publisher.
- The published object **does not have to extend `ApplicationEvent`**. A plain Java record or POJO can also serve as an event.
- Spring dispatches events to matching listeners in the application context. Module boundaries are architectural rules modeled and verified by Spring Modulith; they do not turn each module into an isolated event bus.
- When code calls `publishEvent` through a custom abstraction written by the team, trace back to the business caller. A shared adapter class is only a technical forwarder and is not enough to determine which module initiated the business action.

Consider the following example:

~~~text
com.example.shop
├── ShopApplication.java
├── order
│   ├── OrderService.java
│   └── events
│       ├── package-info.java
│       └── OrderCompleted.java
└── inventory
    ├── package-info.java
    └── InventoryEventHandler.java
~~~

Assume `ShopApplication` is the application class located in `com.example.shop`. With the default module layout based on direct sub-packages, Spring Modulith detects `order` and `inventory` as two application modules. Under custom configurations, you must check how modules are declared rather than inferring them solely from directory names.

### 2.1. The order Module Defines the Event

File `order/events/OrderCompleted.java`:

~~~java
package com.example.shop.order.events;

public record OrderCompleted(String orderId) {}
~~~

`OrderCompleted` is an event describing that **an order has been completed**. Event names should express a business fact that has already happened, rather than instructing the receiving module to invoke a specific operation.

If the event type lives in the `order.events` sub-package and another module needs to import it, expose this package as a **named interface**. File `order/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.order.events;
~~~

This makes the event-containing package part of the intentionally published API of the `order` module. This is important because Spring Modulith treats sub-packages inside a module as internal implementation details by default and does not automatically expose all of them.

### 2.2. The order Module Publishes the Event

File `order/OrderService.java`:

~~~java
package com.example.shop.order;

import com.example.shop.order.events.OrderCompleted;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void completeOrder(String orderId) {
        // In a real application: validate state and persist order changes.
        events.publishEvent(new OrderCompleted(orderId));
    }
}
~~~

**Answer for the example:** `order` is the publishing module because `OrderService` belongs to the `com.example.shop.order` package and its `completeOrder` method calls `events.publishEvent(...)`. `ApplicationEventPublisher` is shared Spring infrastructure; it does not change the publishing source at the business level.

### 2.3. The inventory Module Listens to the Event

File `inventory/InventoryEventHandler.java`:

~~~java
package com.example.shop.inventory;

import com.example.shop.order.events.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryEventHandler {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // In a real application: update the corresponding inventory data.
        System.out.println("Order completed: " + event.orderId());
    }
}
~~~

`inventory` is the **receiving module**. It imports the `OrderCompleted` event type, without directly calling `OrderService.completeOrder(...)` and without needing access to the `order` module's internal repositories.

If you want to explicitly declare the allowed dependencies of the receiving module, you can place this in `inventory/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: events"
)
package com.example.shop.inventory;
~~~

Meaning: the `inventory` module is allowed to depend on the `events` named interface of `order`. If a developer accidentally imports another internal implementation class from `order`, architectural verification will detect the violation. This syntax assumes the module name detected by Spring Modulith is `order`; if custom module names are used, specify the exact declared name.

### 2.4. Execution Flow

~~~mermaid
sequenceDiagram
    participant Client as API / caller
    participant Order as order.OrderService
    participant Publisher as ApplicationEventPublisher
    participant Inventory as inventory.InventoryEventHandler

    Client->>Order: completeOrder("O-42")
    Order->>Order: Update order status
    Order->>Publisher: publishEvent(OrderCompleted("O-42"))
    Note over Publisher,Inventory: @ApplicationModuleListener runs after transaction commit
    Publisher-->>Inventory: OrderCompleted("O-42")
    Inventory->>Inventory: Process inventory data
~~~

Reading the diagram from left to right: the call originates from the API, the **publishing action** happens in `order`, Spring handles dispatching, and downstream processing belongs to `inventory`. For `@ApplicationModuleListener`, execution follows transactional and asynchronous listener semantics; the diagram illustrates causality rather than guaranteeing an exact completion time.

## 3. Process for Identifying the Publishing Module in a Real Project

When asked "Which module publishes this ApplicationEvent?", follow these steps in order:

**Step 1 — Find the publication points.** Search for `publishEvent(...)` calls or the final wrapper method calling the publisher. If the same event type is published in multiple places, it may have **multiple publishing modules**; inspect each call site. Do not draw conclusions merely by finding where the event class is declared.

**Step 2 — Identify the initiating business class.** Check the package of the service, aggregate, or component executing the call. If the call goes through a shared event dispatcher, check which service instructed the dispatcher to publish the event and clearly distinguish the business source from the infrastructure class executing the call.

**Step 3 — Map against application module boundaries.** With default module detection, the `com.example.shop.order` package and its sub-packages belong to the `order` module. If the system uses named interfaces, explicit module detection, or custom package configurations, rely on the application's `ApplicationModules` model to determine it accurately.

**Step 4 — Inspect the event type and listeners.** Identify which module owns the event type, whether it is exposed via an API, and which modules import the type to listen for it. This clarifies inter-module dependencies, but **does not replace** the call-site evidence from Step 1.

**Step 5 — Verify behavior.** Write a test that triggers the exact use case and asserts that the event was published. Architecture tests confirm valid dependencies; behavioral tests confirm that the code actually produces the event.

For example, if `com.example.shop.billing.InvoiceService` calls `publishEvent(new OrderCompleted(...))`, then **the publishing module at that call site is `billing`**, even though `OrderCompleted` is defined in `order.events`. When a listener in `inventory` receives an event and subsequently publishes `StockReserved`, that `StockReserved` publication originates from `inventory`.

## 4. Verifying Boundaries with ApplicationModules

Spring Modulith provides the `ApplicationModules` model to discover modules from the application and verify architectural dependency rules. A standalone test can look like this:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Calling `verify()` checks the architectural rules enforced by Spring Modulith, such as cyclic dependencies between modules, access to unexposed types, and declared dependency constraints. In the example, the dependency from `inventory` to `order.events` is valid when the named interface is exposed and included in `allowedDependencies`.

**Important limitation to understand:** `ApplicationModules.verify()` does not prove that a `completeOrder` command ran or that an event was published at runtime. Nor does it attach a source module to each `ApplicationEvent`. Therefore, boundary verification and event testing must complement each other.

## 5. Testing the Publishing Module with @ApplicationModuleTest

Place the test under the `order` module's package so `@ApplicationModuleTest` infers the target module from the test location:

~~~java
package com.example.shop.order;

import com.example.shop.order.events.OrderCompleted;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderEventTests {

    @Autowired
    OrderService orders;

    @Test
    void emitsOrderCompleted(PublishedEvents events) {
        orders.completeOrder("O-42");

        assertThat(events.ofType(OrderCompleted.class)
                .matching(OrderCompleted::orderId, "O-42"))
                .hasSize(1);
    }
}
~~~

In this example, the test verifies two things:

1. When the `OrderService.completeOrder("O-42")` use case runs, an `OrderCompleted` event is published.
2. The event payload has the matching `orderId`, avoiding a test that merely counts an unrelated event.

`PublishedEvents` is Spring Modulith's testing utility for observing events published during test execution. **The test does not deduce the source module from `PublishedEvents` alone**: invoking the use case belonging to `order`, combined with the `publishEvent` call-site evidence, is what establishes the source module. In a real system, prepare order data and assert the persisted state after calling the use case, rather than letting the example stub out the database write step.

If you need to verify a processing chain driven by asynchronous listeners, use Spring Modulith's `Scenario` API or condition-based waiting mechanisms. Avoid fixed-duration `Thread.sleep(...)` because results depend on CI runner speed.

### Testing Transactions and Data

The example uses `@Transactional` on `completeOrder`. You must distinguish between listener types:

| Listener type | Impact on tests |
| --- | --- |
| Standard `@EventListener` | Runs synchronously in the publishing thread by default; if invoked inside a transaction, it typically participates in the current transaction context. |
| `@TransactionalEventListener` with default `AFTER_COMMIT` phase | Runs after the transaction commits successfully; if there is no active transaction, the listener does not run by default unless fallback execution is configured. |
| `@ApplicationModuleListener` | Spring Modulith's convenience annotation for transactional, asynchronously processed listeners; requires testing both the commit and completion of processing. |

Therefore, a `@Transactional` test that rolls back at the end may **fail to trigger** an `AFTER_COMMIT` listener. To verify downstream effects, ensure the transaction actually commits, provide appropriate test data, and wait for asynchronous processing to complete. When verifying data in the receiving module, use integration tests tailored to the real database and transaction configuration.

If the application enables Spring Modulith's **Event Publication Registry** along with its corresponding storage infrastructure, you can also inspect the recording and completion of publications delivered to transactional listeners. The registry helps track event delivery to listeners, but **does not replace** identifying which module called `publishEvent`; persistence, retry, and completion mechanisms depend on the application configuration.

## 6. Integrating Verification into CI Quality Gates

For a learning module focused on verification/testing, an effective quality gate needs to cover both **architecture** and **behavior**:

| Check in CI | Purpose | Failure signal |
| --- | --- | --- |
| `ApplicationModules.of(...).verify()` | Prevent cyclic dependencies and unauthorized access to internal APIs | `inventory` directly imports an implementation class from `order` |
| `@ApplicationModuleTest` + `PublishedEvents` | Verify the source module's use case publishes the right event and payload | `completeOrder` is modified and forgets to call `publishEvent` |
| Integration test with listeners and database | Verify post-commit effects on real data | Event is published but the transaction rolls back or the listener fails to update data |

Run these tests through the project's standard test task in CI (such as `test` for Gradle or Maven). If any test fails, the pipeline must fail; this ensures changes to module dependencies or event flows are caught before integration.

### Common Misconceptions

- **"The event is in the order package, so order must be publishing it."** Not necessarily. A class in another module can still publish the same event type; check the call sites.
- **"The ApplicationEventPublisher bean is created by Spring, so the event belongs to Spring or infrastructure."** The publisher is the dispatch mechanism; the publishing source meaning depends on the use case calling it.
- **"A subscriber importing an event already violates module boundaries."** Depending on a public event type can be valid; design the API properly and verify it with `ApplicationModules`.
- **"Passing the architecture test means the event was published."** False: `verify()` only checks the dependency model. Behavioral tests are what confirm the event is published.
- **"Calling publishEvent means an after-commit listener runs immediately."** Incorrect. Execution timing depends on listener type, transaction state, async mechanisms, and configuration.
- **"ApplicationEvent automatically carries the publishing module's name."** No such source-module metadata exists by default. If runtime auditing is needed, the application must explicitly design source metadata, and that metadata must still be cross-checked against call sites during architectural verification.

## 7. Self-Check Exercise

Given three modules `catalog`, `checkout`, and `notification`:

~~~java
// com.example.shop.catalog.events.PriceChanged
public record PriceChanged(String sku, long newPrice) {}

// com.example.shop.checkout.CheckoutService
events.publishEvent(new PriceChanged("SKU-1", 120_000L));

// com.example.shop.notification.PriceChangeListener
@EventListener
void on(PriceChanged event) { /* send notification */ }
~~~

Answer the following: which module **publishes** the event in the snippet above; which module **owns the event type**; which module **receives** the event; and why does a test containing only `ApplicationModules.verify()` not prove that the notification was sent?

**Answer:** `checkout` publishes the event because `CheckoutService` contains the call site; `catalog` owns `PriceChanged`; `notification` receives it via `@EventListener`. The `verify()` test only confirms that dependency relationships are valid, while sending the notification is runtime behavior requiring a separate integration test. Additionally, you should check whether `PriceChanged` is already part of `catalog`'s exposed API, and whether having `checkout` directly publish a price-change event owned by `catalog` makes business sense.

## 8. Checklist When Investigating an Event

- [ ] Locate **every** `publishEvent` call site for the event type under investigation.
- [ ] Identify the package/module of the service or use case initiating each call.
- [ ] Distinguish the source module, the event-type owning module, and the listener modules.
- [ ] Check named interfaces / public APIs and `allowedDependencies` rules.
- [ ] Have an `ApplicationModules.verify()` test to prevent boundary violations.
- [ ] Have an `@ApplicationModuleTest` asserting that the event is published with the right payload.
- [ ] If the listener relies on transactions/async/database, verify post-commit behavior with an appropriate integration test.

**Key takeaway:** "Which module publishes an ApplicationEvent?" is a question about **where the publishing action occurs**. Start from the `publishEvent` call site, map it to an application module, and then use architectural tests and event tests to prove your conclusion.

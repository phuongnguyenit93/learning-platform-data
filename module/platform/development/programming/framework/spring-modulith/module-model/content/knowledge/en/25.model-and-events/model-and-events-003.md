# Event Listeners Create Dependencies Without Imports

In a modular monolith, the module publishing an event does not need to know which modules will listen for that event. Nevertheless, a module declaring an event listener still has a dependency relationship with the module owning the event contract. Spring Modulith specifically identifies this relationship as `DependencyType.EVENT_LISTENER`, even though the publisher neither injects nor imports any Spring bean from the consumer.

The dependency direction points from the listener module to the module publishing the event. The listener must reference the event type in its method signature, whereas the publisher does not need to reference the listener class or any service in the receiving module. This is the distinction between an event listener dependency and a component injection dependency.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, this pattern lets business modules coordinate without maintaining a fixed list of consumers inside the event-publishing module. `orders` simply publishes the `OrderCompleted` event; `inventory`, `billing`, or other modules can listen independently whenever needed.

## 1. From Direct Bean Calls to Event Publication

Suppose that after completing an order, the `orders` module needs to update inventory. Calling directly forces `orders` to inject a bean from `inventory`:

```java
@Service
class OrderManagement {

    private final InventoryManagement inventory;

    OrderManagement(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    void complete(Order order) {
        // Update order status.
        inventory.updateStockFor(order);
    }
}
```

This relationship creates an `orders → inventory` dependency of type `USES_COMPONENT`. Whenever additional behavior is needed after an order completes, `OrderManagement` must learn about the corresponding beans or be modified to invoke them. That causes the event-publishing module to accumulate orchestration responsibilities.

The direct call can be replaced with a domain event:

```java
@Service
class OrderManagement {

    private final ApplicationEventPublisher events;

    OrderManagement(ApplicationEventPublisher events) {
        this.events = events;
    }

    void complete(Order order) {
        // Transition order status and complete aggregate changes.
        events.publishEvent(new OrderCompleted(order.getId(), order.getSku()));
    }
}
```

`orders` uses only `ApplicationEventPublisher` and an event type owned by itself. It does not need to import `InventoryManagement`, `BillingManagement`, or any listener implementation. Interested modules register their listeners on their own.

## 2. Exposing the Event Contract from the Publishing Module

An event is a contract that other modules can consume. Place the event type in a package exposed by the publishing module. For example, use a named interface `events` inside the `orders` module:

```text
com.acme.shop.orders
├── OrderManagement.java
└── events
    ├── package-info.java
    └── OrderCompleted.java
```

`orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

`OrderCompleted.java`:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderCompleted(UUID orderId, String sku) {}
```

The event should carry the facts consumers need to process it, such as identifiers, timestamps, quantities, or confirmed values. Avoid passing entire JPA entities or aggregates currently managed by a persistence context. A concise, stable payload keeps consumers independent of the publishing module's internal structure.

`@NamedInterface("events")` exposes the event contract. It does not register an event listener and does not create a reverse dependency from `orders` to consumers.

## 3. Consumer Declares an Event Listener

The `inventory` module listens for `OrderCompleted`. The listener can live in an internal package of the receiving module:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.events.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderCompletedListener {

    private final InventoryManagement inventory;

    OrderCompletedListener(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        inventory.updateStockFor(event.sku());
    }
}
```

The listener imports the `OrderCompleted` event type to declare its parameter type, without importing or injecting any bean from the `orders` module. It calls only the internal service `InventoryManagement` belonging to `inventory` itself.

`@ApplicationModuleListener` is Spring Modulith's recommended way to integrate application modules via events. This annotation combines `@Async`, `@TransactionalEventListener`, and `@Transactional(propagation = REQUIRES_NEW)`. The listener executes after the event-publishing transaction completes successfully and runs in a separate transaction.

If synchronous execution on the same thread is required, Spring's `@EventListener` may be appropriate. If execution bound to transaction commit is needed with custom async/transaction settings, `@TransactionalEventListener` can be combined with the corresponding annotations. For typical cross-module communication, `@ApplicationModuleListener` provides clearer default semantics.

## 4. Dependency Is Created in the Direction from Listener to Publisher

In the example above, the `inventory` module depends on the `orders::events` event contract. The directed graph looks like this:

```mermaid
flowchart LR
    I[inventory<br/>listener] -->|EVENT_LISTENER| O[orders<br/>event publisher]
```

Read the edge as: `inventory` needs to know the event type published by `orders` in order to declare a listener. `orders` does not need to know `inventory` exists. If the `billing` module later listens for `OrderCompleted` as well, the graph gains another edge:

```mermaid
flowchart LR
    I[inventory] -->|EVENT_LISTENER| O[orders]
    B[billing] -->|EVENT_LISTENER| O
    N[notifications] -->|EVENT_LISTENER| O
```

The `orders` module still publishes the event only once. It needs no additional constructor dependencies or code edits when a new consumer is added.

This is an architectural-level dependency, not a component dependency. In Spring Modulith, `DependencyType.EVENT_LISTENER` describes a module depending on another module by declaring a listener for an event exposed by the target module. The target module does not need to be bootstrapped to run the source module, unlike a `USES_COMPONENT` dependency caused by bean injection.

## 5. Distinguishing EVENT_LISTENER from USES_COMPONENT

Two modules may interact via events or direct bean calls. Spring Modulith classifies these two dependency types separately:

| Dependency Type | How It Forms | Edge Direction | Must Target Module Be Bootstrapped to Run Source Module? |
|---|---|---|---|
| `EVENT_LISTENER` | A module declares a listener for an event exposed by another module | Listener module → publisher module | No |
| `USES_COMPONENT` | A Spring bean in this module injects a component/bean from another module | Consumer module → provider module | Yes |
| `DEFAULT` | General type reference between modules | Referencing module → module owning the type | Depends on reference kind and usage context |
| `ENTITY` | A module references an entity belonging to another module | Referencing module → module owning the entity | Not a component dependency |

For example, if `inventory` injects `OrderManagement` and also listens for `OrderCompleted`, it may have both `USES_COMPONENT` and `EVENT_LISTENER` dependencies on `orders`. This often indicates the module is using two integration styles in parallel; consider whether the direct bean call can be removed to reduce coupling.

## 6. Event Types Remain a Referenced Contract

The phrase "without imports" in this lesson's title should be understood accurately:

- The publishing module does not import the listener or any bean from the receiving module.
- The receiving module still needs to reference the event type in the listener signature; if the event is in another package, the Java source typically contains an `import` statement for the event type.
- Spring Modulith classifies that relationship as `EVENT_LISTENER`, not as an ordinary component dependency.

Thus, events do not remove all dependencies. They replace a dependency on a service implementation with a dependency on a stable event contract. If the event type is placed in an `internal` package of the publisher, consumers will violate module boundaries. Expose events via the root package or a `NamedInterface`.

## 7. Restricting Dependencies with allowedDependencies

If the `inventory` module declares an allowlist, permit only the named interface containing `orders`'s event contract in `inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
```

`orders::events` consists of the publishing module's logical identifier and the name of the named interface containing the event. The rule is declared on the consumer module (`inventory`), because the listener module is the side depending on the event contract.

If `inventory` needs another API from `orders`, expose that API and update the allowlist explicitly. Avoid opening an entire module solely so a consumer can import an event class placed in the wrong package.

## 8. Inspecting Event Dependencies with ApplicationModules

Build the model from the application class:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

Retrieve the event-receiving module and query dependencies of type `EVENT_LISTENER`:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.DependencyType;

ApplicationModule inventory = modules.getModuleByName("inventory")
    .orElseThrow();

inventory.getDirectDependencies(modules, DependencyType.EVENT_LISTENER)
    .uniqueModules()
    .forEach(module -> System.out.println(module.getIdentifier()));
```

The expected output includes the `orders` module, because `inventory` declares a listener for an event exposed by `orders`. You can retrieve the event types a module listens to:

```java
inventory.getEventsListenedTo(modules)
    .forEach(eventType -> System.out.println(eventType.getName()));
```

On the publishing module side, `getPublishedEvents()` returns the events published by the module:

```java
ApplicationModule orders = modules.getModuleByName("orders")
    .orElseThrow();

orders.getPublishedEvents().forEach(System.out::println);
```

These APIs help cross-check publishers, listeners, and the dependency graph when an event is not recognized as expected. `getDirectDependencies(..., EVENT_LISTENER)` filters to the exact edge type; omitting the filter may include dependencies from bean injections or other type references.

## 9. Verifying Dependencies and Cycles

Include module verification in tests:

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

`verify()` checks whether dependencies comply with API packages, `allowedDependencies`, and whether the module graph has any cycles. An event listener dependency is still an edge in the graph. For example, if `inventory` listens for events from `orders`, yet `orders` injects an internal bean of `inventory`, the graph can become:

```mermaid
flowchart LR
    I[inventory] -->|EVENT_LISTENER| O[orders]
    O -->|USES_COMPONENT| I
```

This is a cycle even though the two modules do not call each other using the same mechanism. Switching one call to an event does not automatically guarantee the graph is cycle-free; reverse dependencies must be removed if unnecessary.

## 10. Impact on Module Integration Tests

Because `EVENT_LISTENER` does not require the target module to be bootstrapped to run the source module, testing the listener module in isolation does not necessarily require instantiating all beans of the publishing module. The listener module only needs the event type on the compile/test classpath and its own internal dependencies.

This differs from `USES_COMPONENT`: if `inventory` injects a bean from `orders`, the `orders` module must be present or the bean must be mocked when bootstrapping tests in the corresponding mode. Event dependencies make the receiving module more independently testable and reduce the number of external-module beans that must be created.

In integration tests, behavior can be verified by publishing the event and asserting the state produced by the listener. For asynchronous event listeners, tests must wait or synchronize using appropriate test support; do not assume the listener has finished immediately after `publishEvent()` returns.

## 11. Transactions, Async Execution, and Event Reliability

Event publication in Spring is synchronous by default. When using `@EventListener`, the listener may run immediately on the publishing thread and within the same transaction depending on how it is invoked. This is simple, but it can prolong the publisher's transaction or cause it to fail due to secondary listener logic.

`@ApplicationModuleListener` uses an asynchronous transactional event listener and a separate transaction. It decouples listener execution from the initial transaction, but asynchronous execution introduces the need for error handling and recovery.

Spring Modulith provides the Event Publication Registry to record publications for transactional listeners within the originating transaction. When a listener completes successfully, the publication is marked completed; if the listener fails, the publication remains incomplete so it can be retried/resubmitted according to configuration. Spring Modulith documentation recommends combining the registry with `@ApplicationModuleListener` when publications must not be lost due to application or listener failures.

Distinguish between two concerns:

- `DependencyType.EVENT_LISTENER` describes the architectural relationship between modules.
- Event Publication Registry manages publication lifecycle at runtime to support failure detection and recovery.

Having an `EVENT_LISTENER` dependency does not automatically mean events are durably persisted or that listeners are guaranteed to succeed. Runtime reliability depends on transactions, the registry, the persistence implementation, and retry policies.

## 12. Process for Designing Cross-Module Event Integration

When a module needs to react to a business event published by another module, follow these steps:

1. **Identify a meaningful business occurrence.** Choose something that has happened, such as `OrderCompleted`, rather than emitting events for every technical change.
2. **Design a stable payload.** Include only the facts consumers need; prefer identifiers and value types over entities or internal objects.
3. **Expose the event contract.** Place the event in the root package or a named interface such as `orders::events`.
4. **Publish the event from the owning module.** Use `ApplicationEventPublisher` after completing the relevant business state change.
5. **Register the listener in the receiving module.** Use `@ApplicationModuleListener` for asynchronous, transactional integration by default.
6. **Declare the allowlist.** If the consumer uses `allowedDependencies`, allow only the publisher's event interface.
7. **Inspect the dependency type.** Use `getDirectDependencies(modules, DependencyType.EVENT_LISTENER)` and `getEventsListenedTo(modules)`.
8. **Run `ApplicationModules.verify()`.** Confirm the event contract is exposed, allowlists are valid, and no cycles are introduced.
9. **Test failure handling.** Test listener failures, retries, and the Event Publication Registry if the business flow requires high reliability.

## 13. Common Misconceptions

- **"Events eliminate all dependencies between two modules."** Incorrect. The listener module still depends on the publisher's event contract, and Spring Modulith records it as `EVENT_LISTENER`.
- **"The publisher must import the listener for events to be received."** The publisher only publishes the event; the Spring event infrastructure locates registered listeners. The publisher does not need to know the listener implementation.
- **"The listener does not need to import anything from the publisher."** The listener still references the event type in its method signature; what is eliminated is the dependency on the publisher's bean/service.
- **"`EVENT_LISTENER` is the same as `USES_COMPONENT`."** The two types have different dependency semantics and bootstrap requirements. The target of an event listener does not need to be bootstrapped to run the source module.
- **"Event types can live in an internal package."** Consumers must reference the event type, so events must be exposed via an API package or named interface.
- **"Adding `allowedDependencies` alone makes events work."** The allowlist only governs architecture checks; Spring still requires event publication and a registered listener bean.
- **"`@ApplicationModuleListener` runs synchronously inside the publisher transaction."** This annotation uses an async transactional event listener and a separate transaction; do not assume the listener completes before the publisher returns.
- **"Having an `EVENT_LISTENER` dependency means events are durably persisted."** The dependency graph is not the Event Publication Registry. Appropriate registry and persistence configuration is required if retry/recovery is needed.
- **"Using events makes dependency cycles impossible."** Listener edges still participate in the module graph; if a reverse dependency remains, a cycle will still appear.

## Conclusion

When one module declares a listener for an event published by another module, Spring Modulith creates a dependency of type `EVENT_LISTENER` from the listener module to the publisher module. The publisher does not need to import or inject beans from the consumer; the listener still references the public event type in its method signature. Use `@NamedInterface` to expose event contracts, `allowedDependencies` to constrain consumers, `@ApplicationModuleListener` for asynchronous integration in a separate transaction, and `ApplicationModules.verify()` alongside `getDirectDependencies(..., EVENT_LISTENER)` to inspect the dependency graph. Events reduce component coupling, but event contracts remain dependencies that must be managed and can participate in module cycles.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — DependencyType API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html)
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — ApplicationModuleListener API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html)

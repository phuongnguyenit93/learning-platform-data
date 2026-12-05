# Does Event Publication Create Cycles?

Publishing an application event from one module does not by itself create a dependency cycle with the receiving module. The publishing module only needs to know `ApplicationEventPublisher` and the event type it exposes; it does not need to inject beans from each listening module. The receiving module references that event type in its listener method, so Spring Modulith records a dependency directed from the listening module toward the module owning the event.

Cycles can still appear if two modules each listen to events published by the other. In that case, the dependency graph has edges in both directions. This lesson helps you accurately determine dependency direction, distinguish architectural cycles from runtime event processing loops, and use `ApplicationModules.verify()` for verification.

## 1. Event Publication Separates Publishers from Consumers

Suppose the `order` module completes an order. After updating the order status, it publishes the `OrderCompleted` event. The `inventory` module cares about this event to reserve or deduct stock. If it called `inventory.updateStockFor(order)` directly, the `order` module would have to know the `inventory` bean and depend directly on that module's contract.

When using events, the `order` module only needs to publish an event describing what happened:

```java
package com.acme.shop.order;

import java.util.UUID;

public record OrderCompleted(UUID orderId) {}
```

```java
package com.acme.shop.order.internal;

import com.acme.shop.order.OrderCompleted;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.UUID;

@Service
public class OrderManagement {

    private final ApplicationEventPublisher events;

    public OrderManagement(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void complete(UUID orderId) {
        // Update order status in the aggregate.
        events.publishEvent(new OrderCompleted(orderId));
    }
}
```

The `order` module does not reference `InventoryManagement`. It does not need to know how many listeners exist, which modules host them, or what future features might care about `OrderCompleted`.

## 2. Dependency Direction Created by Event Listeners

The `inventory` module declares a listener accepting `OrderCompleted`:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.order.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryManagement {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Reserve or update inventory for the completed order.
    }
}
```

The `OrderCompleted` type belongs to the API of the `order` module; the listener in `inventory` references that type. Thus, the module graph has a dependency from `inventory` to `order`, classified by Spring Modulith as `DependencyType.EVENT_LISTENER`.

```mermaid
flowchart LR
    O[order module] -->|Publishes OrderCompleted| E((OrderCompleted))
    I[inventory module] -->|EVENT_LISTENER dependency| O
```

The arrow from `inventory` to `order` in the dependency graph shows that the module declaring the listener requires the event type owned by `order`. It does not mean `order` calls a bean in `inventory`. Therefore, with a one-way event like the example above, there is only one dependency edge and no cycle is formed.

The event class must reside in the publishing module's API package or in an intentionally exposed named interface. Placing the event in an internal package of `order` causes `inventory` to reference an internal type and violate Spring Modulith's API access rules.

## 3. When Do Event Listeners Form a Cycle?

Suppose the `inventory` module also publishes a `StockReserved` event after reserving stock:

```java
package com.acme.shop.inventory;

import java.util.UUID;

public record StockReserved(UUID orderId) {}
```

And the `order` module declares a listener for that event:

```java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.StockReserved;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderInventoryListener {

    @ApplicationModuleListener
    void on(StockReserved event) {
        // Record stock reservation result for the order.
    }
}
```

Now there are two listener dependencies:

- `inventory` depends on `order` because `inventory`'s listener accepts `OrderCompleted`.
- `order` depends on `inventory` because `order`'s listener accepts `StockReserved`.

The graph becomes:

```mermaid
flowchart LR
    O[order module] -->|EVENT_LISTENER: StockReserved| I[inventory module]
    I -->|EVENT_LISTENER: OrderCompleted| O
```

This is a module-level cycle, even though the two modules communicate exclusively via events and do not inject each other's beans. Event publication eliminated direct service dependencies, yet the event types and listeners still express architectural relationships. Any dependency edge forming a path back to the originating module must be examined.

## 4. Distinguishing Architectural Cycles from Runtime Event Loops

The following two issues are related but not identical:

| Phenomenon | Nature | Example |
|---|---|---|
| Module dependency cycle | The dependency graph among modules has a closed loop | `order` listens to `inventory`'s event while `inventory` listens to `order`'s event. |
| Event processing loop | A chain of listeners repeatedly publishes events causing execution to return to the start | `OrderCompleted` causes `inventory` to publish `StockReserved`, a listener in `order` publishes `OrderUpdated`, and another listener publishes `OrderCompleted` again. |

An architectural cycle can be detected through structural analysis even when the listeners are never actually triggered in a single run. A runtime loop depends on data and execution logic; it can occur when modules share events or when a processing chain is misconfigured. An application can encounter one or both issues.

Running listeners asynchronously does not remove architectural dependencies. `@ApplicationModuleListener` is an asynchronous listener with its own transaction according to Spring Modulith's mechanism, yet the listener method still references another module's event type. Hence, the `EVENT_LISTENER` edge still exists in the module model.

## 5. How to Keep Event Flow One-Directional

When two modules are found listening to each other's events, review business ownership and workflow direction:

1. Identify which module owns the root occurrence. The event should describe a business occurrence that happened in that module, such as `OrderCompleted` belonging to `order`.
2. Let interested modules register listeners for that event. The publishing module does not need to know the subscriber list.
3. Avoid having a module publish an event and wait for another module to call back into it to finish the same synchronous operation. If a result is needed, consider modeling the next step as a command or an orchestration flow with a clear owner.
4. If multiple modules need to share a genuinely independent contract, consider placing that event type or contract in an appropriate foundational module. Do not dump all events into a `common` module merely to hide cyclic dependencies; a shared module should not contain business logic belonging to other modules.
5. If a business flow involves multiple steps and back-and-forth reactions, explicitly model a saga or process manager. Place orchestration responsibility in one place so business modules do not have cyclic dependencies on one another.

For example, `order` publishes `OrderCompleted`; `inventory`, `billing`, and `notification` can all listen. The dependency graph only has edges from the receiving modules to `order`:

```mermaid
flowchart TD
    I[inventory module] --> O[order module]
    B[billing module] --> O
    N[notification module] --> O
    O --> E((OrderCompleted))
```

The `order` module does not have to change when new subscribers are added. Consuming modules can implement their functionality independently, provided they depend only on the exposed event API.

## 6. Checking for Cycles with Spring Modulith

Spring Modulith analyzes module relationships, including dependencies declared by event listeners. Calling `verify()` checks that the module graph has no cycles while also verifying API access permissions and other dependency constraints:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void applicationModulesShouldNotContainCycles() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If `order` and `inventory` listen to each other's events, verification can report a cycle at the application module level. Read the edges and referenced types in the violation message to identify which listener creates the reverse dependency, then adjust event ownership or the business flow.

When you want to retrieve the list of violations to format into a report, you can use `detectViolations()`:

```java
var violations = ApplicationModules.of(ShopApplication.class)
        .detectViolations();

violations.throwIfPresent();
```

`verify()` fits typical architecture tests and throws an exception when violations exist. `detectViolations()` returns the violation set so the team can filter or present additional context before deciding to fail the test.

## 7. Event Publication Registry Solves a Different Problem

Spring Modulith provides the Event Publication Registry to record event publications for transactional listeners and mark publications completed once listeners succeed. This mechanism supports observability and recovery of incomplete publications according to application configuration.

The registry handles event delivery lifecycle. It does not alter the dependency direction created by event types and listeners, nor does it make a cyclic module graph valid. An application needs both layers of control: architectural verification to keep the module graph sound, and publication management to reliably handle listeners at runtime.

In addition, event publication in Spring is synchronous by default if a listener is not configured asynchronously. Using `@TransactionalEventListener` or `@ApplicationModuleListener` affects event processing timing and transactions. Choose according to consistency and latency requirements; do not treat async as a fix for architectural cycles.

## 8. Self-Assessment

A `payment` module publishes `PaymentCaptured`. The `order` module listens to this event to update order status. The `notification` module also listens to send an email. Both receiving modules depend only on the event API of `payment`; `payment` does not need to know they exist. The graph has two edges `order → payment` and `notification → payment`, so there is no cycle unless another reverse dependency appears.

If `payment` also declares a listener for `OrderCompleted` from `order`, the graph gains an edge `payment → order`. Combined with `order → payment`, this is a cycle and `ApplicationModules.verify()` can detect it. You should review business boundaries or extract orchestration responsibilities so the event flow does not create bidirectional dependencies.

## References

- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Javadoc – DependencyType](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html)
- [Spring Modulith Javadoc – ApplicationModuleDependency](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependency.html)

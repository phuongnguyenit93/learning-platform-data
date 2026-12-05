# Routing by module

In a Spring Modulith application, application events allow modules to publish business information without knowing where consuming modules are located or how they are implemented. The publishing module announces a clearly meaningful event type; interested modules register listeners for that type. Spring handles dispatching to matching listeners inside the application context, while Spring Modulith helps enforce dependency boundaries between modules.

Routing by module therefore starts with the event contract and listener placement. An event published from the orders module can be consumed simultaneously by the inventory module and the notifications module. The orders module does not need to import those listeners or call each module directly. If only one module needs to receive a piece of information, design the contract and consumer to match that intent; do not turn module names into arbitrary routing strings embedded in payloads.

## Objectives

After reading this guide, you will be able to:

- Place event contracts in the publishing module's API.
- Register listeners in consuming modules and let Spring dispatch by event type.
- Control dependencies between producers and consumers using module APIs or named interfaces.
- Understand fan-out when multiple modules listen to the same event.
- Choose between broadcast business events and explicitly targeted calls.
- Combine routing with transactions, the Event Publication Registry, testing, and observability.

## 1. How does event routing work?

When a bean calls `ApplicationEventPublisher.publishEvent(event)`, the event is emitted within the Spring application context. Spring locates listeners capable of accepting that event type and invokes them according to the configured listener mechanism. Spring Modulith does not require the producer to pass a module name into `publishEvent`.

This produces a type-based routing model:

1. The module owning the business capability defines the event contract.
2. The producer publishes an instance of the event contract.
3. Consuming modules register listeners for that event type.
4. Spring dispatches the event to matching listeners.
5. The Event Publication Registry can track publications individually per managed listener.

| Component | Responsibility |
|---|---|
| Producer module | Expresses that a business event has occurred |
| Event contract | Describes the data consumers need in order to react |
| Consumer module | Registers listeners and performs actions within its own module responsibility |
| Spring application context | Dispatches events to listeners matching the type |
| Spring Modulith | Enforces module boundaries and supports tracking listener publications |

For example, after an order is confirmed, the orders module emits `OrderConfirmed`. The inventory module can reserve stock, the notifications module can send an email, and the analytics module can update metrics. The producer simply publishes one event; it does not need to know how many consumers are subscribed.

## 2. Placing event contracts at the module boundary

Place event contracts in a package owned and intentionally exposed by the module. Example structure:

```text
com.example.shop
├── orders
│   ├── OrderApplicationService.java
│   └── events
│       ├── package-info.java
│       └── OrderConfirmed.java
├── inventory
│   └── OnOrderConfirmed.java
└── notifications
    └── OnOrderConfirmed.java
```

In Spring Modulith, direct sub-packages of the application base package can be recognized as application modules. The `orders` package is the module owning the event. The `orders.events` package can be exposed as a named interface so other modules depend specifically on the event contract rather than the entire implementation of the orders module.

Example `package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

Event contracts should be immutable and include only the data consumers need:

```java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
    UUID orderId,
    Instant occurredAt
) {}
```

The event above represents a fact that occurred: the order was confirmed. It does not contain JPA entities, repositories, services, or references to internal objects of the orders module. Consumers depend only on the public event type and primitive/basic types in the contract.

A named interface makes explicit which slice of its API a module permits other modules to use. If an event contract is placed directly in the module's root package, that package is typically the default public API; a named interface is useful when separating an API group such as `events`, `spi`, or `api` inside a sub-package.

## 3. Producers only publish their own events

The orders module publishes the event after confirming the order succeeds. The example below assumes the method runs inside a transaction:

```java
package com.example.shop.orders;

import java.time.Clock;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.orders.events.OrderConfirmed;

@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    void confirm(OrderId orderId) {
        Order order = orders.getRequired(orderId);
        order.confirm();
        orders.save(order);

        events.publishEvent(new OrderConfirmed(
            order.id().value(), clock.instant()
        ));
    }
}
```

The producer depends only on `ApplicationEventPublisher` and its own module's event contract. It does not import `OnOrderConfirmed` from the inventory module or the notifications module. When a new consumer is added, the producer does not need code changes just to invoke that consumer.

Publish the event after business state has been updated inside the transaction. For listeners that should run after commit, use an appropriate transactional listener mechanism so consumers do not observe data before the producer's transaction completes. Behavior on transaction rollback must be explicit: an event describing completed business work should not trigger consumer actions if the state change producing the event never committed.

## 4. Consumers register listeners in their own modules

The inventory module can register a listener for `OrderConfirmed`:

```java
package com.example.shop.inventory;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderConfirmed {

    private final InventoryReservationService reservations;

    OnOrderConfirmed(InventoryReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void reserveStock(OrderConfirmed event) {
        reservations.reserveFor(event.orderId());
    }
}
```

The notifications module can register another listener for the same event type:

```java
package com.example.shop.notifications;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderConfirmed {

    private final OrderNotificationService notifications;

    OnOrderConfirmed(OrderNotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void sendConfirmation(OrderConfirmed event) {
        notifications.sendOrderConfirmation(event.orderId());
    }
}
```

Both consumers have distinct responsibilities and do not call each other. The inventory module owns reserving stock; the notifications module owns sending notifications. If one module needs additional data to fulfill its responsibility, it can query the public API of the data-owning module or revise the event contract after assessing the impact on all consumers.

`@ApplicationModuleListener` is commonly used for module-scoped event handling with asynchronous semantics and a dedicated transaction as configured by Spring Modulith. When synchronous handling inside the publishing thread is required, choose a synchronous listener and accept that listener duration and errors can directly affect the producer. Choose the mechanism based on consistency and latency requirements of the business operation.

## 5. An event can be routed to multiple modules

When multiple listeners accept the same event type, Spring dispatches the event to each matching listener. This is fan-out. Each module decides its own action and may have different processing durations, transactions, and outcomes.

| Event | Consumer module | Action |
|---|---|---|
| `OrderConfirmed` | `inventory` | Reserve stock |
| `OrderConfirmed` | `notifications` | Send confirmation notification |
| `OrderConfirmed` | `analytics` | Update order metrics |

The producer does not need to wait for all consumers to finish when using asynchronous listeners. This reduces temporal coupling between modules, though it also means each consumer's state may complete at different times. If the business requires showing an order as complete only after inventory has successfully reserved stock, model an explicit state or orchestration workflow instead of assuming all listeners finished immediately after `publishEvent`.

Do not use a central listener to call every module directly. Doing so turns that listener into a coordinator coupled to the entire system, requiring edits in a shared choke point whenever a consumer is added. Let each module subscribe independently to the event contracts it cares about.

## 6. When should you route to a single module?

Application events are best suited for announcing a fact or information that one or more consumers may care about. Type-based listener dispatch is publish-subscribe in nature; producers do not pass a `moduleName` argument to tell Spring to send an event only to one specific module.

If a request has a single target, distinguish two situations:

- **Need to invoke another module's capability:** consider calling the module's public API. For example, the checkout module needs to ask the pricing module to compute the current price. This is a call with a clear return value and temporal dependency.
- **A business fact occurred and a specific module needs to react:** use an event contract with clear meaning, with the consumer owning that reaction. You can name and scope the contract specifically so only the intended module subscribes.

Avoid adding a `targetModule = "inventory"` field to every event and writing a custom generic router unless the application genuinely needs dynamic routing. Such routers invent a custom protocol that must handle invalid module names, missing consumers, access control, and testing. A dedicated event type or a module API call is usually much clearer.

Distinguish between events and commands. An event describes what has happened, such as `OrderConfirmed`. A command expresses what should be done, such as `ReserveStockForOrder`. Commands usually have a single handling owner and may require an acknowledgement or result. If using an event to convey a command, name and document its semantics explicitly so consumers do not mistake it for an already completed fact.

## 7. Keeping dependencies pointing the right way

When consumers import the producer's event contract, dependencies point from consumers toward the producer's public API. The producer does not depend on consumers. This is a controllable dependency direction inside a modular monolith.

```mermaid
flowchart LR
    O[orders module] -->|publishes| E[OrderConfirmed contract]
    E --> I[inventory module listener]
    E --> N[notifications module listener]
    E --> A[analytics module listener]
```

In source code, consuming modules should only import the exposed event types. Never import repositories, entities, or service implementations from the publishing module. If a consumer needs access to a producer capability, ask the producer to expose an explicit API instead of reaching into internal packages.

Spring Modulith can verify module structure and dependencies using `ApplicationModules`. A basic architectural test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test catches dependency violations against module rules, such as a consumer accessing an unexposed internal package. It does not replace testing listener behavior or verifying business workflow correctness.

## 8. Combining transactions and the Event Publication Registry

Routing determines which listeners receive an event; transactions determine when listeners are allowed to execute; the Event Publication Registry tracks publications per managed listener. These are three distinct facets of the same flow.

With after-commit listeners, the event is published inside the producer's transaction and consumers should only execute once that transaction commits successfully. If the transaction rolls back, consumer actions must not be treated as having occurred. With asynchronous listeners, each consumer can finish independently.

The Event Publication Registry tracks publications separately per listener. If `inventory` succeeds while `notifications` fails, the states of those two publications should not be collapsed into a single combined outcome. The registry identifies which listeners succeeded and which publications remain incomplete; when configured with persistent storage, this information supports recovery after application restarts.

Do not treat the producer calling `publishEvent` as proof that every consumer processed the event successfully. If the business needs to know whether a specific consumer finished, check publication status or model an explicit business state. Do not infer that state merely from the event having been published.

When a listener invokes an external service, a database transaction cannot roll back side effects already performed in the external system. Consumers need idempotency keys, reconciliation, or appropriate compensation mechanisms. If a publication is retried, the same event may be processed again; therefore, listener operations must be safe under repeated delivery.

## 9. Testing routing by module

Test both dependency structure and event dispatch behavior:

| Case | What to confirm |
|---|---|
| Producer publishes `OrderConfirmed` | Listeners registered for that exact event type are invoked |
| Adding a new consumer | Producer needs no imports or code changes to invoke the consumer |
| Consumer not subscribed to event | That module performs no related action |
| One event with multiple consumers | Each consumer executes its own responsibility |
| Producer transaction rolls back | After-commit listeners perform no business actions |
| One listener fails | That listener's publication is recorded as incomplete per registry configuration |
| One listener completes, another fails | Publication states are tracked independently |
| Consumer receives the same event again | Processing is idempotent with no duplicate side effects |
| Dependency accessing an internal package | `ApplicationModules.verify()` detects the violation |

In unit tests, you can call the listener directly with sample events to verify business rules. In integration tests, boot the application context or module context, publish events through `ApplicationEventPublisher`, and assert consumer behavior. For asynchronous listeners, use conditional waits or Awaitility to await outcomes; do not rely on fixed `Thread.sleep` calls.

If ordering across listeners must be verified, establish the business requirement first. Never rely on bean registration order or incidental listener order to orchestrate a workflow. If step B may only run after step A finishes, express that dependency with a follow-up event or an explicit stateful workflow.

## 10. Observing and handling errors per consumer

With module-based routing, one event can go to multiple consumers and each consumer has its own lifecycle. Logs and metrics must allow identifying which event was published, which module is processing it, and which publication failed.

Record the following:

- Event type and event ID or correlation ID.
- Target module or listener.
- Publish timestamp, processing start timestamp, and completion timestamp.
- Processing outcome, error category, and retry count if any.
- Age of incomplete publications and backlog count per listener.

Avoid using event ID or order ID as a metric label because cardinality can grow unboundedly. Use labels with bounded value sets such as module, listener, event type, and outcome; place specific identifiers in logs or traces. For fan-out, dashboards should break down completion and failure rates per consumer so you know which module is experiencing issues.

When a consumer fails, first determine whether the fault lies in event data, business rules, external dependencies, or infrastructure. Data errors typically require fixing or cleaning data; transient failures can undergo bounded retries; unrecoverable errors may require manual intervention or compensation. Never retry every exception indefinitely, as doing so can tie up consumer resources and prolong incomplete publications.

## 11. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Producer imports another module's listener | Producer knows consumer internals and creates reverse dependency | Publish only the event contract |
| Event contract sits in implementation package | Consumers are forced to depend on internal packages | Move contract to public API or named interface |
| A central listener calls every module | Coordinator becomes coupled to the entire system | Let each module register its own listener |
| Using events as synchronous-response commands | Producer does not know whether the command was accepted | Use a module API or a command model with an explicit result |
| Assuming all consumers finish simultaneously | Business state is misread under async execution | Track publications and state per consumer |
| Relying on incidental listener order | Workflows behave inconsistently across runs | Express ordering through a workflow or follow-up event |
| Non-idempotent consumer | Retries or redelivery produce duplicate side effects | Use event IDs/idempotency keys and record processed markers |
| Testing only the producer | Missing, misconfigured, or failing listeners go undetected | Test consumer modules and the application context too |

## 12. Route design workflow

```mermaid
flowchart TD
    A[Module owning the capability changes state] --> B{Do other modules need to know?}
    B -->|No| C[Do not publish cross-module event]
    B -->|Yes| D[Define public event contract]
    D --> E[Producer publishes event]
    E --> F[Spring finds listeners by event type]
    F --> G[Consumer module handles its own responsibility]
    G --> H[Registry tracks publication per listener]
    H --> I{Listener completed?}
    I -->|Yes| J[Mark publication completed]
    I -->|No| K[Observe, retry, or handle error]
```

When designing a route, start with the module that owns the event and the modules that genuinely need to react. Expose the event contract via the public API or a named interface, let each consumer register its own listener, and keep dependencies pointing toward the contract. Use fan-out when multiple modules need to know about the same event; use a module API or explicitly targeted command when requesting a specific capability and expecting a result. Combine transactions, the publication registry, idempotency, and per-listener observability so event flows operate reliably.

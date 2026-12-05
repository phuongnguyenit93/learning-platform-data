# Inverting Dependencies with Events or Ports

A cycle in the module graph usually appears when two modules need to call or reference each other. An effective fix is to re-examine the dependency direction: which module owns the contract, which module needs to use that contract, and is a direct call truly needed or is an event notification sufficient?

In Spring Modulith, two techniques are commonly used to clarify dependency direction. Events let a module emit notifications without knowing its listeners. Ports (interfaces declared by the module that owns the need) let a module invoke a capability through an abstraction while the implementation resides in an adapter module. Both techniques can help keep the module graph a DAG when contracts are placed in the right location and no reverse edges are introduced.

## 1. Starting from the Dependency Direction in the Module Graph

An edge `A → B` means source code in module `A` references a type or API belonging to module `B`. This is the architectural dependency direction; it can differ from the runtime call direction when the application runs.

Suppose `orders` needs information from `inventory` by calling a service directly:

```mermaid
flowchart LR
    orders[orders] --> inventory[inventory]
```

If `inventory` also references a business class in `orders`, the graph will contain a cycle:

```mermaid
flowchart LR
    orders[orders] <--> inventory[inventory]
```

Before changing code, identify which relationship is a one-way notification and which genuinely requires returning a result. Events fit when a module announces something that happened. Ports fit when a module needs to invoke a capability and receive a result while keeping ownership of the contract inside the module using that capability.

## 2. Using Events So the Publisher Does Not Depend on Listeners

Suppose when an order completes, `orders` needs to notify `inventory` to update its stock reservation workflow. If `orders` calls `InventoryService` directly, the code creates the edge `orders → inventory`. Instead, `orders` can own the `OrderCompleted` event contract and publish the event via Spring.

Place the event in a Named Interface of the `orders` module:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

```java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderCompleted(UUID orderId, Instant completedAt) {}
```

The publisher only needs `ApplicationEventPublisher`:

```java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;

import com.acme.shop.orders.events.OrderCompleted;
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
    public void complete(UUID orderId) {
        // Update order state within the current transaction.
        events.publishEvent(new OrderCompleted(orderId, Instant.now()));
    }
}
```

The listener in `inventory` references the event contract:

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryOnOrderCompleted {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Update the reservation workflow according to event.orderId().
    }
}
```

Because the listener needs to import `OrderCompleted`, the architectural edge is `inventory → orders`. `orders` does not reference `InventoryOnOrderCompleted`, so there is no reverse edge merely from publishing the event:

```mermaid
flowchart LR
    inventory[inventory] -->|references event contract| orders[orders]
```

At runtime, the flow is still the `orders` publisher emitting the event and the `inventory` listener handling it. The runtime flow direction does not alter the source-code dependency direction.

When using the Named Interface `orders::events`, you can restrict dependencies in `inventory`'s package declaration:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
```

An event should describe a fact that happened and carry enough data for consumers to process it. Do not put beans, callbacks, or internal entities into the payload. If the listener needs to run after the source transaction commits, use an appropriate transactional listener mechanism; `@ApplicationModuleListener` provides cross-module event handling with asynchronous and transactional behavior according to Spring Modulith's configuration. If you need to track publication status and retry events on failure, configure the event publication registry and test recovery behavior.

Events suit one-way notifications. If the publisher needs an immediate answer to decide whether to continue the business flow, asynchronous events are usually not the right choice; consider a port or a synchronous API.

## 3. Using a Port So the Module Owns Its Needs

Suppose `orders` needs to calculate tax when creating an order. A simple way is for `orders` to call `TaxService` in the `taxintegration` module directly. That creates the edge `orders → taxintegration`. If `taxintegration` also needs to reference an API in `orders`, the module graph can form a cycle.

Instead, `orders` declares an interface describing the capability it needs: `TaxRateProvider`. This is a port owned by the `orders` module. An adapter in the `taxintegration` module implements this interface and encapsulates the details of talking to the tax system.

Place the port in the Named Interface `orders::ports`:

```java
@org.springframework.modulith.NamedInterface("ports")
package com.acme.shop.orders.ports;
```

```java
package com.acme.shop.orders.ports;

import java.math.BigDecimal;

public interface TaxRateProvider {

    BigDecimal rateFor(String countryCode);
}
```

The `orders` module uses the port as its own internal dependency:

```java
package com.acme.shop.orders;

import java.math.BigDecimal;

import com.acme.shop.orders.ports.TaxRateProvider;
import org.springframework.stereotype.Service;

@Service
public class OrderPricingService {

    private final TaxRateProvider taxRateProvider;

    public OrderPricingService(TaxRateProvider taxRateProvider) {
        this.taxRateProvider = taxRateProvider;
    }

    public BigDecimal taxFor(String countryCode, BigDecimal netAmount) {
        return netAmount.multiply(taxRateProvider.rateFor(countryCode));
    }
}
```

The adapter in `taxintegration` implements the port. The example below assumes `TaxRateClient` is an internal client used by the adapter to call the external tax system:

```java
package com.acme.shop.taxintegration;

import java.math.BigDecimal;

import com.acme.shop.orders.ports.TaxRateProvider;
import org.springframework.stereotype.Component;

@Component
public class RemoteTaxRateAdapter implements TaxRateProvider {

    private final TaxRateClient client;

    public RemoteTaxRateAdapter(TaxRateClient client) {
        this.client = client;
    }

    @Override
    public BigDecimal rateFor(String countryCode) {
        return client.fetchRate(countryCode);
    }
}
```

The adapter module declares that it depends only on the exposed port:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::ports"
)
package com.acme.shop.taxintegration;
```

The architectural graph only has an edge from the adapter to the port-owning module:

```mermaid
flowchart LR
    taxintegration[taxintegration] -->|implements TaxRateProvider| orders[orders]
```

At runtime, `OrderPricingService` invokes the method on `TaxRateProvider`; Spring injects the `RemoteTaxRateAdapter` bean as the implementation. However, `orders`'s source code only knows the interface inside its own module and does not import `RemoteTaxRateAdapter`. Therefore, the runtime call flows from `orders` to the adapter, while the architectural dependency goes from `taxintegration` back to `orders`.

This is dependency inversion: the business module defines the abstraction it needs; the adapter depends on that abstraction and provides the implementation. In a Spring Boot application, component scanning or bean configuration must register the adapter so Spring can resolve the port. `ApplicationModules.verify()` verifies module relationships, while integration tests should verify that the implementation bean is actually injected and works.

## 4. Choosing an Event or a Port?

The two techniques serve different purposes. Choose based on how the business domain needs to communicate:

| Criterion | Event | Port |
|---|---|---|
| Meaning | Announce that an event happened | Request a capability or result |
| Contract-owning module | Event-publishing module | Module needing the capability |
| Typical static dependency | Listener → event-owning module | Adapter → port-owning module |
| Runtime flow | Publisher emits, listener handles | Consumer invokes interface, adapter executes |
| Immediate return result | Not the primary goal | Can return a synchronous result |
| Example | `OrderCompleted` for inventory to update | `TaxRateProvider` for orders to calculate tax |

Use an event when consumers only need to react to an occurrence and the publisher does not need to know the consumers' processing results. Use a port when a use case needs to invoke a capability, pass arguments, and receive a result according to an explicit contract.

Do not use events to replace a synchronous query that needs an immediate result. Conversely, do not create a port and adapter just to notify a module that an event occurred if an event listener already satisfies the requirement. Every additional abstraction should have a clear owner and business purpose.

## 5. Conditions for Keeping the Module Graph a DAG

Inverting an edge only helps if it does not introduce a reverse edge elsewhere. Before wrapping up a refactoring, verify these conditions:

1. The event contract is placed in the publisher module's public API or Named Interface.
2. Listeners reference only the event contract and do not access internal services, repositories, or entities of the publisher.
3. The port is placed in the module owning the need; the adapter depends on that port.
4. The port-owning module does not import the adapter's implementation or packages.
5. `allowedDependencies` permits only the Named Interfaces or modules genuinely needed.
6. The entire module graph contains no dependency path returning to the starting node.

A common mistake is placing the interface in the adapter module and letting the business module import it. In that case, the dependency still points from business to adapter, so inversion was not achieved. Another mistake is placing the port properly in `orders`, yet `orders` imports a configuration class from `taxintegration`; that reverse edge can recreate the cycle.

## 6. Verifying with Spring Modulith

After switching to events or ports, write an architecture test:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesAcyclicModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks the dependency graph and boundary rules, including API access permissions and module cycles. If the test fails, read the cycle path, identify which type or package creates each edge, and verify whether contracts reside in the right owning module.

For events, add integration tests that publish the event and assert the listener handles it properly. For ports, add integration tests that boot the Spring context and verify the adapter is injected into the service. The two kinds of tests complement each other: architecture tests verify dependency directions, while integration tests verify wiring and runtime behavior.

## 7. Self-Check Exercise

With `orders`, `inventory`, and `taxintegration`, evaluate these scenarios:

| Scenario | Architectural edge | Result |
|---|---|---|
| `orders` publishes `OrderCompleted`; a listener in `inventory` references `orders`'s event contract | `inventory → orders` | Does not create an `orders → inventory` edge merely from publishing |
| `orders` directly injects `InventoryService` and `inventory` references `OrderService` | `orders ↔ inventory` | Contains a cycle |
| `orders` declares `TaxRateProvider`; an adapter in `taxintegration` implements the port | `taxintegration → orders` | Dependency is inverted through the abstraction |
| The `TaxRateProvider` interface lives in `taxintegration`, and `orders` imports it | `orders → taxintegration` | Dependency is not inverted yet |
| The adapter implements the port, but `orders` also imports the adapter class | `taxintegration → orders` and `orders → taxintegration` | Cycle is recreated |

Pick a direct relationship between two modules in a sample application. If it is a one-way notification, convert it to an event; if it is a request needing a result, try converting it to a port. Then redraw the module graph, verify edge directions, run `ApplicationModules.verify()`, and write appropriate integration tests. The goal is to keep contracts in the rightful owning module and produce an acyclic graph.

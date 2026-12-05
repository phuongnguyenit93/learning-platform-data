# Event Payloads Do Not Expose Internal Types

## Event Payloads Are Part of the Module Contract

In a modular monolith, modules can communicate with one another using application events. The publishing module announces something that has happened; interested modules register listeners to handle it. Spring Modulith analyzes the event types used by listeners to identify dependency relationships between modules.

Because an event type may be referenced by multiple modules, both the event class and the types appearing in its payload become part of the integration contract. If a payload contains JPA entities, classes from an internal package, implementation enums, or types meaningful only inside the publishing module, consumers become coupled to that internal structure.

For example, when the orders module emits OrderCompleted, the inventory module should depend only on the public data needed to handle the event. It should not have to know the Order entity, how the module stores OrderLine, or the internal status enum used by orders.

A good payload represents the business data consumers need using stable, clearly defined types.

## Why Should Internal Types Not Be Included in Payloads?

Suppose the orders module has the following structure:

~~~text
com.acme.shop.orders
├── OrderManagement.java
├── internal
│   ├── Order.java
│   ├── OrderLine.java
│   └── OrderStatus.java
└── events
    └── OrderCompleted.java
~~~

An approach that easily causes coupling is putting an internal entity directly into the event:

~~~java
package com.acme.shop.orders.events;

import com.acme.shop.orders.internal.Order;

public record OrderCompleted(Order order) {}
~~~

A consumer receiving the event will have to reference Order. If the entity gains additional JPA relationships, lazy associations, internal state, or persistence-oriented methods, those details can leak into the consumer. When the development team changes the entity, consumers may have to be updated even though the business contract has not changed.

The problem can also hide inside nested fields:

~~~java
public record OrderCompleted(
    UUID orderId,
    OrderStatus status,
    List<OrderLine> lines
) {}
~~~

Even if the event class resides in the events package, the payload still exposes OrderStatus and OrderLine if they are internal types. Placing an event in a public package does not automatically turn the types it references into a suitable API.

## Designing Payloads with Public Data Types

Define a dedicated payload for the event. The payload should contain only the data consumers need in order to react to the event.

For example, the orders module exposes two records in the events package:

~~~java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record OrderCompleted(
    UUID orderId,
    Instant occurredAt,
    List<CompletedOrderLine> lines
) {
    public OrderCompleted {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(occurredAt);
        lines = List.copyOf(lines);
    }
}
~~~

The record describing each line item also belongs to the public contract:

~~~java
package com.acme.shop.orders.events;

public record CompletedOrderLine(
    String productCode,
    int quantity
) {
    public CompletedOrderLine {
        if (productCode == null || productCode.isBlank()) {
            throw new IllegalArgumentException("productCode must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
~~~

The payload uses UUID, Instant, String, int, and a public record owned by the module. It contains no entities or types from internal packages.

List.copyOf creates an unmodifiable copy of the input list. A record automatically generates accessors and keeps field references fixed, yet record immutability is only shallow. If a field is a mutable object, that object can still be modified after the event is created. Therefore, prefer immutable types and copy collections when constructing payloads.

## Converting from the Internal Model to the Event Contract

The publishing module can still use internal entities and value objects during business processing. Only at the event-publishing boundary does the module convert the necessary data into the public payload.

For example, OrderManagement reads internal entities and constructs the event:

~~~java
package com.acme.shop.orders;

import com.acme.shop.orders.events.CompletedOrderLine;
import com.acme.shop.orders.events.OrderCompleted;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderManagement {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderManagement(
        OrderRepository orders,
        ApplicationEventPublisher events,
        Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void complete(UUID orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        order.complete();

        var lines = order.getLines().stream()
            .map(line -> new CompletedOrderLine(
                line.getProduct().getCode(),
                line.getQuantity()
            ))
            .toList();

        events.publishEvent(new OrderCompleted(
            order.getId(),
            clock.instant(),
            lines
        ));
    }
}
~~~

Order, OrderLine, and the repository remain implementation details of the orders module. Consumers see only OrderCompleted and CompletedOrderLine.

In real applications, method names, repositories, and data retrieval depend on the domain model. What matters is that the translation happens on the data-owning module's side, where full context exists to assemble the public contract.

## Consumers Depend Only on the Event Contract

The inventory module registers a listener using the public types:

~~~java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderCompletedListener {

    private final InventoryService inventory;

    OrderCompletedListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        event.lines().forEach(line ->
            inventory.decreaseAvailable(
                line.productCode(),
                line.quantity()
            )
        );
    }
}
~~~

The listener knows the product code, quantity, order ID, and event timestamp. It does not need to know that Order is persisted with JPA or how OrderLine calculates quantities.

If events is a separate package, the orders module exposes it as a named interface:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

The inventory module can declare an allowed dependency on that named interface:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
~~~

As a result, the event contract is clearly exposed while the orders.internal package remains encapsulated.

## Choosing Payload Data According to Consumer Needs

A payload needs enough information for consumers to perform their work, yet should not carry the publishing module's entire object graph.

There are two common approaches to selecting data:

**Pass identifiers only.** The event contains orderId, customerId, or resource IDs. Consumers call a public API to query data when needed. This keeps payloads small, but consumers might observe current state instead of the state at the moment the event occurred. If a record has changed or been deleted, queried data may no longer reflect the original event.

**Pass a necessary snapshot.** The event carries a small dataset reflecting the truth at event publication time, such as product codes and ordered quantities. This allows consumers to process strictly based on the event's contents without querying back. In return, the payload must be maintained as a data contract and avoid carrying unnecessary information.

Choose based on business semantics. If a consumer needs to know the exact items completed in an order, the payload should include the necessary line items. If a consumer only needs to know which order completed and then call an exposed query API, an identifier may suffice.

| Data | Considerations |
|---|---|
| Business ID | Use a stable type such as UUID or a published business code |
| Event timestamp | Use Instant or a public time type with clear semantics |
| Quantities | Use numeric types with clear bounds and validation rules |
| Status | Use a stable public enum or status code in the contract |
| JPA entity | Do not include entities or persistence proxies in payloads |
| Internal value object | Translate into a public type expressing the required data |
| Collection | Include only elements belonging to the public contract and guard against mutation |

## Avoiding Type Leakage Through Nested Fields

Payload inspection does not stop at top-level fields. Every type in the event's object tree can create a link to the module owning that type.

For example, the following design carries risks:

~~~java
public record OrderCompleted(
    Order order,
    InternalOrderStatus status,
    List<OrderLineEntity> lines,
    InternalMoney total
) {}
~~~

It can be replaced with types that clearly describe the contract:

~~~java
public record OrderCompleted(
    UUID orderId,
    String statusCode,
    List<CompletedOrderLine> lines,
    BigDecimal totalAmount,
    String currencyCode
) {}
~~~

Not every field has to be a primitive or String. You can use common, immutable library types with clear semantics such as UUID, Instant, BigDecimal, or public records owned by the module itself. What matters is that the type belongs to the contract consumers are permitted to use, rather than being an exposed implementation detail.

For internal enums, map them to a public enum if the set of values forms a stable contract managed alongside consumers. If values can expand frequently or consumers need to handle unknown codes, a stable string code may be more appropriate. In that case, document its meaning and rules for handling unrecognized values.

## Keeping Payloads Small and Protecting Sensitive Data

Events may be processed by multiple listeners, logs, observability systems, or publication persistence mechanisms. Therefore, do not dump every piece of data available in an entity into the payload.

Before adding a field, ask:

- Which consumer needs this field?
- Is the field necessary to handle the event, or can the consumer use a public API?
- Does the data contain emails, phone numbers, addresses, tokens, payment details, or internal secrets?
- Can an identifier or minimized data be used instead of sensitive information?

Include personal data in events only when there is a clear business need and the system has proper access controls, storage, logging, and retention policies. Never emit authentication tokens, payment card details, or configuration secrets in event payloads.

Payloads should also avoid carrying data intended purely for UI or persistence, such as Hibernate proxies, entity graphs, lazy collections, or objects holding request session/context.

## Maintaining Compatibility When the Event Contract Changes

Once consumers rely on an event payload, changing its structure or semantics can affect multiple modules. Treat events like a public API:

- Keep field names and meanings stable; avoid changing a field's meaning while keeping the old name.
- When adding data, define default values or handling rules for when consumers do not yet use the new field.
- Do not remove or change the type of a field while consumers still depend on it.
- If the business meaning changes significantly, consider a new event with a name reflecting the new occurrence.
- For events that are externalized or may persist across deployments, verify serialization compatibility and producer/consumer rollout strategies.

Not every event needs a schemaVersion field. For internal contracts compiled and deployed together, managing changes via API and integration tests may suffice. When payloads are persisted long-term, sent to external systems, or consumed by concurrent versions, explicit versioning and compatibility rules become more important.

## Verifying Module Boundaries

You can use ApplicationModules.verify() to check dependencies expressed through event types and listeners:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

If a consumer imports a type from an internal package, architectural verification can detect the module access violation. If a payload references an internal type, turn that type into public contract data or replace it with an appropriate public type.

However, verify() does not evaluate the business meaning of each field, does not detect all sensitive data, and does not automatically validate serialization compatibility. Those aspects must be reviewed during event design, API reviews, and appropriate tests.

A short review checklist for event payloads:

1. The event expresses a business occurrence that has already happened.
2. The event type and all nested types belong to the publishing module's public API.
3. No entities, proxies, repository types, or internal implementation enums are present.
4. The payload contains only data consumers actually need.
5. Collections and mutable fields are protected against unintended modification.
6. Payload changes follow clear compatibility rules.
7. ApplicationModules.verify() continues to run in the architecture test suite.

## Practical Exercise

The orders module currently emits an event like this:

~~~java
public record OrderCompleted(
    Order order,
    InternalPaymentStatus paymentStatus
) {}
~~~

The notifications module needs to send a notification when an order completes. The inventory module needs product codes and quantities to update stock.

Redesign the payload so neither consumer has to reference internal entities or enums. Determine:

1. Which fields are actually needed by notifications?
2. Which fields are needed by inventory?
3. Should the entire OrderLine be placed in the payload, or should a public record containing only productCode and quantity be created?
4. What data type should InternalPaymentStatus be mapped to in the public contract?
5. If the event resides in the orders.events package, how should it be exposed and how should dependencies be declared?

A suitable solution could use OrderCompleted(UUID orderId, Instant occurredAt, List<CompletedOrderLine> lines, String paymentStatusCode). Keep paymentStatusCode only if consumers genuinely need payment status. CompletedOrderLine is a public record containing productCode and quantity. Both records live in the orders::events named interface; internal entities and enums continue to be used only within the orders module.

## Completion Criteria

You have mastered this topic when you can explain why event payloads are part of a module's API, identify internal types exposed directly or through nested fields, convert internal models into suitable public records, choose between identifiers and snapshots based on consumer needs, and verify dependencies using ApplicationModules.verify().

References:

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Application Module API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)

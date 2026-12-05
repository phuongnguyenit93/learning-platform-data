# Separating Application Modules

This hands-on exercise turns a monolithic Spring Boot application into a **modular monolith** with clear application modules using Spring Modulith. The application still runs in a single process and may share a database, but each module owns a slice of business capability, exposes a controlled API, and communicates through contracts rather than arbitrarily accessing internal packages of other modules.

The context is an e-commerce application that currently handles ordering, product lookup, inventory reservation, and notifications. Initially, classes reside in shared packages such as controller, service, repository, and entity. Services directly call one another's repositories or entities, causing changes in one feature to impact multiple places.

The goal is to separate business boundaries into the **catalog**, **order**, **inventory**, and **notification** application modules; define the permitted API surface; move appropriate communication to application events; and then use Spring Modulith to verify the architecture and test each module. The scope remains a single Spring Modulith application: separating modules does not mean splitting into microservices.

## 1. Expected Outcomes

After this hands-on exercise, the application structure should meet the following requirements:

- Each application module represents a business capability with a clear responsibility.
- Domain models, repositories, and internal services reside inside the module that owns them.
- Other modules only access published APIs or named interfaces.
- There are no dependency cycles between application modules.
- Asynchronous communication uses event contracts with clear ownership.
- JPA entities and internal repositories are not shared across modules.
- Tests verify both module structure and critical behavior.
- Each module can continue evolving without needing to understand the entire codebase.

A good structure is not just renaming packages. It clarifies who owns the data, who enforces business rules, and which modules are allowed to depend on which contracts.

## 2. Understanding Application Modules in Spring Modulith

Spring Modulith treats top-level packages directly under the application's root package as application modules. For example, if the main class is in the root package **com.acme.shop**, direct subpackages such as **com.acme.shop.order**, **com.acme.shop.catalog**, and **com.acme.shop.inventory** can become modules.

Subpackages inside a module are generally implementation details. Other modules should not arbitrarily access those subpackages. When part of an API needs to be exposed, the package can be annotated with **@NamedInterface** and allowed dependencies can be declared.

Distinguish these three concepts:

| Concept | Meaning |
|---|---|
| Java package | Grouping classes and controlling access scope at the Java level |
| Spring Modulith application module | Verified business and dependency boundary within an application |
| Java module / microservice | Separate deployment or runtime boundary, potentially with its own lifecycle and infrastructure |

Application modules do not require separate databases, processes, or deployments. A modular monolith can still be deployed as a single Spring Boot application.

## 3. Auditing the Monolith Before Moving Code

Before changing packages, map out the current business flows. For the sales application, start with questions like:

- Where are orders created, and who owns order state?
- Which feature manages product prices and sellability?
- Where is inventory updated?
- Who sends emails or notifications after an order is created?
- Which repositories and entities are directly used by multiple services?
- Are there services that both execute business logic and orchestrate multiple capabilities?

An initial dependency table reveals coupling:

| Current Component | Currently Uses | Common Issue |
|---|---|---|
| OrderService | ProductRepository, InventoryRepository, OrderRepository | Ordering knows persistence details of other modules |
| InventoryService | OrderEntity, InventoryRepository | Inventory depends on the order entity |
| NotificationService | OrderRepository, CustomerRepository | Notification directly reads internal data |
| ProductService | ProductRepository | Unclear boundary between catalog and order |

Do not move all classes at once. First identify each business capability and the data it owns. A class should belong to the module that decides its rules and state, not the module that calls it most often.

## 4. Choosing Business Boundaries

For this problem, choose four application modules:

| Module | Responsibility | Owned Data |
|---|---|---|
| catalog | Manage products, pricing, and sellability | Product, Price |
| order | Create orders and manage order lifecycle | Order, OrderLine |
| inventory | Manage available quantities and reservations | StockItem, Reservation |
| notification | Create and send notifications | Notification, DeliveryAttempt |

Modules need a business reason to change independently. Do not create a module just because a package has many classes. Conversely, do not let a module grow too large just because features share a database.

A helpful question for determining ownership: "If the rules for this capability change, which team is responsible and what data must change with it?" The answer usually points to the module owning the aggregate and business rules.

## 5. Target Package Organization

Once modules are identified, organize packages by business capability rather than by application-wide technical layers.

~~~text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── package-info.java
│   ├── api
│   │   ├── package-info.java
│   │   ├── CatalogPricing.java
│   │   └── PriceQuote.java
│   └── internal
│       ├── domain
│       ├── persistence
│       └── service
├── order
│   ├── package-info.java
│   ├── api
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal
│       ├── domain
│       ├── persistence
│       └── service
├── inventory
│   ├── package-info.java
│   └── internal
│       ├── domain
│       ├── persistence
│       └── listener
└── notification
    ├── package-info.java
    └── internal
        ├── domain
        ├── persistence
        └── listener
~~~

The structure above is a reference layout. You can use **application**, **domain**, and **infrastructure** inside each module if that fits project conventions. What matters is that internal packages remain under the owning module's package.

Avoid top-level packages such as **com.acme.shop.services** or **com.acme.shop.repositories** containing classes from every business area. That organization obscures module boundaries and lets dependencies spread through shared layers.

## 6. Declaring Modules and Named Interfaces

You can use **package-info.java** to attach metadata to an application module.

Example for the Catalog module:

~~~java
@org.springframework.modulith.ApplicationModule(
    displayName = "Catalog"
)
package com.acme.shop.catalog;
~~~

The API package is exposed under the name **api**:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.catalog.api;
~~~

The Order module, which needs Catalog's pricing API, can declare its allowed dependency:

~~~java
@org.springframework.modulith.ApplicationModule(
    displayName = "Order",
    allowedDependencies = "catalog::api"
)
package com.acme.shop.order;
~~~

The **module::namedInterface** syntax specifies that Order depends on the **api** named interface of the Catalog module. If another module imports an internal package of Catalog, architecture verification can catch the undeclared dependency.

A package should be exposed as a named interface only when it is genuinely a stable contract for other modules. Do not mark every package as an API just to make architecture checks pass; doing so defeats the purpose of boundaries.

## 7. Exposing a Small API for Synchronous Queries

A module can provide a synchronous API when a caller needs a result immediately within the same use case. For example, Order needs the product price and sellable status before creating an order.

Catalog API:

~~~java
package com.acme.shop.catalog.api;

public interface CatalogPricing {

    PriceQuote quote(String sku);
}
~~~

Returned DTO:

~~~java
package com.acme.shop.catalog.api;

import java.math.BigDecimal;

public record PriceQuote(
    String sku,
    BigDecimal unitPrice,
    String currency,
    boolean sellable
) {}
~~~

The implementation lives in Catalog's internal package:

~~~java
package com.acme.shop.catalog.internal.service;

import com.acme.shop.catalog.api.CatalogPricing;
import com.acme.shop.catalog.api.PriceQuote;
import org.springframework.stereotype.Service;

@Service
class CatalogPricingService implements CatalogPricing {

    private final ProductRepository products;

    CatalogPricingService(ProductRepository products) {
        this.products = products;
    }

    @Override
    public PriceQuote quote(String sku) {
        Product product = products.findBySku(sku)
            .orElseThrow(() -> new ProductNotFoundException(sku));

        return new PriceQuote(
            product.getSku(),
            product.getCurrentPrice(),
            product.getCurrency(),
            product.isSellable()
        );
    }
}
~~~

Order only knows **CatalogPricing** and **PriceQuote**. It does not import **Product**, **ProductRepository**, or Catalog's JPA entities. Exposed DTOs should contain enough data for the use case without leaking persistence structure.

If an API is used only within a single module, do not create a public named interface for it. Keeping APIs small prevents turning every class into a long-lived contract.

## 8. Choosing Events for Communication Without Immediate Results

After an order is created, multiple modules may need to react: Inventory records a reservation request and Notification creates an order-received confirmation. Order does not need to call internal services of those modules directly.

Place the event contract in an exposed package:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
~~~

Immutable event:

~~~java
package com.acme.shop.order.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
    UUID eventId,
    String orderId,
    String sku,
    int quantity,
    Instant occurredAt
) {}
~~~

Inventory and Notification can declare a dependency on **order::events** because they need to read the **OrderPlaced** contract. The dependency points from consumer to the producer's event contract; Order does not depend back on Inventory or Notification implementations.

Example Inventory module metadata:

~~~java
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory",
    allowedDependencies = "order::events"
)
package com.acme.shop.inventory;
~~~

Notification can use the same named interface:

~~~java
@org.springframework.modulith.ApplicationModule(
    displayName = "Notification",
    allowedDependencies = "order::events"
)
package com.acme.shop.notification;
~~~

If a workflow requires bidirectional feedback or multi-step coordination, consider a process manager/orchestration module or a well-designed module contract. Do not create a cyclic dependency between Order and Inventory by having each import internal events from the other.

## 9. Publishing Events from the Order Module

Order's application service uses the Catalog API to validate pricing, saves the order within a transaction, and publishes an event describing the business fact that occurred.

~~~java
package com.acme.shop.order.internal.service;

import com.acme.shop.catalog.api.CatalogPricing;
import com.acme.shop.catalog.api.PriceQuote;
import com.acme.shop.order.events.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Clock;
import java.util.UUID;

@Service
class PlaceOrderService {

    private final CatalogPricing catalogPricing;
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    PlaceOrderService(
            CatalogPricing catalogPricing,
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.catalogPricing = catalogPricing;
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public String place(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }

        PriceQuote quote = catalogPricing.quote(sku);
        if (!quote.sellable()) {
            throw new ProductNotSellableException(sku);
        }

        Order order = Order.create(
            sku,
            quantity,
            quote.unitPrice(),
            quote.currency()
        );

        orders.save(order);

        events.publishEvent(new OrderPlaced(
            UUID.randomUUID(),
            order.getId(),
            sku,
            quantity,
            clock.instant()
        ));

        return order.getId();
    }
}
~~~

The example uses **ApplicationEventPublisher** to publish an application event. The event is built from validated data inside the use case; do not send JPA entities or repositories via events.

Because the event is published inside a transaction, listeners need semantics appropriate for transactions. With listeners annotated with **@ApplicationModuleListener**, Spring Modulith supports module listener handling, commonly used for asynchronous work after the publishing transaction commits. Check the configuration and version in use to verify exact executor, transaction phase, and error-handling behavior.

## 10. Consuming Events in Inventory and Notification

Inventory receives **OrderPlaced** and delegates to an internal service to create a reservation. The listener simply receives the contract and hands off to the module's business logic.

~~~java
package com.acme.shop.inventory.internal.listener;

import com.acme.shop.order.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedInventoryListener {

    private final InventoryReservationService reservations;

    OrderPlacedInventoryListener(
            InventoryReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserve(
            event.orderId(),
            event.sku(),
            event.quantity(),
            event.eventId()
        );
    }
}
~~~

Notification can also listen to the same event to create an appropriate notification:

~~~java
package com.acme.shop.notification.internal.listener;

import com.acme.shop.order.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedNotificationListener {

    private final NotificationService notifications;

    OrderPlacedNotificationListener(
            NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        notifications.orderReceived(
            event.orderId(),
            event.eventId()
        );
    }
}
~~~

Both listeners depend on the event contract exposed by Order, not on each other's implementations. Each module decides how to store state, retry, and handle idempotency for the side effects it owns.

In production, events may be redelivered when a listener fails or a publication is recovered. Inventory and Notification must handle duplicates safely using event IDs/business keys and appropriate unique constraints.

## 11. Choosing Between API Calls and Publishing Events

Not every cross-module call should become an event. Choose the mechanism based on business requirements:

| Need | Appropriate Communication |
|---|---|
| Product price needed immediately to create an order | Synchronous Catalog API call |
| Multiple modules react after an order is created | Publish OrderPlaced |
| Reservation status needed immediately within the request | Explicit query API or synchronous use case |
| Multi-step process waiting on multiple outcomes | Process manager/orchestration |
| Notify an out-of-process external system | Externalization adapter or broker integration |

Events reduce runtime coupling but make business flows asynchronous and harder to observe. Do not use events just to disguise a call that requires an immediate result.

Conversely, do not call internal implementations directly simply because it is easier to write. Use an exposed API when synchronous communication is needed.

## 12. Keeping Domain and Persistence Inside the Module

Each module should own its entities, repositories, and business rules. For example, **OrderRepository** resides in **order.internal.persistence**; **InventoryRepository** resides in **inventory.internal.persistence**.

Do not let the Order module call:

~~~java
inventoryRepository.decreaseAvailableStock(sku, quantity);
~~~

because this makes Order aware of Inventory's persistence and transaction details. Instead, Order publishes **OrderPlaced**; Inventory decides how to reserve stock.

Likewise, do not return a **Product** entity from the Catalog API. JPA entities carry lifecycle state, lazy associations, and persistence structure. APIs should return DTOs/records containing only the required contract data.

If two modules genuinely need a shared concept, evaluate ownership first. It might be a pure value object, an API contract, or a small foundational module. Avoid creating a **common** package containing entities, repositories, and services from every business area.

## 13. Migrating Code in Small Steps

You do not need to refactor the entire monolith in one pass. A migration roadmap can proceed slice by slice:

1. Pick a business capability with a relatively clear boundary, such as Catalog.
2. Move related domain models, repositories, and services into the **catalog** package.
3. Create a small API for modules that need to call Catalog.
4. Replace direct entity/repository imports with API DTOs.
5. Run module dependency verification and fix violations.
6. Move to the Order module, then Inventory and Notification.
7. Replace direct notification calls with events where appropriate.
8. Add module tests and integration tests for critical flows.
9. Remove old packages and temporary facades once no callers remain.

During migration, temporary adapters or facades can avoid changing too many callers at once. However, facades must have a removal plan and not become a permanent indirection layer hiding old dependencies.

After each slice, the project's build and tests should run as part of the normal development workflow. Moving packages without changing behavior makes it easier to distinguish architectural issues from business logic bugs.

## 14. Verifying Dependencies with Spring Modulith

Spring Modulith provides the **ApplicationModules** API to detect modules and verify architectural rules. You can add an application-level test:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleStructureTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test catches boundary-violating dependencies, disallowed internal package imports, and structural issues verifiable by Spring Modulith.

When the test fails, inspect which module depends on which module and which class introduces the dependency. Common resolutions include:

- Moving the class to the module that owns the business capability.
- Exposing a small API/named interface if the dependency is valid.
- Using an application event if the caller only needs to announce that an event happened.
- Moving orchestration into a coordinating module if there is a cyclic dependency.
- Separating stable contracts from internal implementations.

Do not add named interfaces to every package just to make the test pass. The goal is intentional dependencies, not silencing warnings by exposing all implementations.

## 15. Testing Individual Application Modules

In addition to dependency verification, behavior must be tested within each module's scope. Spring Modulith provides **@ApplicationModuleTest** to bootstrap the module under test along with required components according to test configuration.

Example test for the Order module:

~~~java
package com.acme.shop.order;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderModuleTests {

    @Autowired
    PlaceOrderService placeOrderService;

    @Test
    void createsOrderAndPublishesOrderPlaced() {
        // Arrange: prepare Catalog API and test repository.
        // Act: invoke the place order use case.
        // Assert: order is saved and event matches the expected contract.
    }
}
~~~

The Arrange/Act/Assert sections should be completed using the project's test fixtures and database. When testing asynchronous event listeners, use event/state waiting mechanisms with appropriate timeouts instead of **Thread.sleep()**.

A useful test suite covers:

- Catalog API returns accurate quotes and rejects unsellable products.
- Order creates the order and publishes an event with accurate data.
- Inventory handles the event and reserves the right quantity.
- Notification handles the event and creates a notification request.
- Listeners do not create duplicate side effects when the same event is redelivered.
- Events are not handled under after-commit semantics if the publishing transaction rolls back, when that is the chosen semantics.
- Modules do not access internal packages of other modules.

## 16. Checking Module Diagrams and Architecture Documentation

Once modules are recognized, Spring Modulith can generate architecture documentation/diagrams. Diagrams help review dependencies and explain boundaries to new team members.

An expected dependency diagram for the example:

~~~mermaid
flowchart LR
    O["Order"] -->|"catalog::api"| C["Catalog"]
    I["Inventory"] -->|"order::events"| O
    N["Notification"] -->|"order::events"| O
~~~

Arrows represent compile-time dependencies on APIs or event contracts. At runtime, Order publishes events and Inventory/Notification react; that does not mean Order directly calls their implementations.

Diagrams also help spot cyclic dependencies. If **Order** depends on **Inventory** and **Inventory** depends on **Order**, identify which contract creates the cycle. You can move part of the orchestration to a third module or replace one direction of communication with an event contract with clear ownership.

## 17. Common Pitfalls When Separating Modules

**Only renaming packages.** If services still access internal repositories and entities of other modules, coupling has not been addressed. Define APIs and ownership.

**Splitting by technical layer.** Global controller/service/repository packages do not express business capabilities. Group code by the module owning the use cases and data.

**Exposing all internal packages.** Named interfaces become an escape hatch allowing old dependencies to persist. Only expose necessary contracts.

**Sharing JPA entities.** Modules become aware of other modules' persistence structures and can trigger unexpected schema changes. Use DTOs or event records.

**Creating cyclic dependencies via events.** If two modules import each other's event contracts, the dependency graph still has a cycle. Use one-way events or an appropriate orchestration/contract module.

**Using events for queries needing immediate results.** Callers end up waiting and managing unnecessary state complexity. Use synchronous APIs for queries with clear contracts.

**Using synchronous APIs for all notifications.** Producers become coupled to consumers and may need to know every receiving module. Events fit better when multiple modules react independently.

**Assuming application modules are microservices.** Application modules can still share a process and database. Only split deployments when warranted by requirements and operational design.

**Ignoring duplicates and transactions.** Listeners can be invoked more than once. Design idempotency and test failure paths.

**Running only business tests without architecture checks.** Functional tests can pass even when modules depend on internal packages. Keep **ApplicationModules.verify()** in the test suite.

## 18. Extension Exercises

After completing the four core modules, you can extend the project with these tasks:

1. Add a **payment** module owning payment transactions and publishing PaymentAuthorized or PaymentDeclined.
2. Create an orchestration module **checkout** or **order-fulfillment** to manage multi-step stock reservation and payment flows without cyclic dependencies.
3. Add an inbox table so Inventory and Notification handle OrderPlaced idempotently.
4. Write an integration test verifying that events are processed only after the Order transaction commits.
5. Externalize an event to a broker and test serialization, retries, and dead-letter handling.
6. Add metrics for handler duration, event age, and incomplete publications.
7. Generate dependency diagrams and review published named interfaces.
8. Write an ADR explaining why one interaction uses a synchronous API and another uses an event.

For each change, document which module owns the data, what dependencies are added, what contracts are exposed, and how it is tested. Do not create new modules just to split packages; there must be a sufficiently clear business boundary.

## 19. Project Acceptance Criteria

The project is considered architecturally complete when it satisfies these criteria:

| Criterion | Evidence |
|---|---|
| Modules clearly identified | Spring Modulith detects Catalog, Order, Inventory, Notification |
| Clear ownership | Entities and repositories live inside their owning module |
| Controlled APIs | Order only uses catalog::api |
| Clear event contracts | OrderPlaced lives in an exposed named interface |
| Directed dependencies | Inventory and Notification depend on Order's event contract |
| No cyclic dependencies | ApplicationModules.verify() passes |
| No implementation access | Modules do not import internal repositories/entities of other modules |
| Event behavior tested | Order publishes; Inventory/Notification process accurately |
| Duplicate safe | Listeners implement idempotency suitable for their side effects |
| Reviewable documentation | Package map and dependency diagram exist |
| Controlled migration | Old packages and temporary facades are removed incrementally |

You can use this checklist when reviewing pull requests:

- [ ] Each module has an easily describable business responsibility.
- [ ] Internal packages are not imported from other modules.
- [ ] Named interfaces contain only stable contracts.
- [ ] DTOs/events do not leak persistence entities.
- [ ] There are no dependency cycles.
- [ ] Synchronous calls and events are chosen according to use-case needs.
- [ ] Listeners have appropriate transaction and idempotency handling.
- [ ] Architecture tests and module tests are maintained.

## Conclusion

Separating application modules is the process of defining ownership and controlling dependencies within a Spring Boot application. Start by grouping code by business capability, keeping domain and persistence inside each module, and exposing minimal APIs or event contracts for other modules to consume.

Spring Modulith turns those boundaries into verifiable rules with **ApplicationModules.verify()** and **@ApplicationModuleTest**. Combining clear package structures, named interfaces, application events, idempotency, and module-level testing makes a modular monolith easier to change, easier to review, and well-positioned if a module ever needs to be extracted into an independent service.

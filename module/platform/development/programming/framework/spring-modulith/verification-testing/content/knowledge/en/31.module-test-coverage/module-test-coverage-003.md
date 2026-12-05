# Measuring Which Events Have Corresponding Scenarios

An application may publish two events and have two `PublishedEvents` tests, yet still miss critical scenarios: **no event published on invalid input**, **consumer not receiving the event**, **duplicate delivery**, **transaction rollback**, or **message sent while the side effect failed to commit**. Counting how many event types are mentioned in a test is not enough to claim event coverage is complete.

To answer **“Measuring which events have corresponding scenarios”**, maintain an **event–scenario ledger**: inventory event contracts independently from tests; identify producers, consumers, and conditional obligations; map each **(event, scenario ID) pair** to a JUnit test; and verify that test actually ran and passed in the current CI run.

```text
Production event inventory + ApplicationModules
   -> (Event type, owner, producer, consumers)
   -> Required event–scenario pairs
   -> JUnit test class / method / assertions
   -> JUnit XML executed / passed / failed / skipped
   -> Gap report / CI quality gate
```

This lesson belongs to the **Module Coverage** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, where architectural boundaries are verified with `ApplicationModules`, module behavior is tested with `@ApplicationModuleTest`, alongside events, database/integration checks, and CI quality gates. The content focuses directly on measuring **event scenario coverage**, with Java 17+, Spring Boot, Spring Modulith Test, and JUnit 5 examples. Example code should be checked against the project's dependency versions before use.

## 1. Measure by Event–Scenario Pair, Not Just by Event Type

### 1.1. Separate Event Presence from Scenario Coverage

An `OrderSubmitted` event may require the following scenarios:

1. **Producer success:** a valid order publishes exactly one `OrderSubmitted` with the right payload.
2. **Producer rejection:** invalid input or a missing product publishes no event.
3. **Consumer handling:** `shipping` receives the event and updates observable results.
4. **Duplicate delivery:** re-delivering the same order does not create duplicate side effects.
5. **After-commit:** if required by contract, the listener runs only after commit.
6. **Recovery:** if required by contract, incomplete publications are recovered/retried.

A single happy-path test can prove case 1, but does not automatically prove the remaining five cases. Nor should all six be forced onto every event: a synchronous internal event without a broker may not need externalization/retry scenarios.

### 1.2. Formulas with Clear Denominators

Let:

- `E`: set of eligible event types per policy.
- `R`: set of required `(event type, scenario ID)` pairs.
- `M`: set of pairs mapped to valid JUnit tests.
- `X`: set of pairs whose tests actually executed in the current CI run.
- `P`: set of pairs whose required tests passed.
- `Q`: set of pairs with sufficient assertions/integration evidence per review.

Two distinct ratios:

\[
\operatorname{EventPresence} =
\frac{|\{e\in E\mid\exists s:(e,s)\in M\}|}{|E|}\times100\%
\]

\[
\operatorname{ScenarioPassed} =
\frac{|R\cap P|}{|R|}\times100\%
\]

If the denominator is 0, report **N/A**, do not display 100%.

**EventPresence = 100%** only means each event has at least one mapping. **ScenarioPassed = 100%** shows every required scenario has a passing test; even that does not prove assertions are deep enough.

### 1.3. Status per Pair

| Status | What Is Verified | Counts as Complete? |
|---|---|---|
| UNMAPPED | Required scenario lacks a test mapping | No |
| MAPPED | Has a declared test class/method | Not yet |
| NOT_EXECUTED | Test lacks execution evidence in the current run | No |
| SKIPPED | Test is `@Disabled` or skipped | No |
| FAILED | Test ran but failed or errored | No |
| PASSED | Test ran and passed according to JUnit | Has execution evidence |
| QUALIFIED | Assertions match contract semantics and environment is appropriate | Meets required evidence level |

**A single JUnit method can serve two scenario pairs**, provided each pair is explicitly linked and asserted. Conversely, multiple tests calling the same happy path do not cover negative paths.

### 1.4. When an Event Has Multiple Consumers

For example, `OrderSubmitted` is consumed by both `shipping` and `notifications`:

```text
OrderSubmitted / producer / valid order published
OrderSubmitted / producer / invalid order no event
OrderSubmitted / shipping / handling
OrderSubmitted / shipping / duplicate
OrderSubmitted / notifications / handling
OrderSubmitted / notifications / transient failure/retry
```

If only a `shipping` test exists, do not mark `notifications` as covered. Scenario IDs must express **role, actor, and condition**, not just the event name.

## 2. Build the Event Inventory Independently of Test Source

### 2.1. Why Can't the Denominator Be Inferred from @Test?

If you only search for `PublishedEvents.ofType(...)` and event types mentioned in tests, **untested events** vanish from the list and produce false-green coverage.

Inventory from **production contracts and real flows**:

- Public event records/classes in named interfaces.
- Internal domain events published/consumed that carry testing risk.
- Types referenced in `@EventListener` and `@TransactionalEventListener`, and Spring Modulith listeners.
- Events externalized to a broker if any.
- Newly added events, and events/schemas modified between two revisions.
- New consumers for an existing event, even when the event type is unchanged.

Do not automatically count every `ContextRefreshedEvent` or lifecycle/framework event toward domain event coverage; define an eligibility policy.

### 2.2. Spring Modulith Discovery Guards Module Scope

In the sample app containing `catalog`, `orders`, and `shipping`, a test verifying the module list:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void discoversEventOwnersAndConsumers() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("catalog")).isPresent();
        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("shipping")).isPresent();
    }
}
```

This is a **module-scope guard**, not a finder for all event types. `ApplicationModules.verify()` validates dependency rules; it does **not** verify that events have sufficient producer/consumer scenarios.

### 2.3. Public Event Contracts and Module Owners

File `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

File `shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.shipping;
```

File `shipping/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.shipping.events;
```

`shipping` is only allowed to depend on the event interface exposed by `orders` in this model. Shipping tests should use `orders.events.OrderSubmitted` rather than `orders.internal.DefaultPlaceOrder`. A Java `public` modifier on an internal type does not automatically make it a public module API.

### 2.4. Sample Inventory and Responsibilities

| Event | Owner | Producer | Critical Consumer | Surface |
|---|---|---|---|---|
| `OrderSubmitted` | orders | `DefaultPlaceOrder` | shipping | `orders::events` |
| `ShipmentRequested` | shipping | `OnOrderSubmitted` | None yet in demo | `shipping::events` |
| `OrderCancelled` | orders | Not implemented; example of future change | System-dependent | Not in sample app |

The third event is an **example of a new event that could emerge**, not a class present in this lesson's code. When a new type appears, the inventory must change before reporting full coverage.

### 2.5. Do Not Trust a Single Scan as Comprehensive

A static search for `publishEvent` can miss publisher wrappers or broker-published events. Scanning an `events` package can miss internal domain events or pick up utility classes. Test reports only observe paths that ran.

Therefore, combine **production code diff reviews**, module/named interface inventories, listeners, and rules requiring producer–consumer scenarios. An automated gate is only as valuable as **what it actually observes**.

## 3. Event–Scenario Ledger and Passing Criteria

### 3.1. Practical Flow

```mermaid
flowchart LR
    O["orders.PlaceOrder"] -->|"publish"| OS["OrderSubmitted"]
    OS -->|"consume"| S["shipping.OnOrderSubmitted"]
    S -->|"publish"| SR["ShipmentRequested"]
    O -->|"public ProductLookup"| C["catalog"]
```

The diagram shows **event flow/runtime**, not the module dependency graph. In static type dependencies, `orders → catalog` and `shipping → orders::events`; `orders` never imports `shipping`.

### 3.2. Seven Required Pairs in the Demo

| Scenario ID | Event | Role/Condition | Minimum Assertion |
|---|---|---|---|
| OS-PUB-VALID | OrderSubmitted | Producer receives valid input | One event, matching ID/payload |
| OS-NO-PUB-PRODUCT | OrderSubmitted | Product does not exist | No event; error thrown |
| OS-NO-PUB-QTY | OrderSubmitted | Quantity equals 0 | No event; catalog not called |
| OS-CONSUME-SHIPPING | OrderSubmitted | Shipping receives event | Shipping status updated |
| OS-REPLAY-SHIPPING | OrderSubmitted | Shipping receives duplicate event | No second shipping request created |
| SR-PUB-HANDLED | ShipmentRequested | Consumer processes successfully | One output event, matching order ID |
| SR-NO-DUP | ShipmentRequested | Shipping re-processes same order | Only one output event in demo |

Two event types, yet **seven obligations**. Counting by type misses negative and replay branches.

### 3.3. Traceable Ledger Structure

```text
eventType: com.acme.shop.orders.events.OrderSubmitted
ownerModule: orders
surface: orders::events
scenarioId: OS-CONSUME-SHIPPING
actorModule: shipping
role: consumer
required: true
testClass: com.acme.shop.shipping.ShippingModuleTests
testMethod: handlesSubmittedAndRequestsShipment
assertions: shipping.received(orderId) and ShipmentRequested.orderId
```

This is an **illustrative format**, not a metadata file that needs to be written for the current task.

### 3.4. Scenario Policy Must Be Risk-Driven

- Event published inside a module with no consumer yet: may need a **producer contract** without a consumer case yet.
- Event handled by multiple consumers: requires **consumer-specific** scenarios.
- Event sent via broker: add schema compatibility and delivery/retry scenarios.
- Event fired after commit: add commit/rollback/async scenarios.
- Event causing business side effects: add duplicate/idempotency scenarios when at-least-once delivery is possible.

Do not add “padding” tests if the contract does not require them. However, exceptions need a reason and owner instead of silently shrinking the denominator.

## 4. Sample Production Code: From OrderSubmitted to ShipmentRequested

The example uses Java 17+ and the **default synchronous** `@EventListener`. `ShippingProjection` stores state only in the JVM; do not use this sample to claim database commits were tested.

### 4.1. Module Structure

```text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── ProductLookup.java
│   └── internal/DemoProductLookup.java
├── orders
│   ├── package-info.java
│   ├── PlaceOrder.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderSubmitted.java
│   └── internal/DefaultPlaceOrder.java
└── shipping
    ├── package-info.java
    ├── ShippingStatus.java
    ├── events
    │   ├── package-info.java
    │   └── ShipmentRequested.java
    └── internal
        ├── ShippingProjection.java
        └── OnOrderSubmitted.java
```

### 4.2. Application and Catalog Contract

File `ShopApplication.java`:

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

File `catalog/ProductLookup.java`:

```java
package com.acme.shop.catalog;

import java.util.UUID;

public interface ProductLookup {
    boolean exists(UUID productId);
}
```

File `catalog/internal/DemoProductLookup.java`:

```java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.ProductLookup;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class DemoProductLookup implements ProductLookup {

    private static final UUID KNOWN_ID = UUID.fromString(
        "00000000-0000-0000-0000-000000000001"
    );

    @Override
    public boolean exists(UUID productId) {
        return KNOWN_ID.equals(productId);
    }
}
```

This is an **in-memory demo provider**, not persistence integration.

### 4.3. Orders API, Event Payload, and Producer

File `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

File `orders/PlaceOrder.java`:

```java
package com.acme.shop.orders;

import java.util.UUID;

public interface PlaceOrder {
    UUID place(UUID productId, int quantity);
}
```

File `orders/events/OrderSubmitted.java`:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
    UUID eventId,
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

File `orders/internal/DefaultPlaceOrder.java`:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.PlaceOrder;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultPlaceOrder implements PlaceOrder {

    private final ProductLookup products;
    private final ApplicationEventPublisher events;

    DefaultPlaceOrder(
            ProductLookup products,
            ApplicationEventPublisher events) {
        this.products = products;
        this.events = events;
    }

    @Override
    public UUID place(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order input");
        }
        if (!products.exists(productId)) {
            throw new IllegalArgumentException("Unknown product");
        }

        UUID orderId = UUID.randomUUID();
        events.publishEvent(new OrderSubmitted(
            UUID.randomUUID(), orderId, productId, quantity
        ));
        return orderId;
    }
}
```

The failure branches publish **no** event. The event only proves the request passed demo validation; it does not prove the order was persisted or committed.

### 4.4. Shipping Query and Output Event

File `shipping/ShippingStatus.java`:

```java
package com.acme.shop.shipping;

import java.util.UUID;

public interface ShippingStatus {
    boolean received(UUID orderId);
}
```

File `shipping/events/ShipmentRequested.java`:

```java
package com.acme.shop.shipping.events;

import java.util.UUID;

public record ShipmentRequested(
    UUID requestId,
    UUID orderId
) {}
```

File `shipping/internal/ShippingProjection.java`:

```java
package com.acme.shop.shipping.internal;

import com.acme.shop.shipping.ShippingStatus;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
class ShippingProjection implements ShippingStatus {

    private final Set<UUID> orderIds =
        ConcurrentHashMap.newKeySet();

    boolean recordIfAbsent(UUID orderId) {
        return orderIds.add(orderId);
    }

    @Override
    public boolean received(UUID orderId) {
        return orderIds.contains(orderId);
    }
}
```

File `shipping/internal/OnOrderSubmitted.java`:

```java
package com.acme.shop.shipping.internal;

import com.acme.shop.orders.events.OrderSubmitted;
import com.acme.shop.shipping.events.ShipmentRequested;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderSubmitted {

    private final ShippingProjection projection;
    private final ApplicationEventPublisher events;

    OnOrderSubmitted(
            ShippingProjection projection,
            ApplicationEventPublisher events) {
        this.projection = projection;
        this.events = events;
    }

    @EventListener
    void on(OrderSubmitted submitted) {
        if (projection.recordIfAbsent(submitted.orderId())) {
            events.publishEvent(new ShipmentRequested(
                UUID.randomUUID(), submitted.orderId()
            ));
        }
    }
}
```

**Limitation:** `ConcurrentHashMap.newKeySet()` prevents duplicates **within the same JVM/state**. If the JVM restarts or crashes between `recordIfAbsent` and `publishEvent`, there is no durable publication guarantee. Dedicated tests with DB constraints/outbox/event publication registry and recovery are needed when the real system requires them.

## 5. Producer Module Tests: Verify Both Publishing and Non-Publishing

Use `@ApplicationModuleTest` on module `orders`, with external `ProductLookup` mocked via its public interface. Producer tests do not need to load `shipping`.

File `src/test/java/com/acme/shop/orders/OrdersModuleTests.java`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.acme.shop.catalog.ProductLookup;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrdersModuleTests {

    @Autowired PlaceOrder orders;

    @MockitoBean ProductLookup catalog;

    @Test
    void publishesSubmittedOnValidInput(PublishedEvents published) {
        UUID productId = UUID.randomUUID();
        when(catalog.exists(productId)).thenReturn(true);

        UUID orderId = orders.place(productId, 2);

        assertThat(published.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.eventId()).isNotNull();
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
            });
        verify(catalog).exists(productId);
    }

    @Test
    void doesNotPublishWhenProductMissing(PublishedEvents published) {
        UUID productId = UUID.randomUUID();
        when(catalog.exists(productId)).thenReturn(false);

        assertThatThrownBy(() -> orders.place(productId, 2))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessage("Unknown product");

        assertThat(published.ofType(OrderSubmitted.class)).isEmpty();
        verify(catalog).exists(productId);
    }

    @Test
    void doesNotPublishWhenQuantityInvalid(PublishedEvents published) {
        assertThatThrownBy(() ->
            orders.place(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Invalid order input");

        assertThat(published.ofType(OrderSubmitted.class)).isEmpty();
        verifyNoInteractions(catalog);
    }
}
```

### 5.1. Mapping to the Ledger

| Scenario ID | JUnit Method | Evidence |
|---|---|---|
| OS-PUB-VALID | `publishesSubmittedOnValidInput` | Event type, count, and all four payload fields |
| OS-NO-PUB-PRODUCT | `doesNotPublishWhenProductMissing` | Exception and no event published |
| OS-NO-PUB-QTY | `doesNotPublishWhenQuantityInvalid` | Exception, catalog not called, and no event published |

### 5.2. Verify the Right Level of Evidence

`PublishedEvents` observes events published inside the Spring module test context. It does **not** prove the `shipping` consumer ran, data committed, or a broker received the event.

`@MockitoBean` belongs to Spring Framework 6.2+. Older Spring Boot/Framework projects may need `@MockBean`. Plain Mockito `@Mock` does not become a Spring bean for constructor injection into `DefaultPlaceOrder`.

Mocking `catalog` is valid because the goal here is **orders producer behavior**, not integration with the real `catalog` implementation.

### 5.3. Avoid False Greens by Mocking the Subject Itself

If `@Autowired PlaceOrder` is replaced by `@MockitoBean PlaceOrder` with a stubbed response, the test only confirms what it programmed into the mock. To mark a producer scenario **QUALIFIED**, the production subject of `orders` must actually be invoked within the test's declared scope.

## 6. Consumer Tests: One Method Can Protect Two Event Contracts

The `shipping` module consumes public `OrderSubmitted` from `orders::events`. Shipping tests must not boot the `orders` producer or bypass `orders.internal` to construct an aggregate.

File `src/test/java/com/acme/shop/shipping/ShippingModuleTests.java`:

```java
package com.acme.shop.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.orders.events.OrderSubmitted;
import com.acme.shop.shipping.events.ShipmentRequested;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class ShippingModuleTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired ShippingStatus status;

    @Test
    void handlesSubmittedAndRequestsShipment(PublishedEvents published) {
        UUID orderId = UUID.randomUUID();
        UUID productId = UUID.randomUUID();

        publisher.publishEvent(new OrderSubmitted(
            UUID.randomUUID(), orderId, productId, 2
        ));

        assertThat(status.received(orderId)).isTrue();

        assertThat(published.ofType(ShipmentRequested.class))
            .singleElement()
            .satisfies(request -> {
                assertThat(request.requestId()).isNotNull();
                assertThat(request.orderId()).isEqualTo(orderId);
            });
    }

    @Test
    void repeatedDeliveryDoesNotRequestShipmentTwice(
            PublishedEvents published) {

        UUID orderId = UUID.randomUUID();

        OrderSubmitted submitted = new OrderSubmitted(
            UUID.randomUUID(), orderId, UUID.randomUUID(), 2
        );

        publisher.publishEvent(submitted);
        publisher.publishEvent(submitted);

        assertThat(status.received(orderId)).isTrue();

        assertThat(published.ofType(ShipmentRequested.class))
            .singleElement()
            .satisfies(request ->
                assertThat(request.orderId()).isEqualTo(orderId));
    }
}
```

### 6.1. Reading All Four Scenario Pairs Correctly

| Event | Scenario ID | Method | Decisive Assertion |
|---|---|---|---|
| `OrderSubmitted` | OS-CONSUME-SHIPPING | `handlesSubmittedAndRequestsShipment` | Shipping status becomes true |
| `ShipmentRequested` | SR-PUB-HANDLED | `handlesSubmittedAndRequestsShipment` | One output event, matching request ID/order ID |
| `OrderSubmitted` | OS-REPLAY-SHIPPING | `repeatedDeliveryDoesNotRequestShipmentTwice` | Same input sent twice without triggering a second emit |
| `ShipmentRequested` | SR-NO-DUP | `repeatedDeliveryDoesNotRequestShipmentTwice` | Only one output event published |

**One JUnit method can be mapped to multiple pairs**, but the reported count of executed methods must not be multiplied by the number of pairs. Scenario coverage measures **contract obligations**; test count measures **methods/invocations**.

### 6.2. Conditions Under Which Synchronous Assertions Are Valid

In the demo code, `@EventListener` uses the default synchronous Spring event multicaster. Thus `publishEvent(...)` triggers the listener within the call chain; right after publishing, the test can observe state and output events.

If an async event multicaster is configured, or the listener changes to `@ApplicationModuleListener` or `@TransactionalEventListener(AFTER_COMMIT)`, **the transaction trigger and waiting mechanism must change**. Do not keep a synchronous test and conclude the event failed or succeeded.

### 6.3. Do Not Call This Duplicate Test Durable Exactly-Once

`ShippingProjection` uses an in-memory set. Publishing the same order twice within one JVM creates only one output event, but:

- A restart wipes the state.
- Two processes maintain two separate sets.
- A crash after updating the set and before publishing the output loses the event.
- No database constraint or atomic transaction protects the shipment.
- Concurrent delivery across multiple workers is untested.

Hence, `OS-REPLAY-SHIPPING` and `SR-NO-DUP` in the demo only pass at the **in-memory/synchronous level**. If the business contract requires durable idempotency, declare an additional **DB/transaction scenario** and test it separately.

### 6.4. Producer and Consumer Scenarios Do Not Replace Cross-Module Integration

`OrdersModuleTests` mocks `ProductLookup` and does not load `shipping`. `ShippingModuleTests` publishes the public event directly and does not run the `orders` use case. Together they localize failures cleanly by owner module, but do not prove **full application wiring**, broker behavior, or real transactions. Those require a separate integration test and dedicated ledger scenarios, rather than labeling two isolated tests “end-to-end passed.”

## 7. JUnit Registry Gate: Verify Every Required Pair Has a Real Test Method

A ledger kept only in documentation can be forgotten. A **JUnit inventory test** can be used to:

1. Confirm event types are registered with an owner module.
2. Compare **required scenario IDs** against existing mappings.
3. Verify the test class exists and resides in the owner package of the module under test.
4. Verify the class has `@ApplicationModuleTest` and the method has `@Test`.
5. Catch renamed or deleted test methods.

This is a **MAPPED gate**, not an execution gate. Nor does it automatically discover a new event type outside the manifest; an independent production event inventory/diff is required.

### 7.1. EventScenarioInventoryTests Using JUnit 5 and Reflection

File `src/test/java/com/acme/shop/EventScenarioInventoryTests.java`:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.orders.events.OrderSubmitted;
import com.acme.shop.shipping.events.ShipmentRequested;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

class EventScenarioInventoryTests {

    private static final Map<Class<?>, Set<String>> REQUIRED = Map.of(
        OrderSubmitted.class, Set.of(
            "OS-PUB-VALID",
            "OS-NO-PUB-PRODUCT",
            "OS-NO-PUB-QTY",
            "OS-CONSUME-SHIPPING",
            "OS-REPLAY-SHIPPING"
        ),
        ShipmentRequested.class, Set.of(
            "SR-PUB-HANDLED",
            "SR-NO-DUP"
        )
    );

    private record Mapping(
        Class<?> eventType,
        String scenarioId,
        String eventOwner,
        String testModule,
        String testClass,
        String testMethod
    ) {}

    private static final List<Mapping> MAPPINGS = List.of(
        new Mapping(
            OrderSubmitted.class, "OS-PUB-VALID", "orders", "orders",
            "com.acme.shop.orders.OrdersModuleTests",
            "publishesSubmittedOnValidInput"
        ),
        new Mapping(
            OrderSubmitted.class, "OS-NO-PUB-PRODUCT",
            "orders", "orders",
            "com.acme.shop.orders.OrdersModuleTests",
            "doesNotPublishWhenProductMissing"
        ),
        new Mapping(
            OrderSubmitted.class, "OS-NO-PUB-QTY",
            "orders", "orders",
            "com.acme.shop.orders.OrdersModuleTests",
            "doesNotPublishWhenQuantityInvalid"
        ),
        new Mapping(
            OrderSubmitted.class, "OS-CONSUME-SHIPPING",
            "orders", "shipping",
            "com.acme.shop.shipping.ShippingModuleTests",
            "handlesSubmittedAndRequestsShipment"
        ),
        new Mapping(
            OrderSubmitted.class, "OS-REPLAY-SHIPPING",
            "orders", "shipping",
            "com.acme.shop.shipping.ShippingModuleTests",
            "repeatedDeliveryDoesNotRequestShipmentTwice"
        ),
        new Mapping(
            ShipmentRequested.class, "SR-PUB-HANDLED",
            "shipping", "shipping",
            "com.acme.shop.shipping.ShippingModuleTests",
            "handlesSubmittedAndRequestsShipment"
        ),
        new Mapping(
            ShipmentRequested.class, "SR-NO-DUP",
            "shipping", "shipping",
            "com.acme.shop.shipping.ShippingModuleTests",
            "repeatedDeliveryDoesNotRequestShipmentTwice"
        )
    );

    @Test
    void everyRequiredScenarioIsMapped() {
        for (var entry : REQUIRED.entrySet()) {
            Set<String> mapped = MAPPINGS.stream()
                .filter(m -> m.eventType().equals(entry.getKey()))
                .map(Mapping::scenarioId)
                .collect(Collectors.toSet());

            assertThat(mapped)
                .as("Scenarios for %s",
                    entry.getKey().getSimpleName())
                .containsExactlyInAnyOrderElementsOf(entry.getValue());
        }

        assertThat(MAPPINGS.stream()
            .map(Mapping::eventType)
            .collect(Collectors.toSet()))
            .containsExactlyInAnyOrderElementsOf(REQUIRED.keySet());
    }

    @Test
    void mappingsPointToJUnitTestsInExpectedModules()
            throws Exception {

        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        for (Mapping row : MAPPINGS) {
            assertThat(modules.getModuleByName(row.eventOwner()))
                .isPresent();
            assertThat(modules.getModuleByName(row.testModule()))
                .isPresent();

            assertThat(row.eventType().isRecord()).isTrue();
            assertThat(Modifier.isPublic(
                row.eventType().getModifiers())).isTrue();

            assertThat(row.eventType().getPackageName())
                .isEqualTo(
                    "com.acme.shop." + row.eventOwner() + ".events"
                );

            Class<?> testClass = Class.forName(
                row.testClass(),
                false,
                getClass().getClassLoader()
            );

            assertThat(testClass.getPackageName())
                .isEqualTo("com.acme.shop." + row.testModule());

            assertThat(testClass.isAnnotationPresent(
                ApplicationModuleTest.class
            )).isTrue();

            Method method = testClass.getDeclaredMethod(
                row.testMethod(), PublishedEvents.class
            );

            assertThat(method.isAnnotationPresent(Test.class))
                .as("%s#%s must be @Test",
                    row.testClass(), row.testMethod())
                .isTrue();
        }
    }
}
```

### 7.2. Why Use the Method Signature (PublishedEvents)?

In the example, all mapped test methods accept a `PublishedEvents` parameter provided by Spring Modulith Test/JUnit resolver. Thus `getDeclaredMethod(name, PublishedEvents.class)` is a **specific** check.

When a project uses `@ParameterizedTest`, `@TestFactory`, nested tests, or composed annotations, extend the detection rules and JUnit Platform result parsing. Never treat a valid method with a different signature as “missing a scenario” just because the manifest does not support it yet.

### 7.3. Under What Changes Does This Gate Turn Red?

| Change | Result |
|---|---|
| Remove `OS-NO-PUB-QTY` from `MAPPINGS` | Missing required pair |
| Rename `handlesSubmittedAndRequestsShipment` | Reflection cannot find method |
| Move shipping test outside the `shipping` package | Package check fails |
| Remove `@Test` on mapped method | Annotation check fails |
| Lose `shipping` module in module detection | Module discovery check fails |
| Change event record to a class violating demo convention | Record/type check fails |

However, the gate does **not** inspect assertion bodies. An empty `@Test` method still passes reflection. Nor does it automatically detect a new `OrderCancelled` event before it enters inventory/`REQUIRED`. Test execution, assertion review, and event inventory diffs are still required.

### 7.4. Do Not Use Reflection to Bypass Module Boundaries

Reflection in `EventScenarioInventoryTests` only inspects **metadata of public event types and test classes**. It does not invoke internal constructors or repositories of other modules. Never turn inventory utilities into a tool to access `orders.internal.*` from `shipping` tests.

## 8. JUnit XML: MAPPED Differs from EXECUTED and PASSED

A mapping containing class/method names is only **declarative** evidence. For each pair, the system must link that mapping to a JUnit testcase from the **CI run on the exact commit**.

### 8.1. Report Sources and Join Keys

```text
(eventType, scenarioId)
  -> (testClass FQCN, method)
  -> (JUnit XML classname, testcase name)
  -> result: executed/skipped/failure/error/pass
  -> qualification: assertions + environment + risk
```

An abbreviated JUnit XML:

```xml
<testsuite tests="3" failures="0" errors="0" skipped="0">
  <testcase
      classname="com.acme.shop.orders.OrdersModuleTests"
      name="publishesSubmittedOnValidInput"/>
  <testcase
      classname="com.acme.shop.orders.OrdersModuleTests"
      name="doesNotPublishWhenProductMissing"/>
  <testcase
      classname="com.acme.shop.orders.OrdersModuleTests"
      name="doesNotPublishWhenQuantityInvalid"/>
</testsuite>
```

Common report paths:

```text
Maven Surefire: target/surefire-reports/TEST-*.xml
Maven Failsafe: target/failsafe-reports/TEST-*.xml
Gradle test:    build/test-results/test/TEST-*.xml
Gradle integrationTest (if present):
                build/test-results/integrationTest/TEST-*.xml
```

These are **common conventions**; projects can alter output paths per build task. Do not reuse reports from a previous run.

### 8.2. Correlation Algorithm Needed in CI

```text
eligibleEvents = production event inventory
requiredPairs  = required (eventType, scenarioId)
mapping        = pair -> test class + method
reports        = JUnit XML of current CI run and commit

for each pair in requiredPairs:
    if mapping missing:
        status = UNMAPPED
        continue

    testcase = find actual execution result for mapping[pair]

    if testcase missing:
        status = NOT_EXECUTED
    else if testcase skipped:
        status = SKIPPED
    else if testcase has failure/error:
        status = FAILED
    else:
        status = PASSED

    qualified = review assertions and semantics of scenario
    # PASSED does not imply QUALIFIED automatically

fail CI for a required pair without acceptable evidence
```

This is **pseudocode**, not an executed script. With dynamic/parameterized tests, testcase names may contain display names or invocation indices. Verify the join key against real JUnit engine reports instead of fuzzy-matching names to inflate coverage.

### 8.3. Formulas for Scenario Pairs

Let `R` be the set of required pairs:

\[
\operatorname{MappedPairs} =
\frac{|R\cap M|}{|R|}\times100\%
\]

\[
\operatorname{ExecutedPairs} =
\frac{|R\cap X|}{|R|}\times100\%
\]

\[
\operatorname{PassedPairs} =
\frac{|R\cap P|}{|R|}\times100\%
\]

**Event complete** is a separate metric: an event is complete only when **all required pairs of that event** have passing evidence per policy, not merely when any single test exists.

### 8.4. Example: Two Events Have Tests, Yet Replay Is Missing

Suppose three producer tests and `handlesSubmittedAndRequestsShipment` pass, while `repeatedDeliveryDoesNotRequestShipmentTwice` is filtered out:

| Event | Required Pairs | Mapped | Passed | Not Run |
|---|---:|---:|---:|---|
| OrderSubmitted | 5 | 5 | 4 | OS-REPLAY-SHIPPING |
| ShipmentRequested | 2 | 2 | 1 | SR-NO-DUP |
| **Total** | **7** | **7** | **5** | **2** |

Thus:

- **Event presence**: 2/2 = 100%.
- **Mapped pairs**: 7/7 = 100%.
- **Passed pairs**: 5/7 ≈ 71.4%.
- **Event complete**: 0/2 under a policy requiring all required pairs.

Two scenarios are missing because **one JUnit method did not run**, not because two tests failed. Report **NOT_EXECUTED**, avoiding mislabeling them **FAILED**.

### 8.5. Minimum Conditions to Prevent False-Green Coverage

- The runner actually discovers the required tests.
- No `@Disabled` or filtering drops the class/method.
- JUnit XML belongs to the exact build revision.
- Scenario mappings do not disappear when tests are absent.
- Event inventory does not pull its denominator from test classes.
- Tests assert real outcomes, not just `contextLoads()` or mocked subjects.
- Integration obligations are not marked passed by a publisher test alone.

## 9. After-Commit, Async, Retry, and Database Events Need Separate Scenarios

### 9.1. Separate Four Evidence Tiers

| Evidence | Typical Scenario | Does Not Automatically Prove |
|---|---|---|
| **Published** | Producer publishes the right payload | Consumer processed it |
| **Handled** | Consumer processes input and produces outcome | Result was committed |
| **Committed** | DB/transaction integration after commit | Event replay/recovery works |
| **Recovered/Externalized** | Retry/pub registry/broker contract | Downstream success without consumer evidence |

In the demo, `OrderSubmitted` is published inside a method without persistence transactions; `OnOrderSubmitted` uses synchronous `@EventListener`; the projection stores state in the JVM. The tests in sections 5–6 must therefore **not** be counted as after-commit, durable DB, or broker recovery scenarios.

### 9.2. When Switching to @ApplicationModuleListener

`@ApplicationModuleListener` supports transactional/asynchronous event processing semantics depending on the Spring Modulith version and configuration. When migrating from `@EventListener`:

1. Does the producer have an appropriate transaction?
2. Does the test allow the transaction to **actually commit**, or is it rolling back at the end?
3. When does the listener run, and is async waiting needed?
4. Do data assertions read post-commit from an appropriate transaction/context?
5. Is the publication registry configured if durable delivery/recovery is desired?
6. Can listener errors/retries cause duplicate side effects?

A `@Transactional` test in Spring Test normally rolls back at the end of the test. A `@TransactionalEventListener(AFTER_COMMIT)` listener does not automatically fire if the test never commits.

### 9.3. Scenario API Only Makes Sense with the Right Setup

Spring Modulith Test provides `Scenario` to trigger an action and wait for an event or observable state. Illustrative fragment:

```java
// Illustrative fragment, not a standalone test class you can copy and run.
// Requires matching transaction, listener, and API/version configuration.
@Autowired Scenario scenario;
@Autowired ApplicationEventPublisher publisher;

@Test
void waitsForShipmentRequested() {
    UUID orderId = UUID.randomUUID();

    OrderSubmitted input = new OrderSubmitted(
        UUID.randomUUID(), orderId, UUID.randomUUID(), 2
    );

    scenario
        .stimulate(() -> publisher.publishEvent(input))
        .andWaitForEventOfType(ShipmentRequested.class)
        .toArriveAndVerify(output ->
            assertThat(output.orderId()).isEqualTo(orderId));
}
```

If the listener runs after commit, configure **proper commit semantics**, rather than just adding `Scenario` to a synchronous test. Avoid fixed `Thread.sleep(...)` calls, which cause false passes/failures depending on CI speed.

### 9.4. Testcontainers Helps Verify Persistence, Not Replace Assertions

For a durable shipping request, a schema might look like:

```sql
CREATE TABLE shipping_request (
    request_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    status VARCHAR(30) NOT NULL,
    CONSTRAINT uq_shipping_request_order UNIQUE (order_id)
);
```

This is an illustrative schema for a **one request per order** domain. If the domain allows multiple shipments/parcels, the key must differ.

A durable idempotency scenario needs to:

- Publish/replay the same input against an appropriate real DB environment.
- Allow transactions to commit/rollback per contract.
- Await results after listener completion if async.
- Re-read state through a separate transaction/context if needed.
- Assert record counts/business effects, not only a boolean `received`.
- Test concurrent deliveries if multiple workers exist.
- If a failure occurs between commit and publishing the output event, verify recovery/outbox per real configuration.

`Testcontainers` provides an authentic database environment, but **container startup PASS is not scenario PASS**.

### 9.5. Publication Registry and Brokers Need Contract-Specific Scenarios

When using the event publication registry, scenarios may be needed for incomplete publications, retry/republication, completion, and reprocessing. When using a broker, add serialization/schema compatibility, publishing acknowledgements, duplicate delivery, and consumer outcome.

Do not treat `PublishedEvents` or a registry row as proof of downstream processing without corresponding outcome assertions. Each obligation should have an **owned scenario ID** mapped to its own test/integration report.

## 10. CI Quality Gate, Red–Green Testing, and Checklist

The end goal is not a colorful dashboard, but **ensuring an event/consumer change missing a scenario turns a required check red**.

### 10.1. Four Independent Gates

```mermaid
flowchart TD
    PR["PR / commit"] --> ARCH["Module discovery + ApplicationModules.verify()"]
    PR --> INV["Production event inventory / consumer diff"]
    ARCH --> MAP["EventScenarioInventoryTests"]
    INV --> MAP
    MAP --> M{"Required pairs MAPPED?"}
    M -->|No| FIX["Block merge and add scenario/test"]
    M -->|Yes| RUN["JUnit module tests + integration when needed"]
    RUN --> XML["JUnit XML of current run"]
    XML --> JOIN["Join (event,scenario) with testcase"]
    JOIN --> PASS{"Executed, passed, qualified?"}
    PASS -->|No| FIX
    PASS -->|Yes| REVIEW["Ready for review/merge"]
```

- **Architecture gate:** `ApplicationModules.verify()`, validating `@NamedInterface`/`allowedDependencies` and the dependency graph.
- **Inventory gate:** presence of all events, producers/consumers, and required scenario IDs.
- **Mapping/execution gate:** real test classes/methods and JUnit results from the current CI run.
- **Behavior/integration gate:** payloads, negative paths, consumer outcomes, commits, idempotency, and recovery when required.

### 10.2. Architecture Test Separate from Coverage

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

A green `verify()` does not mean all event scenarios were tested. Conversely, green event tests do not replace `verify()` if another production class references an internal type of another module.

### 10.3. Illustrative CI Commands

```bash
# Maven: requires appropriate Surefire/Failsafe/profiles configuration.
./mvnw -B clean verify

# Gradle: if an integrationTest task exists, invoke it per configuration.
./gradlew clean test
```

These are reference commands, **not executed runs**. CI must verify executed/skipped counts, required tasks, and the commit SHA of JUnit reports. A single `BUILD SUCCESS` line does not prove all required scenarios ran.

### 10.4. Negative Testing by Fault Category

| Fault Introduced on Temp Branch | Gate That Must Turn Red | Why |
|---|---|---|
| Delete `OS-NO-PUB-QTY` from MAPPINGS | Mapping gate | Required pair loses mapping |
| Rename `publishesSubmittedOnValidInput` | JUnit reflection gate | Evidence no longer exists |
| `@Disabled` on `ShippingModuleTests` | Execution gate | JUnit lacks passing execution result |
| Filter out replay test | JUnit XML gate | OS-REPLAY and SR-NO-DUP lack execution |
| Corrupt `OrderSubmitted.quantity` | Producer module test | Payload assertion fails |
| Remove `OnOrderSubmitted` listener | Consumer module test | Shipping state/output event wrong |
| Remove `recordIfAbsent` guard | Replay scenario test | Two output events in JVM |
| Add `OrderCancelled` without updating inventory | Event inventory diff gate | New event unaccounted for |
| Add notifications consumer without scenario | Consumer inventory review | One actor lacks evidence |
| Let shipping import `orders.internal` | `ApplicationModules.verify()` | Crosses public module API |
| With real DB, create two shipping rows | DB/idempotency integration | Duplicated business effect |

After verifying each gate can turn red, **restore valid code** and run all required checks on the commit intended for merge. Do not keep intentional violations on the main branch.

### 10.5. Verification Checklist Before Reporting Event Coverage

| # | Question | Evidence |
|---|---|---|
| 1 | Is the event inventory independent of test source? | List of production event types |
| 2 | Does each event have an owner and API surface? | Module metadata and package |
| 3 | Is the event's producer identified? | Use case/publisher |
| 4 | Are all critical consumers captured? | Listener/subscriber map |
| 5 | Do required scenarios have clear IDs? | Event–scenario ledger |
| 6 | Does producer success assert type/count/payload? | `PublishedEvents` |
| 7 | Are negative/no-event scenarios present where contracted? | Exception/absence assertions |
| 8 | Does each critical consumer have a behavior test? | State/output assertions |
| 9 | Are replay/duplicates considered when delivery can repeat? | Idempotency scenario |
| 10 | Are after-commit/rollback obligations captured? | Transaction test if applicable |
| 11 | Are externalization/schema/recovery categorized? | Integration contract |
| 12 | Does every required pair have a valid test class/method? | Inventory JUnit gate |
| 13 | Did the test run on the current commit? | JUnit XML and CI metadata |
| 14 | Are skipped, failed, and not executed distinguished? | Per-pair status |
| 15 | Do tests assert real outcomes, not just contextLoads? | Source review |
| 16 | Were any new events/consumers omitted from the denominator? | Production diff review |
| 17 | Does architecture verification run independently? | Module verification report |
| 18 | Has the quality gate passed negative testing? | Red–green evidence |

### 10.6. Hands-On Exercise

**Context:** the team has `OrderSubmitted` and `ShipmentRequested`; each event has at least one test, but there is no scenario-level report yet.

**Round A — Inventory.** Identify both event contracts, owner modules, producers, and consumers. Confirm named interfaces and dependency direction are valid.

**Round B — Build the ledger.** Create the seven pairs from section 3; specify producer positive/negative, consumer handling, and duplicate behavior. If an event gains another consumer, add dedicated scenarios.

**Round C — Write tests.** Use `OrdersModuleTests` with `PublishedEvents` and `@MockitoBean ProductLookup`; use `ShippingModuleTests` with the public input event, output event, and replay assertion.

**Round D — Verify registry.** Write `EventScenarioInventoryTests` to check required pairs and mappings to JUnit methods. Add a process to detect new events/consumers outside the registry.

**Round E — Correlate execution.** Run the suite, read JUnit XML, map each pair by method. Disable the replay test and report **5/7 passed, 2/7 NOT_EXECUTED** rather than claiming 2/2 event types are sufficient.

**Round F — Deepen by risk.** If the production listener moves to after-commit/async or DB persistence, add commit, rollback, duplicate, and retry/recovery scenarios backed by real integration evidence.

**Round G — Red–green.** Corrupt a payload, remove a listener, or drop a mapping to prove the right gate turns red; restore, run required checks, and emit the report with the commit SHA.

### 10.7. Review Questions

**1. Both event types are mentioned in a test—is that enough to report 100% scenario coverage?** No. Each event may have multiple required pairs.

**2. Why must the inventory not come solely from `PublishedEvents` in tests?** Because untested events disappear from the denominator.

**3. Can one shipping test map to both `OrderSubmitted` and `ShipmentRequested`?** Yes, if it asserts both consumer state and the output event.

**4. Does a reflection registry test prove the JUnit test ran?** No. It only proves the mapping exists; a JUnit execution report is needed.

**5. Do `@Disabled` or tag-filtered tests count as PASSED?** No. Report SKIPPED/NOT_EXECUTED per actual results.

**6. Does a duplicate test with an in-memory set prove idempotency across restarts?** No. DB/transaction/recovery scenarios are needed.

**7. Does passing `PublishedEvents` prove an after-commit consumer processed the event?** No. Publication, handling, and commit are distinct pieces of evidence.

**8. Does adding a new consumer for an old event change event presence?** Perhaps not; however, the required scenario ledger must add the new consumer.

**9. What does `ApplicationModules.verify()` check?** Module dependency boundaries according to the model, not whether every event scenario ran.

**10. Do all internal events need to become named interfaces to be tested?** No. Public/named interfaces are only for exposed contracts; internal events can be tested within the owner module.

## Conclusion

To **measure which events have corresponding scenarios**, derive the **event inventory from production**, identify producers, consumers, and **required event–scenario pairs**, and connect each pair to a **JUnit method, assertions, and execution result from the right CI run**. An event appearing in a test only proves **presence**, not that all of its obligations have been verified.

In **SPRING_MODULITH_VERIFICATION_TESTING**, `ApplicationModules.verify()` guards dependency boundaries and named interfaces; `@ApplicationModuleTest` with `PublishedEvents` verifies producer/consumer behavior; `Scenario`, database/transaction integration, and recovery tests protect async, after-commit, and replay obligations when the application requires them. When **event inventory diffs**, **scenario mappings**, **JUnit XML**, and **CI quality gates** are maintained independently, an untested new event, an unverified new consumer, a skipped replay test, or a bad payload surfaces as a **named, evidenced gap**, instead of being masked by an “event coverage 100%” metric.

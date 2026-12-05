# Correlation ID Between Stimulus and Listener

When testing events in Spring Modulith, a *stimulus* can be a `placeOrder(...)` call, a business command, or an incoming event. That call triggers one or more events; listeners in other modules receive them and produce side effects. If a test merely asserts "wait for an `OrderPlaced` to appear," it can accidentally match an event from another operation, especially when tests run in parallel or listeners run asynchronously.

A **Correlation ID** is an identifier generated or accepted at the start of a business flow and **propagated consistently** across related steps. That lets the test ask precisely: "Which event and which side effect belong to **this stimulus**?" rather than accepting any event of the same type.

This lesson belongs to the **Observability tests** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will design a correlation ID flow between `order` and `billing`, practice with `@ApplicationModuleTest`, `@RecordApplicationEvents`, `Scenario`, and integration tests; distinguish correlation from Event Publication Registry completion; and combine `ApplicationModules.verify()` with CI quality gates to prevent invalid dependencies, misattributed events, and data regressions.

> **Main idea:** A correlation ID is valuable when it travels from **stimulus → event → listener → side effects/logs**, and tests verify **the exact same value** at each milestone. A correlation ID **does not automatically guarantee** event delivery, transaction commit, correct listener execution, or exactly-once processing.

## 1. The Problem: Waiting for the Right Event Type from the Wrong Transaction

Suppose two calls happen close together:

- Stimulus A: create an order for `SKU-101`.
- Stimulus B: create an order for `SKU-202`.

Both emit `OrderPlaced`. The `billing` listener may receive the two events in a different order from when the calls began. A test written like this cannot tell them apart:

```java
// WEAK EXAMPLE: checks event type only.
assertThat(events.stream(OrderPlaced.class).findAny()).isPresent();
```

The test can PASS thanks to event B even if operation A emitted nothing. Similarly, a test checking "an invoice row exists" without linking that row to the current order can PASS using data created by another test.

Instead, stimulus A creates a unique `correlationId` and passes it into the call:

```java
UUID correlationId = UUID.randomUUID();
UUID orderId = orders.placeOrder(
        "SKU-101", 2, correlationId
);
```

Then you must verify `OrderPlaced.correlationId()` **equals** `correlationId`, and the invoice created by the listener also carries that correlation ID.

```mermaid
sequenceDiagram
    participant Test as Test / Stimulus
    participant Order as order
    participant Event as OrderPlaced
    participant Billing as billing listener
    participant DB as billing_invoices
    Test->>Test: generate correlationId = C1
    Test->>Order: placeOrder(SKU-101, 2, C1)
    Order->>Order: save orderId = O1
    Order->>Event: publish(OrderPlaced(O1, C1))
    Event-->>Billing: deliver event (possibly post-commit)
    Billing->>DB: write invoice(orderId=O1, correlationId=C1)
    Test-->>DB: poll and query by O1 + C1
    DB-->>Test: exactly one matching row
```

The diagram above describes **data association**. It makes no commitment about dispatch timing: pre/post-commit behavior, asynchronous execution, and publication persistence depend on the listener, transactions, and actual Spring Modulith configuration.

## 2. How Does Correlation ID Differ from `orderId`, `eventId`, and `traceId`?

Different IDs serve different purposes; mixing them up makes tests and logs hard to interpret.

| Identifier | Represents | Typical lifecycle | In testing |
| --- | --- | --- | --- |
| **`correlationId`** | A business flow or request tracked across steps | Can stay constant across multiple events/listeners | Matches stimulus to events and side effects |
| **`orderId`** | An order entity/aggregate | Persists across the order lifecycle | Verifies order/invoice data belongs to the right order |
| **`eventId`** | One distinct event emission instance | Unique per event | Message-level deduplication, retry verification |
| **`causationId`** | The event/command that directly caused the next event | Changes at each step in a chain | Traces parent–child causality between events |
| **`traceId`** | Distributed observability trace from telemetry | Depends on trace scope and sampling | Links spans/logs in tracing |
| **`requestId`** | An HTTP/message request at the entry point | May belong only to the initial request | Investigates incoming request |

In a simple order-creation call, `correlationId` *may* equal a request ID, yet that is an **intentional convention**, not something Spring Modulith does automatically. If a flow spans retries, queues, or multiple HTTP calls, a business correlation ID may need to outlive a single technical `traceId`.

An `orderId` may suffice as a linking key for **a flow handling a single order**. However, if a business action creates multiple orders, emits multiple events, or spans multiple steps, a dedicated correlation ID expresses the shared relationship without overloading aggregate identity.

**Do not mechanically use `correlationId` as an idempotency key.** If the same flow legitimately triggers multiple actions, a single correlation ID could collapse them and inadvertently block required work. Idempotency usually relies on `eventId`, `orderId` paired with action type, or a well-defined business key.

## 3. Correlation ID Design Rules

A testable and maintainable design should standardize:

1. **Single creation source:** decide which boundary generates the correlation ID—for example a controller, API command handler, or test stimulus—rather than having each listener mint a new value.
2. **Explicit propagation:** carry the ID in command/event payloads or contracted metadata; never rely solely on `ThreadLocal`.
3. **Immutable across hops:** listeners preserve the correlation ID from the incoming event when persisting state or emitting subsequent events.
4. **Present in logs:** use a consistent key like `correlationId` across publisher and listener; if using MDC, set and clear it cleanly around the execution scope.
5. **Separate business data from telemetry:** correlation ID links business flow; trace ID serves tracing; both can be logged when helpful.
6. **Validation rules:** define behavior when input lacks an ID. In this example, `null` fails fast; other systems may let the entry service generate an ID once.
7. **No sensitive data:** use random UUIDs or opaque identifiers; never put emails, card numbers, or personal data into a correlation ID.
8. **Negative verification:** tests prove events from stimulus B **do not cause** stimulus A's test to PASS.

In what follows, we use `UUID correlationId` as the cross-module contract. This is **an example design choice**, not a built-in Spring Modulith annotation or API.

## 4. Module Design: `order` Emits, `billing` Receives

Suppose `StoreApplication` sits in the root package `com.example.store` and subpackages are application modules under default detection:

```text
com.example.store
├── StoreApplication.java
├── order/                                  ← application module
│   ├── OrderPlacementService.java         ← business entry point
│   ├── events/
│   │   ├── package-info.java             ← @NamedInterface("events")
│   │   └── OrderPlaced.java              ← payload with correlationId
│   └── internal/
│       ├── OrderEntity.java
│       └── OrderRepository.java
└── billing/                                ← application module
    ├── package-info.java                  ← allowedDependencies=order::events
    └── internal/
        ├── OrderPlacedListener.java
        └── InvoiceService.java
```

In this model, `order` owns the order-creation transaction and `OrderPlaced`; `billing` owns invoices and the listener. **`billing` references `order::events`**, while `order` never imports repositories or services from `billing`.

```mermaid
flowchart LR
    subgraph ORDER["order (closed module)"]
        PLACE["OrderPlacementService"]
        EVT["events: OrderPlaced"]
        DATA["internal: OrderRepository"]
        PLACE --> DATA
        PLACE -->|"publish"| EVT
    end
    subgraph BILL["billing (closed module)"]
        LISTENER["OrderPlacedListener"]
        INV["InvoiceService + billing_invoices"]
        LISTENER --> INV
    end
    LISTENER -->|"allowed: order::events"| EVT
    PLACE -.->|"no import"| INV
```

### Exposed Event API

File `src/main/java/com/example/store/order/events/package-info.java`:

```java
/**
 * Business events from order exposed to other modules.
 * Must not expose internal entities or repositories.
 *
 * <p>correlationId is preserved from the order-placement request.
 * eventId uniquely identifies this specific event instance.
 */
@org.springframework.modulith.NamedInterface("events")
package com.example.store.order.events;
```

File `OrderPlaced.java`:

```java
package com.example.store.order.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID correlationId,
        UUID orderId,
        String sku,
        int quantity,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid event payload");
        }
    }
}
```

Using a public record prevents consuming modules from reading `OrderEntity`. `eventId` is **unique per event**, whereas `correlationId` is **shared across the flow**; the two values should not default to being equal.

`billing` is restricted to this event API:

```java
// src/main/java/com/example/store/billing/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::events"
)
package com.example.store.billing;
```

## 5. Producer: Accepting Correlation ID from Stimulus and Passing It to the Event

To give the example a real transaction, `order` uses a minimal JPA entity:

```java
// order/internal/OrderEntity.java
package com.example.store.order.internal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "shop_orders")
public class OrderEntity {

    @Id
    private UUID id;

    private String sku;
    private int quantity;
    private UUID correlationId;

    protected OrderEntity() {}

    public OrderEntity(
            UUID id, String sku, int quantity, UUID correlationId) {
        this.id = id;
        this.sku = sku;
        this.quantity = quantity;
        this.correlationId = correlationId;
    }

    public UUID getId() {
        return id;
    }
}
```

Internal repository:

```java
// order/internal/OrderRepository.java
package com.example.store.order.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

/** Java-public but still resides inside the internal package of module order. */
public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
```

Service in the root package of `order`:

```java
// order/OrderPlacementService.java
package com.example.store.order;

import com.example.store.order.events.OrderPlaced;
import com.example.store.order.internal.OrderEntity;
import com.example.store.order.internal.OrderRepository;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPlacementService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderPlacementService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID placeOrder(
            String sku, int quantity, UUID correlationId) {

        Objects.requireNonNull(correlationId, "correlationId");

        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        UUID orderId = UUID.randomUUID();
        orders.save(new OrderEntity(
                orderId, sku, quantity, correlationId
        ));

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), // dedicated eventId for this event
                correlationId,     // preserved from stimulus
                orderId,
                sku,
                quantity,
                Instant.now()
        ));

        return orderId;
    }
}
```

This is **illustrative code for testing**: it requires Spring Data JPA, a transaction manager, a `shop_orders` schema, and an appropriate test datasource. In production, you also need an idempotency policy for `placeOrder` itself: a retried request can create a duplicate order without a command ID or unique constraint.

Key points:

- The test creates `correlationId` **once** and passes it into the service.
- The service does not call `UUID.randomUUID()` to **overwrite** the received correlation ID; it only generates separate IDs (`orderId` and `eventId`) for their own purposes.
- `@Transactional` applies when the service is invoked through a Spring proxy; self-invocation from another method on the same object may bypass the transaction proxy.
- `publishEvent` is called while the transaction is active, so a recorder can observe the event before database commit; post-commit tests must be written differently.

If the application accepts correlation IDs via HTTP headers, enforce length/format validation, trust rules, and fallback generation when invalid. **Never blindly trust an externally supplied ID** across a security boundary.

## 6. Producer Test: `@RecordApplicationEvents` Matching Stimulus to Event

The first test confirms **the exact operation emitted the exact event**, without needing `billing` running.

```java
// src/test/java/com/example/store/order/OrderCorrelationPublicationTest.java
package com.example.store.order;

import com.example.store.order.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
@RecordApplicationEvents
class OrderCorrelationPublicationTest {

    @Autowired
    OrderPlacementService orders;

    @Autowired
    ApplicationEvents recordedEvents;

    @Test
    void correlatesPublishedEventWithStimulus() {
        UUID correlationId = UUID.randomUUID();

        UUID orderId = orders.placeOrder(
                "SKU-101", 2, correlationId
        );

        var matches = recordedEvents.stream(OrderPlaced.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .toList();

        assertThat(matches).hasSize(1);

        OrderPlaced event = matches.get(0);
        assertThat(event.orderId()).isEqualTo(orderId);
        assertThat(event.correlationId()).isEqualTo(correlationId);
        assertThat(event.eventId()).isNotNull();
        assertThat(event.sku()).isEqualTo("SKU-101");
        assertThat(event.quantity()).isEqualTo(2);
    }

    @Test
    void invalidStimulusDoesNotPublishEvent() {
        UUID correlationId = UUID.randomUUID();

        assertThatThrownBy(() ->
                orders.placeOrder("", 0, correlationId)
        ).isInstanceOf(IllegalArgumentException.class);

        long published = recordedEvents.stream(OrderPlaced.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .count();

        assertThat(published).isZero();
    }
}
```

**Why filter by correlation ID?** A test context may emit events from other actions; checking only whether *any* `OrderPlaced` exists can yield a false PASS. Combining `correlationId` with `orderId` also catches bugs where the service emits one event but populates the wrong order.

**Limitation:** `ApplicationEvents` records events **published** in the Spring Test context; it does not prove the `billing` listener handled them or the Event Publication Registry marked completion. An isolated `@ApplicationModuleTest` on `order` normally does not boot `billing` either.

**Test data:** the example needs a datasource/schema for the JPA repository. You can swap JPA for a valid test double when testing only the producer, but keep dedicated transaction/database tests when data consistency is a business requirement.

### Pitfall: Unintended `@Transactional` on the Test

Putting `@Transactional` on a test method or class causes Spring Test to roll back the test-managed transaction after each test by default. `AFTER_COMMIT` listeners may **never run** because no real commit happens. Therefore, when testing listener execution, invoke a transactional service via its proxy so it commits before the test waits for side effects, or deliberately use `TestTransaction`/`TransactionTemplate`.

The test above intentionally **omits `@Transactional` on the test class**. It tests event publication, without claiming the entire end-to-end flow completed.

## 7. Using Spring Modulith `Scenario` to Wait for the Right Event

In Spring Modulith versions supporting the test scenario API, `org.springframework.modulith.test.Scenario` lets you express **the stimulus and expected condition** as a fluent chain.

Example test in package `order`:

```java
// src/test/java/com/example/store/order/OrderScenarioCorrelationTest.java
package com.example.store.order;

import com.example.store.order.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderScenarioCorrelationTest {

    @Autowired
    OrderPlacementService orders;

    @Test
    void waitsForEventBelongingToThisStimulus(Scenario scenario) {
        UUID correlationId = UUID.randomUUID();

        scenario.stimulate(() ->
                    orders.placeOrder("SKU-101", 2, correlationId)
                )
                .andWaitForEventOfType(OrderPlaced.class)
                .matching(event ->
                        correlationId.equals(event.correlationId()))
                .toArriveAndVerify(event -> {
                    assertThat(event.correlationId())
                            .isEqualTo(correlationId);
                    assertThat(event.orderId()).isNotNull();
                    assertThat(event.eventId()).isNotNull();
                });
    }
}
```

Reading the chain:

1. `stimulate(...)`: triggers the use case, here calling the order-placement service.
2. `andWaitForEventOfType(OrderPlaced.class)`: narrows observation to the required event type.
3. `matching(...)`: **filters for the correlation ID matching the stimulus**.
4. `toArriveAndVerify(...)`: inspects the payload of the selected event instead of an arbitrary one.

The purpose of `Scenario` is to clearly express **"do A, wait for A's own B"**; it is not proof that another consuming module finished all side effects. For asynchronous listeners or persisted state, use appropriate **state-change** waits and integration tests.

**Version note:** the `Scenario` DSL may differ in wait options and advanced APIs across Spring Modulith versions. This example uses the basic chain; check your `spring-modulith-test` dependency and matching reference/Javadoc when implementing.

### Why Waiting for `OrderPlaced` Alone Is Not Enough

An example prone to false PASSes:

```java
// PRONE TO MATCHING THE WRONG EVENT, especially with multiple stimuli:
scenario.stimulate(() -> orders.placeOrder("SKU-101", 2, id))
        .andWaitForEventOfType(OrderPlaced.class)
        .toArriveAndVerify(event -> assertThat(event).isNotNull());
```

This only proves an event of the right **type** appeared, not that it belonged to stimulus `id`. Use `.matching(event -> id.equals(event.correlationId()))` and assert business keys to identify **the right event**.

## 8. Listener: Preserving Correlation ID Across Async Handling

The `billing` module consumes `OrderPlaced` exposed via `order::events`. An illustrative listener:

```java
// billing/internal/OrderPlacedListener.java
package com.example.store.billing.internal;

import com.example.store.order.events.OrderPlaced;
import org.slf4j.MDC;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final InvoiceService invoices;

    OrderPlacedListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Set MDC inside the thread currently executing the listener.
        try (MDC.MDCCloseable ignored = MDC.putCloseable(
                "correlationId",
                event.correlationId().toString())) {

            invoices.startInvoiceOnce(
                    event.orderId(), event.correlationId()
            );
        }
    }
}
```

`InvoiceService.startInvoiceOnce(...)` is an **internal service of `billing`**. It must persist the correlation ID alongside invoice status and ensure duplicate deliveries are safe. The listener above is an interaction example; running it requires an `InvoiceService` implementation, database, and `billing` schema.

### Why Not Rely Only on MDC at the Publisher?

SLF4J's `MDC` (Mapped Diagnostic Context) is normally bound to the **current thread**. `@ApplicationModuleListener` can execute asynchronously or in another execution context; therefore, a correlation ID placed in the request/publisher thread's MDC **does not automatically appear** on the listener thread.

The example's solution:

- The correlation ID is **durably carried in the event payload**; the listener reads `event.correlationId()`.
- The listener sets MDC on its own running thread so logs share the same linking key.
- `try-with-resources` closes `MDCCloseable` to restore/clear the value within that scope, preventing correlation ID "leaks" onto subsequent thread-pool tasks.

If the application uses Micrometer Tracing or automatic context propagation, you can additionally configure trace context propagation across executors and messaging; **never assume MDC and trace IDs propagate automatically in every setup**.

### Example Correlated Logs

```text
INFO  order   event=OrderPlaced stage=PUBLISHED  correlationId=C1 orderId=O1
INFO  billing event=OrderPlaced stage=HANDLING   correlationId=C1 orderId=O1
INFO  billing event=OrderPlaced stage=COMPLETED  correlationId=C1 orderId=O1
```

This is an **application-defined log format**, not default Spring Modulith output. Labels `C1` and `O1` stand in for real IDs. Logs assist investigation but cannot replace assertions on the database or publication registry.

## 9. Listener Test: Verifying Side Effects Carry the Matching Correlation ID

To conclude the listener actually finished creating the invoice, write an integration test loading both `order` and `billing`, committing the order transaction, and **waiting for data carrying both `orderId` + `correlationId`**.

Example using PostgreSQL with an invoices table:

```sql
-- Illustrative DDL for billing module (not a pre-existing schema):
create table billing_invoices (
    order_id uuid primary key,
    correlation_id uuid not null,
    status varchar(32) not null
);
```

An `InvoiceService.startInvoiceOnce(orderId, correlationId)` method can use transactions and `primary key (order_id)` to avoid creating two invoice rows for the same order. Explicitly define how to handle an `orderId` arriving again with a **conflicting correlation ID**, rather than silently merging two unrelated flows.

Integration test:

```java
// src/test/java/com/example/store/OrderBillingCorrelationTest.java
package com.example.store;

import com.example.store.order.OrderPlacementService;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@SpringBootTest
class OrderBillingCorrelationTest {

    @Autowired
    OrderPlacementService orders;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void listenerPersistsSameCorrelationIdAsStimulus() {
        UUID correlationId = UUID.randomUUID();

        UUID orderId = orders.placeOrder(
                "SKU-101", 2, correlationId
        );

        await().atMost(Duration.ofSeconds(10))
                .untilAsserted(() -> {
                    Integer matches = jdbc.queryForObject(
                            "select count(*) from billing_invoices "
                                    + "where order_id = ? "
                                    + "and correlation_id = ?",
                            Integer.class,
                            orderId,
                            correlationId
                    );

                    assertThat(matches).isEqualTo(1);
                });
    }
}
```

**Conditions for the example to run:**

1. An `InvoiceService` bean persisting invoices and the `OrderPlacedListener` are registered by Spring.
2. A datasource, schema/test migrations for both `shop_orders` and `billing_invoices`, and an appropriate transaction manager exist.
3. Awaitility is on the test classpath; the test is not wrapped in an auto-rolling-back transaction that suppresses post-commit listeners.
4. `@ApplicationModuleListener` is configured to behave according to your Spring Modulith version's semantics.
5. Each run uses a distinct correlation ID and isolated/cleaned data so earlier runs do not interfere.

This is an **integration test template with explicit assumptions**, not proof that the test ran in the current workspace.

### Why Query by Both `orderId` and `correlationId`?

Simply checking "total invoices > 0" can PASS on leftover data. Filtering only by correlation ID can also be insufficient if one business flow creates multiple orders; checking both keys confirms **the exact invoice for the exact stimulus**.

If the requirement is "the listener never creates duplicate invoices," the test must also verify the unique constraint and replay the same event. Never use `Thread.sleep(1000)` and assume the listener ran; bounded conditional waiting prevents flaky tests.

## 10. Negative Test: Two Parallel Stimuli Must Not Cross-Match Events

A trustworthy correlation ID test suite needs **at least one negative test** proving filters select the right operation.

Example in the producer test:

```java
@Test
void eventFromAnotherStimulusMustNotMatch() {
    UUID correlationA = UUID.randomUUID();
    UUID correlationB = UUID.randomUUID();

    UUID orderA = orders.placeOrder("SKU-101", 1, correlationA);
    UUID orderB = orders.placeOrder("SKU-202", 1, correlationB);

    var eventsForA = recordedEvents.stream(OrderPlaced.class)
            .filter(event ->
                    correlationA.equals(event.correlationId()))
            .toList();

    var eventsForB = recordedEvents.stream(OrderPlaced.class)
            .filter(event ->
                    correlationB.equals(event.correlationId()))
            .toList();

    assertThat(eventsForA).hasSize(1);
    assertThat(eventsForA.get(0).orderId()).isEqualTo(orderA);

    assertThat(eventsForB).hasSize(1);
    assertThat(eventsForB.get(0).orderId()).isEqualTo(orderB);

    assertThat(eventsForA.get(0).correlationId())
            .isNotEqualTo(eventsForB.get(0).correlationId());
}
```

This is an **additional method for the `OrderCorrelationPublicationTest` class** in section 6, reusing the `orders` and `recordedEvents` fields, rather than a standalone Java class.

This verifies two consecutive flows inside the same test context. To test true race conditions, coordinate two concurrent executions with an executor/test harness, timeouts, and an isolated DB environment. **A test executing two sequential calls does not prove concurrency safety.**

### What If the Listener Emits Another Event?

Suppose `billing` emits `InvoiceIssued(eventId, correlationId, orderId, ...)`. Then **the correlation ID stays unchanged**, while a fresh `eventId` is generated. If you need to know which specific `InvoiceIssued` came directly from `OrderPlaced`, add `causationId = OrderPlaced.eventId()`.

```text
Stimulus:      correlationId=C1
OrderPlaced:   eventId=E1, correlationId=C1
InvoiceIssued: eventId=E2, correlationId=C1, causationId=E1
```

Separating these allows logs and tests to represent both **a shared flow** and **direct causal links** between individual events. Never reuse the same `eventId` across distinct events to imply they belong to one flow.

## 11. From Correlation to the Event Publication Registry

Spring Modulith provides the **Event Publication Registry** to track publications to transactional event listeners when the corresponding infrastructure is enabled. Correlation ID is **business metadata for linking**; the registry is **the mechanism tracking publication delivery/completion lifecycles**. Both complement each other without replacing one another.

| Question | How does Correlation ID help? | What else is needed to verify? |
| --- | --- | --- |
| Which request does this event belong to? | Traces from stimulus to event | Test recorder or logs |
| Did the listener process the right order? | Ties event to `orderId` + `correlationId` | Database/integration assertions |
| Has the publication completed? | Helps locate related publications if registry/backend stores that info | Event Publication Registry and completion status |
| What if the listener fails? | Links failure to the business flow | Failure test, incomplete state, recovery |
| Does retry create duplicate invoices? | Links attempts for the same task | Unique constraint/idempotency test |
| Is there an invalid dependency between modules? | Does not help | `ApplicationModules.verify()` |

**Do not assume the Event Publication Registry supports querying directly by correlation ID.** Public APIs, publication metadata, event serialization, and schemas depend on the Spring Modulith version/backend. A design might need a read-only test adapter or event payload inspection, but verify real capabilities instead of guessing table/column names or methods.

A dedicated registry test suite needs:

- An appropriate publication backend (JDBC/JPA or another supported backend) and test schema.
- Recognized transactional listeners; an event without an eligible listener does not automatically generate tracked publications.
- A test making the listener fail once and then recovering via the mechanism actually enabled in the app.
- Assertions that publication is **incomplete** after failure and completed after successful handling.
- Cleanup and isolated test data.

**The recorder seeing an event does not mean the registry wrote a publication.** Likewise, a publication marked completed does not prove all business side effects are right if the listener has a bug; always cross-check with database and contract tests.

## 12. `@ApplicationModuleTest`, Bootstrap Modes, and Observing Listeners

Tests for `order` can run in isolated scope—normally `STANDALONE`—and therefore avoid loading `billing`'s implementations. That is helpful: producer contract tests **are shielded from consumer infrastructure risks**.

When you want to verify listeners and invoice state, you have several options:

| Goal | Recommended scope | Evidence |
| --- | --- | --- |
| Publisher emits right event and correlation ID | `@ApplicationModuleTest` on `order` | `ApplicationEvents` or `Scenario` |
| `billing` listener handles an event and writes right data | `@ApplicationModuleTest` on `billing` with proper dependencies/test setup | Assert invoice |
| Event flows across both real modules | `@SpringBootTest` or explicitly scoped module test | Assert event and post-commit side effects |
| Publication retry/completion | Integration test with real registry backend and listener | Pending/completed + DB |
| Valid dependency boundaries | JUnit `ApplicationModules.verify()` | Architecture gate |

In Spring Modulith, `BootstrapMode` values such as `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` govern which modules join bootstrap. **Do not treat `ALL_DEPENDENCIES` as "every module in the application,"** or broaden modes merely so a test happens to pick up a listener.

In this example where `billing` depends on `order::events`, testing `billing` with `DIRECT_DEPENDENCIES` can load both `order` and `billing`, yet runtime/bean scope still depends on configuration; inspect the test context and real data. When targeting full flows, an explicitly scoped integration test is often clearer.

## 13. Do Not Confuse Log Correlation with Trace Propagation

Three layers are often conflated:

1. **Payload correlation:** `OrderPlaced.correlationId()` — lives with the event and can be persisted, replayed, and asserted.
2. **MDC/log correlation:** a key–value pair on the current thread — useful for logging during execution, but requires explicit propagation/cleanup across async boundaries if not automated.
3. **Distributed tracing:** `traceId`/`spanId` from Micrometer Tracing/OpenTelemetry — captures observability links across spans, requires instrumentation/context propagation, and may be sampled.

A log sequence sharing the same `correlationId` is **a diagnostic aid**, not an assertion on side effects. For example, code might log `"COMPLETED"` before a transaction later rolls back; tests must verify persisted data and commit timing.

Never stuff entire `OrderEntity` objects or payment details into MDC or events just to ease debugging. Correlation IDs should be minimal technical/business IDs, free of sensitive data and governed by proper retention policies.

### Rules When Moving to an External Broker

If events later move to Kafka, RabbitMQ, or another messaging protocol, **explicitly decide** whether the correlation ID lives in payloads or headers, how it serializes/deserializes, and how consumers stay compatible. Never assume Spring's in-process `ApplicationEventPublisher` automatically forwards metadata onto an external broker.

You can carry it in both headers and payloads if needed, but designate one primary source of truth and test that both **match**, avoiding split-brain correlation IDs on the same event.

## 14. Common Mistakes and Diagnostics

| Symptom | Possible cause | Proper test/fix |
| --- | --- | --- |
| Test picks up `OrderPlaced` from another stimulus | Filtering only by event type | Filter by `correlationId` and `orderId` |
| Publisher logs C1 but listener logs empty ID | MDC does not cross async threads | Read `event.correlationId()`, set MDC inside listener |
| Listener generates C2 after receiving C1 | ID not carried through contract | Preserve C1 in payload and side effects |
| `@RecordApplicationEvents` PASSES, no invoice exists | Recorder only confirms publish | Add integration test awaiting invoice state |
| Listener never runs in `@Transactional` test | Test-managed transaction never commits | Commit deliberately or remove outer test transaction |
| Flaky test awaiting listener | Immediate assertion or fixed sleep | Conditional wait with bounded timeout |
| Test records right correlation yet duplicate invoices appear | Missing idempotency | Unique constraint and retry test |
| No publication in registry | Backend disabled / no eligible listener | Check registry config and targets |
| Event processed yet completion missing | Listener or completion infrastructure error/race | E4 test with proper synchronization |
| Event/DB tests PASS while module imports internals | Behavior tests do not check architecture | `ApplicationModules.verify()` |
| Test passes even with IDs mixed across flows | Overly broad assertions, stale data | Generate unique IDs and run multi-stimulus negative tests |

When CI reports async event failures, retain **stack traces, correlation IDs, and observation milestones** in test reports. Raise log levels only on relevant packages; never enable `TRACE` across all of Spring by default, which buries root causes and risks leaking data.

## 15. Verifying Boundaries with `ApplicationModules.verify()`

Correlation ID links business steps together, yet **is not an architectural dependency rule**. A listener can log the exact right correlation ID while importing `order.internal.OrderRepository` directly—a design that still violates closed modules.

Place an independent test in the root package:

```java
// src/test/java/com/example/store/ModulithArchitectureTest.java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void eventConsumersKeepModuleBoundaries() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

The test uses Spring Modulith to verify core structural rules: cross-module dependencies must go through exposed APIs, `allowedDependencies` must be respected, and forbidden dependency cycles must not exist.

| Change | Expected `verify()` | Expected correlation tests |
| --- | --- | --- |
| `billing` references only `order::events` | PASS if remaining modules are valid | PASS when ID is preserved |
| `billing` imports `public` type from `order.internal` | **FAIL** | May PASS because event still processes |
| `billing` uses another unauthorized named interface | **FAIL** | May PASS |
| `order` depends back on `billing`, forming a cycle | **FAIL** | May PASS |
| Listener replaces C1 with C2 while boundaries remain valid | May PASS | **FAIL** when asserting ID |
| Publisher emits event for another order | May PASS | **FAIL** when asserting `orderId` |
| Public repository placed directly in `order.events` | May PASS | Needs API review and additional contract tests |

**For internal-access experiments:** if a class is package-private, Java may reject compilation before `verify()` runs. To test Modulith's own rules, create a dummy `public` type in `order.internal` and actually reference it via a field or method signature from outside; do not merely add an unused `import`.

Never resolve violations by making modules open, moving repositories into named interfaces, or widening `allowedDependencies` unconditionally. Fix the module contract or business coordination instead.

## 16. CI Quality Gate: Blocking Cross-Stimulus Event Mixing

A reliable pipeline separates check categories:

| Gate | What does it verify? | Example defect it must block |
| --- | --- | --- |
| **Compile** | Java types and signatures valid | DTO/event constructor changed without updating callers |
| **Architecture** | `ApplicationModules.verify()` | Listener depends on another module's internal type |
| **Producer contract** | `@RecordApplicationEvents`, `Scenario` | Event carries wrong correlation ID or wrong `orderId` |
| **Listener/DB integration** | Awaits post-commit side effects | Invoice records wrong correlation ID, listener never runs |
| **Publication lifecycle** | Registry/backend, when used | Stuck publications or broken recovery |
| **Idempotency** | Duplicates/retries/concurrency | Single order generates two invoices |
| **Security & API review** | Payloads/logs leak no data, minimal public surface | Entities or sensitive data leaked in events |

With Gradle:

```bash
./gradlew test
```

With Maven:

```bash
mvn -B test
```

If PostgreSQL/Awaitility/registry tests are isolated into an `integrationTest` task or Maven Failsafe, the pipeline must invoke the actual task/plugin. **The `test` command does not run every integration test by default** in every project.

Example GitHub Actions workflow when the repository already defines a Gradle `integrationTest` task:

```yaml
name: Modulith correlation and event tests

on:
  pull_request:

jobs:
  architecture-and-events:
    runs-on: ubuntu-latest
    permissions:
      contents: read

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Run architecture and module tests
        run: bash ./gradlew --no-daemon test

      - name: Run listener and database integration tests
        run: bash ./gradlew --no-daemon integrationTest

      - name: Preserve JUnit reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: correlation-test-reports
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
          if-no-files-found: warn
```

This is an **illustrative configuration**, not a workflow executed against the provided repository. It requires a Gradle wrapper, compatible Java, a defined `integrationTest` task, and a working database/Testcontainers environment. If using a PostgreSQL container, provide schema creation and version-compatible test data.

For the job to actually block merges, mark its status check required via branch protection/rulesets. Uploading reports with `if: always()` captures diagnostics even when tests FAIL, **without turning FAIL into PASS**.

## 17. Exercise: From Stimulus to Listener Sharing One Correlation ID

### Context

Module `order` emits `OrderPlaced`; module `billing` listens and creates invoices. A CI run noticed `OrderPlaced` events existed, yet could not tell which invoice belonged to which order-creation call. Learners must add correlation IDs and write strong enough tests to prevent misattribution.

### Steps

1. **Design boundaries:** make `order` and `billing` closed modules; expose `order::events`, and allow `billing` to depend only on that named interface.
2. **Define identities:** separate `orderId`, `eventId`, and `correlationId`. Document the creation source and lifetime of each ID.
3. **Create event contract:** place `OrderPlaced` inside `order.events` annotated with `@NamedInterface("events")` containing an immutable `correlationId`.
4. **Create stimulus:** have the test generate `UUID correlationId = UUID.randomUUID()` and pass it to `OrderPlacementService.placeOrder(...)`.
5. **Producer test:** use `@ApplicationModuleTest` + `@RecordApplicationEvents`, filter `ApplicationEvents` by correlation ID, and assert `orderId`, `eventId`, SKU, and quantity.
6. **Scenario test:** use `Scenario.stimulate(...).andWaitForEventOfType(...).matching(...)` to wait for the exact stimulus's event.
7. **Write listener:** `billing` receives `OrderPlaced`, reads `event.correlationId()`, and persists the same ID on the invoice. If setting MDC, ensure cleanup afterward.
8. **Integration test:** run a real committing test awaiting the `billing_invoices` row by both `orderId` and correlation ID with a bounded timeout.
9. **Two-stimulus negative test:** trigger two `OrderPlaced` events sequentially with distinct correlation IDs; verify events and rows are never cross-matched.
10. **Test ID-mixing fault:** deliberately let the listener mint `UUID.randomUUID()` as a new correlation ID, confirm the integration test FAILS, then revert.
11. **Test retry fault:** reprocess the same event; confirm unique constraint/idempotency blocks duplicate invoices. If using the registry, verify pending/completed states against the real backend.
12. **Test architectural fault:** make `billing` reference a dummy `public` type in `order.internal`; confirm `ApplicationModules.verify()` catches it and remove the bad code.
13. **Lock CI:** run mandatory architecture, producer, listener/database, and publication tests; preserve correlated logs and test reports; verify intentional faults fail the job.

### Acceptance Matrix

| State | Producer test | Listener/DB test | Architecture test |
| --- | --- | --- | --- |
| Right event, matching ID, valid data | PASS | PASS | PASS if structure is valid |
| Event carries another stimulus's correlation ID | **FAIL** | May FAIL | May PASS |
| No event published | **FAIL** | **FAIL/timeout** | May PASS |
| Listener replaces ID | Producer may PASS | **FAIL** | May PASS |
| Listener not started in isolated module test | Producer may PASS | Do not infer; run integration | May PASS |
| Retry creates two invoices | Producer may PASS | **FAIL** with proper idempotency test | May PASS |
| `billing` uses `order.internal` | May PASS | May PASS | **FAIL** |

Table results reflect **design expectations**, not execution runs in the current workspace.

### Self-Assessment Questions

**1. Why is waiting for any `OrderPlaced` insufficient?** Because it could belong to another stimulus; you must filter by matching correlation ID and check business keys.

**2. Should `traceId` replace `correlationId` everywhere?** Not by default. Trace ID belongs to telemetry and trace scopes; correlation ID can serve as a business identifier spanning multiple transactions/retries.

**3. Why can MDC at the publisher vanish inside the listener?** Because MDC is typically thread-bound; async listeners may run on another thread. Carry the ID in the event payload and set MDC inside the listener.

**4. Does `@RecordApplicationEvents` prove the listener wrote the invoice?** No. It records published events; you need integration tests awaiting real post-commit side effects.

**5. How does `Scenario` help?** It expresses stimulus and event/state wait conditions in one fluent test chain, while allowing filtering for the right event by correlation ID.

**6. Does a correlation ID guarantee exactly-once processing?** No. You need proper publication/retry mechanics, idempotency keys, and database tests.

**7. Does `ApplicationModules.verify()` detect a replaced correlation ID?** No. It checks the dependency graph and architectural constraints, not payload values or listener side effects.

## 18. Key Takeaways

**A correlation ID is the thread connecting stimulus to event and listener.** Generate or accept one ID at the business entry point, carry it in public payloads, preserve it during listener handling, and record it in observed data and logs. Use **`@RecordApplicationEvents` / `ApplicationEvents`** or **`Scenario`** inside `@ApplicationModuleTest` to catch the exact event; use **post-commit integration tests with Awaitility** to verify side effects; if using the **Event Publication Registry**, additionally test publication lifecycle and recovery. Distinguish correlation from `eventId`, `orderId`, and `traceId`, while guarding idempotency. Finally, run **`ApplicationModules.verify()`** as an independent architecture gate and enforce required checks in **CI** to prevent invalid dependencies, mixed events, and regressions.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework Reference — Testing](https://docs.spring.io/spring-framework/reference/testing.html)

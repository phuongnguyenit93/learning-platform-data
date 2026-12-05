# Event Processing Chains: Coordinating Multiple Handlers in Spring Modulith

## 1. What problem do event processing chains solve?

An **application event** announces a business fact that has occurred. In a modular monolith, the `order` module can publish `OrderPlaced` without needing to know what `billing` or `notification` will do with that event. One handler processes `OrderPlaced`, performs its own business logic, and publishes **a new event** for the next handler to react to. These steps form an **event processing chain**.

Example in a Spring Boot application using Spring Modulith:

1. The `order` module persists an order and publishes `OrderPlaced`.
2. A `billing` handler receives `OrderPlaced`, prepares invoice data, and publishes `InvoicePrepared`.
3. A `notification` handler receives `InvoicePrepared`, queues an email in an outbox, and publishes `NotificationQueued`.

```mermaid
flowchart LR
    O["order<br/>OrderPlaced"] --> B["billing handler<br/>prepare invoice"]
    B --> I["InvoicePrepared"]
    I --> N["notification handler<br/>queue email to outbox"]
    N --> Q["NotificationQueued"]
```

This is *event choreography*: each module decides its reaction based on **public event contracts**; the publishing module does not directly call the receiving module's implementation. It is useful when one business action needs to trigger multiple steps without requiring a synchronous reply for the entire chain.

Within **SPRING_MODULITH_APPLICATION_EVENTS**, this design connects publishers, listeners, module boundary protection, post-commit transactions, the Event Publication Registry, retries, and outcome observability. After studying this lesson, you should be able to distinguish **causality**, **execution order**, **per-handler status**, and **overall workflow completion conditions**.

> **Important:** Chaining listeners together does not automatically guarantee that they execute exactly once, in a global order, or that the whole workflow succeeds. Logical ordering created by parent–child events differs from ordering among independent listeners and differs from committing a single transaction.

## 2. Three patterns that are easily confused

### 2.1. Fan-out: one event, multiple independent handlers

```mermaid
flowchart TD
    P["order publishes OrderPlaced"] --> E(("OrderPlaced"))
    E --> B["billing handler"]
    E --> A["analytics handler"]
    E --> F["fraud-monitoring handler"]
```

All three handlers receive the **same root event**. They can execute asynchronously, succeeding or failing independently. Do not expect `analytics` to run after `billing` just because Java code is declared in a certain order or a filename comes later.

When the Event Publication Registry is configured for eligible transactional listeners, **each listener has its own publication**. One completed publication does not prove other publications have finished.

### 2.2. Chaining: a handler emits a new event for the next step

```mermaid
flowchart LR
    A["OrderPlaced E1"] --> B["billing handler"]
    B --> C["InvoicePrepared E2"]
    C --> D["notification handler"]
    D --> E["NotificationQueued E3"]
```

`InvoicePrepared` is created only when `billing` satisfies the **business condition of that step**. Edge `E1 → E2` represents causality; event E2 has its own ID and should carry `causationId = E1.eventId`.

### 2.3. Orchestration: a coordinator owns progress

```mermaid
flowchart TD
    C["Process manager / coordinator"] --> B["billing: prepare"]
    C --> I["inventory: reserve"]
    C --> N["notification: queue"]
    B --> C
    I --> C
    N --> C
```

A coordinator or process manager holds **workflow state** and decides the next step based on the results of other steps. This is useful when waiting on multiple conditions, handling deadlines, timeouts, compensation decisions, or centralized process visibility.

| Criterion | Fan-out | Chaining / choreography | Orchestration |
| --- | --- | --- | --- |
| What triggers a step? | Same source event | New event from prior step | Coordinator's decision |
| Who knows which consumer acts? | Each subscriber knows itself | Each step publishes its own outcome | The coordinator knows the workflow |
| Causal ordering between steps? | Not by default | Yes, if child event emits only after prior step | Controlled by coordinator |
| End-to-end process visibility | Requires aggregating results separately | Requires correlation/audit or process state | Can be centralized in coordinator |
| Complexity | Low for independent handlers | Grows with chain depth | Concentrated in coordinator, explicit transition rules |
| Best suited for | Auditing, metrics, independent emails | Sequential handling driven by business outcomes | Multi-branch Sagas, timeouts, compensation |

Choose chaining only when each event expresses **a clear business outcome**. Do not turn every simple function call into an event; if the caller needs a result immediately to finish the same operation, another module's synchronous API may be more appropriate.

## 3. What components make up one step in a chain?

A safe link in a chain should clearly define:

- **Input contract:** event type and data the handler must read, e.g., `OrderPlaced`.
- **Business operation:** state change owned by the handler's module, e.g., creating an invoice projection.
- **Output contract:** event reflecting the new outcome, e.g., `InvoicePrepared`. Failure branches may emit different events.
- **Transaction boundary:** which data must commit before downstream handlers execute.
- **Idempotency key:** how to recognize that a source event has already been processed by this handler.
- **Failure policy:** how transient errors are retried; whether permanent business errors become a distinct outcome event.
- **Observability metadata:** `eventId`, `correlationId`, `causationId`, and consumer information.

For the example:

| Step | Receives | Owned operation | Emits | Success condition |
| --- | --- | --- | --- | --- |
| `order` | Place order command | Save order | `OrderPlaced` | Order committed |
| `billing` | `OrderPlaced` | Save invoice projection | `InvoicePrepared` | Invoice projection committed |
| `notification` | `InvoicePrepared` | Save email outbox record | `NotificationQueued` | Outbox committed |
| Independent email sender | Email outbox | Deliver email per retry policy | May emit `EmailSent` | Provider confirms per contract |

Note that **`NotificationQueued` does not mean the email reached the recipient's inbox**; it only confirms that the task was queued. Honest event naming prevents downstream modules from mistakenly assuming email delivery is already complete.

## 4. Two graphs to observe separately: runtime and static dependencies

Runtime processing chain:

```text
OrderPlaced → Billing handler → InvoicePrepared
                              → Notification handler → NotificationQueued
```

Yet if `billing` imports `order.OrderPlaced`, and `notification` imports `billing.InvoicePrepared`, **source-code dependencies** point in the opposite direction:

```mermaid
flowchart LR
    N["notification"] -->|"import InvoicePrepared"| B["billing"]
    B -->|"import OrderPlaced"| O["order"]
    B --> M["events metadata"]
    N --> M
    O --> M
```

The two graphs do not contradict each other:

- `order` publishes an event without importing `billing`'s handler bean.
- `billing` needs `order`'s **public event type** to register its listener.
- `notification` depends on `billing`'s event API, while `billing` has no knowledge of `notification`'s handler.
- Shared event metadata can live in a small contract module like `events`; avoid placing implementations or repositories in shared modules.

In Spring Modulith, events should live in the owning module's root package or an exposed named interface. If a cross-module handler imports `order.internal.OrderEntity`, `ApplicationModules.verify()` can catch the boundary violation. If modules mutually publish and import each other's events, a **static dependency cycle** can still form even when communicating via events.

## 5. Designing metadata to trace the chain

To observe a chain across multiple transactions and threads, carry IDs in the **event contract** rather than relying solely on thread-local logging context.

| Metadata | Meaning | Example in the chain |
| --- | --- | --- |
| `eventId` | Identifier of the current event | `E2` of `InvoicePrepared` |
| `causationId` | ID of the event/command that **directly** caused this event | `E1`, if `InvoicePrepared` was produced from `OrderPlaced(E1)` |
| `correlationId` | Shared ID across one business workflow | `C1` for the entire order flow |
| `occurredAt` | Timestamp when the event was created by convention | UTC instant |
| `orderId` | Business entity ID | Order ID, **not an event ID** |

Example:

```text
PlaceOrderCommand C1
    │
    ▼
OrderPlaced E1              eventId=E1, cause=C1, corr=C1
    │
    ▼
InvoicePrepared E2          eventId=E2, cause=E1, corr=C1
    │
    ▼
NotificationQueued E3       eventId=E3, cause=E2, corr=C1
```

When event `E1` is reprocessed due to a publication retry, **event E1 retains ID E1**. If `billing` already committed its work and event `E2`, reprocessing must recognize that outcome and avoid generating a duplicate business event `E2'`. Two different handlers emitting child events from `E1` is valid fan-out: they share the same `causationId` but have **distinct `eventId`s**.

### 5.1. A small, immutable EventMetadata record

File `src/main/java/com/example/shop/events/EventMetadata.java`:

```java
package com.example.shop.events;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record EventMetadata(
        UUID eventId,
        UUID causationId,
        UUID correlationId,
        Instant occurredAt) {

    public EventMetadata {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(causationId, "causationId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (eventId.equals(causationId)) {
            throw new IllegalArgumentException("Self-causation is invalid");
        }
    }

    public static EventMetadata fromCommand(UUID commandId, Clock clock) {
        Objects.requireNonNull(commandId, "commandId");
        Objects.requireNonNull(clock, "clock");
        return new EventMetadata(
                UUID.randomUUID(), commandId, commandId, clock.instant());
    }

    public static EventMetadata childOf(EventMetadata parent, Clock clock) {
        Objects.requireNonNull(parent, "parent");
        Objects.requireNonNull(clock, "clock");
        return new EventMetadata(
                UUID.randomUUID(),
                parent.eventId(),
                parent.correlationId(),
                clock.instant());
    }
}
```

This is an **application convention**, not a metadata record automatically injected by Spring Modulith into every event. Events use Java `record`s, so fields cannot be mutated after construction. When replaying the same event, preserve the exact record and IDs rather than calling `childOf()` or `fromCommand()` to regenerate the original event.

`fromCommand()` uses `commandId` as the workflow's correlation ID for simplicity; other systems may assign a separate correlation ID. If a chain has multiple parallel causes (*fan-in*), a single `causationId` cannot capture every prerequisite; define a primary parent rule and store links to the other parents if required by the business.

## 6. Setting up Spring Boot + Spring Modulith for the example

### 6.1. Packaging by business module

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── events/
│   └── EventMetadata.java
├── order/
│   ├── OrderPlaced.java
│   └── OrderService.java
├── billing/
│   ├── InvoicePrepared.java
│   └── internal/
│       └── OnOrderPlaced.java
└── notification/
    ├── NotificationQueued.java
    └── internal/
        └── OnInvoicePrepared.java
```

Direct subpackages under `com.example.shop` are detected by Spring Modulith as application modules under the default strategy. Because event APIs reside in the root packages `order`, `billing`, and `notification`, other modules can import them under default boundaries. Handlers inside `internal` are each module's private implementation.

### 6.2. Illustrative dependencies

The example uses **Spring Boot, Spring Modulith, JDBC, and PostgreSQL**. Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    implementation 'org.springframework.modulith:spring-modulith-starter-jdbc'
    runtimeOnly 'org.postgresql:postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'org.awaitility:awaitility'
}
```

Dependency versions must be managed consistently with the Spring Boot/Spring Modulith version in use (for example via BOM). Spring Modulith's JDBC starter provides Event Publication Registry persistence in an appropriate configuration, **without replacing your application's DataSource, transaction manager, or schema creation/migration**. When running the example, configure the database and registry schema according to the exact adapter/version; do not invent a fake publication table and treat it as a registry implementation.

Startup class and `Clock` bean for consistent timestamps:

```java
package com.example.shop;

import java.time.Clock;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }

    @Bean
    Clock eventClock() {
        return Clock.systemUTC();
    }
}
```

### 6.3. Three illustrative tables for business state

```sql
CREATE TABLE shop_order (
    id UUID PRIMARY KEY,
    state VARCHAR(32) NOT NULL
);

CREATE TABLE invoice_projection (
    source_event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE notification_outbox (
    source_event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    state VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);
```

`source_event_id` is the ID of the event **received by the handler**, not the registry's publication ID. The primary key prevents duplicate rows when the same event is processed multiple times. The example uses PostgreSQL `ON CONFLICT`; other databases require equivalent syntax. The `notification_outbox` table is a business outbox for sending emails later, **distinct from** the Event Publication Registry table that tracks delivery of application events to listeners.

## 7. Step 1: the order module publishes OrderPlaced

File `src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import com.example.shop.events.EventMetadata;
import java.util.UUID;

public record OrderPlaced(
        EventMetadata metadata,
        UUID orderId) {}
```

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import com.example.shop.events.EventMetadata;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(
            JdbcTemplate jdbc,
            ApplicationEventPublisher events,
            Clock clock) {
        this.jdbc = jdbc;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(UUID commandId) {
        UUID orderId = UUID.randomUUID();
        jdbc.update(
                "INSERT INTO shop_order(id, state) VALUES (?, ?)",
                orderId, "PLACED");

        var metadata = EventMetadata.fromCommand(commandId, clock);
        events.publishEvent(new OrderPlaced(metadata, orderId));
        return orderId;
    }
}
```

When `placeOrder(...)` runs through Spring's transactional proxy:

1. Inserts the order into `shop_order` inside the source transaction.
2. Creates `OrderPlaced(E1)` whose cause is the command ID.
3. Calls `publishEvent(...)` within the same transaction scope.
4. The Event Publication Registry (if configured) registers publications for every eligible transactional listener in the source transaction.
5. Only when the transaction **commits** does `@ApplicationModuleListener` in `billing` get triggered via `AFTER_COMMIT`.

If the transaction rolls back, the order row is not persisted and post-commit listeners are not triggered as they would be for a successful transaction. Returning from `publishEvent(...)` **does not mean** the chain is finished: `billing` and `notification` still need to run afterward.

**Demo limitation:** `placeOrder(UUID commandId)` does not yet implement input-API idempotency. If the client resends the same command ID, the demo creates a **new order**; production requires a unique key and rules to return the result of the same command on retry. That is a different idempotency layer from a listener receiving the **same `eventId`**.

## 8. Step 2: billing handler receives event and publishes InvoicePrepared

File `src/main/java/com/example/shop/billing/InvoicePrepared.java`:

```java
package com.example.shop.billing;

import com.example.shop.events.EventMetadata;
import java.util.UUID;

public record InvoicePrepared(
        EventMetadata metadata,
        UUID orderId) {}
```

File `src/main/java/com/example/shop/billing/internal/OnOrderPlaced.java`:

```java
package com.example.shop.billing.internal;

import com.example.shop.billing.InvoicePrepared;
import com.example.shop.events.EventMetadata;
import com.example.shop.order.OrderPlaced;
import java.time.Clock;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderPlaced {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OnOrderPlaced(
            JdbcTemplate jdbc,
            ApplicationEventPublisher events,
            Clock clock) {
        this.jdbc = jdbc;
        this.events = events;
        this.clock = clock;
    }

    @ApplicationModuleListener
    void on(OrderPlaced source) {
        // Idempotency by source event, inside the listener's transaction.
        int inserted = jdbc.update("""
            INSERT INTO invoice_projection
                (source_event_id, order_id, created_at)
            VALUES (?, ?, ?)
            ON CONFLICT (source_event_id) DO NOTHING
            """,
            source.metadata().eventId(),
            source.orderId(),
            OffsetDateTime.now(ZoneOffset.UTC));

        if (inserted == 0) {
            // This event already created the projection in a prior successful run.
            return;
        }

        var childMetadata = EventMetadata.childOf(source.metadata(), clock);
        events.publishEvent(
                new InvoicePrepared(childMetadata, source.orderId()));
    }
}
```

At this point `billing` only needs to know `order.OrderPlaced` from `order`'s public API. It does not import `OrderService` or call `order`'s internal repository. Publishing `InvoicePrepared` is owned by `billing`; future consumers only need to know `billing`'s **output contract**.

### 8.1. Why write the projection and publish the child event in the same transaction?

`@ApplicationModuleListener` is Spring Modulith's convenience annotation for a transactional event listener invoked post-commit, asynchronously, and in its own transaction. With a database and registry persistence participating in the transaction appropriately, the listener means:

1. Receives `OrderPlaced(E1)` after `order`'s transaction commits.
2. Inside **`billing`'s listener transaction**, inserts the invoice projection with unique key `E1`.
3. Only when the new insert succeeds, creates `InvoicePrepared(E2)` with `E2.causationId = E1.eventId` and `E2.correlationId = E1.correlationId`.
4. Publishes `E2` while `billing`'s listener transaction is active so the registry records the downstream publication within that corresponding source transaction.
5. Once `billing`'s transaction commits, listeners for `InvoicePrepared` become eligible to run post-commit.

Transaction sequence diagram:

```mermaid
sequenceDiagram
    autonumber
    participant O as order
    participant R as Publication Registry
    participant B as billing / OnOrderPlaced
    participant D as Database
    participant N as notification

    O->>D: TX1: save order
    O->>R: TX1: register OrderPlaced E1 -> billing
    O->>D: TX1: COMMIT
    R-->>B: Post-commit: deliver E1
    B->>D: TX2: INSERT invoice_projection
    B->>R: TX2: register InvoicePrepared E2 -> notification
    B->>D: TX2: COMMIT
    Note over B,R: Complete publication E1 per completion policy
    R-->>N: After TX2 commit: deliver E2
```

The diagram assumes a registry backend is installed, transaction beans work properly, and listeners are tracked transactional listeners. **When E1 completion is recorded** depends on Spring Modulith configuration (for instance, completion inside the listener transaction vs. a separate interceptor); do not infer from the diagram that every implementation uses the exact same transaction for completion.

If `INSERT` or registering the new publication fails and `billing`'s transaction rolls back, we do not want an invoice projection committed without the downstream event persisted. Persistent publication storage with transactional participation narrows this failure window. For cross-system calls (REST, payment gateways), one local database transaction **is not enough** to achieve atomicity between two systems.

### 8.2. Why is the `inserted == 0` branch necessary?

Suppose `billing` committed the invoice projection and event `E2`, but the process crashed before the registry recorded `E1` as completed under the configured completion strategy. After recovery, `E1` may be redelivered:

```text
Attempt 1: OrderPlaced E1 -> INSERT projection -> publish E2 -> COMMIT
           (crash before publication E1 completion is recorded)

Attempt 2: OrderPlaced E1 -> INSERT ON CONFLICT DO NOTHING
                             inserted = 0 -> return
```

Thus, the retry **does not emit an extra `InvoicePrepared(E3)`** for the same result. This is **handler-level** idempotency, anchored on the source event and durable business outcome, independent of whether publication E1 was already marked completed.

Important limitation: The example uses the **same PostgreSQL transaction** to protect both the projection and child event publication via registry persistence. If a child event is sent directly to a broker without an appropriate outbox/transaction, checking `inserted == 0` could mask a case where the projection committed while the external message was never sent; solve that with a dedicated outbox and publishing pipeline.

## 9. Step 3: notification handler receives InvoicePrepared and queues email

File `src/main/java/com/example/shop/notification/NotificationQueued.java`:

```java
package com.example.shop.notification;

import com.example.shop.events.EventMetadata;
import java.util.UUID;

public record NotificationQueued(
        EventMetadata metadata,
        UUID orderId) {}
```

File `src/main/java/com/example/shop/notification/internal/OnInvoicePrepared.java`:

```java
package com.example.shop.notification.internal;

import com.example.shop.billing.InvoicePrepared;
import com.example.shop.events.EventMetadata;
import com.example.shop.notification.NotificationQueued;
import java.time.Clock;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OnInvoicePrepared {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OnInvoicePrepared(
            JdbcTemplate jdbc,
            ApplicationEventPublisher events,
            Clock clock) {
        this.jdbc = jdbc;
        this.events = events;
        this.clock = clock;
    }

    @ApplicationModuleListener
    void on(InvoicePrepared source) {
        int inserted = jdbc.update("""
            INSERT INTO notification_outbox
                (source_event_id, order_id, state, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (source_event_id) DO NOTHING
            """,
            source.metadata().eventId(),
            source.orderId(),
            "PENDING",
            OffsetDateTime.now(ZoneOffset.UTC));

        if (inserted == 0) {
            return; // Already queued the same InvoicePrepared in the outbox.
        }

        var childMetadata = EventMetadata.childOf(source.metadata(), clock);
        events.publishEvent(
                new NotificationQueued(childMetadata, source.orderId()));
    }
}
```

This handler ends at **its exact assigned responsibility**: creating an outbox record for a separate email sender to process later. It does not claim the email was delivered, which is why the event is named `NotificationQueued` rather than `EmailDelivered`.

If no listener is registered for `NotificationQueued` yet, publishing E3 still emits a domain event within the application, but **creates no publication record for a nonexistent target listener**. If a suitable consumer is added later, the framework can create publications for that consumer for events emitted **from the time the consumer is registered**; do not assume historical E3 events will automatically reappear.

### 9.1. Different kinds of "done"

| Milestone | What has the system proven? | What has NOT been proven? |
| --- | --- | --- |
| `order` commits | Order saved; E1 emitted/registered per mechanism | Invoice and email finished |
| `billing` listener completed | E1's projection persisted per contract | Notification queued or sent |
| `notification` listener completed | Email task queued in outbox | SMTP provider accepted it or user read it |
| Email sender confirms send | Provider accepted the job per external contract | Email definitely reached inbox or was read |

Thus, **completing one phase of an event chain** does not mean **the end-to-end business process is complete**. If the domain needs confirmation of "order paid," "invoice issued," or "email sent," model those states separately and emit corresponding events only once the real condition is met.

## 10. Execution order in a chain: what is guaranteed and what is an assumption?

### 10.1. Causality in a linear chain

With the example handlers:

```text
OrderPlaced E1
    └── BillingOnOrderPlaced completes business work and publishes E2
           └── InvoicePrepared E2
                  └── OnInvoicePrepared completes business work and publishes E3
                         └── NotificationQueued E3
```

E2 **is not created** until the `billing` handler decides to create the projection; `OnInvoicePrepared` can react to E2 only after E2 is published. With `@ApplicationModuleListener` used in a valid transaction, downstream callbacks trigger after that event's source transaction commits.

This is **dependency order**, whereas exact wall-clock timing depends on schedulers, thread pools, retries, and system load. If E1 is redelivered after E3 has already appeared, operational timelines may show interleaved attempts; causation IDs explain logical relationships even when logs are not adjacent.

### 10.2. No default ordering between sibling listeners

Suppose `OrderPlaced` is handled by both `billing` and `analytics`:

```mermaid
flowchart LR
    O["OrderPlaced"] --> B["billing listener"]
    O --> A["analytics listener"]
    B --> I["InvoicePrepared"]
    A --> S["AnalyticsUpdated"]
```

There is no guarantee `billing` runs before `analytics`, even though both listen to the same event. `@Order` can affect invocation order under certain synchronous dispatch mechanisms, but **gives no completion-order guarantee** across multiple asynchronous `@ApplicationModuleListener`s, separate transactions, or application instances. If `analytics` needs invoice data, have it listen to **`InvoicePrepared`**, rather than relying on coincidental ordering between siblings.

Similarly, if a module receives multiple events of the same type for different orders, ordering by publish time does not automatically create a "total order" at every consumer. If business logic requires ordering per **aggregate**, consider aggregate versions/sequences, optimistic locking, partitioning, or a stateful coordinator, and test handling out-of-order arrivals.

### 10.3. Do not use events to mimic synchronous function calls

Anti-pattern:

```text
Controller -> publish CalculatePriceEvent
           -> wait for listener to return result immediately
           -> create order in the same HTTP request
```

If the caller needs the price to confirm an order **within the current transaction**, a synchronous API such as `PricingService.quote(...)` is far more suitable. Application events shine when consumers can finish later without blocking the publisher until every reaction completes.

## 11. Coordinating errors, retries, and outcome branches

### 11.1. Transient errors: let exceptions propagate so publications remain recoverable

If `billing`'s database temporarily loses connectivity, the handler must let the error escape the method:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    // If the DB has a transient error, JDBC throws an exception.
    // Do not catch and swallow the error here.
    invoiceProjection.prepareOnce(event);
}
```

If you swallow the error and return normally, the infrastructure may record the publication as **completed** even though the work is unfinished. With a persistent Event Publication Registry, incomplete publications can be queried and reprocessed via appropriate policies/tools. **Do not assume every Spring Modulith version retries infinitely on its own**; configure resubmission/staleness according to your version's documentation.

### 11.2. Permanent business errors: need a separately named outcome

An `OrderPlaced` event may be rejected by billing if it violates a business rule—for instance, the order is ineligible for invoicing. If that error will **never disappear** on retry, do not leave the publication failing forever without a resolution path.

One option is publishing an event:

```java
package com.example.shop.billing;

import com.example.shop.events.EventMetadata;
import java.util.UUID;

public record InvoicePreparationRejected(
        EventMetadata metadata,
        UUID orderId,
        String reasonCode) {}
```

The handler must treat rejection as an **accepted business outcome**, persist the status/rejection, and emit `InvoicePreparationRejected` in the appropriate transaction. Downstream consumers or a process manager will have rules to handle it: cancel pending work, notify the customer, or open a support ticket.

`reasonCode` should be a stable code containing no stack traces or sensitive data. If the root cause is actually a transient infrastructure error, still throw so recovery handles it; do not emit a "Rejected" event just because the DB dropped a connection.

### 11.3. Failure in a later step does not roll back prior steps' transactions

With post-commit `@ApplicationModuleListener`:

```text
TX1 order:         COMMITTED
TX2 billing:       COMMITTED (InvoicePrepared E2)
TX3 notification:  FAILED (can retry E2)
```

The `notification` failure happens **after** `order` and `billing` have committed. There is no overarching transaction spanning the entire chain to roll back every step automatically. This is a deliberate property of asynchronous event chains; undoing an already-committed decision requires intentional **business compensation**, such as `InvoiceCancelled` when business rules demand it.

In workflows with stopping conditions, timeouts, compensation, or global status visibility, consider persisting a **process state** to manage the entire journey rather than guessing workflow status solely from the presence or absence of child events.

### 11.4. Event loops and self-retriggering handlers

A dangerous bug is accidentally creating a cycle:

```mermaid
flowchart LR
    A["OrderUpdated"] --> B["Handler B"]
    B --> C["InventoryUpdated"]
    C --> D["Handler A"]
    D --> A
```

If each listener emits an event that triggers the earlier listener with no stopping condition, the application can generate an endless chain, inflating publications and overloading thread pools and databases.

How to prevent it: name events after **concrete state transitions**, emit events only when state genuinely changes, enforce idempotency/optimistic locking, validate state-machine guards, and detect cycles architecturally. Adding a `hopCount`/TTL on related events can help observe or halt unintended loops, though it does not replace sound design.

## 12. The Event Publication Registry in a multi-step chain

The Event Publication Registry records event delivery work for supported transactional listeners. In a chain E1 → E2 → E3, **each emitted event has its own set of publications**:

| Publication | Event | Listener | Hypothetical outcome |
| --- | --- | --- | --- |
| `P1` | `OrderPlaced(E1)` | `OnOrderPlaced` | `COMPLETED` |
| `P2` | `InvoicePrepared(E2)` | `OnInvoicePrepared` | `FAILED` |
| `P3` | `InvoicePrepared(E2)` | Another analytics listener | `COMPLETED` |

In the example, `NotificationQueued(E3)` is published only when `OnInvoicePrepared` completes queuing to the outbox. While `P2` is failing and its transaction rolls back, **E3 is not considered validly created/committed**. Once P2 succeeds on retry, E3 can appear.

**Distinct identities:**

- `eventId` belongs to the **event** and must remain stable across deliveries of that same event.
- `publicationId` belongs to **delivery infrastructure targeting one listener**. One event can have many publication IDs.
- `causationId` belongs to the business contract, linking a child event to its parent event/command.
- `correlationId` links multiple events within one workflow.

Never assign a publication ID as a causation ID: publications vary per listener, whereas the business cause of `InvoicePrepared` is `OrderPlaced.eventId`, regardless of how many records the registry creates.

### 12.1. What happens after a crash?

| Crash timing | Risk | Recovery design |
| --- | --- | --- |
| Before TX1 commits | Source order/event not committed | Transaction rolls back; order not considered created |
| After TX1 commits, before billing runs | E1 may remain unprocessed | Durable publication for resubmission when needed |
| Billing performed external side effect, state not yet committed | Side effect may repeat | External idempotency key/outbox/reconciliation |
| Billing committed projection + child publication, P1 completion not recorded | E1 may be redelivered | Unique `source_event_id`; handler recognizes work is done |
| Notification crashes while processing E2 | E2 may need redelivery | Outbox idempotent on `E2.eventId` |
| E3 published with no listeners | No consumer handles E3 | No global event history by default; add audit if needed |

If registry persistence is unconfigured, or externalization lacks a durable storage strategy, the application cannot assume in-memory events will replay after restart. A chain's reliability is only as strong as the persistence and idempotency of **every link**.

### 12.2. Completion of one publication is not completion of the whole workflow

Suppose P1 completed while P2 failed. The `billing` module finished its duty **of preparing the invoice projection**, yet the system has not finished queuing the notification. A "workflow completed" flag should update only when **the domain-required output condition** is met—such as seeing `NotificationQueued` if the SLA covers queuing, or `EmailSent` if the SLA requires provider acceptance.

In real systems, persist workflow status in a process manager or aggregated projection driven by **accurately recorded events**, rather than guessing solely from completed publication counts.

## 13. Testing an event chain: from unit tests to integration tests

The `E1 → E2 → E3` chain spans multiple transaction boundaries and runs asynchronously. Unit testing a single handler verifies internal logic, but **is not enough** to prove listeners run only post-commit or old publications recover after a crash.

### 13.1. Unit testing causality

File `src/test/java/com/example/shop/events/EventMetadataTests.java`:

```java
package com.example.shop.events;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class EventMetadataTests {

    private static final Clock CLOCK = Clock.fixed(
            Instant.parse("2026-01-01T10:00:00Z"),
            ZoneOffset.UTC);

    @Test
    void childHasItsOwnIdButKeepsCorrelationAndPointsToParent() {
        UUID commandId = UUID.randomUUID();
        EventMetadata e1 = EventMetadata.fromCommand(commandId, CLOCK);
        EventMetadata e2 = EventMetadata.childOf(e1, CLOCK);
        EventMetadata e3 = EventMetadata.childOf(e2, CLOCK);

        assertEquals(commandId, e1.causationId());
        assertEquals(commandId, e1.correlationId());

        assertEquals(e1.eventId(), e2.causationId());
        assertEquals(e2.eventId(), e3.causationId());
        assertEquals(e1.correlationId(), e2.correlationId());
        assertEquals(e1.correlationId(), e3.correlationId());

        assertNotEquals(e1.eventId(), e2.eventId());
        assertNotEquals(e2.eventId(), e3.eventId());
    }
}
```

This test verifies a structural property of the **event contract**. It requires no Spring context or database and does not prove handlers ran, yet it catches bugs like "copying the parent's `eventId` to the child" or "pointing every child event to the root command instead of its direct parent."

### 13.2. Integration test for the happy path

With a PostgreSQL test database containing `shop_order`, `invoice_projection`, `notification_outbox`, and a configured Event Publication Registry, you can test end-to-end completion with Spring Boot and Awaitility:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.awaitility.Awaitility.await;

import com.example.shop.order.OrderService;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class EventChainIntegrationTests {

    @Autowired OrderService orders;
    @Autowired JdbcTemplate jdbc;

    @Test
    void orderEventuallyCreatesInvoiceAndQueuesNotification() {
        UUID orderId = orders.placeOrder(UUID.randomUUID());

        await()
            .atMost(Duration.ofSeconds(15))
            .untilAsserted(() -> {
                Long invoiceCount = jdbc.queryForObject(
                    """
                    SELECT COUNT(*) FROM invoice_projection
                    WHERE order_id = ?
                    """,
                    Long.class,
                    orderId);

                Long queuedCount = jdbc.queryForObject(
                    """
                    SELECT COUNT(*) FROM notification_outbox
                    WHERE order_id = ? AND state = 'PENDING'
                    """,
                    Long.class,
                    orderId);

                assertEquals(1L, invoiceCount);
                assertEquals(1L, queuedCount);
            });
    }
}
```

**Execution prerequisites:** configure `spring.datasource.*`, a test PostgreSQL instance (e.g., via Testcontainers), migrations for both **domain and publication registry** schemas, event listeners, and transaction manager. This code illustrates an integration test runnable once the environment is provisioned; it is not evidence that tests were executed inside this documentation module.

Do not put `@Transactional` on this end-to-end test method: if the test keeps a transaction open and rolls back at the end by default, `AFTER_COMMIT` listeners may never fire. Because listeners run asynchronously, use Awaitility with a timeout and observable business conditions instead of assuming `Thread.sleep(1000)` is always enough.

### 13.3. Test matrix to cover

| Scenario | Expectation |
| --- | --- |
| `OrderPlaced` published in committed transaction | Invoice projection appears, then notification outbox |
| Source transaction rolls back | Post-commit `@ApplicationModuleListener` does not process as succeeded |
| Two sibling listeners receive same E1 | Completion order not assumed; independent publications |
| Billing hits transient DB error | E1 incomplete for billing, recoverable |
| Billing receives same E1 again | No second invoice projection or child event for the same work |
| Notification receives same E2 again | No second outbox record for the same E2 |
| Notification fails after billing completes | Invoice stays committed; notification reprocessed separately |
| Step emits child event then rolls back transaction | Child publication is not committed as post-commit work when registry shares the transaction |
| Two orders placed close together | No mixed `correlationId`s and no assumed global ordering |
| Old event replayed after schema/class change | New serializer and listener still read it, or migration exists |
| Listener emits same event type creating accidental loop | Mechanism exists to detect and halt cycles |
| High processing latency, backlog, or heavy retries | Metrics/alerts and controlled batch recovery exist |

For tests involving **crash/restart** or recovery checks, use a persistent test database capable of restarting the application and retaining publication data across runs. Simply invoking the same handler twice in one JVM is insufficient to prove the Event Publication Registry works.

### 13.4. Testing module boundaries

File `src/test/java/com/example/shop/ModuleArchitectureTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check catches static dependency cycles and imports into another module's `internal` package. It does not check retries, ordering, or event payload correctness, so pair it with the unit and integration tests above.

Spring Modulith also offers `@ApplicationModuleTest` and per-module publication/event `Scenario` helpers. When booting modules individually, account for dependencies and stubs of other modules. To verify **all three asynchronous steps together** like the demo, a full-application integration test with a real database or suitable container is often clearer.

## 14. Observing long flows spanning multiple transactions

Because a chain can execute across multiple threads and timestamps, checking a single HTTP access log is insufficient. Collect:

- `correlationId`: locate every event of the same order workflow.
- `eventId`: distinguish E1/E2/E3 events and spot duplicate deliveries.
- `causationId`: reconstruct the parent–child event tree.
- `module` and `handler`: see which link is active.
- `publicationId` and listener target where relevant: see which delivery completed/failed.
- `attempt`, start time, and end time: find hotspots with heavy retries or slow execution.
- Business IDs like `orderId` and committed work states: domain reconciliation.

Example of three logs designed to link via IDs:

```json
[
  {
    "module": "order",
    "event": "OrderPlaced",
    "eventId": "6a3b5b16-1c2d-43e0-9a3d-0e6c8d449001",
    "causationId": "6a3b5b16-1c2d-43e0-9a3d-0e6c8d440000",
    "correlationId": "6a3b5b16-1c2d-43e0-9a3d-0e6c8d440000",
    "result": "PUBLISHED"
  },
  {
    "module": "billing",
    "event": "InvoicePrepared",
    "eventId": "6a3b5b16-1c2d-43e0-9a3d-0e6c8d449002",
    "causationId": "6a3b5b16-1c2d-43e0-9a3d-0e6c8d449001",
    "correlationId": "6a3b5b16-1c2d-43e0-9a3d-0e6c8d440000",
    "result": "PUBLISHED"
  },
  {
    "module": "notification",
    "event": "NotificationQueued",
    "eventId": "6a3b5b16-1c2d-43e0-9a3d-0e6c8d449003",
    "causationId": "6a3b5b16-1c2d-43e0-9a3d-0e6c8d449002",
    "correlationId": "6a3b5b16-1c2d-43e0-9a3d-0e6c8d440000",
    "result": "PUBLISHED"
  }
]
```

This is an **application-defined illustrative log format**. Spring Modulith does not automatically emit all these fields with those exact names and values. If logs use MDC, populate IDs into MDC at the start of the listener and clear them afterward; however, **the authoritative source is the immutable event metadata**, because asynchronous `@ApplicationModuleListener` execution may not inherit the original request's MDC.

### 14.1. Suggested metric set

| Metric/signal | Meaning | How to use |
| --- | --- | --- |
| Publication backlog per listener | Incomplete publication count | Detect a bottlenecked step |
| Oldest publication age | Work waiting too long | SLA alerting |
| Failed/resubmitted count | Listener failing or retrying frequently | Find infrastructure/schema issues |
| Handler execution latency | Processing duration per link | Tune concurrency and timeouts |
| Child events per parent event | Fan-out or unintended duplication | Spot loops and duplicate outputs |
| Event-to-final-stage latency | Duration from `OrderPlaced` to `NotificationQueued` | Measure end-to-end performance |
| Outbox pending/failed count | Remaining email delivery tasks | Separate queuing SLA from actual sending SLA |
| Completion rate by listener type | Successful processing rate | Measure stability and recovery |

These metrics are design suggestions; choose collection mechanisms matching your Spring Modulith version, Actuator/Micrometer configuration, registry backend, and observability requirements. **The absence of a publication record for an event does not prove completion**: the listener might not be registered or tracked by the registry.

### 14.2. TraceId does not replace causationId

Spring/Micrometer Tracing or OpenTelemetry can follow spans across async execution when context propagation is configured. However, traces can be sampled out, finish before a retry, or fail to survive restarts. Therefore:

- `traceId` serves technical execution tracing within a trace's lifetime.
- `correlationId` links work belonging to the same business journey.
- `causationId` builds **direct** parent–child relationships between events.

All three IDs may appear in the same log, yet they must not be assigned identical semantics.

## 15. When should you replace chaining with a coordinator?

Simple linear chains may not need a coordinator. As requirements grow complex, pure event choreography struggles to answer:

"For order E1, which branches finished, which are still pending, which need compensation, and when is the process truly done?"

Signals that a process manager/saga coordinator should be considered:

1. Waiting on **multiple independent events** to unlock the next step—e.g., payment authorized **and** stock reserved.
2. Requiring timeouts, scheduled reminders, cancellation, or escalation when deadlines expire.
3. Multi-step **compensation** branches when a downstream action fails.
4. Product needs to query end-to-end status from one place instead of stitching together multiple tables/logs.
5. Workflows with multiple versions or in-flight state migration requirements.

Example:

```mermaid
flowchart TD
    S["OrderPlaced"] --> P["PaymentAuthorized"]
    S --> I["StockReserved"]
    P --> W["Process manager / order state"]
    I --> W
    W --> D{"Both results received?"}
    D -->|"Yes"| R["ShipmentRequested"]
    D -->|"Expired/error"| C["Compensate / review"]
```

The process manager can listen to both events, persist state per `orderId`, publish `ShipmentRequested` only once both conditions are met, handle out-of-order arrivals, and avoid duplicate emissions on retry. **Causation of a fan-in event** requires a clear convention: record the last direct trigger as `causationId` and store both prerequisites in the process state.

Orchestration does not eliminate delivery, transaction, or registry concerns; it gives you one place to manage **progress conditions**, while individual handlers still must be idempotent with stable contracts.

## 16. Common mistakes when coordinating multiple event handlers

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Invoice/notification created twice | Handler receives same event again without deduplication | Unique key by source event and proper transaction |
| `NotificationQueued` appears before invoice processing finishes | Child event published outside proper transaction or emitted too early | Publish only after business decision in the right transaction/source event |
| One failing handler stalls flow forever | Exception swallowed or registry/recovery unconfigured | Surface errors properly, monitor failed publications, perform controlled resubmission |
| Permanent business failures retried endlessly | Throwing exceptions for a valid business rejection | Model a `Rejected` event and explicit state transition |
| Using `@Order` to force two async handlers to run sequentially | `@Order` does not guarantee completion order across threads | Have the second handler listen to the first's **outcome event** |
| Assuming one completed listener means the entire event is done | Multiple publications exist for one event | Track per target listener |
| Assuming publisher return means the chain completed | Listeners may run post-commit and asynchronously | Observe final-stage event/state |
| Creating child event with parent's `eventId` | Duplicate identity corrupting the causation graph | Generate a new ID and set cause = parent `eventId` |
| Using `ThreadLocal` to get causation in an async listener | Context does not automatically survive threads/restarts | Carry metadata on the event |
| Emitting the same event type inside its own listener without a stop condition | Creates an infinite event loop | Guard with explicit state transitions and emission conditions |
| Emitting a fresh event on every retry of already-committed work | Downstream side effects multiply | Handler idempotency and outputs committed in the same transaction |
| Using internal events to call services and wait immediately | Hard to control timeouts and consistency | Use synchronous APIs when results are needed in the current transaction |
| Placing another module's entities/repositories in payloads | Leaks implementation and increases static coupling | Public events carry IDs and needed data only |
| Failing to test source rollback | Post-commit listeners do not fire without a committed transaction | Integration tests with a real transaction manager |
| Updating projections while ignoring compatibility with old events | Registry replay fails after deployment | Contract tests with older serialized events and proper migrations |

## 17. Practice exercise: event chain from reservation to confirmation email

**Context:** A booking application has three modules: `reservation`, `billing`, and `email`. A user sends `ConfirmReservationCommand`; the system records the booking, then must prepare an invoice and queue a confirmation email.

### Implementation requirements

1. Draw a package tree containing the public events `ReservationConfirmed`, `InvoicePrepared`, and `ConfirmationEmailQueued`; place handlers inside each owning module's `internal` package.
2. Define `EventMetadata(eventId, causationId, correlationId, occurredAt)`. Specify `commandId` as the cause/correlation of the first event.
3. Inside `reservation`'s transaction, save the booking and publish `ReservationConfirmed(E1)`.
4. Create an `@ApplicationModuleListener` in `billing`: receive E1, write an invoice projection keyed by `E1.eventId`, and emit `InvoicePrepared(E2)` with cause `E1`.
5. Create an `@ApplicationModuleListener` in `email`: receive E2, write an idempotent outbox record keyed by `E2.eventId`, and emit `ConfirmationEmailQueued(E3)` with cause `E2`.
6. Use an integration test with a test database and Awaitility to verify that once E1 commits, one invoice projection and one outbox record eventually exist.
7. Deliberately make `billing` throw a single SQL error; verify `email` does not process an uncommitted E2, then trigger recovery to finish the chain.
8. Redeliver E1/E2 again; verify neither the projection nor the outbox duplicates.
9. Add `analytics` listening to `ReservationConfirmed` in parallel; explain why you must not rely on execution order between `analytics` and `billing`.
10. Suppose you must also wait for `PaymentAuthorized` before sending the email: decide whether to continue chaining or introduce a process manager, and explain why.

### Guided solution

Expected causal path:

```text
ConfirmReservationCommand C1
  └── ReservationConfirmed E1        cause=C1, corr=C1
        ├── InvoicePrepared E2       cause=E1, corr=C1
        │    └── ConfirmationEmailQueued E3
        │                             cause=E2, corr=C1
        └── AnalyticsRecorded E4     cause=E1, corr=C1
```

E1/E2/E3/E4 each have their own `eventId`. Billing and analytics are **sibling consumers** of E1, so they have no default completion order. Billing's handler must commit its invoice projection and E2 publication safely; email's handler does the same for its outbox and E3 event. If E1 or E2 is redelivered, consumers use idempotency keys to avoid duplicate side effects.

When two independent conditions `InvoicePrepared` and `PaymentAuthorized` exist, track state per `reservationId` and notify once **both** have completed; a coordinator/process manager is the clearer choice if the workflow involves timeouts, compensation, and centralized observability requirements.

## 18. Event processing chain implementation checklist

- [ ] Name each event after a **business fact**, not "call handler X."
- [ ] Give each step a clear owner, public input/output contracts, and defined transaction boundary.
- [ ] Have handlers import another module's event API rather than internal repositories/implementations.
- [ ] Give child events a **new `eventId`**, parent `causationId`, and inherited `correlationId`.
- [ ] Ensure publishers have no static dependency on consumer implementations.
- [ ] Do not assume ordering among multiple `@ApplicationModuleListener`s receiving the same event.
- [ ] Emit child events only once the current step's business outcome is accurately recorded.
- [ ] Use transactions + appropriate registry persistence when reliable post-commit communication is required.
- [ ] Give every handler idempotency keyed on source event and business key as needed.
- [ ] Surface transient errors for recovery; model permanent business errors as explicit outcomes.
- [ ] Ensure no infinite trigger loops exist; state transitions and stop conditions are verifiable.
- [ ] Bound retries, staleness, and resubmission, avoiding unsafe concurrent reprocessing.
- [ ] Emit logs/metrics/traces carrying `eventId`, `causationId`, `correlationId`, and listener info.
- [ ] Write integration tests covering commits, rollbacks, duplicates, retries, and eventual completion.
- [ ] Introduce an appropriate process manager or state machine for complex fan-in or compensation.
- [ ] Distinguish **publication completed**, **business step completed**, and **workflow completed**.

Event processing chains create a loose communication pathway across modules: the current step announces **an outcome**, and the next step decides how to react. In Spring Modulith, using post-commit `@ApplicationModuleListener`s, explicit event contracts, and the Event Publication Registry makes those pathways more resilient. Ultimate reliability still depends on transactions, idempotency, error handling, and observability across **every link**.

### References

- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, Event Publication Registry, publish/subscribe, and recovery.
- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application boundaries, API/internal, and named interfaces.
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): checking dependency cycles and API access.
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest` and testing event interactions.
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` by transaction phase.
- [Spring Framework Reference — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html): role of ApplicationContext and event publishing in Spring.

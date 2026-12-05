# Separating Listeners from Services in Spring Modulith Application Events

## 1. Design problem: a listener should not become a business service

In **Spring Modulith**, application modules can communicate via events to reduce direct coupling and keep business boundaries clear. The publishing module emits a fact such as `OrderPlaced`; the receiving module decides how to react. A common initial approach is writing all logic directly inside the method annotated with `@EventListener` or `@ApplicationModuleListener`.

That feels fast at first, yet as features grow, the listener easily turns into a "second service": querying data, checking business rules, calling repositories, invoking external APIs, retrying, logging, handling errors, and deciding state. It then becomes hard to test each responsibility independently, reuse business logic, and explain why the module behaves the way it does.

This lesson **"Separating Listeners from Services"** in the **"Listeners and subscribers"** chapter of **SPRING_MODULITH_APPLICATION_EVENTS** targets a clean division of responsibilities:

- **Listener:** event entry point that adapts the event contract into a business call in the receiving module, propagates errors, and adds minimal observability context.
- **Application service / use-case service:** executes a use case owned by the receiving module, coordinating the domain model, repositories, transactions, and idempotency policies.
- **Domain model / domain service:** protects invariants and core business rules.
- **Infrastructure adapter:** sends emails, makes HTTP calls, handles persistence, talks to brokers, and performs infrastructure work.

This separation does not mean every class must have only one line. The goal is **clarifying behavior ownership**, not merely moving hundreds of lines from a listener into a class named `SomethingService`.

### Learning objectives

After this lesson, you will be able to distinguish a **thin listener** from a **business-handling service**, organize packages along Spring Modulith boundaries, choose transactions and after-commit execution points, design error handling/retries/idempotency, test listeners and services independently, and evaluate when separating classes further is or is not worthwhile.

## 2. How do listeners and services differ?

| Perspective | Listener / subscriber | Application service |
|---|---|---|
| Primary role | Receives events from Spring infrastructure and translates them into a meaningful request for the module | Executes a use case owned by the module |
| Typical input | `OrderPlaced`, `PaymentCaptured`, `StockReserved` | `ScheduleOrderConfirmation`, `ReserveStock`, `RecordPayment` |
| Expected dependencies | Public event contract, one or a few use-case interfaces, logger/metrics | Domain model, repositories, policies, required adapters |
| Business rules | Minimal; only necessary input contract checks or routing | Owns rules, transactions, and state decisions |
| Deduplication | Forwards required identifiers/correlation | Enforces atomic idempotency and state checks |
| Exception handling | Does not hide recoverable errors; surfaces them to publication management | Classifies errors, rolls back, applies retry rules or domain outcomes |
| Testing | Does an incoming event call the right use case with the right arguments? | Does the use case uphold invariants and side effects across scenarios? |
| Coupling to Spring event API | Can depend on Spring annotations | Needs no event annotations; callable from other adapters |

A listener is an **inbound adapter** of the module. From a hexagonal architecture perspective, an event from another module is one trigger for a use case, just like an HTTP controller or a scheduled job. Multiple inbound channels can invoke the same use-case service while preserving their distinct semantics.

**Not every listener is required to call a service.** A trivial subscriber that only increments a technical counter with no business rules can handle it directly, provided it stays readable and does not swallow errors. For business side effects, data mutations, or testable behavior, however, extracting a service usually pays off.

## 3. Anti-pattern example: a listener taking on every responsibility

Consider sending an "order received" email in the `notifications` module.

```java
// Condensed anti-pattern for discussion, not production code.
@Component
class OrderNotificationListener {

    private final CustomerRepository customers;
    private final NotificationRepository notifications;
    private final MailClient mailClient;

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        var customer = customers.findByOrderId(event.orderId())
                .orElseThrow();

        if (customer.optedOut()) {
            return;
        }

        if (notifications.existsByOrderId(event.orderId())) {
            return;
        }

        mailClient.send(
                customer.email(),
                "Your order was received"
        );

        notifications.save(
                Notification.sent(event.orderId(), customer.email())
        );
    }
}
```

Issues to recognize:

1. **Mixed responsibilities:** The event adapter knows how to look up customers, apply notification consent policies, check duplicates, send emails, and persist state.
2. **Hard to reuse:** If an HTTP endpoint or scheduled job also needs to schedule confirmation emails, the logic is locked inside an event-listener annotation.
3. **Coupling to another module's internals:** If `CustomerRepository` belongs to `customers`, importing an internal repository violates design boundaries; use a public query contract or properly authorized data.
4. **Race condition:** `existsByOrderId()` followed by `save()` does not guarantee uniqueness when two listeners run concurrently.
5. **External-system failure window:** The email may be sent yet the process crashes before `notifications.save(...)`; replay can send it again.
6. **Hard to test:** Testing event-to-business mapping forces mocking the database, policies, and mail client.
7. **Unclear failure semantics:** Is returning early on `optedOut` a valid publication completion? Decide and record this explicitly by business rules.

Separating the listener from the service **does not automatically fix** all of these issues, yet it creates the right boundary to solve each one in the right place.

## 4. Target architecture: thin listener, service owns the use case

Example layout under the Spring Boot root package:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlaced.java                   # Public event API
│   └── internal
│       ├── OrderService.java              # Publisher
│       └── OrderRepository.java
└── notifications
    └── internal
        ├── OrderNotificationListener.java # Event adapter
        ├── ScheduleConfirmation.java      # Use-case input
        ├── ConfirmationService.java       # Application service
        ├── NotificationJob.java           # Domain/persistence model
        ├── NotificationJobRepository.java # Outbound persistence port
        └── MailDeliveryAdapter.java       # External system adapter
```

In this example, `orders` and `notifications` are two application modules; `OrderPlaced` lives in `orders`'s public package, while notifications's implementation components sit under `notifications.internal`.

```mermaid
flowchart LR
    subgraph Orders["orders module"]
      A["OrderService"] --> B["ApplicationEventPublisher"]
      B --> C["OrderPlaced (public event)"]
    end
    subgraph Notifications["notifications module"]
      D["OrderNotificationListener (adapter)"] --> E["ScheduleConfirmation (internal command)"]
      E --> F["ConfirmationService (use case)"]
      F --> G["NotificationJobRepository"]
      F --> H["NotificationPolicy"]
    end
    C -->|"AFTER_COMMIT"| D
    G --> I["DB jobs"]
    I --> J["Delivery worker / sender"]
    J --> K["Email provider"]
```

**Two vital boundaries:**

- **Between modules:** `notifications` knows only `orders.OrderPlaced`; it never needs to call `orders.internal.OrderRepository`.
- **Inside the receiving module:** The listener merely translates the event into an internal command. The service and domain model govern the use case; email/database adapters handle technical details.

The same service can be called through multiple adapters without duplicating logic. Still, never make a service public API just to "reuse everywhere" if it represents private module logic.

## 5. Designing a sufficiently stable event contract

An event should describe a **fact that occurred**, not detailed instructions for how a consumer must handle it. Example:

```java
// orders/OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderPlaced {
        if (eventId == null || orderId == null || occurredAt == null) {
            throw new IllegalArgumentException("Required event fields missing");
        }
    }
}
```

Explanation:

| Field | Meaning | What may the listener do? |
|---|---|---|
| `eventId` | Identifies one occurrence of the fact | Forward to the service for tracing or fact-level deduplication |
| `orderId` | The placed order | Use as the use-case key inside notifications |
| `occurredAt` | Timestamp when the fact was created per publisher rules | Use for observability or business cutoffs if policy requires |

Do not stuff customer emails, entire JPA entities, access tokens, or payment details into the event just to make emailing easier for the listener. If the receiving service needs extra data, use a **controlled public API** or an appropriate snapshot defined by the data owner.

**Do not over-infer:** `OrderPlaced` means the order was placed per `orders`'s contract; it does not assert that payment was captured or stock was reserved. The confirmation service must send messaging matching that exact fact.

## 6. Step 1: the publisher knows only the business fact

Example publisher in the `orders` module:

```java
// orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        Order order = orders.save(Order.place(command));

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                clock.instant()
        ));
        return order.id();
    }
}
```

`OrderRepository`, `Order`, and `PlaceOrderCommand` are assumed types; a real application must define the domain, `Clock` bean, datasource, and transaction manager. The snippet focuses on **the event emission point**, not a full standalone runnable example.

**Never inject `ConfirmationService` into `OrderService`** just to "send email right after creating an order". The publisher should not know which modules consume the fact. Independent listeners decide how to react.

Note: `publishEvent(...)` runs inside the open transaction; **it does not mean data has committed**. To execute side effects only after the fact is durable, receiving listeners must use appropriate after-commit semantics.

## 7. Step 2: the listener acts purely as an event → use-case adapter

Create an internal command in the notifications module:

```java
// notifications/internal/ScheduleConfirmation.java
package com.example.shop.notifications.internal;

import java.util.UUID;

record ScheduleConfirmation(
        UUID orderId,
        UUID sourceEventId
) {
    ScheduleConfirmation {
        if (orderId == null || sourceEventId == null) {
            throw new IllegalArgumentException("IDs are required");
        }
    }
}
```

The listener receives the event and converts it into a command for the service to handle:

```java
// notifications/internal/OrderNotificationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final ConfirmationService confirmations;

    OrderNotificationListener(ConfirmationService confirmations) {
        this.confirmations = confirmations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        confirmations.schedule(new ScheduleConfirmation(
                event.orderId(),
                event.eventId()
        ));
    }
}
```

This listener **does not decide recipients**, **does not pick email templates**, **does not touch repositories**, and **does not call the mail provider**. It knows only two contracts: `OrderPlaced` from the publishing module and `ScheduleConfirmation` for the internal use case.

Benefits:

- If the event's name or payload changes, the adapter is the single place to update mapping.
- If notification logic changes, the service changes without touching event subscriptions.
- Tests use event fixtures to verify mapping without booting a database.
- Service logic can be invoked from a scheduled job or controller in the same module without depending on Spring event annotations.

### 7.1. Should the listener validate the event?

Distinguish two cases:

1. **Technical contract validation:** truly required fields are non-null, event type matches. Ideally the event constructor/serializer enforces this; the listener can fail fast on invalid payloads.
2. **Business decisions:** whether an order should receive an email, whether one was sent, current state, and notification consent. These rules belong in the notifications module's service/domain.

Never put heavy business logic in the listener under the label "validation". Checking `event.orderId() != null` is a technical guard; checking `customer.optedOut()` is a business policy.

### 7.2. Should you pass the event straight into the service?

You can write `confirmations.schedule(event)` if the event itself is a suitable input and that dependency is intentional. However, when the application service takes `OrderPlaced` directly, it couples to the publishing module's contract. An internal command separates:

- **External module contract:** `OrderPlaced`.
- **Internal use-case input:** `ScheduleConfirmation`.

In small projects, an extra mapping class might not be worth it; decide based on schema-change risk, number of input channels, and testing needs. More important is that **the service does not depend on Spring's event APIs**.

## 8. Step 3: the service owns behavior and state

In a more reliable design, the listener **does not send email immediately**; it asks the service to **persist a durable notification job**. A delivery worker can then send, retry, and reconcile under its own SLA.

```java
// notifications/internal/ConfirmationService.java
package com.example.shop.notifications.internal;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ConfirmationService {

    private final NotificationJobRepository jobs;
    private final NotificationPolicy policy;

    ConfirmationService(
            NotificationJobRepository jobs,
            NotificationPolicy policy
    ) {
        this.jobs = jobs;
        this.policy = policy;
    }

    @Transactional
    public void schedule(ScheduleConfirmation command) {
        if (!policy.isConfirmationAllowed(command.orderId())) {
            // Use only if "do not send" is a valid business outcome.
            return;
        }

        jobs.insertIfAbsent(
                command.orderId(),
                NotificationType.ORDER_RECEIVED,
                command.sourceEventId()
        );
    }
}
```

`NotificationJobRepository`, `NotificationPolicy`, and `NotificationType` are illustrative APIs/types of the notifications module itself. `insertIfAbsent` is an **application-implemented contract** using atomic operations or database unique constraints—not a built-in Spring Data method.

Here, the service decides:

- Is scheduling a confirmation job permitted for this order?
- Which notification type should the job record?
- How is the job created **once** when the same event is redelivered?
- How is the outcome recorded if business rules choose not to send?

The listener knows none of those rules. Service tests focus directly on them.

### 8.1. What counts as listener "success"?

In this design, the listener succeeds when **the confirmation job is durably persisted or business rules validly decide no job is needed**. It **does not promise the email reached an inbox**.

That is an intentional contract choice:

| Action | Success confirmation point |
|---|---|
| `OrderPlaced` published | The orders module created the fact inside its transaction |
| `OrderNotificationListener` succeeds | Notifications scheduled the job or skipped per business rules |
| Delivery worker finishes | The email provider accepted/sent per system definition |
| Customer actually reads email | Cannot be inferred from listener publication completion |

If business rules require that a publication is not marked complete until the email provider accepts it, handle delivery directly in the service and let errors propagate to the listener. The trade-off is slower listeners, harder control over non-database side effects, and provider outages piling up publication backlogs. No single pattern fits every case; define SLAs and confirmation points explicitly.

### 8.2. Keep invariants in the domain/service, don't just "move code"

Simply moving the same `if (!exists)... save... send...` block from the listener into a service is not enough. Fix **concurrency and idempotency**:

- Use unique constraints or UPSERT so concurrent consumers cannot create duplicate jobs.
- Query data ownership through proper APIs rather than importing another module's internal repository.
- Classify transient versus permanent failures.
- Define when skipping is valid versus when an error must be raised.
- Protect the service transaction and never assume external email systems join the transaction.

That is the real architectural payoff of having a service own the use case.

## 9. Database constraints to protect idempotency

Suppose each order may have only one `ORDER_RECEIVED` job. An example schema:

```sql
CREATE TABLE notification_jobs (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    notification_type VARCHAR(50) NOT NULL,
    source_event_id UUID NOT NULL,
    status VARCHAR(30) NOT NULL,
    CONSTRAINT uq_notification_business
        UNIQUE (order_id, notification_type)
);
```

`(order_id, notification_type)` fits **a "once per order, per notification type" rule**, not a universal rule across all domains. If an order can legitimately send multiple "payment reminder" notifications, choose another key such as a notification request ID.

Distinguish two levels of idempotency:

- **Publication idempotency:** An event `eventId=A` can be redelivered to the listener after a crash or retry.
- **Business idempotency:** Two distinct events might both trigger an `ORDER_RECEIVED` email for the same order. Only a business-key constraint enforces this rule.

Common anti-pattern:

```java
// NOT safe enough when two listeners run concurrently.
if (!jobs.existsByOrderIdAndType(orderId, type)) {
    jobs.save(new NotificationJob(orderId, type));
}
```

Two transactions can both observe "not found" and both insert. If the business rule demands at most one job, the database must enforce an **appropriate unique constraint**; the service implements insert-if-absent and handles duplicate keys consistently with the database engine.

**Caution:** Catching a unique-constraint exception and continuing to write inside the same transaction can be unsafe on some databases (the transaction is already marked aborted). Use an appropriate UPSERT statement or an explicitly designed transaction boundary. Never treat a `try/catch` block as proof of atomic idempotency.

## 10. Splitting transactions across publisher, listener, and service

In Spring Modulith, `@ApplicationModuleListener` is a convenience annotation for post-commit, asynchronous, dedicated-transaction event handling per the semantics supported by your release. Understand **which transaction** is active rather than just counting annotations.

```mermaid
sequenceDiagram
    participant O as OrderService (orders)
    participant DB as Database
    participant E as Event infrastructure
    participant L as NotificationListener
    participant S as ConfirmationService
    O->>DB: Save order in TX_A
    O->>E: publishEvent(OrderPlaced)
    O->>DB: COMMIT TX_A
    E-->>L: AFTER_COMMIT, runs async
    L->>S: schedule(command)
    S->>DB: Insert job in TX_B
    DB-->>S: COMMIT TX_B
    S-->>L: Complete
    Note over E,L: Publication can be marked complete
```

The diagram shows **two logical transactions**. Exact execution depends on AOP, the transaction manager, and listener configuration. With `@ApplicationModuleListener` in a supported setup, the annotation establishes an independent transaction for the listener; a service method annotated with `@Transactional` using default `REQUIRED` propagation joins that active transaction.

Avoid putting `REQUIRES_NEW` on every service just because the listener is async. Opening extra nested transactions can let the service commit while the listener later fails in confusing ways.

### 10.1. Transaction rules to remember

1. `OrderService.placeOrder` runs in orders's business transaction.
2. `publishEvent` may be called **before TX_A commits**.
3. Post-commit listeners react only after TX_A succeeds, not on rollback.
4. Notifications's TX_B protects only the receiving module's data; it **never rolls back TX_A**.
5. Non-database side effects (SMTP, payment APIs, HTTP providers) do not join TX_B.
6. If a service calls its own `@Transactional` method via `this`, Spring proxies may not apply the annotation; review actual call paths.
7. If an event is published **outside a transaction**, default `@TransactionalEventListener` does not run unless appropriate fallback is configured.

### 10.2. Should `@Transactional` be on both the listener and the service?

More annotations are not automatically safer. You can:

- Use `@ApplicationModuleListener` for the listener boundary and `@Transactional` on the service to express an independent use case.
- Let the service own the transaction if other adapters call it and the listener's transaction does not fit; test actual propagation.
- Avoid code implicitly depending on commit order between the service and the publication registry; integration tests confirm real persistence behavior.

When reusing a service from an HTTP controller, defining the transaction at the service clarifies the use-case contract. With multiple datasources or transaction managers, specify the exact manager and propagation.

## 11. Exceptions must cross the right boundaries

With a publication registry, a core goal is **letting infrastructure know when a listener has not finished**. Therefore, listeners must not swallow service errors and return normally when work should be recovered.

### 11.1. Anti-pattern: log and pretend it succeeded

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        confirmations.schedule(new ScheduleConfirmation(
                event.orderId(), event.eventId()
        ));
    } catch (RuntimeException ex) {
        log.error("Scheduling failed", ex);
        // Not rethrowing: caller may treat the listener as succeeded.
    }
}
```

Completion tracking may mark the publication processed even though no job was created. For critical flows, this turns a transient failure into silent permanent data loss.

### 11.2. Better approach: preserve the failure signal

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        confirmations.schedule(new ScheduleConfirmation(
                event.orderId(), event.eventId()
        ));
    } catch (RuntimeException ex) {
        log.error(
                "notification-scheduling-failed eventId={}",
                event.eventId(),
                ex
        );
        throw ex;
    }
}
```

The example assumes the listener already has a logger. **Protect logs:** exceptions may contain personal data or external details; avoid dumping full events or credentials. If only status logging is needed, let exceptions propagate naturally without catching them in the listener.

### 11.3. Valid skipping differs from swallowing errors

If the service determines "customer did not opt into confirmation emails" as a valid business outcome, record that decision and return normally. That is not a "retryable error".

If the service cannot find data due to replication lag or a customers-service outage, returning normally risks **losing notifications**. Classify outcomes clearly:

| Outcome | What should listener/service do? | Publication meaning |
|---|---|---|
| Job created successfully | Return normally | Listener completed the scheduling step |
| Job already exists for same business key | Return normally after proper verification | Duplicate handled safely |
| Business policy intentionally skips | Log/record decision and return | Valid completion |
| Temporary database failure | Throw error for controlled recovery | Incomplete |
| Event contract incompatible | Log error, alert, do not hide exception | Requires code fix/migration |
| Remote provider timeout, unknown outcome | Query/reconcile before retrying | Do not blindly assume total failure |

**Never retry infinitely** on contract mismatches or permanently invalid data. The event publication registry detects incomplete publications when suitable persistence is configured, while resubmission/retry strategies must be tailored to your release and application.

## 12. When to separate the job-scheduling service from the delivery service?

The "listener → schedule service → durable job → delivery worker" pattern shortens listener execution time and isolates provider failures from business transactions. It also clarifies **when the listener is considered complete**.

Two common options:

| Option | Listener calls | Completion point | Pros | Risks / trade-offs |
|---|---|---|---|---|
| **A. Execute side effect in service** | `sendConfirmation` | Service returns after send attempt | Fewer classes and tables; immediate provider errors | Slower; provider outages build backlog; hard to make atomic with registry |
| **B. Schedule durable job** | `scheduleConfirmation` | Job committed | Fast listener; separates delivery SLA and retries | Extra job table/worker; "event handled" does not mean "email sent" |

Choose B when side effects are slow, have independent retries, need reconciliation, or face high volume. Choose A when the use case is simple, running a separate job infrastructure is unjustified, and outcomes are protected by proper idempotency.

For tasks requiring critical synchronous state—such as authorizing payment to decide if an order can be placed—never turn them into post-commit listeners just for layering purity. **Business consistency requirements dictate boundaries**, not annotation names.

### 12.1. Delivery workers also need clean service/adapter responsibilities

When using a job table:

```text
OrderNotificationListener
        |
        v
ConfirmationService.schedule(...)
        |
        v
notification_jobs: PENDING
        |
        v
NotificationDeliveryWorker
        |
        v
DeliveryService
        |
        v
MailProviderAdapter
```

The worker polls due jobs without embedding all email policies inside itself. `DeliveryService` governs delivery states, retries, idempotency keys, and ambiguous provider responses. `MailProviderAdapter` merely implements the provider API.

**Do not treat a job table as an exactly-once silver bullet.** If the provider sends the email and the process crashes before marking the job sent, a retry can still happen. Use provider-side idempotency, status checks, or business-acceptable duplicate handling.

## 13. The event publication registry still matters after separating services

Spring Modulith provides the **event publication registry** to track event delivery to matching listeners. With an appropriate starter/persistence setup, incomplete publications are stored and reviewed for recovery when listeners fail.

Separating listeners from services does not make the registry redundant. On the contrary, it helps **define a crisp completion boundary**.

```mermaid
flowchart TD
    A["Event OrderPlaced"] --> B["Publication to NotificationListener"]
    B --> C["Listener calls ConfirmationService"]
    C --> D{"schedule(...) succeeds?"}
    D -->|"Yes"| E["PENDING job committed"]
    E --> F["Listener returns normally"]
    F --> G["Publication completes"]
    D -->|"No"| H["Throws exception"]
    H --> I["Publication incomplete"]
    I --> J["Investigate + resubmit as appropriate"]
    J --> C
```

**Verify per version:** which listener types the registry tracks, serialization format, publication-write transactions, APIs for querying incomplete publications, replay/resubmission, retention, and cleanup.

### 13.1. One event with multiple listeners

Suppose `OrderPlaced` is handled by both notifications and inventory. If notifications fails while inventory succeeds, publications must be tracked **per listener**, rather than marking "the whole event failed" and rerunning all side effects.

| Event | Consumer | Task | Outcome |
|---|---|---|---|
| `OrderPlaced(A)` | `notifications` | Schedule confirmation job | Transient failure |
| `OrderPlaced(A)` | `inventory` | Request stock reservation | Completed |
| `OrderPlaced(A)` | `analytics` | Update metrics | Completed |

The statuses in the table are explanatory labels, not official Spring Modulith schemas or enums.

### 13.2. Separating services does not mean automatic retries

Having a registry gives you storage and querying of publications; **it does not mean an appropriate retry schedule exists**. Design explicitly:

- Which errors are eligible for resubmission?
- After how long? Is there backoff and a max attempt limit?
- If a listener consistently fails on an old event, who decides migration/skipping?
- Are there alerts for aged/SLA-breached publications?
- If a job was already scheduled before the registry marked completion, is replay safe?

Answers depend on idempotent services, persistence mechanics, and operational policies, not just listener annotations.

## 14. Testing the isolated listener: event → command

Because the listener is thin, you can unit test it without a Spring context, database, or external provider. Place the test in the same package to call the package-private method.

```java
// src/test/java/com/example/shop/notifications/internal/OrderNotificationListenerTest.java
package com.example.shop.notifications.internal;

import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import com.example.shop.orders.OrderPlaced;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderNotificationListenerTest {

    @Test
    void forwardsPublicEventAsInternalCommand() {
        ConfirmationService service = mock(ConfirmationService.class);
        OrderNotificationListener listener =
                new OrderNotificationListener(service);

        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        var event = new OrderPlaced(
                eventId, orderId, Instant.parse("2026-01-01T09:00:00Z")
        );

        listener.on(event);

        verify(service).schedule(argThat(command ->
                command.orderId().equals(orderId)
                        && command.sourceEventId().equals(eventId)
        ));
    }
}
```

This test protects the **mapping contract** between the public event and the use case. It does not prove after-commit behavior, async listener invocation, or registry completion tracking; those require separate integration tests.

If the listener accumulates business rules, this test starts needing mocks for repositories, external APIs, and policies. That is a clear signal to move that logic into the appropriate service or domain model.

### 14.1. Testing that the listener does not hide exceptions

```java
package com.example.shop.notifications.internal;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

import com.example.shop.orders.OrderPlaced;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderNotificationFailureTest {

    @Test
    void propagatesServiceFailure() {
        ConfirmationService service = mock(ConfirmationService.class);
        doThrow(new IllegalStateException("temporary DB outage"))
                .when(service).schedule(any(ScheduleConfirmation.class));

        var listener = new OrderNotificationListener(service);
        var event = new OrderPlaced(
                UUID.randomUUID(), UUID.randomUUID(), Instant.now()
        );

        assertThatThrownBy(() -> listener.on(event))
                .isInstanceOf(IllegalStateException.class);
    }
}
```

This test needs no Modulith starter because it calls the method directly; it **does not prove** the registry records failures in a real runtime. Likewise, never infer transaction rollback from a thrown exception test alone; transaction tests must observe the real database and transaction manager.

## 15. Testing the service: business rules and uniqueness

The service must be tested against business outcomes. For job scheduling, cover at least these scenarios:

| Scenario | Expectation |
|---|---|
| Valid command, eligible to send | Creates one `ORDER_RECEIVED` job |
| Same event received again | Still only one job exists |
| Different event for same order and notification type | No second job created if business rules dictate once |
| Policy forbids sending | No job created; intentionally skipped |
| Transient database error | Transaction rolls back; exception propagates |
| Two threads concurrently create same business key | Unique constraint protects, outcome is idempotent |

Verify repository/domain guarantees with an integration test against the actual database. Example contract test structure:

```java
// Illustrative test skeleton, placed in @SpringBootTest / @DataJpaTest
// matching actual repository, schema, and transactions.
@Test
void duplicateCommandCreatesSingleNotificationJob() {
    UUID orderId = UUID.randomUUID();

    var first = new ScheduleConfirmation(orderId, UUID.randomUUID());
    var duplicate = new ScheduleConfirmation(orderId, UUID.randomUUID());

    confirmations.schedule(first);
    confirmations.schedule(duplicate);

    assertThat(jobs.countByOrderAndType(
            orderId, NotificationType.ORDER_RECEIVED
    )).isEqualTo(1);
}
```

This code is only a **test skeleton**; `jobs.countByOrderAndType` and atomic insertion must be implemented. Using two distinct source event IDs intentionally tests **business idempotency**, not just deduplicating copies of the same event.

Never mock `jobs.insertIfAbsent(...)` and claim race conditions were tested. Proving atomicity requires testing against a real database with real concurrency and unique constraints.

## 16. Spring Modulith and transaction integration testing

Unit testing the listener and service separately does not prove Spring actually emits and delivers events after commit. Add module-level or application-level tests.

### 16.1. Testing the publisher with `PublishedEvents`

```java
// Illustrative example placed in a package matching use-case visibility.
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPublisherModuleTest {

    @Autowired OrderService orders;
    @Autowired PublishedEvents published;

    @Test
    void publishesOrderPlacedAfterValidStateTransition() {
        PlaceOrderCommand command = OrderFixtures.validCommand();
        UUID orderId = orders.placeOrder(command);

        assertThat(published.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(orderId));
    }
}
```

`OrderFixtures` and domain types are assumed project components. `PublishedEvents` proves **the publisher emitted the event**, not that the transaction committed or listeners succeeded.

### 16.2. Testing real after-commit and rollback behavior

For `@ApplicationModuleListener` or `@TransactionalEventListener(phase = AFTER_COMMIT)`, test:

- **Commit:** orders TX succeeds; notifications receives the fact and schedules a job.
- **Rollback:** publisher called `publishEvent` inside TX yet TX rolled back; no job is scheduled.
- **Consumer failure:** job DB does not commit; publication remains detectable as incomplete if registry persistence is configured.
- **Replay:** reprocessing the same event creates no duplicate job.

A test method annotated with `@Transactional` in Spring Test normally rolls back at the end, so it cannot prove an after-commit listener ran. Commit a real transaction using `TransactionTemplate` or suitable test helpers, then wait on a **bounded-timeout condition** for async listeners; avoid fixed `Thread.sleep(...)`.

Example integration test skeleton:

```java
// Illustrative snippet inside a configured @SpringBootTest:
// @Autowired TransactionTemplate transactions;
// @Autowired ApplicationEventPublisher events;
// @Autowired NotificationJobRepository jobs;

@Test
void rollbackDoesNotScheduleConfirmation() {
    UUID orderId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    transactions.executeWithoutResult(status -> {
        events.publishEvent(
                new OrderPlaced(eventId, orderId, Instant.now())
        );
        status.setRollbackOnly();
    });

    assertThat(jobs.countByOrderAndType(
            orderId, NotificationType.ORDER_RECEIVED
    )).isZero();
}
```

This snippet will not run standalone without a database, fixtures, Spring context, and transaction manager. To prove **the after-commit listener is actually registered**, pair it with a commit test waiting for the job within a reasonable timeout. Otherwise, a rollback test asserting zero jobs can pass falsely simply because the listener was never registered.

### 16.3. Testing the registry and failure recovery

With a persistence registry starter matching your current release, write dedicated tests:

1. Commit a real `OrderPlaced`.
2. Make `ConfirmationService.schedule(...)` throw after the listener starts.
3. Confirm notifications's publication is **incomplete** via the version-appropriate API/query.
4. Fix the fault and trigger configured resubmission.
5. Confirm one valid job is created, the listener completes, and publication status transitions accordingly.
6. Replay the same event or simulate a crash after job commit but before completion; verify the job is not duplicated.

Do not hardcode guessed registry methods; publication storage APIs, resubmission, and status names vary by version/starter. Test against your actual runtime infrastructure rather than treating illustrative descriptions as official APIs.

## 17. Testing module boundaries, not just listeners

Separating listeners from services goes hand in hand with protecting Spring Modulith package boundaries. Architecture test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesDeclaredModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If notifications imports `orders.internal.OrderRepository`, revisit orders's public API; a thin listener whose service reaches around into another module's internal repository is still a design violation.

**Note:** `ApplicationModules.verify()` checks architectural constraints supported by Modulith under configuration, not whether a listener is thin enough, a service is idempotent, or an email was sent once. Architecture and runtime behavior need separate test suites.

## 18. When should you NOT over-separate listeners and services?

More layers are not automatically better. Consider these cases:

| Situation | Suggested approach |
|---|---|
| Listener only records a simple technical metric with no invariants | Handle directly while keeping observability boundaries clear |
| Listener makes a single repository call with no business policy | Extract if it will grow or needs test/retry separation; avoid meaningless wrapper classes |
| A use case can be invoked via HTTP, events, and schedules | Share one service/use case with thin adapters for each channel |
| A service merely delegates unchanged to another service | Review whether the abstraction clarifies a contract or just adds depth |
| Business logic belongs to an aggregate | Place rules in the domain model instead of dumping everything into an application service |
| Multi-module orchestration needs timeouts/compensation | Consider an explicit process manager/workflow orchestration rather than one giant listener |
| Rules require synchronous pre-commit results | Never replace with after-commit events just to satisfy a layering pattern |

A class named `EventHandlingService` holding logic for every event is not clean separation. Organize by **business capability / use case**, such as `ConfirmationService`, `StockReservationService`, and `PaymentReconciliationService`.

### 18.1. Avoid creating a new "god service"

If the listener is thin yet `NotificationService` has 40 methods covering template rendering, scheduling, SMS sending, email sending, consent management, and dashboard updates, responsibilities are still tangled. Split by real capabilities and change drivers:

- `ConfirmationService`: decides whether to create a confirmation job.
- `NotificationPolicy`: rules permitting sending per notification type.
- `DeliveryService`: coordinates sending and delivery states.
- `MailProviderAdapter`: integrates with the concrete email provider.

You do not need all of those classes on day one; split only when change drivers or testing demands justify it.

## 19. Observability: knowing how far a listener progressed

Once stages are separated, logs and metrics must reflect **the true confirmation point**. A log saying "listener succeeded" does not mean an email reached the customer.

| Milestone | Signal needed | Interpretation |
|---|---|---|
| Publisher emits event | `eventType`, `eventId`, source module | Event created; not yet guaranteed committed |
| Publication committed and ready | Registry publication status | Fact persisted for the listener |
| Listener starts | Listener ID, event ID, trace/correlation ID | Infrastructure started the adapter |
| Service schedules job | `jobId`, notification type, permitted business key | Scheduling step succeeded |
| Listener publication completes | Registry completion marker | Adapter step no longer needs resubmission per contract |
| Delivery worker sends | Provider request ID, delivery status | Independent email-sending pipeline |
| Publication/job fails | Error code, attempt count, backlog age | Needs triage and recovery |

### 19.1. Do not leak sensitive data in logs

Never log entire records/events if they can hold personal data. Even if `OrderPlaced` only holds IDs, those IDs can still link to customers. Prefer allowlisting safe fields and controlling log access. Never put access tokens, full emails, card numbers, or external payloads into exception messages.

Logging inside the listener adapter:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    log.debug("schedule-confirmation eventId={}", event.eventId());

    confirmations.schedule(new ScheduleConfirmation(
            event.orderId(), event.eventId()
    ));
}
```

If adding error logging, never catch and swallow exceptions. With async processing, trace context propagation across threads may require explicit configuration; never assume MDC automatically carries across every executor.

### 19.2. Tracking backlogs by business meaning

There can be **two independent backlogs**: publications that have not yet scheduled a job, and scheduled jobs that have not yet sent emails. Looking only at the registry can falsely show "all publications completed" while the delivery worker has been failing for two days.

Useful metrics:

- Incomplete publications per listener; oldest record age.
- Adapter failure and resubmission rates.
- Count of `PENDING`/`FAILED` jobs; job age.
- Latency from `OrderPlaced` to `JOB_SCHEDULED` and to `EMAIL_ACCEPTED`.
- Provider errors grouped by root cause instead of collapsing all failures into one bucket.
- Duplicate business keys blocked, to spot abnormal retry storms.

Set alerts against each stage's SLA rather than only total event counts.

## 20. Checklist for refactoring an overloaded listener

Follow these steps when bringing a bloated listener into a maintainable design:

1. **Identify the fact:** What does the incoming event assert happened? Never turn `OrderPlaced` into a "send email" command.
2. **Tag responsibilities:** Which lines are adapter glue, business rules, persistence, integration, and logging?
3. **Identify owners:** Which module/domain owns each rule? Is another module's internal repository being accessed?
4. **Define the use-case contract:** The service accepts a business-named command carrying the minimum needed data.
5. **Move logic and fix invariants:** Move business rules into service/domain; add required unique constraints and idempotency.
6. **Pick the completion point:** Does the listener finish when the job is scheduled or when the side effect finishes?
7. **Define transactions:** Test commit/rollback and propagation between listener and service.
8. **Keep failures recoverable:** Propagate recoverable exceptions; never swallow failures because "the event was already published".
9. **Separate tests:** Listener mapping tests, service business tests, and integration commit/retry/replay tests.
10. **Add observability:** Track both publication backlogs and side-effect backlogs.
11. **Simplify in review:** Avoid meaningless wrappers or events with no business meaning.

### Before/after recognition table

| Before refactoring | Desired after refactoring |
|---|---|
| Listener imports repositories from orders | Listener imports only public `OrderPlaced` |
| Listener decides consent/templates | `ConfirmationService`/`Policy` decides |
| Listener calls SMTP and saves job in one long block | Service/adapter have clean data and side-effect boundaries |
| Check exists then insert | Atomic insert-if-absent and business uniqueness |
| Catch all exceptions and log | Recoverable errors propagate; intentional business skips |
| Listener tests require full DB/email stack | Listener unit test mocks only the service |
| "Event complete" misread as "email delivered" | Completion point and delivery status defined separately |

## 21. Practice exercises

### Exercise 1 — Splitting a multi-responsibility listener

Given an assumed listener:

```java
@ApplicationModuleListener
void on(PaymentCaptured event) {
    var invoice = invoiceRepository.findByPaymentId(event.paymentId());
    var email = customerRepository.findEmail(invoice.customerId());
    if (!invoice.sent()) {
        var pdf = pdfRenderer.render(invoice);
        mailClient.send(email, pdf);
        invoice.markSent();
        invoiceRepository.save(invoice);
    }
}
```

Classify the **event adapter**, **invoice business rules**, **PDF rendering**, **email delivery**, and **data ownership** parts. Propose a thin listener calling `IssueInvoiceAfterPayment` or `ScheduleInvoiceDelivery`, and determine when using public APIs of the payment/customer modules is appropriate.

Specifically explain why checking `!invoice.sent()` is insufficient against duplicate sending if the process crashes after the mail provider accepts the email.

### Exercise 2 — Comparing two completion points

A team has two options:

**A.** The listener calls the SMS-sending service directly and completes after the provider API returns success.

**B.** The listener calls a service persisting a durable SMS job; a worker sends the SMS later.

Create a comparison table covering: listener latency, registry backlog, job backlog, restart/recovery, idempotency, and SLA. When may the listener report completion? In which scenario does duplicate SMS risk still remain?

### Exercise 3 — Designing a layered test suite

For `OrderNotificationListener` and `ConfirmationService` in this lesson, plan at least six tests:

- Mapping the event to a command.
- Service errors propagated by the listener.
- Service creates a job once per business key.
- Service creates no job when policy validly declines.
- Publisher rollback produces no post-commit side effects.
- Replaying a publication after failure leaves only one notification job.

Mark which tests are unit tests and which must run with a real database/Spring context.

### Exercise 4 — Reviewing module boundaries

An implementation separated the listener from the service, yet `ConfirmationService` injects `com.example.shop.orders.internal.OrderRepository` to fetch an email. Explain why the design still violates Spring Modulith boundaries. Propose a minimal event payload, a purpose-built public read API, or a notification job with a controlled snapshot—without passing unnecessary sensitive data.

## 22. Key takeaways

**Separating listeners from services** means separating **application event reception mechanics** from **business decisions and processing**. The listener receives `OrderPlaced`, delegates to a use case in the notifications module, and lets the service/domain enforce invariants, transactions, and idempotency. Publishers only emit facts without knowing which listeners react.

In Spring Modulith, `@ApplicationModuleListener` expresses cross-module post-commit handling, yet it does not replace failure design: publishers can commit while listeners fail, publications can be replayed, and external side effects are not automatically exactly-once. Clearly defining the **completion point**, propagating recoverable exceptions, configuring an appropriate registry/retry strategy, enforcing deduplication, and testing both individual layers and real transactions keeps the system decoupled **while remaining reliable and maintainable**.

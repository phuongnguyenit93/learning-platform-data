# Producer and Consumer

In **Spring Modulith**, an application can be divided into multiple business modules running together inside a single Spring Boot process. Modules need to coordinate while protecting their boundaries: a payment-processing module should not have to directly call every module that sends notifications, awards loyalty points, issues invoices, or updates reports. **Application events** allow a module to announce that something has happened; receiving modules decide on their own how to react.

This lesson belongs to the **Application Events Overview** chapter and focuses on two core roles in **SPRING_MODULITH_APPLICATION_EVENTS**: the **producer** (event publisher) and the **consumer** (event handler). Through an order-payment scenario, we will practice publishing, registering listeners, choosing post-commit execution timing, identifying risks of lost or duplicate work, using the event publication registry, testing, and observing event flows.

## 1. Who Are the Producer and Consumer?

Suppose an e-commerce system has **orders**, **notifications**, **loyalty**, and **analytics** modules. When an order is confirmed as paid, follow-up actions may include sending a notification, awarding loyalty points, and updating revenue reports.

| Component | Role | What does it own? | What does it not need to know? |
| --- | --- | --- | --- |
| **Producer** | Emits an event from a business state change it controls | Rules for creating the event, publishing timing, event contract in its module API | The list of listeners and how each listener executes |
| **Event** | Carries information about a fact that occurred | Name, semantics, identifiers, and required data | Detailed consumer operations |
| **Consumer** | Listens for an event type of interest and executes its reaction | Processing conditions, its own transaction, deduplication, errors, and retries | Internal producer details such as repositories, entities, or service implementations |
| **Event infrastructure** | Dispatches events to listeners and, when configured, tracks publications | Listener invocation mechanism, registry, processing status tracking | Individual module business rules |

In this example:

- **orders is the producer** of the **OrderPaid** event after recording a valid payment status.
- **notifications is a consumer** that creates a payment-confirmation notification request.
- **loyalty is a consumer** that records reward points.
- **analytics is a consumer** that updates reporting data.

~~~mermaid
flowchart LR
    Client["Client application"] --> Orders["orders<br/>Producer"]
    Orders --> Event(("OrderPaid"))
    Event --> Notifications["notifications<br/>Consumer"]
    Event --> Loyalty["loyalty<br/>Consumer"]
    Event --> Analytics["analytics<br/>Consumer"]
~~~

The diagram illustrates **one producer, multiple consumers**. This is the *publish/subscribe* style: every matching listener can receive the same event. It is not a competing-consumer queue where multiple workers race for a message so only one processes it. If there are three listeners for **OrderPaid**, the system runs three separate reactions, each needing its own tracking and duplicate protection.

### Difference from calling services directly

When calling directly, the producer must explicitly name target services:

~~~java
// Illustrates direct coupling, not a recommended pattern
orderRepository.save(order);
notificationService.notifyPayment(order);
loyaltyService.addPoints(order);
analyticsService.recordRevenue(order);
~~~

Every new feature may force edits to the **orders** module. When publishing an event, the **orders** module only announces what happened:

~~~java
orderRepository.save(order);
events.publishEvent(new OrderPaid(/* event payload */));
~~~

Later, a **fraud-monitoring** module can add a listener without requiring **orders** to call another service. Even so, consumers still depend on the **OrderPaid contract**: the event's structure and meaning constitute an API that must be managed carefully.

## 2. Event Contract: What Do Producer and Consumer Agree On?

Name an event after a **business occurrence that has already happened**, usually in the past tense: **OrderPaid**, **PaymentCaptured**, **ShipmentDispatched**. The name must reflect the exact business milestone.

**OrderPaid** is only appropriate once the order is confirmed paid according to system rules. If a payment request has just been received and not yet accepted by the payment provider, the event should reflect the real state—such as **PaymentRequested**—rather than emitting **OrderPaid** prematurely.

A reasonably stable contract:

~~~java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        BigDecimal paidAmount,
        String currency,
        Instant occurredAt
) {}
~~~

This is **illustrative code**, with **OrderPaid** placed in the public API package of the **orders** module. Because a Java **record** is immutable at the field-reference level, it fits well for transporting event data; however, if any field references a mutable object, you must protect the payload's deep immutability yourself.

| Field | Meaning | Why do consumers need it? |
| --- | --- | --- |
| **eventId** | Unique ID of a single event occurrence | Logging, correlation, and deduplication |
| **orderId** | ID of the order | Relate the event to an order; can be used to read public APIs or projection data |
| **customerId** | Customer ID | Identify the target for notifications or loyalty points |
| **paidAmount** | Amount recorded for this payment | Reactions needing a snapshot of the amount at publish time |
| **currency** | Currency code of the amount | Prevent misinterpretation in multi-currency systems |
| **occurredAt** | Timestamp when the producer created the event info | Measure latency and aid tracing; not a guarantee of strict ordering |

Never pass managed JPA entities, lazy proxies, Spring services, or an order's entire object graph. A consumer only needs IDs and a small set of meaningful snapshot fields. Data changing after the event occurred should not alter the historical meaning of an already-published event.

**The contract includes semantics, not just Java fields.** The producer must clarify: when the event is emitted, whether it can be re-emitted, what point in time the amount reflects, whether one order can have multiple **OrderPaid** events, and what consumers must do when receiving the same **eventId** again.

### How does an event differ from a command?

- **Command: SendPaymentEmail** directs a request at a specific behavior in notifications.
- **Event: OrderPaid** announces that payment processing reached a milestone. Notifications can send an email; loyalty can award points; analytics can update reports.

If a producer publishes an event disguised as a command to dictate each step inside a consumer, business coupling remains. Name events after **the fact the producer owns**, while leaving reactions to consumers.

## 3. Producer: Record the Business Action and Publish the Event

A producer in Spring uses **ApplicationEventPublisher**. In Spring Modulith, this application event mechanism forms the foundation for cross-module communication.

~~~java
package com.example.shop.orders;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaymentService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderPaymentService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void recordVerifiedPayment(
            UUID orderId,
            VerifiedPayment payment
    ) {
        Order order = orders.findById(orderId).orElseThrow();

        // Illustrative business method: returns true when state
        // actually transitions to PAID, false if the same transaction was already recorded.
        boolean transitioned = order.markPaidIfNew(payment.reference());
        if (!transitioned) {
            return;
        }

        events.publishEvent(new OrderPaid(
                UUID.randomUUID(),
                order.getId(),
                order.getCustomerId(),
                payment.amount(),
                payment.currency(),
                clock.instant()
        ));
    }
}
~~~

**The Order, OrderRepository, and VerifiedPayment classes are illustrative domain types** to be implemented inside the **orders** module. This snippet assumes the payment receipt was verified before calling the method; it does not execute an external payment. With JPA, changes to managed entities are flushed when the transaction commits; with other repository types, an explicit save call may be required.

A producer should do four things:

1. **Validate business preconditions:** a valid payment result was received, the order exists, and the transition is permitted.
2. **Update source state** transactionally: transition the order to **PAID** once in a controlled manner.
3. **Construct an event with accurate semantics:** only when a transition occurred; generate a fresh **eventId** for the new transition.
4. **Publish inside the same business transaction** when you want a durable registry to tie publications to the source state commit.

**Calling publishEvent does not mean consumers have already processed the event.** With plain listeners, handling can occur right in the publishing thread; with post-commit listeners, processing only occurs after the transaction succeeds. The producer must not infer "email sent" or "points awarded" merely because **publishEvent(...)** returned.

If payment processing must prevent duplicate recordings from webhooks, the **orders** module needs its own idempotency for webhooks or payment references. **eventId** helps consumers handle redelivery of an event, whereas payment reference prevents the producer from emitting a brand-new business event for the same repeated payment transaction.

## 4. Consumer: Register Listeners and Own Reactions

In the **loyalty** module, a consumer can listen for **OrderPaid** and create a loyalty-points record.

~~~java
package com.example.shop.loyalty;

import com.example.shop.orders.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class AwardPointsOnOrderPaid {

    private final LoyaltyLedger ledger;

    AwardPointsOnOrderPaid(LoyaltyLedger ledger) {
        this.ledger = ledger;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        ledger.awardOnce(
                event.eventId(),
                event.orderId(),
                event.customerId(),
                event.paidAmount(),
                event.currency()
        );
    }
}
~~~

**LoyaltyLedger.awardOnce(...)** is an illustrative business API of the **loyalty** module, not an API provided by Spring Modulith. It should check and insert the points record within the same transaction and rely on a **unique constraint** so the same event cannot create two point entries on redelivery.

The **notifications** module can implement another consumer:

~~~java
package com.example.shop.notifications;

import com.example.shop.orders.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class NotifyOnOrderPaid {

    private final NotificationRequests requests;

    NotifyOnOrderPaid(NotificationRequests requests) {
        this.requests = requests;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        requests.enqueueOnce(
                event.eventId(),
                event.customerId(),
                event.orderId()
        );
    }
}
~~~

Here, **NotificationRequests.enqueueOnce(...)** represents writing a notification request into notifications's own storage. An email worker can process that request later with provider-appropriate retry/idempotency handling. Persisting the request to a database manages transactions more cleanly than calling an external email provider directly and treating it as an irrevocable side effect.

The consumer is responsible for deciding:

- Should it react to the event at all? For example, skip sending an email if the user disabled that notification category.
- Does it need additional data? If so, prefer a public API or a consumer-owned projection rather than reading the producer's internal repository.
- What constitutes success? Completing the points entry, saving the send request, or receiving confirmation from an external service?
- When an error occurs, how can the consumer retry, handle duplicates, or compensate?

A listener should stay a thin coordinator, delegating work to services in its own module. This makes business rules testable independently of event delivery infrastructure.

## 5. Choosing a Listener by Timing and Transaction

Spring provides multiple ways to receive the same event type. Choosing the right listener type matters because producers can execute inside transactions.

| Listener | Typical behavior | Key implication |
| --- | --- | --- |
| **@EventListener** | Synchronous at publish time by default, possibly before commit | Consumer runs close to the producer call path; exceptions can propagate back and roll back the transaction |
| **@TransactionalEventListener(phase = AFTER_COMMIT)** | Invoked only when the publishing transaction commits successfully | Avoids reacting to rolled-back source transactions; this annotation alone does not create a new thread or transaction |
| **@ApplicationModuleListener** | Spring Modulith annotation combining transactional event listener, async execution, and a new transaction | Convenient for independent module reactions after commit |

**@ApplicationModuleListener** is a common choice when notifications or loyalty process **OrderPaid** without slowing down the producer's main path. In configuration semantics, this annotation combines the characteristics of **@Async**, **@TransactionalEventListener**, and **@Transactional** with **REQUIRES_NEW** propagation. The consumer needs its own transaction because source data has already committed; a consumer failure cannot roll back the completed payment.

### Timeline with two post-commit listeners

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as orders / Producer
    participant DB as Database
    participant Events as Event infrastructure
    participant Loyalty as loyalty / Consumer
    participant Notify as notifications / Consumer
    Client->>Orders: recordVerifiedPayment(...)
    Orders->>DB: Write PAID in T1
    Orders->>Events: publishEvent(OrderPaid)
    Events->>DB: Record publication in T1 (if registry configured)
    Orders->>DB: Commit T1
    Orders-->>Client: Return business result
    par Post-commit consumers receiving event
        Events-->>Loyalty: on(OrderPaid)
        Loyalty->>DB: awardOnce(...) in T2
    and
        Events-->>Notify: on(OrderPaid)
        Notify->>DB: enqueueOnce(...) in T3
    end
    Events->>DB: Complete publications successfully
~~~

This diagram is a conceptual model and **does not guarantee** listeners always start after the HTTP response is returned. Post-commit tasks may begin very quickly. **T2** and **T3** are independent transactions, and the system must not assume the two consumers complete in a fixed order.

By default, listeners using **@TransactionalEventListener** do not execute when an event is published outside a transaction, unless **fallbackExecution** is explicitly enabled. Producers must therefore adhere to a consistent transaction policy so events are not silently "lost" due to an unexpected non-transactional call path.

### Fan-out does not mean guaranteed ordering

A single **publishEvent(OrderPaid)** call can trigger multiple listeners, but:

- There is no guarantee all listeners succeed simultaneously.
- A failing consumer does not undo already-committed source state.
- Asynchronously executing consumers can finish in varying orders.
- If **OrderPaid** and **OrderRefunded** occur close together, consumers must account for out-of-order delivery or completion.

When ordering is a business invariant, model explicit version numbers, workflow states, or an orchestration process. Never rely on thread speed or accidental listener ordering.

## 6. Event Publication Registry and the Failing Consumer Problem

**Asynchronous execution does not create reliability on its own.** Suppose the **orders** transaction commits, but the server stops before loyalty updates points. If the event existed only in memory, the restarted process cannot reliably know work remains unfinished.

Spring Modulith provides the **Event Publication Registry** to track publications for supported transactional event listeners. When integrated with a durable storage backend, the registry records the delivery intent per listener inside the publishing transaction. When a listener succeeds, its corresponding publication is marked complete. If incomplete, publications can be queried and resubmitted according to a recovery policy.

| Scenario | Meaning for producer/consumer | Required solution |
| --- | --- | --- |
| Producer transaction rolls back | No post-commit reaction should occur for unsaved state | Transactional listener and publication written in the source transaction |
| Producer commits, JVM stops before consumer runs | Post-commit work risks getting lost | Durable publication repository and resubmission mechanism |
| Consumer throws an exception | Reaction did not complete | Leave publication incomplete, log error, perform controlled retries |
| Consumer applies effect but crashes before marking complete | Same event may be redelivered | Idempotency in consumer |
| Consumer fails permanently due to invalid data | Infinite retries will not fix the issue | Error classification, alerting, data/operational remediation |
| One consumer succeeds, another fails | Only one reaction branch remains incomplete | Track status per publication/listener; do not treat all as one atomic step |

A durable registry requires **configuring an appropriate publication storage module**, such as JDBC or JPA integration depending on your Spring Modulith version and database. You must also verify the mechanism for replaying incomplete publications; using a listener annotation **does not mean** infinite retries or an automatic durable broker are enabled.

This mechanism aligns with delivery guarantees that allow **redelivery**. Consumers must expect the same event to be processed more than once. **Exactly-once side effects across multiple systems** cannot be inferred from the registry alone.

## 7. Idempotency: How to Prevent Duplicate Processing?

Suppose the loyalty consumer executes:

~~~java
// Unsafe if the event is redelivered
balance.setPoints(balance.getPoints() + 10);
~~~

If the event is delivered twice, the customer receives 20 points. Even if the listener only ran once in simple tests, restarts and retries can produce different behavior.

One implementation approach is designing a **ledger** with a unique key for processed events:

~~~sql
CREATE TABLE loyalty_awards (
    id BIGINT PRIMARY KEY,
    source_event_id VARCHAR(36) NOT NULL,
    customer_id VARCHAR(36) NOT NULL,
    points INTEGER NOT NULL,
    CONSTRAINT uq_loyalty_awards_event UNIQUE (source_event_id)
);
~~~

Inside the same consumer transaction, attempt to insert the ledger row for **source_event_id** before updating the point balance. If that record already exists, return as already processed instead of adding points again. Use a database **unique constraint** to prevent race conditions when two workers receive the same event concurrently; doing **SELECT first then INSERT** alone is not safe under concurrency.

If multiple ledger types process the same event, the key can be the pair **(consumer_name, event_id)**. Choose the key based on *how many times a given business effect is allowed to occur*. Sometimes idempotency by **paymentReference** or **orderId + transition** is the right choice, especially if a producer accidentally emits **two different eventIds** for the same source action.

For sending emails or calling external APIs, account for the case where "the external party executed the action, but the consumer crashed before recording completion." Use an idempotency key if the provider supports it, or record send requests and delivery statuses separately while explicitly recognizing deduplication limits. An application database cannot automatically roll back an email that has already been sent.

## 8. Protecting Module Boundaries and Managing Contracts

Consider this illustrative module structure:

~~~text
com.example.shop
├── orders
│   ├── OrderPaid.java
│   ├── OrderPaymentService.java
│   └── internal
│       └── OrderRepositoryImpl.java
├── loyalty
│   ├── AwardPointsOnOrderPaid.java
│   └── internal
│       └── LoyaltyLedgerImpl.java
└── notifications
    ├── NotifyOnOrderPaid.java
    └── internal
        └── NotificationRequestsImpl.java
~~~

In this example, **OrderPaid** lives in the public root package of **orders**, so **loyalty** and **notifications** are permitted to reference it. If the contract is placed in a dedicated subpackage, expose that subpackage appropriately via Spring Modulith's **named interface** mechanism when needed. Consumers must not import classes from **orders.internal**.

~~~mermaid
flowchart LR
    OrdersAPI["orders public API<br/>OrderPaid"]
    OrdersPrivate["orders.internal<br/>Entity, Repository"]
    Loyalty["loyalty"]
    Notify["notifications"]
    Loyalty --> OrdersAPI
    Notify --> OrdersAPI
    OrdersPrivate -. "not public" .- Loyalty
    OrdersPrivate -. "not public" .- Notify
~~~

Principles for keeping contracts stable:

1. **Expose intentionally:** restrict which types other modules can reference; use module structure verification tests to catch forbidden dependencies.
2. **Add fields carefully:** with a Java record, adding a component changes the constructor and can break consumers upon recompilation; evaluate compatibility when bumping versions.
3. **Do not silently change semantics:** changing **OrderPaid** from "funds captured" to "capture requested" is a severe breaking business change even if field types remain identical.
4. **Distinguish domain events from integration events:** Spring Modulith application events operate within the same application; sending across processes or services typically requires an adapter, outbox/broker, and cross-system contracts.
5. **Define contract ownership:** the producer controls the event's name and meaning; each consumer controls what it does upon receipt.

Events do not force all modules to depend on one bloated **shared** package containing every entity. It is usually cleaner for events to belong to the **publishing module's public API**, while dispatch infrastructure lets consumers subscribe to react.

## 9. Testing Producers and Consumers by Responsibility

There are three distinct questions: does the producer emit the right event, does the consumer handle it properly, and does coordination across transactions/registry actually work?

| Test | Input | What to verify |
| --- | --- | --- |
| **Producer - business transition** | Valid payment transitions state to PAID | Emits exactly one **OrderPaid** with matching data and one eventId for the transition |
| **Producer - duplicate input** | Duplicate webhook/payment reference already handled | Does not produce an invalid new state transition or new business event |
| **Producer - rollback** | Error occurs before commit | Post-commit listeners are not invoked; publication is not committed |
| **Consumer - rule** | Valid **OrderPaid** event | Creates ledger/notification request per module rules |
| **Consumer - duplicate** | Same **eventId** delivered twice, including concurrently | Only one valid effect; database unique key protects integrity |
| **Integration - after commit** | Producer transaction commits | Post-commit listeners run within appropriate transaction scope |
| **Integration - failure/recovery** | Listener fails after commit and is redelivered | Incomplete publication is recovered; consumer completes without duplicating effects |
| **Structure** | Scan module structure | Consumers only depend on permitted public APIs |

Spring Modulith supports **@ApplicationModuleTest** along with utilities for observing published events such as **PublishedEvents** or **Scenario** tests. Structural boundary checks can be written as:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This snippet assumes **ShopApplication** is the root-package application class and Spring Modulith Test/Core dependencies are configured accordingly.

When testing post-commit listeners, let the test transaction **actually commit**. A test method that rolls back by default at the end can prevent **@TransactionalEventListener** from ever running. For async listeners, use bounded conditional waiting instead of fixed **Thread.sleep**. For the registry, mocking the publisher alone cannot prove publication records were persisted and recovered across restarts; include integration tests using a real storage backend or equivalent.

## 10. System Observability: From One Event to Every Consumer

When an order is paid but loyalty points have not appeared, you must be able to answer: did the producer publish the event, did the transaction commit, was the publication recorded, which listeners received it, which listener failed, and did the side effect complete?

Minimum recommended telemetry:

| Observed data | Purpose |
| --- | --- |
| **eventId** and **eventType** | Correlate logs from producer across every consumer |
| **orderId** or business correlation ID | Look up by specific business transaction |
| **listener/module** | Know which reaction branch is pending or failing |
| **occurredAt**, start/completion timestamps | Measure latency from publish to completion |
| **publication status**, incomplete publication count | Detect backlogged post-commit work |
| **retry count**, error type, oldest publication age | Alert and prioritize remediation |
| **duplicate suppressed** | Track redelivered events blocked by idempotency |

Avoid logging full event payloads if they contain personal data or sensitive payment details. Combine correlation IDs, tracing, and metrics for latency, failures, retry counts, and open publication age. To support operations, maintain a runbook to locate incomplete publications, resolve the root cause, and trigger controlled resubmission; never mark items "completed" just to silence alerts.

## 11. When Should a Producer Use Events vs. Direct Calls?

Events are a good way to reduce coupling when consumers represent **independent reactions** that are allowed to finish later than the source operation. However, many cases still call for synchronous coordination:

| Requirement | Appropriate design direction |
| --- | --- |
| Send notifications or update reports after an order is paid | Publish **OrderPaid**; consumers process post-commit |
| Must reserve stock successfully before confirming an order | Synchronous inventory check/reservation or coordinated state workflow with compensation |
| User needs shipping fee in the current response | Synchronous API/query with an explicit contract |
| Want to add a new reaction without editing source module logic | Add a new listener for an existing semantically fitting event |
| Must deliver messages to another microservice | Integration event and appropriate broker/outbox mechanism |
| Multiple steps must run in strict business order | Workflow/process manager, intermediate states, and per-milestone events |

A good producer is not one that emits as many events as possible. It publishes **events with clear semantics tied to valid state**. A good consumer is not the fastest one, but one with **correct outcomes, safe retryability, and clear observability**.

## 12. Hands-On Exercise

A ticketing application has **reservations**, **payments**, **tickets**, **notifications**, and **analytics** modules. When payment succeeds, the system must issue a ticket, send an email, and update reports.

Work through these steps in order:

1. Pick the right producer for the **PaymentCompleted** event. Describe the condition guaranteeing payment was genuinely recorded.
2. Design a **PaymentCompleted record** containing **eventId**, **reservationId**, **paymentId**, **occurredAt**, and only truly necessary fields.
3. Implement a producer using **ApplicationEventPublisher** inside the transaction updating payment status; avoid publishing a new event when receiving the same webhook again.
4. Implement two consumers in the **tickets** and **analytics** modules using **@ApplicationModuleListener**. Each consumer accesses only the public event contract and data owned by its own module.
5. Define a unique key so duplicate tickets are never issued even if the listener receives the same event twice.
6. Simulate a producer transaction rollback, a tickets listener failure after commit, and a restart while incomplete publications remain. Verify the difference between "producer committed" and "all consumers completed."
7. Record metrics for pending publications, latency, and retries; explain how to trace a payment when someone reports "paid, but no ticket received yet."

**Scenario to reason through:** tickets creates the ticket successfully, but the application crashes right before the registry marks the publication complete. When the system recovers, the event may be redelivered. If the consumer enforces a unique key on **paymentId** (or an equivalent business key pair) and handles transactions properly, the ticket will not be duplicated. If you relied only on assuming the listener "runs once," this bug would surface in production even though all happy-path tests passed.

### Self-Check Questions

**1. Does a producer know for sure which consumers have finished right after calling publishEvent?** No. It merely announces the event; whether consumers run immediately or post-commit, synchronously or asynchronously, and how they turn out belongs to the listener mechanism and receiving modules.

**2. When two consumers listen to the same event, does only one of them run?** No. With Spring application events, multiple matching listeners can receive the same event. Each listener has its own responsibility and can have its own publication state when tracked by the registry.

**3. Does the registry guarantee exactly-once email delivery?** No. The registry helps track incomplete publications and recover delivery when configured properly; external side effects can still repeat, so consumers need idempotency and coordination with the service provider.

**4. Should a consumer import the producer's internal JPA entities for convenience?** No. Consumers should rely on the public event contract and intentional public APIs of the producer. That preserves each module's data ownership and independent domain model.

## Key Takeaways

The **producer** owns the business fact and announces events via **ApplicationEventPublisher**; **consumers** register listeners to react within their own module boundaries. In Spring Modulith, **@ApplicationModuleListener** helps consumers process events post-commit, asynchronously, and in separate transactions. For reliable event delivery, combine a storage-configured **Event Publication Registry**, retry/resubmission mechanisms, deduplication, rollback/recovery tests, and observability. Keeping event contracts public, compact, and semantically stable is how both sides communicate without breaking module boundaries.

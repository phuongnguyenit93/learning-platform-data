# Inter-Module Events

In a **Spring Modulith** application, business modules may run within the same Spring Boot process yet still need a communication mechanism that avoids making one module directly depend on all the services, repositories, and data models of another module. **Inter-module application events** are a fitting mechanism when a source module has established a business fact and multiple other modules need to react independently to that fact.

This lesson belongs to the **Internal and Integration Events** chapter of the **SPRING_MODULITH_APPLICATION_EVENTS** learning module. Its focus is how to use `ApplicationEventPublisher`, Spring Modulith listeners, post-commit processing, and the Event Publication Registry to organize reliable internal communication; while also clearly drawing the line between **application-internal events** and **integration events** that must cross process, broker, or network boundaries. The lesson also covers retries, idempotency, testing, and observing event delivery.

Learning goal: after this lesson, you will be able to design an event flow from the `orders` module to `loyalty`, `notifications`, and `reporting`; explain who owns the contract, what happens when a listener fails after commit, and when to add an external integration mechanism instead of relying solely on Spring application events.

## 1. Why Do We Need Inter-Module Events?

Suppose the `orders` module handles payment processing. After an order transitions to `PAID`, the system wants to award loyalty points, send a notification, and update reporting. A common implementation calls each service sequentially:

~~~java
// Illustrative example of direct coupling, not a recommended design.
@Transactional
public void confirmPayment(UUID orderId) {
    Order order = orderRepository.markPaid(orderId);

    loyaltyService.addPoints(order);
    notificationService.sendPaymentEmail(order);
    reportingService.recordRevenue(order);
}
~~~

This snippet has several drawbacks:

1. **The source module knows every receiving module**: `orders` must import `loyalty`, `notifications`, and `reporting` and know the invocation order for each service.
2. **Widening blast radius of change**: adding a new reaction such as fraud checks may force edits to `orders`, even though payment confirmation logic has not changed.
3. **Side-effect risks inside the transaction**: an email already sent cannot roll back if the `orders` database transaction fails.
4. **Error propagation**: a slow notification service or one throwing an exception can slow down or break the payment path.
5. **Eroding data boundaries**: for convenience when calling one another, modules may start using each other's internal entities or repositories.

If sending email, awarding points, and updating reports are purely **reactions occurring after payment has been established**, `orders` can publish a meaningful event: `OrderPaid`. Each receiving module registers its own listener and handles its own responsibility.

~~~mermaid
flowchart LR
    Client["Payment confirmation request"] --> Orders["orders<br/>Payment business logic"]
    Orders --> Event(("OrderPaid"))
    Event --> Loyalty["loyalty<br/>Award points"]
    Event --> Notifications["notifications<br/>Create notification"]
    Event --> Reporting["reporting<br/>Update reports"]
~~~

In this diagram, **`orders` does not orchestrate individual consumers**. It simply owns and publishes the `OrderPaid` fact. `loyalty`, `notifications`, and `reporting` subscribe to react according to their business needs and manage their own failures.

Events do not eliminate all dependencies. Consumers still depend on the **`OrderPaid` contract**, including its name, fields, and meaning. The goal is to make dependencies directional and scoped, reducing the number of places that must change when adding or removing a reaction.

## 2. Concepts: Internal Events, Integration Events, and Messages

To avoid choosing the wrong infrastructure, first distinguish **communication boundaries**.

| Attribute | Inter-module application event | Cross-system integration event |
| --- | --- | --- |
| **Primary scope** | Modules within the same Spring Boot application | Different applications, services, processes, or organizations |
| **Contract** | Java type exposed in the module API, e.g., `OrderPaid` | Stable wire communication schema, e.g., JSON/Avro/Protobuf |
| **Transport** | Spring application event multicaster and listeners | Broker, event bus, HTTP/webhook, or another integration channel |
| **Transaction boundary** | Producer and registry can share the same database transaction; post-commit listeners have separate transactions | A single local database transaction cannot guarantee both the broker and all external systems commit |
| **Redelivery** | Configured registry and resubmission of incomplete publications | Retries, acknowledgements, offsets, outbox/inbox, dead-letter handling depending on technology |
| **Payload evolution** | Can use sufficiently expressive Java types within the same application | Requires careful schema versioning, compatibility, and preventing internal leaks |
| **Operational overhead** | Usually less infrastructure, though listener errors still require monitoring | Adds broker/network, schema governance, security, and cross-process retries |

**"Event" expresses a fact; "message" expresses a unit being transported.** An `OrderPaid` fact may produce an internal application event and subsequently a separate integration message sent to a broker. The two representations do not necessarily share the same structure or lifecycle.

Spring Modulith application events primarily serve communication **within a single application**. Using them does not automatically provision a Kafka topic, a RabbitMQ queue, or an inter-process channel. Conversely, not every internal reaction needs a broker; adding a broker just for two modules in the same JVM to talk usually introduces unnecessary operational overhead.

### Events vs. Commands

An **event** like `OrderPaid` means "the order has been confirmed as paid." A **command** like `SendPaymentEmail` means "please send an email for this order." This distinction matters when designing modules:

- The producer of `OrderPaid` does not decide which module must send email, award points, or record reports.
- Each consumer interprets `OrderPaid` itself and decides its own reaction.
- When a producer sends an "event" whose content instructs `loyalty` to invoke a specific method, the communication is still direct orchestration—just over a different medium.

There is no rule that all commands are bad. If a synchronous step strictly requires an immediate result to make a business decision, calling an explicit API/command may fit better than a post-commit event.

## 3. Sample Scenario and Ownership Across Modules

Consider an illustrative e-commerce application with four modules:

| Module | What data does it own? | Role in the `OrderPaid` flow |
| --- | --- | --- |
| `orders` | Order aggregate, payment status, transition rules | **Producer**, decides when `OrderPaid` is valid |
| `loyalty` | Reward points ledger and accrual policies | **Consumer**, awards points when payment is accepted |
| `notifications` | Notification requests, templates, delivery status | **Consumer**, prepares/sends notifications |
| `reporting` | Projections and revenue metrics | **Consumer**, updates statistics |

A package structure following Spring Modulith conventions could look like:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderPaid.java
│   └── internal
│       ├── OrderPaymentService.java
│       └── OrderRepository.java
├── loyalty
│   └── internal
│       ├── LoyaltyOnOrderPaid.java
│       └── LoyaltyLedger.java
├── notifications
│   └── internal
│       ├── NotifyOnOrderPaid.java
│       └── NotificationRequests.java
└── reporting
    └── internal
        └── RevenueOnOrderPaid.java
~~~

`orders` owns **the contract** because it owns the business fact. Consumers are permitted to use the public contract, but should not import `orders.internal.OrderRepository`, JPA entities, or service implementations of `orders`.

With default module detection, subpackages are typically internal unless exposed. To allow consumers to import `orders.events.OrderPaid`, declare a **named interface** in `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

Then, `loyalty` can declare the allowed dependency in `loyalty/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.example.shop.loyalty;
~~~

These names assume the module has the default identifier `orders`. If module names are customized, the dependency syntax must use the exact name recognized by Spring Modulith. **`@NamedInterface` and `allowedDependencies` are source-code dependency control mechanisms; they do not dictate how events are dispatched or stored**.

## 4. Designing the `OrderPaid` Contract for Internal Communication

An event should represent a **milestone that occurred**, with a small payload, clear meaning, and sufficient information for consumers. Choose fields based on consumer responsibilities while keeping the source module free to evolve its internal model.

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

/**
 * Order has been accepted by orders to transition to PAID.
 * Post-commit reactions run only when the source transaction succeeds.
 */
public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        UUID paymentId,
        Instant occurredAt
) {}
~~~

Each field plays a distinct role:

| Field | Meaning | When is it useful? |
| --- | --- | --- |
| `eventId` | ID of a single event occurrence | Correlation, logging, idempotency when the event is redelivered |
| `orderId` | Order aggregate ID | Linking reports/notifications to the order |
| `customerId` | Customer ID | Identifying the recipient or loyalty ledger |
| `paymentId` | Verified payment transaction ID | Preventing the producer from creating multiple transitions for the same payment; business reconciliation |
| `occurredAt` | Timestamp when the producer recorded the transition and created the event per contract | Measuring latency, historical analysis |

`occurredAt` is **not automatically the database commit timestamp**, and even less the timestamp when consumers finished processing. Avoid using `LocalDateTime.now()` across machines with ambiguous timezones; use `Instant` for absolute timestamps and an injectable `Clock` for testability.

Things that should not go into an event:

- JPA entities with lazy relations, a persistence context, or internal object graphs;
- Spring beans, repositories, services, database connections;
- Sensitive payment details or customer data beyond what consumers need;
- "Just in case" fields that turn the contract into a full copy of the aggregate.

If `reporting` needs the revenue figure at payment time, you can add a clearly defined `paidAmount` and `currency` snapshot instead of letting reporting query `orders`' internal entities directly. If a consumer needs current state, consider an exposed public query API or a consumer-owned projection.

### The Producer Owns the Contract; the Consumer Owns the Reaction

`orders` decides that `OrderPaid` is published only when the order **genuinely** transitions to PAID. Consumer `loyalty` decides how to calculate points and prevent double-crediting. Consumer `notifications` decides whether an email is needed, picks the template, and stores notification status.

Changing the meaning of `OrderPaid` to "payment request sent" while keeping its name and fields unchanged breaks the contract. Create semantically accurate events such as `PaymentRequested` or `PaymentAuthorized` when the business requires distinguishing different milestones.

## 5. Producer Publishing Events with `ApplicationEventPublisher`

The producer typically publishes the event after confirming a valid transition **within the business transaction**. Spring's mechanism handles dispatching to listeners; the producer does not need to import any consumer's service.

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderPaid;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaymentService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderPaymentService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void recordVerifiedPayment(UUID orderId, UUID paymentId) {
        Order order = orders.findById(orderId).orElseThrow();

        // Illustrative domain method: false if payment was already recorded.
        boolean transitioned = order.markPaidIfNew(paymentId);
        if (!transitioned) {
            return;
        }

        orders.save(order);
        publisher.publishEvent(new OrderPaid(
                UUID.randomUUID(),
                order.getId(),
                order.getCustomerId(),
                paymentId,
                clock.instant()
        ));
    }
}
~~~

`Order`, `OrderRepository`, and `markPaidIfNew` are illustrative business types/methods implemented by the project. `recordVerifiedPayment` assumes the payment transaction has already been verified through a trusted source prior to calling; a client-supplied `paymentId` alone does not prove payment occurred.

The **logical order** includes checking preconditions, changing state, and publishing the event within the same transaction. However, **calling `publishEvent` does not itself guarantee the database has committed**, nor does it confirm consumers have processed it. If the transaction rolls back, source data is not persisted; listener behavior depends on the registered listener type.

To ensure the producer does not emit multiple `OrderPaid` events for the same payment, apply idempotency at ingress and on the transition, potentially backed by a unique constraint on the payment reference. If the producer accidentally generates two **different `eventId`s** for the same payment, a consumer deduplicating solely by `eventId` may still apply two separate effects.

## 6. Consumers Registering Reactions in Their Own Modules

A consumer uses the producer's event API without needing to know order creation logic. Example for `loyalty`:

~~~java
package com.example.shop.loyalty.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class LoyaltyOnOrderPaid {

    private final LoyaltyLedger ledger;

    LoyaltyOnOrderPaid(LoyaltyLedger ledger) {
        this.ledger = ledger;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        ledger.grantPointsOnce(
                event.eventId(),
                event.orderId(),
                event.customerId()
        );
    }
}
~~~

`grantPointsOnce` is an illustrative method on `LoyaltyLedger`, **not a Spring Modulith API**. It should be implemented so that redelivering the same event does not create an extra point entry. Using a database unique constraint, writing to the ledger, and updating the point balance within the same transaction is one approach.

The `notifications` consumer might simply record a notification request:

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderPaid;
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

`enqueueOnce` is an illustrative business method. The consumer can persist the send request in its own transaction, after which another task sends the email and records delivery status. This separates **request accepted** from **email provider actually accepted**, which is an external side effect outside the database that cannot be rolled back.

Three listeners interested in the same event type can all receive a single `OrderPaid`; this is a **fan-out** pattern, not a competing-consumer queue where only one listener wins the message. Each consumer has its own responsibility and completion state, so one consumer failing does not mean all reactions must be redone.

## 7. Choosing Delivery Timing: Synchronous or Post-Commit?

This is the technical point that determines whether inter-module events are safe when the source business transaction rolls back.

| Listener | Typical timing | Key implications |
| --- | --- | --- |
| `@EventListener` | Synchronous by default right inside the `publishEvent` call with the standard multicaster | May run before commit; errors can propagate back to the producer |
| `@TransactionalEventListener(phase = AFTER_COMMIT)` | When the event-publishing transaction has committed successfully | Not automatically asynchronous and does not start a new transaction |
| `@ApplicationModuleListener` | Spring Modulith shortcut for post-commit, async, and separate-transaction processing | Fits independent reactions; outcomes may arrive later than the source transaction |

Conceptually, `@ApplicationModuleListener` combines a post-commit transactional event listener, `@Async`, and a new transaction (`REQUIRES_NEW`). When a consumer needs to write data after commit, a separate transaction prevents mistakenly writing against the already-finished resource.

The diagram below depicts post-commit listeners in an application configured with the appropriate mechanism:

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as orders / Producer
    participant DB as Database
    participant Events as Application events
    participant Loyalty as loyalty
    participant Notify as notifications

    Client->>Orders: recordVerifiedPayment(...)
    Orders->>DB: Persist PAID status in T1
    Orders->>Events: publishEvent(OrderPaid)
    Note over Orders,Events: Event is published while T1 is active
    Orders->>DB: Commit T1
    par Consumers react independently
        Events-->>Loyalty: OrderPaid after commit
        Loyalty->>DB: Write ledger in T2
    and
        Events-->>Notify: OrderPaid after commit
        Notify->>DB: Create send request in T3
    end
~~~

The diagram depicts only the **logical relationship between steps**; in practice, listeners may start right after commit and run concurrently with preparing the HTTP response. Do not rely on whether the HTTP response arrives before or after listener callbacks.

### What Happens on Rollback?

Suppose the producer transitions to `PAID`, publishes `OrderPaid`, and then hits a constraint violation at commit. Then:

- The `PAID` data is not committed.
- A synchronous `@EventListener` may **already have executed before the rollback**.
- An `AFTER_COMMIT` listener should not be triggered for a rolled-back transaction.
- If publication recording is configured within the same source transaction, uncommitted publications are also rolled back.

Therefore, emails, point awards, or irreversible side effects should generally execute after the source transaction commits. If a reaction **must** determine the validity of the source transaction, it may require a synchronous call or an explicit state workflow; do not switch to async solely to reduce coupling.

## 8. Event Durability: The Registry and the Post-Commit Gap

`@ApplicationModuleListener` supports post-commit execution, yet **in-JVM asynchronous execution is not inherently durable**. Consider the sequence:

1. `orders` commits successfully; `OrderPaid` is valid.
2. The process stops before `loyalty` receives the event or marks processing complete.
3. After restart, the system must know there is still a pending reaction to execute.

Spring Modulith provides the **Event Publication Registry** to track publications for supported transactional listeners. When a durable publication store is configured and the publisher emits the event inside an appropriate source transaction, publication records can commit atomically alongside the source data. Once a listener succeeds, its corresponding publication is marked completed.

~~~mermaid
flowchart TD
    A["orders updates state in T1"] --> B["Publish OrderPaid in T1"]
    B --> C["Registry records per-listener publications"]
    C --> D{"Did T1 commit?"}
    D -->|"No"| E["Roll back source data and publications"]
    D -->|"Yes"| F["Source data and publications persist"]
    F --> G["Consumer receives event after commit"]
    G --> H{"Consumer completed?"}
    H -->|"Yes"| I["Publication marked completed"]
    H -->|"No or crash"| J["Publication incomplete"]
    J --> K["Inspect failure, controlled resubmit"]
    K --> G
~~~

Several points must be verified against your **actual Spring Modulith version**:

- Have you added and configured the appropriate publication persistence integration, such as JDBC or JPA, along with the required schema/database?
- When the publisher emits inside a transaction, does the publication participate in **the same transaction** as the source change?
- Which listeners are tracked by the registry, and where is "incomplete" state read?
- How is recovery/resubmission triggered, and does the retry schedule fit business requirements?
- How does the system handle permanently failed publications, duplicates, and stale backlogs?

Having the `@ApplicationModuleListener` annotation alone is not enough to conclude "events will never be lost" or "retries happen infinitely automatically." Nor does the registry create an atomic transaction across external service databases, email providers, and brokers.

### Each Consumer Carries Its Own Risk

| State | `orders` | `loyalty` | `notifications` |
| --- | --- | --- | --- |
| Source transaction rolls back | No committed `PAID` | No post-commit processing | No post-commit processing |
| Source commits, both succeed | `PAID` | Points recorded | Send request created |
| Source commits, loyalty fails | `PAID` | Publication pending or failed | May already be completed |
| Loyalty writes points then crashes before completion | `PAID` | May receive the same event again | No need to automatically redo completed work |

Because tracking is split per listener, the unfinished `loyalty` branch can be recovered without asking `orders` to "pay again" or emit a new business fact.

## 9. Idempotency: Receiving an Event Again Without Repeating the Effect

If the registry or a retry mechanism redelivers the same `OrderPaid`, a consumer may be invoked multiple times. This scenario must be anticipated when working with **at-least-once** processing.

Wrong example:

~~~java
void on(OrderPaid event) {
    customerBalance.addPoints(10); // Redelivered event => adds another 10.
}
~~~

A ledger with a unique constraint on the event is much stronger:

~~~sql
CREATE TABLE loyalty_awards (
    id BIGINT PRIMARY KEY,
    source_event_id VARCHAR(36) NOT NULL,
    customer_id VARCHAR(36) NOT NULL,
    points INTEGER NOT NULL,
    CONSTRAINT uq_loyalty_awards_event UNIQUE (source_event_id)
);
~~~

Inside the consumer transaction, write the ledger entry and update points so that **only one write per `source_event_id` is allowed to succeed**. The unique constraint protects even when two duplicate deliveries are processed concurrently. Checking `SELECT exists` followed by `INSERT` without a database constraint can still race.

If one consumer performs multiple distinct effects for the same event, the appropriate key may be `(consumer_name, event_id)` or a specific business key. Distinguish:

- **Duplicate event**: the same `eventId` is redelivered after a retry.
- **Duplicate business action**: the producer generates two `eventId`s for the same payment reference due to non-idempotent webhook handling.

Consumers must guard against duplicate events; producers must also guard against duplicate business actions. For external emails or APIs, a database transaction cannot automatically roll back a side effect that already happened. Provider idempotency keys (if supported), a send-request table, and a strategy for uncertain states are necessary.

Never swallow an exception and return success when a critical side effect has not completed: the registry could treat the publication as processed, losing the opportunity for a timely retry.

## 10. When Does an Internal Event Become an Integration Event?

One day, the system adds a standalone `fulfillment-service` application that needs to know when an order is paid to begin packing. `fulfillment-service` is no longer a module inside the same JVM, so **Spring's `ApplicationEventPublisher` alone will not deliver `OrderPaid` to that service**.

A clean design typically consists of:

1. `orders` continues publishing **internal `OrderPaid`** according to its module contract.
2. An adapter/integration component inside the application translates `OrderPaid` into an **externally published contract** such as `OrderPaymentConfirmedV1`.
3. An appropriate externalization/outbox or integration mechanism delivers the integration message to a broker/external channel.
4. `fulfillment-service` reads the message, validates the schema, deduplicates, and processes it in its own transaction.

~~~mermaid
flowchart LR
    Orders["orders"] --> DomainEvent(("OrderPaid<br/>Internal event"))
    DomainEvent --> Loyalty["loyalty<br/>Internal listener"]
    DomainEvent --> Adapter["Integration adapter<br/>Mapping + externalization"]
    Adapter --> Outbox["Outbox/publication<br/>Durable configuration"]
    Outbox --> Broker["Broker or network channel"]
    Broker --> Fulfillment["fulfillment-service<br/>Out-of-process consumer"]
~~~

Spring Modulith offers externalization support for certain integration infrastructures, but dependencies, annotations, routing, and delivery confirmation semantics depend on **the specific version and adapter**. Do not assume that merely annotating a Java event guarantees exactly-once inter-process delivery. If using an outbox, you must verify the transaction boundary between source data and the outbound record, the dispatch process, broker acknowledgements, and crash recovery.

### Why Separate the Two Contracts?

| Internal event `OrderPaid` | Integration event `OrderPaymentConfirmedV1` |
| --- | --- |
| Used between modules inside the same application | Consumed by external partners/services over external channels |
| Can use a simple Java record compiled in the same codebase | Requires schema, encoding, and version compatibility standards |
| Evolves together with application build/deploy | Consumers may deploy independently and run older versions |
| Needs only fields sufficient for internal consumers | Avoids data leaks; may require mapping or reducing fields |
| Listener errors are managed within Modulith/registry boundaries | Broker/network/external consumer failures require separate ack, DLQ, and retry mechanisms |

An internal event **does not have to be externalized**; conversely, an integration event can be produced from a single business milestone with its own schema. You must define who owns the external contract, versioning policy, and responsibility when recipients have not yet processed it.

### Transactions and Outbox Across Process Boundaries

A common design mistake:

~~~java
@Transactional
void confirmPayment(...) {
    orderRepository.save(order);
    brokerClient.send(message); // May succeed in sending even if the DB rolls back.
}
~~~

A local database transaction **does not automatically include network sends in the same transaction**. If the broker accepts the message while the DB rolls back, another service may act on a state that never existed. Conversely, if the DB commits and then the broker fails, the message can be lost without a mechanism recording the intent to publish.

An outbox or appropriate durable externalization mechanism records **the intent to publish** in the same transaction as the source data, after which another component sends it to the external channel and retries. Broker acceptance still requires acknowledgements and duplicate handling on the receiving side. This differs from assuming "once the internal publisher finishes, the integration event has reached every service."

## 11. Cases Where Asynchronous Events Should Not Be Used

Inter-module events work well for reactions that can complete after the source business operation. However, certain invariants must be protected **before the system reports success**.

| Need | Solution to consider | Reason |
| --- | --- | --- |
| Order is only valid if inventory reservation succeeds | Appropriate synchronous/transactional call or an orchestrated `PENDING` state workflow | Cannot return `CONFIRMED` and hope a listener reserves inventory later |
| Calculate shipping fee for immediate display in response | Synchronous query or service API with a clear contract | Caller needs an immediate result |
| Send confirmation email after order is paid | Post-commit event, `notifications` consumer | Email does not need to decide payment commit |
| Recording loyalty points can lag a few seconds | Post-commit event + idempotency | Eventual consistency is acceptable |
| Multiple steps must strictly execute in order | Workflow/process manager or state-milestone events | Async listeners do not inherently guarantee ordering |
| Export data to an external service | Integration event, broker/outbox, and separate contract | Process boundaries require out-of-JVM distribution |

Do not use reducing coupling as an excuse to hide an important rule. If `OrderPaid` is only valid when stock is available, define precisely when an order becomes `PAID`, `CONFIRMED`, and when reversal/compensation is needed; events express those milestones—they do not solve distributed transactions on their own.

## 12. Testing Inter-Module Communication

A test that only verifies `publishEvent` was called does not prove the event is delivered properly after commit or recovered after failure. Layered testing is needed.

### Verifying Module Structure

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void dependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This snippet assumes `ShopApplication` resides in the root package and the project includes the required Spring Modulith dependencies. `verify()` checks dependency boundaries; it does not verify ledger contents or publication durability.

### Test Scenario Matrix

| Scenario | Expectation |
| --- | --- |
| `orders` processes valid payment for the first time | Publishes one `OrderPaid` matching the contract |
| Duplicate payment webhook with same `paymentId` | Does not emit a new business transition |
| `orders` transaction rolls back after publish | Post-commit listeners produce no side effects |
| `orders` transaction commits | `loyalty` and `notifications` process independently |
| One listener fails, another succeeds | Source business change remains committed; unfinished branch is visible |
| Durable registry has an incomplete publication | Can be queried and resubmitted after fixing the root cause |
| Retry with same `eventId` | Does not create extra loyalty points or invalid notifications |
| Concurrent duplicate delivery to consumer | Unique constraint preserves a single effect |
| Importing types from `orders.internal` | Module boundary verification catches the violation |
| Sending integration event to broker when broker fails | Publish intent persists via the chosen outbox/externalization mechanism |

Spring Modulith provides module testing utilities such as `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`; choose usage according to your project's version and test dependencies. For post-commit listeners, tests must let the source transaction **actually commit**. A test annotated with `@Transactional` that rolls back at the end can prevent `AFTER_COMMIT` callbacks from running. For async execution, use condition-based waiting with a timeout rather than fixed `Thread.sleep`.

For the registry, include at least one integration test backed by real storage or an equivalent to prove publications roll back when appropriate, failed publications leave a trace, and resubmission does not duplicate business effects.

## 13. Observability: One Event, Multiple Consumers

When a user reports "I paid but did not receive loyalty points," the system must be able to answer **whether the producer committed, which listeners received the event, which listeners completed, and which publications remain pending**. Logging only at publish time is insufficient.

| Signal | Practical value |
| --- | --- |
| `eventId`, `eventType`, `orderId`, `paymentId` | Trace a specific occurrence and correlate with business records |
| `module`, `listenerName` | Distinguish each consumer's reaction |
| `occurredAt`, `receivedAt`, `completedAt` | Measure latency and pinpoint bottlenecks |
| Incomplete publication count | Identify backlogged post-commit work |
| Oldest incomplete publication age | Detect stuck or long-neglected failed events |
| Retry count / exception category | Classify transient errors, data errors, integration errors |
| Suppressed duplicates | Know how many redeliveries idempotency prevented |
| Broker acknowledgement / outbox backlog (if externalized) | Separate internal failures from external integration channel failures |

Use structured logs and tracing with correlation IDs to follow producer → registry → each consumer. Do not log full payloads if they contain personal data, payment tokens, or sensitive information.

Production incident handling should include: look up `eventId`, verify source state, inspect listener publications, identify the error, check whether the side effect already occurred, fix the root cause, resubmit in a controlled manner, and confirm the side effect happened exactly once. **Do not manually mark a publication completed just to clear alerts** without verifying what happened in the consumer.

## 14. Comprehensive Hands-On Exercise

### Prompt

Design a ticket-booking application with four modules inside the same Spring Boot app:

- `payments`: records successful payments;
- `tickets`: issues tickets after payment;
- `notifications`: notifies customers;
- `analytics`: updates statistics.

Additionally, `partner-fulfillment` is a **separate standalone service** that needs to know when tickets are issued to prepare accompanying services.

System requirements: never issue duplicate tickets even if `PaymentCompleted` is received multiple times; do not send notifications for rolled-back payment transactions; when a consumer fails after commit, there must be a way to locate incomplete work and reprocess it.

### Steps to Perform

1. Create an **internal `PaymentCompleted`** in the public API of `payments` with `eventId`, `paymentId`, `reservationId`, and `occurredAt`.
2. Create the named interface `payments::events` and allow receiving modules to depend only on the required contract.
3. Implement a producer using `ApplicationEventPublisher`, publishing after a valid payment transition inside a transaction.
4. Implement `@ApplicationModuleListener` listeners in `tickets` and `analytics`. The `tickets` listener persists `paymentId` or an equivalent business key with a unique constraint.
5. Design `TicketIssued` owned by the `tickets` module and have `notifications` react when the ticket is actually issued, if that is the right business milestone.
6. Configure the Event Publication Registry and simulate `tickets` failing after commit; inspect the incomplete publication and recover it.
7. Design a **separate integration event**, such as `TicketIssuedV1`, for `partner-fulfillment`; describe mapping, schema, outbox/broker, and receiver-side deduplication.
8. Write tests for rollback, single-consumer failure, duplicate events, module dependency rules, and post-commit timing.
9. Add logs and metrics so operators can look up an `eventId` and see how far processing has progressed.

### Review Questions

**1. Why should `tickets` listen to `PaymentCompleted` instead of `payments` calling `TicketService.issue(...)` directly?**

If ticket issuance is an independent post-payment reaction, the consumer can own issuance rules, idempotency, and retries. `payments` does not need to depend on `tickets`' implementation. If the business requires ticket issuance to finish immediately before confirming payment to the customer, define an appropriate workflow/state and success condition rather than assuming async suffices.

**2. Do internal events automatically reach `partner-fulfillment`?**

No. A service in another process needs a delivery mechanism such as a broker/webhook and an integration event contract; Spring application events do not travel over the network by default.

**3. If `tickets` created a ticket but crashed before the registry recorded completion, may a second ticket be created on retry?**

No. The consumer must record processing using an event or business key and a unique constraint within a transaction. The registry may redeliver the event, so you must never rely on assuming a listener runs only once.

**4. Must `notifications` and `analytics` finish at the same time?**

No. Each listener has its own state and latency. Only steps bound together by a business invariant require tighter coordination; independent reactions can be eventually consistent.

**5. Why not send the JPA Java entity of `tickets` directly to the external service?**

Because it is an internal model, hard to keep compatible, and risks leaking data. Integration events need a stable schema, required IDs/snapshots, and an explicit versioning policy.

## 15. Checklist for Designing Inter-Module Events

- [ ] Identify a **business fact** clear enough to name the event in the past tense.
- [ ] The producer owns the contract and publishes the event right when the transition is accepted.
- [ ] The contract is exposed via the module API; consumers do not import internal packages.
- [ ] Do not pass JPA entities, Spring beans, or unnecessary sensitive data.
- [ ] A single event can be received by multiple listeners; each listener has its own responsibility.
- [ ] Choose synchronous vs. post-commit based on business invariants and rollback risk.
- [ ] Publish inside the source transaction when publication must be atomically tied to source data.
- [ ] Configure persistence, recovery, and monitoring for the Event Publication Registry when durable delivery is needed.
- [ ] Implement idempotency at the producer for duplicate inputs and at consumers for redelivered events.
- [ ] Handle transient/permanent errors with controlled retries and alerts.
- [ ] Do not assume async listeners always finish in order or before the response returns.
- [ ] Distinguish internal application events from integration events exported to other processes.
- [ ] If externalizing, provide appropriate schema, outbox/broker, acknowledgements, and duplicate handling.
- [ ] Test rollback, commit, post-commit failures, restarts, idempotency, and module boundaries.
- [ ] Observe publication status and latency per listener and `eventId`.

## Takeaways

**Inter-module events** in Spring Modulith allow one module to publish a business fact via `ApplicationEventPublisher` and let other modules react via listeners without directly depending on each other's implementations. Protect module boundaries with public event contracts and named interfaces; protect business semantics by choosing the right publication timing and post-commit handling when needed.

When a consumer may fail after commit, the **Event Publication Registry** with appropriate storage and recovery policies tracks incomplete publications; **retries and idempotency** handle redelivery. These mechanisms apply to internal communication within an application. When an event must reach a standalone service, design a dedicated **integration event, schema, durable delivery mechanism, and receipt acknowledgement**. That distinction lets you leverage Spring Modulith to reduce coupling between modules while preserving correctness and observability across the event flow.

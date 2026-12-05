# The Problem Events Solve

In a **Spring Modulith** application, modules run within the same Spring Boot process while still needing clear business boundaries. The problem arises when an operation in one module triggers multiple tasks across other modules: completing an order might require sending a notification, awarding loyalty points, updating reports, or writing an audit log. If the ordering module calls every other module directly, dependencies and the risk of error propagation grow with every new feature.

**Application events** express a business fact that has occurred so interested modules can react on their own. The goal is to reduce the publishing module's dependencies on consuming modules while clarifying execution timing, failure recovery, and the level of consistency the business accepts.

After this lesson, you should be able to explain *why* events are used, when **not** to use them, the difference between publishing and post-commit processing, and why events are only reliable with proper persistence tracking, retries, deduplication, testing, and observability.

## 1. From a Small Requirement to a Chain of Dependencies

Suppose an e-commerce system has four modules:

| Module | Primary responsibility |
| --- | --- |
| `orders` | Receive and store orders, manage order state |
| `notifications` | Prepare and send notifications |
| `loyalty` | Record customer loyalty points |
| `reporting` | Update data for reporting |

The initial requirement is simply "order placed successfully." Later, the product adds confirmation emails, loyalty points, and reporting. A direct approach easily ends up inside one method:

~~~java
@Transactional
public UUID placeOrder(PlaceOrderCommand command) {
    Order order = orderRepository.save(Order.from(command));

    notificationService.sendConfirmation(order); // May call an external service
    loyaltyService.addPoints(order);               // Cross-module dependency
    reportingService.updateSales(order);           // Cross-module dependency

    return order.getId();
}
~~~

*This example illustrates a problematic design, not a pattern to copy.* `orders` now has to know about all three services and the order in which to call them. Adding a new feature means modifying `orders` code, even when order-creation rules have not changed.

More dangerously, `@Transactional` on `placeOrder()` **cannot turn non-database side effects into an atomic transaction**. If the email is already sent and the order-saving transaction rolls back, the customer receives a notification for an order that does not exist. If the email service fails and an exception propagates back, order placement may fail just because of an auxiliary feature. If all modules share the database transaction, lock duration and failure blast radius can also grow.

### Types of coupling to separate

| Concern | Direct calls | How events help |
| --- | --- | --- |
| **Source code coupling** | `orders` imports services from `notifications`, `loyalty`, `reporting` | `orders` exposes an event type in its public API; other modules subscribe to handle it |
| **Control flow coupling** | `orders` decides who runs and in what order | Each listener is responsible for its own module's reaction |
| **Runtime coupling** | A slow or failing auxiliary service can slow down order placement | Post-commit/async listeners decouple execution threads, when configured properly |
| **Transaction coupling** | Auxiliary tasks easily get pulled into the main transaction | Reactions can run after source data commits, in separate transactions |
| **Feature extensibility** | Adding a new reaction requires editing the publishing module | Add a listener in the receiving module without modifying order-placement logic |

Events do not eliminate all coupling. Receiving modules still depend on the **event contract** and its business semantics. Renaming or deleting fields, or changing the meaning of `OrderPlaced`, can still break listeners. The difference is that the publishing module no longer depends back on each receiving module.

## 2. Events Describe What Happened

A domain/application event is typically named in the **past tense**, such as `OrderPlaced`, `PaymentAuthorized`, or `OrderCancelled`. It states a business occurrence that has already happened or been recorded in a clear business step.

- A **Command** like `SendConfirmationEmail` asks a specific party to perform work.
- An **Event** like `OrderPlaced` announces that an order has been recorded; receivers decide for themselves whether to send an email, add points, or update reports.
- **State** is current data, such as `Order.status = CONFIRMED`. An event represents a meaningful transition along the path to that state.

This distinction shapes architecture. If `orders` publishes `SendConfirmationEmail` and waits for the result to proceed, it is still orchestrating `notifications`'s responsibilities—merely replacing a method call with a message. With `OrderPlaced`, `orders` is only responsible for announcing a fact it owns.

~~~mermaid
flowchart LR
    U["Order placement request"] --> O["orders: save order"]
    O --> E(("OrderPlaced"))
    E --> N["notifications: notify"]
    E --> L["loyalty: award points"]
    E --> R["reporting: statistics"]
~~~

Arrows out of `OrderPlaced` represent interested subscribers. They do **not** implicitly mean all branches are asynchronous, post-commit, or retried after failure; those properties depend on listener types and infrastructure configuration.

### Designing the event contract

Events should be compact, immutable, readable, and semantically stable. In modern Java, a `record` is a good fit:

~~~java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

// Placed in the public API of the orders module so other modules are allowed to reference it.
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        Instant occurredAt
) {}
~~~

`eventId` is used to track and identify a single **business occurrence** when deduplication is needed; `orderId` identifies the aggregate; `customerId` is minimal data for receivers to look up information they manage; `occurredAt` indicates when the event was created. Avoid putting managed JPA entities, transactions/sessions, service objects, or `orders`'s entire internal structure into the payload. Doing so leaks boundaries and creates coupling to the persistence model.

In systems with multiple ways to create orders, agree on the exact meaning of `OrderPlaced`: "order recorded" versus "order confirmed after payment." If loyalty points may only be awarded after payment, you may need a distinct event like `OrderConfirmed`. **Event names must accurately reflect the business milestone**, because listeners act based on that milestone.

## 3. Publishers and Listeners in Spring Modulith

Spring Modulith leverages Spring's application event mechanism to connect modules through an event contract. The source module uses `ApplicationEventPublisher`; receiving modules provide their own listeners. The following example assumes `Order`, `OrderRepository`, and `PlaceOrderCommand` exist in the `orders` module:

~~~java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        Order order = orders.save(Order.from(command));

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.getId(),
                order.getCustomerId(),
                Instant.now()
        ));

        return order.getId();
    }
}
~~~

The `orders` module only imports Spring APIs and the event it owns. It does not need to reference services belonging to `loyalty` or `notifications`.

A listener in the `loyalty` module might look like this:

~~~java
package com.example.shop.loyalty;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class LoyaltyOnOrderPlaced {

    private final LoyaltyLedger ledger;

    LoyaltyOnOrderPlaced(LoyaltyLedger ledger) {
        this.ledger = ledger;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        ledger.grantPointsIfAbsent(
                event.eventId(),
                event.customerId(),
                10
        );
    }
}
~~~

`grantPointsIfAbsent(...)` is an **illustrative business method**, not a Spring Modulith API. In practice, the points table needs a unique constraint on `(event_id, handler)` or an equivalent key so receiving the same event twice does not grant points twice. Checking `exists` and then performing a separate `insert` without a unique constraint is still vulnerable to race conditions.

`@ApplicationModuleListener` is Spring Modulith's convenience annotation that combines post-commit transactional event handling with asynchronous execution and a separate transaction for the listener (conceptually equivalent to `@TransactionalEventListener`, `@Async`, and `@Transactional(REQUIRES_NEW)`). As a result, `orders` does not have to wait for point-granting to finish within the order-placement transaction.

Key takeaway: **calling `publishEvent(...)` by itself does not guarantee post-commit execution, asynchronous execution, or durability**. It is only the event-publishing API; timing, execution model, and delivery guarantees depend on the listener and the event publication registry.

## 4. The Transaction Question: Before or After Commit?

Suppose `orders` saves an order and publishes `OrderPlaced`, but the database throws an error at commit time. Reactions such as sending an "order succeeded" email must be prevented. Choosing the listener type is therefore a business decision.

| Mechanism | Typical timing | Key consequence |
| --- | --- | --- |
| `@EventListener` | Synchronous in the publishing flow by default | Listener may run **before commit**; exceptions can affect the active transaction |
| `@TransactionalEventListener(phase = AFTER_COMMIT)` | After the publishing transaction commits successfully | Avoids reacting to rolled-back transactions; by itself, this annotation does not run async or open a new transaction by default |
| `@ApplicationModuleListener` | Post-commit, asynchronous, in its own transaction | Suited for independent cross-module reactions; listener effects typically appear after the order response returns |

With `@TransactionalEventListener`, by default an event published outside a transaction will not trigger the transactional listener; only use `fallbackExecution` when you clearly understand the consequences. If a listener needs to write to the database after commit, ensure it runs inside an appropriate transaction, as `@ApplicationModuleListener` provides.

### Timeline with the publication registry

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as orders
    participant DB as Database
    participant P as Event Publisher / Registry
    participant L as loyalty listener

    C->>O: placeOrder(command)
    O->>DB: Save Order (transaction T1)
    O->>P: publishEvent(OrderPlaced)
    P->>DB: Record incomplete publication (in T1)
    O->>DB: COMMIT T1
    O-->>C: Return orderId
    P-->>L: Deliver OrderPlaced after commit
    L->>DB: Grant points (transaction T2)
    L-->>P: Processing succeeded
    P->>DB: Mark publication complete
~~~

The diagram illustrates the **logical flow** when a durable registry is configured. It does not imply the HTTP response always arrives before the listener starts; both can happen nearly concurrently. The registry records the intent to deliver the event within the publishing transaction, while the event listener mechanism invokes the receiver after commit.

With asynchronous processing, right when the API returns success, `loyalty` or `reporting` may **not be updated yet**. That is *eventual consistency*, appropriate when the system accepts bounded delay. The UI can display "updating points" rather than promising points are immediately available.

## 5. Failures After Commit: What Does the Publication Registry Solve?

Running after commit avoids reactions to rolled-back transactions, but introduces another window of risk: **the database has committed, and the JVM might stop before the listener finishes**. With purely in-memory events, pending events can be lost from the process. Asynchronous execution alone does not mean a durable queue exists.

Spring Modulith provides the **Event Publication Registry** to track publications for supported transactional listeners:

1. When an event is published inside a transaction, the registry creates a publication record to be delivered to each interested listener in the configured store.
2. If the source transaction rolls back, the publication record in that transaction is not committed.
3. When a listener completes successfully, the corresponding publication is marked complete.
4. When a listener throws an exception or fails to finish, the record remains in an incomplete state; the application can query it and **trigger resubmission/retries** according to an operational strategy.

You can choose a storage backend suited to your system, such as JDBC or JPA depending on the integration modules and Spring Modulith version in use. You must actually configure a durable publication repository and a recovery process. **Merely adding `@ApplicationModuleListener` does not automatically guarantee that every event is durably persisted or retried indefinitely.**

The strength of the registry when sharing the database and transaction is that the *intent to publish the event* is recorded atomically with the business operation. However, the registry does not create an atomic transaction spanning external services such as email, payments, or HTTP APIs.

### Failure scenarios and expected behavior

| Scenario | Expected behavior | Design approach |
| --- | --- | --- |
| T1 rolls back before commit | No post-commit reactions execute | Transactional listener; publication tied to T1 |
| T1 commits, process stops before listener runs | System still knows a publication is incomplete | Registry on durable storage; recovery/resubmission policy |
| Listener throws an exception | Do not falsely mark complete | Record error, bounded retry/backoff, alerting |
| Listener completes side effect but crashes before marking complete | Event may arrive again | Idempotency and unique constraints; for external services use idempotency keys or an equivalent protocol |
| Receiving service fails for an extended period | Do not block forever or lose backlog items | Controlled retries, operational dead-letter/review queue, alerts for overdue publications |
| Incompatible event contract change | Old listeners may fail | Manage payload versioning and compatibility strategy |

**"At-least-once" delivery is the practical model to prepare for when processing involves retries.** It allows duplicate deliveries; it does not promise business effects happen strictly once across external systems. The listener's goal is to be *idempotent*: receiving the same event again does not alter the business outcome more than once.

For example, granting points can use a unique key on `eventId`. Sending email is harder: if the provider already accepted the email but the app crashes before recording completion, a retry can send a duplicate. Maintain a send-request table, delivery status, and use provider-side idempotency if supported; where the provider offers no guarantee, acknowledge that limitation.

## 6. What Events Do Not Solve on Their Own

### 6.1. Business invariants requiring immediate decisions

Suppose the rule is **"do not successfully create an order unless inventory is reserved."** Moving inventory reservation to an async listener while returning `CONFIRMED` immediately can oversell stock. Two sound options exist:

- **Immediate consistency:** Check/reserve inventory synchronously within the transaction boundary or via a controlled synchronous protocol, and only publish `OrderConfirmed` once the condition is met.
- **Eventual consistency:** Create the order in `PENDING` state, publish events requesting independent steps, and later transition to `CONFIRMED` or `REJECTED` based on results, applying compensation if needed. Explicitly surface the pending state to users.

Events are a tool for separating responsibilities, not a substitute for deciding on business invariants, transactions, idempotency, and compensation handling.

### 6.2. Needing an immediate answer from the callee

If the user needs shipping cost calculation results **in the current response**, a synchronous call or an explicit query API is usually a better fit. Sending `ShippingCostRequested` and waiting for a listener to reply with another event within the same request typically only complicates request/response flow.

### 6.3. Process and infrastructure boundaries

**Spring application events primarily operate within the same application process.** They are useful for modules in a modular monolith, but they are not automatically an inter-process message broker. When distributing events to another service, you must design integration events, an outbox, or a broker-publishing mechanism (Kafka, AMQP, etc.) along with network error handling and versioned contracts. Internal events and integration events may be related, but they do not have to share the same payload.

Using events is also not synonymous with **event sourcing**. Event sourcing stores events as the source of truth to reconstruct state; ordinary application events simply notify and coordinate reactions.

## 7. Design Principles for Receiving Modules

**Each listener should keep a single clear responsibility** and belong to the module owning that reaction. For instance, `loyalty` owns point-granting rules and ledger data; `notifications` owns notification channel selection. Do not let `orders` import repositories, internal entities, or service implementations of those modules.

To operate safely:

1. **Place event contracts intentionally in the public API.** In Spring Modulith, avoid letting listeners import internal packages of the publishing module; when needed, declare an appropriate named interface and verify module boundaries.
2. **Keep payloads sufficient and stable.** Include IDs and snapshot values needed at the time the event occurred; avoid passing live JPA entities. Consider sensitive data and backward compatibility when adding or modifying fields.
3. **Use an independent event identifier.** Distinguish an occurrence's `eventId` from an entity's `orderId`: the same order can have many distinct events.
4. **Enforce idempotency at the data-writing layer.** Rely on unique constraints or appropriate natural keys rather than just an in-memory JVM boolean.
5. **Model execution ordering explicitly if business rules require it.** Do not assume listeners run sequentially or in a deterministic order. If reaction B strictly requires A first, model a subsequent event/state or a dedicated workflow that owns the sequence.
6. **Do not swallow errors and return fake success.** When a failure requires publication reprocessing, let the system record the failure; also distinguish transient errors from permanent data errors to avoid pointless infinite retries.

A listener writing data into its own module's database is usually easier to make idempotent than one performing external side effects. For HTTP calls, emails, or payment gateways, clearly define what "completed" means, how confirmation works, and what compensation runs when actions cannot be undone.

## 8. What to Test to Trust an Event Flow

Testing only that `publishEvent()` was called is insufficient. Bugs typically hide in transactions, retries, module boundaries, and side effects after event redelivery. Spring Modulith provides utilities such as `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`, and module structure verification to support multi-layer testing.

| Test layer | Scenario to verify | Expected outcome |
| --- | --- | --- |
| Publisher | Place a valid order | Order saved; exactly one `OrderPlaced` with matching `eventId`, `orderId`, `customerId` |
| Transaction | Intentionally roll back the order-placement transaction | No `AFTER_COMMIT` reaction runs; related publication is not committed |
| Listener | Receive a valid `OrderPlaced` | Points recorded per rules in the owning module |
| Idempotency | Deliver the **same `eventId`** twice, including concurrently | Only one ledger entry or one valid effect |
| Recovery | Force listener to throw an exception after commit, then re-enable | Publication is identified as incomplete and reprocessed once the failure cause is fixed |
| Module boundaries | Run Spring Modulith structure verification | No reverse dependencies or imports of unexposed internal packages |
| End-to-end flow | Place an order and wait for async reactions | State converges within an acceptable timeout; do not rely on fixed `Thread.sleep` |

**Be careful with `@Transactional` on test methods.** Many tests automatically roll back their transaction upon completion, so `AFTER_COMMIT` listeners will not fire as expected. To prove post-commit behavior, let the transaction actually commit in the test scenario and use conditional waiting for async processing (such as `Scenario`).

If using the registry, include an integration test with a real storage backend (or equivalent) to verify rollback, incomplete publication state, resubmission, and completion. Mocking `ApplicationEventPublisher` does not prove any of these properties.

## 9. Observing and Operating: Knowing Where Events Get Stuck

An event flow that works fine during a demo can still fail silently in production. At minimum, observe:

| Signal | Question it answers |
| --- | --- |
| Incomplete publication count | How many post-commit tasks are currently backlogged? |
| Age of oldest incomplete publication | Is any task stuck past acceptable business latency? |
| Retry and error counts by listener type | Which module is frequently failing? |
| Latency from `occurredAt` to completion | Is the system meeting eventual consistency expectations? |
| Duplicate deliveries or idempotency rejections | Are retries creating load or indicating abnormal errors? |

Logs and traces should attach `eventId`, `orderId`, event name, listener name, processing timestamp, and categorized error codes; correlate with the originating request's correlation/trace ID when appropriate. Avoid dumping payloads containing personal data into logs.

Establish a verified operational runbook: locate incomplete publications, inspect failure causes, fix data/configuration if needed, trigger controlled resubmission, and verify actual side effects. **Never manually mark publications complete just to clear alerts** without knowing whether the business action actually took place.

## 10. Choosing Between Direct Calls and Events

| Design question | Usually favors |
| --- | --- |
| Must the caller know the result immediately to decide commit/response? | Synchronous call or an explicit orchestration step |
| Is this an independent reaction after the source business operation completes? | Post-commit application event |
| Can the receiver be slow and update results a few seconds later? | Async event and eventual consistency |
| Might side effects need to be re-executed after a restart? | Event + durable publication registry + retry + idempotency |
| Must the event be delivered to another application/process? | Integration event + outbox/broker and appropriate delivery mechanism |
| Is a multi-step sequence a mandatory business workflow? | Explicit workflow/process manager; events may be used between steps |

Pragmatic rule: only publish an event when **the source module has established a reliable business fact**, receivers can own their reactions, and the team has explicitly defined data states when listeners have not run yet or have failed. If these three questions are unanswered, turning a service call into an event may simply hide dependencies.

## 11. Practice Scenario

A ticketing application has `booking`, `payment`, `notifications`, and `analytics` modules. When a customer reserves a seat, the system must ensure each seat cannot be held by two people; after successful payment, an e-ticket is sent and reports are updated.

Design the solution step by step:

1. Identify the **no double-booked seat** invariant that must be protected synchronously via database/transaction constraints or an appropriate reservation mechanism.
2. Propose meaningful milestones such as `SeatReserved`, `PaymentCompleted`, `TicketIssued`; separate reservation from payment and ticket issuance.
3. Choose reactions that can run post-commit, such as sending email and analytics; decide when a ticket may be displayed as "issued."
4. For each listener, define the deduplication key, completion state, retryable errors, and observability signals.
5. Write tests for rollback, duplicate delivery, post-commit listener failure, and recovery after restart.

**Self-check:** If payment succeeded but sending the ticket email fails, the customer must still have a valid booking status and a way to retrieve the ticket. A failed email call must not make the payment result "disappear"; at the same time, the system must know notification delivery is still pending.

### Key Takeaways

Application events in Spring Modulith solve the problem of **reducing coupling between modules for reactions triggered by a business fact**. Publishers announce events within their boundary; listeners in other modules take responsibility for handling them. `@ApplicationModuleListener` supports post-commit and asynchronous execution; the event publication registry supports tracking and recovering incomplete publications. Production reliability still requires **idempotency, controlled retries, transaction testing, and observability**.

# Occurrence Timing

In a Spring Modulith application, an event such as `OrderPaid` is not simply "emitted when a method calls `publishEvent()`." To design reliable inter-module communication, you must distinguish **when a business fact is established**, **when the event object is created**, **when it is published to Spring's mechanism**, **when the source transaction commits**, and **when each consumer actually finishes processing**.

This lesson belongs to the **Event Model** chapter of **SPRING_MODULITH_APPLICATION_EVENTS**. The application scope is organizing communication via application events across Spring Modulith modules to reduce coupling and preserve business boundaries, with particular emphasis on post-commit processing, the Event Publication Registry, retries, testing, and observing event delivery. Getting occurrence timing wrong can result in sending confirmation emails for rolled-back transactions, awarding points when payment has not completed, or losing post-commit work after a JVM shutdown.

After this lesson, you should be able to explain **which business milestone an event should represent**, **where in a transaction the event is published**, **which phase triggers consumers**, and **why a timestamp in the payload is not proof that listeners have completed**.

## 1. "Occurrence Timing" Has Multiple Meanings

Consider an order payment flow. A user clicks "Pay", the system calls a payment gateway, receives a result, records the order status, and may need to send a notification or award loyalty points. These milestones are distinct:

| Milestone | Meaning | Proof That Business State Committed? |
| --- | --- | --- |
| **Request arrival** (`requestedAt`) | Server receives a request/command or webhook | No |
| **Business fact established in logic** | Application validated and accepted transitioning `PENDING → PAID` | Not yet; the transaction can still roll back |
| **Event created** (`occurredAt` per contract convention) | Construct the `OrderPaid` payload representing that transition | Not yet |
| **Event published** | Call `ApplicationEventPublisher.publishEvent(...)` | Not yet; publishing does not commit the transaction |
| **Source transaction commits** | Source data becomes durably committed | Yes, for data inside the source transaction |
| **Listener starts/completes** (`startedAt`, `processedAt`) | Consumer executes and finishes its own reaction | Proof only for that specific consumer |

These milestones may be separated by a few milliseconds—or much longer if a listener runs asynchronously, fails, and retries. When multiple consumers exist, **each consumer has its own completion time**; there is no single instant when "everything is done" just because the producer called `publishEvent()`.

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as orders / Producer
    participant DB as Database
    participant Events as Event infrastructure
    participant Loyalty as loyalty / Consumer

    Client->>Orders: Confirm valid payment
    Orders->>Orders: Validate + transition PENDING to PAID
    Orders->>Orders: Create OrderPaid(occurredAt)
    Orders->>Events: publishEvent(OrderPaid)
    Note over Orders,Events: Event published; source transaction not yet committed
    Orders->>DB: COMMIT source transaction
    Events-->>Loyalty: Dispatch post-commit
    Loyalty->>DB: Record points in separate transaction
    Loyalty-->>Events: Processing succeeded
~~~

The diagram illustrates a **post-commit** listener. If a consumer uses a default synchronous `@EventListener`, it may execute **inline during the publish call**, even before commit. Always inspect listener annotations and configuration before drawing conclusions about execution timing.

### Two "Clocks" That Must Not Be Conflated

- **Business clock:** when does a payment/order/refund take effect according to domain rules?
- **Technical clock:** when is the event emitted, written to the registry, received, retried, and completed?

For example, a bank confirms a transaction at 10:00:00, the webhook arrives at 10:00:05, the application accepts the state transition at 10:00:06, and the system sends an email at 10:00:08. If the business requires the payment provider's actual transaction timestamp, `paidAt` can be 10:00:00 after verifying the source. If only the moment the system recorded the transition is needed, `occurredAt` can be 10:00:06. Both fields must be precisely defined rather than collapsed into one ambiguous timestamp.

## 2. First, Choose the Right Business Milestone

An event should describe **a fact already accepted by the business**, rather than merely noting that a method was called. For `OrderPaid`, the right milestone might be *the order has been confirmed paid under `orders`' policy*. Never create `OrderPaid` the moment the user clicks "Pay" if the system is still waiting for the payment gateway's response.

| Scenario | Appropriate Event | Should `OrderPaid` Be Published? |
| --- | --- | --- |
| User clicks Pay | `PaymentRequested` if that event has distinct meaning | Not yet |
| Request sent to payment gateway | `PaymentSubmissionAccepted` if recording is needed | Not yet |
| Payment gateway returns pending status | `PaymentPending` if other modules truly need to know | Not yet |
| Trusted payment source confirms success; order moves to `PAID` | `OrderPaid` | Yes, when the transition actually occurs |
| Success webhook is redelivered for the same payment reference | Do not emit a new transition event if already processed | Do not emit a second time |
| Transaction is later refunded | `PaymentRefunded` or `OrderRefunded` per domain | Do not reuse `OrderPaid` |

This rule matters because consumers generally see only **the event contract**, not internal details of the publishing module. If `loyalty` receives `OrderPaid`, it must be entitled to assume reward eligibility has a valid business basis. Changing `OrderPaid` to mean "user requested payment" breaks the contract even when Java signatures stay unchanged.

### Emit Events for Transitions, Not Every Service Call

An endpoint may be retried by a client, gateway, or webhook system. If the producer creates `OrderPaid` on every call, two identical requests could generate **two distinct `eventId`s** for the same payment and undermine consumer deduplication.

Protect at two layers:

1. **Producer:** `paymentId` or a suitable business key detects that the transition was already recorded; emit `OrderPaid` only when state genuinely transitions.
2. **Consumer:** `eventId` detects **the exact same event** being redelivered; a business key can add another layer of protection against distinct events representing the same effect.

Thus, occurrence timing belongs to **actual state transitions**, not request counts or publish call counts.

## 3. Designing Timestamps in Event Contracts

A contract should distinguish business time from technical milestones. Example:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        UUID paymentId,
        Instant paidAt,
        Instant occurredAt
) {}
~~~

In this example:

- `paidAt`: timestamp when payment success was confirmed by a trusted source, converted to `Instant`. If no trustworthy external timestamp exists, explicitly define the application's payment-confirmation timestamp instead.
- `occurredAt`: timestamp when `orders` accepted the business **transition** and created the event. It marks a point in the business flow and **does not assert that commit already happened** at creation time.
- `eventId`: identifier of this event occurrence, used to correlate logs/registry records and handle duplicates.
- `paymentId`: identifies the source payment transaction, essential for business consistency across duplicate webhooks.

**Do not add `committedAt` as a supposedly known value when creating an event inside a transaction** unless you have an authoritative source for commit time. Commit happens **later**; you cannot predict it accurately from `Instant.now()` at publish time. If you need to know when the system persisted the record successfully, measure and record it with an appropriate mechanism, making clear it is a technical timestamp rather than a substitute for a commit marker.

Common timestamps that **do not necessarily belong in the payload**:

| Timestamp | Belongs To | Where to Store? |
| --- | --- | --- |
| `requestedAt` | Incoming request/command | Request audit log or trace if needed |
| `paidAt` | Payment domain | Event contract if consumers genuinely need it |
| `occurredAt` | Event-emitting transition at producer | Payload, aligned with business definition |
| `publishedAt` | Event dispatch infrastructure | Logs/publication metadata if needed; avoid confusing with commit |
| `receivedAt` | Each consumer delivery attempt | Listener logs/telemetry |
| `processedAt` | Consumer completes side effect | Consumer metadata, ledger, or processing history |
| `retriedAt` | A retry attempt | Retry/publication log; may have multiple entries |

**Use `Instant` for absolute timestamps** to avoid timezone ambiguity, daylight-saving issues, and offset-less `LocalDateTime`. When displaying to users, convert `Instant` to the target timezone in the UI layer. In tests, inject a `Clock` to control time instead of depending on the system clock.

Never use `occurredAt` as a unique identifier: clock resolution does not guarantee uniqueness, machines can drift, and multiple events can occur at the same instant.

## 4. Publishing Location Inside the Source Transaction

In Spring, `ApplicationEventPublisher` dispatches application events to registered listeners. It **does not establish a transaction on its own**, persist events durably, or guarantee post-commit execution. Its relationship with transactions depends on where the publisher is called and which listener type is used.

A sound pattern for the `OrderPaid` transition is:

1. Receive and verify the payment result from an authoritative source.
2. Open the business transaction and load order state.
3. Check transition conditions; ignore duplicate inputs.
4. Update order status and construct the event representing that transition.
5. Call `publishEvent(...)` **while the transaction is still active**, after business conditions have been verified.
6. Commit the transaction. Post-commit consumers only start reacting once the source transaction succeeds.

### Producer Example with a Controllable Clock

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderPaid;
import java.time.Clock;
import java.time.Instant;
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
    public void recordVerifiedPayment(
            UUID orderId,
            VerifiedPayment payment
    ) {
        Order order = orders.findById(orderId).orElseThrow();

        // Illustrative domain method: returns false if paymentId was already recorded.
        boolean transitioned = order.markPaidIfNew(payment.id());
        if (!transitioned) {
            return;
        }

        Instant occurredAt = clock.instant();
        OrderPaid event = new OrderPaid(
                UUID.randomUUID(),
                order.getId(),
                order.getCustomerId(),
                payment.id(),
                payment.confirmedAt(),
                occurredAt
        );

        // Assume orders.save participates in the same source transaction.
        orders.save(order);
        publisher.publishEvent(event);
    }
}
~~~

`Order`, `OrderRepository`, `VerifiedPayment`, and `markPaidIfNew` are illustrative domain components you implement yourself. `VerifiedPayment` must hold **verified** details, not unverified user claims of "already paid." Handle `payment.confirmedAt()` according to your trust rules for the payment provider's clock.

Inside the same transaction, `save` and `publishEvent` appear sequentially in Java code, yet **the database commit occurs after the transactional method finishes**. Therefore, the event created and published at this point should still be treated as **contingently valid once the transaction commits successfully**.

If an exception after `publishEvent` rolls back the transaction, `OrderPaid` was constructed in memory, yet the `PAID` update failed. A synchronous listener may already have received the event; post-commit listeners will not execute for the rolled-back transaction.

### Never Publish Before Checking Invariants

~~~java
// Wrong: publishing the fact before knowing whether logic/transaction succeeds.
publisher.publishEvent(new OrderPaid(/* ... */));
order.validatePayment(...);
order.markPaid(...);
~~~

A consumer could observe the event prematurely. The right approach is validating conditions and updating state first, then publishing **inside the transaction** so post-commit subscribers process only if the commit succeeds.

Nor does this mean you should publish **after the `@Transactional` method returns**. When using the Event Publication Registry with publication records persisted in the source transaction, publishing **inside** the transaction is vital for persisting the delivery intent atomically with the business change. Publishing outside the transaction can sever that atomic link.

## 5. Publish Time Differs from Listener Execution Time

Two listeners subscribed to `OrderPaid` may react in different phases. The nature of the event stays constant, while **action timing** changes significantly.

| Listener Type | Typical Execution Timing | Appropriate For | Risks to Understand |
| --- | --- | --- | --- |
| `@EventListener` | With default multicaster, synchronous inside the publish call | Immediate logic or observing the publish step | May run before commit; exceptions propagate back to producer |
| `@TransactionalEventListener(BEFORE_COMMIT)` | Just before the source transaction commits | Transaction-bound internal checks/prep | Can still roll back; unsafe for irreversible side effects |
| `@TransactionalEventListener(AFTER_COMMIT)` | After the source transaction commits successfully | Reactions valid only once source data committed | Not automatically async; does not automatically open a new transaction |
| `@TransactionalEventListener(AFTER_ROLLBACK)` | When the source transaction rolls back | Intentional technical tracking/cleanup | Never use to pretend business succeeded |
| `@TransactionalEventListener(AFTER_COMPLETION)` | After the transaction finishes, commit or rollback | Observing transaction end when needed | Must distinguish outcome if task needs success |
| `@ApplicationModuleListener` | Spring Modulith helper: post-commit, async, own transaction | Independent cross-module consumers | Results may arrive late, fail, or be redelivered |

`AFTER_COMMIT` is the **default phase** of `@TransactionalEventListener` when `phase` is omitted. If an event is published **outside any transaction**, transactional listeners do not fire by default unless `fallbackExecution` is explicitly enabled. Think carefully before enabling fallback, because "after commit" semantics differ when no real source transaction exists.

### Synchronous vs. Post-Commit Example

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class PaymentAuditLog {

    @EventListener
    void on(OrderPaid event) {
        // Typically invoked immediately inside publishEvent() with the default multicaster.
        // Do not assume the source transaction has committed.
    }
}
~~~

Another consumer uses:

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class NotifyWhenPaid {

    private final NotificationRequests requests;

    NotifyWhenPaid(NotificationRequests requests) {
        this.requests = requests;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        requests.enqueueOnce(
                event.eventId(),
                event.orderId(),
                event.customerId()
        );
    }
}
~~~

`NotificationRequests.enqueueOnce(...)` is an illustrative method in `notifications`, not a Spring Modulith API. It should persist a dispatch request in its own storage keyed for idempotency. Sending an email directly inside a listener risks unrecoverable side effects if the process crashes right after the email provider accepts the request.

**Note on plain Spring `AFTER_COMMIT`:** when the callback runs, some resources from the prior transaction may still be bound to the thread. If the callback needs to write new data, ensure it runs in an appropriate independent transaction (such as `REQUIRES_NEW`). `@ApplicationModuleListener` handles this with a new transaction and asynchronous execution under Spring Modulith's model.

## 6. Is Creating an Event Before Commit a Contradiction?

No, provided you treat **creating the event** and **confirming committed state** as two distinct steps.

Inside the source transaction, the business module has already determined that the `PAID` transition is valid. It creates the event right there to **bind the reaction intent to the source change**. If the transaction succeeds, the event reflects a persisted milestone; if it rolls back, post-commit consumers are barred from executing that reaction.

~~~mermaid
flowchart TD
    A["Receive verified payment result"] --> B["Start transaction T1"]
    B --> C{"New transition to PAID?"}
    C -->|No| Z["Do not emit OrderPaid"]
    C -->|Yes| D["Update state, create event"]
    D --> E["publishEvent inside T1"]
    E --> F{"T1 outcome?"}
    F -->|Rollback| G["Do not trigger AFTER_COMMIT listener"]
    F -->|Commit| H["AFTER_COMMIT listener may process"]
    H --> I["Consumer opens separate transaction"]
    I --> J{"Consumer succeeded?"}
    J -->|Yes| K["Record processing complete"]
    J -->|No| L["Retain incomplete state if registry is enabled"]
~~~

The **business occurrence milestone** can be placed when the transition is accepted, yet durable proof of that occurrence exists only once the commit succeeds. Therefore, for reactions depending on persisted data, post-commit listeners usually make far more sense than listeners invoked synchronously at publish time.

A contrasting example:

- `OrderPaid(occurredAt=10:00:00)` is created and published in a transaction at 10:00:00.
- A database constraint violation is detected at commit, rolling back at 10:00:01.
- No `PAID` row exists; an event object existed briefly in memory, yet **must never result in sending a "payment received" email**.
- A `@TransactionalEventListener(AFTER_COMMIT)` listener is never called, whereas an earlier synchronous `@EventListener` might already have run.

This is why **you cannot solve reaction timing simply by putting `occurredAt` in the payload**. You must pair it with the proper transactional listener mechanism.

## 7. Occurrence Timing in the Event Publication Registry

When multiple consumer modules exist, post-commit reactions can be interrupted:

1. `orders`' transaction commits successfully.
2. The JVM stops right before `loyalty` finishes.
3. Upon restart, the system needs to know which publications are still pending.

Spring Modulith's **Event Publication Registry** tracks incomplete publications for supported transactional listeners. When a **durable publication repository** (such as JDBC/JPA matching your version and infrastructure) is configured and you publish inside the source transaction, recording the publication can participate in that transaction. Once a listener completes successfully, the associated publication is marked complete; incomplete publications can be inspected, recovered, and resubmitted according to configured policy.

| Moment | Publication in a Durable Registry Design |
| --- | --- |
| **Publish inside T1** | Delivery intent for listeners is registered alongside the source transaction |
| **T1 rolls back** | Publications recorded in T1 are not committed |
| **T1 commits** | Source data and corresponding publications become durable if sharing the transaction and properly configured storage |
| **Listener runs** | Consumer executes its reaction; may fail or lose connectivity |
| **Listener completes** | That listener's publication is marked complete |
| **Crash/retry** | Remaining incomplete publications can be identified for reprocessing |

The registry **does not convert a publish into an "exactly-once" side effect**. If `loyalty` already credited points in its database and the JVM crashes before the registry records completion, the publication may be redelivered. Consumers must design for idempotency.

An important timing observation: **publications are created before commit, yet become durable only at commit** when source data and publications commit together. Having `occurredAt` in the event earlier than commit time is completely normal. Never treat the publication creation timestamp as proof that receivers succeeded.

Nor does the registry automatically guarantee infinite retries for every error. The application needs policies for querying incomplete publications, resubmitting, classifying errors, alerting, and verifying business effects.

## 8. Retry Timing and Duplicate Handling

An event that **occurred once** can be **delivered multiple times**. Example:

| Step | Illustrative Time | What Happens |
| --- | --- | --- |
| Event created | 10:00:00 | `eventId=E-1`, `occurredAt=10:00:00` |
| Source transaction commits | 10:00:01 | `OrderPaid` becomes a persisted fact |
| Consumer delivery 1 | 10:00:02 | Credits points successfully, then crashes before completion mark |
| Registry resubmits | 10:00:30 | Same `eventId=E-1`, not a new business occurrence |
| Consumer delivery 2 | 10:00:31 | Recognizes prior processing; does not award points again |
| Publication completes | 10:00:31 | Registry marks listener completed |

**Never overwrite `occurredAt` with the retry timestamp.** A redelivery reflects an older event, not a new occurrence. Record delivery/retry timestamps in metadata or separate processing logs.

Simple idempotency schema example:

~~~sql
CREATE TABLE loyalty_award (
    id BIGINT PRIMARY KEY,
    source_event_id VARCHAR(36) NOT NULL,
    customer_id VARCHAR(36) NOT NULL,
    points INTEGER NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT uq_loyalty_award_event UNIQUE (source_event_id)
);
~~~

`source_event_id` ensures each event is credited at most once in the ledger when inserting the row and updating points happen in the same transaction. `processed_at` records when the consumer successfully persisted its effect, which **differs** from the producer's `occurredAt`.

If the same payment reference is emitted by the producer under **two different `eventId`s**, `eventId`-based idempotency is insufficient; the producer must prevent duplicate transitions, and consumers can consider business keys such as `paymentId` where rules allow. For external side effects like emails, verify whether the provider supports idempotency keys.

## 9. Chronological Ordering Across Multiple Events

Suppose an order emits these events:

- `OrderPlaced` when created;
- `OrderPaid` when payment is confirmed;
- `OrderRefunded` when refunded.

In the domain model, transitions may run `PLACED → PAID → REFUNDED`. Yet **consumer processing order** can differ from emission order if listeners run asynchronously or one publication retries late.

~~~mermaid
sequenceDiagram
    participant Orders as orders
    participant Queue as Publication/dispatch
    participant Consumer as reporting
    Orders->>Queue: OrderPaid (version 2)
    Orders->>Queue: OrderRefunded (version 3)
    Queue-->>Consumer: OrderRefunded (arrives first)
    Consumer->>Consumer: Process only if state/version matches
    Queue-->>Consumer: OrderPaid (arrives later)
    Consumer->>Consumer: Must not regress state back to PAID
~~~

This diagram shows a situation that can occur when scheduling, retries, or delivery paths allow reordering; it does not mean every Spring Modulith app always reorders events. If a consumer requires strict ordering, **design an explicit guarantee**: monotonically increasing per-aggregate versions, valid-transition guards, serialized processing, or workflow orchestration. `occurredAt` aids analysis, yet **timestamps alone are not a reliable ordering key** due to clock skew, resolution, and retries.

Never assume a transaction that started earlier commits earlier. Two concurrent transactions can have start/event timestamps opposite to their commit order. If ordering is a business invariant, enforce it at the data or workflow layer.

### Eventual Consistency Is a Consequence of Execution Timing

When `orders` commits at 10:00:01, `loyalty` might not finish until 10:00:04. In between:

- Order status is already `PAID`.
- Reward points in `loyalty` may not yet reflect the order.
- `reporting` may not yet show the new revenue.
- API responses must not promise all consumers have finished when those consumers are asynchronous.

Applications must choose the right consistency model: update synchronously when strictly required by business rules, or expose "processing" states for reactions that may finish later. If an invariant must hold before returning success, never push that entire decision into an asynchronous listener without explicit orchestration and intermediate states.

## 10. Protecting Module Boundaries When Modeling Timing

In Spring Modulith, events should live in **an intentional public API of the module owning the business fact**, such as `orders.events.OrderPaid` exposed via the `orders::events` named interface. Consumers need only IDs, statuses, and timestamps published in the contract; never read `orders`' internal repositories or entities to infer when an event occurred.

~~~text
com.example.shop
├── orders
│   ├── events
│   │   ├── package-info.java  // @NamedInterface("events")
│   │   └── OrderPaid.java     // public event contract
│   └── internal
│       ├── OrderPaymentService.java  // producer
│       └── OrderRepository.java
├── loyalty
│   └── internal
│       └── OrderPaidListener.java    // consumer
└── notifications
    └── internal
        └── OrderPaidListener.java    // consumer
~~~

If `loyalty` has to query `orders`' current entity directly to derive `paidAt`, it risks introducing internal coupling or reading state newer than the event's occurrence. Include needed snapshots in the event or expose an intentional query API. Choose event fields according to **meaning at occurrence time**, not "latest" mutable state.

The producer is responsible for determining **when `OrderPaid` occurred in business terms**. Consumers are responsible for recording `receivedAt`, `processedAt`, and their own job statuses. Separating ownership preserves boundaries and prevents one module from tampering with another module's business timestamps.

## 11. Testing Occurrence Timing and Event Delivery

Timing bugs rarely surface in tests that only assert `publishEvent()` was called. Verify business milestones, transactions, listeners, and recovery mechanisms.

| Test | How to Trigger | Pass Criterion |
| --- | --- | --- |
| **Valid transition** | Valid payment for a `PENDING` order | Exactly one `OrderPaid` with matching ID and timestamp |
| **Duplicate request** | Resend the same payment reference | No unnecessary new business occurrence or `eventId` |
| **Deterministic clock** | Inject `Clock.fixed(...)` | `occurredAt` matches the fixed instant |
| **Rollback after publish** | Throw exception before commit | `AFTER_COMMIT` listener triggers no effects; source data rolls back |
| **Successful commit** | Let source transaction commit | Post-commit consumer processes committed state |
| **Publish outside transaction** | Emit from a non-transactional call | Transactional listener behavior matches defaults and any configured `fallbackExecution` |
| **Post-commit consumer error** | Listener throws exception | Already committed source state does not roll back |
| **Durable registry** | Commit then fail listener | Incomplete publication remains detectable |
| **Retry same event** | Deliver same `eventId` twice | At most one business effect; `occurredAt` unchanged |
| **Out-of-order arrivals** | Process `OrderRefunded` before `OrderPaid` | Projection does not regress to invalid state |

With Spring Modulith, you can use `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`, and `ApplicationModules.verify()` for these checks. Tests verifying **post-commit** behavior must let the transaction truly commit. A test wrapped in `@Transactional` that rolls back at the end usually never triggers `AFTER_COMMIT` listeners as intended.

Example creating a controllable clock:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
        Instant.parse("2026-01-15T10:00:00Z"),
        ZoneOffset.UTC
);
// Inject fixedClock into the producer and assert event.occurredAt().
~~~

Never use a fixed `Thread.sleep` to guess when an asynchronous listener finished. For async listeners, wait for an **observable business condition** within a bounded timeout and fail if it does not converge.

## 12. Observing Timing to Detect Failures

To answer "the order is paid, why haven't points been awarded?", correlate multiple timestamps and per-consumer statuses. Include at least:

| Field / Signal | Purpose |
| --- | --- |
| `eventId`, `eventType`, `orderId`, `paymentId` | Correlate events with business records |
| `occurredAt`, `paidAt` | Distinguish business milestone from external source timestamp |
| `listenerName`, `receivedAt`, `processedAt` | Spot slow or incomplete consumers |
| Count of incomplete publications | Detect backlogs |
| Age of oldest open publication | Identify stuck work |
| Retry counts and errors per listener | Detect recurring failures and excessive retries |
| Latency from `occurredAt` to completion | Measure eventual consistency against business SLOs |

**Do not interpret negative calculated latencies or skewed timestamps as absolute proof of ordering.** Machine clocks can drift; for measuring execution duration within one process use monotonic timers, while keeping wall-clock timestamps as absolute reference instants for lookup. Across systems, synchronize clocks and tolerate clock skew.

An example investigation workflow:

1. Locate `OrderPaid` by `paymentId` and `eventId`.
2. Confirm the source transaction committed and the order is in the expected state.
3. Check each listener's publication record to see which branches completed.
4. Inspect the latest delivery attempt, error type, publication age, and retry count.
5. If external side effects might already have occurred, check idempotency/actual state before resubmitting.
6. After recovery, confirm the consumer completed and the business effect occurred exactly once.

Printing `occurredAt` to the console is only a tiny piece of observability; it cannot replace the publication registry, correlated logs, metrics, and recovery procedures.

## 13. Practice Exercise: Payment Confirmation, Rollback, and Retries

### Problem Statement

A ticket-sales application has three modules:

- `payments`: confirms payment and emits `PaymentCompleted`;
- `tickets`: issues tickets after payment commits;
- `notifications`: creates an email request when tickets are issued or payment completes, per your chosen business boundary.

Pinpoint these exact milestones: `paidAt` from the payment source, `occurredAt` when the transition is accepted, `publishedAt` if tracked in metadata, commit time, when `tickets` receives the event, and when the ticket is persisted.

### Steps

1. **Define the contract.** Create `PaymentCompleted(eventId, paymentId, reservationId, paidAt, occurredAt)`, documenting the origin and semantics of each timestamp.
2. **Design the producer.** Inside a transaction, emit the event only the first time a payment reference is recorded; use an injectable `Clock`.
3. **Choose the right listener.** `tickets` uses `@ApplicationModuleListener` so tickets are created only post-commit in a separate transaction.
4. **Verify rollback.** Force an error before commit; verify neither tickets nor emails are produced by post-commit handlers.
5. **Verify duplicates.** Send a duplicate payment callback; verify the producer does not create a new occurrence.
6. **Configure the publication registry.** Choose durable storage fitting the app; force the listener to fail post-commit and inspect the incomplete publication.
7. **Recover.** Resubmit after fixing the failure; reprocess the same `eventId` and verify tickets are not issued twice.
8. **Test out-of-order arrivals.** If your system supports refunds/cancellations, implement a guard preventing state regression when late events arrive.
9. **Measure latency.** Record elapsed time from `occurredAt` to `processedAt` and explain variance due to clocks or transactions.

### Reasoning Questions

Suppose `PaymentCompleted` is created at 14:00:00, yet the transaction only commits at 14:00:03. The `tickets` listener starts at 14:00:04 and saves the ticket at 14:00:05. Afterward, the registry fails to mark completion because the JVM crashes, and the event is redelivered at 14:01:00.

**Question 1: Should `PaymentCompleted`'s `occurredAt` be changed to 14:01:00?** No. That is the redelivery time; the event's business occurrence remains the original timestamp.

**Question 2: Can we conclude at 14:00:00 that the ticket has been issued?** No. Payment's `occurredAt` says nothing about when `tickets` finished; check the ticket ledger/status on the consumer side.

**Question 3: If the source transaction rolled back at 14:00:03, should the post-commit consumer issue a ticket?** No. If a ticket was created, inspect the listener annotation, non-transactional call paths, or pre-commit side effects.

**Question 4: Is resubmitting at 14:01:00 safe?** Only if the consumer is idempotent, checks actual prior effects, and avoids issuing a duplicate ticket when work already succeeded before the completion mark was saved.

## 14. Occurrence Timing Design Checklist

- [ ] Define the exact business milestone expressed by the event name.
- [ ] Never emit a "completed/succeeded" event when only a request or `PENDING` state exists.
- [ ] Producer emits events only when a valid state transition actually happens.
- [ ] Protect against duplicate inputs on the producer and duplicate events on consumers.
- [ ] Distinguish `paidAt` (if any), `occurredAt`, publish time, commit time, receive time, and processing time.
- [ ] Never use event creation time to assert that the transaction committed.
- [ ] Publish inside the source transaction when durable publications must share atomicity with business updates.
- [ ] Use post-commit listeners for side effects valid only after source data commits.
- [ ] When a consumer writes to the database post-commit, use an appropriate transaction.
- [ ] Test rollback, commit, non-transactional publishing, and listener failures.
- [ ] Configure a registry/store and resubmission path when restart recovery is required.
- [ ] Never alter `occurredAt` when retrying the same event.
- [ ] Never rely solely on timestamps to guarantee cross-event ordering.
- [ ] Observe publication status, latency, and errors per consumer.

## Key Takeaways

In Spring Modulith's event model, **occurrence timing** is primarily **the business milestone that makes an event a meaningful fact**, not the instant a listener method is invoked. Events are normally created and passed to `publishEvent` **inside the source transaction** after a valid transition, while source data only becomes durable when that transaction **commits**. `@TransactionalEventListener(AFTER_COMMIT)` and `@ApplicationModuleListener` help consumers react after commit, while a properly configured Event Publication Registry helps track incomplete deliveries.

`occurredAt` must stay invariant for the same occurrence across redeliveries. **Received, processed, and retried** are separate milestones belonging to individual deliveries and consumers. Clearly separating these timestamps—combined with controlled retries, idempotency, rollback tests, and observability—lets Spring Modulith modules communicate reliably while preserving business boundaries.

# Completing Application Event Processing in Spring Modulith

## 1. What does "processing completion" mean?

In a modular Spring Boot application, `order` may emit `OrderPlaced` so `inventory` reserves stock and `notification` sends a confirmation. Calling `ApplicationEventPublisher.publishEvent(...)` indicates that **the publisher has emitted the event into Spring's application event mechanism**, not that every listener has finished executing. If a listener runs after commit and asynchronously, it may even start after the order HTTP request has already returned.

In the **Event Publication Lifecycle** chapter of **SPRING_MODULITH_APPLICATION_EVENTS**, "processing completion" is the stage where the consuming module has finished the work assigned by a publication; when an **Event Publication Registry** is present, the system must also **record the corresponding publication as completed**. This is the foundation for determining which publications are still unfinished, which need recovery, and avoiding infinite retries or dropped work.

The goal of this entire learning module is inter-module communication between Spring Modulith application modules using application events, reducing coupling and preserving business boundaries—while practicing publishers, after-commit listeners, the publication registry, retries, testing, and observing reliable event flows. Therefore, this lesson focuses on **the meaning of success and failure**, rather than merely writing an annotation and assuming the event is done.

After this lesson, you will be able to:

1. Distinguish source transaction completion, listener completion, publication completion, and overall business workflow completion.
2. Describe how the registry tracks publications per listener and records outcomes.
3. Design listeners so genuine failures are recognized while reprocessing causes no duplicate side effects.
4. Evaluate failure cases occurring between commit, listener execution, and completion recording.
5. Build tests and operational metrics proving that publications can be recovered.

## 2. "Done" milestones are not synonymous

Suppose a customer places an order and the application needs to reserve stock after the order is recorded. We have these milestones:

| Milestone | What is known | What is **not** yet guaranteed |
| --- | --- | --- |
| Publisher calls `publishEvent` | Business code signaled Spring's event mechanism | That the source transaction committed or listeners succeeded |
| `order` transaction commits | Order changes are committed | That `inventory` reserved stock or `notification` finished sending |
| Listener is invoked | Consumer began receiving the announcement | That listener logic finished or side effects persisted |
| Listener method returns normally | Listener execution path returned without throwing | That all external side effects ran reliably once-only |
| Publication marked completed by registry | Publication tracking recorded success per configured mechanism | That the entire multi-module process reached its final business state |
| Business workflow concludes | Required states such as `CONFIRMED`/`REJECTED` are reached | That no future auditing or outcome tracking is needed |

One event can have multiple listeners. For example, `inventory` succeeds while `notification` fails. **One listener completing must never be interpreted as all listeners completing.** When the registry tracks publications for each eligible listener, each corresponding publication has an independent outcome.

This highlights two concepts that should be named accurately:

- **Business completion:** The module achieved the business outcome it is responsible for guaranteeing, such as validly persisting a reservation.
- **Publication completion:** Tracking infrastructure recorded that the event delivered to a specific listener was handled successfully.

Publication completion is not independent proof that the whole cross-module workflow or every external system reached its intended state. What gets marked "done" depends on **what actually executes within the listener callback's scope**.

## 3. Typical lifecycle of an after-commit publication

```mermaid
sequenceDiagram
    participant Client
    participant Order as Order module
    participant DB as Database
    participant Registry as Event Publication Registry
    participant Stock as Inventory listener
    Client->>Order: POST /orders
    Order->>DB: Save Order(PENDING_STOCK)
    Order->>Order: publishEvent(OrderPlaced)
    opt Registry is configured
        Order->>Registry: Record publication for listener
    end
    DB-->>Order: Commit source transaction
    Order-->>Client: Return orderId
    Note over Order,Stock: Transactional listener runs after commit
    Order-->>Stock: Invoke listener(OrderPlaced)
    Stock->>DB: Save reservation in own transaction
    DB-->>Stock: Commit succeeds
    opt Publication tracks completion
        Stock-->>Registry: Mark as completed
    end
```

This diagram is a **logical model**: how the registry persists publications, determines recording timing, and executes depends on the Spring Modulith version, persistence starters, and specific configuration. Do not treat it as an exact SQL ordering guarantee or a protocol between separate machines. The application modules in the example can still run in the same process.

**Key decision:** Because listeners run after `order` commits, they can fail while the order still exists. Hence `PENDING_STOCK` is more accurate than immediately returning "stock reserved." If reservation fails due to insufficient stock, a business outcome such as `REJECTED` or a follow-up step defined by the owning module is needed.

## 4. What does the Event Publication Registry track?

Spring Modulith provides the **Event Publication Registry** to track event delivery to eligible transactional event listeners when the application configures a corresponding persistence implementation. The goal is to know **which publications have not yet been marked completed**, especially after a listener fails or the application restarts.

Conceptually, a publication holds the following information (this is an **explanatory model**, not a fixed Spring Modulith database schema):

```text
Publication
  ├─ publicationId           (tracking record identifier)
  ├─ event                   (payload or recoverable data)
  ├─ targetListener          (targeted listener)
  ├─ publicationDate         (when the publication was recorded)
  ├─ completionDate?         (when completion was recorded, if any)
  └─ status inferred from storage/configuration metadata
```

Do not hardcode column names or assume all registry implementations share the exact same schema. Persistence implementations, library versions, and settings may differ in how they record, retain, or delete completed publications.

### 4.1. One event, multiple listener outcomes

```mermaid
flowchart TB
    E["OrderPlaced(order-42)"] --> I["Publication → Inventory listener"]
    E --> N["Publication → Notification listener"]
    I --> S["Completed"]
    N --> F["Incomplete: notification delivery error"]
```

In this example, the registry can track two publications for two separate listeners. You cannot say `OrderPlaced` is "completely done" simply because stock reservation succeeded. When consumer A completes while B still errors, **recovery must focus on B**, without blindly re-running A's work in a way that duplicates side effects.

### 4.2. How does the registry differ from business logic?

The registry primarily helps confirm **event delivery and handler processing** status. It does not understand rules like "enough stock was reserved," "the customer received the email," or "refund issued" unless the application models and verifies those outcomes. A listener could return normally after doing nothing but logging; in that case, "publication completed" does not prove business work occurred.

Thus, establish clear boundaries:

- The `order` module owns saving orders and emitting the `OrderPlaced` fact.
- The `inventory` module owns stock checks, reservation transactions, and deduplication.
- The `notification` module owns channel decisions and notification delivery responsibility.
- The registry helps identify and recover **publications to listeners**, without replacing business states.

## 5. Publisher creates an event that can be reprocessed

A solid event contract includes a stable identifier and snapshot payload:

```java
// com/example/shop/order/OrderPlaced.java
package com.example.shop.order;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

This event resides in `order`'s public API, so receiving modules can import it without referencing `order.internal`. `eventId` identifies a single publication of the fact, `orderId` points to the aggregate, and `occurredAt` records the business timestamp. **Reprocessing the same publication must reuse the original event payload**, never generating a new `eventId` and `occurredAt` on retry.

The publisher can be written as:

```java
// Illustrative snippet inside com.example.shop.order.internal.OrderService
@Transactional
public UUID place(PlaceOrderCommand command) {
    Order order = Order.place(command);
    orders.save(order);

    OrderPlaced event = new OrderPlaced(
            UUID.randomUUID(),
            order.id(),
            clock.instant()
    );
    events.publishEvent(event);
    return order.id();
}
```

`Order`, `PlaceOrderCommand`, `orders`, `clock`, and `events` in the snippet are components defined or injected by the example application. `events` is Spring's `ApplicationEventPublisher`, and `clock` should be an injected `java.time.Clock` for deterministic testing. **Calling `publishEvent` is not proof that the order transaction committed.**

If the transaction later rolls back, after-commit listeners must not execute as if order placement had completed. With a suitably configured registry, publication recording must also be evaluated against actual transactions and storage; never assume every setup is automatically durable just because an event publisher exists.

## 6. When is a listener considered to have succeeded?

A typical listener should **complete the task it is responsible for within an appropriate transaction boundary**, and then return normally. If the task did not succeed, errors must not be silently turned into "success."

```java
// com/example/shop/inventory/internal/OrderPlacedListener.java
package com.example.shop.inventory.internal;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final StockReservationService reservations;

    OrderPlacedListener(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserveOnce(event.orderId());
    }
}
```

`StockReservationService` is an internal service of `inventory`; `reserveOnce` is business logic defined by the example application that must enforce idempotency within its repository/transaction. The listener imports the **public event** from `order` without calling into `order.internal`.

In common Spring Modulith usage, `@ApplicationModuleListener` combines **an after-commit transactional listener, asynchronous execution, and a fresh transaction for processing**. This separates the source transaction from consumer business logic. Exact details regarding the executor environment, transaction manager, and event publication infrastructure must be verified against the real application configuration.

### 6.1. When the callback returns normally

For a listener properly tracked by the registry, infrastructure can mark the publication completed once the invocation is considered successful. However, code like this:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        reservations.reserveOnce(event.orderId());
    } catch (Exception error) {
        log.error("Failed to reserve stock", error);
        // Swallowing the exception and returning normally.
    }
}
```

is a serious design flaw if failures must be retried: the callback can be treated as successful and the publication marked completed while the reservation never happened. **Logging an error does not replace an error signal.** You must explicitly decide which outcomes represent success, which are valid business rejections, and which errors must be recorded for reprocessing.

### 6.2. When the callback throws an exception

If `reserveOnce` throws a technical error (such as a lost database connection) and the exception propagates outward, the listener has not succeeded. With the registry enabled and tracking the listener, the corresponding publication generally remains **incomplete**, available for inspection/recovery under the configured mechanism. `order` may have already committed earlier; a listener failure does not undo the publisher's transaction.

Do not equate exceptions with every unwanted business outcome. **Out of stock** can be a legitimate business result requiring an `OUT_OF_STOCK` state or an outcome event defined by the business workflow. A permanent business error should not be retried infinitely like a connection drop.

### 6.3. Do not "complete early" while work continues externally

If a callback merely launches a `CompletableFuture`, makes a fire-and-forget REST call, or pushes a task onto an in-memory queue and returns, the method can finish before the actual work completes. In that case, the registry only observes the **callback's** success, with no awareness of whether the background task finished.

For reliable tracking, define which unit of work constitutes completion: either the listener performs an operation with a durable commit, or it persists a **durable command/outbox record** and hands downstream work to another mechanism with its own tracking. Never mark a publication completed based solely on an in-memory side effect.

## 7. Failure points and expected states

To test **processing completion**, inject failures at exact transaction or listener milestones. Merely saying "the event failed" is insufficient for root-cause analysis or deciding recovery steps.

| Failure point | `order` transaction | `inventory` work | Publication with proper registry | Action to consider |
| --- | --- | --- | --- | --- |
| Validation fails before event creation | No new order committed | No need to run | No valid publication needing recovery | Return business error to caller |
| Source transaction rolls back after `publishEvent` | Rolled back | After-commit listener must not execute as a committed operation | Must not be treated as a successful post-commit publication | Investigate rollback cause |
| Source transaction commits, listener hasn't started yet | Committed | Not yet executed | May still be incomplete | Monitor latency; do not assume listener finished |
| Listener throws technical error before saving reservation | Committed | Incomplete | Publication not yet marked completed | Recover/retry appropriately |
| Listener writes reservation, then its transaction rolls back | Committed | No committed reservation from that attempt | Must not count as business completion | Handle failure and allow retry |
| Reservation commits, but marking completion fails | Committed | Stock may already be reserved | Registry may still see incomplete | **Retry must be idempotent** |
| Listener B fails after listener A succeeds | Committed | Outcomes differ per listener | A and B must be evaluated independently | Recover only the incomplete work per mechanism |
| Listener catches error and returns normally | Committed | May remain unfinished | Risk of false completion | Fix error propagation; retest |
| Permanent out-of-stock failure | Committed | Valid business rejection recorded | Depends on how workflow handles outcome | Transition state or emit outcome; avoid infinite retry |

This table describes **states and expectations to verify**, without mandating a specific SQL table layout or automatic recovery engine across all Spring Modulith versions. Registry behaviors only apply if publication tracking and storage infrastructure are genuinely configured.

### 7.1. The hardest failure window: "work done, completion unrecorded"

This scenario must never be overlooked:

```text
1. Listener receives OrderPlaced(eventId=E1, orderId=O42).
2. Inventory commits Reservation(orderId=O42).
3. App crashes / DB connection drops before registry marks completed.
4. Publication E1 may still appear incomplete.
5. On recovery, listener receives E1 again.
```

If `inventory` deducts stock a second time, business state is corrupted even though the recovery mechanism is doing its exact job of **reprocessing incomplete publications**. Reliable design treats re-invocation as normal and enforces deduplication inside the module owning the business logic.

## 8. Designing idempotency for re-runnable listeners

**Idempotency** means reprocessing a request with the same business identifier does not apply the state change an extra unintended time. In the stock reservation example, the key invariant is **each order has at most one valid reservation for the same reservation purpose**.

One design approach stores reservations with a unique business key such as `(orderId, purpose)`; `inventory` may use `eventId` to trace individual events, yet should not equate `eventId` with `orderId`. A single order can emit multiple event types, or a valid new reservation request might arise under a separate flow.

```text
OrderPlaced(E1, O42)
   → reserveOnce(O42) → INSERT reservation (O42, INITIAL_HOLD) → OK

OrderPlaced(E1, O42) reprocessed
   → reserveOnce(O42) → matching reservation already exists → return existing outcome

No second stock deduction occurs.
```

### 8.1. Example service and data constraints

```java
// Illustrative code inside inventory.internal
@Service
class StockReservationService {

    private final ReservationRepository reservations;
    private final StockAllocator allocator;

    StockReservationService(
            ReservationRepository reservations,
            StockAllocator allocator
    ) {
        this.reservations = reservations;
        this.allocator = allocator;
    }

    @Transactional
    public void reserveOnce(UUID orderId) {
        if (reservations.existsByOrderIdAndPurpose(
                orderId, ReservationPurpose.INITIAL_HOLD)) {
            return;
        }

        // Check stock and create reservation inside the same transaction.
        StockReservation reservation = allocator.reserve(orderId);
        reservations.save(reservation);
    }
}
```

This snippet is a **business sketch**; `ReservationRepository`, `StockAllocator`, `StockReservation`, and `ReservationPurpose` are application-defined types. Checking `existsBy...()` and then calling `save()` is **unsafe under concurrent delivery**, because two transactions can both observe no reservation yet. You need a unique constraint on the business key, appropriate locking or optimistic concurrency, and transactions protecting inventory updates.

If a unique-constraint conflict occurs because another transaction already finished, re-read the record and verify the existing reservation has the expected purpose, payload, and state. Never swallow every `DataIntegrityViolationException` and treat it as success: a constraint error could stem from a different data bug.

### 8.2. Do not swallow errors by "marking handled"

Technical failures like database timeouts usually need infrastructure visibility to schedule retries. However, **insufficient stock** can be persisted by `inventory` as a **durable business outcome** (`REJECTED_OUT_OF_STOCK`) and then allow the listener to finish normally. In that case, the publication is completed because the executing module processed the request to a valid terminal state, even though the order was not confirmed.

The distinction lies in the **contract**: callback success means "the request was processed per rules and the outcome recorded," not necessarily "stock was always reserved." If the workflow must report the result back to `order`, design an outcome event or coordinator module without introducing static cyclic dependencies between modules.

## 9. Recovering incomplete publications

A common operational task is finding publications that were recorded but never marked completed, then deciding whether to retry or investigate. The Event Publication Registry provides the basis for surfacing this state; **how you invoke management APIs for incomplete publications and trigger resubmission varies by Spring Modulith version and application configuration**.

Conceptual workflow:

```mermaid
flowchart TD
    A["Read incomplete publications"] --> B{"Safe to reprocess?"}
    B -->|Yes| C["Re-run matching listener/publication"]
    B -->|Unclear| D["Investigate logs, business data, error cause"]
    C --> E{"Listener and completion recording succeed?"}
    E -->|Yes| F["Publication completed"]
    E -->|No| G["Retain error info and next handling plan"]
    D --> G
```

To run recovery safely, verify:

1. **Is the publication truly incomplete?** Cross-check the registry, timestamps, target listener, and source transaction. Do not infer from a stale log.
2. **Did the task already produce side effects?** Sending an email, charging a payment API, or reserving stock might have succeeded before completion failed to save.
3. **Is the listener idempotent?** If not, add business keys, data reconciliation, or compensating logic before bulk replay.
4. **Is the error transient or permanent?** Database connection drops can be retried; invalid payload schemas or rule violations may require fixing the root cause.
5. **Are multiple instances recovering concurrently?** Coordination is needed so two workers do not replay simultaneously and duplicate side effects.
6. **Are retry caps and alerts defined?** Long-stuck publications need visibility and intervention; never let an infinite retry loop mask failures.

**Do not assume** the registry automatically re-runs all incomplete publications on a fixed schedule. Depending on version, dependencies, and configuration, the application may need to enable recovery explicitly or schedule jobs calling the appropriate APIs. Querying, resubmitting, and purging completed records must follow the APIs and semantics of the chosen version.

### 9.1. Cleaning up completed data

Completed publications can be retained for observability/auditing or purged according to the configured storage mode. Operational documentation must define suitable retention policies, compliance rules, and storage limits. **Never arbitrarily delete incomplete publications** simply because a record looks old: it may represent unfinished business work.

## 10. Listener completion and external side effects

For pure internal database operations, a separate transaction safeguards the listener's business outcome. However, external systems such as email, HTTP APIs, or payment gateways confirm completion differently:

```text
Listener:
  1. Sends email through provider (provider accepts).
  2. App loses connection before saving "sent" status.
  3. Publication is not marked completed.
  4. Replay → risks sending the email twice.
```

Choose a strategy based on the business effect:

| Task type | Reprocessing risk | Common mitigation |
| --- | --- | --- |
| Internal reservation write | Double stock deduction | Unique business key, locking, and transactions |
| Sending email | Duplicate notifications | Notification key, sent status, provider deduplication API if supported |
| Calling payment gateway | Double charge | Gateway-supported idempotency key, reconcile transaction before replay |
| Enqueueing follow-up job | Job lost if app crashes | Persist job/outbox in transaction; separate tracked worker sends |
| Calling non-idempotent REST API | Unknown whether prior call succeeded | Query status or run reconciliation/compensation before retry |

One reliable approach is for the listener to **persist the side-effect request to an outbox inside its transaction**; after commit, another worker processes the outbox and manages retries/idempotency independently. In that setup, "listener completed" strictly means **"delivery request safely persisted,"** while actual email arrival belongs to a separate lifecycle. This must be documented transparently in contracts and operational metrics.

If using Spring Modulith's event externalization or a separate broker, check the delivery and acknowledgment contract of that integration layer; never equate internal publication tracking with broker acknowledgments or downstream consumer outcomes.

## 11. Testing completion and recoverability

Tests that merely invoke `listener.on(event)` directly help validate business logic, yet are **insufficient** to prove after-commit timing, the registry, and completion recording work properly. At least one round of integration tests running through a real Spring context and real transactions is required.

### 11.1. Unit testing idempotency

A scenario suitable for unit or repository integration tests:

```java
// Illustrative pseudocode/JUnit: service and repository names are application-defined.
@Test
void duplicateDeliveryDoesNotCreateSecondReservation() {
    UUID orderId = UUID.randomUUID();

    reservationService.reserveOnce(orderId);
    reservationService.reserveOnce(orderId);

    assertThat(reservationRepository.countByOrderId(orderId)).isEqualTo(1);
}
```

This test is only meaningful if the repository is real or a fake verifying the actual invariant. If the implementation relies on database unique constraints or locking, write an **integration test against a compatible real database**; in-memory fakes cannot prove concurrency safety.

### 11.2. Integration test matrix

| Scenario | Expected evidence |
| --- | --- |
| Source transaction commits, listener succeeds | Reservation exists; publication to listener is recorded completed per configuration |
| Source transaction rolls back | No source data committed; after-commit listener creates no completed work |
| Listener throws technical error | Listener work not treated as done; incomplete publication is observable if registry enabled |
| Transient error fixed, then replayed | Listener completes; no extra reservation added |
| Listener creates side effect, completion unrecorded | Replay still does not duplicate business outcome |
| Two listeners on same event, one succeeds, one fails | Independent publication status observed per listener |
| Two concurrent replays | Unique constraint/idempotency still protects reservation |
| Listener swallows exception | Test catches false-success risk; fix so error propagates properly |

For asynchronous listeners, tests must **wait on a business condition with a timeout** or use dedicated event testing utilities; a fixed `Thread.sleep(...)` proves nothing and causes flaky pass/fail runs. Transaction tests need explicit commit boundaries: if the test method itself runs inside an uncommitted transaction, `AFTER_COMMIT` listeners will never fire.

### 11.3. Checking architectural boundaries

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the illustrative `@SpringBootApplication` class. This check detects modules importing internals of other modules or creating disallowed dependency cycles; **it does not verify** publication completion or retries on its own. Combine architectural checks with event-flow integration tests.

## 12. Observing and operating completion status

Successful listener invocation only holds operational value if the team can answer: **which publications are incomplete, why, how long have they been waiting, who owns them, and can they be reprocessed safely?**

### 12.1. Recommended tracking fields

| Information | Source | Purpose |
| --- | --- | --- |
| `eventId` | Event contract | Correlate processing attempts of the same event |
| `orderId` or aggregate ID | Owning business module | Look up current business state |
| `eventType` | Event type | Classify errors and handling policies |
| `targetListener` | Publication/registry | Pinpoint which consumer remains incomplete |
| `occurredAt` | Event created by publisher | Know when the business event occurred |
| `publishedAt`/`publicationDate` if available | Publication tracking | Assess backlogged publications |
| `attemptStartedAt`, `attemptFinishedAt` | Listener telemetry | Measure duration per attempt |
| `completionDate` if available | Registry | Measure latency until system-defined completion |
| `failureCategory` | Listener or infrastructure | Distinguish retryable errors from business rejections |

These field names are **observability model suggestions**, not mandatory Spring Modulith fields or a universal registry schema. In production code, use structured logging, tracing, and metrics appropriately, avoiding logging sensitive payloads or spamming exceptions inside tight retry loops.

### 12.2. Metrics to monitor

- **Count of incomplete publications**, broken down by event type, module, and target listener.
- **Age of the oldest incomplete publication**; one long-stuck publication often matters more than transient error spikes.
- **Time from publication to completion**, using semantically accurate timestamps while accounting for clock-skew limits.
- **Failure and reprocessing counts** by consumer, error type, and time.
- **Duplicate suppressions by idempotency**, to spot frequent retries or duplicate upstream emitters.
- **Business workflow state**: how long orders sit in `PENDING_STOCK`, whether reservations succeeded or rejected, rather than counting completed publications alone.

Single-method execution duration can be measured with elapsed-time/monotonic clocks; subtracting timestamps across different processes or hosts can be affected by clock skew.

### 12.3. Operational scenario example

```text
eventId=E42
eventType=OrderPlaced
aggregateId=O42
targetListener=inventory.OrderPlacedListener
publicationStatus=INCOMPLETE   # Illustrative dashboard value
failureCategory=TRANSIENT_DATABASE_ERROR
businessReservation=NOT_FOUND
action=RETRY_AFTER_DATABASE_RECOVERS
```

If a dashboard shows `businessReservation=EXISTS` while `publicationStatus=INCOMPLETE`, investigate **whether the side effect committed and failed at completion recording**. In that case, replay must pass through idempotency logic. Operators must never manually delete publications to "clean up metrics" before knowing the business outcome.

## 13. Exercise: Completing a publication after a listener failure

**Context:** `order` persists an order in `PENDING_STOCK` and emits `OrderPlaced`. `inventory` receives the event via `@ApplicationModuleListener` and reserves stock. `notification` also listens to send a receipt confirmation. The application uses an Event Publication Registry implementation aligned with the project configuration.

**Tasks:**

1. Create `OrderPlaced(eventId, orderId, occurredAt)` in `order`'s public API and publish it via `ApplicationEventPublisher`.
2. Define `StockReservationService.reserveOnce(orderId)` in `inventory`, protecting the business key with data constraints without directly updating `order`'s repository.
3. Make the `inventory` listener intentionally throw a transient error on its first execution. Observe that this listener's publication is **not marked completed** in the configured registry.
4. Verify that the `notification` listener can complete independently and is not treated as failed just because `inventory` failed.
5. Fix the error, run the recovery mechanism appropriate for your Spring Modulith version, and verify the `inventory` publication is marked completed.
6. Create a scenario where the reservation committed yet completion recording was interrupted; reprocess the same event and verify only **one reservation** exists.
7. Test a listener that does `catch (Exception)` and only logs. Explain why "swallowing exceptions" can cause a publication to be falsely marked completed.
8. Describe the outcome when the `order` transaction rolls back and when the listener rejects stock reservation due to insufficient stock.
9. Add an architecture test using `ApplicationModules.of(ShopApplication.class).verify()`, and verify that importing `order.internal.OrderRepository` from `inventory` is flagged as a violation.
10. Build a tracking summary showing incomplete publication counts, publication age, retry counts, and business reservation outcomes.

### Self-check results

| Test scenario | Correct outcome |
| --- | --- |
| Order committed, reservation succeeds | Reservation commits; corresponding publication completes |
| Order rolls back | No after-commit action executes as if the order succeeded |
| `inventory` listener hits technical error | `inventory` publication remains identifiable for recovery |
| `notification` succeeds while `inventory` fails | Both listeners' publication outcomes are independent |
| Event replayed after reservation saved | Stock is not deducted twice |
| Out of stock is a valid business result | Rejection state/outcome recorded; no infinite retry |
| Listener spawns an async task and returns | Must not be described as having completed the external side effect |

**Thought question:** "If the registry reports a publication as completed, does the system guarantee the email definitely arrived in the customer's inbox?" — **No.** That only reflects processing status within the scope observed by the registry and listener. Provider acceptance, actual delivery to the recipient address, and reading the message are separate states requiring dedicated tracking/outbox design and SLAs.

## 14. Principles to remember

1. **Source transaction completion, listener completion, publication completion, and business workflow completion are four distinct concepts.** Never infer one from another without evidence.
2. **The registry tracks publications to eligible listeners** per configured storage/settings; one listener completing does not mean other listeners completed.
3. **Listeners must report errors properly.** Swallowing exceptions or returning before work is durably secured can cause false completion.
4. **Retries do not equal exactly-once.** Failures between side effect and completion can trigger reprocessing of the same event; each module must enforce idempotency and business transactions.
5. **Separate technical errors from business outcomes.** Transient errors need recovery, while business rejections need explicit states without infinite retries.
6. **Test from transactions through the registry.** Listener unit tests check logic, yet only properly configured integration tests prove after-commit timing, completion, and recovery.
7. **Observe both publications and business state.** A "clean" publication table can still hide bugs if listeners report early success or trigger uncontrolled side effects.

Processing completion is the endpoint of an execution that is **accountable and verifiable**. When module boundaries are protected, events are tracked, and listeners reprocess safely, Spring Modulith enables asynchronous after-commit communication while keeping failures, recovery, and business state under control.

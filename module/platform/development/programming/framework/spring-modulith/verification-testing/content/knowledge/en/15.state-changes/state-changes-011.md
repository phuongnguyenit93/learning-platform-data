# Distinguishing State Changes From Event Publication in Spring Modulith

## 1. Context: Does Publishing an Event Mean Completing Business Processing?

A Spring Modulith system commonly uses application events to coordinate modules. For example, the `payments` module confirms a payment and publishes `PaymentCaptured`; the `orders` module receives the event and transitions the order status from `AWAITING_PAYMENT` to `PAID`.

You can check that `PaymentCaptured` was published. Yet **an event being published does not prove the order became `PAID`**. The listener may not have been invoked yet, may be running asynchronously, may have thrown an exception, rolled back, or only updated a read model that hasn't synchronized yet. Conversely, an order in the `PAID` state is not enough to conclude the producer published the right event for the transaction *under test*.

These are two distinct contracts:

- **Event publication contract:** the module publishes an event of the **right type, right payload, and right business timing** so other modules can react.
- **State change contract:** after the behavior and related handlers finish, the **observable business state** reaches the expected outcome along with its related invariants.

This lesson belongs to the *State change* chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The module's goal is verifying architectural boundaries with `ApplicationModules` and module dependency rules, practicing `@ApplicationModuleTest`, events, databases, and integration, and then placing those checks into CI quality gates to block regressions.

After this lesson, you will know how to:

1. Distinguish the milestones **publish → dispatch → listener execution → commit → state visible**.
2. Choose the right test when the requirement is *event was published* versus *data changed*.
3. Use `PublishedEvents` to verify event contracts and `Scenario.andWaitForStateChange(...)` to verify state contracts.
4. Analyze transactions, `@Async` / `@TransactionalEventListener` listeners, and the publication registry when investigating timeouts.
5. Design cross-module tests using public APIs without depending on internal repositories.
6. Combine event tests, state tests, architecture checks, and CI gates.

## 2. A Processing Pipeline Has Multiple Distinct Milestones

Suppose the payment service creates a capture record and publishes an event. The flow may look like this:

```mermaid
sequenceDiagram
    participant Test as Test / client
    participant Pay as payments
    participant Bus as Spring event infrastructure
    participant Handler as orders listener
    participant DB as Orders database
    participant API as OrderQueries

    Test->>Pay: capturePayment(orderId)
    Pay->>Bus: publish PaymentCaptured
    Note over Pay,Bus: Milestone A: event is published
    Bus-->>Handler: Dispatch per configuration
    Note over Handler: Milestone B: listener receives and starts
    Handler->>DB: Update order = PAID inside transaction
    Note over Handler,DB: Milestone C: write commit succeeds
    Test->>API: paymentOf(orderId)
    API->>DB: SELECT committed state
    DB-->>API: PaymentView(status = PAID)
    API-->>Test: Fresh snapshot
    Note over Test,API: Milestone D: state is observable
```

The diagram describes logical business ordering, **not implying Milestones A, B, C, and D always happen instantaneously**. With a synchronous listener, several milestones may occur in the same thread/transaction; with `@Async`, `AFTER_COMMIT`, or indirectly updated projections, they can be separated significantly in time.

| Milestone | Typical evidence | What is not yet guaranteed |
| --- | --- | --- |
| **A — publish** | An event of type `PaymentCaptured` with right data exists; test captures publication. | That appropriate listeners have finished. |
| **B — dispatch/receive** | Logs or test tools confirm the handler was invoked. | That the handler's transaction committed. |
| **C — handler commit** | Writer data committed successfully in the source database. | That every read API, cache, replica, or read model sees the new data. |
| **D — state visible** | Public query API returns `PAID` and matching invariants. | That no further transitions occur later, unless business rules guarantee it. |

**Key takeaway:** each milestone requires its own matching verification. Never use event assertions to replace state assertions, or vice versa.

### 2.1. Spring Application Events Are Not Automatically an External Queue

Spring's `ApplicationEventPublisher` is primarily an in-context event publication mechanism. Using application events **does not automatically mean** you have a durable message broker, exactly-once delivery, cross-module transactions, or guaranteed retries. Spring Modulith provides reliability features such as the Event Publication Registry and externalization capabilities, yet they depend on starters, configuration, and the version in use.

Therefore, specify accurately what kind of event a test protects: an **in-process application event**, a publication tracked by the registry, or a message delivered to an external system. These contracts are not identical.

## 3. Two Different Test Questions

Before writing a test, state a sentence in business language.

**Question 1 — event publication:** "When a payment is captured successfully, does the `payments` module publish `PaymentCaptured` carrying the right `orderId`, `transactionId`, and amount?"

This focuses on the **producer**. The test can stop after verifying the event was published. There is no need to depend on how the `orders` module persists orders if the goal is solely the event contract.

**Question 2 — state change:** "When the `orders` module receives `PaymentCaptured`, does the right order's payment status become `PAID` after the handler commits, with the transaction code and amount recorded accurately?"

This focuses on the **consumer/handler**. The test must read the updated state, not merely observe that the event arrived.

**Question 3 — end-to-end:** "When calling the real payment capture use case, is the final outcome seen through `orders`'s public API accurate?"

This requires an integration test connecting producer, dispatch, and consumer; it cannot be proven by an isolated producer test or an isolated consumer test using a synthetic event alone.

| Test level | Trigger | Observation | Regressions caught |
| --- | --- | --- | --- |
| Producer event contract | Call `payments` use case. | `PublishedEvents` or matching publication assertion mechanism. | Missing event, wrong payload, wrong correlation ID. |
| Consumer state contract | `Scenario.publish(new PaymentCaptured(...))` in `orders` module test. | `OrderQueries.paymentOf(id)` and state predicate. | Broken listener logic, missing commit, broken mapping/read API. |
| E2E/integration | Call real public capture API. | Consumer-visible state; optionally plus event evidence. | Cross-module wiring, transactions, event contract, final data. |
| Architecture verification | Analyze module model. | `ApplicationModules.of(...).verify()`. | Boundary-violating dependencies, unauthorized package/API usage. |

## 4. Illustrative Contract: Payment Event and Order State

The following types are **defined by the example application**, not built-in Spring Modulith types. Each `public` declaration belongs in **a separate Java file**:

```java
// com/example/shop/payments/events/PaymentCaptured.java
package com.example.shop.payments.events;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentCaptured(
        UUID orderId,
        String transactionId,
        BigDecimal amount,
        String currency) {}
```

```java
// com/example/shop/orders/OrderStatus.java
package com.example.shop.orders;

public enum OrderStatus {
    AWAITING_PAYMENT, PAID, PAYMENT_FAILED
}
```

```java
// com/example/shop/orders/PaymentView.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentView(
        UUID orderId,
        OrderStatus status,
        String transactionId,
        BigDecimal capturedAmount,
        String currency) {

    public boolean isCaptured() {
        return status == OrderStatus.PAID
                && transactionId != null
                && !transactionId.isBlank()
                && capturedAmount != null
                && capturedAmount.signum() > 0
                && currency != null
                && !currency.isBlank();
    }
}
```

```java
// com/example/shop/orders/OrderQueries.java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<PaymentView> paymentOf(UUID orderId);
}
```

In a concrete test, `isCaptured()` is only the **minimum condition**. To prove the exact transaction, assertions must also cross-check `transactionId`, `capturedAmount`, and `currency` against the stimulus. If business rules require the captured amount to match the order total, the API or module-internal tests need the corresponding fields and invariants.

The `PaymentCaptured` event is the `payments` module's contract; `OrderQueries` and `PaymentView` belong to the `orders` module. Each module is free to refactor its internal repositories/entities without breaking consumer tests as long as the public contract stays intact.

## 5. Testing the **Producer**: Was the Right Event Published?

Spring Modulith provides support for capturing application events published during a module test via `PublishedEvents`. Below is an example *producer contract* test: calling the business API to emit the event and filtering events by `orderId`.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class PaymentPublicationTests {

    @Autowired PaymentApplicationService payments;
    @Autowired PaymentFixture fixture;

    @Test
    void capturePublishesTheExpectedEvent(PublishedEvents events) {
        UUID orderId = fixture.paymentReadyAndCommit();
        BigDecimal amount = new BigDecimal("125000.00");

        payments.capture(orderId, "TX-601", amount, "VND");

        assertThat(events.ofType(PaymentCaptured.class)
                .matching(PaymentCaptured::orderId, orderId))
                .anySatisfy(event -> {
                    assertThat(event.transactionId()).isEqualTo("TX-601");
                    assertThat(event.amount()).isEqualByComparingTo(amount);
                    assertThat(event.currency()).isEqualTo("VND");
                });
    }
}
```

`PaymentApplicationService`, `PaymentFixture`, and `capture(...)` are illustrative application components. `PublishedEvents.ofType(...).matching(...)` selects matching events within test scope. If the application publishes events in an asynchronous phase **after** the use case returns, the test must use an event-waiting mechanism matching its Spring Modulith version rather than assuming the publication appears immediately.

**What this test proves:** at least one matching `PaymentCaptured` event was observed when the test checked, carrying the fields asserted. It **does not prove** `orders` handled the event or that `orders`'s database committed. Furthermore, `anySatisfy` accepts one or more matching events; if the contract requires **exactly one publication**, assert the count and prevent unrelated setup events from polluting the result.

### 5.1. Event Payload Is a Contract, Not Consumer State

Suppose `orders` is still `AWAITING_PAYMENT`. The event publication test can still pass if `payments` published properly. There is **no contradiction**: publishing the event is the producer's responsibility, while updating state is the consumer listener's responsibility.

Conversely, if `orders` is directly mutated to `PAID` without any `PaymentCaptured`, a state test can pass while the producer event contract is violated. Thus, the two tests are not redundant.

## 6. Testing the **Consumer**: Did the Event Cause a Real State Change?

In an `orders` module test, create a committed `AWAITING_PAYMENT` order and publish `PaymentCaptured` as the stimulus. Then wait for the right domain snapshot via the public query API.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class PaymentStateChangeTests {

    @Autowired OrderQueries orders;
    @Autowired OrderFixture fixture;

    @Test
    void capturedPaymentChangesTheOrderState(Scenario scenario) {
        UUID orderId = fixture.awaitingPaymentAndCommit();
        BigDecimal amount = new BigDecimal("125000.00");

        assertThat(orders.paymentOf(orderId))
                .get()
                .extracting(PaymentView::status)
                .isEqualTo(OrderStatus.AWAITING_PAYMENT);

        scenario.publish(new PaymentCaptured(
                        orderId, "TX-602", amount, "VND"))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forStateChange(
                        () -> orders.paymentOf(orderId),
                        value -> value.filter(PaymentView::isCaptured)
                                      .isPresent())
                .andVerify(value -> {
                    PaymentView paid = value.orElseThrow();

                    assertThat(paid.orderId()).isEqualTo(orderId);
                    assertThat(paid.status()).isEqualTo(OrderStatus.PAID);
                    assertThat(paid.transactionId()).isEqualTo("TX-602");
                    assertThat(paid.capturedAmount())
                            .isEqualByComparingTo(amount);
                    assertThat(paid.currency()).isEqualTo("VND");
                });
    }
}
```

In this example, `OrderFixture` is an application-implemented helper. The name `awaitingPaymentAndCommit()` requires **genuinely committing** before the listener runs in another transaction; calling `saveAndFlush(...)` inside an uncommitted test transaction is insufficient.

The test spells out each step clearly:

1. **Arrange:** the order is persisted in `AWAITING_PAYMENT` and read back to confirm.
2. **Stimulate:** `Scenario.publish(...)` sends `PaymentCaptured` into the test context's event infrastructure.
3. **Await:** `Supplier` reads state via `OrderQueries.paymentOf(orderId)` on each observation.
4. **Predicate:** `PaymentView::isCaptured` returns true only when status and core fields are valid.
5. **Verify:** assertions cross-check the exact `orderId`, transaction, amount, and currency of the event.
6. **Timeout:** if the expected snapshot does not appear within the limit, the test fails. 5 seconds is illustrative.

**Module scope note:** `@ApplicationModuleTest` does not bootstrap every module by default. Consumer tests require the real event listener in the test context, while triggering `Scenario.publish(...)` directly **does not verify** that the production producer actually emits the event at the right time. To prove the full flow, add an integration test.

### 6.1. Why Not Just Wait for an Event to Appear?

This approach tests a different condition:

```text
Stimulus -> event published -> assert event type
```

It answers "did the system publish the event?", not "did the listener update the order?" For state changes, the test needs the read path as well:

```text
Stimulus -> event dispatch -> listener -> commit
         -> OrderQueries.paymentOf(orderId) -> predicate -> assertion
```

A listener may have **received** the event yet written nothing, or written and rolled back. Event assertions cannot see those faults.

## 7. Event Publication, Listener Invocation, and Database Commit

Spring's listener mechanics heavily determine which milestones are synchronous.

### 7.1. Synchronous Listener Under Default Dispatch

A standard `@EventListener` is processed synchronously by the default event multicaster unless async is configured elsewhere. When the listener updates and commits before publish returns, tests may see new state immediately. However, this depends on transaction boundaries: a handler running **inside the publisher's transaction** can perform updates while the transaction still has not committed when `publishEvent(...)` returns.

Thus, even for synchronous listeners, the critical question is **when the reader sees the commit**, not merely "same thread or different thread".

### 7.2. Asynchronous Listener

When `@Async` is enabled and configured, the listener can execute on a worker thread:

```java
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;

@Async
@EventListener
public void on(PaymentCaptured event) {
    orderPaymentService.markPaid(
            event.orderId(), event.transactionId(),
            event.amount(), event.currency());
}
```

This is an illustrative method body inside a Spring bean; `orderPaymentService` is a domain bean. Here `publishEvent(...)` can return before the handler starts or finishes. The publisher's transaction does not automatically propagate across threads. Use state-waiting tests instead of immediate assertions or fixed `Thread.sleep(...)`.

### 7.3. Post-Commit Listener

Another example:

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Async
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(PaymentCaptured event) {
    orderPaymentService.markPaid(
            event.orderId(), event.transactionId(),
            event.amount(), event.currency());
}
```

An `AFTER_COMMIT` listener is invoked only after the commit phase of the transaction that published the event, per Spring semantics. Without a transaction, the listener does not run by default unless `fallbackExecution` is configured accordingly. The handler's order update requires its own explicit write transaction, especially when running after the publisher's transaction or on an async thread.

Spring Modulith also offers `@ApplicationModuleListener` supporting module-oriented listener semantics. When using it, verify the transaction/async semantics for **your project's Spring Modulith version** rather than assuming every annotation shares identical execution timing.

| Configuration | When publish returns, can we assume state committed? | Testing direction |
| --- | --- | --- |
| Synchronous listener, update and commit completed | Possibly, if contract/transaction constraints truly guarantee it. | State assertion or scenario depending on goal. |
| `@Async @EventListener` | No. | Wait for state via query API. |
| `@TransactionalEventListener(AFTER_COMMIT)` | Not from publish returning alone. | Ensure originating transaction commits, then observe writer state. |
| Event externalized via broker | No; also depends on externalization and external consumer. | Test publisher/externalizer and consumer/E2E separately. |

## 8. What the Event Publication Registry Is—and Is Not

Spring Modulith includes an **Event Publication Registry** to track publications for listeners supporting the publication mechanism, identifying incomplete publications and enabling configured reprocessing strategies.

Concepts to keep distinct:

- **Event published:** the application emitted the publication via the event infrastructure.
- **Publication recorded:** the registry stored publication metadata per configuration; durability depends on implementation/persistence.
- **Publication completed:** the registry marked the publication as processed according to listener/publication-tracking rules.
- **Business state visible:** the consumer's read API returns the expected state after relevant updates have committed and become readable.

**A publication marked completed is not universal proof that business data across every module or external service has converged.** For instance, a listener might merely forward work to another queue while downstream final state is not yet formed. Conversely, when a listener directly updates a DB and marks completion post-commit, the milestones may sit close together, yet must be verified against the actual design.

Comparison table:

| Evidence | What it can prove | What not to over-infer |
| --- | --- | --- |
| Event appears in test `PublishedEvents` | Matching event was published in the test context. | That the listener committed state. |
| Publication record exists in registry | System tracked a publication per configuration. | That every consumer processed the payload. |
| Registry marks publication completed | Publication/listener work finished per tracking mechanism. | That all read models, replicas, or downstream systems reflect final state. |
| `OrderQueries` returns `PAID` snapshot for right ID | Reader sees the corresponding business state. | That event wasn't duplicated or free of other side effects. |
| Registry still has incomplete publications | Need to investigate processing/retry status. | That business state certainly didn't change; completion marking itself may have failed. |

**Do not** write a test asking only "is the registry still pending?" to replace `PaymentView.isCaptured()`. The two checks inspect different layers. Nor should `PAID` status alone be used to conclude the publication registry has no incomplete entries.

### 8.1. Retries, Duplicate Events, and At-Least-Once

If incomplete publications are reprocessed, a listener may receive the same event more than once. Design must account for **idempotency**, such as using `transactionId`/event ID as a business key, unique constraints, or optimistic locking to avoid creating two receipts or charging twice.

A test checking only that the final order is `PAID` can miss **two ledger entries** created by a replayed event. Write dedicated tests verifying side-effect invariants after both the initial run and replay have completed. Never use the pre-existing `PAID` status as a signal that replay finished.

## 9. `Scenario` Wait Conditions vs. Publication Assertions

For state changes, `Scenario.andWaitForStateChange(...)` pairs a **read source** with a **predicate**.

```java
scenario.publish(new PaymentCaptured(orderId, "TX-603", amount, "VND"))
        .andWaitForStateChange(
                () -> orders.paymentOf(orderId),
                state -> state.filter(PaymentView::isCaptured).isPresent())
        .andVerify(state -> assertThat(state).isPresent());
```

Common design mistakes:

| Check | Potential flaw | Fix aligned with contract |
| --- | --- | --- |
| Only `assertThat(events...).isNotEmpty()` | Passes even if consumer never processes. | Add a state contract test. |
| `state -> state.isPresent()` | `Optional.of(AWAITING_PAYMENT)` already existed before the event. | Predicate requires `PAID` and invariants. |
| `oldEntity::isPaid` | Reads a stale JPA object retained beforehand. | Supplier invokes query service on every poll. |
| `Thread.sleep(1000)` then assert | Flaky if handler is slower, wasteful if finished early. | Conditional wait with a finite timeout. |
| Wait for right event type without checking ID | Another test's event may be counted accidentally. | Filter by `orderId`/correlation ID. |
| Wait for `PAID` while ignoring amount/reference | Status enum right, domain data wrong. | Assertions cross-check payload against snapshot. |

A **state-change timeout** only tells you the predicate did not become true within the wait limit. By itself, it does not answer whether the event was published properly. Gather evidence across producer, listener, transaction, and reader.

## 10. When You Only Want to Test Events: Don't Force It Into a State Change

Not every event directly causes a database change in the same module. An event might be an audit notification, a publication for an external system, or an email trigger. In those scenarios, forcing a test into "wait for a state field to change" can make the test assert an implementation detail outside the contract.

Instead, pick the right evidence:

- **Producer publishes event:** `PublishedEvents` or `Scenario`'s event-waiting step where appropriate.
- **Handler updates aggregate:** `Scenario.andWaitForStateChange(...)` on a public read API.
- **Consumer publishes a follow-up event:** verify the consumer's output event; if state also matters, test separately.
- **Externalization:** verify at the external system's publication/message boundary.
- **No event published when condition is invalid:** verify *absence of matching publication* after synchronous behavior and a clear synchronization point; avoid negative assertions at an arbitrary time when async work might still be running.

Tests should stay faithful to the **business goal** rather than forcing an API just because it appears in the state-testing chapter.

## 11. When You Only Want to Test State: You Don't Always Need to Observe Events

An `Order.markPaid(...)` aggregate test can verify domain rules without Spring's event infrastructure. For example:

```java
@Test
void markingPaymentUpdatesOrderInvariant() {
    Order order = OrderFixtures.awaitingPayment(amount, "VND");

    order.markPaid("TX-604", amount, "VND");

    assertThat(order.isPaid()).isTrue();
    assertThat(order.paymentReference()).isEqualTo("TX-604");
}
```

`Order`, `OrderFixtures`, and the methods here are **hypothetical** domain APIs. This is a **unit test**, serving a different purpose from event publication tests. If you break the handler so it never receives events, the unit test still passes: it only protects state-transition logic **when the method is invoked**.

Through layering, a well-structured suite pinpoints whether a fault lies in business rules, producer event contract, listener wiring, transactions, or read adapters—instead of lumping everything into a hard-to-diagnose E2E test.

## 12. End-to-End Integration Tests Without Mixing Responsibilities

When the goal is "a real capture leads to a PAID order", an integration test can invoke the producer's business API and wait for consumer state:

```java
// Pseudocode illustrating how to structure an integration test
// with producer, listener, and query API all present in the test context.

UUID orderId = fixture.prepareOrderAndPaymentAndCommit();
BigDecimal amount = new BigDecimal("125000.00");

scenario.stimulate(
        () -> paymentApplicationService.capture(
                orderId, "TX-605", amount, "VND"))
        .andWaitForStateChange(
                () -> orderQueries.paymentOf(orderId),
                view -> view.filter(PaymentView::isCaptured).isPresent())
        .andVerify(view -> {
            PaymentView result = view.orElseThrow();
            assertThat(result.transactionId()).isEqualTo("TX-605");
            assertThat(result.capturedAmount())
                    .isEqualByComparingTo(amount);
        });
```

This is an **illustrative integration pattern**; you must configure transactional semantics for `capture(...)`, full listener bootstrapping, and required dependencies. If `capture(...)` is called inside a transaction rolled back by the test, an `AFTER_COMMIT` listener may never run.

Why does this test differ from the consumer test in Section 6?

- Consumer test **publishes the event directly**: verifies the receiving module handles the event contract.
- E2E test **calls the real use case**: verifies producer emission, dispatch, and consumer state update together.
- Producer publication test verifies **the event's payload** right at the source.

Keep both focused tests and critical E2E tests. When an E2E test fails, smaller tests isolate the fault: producer failed to publish, wrong payload, listener failed to update, transaction rolled back, or stale reader.

## 13. Transaction Visibility: Event Exists Yet State Remains Stale

In `@ApplicationModuleTest` or integration tests, a common reason for "event published yet state unchanged" is **transaction visibility**.

### 13.1. `saveAndFlush` Does Not Equal Commit

```java
repository.saveAndFlush(order); // SQL may be flushed.
```

This call **does not guarantee the transaction committed**. A listener on another thread/transaction may not see the record yet; an `AFTER_COMMIT` listener also depends on the originating transaction actually committing. Fixtures should create data and commit at the right boundary before an asynchronous scenario observes it.

### 13.2. JPA First-Level Cache and Long-Lived Read Transactions

If a supplier uses a previously retained entity:

```java
Order cached = orderRepository.findById(orderId).orElseThrow();

scenario.publish(event)
        .andWaitForStateChange(cached::isPaid, paid -> paid);
```

then repeated callbacks keep reading the **same stale object**. Even when calling `findById(...)` again inside the same JPA persistence context, the provider may return the managed entity. Under snapshot isolation, a long-running read transaction can also miss commits from other transactions.

Read fresh snapshots via a query service with appropriate transactions/isolation:

```java
scenario.publish(event)
        .andWaitForStateChange(
                () -> orderQueries.paymentOf(orderId),
                view -> view.filter(PaymentView::isCaptured).isPresent())
        .andVerify(view -> assertThat(view).isPresent());
```

A public API protects **module boundaries**, yet does not by itself clear caches or open new transactions. The real adapter must ensure reads can observe fresh commits, without holding stale JPA contexts or reading unexpected lagging replicas.

### 13.3. Two Different Waiting Strategies

When the listener writes `PAYMENT_FAILED` as a terminal state, waiting only for `PAID` can time out even though business processing ended in rejection. You can wait for either terminal state, then assert success:

```java
scenario.publish(event)
        .andWaitForStateChange(
                () -> orderQueries.paymentOf(orderId),
                view -> view.filter(v ->
                        v.status() == OrderStatus.PAID
                        || v.status() == OrderStatus.PAYMENT_FAILED
                ).isPresent())
        .andVerify(view ->
                assertThat(view.orElseThrow().status())
                        .isEqualTo(OrderStatus.PAID));
```

Apply this only if `PAYMENT_FAILED` is truly terminal in the workflow. If retries can turn a transient error into success, stopping early is inappropriate.

## 14. Cross-Check Case: Publication and State Yield Different Outcomes

The table below supports **two-dimensional diagnosis**, instead of inferring everything solely from events:

| Event publication test | State change test | Likely interpretation |
| --- | --- | --- |
| PASS | PASS | Producer publishes properly; consumer also produces expected state in its respective tests. |
| PASS | FAIL/timeout | Producer emitted event, yet consumer may lack handler, rolled back, read stale data, or used a wrong predicate. |
| FAIL | PASS when consumer test publishes event directly | Listener handles valid events, yet real producer may not be emitting correctly. |
| FAIL | PASS while E2E still shows right state | State may be updated via another path, publication assertion filtered wrong, or event contract is missing. |
| PASS | `PAYMENT_FAILED` state | Event was published; consumer processed it and reached business failure. |
| Registry shows incomplete | `PAID` state | Investigate completion-marking/retry mechanics; do not assume state wasn't written. |
| Registry reports completed | Read model still stale | Consumer projection may update with lag or publication completion only covers one hop. |

**Limitation of this table:** producer tests and consumer tests may use different fixtures/test contexts. Two separate PASS results do not prove every runtime link works together; E2E/integration tests remain essential to protect full-flow paths.

### 14.1. Realistic Failure Scenario

Suppose the event appears in `PublishedEvents` and the listener logs "processed", yet `OrderQueries.paymentOf(id)` keeps returning `AWAITING_PAYMENT`. Investigate in order:

1. Does the payload carry the exact `orderId` and `transactionId` the test is reading?
2. Is the listener bootstrapped in the test context and receiving **the right event class**?
3. Is the listener running async or after-commit; did the publisher transaction commit?
4. Does the state-writing service have a proper transaction; any exceptions or rollbacks?
5. Does the primary database show `PAID` or still `AWAITING_PAYMENT`?
6. If DB is right, does the reader have stale cache, snapshot, read replica, or broken query mapping?
7. Does the predicate test the business target, or demand an unreachable value?
8. Is the timeout grounded in valid latency, not too short for CI?

If the event test FAILS, investigate the producer side first. If the event PASSES and DB never changed, focus on listener/transactions. If DB changed and queries see stale state, focus on visibility/read adapters. This is the practical payoff of **separating event publication from state change**.

## 15. Protecting Module Boundaries When Writing Both Test Types

A common trap is using another module's repository to "add extra proof" that an event was processed:

```java
// Anti-pattern if this code resides outside the orders module:
import com.example.shop.orders.internal.OrderRepository;

@Autowired OrderRepository repository;

assertThat(repository.findById(orderId).orElseThrow().getStatus())
        .isEqualTo(OrderStatus.PAID);
```

Then the test depends on internal persistence, may violate Spring Modulith rules, and fails to verify the public query API contract. Use `OrderQueries.paymentOf(orderId)` exposed by `orders`, or place persistence tests inside **the owning module itself** if the goal is mapping/internal state.

For event contracts located in a subpackage, expose them with a named interface:

```java
// File: com/example/shop/payments/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.payments.events;
```

And in the `orders` module, constrain allowed dependencies:

```java
// File: com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payments::events")
package com.example.shop.orders;
```

`payments::events` is only an example; it must match actual module and named interface names. Consumer tests need the public event contract, not the producer's internal repositories or payment services.

Separate architecture verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithBoundariesTests {

    @Test
    void dependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is a hypothetical application class. `ApplicationModules.verify()` checks the dependency graph and exposure/allowed-dependencies rules. It **does not** replace event, state, or transaction tests; conversely, passing event/state tests do not guarantee the architecture lacks boundary-violating imports.

## 16. Quality Gate in CI: Do Not Substitute One Test for Another

A balanced verification pipeline for pull requests:

1. **Architecture:** `ApplicationModules.of(...).verify()` to catch invalid dependencies between modules.
2. **Producer publication:** `@ApplicationModuleTest` verifying `PaymentCaptured` is published with the right payload.
3. **Consumer state:** `@ApplicationModuleTest` + `Scenario.andWaitForStateChange(...)` verifying `orders`'s snapshot transitions to `PAID` and satisfies invariants.
4. **Failure and retry:** verify `PAYMENT_FAILED`, rollbacks, duplicate events/idempotency, and cases where the publisher must not emit when business preconditions fail.
5. **Integration/E2E as needed:** invoke real use cases, covering listeners, DB, async executors, registry, or brokers depending on architecture.
6. **Reporting:** timeouts, failed assertions, or dependency violations must fail CI; retain correlation ID logs and final state for investigation.

Example Gradle project with JUnit tests configured in the `test` task:

```bash
./gradlew test
```

If integration tests run in a separate task, add that task to the pipeline. Do not assume all integration tests execute via `test`.

**A solid quality gate does not just ask "was an event emitted?"** It also asks whether the expected state is observable after commit, whether its contents are accurate, and whether code respects module APIs. Each question relies on different evidence, and a defect may surface in only one layer.

## 17. Practice Exercises

**Exercise A — Publication does not imply state:** write a producer test using `PublishedEvents` for `PaymentCaptured`, then temporarily disable `orders`'s listener in the exercise. Confirm the event test can still PASS while the state test times out. Re-enable the listener afterward.

**Exercise B — State does not imply publication:** create a consumer test publishing `PaymentCaptured` directly via `Scenario.publish(...)` and waiting for `PAID`. Temporarily edit the producer's `PaymentApplicationService` on a practice branch to skip publishing the event. Analyze why the consumer test can still PASS; add a producer test to catch the bug.

**Exercise C — Wrong payload:** make the producer emit an event with the right `orderId` yet wrong `transactionId` or amount. Write assertions on `PublishedEvents` and `PaymentView`; compare which failure triggers first and why both pieces of evidence are needed.

**Exercise D — Post-commit transaction:** have a listener use `@TransactionalEventListener(AFTER_COMMIT)` and trigger the stimulus inside a test transaction that rolls back. Observe publication and state under differing transaction setups; then arrange for the originating transaction to genuinely commit.

**Exercise E — Listener receives event then rolls back:** make the handler throw an exception before commit on an exercise branch. Verify the event may have been published while the state reader never sees `PAID`. Inspect logs and rollback evidence.

**Exercise F — Registry and replay:** in a project with Event Publication Registry enabled, inspect incomplete/completed publication status using project-provided tools. Reprocess an incomplete event and verify idempotency: no second receipt or ledger entry is created. Never rely solely on an existing `PAID` status to claim replay finished.

**Exercise G — Dependency direction:** keep `payments.events` as a named interface and restrict `orders` to depend only on the required event contract. Try importing a `payments.internal` repository into `orders` and run `ApplicationModules.verify()`; fix and revert the experimental change.

**Exercise H — E2E:** call the real public capture use case; wait for `PAID` via `orders.OrderQueries`. Compare against standalone producer/consumer tests to confirm which link each test protects.

**Passing criteria:** you can explain with examples why publishing an event does not prove a state change; pinpoint commit/visibility milestones; separate event assertions from state assertions; link them with correlation IDs; and configure CI to block both behavioral regressions and architectural violations.

## 18. Takeaways and References

**Event publication is an announced event; state change is an updated, readable business outcome.** Between them lie dispatch, listeners, transactions, commits, caches, and sometimes read models or brokers. A publication check never replaces a state check; likewise, a valid final state alone never proves the event contract was emitted accurately.

For Spring Modulith applications, choose `PublishedEvents` to protect **producer contracts**, choose `Scenario.andWaitForStateChange(...)` to protect **consumer state**, combine integration tests to protect end-to-end flows, and always run `ApplicationModules.verify()` to preserve module boundaries. These complementary verification layers form a CI quality gate capable of diagnosing and preventing regressions.

References:

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`, and testing events/state.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publication, listeners, Event Publication Registry, and reprocessing.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and dependency rules.
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html): publishing and handling application events in the application context.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener`, `AFTER_COMMIT`, and `fallbackExecution`.
- [Spring Framework — Scheduling and Asynchronous Execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Async` and configuring asynchronous execution.

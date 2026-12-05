# Handling Duplicate Events in Assertions

## Learning Objectives

In the **Event assertions** chapter of the **Spring Modulith Verification & Testing** module, checking that an event "exists" is not enough to catch **duplicate events** (events published or processed more times than the contract allows). In particular, a payment may be resent due to a retry, a listener may be re-invoked after an error, and one event may be dispatched to multiple distinct listeners. Each situation has a different counting unit and right condition.

After this lesson, you can:

- Distinguish **duplicate publish**, **duplicate delivery**, **repeated listener execution**, and **duplicate side effects**.
- Choose an appropriate correlation/idempotency key, such as `paymentId` or `eventId`, rather than looking only at the event type.
- Use `@ApplicationModuleTest`, `PublishedEvents.ofType(…)`, `matching(…)`, `hasSize(…)`, and AssertJ to verify **0/1/N events**.
- Write tests that catch **one payment published twice**, while **two independent payments** are not treated as duplicates.
- Test a consumer that receives an event twice yet creates only **one business outcome**, without equating callback count with side-effect count.
- Recognize the limitations of immediate assertions when `@Async`, `AFTER_COMMIT`, retries, or the Event Publication Registry are involved.
- Combine event testing with `ApplicationModules.verify()` and CI quality gates to prevent behavioral regressions and module boundary violations.

## 1. "Duplicate Event" Must Be Defined by the Contract

Suppose the `payments` module accepts a payment and publishes `PaymentAccepted`. There are several ways "twice" can occur:

| Phenomenon | Example | Is it necessarily a bug? |
| --- | --- | --- |
| **Duplicate publish** | Service calls `publishEvent` twice for the same `paymentId` when the contract allows only once | **Yes**, if each payment must be published only once within test scope |
| **Two valid events** | Two different `paymentId` values both have `amount = 100000` | **No**, because they are two independent transactions |
| **Redelivery** | System delivers the same event to a listener again after a retry | Not necessarily; consumers typically must tolerate redelivery |
| **Duplicate side effect** | Listener creates two invoices for the same `paymentId` | **Yes**, if the business rule specifies only one invoice |
| **Fan-out** | One event is received by two different listeners | No; multiple listeners do not mean the publisher emitted twice |
| **Registry records multiple publications** | Event is tracked for different target listeners | Not necessarily; the counting unit is publications per listener |

**The first question of a test** is not "how many objects of the same class exist?", but rather:

> For **which transaction**, within **which processing window**, are we counting **publish calls, listener deliveries, or business outcomes**?

In this lesson we pick two independent contracts:

1. **Publisher:** A successfully accepted `paymentId` publishes **exactly one** `PaymentAccepted`; retries with the same ID and data publish no additional event.
2. **Consumer:** If the same `PaymentAccepted` is delivered twice, the listener creates only **one receipt record** and publishes only one `ReceiptPrepared`.

Do not use a single count to prove both contracts.

## 2. Why hasSize(1) Matters More Than Existence Checks

With `PublishedEvents`, the following check only confirms at least one matching event:

```java
assertThat(events.ofType(PaymentAccepted.class)
        .matching(e -> paymentId.equals(e.paymentId())))
        .isNotEmpty();
```

If the service emits **two** events with the same `paymentId`, that assertion still passes. When the contract requires exactly one event, write:

```java
var acceptedForPayment = events.ofType(PaymentAccepted.class)
        .matching(e -> paymentId.equals(e.paymentId()));

assertThat(acceptedForPayment).hasSize(1);
```

`hasSize(1)` catches both failure modes:

- **Missing event:** count is 0.
- **Duplicate publish:** count is greater than 1.

Also inspect the **payload** to catch an event with the right ID but wrong amount or order ID:

```java
assertThat(acceptedForPayment)
        .hasSize(1)
        .allSatisfy(e -> {
            assertThat(e.paymentId()).isEqualTo(paymentId);
            assertThat(e.orderId()).isEqualTo(orderId);
            assertThat(e.amount())
                    .isEqualByComparingTo(expectedAmount);
        });
```

**Never use only `allSatisfy(…)`:** on an empty collection, checking "every element satisfies" can pass with zero events. Pairing it with `hasSize(1)` verifies both existence **and** uniqueness.

### 2.1. Count by the Right Business Key

Inappropriate example:

```java
assertThat(events.ofType(PaymentAccepted.class)).hasSize(1);
```

If a test has two different payments, the valid total count is 2 and that assertion will fail for the wrong reason. Conversely, checking only `hasSize(2)` across the entire set can pass even if both events belong to one `paymentId` while the other payment emitted none.

Always **filter by correlation key before asserting counts**. Only use a total-count assertion when the total itself is part of that test's contract.

## 3. Diagram Distinguishing Duplicate Publishing and Duplicate Processing

```mermaid
flowchart TD
    A["PaymentService.accept(paymentId)"] --> B{"Payment ID already recorded?"}
    B -->|"No"| C["Record payment"]
    C --> D["publish PaymentAccepted once"]
    B -->|"Exists, same payload"| E["Do not publish again"]
    B -->|"Exists, different payload"| F["Reject with key conflict error"]
    D --> G["ReceiptListener"]
    G --> H{"Receipt for paymentId already exists?"}
    H -->|"No"| I["Create ReceiptDraft + publish ReceiptPrepared"]
    H -->|"Yes"| J["Do not create duplicate side effect"]
    K["Event redelivered"] --> G
```

From the diagram, there are **two deduplication points**:

- **Publishing side:** idempotency check on the payment-acceptance command.
- **Receiving side:** idempotency check on the receipt-creation effect.

Even when the publisher tries to prevent duplicate publishes, the consumer **must still** handle redelivered events because retries or redeliveries can occur at other layers.

## 4. Hands-on Spring Modulith Example

The example uses Java 17+, Spring Boot, Spring Modulith, JUnit Jupiter, and AssertJ. To stay focused on event assertions, stores use `ConcurrentHashMap` instead of a real database. The end of the lesson clearly distinguishes the limitations of this approach.

Maven dependency in test scope (manage Spring Modulith version via a BOM compatible with your project's Spring Boot version):

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

We place the illustrative classes in package `com.example.shop.payments` so `@ApplicationModuleTest` can bootstrap the current module. In production, the receipt-creating listener may reside in a `receipts` module; in that case, write a separate consumer module test or use an integration test starting the required modules.

### 4.1. PaymentAccepted and ReceiptPrepared Events

File `src/main/java/com/example/shop/payments/PaymentAccepted.java`:

```java
package com.example.shop.payments;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentAccepted(
        UUID paymentId,
        UUID orderId,
        BigDecimal amount) {
}
```

File `src/main/java/com/example/shop/payments/ReceiptPrepared.java`:

```java
package com.example.shop.payments;

import java.util.UUID;

public record ReceiptPrepared(
        UUID paymentId,
        UUID orderId,
        String templateCode) {
}
```

`paymentId` is the logical key used to identify **the same payment across retries**. `orderId` identifies the related order, yet one order can have multiple payment attempts, so **do not automatically** use `orderId` instead of `paymentId` as an idempotency key.

### 4.2. Demo Store Detecting Duplicate Payment Commands

File `PaymentStateStore.java`:

```java
package com.example.shop.payments;

import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class PaymentStateStore {

    private final ConcurrentMap<UUID, PaymentAccepted> accepted =
            new ConcurrentHashMap<>();

    public boolean recordIfAbsent(PaymentAccepted candidate) {
        PaymentAccepted previous = accepted.putIfAbsent(
                candidate.paymentId(), candidate);

        if (previous != null && !previous.equals(candidate)) {
            throw new IllegalArgumentException(
                    "paymentId is already used with different data");
        }

        return previous == null;
    }

    public void remove(UUID paymentId) {
        accepted.remove(paymentId);
    }
}
```

When `paymentId` is new, `recordIfAbsent` returns `true`. If an event has the same ID and same payload as before, it returns `false`. If the same ID arrives with different data, the service raises an error instead of treating two incompatible commands as a valid retry.

`ConcurrentHashMap.putIfAbsent` is atomic **within one process**. However, writing to the map and publishing in a separate step is **not an atomic transaction**: if the process fails after updating the map but before publishing, the event can be lost. This model illustrates assertions, not a production event-delivery guarantee.

### 4.3. Service Publishing the Event on First Acceptance

File `PaymentService.java`:

```java
package com.example.shop.payments;

import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    private final PaymentStateStore state;
    private final ApplicationEventPublisher publisher;

    public PaymentService(
            PaymentStateStore state,
            ApplicationEventPublisher publisher) {
        this.state = state;
        this.publisher = publisher;
    }

    public void accept(
            UUID paymentId,
            UUID orderId,
            BigDecimal amount) {

        Objects.requireNonNull(paymentId, "paymentId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(amount, "amount");

        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                    "amount must be positive");
        }

        var event = new PaymentAccepted(
                paymentId, orderId, amount);

        if (state.recordIfAbsent(event)) {
            publisher.publishEvent(event);
        }
    }
}
```

Service contract:

1. First valid call to `accept(paymentId, orderId, amount)`: records and publishes **one** `PaymentAccepted`.
2. Repeat call with exact same `paymentId`, `orderId`, and `amount`: publishes no extra event.
3. Repeat call with same ID but different amount/order: rejects due to conflict.
4. Invalid payment amount: neither records nor publishes an event.

The example uses `record.equals` to compare payloads, so `BigDecimal` values with different scales are considered distinct. If the business treats `100.0` and `100.00` as the same value, implement a policy **normalizing amounts before storing/comparing keys**, rather than silently changing assertions to mask discrepancies in stored data.

### 4.4. Listener Receiving Duplicate Events Without Creating Duplicate Side Effects

File `ReceiptDraft.java`:

```java
package com.example.shop.payments;

import java.util.UUID;

public record ReceiptDraft(
        UUID paymentId,
        UUID orderId,
        String templateCode) {
}
```

File `ReceiptStore.java`:

```java
package com.example.shop.payments;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class ReceiptStore {

    private final ConcurrentMap<UUID, ReceiptDraft> receipts =
            new ConcurrentHashMap<>();

    public boolean insertIfAbsent(ReceiptDraft draft) {
        return receipts.putIfAbsent(
                draft.paymentId(), draft) == null;
    }

    public Optional<ReceiptDraft> findByPaymentId(UUID paymentId) {
        return Optional.ofNullable(receipts.get(paymentId));
    }

    public void remove(UUID paymentId) {
        receipts.remove(paymentId);
    }
}
```

File `ReceiptListener.java`:

```java
package com.example.shop.payments;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class ReceiptListener {

    private final ReceiptStore receipts;
    private final ApplicationEventPublisher publisher;

    public ReceiptListener(
            ReceiptStore receipts,
            ApplicationEventPublisher publisher) {
        this.receipts = receipts;
        this.publisher = publisher;
    }

    @EventListener
    public void on(PaymentAccepted event) {
        var draft = new ReceiptDraft(
                event.paymentId(),
                event.orderId(),
                "PAYMENT_ACCEPTED");

        if (receipts.insertIfAbsent(draft)) {
            publisher.publishEvent(new ReceiptPrepared(
                    draft.paymentId(),
                    draft.orderId(),
                    draft.templateCode()));
        }
    }
}
```

This listener uses a **synchronous** `@EventListener` with the default event multicaster configuration. Publishing the same `PaymentAccepted` twice invokes the listener twice, yet `ReceiptStore` only permits creating one `ReceiptDraft`, so `ReceiptPrepared` is published only once. Do not describe this as "the listener only ran once"; the listener may have **run twice**, while the **business outcome** is unique.

In environments using `@Async`, `@TransactionalEventListener`, or `@ApplicationModuleListener`, completion timing differs from this example; how to wait is covered later.

## 5. Complete Test: Catching Duplicate Publishes and Duplicate Side Effects

Create `src/test/java/com/example/shop/payments/PaymentDuplicateEventTests.java`:

```java
package com.example.shop.payments;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class PaymentDuplicateEventTests {

    @Autowired
    PaymentService payments;

    @Autowired
    PaymentStateStore state;

    @Autowired
    ReceiptStore receipts;

    @Autowired
    ApplicationEventPublisher publisher;

    private final List<UUID> paymentIds = new ArrayList<>();

    private UUID newPaymentId() {
        UUID paymentId = UUID.randomUUID();
        paymentIds.add(paymentId);
        return paymentId;
    }

    @AfterEach
    void cleanup() {
        for (UUID paymentId : paymentIds) {
            state.remove(paymentId);
            receipts.remove(paymentId);
        }
    }

    @Test
    void publisherEmitsOnceForRepeatedPaymentId(
            PublishedEvents events) {

        UUID paymentId = newPaymentId();
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000.00");

        payments.accept(paymentId, orderId, amount);
        payments.accept(paymentId, orderId, amount);

        var accepted = events.ofType(PaymentAccepted.class)
                .matching(e -> paymentId.equals(e.paymentId()));

        assertThat(accepted)
                .hasSize(1)
                .allSatisfy(e -> {
                    assertThat(e.orderId()).isEqualTo(orderId);
                    assertThat(e.amount())
                            .isEqualByComparingTo(amount);
                });
    }

    @Test
    void twoIndependentPaymentsAreNotDuplicates(
            PublishedEvents events) {

        UUID paymentA = newPaymentId();
        UUID paymentB = newPaymentId();
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("90000.00");

        // Same order and amount, but different paymentId.
        payments.accept(paymentA, orderId, amount);
        payments.accept(paymentB, orderId, amount);

        assertThat(events.ofType(PaymentAccepted.class)
                .matching(e -> paymentA.equals(e.paymentId())))
                .hasSize(1);
        assertThat(events.ofType(PaymentAccepted.class)
                .matching(e -> paymentB.equals(e.paymentId())))
                .hasSize(1);
        assertThat(events.ofType(PaymentAccepted.class))
                .hasSize(2);
    }

    @Test
    void duplicateDeliveryCreatesOneBusinessResult(
            PublishedEvents events) {

        UUID paymentId = newPaymentId();
        UUID orderId = UUID.randomUUID();
        var delivered = new PaymentAccepted(
                paymentId, orderId, new BigDecimal("125000.00"));

        // Intentionally simulate redelivering the event to the consumer.
        publisher.publishEvent(delivered);
        publisher.publishEvent(delivered);

        // Input was actually published twice.
        assertThat(events.ofType(PaymentAccepted.class)
                .matching(e -> paymentId.equals(e.paymentId())))
                .hasSize(2);

        // Consumer side effect must be created only once.
        assertThat(receipts.findByPaymentId(paymentId))
                .contains(new ReceiptDraft(
                        paymentId, orderId, "PAYMENT_ACCEPTED"));

        // Result event is published only on the successful insert.
        assertThat(events.ofType(ReceiptPrepared.class)
                .matching(e -> paymentId.equals(e.paymentId())))
                .hasSize(1)
                .allSatisfy(e -> {
                    assertThat(e.orderId()).isEqualTo(orderId);
                    assertThat(e.templateCode())
                            .isEqualTo("PAYMENT_ACCEPTED");
                });
    }

    @Test
    void conflictingRetryIsRejectedWithoutNewPublication(
            PublishedEvents events) {

        UUID paymentId = newPaymentId();
        UUID orderId = UUID.randomUUID();

        payments.accept(
                paymentId, orderId, new BigDecimal("100000.00"));

        assertThatThrownBy(() -> payments.accept(
                paymentId, orderId, new BigDecimal("200000.00")))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(PaymentAccepted.class)
                .matching(e -> paymentId.equals(e.paymentId())))
                .hasSize(1);
    }

    @Test
    void invalidAmountEmitsNoPaymentAccepted(
            PublishedEvents events) {

        UUID paymentId = newPaymentId();
        UUID orderId = UUID.randomUUID();

        assertThatThrownBy(() ->
                payments.accept(paymentId, orderId, BigDecimal.ZERO))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(PaymentAccepted.class)
                .matching(e -> paymentId.equals(e.paymentId())))
                .isEmpty();
        assertThat(receipts.findByPaymentId(paymentId)).isEmpty();
    }
}
```

### 5.1. Which Test Guards What?

| Test method | Expected source events | Expected consumer outcomes | Bug caught |
| --- | ---: | ---: | --- |
| `publisherEmitsOnceForRepeatedPaymentId` | 1 | Not asserted in this test | Publisher emits duplicates on retry |
| `twoIndependentPaymentsAreNotDuplicates` | 2, each `paymentId` exactly 1 | Out of scope | Wrong filter key, conflating two transactions |
| `duplicateDeliveryCreatesOneBusinessResult` | 2 | 1 `ReceiptDraft` and 1 `ReceiptPrepared` | Consumer creates duplicate side effects |
| `conflictingRetryIsRejectedWithoutNewPublication` | 1 | Out of scope | Allowing same ID with different data |
| `invalidAmountEmitsNoPaymentAccepted` | 0 | 0 | Publishing event for invalid command |

Crucial distinction: **the consumer test intentionally publishes the source event twice**. Thus in that test `hasSize(2)` is correct, while `hasSize(1)` is the expectation for the **result event**. Never "fix" the consumer test by removing one publish; doing so stops testing redelivery.

### 5.2. Why Not Assert Every Event of the Same Type Equals 1?

In a test with multiple transactions, total-count assertions easily yield false positives or false negatives. You need to verify:

```java
assertThat(events.ofType(PaymentAccepted.class)
        .matching(e -> paymentA.equals(e.paymentId())))
        .hasSize(1);

assertThat(events.ofType(PaymentAccepted.class)
        .matching(e -> paymentB.equals(e.paymentId())))
        .hasSize(1);
```

If the total is 2 but both belong to `paymentA`, a global `hasSize(2)` passes; individual assertions catch `paymentA` being duplicated and `paymentB` being missing.

### 5.3. Why Is Cleanup Necessary?

`@ApplicationModuleTest` uses a Spring context that may be reused across multiple test methods. Both demo stores keep state in singleton beans. Tests therefore generate fresh `paymentId` values and delete data for used IDs in `@AfterEach`.

Never assume the context is recreated from scratch for every test. When running in parallel, use isolated fixtures and avoid one test cleaning up another test's data; for databases, use unique keys and rollback/cleanup strategies matching real transaction boundaries.

## 6. Identifying Duplicates by eventId or Business Key?

"Two identical events" also depends on **what constitutes the same event**.

| Key | Question answered | When appropriate? |
| --- | --- | --- |
| `eventId` | Is this the **same message** redelivered? | Deduplicating transport redeliveries, retrying the same message |
| `paymentId` | Is this the **same logical payment**? | Preventing duplicate payment/invoice processing |
| `orderId` | Do two events share the same order? | Correlation key; do not default to using it as a deduplication key |
| `eventType + aggregateId + version` | Is this the same aggregate state transition? | Event sourcing or explicitly versioned state transitions |
| Entire payload via `equals` | Are two data values equal? | Payload comparison, **does not always mean business duplicate** |

For instance, two payment attempts with different `paymentId` values can share `orderId` and `amount`. Using only `orderId` to block duplicates risks dropping a legitimate retry attempt (or masking a requirement that should be defined as a separate business rule).

Conversely, a redelivered event may carry different delivery metadata while representing the same `eventId`. Idempotency tests must rely on **an identifier stable across retries**, rather than generating a new UUID on each resend and expecting deduplication to recognize it.

### 6.1. Detecting Payload Conflicts Under the Same Idempotency Key

Do not silently treat all data carrying the same `paymentId` as a harmless duplicate. If a retry reuses an old ID while changing `amount`, that could indicate a caller bug or business risk.

In the example, `PaymentStateStore.recordIfAbsent(…)` throws `IllegalArgumentException` when the same `paymentId` arrives with a different payload. `conflictingRetryIsRejectedWithoutNewPublication` protects this behavior. In production, you can use a dedicated business exception (such as `IdempotencyConflictException`) so clients understand why it was rejected.

## 7. Testing Event Counts with Multiple Listeners

One `PaymentAccepted` event can be listened to by multiple modules: `receipts`, `audit`, and `notifications`. That does **not** mean the publisher emitted the event three times.

```text
publishEvent(PaymentAccepted) × 1
    ├── ReceiptListener      → ReceiptPrepared
    ├── AuditListener        → AuditRecorded
    └── NotificationListener → NotificationQueued
```

Tests must check each contract separately:

- `PublishedEvents.ofType(PaymentAccepted.class)`: number of source events published in the test.
- `PublishedEvents.ofType(ReceiptPrepared.class)`: number of result events from the receipt listener.
- Audit and notification repositories/stores: corresponding outcomes of the other listeners.

You cannot infer from `hasSize(1)` on `PaymentAccepted` that all three listeners succeeded. Conversely, the number of records tracked by the Event Publication Registry may involve **multiple target listeners** and individual publication statuses, not simply equal the number of `publishEvent` calls.

If listeners belong to different application modules, `@ApplicationModuleTest` defaults to module scope and does not automatically bootstrap all of them. Test each listener inside its own module; use multi-module integration tests when you need to verify the real fan-out path.

## 8. Duplicates with @Async, AFTER_COMMIT, and Scenario

In real systems, consumers may use `@Async`, `@TransactionalEventListener(phase = AFTER_COMMIT)`, or `@ApplicationModuleListener`. In these cases, an assertion **immediately after publishing** can execute before the listener creates its side effect.

Example of mistimed test:

```java
publisher.publishEvent(paymentAccepted);

// Unreliable if ReceiptListener is asynchronous:
assertThat(receiptRepository.findByPaymentId(paymentId))
        .hasSize(1);
```

**Note:** the snippet above assumes `findByPaymentId` returns a collection; for repositories returning `Optional`, adjust the assertion accordingly. The core issue is *observation timing*, not the `hasSize(1)` syntax.

### 8.1. Scenario Waiting for the Result Event

In an `@ApplicationModuleTest` with a real asynchronous listener, the wait pattern can look like:

```java
@Test
void waitsForReceiptResult(Scenario scenario) {
    UUID paymentId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();
    BigDecimal amount = new BigDecimal("125000.00");

    scenario.stimulate(() ->
                    payments.accept(paymentId, orderId, amount))
            .andWaitForEventOfType(ReceiptPrepared.class)
            .matching(e -> paymentId.equals(e.paymentId()))
            .toArriveAndVerify(e -> {
                assertThat(e.orderId()).isEqualTo(orderId);
                assertThat(e.templateCode())
                        .isEqualTo("PAYMENT_ACCEPTED");
            });
}
```

This is a **template inside a test class that has** the `payments` bean and required imports (`Scenario`, `UUID`, `BigDecimal`, AssertJ). The asynchronous listener must be properly configured and bootstrapped; if the source event is published inside a transaction, ensure the stimulus commits according to your model.

Important: `Scenario` waits for **at least one** matching `ReceiptPrepared` and verifies its payload. A successful wait **does not itself prove only one event exists**: a second result event could still appear after the test completes. To verify long-term uniqueness:

1. Define a **processing completion point** or steady-state condition.
2. Check the actual result count in the repository/store after that point.
3. Enforce idempotency with unique constraints/transactions under concurrency.
4. Separately test retries or redeliveries under controlled conditions.

Never rely on `Thread.sleep(500)` and conclude "a second event will never appear". A wait window only bounds observation; it does not prove eternal invariance.

### 8.2. Post-Commit Listeners

With `@TransactionalEventListener(AFTER_COMMIT)`, the source event may already be published **inside the transaction**. If the transaction rolls back, the post-commit listener is not called under default settings, yet `PublishedEvents` can still capture the published source event.

Therefore:

| Situation | Source event in PublishedEvents | Side effect of AFTER_COMMIT listener |
| --- | --- | --- |
| Transaction open | May already be captured | Not triggered yet |
| Commit succeeded | Published | Processed after commit, possibly async |
| Rolled back | May already be captured | Not created by AFTER_COMMIT callback |

Duplicate-prevention tests for post-commit listeners must set up a transaction that **actually commits** (e.g., `TransactionTemplate` or an appropriate `Scenario` stimulus) and then wait for outcomes. A default-rollback JUnit `@Transactional` method is not a suitable environment to prove an `AFTER_COMMIT` listener processed anything.

## 9. Deduplication in Production: Assertions Do Not Replace Design

The `ConcurrentHashMap` example clarifies logic, yet does not guarantee correctness across multiple JVMs, transaction rollbacks, or process crashes.

### 9.1. Unique Constraints and Database Transactions

For a consumer persisting receipts, you typically need a unique constraint on the idempotency key:

```sql
CREATE TABLE payment_receipts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    payment_id UUID NOT NULL UNIQUE,
    order_id UUID NOT NULL,
    template_code VARCHAR(80) NOT NULL
);
```

This is illustrative DDL for a database supporting this syntax; real migrations must fit PostgreSQL, H2, or whichever RDBMS your project uses.

If two workers simultaneously check "no receipt exists" and both insert, **both can see none existing**. A database unique constraint prevents duplicate storage, while application code must handle conflicts and retries with proper semantics. A naive `if (!existsByPaymentId(id)) save(...)` pattern is **not enough** to guarantee idempotency under concurrent requests.

### 9.2. Transactional Outbox and the Gap Between State and Publish

The demo model updates state and publishes an event in two non-atomic steps. In production, if the DB commits yet the application crashes before emitting the message, the system can lose the event. A **transactional outbox** stores the business change and an outbox record in the same transaction, and a relay handles delivery with retries.

The relay may redeliver an outbox record, so consumers still need deduplication/idempotency. **An outbox does not mean duplicate delivery never happens.**

### 9.3. Event Publication Registry

Spring Modulith includes the Event Publication Registry to track publications for supported listener mechanisms. One event with multiple target listeners can result in multiple tracked publications. The registry has completed or pending states depending on configuration.

Do not conclude:

```text
PublishedEvents sees 1 PaymentAccepted
=> registry always has 1 record
=> all listeners completed exactly once
```

These are three distinct concepts: publish count in a test, publications per target listener, and successful side-effect count. Testing registry retries requires integration tests with your actual storage implementation, transactions, and completion policies.

### 9.4. Exactly One Side Effect Is Not Exactly-Once Delivery

In distributed systems, a message can arrive multiple times. Designs usually target **at-least-once delivery + idempotent processing**, allowing listeners to be re-invoked while still producing **one valid business outcome**.

Key assertions include:

- After reprocessing the same `paymentId`, the database holds **only one receipt**.
- Receipt data has the right values, not merely the right row count.
- Outbound result events follow conventions and outbox/retry mechanics.
- Conflicts with the same ID and different payloads are detected rather than silently ignored.

When calling external APIs like sending emails or creating invoices, clarify the target service's idempotency support. A local unique constraint cannot by itself prevent duplicate external side effects if crashes or retries occur at sensitive moments.

## 10. Reliable Duplicate-Testing Strategy

Instead of a single happy-path test, build a **case matrix**:

| Input | Expected publish | Expected side effect | Meaning |
| --- | --- | --- | --- |
| One valid `paymentId` | 1 | 1 | Standard path |
| Same ID, same payload called again | 1 total on idempotent publisher | 1 | Retries do not duplicate publish |
| Same ID, different payload | No new event | No new outcome | Protects against key conflicts |
| Two different IDs, identical payload | 2, each ID exactly 1 | 2 if contract applies per payment | Does not conflate transactions |
| Source event delivered twice directly to listener | 2 input events | 1 business outcome | Idempotent consumer |
| Invalid amount | 0 | 0 | Rejection branch |
| Slow async listener | Depends on publisher | Right final outcome after waiting | Avoids flaky tests |
| Source transaction rolled back | Source event may be observed | AFTER_COMMIT listener creates no outcome | Separates publishing from commit |

**Do not use a single `hasSize(1)` on the entire stream to conclude every case is right**. Counting must be tied to the subject and responsibility defined by the contract.

### 10.1. Also Check Payloads and Order When Needed

Two events sharing `paymentId` could carry different amounts. A test counting only `hasSize(2)` cannot distinguish an exact duplicate from a data conflict. Collect payloads for diagnostics:

```java
var samePayment = events.ofType(PaymentAccepted.class)
        .matching(e -> paymentId.equals(e.paymentId()));

assertThat(samePayment).hasSize(2);
assertThat(samePayment)
        .allSatisfy(e ->
                assertThat(e.amount())
                        .isEqualByComparingTo(expectedAmount));
```

This pattern **intentionally produces two source events with the same ID** to verify the consumer tolerates duplicate delivery. In a normal publisher test, that same `hasSize(2)` outcome must fail a `hasSize(1)` expectation.

If the contract also specifies milestone ordering, verify event ordering separately by correlation key. **Duplicate** and **out-of-order** are two distinct bugs; never use ordering assertions as a substitute for count checks.

### 10.2. Do Not Rely on JUnit Ordering or Implicit Shared State

Each test must independently construct its own fixtures and expectations. Never rely on test A publishing first and test B running afterward to publish a second time. JUnit does not guarantee ordering by default, and Spring contexts can be cached.

With a real database, use independent data and appropriate cleanup, especially when `Scenario` or post-commit listeners write data outside the test method's transaction.

## 11. Common Failure Diagnostics

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| Test passes despite publishing twice | Only used `isNotEmpty` or `contains` | Filter by `paymentId` then `hasSize(1)` |
| Total events is 2 yet one payment lost its event | Only counted entire event type | Assert per `paymentId` |
| Two valid attempts treated as duplicates | Used `orderId` or amount as dedupe key | Pick business-appropriate `paymentId`/`eventId` |
| Retry with same ID and different amount still accepted | No payload conflict check | Assert error and no new event published |
| Consumer test publishes event only once | Not actually testing redelivery | Intentionally publish the same event twice |
| 2 source events but 1 receipt treated as test failure | Confused input event count with outcome count | Assert 2 inputs and 1 outcome |
| Duplicate receipts created across two instances | Dedupe only in memory map or read-then-save | Use unique constraints and transactions |
| Async test fails intermittently | Asserted too early or used arbitrary sleep | Use `Scenario` / bounded conditional wait |
| Registry has multiple rows despite publishing once | One publication per target listener | Clarify counting unit and registry config |
| `PublishedEvents` has event yet DB did not commit | Published before rollback or listener still running | Separate publish assertions from post-commit side effects |

## 12. CI Quality Gates and Module Boundary Verification

In **Spring Modulith Verification & Testing**, duplicate assertions protect runtime behavior; they do not replace architectural checks. Conversely, `ApplicationModules.verify()` catches improper inter-module dependencies yet cannot know whether a service published twice or a listener created two receipts.

Example architectural test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void modulesRespectTheirBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Here `ShopApplication` is an illustrative name for the root Spring Boot application class, to be replaced with your project's actual name. Combine:

1. **Architecture gate:** `ApplicationModules.verify()` catches dependency cycles and access to internal packages of other modules.
2. **Publisher contract gate:** `@ApplicationModuleTest` + `PublishedEvents` checks exact 0/1/N events, payloads, and correlation keys.
3. **Consumer idempotency gate:** redeliver events and verify a single side effect or outcome per contract.
4. **Async/transaction gate:** `Scenario` and integration tests wait for committed state and test retries, rollbacks, and concurrency as needed.

These tests can run in CI under `mvn test` or `./gradlew test`. For tests using databases or post-commit listeners, arrange clear fixtures/cleanup and finite timeouts. Never fix duplicate issues by deleting strong assertions or raising timeouts indefinitely.

## 13. Hands-on Exercise

Practice on `PaymentService` and `PaymentDuplicateEventTests`:

1. **Happy path:** call `payments.accept(…)` once, verify one `PaymentAccepted` by `paymentId` and accurate payload.
2. **Intentional duplicate publish:** temporarily remove the `recordIfAbsent` condition so `publishEvent` is always called. Call `accept` twice with the same ID and verify `publisherEmitsOnceForRepeatedPaymentId` fails; revert.
3. **Two independent IDs:** create two different `paymentId` values with the same `orderId` and amount; verify one event per ID, two in total.
4. **Idempotency conflict:** call the same ID with a different amount. The test must catch the error and confirm no new event is published.
5. **Redelivery:** use `publisher.publishEvent` directly twice with the same `PaymentAccepted`; ensure one `ReceiptDraft` and one `ReceiptPrepared`.
6. **Consumer bug:** temporarily remove `if (receipts.insertIfAbsent(draft))` and always publish `ReceiptPrepared`. The consumer test must fail on duplicate result events.
7. **Asynchronous:** switch the listener to `@Async` and configure `@EnableAsync`; use `Scenario` to wait for the result, then check repository/store at the completion point. Explain why waiting for one event does not itself guarantee uniqueness.
8. **Real database:** replace the map with a repository enforcing a unique constraint on `paymentId`. Issue two concurrent requests and verify only one record exists after commit; discuss where conflicts must be handled.
9. **Multiple listeners:** add an independent audit consumer. Explain why one `PaymentAccepted` can lead to multiple publications to listeners without meaning the publisher emitted duplicates.

**Completion criteria:** the test suite detects missing events, duplicate publishes, payload conflicts, duplicate side effects, and confused correlation keys. Learners clearly distinguish publish count from listener execution count and created business outcome count.

## 14. Knowledge Check

**Question 1.** Does `isNotEmpty()` on `PaymentAccepted` events for a `paymentId` catch a service publishing twice?

**Answer:** No. It only proves at least one event exists. When the contract requires uniqueness, use `hasSize(1)` after filtering by ID.

**Question 2.** Are two events with the same `orderId` and amount but different `paymentId` values necessarily duplicates?

**Answer:** No. One order can have multiple payment attempts. Choose the right transaction identifier and business rules before deduplicating.

**Question 3.** A consumer test intentionally publishes `PaymentAccepted` twice; what is the valid outcome per the example?

**Answer:** Two source events are captured, yet only one `ReceiptDraft` and one `ReceiptPrepared` exist for `paymentId` because the consumer is idempotent.

**Question 4.** `Scenario` waited successfully for one `ReceiptPrepared`. Does that prove no second result event will appear in the future?

**Answer:** Not yet. It proves a matching event arrived within the wait limit; you need to define a completion point and verify outcomes/unique constraints for uniqueness.

**Question 5.** One event is delivered to two listeners and the Event Publication Registry has multiple records. Can you conclude duplicate publishing?

**Answer:** No. The registry can track publications per target listener. Distinguish source event publish counts from per-listener publications and lifecycles.

**Question 6.** Why is `ConcurrentHashMap.putIfAbsent` in the example insufficient to guarantee duplicate protection in production?

**Answer:** The map lives only inside one process, does not participate in database transactions, and leaves a gap between state persistence and publishing. Production requires unique keys/transactions, retry strategies, and potentially an outbox.

## Conclusion

To **handle duplicate events in assertions** with Spring Modulith, first define "duplicate" by **business key and counting unit**. Use `PublishedEvents.ofType(…).matching(…)` with `hasSize(1)` and payload assertions to prevent duplicate publishing, while **intentionally redelivering events** to prove consumers do not produce duplicate side effects. With async execution, transactions, and the Event Publication Registry, distinguish published events from completed listeners and committed data. Combine these behavior tests with `ApplicationModules.verify()` in CI to protect both event contracts and architectural boundaries.

## References

- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith API — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith API — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [AssertJ Core — Assertions for Iterable types](https://assertj.github.io/doc/#assertj-core-assertions-guide)

# Verifying Final State and Related Invariants in Spring Modulith

## 1. Why Reaching an Enum Status May Still Not Be Enough

In a Spring Modulith system, the `payments` module publishes a `PaymentCaptured` event, while the `orders` module handles it and moves the order from `AWAITING_PAYMENT` to `PAID`. A test might verify:

```java
assertThat(orderQueries.statusOf(orderId)).contains(OrderStatus.PAID);
```

Yet was the order actually paid properly? The status field might be `PAID` while **the recorded amount is less than the total**, the transaction reference is blank, or the payment timestamp was never persisted. If tests only compare an enum, such bugs can slip right past CI.

Therefore, when testing *State change*, distinguish:

- **Final state (final/terminal state in a workflow):** a status indicating a business step completed, such as `PAID` or `PAYMENT_FAILED`.
- **Invariant:** a rule that must always hold in a valid state; for example, "if an order is marked paid, the captured amount must equal the total amount, with a non-blank reference and confirmation timestamp."
- **Observability:** the read API after listener commit returns data reflecting both that state and its invariants.

This lesson belongs to the *State change* chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The module's goal is verifying architectural boundaries with `ApplicationModules`, testing modules with `@ApplicationModuleTest`, testing events, databases, and integration, and placing that evidence in CI quality gates to prevent invalid dependencies and regressions.

After this lesson, you will be able to:

1. Express business completion criteria combining **target state and related invariants**.
2. Choose an aggregate, projection, or public query API to read a consistent snapshot.
3. Use `Scenario.andWaitForStateChange(...)` or `andWaitAtMost(...).forStateChange(...)` with an accurate predicate.
4. Distinguish the **stop-waiting** condition from the **final-outcome** assertion.
5. Catch missing fields, amount mismatches, failure states, duplicate events, and post-refactor regressions.
6. Avoid depending on another module's internal repositories/fields, while integrating architecture tests into CI.

## 2. Defining Final State According to the Business Contract

The word "final" does not mean an entity **can never change again**. In a *payment capture* workflow, `PAID` can be the terminal state of the capture step; later, a valid refund flow may still transition it to `REFUNDED`. Terminal states must be understood **within the scope of the workflow under test**.

Example order payment workflow:

```mermaid
stateDiagram-v2
    [*] --> AWAITING_PAYMENT
    AWAITING_PAYMENT --> CAPTURE_PROCESSING: Start capture
    CAPTURE_PROCESSING --> PAID: Capture succeeds, valid data
    CAPTURE_PROCESSING --> PAYMENT_FAILED: Capture rejected
    PAYMENT_FAILED --> CAPTURE_PROCESSING: Retry if domain allows
    PAID --> REFUNDED: Separate refund workflow
```

Not every state in the diagram is mandatory in every system; this example clarifies **the scope of an assertion**.

| Question | Appropriate answer when writing tests |
| --- | --- |
| Which state proves the capture step finished? | `PAID` on success; `PAYMENT_FAILED` if failure is terminal. |
| Does an existing `Order` prove completion? | No. The record may exist since `AWAITING_PAYMENT`. |
| Does receiving `PaymentCaptured` suffice? | No. The listener may not have committed or may have rolled back. |
| Is `status == PAID` enough? | Only if that is the **entire** contract; amount, transaction ID, and timestamp are usually needed too. |
| Does seeing `PAID` once in a predicate prove it stays forever? | No. It confirms one **observation**; it does not prove no later transition occurs. |

Start from a complete business statement, for example:

> "For order X with a total of 125,000 VND, after a successful capture, status must be PAID, captured amount must be exactly 125,000 VND, transaction reference must be non-blank, and confirmation timestamp must be recorded."

In real systems, invariants may also cover currency, tax, unique transaction IDs, ledgers, balances, or state transition history.

## 3. Turning Invariants into Verifiable Conditions

Suppose the order aggregate contains:

- `orderId`: business identifier, must match the event.
- `totalAmount`: total amount due.
- `capturedAmount`: amount recorded from capture.
- `currency`: currency code, must not be missing.
- `transactionReference`: reference from the payment provider.
- `paidAt`: timestamp when the transaction was confirmed.
- `status`: state of the payment step.

Against a post-commit snapshot, the completion condition can be defined as:

```text
PAID_AND_VALID =
    status == PAID
    AND totalAmount > 0
    AND capturedAmount == totalAmount
    AND currency is present
    AND transactionReference is present
    AND paidAt != null
```

A simple `status == PAID` check would miss `capturedAmount` being smaller than `totalAmount`.

### 3.1. Public DTO Expressing State and Invariants

When testing across module boundaries, use a public query API returning an immutable DTO. The following types are **illustrative domain types**, not Spring Modulith-generated classes; each `public` declaration belongs in its own Java file.

```java
// File: com/example/shop/orders/OrderStatus.java
package com.example.shop.orders;

public enum OrderStatus {
    AWAITING_PAYMENT, CAPTURE_PROCESSING, PAID, PAYMENT_FAILED, REFUNDED
}
```

```java
// File: com/example/shop/orders/OrderPaymentView.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPaymentView(
        UUID orderId,
        OrderStatus status,
        BigDecimal totalAmount,
        BigDecimal capturedAmount,
        String currency,
        String transactionReference,
        Instant paidAt) {

    public boolean paidAndConsistent() {
        return status == OrderStatus.PAID
                && totalAmount != null
                && totalAmount.signum() > 0
                && capturedAmount != null
                && capturedAmount.compareTo(totalAmount) == 0
                && currency != null && !currency.isBlank()
                && transactionReference != null
                && !transactionReference.isBlank()
                && paidAt != null;
    }

    public boolean captureTerminal() {
        return status == OrderStatus.PAID
                || status == OrderStatus.PAYMENT_FAILED;
    }
}
```

```java
// File: com/example/shop/orders/OrderQueries.java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<OrderPaymentView> paymentOf(UUID orderId);
}
```

With `BigDecimal`, `compareTo(...) == 0` compares **numeric value** without treating scale differences like `125.0` and `125.00` as errors. Never use `double` for monetary invariants. Currency codes must also be checked against the **expected transaction currency**, as merely checking non-blank does not guarantee the right currency.

`paidAndConsistent()` is a rule on the **observed record**. In the domain implementation, the corresponding invariant must also be enforced by valid state-transition methods, validation, and transactions—not placed solely in a test DTO.

### 3.2. State Invariants as Conditional Clauses

Distinguish between:

- "At the time the test expects `PAID`, all fields must be valid."
- "**Whenever** the aggregate is in `PAID`, all related fields must be valid."

The second is a stronger domain invariant. It should be enforced by the aggregate/service during transitions, while tests verify it across multiple scenarios: successful capture, retries, duplicate events, rollbacks, and other transitions. A single happy-path test does not prove every update path preserves the invariant.

## 4. Testing From Event to State and Invariants

For example, the `payments` module publishes `PaymentCaptured`, and the `orders` module receives the event and updates the aggregate in a transaction. Hypothetical event type:

```java
// File: com/example/shop/payments/events/PaymentCaptured.java
package com.example.shop.payments.events;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentCaptured(
        UUID orderId,
        String transactionReference,
        BigDecimal amount,
        String currency) {}
```

The fixture must create an order in `AWAITING_PAYMENT`, commit the initial state, and return `orderId`. The test uses Spring Modulith's `Scenario` to trigger processing.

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
class OrderPaymentInvariantTests {

    @Autowired OrderQueries orderQueries;
    @Autowired OrderFixture fixture;

    @Test
    void paymentCapturedProducesConsistentPaidOrder(Scenario scenario) {
        BigDecimal expectedAmount = new BigDecimal("125000.00");
        UUID orderId = fixture.awaitingPaymentAndCommit(
                expectedAmount, "VND");

        assertThat(orderQueries.paymentOf(orderId))
                .get()
                .extracting(OrderPaymentView::status)
                .isEqualTo(OrderStatus.AWAITING_PAYMENT);

        scenario.publish(new PaymentCaptured(
                        orderId, "CAPTURE-501", expectedAmount, "VND"))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forStateChange(
                        () -> orderQueries.paymentOf(orderId),
                        current -> current.filter(
                                OrderPaymentView::paidAndConsistent)
                                .isPresent())
                .andVerify(current -> {
                    OrderPaymentView paid = current.orElseThrow();

                    assertThat(paid.orderId()).isEqualTo(orderId);
                    assertThat(paid.status()).isEqualTo(OrderStatus.PAID);
                    assertThat(paid.totalAmount())
                            .isEqualByComparingTo(expectedAmount);
                    assertThat(paid.capturedAmount())
                            .isEqualByComparingTo(expectedAmount);
                    assertThat(paid.currency()).isEqualTo("VND");
                    assertThat(paid.transactionReference())
                            .isEqualTo("CAPTURE-501");
                    assertThat(paid.paidAt()).isNotNull();
                });
    }
}
```

In this example:

1. `OrderFixture` is a **project-implemented helper**, not part of Spring Modulith. The name `awaitingPaymentAndCommit(...)` is accurate only when the fixture **actually commits** before a listener in another transaction needs to read it.
2. `Scenario.publish(...)` produces the event stimulus. The test context configuration must include the listener, query adapter, and relevant database infrastructure.
3. `Supplier` reads `Optional<OrderPaymentView>` for the exact `orderId` on each poll.
4. Predicate `paidAndConsistent()` **does not** return `true` if `PAID` is set while amount, reference, or timestamp is missing.
5. Once the state satisfies the condition, `andVerify(...)` additionally verifies the **exact ID, exact amount, exact currency, and exact transaction reference** of the current event.
6. If the deadline expires without seeing a valid snapshot, the test times out. 5 seconds is illustrative; actual limits should match valid system and CI latency.

Note: `@ApplicationModuleTest` does not bootstrap every module by default. An `orders` test needs the `PaymentCaptured` listener within test scope, and the public event type must be an allowed dependency. To test both producer and consumer together, configure an appropriate integration scope or use a broader test.

## 5. Choosing a Waiting Strategy: Wait for Invariants or Wait for Terminal State?

This is an important decision because it affects **failure semantics** when a test fails.

### 5.1. Strategy A: Wait for Full State and Invariants

```java
scenario.publish(event)
        .andWaitForStateChange(
                () -> orderQueries.paymentOf(orderId),
                value -> value.filter(OrderPaymentView::paidAndConsistent)
                              .isPresent())
        .andVerify(value -> assertThat(value).isPresent());
```

**Pros:** does not stop early if the system temporarily exposes `PAID` before required fields are populated. Suitable when a read-model API updates incrementally and the final contract is only complete once all data appears.

**Limitations:** if the application has a bug writing `PAID` without a reference forever, the test merely times out; the failure message may not immediately point to the violated invariant. Therefore, capture the final state and log snapshot values on failure instead of using unbounded retries.

### 5.2. Strategy B: Wait for Terminal State, Assert Invariants Immediately

If domain rules guarantee **terminal status is committed atomically with all related data**, you can wait for the terminal state and assert invariants in `andVerify`:

```java
scenario.publish(event)
        .andWaitForStateChange(
                () -> orderQueries.paymentOf(orderId),
                value -> value.filter(OrderPaymentView::captureTerminal)
                              .isPresent())
        .andVerify(value -> {
            OrderPaymentView result = value.orElseThrow();

            assertThat(result.status()).isEqualTo(OrderStatus.PAID);
            assertThat(result.paidAndConsistent()).isTrue();
            assertThat(result.transactionReference())
                    .isEqualTo("CAPTURE-501");
        });
```

**Pros:** if the terminal state is `PAYMENT_FAILED`, the assertion reports a business failure immediately; if `PAID` is missing fields, the assertion fails immediately instead of waiting until timeout.

**Condition:** do not use Strategy B if a read model can expose `PAID` temporarily **before** other fields finish updating validly. When that is valid intermediate behavior, this strategy causes false negatives. Either wait for the full invariant as in A, or design the read model to publish completion only once fields are consistent.

| System contract | Preferred strategy | Reason |
| --- | --- | --- |
| `PAID` commits atomically with all related fields. | B: wait for terminal, then assert invariants. | Catches invariant bugs early with clear diagnostics. |
| `PAID` updates before the read model has all fields. | A: wait for state and invariants. | Avoids asserting while data is still legitimately converging. |
| `PAYMENT_FAILED` is a non-retryable terminal state. | Stop on either `PAID` or `PAYMENT_FAILED`, then assert success. | Distinguishes business failure from timeout. |
| `PAYMENT_FAILED` can retry to `PAID`. | Wait for completion condition of the entire retry workflow. | Avoids stopping prematurely on transient errors. |

**Principle:** `Predicate` answers "when is it ready to stop waiting?"; `andVerify` answers "does that outcome satisfy all expectations?" The two steps do not substitute for one another.

## 6. Reading State and Invariants in the Same Snapshot

Suppose a test executes three independent queries:

```java
OrderStatus status = queries.statusOf(orderId);
BigDecimal amount = queries.capturedAmountOf(orderId);
String reference = queries.transactionReferenceOf(orderId);
```

If a listener processes or a read model updates between calls, these three values can come from **different points in time**. The test could mix the status from a new transaction with the reference from an old one.

For invariants on a single aggregate, read one DTO/projection **in a single observation**:

```java
Optional<OrderPaymentView> snapshot = queries.paymentOf(orderId);
```

A sound snapshot should:

- Correspond to the same `orderId` and, if needed, the same `transactionReference`/version.
- Contain every field required to check invariants within the same consistent read boundary.
- Be built from a transaction/data source matching the contract.
- Never use a JPA entity retained from before the listener ran.
- Perform zero side effects during the read operation.

**Do not equate a DTO with a strong transactional snapshot.** If the adapter stitches together multiple separate queries outside a consistent transaction, it can still mix data versions. When invariants span multiple tables or sources, inspect transaction isolation, the read model, and versions/correlation IDs.

### 6.1. Aggregate or Query Projection?

| Observation source | When appropriate | Notes |
| --- | --- | --- |
| Load aggregate of **the owning module itself** | Internal domain/integration tests needing multiple invariants. | Reload via proper transaction; avoid old persistence contexts and lazy loading. |
| Repository projection | Tests needing a small set of fields from one data source. | Query must include needed fields and preserve consistent read semantics. |
| Public query API returning snapshot DTO | Cross-module contract tests, consumer-visible state. | Avoid importing `internal` repositories/entities from another module. |
| Asynchronously updated read model | Contract requires consumers see converged outcomes. | Wait for full invariant along actual read path; timeout reflects valid latency. |

If the external module contract only exposes an enum `PAID` while complex internal invariants must be checked, split them: **internal domain tests** protect invariants, and **module/consumer tests** protect public state. Never expose every private field just so an external test can inspect persistence details.

## 7. Protecting Invariants Right at Domain Transitions

A test only detects violations; the implementation must **prevent invalid state from committing** whenever possible. Illustrative aggregate example:

```java
import java.math.BigDecimal;
import java.time.Instant;

public class Order {

    private OrderStatus status;
    private BigDecimal totalAmount;
    private BigDecimal capturedAmount;
    private String currency;
    private String transactionReference;
    private Instant paidAt;

    public void markPaid(
            BigDecimal amount, String eventCurrency,
            String reference, Instant confirmedAt) {

        if (status != OrderStatus.AWAITING_PAYMENT
                && status != OrderStatus.CAPTURE_PROCESSING) {
            throw new IllegalStateException("Invalid payment transition");
        }

        if (totalAmount == null || totalAmount.signum() <= 0
                || amount == null || amount.compareTo(totalAmount) != 0) {
            throw new IllegalArgumentException("Captured amount mismatch");
        }

        if (currency == null || !currency.equals(eventCurrency)
                || reference == null || reference.isBlank()
                || confirmedAt == null) {
            throw new IllegalArgumentException("Incomplete capture data");
        }

        this.capturedAmount = amount;
        this.transactionReference = reference;
        this.paidAt = confirmedAt;
        this.status = OrderStatus.PAID;
    }
}
```

The snippet assumes `totalAmount`, `currency`, and initial state were initialized validly. This is **illustrative domain logic**, omitting JPA mappings, retry policies, concurrency, refunds, idempotency, or external gateway handling. Immutable aggregates or other transition methods can be used depending on design.

Key point: update all required fields **in the same transaction** and keep rules inside domain methods instead of letting listeners call independent setters:

```java
// Easy to leave invalid state if one step is missed:
order.setStatus(OrderStatus.PAID);
order.setCapturedAmount(amount);
// Forgot to set transactionReference or paidAt.
```

If the entity commits between setters or fields are written by separate services, consumers may read a `PAID` state violating invariants. A domain method like `markPaid(...)` bundles guards and state updates into one meaningful operation.

### 7.1. Unit Tests for Aggregate Invariants

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.time.Instant;

import org.junit.jupiter.api.Test;

class OrderDomainTests {

    @Test
    void rejectsPartialCapture() {
        Order order = OrderFixtures.awaitingPayment(
                new BigDecimal("125000.00"), "VND");

        assertThatThrownBy(() -> order.markPaid(
                new BigDecimal("100000.00"),
                "VND", "CAPTURE-502", Instant.parse("2026-01-01T00:00:00Z")))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(order.isPaid()).isFalse();
    }
}
```

`OrderFixtures.awaitingPayment(...)` and `Order.isPaid()` are **hypothetical** test/domain APIs. This test emphasizes the rule "reject transitioning to `PAID` if captured amount is short"; add tests for blank references, mismatched currencies, already-terminal states, and invalid transitions.

Aggregate unit tests and `@ApplicationModuleTest` are two complementary layers: the first protects domain logic at transition time; the second protects the path event → transaction → observable data.

## 8. Other Invariants to Verify by Business Requirement

Not every invariant fits inside a single snapshot. Classify them:

| Invariant category | Example | Appropriate testing |
| --- | --- | --- |
| **Aggregate-internal** | `PAID` must have `capturedAmount == totalAmount` and a reference. | Aggregate unit test + module integration test. |
| **Same transaction/DB** | Create a receipt record at the same time `PAID` is persisted. | Integration test inside owning module with real transaction. |
| **Uniqueness** | Each `transactionReference` links to only one valid capture. | DB unique constraint + duplicate/concurrency tests. |
| **Cross-module** | After `PAID`, fulfillment module eventually becomes `READY_TO_SHIP`. | Convergent integration test observing via public APIs. |
| **Negative invariant** | Rejected payment must not create a successful receipt. | Error-path test + verifying absence of side effects within proper scope. |
| **Temporal / idempotency** | Capture must not be recorded twice when an event is redelivered. | Retry/duplicate test checking ledger/counts, not just enum. |

Avoid claiming **cross-module atomicity** just because two APIs eventually both return right results. If modules write in separate transactions or over asynchronous events, data may reach **eventual consistency**. Test contracts must define when a process is considered finished and what evidence proves it.

### 8.1. Cross-Module Verification Example

Suppose an added requirement states: *after payment is PAID, fulfillment must eventually be READY_TO_SHIP*. An application-wide integration test can:

1. Invoke the capture use case from `payments`'s public API.
2. Wait for `orders.OrderQueries.paymentOf(id)` to return a `paidAndConsistent()` snapshot.
3. Wait for `fulfillment.FulfillmentQueries.statusOf(id)` to return `READY_TO_SHIP`.
4. Confirm both results reference the exact same `orderId`/correlation ID.

Diagram:

```mermaid
flowchart LR
    A["payments: PaymentCaptured"] --> B["orders listener"]
    B --> C[("Order: PAID + invariant")]
    B --> D["Fulfillment event / workflow"]
    D --> E[("Fulfillment: READY_TO_SHIP")]
    F["Integration test"] --> G["orders public query"]
    F --> H["fulfillment public query"]
    G --> C
    H --> E
```

When each module's read model updates asynchronously, inspect states via official APIs **after waiting for convergence**, without accessing another module's tables or `internal` repositories. Nor should you artificially collapse multiple steps into a single transaction if the architecture makes no such guarantee.

## 9. Duplicate Events, Idempotency, and Side-Effect Invariants

Suppose a `PaymentCaptured` event is redelivered due to a retry. Status `PAID` remains valid, yet a buggy implementation might create **two receipts** or record **two ledger entries** for the same transaction.

A test checking only:

```java
assertThat(queries.paymentOf(orderId).orElseThrow().status())
        .isEqualTo(OrderStatus.PAID);
```

will **not** catch duplicated side effects. Add corresponding invariants, for example:

- Each `transactionReference` is processed only once.
- Total recorded captured amount is not doubled.
- The count of valid receipts/ledger entries per capture equals 1.
- Replaying an already-processed event does not corrupt state or produce new side effects.

These rules must be guarded by **idempotency keys**, unique constraints, optimistic locking, or appropriate transaction coordination. A naive `if (status == PAID) return;` check is insufficient when two workers process concurrently.

A suitable test structure:

```text
Arrange:
  - Create unpaid order, commit, unique ID.
Act 1:
  - Publish PaymentCaptured(reference = CAPTURE-503).
Await:
  - Wait for order PAID with valid invariants.
Act 2:
  - Replay the exact same event via a project-supported mechanism.
Synchronize:
  - Wait/observe replay processing completion via a reliable signal.
Assert:
  - Order remains valid.
  - Receipt or ledger entry count for this reference remains exactly 1.
  - No second side effect occurred.
```

**Note:** the fact that status remains `PAID` immediately after `Act 2` does not prove the replay finished processing. You need a **meaningful synchronization point** (e.g., event publication/completion status, callback, or test infrastructure) before asserting absence of side effects. A negative assertion at an arbitrary point in time is weak and prone to flakiness.

## 10. Transaction Visibility and Read Consistency

With asynchronous listeners or `@TransactionalEventListener(phase = AFTER_COMMIT)`, tests must not assert immediately after publishing an event. `save(...)` or `saveAndFlush(...)` does not mean the write transaction committed.

Common pitfalls:

| Pitfall | Impact on invariant tests | How to avoid |
| --- | --- | --- |
| Fixture created order without committing. | Listener on another thread cannot see the order. | Prepare and commit initial input data. |
| Listener outside test context. | State never changes; test times out. | Configure appropriate module/dependency bootstrapping. |
| Reader keeps pre-event JPA entity. | Predicate sees old state forever. | Load fresh snapshot via proper reader on each poll. |
| Test runs inside a snapshot-holding transaction. | Even after writer commits, reader may still read old values. | Inspect transaction boundaries, isolation level, and persistence context. |
| API reads a lagging read replica. | Fields may converge later than primary. | Pick timeout matching consumer contract; do not assume instant consistency. |
| Predicate only checks `Optional.isPresent()`. | Test exits wait before final state arrives. | Wait for `paidAndConsistent()` or terminal state. |
| Snapshot stitches multiple independent queries. | May mix different versions of status, amount, and reference. | Read within same transaction/snapshot or use a consistent projection. |

With JPA, calling `findById(...)` again in the same persistence context can return a stale managed entity. A public query service returning a newly built DTO on each observation avoids retaining entities in the test, yet **does not automatically guarantee** a fresh read transaction or non-stale cache. The implementation must align with isolation, transaction propagation, and the real data source.

Avoid `Thread.sleep(...)` as a substitute: sleep fixes neither uncommitted transactions, stale entities, nor wrong predicates. `Scenario` enables conditional waiting with bounded timeouts.

## 11. Module Boundaries and Where Assertions Belong

A contract test in another module **must not import** `orders.internal.OrderRepository` or use reflection to read `OrderJpaEntity.capturedAmount`. Doing so couples the test to implementation details and can violate module boundaries.

Instead:

- The `orders` module exposes `OrderQueries` and `OrderPaymentView` in its permitted API.
- Listeners, aggregates, and repositories reside inside the owning module.
- Consumer tests read only published data or use a higher-level business API.
- Aggregate-internal invariants are verified in domain unit tests inside the module itself, without needing to expose every private field.
- If event contracts live in a subpackage of the publishing module, expose them with `@NamedInterface` and constrain dependencies with `@ApplicationModule(allowedDependencies = ...)`.

Example architecture test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void boundariesAreRespected() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an illustrative Spring Boot application class. `ApplicationModules.verify()` catches disallowed module dependencies. A valid `PAID` state **does not prove** a valid dependency graph; conversely, a valid module graph **does not prove** domain invariants are protected.

## 12. Diagnosing Invalid Final State or Test Timeouts

| Symptom | Hypothesis to verify | Next step |
| --- | --- | --- |
| API returns `PAID` yet lacks `transactionReference`. | Writer updated fields non-atomically or mapper dropped a field. | Check domain transition, write transaction, and query adapter. |
| Captured amount differs from total amount. | Handler skipped validation, currency mismatch, rounding, or partial payment handling. | Review partial payment policy; redefine invariant accurately. |
| Test times out; primary DB already shows `PAID` with all fields. | Stale reader, lagging read model, wrong ID, or overly strict predicate. | Compare supplier output, transaction/isolation, and correlation ID. |
| Test stops early on `PAYMENT_FAILED`. | Terminal predicate allowed stopping, then assertion failed. | Inspect error reason and distinguish business failure from timeout. |
| Test passes despite 2 ledger entries. | Assertion checked only `Order.status`, ignoring idempotency invariant. | Check entry count/unique key via appropriate API/test adapter. |
| Test passes before read model converges. | Predicate checked only enum or `isPresent`. | Wait for full-field snapshot, with version if needed. |
| Test fails intermittently in CI. | Unisolated fixtures, async scheduling, uncommitted transaction, or low timeout. | Unique IDs, proper transactions, fresh state reads, measure valid latency. |
| Consumer module test imports `internal` repository. | Boundary-violating dependency. | Switch to public query API; run architecture tests. |

To aid diagnosis, log `orderId`, `transactionReference`, last state seen by supplier, relevant amount/currency values, listener commit timestamp, and timeout. Avoid logging sensitive payment data; use synthetic values in tests.

### 12.1. Distinguishing Predicate Failures from Assertion Failures

If the predicate waits only for `status == PAID`, the test can stop waiting and fail the assertion due to a missing reference. That is a relatively direct signal of a **violated invariant**.

If the predicate waits for `paidAndConsistent()`, the test times out when the reference never appears. That signals **failure to reach contract completion**, though you must inspect the final snapshot to see which field failed.

Both designs are valid depending on state-update characteristics. Never treat a timeout message as sole proof that the listener was never invoked.

## 13. CI Quality Gate for Final State and Invariants

A solid pull-request test suite should include:

1. **Domain unit tests:** verify successful transitions and rejection of invalid inputs (amount, currency, reference, starting status).
2. **Module integration tests:** `@ApplicationModuleTest` publishing events and waiting for state and invariants via query APIs, with finite timeouts.
3. **Failure/rollback tests:** when a write transaction fails, no false success state may be visible.
4. **Idempotency tests:** duplicate events create no extra receipts/ledger entries; include a signal confirming replay completion.
5. **Architecture tests:** `ApplicationModules.of(...).verify()` blocks invalid inter-module dependencies.
6. **End-to-end integration when needed:** cross-module states converge through proper public APIs.
7. **Reporting:** timeouts and failed assertions fail CI, with logs/correlation IDs sufficient for analysis.

Example for a Gradle project with tests configured in the `test` task:

```bash
./gradlew test
```

If integration tests have a dedicated task, CI must run that task as well. Do not use unconditional retries to hide flaky failures, and do not raise timeouts across all tests without finding the root cause.

An acceptance checklist usable during code review:

| Contract | Evidence |
| --- | --- |
| Valid final state | `PAID` or corresponding terminal state for the use case. |
| Valid related data | Amount, currency, reference, `paidAt`, and correlation ID. |
| No duplicate side effects | Ledger/receipt count or idempotency proof. |
| Observable data | Query API read after commit/convergence. |
| Respects module boundaries | No dependencies on out-of-scope implementations. |
| Non-flaky | Bounded timeout, isolated fixtures, and proper transactions. |

## 14. Practice Exercises

**Exercise A — Missing invariant:** emit `PaymentCaptured` with the right amount, while temporarily modifying the listener on a practice branch to set `status = PAID` without writing `paidAt`. Compare a test checking only the enum against one waiting for `paidAndConsistent()`. Restore the listener afterward.

**Exercise B — Diagnosing failure messages:** write two scenarios: (A) waiting for the full invariant, and (B) waiting for `captureTerminal()` then asserting all fields. Trigger a missing-reference bug and observe the difference between a timeout and a direct assertion failure. Explain when each fits best.

**Exercise C — Wrong currency and amount:** write a unit test for the aggregate rejecting an event with a short amount or mismatched currency; prove `PAID` cannot be committed with invalid data.

**Exercise D — Consistent snapshot:** compare a test reading `status`, `capturedAmount`, and `transactionReference` via three separate queries against a test returning one `OrderPaymentView`. Describe the risk of mixing states when listeners or read models update concurrently.

**Exercise E — Replayed events:** build a test mechanism dispatching the same `transactionReference` twice. After confirming reprocessing finished, assert total captured amount and ledger entry count, not just `PAID`.

**Exercise F — Cross-module invariants:** build an ordering + payment + fulfillment preparation test. Wait for `orders`'s public API to report `paidAndConsistent()` and `fulfillment`'s public API to report `READY_TO_SHIP` for the same ID, with per-step timeouts. Never access another module's internal repositories.

**Exercise G — Quality gate:** add `ApplicationModules.verify()` tests alongside state/invariant tests in CI. Experimentally introduce a boundary-violating import on a study branch to verify the gate catches the error, then revert it.

**Passing criteria:** learners distinguish terminal state from invariants, design semantically accurate predicates and `andVerify` blocks, read a reliable post-commit snapshot, catch missing fields and duplicate events, and enforce Modulith boundaries.

## 15. Summary and References

In Spring Modulith testing, **the right final status is only the starting point**. A trustworthy business outcome must also preserve invariants: right amount, right transaction, right timestamp, right data relationships, and zero duplicate side effects. Define the exact workflow's terminal state, pick a consistent observation source, wait with `Scenario`, assert critical fields, and complement with domain tests across all transition paths.

`ApplicationModules.verify()` protects **dependency structure**; `@ApplicationModuleTest` and integration tests protect **behavior and invariants**. When both sit in the CI quality gate, teams catch regressions early whenever listeners, persistence, or module boundaries change.

References:

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and state changes.
- [Spring Modulith Javadoc — Scenario.When](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): state waiting API, verification, and timeouts.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and dependency rules.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event processing and republication scenarios.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): post-commit events and transaction visibility.
- [Java SE — BigDecimal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html): exact monetary comparisons with `compareTo(...)`.

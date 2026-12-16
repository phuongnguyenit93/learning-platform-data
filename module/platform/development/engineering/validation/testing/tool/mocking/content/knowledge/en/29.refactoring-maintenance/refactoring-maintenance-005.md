# Reducing Dependence on Non-Contract Call Ordering

> **Refactoring and Maintenance — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> A unit test can check the right outcome yet still fail after a valid refactor simply because two independent dependencies are called in a different order. For example, a service records an audit log and then updates a metric; if the two operations do not depend on each other, swapping their order does not change business behavior. A test locking down that order is testing **implementation details** rather than the contract. This lesson shows how to distinguish **genuinely meaningful ordering** from accidental ordering, use order-independent Mockito verification, apply `InOrder` selectively, and design tests resilient across refactors while still protecting critical constraints such as reserving before charging or committing before publishing.

## 1. The Problem: Tests Record Current Order Instead of Business Requirements

Suppose a `CheckoutService` processes an order by:

1. Reserving inventory.
2. Charging payment via a payment gateway.
3. Sending a receipt.
4. Recording an audit entry.
5. Updating a metric.

A test might require all five calls to appear in that exact sequence. Yet not every order is part of the contract.

- **Reserving stock before charging** can be a business rule: never charge if stock cannot be reserved.
- **Charging before sending the receipt** can be a business rule: never notify payment completion before the gateway accepts.
- **Recording audit before or after updating a metric** may have no effect on the outcome, if both ports are independent and have no ordering requirement.

If the test locks down all five steps, swapping audit and metric can turn the test red even though observable behavior remains correct.

### Two Kinds of Ordering to Distinguish

| Kind | Meaning | Example |
| --- | --- | --- |
| **Contract-bound ordering** | Reversing order can alter correctness, safety, or business outcome. | Reserve must succeed before charge; persist before emitting event. |
| **Accidental implementation ordering** | Reversing order does not alter the contract or outcome the test needs to protect. | Recording metrics and audit independently; reading two independent configs. |

The goal is not to eliminate all ordering checks. The goal is to **check only the ordering relationships the system commits to**.

## 2. What Should a Test Protect?

A unit test can inspect many dimensions, yet it needs to know which ones matter:

- **Outcome:** return value or exception.
- **State:** domain state after the operation.
- **Side effect:** commands sent across external ports, such as charge, persist, or publish.
- **Cardinality:** how many times an effect occurs.
- **Ordering:** which effect must happen before another.

Ordering is one dimension of the contract; not every test needs to check all five dimensions.

For example, if `audit.record(...)` and `metrics.increment(...)` are independent, the test can verify each was called once without requiring either to happen first.

```java
verify(audit).record("ORDER_PAID", "ORD-51");
verify(metrics).increment("checkout.success");
```

These two verifications enforce no order between the two mocks. The test still guarantees both audit and metric are recorded.

Conversely, if reserving before charging must be protected:

```java
InOrder flow = inOrder(inventory, payment);

flow.verify(inventory).reserve("ORD-51", "BOOK", 2);
flow.verify(payment).charge("ORD-51", new BigDecimal("250.00"));
```

This is a meaningful constraint because charging before reserving inventory could collect money for an unfulfillable order.

## 3. Default Mockito Verification Does Not Enforce Global Ordering

When writing:

```java
verify(repository).save(expectedOrder);
verify(events).publish(expectedEvent);
verify(metrics).increment("order.created");
```

Mockito searches for matching invocations on each respective mock. Those verification lines do not mean the test forces the SUT to call repository before events and then metrics.

You can reorder the verification lines:

```java
verify(metrics).increment("order.created");
verify(events).publish(expectedEvent);
verify(repository).save(expectedOrder);
```

and the test still verifies the exact same conditions. This is the right style when side effects are **contractually independent**.

### Several Order-Independent Verifications

```java
verify(mock).read("A");
verify(mock).read("B");

verify(mock, times(2)).read(anyString());
```

These checks assert matching invocations and total count without asserting A before B. If the test needs to verify A then B, use `InOrder` explicitly.

**Note:** `verify(mock).method(...)` checks once by default for a matching invocation. When multiple calls are needed, use `times(n)`, `atLeast(n)`, or `atMost(n)` according to the contract. Cardinality and ordering are two separate concerns.

## 4. `InOrder`: Use Only When Ordering Is a Requirement

Mockito provides `InOrder` to verify a sequence of invocations:

```java
InOrder order = inOrder(inventory, payment);

order.verify(inventory).reserve(
        "ORD-51", "BOOK", 2);

order.verify(payment).charge(
        "ORD-51", new BigDecimal("250.00"));
```

`InOrder` can span multiple mocks. It checks the **relative order of the verified invocations**, without turning every call in the system into a mandatory contiguous chain.

For instance, if an audit call occurs between reserve and charge outside the sequence, the test can still verify reserve before charge without including audit in `InOrder`.

### Selective Verification

A maintainable usage:

```java
InOrder criticalFlow = inOrder(inventory, payment, receiptSender);

criticalFlow.verify(inventory).reserve(orderId, sku, quantity);
criticalFlow.verify(payment).charge(orderId, amount);
criticalFlow.verify(receiptSender).send(orderId, paymentId);

// Independent interactions are verified separately:
verify(audit).record("ORDER_PAID", orderId);
verify(metrics).increment("checkout.success");
```

This snippet expresses the exact three critical ordering milestones, while audit/metric are checked for occurrence and arguments. There is no need to put them into the sequence unless business rules require it.

### `InOrder` Does Not Mean "No Extra Calls"

An `InOrder` chain verifies the order of required invocations. When you need to forbid extra interactions, Mockito has `verifyNoMoreInteractions` or `InOrder.verifyNoMoreInteractions`, yet that is a **separate constraint**. Do not add it just to make the test look stricter.

## 5. Anti-Refactor Example: Overly Tight Test

A test written against the implementation:

```java
InOrder order = inOrder(inventory, payment, receiptSender, audit, metrics);

order.verify(inventory).reserve(orderId, sku, quantity);
order.verify(payment).charge(orderId, amount);
order.verify(receiptSender).send(orderId, paymentId);
order.verify(audit).record("ORDER_PAID", orderId);
order.verify(metrics).increment("checkout.success");
```

Suppose the team moves metric before audit to measure processing time:

```java
metrics.increment("checkout.success");
audit.record("ORDER_PAID", orderId);
```

If both ports are independent, the previous test fails because of **an ordering detail**. It does not prove the service returned the wrong receipt, charged the wrong amount, or sent the wrong notification.

### Fixing the Test to Match the Contract

```java
InOrder criticalFlow = inOrder(inventory, payment, receiptSender);

criticalFlow.verify(inventory).reserve(orderId, sku, quantity);
criticalFlow.verify(payment).charge(orderId, amount);
criticalFlow.verify(receiptSender).send(orderId, paymentId);

verify(audit).record("ORDER_PAID", orderId);
verify(metrics).increment("checkout.success");
```

Now, a refactor swapping audit and metric leaves the test unaffected, while the reserve → charge → receipt-send sequence stays protected.

**Key takeaway:** a resilient test is not one with few assertions; it is one with assertions aligned to the contract level.

## 6. When Does Ordering Truly Matter?

Keep `InOrder` or protocol checks when reversing order can cause bugs or irreversible side effects:

| Workflow | Ordering Relationship to Protect | Risk if Reversed |
| --- | --- | --- |
| Reserve inventory → charge payment | Reserve stock before charging. | Charging for unavailable stock. |
| Authorize → capture | Authorize before capture per gateway protocol. | Invalid financial operation. |
| Persist state → publish event | Save state before publishing notification, if architecture requires. | Consumers see event before data exists. |
| Authenticate → authorize → execute | Authenticate and check permissions before acting. | Executing without authorization. |
| Acquire lock → update → release lock | Hold lock around critical section. | Races/corrupted state. |
| Validate → mutate | Validate input before side effects. | Invalid data mutating system state. |

Yet you must understand the **real protocol**. With a transactional outbox, "write DB then publish directly" may not be the right design; the contract might be persisting the business row and outbox record in the same transaction, with an independent publisher dispatching the event later. Tests must reflect the real architecture rather than imposing a simplified sequence.

### Do Not Turn Implementation Details into Protocols

For instance, `formatCurrency` and `buildLogMessage` can run in either order without affecting the transaction. If there are no side effects or dataflow dependencies, do not put such helpers into `InOrder`.

## 7. Cardinality, Ordering, and Argument Matching Are Three Independent Axes

A test may need to assert:

- The right request.
- The right call count.
- The right ordering relationship.

Do not conflate them into one check.

```java
verify(payment, times(1)).charge(expectedRequest);
```

requires one charge matching the request, yet **does not require** another call on a mock to occur before or after it.

```java
InOrder order = inOrder(inventory, payment);
order.verify(inventory).reserve(expectedReservation);
order.verify(payment).charge(expectedRequest);
```

checks the relative order of two invocations, yet does not automatically forbid every other invocation on every mock.

```java
verify(payment, never()).refund(any());
```

forbids refund invocations matching the matcher, unrelated to reserve/charge ordering.

### API Selection Table

| Intent | Mockito API | Imposes Ordering? |
| --- | --- | --- |
| A method must be called | `verify(mock).method(...)` | No. |
| A method called exactly N times | `verify(mock, times(N)).method(...)` | No. |
| A method never called | `verify(mock, never()).method(...)` | No. |
| Independent calls must all occur | Multiple ordinary `verify(...)` calls | No. |
| A must precede B | `InOrder` | Yes, across the verified invocations. |
| No unverified interactions remain | `verifyNoMoreInteractions(...)` | Not a protocol-ordering tool; forbids leftover interactions. |
| No interactions at all | `verifyNoInteractions(...)` | No; checks zero interactions. |

## 8. Do Not Use `verifyNoMoreInteractions` to Force Full Ordering

An anti-pattern:

```java
verify(inventory).reserve(orderId, sku, quantity);
verify(payment).charge(orderId, amount);
verify(receiptSender).send(orderId, paymentId);
verify(audit).record("ORDER_PAID", orderId);
verify(metrics).increment("checkout.success");

verifyNoMoreInteractions(
        inventory, payment, receiptSender, audit, metrics);
```

Individual verifications do not impose order, yet `verifyNoMoreInteractions` adds a requirement that no unverified invocations remain. If the SUT later adds a valid telemetry call, the test can fail.

Use `verifyNoMoreInteractions` when **no other interaction on that mock belongs to the contract**, such as a payment port that must receive only one charge command in the test.

There is no need to call it at the end of every test. Mockito also advises against overusing it because it can over-specify tests.

### Distinguishing from `verifyNoInteractions`

`verifyNoInteractions(mock)` states the mock never received any invocation; `verifyNoMoreInteractions(mock)` states no unverified invocations remain. Neither replaces `InOrder`.

## 9. Multiple Mocks: Ordering Between Dependencies and Within One Dependency

Suppose the SUT calls:

```text
inventory.reserve(...)
payment.charge(...)
audit.record(...)
metrics.increment(...)
receiptSender.send(...)
```

The contract might only require:

- Inventory must precede payment.
- Payment must precede receipt sender.
- Audit and metrics must both occur in a successful run.
- Audit and metrics have no prescribed order relative to each other.

Then:

```java
InOrder flow = inOrder(inventory, payment, receiptSender);
flow.verify(inventory).reserve(...);
flow.verify(payment).charge(...);
flow.verify(receiptSender).send(...);

verify(audit).record(...);
verify(metrics).increment(...);
```

This is a **partial order**: locking down only required relationships. There is no need to turn all behavior into a total order.

### Partial Order vs. Total Order

```mermaid
flowchart TD
    R[Reserve] --> P[Charge]
    P --> S[Send receipt]
    A[Audit] ---|independent of| M[Metric]
```

The diagram shows mandatory relationships and two independent operations. Audit can run before metric or metric before audit if the contract specifies no order.

Use separate `verify(...)` calls for independent nodes; use `InOrder` only for the reserve → charge → receipt path.

## 10. Method Call Order and Async Task Completion Order Are Not the Same

In asynchronous code, a method may **submit** tasks first while tasks complete later. A test must distinguish:

- Order of `executor.execute(...)` calls.
- Order in which tasks start.
- Order of side effects inside tasks.
- Order in which futures complete.

If the contract only requires submitting two tasks, do not use `InOrder` to enforce their completion order when the executor is allowed to run in parallel.

If the contract requires **one side effect to happen after future A completes**, test the exact completion boundary with proper synchronization / a controlled executor. That cannot be inferred solely from the line order of submissions.

### Avoiding Test Races

```java
// Unreliable: verification may run before the worker.
sut.processAsync(request);
verify(events).publish(expectedEvent);
```

```java
// Better when the future completes after publishing:
sut.processAsync(request).join();
verify(events).publish(expectedEvent);
```

If the future does not represent the entire workflow, inject an executor/scheduler or a suitable completion signal. Never use `Thread.sleep` to make ordering "look stable".

## 11. `ArgumentCaptor` and the Order of Captured Elements

`ArgumentCaptor.getAllValues()` returns a list in the order invocations were captured. So if a test does:

```java
ArgumentCaptor<Event> captor =
        ArgumentCaptor.forClass(Event.class);

verify(publisher, times(2)).publish(captor.capture());

List<Event> events = captor.getAllValues();
```

and asserts `events.get(0)` is A and `events.get(1)` is B, the test has created **an ordering constraint**.

If order is not part of the contract, check contents in an order-independent manner. For unique values:

```java
Set<Event> actual = new HashSet<>(captor.getAllValues());

assertEquals(Set.of(expectedA, expectedB), actual);
```

If duplicates can occur and counts matter, do not use a `Set` because it drops duplicates. Compare lists sorted by a stable key or count frequencies with a `Map`.

**Do not accidentally turn capture order into a contract.** A captor is useful for checking payloads; it does not mean emission order is what needs protection.

## 12. Valid Reasons to Use `InOrder`

Use `InOrder` when you can state the requirement in business language:

- "Capture only after authorization succeeds."
- "Never publish the event before saving the outbox record."
- "Never send the receipt before payment returns a reference."
- "Never release the lock before the update finishes."
- "Never execute the command before authenticating permissions."
- "Retries must occur after the previous failure, not concurrently or reversing outcomes."

If you cannot explain **why order matters**, consider verifying only presence, arguments, and counts.

### Do Not Use Ordering to Test Algorithm Implementation

For example, an algorithm may iterate a collection in a different order while returning the same result set. If output order is not part of the API, tests should not assert lists in an incidental order. If output order *is* the contract, asserting output order is right; that is **public behavior**, not internal interaction ordering.

## 13. Short Checklist Before Adding `InOrder`

1. Does reversing the two invocations alter the outcome or violate a protocol?
2. Must an irreversible side effect happen after a prior condition?
3. Can the ordering be described in one short business sentence?
4. Are helpers, loggers, metrics, or independent queries creeping into the sequence?
5. Can you verify only a few critical milestones instead of all calls?
6. Is cardinality checked separately if needed?
7. Is `verifyNoMoreInteractions` locking down everything unnecessarily?
8. For async code, is the test checking invocation order, execution order, or completion order?
9. With `ArgumentCaptor`, are you accidentally asserting capture order?
10. After a refactor that changes non-contract ordering, can the test still pass?

If the answers to questions 1–3 are "no", `InOrder` is normally not needed.


## 14. Complete Example: Java 17 + JUnit 5 + Mockito

The following example has a real `CheckoutService` and five mocked dependencies. The defined contract:

- Catalog returns a valid unit price before proceeding.
- Inventory must reserve successfully **before payment charge**.
- Receipt is sent only after charge succeeds.
- Both audit and metric must be recorded, yet **there is no mandatory order between the two**.
- If out of stock or payment is declined, do not send receipt, do not record success audit, and do not increment success metric.

### Self-Contained Test Source

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceOrderingTest {

    record CheckoutRequest(
            String orderId, String sku, int quantity) { }

    record ChargeRequest(
            String orderId, BigDecimal amount) { }

    record Receipt(
            String orderId,
            BigDecimal total,
            String paymentId) { }

    interface CatalogPort {
        BigDecimal unitPrice(String sku);
    }

    interface InventoryPort {
        boolean reserve(String orderId, String sku, int quantity);
    }

    interface PaymentPort {
        String charge(ChargeRequest request);
    }

    interface ReceiptSender {
        void send(String orderId, String paymentId);
    }

    interface AuditPort {
        void record(String event, String orderId);
    }

    interface MetricsPort {
        void increment(String metricName);
    }

    static final class OutOfStockException
            extends RuntimeException {
        OutOfStockException(String sku) {
            super("out of stock: " + sku);
        }
    }

    static final class PaymentDeclinedException
            extends RuntimeException {
        PaymentDeclinedException(String message) {
            super(message);
        }
    }

    static final class CheckoutService {
        private final CatalogPort catalog;
        private final InventoryPort inventory;
        private final PaymentPort payment;
        private final ReceiptSender receiptSender;
        private final AuditPort audit;
        private final MetricsPort metrics;

        CheckoutService(
                CatalogPort catalog,
                InventoryPort inventory,
                PaymentPort payment,
                ReceiptSender receiptSender,
                AuditPort audit,
                MetricsPort metrics) {
            this.catalog = catalog;
            this.inventory = inventory;
            this.payment = payment;
            this.receiptSender = receiptSender;
            this.audit = audit;
            this.metrics = metrics;
        }

        Receipt checkout(CheckoutRequest request) {
            if (request == null
                    || request.orderId() == null
                    || request.orderId().isBlank()
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0) {
                throw new IllegalArgumentException(
                        "invalid checkout");
            }

            BigDecimal unitPrice =
                    catalog.unitPrice(request.sku());

            if (unitPrice == null || unitPrice.signum() < 0) {
                throw new IllegalStateException(
                        "invalid catalog price");
            }

            BigDecimal total = unitPrice.multiply(
                    BigDecimal.valueOf(request.quantity()));

            if (!inventory.reserve(
                    request.orderId(),
                    request.sku(),
                    request.quantity())) {
                throw new OutOfStockException(request.sku());
            }

            String paymentId = payment.charge(
                    new ChargeRequest(request.orderId(), total));

            if (paymentId == null || paymentId.isBlank()) {
                throw new IllegalStateException(
                        "missing payment reference");
            }

            receiptSender.send(request.orderId(), paymentId);

            // Two contractually independent side effects.
            // These two lines can be reordered during refactoring.
            audit.record("ORDER_PAID", request.orderId());
            metrics.increment("checkout.success");

            return new Receipt(
                    request.orderId(), total, paymentId);
        }
    }

    @Mock CatalogPort catalog;
    @Mock InventoryPort inventory;
    @Mock PaymentPort payment;
    @Mock ReceiptSender receiptSender;
    @Mock AuditPort audit;
    @Mock MetricsPort metrics;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(
                catalog, inventory, payment,
                receiptSender, audit, metrics);
    }

    static CheckoutRequest validRequest() {
        return new CheckoutRequest("ORD-51", "BOOK", 2);
    }

    static ChargeRequest expectedCharge() {
        return new ChargeRequest(
                "ORD-51", new BigDecimal("250.00"));
    }

    @Test
    void success_only_critical_order_is_verified() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));
        when(inventory.reserve("ORD-51", "BOOK", 2))
                .thenReturn(true);
        when(payment.charge(expectedCharge()))
                .thenReturn("PAY-51");

        Receipt result = sut.checkout(validRequest());

        assertAll("receipt",
                () -> assertEquals("ORD-51", result.orderId()),
                () -> assertEquals(
                        new BigDecimal("250.00"), result.total()),
                () -> assertEquals("PAY-51", result.paymentId())
        );

        // Only three contract-bound ordering relationships:
        // reserve -> charge -> send receipt.
        InOrder criticalFlow =
                inOrder(inventory, payment, receiptSender);

        criticalFlow.verify(inventory)
                .reserve("ORD-51", "BOOK", 2);

        criticalFlow.verify(payment)
                .charge(expectedCharge());

        criticalFlow.verify(receiptSender)
                .send("ORD-51", "PAY-51");

        // Audit and metric must occur, without locking
        // relative order between these two dependencies.
        verify(audit).record("ORDER_PAID", "ORD-51");
        verify(metrics).increment("checkout.success");
    }

    @Test
    void out_of_stock_does_not_charge_or_send_receipt() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));
        when(inventory.reserve("ORD-51", "BOOK", 2))
                .thenReturn(false);

        OutOfStockException failure = assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(validRequest()));

        assertEquals("out of stock: BOOK", failure.getMessage());

        verify(inventory).reserve("ORD-51", "BOOK", 2);

        // Catalog was read and inventory was called.
        // Side effects after reserve must not occur.
        verifyNoInteractions(payment, receiptSender, audit, metrics);
    }

    @Test
    void declined_payment_does_not_send_success_effects() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));
        when(inventory.reserve("ORD-51", "BOOK", 2))
                .thenReturn(true);

        PaymentDeclinedException declined =
                new PaymentDeclinedException("declined");

        when(payment.charge(expectedCharge()))
                .thenThrow(declined);

        PaymentDeclinedException actual = assertThrows(
                PaymentDeclinedException.class,
                () -> sut.checkout(validRequest()));

        assertSame(declined, actual);

        // Charge attempt happened; only subsequent effects are forbidden.
        verify(payment).charge(expectedCharge());
        verifyNoInteractions(receiptSender, audit, metrics);
    }

    @Test
    void invalid_input_stops_before_any_dependency() {
        CheckoutRequest invalid =
                new CheckoutRequest("ORD-51", "BOOK", 0);

        IllegalArgumentException failure =
                assertThrowsExactly(
                        IllegalArgumentException.class,
                        () -> sut.checkout(invalid));

        assertEquals("invalid checkout", failure.getMessage());
        verifyNoInteractions(
                catalog, inventory, payment,
                receiptSender, audit, metrics);
    }
}
```

### Why Does the Success Test Exclude Audit and Metric from `InOrder`?

The test only requires:

- Inventory reserve before payment charge.
- Payment charge before sending the receipt.
- Audit is recorded.
- Metric is incremented.

It **does not require** audit before metric. If a valid refactor changes:

```java
audit.record("ORDER_PAID", request.orderId());
metrics.increment("checkout.success");
```

into:

```java
metrics.increment("checkout.success");
audit.record("ORDER_PAID", request.orderId());
```

the success test still protects the exact same contract. Both independent calls remain verified separately.

### An Important Detail About the Example

`verifyNoInteractions(payment, receiptSender, audit, metrics)` in the out-of-stock test means these mocks **must not receive any calls**. Catalog and inventory already had invocations, so they are excluded from that group. On the payment-declined branch, payment received `charge`, so only receipt/audit/metrics are required to have zero interactions.

The test does not use global `verifyNoMoreInteractions`. If another valid metric is added later, we want to evaluate it against product requirements rather than automatically breaking tests just because history gained an invocation.

## 15. Trial Refactor: Swapping the Order of Two Independent Dependencies

Suppose the current implementation is:

```java
audit.record("ORDER_PAID", orderId);
metrics.increment("checkout.success");
```

After refactoring:

```java
metrics.increment("checkout.success");
audit.record("ORDER_PAID", orderId);
```

With the test in section 14:

- `verify(audit).record(...)` still finds the audit invocation.
- `verify(metrics).increment(...)` still finds the metric invocation.
- `InOrder` only contains inventory, payment, and receipt sender, so it ignores the relative position of audit/metric.
- Receipt assertions do not change.

The test stays green as long as data/side effects match the contract.

### If the Test Locked Down All Ordering

```java
InOrder everything = inOrder(
        inventory, payment, receiptSender, audit, metrics);

everything.verify(inventory).reserve(...);
everything.verify(payment).charge(...);
everything.verify(receiptSender).send(...);
everything.verify(audit).record(...);
everything.verify(metrics).increment(...);
```

After swapping the audit/metric lines, the test fails. That failure is only meaningful if **audit before metric was explicitly required**. Otherwise, the test is forcing the implementation to preserve old coding order.

### Review Workflow When a Test Turns Red After Refactoring

1. Read the failed verification and actual invocations.
2. Determine whether the test is protecting a protocol or merely past code order.
3. Check against business requirements / adapter contracts.
4. If ordering is not part of the contract, remove unnecessary ordering constraints while keeping method/argument/cardinality checks.
5. If ordering is part of the contract, keep `InOrder` and fix the SUT to preserve that relationship.
6. Re-run related tests and the suite to spot shared state.

Never fix a red test by reflex. **A failing test after refactoring can indicate either a real regression or an over-specified test.** Distinguish them by the contract.

## 16. Checking Ordering on the Same Mock with Multiple Invocations

`InOrder` is not limited to distinct interfaces. If one mock receives multiple calls:

```java
verify(queue).publish("A");
verify(queue).publish("B");
```

the snippet above does not force A before B. If order is the contract:

```java
InOrder order = inOrder(queue);
order.verify(queue).publish("A");
order.verify(queue).publish("B");
```

If both A and B just need to be published and order does not matter, use separate verifications or capture the list and compare contents order-independently.

### Cardinality Independent of Ordering

```java
verify(queue, times(2)).publish(any(Event.class));
```

only confirms two matching invocations, without asserting which event came first. If you need "A then B exactly once", `InOrder` with individual invocations expresses ordering; specific cardinality can be added when the contract demands exact counts.

### `ArgumentCaptor` Can Accidentally Lock Order

```java
ArgumentCaptor<Event> captor =
        ArgumentCaptor.forClass(Event.class);

verify(queue, times(2)).publish(captor.capture());

List<Event> all = captor.getAllValues();
assertEquals("A", all.get(0).type());
assertEquals("B", all.get(1).type());
```

The last lines impose an A-before-B contract. If order does not matter, compare as a set or a list sorted by a stable key. If events can duplicate, use a multiset/frequency map so counts are still checked.

## 17. Anti-Patterns That Make Tests Brittle

| Anti-Pattern | Problem | More Resilient Style |
| --- | --- | --- |
| One `InOrder` covering every mock and method. | Locks down implementation details, hard to refactor. | Verify order only at critical milestones. |
| `verifyNoMoreInteractions` at the end of every test. | A valid auxiliary interaction turns tests red. | Use only on ports whose contract forbids extra interactions. |
| Putting audit/logger/metrics into payment sequences. | Auxiliary details treated as protocol. | Verify them separately, without ordering. |
| Asserting `ArgumentCaptor.getAllValues()` order when API specifies none. | Accidentally invents a new contract. | Compare contents order-independently. |
| Using `times(1)` on every query because current code calls once. | Refactoring caching/batching breaks tests. | Check cardinality only where meaningful. |
| Using `any()` instead of expected request to reduce failures. | Can let wrong order ID/amount slip through. | Precise matchers for critical data. |
| Verifying internal methods of non-boundary collaborators. | Tests couple to class structure. | Assert public outputs and side effects. |
| Using `Thread.sleep` to force async order. | Timing depends on machine and load. | Await completion or manual executor. |
| Using `InOrder` to claim a transaction committed. | Invocation order does not prove durability. | Integration tests for transactions/DB. |

### `Strictness.STRICT_STUBS` Is Not an Ordering Policy

Strict stubbing helps detect unused stubs or mismatches under Mockito's rules. It does not mean every interaction must be verified in recorded order. Do not confuse strict stubbing with `InOrder` or `verifyNoMoreInteractions`.

## 18. Interpreting Failures When Testing Ordering

| Symptom | Diagnostic Question |
| --- | --- |
| `VerificationInOrderFailure` | Did the verified invocation occur after the previous milestone in the sequence? |
| `WantedButNotInvoked` | Did the SUT call the right method/arguments, or did that branch not run? |
| `TooManyActualInvocations` | Is there a duplicate side effect exceeding cardinality? |
| `NeverWantedButInvoked` | Did a forbidden invocation actually occur? |
| `NoInteractionsWanted` | Are there unverified invocations, or a mock expected to have zero calls? |
| `PotentialStubbingProblem` | Do stub parameters match the actual invocation? |

When `InOrder` fails, inspect actual invocations across **all mocks participating in the sequence**. Distinguish whether:
- The SUT actually violated a contract-bound order.
- The test placed an independent dependency into the sequence.
- An earlier invocation consumed verification/cardinality in a way the test did not expect.
- An async task made invocation order non-deterministic.

If two operations are independent, the right fix may be **removing them from the sequence**, not adding another sequence to force the old order.

## 19. Pre-Merge Test Review Checklist

1. Is the SUT a real object with dependencies injected at clear boundaries?
2. Do outcome/exception assertions reflect business outcomes?
3. Are critical side effects verified with exact arguments?
4. Is cardinality meaningful to the business, rather than mirroring current code calls?
5. Can ordering relationships be stated as specific requirements?
6. Does `InOrder` include only invocations requiring order?
7. Are independent dependencies verified separately?
8. Is `verifyNoMoreInteractions` genuinely necessary on that mock?
9. Is `verifyNoInteractions` applied only to dependencies that must not be called?
10. Does `ArgumentCaptor` accidentally turn invocation order into a contract?
11. Do async tests wait at the right completion boundary?
12. Do tests avoid using sleep to guess scheduler timing?
13. Do matchers check order ID, amount, and payload sufficiently?
14. Can tests pass when a refactor changes non-contract ordering?
15. Do tests still fail when reversing a genuinely critical protocol order?
16. Can each verification be explained in business language?
17. Are loggers/helpers/metrics being over-verified?
18. Are invocation orders being confused with transaction commits or event delivery guarantees?
19. Are test results stable both in isolation and across the full suite?
20. After refactoring, do tests protect the same contract without forcing the same code shape?

## 20. Practice Exercises

### Exercise A — Remove Unnecessary Ordering

A test uses `InOrder` across `repository.save`, `audit.record`, and `metrics.increment`. Business requirements only state the order must be saved, audit recorded, and metric updated. Remove `InOrder` and use three separate `verify` calls. Confirm the test still catches any missing side effect.

### Exercise B — Keep Required Ordering

A workflow requires reserving inventory before charging. Use `InOrder` on the two mocks. Swap the call order in the SUT and observe the test fail. Explain how this failure differs from locking audit before metric.

### Exercise C — Is `verifyNoMoreInteractions` Truly Needed?

A `CatalogPort` may be read multiple times with unchanging results. A test currently calls `verifyNoMoreInteractions(catalog)`. Remove the redundant check if query count is not part of the contract, keeping total amount assertions and payment verification.

### Exercise D — Order-Independent Capture

A publisher sends two events A and B without the API specifying order. Use `ArgumentCaptor` and check both events using a set or frequency map. Add a variant where the API mandates A before B and assert order only then.

### Exercise E — Async Ordering

A service submits two independent tasks. Identify whether the test checks submission order, start order, or completion order. Without an ordering contract, avoid using `InOrder` to lock completion order; use a controlled executor to verify each result.

### Exercise F — Review an Over-Specified Test

Rewrite the following test:

```java
InOrder order = inOrder(
        catalog, inventory, payment, audit, metrics);

order.verify(catalog).unitPrice("BOOK");
order.verify(inventory).reserve("ORD-51", "BOOK", 2);
order.verify(payment).charge(expectedCharge());
order.verify(audit).record("ORDER_PAID", "ORD-51");
order.verify(metrics).increment("checkout.success");

verifyNoMoreInteractions(
        catalog, inventory, payment, audit, metrics);
```

Requirement: keep only ordering relationships with a sound reason; still verify payloads, counts, and required side effects.

## 21. Self-Check Questions

**1. Why can a test fail after refactoring even when the output is unchanged?**  
Because the test may have locked down invocation order or implementation details outside the contract.

**2. Do separate `verify(mock).method(...)` calls enforce ordering?**  
No. They verify matching invocations without imposing order across verifications.

**3. When should `InOrder` be used?**  
When relative order between invocations is part of the protocol/business rule, such as reserving before charging.

**4. Does `InOrder` require putting every interaction into the sequence?**  
No. You can verify critical invocations selectively and omit independent interactions.

**5. Does `verifyNoMoreInteractions` replace `InOrder`?**  
No. It checks for remaining unverified invocations; it does not describe protocol order.

**6. Why shouldn't `verifyNoMoreInteractions` be called at the end of every test?**  
It can break tests when adding valid interactions outside the contract under test.

**7. How should independent audit and metric calls be verified?**  
Use separate `verify` calls for the required method, arguments, and cardinality; do not put them in the same `InOrder` if order does not matter.

**8. What kind of ordering is "reserve must precede charge"?**  
Contract-bound ordering if charging before reserving can cause invalid transactions or charge for unfulfillable goods.

**9. Does `verify(mock, times(2))` check the order of two invocations?**  
No. It checks the cardinality of matching invocations.

**10. Does `ArgumentCaptor.getAllValues()` preserve capture order?**  
Yes. Asserting by index creates an ordering constraint; do so only when order is the contract.

**11. If event order does not matter, how should captured values be compared?**  
Compare as a set, a list sorted by a stable key, or a frequency map preserving counts when duplicates exist.

**12. Should `InOrder` be used to prove a DB transaction committed?**  
No. It proves mock call order, not transaction durability. Integration tests are needed for that.

**13. Does async submission order equal completion order?**  
No. An executor may run tasks in parallel and complete them in a different order.

**14. Why is `Thread.sleep` not a reliable way to test ordering?**  
Because it provides no synchronization guarantee and depends on CPU/load.

**15. Is Mockito strict stubbing an ordering-check mode?**  
No. It focuses on unused stubs/mismatches, unlike `InOrder`.

**16. If a test turns red because audit and metric swapped places, what should you do?**  
Check the contract. If independent, verify separately and remove unnecessary ordering; if order is meaningful, keep the constraint and fix the SUT.

**17. Can `InOrder` be used across multiple mocks?**  
Yes. Pass all mocks to inspect into `inOrder(mock1, mock2, ...)`.

**18. How does `verifyNoInteractions` differ from `verifyNoMoreInteractions`?**  
One demands zero invocations altogether; the other demands no unverified invocations remain.

**19. How do you know an ordering is part of the contract?**  
You can state the business/safety consequence of reversing it, and that requirement is stated in the protocol or public behavior.

**20. What is the most important principle when maintaining interaction tests?**  
**Check required outcomes and side effects; lock down ordering only when the before/after relationship genuinely belongs to the contract.** That way tests still catch regressions while allowing valid refactoring.

**Conclusion:** Default Mockito verification suffices to check independent interactions without imposing order. `InOrder` is a valuable tool for real protocols such as reserve before charge or persist before publish, yet it should be applied **selectively** to critical milestones. Never lock down audit, metrics, logging, or independent queries just because the current implementation happens to call them in a particular sequence. Combining outcome assertions, argument/cardinality checks, and just-enough ordering helps tests **protect contracts, reduce false failures, and enable safe refactoring**.
